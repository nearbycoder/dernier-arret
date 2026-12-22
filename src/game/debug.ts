// window.__game — QA, recording and automation. Documented in docs/GAMEPLAY.md.
import type { GameContext, InputState, PowerupKind, Vec3, WeaponId, ZombieKind } from '../contracts.ts';
import { createBot, SKILLS, type BotSkill } from './bot.ts';
import type { Game } from './game.ts';
import type { InputController } from './input.ts';

export type Loop = { manual: boolean; frame(realDt: number): void };
type Action = keyof InputState | 'forward' | 'back' | 'left' | 'right';
export function installDebug(ctx: GameContext, game: Game, loop: Loop) {
  const input = game.input as InputController, presses: { a: Action; left: number; first: boolean }[] = []; let bot: ReturnType<typeof createBot> | null = null;
  const prevOverride = input.override; input.override = (s: InputState) => {
    prevOverride?.(s); bot?.tick(s);
    for (const p of [...presses]) { const M: Partial<Record<Action, [0 | 1, number]>> = { forward: [1, 1], back: [1, -1], left: [0, -1], right: [0, 1] }, m = M[p.a]; if (m) s.move[m[0]] = m[1]; else if (p.a === 'fire') { s.fire = true; if (p.first) s.firePressed = true; } else if (p.a === 'aim' || p.a === 'sprint' || p.a === 'crouch') s[p.a] = true; else if (p.first && typeof (s as any)[p.a] === 'boolean') (s as any)[p.a] = true; p.first = false; if (--p.left <= 0) presses.splice(presses.indexOf(p), 1); } };
  // ── perf ring: real rAF cadence, independent of the sim
  const N = 3600, ft = new Float32Array(N), at = new Float64Array(N); let head = 0, last = 0; const tick = (t: number) => { requestAnimationFrame(tick); if (last && !loop.manual) { ft[head % N] = t - last; at[head % N] = t; head++; } last = t; }; if (typeof requestAnimationFrame !== 'undefined') requestAnimationFrame(tick);
  const front = (d: number, off: number): Vec3 | null => { const p = ctx.player.pos, y = ctx.player.yaw, x = p[0] - Math.sin(y) * d + Math.cos(y) * off, z = p[2] - Math.cos(y) * d - Math.sin(y) * off; return ctx.nav.walkable(x, z) ? [x, ctx.nav.height(x, z), z] : null; };
  const api = {
    ctx, game,
    start() { game.start(); return ctx.phase; }, menu() { game.toMenu(); },
    teleport(x: number, y: number, z: number, yaw = ctx.player.yaw, pitch = ctx.player.pitch) { game.player.teleport([x, y, z], yaw, pitch); },
    look(yaw: number, pitch = 0) { ctx.player.yaw = yaw; ctx.player.pitch = pitch; },
    /** stand at a named level.json beauty camera */ shot(name: string | number) { const s = typeof name === 'number' ? ctx.level.shots[name] : ctx.level.shots.find(q => q.name === name); if (!s) return ctx.level.shots.map(q => q.name); const g = ctx.physics.groundHeight(s.pos[0], s.pos[2], s.pos[1]) ?? s.pos[1] - 1.64; game.player.teleport([s.pos[0], g, s.pos[2]], s.yaw, s.pitch); return s.name; },
    god(b = true) { game.player.god = b; return b; },
    /** n zombies `dist` m in front of the player (or at a director-chosen spawn point when dist = 0 / nothing walkable there) */ spawn(kind: ZombieKind = 'walker', n = 1, dist = 7) { const ids: number[] = []; for (let i = 0; i < n; i++) { let at: Vec3 | null = null; if (dist > 0) for (let k = 0; k < 6 && !at; k++) at = front(dist + k * 0.7, ((i % 5) - Math.min(2, (n - 1) / 2)) * 0.9 * (1 - k * 0.12)); ids.push(at ? ctx.zombies.spawn(kind, at) : game.director.spawnKind(kind, true)); } return ids; },
    kill() { for (const z of ctx.zombies.positions()) ctx.zombies.damage({ hit: { zombie: z.id, zone: 'torso', pos: [z.pos[0], z.pos[1] + 1, z.pos[2]], normal: [0, 0, 1], dist: 0, node: -1 }, damage: 1e6, dir: [0, 0, -1], impulse: 3, weapon: 'env', distance: 0 }); },
    /** jump to wave n; n = 0 stops the director (empty sandbox) */ wave(n: number) { if (ctx.phase !== 'playing') game.start(); game.director.reset(); if (n > 0) { game.director.frozen = false; game.director.startWave(n); } return n; },
    give(what: 'all' | WeaponId = 'all') { for (const w of what === 'all' ? (['shotgun', 'smg', 'rifle'] as const) : [what]) ctx.weapons.give(w); ctx.weapons.addAmmo('all'); ctx.weapons.grenades = 4; },
    power(k: PowerupKind) { game.items.drop(k, [...ctx.player.pos]); },
    /** stop sim time; rendering, look and teleport still work */ freeze(b = true) { game.debugScale = b ? 0 : 1; return b; }, timescale(x: number) { game.debugScale = x; },
    /** deterministic: stops rAF driving and runs n frames now. resume() hands control back */ step(n = 1, dt = 1 / 60) { loop.manual = true; const dev = input.devices; input.devices = false; for (let i = 0; i < n; i++) loop.frame(dt); input.devices = dev; return ctx.time.t; },
    /** like step but yields to the GPU every `chunk` frames, for long runs */ async stepAsync(n: number, dt = 1 / 60, chunk = 20) { for (let i = 0; i < n; i += chunk) { api.step(Math.min(chunk, n - i), dt); await ctx.engine.device?.queue.onSubmittedWorkDone(); } return ctx.time.t; },
    resume() { loop.manual = false; }, press(a: Action, frames = 1) { presses.push({ a, left: frames, first: true }); },
    bot(on: boolean | keyof typeof SKILLS | BotSkill = true) { bot = on === false ? null : createBot(ctx, game, on === true ? SKILLS.good : typeof on === 'string' ? SKILLS[on] : on); return !!bot; },
    /** frame-time statistics over the last `sec` seconds of real rAF frames */ perf(sec = 10) { const now = last, a: number[] = []; for (let i = Math.max(0, head - N); i < head; i++) if (now - at[i % N] < sec * 1000) a.push(ft[i % N]); a.sort((x, y) => x - y); const q = (f: number) => +(a[Math.min(a.length - 1, Math.floor(f * a.length))] ?? 0).toFixed(2), avg = a.reduce((x, y) => x + y, 0) / (a.length || 1), s = ctx.engine.stats; return { frames: a.length, avg: +avg.toFixed(2), fps: +(1000 / (avg || 1)).toFixed(1), p50: q(0.5), p95: q(0.95), p99: q(0.99), max: q(1), over20ms: a.filter(x => x > 20).length, cpuMs: s?.cpuMs, gpuMs: s?.gpuMs, passes: { ...s?.passes }, render: s && `${s.renderW}x${s.renderH}→${s.outW}x${s.outH}`, draws: s?.draws, tris: s?.tris, zombies: ctx.zombies.alive() }; },
    state() { return { phase: ctx.phase, wave: game.director.wave, state: game.director.state, remaining: game.director.remaining, living: game.director.living, score: ctx.stats.score, mult: game.scoring.mult, hp: ctx.player.hp, pos: ctx.player.pos, weapon: ctx.weapons.current, ...ctx.weapons.ammo(), stats: { ...ctx.stats } }; },
  };
  (globalThis as any).__game = api; return api;
}
export type DebugApi = ReturnType<typeof installDebug>;
