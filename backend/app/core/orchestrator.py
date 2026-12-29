"""Conversation orchestrator: deterministic topic router, Redis memory, Voice<->Text, and barge-in."""

from __future__ import annotations

import asyncio
import re
from collections.abc import AsyncIterator, Awaitable, Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal

from app.config import Settings
from app.core.canned_responses import get_canned_reply
from app.core.security import SpendAndRateStore
from app.core.telemetry import TurnLatencyMetrics
from app.core.topic_router import route_query
from app.kb.loader import (
    build_system_prompt,
    generate_follow_ups,
    sanitize_user_utterance,
)
from app.providers.base import QuotaExceeded402
from app.providers.llm_router import LLMRouter
from app.providers.tts_sarvam import SarvamTTSClient, split_tts_chunks

_SENTENCE_BOUNDARY_RE = re.compile(r"[.!?।]\s")
CANNED_AUDIO_DIR = Path(__file__).resolve().parents[1] / "assets" / "canned"


def truncate_at_sentence(text: str, max_chars: int = 400) -> str:
    """Truncate assistant voice text cleanly at a sentence boundary <= max_chars."""
    if len(text) <= max_chars:
        return text
    snippet = text[:max_chars]
    matches = list(_SENTENCE_BOUNDARY_RE.finditer(snippet))
    if matches:
        return snippet[: matches[-1].end()].strip()
    return snippet.rsplit(" ", 1)[0].strip()


@dataclass
class SessionRuntime:
    """Per-session runtime handles for task cancellation and barge-in trimming."""

    session_id: str
    active_language: Literal["en-IN", "kn-IN"] = "en-IN"
    output_mode: Literal["voice", "text"] = "voice"
    turn_count: int = 0
    active_task: asyncio.Task[None] | None = None
    spoken_buffer: str = ""


class ConversationOrchestrator:
    """Coordinates deterministic topic router, LLM streaming, TTS synthesis, Redis history, and barge-in."""

    def __init__(
        self,
        settings: Settings,
        store: SpendAndRateStore,
        llm_router: LLMRouter,
        tts_client: SarvamTTSClient,
    ) -> None:
        self.settings = settings
        self.store = store
        self.llm_router = llm_router
        self.tts_client = tts_client
        self._sessions: dict[str, SessionRuntime] = {}
        self._llm_semaphore = asyncio.Semaphore(10)

    def get_or_create_session(self, session_id: str) -> SessionRuntime:
        if session_id not in self._sessions:
            self._sessions[session_id] = SessionRuntime(session_id=session_id)
        return self._sessions[session_id]

    async def cancel_active_turn(self, session_id: str) -> None:
        """Cancel any in-flight LLM/TTS task immediately on barge-in and trim unspoken text."""
        runtime = self._sessions.get(session_id)
        if not runtime:
            return
        if runtime.active_task and not runtime.active_task.done():
            runtime.active_task.cancel()
            try:
                await runtime.active_task
            except asyncio.CancelledError:
                pass
            runtime.active_task = None
            if runtime.spoken_buffer:
                await self.store.trim_last_assistant_reply(session_id, runtime.spoken_buffer)
                runtime.spoken_buffer = ""

    async def stream_text_turn_events(
        self,
        session_id: str,
        user_text: str,
        language: Literal["en-IN", "kn-IN"] = "en-IN",
        client_country: str | None = None,
        region_requires_sarvam: bool = False,
    ) -> AsyncIterator[dict[str, Any]]:
        """Stream structured SSE-ready events with zero-cost deterministic pre-routing."""
        runtime = self.get_or_create_session(session_id)
        runtime.active_language = language
        runtime.output_mode = "text"

        history = await self.store.get_history(session_id)
        decision = route_query(user_text, lang_hint=language, has_history=bool(history))
        metrics = TurnLatencyMetrics(
            session_id=session_id,
            mode="text",
            language=language,
            route_reason=decision.reason,
        )

        if decision.action == "canned" and decision.response_key:
            reply = get_canned_reply(decision.response_key, decision.language)
            metrics.llm_skipped = True
            metrics.provider = "canned"
            metrics.emit()
            yield {
                "delta": reply.text,
                "llm_skipped": True,
                "route_reason": decision.reason,
            }
            yield {
                "follow_ups": list(reply.follow_ups),
                "llm_skipped": True,
                "route_reason": decision.reason,
            }
            return

        sanitized = sanitize_user_utterance(user_text)
        prompt_messages = [*history, {"role": "user", "content": sanitized}]
        system_prompt = build_system_prompt(output_mode="text", language=language)

        collected: list[str] = []
        async with self._llm_semaphore:
            async for token in self.llm_router.stream_response(
                messages=prompt_messages,
                system_prompt=system_prompt,
                client_country=client_country,
                ttft_timeout_s=self.settings.llm_ttft_timeout_s,
                region_requires_sarvam=region_requires_sarvam,
            ):
                metrics.mark_llm_first_token()
                collected.append(token)
                yield {"delta": token}

        full_reply = "".join(collected).strip()
        if full_reply:
            history.append({"role": "user", "content": user_text})
            history.append({"role": "assistant", "content": full_reply})
            await self.store.save_history(session_id, history)
            runtime.turn_count += 1
        yield {
            "follow_ups": generate_follow_ups(user_text, language),
            "llm_skipped": False,
            "route_reason": decision.reason,
        }
        metrics.emit()

    async def stream_text_turn(
        self,
        session_id: str,
        user_text: str,
        language: Literal["en-IN", "kn-IN"] = "en-IN",
        client_country: str | None = None,
        region_requires_sarvam: bool = False,
    ) -> AsyncIterator[str]:
        """Yield text deltas only (backwards-compatible wrapper)."""
        async for event in self.stream_text_turn_events(
            session_id=session_id,
            user_text=user_text,
            language=language,
            client_country=client_country,
            region_requires_sarvam=region_requires_sarvam,
        ):
            if "delta" in event:
                yield event["delta"]

    async def run_voice_turn(
        self,
        session_id: str,
        user_text: str,
        language: Literal["en-IN", "kn-IN"],
        send_json: Callable[[dict[str, Any]], Awaitable[None]],
        send_bytes: Callable[[bytes], Awaitable[None]],
        client_country: str | None = None,
        region_requires_sarvam: bool = False,
    ) -> None:
        """Execute a voice turn with deterministic zero-cost pre-routing before LLM/TTS."""
        runtime = self.get_or_create_session(session_id)
        runtime.active_language = language
        runtime.output_mode = "voice"
        runtime.spoken_buffer = ""

        metrics = TurnLatencyMetrics(session_id=session_id, mode="voice", language=language)
        metrics.mark_stt_final()

        if runtime.turn_count >= self.settings.max_session_turns:
            await send_json(
                {
                    "type": "error",
                    "code": "session_turn_limit",
                    "message": "15-turn session limit reached.",
                }
            )
            return

        history = await self.store.get_history(session_id)
        decision = route_query(user_text, lang_hint=language, has_history=bool(history))
        metrics.route_reason = decision.reason

        if decision.action == "canned" and decision.response_key:
            reply = get_canned_reply(decision.response_key, decision.language)
            metrics.llm_skipped = True
            metrics.provider = "canned"
            await send_json(
                {
                    "type": "assistant.final",
                    "text": reply.text,
                    "follow_ups": list(reply.follow_ups),
                    "llm_skipped": True,
                    "route_reason": decision.reason,
                }
            )

            # Check static pre-cached MP3 first (Rs 0.00 live TTS cost)
            cached_mp3 = CANNED_AUDIO_DIR / f"{reply.audio_key}_{decision.language}.mp3"
            if cached_mp3.exists():
                metrics.tts_cached = True
                metrics.mark_tts_first_byte()
                await send_bytes(cached_mp3.read_bytes())
                await send_json({"type": "tts.done"})
                metrics.emit()
                return

            # Protect Bulbul credits unless explicitly opted in
            if not self.settings.allow_live_tts_for_canned:
                await send_json({"type": "canned_voice_fallback", "text": reply.voice_text})
                metrics.emit()
                return

            if not await self.store.is_voice_allowed():
                await send_json({"type": "mode_change", "mode": "browser_voice_fallback"})
                metrics.emit()
                return

            try:
                tts_lang: Literal["en-IN", "kn-IN"] = (
                    "kn-IN" if decision.language == "kn" else "en-IN"
                )
                await self.store.record_tts_chars(len(reply.voice_text))
                async for audio_bytes in self.tts_client.stream_chunk(
                    reply.voice_text, language=tts_lang
                ):
                    metrics.mark_tts_first_byte()
                    await send_bytes(audio_bytes)
                await send_json({"type": "tts.done"})
            except QuotaExceeded402:
                await self.store.trip_sarvam_circuit()
                await send_json({"type": "mode_change", "mode": "browser_voice_fallback"})
            finally:
                metrics.emit()
            return

        sanitized = sanitize_user_utterance(user_text)
        prompt_messages = [*history, {"role": "user", "content": sanitized}]
        system_prompt = build_system_prompt(output_mode="voice", language=language)

        collected: list[str] = []
        async with self._llm_semaphore:
            async for token in self.llm_router.stream_response(
                messages=prompt_messages,
                system_prompt=system_prompt,
                client_country=client_country,
                ttft_timeout_s=self.settings.llm_ttft_timeout_s,
                region_requires_sarvam=region_requires_sarvam,
            ):
                metrics.mark_llm_first_token()
                collected.append(token)
                await send_json({"type": "assistant.delta", "text": token})

        full_reply = truncate_at_sentence(
            "".join(collected).strip(),
            max_chars=self.settings.max_assistant_voice_chars,
        )
        if not full_reply:
            return

        history.append({"role": "user", "content": user_text})
        history.append({"role": "assistant", "content": full_reply})
        await self.store.save_history(session_id, history)
        runtime.turn_count += 1

        follow_ups = generate_follow_ups(user_text, language)
        await send_json(
            {
                "type": "assistant.final",
                "text": full_reply,
                "follow_ups": follow_ups,
                "llm_skipped": False,
                "route_reason": decision.reason,
            }
        )

        if not await self.store.is_voice_allowed():
            await send_json({"type": "mode_change", "mode": "browser_voice_fallback"})
            metrics.emit()
            return

        try:
            chunks = split_tts_chunks(full_reply)
            for chunk in chunks:
                await self.store.record_tts_chars(len(chunk))
                async for audio_bytes in self.tts_client.stream_chunk(chunk, language=language):
                    metrics.mark_tts_first_byte()
                    await send_bytes(audio_bytes)
                runtime.spoken_buffer = f"{runtime.spoken_buffer} {chunk}".strip()
            await send_json({"type": "tts.done"})
        except QuotaExceeded402:
            await self.store.trip_sarvam_circuit()
            await send_json({"type": "mode_change", "mode": "browser_voice_fallback"})
        finally:
            runtime.spoken_buffer = ""
            metrics.emit()
