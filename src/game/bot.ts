// Autoplay: navigates, aims with a damped human-ish hand, shoots, reloads, kites, collects. Drives the game only through InputState.
import type { GameContext, InputState, Vec3, WeaponId } from '../contracts.ts';
import { clamp, damp, v3 } from '../engine/math.ts';
import { buildNav, playerLinks, type GameNav } from '../physics/nav.ts';
import type { Game } from './game.ts';
import { MOVE } from './player.ts';

export interface BotSkill { /** spring stiffness of the hand */ aim: number; /** seconds before engaging a new target */ react: number; /** probability of going for the head */ head: number; /** aim jitter, degrees */ noise: number; /** max turn rate rad/s */ turn: number; /** collects power-ups, keeps distance */ smart: number; /** degrees off target at which it still pulls the trigger */ slop: number; /** m: notices zombies behind it closer than this */ aware: number; }
export const SKILLS: Record<'novice' | 'average' | 'good' | 'pro', BotSkill> = { novice: { aim: 7, react: 0.55, head: 0.12, noise: 4.2, turn: 4, smart: 0.25, slop: 6, aware: 1.6 }, average: { aim: 10, react: 0.36, head: 0.3, noise: 2.5, turn: 6, smart: 0.55, slop: 3.4, aware: 2.6 }, good: { aim: 14, react: 0.25, head: 0.55, noise: 1.3, turn: 8, smart: 0.85, slop: 1.7, aware: 4 }, pro: { aim: 19, react: 0.15, head: 0.85, noise: 0.5, turn: 11, smart: 1, slop: 0.5, aware: 6 } };
const HEAD_Y = { walker: 1.56, runner: 1.5, brute: 1.8, crawler: 0.4, screamer: 1.56, burning: 1.55 }, CHEST_Y = { walker: 1.15, runner: 1.1, brute: 1.3, crawler: 0.3, screamer: 1.15, burning: 1.15 };
const PATROL: Vec3[] = [[-5.4, 0, 2], [5.4, 0, 10], [-5.4, 0, -9], [5.4, 0, -14], [-5.2, 0, 22], [5.4, 0, 24], [1.7, 0, 12]];

export function createBot(ctx: GameContext, game: Game, skill: BotSkill = SKILLS.good) {
  const dry = new Set<WeaponId>(); let nav: GameNav | null = null, tid = -1, tT = 0, wantHead = false, jx = 0, jy = 0, jT = 0, clickT = 0, goal: Vec3 | null = null, goalT = 0, strafe = 1, strafeT = 0, vyaw = 0, vpitch = 0, scanT = 0, meleeT = 0, nadeT = 6, stuckT = 0, lastPos: Vec3 = [0, 0, 0], swT = 0, runT = 0; const px = MOVE.sens;
  const rnd = () => ctx.rng() * 2 - 1, free = (p: Vec3, dx: number, dz: number, d: number) => { const h = ctx.physics.raycast([p[0], p[1] + 0.7, p[2]], [dx, 0, dz], d); return h ? h.dist : d; };
  return { skill, tick(s: InputState) {
    if (ctx.phase !== 'playing') return; const dt = ctx.time.dt || 1 / 60, P = ctx.player, eye = P.eye, pos = P.pos; s.locked = true; s.move = [0, 0]; s.look = [0, 0]; s.fire = s.firePressed = s.aim = s.reload = s.melee = s.grenade = s.jump = s.sprint = s.crouch = false; s.weaponSlot = 0; s.pause = false;
    if (!nav) { const g = (ctx.nav as GameNav).gridInfo; if (g) nav = buildNav(playerLinks(g)); }
    const zs = ctx.zombies.positions().filter(z => z.hp > 0), fwd: Vec3 = [-Math.sin(P.yaw) * Math.cos(P.pitch), Math.sin(P.pitch), -Math.cos(P.yaw) * Math.cos(P.pitch)];
    // ── target choice
    tT += dt; scanT -= dt; let cur = zs.find(z => z.id === tid); if (scanT <= 0 || !cur) { scanT = 0.15; let best = null as typeof cur | null, bs = 1e9; for (const z of zs) { const c: Vec3 = [z.pos[0], z.pos[1] + CHEST_Y[z.kind], z.pos[2]], d = v3.dist(c, eye); if (d > 45 || !(ctx.physics.lineOfSight(eye, c) || ctx.physics.lineOfSight(eye, [c[0], z.pos[1] + HEAD_Y[z.kind], c[2]]))) continue; const cs = v3.dot(v3.norm(v3.sub(c, eye)), fwd); const sc = d * (1.4 - 0.4 * cs) - (z.id === tid ? 2.5 : 0) - (z.kind === 'screamer' ? 3 : 0); if (sc < bs) { bs = sc; best = z; } } if ((best?.id ?? -1) !== tid) { tid = best?.id ?? -1; tT = 0; wantHead = ctx.rng() < skill.head; } cur = best ?? undefined; }
    const near0 = zs.filter(z => { const dx = z.pos[0] - pos[0], dz = z.pos[2] - pos[2], l = Math.hypot(dx, dz); return l < skill.aware || (dx * fwd[0] + dz * fwd[2]) / (l || 1) > 0.35; });
    let nearest = 99, crowd = 0; for (const z of near0) { const d = Math.hypot(z.pos[0] - pos[0], z.pos[2] - pos[2]) + Math.abs(z.pos[1] - pos[1]) * 1.5; if (d < nearest) nearest = d; if (d < 5) crowd++; }
    const W = ctx.weapons, am = W.ammo(), auto = W.current === 'smg' || W.current === 'rifle';
    // ── weapon management
    swT -= dt; if (swT <= 0) { swT = 0.7; const order: WeaponId[] = nearest < 6 ? ['shotgun', 'rifle', 'smg', 'pistol'] : ['rifle', 'smg', 'shotgun', 'pistol']; if (am.mag + am.reserve === 0 || ctx.rng() < 0.15 * skill.smart) { const slots: WeaponId[] = ['pistol', 'shotgun', 'smg', 'rifle']; const cand = order.filter(w => W.owned.includes(w) && (w !== W.current || am.mag + am.reserve > 0) && !dry.has(w)); if (am.mag + am.reserve === 0) dry.add(W.current); const w = cand.find(x => !dry.has(x)) ?? 'pistol'; if (w !== W.current) s.weaponSlot = slots.indexOf(w) + 1; } }
    if (am.mag + am.reserve > am.magSize) dry.delete(W.current); if (am.mag === 0 || (am.mag < am.magSize * 0.45 && nearest > 9)) s.reload = am.reserve > 0;
    // ── aim
    let ty = P.yaw, tp = 0; jT -= dt; if (jT <= 0) { jT = 0.12 + ctx.rng() * 0.2; jx = rnd() * skill.noise * 0.01745; jy = rnd() * skill.noise * 0.01745; }
    if (cur && tT > skill.react * 0.5) { const c: Vec3 = [cur.pos[0], cur.pos[1] + (wantHead ? HEAD_Y : CHEST_Y)[cur.kind], cur.pos[2]], d = v3.sub(c, eye), l = v3.len(d); ty = Math.atan2(-d[0], -d[2]) + jx; tp = Math.asin(clamp(d[1] / l, -1, 1)) + jy; s.aim = l > 7 && P.adsT !== undefined;
      clickT -= dt; if (tT > skill.react && am.mag > 0 && (W.current !== 'shotgun' || l < 14)) { const hit = ctx.zombies.raycast(eye, fwd, 60), off = Math.acos(clamp(v3.dot(v3.norm(d), fwd), -1, 1)); const on = hit ? !wantHead || hit.zone === 'head' || hit.zone === 'neck' || nearest < 3.5 || tT > skill.react + 0.9 : off < skill.slop * 0.01745;
        if (on && !(hit && ctx.physics.raycast(eye, fwd, hit.dist))) { if (auto) s.fire = true; else if (clickT <= 0) { s.fire = s.firePressed = true; clickT = (W.current === 'pistol' ? 0.2 : 0.35) + ctx.rng() * 0.12; } } } if (tT > 3.5) { wantHead = ctx.rng() < skill.head; tT = skill.react; } }
    meleeT -= dt; if (nearest < 1.5 && meleeT <= 0 && (am.mag === 0 || crowd > 2)) { s.melee = true; meleeT = 0.9; } nadeT -= dt; if (crowd >= 4 && nearest > 3 && W.grenades > 0 && nadeT <= 0 && skill.smart > 0.3) { s.grenade = true; nadeT = 8; }
    // ── movement: goal by priority, else kite/strafe
    goalT -= dt; if (goalT <= 0 || (goal && Math.hypot(goal[0] - pos[0], goal[2] - pos[2]) < 0.7)) { goalT = 3 + ctx.rng() * 3; goal = null; const near = (l: Vec3[], r: number) => l.filter(q => v3.dist(q, pos) < r).sort((a, b) => v3.dist(a, pos) - v3.dist(b, pos))[0]; const pick = ctx.rng() < skill.smart || nearest > 12; if (pick) goal = near(game.items.positions('powerup'), 22) ?? near(game.items.positions('weapon'), 60) ?? (P.hp < 55 ? near(game.items.positions('medkit'), 40) : undefined) ?? (dry.size || am.reserve < am.magSize ? near(game.items.positions('ammo'), 50) : undefined) ?? null; if (!goal && nearest > 11) goal = PATROL[Math.floor(ctx.rng() * PATROL.length)]; }
    let mx = 0, mz = 0; const threat = nearest < 5.5; if (goal && nav) { nav.setTarget(goal); nav.work(6000); const r = nav.sample(pos); if (r) { mx = r.dir[0]; mz = r.dir[1]; if (r.link?.kind === 'climb' && Math.hypot(r.link.from[0] - pos[0], r.link.from[2] - pos[2]) < 0.9) s.jump = P.grounded; } else goal = null; }
    if (threat || !goal) { strafeT -= dt; if (strafeT <= 0) { strafeT = 0.7 + ctx.rng() * 1.3; strafe = -strafe; } let bx = 0, bz = 0, bs = -1e9; if (threat) { for (let i = 0; i < 12; i++) { const a = i * Math.PI / 6, dx = Math.cos(a), dz = Math.sin(a), f = free(pos, dx, dz, 3); let sc = f * 0.9; for (const z of near0) { const qx = pos[0] + dx * Math.min(f, 2) - z.pos[0], qz = pos[2] + dz * Math.min(f, 2) - z.pos[2]; sc -= 3.2 / Math.max(0.35, Math.hypot(qx, qz)); } if (goal) sc += (mx * dx + mz * dz) * 1.2; sc += (P.vel[0] * dx + P.vel[2] * dz) * 0.12; if (!ctx.nav.walkable(pos[0] + dx, pos[2] + dz)) sc -= 1.5; if (sc > bs) { bs = sc; bx = dx; bz = dz; } } const k = 0.3 + 0.7 * skill.smart; mx = bx * k; mz = bz * k; } else if (cur) { mx = Math.cos(P.yaw) * strafe * 0.45; mz = -Math.sin(P.yaw) * strafe * 0.45; } }
    if (!cur && (mx || mz)) { ty = Math.atan2(-mx, -mz); tp = -0.03; }
    runT -= dt; if (runT < -2.6 && crowd > 2 && nearest < 2.3 && skill.smart > 0.5) runT = 1.1; const sprintAway = (nearest < 3 && am.mag === 0 && skill.smart > 0.3) || runT > 0 || (!cur && nearest > 9 && !!goal); s.sprint = sprintAway;
    if (sprintAway && nearest < 3 && (mx || mz)) { s.fire = s.firePressed = s.aim = false; ty = Math.atan2(-mx, -mz); s.sprint = true; }
    const fx = -Math.sin(P.yaw), fz = -Math.cos(P.yaw); s.move = [mx * -fz + mz * fx, mx * fx + mz * fz];
    // stuck → hop
    stuckT = v3.dist(pos, lastPos) < 0.4 * dt && Math.hypot(mx, mz) > 0.6 ? stuckT + dt : 0; lastPos = [...pos]; if (stuckT > 0.5) { s.jump = true; stuckT = 0; goalT = Math.min(goalT, 0.4); }
    // ── hand: critically-damped-ish spring on angular velocity, emitted as mouse counts
    let ey = ty - P.yaw; ey = Math.atan2(Math.sin(ey), Math.cos(ey)); const ep = tp - P.pitch, w = skill.aim; vyaw = damp(vyaw, clamp(ey * w, -skill.turn, skill.turn), w * 2.2, dt); vpitch = damp(vpitch, clamp(ep * w, -skill.turn, skill.turn), w * 2.2, dt);
    const sens = px * (ctx.settings.sensitivity || 1) * (1 - (1 - MOVE.adsSens) * P.adsT); s.look = [-vyaw * dt / sens, -vpitch * dt / sens * (ctx.settings.invertY ? -1 : 1)];
  } };
}
export type Bot = ReturnType<typeof createBot>;
