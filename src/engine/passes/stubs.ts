// Minimal stand-ins used until (or if) engine-fx passes are unavailable. Owner: engine-core
import type { FrameInfo, LensPassLike, ParticlesPassLike, Pass, PassContext } from '../frame.ts';
import { wgsl } from '../gpu.ts';
export class NullPass implements Pass { constructor(readonly name: string) {} init() {} resize() {} encode() {} }
export class NullParticles extends NullPass implements ParticlesPassLike { constructor() { super('particles'); } emit() {} addEmitter(_: any, pos: any, o?: any) { return { pos, dir: o?.dir || [0, 1, 0], gain: 1, remove() {} }; } }
export class StubLens implements LensPassLike {
  readonly name = 'lens'; private p!: GPURenderPipeline; private l!: GPUBindGroupLayout; private u!: GPUBuffer; private c!: PassContext;
  init(c: PassContext) { this.c = c; const d = c.device, m = c.shader(wgsl('stub'), 'stub'); this.l = d.createBindGroupLayout({ entries: [{ binding: 0, visibility: 2, texture: {} }, { binding: 1, visibility: 2, texture: {} }, { binding: 2, visibility: 2, buffer: {} }] });
    this.u = d.createBuffer({ size: 16, usage: GPUBufferUsage.UNIFORM | GPUBufferUsage.COPY_DST });
    this.p = d.createRenderPipeline({ layout: d.createPipelineLayout({ bindGroupLayouts: [c.sceneBGL, this.l] }), vertex: { module: m, entryPoint: 'vs' }, fragment: { module: m, entryPoint: 'fs', targets: [{ format: c.swapFormat }] } }); }
  resize() {} distort(n: [number, number]) { return n; }
  encode(e: GPUCommandEncoder, f: FrameInfo) { this.c.device.queue.writeBuffer(this.u, 0, new Float32Array([f.post.exposureBias, 0, 0, 0])); const bg = this.c.device.createBindGroup({ layout: this.l, entries: [{ binding: 0, resource: f.color.createView() }, { binding: 1, resource: f.res.view('prevLit') }, { binding: 2, resource: { buffer: this.u } }] });
    const p = e.beginRenderPass({ colorAttachments: [{ view: f.swapView, loadOp: 'clear', storeOp: 'store' }], timestampWrites: this.c.timer.pass('lens') }); p.setPipeline(this.p); p.setBindGroup(0, f.sceneBG); p.setBindGroup(1, bg); p.draw(3); p.end(); }
}
