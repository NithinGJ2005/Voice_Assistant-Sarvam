/**
 * Web Audio API gapless playback queue supporting instant flush on barge-in
 * and conditional 450 ms latency-masking filler playback.
 */

export const CONDITIONAL_FILLER_DELAY_MS = 450;

export class GaplessAudioQueue {
  private ctx: AudioContext | null = null;
  private nextPlayTime = 0;
  private activeSources: Set<AudioBufferSourceNode> = new Set();
  private fillerTimer: ReturnType<typeof setTimeout> | null = null;
  private onPlaybackStateChange?: (playing: boolean) => void;

  constructor(onPlaybackStateChange?: (playing: boolean) => void) {
    this.onPlaybackStateChange = onPlaybackStateChange;
  }

  private ensureContext(): AudioContext {
    if (!this.ctx) {
      this.ctx = new AudioContext();
    }
    if (this.ctx.state === "suspended") {
      void this.ctx.resume();
    }
    return this.ctx;
  }

  async enqueueMp3Chunk(mp3Bytes: ArrayBuffer): Promise<void> {
    this.cancelConditionalFiller();
    const ctx = this.ensureContext();
    const audioBuffer = await ctx.decodeAudioData(mp3Bytes.slice(0));
    const source = ctx.createBufferSource();
    source.buffer = audioBuffer;
    source.connect(ctx.destination);

    const now = ctx.currentTime;
    const startAt = Math.max(now, this.nextPlayTime);
    this.nextPlayTime = startAt + audioBuffer.duration;

    this.activeSources.add(source);
    this.onPlaybackStateChange?.(true);

    source.onended = () => {
      this.activeSources.delete(source);
      if (this.activeSources.size === 0) {
        this.onPlaybackStateChange?.(false);
      }
    };
    source.start(startAt);
  }

  scheduleConditionalFiller(playFiller: () => void): void {
    this.cancelConditionalFiller();
    this.fillerTimer = setTimeout(() => {
      if (this.activeSources.size === 0) {
        playFiller();
      }
    }, CONDITIONAL_FILLER_DELAY_MS);
  }

  cancelConditionalFiller(): void {
    if (this.fillerTimer) {
      clearTimeout(this.fillerTimer);
      this.fillerTimer = null;
    }
  }

  flush(): void {
    this.cancelConditionalFiller();
    for (const source of this.activeSources) {
      try {
        source.stop();
      } catch {
        // Ignore already-stopped nodes
      }
    }
    this.activeSources.clear();
    if (this.ctx) {
      this.nextPlayTime = this.ctx.currentTime;
    } else {
      this.nextPlayTime = 0;
    }
    this.onPlaybackStateChange?.(false);
  }

  get isPlaying(): boolean {
    return this.activeSources.size > 0;
  }
}
