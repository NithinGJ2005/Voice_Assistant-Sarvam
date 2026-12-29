"use client";

import React, { useCallback, useEffect, useRef, useState } from "react";

type LanguageCode = "en-IN" | "kn-IN";
type VoiceEngine = "browser_free" | "studio_ai";

interface ChatMessage {
  role: "user" | "assistant";
  content: string;
}

const DEFAULT_CHIPS_EN = [
  "Tell me about your HAL internship",
  "Walk me through AeroGrid AI",
  "What is Mini Review Sentinel?",
  "What is DeepFish AI LLP?",
];

const DEFAULT_CHIPS_KN = [
  "HAL ಇಂಟರ್ನ್‌ಶಿಪ್ ಬಗ್ಗೆ ಹೇಳಿ",
  "AeroGrid AI ಬಗ್ಗೆ ಹೇಳಿ",
  "Mini Review Sentinel ಏನು?",
  "DeepFish AI LLP ಬಗ್ಗೆ ಹೇಳಿ",
];

interface SpeechRecognitionLike {
  lang: string;
  interimResults: boolean;
  continuous: boolean;
  onresult: ((e: { results: ArrayLike<{ isFinal: boolean; 0: { transcript: string } }> }) => void) | null;
  onerror: (() => void) | null;
  start(): void;
  stop(): void;
}

function hasBrowserSpeechRecognition(): boolean {
  if (typeof window === "undefined") return false;
  const w = window as unknown as Record<string, unknown>;
  return Boolean(w.SpeechRecognition || w.webkitSpeechRecognition);
}

function speakBrowser(text: string, lang: LanguageCode): void {
  if (typeof window === "undefined" || !("speechSynthesis" in window)) return;
  window.speechSynthesis.cancel();
  const u = new SpeechSynthesisUtterance(text);
  u.lang = lang;
  window.speechSynthesis.speak(u);
}

export function PortfolioAssistant() {
  const [isOpen, setIsOpen] = useState(false);
  const [mode, setMode] = useState<"text" | "voice">("text");
  const [language, setLanguage] = useState<LanguageCode>("en-IN");
  const [engine, setEngine] = useState<VoiceEngine>("browser_free");
  const [voiceAllowed, setVoiceAllowed] = useState(true);
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [followUps, setFollowUps] = useState<string[]>(DEFAULT_CHIPS_EN);
  const [input, setInput] = useState("");
  const [partial, setPartial] = useState("");
  const [isListening, setIsListening] = useState(false);
  const [isSpeaking, setIsSpeaking] = useState(false);

  const audioRef = useRef<HTMLAudioElement | null>(null);
  const mediaRecorderRef = useRef<MediaRecorder | null>(null);
  const stopTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const recRef = useRef<SpeechRecognitionLike | null>(null);

  useEffect(() => {
    fetch("/api/assistant/health", { cache: "no-store" })
      .then((r) => r.json())
      .then((d) => {
        if (d.voiceAllowed === false) {
          setVoiceAllowed(false);
          setEngine("browser_free");
        }
      })
      .catch(() => undefined);
  }, []);

  const stopPlaybackAndMic = useCallback(() => {
    if (stopTimerRef.current) {
      clearTimeout(stopTimerRef.current);
      stopTimerRef.current = null;
    }
    if (recRef.current) {
      try { recRef.current.stop(); } catch { /* noop */ }
      recRef.current = null;
    }
    if (mediaRecorderRef.current && mediaRecorderRef.current.state !== "inactive") {
      mediaRecorderRef.current.stop();
    }
    if (audioRef.current) {
      audioRef.current.pause();
      audioRef.current.currentTime = 0;
    }
    if (typeof window !== "undefined" && "speechSynthesis" in window) {
      window.speechSynthesis.cancel();
    }
    setIsListening(false);
    setIsSpeaking(false);
    setPartial("");
  }, []);

  useEffect(() => stopPlaybackAndMic, [stopPlaybackAndMic]);

  useEffect(() => {
    if (!isOpen) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.code === "Space" && isSpeaking && document.activeElement?.tagName !== "INPUT") {
        e.preventDefault();
        stopPlaybackAndMic();
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [isOpen, isSpeaking, stopPlaybackAndMic]);

  const playReplyAudio = async (
    text: string,
    audioPath?: string,
    lang: LanguageCode = language
  ) => {
    // 1. Try pre-generated static CDN MP3 first (Rs 0.00 cost)
    if (audioPath) {
      try {
        const check = await fetch(audioPath, { method: "HEAD" });
        if (check.ok) {
          const el = new Audio(audioPath);
          audioRef.current = el;
          setIsSpeaking(true);
          el.onended = () => setIsSpeaking(false);
          await el.play();
          return;
        }
      } catch {
        // Fall through gracefully
      }
    }

    // 2. If Eco Free or live voice disallowed, use Browser Web Speech API
    if (engine === "browser_free" || !voiceAllowed) {
      speakBrowser(text, lang);
      return;
    }

    // 3. Call server TTS route (falls back gracefully to browser_tts on 402/429/cap)
    try {
      const resp = await fetch("/api/assistant/tts", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ text, language: lang }),
      });
      const ct = resp.headers.get("content-type") ?? "";
      if (resp.ok && ct.includes("audio/mpeg")) {
        const blobUrl = URL.createObjectURL(await resp.blob());
        const el = new Audio(blobUrl);
        audioRef.current = el;
        setIsSpeaking(true);
        el.onended = () => {
          URL.revokeObjectURL(blobUrl);
          setIsSpeaking(false);
        };
        await el.play();
        return;
      }
      const data = await resp.json();
      if (data?.mode === "browser_tts") {
        speakBrowser(data.text || text, lang);
      }
    } catch {
      speakBrowser(text, lang);
    }
  };

  const sendMessage = async (raw: string, forceMode?: "voice" | "text") => {
    const trimmed = raw.trim();
    if (!trimmed) return;
    const activeMode = forceMode ?? mode;
    const nextHistory = [...messages, { role: "user" as const, content: trimmed }];
    setMessages(nextHistory);
    setInput("");

    try {
      const resp = await fetch("/api/assistant/chat", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          message: trimmed,
          language,
          mode: activeMode,
          history: messages.slice(-12),
        }),
      });
      const data = await resp.json();
      const reply = String(data.reply ?? data.error ?? "Unable to respond right now.");
      setMessages((prev) => [...prev, { role: "assistant", content: reply }]);
      if (Array.isArray(data.followUps)) {
        setFollowUps(data.followUps);
      }
      if (activeMode === "voice") {
        await playReplyAudio(data.voiceText ?? reply, data.audioPath, language);
      }
    } catch {
      setMessages((prev) => [
        ...prev,
        { role: "assistant", content: "Connection interrupted—please try again." },
      ]);
    }
  };

  const startVoiceInput = async () => {
    stopPlaybackAndMic();

    if (engine === "browser_free" || !voiceAllowed) {
      if (!hasBrowserSpeechRecognition()) {
        setMode("text");
        return;
      }
      const w = window as unknown as Record<string, new () => SpeechRecognitionLike>;
      const Ctor = w.SpeechRecognition || w.webkitSpeechRecognition;
      const rec = new Ctor();
      rec.lang = language;
      rec.interimResults = true;
      rec.continuous = false;
      rec.onresult = (e) => {
        const last = e.results[e.results.length - 1];
        const t = last?.[0]?.transcript?.trim() ?? "";
        if (!t) return;
        if (last.isFinal) {
          stopPlaybackAndMic();
          void sendMessage(t, "voice");
        } else {
          setPartial(t);
        }
      };
      rec.onerror = () => stopPlaybackAndMic();
      recRef.current = rec;
      rec.start();
      setIsListening(true);
      return;
    }

    // Studio AI Speech: MediaRecorder push-to-talk (25 s hard auto-stop)
    if (typeof MediaRecorder === "undefined" || !navigator.mediaDevices?.getUserMedia) {
      setEngine("browser_free");
      return;
    }
    const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
    const mimeType = MediaRecorder.isTypeSupported("audio/webm;codecs=opus")
      ? "audio/webm;codecs=opus"
      : "audio/mp4";
    const mr = new MediaRecorder(stream, { mimeType });
    const chunks: BlobPart[] = [];
    mr.ondataavailable = (ev) => {
      if (ev.data.size > 0) chunks.push(ev.data);
    };
    mr.onstop = async () => {
      stream.getTracks().forEach((t) => t.stop());
      setIsListening(false);
      if (chunks.length === 0) return;
      const fd = new FormData();
      fd.append("audio", new Blob(chunks, { type: mimeType }), "turn.webm");
      fd.append("language", language);
      const resp = await fetch("/api/assistant/stt", { method: "POST", body: fd });
      const data = await resp.json();
      if (data.fallback === "browser_free") {
        setEngine("browser_free");
        return;
      }
      if (data.transcript) {
        await sendMessage(data.transcript, "voice");
      }
    };
    mediaRecorderRef.current = mr;
    mr.start();
    setIsListening(true);
    stopTimerRef.current = setTimeout(() => {
      if (mr.state !== "inactive") mr.stop();
    }, 25000);
  };

  return (
    <div className="fixed bottom-4 right-4 z-50 font-sans">
      {!isOpen ? (
        <button
          onClick={() => setIsOpen(true)}
          className="rounded-full bg-slate-900 px-4 py-3 text-sm font-medium text-white shadow-lg hover:bg-slate-800"
        >
          Ask Nithin&apos;s AI (EN / ಕನ್ನಡ)
        </button>
      ) : (
        <div className="flex h-[560px] w-[370px] max-w-[calc(100vw-24px)] flex-col rounded-2xl border border-slate-200 bg-white shadow-2xl">
          <div className="flex items-center justify-between border-b px-4 py-3">
            <div>
              <h2 className="text-sm font-semibold text-slate-900">Nithin GJ Portfolio AI</h2>
              <button
                onClick={() => setEngine((e) => (e === "browser_free" ? "studio_ai" : "browser_free"))}
                disabled={!voiceAllowed}
                className="text-[11px] font-medium text-emerald-700"
              >
                {engine === "browser_free" || !voiceAllowed
                  ? "Eco Free — Browser"
                  : "Studio — AI Speech"}
              </button>
            </div>
            <div className="flex items-center gap-1.5">
              <button
                onClick={() => {
                  const next = language === "en-IN" ? "kn-IN" : "en-IN";
                  setLanguage(next);
                  setFollowUps(next === "kn-IN" ? DEFAULT_CHIPS_KN : DEFAULT_CHIPS_EN);
                }}
                className="rounded border px-2 py-1 text-xs font-medium"
              >
                {language === "en-IN" ? "EN" : "ಕನ್ನಡ"}
              </button>
              <button
                onClick={() => setMode((m) => (m === "voice" ? "text" : "voice"))}
                className="rounded border px-2 py-1 text-xs font-medium"
              >
                {mode === "voice" ? "Voice" : "Text"}
              </button>
              <button onClick={() => setIsOpen(false)} className="text-xs text-slate-500">
                Close
              </button>
            </div>
          </div>

          <p className="border-b bg-slate-50 px-3 py-2 text-[11px] text-slate-600">
            Voice is processed in real time to answer questions about Nithin GJ&apos;s portfolio. No audio
            is saved by this site. Please avoid sharing confidential or personal details.
          </p>

          <div className="flex-1 space-y-2 overflow-y-auto p-3 text-sm">
            {messages.map((m, i) => (
              <div
                key={i}
                className={`rounded-lg px-3 py-2 ${
                  m.role === "user"
                    ? "ml-8 bg-slate-900 text-white"
                    : "mr-8 bg-slate-100 text-slate-900"
                }`}
              >
                {m.content}
              </div>
            ))}
            {partial && (
              <div className="ml-8 rounded-lg bg-slate-200 px-3 py-1.5 text-xs italic text-slate-700">
                {partial}
              </div>
            )}
          </div>

          <div className="border-t bg-slate-50 px-3 py-2">
            <div className="mb-1.5 flex flex-wrap gap-1.5">
              {followUps.slice(0, 3).map((chip) => (
                <button
                  key={chip}
                  onClick={() => void sendMessage(chip)}
                  className="rounded-full border border-slate-300 bg-white px-2.5 py-0.5 text-[11px] text-slate-700 hover:bg-slate-100"
                >
                  {chip}
                </button>
              ))}
            </div>
            <div className="flex gap-3 text-[11px] font-medium text-slate-600">
              <a href="https://nithingj.vercel.app/" target="_blank" rel="noreferrer" className="underline">
                Portfolio / Resume
              </a>
              <a href="https://github.com/NithinGJ2005" target="_blank" rel="noreferrer" className="underline">
                GitHub
              </a>
              <a href="https://linkedin.com/in/nithingj2005" target="_blank" rel="noreferrer" className="underline">
                LinkedIn
              </a>
            </div>
          </div>

          <div className="border-t p-3">
            {mode === "voice" ? (
              <div className="flex items-center gap-2">
                <button
                  onClick={() => (isListening ? stopPlaybackAndMic() : void startVoiceInput())}
                  className={`flex-1 rounded-lg py-2 text-sm font-medium text-white ${
                    isListening ? "bg-rose-600" : "bg-slate-900"
                  }`}
                >
                  {isListening ? "Stop & Send" : "Tap to Speak"}
                </button>
                {isSpeaking && (
                  <button
                    onClick={stopPlaybackAndMic}
                    className="rounded-lg border border-rose-300 px-3 py-2 text-xs font-medium text-rose-700"
                  >
                    Stop
                  </button>
                )}
              </div>
            ) : (
              <form
                onSubmit={(e) => {
                  e.preventDefault();
                  void sendMessage(input, "text");
                }}
                className="flex gap-2"
              >
                <input
                  value={input}
                  onChange={(e) => setInput(e.target.value)}
                  maxLength={500}
                  placeholder={
                    language === "kn-IN"
                      ? "Nithin bagge keli (EN / ಕನ್ನಡ)..."
                      : "Ask about HAL, AeroGrid AI, Review Sentinel, or DeepFish..."
                  }
                  className="flex-1 rounded-lg border px-3 py-2 text-sm"
                />
                <button type="submit" className="rounded-lg bg-slate-900 px-3 py-2 text-sm font-medium text-white">
                  Send
                </button>
              </form>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
