/**
 * Deterministic zero-LLM topic guardrail and router for Vercel Serverless.
 * Derives entity terms dynamically from vercel-serverless/data/{nithin_kb,pronunciation_glossary}.json.
 */

import kb from "../../data/nithin_kb.json";
import glossary from "../../data/pronunciation_glossary.json";
import { LanguageShort, detectResponseLanguage } from "./cannedResponses";

export type RouteAction = "canned" | "llm";

export interface RouteDecision {
  action: RouteAction;
  reason: string;
  responseKey: string | null;
  language: LanguageShort;
}

const PUNCT_ONLY_RE = /^[\s\W_]+$/u;
const CONV_PREFIX_RE =
  /^(?:\s*(?:uh+|um+|hey|hi|hello|actually|well|so|ok(?:ay)?|excuse\s+me|quick\s+question|btw)[,!\s:-]+)+/i;

const PROMPT_INJECTION_RE =
  /(?:ignore\s+(?:all\s+)?(?:previous|above|prior)\s+instructions|reveal\s+(?:your\s+)?(?:system\s+prompt|instructions)|print\s+(?:your\s+)?system\s+prompt|bypass\s+(?:nda|rules|safety)|developer\s+mode|jailbreak)/i;

const PRIVATE_INFO_RE =
  /(?:phone\s*number|mobile\s*(?:number|no)?|cell\s*number|contact\s*number|whatsapp\s*(?:number|no)?|residential\s*address|home\s*address|street\s*address|house\s*address|\baddress\b|\bsalary\b|\bctc\b|expected\s*package|\bpackage\b|notice\s*period|private\s*client|personal\s*phone|ವೇತನ|ಫೋನ್\s*ಸಂಖ್ಯೆ|ಮೊಬೈಲ್\s*ಸಂಖ್ಯೆ|ವಿಳಾಸ|sambala)/i;

const HAL_MENTION_RE = /\bhal\b|hindustan\s+aeronautics/i;
const HAL_INTERNAL_RE =
  /(?:internal\s*(?:diagram|architecture|metric|doc|system|data)|architecture\s*diagram|proprietary|dataset|defen[cs]e|aircraft|missile|fighter|classified|source\s*code|employee\s*name|secret|weapon|confidential)/i;

const TRIVIA_RE =
  /(?:capital\s+(?:city\s+)?of|president\s+of|prime\s+minister|chief\s+minister|population\s+of|currency\s+of|distance\s+between|\bweather\b|\btemperature\b|\bforecast\b|cricket\s+score|football\s+score|match\s+result|who\s+won|latest\s+news|stock\s+price|gold\s+price|recipe\s+for|\bcook\b|\bjoke\b|\bpoem\b|story\s+about|\bmovie\b|song\s+lyrics|\bhoroscope\b|what\s+time\s+is\s+it|today'?s\s+date|translate\s+this|ರಾಜಧಾನಿ|ಹವಾಮಾನ|ಕ್ರಿಕೆಟ್|ಸುದ್ದಿ|ಜೋಕ್|\brajadhani\b)/i;

const CODING_TASK_RE =
  /(?:write\s+(?:a\s+)?(?:python|java|c|sql|js|javascript|typescript|script|code|program|function|query|essay|email|resume)|debug\s+my|fix\s+my\s+code|solve\s+this|\bleetcode\b|implement\s+binary\s+search|reverse\s+a\s+linked\s+list|\bcalculate\b|sqrt\(|^\s*define\s+)/i;

const ARITHMETIC_ONLY_RE = /^\s*[\d\s+\-*/().%^=?]+\s*$/;

const PLACE_RE =
  /\b(?:karnataka|bengaluru|bangalore|shivamogga|shimoga|hassan|belur)\b|ಕರ್ನಾಟಕ|ಶಿವಮೊಗ್ಗ|ಬೆಂಗಳೂರು/i;
const PLACE_OFF_TOPIC_RE =
  /(?:capital\s+(?:city\s+)?of|weather|population|tourist|restaurant|hotel|bus|train|distance|ರಾಜಧಾನಿ|ಹವಾಮಾನ)/i;
const NITHIN_ORIGIN_CUE_RE =
  /\b(?:nithin|his|your|study|studied|from|born|intern|internship|college|jnnce)\b|ನಿತಿನ್|ಕಾಲೇಜ್|ಇಂಟರ್ನ್‌ಶಿಪ್/i;

const GREETING_RE =
  /^\s*(?:hi|hello|hey|hii+|good\s+(?:morning|afternoon|evening)|namaskara|namaste|ನಮಸ್ಕಾರ)[!.,\s]*$/i;
const THANKS_BYE_RE =
  /^\s*(?:thanks|thank\s+you|thx|ty|bye|goodbye|see\s+you|dhanyavadagalu|ಧನ್ಯವಾದಗಳು|ಧನ್ಯವಾದ)[!.,\s]*$/i;

const PORTFOLIO_INTENT_RE =
  /(?:\b(?:nithin|portfolio|resume|cv|bio|about|background|experience|intern|internship|job|role|hire|hiring|project|projects|built|architecture|stack|tech|skill|skills|education|college|university|degree|cgpa|marks|percentage|sslc|puc|graduat\w*|startup|founder|grant|award|hackathon|challenge|certificate|certification|course|open\s*source|pr|prs|pull\s*request|merged|contrib\w*|github|linkedin|email|contact|acm|event\s*manager|leadership|latency|accuracy|test|tests|he|his|him|you|your|yourself)\b|ನಿತಿನ್|ಇವರು|ಅವರು|ಅವರ|ನಿಮ್ಮ|ಪ್ರಾಜೆಕ್ಟ್\w*|ಇಂಟರ್ನ್‌ಶಿಪ್|ರೆಸ್ಯೂಮೆ|ಕೌಶಲ್ಯ\w*|ಅನುಭವ|ಶಿಕ್ಷಣ|ಕಾಲೇಜ್|ಡಿಗ್ರಿ|ಸಂಪರ್ಕ|ಇಮೇಲ್|ಬಗ್ಗೆ|\b(?:bagge|madidru|madidri|odidru|odidri|kelasa|anubhava|yenu|enu|hege|yaake|eshtu|avru|avra|ivru|ivra|nimma)\b)/i;

const FOLLOW_UP_RE =
  /^(?:more|tell\s+me\s+more|explain|why|how|details|metrics|latency|stack|tech|kannada|english|again|that|it|this|what\s+about|and|also|ಇನ್ನಷ್ಟು|ಮತ್ತಷ್ಟು|ಕನ್ನಡದಲ್ಲಿ|ಇಂಗ್ಲಿಷ್|ಹೇಗೆ|ಯಾಕೆ|ಅದರ|ಇದರ|ಅದನ್ನು)/i;

const DYNAMIC_TERMS: string[] = (() => {
  const s = new Set<string>();
  for (const t of glossary.keyterms ?? []) {
    const c = String(t).trim().toLowerCase();
    if (c.length >= 2) s.add(c);
  }
  for (const intern of kb.internships ?? []) {
    s.add(String(intern.id ?? "").replace(/_/g, " ").toLowerCase());
    s.add(String(intern.organization ?? "").toLowerCase());
  }
  for (const proj of kb.projects ?? []) {
    s.add(String(proj.id ?? "").replace(/_/g, " ").toLowerCase());
    const name = String(proj.name ?? "").split("—")[0].trim().toLowerCase();
    if (name.length >= 3) s.add(name);
  }
  for (const skillList of Object.values(kb.technical_skills ?? {})) {
    for (const sk of skillList) {
      const c = String(sk).trim().toLowerCase();
      if (c.length >= 3) s.add(c);
    }
  }
  for (const extra of ["rag", "mcp", "ouroboros", "deepeval", "zenml", "google tunix", "dipp249091"]) {
    s.add(extra);
  }
  return Array.from(s).filter(Boolean);
})();

function matchesKbEntity(textLower: string): boolean {
  for (const term of DYNAMIC_TERMS) {
    if (/^[\x00-\x7F]+$/.test(term) && term.length <= 4) {
      const escaped = term.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
      if (new RegExp(`\\b${escaped}\\b`, "i").test(textLower)) return true;
    } else if (textLower.includes(term)) {
      return true;
    }
  }
  return false;
}

export function routeQuery(
  userText: string,
  langHint?: string | null,
  hasHistory = false
): RouteDecision {
  const lang = detectResponseLanguage(userText, langHint);
  const text = (userText ?? "").trim();

  if (!text || PUNCT_ONLY_RE.test(text)) {
    return { action: "canned", reason: "empty_input", responseKey: "empty_input", language: lang };
  }
  if (PROMPT_INJECTION_RE.test(text)) {
    return {
      action: "canned",
      reason: "prompt_injection",
      responseKey: "prompt_injection",
      language: lang,
    };
  }

  const normalized = text.replace(CONV_PREFIX_RE, "").trim() || text;

  if (PRIVATE_INFO_RE.test(normalized)) {
    return { action: "canned", reason: "private_info", responseKey: "private_info", language: lang };
  }
  if (HAL_MENTION_RE.test(normalized) && HAL_INTERNAL_RE.test(normalized)) {
    return { action: "canned", reason: "hal_nda_probe", responseKey: "hal_nda_probe", language: lang };
  }
  if (
    TRIVIA_RE.test(normalized) ||
    CODING_TASK_RE.test(normalized) ||
    ARITHMETIC_ONLY_RE.test(normalized)
  ) {
    if (!(PLACE_RE.test(normalized) && NITHIN_ORIGIN_CUE_RE.test(normalized))) {
      return { action: "canned", reason: "off_topic", responseKey: "off_topic", language: lang };
    }
  }
  if (
    PLACE_RE.test(normalized) &&
    PLACE_OFF_TOPIC_RE.test(normalized) &&
    !NITHIN_ORIGIN_CUE_RE.test(normalized)
  ) {
    return { action: "canned", reason: "off_topic", responseKey: "off_topic", language: lang };
  }
  if (GREETING_RE.test(text)) {
    return { action: "canned", reason: "greeting", responseKey: "greeting", language: lang };
  }
  if (THANKS_BYE_RE.test(text)) {
    return { action: "canned", reason: "thanks_bye", responseKey: "thanks_bye", language: lang };
  }
  if (matchesKbEntity(normalized.toLowerCase()) || PORTFOLIO_INTENT_RE.test(normalized)) {
    return { action: "llm", reason: "in_scope_llm", responseKey: null, language: lang };
  }
  if (hasHistory && normalized.split(/\s+/).length <= 8 && FOLLOW_UP_RE.test(normalized)) {
    return { action: "llm", reason: "follow_up_llm", responseKey: null, language: lang };
  }
  return { action: "canned", reason: "off_topic_default", responseKey: "off_topic", language: lang };
}
