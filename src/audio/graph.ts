// Buses, convolution reverb, bodycam microphone, ducking, limiter.
import type { Vec3 } from '../contracts.ts';
import type { Library } from './loader.ts';
import { db } from './voices.ts';
import { ZONES, zoneWeights, dominant, COUPLING, LEAK } from './zones.ts';
import workletSrc from './worklet.js?raw';
export class Graph {
  world: GainNode; guns: GainNode; amb: GainNode; ambDuck: GainNode; body: GainNode; ui: GainNode; music: GainNode; musicDuck: GainNode; musicLp: BiquadFilterNode; muffle: BiquadFilterNode; deaf: GainNode; sfx: GainNode; uiVol: GainNode; master: GainNode; zoneIn: GainNode[] = []; zoneOut: { g: GainNode; f: BiquadFilterNode; conv: ConvolverNode }[] = []; slap: { d: DelayNode; g: GainNode; p: StereoPannerNode; f: BiquadFilterNode }[] = [];
  mic: AudioWorkletNode | null = null; meter = { peak: 0, rms: 0, gr: 1 }; weights = new Float32Array(5); zone = 0; onZone: (z: number) => void = () => {}; private want = new Float32Array(5); private lastSlap = -9; private slapPos: Vec3 = [1e9, 0, 0];
  constructor(public ctx: BaseAudioContext, public lib: Library) {
    const G = (v = 1) => { const g = ctx.createGain(); g.gain.value = v; return g; }, F = (t: BiquadFilterType, f: number) => { const b = ctx.createBiquadFilter(); b.type = t; b.frequency.value = f; b.Q.value = .5; return b; };
    this.world = G(); this.guns = G(); this.amb = G(); this.ambDuck = G(); this.body = G(); this.ui = G(); this.music = G(); this.musicDuck = G(); this.musicLp = F('lowpass', 20000); this.muffle = F('lowpass', 20000); this.deaf = G(); this.sfx = G(); this.uiVol = G(); this.master = G();
    this.world.channelCount = 2; this.world.channelCountMode = 'explicit';
    this.amb.connect(this.ambDuck).connect(this.world); this.guns.connect(this.world);
    ZONES.forEach((_, z) => { const i = G(), g = G(0), f = F('lowpass', 20000), conv = ctx.createConvolver(); conv.normalize = false; i.channelCount = 1; i.channelCountMode = 'explicit'; i.gain.value = [2, 2, 1.2, 1.5, 2.1][z]; i.connect(conv).connect(f).connect(g).connect(this.world); this.zoneIn.push(i); this.zoneOut.push({ g, f, conv }); });
    for (let k = 0; k < 5; k++) { const d = ctx.createDelay(.4), g = G(0), p = ctx.createStereoPanner(), f = F('lowpass', 5200); this.guns.connect(d).connect(f).connect(g).connect(p).connect(this.world); this.slap.push({ d, g, p, f }); }
    this.ui.connect(this.uiVol).connect(this.master); this.body.connect(this.sfx); { const hp = F('highpass', 34), sh = F('lowshelf', 75); hp.Q.value = .7; sh.gain.value = -4; this.music.connect(hp).connect(sh).connect(this.musicLp).connect(this.musicDuck).connect(this.master); } this.sfx.connect(this.master);
  }
  /** insert worklets (or a plain soft-clip/compressor pair if AudioWorklet is unavailable) and connect to the output */
  async finish() {
    const c = this.ctx; this.world.connect(this.muffle).connect(this.deaf);
    try {
      const url = URL.createObjectURL(new Blob([workletSrc], { type: 'text/javascript' })); await c.audioWorklet.addModule(url); URL.revokeObjectURL(url); const o = { numberOfInputs: 1, numberOfOutputs: 1, outputChannelCount: [2], channelCount: 2, channelCountMode: 'explicit' as const };
      this.mic = new AudioWorkletNode(c, 'da-mic', o); const lim = new AudioWorkletNode(c, 'da-limit', o); lim.port.onmessage = e => { [this.meter.peak, this.meter.rms, this.meter.gr] = e.data; }; this.deaf.connect(this.mic).connect(this.sfx); this.master.connect(lim).connect(c.destination);
    } catch (e) { console.warn('audio worklet unavailable, using fallback master', e); const d = c.createDynamicsCompressor(); d.threshold.value = -8; d.ratio.value = 20; d.attack.value = .001; d.release.value = .12; const g = c.createGain(); g.gain.value = .7; this.deaf.connect(this.sfx); this.master.connect(d).connect(g).connect(c.destination); }
  }
  async loadIR() { await Promise.all(ZONES.map(async (z, i) => { const b = await this.lib.decode('ir_' + z, 0); if (b) this.zoneOut[i].conv.buffer = b; })); }
  volumes(m: number, mu: number, s: number) { const t = this.ctx.currentTime, k = (v: number) => Math.pow(Math.max(0, v), 1.6); this.master.gain.setTargetAtTime(k(m), t, .03); this.musicVol = k(mu); this.sfx.gain.setTargetAtTime(k(s), t, .03); this.uiVol.gain.setTargetAtTime(k(s), t, .03); this.music.gain.setTargetAtTime(this.musicVol, t, .03); }
  musicVol = 1;
  /** blend the five measured spaces by where the listener stands */
  listen(p: Vec3, dt: number) {
    zoneWeights(p, this.want); const k = 1 - Math.exp(-dt / .22), w = this.weights, t = this.ctx.currentTime; let moved = false; for (let i = 0; i < 5; i++) { const d = this.want[i] - w[i]; if (Math.abs(d) > .002) { w[i] += d * k; moved = true; } }
    if (moved || t < .5) for (let z = 0; z < 5; z++) { let g = 0, f = 0, s = 0; for (let l = 0; l < 5; l++) { g += w[l] * COUPLING[l][z]; f += w[l] * Math.log(LEAK[l][z]); s += w[l]; } const o = this.zoneOut[z]; o.g.gain.setTargetAtTime(s ? g / s : 0, t, .05); o.f.frequency.setTargetAtTime(s ? Math.exp(f / s) : 20000, t, .05); }
    const d = dominant(this.want); if (d !== this.zone) { this.zone = d; this.onZone(d); }
  }
  duck(g: AudioParam, to: number, hold: number, rel: number, atk = .004) { const t = this.ctx.currentTime; g.cancelScheduledValues(t); g.setTargetAtTime(to, t, atk); g.setTargetAtTime(1, t + hold, rel); }
  /** discrete first reflections for the player's own shots: real wall distances around the shooter */
  slaps(eye: Vec3, yaw: number, ray: ((o: Vec3, d: Vec3, m: number) => { dist: number } | null) | null) {
    const t = this.ctx.currentTime, idle = t - this.lastSlap > .3; this.lastSlap = t; if (!idle || !ray || Math.hypot(eye[0] - this.slapPos[0], eye[2] - this.slapPos[2]) < .8) return; this.slapPos = [...eye]; const hits: [number, number][] = [];
    for (let k = 0; k < 7; k++) { const a = k * Math.PI * 2 / 6, d: Vec3 = k === 6 ? [0, 1, 0] : [-Math.sin(a), .08, -Math.cos(a)]; let h = null; try { h = ray(eye, d, 45); } catch { return; } if (h && h.dist > .9) hits.push([h.dist, k === 6 ? 0 : Math.sin(yaw - a)]); }
    hits.sort((a, b) => a[0] - b[0]); this.slap.forEach((s, i) => { const h = hits[i]; if (!h) { s.g.gain.setValueAtTime(0, t); return; } s.d.delayTime.setValueAtTime(Math.min(.39, 2 * h[0] / 343), t); s.g.gain.setValueAtTime(.8 / (2 * h[0]), t); s.p.pan.setValueAtTime(h[1] * .85, t); s.f.frequency.setValueAtTime(Math.max(1800, 9000 - h[0] * 260), t); });
  }
  /** blast: hearing loss that crawls back */
  blast(k: number) { const t = this.ctx.currentTime, f = this.muffle.frequency, d = this.deaf.gain; f.cancelScheduledValues(t); f.setTargetAtTime(320 + 2500 * (1 - k), t + .06, .03); d.cancelScheduledValues(t); d.setTargetAtTime(1 - .8 * k, t + .06, .05); d.setTargetAtTime(1, t + .5 + 1.2 * k, .7 + k); this.deafUntil = t + .6 + 2.6 * k; this.duck(this.musicDuck.gain, 1 - .85 * k, .6 + 1.5 * k, 1); }
  deafUntil = 0; private lastCut = 20000;
  /** continuous world low-pass from hp / slow-mo / pause (ignored while deafened) */
  tone(cut: number, tc = .12) { const t = this.ctx.currentTime; if (t < this.deafUntil) { this.lastCut = -1; return; } if (Math.abs(cut - this.lastCut) < 40) return; const slow = this.lastCut < 0; this.lastCut = cut; this.muffle.frequency.cancelScheduledValues(t); this.muffle.frequency.setTargetAtTime(cut, t, slow ? 1.1 : tc); }
}
void db;
