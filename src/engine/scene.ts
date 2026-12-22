// Models on the GPU, instances, culling + batching, GPU skinning. Owner: engine-core
import type { Mat4, ModelInstance } from '../contracts.ts';
import type { GltfMaterial, GltfModel, GltfPrimitive } from './gltf.ts';
import { m4 } from './math.ts';
import { errOnce, GrowBuf, mapped } from './gpu.ts';
import type { TextureCache } from './textures.ts';

export const KIND: Record<string, number> = { default: 0, skin: 1, cloth: 2, hair: 3, emissive: 4, arch: 5, glass: 6, water: 7 };
export interface MaterialGpu { src: GltfMaterial; bg: GPUBindGroup; kind: number; mask: boolean; twoSided: boolean; blend: boolean; id: number; }
export interface PrimGpu { first: number; count: number; base: number; nv: number; mat: MaterialGpu; min: number[]; max: number[]; /** [0] = full detail; err = deviation in model metres */ lods: { first: number; count: number; err: number }[]; }
/** view for LOD choice and size culling: k = pixels per metre at 1 m; an object stays while its radius covers `minPx` */
export interface LodView { c: ArrayLike<number>; k: number; minPx: number; /** LOD tolerance for moving casters, × lodPx (shadow maps can be coarser: the lookup bias hides it) */ dynTol?: number; }
export interface ModelGpu { pos: GPUBuffer; attr: GPUBuffer; idx: GPUBuffer; skin: GPUBuffer | null; nv: number; meshes: PrimGpu[][]; tris: number; id: number; skinBG: (GPUBindGroup | null)[]; skinVer: number; depth: DepthRange[] | null; }
import { LodPool, STEPS } from './lods.ts';
/** merged index ranges of a skinned model for shadow maps: everything but hair, and everything. Levels follow STEPS */
export interface DepthRange { first: number; body: number; all: number; err: number }
const INST_F = 32; // floats per GPU instance
export interface Batch { model: ModelGpu; prim: PrimGpu; page: number; layer: number; skinned: boolean; mask: boolean; isStatic: boolean; items: NodeInst[]; sort: number; key: string; }
export class NodeInst { slot = -1; batch!: Batch; skinBase = -1; min = [0, 0, 0]; max = [0, 0, 0]; scale = 1; occ = false; occF = -1; constructor(public inst: Inst, public node: number, public prim: PrimGpu) {} }
let nextId = 1;

export class Inst implements ModelInstance {
  transform: Mat4; pose: Float32Array | null = null; visible = true; castShadow = true; layer: 'world' | 'viewmodel' = 'world'; tint: [number, number, number, number] = [1, 1, 1, 0]; emissiveBoost = 1; wounds: Float32Array | null = null; bloodiness = 0; dissolve = 0;
  nodes: NodeInst[] = []; dirty = true; fresh = true; moved = false; isStatic = false; page = -1; skinRange = -1; palBase = -1; palN = 0; palFresh = true; woundSlot = -1; settle = 0; skinStamp = -9; /** skinned vertices on the GPU match the pose and carry zero motion */ still = false; skinVer = -1; /** has skinned meshes: the vertex range is held only while visible */ skinned = false; hidN = 0; sig = ''; everTouched = false;
  constructor(readonly model: GltfModel, readonly gpu: ModelGpu) { this.transform = m4.create(); }
  touch() { this.dirty = true; this.everTouched = true; }
}
/** long, dense parts (a 16 m train side) are cut into ~4 m pieces so frustum culling and LOD work on what is near */
function chunks(pos: Float32Array, idx: Uint32Array, mn: ArrayLike<number>, mx: ArrayLike<number>) {
  const one = [{ idx, min: Array.from(mn), max: Array.from(mx) }], CELL = 4, ext = [0, 1, 2].map(k => mx[k] - mn[k]); if (idx.length < 12000 || Math.max(...ext) < 5) return one;
  const d = ext.map(e => Math.max(1, Math.round(e / CELL))), cell = new Map<number, number[]>(); for (let t = 0; t < idx.length; t += 3) { let key = 0; for (let k = 2; k >= 0; k--) { const c = (pos[idx[t] * 3 + k] + pos[idx[t + 1] * 3 + k] + pos[idx[t + 2] * 3 + k]) / 3; key = key * d[k] + Math.max(0, Math.min(d[k] - 1, Math.floor((c - mn[k]) / (ext[k] || 1) * d[k]))); } let a = cell.get(key); if (!a) cell.set(key, (a = [])); a.push(idx[t], idx[t + 1], idx[t + 2]); }
  /* crumbs join one shared piece: not worth a draw call each */ const out: number[][] = [], rest: number[] = []; for (const a of cell.values()) if (a.length < 2400) for (const i of a) rest.push(i); else out.push(a); if (rest.length) out.push(rest); if (out.length < 2) return one;
  return out.map(a => { const min = [1e9, 1e9, 1e9], max = [-1e9, -1e9, -1e9]; for (const i of a) for (let k = 0; k < 3; k++) { const x = pos[i * 3 + k]; if (x < min[k]) min[k] = x; if (x > max[k]) max[k] = x; } return { idx: Uint32Array.from(a), min, max }; });
}
/** writes one primitive at vertex `v`: positions, and 32 bytes of normal, tangent, uvs and masks. M = node/instance transform, or null */
/** bytes per vertex besides the position: normal and tangent as octahedral snorm16 pairs, uv f32x2, uv1 unorm16x2, masks unorm8x3 + bitangent sign */
export const ATTR = 24;
export function packVertices(p: GltfPrimitive, pos: Float32Array, attr: ArrayBuffer, v: number, M: Float32Array | null) {
  const n = p.position.length / 3, i16 = new Int16Array(attr), f32 = new Float32Array(attr), u16 = new Uint16Array(attr), u8 = new Uint8Array(attr), P = p.position, N = p.normal, T = p.tangent;
  let mask = p.color; if (mask) { let white = true; for (let i = 0; i < mask.length && white; i += 4) if (mask[i] < 0.98 || mask[i + 1] < 0.98 || mask[i + 2] < 0.98) white = false; if (white) mask = null; }
  let C: number[] | null = null, sg = 1; if (M) { const c = (a: number, b: number, d: number, e: number) => M[a] * M[b] - M[d] * M[e]; /* cofactors: normals under any scale */ C = [c(5, 10, 9, 6), c(8, 6, 4, 10), c(4, 9, 8, 5), c(9, 2, 1, 10), c(0, 10, 8, 2), c(8, 1, 0, 9), c(1, 6, 5, 2), c(4, 2, 0, 6), c(0, 5, 4, 1)]; sg = Math.sign(M[0] * C[0] + M[4] * C[3] + M[8] * C[6]) || 1; } else pos.set(P, v * 3);
  for (let i = 0; i < n; i++) { const o = (v + i) * ATTR, s = o >> 1, f = o >> 2; let nx = N[i * 3], ny = N[i * 3 + 1], nz = N[i * 3 + 2], tx = T[i * 4], ty = T[i * 4 + 1], tz = T[i * 4 + 2];
    if (M && C) { const x = P[i * 3], y = P[i * 3 + 1], z = P[i * 3 + 2], q = (v + i) * 3; pos[q] = M[0] * x + M[4] * y + M[8] * z + M[12]; pos[q + 1] = M[1] * x + M[5] * y + M[9] * z + M[13]; pos[q + 2] = M[2] * x + M[6] * y + M[10] * z + M[14];
      const a = C[0] * nx + C[3] * ny + C[6] * nz, b = C[1] * nx + C[4] * ny + C[7] * nz, c = C[2] * nx + C[5] * ny + C[8] * nz, l = sg / (Math.hypot(a, b, c) || 1); nx = a * l; ny = b * l; nz = c * l; const d = M[0] * tx + M[4] * ty + M[8] * tz, e = M[1] * tx + M[5] * ty + M[9] * tz, g = M[2] * tx + M[6] * ty + M[10] * tz, m = 1 / (Math.hypot(d, e, g) || 1); tx = d * m; ty = e * m; tz = g * m; }
    oct(i16, s, nx, ny, nz); oct(i16, s + 2, tx, ty, tz);
    f32[f + 2] = p.uv0[i * 2]; f32[f + 3] = p.uv0[i * 2 + 1]; if (p.uv1) { u16[s + 8] = Math.max(0, Math.min(1, p.uv1[i * 2])) * 65535 + 0.5; u16[s + 9] = Math.max(0, Math.min(1, p.uv1[i * 2 + 1])) * 65535 + 0.5; }
    if (mask) { u8[o + 20] = mask[i * 4] * 255; u8[o + 21] = mask[i * 4 + 1] * 255; u8[o + 22] = mask[i * 4 + 2] * 255; } u8[o + 23] = T[i * 4 + 3] * sg < 0 ? 0 : 255; }
}
const oct = (d: Int16Array, o: number, x: number, y: number, z: number) => { const l = Math.abs(x) + Math.abs(y) + Math.abs(z) || 1; let a = x / l, b = y / l; if (z < 0) { const c = (1 - Math.abs(b)) * (a >= 0 ? 1 : -1); b = (1 - Math.abs(a)) * (b >= 0 ? 1 : -1); a = c; } d[o] = sn(a); d[o + 1] = sn(b); };
const sn = (x: number) => Math.round(Math.max(-1, Math.min(1, x)) * 32767);

export class Scene {
  inst: GrowBuf; vis: GrowBuf; wounds: GrowBuf; skinned: GrowBuf; pal: [GrowBuf, GrowBuf]; skinParams: GrowBuf;
  data = new Float32Array(INST_F * 4096); u32 = new Uint32Array(this.data.buffer); woundData = new Float32Array(256 * 48); palData = new Float32Array(12 * 4096); visData = new Uint32Array(1 << 18); visN = 0;
  instances = new Set<Inst>(); batches: Batch[] = []; private bmap = new Map<string, Batch>(); private sorted = false;
  private freeSlots: number[] = []; private slotN = 0; private dirtySlots: number[] = []; private freeWounds: number[] = []; private woundN = 0;
  private skinFree: { o: number; n: number }[] = [{ o: 0, n: 1 << 28 }]; private palFree: { o: number; n: number }[] = [{ o: 0, n: 1 << 24 }];
  emitters: { buf: GPUBuffer; base: number[]; light?: string; group: number; last: number }[] = [];
  matBGL: GPUBindGroupLayout; drawBGL: GPUBindGroupLayout; private drawBG: GPUBindGroup | null = null; private drawVer = -1;
  skinBGL: GPUBindGroupLayout; private skinPipe!: GPUComputePipeline; private spData = new ArrayBuffer(256 * 512); staticVersion = 0; parity = 0; frame = 0; tris = 0; draws = 0; skinnedCount = 0;
  aabbMin = new Float32Array(3); constructor(private dev: GPUDevice, private tex: TextureCache, shader: (c: string, l: string) => GPUShaderModule, skinCode: string, private aniso: GPUSampler) {
    const S = GPUBufferUsage.STORAGE; this.inst = new GrowBuf(dev, INST_F * 4 * 4096, S, 'instances'); this.vis = new GrowBuf(dev, this.visData.byteLength, S, 'visible'); this.wounds = new GrowBuf(dev, 256 * 192, S, 'wounds');
    this.skinned = new GrowBuf(dev, 40 * 400000, S | GPUBufferUsage.VERTEX, 'skinned'); this.pal = [new GrowBuf(dev, 48 * 4096, S), new GrowBuf(dev, 48 * 4096, S)]; this.skinParams = new GrowBuf(dev, this.spData.byteLength, GPUBufferUsage.UNIFORM);
    const T = (b: number): GPUBindGroupLayoutEntry => ({ binding: b, visibility: 2, texture: {} });
    this.matBGL = dev.createBindGroupLayout({ label: 'material', entries: [{ binding: 0, visibility: 3, buffer: {} }, T(1), T(2), T(3), T(4), T(5), { binding: 6, visibility: 2, sampler: {} }] });
    this.drawBGL = dev.createBindGroupLayout({ label: 'draw', entries: [{ binding: 0, visibility: 3, buffer: { type: 'read-only-storage' } }, { binding: 1, visibility: 1, buffer: { type: 'read-only-storage' } }, { binding: 2, visibility: 2, buffer: { type: 'read-only-storage' } }, T(3)] });
    const R = (b: number, type: GPUBufferBindingType = 'read-only-storage'): GPUBindGroupLayoutEntry => ({ binding: b, visibility: 4, buffer: { type } });
    this.skinBGL = dev.createBindGroupLayout({ label: 'skin', entries: [{ binding: 0, visibility: 4, buffer: { type: 'uniform', hasDynamicOffset: true, minBindingSize: 32 } }, R(1), R(2), R(3), R(4), R(5), R(6, 'storage')] });
    this.skinPipe = dev.createComputePipeline({ label: 'skin', layout: dev.createPipelineLayout({ bindGroupLayouts: [this.skinBGL] }), compute: { module: shader(skinCode, 'skin') } });
  }
  /** GPU materials of a model; equal ones (same maps, factors and extras) are shared between models */
  materials(m: GltfModel): Promise<MaterialGpu[]> { const M = this.tex.maxSize, prop = /\/props\//.test(m.url), size = Math.max(...m.max.map((v, k) => v - m.min[k]));
    // a prop shows about size × 1400 texels from 0.7 m away: a can needs 256, a chair 1024. Zombies and trains: full colour, half-size detail maps
    const cap = prop ? Math.min(M >> 1, Math.max(256, 2 ** Math.ceil(Math.log2(Math.max(size, 0.01) * 1400) - 0.25))) : M, half = prop || /\/(zombies|train)\//.test(m.url) ? 1 : 0;
    return Promise.all(m.materials.map(x => { const k = JSON.stringify([{ ...x, name: '' }, cap, half]); let p = this.matMap.get(k); if (!p) this.matMap.set(k, (p = this.material(x, cap, half))); return p; })); }
  private matMap = new Map<string, Promise<MaterialGpu>>();
  // ── upload ─────────────────────────────────────────────────────────────────
  async upload(m: GltfModel): Promise<ModelGpu> {
    if (m.gpu) return m.gpu;
const mats = await this.materials(m);
    let nv = 0, ni = 0; for (const me of m.meshes) for (const p of me.primitives) { nv += p.position.length / 3; ni += p.indices.length; }
    const pos = new Float32Array(nv * 3), attr = new ArrayBuffer(nv * ATTR), idx = new Uint32Array(ni);
    const hasSkin = m.meshes.some(me => me.primitives.some(p => p.joints)), sk = hasSkin ? new Uint16Array(nv * 8) : null; let v = 0, ii = 0;
    const lodSrc: { g: PrimGpu; uv: Float32Array; pos: Float32Array; idx: Uint32Array; lock: boolean }[] = [];
    const meshes = m.meshes.map(me => me.primitives.flatMap((p): PrimGpu[] => { const n = p.position.length / 3, base = v, first = ii; idx.set(p.indices, ii);
      packVertices(p, pos, attr, v, null);
      if (sk && p.joints && p.weights) for (let i = 0; i < n; i++) { const o = (v + i) * 8; let s = 0; for (let k = 0; k < 4; k++) s += p.weights[i * 4 + k]; for (let k = 0; k < 4; k++) { sk[o + k] = p.joints[i * 4 + k]; sk[o + 4 + k] = p.weights[i * 4 + k] / (s || 1) * 65535; } }
      v += n; ii += p.indices.length; const mat = mats[p.material] || mats[0];
      return (hasSkin ? [{ idx: p.indices, min: p.min as number[], max: p.max as number[] }] : chunks(p.position, p.indices, p.min, p.max)).map((c, k, all) => { const f = first + all.slice(0, k).reduce((a, x) => a + x.idx.length, 0); idx.set(c.idx, f); const g: PrimGpu = { first: f, count: c.idx.length, base, nv: n, mat, min: c.min, max: c.max, lods: [{ first: f, count: c.idx.length, err: 0 }] }; lodSrc.push({ g, uv: p.uv0, pos: p.position, idx: c.idx, lock: all.length > 1 }); return g; }); }));
    const V = GPUBufferUsage.VERTEX | (hasSkin ? GPUBufferUsage.STORAGE : 0);
    for (const me of m.meshes) for (const p of me.primitives) { p.normal = p.tangent = p.uv0 = new Float32Array(0); p.uv1 = p.color = null; }   // uploaded: only positions, indices and skin weights stay on the CPU (hit volumes read them)
    const gpu: ModelGpu = (m.gpu = { pos: mapped(this.dev, pos, V), attr: mapped(this.dev, new Uint8Array(attr), V), idx: mapped(this.dev, idx, GPUBufferUsage.INDEX), skin: sk ? mapped(this.dev, sk, GPUBufferUsage.STORAGE) : null, nv, meshes, tris: ni / 3, id: nextId++, skinBG: [null, null], skinVer: -1, depth: null } as ModelGpu);
    if (ni > 1500 || (hasSkin && lodSrc.length > 1)) this.jobs.push(this.buildLods(gpu, lodSrc, idx, hasSkin)); return gpu;
  }
  /** largest normal map edge; roughness and AO maps get half of it. Micro-detail up close comes from the tiling detail map */ normalMax = 1e9;
  readonly pool = new LodPool(); private jobs: Promise<void>[] = []; /** jobs whose LODs are still being built */ get lodPending() { return this.pool.pending; }
  /** resolves when every model uploaded so far has its LODs */ async lodsReady() { while (this.jobs.length) await Promise.all(this.jobs.splice(0)); }
  /** asynchronous: the model draws at full detail until its LODs arrive */
  private async buildLods(g: ModelGpu, src: { g: PrimGpu; uv: Float32Array; pos: Float32Array; idx: Uint32Array; lock: boolean }[], idx: Uint32Array, skinned: boolean) {
    const res = await this.pool.run(src.map(s => ({ pos: s.pos, uv: s.uv, nuv: s.uv.length === s.pos.length / 3 * 2 ? 1 : 0, idx: s.idx, prune: !s.g.mat.mask, lock: s.lock }))); let n = idx.length; for (const p of res) for (const l of p) n += l.idx.length;
    // shadow maps need no materials: the parts of a skinned model are merged per level, hair last
    const parts = skinned ? src.map((s, i) => ({ s, i, hair: s.g.mat.kind === 3 })).sort((a, b) => +a.hair - +b.hair) : [], level = (i: number, l: number) => { let r: { idx: Uint32Array; err: number } = { idx: src[i].idx, err: 0 }; for (const x of res[i]) if (x.step < l) r = x; return r; }, L = STEPS.length + 1, at = n;
    if (skinned) for (let l = 0; l < L; l++) for (const p of parts) n += level(p.i, l).idx.length; if (n === idx.length) return;
    const all = new Uint32Array(n); all.set(idx); let o = idx.length; res.forEach((p, i) => { for (const l of p) { all.set(l.idx, o); src[i].g.lods.push({ first: o, count: l.idx.length, err: l.err }); o += l.idx.length; } });
    if (skinned) { const D: DepthRange[] = []; o = at; for (let l = 0; l < L; l++) { const d: DepthRange = { first: o, body: 0, all: 0, err: 0 }; for (const p of parts) { const x = level(p.i, l), b = p.s.g.base; for (let k = 0; k < x.idx.length; k++) all[o + k] = x.idx[k] + b; o += x.idx.length; if (!p.hair) d.body += x.idx.length; d.all += x.idx.length; d.err = Math.max(d.err, x.err); } D.push(d); } g.depth = D; }
    const old = g.idx; g.idx = mapped(this.dev, all, GPUBufferUsage.INDEX, 'model.index'); old.destroy();
  }
  /** cap: largest colour map edge; normal maps are `half` steps smaller, roughness/AO one step below that */
  private async material(x: GltfMaterial, cap: number, half: number): Promise<MaterialGpu> {
    const T = this.tex, [b, n, mr, oc, em] = await Promise.all([x.baseColorTex ? T.load(x.baseColorTex, cap) : T.white, x.normalTex ? T.load(x.normalTex, Math.max(256, Math.min(cap >> half, this.normalMax))) : T.flat, x.mrTex ? T.load(x.mrTex, Math.max(256, Math.min(cap >> 1 + half, this.normalMax >> 1))) : T.white, x.occlusionTex && x.occlusionTex !== x.mrTex ? T.load(x.occlusionTex, Math.max(256, Math.min(cap >> 1 + half, this.normalMax >> 1))) : T.white, x.emissiveTex ? T.load(x.emissiveTex, cap) : T.white]);
    const e = x.extras || {}, kind = KIND[e.kind] ?? (x.emissive.some(v => v > 0) ? 4 : 0), u = new Float32Array(20), ui = new Uint32Array(u.buffer);
    u.set(x.baseColor, 0); u.set(x.emissive, 4); u[7] = x.normalScale; u[8] = x.metallic; u[9] = x.roughness; u[10] = x.occlusionTex ? x.occlusionStrength : 0; u[11] = x.alphaMode === 'MASK' ? x.alphaCutoff : 0.5; u[12] = x.uvScale[0]; u[13] = x.uvScale[1]; ui[14] = kind;
    ui[15] = (e.detail ? 1 : 0) | (x.normalTex ? 2 : 0) | (x.occlusionTex && x.occlusionTex === x.mrTex ? 4 : 0) | (x.emissive.some(v => v > 0) ? 8 : 0); u[16] = +e.wetness || 0; u[17] = +e.grime || 0; u[18] = +e.detailScale || 14; u[19] = +e.translucency || (kind === 1 ? 0.5 : 0);
    const buf = mapped(this.dev, u, GPUBufferUsage.UNIFORM); if (x.emissive.some(v => v > 0) && (e.light !== undefined || e.group !== undefined)) this.emitters.push({ buf, base: x.emissive, light: e.light, group: +e.group || 0, last: 1 });
    return { src: x, kind, id: nextId++, mask: x.alphaMode === 'MASK' || kind === 3, blend: x.alphaMode === 'BLEND' && kind !== 3 || kind === 6, twoSided: x.doubleSided,
      bg: this.dev.createBindGroup({ layout: this.matBGL, entries: [{ binding: 0, resource: { buffer: buf } }, ...[b, n, mr, oc, em].map((t, i) => ({ binding: i + 1, resource: t.createView() })), { binding: 6, resource: this.aniso }] }) };
  }
  // ── instances ──────────────────────────────────────────────────────────────
  add(model: GltfModel, o: Partial<Inst> & { page?: number } = {}): Inst {
    if (!model.gpu) throw new Error('model not uploaded: use engine.loadModel'); const i = new Inst(model, model.gpu); Object.assign(i, o); if (o.transform) i.transform = new Float32Array(o.transform);
    model.nodes.forEach((n, ni) => { if (n.mesh < 0) return; for (const p of i.gpu.meshes[n.mesh]) i.nodes.push(new NodeInst(i, ni, p)); });
    i.skinned = i.nodes.some(n => model.nodes[n.node].skin >= 0); if (i.skinned) i.palN = model.skins.reduce((a, s) => a + s.joints.length, 0);
    for (const n of i.nodes) { n.slot = this.freeSlots.pop() ?? this.slotN++; this.grow(n.slot); }
    this.attach(i); this.instances.add(i); if (i.isStatic) this.staticVersion++; return i;
  }
  /** a hidden skinned instance (zombies carry three detail tiers) gives its vertex range back after a second */
  private holdSkin(i: Inst) { if (i.skinRange >= 0) return; i.skinRange = alloc(this.skinFree, i.gpu.nv); i.palBase = alloc(this.palFree, i.palN); i.still = false; i.skinStamp = -9; for (const n of i.nodes) if (i.model.nodes[n.node].skin >= 0) n.skinBase = i.skinRange; }
  private dropSkin(i: Inst) { if (i.skinRange < 0) return; free(this.skinFree, i.skinRange, i.gpu.nv); free(this.palFree, i.palBase, i.palN); i.skinRange = i.palBase = -1; for (const n of i.nodes) n.skinBase = -1; }
  /** slot for something that never moves and has no pose (see world.ts) */
  staticSlot(W: Mat4) { const s = this.slotN++; this.grow(s); const o = s * INST_F, D = this.data; for (let r = 0; r < 3; r++) for (let c = 0; c < 4; c++) D[o + r * 4 + c] = D[o + 12 + r * 4 + c] = W[c * 4 + r]; D.set([1, 1, 1, 0, 1, 0, 0], o + 24); this.u32[o + 31] = 0; this.queued.push(s); return s; }
  private queued: number[] = [];
  private attach(i: Inst) { i.sig = i.layer + (i.dissolve > 0); for (const n of i.nodes) { const sk = i.model.nodes[n.node].skin >= 0, key = `${i.gpu.id}/${n.prim.first}/${i.page}/${+i.isStatic}${i.layer}/${sk ? 's' + n.slot : ''}/${i.dissolve > 0 ? 'd' : ''}`; let b = this.bmap.get(key);
      if (!b) { const m = n.prim.mat; b = { model: i.gpu, prim: n.prim, page: i.page, layer: i.layer === 'viewmodel' ? 1 : 0, skinned: sk, mask: m.mask || i.dissolve > 0, isStatic: i.isStatic, items: [], key, sort: (m.mask ? 1e9 : 0) + (sk ? 5e8 : 0) + m.id * 1e3 + i.gpu.id }; this.bmap.set(key, b); this.batches.push(b); this.sorted = false; } n.batch = b; b.items.push(n); } }
  private detach(i: Inst) { for (const n of i.nodes) { const b = n.batch; b.items.splice(b.items.indexOf(n), 1); if (!b.items.length) { this.bmap.delete(b.key); this.batches.splice(this.batches.indexOf(b), 1); } } }
  remove(i: Inst) { if (!this.instances.delete(i)) return; this.detach(i); for (const n of i.nodes) this.freeSlots.push(n.slot); this.dropSkin(i); if (i.woundSlot >= 0) this.freeWounds.push(i.woundSlot); if (i.isStatic) this.staticVersion++; }
  private grow(slot: number) { if ((slot + 1) * INST_F > this.data.length) { const d = new Float32Array(this.data.length * 2); d.set(this.data); this.data = d; this.u32 = new Uint32Array(d.buffer); } }

  /** per-frame: refresh matrices, bounds, skins. `near` decides whether far-away skins are updated. */
  update(cam: number[], vp: Float32Array) {
    this.frame++; this.parity ^= 1; this.visN = 0; const D = this.data; this.dirtySlots.length = 0; if (this.queued.length) { for (const s of this.queued) this.dirtySlots.push(s); this.queued.length = 0; } this.skinJobs.length = 0;
    for (const i of this.instances) {
      if (!i.visible) { if (i.skinRange >= 0 && ++i.hidN > 60) this.dropSkin(i); else i.hidN ||= 1; continue; } if (i.hidN) { i.hidN = 0; i.fresh = true; } if (i.skinned) this.holdSkin(i);   // back in view: no motion from where it was hidden
      if (i.isStatic && i.everTouched) { this.detach(i); i.isStatic = false; this.attach(i); this.staticVersion++; }
      const sig = i.layer + (i.dissolve > 0); if (sig !== i.sig) { this.detach(i); this.attach(i); }
      if (!i.nodes.length) continue; const o0 = i.nodes[0].slot * INST_F + 24, ne = (k: number, v: number) => Math.abs(D[o0 + k] - v) > 1e-4;
      const live = i.pose !== null || i.dirty || i.fresh || i.settle > 0 || i.wounds !== null || ne(0, i.tint[0]) || ne(1, i.tint[1]) || ne(2, i.tint[2]) || ne(3, i.tint[3]) || ne(4, i.emissiveBoost) || ne(5, i.bloodiness) || ne(6, i.dissolve);
      if (!live) continue; if (i.dirty || i.pose) i.settle = 2; else if (i.settle > 0) i.settle--;
      if (i.wounds && i.woundSlot < 0) { i.woundSlot = this.freeWounds.pop() ?? this.woundN++; if ((i.woundSlot + 1) * 48 > this.woundData.length) { const d = new Float32Array(this.woundData.length * 2); d.set(this.woundData); this.woundData = d; } }
      let nw = 0; if (i.wounds) { nw = Math.min(12, i.wounds.length >> 2); let k = 0; for (let w = 0; w < nw; w++) if (i.wounds[w * 4 + 3] > 0) { this.woundData.set(i.wounds.subarray(w * 4, w * 4 + 4), i.woundSlot * 48 + k * 4); k++; } nw = k; }
      const pose = i.pose || i.model.restPose; let skinB: number[] | null = null;
      for (const n of i.nodes) { const o = n.slot * INST_F, sk = n.skinBase >= 0; if (!i.fresh) for (let k = 0; k < 12; k++) D[o + 12 + k] = D[o + k];
        const W = sk ? i.transform : m4.mul(i.transform, pose, TM, 0, n.node * 16); for (let r = 0; r < 3; r++) for (let c = 0; c < 4; c++) D[o + r * 4 + c] = W[c * 4 + r]; if (i.fresh) for (let k = 0; k < 12; k++) D[o + 12 + k] = D[o + k];
        D.set(i.tint, o + 24); D[o + 28] = i.emissiveBoost; D[o + 29] = i.bloodiness; D[o + 30] = i.dissolve; this.u32[o + 31] = (i.isStatic ? 0 : 1) | (i.layer === 'viewmodel' ? 2 : 0) | (nw << 8) | (Math.max(0, i.woundSlot) << 16); this.dirtySlots.push(n.slot);
        let mn = n.prim.min, mx = n.prim.max; if (sk) { if (!skinB) skinB = jointBounds(i, pose); mn = skinB.slice(0, 3); mx = skinB.slice(3); }
        for (let k = 0; k < 3; k++) { let c = W[12 + k], e = 0; for (let a = 0; a < 3; a++) { const h = (mx[a] - mn[a]) / 2, q = (mx[a] + mn[a]) / 2; c += W[a * 4 + k] * q; e += Math.abs(W[a * 4 + k]) * h; } n.min[k] = c - e; n.max[k] = c + e; } n.scale = Math.sqrt(Math.max(W[0] * W[0] + W[1] * W[1] + W[2] * W[2], W[4] * W[4] + W[5] * W[5] + W[6] * W[6], W[8] * W[8] + W[9] * W[9] + W[10] * W[10])); }
      i.fresh = false; i.dirty = false;
    }
    // skins
    const planes = frustum(vp); this.skinnedCount = 0; const cand: { i: Inst; first: boolean; changed: boolean }[] = []; let hi = 0;
    for (const i of this.instances) { if (i.skinRange < 0 || !i.visible) continue; const n = i.nodes.find(x => x.skinBase >= 0)!; const dx = (n.min[0] + n.max[0]) / 2 - cam[0], dz = (n.min[2] + n.max[2]) / 2 - cam[2];
      if (dx * dx + dz * dz > 144 && !inside(planes, n.min, n.max)) continue; this.skinnedCount++;
      const pose = i.pose || i.model.restPose, first = i.skinStamp !== this.frame - 1; i.skinStamp = this.frame; const P = this.palData.length < (i.palBase + i.palN) * 12 ? (() => { const d = new Float32Array(Math.max(this.palData.length * 2, (i.palBase + i.palN) * 12)); d.set(this.palData); return (this.palData = d); })() : this.palData;
      let changed = false, b = i.palBase; for (const s of i.model.skins) for (let j = 0; j < s.joints.length; j++, b++) { m4.mul(pose, s.inverseBind, TM, s.joints[j] * 16, j * 16); const o = b * 12; for (let r = 0; r < 3; r++) for (let c = 0; c < 4; c++) { const x = TM[c * 4 + r], q = o + r * 4 + c; if (Math.abs(P[q] - x) > 1e-5) changed = true; P[q] = x; } }
      this.palHi = Math.max(this.palHi, b); hi = Math.max(hi, i.skinRange + i.gpu.nv); cand.push({ i, first, changed }); }
    // a pose that did not move is skinned once more with prev = cur (zero motion vectors), then left alone: sleeping corpses cost nothing
    this.skinned.ensure(hi * 40); for (const p of this.pal) p.ensure(this.palHi * 48); const ver = this.skinVersion;
    for (const { i, first, changed } of cand) { const lost = i.skinVer !== ver; if (!changed && i.still && !lost) continue; i.still = !changed || first || lost; i.skinVer = ver; this.skinJobs.push({ i, first: first || lost }); }
    this.uploadDirty();
  }
  private get skinVersion() { return this.skinned.version * 1000 + this.pal[0].version; }
  private palHi = 0; skinJobs: { i: Inst; first: boolean }[] = [];
  private uploadDirty() { this.inst.ensure(this.slotN * INST_F * 4) && (this.dirtySlots = Array.from({ length: this.slotN }, (_, i) => i)); const d = this.dirtySlots.sort((a, b) => a - b), q = this.dev.queue; let s = 0;
    while (s < d.length) { let e = s; while (e + 1 < d.length && d[e + 1] - d[e] <= 4) e++; q.writeBuffer(this.inst.buf, d[s] * INST_F * 4, this.data, d[s] * INST_F, (d[e] - d[s] + 1) * INST_F); s = e + 1; }
    if (this.woundN) { this.wounds.ensure(this.woundData.byteLength); q.writeBuffer(this.wounds.buf, 0, this.woundData, 0, this.woundN * 48); } }
  encodeSkin(enc: GPUCommandEncoder, ts: any) {
    if (!this.skinJobs.length) return; const q = this.dev.queue;
    q.writeBuffer(this.pal[this.parity].buf, 0, this.palData, 0, this.palHi * 12); const dv = new DataView(this.spData); let k = 0; const cmds: { i: Inst; off: number; n: number }[] = [];
    for (const { i, first } of this.skinJobs) { if (first) q.writeBuffer(this.pal[this.parity ^ 1].buf, i.palBase * 48, this.palData, i.palBase * 12, i.palN * 12);
      let po = i.palBase; const base = i.model.skins.map(s => { const r = po; po += s.joints.length; return r; });
      for (const n of i.nodes) { if (n.skinBase < 0 || k >= 512) continue; const o = k * 256; dv.setUint32(o, n.prim.base, true); dv.setUint32(o + 4, n.skinBase + n.prim.base, true); dv.setUint32(o + 8, n.prim.nv, true); dv.setUint32(o + 12, base[i.model.nodes[n.node].skin], true); cmds.push({ i, off: o, n: n.prim.nv }); k++; } }
    q.writeBuffer(this.skinParams.buf, 0, this.spData, 0, k * 256);
    const p = enc.beginComputePass({ label: 'skin', timestampWrites: ts }); p.setPipeline(this.skinPipe); const ver = this.skinVersion;
    for (const c of cmds) { const g = c.i.gpu; if (g.skinVer !== ver) { g.skinBG = [null, null]; g.skinVer = ver; }
      const bg = (g.skinBG[this.parity] ??= this.dev.createBindGroup({ layout: this.skinBGL, entries: [{ binding: 0, resource: { buffer: this.skinParams.buf, size: 32 } }, ...[g.pos, g.attr, g.skin!, this.pal[this.parity].buf, this.pal[this.parity ^ 1].buf, this.skinned.buf].map((b, i) => ({ binding: i + 1, resource: { buffer: b } }))] }));
      p.setBindGroup(0, bg, [c.off]); p.dispatchWorkgroups(Math.ceil(c.n / 64)); }
    p.end();
  }
  drawGroup() { const v = this.inst.version * 1e6 + this.vis.version * 1e3 + this.wounds.version; if (!this.drawBG || v !== this.drawVer) { this.drawVer = v; this.drawBG = this.dev.createBindGroup({ layout: this.drawBGL, entries: [{ binding: 0, resource: { buffer: this.inst.buf } }, { binding: 1, resource: { buffer: this.vis.buf } }, { binding: 2, resource: { buffer: this.wounds.buf } }, { binding: 3, resource: this.tex.detail.createView() }] }); } return this.drawBG; }

  /** Cull against `vp` and call `emit(batch, firstInstance, count)` for every non-empty batch in sort order. */
  collect(vp: Float32Array | null, filter: (n: NodeInst) => boolean, emit: (b: Batch, first: number, n: number, lod: number) => void, sphere?: { c: ArrayLike<number>; r: number }, lv?: LodView, /** 1 = static batches only, 2 = moving ones only, +4 = leave skinned meshes to collectSkinned */ what = 0) {
    if (!this.sorted) { this.batches.sort((a, b) => a.sort - b.sort); this.sorted = true; } const pl = vp ? frustum(vp) : null;
    for (const b of this.batches) { if (what && ((what & 1 && !b.isStatic) || (what & 2 && b.isStatic) || (what & 4 && b.skinned))) continue; const s = this.visN; let lod0 = -1, mixed = false; if (s + b.items.length > this.visData.length) break; for (const n of b.items) { if (!n.inst.visible || !filter(n)) continue; if (n.skinBase >= 0 && n.inst.skinStamp !== this.frame) continue; if (pl && !inside(pl, n.min, n.max)) continue; if (sphere && !sphereBox(sphere.c, sphere.r, n.min, n.max)) continue; 
        let l = 0; if (lv && !b.layer) { const c = lv.c, dx = Math.max(n.min[0] - c[0], 0, c[0] - n.max[0]), dy = Math.max(n.min[1] - c[1], 0, c[1] - n.max[1]), dz = Math.max(n.min[2] - c[2], 0, c[2] - n.max[2]), px = lv.k / Math.max(Math.sqrt(dx * dx + dy * dy + dz * dz), 0.05); if (Math.hypot(n.max[0] - n.min[0], n.max[1] - n.min[1], n.max[2] - n.min[2]) * 0.5 * px < lv.minPx) continue;
          const L = n.prim.lods, tol = this.lodPx * (n.inst.isStatic ? 1 : lv.dynTol ?? 1); while (l + 1 < L.length && L[l + 1].err * n.scale * px < tol) l++; }
        if (l !== lod0) { if (lod0 < 0) lod0 = l; else mixed = true; } this.visData[this.visN] = n.slot; this.visLod[this.visN++] = l; }
      const c = this.visN - s; if (!c) continue; if (!mixed) { emit(b, s, c, lod0); continue; }
      const sl = this.tmpS, ll = this.tmpL; for (let i = 0; i < c; i++) { sl[i] = this.visData[s + i]; ll[i] = this.visLod[s + i]; } let w = s; for (let l = 0; l < b.prim.lods.length; l++) { const a = w; for (let i = 0; i < c; i++) if (ll[i] === l) this.visData[w++] = sl[i]; if (w > a) emit(b, a, w - a, l); } } }
  /** skinned shadow casters, one merged range each; `emit` gets the instance, its visible slot, the level and (hair) whether to include hair */
  collectSkinned(pl: Float32Array, c: ArrayLike<number>, r: number, lv: LodView, skip: ((n: NodeInst) => boolean) | null, emit: (i: Inst, first: number, d: DepthRange) => void) {
    for (const i of this.instances) { if (!i.skinned || !i.visible || !i.castShadow || i.layer !== 'world' || i.skinStamp !== this.frame || !i.gpu.depth) continue; const n = i.nodes.find(x => x.skinBase >= 0)!; if (!inside(pl, n.min, n.max) || !sphereBox(c, r, n.min, n.max) || (skip && skip(n))) continue;
      const e = lv.c, dx = Math.max(n.min[0] - e[0], 0, e[0] - n.max[0]), dy = Math.max(n.min[1] - e[1], 0, e[1] - n.max[1]), dz = Math.max(n.min[2] - e[2], 0, e[2] - n.max[2]), px = lv.k / Math.max(Math.sqrt(dx * dx + dy * dy + dz * dz), 0.05); if (Math.hypot(n.max[0] - n.min[0], n.max[1] - n.min[1], n.max[2] - n.min[2]) * 0.5 * px < lv.minPx) continue;
      const D = i.gpu.depth, tol = this.lodPx * (lv.dynTol ?? 1); let l = 0; while (l + 1 < D.length && D[l + 1].err * n.scale * px < tol) l++; this.visData[this.visN] = n.slot; emit(i, this.visN++, D[l]); } }
  /** largest visible LOD deviation, in render pixels */ lodPx = 1.25; private visLod = new Uint8Array(1 << 20); private tmpS = new Uint32Array(65536); private tmpL = new Uint8Array(65536);
  /** Binds buffers and draws. Slots: static 0 pos,1 attr — skinned 0 skinned,1 attr,2 bind pos. */
  draw(p: GPURenderPassEncoder, st: DrawState, b: Batch, first: number, n: number, lod = 0) {
    if (b.skinned) { p.setVertexBuffer(0, this.skinned.buf, b.items[0].skinBase * 40); p.setVertexBuffer(1, b.model.attr); p.setVertexBuffer(2, b.model.pos); p.setIndexBuffer(b.model.idx, 'uint32'); st.model = null; }
    else if (st.model !== b.model) { p.setVertexBuffer(0, b.model.pos); p.setVertexBuffer(1, b.model.attr); p.setIndexBuffer(b.model.idx, 'uint32'); st.model = b.model; }
    const l = b.prim.lods[lod]; p.drawIndexed(l.count, n, l.first, b.prim.base, first); this.draws++; this.tris += l.count / 3 * n; }
  flush() { if (this.visN) this.dev.queue.writeBuffer(this.vis.buf, 0, this.visData, 0, this.visN); }
}
export interface DrawState { model: ModelGpu | null; }
const TM = new Float32Array(16);
function jointBounds(i: Inst, pose: Float32Array) { const b = [1e9, 1e9, 1e9, -1e9, -1e9, -1e9]; for (const s of i.model.skins) for (const j of s.joints) for (let k = 0; k < 3; k++) { const v = pose[j * 16 + 12 + k]; if (v < b[k]) b[k] = v; if (v > b[3 + k]) b[3 + k] = v; }
  const m = Math.max(0.05, Math.min(0.4, Math.max(b[3] - b[0], b[4] - b[1], b[5] - b[2]) * 0.2)); for (let k = 0; k < 3; k++) { b[k] -= m; b[3 + k] += m; } return b; }
function alloc(f: { o: number; n: number }[], n: number) { for (const b of f) if (b.n >= n) { const o = b.o; b.o += n; b.n -= n; return o; } throw new Error('out of range'); }
function free(f: { o: number; n: number }[], o: number, n: number) { f.push({ o, n }); f.sort((a, b) => a.o - b.o); for (let i = 0; i + 1 < f.length;) if (f[i].o + f[i].n === f[i + 1].o) { f[i].n += f[i + 1].n; f.splice(i + 1, 1); } else i++; }
/** 5 planes (no far) from a column-major view-projection; plane·(p,1) ≥ 0 inside */
export function frustum(m: Float32Array): Float32Array { const o = new Float32Array(20), r = (i: number, k: number) => m[k * 4 + i]; for (let k = 0; k < 4; k++) { o[k] = r(3, k) + r(0, k); o[4 + k] = r(3, k) - r(0, k); o[8 + k] = r(3, k) + r(1, k); o[12 + k] = r(3, k) - r(1, k); o[16 + k] = r(3, k); } return o; }
export function inside(pl: Float32Array, mn: number[], mx: number[]) { for (let i = 0; i < 20; i += 4) { const a = pl[i], b = pl[i + 1], c = pl[i + 2]; if (a * (a > 0 ? mx[0] : mn[0]) + b * (b > 0 ? mx[1] : mn[1]) + c * (c > 0 ? mx[2] : mn[2]) + pl[i + 3] < 0) return false; } return true; }
export function sphereBox(c: ArrayLike<number>, r: number, mn: number[], mx: number[]) { let d = 0; for (let k = 0; k < 3; k++) { const v = c[k] < mn[k] ? mn[k] - c[k] : c[k] > mx[k] ? c[k] - mx[k] : 0; d += v * v; } return d < r * r; }
