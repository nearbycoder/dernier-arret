// one-off compute: BRDF LUT, cube prefilter ; per-frame: SH group sum
const PI = 3.14159265359;
@group(0) @binding(0) var lut: texture_storage_2d<rgba16float, write>;
fn ham(i: u32, n: u32) -> vec2f { return vec2f(f32(i) / f32(n), f32(reverseBits(i)) * 2.3283064365386963e-10); }
fn ggx(u: vec2f, a: f32) -> vec3f { let p = 2.0 * PI * u.x; let c = sqrt((1.0 - u.y) / (1.0 + (a * a - 1.0) * u.y)); let s = sqrt(max(1.0 - c * c, 0.0)); return vec3f(s * cos(p), s * sin(p), c); }
@compute @workgroup_size(8, 8) fn brdf(@builtin(global_invocation_id) id: vec3u) { let S = vec2f(textureDimensions(lut)); let nv = max((f32(id.x) + 0.5) / S.x, 0.002); let r = max((f32(id.y) + 0.5) / S.y, 0.02); let a = r * r; let V = vec3f(sqrt(1.0 - nv * nv), 0.0, nv); var A = 0.0; var B = 0.0; let n = 512u;
  for (var i = 0u; i < n; i++) { let H = ggx(ham(i, n), a); let L = 2.0 * dot(V, H) * H - V; if (L.z <= 0.0) { continue; } let a2 = a * a; let g = 2.0 * L.z * nv / (L.z * sqrt(nv * nv * (1.0 - a2) + a2) + nv * sqrt(L.z * L.z * (1.0 - a2) + a2)); let vh = max(dot(V, H), 0.0); let gv = g * vh / max(H.z * nv, 1e-5); let f = pow(1.0 - vh, 5.0); A += (1.0 - f) * gv; B += f * gv; }
  textureStore(lut, id.xy, vec4f(A, B, 0.0, 1.0) / f32(n)); }
struct PF { rough: f32, size: f32, layer: u32, n: u32 };
@group(0) @binding(1) var<uniform> pf: PF;
@group(0) @binding(2) var srcCube: texture_cube<f32>;
@group(0) @binding(3) var smp: sampler;
@group(0) @binding(4) var dstCube: texture_storage_2d_array<rgba16float, write>;
fn faceDir(f: u32, uv: vec2f) -> vec3f { let u = uv.x; let v = uv.y; switch (f) { case 0u: { return vec3f(1.0, -v, -u); } case 1u: { return vec3f(-1.0, -v, u); } case 2u: { return vec3f(u, 1.0, v); } case 3u: { return vec3f(u, -1.0, -v); } case 4u: { return vec3f(u, -v, 1.0); } default: { return vec3f(-u, -v, -1.0); } } }
@compute @workgroup_size(8, 8) fn prefilter(@builtin(global_invocation_id) id: vec3u) { if (f32(id.x) >= pf.size || f32(id.y) >= pf.size) { return; } let N = normalize(faceDir(id.z, (vec2f(id.xy) + 0.5) / pf.size * 2.0 - 1.0)); if (pf.rough <= 0.0) { textureStore(dstCube, id.xy, pf.layer * 6u + id.z, vec4f(textureSampleLevel(srcCube, smp, N, 0.0).rgb, 1.0)); return; }
  let a = pf.rough * pf.rough; let up = select(vec3f(1.0, 0.0, 0.0), vec3f(0.0, 0.0, 1.0), abs(N.z) < 0.99); let T = normalize(cross(up, N)); let B = cross(N, T); var c = vec3f(0.0); var w = 0.0; let sz = f32(textureDimensions(srcCube).x);
  for (var i = 0u; i < pf.n; i++) { let h = ggx(ham(i, pf.n), a); let H = T * h.x + B * h.y + N * h.z; let L = 2.0 * dot(N, H) * H - N; let nl = dot(N, L); if (nl <= 0.0) { continue; } let a2 = a * a; let d = (h.z * a2 - h.z) * h.z + 1.0; let pdf = a2 / (PI * d * d) * 0.25 + 1e-4; let lod = 0.5 * log2(6.0 * sz * sz / (4.0 * PI) / (f32(pf.n) * pdf)) + 0.5; c += min(textureSampleLevel(srcCube, smp, L, max(lod, 0.0)).rgb, vec3f(50.0)) * nl; w += nl; }
  textureStore(dstCube, id.xy, pf.layer * 6u + id.z, vec4f(c / max(w, 1e-4), 1.0)); }
@group(0) @binding(5) var srcArr: texture_2d_array<f32>;
@group(0) @binding(6) var dstArr: texture_storage_2d_array<rgba16float, write>;
@compute @workgroup_size(8, 8) fn downsample(@builtin(global_invocation_id) id: vec3u) { let s = textureDimensions(dstArr); if (any(id.xy >= s)) { return; } let p = id.xy * 2u; textureStore(dstArr, id.xy, id.z, (textureLoad(srcArr, p, id.z, 0) + textureLoad(srcArr, p + vec2u(1u, 0u), id.z, 0) + textureLoad(srcArr, p + vec2u(0u, 1u), id.z, 0) + textureLoad(srcArr, p + vec2u(1u, 1u), id.z, 0)) * 0.25); }
struct SH { dims: vec3u, groups: u32, gain: vec4f };
@group(0) @binding(7) var<uniform> sh: SH;
@group(0) @binding(8) var<storage, read> shData: array<vec4f>;   // group→z→y→x→(R,G,B)
@group(0) @binding(9) var shR: texture_storage_3d<rgba16float, write>;
@group(0) @binding(10) var shG: texture_storage_3d<rgba16float, write>;
@group(0) @binding(11) var shB: texture_storage_3d<rgba16float, write>;
@compute @workgroup_size(4, 4, 4) fn sumSH(@builtin(global_invocation_id) id: vec3u) { if (any(id >= sh.dims)) { return; } let i = id.x + sh.dims.x * (id.y + sh.dims.y * id.z); let n = sh.dims.x * sh.dims.y * sh.dims.z; var r = vec4f(0.0); var g = vec4f(0.0); var b = vec4f(0.0); for (var k = 0u; k < sh.groups; k++) { let o = (i + n * k) * 3u; let w = sh.gain[k]; r += shData[o] * w; g += shData[o + 1u] * w; b += shData[o + 2u] * w; } textureStore(shR, id, r); textureStore(shG, id, g); textureStore(shB, id, b); }
