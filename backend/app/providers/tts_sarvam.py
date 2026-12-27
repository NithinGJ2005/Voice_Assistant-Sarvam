"""Sarvam Bulbul v4 Flash streaming TTS client with sentence-level chunking."""

from __future__ import annotations

import re
from collections.abc import AsyncIterator
from typing import Any, Literal

import httpx

from app.config import Settings
from app.providers.llm_router import QuotaExhaustedError, RateLimitError

TTS_STREAM_URL = "https://api.sarvam.ai/text-to-speech/stream"
_SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?।])\s+")
_MARKDOWN_STRIP_RE = re.compile(r"[*_`#>\[\]]")


def clean_for_tts(text: str) -> str:
    """Strip residual Markdown symbols so TTS reads naturally."""
    cleaned = _MARKDOWN_STRIP_RE.sub("", text)
    return re.sub(r"\s+", " ", cleaned).strip()


def split_tts_chunks(
    text: str,
    first_chunk_max: int = 140,
    next_chunk_max: int = 500,
) -> list[str]:
    """Split text into sentence-aligned TTS chunks (short first chunk for low TTFA)."""
    cleaned = clean_for_tts(text)
    if not cleaned:
        return []

    sentences = _SENTENCE_SPLIT_RE.split(cleaned)
    chunks: list[str] = []
    current = ""

    def _limit() -> int:
        return first_chunk_max if not chunks else next_chunk_max

    for sentence in sentences:
        sentence = sentence.strip()
        if not sentence:
            continue
        limit = _limit()
        if not current:
            if len(sentence) <= limit:
                current = sentence
            else:
                # Hard-wrap overly long sentence on word boundaries
                words = sentence.split(" ")
                for word in words:
                    if not current:
                        current = word[:limit]
                    elif len(current) + 1 + len(word) <= _limit():
                        current = f"{current} {word}"
                    else:
                        chunks.append(current)
                        current = word[:_limit()]
        elif len(current) + 1 + len(sentence) <= limit:
            current = f"{current} {sentence}"
        else:
            chunks.append(current)
            current = sentence[:_limit()]

    if current:
        chunks.append(current)
    return chunks


class SarvamTTSClient:
    """Async streaming TTS client for Sarvam bulbul:v4-flash."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    def _speaker_for(self, language: Literal["en-IN", "kn-IN"]) -> str:
        return (
            self.settings.sarvam_tts_speaker_kn
            if language == "kn-IN"
            else self.settings.sarvam_tts_speaker_en
        )

    async def stream_chunk(
        self,
        text: str,
        language: Literal["en-IN", "kn-IN"] = "en-IN",
    ) -> AsyncIterator[bytes]:
        """Stream MP3 audio bytes for a single TTS text chunk."""
        if not self.settings.sarvam_api_key:
            raise RuntimeError("SARVAM_API_KEY is not configured")

        payload: dict[str, Any] = {
            "text": text,
            "target_language_code": language,
            "speaker": self._speaker_for(language),
            "model": self.settings.sarvam_tts_model,
            "speech_sample_rate": 24000,
            "output_audio_codec": "mp3",
            "enable_preprocessing": True,
        }
        if self.settings.sarvam_pronunciation_dict_id:
            payload["dict_id"] = self.settings.sarvam_pronunciation_dict_id

        headers = {
            "api-subscription-key": self.settings.sarvam_api_key,
            "Content-Type": "application/json",
        }

        async with httpx.AsyncClient(timeout=10.0) as client:
            async with client.stream("POST", TTS_STREAM_URL, json=payload, headers=headers) as resp:
                if resp.status_code == 402:
                    raise QuotaExhaustedError("Sarvam TTS credits exhausted (HTTP 402)")
                if resp.status_code == 429:
                    raise RateLimitError("Sarvam TTS rate limit hit (HTTP 429)")
                resp.raise_for_status()

                async for audio_bytes in resp.aiter_bytes(chunk_size=4096):
                    if audio_bytes:
                        yield audio_bytes
