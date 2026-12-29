#!/usr/bin/env python3
"""Read-only pre-launch preflight check (zero API credits burned, never prints secrets)."""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_DIR))

from app.config import get_settings


def _status(level: str, label: str, detail: str) -> None:
    print(f"[{level:4s}] {label}: {detail}")


def main() -> int:
    fails = 0
    print("=== Voice_Assistant-Sarvam Preflight Check ===")

    # Python version
    if sys.version_info >= (3, 12):
        _status("PASS", "Python", f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}")
    else:
        _status("WARN", "Python", f"{sys.version_info.major}.{sys.version_info.minor} (3.12 recommended)")

    # Key packages check
    for pkg, mod in (
        ("fastapi", "fastapi"),
        ("httpx", "httpx"),
        ("websockets", "websockets"),
        ("google-genai", "google.genai"),
        ("sarvamai", "sarvamai"),
        ("soundfile", "soundfile"),
        ("soxr", "soxr"),
    ):
        found = importlib.util.find_spec(mod) is not None
        if found:
            _status("PASS", f"pkg:{pkg}", "installed")
        else:
            _status("WARN", f"pkg:{pkg}", "not installed in local venv (present in requirements.txt)")

    # KB JSON & zero [VERIFY_BEFORE_LAUNCH]
    kb_path = BACKEND_DIR / "app" / "kb" / "nithin_kb.json"
    kb_text = kb_path.read_text(encoding="utf-8")
    try:
        kb = json.loads(kb_text)
        if "VERIFY_BEFORE_LAUNCH" in kb_text:
            _status("FAIL", "KB placeholders", "found [VERIFY_BEFORE_LAUNCH] in nithin_kb.json")
            fails += 1
        else:
            _status(
                "PASS",
                "nithin_kb.json",
                f"valid v{kb.get('schema_version')}, {len(kb.get('internships', []))} internships, {len(kb.get('projects', []))} projects, 0 placeholders",
            )
    except json.JSONDecodeError as exc:
        _status("FAIL", "nithin_kb.json", f"invalid JSON: {exc}")
        fails += 1

    # Pronunciation glossary limits
    gloss_path = BACKEND_DIR / "app" / "kb" / "pronunciation_glossary.json"
    gloss = json.loads(gloss_path.read_text(encoding="utf-8"))
    keyterms = gloss.get("keyterms", [])
    max_len = max((len(t) for t in keyterms), default=0)
    if len(keyterms) <= 50 and max_len <= 64:
        _status("PASS", "glossary", f"{len(keyterms)} keyterms (<=50), max length {max_len} chars (<=64)")
    else:
        _status("FAIL", "glossary", f"exceeds Sarvam limits: count={len(keyterms)}, max_len={max_len}")
        fails += 1

    # .env presence & secret-safe config sanity
    env_path = BACKEND_DIR / ".env"
    if env_path.exists():
        _status("PASS", ".env", "present (gitignored)")
    else:
        _status("WARN", ".env", "not found (copy from backend/.env.example)")

    cfg = get_settings()
    if len(cfg.session_jwt_secret) >= 24 and "change-me" not in cfg.session_jwt_secret:
        _status("PASS", "SESSION_JWT_SECRET", "configured (>=24 chars)")
    else:
        _status("WARN", "SESSION_JWT_SECRET", "dev default or <24 chars (required in production)")

    if cfg.dev_skip_turnstile:
        _status("WARN", "DEV_SKIP_TURNSTILE", "true (must be false in production)")
    else:
        _status("PASS", "DEV_SKIP_TURNSTILE", "false")

    if not cfg.allowed_origins or any(o == "*" for o in cfg.allowed_origins):
        _status("FAIL", "ALLOWED_ORIGINS", "empty or wildcard '*'")
        fails += 1
    else:
        _status("PASS", "ALLOWED_ORIGINS", f"{len(cfg.allowed_origins)} explicit origin(s)")

    _status(
        "PASS" if cfg.sarvam_api_key else "WARN",
        "SARVAM_API_KEY",
        "set" if cfg.sarvam_api_key else "unset (required for live STT/TTS/failover)",
    )
    _status(
        "PASS" if cfg.gemini_api_key else "WARN",
        "GEMINI_API_KEY",
        "set" if cfg.gemini_api_key else "unset (required for live Gemini LLM)",
    )
    _status(
        "PASS" if cfg.sarvam_pronunciation_dict_id else "WARN",
        "SARVAM_PRONUNCIATION_DICT_ID",
        "set" if cfg.sarvam_pronunciation_dict_id else "unset (run register_pronunciation_dict.py)",
    )

    # Optional Upstash Redis PING
    if cfg.upstash_redis_rest_url and cfg.upstash_redis_rest_token:
        import httpx

        try:
            r = httpx.post(
                cfg.upstash_redis_rest_url.rstrip("/"),
                headers={"Authorization": f"Bearer {cfg.upstash_redis_rest_token}"},
                json=["PING"],
                timeout=4.0,
            )
            if r.status_code == 200 and r.json().get("result") == "PONG":
                _status("PASS", "Upstash Redis", "PONG")
            else:
                _status("WARN", "Upstash Redis", f"unexpected status={r.status_code}")
        except Exception as exc:
            _status("WARN", "Upstash Redis", f"unreachable ({type(exc).__name__})")
    else:
        _status("WARN", "Upstash Redis", "unset (using in-memory fallback locally)")

    print(f"=== Preflight complete: {fails} FAIL(s) ===")
    return 1 if fails else 0


if __name__ == "__main__":
    raise SystemExit(main())
