// Runtime lights: flicker, sorting, shadow view/layer management. Owner: engine-core
import type { LightDesc, LightHandle, Vec3 } from '../contracts.ts';
import { m4, v3 } from './math.ts';
const fr = (x: number) => x - Math.floor(x), h1 = (n: number) => fr(Math.sin(n * 127.1 + 11.7) * 43758.5453), vn = (t: number, s: number) => { const i = Math.floor(t), f = t - i, u = f * f * (3 - 2 * f); return h1(i + s * 57) * (1 - u) + h1(i + 1 + s * 57) * u; };
export function flicker(kind: string | undefined, seed: number, t: number): number {
  switch (kind) {
    case 'fluoro': { const w = vn(t * 0.35, seed), buzz = 0.97 + 0.03 * vn(t * 24, seed + 3); if (w < 0.80) return buzz; const b = h1(Math.floor(t * 17) + seed * 31); return b < 0.35 ? 0.08 : b < 0.55 ? 0.5 : buzz; }
    case 'broken': { const cyc = vn(t * 0.55, seed + 9); if (cyc < 0.42) return 0.012 + 0.02 * h1(Math.floor(t * 9) + seed); const b = h1(Math.floor(t * 21) + seed * 13); return b < 0.42 ? 0.03 : b < 0.6 ? 0.35 : 0.95; }
    case 'fire': return 0.62 + 0.36 * vn(t * 5.1, seed) + 0.26 * vn(t * 11.7, seed + 5) + 0.12 * vn(t * 23, seed + 8) - 0.12;
    case 'pulse': return 0.30 + 0.70 * Math.pow(0.5 + 0.5 * Math.sin(t * 2.1 + seed), 1.6);
    default: return 1;
  }
}
export class LightImpl implements LightHandle {
  enabled = true; gain = 1; removed = false; layer = -1; layers = 0; staticVer = -1; hadDyn = false; cur = 0; key = ''; view0 = -1; name = ''; realtime = true; score = 0; vps: Float32Array[] = []; right: Vec3 = [1, 0, 0]; dirN: Vec3 = [0, -1, 0]; boost = 1;
  constructor(public desc: LightDesc, private owner: Lights) {}
  remove() { this.removed = true; this.owner.drop(this); }
}
export const LF = 24, MAXL = 128;
export class Lights {
  all = new Set<LightImpl>(); data = new Float32Array(LF * MAXL); u = new Uint32Array(this.data.buffer); i32 = new Int32Array(this.data.buffer); count = 0; hero: LightImpl | null = null; heroIndex = -1; active: LightImpl[] = []; views = new Float32Array(20 * 64); vi = new Int32Array(this.views.buffer); nViews = 0; groupGain = new Float32Array([1, 1, 1, 1]); disturb = 0; /** layers changed hands: redraw their static casters this frame */ moved = false; private freeLayers: number[]; frame = 0;
  constructor(public nLayers: number, public layerRes: number, public heroRes: number) { this.freeLayers = Array.from({ length: nLayers }, (_, i) => i); }
  add(d: LightDesc) { const l = new LightImpl(d, this); this.all.add(l); return l; }
  drop(l: LightImpl) { this.release(l); this.all.delete(l); if (this.hero === l) this.hero = null; }
  private release(l: LightImpl) { if (l.layer >= 0) { for (let i = 0; i < l.layers; i++) this.freeLayers.push(l.layer + i); this.freeLayers.sort((a, b) => a - b); } l.layer = -1; l.staticVer = -1; }
  private take(n: number) { const f = this.freeLayers; for (let i = 0; i + n <= f.length; i++) { let ok = true; for (let k = 1; k < n; k++) if (f[i + k] !== f[i] + k) { ok = false; break; } if (ok) { const o = f[i]; f.splice(i, n); return o; } } return -1; }
  update(cam: Vec3, t: number) {
    this.frame++; const gs = [0, 0, 0, 0], gw = [0, 0, 0, 0], act = this.active; act.length = 0; let hero: LightImpl | null = null, hb = 0;
    for (const l of this.all) { const d = l.desc, fl = l.enabled ? flicker(d.flicker, d.flickerSeed || 0, t) * l.gain : 0; l.cur = fl; const w = d.intensity * (d.size ? d.size[0] * d.size[1] : 1) * v3.dot(d.color, [0.21, 0.72, 0.07]), g = d.group ?? 0; if (g > 0 || l.name) { gs[g] += w * fl; gw[g] += w; }
      if (!l.realtime || fl <= 0.001 || d.intensity <= 0) continue; const dist = v3.dist(d.pos, cam); if (dist > d.range + 70) continue; l.score = d.intensity * fl * d.range / (4 + dist * dist); act.push(l); if (d.type === 'spot' && d.shadow === 'dynamic' && d.intensity * fl > hb) { hb = d.intensity * fl; hero = l; } }
    for (let g = 0; g < 4; g++) this.groupGain[g] = gw[g] > 0 ? gs[g] / gw[g] : 1; this.hero = hero;
    act.sort((a, b) => b.score - a.score); if (act.length > MAXL) act.length = MAXL;
    // layer allocation: lamps that need one layer first (they all fit), then point lamps (six in a row) by score. The choice depends on the view, hardly on where the player came from: a lamp left out shines through walls
    if (this.frame % 15 === 1) { const cost = (l: LightImpl) => l.desc.type === 'point' ? 6 : 1, rank = (l: LightImpl) => l.score * (l.layer >= 0 ? 1.1 : 1), want = act.filter(l => l !== hero && l.desc.shadow && l.desc.shadow !== 'none').sort((a, b) => cost(a) - cost(b) || rank(b) - rank(a)); let n = 0; const keep: LightImpl[] = []; for (const l of want) { const k = cost(l); if (n + k > this.nLayers) continue; n += k; keep.push(l); }
      if (keep.some(l => l.layer < 0)) { for (const l of this.all) if (l.layer >= 0 && !keep.includes(l)) this.release(l); const place = () => { let ok = true; for (const l of [...keep].reverse()) if (l.layer < 0) { l.layers = cost(l); l.layer = this.take(l.layers); if (l.layer < 0) ok = false; } return ok; };
        if (!place()) { for (const l of keep) this.release(l); place(); } this.moved = true; } }   // no six in a row left: lay all out again, point lamps first
    // pack
    const D = this.data; let vN = 0; this.heroIndex = -1; act.forEach((l, i) => { const o = i * LF, d = l.desc, dir = d.dir ? v3.norm(d.dir) : [0, -1, 0] as Vec3; l.dirN = dir; let right: Vec3 = d.right ? v3.norm(d.right) : v3.norm(v3.cross(dir, Math.abs(dir[1]) > 0.99 ? [1, 0, 0] : [0, 1, 0])); right = v3.norm(v3.sub(right, v3.mul(dir, v3.dot(right, dir)))); l.right = right;
      const g = d.intensity * l.cur; D.set(d.pos, o); D[o + 3] = d.range; D[o + 4] = d.color[0] * g; D[o + 5] = d.color[1] * g; D[o + 6] = d.color[2] * g; this.u[o + 7] = d.type === 'point' ? 0 : d.type === 'spot' ? 1 : 2; D.set(dir, o + 8); D[o + 11] = Math.cos(d.outer ?? 0.7); D.set(right, o + 12); D[o + 15] = Math.cos(d.inner ?? 0.3); D[o + 16] = d.size?.[0] ?? 0; D[o + 17] = d.size?.[1] ?? 0; D[o + 18] = d.volumetric ?? (d.type === 'rect' ? 0.6 : 1);
      const isHero = l === hero; let sh = -1; const n = d.type === 'point' ? 6 : 1; if ((isHero || l.layer >= 0) && vN + n <= 64) { sh = vN; l.view0 = vN; const near = isHero ? 0.06 : 0.06, tan = d.type === 'spot' ? Math.tan(Math.min(d.outer ?? 0.7, 1.45)) * 1.03 : d.type === 'rect' ? 2.6 : 1.015, res = isHero ? this.heroRes : this.layerRes; const key = `${d.pos}|${dir}|${tan}|${right}`; if (key !== l.key) { l.key = key; l.staticVer = -1; l.vps.length = 0; }
        for (let f = 0; f < n; f++) { if (!l.vps[f]) { const fd = d.type === 'point' ? FACES[f] : dir, up: Vec3 = d.type === 'point' ? (Math.abs(fd[1]) > 0.5 ? [0, 0, 1] : [0, 1, 0]) : v3.cross(right, dir), V = m4.lookDir(d.pos, fd, up); l.vps[f] = m4.mul(m4.perspRZ(2 * Math.atan(tan), 1, near), V); } const q = (vN + f) * 20; this.views.set(l.vps[f], q); this.vi[q + 16] = isHero ? -1 : l.layer + f; this.views[q + 17] = near; this.views[q + 18] = tan; this.views[q + 19] = 1 / res; } vN += n; } else l.view0 = -1;
      this.i32[o + 19] = sh; this.u[o + 20] = (isHero ? 1 : 0) | (d.type === 'point' && sh >= 0 ? 2 : 0) | (i < 2 && !isHero ? 4 : 0) | ((d as any).soft ? 8 : 0) | ((d as any).muzzle ? 16 : 0); this.u[o + 21] = d.group ?? 0; D[o + 22] = (d as any).radius ?? (isHero ? 0.022 : d.type === 'point' ? (d.flicker === 'fire' ? 0.22 : 0.05) : d.type === 'rect' ? 0.12 : 0.04); if (isHero) this.heroIndex = i; });
    this.count = act.length; this.nViews = vN;
  }
}
const FACES: Vec3[] = [[1, 0, 0], [-1, 0, 0], [0, 1, 0], [0, -1, 0], [0, 0, 1], [0, 0, -1]];
