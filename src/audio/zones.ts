import type { Vec3 } from '../contracts.ts';
export type Zone = 'hall' | 'tunnel' | 'corridor' | 'train' | 'collapse';
export const ZONES: Zone[] = ['hall', 'tunnel', 'corridor', 'train', 'collapse'];
const S = (a: number, b: number, x: number) => { const t = Math.max(0, Math.min(1, (x - a) / (b - a))); return t * t * (3 - 2 * t); };
// Car B: centre (0.1,-4.2), axis from the Car A end (3,2.6) to the west platform edge (-3.4,-11)
const bx = -6.4, bz = -13.6, bl = Math.hypot(bx, bz), ux = bx / bl, uz = bz / bl;
/** acoustic membership of a point (sums to 1), straight from the level blueprint */
export function zoneWeights(p: Vec3, out: Float32Array): Float32Array {
  const [x, y, z] = p; out.fill(0);
  const a = (1 - S(1.0, 1.35, Math.abs(x - 1.7))) * S(3.4, 4.6, z) * (1 - S(18.4, 19.6, z)) * S(-.7, -.2, y) * (1 - S(2.3, 2.6, y));
  const rx = x - .1, rz = z + 4.2, al = rx * ux + rz * uz, cr = Math.abs(rx * uz - rz * ux), b = (1 - S(1.0, 1.4, cr)) * (1 - S(6.6, 7.8, Math.abs(al))) * S(-.7, -.2, y) * .85;
  const booth = x > 7.5 ? S(7.5, 8.2, x) * .8 : 0;
  let left = 1; const take = (i: number, w: number) => { w = Math.min(left, w); out[i] += w; left -= w; };
  take(3, Math.max(a, b, booth)); take(2, S(-7.6, -9, x) || (x < -7.6 ? S(7.6, 9, -x) : 0)); take(1, S(35, 41, Math.abs(z))); take(4, S(-19, -24, z) * (1 - S(33, 38, -z))); out[0] += left; return out;
}
export const dominant = (w: Float32Array) => { let k = 0; for (let i = 1; i < 5; i++) if (w[i] > w[k]) k = i; return k; };
/** how loudly the reverb of zone [col] reaches a listener in zone [row] */
export const COUPLING = [[1, .6, .28, .4, .9], [.75, 1, .12, .2, .5], [.35, .12, 1, .15, .2], [.42, .2, .12, 1, .3], [.9, .5, .2, .25, 1]];
/** cutoff (Hz) of that leak */
export const LEAK = [[20000, 3500, 1500, 3200, 12000], [4500, 20000, 900, 1600, 3200], [2200, 900, 20000, 1100, 1400], [3000, 1600, 1100, 20000, 2400], [12000, 3000, 1300, 2400, 20000]];
