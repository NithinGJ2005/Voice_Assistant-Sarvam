"use client";

import React, { useCallback, useEffect, useRef, useState } from "react";
import { GaplessAudioQueue } from "../lib/audio/audioQueue";
import {
  CHUNK_SAMPLES,
  downsampleToInt16,
  PCM_WORKLET_PROCESSOR_CODE,
} from "../lib/audio/pcmWorklet";
import {
  isWebSpeechSupported,
  LanguageCode,
  speakWithBrowserTts,
  startBrowserRecognition,
  stopBrowserTts,
} from "../lib/voice/webSpeechFallback";

interface ChatMessage {
  role: "user" | "assistant";
  content: string;
}

const API_BASE = process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000";

export interface AssistantDrawerProps {
  /** Use Next.js proxy route (/api/assistant-session) in production to forward GeoIP + X-Proxy-Secret. */
  sessionEndpoint?: string;
}

export function AssistantDrawer({
  sessionEndpoint = process.env.NEXT_PUBLIC_SESSION_ENDPOINT ?? `${API_BASE}/api/session`,
}: AssistantDrawerProps = {}) {
  const [isOpen, setIsOpen] = useState(false);
  const [mode, setMode] = useState<"voice" | "text">("text");
  const [language, setLanguage] = useState<LanguageCode>("en-IN");
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [input, setInput] = useState("");
  const [partialTranscript, setPartialTranscript] = useState("");
  const [healthState, setHealthState] = useState<"warming" | "ready" | "offline" | "eco">("warming");
  const [isListening, setIsListening] = useState(false);
  const [isSpeaking, setIsSpeaking] = useState(false);
  const [ecoVoiceMode, setEcoVoiceMode] = useState(false);
  const [followUps, setFollowUps] = useState<string[]>([
    "Tell me about your HAL internship",
    "Walk me through AeroGrid AI",
    "What is DeepFish AI LLP?",
  ]);
  const [sessionToken, setSessionToken] = useState<string | null>(null);
  const reconnectAttemptRef = useRef(0);

  const wsRef = useRef<WebSocket | null>(null);
  const audioQueueRef = useRef<GaplessAudioQueue | null>(null);
  const micStreamRef = useRef<MediaStream | null>(null);
  const stopBrowserRecRef = useRef<(() => void) | null>(null);

  // Silent GET /health warm-up ping on page mount to absorb Render Free cold starts
  const checkHealth = useCallback(() => {
    setHealthState("warming");
    fetch(`${API_BASE}/health`, { cache: "no-store" })
      .then((r) => {
        if (!r.ok) throw new Error(`HTTP ${r.status}`);
        return r.json();
      })
      .then((data) => {
        if (data.voice_allowed === false) {
          setEcoVoiceMode(true);
          setHealthState("eco");
        } else {
          setHealthState("ready");
        }
      })
      .catch(() => {
        setHealthState("offline");
      });
  }, []);

  useEffect(() => {
    checkHealth();
  }, [checkHealth]);

  const ensureSession = useCallback(async (requestedMode: "voice" | "text") => {
    if (sessionToken) return sessionToken;
    const resp = await fetch(sessionEndpoint, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ mode: requestedMode }),
    });
    if (!resp.ok) {
      throw new Error("Failed to initialize assistant session");
    }
    const data = await resp.json();
    setSessionToken(data.token);
    if (data.voice_allowed === false) {
      setEcoVoiceMode(true);
    }
    return data.token as string;
  }, [sessionToken, sessionEndpoint]);

  // Clean up WebSocket and microphone tracks on unmount (React Strict Mode safe)
  useEffect(() => {
    return () => {
      stopBrowserRecRef.current?.();
      micStreamRef.current?.getTracks().forEach((t) => t.stop());
      if (wsRef.current) {
        wsRef.current.close();
        wsRef.current = null;
      }
      audioQueueRef.current?.flush();
    };
  }, []);

  const handleInterrupt = useCallback(() => {
    audioQueueRef.current?.flush();
    stopBrowserTts();
    setIsSpeaking(false);
    if (wsRef.current?.readyState === WebSocket.OPEN) {
      wsRef.current.send(JSON.stringify({ type: "barge_in" }));
    }
  }, []);

  // Spacebar hotkey for quick Stop / Interrupt while drawer is open
  useEffect(() => {
    if (!isOpen) return;
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.code === "Space" && isSpeaking && document.activeElement?.tagName !== "INPUT") {
        e.preventDefault();
        handleInterrupt();
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [isOpen, isSpeaking, handleInterrupt]);

  const sendTextMessage = async (textToSend: string) => {
    const trimmed = textToSend.trim();
    if (!trimmed) return;
    setMessages((prev) => [...prev, { role: "user", content: trimmed }]);
    setInput("");

    const token = await ensureSession("text");
    const resp = await fetch(`${API_BASE}/api/chat`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Authorization: `Bearer ${token}`,
      },
      body: JSON.stringify({ message: trimmed, language }),
    });
    if (!resp.ok || !resp.body) return;

    const reader = resp.body.getReader();
    const decoder = new TextDecoder();
    let assistantReply = "";
    setMessages((prev) => [...prev, { role: "assistant", content: "" }]);

    while (true) {
      const { value, done } = await reader.read();
      if (done) break;
      const chunk = decoder.decode(value, { stream: true });
      for (const line of chunk.split("\n")) {
        if (!line.startsWith("data:")) continue;
        const payload = line.slice(5).trim();
        if (payload === "[DONE]") break;
        try {
          const parsed = JSON.parse(payload);
          if (parsed.delta) {
            assistantReply += parsed.delta;
            setMessages((prev) => {
              const updated = [...prev];
              updated[updated.length - 1] = { role: "assistant", content: assistantReply };
              return updated;
            });
          }
          if (Array.isArray(parsed.follow_ups)) {
            setFollowUps(parsed.follow_ups);
          }
        } catch {
          // Ignore malformed SSE line
        }
      }
    }

    if (ecoVoiceMode && mode === "voice" && assistantReply) {
      speakWithBrowserTts(assistantReply, language);
    }
  };

  const stopListening = useCallback(() => {
    setIsListening(false);
    stopBrowserRecRef.current?.();
    stopBrowserRecRef.current = null;
    micStreamRef.current?.getTracks().forEach((t) => t.stop());
    micStreamRef.current = null;
    if (wsRef.current?.readyState === WebSocket.OPEN) {
      wsRef.current.send(JSON.stringify({ type: "end_of_turn" }));
    }
  }, []);

  const startListening = async () => {
    if (ecoVoiceMode) {
      if (!isWebSpeechSupported()) {
        setMode("text");
        return;
      }
      setIsListening(true);
      stopBrowserRecRef.current = startBrowserRecognition(
        language,
        (partial) => setPartialTranscript(partial),
        (finalText) => {
          setPartialTranscript("");
          setIsListening(false);
          void sendTextMessage(finalText);
        },
        () => setIsListening(false)
      );
      return;
    }

    const token = await ensureSession("voice");
    if (!audioQueueRef.current) {
      audioQueueRef.current = new GaplessAudioQueue(setIsSpeaking);
    }
    // Mobile Safari requires AudioContext creation/resume inside user click gesture
    audioQueueRef.current.unlock();
    void audioQueueRef.current.preloadFiller(language === "kn-IN" ? "kn" : "en", API_BASE);

    if (!wsRef.current || wsRef.current.readyState !== WebSocket.OPEN) {
      const wsUrl = API_BASE.replace(/^http/, "ws") + `/ws/voice?token=${encodeURIComponent(token)}`;
      const ws = new WebSocket(wsUrl);
      ws.binaryType = "arraybuffer";
      ws.onmessage = async (event) => {
        if (event.data instanceof ArrayBuffer) {
          await audioQueueRef.current?.enqueueMp3Chunk(event.data);
          return;
        }
        const msg = JSON.parse(event.data);
        if (
          (msg.type === "mode_change" || msg.type === "mode") &&
          msg.mode === "browser_voice_fallback"
        ) {
          setEcoVoiceMode(true);
          if (!isWebSpeechSupported()) setMode("text");
        } else if (msg.type === "transcript.partial") {
          setPartialTranscript(msg.text);
        } else if (msg.type === "transcript.final") {
          setPartialTranscript("");
          setMessages((prev) => [...prev, { role: "user", content: msg.text }]);
        } else if (msg.type === "assistant.final") {
          setMessages((prev) => [...prev, { role: "assistant", content: msg.text }]);
          if (Array.isArray(msg.follow_ups)) {
            setFollowUps(msg.follow_ups);
          }
        } else if (msg.type === "canned_voice_fallback" && typeof msg.text === "string") {
          // Zero-cost browser speech synthesis for canned deflections (no error banner)
          speakWithBrowserTts(msg.text, language);
        }
      };
      ws.onclose = () => {
        if (isOpen && mode === "voice" && reconnectAttemptRef.current < 3) {
          const delayMs = 1000 * Math.pow(2, reconnectAttemptRef.current); // 1s -> 2s -> 4s
          reconnectAttemptRef.current += 1;
          setTimeout(() => {
            if (wsRef.current?.readyState !== WebSocket.OPEN) {
              setSessionToken(null);
            }
          }, delayMs);
        }
      };
      wsRef.current = ws;
      await new Promise<void>((resolve) => {
        ws.onopen = () => {
          reconnectAttemptRef.current = 0;
          resolve();
        };
      });
    }

    wsRef.current.send(JSON.stringify({ type: "set_language", language }));

    const stream = await navigator.mediaDevices.getUserMedia({
      audio: {
        echoCancellation: true,
        noiseSuppression: true,
        autoGainControl: true,
        channelCount: 1,
      },
    });
    micStreamRef.current = stream;

    const ctx = new AudioContext();
    const blob = new Blob([PCM_WORKLET_PROCESSOR_CODE], { type: "application/javascript" });
    const workletUrl = URL.createObjectURL(blob);
    try {
      await ctx.audioWorklet.addModule(workletUrl);
    } finally {
      URL.revokeObjectURL(workletUrl);
    }
    const source = ctx.createMediaStreamSource(stream);
    const worklet = new AudioWorkletNode(ctx, "pcm-capture-processor");

    let pendingSamples = new Int16Array(0);
    worklet.port.onmessage = (e) => {
      const int16 = downsampleToInt16(e.data.samples, e.data.sampleRate);
      const merged = new Int16Array(pendingSamples.length + int16.length);
      merged.set(pendingSamples);
      merged.set(int16, pendingSamples.length);
      pendingSamples = merged;

      while (pendingSamples.length >= CHUNK_SAMPLES) {
        const frame = pendingSamples.slice(0, CHUNK_SAMPLES);
        pendingSamples = pendingSamples.slice(CHUNK_SAMPLES);
        if (wsRef.current?.readyState === WebSocket.OPEN) {
          wsRef.current.send(frame.buffer);
        }
      }
    };

    source.connect(worklet);
    setIsListening(true);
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
        <div className="flex h-[520px] w-[360px] flex-col rounded-2xl border border-slate-200 bg-white shadow-2xl">
          <div className="flex items-center justify-between border-b px-4 py-3">
            <div>
              <h2 className="text-sm font-semibold text-slate-900">Nithin GJ Portfolio AI</h2>
              {healthState === "warming" && (
                <p className="text-[11px] text-amber-600">Warming up AI engine…</p>
              )}
              {healthState === "ready" && (
                <p className="text-[11px] text-emerald-700">Ready</p>
              )}
              {healthState === "offline" && (
                <button
                  onClick={checkHealth}
                  className="text-[11px] font-medium text-rose-700 underline"
                >
                  Offline — Tap to retry
                </button>
              )}
              {(ecoVoiceMode || healthState === "eco") && (
                <span className="inline-block rounded bg-emerald-100 px-1.5 py-0.5 text-[10px] font-medium text-emerald-800">
                  Eco Voice Mode
                </span>
              )}
            </div>
            <div className="flex items-center gap-2">
              <button
                onClick={() => setLanguage((l) => (l === "en-IN" ? "kn-IN" : "en-IN"))}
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
            Voice is processed in real time by Sarvam AI and Google AI to answer questions about
            Nithin GJ&apos;s portfolio. No audio is saved by this site. Please avoid sharing
            confidential or personal details.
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
            {partialTranscript && (
              <div className="ml-8 rounded-lg bg-slate-200 px-3 py-1.5 text-xs italic text-slate-700">
                {partialTranscript}
              </div>
            )}
          </div>

          <div className="border-t bg-slate-50 px-3 py-2">
            <div className="mb-1.5 flex flex-wrap gap-1.5">
              {followUps.slice(0, 3).map((chip) => (
                <button
                  key={chip}
                  onClick={() => void sendTextMessage(chip)}
                  className="rounded-full border border-slate-300 bg-white px-2.5 py-0.5 text-[11px] text-slate-700 hover:bg-slate-100"
                >
                  {chip}
                </button>
              ))}
            </div>
            <div className="flex gap-3 text-[11px] font-medium text-slate-600">
              <a
                href="https://nithingj.vercel.app/"
                target="_blank"
                rel="noreferrer"
                className="underline hover:text-slate-900"
              >
                Portfolio / Resume
              </a>
              <a
                href="https://github.com/NithinGJ2005"
                target="_blank"
                rel="noreferrer"
                className="underline hover:text-slate-900"
              >
                GitHub
              </a>
              <a
                href="https://linkedin.com/in/nithingj2005"
                target="_blank"
                rel="noreferrer"
                className="underline hover:text-slate-900"
              >
                LinkedIn
              </a>
            </div>
          </div>

          <div className="border-t p-3">
            {mode === "voice" ? (
              <div className="flex items-center gap-2">
                <button
                  onClick={() => (isListening ? stopListening() : void startListening())}
                  className={`flex-1 rounded-lg py-2 text-sm font-medium text-white ${
                    isListening ? "bg-rose-600" : "bg-slate-900"
                  }`}
                >
                  {isListening ? "Stop & Send" : "Tap to Speak"}
                </button>
                {isSpeaking && (
                  <button
                    onClick={handleInterrupt}
                    className="rounded-lg border border-rose-300 px-3 py-2 text-xs font-medium text-rose-700"
                  >
                    Stop / Interrupt
                  </button>
                )}
              </div>
            ) : (
              <form
                onSubmit={(e) => {
                  e.preventDefault();
                  void sendTextMessage(input);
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
                <button
                  type="submit"
                  className="rounded-lg bg-slate-900 px-3 py-2 text-sm font-medium text-white"
                >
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
