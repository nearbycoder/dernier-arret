// Runs a Blood wasm module inside node, with the real browser bridge where it needs no browser. For parity tests against src/*.ts.
import fs from 'node:fs'; import zlib from 'node:zlib';
import { test } from '../web/host.js';
export const ROOT = new URL('../..', import.meta.url).pathname;
export const asset = u => { const b = fs.readFileSync(ROOT + 'public' + u); return b[0] === 0x1f && b[1] === 0x8b ? zlib.gunzipSync(b) : b; };
export const buf = b => b.buffer.slice(b.byteOffset, b.byteOffset + b.byteLength);
/** lets the TypeScript modules read /assets from disk */
globalThis.fetch = async u => { const p = String(u).replace(/^file:\/\//, '').replace(/^https?:\/\/[^/]+/, '').split('?')[0]; try { const b = asset(p); return { ok: true, status: 200, json: async () => JSON.parse(b.toString()), arrayBuffer: async () => buf(b) }; } catch { return { ok: false, status: 404 }; } };
export async function load(path) {
  const env = { ...test.env, js_fetch: (p, n) => { const u = new TextDecoder().decode(new Uint8Array(X.memory.buffer, p >>> 0, Number(n))); let b = null; try { b = new Uint8Array(buf(asset(u.split('?')[0]))); } catch { /* 404 */ } test.H.push(b ?? {}); return test.H.length - 1; } };
  let X; const m = await WebAssembly.compile(fs.readFileSync(path)); for (const i of WebAssembly.Module.imports(m)) if (!env[i.name]) throw new Error('missing import ' + i.name);
  X = (await WebAssembly.instantiate(m, { env })).exports; test.setExports(X); X.__wasm_call_ctors?.();
  /** copies a typed array in, calls f(ptr, length), frees it */
  const give = (a, f) => { const p = X.blood_alloc(a.byteLength || 1, 16) >>> 0; new Uint8Array(X.memory.buffer).set(new Uint8Array(a.buffer, a.byteOffset, a.byteLength), p); try { return f(p, a.length); } finally { X.blood_free(p, a.byteLength || 1); } };
  /** calls f(ptr, length) with room for n floats and returns them */
  const take = (n, f, T = Float32Array) => { const s = n * T.BYTES_PER_ELEMENT, p = X.blood_alloc(s || 1, 16) >>> 0; f(p, n); const r = new T(X.memory.buffer.slice(p, p + s)); X.blood_free(p, s || 1); return r; };
  return { X, give, take, H: test.H };
}
export const worst = (a, b) => { if (a.length !== b.length) return Infinity; let m = 0; for (let i = 0; i < a.length; i++) { const d = Math.abs(a[i] - b[i]); if (!(d <= m)) m = d; } return m; };
export const check = (name, ok, info = '') => { console.log(ok ? '  ok  ' : ' FAIL ', name, info); if (!ok) process.exitCode = 1; };
