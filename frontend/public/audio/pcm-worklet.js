class PcmCaptureProcessor extends AudioWorkletProcessor {
  constructor() {
    super();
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
