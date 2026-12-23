// low, medium, ultra, high in both builds at one camera: sizes, draws, a PNG pair q_NAME each
import fs from 'node:fs'; import { connect } from '../../tools/cdp.mjs'; const O = new URL('../../../work/blood/engine/shots/', import.meta.url).pathname;
const s = JSON.parse(fs.readFileSync(new URL('../../../public/assets/level/level.json', import.meta.url))).shots.find(x => x.name === (process.argv[2] || 'spawn')), fov = s.fov ? (s.fov > 6.3 ? s.fov * Math.PI / 180 : s.fov) : 1.2, y = s.yaw, p = s.pitch, b = await connect(9410), t = await connect(9411);
const wait = `if(k%4==3) await new Promise(r=>requestAnimationFrame(r));`, png = async (c, f) => fs.writeFileSync(O + f, Buffer.from((await c.call('Page.captureScreenshot', { format: 'png' })).data, 'base64'));
for (const q of ['low', 'medium', 'ultra', 'high']) {
  const [a, c] = await Promise.all([t.ev(`const E=__game.ctx.engine,c=E.camera,cy=Math.cos(${y}/2),sy=Math.sin(${y}/2),cx=Math.cos(${p}/2),sx=Math.sin(${p}/2);c.pos=${JSON.stringify(s.pos)};c.quat=[cy*sx,sy*cx,-sy*sx,cy*cx];c.fovY=${fov}; E.setQuality('${q}'); for(let k=0;k<140;k++){E.render(0,1/60); ${wait}} const x=E.stats; return [x.renderW+'x'+x.renderH,x.draws,x.tris,x.lights,Math.round(x.vramMB),+x.gpuMs.toFixed(1)].join(' ')`),
    b.ev(`__game.quality('${q}'); __game.cam(${[...s.pos, y, p, fov]}); for(let k=0;k<140;k++){__game.steps(1,0); ${wait}} const x=__game.stats(); return [x.w+'x'+x.h,x.draws,x.tris,x.lights,Math.round(x.vram),+x.gpu.toFixed(1)].join(' ')`)]);
  console.log(q.padEnd(7), 'ts', a, '| bl', c); await Promise.all([png(t, `q_${q}.ts.png`), png(b, `q_${q}.bl.png`)]); }
console.log('logs', [...new Set(b.logs)].slice(0, 6)); process.exit(0);
