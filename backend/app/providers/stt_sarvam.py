"""Sarvam Saaras v4 Speech-to-Text client (REST MVP + Realtime WebSocket)."""

from __future__ import annotations

import asyncio
import base64
import io
import json
import wave
from collections.abc import AsyncIterator
from dataclasses import dataclass
from typing import Any
from urllib.parse import urlencode

import httpx
import websockets

from app.config import Settings
from app.kb.loader import load_glossary
from app.providers.llm_router import QuotaExhaustedError, RateLimitError

STT_REST_URL = "https://api.sarvam.ai/speech-to-text"
STT_WS_URL = "wss://api.sarvam.ai/speech-to-text-realtime/ws"


@dataclass(frozen=True)
class STTEvent:
    """Normalized STT transcript event."""

    kind: str  # "partial" | "final"
    text: str
    language_code: str = "en-IN"


def pcm16_to_wav_bytes(pcm_bytes: bytes, sample_rate: int = 16000) -> bytes:
    """Wrap raw 16 kHz mono Int16 PCM bytes in an in-memory WAV container."""
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(pcm_bytes)
    return buf.getvalue()


class SarvamSTTClient:
    """Async client for Sarvam saaras:v4 REST and Realtime WebSocket STT."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    def _headers(self) -> dict[str, str]:
        return {"api-subscription-key": self.settings.sarvam_api_key}

    async def transcribe_rest(
        self,
        pcm_or_wav_bytes: bytes,
        is_raw_pcm: bool = True,
        language_code: str = "auto",
        mode: str = "codemix",
    ) -> STTEvent:
        """Transcribe a <=25s turn via Sarvam saaras:v4 REST endpoint."""
        if not self.settings.sarvam_api_key:
            raise RuntimeError("SARVAM_API_KEY is not configured")

        wav_bytes = (
            pcm16_to_wav_bytes(pcm_or_wav_bytes) if is_raw_pcm else pcm_or_wav_bytes
        )
        glossary = load_glossary()
        data: dict[str, Any] = {
            "model": self.settings.sarvam_stt_model,
            "mode": mode,
            "language_code": language_code,
        }
        if glossary["keyterms"]:
            data["keyterms"] = json.dumps(glossary["keyterms"][:50])

        files = {"file": ("turn.wav", wav_bytes, "audio/wav")}
        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.post(
                STT_REST_URL, headers=self._headers(), data=data, files=files
            )
            if resp.status_code == 402:
                raise QuotaExhaustedError("Sarvam STT credits exhausted (HTTP 402)")
            if resp.status_code == 429:
                raise RateLimitError("Sarvam STT rate limit hit (HTTP 429)")
            resp.raise_for_status()
            payload = resp.json()

        return STTEvent(
            kind="final",
            text=payload.get("transcript", "").strip(),
            language_code=payload.get("language_code", "en-IN"),
        )

    async def stream_realtime(
        self,
        pcm_chunks: AsyncIterator[bytes],
        language_code: str = "auto",
        mode: str = "codemix",
    ) -> AsyncIterator[STTEvent]:
        """Stream 16 kHz mono Int16 PCM frames over saaras:v4 Realtime WebSocket."""
        if not self.settings.sarvam_api_key:
            raise RuntimeError("SARVAM_API_KEY is not configured")

        params = urlencode(
            {
                "model": self.settings.sarvam_stt_model,
                "language-code": (
                    language_code
                    if (language_code != "auto" or self.settings.stt_use_auto_lid)
                    else "en-IN"
                ),
                "mode": mode,
                "stream_type": "fast",
                "sample_rate": "16000",
                "input_audio_codec": "pcm_s16le",
                "high_vad_sensitivity": "true",
                "vad_signals": "true",
            }
        )
        ws_url = f"{STT_WS_URL}?{params}"
        glossary = load_glossary()

        async with websockets.connect(
            ws_url,
            additional_headers=self._headers(),
            ping_interval=30,
            ping_timeout=10,
        ) as ws:
            if glossary["keyterms"]:
                await ws.send(
                    json.dumps(
                        {
                            "type": "config",
                            "data": {"keyterms": glossary["keyterms"][:50]},
                        }
                    )
                )

            async def _sender() -> None:
                try:
                    async for chunk in pcm_chunks:
                        if not chunk:
                            continue
                        b64 = base64.b64encode(chunk).decode("ascii")
                        await ws.send(
                            json.dumps(
                                {
                                    "audio": {
                                        "data": b64,
                                        "sample_rate": "16000",
                                        "encoding": "audio/pcm;rate=16000",
                                    }
                                }
                            )
                        )
                finally:
                    await ws.send(json.dumps({"type": "flush"}))

            sender_task = asyncio.create_task(_sender())
            try:
                async for raw_msg in ws:
                    msg = json.loads(raw_msg)
                    msg_type = msg.get("type", "")
                    data = msg.get("data", {})
                    transcript = (data.get("transcript") or msg.get("transcript") or "").strip()
                    lang = data.get("language_code") or "en-IN"
                    if not transcript:
                        continue
                    if "partial" in msg_type:
                        yield STTEvent(kind="partial", text=transcript, language_code=lang)
                    elif msg_type in ("data", "final", "transcript.final"):
                        yield STTEvent(kind="final", text=transcript, language_code=lang)
            finally:
                sender_task.cancel()
