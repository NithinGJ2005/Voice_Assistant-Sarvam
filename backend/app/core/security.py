"""Security, Turnstile, JWT session tokens, Upstash Redis rate/spend caps, and PII scrubbing."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import re
import time
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any

import httpx

from app.config import Settings

IST = timezone(timedelta(hours=5, minutes=30))
_EMAIL_RE = re.compile(r"[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+")
_PHONE_RE = re.compile(r"(?:\+?\d{1,3}[\s-]?)?\b\d{10}\b")


def _b64url_encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _b64url_decode(data: str) -> bytes:
    padding = "=" * (-len(data) % 4)
    return base64.urlsafe_b64decode(data + padding)


def verify_proxy_secret(provided: str | None, expected: str) -> bool:
    """Constant-time check for X-Proxy-Secret when PROXY_SHARED_SECRET is configured."""
    if not expected:
        return True
    if not provided:
        return False
    return hmac.compare_digest(provided.strip(), expected.strip())


def extract_client_ip(remote_host: str | None, x_forwarded_for: str | None) -> str:
    """Extract client IP behind Render using the right-most proxy-appended hop if present."""
    if x_forwarded_for:
        parts = [p.strip() for p in x_forwarded_for.split(",") if p.strip()]
        if parts:
            return parts[-1]
    return remote_host or "unknown"


def verify_origin(origin: str | None, allowed_origins: list[str]) -> bool:
    """Validate HTTP/WebSocket Origin header against the allowlist."""
    if not origin:
        return False
    normalized = origin.rstrip("/")
    return any(normalized == allowed.rstrip("/") for allowed in allowed_origins)


def create_session_token(
    secret: str,
    ip: str,
    ttl_seconds: int = 600,
    session_id: str | None = None,
    region_requires_sarvam: bool = False,
) -> tuple[str, str]:
    """Mint a short-lived HS256 JWT containing session_id, ip_hash, and EEA/CH/UK flag."""
    sid = session_id or str(uuid.uuid4())
    now = int(time.time())
    header = _b64url_encode(json.dumps({"alg": "HS256", "typ": "JWT"}).encode())
    payload = _b64url_encode(
        json.dumps(
            {
                "sub": sid,
                "ip_hash": hashlib.sha256(ip.encode()).hexdigest()[:16],
                "region_requires_sarvam": bool(region_requires_sarvam),
                "iat": now,
                "exp": now + ttl_seconds,
            }
        ).encode()
    )
    signing_input = f"{header}.{payload}".encode()
    sig = _b64url_encode(hmac.new(secret.encode(), signing_input, hashlib.sha256).digest())
    return f"{header}.{payload}.{sig}", sid


def verify_session_token(token: str, secret: str) -> dict[str, Any] | None:
    """Verify HS256 JWT signature and expiration; return payload or None."""
    try:
        parts = token.split(".")
        if len(parts) != 3:
            return None
        header_b64, payload_b64, sig_b64 = parts
        signing_input = f"{header_b64}.{payload_b64}".encode()
        expected_sig = _b64url_encode(
            hmac.new(secret.encode(), signing_input, hashlib.sha256).digest()
        )
        if not hmac.compare_digest(sig_b64, expected_sig):
            return None
        payload = json.loads(_b64url_decode(payload_b64))
        if int(payload.get("exp", 0)) < int(time.time()):
            return None
        return payload
    except Exception:
        return None


async def verify_turnstile(
    token: str | None,
    remote_ip: str,
    secret_key: str,
    dev_skip: bool = False,
) -> bool:
    """Verify Cloudflare Turnstile token; bypass only when dev_skip is True or secret is unset."""
    if dev_skip or not secret_key:
        return True
    if not token:
        return False
    async with httpx.AsyncClient(timeout=5.0) as client:
        resp = await client.post(
            "https://challenges.cloudflare.com/turnstile/v0/siteverify",
            data={"secret": secret_key, "response": token, "remoteip": remote_ip},
        )
        if resp.status_code != 200:
            return False
        return bool(resp.json().get("success"))


def scrub_pii(text: str) -> str:
    """Strip email and phone patterns from anonymized telemetry."""
    text = _EMAIL_RE.sub("[REDACTED_EMAIL]", text)
    return _PHONE_RE.sub("[REDACTED_PHONE]", text)


def ist_date_key() -> str:
    """Return YYYY-MM-DD in IST (UTC+5:30) for daily spend/rate buckets."""
    return datetime.now(IST).strftime("%Y-%m-%d")


class SpendAndRateStore:
    """Upstash Redis REST store with local in-memory fallback for dev/tests."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self._mem_counters: dict[str, int] = {}
        self._mem_flags: dict[str, str] = {}
        self._mem_histories: dict[str, list[dict[str, str]]] = {}

    @property
    def _use_redis(self) -> bool:
        return bool(
            self.settings.upstash_redis_rest_url and self.settings.upstash_redis_rest_token
        )

    async def _redis_cmd(self, *parts: str | int) -> Any:
        url = self.settings.upstash_redis_rest_url.rstrip("/")
        headers = {"Authorization": f"Bearer {self.settings.upstash_redis_rest_token}"}
        async with httpx.AsyncClient(timeout=4.0) as client:
            resp = await client.post(url, headers=headers, json=list(parts))
            resp.raise_for_status()
            return resp.json().get("result")

    async def incr_with_ttl(self, key: str, amount: int, ttl_seconds: int) -> int:
        if not self._use_redis:
            new_val = self._mem_counters.get(key, 0) + amount
            self._mem_counters[key] = new_val
            return new_val
        new_val = int(await self._redis_cmd("INCRBY", key, amount))
        if new_val == amount:
            await self._redis_cmd("EXPIRE", key, ttl_seconds)
        return new_val

    async def get_int(self, key: str) -> int:
        if not self._use_redis:
            return self._mem_counters.get(key, 0)
        val = await self._redis_cmd("GET", key)
        return int(val) if val is not None else 0

    async def set_flag(self, key: str, value: str, ttl_seconds: int = 3600) -> None:
        if not self._use_redis:
            self._mem_flags[key] = value
            return
        await self._redis_cmd("SET", key, value, "EX", ttl_seconds)

    async def get_flag(self, key: str) -> str | None:
        if not self._use_redis:
            return self._mem_flags.get(key)
        return await self._redis_cmd("GET", key)

    async def check_and_record_text_turn(self, ip: str) -> bool:
        """Enforce 20 text turns/hour per IP."""
        hour_bucket = datetime.now(IST).strftime("%Y-%m-%d-%H")
        key = f"rl:text:{ip}:{hour_bucket}"
        count = await self.incr_with_ttl(key, 1, 3600)
        return count <= self.settings.max_text_turns_per_hour

    async def check_and_record_voice_session(self, ip: str) -> bool:
        """Enforce 3 voice sessions/day per IP."""
        key = f"rl:voice:{ip}:{ist_date_key()}"
        count = await self.incr_with_ttl(key, 1, 86400)
        return count <= self.settings.max_voice_sessions_per_day

    async def record_stt_bytes(self, pcm_bytes: int) -> int:
        """Meter 16 kHz Int16 mono PCM bytes at configurable stt_paise_per_min."""
        paise = max(1, round((pcm_bytes / 32000.0) * (self.settings.stt_paise_per_min / 60.0)))
        key = f"spend:{ist_date_key()}"
        return await self.incr_with_ttl(key, paise, 90000)

    async def record_tts_chars(self, char_count: int) -> int:
        """Meter Bulbul v4 Flash at configurable tts_paise_per_1k_chars."""
        paise = max(1, round(char_count * (self.settings.tts_paise_per_1k_chars / 1000.0)))
        key = f"spend:{ist_date_key()}"
        return await self.incr_with_ttl(key, paise, 90000)

    async def is_voice_allowed(self) -> bool:
        """Check global VOICE_ENABLED flag, daily spend cap, and Sarvam 402 breaker."""
        if not self.settings.voice_enabled:
            return False
        if await self.get_flag("circuit:sarvam_unavailable") == "1":
            return False
        spent = await self.get_int(f"spend:{ist_date_key()}")
        return spent < self.settings.daily_spend_cap_paise

    async def trip_sarvam_circuit(self, ttl_seconds: int = 3600) -> None:
        """Trip Sarvam 402 circuit breaker to route clients to Browser Web Speech."""
        await self.set_flag("circuit:sarvam_unavailable", "1", ttl_seconds)

    async def acquire_ws_slot(self, ip: str) -> bool:
        """Enforce max 1 concurrent WebSocket per IP."""
        key = f"ws_active:{ip}"
        count = await self.incr_with_ttl(key, 1, self.settings.max_session_voice_seconds + 60)
        if count > self.settings.max_concurrent_ws_per_ip:
            await self.incr_with_ttl(key, -1, self.settings.max_session_voice_seconds + 60)
            return False
        return True

    async def release_ws_slot(self, ip: str) -> None:
        """Release an active WebSocket slot for an IP."""
        key = f"ws_active:{ip}"
        current = await self.get_int(key)
        if current > 0:
            await self.incr_with_ttl(key, -1, self.settings.max_session_voice_seconds + 60)

    async def get_history(self, session_id: str) -> list[dict[str, str]]:
        """Load sliding 10-turn message history from Redis (or RAM fallback)."""
        if not self._use_redis:
            return list(self._mem_histories.get(session_id, []))
        raw = await self._redis_cmd("GET", f"hist:{session_id}")
        if not raw:
            return []
        try:
            return json.loads(raw)
        except json.JSONDecodeError:
            return []

    async def save_history(self, session_id: str, messages: list[dict[str, str]]) -> None:
        """Persist sliding 10-turn (20-message) history with 30-min TTL."""
        trimmed = messages[-20:]
        if not self._use_redis:
            self._mem_histories[session_id] = trimmed
            return
        await self._redis_cmd(
            "SET",
            f"hist:{session_id}",
            json.dumps(trimmed, ensure_ascii=False),
            "EX",
            self.settings.history_ttl_seconds,
        )

    async def trim_last_assistant_reply(self, session_id: str, spoken_prefix: str) -> None:
        """Trim unspoken assistant text from session history after barge-in."""
        history = await self.get_history(session_id)
        if history and history[-1].get("role") == "assistant":
            history[-1]["content"] = spoken_prefix.strip()
            await self.save_history(session_id, history)
