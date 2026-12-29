"""PII-stripped structured JSON latency telemetry for voice & text turns."""

from __future__ import annotations

import json
import logging
import time
from dataclasses import asdict, dataclass, field

from app.core.security import scrub_pii

logger = logging.getLogger("portfolio_assistant.telemetry")


@dataclass
class TurnLatencyMetrics:
    """Millisecond timestamps for a single voice/text turn."""

    session_id: str
    mode: str  # "voice" | "text"
    language: str
    provider: str = ""
    fallback_tier: int = 1
    estimated_paise: float = 0.0
    llm_skipped: bool = False
    tts_cached: bool = False
    route_reason: str = ""
    t_start: float = field(default_factory=time.monotonic)
    t_speech_end_ms: float | None = None
    t_stt_final_ms: float | None = None
    t_llm_first_token_ms: float | None = None
    t_tts_first_byte_ms: float | None = None
    note: str = ""

    def mark_speech_end(self) -> None:
        self.t_speech_end_ms = round((time.monotonic() - self.t_start) * 1000, 1)

    def mark_stt_final(self) -> None:
        self.t_stt_final_ms = round((time.monotonic() - self.t_start) * 1000, 1)

    def mark_llm_first_token(self) -> None:
        if self.t_llm_first_token_ms is None:
            self.t_llm_first_token_ms = round((time.monotonic() - self.t_start) * 1000, 1)

    def mark_tts_first_byte(self) -> None:
        if self.t_tts_first_byte_ms is None:
            self.t_tts_first_byte_ms = round((time.monotonic() - self.t_start) * 1000, 1)

    def to_json(self) -> str:
        payload = asdict(self)
        payload.pop("t_start", None)
        payload["note"] = scrub_pii(self.note)
        return json.dumps(payload, ensure_ascii=False)

    def emit(self) -> None:
        logger.info(self.to_json())
