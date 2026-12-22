// Maps any humanoid glTF skeleton (Mixamo / UE / MPFB / Rigify naming) to roles, and derives hit capsules + ragdoll definition from its bind pose.
import type { HitZone } from '../contracts.ts';
import type { GltfModel } from '../engine/gltf.ts';
import { m4 } from '../engine/math.ts';
import { qrotc } from './m.ts';

export const ROLES = ['hips', 'spine1', 'spine2', 'chest', 'neck', 'head', 'clavL', 'uarmL', 'farmL', 'handL', 'clavR', 'uarmR', 'farmR', 'handR', 'thighL', 'shinL', 'footL', 'toeL', 'thighR', 'shinR', 'footR', 'toeR'] as const;
export type Role = typeof ROLES[number];
// Ragdoll bodies
export const B = { pelvis: 0, belly: 1, chest: 2, head: 3, uarmL: 4, farmL: 5, uarmR: 6, farmR: 7, thighL: 8, shinL: 9, footL: 10, thighR: 11, shinR: 12, footR: 13 } as const;
export const NB = 14;
export const BPARENT = [-1, 0, 1, 2, 2, 4, 2, 6, 0, 8, 9, 0, 11, 12];
export const BZONE: HitZone[] = ['gut', 'gut', 'torso', 'head', 'arm_l', 'arm_l', 'arm_r', 'arm_r', 'leg_l', 'leg_l', 'leg_l', 'leg_r', 'leg_r', 'leg_r'];
export const BNAME = Object.keys(B);
const MASS = [11.5, 11, 19, 5.2, 2.2, 1.9, 2.2, 1.9, 9.2, 3.9, 1.2, 9.2, 3.9, 1.2];

export interface HitCap { body: number; node: number; zone: HitZone; a: Float32Array; b: Float32Array; r: number; ell?: boolean } // a,b,r in the node's bind-local frame (metres, model space scale)
export interface Rig {
  model: GltfModel; n: number; parent: Int16Array; order: Int16Array; roleNode: Record<Role, number>;
  bindP: Float32Array; bindQ: Float32Array;   // model space, per node
  restT: Float32Array; restQ: Float32Array; scale: Float32Array; gscale: Float32Array; // local rest + accumulated (uniform) scale
  fwdYaw: number;                              // add to game yaw so the model faces -Z at yaw 0
  F: [number, number, number]; L: [number, number, number]; // forward / left in model space
  hipH: number; height: number; legLen: number;
  caps: HitCap[]; boneBody: Int8Array;        // node → ragdoll body that carries it
  // bodies
  driver: Int16Array; com: Float32Array; ea: Float32Array; eb: Float32Array; rad: Float32Array; axis: Float32Array; mass: Float32Array; it: Float32Array; ia: Float32Array; anchor: Float32Array; len: Float32Array;
  joints: JointDef[]; pts: { b: number; o: [number, number, number]; r: number }[];
  subtree: Map<number, Uint8Array>;
  /** vertices grouped by dominant node, raw mesh space xyz (for snapping wounds onto the real surface) */
  surf: Map<number, { pos: Float32Array; joint: number }>; skinOf: Int16Array; ib: Float32Array | null;
  mask: { upper: Float32Array; lower: Float32Array };
}
export interface JointDef { a: number; b: number; hinge: boolean; ax: [number, number, number]; /* hinge axis, or bone axis (child) */ cx: [number, number, number]; /* cone centre (parent) */ px: [number, number, number]; /* twist/hinge reference ⟂ ax */ pa: [number, number, number]; /* the same reference carried onto the parent */ lo: number; hi: number; cone: number; k: number; /* base tone Nm/rad */ c: number /* passive damping */ }

const norm = (s: string) => s.toLowerCase().replace(/^.*[:|]/, '').replace(/^(def|org|mch)[-_.]/, '').replace(/mixamorig\d*/, '').replace(/[^a-z0-9]/g, '');
const side = (raw: string): 'L' | 'R' | '' => { const s = raw.replace(/^.*[:|]/, ''); if (/(^|[^a-z])left|^mixamorig.*left|Left/.test(s) || /(^|[._\- ])l([._\- ]|\d|$)/i.test(s)) return 'L'; if (/right/i.test(s) || /(^|[._\- ])r([._\- ]|\d|$)/i.test(s)) return 'R'; return ''; };

export function findRoles(m: GltfModel): Record<Role, number> {
  const out: any = {}; for (const r of ROLES) out[r] = -1;
  const isJoint = new Set(m.skins.flatMap(s => s.joints)); const N = m.nodes; const cand = N.map((_, i) => i).filter(i => !isJoint.size || isJoint.has(i));
  const pick = (re: RegExp, sd: 'L' | 'R' | '', not?: RegExp) => { for (const i of cand) { const k = norm(N[i].name).replace(/left|right/, ''); const s = side(N[i].name); if (s !== sd) continue; const kk = sd ? (/^[lr]_/i.test(N[i].name) ? k.slice(1) : k.replace(/(l|r)(\d*)$/, '$2')) : k; if ((re.test(k) || re.test(kk)) && !(not && not.test(k))) return i; } return -1; };
  out.hips = pick(/^(hips?|pelvis|root0?1?hips)$/, '');
  for (const [S, d] of [['L', 'L'], ['R', 'R']] as const) {
    out['clav' + S] = pick(/^(shoulder|clavicle|collar)\d*$/, d);
    out['uarm' + S] = pick(/^(arm|upperarm|uparm|uarm)(01?|1)?$/, d);
    out['farm' + S] = pick(/^(forearm|lowerarm|lowarm|farm)(01?|1)?$/, d);
    out['hand' + S] = pick(/^(hand|wrist)$/, d);
    out['thigh' + S] = pick(/^(upleg|thigh|upperleg|hip)(01?|1)?$/, d);
    out['shin' + S] = pick(/^(leg|calf|shin|lowerleg|knee)(01?|1)?$/, d);
    out['foot' + S] = pick(/^(foot|ankle)$/, d);
    out['toe' + S] = pick(/^(toebase|ball|toes?|toe1|toe0?1?)$/, d);
  }
  out.neck = pick(/^neck(0?1)?$/, ''); out.head = pick(/^head$/, '');
  if (out.hips < 0 && out.thighL >= 0) { let p = N[out.thighL].parent; while (p >= 0 && !under(N, out.neck >= 0 ? out.neck : out.head, p)) p = N[p].parent; out.hips = p; }
  // spine chain = path hips → neck/head
  const chain: number[] = []; let p = N[out.neck >= 0 ? out.neck : out.head]?.parent ?? -1; while (p >= 0 && p !== out.hips) { chain.unshift(p); p = N[p].parent; }
  if (chain.length) { out.spine1 = chain[0]; out.chest = chain[chain.length - 1]; out.spine2 = chain[chain.length >> 1]; }
  if (out.neck < 0) out.neck = out.head;
  return out;
}
const under = (N: GltfModel['nodes'], i: number, anc: number) => { while (i >= 0) { if (i === anc) return true; i = N[i].parent; } return false; };

export function buildRig(m: GltfModel): Rig {
  const js = m.skins.length ? m.skins[0].joints : [], packed = js.length && Math.max(...js) === js.length - 1, n = packed ? js.length : m.nodes.length, rn = findRoles(m), miss = ROLES.filter(r => rn[r] < 0 && !/toe|clav/.test(r)); if (miss.length) throw new Error(`zombie rig ${m.url}: missing ${miss.join(',')} in ${m.nodes.map(x => x.name).join(' ')}`);
  const bindP = new Float32Array(n * 3), bindQ = new Float32Array(n * 4), restT = new Float32Array(n * 3), restQ = new Float32Array(n * 4), scale = new Float32Array(n), gscale = new Float32Array(n), parent = new Int16Array(n), order = Int16Array.from(m.order.filter(i => i < n));
  for (const i of order) { const N = m.nodes[i]; bindP[i * 3] = m.restPose[i * 16 + 12]; bindP[i * 3 + 1] = m.restPose[i * 16 + 13]; bindP[i * 3 + 2] = m.restPose[i * 16 + 14]; bindQ.set(m4.toQuat(m.restPose, i * 16), i * 4); restT.set(N.t, i * 3); restQ.set(N.r, i * 4); scale[i] = N.s[0]; parent[i] = N.parent; gscale[i] = (N.parent < 0 ? 1 : gscale[N.parent]) * N.s[0]; }
  const P = (r: Role): [number, number, number] => { const i = rn[r]; return [bindP[i * 3], bindP[i * 3 + 1], bindP[i * 3 + 2]]; };
  type V = [number, number, number]; const sub = (a: V, b: V): V => [a[0] - b[0], a[1] - b[1], a[2] - b[2]], add = (a: V, b: V): V => [a[0] + b[0], a[1] + b[1], a[2] + b[2]], mul = (a: V, s: number): V => [a[0] * s, a[1] * s, a[2] * s], mix = (a: V, b: V, t: number): V => [a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t], len = (a: V) => Math.hypot(a[0], a[1], a[2]), nrm = (a: V): V => mul(a, 1 / (len(a) || 1)), crs = (a: V, b: V): V => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]], dot = (a: V, b: V) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
  const U: V = [0, 1, 0]; let L = sub(P('thighL'), P('thighR')); L[1] = 0; L = nrm(L); const F = nrm(crs(L, U)); // left × up = forward
  const fwdYaw = Math.atan2(-F[0], -F[2]) * -1; // yaw that rotates F onto -Z
  const crownY = Math.max(m.max[1], P('head')[1] + .2), footY = Math.min(P('footL')[1], P('footR')[1]), height = crownY - Math.min(0, m.min[1]);
  const legLen = len(sub(P('thighL'), P('shinL'))) + len(sub(P('shinL'), P('footL')));
  const S = height / 1.78;
  // ── vertices by dominant joint ──
  const surf = new Map<number, { pos: Float32Array; joint: number }>(), skinOf = new Int16Array(n).fill(-1); const tmp = new Map<number, { v: number[]; j: number }>(); let ib: Float32Array | null = null; const MS = new Float32Array(16);
  if (m.skins.length) { const sk = m.skins[0]; ib = sk.inverseBind; sk.joints.forEach((nd, j) => (skinOf[nd] = j)); m4.mul(m.restPose, ib, MS, sk.joints[0] * 16, 0, 0);
    const smallMesh = m.meshes.reduce((a, me) => a + me.primitives.reduce((b, p) => b + p.position.length / 3, 0), 0), step = Math.max(1, Math.floor(smallMesh / 40000));
    for (const nd of m.nodes) if (nd.mesh >= 0 && nd.skin >= 0) for (const p of m.meshes[nd.mesh].primitives) if (p.joints && p.weights && !/hair|eye|lash|teeth|tongue/i.test(m.materials[p.material]?.name || '')) for (let v = 0; v < p.position.length / 3; v += step) { let bj = 0, bw = -1; for (let k = 0; k < 4; k++) if (p.weights[v * 4 + k] > bw) { bw = p.weights[v * 4 + k]; bj = p.joints[v * 4 + k]; } const node = m.skins[nd.skin].joints[bj]; let e = tmp.get(node); if (!e) tmp.set(node, (e = { v: [], j: bj })); e.v.push(p.position[v * 3], p.position[v * 3 + 1], p.position[v * 3 + 2]); } }
  tmp.forEach((e, k) => surf.set(k, { pos: new Float32Array(e.v), joint: e.j }));
  // ── bodies ──
  const drv = [rn.hips, rn.spine1, rn.chest, rn.head, rn.uarmL, rn.farmL, rn.uarmR, rn.farmR, rn.thighL, rn.shinL, rn.footL, rn.thighR, rn.shinR, rn.footR];
  const toe = (s: 'L' | 'R'): V => rn[('toe' + s) as Role] >= 0 ? P(('toe' + s) as Role) : add(P(('foot' + s) as Role), [F[0] * .14 * S, -.05 * S, F[2] * .14 * S]);
  const handEnd = (s: 'L' | 'R'): V => { const e = P(('farm' + s) as Role), h = P(('hand' + s) as Role); return add(h, mul(nrm(sub(h, e)), .11 * S)); };
  const headC: V = [P('head')[0] + F[0] * .02 * S, P('head')[1] + (crownY - P('head')[1]) * .46, P('head')[2] + F[2] * .02 * S];
  const seg: [V, V, number][] = [
    [add(mix(P('thighL'), P('hips'), .35), mul(U, .03 * S)), add(mix(P('thighR'), P('hips'), .35), mul(U, .03 * S)), .125 * S],
    [P('spine1'), mix(P('spine1'), P('chest'), .8), .125 * S],
    [add(mix(P('uarmL'), P('chest'), .55), mul(U, -.06 * S)), add(mix(P('uarmR'), P('chest'), .55), mul(U, -.06 * S)), .135 * S],
    [add(headC, mul(U, -.035 * S)), add(headC, mul(U, .035 * S)), .095 * S],
    [P('uarmL'), P('farmL'), .05 * S], [P('farmL'), handEnd('L'), .042 * S], [P('uarmR'), P('farmR'), .05 * S], [P('farmR'), handEnd('R'), .042 * S],
    [P('thighL'), P('shinL'), .08 * S], [P('shinL'), P('footL'), .055 * S], [add(P('footL'), mul(F, -.03 * S)), toe('L'), .04 * S],
    [P('thighR'), P('shinR'), .08 * S], [P('shinR'), P('footR'), .055 * S], [add(P('footR'), mul(F, -.03 * S)), toe('R'), .04 * S]];
  const com = new Float32Array(NB * 3), ea = new Float32Array(NB * 3), eb = new Float32Array(NB * 3), rad = new Float32Array(NB), axis = new Float32Array(NB * 3), mass = new Float32Array(NB), it = new Float32Array(NB), ia = new Float32Array(NB), anchor = new Float32Array(NB * 3), blen = new Float32Array(NB);
  for (let b = 0; b < NB; b++) { const [a, e, r] = seg[b], c = mix(a, e, /thigh|shin|uarm|farm/.test(BNAME[b]) ? .44 : .5), ax = nrm(sub(e, a)), l = len(sub(e, a)) + r; com.set(c, b * 3); ea.set(sub(a, c), b * 3); eb.set(sub(e, c), b * 3); rad[b] = r; axis.set(ax, b * 3); mass[b] = MASS[b]; blen[b] = Math.max(.12, len(sub(e, a)));
    // inertia, slightly inflated along the thin axis so the solver is well conditioned
    it[b] = MASS[b] * (l * l / 12 + r * r / 4) * 1.15; ia[b] = Math.max(MASS[b] * r * r * .5 * 1.6, it[b] * .22);
    const an: V = b === 3 ? P('neck') : [bindP[drv[b] * 3], bindP[drv[b] * 3 + 1], bindP[drv[b] * 3 + 2]]; anchor.set(an, b * 3); blen[b] = Math.max(blen[b], len(sub(e, an)), len(sub(a, an))); }
  // trunk is one big deformable mass: near-spherical inertia
  for (const b of [0, 1, 2]) { it[b] = ia[b] = MASS[b] * .022 * S * S * (b === 2 ? 1.25 : 1); }
  const perp = (a: V): V => { let h: V = Math.abs(a[0]) < .8 ? [1, 0, 0] : [0, 1, 0]; return nrm(sub(h, mul(a, dot(a, h)))); };
  // carry a reference from child onto parent through the bind relationship (bodies share the bind frame, so it is identical), but re-expressed about the cone centre
  const joints: JointDef[] = [];
  const ball = (b: number, ax: V, cx: V, coneDeg: number, twLo: number, twHi: number, k: number, c: number) => { ax = nrm(ax); cx = nrm(cx); const px = perp(ax); // reference on parent: rotate px by arc(ax→cx) so that twist 0 = minimal swing from bind
    const h = crs(ax, cx), s = len(h), co = dot(ax, cx); let pa = px; if (s > 1e-5) { const u = mul(h, 1 / s), t1 = crs(u, px); pa = add(add(mul(px, co), mul(t1, s)), mul(u, dot(u, px) * (1 - co))); }
    joints[b] = { a: BPARENT[b], b, hinge: false, ax, cx, px, pa, lo: twLo * Math.PI / 180, hi: twHi * Math.PI / 180, cone: coneDeg * Math.PI / 180, k, c }; };
  const hinge = (b: number, ax: V, lo: number, hi: number, k: number, c: number) => { ax = nrm(ax); const px = perp(ax); joints[b] = { a: BPARENT[b], b, hinge: true, ax, cx: ax, px, pa: px, lo: lo * Math.PI / 180, hi: hi * Math.PI / 180, cone: 0, k, c }; };
  const comb = (l: number, u: number, f: number): V => [L[0] * l + U[0] * u + F[0] * f, u, L[2] * l + F[2] * f];
  ball(B.belly, U, comb(0, 1, .14), 30, -22, 22, 260, 6); ball(B.chest, U, comb(0, 1, .12), 28, -24, 24, 260, 6); ball(B.head, U, comb(0, 1, .12), 52, -58, 58, 34, 1.1);
  for (const [s, sg] of [['L', 1], ['R', -1]] as const) {
    const ua = nrm(sub(P(('farm' + s) as Role), P(('uarm' + s) as Role))), fa = nrm(sub(P(('hand' + s) as Role), P(('farm' + s) as Role)));
    ball((B as any)['uarm' + s], ua, comb(sg * .75, -.35, .55), 98, -85, 85, 60, .35);
    const bend = Math.acos(Math.min(1, dot(ua, fa))) * 57.3; // authored elbow bend gives the true hinge axis
    hinge((B as any)['farm' + s], bend > 6 ? crs(ua, fa) : crs(fa, F), -bend - 2, 146 - bend, 34, .2);
    const th = nrm(sub(P(('shin' + s) as Role), P(('thigh' + s) as Role)));
    ball((B as any)['thigh' + s], th, comb(sg * .22, -.85, .52), 66, -38, 38, 240, 3.2);
    const sh = nrm(sub(P(('foot' + s) as Role), P(('shin' + s) as Role))), kb = Math.atan2(dot(crs(th, sh), L), dot(th, sh)) * 57.3;
    hinge((B as any)['shin' + s], L, -kb - 3, 146 - kb, 150, 1.6);
    ball((B as any)['foot' + s], [0, -1, 0], comb(0, -1, -.12), 38, -18, 18, 34, .5);
  }
  // contact points: body, offset from com, radius
  const pts: Rig['pts'] = []; const pt = (b: number, w: V, r: number) => pts.push({ b, o: sub(w, [com[b * 3], com[b * 3 + 1], com[b * 3 + 2]]), r });
  const E = (b: number, k: 0 | 1): V => { const s = k ? eb : ea; return [com[b * 3] + s[b * 3], com[b * 3 + 1] + s[b * 3 + 1], com[b * 3 + 2] + s[b * 3 + 2]]; };
  pt(0, E(0, 0), .11 * S); pt(0, E(0, 1), .11 * S); pt(1, mix(E(1, 0), E(1, 1), .5), .115 * S);
  pt(2, E(2, 0), .115 * S); pt(2, E(2, 1), .115 * S); pt(3, headC, .1 * S);
  for (const b of [4, 6]) pt(b, E(b, 1), .045 * S); for (const b of [5, 7]) { pt(b, E(b, 1), .032 * S); }
  for (const b of [8, 11]) pt(b, E(b, 1), .058 * S); for (const b of [9, 12]) pt(b, mix(E(b, 0), E(b, 1), .55), .05 * S);
  for (const b of [10, 13]) { pt(b, add(E(b, 0), mul(U, -footY * .35 + .01)), .035 * S); pt(b, E(b, 1), .028 * S); }
  // ── node → body ──
  const boneBody = new Int8Array(n).fill(-1); for (const i of order) { const d = drv.indexOf(i); boneBody[i] = d >= 0 ? d : parent[i] >= 0 ? boneBody[parent[i]] : -1; if (i === rn.neck && i !== rn.head) boneBody[i] = 2; }
  // ── hit capsules, radii fitted to the skinned surface ──
  const caps: HitCap[] = []; const q4 = new Float32Array(3);
  const cap = (body: number, node: number, zone: HitZone, a: V, b: V, r0: number, extra: number[] = [], pct = .82, lim = [.7, 1.45]) => {
    let r = r0; const ds: number[] = []; const ab = sub(b, a), ll = dot(ab, ab) || 1e-6;
    for (const nd of [node, ...extra]) { const sf = surf.get(nd); if (!sf) continue; for (let i = 0; i < sf.pos.length; i += 9) { const w = m4.point(MS, [sf.pos[i], sf.pos[i + 1], sf.pos[i + 2]]) as V, t = dot(sub(w, a), ab) / ll; if (t < -.05 || t > 1.05) continue; ds.push(len(sub(w, add(a, mul(ab, Math.min(1, Math.max(0, t))))))); } }
    if (ds.length > 20) { ds.sort((x, y) => x - y); r = Math.min(r0 * lim[1], Math.max(r0 * lim[0], ds[Math.floor(ds.length * pct)])); }
    const loc = (p: V) => { const d = sub(p, [bindP[node * 3], bindP[node * 3 + 1], bindP[node * 3 + 2]]); qrotc(q4, 0, bindQ, node * 4, d[0], d[1], d[2]); return new Float32Array(q4); };
    caps.push({ body, node, zone, a: loc(a), b: loc(b), r }); };
  const hd = P('head'), hh = crownY - hd[1];
  cap(3, rn.head, 'head', [hd[0] + F[0] * .012 * S, hd[1] + hh * .32, hd[2] + F[2] * .012 * S], [hd[0] + F[0] * .012 * S, crownY - .088 * S, hd[2] + F[2] * .012 * S], .088 * S, [], .8, [.85, 1.25]);
  cap(3, rn.neck, 'neck', P('neck'), P('head'), .058 * S, [], .7);
  const mid = (a: V, b: V, t: number) => mix(a, b, t);
  // trunk: three side-by-side vertical capsules follow a real rib cage far better than one fat one
  for (const o of [-1, 0, 1]) { const x = mul(L, o * .085 * S); cap(2, rn.chest, 'torso', add(add(P('chest'), mul(U, -.05 * S)), x), add(add(mid(P('chest'), P('neck'), .72), x), mul(U, o ? -.05 * S : 0)), .105 * S, [], .8, [.9, 1.12]);
    if (rn.spine2 !== rn.chest && rn.spine2 !== rn.spine1) cap(1, rn.spine2, 'torso', add(P('spine2'), x), add(P('chest'), x), .1 * S, [], .8, [.9, 1.12]);
    cap(1, rn.spine1, 'gut', add(P('spine1'), x), add(rn.spine2 !== rn.chest ? P('spine2') : P('chest'), x), .1 * S, [], .8, [.9, 1.15]); 
    cap(0, rn.hips, 'gut', add(add(P('hips'), mul(U, -.05 * S)), x), add(P('spine1'), x), .105 * S, [], .8, [.9, 1.15]); }
  for (const [s, z, zl] of [['L', 'arm_l', 'leg_l'], ['R', 'arm_r', 'leg_r']] as const) {
    const u = (B as any)['uarm' + s], f = (B as any)['farm' + s], t = (B as any)['thigh' + s], h = (B as any)['shin' + s], ft = (B as any)['foot' + s], R = (x: string) => rn[(x + s) as Role];
    cap(u, R('uarm'), z, P(('uarm' + s) as Role), P(('farm' + s) as Role), .05 * S); cap(f, R('farm'), z, P(('farm' + s) as Role), P(('hand' + s) as Role), .04 * S);
    cap(f, R('hand'), z, P(('hand' + s) as Role), handEnd(s), .04 * S, [], .9);
    cap(t, R('thigh'), zl, P(('thigh' + s) as Role), P(('shin' + s) as Role), .078 * S); cap(h, R('shin'), zl, P(('shin' + s) as Role), P(('foot' + s) as Role), .055 * S);
    cap(ft, R('foot'), zl, P(('foot' + s) as Role), toe(s), .042 * S); }
  const subtree = new Map<number, Uint8Array>(); const upper = new Float32Array(n), lower = new Float32Array(n);
  for (let i = 0; i < n; i++) { const u = under(m.nodes, i, rn.spine1); upper[i] = u ? (i === rn.spine1 ? .35 : i === rn.spine2 ? .7 : 1) : 0; lower[i] = 1 - upper[i]; }
  for (const i of drv) { const u8 = new Uint8Array(n); for (let k = 0; k < n; k++) u8[k] = under(m.nodes, k, i) ? 1 : 0; subtree.set(i, u8); }
  return { model: m, n, parent, order, roleNode: rn, bindP, bindQ, restT, restQ, scale, gscale, fwdYaw, F, L, hipH: P('hips')[1], height, legLen, caps, boneBody, driver: Int16Array.from(drv), com, ea, eb, rad, axis, mass, it, ia, anchor, len: blen, joints, pts, subtree, surf, skinOf, ib, mask: { upper, lower } };
}
