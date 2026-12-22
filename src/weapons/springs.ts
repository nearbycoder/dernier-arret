/** Damped spring integrated exactly (stable at any dt, deterministic). x follows target t. */
export class Spring {
  x: number; v = 0;
  constructor(public w: number, public z: number, x = 0) { this.x = x; }
  step(dt: number, t = 0, w = this.w, z = this.z) {
    const d = this.x - t, v = this.v; if (z >= 0.9999) { const e = Math.exp(-w * dt), k = v + w * d; this.x = t + (d + k * dt) * e; this.v = (v - w * k * dt) * e; return this.x; }
    const wd = w * Math.sqrt(1 - z * z), e = Math.exp(-z * w * dt), c = Math.cos(wd * dt), s = Math.sin(wd * dt), b = (v + z * w * d) / wd;
    this.x = t + e * (d * c + b * s); this.v = e * (v * c - (z * w * b + d * wd) * s); return this.x;
  }
  /** add an impulse whose free response peaks at `amp` */
  hit(amp: number, w = this.w, z = this.z) { this.v += amp * w * PEAK(z); }
  /** recoil: snaps out at `up`, comes home at `w` */ snap(dt: number, up: number, w: number, z: number) { return this.step(dt, 0, this.v * this.x >= 0 && Math.abs(this.v) > 1e-9 ? up : w, z); }
  set(x: number) { this.x = x; this.v = 0; }
}
const PEAK = (z: number) => z >= 0.9999 ? Math.E : Math.exp(z / Math.sqrt(1 - z * z) * Math.acos(z)); // 1/peak of unit-velocity response × w
/** smooth 1-D value noise, −1..1, period-free */
export function noise(t: number, seed: number) { const i = Math.floor(t), f = t - i, u = f * f * f * (f * (f * 6 - 15) + 10), h = (n: number) => { let x = Math.imul(n ^ Math.imul(seed, 374761393), 668265263); x = Math.imul(x ^ (x >>> 13), 1274126177); return ((x ^ (x >>> 16)) >>> 0) / 2147483648 - 1; }; return h(i) + (h(i + 1) - h(i)) * u; }
export const fbm = (t: number, s: number) => noise(t, s) * 0.65 + noise(t * 2.17 + 11.3, s + 7) * 0.35;
