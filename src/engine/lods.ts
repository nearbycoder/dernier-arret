// Pool of LOD workers. Owner: engine-core
import { errOnce } from './gpu.ts';
import type { LodJob, LodPrim, LodResult } from './lod.worker.ts';
/** allowed deviation per level, metres; the engine picks the level whose deviation stays under about a pixel. Level k uses STEPS[k − 1], level 0 is the full mesh */
export const STEPS = [0.0015, 0.005, 0.016, 0.05, 0.15];
export class LodPool {
  private idle: Worker[] = []; private n = 0; private q: { prims: LodPrim[]; done: (r: LodResult['prims']) => void }[] = []; private id = 0; pending = 0;
  constructor(private max = Math.max(2, Math.min(4, (navigator.hardwareConcurrency || 4) >> 1))) {}
  /** results come back in order; a prim whose worker failed keeps full detail */
  async run(prims: LodPrim[]): Promise<LodResult['prims']> {
    const out: LodResult['prims'] = new Array(prims.length), jobs: Promise<void>[] = []; this.pending++; let a = 0, w = 0;
    for (let i = 0; i < prims.length; i++) { w += prims[i].idx.length; if (w < 150000 && i < prims.length - 1) continue; const s = a, part = prims.slice(a, i + 1); a = i + 1; w = 0; jobs.push(new Promise(ok => { this.q.push({ prims: part, done: r => { part.forEach((_, k) => (out[s + k] = r[k] || [])); ok(); } }); })); }
    this.pump(); try { await Promise.all(jobs); } finally { this.pending--; } return out;
  }
  private pump() { while (this.q.length) { let w = this.idle.pop(); if (!w) { if (this.n >= this.max) return; this.n++; w = new Worker(new URL('./lod.worker.ts', import.meta.url), { type: 'module' }); } this.start(w, this.q.shift()!); } }
  private start(w: Worker, j: { prims: LodPrim[]; done: (r: LodResult['prims']) => void }) {
    let over = false; const end = (r: LodResult['prims'], ok: boolean) => { if (over) return; over = true; clearTimeout(t); if (ok) this.idle.push(w); else { w.terminate(); this.n--; } j.done(r); this.pump(); };
    const t = setTimeout(() => { errOnce('lod', '[engine] LOD worker timed out: full detail kept'); end([], false); }, 30000);
    w.onmessage = (e: MessageEvent<LodResult>) => end(e.data.prims, true); w.onerror = e => { errOnce('lod', '[engine] LOD worker', e.message); end([], false); };
    w.postMessage({ id: ++this.id, steps: STEPS, prims: j.prims } satisfies LodJob, j.prims.flatMap(p => (p.own ? [p.pos.buffer, p.idx.buffer, p.uv.buffer] : [])) as Transferable[]);
  }
  /** the workers are only needed while loading */
  close() { for (const w of this.idle) w.terminate(); this.n -= this.idle.length; this.idle = []; }
}
