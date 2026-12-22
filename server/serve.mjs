#!/usr/bin/env node
// Dernier Arrêt — local game server. Zero dependencies, Node ≥ 20. Serves dist/ + a small leaderboard API on 127.0.0.1 only.
// usage: node server/serve.mjs [--port 4173] [--no-open] [--dir dist]
import { createServer } from 'node:http';
import { createReadStream, existsSync } from 'node:fs';
import { mkdir, readFile, rename, stat, writeFile } from 'node:fs/promises';
import { brotliCompress, constants, gzip } from 'node:zlib';
import { promisify } from 'node:util';
import { execFile } from 'node:child_process';
import { extname, join, normalize, resolve, sep } from 'node:path';
import { fileURLToPath } from 'node:url';

const args = process.argv.slice(2), opt = (n, d) => { const i = args.indexOf('--' + n); return i < 0 ? d : args[i + 1]; };
const HERE = fileURLToPath(new URL('.', import.meta.url)), ROOT = resolve(HERE, '..', opt('dir', 'dist')), DB = resolve(process.env.DA_DB || join(HERE, 'data', 'leaderboard.json'));
const br = promisify(brotliCompress), gz = promisify(gzip);
const MIME = { '.html': 'text/html; charset=utf-8', '.js': 'text/javascript; charset=utf-8', '.mjs': 'text/javascript; charset=utf-8', '.css': 'text/css; charset=utf-8', '.json': 'application/json; charset=utf-8', '.wgsl': 'text/plain; charset=utf-8', '.svg': 'image/svg+xml', '.txt': 'text/plain; charset=utf-8', '.map': 'application/json', '.glb': 'model/gltf-binary', '.bct': 'application/octet-stream', '.bin': 'application/octet-stream', '.wasm': 'application/wasm', '.png': 'image/png', '.jpg': 'image/jpeg', '.jpeg': 'image/jpeg', '.webp': 'image/webp', '.avif': 'image/avif', '.ico': 'image/x-icon', '.mp3': 'audio/mpeg', '.ogg': 'audio/ogg', '.opus': 'audio/ogg; codecs=opus', '.m4a': 'audio/mp4', '.aac': 'audio/aac', '.wav': 'audio/wav', '.flac': 'audio/flac', '.webm': 'video/webm', '.mp4': 'video/mp4', '.woff2': 'font/woff2', '.woff': 'font/woff', '.ttf': 'font/ttf' };
const TEXT = new Set(['.html', '.js', '.mjs', '.css', '.json', '.wgsl', '.svg', '.txt', '.map']);

// ───────── leaderboard
const KEEP = 500, SHOW = 50; let rows = [], chain = Promise.resolve();
try { const v = JSON.parse(await readFile(DB, 'utf8')); if (Array.isArray(v)) rows = v; } catch (e) { if (e.code !== 'ENOENT') { console.warn('leaderboard unreadable, keeping a copy:', e.message); await rename(DB, DB + '.corrupt-' + Date.now()).catch(() => {}); } }
const save = () => (chain = chain.then(async () => { await mkdir(join(DB, '..'), { recursive: true }); await writeFile(DB + '.tmp', JSON.stringify(rows, null, 1)); await rename(DB + '.tmp', DB); }).catch(e => console.error('leaderboard save failed:', e.message)));
const LIMITS = { score: 1e12, wave: 999, kills: 1e6, headshots: 1e6, shots: 1e7, hits: 1e7, bestCombo: 1000, bestMultikill: 1000, timeSec: 86400 };
function validate(b) {
  if (!b || typeof b !== 'object' || Array.isArray(b)) return 'body must be an object'; const e = {};
  e.name = String(b.name ?? '').normalize('NFC').replace(/[^\p{L}\p{N} ._'’-]/gu, '').replace(/\s+/g, ' ').trim().slice(0, 16); if (!e.name) return 'name required'; if (/^maison\b/i.test(e.name)) return 'reserved name';
  for (const [k, max] of Object.entries(LIMITS)) { const v = b[k]; if (typeof v !== 'number' || !Number.isFinite(v) || v < 0 || v > max) return `bad ${k}`; e[k] = k === 'timeSec' ? Math.round(v * 10) / 10 : Math.floor(v); }
  if (e.headshots > e.kills || e.hits > e.shots || e.bestMultikill > e.kills) return 'inconsistent stats'; if (e.kills === 0 && e.score > 5000) return 'inconsistent score'; if (e.kills > 0 && e.score / e.kills > 100000) return 'implausible score';
  const t = Date.parse(b.date); e.date = new Date(Number.isFinite(t) && Math.abs(t - Date.now()) < 864e5 ? t : Date.now()).toISOString(); return e;
}
const board = w => { const d0 = new Date(); d0.setHours(0, 0, 0, 0); return rows.filter(e => w !== 'day' || Date.parse(e.date) >= +d0).sort((a, b) => b.score - a.score).slice(0, SHOW); };
const json = (res, code, body) => { const s = JSON.stringify(body); res.writeHead(code, { 'content-type': MIME['.json'], 'content-length': Buffer.byteLength(s), 'cache-control': 'no-store' }); res.end(s); };
async function api(req, res, url) {
  if (url.pathname !== '/api/leaderboard') return json(res, 404, { error: 'not found' });
  if (req.method === 'GET') { const b = url.searchParams.get('board') === 'day' ? 'day' : 'all'; return json(res, 200, { board: b, entries: board(b) }); }
  if (req.method !== 'POST') return json(res, 405, { error: 'method' });
  const o = req.headers.origin; if (o && new URL(o).host !== req.headers.host) return json(res, 403, { error: 'origin' }); // other sites must not post here
  if (!/^application\/json/.test(req.headers['content-type'] || '')) return json(res, 415, { error: 'json only' });
  let raw = ''; for await (const c of req) { raw += c; if (raw.length > 4096) return json(res, 413, { error: 'too large' }); }
  let b; try { b = JSON.parse(raw); } catch { return json(res, 400, { error: 'bad json' }); } const e = validate(b); if (typeof e === 'string') return json(res, 422, { error: e });
  if (!rows.some(r => r.date === e.date && r.score === e.score && r.name === e.name)) { rows.push(e); rows.sort((a, c) => c.score - a.score); if (rows.length > KEEP) { const cut = Date.now() - 864e5; rows = rows.filter((r, i) => i < KEEP || Date.parse(r.date) > cut); } await save(); }
  json(res, 201, { entry: e, rank: 1 + rows.filter(r => r.score > e.score).length, rankDay: 1 + board('day').filter(r => r.score > e.score).length, entries: board('all') });
}

// ───────── static files
const packed = new Map(); // path|enc → { mtime, buf }
async function file(req, res, url) {
  if (req.method !== 'GET' && req.method !== 'HEAD') { res.writeHead(405).end(); return; }
  let p; try { p = decodeURIComponent(url.pathname); } catch { res.writeHead(400).end(); return; } if (p.includes('\0')) { res.writeHead(400).end(); return; } if (p.endsWith('/')) p += 'index.html';
  const f = normalize(join(ROOT, p)); if (!f.startsWith(ROOT + sep)) { res.writeHead(403).end(); return; }
  let st; try { st = await stat(f); if (!st.isFile()) throw 0; } catch { res.writeHead(404, { 'content-type': 'text/plain' }); res.end('404'); return; }
  const ext = extname(f).toLowerCase(), etag = `"${st.size.toString(36)}-${Math.floor(st.mtimeMs).toString(36)}"`, hashed = /[-.][A-Za-z0-9_-]{8,}\.(js|css|woff2?|wasm)$/.test(f) || /[\\/]tex[\\/][0-9a-f]{12,}/.test(f);
  const h = { 'content-type': MIME[ext] || 'application/octet-stream', etag, 'last-modified': st.mtime.toUTCString(), 'cache-control': hashed ? 'public, max-age=31536000, immutable' : 'no-cache', 'accept-ranges': 'bytes', 'x-content-type-options': 'nosniff', 'cross-origin-opener-policy': 'same-origin', 'cross-origin-embedder-policy': 'credentialless' };
  if (req.headers['if-none-match'] === etag) { res.writeHead(304, h); res.end(); return; }
  const r = /^bytes=(\d*)-(\d*)$/.exec(req.headers.range || ''); if (r && (r[1] || r[2])) { let a = r[1] ? +r[1] : Math.max(0, st.size - +r[2]), b = r[1] && r[2] ? Math.min(+r[2], st.size - 1) : st.size - 1; if (a > b || a >= st.size) { res.writeHead(416, { 'content-range': `bytes */${st.size}` }); res.end(); return; } res.writeHead(206, { ...h, 'content-range': `bytes ${a}-${b}/${st.size}`, 'content-length': b - a + 1 }); if (req.method === 'HEAD') return void res.end(); return void pipe(createReadStream(f, { start: a, end: b }), res); }
  const ae = String(req.headers['accept-encoding'] || ''), enc = TEXT.has(ext) && st.size > 1024 && st.size < 32e6 ? (/\bbr\b/.test(ae) ? 'br' : /\bgzip\b/.test(ae) ? 'gzip' : '') : '';
  if (enc) { const k = f + '|' + enc; let c = packed.get(k); if (!c || c.m !== st.mtimeMs) { const src = await readFile(f); c = { m: st.mtimeMs, b: enc === 'br' ? await br(src, { params: { [constants.BROTLI_PARAM_QUALITY]: 5 } }) : await gz(src) }; packed.set(k, c); } res.writeHead(200, { ...h, 'content-encoding': enc, vary: 'accept-encoding', 'content-length': c.b.length }); res.end(req.method === 'HEAD' ? undefined : c.b); return; }
  res.writeHead(200, { ...h, 'content-length': st.size }); if (req.method === 'HEAD') return void res.end(); pipe(createReadStream(f, { highWaterMark: 1 << 20 }), res);
}
const pipe = (s, res) => { s.on('error', () => res.destroy()); res.on('close', () => s.destroy()); s.pipe(res); };

const server = createServer((req, res) => { let url; try { url = new URL(req.url, 'http://localhost'); } catch { res.writeHead(400).end(); return; } (url.pathname.startsWith('/api/') ? api : file)(req, res, url).catch(e => { console.error(e); if (!res.headersSent) res.writeHead(500); res.end(); }); });
if (!existsSync(join(ROOT, 'index.html'))) { console.error(`No build found in ${ROOT}. Run "npm run build" first.`); process.exit(1); }
let port = +(opt('port', process.env.PORT || 4173)), tries = 0;
server.on('error', e => { if (e.code === 'EADDRINUSE' && tries++ < 30) server.listen(tries < 30 ? ++port : 0, '127.0.0.1'); else { console.error(e.message); process.exit(1); } });
server.on('listening', () => { const u = `http://localhost:${server.address().port}/`; console.log(`\n  DERNIER ARRÊT → ${u}\n  Leaderboard: ${DB}\n  Ctrl+C to quit.\n`); if (!args.includes('--no-open')) open(u); });
server.listen(port, '127.0.0.1');
function open(u) { const run = (c, a, next) => execFile(c, a, e => { if (e) next?.(); }), manual = () => console.log(`Open ${u} in Chrome.`);
  if (process.platform === 'darwin') run('open', ['-a', 'Google Chrome', u], () => run('open', ['-a', 'Chromium', u], () => run('open', [u], manual))); else if (process.platform === 'win32') run('cmd', ['/c', 'start', 'chrome', u], () => run('cmd', ['/c', 'start', '', u], manual)); else run('google-chrome', [u], () => run('chromium', [u], () => run('xdg-open', [u], manual))); }
const bye = () => { server.close(); server.closeAllConnections?.(); chain.finally(() => process.exit(0)); }; process.on('SIGINT', bye); process.on('SIGTERM', bye);
