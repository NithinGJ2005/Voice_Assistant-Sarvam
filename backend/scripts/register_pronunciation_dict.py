#!/usr/bin/env python3
"""CLI helper to register backend/app/kb/pronunciation_glossary.json with Sarvam AI.

Usage:
    SARVAM_API_KEY=... python backend/scripts/register_pronunciation_dict.py
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import httpx

GLOSSARY_PATH = Path(__file__).resolve().parents[1] / "app" / "kb" / "pronunciation_glossary.json"
CREATE_DICT_URL = "https://api.sarvam.ai/text-to-speech/pronunciation-dictionary/create"


def main() -> int:
    api_key = os.getenv("SARVAM_API_KEY", "").strip()
    if not api_key:
        print("Error: SARVAM_API_KEY environment variable is required.", file=sys.stderr)
        return 1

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
