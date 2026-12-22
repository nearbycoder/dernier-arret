// Clip sampling / blending on local TRS pose buffers. Pose layout: 10 floats per node (t3 r4 s3).
import type { GltfClip, GltfModel } from './gltf.ts';
import { m4 } from './math.ts';
export type Pose = Float32Array;
export const PS = 10;
export function restLocal(m: GltfModel): Pose { const p = new Float32Array(m.nodes.length * PS); m.nodes.forEach((n, i) => { p.set(n.t, i * PS); p.set(n.r, i * PS + 3); p.set(n.s, i * PS + 7); }); return p; }
/** Overwrites animated channels in `out` (start from restLocal copy). `t` clamped, or wrapped if loop. */
export function sampleClip(clip: GltfClip, t: number, out: Pose, loop = false) {
  t = loop ? ((t % clip.duration) + clip.duration) % clip.duration : Math.min(Math.max(t, 0), clip.duration);
  for (const c of clip.channels) { const T = c.times, n = c.path === 'r' ? 4 : 3, o = c.node * PS + (c.path === 't' ? 0 : c.path === 'r' ? 3 : 7), V = c.values;
    let lo = 0, hi = T.length - 1; if (t >= T[hi]) lo = hi; else while (hi - lo > 1) { const mid = (lo + hi) >> 1; if (T[mid] <= t) lo = mid; else hi = mid; }
    if (lo >= T.length - 1 || c.step || t <= T[0]) { const k = t <= T[0] ? 0 : lo; for (let i = 0; i < n; i++) out[o + i] = V[k * n + i]; continue; }
    const f = (t - T[lo]) / (T[lo + 1] - T[lo] || 1), a = lo * n, b = a + n;
    if (n === 3) for (let i = 0; i < 3; i++) out[o + i] = V[a + i] + (V[b + i] - V[a + i]) * f; else nlerp(V, a, V, b, f, out, o); } }
function nlerp(A: ArrayLike<number>, a: number, B: ArrayLike<number>, b: number, f: number, out: Float32Array, o: number) { const s = A[a] * B[b] + A[a + 1] * B[b + 1] + A[a + 2] * B[b + 2] + A[a + 3] * B[b + 3] < 0 ? -f : f, g = 1 - f; const x = A[a] * g + B[b] * s, y = A[a + 1] * g + B[b + 1] * s, z = A[a + 2] * g + B[b + 2] * s, w = A[a + 3] * g + B[b + 3] * s, l = 1 / (Math.hypot(x, y, z, w) || 1); out[o] = x * l; out[o + 1] = y * l; out[o + 2] = z * l; out[o + 3] = w * l; }
/** out = lerp(a,b,w) ; optional per-node mask */
export function blendPose(a: Pose, b: Pose, w: number, out: Pose, mask?: Float32Array) { for (let i = 0, n = a.length / PS; i < n; i++) { const o = i * PS, k = mask ? w * mask[i] : w; for (const q of [0, 1, 2, 7, 8, 9]) out[o + q] = a[o + q] + (b[o + q] - a[o + q]) * k; nlerp(a, o + 3, b, o + 3, k, out, o + 3); } }
/** local TRS → model-space matrices (nodes*16), suitable for ModelInstance.pose */
export function localToModel(m: GltfModel, p: Pose, out: Float32Array) { for (const i of m.order) { m4.fromTRS(p, p, p, L, 0, i * PS, i * PS + 3, i * PS + 7); const par = m.nodes[i].parent; if (par < 0) out.set(L, i * 16); else m4.mul(out, L, out, par * 16, 0, i * 16); } }
const L = new Float32Array(16);
