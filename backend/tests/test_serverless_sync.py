"""Verify vercel-serverless/ stays byte-synced with backend/app/kb/ and free of secrets/bloat."""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SERVERLESS = ROOT / "vercel-serverless"

BANNED_DEPS = ("edge-tts", "langgraph", "langchain", "llamaindex", "langfuse", "langsmith")
NEXT_PUBLIC_SECRET_RE = re.compile(
    r"NEXT_PUBLIC_[A-Z0-9_]*(?:API_KEY|SECRET|TOKEN)", re.IGNORECASE
)


def test_kb_and_glossary_byte_for_byte_sync() -> None:
    for fname in ("nithin_kb.json", "pronunciation_glossary.json"):
        backend_bytes = (ROOT / "backend" / "app" / "kb" / fname).read_bytes()
        serverless_bytes = (SERVERLESS / "data" / fname).read_bytes()
        assert serverless_bytes == backend_bytes, f"{fname} drifted between backend/ and vercel-serverless/"


def test_no_next_public_secrets_or_banned_deps_in_serverless() -> None:
    assert SERVERLESS.exists()
    for path in SERVERLESS.rglob("*"):
        if not path.is_file() or path.suffix not in {".ts", ".tsx", ".json", ".md", ".example"}:
            continue
        text = path.read_text(encoding="utf-8")
        assert not NEXT_PUBLIC_SECRET_RE.search(text), f"NEXT_PUBLIC secret leak in {path}"
        if path.name != "INTEGRATION.md" and (
            path.suffix in {".ts", ".tsx"} or path.name == "package.json"
        ):
            lower = text.lower()
            for dep in BANNED_DEPS:
                assert f'"{dep}"' not in lower and f"'{dep}'" not in lower, f"Banned dep {dep} in {path}"
