#include <common>
#include <exposure_buf>
// Temporal upscaler. Resolves directly into LENS space: every output pixel is traced through the lens model to its source position, so the barrel
// distortion costs no extra resampling and the magnified centre really accumulates sub-pixel detail.
struct TaaParams { lambda: f32, prevLambda: f32, aspect: f32, valid: f32, maxW: f32, sharp: f32, heat: f32, _p: f32 };
@group(1) @binding(0) var<uniform> P: TaaParams;
@group(1) @binding(1) var colorTex: texture_2d<f32>;   // `prep` reads the picture; `fs` what prep made of it: tonemapped YCoCg, reactive mask
@group(1) @binding(2) var depthTex: texture_depth_2d;
@group(1) @binding(9) var nearTex: texture_2d<f32>;    // of the 3×3 around each source pixel the surface closest to the eye: its motion, linear z (0 = sky), and packed: place in the 3×3, is it / are there weapon pixels, world pixels
@group(1) @binding(10) var outColor: texture_storage_2d<rgba16float, write>;
@group(1) @binding(11) var outNear: texture_storage_2d<rgba16float, write>;
@group(1) @binding(3) var velTex: texture_2d<f32>;
@group(1) @binding(4) var maskTex: texture_2d<f32>;
@group(1) @binding(5) var histTex: texture_2d<f32>;
@group(1) @binding(6) var prevDepth: texture_2d<f32>;
@group(1) @binding(7) var<storage, read> expo: Exposure;

fn toSrc(uv: vec2f, l: f32) -> vec2f { let n = uv * 2.0 - 1.0; let q = vec2f(n.x * P.aspect, n.y); let r2 = dot(q, q) / (P.aspect * P.aspect + 1.0); return n * ((1.0 - l) / (1.0 - l * r2)) * 0.5 + 0.5; }
fn toOut(uv: vec2f, l: f32) -> vec2f { let n = uv * 2.0 - 1.0; let q = vec2f(n.x * P.aspect, n.y); let r2 = dot(q, q) / (P.aspect * P.aspect + 1.0); let a = 1.0 - l; return n * (2.0 / (a + sqrt(a * a + 4.0 * l * r2))) * 0.5 + 0.5; }
fn tm(c: vec3f) -> vec3f { let x = max(c * expo.value, vec3f(0.0)); return x / (1.0 + max3(x)); }
fn itm(c: vec3f) -> vec3f { return max(c, vec3f(0.0)) / max(1.0 - max3(c), 1e-3) / max(expo.value, 1e-6); }

/** What every output pixel needs of a source pixel and its neighbours, once per source pixel: there are 2–4 output pixels to each */
@compute @workgroup_size(8, 8) fn prep(@builtin(global_invocation_id) id: vec3u) {
  let sz = vec2i(frame.renderSize); let p = vec2i(id.xy); if (any(p >= sz)) { return; } let isz = sz - 1;
  textureStore(outColor, p, vec4f(toYCoCg(tm(textureLoad(colorTex, p, 0).rgb)), textureLoad(maskTex, p, 0).r));
  var best = -1.0; var at = vec2i(0); var hasV = false; var hasW = false;
  for (var y = -1; y <= 1; y++) { for (var x = -1; x <= 1; x++) { let z = textureLoad(depthTex, clamp(p + vec2i(x, y), vec2i(0), isz), 0); if (z > best) { best = z; at = vec2i(x, y); } if (isViewmodel(z)) { hasV = true; } else { hasW = true; } } }
  at = clamp(p + at, vec2i(0), isz) - p; let k = u32(at.x + 1) + 3u * u32(at.y + 1) + select(0u, 16u, isViewmodel(best)) + select(0u, 32u, hasV) + select(0u, 64u, hasW);
  textureStore(outNear, p, vec4f(textureLoad(velTex, p + at, 0).xy, select(0.0, min(linearZ(best), 60000.0), best > 0.0), f32(k)));
}
/** Catmull-Rom in 5 bilinear taps, on tonemapped history */
fn history(uv: vec2f) -> vec3f {
  let sz = frame.outputSize; let p = uv * sz; let c = floor(p - 0.5) + 0.5; let f = p - c;
  let w0 = f * (-0.5 + f * (1.0 - 0.5 * f)); let w1 = 1.0 + f * f * (-2.5 + 1.5 * f); let w2 = f * (0.5 + f * (2.0 - 1.5 * f)); let w3 = f * f * (-0.5 + 0.5 * f);
  let w12 = w1 + w2; let t0 = (c - 1.0) / sz; let t12 = (c + w2 / w12) / sz; let t3 = (c + 2.0) / sz;
  var s = vec4f(textureSampleLevel(histTex, sampLinear, vec2f(t12.x, t0.y), 0.0).rgb, 1.0) * (w12.x * w0.y);
  s += vec4f(textureSampleLevel(histTex, sampLinear, vec2f(t0.x, t12.y), 0.0).rgb, 1.0) * (w0.x * w12.y);
  s += vec4f(textureSampleLevel(histTex, sampLinear, vec2f(t12.x, t12.y), 0.0).rgb, 1.0) * (w12.x * w12.y);
  s += vec4f(textureSampleLevel(histTex, sampLinear, vec2f(t3.x, t12.y), 0.0).rgb, 1.0) * (w3.x * w12.y);
  s += vec4f(textureSampleLevel(histTex, sampLinear, vec2f(t12.x, t3.y), 0.0).rgb, 1.0) * (w12.x * w3.y);
  return max(s.rgb / s.a, vec3f(0.0));
}
@vertex fn vs(@builtin(vertex_index) i: u32) -> @builtin(position) vec4f { return vec4f(f32((i << 1u) & 2u) * 2.0 - 1.0, f32(i & 2u) * 2.0 - 1.0, 0.0, 1.0); }
@fragment fn fs(@builtin(position) pos: vec4f) -> @location(0) vec4f {
  let uvOut = pos.xy * frame.invOutputSize; var uv = toSrc(uvOut, P.lambda); let isz = vec2i(frame.renderSize) - 1;
  let m0 = textureLoad(maskTex, clamp(vec2i(uv * frame.renderSize), vec2i(0), isz), 0);
  // heat shimmer: refraction noise rising above fires
  if (m0.g > 0.004) { let q = vec3f(uv.x * 14.0 * P.aspect, uv.y * 14.0 + frame.time * 1.9, frame.time * 0.55) * 0.13; let h = textureSampleLevel(noise3d, sampRepeat, q, 0.0).rg - textureSampleLevel(noise3d, sampRepeat, q * 1.9 + 0.37, 0.0).gr; uv += h * vec2f(1.0, 1.5) * m0.g * P.heat; }
  let sp = uv * frame.renderSize;                       // un-jittered source position, px
  let tp = sp + frame.jitter;                           // where that content sits in this frame's jittered texture
  let ip = vec2i(floor(tp)); let J = max(length(dpdx(sp)), length(dpdy(sp)));    // source px per output px
  // 3×3: reconstruction, moments, closest depth
  var sum = vec4f(0.0); var m1 = vec3f(0.0); var m2 = vec3f(0.0); var mn = vec3f(1e9); var mx = vec3f(-1e9); var react = 0.0; var dMinSq = 1e9; var mw = 0.0;
  let mv = sat(length(textureLoad(velTex, clamp(ip, vec2i(0), isz), 0).xy * frame.outputSize) / 5.0);
  let kSharp = mix(2.4, 1.15, mv);                                     // gaussian exponent in source px²
  for (var y = -1; y <= 1; y++) { for (var x = -1; x <= 1; x++) {
    let q = clamp(ip + vec2i(x, y), vec2i(0), isz); let d = vec2f(ip + vec2i(x, y)) + 0.5 - tp; let r2 = dot(d, d);
    let t = textureLoad(colorTex, q, 0); let c = t.rgb; let w = exp(-r2 * kSharp); sum += vec4f(c * w, w); let wm = exp(-r2 * 0.9); m1 += c * wm; m2 += c * c * wm; mw += wm;   /* moments weighted by distance: the clip box then changes smoothly from one output pixel to the next (no beads on edges) */ mn = min(mn, c); mx = max(mx, c); dMinSq = min(dMinSq, r2);
    react = max(react, t.a * exp(-r2 * 0.7));
  } }
  let cq = clamp(ip, vec2i(0), isz); let nr = textureLoad(nearTex, cq, 0); let nk = u32(nr.w + 0.5); let bp = cq + vec2i(i32((nk & 15u) % 3u), i32((nk & 15u) / 3u)) - 1; let hasV = (nk & 32u) != 0u; let hasW = (nk & 64u) != 0u;
  let cur = sum.rgb / sum.a; let vm = (nk & 16u) != 0u; let cls = select(1.0, -1.0, vm);
  let vel = nr.xy; let puvS = uv - vel; let puv = toOut(puvS, P.prevLambda);
  if (P.valid < 0.5 || any(puv <= vec2f(0.0)) || any(puv >= vec2f(1.0))) { return vec4f(fromYCoCg(cur), cls * 0.35); }
  let ha = textureLoad(histTex, vec2i(puv * frame.outputSize), 0).a; var W = abs(ha);
  if (ha * cls < 0.0 && !(hasV && hasW)) { W = 0.0; }   // weapon ↔ world: never share history, except on the silhouette itself, where jitter flips the class every frame and a reset would leave a raw staircase
  let speed = length((puv - uvOut) * frame.outputSize);
  if (!vm && nr.z > 0.0) {                              // disocclusion: something nearer was here last frame
    let cp = frame.prevViewProjNJ * vec4f(worldPos((vec2f(bp) + 0.5) * frame.invRenderSize, nr.z), 1.0); let pp = vec2i(floor(puvS * frame.prevRenderSize)); let psz = vec2i(frame.prevRenderSize) - 1; var pz = 1e9; if (cp.w > 0.0) { pz = 0.0; for (var k = 0; k < 5; k++) { pz = max(pz, textureLoad(prevDepth, clamp(pp + array(vec2i(0, 0), vec2i(1, 0), vec2i(-1, 0), vec2i(0, 1), vec2i(0, -1))[k], vec2i(0), psz), 0).r); } }
    if (pz > 0.0 && pz < cp.w * 0.93 - 0.05) { W = min(W, 0.6); }   // all five neighbours were covered: really uncovered now, not a jittered edge
  }
  W *= 1.0 - 0.75 * sat(react); W = min(W, mix(P.maxW, P.maxW * 0.55, sat(speed / 24.0)));
  // variance clip in YCoCg; wide when still & converged (keeps sub-pixel detail), tight in motion
  let mu = m1 / mw; let sg = sqrt(max(m2 / mw - mu * mu, vec3f(0.0)));
  let g = mix(mix(2.0, 1.25, sat(speed * 0.35)), 1.0, sat(react)); let lo = max(mu - sg * g, mix(mn, mn - (mx - mn) * 0.1, 0.5)); let hi = min(mu + sg * g, mix(mx, mx + (mx - mn) * 0.1, 0.5));
  let h0 = toYCoCg(history(puv)); let ce = (lo + hi) * 0.5; let ex = max((hi - lo) * 0.5, vec3f(1e-4)); let v = h0 - ce; let a = abs(v / ex); let k = max(a.x, max(a.y, a.z)); let h = select(h0, ce + v / k, k > 1.0);
  if (k > 1.0) { W *= mix(1.0, 0.7, sat((k - 1.0) * 0.4)); }
  // this frame only contributes as much as its nearest sample is close to the output pixel
  let conf = max(exp(-dMinSq / max(J * J, 1e-3) * 0.55), mix(0.04, 0.42, mv));   // in motion history is short: a high floor avoids a sampling-grid pattern on edges
  let al = max(conf / (W + conf), 0.02);
  let o = mix(h, cur, al);
  return vec4f(max(fromYCoCg(o), vec3f(0.0)), cls * clamp(W + conf, 0.05, P.maxW));   // tonemapped-linear history; decoded by `resolve`
}
@group(1) @binding(8) var resTex: texture_2d<f32>;
@fragment fn resolve(@builtin(position) pos: vec4f) -> @location(0) vec4f {   // decode + mild adaptive sharpen (CAS-like) to undo the reconstruction filter
  let p = vec2i(pos.xy); let mxp = vec2i(frame.outputSize) - 1;
  let c4 = textureLoad(resTex, p, 0); let c = c4.rgb; let conv = smoothstep(1.5, 7.0, abs(c4.a));   /* sharpen only what has converged: raw samples in motion would turn into stair-steps */ let n = textureLoad(resTex, max(p - vec2i(0, 1), vec2i(0)), 0).rgb; let s = textureLoad(resTex, min(p + vec2i(0, 1), mxp), 0).rgb; let w = textureLoad(resTex, max(p - vec2i(1, 0), vec2i(0)), 0).rgb; let e = textureLoad(resTex, min(p + vec2i(1, 0), mxp), 0).rgb;
  let lo = min(c, min(min(n, s), min(w, e))); let hi = max(c, max(max(n, s), max(w, e))); let a = sqrt(clamp(min(lo, 1.0 - hi) / max(hi, vec3f(1e-4)), vec3f(0.0), vec3f(1.0)));
  let k = -a * mix(0.0, 0.2, P.sharp) * conv; let r = clamp((c + (n + s + w + e) * k) / (1.0 + 4.0 * k), lo * 0.9, hi * 1.08);
  return vec4f(itm(min(r, vec3f(0.998))), 1.0);
}
