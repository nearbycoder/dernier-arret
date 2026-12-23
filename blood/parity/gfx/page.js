// GPU side of the parity test: both engines on one device, their textures copied back and compared byte by byte. Driven by gpu.mjs.
import { test } from './host.js';
import * as TS from './ts.mjs';
import { runLods } from './lods.js';
const { env, H, enter } = test, enc = new TextEncoder(), dec = new TextDecoder(), sleep = ms => new Promise(r => setTimeout(r, ms));
H[1] = window; H[2] = document; H[3] = document.getElementById('c');
const [{ instance }, sh] = await Promise.all([WebAssembly.instantiateStreaming(fetch('./app.wasm'), { env }), fetch('./shaders.txt').then(r => r.text())]);
const X = instance.exports; H[10] = enc.encode(sh); test.setExports(X); X.__wasm_call_ctors?.();
const wait = async h => { while (!env.js_state(h)) await sleep(1); if (env.js_state(h) === 2) throw new Error(dec.decode(H[env.js_error(h)])); return H[h]; };
const mem = (a, f) => { const b = new Uint8Array(a.buffer, a.byteOffset, a.byteLength), p = X.blood_alloc(b.length || 1, 16) >>> 0; new Uint8Array(X.memory.buffer).set(b, p); try { const r = f(p); b.set(new Uint8Array(X.memory.buffer, p, b.length)); return r; } finally { X.blood_free(p, b.length || 1); } };
const text = (s, f) => { const b = enc.encode(s); return mem(b, p => f(p, b.length)); };
const info = dec.decode(await wait(env.js_gpu_init())), dev = H[5], J = JSON.parse(info), f = new Set(J.features), errors = [];
dev.addEventListener('uncapturederror', e => errors.push(e.error.message.slice(0, 600)));
const make = dev.createTexture.bind(dev); dev.createTexture = d => make({ ...d, usage: d.usage | GPUTextureUsage.COPY_SRC }); const mkb = dev.createBuffer.bind(dev); dev.createBuffer = d => mkb({ ...d, usage: d.usage & 1 ? d.usage : d.usage | 4 });
const linear = dev.createSampler({ magFilter: 'linear', minFilter: 'linear', mipmapFilter: 'linear' }), hl = H.push(linear) - 1;
const shader = TS.makeShaderFactory({ device: dev, hasF16: f.has('shader-f16'), hasSubgroups: f.has('subgroups') });
const rig = text(info, (p, n) => enter(X.gt_new, p, n, hl)), run = (k, ...a) => enter(X['gt_' + k], rig, ...a);
const BPB = { 'bc7-rgba-unorm-srgb': 16, 'bc7-rgba-unorm': 16, 'bc5-rg-unorm': 16, 'bc4-r-unorm': 8, rgb9e5ufloat: 4, rgba16float: 8, 'rgba8unorm-srgb': 4, rgba8unorm: 4 };
/** every texel of every mip and layer */
async function read(t) {
  const bpb = BPB[t.format], bl = t.format.startsWith('bc') ? 4 : 1, parts = []; let size = 0; const e = dev.createCommandEncoder();
  for (let m = 0; m < t.mipLevelCount; m++) { const w = Math.max(1, t.width >> m), h = Math.max(1, t.height >> m), d = t.dimension === '3d' ? Math.max(1, t.depthOrArrayLayers >> m) : t.depthOrArrayLayers, bw = Math.ceil(w / bl), bh = Math.ceil(h / bl), row = (bw * bpb + 255) & ~255; parts.push({ m, bw, bh, d, row, at: size }); size += row * bh * d; }
  const b = mkb({ size, usage: 9 }); for (const p of parts) e.copyTextureToBuffer({ texture: t, mipLevel: p.m }, { buffer: b, offset: p.at, bytesPerRow: p.row, rowsPerImage: p.bh }, [p.bw * bl, p.bh * bl, p.d]);
  dev.queue.submit([e.finish()]); await b.mapAsync(1); const r = new Uint8Array(b.getMappedRange()).slice(); b.destroy(); return r;
}
async function readBuf(s, n) { const b = mkb({ size: n, usage: 9 }), e = dev.createCommandEncoder(); e.copyBufferToBuffer(s, 0, b, 0, n); dev.queue.submit([e.finish()]); await b.mapAsync(1); const r = b.getMappedRange().slice(); b.destroy(); return new Float32Array(r); }
const same = (a, b) => { if (a.length !== b.length) return -1; const x = new Uint32Array(a.buffer), y = new Uint32Array(b.buffer); let n = 0; for (let i = 0; i < x.length; i++) if (x[i] !== y[i]) n++; return n; };
const half = h => { const s = h & 0x8000 ? -1 : 1, e = (h >> 10) & 31, m = h & 1023; return e === 0 ? s * m * 2 ** -24 : e === 31 ? (m ? NaN : s * Infinity) : s * (1 + m / 1024) * 2 ** (e - 15); };
const desc = t => [t.width, t.height, t.depthOrArrayLayers, t.mipLevelCount, t.format, t.dimension].join();
async function pair(a, b) { if (desc(a) !== desc(b)) return { shape: desc(a) + ' / ' + desc(b) }; const [x, y] = await Promise.all([read(a), read(b)]), n = same(x, y), out = { shape: desc(a), bytes: x.length, differ: n }; let nz = 0; for (let i = 0; i < x.length; i += 97) if (x[i]) nz++; out.filled = +(nz / Math.ceil(x.length / 97)).toFixed(2);
  if (n > 0 && a.format === 'rgba16float') { const p = new Uint16Array(x.buffer), q = new Uint16Array(y.buffer); let w = 0; for (let i = 0; i < p.length; i++) if (p[i] !== q[i]) { const u = half(p[i]), v = half(q[i]); w = Math.max(w, Math.abs(u - v) / Math.max(1e-3, Math.abs(u))); } out.worst = w; } return out; }
const B = k => H[run('get', k)], tcs = { ts: null };
globalThis.T = {
  info: J, errors,
  /** the same files through both caches, compared; `keep` = do not reset, count shared textures instead */
  async textures(urls, cap, max, mips = 0) {
    const n = urls.length, out = { n, differ: [], bytes: 0, white: 0 }; run('cache', max); const ts = new TS.TextureCache(dev); ts.maxSize = max;
    let t0 = performance.now(); const ids = urls.map(u => text(u, (p, l) => run('load', p, l, cap, mips))); let polls = 0; out.poll = 0; out.busy = 0;
    for (;;) { const a = performance.now(), done = run('poll'), d = performance.now() - a; polls++; out.busy += d; out.poll = Math.max(out.poll, d); if (done >= n) break; await sleep(4); if (performance.now() - t0 > 60000) throw new Error(`stuck at ${done} of ${n}`); } out.blood = performance.now() - t0;
    t0 = performance.now(); const a = await Promise.all(urls.map(u => ts.load(u, cap || undefined, mips || undefined))); out.ts = performance.now() - t0;
    const b = ids.map(i => H[run('tex', i)]), seen = new Map(), white = B(0); let shared = 0, split = 0;
    for (let i = 0; i < n; i++) { if (b[i] === white) out.white++; const k = seen.get(a[i]); if (k) { shared++; if (k !== b[i]) split++; } else seen.set(a[i], b[i]); }
    out.shared = shared; out.split = split; out.unique = [seen.size, new Set(b).size];
    const list = [...new Set(a.map((_, i) => i))].filter(i => a.indexOf(a[i]) === i); for (let i = 0; i < list.length; i += 8) await Promise.all(list.slice(i, i + 8).map(async k => { const r = await pair(a[k], b[k]); out.bytes += r.bytes || 0; if (r.differ !== 0) out.differ.push([urls[k], r]); }));
    for (const t of new Set(a)) if (t !== ts.white) t.destroy(); return out; },
  async level(json, atlas, size) {
    const lv = JSON.parse(json), ts = new TS.TextureCache(dev), out = {}, gi = new TS.Gi(dev, shader, ts, linear), dc = new TS.Decals(dev, ts); T.gi = gi; T.dc = dc;
    out.lut = await pair(gi.lut, B(6)); out.darkCube = await pair(gi.cube, B(5)); out.detail = await pair(ts.detail, B(1)); out.noise = await pair(TS.makeNoise3d(dev), B(12)); out.blue = await pair(TS.makeBlueNoise(dev), B(13));
    let t0 = performance.now(); text(json, (p, n) => text(atlas, (q, m) => { run('level', p, n, q, m, size); })); let s = 0, worst = 0, busy = 0, polls = 0; while (((s = (() => { const a = performance.now(), r = run('level_poll'), d = performance.now() - a; worst = Math.max(worst, d); busy += d; polls++; return r; })()) & 3) === 0 || s >> 2 === 0) { await sleep(8); if (performance.now() - t0 > 60000) throw new Error('level stuck ' + s); } run('level_poll');
    out.load = { state: s, wall: performance.now() - t0, worst, busy, polls }; t0 = performance.now(); const base = new URL('/assets/level/level.json', location.href); await Promise.all([gi.loadProbes(lv.probes, base), gi.loadReflections(lv.reflections, base), dc.loadAtlas(new URL(atlas, location.href).href, size)]); dc.setStatic(lv.decals); out.ts = performance.now() - t0;
    out.count = [gi.reflCount, run('get', 14)]; out.cube = await pair(gi.cube, B(5)); { const [a, b] = [await readBuf(gi.reflBuf, 48 * gi.reflCount), await readBuf(B(7), 48 * gi.reflCount)]; out.refl = Math.max(...a.map((v, i) => Math.abs(v - b[i]) / Math.max(1, Math.abs(v)))); }
    out.atlas = []; for (let k = 0; k < 3; k++) out.atlas.push(await pair(dc.tex[k], B(8 + k)));
    { const n = 28 * 4 * dc.nStatic, a = await readBuf(dc.buf, n), b = await readBuf(B(11), n); let w = 0; for (let i = 0; i < a.length; i++) w = Math.max(w, Math.abs(a[i] - b[i]) / Math.max(1, Math.abs(a[i]))); out.decals = [dc.nStatic, w]; }
    out.sums = []; for (const g of [[1, 1, 1, 1], [1, 0.4, 0, 0.7]]) { const e = dev.createCommandEncoder(); gi.update(e, new Float32Array(g)); dev.queue.submit([e.finish()]); mem(new Float32Array(g), p => mem(new Float32Array(16), q => { run('frame', p, 4, 0, 0, 0, 0, 0, 0, q, 16, 0, 0, 0, 1); })); for (let k = 0; k < 3; k++) out.sums.push(await pair(gi.probe[k], B(2 + k))); }
    return out; },
  /** the same depth picture for both; then the same boxes */
  async occlusion() {
    const W = 1286, HH = 722, near = 0.05, t = make({ size: [W, HH], format: 'depth32float', usage: 21 }), h = H.push(t) - 1, m = dev.createShaderModule({ code: `@vertex fn v(@builtin(vertex_index) i: u32) -> @builtin(position) vec4f { return vec4f(f32(i & 1u) * 4. - 1., f32(i >> 1u) * 4. - 1., 0., 1.); }
      @fragment fn f(@builtin(position) p: vec4f) -> @builtin(frag_depth) f32 { let c = floor(p.xy / 330.); let k = fract(sin(dot(c, vec2f(12.9, 78.2))) * 43758.5); if (k > .93) { return 0.; } if (all(vec2u(p.xy) % vec2u(977u, 683u) == vec2u(3u))) { return .0005; } return ${near} / (2. + 14. * k); }` });
    const pl = dev.createRenderPipeline({ layout: 'auto', vertex: { module: m }, fragment: { module: m, targets: [] }, depthStencil: { format: 'depth32float', depthWriteEnabled: true, depthCompare: 'always' } }), e = dev.createCommandEncoder(), p = e.beginRenderPass({ colorAttachments: [], depthStencilAttachment: { view: t.createView(), depthClearValue: 0, depthLoadOp: 'clear', depthStoreOp: 'store' } }); p.setPipeline(pl); p.draw(3); p.end(); dev.queue.submit([e.finish()]);
    const fy = 1.3, vp = new Float32Array([fy * HH / W, 0, 0, 0, 0, fy, 0, 0, 0, 0, 0, -1, 0, 0, near, 0]), occ = new TS.Occlusion(dev, shader, TS.wgsl('occlusion')), k = fy * HH / 2, N = 20000, box = new Float32Array(N * 7); let s = 7; const r = () => (s = (s * 16807) % 2147483647) / 2147483647;
    for (let i = 0; i < N; i++) { const z = -(1 + 28 * r()), x = (r() - 0.5) * -z * 1.6, y = (r() - 0.5) * -z, q = 0.05 + r(); box.set([x, y, z, x + q * r(), y + q * r(), z + q * r(), r() > 0.8 ? 1 : 0], i * 7); }
    const out = { frames: 0, compared: 0, hidden: 0, differ: 0 }, g = new Float32Array([1, 0.5, 1, 1]);
    for (let n = 0; n < 24; n++) { const pos = [n * 0.01, 0, 0], e = dev.createCommandEncoder(); occ.begin(pos, k); const after = occ.encode(e, t, W, HH, near, vp, pos); dev.queue.submit([e.finish()]); after?.(); g[1] = 0.5 + n * 0.01;
      mem(g, a => mem(vp, b => { run('frame', a, 4, h, W, HH, W, HH, near, b, 16, pos[0], 0, 0, k); })); await dev.queue.onSubmittedWorkDone(); await sleep(6); out.frames++; }
    await sleep(100); occ.begin([0.25, 0, 0], k); run('begin', 0.25, 0, 0, k); const o = new Float32Array(N); out.culled = mem(box, a => mem(o, b => run('hidden', a, box.length, b, N))); for (let i = 0; i < N; i++) { const q = i * 7, a = occ.hidden({ min: box.subarray(q, q + 3), max: box.subarray(q + 3, q + 6), skinBase: box[q + 6] ? 0 : -1 }); out.compared++; if (a) out.hidden++; if (a !== o[i] > 0) out.differ++; }
    const st = new Float32Array(4); mem(st, a => run('stats', a, 4)); out.timer = { measured: st[0], last_ms: st[1], vram: [st[2], st[3]] }; return out; },
  /** the same two passes timed by both, taking turns */
  async timer() { const m = dev.createShaderModule({ code: '@group(0) @binding(0) var<storage, read_write> o: array<f32>; @compute @workgroup_size(64) fn main(@builtin(global_invocation_id) g: vec3u) { var x = f32(g.x); for (var i = 0u; i < 4000u; i++) { x = sin(x) * 1.7 + 0.3; } o[g.x & 1023u] = x; }' }), pl = dev.createComputePipeline({ layout: 'auto', compute: { module: m } }), bg = dev.createBindGroup({ layout: pl.getBindGroupLayout(0), entries: [{ binding: 0, resource: { buffer: mkb({ size: 4096, usage: 128 }) } }] }), hp = H.push(pl) - 1, hg = H.push(bg) - 1, ts = new TS.GpuTimer(dev, f.has('timestamp-query')), o = new Float32Array(4), N = 256;
    for (let i = 0; i < 90; i++) { mem(o, p => run('time', hp, hg, N, p, 4)); await dev.queue.onSubmittedWorkDone(); ts.begin(); const e = dev.createCommandEncoder(); for (const k of [1, 2]) { const p = e.beginComputePass({ timestampWrites: ts.pass(k === 1 ? 'a' : 'b') }); p.setPipeline(pl); p.setBindGroup(0, bg); p.dispatchWorkgroups(N * k); p.end(); } const after = ts.resolve(e); dev.queue.submit([e.finish()]); after?.(); await dev.queue.onSubmittedWorkDone(); await sleep(2); }
    return { blood: { seq: o[0], last: o[1], a: o[2], b: o[3] }, ts: { seq: ts.seq, last: ts.lastTotal, a: ts.passes.a, b: ts.passes.b } }; },
  async grow() { const out = []; for (const n of [10, 16, 17, 300, 5000]) { const d = Float32Array.from({ length: n }, (_, i) => i * 1.5 + n), b = H[mem(d, p => run('grow', p, n))], r = await readBuf(b, n * 4); out.push([n, b.size, r.every((v, i) => v === d[i])]); } return out; },
  /** a bumpy sheet, simplified by the workers through Blood and directly */
  async lods() { const S = 48, pos = [], uv = [], idx = []; for (let y = 0; y <= S; y++) for (let x = 0; x <= S; x++) { pos.push(x / 8, 0.05 * Math.sin(x * 0.7) * Math.cos(y * 0.5), y / 8); uv.push(x / S, y / S); } for (let y = 0; y < S; y++) for (let x = 0; x < S; x++) { const a = x + y * (S + 1), b = a + S + 1; idx.push(a, b, a + 1, a + 1, b, b + 1); }
    const P = new Float32Array(pos), U = new Float32Array(uv), I = new Uint32Array(idx), t = mem(P, a => mem(U, b => mem(I, c => run('lods', a, P.length, b, U.length, c, I.length)))), o = new Float64Array(64); let n = 0; const t0 = performance.now(); while (!(n = mem(o, p => run('lods_take', t, p, 64)))) { await sleep(5); if (performance.now() - t0 > 20000) throw new Error('lods stuck'); }
    const nv = P.length / 3, w = new Uint32Array(1 + 5 + 1 + 4 + P.length + U.length + I.length), F = new Float32Array(w.buffer); return { ms: performance.now() - t0, verts: nv, full: I.length, levels: Array.from({ length: (n - 1) / 4 }, (_, i) => [...o.subarray(i * 4, i * 4 + 4)]) }; },
};
globalThis.ready = true;
