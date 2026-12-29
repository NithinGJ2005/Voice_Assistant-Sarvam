import { NextRequest, NextResponse } from "next/server";
import glossary from "../../../../data/pronunciation_glossary.json";
import { allowServerStt, getClientIp, isVoiceSpendAllowed, recordSttSpend } from "../../../../lib/assistant/limits";

export const runtime = "nodejs";
export const maxDuration = 60;

const MAX_AUDIO_BYTES = 4 * 1024 * 1024; // Stay under Vercel Hobby 4.5 MB limit

export async function POST(req: NextRequest) {
  const ip = getClientIp(req);
  if (!(await allowServerStt(ip))) {
    return NextResponse.json({ error: "Daily STT limit reached", fallback: "browser_free" }, { status: 429 });
  }
  if (!(await isVoiceSpendAllowed())) {
    return NextResponse.json({ fallback: "browser_free", reason: "daily_spend_cap" });
  }

  const form = await req.formData();
  const file = form.get("audio");
  const langHint = String(form.get("language") ?? "en-IN");
  if (!(file instanceof File)) {
    return NextResponse.json({ error: "Missing audio file" }, { status: 400 });
  }
  if (file.size === 0 || file.size > MAX_AUDIO_BYTES) {
    return NextResponse.json({ error: "Audio clip must be between 1 byte and 4 MB" }, { status: 400 });
  }

  const provider = (process.env.STT_PROVIDER ?? "sarvam").toLowerCase();
  const audioBuffer = await file.arrayBuffer();
  await recordSttSpend(audioBuffer.byteLength);

  if (provider === "deepgram" && process.env.DEEPGRAM_API_KEY) {
    const lang = langHint.startsWith("kn") ? "kn" : "multi";
    const resp = await fetch(`https://api.deepgram.com/v1/listen?model=nova-3&language=${lang}&smart_format=true`, {
      method: "POST",
      headers: {
        Authorization: `Token ${process.env.DEEPGRAM_API_KEY}`,
        "Content-Type": file.type || "audio/webm",
      },
      body: audioBuffer,
    });
    if (!resp.ok) {
      return NextResponse.json({ fallback: "browser_free", error: `Deepgram HTTP ${resp.status}` });
    }
    const data = await resp.json();
    const transcript: string = data?.results?.channels?.[0]?.alternatives?.[0]?.transcript ?? "";
    return NextResponse.json({ transcript, detectedLanguage: langHint, provider: "deepgram:nova-3" });
  }

  if (provider === "groq" && process.env.GROQ_API_KEY) {
    // Note: Groq free tier is 10 RPM / 100 RPD (as of Dec 2026) and weaker on Kannada than Sarvam/Deepgram.
    const up = new FormData();
    up.append("file", new Blob([audioBuffer], { type: file.type || "audio/webm" }), "turn.webm");
    up.append("model", "whisper-large-v3-turbo");
    const resp = await fetch("https://api.groq.com/openai/v1/audio/transcriptions", {
      method: "POST",
      headers: { Authorization: `Bearer ${process.env.GROQ_API_KEY}` },
      body: up,
    });
    if (!resp.ok) {
      return NextResponse.json({ fallback: "browser_free", error: `Groq HTTP ${resp.status}` });
    }
    const data = await resp.json();
    return NextResponse.json({ transcript: data?.text ?? "", detectedLanguage: langHint, provider: "groq:whisper-large-v3-turbo" });
  }

  if (process.env.SARVAM_API_KEY) {
    const useAutoLid = (process.env.STT_USE_AUTO_LID ?? "true").toLowerCase() === "true";
    const up = new FormData();
    up.append("file", new Blob([audioBuffer], { type: file.type || "audio/webm" }), "turn.webm");
    up.append("model", "saaras:v4");
    up.append("mode", "codemix");
    up.append("language_code", useAutoLid ? "auto" : langHint);
    if (Array.isArray(glossary.keyterms) && glossary.keyterms.length > 0) {
      up.append("keyterms", JSON.stringify(glossary.keyterms.slice(0, 50)));
    }
    const resp = await fetch("https://api.sarvam.ai/speech-to-text", {
      method: "POST",
      headers: { "api-subscription-key": process.env.SARVAM_API_KEY },
      body: up,
    });
    if (resp.status === 402 || resp.status === 429 || !resp.ok) {
      return NextResponse.json({ fallback: "browser_free", error: `Sarvam STT HTTP ${resp.status}` });
    }
    const data = await resp.json();
    return NextResponse.json({
      transcript: String(data?.transcript ?? "").trim(),
      detectedLanguage: String(data?.language_code ?? langHint),
      provider: "sarvam:saaras:v4",
    });
  }

  return NextResponse.json({ fallback: "browser_free", reason: "no_stt_key_configured" });
}
