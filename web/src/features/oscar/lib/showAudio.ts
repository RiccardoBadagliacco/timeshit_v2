type AudioContextCtor = typeof AudioContext;

function audioContextClass(): AudioContextCtor | null {
  const legacy = (window as unknown as { webkitAudioContext?: AudioContextCtor }).webkitAudioContext;
  return window.AudioContext ?? legacy ?? null;
}

type FilterKind = "lowpass" | "highpass" | "bandpass";

// The ceremony's sounds, all synthesised (no files): curtain, stinger, chimes, drumroll, envelope, fanfare, applause.
// A show owns a master gain: end() fades it out, so whatever is still scheduled goes silent with it.
export class ShowAudio {
  private ctx: AudioContext | null = null;
  private noise: AudioBuffer | null = null;
  private master: GainNode | null = null;

  /** Call from a tap: browsers keep audio locked until the page has had a user gesture. */
  unlock(): void {
    if (!this.ctx) {
      const Context = audioContextClass();
      if (!Context) return;
      this.ctx = new Context();
      const buffer = this.ctx.createBuffer(1, this.ctx.sampleRate * 2, this.ctx.sampleRate);
      const data = buffer.getChannelData(0);
      for (let i = 0; i < data.length; i += 1) data[i] = Math.random() * 2 - 1;
      this.noise = buffer;
    }
    if (this.ctx.state === "suspended") void this.ctx.resume();
  }

  begin(): void {
    if (!this.ctx || this.master) return;
    this.master = this.ctx.createGain();
    this.master.connect(this.ctx.destination);
  }

  end(): void {
    if (!this.ctx || !this.master) return;
    this.master.gain.setTargetAtTime(0, this.ctx.currentTime, 0.15);
    this.master = null;
  }

  dispose(): void {
    this.end();
    const ctx = this.ctx;
    this.ctx = null;
    this.noise = null;
    if (ctx) void ctx.close().catch(() => undefined);
  }

  private hiss(at: number, dur: number, gain: number, type: FilterKind, freq: number, q = 1): void {
    const { ctx, master, noise } = this;
    if (!ctx || !master || !noise) return;
    const src = ctx.createBufferSource();
    src.buffer = noise;
    const filter = ctx.createBiquadFilter();
    filter.type = type;
    filter.frequency.value = freq;
    filter.Q.value = q;
    const amp = ctx.createGain();
    amp.gain.setValueAtTime(gain, at);
    amp.gain.exponentialRampToValueAtTime(0.001, at + dur);
    src.connect(filter).connect(amp).connect(master);
    src.start(at, Math.random());
    src.stop(at + dur + 0.05);
  }

  private tone(freq: number, at: number, dur: number, vol: number, type: OscillatorType = "sawtooth", cutoff = 2200): void {
    const { ctx, master } = this;
    if (!ctx || !master) return;
    const a = ctx.createOscillator();
    a.type = type;
    a.frequency.value = freq;
    const b = ctx.createOscillator();
    b.type = type;
    b.frequency.value = freq * 1.004;
    const lowpass = ctx.createBiquadFilter();
    lowpass.type = "lowpass";
    lowpass.frequency.setValueAtTime(cutoff * 0.4, at);
    lowpass.frequency.linearRampToValueAtTime(cutoff, at + 0.12);
    const amp = ctx.createGain();
    amp.gain.setValueAtTime(0.0001, at);
    amp.gain.exponentialRampToValueAtTime(vol, at + 0.05);
    amp.gain.setValueAtTime(vol, at + dur * 0.75);
    amp.gain.exponentialRampToValueAtTime(0.0001, at + dur);
    a.connect(lowpass);
    b.connect(lowpass);
    lowpass.connect(amp).connect(master);
    a.start(at);
    b.start(at);
    a.stop(at + dur + 0.05);
    b.stop(at + dur + 0.05);
  }

  curtainSwoosh(): void {
    const { ctx, master, noise } = this;
    if (!ctx || !master || !noise) return;
    const t = ctx.currentTime;
    const src = ctx.createBufferSource();
    src.buffer = noise;
    const filter = ctx.createBiquadFilter();
    filter.type = "lowpass";
    filter.frequency.setValueAtTime(400, t);
    filter.frequency.linearRampToValueAtTime(1400, t + 1.2);
    filter.frequency.linearRampToValueAtTime(300, t + 2.4);
    const amp = ctx.createGain();
    amp.gain.setValueAtTime(0.001, t);
    amp.gain.exponentialRampToValueAtTime(0.25, t + 0.8);
    amp.gain.exponentialRampToValueAtTime(0.001, t + 2.6);
    src.connect(filter).connect(amp).connect(master);
    src.start(t);
    src.stop(t + 2.7);
  }

  stinger(): void {
    if (!this.ctx) return;
    const t = this.ctx.currentTime + 0.6;
    for (const [f, d, l] of [[392, 0, 0.5], [523.25, 0.22, 0.5], [659.25, 0.44, 1.8]] as const) this.tone(f, t + d, l, 0.07);
    for (const f of [130.81, 196, 261.63]) this.tone(f, t + 0.44, 2, 0.05);
  }

  chime(): void {
    if (!this.ctx) return;
    const t = this.ctx.currentTime;
    [1318.5, 1975.5].forEach((f, i) => this.tone(f, t + i * 0.05, 1.4, 0.04, "sine", 6000));
  }

  /** A nominee's entrance: the shutters' whoosh, a low hit as the portrait lands, a bright arpeggio on the name. */
  entrance(): void {
    if (!this.ctx) return;
    const t = this.ctx.currentTime;
    this.hiss(t, 0.5, 0.22, "bandpass", 900, 0.6);
    this.hiss(t + 0.45, 0.45, 0.5, "lowpass", 140);
    this.tone(98, t + 0.45, 1.2, 0.09, "sine", 400);
    [783.99, 1046.5, 1318.5, 1567.98].forEach((f, i) => this.tone(f, t + 0.85 + i * 0.09, 1.1, 0.028, "sine", 6000));
  }

  drumroll(ms: number): void {
    if (!this.ctx) return;
    const t0 = this.ctx.currentTime;
    const end = t0 + ms / 1000;
    for (let t = t0; t < end; t += 0.038) {
      const k = (t - t0) / (end - t0);
      this.hiss(t + Math.random() * 0.006, 0.05, 0.06 + 0.32 * k * k, "bandpass", 850 + 450 * Math.random(), 0.8);
    }
  }

  paper(): void {
    if (!this.ctx) return;
    const t = this.ctx.currentTime;
    for (let i = 0; i < 6; i += 1) this.hiss(t + i * 0.05 + Math.random() * 0.03, 0.06, 0.12, "highpass", 2500 + Math.random() * 2000);
  }

  hit(): void {
    if (!this.ctx) return;
    const t = this.ctx.currentTime;
    this.hiss(t, 3, 0.5, "highpass", 5200);
    this.hiss(t, 0.5, 0.9, "lowpass", 140);
    this.tone(65.41, t, 1.6, 0.12, "sine", 400);
  }

  fanfare(): void {
    if (!this.ctx) return;
    const t = this.ctx.currentTime + 0.05;
    const notes = [[523.25, 0, 0.16], [523.25, 0.18, 0.16], [523.25, 0.36, 0.16], [659.25, 0.54, 0.5], [587.33, 1.04, 0.16], [659.25, 1.22, 0.16], [783.99, 1.4, 2.2]] as const;
    for (const [f, d, l] of notes) {
      this.tone(f, t + d, l, 0.09);
      this.tone(f / 2, t + d, l, 0.05);
    }
    for (const f of [261.63, 329.63, 392, 523.25]) this.tone(f, t + 1.4, 2.6, 0.045);
    for (const f of [65.41, 98]) this.tone(f, t + 1.4, 2.6, 0.06, "triangle", 800);
  }

  applause(seconds: number): void {
    if (!this.ctx) return;
    const t0 = this.ctx.currentTime + 0.3;
    for (let i = 0; i < seconds * 260; i += 1) {
      const at = t0 + Math.random() * seconds;
      const k = (at - t0) / seconds;
      const env = k < 0.15 ? k / 0.15 : 1 - Math.pow((k - 0.15) / 0.85, 1.5);
      this.hiss(at, 0.018 + Math.random() * 0.02, 0.05 + 0.1 * env * Math.random(), "bandpass", 1200 + Math.random() * 2400, 1.2);
    }
  }
}
