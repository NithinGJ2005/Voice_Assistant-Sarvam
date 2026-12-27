/**
 * Browser-side 16 kHz Int16 mono PCM capture with RMS VAD,
 * 750 ms pre-roll ring buffer, 1,200 ms end-of-turn silence window,
 * and adaptive echo-floor barge-in (WiseBot AI constants).
 */

export const TARGET_SAMPLE_RATE = 16000;
export const CHUNK_SAMPLES = 1600; // 100 ms @ 16 kHz = 3,200 bytes Int16
export const RMS_SPEECH_THRESHOLD = 0.015;
export const PRE_ROLL_MS = 750;
export const END_OF_TURN_SILENCE_MS = 1200;
export const BARGE_IN_HOLD_MS = 220;
export const THINKING_CANCEL_CUTOFF_MS = 280;

export class PreRollRingBuffer {
  private readonly maxFrames: number;
  private frames: Int16Array[] = [];

  constructor(maxMs: number = PRE_ROLL_MS, frameMs: number = 100) {
    this.maxFrames = Math.max(1, Math.ceil(maxMs / frameMs));
  }

  push(frame: Int16Array): void {
    this.frames.push(frame);
    if (this.frames.length > this.maxFrames) {
      this.frames.shift();
    }
  }

  drain(): Int16Array[] {
    const out = this.frames;
    this.frames = [];
    return out;
  }

  clear(): void {
    this.frames = [];
  }
}

export function clamp(val: number, min: number, max: number): number {
  return Math.max(min, Math.min(max, val));
}

export function computeAdaptiveBargeInThreshold(echoFloorRms: number): number {
  return clamp(echoFloorRms * 2.8, 0.022, 0.06);
}

/**
 * Downsample Float32 mono audio from inputSampleRate (e.g. 48000 Hz) to 16 kHz Int16 PCM.
 */
export function downsampleToInt16(
  input: Float32Array,
  inputSampleRate: number
): Int16Array {
  if (inputSampleRate === TARGET_SAMPLE_RATE) {
    const out = new Int16Array(input.length);
    for (let i = 0; i < input.length; i++) {
      const s = clamp(input[i], -1, 1);
      out[i] = s < 0 ? s * 0x8000 : s * 0x7fff;
    }
    return out;
  }

  const ratio = inputSampleRate / TARGET_SAMPLE_RATE;
  const outputLength = Math.floor(input.length / ratio);
  const out = new Int16Array(outputLength);
  for (let i = 0; i < outputLength; i++) {
    const start = Math.floor(i * ratio);
    const end = Math.min(Math.floor((i + 1) * ratio), input.length);
    let sum = 0;
    for (let j = start; j < end; j++) {
      sum += input[j];
    }
    const avg = end > start ? sum / (end - start) : 0;
    const s = clamp(avg, -1, 1);
    out[i] = s < 0 ? s * 0x8000 : s * 0x7fff;
  }
  return out;
}

export function computeRms(samples: Float32Array): number {
  if (samples.length === 0) return 0;
  let sumSq = 0;
  for (let i = 0; i < samples.length; i++) {
    sumSq += samples[i] * samples[i];
  }
  return Math.sqrt(sumSq / samples.length);
}

/**
 * Inline AudioWorklet processor source string (loaded via Blob URL in Next.js).
 */
export const PCM_WORKLET_PROCESSOR_CODE = `
class PcmCaptureProcessor extends AudioWorkletProcessor {
  constructor() {
    super();
    this._buffer = [];
    this._sampleRate = sampleRate || 48000;
  }
  process(inputs) {
    const input = inputs[0];
    if (input && input[0] && input[0].length > 0) {
      this.port.postMessage({
        samples: new Float32Array(input[0]),
        sampleRate: this._sampleRate,
      });
    }
    return true;
  }
}
registerProcessor("pcm-capture-processor", PcmCaptureProcessor);
`;
