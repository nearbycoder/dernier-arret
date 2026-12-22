import type { GameContext, GameEvents, GameSettings, EventBus, InputState, PlayerState, RunStats } from './contracts.ts';
import { createEngine } from './engine/index.ts';
import { createPhysics } from './physics/index.ts';
import { createNav } from './physics/nav.ts';
import { createInput } from './game/input.ts';
import { createGame } from './game/game.ts';
import { installDebug } from './game/debug.ts';
import { createWeaponSystem } from './weapons/index.ts';
import { createZombieSystem } from './zombies/index.ts';
import { createUI } from './ui/index.ts';
import { createAudio } from './audio/index.ts';
import { net, visited, within } from './assets.ts';
import { mulberry } from './engine/math.ts';

export function createBus(): EventBus {
  const m = new Map<string, Set<(e: any) => void>>();
  return {
    on(k, f) { let s = m.get(k); if (!s) m.set(k, (s = new Set())); s.add(f as any); return () => s!.delete(f as any); },
    emit(k, e) { const s = m.get(k); if (s) for (const f of s) try { f(e); } catch (err) { console.error('event handler', k, err); } },
  };
}
const DEFAULTS: GameSettings = { quality: 'high', sensitivity: 1, fov: 1, masterVolume: 0.9, musicVolume: 0.55, sfxVolume: 1, invertY: false, renderScale: 1, bodycam: true, motion: 1, gore: true, hdr: false, showFps: false };
const q = new URLSearchParams(location.search);
export function loadSettings(): GameSettings { let s = { ...DEFAULTS }; try { s = { ...s, ...JSON.parse(localStorage.getItem('da.settings') || '{}') }; } catch {} if (q.get('q')) s.quality = q.get('q') as any; return s; }

/** megabytes fetched on a first visit, measured on the published build */ const DOWNLOAD = { low: 430, medium: 430, high: 510, ultra: 680 };

async function boot() {
  let dead = false; // GPU device lost → stop simulating behind a frozen picture
  const canvas = document.getElementById('gfx') as HTMLCanvasElement, root = document.getElementById('ui')!;
  const ui = createUI(), settings = loadSettings(), events = createBus();
  const player: PlayerState = { pos: [-5.4, 0, 6], vel: [0, 0, 0], yaw: 0, pitch: 0, eye: [-5.4, 1.62, 6], hp: 100, maxHp: 100, grounded: true, sprinting: false, crouching: false, moving: 0, adsT: 0, alive: true, surface: 'concrete', recoilKick: [0, 0], flashlightOn: true };
  const stats: RunStats = { score: 0, wave: 0, kills: 0, headshots: 0, shots: 0, hits: 0, bestCombo: 0, bestMultikill: 0, timeSec: 0 };
  const ctx = { events, settings, player, stats, phase: 'boot', time: { t: 0, dt: 0, realDt: 0, scale: 1, frame: 0 }, rng: mulberry(q.has('seed') ? +q.get('seed')! : (Date.now() & 0x7fffffff)) } as unknown as GameContext;
  const input = createInput(canvas, settings); ctx.input = input.state as InputState;
  ctx.weapons = createWeaponSystem(); ctx.zombies = createZombieSystem();
  const audio = createAudio();
  /** nobody picked a preset yet: free to choose, and to step down when the machine cannot keep up */ let auto = !q.get('q') && !localStorage.getItem('da.settings');
  const game = createGame(ctx, { input, saveSettings: () => { auto = false; localStorage.setItem('da.settings', JSON.stringify(settings)); } });
  await ui.init(ctx, game, root);
  let at: [number, string] = [0, '']; const step = (f: number, l: string) => { at = [f, l]; ui.bootProgress(f, net.got > 1e6 && f < 1 ? `${l} · ${Math.round(net.got / 1e6)} MB` : l); }, ticker = setInterval(() => step(...at), 500);
  try {
    if (!navigator.gpu) throw new Error('WEBGPU_UNSUPPORTED');
    const ad = await navigator.gpu.requestAdapter({ powerPreference: 'high-performance' }); if (!ad?.features.has('texture-compression-bc')) throw new Error('WEBGPU_UNSUPPORTED');
    if (auto && /intel|qualcomm/i.test(ad.info?.vendor || '') && !/hpg/i.test(ad.info?.architecture || '')) settings.quality = 'medium'; // graphics built into the processor
    if (!await visited()) await ui.bootGate(DOWNLOAD[settings.quality]);
    step(0.02, 'Mise sous tension'); ctx.engine = await createEngine(canvas, { quality: settings.quality, renderScale: settings.renderScale });
    ctx.engine.device.lost.then(i => { if (i.reason === 'destroyed') return; dead = true; document.exitPointerLock?.(); ui.bootError('device lost'); });
    ctx.level = await ctx.engine.loadLevel('/assets/level/level.json', (f, l) => step(0.05 + f * 0.6, l));
    const base = new URL('/assets/level/level.json', location.href);
    step(0.66, 'Relevé des voies'); [ctx.physics, ctx.nav] = await within(Promise.all([createPhysics(new URL(ctx.level.collision, base).href), createNav(new URL(ctx.level.nav, base).href)]), 'physics');
    (ctx.engine as any).attachFx?.({ raycast: (o: any, d: any, m: number) => ctx.physics.raycast(o, d, m) }); // blood drops land on real geometry
    step(0.72, 'Armurerie'); await within(ctx.weapons.init(ctx), 'weapons');
    step(0.82, 'Voyageurs'); await within(ctx.zombies.init(ctx), 'zombies');
    step(0.94, 'Sonorisation'); await within(audio.init(ctx), 'audio', 45).catch(e => console.error('audio', e));
    await game.init?.();
    step(0.97, 'Essais de ligne'); await (ctx.engine as any).prepare?.((f: number) => step(0.97 + f * 0.025, 'Essais de ligne'));
  } catch (e: any) { clearInterval(ticker); console.error(e); ui.bootError(String(e?.message || e)); return; }
  for (const ev of ['pointerdown', 'keydown'] as const) addEventListener(ev, () => audio.unlock(), { once: true });
  const resize = () => ctx.engine.resize(); addEventListener('resize', resize); resize();

  /** One full frame. Deterministic when driven by __game.step(). */
  const frame = (realDt: number) => {
    input.poll();
    game.update(realDt);                                   // sets ctx.time (scaled dt), player, director, pickups, scoring
    const dt = ctx.time.dt;
    if (ctx.phase === 'playing' || ctx.phase === 'dying') { ctx.zombies.update(dt); }
    ctx.weapons.update(dt);                                // also owns camera pose while playing/dying; must leave the camera alone in menu/results
    ui.update(realDt); audio.update(realDt);
    ctx.engine.render(dt, realDt);
  };
  const loop = { manual: false, frame }; installDebug(ctx, game, loop);
  clearInterval(ticker); step(1, 'Terminus'); game.toMenu?.();
  const slow: number[] = [], STEP = { ultra: 'high', high: 'medium', medium: 'low' } as Record<string, GameSettings['quality']>;
  const pace = (d: number) => { if (!auto || document.hidden || slow.push(d) < 150) return; const m = slow.sort((a, b) => a - b)[75], next = STEP[settings.quality]; slow.length = 0; if (m > 1 / 34 && next) { console.info(`[quality] ${Math.round(1 / m)} fps: ${settings.quality} → ${next}`); settings.quality = next; ctx.engine.quality = next; } };
  let last = performance.now();
  const raf = (now: number) => { requestAnimationFrame(raf); const d = Math.min(0.1, (now - last) / 1000); last = now; if (!loop.manual && !dead) pace(d); if (!loop.manual && !dead) try { frame(d); } catch (e) { reportOnce(e); } };
  requestAnimationFrame(raf);
}
let n = 0; const reportOnce = (e: unknown) => { if (n++ < 5) console.error('frame', e); };
boot();
