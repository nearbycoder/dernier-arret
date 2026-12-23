// tools/wasm.mjs for a page: the same { X, give, take, H }
import { test } from '/web/host.js';
export async function load(url) {
  const { instance } = await WebAssembly.instantiateStreaming(fetch(url), { env: test.env }).catch(async () => WebAssembly.instantiate(await (await fetch(url)).arrayBuffer(), { env: test.env })), X = instance.exports; test.setExports(X); X.__wasm_call_ctors?.();
  const give = (a, f) => { const p = X.blood_alloc(a.byteLength || 1, 16) >>> 0; new Uint8Array(X.memory.buffer).set(new Uint8Array(a.buffer, a.byteOffset, a.byteLength), p); try { return f(p, a.length); } finally { X.blood_free(p, a.byteLength || 1); } };
  const take = (n, f, T = Float32Array) => { const s = n * T.BYTES_PER_ELEMENT, p = X.blood_alloc(s || 1, 16) >>> 0; f(p, n); const r = new T(X.memory.buffer.slice(p, p + s)); X.blood_free(p, s || 1); return r; }; return { X, give, take, H: test.H };
}
