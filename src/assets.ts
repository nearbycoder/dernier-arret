// The one way to read a file from /assets. Works from any folder (GitHub Pages serves the game under /<repo>/), unpacks gzip by magic number,
// retries stalled transfers and, on the hosted build, keeps files in the browser so that the next visit does not download them again.
import type { Job, Note } from './assets.worker.ts';
declare const __ASSETS__: Record<string, [hash: string, bytes: number]> | null; // filled in by vite.config.ts for production builds
const INDEX = typeof __ASSETS__ === 'undefined' ? null : __ASSETS__, page = globalThis.location?.href ?? 'http://localhost/', STORE = 'dernier-arret';
let base = '/'; try { base = import.meta.env.BASE_URL || '/'; } catch { /* node */ } const ROOT = new URL(base, page).pathname;
/** true when served by server/serve.mjs or vite: there is a leaderboard API, and the disk is right here */
export const LOCAL = /^(localhost|127\.|\[::1\]|$)/.test(globalThis.location?.hostname ?? '');
/** download progress, in bytes on the wire. `last`: when something last arrived */
export const net = { got: 0, last: 0, loading: 0 };
/** true once a run on the hosted build has kept its files in this browser */
export const visited = async () => LOCAL || !INDEX || (await globalThis.caches?.has(STORE).catch(() => false) ?? false);
export interface Asset { ok: boolean; status: number; json(): Promise<any>; arrayBuffer(): Promise<ArrayBuffer> }
const wrap = (status: number, data: ArrayBuffer | null): Asset => ({ ok: !!data, status, arrayBuffer: async () => data!, json: async () => JSON.parse(new TextDecoder().decode(data!)) });
const WIDTH = 16, wants: (() => void)[] = [], open = new Map<number, (n: { status: number; data: ArrayBuffer | null; error?: string }) => void>(); let pool: Worker[] = [], id = 0;
function send(url: string): Promise<Asset> {
  if (!pool.length) { pool = Array.from({ length: 4 }, () => new Worker(new URL('./assets.worker.ts', import.meta.url), { type: 'module' })); for (const w of pool) w.onmessage = (e: MessageEvent<Note>) => { const n = e.data; if ('got' in n) { net.got += n.got; net.last = performance.now(); } else { open.get(n.id)?.(n); open.delete(n.id); } }; if (INDEX && !LOCAL) void tidy(); }
  return new Promise((ok, no) => { const k = ++id; open.set(k, n => (n.error ? no(new Error(`${url}: ${n.error}`)) : ok(wrap(n.status, n.data)))); pool[k % pool.length].postMessage({ id: k, url, keep: INDEX && !LOCAL && 'caches' in globalThis ? STORE : '' } satisfies Job); });
}
export async function assetFetch(u: string | URL): Promise<Asset> {
  if (typeof Worker === 'undefined') { const r = await fetch(u); if (!r.ok) return wrap(r.status, null); if (/\.json$/.test(String(u))) return r as unknown as Asset; const b = await r.arrayBuffer(); return wrap(200, new Uint16Array(b, 0, 1)[0] === 0x8b1f ? await new Response(new Blob([b]).stream().pipeThrough(new DecompressionStream('gzip'))).arrayBuffer() : b); } // tests
  const a = new URL(u, page); if (a.origin === new URL(page).origin && a.pathname.startsWith('/assets/')) a.pathname = ROOT + a.pathname.slice(1);
  if (INDEX) { const e = INDEX[a.pathname.slice(ROOT.length + 7)]; if (!e) return wrap(404, null); a.search = '?v=' + e[0]; }
  if (net.loading >= WIDTH) await new Promise<void>(r => wants.push(r)); net.loading++; try { return await send(a.href); } finally { net.loading--; wants.shift()?.(); }
}
/** forget files of earlier releases */
async function tidy() { try { const c = await caches.open(STORE), live = new Set(Object.values(INDEX!).map(v => v[0])); for (const r of await c.keys()) if (!live.has(new URL(r.url).searchParams.get('v') || '')) await c.delete(r); } catch { /* private mode */ } }
/** `p`, or an error once neither it nor the network has moved for `sec` seconds: a promise that never settles must end in a message, not in a frozen percentage */
export const within = <T>(p: Promise<T>, what: string, sec = 90): Promise<T> => { const t0 = performance.now(); let t: any; return Promise.race([p, new Promise<never>((_, no) => { t = setInterval(() => { if (performance.now() - Math.max(t0, net.last) > sec * 1000) no(new Error('timeout: ' + what)); }, 1000); })]).finally(() => clearInterval(t)); };
