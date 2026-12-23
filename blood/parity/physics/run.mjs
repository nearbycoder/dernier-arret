// Every query of blood/physics against src/physics on the real level and on the blueprint: same questions, thousands of them, answers side by side, time side by side.
//   blood/tools/w.sh physics,parity/physics wasm parity_physics work/blood/physics/pp.wasm && node blood/parity/physics/run.mjs work/blood/physics/pp.wasm
import { asset, buf, check, load } from '../../tools/wasm.mjs'; import { buildPhysics, soupFromGlb, surfaceFromName, SURFACES } from '../../../src/physics/index.ts'; import { blueprintSoup } from '../../../src/physics/blueprint.ts'; import { mulberry } from '../../../src/engine/math.ts';
const { X, give } = await load(process.argv[2]), f = Math.fround, only = process.argv[3] ?? '';
const glb = asset('/assets/level/collision.glb'), level = JSON.parse(asset('/assets/level/level.json').toString());

/** both sides run over the same questions three times and the best time counts */
function duel(P, h, kind, name, qs, k, js, tol) {
  const n = qs.length / k, q = Float32Array.from(qs), want = new Float32Array(n * 9), one = (i, w) => { const r = js(q, i * k); if (w) for (let c = 0; c < r.length; c++) want[i * 9 + c] = r[c]; }; let tj = 1e9, tb = 1e9, out;
  for (let i = 0; i < n; i++) one(i, true); const raw = P.raw; for (let t = 0; t < 4; t++) { let t0 = performance.now(); for (let i = 0; i < n; i++) raw(q, i * k); tj = Math.min(tj, performance.now() - t0); }
  give(q, (p, len) => { const o = X.blood_alloc(n * 36, 16) >>> 0; new Uint8Array(X.memory.buffer, o, n * 36).fill(0); for (let t = 0; t < 4; t++) { const t0 = performance.now(); X.pp_run(h, kind, p, len, n, o, n * 9); tb = Math.min(tb, performance.now() - t0); } out = new Float32Array(X.memory.buffer.slice(o, o + n * 36)); X.blood_free(o, n * 36); });
  let worst = 0, bad = [], hits = 0; for (let i = 0; i < n; i++) { let w = 0; if (want[i * 9]) hits++; for (let c = 0; c < 9; c++) { const d = Math.abs(want[i * 9 + c] - out[i * 9 + c]); if (!(d <= w)) w = d; } if (!(w <= tol)) bad.push(i); else worst = Math.max(worst, w); }
  check(name.padEnd(34), !bad.length, `${n} asked, ${hits} with an answer, worst ${worst.toExponential(1)}, mismatches ${bad.length} | js ${(tj / n * 1e3).toFixed(2)} us, blood ${(tb / n * 1e3).toFixed(2)} us, x${(tj / tb).toFixed(2)}`);
  for (const i of bad.slice(0, 3)) console.log('     q', [...q.subarray(i * k, i * k + k)].join(' '), '\n     js', [...want.subarray(i * 9, i * 9 + 9)].join(' '), '\n     bl', [...out.subarray(i * 9, i * 9 + 9)].join(' '));
}
const S = s => SURFACES.indexOf(s);

for (const [label, W, bytes] of [['level', buildPhysics(soupFromGlb(buf(glb))), glb], ['blueprint', buildPhysics(blueprintSoup()), new Uint8Array(0)]]) {
  if (only && !label.startsWith(only)) continue;
  let t = performance.now(); const h = give(bytes, (p, n) => X.pp_world(p, n)), tb = performance.now() - t; t = performance.now(); buildPhysics(label === 'level' ? soupFromGlb(buf(glb)) : blueprintSoup()); const tj = performance.now() - t;
  const info = X.blood_alloc(64, 16) >>> 0; X.pp_info(h, info, 7); const I = [...new Float32Array(X.memory.buffer, info, 7)], J = [W.triCount, ...W.bounds.min, ...W.bounds.max]; check(`${label}: size`, I.every((x, i) => x === J[i]), `${W.triCount} triangles, build js ${tj.toFixed(1)} ms, blood ${tb.toFixed(1)} ms`);
  const R = mulberry(11), r = (a, b) => a + (b - a) * R(), N = 20000, V = (q, o) => [q[o], q[o + 1], q[o + 2]], dir = () => { const y = r(-1, 1), a = r(0, 6.2831), c = Math.sqrt(1 - y * y); return [Math.cos(a) * c, y, Math.sin(a) * c]; };
  const inside = () => [r(-16, 11), r(-1.2, 3), r(-42, 42)], gen = (n, g) => { const o = []; for (let i = 0; i < n; i++) o.push(...g()); return o; };
  /** a standing spot, as actors have them */
  const stand = () => { for (;;) { const p = inside(), g = W.groundHeight(p[0], p[2], p[1]); if (g !== null && g > -1.6 && g < 1.5) return [p[0], g, p[2]]; } };
  const run = (kind, name, qs, k, js, tol = 1e-5) => duel({ raw: js }, h, kind, `${label}: ${name}`, qs, k, js, tol);
  const ray = (q, o) => { const x = W.raycast(V(q, o), V(q, o + 3), q[o + 6]); return x ? [1, x.dist, ...x.pos, ...x.normal, S(x.surface)] : [0]; };
  run(0, 'rays, any direction', gen(N, () => [...inside(), ...dir(), 80]), 7, ray); run(0, 'rays, straight along an axis', gen(3000, () => { const d = [0, 0, 0]; d[Math.floor(R() * 3)] = R() < .5 ? 1 : -1; return [...inside(), ...d, 80]; }), 7, ray); run(0, 'rays, shots from eye height', gen(N, () => { const p = stand(), a = r(0, 6.28); return [p[0], p[1] + 1.62, p[2], Math.cos(a) * .99, r(-.14, .14), Math.sin(a) * .99, 140]; }), 7, ray);
  run(1, 'line of sight', gen(N, () => [...inside(), ...inside()]), 6, (q, o) => [+W.lineOfSight(V(q, o), V(q, o + 3))]);
  run(2, 'ground height', gen(N, () => [r(-20, 11), r(-62, 62), r(-1, 4)]), 3, (q, o) => { const g = W.groundHeight(q[o], q[o + 1], q[o + 2]); return g === null ? [0] : [1, g]; });
  const cap = (q, o) => { const m = W.moveCapsule(V(q, o), q[o + 6], q[o + 7], V(q, o + 3), q[o + 8]); return [1, ...m.pos, ...m.groundNormal, S(m.surface), +m.grounded + 2 * +m.hitWall]; };
  run(3, 'capsule, walking', gen(N, () => { const a = r(0, 6.28), v = r(0, .11); return [...stand(), Math.cos(a) * v, -.004, Math.sin(a) * v, .3, 1.76, .38]; }), 9, cap); run(3, 'capsule, zombies', gen(N, () => { const a = r(0, 6.28), v = r(0, .06); return [...stand(), Math.cos(a) * v, -.053, Math.sin(a) * v, .27, R() < .2 ? .6 : 1.6, .42]; }), 9, cap);
  run(3, 'capsule, fast or in the air', gen(N, () => { const p = stand(), a = r(0, 6.28), v = r(0, .6); return [p[0], p[1] + r(0, 1.4), p[2], Math.cos(a) * v, r(-.5, .15), Math.sin(a) * v, .3, 1.76, .38]; }), 9, cap); run(3, 'capsule, anywhere (stuck too)', gen(5000, () => { const a = r(0, 6.28), v = r(0, .3); return [...inside(), Math.cos(a) * v, r(-.2, .1), Math.sin(a) * v, r(.15, .5), r(.5, 2.1), .38]; }), 9, cap);
  const sph = (q, o) => { const c = W.collideSphere(V(q, o), q[o + 3]); return c ? [1, ...c.pos, ...c.normal, S(c.surface)] : [0]; };
  run(4, 'spheres, ragdoll limbs', gen(N, () => { const p = stand(); return [p[0], p[1] + r(-.12, .3), p[2], r(.05, .16)]; }), 4, sph); run(4, 'spheres, anywhere', gen(N, () => [...inside(), r(.02, .22)]), 4, sph); run(4, 'spheres, large', gen(5000, () => { const p = stand(); return [p[0], p[1] + r(-.1, .5), p[2], r(.23, .7)]; }), 4, sph);
  run(5, 'fits', gen(N, () => [...stand(), .3, 1.7, .38]), 6, (q, o) => [+W.fits(V(q, o), q[o + 3], q[o + 4], q[o + 5])]); run(6, 'headroom', gen(5000, () => [...stand(), .3, r(.6, 1.3)]), 5, (q, o) => [W.headroom(V(q, o), q[o + 3], q[o + 4])]);
}
{ const names = ['tile', 'Tile_02', 'METAL.001', 'old wood', 'glass-3', 'x', '', 'wood12', 'Concrete_wet', 'dirt_', 'water7a', 'metal__1', '12']; const enc = new TextEncoder(), bad = names.filter(n => give(enc.encode(n), (p, k) => X.pp_surface(p, k)) !== surfaceFromName(n)); check('surface names', !bad.length, bad.join(' ')); }
