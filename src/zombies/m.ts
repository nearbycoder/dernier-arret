// Allocation-free scalar math on flat arrays (offset based). q = xyzw.
export type Arr = Float32Array | Float64Array | number[];
export function qmul(o: Arr, oo: number, a: Arr, ao: number, b: Arr, bo: number) {
  const ax = a[ao], ay = a[ao + 1], az = a[ao + 2], aw = a[ao + 3], bx = b[bo], by = b[bo + 1], bz = b[bo + 2], bw = b[bo + 3];
  o[oo] = aw * bx + ax * bw + ay * bz - az * by; o[oo + 1] = aw * by - ax * bz + ay * bw + az * bx;
  o[oo + 2] = aw * bz + ax * by - ay * bx + az * bw; o[oo + 3] = aw * bw - ax * bx - ay * by - az * bz;
}
/** o = conj(a) * b */
export function qcmul(o: Arr, oo: number, a: Arr, ao: number, b: Arr, bo: number) {
  const ax = -a[ao], ay = -a[ao + 1], az = -a[ao + 2], aw = a[ao + 3], bx = b[bo], by = b[bo + 1], bz = b[bo + 2], bw = b[bo + 3];
  o[oo] = aw * bx + ax * bw + ay * bz - az * by; o[oo + 1] = aw * by - ax * bz + ay * bw + az * bx;
  o[oo + 2] = aw * bz + ax * by - ay * bx + az * bw; o[oo + 3] = aw * bw - ax * bx - ay * by - az * bz;
}
/** o = a * conj(b) */
export function qmulc(o: Arr, oo: number, a: Arr, ao: number, b: Arr, bo: number) {
  const ax = a[ao], ay = a[ao + 1], az = a[ao + 2], aw = a[ao + 3], bx = -b[bo], by = -b[bo + 1], bz = -b[bo + 2], bw = b[bo + 3];
  o[oo] = aw * bx + ax * bw + ay * bz - az * by; o[oo + 1] = aw * by - ax * bz + ay * bw + az * bx;
  o[oo + 2] = aw * bz + ax * by - ay * bx + az * bw; o[oo + 3] = aw * bw - ax * bx - ay * by - az * bz;
}
export function qrot(o: Arr, oo: number, q: Arr, qo: number, x: number, y: number, z: number) {
  const a = q[qo], b = q[qo + 1], c = q[qo + 2], w = q[qo + 3], tx = 2 * (b * z - c * y), ty = 2 * (c * x - a * z), tz = 2 * (a * y - b * x);
  o[oo] = x + w * tx + b * tz - c * ty; o[oo + 1] = y + w * ty + c * tx - a * tz; o[oo + 2] = z + w * tz + a * ty - b * tx;
}
export function qrotc(o: Arr, oo: number, q: Arr, qo: number, x: number, y: number, z: number) {
  const a = -q[qo], b = -q[qo + 1], c = -q[qo + 2], w = q[qo + 3], tx = 2 * (b * z - c * y), ty = 2 * (c * x - a * z), tz = 2 * (a * y - b * x);
  o[oo] = x + w * tx + b * tz - c * ty; o[oo + 1] = y + w * ty + c * tx - a * tz; o[oo + 2] = z + w * tz + a * ty - b * tx;
}
export function qnorm(q: Arr, o: number) { const l = 1 / (Math.sqrt(q[o] * q[o] + q[o + 1] * q[o + 1] + q[o + 2] * q[o + 2] + q[o + 3] * q[o + 3]) || 1); q[o] *= l; q[o + 1] *= l; q[o + 2] *= l; q[o + 3] *= l; }
/** o = nlerp(a,b,t), shortest path */
export function qnlerp(o: Arr, oo: number, a: Arr, ao: number, b: Arr, bo: number, t: number) {
  const d = a[ao] * b[bo] + a[ao + 1] * b[bo + 1] + a[ao + 2] * b[bo + 2] + a[ao + 3] * b[bo + 3], s = d < 0 ? -t : t, g = 1 - t;
  const x = a[ao] * g + b[bo] * s, y = a[ao + 1] * g + b[bo + 1] * s, z = a[ao + 2] * g + b[bo + 2] * s, w = a[ao + 3] * g + b[bo + 3] * s, l = 1 / (Math.sqrt(x * x + y * y + z * z + w * w) || 1);
  o[oo] = x * l; o[oo + 1] = y * l; o[oo + 2] = z * l; o[oo + 3] = w * l;
}
/** rotation vector → quaternion */
export function qexp(o: Arr, oo: number, x: number, y: number, z: number) {
  const a = Math.sqrt(x * x + y * y + z * z); if (a < 1e-8) { o[oo] = x * .5; o[oo + 1] = y * .5; o[oo + 2] = z * .5; o[oo + 3] = 1; return; }
  const s = Math.sin(a * .5) / a; o[oo] = x * s; o[oo + 1] = y * s; o[oo + 2] = z * s; o[oo + 3] = Math.cos(a * .5);
}
/** quaternion → rotation vector (shortest) */
export function qlog(o: Arr, oo: number, q: Arr, qo: number) {
  let x = q[qo], y = q[qo + 1], z = q[qo + 2], w = q[qo + 3]; if (w < 0) { x = -x; y = -y; z = -z; w = -w; }
  const s = Math.sqrt(x * x + y * y + z * z), k = s < 1e-7 ? 2 : 2 * Math.atan2(s, w) / s; o[oo] = x * k; o[oo + 1] = y * k; o[oo + 2] = z * k;
}
/** shortest arc between two unit vectors */
export function qarc(o: Arr, oo: number, ax: number, ay: number, az: number, bx: number, by: number, bz: number) {
  const d = ax * bx + ay * by + az * bz;
  if (d < -0.9999) { let x = 0, y = az, z = -ay; if (y * y + z * z < 1e-4) { x = -az; y = 0; z = ax; } const l = 1 / Math.hypot(x, y, z); o[oo] = x * l; o[oo + 1] = y * l; o[oo + 2] = z * l; o[oo + 3] = 0; return; }
  o[oo] = ay * bz - az * by; o[oo + 1] = az * bx - ax * bz; o[oo + 2] = ax * by - ay * bx; o[oo + 3] = 1 + d; qnorm(o, oo);
}
/** 1D value noise in [-1,1], C1 continuous; `s` = seed */
export function noise1(t: number, s: number) {
  const i = Math.floor(t), f = t - i, u = f * f * (3 - 2 * f); return hash1(i, s) * (1 - u) + hash1(i + 1, s) * u;
}
function hash1(i: number, s: number) { let h = Math.imul(i, 374761393) + Math.imul(s | 0, 668265263) | 0; h = Math.imul(h ^ (h >>> 13), 1274126177); return ((h ^ (h >>> 16)) >>> 0) / 2147483648 - 1; }
export const wrapPi = (a: number) => { a = (a + Math.PI) % (Math.PI * 2); return (a < 0 ? a + Math.PI * 2 : a) - Math.PI; };
