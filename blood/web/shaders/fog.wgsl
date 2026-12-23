#include <common>
#include <fogvol>
@group(1) @binding(0) var<uniform> fogp: FogParams;
@group(1) @binding(1) var srcVol: texture_3d<f32>;                                  // inject: history   integrate: scattering
@group(1) @binding(2) var dstVol: texture_storage_3d<rgba16float, write>;
@group(1) @binding(4) var occTex: texture_depth_2d;

fn hg(c: f32, g: f32) -> f32 { let d = 1.0 + g * g - 2.0 * g * c; return (1.0 - g * g) / (4.0 * PI * d * sqrt(d)); }
fn phase(c: f32) -> f32 { return mix(hg(c, fogp.phase.y), hg(c, fogp.phase.x), fogp.phase.z); }
fn sliceZ(w: f32) -> f32 { return fogp.range.x * exp(w / fogp.dims.w); }

fn density(P: vec3f) -> f32 {
  // two drifting octaves: slow banks + finer wisps, never uniform, never a cloud texture
  let a = textureSampleLevel(noise3d, sampRepeat, P * vec3f(0.055, 0.10, 0.055) + fogp.wind.xyz, 0.0);
  let b = textureSampleLevel(noise3d, sampRepeat, P * vec3f(0.19, 0.31, 0.19) + fogp.wind.xyz * 2.3 + vec3f(a.r, a.g, a.r) * 0.22, 0.0);
  let n = a.r * 0.6 + b.r * 0.4; let c = fogp.wind.w;
  let wisp = max(1.0 + (smoothstep(0.30, 0.72, n) * 2.0 - 1.0) * c, 0.05);
  var d = frame.fogDensity * exp(-max(P.y - frame.fogBaseY, 0.0) * frame.fogHeightFalloff) * wisp;
  let np = u32(fogp.range.w);
  for (var i = 0u; i < np; i++) { let q = P - fogp.puffs[i].xyz; let r = fogp.puffs[i].w; let t = sat(1.0 - dot(q, q) / (r * r)); if (t > 0.0) { d += fogp.puffDensity[i / 4u][i % 4u] * t * t * smoothstep(0.25, 0.75, b.r + t * 0.25); } }
  return d;
}

@compute @workgroup_size(4, 4, 4) fn inject(@builtin(global_invocation_id) id: vec3u) {
  let dims = vec3u(fogp.dims.xyz); if (any(id >= dims)) { return; }
  // reproject last frame's scattering
  var h = vec4f(0.0); var hasH = false;
  if (fogp.range.z > 0.5) {
    let Pc = frame.camPos + worldRay((vec2f(id.xy) + 0.5) / fogp.dims.xy + frame.jitter * frame.invRenderSize) * sliceZ((f32(id.z) + 0.5) / fogp.dims.z);
    let c = fogp.made * vec4f(Pc, 1.0); let puv = vec2f(c.x / c.w * 0.5 + 0.5, 0.5 - c.y / c.w * 0.5); let pw = fogW(fogp, c.w);
    if (c.w > fogp.range.x && all(puv > vec2f(0.0)) && all(puv < vec2f(1.0)) && pw < 1.0) { hasH = true; h = textureSampleLevel(srcVol, sampLinear, vec3f(puv, pw), 0.0); }
  }
  // beyond ~2.6 m a 3D checkerboard refreshes half of the froxels at a time (fast displays run this pass every 2nd frame)
  let tick = frame.frameIndex >> select(0u, 1u, isFast()); if (hasH && id.z * 100u > dims.z * 40u && ((id.x + id.y + id.z + tick) & 1u) == 1u) { textureStore(dstVol, id, h); return; }
  // froxels well behind the visible surface are never looked up: keep density + ambient (sane history), skip the lights
  let tile = frame.renderSize / fogp.dims.xy; let o = vec2f(id.xy) * tile; let mxp = frame.renderSize - 1.0; var dm = textureLoad(occTex, vec2u(min(o + tile * 0.5, mxp)), 0);
  dm = min(dm, min(textureLoad(occTex, vec2u(o), 0), textureLoad(occTex, vec2u(min(o + tile, mxp)), 0))); dm = min(dm, min(textureLoad(occTex, vec2u(min(o + vec2f(tile.x, 0.0), mxp)), 0), textureLoad(occTex, vec2u(min(o + vec2f(0.0, tile.y), mxp)), 0)));
  let visible = dm <= 0.0 || isViewmodel(dm) || sliceZ((f32(id.z) - 1.5) / fogp.dims.z) < linearZ(dm) * 1.06;
  // … and refresh them rarely: they only have to be plausible when something in front of them moves away
  if (!visible && hasH && ((id.x * 3u + id.y * 5u + id.z + (tick >> 1u)) & 7u) != 0u) { textureStore(dstVol, id, h); return; }
  let bn = fract(textureLoad(blueNoiseTex, (id.xy + id.z * vec2u(17u, 29u)) & vec2u(63u), 0) + fogp.jitter);
  let j = vec3f(bn.xy * 0.9 + 0.05, bn.z);
  let uv = (vec2f(id.xy) + j.xy) / fogp.dims.xy; let z = sliceZ((f32(id.z) + j.z) / fogp.dims.z);
  let P = frame.camPos + worldRay(uv + frame.jitter * frame.invRenderSize) * z; let V = normalize(frame.camPos - P);
  let d = density(P);
  let vq = (P - frame.probeOrigin) * frame.probeInvSpacing; let vo = length(max(max(-vq, vq - frame.probeDims + 1.0), vec3f(0.0)) / frame.probeInvSpacing);   // metres outside the probe volume: clamped edge probes know nothing there
  var S = probeIrradiance(P, vec3f(0.0)) * exp(-0.6 * vo); S /= 1.0 + 3.0 * luma(S);   // haze lit by open daylight: keep the hall's contrast when standing under the vault hole
  var hero = 0.0;
  let m = select(vec4u(0u), clusters[clusterIndex(uv, z)], visible);
  for (var w = 0u; w < 4u; w++) { var b = m[w]; while (b != 0u) {
    let i = w * 32u + firstTrailingBit(b); b &= b - 1u; let l = lights[i]; if (l.volumetric <= 0.0) { continue; }
    let e = lightAt(l, P); if (max3(e.E) < 1e-5) { continue; }
    var c = e.E * (l.volumetric * phase(dot(-e.L, V)));
    if (i32(i) == frame.heroLight) {   // weapon light sits next to the lens: tame the 1/d² singularity that would veil the picture
      c *= fogp.phase.w * smoothstep(1.2, 6.0, e.dist); }
    else if (l.kind == 1u) { c *= fogp.extra.x * mix(0.08, 1.0, smoothstep(2.0, 14.0, z)); }   /* shafts are seen from outside, not from within */
    c *= lightShadowFast(l, P); S += c; if (i32(i) == frame.heroLight) { hero = luma(c); }
  } }
  var cur = vec4f(S * frame.fogColor * d, d);
  if (hasH) {
    // trust history less where the light itself is moving or was just switched (flashlight, muzzle flash)
    let lc = luma(cur.rgb) + 1e-5; let lh = luma(h.rgb) + 1e-5; let change = smoothstep(0.8, 2.6, abs(log2(lc / lh)));
    let k = max(mix(1.0 - fogp.jitter.w, 0.20, sat(hero * luma(frame.fogColor) * d / lc)), change * 0.30);
    cur = mix(h, cur, k);
  }
  textureStore(dstVol, id, cur);
}

@compute @workgroup_size(8, 8, 1) fn integrate(@builtin(global_invocation_id) id: vec3u) {
  let dims = vec3u(fogp.dims.xyz); if (any(id.xy >= dims.xy)) { return; }
  let len = length(vec3f((vec2f(id.xy) + 0.5) / fogp.dims.xy * 2.0 - 1.0, 1.0) * vec3f(frame.projInfo.xy, 1.0));
  var L = vec3f(0.0); var T = 1.0; var z0 = 0.0;
  for (var k = 0u; k < dims.z; k++) {
    let z1 = sliceZ(f32(k + 1u) / fogp.dims.z); let ds = (z1 - z0) * len; z0 = z1;
    let s = textureLoad(srcVol, vec3u(id.xy, k), 0); let st = max(s.a, 1e-6); let t = exp(-st * ds);
    L += T * (s.rgb - s.rgb * t) / st; T *= t; textureStore(dstVol, vec3u(id.xy, k), vec4f(L, T));
  }
}

@group(1) @binding(3) var depthTex: texture_depth_2d;
@vertex fn vs(@builtin(vertex_index) i: u32) -> @builtin(position) vec4f { return vec4f(f32((i << 1u) & 2u) * 2.0 - 1.0, f32(i & 2u) * 2.0 - 1.0, 0.0, 1.0); }
@fragment fn fs(@builtin(position) p: vec4f) -> @location(0) vec4f {
  let px = vec2u(p.xy); let d = textureLoad(depthTex, px, 0); var z = linearZ(d); if (d <= 0.0) { z = mix(9.0, fogp.range.y, skyOpen(normalize(worldRay(p.xy * frame.invRenderSize)))); }   // unlit voids stay dark instead of integrating 90 m of haze
  let bn = blueNoise(px) - 0.5;
  let w = fogW(fogp, z) * fogp.dims.z + bn.z * 0.8; let zz = sliceZ(clamp(w, 0.0, fogp.dims.z) / fogp.dims.z);
  var uv = p.xy * frame.invRenderSize;
  if (fogp.range.z > 1.5) {   // last frame's volume: where this point was in it
    let ray = worldRay(uv); let c = fogp.made * vec4f(frame.camPos + ray * zz, 1.0); uv = vec2f(c.x / c.w * 0.5 + 0.5, 0.5 - c.y / c.w * 0.5); return fogLookup(fogp, srcVol, uv + bn.xy / fogp.dims.xy, max(c.w, fogp.range.x)); }
  return fogLookup(fogp, srcVol, uv + bn.xy / fogp.dims.xy, zz);
}
