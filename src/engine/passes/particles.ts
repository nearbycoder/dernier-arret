// GPU particle system. Recipes: fx/effects.ts, sprite kinds: fx/kinds.ts, shaders: particles.wgsl
import type { EmitterHandle, EmitterName, Engine, FxName, FxOpts, RayHit, Vec3 } from '../../contracts.ts';
import type { FrameInfo, ParticlesPassLike, PassContext } from '../frame.ts';
import { clearLights, fx, loadBctArray, stepLights, transientLight, viewOf } from '../fx/shared.ts';
import { BURSTS, EMITTERS, type EmState, type PInit, type Sink } from '../fx/effects.ts';
import { isSorted, kindIndex, kindTable, LAYERS } from '../fx/kinds.ts';
import { exposureBuffer } from './exposure.ts';
import code from './particles.wgsl?raw';
const SORTED = 4096, SMALL = 12288, TOTAL = SORTED + SMALL, PSZ = 96, SSZ = 112, MAXSPAWN = 4096;
/** Fixed-size slot allocator that keeps live slots packed low: expiry time per slot, lowest free first */
class Pool { exp: Float64Array; high = 0; private cur = 0; /** no slot left until something expires: do not search again this frame */ private full = false; constructor(public base: number, public n: number) { this.exp = new Float64Array(n); }
  alloc(now: number, until: number): number { if (this.full) return -1; let i = this.cur; const e = this.exp; for (let k = 0; k < this.n; k++, i++) { if (i >= this.n) i = 0; if (e[i] <= now) { e[i] = until; this.cur = i + 1; if (i >= this.high) this.high = i + 1; return this.base + i; } } this.full = true; return -1; }
  trim(now: number) { this.full = false; while (this.high > 0 && this.exp[this.high - 1] <= now) this.high--; this.cur = 0; let i = 0; while (i < this.high && this.exp[i] > now) i++; this.cur = i; } }
export default class ParticlesPass implements ParticlesPassLike {
  readonly name = 'particles';
  /** set by attach(): needed for lights, decals and world rays */
  engine: Engine | null = null; raycast: ((o: Vec3, d: Vec3, max: number) => Pick<RayHit, 'pos' | 'normal' | 'dist'> | null) | null = null;
  onBloodDrop: ((pos: Vec3, normal: Vec3, size: number, dir: Vec3) => void) | null = null;
  stats = { alive: 0, sorted: 0, small: 0 }; density = 1;
  private ctx!: PassContext; private cp!: Record<'spawn' | 'simulate' | 'light' | 'sort', GPUComputePipeline>; private rp!: GPURenderPipeline[]; private cl!: GPUBindGroupLayout; private rl!: GPUBindGroupLayout; private cbg!: GPUBindGroup; private rbg: GPUBindGroup | null = null; private rkey: any = null;
  private ub!: GPUBuffer; private parts!: GPUBuffer; private spawnB!: GPUBuffer; private order!: GPUBuffer; private lit!: GPUBuffer; private atlas!: GPUTexture; private mask!: GPUTexture;
  private sf = new Float32Array(MAXSPAWN * SSZ / 4); private su = new Uint32Array(this.sf.buffer); private nSpawn = 0; private pools = [new Pool(0, SORTED), new Pool(SORTED, SMALL)]; private now = 0; private seed = 0; private head = new ArrayBuffer(32);
  private ems = new Set<EmState>(); private drops: { p: Vec3; v: Vec3; size: number; t: number }[] = []; private decals: { t: number; p: Vec3; n: Vec3; size: number; d: Vec3 }[] = []; private cleared = true;
  private sink: Sink = {
    cam: [0, 0, 0], ray: (o, d, m) => this.ray(o, d, m), light: (...a) => transientLight(this.engine, ...a), carrier: (pos, vel, size) => { if (this.drops.length < 160) this.drops.push({ p: [...pos], v: vel, size, t: 0 }); },
    p: (kind, pos, vel, o) => this.push(kind, pos, vel, o),
  };
  async init(ctx: PassContext) { fx.dbg.particles = this;
    this.ctx = ctx; const d = ctx.device, m = ctx.shader(code, 'particles'), B = GPUBufferUsage, mk = (label: string, size: number, usage: number) => d.createBuffer({ label, size, usage });
    this.ub = mk('fx.sim', 32 + 48 * 80, B.UNIFORM | B.COPY_DST); d.queue.writeBuffer(this.ub, 32, kindTable()); this.parts = mk('fx.parts', TOTAL * PSZ, B.STORAGE | B.COPY_DST); this.spawnB = mk('fx.spawn', MAXSPAWN * SSZ, B.STORAGE | B.COPY_DST); this.order = mk('fx.order', SORTED * 4, B.STORAGE); this.lit = mk('fx.lit', TOTAL * 32, B.STORAGE);
    const st = (binding: number, type: GPUBufferBindingType) => ({ binding, visibility: 4, buffer: { type } });
    this.cl = d.createBindGroupLayout({ entries: [{ binding: 0, visibility: 4, buffer: {} }, st(1, 'storage'), st(2, 'read-only-storage'), st(3, 'storage'), st(4, 'storage'), { binding: 5, visibility: 4, texture: { sampleType: 'depth' } }, { binding: 6, visibility: 4, texture: {} }] });
    const ro = (binding: number, visibility = 3) => ({ binding, visibility, buffer: { type: 'read-only-storage' as const } });
    this.rl = d.createBindGroupLayout({ entries: [{ binding: 0, visibility: 3, buffer: {} }, ro(10), ro(11), ro(12), { binding: 13, visibility: 2, texture: { viewDimension: '2d-array' } }, { binding: 14, visibility: 1, texture: { viewDimension: '3d' } }, { binding: 15, visibility: 1, buffer: {} }, { binding: 16, visibility: 2, texture: { sampleType: 'depth' } }, ro(17, 2)] });
    const clay = d.createPipelineLayout({ bindGroupLayouts: [ctx.sceneBGL, this.cl] }), rlay = d.createPipelineLayout({ bindGroupLayouts: [ctx.sceneBGL, this.rl] });
    const c = (entryPoint: string) => d.createComputePipelineAsync({ label: 'fx.' + entryPoint, layout: clay, compute: { module: m, entryPoint } }), over: GPUBlendComponent = { srcFactor: 'one', dstFactor: 'one-minus-src-alpha', operation: 'add' };
    const r = (entryPoint: string) => d.createRenderPipelineAsync({ label: 'fx.' + entryPoint, layout: rlay, vertex: { module: m, entryPoint }, primitive: { topology: 'triangle-strip' }, depthStencil: { format: 'depth32float', depthWriteEnabled: false, depthCompare: 'greater-equal' },
      fragment: { module: m, entryPoint: 'fs', targets: [{ format: 'rgba16float', writeMask: 7, blend: { color: over, alpha: over } }, { format: 'rgba8unorm', blend: { color: { srcFactor: 'one', dstFactor: 'one', operation: 'add' }, alpha: { srcFactor: 'one', dstFactor: 'one', operation: 'add' } } }] } });
    const [a, b, e, f, g, h, t] = await Promise.all([c('spawn'), c('simulate'), c('light'), c('sort'), r('vsSmall'), r('vsSorted'), loadBctArray(d, LAYERS.map(n => `/assets/fx/${n}.bct`), 'fxAtlas')]); this.cp = { spawn: a, simulate: b, light: e, sort: f }; this.rp = [g, h]; this.atlas = t;
  }
  resize(ctx: PassContext) {
    this.ctx = ctx; this.mask?.destroy(); this.mask = ctx.device.createTexture({ label: 'fxMask', size: [ctx.width, ctx.height], format: 'rgba8unorm', usage: GPUTextureUsage.RENDER_ATTACHMENT | GPUTextureUsage.TEXTURE_BINDING }); fx.mask = viewOf(this.mask); this.rbg = null; this.density = ctx.quality === 'low' ? .5 : 1;
    this.cbg = ctx.device.createBindGroup({ layout: this.cl, entries: [this.ub, this.parts, this.spawnB, this.order, this.lit].map((b, binding) => ({ binding, resource: { buffer: b } }) as GPUBindGroupEntry).concat([{ binding: 5, resource: ctx.res.view('depth') }, { binding: 6, resource: ctx.res.view('normal') }]) });
  }
  /** Wire the system to the world. Call again with `raycast` once physics exists. */
  attach(o: { engine?: Engine; raycast?: ParticlesPass['raycast']; onBloodDrop?: ParticlesPass['onBloodDrop'] }) { if (o.engine) this.engine = o.engine; if (o.raycast) this.raycast = o.raycast; if (o.onBloodDrop) this.onBloodDrop = o.onBloodDrop; }
  private ray(o: Vec3, d: Vec3, max: number) {
    if (this.raycast) return this.raycast(o, d, max);
    // no physics yet: the station's floor planes and platform walls are enough
    const y = Math.abs(o[0]) > 3.4 || o[1] > .6 && Math.abs(o[0]) > 3.3 ? 0 : -1.1; let best: { pos: Vec3; normal: Vec3; dist: number } | null = null; const t = d[1] < -1e-4 ? (y - o[1]) / d[1] : -1; if (t >= 0 && t < max) best = { pos: [o[0] + d[0] * t, y, o[2] + d[2] * t], normal: [0, 1, 0], dist: t }; return best;
  }
  private push(kind: string, p: Vec3, v: Vec3, o: PInit) {
    if (this.nSpawn >= MAXSPAWN) return; const k = kindIndex.get(kind)!, s = isSorted[k], dl = o.delay ?? 0; if (!s && this.density < 1 && Math.random() > this.density) return;
    const slot = this.pools[s ? 0 : 1].alloc(this.now, this.now + dl + o.life + (kind === 'rain' || kind === 'drip' ? .4 : .05)); if (slot < 0) return; const i = this.nSpawn++ * (SSZ / 4), f = this.sf, c = o.col ?? [1, 1, 1]; this.seed = (this.seed + .6180339887) % 1;
    f.set([p[0], p[1], p[2], -dl, v[0], v[1], v[2], o.life, o.s0, o.s1 ?? o.s0, o.rot ?? 0, o.spin ?? 0, c[0], c[1], c[2], o.a ?? 1, o.drag ?? 0, o.grav ?? 0, o.turb ?? 0], i); this.su[i + 19] = k; f[i + 20] = this.seed; f[i + 21] = o.floor ?? -1e3; f[i + 22] = o.gain ?? 1; f[i + 23] = o.grow ?? .6; this.su[i + 24] = slot;
  }
  emit(name: FxName, pos: Vec3, o: FxOpts = {}) { const n = o.normal ?? (o.dir ? [-o.dir[0], -o.dir[1], -o.dir[2]] as Vec3 : [0, 1, 0] as Vec3); BURSTS[name]?.(this.sink, [...pos], { ...o, dir: o.dir ?? [-n[0], -n[1], -n[2]], normal: n, scale: o.scale ?? 1 }); }
  addEmitter(name: EmitterName, pos: Vec3, o: FxOpts = {}): EmitterHandle {
    const e: EmState = { name, pos: [...pos], dir: o.dir ? [...o.dir] : [0, 1, 0], gain: 1, scale: o.scale ?? 1, color: o.color, t: Math.random() * 20, acc: [], next: Math.random(), floor: NaN, dead: false }; this.ems.add(e); return Object.assign(e, { remove: () => { this.ems.delete(e); } }) as unknown as EmitterHandle;
  }
  clear() { this.pools.forEach(p => { p.exp.fill(0); p.high = 0; }); this.nSpawn = 0; this.drops.length = this.decals.length = 0; fx.puffs.length = 0; clearLights(); this.cleared = false; }
  clearEmitters() { this.ems.clear(); }
  private stepCpu(dt: number, f: FrameInfo) {
    this.sink.cam = f.camera.pos; stepLights(dt);
    for (const e of this.ems) { e.t += dt; if (e.gain <= 0) continue; const d = Math.hypot(e.pos[0] - f.camera.pos[0], e.pos[1] - f.camera.pos[1], e.pos[2] - f.camera.pos[2]); if (d > 55) continue; if (Number.isNaN(e.floor) || e.name === 'blood_jet') e.floor = this.ray(e.pos, [0, -1, 0], 12)?.pos[1] ?? -1e3; EMITTERS[e.name]?.(this.sink, e, dt); }
    for (let i = this.drops.length - 1; i >= 0; i--) { const q = this.drops[i], v = q.v, sp = Math.hypot(...v), L = sp * dt; q.t += dt; const h = L > 1e-5 ? this.ray(q.p, [v[0] / sp, v[1] / sp, v[2] / sp], L + .02) : null;
      if (h) { const dir: Vec3 = [v[0] / sp, v[1] / sp, v[2] / sp]; if (this.onBloodDrop) this.onBloodDrop(h.pos, h.normal, q.size, dir); else this.engine?.spawnDecal({ kind: sp > 4 && Math.abs(v3dot(dir, h.normal)) < .55 ? 'blood_drip' : 'blood_splat', pos: h.pos, normal: h.normal, size: q.size * 2, rot: Math.random() * 6.283, opacity: .95, growTime: .08 }); this.drops.splice(i, 1); continue; }
      if (q.t > 2.5) { this.drops.splice(i, 1); continue; } for (let a = 0; a < 3; a++) q.p[a] += v[a] * dt; v[1] -= 9.8 * dt; const k = Math.exp(-.6 * dt); v[0] *= k; v[1] *= k; v[2] *= k; }
  }
  encode(enc: GPUCommandEncoder, f: FrameInfo) {
    const { ctx } = this, d = ctx.device, dt = Math.min(f.dt, .05); this.now += dt; if (!this.cleared) { enc.clearBuffer(this.parts); this.cleared = true; } for (const p of this.pools) p.trim(this.now); if (dt > 0) this.stepCpu(dt, f);
    const nA = this.pools[0].high, nB = this.pools[1].high; this.stats = { alive: nA + nB, sorted: nA, small: nB }; const ns = this.nSpawn; if (ns) d.queue.writeBuffer(this.spawnB, 0, this.sf, 0, ns * SSZ / 4); this.nSpawn = 0;
    let p2 = 2; while (p2 < nA) p2 <<= 1; const u = new Uint32Array(this.head), uf = new Float32Array(this.head); u[0] = nA; u[1] = nB; u[2] = ns; u[3] = p2; uf[4] = dt; uf[5] = Math.min(1 / 60, Math.max(f.dt, 1 / 240)); u[6] = SORTED; d.queue.writeBuffer(this.ub, 0, this.head);
    if (nA + nB > 0) { const c = enc.beginComputePass({ label: 'particles', timestampWrites: ctx.timer.pass('particles') }), n = Math.ceil((nA + nB) / 64); c.setBindGroup(0, f.sceneBG); c.setBindGroup(1, this.cbg); if (ns) { c.setPipeline(this.cp.spawn); c.dispatchWorkgroups(Math.ceil(ns / 64)); } c.setPipeline(this.cp.simulate); c.dispatchWorkgroups(n); c.setPipeline(this.cp.light); c.dispatchWorkgroups(n); if (nA) { c.setPipeline(this.cp.sort); c.dispatchWorkgroups(1); } c.end(); }
    const can = nA + nB > 0 && f.fogVolume && f.fogParams;
    if (can && (!this.rbg || this.rkey !== f.fogVolume)) { this.rkey = f.fogVolume; this.rbg = d.createBindGroup({ layout: this.rl, entries: [{ binding: 0, resource: { buffer: this.ub } }, { binding: 10, resource: { buffer: this.parts } }, { binding: 11, resource: { buffer: this.order } }, { binding: 12, resource: { buffer: this.lit } }, { binding: 13, resource: this.atlas.createView({ dimension: '2d-array' }) }, { binding: 14, resource: f.fogVolume! }, { binding: 15, resource: { buffer: f.fogParams! } }, { binding: 16, resource: ctx.res.view('depth') }, { binding: 17, resource: { buffer: exposureBuffer(d) } }] }); }
    const r = enc.beginRenderPass({ label: 'particles', timestampWrites: ctx.timer.pass('particles'), colorAttachments: [{ view: viewOf(f.color), loadOp: 'load', storeOp: 'store' }, { view: viewOf(this.mask), loadOp: 'clear', clearValue: [0, 0, 0, 0], storeOp: 'store' }], depthStencilAttachment: { view: ctx.res.view('depth'), depthReadOnly: true } }); r.setViewport(0, 0, f.width, f.height, 0, 1);
    if (can) { r.setBindGroup(0, f.sceneBG); r.setBindGroup(1, this.rbg!); if (nB) { r.setPipeline(this.rp[0]); r.draw(4, nB); } if (nA) { r.setPipeline(this.rp[1]); r.draw(4, nA); } } r.end();
  }
}
const v3dot = (a: Vec3, b: Vec3) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
