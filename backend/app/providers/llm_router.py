"""Unified LLM router with Gemini 3.5/3.1 Flash-Lite, Sarvam 105B failover, and EEA GeoIP routing."""

from __future__ import annotations

import asyncio
import json
import re
from abc import ABC, abstractmethod
from collections.abc import AsyncIterator
from typing import Any

import httpx

from app.config import Settings

# EU/EEA + Switzerland + United Kingdom ISO 3166-1 alpha-2 codes
EEA_CH_UK_COUNTRIES: frozenset[str] = frozenset(
    {
        "AT", "BE", "BG", "HR", "CY", "CZ", "DK", "EE", "FI", "FR",
        "DE", "GR", "HU", "IE", "IT", "LV", "LT", "LU", "MT", "NL",
        "PL", "PT", "RO", "SK", "SI", "ES", "SE",
        "IS", "LI", "NO", "CH", "GB", "UK",
    }
)

_THINK_BLOCK_RE = re.compile(r"<think>.*?</think>", re.DOTALL | re.IGNORECASE)


class RateLimitError(Exception):
    """Raised when an upstream LLM returns HTTP 429 RESOURCE_EXHAUSTED."""


class QuotaExhaustedError(Exception):
    """Raised when an upstream provider returns HTTP 402 insufficient_quota_error."""


def is_eea_ch_uk(country_code: str | None) -> bool:
    """Return True if the visitor's country requires commercial Paid Services routing."""
    if not country_code:
        return False
    return country_code.strip().upper() in EEA_CH_UK_COUNTRIES


def strip_think_blocks(text: str) -> str:
    """Defensively strip any <think>...</think> reasoning tokens."""
    return _THINK_BLOCK_RE.sub("", text)


class BaseLLMProvider(ABC):
    """Abstract streaming LLM interface."""

    @abstractmethod
    async def stream_chat(
        self,
        messages: list[dict[str, str]],
        system_prompt: str,
        model: str,
        temperature: float = 0.3,
    ) -> AsyncIterator[str]:
        """Yield text chunks from the LLM."""
        raise NotImplementedError
        yield ""  # pragma: no cover


class GeminiProvider(BaseLLMProvider):
    """Google Gemini Developer API streaming adapter using google-genai SDK."""

    def __init__(self, api_key: str) -> None:
        self.api_key = api_key

    async def stream_chat(
        self,
        messages: list[dict[str, str]],
        system_prompt: str,
        model: str,
        temperature: float = 0.3,
    ) -> AsyncIterator[str]:
        if not self.api_key:
            raise RuntimeError("GEMINI_API_KEY is not configured")

        try:
            from google import genai
            from google.genai import types
        except ImportError as exc:
            raise RuntimeError("google-genai SDK is required") from exc

        client = genai.Client(api_key=self.api_key)
        contents = [
            types.Content(
                role="model" if m["role"] == "assistant" else "user",
                parts=[types.Part.from_text(text=m["content"])],
            )
            for m in messages
        ]
        config = types.GenerateContentConfig(
            system_instruction=system_prompt,
            temperature=temperature,
            max_output_tokens=600,
        )

        try:
            stream = await client.aio.models.generate_content_stream(
                model=model,
                contents=contents,
                config=config,
            )
            async for chunk in stream:
                if getattr(chunk, "text", None):
                    cleaned = strip_think_blocks(chunk.text)
                    if cleaned:
                        yield cleaned
        except Exception as exc:
            msg = str(exc).lower()
            if "429" in msg or "resource_exhausted" in msg or "quota" in msg:
                raise RateLimitError(str(exc)) from exc
            raise


class SarvamLLMProvider(BaseLLMProvider):
    """Sarvam 105B Conversations OpenAI-compatible SSE streaming adapter."""

    ENDPOINT = "https://api.sarvam.ai/v1/chat/completions"

    def __init__(self, api_key: str) -> None:
        self.api_key = api_key

    async def stream_chat(
        self,
        messages: list[dict[str, str]],
        system_prompt: str,
        model: str,
        temperature: float = 0.3,
    ) -> AsyncIterator[str]:
        if not self.api_key:
            raise RuntimeError("SARVAM_API_KEY is not configured")

        payload: dict[str, Any] = {
            "model": model,
            "messages": [{"role": "system", "content": system_prompt}, *messages],
            "temperature": temperature,
            "max_tokens": 500,
            "stream": True,
        }
        headers = {
            "api-subscription-key": self.api_key,
            "Content-Type": "application/json",
        }

        async with httpx.AsyncClient(timeout=20.0) as client:
            async with client.stream("POST", self.ENDPOINT, json=payload, headers=headers) as resp:
                if resp.status_code == 402:
                    raise QuotaExhaustedError("Sarvam credits exhausted (HTTP 402)")
                if resp.status_code == 429:
                    raise RateLimitError("Sarvam rate limit hit (HTTP 429)")
                resp.raise_for_status()

                async for line in resp.aiter_lines():
                    if not line or not line.startswith("data:"):
                        continue
                    data_str = line[5:].strip()
                    if data_str == "[DONE]":
                        break
                    try:
                        event = json.loads(data_str)
                        delta = event["choices"][0]["delta"].get("content", "")
                        if delta:
                            cleaned = strip_think_blocks(delta)
                            if cleaned:
                                yield cleaned
                    except (KeyError, IndexError, json.JSONDecodeError):
                        continue


class LLMRouter:
    """Routes turns across Gemini Flash-Lite and Sarvam 105B with EEA GeoIP & 429 failover."""

    def __init__(
        self,
        settings: Settings,
        gemini_provider: BaseLLMProvider | None = None,
        sarvam_provider: BaseLLMProvider | None = None,
    ) -> None:
        self.settings = settings
        self.gemini = gemini_provider or GeminiProvider(settings.gemini_api_key)
        self.sarvam = sarvam_provider or SarvamLLMProvider(settings.sarvam_api_key)

    def select_chain(self, client_country: str | None = None) -> list[tuple[str, BaseLLMProvider, str]]:
        """Build ordered provider chain honoring PRIMARY_LLM and EEA/CH/UK compliance."""
        if self.settings.primary_llm == "sarvam" or is_eea_ch_uk(client_country):
            return [
                ("sarvam", self.sarvam, self.settings.sarvam_llm_model),
            ]
        return [
            ("gemini", self.gemini, self.settings.gemini_primary_model),
            ("gemini_backup", self.gemini, self.settings.gemini_backup_model),
            ("sarvam", self.sarvam, self.settings.sarvam_llm_model),
        ]

    async def stream_response(
        self,
        messages: list[dict[str, str]],
        system_prompt: str,
        client_country: str | None = None,
        ttft_timeout_s: float = 8.0,
    ) -> AsyncIterator[str]:
        """Stream tokens with automatic 429/timeout failover across the provider chain."""
        chain = self.select_chain(client_country)
        last_error: Exception | None = None

        for idx, (_label, provider, model) in enumerate(chain):
            emitted_any = False
            try:
                gen = provider.stream_chat(messages, system_prompt, model=model)
                first_chunk = await asyncio.wait_for(gen.__anext__(), timeout=ttft_timeout_s)
                emitted_any = True
                yield first_chunk
                async for chunk in gen:
                    yield chunk
                return
            except StopAsyncIteration:
                return
            except (RateLimitError, asyncio.TimeoutError, httpx.HTTPError, RuntimeError) as exc:
                last_error = exc
                if emitted_any or idx == len(chain) - 1:
                    raise
                continue

        if last_error is not None:
            raise last_error
