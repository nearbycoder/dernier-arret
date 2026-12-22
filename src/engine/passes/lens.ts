// Final lens/sensor/ISP pass → swapchain. Also owns the CPU side of the distortion mapping.
import type { FrameInfo, LensPassLike, PassContext } from '../frame.ts';
import { distortNdc, fx, loadBctArray, viewOf } from '../fx/shared.ts';
import { exposureBuffer } from './exposure.ts';
import { bloomWide } from './bloom.ts';
import code from './lens.wgsl?raw';
export default class LensPass implements LensPassLike {
  readonly name = 'lens'; tune = { bloom: 0.055, halation: 0.018, dirt: 0.045, sharpen: 1.0, lift: 0.005, wb: [0.90, 1.0, 1.24] as [number, number, number], deepRed: 1 };
  private ctx!: PassContext; private p!: GPURenderPipeline; private bgl!: GPUBindGroupLayout; private ub!: GPUBuffer; private u = new Float32Array(24); private dirt!: GPUTexture; private key: any[] = []; private bg!: GPUBindGroup;
  async init(ctx: PassContext) { fx.dbg.lens = this;
    this.ctx = ctx; const d = ctx.device, module = ctx.shader(code, 'lens'); this.ub = d.createBuffer({ size: 96, usage: GPUBufferUsage.UNIFORM | GPUBufferUsage.COPY_DST });
    const t: GPUBindGroupLayoutEntry = { binding: 1, visibility: 2, texture: {} };
    this.bgl = d.createBindGroupLayout({ entries: [{ binding: 0, visibility: 2, buffer: {} }, t, { ...t, binding: 2 }, { ...t, binding: 3 }, { binding: 4, visibility: 2, texture: { viewDimension: '2d-array' } }, { binding: 5, visibility: 2, texture: { sampleType: 'depth' } }, { binding: 6, visibility: 2, buffer: { type: 'read-only-storage' } }] });
    const [p, dirt] = await Promise.all([d.createRenderPipelineAsync({ label: 'lens', layout: d.createPipelineLayout({ bindGroupLayouts: [ctx.sceneBGL, this.bgl] }), vertex: { module, entryPoint: 'vs' }, fragment: { module, entryPoint: 'fs', targets: [{ format: ctx.swapFormat }] } }), loadBctArray(d, ['/assets/fx/lensdirt.bct'], 'lensdirt')]); this.p = p; this.dirt = dirt;
  }
  resize(ctx: PassContext) { this.ctx = ctx; this.key = []; }
  /** undistorted NDC → on-screen NDC */
  distort(ndc: [number, number]): [number, number] { return distortNdc(ndc, this.ctx.outW / this.ctx.outH); }
  encode(enc: GPUCommandEncoder, f: FrameInfo) {
    const { ctx, tune: t, u } = this, o = f.post, bc = o.bodycam ? 1 : 0;
    u.set([o.damage, o.glitch, o.flash, o.slowmo, o.grain * (bc ? 1 : .35), o.chroma * (bc ? 1 : .3), o.focusBlur, bc, ...o.tint, o.saturation, ctx.hdrOutput && o.hdrOutput ? 1 : 0, fx.lambda, ctx.outW / ctx.outH, t.bloom, t.halation, t.dirt, t.sharpen, t.lift, ...t.wb, t.deepRed]); ctx.device.queue.writeBuffer(this.ub, 0, u);
    const bl = f.bloom ?? viewOf(f.color), wide = bloomWide.view ?? bl, k = [f.color, bl, wide];
    if (k.some((x, i) => x !== this.key[i])) { this.key = k; this.bg = ctx.device.createBindGroup({ layout: this.bgl, entries: [{ binding: 0, resource: { buffer: this.ub } }, { binding: 1, resource: viewOf(f.color) }, { binding: 2, resource: bl }, { binding: 3, resource: wide }, { binding: 4, resource: this.dirt.createView({ dimension: '2d-array' }) }, { binding: 5, resource: ctx.res.view('depth') }, { binding: 6, resource: { buffer: exposureBuffer(ctx.device) } }] }); }
    const r = enc.beginRenderPass({ label: 'lens', timestampWrites: ctx.timer.pass('lens'), colorAttachments: [{ view: f.swapView, loadOp: 'clear', storeOp: 'store' }] }); r.setPipeline(this.p); r.setBindGroup(0, f.sceneBG); r.setBindGroup(1, this.bg); r.draw(3); r.end();
  }
}
