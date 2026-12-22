// .pak = 'DAPK' | u32 json length | json | blobs. Banks are fetched in parallel, clips decoded lazily (hot groups first, the rest while idle).
import { assetFetch } from '../assets.ts';
export interface Group { lu: number; ch: number; loop?: 1; clips: [off: number, len: number, dur: number][]; }
export interface Manifest { version: string; banks: { name: string; url: string; bytes: number; core?: 1 }[]; music: { eighth: number; bar: number; bars: number }; }
const LOOP_PAD = .1; // seconds of circular pre/post-roll baked into looped files
export class Library {
  groups = new Map<string, Group & { data: ArrayBuffer; base: number }>(); buffers = new Map<string, AudioBuffer>(); pending = new Map<string, Promise<AudioBuffer | null>>(); manifest!: Manifest; decodedBytes = 0;
  constructor(public ctx: BaseAudioContext, public root: string) {}
  async load(): Promise<Promise<void>> {
    this.manifest = await (await assetFetch(this.root + 'manifest.json')).json();
    const jobs = this.manifest.banks.map(b => this.bank(b.url).then(() => b)), core = this.manifest.banks.map((b, i) => b.core ? jobs[i] : null).filter(Boolean);
    await Promise.all(core); return Promise.all(jobs).then(() => {});
  }
  async bank(url: string) {
    const r = await assetFetch(`${this.root}${url}?v=${this.manifest.version}`); if (!r.ok) throw new Error(`audio bank ${url}: ${r.status}`); const data = await r.arrayBuffer(), n = new DataView(data).getUint32(4, true), j = JSON.parse(new TextDecoder().decode(new Uint8Array(data, 8, n)));
    for (const k in j) this.groups.set(k, { ...j[k], data, base: 8 + n });
  }
  has(key: string) { return this.groups.has(key); }
  get(key: string, i: number): AudioBuffer | null { const b = this.buffers.get(key + i); if (!b) void this.decode(key, i); return b ?? null; }
  decode(key: string, i: number): Promise<AudioBuffer | null> {
    const id = key + i, have = this.buffers.get(id); if (have) return Promise.resolve(have); let p = this.pending.get(id);
    if (!p) { const g = this.groups.get(key), c = g?.clips[i]; if (!g || !c) return Promise.resolve(null);
      p = this.ctx.decodeAudioData(g.data.slice(g.base + c[0], g.base + c[0] + c[1])).then(b => { this.buffers.set(id, b); this.decodedBytes += b.length * b.numberOfChannels * 4; this.pending.delete(id); return b; }, e => { console.warn('audio decode', id, e); this.pending.delete(id); return null; });
      this.pending.set(id, p); }
    return p;
  }
  async group(key: string) { const g = this.groups.get(key); if (g) await Promise.all(g.clips.map((_, i) => this.decode(key, i))); }
  /** decode everything matching, `width` at a time, yielding between clips */
  async warm(match: (k: string) => boolean, width = 3) { const q: [string, number][] = []; for (const [k, g] of this.groups) if (match(k)) g.clips.forEach((_, i) => { if (!this.buffers.has(k + i)) q.push([k, i]); }); let n = 0; await Promise.all(Array.from({ length: width }, async () => { while (n < q.length) { const [k, i] = q[n++]; await this.decode(k, i); } })); }
  loopPoints(key: string, i = 0): [number, number] { return [LOOP_PAD, LOOP_PAD + this.groups.get(key)!.clips[i][2]]; }
}
