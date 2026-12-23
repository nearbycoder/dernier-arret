// Both overlays as pages next to each other: work/blood/ui/site/{ts,bl}/.   node blood/parity/ui/build.mjs [ts|bl]      serve: node server/serve.mjs --port 4407 --no-open --dir work/blood/ui/site
import fs from 'node:fs'; import path from 'node:path'; import { execFileSync } from 'node:child_process';
const R = path.resolve(import.meta.dirname, '../../..'), S = path.join(R, 'work/blood/ui/site'), only = process.argv[2]; fs.mkdirSync(S, { recursive: true });
const link = d => { fs.mkdirSync(d, { recursive: true }); if (!fs.existsSync(path.join(d, 'assets'))) fs.symlinkSync(path.join(R, 'public/assets'), path.join(d, 'assets')); }; link(S); link(path.join(S, 'ts')); fs.writeFileSync(path.join(S, 'index.html'), '<a href="ts/ts.html">TypeScript</a> <a href="bl/">Blood</a>');
// before anything else: known dice, and a record of every element.animate
const PRE = `const P=new URLSearchParams(location.search);if(P.has('calm'))localStorage.setItem('da.ui','{"dot":true,"calm":true}');else if(!P.has('keep'))localStorage.clear();if(P.has('name'))localStorage.setItem('da.name',P.get('name'));globalThis.__seed=7;globalThis.__anims=[];{const a=Element.prototype.animate;Element.prototype.animate=function(f,o){__anims.push([this.tagName.toLowerCase()+'.'+(this.getAttribute('class')||''),f,o]);return a.call(this,f,o)}}`;
const page = (head, body) => `<!doctype html><html lang="en"><head><meta charset="utf-8"><title>overlay</title>${head}<style>html,body{margin:0;height:100%;background:#1b2026;overflow:hidden}#gfx{position:fixed;inset:0;width:100vw;height:100vh;display:block}#ui{position:fixed;inset:0}</style><script>${PRE}</script></head><body><canvas id="gfx"></canvas><div id="ui"></div>${body}</body></html>`;
if (only !== 'bl') {
  const src = path.join(import.meta.dirname, 'ts.html'); fs.writeFileSync(src, page('', '<script type="module" src="./ts.ts"></script>'));
  const { build } = await import('vite'); try { await build({ configFile: false, root: import.meta.dirname, base: './', logLevel: 'warn', publicDir: false, define: { __ASSETS__: 'null' }, build: { target: 'esnext', outDir: path.join(S, 'ts'), emptyOutDir: false, assetsDir: 'js', assetsInlineLimit: 0, cssMinify: false /* the minifier drops the "translate" that centres .note */, rollupOptions: { input: src } } }); } finally { fs.rmSync(src); }
}
if (only !== 'ts') {
  const w = path.join(R, 'work/blood/ui/overlay.wasm'), d = path.join(S, 'bl'); execFileSync(path.join(R, 'blood/tools/w.sh'), ['ui,parity/ui', 'wasm', 'parity/ui', w], { stdio: 'inherit' }); execFileSync('node', [path.join(R, 'blood/tools/pack.mjs'), w, d], { stdio: 'inherit' });
  fs.writeFileSync(path.join(d, 'index.html'), page('<link rel="stylesheet" href="./ui.css">', `<script type="module">import { start } from './host.js'; const n = Date.now; Date.now = () => __seed; await start(document.getElementById('gfx'), document.getElementById('ui')); Date.now = n; globalThis.__ready = true;</script>`));
}
