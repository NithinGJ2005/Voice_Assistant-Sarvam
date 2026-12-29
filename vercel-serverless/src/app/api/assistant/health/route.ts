import { NextResponse } from "next/server";
import { isVoiceSpendAllowed } from "../../../../lib/assistant/limits";

export const runtime = "nodejs";

export async function GET() {
  const voiceAllowed = await isVoiceSpendAllowed();
  const hasSarvam = Boolean(process.env.SARVAM_API_KEY);
  const hasGemini = Boolean(process.env.GEMINI_API_KEY);
  const hasDeepgram = Boolean(process.env.DEEPGRAM_API_KEY);
  const hasGroq = Boolean(process.env.GROQ_API_KEY);
  const hasAzure = Boolean(process.env.AZURE_SPEECH_KEY && process.env.AZURE_SPEECH_REGION);

  return NextResponse.json({
    status: "ok",
    mode: "vercel-serverless",
    sttProvider: process.env.STT_PROVIDER ?? "sarvam",
    ttsProvider: process.env.TTS_PROVIDER ?? "sarvam",
    voiceAllowed,
    providersConfigured: {
      gemini: hasGemini,
      sarvam: hasSarvam,
      deepgram: hasDeepgram,
      groq: hasGroq,
      azure: hasAzure,
      redis: Boolean(process.env.UPSTASH_REDIS_REST_URL && process.env.UPSTASH_REDIS_REST_TOKEN),
    },
  });
}
