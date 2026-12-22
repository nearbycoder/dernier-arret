import type { Engine, ModelInstance, Quat, Vec3, WeaponId } from '../contracts.ts';
import type { GltfClip, GltfModel } from '../engine/gltf.ts';
import { blendPose, localToModel, PS, restLocal, sampleClip, type Pose } from '../engine/anim.ts';
import { clamp, m4, quat, smooth, v3, DEG } from '../engine/math.ts';
import { fbm } from './springs.ts';
export interface WeaponMeta { id: WeaponId; clips: Record<string, { duration: number; events: Record<string, number> }>; nodes: Record<string, Vec3> /* root space */; gunNodes: Record<string, Vec3>; dot?: { z: number; r: number } | null; gunBounds: [Vec3, Vec3]; restGun: number[]; /** loose magazine, in magazine space: centre, long axis, radius, half length */ mag?: { c: Vec3; z: Vec3; r: number; half: number }; }
const FING = ['thumb', 'point', 'middle', 'ring', 'pink'];
/** One weapon: arms + gun, clip playback with snapshot cross-fades, procedural action (slide/bolt), finger life, recoil applied to gun+hands with 2-bone IK so shoulders stay on the body. */
export class ViewModel {
  readonly inst: ModelInstance; readonly clips = new Map<string, GltfClip>();
  private rest: Pose; private local: Pose; private snap: Pose; private pose: Float32Array; private fade = 0; private fadeT = 0;
  clip = 'idle'; t = 0; rate = 1; playing = false; private fired = new Set<string>();
  private action = -1; private actionVec: Vec3 = [0, 0, 0]; /** 0 closed … 1 fully open */ open = 0; trigger = 0;
  private N: Record<string, number> = {}; private hand: Record<string, number[]> = {};
  /** left-hand override in root space (grenade throw): weight, wrist matrix, finger curl 0..1 */ left: { w: number; m: Float32Array; curl: number; /** how far the shoulder follows the throw */ lean: Vec3; /** absolute shoulder position in root space; overrides lean */ at?: Vec3 | null } = { lean: [-0.03, -0.1, 0.1], w: 0, m: m4.create(), curl: 0 };
  /** shoulder offset, right-arm values (mirrored for the left), metres in root space */ shoulder: Vec3 = [0, 0, 0];
  /** left hand: q = hand frame in wrist space (-Z fingers, +X thumb side, +Y back of hand), p = centre of the grip in wrist space */ palm: { q: Quat; p: Vec3 } = { q: quat.ident(), p: [0, 0, 0] };
  /** held props snap between clips instead of flying through the air */ private props: number[] = [];
  onEvent: (name: string, clip: string) => void = () => {}; onEnd: (clip: string) => void = () => {};
  constructor(readonly engine: Engine, readonly model: GltfModel, readonly meta: WeaponMeta) {
    this.inst = engine.addInstance(model, { layer: 'viewmodel', castShadow: false, visible: false });
    this.rest = restLocal(model); this.local = this.rest.slice(); this.snap = this.rest.slice(); this.pose = new Float32Array(model.nodes.length * 16); this.inst.pose = this.pose;
    for (const c of model.clips) this.clips.set(c.name, c);
    for (const [n, i] of model.nodeIndex) this.N[n] = i;
    for (const s of 'LR') { const out: number[] = [], rec = (i: number) => { out.push(i); model.nodes[i].children.forEach(rec); }; rec(this.N[s + '_wrist']); this.hand[s] = out; }
    const f = this.clips.get('idle'); if (f) sampleClip(f, 0, this.rest);
    for (const n of ['slide', 'bolt', 'pump']) if (n in this.N && n !== 'pump') { this.action = this.N[n]; for (const c of ['fire', 'reload_full']) { const cl = this.clips.get(c), ch = cl?.channels.find(x => x.node === this.action && x.path === 't'); if (!ch) continue; let best = 0; for (let k = 0; k < ch.times.length; k++) { const d: Vec3 = [ch.values[k * 3] - this.rest[this.action * PS], ch.values[k * 3 + 1] - this.rest[this.action * PS + 1], ch.values[k * 3 + 2] - this.rest[this.action * PS + 2]], l = v3.len(d); if (l > best) { best = l; this.actionVec = d; } } } }
    { const R = new Float32Array(model.nodes.length * 16); localToModel(model, this.rest, R); const P = (n: string): Vec3 => [R[this.N[n] * 16 + 12], R[this.N[n] * 16 + 13], R[this.N[n] * 16 + 14]], w = P('L_wrist'), f = v3.norm(v3.sub(P('L_middle1'), w)); let x = v3.sub(P('L_point1'), P('L_pink1')); x = v3.norm(v3.sub(x, v3.mul(f, v3.dot(x, f)))); const M = m4.create(), y = v3.cross(v3.mul(f, -1), x); M.set([x[0], x[1], x[2], 0, y[0], y[1], y[2], 0, -f[0], -f[1], -f[2], 0, 0, 0, 0, 1]);
      const q = quat.mul(quat.conj(m4.toQuat(R, this.N.L_wrist * 16)), m4.toQuat(M)); this.palm = { q, p: quat.rot(q, [0.006, -0.036, -0.082]) }; }
    this.props = ['slug'].filter(n => n in this.N).map(n => this.N[n]);
    this.solve(m4.create(), 0, 0); }
  has(c: string) { return this.clips.has(c); }
  dur(c: string) { return this.meta.clips[c]?.duration ?? 0; }
  play(c: string, rate = 1, fade = 0.09, from = 0) { this.snap.set(this.local); this.fade = fade; this.fadeT = 0; this.clip = this.clips.has(c) ? c : 'idle'; this.t = from; this.rate = rate; this.playing = c !== 'idle'; this.fired.clear(); }
  /** advance clip time, fire events */
  tick(dt: number) { this.fadeT += dt; if (!this.playing) return; const p = this.t, c = this.clip; this.t += dt * this.rate; const ev = this.meta.clips[c]?.events; if (ev) for (const k in ev) if (p <= ev[k] && this.t > ev[k] && !this.fired.has(k)) { this.fired.add(k); this.onEvent(k, c); if (this.clip !== c) return; }
    if (this.t >= this.dur(c)) { this.t = this.dur(c); this.playing = false; this.onEnd(c); } }
  get progress() { return this.dur(this.clip) ? this.t / this.dur(this.clip) : 1; }
  /** D = recoil/shake transform in root space (applied to gun and both hands about its own pivot) */
  solve(D: Float32Array, time: number, life: number) {
    const L = this.local, m = this.model, N = this.N; L.set(this.rest); const cl = this.clips.get(this.clip); if (cl && this.clip !== 'idle') sampleClip(cl, this.t, L);
    if (this.fadeT < this.fade) { const keep = this.props.map(i => L.slice(i * PS, i * PS + PS)); blendPose(this.snap, L, smooth(0, 1, this.fadeT / this.fade), L); this.props.forEach((i, k) => L.set(keep[k], i * PS)); }
    if (this.action >= 0) { const o = this.action * PS, r = this.rest; if (this.open > 0) { const a: Vec3 = [L[o] - r[o], L[o + 1] - r[o + 1], L[o + 2] - r[o + 2]], cur = v3.len(a) / (v3.len(this.actionVec) || 1), k = Math.max(cur, this.open); for (let i = 0; i < 3; i++) L[o + i] = r[o + i] + this.actionVec[i] * k; } }
    // finger life: independent slow noise, slight squeeze with the trigger, regrip pulses
    for (const s of ['L', 'R']) FING.forEach((f, i) => { const g = Math.max(0, fbm(time * 0.31 + i * 0.07, s === 'L' ? 40 : 60)) ** 3 * 6; for (const j of [1, 2]) { const n = N[`${s}_${f}${j}`]; if (n === undefined) continue; let a = (fbm(time * 0.9, i * 5 + j + (s === 'L' ? 100 : 200)) * 0.9 + g * (s === 'L' ? 1.1 : 0.5)) * life; if (s === 'R' && f === 'point') a += this.trigger * (j === 1 ? 5 : 13); if (s === 'L' && this.left.w > 0) a += this.left.w * this.left.curl * (f === 'thumb' ? 6 : 15); this.bend(n, a); } });
    if ('trigger' in N) { const o = N.trigger * PS; const q = quat.mul([L[o + 3], L[o + 4], L[o + 5], L[o + 6]] as Quat, quat.axis([1, 0, 0], this.trigger * 0.24)); L[o + 3] = q[0]; L[o + 4] = q[1]; L[o + 5] = q[2]; L[o + 6] = q[3]; }
    localToModel(m, L, this.pose); const P = this.pose;
    const gun = N.gun; const recG = (i: number) => { if (i !== gun) m4.mul(D, P, P, 0, i * 16, i * 16); m.nodes[i].children.forEach(recG); }; m4.mul(D, P, P, 0, gun * 16, gun * 16); m.nodes[gun].children.forEach(recG);
    for (const s of ['L', 'R']) this.arm(s, D, s === 'L' && this.left.w > 0 ? this.left : null); }
  /** flex a finger joint about its curl axis (chosen so that + closes the hand) */
  private curlAxis = new Map<number, Vec3>();
  private bend(n: number, deg: number) { if (!deg) return; let ax = this.curlAxis.get(n); if (!ax) { // axis ⟂ this bone and next, from the rest pose
      const R = new Float32Array(this.model.nodes.length * 16); localToModel(this.model, this.rest, R); const c = this.model.nodes[n].children[0], pr = this.model.nodes[n].parent, p = (i: number): Vec3 => [R[i * 16 + 12], R[i * 16 + 13], R[i * 16 + 14]];
      const a = v3.norm(v3.sub(p(n), p(pr))), b = c !== undefined ? v3.norm(v3.sub(p(c), p(n))) : a; let w = v3.cross(a, b); if (v3.len(w) < 0.05) w = m4.dir(R, [0, 0, 1], n * 16); w = v3.norm(w); ax = v3.norm([R[n * 16] * w[0] + R[n * 16 + 1] * w[1] + R[n * 16 + 2] * w[2], R[n * 16 + 4] * w[0] + R[n * 16 + 5] * w[1] + R[n * 16 + 6] * w[2], R[n * 16 + 8] * w[0] + R[n * 16 + 9] * w[1] + R[n * 16 + 10] * w[2]]); this.curlAxis.set(n, ax); }
    const o = n * PS + 3, L = this.local, q = quat.mul([L[o], L[o + 1], L[o + 2], L[o + 3]] as Quat, quat.axis(ax, deg * DEG)); L[o] = q[0]; L[o + 1] = q[1]; L[o + 2] = q[2]; L[o + 3] = q[3]; }
  private arm(s: string, D: Float32Array, ov: { w: number; m: Float32Array; lean: Vec3; at?: Vec3 | null } | null) {
    const P = this.pose, a = this.N[s + '_arm'] * 16, e = this.N[s + '_elbow'] * 16, w = this.N[s + '_wrist'] * 16, pos = (o: number): Vec3 => [P[o + 12], P[o + 13], P[o + 14]];
    const so: Vec3 = [this.shoulder[0] * (s === 'R' ? 1 : -1), this.shoulder[1], this.shoulder[2]], S0 = pos(a), E0 = pos(e), S = v3.add(S0, so), E = v3.add(E0, v3.mul(so, 0.75)), W = pos(w), l1 = v3.dist(S0, E0), l2 = v3.dist(E0, W); let H = m4.mul(D, P, new Float32Array(16), 0, w, 0);
    if (ov) { const q = quat.slerp(m4.toQuat(H), m4.toQuat(ov.m), ov.w), p = v3.lerp([H[12], H[13], H[14]], [ov.m[12], ov.m[13], ov.m[14]], ov.w); H = m4.fromTRS(p, q); }
    let T: Vec3 = [H[12], H[13], H[14]], S2 = ov ? ov.at ? v3.lerp(S, ov.at, ov.w) : v3.add(S, v3.mul(ov.lean, ov.w)) : S, d = v3.dist(S2, T);
    if (ov) { const far = d - (l1 + l2) * 0.985; if (far > 0) { const pull = v3.mul(v3.norm(v3.sub(S2, T)), far * ov.w); T = v3.add(T, pull); H[12] = T[0]; H[13] = T[1]; H[14] = T[2]; d = v3.dist(S2, T); } } // free hand: shorten the reach, never drag the open sleeve into view
    const mx = (l1 + l2) * 0.995; if (d > mx) { S2 = v3.mad(S2, v3.norm(v3.sub(T, S2)), d - mx); d = mx; } else if (d < Math.abs(l1 - l2) + 0.02) d = Math.abs(l1 - l2) + 0.02;
    const dir = v3.norm(v3.sub(T, S2)), x = (l1 * l1 - l2 * l2 + d * d) / (2 * d), h = Math.sqrt(Math.max(0, l1 * l1 - x * x)); let pole = v3.sub(v3.add(E, v3.sub(S2, S)), S2); pole = v3.sub(pole, v3.mul(dir, v3.dot(pole, dir))); pole = v3.len(pole) < 1e-4 ? [0, -1, 0] : v3.norm(pole);
    const E2 = v3.mad(v3.mad(S2, dir, x), pole, h), q1 = quat.between(v3.norm(v3.sub(E0, S0)), v3.norm(v3.sub(E2, S2))), ax = v3.norm(v3.sub(T, E2)); let q2 = quat.between(v3.norm(v3.sub(W, E0)), ax);
    if (ov) { // spread the hand's twist along the forearm (radius over ulna) instead of wringing the cuff
      const r = quat.mul(m4.toQuat(H), quat.conj(quat.mul(q2, m4.toQuat(P, w)))), tw = 2 * Math.atan2(r[0] * ax[0] + r[1] * ax[1] + r[2] * ax[2], r[3]), a2 = Math.atan2(Math.sin(tw), Math.cos(tw)); q2 = quat.mul(quat.axis(ax, a2 * 0.72), q2); }
    const place = (o: number, q: Quat, p: Vec3) => m4.fromTRS(p, quat.mul(q, m4.toQuat(P, o)), 1, P, o); const inv = m4.invert(P.subarray(w, w + 16));
    place(a, q1, S2); place(e, q2, E2); const X = m4.mul(H, inv); for (const i of this.hand[s]) m4.mul(X, P, P, 0, i * 16, i * 16); }
  /** collimated red dot: slide the emissive speck to where the eye→(sight axis at 60 m) ray crosses the lens; hide it outside the glass */
  aimDot(eye: Vec3, on: boolean) { const d = this.meta.dot, i = this.N.dot; if (!d || i === undefined) return; const g = this.N.gun * 16, P = this.pose, s = this.meta.nodes.sight, r = this.meta.restGun, c: Vec3 = [s[0] - r[0], s[1] - r[1], d.z - r[2]], inv = m4.invert(P.subarray(g, g + 16)), e = m4.point(inv, eye), far: Vec3 = [c[0], c[1], c[2] - 60], k = (c[2] - e[2]) / (far[2] - e[2]), x = e[0] + (far[0] - e[0]) * k, y = e[1] + (far[1] - e[1]) * k, ok = on && e[2] > c[2] + 0.02 && Math.hypot(x - c[0], y - c[1]) < d.r; m4.fromTRS([x, y, c[2]], [0, 0, 0, 1], ok ? 1 : 0.0001, P, i * 16); m4.mul(P, P, P, g, i * 16, i * 16); }
  /** root-space matrix / position of a node after solve() */
  node(n: string): number { return this.N[n] ?? this.N.gun; }
  point(n: string, p: Vec3 = [0, 0, 0]): Vec3 { return m4.point(this.pose, p, this.node(n) * 16); }
  /** local clip-driven gun displacement (root space) relative to idle → camera effort coupling */
  gunDelta(): { p: Vec3; q: Quat } { const o = this.N.gun * PS, L = this.local, r = this.rest; return { p: [L[o] - r[o], L[o + 1] - r[o + 1], L[o + 2] - r[o + 2]], q: quat.mul([L[o + 3], L[o + 4], L[o + 5], L[o + 6]], quat.conj([r[o + 3], r[o + 4], r[o + 5], r[o + 6]])) }; }
  hideNode(n: string, hide: boolean) { const i = this.N[n]; if (i === undefined) return; const s = hide ? 0.0001 : 1; this.rest[i * PS + 7] = this.rest[i * PS + 8] = this.rest[i * PS + 9] = s; }
  /** the magazine alone, long axis on Z about its centre: pose for the dropped one + its current root-space frame */
  magOnly(): { pose: Float32Array; frame: Float32Array } | null { const g = this.meta.mag, m = this.N.mag; if (!g || m === undefined) return null; const F = m4.fromTRS(g.c, quat.between([0, 0, 1], v3.norm(g.z))), frame = m4.mul(this.pose, F, new Float32Array(16), m * 16, 0, 0), inv = m4.invert(frame), P = this.pose.slice(); this.model.nodes.forEach((_, i) => { let p = i, under = false; while (p >= 0) { if (p === m) under = true; p = this.model.nodes[p].parent; } if (under) m4.mul(inv, P, P, 0, i * 16, i * 16); else P.fill(0, i * 16, i * 16 + 15); }); return { pose: P, frame }; }
  /** pose for a dropped gun: arms collapsed, gun at origin */
  gunOnlyPose(): Float32Array { const P = this.pose.slice(), inv = m4.invert(this.pose.subarray(this.N.gun * 16, this.N.gun * 16 + 16)); this.model.nodes.forEach((n, i) => { let p = i, under = false; while (p >= 0) { if (p === this.N.gun) under = true; p = this.model.nodes[p].parent; } if (under) m4.mul(inv, P, P, 0, i * 16, i * 16); else { P.fill(0, i * 16, i * 16 + 16); P[i * 16 + 13] = -50; P[i * 16 + 15] = 1; } }); return P; }
}
export const clampAbs = (x: number, m: number) => clamp(x, -m, m);
