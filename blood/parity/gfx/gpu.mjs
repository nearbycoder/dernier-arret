// Drives page.js:  node blood/parity/gfx/gpu.mjs CHROME_PORT SERVER_PORT
import fs from 'node:fs'; import path from 'node:path';
const sleep = ms => new Promise(r => setTimeout(r, ms));
/** a tab of its own, so that several runs can go side by side */
async function tab(port) { const t = await (await fetch(`http://127.0.0.1:${port}/json/new?about:blank`, { method: 'PUT' })).json(), ws = new WebSocket(t.webSocketDebuggerUrl), w = new Map(), logs = [], bad = []; await new Promise(r => (ws.onopen = r)); let id = 0;
  ws.onmessage = m => { const d = JSON.parse(m.data); if (d.id) { w.get(d.id)?.(d); w.delete(d.id); } else if (d.method === 'Runtime.consoleAPICalled' && /error|warn/.test(d.params.type)) logs.push(d.params.args.map(a => a.value ?? a.description ?? '').join(' ').slice(0, 400)); else if (d.method === 'Runtime.exceptionThrown') logs.push('EXC ' + (d.params.exceptionDetails.exception?.description ?? '').slice(0, 400)); else if (d.method === 'Network.responseReceived' && d.params.response.status >= 400) bad.push(d.params.response.status + ' ' + d.params.response.url); };
  const call = (method, params = {}) => new Promise(r => { w.set(++id, d => r(d.result ?? d)); ws.send(JSON.stringify({ id, method, params })); }); for (const d of ['Runtime', 'Network', 'Page']) await call(d + '.enable');
  const ev = async code => { const r = await call('Runtime.evaluate', { expression: `(async()=>{${code}})()`, awaitPromise: true, returnByValue: true }); return r.exceptionDetails ? { error: r.exceptionDetails.exception?.description } : r.result?.value; };
  return { call, ev, logs, bad, close: async () => { ws.close(); await fetch(`http://127.0.0.1:${port}/json/close/${t.id}`); } }; }
const [cp, sp] = process.argv.slice(2), R = path.resolve(import.meta.dirname, '../../..'), A = path.join(R, 'public/assets'), c = await tab(cp), only = process.argv[4];
const show = (n, r) => console.log(n.padEnd(10), JSON.stringify(r)?.slice(0, 1500)); let last = 0;
await c.call('Page.navigate', { url: `http://127.0.0.1:${sp}/gpu.html` }); for (let i = 0; i < 60 && !c.logs.length && !(await c.ev('return !!globalThis.ready')); i++) await sleep(100);
const ev = async (n, code) => { const t = Date.now(), r = await c.ev(code); show(n, r); const e = await c.ev('return T.errors.length'); if (e > last) { show('  GPU ERR', await c.ev(`return T.errors.slice(${last}, ${last} + 3)`)); last = e; } console.log(' '.repeat(10), `${Date.now() - t} ms`); return r; };
if (!(await c.ev('return !!globalThis.ready'))) { console.log('page did not start', c.logs); process.exit(1); }
show('device', await c.ev('return T.info')); const lv = fs.readFileSync(path.join(A, 'level/level.json'), 'utf8');
const want = n => !only || only.split(',').includes(n);
if (want('level')) await ev('level', `return T.level(await fetch('/assets/level/level.json').then(r => r.text()), '/assets/decals/atlas.json', 2048)`);
if (want('occ')) await ev('occlusion', 'return T.occlusion()');
if (want('timer')) await ev('timer', 'return T.timer()');
if (want('grow')) await ev('grow', 'return T.grow()');
if (want('lods')) await ev('lods', 'return T.lods()');
const all = fs.readdirSync(A, { recursive: true }).filter(f => /\.bct$/.test(f) && !/\.top\.bct$/.test(f) && !/^(decals|level\/refl)/.test(f)).sort().map(f => '/assets/' + f);
if (want('small')) await ev('small', `return T.textures(${JSON.stringify(all.filter(f => !/level\//.test(f)))}, 0, 512)`);
if (want('lightmap')) await ev('lightmap', `return T.textures(${JSON.stringify(JSON.parse(lv).lightmaps.map(l => l.url))}, 0, 8192, 1)`);
if (want('full')) { const sum = { n: 0, bytes: 0, differ: 0, white: 0, worst_poll: 0, busy: 0, blood: 0, ts: 0 }, L = all.filter(f => !/level\//.test(f)); for (let i = 0; i < L.length; i += 60) { const r = await c.ev(`return T.textures(${JSON.stringify(L.slice(i, i + 60))}, 0, 8192)`); if (r.error) { show('full', r); break; } sum.n += r.n; sum.bytes += r.bytes; sum.differ += r.differ.length; if (r.differ.length) show('  differ', r.differ.slice(0, 2)); sum.white += r.white; sum.worst_poll = Math.max(sum.worst_poll, r.poll); sum.busy += r.busy; sum.blood += r.blood; sum.ts += r.ts; } show('full', sum); show('  errors', await c.ev('return T.errors.slice(0, 3)')); }
if (c.logs.length) show('logs', c.logs.slice(0, 8)); if (c.bad.length) show('http', c.bad.slice(0, 8)); await c.close();
