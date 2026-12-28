#!/usr/bin/env python3
"""CLI helper to register backend/app/kb/pronunciation_glossary.json with Sarvam AI.

Usage:
    SARVAM_API_KEY=... python backend/scripts/register_pronunciation_dict.py
"""

from __future__ import annotations

import json
import os
import sys
import tempfile
from pathlib import Path

import httpx

GLOSSARY_PATH = Path(__file__).resolve().parents[1] / "app" / "kb" / "pronunciation_glossary.json"
CREATE_DICT_URL = "https://api.sarvam.ai/text-to-speech/pronunciation-dictionary/create"
TTS_URL = "https://api.sarvam.ai/text-to-speech"

AUDITION_PHRASES: list[tuple[str, str, str]] = [
    ("en_nithin", "en-IN", "Hi, I am Nithin GJ, a final-year AI and ML student from Karnataka."),
    ("en_hal", "en-IN", "At Hindustan Aeronautics Limited HAL, I built an offline enterprise AI assistant."),
    ("en_sustune", "en-IN", "I also interned at Sustune Tech and Vitality Digital Tech."),
    ("en_projects", "en-IN", "My projects include AeroGrid AI, ReviewSentinel, and ClassifAI."),
    ("en_deepfish", "en-IN", "I co-founded DeepFish AI LLP in Shimoga, Karnataka."),
    ("kn_intro", "kn-IN", "ನಮಸ್ಕಾರ, ನಾನು ನಿತಿನ್ ಜಿ ಜೆ. FastAPI ಮತ್ತು PyTorch ಬಳಸಿ AI systems build ಮಾಡ್ತೀನಿ."),
    ("kn_hal", "kn-IN", "HAL internship ನಲ್ಲಿ offline RAG pipeline ಬಗ್ಗೆ ಕೇಳಿ."),
    ("kn_aero", "kn-IN", "AeroGrid AI ಅಲ್ಲಿ latency ಎಷ್ಟು ಇದೆ?"),
]


def run_audition(api_key: str, dict_id: str | None) -> int:
    """Generate local audition MP3 clips in temp dir for pronunciation verification."""
    out_dir = Path(tempfile.gettempdir()) / "audition"
    out_dir.mkdir(parents=True, exist_ok=True)
    for name, lang, text in AUDITION_PHRASES:
        payload = {
            "text": text,
            "target_language_code": lang,
            "speaker": "kavya" if lang == "kn-IN" else "shubh",
            "model": "bulbul:v4-flash",
            "speech_sample_rate": 24000,
            "output_audio_codec": "mp3",
            "enable_preprocessing": True,
        }
        if dict_id:
            payload["dict_id"] = dict_id
        resp = httpx.post(
            TTS_URL,
            headers={"api-subscription-key": api_key, "Content-Type": "application/json"},
            json=payload,
            timeout=15.0,
        )
        resp.raise_for_status()
        audios = resp.json().get("audios", [])
        if audios:
            import base64

            target = out_dir / f"{name}.mp3"
            target.write_bytes(base64.b64decode(audios[0]))
            print(f"Wrote {target}")
    print(f"Audition clips saved to {out_dir}")
    return 0


def main() -> int:
    api_key = os.getenv("SARVAM_API_KEY", "").strip()
    if not api_key:
        print("Error: SARVAM_API_KEY environment variable is required.", file=sys.stderr)
        return 1

    if "--audition" in sys.argv:
        return run_audition(api_key, os.getenv("SARVAM_PRONUNCIATION_DICT_ID"))

    with GLOSSARY_PATH.open("r", encoding="utf-8") as f:
        glossary = json.load(f)

    mappings = glossary.get("pronunciations", {})
    payload = {
        "name": "nithin_portfolio_glossary",
        "language_code": "en-IN",
        "pronunciations": [
            {"word": word, "pronunciation": pron}
            for word, pron in list(mappings.items())[:100]
        ],
    }

    resp = httpx.post(
        CREATE_DICT_URL,
        headers={
            "api-subscription-key": api_key,
            "Content-Type": "application/json",
        },
        json=payload,
        timeout=15.0,
    )
    resp.raise_for_status()
    data = resp.json()
    dict_id = data.get("dict_id") or data.get("id")
    print(f"Registered pronunciation dictionary successfully. dict_id={dict_id}")
    print(f"Set in env: SARVAM_PRONUNCIATION_DICT_ID={dict_id}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
