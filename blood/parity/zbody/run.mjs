// node blood/parity/zbody/run.mjs work/blood/zbody.wasm [pose,rag,inv,perf] — src/zombies and the Blood package side by side
import { asset, buf, check, load } from '../../tools/wasm.mjs'; import { parseGlb } from '../../../src/engine/gltf.ts';
import { buildRig, findRoles, ROLES, NB, B } from '../../../src/zombies/rig.ts'; import { bake, classify, forKind } from '../../../src/zombies/clips.ts';
const { X, give, take } = await load(process.argv[2]), enc = new TextEncoder(), Z = '/assets/zombies/';
const glb = u => parseGlb(buf(asset(u)), 'http://localhost' + u), NONE = 4294967295, part = n => !process.argv[3] || process.argv[3].split(',').includes(n);
const read = f => { let n = f(0, 0); return take(n, f, Float64Array); };
/** compares two lists: exact length, tolerance t (absolute + relative) */
const same = (name, a, b, t, info = '') => { let w = 0, at = -1; for (let i = 0; i < Math.max(a.length, b.length); i++) { const e = Math.abs(a[i] - b[i]) / (1 + Math.abs(a[i])); if (!(e <= w)) { w = e; at = i; } } check(name, a.length === b.length && w <= t, `${a.length} numbers, worst ${w === w ? w.toExponential(1) : w}${w > t || w !== w || a.length !== b.length ? ` at ${at}: ${a[at]} / ${b[at]} (lengths ${a.length} ${b.length})` : ''} ${info}`); return w; };

// ── rigs ──
const ids = ['commuter', 'brute', 'crawler', 'screamer', 'runner', 'teen'], labs = {};
const flatRig = r => { const v = [r.n, ...ROLES.map(k => r.roleNode[k] < 0 ? NONE : r.roleNode[k]), ...r.parent, ...r.order, ...r.boneBody, ...r.skinOf]; for (let b = 0; b < NB; b++) v.push(...r.subtree.get(r.driver[b]));
  v.push(...r.bindP, ...r.bindQ, ...r.restT, ...r.restQ, ...r.gscale, ...r.mask.upper, ...r.mask.lower, ...r.F, ...r.L, r.fwdYaw, r.hipH, r.height, r.legLen);
  const s = (a, b) => [...a.subarray(b * 3, b * 3 + 3)]; for (let b = 0; b < NB; b++) v.push(r.driver[b], ...s(r.com, b), ...s(r.ea, b), ...s(r.eb, b), ...s(r.axis, b), ...s(r.anchor, b), r.rad[b], r.mass[b], r.it[b], r.ia[b], r.len[b]);
  for (let b = 1; b < NB; b++) { const j = r.joints[b]; v.push(...j.ax, ...j.cx, ...j.px, ...j.pa, j.lo, j.hi, j.cone, j.k, j.c); } for (const p of r.pts) v.push(p.b, ...p.o, p.r); for (const c of r.caps) v.push(c.body, c.node, ...c.a, ...c.b, c.r); for (const [n, s] of r.surf) v.push(n, s.joint, s.pos.length); return v; };
for (const id of ids) { const u = Z + id + '.glb', m = glb(u); let t = performance.now(); const rig = buildRig(m), tj = performance.now() - t; t = performance.now(); const h = give(asset(u), (p, n) => X.pz_new(p, n)), tb = performance.now() - t; labs[id] = { m, rig, h }; // a skin vertex on the edge of a capsule may count or not after rounding: the fitted radius then moves by a fraction of a millimetre
  const a = flatRig(rig), d = read((p, n) => X.pz_rig(h, p, n)), o = a.length - rig.surf.size * 3 - rig.caps.length * 9, ra = rig.caps.map(c => c.r), rd = rig.caps.map((_, i) => d[o + i * 9 + 8]); rig.caps.forEach((_, i) => { a[o + i * 9 + 8] = d[o + i * 9 + 8] = 0; }); same('cap radii ' + id, ra, rd, 5e-4); same('rig ' + id, a, d, 1e-5, `js ${tj.toFixed(0)} ms, blood with parse ${tb.toFixed(0)} ms`); }

// ── clips ──
const L = labs.commuter, cm = glb(Z + 'clips.glb'), cj = JSON.parse(asset(Z + 'clips.json')); let t0 = performance.now();
const hipH = m => { let y = 0; for (let i = findRoles(m).hips; i >= 0; i = m.nodes[i].parent) y += m.nodes[i].t[1]; return y; };
const baked = cm.clips.map(c => bake(c, cm, L.rig, hipH(cm) || L.rig.hipH, cj.clips[c.name])), tj = performance.now() - t0, sets = classify(baked); t0 = performance.now();
const nc = give(asset(Z + 'clips.glb'), (p, n) => give(asset(Z + 'clips.json'), (q, k) => X.pz_clips(L.h, p, n, q, k))), tb = performance.now() - t0; let wc = 0, badClips = [];
baked.forEach((b, i) => { const a = [b.K, b.dur, b.speed, b.headDir, +b.lying, b.face, b.hipY, b.peak, b.endHipY, ...b.stance, ...(b.pace ?? []), ...b.root, ...b.hip, ...b.q], d = read((p, n) => X.pz_clip(L.h, i, p, n)); let w = a.length === d.length ? 0 : Infinity, at = -1; a.forEach((x, k) => { const e = Math.abs(x - d[k]) / (1 + Math.abs(x)); if (!(e <= w)) { w = e; at = k; } }); if (w > 1e-4) badClips.push([b.name, b.K, at, a[at], d[at], w]); wc = Math.max(wc, w); });
check('clips', nc === baked.length && !badClips.length, `${nc} clips, worst ${wc.toExponential(1)}, js ${tj.toFixed(0)} ms, blood with parse ${tb.toFixed(0)} ms ${JSON.stringify(badClips.slice(0, 8))}`);
{ const v = [], ix = new Map(baked.map((b, i) => [b, i])), put = l => { v.push(-1, ...l.map(b => ix.get(b))); }; for (const k of ['idle', 'walk', 'run', 'crawl', 'attack', 'lunge', 'scream', 'upFront', 'upBack', 'climb', 'charge', 'limp', 'stagger', 'crawlAttack']) put(sets[k]); for (const k of ['walker', 'runner', 'brute', 'crawler', 'screamer', 'burning']) { put(forKind(sets.walk, k)); put(forKind(sets.attack, k)); put(forKind(sets.idle, k)); } same('clip sets', v, read((p, n) => X.pz_sets(L.h, p, n)), 0); }

// ── scripted bodies: the same commands for the TypeScript class and the Blood one (`run` in parity.blood) ──
import { Body } from '../../../src/zombies/body.ts'; import { Ragdoll } from '../../../src/zombies/ragdoll.ts'; import { boxPhysics } from '../../../src/zombies/stub.ts'; import { buildPhysics, soupFromGlb } from '../../../src/physics/index.ts'; import { mulberry } from '../../../src/engine/math.ts';
const box = boxPhysics(), colGlb = asset('/assets/level/collision.glb'), real = buildPhysics(soupFromGlb(buf(colGlb))); const arr = (a, f) => give(Float64Array.from(a), f);
const T = { A: 1, PLAY: 2, ACT: 3, KICK: 4, LOOK: 5, REACH: 6, AT: 7, LIMP: 8, LEAN: 9, WHO: 10, STOP: 11, RAG: 12, STEP: 13, TONE: 14, HIT: 15, ROOT: 16, FREEZE: 17, SUP: 18, RATE: 19, CUT: 20, BIAS: 21, OFFV: 22, PIECE: 23, SLEEPER: 24, NOSLEEP: 25, WORLD: 26 };
class Pair {
  constructor(id) { Object.assign(this, labs[id]); this.sets = null; this.js = []; this.sleep = []; this.phys = box; }
  add() { const b = new Body(this.rig); this.js.push(b); return X.pz_body(this.h); }
  clear() { this.js = []; this.sleep = []; X.pz_drop(this.h); this.b(0, [T.NOSLEEP]); }
  j(i, a) { const b = this.js[i], r = b.rag; switch (a[0]) {
    case 1: b.animate(a[1], a[2] ? { on: true, gl: a[3], gr: a[4] } : null, !!a[5]); break; case 2: b.play(baked[a[1]], a[2]); break; case 3: b.action(baked[a[1]], a[2], a[3], a[4], a[5] ? this.rig.mask.upper : null); break; case 4: b.kick(a[1], a[2], a[3], a[4]); break;
    case 5: b.lookW = a[1]; b.look.set(a.slice(2, 5)); break; case 6: b.reachW = a[1]; b.reach.set(a.slice(2, 5)); break; case 7: [, b.x, b.y, b.z, b.yaw] = a; break; case 8: b.limpArm = [a[1], a[2]]; break; case 9: [, b.lean, b.roll, b.jaw] = a; break; case 10: [, b.seed, b.scale, b.twitch] = a; break;
    case 11: b.stopAction(a[1]); break; case 12: b.toRagdoll(a[1], a[2]); break; case 13: r.step(this.phys, a[1], this.sleep.length ? this.sleep : null, a[2]); b.fromRagdoll(a[1]); break; case 14: r.tone.fill(a[1]); break; case 15: r.impulse(...a.slice(1)); break; case 16: b.reroot(...a.slice(1)); break; case 17: b.freeze(a[1]); break;
    case 18: r.support = a[1]; r.upright = a[2]; break; case 19: b.rate = a[1]; b.phase = a[2]; break; case 20: b.cut = a[1]; break; case 21: b.bias.set(a.slice(2, 5), a[1] * 3); break; case 22: b.offV.set(a.slice(1)); break;
    case 23: { const n = new Body(this.rig); n.L.set(b.L); n.hip.set(b.hip); n.GQ.set(b.GQ); n.GP.set(b.GP); n.x = b.x; n.y = b.y; n.z = b.z; n.yaw = b.yaw; n.scale = b.scale; n.seed = b.seed; n.only = a[1]; n.cut = b.cut; this.js.push(n); break; }
    case 24: this.sleep.push(r); break; case 25: this.sleep = []; break; case 26: this.phys = a[1] ? real : box; break; } }
  b(i, a) { arr(a, (p, n) => X.pz_do(this.h, i, p, n)); }
  do(i, ...a) { this.b(i, a); this.j(i, a); }
  pose(i) { const b = this.js[i], c = Math.cos(b.theta) * b.scale, s = Math.sin(b.theta) * b.scale, a = [...b.GP, ...b.GQ, ...b.pose.subarray(0, b.n * 16), b.x, b.y, b.z, b.rdx, b.rdz, c, 0, -s, 0, 0, b.scale, 0, 0, s, 0, c, 0, b.x, b.y, b.z, 1]; return [a, read((p, n) => X.pz_pose(this.h, i, p, n))]; }
  rag(i) { const r = this.js[i].rag; return [[...r.P, ...r.Q, ...r.V, ...r.W, r.energy(), r.maxErr, +r.asleep, r.grounded, r.impacts.length], read((p, n) => X.pz_rag(this.h, i, p, n))]; }
}
// quaternions q and -q are the same turn
const gap = ([a, b], from = 0, to = a.length) => { let w = 0; for (let i = from; i < to; i++) { const e = Math.abs(a[i] - b[i]); if (!(e <= w)) w = e; } return w; };
const id = n => baked.findIndex(b => b.name === n), n1 = 1 / 60;
if (part('pose')) for (const [who, seed] of [['commuter', 311], ['crawler', 77], ['brute', 4242]]) { // walking, looking, reaching, hit, attacking, limping, stairs under the feet
  const P = new Pair(who); P.clear(); if (who !== 'commuter') give(asset(Z + 'clips.glb'), (p, n) => give(asset(Z + 'clips.json'), (q, k) => X.pz_clips(P.h, p, n, q, k)));
  const own = who === 'commuter' ? baked : cm.clips.map(c => bake(c, cm, P.rig, hipH(cm), cj.clips[c.name])), keep = [...baked]; baked.splice(0, baked.length, ...own); const i = P.add(), R = mulberry(seed); let w = 0, at = -1, x = 1, z = 2;
  P.do(i, T.WHO, seed, .97, 1.3); P.do(i, T.AT, x, .1, z, 2.1); for (let c = 0; c < 5; c++) P.do(i, T.BIAS, c, (R() - .5) * .1, (R() - .5) * .1, (R() - .5) * .1); P.do(i, T.PLAY, id('shamble_1'), 0); P.do(i, T.RATE, 1, .3);
  for (let k = 0; k < 600; k++) { const yaw = 2.1 + Math.sin(k * .01); x -= Math.sin(yaw) * .012; z -= Math.cos(yaw) * .012; P.do(i, T.AT, x, .1 + .05 * Math.sin(k * .02), z, yaw);
    if (k === 60) { P.do(i, T.LOOK, 1, 3, 1.6, -2); P.do(i, T.REACH, .8, 3, 1.5, -2); } if (k === 100) P.do(i, T.PLAY, id('idle_1'), .35); if (k === 130) P.do(i, T.PLAY, id('run_2'), .28); if (k % 45 === 20) { P.do(i, T.KICK, k % 11, 6 * R(), -5 * R(), 7 * R()); P.do(i, T.OFFV, R(), -R(), .4); }
    if (k === 180) P.do(i, T.ACT, id('attack_l'), 1.2, .14, .3, 1); if (k === 260) P.do(i, T.ACT, id('hit_chest'), 1.15, .06, .25, 0); if (k === 275) P.do(i, T.ACT, id('attack_lunge'), 1.03 /* at 1 every other step is exactly half a frame: f32 and f64 round the stance to different sides */, .1, .3, 0); if (k === 300) P.do(i, T.STOP, .2); if (k === 340) P.do(i, T.LIMP, 0, 1); if (k === 380) P.do(i, T.LEAN, .3, -.1, .4); if (k === 420) P.do(i, T.CUT, 0x30 | (who === 'crawler' ? 0x600 : 0)); if (k === 450) P.do(i, T.ACT, id('getup_back'), 1.3, .001, .35, 0); if (k === 520) P.do(i, T.FREEZE, .4);
    P.do(i, T.A, k % 7 === 3 ? n1 * 2 : n1, +(k < 500), .1 + .08 * Math.sin(k * .05), .1 - .1 * Math.sin(k * .03), +(k % 90 < 70)); const e = gap(P.pose(i)); if (!(e <= w)) { w = e; at = k; } }
  check('animated pose ' + who, w < 5e-4, `600 steps, worst difference ${w.toExponential(1)} at step ${at}`); if (who === 'commuter') P.clear(); baked.splice(0, baked.length, ...keep); }

// ── ragdolls ──
const P = new Pair('commuter'); const tris = give(colGlb, (p, n) => X.pz_world(P.h, p, n)); check('level triangles', Number(tris) > 1000, String(tris));
const walkers = ['shamble_1', 'run_2', 'idle_1', 'attack_l'], K1 = 1 / 60;
/** a body that has walked for some steps and then goes limp with a push */
const drop = (R, x, y, z, k, J = 60) => { const i = P.add(), yaw = R() * 6.28; P.do(i, T.WHO, k * 131 + 5, .95 + R() * .12, 1); P.do(i, T.AT, x, y, z, yaw); P.do(i, T.PLAY, id(walkers[k % 4]), 0); P.do(i, T.RATE, 1, R());
  for (let s = 0; s < 6; s++) { P.do(i, T.AT, x, y, z + s * .012, yaw); P.do(i, T.A, K1, 0, 0, 0, 1); } P.do(i, T.RAG, 1, 0x3fff); P.do(i, T.TONE, k % 2 ? .4 : 0); const b = [2, 3, 8, 0][k % 4], o = P.js[i].rag.P; P.do(i, T.HIT, b, (R() - .5) * 2 * J, J * .3, (R() - .5) * 2 * J, o[b * 3] + .05, o[b * 3 + 1] + .1, o[b * 3 + 2]); return i; };
const ragGap = (i, n = 182) => gap(P.rag(i), 0, n);
if (part('rag')) for (const [name, w, y0, spots] of [['box world', 0, 0, [[0, 0], [-4, 2.4], [2, 3], [1, -5.4], [3.9, 8]]], ['real level', 1, 0, null]]) {
  P.clear(); P.do(0 * P.add(), T.WORLD, w); const R = mulberry(99); let g = [0, 0, 0], js = 0, n = 0; const at = spots ?? (() => { const l = []; for (let k = 0; k < 4000 && l.length < 8; k++) { const x = (R() - .5) * 30, z = (R() - .5) * 60, h = real.groundHeight(x, z, 3); if (h !== null && h > -.5 && h < 1.5 && !real.collideSphere([x, h + 1, z], .4)) l.push([x, z, h]); } return l; })();
  at.forEach(([x, z, h], k) => { const i = drop(R, x, (h ?? y0) + .02, z, k); g[0] = Math.max(g[0], ragGap(i)); for (let s = 0; s < 20; s++) { P.do(i, T.STEP, K1, 1); if (s === 0) g[1] = Math.max(g[1], ragGap(i, 98)); } g[2] = Math.max(g[2], ragGap(i, 98)); n++; });
  check('ragdoll first steps, ' + name, g[0] < 2e-3 && g[1] < 2e-4 && g[2] < .02, `${n} falls: start (with velocities) ${g[0].toExponential(1)}, places after 1 step ${g[1].toExponential(1)}, after 20 ${g[2].toExponential(1)}`); }
if (part('rag')) { // onto a sleeper, a severed piece, water-less pin of the owner: support + upright
  P.clear(); P.do(P.add(), T.WORLD, 0); const R = mulberry(5), a = drop(R, 0, .02, 0, 0, 0); P.do(a, T.SLEEPER); const b = drop(R, .1, .9, .1, 1); let g = 0; for (let s = 0; s < 15; s++) P.do(b, T.STEP, K1, 1); g = ragGap(b, 98); P.do(b, T.NOSLEEP); check('falling on a sleeper', g < .02, `after 15 steps ${g.toExponential(1)}`);
  const c = drop(R, -1, .02, 1, 2); P.do(c, T.SUP, .8, 60); for (let s = 0; s < 15; s++) P.do(c, T.STEP, K1, .6); check('support and upright', ragGap(c, 98) < .02, `after 15 steps ${ragGap(c, 98).toExponential(1)}`);
  P.do(c, T.CUT, 0x60); P.do(c, T.PIECE, 5); const p = P.js.length - 1; P.do(p, T.CUT, 0); const e0 = gap(P.pose(c)); P.do(p, T.RAG, 0, 0x60); for (let s = 0; s < 10; s++) P.do(p, T.STEP, K1, .7); const e1 = gap(P.pose(p)); check('severed arm', e0 < .02 && e1 < .02, `body ${e0.toExponential(1)}, piece after 10 steps ${e1.toExponential(1)}`); }
if (part('rag')) { // fall 12 steps, then get up again from where it lies
  P.clear(); P.do(P.add(), T.WORLD, 0); const i = drop(mulberry(8), 0, .02, 0, 0, 20); for (let s = 0; s < 12; s++) P.do(i, T.STEP, K1, 1); const b = P.js[i], e0 = gap(P.pose(i)); P.do(i, T.ROOT, b.rag.P[0], 0, b.rag.P[2], 1.1); const e1 = gap(P.pose(i)); P.do(i, T.FREEZE, .38); P.do(i, T.PLAY, id('idle_1'), 0); P.do(i, T.ACT, id('getup_back'), 1.31, .001, .35, 0); let w = 0; for (let s = 0; s < 150; s++) { P.do(i, T.A, K1, 1, 0, 0, 1); w = Math.max(w, gap(P.pose(i))); }
  check('ragdoll to skeleton, new root, getting up', w < .02, `skeleton ${e0.toExponential(1)}, new root ${e1.toExponential(1)}, 150 steps after ${w.toExponential(1)}`); }

// ── the invariants of src/zombies/check.ts on the real body: 60 falls each ──
if (part('inv')) { const runs = 60, S = [0, 1].map(() => ({ bad: 0, err: 0, late: 0, wild: 0, slept: 0, t: [], steps: 0 })); P.clear(); P.do(P.add(), T.WORLD, 0); const R = mulberry(7);
  for (let k = 0; k < runs; k++) { const i = drop(R, R() * 6 - 1, .02 + k % 3 * .5, R() * 6 - 4, k, [60, 25, 60, 300][k % 4]), live = [true, true], wild = [0, 0]; const r = P.js[i].rag; let tone = k % 2 ? .4 : 0;
    for (let s = 0; s < 480 && (live[0] || live[1]); s++) { tone *= .95; const a = [T.STEP, K1, 1]; if (live[0]) { P.j(i, a); r.tone.fill(tone); } if (live[1]) { P.b(i, a); P.b(i, [T.TONE, tone]); }
      const [ja, ba] = P.rag(i); [ja, ba].forEach((v, m) => { if (!live[m]) return; const q = S[m], [e, me, sl] = v.slice(182); q.steps++; if (s > 3) q.err = Math.max(q.err, me); if (v.slice(0, 182).some(x => !Number.isFinite(x)) || Math.max(...v.slice(0, 42)) > 40) { q.bad++; live[m] = false; } if (sl) { q.slept++; q.t.push(s / 60); live[m] = false; } else if (s > 240) { q.late = Math.max(q.late, e); if (e > .5 && !wild[m]) { wild[m] = 1; q.wild++; } } }); } }
  const say = q => { q.t.sort((a, b) => a - b); return `bad ${q.bad}, joint error ${(q.err * 100).toFixed(2)} %, slept ${q.slept}, median ${q.t[q.t.length >> 1]?.toFixed(2)} s, last ${q.t.at(-1)?.toFixed(2)} s, above 0.5 J after 4 s ${q.wild} (most ${q.late.toFixed(1)} J)`; };
  console.log('       TypeScript: ' + say(S[0])); check('ragdoll invariants, ' + runs + ' falls', !S[1].bad && S[1].err <= Math.max(.02, S[0].err * 1.15) && Math.abs(S[1].slept - S[0].slept) <= 3 && Math.abs(S[1].wild - S[0].wild) <= 6 /* the largest energy is one body rolling into the trench late: chaotic; 600 falls gave 88 and 91 above 0.5 J */, say(S[1])); }

// ── gibs ── (1/61 s: at 1/60 the 0.05 s mist timer ends exactly on a step, and f32 and f64 land on different sides of it)
import { Gibs } from '../../../src/zombies/gibs.ts';
if (part('rag')) for (const [name, world, at, limit] of [['box world', 0, [0, 1.4, 0, -9, 1, 8], 120], ['real level', 1, null, 120]]) { P.clear(); P.do(P.add(), T.WORLD, world); let o = at; if (!o) { const R = mulberry(4); o = []; while (o.length < 6) { const x = (R() - .5) * 30, z = (R() - .5) * 60, h = real.groundHeight(x, z, 3); if (h !== null && h > -.5 && h < 1 && !real.collideSphere([x, h + 1.3, z], .8)) o.push(x, h + 1.3, z); } }
  const line = []; let ok = true; for (const steps of [0, 10, 40, limit]) { let fx = [], gone = 0; const lump = (scale, e) => ({ scale, model: { min: [0, 0, 0], max: [e, 0, 0] } }), eng = { addInstance: () => ({ transform: new Float32Array(16), touch() { } }), removeInstance: () => gone++, spawnDecal: d => fx.push(d.kind === 'blood_splat' ? 2 : 3, ...d.pos, ...d.normal, d.size, d.rot), emit: (_, p) => fx.push(5, ...p) };
    const g = new Gibs({ rng: mulberry(12), engine: eng, physics: world ? real : box, events: { emit: (_, e) => fx.push(4, ...e.pos) } }, [lump(1, .12), lump(.8, .2), lump(1.5, .03)]); g.burst(o.slice(0, 3), [.3, .4, -.8], 30, 5); g.burst(o.slice(3), [0, 1, 0], 25, 3, .4, 1.3); for (let s = 0; s < steps; s++) g.update(1 / 61);
    const a = [...g.list.flatMap(b => [...b.p, ...b.v, ...b.q, b.r, b.s, b.hits, +b.rest]), ...fx], d = [...read((p, n) => arr(o, (q, m) => X.pz_gibs(P.h, 12, steps, q, m, p, n)))]; let off = 0, w = 0; for (let k = 0; k < 48; k++) { const e = gap([a, d], k * 14, k * 14 + 14); if (e > .01) off++; else w = Math.max(w, e); }
    line.push(`${steps}: worst ${w.toExponential(1)}, ${off} of 48 apart, effects ${fx.length} ${d.length - 672}`); if (g.list.length !== 48 || gone !== 7 || (steps <= 40 ? off || a.length !== d.length || gap([a, d], 672) > .01 : off > 6)) ok = false; } check('gibs, ' + name, ok, line.join(' | ')); }

// ── speed and allocations ──
if (part('perf')) { const time = (f, n) => { for (let i = 0; i < 3; i++) f(n); let t = 1e9; for (let i = 0; i < 5; i++) { const a = performance.now(); f(n); t = Math.min(t, performance.now() - a); } return t / n; };
  const both = (name, cmds, n) => { const list = cmds.flatMap(([i, ...a]) => [i, a.length, ...a]), al = X.pz_allocs(); const tb = time(k => arr(list, (p, m) => X.pz_batch(P.h, p, m, k)), n), da = Number(X.pz_allocs() - al), tj = time(k => { for (let s = 0; s < k; s++) for (const [i, ...a] of cmds) P.j(i, a); }, n); console.log(`       ${name}: js ${(tj * 1000).toFixed(0)} µs, blood ${(tb * 1000).toFixed(0)} µs, ${(tj / tb).toFixed(2)} x`); return { da, tj, tb }; };
  P.clear(); P.do(P.add(), T.WORLD, 0); P.clear(); const R = mulberry(3); for (let k = 0; k < 24; k++) { const i = P.add(); P.do(i, T.WHO, k * 77, 1, 1); P.do(i, T.AT, k * .3, 0, 0, k); P.do(i, T.PLAY, id(walkers[k % 3]), 0); P.do(i, T.RATE, 1, R()); P.do(i, T.LOOK, 1, 0, 1.6, 5); P.do(i, T.REACH, .8, 0, 1.4, 5); }
  const all = [...Array(24).keys()], res = [both('24 walking bodies', all.map(i => [i, T.A, K1, 1, 0, 0, 1]), 100)];
  // falls that never sleep: a fresh start and a push every 45 steps
  const falls = [0, 1, 2, 3, 4, 5]; for (const w of [0, 1]) { P.do(0, T.WORLD, w); const c = []; for (const i of falls) { c.push([i, T.AT, i * 1.3 - 4, .02, w ? 6 : 0, i], [i, T.A, K1, 0, 0, 0, 1], [i, T.RAG, 1, 0x3fff], [i, T.HIT, 2, 40, 20, 10, i * 1.3 - 4, 1.3, w ? 6 : 0]); for (let s = 0; s < 45; s++) c.push([i, T.STEP, K1, 1]); } const r = both(`270 ragdoll steps, ${w ? 'real level' : 'box world'}`, c, 3); res.push(r); console.log(`         per ragdoll step: js ${(r.tj / 270 * 1000).toFixed(1)} µs, blood ${(r.tb / 270 * 1000).toFixed(1)} µs`); }
  check('no heap allocation per frame', res.every(r => r.da < 40), 'allocations in 800, 24, 24 rounds: ' + res.map(r => r.da).join(' ')); }
