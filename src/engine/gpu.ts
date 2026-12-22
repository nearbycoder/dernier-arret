// Device setup, shader library with #include, GPU timers, small helpers. Owner: engine-core
import type { GpuTimerLike } from './frame.ts';
const once = new Set<string>();
export function errOnce(key: string, ...a: any[]) { if (once.has(key)) return; once.add(key); console.error(...a); }

export interface Gpu { device: GPUDevice; adapter: GPUAdapter; hasF16: boolean; hasSubgroups: boolean; hasTimestamps: boolean; hasFloat32Filterable: boolean; hasRg11: boolean; hasBC: boolean; }
/** live GPU allocations in bytes, by kind (what we asked for; drivers add padding) */
export const vram = { textures: 0, buffers: 0, /** bytes per label prefix */ by: {} as Record<string, number> };
const BPP: Record<string, number> = { 'bc7-rgba-unorm': 1, 'bc7-rgba-unorm-srgb': 1, 'bc5-rg-unorm': 1, 'bc4-r-unorm': 0.5, r8unorm: 1, rg8unorm: 2, r16float: 2, rgba16float: 8, rgba32float: 16, rg32float: 8 };
function track(d: GPUDevice) {
  const T = d.createTexture.bind(d), B = d.createBuffer.bind(d);
  const hook = (o: GPUTexture | GPUBuffer, k: 'textures' | 'buffers', n: number) => { const L = o.label.split('/').slice(0, 5).join('/') || k; vram.by[L] = (vram.by[L] || 0) + n; vram[k] += n; const x = o.destroy.bind(o); let live = true; (o as any).destroy = () => { if (live) { live = false; vram.by[L] -= n; vram[k] -= n; } return x(); }; };
  d.createTexture = x => { const t = T(x); let px = 0; for (let m = 0; m < t.mipLevelCount; m++) px += Math.max(1, t.width >> m) * Math.max(1, t.height >> m) * (t.dimension === '3d' ? Math.max(1, t.depthOrArrayLayers >> m) : t.depthOrArrayLayers); hook(t, 'textures', px * (BPP[t.format] ?? 4) * t.sampleCount); return t; };
  d.createBuffer = x => { const b = B(x); hook(b, 'buffers', b.size); return b; };
}
export async function initGpu(): Promise<Gpu> {
  if (!navigator.gpu) throw new Error('WEBGPU_UNSUPPORTED');
  const adapter = await navigator.gpu.requestAdapter({ powerPreference: 'high-performance' }); if (!adapter) throw new Error('WEBGPU_UNSUPPORTED');
  const want = ['shader-f16', 'subgroups', 'timestamp-query', 'float32-filterable', 'rg11b10ufloat-renderable', 'texture-compression-bc', 'float32-blendable', 'texture-formats-tier1', 'texture-formats-tier2', 'bgra8unorm-storage', 'dual-source-blending'] as GPUFeatureName[];
  const f = want.filter(x => adapter.features.has(x));
  if (!f.includes('texture-compression-bc' as any)) throw new Error('This GPU does not support BC texture compression');
  const L = adapter.limits, lim: Record<string, number> = {};
  for (const k of ['maxSampledTexturesPerShaderStage', 'maxStorageBuffersPerShaderStage', 'maxStorageTexturesPerShaderStage', 'maxColorAttachmentBytesPerSample', 'maxBufferSize', 'maxStorageBufferBindingSize', 'maxComputeWorkgroupStorageSize', 'maxComputeInvocationsPerWorkgroup', 'maxInterStageShaderVariables', 'maxTextureDimension2D'] as const) { const v = (L as any)[k]; if (v !== undefined) lim[k] = v; }
  const device = await adapter.requestDevice({ requiredFeatures: f, requiredLimits: lim }); track(device);
  device.addEventListener('uncapturederror', (e: any) => { const m = String(e.error?.message || e.error); errOnce(m.slice(0, 160).replace(/\d+/g, '#'), '[gpu]', m.slice(0, 900)); });
  device.lost.then(i => { if (i.reason !== 'destroyed') errOnce('lost', '[gpu] device lost:', i.reason, i.message); });
  const has = (n: string) => f.includes(n as GPUFeatureName);
  return { device, adapter, hasF16: has('shader-f16'), hasSubgroups: has('subgroups'), hasTimestamps: has('timestamp-query'), hasFloat32Filterable: has('float32-filterable'), hasRg11: has('rg11b10ufloat-renderable'), hasBC: true };
}

/* a NEW .wgsl file needs this module re-saved once: the dev server caches the list */
const files = import.meta.glob('./**/*.wgsl', { query: '?raw', import: 'default', eager: true }) as Record<string, string>;
const lib = new Map(Object.entries(files).map(([k, v]) => [k.split('/').pop()!.replace('.wgsl', ''), v]));
export const wgsl = (name: string) => { const s = lib.get(name); if (s === undefined) throw new Error('no shader ' + name); return s; };
export function makeShaderFactory(g: Gpu) {
  const prelude = (g.hasF16 ? 'enable f16;\n' : '') + (g.hasSubgroups ? 'enable subgroups;\n' : '') + 'diagnostic(off, derivative_uniformity);\n' + `const HAS_F16 = ${g.hasF16}; const HAS_SUBGROUPS = ${g.hasSubgroups};\n` +
    (g.hasF16 ? 'alias hf = f16; alias hf2 = vec2<f16>; alias hf3 = vec3<f16>; alias hf4 = vec4<f16>;\n' : 'alias hf = f32; alias hf2 = vec2<f32>; alias hf3 = vec3<f32>; alias hf4 = vec4<f32>;\n');
  return (code: string, label: string, defines: string[] = []): GPUShaderModule => {
    const seen = new Set<string>(); const enables: string[] = [];
    const inc = (s: string): string => s.replace(/^[ \t]*#include\s*<([\w-]+)>.*$/gm, (_, n) => { if (seen.has(n)) return ''; seen.add(n); return inc(wgsl(n)); });
    const ifdef = (s: string) => { const out: string[] = [], st: boolean[] = []; for (const l of s.split('\n')) { const m = l.match(/^\s*#(ifdef|ifndef|else|endif)\s*(\w*)/); if (!m) { if (st.every(Boolean)) out.push(l); continue; } if (m[1] === 'ifdef') st.push(defines.includes(m[2])); else if (m[1] === 'ifndef') st.push(!defines.includes(m[2])); else if (m[1] === 'else') st.push(!st.pop()); else st.pop(); } return out.join('\n'); };
    const body = ifdef(inc(code)).replace(/^\s*enable\s+[^;]+;/gm, s => { if (!/f16|subgroups/.test(s)) enables.push(s.trim()); return ''; });
    const src = enables.join('\n') + prelude + body, m = g.device.createShaderModule({ code: src, label });
    m.getCompilationInfo().then(i => { const e = i.messages.filter(x => x.type === 'error'); if (e.length) { const L = src.split('\n'); errOnce('sh:' + label, `[wgsl] ${label}\n` + e.slice(0, 6).map(x => `  ${x.message}\n    ${x.lineNum}: ${L[x.lineNum - 1]?.trim().slice(0, 200)}`).join('\n')); } });
    return m;
  };
}

/** GPU timestamps, accumulated by name; results lag a few frames. */
export class GpuTimer implements GpuTimerLike {
  private qs: GPUQuerySet | null = null; private res!: GPUBuffer; private free: GPUBuffer[] = []; private names: string[] = []; private n = 0; private inflight = 0;
  passes: Record<string, number> = {}; total = 0; /** the quickest whole frame of the last 240: robust when other apps share the GPU */ best: Record<string, number> = {}; bestTotal = 0; /** latest frame, unsmoothed */ last: Record<string, number> = {}; lastTotal = 0; /** counts measured frames */ seq = 0; private win = 0; readonly MAX = 256;
  constructor(private device: GPUDevice, on: boolean) { if (!on) return; this.qs = device.createQuerySet({ type: 'timestamp', count: this.MAX }); this.res = device.createBuffer({ size: this.MAX * 8, usage: GPUBufferUsage.QUERY_RESOLVE | GPUBufferUsage.COPY_SRC }); }
  begin() { this.n = 0; this.names.length = 0; }
  pass(name: string) { if (!this.qs || this.n + 2 > this.MAX) return undefined; const i = this.n; this.n += 2; this.names.push(name); return { querySet: this.qs, beginningOfPassWriteIndex: i, endOfPassWriteIndex: i + 1 }; }
  resolve(enc: GPUCommandEncoder): (() => void) | null {
    if (!this.qs || !this.n || this.inflight > 3) return null; const n = this.n, names = this.names.slice();
    const buf = this.free.pop() || this.device.createBuffer({ size: this.MAX * 8, usage: GPUBufferUsage.MAP_READ | GPUBufferUsage.COPY_DST });
    enc.resolveQuerySet(this.qs, 0, n, this.res, 0); enc.copyBufferToBuffer(this.res, 0, buf, 0, n * 8); this.inflight++;
    return () => { buf.mapAsync(GPUMapMode.READ).then(() => {
      const t = new BigUint64Array(buf.getMappedRange(0, n * 8)), acc: Record<string, number> = {}; let hi = 0n, busy = 0n; const iv: [bigint, bigint, string][] = [];
      for (let i = 0; i < n; i += 2) { const a = t[i], b = t[i + 1]; acc[names[i / 2]] ??= 0; if (b <= a || a === 0n || b - a > 500000000n) continue; iv.push([a, b, names[i / 2]]); if (b > hi) hi = b; }
      // passes overlap (a pass starts its clock at its vertex stage, under the previous pass' pixels): in order of completion, each gets only the time since the one before finished, so the parts add up to the busy time
      for (let i = iv.length - 1; i >= 0; i--) if (hi - iv[i][1] > 200000000n) iv.splice(i, 1);   // stamp left over from an earlier frame
      let tot = 0; iv.sort((x, y) => (x[1] < y[1] ? -1 : x[1] > y[1] ? 1 : 0)); for (const [a, b, k] of iv) { const ms = Number(b - (a > busy ? a : busy)) / 1e6; acc[k] += ms; tot += ms; busy = b; }
      buf.unmap(); this.free.push(buf); this.inflight--;
      for (const k in this.passes) if (!(k in acc)) delete this.passes[k];
      for (const k in acc) this.passes[k] = (this.passes[k] ?? acc[k]) * 0.92 + acc[k] * 0.08;
      this.last = acc; this.lastTotal = tot; this.seq++; if (this.win++ % 240 === 0) this.bestTotal = 1e9; if (tot > 0 && tot < this.bestTotal) { this.bestTotal = tot; this.best = acc; }
      this.total = this.total ? this.total * 0.92 + tot * 0.08 : tot;
    }).catch(() => { this.inflight--; }); };
  }
}
export function mapped(device: GPUDevice, data: ArrayBufferView, usage: number, label?: string): GPUBuffer {
  const size = Math.max(16, (data.byteLength + 3) & ~3), b = device.createBuffer({ size, usage: usage | GPUBufferUsage.COPY_DST, mappedAtCreation: true, label });
  new Uint8Array(b.getMappedRange()).set(new Uint8Array(data.buffer, data.byteOffset, data.byteLength)); b.unmap(); return b;
}
/** growable GPU buffer mirrored from CPU */
export class GrowBuf { buf: GPUBuffer; version = 0; constructor(private d: GPUDevice, public size: number, private usage: number, private label = '') { this.buf = this.make(); }
  private make() { return this.d.createBuffer({ size: this.size, usage: this.usage | GPUBufferUsage.COPY_DST | GPUBufferUsage.COPY_SRC, label: this.label }); }
  ensure(bytes: number) { if (bytes <= this.size) return false; this.buf.destroy(); while (this.size < bytes) this.size *= 2; this.buf = this.make(); this.version++; return true; } }
export const COMPUTE = 4, FRAGMENT = 2, VERTEX = 1, ALLSTAGES = 7;
