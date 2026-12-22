// Downloads, unpacks and keeps asset files off the main thread. See assets.ts
export interface Job { id: number; url: string; /** cache storage name, '' = do not keep */ keep: string }
export type Note = { id: number; got: number } | { id: number; status: number; data: ArrayBuffer | null; error?: string };
const W = self as unknown as { onmessage: (e: MessageEvent<Job>) => void; postMessage(m: Note, t?: Transferable[]): void };
const STALL = 30000, TRIES = 4, wait = (ms: number) => new Promise(r => setTimeout(r, ms));
const gunzip = (b: Uint8Array<ArrayBuffer>) => new Response(new Blob([b]).stream().pipeThrough(new DecompressionStream('gzip'))).arrayBuffer();
/** a slow connection is fine, a silent one is not: gives up when nothing arrives for STALL ms */
async function download(j: Job): Promise<{ status: number; b: Uint8Array<ArrayBuffer> | null }> {
  const c = new AbortController(); let t = setTimeout(() => c.abort(), STALL), got = 0; const alive = () => { clearTimeout(t); t = setTimeout(() => c.abort(), STALL); };
  try {
    const r = await fetch(j.url, { signal: c.signal, cache: j.keep ? 'no-store' : 'default' }); if (!r.ok || !r.body) return { status: r.status, b: null };
    const parts: Uint8Array[] = [], rd = r.body.getReader(); for (;;) { const { done, value } = await rd.read(); if (done) break; alive(); parts.push(value); got += value.length; W.postMessage({ id: j.id, got: value.length }); }
    const b = new Uint8Array(got); let o = 0; for (const p of parts) { b.set(p, o); o += p.length; } return { status: 200, b };
  } catch (e) { if (got) W.postMessage({ id: j.id, got: -got }); throw e; } finally { clearTimeout(t); }
}
W.onmessage = async e => {
  const j = e.data; let error = '';
  const store = j.keep ? await caches.open(j.keep).catch(() => null) : null, hit = await store?.match(j.url).catch(() => undefined);
  for (let i = 0; i < TRIES; i++) try {
    let b: Uint8Array<ArrayBuffer>;
    if (hit && !i) { b = new Uint8Array(await hit.arrayBuffer()); W.postMessage({ id: j.id, got: b.length }); }
    else { const r = await download(j); if (!r.b) { if (r.status === 429 || r.status >= 500) { error = 'status ' + r.status; await wait(1500 * 2 ** i); continue; } return W.postMessage({ id: j.id, status: r.status, data: null }); }
      b = r.b; await store?.put(j.url, new Response(b)).catch(() => { /* disk quota: simply not kept */ }); }
    const data = b[0] === 0x1f && b[1] === 0x8b ? await gunzip(b) : b.buffer; return W.postMessage({ id: j.id, status: 200, data }, [data]);
  } catch (x) { error = String(x); await wait(600 * 2 ** i); }
  W.postMessage({ id: j.id, status: 0, data: null, error });
};
