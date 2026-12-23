/** The TypeScript overlay on an empty stage, driven by the same scripted commands as parity.blood. See run.mjs. */
import type { GameActions, GameContext } from '../../../src/contracts.ts';
import { createUI } from '../../../src/ui/index.ts';
import { comboColour } from '../../../src/ui/line.ts'; void comboColour;
const m = new Map<string, Set<(e: any) => void>>();
const events = { on(k: string, f: any) { if (!m.has(k)) m.set(k, new Set()); m.get(k)!.add(f); return () => m.get(k)!.delete(f); }, emit(k: string, e: any) { m.get(k)?.forEach(f => f(e)); } };
/** the generator of core.Rng: 24 bits */
let seed = (globalThis as any).__seed | 0; Math.random = () => { seed = (seed + 0x6d2b79f5) | 0; let t = Math.imul(seed ^ (seed >>> 15), 1 | seed); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 8) * 2 ** -24; };
let log = '', rows: any[] = [], A = { mag: 0, magSize: 0, reserve: 0 }, horde: any[] = [], live = false; const n2 = (x: number) => Math.round(x * 100);
const VALUE: Record<string, (d: any) => number> = { flap: d => d.intensity, print: d => d.line ?? d.tier, punch: d => d.tier ?? 0, stamp: d => d.tier, comboUp: d => d.mult, comboBreak: d => d.chain, waveSlam: d => d.wave, tick: d => d.left ?? 0 };
for (const k of ['hover', 'click', 'flap', 'punch', 'stamp', 'comboUp', 'comboBreak', 'waveSlam', 'tick', 'print']) addEventListener('ui:' + k, e => { log += `${k} ${Math.round((VALUE[k]?.((e as CustomEvent).detail) ?? 0) * 100 + .001)}\n`; });
const stats = { score: 0, wave: 0, kills: 0, headshots: 0, shots: 0, hits: 0, bestCombo: 0, bestMultikill: 0, timeSec: 0 };
const ctx: any = { events, phase: 'boot', player: { yaw: 0, pos: [-5.4, 0, 6], hp: 100, maxHp: 100, adsT: 0, sprinting: false }, time: { t: 0, dt: 0, realDt: 0, scale: 1, frame: 0 }, stats: { ...stats },
  settings: { quality: 'high', sensitivity: 1, fov: 1, masterVolume: .9, musicVolume: .55, sfxVolume: 1, invertY: false, renderScale: 1, bodycam: true, motion: 1, gore: true, hdr: false, showFps: false },
  weapons: { current: 'pistol', owned: ['pistol'], ammo: () => A, grenades: 0, mods: { infiniteAmmo: false } }, zombies: { positions: () => horde },
  engine: { stats: { fps: 0, cpuMs: 0, gpuMs: 0, renderW: 0, renderH: 0 }, worldToScreen: (p: number[]) => ({ x: innerWidth / 2 + p[0] * 110, y: innerHeight / 2 - p[1] * 110, visible: true }) } };
const phase = (p: string) => { const prev = ctx.phase; ctx.phase = p; events.emit('phase', { phase: p, prev }); };
const act = { start() { log += 'act start\n'; phase('playing'); }, resume() { log += 'act resume\n'; phase('playing'); }, pause() { phase('paused'); }, restart() { log += 'act restart\n'; phase('playing'); }, quitToMenu() { log += 'act menu\n'; phase('menu'); }, requestLock() {},
  applySettings(s: any) { const q = Object.assign(ctx.settings, s); log += `act settings ${q.quality} ${q.hdr} ${q.bodycam} ${q.gore} ${q.showFps} ${q.invertY} ${n2(q.renderScale)} ${n2(q.fov)} ${n2(q.masterVolume)} ${n2(q.musicVolume)} ${n2(q.sfxVolume)} ${n2(q.sensitivity)} ${n2(q.motion)}\n`; },
  async submitScore(name: string) { log += `act submit ${name}\n`; const e = { ...ctx.stats, name, date: '2020-01-01T00:00:00.000Z' }; rows.push(e); return { rank: 1, board: [...rows] }; }, async leaderboard() { return [...rows]; } } as unknown as GameActions;
const ui = createUI(); await ui.init(ctx as GameContext, act, document.getElementById('ui')!);
const step = (d: number) => { ctx.time.dt = d; ui.update(d); }; let gate = false;
const SELF: Record<string, (...a: any[]) => any> = {
  log: () => { const l = log; log = ''; return l; }, seed: n => { seed = n | 0; }, live: n => { live = n > 0; }, step: (n, dt = 1 / 60) => { for (let i = 0; i < n; i++) step(dt); }, phase, boot: (f, l) => ui.bootProgress(f, l), gate: mb => { gate = false; ui.bootGate(mb).then(() => { gate = true; }); }, gateOpen: () => gate, error: s => ui.bootError(s),
  prompt: d => window.dispatchEvent(new CustomEvent('hud:prompt', { detail: d && typeof d === 'object' ? d : null })), rows: r => { rows = r.map((e: any) => ({ ...stats, ...e })); },
  set: (v: any) => { const P = ctx.player; for (const k of ['hp', 'yaw', 'adsT', 'sprinting', 'pos']) if (k in v) P[k] = v[k]; for (const k of ['bodycam', 'showFps']) if (k in v) ctx.settings[k] = v[k]; if ('score' in v) ctx.stats.score = v.score; if (v.stats) Object.assign(ctx.stats, stats, v.stats); A = { ...A }; for (const k of ['mag', 'magSize', 'reserve'] as const) if (k in v) A[k] = v[k]; for (const k of ['grenades', 'current', 'owned']) if (k in v) ctx.weapons[k] = v[k]; if ('reserve' in v) ctx.weapons.mods.infiniteAmmo = v.reserve === 999; if (v.horde) horde = v.horde; },
};
(globalThis as any).__game = new Proxy({}, { get: (_, k: string) => (k === 'then' ? undefined : (...a: any[]) => { if (SELF[k]) return SELF[k](...a); if (k === 'results') a[0] = { rank: 0, ...a[0], stats: { ...stats, ...a[0].stats } }; events.emit(k, a[0]); }) });
let last = performance.now(); const raf = (t: number) => { requestAnimationFrame(raf); const d = Math.min(.1, (t - last) / 1000); last = t; if (live) step(d); }; requestAnimationFrame(raf);
(globalThis as any).__ready = true;
