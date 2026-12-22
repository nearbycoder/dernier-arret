// glTF/GLB → plain CPU data. The renderer attaches GPU resources via `gpu` (WeakMap or field, renderer's choice).
import { assetFetch } from '../assets.ts';
import type { Vec3 } from '../contracts.ts';
import { m4 } from './math.ts';
export interface GltfNode { name: string; parent: number; children: number[]; mesh: number; skin: number; t: Float32Array; r: Float32Array; s: Float32Array; }
export interface GltfPrimitive { material: number; indices: Uint32Array; position: Float32Array; normal: Float32Array; tangent: Float32Array; uv0: Float32Array; uv1: Float32Array | null; color: Float32Array | null; joints: Uint16Array | null; weights: Float32Array | null; min: Vec3; max: Vec3; }
export interface GltfMaterial {
  name: string; baseColor: [number, number, number, number]; metallic: number; roughness: number; emissive: Vec3; normalScale: number; occlusionStrength: number;
  baseColorTex: string | null; mrTex: string | null; normalTex: string | null; occlusionTex: string | null; emissiveTex: string | null; // absolute urls
  uvScale: [number, number]; alphaMode: 'OPAQUE' | 'MASK' | 'BLEND'; alphaCutoff: number; doubleSided: boolean; extras: Record<string, any>;
}
export interface GltfSkin { joints: number[]; inverseBind: Float32Array; }
export interface GltfChannel { node: number; path: 't' | 'r' | 's'; times: Float32Array; values: Float32Array; step: boolean; }
export interface GltfClip { name: string; duration: number; channels: GltfChannel[]; }
export interface GltfModel { url: string; nodes: GltfNode[]; order: number[]; /* parents first */ nodeIndex: Map<string, number>; meshes: { name: string; primitives: GltfPrimitive[] }[]; materials: GltfMaterial[]; skins: GltfSkin[]; clips: GltfClip[]; restPose: Float32Array; /* nodes*16 model space */ min: Vec3; max: Vec3; gpu?: any; }
const COMP: Record<number, any> = { 5120: Int8Array, 5121: Uint8Array, 5122: Int16Array, 5123: Uint16Array, 5125: Uint32Array, 5126: Float32Array };
const NUM: Record<string, number> = { SCALAR: 1, VEC2: 2, VEC3: 3, VEC4: 4, MAT4: 16 };
export async function loadGltf(url: string): Promise<GltfModel> { const r = await assetFetch(url); if (!r.ok) throw new Error(`${r.status} ${url}`); return parseGlb(await r.arrayBuffer(), new URL(url, location.href).href); }
export function parseGlb(buf: ArrayBuffer, url: string): GltfModel {
  const dv = new DataView(buf); if (dv.getUint32(0, true) !== 0x46546c67) throw new Error('not a GLB: ' + url);
  const jl = dv.getUint32(12, true), j = JSON.parse(new TextDecoder().decode(new Uint8Array(buf, 20, jl))), binOff = 20 + jl + 8;
  const read = (ai: number, asFloat = false): any => {
    const a = j.accessors[ai], C = COMP[a.componentType], n = NUM[a.type], out = new C(a.count * n);
    if (a.bufferView !== undefined) { const bv = j.bufferViews[a.bufferView], off = binOff + (bv.byteOffset || 0) + (a.byteOffset || 0), bs = C.BYTES_PER_ELEMENT, st = bv.byteStride || bs * n;
      if (st === bs * n && off % bs === 0) out.set(new C(buf, off, a.count * n));
      else { const u = new Uint8Array(out.buffer), src = new Uint8Array(buf); for (let i = 0; i < a.count; i++) u.set(src.subarray(off + i * st, off + i * st + bs * n), i * bs * n); } }
    if (!asFloat || C === Float32Array) return out;
    const f = new Float32Array(out.length), d = !a.normalized ? 1 : ({ 5120: 127, 5121: 255, 5122: 32767, 5123: 65535 } as any)[a.componentType]; for (let i = 0; i < f.length; i++) f[i] = out[i] / d; return f; };
  const nodes: GltfNode[] = (j.nodes || []).map((n: any, i: number) => {
    let t = n.translation || [0, 0, 0], r = n.rotation || [0, 0, 0, 1], s = n.scale || [1, 1, 1];
    if (n.matrix) { const m = n.matrix; t = [m[12], m[13], m[14]]; r = m4.toQuat(m); s = [Math.hypot(m[0], m[1], m[2]), Math.hypot(m[4], m[5], m[6]), Math.hypot(m[8], m[9], m[10])]; }
    return { name: n.name || 'node' + i, parent: -1, children: n.children || [], mesh: n.mesh ?? -1, skin: n.skin ?? -1, t: new Float32Array(t), r: new Float32Array(r), s: new Float32Array(s) }; });
  nodes.forEach((n, i) => n.children.forEach(c => (nodes[c].parent = i)));
  const order: number[] = []; const visit = (i: number) => { order.push(i); nodes[i].children.forEach(visit); }; nodes.forEach((n, i) => n.parent < 0 && visit(i));
  const img = (ti: any): string | null => { if (!ti) return null; const im = j.images[j.textures[ti.index].source]; if (!im?.uri) { console.warn('embedded image ignored — run tools/pack.py', url); return null; } return new URL(im.uri, url).href; };
  const materials: GltfMaterial[] = (j.materials || []).map((m: any) => { const p = m.pbrMetallicRoughness || {}; const es = m.extensions?.KHR_materials_emissive_strength?.emissiveStrength ?? 1; const xf = p.baseColorTexture?.extensions?.KHR_texture_transform?.scale || [1, 1];
    return { name: m.name || '', baseColor: p.baseColorFactor || [1, 1, 1, 1], metallic: p.metallicFactor ?? 1, roughness: p.roughnessFactor ?? 1, emissive: (m.emissiveFactor || [0, 0, 0]).map((x: number) => x * es) as Vec3, normalScale: m.normalTexture?.scale ?? 1, occlusionStrength: m.occlusionTexture?.strength ?? 1,
      baseColorTex: img(p.baseColorTexture), mrTex: img(p.metallicRoughnessTexture), normalTex: img(m.normalTexture), occlusionTex: img(m.occlusionTexture), emissiveTex: img(m.emissiveTexture), uvScale: xf, alphaMode: m.alphaMode || 'OPAQUE', alphaCutoff: m.alphaCutoff ?? 0.5, doubleSided: !!m.doubleSided, extras: m.extras || {} }; });
  if (!materials.length) materials.push({ name: 'default', baseColor: [0.6, 0.6, 0.6, 1], metallic: 0, roughness: 0.8, emissive: [0, 0, 0], normalScale: 1, occlusionStrength: 1, baseColorTex: null, mrTex: null, normalTex: null, occlusionTex: null, emissiveTex: null, uvScale: [1, 1], alphaMode: 'OPAQUE', alphaCutoff: 0.5, doubleSided: false, extras: {} });
  const meshes = (j.meshes || []).map((me: any) => ({ name: me.name || '', primitives: me.primitives.filter((p: any) => (p.mode ?? 4) === 4).map((p: any): GltfPrimitive => {
    const A = p.attributes, position: Float32Array = read(A.POSITION, true), nv = position.length / 3;
    let ix = p.indices !== undefined ? read(p.indices) : Uint32Array.from({ length: nv }, (_, i) => i); if (!(ix instanceof Uint32Array)) ix = Uint32Array.from(ix);
    const normal = A.NORMAL !== undefined ? read(A.NORMAL, true) : flatNormals(position, ix), uv0 = A.TEXCOORD_0 !== undefined ? read(A.TEXCOORD_0, true) : new Float32Array(nv * 2);
    let color: Float32Array | null = null; if (A.COLOR_0 !== undefined) { const c = read(A.COLOR_0, true); if (j.accessors[A.COLOR_0].type === 'VEC4') color = c; else { color = new Float32Array(nv * 4).fill(1); for (let i = 0; i < nv; i++) { color[i * 4] = c[i * 3]; color[i * 4 + 1] = c[i * 3 + 1]; color[i * 4 + 2] = c[i * 3 + 2]; } } }
    let joints = A.JOINTS_0 !== undefined ? read(A.JOINTS_0) : null; if (joints && !(joints instanceof Uint16Array)) joints = Uint16Array.from(joints);
    const min: Vec3 = [1e9, 1e9, 1e9], max: Vec3 = [-1e9, -1e9, -1e9]; for (let i = 0; i < position.length; i++) { const k = i % 3; if (position[i] < min[k]) min[k] = position[i]; if (position[i] > max[k]) max[k] = position[i]; }
    return { material: p.material ?? 0, indices: ix, position, normal, tangent: A.TANGENT !== undefined ? read(A.TANGENT, true) : genTangents(position, normal, uv0, ix), uv0, uv1: A.TEXCOORD_1 !== undefined ? read(A.TEXCOORD_1, true) : null, color, joints, weights: A.WEIGHTS_0 !== undefined ? read(A.WEIGHTS_0, true) : null, min, max }; }) }));
  const skins: GltfSkin[] = (j.skins || []).map((s: any) => ({ joints: s.joints, inverseBind: s.inverseBindMatrices !== undefined ? read(s.inverseBindMatrices) : Float32Array.from({ length: s.joints.length * 16 }, (_, i) => (i % 16) % 5 === 0 ? 1 : 0) }));
  const clips: GltfClip[] = (j.animations || []).map((a: any) => { let dur = 0; const channels: GltfChannel[] = [];
    for (const c of a.channels) { const path = ({ translation: 't', rotation: 'r', scale: 's' } as any)[c.target.path]; if (!path || c.target.node === undefined) continue; const s = a.samplers[c.sampler], times = read(s.input, true); let values = read(s.output, true);
      if (s.interpolation === 'CUBICSPLINE') { const n = path === 'r' ? 4 : 3, v = new Float32Array(times.length * n); for (let i = 0; i < times.length; i++) for (let k = 0; k < n; k++) v[i * n + k] = values[(i * 3 + 1) * n + k]; values = v; }
      dur = Math.max(dur, times[times.length - 1]); channels.push({ node: c.target.node, path, times, values, step: s.interpolation === 'STEP' }); }
    return { name: a.name || '', duration: dur, channels }; });
  const nodeIndex = new Map(nodes.map((n, i) => [n.name, i] as [string, number])), restPose = new Float32Array(nodes.length * 16), L = new Float32Array(16);
  for (const i of order) { const n = nodes[i]; m4.fromTRS(n.t, n.r, n.s, L); if (n.parent < 0) restPose.set(L, i * 16); else m4.mul(restPose, L, restPose, n.parent * 16, 0, i * 16); }
  const min: Vec3 = [1e9, 1e9, 1e9], max: Vec3 = [-1e9, -1e9, -1e9];
  nodes.forEach((n, i) => { if (n.mesh < 0) return; for (const p of meshes[n.mesh].primitives) for (let c = 0; c < 8; c++) { const q: Vec3 = [c & 1 ? p.max[0] : p.min[0], c & 2 ? p.max[1] : p.min[1], c & 4 ? p.max[2] : p.min[2]], w = n.skin >= 0 ? q : m4.point(restPose, q, i * 16); for (let k = 0; k < 3; k++) { min[k] = Math.min(min[k], w[k]); max[k] = Math.max(max[k], w[k]); } } });
  return { url, nodes, order, nodeIndex, meshes, materials, skins, clips, restPose, min, max };
}
function flatNormals(p: Float32Array, ix: Uint32Array) { const n = new Float32Array(p.length); for (let i = 0; i < ix.length; i += 3) { const a = ix[i] * 3, b = ix[i + 1] * 3, c = ix[i + 2] * 3, ux = p[b] - p[a], uy = p[b + 1] - p[a + 1], uz = p[b + 2] - p[a + 2], vx = p[c] - p[a], vy = p[c + 1] - p[a + 1], vz = p[c + 2] - p[a + 2], x = uy * vz - uz * vy, y = uz * vx - ux * vz, z = ux * vy - uy * vx; for (const k of [a, b, c]) { n[k] += x; n[k + 1] += y; n[k + 2] += z; } } for (let i = 0; i < n.length; i += 3) { const l = Math.hypot(n[i], n[i + 1], n[i + 2]) || 1; n[i] /= l; n[i + 1] /= l; n[i + 2] /= l; } return n; }
function genTangents(p: Float32Array, n: Float32Array, uv: Float32Array, ix: Uint32Array) { const nv = p.length / 3, T = new Float32Array(nv * 3), B = new Float32Array(nv * 3), out = new Float32Array(nv * 4);
  for (let i = 0; i < ix.length; i += 3) { const a = ix[i], b = ix[i + 1], c = ix[i + 2], du1 = uv[b * 2] - uv[a * 2], dv1 = uv[b * 2 + 1] - uv[a * 2 + 1], du2 = uv[c * 2] - uv[a * 2], dv2 = uv[c * 2 + 1] - uv[a * 2 + 1], d = du1 * dv2 - du2 * dv1; if (Math.abs(d) < 1e-12) continue; const r = 1 / d;
    for (let k = 0; k < 3; k++) { const e1 = p[b * 3 + k] - p[a * 3 + k], e2 = p[c * 3 + k] - p[a * 3 + k], t = (e1 * dv2 - e2 * dv1) * r, bt = (e2 * du1 - e1 * du2) * r; for (const v of [a, b, c]) { T[v * 3 + k] += t; B[v * 3 + k] += bt; } } }
  for (let i = 0; i < nv; i++) { const nx = n[i * 3], ny = n[i * 3 + 1], nz = n[i * 3 + 2], d = nx * T[i * 3] + ny * T[i * 3 + 1] + nz * T[i * 3 + 2]; let x = T[i * 3] - nx * d, y = T[i * 3 + 1] - ny * d, z = T[i * 3 + 2] - nz * d, l = Math.hypot(x, y, z); if (l < 1e-8) { if (Math.abs(nx) < 0.9) { x = 0; y = nz; z = -ny; } else { x = -nz; y = 0; z = nx; } l = Math.hypot(x, y, z); } x /= l; y /= l; z /= l;
    const cx = ny * z - nz * y, cy = nz * x - nx * z, cz = nx * y - ny * x; out[i * 4] = x; out[i * 4 + 1] = y; out[i * 4 + 2] = z; out[i * 4 + 3] = cx * B[i * 3] + cy * B[i * 3 + 1] + cz * B[i * 3 + 2] < 0 ? 1 : -1; /* glTF V points down while normal-map green points up → bitangent = −dP/dV */ } return out; }
