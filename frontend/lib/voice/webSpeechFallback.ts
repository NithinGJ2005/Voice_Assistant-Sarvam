/**
 * Zero-cost Browser Web Speech API fallback (Chrome/Edge) triggered automatically
 * when Sarvam credits hit HTTP 402 or the daily spend kill-switch trips.
 */

export type LanguageCode = "en-IN" | "kn-IN";

interface SpeechRecognitionAlternativeLike {
  transcript: string;
}

interface SpeechRecognitionResultLike {
  isFinal: boolean;
  0: SpeechRecognitionAlternativeLike;
}

interface SpeechRecognitionEventLike {
  results: ArrayLike<SpeechRecognitionResultLike>;
}

interface SpeechRecognitionLike {
  lang: string;
  interimResults: boolean;
  continuous: boolean;
  onresult: ((event: SpeechRecognitionEventLike) => void) | null;
  onerror: ((event: { error: string }) => void) | null;
  onend: (() => void) | null;
  start(): void;
  stop(): void;
}

export function isWebSpeechSupported(): boolean {
  if (typeof window === "undefined") return false;
  const w = window as unknown as Record<string, unknown>;
  return Boolean(w.SpeechRecognition || w.webkitSpeechRecognition) && "speechSynthesis" in window;
}

export function startBrowserRecognition(
  language: LanguageCode,
  onPartial: (text: string) => void,
  onFinal: (text: string) => void,
  onError?: (err: string) => void
): (() => void) | null {
  if (typeof window === "undefined") return null;
  const w = window as unknown as Record<string, new () => SpeechRecognitionLike>;
  const Ctor = w.SpeechRecognition || w.webkitSpeechRecognition;
  if (!Ctor) return null;

  const rec = new Ctor();
  rec.lang = language;
  rec.interimResults = true;
  rec.continuous = false;

  rec.onresult = (event) => {
    const last = event.results[event.results.length - 1];
    if (!last) return;
    const text = last[0]?.transcript?.trim() ?? "";
    if (!text) return;
    if (last.isFinal) {
      onFinal(text);
    } else {
      onPartial(text);
    }
  };

  rec.onerror = (event) => {
    onError?.(event.error);
  };

  rec.start();
  return () => {
    try {
      rec.stop();
    } catch {
      // Ignore stop errors if already ended
    }
  };
}

export function speakWithBrowserTts(text: string, language: LanguageCode): void {
  if (typeof window === "undefined" || !("speechSynthesis" in window)) return;
  window.speechSynthesis.cancel();
  const utterance = new SpeechSynthesisUtterance(text);
  utterance.lang = language;
  utterance.rate = 1.0;
  window.speechSynthesis.speak(utterance);
}

export function stopBrowserTts(): void {
  if (typeof window === "undefined" || !("speechSynthesis" in window)) return;
  window.speechSynthesis.cancel();
}
