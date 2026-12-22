// XPBD rigid-body ragdoll (14 bodies, sub-stepped, 1 iteration): ball/hinge joints with cone+twist limits, angular muscles, cached world contact planes with friction, capsule self-collision, sleeping.
import type { PhysicsWorld, SurfaceKind, Vec3 } from '../contracts.ts';
import { NB, type JointDef, type Rig } from './rig.ts';


const PAIRS = new Uint8Array([5, 2, 7, 2, 5, 0, 7, 0, 5, 1, 7, 1, 8, 11, 9, 12, 9, 11, 12, 8, 5, 8, 5, 11, 7, 8, 7, 11, 5, 3, 7, 3, 3, 4, 3, 6, 5, 7, 10, 13, 9, 13, 12, 10, 8, 1, 11, 1, 8, 2, 11, 2]);
const NP = PAIRS.length / 2;
const G = -9.81, H = 1 / 900;
const t3 = new Float64Array(3), u3 = new Float64Array(3), a3 = new Float64Array(3), b3 = new Float64Array(3), c3 = new Float64Array(3), d3 = new Float64Array(3), q4 = new Float64Array(4), r4 = new Float64Array(4);
// monomorphic (Float64Array only) copies of the quaternion helpers: this is the hottest code in the module
function rot(o: Float64Array, q: Float64Array, i: number, x: number, y: number, z: number) { const a = q[i], b = q[i + 1], c = q[i + 2], w = q[i + 3], tx = 2 * (b * z - c * y), ty = 2 * (c * x - a * z), tz = 2 * (a * y - b * x); o[0] = x + w * tx + b * tz - c * ty; o[1] = y + w * ty + c * tx - a * tz; o[2] = z + w * tz + a * ty - b * tx; }
function mulc(o: Float64Array, a: Float64Array, ao: number, b: Float64Array, bo: number) { const ax = a[ao], ay = a[ao + 1], az = a[ao + 2], aw = a[ao + 3], bx = -b[bo], by = -b[bo + 1], bz = -b[bo + 2], bw = b[bo + 3]; o[0] = aw * bx + ax * bw + ay * bz - az * by; o[1] = aw * by - ax * bz + ay * bw + az * bx; o[2] = aw * bz + ax * by - ay * bx + az * bw; o[3] = aw * bw - ax * bx - ay * by - az * bz; }
function mul(o: Float64Array, a: Float64Array, ao: number, b: Float64Array, bo: number) { const ax = a[ao], ay = a[ao + 1], az = a[ao + 2], aw = a[ao + 3], bx = b[bo], by = b[bo + 1], bz = b[bo + 2], bw = b[bo + 3]; o[0] = aw * bx + ax * bw + ay * bz - az * by; o[1] = aw * by - ax * bz + ay * bw + az * bx; o[2] = aw * bz + ax * by - ay * bx + az * bw; o[3] = aw * bw - ax * bx - ay * by - az * bz; }
function log(o: Float64Array, q: Float64Array) { let x = q[0], y = q[1], z = q[2], w = q[3]; if (w < 0) { x = -x; y = -y; z = -z; w = -w; } const s = Math.sqrt(x * x + y * y + z * z), k = s < 1e-7 ? 2 : 2 * Math.atan2(s, w) / s; o[0] = x * k; o[1] = y * k; o[2] = z * k; }
const VP: Vec3 = [0, 0, 0];
export interface Collider { P: Float64Array; Q: Float64Array; rig: Rig; scale: number; cx: number; cy: number; cz: number; mask: number }
export interface Impact { speed: number; body: number; x: number; y: number; z: number; surface: SurfaceKind }

export class Ragdoll implements Collider {
  P = new Float64Array(NB * 3); Q = new Float64Array(NB * 4); V = new Float64Array(NB * 3); W = new Float64Array(NB * 3);
  private Pp = new Float64Array(NB * 3); private Qp = new Float64Array(NB * 4);
  mask = 0; scale = 1; cx = 0; cy = 0; cz = 0;
  /** muscle: stiffness multiplier per child body, target = relative orientation (parent→child) */
  tone = new Float64Array(NB); target = new Float64Array(NB * 4);
  /** extra joint range so an out-of-range starting pose relaxes instead of snapping; cone, lo, hi per joint */
  private slack = new Float64Array(NB * 3); private sink: Float64Array | null = null; private fresh = true;
  /** 0..1 anti-gravity on the trunk while the feet touch (staggering before the collapse) + upright torque */
  support = 0; upright = 0; drag = 0.12; mu = 0.75; damp = 1;
  asleep = false; age = 0; private calm = 0; feet = false; grounded = 0; private ke = 1e9; errJ = 0;
  // contacts: 2 planes per point
  private cn: Float64Array; private cd: Float64Array; private cOn: Uint8Array; surf: SurfaceKind = 'concrete';
  private w: Float64Array; private iw = new Float64Array(NB * 2); private wasOn: Uint8Array;
  impacts: Impact[] = []; maxErr = 0; pinned = -1; pin = new Float64Array(3); pinK = 0;
  water = -1e9;
  readonly rig: Rig;
  constructor(rig: Rig) {
    this.rig = rig; const n = rig.pts.length; this.cn = new Float64Array(n * 6); this.cd = new Float64Array(n * 2); this.cOn = new Uint8Array(n * 2); this.wasOn = new Uint8Array(n); this.w = new Float64Array(NB);
    for (let i = 0; i < NB; i++) { this.Q[i * 4 + 3] = 1; this.target[i * 4 + 3] = 1; }
  }
  has(b: number) { return (this.mask >> b & 1) === 1; }
  start(scale: number, mask: number) {
    this.scale = scale; this.mask = mask; this.asleep = false; this.age = 0; this.fresh = true; this.calm = 0; this.cOn.fill(0); this.wasOn.fill(1); this.support = this.upright = 0; this.tone.fill(0); this.drag = .12; this.damp = 1; this.impacts.length = 0; this.pinned = -1; this.water = -1e9;
    const r = this.rig, s2 = scale * scale, s3 = s2 * scale; for (let b = 0; b < NB; b++) { const m = r.mass[b] * s3; this.w[b] = 1 / m; this.iw[b * 2] = 1 / (r.it[b] * s3 * s2); this.iw[b * 2 + 1] = 1 / (r.ia[b] * s3 * s2); }
    for (let j = 1; j < NB; j++) { this.relax(j); const jd = r.joints[j]; if (this.has(j) && this.has(jd.a)) this.measure(jd, j); }
    this.axes(); this.bounds();
  }
  /** set target = current relative pose */
  relax(j: number) { const a = this.rig.joints[j].a, T = this.target, Q = this.Q; const o = j * 4; const x = -Q[a * 4], y = -Q[a * 4 + 1], z = -Q[a * 4 + 2], w = Q[a * 4 + 3], bx = Q[o], by = Q[o + 1], bz = Q[o + 2], bw = Q[o + 3]; T[o] = w * bx + x * bw + y * bz - z * by; T[o + 1] = w * by - x * bz + y * bw + z * bx; T[o + 2] = w * bz + x * by - y * bx + z * bw; T[o + 3] = w * bw - x * bx - y * by - z * bz; }
  private measure(jd: JointDef, j: number) { // initial limit violation → slack
    const Q = this.Q, a = jd.a * 4, b = j * 4, s = this.slack; s[j * 3] = s[j * 3 + 1] = s[j * 3 + 2] = 0;
    if (!jd.hinge) { rot(a3, Q, a, jd.cx[0], jd.cx[1], jd.cx[2]); rot(b3, Q, b, jd.ax[0], jd.ax[1], jd.ax[2]); const an = Math.acos(Math.max(-1, Math.min(1, a3[0] * b3[0] + a3[1] * b3[1] + a3[2] * b3[2]))); s[j * 3] = Math.max(0, an - jd.cone); }
    const ph = this.twist(jd, j); s[j * 3 + 1] = Math.max(0, jd.lo - ph); s[j * 3 + 2] = Math.max(0, ph - jd.hi);
  }
  /** signed angle between references about the (shared) axis; leaves the axis in d3 */
  private twist(jd: JointDef, j: number) {
    const Q = this.Q, a = jd.a * 4, b = j * 4; rot(a3, Q, a, jd.cx[0], jd.cx[1], jd.cx[2]); rot(b3, Q, b, jd.ax[0], jd.ax[1], jd.ax[2]);
    let nx = a3[0] + b3[0], ny = a3[1] + b3[1], nz = a3[2] + b3[2], l = Math.sqrt(nx * nx + ny * ny + nz * nz); if (l < .15) { d3[0] = b3[0]; d3[1] = b3[1]; d3[2] = b3[2]; return Math.max(jd.lo, Math.min(jd.hi, 0)); } nx /= l; ny /= l; nz /= l;
    rot(a3, Q, a, jd.pa[0], jd.pa[1], jd.pa[2]); rot(b3, Q, b, jd.px[0], jd.px[1], jd.px[2]);
    let k = a3[0] * nx + a3[1] * ny + a3[2] * nz; const ax = a3[0] - nx * k, ay = a3[1] - ny * k, az = a3[2] - nz * k; k = b3[0] * nx + b3[1] * ny + b3[2] * nz; const bx = b3[0] - nx * k, by = b3[1] - ny * k, bz = b3[2] - nz * k;
    d3[0] = nx; d3[1] = ny; d3[2] = nz; return Math.atan2((ay * bz - az * by) * nx + (az * bx - ax * bz) * ny + (ax * by - ay * bx) * nz, ax * bx + ay * by + az * bz);
  }
  /** world-space impulse (N·s) at a point */
  impulse(b: number, jx: number, jy: number, jz: number, px: number, py: number, pz: number) {
    if (!this.has(b)) return; this.wake(); const o = b * 3, V = this.V, w = this.w[b]; V[o] += jx * w; V[o + 1] += jy * w; V[o + 2] += jz * w;
    const rx = px - this.P[o], ry = py - this.P[o + 1], rz = pz - this.P[o + 2]; this.iinv(b, ry * jz - rz * jy, rz * jx - rx * jz, rx * jy - ry * jx, t3); const W = this.W; W[o] += t3[0]; W[o + 1] += t3[1]; W[o + 2] += t3[2];
  }
  wake() { this.asleep = false; this.calm = 0; if (this.age > 2) this.age = 2; }
  private U = new Float64Array(NB * 3); // world inertia axes, refreshed once per sub-step
  private axes() { const A = this.rig.axis, U = this.U; for (let b = 0; b < NB; b++) if (this.has(b)) { rot(u3, this.Q, b * 4, A[b * 3], A[b * 3 + 1], A[b * 3 + 2]); U[b * 3] = u3[0]; U[b * 3 + 1] = u3[1]; U[b * 3 + 2] = u3[2]; } }
  private iinv(b: number, x: number, y: number, z: number, o: Float64Array) { const U = this.U, bo = b * 3, ux = U[bo], uy = U[bo + 1], uz = U[bo + 2], wt = this.iw[b * 2], k = (ux * x + uy * y + uz * z) * (this.iw[b * 2 + 1] - wt); o[0] = x * wt + ux * k; o[1] = y * wt + uy * k; o[2] = z * wt + uz * k; }
  private spin(b: number, x: number, y: number, z: number) { const Q = this.Q, o = b * 4, qx = Q[o], qy = Q[o + 1], qz = Q[o + 2], qw = Q[o + 3]; x *= .5; y *= .5; z *= .5; Q[o] = qx + x * qw + y * qz - z * qy; Q[o + 1] = qy + y * qw + z * qx - x * qz; Q[o + 2] = qz + z * qw + x * qy - y * qx; Q[o + 3] = qw - x * qx - y * qy - z * qz; const l = 1 / Math.sqrt(Q[o] * Q[o] + Q[o + 1] * Q[o + 1] + Q[o + 2] * Q[o + 2] + Q[o + 3] * Q[o + 3]); Q[o] *= l; Q[o + 1] *= l; Q[o + 2] *= l; Q[o + 3] *= l; }
  /** rotate a and b apart by the rotation vector n*ang (applied to b), compliance alpha */
  private angular(a: number, b: number, nx: number, ny: number, nz: number, ang: number, alpha: number) {
    this.iinv(a, nx, ny, nz, a3); this.iinv(b, nx, ny, nz, b3); const wa = nx * a3[0] + ny * a3[1] + nz * a3[2], wb = nx * b3[0] + ny * b3[1] + nz * b3[2], k = ang / (wa + wb + alpha);
    this.spin(a, -a3[0] * k, -a3[1] * k, -a3[2] * k); this.spin(b, b3[0] * k, b3[1] * k, b3[2] * k);
  }
  private bounds() { const P = this.P; let x = 0, y = 0, z = 0, n = 0; for (let b = 0; b < NB; b++) if (this.has(b)) { x += P[b * 3]; y += P[b * 3 + 1]; z += P[b * 3 + 2]; n++; } if (n) { this.cx = x / n; this.cy = y / n; this.cz = z / n; } }
  private gather(phys: PhysicsWorld, dt: number, others: Collider[] | null) {
    const pts = this.rig.pts, S = this.scale, P = this.P, V = this.V; let on = 0; this.feet = false;
    const sink = (this.sink ??= new Float64Array(pts.length)), sk = Math.exp(-5 * dt); if (this.fresh) sink.fill(0); // points that start inside the ground are let out slowly instead of kicking the body up
    for (let i = 0; i < pts.length; i++) sink[i] = sink[i] > -.002 ? 0 : sink[i] * sk;
    for (let i = 0; i < pts.length; i++) { const p = pts[i], b = p.b; this.cOn[i * 2] = this.cOn[i * 2 + 1] = 0; if (!this.has(b)) continue; const o = b * 3; rot(t3, this.Q, b * 4, p.o[0] * S, p.o[1] * S, p.o[2] * S);
      const sp = Math.sqrt(V[o] * V[o] + V[o + 1] * V[o + 1] + V[o + 2] * V[o + 2]) + .3, r = p.r * S, m = Math.min(.45, sp * dt + .025), R = r + m; const x = P[o] + t3[0], y = P[o + 1] + t3[1], z = P[o + 2] + t3[2];
      VP[0] = x; VP[1] = y; VP[2] = z; const h = phys.collideSphere(VP, R);
      if (h) { let nx = h.pos[0] - x, ny = h.pos[1] - y, nz = h.pos[2] - z; const l = Math.sqrt(nx * nx + ny * ny + nz * nz); if (l > 1e-3) { nx /= l; ny /= l; nz /= l; } else { nx = h.normal[0]; ny = h.normal[1]; nz = h.normal[2]; }
        const c = i * 6; this.cn[c] = nx; this.cn[c + 1] = ny; this.cn[c + 2] = nz; const d = nx * h.pos[0] + ny * h.pos[1] + nz * h.pos[2] - R; this.cOn[i * 2] = 1; this.surf = h.surface; const g0 = nx * x + ny * y + nz * z - d - r; if (this.fresh) sink[i] = Math.min(0, g0); else sink[i] = g0 > sink[i] ? Math.min(0, g0) : sink[i]; this.cd[i * 2] = d + sink[i];
        const gap = g0 - sink[i], vn = V[o] * nx + V[o + 1] * ny + V[o + 2] * nz; if (gap < .03) { on++; if (b === 10 || b === 13) this.feet = true; } if (gap < -vn * dt + .004) { if (!this.wasOn[i] && vn < -1.2 && this.impacts.length < 4) this.impacts.push({ speed: -vn, body: b, x, y, z, surface: h.surface }); this.wasOn[i] = 1; } else if (gap > .06) this.wasOn[i] = 0; } else this.wasOn[i] = 0;
      if (others) for (const q of others) { if (q === this) continue; const ddx = q.cx - x, ddy = q.cy - y, ddz = q.cz - z; if (ddx * ddx + ddy * ddy + ddz * ddz > 1.6) continue; const rg = q.rig, s = q.scale; let best = m, bx = 0, by = 0, bz = 0, bd = 0;
        for (let k = 0; k < NB; k++) { if (!(q.mask >> k & 1)) continue; const ko = k * 3; rot(a3, q.Q, k * 4, rg.ea[ko] * s, rg.ea[ko + 1] * s, rg.ea[ko + 2] * s); rot(b3, q.Q, k * 4, rg.eb[ko] * s, rg.eb[ko + 1] * s, rg.eb[ko + 2] * s); const ax = q.P[ko] + a3[0], ay = q.P[ko + 1] + a3[1], az = q.P[ko + 2] + a3[2], ex = b3[0] - a3[0], ey = b3[1] - a3[1], ez = b3[2] - a3[2]; let t = ((x - ax) * ex + (y - ay) * ey + (z - az) * ez) / (ex * ex + ey * ey + ez * ez + 1e-9); t = t < 0 ? 0 : t > 1 ? 1 : t; const nx = x - ax - ex * t, ny = y - ay - ey * t, nz = z - az - ez * t, l = Math.sqrt(nx * nx + ny * ny + nz * nz) || 1e-6, rr = rg.rad[k] * s * .85, g = l - rr - r; if (g < best) { best = g; bx = nx / l; by = ny / l; bz = nz / l; if (by < 0) by = 0; const q2 = Math.sqrt(bx * bx + by * by + bz * bz) || 1; bx /= q2; by /= q2; bz /= q2; bd = bx * (ax + ex * t) + by * (ay + ey * t) + bz * (az + ez * t) + rr; } }
        if (best < m) { const c = i * 6 + 3; this.cn[c] = bx; this.cn[c + 1] = by; this.cn[c + 2] = bz; this.cd[i * 2 + 1] = bd; this.cOn[i * 2 + 1] = 1; if (best < .03) on++; } } }
    this.fresh = false;
    this.grounded = on;
  }
  step(phys: PhysicsWorld, dt: number, others: Collider[] | null = null, quality = 1) {
    if (this.asleep || dt <= 0) return; this.age += dt; const { P, Q, V, W, Pp, Qp, rig } = this, S = this.scale;
    this.gather(phys, dt, others);
    const n = Math.max(1, Math.min(20, Math.ceil(dt * quality * (this.ke > 350 ? 1.35 : this.age < .15 ? 1 : this.ke < 12 ? .45 : this.ke < 45 ? .65 : 1) / H - 1e-6))), h = dt / n, ih = 1 / h;
    for (let j = 0; j < NB * 3; j++) this.slack[j] *= Math.exp(-3.5 * dt);
    const settle = this.grounded > 5 && this.ke < 6 && this.support < .05 ? 5 * (1 - this.ke / 6) : 0, old = settle + (this.age > 3 ? Math.min(6, (this.age - 3) * 2) : 0), dl = Math.exp(-(this.drag + old) * h), da = Math.exp(-(this.drag * 2 + old) * h);
    let totalM = 0; for (let b = 0; b < NB; b++) if (this.has(b)) totalM += 1 / this.w[b];
    const trunk = (this.has(0) ? 1 / this.w[0] : 0) + (this.has(1) ? 1 / this.w[1] : 0) + (this.has(2) ? 1 / this.w[2] : 0), lift = this.feet && trunk ? -G * this.support * totalM / trunk : 0; this.maxErr = 0;
    for (let s = 0; s < n; s++) {
      for (let b = 0; b < NB; b++) { if (!this.has(b)) continue; const o = b * 3, q = b * 4;
        let g = G + (b < 3 ? lift : 0); if (P[o + 1] < this.water) { g *= .25; V[o] *= 1 - 3 * h; V[o + 1] *= 1 - 4 * h; V[o + 2] *= 1 - 3 * h; }
        V[o] *= dl; V[o + 1] = V[o + 1] * dl + g * h; V[o + 2] *= dl; W[o] *= da; W[o + 1] *= da; W[o + 2] *= da;
        if (this.upright > 0 && b < 3) { rot(t3, Q, q, 0, 1, 0); const k = this.upright * h; W[o] += t3[2] * -k; W[o + 2] += t3[0] * k; W[o] *= 1 - 3 * h * Math.min(1, this.upright * .05); W[o + 2] *= 1 - 3 * h * Math.min(1, this.upright * .05); }
        if (this.pinned === b) { V[o] += (this.pin[0] - P[o]) * this.pinK * h; V[o + 1] += (this.pin[1] - P[o + 1]) * this.pinK * h; V[o + 2] += (this.pin[2] - P[o + 2]) * this.pinK * h; }
        Pp[o] = P[o]; Pp[o + 1] = P[o + 1]; Pp[o + 2] = P[o + 2]; Qp[q] = Q[q]; Qp[q + 1] = Q[q + 1]; Qp[q + 2] = Q[q + 2]; Qp[q + 3] = Q[q + 3];
        P[o] += V[o] * h; P[o + 1] += V[o + 1] * h; P[o + 2] += V[o + 2] * h; this.spin(b, W[o] * h, W[o + 1] * h, W[o + 2] * h); }
      this.axes(); const h2 = 1 / (h * h);
      for (let j = 1; j < NB; j++) { const jd = rig.joints[j]; if (!this.has(j) || !this.has(jd.a)) continue; const T = this.tone[j] * jd.k * S * S; if (T > .02) this.muscle(jd, j, h2 / T); this.limits(jd, j); }
      this.selfCollide(h, S); this.contacts(h, S);
      for (let sw = this.ke > 250 ? 3 : 1; sw > 0; sw--) {
      for (let j = 1; j < NB; j++) { const jd = rig.joints[j]; if (this.has(j) && this.has(jd.a)) this.attach(jd.a, j, S); }
      for (let j = NB - 1; j > 0; j--) { const jd = rig.joints[j]; if (this.has(j) && this.has(jd.a)) this.attach(jd.a, j, S); } // symmetric positional sweeps keeps limbs from stretching under contact
      }
      for (let b = 0; b < NB; b++) { if (!this.has(b)) continue; const o = b * 3, q = b * 4; V[o] = (P[o] - Pp[o]) * ih; V[o + 1] = (P[o + 1] - Pp[o + 1]) * ih; V[o + 2] = (P[o + 2] - Pp[o + 2]) * ih; mulc(q4, Q, q, Qp, q); const k = q4[3] < 0 ? -2 * ih : 2 * ih; W[o] = q4[0] * k; W[o + 1] = q4[1] * k; W[o + 2] = q4[2] * k;
        const v2 = V[o] * V[o] + V[o + 1] * V[o + 1] + V[o + 2] * V[o + 2]; if (v2 > 324) { const c = 18 / Math.sqrt(v2); V[o] *= c; V[o + 1] *= c; V[o + 2] *= c; } const w2 = W[o] * W[o] + W[o + 1] * W[o + 1] + W[o + 2] * W[o + 2]; if (w2 > 625) { const c = 25 / Math.sqrt(w2); W[o] *= c; W[o + 1] *= c; W[o + 2] *= c; } }
      for (let j = 1; j < NB; j++) { const jd = rig.joints[j], a = jd.a; if (!this.has(j) || !this.has(a)) continue; const o = j * 3, p = a * 3; let x = W[o] - W[p], y = W[o + 1] - W[p + 1], z = W[o + 2] - W[p + 2]; const l = Math.sqrt(x * x + y * y + z * z); if (l < 1e-6) continue; x /= l; y /= l; z /= l;
        this.iinv(a, x, y, z, a3); this.iinv(j, x, y, z, b3); const w = x * (a3[0] + b3[0]) + y * (a3[1] + b3[1]) + z * (a3[2] + b3[2]), c = (jd.c * this.damp * (1 + 2.5 * Math.min(1, this.tone[j])) + old * .6) * S * S * h, k = l * c / (1 + c * w); W[p] += a3[0] * k; W[p + 1] += a3[1] * k; W[p + 2] += a3[2] * k; W[o] -= b3[0] * k; W[o + 1] -= b3[1] * k; W[o + 2] -= b3[2] * k; }
    }
    this.bounds();
    for (let j = 1; j < NB; j++) { const jd = rig.joints[j]; if (this.has(j) && this.has(jd.a)) { this.err(jd.a, j, S); const e = Math.sqrt(c3[0] * c3[0] + c3[1] * c3[1] + c3[2] * c3[2]) / (rig.len[j] * S); if (e > this.maxErr) { this.maxErr = e; this.errJ = j; } } }
    let mv = 0; for (let b = 0; b < NB; b++) if (this.has(b)) { const o = b * 3; mv = Math.max(mv, V[o] * V[o] + V[o + 1] * V[o + 1] + V[o + 2] * V[o + 2], .02 * (W[o] * W[o] + W[o + 1] * W[o + 1] + W[o + 2] * W[o + 2])); }
    if (!Number.isFinite(mv)) { this.recover(); return; }
    this.ke = this.energy();
    this.calm = mv < (this.age > 5 ? .02 : .006) && this.grounded > 0 ? this.calm + dt : 0; if (this.calm > .35 && this.age > .8 || this.age > 14) { this.asleep = true; V.fill(0); W.fill(0); }
  }
  private recover() { for (let i = 0; i < NB; i++) { for (let k = 0; k < 3; k++) { const o = i * 3 + k; if (!Number.isFinite(this.P[o])) this.P[o] = Number.isFinite(this.Pp[o]) ? this.Pp[o] : k ? 0 : this.cx; this.V[o] = this.W[o] = 0; } const q = i * 4; if (!Number.isFinite(this.Q[q] + this.Q[q + 1] + this.Q[q + 2] + this.Q[q + 3])) { this.Q[q] = this.Q[q + 1] = this.Q[q + 2] = 0; this.Q[q + 3] = 1; } } }
  private err(a: number, j: number, S: number) { const r = this.rig, o = j * 3, p = a * 3, A = r.anchor, C = r.com, P = this.P; rot(a3, this.Q, a * 4, (A[o] - C[p]) * S, (A[o + 1] - C[p + 1]) * S, (A[o + 2] - C[p + 2]) * S); rot(b3, this.Q, j * 4, (A[o] - C[o]) * S, (A[o + 1] - C[o + 1]) * S, (A[o + 2] - C[o + 2]) * S);
    c3[0] = P[o] + b3[0] - P[p] - a3[0]; c3[1] = P[o + 1] + b3[1] - P[p + 1] - a3[1]; c3[2] = P[o + 2] + b3[2] - P[p + 2] - a3[2]; }
  private attach(a: number, j: number, S: number) {
    this.err(a, j, S); const l = Math.sqrt(c3[0] * c3[0] + c3[1] * c3[1] + c3[2] * c3[2]); if (l < 1e-7) return; const nx = c3[0] / l, ny = c3[1] / l, nz = c3[2] / l, rax = a3[0], ray = a3[1], raz = a3[2], rbx = b3[0], rby = b3[1], rbz = b3[2];
    const cax = ray * nz - raz * ny, cay = raz * nx - rax * nz, caz = rax * ny - ray * nx, cbx = rby * nz - rbz * ny, cby = rbz * nx - rbx * nz, cbz = rbx * ny - rby * nx;
    this.iinv(a, cax, cay, caz, a3); this.iinv(j, cbx, cby, cbz, b3); const wa = this.w[a], wb = this.w[j], w = wa + wb + cax * a3[0] + cay * a3[1] + caz * a3[2] + cbx * b3[0] + cby * b3[1] + cbz * b3[2], k = l / w, P = this.P, o = j * 3, p = a * 3;
    P[p] += nx * k * wa; P[p + 1] += ny * k * wa; P[p + 2] += nz * k * wa; P[o] -= nx * k * wb; P[o + 1] -= ny * k * wb; P[o + 2] -= nz * k * wb;
    this.spin(a, a3[0] * k, a3[1] * k, a3[2] * k); this.spin(j, -b3[0] * k, -b3[1] * k, -b3[2] * k);
  }
  private muscle(jd: JointDef, j: number, alpha: number) { const Q = this.Q; mul(q4, Q, jd.a * 4, this.target, j * 4); mulc(r4, q4, 0, Q, j * 4); log(c3, r4); const l = Math.sqrt(c3[0] * c3[0] + c3[1] * c3[1] + c3[2] * c3[2]); if (l < 1e-5) return; this.angular(jd.a, j, c3[0] / l, c3[1] / l, c3[2] / l, l, alpha); }
  private limits(jd: JointDef, j: number) {
    const Q = this.Q, a = jd.a, s = this.slack;
    rot(a3, Q, a * 4, jd.cx[0], jd.cx[1], jd.cx[2]); rot(b3, Q, j * 4, jd.ax[0], jd.ax[1], jd.ax[2]);
    let nx = b3[1] * a3[2] - b3[2] * a3[1], ny = b3[2] * a3[0] - b3[0] * a3[2], nz = b3[0] * a3[1] - b3[1] * a3[0]; const sl = Math.sqrt(nx * nx + ny * ny + nz * nz), c = a3[0] * b3[0] + a3[1] * b3[1] + a3[2] * b3[2];
    if (sl > 1e-6) { const an = Math.atan2(sl, c), lim = jd.hinge ? 0 : jd.cone + s[j * 3]; if (an > lim) this.angular(a, j, nx / sl, ny / sl, nz / sl, an - lim, 0); }
    const ph = this.twist(jd, j), lo = jd.lo - s[j * 3 + 1], hi = jd.hi + s[j * 3 + 2], e = ph < lo ? lo - ph : ph > hi ? hi - ph : 0; if (e !== 0) this.angular(a, j, d3[0], d3[1], d3[2], Math.max(-.35, Math.min(.35, e)), 0);
  }
  private contacts(h: number, S: number) {
    const pts = this.rig.pts, { P, Q, Pp, Qp } = this, rec = 1.6 * h;
    for (let i = 0; i < pts.length; i++) for (let k = 0; k < 2; k++) { if (!this.cOn[i * 2 + k]) continue; const p = pts[i], b = p.b, o = b * 3, c = i * 6 + k * 3, nx = this.cn[c], ny = this.cn[c + 1], nz = this.cn[c + 2], r = p.r * S, d = this.cd[i * 2 + k] + r;
      rot(t3, Q, b * 4, p.o[0] * S, p.o[1] * S, p.o[2] * S); const g = nx * (P[o] + t3[0]) + ny * (P[o + 1] + t3[1]) + nz * (P[o + 2] + t3[2]) - d; if (g >= 0) continue;
      rot(c3, Qp, b * 4, p.o[0] * S, p.o[1] * S, p.o[2] * S); const gp = nx * (Pp[o] + c3[0]) + ny * (Pp[o + 1] + c3[1]) + nz * (Pp[o + 2] + c3[2]) - d, tgt = Math.min(0, gp + rec), dn = tgt - g; if (dn <= 0) continue;
      const rx = t3[0] - nx * r, ry = t3[1] - ny * r, rz = t3[2] - nz * r; const ln = this.push(b, nx, ny, nz, rx, ry, rz, dn, 1e9);
      // static/kinetic friction: undo tangential slip since the start of the sub-step, bounded by mu * normal correction
      rot(t3, Q, b * 4, p.o[0] * S, p.o[1] * S, p.o[2] * S); const qx = Q[b * 4], qp = b * 4; void qx; mulc(q4, Q, qp, Qp, qp); const sg = q4[3] < 0 ? -2 : 2, wx = q4[0] * sg, wy = q4[1] * sg, wz = q4[2] * sg;
      let dx = P[o] - Pp[o] + wy * rz - wz * ry, dy = P[o + 1] - Pp[o + 1] + wz * rx - wx * rz, dz = P[o + 2] - Pp[o + 2] + wx * ry - wy * rx; const dnn = dx * nx + dy * ny + dz * nz; dx -= nx * dnn; dy -= ny * dnn; dz -= nz * dnn; const l = Math.sqrt(dx * dx + dy * dy + dz * dz); if (l > 1e-8) this.push(b, -dx / l, -dy / l, -dz / l, rx, ry, rz, l, ln * this.mu); }
  }
  private push(b: number, nx: number, ny: number, nz: number, rx: number, ry: number, rz: number, c: number, maxL: number) { const x = ry * nz - rz * ny, y = rz * nx - rx * nz, z = rx * ny - ry * nx; this.iinv(b, x, y, z, a3); const w = this.w[b], k = Math.min(maxL, c / (w + x * a3[0] + y * a3[1] + z * a3[2])), P = this.P, o = b * 3; P[o] += nx * k * w; P[o + 1] += ny * k * w; P[o + 2] += nz * k * w; this.spin(b, a3[0] * k, a3[1] * k, a3[2] * k); return k; }
  private selfCollide(h: number, S: number) {
    const { P, Q } = this, r = this.rig, A = r.ea, E = r.eb; // capsule/capsule, soft (10% per sub-step) so it never fights the joints
    for (let i = 0; i < NP; i++) { const a = PAIRS[i * 2], b = PAIRS[i * 2 + 1]; if (!this.has(a) || !this.has(b)) continue; const o = a * 3, p = b * 3, R = (r.rad[a] + r.rad[b]) * S * .88, dx = P[o] - P[p], dy = P[o + 1] - P[p + 1], dz = P[o + 2] - P[p + 2], reach = (r.len[a] + r.len[b]) * .6 * S + R; if (dx * dx + dy * dy + dz * dz > reach * reach) continue;
      rot(a3, Q, a * 4, A[o] * S, A[o + 1] * S, A[o + 2] * S); rot(b3, Q, a * 4, E[o] * S, E[o + 1] * S, E[o + 2] * S); rot(c3, Q, b * 4, A[p] * S, A[p + 1] * S, A[p + 2] * S); rot(d3, Q, b * 4, E[p] * S, E[p + 1] * S, E[p + 2] * S);
      const ux = b3[0] - a3[0], uy = b3[1] - a3[1], uz = b3[2] - a3[2], vx = d3[0] - c3[0], vy = d3[1] - c3[1], vz = d3[2] - c3[2], wx = dx + a3[0] - c3[0], wy = dy + a3[1] - c3[1], wz = dz + a3[2] - c3[2];
      const uu = ux * ux + uy * uy + uz * uz + 1e-9, vv = vx * vx + vy * vy + vz * vz + 1e-9, uv = ux * vx + uy * vy + uz * vz, uw = ux * wx + uy * wy + uz * wz, vw = vx * wx + vy * wy + vz * wz, den = uu * vv - uv * uv; let s = den > 1e-7 ? (uv * vw - vv * uw) / den : .5; s = s < 0 ? 0 : s > 1 ? 1 : s; let t = (uv * s + vw) / vv; if (t < 0) { t = 0; s = -uw / uu; s = s < 0 ? 0 : s > 1 ? 1 : s; } else if (t > 1) { t = 1; s = (uv - uw) / uu; s = s < 0 ? 0 : s > 1 ? 1 : s; }
      let nx = wx + ux * s - vx * t, ny = wy + uy * s - vy * t, nz = wz + uz * s - vz * t; const l = Math.sqrt(nx * nx + ny * ny + nz * nz); if (l >= R || l < 1e-5) continue; nx /= l; ny /= l; nz /= l;
      const rax = a3[0] + ux * s, ray = a3[1] + uy * s, raz = a3[2] + uz * s, rbx = c3[0] + vx * t, rby = c3[1] + vy * t, rbz = c3[2] + vz * t, c = Math.min((R - l) * .1, 1.2 * h), wa = this.w[a], wb = this.w[b];
      const x1 = ray * nz - raz * ny, y1 = raz * nx - rax * nz, z1 = rax * ny - ray * nx, x2 = rby * nz - rbz * ny, y2 = rbz * nx - rbx * nz, z2 = rbx * ny - rby * nx; this.iinv(a, x1, y1, z1, a3); this.iinv(b, x2, y2, z2, b3); const k = c / (wa + wb + x1 * a3[0] + y1 * a3[1] + z1 * a3[2] + x2 * b3[0] + y2 * b3[1] + z2 * b3[2]);
      P[o] += nx * k * wa; P[o + 1] += ny * k * wa; P[o + 2] += nz * k * wa; P[p] -= nx * k * wb; P[p + 1] -= ny * k * wb; P[p + 2] -= nz * k * wb; this.spin(a, a3[0] * k, a3[1] * k, a3[2] * k); this.spin(b, -b3[0] * k, -b3[1] * k, -b3[2] * k); }
  }
  /** kinetic energy (J), for tests */
  energy() { let e = 0; for (let b = 0; b < NB; b++) if (this.has(b)) { const o = b * 3, V = this.V, W = this.W; e += .5 * (V[o] ** 2 + V[o + 1] ** 2 + V[o + 2] ** 2) / this.w[b] + .5 * (W[o] ** 2 + W[o + 1] ** 2 + W[o + 2] ** 2) / this.iw[b * 2]; } return e; }
}
