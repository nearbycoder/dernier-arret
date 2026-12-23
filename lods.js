// Pool of mesh-simplification workers (meshoptimizer, vendored). Blood sends one blob of jobs and gets one blob of levels back.
// in : u32 steps, f32 step[steps], u32 prims, then per prim: u32 verts, uvSets, indices, flags (1 prune, 2 lock rim, 4 may vanish); f32 pos[verts*3], uv[verts*uvSets*2]; u32 idx[indices]
// out: per prim: u32 levels, then per level: u32 step, f32 deviation, u32 indices, u32 idx[indices]. A prim whose worker failed has 0 levels.
const MAX = Math.max(2, Math.min(4, ((globalThis.navigator?.hardwareConcurrency) || 4) >> 1)), idle = [], q = []; let n = 0, id = 0;
function pump() { while (q.length) { let w = idle.pop(); if (!w) { if (n >= MAX) return; n++; w = new Worker(new URL('./lod.worker.js', import.meta.url), { type: 'module' }); } start(w, q.shift()); } }
function start(w, j) {
  let over = false; const end = (r, ok) => { if (over) return; over = true; clearTimeout(t); if (ok) idle.push(w); else { w.terminate(); n--; } j.done(r); pump(); };
  const t = setTimeout(() => { console.error('[engine] LOD worker timed out: full detail kept'); end([], false); }, 30000);
  w.onmessage = e => end(e.data.prims, true); w.onerror = e => { console.error('[engine] LOD worker', e.message); end([], false); };
  w.postMessage({ id: ++id, steps: j.steps, prims: j.prims }, j.prims.flatMap(p => [p.pos.buffer, p.idx.buffer, p.uv.buffer]));
}
export async function runLods(b) {
  const B = b.buffer, U = new Uint32Array(B, b.byteOffset, b.byteLength >> 2), F = new Float32Array(B, b.byteOffset, b.byteLength >> 2); let o = 0;
  const ns = U[o++], steps = [...F.subarray(o, o += ns)], np = U[o++], prims = [];
  for (let i = 0; i < np; i++) { const nv = U[o++], nuv = U[o++], ni = U[o++], f = U[o++]; prims.push({ pos: F.slice(o, o += nv * 3), uv: F.slice(o, o += nv * nuv * 2), nuv, idx: U.slice(o, o += ni), prune: !!(f & 1), lock: !!(f & 2), vanish: !!(f & 4), own: true }); }
  const out = new Array(np), jobs = []; let a = 0, w = 0;
  for (let i = 0; i < np; i++) { w += prims[i].idx.length; if (w < 150000 && i < np - 1) continue; const s = a, part = prims.slice(a, i + 1); a = i + 1; w = 0; jobs.push(new Promise(ok => q.push({ steps, prims: part, done: r => { part.forEach((_, k) => (out[s + k] = r[k] || [])); ok(); } }))); }
  pump(); await Promise.all(jobs);
  let size = 0; for (const p of out) { size++; for (const l of p) size += 3 + l.idx.length; }
  const R = new Uint32Array(size), RF = new Float32Array(R.buffer); o = 0; for (const p of out) { R[o++] = p.length; for (const l of p) { R[o++] = l.step; RF[o++] = l.err; R[o++] = l.idx.length; R.set(l.idx, o); o += l.idx.length; } }
  return new Uint8Array(R.buffer);
}
/** the workers are only needed while loading */
export function closeLods() { for (const w of idle) w.terminate(); n -= idle.length; idle.length = 0; }
