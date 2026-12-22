// Particle kinds: how a sprite is animated, oriented, shaded. Layout must match `struct Kind` in passes/particles.wgsl.
export const LAYERS = ['flame_a', 'flame_b', 'flame_c', 'fireball', 'smoke_a', 'smoke_b', 'smoke_col', 'wisp', 'blast', 'blast_b', 'muzzle', 'blood', 'misc'] as const;
const L = (n: (typeof LAYERS)[number]) => LAYERS.indexOf(n);
const MODE = { smoke: 0, fire: 1, blast: 2, muzzle: 3, liquid: 4, chip: 5, spark: 6, mote: 7, heat: 8, water: 9, glass: 10, glow: 11 };
const OR = { cam: 0, vel: 1, up: 2, flat: 3, jet: 4, tumble: 5 };
const HIT = { none: 0, bounce: 1, die: 2, next: 3 };
interface K { layer: (typeof LAYERS)[number]; grid?: number; frames?: number; first?: number; fps?: number; mode: keyof typeof MODE; or?: keyof typeof OR; aspect?: number; fadeIn?: number; fadeOut?: number; soft?: number; stretch?: number; bounce?: number; hit?: keyof typeof HIT; react?: number; next?: string; pivotY?: number; occl?: number; sorted?: boolean }
const D: Record<string, K> = {
  // fire (sorted)
  flame_a: { layer: 'flame_a', mode: 'fire', fps: 30, or: 'up', aspect: 1.67, pivotY: .92, fadeIn: .22, fadeOut: .45, soft: .25, react: .8, occl: .35, sorted: true },
  flame_b: { layer: 'flame_b', mode: 'fire', fps: 30, or: 'up', aspect: 1.96, pivotY: .92, fadeIn: .15, fadeOut: .35, soft: .15, react: .8, occl: .2, sorted: true },
  flame_c: { layer: 'flame_c', mode: 'fire', fps: 30, or: 'up', aspect: 2.14, pivotY: .92, fadeIn: .2, fadeOut: .4, soft: .2, react: .8, occl: .25, sorted: true },
  fireball: { layer: 'fireball', mode: 'fire', fps: 48, aspect: 1, fadeIn: .02, fadeOut: .8, soft: .15, react: .9, occl: .3, sorted: true },
  // smoke (sorted)
  smoke: { layer: 'smoke_a', mode: 'smoke', fps: 14, fadeIn: .08, fadeOut: .85, soft: .35, react: .35, sorted: true },
  smoke2: { layer: 'smoke_b', mode: 'smoke', fps: 14, fadeIn: .06, fadeOut: .85, soft: .35, react: .35, sorted: true },
  column: { layer: 'smoke_col', mode: 'smoke', fps: 22, or: 'up', aspect: 1.63, pivotY: .9, fadeIn: .3, fadeOut: .5, soft: .4, react: .4, sorted: true },
  wisp: { layer: 'wisp', mode: 'smoke', fps: 26, or: 'up', aspect: 1.63, pivotY: .94, fadeIn: .15, fadeOut: .7, soft: .08, react: .4, sorted: true },
  dust: { layer: 'misc', grid: 8, first: 24, frames: 8, fps: -1, mode: 'smoke', fadeIn: .03, fadeOut: .92, soft: .2, react: .4, sorted: true },
  blast: { layer: 'blast', grid: 5, frames: 25, fps: 0, mode: 'blast', fadeIn: 0, fadeOut: .35, soft: .5, react: .8, sorted: true },
  blast_b: { layer: 'blast_b', grid: 5, frames: 25, fps: 0, mode: 'blast', fadeIn: 0, fadeOut: .3, soft: .4, react: .8, sorted: true },
  heat: { layer: 'misc', grid: 8, first: 57, frames: 1, fps: -1, mode: 'heat', or: 'up', aspect: 1.5, pivotY: .3, fadeIn: .3, fadeOut: .4, soft: .3, sorted: true },
  // muzzle (sorted)
  mz_front: { layer: 'muzzle', grid: 4, frames: 8, fps: -1, mode: 'muzzle', fadeIn: 0, fadeOut: 0, soft: .01, react: 1, sorted: true },
  mz_jet: { layer: 'muzzle', grid: 4, first: 8, frames: 8, fps: -1, mode: 'muzzle', or: 'jet', aspect: .55, fadeIn: 0, fadeOut: 0, soft: .01, react: 1, sorted: true },
  glow: { layer: 'misc', grid: 8, first: 59, frames: 1, fps: -1, mode: 'glow', fadeIn: 0, fadeOut: .8, soft: .5, react: .8, sorted: true },
  // liquids
  sheet: { layer: 'blood', grid: 4, frames: 8, fps: -1, mode: 'liquid', or: 'vel', aspect: .8, stretch: .5, fadeIn: .02, fadeOut: .35, soft: .03, react: .7, sorted: true },
  glob: { layer: 'blood', grid: 4, first: 8, frames: 4, fps: -1, mode: 'liquid', or: 'vel', aspect: 1, stretch: .7, fadeOut: .1, soft: .02, react: .7, hit: 'die', sorted: true },
  drops: { layer: 'blood', grid: 4, first: 12, frames: 4, fps: -1, mode: 'liquid', or: 'cam', fadeIn: .02, fadeOut: .5, soft: .05, react: .7, sorted: true },
  drop: { layer: 'misc', grid: 8, first: 56, frames: 1, fps: -1, mode: 'liquid', or: 'vel', stretch: 1, fadeOut: .05, soft: .01, react: .9, hit: 'die' },
  crown: { layer: 'misc', grid: 8, first: 32, frames: 8, fps: 0, mode: 'water', or: 'up', pivotY: .96, fadeOut: .25, soft: .03, react: .7, sorted: true },
  water: { layer: 'misc', grid: 8, first: 56, frames: 1, fps: -1, mode: 'water', or: 'vel', stretch: 1, fadeOut: .05, soft: .01, react: .9, hit: 'die' },
  drip: { layer: 'misc', grid: 8, first: 57, frames: 1, fps: -1, mode: 'water', or: 'vel', stretch: 1.6, fadeOut: .02, soft: .01, react: .9, hit: 'next', next: 'splashlet' },
  rain: { layer: 'misc', grid: 8, first: 45, frames: 1, fps: -1, mode: 'water', or: 'vel', stretch: 2.2, fadeIn: .08, fadeOut: .02, soft: .02, react: .8, hit: 'next', next: 'splashlet' },
  splashlet: { layer: 'misc', grid: 8, first: 32, frames: 8, fps: 0, mode: 'water', or: 'up', pivotY: .96, fadeOut: .3, soft: .01, react: .9 },
  ripple: { layer: 'misc', grid: 8, first: 40, frames: 4, fps: 0, mode: 'water', or: 'flat', fadeOut: .7, soft: .01, react: .7 },
  // solids
  tile: { layer: 'misc', grid: 8, first: 0, frames: 8, fps: -1, mode: 'chip', or: 'tumble', fadeOut: .12, soft: .005, react: .9, bounce: .38, hit: 'bounce' },
  glass: { layer: 'misc', grid: 8, first: 8, frames: 8, fps: -1, mode: 'glass', or: 'tumble', fadeOut: .12, soft: .005, react: .9, bounce: .32, hit: 'bounce' },
  splinter: { layer: 'misc', grid: 8, first: 16, frames: 4, fps: -1, mode: 'chip', or: 'tumble', fadeOut: .12, soft: .005, react: .9, bounce: .25, hit: 'bounce' },
  chip: { layer: 'misc', grid: 8, first: 20, frames: 4, fps: -1, mode: 'chip', or: 'tumble', fadeOut: .12, soft: .005, react: .9, bounce: .3, hit: 'bounce' },
  paper: { layer: 'misc', grid: 8, first: 48, frames: 8, fps: -1, mode: 'chip', or: 'tumble', fadeIn: .02, fadeOut: .05, soft: .005, react: .9, bounce: 0, hit: 'bounce' },
  fly: { layer: 'misc', grid: 8, first: 46, frames: 2, fps: 60, mode: 'chip', fadeIn: .05, fadeOut: .05, soft: .005, react: 1 },
  // light emitters
  spark: { layer: 'misc', grid: 8, first: 44, frames: 1, fps: -1, mode: 'spark', or: 'vel', aspect: 1, stretch: 1, fadeOut: .3, soft: .01, react: 1, bounce: .42, hit: 'bounce' },
  ember: { layer: 'misc', grid: 8, first: 44, frames: 1, fps: -1, mode: 'spark', or: 'vel', aspect: 1, stretch: 1, fadeIn: .05, fadeOut: .5, soft: .02, react: 1 },
  arc: { layer: 'misc', grid: 8, first: 45, frames: 1, fps: -1, mode: 'glow', or: 'vel', stretch: 0, aspect: 1, fadeOut: .3, soft: .01, react: 1 },
  flare: { layer: 'misc', grid: 8, first: 44, frames: 1, fps: -1, mode: 'glow', fadeOut: .7, soft: .1, react: 1 },
  mote: { layer: 'misc', grid: 8, first: 56, frames: 1, fps: -1, mode: 'mote', fadeIn: .2, fadeOut: .3, soft: .05, react: .9 },
};
export type KindName = keyof typeof D;
export const KIND_NAMES = Object.keys(D);
export const kindIndex = new Map(KIND_NAMES.map((n, i) => [n, i]));
export const isSorted = KIND_NAMES.map(n => !!D[n].sorted);
export function kindTable(): Float32Array<ArrayBuffer> {
  const o = new Float32Array(48 * 20); KIND_NAMES.forEach((n, i) => { const k = D[n], g = k.grid ?? 8; o.set([L(k.layer), g, g, k.frames ?? 64, k.first ?? 0, k.fps ?? 0, MODE[k.mode], OR[k.or ?? 'cam'], k.aspect ?? 1, k.fadeIn ?? 0, k.fadeOut ?? .3, k.soft ?? .2, k.stretch ?? 1, k.bounce ?? 0, HIT[k.hit ?? 'none'], k.react ?? .5, k.next ? kindIndex.get(k.next)! : 0, k.pivotY ?? 0, 0, k.occl ?? 0], i * 20); }); return o;
}
