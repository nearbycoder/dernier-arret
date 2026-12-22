// forward glass / blended materials; reuses the gbuffer vertex layout
#include <brdf>
struct Inst { m0: vec4f, m1: vec4f, m2: vec4f, p0: vec4f, p1: vec4f, p2: vec4f, tint: vec4f, emissive: f32, blood: f32, dissolve: f32, bits: u32 };
@group(1) @binding(0) var<storage, read> insts: array<Inst>;
@group(1) @binding(1) var<storage, read> visible: array<u32>;
struct Mat { base: vec4f, emissive: vec3f, nScale: f32, metallic: f32, rough: f32, occ: f32, cutoff: f32, uvScale: vec2f, kind: u32, flags: u32, wet: f32, grime: f32, detailScale: f32, transl: f32 };
@group(2) @binding(0) var<uniform> mat: Mat;
@group(2) @binding(1) var tBase: texture_2d<f32>;
@group(2) @binding(2) var tNormal: texture_2d<f32>;
@group(2) @binding(3) var tMr: texture_2d<f32>;
@group(2) @binding(5) var tEmis: texture_2d<f32>;
@group(2) @binding(6) var sMat: sampler;
struct VIn { @location(0) pos: vec3f, @location(2) n: vec4f, @location(3) t: vec4f, @location(4) uv: vec2f, @location(5) uv1: vec2f, @location(6) mask: vec4f };
struct V { @builtin(position) clip: vec4f, @location(0) wp: vec3f, @location(1) n: vec3f, @location(2) uv: vec2f, @location(3) @interpolate(flat) id: u32, @location(4) t: vec4f };
@vertex fn vs(v: VIn, @builtin(instance_index) ii: u32) -> V { let id = visible[ii]; let I = insts[id]; var o: V; let p = vec4f(v.pos, 1.0); let vn = octDecode(v.n.xy); let vt = vec4f(octDecode(v.t.xy), v.mask.w * 2.0 - 1.0); o.wp = vec3f(dot(I.m0, p), dot(I.m1, p), dot(I.m2, p)); o.n = vec3f(dot(I.m0.xyz, vn), dot(I.m1.xyz, vn), dot(I.m2.xyz, vn)); o.t = vec4f(dot(I.m0.xyz, vt.xyz), dot(I.m1.xyz, vt.xyz), dot(I.m2.xyz, vt.xyz), vt.w); o.uv = v.uv * mat.uvScale; o.id = id; o.clip = frame.viewProj * vec4f(o.wp, 1.0); return o; }
@fragment fn fs(v: V) -> @location(0) vec4f {   // premultiplied
  let base = textureSample(tBase, sMat, v.uv) * mat.base; let mr = textureSample(tMr, sMat, v.uv).xyz; let em = textureSample(tEmis, sMat, v.uv).rgb * mat.emissive * insts[v.id].emissive; let nS = textureSample(tNormal, sMat, v.uv).xy * 2.0 - 1.0;
  let uv = v.clip.xy * frame.invRenderSize; let z = linearZ(v.clip.z); let V = normalize(frame.camPos - v.wp); var N = normalize(v.n); if (dot(N, V) < 0.0) { N = -N; } let T = normalize(v.t.xyz - N * dot(v.t.xyz, N) + 1e-6); N = normalize(N + (T * nS.x + cross(N, T) * v.t.w * nS.y) * mat.nScale);
  let dirt = textureSampleLevel(noise3d, sampRepeat, v.wp * 0.9, 0.0).x * textureSampleLevel(noise3d, sampRepeat, v.wp * vec3f(5.0, 1.1, 5.0), 0.0).x; let glass = mat.kind == 6u; var a = base.a; if (glass) { a = sat(max(a * 0.5, 0.04) + smoothstep(0.18, 0.55, dirt) * 0.35 + mat.grime * 0.3); }
  let alb = base.rgb * insts[v.id].tint.rgb * select(1.0, 0.5, glass); let s = makeSurf(v.wp, N, V, alb, max(mr.y * mat.rough, 0.05), mr.z * mat.metallic, 0u, 0.0); let bn = blueNoise(vec2u(v.clip.xy));
  let irr = probeIrradiance(v.wp, N) + bounceIrradiance(v.wp, N) * frame.bounceGain; var d = irr * s.diff; var sp = envSpecular(v.wp, reflect(-V, N), s.rough, luma(irr)) * (s.F0 * s.ess.x + s.ess.y);
  let m = clusters[clusterIndex(uv, z)]; for (var w = 0u; w < 4u; w++) { var b = m[w]; while (b != 0u) { let i = w * 32u + firstTrailingBit(b); b &= b - 1u; let l = shadeLight(s, lights[i], bn.y, false); sp += l.s; d += l.d; } }
  let F = select(0.0, 0.04 + 0.96 * pow(1.0 - s.NoV, 5.0), glass); return vec4f(d * a + sp + em, sat(a + F));
}
