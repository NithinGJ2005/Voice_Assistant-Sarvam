"""FastAPI application entrypoint: /health, /api/session, /api/chat SSE, and /ws/voice."""

from __future__ import annotations

import asyncio
import json
import time
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any, Literal

from fastapi import (
    FastAPI,
    File,
    Form,
    Header,
    HTTPException,
    Query,
    Request,
    UploadFile,
    WebSocket,
    WebSocketDisconnect,
)
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, StreamingResponse
from pydantic import BaseModel, Field

from app.config import Settings, get_settings
from app.core.canned_responses import CANNED_RESPONSES
from app.core.orchestrator import CANNED_AUDIO_DIR, ConversationOrchestrator
from app.core.security import (
    SpendAndRateStore,
    create_session_token,
    extract_client_ip,
    verify_origin,
    verify_proxy_secret,
    verify_session_token,
    verify_turnstile,
)
from app.kb.loader import generate_follow_ups, load_glossary, load_kb
from app.providers.base import QuotaExceeded402
from app.providers.llm_router import LLMRouter, is_eea_ch_uk
from app.providers.stt_sarvam import SarvamSTTClient
from app.providers.tts_sarvam import SarvamTTSClient


class SessionRequest(BaseModel):
    turnstile_token: str | None = None
    mode: Literal["voice", "text"] = "voice"


class SessionResponse(BaseModel):
    session_id: str
    token: str
    voice_allowed: bool
    expires_in: int


class ChatRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=500)
    language: Literal["en-IN", "kn-IN"] = "en-IN"


def create_app(settings: Settings | None = None) -> FastAPI:
    """Create and configure the FastAPI application."""
    cfg = settings or get_settings()
    store = SpendAndRateStore(cfg)
    llm_router = LLMRouter(cfg)
    stt_client = SarvamSTTClient(cfg)
    tts_client = SarvamTTSClient(cfg)
    orchestrator = ConversationOrchestrator(cfg, store, llm_router, tts_client)

    ALLOWED_CANNED_AUDIO: frozenset[str] = frozenset(
        {
            *(
                f"{reply.audio_key}_{lang}.mp3"
                for bucket in CANNED_RESPONSES.values()
                for lang, reply in bucket.items()
            ),
            "filler_en.mp3",
            "filler_kn.mp3",
        }
    )

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        # Fail-closed production config validation
        import logging

        for msg in cfg.validate_production_safety():
            logging.getLogger("portfolio_assistant").warning(msg)
        # Warm RAM-cached KB and glossary at boot (0 ms retrieval)
        load_kb()
        load_glossary()
        yield

    app = FastAPI(
        title="Nithin GJ Bilingual Portfolio Assistant",
        version="1.0.0",
        lifespan=lifespan,
    )

    app.state.settings = cfg
    app.state.store = store
    app.state.orchestrator = orchestrator

    app.add_middleware(
        CORSMiddleware,
        allow_origins=cfg.allowed_origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type", "x-vercel-ip-country"],
    )

    PREVIEW_HTML = Path(__file__).resolve().parents[2] / "frontend" / "preview" / "index.html"

    @app.get("/")
    async def preview_index():
        """Serve the local same-origin preview UI when present."""
        if PREVIEW_HTML.exists():
            return FileResponse(PREVIEW_HTML)
        return {"service": "Nithin GJ Bilingual Portfolio Assistant", "health": "/health"}

    @app.get("/health")
    async def health() -> dict[str, Any]:
        """Silent cold-start wake-up endpoint."""
        return {
            "status": "ok",
            "voice_allowed": await store.is_voice_allowed(),
            "primary_llm": cfg.primary_llm,
        }

    @app.get("/api/audio/canned/{filename}")
    async def get_canned_audio(filename: str):
        """Serve pre-cached static canned/filler MP3s using a strict allowlist (zero traversal)."""
        if filename not in ALLOWED_CANNED_AUDIO:
            raise HTTPException(status_code=404, detail="Audio clip not found")
        target = (CANNED_AUDIO_DIR / filename).resolve()
        if target.parent != CANNED_AUDIO_DIR.resolve() or not target.exists():
            raise HTTPException(status_code=404, detail="Audio clip not generated")
        return FileResponse(target, media_type="audio/mpeg")

    @app.post("/api/session", response_model=SessionResponse)
    async def create_session(
        request: Request,
        body: SessionRequest,
        x_vercel_ip_country: str | None = Header(default=None),
        cf_ipcountry: str | None = Header(default=None),
        x_proxy_secret: str | None = Header(default=None),
        x_forwarded_for: str | None = Header(default=None),
    ) -> SessionResponse:
        if not verify_proxy_secret(x_proxy_secret, cfg.proxy_shared_secret):
            raise HTTPException(status_code=403, detail="Invalid proxy secret")

        client_ip = extract_client_ip(
            request.client.host if request.client else None,
            x_forwarded_for,
        )
        ok = await verify_turnstile(
            body.turnstile_token,
            client_ip,
            cfg.turnstile_secret_key,
            dev_skip=cfg.dev_skip_turnstile,
        )
        if not ok:
            raise HTTPException(status_code=403, detail="Turnstile verification failed")

        voice_allowed = await store.is_voice_allowed()
        if body.mode == "voice" and voice_allowed:
            if not await store.check_and_record_voice_session(client_ip):
                raise HTTPException(status_code=429, detail="Daily voice session limit reached")

        country = x_vercel_ip_country or cf_ipcountry
        region_requires_sarvam = is_eea_ch_uk(country)
        token, sid = create_session_token(
            secret=cfg.session_jwt_secret,
            ip=client_ip,
            ttl_seconds=cfg.session_ttl_seconds,
            region_requires_sarvam=region_requires_sarvam,
        )
        return SessionResponse(
            session_id=sid,
            token=token,
            voice_allowed=voice_allowed,
            expires_in=cfg.session_ttl_seconds,
        )

    @app.post("/api/chat")
    async def chat_sse(
        request: Request,
        body: ChatRequest,
        authorization: str | None = Header(default=None),
        x_vercel_ip_country: str | None = Header(default=None),
        cf_ipcountry: str | None = Header(default=None),
    ) -> StreamingResponse:
        if not authorization or not authorization.startswith("Bearer "):
            raise HTTPException(status_code=401, detail="Missing session token")
        token = authorization.split(" ", 1)[1].strip()
        payload = verify_session_token(token, cfg.session_jwt_secret)
        if not payload:
            raise HTTPException(status_code=401, detail="Invalid or expired session token")

        client_ip = request.client.host if request.client else "unknown"
        if not await store.check_and_record_text_turn(client_ip):
            raise HTTPException(status_code=429, detail="Hourly text turn limit reached")

        session_id = str(payload["sub"])
        client_country = x_vercel_ip_country or cf_ipcountry
        region_requires_sarvam = bool(payload.get("region_requires_sarvam", False))

        async def event_stream():
            try:
                async for event in orchestrator.stream_text_turn_events(
                    session_id=session_id,
                    user_text=body.message,
                    language=body.language,
                    client_country=client_country,
                    region_requires_sarvam=region_requires_sarvam,
                ):
                    yield f"data: {json.dumps(event, ensure_ascii=False)}\n\n"
                yield "data: [DONE]\n\n"
            except Exception as exc:
                yield f"data: {json.dumps({'error': str(exc)})}\n\n"

        return StreamingResponse(event_stream(), media_type="text/event-stream")

    @app.post("/api/voice/turn")
    async def voice_turn_rest(
        request: Request,
        audio: UploadFile = File(...),
        language: Literal["en-IN", "kn-IN"] = Form(default="en-IN"),
        authorization: str | None = Header(default=None),
        x_vercel_ip_country: str | None = Header(default=None),
    ) -> dict[str, Any]:
        """Turn-based REST fallback for push-to-talk on networks that block WebSockets."""
        if not authorization or not authorization.startswith("Bearer "):
            raise HTTPException(status_code=401, detail="Missing session token")
        token = authorization.split(" ", 1)[1].strip()
        payload = verify_session_token(token, cfg.session_jwt_secret)
        if not payload:
            raise HTTPException(status_code=401, detail="Invalid or expired session token")

        raw_bytes = await audio.read()
        max_bytes = cfg.max_audio_turn_seconds * 32000 + 4096
        if not raw_bytes or len(raw_bytes) > max_bytes:
            raise HTTPException(status_code=400, detail="Audio turn must be between 1 byte and 25 seconds")

        if not await store.is_voice_allowed():
            return {
                "mode_change": "browser_voice_fallback",
                "transcript": "",
                "reply": "",
                "follow_ups": generate_follow_ups("", language),
            }

        await store.record_stt_bytes(len(raw_bytes))
        is_wav = raw_bytes[:4] == b"RIFF"
        try:
            stt_event = await asyncio.wait_for(
                stt_client.transcribe_rest(
                    raw_bytes,
                    is_raw_pcm=not is_wav,
                    language_code="auto",
                    mode="codemix",
                ),
                timeout=cfg.stt_turn_timeout_s,
            )
        except QuotaExceeded402:
            await store.trip_sarvam_circuit()
            return {
                "mode_change": "browser_voice_fallback",
                "transcript": "",
                "reply": "",
                "follow_ups": generate_follow_ups("", language),
            }

        detected_lang: Literal["en-IN", "kn-IN"] = (
            "kn-IN" if stt_event.language_code.startswith("kn") else language
        )
        session_id = str(payload["sub"])
        reply_parts: list[str] = []
        async for delta in orchestrator.stream_text_turn(
            session_id=session_id,
            user_text=stt_event.text,
            language=detected_lang,
            client_country=x_vercel_ip_country,
        ):
            reply_parts.append(delta)

        return {
            "transcript": stt_event.text,
            "language_code": detected_lang,
            "reply": "".join(reply_parts).strip(),
            "follow_ups": generate_follow_ups(stt_event.text, detected_lang),
        }

    @app.websocket("/ws/voice")
    async def voice_ws(
        websocket: WebSocket,
        token: str = Query(...),
    ) -> None:
        origin = websocket.headers.get("origin")
        if not verify_origin(origin, cfg.allowed_origins):
            await websocket.close(code=1008)
            return

        payload = verify_session_token(token, cfg.session_jwt_secret)
        if not payload:
            await websocket.close(code=1008)
            return

        client_ip = websocket.client.host if websocket.client else "unknown"
        if not await store.acquire_ws_slot(client_ip):
            await websocket.close(code=1008)
            return

        await websocket.accept()
        session_id = str(payload["sub"])
        client_country = websocket.headers.get("x-vercel-ip-country") or websocket.headers.get("cf-ipcountry")
        region_requires_sarvam = bool(payload.get("region_requires_sarvam", False))
        started_at = time.monotonic()
        pcm_buffer = bytearray()
        active_language: Literal["en-IN", "kn-IN"] = "en-IN"

        async def send_json(data: dict[str, Any]) -> None:
            await websocket.send_text(json.dumps(data))

        async def send_bytes(data: bytes) -> None:
            await websocket.send_bytes(data)

        if not await store.is_voice_allowed():
            await send_json({"type": "mode_change", "mode": "browser_voice_fallback"})

        try:
            while True:
                if time.monotonic() - started_at > cfg.max_session_voice_seconds:
                    await send_json(
                        {"type": "error", "code": "session_duration_limit", "message": "5-minute voice limit reached."}
                    )
                    await websocket.close(code=1000)
                    break

                message = await websocket.receive()
                if "bytes" in message and message["bytes"] is not None:
                    chunk = message["bytes"]
                    max_turn_bytes = cfg.max_audio_turn_seconds * 32000
                    if len(pcm_buffer) + len(chunk) <= max_turn_bytes:
                        pcm_buffer.extend(chunk)
                elif "text" in message and message["text"] is not None:
                    ctrl = json.loads(message["text"])
                    ctrl_type = ctrl.get("type")

                    if ctrl_type == "barge_in":
                        await orchestrator.cancel_active_turn(session_id)
                        await send_json({"type": "barge_in.ack"})
                    elif ctrl_type == "set_language":
                        lang = ctrl.get("language", "en-IN")
                        if lang in ("en-IN", "kn-IN"):
                            active_language = lang
                    elif ctrl_type == "end_of_turn":
                        audio_bytes = bytes(pcm_buffer)
                        pcm_buffer.clear()
                        if not audio_bytes:
                            continue

                        await store.record_stt_bytes(len(audio_bytes))
                        try:
                            stt_event = await stt_client.transcribe_rest(
                                audio_bytes,
                                is_raw_pcm=True,
                                language_code="auto",
                                mode="codemix",
                            )
                        except QuotaExceeded402:
                            await store.trip_sarvam_circuit()
                            await send_json({"type": "mode_change", "mode": "browser_voice_fallback"})
                            continue

                        if not stt_event.text:
                            continue

                        detected_lang: Literal["en-IN", "kn-IN"] = (
                            "kn-IN" if stt_event.language_code.startswith("kn") else active_language
                        )
                        await send_json(
                            {
                                "type": "transcript.final",
                                "text": stt_event.text,
                                "language_code": detected_lang,
                            }
                        )

                        await orchestrator.cancel_active_turn(session_id)
                        state = orchestrator.get_or_create_session(session_id)
                        state.active_task = asyncio.create_task(
                            orchestrator.run_voice_turn(
                                session_id=session_id,
                                user_text=stt_event.text,
                                language=detected_lang,
                                send_json=send_json,
                                send_bytes=send_bytes,
                                client_country=client_country,
                                region_requires_sarvam=region_requires_sarvam,
                            )
                        )
        except WebSocketDisconnect:
            await orchestrator.cancel_active_turn(session_id)
        finally:
            await store.release_ws_slot(client_ip)

    return app


app = create_app()
