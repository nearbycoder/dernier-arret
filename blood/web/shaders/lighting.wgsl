#include <brdf>
@group(1) @binding(0) var tDepth: texture_depth_2d;
@group(1) @binding(1) var tAlbedo: texture_2d<f32>;
@group(1) @binding(2) var tNorm: texture_2d<f32>;
@group(1) @binding(3) var tOrm: texture_2d<f32>;
@group(1) @binding(4) var tGi: texture_2d<f32>;
@group(1) @binding(5) var tAo: texture_2d<f32>;     // half: ao, linear z
@group(1) @binding(6) var tSsr: texture_2d<f32>;    // half: rgb, confidence
@group(1) @binding(7) var tLinZ: texture_2d<f32>;
@group(1) @binding(9) var tVel: texture_2d<f32>;
@group(1) @binding(8) var outHdr: texture_storage_2d<rgba16float, write>;

const VM_FILL = 18.0;    // torch light coming back from what the beam hits, on gun and hands
const BODY_FILL = 2.2;  // the same on characters outside the beam
const BODY_AMB = 2.0;   // characters: probes are too coarse for the light that reaches a body from the lit wall beside it
fn contactShadow(P: vec3f, N: vec3f, L: vec3f, dist: f32, noise: f32, z: f32) -> f32 {
  let len = min(0.22 + 0.01 * z, dist * 0.6); let n = select(select(6, 4, isFast()), 12, frame.quality >= 3u); let o = P + N * (0.002 + z * 0.0009); let a = frame.view * vec4f(o, 1.0); let b = frame.view * vec4f(o + L * len, 1.0);
  for (var i = 0; i < n; i++) { let t = (f32(i) + 0.3 + noise * 0.7) / f32(n); let p = mix(a.xyz, b.xyz, t * t * 0.4 + t * 0.6); if (p.z > -frame.near) { break; } let uv = viewToUv(p); if (any(uv < vec2f(0.0)) || any(uv > vec2f(1.0))) { break; }
    let sz = textureLoad(tLinZ, vec2i(uv * frame.renderSize), 0).x; let d = -p.z - sz; if (d > 0.004 + z * 0.0015 && d < 0.09 + z * 0.012) { return 1.0 - (1.0 - t * 0.6) * 0.95; } }
  return 1.0;
}
@compute @workgroup_size(8, 8) fn main(@builtin(global_invocation_id) id: vec3u) {
  let px = id.xy; if (any(vec2f(px) >= frame.renderSize)) { return; }
  let d = textureLoad(tDepth, px, 0); let uv = (vec2f(px) + 0.5) * frame.invRenderSize; let ray = worldRay(uv);
  if (d <= 0.0) { let dir = normalize(ray); let c = frame.sky.rgb * (0.75 + 0.5 * textureSampleLevel(noise3d, sampRepeat, dir * 0.35, 0.0).x) * skyOpen(dir); textureStore(outHdr, px, vec4f(c, 1.0)); return; }
  let z = linearZ(d); let P = frame.camPos + ray * z; let V = normalize(-ray);
  let nw = textureLoad(tNorm, px, 0); let N = normalize(nw.xyz); let orm = textureLoad(tOrm, px, 0); let alb = textureLoad(tAlbedo, px, 0).rgb; let gi = textureLoad(tGi, px, 0).rgb;
  let bits = u32(orm.w * 255.0 + 0.5); let kind = bits & 127u; let hasLm = (bits & 128u) != 0u; let aux = nw.w - select(0.0, 2.0, nw.w >= 1.5);
  var s = makeSurf(P, N, V, alb, orm.y, orm.z, kind, aux); let bn = blueNoise(px);
  // half-res upsample (bilateral on depth)
  let hs = frame.renderSize * 0.5; var hu = uv; if (frame.halfAge > 0.5) { hu -= textureLoad(tVel, px, 0).xy; }   /* occlusion and reflections of the last frame: look where this surface was */ let hp = hu * hs - 0.5; let hb = floor(hp); let hf_ = hp - hb; var aoS = 0.0; var ssr = vec4f(0.0); var wS = 0.0; var wR = 0.0;
  for (var k = 0; k < 4; k++) { let o = vec2f(f32(k & 1), f32(k >> 1)); let c = vec2i(clamp(hb + o, vec2f(0.0), hs - 1.0)); let q = textureLoad(tAo, c, 0); let bw = mix(1.0 - hf_, hf_, o); let w = (bw.x * bw.y + 0.02) * exp(-abs(q.y - z) / (0.02 * z + 0.01)) + 1e-5; aoS += q.x * w; wS += w; ssr += textureLoad(tSsr, c, 0) * w; wR += w; }
  let ssao = aoS / wS; ssr /= wR; let ao = min(orm.x, 1.0) * ssao;
  var irr = gi; if (!hasLm || kind == 4u) { irr = probeIrradiance(P, N); } s.cut = max(3e-4, luma(irr) * 0.015);   // lights adding < 0.4 % of the ambient are not worth a shadow lookup
  var diff = vec3f(0.0); var spec = vec3f(0.0);
  // direct
  let m = clusters[clusterIndex(uv, z)];
  for (var w = 0u; w < 4u; w++) { var b = m[w]; while (b != 0u) { let i = w * 32u + firstTrailingBit(b); b &= b - 1u; let l = lights[i];
    var r = shadeLight(s, l, bn.x, false);
    if ((l.flags & 16u) != 0u && isViewmodel(d)) { r.d *= 0.08; r.s *= 0.08; }   // the flash is unshadowed: gun and hands mostly face away from it
    if ((l.flags & 5u) != 0u && max3(r.d + r.s) > 1e-4) { let v = l.pos - P; let dl = length(v); let cs = contactShadow(P, N, v / dl, dl, bn.y, z); r.d *= cs; r.s *= cs; }
    diff += r.d; spec += r.s; } }
  // cavities occlude even direct light a little (micro-shadowing)
  let ms = mix(1.0, sat(orm.x * 1.2), 0.5); diff *= ms; spec *= ms;
  // indirect

  let irrL = luma(irr); let R = reflect(-V, s.N); let dom = normalize(mix(s.N, R, (1.0 - s.rough) * (sqrt(1.0 - s.rough) + s.rough)));
  let ba = bounceAll(P, N, dom, select(0u, (px.x + px.y + frame.frameIndex) & 1u, isFast())); var bounce = ba.n * frame.bounceGain;
  if (isViewmodel(d)) { irr /= 1.0 + 7.0 * luma(irr); bounce += ba.iso * vec3f(1.06, 1.0, 0.92) * (0.75 + 0.35 * N.y) * frame.bounceGain * VM_FILL; }
  else if (nw.w >= 1.5 && kind >= 1u && kind <= 3u) { let wrap = probeIrradiance(P, vec3f(0.0)); irr = mix(irr, wrap, 0.4) * BODY_AMB; bounce += ba.iso * (0.8 + 0.2 * N.y) * frame.bounceGain * BODY_FILL; }   // what the beam hits lights the room behind it: second bounce onto gun and gloves, from no particular side
  let aoc = max(vec3f(ao), ((ao * (2.0404 * s.diff - 0.3324) + (-4.7951 * s.diff + 0.6417)) * ao + (2.7552 * s.diff + 0.6903)) * ao); // multi-bounce AO
  diff += (irr + bounce) * s.diff * aoc;
  var env = envSpecular(P, dom, s.rough, irrL) + ba.r * frame.bounceGain * 0.6; let so = specOcclusion(s.NoV, ao, s.rough); env = mix(env * so, ssr.rgb, ssr.a);
  spec += env * (s.F0 * s.ess.x + s.ess.y) * s.ms;
  var c = diff + spec; if (isViewmodel(d)) { c /= 1.0 + 9.0 * luma(c); }   // the camera is exposed for the dark hall: daylight or a flash on gloves an arm's length away must not bleach
  if (kind == 4u) { c += gi; }
  if (frame.debugView != 0u) { switch (frame.debugView) { case 1u: { c = alb; } case 2u: { c = N * 0.5 + 0.5; } case 3u: { c = orm.xyz; } case 4u: { c = vec3f(ssao); } case 5u: { c = ssr.rgb * ssr.a; } case 6u: { c = irr + bounce; } case 7u: { c = diff / max(alb, vec3f(0.02)); } case 8u: { c = spec; } case 9u: { c = vec3f(f32(countOneBits(m.x) + countOneBits(m.y)) / 12.0); } case 10u: { c = gi; } default: {} } }
  textureStore(outHdr, px, vec4f(min(c, vec3f(2000.0)), 1.0));
}
