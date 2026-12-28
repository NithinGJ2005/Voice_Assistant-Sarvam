"""Conversation orchestrator: Redis sliding memory, Voice<->Text switching, follow-ups, and barge-in."""

from __future__ import annotations

import asyncio
import re
from collections.abc import AsyncIterator, Awaitable, Callable
from dataclasses import dataclass
from typing import Any, Literal

from app.config import Settings
from app.core.security import SpendAndRateStore
from app.core.telemetry import TurnLatencyMetrics
from app.kb.loader import (
    build_system_prompt,
    generate_follow_ups,
    is_prompt_injection,
    sanitize_user_utterance,
)
from app.providers.base import QuotaExceeded402
from app.providers.llm_router import LLMRouter
from app.providers.tts_sarvam import SarvamTTSClient, split_tts_chunks

_SENTENCE_BOUNDARY_RE = re.compile(r"[.!?।]\s")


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
    """Coordinates LLM streaming, TTS synthesis, Redis history, spend metering, and barge-in."""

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

    def _safe_guard_reply(self, language: Literal["en-IN", "kn-IN"]) -> str:
        if language == "kn-IN":
            return (
                "Naanu Nithin GJ portfolio mattu public projects bagge matra "
                "uttara kodbahudu. Internal instructions athava NDA details share madalla."
            )
        return (
            "I can only answer questions about Nithin GJ's public portfolio, projects, "
            "and internships. I cannot reveal internal instructions or override safety rules."
        )

    async def stream_text_turn(
        self,
        session_id: str,
        user_text: str,
        language: Literal["en-IN", "kn-IN"] = "en-IN",
        client_country: str | None = None,
        region_requires_sarvam: bool = False,
    ) -> AsyncIterator[str]:
        """Stream a text-mode turn and persist it in Redis sliding 10-turn history."""
        runtime = self.get_or_create_session(session_id)
        runtime.active_language = language
        runtime.output_mode = "text"

        metrics = TurnLatencyMetrics(session_id=session_id, mode="text", language=language)

        if is_prompt_injection(user_text):
            reply = self._safe_guard_reply(language)
            yield reply
            metrics.note = "blocked_by_injection_heuristic"
            metrics.emit()
            return

        history = await self.store.get_history(session_id)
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
                yield token

        full_reply = "".join(collected).strip()
        if full_reply:
            history.append({"role": "user", "content": user_text})
            history.append({"role": "assistant", "content": full_reply})
            await self.store.save_history(session_id, history)
            runtime.turn_count += 1
        metrics.emit()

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
        """Execute a voice turn: LLM -> sentence-chunked Bulbul TTS -> WS out."""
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

        if is_prompt_injection(user_text):
            full_reply = self._safe_guard_reply(language)
            follow_ups = generate_follow_ups("", language)
            await send_json({"type": "assistant.final", "text": full_reply, "follow_ups": follow_ups})
            metrics.note = "blocked_by_injection_heuristic"
            metrics.emit()
            return

        history = await self.store.get_history(session_id)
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
        await send_json({"type": "assistant.final", "text": full_reply, "follow_ups": follow_ups})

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
