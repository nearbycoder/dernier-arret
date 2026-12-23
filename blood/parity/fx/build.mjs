// Bundles ts.ts:  node blood/parity/fx/build.mjs OUTDIR
import { build } from 'vite'; import path from 'node:path';
const R = path.resolve(import.meta.dirname, '../../..'), out = path.resolve(process.argv[2]);
await build({ root: R, configFile: false, logLevel: 'error', publicDir: false, base: './', worker: { format: 'es', rollupOptions: { output: { entryFileNames: 'lib/[name].js' } } }, build: { assetsDir: 'lib', outDir: out, emptyOutDir: false, minify: false, target: 'esnext', lib: { entry: path.join(import.meta.dirname, 'ts.ts'), formats: ['es'], fileName: () => 'ts.mjs' } } });
