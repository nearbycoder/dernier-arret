#include <common>
struct Hit { t: f32, n: vec3f, alb: vec3f, em: vec3f };
fn box(ro: vec3f, rd: vec3f, c: vec3f, h: vec3f) -> vec4f { let m = 1.0 / rd; let q = m * (ro - c); let k = abs(m) * h; let a = -q - k; let b = -q + k; let tn = max(max(a.x, a.y), a.z); let tf = min(min(b.x, b.y), b.z); if (tn > tf || tf < 0.0 || tn < 0.001) { return vec4f(-1.0); } return vec4f(tn, -sign(rd) * step(a.yzx, a.xyz) * step(a.zxy, a.xyz)); }
fn trace(ro: vec3f, rd: vec3f) -> Hit {
  var h: Hit; h.t = 1e5; // inside of an ellipse vault over platforms & trench
  let A = rd.x * rd.x / 56.25 + rd.y * rd.y / 28.1; let B2 = ro.x * rd.x / 56.25 + ro.y * rd.y / 28.1; let C2 = ro.x * ro.x / 56.25 + ro.y * ro.y / 28.1 - 1.0; let t0 = (-B2 + sqrt(max(B2 * B2 - A * C2, 0.0))) / A; let p0 = ro + rd * t0;
  if (p0.y > 0.0 && abs(p0.z) < 38.0 && !(abs(p0.x) < 2.6 && p0.z < -23.0 && p0.z > -29.0)) { h.t = t0; h.n = -normalize(vec3f(p0.x / 56.25, p0.y / 28.1, 0.0)); }
  for (var i = 0; i < 12; i++) { var c = vec3f(0.0); var s = vec3f(1.0); let f = f32(i);
    if (i == 0) { c = vec3f(-6.0, -1.0, 0.0); s = vec3f(2.6, 1.0, 38.0); } else if (i == 1) { c = vec3f(6.0, -1.0, 0.0); s = vec3f(2.6, 1.0, 38.0); } else if (i == 2) { c = vec3f(0.0, -2.15, 0.0); s = vec3f(4.0, 1.0, 38.0); }
    else if (i == 3) { c = vec3f(1.7, 1.2, 8.0); s = vec3f(1.2, 1.3, 6.0); } else if (i == 4) { c = vec3f(0.0, 0.0, 39.0); s = vec3f(8.0, 7.0, 1.0); } else if (i == 5) { c = vec3f(0.0, 0.0, -39.0); s = vec3f(8.0, 7.0, 1.0); }
    else { c = vec3f(-4.4 - 1.8 * fract(f * 0.37), 0.35, -14.0 + (f - 6.0) * 3.7); s = vec3f(0.3 + 0.1 * fract(f * 0.7), 0.35, 0.25); }
    let b = box(ro, rd, c, s); if (b.x > 0.0 && b.x < h.t) { h.t = b.x; h.n = b.yzw; } }
  let p = ro + rd * h.t; let u = select(select(p.xz, p.xy, abs(h.n.z) > 0.5), p.zy, abs(h.n.x) > 0.5 || h.n.y < -0.2); 
  let g = fract(u * vec2f(1.0 / 0.15, 1.0 / 0.075) + vec2f(0.5 * floor(fract(u.y / 0.15) * 2.0), 0.0)); let gr = smoothstep(0.02, 0.05, g.x) * smoothstep(0.04, 0.1, g.y); let id = floor(u * vec2f(1.0 / 0.15, 1.0 / 0.075));
  let n = textureSampleLevel(noise3d, sampRepeat, p * 0.3, 0.0); h.alb = mix(vec3f(0.12, 0.11, 0.10), vec3f(0.62, 0.60, 0.52) * (0.8 + 0.2 * hash21(id)), gr) * mix(0.35, 1.0, smoothstep(0.35, 0.6, n.r)); if (h.n.y > 0.5) { h.alb = vec3f(0.22, 0.21, 0.20) * (0.5 + n.r); } if (h.t > 9e4) { h.alb = vec3f(0.0); h.em = vec3f(0.9, 1.05, 1.25) * 1.5; }
  return h;
}
@vertex fn vs(@builtin(vertex_index) i: u32) -> @builtin(position) vec4f { return vec4f(f32((i << 1u) & 2u) * 2.0 - 1.0, f32(i & 2u) * 2.0 - 1.0, 0.0, 1.0); }
struct O { @location(0) c: vec4f, @location(1) n: vec4f, @location(2) v: vec2f, @location(3) z: f32, @builtin(frag_depth) d: f32 };
@fragment fn fs(@builtin(position) pos: vec4f) -> O {
  let uv = pos.xy * frame.invRenderSize; let rd0 = worldRay(uv); let rd = normalize(rd0); let h = trace(frame.camPos, rd); var o: O; let P = frame.camPos + rd * h.t; let z = -(frame.view * vec4f(P, 1.0)).z;
  var c = h.em; if (h.t < 9e4) { c += h.alb * probeIrradiance(P, h.n) * 0.7; for (var i = 0u; i < frame.lightCount; i++) { let l = lights[i]; let e = lightAt(l, P); let nl = max(dot(h.n, e.L), 0.0); if (nl * max3(e.E) < 1e-4) { continue; } var s = 1.0; let sh = trace(P + h.n * 0.01, e.L); if (sh.t < e.dist - 0.02) { s = 0.0; } let H = normalize(e.L - rd); c += e.E * nl * s * (h.alb * INV_PI + 0.04 * pow(max(dot(H, h.n), 0.0), 60.0) * 6.0); } }
  o.c = vec4f(c, 1.0); o.n = vec4f(h.n, 0.0); o.d = select(frame.near / z, 0.0, h.t > 9e4); o.z = z; let cp = frame.prevViewProjNJ * vec4f(P, 1.0); let cn = frame.viewProjNJ * vec4f(P, 1.0); o.v = (cn.xy / cn.w - cp.xy / cp.w) * vec2f(0.5, -0.5); return o;
}
