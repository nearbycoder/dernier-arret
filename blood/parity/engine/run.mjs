// The Blood engine and the TypeScript one side by side in two headless Chromes: the 13 level shots, characters with wounds, presets, sizes, HDR, frame times.
//   node blood/parity/engine/run.mjs [shots,bodies,presets,live,sizes] [nobuild]     pictures: work/blood/engine/shots (left TypeScript, right Blood in sheet*.png)
// Needs the TypeScript build in dist/. Ports: pages 4410 (Blood) 4411 (TypeScript), Chromes 9410 9411. Servers and Chromes already there are used and left alone.
import fs from 'node:fs'; import path from 'node:path'; import { spawn, spawnSync } from 'node:child_process'; import { connect, sleep } from '../../tools/cdp.mjs';
const R = new URL('../../../', import.meta.url).pathname, W = R + 'work/blood/engine/', want = (process.argv[2] || 'shots,bodies,presets,live,sizes').split(','), mine = []; fs.mkdirSync(W + 'shots', { recursive: true });
const sh = (c, ...a) => { const r = spawnSync(c, a, { cwd: R, stdio: 'inherit' }); if (r.status) { stop(); process.exit(1); } }, node = (f, ...a) => sh('node', path.join(R, 'blood/parity/engine', f), ...a);
const up = async u => { try { return (await fetch(u)).ok; } catch { return false; } }, bg = async (u, c, a, env) => { if (await up(u)) return; mine.push(spawn(c, a, { cwd: R, stdio: 'ignore', env: { ...process.env, ...env } })); for (let i = 0; i < 60 && !(await up(u)); i++) await sleep(250); }, stop = () => mine.forEach(p => p.kill());
if (!process.argv.includes('nobuild')) { sh('blood/tools/w.sh', 'engine,parity/engine', 'wasm', 'parity/engine', W + 'app.wasm'); sh('node', 'blood/tools/pack.mjs', W + 'app.wasm', 'work/blood/play-engine'); }
await Promise.all([bg('http://localhost:4410/', 'node', ['server/serve.mjs', '--port', '4410', '--no-open', '--dir', 'work/blood/play-engine'], { DA_DB: W + 'db.json' }), bg('http://localhost:4411/', 'node', ['server/serve.mjs', '--port', '4411', '--no-open'], { DA_DB: W + 'db.json' }), ...[9410, 9411].map(p => bg(`http://127.0.0.1:${p}/json`, 'blood/tools/chrome.sh', [String(p)]))]);
const [b, t] = await Promise.all([connect(9410), connect(9411)]); await b.size(1280, 800, 1); await t.size(1280, 800, 1);
await Promise.all([b.call('Page.navigate', { url: 'http://localhost:4410/' }), t.call('Page.navigate', { url: 'http://localhost:4411/?q=high' })]); let r = []; const t0 = Date.now();
while (Date.now() - t0 < 90000) { await sleep(400); r = await Promise.all([b.ev(`return globalThis.__dead ?? globalThis.__game?.stage?.()?.[0]`), t.ev(`return globalThis.__game?.ctx?.phase`)]); if (r[0] === 6 && r[1] === 'menu') break; }
console.log('loaded', Date.now() - t0, 'ms', r, b.logs.slice(0, 5)); if (r[0] !== 6 || r[1] !== 'menu') { stop(); process.exit(1); }
await t.ev(`__game.step(1,0); document.getElementById('ui').style.display='none'; __game.ctx.engine.dyn.enabled=false`); await b.ev(`__game.pin(1)`); b.close(); t.close();
// moving frames first; `still` (steady lamps, no grain, no particles) stays on for everything after it
if (want.includes('live')) node('live.mjs'); if (want.includes('sizes')) node('live.mjs', 'presets');
if (want.includes('shots')) { const N = JSON.parse(fs.readFileSync(R + 'public/assets/level/level.json')).shots.map(s => s.name).join(','); node('shots.mjs', '', '60', 'still'); node('diff.mjs', N); } else node('shots.mjs', 'spawn', '10', 'still');
if (want.includes('presets')) { node('presets.mjs'); node('diff.mjs', 'q_low,q_medium,q_ultra,q_high'); } if (want.includes('bodies')) { node('bodies.mjs', 'coat.glb'); node('diff.mjs', 'bodies'); }
stop(); process.exit(0);
