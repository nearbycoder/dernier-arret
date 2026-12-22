// one-bounce flashlight: 4×4 virtual disk lights gathered from the hero shadow map; albedo/normal from the GBuffer when on screen
#include <common>
@group(1) @binding(0) var<storage, read_write> outV: array<Vpl>;
@group(1) @binding(1) var<storage, read> L: array<Light>;
@group(1) @binding(2) var<storage, read> SV: array<ShadowView>;
@group(1) @binding(3) var<uniform> F: Frame;
@group(1) @binding(4) var hs: texture_depth_2d;
@group(1) @binding(5) var tAlb: texture_2d<f32>;
@group(1) @binding(6) var tN: texture_2d<f32>;
@group(1) @binding(7) var tZ: texture_2d<f32>;
@group(1) @binding(8) var<uniform> inv: mat4x4f;
@group(1) @binding(9) var smp: sampler;
fn unproj(sv: ShadowView, uv: vec2f, l: Light) -> vec4f { let d = textureSampleLevel(hs, smp, uv, 0u); let z = select(sv.near / d, 60.0, d <= 1e-5); let v = vec4f((uv.x * 2.0 - 1.0) * sv.tanHalf * z, (1.0 - uv.y * 2.0) * sv.tanHalf * z, -z, 1.0); return vec4f((inv * v).xyz, select(1.0, 0.0, d <= 1e-5)); }
@compute @workgroup_size(16) fn main(@builtin(global_invocation_id) id: vec3u) {
  let k = id.x; if (F.heroLight < 0) { return; } let l = L[u32(F.heroLight)]; let sv = SV[u32(l.shadow)]; let ring = select(select(2u, 1u, k < 6u), 0u, k == 0u); let sinO = sqrt(1.0 - l.cosOuter * l.cosOuter);
  // 1 centre + 5 inner (r .28) + 10 outer (r .66) directions ; solid angle weights
  var t = 0.0; var a = 0.0; var dt = 0.14; if (ring == 1u) { t = 0.28; a = f32(k - 1u) * 1.2566; dt = 0.30; } if (ring == 2u) { t = 0.68; a = f32(k - 6u) * 0.62832; dt = 0.52; }
  var pos = vec3f(0.0); var nrm = vec3f(0.0); var flux = vec3f(0.0); var wsum = 0.0;
  for (var j = 0u; j < 4u; j++) { let o = vogel(f32(j), 4.0, f32(k)) * dt * 0.5; let q = vec2f(cos(a), sin(a)) * t + o; let r = min(length(q), 0.98); let s = r * sinO; let c = sqrt(1.0 - s * s); let suv = vec2f(q.x * sinO, -q.y * sinO) / (c * sv.tanHalf) * 0.5 + 0.5;
    let p = unproj(sv, suv, l); if (p.w < 0.5) { continue; } let e = 6.0 * sv.texel; let px = unproj(sv, suv + vec2f(e, 0.0), l).xyz - p.xyz; let py = unproj(sv, suv + vec2f(0.0, e), l).xyz - p.xyz; let D = p.xyz - l.pos; let d = length(D); var n = cross(px, py); if (dot(n, D) > 0.0) { n = -n; } n = normalize(n + 1e-9 * -D); var alb = vec3f(0.20, 0.19, 0.17);
    let cl = F.viewProjNJ * vec4f(p.xyz, 1.0); if (cl.w > 0.05) { let uv = vec2f(cl.x / cl.w * 0.5 + 0.5, 0.5 - cl.y / cl.w * 0.5); if (all(uv > vec2f(0.0)) && all(uv < vec2f(1.0))) { let pxl = vec2i(uv * F.renderSize); if (abs(textureLoad(tZ, pxl, 0).x - cl.w) < 0.15 + 0.05 * cl.w) { alb = textureLoad(tAlb, pxl, 0).rgb; n = normalize(textureLoad(tN, pxl, 0).xyz); } } }
    let I = l.color * heroCookie(r, a); let dw = 2.0 * PI * (1.0 - l.cosOuter) * select(select(0.081, 0.033, ring == 1u), 0.022, ring == 0u); // solid angle share
    let ph = I * dw * 0.25 * (d * d / (d * d + 18.0)); flux += ph * alb * INV_PI; pos += p.xyz * luma(ph); nrm += n * luma(ph); wsum += luma(ph); }
  var v: Vpl; if (wsum > 0.0) { v.pos = pos / wsum; v.normal = normalize(nrm + 1e-6); v.pos += v.normal * 0.05; let d = distance(v.pos, l.pos); v.radius2 = sq(0.18 + d * sinO * dt * 0.75); v.flux = flux; }
  let old = outV[k]; let same = distance(old.pos, v.pos) < 1.2; let h = select(1.0, 0.35, same); v.pos = mix(old.pos, v.pos, h); v.flux = mix(old.flux, v.flux, h); v.radius2 = mix(old.radius2, v.radius2, h); v.normal = normalize(mix(old.normal, v.normal, h) + 1e-6); outV[k] = v;
}
