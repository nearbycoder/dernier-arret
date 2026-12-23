import { asset, buf, check, load } from '../../tools/wasm.mjs'; import { parseGlb } from '../../../src/engine/gltf.ts'; import { localToModel, restLocal, sampleClip } from '../../../src/engine/anim.ts';
const { X, give, take } = await load(process.argv[2]), enc = new TextEncoder(), S = v => { let s = 0; if (v) for (let i = 0; i < v.length; i++) s += v[i] * (i % 7 + 1); return s; };
for (const u of process.argv.slice(3)) {
  const b = asset(u); let t = performance.now(); const m = parseGlb(buf(b), 'http://localhost' + u), tj = performance.now() - t; t = performance.now(); const h = give(b, (p, n) => give(enc.encode(u), (q, k) => X.pm_parse(p, n, q, k))), tb = performance.now() - t;
  const g = [m.nodes.length, m.meshes.length, m.materials.length, m.skins.length, m.clips.length, m.min[0], m.min[1], m.max[2], S(m.restPose), S(m.order)], N = [...g.keys()].map(i => ['nodes', 'meshes', 'materials', 'skins', 'clips', 'minx', 'miny', 'maxz', 'rest', 'order'][i]);
  for (const me of m.meshes) for (const p of me.primitives) for (const k of ['indices', 'position', 'normal', 'tangent', 'uv0', 'uv1', 'color', 'weights']) { g.push(S(p[k])); N.push(me.name + '.' + k); }
  for (const s of m.skins) { g.push(S(s.inverseBind)); N.push('ib'); } for (const c of m.clips) { const q = restLocal(m); sampleClip(c, c.duration * .37, q, true); const w = new Float32Array(m.nodes.length * 16); localToModel(m, q, w); g.push(S(w)); N.push('clip ' + c.name); }
  let n; const d = take(g.length, (p, k) => (n = X.pm_digest(h, p, k)), Float64Array); X.pm_free(h); const bad = g.map((x, i) => [N[i], x, d[i], Math.abs(x - d[i]) / (1 + Math.abs(x))]).filter(r => !(r[3] < 1e-3));
  check(u, n === g.length && !bad.length, `${g.length} numbers, js ${tj.toFixed(1)} ms, blood ${tb.toFixed(1)} ms ${JSON.stringify(bad.slice(0, 5))}`);
}
