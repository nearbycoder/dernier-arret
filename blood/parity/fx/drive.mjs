// The same small steering wheel for the TypeScript passes and for the Blood ones, used by run.mjs (paper GPU) and page.html (real GPU).
export const FX = ['muzzle', 'muzzle_smoke', 'tracer', 'impact_concrete', 'impact_tile', 'impact_metal', 'impact_glass', 'impact_wood', 'impact_water', 'impact_dirt', 'blood_spray', 'blood_mist', 'gib_burst', 'head_pop', 'explosion', 'sparks_burst', 'dust_fall', 'splash', 'powerup_burst', 'electric_arc'];
export const EM = ['fire', 'fire_small', 'fire_oil', 'embers', 'smoke_column', 'steam', 'drip', 'rain_shaft', 'dust_motes', 'sparks_broken', 'blood_jet', 'paper_drift', 'flies', 'powerup_glow'];
export const RES = ['depth', 'albedo', 'normal', 'orm', 'velocity', 'gi', 'hdr', 'hdr2', 'prevLit', 'prevDepth', 'linZ']; const Q = ['low', 'medium', 'high', 'ultra'], ORDER = ['fog', 'particles', 'taa', 'exposure', 'bloom', 'lens'];
/** effects.ts keeps the Math.random it finds when it is loaded, so call this BEFORE importing ts.mjs */ let draw = Math.random; export const ownRandom = () => { Math.random = () => draw(); };
/** core.Rng: the same sequence, 24 bits a draw */ export const rng24 = (T, seed) => { const m = T.mulberry(seed); return () => Math.floor(m() * 16777216) / 16777216; };

export async function tsSide(T, ctx) {
  const P = [new T.Fog(), new T.Particles(), new T.Taa(), new T.Exposure(), new T.Bloom(), new T.Lens()], by = Object.fromEntries(P.map(p => [p.name, p])), parts = by.particles, S = { lights: [], decals: [] };
  for (const p of P) await p.init(ctx); parts.attach({ engine: { addLight: d => { const l = { desc: d, gain: 1, enabled: true, remove() { S.lights = S.lights.filter(x => x !== l); } }; S.lights.push(l); return l; }, spawnDecal: d => S.decals.push(d) } });
  return { name: 'js', by, seed: s => { draw = rng24(T, s); }, world: r => parts.attach({ raycast: r }), resize: c => { for (const p of P) p.resize(c); },
    emit: (n, p, o) => parts.emit(n, p, o), emitter: (n, p, o) => { const e = parts.addEmitter(n, p, o); return e; }, move: (e, p, d, g) => { e.pos = p; e.dir = d; e.gain = g; }, remove: e => e.remove(), clear: () => parts.clear(),
    /** lights that show this frame: those there before the particles move */ before: () => S.lights.map(l => ({ desc: l.desc, gain: l.gain, enabled: true })), decals: () => S.decals.splice(0), update() {},
    encode: (enc, f, skip = []) => { for (const n of ORDER) if (!skip.includes(n)) by[n].encode(enc, f); }, state: (x, y) => [parts.stats.sorted, parts.stats.small, ...by.lens.distort([x, y])] };
}

/** `b` = { X, give, take, H, env } of a loaded module whose device is ready; ctx as for the TypeScript */
export async function bloodSide(b, info, stamps, wait) {
  const { X, give, take, H } = b, h = X.pf_new(info, stamps), num = new Map(), hnd = o => { if (!o) return 0; let i = num.get(o); if (i === undefined) { H.push(o); num.set(o, (i = H.length - 1)); } return i; }, enc8 = new TextEncoder();
  const res = c => RES.flatMap(n => [hnd(c.res.tex[n]), hnd(c.res.view(n))]), cu = c => Uint32Array.from([Q.indexOf(c.quality), +c.hdrOutput, c.width, c.height, c.outW, c.outH, hnd(c.sceneBGL), hnd(c.samplers.linear), hnd(c.samplers.repeat), hnd(c.samplers.point), ...res(c)]);
  const o3 = v => (v ? [1, ...v] : [0, 0, 0, 0]), pack = (p, o = {}) => Float32Array.from([...p, o.scale ?? 1, ...o3(o.dir), ...o3(o.normal), ...o3(o.color), ...o3(o.end), ...o3(o.velocity), +(o.count !== undefined), o.count ?? 0]);
  return { name: 'blood', h, start: async c => { for (let i = 0; i < 4000; i++) { const r = give(cu(c), (p, n) => X.pf_start(h, p, n)); if (r === 1) return i; if (r !== 0) throw new Error('start failed ' + r); await wait(); } throw new Error('start never ends'); },
    seed: s => X.pf_seed(h, s), world: glb => give(glb, (p, n) => X.pf_world(h, p, n)), resize: c => give(cu(c), (p, n) => X.pf_resize(h, p, n)), hdr: on => X.pf_hdr(h, +on),
    emit: (n, p, o) => give(pack(p, o), (a, m) => X.pf_emit(h, FX.indexOf(n), a, m)), emitter: (n, p, o) => give(enc8.encode(n), (q, k) => give(pack(p, o), (a, m) => X.pf_emitter(h, q, k, a, m))), move: (e, p, d, g) => give(Float32Array.from([...p, ...d, g]), (a, m) => X.pf_move(h, e, a, m)), remove: e => X.pf_remove(h, e), clear: () => X.pf_clear(h),
    update: (p, dt, n = 1) => X.pf_update(h, p[0], p[1], p[2], dt, n), before: () => { let n = 0; const a = take(96, (p, k) => (n = X.pf_lights(h, p, k))); return Array.from({ length: n }, (_, i) => { const l = a.subarray(i * 12, i * 12 + 12); return { desc: { type: 'point', pos: [...l.subarray(0, 3)], color: [...l.subarray(3, 6)], intensity: l[6], range: l[7], shadow: 'none', volumetric: l[8], radius: l[10], soft: true, muzzle: !!l[11] }, gain: l[9], enabled: true }; }); },
    decals: () => { let n = 0; const a = take(12 * 4096, (p, k) => (n = X.pf_decals(h, p, k))); return Array.from({ length: n }, (_, i) => { const d = a.subarray(i * 12, i * 12 + 12); return { kind: d[0] ? 'blood_drip' : 'blood_splat', pos: [...d.subarray(1, 4)], normal: [...d.subarray(4, 7)], size: d[7], rot: d[8], opacity: d[9], growTime: d[10], life: d[11] }; }); },
    encode: (enc, f, skip = []) => { const e = hnd(enc), o = f.post, u = Uint32Array.from([f.index, hnd(f.sceneBG), f.width, f.height, +f.cameraCut, skip.reduce((m, n) => m | (1 << ORDER.indexOf(n)), 0), ...res(f)]), v = Float32Array.from([f.dt, f.realDt, f.camera.fovY, o.exposureBias, o.damage, o.glitch, o.flash, o.slowmo, o.fisheye, o.grain, o.chroma, o.focusBlur, +o.hdrOutput, +o.bodycam, o.saturation, ...o.tint]); give(u, (p, n) => give(v, (q, m) => X.pf_encode(h, e, p, n, q, m))); },
    timer: () => take(6, (p, n) => X.pf_timer(h, p, n)), state: (x, y) => [...take(4, (p, n) => X.pf_state(h, x, y, p, n))] };
}
