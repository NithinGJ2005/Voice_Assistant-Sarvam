#!/usr/bin/env python3
"""One-time static MP3 generator for vercel-serverless/public/audio/ (~Rs 2-5 of free credit).

Generates:
  - vercel-serverless/public/audio/canned/{key}_{en|kn}.mp3
  - vercel-serverless/public/audio/faq/{id}_{en|kn}.mp3
  - vercel-serverless/public/audio/filler_{en|kn}.mp3

NOT run by pytest or CI. Requires SARVAM_API_KEY in backend/.env.
"""

from __future__ import annotations

import asyncio
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

from app.config import get_settings
from app.core.canned_responses import CANNED_RESPONSES
from app.providers.tts_sarvam import SarvamTTSClient

OUT_ROOT = ROOT / "vercel-serverless" / "public" / "audio"

FAQ_VOICE_CLIPS: list[tuple[str, str, str]] = [
    ("hal", "en-IN", "At HAL in Bengaluru, Nithin built an offline multi-agent enterprise AI system using Ollama, FastAPI, LangGraph, and RAG with role-based access control. Internal specifics remain confidential under NDA."),
    ("hal", "kn-IN", "ಬೆಂಗಳೂರಿನ HAL ನಲ್ಲಿ ನಿತಿನ್ Ollama, FastAPI, LangGraph ಮತ್ತು RAG ಬಳಸಿ ಆಫ್‌ಲೈನ್ AI ಸಿಸ್ಟಮ್ ನಿರ್ಮಿಸಿದರು. ಆಂತರಿಕ ವಿವರಗಳು NDA ಅಡಿಯಲ್ಲಿ ಗೌಪ್ಯವಾಗಿವೆ."),
    ("aerogrid", "en-IN", "AeroGrid AI is a self-hosted enterprise intranet AI assistant powered by Qwen 2.5 3B via Ollama, FastAPI, LangGraph, and RAG, running entirely without external APIs."),
    ("aerogrid", "kn-IN", "AeroGrid AI ಎಂಬುದು ಬಾಹ್ಯ APIಗಳಿಲ್ಲದೆ Ollama, FastAPI, LangGraph ಮತ್ತು RAG ಮೂಲಕ ಕಾರ್ಯನಿರ್ವಹಿಸುವ ಪ್ರೈವೇಟ್ AI ಅಸಿಸ್ಟೆಂಟ್."),
    ("reviewsentinel", "en-IN", "Mini Review Sentinel combines deterministic AST static analysis with Gemini contextual code review, exporting Markdown, SARIF, and PDF reports, with 110 passing pytest tests."),
    ("reviewsentinel", "kn-IN", "Mini Review Sentinel AST ಸ್ಟ್ಯಾಟಿಕ್ ಅನಾಲಿಸಿಸ್ ಮತ್ತು Gemini ಕೋಡ್ ರಿವ್ಯೂ ಅನ್ನು ಸಂಯೋಜಿಸುತ್ತದೆ, ಮತ್ತು 110 ಪಾಸಿಂಗ್ pytest ಟೆಸ್ಟ್‌ಗಳನ್ನು ಹೊಂದಿದೆ."),
    ("classifai", "en-IN", "ClassifAI uses MobileNetV2 transfer learning in TensorFlow and Keras to classify six waste categories at 6.84 milliseconds average inference latency per image."),
    ("classifai", "kn-IN", "ClassifAI MobileNetV2 ಬಳಸಿ ಆರು ತ್ಯಾಜ್ಯ ವರ್ಗಗಳನ್ನು 6.84 ಮಿಲಿಸೆಕೆಂಡ್ ಸರಾಸರಿ ಲೇಟೆನ್ಸಿಯಲ್ಲಿ ಗುರುತಿಸುತ್ತದೆ."),
    ("microsleep", "en-IN", "The Microsleep Detection System tracks Eye Aspect Ratio in real time using OpenCV and MediaPipe, with a Next.js and Recharts dashboard for alerts and analytics."),
    ("microsleep", "kn-IN", "Microsleep Detection System OpenCV ಮತ್ತು MediaPipe ಬಳಸಿ ರಿಯಲ್-ಟೈಮ್‌ನಲ್ಲಿ ಡ್ರೈವರ್ ದಣಿವನ್ನು ಪತ್ತೆಹಚ್ಚುತ್ತದೆ."),
    ("deepfish", "en-IN", "DeepFish AI LLP is a Startup India recognized startup in Shivamogga where Nithin was a former co-founder, building a YOLOv8 fish species recognition prototype with 93 percent accuracy."),
    ("deepfish", "kn-IN", "DeepFish AI LLP ಶಿವಮೊಗ್ಗದ Startup India ಮಾನ್ಯತೆ ಪಡೆದ ಸ್ಟಾರ್ಟ್‌ಅಪ್ ಆಗಿದ್ದು, YOLOv8 ಮೂಲಕ 93% ನಿಖರತೆಯ ಫಿಶ್ ಸ್ಪೀಷೀಸ್ ರೆಕಗ್ನಿಷನ್ ಪ್ರೋಟೋಟೈಪ್ ನಿರ್ಮಿಸಲಾಗಿದೆ."),
    ("other_internships", "en-IN", "Besides HAL, Nithin interned at Vitality Digital Tech on MySQL and Android Studio, Sustune Tech on Microsoft Fabric ETL pipelines, and Infosys Springboard on predictive ML."),
    ("other_internships", "kn-IN", "HAL ಜೊತೆಗೆ ನಿತಿನ್ Vitality Digital Tech, Sustune Tech ಮತ್ತು Infosys Springboard ನಲ್ಲಿ ಇಂಟರ್ನ್‌ಶಿಪ್ ಮಾಡಿದ್ದಾರೆ."),
    ("education_skills", "en-IN", "Nithin is a final-year AI and ML student at JNNCE Shivamogga with an 8.1 CGPA, specializing in Python, PyTorch, FastAPI, LangGraph, and RAG."),
    ("education_skills", "kn-IN", "ನಿತಿನ್ ಶಿವಮೊಗ್ಗದ JNNCE ಯಲ್ಲಿ 8.1 CGPA ಯೊಂದಿಗೆ AI ಮತ್ತು ML B.E. ಓದುತ್ತಿದ್ದಾರೆ."),
]


async def _synth(tts: SarvamTTSClient, text: str, lang: str, dest: Path) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    buf = bytearray()
    async for chunk in tts.stream_chunk(text, language=lang):  # type: ignore[arg-type]
        buf.extend(chunk)
    dest.write_bytes(bytes(buf))
    print(f"Wrote {dest} ({len(buf)} bytes)")


async def main() -> int:
    cfg = get_settings()
    if not cfg.sarvam_api_key:
        print("Error: SARVAM_API_KEY is required.", file=sys.stderr)
        return 1
    tts = SarvamTTSClient(cfg)

    for _key, bucket in CANNED_RESPONSES.items():
        for lang_short, reply in bucket.items():
            lang = "kn-IN" if lang_short == "kn" else "en-IN"
            await _synth(tts, reply.voice_text, lang, OUT_ROOT / "canned" / f"{reply.audio_key}_{lang_short}.mp3")

    for faq_id, lang, text in FAQ_VOICE_CLIPS:
        lang_short = "kn" if lang == "kn-IN" else "en"
        await _synth(tts, text, lang, OUT_ROOT / "faq" / f"{faq_id}_{lang_short}.mp3")

    await _synth(tts, "Sure, one moment.", "en-IN", OUT_ROOT / "filler_en.mp3")
    await _synth(tts, "ಹೌದು, ಒಂದು ಕ್ಷಣ.", "kn-IN", OUT_ROOT / "filler_kn.mp3")
    print(f"Done. Generated static audio in {OUT_ROOT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
