#include <common>
@group(1) @binding(0) var tLinZ: texture_2d<f32>;
@group(1) @binding(1) var tNorm: texture_2d<f32>;
@group(1) @binding(2) var tOrm: texture_2d<f32>;
@group(1) @binding(3) var tVel: texture_2d<f32>;
@group(1) @binding(4) var tPrev: texture_2d<f32>;    // last frame lit, mips
@group(1) @binding(5) var tIn: texture_2d<f32>;
@group(1) @binding(6) var tHist: texture_2d<f32>;
@group(1) @binding(7) var tAux: texture_2d<f32>;      // hit distance, roughness, z
@group(1) @binding(8) var dst: texture_storage_2d<rgba16float, write>;
@group(1) @binding(9) var dstAux: texture_storage_2d<rgba16float, write>;
fn vndf(V: vec3f, a: f32, u: vec2f) -> vec3f { // spherical-cap VNDF, tangent space
  let vs = normalize(vec3f(V.xy * a, V.z)); let phi = 2.0 * PI * u.x; let z = (1.0 - u.y) * (1.0 + vs.z) - vs.z; let st = sqrt(sat(1.0 - z * z)); let h = vec3f(st * cos(phi), st * sin(phi), z) + vs; return normalize(vec3f(h.xy * a, max(h.z, 1e-4))); }
@compute @workgroup_size(8, 8) fn trace(@builtin(global_invocation_id) id: vec3u) {
  let hs = frame.renderSize * 0.5; if (any(vec2f(id.xy) >= hs)) { return; } let f = (frame.frameIndex >> u32(frame.fast)) & 3u; let full = min(id.xy * 2u + vec2u(f & 1u, (f >> 1u) ^ (f & 1u)), vec2u(frame.renderSize) - 1u);
  let z = textureLoad(tLinZ, full, 0).x; let orm = textureLoad(tOrm, full, 0); let rough = orm.y; textureStore(dstAux, id.xy, vec4f(0.0, rough, z, 0.0));
  let cut = select(select(0.45, 0.54, frame.quality >= 2u), 0.62, frame.quality >= 3u); if (z > 150.0 || rough > cut) { textureStore(dst, id.xy, vec4f(0.0)); return; }
  let uv = (vec2f(full) + 0.5) * frame.invRenderSize; let P = viewPos(uv, z); let V = normalize(-P); let N = normalize((frame.view * vec4f(textureLoad(tNorm, full, 0).xyz, 0.0)).xyz); let bn = blueNoise(id.xy);
  let a = rough * rough; let B = basis(N); let vt = V * B; let H = B * vndf(vt, a, vec2f(bn.x, bn.y * 0.86)); let R = reflect(-V, H); if (dot(R, N) <= 0.0) { textureStore(dst, id.xy, vec4f(0.0)); return; }
  // clip the ray to the near plane and march in screen space (perspective-correct 1/z)
  var len = 14.0; if (R.z > 0.0) { len = min(len, (-frame.near * 1.5 - P.z) / R.z); } let O = P + N * (0.004 + z * 0.002); let E = O + R * len; let u0 = viewToUv(O); let u1 = viewToUv(E); let iz0 = 1.0 / -O.z; let iz1 = 1.0 / -E.z;
  let dpx = (u1 - u0) * frame.renderSize; let L = max(length(dpx), 1.0); // clip to the screen
  var tmax = 1.0; let du = u1 - u0; if (du.x > 0.0) { tmax = min(tmax, (1.0 - u0.x) / du.x); } else if (du.x < 0.0) { tmax = min(tmax, -u0.x / du.x); } if (du.y > 0.0) { tmax = min(tmax, (1.0 - u0.y) / du.y); } else if (du.y < 0.0) { tmax = min(tmax, -u0.y / du.y); }
  let steps = select(18, select(24, 40, frame.quality >= 3u), frame.quality >= 1u); var tp = 0.0; var hit = -1.0; var pz = -O.z;
  for (var i = 0; i < steps; i++) { let s = (f32(i) + bn.z) / f32(steps); let t = tmax * s * mix(s, 1.0, 0.35) + min(1.5 / L, 0.05); if (t > tmax) { break; } let q = u0 + du * t; let rz = 1.0 / mix(iz0, iz1, t); let lod = select(0, 1, f32(i) > f32(steps) * 0.4); let ms = frame.renderSize / f32(1 << u32(lod)); let sz = textureLoad(tLinZ, vec2i(q * ms), lod).x;
    let thick = 0.10 + 0.03 * rz + abs(rz - pz) * 1.3; if (rz > sz + 0.005 * rz && rz - sz < thick) { hit = t; break; } tp = t; pz = rz; }
  if (hit < 0.0) { textureStore(dst, id.xy, vec4f(0.0)); return; }
  var lo = tp; var hi = hit; for (var i = 0; i < 5; i++) { let t = (lo + hi) * 0.5; let q = u0 + du * t; let sz = textureLoad(tLinZ, vec2i(q * frame.renderSize), 0).x; if (1.0 / mix(iz0, iz1, t) > sz) { hi = t; } else { lo = t; } }
  let q = u0 + du * hi; let sz = textureLoad(tLinZ, vec2i(q * frame.renderSize), 0).x; let rz = 1.0 / mix(iz0, iz1, hi); let HP = viewPos(q, sz); let dist = length(HP - P);
  let hn = normalize((frame.view * vec4f(textureLoad(tNorm, vec2i(q * frame.renderSize), 0).xyz, 0.0)).xyz); var conf = sat(1.0 - (rz - sz - 0.05) / (0.12 + 0.05 * rz)) * smoothstep(0.35, -0.05, dot(hn, R));
  let e = smoothstep(vec2f(0.0), vec2f(0.07), q) * smoothstep(vec2f(0.0), vec2f(0.07), 1.0 - q); conf *= e.x * e.y * (1.0 - smoothstep(cut - 0.15, cut, rough));
  let pv = q - textureLoad(tVel, vec2i(q * frame.renderSize), 0).xy; if (any(pv < vec2f(0.0)) || any(pv > vec2f(1.0))) { conf = 0.0; }
  let cone = a * dist / max(sz, 0.1) * frame.renderSize.y * 0.35; let c = textureSampleLevel(tPrev, sampLinear, histUv(pv), clamp(log2(max(cone, 1.0)) - 1.0, 0.0, 3.0)).rgb;
  textureStore(dst, id.xy, vec4f(min(c, vec3f(60.0)), 1.0) * conf); textureStore(dstAux, id.xy, vec4f(dist, rough, z, 0.0));
}
@compute @workgroup_size(8, 8) fn filt(@builtin(global_invocation_id) id: vec3u) {
  let hs = vec2i(frame.renderSize * 0.5); if (any(vec2i(id.xy) >= hs)) { return; } let ax = textureLoad(tAux, id.xy, 0); let c = textureLoad(tIn, id.xy, 0); if (ax.y > select(0.56, 0.65, frame.quality >= 3u)) { textureStore(dst, id.xy, vec4f(0.0)); return; }
  let uv = (vec2f(id.xy) + 0.5) / vec2f(hs); let full = vec2i(uv * frame.renderSize); let N = normalize(textureLoad(tNorm, full, 0).xyz); let bn = blueNoise(id.xy).w * 6.283;
  let rad = 1.2 + 9.0 * sat(ax.y * 2.2) * sat(ax.x * 0.8 + 0.25); var sum = c; var w = 1.0; var m1 = c; var m2 = c * c; var hd = ax.x * c.a; var hw = c.a; let kl = 1.0 / (1.0 + luma(c.rgb)); sum *= kl; w *= kl;
  for (var i = 0; i < 10; i++) { let o = vogel(f32(i), 10.0, bn) * rad; let p = clamp(vec2i(id.xy) + vec2i(round(o)), vec2i(0), hs - 1); let q = textureLoad(tIn, p, 0); let qa = textureLoad(tAux, p, 0); let qn = normalize(textureLoad(tNorm, min(p * 2, vec2i(frame.renderSize) - 1), 0).xyz);
    var k = exp(-abs(qa.z - ax.z) / (0.03 * ax.z + 0.02)) * pow(sat(dot(N, qn)), 24.0) * exp(-abs(qa.y - ax.y) * 14.0); m1 += q * k; m2 += q * q * k; let kk = k / (1.0 + luma(q.rgb)); sum += q * kk; w += kk; hd += qa.x * q.a * k; hw += q.a * k; m1.w += 0.0; }
  let cur = sum / max(w, 1e-5); let hitD = hd / max(hw, 1e-4);
  // reproject through the virtual image for mirrors, through the surface for rough
  let ray = worldRay(uv); let P = frame.camPos + ray * ax.z; let vdir = normalize(ray); let vp = P + vdir * hitD * (1.0 - sat(ax.y * 2.5)); let v = textureLoad(tVel, full, 0).xy; var pu = prevUv(vp); if (hw < 0.02 || ax.y > 0.4) { pu = uv - v; } pu += (pu - uv) * frame.fast;   /* fast displays: every 2nd frame only, so the history is two frames old */
  var o = cur; if (all(pu >= vec2f(0.0)) && all(pu <= vec2f(1.0))) { var mn = cur; var mx = cur; for (var y = -1; y <= 1; y++) { for (var x = -1; x <= 1; x++) { let q = textureLoad(tIn, clamp(vec2i(id.xy) + vec2i(x, y) * 2, vec2i(0), hs - 1), 0); mn = min(mn, q); mx = max(mx, q); } }
    let h = textureSampleLevel(tHist, sampLinear, histUv(pu), 0.0); let hc = clamp(h, mn, mx); let mv = length(v * frame.renderSize); o = mix(hc, cur, clamp(0.10 + mv * 0.004, 0.10, 0.4)); }
  textureStore(dst, id.xy, max(o, vec4f(0.0)));
}
