// Static level geometry. Every non-moving opaque surface of the level lives in ONE vertex buffer and ONE index buffer:
//  · architecture, trains and rarely repeated props are baked to world space, merged by material and cut into ~4 m cells. Cells of a material are
//    stored next to each other per LOD, so a run of visible cells is a single draw;
//  · props repeated often enough to matter for memory stay instanced (one draw per material and LOD);
//  · shadow maps ignore materials: a second index buffer holds all opaque casters per cell and LOD.
// Owner: engine-core. See docs/ENGINE.md → Static world
import type { Mat4 } from '../contracts.ts';
import type { GltfModel, GltfPrimitive } from './gltf.ts';
import { mapped } from './gpu.ts';
import type { LodPrim, LodResult } from './lod.worker.ts';
import { STEPS } from './lods.ts';
import { m4 } from './math.ts';
import { ATTR, packVertices, type Batch, type LodView, type MaterialGpu, type NodeInst, type Scene } from './scene.ts';

export interface StaticSource { model: GltfModel; mats: MaterialGpu[]; items: { xf: Mat4; page: number; cast: boolean }[] }
const CELL = 4, LV = STEPS.length + 1;
/** a model is instanced when merging its copies would cost more vertices than this */
const BAKE_MAX = 8000;
/** an unseen cell this small (indices) between two seen ones is drawn along: cheaper than a second draw */
const GAP = 1200;

interface Chunk { key: number; cast: boolean; lock: boolean; idx: Uint32Array[]; n: number; lods: { idx: Uint32Array; err: number }[] }
interface Group { mat: MaterialGpu; page: number; chunks: Map<string, Chunk> }
/** what the pipeline cache needs to know about a draw */
export type Look = Pick<Batch, 'skinned' | 'mask' | 'page'> & { prim: { mat: MaterialGpu } };
/** flat list of draws: look, first index, index count, first visible slot, instance count */
export class DrawBuf { d = new Uint32Array(5 * 512); n = 0; push(a: number, b: number, c: number, e: number, f: number) { if ((this.n + 1) * 5 > this.d.length) { const x = new Uint32Array(this.d.length * 2); x.set(this.d); this.d = x; } this.d.set([a, b, c, e, f], this.n++ * 5); } }

/** cells with their bounds and, per level, index range and deviation; `start`/`end` delimit the runs that may be joined */
class Cells {
  n = 0; b: Float32Array; first: Uint32Array; cnt: Uint32Array; err: Float32Array; occ: Uint8Array; occF: Int32Array;
  constructor(cap: number) { this.b = new Float32Array(cap * 6); this.first = new Uint32Array(cap * LV); this.cnt = new Uint32Array(cap * LV); this.err = new Float32Array(cap * LV); this.occ = new Uint8Array(cap); this.occF = new Int32Array(cap).fill(-1); }
}
interface Proto { looks: number[]; parts: { first: number[]; cnt: number[] }[]; err: number[]; min: number[]; max: number[]; sFirst: number[]; sCnt: number[]; slots: Uint32Array; b: Float32Array; scale: Float32Array; cast: Uint8Array; n: number; occ: Uint8Array; occF: Int32Array; masked: number[] }

export class World {
  ready = false; tris = 0; stats = { groups: 0, cells: 0, protos: 0, verts: 0, indexMB: 0, shadowIndexMB: 0, ms: 0 };
  pos!: GPUBuffer; attr!: GPUBuffer; idx!: GPUBuffer; sidx!: GPUBuffer; looks: Look[] = []; one = 0;
  private cells!: Cells; private groups: { look: number; a: number; e: number }[] = []; private nOpaque = 0; private sh!: Cells; private protos: Proto[] = []; private probe = { min: [0, 0, 0], max: [0, 0, 0], skinBase: -1 } as unknown as NodeInst; private lodTmp = new Uint8Array(4096);
  constructor(private dev: GPUDevice, private scene: Scene) {}

  async build(srcs: StaticSource[], simplify: (jobs: LodPrim[]) => Promise<LodResult['prims']>) {
    const t0 = performance.now(), solid = (s: StaticSource, p: GltfPrimitive) => !(s.mats[p.material] || s.mats[0]).blend;
    const list = srcs.map(s => { let v = 0; for (const nd of s.model.nodes) if (nd.mesh >= 0) for (const p of s.model.meshes[nd.mesh].primitives) if (solid(s, p)) v += p.position.length / 3; return { s, v, inst: s.items.length > 1 && v * s.items.length > BAKE_MAX }; }).filter(x => x.v);
    let nv = 0; for (const x of list) nv += x.inst ? x.v : x.v * x.s.items.length;
    const pos = new Float32Array(nv * 3), attr = new ArrayBuffer(nv * ATTR); let v0 = 0; const groups = new Map<string, Group>(), jobs: { c: Chunk; map: Uint32Array }[] = [], jobP: LodPrim[] = [];
    const group = (mat: MaterialGpu, page: number) => { const k = mat.id + '|' + page; let g = groups.get(k); if (!g) groups.set(k, (g = { mat, page, chunks: new Map() })); return g; };
    const emit = (s: StaticSource, xf: Mat4 | null, f: (p: GltfPrimitive, mat: MaterialGpu, base: number) => void) => { const M = new Float32Array(16); s.model.nodes.forEach((nd, ni) => { if (nd.mesh < 0) return; if (xf) m4.mul(xf, s.model.restPose, M, 0, ni * 16); else M.set(s.model.restPose.subarray(ni * 16, ni * 16 + 16)); for (const p of s.model.meshes[nd.mesh].primitives) { if (!solid(s, p)) continue; packVertices(p, pos, attr, v0, M); f(p, s.mats[p.material] || s.mats[0], v0); v0 += p.position.length / 3; } }); };
    const cellKey = (x: number, y: number, z: number) => { const r = x < -8.2 ? 0 : x > 8.2 ? 2 : 1, c = (a: number) => Math.max(0, Math.min(255, Math.floor(a / CELL) + 128)); return ((r * 256 + c(z)) * 256 + c(x)) * 256 + c(y); };   // west rooms, hall, east rooms; then along the hall
    const put = (g: Group, key: number, cast: boolean, lock: boolean, idx: Uint32Array) => { const k = `${key}|${+cast}${+lock}`; let c = g.chunks.get(k); if (!c) g.chunks.set(k, (c = { key, cast, lock, idx: [], n: 0, lods: [] })); c.idx.push(idx); c.n += idx.length; };
    const box = (idx: ArrayLike<number>) => { const mn = [1e9, 1e9, 1e9], mx = [-1e9, -1e9, -1e9]; for (let i = 0; i < idx.length; i++) for (let k = 0; k < 3; k++) { const x = pos[idx[i] * 3 + k]; if (x < mn[k]) mn[k] = x; if (x > mx[k]) mx[k] = x; } return { mn, mx }; };
    const shift = (ix: Uint32Array, base: number) => { const o = new Uint32Array(ix.length); for (let i = 0; i < o.length; i++) o[i] = ix[i] + base; return o; };
    const pr: { s: StaticSource; inst: true; chunks: Map<MaterialGpu, Chunk> }[] = [];
    for (const { s, inst } of list) {
      if (inst) { const chunks = new Map<MaterialGpu, Chunk>(); emit(s, null, (p, mat, base) => { let c = chunks.get(mat); if (!c) chunks.set(mat, (c = { key: 0, cast: true, lock: false, idx: [], n: 0, lods: [] })); c.idx.push(shift(p.indices, base)); c.n += p.indices.length; }); pr.push({ s, inst: true, chunks }); continue; }
      for (const it of s.items) emit(s, it.xf, (p, mat, base) => {
        const g = group(mat, it.page), idx = shift(p.indices, base), { mn, mx } = box(idx), ext = Math.max(mx[0] - mn[0], mx[1] - mn[1], mx[2] - mn[2]);
        if (ext < CELL * 1.5 || idx.length < 1800) { put(g, cellKey((mn[0] + mx[0]) / 2, (mn[1] + mx[1]) / 2, (mn[2] + mx[2]) / 2), it.cast, false, idx); return; }
        const cells = new Map<number, number[]>(); for (let t = 0; t < idx.length; t += 3) { const a = idx[t] * 3, b = idx[t + 1] * 3, c = idx[t + 2] * 3, k = cellKey((pos[a] + pos[b] + pos[c]) / 3, (pos[a + 1] + pos[b + 1] + pos[c + 1]) / 3, (pos[a + 2] + pos[b + 2] + pos[c + 2]) / 3); let q = cells.get(k); if (!q) cells.set(k, (q = [])); q.push(idx[t], idx[t + 1], idx[t + 2]); }
        for (const [k, q] of cells) put(g, k, it.cast, true, Uint32Array.from(q)); });
    }
    // LODs: every cell is simplified on its own, its rim locked when it was cut out of a larger surface
    const remap = new Int32Array(nv).fill(-1), aF = new Float32Array(attr), aU = new Uint16Array(attr), job = (c: Chunk, prune: boolean, lit: boolean) => { const all = new Uint32Array(c.n); let o = 0; for (const a of c.idx) { all.set(a, o); o += a.length; } c.idx = []; c.lods = [{ idx: all, err: 0 }]; if (c.n < 300) return;
      const map: number[] = [], loc = new Uint32Array(c.n); for (let i = 0; i < c.n; i++) { const g = all[i]; let l = remap[g]; if (l < 0) { l = remap[g] = map.length; map.push(g); } loc[i] = l; } const p = new Float32Array(map.length * 3); map.forEach((g, i) => { p[i * 3] = pos[g * 3]; p[i * 3 + 1] = pos[g * 3 + 1]; p[i * 3 + 2] = pos[g * 3 + 2]; remap[g] = -1; }); const nuv = lit ? 2 : 1, uv = new Float32Array(map.length * nuv * 2); map.forEach((g, i) => { const f = g * ATTR; uv[i * nuv * 2] = aF[(f >> 2) + 2]; uv[i * nuv * 2 + 1] = aF[(f >> 2) + 3]; if (lit) { uv[i * 4 + 2] = aU[(f >> 1) + 8] / 65535; uv[i * 4 + 3] = aU[(f >> 1) + 9] / 65535; } }); jobs.push({ c, map: Uint32Array.from(map) }); jobP.push({ pos: p, uv, nuv, idx: loc, prune, lock: c.lock, own: true, vanish: prune && !c.lock }); };
    const G = [...groups.values()].sort((a, b) => +a.mat.mask - +b.mat.mask || +a.mat.twoSided - +b.mat.twoSided || a.page - b.page || a.mat.id - b.mat.id);
    for (const g of G) for (const c of g.chunks.values()) job(c, !g.mat.mask, g.page >= 0); for (const p of pr) for (const [m, c] of p.chunks) job(c, !m.mask, false);
    const res = await simplify(jobP); jobs.forEach(({ c, map }, i) => { let k = 1; for (const l of res[i]) { while (k <= l.step) c.lods[k++] = c.lods[k - 2]; const x = new Uint32Array(l.idx.length); for (let q = 0; q < x.length; q++) x[q] = map[l.idx[q]]; c.lods[k++] = { idx: x, err: l.err }; } if (c.lods.length > 1) c.lods[0] = c.lods[1]; });   // level 1 (1.5 mm) is under a pixel from 0.6 m on: the full mesh is not kept
    const lod = (c: Chunk, l: number) => c.lods[Math.min(l, c.lods.length - 1)];

    // index buffer: material → level → cell
    let ni = 0; const allC = G.map(g => [...g.chunks.values()].sort((a, b) => a.key - b.key || +a.cast - +b.cast || +a.lock - +b.lock)); for (const cs of allC) for (const c of cs) for (let l = 0; l < LV; l++) ni += lod(c, l).idx.length; for (const p of pr) for (const c of p.chunks.values()) for (const l of c.lods) ni += l.idx.length;
    const I = new Uint32Array(ni); let o = 0; const C = (this.cells = new Cells(allC.reduce((a, c) => a + c.length, 0))); const caster = new Map<number, { c: Chunk[]; mn: number[]; mx: number[] }>();
    G.forEach((g, gi) => { const cs = allC[gi], a = C.n; this.looks.push({ skinned: false, mask: g.mat.mask, page: g.page, prim: { mat: g.mat } }); this.groups.push({ look: this.looks.length - 1, a, e: a + cs.length }); if (!g.mat.mask) this.nOpaque = gi + 1;
      cs.forEach((c, i) => { const { mn, mx } = box(c.lods[0].idx); C.b.set([...mn, ...mx], (a + i) * 6); this.tris += c.n / 3; if (c.cast && !g.mat.mask) { let q = caster.get(c.key); if (!q) caster.set(c.key, (q = { c: [], mn: [1e9, 1e9, 1e9], mx: [-1e9, -1e9, -1e9] })); q.c.push(c); for (let k = 0; k < 3; k++) { q.mn[k] = Math.min(q.mn[k], mn[k]); q.mx[k] = Math.max(q.mx[k], mx[k]); } } });
      let was = 0; for (let l = 0; l < LV; l++) { const size = cs.reduce((n, c) => n + lod(c, l).idx.length, 0), same = l > 0 && size > was * 0.9; /* a level that saves next to nothing points at the one before */ if (!same) was = size; cs.forEach((c, i) => { const k = (a + i) * LV + l; if (same) { C.first[k] = C.first[k - 1]; C.cnt[k] = C.cnt[k - 1]; C.err[k] = C.err[k - 1]; return; } const x = lod(c, l); I.set(x.idx, o); C.first[k] = o; C.cnt[k] = x.idx.length; C.err[k] = x.err; o += x.idx.length; }); } C.n += cs.length; });
    // shadow index buffer: level → cell, all opaque casters; starts at the 1.5 mm level (half a texel at arm's length)
    const keys = [...caster.keys()].sort((a, b) => a - b), S = (this.sh = new Cells(keys.length)); let ns = 0; for (const k of keys) for (const c of caster.get(k)!.c) for (let l = 1; l < LV; l++) ns += lod(c, l).idx.length; for (const p of pr) for (const [m, c] of p.chunks) if (!m.mask) for (let l = 1; l < LV; l++) ns += lod(c, l).idx.length;
    const J = new Uint32Array(ns); let so = 0; S.n = keys.length; keys.forEach((k, i) => { const q = caster.get(k)!; S.b.set([...q.mn, ...q.mx], i * 6); });
    let sw = 0; for (let l = 1; l < LV; l++) { let size = 0; for (const k of keys) for (const c of caster.get(k)!.c) size += lod(c, l).idx.length; const same = l > 1 && size > sw * 0.9; if (!same) sw = size; keys.forEach((k, i) => { const x = i * LV + l; if (same) { S.first[x] = S.first[x - 1]; S.cnt[x] = S.cnt[x - 1]; S.err[x] = S.err[x - 1]; return; } S.first[x] = so; for (const c of caster.get(k)!.c) { const d = lod(c, l); J.set(d.idx, so); so += d.idx.length; S.err[x] = Math.max(S.err[x], d.err); } S.cnt[x] = so - S.first[x]; }); } for (let i = 0; i < keys.length; i++) { const x = i * LV; S.first[x] = S.first[x + 1]; S.cnt[x] = S.cnt[x + 1]; }
    // instanced props
    for (const p of pr) { const n = p.s.items.length, P: Proto = { looks: [], parts: [], err: [], min: [1e9, 1e9, 1e9], max: [-1e9, -1e9, -1e9], sFirst: [], sCnt: [], slots: new Uint32Array(n), b: new Float32Array(n * 6), scale: new Float32Array(n), cast: new Uint8Array(n), n, occ: new Uint8Array(n), occF: new Int32Array(n).fill(-1), masked: [] };
      for (const [mat, c] of p.chunks) { this.looks.push({ skinned: false, mask: mat.mask, page: -1, prim: { mat } }); P.looks.push(this.looks.length - 1); if (mat.mask) P.masked.push(P.looks.length - 1); const part = { first: [] as number[], cnt: [] as number[] }, { mn, mx } = box(c.lods[0].idx); for (let k = 0; k < 3; k++) { P.min[k] = Math.min(P.min[k], mn[k]); P.max[k] = Math.max(P.max[k], mx[k]); }
        for (let l = 0; l < LV; l++) { if (l < c.lods.length && !(l && c.lods[l] === c.lods[l - 1])) { part.first[l] = o; I.set(c.lods[l].idx, o); o += c.lods[l].idx.length; } else part.first[l] = part.first[l - 1]; const d = lod(c, l); part.cnt[l] = d.idx.length; P.err[l] = Math.max(P.err[l] || 0, d.err); } P.parts.push(part); this.tris += c.n / 3 * n; }
      for (let l = 1; l < LV; l++) { P.sFirst[l] = so; for (const [m, c] of p.chunks) if (!m.mask) { const d = lod(c, l); J.set(d.idx, so); so += d.idx.length; } P.sCnt[l] = so - P.sFirst[l]; } P.sFirst[0] = P.sFirst[1]; P.sCnt[0] = P.sCnt[1];
      p.s.items.forEach((it, i) => { P.slots[i] = this.scene.staticSlot(it.xf); P.cast[i] = +it.cast; const W = it.xf; P.scale[i] = Math.max(Math.hypot(W[0], W[1], W[2]), Math.hypot(W[4], W[5], W[6]), Math.hypot(W[8], W[9], W[10])); for (let k = 0; k < 3; k++) { let c = W[12 + k], e = 0; for (let a = 0; a < 3; a++) { c += W[a * 4 + k] * (P.min[a] + P.max[a]) / 2; e += Math.abs(W[a * 4 + k]) * (P.max[a] - P.min[a]) / 2; } P.b[i * 6 + k] = c - e; P.b[i * 6 + 3 + k] = c + e; } });
      this.protos.push(P); this.lodTmp = this.lodTmp.length < n ? new Uint8Array(n) : this.lodTmp; }
    this.one = this.scene.staticSlot(m4.create());
    this.pos = mapped(this.dev, pos, GPUBufferUsage.VERTEX, 'world.pos'); this.attr = mapped(this.dev, new Uint8Array(attr), GPUBufferUsage.VERTEX, 'world.attr'); this.idx = mapped(this.dev, I.subarray(0, o), GPUBufferUsage.INDEX, 'world.index'); this.sidx = mapped(this.dev, J.subarray(0, so), GPUBufferUsage.INDEX, 'world.shadowIndex');
    this.stats = { groups: G.length, cells: C.n, protos: this.protos.length, verts: nv, indexMB: +(o * 4 / 1e6).toFixed(1), shadowIndexMB: +(so * 4 / 1e6).toFixed(1), ms: Math.round(performance.now() - t0) }; this.ready = true; this.scene.staticVersion++;
  }

  private hidden(f: number, i: number, o: { b: Float32Array; occ: Uint8Array; occF: Int32Array }, test: (n: NodeInst) => boolean) { if (o.occF[i] === f) return o.occ[i] === 1; const p = this.probe, k = i * 6; for (let a = 0; a < 3; a++) { p.min[a] = o.b[k + a]; p.max[a] = o.b[k + 3 + a]; } o.occF[i] = f; p.occF = -1; /* the caller caches its answer on the object */ const r = test(p); o.occ[i] = r ? 1 : 0; return r; }
  /** -1 = not seen, else the LOD level */
  private pick(b: Float32Array, k: number, pl: Float32Array, lv: LodView, r2: number, err: ArrayLike<number>, eo: number, scale: number, min: number): number {
    const x0 = b[k], y0 = b[k + 1], z0 = b[k + 2], x1 = b[k + 3], y1 = b[k + 4], z1 = b[k + 5];
    for (let i = 0; i < 20; i += 4) { const a = pl[i], e = pl[i + 1], c = pl[i + 2]; if (a * (a > 0 ? x1 : x0) + e * (e > 0 ? y1 : y0) + c * (c > 0 ? z1 : z0) + pl[i + 3] < 0) return -1; }
    const c = lv.c, cx = c[0], cy = c[1], cz = c[2], dx = cx < x0 ? x0 - cx : cx > x1 ? cx - x1 : 0, dy = cy < y0 ? y0 - cy : cy > y1 ? cy - y1 : 0, dz = cz < z0 ? z0 - cz : cz > z1 ? cz - z1 : 0, d2 = dx * dx + dy * dy + dz * dz; if (d2 > r2) return -1;
    const px = lv.k / Math.max(Math.sqrt(d2), 0.05), ex = x1 - x0, ey = y1 - y0, ez = z1 - z0; if (Math.sqrt(ex * ex + ey * ey + ez * ez) * 0.5 * px < lv.minPx) return -1;
    let l = min; const tol = this.scene.lodPx; while (l + 1 < LV && err[eo + l + 1] * scale * px < tol) l++; return l;
  }
  private runs(C: Cells, a: number, e: number, min: number, pl: Float32Array, lv: LodView, r2: number, frame: number, occ: ((n: NodeInst) => boolean) | null, look: number, out: DrawBuf, vis: number) {
    let rl = -1, rf = 0, re = 0; for (let i = a; i < e; i++) { let l = this.pick(C.b, i * 6, pl, lv, r2, C.err, i * LV, 1, min); if (l < 0 || (occ && this.hidden(frame, i, C, occ))) continue; const o = i * LV;
      // join: same level (or finer, when that costs next to nothing) and at most a few unseen triangles in between
      if (rl >= 0) { if (l > rl && C.cnt[o + rl] < 600) l = rl; if (l === rl && C.first[o + l] - re <= GAP) { re = C.first[o + l] + C.cnt[o + l]; continue; } if (re > rf) out.push(look, rf, re - rf, vis, 1); }
      rl = l; rf = C.first[o + l]; re = rf + C.cnt[o + l]; }
    if (rl >= 0 && re > rf) out.push(look, rf, re - rf, vis, 1);
  }
  private instanced(pl: Float32Array, lv: LodView, r2: number, frame: number, occ: ((n: NodeInst) => boolean) | null, shadow: boolean, out: DrawBuf, masked: DrawBuf) {
    const S = this.scene, T = this.lodTmp; for (const P of this.protos) { let hit = 0, used = 0; for (let i = 0; i < P.n; i++) { T[i] = 255; if (shadow && !P.cast[i]) continue; const l = this.pick(P.b, i * 6, pl, lv, r2, P.err, 0, P.scale[i], shadow ? 1 : 0); if (l < 0 || (occ && this.hidden(frame, i, P, occ))) continue; T[i] = l; used |= 1 << l; hit++; } if (!hit) continue;
      for (let l = 0; l < LV; l++) { if (!(used & (1 << l))) continue; const v = S.visN; for (let i = 0; i < P.n; i++) if (T[i] === l) S.visData[S.visN++] = P.slots[i]; const n = S.visN - v;
        if (shadow) { if (P.sCnt[l]) out.push(0, P.sFirst[l], P.sCnt[l], v, n); for (const k of P.masked) masked.push(P.looks[k], P.parts[k].first[l], P.parts[k].cnt[l], v, n); } else for (let k = 0; k < P.parts.length; k++) if (P.parts[k].cnt[l]) (this.looks[P.looks[k]].mask ? masked : out).push(P.looks[k], P.parts[k].first[l], P.parts[k].cnt[l], v, n); } }
  }
  /** camera view. Masked surfaces go to their own list: they are drawn last so hidden pixels never run them */
  collect(pl: Float32Array, lv: LodView, frame: number, occ: (n: NodeInst) => boolean, out: DrawBuf, masked: DrawBuf) { out.n = masked.n = 0; if (!this.ready) return; const S = this.scene, v = S.visN; S.visData[S.visN++] = this.one; this.groups.forEach((g, i) => this.runs(this.cells, g.a, g.e, 0, pl, lv, 1e12, frame, occ, g.look, i < this.nOpaque ? out : masked, v)); this.instanced(pl, lv, 1e12, frame, occ, false, out, masked); }
  /** casters for one shadow view: `out` indexes the shadow index buffer, `masked` the normal one */
  collectShadow(pl: Float32Array, lv: LodView, range: number, frame: number, occ: ((n: NodeInst) => boolean) | null, out: DrawBuf, masked: DrawBuf) { out.n = masked.n = 0; if (!this.ready) return; const S = this.scene, v = S.visN; S.visData[S.visN++] = this.one; this.runs(this.sh, 0, this.sh.n, 1, pl, lv, range * range, frame, occ, 0, out, v); for (let i = this.nOpaque; i < this.groups.length; i++) { const g = this.groups[i]; this.runs(this.cells, g.a, g.e, 0, pl, lv, range * range, frame, null, g.look, masked, v); } this.instanced(pl, lv, range * range, frame, occ, true, out, masked); }
  bind(p: GPURenderPassEncoder, shadow: boolean) { p.setVertexBuffer(0, this.pos); p.setVertexBuffer(1, this.attr); p.setIndexBuffer(shadow ? this.sidx : this.idx, 'uint32'); }
}
