import type { Library } from './loader.ts';
import { db } from './voices.ts';
type Stem = { src: AudioBufferSourceNode; g: GainNode; on: number; key: string; lvl: number };
/** level in LUFS each stem sits at when fully in */
const MIX: Record<string, number> = { bed: -33, pulse: -31, bass: -29, drums: -27.5, acc: -30, lead: -32, wall: -30 };
/** intensity needed to enter / to leave (hysteresis) */
const GATE: Record<string, [number, number]> = { bed: [0, -1], pulse: [.06, .02], bass: [.2, .12], drums: [.36, .26], acc: [.3, .2], lead: [.62, .5], wall: [.8, .66] };
export class Music {
  stems: Stem[] = []; t0 = 0; playing = false; intensity = 0; target = 0; set: 'a' | 'b' = 'a'; wantSet: 'a' | 'b' = 'a'; accMute = false; solo: { src: AudioBufferSourceNode; g: GainNode; key: string } | null = null; nextBar = 0; bar = 0; barSec: number; bars: number; eighth: number;
  constructor(public ctx: BaseAudioContext, public lib: Library, public out: AudioNode) { const m = lib.manifest.music; this.barSec = m.bar / 48000; this.bars = m.bars; this.eighth = m.eighth / 48000; }
  static KEYS = ['bed', 'pulse', 'drums', ...['a', 'b'].flatMap(s => ['bass', 'acc', 'lead', 'wall'].map(k => `${k}_${s}`))];
  async preload(which: 'menu' | 'combat') { if (which === 'menu') { await this.lib.group('mus_menu'); return; } for (const k of Music.KEYS) await this.lib.group('mus_' + k); }
  /** all stems start on the same sample and loop with identical length: they can never drift */
  startCombat() {
    if (this.playing) return; const bufs = Music.KEYS.map(k => this.lib.buffers.get('mus_' + k + '0')); if (bufs.some(b => !b)) { void this.preload('combat').then(() => { if (this.want && !this.playing) this.startCombat(); }); this.want = true; return; }
    this.want = true; this.playing = true; this.fadeSolo(1.2); const ctx = this.ctx, t = this.t0 = ctx.currentTime + .08; this.bar = 0; this.nextBar = t;
    Music.KEYS.forEach((k, i) => { const src = ctx.createBufferSource(), g = ctx.createGain(), [a, b] = this.lib.loopPoints('mus_' + k); src.buffer = bufs[i]!; src.loop = true; src.loopStart = a; src.loopEnd = b; g.gain.value = 0; src.connect(g).connect(this.out); src.start(t, a); this.stems.push({ src, g, on: 0, key: k, lvl: db(MIX[k.split('_')[0]] - this.lib.groups.get('mus_' + k)!.lu) }); });
  }
  want = false;
  stopCombat(fade = 1.5) { this.want = false; if (!this.playing) return; this.playing = false; const t = this.ctx.currentTime; for (const s of this.stems) { s.g.gain.cancelScheduledValues(t); s.g.gain.setTargetAtTime(0, t, fade / 4); s.src.stop(t + fade * 1.5); } this.stems = []; this.intensity = this.target = 0; }
  playSolo(key: 'mus_menu' | 'mus_results', level = -26, fade = 1.5) {
    if (this.solo?.key === key) return; this.fadeSolo(fade); const go = () => { const b = this.lib.buffers.get(key + '0'); if (!b || this.soloWant !== key) return; const ctx = this.ctx, src = ctx.createBufferSource(), g = ctx.createGain(), [a, e] = this.lib.loopPoints(key), t = ctx.currentTime; src.buffer = b; src.loop = true; src.loopStart = a; src.loopEnd = e; g.gain.setValueAtTime(0, t); g.gain.linearRampToValueAtTime(db(level - this.lib.groups.get(key)!.lu), t + fade); src.connect(g).connect(this.out); src.start(t, a); this.solo = { src, g, key }; };
    this.soloWant = key; void this.lib.decode(key, 0).then(go);
  }
  private soloWant = '';
  fadeSolo(f = 1.5) { this.soloWant = ''; const s = this.solo; if (!s) return; this.solo = null; const t = this.ctx.currentTime; s.g.gain.cancelScheduledValues(t); s.g.gain.setTargetAtTime(0, t, f / 4); s.src.stop(t + f * 1.5); }
  /** seconds until the next musical grid line (in eighths) */
  toGrid(eighths = 1) { if (!this.playing) return 0; const q = this.eighth * eighths, p = (this.ctx.currentTime - this.t0) / q; return (Math.ceil(p) - p) * q; }
  update(dt: number) {
    const up = this.target > this.intensity; this.intensity += (this.target - this.intensity) * (1 - Math.exp(-dt / (up ? 1.1 : 5))); if (!this.playing) return; const now = this.ctx.currentTime;
    if (now + .06 < this.nextBar) return; const at = Math.max(now + .01, this.nextBar), I = this.intensity; // decisions only on bar lines; harmony set only swaps every 8 bars
    if (this.bar % 8 === 0) { this.set = this.wantSet; }
    for (const s of this.stems) { const [k, v] = s.key.split('_'), [hi, lo] = GATE[k], active = (!v || v === this.set) && (s.on || 0) >= 0; let on = active ? (s.on > .01 ? (I > lo ? 1 : 0) : (I >= hi ? 1 : 0)) : 0;
      if (on && k === 'acc' && this.bar % 32 >= 16 && I < .75) on = 0;        // the waltz comes and goes: every other chorus unless things are frantic
      if (on) on = k === 'bed' ? 1 - .45 * Math.min(1, I * 1.4) : .72 + .28 * Math.min(1, Math.max(0, (I - lo) / .3));
      if (Math.abs(on - s.on) > .02) { const g = s.g.gain, len = on > s.on ? (s.on < .01 ? this.barSec * .5 : this.barSec) : this.barSec * 1.5; g.cancelScheduledValues(at); g.setTargetAtTime(on * s.lvl, on > s.on && s.on < .01 ? Math.max(now, at - .02) : at, k === 'drums' || k === 'bass' ? .012 : len / 4); s.on = on; } }
    while (this.nextBar <= now + .06) { this.nextBar += this.barSec; this.bar++; }
  }
}
