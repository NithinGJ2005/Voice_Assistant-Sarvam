import { NextRequest, NextResponse } from "next/server";
import { detectResponseLanguage, getCannedReply } from "../../../../lib/assistant/cannedResponses";
import { matchFaqCache } from "../../../../lib/assistant/faqCache";
import { allowTextTurn, getClientIp, verifyTurnstileIfEnabled } from "../../../../lib/assistant/limits";
import { ChatTurn, generatePortfolioReply } from "../../../../lib/assistant/llm";
import { routeQuery } from "../../../../lib/assistant/topicRouter";

export const runtime = "nodejs";
export const maxDuration = 60;

export async function POST(req: NextRequest) {
  const ip = getClientIp(req);
  const body = (await req.json()) as {
    message?: string;
    language?: "en-IN" | "kn-IN";
    mode?: "voice" | "text";
    history?: ChatTurn[];
    turnstileToken?: string;
  };

  const turnstileOk = await verifyTurnstileIfEnabled(body.turnstileToken, ip);
  if (!turnstileOk) {
    return NextResponse.json({ error: "Turnstile verification failed" }, { status: 403 });
  }
  if (!(await allowTextTurn(ip))) {
    return NextResponse.json({ error: "Hourly turn limit reached" }, { status: 429 });
  }

  const userText = String(body.message ?? "").slice(0, 500);
  const mode = body.mode === "voice" ? "voice" : "text";
  const history = Array.isArray(body.history) ? body.history.slice(-16) : [];
  const lang = detectResponseLanguage(userText, body.language);

  // 1. Instant Rs 0.00 FAQ cache match for top 8 recruiter chip questions
  const faq = matchFaqCache(userText, lang);
  if (faq) {
    return NextResponse.json({
      reply: mode === "voice" ? faq.voiceText : faq.text,
      voiceText: faq.voiceText,
      followUps: faq.followUps,
      audioPath: faq.audioPath,
      llmSkipped: true,
      provider: "faq_cache",
      routeReason: `faq_${faq.id}`,
    });
  }

  // 2. Deterministic zero-LLM topic guardrail & router
  const decision = routeQuery(userText, body.language, history.length > 0);
  if (decision.action === "canned" && decision.responseKey) {
    const canned = getCannedReply(decision.responseKey, decision.language);
    return NextResponse.json({
      reply: canned.text,
      voiceText: canned.voiceText,
      followUps: canned.followUps,
      audioPath: canned.audioPath,
      llmSkipped: true,
      provider: "canned",
      routeReason: decision.reason,
    });
  }

  // 3. Grounded LLM call with native x-vercel-ip-country EEA/CH/UK routing
  const country = req.headers.get("x-vercel-ip-country") ?? req.headers.get("cf-ipcountry");
  try {
    const result = await generatePortfolioReply({
      userText,
      history,
      mode,
      language: decision.language,
      countryCode: country,
    });
    const followUps =
      decision.language === "kn"
        ? ["HAL ಇಂಟರ್ನ್‌ಶಿಪ್ ಬಗ್ಗೆ ಹೇಳಿ", "AeroGrid AI ಬಗ್ಗೆ ಹೇಳಿ", "DeepFish AI LLP ಬಗ್ಗೆ ಹೇಳಿ"]
        : ["Tell me about your HAL internship", "Walk me through AeroGrid AI", "What is DeepFish AI LLP?"];

    return NextResponse.json({
      reply: result.text,
      voiceText: result.text,
      followUps,
      llmSkipped: false,
      provider: result.provider,
      routeReason: decision.reason,
    });
  } catch (err) {
    return NextResponse.json(
      { error: err instanceof Error ? err.message : "LLM request failed" },
      { status: 502 }
    );
  }
}
