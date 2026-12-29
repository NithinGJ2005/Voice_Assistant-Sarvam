# Voice_Assistant-Sarvam

Multilingual (**English + Kannada + Kanglish**) AI Voice-and-Text Portfolio Assistant for [nithingj.vercel.app](https://nithingj.vercel.app/), built on **Architecture C-1 (Hybrid Best-of-Breed)**.

- **Live Portfolio:** https://nithingj.vercel.app/
- **Backend API (Render Free):** `<RENDER_SERVICE_URL>` *(set after importing `render.yaml`)*

![Architecture Flow](docs/architecture-flow.png)

---

## Deployment Options

| Option | Cold Start | Voice Transport | Infra Needed | Best For |
|--------|-----------|-----------------|--------------|----------|
| **Vercel-Only Serverless** (`vercel-serverless/`) | Near-instant | Push-to-talk + Browser Web Speech / REST STT & TTS | Vercel Hobby only | **Recommended ₹0 launch** |
| **FastAPI + Render Free** (`backend/`) | ~60 s idle wake | Full-duplex Realtime WebSocket (`AudioWorklet`) | Vercel + Render Free | Optional streaming upgrade |

## Architecture C-1 Overview

- **Speech-to-Text (STT):** Sarvam `saaras:v4` (`mode="codemix"`, `stream_type="fast"`, portfolio `keyterms` biasing, 30 s keepalive pings).
- **Reasoning LLM Router:** `gemini-3.5-flash-lite` (primary) → `gemini-3.1-flash-lite` (HTTP 429 failover) → `sarvam-105b-conversations` (overflow & mandatory EEA/CH/UK compliance route).
- **Text-to-Speech (TTS):** Sarvam `bulbul:v4-flash` (sentence-chunked HTTP stream & WebSocket, explicit per-language speakers, `en-IN`/`kn-IN`, optional `dict_id` pronunciation dictionary).
- **Knowledge Base:** RAM-cached structured JSON (`backend/app/kb/nithin_kb.json`, ~2,200 tokens) — 0 ms retrieval latency, zero hallucinations from chunk splitting, and zero vector DB memory overhead.
- **Zero-API-Cost Topic Guardrail:** Deterministic pre-LLM router (`backend/app/core/topic_router.py` + `canned_responses.py`) deflects off-topic trivia, coding homework, private-info probes, HAL NDA probes, prompt injections, greetings, and thanks/bye at **₹0.00 LLM/TTS cost** without installing `langgraph` or `langchain-core`.
- **Zero-Card Hosting:** Vercel Hobby (frontend) + Render Free Web Service (FastAPI, `--workers 1`) + Upstash Redis Free (Mumbai region).

## Engineering Trade-Offs

- **Why RAM-cached structured JSON over a Vector DB (ChromaDB / Pinecone)?**
  Nithin's entire canonical biography fits in ~2,200 tokens (<0.25% of Gemini's context window and <7% of Sarvam 105B Conversations). Skipping embeddings eliminates +150–400 MB RAM overhead (avoiding OOM on Render 512 MB), removes +80–250 ms latency per turn, and prevents Kanglish retrieval misses.
- **Why DIY Sarvam APIs over Managed Samvaad Voice Agents?**
  DIY orchestration costs **₹6.98–₹7.30** per 5-min session (excl. GST) vs. **₹17.50** on managed Samvaad (~58% cheaper), while supporting seamless mid-session Voice↔Text switching sharing one `session_id`.

## Cost & 4-Tier Degradation Strategy

| Tier | Trigger | Action | Visitor Experience |
|------|---------|--------|--------------------|
| **Tier 1** | Normal | Saaras v4 → Gemini 3.5 Flash-Lite (Sarvam 105B for EEA/CH/UK) → Bulbul v4 Flash | Full low-latency bilingual voice & text |
| **Tier 2** | Gemini 429 | Fail over to `gemini-3.1-flash-lite` → `sarvam-105b-conversations` | Imperceptible (~200 ms added latency) |
| **Tier 3** | Sarvam 402 or daily paise cap | Trip Redis circuit breaker; emit `mode_change: browser_voice_fallback` | Chrome/Edge Web Speech API + "Eco Voice Mode" pill |
| **Tier 4** | No Web Speech API + no credits | Lock session to bilingual Text Mode | Clean instant text chat at ₹0 cost |

> **Pricing note:** `sarvam-105b-conversations` introductory rates (₹10 input / ₹0.25 cached / ₹25 output per 1M tokens) are scheduled through Dec 31, 2026; unit cost rates (`STT_PAISE_PER_MIN`, `TTS_PAISE_PER_1K_CHARS`) are env-configurable in `config.py` so billing caps stay accurate without code changes.

## Local Development

```bash
# 1. Configure env
cp backend/.env.example backend/.env

# 2. Run backend (also serves same-origin preview UI at http://localhost:8000/)
cd backend
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000

# 3. Run automated test suite (42+ cases)
python -m pytest -v

# 4. Optional live API smoke test (~₹0.20–₹0.50 total)
python scripts/smoke_test_live.py
```

## Production Deployment

1. **Backend (Render Free):** Import [render.yaml](render.yaml) on Render and populate `SARVAM_API_KEY`, `GEMINI_API_KEY`, `UPSTASH_REDIS_REST_URL`, `UPSTASH_REDIS_REST_TOKEN`, `SESSION_JWT_SECRET`, and `TURNSTILE_SECRET_KEY`.
2. **Pronunciation Dictionary:** Run `python backend/scripts/register_pronunciation_dict.py` and copy the printed `dict_id` into `SARVAM_PRONUNCIATION_DICT_ID`.
3. **Frontend (Vercel Hobby):** Follow [frontend/INTEGRATION.md](frontend/INTEGRATION.md) to drop `AssistantDrawer.tsx` and the GeoIP session route handler into `nithingj.vercel.app`.
4. **Pre-launch checklist:** Replace every `[VERIFY_BEFORE_LAUNCH]` placeholder in `backend/app/kb/nithin_kb.json` and set Sarvam Workspace Data Retention to **No retention (0 days)**.
