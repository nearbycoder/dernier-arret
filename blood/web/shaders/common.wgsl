// ─────────────────────────────────────────────────────────────────────────────
// common.wgsl — shared by every pass. `#include <common>` (resolved by gpu.ts/shader()).
// Bind group 0 = "scene" group (ctx.sceneBGL / frame.sceneBG). Owner: engine-core.
// The prelude (added automatically) defines: HAS_F16 / HAS_SUBGROUPS consts and the
// aliases  hf, hf2, hf3, hf4  (f16 when supported, otherwise f32).
// ─────────────────────────────────────────────────────────────────────────────
const PI = 3.14159265359;
const INV_PI = 0.31830988618;
const VM_DEPTH = 0.9;               // depths above this belong to the viewmodel layer (remapped)

struct Frame {
  view: mat4x4f,                    // world → view (looks down −Z)
  invView: mat4x4f,
  proj: mat4x4f,                    // JITTERED reverse-Z infinite projection
  viewProj: mat4x4f,                // JITTERED
  invViewProj: mat4x4f,             // of the jittered one
  viewProjNJ: mat4x4f,              // un-jittered (motion vectors, UI projection)
  prevViewProjNJ: mat4x4f,          // previous frame, un-jittered
  camPos: vec3f, near: f32,
  prevCamPos: vec3f, time: f32,     // time = scaled sim time (s)
  renderSize: vec2f, invRenderSize: vec2f,   // internal resolution
  outputSize: vec2f, invOutputSize: vec2f,   // swapchain resolution
  jitter: vec2f, prevJitter: vec2f,          // in render pixels, −0.5..0.5 (+x right, +y down)
  projInfo: vec4f,                  // xy = tan(half fov) x,y ; zw = jitter in NDC
  dt: f32, realDt: f32, realTime: f32, frameIndex: u32,
  groupGain: vec4f,                 // GI group gains this frame
  lightCount: u32, heroLight: i32, reflCount: u32, vplCount: u32,
  probeOrigin: vec3f, giScale: f32,
  probeInvSpacing: vec3f, giFallback: f32,
  probeDims: vec3f, wetness: f32,
  fogColor: vec3f, fogDensity: f32,
  fogHeightFalloff: f32, fogBaseY: f32, quality: u32, debugView: u32,
  clusterZ: vec4f,                  // x = scale, y = bias, z = zNear, w = zFar
  rain: vec4f,                      // xyz centre of the rain shaft, w = intensity 0..1
  rainR: f32, bounceGain: f32, mipBias: f32, fast: f32,   // mipBias: log2(render/output) − 0.35, for material textures under temporal upscaling ; fast = 1 on displays above 100 Hz (or when the GPU cannot keep up at 60): work that only converges over time is halved per frame; at 120 frames that still is as many samples a second as at 60
  sky: vec4f,                       // rgb overcast sky radiance seen through openings
  texScale: vec4f,                  // render-size textures are drawn to in part (dynamic resolution): xy = drawn / allocated size this frame, zw = last frame
  prevRenderSize: vec2f, halfAge: f32, _p2: f32,   // halfAge = 1: the half-size occlusion and reflections are last frame's
};

struct Light {
  pos: vec3f, range: f32,
  color: vec3f, kind: u32,          // colour × intensity × flicker × gain ; kind 0 point 1 spot 2 rect
  dir: vec3f, cosOuter: f32,        // direction light travels
  right: vec3f, cosInner: f32,      // rect long axis
  size: vec2f, volumetric: f32, shadow: i32,   // shadow = first ShadowView index, −1 = none (points use 6 consecutive)
  flags: u32, group: u32, sourceRadius: f32, _p: f32, // flags bit0 = hero cookie, bit1 = point-shadow cube, bit2 = contact shadows, bit3 = near field softened by sourceRadius, bit4 = muzzle flash
};
struct ShadowView { viewProj: mat4x4f, layer: i32, near: f32, tanHalf: f32, texel: f32 }; // layer −1 = hero map ; texel = 1/resolution
struct ReflProbe { pos: vec3f, layer: f32, boxMin: vec3f, avgLuma: f32, boxMax: vec3f, fade: f32 };
struct Vpl { pos: vec3f, radius2: f32, normal: vec3f, _p: f32, flux: vec3f, _q: f32 };

const CLUSTER_X = 16u; const CLUSTER_Y = 10u; const CLUSTER_Z = 24u;

@group(0) @binding(0)  var<uniform> frame: Frame;
@group(0) @binding(1)  var<storage, read> lights: array<Light>;
@group(0) @binding(2)  var<storage, read> clusters: array<vec4u>;      // 128-bit light mask per cluster
@group(0) @binding(3)  var<storage, read> shadowViews: array<ShadowView>;
@group(0) @binding(4)  var shadowMaps: texture_depth_2d_array;
@group(0) @binding(5)  var heroShadow: texture_depth_2d;
@group(0) @binding(6)  var sampCmp: sampler_comparison;
@group(0) @binding(7)  var sampLinear: sampler;                        // linear clamp
@group(0) @binding(8)  var sampRepeat: sampler;                        // trilinear anisotropic repeat
@group(0) @binding(9)  var sampPoint: sampler;                         // nearest clamp
@group(0) @binding(10) var noise3d: texture_3d<f32>;                   // 64³ tileable: r value fbm, g worley, b ridged, a high-freq value
@group(0) @binding(11) var blueNoiseTex: texture_2d<f32>;              // 64² rgba blue noise
@group(0) @binding(12) var probeR: texture_3d<f32>;                    // L1 SH (c0,cx,cy,cz) per colour, groups already summed
@group(0) @binding(13) var probeG: texture_3d<f32>;
@group(0) @binding(14) var probeB: texture_3d<f32>;
@group(0) @binding(15) var reflCube: texture_cube_array<f32>;          // GGX-prefiltered, roughness = mip/(mips-1)
@group(0) @binding(16) var<storage, read> reflProbes: array<ReflProbe>;
@group(0) @binding(17) var brdfLut: texture_2d<f32>;                   // x NoV, y roughness → (scale, bias, Ess)
@group(0) @binding(18) var<storage, read> vpls: array<Vpl>;            // one-bounce flashlight fake

// ── small maths ──────────────────────────────────────────────────────────────
fn sq(x: f32) -> f32 { return x * x; }
fn sat(x: f32) -> f32 { return clamp(x, 0.0, 1.0); }
fn luma(c: vec3f) -> f32 { return dot(c, vec3f(0.2126, 0.7152, 0.0722)); }
fn max3(c: vec3f) -> f32 { return max(c.x, max(c.y, c.z)); }
fn octWrap(v: vec2f) -> vec2f { return (1.0 - abs(v.yx)) * select(vec2f(-1.0), vec2f(1.0), v >= vec2f(0.0)); }
fn octEncode(n0: vec3f) -> vec2f { let n = n0 / (abs(n0.x) + abs(n0.y) + abs(n0.z)); return select(octWrap(n.xy), n.xy, n.z >= 0.0); }
fn octDecode(e: vec2f) -> vec3f { var n = vec3f(e, 1.0 - abs(e.x) - abs(e.y)); let t = max(-n.z, 0.0); n = vec3f(n.xy + select(vec2f(t), vec2f(-t), n.xy >= vec2f(0.0)), n.z); return normalize(n); }
fn basis(n: vec3f) -> mat3x3f { let s = select(-1.0, 1.0, n.z >= 0.0); let a = -1.0 / (s + n.z); let b = n.x * n.y * a; return mat3x3f(vec3f(1.0 + s * n.x * n.x * a, s * b, -s * n.x), vec3f(b, s + n.y * n.y * a, -n.y), n); }
fn hash11(p: f32) -> f32 { var x = fract(p * 0.1031); x *= x + 33.33; x *= x + x; return fract(x); }
fn hash21(p: vec2f) -> f32 { var q = fract(vec3f(p.xyx) * 0.1031); q += dot(q, q.yzx + 33.33); return fract((q.x + q.y) * q.z); }
fn hash22(p: vec2f) -> vec2f { var q = fract(vec3f(p.xyx) * vec3f(0.1031, 0.1030, 0.0973)); q += dot(q, q.yzx + 33.33); return fract((q.xx + q.yz) * q.zy); }
/** screen uv → uv for textureSample on a render-size (or half-size) texture of this frame / of the last frame. textureLoad users multiply by renderSize / prevRenderSize */
fn curUv(uv: vec2f) -> vec2f { return min(uv, 1.0 - frame.invRenderSize) * frame.texScale.xy; }
fn histUv(uv: vec2f) -> vec2f { return min(uv, 1.0 - 1.0 / frame.prevRenderSize) * frame.texScale.zw; }
/** 4 blue-noise values for this pixel, animated with the golden ratio (converges under TAA). */
fn isFast() -> bool { return frame.fast > 0.5; }
fn blueNoise(px: vec2u) -> vec4f { return fract(textureLoad(blueNoiseTex, px & vec2u(63u), 0) + f32(frame.frameIndex & 63u) * vec4f(0.61803399, 0.75487767, 0.56984029, 0.41421356)); }
fn vogel(i: f32, n: f32, phi: f32) -> vec2f { let r = sqrt((i + 0.5) / n); let a = i * 2.39996323 + phi; return r * vec2f(cos(a), sin(a)); }

/** 1 where an uncovered pixel may show the sky: only rays leaving through the vault hole (above the rain shaft). No rain shaft = open scene */
fn skyOpen(dir: vec3f) -> f32 { if (frame.rain.w <= 0.0) { return smoothstep(0.03, 0.30, dir.y); } let h = frame.rain.y - frame.camPos.y; if (h <= 0.0) { return 1.0; } if (dir.y <= 0.02) { return 0.0; } let q = frame.camPos.xz + dir.xz * (h / dir.y) - frame.rain.xz; return 1.0 - smoothstep(5.0, 7.0, length(q)); }
// ── depth (reverse-Z infinite; 1 = near plane, 0 = infinity/sky) ─────────────
/** positive view-space distance along −Z, handles the viewmodel remap */
fn linearZ(d0: f32) -> f32 { let d = select(d0, (d0 - VM_DEPTH) / (1.0 - VM_DEPTH), d0 > VM_DEPTH); return frame.near / max(d, 1e-7); }
fn depthFromZ(z: f32) -> f32 { return frame.near / z; }
fn isViewmodel(d: f32) -> bool { return d > VM_DEPTH; }
/** uv (0..1, y down) + linear z → view-space position (jitter-correct) */
fn viewPos(uv: vec2f, z: f32) -> vec3f { let ndc = vec2f(uv.x * 2.0 - 1.0, 1.0 - uv.y * 2.0) - frame.projInfo.zw; return vec3f(ndc * frame.projInfo.xy * z, -z); }
fn worldPos(uv: vec2f, z: f32) -> vec3f { return (frame.invView * vec4f(viewPos(uv, z), 1.0)).xyz; }
/** un-normalised world ray through uv; worldPos = camPos + ray * linearZ */
fn worldRay(uv: vec2f) -> vec3f { return (frame.invView * vec4f(viewPos(uv, 1.0), 0.0)).xyz; }
fn viewToUv(p: vec3f) -> vec2f { let ndc = p.xy / (-p.z * frame.projInfo.xy) + frame.projInfo.zw; return vec2f(ndc.x * 0.5 + 0.5, 0.5 - ndc.y * 0.5); }
/** previous-frame uv of a static world point */
fn prevUv(p: vec3f) -> vec2f { let c = frame.prevViewProjNJ * vec4f(p, 1.0); return vec2f(c.x / c.w * 0.5 + 0.5, 0.5 - c.y / c.w * 0.5); }

// ── light clusters ───────────────────────────────────────────────────────────
fn clusterSlice(z: f32) -> u32 { return u32(clamp(log2(max(z, 1e-3)) * frame.clusterZ.x + frame.clusterZ.y, 0.0, f32(CLUSTER_Z) - 1.0)); }
fn clusterIndex(uv: vec2f, z: f32) -> u32 { let c = vec2u(clamp(uv * vec2f(f32(CLUSTER_X), f32(CLUSTER_Y)), vec2f(0.0), vec2f(f32(CLUSTER_X) - 1.0, f32(CLUSTER_Y) - 1.0))); return c.x + CLUSTER_X * (c.y + CLUSTER_Y * clusterSlice(z)); }
// iterate:  let m = clusters[clusterIndex(uv, z)]; for (var w = 0u; w < 4u; w++) { var b = m[w]; while (b != 0u) { let i = w * 32u + firstTrailingBit(b); b &= b - 1u; … lights[i] … } }

// ── direct light intensity (no BRDF, no shadow) ──────────────────────────────
/** weapon-light beam profile: hot core, faint reflector rings, soft corona, wide spill. t = sin-ish angular radius 0 centre … 1 outer edge, a = azimuth */
fn heroCookie(t: f32, a: f32) -> f32 {
  let core = exp(-sq(t / 0.20)) * 0.80;
  let corona = exp(-sq(t / 0.42)) * 0.24;
  let spill = 0.050 * (1.0 - smoothstep(0.62, 0.99, t)) * (1.0 + 0.45 * smoothstep(0.45, 0.80, t));
  let rings = 1.0 + 0.055 * sin(t * 46.0 + 0.6 * sin(a * 2.0)) * smoothstep(0.10, 0.3, t) * (1.0 - smoothstep(0.55, 0.9, t)) + 0.03 * sin(a * 5.0 + 1.3) * smoothstep(0.15, 0.5, t);
  return (core + corona + spill) * rings * (1.0 - smoothstep(0.78, 1.0, t));
}
fn lightWindow(d2: f32, range: f32) -> f32 { return sq(sat(1.0 - sq(d2 / (range * range)))); }
/** angular falloff of spots. L = unit vector from point to light */
fn spotFalloff(l: Light, L: vec3f) -> f32 {
  let c = dot(-L, l.dir);
  if ((l.flags & 1u) != 0u) {
    if (c <= l.cosOuter) { return 0.0; }
    let p = -L - l.dir * c; let t = length(p) / sqrt(max(1.0 - l.cosOuter * l.cosOuter, 1e-5));
    return heroCookie(t, atan2(dot(p, cross(l.dir, l.right)), dot(p, l.right)));
  }
  let s = sat((c - l.cosOuter) / max(l.cosInner - l.cosOuter, 1e-4)); return s * s * (3.0 - 2.0 * s);
}
/** the weapon light's near field is softened (1/(d²+18)) so point-blank targets keep detail */
fn heroNear(l: Light) -> f32 { return select(select(0.0, sq(l.sourceRadius), (l.flags & 8u) != 0u), 18.0, (l.flags & 1u) != 0u); }
struct LightAt { L: vec3f, E: vec3f, dist: f32 };  // E = perpendicular irradiance (multiply by NoL for a surface, by phase for fog)
/** Cheap un-shadowed evaluation usable for fog & particles (rect lights approximated by a clamped area emitter). */
fn lightAt(l: Light, P: vec3f) -> LightAt {
  var o: LightAt; var q = l.pos;
  if (l.kind == 2u) { let r = P - l.pos; q = l.pos + l.right * clamp(dot(r, l.right), -l.size.x * 0.5, l.size.x * 0.5); }
  let v = q - P; let d2 = dot(v, v); let d = sqrt(d2); let L = v / max(d, 1e-4);
  var a = lightWindow(d2, l.range);
  if (l.kind == 1u) { a *= spotFalloff(l, L) / max(d2 + heroNear(l), 1e-3); }
  else if (l.kind == 2u) { let area = l.size.x * l.size.y; a *= max(dot(-L, l.dir), 0.0) * area / (dot(l.pos - P, l.pos - P) + area * 0.5 + 0.02); }
  else { a /= max(d2 + heroNear(l), 1e-3); }
  o.L = L; o.E = l.color * a; o.dist = d; return o;
}

// ── shadows ──────────────────────────────────────────────────────────────────
fn cubeFace(v: vec3f) -> i32 { let a = abs(v); if (a.x >= a.y && a.x >= a.z) { return select(1, 0, v.x > 0.0); } if (a.y >= a.z) { return select(3, 2, v.y > 0.0); } return select(5, 4, v.z > 0.0); }
fn shadowViewIndex(l: Light, P: vec3f) -> i32 { if ((l.flags & 2u) != 0u) { return l.shadow + cubeFace(P - l.pos); } return l.shadow; }
fn shadowTap(sv: ShadowView, uv: vec2f, d: f32) -> f32 { if (sv.layer < 0) { return textureSampleCompareLevel(heroShadow, sampCmp, uv, d); } return textureSampleCompareLevel(shadowMaps, sampCmp, uv, sv.layer, d); }
fn shadowDepth(sv: ShadowView, uv: vec2f) -> f32 { if (sv.layer < 0) { return textureSampleLevel(heroShadow, sampPoint, uv, 0u); } return textureSampleLevel(shadowMaps, sampPoint, uv, sv.layer, 0u); }
struct ShadowPos { uv: vec2f, d: f32, z: f32 };
fn shadowProject(sv: ShadowView, P: vec3f) -> ShadowPos { let c = sv.viewProj * vec4f(P, 1.0); var o: ShadowPos; o.z = c.w; o.d = c.z / max(c.w, 1e-4); o.uv = vec2f(c.x / c.w * 0.5 + 0.5, 0.5 - c.y / c.w * 0.5); return o; }
/** One hardware-PCF tap; for fog / particles. 1 = lit. */
fn lightShadowFast(l: Light, P: vec3f) -> f32 {
  if (l.shadow < 0) { return 1.0; }
  let sv = shadowViews[shadowViewIndex(l, P)]; let s = shadowProject(sv, P);
  if (s.z <= sv.near || any(s.uv < vec2f(0.0)) || any(s.uv > vec2f(1.0))) { return 1.0; }
  return shadowTap(sv, s.uv, s.d * 1.004);
}
/** Surface shadow. N = geometric-ish normal, noise = blueNoise().x. PCSS on the hero light, 6–8 tap rotated PCF elsewhere. */
fn lightShadow(l: Light, P0: vec3f, N: vec3f, noise: f32) -> f32 {
  if (l.shadow < 0) { return 1.0; }
  let sv = shadowViews[shadowViewIndex(l, P0)];
  let toL = l.pos - P0; let dist = length(toL); let texelWorld = 2.0 * sv.tanHalf * dist * sv.texel;
  let slope = 1.0 - sat(dot(N, toL / max(dist, 1e-4)));
  let P = P0 + N * (texelWorld * (0.6 + 2.2 * slope) + 0.002) + toL / max(dist, 1e-4) * (texelWorld + 0.003);
  let s = shadowProject(sv, P);
  if (s.z <= sv.near || any(s.uv < vec2f(0.0)) || any(s.uv > vec2f(1.0))) { return 1.0; }
  let phi = noise * 6.2831853; let toUv = 0.5 / (sv.tanHalf * s.z);     // world metres at receiver depth → uv
  if (sv.layer < 0) {
    let zr = s.z; let search = l.sourceRadius * toUv * (zr - sv.near) / zr * 1.0 + 2.0 * sv.texel;
    var zb = 0.0; var nb = 0.0;
    let nBlk = select(select(5, 4, isFast()), 8, frame.quality >= 3u); let nPcf = select(select(8, 5, isFast()), 16, frame.quality >= 3u);   // TAA integrates the rotated kernels
    for (var i = 0; i < nBlk; i++) { let d = shadowDepth(sv, s.uv + vogel(f32(i), f32(nBlk), phi) * search); if (d > s.d * 1.002) { zb += sv.near / d; nb += 1.0; } }
    if (nb < 0.5) { return 1.0; } if (nb > f32(nBlk) - 0.5) { return 0.0; }   // fully lit / full umbra: no filtering needed
    zb /= nb; let pen = clamp(l.sourceRadius * (zr - zb) / zb * toUv, 1.2 * sv.texel, 48.0 * sv.texel);
    var sum = 0.0; for (var i = 0; i < nPcf; i++) { sum += shadowTap(sv, s.uv + vogel(f32(i), f32(nPcf), phi + 1.7) * pen, s.d); }
    return sum / f32(nPcf);
  }
  let r = max(1.6 * sv.texel, l.sourceRadius * 0.35 * toUv);
  let n = select(select(4, 2, isFast()), 8, frame.quality >= 3u); var sum = 0.0;
  for (var i = 0; i < n; i++) { sum += shadowTap(sv, s.uv + vogel(f32(i), f32(n), phi) * r, s.d); }
  return sum / f32(n);
}

// ── global illumination ──────────────────────────────────────────────────────
/** L1 SH probe volume: "outgoing radiance for albedo 1" for a surface with normal n. n = vec3f(0) → isotropic (fog, smoke). */
fn probeIrradiance(P: vec3f, n: vec3f) -> vec3f {
  let uvw = ((P + n * 0.18 - frame.probeOrigin) * frame.probeInvSpacing + 0.5) / frame.probeDims;
  let r = textureSampleLevel(probeR, sampLinear, uvw, 0.0); let g = textureSampleLevel(probeG, sampLinear, uvw, 0.0); let b = textureSampleLevel(probeB, sampLinear, uvw, 0.0);
  let v = vec4f(1.0, n); return max(vec3f(dot(r, v), dot(g, v), dot(b, v)), vec3f(0.0)) * frame.giScale;
}
/** luminance SH at a point: one fetch, any number of normals */
fn probeLuma(P: vec3f) -> vec4f { let uvw = ((P - frame.probeOrigin) * frame.probeInvSpacing + 0.5) / frame.probeDims; return (textureSampleLevel(probeR, sampLinear, uvw, 0.0) * 0.2126 + textureSampleLevel(probeG, sampLinear, uvw, 0.0) * 0.7152 + textureSampleLevel(probeB, sampLinear, uvw, 0.0) * 0.0722) * frame.giScale; }
struct Bounce { n: vec3f, r: vec3f, iso: vec3f };
/** flashlight bounce for a surface normal, a reflection direction and isotropic, in one loop */
fn bounceAll(P: vec3f, n: vec3f, r: vec3f, first: u32) -> Bounce {
  var o: Bounce; let st = 1u + u32(frame.fast);   // fast displays: every other one, which half is up to the caller
  for (var i = first; i < frame.vplCount; i += st) { let v = vpls[i]; let d = v.pos - P; let d2 = dot(d, d); let L = d * inverseSqrt(d2 + 1e-5); let c = max(-dot(L, v.normal), 0.0); if (c <= 0.0) { continue; }
    let f = v.flux * (c / (d2 + v.radius2)); o.n += f * max(dot(L, n), 0.0); o.r += f * max(dot(L, r), 0.0); o.iso += f; }
  let k = INV_PI * f32(st); o.n *= k; o.r *= k; o.iso *= 0.5 * k; return o;
}
/** flashlight bounce (virtual disk lights). Same units as probeIrradiance. */
fn bounceIrradiance(P: vec3f, n: vec3f) -> vec3f {
  var sum = vec3f(0.0);
  for (var i = 0u; i < frame.vplCount; i++) { let v = vpls[i]; let d = v.pos - P; let d2 = dot(d, d); let L = d * inverseSqrt(d2 + 1e-5);
    sum += v.flux * (max(dot(-L, v.normal), 0.0) * select(0.5, max(dot(L, n), 0.0), any(n != vec3f(0.0))) / (d2 + v.radius2)); }
  return sum * INV_PI;
}
