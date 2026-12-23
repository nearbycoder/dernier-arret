#!/usr/bin/env node
// Puts a playable folder together: wasm + bridge + shaders + styles + assets.   node blood/tools/pack.mjs APP.wasm OUTDIR [--release]
// Plain: assets are a link to public/assets, for local work. --release: assets are copied and indexed (content hash, size) for hosting.
import fs from 'node:fs'; import path from 'node:path'; import { createHash } from 'node:crypto';
const R = path.resolve(import.meta.dirname, '../..'), [wasm, out, mode] = process.argv.slice(2), web = path.join(R, 'blood/web'), A = path.join(R, 'public/assets');
fs.mkdirSync(out, { recursive: true }); for (const f of fs.readdirSync(web)) if (f !== 'shaders') fs.copyFileSync(path.join(web, f), path.join(out, f));
fs.copyFileSync(wasm, path.join(out, 'app.wasm')); fs.writeFileSync(path.join(out, 'ui.css'), fs.readFileSync(path.join(web, 'ui.css'), 'utf8').replaceAll('url(/assets/', 'url(assets/'));
fs.writeFileSync(path.join(out, 'shaders.txt'), fs.readdirSync(path.join(web, 'shaders')).sort().map(f => `//#file ${f.replace('.wgsl', '')}\n${fs.readFileSync(path.join(web, 'shaders', f), 'utf8').trimEnd()}\n`).join(''));
for (const f of fs.readdirSync(path.join(R, 'public'))) if (f !== 'assets' && fs.statSync(path.join(R, 'public', f)).isFile()) fs.copyFileSync(path.join(R, 'public', f), path.join(out, f));
const to = path.join(out, 'assets'); if (mode === '--release') {
  fs.rmSync(to, { recursive: true, force: true }); const index = {};
  for (const f of fs.readdirSync(A, { recursive: true }).filter(f => !path.basename(f).startsWith('.') && fs.statSync(path.join(A, f)).isFile()).sort()) { const b = fs.readFileSync(path.join(A, f)); index[f] = [createHash('sha256').update(b).digest('hex').slice(0, 10), b.length]; fs.mkdirSync(path.dirname(path.join(to, f)), { recursive: true }); fs.writeFileSync(path.join(to, f), b); }
  const h = path.join(out, 'index.html'); fs.writeFileSync(h, fs.readFileSync(h, 'utf8').replace('<!--ASSETS-->', `<script>globalThis.__ASSETS__=${JSON.stringify(index)}</script>`));
} else if (!fs.existsSync(to)) fs.symlinkSync(A, to);
console.log('packed', out);
