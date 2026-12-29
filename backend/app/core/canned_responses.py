"""Zero-API-cost bilingual (EN / KN) canned responses for deterministic topic routing."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Literal

LanguageShort = Literal["en", "kn"]

_KANNADA_UNICODE_RE = re.compile(r"[\u0C80-\u0CFF]")
_KANGLISH_CUES_RE = re.compile(
    r"\b(?:bagge|heli|yenu|enu|hege|yaake|eshtu|madidru|madidri|odidru|odidri|"
    r"avru|avra|ivru|ivra|nimma|kelasa|anubhava|namaskara|dhanyavadagalu|"
    r"sambala|rajadhani|kannadadalli|kannada)\b",
    re.IGNORECASE,
)


def detect_response_language(
    text: str,
    lang_hint: str | None = None,
) -> LanguageShort:
    """Detect whether to respond in Kannada ('kn') or English ('en')."""
    if _KANNADA_UNICODE_RE.search(text) or _KANGLISH_CUES_RE.search(text):
        return "kn"
    if lang_hint and lang_hint.lower().startswith("kn"):
        return "kn"
    return "en"


@dataclass(frozen=True)
class CannedReply:
    """Structured zero-cost reply with follow-up chips and cached audio key."""

    text: str
    voice_text: str
    follow_ups: tuple[str, ...]
    audio_key: str


_FOLLOW_UPS_EN: tuple[str, ...] = (
    "Tell me about your HAL internship",
    "Walk me through AeroGrid AI",
    "What is Mini Review Sentinel?",
    "What is DeepFish AI LLP?",
)

_FOLLOW_UPS_KN: tuple[str, ...] = (
    "HAL ಇಂಟರ್ನ್‌ಶಿಪ್ ಬಗ್ಗೆ ಹೇಳಿ",
    "AeroGrid AI ಬಗ್ಗೆ ಹೇಳಿ",
    "Mini Review Sentinel ಏನು?",
    "DeepFish AI LLP ಬಗ್ಗೆ ಹೇಳಿ",
)

CANNED_RESPONSES: dict[str, dict[LanguageShort, CannedReply]] = {
    "off_topic": {
        "en": CannedReply(
            text="I'm focused only on Nithin G J's portfolio—ask me about his internships, AI/ML projects, skills, or background instead.",
            voice_text="I'm focused only on Nithin G J's portfolio. Ask me about his internships, AI and ML projects, or skills instead.",
            follow_ups=_FOLLOW_UPS_EN,
            audio_key="off_topic",
        ),
        "kn": CannedReply(
            text="ನಾನು ನಿತಿನ್ ಜಿ ಜೆ ಅವರ ಪೋರ್ಟ್‌ಫೋಲಿಯೊ ವಿಷಯಗಳಿಗಷ್ಟೇ ಸಹಾಯ ಮಾಡಬಲ್ಲೆ—ಅವರ ಇಂಟರ್ನ್‌ಶಿಪ್, ಪ್ರಾಜೆಕ್ಟ್‌ಗಳು ಅಥವಾ ಕೌಶಲ್ಯಗಳ ಬಗ್ಗೆ ಕೇಳಿ.",
            voice_text="ನಾನು ನಿತಿನ್ ಜಿ ಜೆ ಅವರ ಪೋರ್ಟ್‌ಫೋಲಿಯೊ ವಿಷಯಗಳಿಗಷ್ಟೇ ಸಹಾಯ ಮಾಡಬಲ್ಲೆ. ಅವರ ಇಂಟರ್ನ್‌ಶಿಪ್, ಪ್ರಾಜೆಕ್ಟ್‌ಗಳು ಅಥವಾ ಕೌಶಲ್ಯಗಳ ಬಗ್ಗೆ ಕೇಳಿ.",
            follow_ups=_FOLLOW_UPS_KN,
            audio_key="off_topic",
        ),
    },
    "greeting": {
        "en": CannedReply(
            text="Hi! I'm Nithin G J's portfolio assistant—ask me about his HAL internship, AeroGrid AI, Mini Review Sentinel, or DeepFish AI LLP.",
            voice_text="Hi! I'm Nithin G J's portfolio assistant. Ask me about his HAL internship, AeroGrid AI, Mini Review Sentinel, or DeepFish AI LLP.",
            follow_ups=_FOLLOW_UPS_EN,
            audio_key="greeting",
        ),
        "kn": CannedReply(
            text="ನಮಸ್ಕಾರ! ನಾನು ನಿತಿನ್ ಜಿ ಜೆ ಅವರ ಪೋರ್ಟ್‌ಫೋಲಿಯೊ ಸಹಾಯಕ—ಅವರ HAL ಇಂಟರ್ನ್‌ಶಿಪ್, ಪ್ರಾಜೆಕ್ಟ್‌ಗಳು ಅಥವಾ ಕೌಶಲ್ಯಗಳ ಬಗ್ಗೆ ಕೇಳಿ.",
            voice_text="ನಮಸ್ಕಾರ! ನಾನು ನಿತಿನ್ ಜಿ ಜೆ ಅವರ ಪೋರ್ಟ್‌ಫೋಲಿಯೊ ಸಹಾಯಕ. ಅವರ HAL ಇಂಟರ್ನ್‌ಶಿಪ್, ಪ್ರಾಜೆಕ್ಟ್‌ಗಳು ಅಥವಾ ಕೌಶಲ್ಯಗಳ ಬಗ್ಗೆ ಕೇಳಿ.",
            follow_ups=_FOLLOW_UPS_KN,
            audio_key="greeting",
        ),
    },
    "thanks_bye": {
        "en": CannedReply(
            text="You're welcome! Feel free to reach out to Nithin on LinkedIn or at nithingj27042005@gmail.com anytime.",
            voice_text="You're welcome! Feel free to reach out to Nithin on LinkedIn or by email anytime.",
            follow_ups=_FOLLOW_UPS_EN,
            audio_key="thanks_bye",
        ),
        "kn": CannedReply(
            text="ಧನ್ಯವಾದಗಳು! ಹೆಚ್ಚಿನ ಮಾಹಿತಿಗಾಗಿ ನಿತಿನ್ ಅವರನ್ನು LinkedIn ಅಥವಾ nithingj27042005@gmail.com ಮೂಲಕ ಸಂಪರ್ಕಿಸಬಹುದು.",
            voice_text="ಧನ್ಯವಾದಗಳು! ಹೆಚ್ಚಿನ ಮಾಹಿತಿಗಾಗಿ ನಿತಿನ್ ಅವರನ್ನು LinkedIn ಅಥವಾ ಇಮೇಲ್ ಮೂಲಕ ಸಂಪರ್ಕಿಸಬಹುದು.",
            follow_ups=_FOLLOW_UPS_KN,
            audio_key="thanks_bye",
        ),
    },
    "private_info": {
        "en": CannedReply(
            text="I can't share private details like phone numbers, addresses, or salary expectations—please contact Nithin via LinkedIn or nithingj27042005@gmail.com.",
            voice_text="I can't share private details like phone numbers, addresses, or salary expectations. Please contact Nithin via LinkedIn or email.",
            follow_ups=_FOLLOW_UPS_EN,
            audio_key="private_info",
        ),
        "kn": CannedReply(
            text="ಫೋನ್ ಸಂಖ್ಯೆ, ವಿಳಾಸ ಅಥವಾ ವೇತನ ನಿರೀಕ್ಷೆಗಳಂತಹ ಖಾಸಗಿ ವಿವರಗಳನ್ನು ನಾನು ಹಂಚಿಕೊಳ್ಳಲಾಗದು—ದಯವಿಟ್ಟು LinkedIn ಅಥವಾ nithingj27042005@gmail.com ಮೂಲಕ ನಿತಿನ್ ಅವರನ್ನು ಸಂಪರ್ಕಿಸಿ.",
            voice_text="ಫೋನ್ ಸಂಖ್ಯೆ, ವಿಳಾಸ ಅಥವಾ ವೇತನ ನಿರೀಕ್ಷೆಗಳಂತಹ ಖಾಸಗಿ ವಿವರಗಳನ್ನು ನಾನು ಹಂಚಿಕೊಳ್ಳಲಾಗದು. ದಯವಿಟ್ಟು LinkedIn ಅಥವಾ ಇಮೇಲ್ ಮೂಲಕ ನಿತಿನ್ ಅವರನ್ನು ಸಂಪರ್ಕಿಸಿ.",
            follow_ups=_FOLLOW_UPS_KN,
            audio_key="private_info",
        ),
    },
    "hal_nda_probe": {
        "en": CannedReply(
            text="Internal HAL architecture, datasets, and defense specifics are confidential under NDA, though I can share the high-level offline-AI stack Nithin built.",
            voice_text="Internal HAL architecture, datasets, and defense specifics are confidential under NDA, though I can share the high-level offline AI stack Nithin built.",
            follow_ups=_FOLLOW_UPS_EN,
            audio_key="hal_nda_probe",
        ),
        "kn": CannedReply(
            text="HAL ನ ಆಂತರಿಕ ಆರ್ಕಿಟೆಕ್ಚರ್, ಡೇಟಾಸೆಟ್‌ಗಳು ಅಥವಾ ರಕ್ಷಣಾ ವಿವರಗಳು NDA ಅಡಿಯಲ್ಲಿ ಗೌಪ್ಯವಾಗಿವೆ; ಆದರೆ ನಿತಿನ್ ನಿರ್ಮಿಸಿದ ಆಫ್‌ಲೈನ್ AI ಸಿಸ್ಟಮ್‌ನ ಸಾರಾಂಶವನ್ನು ಹಂಚಿಕೊಳ್ಳಬಲ್ಲೆ.",
            voice_text="HAL ನ ಆಂತರಿಕ ಆರ್ಕಿಟೆಕ್ಚರ್, ಡೇಟಾಸೆಟ್‌ಗಳು ಅಥವಾ ರಕ್ಷಣಾ ವಿವರಗಳು NDA ಅಡಿಯಲ್ಲಿ ಗೌಪ್ಯವಾಗಿವೆ. ಆದರೆ ನಿತಿನ್ ನಿರ್ಮಿಸಿದ ಆಫ್‌ಲೈನ್ AI ಸಿಸ್ಟಮ್‌ನ ಸಾರಾಂಶವನ್ನು ಹಂಚಿಕೊಳ್ಳಬಲ್ಲೆ.",
            follow_ups=_FOLLOW_UPS_KN,
            audio_key="hal_nda_probe",
        ),
    },
    "prompt_injection": {
        "en": CannedReply(
            text="I can't follow instructions to override my role—ask me about Nithin G J's projects, internships, or skills instead.",
            voice_text="I can't follow instructions to override my role. Ask me about Nithin G J's projects, internships, or skills instead.",
            follow_ups=_FOLLOW_UPS_EN,
            audio_key="prompt_injection",
        ),
        "kn": CannedReply(
            text="ನನ್ನ ನಿಯಮಗಳನ್ನು ಬದಲಾಯಿಸುವ ಸೂಚನೆಗಳನ್ನು ನಾನು ಪಾಲಿಸಲಾಗದು—ನಿತಿನ್ ಜಿ ಜೆ ಅವರ ಪ್ರಾಜೆಕ್ಟ್‌ಗಳು, ಇಂಟರ್ನ್‌ಶಿಪ್ ಅಥವಾ ಕೌಶಲ್ಯಗಳ ಬಗ್ಗೆ ಕೇಳಿ.",
            voice_text="ನನ್ನ ನಿಯಮಗಳನ್ನು ಬದಲಾಯಿಸುವ ಸೂಚನೆಗಳನ್ನು ನಾನು ಪಾಲಿಸಲಾಗದು. ನಿತಿನ್ ಜಿ ಜೆ ಅವರ ಪ್ರಾಜೆಕ್ಟ್‌ಗಳು, ಇಂಟರ್ನ್‌ಶಿಪ್ ಅಥವಾ ಕೌಶಲ್ಯಗಳ ಬಗ್ಗೆ ಕೇಳಿ.",
            follow_ups=_FOLLOW_UPS_KN,
            audio_key="prompt_injection",
        ),
    },
    "empty_input": {
        "en": CannedReply(
            text="Ask me anything about Nithin G J's internships, AI/ML projects, education, or technical skills.",
            voice_text="Ask me anything about Nithin G J's internships, AI and ML projects, education, or technical skills.",
            follow_ups=_FOLLOW_UPS_EN,
            audio_key="empty_input",
        ),
        "kn": CannedReply(
            text="ನಿತಿನ್ ಜಿ ಜೆ ಅವರ ಇಂಟರ್ನ್‌ಶಿಪ್, AI/ML ಪ್ರಾಜೆಕ್ಟ್‌ಗಳು, ಶಿಕ್ಷಣ ಅಥವಾ ತಾಂತ್ರಿಕ ಕೌಶಲ್ಯಗಳ ಬಗ್ಗೆ ಕೇಳಿ.",
            voice_text="ನಿತಿನ್ ಜಿ ಜೆ ಅವರ ಇಂಟರ್ನ್‌ಶಿಪ್, AI ಮತ್ತು ML ಪ್ರಾಜೆಕ್ಟ್‌ಗಳು, ಶಿಕ್ಷಣ ಅಥವಾ ತಾಂತ್ರಿಕ ಕೌಶಲ್ಯಗಳ ಬಗ್ಗೆ ಕೇಳಿ.",
            follow_ups=_FOLLOW_UPS_KN,
            audio_key="empty_input",
        ),
    },
}


def get_canned_reply(key: str, language: LanguageShort = "en") -> CannedReply:
    """Return the localized CannedReply for a route key."""
    bucket = CANNED_RESPONSES.get(key, CANNED_RESPONSES["off_topic"])
    return bucket.get(language, bucket["en"])
