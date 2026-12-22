// One animated humanoid: clip blending, procedural reaction springs, look/reach/limp aiming, foot IK + locking, ragdoll <-> skeleton, limb collapse.
import { m4 } from '../engine/math.ts';
import type { ModelInstance } from '../contracts.ts';
import { B, BPARENT, NB, type Rig } from './rig.ts';
import { fk, sample, rootAt, type Baked } from './clips.ts';
import { noise1, qarc, qexp, qmul, qmulc, qnlerp, qrot, qrotc, qcmul } from './m.ts';
import { Ragdoll } from './ragdoll.ts';

// procedural channels
export const C = { hips: 0, spine: 1, chest: 2, neck: 3, head: 4, uarmL: 5, uarmR: 6, farmL: 7, farmR: 8, thighL: 9, thighR: 10 } as const; export const NC = 11;
const CROLE = ['hips', 'spine1', 'chest', 'neck', 'head', 'uarmL', 'uarmR', 'farmL', 'farmR', 'thighL', 'thighR'] as const;
const CW = [7.5, 9, 10, 13, 13, 9, 9, 11, 11, 9, 9], CZ = [.62, .5, .42, .34, .32, .32, .32, .3, .3, .5, .5]; // natural freq (rad/s), damping ratio
const v = new Float32Array(3), w3 = new Float32Array(3), q1 = new Float32Array(4), q2 = new Float32Array(4), qs = new Float32Array(NC * 4), pTmp = new Float64Array(NB * 3), qTmp = new Float64Array(NB * 4);
export interface FootGround { on: boolean; gl: number; gr: number } // ground heights under L/R foot (world y)

const r0 = [0, 0], r1 = [0, 0];
export class Body {
  readonly rig: Rig; readonly n: number;
  L: Float32Array; hip = new Float32Array(3); GQ: Float32Array; GP: Float32Array; private GQp: Float32Array; private GPp: Float32Array; pose: Float32Array;
  // root
  x = 0; y = 0; z = 0; yaw = 0; scale = 1; private px = 0; private py = 0; private pz = 0; private pyaw = 0; private cxr = 0; private cyr = 0; private czr = 0; private cyaw = 0; private pdt = 0; private have = false;
  // clips
  base: Baked | null = null; private prev: Baked | null = null; private fT = 1; private fD = .25; phase = 0; private pPhase = 0; rate = 1;
  act: Baked | null = null; aPhase = 0; aRate = 1; private aW = 0; aIn = .12; aOut = .25; aMask: Float32Array | null = null; aHold = false;
  rdx = 0; rdz = 0; /* world root motion produced by the current action, consumed by the owner */ private snap: Float32Array; private snapHip = new Float32Array(3); private snapW = 0; private snapR = 4;
  // springs: rotvec + velocity per channel, pelvis offset + velocity
  spr = new Float32Array(NC * 6); off = new Float32Array(3); offV = new Float32Array(3);
  bias = new Float32Array(NC * 3); seed = 0; twitch = 1; gait = 1;
  // aiming (world-space targets)
  lookW = 0; look = new Float32Array(3); reachW = 0; private lw = 0; private rw = 0; reach = new Float32Array(3); limpArm = [0, 0];
  lean = 0; roll = 0; private ln = 0; private rl = 0;
  // foot lock
  private lock = new Float32Array(6); private lockW = [0, 0]; private locked = [false, false]; private pelvisDrop = 0; private lift = [0, 0]; private tgt = new Float32Array(6);
  private toe: number[]; rag: Ragdoll | null = null; cut = 0; inst: ModelInstance | null = null; stamp = 0; only = -1; /* pieces: keep only this body's subtree */
  legs: Int16Array[]; time = 0; jaw = 0; jawNode: number;
  constructor(rig: Rig) {
    this.rig = rig; const n = (this.n = rig.n); this.L = new Float32Array(rig.restQ); this.GQ = new Float32Array(n * 4); this.GP = new Float32Array(n * 3); this.GQp = new Float32Array(n * 4); this.GPp = new Float32Array(n * 3); this.pose = new Float32Array(rig.model.restPose); this.snap = new Float32Array(n * 4); this.hip[1] = rig.hipH; for (let i = 0; i < n; i++) this.GQ[i * 4 + 3] = this.GQp[i * 4 + 3] = 1;
    this.toe = [rig.roleNode.footL, rig.roleNode.footR].map(f => { for (let i = 0; i < rig.n; i++) if (rig.parent[i] === f) return i; return -1; });
    this.legs = [rig.roleNode.thighL, rig.roleNode.thighR].map(t => Int16Array.from(Array.from(rig.order).filter(i => rig.subtree.get(t)![i] && i !== t && i !== rig.roleNode.shinL && i !== rig.roleNode.shinR && i !== rig.roleNode.footL && i !== rig.roleNode.footR)));
    this.jawNode = rig.model.nodes.findIndex(x => /^jaw$/i.test(x.name));
  }
  get theta() { return this.yaw + this.rig.fwdYaw; }
  /** model → world */
  toWorld(mx: number, my: number, mz: number, o: Float32Array | number[]) { const t = this.theta, c = Math.cos(t), s = Math.sin(t), k = this.scale; o[0] = this.x + (mx * c + mz * s) * k; o[1] = this.y + my * k; o[2] = this.z + (-mx * s + mz * c) * k; }
  dirToModel(x: number, y: number, z: number, o: Float32Array) { const t = this.theta, c = Math.cos(t), s = Math.sin(t); o[0] = x * c - z * s; o[1] = y; o[2] = x * s + z * c; }
  ptToModel(x: number, y: number, z: number, o: Float32Array) { const k = 1 / this.scale; this.dirToModel((x - this.x) * k, (y - this.y) * k, (z - this.z) * k, o); }
  play(b: Baked, fade = .28, phase?: number) { if (this.base === b) return; const sync = this.base && this.base.speed > .2 && b.speed > .2; this.prev = this.base; this.pPhase = this.phase; this.base = b; this.fT = this.prev ? 0 : 1; this.fD = fade; this.phase = phase ?? (sync ? this.phase : (this.seed * .618) % 1); }
  action(b: Baked, rate = 1, fin = .12, fout = .25, mask: Float32Array | null = null, start = 0) { if (this.act && this.aW > .05) this.freeze(fin); this.act = b; this.aPhase = start; this.aRate = rate; this.aIn = fin; this.aOut = fout; this.aMask = mask; this.aW = 0; this.aHold = false; }
  stopAction(fade = .2) { if (this.act) { this.freeze(fade); this.act = null; this.aW = 0; } }
  /** cross-fade from the current output pose */
  freeze(t: number) { this.snap.set(this.L); this.snapHip.set(this.hip); this.snapW = 1; this.snapR = 1 / Math.max(.02, t); }
  kick(c: number, x: number, y: number, z: number) { const o = c * 6 + 3; this.spr[o] += x; this.spr[o + 1] += y; this.spr[o + 2] += z; }

  private springs(dt: number) {
    const S = this.spr; let h = dt; const k = Math.max(1, Math.ceil(dt / .012)); h = dt / k;
    for (let c = 0; c < NC; c++) { const o = c * 6, w2 = CW[c] * CW[c], d = 2 * CZ[c] * CW[c]; for (let i = 0; i < 3; i++) { let a = S[o + i], b = S[o + 3 + i]; if (a * a + b * b < 1e-9) { S[o + i] = S[o + 3 + i] = 0; continue; } for (let s = 0; s < k; s++) { b += (-w2 * a - d * b) * h; a += b * h; } S[o + i] = Math.max(-1.15, Math.min(1.15, a)); S[o + 3 + i] = Math.max(-16, Math.min(16, b)); } }
    for (let i = 0; i < 3; i++) { let a = this.off[i], b = this.offV[i]; for (let s = 0; s < k; s++) { b += (-64 * a - 10 * b) * h; a += b * h; } this.off[i] = Math.max(i === 1 ? -.34 : -.22, Math.min(.22, a)); this.offV[i] = b; }
  }
  /** full animated update. foot = ground heights (null: skip IK) */
  animate(dt: number, foot: FootGround | null, detail: boolean) {
    const { rig, L, hip } = this, rn = rig.roleNode; this.time += dt; this.px = this.cxr; this.py = this.cyr; this.pz = this.czr; this.pyaw = this.cyaw; this.cxr = this.x; this.cyr = this.y; this.czr = this.z; this.cyaw = this.yaw;
    // ── clips
    const b = this.base; if (!b) return;
    const adv = (c: Baked, p: number, r: number) => { p += dt * r / c.dur; return c.loop ? p - Math.floor(p) : Math.min(1, p); };
    this.phase = adv(b, this.phase, this.rate); let w = 1;
    if (this.prev) { this.fT += dt / this.fD; if (this.fT >= 1) this.prev = null; else { this.pPhase = b.speed > .2 && this.prev.speed > .2 ? this.phase : adv(this.prev, this.pPhase, this.rate); sample(this.prev, rig, this.pPhase, L, hip, 1, null); w = this.fT * this.fT * (3 - 2 * this.fT); } }
    sample(b, rig, this.phase, L, hip, this.prev ? w : 1, null);
    if (this.act) { const a = this.act, p0 = this.aPhase; this.aPhase = Math.min(1, this.aPhase + dt * this.aRate / a.dur); const left = this.aHold ? 9 : (1 - this.aPhase) * a.dur / Math.max(.01, this.aRate), tw = Math.min(1, left / this.aOut); this.aW = Math.min(tw, this.aW + dt / this.aIn); const s = this.aW * this.aW * (3 - 2 * this.aW); sample(a, rig, this.aPhase, L, hip, s, this.aMask, this.aMask ? 0 : s); if (!this.aMask && !a.loop) { rootAt(a, p0, r0); rootAt(a, this.aPhase, r1); const x = r1[0] - r0[0], z = r1[1] - r0[1], c = Math.cos(this.theta), q = Math.sin(this.theta); this.rdx += (x * c + z * q) * this.scale; this.rdz += (z * c - x * q) * this.scale; } if (this.aPhase >= 1 && !this.aHold) this.act = null; }
    if (this.snapW > 0) { this.snapW = Math.max(0, this.snapW - dt * this.snapR); const s = this.snapW * this.snapW * (3 - 2 * this.snapW); for (let i = 0; i < L.length; i += 4) qnlerp(L, i, L, i, this.snap, i, s); for (let i = 0; i < 3; i++) hip[i] += (this.snapHip[i] - hip[i]) * s; }
    this.springs(dt);
    if (this.jawNode >= 0 && this.jaw > .01) { const o = this.jawNode * 4; qexp(q1, 0, this.jaw, 0, 0); qmul(L, o, L, o, q1, 0); }
    // ── channel quats (model space)
    const th = this.theta, ct = Math.cos(th), st = Math.sin(th), S = this.spr, F = rig.F, Lf = rig.L, tw = this.twitch, T = this.time, sd = this.seed;
    this.ln += (this.lean - this.ln) * Math.min(1, dt * 5); this.rl += (this.roll - this.rl) * Math.min(1, dt * 5);
    for (let c = 0; c < NC; c++) { const o = c * 6; let x = S[o] * ct - S[o + 2] * st, y = S[o + 1], z = S[o] * st + S[o + 2] * ct; x += this.bias[c * 3]; y += this.bias[c * 3 + 1]; z += this.bias[c * 3 + 2];
      if (c === C.spine || c === C.chest) { x += Lf[0] * this.ln * .5 + F[0] * this.rl * .5; z += Lf[2] * this.ln * .5 + F[2] * this.rl * .5; }
      if (detail && tw > 0) { // slow sway + rare violent jerks
        const j = noise1(T * .55 + c * .31, sd + 91), jerk = j > .55 ? (j - .55) * 2.2 : 0, am = c >= C.neck && c <= C.head ? .16 : c >= C.uarmL ? .1 : .035; x += tw * am * (.5 * noise1(T * .9, sd + c * 7) + jerk * noise1(T * 9, sd + c * 7 + 3)); y += tw * am * (.5 * noise1(T * .7, sd + c * 7 + 1) + jerk * noise1(T * 8, sd + c * 7 + 4)); z += tw * am * (.5 * noise1(T * .8, sd + c * 7 + 2) + jerk * noise1(T * 10, sd + c * 7 + 5)); }
      qexp(qs, c * 4, x, y, z); }
    // ── FK with additives
    const { order, parent, restT, gscale } = rig, GQ = this.GQ, GP = this.GP, H = rn.hips; const tq = this.GQp, tp = this.GPp; tq.set(GQ); tp.set(GP);
    this.lw += (this.lookW - this.lw) * Math.min(1, dt * 4); this.rw += (this.reachW - this.rw) * Math.min(1, dt * 3.5); let haveL = false; if (this.lw > .02) { this.ptToModel(this.look[0], this.look[1], this.look[2], w3); haveL = true; } const lx = w3[0], ly = w3[1], lz = w3[2]; let rx = 0, ry = 0, rz = 0; if (this.rw > .02) { this.ptToModel(this.reach[0], this.reach[1], this.reach[2], w3); rx = w3[0]; ry = w3[1]; rz = w3[2]; }
    const ox = this.off[0] * ct - this.off[2] * st, oz = this.off[0] * st + this.off[2] * ct, k1 = 1 / this.scale;
    const ch = this.chan();
    for (let k = 0; k < order.length; k++) { const i = order[k], p = parent[i], i3 = i * 3, i4 = i * 4;
      if (p < 0) { GQ[i4] = L[i4]; GQ[i4 + 1] = L[i4 + 1]; GQ[i4 + 2] = L[i4 + 2]; GQ[i4 + 3] = L[i4 + 3]; GP[i3] = restT[i3]; GP[i3 + 1] = restT[i3 + 1]; GP[i3 + 2] = restT[i3 + 2]; }
      else { qmul(GQ, i4, GQ, p * 4, L, i4); const s = gscale[p]; qrot(GP, i3, GQ, p * 4, restT[i3] * s, restT[i3 + 1] * s, restT[i3 + 2] * s); GP[i3] += GP[p * 3]; GP[i3 + 1] += GP[p * 3 + 1]; GP[i3 + 2] += GP[p * 3 + 2]; }
      if (i === H) { GP[i3] = hip[0] + ox * k1; GP[i3 + 1] = hip[1] + this.off[1] * k1 + this.pelvisDrop; GP[i3 + 2] = hip[2] + oz * k1; }
      const c = ch[i]; if (c < 0) continue; qmul(GQ, i4, qs, c * 4, GQ, i4);
      if (haveL && (c === C.head || c === C.neck)) this.aimFwd(i, lx, ly, lz, c === C.head ? .75 * this.lw : .4 * this.lw, c === C.head ? .75 : .5);
      if (c >= C.uarmL && c <= C.farmR) { const side = (c - C.uarmL) & 1, fore = c >= C.farmL, child = fore ? (side ? rn.handR : rn.handL) : (side ? rn.farmR : rn.farmL), lim = this.limpArm[side];
        if (lim > .01) { const sg = side ? -1 : 1; this.aimBone(i, child, Lf[0] * .1 * sg + F[0] * .06, -1, Lf[2] * .1 * sg + F[2] * .06, lim * .92); if (!fore) qmul(GQ, i4, qs, c * 4, GQ, i4); }
        else if (this.rw > .02) { const wob = noise1(T * 1.7, sd + side * 17) * .16, a = rx - GP[i3] + Lf[0] * wob, d = ry - GP[i3 + 1] + (fore ? .05 : -.12) + wob * .6, e = rz - GP[i3 + 2] + Lf[2] * wob, l = 1 / (Math.hypot(a, d, e) || 1); this.aimBone(i, child, a * l, d * l, e * l, this.rw * (fore ? .62 : .72) * (side ? 1 : .86)); } } }
    if (foot && foot.on) this.feet(dt, foot); else { this.lockW[0] = this.lockW[1] = 0; this.locked[0] = this.locked[1] = false; this.pelvisDrop *= Math.exp(-8 * dt); }
    this.swap(dt);
    this.matrices();
  }
  private static chans = new WeakMap<Rig, Int8Array>();
  private chan() { let c = Body.chans.get(this.rig); if (!c) { c = new Int8Array(this.n).fill(-1); CROLE.forEach((r, i) => { const nd = this.rig.roleNode[r]; if (c![nd] < 0) c![nd] = i; }); Body.chans.set(this.rig, c); } return c; }
  private swap(dt: number) { // GQp/GPp hold last frame's pose already (copied in animate)
    this.pdt = this.have ? dt : 0; this.have = true; this.stamp++; void dt; }
  private aimFwd(i: number, tx: number, ty: number, tz: number, w: number, max: number) { const G = this.GQ, P = this.GP, Bq = this.rig.bindQ, o = i * 4, F = this.rig.F; let x = tx - P[i * 3], y = ty - P[i * 3 + 1], z = tz - P[i * 3 + 2]; const l = Math.hypot(x, y, z) || 1; x /= l; y /= l; z /= l; if (x * F[0] + z * F[2] < -.35) return; qmulc(q1, 0, G, o, Bq, o); qrot(v, 0, q1, 0, F[0], F[1], F[2]); this.arcMul(o, v[0], v[1], v[2], x, y, z, w, max); }
  private aimBone(i: number, child: number, x: number, y: number, z: number, w: number) { const R = this.rig.restT, c = child * 3, l0 = Math.hypot(R[c], R[c + 1], R[c + 2]) || 1; qrot(v, 0, this.GQ, i * 4, R[c] / l0, R[c + 1] / l0, R[c + 2] / l0); const l = Math.hypot(x, y, z) || 1; this.arcMul(i * 4, v[0], v[1], v[2], x / l, y / l, z / l, w, 2.6); }
  private arcMul(o: number, ax: number, ay: number, az: number, bx: number, by: number, bz: number, w: number, max: number) { qarc(q1, 0, ax, ay, az, bx, by, bz); const an = 2 * Math.acos(Math.min(1, Math.abs(q1[3]))); const t = an * w > max ? max / an : w; q2[0] = q2[1] = q2[2] = 0; q2[3] = 1; qnlerp(q1, 0, q2, 0, q1, 0, t); qmul(this.GQ, o, q1, 0, this.GQ, o); }

  private feet(dt: number, g: FootGround) {
    const { rig, GP } = this, rn = rig.roleNode, s1 = 1 / this.scale, th = [rn.thighL, rn.thighR], sh = [rn.shinL, rn.shinR], ft = [rn.footL, rn.footR], b = this.base!; let low = 0;
    // the un-dropped animation foot position is the target; ground offset and stance locks move it
    const dropX = this.off[0], dropZ = this.off[2], t = this.theta, c = Math.cos(t), s = Math.sin(t), ox = (dropX * c - dropZ * s) * s1, oz = (dropX * s + dropZ * c) * s1, oy = this.off[1] * s1 + this.pelvisDrop;
    const kf = Math.min(b.K - 1, Math.round(this.phase * (b.K - 1))), st = this.act && !this.aMask ? (this.aW > .6 ? this.act.stance[Math.min(this.act.K - 1, Math.round(this.aPhase * (this.act.K - 1)))] : 0) : b.speed > .1 ? b.stance[kf] : 3;
    for (let k = 0; k < 2; k++) { if (this.cut & (k ? 0x3800 : 0x700)) { this.lockW[k] = 0; continue; } const f = ft[k] * 3, gy = ((k ? g.gr : g.gl) - this.y) * s1; let x = GP[f] - ox, y = GP[f + 1] - oy, z = GP[f + 2] - oz; const lf = this.lift[k] += (Math.max(-.6, Math.min(.5, gy)) - this.lift[k]) * Math.min(1, dt * 14); y += lf; if (lf < low) low = lf; // keep heel and ball of the foot above the ground whatever the clip's foot pitch
      { const n = ft[k], bp = rig.bindP, ah = bp[n * 3 + 1], tn = this.toe[k]; qmulc(q1, 0, this.GQ, n * 4, rig.bindQ, n * 4); qrot(v, 0, q1, 0, -rig.F[0] * .05, -ah, -rig.F[2] * .05); let mn = v[1]; if (tn >= 0) { qrot(v, 0, q1, 0, bp[tn * 3] - bp[n * 3], -ah, bp[tn * 3 + 2] - bp[n * 3 + 2]); if (v[1] < mn) mn = v[1]; } if (y + mn < lf) y = lf - mn; }
      const inS = (st >> k & 1) === 1; this.toWorld(x, y, z, v); const lk = k * 3;
      if (inS && !this.locked[k]) { this.locked[k] = true; this.lock[lk] = v[0]; this.lock[lk + 1] = v[1]; this.lock[lk + 2] = v[2]; } else if (!inS) this.locked[k] = false;
      if (this.locked[k]) { const dx = v[0] - this.lock[lk], dz = v[2] - this.lock[lk + 2], e = Math.hypot(dx, dz); if (e > .2) { this.locked[k] = false; } }
      this.lockW[k] += ((this.locked[k] ? 1 : 0) - this.lockW[k]) * Math.min(1, dt * (this.locked[k] ? 18 : 11)); const lw = this.lockW[k];
      if (lw > .01) { this.ptToModel(this.lock[lk], v[1], this.lock[lk + 2], w3); x += (w3[0] - x) * lw; z += (w3[2] - z) * lw; }
      this.tgt[lk] = x; this.tgt[lk + 1] = y; this.tgt[lk + 2] = z; }
    this.pelvisDrop += (Math.max(-.42, low) - this.pelvisDrop) * Math.min(1, dt * 9);
    for (let k = 0; k < 2; k++) if (!(this.cut & (k ? 0x3800 : 0x700))) this.twoBone(th[k], sh[k], ft[k], this.legs[k], this.tgt[k * 3], this.tgt[k * 3 + 1], this.tgt[k * 3 + 2]);
  }
  private twoBone(a: number, bn: number, cn: number, rest: Int16Array, tx: number, ty: number, tz: number) {
    const P = this.GP, Q = this.GQ, A = a * 3, Bn = bn * 3, Cn = cn * 3, F = this.rig.F; const hx = P[A], hy = P[A + 1], hz = P[A + 2], kx = P[Bn] - hx, ky = P[Bn + 1] - hy, kz = P[Bn + 2] - hz, sx = P[Cn] - P[Bn], sy = P[Cn + 1] - P[Bn + 1], sz = P[Cn + 2] - P[Bn + 2], la = Math.hypot(kx, ky, kz), lb = Math.hypot(sx, sy, sz); let dx = tx - hx, dy = ty - hy, dz = tz - hz; const d0 = Math.hypot(dx, dy, dz) || 1, c = Math.max(Math.abs(la - lb) + .02, Math.min((la + lb) * .998, d0)); dx /= d0; dy /= d0; dz /= d0;
    let k = kx * dx + ky * dy + kz * dz, bx = kx - dx * k + F[0] * .05, by = ky - dy * k, bz = kz - dz * k + F[2] * .05; k = bx * dx + by * dy + bz * dz; bx -= dx * k; by -= dy * k; bz -= dz * k; const bl = Math.hypot(bx, by, bz) || 1; bx /= bl; by /= bl; bz /= bl;
    const co = Math.max(-1, Math.min(1, (la * la + c * c - lb * lb) / (2 * la * c))), si = Math.sqrt(1 - co * co), nx = (dx * co + bx * si) * la, ny = (dy * co + by * si) * la, nz = (dz * co + bz * si) * la, ex = dx * c - nx, ey = dy * c - ny, ez = dz * c - nz;
    qarc(q1, 0, kx / la, ky / la, kz / la, nx / la, ny / la, nz / la); qmul(Q, a * 4, q1, 0, Q, a * 4); qarc(q1, 0, sx / lb, sy / lb, sz / lb, ex / lb, ey / lb, ez / lb); qmul(Q, bn * 4, q1, 0, Q, bn * 4);
    P[Bn] = hx + nx; P[Bn + 1] = hy + ny; P[Bn + 2] = hz + nz; P[Cn] = hx + dx * c; P[Cn + 1] = hy + dy * c; P[Cn + 2] = hz + dz * c; this.sub(rest); }
  private sub(list: Int16Array) { const { parent, restT, gscale } = this.rig, { GP, GQ, L } = this; for (let k = 0; k < list.length; k++) { const i = list[k], p = parent[i], i3 = i * 3; qmul(GQ, i * 4, GQ, p * 4, L, i * 4); const s = gscale[p]; qrot(GP, i3, GQ, p * 4, restT[i3] * s, restT[i3 + 1] * s, restT[i3 + 2] * s); GP[i3] += GP[p * 3]; GP[i3 + 1] += GP[p * 3 + 1]; GP[i3 + 2] += GP[p * 3 + 2]; } }

  matrices() {
    const { rig, GP, GQ, pose, n } = this, gs = rig.gscale; for (let i = 0; i < n; i++) m4.fromTRS(GP, GQ, gs[i], pose, i * 16, i * 3, i * 4);
    if (this.cut || this.only >= 0) { const col = (i: number, j: number) => { const o = i * 16, a = j * 3; for (let k = 0; k < 11; k++) pose[o + k] *= .0015; pose[o + 12] = GP[a]; pose[o + 13] = GP[a + 1]; pose[o + 14] = GP[a + 2]; };
      for (let b = 0; b < NB; b++) if (this.cut >> b & 1 && !(BPARENT[b] >= 0 && this.cut >> BPARENT[b] & 1)) { const d = b === B.head && rig.roleNode.neck >= 0 ? rig.roleNode.head : rig.driver[b], st = rig.subtree.get(rig.driver[b])!; for (let i = 0; i < n; i++) if (st[i]) col(i, d); }
      if (this.only >= 0) { const d = rig.driver[this.only], st = rig.subtree.get(d)!; for (let i = 0; i < n; i++) if (!st[i]) col(i, d); } }
    this.place(); }
  /** root transform only (LOD frames) */
  place() { const pose = this.pose; const I = this.inst; if (I) { const t = this.theta, c = Math.cos(t) * this.scale, s = Math.sin(t) * this.scale, M = I.transform; M[0] = c; M[1] = 0; M[2] = -s; M[3] = 0; M[4] = 0; M[5] = this.scale; M[6] = 0; M[7] = 0; M[8] = s; M[9] = 0; M[10] = c; M[11] = 0; M[12] = this.x; M[13] = this.y; M[14] = this.z; M[15] = 1; I.pose = pose; I.touch(); }
  }
  // ── ragdoll ────────────────────────────────────────────────────────────────
  private bodiesFrom(GQ: Float32Array, GP: Float32Array, x: number, y: number, z: number, yaw: number, P: Float64Array, Q: Float64Array) {
    const r = this.rig, th = yaw + r.fwdYaw, k = this.scale, c = Math.cos(th), s = Math.sin(th); q2[0] = 0; q2[1] = Math.sin(th / 2); q2[2] = 0; q2[3] = Math.cos(th / 2);
    for (let b = 0; b < NB; b++) { const d = r.driver[b], b3 = b * 3; qmulc(q1, 0, GQ, d * 4, r.bindQ, d * 4); qmul(Q, b * 4, q2, 0, q1, 0);
      if (b === 0) { qrot(v, 0, Q, 0, (r.com[0] - r.bindP[d * 3]) * k, (r.com[1] - r.bindP[d * 3 + 1]) * k, (r.com[2] - r.bindP[d * 3 + 2]) * k); const mx = GP[d * 3], my = GP[d * 3 + 1], mz = GP[d * 3 + 2]; P[0] = x + (mx * c + mz * s) * k + v[0]; P[1] = y + my * k + v[1]; P[2] = z + (-mx * s + mz * c) * k + v[2]; continue; }
      const a = BPARENT[b], a3 = a * 3, A = r.anchor, C2 = r.com; qrot(v, 0, Q, a * 4, (A[b3] - C2[a3]) * k, (A[b3 + 1] - C2[a3 + 1]) * k, (A[b3 + 2] - C2[a3 + 2]) * k); qrot(w3, 0, Q, b * 4, (C2[b3] - A[b3]) * k, (C2[b3 + 1] - A[b3 + 1]) * k, (C2[b3 + 2] - A[b3 + 2]) * k); P[b3] = P[a3] + v[0] + w3[0]; P[b3 + 1] = P[a3 + 1] + v[1] + w3[1]; P[b3 + 2] = P[a3 + 2] + v[2] + w3[2]; }
  }
  /** animated pose + velocities → ragdoll */
  toRagdoll(vel = 1, mask = (1 << NB) - 1): Ragdoll {
    const r = this.rag ??= new Ragdoll(this.rig); this.bodiesFrom(this.GQ, this.GP, this.x, this.y, this.z, this.yaw, r.P, r.Q);
    if (this.pdt > 1e-4) { this.bodiesFrom(this.GQp, this.GPp, this.px, this.py, this.pz, this.pyaw, pTmp, qTmp); const i = vel / this.pdt; for (let k = 0; k < NB * 3; k++) r.V[k] = Math.max(-7, Math.min(7, (r.P[k] - pTmp[k]) * i)); for (let b = 0; b < NB; b++) { const q = b * 4; qmulc(q1, 0, r.Q, q, qTmp as any, q); const s = q1[3] < 0 ? -2 * i : 2 * i; for (let k = 0; k < 3; k++) r.W[b * 3 + k] = Math.max(-9, Math.min(9, q1[k] * s)); } } else { r.V.fill(0); r.W.fill(0); }
    r.start(this.scale, mask & ~this.cut); return r;
  }
  /** ragdoll → skeleton (root follows the pelvis; yaw untouched) */
  fromRagdoll(dt: number, ground = 0) {
    const r = this.rag!, rig = this.rig, rn = rig.roleNode, { GQ, GP, L } = this, root = this.only >= 0 ? this.only : 0, d0 = rig.driver[root], k = this.scale, th = this.theta; void ground;
    this.x = r.P[root * 3]; this.z = r.P[root * 3 + 2]; this.y = r.P[root * 3 + 1] - (this.only >= 0 ? 0 : .3); q2[0] = 0; q2[1] = -Math.sin(th / 2); q2[2] = 0; q2[3] = Math.cos(th / 2);
    const db = drvBody(rig), relax = 1 - Math.exp(-5 * dt), N1 = rn.neck, S2 = rig.order;
    for (let o = 0; o < S2.length; o++) { const i = S2[o], p = rig.parent[i], i3 = i * 3, i4 = i * 4, b = db[i];
      if (b >= 0 && r.has(b)) { qmul(q1, 0, q2, 0, r.Q as any, b * 4); qmul(GQ, i4, q1, 0, rig.bindQ, i4); }
      else if (i === N1 && r.has(2) && r.has(3)) { qnlerp(q1, 0, r.Q as any, 8, r.Q as any, 12, .5); qmul(q1, 0, q2, 0, q1, 0); qmul(GQ, i4, q1, 0, rig.bindQ, i4); }
      else if (i !== rn.chest && i !== rn.spine1 && rig.subtree.get(rn.spine1)![i] && rig.boneBody[i] === 1 && r.has(2)) { qnlerp(q1, 0, r.Q as any, 4, r.Q as any, 8, .5); qmul(q1, 0, q2, 0, q1, 0); qmul(GQ, i4, q1, 0, rig.bindQ, i4); }
      else if (p >= 0) { if (rig.boneBody[i] >= 3 && dt > 0) qnlerp(L, i4, L, i4, rig.restQ, i4, relax); qmul(GQ, i4, GQ, p * 4, L, i4); } else { GQ[i4] = L[i4]; GQ[i4 + 1] = L[i4 + 1]; GQ[i4 + 2] = L[i4 + 2]; GQ[i4 + 3] = L[i4 + 3]; }
      if (i === d0) { qrot(v, 0, r.Q as any, root * 4, (rig.bindP[i3] - rig.com[root * 3]) * k, (rig.bindP[i3 + 1] - rig.com[root * 3 + 1]) * k, (rig.bindP[i3 + 2] - rig.com[root * 3 + 2]) * k); this.ptToModel(r.P[root * 3] + v[0], r.P[root * 3 + 1] + v[1], r.P[root * 3 + 2] + v[2], w3); GP[i3] = w3[0]; GP[i3 + 1] = w3[1]; GP[i3 + 2] = w3[2]; }
      else if (p < 0) { GP[i3] = rig.restT[i3]; GP[i3 + 1] = rig.restT[i3 + 1]; GP[i3 + 2] = rig.restT[i3 + 2]; }
      else { const s = rig.gscale[p]; qrot(GP, i3, GQ, p * 4, rig.restT[i3] * s, rig.restT[i3 + 1] * s, rig.restT[i3 + 2] * s); GP[i3] += GP[p * 3]; GP[i3 + 1] += GP[p * 3 + 1]; GP[i3 + 2] += GP[p * 3 + 2]; } }
    this.stamp++; this.have = false; this.matrices();
  }
  /** re-root at (x,y,z,yaw) keeping the world pose, and derive locals so clips can fade in from it */
  reroot(x: number, y: number, z: number, yaw: number) {
    const { rig, GQ, GP, L, n } = this, d = this.yaw - yaw; q1[0] = 0; q1[1] = Math.sin(d / 2); q1[2] = 0; q1[3] = Math.cos(d / 2); const wp = new Float32Array(3), H = rig.roleNode.hips; this.toWorld(GP[H * 3], GP[H * 3 + 1], GP[H * 3 + 2], wp);
    for (let i = 0; i < n; i++) qmul(GQ, i * 4, q1, 0, GQ, i * 4); for (let i = 0; i < n; i++) { const p = rig.parent[i]; if (p >= 0) { if (rig.parent[p] < 0 && p !== H) { L.set(rig.restQ.subarray(p * 4, p * 4 + 4), p * 4); qcmul(L, i * 4, rig.bindQ, p * 4, GQ, i * 4); } else qcmul(L, i * 4, GQ, p * 4, GQ, i * 4); } }
    this.x = x; this.y = y; this.z = z; this.yaw = yaw; this.ptToModel(wp[0], wp[1], wp[2], w3); this.hip.set(w3); this.have = false; this.locked[0] = this.locked[1] = false; this.lockW[0] = this.lockW[1] = 0; this.pelvisDrop = 0; this.off.fill(0); this.offV.fill(0); this.spr.fill(0);
  }
  /** world position of a node */
  node(i: number, o: Float32Array | number[]) { this.toWorld(this.GP[i * 3], this.GP[i * 3 + 1], this.GP[i * 3 + 2], o); }
}
const DB = new WeakMap<Rig, Int8Array>();
function drvBody(r: Rig) { let a = DB.get(r); if (!a) { a = new Int8Array(r.n).fill(-1); for (let b = 0; b < NB; b++) a[r.driver[b]] = b; DB.set(r, a); } return a; }
void fk; void qrotc;
