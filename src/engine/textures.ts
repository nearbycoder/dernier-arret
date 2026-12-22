// .bct loading + default/procedural textures. Owner: engine-core
import { assetFetch } from '../assets.ts';
import { mulberry } from './math.ts';
const FORMATS: { f: GPUTextureFormat; block: number; bytes: number }[] = [
  { f: 'bc7-rgba-unorm-srgb', block: 4, bytes: 16 }, { f: 'bc7-rgba-unorm', block: 4, bytes: 16 }, { f: 'bc5-rg-unorm', block: 4, bytes: 16 }, { f: 'bc4-r-unorm', block: 4, bytes: 8 },
  { f: 'rgb9e5ufloat', block: 1, bytes: 4 }, { f: 'rgba16float', block: 1, bytes: 8 }, { f: 'rgba8unorm-srgb', block: 1, bytes: 4 }, { f: 'rgba8unorm', block: 1, bytes: 4 }];
export interface Bct { format: GPUTextureFormat; block: number; bytes: number; w: number; h: number; mips: number; data: ArrayBuffer; }
export function parseBct(b: ArrayBuffer, url = ''): Bct { const d = new DataView(b); if (d.getUint32(0, true) !== 0x31544342) throw new Error('not a .bct: ' + url); const F = FORMATS[d.getUint32(4, true)]; return { format: F.f, block: F.block, bytes: F.bytes, w: d.getUint32(8, true), h: d.getUint32(12, true), mips: Math.max(1, d.getUint32(16, true)), data: b }; }
export function writeBct(dev: GPUDevice, tex: GPUTexture, t: Bct, layer = 0, maxMips = 99, skip = 0) { // skip: number of top mips to drop
  let off = 20, w = t.w, h = t.h;
  for (let k = 0; k < Math.min(t.mips, maxMips + skip); k++) { const m = k - skip; const bw = Math.ceil(w / t.block), bh = Math.ceil(h / t.block), size = bw * bh * t.bytes; if (off + size > t.data.byteLength) break;
    if (m >= 0) dev.queue.writeTexture({ texture: tex, mipLevel: m, origin: [0, 0, layer] }, t.data, { offset: off, bytesPerRow: bw * t.bytes, rowsPerImage: bh }, [bw * t.block === w || t.block === 1 ? w : bw * t.block, bh * t.block === h || t.block === 1 ? h : bh * t.block]);
    off += size; w = Math.max(1, w >> 1); h = Math.max(1, h >> 1); } }
/** content id from the size, format and ~64k words spread over the file */
function fingerprint(t: Bct) { const w = new Uint32Array(t.data, 0, t.data.byteLength >> 2), st = Math.max(1, Math.floor(w.length / 65536)); let a = 0x811c9dc5, b = 0x1b873593; for (let i = 0; i < w.length; i += st) { a = Math.imul(a ^ w[i], 0x01000193); b = Math.imul((b << 13 | b >>> 19) ^ w[i], 0x85ebca6b); } return [t.format, t.w, t.h, t.data.byteLength, a >>> 0, b >>> 0].join(); }
export class TextureCache {
  private map = new Map<string, Promise<GPUTexture>>(); private byData = new Map<string, GPUTexture>(); bytes = 0; pending = 0; done = 0; /** largest texture edge kept (set before loading) */ maxSize = 8192;
  white: GPUTexture; flat: GPUTexture; black: GPUTexture; blackF: GPUTexture; detail: GPUTexture;
  constructor(private dev: GPUDevice) {
    const px = (f: GPUTextureFormat, d: number[]) => { const t = dev.createTexture({ size: [1, 1], format: f, usage: GPUTextureUsage.TEXTURE_BINDING | GPUTextureUsage.COPY_DST }); dev.queue.writeTexture({ texture: t }, new Uint8Array(d), { bytesPerRow: 4 }, [1, 1]); return t; };
    this.white = px('rgba8unorm', [255, 255, 255, 255]); this.black = px('rgba8unorm', [0, 0, 0, 255]); this.flat = px('rgba8unorm', [128, 128, 255, 255]); this.blackF = px('rgb9e5ufloat', [0, 0, 0, 0]); this.detail = makeDetail(dev);
  }
  /** `cap`: longest edge that will be used. The largest mips of many textures are in a second file, only fetched when a preset shows them */
  async fetchBct(url: string, cap = 1e9): Promise<Bct> {
    const get = async (u: string) => { const r = await assetFetch(u); if (!r.ok) throw new Error(`${r.status} ${u}`); return r.arrayBuffer(); }, b = await get(url), h = new Uint32Array(b, 0, 5), k = h[1] >> 8; if (!k) return parseBct(b, url);
    h[1] &= 255; if (cap <= Math.max(h[2], h[3]) >> k) { h[2] = Math.max(1, h[2] >> k); h[3] = Math.max(1, h[3] >> k); h[4] -= k; return parseBct(b, url); }
    const top = await get(url.replace(/\.bct$/, '.top.bct')), all = new Uint8Array(b.byteLength + top.byteLength); all.set(new Uint8Array(b, 0, 20)); all.set(new Uint8Array(top), 20); all.set(new Uint8Array(b, 20), 20 + top.byteLength); return parseBct(all.buffer, url); }
  load(url: string, cap = 1e9, /** lightmaps are only read at mip 0 */ maxMips = 99): Promise<GPUTexture> { cap = Math.min(cap, this.maxSize); const key = url + '|' + cap; let p = this.map.get(key); if (!p) { this.pending++; this.map.set(key, (p = this.fetchBct(url, cap).then(t => { let k = 0; while (Math.max(t.w, t.h) >> k > cap && k < t.mips - 1) k++; const mips = Math.min(maxMips, Math.min(t.mips, 1 + Math.floor(Math.log2(Math.max(t.w, t.h)))) - k);   // k top mips dropped by the quality preset
    const id = fingerprint(t) + '|' + k, same = this.byData.get(id); if (same) return same;   // identical files under two names share one texture
    const tex = this.dev.createTexture({ size: [t.w >> k, t.h >> k], format: t.format, mipLevelCount: mips, usage: GPUTextureUsage.TEXTURE_BINDING | GPUTextureUsage.COPY_DST, label: url }); writeBct(this.dev, tex, t, 0, mips, k); this.byData.set(id, tex); this.bytes += t.data.byteLength; return tex; }).catch(e => { console.error('texture', url, String(e)); return this.white; }).finally(() => { this.done++; }))); } return p; }
}
// tileable value/worley noise --------------------------------------------------
function tileNoise(N: number, seed: number) { const r = mulberry(seed), g = new Float32Array(N * N * N); for (let i = 0; i < g.length; i++) g[i] = r(); return (x: number, y: number, z: number, p: number) => { const X = Math.floor(x), Y = Math.floor(y), Z = Math.floor(z); let fx = x - X, fy = y - Y, fz = z - Z; fx = fx * fx * (3 - 2 * fx); fy = fy * fy * (3 - 2 * fy); fz = fz * fz * (3 - 2 * fz); const at = (a: number, b: number, c: number) => g[((a % p + p) % p % N) + N * (((b % p + p) % p % N) + N * ((c % p + p) % p % N))]; const L = (a: number, b: number, t: number) => a + (b - a) * t;
  return L(L(L(at(X, Y, Z), at(X + 1, Y, Z), fx), L(at(X, Y + 1, Z), at(X + 1, Y + 1, Z), fx), fy), L(L(at(X, Y, Z + 1), at(X + 1, Y, Z + 1), fx), L(at(X, Y + 1, Z + 1), at(X + 1, Y + 1, Z + 1), fx), fy), fz); }; }
export function makeNoise3d(dev: GPUDevice): GPUTexture {
  const S = 64, n = tileNoise(32, 7), mips = 6; let cur = new Float32Array(S * S * S * 4);
  const pts: number[][] = []; const rr = mulberry(99), C = 6; for (let i = 0; i < C * C * C; i++) pts.push([rr(), rr(), rr()]);
  for (let z = 0; z < S; z++) for (let y = 0; y < S; y++) for (let x = 0; x < S; x++) { const u = x / S, v = y / S, w = z / S, i = (x + S * (y + S * z)) * 4;
    let f = 0, a = 0.5, r = 0, ra = 0.5; for (let o = 0, p = 4; o < 4; o++, p *= 2) { const q = n(u * p, v * p, w * p, p); f += a * q; r += ra * (1 - Math.abs(2 * n(u * p + 0.37, v * p + 11.1, w * p + 5.3, p) - 1)); a *= 0.5; ra *= 0.5; }
    let d = 9; const cx = Math.floor(u * C), cy = Math.floor(v * C), cz = Math.floor(w * C); for (let k = -1; k < 2; k++) for (let j = -1; j < 2; j++) for (let l = -1; l < 2; l++) { const X = cx + l, Y = cy + j, Z = cz + k, p = pts[((X + C) % C) + C * (((Y + C) % C) + C * ((Z + C) % C))]; d = Math.min(d, Math.hypot(X + p[0] - u * C, Y + p[1] - v * C, Z + p[2] - w * C)); }
    cur[i] = Math.min(1, Math.max(0, (f / 0.9375 - 0.5) * 1.7 + 0.5)); cur[i + 1] = Math.min(1, d); cur[i + 2] = r / 0.9375; cur[i + 3] = n(u * 32, v * 32, w * 32, 32); }
  const tex = dev.createTexture({ size: [S, S, S], dimension: '3d', format: 'rgba8unorm', mipLevelCount: mips, usage: GPUTextureUsage.TEXTURE_BINDING | GPUTextureUsage.COPY_DST });
  let s = S; for (let m = 0; m < mips; m++) { dev.queue.writeTexture({ texture: tex, mipLevel: m }, Uint8Array.from(cur, x => x * 255 + 0.5), { bytesPerRow: s * 4, rowsPerImage: s }, [s, s, s]); const h = s >> 1; if (h < 1) break; const nx = new Float32Array(h * h * h * 4); for (let z = 0; z < h; z++) for (let y = 0; y < h; y++) for (let x = 0; x < h; x++) for (let c = 0; c < 4; c++) { let q = 0; for (let k = 0; k < 8; k++) q += cur[((x * 2 + (k & 1)) + s * ((y * 2 + ((k >> 1) & 1)) + s * (z * 2 + (k >> 2)))) * 4 + c]; nx[(x + h * (y + h * z)) * 4 + c] = q / 8; } cur = nx; s = h; }
  return tex;
}
/** void-and-cluster style 64² blue noise (4 decorrelated channels via toroidal shifts of 2 patterns) */
export function makeBlueNoise(dev: GPUDevice): GPUTexture {
  const S = 64, N = S * S, gen = (seed: number) => { const rnd = mulberry(seed), E = new Float32Array(N), on = new Uint8Array(N), rank = new Float32Array(N), K = new Float32Array(N), sg = 1.9;
    for (let y = 0; y < S; y++) for (let x = 0; x < S; x++) { const dx = Math.min(x, S - x), dy = Math.min(y, S - y); K[x + y * S] = Math.exp(-(dx * dx + dy * dy) / (2 * sg * sg)); }
    const splat = (i: number, s: number) => { const X = i % S, Y = (i / S) | 0; for (let dy = -8; dy <= 8; dy++) for (let dx = -8; dx <= 8; dx++) E[((X + dx) & 63) + (((Y + dy) & 63) << 6)] += s * K[(dx & 63) + ((dy & 63) << 6)]; };
    for (let i = 0; i < N; i++) E[i] = rnd() * 1e-3;
    for (let r = 0; r < N; r++) { let b = -1, bv = 1e9; for (let i = 0; i < N; i++) if (!on[i] && E[i] < bv) { bv = E[i]; b = i; } on[b] = 1; rank[b] = r; splat(b, 1); }
    return rank; };
  const a = gen(1), b = gen(2), d = new Uint8Array(N * 4); for (let i = 0; i < N; i++) { const x = i & 63, y = i >> 6; d[i * 4] = a[i] / N * 256; d[i * 4 + 1] = b[i] / N * 256; d[i * 4 + 2] = a[((x + 29) & 63) + (((y + 17) & 63) << 6)] / N * 256; d[i * 4 + 3] = b[((x + 13) & 63) + (((y + 37) & 63) << 6)] / N * 256; }
  const t = dev.createTexture({ size: [S, S], format: 'rgba8unorm', usage: GPUTextureUsage.TEXTURE_BINDING | GPUTextureUsage.COPY_DST }); dev.queue.writeTexture({ texture: t }, d, { bytesPerRow: S * 4 }, [S, S]); return t;
}
/** tiling micro-detail: rg normal, b height, a cavity (256², mips) */
function makeDetail(dev: GPUDevice): GPUTexture {
  const S = 256, n = tileNoise(32, 21), H = new Float32Array(S * S); for (let y = 0; y < S; y++) for (let x = 0; x < S; x++) { let f = 0, a = 1; for (let p = 16; p <= 128; p *= 2) { f += a * n(x / S * p, y / S * p, p * 0.31, p); a *= 0.62; } const c = n(x / S * 48, y / S * 48, 3.7, 48); H[x + y * S] = f / 2.3 - (c > 0.8 ? (c - 0.8) * 2.4 : 0); }
  const mips = 9, tex = dev.createTexture({ size: [S, S], format: 'rgba8unorm', mipLevelCount: mips, usage: GPUTextureUsage.TEXTURE_BINDING | GPUTextureUsage.COPY_DST }); let s = S, cur = new Float32Array(S * S * 4);
  for (let y = 0; y < S; y++) for (let x = 0; x < S; x++) { const h = (i: number, j: number) => H[((x + i) & 255) + (((y + j) & 255) << 8)], dx = (h(1, 0) - h(-1, 0)) * 2.6, dy = (h(0, 1) - h(0, -1)) * 2.6, l = 1 / Math.hypot(dx, dy, 1), i = (x + y * S) * 4; cur[i] = -dx * l * 0.5 + 0.5; cur[i + 1] = dy * l * 0.5 + 0.5; cur[i + 2] = Math.min(1, Math.max(0, h(0, 0))); cur[i + 3] = Math.min(1, Math.max(0, 1 - (0.25 * (h(3, 0) + h(-3, 0) + h(0, 3) + h(0, -3)) - h(0, 0)) * 3)); }
  for (let m = 0; m < mips; m++) { dev.queue.writeTexture({ texture: tex, mipLevel: m }, Uint8Array.from(cur, v => v * 255 + 0.5), { bytesPerRow: s * 4 }, [s, s]); const h = s >> 1; if (!h) break; const nx = new Float32Array(h * h * 4); for (let y = 0; y < h; y++) for (let x = 0; x < h; x++) for (let c = 0; c < 4; c++) nx[(x + y * h) * 4 + c] = (cur[(x * 2 + y * 2 * s) * 4 + c] + cur[(x * 2 + 1 + y * 2 * s) * 4 + c] + cur[(x * 2 + (y * 2 + 1) * s) * 4 + c] + cur[(x * 2 + 1 + (y * 2 + 1) * s) * 4 + c]) / 4; cur = nx; s = h; }
  return tex;
}
