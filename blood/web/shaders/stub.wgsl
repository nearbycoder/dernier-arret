// fallback tonemap (until engine-fx lands): auto exposure from the prevLit mip tail + filmic curve
#include <common>
@group(1) @binding(0) var tC: texture_2d<f32>;
@group(1) @binding(1) var tAvg: texture_2d<f32>;
@vertex fn vs(@builtin(vertex_index) i: u32) -> @builtin(position) vec4f { return vec4f(f32((i << 1u) & 2u) * 2.0 - 1.0, f32(i & 2u) * 2.0 - 1.0, 0.0, 1.0); }
fn agx(c0: vec3f) -> vec3f { let m = mat3x3f(vec3f(0.842479062253094, 0.0423282422610123, 0.0423756549057051), vec3f(0.0784335999999992, 0.878468636469772, 0.0784336), vec3f(0.0792237451477643, 0.0791661274605434, 0.879142973793104)); var v = m * max(c0, vec3f(1e-9)); v = clamp((log2(v) + 12.47393) / 16.5, vec3f(0.0), vec3f(1.0)); let x2 = v * v; let x4 = x2 * x2; v = 15.5 * x4 * x2 - 40.14 * x4 * v + 31.96 * x4 - 6.868 * x2 * v + 0.4298 * x2 + 0.1191 * v - 0.00232;
  let l = luma(v); v = pow(max(v, vec3f(0.0)), vec3f(1.12)); v = l + 1.15 * (v - l); let mi = mat3x3f(vec3f(1.19687900512017, -0.0528968517574562, -0.0529716355144438), vec3f(-0.0980208811401368, 1.15190312990417, -0.0980434501171241), vec3f(-0.0990297440797205, -0.0989611768448433, 1.15107367264116)); return sat3(mi * v); }
fn sat3(v: vec3f) -> vec3f { return clamp(v, vec3f(0.0), vec3f(1.0)); }
@fragment fn fs(@builtin(position) p: vec4f) -> @location(0) vec4f { let uv = p.xy * frame.invOutputSize; let c = textureSampleLevel(tC, sampLinear, uv, 0.0).rgb; let m = f32(textureNumLevels(tAvg)) - 1.0; var s = 0.0; for (var y = 0; y < 4; y++) { for (var x = 0; x < 4; x++) { s += log2(luma(textureSampleLevel(tAvg, sampLinear, (vec2f(f32(x), f32(y)) + 0.5) / 4.0, m).rgb) + 1e-3); } } let e = clamp(0.16 / exp2(s / 16.0), 0.15, 6.0); return vec4f(agx(c * e * exp2(tuned.x)), 1.0); }
@group(1) @binding(2) var<uniform> tuned: vec4f;
@group(1) @binding(3) var mipSrc: texture_2d<f32>;
@group(1) @binding(4) var mipDst: texture_storage_2d<rgba16float, write>;
@compute @workgroup_size(8, 8) fn mip(@builtin(global_invocation_id) id: vec3u) { let s = vec2f(textureDimensions(mipDst)); if (any(vec2f(id.xy) >= s)) { return; } let uv = (vec2f(id.xy) + 0.5) / s; let c = min(textureSampleLevel(mipSrc, sampLinear, uv, 0.0).rgb, vec3f(100.0)); /* one bilinear tap = the 2×2 box */ textureStore(mipDst, id.xy, vec4f(c, 1.0)); }
