#!/usr/bin/env python3
"""Opt-in one-time CLI script to pre-cache static MP3 clips for canned voice replies.

Generates tiny MP3 files in backend/app/assets/canned/{audio_key}_{en|kn}.mp3
so off-topic/greeting/NDA deflections cost Rs 0.00 live Bulbul TTS credits at runtime.

Usage:
    cd backend
    python scripts/generate_canned_audio.py
"""

from __future__ import annotations

import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.config import get_settings
from app.core.canned_responses import CANNED_RESPONSES
from app.core.orchestrator import CANNED_AUDIO_DIR
from app.providers.tts_sarvam import SarvamTTSClient


async def main() -> int:
    cfg = get_settings()
    if not cfg.sarvam_api_key:
        print("Error: SARVAM_API_KEY is required in backend/.env", file=sys.stderr)
        return 1

    CANNED_AUDIO_DIR.mkdir(parents=True, exist_ok=True)
    tts = SarvamTTSClient(cfg)

    for key, lang_map in CANNED_RESPONSES.items():
        for lang_short, reply in lang_map.items():
            lang_code = "kn-IN" if lang_short == "kn" else "en-IN"
            out_path = CANNED_AUDIO_DIR / f"{reply.audio_key}_{lang_short}.mp3"
            buf = bytearray()
            async for chunk in tts.stream_chunk(reply.voice_text, language=lang_code):
                buf.extend(chunk)
            out_path.write_bytes(bytes(buf))
            print(f"Wrote {out_path} ({len(buf)} bytes)")

    # Short 450 ms conditional thinking filler clips
    fillers = [
        ("filler_en.mp3", "en-IN", "Sure, one moment."),
        ("filler_kn.mp3", "kn-IN", "ಹೌದು, ಒಂದು ಕ್ಷಣ."),
    ]
    for fname, lang_code, text in fillers:
        out_path = CANNED_AUDIO_DIR / fname
        buf = bytearray()
        async for chunk in tts.stream_chunk(text, language=lang_code):
            buf.extend(chunk)
        out_path.write_bytes(bytes(buf))
        print(f"Wrote {out_path} ({len(buf)} bytes)")

    print(f"Done. Pre-cached MP3 clips saved in {CANNED_AUDIO_DIR}")
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
