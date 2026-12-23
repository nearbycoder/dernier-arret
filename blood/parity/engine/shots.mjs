// both builds at the same cameras → PNG pairs + mean absolute difference + stats.  node shots.mjs [shot,shot] [frames]
import fs from 'node:fs'; import { connect, sleep } from '../../tools/cdp.mjs';
const O = new URL('../../../work/blood/engine/shots/', import.meta.url).pathname; fs.mkdirSync(O, { recursive: true });
const L = JSON.parse(fs.readFileSync(new URL('../../../public/assets/level/level.json', import.meta.url))), want = (process.argv[2] || undefined)?.split(','), S = L.shots.filter(s => !want || want.includes(s.name)), N = +(process.argv[3] || 60);
const PACE = process.argv.includes('paced') ? 1 : 10, DT = process.argv.includes('live') ? 1 / 60 : 0, LI = 23, torch = process.argv.includes('torch');
const b = await connect(9410), t = await connect(9411); await b.size(1280, 800, 1); await t.size(1280, 800, 1);
if (!(await t.ev(`return !!globalThis.__game?.ready?.()||!!globalThis.__ts`))) { await t.call('Page.navigate', { url: 'http://localhost:4411/?q=high' }); for (let i = 0; i < 150; i++) { await sleep(300); if (await t.ev(`return !!globalThis.__game && !!document.querySelector('canvas') && (__game.ready?.() ?? __game.ctx?.phase === 'menu')`)) break; } }
console.log('ts', await t.ev(`globalThis.__ts=1; const g=__game; return [Object.keys(g).slice(0,60).join(' '), (g.ctx||g).phase]`));
const png = async (c, f) => { const r = await c.call('Page.captureScreenshot', { format: 'png' }); fs.writeFileSync(f, Buffer.from(r.data, 'base64')); };
console.log(await t.ev(`__game.step(1,0); document.getElementById('ui').style.display='none'; const E=(__game.ctx||__game).engine; E.dyn.enabled=false; return [document.body.innerHTML.slice(0,200), E.quality]`));
await b.ev(`__game.pin(1)`);
if (process.argv.includes('still')) { // steady lamps, no grain, no particles
  console.log(await t.ev(`const E=__game.ctx.engine; for(const l of __game.ctx.level.lights){const h=E.lightByName(l.name); if(h)h.desc.flicker='none';} E.post.grain=0; E.skip.delete('particles'); for(let i=0;i<900&&(i<5||E.stats.lights!==${LI});i++){E.render(1/60,1/60); if(i%10==9) await new Promise(r=>requestAnimationFrame(r));} E.skip.add('particles'); return E.stats.lights`), await b.ev(`__game.still(1); __game.skip(); let n; for(let i=0;i<900&&(i<5||(n=__game.stats().lights)!==${LI});i++){__game.steps(1,1/60); if(i%10==9) await new Promise(r=>requestAnimationFrame(r));} __game.skip('particles'); return n`)); }
for (const s of S) { const fov = s.fov ? (s.fov > 6.3 ? s.fov * Math.PI / 180 : s.fov) : 1.2, y = s.yaw, p = s.pitch;
  const tq = `const E=(__game.ctx||__game).engine,c=E.camera,cy=Math.cos(${y}/2),sy=Math.sin(${y}/2),cx=Math.cos(${p}/2),sx=Math.sin(${p}/2);c.pos=${JSON.stringify(s.pos)};c.quat=[cy*sx,sy*cx,-sy*sx,cy*cx];c.fovY=${fov};`;
  const [ts, bs] = await Promise.all([t.ev(`${tq} for(let k=0;k<${N};k++){E.render(${DT},1/60); if(k%${PACE}==${PACE-1}) await new Promise(r=>requestAnimationFrame(r));} await E.device.queue.onSubmittedWorkDone(); const x=E.stats; return {cpu:x.cpuMs,gpu:x.gpuMs,draws:x.draws,tris:x.tris,shadowTris:x.trisBy.shadow,instances:x.instances,lights:x.lights,culled:x.culled,w:x.renderW,h:x.renderH,ow:x.outW,oh:x.outH,vram:x.vramMB,passes:{...x.passes}}`),
    b.ev(`__game.cam(${[...s.pos, y, p, fov]}); for(let k=0;k<${N};k++){__game.steps(1,${DT}); if(k%${PACE}==${PACE-1}) await new Promise(r=>requestAnimationFrame(r));} return __game.stats()`)]);
  await Promise.all([png(t, O + s.name + '.ts.png'), png(b, O + s.name + '.bl.png')]);
  const f = x => x && !x.error ? `${x.w}x${x.h} draws ${x.draws} tris ${x.tris} sh ${Math.round(x.shadowTris)} inst ${x.instances} li ${x.lights} cull ${x.culled} cpu ${(+x.cpu).toFixed(2)} gpu ${(+x.gpu).toFixed(2)} vram ${Math.round(x.vram)}` : JSON.stringify(x);
  console.log(s.name + '\n  ts ' + f(ts) + '\n  bl ' + f(bs)); if (process.argv.includes('passes')) for (const k of new Set([...Object.keys(ts.passes), ...Object.keys(bs.passes)])) console.log('   ', k.padEnd(10), (ts.passes[k] ?? 0).toFixed(2), (bs.passes[k] ?? 0).toFixed(2)); }
console.log([...new Set(b.logs)].slice(0, 8).join('\n').slice(0, 3000)); process.exit(0);
