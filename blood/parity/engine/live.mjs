// real frames through requestAnimationFrame, one build after the other: fps, cpu, gpu, culled. then presets, sizes, hdr on Blood
import fs from 'node:fs'; import { connect, sleep } from '../../tools/cdp.mjs'; const O = new URL('../../../work/blood/engine/shots/', import.meta.url).pathname;
const L = JSON.parse(fs.readFileSync(new URL('../../../public/assets/level/level.json', import.meta.url))), b = await connect(9410), t = await connect(9411), old = new Set(b.logs); b.logs.length = 0;
const cam = s => ({ pos: s.pos, y: s.yaw, p: s.pitch, fov: s.fov ? (s.fov > 6.3 ? s.fov * Math.PI / 180 : s.fov) : 1.2 });
if (process.argv[2] !== 'presets') for (const n of ['spawn', 'fire', 'hall_wide', 'mound_top']) { const s = cam(L.shots.find(x => x.name === n)), o = {};
  const loop = step => `const f=[]; let l=performance.now(), cpu=0; for(let i=0;i<130;i++){ await new Promise(r=>requestAnimationFrame(r)); const a=performance.now(); ${step}; if(i>=40){cpu+=performance.now()-a; f.push(a-l);} l=a; }`;
  o.ts = await t.ev(`const E=__game.ctx.engine,c=E.camera,cy=Math.cos(${s.y}/2),sy=Math.sin(${s.y}/2),cx=Math.cos(${s.p}/2),sx=Math.sin(${s.p}/2);c.pos=${JSON.stringify(s.pos)};c.quat=[cy*sx,sy*cx,-sy*sx,cy*cx];c.fovY=${s.fov};${loop('E.render(1/60,1/60)')} const x=E.stats; return {cpu:cpu/90,ms:f.reduce((a,b)=>a+b)/f.length,draws:x.draws,tris:x.tris,culled:x.culled,gpu:x.gpuMs}`);
  o.bl = await b.ev(`__game.cam(${[...s.pos, s.y, s.p, s.fov]});${loop('__game.steps(1,1/60)')} const x=__game.stats(); return {cpu:cpu/90,ms:f.reduce((a,b)=>a+b)/f.length,draws:x.draws,tris:x.tris,culled:x.culled,gpu:x.gpu}`);
  for (const k of ['ts', 'bl']) console.log(n.padEnd(10), k, Object.entries(o[k]).map(([a, v]) => `${a} ${+v.toFixed?.(2)}`).join('  ')); }
else { const s = cam(L.shots.find(x => x.name === 'spawn')), png = async f => fs.writeFileSync(O + f, Buffer.from((await b.call('Page.captureScreenshot', { format: 'png' })).data, 'base64'));
  await b.ev(`__game.cam(${[...s.pos, s.y, s.p, s.fov]})`); const go = (pre, n = 25) => b.ev(`${pre}; for(let i=0;i<${n};i++){await new Promise(r=>requestAnimationFrame(r)); __game.steps(1,1/60);} const x=__game.stats(); return [x.w,x.h,x.ow,x.oh,+x.gpu.toFixed(1),Math.round(x.vram)].join(' ')`);
  for (const q of ['low', 'medium', 'ultra', 'high']) { console.log(q, await go(`__game.quality('${q}')`)); await png(`q_${q}.png`); }
  for (const [w, h] of [[640, 900], [1720, 720], [333, 211], [1280, 800]]) { await b.size(w, h, 1); await sleep(80); console.log(w, h, await go('')); }
  console.log('scale .5', await go('__game.scale(.5)'), '| 1', await go('__game.scale(1)')); console.log('hdr', await go('__game.hdr(1)', 60)); await png('hdr.png'); console.log('sdr', await go('__game.hdr(0)', 40)); await png('sdr.png'); }
console.log('logs', [...new Set(b.logs)].filter(x => !old.has(x)).slice(0, 6), await b.ev('return globalThis.__dead ?? "alive"')); process.exit(0);
