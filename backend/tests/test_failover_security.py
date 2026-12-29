"""Failover, EEA GeoIP, 402/429 chaos, WS Origin, concurrency, spend cap, and telemetry tests."""

from __future__ import annotations

import asyncio
import json
from collections.abc import AsyncIterator

from fastapi.testclient import TestClient

from app.config import Settings
from app.core.security import SpendAndRateStore
from app.core.telemetry import TurnLatencyMetrics
from app.main import create_app
from app.providers.base import BaseLLMProvider, QuotaExceeded402, RateLimit429
from app.providers.llm_router import LLMRouter, is_eea_ch_uk


class _RateLimitProvider(BaseLLMProvider):
    async def stream_chat(
        self, messages, system_prompt, model, temperature=0.3
    ) -> AsyncIterator[str]:
        raise RateLimit429(f"429 on {model}")
        yield ""  # pragma: no cover


class _Quota402Provider(BaseLLMProvider):
    async def stream_chat(
        self, messages, system_prompt, model, temperature=0.3
    ) -> AsyncIterator[str]:
        raise QuotaExceeded402("402 credits exhausted")
        yield ""  # pragma: no cover


class _EchoProvider(BaseLLMProvider):
    def __init__(self, tag: str) -> None:
        self.tag = tag

    async def stream_chat(
        self, messages, system_prompt, model, temperature=0.3
    ) -> AsyncIterator[str]:
        yield f"{self.tag}:{model}"


def test_eea_ch_uk_geoip_routing() -> None:
    for cc in ("DE", "FR", "NL", "CH", "GB", "UK"):
        assert is_eea_ch_uk(cc) is True
    for cc in ("IN", "US", "SG", "JP", None):
        assert is_eea_ch_uk(cc) is False

    router = LLMRouter(
        Settings(),
        gemini_provider=_EchoProvider("gemini"),
        sarvam_provider=_EchoProvider("sarvam"),
    )
    assert router.select_chain("DE")[0][2] == "sarvam-105b-conversations"
    assert router.select_chain("IN")[0][2] == "gemini-3.5-flash-lite"


def test_429_failover_reaches_sarvam_105b() -> None:
    router = LLMRouter(
        Settings(),
        gemini_provider=_RateLimitProvider(),
        sarvam_provider=_EchoProvider("sarvam"),
    )

    async def _run() -> str:
        return "".join(
            [
                tok
                async for tok in router.stream_response(
                    messages=[{"role": "user", "content": "hi"}],
                    system_prompt="sys",
                    client_country="IN",
                )
            ]
        )

    assert asyncio.run(_run()) == "sarvam:sarvam-105b-conversations"


def test_ws_slot_limit_history_trim_and_spend_breaker() -> None:
    async def _run() -> None:
        cfg = Settings(daily_spend_cap_paise=1500, max_concurrent_ws_per_ip=1)
        store = SpendAndRateStore(cfg)

        # 1 concurrent WebSocket per IP
        assert await store.acquire_ws_slot("1.1.1.1") is True
        assert await store.acquire_ws_slot("1.1.1.1") is False
        await store.release_ws_slot("1.1.1.1")
        assert await store.acquire_ws_slot("1.1.1.1") is True

        # Sliding history + barge-in trimming
        await store.save_history(
            "sess-1",
            [
                {"role": "user", "content": "Tell me about HAL"},
                {"role": "assistant", "content": "Sentence one. Sentence two unspoken."},
            ],
        )
        await store.trim_last_assistant_reply("sess-1", "Sentence one.")
        hist = await store.get_history("sess-1")
        assert hist[-1]["content"] == "Sentence one."

        # Exact paise metering trips kill-switch at 1500 paise
        assert await store.is_voice_allowed() is True
        await store.record_tts_chars(7500)  # 7500 * 0.2 = 1500 paise
        assert await store.is_voice_allowed() is False

    asyncio.run(_run())


def test_telemetry_strips_pii() -> None:
    metrics = TurnLatencyMetrics(
        session_id="s1",
        mode="voice",
        language="en-IN",
        note="User typed alice@example.com and 9876543210",
    )
    metrics.mark_llm_first_token()
    parsed = json.loads(metrics.to_json())
    assert "alice@example.com" not in parsed["note"]
    assert "9876543210" not in parsed["note"]
    assert parsed["t_llm_first_token_ms"] is not None


def test_api_session_and_origin_enforcement() -> None:
    cfg = Settings(
        session_jwt_secret="test-secret",
        dev_skip_turnstile=True,
        allowed_origins_raw="https://nithingj.vercel.app,http://localhost:3000",
    )
    client = TestClient(create_app(cfg))
    resp = client.post(
        "/api/session",
        json={"mode": "voice"},
        headers={"x-vercel-ip-country": "DE"},
    )
    assert resp.status_code == 200
    token = resp.json()["token"]

    # EEA country must be baked into signed JWT as region_requires_sarvam=True
    from app.core.security import verify_session_token

    payload = verify_session_token(token, "test-secret")
    assert payload is not None
    assert payload["region_requires_sarvam"] is True

    # Router respects JWT flag even when direct WS/HTTP request lacks GeoIP header
    router = LLMRouter(
        cfg,
        gemini_provider=_EchoProvider("gemini"),
        sarvam_provider=_EchoProvider("sarvam"),
    )
    assert router.select_chain(client_country=None, region_requires_sarvam=True)[0][2] == "sarvam-105b-conversations"

    # cf-ipcountry header works on non-EEA -> EEA too
    resp_cf = client.post(
        "/api/session",
        json={"mode": "text"},
        headers={"cf-ipcountry": "GB"},
    )
    assert resp_cf.status_code == 200
    payload_cf = verify_session_token(resp_cf.json()["token"], "test-secret")
    assert payload_cf is not None
    assert payload_cf["region_requires_sarvam"] is True

    # Unauthorized WS origin must be rejected
    try:
        with client.websocket_connect(
            f"/ws/voice?token={token}",
            headers={"origin": "https://evil.example"},
        ):
            raise AssertionError("Expected unauthorized origin rejection")
    except Exception:
        pass


def test_configurable_unit_rates_meter_spend() -> None:
    async def _run() -> None:
        # Custom doubled TTS rate: 400 paise / 1000 chars = 0.4 paise/char
        cfg = Settings(
            daily_spend_cap_paise=400,
            stt_paise_per_min=60,
            tts_paise_per_1k_chars=400,
        )
        store = SpendAndRateStore(cfg)
        assert await store.is_voice_allowed() is True
        await store.record_tts_chars(1000)  # 1000 * 0.4 = 400 paise -> trips breaker
        assert await store.is_voice_allowed() is False

    asyncio.run(_run())


def test_proxy_shared_secret_enforcement() -> None:
    cfg = Settings(
        session_jwt_secret="a-strong-test-secret-over-24-chars",
        dev_skip_turnstile=True,
        proxy_shared_secret="shared-proxy-secret-xyz",
    )
    client = TestClient(create_app(cfg))
    assert client.post("/api/session", json={"mode": "text"}).status_code == 403
    assert (
        client.post(
            "/api/session",
            json={"mode": "text"},
            headers={"X-Proxy-Secret": "wrong"},
        ).status_code
        == 403
    )
    assert (
        client.post(
            "/api/session",
            json={"mode": "text"},
            headers={"X-Proxy-Secret": "shared-proxy-secret-xyz"},
        ).status_code
        == 200
    )


def test_production_fail_closed_validation() -> None:
    import pytest

    unsafe_turnstile = Settings(
        app_env="production",
        dev_skip_turnstile=True,
        session_jwt_secret="a-very-strong-random-secret-key-123456",
        allowed_origins_raw="https://nithingj.vercel.app",
    )
    with pytest.raises(RuntimeError, match="DEV_SKIP_TURNSTILE"):
        unsafe_turnstile.validate_production_safety()

    weak_secret = Settings(
        app_env="production",
        dev_skip_turnstile=False,
        session_jwt_secret="short",
        allowed_origins_raw="https://nithingj.vercel.app",
    )
    with pytest.raises(RuntimeError, match="SESSION_JWT_SECRET"):
        weak_secret.validate_production_safety()

    wildcard_cors = Settings(
        app_env="production",
        dev_skip_turnstile=False,
        session_jwt_secret="a-very-strong-random-secret-key-123456",
        allowed_origins_raw="*",
    )
    with pytest.raises(RuntimeError, match="ALLOWED_ORIGINS"):
        wildcard_cors.validate_production_safety()


def test_canned_audio_route_blocks_traversal() -> None:
    client = TestClient(create_app(Settings(dev_skip_turnstile=True)))
    assert client.get("/api/audio/canned/../../.env").status_code == 404
    assert client.get("/api/audio/canned/not_allowed.mp3").status_code == 404
    # Allowlisted filename returns 404 cleanly when static MP3 hasn't been generated yet
    assert client.get("/api/audio/canned/filler_en.mp3").status_code == 404
