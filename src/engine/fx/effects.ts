// Effect recipes: what every FxName burst and EmitterName emitter spawns. CPU only decides initial conditions; the GPU simulates.
// Units: metres, seconds, m/s. Emission is scene radiance (fluorescent-lit wall ≈ 1).
import type { EmitterName, FxName, FxOpts, Vec3 } from '../../contracts.ts';
import { quat, v3 } from '../math.ts';
import { addPuff, fx } from './shared.ts';
export interface PInit { life: number; s0: number; s1?: number; rot?: number; spin?: number; col?: Vec3; a?: number; drag?: number; grav?: number; turb?: number; gain?: number; grow?: number; delay?: number; floor?: number }
export interface Sink {
  p(kind: string, pos: Vec3, vel: Vec3, o: PInit): void;
  light(pos: Vec3, color: Vec3, intensity: number, range: number, decay: number, hold?: number, vol?: number, radius?: number, muzzle?: boolean): void;
  /** a CPU-traced drop that leaves a blood decal where it lands */
  carrier(pos: Vec3, vel: Vec3, size: number): void;
  ray(o: Vec3, d: Vec3, max: number): { pos: Vec3; normal: Vec3; dist: number } | null;
  cam: Vec3;
}
const R = Math.random, U = (a: number, b: number) => a + (b - a) * R(), N = () => (R() + R() + R() + R() - 2) * 1.2, TAU = Math.PI * 2;
const { add, mul, mad, norm, cross, len, dist } = v3;
const sph = (): Vec3 => { const z = U(-1, 1), a = U(0, TAU), r = Math.sqrt(1 - z * z); return [r * Math.cos(a), z, r * Math.sin(a)]; };
/** direction inside a cone; spread 0 = axis, 1 = hemisphere */
const cone = (d: Vec3, s: number): Vec3 => norm(mad(d, sph(), s * Math.sqrt(R())));
const near = (p: Vec3, r: number): Vec3 => mad(p, sph(), r * Math.cbrt(R()));
const C = { concrete: [.36, .345, .32] as Vec3, tile: [.62, .60, .53] as Vec3, dust: [.50, .47, .42] as Vec3, blood: [.032, .0010, .0008] as Vec3, soot: [.035, .033, .032] as Vec3, gun: [.42, .42, .43] as Vec3, wood: [.30, .19, .10] as Vec3, dirt: [.16, .12, .085] as Vec3, water: [.9, .97, 1] as Vec3 };
const floorOf = (s: Sink, p: Vec3) => s.ray([p[0], p[1] + .05, p[2]], [0, -1, 0], 8)?.pos[1] ?? -1e3;
const reflect = (d: Vec3, n: Vec3): Vec3 => mad(d, n, -2 * v3.dot(d, n));

function puffs(s: Sink, kind: string, n: number, p: Vec3, d: Vec3, spread: number, v0: number, v1: number, o: { s0: number; s1: number; l0: number; l1: number; col: Vec3; a: number; drag?: number; rise?: number; turb?: number; grow?: number; r?: number }) {
  for (let i = 0; i < n; i++) { const f = U(.7, 1.3); s.p(kind, near(p, o.r ?? o.s0), mul(cone(d, spread), U(v0, v1)), { life: U(o.l0, o.l1), s0: o.s0 * f, s1: o.s1 * f * U(.8, 1.2), rot: U(0, TAU), spin: U(-.5, .5), col: mul(o.col, U(.85, 1.15)), a: o.a * U(.7, 1.1), drag: o.drag ?? 5, grav: -(o.rise ?? .12), turb: o.turb ?? .5, grow: o.grow ?? .45 }); }
}
function solids(s: Sink, kind: string, n: number, p: Vec3, d: Vec3, spread: number, v0: number, v1: number, z0: number, z1: number, col: Vec3, fl: number, gloss = .3) {
  for (let i = 0; i < n; i++) { const q = R(); s.p(kind, near(p, .02), mul(cone(d, spread), U(v0, v1) * (1.2 - q * .5)), { life: U(1.4, 3.2), s0: z0 + (z1 - z0) * q * q, rot: U(0, TAU), spin: U(-26, 26), col: mul(col, U(.75, 1.15)), a: 1, drag: .35, grav: 9.8, gain: gloss, floor: fl + z0 }); }
}
function sparks(s: Sink, n: number, p: Vec3, d: Vec3, spread: number, v0: number, v1: number, gain: number, fl: number, life = .55, size = .0022, col: Vec3 = [1, 1, 1]) {
  for (let i = 0; i < n; i++) { const q = R(); s.p('spark', p, mul(cone(d, spread), v0 + (v1 - v0) * q * q), { life: U(.25, 1) * life, s0: size * U(.7, 1.5), s1: size * .5, col, a: 1, drag: 1.6, grav: 9.8, turb: 1, gain: gain * U(.4, 1.5), floor: fl }); }
}
function bloodDrops(s: Sink, n: number, p: Vec3, d: Vec3, spread: number, v0: number, v1: number, size: number, fl: number) {
  for (let i = 0; i < n; i++) { const q = R(); s.p('drop', near(p, .03), mul(cone(d, spread), v0 + (v1 - v0) * q * q), { life: U(.7, 1.6), s0: size * (.35 + .9 * (1 - q) * R()), col: C.blood, a: 1, drag: .7, grav: 9.8, floor: fl }); }
}
function carriers(s: Sink, n: number, p: Vec3, d: Vec3, spread: number, v0: number, v1: number, size: number) { for (let i = 0; i < n; i++) s.carrier(p, mul(cone(d, spread), U(v0, v1)), size * U(.5, 1.35)); }

/** rounds fired lately (decays with sim time): follow-up shots add less smoke, or a long burst stacks into a bright ball */
let heat = 0, heatT = 0;
type Fx = (s: Sink, p: Vec3, o: Required<Pick<FxOpts, 'dir' | 'normal' | 'scale'>> & FxOpts) => void;
export const BURSTS: Record<FxName, Fx> = {
  muzzle(s, p, o) {
    const d = norm(o.dir), k = o.scale, pow = U(.75, 1.25), v = o.velocity ?? [0, 0, 0];
    s.p('mz_front', mad(p, d, .05 * k), v, { life: U(.014, .026), s0: .062 * k * pow, s1: .085 * k * pow, rot: U(0, TAU), col: [1, .92, .78], a: 1, gain: 90, grow: 1 });
    s.p('mz_front', mad(p, d, .17 * k), v, { life: U(.012, .022), s0: .034 * k * U(.6, 1.7), rot: U(0, TAU), col: [1, .84, .62], a: .8, gain: 44, grow: 1 });
    s.p('mz_jet', p, mul(d, .01), { life: U(.014, .026), s0: .17 * k * pow, col: [1, .88, .70], a: 1, gain: 60, grow: 1 });
    s.p('glow', mad(p, d, .08), v, { life: .022, s0: .15 * k, col: [1, .66, .38], a: 1, gain: .5 });
    if (k > 1.1 && R() < .25) s.p('fireball', mad(p, d, .24 * k), mul(d, 2), { life: .05, s0: .04 * k, s1: .08 * k, rot: U(0, TAU), col: [1, .8, .6], a: .8, gain: 9 });
    sparks(s, Math.round(U(1, 7)), p, d, .35, 6, 26, 90, -1e3, .16, .0013);
    if (fx.time < heatT) heat = 0; heat = heat * Math.exp(-(fx.time - heatT) * 1.6) + 1; heatT = fx.time; const thin = 1 / (1 + .7 * (heat - 1));
    puffs(s, 'smoke', heat < 1.6 ? 3 : R() < .55 ? 1 : 0, mad(p, d, .10), d, .30, .8, 3.4, { s0: .035 * k, s1: .38 * k, l0: .5, l1: 1.5, col: C.gun, a: .045 * Math.max(thin, .35), drag: 5.5, rise: .25, turb: .7, r: .03 });
    const w = s.ray(p, d, .75), fwd = w ? Math.max(.03, Math.min(.55, w.dist - .18)) : .55;   // never behind the wall the barrel points at
    s.light(mad(p, d, fwd), [1, .69, .40], 46 * k * pow, 15, 90, .012, .08, .25, true); addPuff(mad(p, d, .9), .9, .05 * k * thin, .35, .25);
  },
  muzzle_smoke(s, p, o) { for (let i = 0; i < 3; i++) s.p('wisp', near(p, .006), add(mul(o.dir, .08), [N() * .02, .12, N() * .02]), { life: U(.8, 1.7), s0: .035, s1: .13, col: C.gun, a: .30, drag: 1.2, grav: -.12, turb: .25, rot: N() * .3, delay: i * .14, grow: .8 }); },
  tracer(s, p, o) { const e = o.end ?? mad(p, o.dir, 40), L = Math.max(dist(p, e), .5), d = norm(v3.sub(e, p)), sp = 190; s.p('ember', mad(p, d, Math.min(1.2, L * .2)), mul(d, sp), { life: Math.min(.35, Math.max(.02, (L - 1) / sp)), s0: .004, col: o.color ?? [1, .86, .62], a: 1, gain: 9 }); },
  impact_concrete(s, p, o) {
    const n = o.normal, k = o.scale, out = norm(mad(n, reflect(o.dir, n), .35)), fl = floorOf(s, mad(p, n, .1)), q = mad(p, n, .02);
    puffs(s, 'dust', 4, q, out, .5, 1.5, 6, { s0: .02 * k, s1: .25 * k, l0: .4, l1: 1, col: C.dust, a: .36, drag: 7 }); puffs(s, 'smoke2', 4, q, out, .4, 1, 5, { s0: .025 * k, s1: .34 * k, l0: .5, l1: 1.4, col: C.dust, a: .32, drag: 6.5 }); puffs(s, 'smoke2', 2, q, n, .8, .4, 1.6, { s0: .06 * k, s1: .55 * k, l0: 1, l1: 2.3, col: C.dust, a: .15, drag: 3.5 });
    solids(s, 'chip', 14, q, out, .75, 1.5, 7.5, .002, .014 * k, C.concrete, fl); solids(s, 'chip', 22, q, out, .5, 3, 12, .0008, .0032, C.concrete, fl); if (R() < .4) sparks(s, 5, q, out, .6, 4, 13, 60, fl, .22, .0015);
  },
  impact_tile(s, p, o) {
    const n = o.normal, k = o.scale, out = norm(mad(n, reflect(o.dir, n), .3)), fl = floorOf(s, mad(p, n, .1)), q = mad(p, n, .025);
    puffs(s, 'dust', 5, q, out, .5, 1.5, 7, { s0: .02 * k, s1: .26 * k, l0: .35, l1: .9, col: [.52, .50, .45], a: .34, drag: 7.5 }); puffs(s, 'smoke2', 4, q, out, .4, 1, 5.5, { s0: .025 * k, s1: .34 * k, l0: .5, l1: 1.3, col: [.52, .50, .45], a: .30, drag: 7 }); puffs(s, 'smoke2', 2, q, n, .8, .4, 1.4, { s0: .06, s1: .6 * k, l0: .9, l1: 2.2, col: C.tile, a: .13, drag: 3.5 });
    solids(s, 'tile', 16, q, out, .85, 1, 5.5, .009, .044 * k, C.tile, fl, 1.8); solids(s, 'tile', 34, q, out, .6, 2, 10, .002, .010, C.tile, fl, 1.2); solids(s, 'chip', 12, q, out, .6, 1, 6, .001, .008, C.concrete, fl);
    if (R() < .25) sparks(s, 4, q, out, .6, 4, 11, 50, fl, .2, .0015);
  },
  impact_metal(s, p, o) {
    const n = o.normal, out = norm(mad(n, reflect(o.dir, n), .8)), fl = floorOf(s, mad(p, n, .1)), q = mad(p, n, .015), k = o.scale;
    sparks(s, Math.round(U(22, 44) * k), q, out, .62, 2, 19, 240, fl, .6, .0022); sparks(s, 12, q, n, 1, .5, 5, 140, fl, .3, .0016); s.p('flare', q, [0, 0, 0], { life: .05, s0: .11 * k, s1: .04, col: [1, .74, .42], a: 1, gain: 22 });
    puffs(s, 'smoke', 2, q, n, .5, .3, 1.6, { s0: .02, s1: .2 * k, l0: .5, l1: 1.1, col: C.gun, a: .2, drag: 5 }); s.light(mad(p, n, .12), [1, .66, .33], 5 * k, 4, 22, .02, .2);
  },
  impact_glass(s, p, o) { const n = o.normal, fl = floorOf(s, mad(p, n, .1)), q = mad(p, n, .01); solids(s, 'glass', 26, q, norm(mad(o.dir, n, .2)), .9, .6, 5, .003, .035 * o.scale, [1, 1, 1], fl); solids(s, 'glass', 18, q, n, .9, .8, 4.5, .002, .014, [1, 1, 1], fl); puffs(s, 'dust', 2, q, n, .6, .5, 2, { s0: .02, s1: .18, l0: .3, l1: .7, col: [.8, .85, .85], a: .3, drag: 6 }); },
  impact_wood(s, p, o) { const n = o.normal, out = norm(mad(n, reflect(o.dir, n), .3)), fl = floorOf(s, mad(p, n, .1)), q = mad(p, n, .02); solids(s, 'splinter', 16, q, out, .7, 1.2, 7, .006, .034 * o.scale, C.wood, fl); solids(s, 'chip', 12, q, out, .7, 1, 6, .001, .005, C.wood, fl); puffs(s, 'dust', 4, q, out, .5, .8, 3.6, { s0: .02, s1: .24, l0: .4, l1: 1, col: [.42, .32, .22], a: .5, drag: 6 }); },
  impact_water(s, p, o) { BURSTS.splash(s, p, { ...o, scale: o.scale * .75 }); },
  impact_dirt(s, p, o) { const n = o.normal, fl = floorOf(s, mad(p, n, .1)), q = mad(p, n, .02); solids(s, 'chip', 26, q, n, .6, 1.5, 6.5, .002, .014 * o.scale, C.dirt, fl, .05); puffs(s, 'dust', 6, q, n, .45, 1, 4.6, { s0: .03, s1: .34, l0: .5, l1: 1.2, col: [.30, .24, .18], a: .75, drag: 5.5 }); puffs(s, 'smoke2', 2, q, n, .8, .3, 1, { s0: .08, s1: .6, l0: 1.2, l1: 2.2, col: [.34, .28, .22], a: .22, drag: 3 }); },
  blood_spray(s, p, o) {
    const d = norm(o.dir), k = o.scale, back = norm(mad(o.normal, d, -.4)), fl = floorOf(s, p);
    for (let i = 0; i < 3; i++) s.p('sheet', near(p, .03), mul(cone(d, .32), U(1.8, 5.2)), { life: U(.22, .42), s0: .05 * k, s1: U(.17, .33) * k, col: C.blood, a: 1, drag: 3.2, grav: 7, grow: .55 });
    s.p('sheet', p, mul(cone(back, .4), U(1, 2.6)), { life: U(.18, .32), s0: .035 * k, s1: .15 * k, col: C.blood, a: 1, drag: 4, grav: 6, grow: .55 }); s.p('drops', p, mul(d, 1.6), { life: .34, s0: .05 * k, s1: .30 * k, rot: U(0, TAU), col: C.blood, a: 1, drag: 4, grav: 5, grow: .5 });
    bloodDrops(s, Math.round(26 * k), p, d, .42, 1.5, 9, .0062, fl); bloodDrops(s, Math.round(14 * k), p, back, .6, .6, 4.5, .005, fl);
    puffs(s, 'smoke', 3, p, d, .4, .8, 3.6, { s0: .035 * k, s1: .30 * k, l0: .28, l1: .62, col: [.034, .0012, .0010], a: .36, drag: 5.5, rise: -.3, turb: .9 }); carriers(s, Math.round(5 * k), p, d, .38, 2.5, 8.5, .16 * k); carriers(s, 2, p, back, .8, .8, 3, .09 * k);
  },
  blood_mist(s, p, o) { const d = norm(o.dir), k = o.scale; puffs(s, 'smoke', 4, p, d, .6, .4, 2.6, { s0: .05 * k, s1: .42 * k, l0: .45, l1: 1, col: [.034, .0012, .0010], a: .36, drag: 4.5, rise: -.35, turb: .8 }); bloodDrops(s, 12, p, d, .8, .5, 3.5, .003, floorOf(s, p)); },
  head_pop(s, p, o) {
    const d = norm(add(mul(o.dir, .8), [0, .75, 0])), k = o.scale, fl = floorOf(s, p);
    for (let i = 0; i < 7; i++) s.p('sheet', near(p, .06), mul(cone(d, .75), U(1.5, 5.6)), { life: U(.26, .55), s0: .07 * k, s1: U(.22, .46) * k, col: C.blood, a: 1, drag: 2.8, grav: 8, grow: .55 });
    for (let i = 0; i < 10; i++) s.p('glob', near(p, .07), mul(cone(d, .8), U(1.5, 6)), { life: U(.8, 1.4), s0: U(.012, .042) * k, col: mul(C.blood, U(.7, 1.2)), a: 1, drag: .8, grav: 9.8, rot: 0, floor: fl });
    s.p('drops', p, mul(d, 1.4), { life: .5, s0: .10 * k, s1: .62 * k, rot: U(0, TAU), col: C.blood, a: 1, drag: 3, grav: 6, grow: .5 }); s.p('drops', p, mul(d, 2.6), { life: .42, s0: .06 * k, s1: .42 * k, rot: U(0, TAU), col: C.blood, a: 1, drag: 3, grav: 6, grow: .5 });
    bloodDrops(s, Math.round(90 * k), p, d, .85, 1, 9.5, .0078, fl); solids(s, 'chip', 12, p, d, .8, 1.5, 6, .003, .013, [.42, .32, .27], fl, .9);
    puffs(s, 'smoke', 6, p, d, .7, .5, 3.6, { s0: .07 * k, s1: .52 * k, l0: .35, l1: .95, col: [.034, .0012, .0010], a: .5, drag: 5, rise: -.25, turb: 1 }); carriers(s, 12, p, d, .8, 2, 7.5, .20 * k); addPuff(p, .5, .06, 1.6);
  },
  gib_burst(s, p, o) {
    const k = o.scale, fl = floorOf(s, p), up: Vec3 = norm(add(mul(o.dir, .6), [0, 1, 0]));
    for (let i = 0; i < 12; i++) s.p('sheet', near(p, .2 * k), mul(cone(up, 1), U(2, 7.5)), { life: U(.3, .65), s0: .09 * k, s1: U(.3, .62) * k, col: C.blood, a: 1, drag: 2.6, grav: 8.5, grow: .55 });
    for (let i = 0; i < 26; i++) s.p('glob', near(p, .22 * k), mul(cone(up, 1), U(2, 8.5)), { life: U(1, 1.8), s0: U(.014, .06) * k, col: mul(C.blood, U(.6, 1.2)), a: 1, drag: .6, grav: 9.8, floor: fl });
    for (let i = 0; i < 4; i++) s.p('drops', near(p, .2), mul(cone(up, .8), 2.4), { life: .55, s0: .14 * k, s1: .8 * k, rot: U(0, TAU), col: C.blood, a: 1, drag: 3, grav: 6, grow: .5 });
    bloodDrops(s, Math.round(170 * k), p, up, 1, 1.5, 11, .0095, fl); puffs(s, 'smoke', 9, p, up, 1, .6, 4, { s0: .12 * k, s1: .85 * k, l0: .5, l1: 1.3, col: [.034, .0012, .0010], a: .5, drag: 4.5, rise: -.2, turb: 1 }); carriers(s, 18, p, up, 1, 2.5, 9, .26 * k); addPuff(p, .8, .08, 1.4);
  },
  explosion(s, p, o) {
    const k = o.scale, g = floorOf(s, add(p, [0, .3, 0])), fl = g < -100 ? p[1] - .2 : g, c: Vec3 = [p[0], Math.max(p[1], fl + .25), p[2]], n: Vec3 = [0, 1, 0];
    s.p('glow', c, [0, 0, 0], { life: .09, s0: 3.4 * k, s1: 4.2 * k, col: [1, .66, .36], a: 1, gain: 4 }); s.p('mz_front', c, [0, 0, 0], { life: .05, s0: 1.1 * k, s1: 1.7 * k, rot: U(0, TAU), col: [1, .85, .66], a: 1, gain: 90, grow: 1 });
    for (let i = 0; i < 2; i++) s.p(i ? 'blast_b' : 'blast', add(c, [N() * .2 * k, (.45 + .2 * i) * k, N() * .2 * k]), [N() * .5, 1.6, N() * .5], { life: U(1.3, 1.6), s0: .75 * k, s1: (i ? 2.0 : 2.6) * k, rot: N() * .3, spin: N() * .1, col: [.13, .12, .115], a: 1, drag: 1.4, gain: i ? 5 : 4, grow: .38 });
    for (let i = 0; i < 9; i++) s.p('fireball', near(add(c, [0, .3 * k, 0]), .4 * k), mul(norm(add(sph(), [0, .5, 0])), U(3, 9) * k), { life: U(.35, .85), s0: .25 * k, s1: U(.7, 1.3) * k, rot: U(0, TAU), spin: N(), col: [1, .85, .7], a: 1, drag: 5.5, gain: 26, grow: .5 });
    puffs(s, 'smoke', 12, add(c, [0, .5 * k, 0]), n, 1, 1.5, 6.5, { s0: .4 * k, s1: 2.3 * k, l0: 3.8, l1: 7.5, col: [.055, .052, .05], a: .85, drag: 3.2, rise: .4, turb: .9, r: .5 * k });
    for (let i = 0; i < 18; i++) { const a = (i + R()) / 18 * TAU, d: Vec3 = [Math.cos(a), .06, Math.sin(a)]; s.p('smoke2', [c[0] + d[0] * .4, fl + .2, c[2] + d[2] * .4], mul(d, U(6, 12) * k), { life: U(1.4, 3.2), s0: .25 * k, s1: U(1.1, 1.9) * k, rot: U(0, TAU), spin: N() * .4, col: C.dust, a: .5, drag: 4.2, grav: -.1, turb: .6, grow: .45 }); }
    sparks(s, 110, c, n, 1.1, 4, 30, 320, fl, 1.1, .0034); solids(s, 'chip', 60, c, n, 1, 4, 17, .004, .038 * k, C.concrete, fl); solids(s, 'splinter', 14, c, n, 1, 4, 14, .01, .05, C.wood, fl);
    for (let i = 0; i < 36; i++) s.p('ember', near(c, .5 * k), mul(cone(n, 1), U(1, 6)), { life: U(1.5, 4), s0: U(.002, .005), col: [1, .8, .6], a: 1, drag: 2.2, grav: .15, turb: 4, gain: 16 });
    s.p('heat', add(c, [0, .6, 0]), [0, .8, 0], { life: 1.6, s0: 1.4 * k, s1: 2.2 * k, a: 1 }); s.light(add(c, [0, .5, 0]), [1, .62, .30], 650 * k, 32, 9, .05, .5); s.light(add(c, [0, .9, 0]), [1, .40, .12], 160 * k, 16, 2.6, .12, .5); addPuff(add(c, [0, .8, 0]), 2.6 * k, .55, .22, .5, .12);
    BURSTS.dust_fall(s, add(c, [0, 4.2, 0]), { ...o, scale: 2.2 });
  },
  sparks_burst(s, p, o) { const d = o.dir, fl = floorOf(s, p), k = o.scale; sparks(s, Math.round((o.count ?? 38) * k), p, d, .85, 1, 8.5, 220, fl, 1, .0023); s.p('flare', p, [0, 0, 0], { life: .07, s0: .16 * k, col: [.80, .88, 1], a: 1, gain: 34 }); puffs(s, 'smoke', 2, p, [0, 1, 0], .5, .2, .8, { s0: .04, s1: .3, l0: .8, l1: 1.6, col: C.gun, a: .25, drag: 3 }); s.light(p, [1, .72, .42], 14 * k, 7, 14, .03, .3); },
  dust_fall(s, p, o) { const k = o.scale, fl = floorOf(s, p); for (let i = 0; i < 6 * k; i++) s.p('smoke2', add(p, [N() * .5 * k, -R() * .3, N() * .5 * k]), [N() * .1, -U(.3, 1.4), N() * .1], { life: U(1.6, 3.4), s0: .07, s1: U(.4, .85), rot: U(0, TAU), spin: N() * .3, col: C.dust, a: .24, drag: 1, grav: .5, turb: .4, delay: R() * .5 }); for (let i = 0; i < 40 * k; i++) s.p('chip', add(p, [N() * .45 * k, 0, N() * .45 * k]), [N() * .2, -R() * .6, N() * .2], { life: U(1.2, 2.4), s0: .0012 + .009 * R() ** 4, rot: U(0, TAU), spin: U(-9, 9), col: C.concrete, a: 1, drag: .25, grav: 9.8, delay: R() * .7, floor: fl }); },
  splash(s, p, o) {
    const k = o.scale, y = p[1]; for (let i = 0; i < 2; i++) s.p('crown', add(p, [N() * .03, 0, N() * .03]), [0, 0, 0], { life: U(.35, .5) * Math.sqrt(k), s0: .13 * k, s1: .22 * k, rot: N() * .2, col: C.water, a: .9, delay: i * .03 });
    for (let i = 0; i < 26 * k; i++) s.p('water', near(p, .03), mul(cone([0, 1, 0], .55), U(1, 4.6) * Math.sqrt(k)), { life: U(.4, .95), s0: U(.0012, .0045), col: C.water, a: 1, drag: .5, grav: 9.8, floor: y }); for (let i = 0; i < 2; i++) s.p('ripple', [p[0], y + .006, p[2]], [0, 0, 0], { life: .9 + i * .3, s0: .06 * k, s1: .75 * k, rot: U(0, TAU), col: C.water, a: .16, delay: i * .16, grow: .8 });
    puffs(s, 'smoke', 1, p, [0, 1, 0], .4, .5, 1.2, { s0: .05, s1: .3 * k, l0: .3, l1: .5, col: [.6, .65, .68], a: .18, drag: 4 });
  },
  powerup_burst(s, p, o) { const c = o.color ?? [1, .75, .3]; for (let i = 0; i < 46; i++) s.p('ember', near(p, .1), mul(sph(), U(1, 5)), { life: U(.5, 1.3), s0: .003, col: c, a: 1, drag: 3.2, grav: -.6, turb: 5, gain: 30 }); s.p('flare', p, [0, 0, 0], { life: .22, s0: .5, s1: .9, col: c, a: 1, gain: 4 }); s.light(p, c, 12, 7, 5, .05, .4); },
  electric_arc(s, p, o) {
    const e = o.end ?? mad(p, cone(o.dir, .7), U(.2, .5) * o.scale), L = dist(p, e), seg = (a: Vec3, b: Vec3, w: number, g: number) => { const d = v3.sub(b, a), l = len(d); s.p('arc', mad(a, d, .5), mul(d, 1e-3 / Math.max(l, 1e-4)), { life: .05, s0: l * .55, s1: l * .55, col: [.62, .76, 1], a: w, gain: g }); };
    // `arc` is drawn as a long thin quad: aspect is encoded in opacity-independent width by overlaying a hot core on a soft body
    let a = p; const n = Math.max(4, Math.ceil(L / .05)); for (let i = 1; i <= n; i++) { const b = i === n ? e : add(v3.lerp(p, e, i / n), mul(sph(), L * .09)); seg(a, b, 1, 60); if (R() < .22) seg(b, add(b, mul(sph(), L * .22)), .6, 30); a = b; }
    s.p('flare', p, [0, 0, 0], { life: .06, s0: .09, col: [.6, .75, 1], a: 1, gain: 40 }); s.p('flare', e, [0, 0, 0], { life: .06, s0: .07, col: [.6, .75, 1], a: 1, gain: 40 }); sparks(s, 6, e, o.normal, 1, .6, 4, 160, floorOf(s, e), .6, .0018); s.light(v3.lerp(p, e, .5), [.62, .76, 1], 22, 8, 40, .02, .5);
  },
};

export interface EmState { name: EmitterName; pos: Vec3; dir: Vec3; gain: number; scale: number; color?: Vec3; t: number; acc: number[]; next: number; floor: number; dead: boolean; vel?: Vec3 }
type Em = (s: Sink, e: EmState, dt: number) => void;
/** how many to spawn this frame for a rate; slot = independent accumulator */
const rate = (e: EmState, slot: number, r: number, dt: number) => { e.acc[slot] = (e.acc[slot] ?? R()) + r * e.gain * dt; const n = Math.floor(e.acc[slot]); e.acc[slot] -= n; return Math.min(n, 256); };
const disc = (p: Vec3, r: number): Vec3 => { const a = U(0, TAU), q = r * Math.sqrt(R()); return [p[0] + Math.cos(a) * q, p[1], p[2] + Math.sin(a) * q]; };
function flames(s: Sink, e: EmState, dt: number, o: { big: number; h: number; r: number; soot: number; ember: number; gain: number }) {
  const k = e.scale, n = rate(e, 0, o.big, dt); for (let i = 0; i < n; i++) { const c = R(), h = o.h * k * U(.65, 1.2), w = h * .62 / 1.67; s.p(c < .5 ? 'flame_a' : 'flame_c', add(disc(e.pos, o.r * k), [0, -.05, 0]), [N() * .05, U(.05, .3), N() * .05], { life: U(.9, 1.7), s0: w * .8, s1: w * U(.95, 1.25), rot: N() * .5, col: [1, .93, .85], a: U(.65, 1), gain: o.gain }); }
  for (let i = rate(e, 1, o.big * 1.5, dt); i > 0; i--) { const h = o.h * k * U(.22, .5); s.p('flame_b', disc(e.pos, o.r * 1.35 * k), [N() * .05, .05, N() * .05], { life: U(.5, 1.1), s0: h * .25, s1: h * .28, rot: N() * .6, col: [1, .95, .9], a: 1, gain: o.gain * 1.2 }); }
  for (let i = rate(e, 2, o.soot, dt); i > 0; i--) s.p('smoke', add(disc(e.pos, o.r * .7 * k), [0, o.h * k * U(.75, 1.1), 0]), [N() * .15, U(.7, 1.3), N() * .15], { life: U(2.4, 4.6), s0: .16 * k, s1: U(.7, 1.3) * k, rot: U(0, TAU), spin: N() * .4, col: C.soot, a: .36, drag: .5, grav: -.25, turb: .55, grow: .7 });
  for (let i = rate(e, 3, o.ember, dt); i > 0; i--) s.p('ember', add(disc(e.pos, o.r * k), [0, o.h * k * R() * .6, 0]), [N() * .5, U(.8, 2.6), N() * .5], { life: U(.8, 2.8), s0: U(.0012, .0032), col: [1, .85, .7], a: 1, drag: .9, grav: -.9, turb: 5, gain: 22 });
  for (let i = rate(e, 4, 2.2, dt); i > 0; i--) s.p('heat', add(e.pos, [0, o.h * k * .8, 0]), [0, .5, 0], { life: 1.2, s0: o.r * k * 1.5 + .15, s1: o.r * k * 2.1 + .2, a: .8 });
}
export const EMITTERS: Record<EmitterName, Em> = {
  fire: (s, e, dt) => flames(s, e, dt, { big: 8, h: 1.35, r: .38, soot: 3.2, ember: 9, gain: 15 }),
  fire_small: (s, e, dt) => flames(s, e, dt, { big: 4, h: .5, r: .1, soot: 1, ember: 2, gain: 13 }),
  fire_oil: (s, e, dt) => flames(s, e, dt, { big: 9, h: 1.9, r: .75, soot: 7, ember: 9, gain: 14 }),
  embers(s, e, dt) { for (let i = rate(e, 0, 14 * e.scale, dt); i > 0; i--) s.p('ember', near(e.pos, .6 * e.scale), [N() * .3, U(.2, 1.2), N() * .3], { life: U(1.5, 4.5), s0: U(.0012, .003), col: [1, .85, .7], a: 1, drag: .8, grav: -.35, turb: 4, gain: 18 }); },
  smoke_column(s, e, dt) { const k = e.scale; for (let i = rate(e, 0, 1.6, dt); i > 0; i--) s.p('column', e.pos, [N() * .05, .35, N() * .05], { life: U(2.6, 3.6), s0: .35 * k, s1: .7 * k, rot: N() * .3, col: [.09, .088, .085], a: .55, drag: .1, turb: .2 }); for (let i = rate(e, 1, 3.4, dt); i > 0; i--) s.p('smoke', add(e.pos, [N() * .12 * k, 1.1 * k, N() * .12 * k]), [N() * .12, U(.7, 1.1), N() * .12], { life: U(4, 7), s0: .28 * k, s1: U(1.1, 1.8) * k, rot: U(0, TAU), spin: N() * .3, col: [.075, .073, .07], a: .42, drag: .25, grav: -.08, turb: .4, grow: .75 }); },
  steam(s, e, dt) { const k = e.scale, burst = .55 + .45 * Math.sin(e.t * 1.7 + Math.sin(e.t * .63) * 3); for (let i = rate(e, 0, 16 * burst, dt); i > 0; i--) s.p('smoke2', near(e.pos, .015), mul(cone(e.dir, .16), U(1.6, 3.4) * k), { life: U(.9, 2), s0: .03 * k, s1: U(.4, .75) * k, rot: U(0, TAU), spin: N() * .6, col: [.55, .57, .58], a: .085, drag: 1.9, grav: -.45, turb: .8, grow: .75 }); },
  drip(s, e, dt) { e.next -= dt * e.gain; if (e.next <= 0) { e.next = U(.35, 2.6) / e.scale; s.p('drip', near(e.pos, .015), [0, 0, 0], { life: 1.6, s0: .0028, col: C.water, a: .9, grav: 9.8, floor: e.floor }); } },
  rain_shaft(s, e, dt) { // cylinder under the hole; sizes follow the real drop spectrum, terminal velocity 5–9 m/s, slight gusting
    const k = e.scale, w = [Math.sin(e.t * .31) * .5, 0, Math.cos(e.t * .23) * .4]; for (let i = rate(e, 0, 1500 * k, dt); i > 0; i--) { const q = R(), v = 5 + 4 * q, a = U(0, TAU), r = Math.sqrt(R()); s.p('rain', [e.pos[0] + Math.cos(a) * r * 2.6 * k, e.pos[1] + R() * v * dt, e.pos[2] + Math.sin(a) * r * 3 * k], [w[0] + N() * .15, -v, w[2] + N() * .15], { life: 1.35, s0: .0007 + .0011 * q, col: C.water, a: .85, floor: e.floor }); }
    for (let i = rate(e, 1, 3 * k, dt); i > 0; i--) s.p('smoke2', [e.pos[0] + N() * 1.6 * k, e.floor + .15, e.pos[2] + N() * 1.8 * k], [N() * .2, .1, N() * .2], { life: U(2, 4), s0: .3, s1: 1.1, rot: U(0, TAU), col: [.6, .64, .67], a: .07, drag: .5, turb: .3 }); },
  dust_motes(s, e, dt) { // follows the camera when it is inside: a box of slow specks that only show in light
    const k = e.scale, c = dist(e.pos, s.cam) < 6 * k ? s.cam : e.pos; for (let i = rate(e, 0, 46 * k, dt); i > 0; i--) s.p('mote', add(c, [U(-3.5, 3.5) * k, U(-1.4, 1.6), U(-3.5, 3.5) * k]), [N() * .03, N() * .02 - .01, N() * .03], { life: U(5, 11), s0: .0006 + .0016 * R() ** 3, col: [.9, .87, .8], a: .9, drag: .4, turb: .10 }); },
  sparks_broken(s, e, dt) { e.next -= dt * e.gain; if (e.next <= 0) { const b = R(); e.next = b < .55 ? U(.04, .22) : U(1.2, 6); BURSTS.sparks_burst(s, e.pos, { dir: e.dir, normal: e.dir, scale: e.scale * U(.35, 1.1) }); if (R() < .4) BURSTS.electric_arc(s, e.pos, { dir: e.dir, normal: e.dir, scale: e.scale * .6 }); } },
  blood_jet(s, e, dt) { // arterial: ~1.6 Hz pressure pulses, weakening with gain
    const pu = Math.max(0, Math.sin(e.t * 10)) ** 2 * e.gain, k = e.scale; for (let i = rate(e, 0, 260 * pu, dt); i > 0; i--) s.p('drop', near(e.pos, .008), mul(cone(e.dir, .10), (1.2 + 2.9 * pu) * U(.8, 1.1)), { life: 1.4, s0: U(.003, .0085) * k, col: C.blood, a: 1, drag: .3, grav: 9.8, floor: e.floor });
    for (let i = rate(e, 1, 20 * pu, dt); i > 0; i--) s.p('sheet', e.pos, mul(cone(e.dir, .12), 2.6 * pu + .7), { life: U(.2, .36), s0: .02 * k, s1: .11 * k, col: C.blood, a: 1, drag: 1, grav: 9.8 }); for (let i = rate(e, 2, 7 * pu, dt); i > 0; i--) s.carrier(e.pos, mul(cone(e.dir, .13), 1.2 + 2.9 * pu), .12 * k); },
  paper_drift(s, e, dt) { for (let i = rate(e, 0, .5 * e.scale, dt); i > 0; i--) s.p('paper', near(e.pos, 1.2 * e.scale), [N() * .4, -.2, N() * .4], { life: U(9, 14), s0: U(.05, .11), rot: U(0, TAU), spin: U(-2.4, 2.4), col: [.62, .57, .46], a: 1, drag: 2.4, grav: 1.7, turb: 3.4, gain: .1, floor: e.floor }); },
  flies(s, e, dt) { for (let i = rate(e, 0, 3.6 * e.scale, dt); i > 0; i--) s.p('fly', near(e.pos, .3 * e.scale), mul(sph(), .8), { life: U(2, 5), s0: .0042, rot: U(0, TAU), spin: N() * 9, col: [.05, .05, .045], a: 1, drag: 2.6, turb: 26, grav: 0, gain: .4 }); },
  powerup_glow(s, e, dt) { const c = e.color ?? [1, .75, .3]; for (let i = rate(e, 0, 16, dt); i > 0; i--) { const a = U(0, TAU); s.p('ember', add(e.pos, [Math.cos(a) * .2, U(-.2, .15), Math.sin(a) * .2]), [-Math.sin(a) * .5, .35, Math.cos(a) * .5], { life: U(.6, 1.4), s0: .0022, col: c, a: 1, drag: 1.1, grav: -.3, turb: 1.5, gain: 12 }); } for (let i = rate(e, 1, 5, dt); i > 0; i--) s.p('glow', e.pos, [0, 0, 0], { life: .8, s0: .34 * e.scale, col: c, a: .45, gain: .30 }); },
};
