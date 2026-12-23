#include <common>
struct Decal { m0: vec4f, m1: vec4f, m2: vec4f, uv: vec4f, color: vec4f, p: vec4f, q: vec4f }; // world→box rows (box −.5….5, +z = out of surface) ; p: layer, birth, life, growTime ; q: normalStrength, emissive, sizeMetres, isDynamic
@group(1) @binding(0) var<storage, read> decals: array<Decal>;
@group(1) @binding(1) var<storage, read> order: array<u32>;
@group(1) @binding(2) var tDepth: texture_depth_2d;
@group(1) @binding(3) var tNormC: texture_2d<f32>;
@group(1) @binding(4) var aAlb: texture_2d_array<f32>;
@group(1) @binding(5) var aNrm: texture_2d_array<f32>;
@group(1) @binding(6) var aOrm: texture_2d_array<f32>;
struct V { @builtin(position) clip: vec4f, @location(0) @interpolate(flat) id: u32 };
@vertex fn vs(@builtin(vertex_index) vi: u32, @builtin(instance_index) ii: u32) -> V {
  let id = order[ii]; let D = decals[id]; let t = array<u32, 36>(0u,2u,1u, 1u,2u,3u, 4u,5u,6u, 5u,7u,6u, 0u,1u,4u, 1u,5u,4u, 2u,6u,3u, 3u,6u,7u, 0u,4u,2u, 2u,4u,6u, 1u,3u,5u, 3u,7u,5u)[vi]; let c = vec3f(f32(t & 1u), f32((t >> 1u) & 1u), f32(t >> 2u)) - 0.5;
  // invert the affine rows (orthogonal axes): world = Σ axis_i * c_i + centre, axis_i = row_i / |row_i|²
  let a = D.m0.xyz / dot(D.m0.xyz, D.m0.xyz); let b = D.m1.xyz / dot(D.m1.xyz, D.m1.xyz); let n = D.m2.xyz / dot(D.m2.xyz, D.m2.xyz); let p = a * (c.x - D.m0.w) + b * (c.y - D.m1.w) + n * (c.z - D.m2.w);
  var o: V; o.clip = frame.viewProj * vec4f(p, 1.0); o.id = id; return o; }
struct O { @location(0) alb: vec4f, @location(1) nrm: vec4f, @location(2) orm: vec4f };
@fragment fn fs(v: V) -> O {
  let px = vec2i(v.clip.xy); let D = decals[v.id]; let d = textureLoad(tDepth, px, 0); if (d <= 0.0 || d > VM_DEPTH) { discard; } let nw = textureLoad(tNormC, px, 0); if (nw.w >= 1.5) { discard; }
  let uv = v.clip.xy * frame.invRenderSize; let z = linearZ(d); let P = vec4f(worldPos(uv, z), 1.0); let b = vec3f(dot(D.m0, P), dot(D.m1, P), dot(D.m2, P)); if (any(abs(b) > vec3f(0.5))) { discard; }
  let N = normalize(nw.xyz); let ax = normalize(D.m2.xyz); let facing = dot(N, ax); let age = frame.time - D.p.y; let grow = select(1.0, sat(sqrt(max(age, 0.0) / max(D.p.w, 1e-3))), D.p.w > 0.0); let g = b.xy / max(grow, 0.05); if (any(abs(g) > vec2f(0.5))) { discard; }
  let ang = smoothstep(0.15, 0.45, facing) * (1.0 - smoothstep(0.35, 0.5, abs(b.z))); let fade = select(1.0, 1.0 - smoothstep(D.p.z * 0.85, D.p.z, age), D.p.z > 0.0);
  let t = vec2f(g.x + 0.5, 0.5 - g.y); let auv = mix(D.uv.xy, D.uv.zw, t); let dim = f32(textureDimensions(aAlb).x); let texPerM = dim * abs(D.uv.z - D.uv.x) / D.q.z; let pxM = z * frame.projInfo.y * 2.0 / frame.renderSize.y; let lod = log2(max(texPerM * pxM / sqrt(clamp(dot(N, normalize(frame.camPos - P.xyz)), 0.12, 1.0)), 1.0)) + min(frame.mipBias, -0.2); let L = i32(D.p.x);
  let a = textureSampleLevel(aAlb, sampLinear, auv, L, lod); let rl = vec2f(log2(f32(textureDimensions(aNrm).x) / dim), log2(f32(textureDimensions(aOrm).x) / dim)); /* normal/ORM arrays may be half size (art2d) */ let n = textureSampleLevel(aNrm, sampLinear, auv, L, max(lod + rl.x, 0.0)).xy * 2.0 - 1.0; let o = textureSampleLevel(aOrm, sampLinear, auv, L, max(lod + rl.y, 0.0));
  let et = (vec2f(0.5) - abs(g)) * dim * abs(D.uv.zw - D.uv.xy) * exp2(-max(lod, 0.0)); let rim = sat(min(et.x, et.y) - 0.25); /* outermost texel of the sampled mip holds the atlas neighbour: fade it */
  let k = ang * fade * D.color.a * rim; let op = a.a * k; if (op < 0.004 && o.a * k < 0.004) { discard; }
  let Nb = select(N, ax, D.q.x < 0.0); /* normalStrength < 0: rigid plate / liquid film, hides the relief underneath (art2d) */
  let T = normalize(D.m0.xyz - Nb * dot(D.m0.xyz, Nb)); let B = normalize(D.m1.xyz - Nb * dot(D.m1.xyz, Nb)); let nn = normalize(Nb + (T * n.x + B * n.y) * abs(D.q.x) * 1.6);
  var r: O; r.alb = vec4f(a.rgb * D.color.rgb, op); r.nrm = vec4f(nn, o.a * k); r.orm = vec4f(o.x, o.y, o.z, o.a * k); return r;
}
