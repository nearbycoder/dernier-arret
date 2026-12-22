// Synthetic collision + nav for the CONTRACT blueprint: used by headless tests/simulations and as a fallback until the level assets exist.
import type { SpawnPoint, SurfaceKind, Vec3 } from '../contracts.ts';
import { buildPhysics, SURFACES, type TriSoup } from './index.ts';
import { buildNav, navFromPhysics } from './nav.ts';
export function soupBuilder() {
  const tris: number[] = [], surf: number[] = [];
  const quad = (a: Vec3, b: Vec3, c: Vec3, d: Vec3, s: SurfaceKind) => { tris.push(...a, ...b, ...c, ...a, ...c, ...d); const k = SURFACES.indexOf(s); surf.push(k, k); };
  const box = (x0: number, y0: number, z0: number, x1: number, y1: number, z1: number, s: SurfaceKind = 'concrete') => {
    quad([x0, y1, z0], [x0, y1, z1], [x1, y1, z1], [x1, y1, z0], s); quad([x0, y0, z0], [x1, y0, z0], [x1, y0, z1], [x0, y0, z1], s);
    quad([x0, y0, z1], [x1, y0, z1], [x1, y1, z1], [x0, y1, z1], s); quad([x1, y0, z0], [x0, y0, z0], [x0, y1, z0], [x1, y1, z0], s);
    quad([x1, y0, z1], [x1, y0, z0], [x1, y1, z0], [x1, y1, z1], s); quad([x0, y0, z0], [x0, y0, z1], [x0, y1, z1], [x0, y1, z0], s); };
  return { quad, box, done: (): TriSoup => ({ tris: new Float32Array(tris), surf: new Uint8Array(surf) }) };
}
export function blueprintSoup(): TriSoup {
  const { quad, box, done } = soupBuilder(), H = 6, B = -1.15;
  box(-21, -2.2, -63, -3.4, 0, 63); box(3.4, -2.2, -63, 11, 0, 63);                    // platforms + corridor slab
  box(-3.4, -2.4, -63, 3.4, B, 63, 'dirt');                                            // trench bed
  for (const x of [-2.4, -1, 1, 2.4]) box(x - .035, B, -63, x + .035, B + .15, 63, 'metal'); // rails
  // hall walls (openings at z=12 w3, z=-14 w2.5)
  box(-8, 0, -38, -7.5, H, -15.25, 'tile'); box(-8, 0, -12.75, -7.5, H, 10.5, 'tile'); box(-8, 0, 13.5, -7.5, H, 38, 'tile'); box(-8, 2.6, -15.25, -7.5, H, -12.75, 'tile'); box(-8, 2.6, 10.5, -7.5, H, 13.5, 'tile');
  box(7.5, 0, -38, 8, H, -6, 'tile'); box(7.5, 0, -1, 8, H, 20, 'tile'); box(7.5, 0, 27, 8, H, 38, 'tile'); box(10.5, 0, -6, 11, H, -1, 'tile'); box(11, 0, 20, 11.5, H, 27, 'tile'); box(7.5, 0, -6.4, 11, H, -6, 'tile'); box(7.5, 0, -1, 11, H, -.6, 'tile'); box(7.5, 0, 19.6, 11.5, H, 20, 'tile'); box(7.5, 0, 27, 11.5, H, 27.4, 'tile');
  box(-8, 0, -38.5, -3.4, H, -38, 'tile'); box(3.4, 0, -38.5, 8, H, -38, 'tile'); box(-8, 0, 38, -3.4, H, 38.5, 'tile'); box(3.4, 0, 38, 8, H, 38.5, 'tile');
  box(-3.9, B, -63, -3.4, H, -38); box(3.4, B, -63, 3.9, H, -38); box(-3.9, B, 38, -3.4, H, 63); box(3.4, B, 38, 3.9, H, 63); box(-4, B, -63.5, 4, H, -63); box(-4, B, 63, 4, H, 63.5);
  box(-8, H, -63, 8, H + .3, 63);
  // corridor
  box(-12.5, 0, -12.75, -12, 2.7, 10.5, 'tile'); box(-16, 0, -15.5, -15.5, 2.7, 13.5, 'tile'); box(-16, 0, -16, -8, 2.7, -15.5, 'tile'); box(-16, 0, 13.5, -8, 2.7, 14, 'tile'); box(-12.5, 0, -12.75, -8, 2.7, -12.25, 'tile'); box(-12.5, 0, 10, -8, 2.7, 10.5, 'tile'); box(-16, 2.7, -16, -7.5, 3, 14);
  // car A: x .5..2.9, z 4..19, doors at 5.5 9.5 13.5 17.5
  box(.5, B + .5, 4, 2.9, 0, 19, 'metal'); box(.4, 2.2, 4, 3, 2.45, 19, 'metal'); quad([2.9, 0, 4], [3.4, 0, 4], [3.4, 0, 19], [2.9, 0, 19], 'metal'); quad([2.9, 0, 4], [2.9, 0, 19], [3.4, 0, 19], [3.4, 0, 4], 'metal');
  for (const [a, b] of [[4, 4.85], [6.15, 8.85], [10.15, 12.85], [14.15, 16.85], [18.15, 19]]) { box(.5, 0, a, .56, 2.2, b, 'metal'); box(2.84, 0, a, 2.9, 2.2, b, 'metal'); } box(.5, 0, 18.94, 2.9, 2.2, 19, 'metal');
  // car B as an oblique bridge (floor strip) from (3.0,z 3.4) to (-3.4,z -11)
  const a: Vec3 = [3.4, 0, 3.6], b: Vec3 = [-3.9, 0, -11.5], dx = b[0] - a[0], dz = b[2] - a[2], l = Math.hypot(dx, dz), nx = -dz / l * 1.2, nz = dx / l * 1.2;
  const deck = (y: number) => { const p: Vec3[] = [[a[0] - nx, y, a[2] - nz], [b[0] - nx, y, b[2] - nz], [b[0] + nx, y, b[2] + nz], [a[0] + nx, y, a[2] + nz]]; quad(p[0], p[1], p[2], p[3], 'metal'); quad(p[3], p[2], p[1], p[0], 'metal'); }; deck(0); deck(2.3);
  for (const s of [-1, 1]) { const p = (u: number, y: number): Vec3 => [a[0] + dx * u + nx * s, y, a[2] + dz * u + nz * s]; quad(p(.12, 0), p(.8, 0), p(.8, 2.3), p(.12, 2.3), 'metal'); quad(p(.12, 2.3), p(.8, 2.3), p(.8, 0), p(.12, 0), 'metal'); }
  // rubble mound: ridge crossing at z -28
  const RM = (x: number, z: number) => Math.max(B - .1, .5 - Math.abs(z + 28) * .33 - Math.max(0, Math.abs(x) - 2.6) * .55);
  for (let x = -4; x < 4; x += .5) for (let z = -34; z < -22; z += .5) quad([x, RM(x, z), z], [x, RM(x, z + .5), z + .5], [x + .5, RM(x + .5, z + .5), z + .5], [x + .5, RM(x + .5, z), z], 'dirt');
  // trench stairs
  const stairs = (x0: number, dir: number, z: number) => { for (let i = 0; i < 5; i++) { const x = x0 + dir * i * .2, y = -.19 * (i + 1); box(Math.min(x, x + dir * .2), B, z - .5, Math.max(x, x + dir * .2), y, z + .5); } };
  stairs(-3.4, 1, 30); stairs(3.4, -1, 26); stairs(-3.4, 1, -18);
  box(-3.4, B, -43.5, 3.4, 1.5, -42, 'dirt'); box(-3.4, B, 42, 3.4, 1.5, 43.5, 'metal'); // tunnel blockers
  return done();
}
export const BLUEPRINT_SPAWNS: SpawnPoint[] = ([
  ['tn', [0, -1.15, -40.5], 'tunnel', 'north'], ['ts', [0, -1.15, 40.5], 'tunnel', 'south'], ['cn', [-14, 0, -14.6], 'corridor', 'corridor'], ['cs', [-14, 0, 12.6], 'corridor', 'corridor'], ['cg', [-14.9, 0, 0], 'corridor', 'corridor'],
  ['es', [7, 0, -18], 'corridor', 'east'], ['bw', [9, 0, -3.5], 'window', 'east'], ['tr', [9.5, 0, 24], 'floor', 'east'], ['ub', [-1, -1.15, -14], 'floor', 'trench'], ['c1', [-3, -1.15, 20], 'climb', 'trench'], ['c2', [3, -1.15, 30], 'climb', 'trench'], ['c3', [-3, -1.15, -6], 'climb', 'trench'], ['c4', [3, -1.15, -14], 'climb', 'trench'],
  ['ho', [0, .45, -28], 'floor', 'north'], ['wn', [-6.5, 0, -36], 'floor', 'north'], ['ws', [-6.5, 0, 36], 'floor', 'south'], ['en', [6.5, 0, -36], 'floor', 'north'], ['se', [6.5, 0, 36], 'floor', 'south'],
] as [string, Vec3, SpawnPoint['kind'], string][]).map(([id, pos, kind, zone]) => ({ id, pos, yaw: 0, kind, zone }));
export function blueprintNav(phys = buildPhysics(blueprintSoup())) { return buildNav(navFromPhysics(phys, { x0: -16, x1: 11, z0: -42, z1: 42, top: 2, bottom: -1.3 }, [[-5.4, 0, 6], [0, B0, 25], [-14, 0, 0], [5.4, 0, 0], [0, 0, -4], [1.7, 0, 11]])); }
const B0 = -1.15;
