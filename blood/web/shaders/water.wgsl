#include <brdf>
#include <ripples>
struct W { rect: vec4f, y: vec4f };
@group(1) @binding(0) var<storage, read> waters: array<W>;
@group(1) @binding(1) var tLit: texture_2d<f32>;
@group(1) @binding(2) var tLinZ: texture_2d<f32>;
struct V { @builtin(position) clip: vec4f, @location(0) wp: vec3f };
@vertex fn vs(@builtin(vertex_index) i: u32, @builtin(instance_index) k: u32) -> V { let w = waters[k]; let c = array<vec2f, 6>(vec2f(0.0, 0.0), vec2f(0.0, 1.0), vec2f(1.0, 0.0), vec2f(1.0, 0.0), vec2f(0.0, 1.0), vec2f(1.0, 1.0))[i]; var o: V; o.wp = vec3f(mix(w.rect.x, w.rect.z, c.x), w.y.x, mix(w.rect.y, w.rect.w, c.y)); o.clip = frame.viewProj * vec4f(o.wp, 1.0); return o; }
@fragment fn fs(v: V) -> @location(0) vec4f {
  let uv = v.clip.xy * frame.invRenderSize; let z = linearZ(v.clip.z); let P = v.wp; let V = normalize(frame.camPos - P); let bn = blueNoise(vec2u(v.clip.xy)); let far = 1.0 / (1.0 + z * 0.10);
  let r = rippleN(P, frame.time) * far; let N = normalize(vec3f(r.x, 1.0, r.y));
  // refraction
  let z0 = textureLoad(tLinZ, vec2i(v.clip.xy), 0).x; let depth0 = (z0 - z) * length(worldRay(uv)); let off = (frame.view * vec4f(N.x, 0.0, N.z, 0.0)).xy * vec2f(1.0, -1.0) * sat(depth0 * 3.0) * 0.12 / max(z, 0.5); var ru = clamp(uv + off, vec2f(0.001), vec2f(0.999)); var zr = textureLoad(tLinZ, vec2i(ru * frame.renderSize), 0).x; if (zr < z) { ru = uv; zr = z0; }
  let path = max((zr - z) * length(worldRay(ru)), 0.0); let refr = textureSampleLevel(tLit, sampLinear, curUv(ru), 0.0).rgb; let T = exp(-vec3f(3.6, 3.0, 3.9) * path); let amb = probeIrradiance(P, vec3f(0.0, 1.0, 0.0)) + bounceIrradiance(P, vec3f(0.0, 1.0, 0.0)) * frame.bounceGain;
  var under = refr * T * 0.92 + amb * vec3f(0.016, 0.0155, 0.011) * (1.0 - T);
  // scum / dust film islands
  let nz = textureSampleLevel(noise3d, sampRepeat, vec3f(P.x * 0.33, 0.2, P.z * 0.33), 0.0); let fl = textureSampleLevel(noise3d, sampRepeat, vec3f(P.x * 2.1, 0.7, P.z * 2.1), 0.0); let film = smoothstep(0.66, 0.80, nz.x * 0.75 + fl.x * 0.35) * 0.40 + smoothstep(0.86, 0.90, fl.w) * step(0.55, nz.x) * 0.20; under = mix(under, amb * vec3f(0.085, 0.078, 0.060), film);
  // reflection: linear march in the lit buffer
  let rough = 0.03 + film * 0.22; let R0 = reflect(-V, N); let R = normalize(vec3f(R0.x, max(R0.y, 0.01), R0.z)); let vP = (frame.view * vec4f(P, 1.0)).xyz; let vR = (frame.view * vec4f(R, 0.0)).xyz; var len = 26.0; if (vR.z > 0.0) { len = min(len, (-frame.near * 2.0 - vP.z) / vR.z); }
  let E = vP + vR * len; let u0 = uv; let u1 = viewToUv(E); let iz0 = 1.0 / z; let iz1 = 1.0 / -E.z; let du = u1 - u0; var tm = 1.0; if (du.x > 0.0) { tm = min(tm, (1.0 - u0.x) / du.x); } else if (du.x < 0.0) { tm = min(tm, -u0.x / du.x); } if (du.y > 0.0) { tm = min(tm, (1.0 - u0.y) / du.y); } else if (du.y < 0.0) { tm = min(tm, -u0.y / du.y); }
  let steps = select(20, 36, frame.quality >= 2u); var tp = 0.0; var hit = -1.0; var pz = z;
  for (var i = 0; i < steps; i++) { let s = (f32(i) + bn.x) / f32(steps); let t = tm * s * mix(s, 1.0, 0.3) + 0.002; if (t > tm) { break; } let q = u0 + du * t; let rz = 1.0 / mix(iz0, iz1, t); let sz = textureLoad(tLinZ, vec2i(q * frame.renderSize), 0).x; if (rz > sz && rz - sz < 0.15 + 0.03 * rz + abs(rz - pz) * 1.4) { hit = t; break; } tp = t; pz = rz; }
  let irr = luma(probeIrradiance(P, vec3f(0.0, 1.0, 0.0))); var env = envSpecular(P, R, rough, irr) + bounceIrradiance(P, R) * frame.bounceGain * 0.6;
  if (hit > 0.0) { var lo = tp; var hi = hit; for (var i = 0; i < 5; i++) { let t = (lo + hi) * 0.5; let q = u0 + du * t; if (1.0 / mix(iz0, iz1, t) > textureLoad(tLinZ, vec2i(q * frame.renderSize), 0).x) { hi = t; } else { lo = t; } } let q = u0 + du * hi; let e = smoothstep(vec2f(0.0), vec2f(0.06), q) * smoothstep(vec2f(0.0), vec2f(0.03), 1.0 - q); env = mix(env, min(textureSampleLevel(tLit, sampLinear, curUv(q), 0.0).rgb, vec3f(80.0)), e.x * e.y); }
  let F = 0.02 + 0.98 * pow(1.0 - sat(dot(N, V)), 5.0); var spec = vec3f(0.0); var dif = vec3f(0.0); let s = makeSurf(P, N, V, mix(vec3f(0.018, 0.017, 0.012), vec3f(0.085, 0.078, 0.06), film), max(rough, 0.05), 0.0, 0u, 0.0); let m = clusters[clusterIndex(uv, z)];
  for (var w = 0u; w < 4u; w++) { var b = m[w]; while (b != 0u) { let i = w * 32u + firstTrailingBit(b); b &= b - 1u; let l = shadeLight(s, lights[i], bn.y, false); spec += l.s; dif += l.d; } }
  return vec4f(mix(under + dif * (1.0 - T.y * (1.0 - film)), env, F) + spec, 1.0);
}
