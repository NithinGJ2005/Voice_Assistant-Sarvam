#!/usr/bin/env python3
"""Opt-in live integration smoke test (NOT collected by pytest).

Estimated cost: ~Rs 0.20 - Rs 0.50 total across 1 short STT, 1 Gemini turn,
1 Sarvam 105B turn, and 1 short Bulbul v4 Flash TTS stream.

Usage:
    cd backend
    python scripts/smoke_test_live.py
"""

from __future__ import annotations

import asyncio
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.config import get_settings
from app.providers.llm_router import GeminiProvider, SarvamLLMProvider
from app.providers.stt_sarvam import SarvamSTTClient, pcm16_to_wav_bytes
from app.providers.tts_sarvam import SarvamTTSClient


async def main() -> int:
    cfg = get_settings()
    print("=== Architecture C-1 Live Smoke Test ===")

    if cfg.gemini_api_key:
        t0 = time.monotonic()
        gem = GeminiProvider(cfg.gemini_api_key)
        chunks = [
            c
            async for c in gem.stream_chat(
                [{"role": "user", "content": "Say hello in 5 words."}],
                "Be concise.",
                model=cfg.gemini_primary_model,
            )
        ]
        print(f"[OK] Gemini ({cfg.gemini_primary_model}): {round((time.monotonic()-t0)*1000)}ms -> {''.join(chunks).strip()!r}")
    else:
        print("[SKIP] GEMINI_API_KEY not set")

    if cfg.sarvam_api_key:
        t0 = time.monotonic()
        sllm = SarvamLLMProvider(cfg.sarvam_api_key)
        chunks = [
            c
            async for c in sllm.stream_chat(
                [{"role": "user", "content": "Say hello in 5 words."}],
                "Be concise.",
                model=cfg.sarvam_llm_model,
            )
        ]
        print(f"[OK] Sarvam LLM ({cfg.sarvam_llm_model}): {round((time.monotonic()-t0)*1000)}ms -> {''.join(chunks).strip()!r}")

        t0 = time.monotonic()
        tts = SarvamTTSClient(cfg)
        total_bytes = 0
        async for b in tts.stream_chunk("Hello from Nithin's portfolio assistant.", language="en-IN"):
            total_bytes += len(b)
        print(f"[OK] Bulbul TTS ({cfg.sarvam_tts_model}, speaker={cfg.sarvam_tts_speaker_en}): {round((time.monotonic()-t0)*1000)}ms, {total_bytes} bytes")

        t0 = time.monotonic()
        stt = SarvamSTTClient(cfg)
        # 1 second of silent 16 kHz mono PCM just to confirm endpoint auth & schema
        silent_pcm = b"\x00\x00" * 16000
        ev = await stt.transcribe_rest(pcm16_to_wav_bytes(silent_pcm), is_raw_pcm=False, language_code="en-IN")
        print(f"[OK] Saaras STT ({cfg.sarvam_stt_model}): {round((time.monotonic()-t0)*1000)}ms -> {ev.text!r}")
    else:
        print("[SKIP] SARVAM_API_KEY not set")

    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
