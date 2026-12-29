import { NextRequest, NextResponse } from "next/server";
import { allowLiveTts, getClientIp, isVoiceSpendAllowed, recordTtsSpend } from "../../../../lib/assistant/limits";

export const runtime = "nodejs";
export const maxDuration = 60;

export async function POST(req: NextRequest) {
  const ip = getClientIp(req);
  const body = (await req.json()) as {
    text?: string;
    language?: "en-IN" | "kn-IN";
  };
  const text = String(body.text ?? "").trim().slice(0, 360);
  const language = body.language === "kn-IN" ? "kn-IN" : "en-IN";
  if (!text) {
    return NextResponse.json({ mode: "browser_tts", text: "" });
  }

  const provider = (process.env.TTS_PROVIDER ?? "sarvam").toLowerCase();
  if (provider === "browser" || !(await allowLiveTts(ip)) || !(await isVoiceSpendAllowed())) {
    return NextResponse.json({ mode: "browser_tts", text });
  }

  if (provider === "azure" && process.env.AZURE_SPEECH_KEY && process.env.AZURE_SPEECH_REGION) {
    // Note: Azure for Students F0 (500K chars/mo free) carries non-commercial student demo terms.
    const voice =
      language === "kn-IN"
        ? process.env.AZURE_TTS_VOICE_KN ?? "kn-IN-SapnaNeural"
        : process.env.AZURE_TTS_VOICE_EN ?? "en-IN-NeerjaNeural";
    const escaped = text.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
    const ssml = `<speak version='1.0' xml:lang='${language}'><voice name='${voice}'>${escaped}</voice></speak>`;
    const url = `https://${process.env.AZURE_SPEECH_REGION}.tts.speech.microsoft.com/cognitiveservices/v1`;
    const resp = await fetch(url, {
      method: "POST",
      headers: {
        "Ocp-Apim-Subscription-Key": process.env.AZURE_SPEECH_KEY,
        "Content-Type": "application/ssml+xml",
        "X-Microsoft-OutputFormat": "audio-24khz-48kbitrate-mono-mp3",
      },
      body: ssml,
    });
    if (!resp.ok) {
      return NextResponse.json({ mode: "browser_tts", text });
    }
    await recordTtsSpend(text.length);
    return new NextResponse(await resp.arrayBuffer(), {
      status: 200,
      headers: { "Content-Type": "audio/mpeg", "X-TTS-Provider": "azure" },
    });
  }

  if (process.env.SARVAM_API_KEY) {
    const speaker =
      language === "kn-IN"
        ? process.env.SARVAM_TTS_SPEAKER_KN ?? "kavya"
        : process.env.SARVAM_TTS_SPEAKER_EN ?? "shubh";
    const payload: Record<string, unknown> = {
      text,
      target_language_code: language, // NEVER en-US
      speaker,
      model: "bulbul:v4-flash",
      speech_sample_rate: 24000,
      output_audio_codec: "mp3",
      enable_preprocessing: true,
    };
    if (process.env.SARVAM_PRONUNCIATION_DICT_ID) {
      payload.dict_id = process.env.SARVAM_PRONUNCIATION_DICT_ID;
    }
    const resp = await fetch("https://api.sarvam.ai/text-to-speech/stream", {
      method: "POST",
      headers: {
        "api-subscription-key": process.env.SARVAM_API_KEY,
        "Content-Type": "application/json",
      },
      body: JSON.stringify(payload),
    });
    if (resp.status === 402 || resp.status === 429 || !resp.ok) {
      return NextResponse.json({ mode: "browser_tts", text });
    }
    await recordTtsSpend(text.length);
    return new NextResponse(await resp.arrayBuffer(), {
      status: 200,
      headers: { "Content-Type": "audio/mpeg", "X-TTS-Provider": "sarvam:bulbul:v4-flash" },
    });
  }

  return NextResponse.json({ mode: "browser_tts", text });
}
