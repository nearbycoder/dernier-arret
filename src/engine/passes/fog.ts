// Volumetric fog: froxel inject (all volumetric lights + shadows + probes) → temporal blend → integrate → composite.
import type { FrameInfo, Pass, PassContext } from '../frame.ts';
import { fx, qualityIndex, stepPuffs, viewOf } from '../fx/shared.ts';
import code from './fog.wgsl?raw';
export default class FogPass implements Pass {
  readonly name = 'fog';
  /** live-tunable look */
  tune = { gForward: 0.62, gBack: -0.18, forwardShare: 0.72, hero: 0.13, wisps: 0.62, history: 0.94, far: 90, shaft: 6 };
  private ctx!: PassContext; private inj!: GPUComputePipeline; private integ!: GPUComputePipeline; private comp!: GPURenderPipeline;
  private volBGL!: GPUBindGroupLayout; private cBGL!: GPUBindGroupLayout; private ub!: GPUBuffer; private u = new Float32Array(104);
  private hist: GPUTexture[] = []; private out!: GPUTexture; private bgI: GPUBindGroup[] = []; private bgG: GPUBindGroup[] = []; private bgC!: GPUBindGroup; private ping = 0; private valid = false; private dims = [160, 90, 64]; private wind = [0, 0, 0];
  async init(ctx: PassContext) { fx.dbg.fog = this;
    this.ctx = ctx; const d = ctx.device, m = ctx.shader(code, 'fog');
    this.ub = d.createBuffer({ label: 'fogParams', size: this.u.byteLength, usage: GPUBufferUsage.UNIFORM | GPUBufferUsage.COPY_DST });
    this.volBGL = d.createBindGroupLayout({ entries: [{ binding: 0, visibility: 4, buffer: {} }, { binding: 1, visibility: 4, texture: { viewDimension: '3d' } }, { binding: 2, visibility: 4, storageTexture: { format: 'rgba16float', viewDimension: '3d' } }, { binding: 4, visibility: 4, texture: { sampleType: 'depth' } }] });
    this.cBGL = d.createBindGroupLayout({ entries: [{ binding: 0, visibility: 2, buffer: {} }, { binding: 1, visibility: 2, texture: { viewDimension: '3d' } }, { binding: 3, visibility: 2, texture: { sampleType: 'depth' } }] });
    const lay = d.createPipelineLayout({ bindGroupLayouts: [ctx.sceneBGL, this.volBGL] });
    [this.inj, this.integ, this.comp] = await Promise.all([
      d.createComputePipelineAsync({ label: 'fog.inject', layout: lay, compute: { module: m, entryPoint: 'inject' } }),
      d.createComputePipelineAsync({ label: 'fog.integrate', layout: lay, compute: { module: m, entryPoint: 'integrate' } }),
      d.createRenderPipelineAsync({ label: 'fog.composite', layout: d.createPipelineLayout({ bindGroupLayouts: [ctx.sceneBGL, this.cBGL] }), vertex: { module: m, entryPoint: 'vs' },
        fragment: { module: m, entryPoint: 'fs', targets: [{ format: 'rgba16float', writeMask: 7, blend: { color: { srcFactor: 'one', dstFactor: 'src-alpha', operation: 'add' }, alpha: { srcFactor: 'zero', dstFactor: 'one', operation: 'add' } } }] } }),
    ]);
  }
  resize(ctx: PassContext) {
    this.ctx = ctx; const q = qualityIndex(ctx.quality), d = ctx.device; this.dims = [[96, 60, 48], [128, 80, 56], [144, 90, 60], [192, 120, 80]][q];
    for (const t of [...this.hist, this.out]) t?.destroy();
    const mk = (label: string) => d.createTexture({ label, dimension: '3d', size: this.dims, format: 'rgba16float', usage: GPUTextureUsage.TEXTURE_BINDING | GPUTextureUsage.STORAGE_BINDING });
    this.hist = [mk('fogA'), mk('fogB')]; this.out = mk('fogIntegrated'); this.valid = false;
    const u = { buffer: this.ub }, bg = (a: GPUTexture, b: GPUTexture) => d.createBindGroup({ layout: this.volBGL, entries: [{ binding: 0, resource: u }, { binding: 1, resource: viewOf(a) }, { binding: 2, resource: viewOf(b) }, { binding: 4, resource: ctx.res.view('depth') }] });
    this.bgI = [bg(this.hist[1], this.hist[0]), bg(this.hist[0], this.hist[1])]; this.bgG = [bg(this.hist[0], this.out), bg(this.hist[1], this.out)];
    this.bgC = d.createBindGroup({ layout: this.cBGL, entries: [{ binding: 0, resource: u }, { binding: 1, resource: viewOf(this.out) }, { binding: 3, resource: ctx.res.view('depth') }] });
  }
  encode(enc: GPUCommandEncoder, f: FrameInfo) {
    const { ctx, u, tune: t } = this, near = 0.25; stepPuffs(f.dt); this.ping ^= 1;
    this.wind[0] += f.dt * 0.0075; this.wind[1] += f.dt * 0.0022; this.wind[2] += f.dt * 0.0115;
    const n = f.index % 1024, r = (a: number) => (0.5 + n * a) % 1;
    u.set([...this.dims, 1 / Math.log(t.far / near), near, t.far, this.valid && !f.cameraCut ? 1 : 0, fx.puffs.length, r(0.8191725), r(0.6710436), r(0.5497005), t.history, t.gForward, t.gBack, t.forwardShare, t.hero, ...this.wind, t.wisps]);
    fx.puffs.forEach((p, i) => { u.set([...p.pos, p.radius], 20 + i * 4); u[84 + i] = p.density; });
    u[100] = t.shaft; ctx.device.queue.writeBuffer(this.ub, 0, u);
    const c = enc.beginComputePass({ label: 'fog', timestampWrites: ctx.timer.pass('fog') }); c.setBindGroup(0, f.sceneBG);
    c.setPipeline(this.inj); c.setBindGroup(1, this.bgI[this.ping]); c.dispatchWorkgroups(Math.ceil(this.dims[0] / 4), Math.ceil(this.dims[1] / 4), Math.ceil(this.dims[2] / 4));
    c.setPipeline(this.integ); c.setBindGroup(1, this.bgG[this.ping]); c.dispatchWorkgroups(Math.ceil(this.dims[0] / 8), Math.ceil(this.dims[1] / 8)); c.end();
    const p = enc.beginRenderPass({ label: 'fog.composite', timestampWrites: ctx.timer.pass('fog'), colorAttachments: [{ view: viewOf(f.color), loadOp: 'load', storeOp: 'store' }] });
    p.setViewport(0, 0, f.width, f.height, 0, 1); p.setPipeline(this.comp); p.setBindGroup(0, f.sceneBG); p.setBindGroup(1, this.bgC); p.draw(3); p.end();
    this.valid = true; f.fogVolume = viewOf(this.out); f.fogParams = this.ub;
  }
}
