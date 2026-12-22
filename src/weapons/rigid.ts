import type { Engine, GameContext, ModelInstance, Quat, SurfaceKind, Vec3, WeaponId } from '../contracts.ts';
import type { GltfModel } from '../engine/gltf.ts';
import { m4, quat, v3 } from '../engine/math.ts';
export interface Bit { i: ModelInstance; p: Vec3; v: Vec3; q: Quat; w: Vec3; r: number; half: number; e: number; mu: number; alive: boolean; rest: number; bounces: number; age: number; wid: WeaponId; onHit?: (surface: SurfaceKind, speed: number, b: Bit) => void; }
const tmp = new Float32Array(16);
/** two-sphere capsule rigid bit: cheap, tumbles, settles lying down */
export function stepBit(b: Bit, ctx: GameContext, dt: number) {
  if (!b.alive || b.rest > 0.4) return; b.age += dt; const n = Math.max(1, Math.min(4, Math.ceil(v3.len(b.v) * dt / Math.max(0.02, b.r * 3)))), h = dt / n;
  for (let s = 0; s < n; s++) {
    b.v[1] -= 9.81 * h; b.p = v3.mad(b.p, b.v, h); const wl = v3.len(b.w); if (wl > 1e-3) b.q = quat.norm(quat.mul(quat.axis(v3.mul(b.w, 1 / wl), wl * h), b.q));
    const ax = quat.rot(b.q, [0, 0, 1]); let touched = false;
    for (const sg of b.half > 0 ? [1, -1] : [0]) { const arm = v3.mul(ax, sg * b.half), c = v3.add(b.p, arm), hit = ctx.physics.collideSphere(c, b.r); if (!hit) continue; touched = true; const corr = v3.sub(hit.pos, c); b.p = v3.add(b.p, corr);
      const pv = v3.add(b.v, v3.cross(b.w, arm)), vn = v3.dot(pv, hit.normal); if (vn < 0) { const I = Math.max(1e-6, b.half * b.half * 0.45 + b.r * b.r * 0.5), rn = v3.cross(arm, hit.normal), k = 1 + v3.dot(rn, rn) / I, soft = hit.surface === 'dirt' || hit.surface === 'cloth' || hit.surface === 'flesh' ? 0.35 : hit.surface === 'water' ? 0.05 : 1, j = -(1 + (vn < -0.35 ? b.e * soft * Math.pow(0.8, b.bounces) : 0) /* every hit loses more: two-ended bits must not rattle for ever */) * vn / k;
        const imp = v3.mul(hit.normal, j), vt = v3.sub(pv, v3.mul(hit.normal, vn)), lt = v3.len(vt), f = Math.min(b.mu * j, lt / (1 + 1 / 0.45) ); const J = lt > 1e-4 ? v3.mad(imp, vt, -f / lt) : imp; b.v = v3.add(b.v, J); b.w = v3.add(b.w, v3.mul(v3.cross(arm, J), 1 / I));
        if (vn < -0.45) { b.bounces++; b.onHit?.(hit.surface, -vn, b); } } }
    if (touched) { const old = b.age > 0.9 ? 3 : 1; b.w = v3.mul(b.w, Math.exp(-(b.half > 0.01 ? 11 : 5) * old * h)); b.v = v3.mul(b.v, Math.exp(-1.6 * old * h)); if (b.age > 4) b.rest = 1; /* contact chatter never lasts */ const E = v3.len(b.v) + v3.len(b.w) * b.r * 2; b.rest = E < 0.09 ? b.rest + h : 0; } }
  if (b.p[1] < -20) b.alive = b.i.visible = false; m4.fromTRS(b.p, b.q, 1, b.i.transform); b.i.touch(); void tmp;
}
export class CasingPool {
  private bits: Record<string, Bit[]> = {}; private next: Record<string, number> = {};
  constructor(private ctx: GameContext, private engine: Engine, private models: Record<string, GltfModel | null>, private per = 28) {}
  eject(kind: 'pistol' | 'rifle' | 'shell', wid: WeaponId, p: Vec3, q: Quat, v: Vec3) {
    const m = this.models[kind]; if (!m) return; const L = (this.bits[kind] ??= []); let b: Bit; const dim = { pistol: [0.0049, 0.0055], rifle: [0.005, 0.015], shell: [0.0102, 0.025] }[kind];
    if (L.length < this.per) { b = { i: this.engine.addInstance(m, { layer: 'world', castShadow: false }), p, v, q, w: [0, 0, 0], r: dim[0], half: dim[1], e: 0.42, mu: 0.35, alive: true, rest: 0, bounces: 0, age: 0, wid }; L.push(b); } else { const k = (this.next[kind] = ((this.next[kind] ?? 0) + 1) % L.length); b = L[k]; }
    const r = this.ctx.rng; b.p = p; b.q = q; b.v = v; b.w = [(r() - 0.5) * 30, (r() - 0.5) * 50, (r() - 0.5) * 30]; b.alive = true; b.rest = 0; b.bounces = 0; b.age = 0; b.wid = wid; b.i.visible = true;
    b.onHit = (surface, sp, x) => { if (x.bounces <= 3 && sp > 0.5) this.ctx.events.emit('casing', { pos: [...x.p], surface, weapon: wid }); }; m4.fromTRS(p, q, 1, b.i.transform); b.i.touch(); }
  update(dt: number) { for (const k in this.bits) for (const b of this.bits[k]) stepBit(b, this.ctx, dt); }
  all() { return Object.values(this.bits).flat().filter(b => b.i.visible); }
  clear() { for (const k in this.bits) for (const b of this.bits[k]) { b.alive = b.i.visible = false; } }
}
