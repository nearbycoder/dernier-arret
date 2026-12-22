/** rain/drip ring field: returns normal xz perturbation. Cells of ~0.35 m, each with its own drop timing. */
fn ringLayer(p: vec2f, t: f32, cell: f32, rate: f32) -> vec2f {
  let q = p / cell; let c0 = floor(q); var o = vec2f(0.0);
  for (var j = -1; j <= 1; j++) { for (var i = -1; i <= 1; i++) {
    let c = c0 + vec2f(f32(i), f32(j)); let h = hash22(c + cell * 17.0); let ph = t * rate * (0.6 + 0.8 * h.x) + h.y * 7.0; let k = floor(ph); let f = fract(ph); let o2 = hash22(c * 1.7 + k * 3.1);
    let d = (q - (c + 0.15 + 0.7 * o2)) * cell; let r = length(d); let R = f * cell * 1.05; let w = 0.012 + 0.02 * f; let x = (r - R) / w;
    o += d / max(r, 1e-4) * sin(x * 3.2) * exp(-x * x) * (1.0 - f) * (1.0 - f);
  } }
  return o;
}
/** rain intensity 0..1 at a world position (frame.wetness scales it; engine sets rain centres through rainAt) */
fn rippleN(P: vec3f, t: f32) -> vec2f {
  let slow = textureSampleLevel(noise3d, sampRepeat, vec3f(P.x * 0.9 + t * 0.03, t * 0.05, P.z * 0.9), 0.0).xw - textureSampleLevel(noise3d, sampRepeat, vec3f(P.x * 0.9 + 0.13 + t * 0.03, t * 0.05 + 0.4, P.z * 0.9), 0.0).xw;
  var o = slow * 0.018; let rain = rainAt(P);
  if (rain > 0.01) { o += (ringLayer(P.xz, t, 0.22, 1.5) + ringLayer(P.xz + 5.3, t, 0.31, 1.9)) * 0.30 * rain; }
  o += ringLayer(P.xz + 11.7, t, 1.3, 0.33) * 0.16 * frame.wetness; return o;
}
fn rainAt(P: vec3f) -> f32 { return frame.rain.w * (1.0 - smoothstep(frame.rainR * 0.5, frame.rainR, length(P.xz - frame.rain.xz))); }
