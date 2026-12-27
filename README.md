# Voice_Assistant-Sarvam

Multilingual (English & Kannada / Kanglish) AI Voice-and-Text Portfolio Assistant for [nithingj.vercel.app](https://nithingj.vercel.app/), built on **Architecture C-1 (Hybrid Best-of-Breed)**.

## Architecture C-1 Overview

- **Speech-to-Text (STT):** Sarvam `saaras:v4` (`mode="codemix"`, `language_code="auto"`, portfolio `keyterms` biasing)
- **LLM Reasoning & Routing:** Google Gemini `gemini-3.5-flash-lite` (primary) -> `gemini-3.1-flash-lite` (429 failover) -> Sarvam `sarvam-105b-conversations` (EEA/CH/UK GeoIP compliance & overflow)
- **Text-to-Speech (TTS):** Sarvam `bulbul:v4-flash` HTTP streaming (sentence-chunked, 140-char first chunk, optional `dict_id` pronunciation dictionary)
- **Knowledge Base:** RAM-cached structured JSON (`backend/app/kb/nithin_kb.json`) — 0 ms retrieval latency, no Vector DB overhead
- **Zero-Card Hosting & State:** Vercel Hobby (frontend) + Render Free Web Service (FastAPI) + Upstash Redis Free (atomic IP rate limits, paise spend kill-switch)

## Repository Structure

```text
backend/
  app/
    main.py                 # FastAPI app (/health, /api/session, /api/chat SSE, /ws/voice)
    config.py               # Environment-backed Settings
    kb/
      nithin_kb.json        # Canonical portfolio knowledge base
      pronunciation_glossary.json
      loader.py             # RAM-cached KB/glossary loader & prompt-injection guard
    providers/
      llm_router.py         # Gemini Flash-Lite + Sarvam 105B router (EEA GeoIP + 429 failover)
      stt_sarvam.py         # Sarvam saaras:v4 REST & Realtime WebSocket client
      tts_sarvam.py         # Sarvam bulbul:v4-flash streaming TTS & sentence splitter
    core/
      security.py           # Turnstile, HS256 session JWT, Origin lock, Upstash Redis caps
      orchestrator.py       # Shared Voice<->Text session state & barge-in cancellation
  tests/                    # Pytest unit & chaos suite
  Dockerfile
  requirements.txt
  .env.example
frontend/
  components/
    AssistantDrawer.tsx     # Floating EN / ಕನ್ನಡ Voice & Text drawer
  lib/
    audio/
      pcmWorklet.ts         # 16 kHz Int16 PCM capture + RMS VAD + adaptive echo-floor
      audioQueue.ts         # Gapless Web Audio MP3 queue + barge-in flush
    voice/
      webSpeechFallback.ts  # Zero-cost Browser Web Speech API fallback (HTTP 402 / spend cap)
```

## Local Setup

1. **Configure environment:**
   ```bash
   cp backend/.env.example backend/.env
   # Populate SARVAM_API_KEY, GEMINI_API_KEY, and UPSTASH_REDIS_* (optional in dev)
   ```
2. **Run backend:**
   ```bash
   cd backend
   pip install -r requirements.txt
   uvicorn app.main:app --reload --port 8000
   ```
3. **Run tests:**
   ```bash
   cd backend
   python -m pytest -v
   ```

## Security & Cost Controls

- **Origin & Auth:** Strict `CORSMiddleware` + WebSocket `Origin` check (`1008` close on mismatch) + Cloudflare Turnstile -> 10-minute HS256 JWT.
- **Rate Limits & Kill-Switch:** 3 voice sessions/day & 20 text turns/hour per IP, 300 s max voice duration, 15 turns/session, and an atomic daily paise spend cap that automatically degrades to Browser Web Speech API (`Eco Voice Mode`) or Text Mode.
- **Privacy & NDA:** Zero audio persisted to disk/cloud; `STRICT_NDA` guardrails on HAL internship details; before launch, populate every `[VERIFY_BEFORE_LAUNCH]` field in `backend/app/kb/nithin_kb.json`.
