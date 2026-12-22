// The run: phases, time scale, wiring of player/director/scoring/items, menu camera, results.
import type { GameActions, GameContext, GamePhase, GameSettings, Vec3 } from '../contracts.ts';
import { clamp, damp, lerp, quat, smooth, v3 } from '../engine/math.ts';
import type { InputController } from './input.ts';
import { createItems, type Items, type Marker } from './items.ts';
import { fetchBoard, rankOf, submit, type Board, type BoardEntry } from './leaderboard.ts';
import { createPlayer, type PlayerController } from './player.ts';
import { createPower } from './power.ts';
import { createScoring, type Scoring } from './scoring.ts';
import { createDirector, INTERMISSION, type Director } from './waves.ts';

export interface Game extends GameActions {
  update(realDt: number): void; init(): Promise<void>; toMenu(): void; board(b: Board): Promise<BoardEntry[]>;
  /** things worth pointing at on the HUD (weapon drops, power-ups) */ markers(): Marker[];
  readonly input: InputController; readonly player: PlayerController; readonly director: Director; readonly scoring: Scoring; readonly items: Items; /** debug multiplier on top of slow-mo */ debugScale: number; slowmo(scale: number, seconds: number): void;
}
const SLOW_CD = 9, DYING = 2.9;
export function createGame(ctx: GameContext, parts: { input: InputController; saveSettings(): void }): Game {
  const { input } = parts, E = ctx.events; ctx.time ??= { t: 0, dt: 0, realDt: 0, scale: 1, frame: 0 };
  let slow = { scale: 1, left: 0, total: 0 }, slowCd = 0, dieT = 0, shotI = 0, shotT = 0, glitch = 0, submitted: Promise<{ rank: number; board: BoardEntry[] }> | null = null, grace = 0, interTick = 0, ready = false;
  const player = createPlayer(ctx, { onHurt(d, from) { score.hurt(d, from); director.hurt(d); glitch = Math.min(1, glitch + 0.25 + d / 60); }, onDeath() { setPhase('dying'); dieT = 0; game.slowmo(0.3, DYING); items.endPowerups(); } });
  const score = createScoring(ctx, () => player.inCar()), items = createItems(ctx, score, n => player.heal(n));
  const director = createDirector(ctx, {
    onWaveStart(s) { score.wave = { shots: 0, hits: 0, hurt: 0, kills: 0 }; grace = 3; score.refresh(); items.waveStarted(s.n); },
    onClear(s) { const w = score.wave, acc = w.shots ? Math.min(1, w.hits / w.shots) : 0; const bonus = score.add(Math.round((250 + 150 * s.n) * (0.5 + acc) * (s.special ? 2 : 1)), `VAGUE ${s.n}`, 2); E.emit('waveClear', { wave: s.n, bonus, accuracy: acc }); if (!w.hurt) score.reward('flawless'); if (acc >= 0.8 && w.shots >= 8) score.reward('punctual'); score.refresh(); items.waveCleared(s.n); },
    onIntermission(nextWave, seconds) { interTick = 0; E.emit('intermission', { seconds, nextWave }); } });
  const power = createPower(ctx);
  ctx.hurtPlayer = (d, dir, from) => player.hurt(d, dir, from);
  score.onMulti = n => { if ((n === 4 || n === 8) && slowCd <= 0) game.slowmo(0.35, 0.45); };
  E.on('zombieKill', e => { const last = director.killed(e.id); if (!score.flat) items.kill(e.pos); director.stress += 0.02; if (last && ctx.phase === 'playing') { if (!score.flat) score.reward('terminus', e.pos); game.slowmo(0.3, 0.55); } });
  E.on('zombieVoice', e => { if (e.voice === 'scream') director.scream(); });
  E.on('explosion', e => { items.blast(e.pos, e.radius); const p: Vec3 = [ctx.player.pos[0], ctx.player.pos[1] + 0.9, ctx.player.pos[2]], d = v3.dist(p, e.pos), R = e.radius * 0.85; if (d < R && ctx.physics.lineOfSight(e.pos, p)) player.hurt(lerp(45, 6, d / R), v3.norm(v3.sub(p, e.pos)), -1); });
  input.onLockLost = () => { if (ctx.phase === 'playing') game.pause(); };

  const setPhase = (phase: GamePhase) => { const prev = ctx.phase; if (prev === phase) return; ctx.phase = phase; E.emit('phase', { phase, prev }); };
  const toResults = () => { setPhase('results'); input.exitLock(); submitted = null; shotT = 0; director.state = 'idle'; ctx.zombies.clear(); nextShot(); E.emit('results', { stats: { ...ctx.stats }, rank: rankOf(ctx.stats.score) }); };
  const nextShot = () => { const n = ctx.level?.shots?.length ?? 0; if (n) shotI = (shotI + 1) % n; shotT = 0; };
  const spawnAt = () => ctx.level?.playerSpawn ?? { pos: [-5.4, 0, 6] as Vec3, yaw: -0.6 };
  function menuCamera(dt: number) { // slow bodycam drift over the beauty shots
    const S = ctx.level?.shots; if (!S?.length) return; shotT += dt; const DUR = 14; if (shotT > DUR) nextShot(); const s = S[shotI % S.length], c = ctx.engine.camera, t = shotT, u = clamp(t / DUR, 0, 1) - 0.5, f: Vec3 = [-Math.sin(s.yaw), 0, -Math.cos(s.yaw)], r: Vec3 = [-f[2], 0, f[0]];
    c.pos = [s.pos[0] + f[0] * u * 0.5 + r[0] * u * 0.35, s.pos[1] + Math.sin(t * 0.9) * 0.008, s.pos[2] + f[2] * u * 0.5 + r[2] * u * 0.35]; c.quat = quat.yawPitch(s.yaw - u * 0.05 + Math.sin(t * 0.37) * 0.006, s.pitch + Math.sin(t * 0.53) * 0.005, Math.sin(t * 0.29) * 0.006); c.fovY = s.fov ? (s.fov > 6.3 ? s.fov * Math.PI / 180 : s.fov) : 1.2; }

  const game: Game = {
    input, player, director, scoring: score, items, debugScale: 1, markers: () => items.markers(),
    async init() { await items.init(); await fetchBoard(); this.applySettings(ctx.settings); const s = spawnAt(); player.reset(s.pos, s.yaw); ctx.nav.setTarget(ctx.player.pos); ready = true; },
    toMenu() { power.reset(); director.reset(); items.endPowerups(); shotI = -1; nextShot(); input.exitLock(); setPhase('menu'); },
    start() { if (!ready) return; const s = spawnAt(); power.reset(); score.reset(); ctx.weapons.reset(); items.reset(); player.reset(s.pos, s.yaw); ctx.engine.clearDynamicDecals?.(); slow = { scale: 1, left: 0, total: 0 }; slowCd = 0; glitch = 0; submitted = null; ctx.nav.setTarget(ctx.player.pos); setPhase('playing'); director.begin(); input.requestLock(); void fetchBoard(); },
    restart() { this.start(); },
    pause() { if (ctx.phase === 'playing') { setPhase('paused'); input.exitLock(); } }, resume() { if (ctx.phase === 'paused') { setPhase('playing'); input.requestLock(); } }, quitToMenu() { this.toMenu(); }, requestLock() { input.requestLock(); },
    submitScore(name) { return (submitted ??= submit(name, ctx.stats)); }, leaderboard: () => fetchBoard('all'), board: b => fetchBoard(b),
    applySettings(s: Partial<GameSettings>) { const S = ctx.settings; Object.assign(S, s); const e = ctx.engine; if (e) { if (e.quality !== S.quality) e.setQuality(S.quality); if (e.renderScale !== S.renderScale) { e.renderScale = S.renderScale; e.resize(); } if (e.post) { e.post.bodycam = S.bodycam; e.post.hdrOutput = S.hdr; } } parts.saveSettings(); },
    slowmo(scale, seconds) { slow = { scale, left: seconds, total: seconds }; slowCd = SLOW_CD; E.emit('slowmo', { scale, seconds }); },
    update(realDt) {
      const T = ctx.time, ph = ctx.phase; T.frame++; T.realDt = realDt; const sim = Math.min(realDt, 0.05);
      // ── slow-mo envelope runs on wall time: 60 ms in, hold, 350 ms out
      let k = 1; if (slow.left > -0.35) { slow.left -= realDt; const age = slow.total - slow.left; k = slow.left > 0 ? lerp(1, slow.scale, smooth(0, 0.06, age)) : lerp(slow.scale, 1, smooth(0, 0.35, -slow.left)); } slowCd -= realDt;
      const running = ph === 'playing' || ph === 'dying'; T.scale = running ? k * this.debugScale : ph === 'paused' ? 0 : this.debugScale; T.dt = sim * T.scale; T.t += T.dt; const dt = T.dt, post = ctx.engine?.post;
      if (ph === 'playing' && ctx.input.pause) { this.pause(); T.dt = 0; return; }
      power.update(dt);
      if (running) {
        player.update(dt); ctx.nav.setTarget(ctx.player.pos);
        if (ph === 'playing') { ctx.stats.timeSec += dt; director.update(dt);
          // the combo clock only runs at full speed when there is something to shoot
          grace -= dt; const decay = director.state !== 'active' || director.frozen ? 0 : grace > 0 || director.threat > 20 ? 0.12 : director.threat > 11 ? 0.45 : 1; score.update(dt, decay);
          if (director.state === 'intermission' && director.wave > 0 && (interTick += dt) >= 1) { interTick -= 1; E.emit('intermission', { seconds: Math.max(0, Math.ceil(director.timer)), nextWave: director.wave + 1 }); } }
        if (ctx.weapons.current === 'pistol' && ctx.weapons.ammo().reserve < 45) ctx.weapons.addAmmo('pistol', 60); // never stuck
        items.update(dt); if (ph === 'dying' && (dieT += realDt) > DYING) toResults();
      } else if (ready && ctx.engine && ph !== 'paused') menuCamera(realDt); // paused keeps the last gameplay frame, blurred
      if (post) { const P = ctx.player, low = 1 - clamp(P.hp / P.maxHp, 0, 1), hurt = Math.max(0, 1 - player.sinceHurt * 1.6); glitch = damp(glitch, 0, 3.2, realDt); const inRun = running || ph === 'paused';
        post.damage = damp(post.damage, inRun ? clamp(low * low * 0.9 + hurt * 0.45 + (P.alive ? 0 : 0.5), 0, 1) : 0, 9, realDt); post.glitch = inRun ? clamp(glitch + (P.alive ? 0 : 0.35), 0, 1) : 0; post.slowmo = damp(post.slowmo, running ? 1 - k : 0, 14, realDt); post.focusBlur = damp(post.focusBlur, ph === 'paused' ? 0.8 : ph === 'results' ? 0.7 : ph === 'menu' ? 0.12 : 0, 8, realDt); }
    },
  };
  return game;
}
export { INTERMISSION };
