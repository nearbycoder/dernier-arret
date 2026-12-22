// Static-world physics: triangle soup → BVH (rays, capsules) + dilated uniform grid (sphere push-out). No dynamics engine: callers integrate.
import { assetFetch } from '../assets.ts';
import type { PhysicsWorld, RayHit, SurfaceKind, Vec3 } from '../contracts.ts';
import { parseGlb } from '../engine/gltf.ts';

export const SURFACES: SurfaceKind[] = ['concrete', 'tile', 'metal', 'glass', 'wood', 'water', 'dirt', 'flesh', 'cloth', 'plastic'];
export interface TriSoup { /** 9 floats per triangle, world space, CCW front */ tris: Float32Array; /** SURFACES index per triangle */ surf: Uint8Array; }
/** Contract world + helpers used by gameplay. */
export interface GamePhysics extends PhysicsWorld {
  /** true when an upright cylinder (feet pos) overlaps nothing above `skirt` */
  fits(pos: Vec3, radius: number, height: number, skirt?: number): boolean;
  /** highest free height for a standing capsule here (for un-crouching) */
  headroom(pos: Vec3, radius: number, from: number): number;
  readonly triCount: number; readonly bounds: { min: Vec3; max: Vec3 };
}

const WALKABLE = 0.55;      // min normal.y to stand on (~56°)
const MAX_CAND = 4096;
const CELL = 0.5, DILATE = 0.22; // sphere grid; one cell lookup serves every sphere with r <= DILATE

export function surfaceFromName(name: string): number {
  const n = name.toLowerCase(); const exact = SURFACES.indexOf(n.replace(/[._-]?\d+$/, '') as SurfaceKind); if (exact >= 0) return exact;
  const k = SURFACES.findIndex(s => n.includes(s)); return k < 0 ? 0 : k;
}

export function soupFromGlb(buf: ArrayBuffer, url = 'file:///collision.glb'): TriSoup {
  const m = parseGlb(buf, url); const out: number[] = [], surf: number[] = [];
  m.nodes.forEach((n, ni) => {
    if (n.mesh < 0) return; const M = m.restPose, o = ni * 16;
    const det = M[o] * (M[o + 5] * M[o + 10] - M[o + 6] * M[o + 9]) - M[o + 4] * (M[o + 1] * M[o + 10] - M[o + 2] * M[o + 9]) + M[o + 8] * (M[o + 1] * M[o + 6] - M[o + 2] * M[o + 5]);
    for (const p of m.meshes[n.mesh].primitives) {
      const s = surfaceFromName(String(m.materials[p.material]?.extras?.surface ?? m.materials[p.material]?.name ?? ''));
      for (let i = 0; i < p.indices.length; i += 3) {
        for (let k = 0; k < 3; k++) { const v = p.indices[i + (det < 0 && k ? 3 - k : k)] * 3, x = p.position[v], y = p.position[v + 1], z = p.position[v + 2];
          out.push(M[o] * x + M[o + 4] * y + M[o + 8] * z + M[o + 12], M[o + 1] * x + M[o + 5] * y + M[o + 9] * z + M[o + 13], M[o + 2] * x + M[o + 6] * y + M[o + 10] * z + M[o + 14]); }
        surf.push(s);
      }
    }
  });
  return { tris: new Float32Array(out), surf: new Uint8Array(surf) };
}

export async function createPhysics(collisionUrl: string): Promise<GamePhysics> {
  try {
    const r = await assetFetch(collisionUrl); if (!r.ok) throw new Error(`${r.status} ${collisionUrl}`);
    return buildPhysics(soupFromGlb(await r.arrayBuffer(), new URL(collisionUrl, globalThis.location?.href ?? 'file:///').href));
  } catch (e) {
    console.warn('[physics] collision mesh unavailable, using the synthetic blueprint level', e);
    const { blueprintSoup } = await import('./blueprint.ts'); return buildPhysics(blueprintSoup());
  }
}

export function buildPhysics(soup: TriSoup): GamePhysics {
  // ── drop degenerate triangles, precompute normals
  const src = soup.tris; let n = 0; const total = src.length / 9;
  const keep = new Int32Array(total), Nsrc = new Float32Array(total * 3);
  for (let i = 0; i < total; i++) { const o = i * 9, ax = src[o + 3] - src[o], ay = src[o + 4] - src[o + 1], az = src[o + 5] - src[o + 2], bx = src[o + 6] - src[o], by = src[o + 7] - src[o + 1], bz = src[o + 8] - src[o + 2];
    const x = ay * bz - az * by, y = az * bx - ax * bz, z = ax * by - ay * bx, l = Math.hypot(x, y, z); if (!(l > 1e-9)) continue; Nsrc[i * 3] = x / l; Nsrc[i * 3 + 1] = y / l; Nsrc[i * 3 + 2] = z / l; keep[n++] = i; }

  // ── BVH, binned SAH
  const tb = new Float32Array(total * 6);
  for (let k = 0; k < n; k++) { const i = keep[k], o = i * 9; for (let a = 0; a < 3; a++) { tb[i * 6 + a] = Math.min(src[o + a], src[o + 3 + a], src[o + 6 + a]); tb[i * 6 + 3 + a] = Math.max(src[o + a], src[o + 3 + a], src[o + 6 + a]); } }
  const order = keep.slice(0, n), NB = new Float32Array(Math.max(1, n * 2) * 6), NA = new Int32Array(Math.max(1, n * 2)), NC = new Int32Array(Math.max(1, n * 2)); // NA: first tri (leaf) or left child; NC: tri count (0 = inner, right = left+1)
  let nodeCount = 1; const BINS = 12, binN = new Int32Array(BINS), binB = new Float32Array(BINS * 6), rightA = new Float32Array(BINS), rightC = new Int32Array(BINS);
  const area = (b: Float32Array, o: number) => { const x = b[o + 3] - b[o], y = b[o + 4] - b[o + 1], z = b[o + 5] - b[o + 2]; return x < 0 ? 0 : x * y + y * z + z * x; };
  const grow = (b: Float32Array, o: number, s: Float32Array, so: number) => { for (let a = 0; a < 3; a++) { if (s[so + a] < b[o + a]) b[o + a] = s[so + a]; if (s[so + 3 + a] > b[o + 3 + a]) b[o + 3 + a] = s[so + 3 + a]; } };
  const reset = (b: Float32Array, o: number) => { b[o] = b[o + 1] = b[o + 2] = 1e30; b[o + 3] = b[o + 4] = b[o + 5] = -1e30; };
  const tmpB = new Float32Array(6);
  const build = (node: number, lo: number, hi: number) => {
    reset(NB, node * 6); for (let i = lo; i < hi; i++) grow(NB, node * 6, tb, order[i] * 6);
    const cnt = hi - lo; if (cnt <= 3) { NA[node] = lo; NC[node] = cnt; return; }
    let bestCost = 1e30, bestAx = -1, bestBin = 0, cmin = 0, cscale = 0;
    for (let ax = 0; ax < 3; ax++) {
      let mn = 1e30, mx = -1e30; for (let i = lo; i < hi; i++) { const c = tb[order[i] * 6 + ax] + tb[order[i] * 6 + 3 + ax]; if (c < mn) mn = c; if (c > mx) mx = c; } if (mx - mn < 1e-6) continue;
      const sc = BINS / (mx - mn) * 0.9999; binN.fill(0); for (let b = 0; b < BINS; b++) reset(binB, b * 6);
      for (let i = lo; i < hi; i++) { const t = order[i] * 6, b = ((tb[t + ax] + tb[t + 3 + ax] - mn) * sc) | 0; binN[b]++; grow(binB, b * 6, tb, t); }
      reset(tmpB, 0); let c = 0; for (let b = BINS - 1; b > 0; b--) { grow(tmpB, 0, binB, b * 6); c += binN[b]; rightA[b] = area(tmpB, 0); rightC[b] = c; }
      reset(tmpB, 0); c = 0; for (let b = 0; b < BINS - 1; b++) { grow(tmpB, 0, binB, b * 6); c += binN[b]; if (!c || !rightC[b + 1]) continue; const cost = area(tmpB, 0) * c + rightA[b + 1] * rightC[b + 1]; if (cost < bestCost) { bestCost = cost; bestAx = ax; bestBin = b; cmin = mn; cscale = sc; } }
    }
    let mid = (lo + hi) >> 1;
    if (bestAx >= 0) { if (cnt <= 8 && bestCost >= area(NB, node * 6) * cnt) { NA[node] = lo; NC[node] = cnt; return; }
      let i = lo, j = hi - 1; while (i <= j) { const t = order[i] * 6; if ((((tb[t + bestAx] + tb[t + 3 + bestAx] - cmin) * cscale) | 0) <= bestBin) i++; else { const s = order[i]; order[i] = order[j]; order[j--] = s; } } if (i > lo && i < hi) mid = i; }
    const L = nodeCount; nodeCount += 2; NA[node] = L; NC[node] = 0; build(L, lo, mid); build(L + 1, mid, hi);
  };
  reset(NB, 0); if (n) build(0, 0, n);

  // ── leaf-ordered triangle data
  const V = new Float32Array(n * 9), N = new Float32Array(n * 3), S = new Uint8Array(n);
  for (let k = 0; k < n; k++) { const i = order[k]; V.set(src.subarray(i * 9, i * 9 + 9), k * 9); N.set(Nsrc.subarray(i * 3, i * 3 + 3), k * 3); S[k] = soup.surf[i]; }
  const bmin: Vec3 = n ? [NB[0], NB[1], NB[2]] : [0, 0, 0], bmax: Vec3 = n ? [NB[3], NB[4], NB[5]] : [0, 0, 0];

  // ── dilated grid for sphere queries (CSR)
  const g0 = bmin.map(v => v - 0.5) as Vec3, gd = [0, 1, 2].map(a => Math.max(1, Math.ceil((bmax[a] + 0.5 - g0[a]) / CELL))) as Vec3, gx = gd[0], gy = gd[1], gz = gd[2];
  const start = new Uint32Array(gx * gy * gz + 1); let items = new Uint32Array(0);
  const h = CELL / 2 + DILATE;
  for (let pass = 0; pass < 2; pass++) {
    const cur = pass ? start.slice() : start;
    for (let t = 0; t < n; t++) {
      const o = t * 9, r: number[] = []; for (let a = 0; a < 3; a++) { const mn = Math.min(V[o + a], V[o + 3 + a], V[o + 6 + a]) - DILATE, mx = Math.max(V[o + a], V[o + 3 + a], V[o + 6 + a]) + DILATE; r.push(Math.max(0, Math.floor((mn - g0[a]) / CELL)), Math.min(gd[a] - 1, Math.floor((mx - g0[a]) / CELL))); }
      const nx = N[t * 3], ny = N[t * 3 + 1], nz = N[t * 3 + 2], d = nx * V[o] + ny * V[o + 1] + nz * V[o + 2], ext = h * (Math.abs(nx) + Math.abs(ny) + Math.abs(nz));
      for (let z = r[4]; z <= r[5]; z++) for (let y = r[2]; y <= r[3]; y++) for (let x = r[0]; x <= r[1]; x++) {
        const cx = g0[0] + (x + .5) * CELL, cy = g0[1] + (y + .5) * CELL, cz = g0[2] + (z + .5) * CELL; if (Math.abs(nx * cx + ny * cy + nz * cz - d) > ext) continue;
        const c = (z * gy + y) * gx + x; if (pass) items[cur[c]++] = t; else start[c + 1]++; }
    }
    if (!pass) { for (let i = 1; i < start.length; i++) start[i] += start[i - 1]; items = new Uint32Array(start[start.length - 1]); }
  }

  // ── queries
  const stack = new Int32Array(128), stackT = new Float64Array(128);
  let hitTri = -1, hitT = 0;
  const cast = (ox: number, oy: number, oz: number, dx: number, dy: number, dz: number, max: number, any: boolean): boolean => {
    hitTri = -1; hitT = max; if (!n) return false;
    const ix = 1 / (Math.abs(dx) < 1e-12 ? 1e-12 : dx), iy = 1 / (Math.abs(dy) < 1e-12 ? 1e-12 : dy), iz = 1 / (Math.abs(dz) < 1e-12 ? 1e-12 : dz); let sp = 0, node = 0;
    const box = (i: number): number => { const o = i * 6; let t1 = (NB[o] - ox) * ix, t2 = (NB[o + 3] - ox) * ix, a = t1 < t2 ? t1 : t2, b = t1 < t2 ? t2 : t1; t1 = (NB[o + 1] - oy) * iy; t2 = (NB[o + 4] - oy) * iy; if (t1 > t2) { const s = t1; t1 = t2; t2 = s; } if (t1 > a) a = t1; if (t2 < b) b = t2; t1 = (NB[o + 2] - oz) * iz; t2 = (NB[o + 5] - oz) * iz; if (t1 > t2) { const s = t1; t1 = t2; t2 = s; } if (t1 > a) a = t1; if (t2 < b) b = t2; return b >= a && b >= 0 ? (a < 0 ? 0 : a) : Infinity; };
    if (box(0) > hitT) return false;
    for (;;) {
      const c = NC[node];
      if (c) { for (let t = NA[node], e = t + c; t < e; t++) { const o = t * 9, x0 = V[o], y0 = V[o + 1], z0 = V[o + 2], e1x = V[o + 3] - x0, e1y = V[o + 4] - y0, e1z = V[o + 5] - z0, e2x = V[o + 6] - x0, e2y = V[o + 7] - y0, e2z = V[o + 8] - z0;
          const px = dy * e2z - dz * e2y, py = dz * e2x - dx * e2z, pz = dx * e2y - dy * e2x, det = e1x * px + e1y * py + e1z * pz; if (det > -1e-12 && det < 1e-12) continue; const inv = 1 / det, tx = ox - x0, ty = oy - y0, tz = oz - z0, u = (tx * px + ty * py + tz * pz) * inv; if (u < -1e-6 || u > 1.000001) continue;
          const qx = ty * e1z - tz * e1y, qy = tz * e1x - tx * e1z, qz = tx * e1y - ty * e1x, v = (dx * qx + dy * qy + dz * qz) * inv; if (v < -1e-6 || u + v > 1.000001) continue; const T = (e2x * qx + e2y * qy + e2z * qz) * inv; if (T >= 0 && T < hitT) { hitT = T; hitTri = t; if (any) return true; } } }
      else { let a = NA[node], b = a + 1, ta = box(a), tb2 = box(b); if (tb2 < ta) { const s = a; a = b; b = s; const q = ta; ta = tb2; tb2 = q; } if (ta < hitT) { if (tb2 < hitT) { stack[sp] = b; stackT[sp++] = tb2; } node = a; continue; } }
      do { if (!sp) return hitTri >= 0; node = stack[--sp]; } while (stackT[sp] >= hitT);
    }
  };
  // candidate triangles overlapping an AABB
  const cand = new Int32Array(MAX_CAND); let nc = 0;
  const gather = (x0: number, y0: number, z0: number, x1: number, y1: number, z1: number) => { nc = 0; if (!n) return; let sp = 0; stack[sp++] = 0;
    while (sp) { const i = stack[--sp], o = i * 6; if (NB[o] > x1 || NB[o + 3] < x0 || NB[o + 1] > y1 || NB[o + 4] < y0 || NB[o + 2] > z1 || NB[o + 5] < z0) continue; const c = NC[i];
      if (!c) { stack[sp++] = NA[i]; stack[sp++] = NA[i] + 1; continue; }
      for (let t = NA[i], e = t + c; t < e && nc < MAX_CAND; t++) { const q = t * 9; if ((V[q] > x1 && V[q + 3] > x1 && V[q + 6] > x1) || (V[q] < x0 && V[q + 3] < x0 && V[q + 6] < x0) || (V[q + 1] > y1 && V[q + 4] > y1 && V[q + 7] > y1) || (V[q + 1] < y0 && V[q + 4] < y0 && V[q + 7] < y0) || (V[q + 2] > z1 && V[q + 5] > z1 && V[q + 8] > z1) || (V[q + 2] < z0 && V[q + 5] < z0 && V[q + 8] < z0)) continue; cand[nc++] = t; } } };

  // horizontal distance from vertical axis (x,z) to the part of triangle t within [y0,y1]; sets cpx/cpz, returns squared distance (0 = axis inside), Infinity if outside the band
  let cpx = 0, cpz = 0; const pA = new Float64Array(24), pB = new Float64Array(24);
  const bandDist2 = (t: number, x: number, z: number, y0: number, y1: number): number => {
    const o = t * 9; let m = 3; for (let i = 0; i < 9; i++) pA[i] = V[o + i];
    const lo = Math.min(pA[1], pA[4], pA[7]), hi = Math.max(pA[1], pA[4], pA[7]); if (hi <= y0 || lo >= y1) return Infinity;
    let P = pA, Q = pB;
    if (lo < y0) { let k = 0; for (let i = 0; i < m; i++) { const a = i * 3, b = ((i + 1) % m) * 3, da = P[a + 1] - y0, db = P[b + 1] - y0; if (da >= 0) { Q[k++] = P[a]; Q[k++] = P[a + 1]; Q[k++] = P[a + 2]; } if ((da < 0) !== (db < 0)) { const s = da / (da - db); Q[k++] = P[a] + (P[b] - P[a]) * s; Q[k++] = y0; Q[k++] = P[a + 2] + (P[b + 2] - P[a + 2]) * s; } } m = k / 3; const s = P; P = Q; Q = s; }
    if (hi > y1) { let k = 0; for (let i = 0; i < m; i++) { const a = i * 3, b = ((i + 1) % m) * 3, da = y1 - P[a + 1], db = y1 - P[b + 1]; if (da >= 0) { Q[k++] = P[a]; Q[k++] = P[a + 1]; Q[k++] = P[a + 2]; } if ((da < 0) !== (db < 0)) { const s = da / (da - db); Q[k++] = P[a] + (P[b] - P[a]) * s; Q[k++] = y1; Q[k++] = P[a + 2] + (P[b + 2] - P[a + 2]) * s; } } m = k / 3; P = Q; }
    if (!m) return Infinity; let best = Infinity, pos = 0, neg = 0;
    for (let i = 0; i < m; i++) { const a = i * 3, b = ((i + 1) % m) * 3, ax = P[a], az = P[a + 2], ex = P[b] - ax, ez = P[b + 2] - az, wx = x - ax, wz = z - az, l = ex * ex + ez * ez; const cr = ex * wz - ez * wx; if (cr > 1e-9) pos++; else if (cr < -1e-9) neg++;
      let s = l > 1e-14 ? (wx * ex + wz * ez) / l : 0; s = s < 0 ? 0 : s > 1 ? 1 : s; const qx = ax + ex * s, qz = az + ez * s, d = (x - qx) * (x - qx) + (z - qz) * (z - qz); if (d < best) { best = d; cpx = qx; cpz = qz; } }
    if ((pos === 0) !== (neg === 0) && Math.abs(N[t * 3 + 1]) > 0.02) return 0; return best;
  };
  // vertical line (x,z) vs triangle → height or NaN
  const yAt = (t: number, x: number, z: number): number => { const o = t * 9, ax = V[o], az = V[o + 2], bx = V[o + 3], bz = V[o + 5], cx = V[o + 6], cz = V[o + 8];
    const d1 = (bx - ax) * (z - az) - (bz - az) * (x - ax), d2 = (cx - bx) * (z - bz) - (cz - bz) * (x - bx), d3 = (ax - cx) * (z - cz) - (az - cz) * (x - cx); if ((d1 < -1e-7 || d2 < -1e-7 || d3 < -1e-7) && (d1 > 1e-7 || d2 > 1e-7 || d3 > 1e-7)) return NaN;
    const ny = N[t * 3 + 1]; if (ny < 1e-4 && ny > -1e-4) return NaN; return V[o + 1] - (N[t * 3] * (x - ax) + N[t * 3 + 2] * (z - az)) / ny; };
  // highest walkable support for a disc, within [lo,hi]
  const RX = [0, 1, .7071, 0, -.7071, -1, -.7071, 0, .7071], RZ = [0, 0, .7071, 1, .7071, 0, -.7071, -1, -.7071];
  let gTri = -1; const ground = (x: number, z: number, r: number, lo: number, hi: number): number => { let best = -Infinity; gTri = -1;
    for (let c = 0; c < nc; c++) { const t = cand[c], ny = N[t * 3 + 1]; if (ny < WALKABLE && ny > -WALKABLE) continue; const o = t * 9; if (Math.max(V[o + 1], V[o + 4], V[o + 7]) < best) continue;
      if (Math.min(V[o], V[o + 3], V[o + 6]) > x + r || Math.max(V[o], V[o + 3], V[o + 6]) < x - r || Math.min(V[o + 2], V[o + 5], V[o + 8]) > z + r || Math.max(V[o + 2], V[o + 5], V[o + 8]) < z - r) continue;
      const pc = V[o + 1] - (N[t * 3] * (x - V[o]) + N[t * 3 + 2] * (z - V[o + 2])) / ny;
      for (let k = 0; k < 9; k++) { let y = yAt(t, x + RX[k] * r, z + RZ[k] * r); if (y !== y || y > hi || y < lo) continue; if (pc < y) y = pc < lo ? lo : pc; if (y > best) { best = y; gTri = t; } } }
    return best; };
  const ceiling = (x: number, z: number, r: number, lo: number, hi: number): number => { let best = hi; for (let c = 0; c < nc; c++) { const t = cand[c]; if (Math.abs(N[t * 3 + 1]) < 0.3) continue; for (let k = 0; k < 9; k += 2) { const y = yAt(t, x + RX[k] * r, z + RZ[k] * r); if (y > lo && y < best) best = y; } } return best; };

  const SKIN = 0.002; let rx = 0, rz = 0, wall = false; // resolve() output
  /** pushes the cylinder out horizontally, deepest contact first. false = still stuck */
  const resolve = (x: number, z: number, r: number, y0: number, y1: number, sx: number, sz: number): boolean => { const r2 = r * r; rx = x; rz = z;
    for (let it = 0; it < 8; it++) { let best = r2 * 0.9999, bt = -1, bx = 0, bz = 0;
      for (let c = 0; c < nc; c++) { const t = cand[c], o = t * 9; if ((V[o] > rx + r && V[o + 3] > rx + r && V[o + 6] > rx + r) || (V[o] < rx - r && V[o + 3] < rx - r && V[o + 6] < rx - r) || (V[o + 2] > rz + r && V[o + 5] > rz + r && V[o + 8] > rz + r) || (V[o + 2] < rz - r && V[o + 5] < rz - r && V[o + 8] < rz - r)) continue;
        const d = bandDist2(t, rx, rz, y0, y1); if (d < best) { if (d === 0 && Math.abs(N[t * 3 + 1]) > 0.98) continue; best = d; bt = t; bx = cpx; bz = cpz; } }
      if (bt < 0) return true; wall = true;
      let dx = rx - bx, dz = rz - bz, l = Math.sqrt(best);
      if (l < 1e-5) { dx = N[bt * 3]; dz = N[bt * 3 + 2]; const s = (sx - bx) * dx + (sz - bz) * dz < 0 ? -1 : 1, q = Math.hypot(dx, dz) || 1; dx *= s / q; dz *= s / q; l = 0; } else { dx /= l; dz /= l; }
      const push = r - l + SKIN; rx += dx * push; rz += dz * push; }
    return false; };

  const scratchHit = (ox: Vec3, d: Vec3): RayHit => { const t = hitTri * 3; let x = N[t], y = N[t + 1], z = N[t + 2]; if (x * d[0] + y * d[1] + z * d[2] > 0) { x = -x; y = -y; z = -z; } return { pos: [ox[0] + d[0] * hitT, ox[1] + d[1] * hitT, ox[2] + d[2] * hitT], normal: [x, y, z], dist: hitT, surface: SURFACES[S[hitTri]] }; };
  return {
    triCount: n, bounds: { min: bmin, max: bmax },
    raycast(o, d, max) { return cast(o[0], o[1], o[2], d[0], d[1], d[2], max, false) ? scratchHit(o, d) : null; },
    lineOfSight(a, b) { const dx = b[0] - a[0], dy = b[1] - a[1], dz = b[2] - a[2], l = Math.hypot(dx, dy, dz); return l < 1e-4 || !cast(a[0], a[1], a[2], dx / l, dy / l, dz / l, l - 1e-3, true); },
    groundHeight(x, z, fromY) { let y = fromY; for (let i = 0; i < 6; i++) { if (!cast(x, y, z, 0, -1, 0, 60, false)) return null; const gy2 = y - hitT; if (Math.abs(N[hitTri * 3 + 1]) > 0.35) return gy2; y = gy2 - 0.01; } return null; },
    moveCapsule(pos, radius, height, delta, stepHeight = 0.38) {
      let x = pos[0], y = pos[1], z = pos[2]; const r = radius, foot = r * 0.6, dy = delta[1]; wall = false; const hx = delta[0], hz = delta[2], hl = Math.hypot(hx, hz);
      const m = r + 0.06; gather(Math.min(x, x + hx) - m, Math.min(y, y + dy) - 0.45, Math.min(z, z + hz) - m, Math.max(x, x + hx) + m, Math.max(y, y + dy) + height + stepHeight + 0.05, Math.max(z, z + hz) + m);
      const g0y = ground(x, z, foot, y - 0.05, y + stepHeight); let snap = dy <= 1e-6 && gTri >= 0, tri = gTri; // was standing: stick to the ground on stairs/slopes
      const steps = Math.max(1, Math.ceil(Math.max(hl, Math.abs(dy)) / (r * 0.35))); let grounded = false; if (snap && g0y > y) y = g0y;
      for (let s = 0; s < steps; s++) {
        const px = x, pz = z, nx = x + hx / steps, nz = z + hz / steps, stepY = dy / steps;
        if (stepY > 0) { const c = ceiling(x, z, r * 0.7, y + height * 0.6, y + height + stepY + 0.01); y = Math.max(y, Math.min(y + stepY, c - height - 0.01)); }
        // step-up needs headroom; the band test below rejects the move if there is none
        if (resolve(nx, nz, r, y + stepHeight, y + height, px, pz)) { x = rx; z = rz; } else if (resolve(px, pz, r, y + stepHeight, y + height, px, pz)) { x = rx; z = rz; }
        const fallTo = stepY <= 0 ? y + stepY : y, lo = snap ? Math.min(fallTo, y - stepHeight) : fallTo; const gy2 = ground(x, z, foot, lo - 1e-4, y + stepHeight);
        if (gTri >= 0 && (stepY <= 0 || gy2 > y + 0.02)) {
          if (gy2 > y + 0.02 && ceiling(x, z, r * 0.7, gy2 + stepHeight, gy2 + height) < gy2 + height - 0.01) { x = px; z = pz; wall = true; if (stepY <= 0) { grounded = true; } continue; }
          y = gy2; grounded = true; snap = stepY <= 0; tri = gTri; }
        else { grounded = false; if (stepY <= 0) y = fallTo; snap = false; }
      }
      const t = grounded && tri >= 0 ? tri : -1, sg = t >= 0 && N[t * 3 + 1] < 0 ? -1 : 1;
      return { pos: [x, y, z], grounded, groundNormal: t >= 0 ? [N[t * 3] * sg, N[t * 3 + 1] * sg, N[t * 3 + 2] * sg] : [0, 1, 0], surface: t >= 0 ? SURFACES[S[t]] : 'concrete', hitWall: wall };
    },
    collideSphere(p, r) {
      const px = p[0], py = p[1], pz = p[2]; let b = 0, e = 0; let list: Uint32Array | Int32Array = items;
      if (r <= DILATE) { const cx = Math.floor((px - g0[0]) / CELL), cy = Math.floor((py - g0[1]) / CELL), cz = Math.floor((pz - g0[2]) / CELL); if (cx < 0 || cy < 0 || cz < 0 || cx >= gx || cy >= gy || cz >= gz) return null; const c = (cz * gy + cy) * gx + cx; b = start[c]; e = start[c + 1]; if (b === e) return null; }
      else { gather(px - r, py - r, pz - r, px + r, py + r, pz + r); b = 0; e = nc; list = cand; }
      let x = px, y = py, z = pz, nx = 0, ny = 0, nz = 0, bestTri = -1, bestPen = 0;
      for (let i = b; i < e; i++) { const t = list[i], o = t * 9, n3 = t * 3, Nx = N[n3], Ny = N[n3 + 1], Nz = N[n3 + 2], ax = V[o], ay = V[o + 1], az = V[o + 2]; const pd = (x - ax) * Nx + (y - ay) * Ny + (z - az) * Nz; const back = pd < 0 && Ny > 0.7; // floors are one-sided: limbs that sank through come back up
        if (pd > r || pd < (back ? -DILATE : -r)) continue;
        // closest point on triangle (Ericson)
        const bx = V[o + 3], by = V[o + 4], bz = V[o + 5], cx = V[o + 6], cy = V[o + 7], cz = V[o + 8], abx = bx - ax, aby = by - ay, abz = bz - az, acx = cx - ax, acy = cy - ay, acz = cz - az, apx = x - ax, apy = y - ay, apz = z - az; let qx: number, qy: number, qz: number, inside = false;
        const d1 = abx * apx + aby * apy + abz * apz, d2 = acx * apx + acy * apy + acz * apz;
        if (d1 <= 0 && d2 <= 0) { qx = ax; qy = ay; qz = az; } else { const bpx = x - bx, bpy = y - by, bpz = z - bz, d3 = abx * bpx + aby * bpy + abz * bpz, d4 = acx * bpx + acy * bpy + acz * bpz;
          if (d3 >= 0 && d4 <= d3) { qx = bx; qy = by; qz = bz; } else { const vc = d1 * d4 - d3 * d2; if (vc <= 0 && d1 >= 0 && d3 <= 0) { const v = d1 / (d1 - d3); qx = ax + abx * v; qy = ay + aby * v; qz = az + abz * v; } else {
              const cpx2 = x - cx, cpy = y - cy, cpz2 = z - cz, d5 = abx * cpx2 + aby * cpy + abz * cpz2, d6 = acx * cpx2 + acy * cpy + acz * cpz2; if (d6 >= 0 && d5 <= d6) { qx = cx; qy = cy; qz = cz; } else { const vb = d5 * d2 - d1 * d6; if (vb <= 0 && d2 >= 0 && d6 <= 0) { const w = d2 / (d2 - d6); qx = ax + acx * w; qy = ay + acy * w; qz = az + acz * w; } else {
                  const va = d3 * d6 - d5 * d4; if (va <= 0 && d4 - d3 >= 0 && d5 - d6 >= 0) { const w = (d4 - d3) / (d4 - d3 + (d5 - d6)); qx = bx + (cx - bx) * w; qy = by + (cy - by) * w; qz = bz + (cz - bz) * w; } else { qx = x - Nx * pd; qy = y - Ny * pd; qz = z - Nz * pd; inside = true; } } } } } }
        if (back) { if (!inside) continue; const pen = r - pd; x += Nx * pen; y += Ny * pen; z += Nz * pen; if (pen > bestPen) { bestPen = pen; bestTri = t; nx = Nx; ny = Ny; nz = Nz; } continue; }
        const dx = x - qx, dy = y - qy, dz = z - qz, dd = dx * dx + dy * dy + dz * dz; if (dd >= r * r) continue; const l = Math.sqrt(dd); let ux = Nx, uy = Ny, uz = Nz; if (l > 1e-6) { ux = dx / l; uy = dy / l; uz = dz / l; } const pen = r - l; x += ux * pen; y += uy * pen; z += uz * pen; if (pen > bestPen) { bestPen = pen; bestTri = t; nx = ux; ny = uy; nz = uz; } }
      return bestTri < 0 ? null : { pos: [x, y, z], normal: [nx, ny, nz], surface: SURFACES[S[bestTri]] };
    },
    fits(pos, radius, height, skirt = 0.38) { const r = radius; gather(pos[0] - r, pos[1] + skirt, pos[2] - r, pos[0] + r, pos[1] + height, pos[2] + r); const r2 = r * r * 0.98; for (let c = 0; c < nc; c++) if (bandDist2(cand[c], pos[0], pos[2], pos[1] + skirt, pos[1] + height) < r2) return false; return true; },
    headroom(pos, radius, from) { const r = radius; gather(pos[0] - r, pos[1] + from, pos[2] - r, pos[0] + r, pos[1] + 3, pos[2] + r); return ceiling(pos[0], pos[2], r * 0.8, pos[1] + from, pos[1] + 3) - pos[1]; },
  };
}
