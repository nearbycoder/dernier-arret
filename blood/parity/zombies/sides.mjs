// The TypeScript horde and the Blood one behind the same handful of calls, on the same world, with the same dice (24 bits) and the same clock (a power of two, exact in f32 and f64).
import { asset, buf, load } from '../../tools/wasm.mjs'; import { test } from '../../web/host.js'; import { parseGlb } from '../../../src/engine/gltf.ts'; import { mulberry } from '../../../src/engine/math.ts';
import { buildPhysics, soupFromGlb } from '../../../src/physics/index.ts'; import { buildNav, navFromPhysics, parseNav } from '../../../src/physics/nav.ts'; import { createZombieSystem } from '../../../src/zombies/system.ts'; import { TEST_BOXES } from '../../../src/zombies/stub.ts'; import { qrot } from '../../../src/zombies/m.ts';
export const DT = 1 / 64, KINDS = ['walker', 'runner', 'brute', 'crawler', 'screamer', 'burning'], ZONES = ['head', 'neck', 'torso', 'gut', 'arm_l', 'arm_r', 'leg_l', 'leg_r'], WEAPONS = ['pistol', 'shotgun', 'smg', 'rifle', 'grenade', 'fire', 'melee', 'env'], HOW = ['tunnel', 'corridor', 'climb', 'window', 'floor', 'train'];
export const STATES = ['spawn', 'move', 'attack', 'stagger', 'down', 'getup', 'link', 'scream', 'fall', 'dead'], VOICES = ['idle', 'aggro', 'attack', 'hurt', 'death', 'scream'], ROW = ['id', 'st', 'hp', 'x', 'y', 'z', 'yaw', 'phase', 'sp', 'poise', 'dist', 'act', 'base', 'tier', 'crawl', 'cut', 'headless', 'mode', 'hx', 'hy', 'hz', 'bleed', 'scale', 'voiceT', 'ndist', 'asleep', 'sink', 'dur', 'bd', 'jaw'];
const Z = '/assets/zombies/', cache = new Map(), model = async u => { let m = cache.get(u); if (!m) cache.set(u, (m = parseGlb(buf(asset(u)), 'http://localhost' + u))); return m; }, sum = s => { let n = 0; for (const c of s) n += c.charCodeAt(0); return n; }, pascal = s => s.split('_').map(w => w[0].toUpperCase() + w.slice(1)).join('');
export const level = JSON.parse(asset('/assets/level/level.json').toString());

// ── worlds ──
const boxTris = () => { const t = []; for (const { min: a, max: b } of TEST_BOXES) { const q = (o, u, v) => { const p = [o, o.map((x, i) => x + u[i]), o.map((x, i) => x + u[i] + v[i]), o.map((x, i) => x + v[i])]; for (const i of [0, 1, 2, 0, 2, 3]) t.push(...p[i]); }, d = b.map((x, i) => x - a[i]), X = [d[0], 0, 0], Y = [0, d[1], 0], W = [0, 0, d[2]];
  q([a[0], b[1], a[2]], W, X); q(a, X, W); q([a[0], a[1], b[2]], X, Y); q([b[0], a[1], a[2]], [-d[0], 0, 0], Y); q([b[0], a[1], b[2]], [0, 0, -d[2]], Y); q(a, W, Y); } return Float32Array.from(t); };
const B = [-18, 18, -5.7, 18, 3.9, -1.3], SEEDS = [0, 0, 5, 8, -1.15, 0], tris = boxTris();
export const worlds = { box: () => { const phys = buildPhysics({ tris, surf: new Uint8Array(tris.length / 9) }); return { physics: phys, nav: buildNav(navFromPhysics(phys, { x0: B[0], x1: B[1], z0: B[2], z1: B[3], top: B[4], bottom: B[5] }, [[0, 0, 5], [8, -1.15, 0]], .25)), level: { water: [] } }; },
  level: () => ({ physics: buildPhysics(soupFromGlb(buf(asset('/assets/level/collision.glb')))), nav: buildNav(parseNav(JSON.parse(asset('/assets/level/nav.json').toString()), buf(asset('/assets/level/nav.bin')))), level }) };

// ── TypeScript ──
export class Ts {
  name = 'js'; ev = []; fx = [];
  static async make(world, seed) { const s = new Ts(), w = worlds[world](); s.w = w; await s.reset(seed); return s; }
  async reset(seed, keep) {
    const S = this, R = mulberry(seed), live = () => ({ remove() { this.gone = true; } }); S.ev = []; S.fx = []; S.inst = new Set(); S.emitters = []; S.lamps = [];
    const engine = { camera: { pos: [0, 1.6, 6], quat: [0, 0, 0, 1], fovY: 1 }, loadModel: model, addInstance: (m, o = {}) => { const i = { model: m, transform: new Float32Array(16), touch() {}, pose: null, visible: true, tint: [1, 1, 1, 0], wounds: null, bloodiness: 0, dissolve: 0, ...o }; S.inst.add(i); return i; }, removeInstance: i => S.inst.delete(i), addLight: d => { const l = { desc: d, gain: 1, ...live() }; S.lamps.push(l); return l; }, addEmitter: (_, p) => { const e = { pos: p, dir: [0, 1, 0], gain: 1, ...live() }; S.emitters.push(e); return e; },
      emit: (n, p, o = {}) => S.fx.push(1, sum(pascal(n)), o.scale ?? 1, ...p), spawnDecal: d => S.fx.push(2, sum(d.kind), Array.isArray(d.size) ? d.size[0] : d.size, ...d.pos) };
    const emit = (k, e) => { const p = e.pos ?? [0, 0, 0], z = ZONES.indexOf(e.zone), r = { zombieHit: () => [1, e.id, z, +e.killed, e.damage], zombieKill: () => [2, e.id, z, e.dismember ? ZONES.indexOf(e.dismember) : -1, +!!e.airborne], zombieVoice: () => [3, e.id, VOICES.indexOf(e.voice), 0, 0], zombieStep: () => [4, e.id, 0, +!!e.heavy, 0], bodyFall: () => [5, 0, 0, 0, e.speed] }[k]?.(); if (r) S.ev.push(...r, ...p); };
    S.rng = () => Math.floor(R() * 16777216) / 16777216; const ctx = S.ctx = { engine, ...S.w, events: { on() {}, emit }, player: { pos: [0, 0, 5], vel: [0, 0, 0], yaw: 0, pitch: 0, eye: [0, 1.62, 5], hp: 100, maxHp: 100, alive: true }, settings: { gore: true }, rng: () => S.rng(), time: { t: 0, dt: 0 }, phase: 'playing', hurtPlayer: (d, dir, from) => S.ev.push(6, from ?? -1, 0, 0, d, ...dir) };
    S.z = createZombieSystem(); await S.z.init(ctx); S.clips = [...S.z.debug.assets.clips.all.values()]; }
  get zs() { return this.z.debug.zs; }
  player(x, y, z, go) { const p = this.ctx.player; p.pos = [x, y, z]; p.eye = [x, Math.fround(y + 1.62), z]; if (go) this.w.nav.setTarget(p.pos); }
  spawn(k, p) { return this.z.spawn(KINDS[k], p.map(Math.fround)); }
  spawnAt(k, p, yaw, how) { return this.z.spawn(KINDS[k], { id: 'x', pos: p.map(Math.fround), yaw: Math.fround(yaw), kind: HOW[how], zone: '' }); }
  step(dt = DT) { this.z.update(dt); }
  poise(i, v) { this.zs[i].poise = v; }
  aim(i, zone) { const b = this.zs[i].body, cs = b.rig.caps.filter(c => c.zone === ZONES[zone]), c = cs[Math.floor(cs.length / 3)], a = new Float32Array(3), w = new Float32Array(3), f = p => { qrot(a, 0, b.GQ, c.node * 4, p[0], p[1], p[2]); b.toWorld(b.GP[c.node * 3] + a[0], b.GP[c.node * 3 + 1] + a[1], b.GP[c.node * 3 + 2] + a[2], w); return [...w]; }, p = f(c.a), q = f(c.b); return p.map((x, k) => (x + q[k]) / 2); }
  ray(o, d, max) { const h = this.z.raycast(o, d, max); return h && { raw: h, id: h.zombie, zone: ZONES.indexOf(h.zone), node: h.node, dist: h.dist, pos: h.pos, normal: h.normal }; }
  rayAll(o, d, max) { return this.z.raycastAll(o, d, max).flatMap(h => [h.zombie, ZONES.indexOf(h.zone), h.dist]); }
  damage(h, d, dmg, dist, w) { const r = this.z.damage({ hit: h.raw, damage: dmg, dir: d, impulse: 3, weapon: WEAPONS[w], distance: dist }); return { killed: r.killed, dealt: r.dealt }; }
  explode(p, r, d) { return this.z.explode(p, r, d); }
  clear() { this.z.clear(); }
  remove(id) { this.z.remove(id); }
  gore(on) { this.ctx.settings.gore = on; }
  state() { const ix = c => c ? this.clips.indexOf(c) : -1, v = new Float32Array(3), bodies = this.z.debug.assets.bodies; return this.zs.map(z => { const b = z.body; b.node(b.rig.roleNode.head, v); return [z.id, STATES.indexOf(z.st), z.hp, b.x, b.y, b.z, b.yaw, b.phase, z.sp, z.poise, z.dist, ix(b.act), ix(b.base), z.tier, +z.crawl, b.cut, +z.headless, z.mode, ...v, z.bleed, b.scale, z.voiceT, z.ndist, +!!b.rag?.asleep, z.sink, z.dur, bodies.indexOf(z.bd), b.jaw]; }); }
  events() { const r = this.ev; this.ev = []; return r; }
  effects() { const r = this.fx; this.fx = []; return r; }
  count() { let w = 0, bad = 0; for (const i of this.inst) { if (i.wounds) for (let k = 3; k < i.wounds.length; k += 4) if (i.wounds[k] > 0 && i.wounds[k - 1] === i.wounds[k - 1]) w++; if (i.pose) for (const x of i.pose) if (!Number.isFinite(x)) bad++; } return [this.inst.size, this.emitters.filter(e => !e.gone).length, this.lamps.filter(e => !e.gone).length, this.z.debug.pieces.length, this.z.debug.gibs.list?.length ?? 0, w, this.z.positions().length, bad]; }
}

// ── Blood ──
{ const old = test.env.js_state; test.env.js_state = h => test.H[h]?.BYTES_PER_ELEMENT ? 1 : test.H[h] && !Object.keys(test.H[h]).length ? 2 : old(h); } // files of tools/wasm.mjs have no state of their own
const wasm = await load(process.argv[2]), { X, give, take } = wasm, F = a => Float32Array.from(a), bytes = u => new Uint8Array(buf(asset(u)));
const read = f => { const n = f(0, 0); return n ? [...take(n, f, Float64Array)] : []; };
export class Blood {
  name = 'blood'; static h = 0; static world = '';
  static async make(world, seed) {
    if (!Blood.h) { const h = Blood.h = X.pw_new(), t = performance.now(), n = give(bytes(Z + 'bodies.json'), (a, b) => give(bytes(Z + 'clips.json'), (c, d) => give(bytes(Z + 'gore.json'), (e, f) => X.pw_plan(h, a, b, c, d, e, f)))), files = []; let len = 0;
      for (let i = 0; i < n; i++) { const u = take(200, (p, k) => { len = X.pw_url(h, i, p, k); }, Uint8Array); files.push(new TextDecoder().decode(u.subarray(0, len))); } Blood.files = files; for (const u of files) give(bytes(u), (p, k) => X.pw_file(h, p, k)); const t1 = performance.now(); let steps = 0, worst = 0, r = 0; do { const a = performance.now(); r = X.pw_build(h); worst = Math.max(worst, performance.now() - a); steps++; } while (r === 0 && steps < 999); Blood.info = `${n} files parsed in ${(t1 - t).toFixed(0)} ms, built in ${steps} steps, ${(performance.now() - t1).toFixed(0)} ms, longest ${worst.toFixed(1)} ms`; if (r !== 1) throw new Error('assets: ' + r); }
    const s = new Blood(); await s.setWorld(world); await s.reset(seed); return s; }
  /** Zombies.load with its own fetches; the engine has the files named in `have` */
  static loading(have) { const h = X.pw_new(), enc = new TextEncoder(); for (const u of [...Blood.files, Z + 'placeholder.glb']) give(enc.encode(u), (a, b) => give(have.includes(u) ? bytes(u) : new Uint8Array(0), (c, d) => X.pw_slot(h, a, b, c, d))); let r = 0, n = 0; while (r === 0 && n++ < 400) r = X.pw_load(h); return { r, n, a: [...take(4, (p, k) => X.pw_assets(h, p, k), Float64Array)] }; }
  async setWorld(world) { if (Blood.world === world) return; Blood.world = world; if (world === 'box') give(tris, (a, b) => give(Float64Array.from(B), (c, d) => give(F(SEEDS), (e, f) => X.pw_soup(Blood.h, a, b, c, d, e, f)))); else { const L = '/assets/level/'; give(bytes(L + 'collision.glb'), (a, b) => give(bytes(L + 'nav.json'), (c, d) => give(bytes(L + 'nav.bin'), (e, f) => give(bytes(L + 'level.json'), (g, i) => X.pw_world(Blood.h, a, b, c, d, e, f, g, i))))); } }
  async reset(seed) { X.pw_reset(Blood.h, seed); this.player(0, 0, 5); }
  rng = () => X.pw_rng(Blood.h);
  player(x, y, z, go) { X.pw_player(Blood.h, x, y, z, +!!go); }
  spawn(k, p) { return X.pw_spawn(Blood.h, k, ...p); }
  spawnAt(k, p, yaw, how) { return X.pw_spawn_at(Blood.h, k, ...p, yaw, how); }
  step(dt = DT) { this.allocs = X.pw_step(Blood.h, dt); }
  poise(i, v) { X.pw_poise(Blood.h, i, v); }
  aim(i, zone) { return [...take(3, (p, n) => X.pw_aim(Blood.h, i, zone, p, n))]; }
  ray(o, d, max) { const r = give(F([...o, ...d, max]), (p, n) => take(11, (q, m) => X.pw_ray(Blood.h, p, n, q, m))); return r[0] ? { raw: r, id: r[1], zone: r[2], node: r[3], dist: r[4], pos: [...r.subarray(5, 8)], normal: [...r.subarray(8, 11)] } : null; }
  rayAll(o, d, max) { return give(F([...o, ...d, max]), (p, n) => read((q, m) => X.pw_ray_all(Blood.h, p, n, q, m))); }
  damage(h, d, dmg, dist, w) { const r = give(h.raw, (a, b) => give(F([...d, dmg, dist]), (p, n) => X.pw_damage(Blood.h, a, b, p, n, w))); return { killed: r >= 1e6, dealt: r >= 1e6 ? r - 1e6 : r }; }
  explode(p, r, d) { return X.pw_explode(Blood.h, ...p, r, d); }
  clear() { X.pw_clear(Blood.h); }
  remove(id) { X.pw_remove(Blood.h, id); }
  gore(on) { X.pw_gore(Blood.h, +on); }
  state() { const v = read((p, n) => X.pw_state(Blood.h, p, n)), k = X.pw_row(), out = []; for (let i = 0; i < v.length; i += k) out.push(v.slice(i, i + k)); return out; }
  events() { return read((p, n) => X.pw_events(Blood.h, p, n)); }
  effects() { return read((p, n) => X.pw_fx(Blood.h, p, n)); }
  count() { return [...take(8, (p, n) => X.pw_count(Blood.h, p, n), Float64Array)]; }
}

/** a blow that is no ray (nuke): torso, no node: -1 there, 0 here */
export const smite = (s, i, damage) => { const r = s.state()[i], pos = [r[3], r[4] + 1.1, r[5]], d = norm([r[3] - .5, .4, r[5] - 5]); return s.damage(s.name === 'js' ? { raw: { zombie: r[0], zone: 'torso', pos, normal: d.map(x => -x), dist: 0, node: -1 } } : { raw: F([1, r[0], 2, 0, 0, ...pos, ...d.map(x => -x)]) }, d, damage, 0, 7); };
/** sandbox.ts `shoot`: one trigger pull at a zone of the i-th infected */
const norm = d => { const l = Math.hypot(...d); return d.map(x => x / l); }, DMG = [36, 17, 25, 46, 0, 0, 75, 0];
export function shoot(s, i, zone, w, { from, damage, off = [0, 0, 0], at } = {}) { const p = (at ?? s.aim(i, zone)).map((x, k) => x + off[k]), o = from ?? s.eye ?? [0, 1.62, 5], d = norm(p.map((x, k) => x - o[k])), n = w === 1 ? 9 : 1; let r = null;
  for (let k = 0; k < n; k++) { const sp = n > 1 ? .035 : 0, dd = norm(d.map(x => x + (s.rng() - .5) * sp * 2)), h = s.ray(o, dd, 60); if (h) { const x = s.damage(h, dd, damage ?? DMG[w], h.dist, w); if (!r || x.killed) r = { ...x, zone: h.zone }; } } return r; }
