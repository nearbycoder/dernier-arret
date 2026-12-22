import { assetFetch } from '../assets.ts';
import type { GameContext, LightHandle, ModelInstance, Quat, SurfaceKind, Vec3, WeaponId, WeaponSystem, ZombieRayHit } from '../contracts.ts';
import type { GltfModel } from '../engine/gltf.ts';
import { clamp, damp, DEG, lerp, m4, quat, smooth, v3 } from '../engine/math.ts';
import { Bodycam } from './bodycam.ts';
import { CasingPool, stepBit, type Bit } from './rigid.ts';
import { fbm, Spring } from './springs.ts';
import { DEFS, MOTION } from './tunables.ts';
import { ViewModel, type WeaponMeta } from './viewmodel.ts';
const IDS: WeaponId[] = ['pistol', 'shotgun', 'smg', 'rifle'], BASE = '/assets/weapons/';
type State = 'ready' | 'reload' | 'shell' | 'pump' | 'hide' | 'draw' | 'melee' | 'throw' | 'check';
interface Slot { mag: number; reserve: number; chambered: boolean; seen: boolean; heat: number; }
/** metres of the whole decal image; the crater itself fills about a third of it (docs/DECALS.md) */
const DECAL_SIZE: Record<string, number> = { bullet_tile: 0.28, bullet_concrete: 0.2, bullet_wood: 0.16, bullet_metal: 0.12, bullet_glass: 0.42 };
const DECAL: Partial<Record<SurfaceKind, string>> = { concrete: 'bullet_concrete', tile: 'bullet_tile', metal: 'bullet_metal', glass: 'bullet_glass', wood: 'bullet_wood', plastic: 'bullet_metal', dirt: 'bullet_concrete', cloth: 'bullet_wood' };
const FX: Record<SurfaceKind, string> = { concrete: 'impact_concrete', tile: 'impact_tile', metal: 'impact_metal', glass: 'impact_glass', wood: 'impact_wood', water: 'impact_water', dirt: 'impact_dirt', cloth: 'impact_wood', plastic: 'impact_concrete', flesh: 'blood_spray' };
export interface WeaponDebug { defs: typeof DEFS; motion: typeof MOTION; vm: () => ViewModel | undefined; cam: () => Bodycam; state: () => string; force: (clip: string) => void; slot: (w: WeaponId) => Slot; /** loose objects: casings, magazines */ bits: () => Bit[]; }

export function createWeaponSystem(): WeaponSystem & { debug: WeaponDebug } {
  let ctx!: GameContext, body!: Bodycam, casings!: CasingPool; const vms = {} as Record<WeaponId, ViewModel>, slots = {} as Record<WeaponId, Slot>;
  let state: State = 'draw', stateT = 0, next: WeaponId | null = null, cool = 0, bloom = 0, shotsInRow = 0, lastShot = 9, semiQueue = 0, wantStop = false, needPump = false, dead = false, deadT = 0, meleeHit = false, loadedWas = false, checkT = 0, idleT = 0, active = false;
  let light: LightHandle | null = null, fill: LightHandle | null = null, flash: LightHandle | null = null, flashT = 9, recoilAim: [number, number] = [0, 0], recoilWant: [number, number] = [0, 0], pend: [number, number] = [0, 0], smokeT = 0, lightOn = 1;
  let grenadeModel: GltfModel | null = null, handGrenade: ModelInstance | null = null, thrown = false; const nades: (Bit & { fuse: number })[] = []; let dropped: Bit | null = null, droppedOf: WeaponId | null = null;
  const rP = new Spring(20, 0.6), rY = new Spring(20, 0.6), rR = new Spring(16, 0.6), rB = new Spring(24, 0.62), rU = new Spring(22, 0.6), cyc = { t: 9, dur: 0.07 }; const root = m4.create(), D = m4.create();
  const def = () => DEFS[s.current], vm = () => vms[s.current], slot = () => slots[s.current];
  const fresh = (w: WeaponId): Slot => ({ mag: DEFS[w].mag, reserve: DEFS[w].reserve, chambered: true, seen: false, heat: 0 });
  const go = (st: State) => { state = st; stateT = 0; };
  const emitReload = (stage: 'start' | 'magOut' | 'magIn' | 'bolt' | 'shellIn' | 'pump' | 'end') => ctx.events.emit('reload', { weapon: s.current, stage, pos: world(vm(), stage === 'magOut' || stage === 'magIn' ? 'mag' : 'gun') });
  const world = (v: ViewModel, n: string, p: Vec3 = [0, 0, 0]): Vec3 => m4.point(root, v.point(n, p));

  // ───────── actions
  const canAct = () => state === 'ready' || state === 'check';
  function startReload() { const w = s.current, d = def(), sl = slot(), v = vm(); if (!canAct()) return; if (sl.mag >= d.mag) { if (state === 'ready' && lastShot > 0.6) check(); return; } /* never swap a magazine for one round */ if (sl.reserve <= 0 && !s.mods.infiniteAmmo) return;
    const rate = s.mods.reloadSpeed || 1; semiQueue = 0; emitReload('start'); wantStop = false;
    if (w === 'shotgun') { loadedWas = sl.mag > 0; go('shell'); v.play('shell_start', 1.25 * rate); } else { go('reload'); v.play(sl.mag > 0 ? 'reload_tac' : 'reload_full', rate, 0.1); } }
  function check() { go('check'); const v = vm(); if (v.has('check')) v.play('check', 1, 0.12); else checkT = 1.15; }
  const take = (n: number) => { const sl = slot(); if (s.mods.infiniteAmmo) return n; const k = Math.min(n, sl.reserve); sl.reserve -= k; return k; };
  /** the spent magazine leaves the hand/well and becomes a real object: falls, clatters, stays on the floor (last three) */
  const mags: Bit[] = []; let magN = 0;
  function dropMag() { const v = vm(), M = v.magOnly(), g = v.meta.mag; if (!M || !g) return; const w = s.current, W = m4.mul(root, M.frame), r = ctx.rng, old = mags.length >= 3 ? mags[magN++ % 3] : null; if (old) ctx.engine.removeInstance(old.i); const i = ctx.engine.addInstance(v.model, { layer: 'world', castShadow: false }); i.pose = M.pose; const down = w === 'pistol' ? -1.6 : -0.7;
    const b: Bit = { i, p: [W[12], W[13], W[14]], q: m4.toQuat(W), v: v3.add(quat.rot(m4.toQuat(root), [-0.25 - r() * 0.2, 0, 0.1]), v3.add([0, down, 0], v3.mul(ctx.player.vel, 0.8))), w: [(r() - 0.5) * 5, (r() - 0.5) * 3, (r() - 0.5) * 5], r: g.r, half: g.half, e: 0.24, mu: 0.5, alive: true, rest: 0, bounces: 0, age: 0, wid: w, onHit: (surface, sp, x) => { if (x.bounces < 4 && sp > 0.6) ctx.events.emit('casing', { pos: [...x.p], surface, weapon: 'shotgun' }); } }; if (old) mags[mags.indexOf(old)] = b; else mags.push(b); m4.fromTRS(b.p, b.q, 1, i.transform); i.touch(); }
  function onClipEvent(name: string, clip: string) {
    const d = def(), sl = slot(), wt = d.weight; body.effort(name, wt);
    if (name === 'magOut') { emitReload('magOut'); if (sl.mag > 1 || (sl.mag === 1 && !d.chamber)) { const keep = d.chamber ? 1 : 0; if (!s.mods.infiniteAmmo) sl.reserve = Math.min(d.maxReserve, sl.reserve + sl.mag - keep); sl.mag = keep; } }
    else if (name === 'magDrop') dropMag();
    else if (name === 'magIn') { emitReload('magIn'); const target = d.mag + (clip === 'reload_tac' && sl.mag > 0 ? 1 : 0); sl.mag += take(target - sl.mag); }
    else if (name === 'bolt') { emitReload('bolt'); sl.chambered = true; }
    else if (name === 'shellIn') { emitReload('shellIn'); sl.mag += take(1); }
    else if (name === 'pump') { emitReload('pump'); if (needPump) { eject(); needPump = false; } }
    else if (name === 'checkOpen') emitReload('bolt'); }
  function onClipEnd(clip: string) {
    const v = vm(), d = def(), sl = slot(), rate = s.mods.reloadSpeed || 1;
    if (clip === 'reload_tac' || clip === 'reload_full') { emitReload('end'); v.play('idle', 1, 0.12); go('ready'); }
    else if (clip === 'shell_start' || clip === 'shell_loop') { const more = sl.mag < d.mag && (sl.reserve > 0 || s.mods.infiniteAmmo); if (more && !(wantStop && sl.mag > 0)) v.play('shell_loop', 1.42 * rate, 0.03, clip === 'shell_loop' ? 0.03 : 0); else v.play('shell_end', 1.3 * rate, 0.05); }
    else if (clip === 'shell_end') { emitReload('end'); if (!loadedWas) { needPump = false; v.play('pump', 1.12, 0.08); go('pump'); } else { v.play('idle', 1, 0.1); go('ready'); } }
    else if (clip === 'pump') { v.play('idle', 1, 0.1); go('ready'); }
    else if (clip === 'hide') { v.inst.visible = false; equip(next ?? s.current); }
    else if (clip === 'draw' || clip === 'raise' || clip === 'melee' || clip === 'check') { v.play('idle', 1, 0.14); go('ready'); } }
  function equip(w: WeaponId) { const from = s.current; if (vms[from]) vms[from].inst.visible = false; s.current = w; next = null; const v = vm(), sl = slot(); v.inst.visible = false; /* shown by the next update(), once it has been posed: its transform is still that of its last use */ for (const x of [rP, rY, rR, rB, rU]) x.set(0); shotsInRow = 0; bloom = 0; semiQueue = 0;
    needPump = false; const first = !sl.seen; sl.seen = true; v.play(first ? 'draw' : 'raise', first ? 1.05 : 1.15, 0); go('draw'); if (from !== w) ctx.events.emit('weaponSwitch', { from, to: w }); }
  function startSwitch(w: WeaponId) { if (w === s.current && !next || !s.owned.includes(w) || state === 'throw') return; next = w; /* w may be the weapon being put away: it is then simply drawn again */ if (state === 'hide') return; if (state === 'reload' || state === 'shell') emitReload('end'); go('hide'); vm().play('hide', 1.55, 0.06); }
  function startMelee() { if (state === 'melee' || state === 'hide' || state === 'throw' || state === 'draw' && stateT < 0.25) return; if (state === 'reload' || state === 'shell') emitReload('end'); go('melee'); meleeHit = false; const v = vm(); v.play('melee', v.dur('melee') / def().meleeTime, 0.09); body.cYaw.hit(-1.6); body.cPitch.hit(-0.8); }
  function startThrow() { if (s.grenades <= 0 || !(canAct() || state === 'pump')) return; go('throw'); thrown = false; vm().play('idle', 1, 0.12); }

  // ───────── ballistics
  let muzzle: Vec3 = [0, 0, 0], fireQ: Quat = quat.ident(), origin: Vec3 = [0, 0, 0];
  function shoot() {
    const w = s.current, d = def(), sl = slot(), v = vm(), rng = ctx.rng, A = ctx.player.adsT; sl.mag--; cool = 60 / (d.rpm * (s.mods.fireRate || 1)); lastShot = 0; shotsInRow++; idleT = 0;
    const cone = (lerp(d.spreadHip, d.spreadAds, A) + (d.spreadMove * ctx.player.moving + (ctx.player.grounded ? 0 : 1.2)) * (1 - A * 0.7) + bloom * (1 - A * 0.55)) * DEG; bloom = Math.min(d.bloomMax, bloom + d.bloom); const fwd = quat.rot(fireQ, [0, 0, -1]);
    for (let i = 0; i < d.pellets; i++) { const r = Math.sqrt(d.pellets > 1 ? (i + rng()) / d.pellets : rng() * rng()) * cone, a = d.pellets > 1 ? i * 2.39996 + rng() * 0.7 : rng() * Math.PI * 2; const dir = v3.norm(quat.rot(fireQ, [Math.cos(a) * Math.sin(r), Math.sin(a) * Math.sin(r), -Math.cos(r)])); trace(origin, dir, d, w, i); }
    ctx.events.emit('shot', { weapon: w, pos: [...muzzle], dir: fwd, mag: sl.mag, reserve: sl.reserve, ads: A > 0.5 });
    const e = ctx.engine; e.emit('muzzle', muzzle, { dir: fwd, scale: d.flash * (shotsInRow > 1 && d.auto ? 0.72 : 1) /* follow-up shots in a burst: less flash, less stacked smoke */, velocity: ctx.player.vel }); flashT = 0; sl.heat = Math.min(1, sl.heat + d.smoke);
    // recoil: gun rotates about the wrists, slides back into the web of the hand; aim climbs along a learnable pattern
    const k = d.kick, pat = d.pattern[(shotsInRow - 1) % d.pattern.length], br = lerp(1, 0.72, A) * (ctx.player.crouching ? 0.85 : 1), first = shotsInRow === 1 ? 1.12 : 1, j = () => (rng() - 0.5);
    for (const [sp, amp] of [[rP, k.pitch * first * (1 + j() * 0.16)], [rY, k.yaw * (pat[0] * 1.3 + j() * 1.1)], [rR, k.roll * (j() * 1.4 + 0.35)], [rU, k.up]] as [Spring, number][]) sp.hit(amp * br, d.spring.up, d.spring.z); rB.hit(k.back * (1 + j() * 0.15) * br, d.spring.push, 0.7);
    recoilWant[1] += d.climb * pat[1] * br; recoilWant[0] -= d.climb * pat[0] * 1.2 * br; body.recoil(d, lerp(1.1, 0.8, A)); cyc.t = 0; cyc.dur = w === 'pistol' ? 0.085 : clamp(cool * 0.85, 0.045, 0.085);
    if (w === 'shotgun') { needPump = true; } else eject(); void v; }
  function eject() { const d = def(), v = vm(), p = world(v, 'eject'), R = quat.mul(m4.toQuat(root), quat.ident()), r = ctx.rng, e = d.eject, vel = v3.add(quat.rot(R, [e[0] * (0.85 + r() * 0.35), e[1] * (0.8 + r() * 0.5), e[2] * (0.6 + r() * 0.8)]), ctx.player.vel); casings.eject(d.casing, s.current, p, quat.mul(R, quat.axis([1, 0, 0], (r() - 0.5) * 0.5)), vel); }
  function trace(o: Vec3, dir: Vec3, d: typeof DEFS['pistol'], w: WeaponId, pellet: number) {
    let hit = ctx.physics.raycast(o, dir, 140); const zs: ZombieRayHit[] = ctx.zombies.raycastAll(o, dir, hit?.dist ?? 140); let mul = 1, stopped = false, dist = hit?.dist ?? 90; const seen = new Set<number>();
    for (const z of zs) { if (seen.has(z.zombie)) continue; seen.add(z.zombie); const [n, f, m] = d.falloff, fall = lerp(1, m, smooth(n, f, z.dist)); ctx.zombies.damage({ hit: z, damage: d.damage * fall * mul * (s.mods.damage || 1), dir, impulse: d.impulse * mul / Math.sqrt(d.pellets), weapon: w, distance: z.dist }); mul *= d.penMul; if (seen.size > d.penetration) { stopped = true; dist = z.dist; break; } }
    if (d.pellets === 1 ? ctx.rng() < 0.22 : pellet % 4 === 0) ctx.engine.emit('tracer', v3.mad(muzzle, dir, 0.4), { dir, end: v3.mad(o, dir, dist) });
    for (let k = 0; !stopped && hit && k < 2; k++) { impact(hit, dir, w, d.pellets > 1 ? 0.62 : 1, pellet); if (hit.surface !== 'glass') break; const o2 = v3.mad(hit.pos, dir, 0.06); hit = ctx.physics.raycast(o2, dir, 60); } }
  function impact(h: { pos: Vec3; normal: Vec3; surface: SurfaceKind; dist: number }, dir: Vec3, w: WeaponId, sc: number, pellet: number) {
    const e = ctx.engine, r = ctx.rng, refl = v3.norm(v3.mad(dir, h.normal, -2 * v3.dot(dir, h.normal))), graze = 1 - Math.abs(v3.dot(dir, h.normal)); e.emit(FX[h.surface] as any, h.pos, { normal: h.normal, dir: refl, scale: sc });
    const dk = DECAL[h.surface]; if (dk) e.spawnDecal({ kind: dk, pos: h.pos, normal: h.normal, size: (DECAL_SIZE[dk] ?? 0.2) * (w === 'rifle' ? 1.15 : w === 'shotgun' ? 0.7 : 0.95) * (0.88 + r() * 0.26), rot: r() * 6.28 });
    const hard = h.surface === 'metal' ? 0.85 : h.surface === 'tile' || h.surface === 'concrete' ? 0.22 : 0; if (r() < hard * (0.35 + graze) * (sc < 1 ? 0.5 : 1)) { e.emit('sparks_burst', h.pos, { normal: h.normal, dir: refl, scale: 0.5 + graze * 0.6, count: h.surface === 'metal' ? 14 : 6 }); if (graze > 0.6 && r() < 0.6) { const rd = v3.norm(v3.add(refl, [(r() - 0.5) * 0.3, (r() - 0.5) * 0.3, (r() - 0.5) * 0.3])); e.emit('tracer', h.pos, { dir: rd, end: v3.mad(h.pos, rd, ctx.physics.raycast(v3.mad(h.pos, h.normal, 0.02), rd, 25)?.dist ?? 25), color: [1, 0.6, 0.25] }); } }
    if (pellet < 3) ctx.events.emit('impact', { pos: h.pos, normal: h.normal, surface: h.surface, weapon: w }); }
  function meleeStrike() { const f = quat.rot(body.camQ, [0, 0, -1]), o = ctx.player.eye, R = MOTION.melee; let best: ZombieRayHit | null = null; for (const [y, p] of [[0, 0], [0.22, 0], [-0.22, 0], [0, -0.22], [0.12, 0.15], [-0.12, 0.15], [0.4, -0.05], [-0.4, -0.05]]) { const d = v3.norm(quat.rot(body.camQ, [-Math.sin(y), Math.sin(p), -Math.cos(y)])), h = ctx.zombies.raycast(o, d, R.range + 0.35); if (h && (!best || h.dist < best.dist)) best = h; }
    const wall = best ? null : ctx.physics.raycast(o, f, R.range * 0.75); if (best) { ctx.zombies.damage({ hit: best, damage: R.damage * (s.mods.damage || 1), dir: f, impulse: R.impulse, weapon: 'melee', distance: best.dist }); } if (best || wall) { body.cPitch.hit(1.2); body.cYaw.hit(1.8); body.vibrate(0.9); body.gZ.hit(0.03); }
    ctx.events.emit('melee', { pos: best?.pos ?? wall?.pos ?? v3.mad(o, f, 1), hit: !!best }); }

  // ───────── grenade: left hand drops off the gun, comes up with the grenade, cocks and throws
  const TH = 0.86, REL = 0.52;
  function throwPose(t: number) { // camera space (m), then finger direction as pitch,yaw,roll: 0 = fingers forward, palm down, thumb right
    const K = [[0, -0.12, -0.26, -0.42, 10, 0, 40], [0.13, -0.22, -0.46, -0.22, -20, 10, 60], [0.2, -0.22, -0.44, -0.24, 10, 5, 70], [0.31, -0.17, -0.17, -0.42, 48, -12, 62], [0.36, -0.18, -0.15, -0.41, 55, -12, 55], [0.45, -0.38, 0.06, -0.2, 98, 14, 10], [REL + 0.01, -0.13, 0.06, -0.55, 38, -4, 4], [0.61, 0.0, -0.17, -0.55, -42, -14, -8], [0.7, 0.0, -0.36, -0.42, -70, -14, 0], [TH + 0.02, -0.14, -0.42, -0.3, -30, 0, 20]]; let i = 0; while (i < K.length - 2 && K[i + 1][0] < t) i++; const f = smooth(K[i][0], K[i + 1][0], t), k = K[i].map((x, n) => lerp(x, K[i + 1][n], f));
    const q = quat.mul(quat.mul(quat.axis([0, 1, 0], k[5] * DEG), quat.axis([1, 0, 0], k[4] * DEG)), quat.axis([0, 0, 1], k[6] * DEG)), iq = quat.conj(body.rootQ);
    return { p: quat.rot(iq, v3.sub(v3.add(body.camPos, quat.rot(body.camQ, [k[1], k[2], k[3]])), body.rootPos)), q: quat.mul(quat.mul(iq, body.camQ), q) }; }
  /** climbing: the free hand slaps down on the edge, takes the weight and is left behind as the body rises. m = progress 0..1 */
  function plantHand(m: number) { const v = vm(), L = v.left, K = [[0, -0.1, -0.4, -0.3, 25], [0.16, -0.13, -0.15, -0.44, 12], [0.26, -0.13, -0.2, -0.43, -14], [0.55, -0.14, -0.34, -0.36, -24], [0.85, -0.17, -0.62, -0.18, -40]]; let i = 0; while (i < K.length - 2 && K[i + 1][0] < m) i++; const f = smooth(K[i][0], K[i + 1][0], m), k = K[i].map((x, n) => lerp(x, K[i + 1][n], f)), iq = quat.conj(body.rootQ), q = quat.mul(quat.axis([0, 1, 0], -0.25), quat.axis([1, 0, 0], k[4] * DEG));
    L.w = smooth(0, 0.14, m) * (1 - smooth(0.66, 0.92, m)); L.curl = 0.05; L.at = quat.rot(iq, v3.sub(v3.add(body.camPos, quat.rot(body.camQ, [-0.2, -0.27, 0.06])), body.rootPos)); m4.fromTRS(quat.rot(iq, v3.sub(v3.add(body.camPos, quat.rot(body.camQ, [k[1], k[2], k[3]])), body.rootPos)), quat.mul(quat.mul(quat.mul(iq, body.camQ), q), quat.conj(v.palm.q)), 1, L.m); }
  function placeGrenade() { const v = vm(), t = stateT; if (handGrenade) { const show = t > 0.2 && t < REL; handGrenade.visible = show; if (show) { const P = v.inst.pose!, wm = m4.mul(root, P, new Float32Array(16), 0, v.node('L_wrist') * 16, 0), gp = m4.point(wm, v.palm.p); m4.fromTRS(gp, quat.mul(quat.mul(m4.toQuat(wm), v.palm.q), quat.axis([0, 0, 1], 1.45)), 1, handGrenade.transform); handGrenade.touch(); } } }
  function throwUpdate() { const v = vm(), L = v.left; L.at = null; const t = stateT, p = throwPose(t); L.w = smooth(0, 0.16, t) * (1 - smooth(TH - 0.14, TH + 0.12, t)); const basis = quat.conj(v.palm.q); m4.fromTRS(p.p, quat.mul(p.q, basis), 1, L.m); L.curl = t < REL ? smooth(0.14, 0.24, t) : 1 - smooth(REL, REL + 0.05, t) * 1.0;
    if (t > 0.42 && t < REL) body.cPitch.x = damp(body.cPitch.x, 0.8, 8, ctx.time.dt);
    if (!thrown && t >= REL) { thrown = true; if (!s.mods.infiniteAmmo) s.grenades--; body.cPitch.hit(-1.8); body.cYaw.hit(1.2); const dir = quat.rot(quat.yawPitch(ctx.player.yaw, clamp(ctx.player.pitch + 0.13, -1.4, 1.4)), [0, 0, -1]), G = MOTION.grenade, from = v3.add(body.camPos, quat.rot(body.camQ, [-0.14, 0.05, -0.35])), clear = ctx.physics.raycast(body.camPos, v3.norm(v3.sub(from, body.camPos)), 0.45); if (grenadeModel) { const i = ctx.engine.addInstance(grenadeModel, { layer: 'world', castShadow: true }); nades.push({ i, p: clear ? body.camPos : from, v: v3.add(v3.mul(dir, G.speed), v3.mul(ctx.player.vel, 0.7)), q: [...body.camQ], w: [-14 + ctx.rng() * 5, 3, 5], r: 0.03, half: 0.018, e: 0.36, mu: 0.42, alive: true, rest: 0, bounces: 0, age: 0, wid: 'pistol', fuse: G.fuse, onHit: (surface, sp, b) => { if (b.bounces < 5) ctx.events.emit('casing', { pos: [...b.p], surface, weapon: 'shotgun' }); } }); } }
    if (t >= TH + 0.12) { L.w = 0; if (handGrenade) handGrenade.visible = false; go('ready'); } }
  function updateNades(dt: number) { for (let i = nades.length - 1; i >= 0; i--) { const n = nades[i]; stepBit(n, ctx, dt); n.fuse -= dt; if (n.fuse > 0) continue; const G = MOTION.grenade, p: Vec3 = v3.add(n.p, [0, 0.12, 0]); ctx.engine.removeInstance(n.i); nades.splice(i, 1); ctx.engine.emit('explosion', p, { scale: 1 }); const g = ctx.physics.raycast(p, [0, -1, 0], 1.2); if (g) ctx.engine.spawnDecal({ kind: 'scorch', pos: g.pos, normal: g.normal, size: 2.6, rot: ctx.rng() * 6.28 }); ctx.events.emit('explosion', { pos: p, radius: G.radius }); ctx.zombies.explode(p, G.radius, G.damage * (s.mods.damage || 1)); } }

  // ───────── death: the arms go limp, the gun clatters away with its light still burning, the lens ends up on the floor
  function die() { dead = true; deadT = 0; const v = vm(); s.current && (droppedOf = s.current); const gp = world(v, 'gun'), gq = quat.mul(m4.toQuat(root), m4.toQuat(m4.fromTRS([0, 0, 0], v.meta.restGun.slice(3) as Quat))); const i = ctx.engine.addInstance(v.model, { layer: 'world', castShadow: true }); i.pose = v.gunOnlyPose(); dropped = { i, p: gp, q: gq, v: v3.add(quat.rot(body.camQ, [0.5, 0.5, -1.1]), v3.mul(ctx.player.vel, 0.5)), w: quat.rot(body.camQ, [1.5, -2.6, 1.2]), r: 0.035, half: 0.13, e: 0.22, mu: 0.6, alive: true, rest: 0, bounces: 0, age: 0, wid: s.current, onHit: (surface, sp, b) => { if (b.bounces < 4) ctx.events.emit('casing', { pos: [...b.p], surface, weapon: 'shotgun' }); } }; v.hideNode('gun', true); v.left.w = 0; v.play('idle', 1, 0); v.playing = false; if (handGrenade) handGrenade.visible = false; body.vibrate(1.4); }
  function revive() { dead = false; deadT = 0; for (const w of IDS) vms[w]?.hideNode('gun', false); if (dropped) { ctx.engine.removeInstance(dropped.i); dropped = null; } }
  const fall = { roll: 0, vr: 0, pitch: 0, vp: 0 };
  function dying(dt: number) { deadT += dt; if (dropped) stepBit(dropped, ctx, dt); const c = ctx.engine.camera, p = ctx.player, side = 1; if (deadT <= dt) { fall.roll = fall.pitch = fall.vr = 0; fall.vp = -0.6; }
    // inverted pendulum toward the right shoulder, bounces once on the ground, then only breath
    const g = clamp(deadT / 0.7, 0, 1), tr = 1.33 * side, tp = 0.16; if (dt > 0) { fall.vr += (2.1 * Math.sin(Math.max(0.12, fall.roll)) * 4.2) * dt; fall.roll += fall.vr * dt; if (fall.roll > tr) { fall.roll = tr; if (fall.vr > 0.5) { body.vibrate(1.8); body.cY.hit(0.02); } fall.vr *= -0.24; } fall.pitch = damp(fall.pitch, g < 1 ? -0.35 * Math.sin(g * Math.PI) : tp, 5, dt); }
    body.update(dt, def(), { aimHeld: false, sprint: false, reload: 1, recoil: [0, 0], gunDelta: { p: [0, 0, 0], q: quat.ident() }, sight: 0.07, wall: 9, lowered: true }); const gy = ctx.physics.groundHeight(p.pos[0], p.pos[2], p.pos[1] + 0.6) ?? p.pos[1], y = Math.max(gy + 0.13, p.eye[1] - 0.17 * (1 - g)), br = Math.sin(deadT * 1.9) * Math.exp(-deadT * 0.35);
    c.pos = [p.eye[0], y + br * 0.004 + body.cY.x * 0.5, p.eye[2]]; c.quat = quat.mul(quat.yawPitch(p.yaw + fbm(deadT * 0.3, 5) * 0.02, lerp(p.pitch, 0, g) + fall.pitch + br * 0.01), quat.mul(quat.axis([0, 0, 1], -fall.roll + fbm(deadT * 31, 6) * 0.004), quat.ident())); c.fovY = body.fov;
    // empty hands fall out of the picture with the body
    const v = vm(); v.inst.visible = deadT < 0.45; if (v.inst.visible) { v.solve(m4.create(), ctx.time.t, 1); const rel = quat.mul(c.quat, quat.conj(body.camQ)), k = deadT * deadT; m4.fromTRS(v3.add(v3.add(c.pos, quat.rot(rel, v3.sub(body.rootPos, body.camPos))), quat.rot(c.quat, [0.02, -1.5 * k, 0.1 * k])), quat.mul(rel, body.rootQ), 1, root); v.inst.transform.set(root); v.inst.touch(); }
    if (light && dropped && droppedOf) { const n = vms[droppedOf].meta.gunNodes.light ?? [0, 0, -0.1], q = dropped.q; light.desc.pos = v3.add(dropped.p, quat.rot(q, n)); light.desc.dir = quat.rot(q, [0, 0, -1]); light.enabled = true; light.gain = (deadT > 1.4 && fbm(deadT * 9, 77) > 0.28 ? 0.25 : 1) * (1 - 0.6 * smooth(3, 7, deadT)); } if (flash) flash.enabled = false; }

  const s: WeaponSystem & { debug: WeaponDebug } = {
    current: 'pistol', owned: ['pistol'], grenades: 2, mods: { damage: 1, fireRate: 1, infiniteAmmo: false, reloadSpeed: 1 },
    debug: { defs: DEFS, motion: MOTION, vm: () => vms[s.current], cam: () => body, state: () => state, force: c => { vm().play(c, 1, 0.05); go('check'); checkT = 0; }, slot: w => slots[w], bits: () => [...casings.all(), ...mags] },
    ammo() { const sl = slots[s.current], d = DEFS[s.current]; return { mag: sl?.mag ?? d.mag, magSize: d.mag, reserve: s.mods.infiniteAmmo ? 999 : sl?.reserve ?? d.reserve }; },
    async init(c) {
      ctx = c; const e = c.engine; body = new Bodycam(c); for (const w of IDS) slots[w] = fresh(w); (globalThis as any).__weapons = s.debug;
      const opt = async (u: string) => { try { return await e.loadModel(BASE + u); } catch { return null; } };
      const [cp, cr, cs, gm, ...ws] = await Promise.all([opt('casing_pistol.glb'), opt('casing_rifle.glb'), opt('casing_shell.glb'), opt('grenade.glb'), ...IDS.map(async w => { const [m, j] = await Promise.all([e.loadModel(`${BASE}${w}.glb`), assetFetch(`${BASE}${w}.json`).then(r => r.json()) as Promise<WeaponMeta>]); return [m, j] as const; })]);
      casings = new CasingPool(c, e, { pistol: cp, rifle: cr, shell: cs }); grenadeModel = gm; if (gm) handGrenade = e.addInstance(gm, { layer: 'viewmodel', castShadow: false, visible: false });
      IDS.forEach((w, i) => { const v = (vms[w] = new ViewModel(e, ws[i][0], ws[i][1])); v.onEvent = onClipEvent; v.onEnd = onClipEnd; if (w === 'pistol') v.left.lean = [-0.03, -0.07, -0.17]; /* arms are nearly straight behind a handgun: the shoulder has to come along */ });
      const L = MOTION.light; light = e.addLight({ type: 'spot', pos: [0, 0, 0], dir: [0, 0, -1], color: L.color, intensity: L.intensity, range: L.range, inner: L.inner * DEG, outer: L.outer * DEG, shadow: 'dynamic', volumetric: 1 }); light.enabled = false; fill = e.addLight({ type: 'point', pos: [0, 0, 0], color: [1, 0.95, 0.86], intensity: MOTION.fill, range: 1.3, shadow: 'none', volumetric: 0 }); fill.enabled = false; flash = e.addLight({ type: 'point', pos: [0, 0, 0], color: [1, 0.66, 0.34], intensity: MOTION.flashLight, range: 11, shadow: 'none', volumetric: 0.6 }); flash.enabled = false; slots.pistol.seen = true; go('ready'); },
    give(w) { const sl = slots[w]; if (!s.owned.includes(w)) { s.owned.push(w); s.owned.sort((a, b) => IDS.indexOf(a) - IDS.indexOf(b)); slots[w] = fresh(w); ctx.events.emit('weaponGiven', { weapon: w }); startSwitch(w); } else sl.reserve = Math.min(DEFS[w].maxReserve, sl.reserve + DEFS[w].mag * 2); },
    addAmmo(w, n) { for (const x of w === 'all' ? s.owned : [w]) { const d = DEFS[x], sl = slots[x]; if (sl) sl.reserve = Math.min(d.maxReserve, sl.reserve + (n ?? d.maxReserve)); } if (w === 'all' && n === undefined) s.grenades = Math.min(MOTION.grenade.max, s.grenades + 2); },
    select(w) { startSwitch(w); },
    reset() { revive(); for (const w of IDS) { slots[w] = fresh(w); if (vms[w]) { vms[w].inst.visible = false; vms[w].left.w = 0; } } casings?.clear(); for (const b of mags) ctx.engine.removeInstance(b.i); mags.length = magN = 0; for (const n of nades) ctx.engine.removeInstance(n.i); nades.length = 0; s.owned = ['pistol']; s.current = 'pistol'; s.grenades = 2; Object.assign(s.mods, { damage: 1, fireRate: 1, infiniteAmmo: false, reloadSpeed: 1 }); recoilAim = [0, 0]; recoilWant = [0, 0]; next = null; needPump = false; cool = bloom = shotsInRow = 0; body?.reset(); if (vms.pistol) equip('pistol'); },
    update(dt) {
      const p = ctx.player, I = ctx.input, e = ctx.engine; active = ctx.phase === 'playing' || ctx.phase === 'dying';
      if (!active) { for (const w of IDS) if (vms[w]) vms[w].inst.visible = false; if (handGrenade) handGrenade.visible = false; if (light) light.enabled = false; if (fill) fill.enabled = false; if (flash) flash.enabled = false; if (dropped) dropped.i.visible = false; return; }
      casings.update(dt); for (const b of mags) stepBit(b, ctx, dt); updateNades(dt); if (ctx.phase === 'dying' || !p.alive) { if (!dead) die(); if (dropped) dropped.i.visible = true; if (fill) fill.enabled = false; dying(dt); return; } if (dead) revive();
      const d = def(), sl = slot(), v = vm(); stateT += dt; cool -= dt; lastShot += dt; idleT += dt; v.inst.visible = true;
      // ── input
      const mantle = (p.mantle ?? 0) > 0; if (I.weaponSlot && s.owned.includes(IDS[I.weaponSlot - 1])) startSwitch(IDS[I.weaponSlot - 1]); else if (I.wheel) { const n = s.owned.length, i = s.owned.indexOf(next ?? s.current); if (n > 1) startSwitch(s.owned[(i + Math.sign(I.wheel) + n * 4) % n]); }
      if (I.melee) startMelee(); if (I.grenade) startThrow(); if (I.reload) startReload(); if (I.firePressed) { semiQueue = 0.16; if (state === 'shell') wantStop = true; } else semiQueue -= dt; if (I.fire && d.auto && state === 'ready') semiQueue = Math.max(semiQueue, 0.001);
      if (state === 'check' && !v.playing) { checkT -= dt; if (checkT <= 0) go('ready'); } if (state === 'check' && (semiQueue > 0 || I.aim)) { v.play('idle', 1, 0.07); go('ready'); checkT = 0; }
      if (state === 'shell' && wantStop && sl.mag > 0 && v.clip === 'shell_loop' && v.t < 0.1) v.play('shell_end', 1.5, 0.06);
      if (state === 'draw' && (semiQueue > 0 || I.aim) && stateT > (sl.heat >= 0 ? 0.24 : 0.5)) { v.play('idle', 1, 0.12); go('ready'); }
      if (state === 'pump' && v.clip !== 'pump') go('ready');
      // ── recoil springs → D (about the wrists), permanent climb feeds the aim
      const S = d.spring; const rp = rP.snap(dt, S.up, S.w, S.z), ry = rY.snap(dt, S.up, S.w * 0.95, S.z), rr = rR.snap(dt, S.up, S.w * 0.8, S.z), rb = rB.snap(dt, S.push, S.w * 0.9, 0.7), ru = rU.snap(dt, S.up, S.w, S.z);
      const f = 1 - Math.exp(-32 * dt); for (const k of [0, 1] as const) { const m = recoilWant[k] * f; recoilWant[k] -= m; pend[k] += m; recoilAim[k] += m; } if (lastShot > 0.12) { const back = 1 - Math.exp(-5.5 * dt); for (const k of [0, 1] as const) { const m = recoilAim[k] * back; recoilAim[k] -= m; pend[k] -= m * 0.72; } } // hands bring ~70 % of the climb back
      p.yaw += pend[0] * DEG; p.pitch = clamp(p.pitch + pend[1] * DEG, -1.48, 1.48); pend = [0, 0]; p.recoilKick = [ry * DEG, rp * DEG]; bloom = Math.max(0, bloom - d.bloomDecay * dt * (lastShot > 0.1 ? 1 : 0.15)); if (lastShot > 0.28) shotsInRow = 0;
      // ── animation
      const busy = state === 'reload' || state === 'shell' || state === 'throw' || state === 'pump' || state === 'melee' || state === 'draw' || state === 'hide'; v.tick(dt); if (state === 'throw') throwUpdate(); else if (mantle && (state === 'ready' || state === 'check')) plantHand(p.mantle ?? 0); else v.left.w = 0; if (state === 'melee' && !meleeHit && stateT > d.meleeTime * 0.2) { meleeHit = true; meleeStrike(); }
      cyc.t += dt; const cy = cyc.t / cyc.dur; let open = cy < 0.32 ? smooth(0, 0.32, cy) : 1 - smooth(0.45, 1, cy); if (s.current === 'pistol' && sl.mag <= 0 && cy > 0.32 && state !== 'reload' && state !== 'hide') open = 1; v.open = Math.max(0, open); v.trigger = damp(v.trigger, I.fire && !busy && !p.sprinting ? 1 : 0, 38, dt); // slide locks back on empty
      const sp = p.sprinting && !busy && semiQueue <= 0 && !I.aim, ck = state === 'check' && checkT > 0 ? Math.sin(clamp(checkT / 1.15, 0, 1) * Math.PI) : 0, insp = smooth(0, 0.7, ck);
      const aimDir = quat.rot(quat.yawPitch(p.yaw, p.pitch), [0, 0, -1]), wallHit = ctx.physics.raycast(body.camPos[1] ? body.camPos : p.eye, aimDir, d.retractLen + 0.5), wall = wallHit ? wallHit.dist - 0.12 : 9; if (state === 'pump' || state === 'reload') { /* keep animation readable */ }
      body.update(dt, d, { aimHeld: I.aim, sprint: sp, reload: state === 'reload' || state === 'shell' ? 1 : state === 'pump' ? 0.3 : state === 'draw' || state === 'hide' || state === 'throw' || state === 'melee' ? 1 : 0, recoil: [0, 0], gunDelta: v.gunDelta(), sight: v.meta.nodes.sight?.[1] ?? 0.07, wall, lowered: mantle });
      const piv = d.pivot, q = quat.mul(quat.mul(quat.axis([0, 1, 0], ry * DEG), quat.axis([1, 0, 0], rp * DEG)), quat.axis([0, 0, 1], (rr + insp * 24) * DEG)), tp = v3.add(v3.sub(piv, quat.rot(q, piv)), [insp * -0.02, ru + insp * 0.045, rb + insp * 0.03]); m4.fromTRS(tp, q, 1, D); v.hideNode('lamp', lightOn < 0.3); v.shoulder = v3.lerp(d.shoulder[0], d.shoulder[1], p.adsT); v.solve(D, ctx.time.t, 0.55 * ctx.settings.motion + 0.25);
      m4.fromTRS(body.rootPos, body.rootQ, 1, root); v.aimDot(m4.point(m4.invert(root), body.camPos), state !== 'hide'); v.inst.transform.set(root); v.inst.touch();
      if (state === 'throw') placeGrenade();
      const cam = e.camera; cam.pos = body.camPos; cam.quat = body.camQ; cam.fovY = body.fov;
      // ── fire from the real barrel axis; when the gun is tucked (sprint/wall) the shot follows the aim instead so input never feels dropped
      const barrel = quat.mul(quat.mul(m4.toQuat(root), quat.conj(body.present)), q), tuck = clamp(body.sprintT * 1.4 + (wall < d.retractLen ? 1 : 0), 0, 1); fireQ = quat.slerp(barrel, body.aimQ, tuck); muzzle = world(v, 'muzzle'); const fw = quat.rot(fireQ, [0, 0, -1]); origin = tuck > 0.5 ? body.camPos : v3.mad(muzzle, fw, -Math.max(0, v3.dot(v3.sub(muzzle, body.camPos), fw)));
      if (semiQueue > 0 && cool <= 0 && !mantle) { if (state === 'ready') { if (sl.mag > 0) { if (needPump) { /* waiting */ } else { shoot(); if (!d.auto || !I.fire) semiQueue = 0; } } else { if (I.firePressed || lastShot < 0.25) { ctx.events.emit('dryfire', { weapon: s.current }); cool = 0.22; body.gPitch.hit(-0.35); } semiQueue = 0; if (sl.reserve > 0 || s.mods.infiniteAmmo) startReload(); } } }
      if (needPump && state === 'ready' && lastShot > 0.13) { go('pump'); v.play('pump', 1.18 * Math.sqrt(s.mods.fireRate || 1), 0.05); } if (sl.mag <= 0 && state === 'ready' && lastShot > 0.32 && lastShot < 1 && (sl.reserve > 0 || s.mods.infiniteAmmo)) startReload();
      // ── lights + smoke
      if (light) { lightOn = damp(lightOn, p.flashlightOn ? 1 : 0, 45, dt); const L = MOTION.light, hz = lastShot < 0.09 ? 1 - 0.25 * Math.abs(fbm(ctx.time.t * 60, 88)) : 1; light.enabled = lightOn > 0.02; light.gain = lightOn * hz; light.desc.pos = world(v, 'light'); light.desc.dir = quat.rot(barrelLight(), [0, -0.012, -1]); light.desc.intensity = L.intensity; light.desc.inner = L.inner * DEG; light.desc.outer = L.outer * DEG; light.desc.range = L.range; light.desc.color = L.color; }
      if (fill) { fill.enabled = light?.enabled ?? false; fill.gain = lightOn; fill.desc.intensity = MOTION.fill; fill.desc.pos = v3.add(body.camPos, quat.rot(body.camQ, [-0.34, 0.26, -0.5])); }
      if (flash) { flashT += dt; const k = flashT < 0.02 ? 1 : Math.exp(-(flashT - 0.02) * 65); flash.enabled = k > 0.03 && MOTION.flashLight > 0; flash.gain = k * d.flash * (0.85 + 0.3 * ctx.rng()); flash.desc.pos = v3.mad(muzzle, fw, 0.12); }
      sl.heat *= Math.exp(-0.45 * dt); smokeT -= dt; if (sl.heat > 0.3 && lastShot > 0.25 && smokeT <= 0) { smokeT = lerp(0.6, 0.22, sl.heat); e.emit('muzzle_smoke', muzzle, { dir: [0, 1, 0], scale: 0.25 + sl.heat * 0.6, velocity: [0, 0.25, 0], count: 1 }); }
      function barrelLight(): Quat { const o = v.node('gun') * 16, P = v.inst.pose!; return quat.mul(quat.mul(quat.mul(m4.toQuat(root), quat.conj(body.present)), m4.toQuat(P, o)), quat.conj(v.meta.restGun.slice(3) as Quat)); } },
  };
  return s;
}
