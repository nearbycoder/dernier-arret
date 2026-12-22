// First-person body: movement, mantle, health. Writes ctx.player; the camera itself belongs to weapons.
import type { GameContext, PlayerState, Vec3 } from '../contracts.ts';
import { clamp, damp, smooth } from '../engine/math.ts';
import type { GamePhysics } from '../physics/index.ts';

export const MOVE = {
  walk: 3.7, sprint: 5.7, crouch: 1.9, ads: 0.62, back: 0.8, strafe: 0.92, water: 0.86,
  accel: 11, decel: 13, air: 2.2, gravity: 15.5, jump: 4.35, radius: 0.3, stand: 1.76, crouchH: 1.12, eyeStand: 1.64, eyeCrouch: 1.02, step: 0.38,
  mantleMin: 0.4, mantleMax: 1.45, sens: 0.0021, adsSens: 0.62,
};
export const HEALTH = { max: 100, regenDelay: 4.2, regenRate: 24, iframes: 0.36, lowHp: 25, maxHit: 45 };

export interface PlayerController {
  update(dt: number): void; reset(pos: Vec3, yaw: number): void; hurt(damage: number, dir: Vec3, from: number): void; heal(n: number): void; teleport(p: Vec3, yaw?: number, pitch?: number): void;
  god: boolean; sinceHurt: number; /** seconds with hp under lowHp */ inCar(): boolean;
}
export function createPlayer(ctx: GameContext, cb: { onHurt(damage: number, from: number): void; onDeath(): void }): PlayerController {
  const p: PlayerState = ctx.player; let vy = 0, stepSmooth = 0, eyeH = MOVE.eyeStand, stride = 0, foot: 0 | 1 = 0, airT = 0, fallV = 0, iframe = 0, wallT = 0, deadT = 0, regenAcc = 0; let coyote = 0, jumpBuf = 0; const safe: Vec3 = [...p.pos];
  let mantle: { from: Vec3; to: Vec3; t: number; dur: number } | null = null; const phys = () => ctx.physics as GamePhysics;
  const surface = (): PlayerState['surface'] => { for (const w of ctx.level?.water ?? []) if (p.pos[1] < w.y - 0.02 && p.pos[0] >= w.min[0] && p.pos[0] <= w.max[0] && p.pos[2] >= w.min[1] && p.pos[2] <= w.max[1]) return 'water'; return p.surface; };
  const tryMantle = (wx: number, wz: number): boolean => {
    const f = phys(), P = p.pos; for (const reach of [0.5, 0.68]) { const x = P[0] + wx * reach, z = P[2] + wz * reach, top = f.groundHeight(x, z, P[1] + MOVE.mantleMax + 0.08); if (top === null) continue; const dh = top - P[1]; if (dh < MOVE.mantleMin || dh > MOVE.mantleMax) continue;
      const to: Vec3 = [P[0] + wx * (reach + 0.12), top, P[2] + wz * (reach + 0.12)]; const g = f.groundHeight(to[0], to[2], top + 0.3); if (g === null || Math.abs(g - top) > 0.3) continue; to[1] = Math.max(g, top); const h = p.crouching ? MOVE.crouchH : MOVE.stand; if (f.fits && (!f.fits(to, MOVE.radius * 0.95, h, 0.3) || !f.fits([P[0], top + 0.02, P[2]], MOVE.radius * 0.8, h, 0.1))) continue;
      mantle = { from: [...P], to, t: 0, dur: 0.3 + 0.24 * clamp(dh / 1.15, 0, 1.2) }; vy = 0; return true; } return false; };
  const c: PlayerController = {
    god: false, sinceHurt: 99,
    reset(pos, yaw) { c.teleport(pos, yaw, 0); p.hp = p.maxHp = HEALTH.max; p.alive = true; p.flashlightOn = true; p.adsT = 0; p.recoilKick = [0, 0]; c.sinceHurt = 99; iframe = 0; deadT = 0; eyeH = MOVE.eyeStand; },
    teleport(q, yaw, pitch) { p.pos = [q[0], q[1], q[2]]; p.vel = [0, 0, 0]; vy = 0; stepSmooth = 0; mantle = null; p.mantle = 0; if (yaw !== undefined) p.yaw = yaw; if (pitch !== undefined) p.pitch = pitch; safe[0] = q[0]; safe[1] = q[1]; safe[2] = q[2]; p.eye = [q[0], q[1] + eyeH, q[2]]; },
    hurt(damage, dir, from) {
      if (!p.alive || c.god || ctx.phase !== 'playing' || !(damage > 0) || (from >= 0 && iframe > 0)) return; damage = Math.min(damage, HEALTH.maxHit); iframe = from >= 0 ? HEALTH.iframes : iframe; c.sinceHurt = 0; regenAcc = 0;
      if (p.hp > 30 && p.hp - damage <= 0) p.hp = 5; else p.hp = Math.max(0, p.hp - damage); // never one-shot from a healthy bar
      p.vel[0] += dir[0] * 1.6; p.vel[2] += dir[2] * 1.6; ctx.events.emit('playerHit', { damage, hp: p.hp, dir, from }); cb.onHurt(damage, from);
      if (p.hp <= 0) { p.alive = false; ctx.events.emit('playerDeath', { pos: [...p.pos] }); cb.onDeath(); } },
    heal(n) { if (!p.alive) return; p.hp = Math.min(p.maxHp, p.hp + n); ctx.events.emit('playerHeal', { hp: p.hp }); },
    inCar() { const [x, y, z] = p.pos; return x > 0.4 && x < 3 && z > 4 && z < 19 && y > -0.3; },
    update(dt) {
      if (dt <= 0) return; const I = ctx.input; iframe -= dt; c.sinceHurt += dt;
      // ── look
      if (p.alive) { const s = MOVE.sens * (ctx.settings.sensitivity || 1) * (1 - (1 - MOVE.adsSens) * p.adsT); p.yaw -= I.look[0] * s; p.pitch = clamp(p.pitch - I.look[1] * s * (ctx.settings.invertY ? -1 : 1), -1.48, 1.48); if (p.yaw > Math.PI) p.yaw -= 2 * Math.PI; else if (p.yaw < -Math.PI) p.yaw += 2 * Math.PI; }
      // ── health
      if (p.alive && p.hp < p.maxHp && c.sinceHurt > HEALTH.regenDelay) { p.hp = Math.min(p.maxHp, p.hp + HEALTH.regenRate * dt); regenAcc += dt; if (regenAcc > 0.25 || p.hp === p.maxHp) { regenAcc = 0; ctx.events.emit('playerHeal', { hp: p.hp }); } }
      const fx = -Math.sin(p.yaw), fz = -Math.cos(p.yaw), rx = -fz, rz = fx; const mx = p.alive ? I.move[0] : 0, my = p.alive ? I.move[1] : 0;
      // ── mantle in progress
      if (mantle) { const m = mantle; m.t += dt / m.dur; const t = clamp(m.t, 0, 1), up = smooth(0, 0.72, t), fw = smooth(0.38, 1, t); p.pos = [m.from[0] + (m.to[0] - m.from[0]) * fw, m.from[1] + (m.to[1] - m.from[1]) * up, m.from[2] + (m.to[2] - m.from[2]) * fw]; p.mantle = t; p.grounded = false; p.sprinting = false; p.moving = 0.4;
        if (t >= 1) { mantle = null; p.mantle = 0; p.grounded = true; vy = 0; const g = phys().groundHeight(p.pos[0], p.pos[2], p.pos[1] + 0.4); if (g !== null && Math.abs(g - p.pos[1]) < 0.4) p.pos[1] = g; p.vel = [fx * my * 2.6 + rx * mx * 2.6, 0, fz * my * 2.6 + rz * mx * 2.6]; ctx.events.emit('step', { pos: [...p.pos], surface: surface(), sprint: false, foot }); }
        finishEye(dt); return; }
      // ── stance
      const wantCrouch = p.alive && I.crouch; if (wantCrouch) p.crouching = true; else if (p.crouching && (!phys().headroom || phys().headroom(p.pos, MOVE.radius, MOVE.crouchH * 0.8) > MOVE.stand)) p.crouching = false;
      p.sprinting = p.alive && I.sprint && my > 0.3 && !p.crouching && p.adsT < 0.4 && !I.fire;
      let sp = p.crouching ? MOVE.crouch : p.sprinting ? MOVE.sprint : MOVE.walk * (1 - (1 - MOVE.ads) * p.adsT); const surf = surface(); if (surf === 'water') sp *= MOVE.water; const ml = Math.hypot(mx, my);
      let wx = 0, wz = 0; if (ml > 0.01) { const f = my > 0 ? 1 : MOVE.back, a = mx * MOVE.strafe, b = my * f; wx = (fx * b + rx * a) * sp; wz = (fz * b + rz * a) * sp; }
      const k = 1 - Math.exp(-(p.grounded ? (ml > 0.01 ? MOVE.accel : MOVE.decel) : MOVE.air) * dt); p.vel[0] += (wx - p.vel[0]) * k; p.vel[2] += (wz - p.vel[2]) * k;
      // ── jump / mantle
      jumpBuf = p.alive && I.jump ? 0.13 : jumpBuf - dt; coyote = p.grounded ? 0.1 : coyote - dt; const wl = Math.hypot(wx, wz), dx = wl > 0.01 ? wx / wl : fx, dz = wl > 0.01 ? wz / wl : fz;
      if (jumpBuf > 0 && tryMantle(dx, dz)) { jumpBuf = 0; finishEye(dt); return; }
      if (jumpBuf > 0 && coyote > 0) { vy = MOVE.jump; p.grounded = false; jumpBuf = coyote = 0; ctx.events.emit('step', { pos: [...p.pos], surface: surf, sprint: true, foot }); }
      vy = Math.max(-14, vy - MOVE.gravity * dt); const wasGround = p.grounded, y0 = p.pos[1], ox = p.pos[0], oz = p.pos[2];
      const r = phys().moveCapsule(p.pos, MOVE.radius, p.crouching ? MOVE.crouchH : MOVE.stand, [p.vel[0] * dt, vy * dt, p.vel[2] * dt], MOVE.step);
      p.pos = r.pos; if (!r.grounded && vy > 0 && r.pos[1] - y0 < vy * dt * 0.5) vy = 0; p.surface = r.grounded ? r.surface : p.surface;
      if (r.hitWall) { const ax = (p.pos[0] - ox) / dt, az = (p.pos[2] - oz) / dt; p.vel[0] = damp(p.vel[0], ax, 30, dt); p.vel[2] = damp(p.vel[2], az, 30, dt); }
      if (r.hitWall && p.alive && wl > 0.5 && Math.hypot(p.pos[0] - ox, p.pos[2] - oz) < wl * dt * 0.75) { wallT += dt; if (wallT > 0.07 && tryMantle(dx, dz)) { wallT = 0; finishEye(dt); return; } } else wallT = 0;
      if (r.grounded) { if (!wasGround && airT > 0.12) { ctx.events.emit('land', { speed: -fallV, surface: surface() }); stepSmooth -= clamp(-fallV * 0.03, 0, 0.2); p.vel[0] *= 0.8; p.vel[2] *= 0.8; } else if (wasGround) stepSmooth -= clamp(p.pos[1] - y0, -0.4, 0.4); vy = -1; airT = 0; if (r.groundNormal[1] > 0.8) { safe[0] = p.pos[0]; safe[1] = p.pos[1]; safe[2] = p.pos[2]; } }
      else { airT += dt; if (wasGround && vy < 0 && vy > -1.6) vy = Math.max(vy, -MOVE.gravity * dt); }
      fallV = vy; p.grounded = r.grounded; p.vel[1] = r.grounded ? 0 : vy; if (p.pos[1] < -8) c.teleport(safe);
      // ── footsteps by distance
      const v = Math.hypot(p.pos[0] - ox, p.pos[2] - oz) / dt; p.moving = clamp(v / MOVE.sprint, 0, 1); if (r.grounded && v > 0.4) { stride += v * dt; const L = p.crouching ? 0.85 : p.sprinting ? 1.72 : 1.38; if (stride > L) { stride = 0; foot = foot ? 0 : 1; ctx.events.emit('step', { pos: [...p.pos], surface: surface(), sprint: p.sprinting, foot }); } } else if (v < 0.2) stride = 0.6;
      finishEye(dt);
    },
  };
  function finishEye(dt: number) { stepSmooth = clamp(damp(stepSmooth, 0, 13, dt), -0.45, 0.45); if (p.alive) { deadT = 0; eyeH = damp(eyeH, p.crouching ? MOVE.eyeCrouch : MOVE.eyeStand, 11, dt); } else { deadT += dt; const t = clamp(deadT / 0.75, 0, 1); eyeH = damp(eyeH, 0.22, 1 + t * 9, dt); } p.eye = [p.pos[0], p.pos[1] + Math.max(0.16, eyeH + stepSmooth), p.pos[2]]; }
  return c;
}
