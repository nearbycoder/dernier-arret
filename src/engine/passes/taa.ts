// TAAU: jittered render res → output res, resolved in lens space. See taa.wgsl.
import type { FrameInfo, Pass, PassContext } from '../frame.ts';
import { fx, lensLambda, viewOf } from '../fx/shared.ts';
import { exposureBuffer } from './exposure.ts';
import code from './taa.wgsl?raw';
/** Recommended jitter sequence length for a given output/render ratio (the lens magnifies the centre, so go long). */
export const jitterPhases = (outW: number, renderW: number) => Math.ceil(8 * (outW * 1.35 / renderW) ** 2);
const ids = new WeakMap<GPUTexture, number>(); let nid = 0; const texId = (t: GPUTexture) => { let i = ids.get(t); if (i === undefined) ids.set(t, i = ++nid); return i; };   // prevDepth alternates between two textures
export default class TaaPass implements Pass {
  readonly name = 'taa'; tune = { maxW: 14, sharp: 0.45, heat: 0.011 };
  private ctx!: PassContext; private p!: GPURenderPipeline; private r!: GPURenderPipeline; private bgl!: GPUBindGroupLayout; private rgl!: GPUBindGroupLayout; private ub!: GPUBuffer; private u = new Float32Array(8);
  private h: GPUTexture[] = []; private out!: GPUTexture; private black!: GPUTexture; private fmt: GPUTextureFormat = 'rgba16float'; private ping = 0; private valid = false; private prevL = 0; private bgs = new Map<string, GPUBindGroup>();
  async init(ctx: PassContext) { fx.dbg.taa = this;
    this.ctx = ctx; const d = ctx.device, m = ctx.shader(code, 'taa'); this.ub = d.createBuffer({ label: 'taa', size: 32, usage: GPUBufferUsage.UNIFORM | GPUBufferUsage.COPY_DST });
    this.black = d.createTexture({ size: [1, 1], format: 'rgba8unorm', usage: GPUTextureUsage.TEXTURE_BINDING });
    const t = (binding: number, sampleType: GPUTextureSampleType = 'float') => ({ binding, visibility: 2, texture: { sampleType } });
    this.bgl = d.createBindGroupLayout({ entries: [{ binding: 0, visibility: 2, buffer: {} }, t(1), t(2, 'depth'), t(3), t(4), t(5), t(6, 'unfilterable-float'), { binding: 7, visibility: 2, buffer: { type: 'read-only-storage' } }] });
    this.rgl = d.createBindGroupLayout({ entries: [{ binding: 0, visibility: 2, buffer: {} }, { binding: 7, visibility: 2, buffer: { type: 'read-only-storage' } }, t(8)] });
    /* the resolved image needs no alpha: half the bandwidth for exposure, bloom and the lens */ this.fmt = d.features.has('rg11b10ufloat-renderable') ? 'rg11b10ufloat' : 'rgba16float'; const mk = (label: string, l: GPUBindGroupLayout, entryPoint: string, format: GPUTextureFormat = 'rgba16float') => d.createRenderPipelineAsync({ label, layout: d.createPipelineLayout({ bindGroupLayouts: [ctx.sceneBGL, l] }), vertex: { module: m, entryPoint: 'vs' }, fragment: { module: m, entryPoint, targets: [{ format }] } });
    [this.p, this.r] = await Promise.all([mk('taa', this.bgl, 'fs'), mk('taa.resolve', this.rgl, 'resolve', this.fmt)]);
  }
  resize(ctx: PassContext) {
    this.ctx = ctx; for (const t of [...this.h, this.out]) t?.destroy(); const mk = (label: string, format: GPUTextureFormat = 'rgba16float') => ctx.device.createTexture({ label, size: [ctx.outW, ctx.outH], format, usage: GPUTextureUsage.TEXTURE_BINDING | GPUTextureUsage.RENDER_ATTACHMENT | GPUTextureUsage.COPY_SRC });
    this.h = [mk('taaA'), mk('taaB')]; this.out = mk('taaOut', this.fmt); this.valid = false; this.bgs.clear();
  }
  reset() { this.valid = false; }
  encode(enc: GPUCommandEncoder, f: FrameInfo) {
    const { ctx } = this, d = ctx.device, a = ctx.outW / ctx.outH; if (f.cameraCut) this.valid = false; this.ping ^= 1;
    const l = fx.lambda = lensLambda(f.camera.fovY, a, f.post.fisheye); this.u.set([l, this.prevL, a, this.valid ? 1 : 0, this.tune.maxW, this.tune.sharp, this.tune.heat, 0]); d.queue.writeBuffer(this.ub, 0, this.u);
    const cur = this.h[this.ping], prev = this.h[this.ping ^ 1], eb = { binding: 7, resource: { buffer: exposureBuffer(d) } }, u = { binding: 0, resource: { buffer: this.ub } };
    const key = `${this.ping}${f.color === ctx.res.tex.hdr}${!!fx.mask}${texId(ctx.res.tex.prevDepth)}`; let bg = this.bgs.get(key);
    if (!bg) this.bgs.set(key, bg = d.createBindGroup({ layout: this.bgl, entries: [u, { binding: 1, resource: viewOf(f.color) }, { binding: 2, resource: ctx.res.view('depth') }, { binding: 3, resource: ctx.res.view('velocity') }, { binding: 4, resource: fx.mask ?? viewOf(this.black) }, { binding: 5, resource: viewOf(prev) }, { binding: 6, resource: ctx.res.view('prevDepth') }, eb] }));
    let rg = this.bgs.get('r' + this.ping); if (!rg) this.bgs.set('r' + this.ping, rg = d.createBindGroup({ layout: this.rgl, entries: [u, eb, { binding: 8, resource: viewOf(cur) }] }));
    const run = (p: GPURenderPipeline, g: GPUBindGroup, t: GPUTexture) => { const r = enc.beginRenderPass({ label: 'taa', timestampWrites: ctx.timer.pass('taa'), colorAttachments: [{ view: viewOf(t), loadOp: 'clear', storeOp: 'store' }] }); r.setPipeline(p); r.setBindGroup(0, f.sceneBG); r.setBindGroup(1, g); r.draw(3); r.end(); };
    run(this.p, bg, cur); run(this.r, rg, this.out); this.valid = true; this.prevL = l; f.color = this.out;
  }
}
