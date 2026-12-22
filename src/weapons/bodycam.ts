import type { GameContext, Quat, Vec3 } from '../contracts.ts';
import { clamp, DEG, lerp, quat, smooth, v3 } from '../engine/math.ts';
import { fbm, Spring } from './springs.ts';
import { MOTION as M, type WeaponDef } from './tunables.ts';
const wrap = (a: number) => a - Math.PI * 2 * Math.round(a / (Math.PI * 2));
/** Chest-mounted camera chasing the weapon's aim. Aim = player yaw/pitch (instant) + recoil + hand sway; the lens lags behind it. */
export class Bodycam {
  aimQ: Quat = quat.ident(); camQ: Quat = quat.ident(); camPos: Vec3 = [0, 0, 0]; rootPos: Vec3 = [0, 0, 0]; rootQ: Quat = quat.ident(); fov = M.fovY;
  /** how the gun is turned toward the lens at the hip (removed again for ballistics and the weapon light) */ present: Quat = quat.ident();
  private cy = 0; private cp = 0; private vy = 0; private vp = 0; private py = 0; private pp = 0; private init = false;
  // springs: camera body (translation / rotation), gun (translation / rotation)
  cY = new Spring(17, 0.5); cX = new Spring(13, 0.6); cZ = new Spring(15, 0.6); cPitch = new Spring(15, 0.45); cRoll = new Spring(11, 0.5); cYaw = new Spring(14, 0.55); tilt = new Spring(7, 0.75);
  gY = new Spring(19, 0.5); gX = new Spring(15, 0.55); gZ = new Spring(17, 0.6); gPitch = new Spring(17, 0.5); gYaw = new Spring(15, 0.55); gRoll = new Spring(13, 0.55); eff = [new Spring(9, 0.7), new Spring(9, 0.7), new Spring(9, 0.7)];
  private vib = 0; private vibT = 0; private exert = 0; sprintT = 0; ads = 0; private sSprint = new Spring(14, 1); private sRetract = new Spring(20, 1); private sLower = new Spring(15, 1); private wasCrouched = false; private dist = 0; private foot: 0 | 1 = 0; private stepSeen = -9; private lastVel: Vec3 = [0, 0, 0]; private eyeY = new Spring(14, 0.85); private phase = 0; private queue: { t: number; f: () => void }[] = [];
  constructor(private ctx: GameContext) {
    ctx.events.on('step', e => { this.stepSeen = this.ctx.time.t; this.step(e.foot, e.sprint); }); ctx.events.on('land', e => this.land(e.speed)); ctx.events.on('explosion', e => { const d = v3.dist(e.pos, this.camPos); this.shake(1.6 * clamp(1 - d / 22, 0, 1), 2.6 * clamp(1 - d / 18, 0, 1)); });
    ctx.events.on('playerHit', e => { const d = quat.rot(quat.axis([0, 1, 0], -this.cy), e.dir), k = clamp(e.damage / 22, 0.5, 1.6); this.cRoll.hit(-d[0] * 6 * k); this.cPitch.hit(-d[2] * 4 * k - 1.5); this.cYaw.hit(-d[0] * 4 * k); this.gYaw.hit(d[0] * 7 * k); this.gPitch.hit(-3 * k); this.vibrate(1.1 * k); }); }
  reset() { this.init = false; this.exert = this.vib = this.sprintT = this.ads = 0; this.wasCrouched = false; this.queue.length = 0; for (const s of [this.cY, this.cX, this.cZ, this.cPitch, this.cRoll, this.cYaw, this.tilt, this.gY, this.gX, this.gZ, this.gPitch, this.gYaw, this.gRoll, this.sSprint, this.sRetract, this.sLower, ...this.eff]) s.set(0); }
  vibrate(a: number) { this.vib = Math.min(3, this.vib + a); } shake(k: number, v: number) { this.cPitch.hit(-2.5 * k); this.cRoll.hit((this.ctx.rng() - 0.5) * 6 * k); this.cY.hit(0.03 * k); this.vibrate(v); }
  after(t: number, f: () => void) { this.queue.push({ t, f }); }
  step(foot: 0 | 1, sprint: boolean) { const k = (sprint ? M.step.sprint : 0.75 + 0.25 * this.ctx.player.moving) * (this.ctx.player.crouching ? 0.6 : 1), s = foot ? 1 : -1, S = M.step; this.dist = 0; this.foot = foot;
    // heel strike: chest drops, lens nods and rolls toward the planted foot; a delayed smaller shock goes through the arms into the gun
    this.cY.v -= S.y * k; this.cX.v += s * S.side * k; this.cPitch.v -= S.pitch * k; this.cRoll.v -= s * S.roll * k; this.cYaw.v += s * S.roll * 0.45 * k; if (sprint) this.vibrate(0.22);
    this.after(0.035, () => { const g = S.gun * k * (1 - this.ads * 0.6); this.gY.v -= S.y * 0.62 * g; this.gX.v += s * S.side * 0.9 * g; this.gPitch.v += 26 * g; this.gYaw.v += s * 17 * g; this.gRoll.v += s * 24 * g; }); }
  land(speed: number) { const k = clamp(speed, 0, 9) * M.land / 3; this.cY.v -= 1.1 * k; this.cPitch.v -= 60 * k; this.gY.v -= 1.3 * k; this.gPitch.v -= 85 * k; this.cRoll.v += (this.ctx.rng() - 0.5) * 40 * k; this.vibrate(0.5 * k); }
  recoil(d: WeaponDef, hip: number) { const c = d.cam, r = this.ctx.rng; this.after(0.016, () => { this.cPitch.hit(c.kick * hip); this.cYaw.hit((r() - 0.5) * c.kick * 0.9); this.cRoll.hit((r() - 0.5) * c.kick * 1.6); this.cZ.hit(c.back); this.vibrate(c.vib); }); }
  /** camera feels the hands working: mag seated, bolt racked */
  effort(kind: string, w: number) { const k = 0.6 + 0.5 * w; if (kind === 'magIn') { this.cY.hit(0.005 * k); this.cPitch.hit(0.85 * k); this.gY.hit(0.007 * k); this.gPitch.hit(1.5 * k); this.vibrate(0.12); } else if (kind === 'magOut') { this.cPitch.hit(-0.35 * k); this.gY.hit(-0.004 * k); this.gRoll.hit(1.2 * k); } else if (kind === 'bolt' || kind === 'pump') { this.cYaw.hit(0.6 * k); this.cPitch.hit(-0.5 * k); this.cZ.hit(0.003 * k); this.gZ.hit(0.006 * k); this.vibrate(0.16 * k); } else if (kind === 'pumpFwd') { this.cPitch.hit(0.5 * k); this.gZ.hit(-0.008 * k); this.vibrate(0.12); } else if (kind === 'checkOpen') { this.cPitch.hit(-0.3 * k); this.cRoll.hit(0.4 * k); this.gZ.hit(0.003 * k); } else if (kind === 'checkClose') { this.cPitch.hit(0.3 * k); this.gPitch.hit(0.6 * k); this.vibrate(0.1 * k); } else if (kind === 'shellIn') { this.cPitch.hit(0.35); this.gPitch.hit(0.7); this.gY.hit(0.003); } }
  update(dt: number, d: WeaponDef, o: { aimHeld: boolean; sprint: boolean; reload: number; recoil: [number, number]; gunDelta: { p: Vec3; q: Quat }; sight: number; wall: number; lowered: boolean }) {
    const p = this.ctx.player, t = this.ctx.time.t, mk = this.ctx.settings.motion, ads = this.ads, wt = d.weight;
    if (dt > 0) for (let i = this.queue.length - 1; i >= 0; i--) if ((this.queue[i].t -= dt) <= 0) { const f = this.queue[i].f; this.queue.splice(i, 1); f(); }
    // ── state blends
    const wantAds = o.aimHeld && !o.sprint && o.reload < 0.5 && !o.lowered ? 1 : 0; this.ads = clamp(this.ads + (wantAds ? 1 : -1.25) * dt / d.adsTime, 0, 1); const A = smooth(0, 1, this.ads);
    this.sprintT = clamp(this.sSprint.step(dt, o.sprint ? 1 : 0, (o.sprint ? M.sprintBlend * 1.7 : 25) / Math.sqrt(wt)), 0, 1); const Sp = this.sprintT; this.exert = clamp(this.exert + (p.sprinting ? 0.16 : -0.07) * dt, 0, 1); p.adsT = A;
    // ── aim (gun) direction: player input is instant
    const calm = lerp(1, M.sway.ads, A) * mk * (1 + this.exert * 1.2) * (p.crouching ? 0.65 : 1), bh = t * M.breath.hz * Math.PI * 2 * (1 + this.exert * 0.7), br = Math.sin(bh) + 0.25 * Math.sin(bh * 2 + 0.6), brA = (1 + this.exert * M.breath.exert) * mk;
    const sy = fbm(t * M.sway.hz, 3) * M.sway.deg * calm, sp = (fbm(t * M.sway.hz * 0.9, 9) * M.sway.deg + br * 0.09 * (1 + this.exert)) * calm; const ay = p.yaw + (o.recoil[0] + sy) * DEG, ap = clamp(p.pitch + (o.recoil[1] + sp) * DEG, -1.5, 1.5);
    if (!this.init) { this.init = true; this.cy = this.py = ay; this.cp = this.pp = ap; this.vy = this.vp = 0; this.eyeY.set(p.eye[1]); this.lastVel = [...p.vel]; }
    // ── lens chases the aim: soft dead zone, lag, slight overshoot, hard leash
    if (dt > 0) { const w = lerp(M.look.w, M.look.adsW, A), z = M.look.z, dead = lerp(M.look.dead, M.look.adsDead, A) * DEG, my = lerp(M.look.maxYaw, M.look.adsMax, A) * DEG, mp = lerp(M.look.maxPitch, M.look.adsMax, A) * DEG, vay = wrap(ay - this.py) / dt, vap = (ap - this.pp) / dt; this.py = ay; this.pp = ap;
      const n = Math.max(1, Math.ceil(dt / 0.006)), h = dt / n; let ty = this.cy + wrap(ay - vay * dt - this.cy), tp = ap - vap * dt; for (let i = 0; i < n; i++) { ty += vay * h; tp += vap * h; const ey = ty - this.cy, ep = tp - this.cp, g = (e: number) => lerp(M.look.deadGain, 1, smooth(0, dead, Math.abs(e)));
        this.vy += (w * w * g(ey) * ey - 2 * z * w * this.vy + 0.55 * w * vay) * h; this.vp += (w * w * g(ep) * ep - 2 * z * w * this.vp + 0.55 * w * vap) * h; this.cy += this.vy * h; this.cp += this.vp * h;
        if (Math.abs(ty - this.cy) > my) { this.cy = ty - my * Math.sign(ty - this.cy); this.vy = lerp(this.vy, vay, 0.5); } if (Math.abs(tp - this.cp) > mp) { this.cp = tp - mp * Math.sign(tp - this.cp); this.vp = lerp(this.vp, vap, 0.5); } } }
    // ── footfalls if gameplay does not send them; body inertia
    const sp2 = Math.hypot(p.vel[0], p.vel[2]); if (p.grounded && sp2 > 0.4) { this.dist += sp2 * dt; if (t - this.stepSeen > 1.2 && this.dist > (p.sprinting ? M.step.sprintStride : M.step.stride)) this.step(this.foot ? 0 : 1, p.sprinting); this.phase += sp2 * dt / (p.sprinting ? M.step.sprintStride : M.step.stride) * Math.PI; }
    const acc: Vec3 = dt > 0 ? v3.mul(v3.sub(p.vel, this.lastVel), 1 / dt) : [0, 0, 0]; this.lastVel = [...p.vel]; const iy = quat.axis([0, 1, 0], -this.cy), la = quat.rot(iy, acc), lv = quat.rot(iy, p.vel), al = M.accelLag * (0.6 + 0.5 * wt);
    const S = (s: Spring, tg = 0) => s.step(dt, tg); const cl = (x: number, m: number) => clamp(x, -m, m);
    S(this.cX, cl(-la[0] * 0.0016, 0.03)); S(this.cY); S(this.cZ, cl(-la[2] * 0.0016, 0.03)); S(this.cPitch, cl(la[2] * 0.05, 1.6)); S(this.cYaw); S(this.cRoll); S(this.tilt, -lv[0] * M.strafeTilt / 4.5 * 1.0 - cl(this.vy, 6) * 0.35);
    S(this.gX, cl(-la[0] * al * 0.12, 0.03) - cl(this.vy, 8) * 0.0035 * wt); S(this.gY, cl(-p.vel[1] * 0.006, 0.05)); S(this.gZ, cl(-la[2] * al * 0.1, 0.03)); S(this.gPitch, -cl(this.vp, 6) * 0.5); S(this.gYaw); S(this.gRoll, -cl(this.vy, 9) * M.turnRoll * 57 * 0.55 - lv[0] * 0.5);
    // knees bend: the gun hangs back for a moment, dips past, the shoulders rock
    if (p.crouching !== this.wasCrouched) { const k = p.crouching ? 1 : -0.75; this.wasCrouched = p.crouching; this.gY.hit(0.013 * k); this.gPitch.hit(1.6 * k); this.gRoll.hit(-2.2 * k); this.cPitch.hit(-0.9 * k); this.cRoll.hit(0.8 * k); this.after(0.2, () => { this.gY.hit(-0.007 * k); this.cY.hit(-0.006 * k); this.vibrate(0.12); }); }
    this.vib *= Math.exp(-15 * dt); this.vibT += dt; const vb = this.vib * mk, vt = this.vibT * 31;
    // ── reload effort: the chest follows a little of what the hands do
    const gd = o.gunDelta, ang = 2 * Math.acos(clamp(Math.abs(gd.q[3]), 0, 1)) * (gd.q[3] < 0 ? -1 : 1), sn = Math.sqrt(Math.max(1e-6, 1 - gd.q[3] * gd.q[3])), rl = M.reloadCam * mk, e0 = S(this.eff[0], cl(gd.q[0] / sn * ang * 57.3, 40) * rl * 0.55), e1 = S(this.eff[1], cl(gd.q[1] / sn * ang * 57.3, 40) * rl * 0.4), e2 = S(this.eff[2], cl(gd.q[2] / sn * ang * 57.3, 60) * rl * 0.5);
    // ── camera pose
    const roll = (this.cRoll.x + this.tilt.x * 1 + e2 + fbm(t * 0.23, 21) * 0.5) * mk + fbm(vt, 31) * vb * 0.5, pit = (this.cPitch.x - br * M.breath.pitch * brA * 0.5 + fbm(t * 0.31, 22) * 0.35) * mk + e0 + fbm(vt, 32) * vb * 0.45, yw = (this.cYaw.x + fbm(t * 0.27, 23) * 0.35) * mk + e1 + fbm(vt, 33) * vb * 0.35 + Math.sin(this.phase) * Sp * 1.1 * mk;
    this.camQ = quat.yawPitch(this.cy + yw * DEG, clamp(this.cp + pit * DEG, -1.52, 1.52), roll * DEG); const yq = quat.axis([0, 1, 0], this.cy), ey = this.eyeY.step(dt, p.eye[1]);
    const base: Vec3 = v3.add([p.eye[0], ey, p.eye[2]], quat.rot(yq, [M.camOffset[0], M.camOffset[1] * (p.crouching ? 0.6 : 1), M.camOffset[2]])), bob: Vec3 = [this.cX.x * mk, (this.cY.x + br * M.breath.y * brA * 0.5) * mk, this.cZ.x * mk]; this.camPos = v3.add(base, quat.rot(yq, bob)); this.fov = M.fovY * this.ctx.settings.fov * lerp(1, d.adsFov, A) * (1 + 0.035 * Sp);
    // ── gun pose
    this.aimQ = quat.yawPitch(ay, ap, 0); const R = smooth(0, 1, this.sRetract.step(dt, clamp(1 - o.wall / d.retractLen, 0, 1))) * (1 - Sp * 0.6); const Lw = this.sLower.step(dt, o.lowered ? 1 : 0);
    const hip = d.hip, ad: Vec3 = [d.ads[0], -(o.sight + d.adsDrop), d.ads[2]], arc = Math.sin(A * Math.PI) * 0.012; let off: Vec3 = [lerp(hip[0], ad[0], A), lerp(hip[1], ad[1], A) - arc, lerp(hip[2], ad[2], A)];
    const g = lerp(1, 0.45, A) * mk, bobX = Math.sin(this.phase) * (0.006 + 0.02 * Sp) * clamp(sp2 / 3, 0, 1) * (1 - A * 0.8) * mk, bobY = -Math.abs(Math.cos(this.phase)) * (0.004 + 0.018 * Sp) * clamp(sp2 / 3, 0, 1) * (1 - A * 0.8) * mk;
    off = v3.add(off, [this.gX.x * g + bobX, this.gY.x * g + bobY - br * 0.0022 * brA * (1 - A * 0.6), this.gZ.x]); off = v3.add(off, v3.mul(d.sprint.pos, Sp)); off = v3.add(off, [-0.015 * R, -0.035 * R, 0.16 * R + 0.02 * R * wt]); off = v3.add(off, [0, -0.32 * Lw, 0.08 * Lw]);
    const rr: Vec3 = [(this.gPitch.x * g) + d.sprint.rot[0] * Sp + 34 * R - 38 * Lw, this.gYaw.x * g + d.sprint.rot[1] * Sp + Math.sin(this.phase) * 4 * Sp * mk + 10 * R, this.gRoll.x * g + d.sprint.rot[2] * Sp + Math.cos(this.phase) * 3 * Sp * mk + 6 * R + (1 - A) * -1 + fbm(t * 0.4, 50) * 0.6 * calm];
    const pr = (1 - A) * (1 - Sp) * (1 - R) * DEG, lq = quat.mul(quat.mul(quat.axis([0, 1, 0], rr[1] * DEG), quat.axis([1, 0, 0], rr[0] * DEG)), quat.axis([0, 0, 1], rr[2] * DEG)); this.present = quat.mul(quat.mul(quat.axis([0, 1, 0], d.hipRot[1] * pr), quat.axis([1, 0, 0], d.hipRot[0] * pr)), quat.axis([0, 0, 1], d.hipRot[2] * pr)); this.rootQ = quat.mul(quat.mul(this.aimQ, lq), this.present);
    // position is hung from the chest between lens and aim directions, so the gun visibly leads the picture; the hands filter most of the camera shake
    const hang = quat.slerp(this.camQ, this.aimQ, lerp(0.75, 0.55, A)); this.rootPos = v3.add(v3.add(base, quat.rot(yq, v3.mul(bob, 0.72))), quat.rot(hang, off)); }
}
