// A WebGPU device made of paper: every object is described by text, everything done with it goes into `log`. Two implementations that
// drive the GPU the same way leave the same log. Object labels are left out, except those of textures, passes and pipelines.
const sorted = o => (Array.isArray(o) ? o.map(sorted) : o && typeof o === 'object' ? (o.tag ? o.tag : ArrayBuffer.isView(o) ? [...o] : Object.fromEntries(Object.keys(o).filter(k => o[k] !== undefined && k !== 'timestampWrites').sort().map(k => [k, sorted(o[k])]))) : o);
export const text = o => JSON.stringify(sorted(o)); const S3 = s => [s[0] ?? s.width, s[1] ?? 1, s[2] ?? 1];
const strip = c => c.split('\n').map(l => l.trim()).filter(Boolean).join('\n'), hash = s => { let h = 0; for (let i = 0; i < s.length; i++) h = (Math.imul(h, 31) + s.charCodeAt(i)) | 0; return (h >>> 0).toString(16); };
export class Fake {
  log = []; code = new Map(); uploads = []; alive = 0; features = new Set(['shader-f16', 'subgroups', 'float32-filterable', 'rg11b10ufloat-renderable', 'texture-compression-bc']); limits = {}; lost = new Promise(() => {}); quiet = false;
  queue = { writeBuffer: (b, off, d, from = 0, n) => { const v = ArrayBuffer.isView(d), u = v ? d.BYTES_PER_ELEMENT ?? 1 : 1, len = n === undefined ? (v ? d.byteLength : d.byteLength) - from * u : n * u, a = (v ? d.byteOffset : 0) + from * u; if (!this.quiet) this.log.push({ op: `write ${b.tag} +${off} ${len}`, data: (v ? d.buffer : d).slice(a, a + len) }); },
    writeTexture: (t, d, l, s) => this.uploads.push(text({ t: t.texture, m: t.mipLevel ?? 0, o: S3(t.origin ?? [0, 0, 0]), b: l.bytesPerRow, r: l.rowsPerImage, s: S3(s) })), submit() {}, onSubmittedWorkDone: async () => {} };
  addEventListener() {} pushErrorScope() {} async popErrorScope() { return null; }
  obj(tag, more = {}) { this.alive++; return { tag, destroy: () => { this.alive--; }, ...more }; }
  createBuffer(d) { return this.obj(`buffer(${d.size},${d.usage | 8})`, { label: d.label ?? '', size: d.size }); }
  createTexture(d) { const s = S3(d.size), tag = `texture(${d.label},${s},${d.format},${d.usage},${d.mipLevelCount ?? 1},${d.dimension ?? '2d'})`, dim = d.dimension === '3d' ? '3d' : s[2] > 1 ? '2d-array' : '2d'; return this.obj(tag, { label: d.label ?? '', width: s[0], height: s[1], depthOrArrayLayers: s[2], mipLevelCount: d.mipLevelCount ?? 1, format: d.format, sampleCount: 1, dimension: d.dimension ?? '2d', createView: v => ({ tag: `view(${tag},${v?.dimension ?? dim},${v?.baseMipLevel ?? 0},${v?.mipLevelCount ?? 'all'})` }) }); }
  createSampler(d) { return { tag: 'sampler' + text({ ...d, label: undefined }) }; }
  createBindGroupLayout(d) { const f = e => ({ ...e, ...(e.buffer && { buffer: { type: 'uniform', ...e.buffer } }), ...(e.texture && { texture: { sampleType: 'float', viewDimension: '2d', ...e.texture } }), ...(e.sampler && { sampler: { type: 'filtering', ...e.sampler } }) }); return { tag: 'layout' + text(d.entries.map(f).sort((a, b) => a.binding - b.binding)) }; }
  createPipelineLayout(d) { return { tag: 'pl' + text(d.bindGroupLayouts) }; }
  createBindGroup(d) { return { tag: 'group' + text({ l: d.layout, e: [...d.entries].sort((a, b) => a.binding - b.binding) }) }; }
  createShaderModule(d) { const c = strip(d.code), h = hash(c); this.code.set(d.label, c); return { tag: `module(${d.label},${h})`, getCompilationInfo: async () => ({ messages: [] }) }; }
  pipe(k, d) { return { tag: k + text(d) }; }
  async createRenderPipelineAsync(d) { return this.pipe('render', d); } async createComputePipelineAsync(d) { return this.pipe('compute', d); }
  createCommandEncoder() { const L = s => this.log.push({ op: s }); return { finish: () => ({}), clearBuffer: (b, o = 0, n = b.size) => L(`clear ${b.tag} ${o} ${n}`), beginRenderPass: d => { L('render ' + text(d)); return this.pass(L); }, beginComputePass: d => { L('compute ' + (d?.label ?? '')); return this.pass(L); } }; }
  pass(L) { return { setPipeline: p => L('  pipeline ' + p.tag), setBindGroup: (i, g) => L(`  group ${i} ${g.tag}`), draw: (v, n = 1, a = 0, b = 0) => L(`  draw ${v} ${n} ${a} ${b}`), dispatchWorkgroups: (x, y = 1, z = 1) => L(`  dispatch ${x} ${y} ${z}`), setViewport: (...a) => L('  viewport ' + a.join(' ')), setBlendConstant: c => L('  blend ' + [c.r ?? c[0], c.g ?? c[1], c.b ?? c[2], c.a ?? c[3]].map(x => Math.fround(x)).join(' ')), end: () => L('  end') }; }
}
Object.assign(globalThis, { GPUBufferUsage: { MAP_READ: 1, COPY_SRC: 4, COPY_DST: 8, INDEX: 16, VERTEX: 32, UNIFORM: 64, STORAGE: 128, INDIRECT: 256, QUERY_RESOLVE: 512 }, GPUTextureUsage: { COPY_SRC: 1, COPY_DST: 2, TEXTURE_BINDING: 4, STORAGE_BINDING: 8, RENDER_ATTACHMENT: 16 }, GPUMapMode: { READ: 1 } });
/** Fog and TAA were rewritten to be faster in Blood, and the frame uniforms they share with other shaders grew: their passes and parameters are left out, and so are the hashes of shader text. */
const REDONE = /module\((fog|taa|fogvol)[,)]|(render|compute) .*"?(fog|taa)/i, PARAMS = new Set();
export const redone = (...tags) => tags.forEach(t => PARAMS.add(t));
export function common(log) { const out = []; for (let i = 0; i < log.length; i++) { const x = log[i]; if (/^(render|compute) /.test(x.op)) { let j = i; while (log[j].op !== '  end') j++; const u = log.slice(i, j + 1); i = j; if (u.some(l => REDONE.test(l.op))) continue; out.push(...u.map(l => ({ ...l, op: l.op.replace(/module\((\w+),\w+\)/g, 'module($1)').replaceAll('buffer(480,72)', 'buffer(416,72)') }))); } else if (![...PARAMS].some(t => x.op.startsWith('write ' + t + ' '))) out.push(x); } return out; }
/** the first place where two frames differ, or null; `tol` relative, for numbers */
export function differ(a, b, tol, stat) {
  a = common(a); b = common(b);
  for (let i = 0; i < Math.max(a.length, b.length); i++) { const x = a[i], y = b[i]; if (x?.op !== y?.op) { let k = 0; while (x && y && x.op[k] === y.op[k]) k++; return `op ${i} at ${k}\n   js ${x?.op.slice(Math.max(0, k - 60), k + 200)}\n   bl ${y?.op.slice(Math.max(0, k - 60), k + 200)}`; } if (!x.data) continue;
    const p = new Uint32Array(x.data), q = new Uint32Array(y.data), f = new Float32Array(x.data), g = new Float32Array(y.data); for (let j = 0; j < p.length; j++) { if (p[j] === q[j]) { stat.same++; continue; } const whole = p[j] < 0x800000 && q[j] < 0x800000 && p[j] + q[j] > 0, d = Math.abs(f[j] - g[j]) / (1 + Math.abs(f[j])); if (!whole || f[j] === 0 && g[j] === 0) { stat.near++; if (d <= tol) { if (d > stat.worst) stat.worst = d; continue; } } return `${x.op} word ${j} (record ${(j / 28) | 0}, field ${j % 28}): js ${whole ? p[j] : f[j]}, blood ${whole ? q[j] : g[j]}`; } }
  return null;
}
