import type { FrameInfo, Pass, PassContext } from '../frame.ts';
import { fx, viewOf } from '../fx/shared.ts';
import code from './bloom.wgsl?raw';
/** wide mips for halation / lens dirt in the lens pass */
export const bloomWide = { view: null as GPUTextureView | null };
export default class BloomPass implements Pass {
  readonly name = 'bloom'; tune = { scatter: 0.72 };
  private ctx!: PassContext; private pf!: GPURenderPipeline; private pd!: GPURenderPipeline; private pu!: GPURenderPipeline; private bgl!: GPUBindGroupLayout; private tex!: GPUTexture; private mips: GPUTextureView[] = []; private bg: GPUBindGroup[] = []; private srcBg = new WeakMap<GPUTexture, GPUBindGroup>(); private fmt: GPUTextureFormat = 'rgba16float';
  async init(ctx: PassContext) { fx.dbg.bloom = this;
    this.ctx = ctx; const d = ctx.device, module = ctx.shader(code, 'bloom'); this.fmt = d.features.has('rg11b10ufloat-renderable') ? 'rg11b10ufloat' : 'rgba16float';
    this.bgl = d.createBindGroupLayout({ entries: [{ binding: 0, visibility: 2, texture: {} }, { binding: 1, visibility: 2, sampler: {} }] }); const layout = d.createPipelineLayout({ bindGroupLayouts: [this.bgl] });
    const k: GPUBlendComponent = { srcFactor: 'constant', dstFactor: 'one-minus-constant', operation: 'add' }, mk = (entryPoint: string, blend?: GPUBlendState) => d.createRenderPipelineAsync({ label: 'bloom.' + entryPoint, layout, vertex: { module, entryPoint: 'vs' }, fragment: { module, entryPoint, targets: [{ format: this.fmt, blend }] } });
    [this.pf, this.pd, this.pu] = await Promise.all([mk('first'), mk('dn'), mk('up', { color: k, alpha: k })]);
  }
  resize(ctx: PassContext) {
    this.ctx = ctx; this.tex?.destroy(); const w = ctx.outW >> 1, h = ctx.outH >> 1, n = Math.max(3, Math.min(7, Math.floor(Math.log2(h)) - 1));
    this.tex = ctx.device.createTexture({ label: 'bloom', size: [w, h], format: this.fmt, mipLevelCount: n, usage: GPUTextureUsage.TEXTURE_BINDING | GPUTextureUsage.RENDER_ATTACHMENT });
    this.mips = Array.from({ length: n }, (_, i) => this.tex.createView({ baseMipLevel: i, mipLevelCount: 1 })); this.bg = this.mips.map(v => this.group(v)); bloomWide.view = this.mips[3] ?? this.mips[n - 1];
  }
  private group(v: GPUTextureView) { return this.ctx.device.createBindGroup({ layout: this.bgl, entries: [{ binding: 0, resource: v }, { binding: 1, resource: this.ctx.samplers.linear }] }); }
  encode(enc: GPUCommandEncoder, f: FrameInfo) {
    let s = this.srcBg.get(f.color); if (!s) this.srcBg.set(f.color, s = this.group(viewOf(f.color))); const n = this.mips.length;
    const run = (p: GPURenderPipeline, g: GPUBindGroup, i: number, load: GPULoadOp, c = 1) => { const r = enc.beginRenderPass({ label: 'bloom', timestampWrites: this.ctx.timer.pass('bloom'), colorAttachments: [{ view: this.mips[i], loadOp: load, storeOp: 'store' }] }); r.setPipeline(p); r.setBindGroup(0, g); r.setBlendConstant([c, c, c, c]); r.draw(3); r.end(); };
    run(this.pf, s, 0, 'clear'); for (let i = 1; i < n; i++) run(this.pd, this.bg[i - 1], i, 'clear'); for (let i = n - 2; i >= 0; i--) run(this.pu, this.bg[i + 1], i, 'load', this.tune.scatter); f.bloom = this.mips[0];
  }
}
