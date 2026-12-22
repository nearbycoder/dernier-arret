// State shared between the fx passes (owner: engine-fx). One engine per page, so module-level is fine.
import { assetFetch } from '../../assets.ts';
import type { Engine, LightDesc, LightHandle, Quality, Vec3 } from '../../contracts.ts';
export interface FogPuff { pos: Vec3; radius: number; density: number; decay: number; grow: number; rise: number }
export const fx = { dbg: {} as Record<string, any>,
  /** rgba8 written by particles: r = TAA reactive, g = heat shimmer */
  mask: null as GPUTextureView | null,
  /** short-lived extra fog density (gun smoke, explosions, steam) lit by every light. Max 16 used */
  puffs: [] as FogPuff[],
  /** simulated seconds */
  time: 0,
  /** division-model distortion strength used this frame (TAAU resolves straight into lens space) */
  lambda: 0,
};
export function addPuff(pos: Vec3, radius: number, density: number, decay = 0.6, grow = 0.4, rise = 0.12) {
  // merge with a close one: sustained fire thickens the same cloud instead of flooding the list
  for (const p of fx.puffs) { const d = Math.hypot(p.pos[0] - pos[0], p.pos[1] - pos[1], p.pos[2] - pos[2]); if (d < p.radius * 0.6) { p.density = Math.max(p.density, Math.min(p.density + density * 0.6, 0.12)); p.radius = Math.max(p.radius, radius); return; } }
  if (fx.puffs.length >= 16) { let k = 0; for (let i = 1; i < 16; i++) if (fx.puffs[i].density < fx.puffs[k].density) k = i; fx.puffs.splice(k, 1); }
  fx.puffs.push({ pos: [...pos], radius, density, decay, grow, rise });
}
export function stepPuffs(dt: number) { fx.time += dt; for (let i = fx.puffs.length - 1; i >= 0; i--) { const p = fx.puffs[i]; p.density *= Math.exp(-p.decay * dt); p.radius += p.grow * dt; p.grow *= Math.exp(-1.2 * dt); p.pos[1] += p.rise * dt; if (p.density < 0.004) fx.puffs.splice(i, 1); } }

/* ── lens model ───────────────────────────────────────────────────────────────
   Division model in a space where the image corner has radius 1:
     source r_s = r (1-λ) / (1 - λ r²)          (display → rectilinear render)
     display r  = 2 r_s / ((1-λ) + √((1-λ)² + 4 λ r_s²))
   The corner maps to itself, so the whole render is used and there is never a black border. */
export function lensLambda(fovY: number, aspect: number, fisheye: number): number {
  const c = Math.tan(fovY / 2) * Math.hypot(1, aspect); // tan of the corner angle
  return Math.max(0, Math.min(0.6, (1 - Math.atan(c) / c) * 0.86 * fisheye));   // 1 → ~equidistant fisheye
}
/** rectilinear NDC → on-screen NDC */
export function distortNdc(n: [number, number], aspect: number, lambda = fx.lambda): [number, number] {
  const k = 1 / Math.hypot(aspect, 1), x = n[0] * aspect * k, y = n[1] * k, r2 = x * x + y * y, a = 1 - lambda, s = 2 / (a + Math.sqrt(a * a + 4 * lambda * r2)); return [n[0] * s, n[1] * s];
}
/** on-screen NDC → rectilinear NDC */
export function undistortNdc(n: [number, number], aspect: number, lambda = fx.lambda): [number, number] {
  const k = 1 / Math.hypot(aspect, 1), x = n[0] * aspect * k, y = n[1] * k, s = (1 - lambda) / (1 - lambda * (x * x + y * y)); return [n[0] * s, n[1] * s];
}

/* ── transient lights ─────────────────────────────────────────────────────── */
type TL = { h: LightHandle; t: number; decay: number; hold: number };
const TLs: TL[] = [];
/** Short light: `intensity` peak candela, held for `hold` s, then exp decay (1/s). At most 6 alive, shadowless.
    `radius` softens the near field to 1/(d²+r²); `muzzle` = weak on the gun and hands, and on smoke. */
export function transientLight(engine: Engine | null, pos: Vec3, color: Vec3, intensity: number, range: number, decay: number, hold = 0.016, volumetric = 0.5, radius = 0.1, muzzle = false) {
  if (!engine) return; if (TLs.length >= 6) TLs.shift()!.h.remove();
  TLs.push({ h: engine.addLight({ type: 'point', pos: [...pos], color, intensity, range, shadow: 'none', volumetric, radius, soft: true, muzzle } as LightDesc), t: 0, decay, hold });
}
export function stepLights(dt: number) { for (let i = TLs.length - 1; i >= 0; i--) { const l = TLs[i]; l.h.gain = l.t <= l.hold ? 1 : Math.exp(-(l.t - l.hold) * l.decay); l.t += dt; if (l.h.gain < 0.01) { l.h.remove(); TLs.splice(i, 1); } } }
export function clearLights() { for (const l of TLs) l.h.remove(); TLs.length = 0; }

/* ── GPU helpers ──────────────────────────────────────────────────────────── */
const views = new WeakMap<GPUTexture, GPUTextureView>();
export const viewOf = (t: GPUTexture) => { let v = views.get(t); if (!v) views.set(t, v = t.createView()); return v; };
export const qualityIndex = (q: Quality) => ({ low: 0, medium: 1, high: 2, ultra: 3 })[q];
const F: Record<number, [GPUTextureFormat, number]> = { 0: ['bc7-rgba-unorm-srgb', 16], 1: ['bc7-rgba-unorm', 16], 2: ['bc5-rg-unorm', 16], 3: ['bc4-r-unorm', 8] };
/** Loads .bct files (same format & size) as the layers of one 2D array texture. */
export async function loadBctArray(device: GPUDevice, urls: string[], label: string): Promise<GPUTexture> {
  const bufs = await Promise.all(urls.map(async u => { const r = await assetFetch(u); if (!r.ok) throw new Error(`${u}: ${r.status}`); const b = await r.arrayBuffer(); if (new Uint32Array(b, 0, 1)[0] !== 0x31544342) throw new Error(`${u}: not a .bct`); return b; }));
  const h = new Uint32Array(bufs[0], 4, 4), [format, bs] = F[h[0]], w = h[1], hh = h[2], mips = Math.min(h[3], Math.floor(Math.log2(Math.min(w, hh))) - 1);
  const t = device.createTexture({ label, format, size: [w, hh, urls.length], mipLevelCount: mips, usage: GPUTextureUsage.TEXTURE_BINDING | GPUTextureUsage.COPY_DST });
  bufs.forEach((b, l) => { let o = 20; for (let m = 0; m < mips; m++) { const mw = Math.max(1, w >> m), mh = Math.max(1, hh >> m), bw = Math.ceil(mw / 4), bh = Math.ceil(mh / 4); device.queue.writeTexture({ texture: t, mipLevel: m, origin: [0, 0, l] }, b, { offset: o, bytesPerRow: bw * bs, rowsPerImage: bh }, [bw * 4, bh * 4, 1]); o += bw * bh * bs; } });
  return t;
}
