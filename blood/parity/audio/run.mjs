// node --experimental-transform-types blood/parity/audio/run.mjs WASM [seconds]   — the same script into src/audio and into the Blood package; every call to the browser is compared.
import fs from 'node:fs'; import { registerHooks } from 'node:module';
// the TypeScript starts the results theme twice (see ONE_SOLO in audio/music.blood); here it gets the same fix in memory, src/ stays as it is
const fixed = r => { const t = String(r.source), u = t.replace('if (!b || this.soloWant !== key) return;', 'if (!b || this.soloWant !== key || this.solo?.key === key) return;'); if (t === u) throw new Error('music.ts changed'); return { ...r, source: u }; };
registerHooks({ load(url, ctx, next) { if (url.endsWith('/src/audio/music.ts')) return fixed(next(url, ctx)); return url.endsWith('?raw') ? { format: 'module', shortCircuit: true, source: 'export default ' + JSON.stringify(fs.readFileSync(new URL(url.split('?')[0]), 'utf8')) } : next(url, ctx); } });
globalThis.window = new EventTarget(); globalThis.window.addEventListener ??= () => {}; performance.now = () => clock.ms;
import { begin, clock, flush, hash, settle, tick } from './fake.mjs'; import { crush, evening, rng } from './script.mjs';
const { asset, buf, check, load } = await import('../../tools/wasm.mjs'), { test } = await import('../../web/host.js');
const { createAudio } = await import('../../../src/audio/index.ts'), { createPhysics } = await import('../../../src/physics/index.ts');
const DT = 1 / 60, WARM = 900, level = JSON.parse(asset('/assets/level/level.json')), enc = new TextEncoder(), names = new Map(), real = process.hrtime.bigint;
for (const b of JSON.parse(asset('/assets/audio/manifest.json')).banks) { const d = asset('/assets/audio/' + b.url), n = d.readUInt32LE(4), j = JSON.parse(d.subarray(8, 8 + n)); for (const k in j) j[k].clips.forEach(([o, l, s], i) => names.set(hash(d.subarray(8 + n + o, 8 + n + o + l)), [k + i, s + (j[k].loop ? .2 : 0)])); }
const phys = await createPhysics(level.collision), wrap = f => { const t = real(); try { return f(); } finally { cost += Number(real() - t) / 1e6; } }; let cost = 0;

function ts() {
  const hs = {}, g = { events: { on: (k, f) => { (hs[k] ??= []).push(f); return () => {}; } }, physics: phys, level, phase: 'boot', settings: { masterVolume: Math.fround(.9), musicVolume: Math.fround(.55), sfxVolume: 1, bodycam: true }, zombies: { alive: () => g.zs.length, positions: () => g.zs }, zs: [], size: 0, weapons: { ammo: () => ({ magSize: g.size }) }, engine: { camera: { pos: [0, 1.6, 0], quat: [0, 0, 0, 1] } }, player: { eye: [-5.4, 1.62, 6], yaw: 0, hp: 100, maxHp: 100, sprinting: false, moving: 0, alive: true, flashlightOn: true } };
  const a = createAudio({ context: new AudioContext({ sampleRate: 48000 }), root: '/assets/audio/' }); a.v = null; const p = a.init(g).then(() => { a.v.rng = rng(5); });
  return { ready: () => a.ready, load: () => {}, frame: () => wrap(() => a.update(DT)), stats: () => a.stats(), wait: p, close: () => a.dispose(),
    state(d) { const P = g.player, S = g.settings, M = { phase: v => (g.phase = v), eye: v => (P.eye = [...v]), yaw: v => (P.yaw = v), hp: v => (P.hp = v), moving: v => (P.moving = v), alive: v => (P.alive = v), sprinting: v => (P.sprinting = v), flashlight: v => (P.flashlightOn = v), magSize: v => (g.size = v), cam: v => (g.engine.camera.pos = [...v]), quat: v => (g.engine.camera.quat = v), master: v => (S.masterVolume = v), music: v => (S.musicVolume = v), sfx: v => (S.sfxVolume = v), bodycam: v => (S.bodycam = v), horde: v => (g.zs = v) }; for (const k in d) M[k](d[k]); },
    event({ ev, power, ...d }) { if (power) d.kind = power; wrap(() => (ev.startsWith('ui:') ? window.dispatchEvent(new CustomEvent(ev, { detail: d })) : hs[ev].forEach(f => f(d)))); } };
}
async function blood(path) {
  globalThis.document ??= { baseURI: 'http://localhost/' }; test.env.js_seed = () => 5; const { X, give, H } = await load(path), h = give(new Uint8Array(asset('/assets/level/level.json')), (p, n) => give(new Uint8Array(asset(level.collision)), (q, m) => X.pa_new(p, n, q, m))), json = (d, f) => give(enc.encode(JSON.stringify(d)), f); let done = false;
  return { ready: () => done, load: () => { done = X.pa_load(h) === 1; }, frame: () => wrap(() => X.pa_frame(h, DT)), stats: () => { const b = X.pa_stats(h), s = JSON.parse(new TextDecoder().decode(H[b])); test.env.js_drop(b); return s; }, state: d => json(d, (p, n) => X.pa_state(h, p, n)), event: d => json(d, (p, n) => wrap(() => X.pa_event(h, p, n))), handles: () => H.reduce((n, x) => n + (x !== undefined && x !== null), 0) };
}
async function play(make, script, o = {}) {
  clock.t = 0; clock.ms = 0; const rec = Object.assign(begin(names), o), g = await make(), count = []; for (let i = 0; i < 400 && !g.ready(); i++) { g.load(); await tick(0); } if (!g.ready()) throw new Error('never ready');
  clock.t = 1; flush(); const graph = rec.log.slice(); rec.log.length = 0; for (let i = 0; i < (o.warm ?? WARM); i++) { await tick(DT); g.frame(); flush(); } const decoded = g.stats().buffers;
  clock.t = 100; rec.frame = 0; rec.log.length = 0; cost = 0; await settle(); rec.log.made = new Set(); const end = script[script.length - 1][0] + 12; let k = 0; const base = g.handles?.() ?? 0;
  while (clock.t < 100 + end) { await tick(DT); while (k < script.length && script[k][0] <= clock.t - 100) { const [, w, d] = script[k++]; g[w](d); } g.frame(); if (rec.frame % 600 === 0) count.push([(g.handles?.() ?? 0) - base, rec.live.size]); }
  await settle(); flush(); const stats = g.stats(); g.close?.();
  return { graph: graph.map(e => [0, ...e.slice(1)]), log: rename(rec.log), live: [...rec.live].map(s => s.buffer.name), stats, count, decoded, ms: cost / rec.frame, started: rec.started, frames: rec.frame };
}
/** nodes made on the way get the name of the sound they serve, so that two sounds started in another order inside a frame still compare */
function rename(log) {
  // reflections: two walls equally far away may swap their places in the list, which nobody can hear
  const slaps = new Map(); for (const e of log) if (e[2] !== 'connect' && e[3] === 'at' && !log.made.has(e[1])) { const l = slaps.get(e[0]) ?? slaps.set(e[0], []).get(e[0]); if (e[2] === 'delayTime' || e[4] === 0 && e[2] === 'gain') l.push([]); l.at(-1).push(e); }
  for (const l of slaps.values()) l.map(g => [g[0][2] === 'delayTime' ? g[0][4].toFixed(4) + ' ' + (g[2][4] + 1).toFixed(3) : 'silent', g]).sort((a, b) => (a[0] < b[0] ? -1 : a[0] > b[0] ? 1 : 0)).forEach(([, g], i) => g.forEach(e => (e[1] = 'slap' + i)));
  const seen = {}, name = new Map(), kind = id => id.replace(/\d+$/, ''); for (const [, id, op, buf, , when] of log) if (op === 'start') { const k = `${buf}@${when.toFixed(4)}`; seen[k] = (seen[k] ?? 0) + 1; name.set(id, `${k}~${seen[k]}`); }
  for (const [, id, op, b] of log) if (op === 'connect' && name.has(id) && log.made.has(b)) name.set(b, name.get(id) + '>' + kind(b));
  return log.map(e => e.map((x, i) => (i === 1 || (i === 3 && (e[2] === 'connect' || e[2] === 'disconnect')) ? name.get(x) ?? x : x)));
}
/** frame by frame, whatever the order inside a frame; numbers within 2e-4 relative */
function compare(a, b) {
  const key = e => e.map(x => (typeof x === 'number' ? '#' : x)).join(' '), by = l => { const m = new Map(); for (const e of l) { const k = e[0]; (m.get(k) ?? m.set(k, []).get(k)).push(e); } return m; }, A = by(a), B = by(b), bad = []; let n = 0, worst = 0, ties = 0, at = null; const kinds = {};
  for (const f of [...new Set([...A.keys(), ...B.keys()])].sort((x, y) => x - y)) { const x = (A.get(f) ?? []).map(e => [key(e), e]).sort((p, q) => (p[0] < q[0] ? -1 : p[0] > q[0] ? 1 : 0)), y = (B.get(f) ?? []).map(e => [key(e), e]).sort((p, q) => (p[0] < q[0] ? -1 : p[0] > q[0] ? 1 : 0));
    for (let i = 0; i < Math.max(x.length, y.length); i++) { n++; const p = x[i], q = y[i]; if (!p || !q || p[0] !== q[0]) { bad.push([f, 'ts', p?.[1].slice(1).join(' '), 'blood', q?.[1].slice(1).join(' ')]); break; } p[1].forEach((v, j) => { if (typeof v !== 'number') return; const d = Math.abs(v - q[1][j]) / Math.max(1, Math.abs(v)); if (p[1][1] === 'slap4' && p[1][2] === 'pan' && d > 2e-4) { ties++; return; } if (d > worst) { worst = d; at = [p[1], q[1]]; } if (!(d < 2e-4)) bad.push([f, p[1].slice(1).join(' '), '≠', q[1].slice(1).join(' ')]); }); const t = p[1][3] === 'target' || p[1][3] === 'cancel' ? 'automation' : p[1][2]; kinds[t] = (kinds[t] ?? 0) + 1; } if (bad.length > 40) break; }
  return { n, worst, bad, at, kinds, ties };
}
{ const o = { warm: 2, noWorklet: true }, a = await play(ts, crush(1).slice(0, 5), o), b = await play(() => blood(process.argv[2]), crush(1).slice(0, 5), o), g = compare(a.graph, b.graph); check('graph without worklets', !g.bad.length && a.graph.some(e => /Compressor/.test(e[1])), `${g.n} facts ${JSON.stringify(g.bad.slice(0, 4))}`); }
for (const latency of [1, 3, 5]) { const o = { warm: 0, latency }, s = evening(7).filter(x => x[0] < 40), a = await play(ts, s, o), b = await play(() => blood(process.argv[2]), s, o); check(`cold start, decodes take ${latency} frames`, Math.abs(a.started - b.started) <= a.started * .05, `sources started ts ${a.started} blood ${b.started}, buffers ${a.stats.buffers} ${b.stats.buffers}`); }
const secs = +(process.argv[3] ?? 1e9);
for (const [name, make] of [['evening', evening], ['crush', crush]]) for (const seed of name === 'crush' ? [9] : [3, 11]) {
  const s = make(seed).filter(x => x[0] < secs), a = await play(ts, s), b = await play(() => blood(process.argv[2]), s); fs.writeFileSync('work/blood/audio/log.json', JSON.stringify({ a: a.log.slice(0, 40000), b: b.log.slice(0, 40000) }));
  const g = compare(a.graph, b.graph), c = compare(a.log, b.log); check(`${name} ${seed}: graph`, !g.bad.length, `${g.n} facts ${JSON.stringify(g.bad.slice(0, 6))}`);
  check(`${name} ${seed}: calls`, !c.bad.length, `${s.length} entries, ${a.frames} frames, ${c.n} facts, worst ${c.worst.toExponential(1)}, fifth reflection off the other of two equally distant walls: ${c.ties}, differences ${JSON.stringify(c.bad.slice(0, 6), null, 1)}`); console.log('       kinds', JSON.stringify(c.kinds), 'worst', JSON.stringify(c.at));
  console.log('       ts   ', JSON.stringify(a.stats), 'sources', a.started, 'left', a.live.length, `${a.ms.toFixed(3)} ms/frame`); console.log('       blood', JSON.stringify(b.stats), 'sources', b.started, 'left', b.live.length, `${b.ms.toFixed(3)} ms/frame`); console.log('       left playing, ts:', a.live.sort().join(' ')); console.log('       handles, live sources every 10 s', b.count.map(x => x.join('/')).join(' '));
}
