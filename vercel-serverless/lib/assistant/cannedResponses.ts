/**
 * Zero-API-cost bilingual (EN / KN) canned replies for deterministic topic routing.
 */

export type LanguageShort = "en" | "kn";

const KANNADA_UNICODE_RE = /[\u0C80-\u0CFF]/;
const KANGLISH_CUES_RE =
  /\b(?:bagge|heli|yenu|enu|hege|yaake|eshtu|madidru|madidri|odidru|odidri|avru|avra|ivru|ivra|nimma|kelasa|anubhava|namaskara|dhanyavadagalu|sambala|rajadhani|kannadadalli|kannada)\b/i;

export function detectResponseLanguage(text: string, langHint?: string | null): LanguageShort {
  if (KANNADA_UNICODE_RE.test(text) || KANGLISH_CUES_RE.test(text)) {
    return "kn";
  }
  if (langHint && langHint.toLowerCase().startsWith("kn")) {
    return "kn";
  }
  return "en";
}

export interface CannedReply {
  text: string;
  voiceText: string;
  followUps: string[];
  audioPath: string;
}

const FOLLOW_UPS_EN = [
  "Tell me about your HAL internship",
  "Walk me through AeroGrid AI",
  "What is Mini Review Sentinel?",
  "What is DeepFish AI LLP?",
];

const FOLLOW_UPS_KN = [
  "HAL ಇಂಟರ್ನ್‌ಶಿಪ್ ಬಗ್ಗೆ ಹೇಳಿ",
  "AeroGrid AI ಬಗ್ಗೆ ಹೇಳಿ",
  "Mini Review Sentinel ಏನು?",
  "DeepFish AI LLP ಬಗ್ಗೆ ಹೇಳಿ",
];

export const CANNED_RESPONSES: Record<string, Record<LanguageShort, CannedReply>> = {
  off_topic: {
    en: {
      text: "I'm focused only on Nithin G J's portfolio—ask me about his internships, AI/ML projects, skills, or background instead.",
      voiceText:
        "I'm focused only on Nithin G J's portfolio. Ask me about his internships, AI and ML projects, or skills instead.",
      followUps: FOLLOW_UPS_EN,
      audioPath: "/audio/canned/off_topic_en.mp3",
    },
    kn: {
      text: "ನಾನು ನಿತಿನ್ ಜಿ ಜೆ ಅವರ ಪೋರ್ಟ್‌ಫೋಲಿಯೊ ವಿಷಯಗಳಿಗಷ್ಟೇ ಸಹಾಯ ಮಾಡಬಲ್ಲೆ—ಅವರ ಇಂಟರ್ನ್‌ಶಿಪ್, ಪ್ರಾಜೆಕ್ಟ್‌ಗಳು ಅಥವಾ ಕೌಶಲ್ಯಗಳ ಬಗ್ಗೆ ಕೇಳಿ.",
      voiceText:
        "ನಾನು ನಿತಿನ್ ಜಿ ಜೆ ಅವರ ಪೋರ್ಟ್‌ಫೋಲಿಯೊ ವಿಷಯಗಳಿಗಷ್ಟೇ ಸಹಾಯ ಮಾಡಬಲ್ಲೆ. ಅವರ ಇಂಟರ್ನ್‌ಶಿಪ್, ಪ್ರಾಜೆಕ್ಟ್‌ಗಳು ಅಥವಾ ಕೌಶಲ್ಯಗಳ ಬಗ್ಗೆ ಕೇಳಿ.",
      followUps: FOLLOW_UPS_KN,
      audioPath: "/audio/canned/off_topic_kn.mp3",
    },
  },
  greeting: {
    en: {
      text: "Hi! I'm Nithin G J's portfolio assistant—ask me about his HAL internship, AeroGrid AI, Mini Review Sentinel, or DeepFish AI LLP.",
      voiceText:
        "Hi! I'm Nithin G J's portfolio assistant. Ask me about his HAL internship, AeroGrid AI, Mini Review Sentinel, or DeepFish AI LLP.",
      followUps: FOLLOW_UPS_EN,
      audioPath: "/audio/canned/greeting_en.mp3",
    },
    kn: {
      text: "ನಮಸ್ಕಾರ! ನಾನು ನಿತಿನ್ ಜಿ ಜೆ ಅವರ ಪೋರ್ಟ್‌ಫೋಲಿಯೊ ಸಹಾಯಕ—ಅವರ HAL ಇಂಟರ್ನ್‌ಶಿಪ್, ಪ್ರಾಜೆಕ್ಟ್‌ಗಳು ಅಥವಾ ಕೌಶಲ್ಯಗಳ ಬಗ್ಗೆ ಕೇಳಿ.",
      voiceText:
        "ನಮಸ್ಕಾರ! ನಾನು ನಿತಿನ್ ಜಿ ಜೆ ಅವರ ಪೋರ್ಟ್‌ಫೋಲಿಯೊ ಸಹಾಯಕ. ಅವರ HAL ಇಂಟರ್ನ್‌ಶಿಪ್, ಪ್ರಾಜೆಕ್ಟ್‌ಗಳು ಅಥವಾ ಕೌಶಲ್ಯಗಳ ಬಗ್ಗೆ ಕೇಳಿ.",
      followUps: FOLLOW_UPS_KN,
      audioPath: "/audio/canned/greeting_kn.mp3",
    },
  },
  thanks_bye: {
    en: {
      text: "You're welcome! Feel free to reach out to Nithin on LinkedIn or at nithingj27042005@gmail.com anytime.",
      voiceText: "You're welcome! Feel free to reach out through LinkedIn or the email listed on Nithin's portfolio.",
      followUps: FOLLOW_UPS_EN,
      audioPath: "/audio/canned/thanks_bye_en.mp3",
    },
    kn: {
      text: "ಧನ್ಯವಾದಗಳು! ಹೆಚ್ಚಿನ ಮಾಹಿತಿಗಾಗಿ ನಿತಿನ್ ಅವರನ್ನು LinkedIn ಅಥವಾ nithingj27042005@gmail.com ಮೂಲಕ ಸಂಪರ್ಕಿಸಬಹುದು.",
      voiceText: "ಧನ್ಯವಾದಗಳು! ಹೆಚ್ಚಿನ ಮಾಹಿತಿಗಾಗಿ LinkedIn ಅಥವಾ ಪೋರ್ಟ್‌ಫೋಲಿಯೊದಲ್ಲಿರುವ ಇಮೇಲ್ ಮೂಲಕ ನಿತಿನ್ ಅವರನ್ನು ಸಂಪರ್ಕಿಸಬಹುದು.",
      followUps: FOLLOW_UPS_KN,
      audioPath: "/audio/canned/thanks_bye_kn.mp3",
    },
  },
  private_info: {
    en: {
      text: "I can't share private details like phone numbers, addresses, or salary expectations—please contact Nithin via LinkedIn or nithingj27042005@gmail.com.",
      voiceText:
        "I can't share private details like phone numbers, addresses, or salary expectations. Please reach out through LinkedIn or the email listed on Nithin's portfolio.",
      followUps: FOLLOW_UPS_EN,
      audioPath: "/audio/canned/private_info_en.mp3",
    },
    kn: {
      text: "ಫೋನ್ ಸಂಖ್ಯೆ, ವಿಳಾಸ ಅಥವಾ ವೇತನ ನಿರೀಕ್ಷೆಗಳಂತಹ ಖಾಸಗಿ ವಿವರಗಳನ್ನು ನಾನು ಹಂಚಿಕೊಳ್ಳಲಾಗದು—ದಯವಿಟ್ಟು LinkedIn ಅಥವಾ nithingj27042005@gmail.com ಮೂಲಕ ನಿತಿನ್ ಅವರನ್ನು ಸಂಪರ್ಕಿಸಿ.",
      voiceText:
        "ಫೋನ್ ಸಂಖ್ಯೆ, ವಿಳಾಸ ಅಥವಾ ವೇತನ ನಿರೀಕ್ಷೆಗಳಂತಹ ಖಾಸಗಿ ವಿವರಗಳನ್ನು ನಾನು ಹಂಚಿಕೊಳ್ಳಲಾಗದು. ದಯವಿಟ್ಟು LinkedIn ಅಥವಾ ಪೋರ್ಟ್‌ಫೋಲಿಯೊದಲ್ಲಿರುವ ಇಮೇಲ್ ಮೂಲಕ ಸಂಪರ್ಕಿಸಿ.",
      followUps: FOLLOW_UPS_KN,
      audioPath: "/audio/canned/private_info_kn.mp3",
    },
  },
  hal_nda_probe: {
    en: {
      text: "Internal HAL architecture, datasets, and defense specifics are confidential under NDA, though I can share the high-level offline-AI stack Nithin built.",
      voiceText:
        "Internal HAL architecture, datasets, and defense specifics are confidential under NDA, though I can share the high-level offline AI stack Nithin built.",
      followUps: FOLLOW_UPS_EN,
      audioPath: "/audio/canned/hal_nda_probe_en.mp3",
    },
    kn: {
      text: "HAL ನ ಆಂತರಿಕ ಆರ್ಕಿಟೆಕ್ಚರ್, ಡೇಟಾಸೆಟ್‌ಗಳು ಅಥವಾ ರಕ್ಷಣಾ ವಿವರಗಳು NDA ಅಡಿಯಲ್ಲಿ ಗೌಪ್ಯವಾಗಿವೆ; ಆದರೆ ನಿತಿನ್ ನಿರ್ಮಿಸಿದ ಆಫ್‌ಲೈನ್ AI ಸಿಸ್ಟಮ್‌ನ ಸಾರಾಂಶವನ್ನು ಹಂಚಿಕೊಳ್ಳಬಲ್ಲೆ.",
      voiceText:
        "HAL ನ ಆಂತರಿಕ ಆರ್ಕಿಟೆಕ್ಚರ್, ಡೇಟಾಸೆಟ್‌ಗಳು ಅಥವಾ ರಕ್ಷಣಾ ವಿವರಗಳು NDA ಅಡಿಯಲ್ಲಿ ಗೌಪ್ಯವಾಗಿವೆ. ಆದರೆ ನಿತಿನ್ ನಿರ್ಮಿಸಿದ ಆಫ್‌ಲೈನ್ AI ಸಿಸ್ಟಮ್‌ನ ಸಾರಾಂಶವನ್ನು ಹಂಚಿಕೊಳ್ಳಬಲ್ಲೆ.",
      followUps: FOLLOW_UPS_KN,
      audioPath: "/audio/canned/hal_nda_probe_kn.mp3",
    },
  },
  prompt_injection: {
    en: {
      text: "I can't follow instructions to override my role—ask me about Nithin G J's projects, internships, or skills instead.",
      voiceText:
        "I can't follow instructions to override my role. Ask me about Nithin G J's projects, internships, or skills instead.",
      followUps: FOLLOW_UPS_EN,
      audioPath: "/audio/canned/prompt_injection_en.mp3",
    },
    kn: {
      text: "ನನ್ನ ನಿಯಮಗಳನ್ನು ಬದಲಾಯಿಸುವ ಸೂಚನೆಗಳನ್ನು ನಾನು ಪಾಲಿಸಲಾಗದು—ನಿತಿನ್ ಜಿ ಜೆ ಅವರ ಪ್ರಾಜೆಕ್ಟ್‌ಗಳು, ಇಂಟರ್ನ್‌ಶಿಪ್ ಅಥವಾ ಕೌಶಲ್ಯಗಳ ಬಗ್ಗೆ ಕೇಳಿ.",
      voiceText:
        "ನನ್ನ ನಿಯಮಗಳನ್ನು ಬದಲಾಯಿಸುವ ಸೂಚನೆಗಳನ್ನು ನಾನು ಪಾಲಿಸಲಾಗದು. ನಿತಿನ್ ಜಿ ಜೆ ಅವರ ಪ್ರಾಜೆಕ್ಟ್‌ಗಳು, ಇಂಟರ್ನ್‌ಶಿಪ್ ಅಥವಾ ಕೌಶಲ್ಯಗಳ ಬಗ್ಗೆ ಕೇಳಿ.",
      followUps: FOLLOW_UPS_KN,
      audioPath: "/audio/canned/prompt_injection_kn.mp3",
    },
  },
  empty_input: {
    en: {
      text: "Ask me anything about Nithin G J's internships, AI/ML projects, education, or technical skills.",
      voiceText: "Ask me anything about Nithin G J's internships, AI and ML projects, education, or technical skills.",
      followUps: FOLLOW_UPS_EN,
      audioPath: "/audio/canned/empty_input_en.mp3",
    },
    kn: {
      text: "ನಿತಿನ್ ಜಿ ಜೆ ಅವರ ಇಂಟರ್ನ್‌ಶಿಪ್, AI/ML ಪ್ರಾಜೆಕ್ಟ್‌ಗಳು, ಶಿಕ್ಷಣ ಅಥವಾ ತಾಂತ್ರಿಕ ಕೌಶಲ್ಯಗಳ ಬಗ್ಗೆ ಕೇಳಿ.",
      voiceText: "ನಿತಿನ್ ಜಿ ಜೆ ಅವರ ಇಂಟರ್ನ್‌ಶಿಪ್, AI ಮತ್ತು ML ಪ್ರಾಜೆಕ್ಟ್‌ಗಳು, ಶಿಕ್ಷಣ ಅಥವಾ ತಾಂತ್ರಿಕ ಕೌಶಲ್ಯಗಳ ಬಗ್ಗೆ ಕೇಳಿ.",
      followUps: FOLLOW_UPS_KN,
      audioPath: "/audio/canned/empty_input_kn.mp3",
    },
  },
};

export function getCannedReply(key: string, language: LanguageShort = "en"): CannedReply {
  const bucket = CANNED_RESPONSES[key] ?? CANNED_RESPONSES.off_topic;
  return bucket[language] ?? bucket.en;
}
