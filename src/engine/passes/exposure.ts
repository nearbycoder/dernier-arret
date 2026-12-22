// Histogram auto-exposure with a camera-like AE loop. Buffer layout: fx/exposure_buf.wgsl (f32[0] = linear exposure multiplier).
import type { FrameInfo, Pass, PassContext } from '../frame.ts';
import { fx, viewOf } from '../fx/shared.ts';
import code from './exposure.wgsl?raw';
let buf: GPUBuffer | null = null, owner: GPUDevice | null = null;
export function exposureBuffer(d: GPUDevice) { if (!buf || owner !== d) { owner = d; buf = d.createBuffer({ label: 'exposure', size: 32, usage: GPUBufferUsage.STORAGE | GPUBufferUsage.COPY_SRC | GPUBufferUsage.COPY_DST }); d.queue.writeBuffer(buf, 0, new Float32Array([1, 1, 0, 0, .1, 0, .4, 0])); } return buf; }
export default class ExposurePass implements Pass {
  readonly name = 'exposure'; tune = { key: 1.5, min: 0.12, max: 9, up: 2.1, down: 5.5 };
  private ctx!: PassContext; private b!: GPUComputePipeline; private r!: GPUComputePipeline; private bgl!: GPUBindGroupLayout; private ub!: GPUBuffer; private hb!: GPUBuffer; private bgs = new WeakMap<GPUTexture, GPUBindGroup>();
  async init(ctx: PassContext) { fx.dbg.exposure = this;
    this.ctx = ctx; const d = ctx.device, m = ctx.shader(code, 'exposure'); this.ub = d.createBuffer({ size: 32, usage: GPUBufferUsage.UNIFORM | GPUBufferUsage.COPY_DST }); this.hb = d.createBuffer({ size: 512, usage: GPUBufferUsage.STORAGE });
    this.bgl = d.createBindGroupLayout({ entries: [{ binding: 0, visibility: 4, buffer: {} }, { binding: 1, visibility: 4, texture: {} }, { binding: 2, visibility: 4, buffer: { type: 'storage' } }, { binding: 3, visibility: 4, buffer: { type: 'storage' } }] });
    const layout = d.createPipelineLayout({ bindGroupLayouts: [ctx.sceneBGL, this.bgl] }), mk = (entryPoint: string) => d.createComputePipelineAsync({ label: 'exposure.' + entryPoint, layout, compute: { module: m, entryPoint } }); [this.b, this.r] = await Promise.all([mk('build'), mk('resolve')]);
  }
  resize(ctx: PassContext) { this.ctx = ctx; }
  encode(enc: GPUCommandEncoder, f: FrameInfo) {
    const { ctx, tune: t } = this, d = ctx.device, eb = exposureBuffer(d); d.queue.writeBuffer(this.ub, 0, new Float32Array([f.realDt, f.post.exposureBias, f.cameraCut ? 1 : 0, t.up, t.down, t.min, t.max, t.key]));
    let bg = this.bgs.get(f.color); if (!bg) this.bgs.set(f.color, bg = d.createBindGroup({ layout: this.bgl, entries: [{ binding: 0, resource: { buffer: this.ub } }, { binding: 1, resource: viewOf(f.color) }, { binding: 2, resource: { buffer: this.hb } }, { binding: 3, resource: { buffer: eb } }] }));
    const c = enc.beginComputePass({ label: 'exposure', timestampWrites: ctx.timer.pass('exposure') }); c.setBindGroup(0, f.sceneBG); c.setBindGroup(1, bg); c.setPipeline(this.b); c.dispatchWorkgroups(Math.ceil(ctx.outW / 48), Math.ceil(ctx.outH / 48)); c.setPipeline(this.r); c.dispatchWorkgroups(1); c.end(); f.exposureBuffer = eb;
  }
}
