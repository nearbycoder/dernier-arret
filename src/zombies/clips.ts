// Bakes glTF clips onto a rig at 30 Hz: dense local quats + model-space hips, root motion split off, foot contacts and natural speed measured.
import type { GltfClip, GltfModel } from '../engine/gltf.ts';
import { PS, restLocal, sampleClip } from '../engine/anim.ts';
import { m4 } from '../engine/math.ts';
import type { Rig } from './rig.ts';
import { findRoles } from './rig.ts';
import { qmul, qnlerp, qrot } from './m.ts';

export interface Baked { name: string; K: number; fps: number; dur: number; q: Float32Array; hip: Float32Array; root: Float32Array; /* non-loop: accumulated xz root displacement, metres model space */ loop: boolean; speed: number; stance: Uint8Array /* bit0 L bit1 R */; headDir: number /* yaw of hips→head at frame 0 when lying, model space */; lying: boolean; face: number /* chest up(+)/down(-) at frame 0 */; hipY: number; peak: number /* normalised time of the fastest hand reach = hit frame */; endHipY: number; tags: string[]; pace: Float32Array | null /* root speed over the cycle relative to `speed`, from the planted foot: steps lurch like the performer's */ }
/** clips.json entry (docs/ZOMBIES.md) */
export interface ClipMeta { duration: number; loop: boolean; speed: number; turn?: number; rootMotion?: number[][]; contacts?: { l: number[][]; r: number[][] }; hit?: number; hits?: number[]; hand?: string; tags?: string[] }
const key = (s: string) => s.toLowerCase().replace(/^.*[:|]/, '').replace(/[^a-z0-9]/g, '');

export function bake(clip: GltfClip, src: GltfModel, rig: Rig, srcHipH: number, meta?: ClipMeta): Baked {
  const n = rig.n, fps = 30, K = Math.max(2, Math.round(clip.duration * fps) + 1), q = new Float32Array(K * n * 4), hip = new Float32Array(K * 3), root = new Float32Array(K * 2), rn = rig.roleNode;
  const byName = new Map(rig.model.nodes.map((x, i) => [key(x.name), i])), sr = src === rig.model ? rn : findRoles(src), map = src.nodes.map((x, i) => { const r = byName.get(key(x.name)); if (r !== undefined) return r; for (const k in sr) if ((sr as any)[k] === i) return (rn as any)[k] as number; return -1; });
  const P = restLocal(src), rest = P.slice(), srcHip = sr.hips, par = src.nodes[srcHip].parent, M = new Float32Array(src.nodes.length * 16), kS = rig.hipH / srcHipH, L = new Float32Array(16), pq = [0, 0, 0, 1];
  const loop = meta ? !!meta.loop : !/attack|swipe|bite|lunge|grab|hit|react|death|die|get_?up|getup|climb|scream|jump|land|fall|spawn|rise|stand|turn|stumble|stagger|drop|recover|taunt|roar|vault/i.test(clip.name);
  for (let k = 0; k < K; k++) {
    P.set(rest); sampleClip(clip, Math.min(clip.duration, k / fps), P); const o = k * n * 4;
    for (let i = 0; i < n; i++) for (let c = 0; c < 4; c++) q[o + i * 4 + c] = rig.restQ[i * 4 + c];
    for (let i = 0; i < map.length; i++) if (map[i] >= 0) for (let c = 0; c < 4; c++) q[o + map[i] * 4 + c] = P[i * PS + 3 + c];
    // hips in model space; ancestors may be animated (armature root motion), so walk them
    const chain: number[] = []; for (let i = par; i >= 0; i = src.nodes[i].parent) chain.unshift(i); let have = false; for (const i of chain) { m4.fromTRS(P, P, P, L, 0, i * PS, i * PS + 3, i * PS + 7); if (have) m4.mul(M, L, M); else { M.set(L); have = true; } }
    const t = srcHip * PS, h = have ? m4.point(M, [P[t], P[t + 1], P[t + 2]]) : [P[t], P[t + 1], P[t + 2]]; hip[k * 3] = h[0] * kS; hip[k * 3 + 1] = h[1] * kS; hip[k * 3 + 2] = h[2] * kS;
    if (have) { const aq = m4.toQuat(M), hn = rn.hips * 4, tmp = [0, 0, 0, 0]; qmul(tmp, 0, aq, 0, q, o + hn); const rp = rig.parent[rn.hips]; if (rp >= 0) { pq[0] = -rig.bindQ[rp * 4]; pq[1] = -rig.bindQ[rp * 4 + 1]; pq[2] = -rig.bindQ[rp * 4 + 2]; pq[3] = rig.bindQ[rp * 4 + 3]; qmul(q, o + hn, pq, 0, tmp, 0); } else for (let c = 0; c < 4; c++) q[o + hn + c] = tmp[c]; }
    if (k) for (let i = 0; i < n * 4; i += 4) if (q[o + i] * q[o - n * 4 + i] + q[o + i + 1] * q[o - n * 4 + i + 1] + q[o + i + 2] * q[o - n * 4 + i + 2] + q[o + i + 3] * q[o - n * 4 + i + 3] < 0) for (let c = 0; c < 4; c++) q[o + i + c] *= -1;
  }
  // authored root motion (clips.json) is folded back into the hips, then split off again below
  const rm = meta?.rootMotion; if (rm && rm.length > 1 && !loop) for (let k = 0, i = 0; k < K; k++) { const t = k / fps; while (i < rm.length - 2 && rm[i + 1][0] < t) i++; const a = rm[i], e = rm[i + 1], f = Math.max(0, Math.min(1, (t - a[0]) / (e[0] - a[0] || 1))); hip[k * 3] += (a[1] + (e[1] - a[1]) * f) * kS; hip[k * 3 + 2] += (a[3] + (e[3] - a[3]) * f) * kS; }
  const turned = loop && (meta?.speed ?? 0) > .05 ? Math.abs(heading(rig, q, hip, K, !!meta?.tags?.includes('crawl'))) : 0; // a clip authored facing backwards also has unreliable contact times
  // root motion
  const x0 = hip[0], z0 = hip[2], dx = hip[(K - 1) * 3] - x0, dz = hip[(K - 1) * 3 + 2] - z0, dist = Math.hypot(dx, dz), dur = (K - 1) / fps, moving = loop && dist / dur > .15; let speed = moving ? dist / dur : 0;
  for (let k = 0; k < K; k++) { const f = k / (K - 1); if (loop) { if (moving) { hip[k * 3] -= dx * f; hip[k * 3 + 2] -= dz * f; } } else { // smoothed hips path becomes root motion
      let sx = 0, sz = 0, w = 0; for (let j = Math.max(0, k - 6); j <= Math.min(K - 1, k + 6); j++) { sx += hip[j * 3]; sz += hip[j * 3 + 2]; w++; } root[k * 2] = sx / w; root[k * 2 + 1] = sz / w; } }
  if (!loop) { const rx = root[0], rz = root[1]; for (let k = 0; k < K; k++) { root[k * 2] -= rx; root[k * 2 + 1] -= rz; hip[k * 3] -= root[k * 2]; hip[k * 3 + 2] -= root[k * 2 + 1]; } }
  let mx = 0, mz = 0; for (let k = 0; k < K; k++) { mx += hip[k * 3] / K; mz += hip[k * 3 + 2] / K; } for (let k = 0; k < K; k++) { hip[k * 3] -= mx; hip[k * 3 + 2] -= mz; }
  // pose metrics
  const gq = new Float32Array(n * 4), gp = new Float32Array(n * 3), foot = new Float32Array(K * 6), hands = new Float32Array(K), stance = new Uint8Array(K); let headDir = 0, lying = false, face = 0; const v = [0, 0, 0];
  const roles = [rn.footL, rn.footR, rn.toeL >= 0 ? rn.toeL : rn.footL, rn.toeR >= 0 ? rn.toeR : rn.footR];
  for (let k = 0; k < K; k++) { fk(rig, q, k * n * 4, hip, k * 3, gq, gp); for (let s = 0; s < 2; s++) { const a = roles[s] * 3, b = roles[s + 2] * 3; foot[k * 6 + s * 3] = (gp[a] + gp[b]) / 2; foot[k * 6 + s * 3 + 1] = Math.min(gp[a + 1] - rig.bindP[a + 1], gp[b + 1] - rig.bindP[b + 1]); foot[k * 6 + s * 3 + 2] = (gp[a + 2] + gp[b + 2]) / 2; }
    let m = -9; for (const h of [rn.handL * 3, rn.handR * 3]) m = Math.max(m, (gp[h] - gp[rn.hips * 3]) * rig.F[0] + (gp[h + 2] - gp[rn.hips * 3 + 2]) * rig.F[2] + root[k * 2] * rig.F[0] + root[k * 2 + 1] * rig.F[2]); hands[k] = m;
    if (k === 0) { const hd = rn.head * 3, hp = rn.hips * 3, hx = gp[hd] - gp[hp], hy = gp[hd + 1] - gp[hp + 1], hz = gp[hd + 2] - gp[hp + 2]; headDir = Math.atan2(-hx, -hz); lying = hy < .55 * Math.hypot(hx, hy, hz); const ch = rn.chest; const inv = [-rig.bindQ[ch * 4], -rig.bindQ[ch * 4 + 1], -rig.bindQ[ch * 4 + 2], rig.bindQ[ch * 4 + 3]], d = [0, 0, 0, 0]; qmul(d, 0, gq, ch * 4, inv, 0); qrot(v, 0, d, 0, rig.F[0], rig.F[1], rig.F[2]); face = v[1]; } }
  let minY = [9, 9]; for (let k = 0; k < K; k++) for (const s of [0, 1]) minY[s] = Math.min(minY[s], foot[k * 6 + s * 3 + 1]);
  if (loop) { // natural speed: median backward velocity of the lowest foot
    const vs: number[] = []; for (let k = 1; k < K; k++) for (const s of [0, 1]) { const o = k * 6 + s * 3; if (foot[o + 1] < minY[s] + .035) { const f = -((foot[o] - foot[o - 6]) * rig.F[0] + (foot[o + 2] - foot[o - 4]) * rig.F[2]) * fps; vs.push(f); } } vs.sort((a, b) => a - b); const est = vs.length ? vs[Math.floor(vs.length * .55)] : 0; if (!moving) speed = /idle|stand|breath/i.test(clip.name) ? 0 : Math.max(0, est);
    for (let k = 0; k < K; k++) for (const s of [0, 1]) { const a = Math.max(0, k - 1), b = Math.min(K - 1, k + 1), o = s * 3, f = -((foot[b * 6 + o] - foot[a * 6 + o]) * rig.F[0] + (foot[b * 6 + o + 2] - foot[a * 6 + o + 2]) * rig.F[2]) * fps / (b - a); if (foot[k * 6 + o + 1] < minY[s] + .06 && Math.abs(f - speed) < Math.max(.35, speed * .45)) stance[k] |= 1 << s; } }
  if (meta) { if (loop) speed = meta.speed > .05 ? meta.speed : 0; if (turned < .6 && meta.contacts && (meta.contacts.l?.length || meta.contacts.r?.length)) { stance.fill(0); (['l', 'r'] as const).forEach((s, i) => { for (const [a, e] of meta.contacts![s] || []) for (let k = 0; k < K; k++) { const t = k / fps; if (t >= a && t <= e) stance[k] |= 1 << i; } }); } }
  const pace = loop && speed > .05 && !meta?.tags?.includes('crawl') ? paceOf(foot, stance, K, fps, rig, speed) : null; if (pace) speed = pace[K];
  let pk = 0, pv = -9; for (let k = Math.floor(K * .12); k < K * .85; k++) if (hands[k] > pv) { pv = hands[k]; pk = k; }
  return { name: clip.name, K, fps, dur, q, hip, root, loop, speed, stance, headDir, lying, face, hipY: hip[1], peak: meta && (meta.hit ?? meta.hits?.[0]) !== undefined ? (meta.hit ?? meta.hits![0]) / meta.duration : pk / (K - 1), endHipY: hip[(K - 1) * 3 + 1], tags: meta?.tags ?? [], pace };
}
/** pace[0..K-1] = instantaneous / mean root speed, pace[K] = mean speed (m/s) */
function paceOf(foot: Float32Array, stance: Uint8Array, K: number, fps: number, rig: Rig, speed: number): Float32Array {
  const v = new Float32Array(K + 1), L = K - 1; let lo = 9; for (let i = 1; i < K * 6; i += 3) lo = Math.min(lo, foot[i]);
  for (let k = 0; k < L; k++) { const e = k + 1; let b = -1, by = 9; for (const s of [0, 1]) { const y = Math.max(foot[k * 6 + s * 3 + 1], foot[e * 6 + s * 3 + 1]); if (y < by) { by = y; b = s; } } const o = b * 3; v[k] = by < lo + .045 || stance[k] >> b & 1 ? -((foot[e * 6 + o] - foot[k * 6 + o]) * rig.F[0] + (foot[e * 6 + o + 2] - foot[k * 6 + o + 2]) * rig.F[2]) * fps : NaN; if (v[k] < .15 * speed || v[k] > 2.4 * speed) v[k] = NaN; }
  const w = new Float32Array(L); let m = 0; for (let k = 0; k < L; k++) { let a = 0, n = 0; for (let r = 1; r < 9 && !n; r++) for (let j = -r - 1; j <= r + 1; j++) { const x = v[(k + j + L) % L], g = 1 / (1 + j * j); if (x === x) { a += x * g; n += g; } } w[k] = n ? a / n : speed; m += w[k] / L; }
  for (let k = 0; k < L; k++) v[k] = Math.max(.25, Math.min(1.9, w[k] / m)); v[L] = v[0]; v[K] = Math.abs(m / speed - 1) < .35 ? m : speed; return v;
}
/** turn a locomotion clip so that it really travels along the model's forward axis (planted feet move straight back; crawls: hips→head points forward) */
function heading(rig: Rig, q: Float32Array, hip: Float32Array, K: number, crawl: boolean): number {
  const n = rig.n, rn = rig.roleNode, gq = new Float32Array(n * 4), gp = new Float32Array(n * 3), P = new Float32Array(K * 6), F = rig.F; let x = 0, z = 0;
  for (let k = 0; k < K; k++) { fk(rig, q, k * n * 4, hip, k * 3, gq, gp); if (crawl) { x += gp[rn.head * 3] - gp[rn.hips * 3]; z += gp[rn.head * 3 + 2] - gp[rn.hips * 3 + 2]; } for (let s = 0; s < 2; s++) { const t = (s ? rn.toeR : rn.toeL) >= 0 ? (s ? rn.toeR : rn.toeL) : s ? rn.footR : rn.footL; for (let c = 0; c < 3; c++) P[k * 6 + s * 3 + c] = gp[t * 3 + c]; } }
  if (!crawl) { const lo = [9, 9]; for (let k = 0; k < K; k++) for (const s of [0, 1]) lo[s] = Math.min(lo[s], P[k * 6 + s * 3 + 1]); for (let k = 1; k < K; k++) for (const s of [0, 1]) { const o = k * 6 + s * 3; if (P[o + 1] < lo[s] + .025 && P[o - 5] < lo[s] + .025) { x -= P[o] - P[o - 6]; z -= P[o + 2] - P[o - 4]; } } }
  if (x * x + z * z < 1e-4) return 0; const a = Math.atan2(F[0], F[2]) - Math.atan2(x, z), w = Math.atan2(Math.sin(a), Math.cos(a)); if (Math.abs(w) < .04) return 0; const c = Math.cos(w), s = Math.sin(w), h = rn.hips, p = rig.parent[h], y = [0, Math.sin(w / 2), 0, Math.cos(w / 2)], B = [0, 0, 0, 1], I = [0, 0, 0, 1], T = [0, 0, 0, 1]; if (p >= 0) for (let i = 0; i < 4; i++) { B[i] = rig.bindQ[p * 4 + i]; I[i] = i < 3 ? -B[i] : B[i]; }
  for (let k = 0; k < K; k++) { const o = (k * n + h) * 4, hx = hip[k * 3], hz = hip[k * 3 + 2]; hip[k * 3] = hx * c + hz * s; hip[k * 3 + 2] = -hx * s + hz * c; qmul(T, 0, B, 0, q, o); qmul(T, 0, y, 0, T.slice(), 0); qmul(q, o, I, 0, T, 0); }
  return w;
}

/** forward kinematics: local quats + model-space hips → global quats/positions */
export function fk(rig: Rig, q: Float32Array, qo: number, hip: Float32Array, ho: number, gq: Float32Array, gp: Float32Array) {
  const { order, parent, restT, gscale } = rig, H = rig.roleNode.hips;
  for (let k = 0; k < order.length; k++) { const i = order[k], p = parent[i], i3 = i * 3, i4 = i * 4;
    if (p < 0) { gq[i4] = q[qo + i4]; gq[i4 + 1] = q[qo + i4 + 1]; gq[i4 + 2] = q[qo + i4 + 2]; gq[i4 + 3] = q[qo + i4 + 3]; gp[i3] = restT[i3]; gp[i3 + 1] = restT[i3 + 1]; gp[i3 + 2] = restT[i3 + 2]; }
    else { qmul(gq, i4, gq, p * 4, q, qo + i4); const s = gscale[p]; qrot(gp, i3, gq, p * 4, restT[i3] * s, restT[i3 + 1] * s, restT[i3 + 2] * s); gp[i3] += gp[p * 3]; gp[i3 + 1] += gp[p * 3 + 1]; gp[i3 + 2] += gp[p * 3 + 2]; }
    if (i === H) { gp[i3] = hip[ho]; gp[i3 + 1] = hip[ho + 1]; gp[i3 + 2] = hip[ho + 2]; } }
}
/** sample into L/hip; w<1 blends over what is already there; optional per-node mask */
export function sample(b: Baked, rig: Rig, phase: number, L: Float32Array, hip: Float32Array, w: number, mask: Float32Array | null, hipW = w) {
  if (b.loop) phase -= Math.floor(phase); else phase = phase < 0 ? 0 : phase > 1 ? 1 : phase; const f = phase * (b.K - 1), k = Math.min(b.K - 2, Math.floor(f)), t = f - k, n4 = rig.n * 4, a = k * n4, c = a + n4, q = b.q;
  if (w >= .999 && !mask) for (let i = 0; i < n4; i += 4) { const g = 1 - t, x = q[a + i] * g + q[c + i] * t, y = q[a + i + 1] * g + q[c + i + 1] * t, z = q[a + i + 2] * g + q[c + i + 2] * t, W = q[a + i + 3] * g + q[c + i + 3] * t, l = 1 / Math.sqrt(x * x + y * y + z * z + W * W); L[i] = x * l; L[i + 1] = y * l; L[i + 2] = z * l; L[i + 3] = W * l; }
  else for (let i = 0; i < n4; i += 4) { const m = mask ? w * mask[i >> 2] : w; if (m < .002) continue; const g = 1 - t; T[0] = q[a + i] * g + q[c + i] * t; T[1] = q[a + i + 1] * g + q[c + i + 1] * t; T[2] = q[a + i + 2] * g + q[c + i + 2] * t; T[3] = q[a + i + 3] * g + q[c + i + 3] * t; qnlerp(L, i, L, i, T, 0, m); }
  const h = b.hip, u = k * 3; for (let i = 0; i < 3; i++) { const x = h[u + i] + (h[u + 3 + i] - h[u + i]) * t; hip[i] += (x - hip[i]) * (w >= .999 && !mask ? 1 : hipW); }
}
const T = new Float32Array(4);
export function rootAt(b: Baked, phase: number, o: number[]) { const f = Math.min(1, Math.max(0, phase)) * (b.K - 1), k = Math.min(b.K - 2, Math.floor(f)), t = f - k; o[0] = b.root[k * 2] + (b.root[k * 2 + 2] - b.root[k * 2]) * t; o[1] = b.root[k * 2 + 1] + (b.root[k * 2 + 3] - b.root[k * 2 + 1]) * t; }

export interface ClipSet { idle: Baked[]; walk: Baked[]; run: Baked[]; crawl: Baked[]; attack: Baked[]; lunge: Baked[]; scream: Baked[]; upFront: Baked[]; upBack: Baked[]; climb: Baked[]; charge: Baked[]; limp: Baked[]; stagger: Baked[]; crawlAttack: Baked[]; all: Map<string, Baked> }
export function classify(all: Baked[]): ClipSet {
  const s: ClipSet = { idle: [], walk: [], run: [], crawl: [], attack: [], lunge: [], scream: [], upFront: [], upBack: [], climb: [], charge: [], limp: [], stagger: [], crawlAttack: [], all: new Map() };
  for (const b of all) { const n = b.name.toLowerCase(); s.all.set(b.name, b);
    if (/tpose|t-pose|rest|bind|^turn_|^death_|^knockdown|^feed|^window|^drop/.test(n)) continue; // reached by name through `all`
    if (/crawl/.test(n)) { if (/attack|swipe|bite|lunge/.test(n)) s.crawlAttack.push(b); else if (!/spawn|out|window/.test(n)) s.crawl.push(b); continue; }
    if (/get_?up|stand_?up|rise/.test(n)) (b.lying && b.face > 0 || /back|supine/.test(n) ? s.upBack : s.upFront).push(b);
    else if (/climb|vault/.test(n)) s.climb.push(b); else if (/lunge|leap|pounce/.test(n)) s.lunge.push(b); else if (/attack|swipe|claw|bite|grab|slash|punch/.test(n)) s.attack.push(b);
    else if (/scream|roar|shout|yell/.test(n)) s.scream.push(b); else if (/stagger|hit|react|stumble/.test(n)) s.stagger.push(b); else if (/charge/.test(n)) s.charge.push(b);
    else if (/limp|drag/.test(n) && b.loop) s.limp.push(b); else if (/sniff|twitch/.test(n)) s.idle.push(b); else if (/run|sprint|jog|rush/.test(n)) s.run.push(b); else if (/walk|shamble|shuffle|_fw|stumble/.test(n)) s.walk.push(b); else if (/idle|stand|breath/.test(n)) s.idle.push(b); }
  for (const b of s.walk) if (b.tags.includes('limp')) s.limp.push(b);
  return s;
}
/** clips meant for this kind of infected: its own tag first, never somebody else's signature gait */
export function forKind(set: Baked[], kind: string): Baked[] { const own = set.filter(b => b.tags.includes(kind)); if (own.length && (kind === 'brute' || kind === 'screamer' || kind === 'crawler')) return own; const ok = set.filter(b => own.includes(b) || !b.tags.some(t => t !== kind && (t === 'brute' || t === 'screamer' || t === 'crawler' || t === 'runner'))); return ok.length ? ok : set; }
