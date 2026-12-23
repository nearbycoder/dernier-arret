#include <common>
#include <exposure_buf>
// Final pass: lens + sensor + ISP of a cheap wide body-worn camera. Input is already in lens (distorted) space, see taa.wgsl.
struct LensParams {
  damage: f32, glitch: f32, flash: f32, slowmo: f32,
  noise: f32, chroma: f32, focusBlur: f32, bodycam: f32,
  tint: vec3f, saturation: f32,
  hdr: f32, lambda: f32, aspect: f32, bloom: f32,
  halation: f32, dirt: f32, sharpen: f32, lift: f32,
  wb: vec3f, deepRed: f32,
};
@group(1) @binding(0) var<uniform> P: LensParams;
@group(1) @binding(1) var img: texture_2d<f32>;
@group(1) @binding(2) var bloomTex: texture_2d<f32>;
@group(1) @binding(3) var wideTex: texture_2d<f32>;
@group(1) @binding(4) var dirtTex: texture_2d_array<f32>;
@group(1) @binding(5) var depthTex: texture_depth_2d;
@group(1) @binding(6) var<storage, read> expo: Exposure;

@vertex fn vs(@builtin(vertex_index) i: u32) -> @builtin(position) vec4f { return vec4f(f32((i << 1u) & 2u) * 2.0 - 1.0, f32(i & 2u) * 2.0 - 1.0, 0.0, 1.0); }
fn S(uv: vec2f) -> vec3f { return textureSampleLevel(img, sampLinear, uv, 0.0).rgb; }
fn pcg3(v0: vec3u) -> vec3f { var v = v0 * 1664525u + 1013904223u; v.x += v.y * v.z; v.y += v.z * v.x; v.z += v.x * v.y; v ^= v >> vec3u(16u); v.x += v.y * v.z; v.y += v.z * v.x; v.z += v.x * v.y; return vec3f(v) / 4294967295.0; }
/** same hash, both halves of each word: two independent sets of values for the price of one */
fn pcg3x2(v0: vec3u) -> array<vec3f, 2> { var v = v0 * 1664525u + 1013904223u; v.x += v.y * v.z; v.y += v.z * v.x; v.z += v.x * v.y; v ^= v >> vec3u(16u); v.x += v.y * v.z; v.y += v.z * v.x; v.z += v.x * v.y; return array(vec3f(v >> vec3u(16u)) / 65535.0, vec3f(v & vec3u(65535u)) / 65535.0); }

// AgX (Sobotka), polynomial fit by B. Wrensch
fn agx(c0: vec3f) -> vec3f {
  let m = mat3x3f(vec3f(0.842479062253094, 0.0423282422610123, 0.0423756549057051), vec3f(0.0784335999999992, 0.878468636469772, 0.0784336), vec3f(0.0792237451477643, 0.0791661274605434, 0.879142973793104));
  var v = clamp(log2(max(m * c0, vec3f(1e-10))), vec3f(-12.47393), vec3f(4.026069)); v = (v + 12.47393) / 16.5;
  let x2 = v * v; let x4 = x2 * x2; return 15.5 * x4 * x2 - 40.14 * x4 * v + 31.96 * x4 - 6.868 * x2 * v + 0.4298 * x2 + 0.1191 * v - 0.00232;
}
fn agxEnd(v: vec3f) -> vec3f { return mat3x3f(vec3f(1.19687900512017, -0.0528968517574562, -0.0529716355144438), vec3f(-0.0980208811401368, 1.15190312990417, -0.0980434501171241), vec3f(-0.0990297440797205, -0.0989611768448433, 1.15107367264116)) * v; }   // display-encoded (≈2.2)

struct Drop { off: vec2f, a: f32, spec: f32, thick: f32 };
/** drops on the front glass, centimetres from the sensor: always out of focus, so soft round discs, mostly towards the rim. `amount` reveals more of them */
fn lensDrops(uv: vec2f, amount: f32) -> Drop {
  var o: Drop; let p0 = vec2f(uv.x * P.aspect, uv.y); let wob = (textureSampleLevel(noise3d, sampRepeat, vec3f(p0 * 0.9, 0.37), 0.0).rg - 0.5) * 0.10;
  for (var k = 0; k < 3; k++) {
    let sc = array(2.3, 5.5, 13.0)[k]; let p = (p0 + wob * (1.0 - 0.28 * f32(k))) * sc + vec2f(f32(k) * 3.7, f32(k) * 1.9); let c = floor(p); let h = hash22(c + 11.3 * f32(k)); let h2 = hash22(c + 57.1);
    let e2 = (c + 0.5 - vec2f(f32(k) * 3.7, f32(k) * 1.9)) / sc / vec2f(P.aspect, 1.0) - 0.5; let edge = sat(dot(e2, e2) * 3.2); let rev = amount * (0.03 + 0.62 * edge); if (h2.x > rev) { continue; }
    let r0 = mix(0.10, 0.34, h2.y * h2.y) * smoothstep(0.0, 0.10, rev - h2.x); let q = p - c - 0.5 - (h - 0.5) * (1.0 - 2.0 * r0) * 0.9;
    let tail = select(1.0, 0.42 + 0.3 * h.x, q.y < 0.0 && h.y > 0.6);           // some have started to run: tapered upwards
    let r = length(q * vec2f(1.0 + (1.0 - tail) * sat(-q.y / r0) * 0.9, tail)) / max(r0, 1e-3); if (r >= 1.0) { continue; }
    let e = smoothstep(1.0, 0.45 + 0.12 * f32(k), r); let hgt = sqrt(1.0 - r * r); o.off += -q / sc * vec2f(1.0 / P.aspect, 1.0) * r * r * 0.9 * e; o.a = 1.0 - (1.0 - o.a) * (1.0 - e); o.thick = max(o.thick, hgt * e * (0.55 + 0.45 * h.x)); o.spec += e * smoothstep(0.55, 0.0, length(q / r0 - vec2f(-0.25, -0.35))) * 0.22;
  }
  return o;
}

fn develop(c0: vec3f, uv: vec2f, r2: f32, px: vec2u) -> vec3f {
  var c = c0;
  // sensor: photon shot noise + read noise, scaled by the gain the AE loop had to apply. Chroma noise is blotchier (demosaic + NR)
  let t = frame.frameIndex; let h0 = pcg3x2(vec3u(px, t)); let n1 = (h0[0] + h0[1] - 1.0) * 2.45;   // ≈ N(0,1)
  // coarser grain from the same per-pixel white noise: 2×2 box (≈2 px) and variance-normalised blobs (≈3 px) on a cell grid that jumps every frame. No noise texture, so no tile or lattice can show
  let s2 = vec3u(t, 77u, 3u); let n2 = (h0[0] + pcg3(vec3u(px + vec2u(1u, 0u), t)) + pcg3(vec3u(px + vec2u(0u, 1u), t)) + pcg3(vec3u(px + 1u, t)) - 2.0) * 1.73;
  let cp = (vec2f(px) + pcg3(s2).xy * 64.0) / 3.1; let ci = vec2u(floor(cp)); let cf = smoothstep(vec2f(0.0), vec2f(1.0), fract(cp)); let w4 = vec4f((1.0 - cf.x) * (1.0 - cf.y), cf.x * (1.0 - cf.y), (1.0 - cf.x) * cf.y, cf.x * cf.y); let tc = t + 0x5bd1u;
  let n3 = ((pcg3(vec3u(ci, tc)) - 0.5) * w4.x + (pcg3(vec3u(ci + vec2u(1u, 0u), tc)) - 0.5) * w4.y + (pcg3(vec3u(ci + vec2u(0u, 1u), tc)) - 0.5) * w4.z + (pcg3(vec3u(ci + 1u, tc)) - 0.5) * w4.w) * 3.46 / length(w4);
  let l = luma(c); let iso = P.noise * (0.24 + 0.82 * expo.gain); let sig = sqrt(l * 0.0016 + 0.0000035) * iso;
  let lum = (n1.x * 0.62 + n2.x * 0.55) * sig; let chr = (n2.yzx * vec3f(1.0, 0.45, 1.25) * 0.62 + n3.zxy * vec3f(1.1, 0.35, 1.3) * 0.5 + n1.yzx * 0.25) * sig * 0.85;
  c += lum + chr;
  c = max(c, vec3f(0.0));
  // camera white balance (tungsten/cream station → near neutral), then: strongly saturated reds stay deep instead of bleaching to pink in AgX
  c *= P.wb; let rk = smoothstep(0.80, 0.97, (c.r - max(c.g, c.b)) / max(c.r, 1e-5)) * P.deepRed * (1.0 - 0.75 * smoothstep(0.5, 3.0, c.r)); /* bright saturated cloth must roll off to pale, or its folds vanish in flat neon */ c = mix(c, c / (1.0 + c.r * 1.6), rk);
  var v = agx(c);
  // ISP look: shadows lifted a touch & drained towards teal-green, highlights warm-neutral and clipping early
  let g0 = dot(v, vec3f(0.2126, 0.7152, 0.0722)); let sh = 1.0 - smoothstep(0.02, 0.52, g0); let bc = P.bodycam;
  v = pow(max(v, vec3f(0.0)), vec3f(1.16)) * 1.03;
  let g = dot(v, vec3f(0.2126, 0.7152, 0.0722)); let sat0 = (mix(1.30, 0.82, sh) - 0.42 * P.damage * P.damage - 0.35 * P.slowmo) * P.saturation; v = mix(vec3f(g), v, sat0);
  v = agxEnd(v); v = vec3f(v.r, v.gb * (1.0 - 0.62 * rk));
  v = mix(v, v * mix(vec3f(0.995, 1.0, 0.975), vec3f(0.915, 1.01, 0.985), sh) + vec3f(-0.004, 0.006, 0.005) * sh, bc);
  let warm = sat((v.r - v.b) * 1.6) * sat((v.g - v.b) * 3.0); v.g -= warm * 0.055 * bc * v.g;   /* AgX drifts oranges to mustard; real sensors keep firelight orange */
  v += P.lift * bc * vec3f(0.80, 1.06, 1.0) * (1.0 - v);
  v = select(v, 1.0 - (1.0 - v) * (1.0 - v) * 0.0 - (1.0 - v) * 0.93, v > vec3f(2.0));
  v = mix(v, v * vec3f(0.86, 1.0, 1.10), P.slowmo * 0.6);
  return v * P.tint;
}
fn srgbDec(c: vec3f) -> vec3f { return select(pow((c + 0.055) / 1.055, vec3f(2.4)), c / 12.92, c <= vec3f(0.04045)); }
fn srgbEnc(c: vec3f) -> vec3f { return select(1.055 * pow(max(c, vec3f(0.0)), vec3f(1.0 / 2.4)) - 0.055, c * 12.92, c <= vec3f(0.0031308)); }

@fragment fn fs(@builtin(position) pos: vec4f) -> @location(0) vec4f {
  let px = vec2u(pos.xy); var uv = pos.xy * frame.invOutputSize; let n = uv * 2.0 - 1.0; let r2 = (n.x * n.x * P.aspect * P.aspect + n.y * n.y) / (P.aspect * P.aspect + 1.0); let ipx = frame.invOutputSize;
  // ── digital corruption (only with glitch) ──
  var gl = 0.0; var mosaic = 0.0;
  if (P.glitch > 0.001) {
    let tt = floor(frame.realTime * 24.0); let mb = floor(pos.xy / 16.0); let row = floor(mb.y / (1.0 + floor(hash11(tt) * 5.0))); let hr = hash21(vec2f(row, tt));
    if (hr < P.glitch * 0.40) { uv.x += (hash21(vec2f(row, tt + 9.0)) - 0.5) * 0.16 * P.glitch; gl = 1.0; }
    let hb = hash21(floor(mb / vec2f(3.0, 2.0)) + tt * 1.7); if (hb < P.glitch * P.glitch * 0.55) { uv += (hash22(floor(mb / vec2f(3.0, 2.0)) + tt) - 0.5) * 0.09 * P.glitch; mosaic = 1.0; }
    let bs = mix(4.0, 16.0, step(0.5, hash21(mb + tt))); if (mosaic > 0.5 || hash21(mb * 1.3 + tt) < P.glitch * 0.45) { uv = mix(uv, (floor(uv * frame.outputSize / bs) + 0.5) * bs * ipx, 0.86); mosaic = max(mosaic, 0.5); }
  }
  // ── blood / water on the glass ──
  var dr: Drop; let wet = smoothstep(0.45, 1.0, P.damage); if (wet > 0.0) { dr = lensDrops(uv, wet); uv += dr.off; }
  // ── lateral CA + soft corners ──
  let ca = (P.chroma * (0.0011 * r2 + 0.0009 * r2 * r2) + P.glitch * 0.004 * gl + P.slowmo * 0.0016 * r2 + P.damage * 0.0012 * r2) * n;
  var c: vec3f; var blurL = 0.0; let soft = smoothstep(0.55, 1.25, r2) * 0.6 * P.bodycam;
  let c0 = S(uv);
  if (P.focusBlur > 0.004) {
    let un = n * ((1.0 - P.lambda) / (1.0 - P.lambda * r2)) * 0.5 + 0.5; let z = linearZ(textureLoad(depthTex, vec2i(clamp(un, vec2f(0.0), vec2f(0.999)) * frame.renderSize), 0));
    let coc = P.focusBlur * mix(3.0, 17.0, sat(abs(1.0 / z - 1.0 / 7.0) * 4.0)) * frame.outputSize.y / 1000.0; var s = vec4f(c0, 1.0); let ph = blueNoise(px).x * 6.28;
    for (var i = 0; i < 22; i++) { let q = S(uv + vogel(f32(i), 22.0, ph) * coc * ipx); let w = 1.0 + min(luma(q) * expo.value, 6.0); s += vec4f(q * w, w); }
    c = s.rgb / s.w;
  } else {
    c = vec3f(S(uv + ca).r, c0.g, S(uv - ca).b); let o = ipx * (1.4 + 0.5 * soft);   /* radius 1.4 px: lifts real detail, not the pixel grid (a 0.75 px tap peaks exactly at Nyquist) */
    let b = (S(uv + vec2f(o.x, 0.0)) + S(uv - vec2f(o.x, 0.0)) + S(uv + vec2f(0.0, o.y)) + S(uv - vec2f(0.0, o.y))) * 0.25;
    // corners: field curvature softness.  elsewhere: the ISP's over-eager unsharp mask (halos on hard edges), done on luma in a compressed domain
    let cs = c * expo.value; let bs = b * expo.value; let lc = luma(cs); let lb = luma(bs); let d = lc / (1.0 + lc) - lb / (1.0 + lb); let amt = P.sharpen * (1.0 - soft) * smoothstep(0.0, 0.012, abs(d)) * mix(0.55, 1.0, P.bodycam);
    let nl = clamp(lc / (1.0 + lc) + clamp(d * amt * 0.7, -0.016, 0.03)   /* undershoot capped harder: dark outlines read as a game */, 0.0, 0.995); c *= clamp((nl / (1.0 - nl)) / max(lc, 1e-4), 0.45, 1.8); c = mix(c, b + (c0 - b) * 0.25, soft * 0.75);
  }
  // ── glare ──
  let bl = textureSampleLevel(bloomTex, sampLinear, uv, 0.0).rgb; let wd = textureSampleLevel(wideTex, sampLinear, uv, 0.0).rgb; let dt = textureSampleLevel(dirtTex, sampLinear, uv * vec2f(1.0, 1.0 / P.aspect) * 1.4, 0, 0.0).rg;
  c = mix(c, bl, P.bloom); c += max(wd - c * 0.5, vec3f(0.0)) * vec3f(1.0, 0.34, 0.14) * P.halation;
  c += wd * (dt.r * 0.6 + dt.g * 1.6) * P.dirt * vec3f(1.0, 0.97, 0.9);
  if (wet > 0.0) { let ab = exp(-vec3f(1.5, 8.0, 9.0) * (0.06 + 0.60 * dr.thick)); c = mix(c, c * ab + wd * vec3f(0.05, 0.004, 0.003) * dr.thick + wd * dr.spec * 0.35, dr.a * 0.96); }
  c *= expo.value;
  // ── vignette: cos⁴-ish of the lens + damage tunnel ──
  let vg = 1.0 / sq(1.0 + 0.62 * r2 * P.bodycam + 0.16 * r2 * r2 * P.bodycam); c *= vg;
  let pulse = 0.85 + 0.15 * sin(frame.realTime * 6.5); let dv = smoothstep(0.12, 1.05, r2 + (textureSampleLevel(noise3d, sampLinear, vec3f(uv * 1.7, frame.realTime * 0.05), 0.0).r - 0.5) * 0.35) * P.damage * pulse; c = mix(c, vec3f(luma(c)) * vec3f(0.55, 0.035, 0.02) + vec3f(0.012, 0.0004, 0.0002), dv * 0.82);
  c = mix(c, c * 2.2 + vec3f(9.0, 8.3, 7.0) * (0.45 + 0.55 * sat(1.0 - r2)), sq(sat(P.flash)));   /* whole sensor clips to warm white, then recovers */ c *= 1.0 - 0.10 * P.slowmo;
  var v = develop(c, uv, r2, px);
  if (P.glitch > 0.001) { let sl = 0.5 + 0.5 * sin(pos.y * 1.6); v = mix(v, v * (0.86 + 0.14 * sl), P.glitch); let q = mix(255.0, 14.0, P.glitch * max(mosaic, 0.35)); let y = luma(v); v = mix(v, vec3f(y) + floor((v - y) * q * 0.5 + 0.5) / (q * 0.5), P.glitch); v += gl * P.glitch * (hash21(vec2f(pos.y, frame.realTime)) - 0.5) * 0.12; }
  let td = vec3u(px, frame.frameIndex + 977u); let h = pcg3x2(td); let tri = (h[0] + h[1] - 1.0) / 255.0;
  if (P.hdr > 0.5) {      // extended sRGB: identical to SDR up to ~80 %, then real headroom for lamps, fire & flashes
    let lin = srgbDec(sat3(v)); let hi = max(c - vec3f(1.4), vec3f(0.0)); let e = hi / (1.0 + hi * 0.16); let o = lin + e * 0.55 * smoothstep(0.7, 1.0, max3(v));
    let p3 = mat3x3f(vec3f(0.822462, 0.033194, 0.017083), vec3f(0.177538, 0.966806, 0.072397), vec3f(0.0, 0.0, 0.910520)) * o;   // the HDR canvas is display-p3
    return vec4f(srgbEnc(p3) + tri * 0.25, 1.0); }
  return vec4f(sat3(v + tri), 1.0);
}
fn sat3(c: vec3f) -> vec3f { return clamp(c, vec3f(0.0), vec3f(1.0)); }
