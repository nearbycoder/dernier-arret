const W = self;
const STALL = 30000, TRIES = 4, wait = (ms)=>new Promise((r)=>setTimeout(r, ms));
const gunzip = (b)=>new Response(new Blob([
        b
    ]).stream().pipeThrough(new DecompressionStream('gzip'))).arrayBuffer();
async function download(j) {
    const c = new AbortController();
    let t = setTimeout(()=>c.abort(), STALL), got = 0;
    const alive = ()=>{
        clearTimeout(t);
        t = setTimeout(()=>c.abort(), STALL);
    };
    try {
        const r = await fetch(j.url, {
            signal: c.signal,
            cache: j.keep ? 'no-store' : 'default'
        });
        if (!r.ok || !r.body) return {
            status: r.status,
            b: null
        };
        const parts = [], rd = r.body.getReader();
        for(;;){
            const { done, value } = await rd.read();
            if (done) break;
            alive();
            parts.push(value);
            got += value.length;
            W.postMessage({
                id: j.id,
                got: value.length
            });
        }
        const b = new Uint8Array(got);
        let o = 0;
        for (const p of parts){
            b.set(p, o);
            o += p.length;
        }
        return {
            status: 200,
            b
        };
    } catch (e) {
        if (got) W.postMessage({
            id: j.id,
            got: -got
        });
        throw e;
    } finally{
        clearTimeout(t);
    }
}
W.onmessage = async (e)=>{
    const j = e.data;
    let error = '';
    const store = j.keep ? await caches.open(j.keep).catch(()=>null) : null, hit = await store?.match(j.url).catch(()=>undefined);
    for(let i = 0; i < TRIES; i++)try {
        let b;
        if (hit && !i) {
            b = new Uint8Array(await hit.arrayBuffer());
            W.postMessage({
                id: j.id,
                got: b.length
            });
        } else {
            const r = await download(j);
            if (!r.b) {
                if (r.status === 429 || r.status >= 500) {
                    error = 'status ' + r.status;
                    await wait(1500 * 2 ** i);
                    continue;
                }
                return W.postMessage({
                    id: j.id,
                    status: r.status,
                    data: null
                });
            }
            b = r.b;
            await store?.put(j.url, new Response(b)).catch(()=>{});
        }
        const data = b[0] === 0x1f && b[1] === 0x8b ? await gunzip(b) : b.buffer;
        return W.postMessage({
            id: j.id,
            status: 200,
            data
        }, [
            data
        ]);
    } catch (x) {
        error = String(x);
        await wait(600 * 2 ** i);
    }
    W.postMessage({
        id: j.id,
        status: 0,
        data: null,
        error
    });
};
