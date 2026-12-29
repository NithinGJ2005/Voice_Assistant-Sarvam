/**
 * Exact/normalized FAQ cache for the top 8 recruiter chip questions (EN + KN).
 * Returns instant grounded answers + static CDN MP3 paths at Rs 0.00 LLM + Rs 0.00 TTS cost.
 */

import { LanguageShort } from "./cannedResponses";

export interface FaqEntry {
  id: string;
  patterns: string[];
  answer: Record<LanguageShort, string>;
  voiceText: Record<LanguageShort, string>;
  followUps: Record<LanguageShort, string[]>;
}

export const FAQ_ENTRIES: FaqEntry[] = [
  {
    id: "hal",
    patterns: [
      "tell me about your hal internship",
      "hal internship",
      "hal",
      "hal ಇಂಟರ್ನ್‌ಶಿಪ್ ಬಗ್ಗೆ ಹೇಳಿ",
      "hal internship bagge heli",
    ],
    answer: {
      en: "At Hindustan Aeronautics Limited (HAL, Sep–Oct 2026, Bengaluru), Nithin architected an offline, multi-agent enterprise AI system using locally deployed LLMs via Ollama, FastAPI, LangGraph, RAG, MCP, and React with RBAC and audit logging. Internal architecture and defense specifics are confidential under NDA.",
      kn: "HAL (ಸೆಪ್ಟೆಂಬರ್–ಅಕ್ಟೋಬರ್ 2026, ಬೆಂಗಳೂರು) ನಲ್ಲಿ ನಿತಿನ್ Ollama, FastAPI, LangGraph, RAG, MCP ಮತ್ತು React ಬಳಸಿ ಆಫ್‌ಲೈನ್ ಮಲ್ಟಿ-ಏಜೆಂಟ್ ಎಂಟರ್‌ಪ್ರೈಸ್ AI ಸಿಸ್ಟಮ್ ನಿರ್ಮಿಸಿದರು. ಆಂತರಿಕ ವಿವರಗಳು NDA ಅಡಿಯಲ್ಲಿ ಗೌಪ್ಯವಾಗಿವೆ.",
    },
    voiceText: {
      en: "At HAL in Bengaluru, Nithin built an offline multi-agent enterprise AI system using Ollama, FastAPI, LangGraph, and RAG with role-based access control. Internal specifics remain confidential under NDA.",
      kn: "ಬೆಂಗಳೂರಿನ HAL ನಲ್ಲಿ ನಿತಿನ್ Ollama, FastAPI, LangGraph ಮತ್ತು RAG ಬಳಸಿ ಆಫ್‌ಲೈನ್ AI ಸಿಸ್ಟಮ್ ನಿರ್ಮಿಸಿದರು. ಆಂತರಿಕ ವಿವರಗಳು NDA ಅಡಿಯಲ್ಲಿ ಗೌಪ್ಯವಾಗಿವೆ.",
    },
    followUps: {
      en: ["Walk me through AeroGrid AI", "What is Mini Review Sentinel?", "Education & 8.1 CGPA"],
      kn: ["AeroGrid AI ಬಗ್ಗೆ ಹೇಳಿ", "Mini Review Sentinel ಏನು?", "ಶಿಕ್ಷಣ ಮತ್ತು ಕೌಶಲ್ಯಗಳು"],
    },
  },
  {
    id: "aerogrid",
    patterns: [
      "walk me through aerogrid ai",
      "tell me about aerogrid ai",
      "aerogrid ai",
      "aerogrid",
      "aerogrid ai ಬಗ್ಗೆ ಹೇಳಿ",
      "aerogrid ai bagge heli",
    ],
    answer: {
      en: "AeroGrid AI is a private, self-hosted enterprise intranet AI assistant built with Python, FastAPI, React, LangGraph, RAG, locally hosted Qwen 2.5 3B via Ollama, schema-validated MCP-style tools, read-only SQLite queries, Docker, and Nginx — zero external AI APIs required.",
      kn: "AeroGrid AI ಎಂಬುದು ಬಾಹ್ಯ AI APIಗಳಿಲ್ಲದೆ ಕಾರ್ಯನಿರ್ವಹಿಸುವ ಪ್ರೈವೇಟ್ ಎಂಟರ್‌ಪ್ರೈಸ್ ಇಂಟ್ರಾನೆಟ್ AI ಅಸಿಸ್ಟೆಂಟ್. ಇದನ್ನು Python, FastAPI, React, LangGraph, RAG, Qwen 2.5 3B (Ollama), SQLite, Docker ಮತ್ತು Nginx ಬಳಸಿ ನಿರ್ಮಿಸಲಾಗಿದೆ.",
    },
    voiceText: {
      en: "AeroGrid AI is a self-hosted enterprise intranet AI assistant powered by Qwen 2.5 3B via Ollama, FastAPI, LangGraph, and RAG, running entirely without external APIs.",
      kn: "AeroGrid AI ಎಂಬುದು ಬಾಹ್ಯ APIಗಳಿಲ್ಲದೆ Ollama, FastAPI, LangGraph ಮತ್ತು RAG ಮೂಲಕ ಕಾರ್ಯನಿರ್ವಹಿಸುವ ಪ್ರೈವೇಟ್ AI ಅಸಿಸ್ಟೆಂಟ್.",
    },
    followUps: {
      en: ["What is Mini Review Sentinel?", "Tell me about your HAL internship", "What is DeepFish AI LLP?"],
      kn: ["Mini Review Sentinel ಏನು?", "HAL ಇಂಟರ್ನ್‌ಶಿಪ್ ಬಗ್ಗೆ ಹೇಳಿ", "DeepFish AI LLP ಬಗ್ಗೆ ಹೇಳಿ"],
    },
  },
  {
    id: "reviewsentinel",
    patterns: [
      "what is mini review sentinel",
      "mini review sentinel",
      "reviewsentinel",
      "review sentinel",
      "mini review sentinel ಏನು",
    ],
    answer: {
      en: "Mini Review Sentinel is an AI-powered Python code review system combining deterministic AST static analysis with Gemini API contextual review, SQLite caching, prompt-injection defenses, CLI/web UIs, and Markdown/SARIF/PDF exports — backed by 110 passing pytest tests and a live Vercel deployment.",
      kn: "Mini Review Sentinel ಎಂಬುದು AST ಸ್ಟ್ಯಾಟಿಕ್ ಅನಾಲಿಸಿಸ್ ಮತ್ತು Gemini API ಅನ್ನು ಸಂಯೋಜಿಸುವ AI ಕೋಡ್ ರಿವ್ಯೂ ಸಿಸ್ಟಮ್. ಇದರಲ್ಲಿ 110 ಪಾಸಿಂಗ್ pytest ಟೆಸ್ಟ್‌ಗಳು ಮತ್ತು ಲೈವ್ Vercel ಡೆಪ್ಲಾಯ್‌ಮೆಂಟ್ ಇದೆ.",
    },
    voiceText: {
      en: "Mini Review Sentinel combines deterministic AST static analysis with Gemini contextual code review, exporting Markdown, SARIF, and PDF reports, with 110 passing pytest tests.",
      kn: "Mini Review Sentinel AST ಸ್ಟ್ಯಾಟಿಕ್ ಅನಾಲಿಸಿಸ್ ಮತ್ತು Gemini ಕೋಡ್ ರಿವ್ಯೂ ಅನ್ನು ಸಂಯೋಜಿಸುತ್ತದೆ, ಮತ್ತು 110 ಪಾಸಿಂಗ್ pytest ಟೆಸ್ಟ್‌ಗಳನ್ನು ಹೊಂದಿದೆ.",
    },
    followUps: {
      en: ["Explain ClassifAI", "Walk me through AeroGrid AI", "What is DeepFish AI LLP?"],
      kn: ["ClassifAI ಬಗ್ಗೆ ಹೇಳಿ", "AeroGrid AI ಬಗ್ಗೆ ಹೇಳಿ", "DeepFish AI LLP ಬಗ್ಗೆ ಹೇಳಿ"],
    },
  },
  {
    id: "classifai",
    patterns: [
      "explain classifai",
      "what is classifai",
      "classifai",
      "classifai ಬಗ್ಗೆ ಹೇಳಿ",
    ],
    answer: {
      en: "ClassifAI is a deep learning waste classification system (TensorFlow, Keras, MobileNetV2 transfer learning, Streamlit) classifying 6 waste categories with UN SDG mapping and recycling impact estimates at 6.84 ms average inference latency per image.",
      kn: "ClassifAI ಎಂಬುದು TensorFlow, Keras ಮತ್ತು MobileNetV2 ಬಳಸುವ ತ್ಯಾಜ್ಯ ವರ್ಗೀಕರಣ ಸಿಸ್ಟಮ್. ಇದು 6 ವರ್ಗಗಳನ್ನು ಗುರುತಿಸುತ್ತದೆ ಮತ್ತು ಪ್ರತಿ ಚಿತ್ರಕ್ಕೆ ಸರಾಸರಿ 6.84 ms ಲೇಟೆನ್ಸಿ ಹೊಂದಿದೆ.",
    },
    voiceText: {
      en: "ClassifAI uses MobileNetV2 transfer learning in TensorFlow and Keras to classify six waste categories at 6.84 milliseconds average inference latency per image.",
      kn: "ClassifAI MobileNetV2 ಬಳಸಿ ಆರು ತ್ಯಾಜ್ಯ ವರ್ಗಗಳನ್ನು 6.84 ಮಿಲಿಸೆಕೆಂಡ್ ಸರಾಸರಿ ಲೇಟೆನ್ಸಿಯಲ್ಲಿ ಗುರುತಿಸುತ್ತದೆ.",
    },
    followUps: {
      en: ["How does Microsleep Detection work?", "What is Mini Review Sentinel?", "Education & 8.1 CGPA"],
      kn: ["Microsleep Detection ಹೇಗೆ ಕೆಲಸ ಮಾಡುತ್ತದೆ?", "Mini Review Sentinel ಏನು?", "ಶಿಕ್ಷಣ ಮತ್ತು ಕೌಶಲ್ಯಗಳು"],
    },
  },
  {
    id: "microsleep",
    patterns: [
      "how does microsleep detection work",
      "microsleep detection",
      "ai-powered microsleep detection system",
      "microsleep detection ಹೇಗೆ ಕೆಲಸ ಮಾಡುತ್ತದೆ",
    ],
    answer: {
      en: "The AI-Powered Microsleep Detection System detects real-time driver fatigue using Python, OpenCV, MediaPipe facial landmarks, and Eye Aspect Ratio (EAR), paired with a Next.js, React, Tailwind CSS, and Recharts dashboard for live alerts and session analytics.",
      kn: "AI-Powered Microsleep Detection System Python, OpenCV, MediaPipe ಮತ್ತು Eye Aspect Ratio (EAR) ಬಳಸಿ ಡ್ರೈವರ್ ದಣಿವನ್ನು ರಿಯಲ್-ಟೈಮ್‌ನಲ್ಲಿ ಪತ್ತೆಹಚ್ಚುತ್ತದೆ ಮತ್ತು Next.js ಹಾಗೂ Recharts ಡ್ಯಾಶ್‌ಬೋರ್ಡ್ ಹೊಂದಿದೆ.",
    },
    voiceText: {
      en: "The Microsleep Detection System tracks Eye Aspect Ratio in real time using OpenCV and MediaPipe, with a Next.js and Recharts dashboard for alerts and analytics.",
      kn: "Microsleep Detection System OpenCV ಮತ್ತು MediaPipe ಬಳಸಿ ರಿಯಲ್-ಟೈಮ್‌ನಲ್ಲಿ ಡ್ರೈವರ್ ದಣಿವನ್ನು ಪತ್ತೆಹಚ್ಚುತ್ತದೆ.",
    },
    followUps: {
      en: ["Explain ClassifAI", "What is DeepFish AI LLP?", "Sustune & Vitality internships"],
      kn: ["ClassifAI ಬಗ್ಗೆ ಹೇಳಿ", "DeepFish AI LLP ಬಗ್ಗೆ ಹೇಳಿ", "ಇತರ ಇಂಟರ್ನ್‌ಶಿಪ್‌ಗಳು"],
    },
  },
  {
    id: "deepfish",
    patterns: [
      "what is deepfish ai llp",
      "deepfish ai llp",
      "deepfish",
      "deepfish ai llp ಬಗ್ಗೆ ಹೇಳಿ",
      "deepfish ai llp yenu",
    ],
    answer: {
      en: "DeepFish AI LLP is a DPIIT-recognized Startup India LLP (Cert. No. DIPP249091, MSME-registered, incorporated Dec 24, 2025 in Shivamogga, Karnataka) where Nithin served as Former Co-founder, built around a YOLOv8/PyTorch fish species recognition prototype achieving 93% accuracy on 5,000+ annotated images.",
      kn: "DeepFish AI LLP ಶಿವಮೊಗ್ಗದಲ್ಲಿ ನೋಂದಾಯಿತ Startup India (DIPP249091) ಮತ್ತು MSME ಸ್ಟಾರ್ಟ್‌ಅಪ್ ಆಗಿದೆ. ನಿತಿನ್ ಮಾಜಿ ಸಹ-ಸಂಸ್ಥಾಪಕರಾಗಿದ್ದು, YOLOv8/PyTorch ಮೂಲಕ 5,000+ ಚಿತ್ರಗಳಲ್ಲಿ 93% ನಿಖರತೆ ಸಾಧಿಸಲಾಗಿದೆ.",
    },
    voiceText: {
      en: "DeepFish AI LLP is a Startup India recognized startup in Shivamogga where Nithin was a former co-founder, building a YOLOv8 fish species recognition prototype with 93 percent accuracy.",
      kn: "DeepFish AI LLP ಶಿವಮೊಗ್ಗದ Startup India ಮಾನ್ಯತೆ ಪಡೆದ ಸ್ಟಾರ್ಟ್‌ಅಪ್ ಆಗಿದ್ದು, YOLOv8 ಮೂಲಕ 93% ನಿಖರತೆಯ ಫಿಶ್ ಸ್ಪೀಷೀಸ್ ರೆಕಗ್ನಿಷನ್ ಪ್ರೋಟೋಟೈಪ್ ನಿರ್ಮಿಸಲಾಗಿದೆ.",
    },
    followUps: {
      en: ["Tell me about your HAL internship", "Walk me through AeroGrid AI", "Education & 8.1 CGPA"],
      kn: ["HAL ಇಂಟರ್ನ್‌ಶಿಪ್ ಬಗ್ಗೆ ಹೇಳಿ", "AeroGrid AI ಬಗ್ಗೆ ಹೇಳಿ", "ಶಿಕ್ಷಣ ಮತ್ತು ಕೌಶಲ್ಯಗಳು"],
    },
  },
  {
    id: "other_internships",
    patterns: [
      "sustune vitality internships",
      "other internships",
      "sustune tech",
      "vitality digital tech",
      "infosys springboard",
      "ಇತರ ಇಂಟರ್ನ್‌ಶಿಪ್‌ಗಳು",
    ],
    answer: {
      en: "Alongside HAL, Nithin has 3 more internships: App Development Intern at Vitality Digital Tech (Aug 2026–Present: MySQL, XAMPP, Android Studio), Data Analyst Intern at Sustune Tech (Feb–Aug 2026: Python, Pandas, Microsoft Fabric ETL & RLS), and AI Intern at Infosys Springboard Virtual Internship 6.0 (Oct–Dec 2025: Scikit-learn).",
      kn: "HAL ಜೊತೆಗೆ ನಿತಿನ್ Vitality Digital Tech (MySQL, Android Studio), Sustune Tech (Microsoft Fabric ETL & RLS) ಮತ್ತು Infosys Springboard (Scikit-learn) ನಲ್ಲಿ ಇಂಟರ್ನ್‌ಶಿಪ್ ಮಾಡಿದ್ದಾರೆ.",
    },
    voiceText: {
      en: "Besides HAL, Nithin interned at Vitality Digital Tech on MySQL and Android Studio, Sustune Tech on Microsoft Fabric ETL pipelines, and Infosys Springboard on predictive ML.",
      kn: "HAL ಜೊತೆಗೆ ನಿತಿನ್ Vitality Digital Tech, Sustune Tech ಮತ್ತು Infosys Springboard ನಲ್ಲಿ ಇಂಟರ್ನ್‌ಶಿಪ್ ಮಾಡಿದ್ದಾರೆ.",
    },
    followUps: {
      en: ["Tell me about your HAL internship", "Education & 8.1 CGPA", "Walk me through AeroGrid AI"],
      kn: ["HAL ಇಂಟರ್ನ್‌ಶಿಪ್ ಬಗ್ಗೆ ಹೇಳಿ", "ಶಿಕ್ಷಣ ಮತ್ತು ಕೌಶಲ್ಯಗಳು", "AeroGrid AI ಬಗ್ಗೆ ಹೇಳಿ"],
    },
  },
  {
    id: "education_skills",
    patterns: [
      "education 8.1 cgpa",
      "education and skills",
      "education",
      "cgpa",
      "contact",
      "ಶಿಕ್ಷಣ ಮತ್ತು ಕೌಶಲ್ಯಗಳು",
    ],
    answer: {
      en: "Nithin is pursuing a B.E. in AI & ML at JNNCE, Shivamogga (2023–2027 expected, 8.1 CGPA). Core skills: Python, PyTorch, TensorFlow, FastAPI, LangGraph, RAG, MCP, Ollama, Docker, Kubernetes, and React. Reach him at nithingj27042005@gmail.com or linkedin.com/in/nithingj2005.",
      kn: "ನಿತಿನ್ JNNCE, ಶಿವಮೊಗ್ಗದಲ್ಲಿ AI & ML B.E. (2023–2027, 8.1 CGPA) ಓದುತ್ತಿದ್ದಾರೆ. ಕೌಶಲ್ಯಗಳು: Python, PyTorch, FastAPI, LangGraph, RAG, Ollama, Docker ಮತ್ತು React. ಸಂಪರ್ಕ: nithingj27042005@gmail.com.",
    },
    voiceText: {
      en: "Nithin is a final-year AI and ML student at JNNCE Shivamogga with an 8.1 CGPA, specializing in Python, PyTorch, FastAPI, LangGraph, and RAG. You can reach him via LinkedIn or his portfolio email.",
      kn: "ನಿತಿನ್ ಶಿವಮೊಗ್ಗದ JNNCE ಯಲ್ಲಿ 8.1 CGPA ಯೊಂದಿಗೆ AI ಮತ್ತು ML B.E. ಓದುತ್ತಿದ್ದಾರೆ. ಹೆಚ್ಚಿನ ಮಾಹಿತಿಗಾಗಿ LinkedIn ಅಥವಾ ಇಮೇಲ್ ಮೂಲಕ ಸಂಪರ್ಕಿಸಿ.",
    },
    followUps: {
      en: ["Tell me about your HAL internship", "Walk me through AeroGrid AI", "What is DeepFish AI LLP?"],
      kn: ["HAL ಇಂಟರ್ನ್‌ಶಿಪ್ ಬಗ್ಗೆ ಹೇಳಿ", "AeroGrid AI ಬಗ್ಗೆ ಹೇಳಿ", "DeepFish AI LLP ಬಗ್ಗೆ ಹೇಳಿ"],
    },
  },
];

export interface FaqMatch {
  id: string;
  text: string;
  voiceText: string;
  followUps: string[];
  audioPath: string;
}

function normalizeFaqQuery(text: string): string {
  return text
    .toLowerCase()
    .replace(/[?.!,&]+/g, " ")
    .replace(/\s+/g, " ")
    .trim();
}

export function matchFaqCache(text: string, lang: LanguageShort): FaqMatch | null {
  const norm = normalizeFaqQuery(text);
  if (!norm) return null;
  for (const entry of FAQ_ENTRIES) {
    if (entry.patterns.includes(norm)) {
      return {
        id: entry.id,
        text: entry.answer[lang],
        voiceText: entry.voiceText[lang],
        followUps: entry.followUps[lang],
        audioPath: `/audio/faq/${entry.id}_${lang}.mp3`,
      };
    }
  }
  return null;
}
