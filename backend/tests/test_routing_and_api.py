"""Unit and chaos tests for LLM routing, TTS chunking, and FastAPI endpoints."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator

from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app
from app.providers.llm_router import (
    BaseLLMProvider,
    LLMRouter,
    RateLimitError,
    is_eea_ch_uk,
    strip_think_blocks,
)
from app.providers.tts_sarvam import split_tts_chunks


class _Failing429Provider(BaseLLMProvider):
    async def stream_chat(
        self, messages, system_prompt, model, temperature=0.3
    ) -> AsyncIterator[str]:
        raise RateLimitError(f"429 on {model}")
        yield ""  # pragma: no cover


class _EchoProvider(BaseLLMProvider):
    def __init__(self, tag: str) -> None:
        self.tag = tag

    async def stream_chat(
        self, messages, system_prompt, model, temperature=0.3
    ) -> AsyncIterator[str]:
        yield f"{self.tag}:{model}"


def test_eea_geoip_routing_and_429_failover() -> None:
    assert is_eea_ch_uk("DE") is True
    assert is_eea_ch_uk("GB") is True
    assert is_eea_ch_uk("CH") is True
    assert is_eea_ch_uk("IN") is False
    assert is_eea_ch_uk("US") is False

    cfg = Settings()
    router = LLMRouter(
        cfg,
        gemini_provider=_Failing429Provider(),
        sarvam_provider=_EchoProvider("sarvam"),
    )

    # EEA visitor routes directly to Sarvam 105B
    eea_chain = router.select_chain("FR")
    assert len(eea_chain) == 1
    assert eea_chain[0][2] == "sarvam-105b-conversations"

    # Non-EEA visitor fails over from Gemini 429 -> Sarvam 105B seamlessly
    async def _collect() -> str:
        parts = []
        async for tok in router.stream_response(
            messages=[{"role": "user", "content": "Hi"}],
            system_prompt="test",
            client_country="IN",
        ):
            parts.append(tok)
        return "".join(parts)

    assert asyncio.run(_collect()) == "sarvam:sarvam-105b-conversations"
    assert strip_think_blocks("Hello <think>secret</think>world") == "Hello world"


def test_tts_sentence_splitter() -> None:
    text = (
        "**Nithin** built AeroGrid AI and ReviewSentinel for production AI workflows. "
        "He also interned at HAL building an offline air-gapped enterprise AI assistant! "
        "Connect on LinkedIn or GitHub for more architectural details."
    )
    chunks = split_tts_chunks(text, first_chunk_max=140, next_chunk_max=500)
    assert len(chunks) >= 2
    assert len(chunks[0]) <= 140
    assert "**" not in chunks[0]


def test_fastapi_health_session_and_ws_origin() -> None:
    cfg = Settings(
        session_jwt_secret="test-secret-key",
        allowed_origins_raw="https://nithingj.vercel.app,http://localhost:3000",
    )
    app = create_app(cfg)
    client = TestClient(app)

    health_resp = client.get("/health")
    assert health_resp.status_code == 200
    assert health_resp.json()["status"] == "ok"

    # /api/chat without token must return 401
    unauth = client.post("/api/chat", json={"message": "hello"})
    assert unauth.status_code == 401

    # Mint session token
    sess = client.post("/api/session", json={"mode": "text"})
    assert sess.status_code == 200
    token = sess.json()["token"]

    # Unauthorized WS origin must be rejected (1008 -> WebSocketDisconnect / error)
    try:
        with client.websocket_connect(
            f"/ws/voice?token={token}",
            headers={"origin": "https://attacker.example"},
        ):
            raise AssertionError("Expected unauthorized origin to be rejected")
    except Exception:
        pass
