// The one way to read a file from /assets. Works from any folder (GitHub Pages serves the game under /<repo>/), unpacks gzip by magic number,
// retries stalled transfers and, on the hosted build, keeps files in the browser so that the next visit does not download them again.
const INDEX = globalThis.__ASSETS__ ?? null, page = globalThis.document?.baseURI ?? 'http://localhost/', STORE = 'dernier-arret', ROOT = new URL('./', page).pathname;
/** true when served by the local server: there is a leaderboard API, and the disk is right here */
export const LOCAL = /^(localhost|127\.|\[::1\]|$)/.test(globalThis.location?.hostname ?? '');
/** download progress, in bytes on the wire. `last`: when something last arrived */
export const net = { got: 0, last: 0, loading: 0 };
/** true once a run on the hosted build has kept its files in this browser */
export const visited = async () => LOCAL || !INDEX || (await globalThis.caches?.has(STORE).catch(() => false) ?? false);
const wrap = (status, data) => ({ ok: !!data, status, arrayBuffer: async () => data });
const WIDTH = 16, wants = [], open = new Map(); let pool = [], id = 0;
function send(url) {
  if (!pool.length) { pool = Array.from({ length: 4 }, () => new Worker(new URL('./assets.worker.js', import.meta.url), { type: 'module' })); for (const w of pool) w.onmessage = e => { const n = e.data; if ('got' in n) { net.got += n.got; net.last = performance.now(); } else { open.get(n.id)?.(n); open.delete(n.id); } }; if (INDEX && !LOCAL) void tidy(); }
  return new Promise((ok, no) => { const k = ++id; open.set(k, n => (n.error ? no(new Error(`${url}: ${n.error}`)) : ok(wrap(n.status, n.data)))); pool[k % pool.length].postMessage({ id: k, url, keep: INDEX && !LOCAL && 'caches' in globalThis ? STORE : '' }); });
}
export async function assetFetch(u) {
  const a = new URL(u, page); if (a.origin === new URL(page).origin && a.pathname.startsWith('/assets/')) a.pathname = ROOT + a.pathname.slice(1);
  if (INDEX) { const e = INDEX[a.pathname.slice(ROOT.length + 7)]; if (!e) return wrap(404, null); a.search = '?v=' + e[0]; }
  if (net.loading >= WIDTH) await new Promise(r => wants.push(r)); net.loading++; try { return await send(a.href); } finally { net.loading--; wants.shift()?.(); }
}
/** forget files of earlier releases */
async function tidy() { try { const c = await caches.open(STORE), live = new Set(Object.values(INDEX).map(v => v[0])); for (const r of await c.keys()) if (!live.has(new URL(r.url).searchParams.get('v') || '')) await c.delete(r); } catch { /* private mode */ } }
