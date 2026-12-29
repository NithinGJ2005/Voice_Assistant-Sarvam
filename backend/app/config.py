"""Application configuration with environment-backed settings."""

from __future__ import annotations

import os
from functools import lru_cache
from typing import Literal

from pydantic import BaseModel, Field


class Settings(BaseModel):
    """Runtime configuration loaded from environment variables."""

    # Provider API keys (server-side only)
    sarvam_api_key: str = Field(default_factory=lambda: os.getenv("SARVAM_API_KEY", ""))
    sarvam_pronunciation_dict_id: str = Field(
        default_factory=lambda: os.getenv("SARVAM_PRONUNCIATION_DICT_ID", "")
    )
    gemini_api_key: str = Field(default_factory=lambda: os.getenv("GEMINI_API_KEY", ""))

    # Upstash Redis REST
    upstash_redis_rest_url: str = Field(
        default_factory=lambda: os.getenv("UPSTASH_REDIS_REST_URL", "")
    )
    upstash_redis_rest_token: str = Field(
        default_factory=lambda: os.getenv("UPSTASH_REDIS_REST_TOKEN", "")
    )

    # Security & Origin Lock
    allowed_origins_raw: str = Field(
        default_factory=lambda: os.getenv(
            "ALLOWED_ORIGINS", "https://nithingj.vercel.app,http://localhost:3000"
        )
    )
    session_jwt_secret: str = Field(
        default_factory=lambda: os.getenv("SESSION_JWT_SECRET", "dev-insecure-secret-change-me")
    )
    turnstile_secret_key: str = Field(
        default_factory=lambda: os.getenv("TURNSTILE_SECRET_KEY", "")
    )
    dev_skip_turnstile: bool = Field(
        default_factory=lambda: os.getenv("DEV_SKIP_TURNSTILE", "false").lower() == "true"
    )
    # Optional shared secret between Vercel Next.js proxy route and Render POST /api/session
    proxy_shared_secret: str = Field(
        default_factory=lambda: os.getenv("PROXY_SHARED_SECRET", "")
    )
    app_env: str = Field(
        default_factory=lambda: os.getenv(
            "APP_ENV", os.getenv("ENVIRONMENT", "development")
        ).lower()
    )

    # Architecture C-1 Model & Routing Flags
    primary_llm: Literal["gemini", "sarvam"] = Field(
        default_factory=lambda: os.getenv("PRIMARY_LLM", "gemini")  # type: ignore[arg-type]
    )
    gemini_primary_model: str = Field(
        default_factory=lambda: os.getenv("GEMINI_PRIMARY_MODEL", "gemini-3.5-flash-lite")
    )
    gemini_backup_model: str = Field(
        default_factory=lambda: os.getenv("GEMINI_BACKUP_MODEL", "gemini-3.1-flash-lite")
    )
    sarvam_llm_model: str = Field(
        default_factory=lambda: os.getenv("SARVAM_LLM_MODEL", "sarvam-105b-conversations")
    )
    sarvam_stt_model: str = Field(
        default_factory=lambda: os.getenv("SARVAM_STT_MODEL", "saaras:v4")
    )
    sarvam_tts_model: str = Field(
        default_factory=lambda: os.getenv("SARVAM_TTS_MODEL", "bulbul:v4-flash")
    )
    sarvam_tts_speaker_en: str = Field(
        default_factory=lambda: os.getenv("SARVAM_TTS_SPEAKER_EN", "shubh")
    )
    sarvam_tts_speaker_kn: str = Field(
        default_factory=lambda: os.getenv("SARVAM_TTS_SPEAKER_KN", "kavya")
    )

    # Spend Protection & Kill-Switch (paise: 100 paise = 1 INR; default Rs 15/day)
    daily_spend_cap_paise: int = Field(
        default_factory=lambda: int(os.getenv("DAILY_SPEND_CAP_PAISE", "1500"))
    )
    # Configurable unit rates (avoid hardcoded assumptions as intro pricing expires)
    stt_paise_per_min: float = Field(
        default_factory=lambda: float(os.getenv("STT_PAISE_PER_MIN", "49"))
    )
    tts_paise_per_1k_chars: float = Field(
        default_factory=lambda: float(os.getenv("TTS_PAISE_PER_1K_CHARS", "200"))
    )
    # Sarvam STT FAQ notes +10% LID surcharge for language_code="auto"
    stt_use_auto_lid: bool = Field(
        default_factory=lambda: os.getenv("STT_USE_AUTO_LID", "true").lower() == "true"
    )
    # Keep false so off-topic/canned voice deflections never burn live Bulbul TTS credits
    allow_live_tts_for_canned: bool = Field(
        default_factory=lambda: os.getenv("ALLOW_LIVE_TTS_FOR_CANNED", "false").lower() == "true"
    )
    voice_enabled: bool = Field(
        default_factory=lambda: os.getenv("VOICE_ENABLED", "true").lower() == "true"
    )
    environment: str = Field(
        default_factory=lambda: os.getenv("ENVIRONMENT", "development")
    )

    # Rate Limits & Session Ceilings
    max_voice_sessions_per_day: int = 3
    max_text_turns_per_hour: int = 20
    max_concurrent_ws_per_ip: int = 1
    max_session_voice_seconds: int = 300
    max_session_turns: int = 15
    max_audio_turn_seconds: int = 25
    max_assistant_voice_chars: int = 400
    session_ttl_seconds: int = 600  # 10-minute short-lived JWT
    history_ttl_seconds: int = 1800  # 30-minute sliding session memory in Redis
    # Strict upstream timeouts
    llm_ttft_timeout_s: float = 8.0
    tts_chunk_timeout_s: float = 6.0
    stt_turn_timeout_s: float = 15.0

    @property
    def is_production(self) -> bool:
        return self.app_env == "production" or os.getenv("RENDER", "").lower() == "true"

    def validate_production_safety(self) -> list[str]:
        """Return warning messages; raise RuntimeError on unsafe production config."""
        warnings: list[str] = []
        if self.is_production:
            if self.dev_skip_turnstile:
                raise RuntimeError("Unsafe production config: DEV_SKIP_TURNSTILE cannot be true.")
            secret = self.session_jwt_secret.strip()
            if (
                not secret
                or "change-me" in secret.lower()
                or "replace_with" in secret.lower()
                or len(secret) < 24
            ):
                raise RuntimeError(
                    "Unsafe production config: SESSION_JWT_SECRET must be at least 24 random chars."
                )
            origins = self.allowed_origins
            if not origins or any(o == "*" for o in origins):
                raise RuntimeError(
                    "Unsafe production config: ALLOWED_ORIGINS must be explicit and never contain '*'."
                )
            if not self.sarvam_api_key:
                warnings.append("SARVAM_API_KEY is unset in production.")
            if not self.gemini_api_key:
                warnings.append("GEMINI_API_KEY is unset in production.")
            if not self.upstash_redis_rest_url:
                warnings.append("UPSTASH_REDIS_REST_URL is unset; falling back to in-memory caps.")
        return warnings

    @property
    def allowed_origins(self) -> list[str]:
        return [o.strip() for o in self.allowed_origins_raw.split(",") if o.strip()]


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached Settings instance."""
    return Settings()
