// Occlusion culling from the depth buffer of a few frames ago (farthest depth per 16×16 tile, read back asynchronously, tested on the CPU).
// Conservative: unknown areas, objects crossing the screen edge or the near plane count as visible; the screen margin grows with camera travel. Owner: engine-core
import type { NodeInst } from './scene.ts';
const T = 16;
export class Occlusion {
  enabled = true; culled = 0; private pipe: GPUComputePipeline; private buf: GPUBuffer | null = null; private free: GPUBuffer[] = []; private w = 0; private h = 0; private gen = 0; private inflight = 0; private frame = 0;
  private cur: { z: Float32Array; vp: Float32Array; pos: number[]; w: number; h: number; s: number; W: number; H: number; frame: number } | null = null; private margin = 1; private ok = false;
  constructor(private dev: GPUDevice, shader: (c: string, l: string) => GPUShaderModule, code: string) { this.pipe = dev.createComputePipeline({ label: 'occlusion', layout: 'auto', compute: { module: shader(code, 'occlusion') } }); }
  /** forget everything (camera cut, resize) */ reset() { this.cur = null; this.gen++; }
  encode(enc: GPUCommandEncoder, depth: GPUTexture, W: number, H: number, near: number, vp: Float32Array, pos: number[]): (() => void) | null {
    this.frame++; if (!this.enabled || this.inflight >= 3) return null; const aw = Math.ceil(depth.width / T), ah = Math.ceil(depth.height / T), w = Math.ceil(W / T), h = Math.ceil(H / T);
    if (aw !== this.w || ah !== this.h) { this.w = aw; this.h = ah; this.buf?.destroy(); this.free.forEach(b => b.destroy()); this.free = []; this.reset(); this.buf = this.dev.createBuffer({ size: 16 + aw * ah * 4, usage: GPUBufferUsage.STORAGE | GPUBufferUsage.COPY_SRC | GPUBufferUsage.COPY_DST }); this.dev.queue.writeBuffer(this.buf, 0, new Float32Array([aw, near, 0, 0])); }
    const p = enc.beginComputePass({ label: 'occlusion' }); p.setPipeline(this.pipe); p.setBindGroup(0, this.dev.createBindGroup({ layout: this.pipe.getBindGroupLayout(0), entries: [{ binding: 0, resource: depth.createView() }, { binding: 1, resource: { buffer: this.buf! } }] })); p.dispatchWorkgroups(w, h); p.end();
    const n = aw * ah * 4, rb = this.free.pop() || this.dev.createBuffer({ size: n, usage: GPUBufferUsage.MAP_READ | GPUBufferUsage.COPY_DST }), gen = this.gen, frame = this.frame, v = vp.slice(), c = [...pos]; enc.copyBufferToBuffer(this.buf!, 16, rb, 0, n); this.inflight++;
    return () => { rb.mapAsync(GPUMapMode.READ).then(() => { const z = new Float32Array(rb.getMappedRange()).slice(); rb.unmap(); this.inflight--; if (rb.size !== this.w * this.h * 4) { rb.destroy(); return; } this.free.push(rb); if (gen === this.gen) this.cur = { z, vp: v, pos: c, w, h, s: aw, W, H, frame }; }).catch(() => { this.inflight--; }); };
  }
  /** once per frame, before any culling. k = pixels per metre at 1 m */
  begin(pos: number[], k: number) { this.culled = 0; const c = this.cur; if (!this.enabled || !c || this.frame - c.frame > 8) { this.ok = false; return; } const d = Math.hypot(pos[0] - c.pos[0], pos[1] - c.pos[1], pos[2] - c.pos[2]); this.ok = d < 0.6; this.margin = 2 + Math.min(6, Math.ceil(d * k / 2 / T)); }
  hidden(n: NodeInst): boolean {
    if (!this.ok) return false; const c = this.cur!, M = c.vp, pad = n.skinBase >= 0 ? 0.25 : 0.02; let x0 = 1e9, x1 = -1e9, y0 = 1e9, y1 = -1e9, zn = 1e9;
    for (let i = 0; i < 8; i++) { const x = i & 1 ? n.max[0] + pad : n.min[0] - pad, y = i & 2 ? n.max[1] + pad : n.min[1] - pad, z = i & 4 ? n.max[2] + pad : n.min[2] - pad, w = M[3] * x + M[7] * y + M[11] * z + M[15]; if (w < 0.15) return false; const X = (M[0] * x + M[4] * y + M[8] * z + M[12]) / w, Y = (M[1] * x + M[5] * y + M[9] * z + M[13]) / w; if (X < x0) x0 = X; if (X > x1) x1 = X; if (Y < y0) y0 = Y; if (Y > y1) y1 = Y; if (w < zn) zn = w; }
    const g = this.margin, tx0 = Math.floor((x0 * 0.5 + 0.5) * c.W / T) - g, tx1 = Math.floor((x1 * 0.5 + 0.5) * c.W / T) + g, ty0 = Math.floor((0.5 - y1 * 0.5) * c.H / T) - g, ty1 = Math.floor((0.5 - y0 * 0.5) * c.H / T) + g;
    if (tx0 < 0 || ty0 < 0 || tx1 >= c.w || ty1 >= c.h) return false; const lim = zn - 0.15; for (let y = ty0; y <= ty1; y++) for (let x = tx0, o = y * c.s + tx0; x <= tx1; x++, o++) if (c.z[o] >= lim) return false;
    this.culled++; return true;
  }
}
