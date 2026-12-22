import { defineConfig, type Plugin } from 'vite';
import fs from 'node:fs'; import { createHash } from 'node:crypto'; import path from 'node:path';
const MIME: Record<string, string> = { '.json': 'application/json', '.glb': 'model/gltf-binary', '.webp': 'image/webp', '.png': 'image/png', '.jpg': 'image/jpeg', '.svg': 'image/svg+xml', '.woff2': 'font/woff2', '.ogg': 'audio/ogg', '.opus': 'audio/ogg', '.m4a': 'audio/mp4', '.mp3': 'audio/mpeg', '.wav': 'audio/wav' };
/** Vite snapshots public/ at start-up; assets are generated continuously here, so read them straight from disk (404 when missing). */
const liveAssets = (): Plugin => ({ name: 'live-assets', configureServer(s) { const root = path.resolve('public/assets') + path.sep;
  s.middlewares.use((req, res, next) => { const u = decodeURIComponent((req.url || '').split('?')[0]); if (!u.startsWith('/assets/')) return next(); const f = path.resolve('public' + u);
    if (!f.startsWith(root)) { res.statusCode = 403; return res.end(); }
    fs.stat(f, (e, st) => { if (e || !st.isFile()) { res.statusCode = 404; return res.end('missing ' + u); } res.setHeader('Content-Type', MIME[path.extname(f)] || 'application/octet-stream'); res.setHeader('Content-Length', st.size); res.setHeader('Cache-Control', 'no-cache'); const tag = `"${st.size}-${st.mtimeMs}"`; res.setHeader('ETag', tag); if (req.headers['if-none-match'] === tag) { res.statusCode = 304; res.removeHeader('Content-Length'); return res.end(); } fs.createReadStream(f).pipe(res); }); }); } });
// Page reloads are manual: many agents edit this tree at once, HMR would reset running playtests.
/** content hash and size of every shipped asset: cache keys for the hosted build (src/assets.ts) */
const index = () => { const R = path.resolve('public/assets'); return Object.fromEntries((fs.readdirSync(R, { recursive: true }) as string[]).filter(f => !path.basename(f).startsWith('.') && fs.statSync(path.join(R, f)).isFile()).sort().map(f => { const b = fs.readFileSync(path.join(R, f)); return [f.split(path.sep).join('/'), [createHash('sha256').update(b).digest('hex').slice(0, 10), b.length]]; })); };
export default defineConfig(({ command }) => ({
  base: './', // the built game runs from any folder: GitHub Pages serves it under /<repo>/
  define: { __ASSETS__: command === 'build' ? JSON.stringify(index()) : 'null' },
  plugins: [liveAssets()],
  server: { hmr: false, watch: { ignored: ['**/work/**', '**/public/**', '**/docs/**', '**/tools/**'] } },
  build: { target: 'esnext', chunkSizeWarningLimit: 4000, assetsInlineLimit: 0, rollupOptions: { input: { main: 'index.html', viewer: 'viewer.html' } } },
}));
