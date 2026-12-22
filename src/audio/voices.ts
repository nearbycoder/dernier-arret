import type { Vec3 } from '../contracts.ts';
import type { Library } from './loader.ts';
import { zoneWeights, dominant } from './zones.ts';
export const db = (x: number) => Math.pow(10, x / 20);
export interface PlayOpts {
  pos?: Vec3; /** target loudness, LUFS at `ref` metres */ level: number; ref?: number; rate?: number; /** +- random pitch, fraction */ vary?: number; /** +- dB */ varyDb?: number;
  prio?: number; /** seconds from now */ delay?: number; send?: number; bus?: AudioNode; pan?: number; loop?: boolean; max?: number; /** min seconds between starts of this key */ gap?: number;
  fade?: number; lp?: number; clip?: number; slow?: boolean; occlude?: boolean; tag?: number; rolloff?: number; offset?: number;
}
export interface Voice { key: string; src: AudioBufferSourceNode; gain: GainNode; lp: BiquadFilterNode | null; panner: PannerNode | null; send: GainNode | null; send2: GainNode | null; pos: Vec3 | null; opts: PlayOpts; prio: number; start: number; end: number; base: number; rate: number; zone: number; occ: number; occNext: number; dead: boolean; dist: number; amp: number; }
/** hard ceiling on live sources (a stolen voice fades for ~15 ms on top); the nearest/most important spatial ones get HRTF, the rest equal-power */
export const MAX_VOICES = 46, MAX_HRTF = 26;
export class Voices {
  list: Voice[] = []; eye: Vec3 = [0, 1.6, 0]; slow = 1; listenerZone = 0; stolen = 0; dropped = 0; started = 0; peak = 0; rng: () => number = Math.random;
  los: ((a: Vec3, b: Vec3) => boolean) | null = null; losCount = 0;
  private bags = new Map<string, number[]>(); private last = new Map<string, number>(); private cursor = 0; private zw = new Float32Array(5);
  /** wired by the graph */ zoneIn: AudioNode[] = []; constructor(public ctx: BaseAudioContext, public lib: Library, public world: AudioNode) {}
  /** shuffle-bag: every variant once before any repeats, never the same twice in a row */
  pick(key: string): number {
    const g = this.lib.groups.get(key); if (!g) return -1; const n = g.clips.length; if (n < 2) return 0; let b = this.bags.get(key); if (!b) this.bags.set(key, b = [-1]);
    if (b.length < 2) { const prev = b[0], a = Array.from({ length: n }, (_, i) => i); for (let i = n - 1; i > 0; i--) { const j = Math.floor(this.rng() * (i + 1)), t = a[i]; a[i] = a[j]; a[j] = t; } if (a[0] === prev) { a[0] = a[n - 1]; a[n - 1] = prev; } b.push(...a); }
    b.shift(); const r = b[0]; return r;
  }
  spatial() { let n = 0; for (const v of this.list) if (v.panner) n++; return n; }
  play(key: string, o: PlayOpts): Voice | null {
    const ctx = this.ctx, now = ctx.currentTime, g = this.lib.groups.get(key); if (!g) return null;
    if (o.gap) { const l = this.last.get(key); if (l !== undefined && now - l < o.gap) return null; }
    const clip = o.clip ?? this.pick(key), buf = this.lib.get(key, clip);
    if (!buf) { const t = performance.now(); if (!o.loop) void this.lib.decode(key, clip).then(b => { if (b && performance.now() - t < 90) this.play(key, { ...o, clip, gap: 0 }); }); return null; }
    let dist = 1; if (o.pos) { const p = o.pos, e = this.eye; dist = Math.hypot(p[0] - e[0], p[1] - e[1], p[2] - e[2]); }
    const ref = o.ref ?? 1, prio = (o.prio ?? 5) * 10 - Math.min(40, dist) * .8;
    if (o.max) { let n = 0, old: Voice | null = null; for (const v of this.list) if (v.key === key && !v.dead) { n++; if (!old || v.prio < old.prio || (v.prio === old.prio && v.start < old.start)) old = v; } if (n >= o.max && old) { if (old.prio > prio + 4) { this.dropped++; return null; } this.stop(old, .03); } }
    let hrtf = 0; { let n = 0, weak: Voice | null = null, ws = 1e9; for (const v of this.list) if (!v.dead) { n++; if (v.panner?.panningModel === 'HRTF') hrtf++; const s = v.prio - Math.max(0, now - v.start) * 6; if (!v.opts.loop && s < ws) { ws = s; weak = v; } } if (n >= MAX_VOICES) { if (!weak || ws > prio) { this.dropped++; return null; } this.stop(weak, .015); this.stolen++; } }
    this.last.set(key, now); this.started++;
    const r = this.rng, vary = o.vary ?? .04, rate = (o.rate ?? 1) * (1 + (r() * 2 - 1) * vary), base = db(o.level - g.lu + (r() * 2 - 1) * (o.varyDb ?? 1)), t0 = now + (o.delay ?? 0);
    const src = ctx.createBufferSource(), gain = ctx.createGain(); src.buffer = buf; src.playbackRate.value = rate * (o.slow === false ? 1 : this.slow); let node: AudioNode = src; let dur = buf.duration / rate / (o.slow === false ? 1 : this.slow);
    if (o.loop) { const [a, b] = this.lib.loopPoints(key, clip); src.loop = true; src.loopStart = a; src.loopEnd = b; dur = Infinity; }
    if (o.fade) { gain.gain.setValueAtTime(0, t0); gain.gain.linearRampToValueAtTime(base, t0 + o.fade); } else gain.gain.value = base;
    node.connect(gain); node = gain; let lp: BiquadFilterNode | null = null, panner: PannerNode | null = null, send: GainNode | null = null; const bus = o.bus ?? this.world;
    let zone = this.listenerZone, occ = 0; if (o.pos) { zone = dominant(zoneWeights(o.pos, this.zw)); occ = o.occlude === false ? 0 : this.blocked(o.pos) ? 1 : 0; }
    if (o.pos || o.lp) { lp = ctx.createBiquadFilter(); lp.type = 'lowpass'; lp.Q.value = .5; lp.frequency.value = this.cutoff(dist, occ, o.lp); gain.connect(lp); node = lp; }
    if (o.pos) {
      panner = ctx.createPanner(); panner.panningModel = hrtf < (prio >= 30 ? MAX_HRTF : MAX_HRTF - 10) ? 'HRTF' : 'equalpower'; panner.distanceModel = 'inverse'; panner.refDistance = ref; panner.rolloffFactor = o.rolloff ?? 1; panner.positionX.value = o.pos[0]; panner.positionY.value = o.pos[1]; panner.positionZ.value = o.pos[2]; node.connect(panner); panner.connect(bus);
    } else if (o.pan) { const p = ctx.createStereoPanner(); p.pan.value = o.pan; node.connect(p); p.connect(bus); } else node.connect(bus);
    const v: Voice = { key, src, gain, lp, panner, send: null, send2: null, pos: o.pos ? [...o.pos] : null, opts: o, prio, start: t0, end: t0 + dur, base, rate, zone, occ, occNext: now + .15 + r() * .2, dead: false, dist, amp: 1 };
    const s = o.send ?? (o.pos ? 1 : 0);
    if (s > 0) { send = ctx.createGain(); v.send = send; send.gain.value = this.sendGain(v); node.connect(send); send.connect(this.zoneIn[zone]); if (zone !== this.listenerZone) { const s2 = v.send2 = ctx.createGain(); s2.gain.value = .4; send.connect(s2); s2.connect(this.zoneIn[this.listenerZone]); } }
    src.onended = () => { v.dead = true; this.drop(v); }; src.start(t0, o.offset ?? (o.loop ? r() * buf.duration * .8 : 0)); this.list.push(v); let n = 0; for (const q of this.list) if (!q.dead) n++; if (n > this.peak) this.peak = n; return v;
  }
  /** IRs are calibrated to "direct at 1 m = 0 dB": the reverberant field barely falls with distance, the direct sound does. ref scales source power (compressed: a literal law lets one loudspeaker drown the guns). */
  private sendGain(v: Voice) { const ref = v.opts.ref ?? 1; return (v.opts.send ?? 1) * .75 * Math.pow(ref, .55) / Math.pow(Math.max(1, v.dist / ref), .45) * (v.occ > .5 ? .7 : 1); }
  private cutoff(d: number, occ: number, cap = 20000) { return Math.min(cap, (20000 / (1 + Math.pow(d / 26, 1.6))) * (1 - occ) + occ * (750 + 500 / (1 + d * .1))); }
  private tmp: Vec3 = [0, 0, 0];
  private blocked(p: Vec3): boolean { if (!this.los) return false; const e = this.eye, d = Math.hypot(p[0] - e[0], p[1] - e[1], p[2] - e[2]); if (d < 1.2) return false; const k = Math.max(0, (d - .45) / d), t = this.tmp; t[0] = e[0] + (p[0] - e[0]) * k; t[1] = e[1] + ((p[1] < e[1] - 1.3 ? p[1] + .35 : p[1]) - e[1]) * k; t[2] = e[2] + (p[2] - e[2]) * k; this.losCount++; try { return !this.los(e, t); } catch { return false; } }
  move(v: Voice, p: Vec3) { if (!v.panner || !v.pos) return; const t = this.ctx.currentTime; v.pos[0] = p[0]; v.pos[1] = p[1]; v.pos[2] = p[2]; v.panner.positionX.setTargetAtTime(p[0], t, .05); v.panner.positionY.setTargetAtTime(p[1], t, .05); v.panner.positionZ.setTargetAtTime(p[2], t, .05); }
  setGain(v: Voice, amp: number, tc = .1) { if (Math.abs(v.amp - amp) < .01) return; v.amp = amp; v.gain.gain.setTargetAtTime(v.base * amp, this.ctx.currentTime, tc); }
  stop(v: Voice, fade = .05) { if (v.dead) return; v.dead = true; const t = this.ctx.currentTime, g = v.gain.gain; g.cancelScheduledValues(t); g.setTargetAtTime(0, t, Math.max(.002, fade / 4)); try { v.src.stop(Math.max(t, v.start) + fade); } catch { /* already stopped */ } }
  setSlow(s: number, tc: number) { this.slow = s; const t = this.ctx.currentTime; for (const v of this.list) if (v.opts.slow !== false) v.src.playbackRate.setTargetAtTime(v.rate * s, t, tc); }
  /** round-robin occlusion + distance refresh, bounded per frame */
  update(rays: number) {
    const now = this.ctx.currentTime, n = this.list.length; if (!n) return; const e = this.eye;
    for (let k = 0; k < Math.min(n, 16) && rays > 0; k++) {
      const v = this.list[this.cursor++ % n]; if (!v || v.dead || !v.pos || !v.lp || now < v.occNext || v.end - now < .12) continue;
      v.occNext = now + .22; v.dist = Math.hypot(v.pos[0] - e[0], v.pos[1] - e[1], v.pos[2] - e[2]); if (v.opts.occlude !== false && this.los) { v.occ = this.blocked(v.pos) ? 1 : 0; rays--; }
      v.lp.frequency.setTargetAtTime(this.cutoff(v.dist, v.occ, v.opts.lp), now, .12); if (v.send) v.send.gain.setTargetAtTime(this.sendGain(v), now, .15);
      if (v.opts.loop && v.send && (v.send2 === null) !== (v.zone === this.listenerZone)) this.rezone(v);
    }
    if (this.cursor > 1e6) this.cursor = 0;
  }
  rezone(v: Voice) { if (!v.send) return; if (v.send2) { v.send2.disconnect(); try { v.send.disconnect(v.send2); } catch { /* gone */ } v.send2 = null; } if (v.zone !== this.listenerZone) { const s = v.send2 = this.ctx.createGain(); s.gain.value = .4; v.send.connect(s); s.connect(this.zoneIn[this.listenerZone]); } }
  zoneChanged(z: number) { this.listenerZone = z; for (const v of this.list) if (v.opts.loop) this.rezone(v); }
  private drop(v: Voice) { const i = this.list.indexOf(v); if (i >= 0) { this.list[i] = this.list[this.list.length - 1]; this.list.pop(); } v.gain.disconnect(); v.lp?.disconnect(); v.panner?.disconnect(); v.send?.disconnect(); v.send2?.disconnect(); }
  stopAll(match: (v: Voice) => boolean, fade = .2) { for (const v of [...this.list]) if (match(v)) this.stop(v, fade); }
}
