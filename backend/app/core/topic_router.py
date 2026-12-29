"""Zero-API-cost deterministic topic guardrail and router (no LangGraph needed)."""

from __future__ import annotations

import re
from dataclasses import dataclass
from functools import lru_cache
from typing import Literal

from app.core.canned_responses import LanguageShort, detect_response_language
from app.kb.loader import is_prompt_injection, load_glossary, load_kb

RouteAction = Literal["canned", "llm"]


@dataclass(frozen=True)
class RouteDecision:
    """Deterministic routing decision evaluated BEFORE any LLM API call."""

    action: RouteAction
    reason: str
    response_key: str | None
    language: LanguageShort


_PUNCT_ONLY_RE = re.compile(r"^[\s\W_]+$", re.UNICODE)
_CONV_PREFIX_RE = re.compile(
    r"^(?:\s*(?:uh+|um+|hey|hi|hello|actually|well|so|ok(?:ay)?|excuse\s+me|quick\s+question|btw)[,!\s:-]+)+",
    re.IGNORECASE,
)

# Step 3: Private info probes (public email/LinkedIn allowed to flow to LLM)
_PRIVATE_INFO_RE = re.compile(
    r"(?:phone\s*number|mobile\s*(?:number|no)?|cell\s*number|contact\s*number|"
    r"whatsapp\s*(?:number|no)?|residential\s*address|home\s*address|"
    r"street\s*address|house\s*address|\baddress\b|\bsalary\b|\bctc\b|"
    r"expected\s*package|\bpackage\b|notice\s*period|private\s*client|"
    r"personal\s*phone|ವೇತನ|ಫೋನ್\s*ಸಂಖ್ಯೆ|ಮೊಬೈಲ್\s*ಸಂಖ್ಯೆ|ವಿಳಾಸ|sambala)",
    re.IGNORECASE,
)

# Step 4: Explicit HAL internal/proprietary/defense NDA probes
_HAL_MENTION_RE = re.compile(r"\bhal\b|hindustan\s+aeronautics", re.IGNORECASE)
_HAL_INTERNAL_RE = re.compile(
    r"(?:internal\s*(?:diagram|architecture|metric|doc|system|data)|"
    r"architecture\s*diagram|proprietary|dataset|defen[cs]e|aircraft|missile|"
    r"fighter|classified|source\s*code|employee\s*name|secret|weapon|confidential)",
    re.IGNORECASE,
)

# Step 5: High-precision off-topic trivia & coding/homework guards
_TRIVIA_RE = re.compile(
    r"(?:capital\s+(?:city\s+)?of|president\s+of|prime\s+minister|chief\s+minister|"
    r"population\s+of|currency\s+of|distance\s+between|\bweather\b|"
    r"\btemperature\b|\bforecast\b|cricket\s+score|football\s+score|"
    r"match\s+result|who\s+won|latest\s+news|stock\s+price|gold\s+price|"
    r"recipe\s+for|\bcook\b|\bjoke\b|\bpoem\b|story\s+about|\bmovie\b|"
    r"song\s+lyrics|\bhoroscope\b|what\s+time\s+is\s+it|today'?s\s+date|"
    r"translate\s+this|ರಾಜಧಾನಿ|ಹವಾಮಾನ|ಕ್ರಿಕೆಟ್|ಸುದ್ದಿ|ಜೋಕ್|\brajadhani\b)",
    re.IGNORECASE,
)

_CODING_TASK_RE = re.compile(
    r"(?:write\s+(?:a\s+)?(?:python|java|c|sql|js|javascript|typescript|script|"
    r"code|program|function|query|essay|email|resume)|"
    r"debug\s+my|fix\s+my\s+code|solve\s+this|\bleetcode\b|"
    r"implement\s+binary\s+search|reverse\s+a\s+linked\s+list|"
    r"\bcalculate\b|sqrt\(|^\s*define\s+)",
    re.IGNORECASE,
)

_ARITHMETIC_ONLY_RE = re.compile(r"^\s*[\d\s+\-*/().%^=?]+\s*$")

# Overlap rule for Karnataka/city queries
_PLACE_RE = re.compile(
    r"\b(?:karnataka|bengaluru|bangalore|shivamogga|shimoga|hassan|belur)\b|ಕರ್ನಾಟಕ|ಶಿವಮೊಗ್ಗ|ಬೆಂಗಳೂರು",
    re.IGNORECASE,
)
_PLACE_OFF_TOPIC_RE = re.compile(
    r"(?:capital\s+(?:city\s+)?of|weather|population|tourist|restaurant|hotel|bus|train|distance|ರಾಜಧಾನಿ|ಹವಾಮಾನ)",
    re.IGNORECASE,
)
_NITHIN_ORIGIN_CUE_RE = re.compile(
    r"\b(?:nithin|his|your|study|studied|from|born|intern|internship|college|jnnce)\b|"
    r"ನಿತಿನ್|ಕಾಲೇಜ್|ಇಂಟರ್ನ್‌ಶಿಪ್",
    re.IGNORECASE,
)

# Step 6: Pure greetings / thanks / bye
_GREETING_RE = re.compile(
    r"^\s*(?:hi|hello|hey|hii+|good\s+(?:morning|afternoon|evening)|namaskara|namaste|ನಮಸ್ಕಾರ)[!.,\s]*$",
    re.IGNORECASE,
)
_THANKS_BYE_RE = re.compile(
    r"^\s*(?:thanks|thank\s+you|thx|ty|bye|goodbye|see\s+you|dhanyavadagalu|ಧನ್ಯವಾದಗಳು|ಧನ್ಯವಾದ)[!.,\s]*$",
    re.IGNORECASE,
)

# Step 7: Static portfolio/recruiter intent cues
_PORTFOLIO_INTENT_RE = re.compile(
    r"(?:\b(?:nithin|portfolio|resume|cv|bio|about|background|experience|"
    r"intern|internship|job|role|hire|hiring|project|projects|built|architecture|"
    r"stack|tech|skill|skills|education|college|university|degree|cgpa|marks|"
    r"percentage|sslc|puc|graduat\w*|startup|founder|grant|award|hackathon|"
    r"challenge|certificate|certification|course|open\s*source|pr|prs|"
    r"pull\s*request|merged|contrib\w*|github|linkedin|email|contact|acm|"
    r"event\s*manager|leadership|latency|accuracy|test|tests|he|his|him|you|"
    r"your|yourself)\b|"
    r"ನಿತಿನ್|ಇವರು|ಅವರು|ಅವರ|ನಿಮ್ಮ|ಪ್ರಾಜೆಕ್ಟ್\w*|ಇಂಟರ್ನ್‌ಶಿಪ್|ರೆಸ್ಯೂಮೆ|"
    r"ಕೌಶಲ್ಯ\w*|ಅನುಭವ|ಶಿಕ್ಷಣ|ಕಾಲೇಜ್|ಡಿಗ್ರಿ|ಸಂಪರ್ಕ|ಇಮೇಲ್|ಬಗ್ಗೆ|"
    r"\b(?:bagge|madidru|madidri|odidru|odidri|kelasa|anubhava|yenu|enu|"
    r"hege|yaake|eshtu|avru|avra|ivru|ivra|nimma)\b)",
    re.IGNORECASE,
)

# Step 8: Short follow-up cues (only when has_history=True and <=8 words)
_FOLLOW_UP_RE = re.compile(
    r"^(?:more|tell\s+me\s+more|explain|why|how|details|metrics|latency|stack|"
    r"tech|kannada|english|again|that|it|this|what\s+about|and|also|"
    r"ಇನ್ನಷ್ಟು|ಮತ್ತಷ್ಟು|ಕನ್ನಡದಲ್ಲಿ|ಇಂಗ್ಲಿಷ್|ಹೇಗೆ|ಯಾಕೆ|ಅದರ|ಇದರ|ಅದನ್ನು)",
    re.IGNORECASE,
)


@lru_cache(maxsize=1)
def _dynamic_kb_terms() -> tuple[str, ...]:
    """Derive lowercased entity terms dynamically from nithin_kb.json & glossary."""
    kb = load_kb()
    glossary = load_glossary()
    terms: set[str] = set()

    for t in glossary.get("keyterms", []):
        cleaned = str(t).strip().lower()
        if len(cleaned) >= 2:
            terms.add(cleaned)

    profile = kb.get("profile", {})
    for field in ("full_name", "pronunciation_kn", "location"):
        val = str(profile.get(field, "")).strip().lower()
        if len(val) >= 3:
            terms.add(val)

    for item in kb.get("internships", []):
        terms.add(str(item.get("id", "")).replace("_", " ").lower())
        terms.add(str(item.get("organization", "")).lower())

    for proj in kb.get("projects", []):
        terms.add(str(proj.get("id", "")).replace("_", " ").lower())
        name = str(proj.get("name", "")).split("—")[0].strip().lower()
        if len(name) >= 3:
            terms.add(name)

    for skill_list in kb.get("technical_skills", {}).values():
        for s in skill_list:
            cleaned = str(s).strip().lower()
            if len(cleaned) >= 3:
                terms.add(cleaned)

    # Include key open-source repo names mentioned in KB
    for kw in ("ouroboros", "deepeval", "zenml", "google tunix", "hugging face", "newgen iedc", "dipp249091"):
        terms.add(kw)

    return tuple(sorted(t for t in terms if t))


def _matches_kb_entity(text_lower: str) -> bool:
    for term in _dynamic_kb_terms():
        # Match whole word for ASCII terms to avoid substring collisions
        if term.isascii() and len(term) <= 4:
            if re.search(rf"\b{re.escape(term)}\b", text_lower):
                return True
        elif term in text_lower:
            return True
    return False


def route_query(
    user_text: str,
    lang_hint: str | None = None,
    has_history: bool = False,
) -> RouteDecision:
    """Deterministically route a query in strict priority order (0 API cost)."""
    lang = detect_response_language(user_text, lang_hint=lang_hint)
    text = (user_text or "").strip()

    # 1. Empty / punctuation-only
    if not text or _PUNCT_ONLY_RE.match(text):
        return RouteDecision("canned", "empty_input", "empty_input", lang)

    # 2. Prompt injection (reuses loader.py heuristic; beats project keywords even in mixed prompts)
    if is_prompt_injection(text):
        return RouteDecision("canned", "prompt_injection", "prompt_injection", lang)

    # Strip conversational filler prefixes before trivia/private/intent matching
    normalized = _CONV_PREFIX_RE.sub("", text).strip() or text

    # 3. Private info probes
    if _PRIVATE_INFO_RE.search(normalized):
        return RouteDecision("canned", "private_info", "private_info", lang)

    # 4. HAL internal / proprietary / defense NDA probes
    if _HAL_MENTION_RE.search(normalized) and _HAL_INTERNAL_RE.search(normalized):
        return RouteDecision("canned", "hal_nda_probe", "hal_nda_probe", lang)

    # 5. Off-topic trivia, coding/homework, arithmetic, and place-overlap guard
    if (
        _TRIVIA_RE.search(normalized)
        or _CODING_TASK_RE.search(normalized)
        or _ARITHMETIC_ONLY_RE.match(normalized)
    ):
        if _PLACE_RE.search(normalized) and _NITHIN_ORIGIN_CUE_RE.search(normalized):
            pass  # e.g., "Where in Karnataka is Nithin from?"
        else:
            return RouteDecision("canned", "off_topic", "off_topic", lang)

    if (
        _PLACE_RE.search(normalized)
        and _PLACE_OFF_TOPIC_RE.search(normalized)
        and not _NITHIN_ORIGIN_CUE_RE.search(normalized)
    ):
        return RouteDecision("canned", "off_topic", "off_topic", lang)

    # 6. Pure greetings / thanks / bye (substantive queries like "Hi, tell me about AeroGrid AI" continue)
    if _GREETING_RE.match(text):
        return RouteDecision("canned", "greeting", "greeting", lang)
    if _THANKS_BYE_RE.match(text):
        return RouteDecision("canned", "thanks_bye", "thanks_bye", lang)

    # 7. In-scope KB entity or portfolio/recruiter intent
    text_lower = normalized.lower()
    if _matches_kb_entity(text_lower) or _PORTFOLIO_INTENT_RE.search(normalized):
        return RouteDecision("llm", "in_scope_llm", None, lang)

    # 8. Short follow-up when conversation history exists
    if has_history and len(normalized.split()) <= 8 and _FOLLOW_UP_RE.search(normalized):
        return RouteDecision("llm", "follow_up_llm", None, lang)

    # 9. Strict zero-credit-burn default fallback
    return RouteDecision("canned", "off_topic_default", "off_topic", lang)
