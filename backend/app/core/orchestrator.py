"""Conversation orchestrator: session memory, Voice<->Text switching, and barge-in."""

from __future__ import annotations

import asyncio
import re
from collections.abc import AsyncIterator, Awaitable, Callable
from dataclasses import dataclass, field
from typing import Any, Literal

from app.config import Settings
from app.core.security import SpendAndRateStore
from app.kb.loader import build_system_prompt, sanitize_user_utterance
from app.providers.llm_router import LLMRouter, QuotaExhaustedError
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
class SessionState:
    """In-memory sliding-window session state shared across Voice and Text turns."""

    session_id: str
    active_language: Literal["en-IN", "kn-IN"] = "en-IN"
    output_mode: Literal["voice", "text"] = "voice"
    messages: list[dict[str, str]] = field(default_factory=list)
    turn_count: int = 0
    active_task: asyncio.Task[None] | None = None

    def append_turn(self, user_text: str, assistant_text: str) -> None:
        self.messages.append({"role": "user", "content": user_text})
        self.messages.append({"role": "assistant", "content": assistant_text})
        # Keep sliding 10-turn (20-message) window
        if len(self.messages) > 20:
            self.messages = self.messages[-20:]
        self.turn_count += 1


class ConversationOrchestrator:
    """Coordinates LLM streaming, TTS synthesis, spend metering, and barge-in."""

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
        self._sessions: dict[str, SessionState] = {}

    def get_or_create_session(self, session_id: str) -> SessionState:
        if session_id not in self._sessions:
            self._sessions[session_id] = SessionState(session_id=session_id)
        return self._sessions[session_id]

    async def cancel_active_turn(self, session_id: str) -> None:
        """Cancel any in-flight LLM/TTS task immediately on barge-in."""
        state = self._sessions.get(session_id)
        if state and state.active_task and not state.active_task.done():
            state.active_task.cancel()
            try:
                await state.active_task
            except asyncio.CancelledError:
                pass
            state.active_task = None

    async def stream_text_turn(
        self,
        session_id: str,
        user_text: str,
        language: Literal["en-IN", "kn-IN"] = "en-IN",
        client_country: str | None = None,
    ) -> AsyncIterator[str]:
        """Stream a text-mode turn and record it in shared session history."""
        state = self.get_or_create_session(session_id)
        state.active_language = language
        state.output_mode = "text"

        sanitized = sanitize_user_utterance(user_text)
        history = [*state.messages, {"role": "user", "content": sanitized}]
        system_prompt = build_system_prompt(output_mode="text", language=language)

        collected: list[str] = []
        async for token in self.llm_router.stream_response(
            messages=history,
            system_prompt=system_prompt,
            client_country=client_country,
        ):
            collected.append(token)
            yield token

        full_reply = "".join(collected).strip()
        if full_reply:
            state.append_turn(user_text, full_reply)

    async def run_voice_turn(
        self,
        session_id: str,
        user_text: str,
        language: Literal["en-IN", "kn-IN"],
        send_json: Callable[[dict[str, Any]], Awaitable[None]],
        send_bytes: Callable[[bytes], Awaitable[None]],
        client_country: str | None = None,
    ) -> None:
        """Execute a voice turn: LLM -> sentence-chunked Bulbul TTS -> WS out."""
        state = self.get_or_create_session(session_id)
        state.active_language = language
        state.output_mode = "voice"

        if state.turn_count >= self.settings.max_session_turns:
            await send_json(
                {"type": "error", "code": "session_turn_limit", "message": "15-turn session limit reached."}
            )
            return

        sanitized = sanitize_user_utterance(user_text)
        history = [*state.messages, {"role": "user", "content": sanitized}]
        system_prompt = build_system_prompt(output_mode="voice", language=language)

        collected: list[str] = []
        async for token in self.llm_router.stream_response(
            messages=history,
            system_prompt=system_prompt,
            client_country=client_country,
        ):
            collected.append(token)
            await send_json({"type": "assistant.delta", "text": token})

        full_reply = truncate_at_sentence(
            "".join(collected).strip(),
            max_chars=self.settings.max_assistant_voice_chars,
        )
        if not full_reply:
            return

        state.append_turn(user_text, full_reply)
        await send_json({"type": "assistant.final", "text": full_reply})

        # Check spend cap / circuit breaker before calling Bulbul TTS
        if not await self.store.is_voice_allowed():
            await send_json({"type": "mode", "mode": "browser_voice_fallback"})
            return

        try:
            chunks = split_tts_chunks(full_reply)
            for chunk in chunks:
                await self.store.record_tts_chars(len(chunk))
                async for audio_bytes in self.tts_client.stream_chunk(chunk, language=language):
                    await send_bytes(audio_bytes)
            await send_json({"type": "tts.done"})
        except QuotaExhaustedError:
            await self.store.trip_sarvam_circuit()
            await send_json({"type": "mode", "mode": "browser_voice_fallback"})
