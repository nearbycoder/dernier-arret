// Test doubles: box-world physics, trivial nav, placeholder humanoid with procedural clips. Used by the sandbox, the node checks, and as a fallback when an asset is missing.
import type { NavField, PhysicsWorld, RayHit, Vec3 } from '../contracts.ts';
import type { GltfClip, GltfModel, GltfNode, GltfPrimitive } from '../engine/gltf.ts';
import { m4, quat, v3 } from '../engine/math.ts';

export type Box = { min: Vec3; max: Vec3 };
export const TEST_BOXES: Box[] = [
  { min: [-20, -1, -20], max: [4, 0, 20] },            // platform
  { min: [4, -2.15, -20], max: [20, -1.15, 20] },      // trench
  { min: [-20, 0, -6.5], max: [4, 4, -6] },            // wall behind
  { min: [-4.6, 0, 1], max: [-3.4, .17, 3] }, { min: [-4.6, 0, 1.33], max: [-3.4, .34, 3] }, { min: [-4.6, 0, 1.66], max: [-3.4, .51, 3] }, // steps
  { min: [1.6, 0, 2], max: [2.4, .45, 4] },            // bench
];
export function boxPhysics(boxes: Box[] = TEST_BOXES): PhysicsWorld {
  const P: PhysicsWorld = {
    raycast(o, d, max) { let best: RayHit | null = null; for (const b of boxes) { let t0 = 0, t1 = best ? best.dist : max, ax = -1, sg = 0; for (let k = 0; k < 3; k++) { if (Math.abs(d[k]) < 1e-9) { if (o[k] < b.min[k] || o[k] > b.max[k]) { t1 = -1; break; } continue; } let a = (b.min[k] - o[k]) / d[k], c = (b.max[k] - o[k]) / d[k], s = -1; if (a > c) { [a, c] = [c, a]; s = 1; } if (a > t0) { t0 = a; ax = k; sg = s; } t1 = Math.min(t1, c); } if (t1 >= t0 && ax >= 0) { const n: Vec3 = [0, 0, 0]; n[ax] = sg; best = { pos: v3.mad(o, d, t0), normal: n, dist: t0, surface: 'concrete' }; } } return best; },
    collideSphere(p, r) { const q: Vec3 = [p[0], p[1], p[2]]; let hit = false, n: Vec3 = [0, 1, 0]; for (let it = 0; it < 2; it++) for (const b of boxes) { const c: Vec3 = [Math.min(b.max[0], Math.max(b.min[0], q[0])), Math.min(b.max[1], Math.max(b.min[1], q[1])), Math.min(b.max[2], Math.max(b.min[2], q[2]))], dx = q[0] - c[0], dy = q[1] - c[1], dz = q[2] - c[2], l = Math.hypot(dx, dy, dz); if (l >= r) continue; hit = true; if (l > 1e-6) { const k = (r - l) / l; q[0] += dx * k; q[1] += dy * k; q[2] += dz * k; n = [dx / l, dy / l, dz / l]; } else { let bd = 1e9, bk = 1, bs = 1; for (let k = 0; k < 3; k++) { const a = q[k] - b.min[k], e = b.max[k] - q[k]; if (e < bd) { bd = e; bk = k; bs = 1; } if (a < bd) { bd = a; bk = k; bs = -1; } } q[bk] += bs * (bd + r); n = [0, 0, 0]; n[bk] = bs; } } return hit ? { pos: q, normal: n, surface: 'concrete' } : null; },
    groundHeight(x, z, y) { const h = P.raycast([x, y, z], [0, -1, 0], 20); return h ? h.pos[1] : null; },
    lineOfSight(a, b) { const d = v3.sub(b, a), l = v3.len(d); return !P.raycast(a, v3.mul(d, 1 / l), l); },
    moveCapsule(pos, radius, height, delta, step = .35) { let p = v3.add(pos, delta), wall = false; for (const y of [radius + step, height - radius]) { const h = P.collideSphere([p[0], p[1] + y, p[2]], radius); if (h) { p = [h.pos[0], p[1], h.pos[2]]; wall = true; } } const g = P.groundHeight(p[0], p[2], p[1] + step + .01), ok = g !== null && p[1] <= g + .05; if (ok) p[1] = g!; return { pos: p, grounded: ok, groundNormal: [0, 1, 0], surface: 'concrete', hitWall: wall }; },
  }; return P;
}
export function boxNav(phys: PhysicsWorld): NavField {
  let t: Vec3 = [0, 0, 0]; const H = (x: number, z: number) => phys.groundHeight(x, z, 3.9) ?? -999;
  return { setTarget(p) { t = [p[0], p[1], p[2]]; }, sample(p) { const dx = t[0] - p[0], dz = t[2] - p[2], l = Math.hypot(dx, dz); return { dir: l > 1e-4 ? [dx / l, dz / l] : [0, 0], dist: l }; }, height: H, walkable: (x, z) => z > -5.7 && z < 18 && Math.abs(x) < 18 };
}

/* ───────── placeholder humanoid ───────── */
const J: [string, string | null, Vec3][] = [ // name, parent, model-space bind position (facing +Z, left = +X)
  ['Hips', null, [0, .97, 0]], ['Spine', 'Hips', [0, 1.07, 0]], ['Spine1', 'Spine', [0, 1.2, -.01]], ['Spine2', 'Spine1', [0, 1.33, -.015]], ['Neck', 'Spine2', [0, 1.5, 0]], ['Head', 'Neck', [0, 1.59, .02]],
  ['LeftShoulder', 'Spine2', [.05, 1.44, 0]], ['LeftArm', 'LeftShoulder', [.18, 1.43, 0]], ['LeftForeArm', 'LeftArm', [.4, 1.25, 0]], ['LeftHand', 'LeftForeArm', [.6, 1.09, .02]],
  ['LeftUpLeg', 'Hips', [.095, .92, 0]], ['LeftLeg', 'LeftUpLeg', [.1, .5, .015]], ['LeftFoot', 'LeftLeg', [.105, .09, -.02]], ['LeftToeBase', 'LeftFoot', [.11, .025, .12]]];
export function placeholderModel(): GltfModel {
  const all: [string, string | null, Vec3][] = [...J, ...J.filter(j => j[0].startsWith('Left')).map(j => [j[0].replace('Left', 'Right'), j[1]!.replace('Left', 'Right'), [-j[2][0], j[2][1], j[2][2]]] as [string, string, Vec3])];
  const ix = new Map(all.map((a, i) => [a[0], i])), nodes: GltfNode[] = all.map(([name, p, w]) => { const pi = p ? ix.get(p)! : -1, pw = p ? all[pi][2] : [0, 0, 0]; return { name, parent: pi, children: [], mesh: -1, skin: -1, t: new Float32Array([w[0] - pw[0], w[1] - pw[1], w[2] - pw[2]]), r: new Float32Array([0, 0, 0, 1]), s: new Float32Array([1, 1, 1]) }; });
  nodes.forEach((n, i) => { if (n.parent >= 0) nodes[n.parent].children.push(i); }); const N = nodes.length, order: number[] = []; const vis = (i: number) => { order.push(i); nodes[i].children.forEach(vis); }; vis(0);
  const rest = new Float32Array((N + 1) * 16), ib = new Float32Array(N * 16); all.forEach(([, , w], i) => { m4.fromTRS(w, [0, 0, 0, 1], 1, rest, i * 16); m4.fromTRS(v3.mul(w, -1), [0, 0, 0, 1], 1, ib, i * 16); });
  nodes.push({ name: 'Body', parent: -1, children: [], mesh: 0, skin: 0, t: new Float32Array(3), r: new Float32Array([0, 0, 0, 1]), s: new Float32Array([1, 1, 1]) }); order.push(N); m4.fromTRS([0, 0, 0], [0, 0, 0, 1], 1, rest, N * 16);
  const R: Record<string, number> = { Hips: .13, Spine: .12, Spine1: .125, Spine2: .13, Neck: .055, Head: .09, Shoulder: .05, Arm: .05, ForeArm: .042, Hand: .04, UpLeg: .08, Leg: .055, Foot: .045, ToeBase: .035 };
  const pos: number[] = [], nor: number[] = [], jn: number[] = [], wt: number[] = [], idx: number[] = [];
  all.forEach(([name], i) => { const a = all[i][2], ch = nodes[i].children.map(c => all[c][2]), r = R[name.replace(/Left|Right/, '')]; const ends: Vec3[] = name === 'Head' ? [[0, 1.68, .02]] : name.endsWith('Hand') ? [[a[0] * 1.12, a[1] - .08, a[2] + .01]] : name.endsWith('ToeBase') ? [[a[0], a[1], a[2] + .05]] : name === 'Hips' ? [[.07, .93, 0], [-.07, .93, 0]] : name === 'Spine2' ? [[.11, 1.4, 0], [-.11, 1.4, 0]] : ch.slice(0, 1);
    for (const e of ends) { const d = v3.sub(e, a), l = v3.len(d) || .01, q = quat.between([0, 1, 0], v3.mul(d, 1 / l)), base = pos.length / 3, SG = 12, RG = 10; for (let y = 0; y <= RG; y++) { const v = y / RG * Math.PI, top = y >= RG / 2; for (let s = 0; s <= SG; s++) { const u = s / SG * Math.PI * 2, n: Vec3 = [Math.sin(v) * Math.cos(u), -Math.cos(v), Math.sin(v) * Math.sin(u)], w = v3.add(a, quat.rot(q, [n[0] * r, n[1] * r + (top ? l : 0), n[2] * r])), wn = quat.rot(q, n); pos.push(...w); nor.push(...wn); jn.push(i, 0, 0, 0); wt.push(1, 0, 0, 0); } } for (let y = 0; y < RG; y++) for (let s = 0; s < SG; s++) { const k = base + y * (SG + 1) + s; idx.push(k, k + SG + 1, k + 1, k + 1, k + SG + 1, k + SG + 2); } } });
  const nv = pos.length / 3, tan = new Float32Array(nv * 4); for (let i = 0; i < nv; i++) { tan[i * 4] = 1; tan[i * 4 + 3] = 1; }
  const prim: GltfPrimitive = { material: 0, indices: new Uint32Array(idx), position: new Float32Array(pos), normal: new Float32Array(nor), tangent: tan, uv0: new Float32Array(nv * 2), uv1: null, color: null, joints: new Uint16Array(jn), weights: new Float32Array(wt), min: [-.75, 0, -.2], max: [.75, 1.78, .25] };
  const m: GltfModel = { url: 'placeholder', nodes, order, nodeIndex: new Map(nodes.map((n, i) => [n.name, i])), meshes: [{ name: 'body', primitives: [prim] }], materials: [{ name: 'skin', baseColor: [.42, .36, .3, 1], metallic: 0, roughness: .7, emissive: [0, 0, 0], normalScale: 1, occlusionStrength: 1, baseColorTex: null, mrTex: null, normalTex: null, occlusionTex: null, emissiveTex: null, uvScale: [1, 1], alphaMode: 'OPAQUE', alphaCutoff: .5, doubleSided: false, extras: { kind: 'skin', surface: 'flesh' } }], skins: [{ joints: all.map((_, i) => i), inverseBind: ib }], clips: [], restPose: rest, min: [-.75, 0, -.2], max: [.75, 1.78, .25] };
  m.clips = placeholderClips(m); return m;
}
type E = any; // euler XYZ model-space rotations per joint; hy/hz = hips offset
function placeholderClips(m: GltfModel): GltfClip[] {
  const mk = (name: string, dur: number, f: (t: number) => E): GltfClip => { const K = Math.round(dur * 30) + 1, times = Float32Array.from({ length: K }, (_, i) => i / 30), ch = new Map<number, Float32Array>(), hip = new Float32Array(K * 3);
    for (let k = 0; k < K; k++) { const e = f(k / (K - 1)); hip.set([0, .97 + (e.hy || 0), e.hz || 0], k * 3); m.nodes.forEach((n, i) => { if (n.mesh >= 0) return; const r = (e as any)[n.name] || [0, 0, 0]; let v = ch.get(i); if (!v) ch.set(i, (v = new Float32Array(K * 4))); v.set(quat.mul(quat.mul(quat.axis([0, 1, 0], r[1]), quat.axis([1, 0, 0], r[0])), quat.axis([0, 0, 1], r[2])), k * 4); }); }
    return { name, duration: (K - 1) / 30, channels: [{ node: 0, path: 't', times, values: hip, step: false }, ...[...ch].map(([node, values]) => ({ node, path: 'r' as const, times, values, step: false }))] }; };
  const S = Math.sin, PI2 = Math.PI * 2, arms = (l: number, r: number, el = -.3): E => ({ LeftArm: [l, 0, -.75], RightArm: [r, 0, .75], LeftForeArm: [el, 0, 0], RightForeArm: [el, 0, 0] });
  const gait = (A: number, kn: number, lean: number, reach: number, bob: number) => (t: number): E => { const p = t * PI2, l = S(p), r = -l, kl = Math.max(0, S(p + 1.9)), krr = Math.max(0, S(p + 1.9 + Math.PI)); return { hy: -.05 - bob * Math.abs(l) , Hips: [lean * .4, l * -.12, S(p) * .04], Spine: [lean * .3, l * .08, -S(p) * .03], Spine1: [lean * .3, l * .08, 0], Spine2: [lean * .2, l * .1, 0], Neck: [-lean * .5, 0, .08], Head: [-lean * .4 + .1, 0, .12], LeftUpLeg: [-l * A - .12 - lean * .4, 0, 0], RightUpLeg: [-r * A - .12 - lean * .4, 0, 0], LeftLeg: [.12 + kl * kn, 0, 0], RightLeg: [.12 + krr * kn, 0, 0], LeftFoot: [l * .25, 0, 0], RightFoot: [r * .25, 0, 0], ...arms(-reach + l * .25 * (1 - reach), -reach * .6 - l * .25, -.35 - reach * .3) }; };
  return [
    mk('idle', 4, t => ({ hy: -.03, Hips: [.05, 0, S(t * PI2) * .03], Spine: [.12, 0, 0], Spine1: [.1 + S(t * PI2 * 2) * .02, 0, 0], Neck: [.2, S(t * PI2) * .15, .1], LeftUpLeg: [-.15, 0, .04], RightUpLeg: [-.1, 0, -.06], LeftLeg: [.22, 0, 0], RightLeg: [.15, 0, 0], ...arms(-.1, .05) })),
    mk('walk_a', 1.2, gait(.38, .7, .18, .3, .02)), mk('walk_b', 1.4, gait(.3, .5, .3, .7, .03)), mk('run_a', .7, gait(.75, 1.4, .4, .5, .05)),
    mk('attack_a', 1.3, t => { const w = t < .35 ? t / .35 : 1, h = t < .35 ? 0 : t < .5 ? (t - .35) / .15 : Math.max(0, 1 - (t - .5) / .5); return { hy: -.06, Hips: [-.1 * w * (1 - h) + .3 * h, 0, 0], Spine1: [-.2 * w * (1 - h) + .35 * h, .3 * w * (1 - h) - .3 * h, 0], Neck: [-.2 * h, 0, 0], LeftUpLeg: [-.5, 0, 0], RightUpLeg: [.2, 0, 0], LeftLeg: [.45, 0, 0], RightLeg: [.25, 0, 0], ...arms(-1 - 1.6 * w * (1 - h) + -.3 * h, -.8 - .8 * w, -.9 + h * .6) }; }),
    mk('scream', 2, t => ({ hy: -.05, Spine: [-.15, 0, 0], Spine2: [-.25 + S(t * 60) * .02, 0, 0], Neck: [-.4, S(t * 50) * .05, 0], LeftUpLeg: [-.1, 0, .1], RightUpLeg: [.05, 0, -.1], LeftLeg: [.2, 0, 0], RightLeg: [.2, 0, 0], ...arms(.2, .3, -.9) })),
    mk('crawl', 1.3, t => { const p = t * PI2, l = S(p); return { hy: -.78, Hips: [1.45, l * .1, l * .1], Spine1: [-.15, 0, 0], Spine2: [-.25, l * .15, 0], Neck: [-.5, 0, 0], Head: [-.4, 0, 0], LeftUpLeg: [-.2 - .5 * Math.max(0, l), 0, .3], RightUpLeg: [-.2 - .5 * Math.max(0, -l), 0, -.3], LeftLeg: [.4 + .7 * Math.max(0, l), 0, 0], RightLeg: [.4 + .7 * Math.max(0, -l), 0, 0], ...arms(-2 - l * .5, -2 + l * .5, -.7) }; }),
    mk('getup_front', 2.4, t => { const u = Math.min(1, t / .5), v = Math.max(0, (t - .4) / .6), q = 1.5 * (1 - u * .55) * (1 - v); return { hy: -.85 + u * .35 + v * .47, Hips: [q, 0, 0], Spine1: [-.1 + u * .3 * (1 - v), 0, 0], LeftUpLeg: [-u * 1.5 * (1 - v) - .1, 0, 0], LeftLeg: [u * 1.9 * (1 - v) + .2, 0, 0], RightUpLeg: [-u * .5 * (1 - v), 0, 0], RightLeg: [u * 1.6 * (1 - v) + .15, 0, 0], ...arms(-1.8 * (1 - v), -1.8 * (1 - v), -.6) }; }),
    mk('getup_back', 2.6, t => { const u = Math.min(1, t / .45), v = Math.max(0, (t - .4) / .6), q = -1.5 * (1 - u) ; return { hy: -.85 + v * .82, Hips: [q + .5 * u * (1 - v), 0, 0], Spine1: [.5 * u * (1 - v), 0, 0], LeftUpLeg: [-u * 1.9 * (1 - v) - .1, 0, 0], LeftLeg: [u * 2.1 * (1 - v) + .2, 0, 0], RightUpLeg: [-u * 1.7 * (1 - v), 0, 0], RightLeg: [u * 2 * (1 - v) + .15, 0, 0], ...arms(.4 * (1 - v), .5 * (1 - v), -.3) }; }),
  ];
}
