// Wave table + spawn director (pacing, spawn-point choice, hunt, stuck recovery).
import type { GameContext, SpawnPoint, Vec3, ZombieKind } from '../contracts.ts';
import { clamp, lerp } from '../engine/math.ts';
import type { GameNav } from '../physics/nav.ts';

export interface WaveSpec { n: number; title: string; sub: string; special?: 'rush' | 'blackout' | 'brutes' | 'fire'; count: number; maxAlive: number; speed: number; hp: number; damage: number; /** seconds between packs */ interval: number; pack: [number, number]; mix: Partial<Record<ZombieKind, number>>; /** guaranteed kinds */ must: ZombieKind[]; }
export const INTERMISSION = 8;
const RUNS: Partial<Record<ZombieKind, true>> = { runner: true, crawler: true, burning: true }; // already quick: their speed grows gently, the shamblers' a lot
const COUNT = [8, 11, 14, 17, 28, 19, 22, 25, 28, 24], ALIVE = [6, 8, 11, 13, 20, 16, 18, 20, 21, 18];
const TITLES: [string, string][] = [['PREMIER MÉTRO', 'They heard you come down'], ['VOYAGEURS PRESSÉS', 'Some of them run'], ['TRAFIC PERTURBÉ', 'Watch the floor'], ['ANNONCE SONORE', 'Silence the screamers'], ['HEURE DE POINTE', 'Rush hour'], ['OBJET ENCOMBRANT', 'Something heavy on the line'], ['TÊTE DE TRAIN', 'Fire walks'], ['RETARD INDÉTERMINÉ', 'They keep coming'], ['SERVICE MINIMUM', 'Hold the platform'], ['PANNE DE COURANT', 'Lights out'],
  ['DERNIÈRE CORRESPONDANCE', 'No way back'], ['VOIE OCCUPÉE', 'Everyone off'], ['CONTRÔLE DES TITRES', 'Tickets, please'], ['QUAI BONDÉ', 'Standing room only'], ['CONVOI EXCEPTIONNEL', 'Oversized load'], ['FERMETURE DÉFINITIVE', 'The gates are shut'], ['LIGNE ZÉRO', 'Off the map'], ['SANS RETOUR', 'One way'], ['TERMINUS', 'End of the line'], ['VOIE EN FEU', 'The tunnel burns']];
export function waveSpec(n: number): WaveSpec {
  const over = Math.max(0, n - 10), [title, sub] = n <= 20 ? TITLES[n - 1] : n % 5 === 0 ? TITLES[[4, 9, 14, 19][(n / 5 - 1) % 4]] : TITLES[10 + ((n * 7) % 9 === 4 ? 0 : (n * 7) % 9)];
  const s: WaveSpec = { n, title, sub, count: n <= 10 ? COUNT[n - 1] : Math.min(60, Math.round(26 + over * 2.2)), maxAlive: n <= 10 ? ALIVE[n - 1] : Math.min(26, 21 + Math.round(over * 0.5)), speed: Math.min(2, 1.08 + 0.075 * (n - 1)), hp: 1 + 0.06 * (n - 1) + 0.008 * (n - 1) ** 2, damage: Math.min(2.4, 0.72 + 0.085 * (n - 1)), interval: Math.max(0.55, 2.1 - 0.15 * (n - 1)), pack: n < 3 ? [1, 2] : n < 7 ? [1, 3] : [2, 4],
    mix: { walker: Math.max(0.3, 1 - n * 0.055), runner: n < 2 ? 0 : Math.min(0.8, 0.08 + n * 0.062), crawler: n < 3 ? 0 : 0.12, screamer: 0, burning: n < 7 ? 0 : 0.07 }, must: [] };
  if (n === 2) s.must.push('runner', 'runner'); if (n === 4) s.must.push('screamer', 'screamer'); else if (n > 5) for (let i = 0; i < Math.min(3, Math.floor(n / 5)); i++) s.must.push('screamer');
  if (n === 6) s.must.push('brute'); else if (n >= 8 && n % 2 === 0) for (let i = 0; i < Math.min(3, 1 + Math.floor((n - 8) / 6)); i++) s.must.push('brute');
  if (n % 5 === 0) { const k = (['rush', 'blackout', 'brutes', 'fire'] as const)[(n / 5 - 1) % 4]; s.special = k;
    if (k === 'rush') { s.mix = { runner: 0.85, walker: 0.15 }; s.hp *= 0.6; s.count = Math.round(28 + over * 2); s.maxAlive = Math.min(26, 20 + over / 5); s.interval = 0.7; s.pack = [3, 5]; s.must = []; }
    if (k === 'blackout') { s.mix = { walker: 0.6, crawler: 0.3, runner: 0.1 }; s.speed *= 0.86; s.interval = 1.3; s.must = ['screamer', 'screamer']; }
    if (k === 'brutes') { s.mix = { walker: 0.7, runner: 0.3 }; s.count = Math.round(20 + over); s.maxAlive = 14; s.must = Array(4 + Math.floor(over / 10) * 2).fill('brute'); }
    if (k === 'fire') { s.mix = { burning: 0.7, runner: 0.3 }; s.interval = 0.8; } }
  return s;
}

export interface Director {
  wave: number; spec: WaveSpec; state: 'idle' | 'intermission' | 'active'; timer: number; living: number; readonly remaining: number; frozen: boolean; stress: number;
  begin(): void; startWave(n: number): void; reset(): void; update(dt: number): void; hurt(damage: number): void; killed(id: number): boolean /* true = that was the last one */; spawnKind(kind: ZombieKind, near?: boolean): number; scream(): void;
  /** nearest living zombie along the path (m) */ threat: number;
}
export function createDirector(ctx: GameContext, cb: { onWaveStart(s: WaveSpec): void; onClear(s: WaveSpec): void; onIntermission(next: number, sec: number): void }): Director {
  const nav = () => ctx.nav as GameNav; let queue: ZombieKind[] = [], packT = 0, activeT = 0, relaxT = 0, peakT = 0, scanT = 0, flickT = 0, emptyT = 0, huntLvl = 0; const used = new Map<string, number>(), track = new Map<number, { at: Vec3; t: number; lost: number; kind: ZombieKind }>(); let clock = 0, frontload = 0, opener = 0;
  const feet = new Map<string, Vec3>(), foot = (s: SpawnPoint): Vec3 => { let f = feet.get(s.id); if (!f) { const g = ctx.physics.groundHeight(s.pos[0], s.pos[2], s.pos[1] + 0.3); f = [s.pos[0], g ?? s.pos[1], s.pos[2]]; feet.set(s.id, f); } return f; }; // ceiling holes: path from where they land
  // "train" spawns sit under the wreck: only usable if a prone body can really crawl out from there
  const exits = new Map<string, boolean>(), canExit = (s: SpawnPoint): boolean => { let ok = exits.get(s.id); if (ok === undefined) { let p = foot(s), i = 0; for (; i < 260; i++) { const r = nav().sample(p); if (!r) break; p = ctx.physics.moveCapsule(p, 0.27, 0.6, [r.dir[0] * 0.05, -0.05, r.dir[1] * 0.05], 0.42).pos; } ok = Math.hypot(p[0] - s.pos[0], p[2] - s.pos[2]) > 2.5 || i < 5; exits.set(s.id, ok); } return ok; };
  const pathDist = (p: Vec3): number => { const n = nav(); if (n.pathDist) return n.pathDist(p); const s = n.sample(p); return s ? s.dist : Infinity; };
  const seen = (p: Vec3): boolean => { const e = ctx.player.eye, dx = p[0] - e[0], dz = p[2] - e[2], l = Math.hypot(dx, dz) || 1, f = (-Math.sin(ctx.player.yaw) * dx - Math.cos(ctx.player.yaw) * dz) / l; return f > 0.45 && (ctx.physics.lineOfSight(e, [p[0], p[1] + 1.4, p[2]]) || ctx.physics.lineOfSight(e, [p[0], p[1] + 0.5, p[2]])); };
  const pick = (kind: ZombieKind, near: boolean): SpawnPoint | null => {
    const pp = ctx.player.pos, zones = new Map<string, number>(), spawns = ctx.level.spawns; for (const z of ctx.zombies.positions()) { let b = '', bd = 1e9; for (const s of spawns) { const d = (s.pos[0] - z.pos[0]) ** 2 + (s.pos[2] - z.pos[2]) ** 2; if (d < bd) { bd = d; b = s.zone; } } zones.set(b, (zones.get(b) ?? 0) + 1); }
    let total = 0; const w: number[] = []; const ideal = near ? 13 : 19;
    for (const s of spawns) { let v = 0; const d = Math.hypot(s.pos[0] - pp[0], s.pos[2] - pp[2]), pd = pathDist(foot(s));
      if (d > 6.5 && pd < 90) { const vis = seen(s.pos), entr = s.kind === 'climb' || s.kind === 'window' || s.kind === 'tunnel'; if (!vis || d >= 12) {
          v = Math.exp(-(((pd - ideal) / (near ? 7 : 14)) ** 2)) + 0.03; if (vis) v *= entr ? 0.8 : 0.12; else v *= 1.15; if (near && s.kind === 'tunnel') v *= 1.5;
          v /= 1 + 0.7 * (zones.get(s.zone) ?? 0); const u = clock - (used.get(s.id) ?? -99); if (u < 6) v *= 0.05 + u / 6 * 0.6;
          if (kind === 'brute' && (s.kind === 'climb' || s.kind === 'window')) v = 0; if (s.kind === 'train') v *= kind === 'crawler' && canExit(s) ? 3 : 0; /* under the wreck: 1 m of headroom */ if (kind === 'crawler' && s.kind === 'climb') v *= 0.3; if (kind === 'runner' && s.kind === 'corridor') v *= 1.4;
          const f = (-Math.sin(ctx.player.yaw) * (s.pos[0] - pp[0]) - Math.cos(ctx.player.yaw) * (s.pos[2] - pp[2])) / (d || 1); if (f < 0 && ctx.stats.wave > 2) v *= 1.35; } } // flanks once the basics are learnt
      if (opener > 0) v = d > 7.5 && d < 24 && pd < 60 && seen(s.pos) ? Math.exp(-(((d - 11) / 5) ** 2)) : v * 0.02; // the first two climb out right in front of you
      w.push(v); total += v; }
    if (total <= 0) { let b: SpawnPoint | null = null, bd = 0; for (const s of spawns) { const d = Math.hypot(s.pos[0] - pp[0], s.pos[2] - pp[2]); if (d > bd && pathDist(foot(s)) < Infinity) { bd = d; b = s; } } return b ?? spawns[0] ?? null; }
    let r = ctx.rng() * total; for (let i = 0; i < spawns.length; i++) if ((r -= w[i]) <= 0) return spawns[i]; return spawns[spawns.length - 1]; };
  const place = (kind: ZombieKind, sp: SpawnPoint | null, k = 0): number => { if (!sp) return -1; used.set(sp.id, clock); const s = D.spec, j = 0.35 + k * 0.3; let at: SpawnPoint | Vec3 = sp; if (k > 0) { const a = ctx.rng() * 6.28, x = sp.pos[0] + Math.cos(a) * j, z = sp.pos[2] + Math.sin(a) * j; if (s.n && ctx.nav.walkable(x, z) && Math.abs(ctx.nav.height(x, z) - sp.pos[1]) < 0.4) at = { ...sp, pos: [x, sp.pos[1], z] }; }
    const id = ctx.zombies.spawn(kind, at, { health: s.hp * (kind === 'brute' ? 0.9 + 0.1 * s.n / 6 : 1), speed: (RUNS[kind] ? Math.min(1.22, 0.86 + 0.028 * (s.n - 1)) : s.speed) * (0.92 + ctx.rng() * 0.16), damage: s.damage }); if (id >= 0) { D.living++; track.set(id, { at: [0, -99, 0], t: 0, lost: 0, kind }); } return id; };
  const D: Director = {
    wave: 0, spec: waveSpec(1), state: 'idle', timer: 0, living: 0, frozen: false, stress: 0, threat: Infinity, get remaining() { return queue.length + D.living; },
    reset() { queue = []; D.living = 0; D.state = 'idle'; D.wave = 0; D.stress = 0; track.clear(); used.clear(); ctx.zombies.clear(); ctx.zombies.setSpeedScale?.(1); huntLvl = 0; },
    begin() { D.reset(); D.state = 'intermission'; D.timer = 0.7; D.spec = waveSpec(1); },
    startWave(n) {
      D.wave = n; const s = (D.spec = waveSpec(n)); ctx.stats.wave = n; queue = []; const kinds = Object.entries(s.mix).filter(([, v]) => v! > 0) as [ZombieKind, number][], tw = kinds.reduce((a, [, v]) => a + v, 0);
      for (let i = 0; i < s.count - s.must.length; i++) { let r = ctx.rng() * tw, k = kinds[0][0]; for (const [kk, v] of kinds) if ((r -= v) <= 0) { k = kk; break; } queue.push(k); }
      s.must.forEach((k, i) => { const f = k === 'brute' ? 0.35 + 0.5 * i / Math.max(1, s.must.length) : 0.2 + 0.6 * ctx.rng(); queue.splice(Math.floor(f * queue.length), 0, k); });
      D.state = 'active'; packT = 0; activeT = 0; relaxT = peakT = 0; D.stress = 0; emptyT = 0; flickT = 0; huntLvl = 0; opener = n === 1 ? 2 : 0; frontload = n === 1 ? 5 : Math.min(8, 3 + n); ctx.zombies.setSpeedScale?.(1);
      ctx.events.emit('waveStart', { wave: n, count: s.count, title: s.title, special: s.special }); if (s.special !== 'blackout') ctx.events.emit('lightsFlicker', { strength: 0.5, seconds: 0.9 }); cb.onWaveStart(s); },
    hurt(d) { D.stress += d / 45; }, killed(id) { if (track.delete(id)) D.living = Math.max(0, D.living - 1); return D.state === 'active' && queue.length === 0 && D.living === 0; },
    spawnKind(kind, near = false) { return place(kind, pick(kind, near)); },
    scream() { if (D.state !== 'active') return; ctx.events.emit('lightsFlicker', { strength: 0.7, seconds: 0.7 }); for (let i = 0; i < 3 && queue.length && D.living < D.spec.maxAlive + 3; i++) D.spawnKind(queue.shift()!, true); },
    update(dt) {
      clock += dt; if (D.frozen || D.state === 'idle') return;
      if (D.state === 'intermission') { D.timer -= dt; if (D.timer <= 0) D.startWave(D.wave + 1); return; }
      const s = D.spec; activeT += dt; D.stress = Math.max(0, D.stress - dt * 0.14);
      if (s.special === 'blackout' && (flickT -= dt) <= 0) { flickT = 5; ctx.events.emit('lightsFlicker', { strength: 1, seconds: 5.3 }); }
      // ── threat scan, stuck recovery
      if ((scanT -= dt) <= 0) { scanT = 0.25; let nearN = 0; D.threat = Infinity; const pos = ctx.zombies.positions(); const live = new Set<number>();
        for (const z of pos) { live.add(z.id); const pd = pathDist(z.pos); if (pd < D.threat) D.threat = pd; if (pd < 4.5) nearN++; const t = track.get(z.id); if (!t) continue; if (pd < 2.5 || Math.hypot(z.pos[0] - t.at[0], z.pos[1] - t.at[1], z.pos[2] - t.at[2]) > 0.8) { t.at = [z.pos[0], z.pos[1], z.pos[2]]; t.t = 0; continue; } // wedged somewhere: put it back in the queue
            if ((t.t += 0.25) > 9 && ctx.zombies.remove && (!seen(z.pos) || t.t > 25)) { ctx.zombies.remove(z.id); track.delete(z.id); D.living--; queue.push(z.kind); live.delete(z.id); } }
        for (const id of [...track.keys()]) if (!live.has(id)) { const t = track.get(id)!; if ((t.lost += 0.25) > 20) { track.delete(id); D.living = Math.max(0, D.living - 1); } } // lost without a kill event
        D.stress += nearN * 0.03; }
      // ── build / peak / relax
      if (relaxT > 0) relaxT -= dt; else if (D.stress > 1 && s.special !== 'rush') { peakT += dt; if (peakT > 2.5) { peakT = 0; relaxT = lerp(5, 2.5, clamp(s.n / 12, 0, 1)); } } else peakT = 0;
      packT -= dt * (relaxT > 0 ? 0.3 : D.living < s.maxAlive * 0.4 ? 3 : 1);
      if (queue.length && packT <= 0 && D.living < Math.floor(s.maxAlive)) { const near = frontload > 0, n = Math.min(queue.length, Math.floor(s.maxAlive) - D.living, s.pack[0] + Math.floor(ctx.rng() * (s.pack[1] - s.pack[0] + 1))), sp = pick(queue[0], near); opener--; for (let i = 0; i < n; i++) { const k = queue.shift()!; if (k === 'brute' && i) { queue.unshift(k); break; } place(k, k === 'brute' ? pick('brute', false) : sp, i); } frontload -= n; packT = near ? 0.5 : s.interval * (0.7 + ctx.rng() * 0.6) * (0.6 + n * 0.3); }
      // ── endgame: stragglers hunt
      if (!queue.length && D.living > 0) { emptyT += dt; const l = D.living <= 3 && emptyT > 4 ? (D.living === 1 && emptyT > 9 ? 2 : 1) : 0; if (l !== huntLvl) { huntLvl = l; ctx.zombies.setSpeedScale?.([1, 1.35, 1.8][l]); } } else emptyT = 0;
      if (!queue.length && D.living <= 0) { D.state = 'intermission'; D.timer = INTERMISSION; track.clear(); ctx.zombies.setSpeedScale?.(1); if (s.special === 'blackout') ctx.events.emit('lightsFlicker', { strength: 0.4, seconds: 1.5 }); cb.onClear(s); cb.onIntermission(D.wave + 1, INTERMISSION); }
    },
  };
  return D;
}
