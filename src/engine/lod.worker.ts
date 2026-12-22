// Builds index-only LODs (same vertices, fewer triangles) off the main thread. Owner: engine-core
import { MeshoptSimplifier as M, type SimplifierFlags } from './vendor/meshopt_simplifier.js';
export interface LodPrim { pos: Float32Array; /** texture coordinates, `nuv` sets of 2 per vertex: how far a texture slides counts as deviation too */ uv: Float32Array; nuv: number; idx: Uint32Array; prune: boolean; /** piece of a larger surface: keep its rim so neighbours at another level still meet */ lock: boolean; /** the arrays may be moved to the worker */ own?: boolean; /** may disappear completely once it is smaller than the allowed deviation */ vanish?: boolean }
export interface LodJob { id: number; steps: number[]; prims: LodPrim[] }
export interface LodResult { id: number; prims: { idx: Uint32Array; err: number; /** which of the steps */ step: number }[][] }
/** hard edges and UV seams may merge once the deviation is ≥ 5 mm, otherwise split-normal props never simplify */
const flags = (p: LodPrim, s: number) => ['ErrorAbsolute', ...(p.prune ? ['Prune'] : []), ...(p.lock ? ['LockBorder'] : []), ...(s >= 0.005 ? ['Permissive'] : [])] as SimplifierFlags[];
/** metres per UV unit of each set, quartered: a texture may slip four times as far as the surface may move. Without this large triangles read foreign parts of an atlas */
const weights = (p: LodPrim) => { const n = p.nuv, A = new Float64Array(n), P = p.pos, U = p.uv; let S = 0; for (let t = 0; t < p.idx.length; t += 3) { const a = p.idx[t], b = p.idx[t + 1], c = p.idx[t + 2], x = P[b * 3] - P[a * 3], y = P[b * 3 + 1] - P[a * 3 + 1], z = P[b * 3 + 2] - P[a * 3 + 2], u = P[c * 3] - P[a * 3], v = P[c * 3 + 1] - P[a * 3 + 1], w = P[c * 3 + 2] - P[a * 3 + 2]; S += Math.hypot(y * w - z * v, z * u - x * w, x * v - y * u);
    for (let k = 0; k < n; k++) { const s = n * 2, i = a * s + k * 2, j = b * s + k * 2, l = c * s + k * 2; A[k] += Math.abs((U[j] - U[i]) * (U[l + 1] - U[i + 1]) - (U[j + 1] - U[i + 1]) * (U[l] - U[i])); } }
  return Array.from({ length: n * 2 }, (_, i) => (A[i >> 1] > 1e-9 ? 0.25 * Math.sqrt(S / A[i >> 1]) : 0)); };
const W = self as unknown as { onmessage: (e: MessageEvent<LodJob>) => void; postMessage(m: LodResult, t: Transferable[]): void };
W.onmessage = async e => {
  await M.ready; const out: LodResult = { id: e.data.id, prims: [] };
  for (const p of e.data.prims) { const l: { idx: Uint32Array; err: number; step: number }[] = []; let cur = p.idx, acc = 0; const w = p.nuv && cur.length >= 300 ? weights(p) : [];
    if (cur.length >= 300) for (let q = 0; q < e.data.steps.length; q++) { const s = e.data.steps[q], [idx, err] = p.nuv ? M.simplifyWithAttributes(cur, p.pos, 3, p.uv, p.nuv * 2, w, null, 0, s, flags(p, s)) : M.simplify(cur, p.pos, 3, 0, s, flags(p, s)); if (idx.length > cur.length * 0.8) continue; acc += Math.max(err, s * 0.5); if (idx.length < 3) { if (p.vanish) l.push({ idx: new Uint32Array(0), err: acc, step: q }); break; } cur = idx; l.push({ idx: new Uint32Array(idx), err: acc, step: q }); }
    out.prims.push(l); }
  W.postMessage(out, out.prims.flat().map(x => x.idx.buffer as ArrayBuffer));
};
