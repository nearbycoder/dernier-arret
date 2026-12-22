// Rigid gore chunks: sphere-vs-world bodies with spin, bounce, trails and a splat on first impact.
import type { GameContext, ModelInstance, Vec3 } from '../contracts.ts';
import { m4 } from '../engine/math.ts';
import type { GorePart } from './assets.ts';
import { qexp, qmul, qnorm } from './m.ts';
interface Gib { i: ModelInstance; p: Vec3; v: Vec3; q: number[]; w: Vec3; r: number; s: number; t: number; hits: number; rest: boolean; tr: number }
const dq = [0, 0, 0, 1];
export class Gibs {
  list: Gib[] = [];
  private ctx: GameContext; private parts: GorePart[];
  constructor(ctx: GameContext, parts: GorePart[]) { this.ctx = ctx; this.parts = parts; }
  burst(p: Vec3, dir: Vec3, n: number, speed: number, spread = .8, size = 1) {
    if (!this.parts.length) return; const R = this.ctx.rng;
    for (let k = 0; k < n; k++) { const g = this.parts[(R() * this.parts.length) | 0], s = g.scale * size * (.75 + R() * .5), i = this.ctx.engine.addInstance(g.model, { castShadow: true }); i.bloodiness = 1; const sp = speed * (.45 + R() * .8), ext = Math.max(g.model.max[0] - g.model.min[0], g.model.max[1] - g.model.min[1], g.model.max[2] - g.model.min[2]) * s;
      this.list.push({ i, p: [p[0] + (R() - .5) * .08, p[1] + (R() - .5) * .08, p[2] + (R() - .5) * .08], v: [dir[0] * sp + (R() - .5) * 2 * spread * speed, dir[1] * sp + (R() * 1.1 - .1) * spread * speed, dir[2] * sp + (R() - .5) * 2 * spread * speed], q: [R() - .5, R() - .5, R() - .5, R()], w: [(R() - .5) * 26, (R() - .5) * 26, (R() - .5) * 26], r: Math.max(.012, Math.min(.06, ext * .28)), s, t: 0, hits: 0, rest: false, tr: 0 }); qnorm(this.list[this.list.length - 1].q, 0); }
    while (this.list.length > 48) this.ctx.engine.removeInstance(this.list.shift()!.i);
  }
  update(dt: number) {
    for (let k = this.list.length - 1; k >= 0; k--) { const g = this.list[k]; g.t += dt; if (g.t > 24) { this.ctx.engine.removeInstance(g.i); this.list.splice(k, 1); continue; } if (g.rest) continue;
      g.v[1] -= 9.81 * dt; g.p[0] += g.v[0] * dt; g.p[1] += g.v[1] * dt; g.p[2] += g.v[2] * dt; const h = this.ctx.physics.collideSphere(g.p, g.r);
      if (h) { g.p = h.pos; const n = h.normal, vn = g.v[0] * n[0] + g.v[1] * n[1] + g.v[2] * n[2]; if (vn < 0) { const e = vn < -1.5 ? .22 : 0; for (let c = 0; c < 3; c++) g.v[c] = (g.v[c] - n[c] * vn) * (n[1] > .5 ? .62 : .8) - n[c] * vn * e; for (let c = 0; c < 3; c++) g.w[c] *= .6; if (vn < -1.4 && g.hits < 3) { g.hits++; const P: Vec3 = [g.p[0] - n[0] * g.r, g.p[1] - n[1] * g.r, g.p[2] - n[2] * g.r]; this.ctx.engine.spawnDecal({ kind: g.hits === 1 ? 'blood_splat' : 'blood_drip', pos: P, normal: n, size: .1 + this.ctx.rng() * .22, rot: this.ctx.rng() * 6.28 }); if (g.hits === 1) this.ctx.events.emit('bodyFall', { pos: P, speed: .6, surface: h.surface }); } } if (g.v[0] ** 2 + g.v[1] ** 2 + g.v[2] ** 2 < .02 && n[1] > .5) g.rest = true; }
      else if (g.t < .8 && (g.tr -= dt) <= 0) { g.tr = .05; this.ctx.engine.emit('blood_mist', g.p, { scale: .25, count: 1, dir: [0, -1, 0] }); }
      if (g.p[1] < -20) g.t = 99; qexp(dq, 0, g.w[0] * dt, g.w[1] * dt, g.w[2] * dt); qmul(g.q, 0, dq, 0, g.q, 0); qnorm(g.q, 0); m4.fromTRS(g.p, g.q, g.s, g.i.transform); g.i.touch(); }
  }
  clear() { for (const g of this.list) this.ctx.engine.removeInstance(g.i); this.list.length = 0; }
}
