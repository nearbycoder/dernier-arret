// node src/zombies/strip.ts <scenario|all> [out.png] [seed] — renders a frame strip of capsule bodies without a GPU
import { SCENARIOS, makeSandbox, runScenario } from './sandbox.ts';
import { drawView } from './debugdraw.ts';
import { TEST_BOXES } from './stub.ts';
import { parseGlb } from '../engine/gltf.ts';
// @ts-ignore node only
const fs = await import('node:fs'), zlib = await import('node:zlib'); const G: any = globalThis, argv = G.process.argv.slice(2);
// @ts-ignore node only
const { gunzipSync } = await import('node:zlib'), raw = (p: any) => { const b = fs.readFileSync(p); return b[0] === 0x1f && b[1] === 0x8b ? gunzipSync(b) : b; };
G.fetch = async (u: string) => { const p = 'public' + u; if (!fs.existsSync(p)) return { ok: false, headers: new Map() }; const b = raw(p); return { ok: true, headers: new Map(), json: async () => JSON.parse(b.toString()) }; };
const cache = new Map<string, any>(); const load = async (u: string) => { let m = cache.get(u); if (!m) { const b = raw('public' + u); m = parseGlb(b.buffer.slice(b.byteOffset, b.byteOffset + b.length), 'http://x' + u); cache.set(u, m); } return m; };
const crcT = Array.from({ length: 256 }, (_, n) => { for (let k = 0; k < 8; k++) n = n & 1 ? 0xedb88320 ^ (n >>> 1) : n >>> 1; return n >>> 0; }); const crc = (b: Uint8Array) => { let c = ~0; for (const x of b) c = crcT[(c ^ x) & 255] ^ (c >>> 8); return ~c >>> 0; };
export function png(px: Uint8Array, w: number, h: number) { const raw = new Uint8Array((w * 3 + 1) * h); for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) for (let k = 0; k < 3; k++) raw[y * (w * 3 + 1) + 1 + x * 3 + k] = px[(y * w + x) * 4 + k]; const ch = (t: string, d: Uint8Array) => { const o = new Uint8Array(12 + d.length), v = new DataView(o.buffer); v.setUint32(0, d.length); for (let i = 0; i < 4; i++) o[4 + i] = t.charCodeAt(i); o.set(d, 8); v.setUint32(8 + d.length, crc(o.subarray(4, 8 + d.length))); return o; }; const hd = new Uint8Array(13), v = new DataView(hd.buffer); v.setUint32(0, w); v.setUint32(4, h); hd.set([8, 2, 0, 0, 0], 8); return Buffer_concat([new Uint8Array([137, 80, 78, 71, 13, 10, 26, 10]), ch('IHDR', hd), ch('IDAT', zlib.deflateSync(raw)), ch('IEND', new Uint8Array(0))]); }
const Buffer_concat = (a: Uint8Array[]) => { const o = new Uint8Array(a.reduce((s, x) => s + x.length, 0)); let i = 0; for (const x of a) { o.set(x, i); i += x.length; } return o; };
const names = argv[0] === 'all' ? Object.keys(SCENARIOS) : argv[0].split(',');
for (const name of names) { const sc = SCENARIOS[name], n = sc.n ?? 14, cols = 7, rows = Math.ceil(n / cols), cw = 190, chh = 190, W = cols * cw, H = rows * chh, px = new Uint8Array(W * H * 4); const s = await makeSandbox({ load, seed: +(argv[2] ?? 1) }); const cam = sc.cam ?? { pos: [3, 1.6, 3], at: [0, .8, -.5], fov: .7 };
  runScenario(s, sc, i => drawView(px, W, (i % cols) * cw, Math.floor(i / cols) * chh, cw - 2, chh - 2, cam as any, s.caps(), TEST_BOXES)); const out = argv[1] && names.length === 1 ? argv[1] : `work/tmp/z_${name}.png`; fs.writeFileSync(out, png(px, W, H)); const z = s.z.debug.zs[0]; console.log(name, out, z ? `${z.st} hp ${z.hp.toFixed(0)} mode ${z.mode}` : '', s.log.filter(l => !/Step|Voice/.test(l.k)).map(l => `${l.t.toFixed(2)}:${l.k}`).slice(0, 14).join(' ')); }
