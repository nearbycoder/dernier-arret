#include <common>
@group(1) @binding(0) var tLinZ: texture_2d<f32>;
@group(1) @binding(1) var tNorm: texture_2d<f32>;
@group(1) @binding(2) var tVel: texture_2d<f32>;
@group(1) @binding(3) var tIn: texture_2d<f32>;
@group(1) @binding(4) var tHist: texture_2d<f32>;
@group(1) @binding(5) var dst: texture_storage_2d<rgba16float, write>;
fn acosf(x: f32) -> f32 { let a = abs(x); let r = (-0.156583 * a + 1.5707963) * sqrt(max(1.0 - a, 0.0)); return select(PI - r, r, x >= 0.0); }
@compute @workgroup_size(8, 8) fn gtao(@builtin(global_invocation_id) id: vec3u) {
  let hs = frame.renderSize * 0.5; if (any(vec2f(id.xy) >= hs)) { return; } let uv = (vec2f(id.xy) + 0.5) / hs; let full = vec2u(uv * frame.renderSize);
  let z = textureLoad(tLinZ, id.xy, 1).x; if (z > 200.0) { textureStore(dst, id.xy, vec4f(1.0, z, 0.0, 0.0)); return; }
  let P = viewPos(uv, z * 0.998); let V = normalize(-P); let Nw = normalize(textureLoad(tNorm, full, 0).xyz); let N = (frame.view * vec4f(Nw, 0.0)).xyz; let bn = blueNoise(id.xy);
  let R = 0.85; let slices = select(1, 2, frame.quality >= 1u); let steps = select(4, select(5, 6, frame.quality >= 3u), frame.quality >= 2u); let rpx = min(R / (z * frame.projInfo.y * 2.0), 0.35); let asp = vec2f(frame.renderSize.y / frame.renderSize.x, 1.0);
  var vis = 0.0;
  for (var s = 0; s < slices; s++) {
    let phi = (f32(s) + bn.x) * PI / f32(slices); let dir = vec2f(cos(phi), sin(phi)); let dv = vec3f(dir.x, -dir.y, 0.0); // uv y is down
    let ortho = dv - V * dot(dv, V); let ax = normalize(cross(dv, V)); let pn = N - ax * dot(N, ax); let ln = length(pn); let sg = sign(dot(ortho, pn)); let cn = clamp(dot(pn, V) / max(ln, 1e-4), 0.0, 1.0); let n = sg * acosf(cn);
    var h = vec2f(-1.0);
    for (var k = 0; k < 2; k++) { let sd = select(-1.0, 1.0, k == 0); var hc = cos(n + sd * PI * 0.5);
      for (var j = 0; j < steps; j++) { let t = (f32(j) + bn.y) / f32(steps); let o = dir * asp * sd * (t * t * rpx + 1.5 / hs.y); let q = uv + o; if (any(q < vec2f(0.0)) || any(q > vec2f(1.0))) { break; }
        let lod = clamp(i32(log2(length(o * hs)) - 2.0), 0, 3) + 1; let ms = vec2i(frame.renderSize) >> vec2u(u32(lod)); let sz = textureLoad(tLinZ, clamp(vec2i(q * vec2f(ms)), vec2i(0), ms - 1), lod).x; let S = viewPos(q, sz) - P; let l = length(S); let c = dot(S / max(l, 1e-4), V);
        let f = sat(1.6 - l / R * 1.6); hc = max(hc, mix(cos(n + sd * PI * 0.5), c, f)); }
      if (k == 0) { h.x = hc; } else { h.y = hc; } }
    let h0 = -acosf(h.y); let h1 = acosf(h.x); let a0 = n + max(h0 - n, -PI * 0.5); let a1 = n + min(h1 - n, PI * 0.5);
    vis += ln * 0.25 * ((cn + 2.0 * a0 * sin(n) - cos(2.0 * a0 - n)) + (cn + 2.0 * a1 * sin(n) - cos(2.0 * a1 - n)));
  }
  vis = clamp(vis / f32(slices), 0.03, 1.0); textureStore(dst, id.xy, vec4f(vis, z, 0.0, 0.0));
}
@compute @workgroup_size(8, 8) fn filt(@builtin(global_invocation_id) id: vec3u) {
  let hs = vec2i(frame.renderSize * 0.5); if (any(vec2i(id.xy) >= hs)) { return; } let c = textureLoad(tIn, id.xy, 0); var sum = c.x * 1.0; var w = 1.0; var mn = c.x; var mx = c.x;
  for (var y = -2; y <= 2; y++) { for (var x = -2; x <= 2; x++) { if (x == 0 && y == 0) { continue; } let q = textureLoad(tIn, clamp(vec2i(id.xy) + vec2i(x, y), vec2i(0), hs - 1), 0); let k = exp(-abs(q.y - c.y) / (0.012 * c.y + 0.004)) * exp(-f32(x * x + y * y) * 0.18); sum += q.x * k; w += k; if (k > 0.2) { mn = min(mn, q.x); mx = max(mx, q.x); } } }
  let cur = sum / w; let uv = (vec2f(id.xy) + 0.5) / vec2f(hs); let v = textureLoad(tVel, vec2u(uv * frame.renderSize), 0).xy; let pu = uv - v * (1.0 + frame.fast); /* fast displays: this pass runs every 2nd frame, its history is two frames old */ var a = 1.0; var h = cur;
  if (all(pu >= vec2f(0.0)) && all(pu <= vec2f(1.0))) { let q = textureSampleLevel(tHist, sampLinear, histUv(pu), 0.0); if (abs(q.y - c.y) < 0.06 * c.y + 0.05) { h = clamp(q.x, cur - (cur - mn) * 0.6 - 0.02, cur + (mx - cur) * 0.6 + 0.02); a = 0.12; } }
  textureStore(dst, id.xy, vec4f(mix(h, cur, a), c.y, 0.0, 0.0));
}
