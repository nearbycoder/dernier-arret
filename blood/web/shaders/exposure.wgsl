#include <common>
#include <exposure_buf>
struct EP { dt: f32, bias: f32, reset: f32, up: f32, down: f32, minE: f32, maxE: f32, key: f32 };
@group(1) @binding(0) var<uniform> E: EP;
@group(1) @binding(1) var tex: texture_2d<f32>;
@group(1) @binding(2) var<storage, read_write> hist: array<atomic<u32>, 128>;
@group(1) @binding(3) var<storage, read_write> ex: Exposure;
const LO = -13.0; const HI = 8.0;
@compute @workgroup_size(8, 8) fn build(@builtin(global_invocation_id) id: vec3u) {
  let p = vec2f(id.xy * 6u + (frame.frameIndex * vec2u(5u, 3u)) % 6u); if (any(p >= frame.outputSize)) { return; }
  let l = max(luma(textureLoad(tex, vec2u(p), 0).rgb), 1e-6); let q = (p * frame.invOutputSize - vec2f(0.5, 0.46)) * vec2f(1.5, 1.7);
  let w = 0.25 + exp(-dot(q, q) * 2.2);                 // centre-weighted metering
  atomicAdd(&hist[u32(clamp((log2(l) - LO) / (HI - LO), 0.0, 0.9999) * 128.0)], u32(w * 64.0));
}
@compute @workgroup_size(1) fn resolve() {
  var h: array<f32, 128>; var tot = 0.0; for (var i = 0u; i < 128u; i++) { h[i] = f32(atomicExchange(&hist[i], 0u)); tot += h[i]; }
  var a = tot * 0.35; var b = tot * 0.965; var s = 0.0; var n = 0.0;       // drop the black bulk and the lamp cores
  for (var i = 0u; i < 128u; i++) { let t = min(h[i], a); var v = h[i] - t; a -= t; b -= t; v = min(v, max(b, 0.0)); b -= v; s += v * (LO + (f32(i) + 0.5) / 128.0 * (HI - LO)); n += v; }
  let avg = s / max(n, 1.0);
  var c = 0.0; var hi = HI; for (var i = 127; i >= 0; i--) { c += h[i]; if (c > tot * 0.045) { hi = LO + (f32(i) + 0.5) / 128.0 * (HI - LO); break; } }   // level that the brightest 4.5 % (centre-weighted) exceed
  var c2 = 0.0; var big = HI; for (var i = 127; i >= 0; i--) { c2 += h[i]; if (c2 > tot * 0.12) { big = LO + (f32(i) + 0.5) / 128.0 * (HI - LO); break; } }      // same for 12 %: a body filling the beam at arm's length
  // darkness bias: exposure only follows ~54 % of the way down, so dark places stay dark but readable
  var tgt = log2(E.key) - (avg + 2.5) * 0.54;
  tgt -= clamp(max((hi + tgt - 1.7) * 0.7, (big + tgt - 0.3) * 0.8), 0.0, 1.9);         // highlight priority: a torch-lit body at 2–4 m must not clip; costs the surroundings at most 1.9 EV
  tgt = clamp(tgt, log2(E.minE), log2(E.maxE)) + E.bias;
  ex.prev = ex.value; ex.avgLuma = exp2(avg); ex.target_ = tgt;
  if (E.reset > 0.5 || ex.frames < 3.0) { ex.ev = tgt; ex.vel = 0.0; }
  else {                                                // damped spring = the small lag & settle of a camera's AE loop. Closing is faster than opening
    let w = select(E.up, E.down, tgt < ex.ev); var err = tgt - ex.ev; if (abs(err) < 0.06) { err = 0.0; }
    let dt = min(E.dt, 0.05); let acc = err * w * w - ex.vel * 2.0 * 0.86 * w; ex.vel += acc * dt; ex.ev += ex.vel * dt; }
  ex.value = exp2(ex.ev); ex.gain = sat((ex.ev + 1.0) / 6.0); ex.frames += 1.0;
}
