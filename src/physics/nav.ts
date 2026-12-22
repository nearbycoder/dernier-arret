// Flow-field navigation on a layered height grid. One Dijkstra field from the player, computed in slices, double-buffered.
import { assetFetch } from '../assets.ts';
import type { NavField, Vec3 } from '../contracts.ts';

export type LinkKind = 'climb' | 'drop' | 'vault' | 'gate' | 'window';
export interface NavLink { kind: LinkKind; from: Vec3; to: Vec3; cost?: number }
export interface NavGrid { cell: number; origin: [number, number]; w: number; h: number; /** layers*w*h heights, row-major z*w+x; <= -900 = blocked */ heights: Float32Array; layers: number; links: NavLink[]; }
export interface GameNav extends NavField { /** advance the pending field by about `pops` nodes; setTarget() already does it */ work(pops: number): void; /** min setTarget() calls between two recomputations while the target strolls */ minAge: number; readonly nodeCount: number; readonly gridInfo: NavGrid; /** path distance from p, Infinity when unreachable */ pathDist(p: Vec3): number; /** random reachable point */ randomPoint(rng: () => number): Vec3; }
export const BLOCKED = -999;
const DX = [1, -1, 0, 0, 1, 1, -1, -1], DZ = [0, 0, 1, -1, 1, -1, 1, -1], MAX_DH = 0.42, LOOK = [16, 11, 8, 5, 3, 2, 1];

export function buildNav(g: NavGrid): GameNav {
  const { w, h, layers: L, cell, origin } = g, col = w * h, id = new Int32Array(col * L).fill(-1), H = g.heights; let n = 0;
  for (let i = 0; i < col * L; i++) if (H[i] > -900) id[i] = n++;
  const ci = new Int32Array(n), cj = new Int32Array(n), hy = new Float32Array(n), adj = new Int32Array(n * 8).fill(-1), clear = new Uint8Array(n).fill(3), stepCost = new Float32Array(n);
  for (let i = 0; i < col * L; i++) { const k = id[i]; if (k >= 0) { const c = i % col; ci[k] = c % w; cj[k] = (c / w) | 0; hy[k] = H[i]; } }
  const near = (i: number, j: number, y: number, tol: number): number => { if (i < 0 || j < 0 || i >= w || j >= h) return -1; let best = -1, bd = tol; for (let l = 0; l < L; l++) { const k = id[l * col + j * w + i]; if (k < 0) continue; const d = Math.abs(hy[k] - y); if (d <= bd) { bd = d; best = k; } } return best; };
  for (let k = 0; k < n; k++) for (let d = 0; d < 4; d++) adj[k * 8 + d] = near(ci[k] + DX[d], cj[k] + DZ[d], hy[k], MAX_DH);
  for (let k = 0; k < n; k++) for (let d = 4; d < 8; d++) { const a = adj[k * 8 + (DX[d] > 0 ? 0 : 1)], b = adj[k * 8 + (DZ[d] > 0 ? 2 : 3)]; if (a < 0 || b < 0) continue; const t = near(ci[k] + DX[d], cj[k] + DZ[d], hy[k], MAX_DH * 1.4); if (t >= 0 && adj[a * 8 + (DZ[d] > 0 ? 2 : 3)] === t && adj[b * 8 + (DX[d] > 0 ? 0 : 1)] === t) adj[k * 8 + d] = t; }
  // hug the middle of passages: cells next to walls/ledges cost more
  { let q: number[] = []; for (let k = 0; k < n; k++) { for (let d = 0; d < 4; d++) if (adj[k * 8 + d] < 0) { clear[k] = 0; q.push(k); break; } } for (let r = 1; r < 3; r++) { const nq: number[] = []; for (const k of q) for (let d = 0; d < 4; d++) { const t = adj[k * 8 + d]; if (t >= 0 && clear[t] > r) { clear[t] = r; nq.push(t); } } q = nq; } for (let k = 0; k < n; k++) stepCost[k] = cell * [1.9, 1.3, 1.08, 1][clear[k]]; }

  const locate = (p: Vec3): number => { const i = Math.floor((p[0] - origin[0]) / cell), j = Math.floor((p[2] - origin[1]) / cell); let k = near(i, j, p[1], 0.75); if (k >= 0) return k; let best = -1, bd = 1e9;
    for (let r = 1; r <= 8; r++) { for (let a = -r; a <= r; a++) for (let b = -r; b <= r; b++) { if (Math.max(Math.abs(a), Math.abs(b)) !== r) continue; k = near(i + a, j + b, p[1], 0.9); if (k < 0) continue; const d = a * a + b * b + Math.abs(hy[k] - p[1]) * 6; if (d < bd) { bd = d; best = k; } } if (best >= 0) return best; }
    for (let r = 0; r <= 3; r++) for (let a = -r; a <= r; a++) for (let b = -r; b <= r; b++) { k = near(i + a, j + b, p[1], 4); if (k >= 0) return k; } return -1; };

  // links, indexed by the cell they END on (the field expands backwards from the target)
  const links = g.links.map(l => ({ l, a: locate(l.from), b: locate(l.to), cost: Math.min(15, Math.max(cell, l.cost ?? (l.kind === 'climb' ? 4.2 : 1.4))) })).filter(x => x.a >= 0 && x.b >= 0 && x.a !== x.b);
  const lHead = new Int32Array(n).fill(-1), lNext = new Int32Array(links.length).fill(-1); links.forEach((x, i) => { lNext[i] = lHead[x.b]; lHead[x.b] = i; });

  const mk = () => ({ dist: new Float32Array(n).fill(Infinity), next: new Int32Array(n).fill(-1), target: -1, pos: [0, 0, 0] as Vec3 }); let front = mk(), back = mk();
  // Bucket queue (Dial / Denardo-Fox): bucket width = the smallest edge, so the result is exact without a heap
  const NBK = 64, W0 = 1 / cell, bq = Array.from({ length: NBK }, () => new Int32Array(1024)), bn = new Int32Array(NBK); let cur = 0, pend = 0, age = 99, busy = false, ready = false; const want: Vec3 = [0, 0, 0]; let wantNode = -1;
  const push = (d: number, v: number) => { const b = ((d * W0) | 0) & (NBK - 1); let q = bq[b]; if (bn[b] === q.length) { const g2 = new Int32Array(q.length * 2); g2.set(q); q = bq[b] = g2; } q[bn[b]++] = v; pend++; };
  const begin = () => { back.dist.fill(Infinity); back.next.fill(-1); bn.fill(0); cur = 0; pend = 0; back.target = wantNode; back.pos = [want[0], want[1], want[2]]; back.dist[wantNode] = 0; push(0, wantNode); busy = true; };
  const run = (pops: number) => { const D = back.dist, X = back.next;
    while (pend && pops > 0) { const b = cur & (NBK - 1); if (!bn[b]) { cur++; continue; } const k = bq[b][--bn[b]], d = D[k]; pend--; if (((d * W0) | 0) !== cur) continue; pops--; const o = k * 8; // already settled in an earlier bucket
      for (let e = 0; e < 8; e++) { const t = adj[o + e]; if (t < 0) continue; const nd = d + stepCost[t] * (e < 4 ? 1 : 1.4142); if (nd < D[t] - 1e-4) { D[t] = nd; X[t] = k; push(nd, t); } }
      for (let i = lHead[k]; i >= 0; i = lNext[i]) { const a = links[i].a, nd = d + links[i].cost; if (nd < D[a] - 1e-4) { D[a] = nd; X[a] = -2 - i; push(nd, a); } } }
    if (!pend) { const t = front; front = back; back = t; busy = false; ready = true; } };

  const cx = (k: number) => origin[0] + (ci[k] + 0.5) * cell, cz = (k: number) => origin[1] + (cj[k] + 0.5) * cell;
  /** straight walk between two points without leaving connected cells */
  const clearLine = (k: number, x0: number, z0: number, t: number, x1: number, z1: number): boolean => { let i = ci[k], j = cj[k]; const ti = ci[t], tj = cj[t], dx = x1 - x0, dz = z1 - z0, sx = dx > 0 ? 1 : -1, sz = dz > 0 ? 1 : -1; x0 = Math.min(Math.max(x0, origin[0] + i * cell), origin[0] + (i + 1) * cell); z0 = Math.min(Math.max(z0, origin[1] + j * cell), origin[1] + (j + 1) * cell);
    const ix = Math.abs(dx) < 1e-6 ? 1e9 : cell / Math.abs(dx), iz = Math.abs(dz) < 1e-6 ? 1e9 : cell / Math.abs(dz); let tx = Math.abs(dx) < 1e-6 ? 1e9 : (origin[0] + (i + (sx > 0 ? 1 : 0)) * cell - x0) / dx, tz = Math.abs(dz) < 1e-6 ? 1e9 : (origin[1] + (j + (sz > 0 ? 1 : 0)) * cell - z0) / dz;
    for (let s = 0; s < 48; s++) { if (i === ti && j === tj) return k === t; if (clear[k] === 0 && s > 1) return false; if (tx < tz) { k = adj[k * 8 + (sx > 0 ? 0 : 1)]; i += sx; tx += ix; } else { k = adj[k * 8 + (sz > 0 ? 2 : 3)]; j += sz; tz += iz; } if (k < 0) return false; } return false; };
  const chain = new Int32Array(17);
  const api: GameNav = {
    nodeCount: n, gridInfo: g, minAge: 14,
    setTarget(p) { const k = locate(p); if (k >= 0) { want[0] = p[0]; want[1] = p[1]; want[2] = p[2]; wantNode = k; } if (wantNode < 0) return; const ft = front.target, moved = ft < 0 ? 99 : Math.max(Math.abs(ci[ft] - ci[wantNode]), Math.abs(cj[ft] - cj[wantNode])) + (Math.abs(hy[ft] - hy[wantNode]) > 0.5 ? 9 : 0); if (moved < 3) front.pos = [want[0], want[1], want[2]]; age++; if (!busy && (moved > 5 || (moved > 1 && age > api.minAge))) { age = 0; begin(); } if (busy) run(ready ? 2600 : 1e9); },
    work(p) { if (busy) run(p); },
    sample(p) {
      if (!ready) return null; let k = locate(p); if (k < 0) return null; const D = front.dist, X = front.next; if (D[k] === Infinity) { // stuck on an island cell: use the best neighbour
        let b = -1; for (let e = 0; e < 8; e++) { const t = adj[k * 8 + e]; if (t >= 0 && D[t] < Infinity && (b < 0 || D[t] < D[b])) b = t; } if (b < 0) return null; k = b; }
      let m = 0; chain[m++] = k; let link = -1; while (m < 17) { const x = X[chain[m - 1]]; if (x === -1) break; if (x < -1) { link = -2 - x; break; } chain[m++] = x; }
      const end = chain[m - 1], dist = D[k]; let tx = cx(end), tz = cz(end), got = false;
      if (link >= 0) { const l = links[link].l; const dx = l.from[0] - p[0], dz = l.from[2] - p[2]; if (m <= 4 || dx * dx + dz * dz < 0.8) { const q = Math.hypot(dx, dz), ux = q > 0.12 ? dx / q : l.to[0] - l.from[0], uz = q > 0.12 ? dz / q : l.to[2] - l.from[2], u = Math.hypot(ux, uz) || 1; return { dir: [ux / u, uz / u], dist, link: { kind: l.kind === 'climb' || l.kind === 'drop' ? l.kind : l.to[1] > l.from[1] - 0.3 ? 'climb' : 'drop', from: l.from, to: l.to, via: l.kind === 'climb' || l.kind === 'drop' ? undefined : l.kind } }; } }
      else if (end === front.target && clearLine(k, p[0], p[2], end, front.pos[0], front.pos[2])) { tx = front.pos[0]; tz = front.pos[2]; got = true; }
      if (!got) { tx = cx(chain[Math.min(1, m - 1)]); tz = cz(chain[Math.min(1, m - 1)]); for (const s of LOOK) { if (s >= m) continue; const t = chain[s]; if (clearLine(k, p[0], p[2], t, cx(t), cz(t))) { tx = cx(t); tz = cz(t); break; } } }
      let dx = tx - p[0], dz = tz - p[2]; const l = Math.hypot(dx, dz); if (l < 1e-4) { dx = 1; dz = 0; } else { dx /= l; dz /= l; } return { dir: [dx, dz], dist };
    },
    pathDist(p) { if (!ready) return Infinity; const k = locate(p); return k < 0 ? Infinity : front.dist[k]; },
    walkable(x, z) { const i = Math.floor((x - origin[0]) / cell), j = Math.floor((z - origin[1]) / cell); if (i < 0 || j < 0 || i >= w || j >= h) return false; for (let l = 0; l < L; l++) if (id[l * col + j * w + i] >= 0) return true; return false; },
    height(x, z) { const i = Math.floor((x - origin[0]) / cell), j = Math.floor((z - origin[1]) / cell); if (i < 0 || j < 0 || i >= w || j >= h) return BLOCKED; let b = BLOCKED; for (let l = 0; l < L; l++) { const k = id[l * col + j * w + i]; if (k >= 0 && hy[k] > b) b = hy[k]; } return b; },
    randomPoint(rng) { for (let t = 0; t < 60; t++) { const k = Math.floor(rng() * n); if (clear[k] >= 2 && (!ready || front.dist[k] < Infinity)) return [cx(k), hy[k], cz(k)]; } return [cx(0), hy[0], cz(0)]; },
  };
  return api;
}

/** Rasterises a nav grid straight from collision (fallback / tests). Two layers: highest and second highest standable surface. */
export function navFromPhysics(phys: { groundHeight(x: number, z: number, y: number): number | null; fits?(p: Vec3, r: number, h: number, s?: number): boolean; lineOfSight(a: Vec3, b: Vec3): boolean }, b: { x0: number; x1: number; z0: number; z1: number; top: number; bottom: number }, seeds: Vec3[], cell = 0.25): NavGrid {
  const w = Math.ceil((b.x1 - b.x0) / cell), h = Math.ceil((b.z1 - b.z0) / cell), H = new Float32Array(w * h * 2).fill(BLOCKED), col = w * h;
  for (let j = 0; j < h; j++) for (let i = 0; i < w; i++) { const x = b.x0 + (i + .5) * cell, z = b.z0 + (j + .5) * cell; let y = b.top, l = 0; for (let t = 0; t < 6 && l < 2; t++) { const g = phys.groundHeight(x, z, y); if (g === null || g < b.bottom) break; y = g - 0.05; if (!phys.fits || phys.fits([x, g, z], 0.27, 1.65)) H[l++ * col + j * w + i] = g; } }
  // keep only what is reachable from the seeds through steps ≤ MAX_DH or a ≤ 1.35 m ledge
  const key = (i: number, j: number, l: number) => l * col + j * w + i, seen = new Uint8Array(col * 2), q: number[] = []; const add = (i: number, j: number, y: number, tol: number) => { if (i < 0 || j < 0 || i >= w || j >= h) return; for (let l = 0; l < 2; l++) { const k = key(i, j, l); if (!seen[k] && H[k] > -900 && Math.abs(H[k] - y) <= tol) { seen[k] = 1; q.push(k); } } };
  for (const s of seeds) add(Math.floor((s[0] - b.x0) / cell), Math.floor((s[2] - b.z0) / cell), s[1], 0.6); while (q.length) { const k = q.pop()!, c = k % col, i = c % w, j = (c / w) | 0; for (let d = 0; d < 4; d++) add(i + DX[d], j + DZ[d], H[k], MAX_DH); }
  for (let k = 0; k < col * 2; k++) if (!seen[k]) H[k] = BLOCKED;
  const links: NavLink[] = []; const at = (i: number, j: number, y: number, tol: number) => { for (let l = 0; l < 2; l++) { const v = i < 0 || j < 0 || i >= w || j >= h ? BLOCKED : H[key(i, j, l)]; if (v > -900 && Math.abs(v - y) <= tol) return v; } return null; };
  for (let l = 0; l < 2; l++) for (let j = 2; j < h; j += 4) for (let i = 0; i < w; i++) { const y = H[key(i, j, l)]; if (y < -900) continue; for (const s of [-1, 1]) { if (at(i + s, j, y, MAX_DH) !== null) continue; for (let r = 2; r <= 5; r++) { const lo = at(i + s * r, j, y - 1.05, 0.35); if (lo === null) continue; const z = b.z0 + (j + .5) * cell, hi: Vec3 = [b.x0 + (i + .5) * cell, y, z], low: Vec3 = [b.x0 + (i + s * r + .5) * cell, lo, z]; if (phys.lineOfSight([hi[0], y + .5, z], [low[0], y + .5, z])) links.push({ kind: 'drop', from: hi, to: low }, { kind: 'climb', from: low, to: hi }); break; } } }
  return { cell, origin: [b.x0, b.z0], w, h, heights: H, layers: 2, links };
}

/** docs/LEVEL.md format: nav.json + nav.bin (f32 heights, then clearance/region which we recompute or ignore). */
export function parseNav(j: any, bin: ArrayBuffer): NavGrid {
  const [w, h] = j.dims, heights = new Float32Array(bin.slice(0, w * h * 4)); return { cell: j.cell, origin: j.origin, w, h, heights, layers: 1, links: j.links.map((l: any) => ({ kind: l.kind, from: l.a, to: l.b, cost: Math.max(0.3, l.cost ?? 1) })) };
}
/** links only the infected can use */
export const playerLinks = (g: NavGrid): NavGrid => ({ ...g, links: g.links.filter(l => l.kind === 'climb' || l.kind === 'drop') });
export async function createNav(url: string): Promise<GameNav> {
  try {
    const abs = new URL(url, globalThis.location?.href ?? 'file:///'), r = await assetFetch(abs); if (!r.ok) throw new Error(`${r.status} ${url}`); const j = await r.json(), b = await assetFetch(new URL(j.url, abs)); if (!b.ok) throw new Error(`${b.status} ${j.url}`); return buildNav(parseNav(j, await b.arrayBuffer()));
  } catch (e) { console.warn('[nav] nav grid unavailable, rasterising the blueprint', e); const { blueprintNav } = await import('./blueprint.ts'); return blueprintNav(); }
}
