import type { Mat4, Quat, Vec3 } from '../contracts.ts';
export const DEG = Math.PI / 180;
export const clamp = (x: number, a: number, b: number) => (x < a ? a : x > b ? b : x);
export const lerp = (a: number, b: number, t: number) => a + (b - a) * t;
export const smooth = (a: number, b: number, x: number) => { const t = clamp((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t); };
/** frame-rate independent exponential approach */
export const damp = (a: number, b: number, lambda: number, dt: number) => lerp(a, b, 1 - Math.exp(-lambda * dt));
export const v3 = {
  add: (a: Vec3, b: Vec3): Vec3 => [a[0] + b[0], a[1] + b[1], a[2] + b[2]],
  sub: (a: Vec3, b: Vec3): Vec3 => [a[0] - b[0], a[1] - b[1], a[2] - b[2]],
  mul: (a: Vec3, s: number): Vec3 => [a[0] * s, a[1] * s, a[2] * s],
  mad: (a: Vec3, b: Vec3, s: number): Vec3 => [a[0] + b[0] * s, a[1] + b[1] * s, a[2] + b[2] * s],
  dot: (a: Vec3, b: Vec3) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2],
  cross: (a: Vec3, b: Vec3): Vec3 => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]],
  len: (a: Vec3) => Math.hypot(a[0], a[1], a[2]),
  dist: (a: Vec3, b: Vec3) => Math.hypot(a[0] - b[0], a[1] - b[1], a[2] - b[2]),
  norm: (a: Vec3): Vec3 => { const l = Math.hypot(a[0], a[1], a[2]) || 1; return [a[0] / l, a[1] / l, a[2] / l]; },
  lerp: (a: Vec3, b: Vec3, t: number): Vec3 => [lerp(a[0], b[0], t), lerp(a[1], b[1], t), lerp(a[2], b[2], t)],
};
export const quat = {
  ident: (): Quat => [0, 0, 0, 1],
  axis: (ax: Vec3, a: number): Quat => { const s = Math.sin(a / 2); return [ax[0] * s, ax[1] * s, ax[2] * s, Math.cos(a / 2)]; },
  mul: (a: Quat, b: Quat): Quat => [
    a[3] * b[0] + a[0] * b[3] + a[1] * b[2] - a[2] * b[1], a[3] * b[1] - a[0] * b[2] + a[1] * b[3] + a[2] * b[0],
    a[3] * b[2] + a[0] * b[1] - a[1] * b[0] + a[2] * b[3], a[3] * b[3] - a[0] * b[0] - a[1] * b[1] - a[2] * b[2]],
  conj: (q: Quat): Quat => [-q[0], -q[1], -q[2], q[3]],
  norm: (q: Quat): Quat => { const l = Math.hypot(q[0], q[1], q[2], q[3]) || 1; return [q[0] / l, q[1] / l, q[2] / l, q[3] / l]; },
  rot: (q: Quat, v: Vec3): Vec3 => { const u: Vec3 = [q[0], q[1], q[2]]; const t = v3.mul(v3.cross(u, v), 2); return v3.add(v3.add(v, v3.mul(t, q[3])), v3.cross(u, t)); },
  slerp: (a: Quat, b: Quat, t: number): Quat => {
    let d = a[0] * b[0] + a[1] * b[1] + a[2] * b[2] + a[3] * b[3]; const s = d < 0 ? -1 : 1; d *= s;
    let wa = 1 - t, wb = t; if (d < 0.9995) { const th = Math.acos(d), si = Math.sin(th); wa = Math.sin((1 - t) * th) / si; wb = Math.sin(t * th) / si; } wb *= s;
    return quat.norm([a[0] * wa + b[0] * wb, a[1] * wa + b[1] * wb, a[2] * wa + b[2] * wb, a[3] * wa + b[3] * wb]); },
  /** shortest arc from unit a to unit b */
  between: (a: Vec3, b: Vec3): Quat => { const d = v3.dot(a, b); if (d < -0.9999) { const ax = Math.abs(a[0]) < 0.9 ? v3.norm(v3.cross(a, [1, 0, 0])) : v3.norm(v3.cross(a, [0, 1, 0])); return quat.axis(ax, Math.PI); } const c = v3.cross(a, b); return quat.norm([c[0], c[1], c[2], 1 + d]); },
  /** yaw about +Y then pitch about local +X (camera looks down -Z) */
  yawPitch: (yaw: number, pitch: number, roll = 0): Quat => quat.mul(quat.mul(quat.axis([0, 1, 0], yaw), quat.axis([1, 0, 0], pitch)), quat.axis([0, 0, 1], roll)),
};
export const m4 = {
  create: (): Mat4 => { const m = new Float32Array(16); m[0] = m[5] = m[10] = m[15] = 1; return m; },
  mul: (a: ArrayLike<number>, b: ArrayLike<number>, out: Float32Array = new Float32Array(16), ao = 0, bo = 0, oo = 0): Float32Array => {
    for (let c = 0; c < 4; c++) { const b0 = b[bo + c * 4], b1 = b[bo + c * 4 + 1], b2 = b[bo + c * 4 + 2], b3 = b[bo + c * 4 + 3];
      const x = a[ao] * b0 + a[ao + 4] * b1 + a[ao + 8] * b2 + a[ao + 12] * b3, y = a[ao + 1] * b0 + a[ao + 5] * b1 + a[ao + 9] * b2 + a[ao + 13] * b3,
        z = a[ao + 2] * b0 + a[ao + 6] * b1 + a[ao + 10] * b2 + a[ao + 14] * b3, w = a[ao + 3] * b0 + a[ao + 7] * b1 + a[ao + 11] * b2 + a[ao + 15] * b3;
      T[c * 4] = x; T[c * 4 + 1] = y; T[c * 4 + 2] = z; T[c * 4 + 3] = w; }
    for (let i = 0; i < 16; i++) out[oo + i] = T[i]; return out; },
  fromTRS: (t: ArrayLike<number>, q: ArrayLike<number>, s: ArrayLike<number> | number = 1, out: Float32Array = new Float32Array(16), o = 0, to = 0, qo = 0, so = 0): Float32Array => {
    const x = q[qo], y = q[qo + 1], z = q[qo + 2], w = q[qo + 3], sx = typeof s === 'number' ? s : s[so], sy = typeof s === 'number' ? s : s[so + 1], sz = typeof s === 'number' ? s : s[so + 2];
    out[o] = (1 - 2 * (y * y + z * z)) * sx; out[o + 1] = 2 * (x * y + z * w) * sx; out[o + 2] = 2 * (x * z - y * w) * sx; out[o + 3] = 0;
    out[o + 4] = 2 * (x * y - z * w) * sy; out[o + 5] = (1 - 2 * (x * x + z * z)) * sy; out[o + 6] = 2 * (y * z + x * w) * sy; out[o + 7] = 0;
    out[o + 8] = 2 * (x * z + y * w) * sz; out[o + 9] = 2 * (y * z - x * w) * sz; out[o + 10] = (1 - 2 * (x * x + y * y)) * sz; out[o + 11] = 0;
    out[o + 12] = t[to]; out[o + 13] = t[to + 1]; out[o + 14] = t[to + 2]; out[o + 15] = 1; return out; },
  invert: (m: ArrayLike<number>, out: Float32Array = new Float32Array(16)): Float32Array => {
    const a = m, b00 = a[0] * a[5] - a[1] * a[4], b01 = a[0] * a[6] - a[2] * a[4], b02 = a[0] * a[7] - a[3] * a[4], b03 = a[1] * a[6] - a[2] * a[5], b04 = a[1] * a[7] - a[3] * a[5], b05 = a[2] * a[7] - a[3] * a[6],
      b06 = a[8] * a[13] - a[9] * a[12], b07 = a[8] * a[14] - a[10] * a[12], b08 = a[8] * a[15] - a[11] * a[12], b09 = a[9] * a[14] - a[10] * a[13], b10 = a[9] * a[15] - a[11] * a[13], b11 = a[10] * a[15] - a[11] * a[14];
    const d = 1 / (b00 * b11 - b01 * b10 + b02 * b09 + b03 * b08 - b04 * b07 + b05 * b06);
    const r = [(a[5] * b11 - a[6] * b10 + a[7] * b09) * d, (a[2] * b10 - a[1] * b11 - a[3] * b09) * d, (a[13] * b05 - a[14] * b04 + a[15] * b03) * d, (a[10] * b04 - a[9] * b05 - a[11] * b03) * d,
      (a[6] * b08 - a[4] * b11 - a[7] * b07) * d, (a[0] * b11 - a[2] * b08 + a[3] * b07) * d, (a[14] * b02 - a[12] * b05 - a[15] * b01) * d, (a[8] * b05 - a[10] * b02 + a[11] * b01) * d,
      (a[4] * b10 - a[5] * b08 + a[7] * b06) * d, (a[1] * b08 - a[0] * b10 - a[3] * b06) * d, (a[12] * b04 - a[13] * b02 + a[15] * b00) * d, (a[9] * b02 - a[8] * b04 - a[11] * b00) * d,
      (a[5] * b07 - a[4] * b09 - a[6] * b06) * d, (a[0] * b09 - a[1] * b07 + a[2] * b06) * d, (a[13] * b01 - a[12] * b03 - a[14] * b00) * d, (a[8] * b03 - a[9] * b01 + a[10] * b00) * d];
    for (let i = 0; i < 16; i++) out[i] = r[i]; return out; },
  point: (m: ArrayLike<number>, p: ArrayLike<number>, o = 0): Vec3 => [m[o] * p[0] + m[o + 4] * p[1] + m[o + 8] * p[2] + m[o + 12], m[o + 1] * p[0] + m[o + 5] * p[1] + m[o + 9] * p[2] + m[o + 13], m[o + 2] * p[0] + m[o + 6] * p[1] + m[o + 10] * p[2] + m[o + 14]],
  dir: (m: ArrayLike<number>, p: ArrayLike<number>, o = 0): Vec3 => [m[o] * p[0] + m[o + 4] * p[1] + m[o + 8] * p[2], m[o + 1] * p[0] + m[o + 5] * p[1] + m[o + 9] * p[2], m[o + 2] * p[0] + m[o + 6] * p[1] + m[o + 10] * p[2]],
  /** rotation part → quaternion (handles uniform scale) */
  toQuat: (m: ArrayLike<number>, o = 0): Quat => {
    const sx = Math.hypot(m[o], m[o + 1], m[o + 2]) || 1, sy = Math.hypot(m[o + 4], m[o + 5], m[o + 6]) || 1, sz = Math.hypot(m[o + 8], m[o + 9], m[o + 10]) || 1;
    const a = m[o] / sx, b = m[o + 1] / sx, c = m[o + 2] / sx, d = m[o + 4] / sy, e = m[o + 5] / sy, f = m[o + 6] / sy, g = m[o + 8] / sz, h = m[o + 9] / sz, i = m[o + 10] / sz, tr = a + e + i;
    if (tr > 0) { const s = Math.sqrt(tr + 1) * 2; return [(f - h) / s, (g - c) / s, (b - d) / s, s / 4]; }
    if (a > e && a > i) { const s = Math.sqrt(1 + a - e - i) * 2; return [s / 4, (d + b) / s, (g + c) / s, (f - h) / s]; }
    if (e > i) { const s = Math.sqrt(1 + e - a - i) * 2; return [(d + b) / s, s / 4, (h + f) / s, (g - c) / s]; }
    const s = Math.sqrt(1 + i - a - e) * 2; return [(g + c) / s, (h + f) / s, s / 4, (b - d) / s]; },
  /** reverse-Z infinite far perspective, WebGPU clip space (z: 1 at near → 0 at infinity) */
  perspRZ: (fovY: number, aspect: number, near: number, out: Float32Array = new Float32Array(16)): Float32Array => { const f = 1 / Math.tan(fovY / 2); out.fill(0); out[0] = f / aspect; out[5] = f; out[11] = -1; out[14] = near; return out; },
  /** standard-Z finite perspective (z 0..1) for shadow maps */
  persp: (fovY: number, aspect: number, n: number, f: number, out: Float32Array = new Float32Array(16)): Float32Array => { const t = 1 / Math.tan(fovY / 2); out.fill(0); out[0] = t / aspect; out[5] = t; out[10] = f / (n - f); out[11] = -1; out[14] = n * f / (n - f); return out; },
  lookDir: (pos: Vec3, dir: Vec3, up: Vec3 = [0, 1, 0]): Float32Array => { // view matrix
    const f = v3.norm(dir); if (Math.abs(v3.dot(f, up)) > 0.999) up = [1, 0, 0]; const r = v3.norm(v3.cross(f, up)), u = v3.cross(r, f);
    return new Float32Array([r[0], u[0], -f[0], 0, r[1], u[1], -f[1], 0, r[2], u[2], -f[2], 0, -v3.dot(r, pos), -v3.dot(u, pos), v3.dot(f, pos), 1]); },
};
const T = new Float32Array(16);
export const mulberry = (seed: number) => () => { seed |= 0; seed = (seed + 0x6d2b79f5) | 0; let t = Math.imul(seed ^ (seed >>> 15), 1 | seed); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };
