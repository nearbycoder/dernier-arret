#include <common>
// Surface shading library (compute or fragment). Owner: engine-core
struct Surf { P: vec3f, N: vec3f, V: vec3f, NoV: f32, diff: vec3f, F0: vec3f, rough: f32, a2: f32, ms: vec3f, kind: u32, aux: f32, ess: vec2f, cut: f32 };
fn makeSurf(P: vec3f, N0: vec3f, V: vec3f, albedo: vec3f, rough0: f32, metal: f32, kind: u32, aux: f32) -> Surf {
  var s: Surf; s.P = P; s.V = V; var N = N0; let nv = dot(N, V); if (nv < 0.02) { N = normalize(N + V * (0.02 - nv)); } s.N = N; s.NoV = clamp(dot(N, V), 0.02, 1.0);
  s.rough = max(rough0, 0.03); let a = s.rough * s.rough; s.a2 = a * a; s.diff = albedo * (1.0 - metal); let f0 = select(select(select(0.04, 0.028, kind == 1u), 0.046, kind == 3u), 0.02, kind == 2u); s.F0 = mix(vec3f(f0), albedo, metal);
  let l = textureSampleLevel(brdfLut, sampLinear, vec2f(s.NoV, s.rough), 0.0); s.ess = l.xy; let ess = max(l.x + l.y, 0.05); s.ms = 1.0 + s.F0 * (1.0 / ess - 1.0); s.kind = kind; s.aux = aux; s.cut = 2e-5; return s;
}
fn Dggx(NoH: f32, a2: f32) -> f32 { let d = (NoH * a2 - NoH) * NoH + 1.0; return a2 / (PI * d * d + 1e-9); }
fn Vsmith(NoV: f32, NoL: f32, a2: f32) -> f32 { return 0.5 / max(NoL * sqrt(NoV * NoV * (1.0 - a2) + a2) + NoV * sqrt(NoL * NoL * (1.0 - a2) + a2), 1e-5); }
fn Fschlick(F0: vec3f, u: f32) -> vec3f { let f = pow(1.0 - u, 5.0); return F0 + (vec3f(sat(50.0 * F0.y)) - F0) * f; }
/** specular BRDF · NoL, area light normalisation through a widened alpha */
fn specTerm(s: Surf, L: vec3f, widen: f32) -> vec3f {
  let H = normalize(L + s.V); let NoL = sat(dot(s.N, L)); if (NoL <= 0.0) { return vec3f(0.0); } let NoH = sat(dot(s.N, H)); let VoH = sat(dot(s.V, H));
  let a = sqrt(s.a2); let aw = sat(a + widen); let norm = sq(a / aw); var r = Fschlick(s.F0, VoH) * (Dggx(NoH, s.a2) * norm * Vsmith(s.NoV, NoL, s.a2) * NoL) * s.ms;
  if (s.kind == 1u) { let a3 = 0.085; r = r * 0.72 + Fschlick(s.F0, VoH) * (Dggx(NoH, a3 * a3) * sq(a3 / sat(a3 + widen)) * Vsmith(s.NoV, NoL, a3 * a3) * NoL) * 0.12; }   // oily second lobe
  if (s.kind == 2u) { let sinT = sqrt(max(1.0 - NoH * NoH, 0.0)); let inv = 1.0 / 0.35; r += vec3f(luma(s.diff) * 0.6) * /* fuzz: grazing only, never brighter than the cloth */ ((2.0 + inv) * pow(sinT, inv) * 0.5 * INV_PI / (4.0 * (NoL + s.NoV - NoL * s.NoV)) * NoL); }
  return r;
}
/** diffuse response (already · NoL / π) with cheap subsurface for skin, soft wrap for cloth */
fn diffTerm(s: Surf, L: vec3f) -> vec3f {
  let nl = dot(s.N, L);
  if (s.kind == 1u) { let w = vec3f(0.42, 0.16, 0.09) * (0.5 + s.aux); let wrap = clamp((nl + w) / ((1.0 + w) * (1.0 + w)), vec3f(0.0), vec3f(1.0)); return s.diff * wrap * INV_PI; }
  if (s.kind == 2u) { return s.diff * sat((nl + 0.15) / 1.3225) * INV_PI; }
  let NoL = sat(nl); let fd = 0.5 + 2.0 * s.rough * sq(sat(dot(normalize(L + s.V), L))); let fr = (1.0 + (fd - 1.0) * pow(1.0 - NoL, 5.0)) * (1.0 + (fd - 1.0) * pow(1.0 - s.NoV, 5.0)); // Burley
  return s.diff * (NoL * mix(1.0, fr / 1.10, 0.8) * INV_PI);
}
/** cosine part of diffTerm alone; area lights sample it at several points and apply the view-dependent part once */
fn diffCos(s: Surf, L: vec3f) -> vec3f { let nl = dot(s.N, L); if (s.kind == 1u) { let w = vec3f(0.42, 0.16, 0.09) * (0.5 + s.aux); return clamp((nl + w) / ((1.0 + w) * (1.0 + w)), vec3f(0.0), vec3f(1.0)); } if (s.kind == 2u) { return vec3f(sat((nl + 0.15) / 1.3225)); } return vec3f(sat(nl)); }
fn diffView(s: Surf, L: vec3f) -> f32 { if (s.kind == 1u || s.kind == 2u) { return 1.0; } let NoL = sat(dot(s.N, L)); let fd = 0.5 + 2.0 * s.rough * sq(sat(dot(normalize(L + s.V), L))); return mix(1.0, (1.0 + (fd - 1.0) * pow(1.0 - NoL, 5.0)) * (1.0 + (fd - 1.0) * pow(1.0 - s.NoV, 5.0)) / 1.10, 0.8); }
fn rectSolidAngle(a: vec3f, b: vec3f, c: vec3f, d: vec3f) -> f32 { let n0 = normalize(cross(a, b)); let n1 = normalize(cross(b, c)); let n2 = normalize(cross(c, d)); let n3 = normalize(cross(d, a));
  return max(acos(clamp(dot(-n0, n1), -1.0, 1.0)) + acos(clamp(dot(-n1, n2), -1.0, 1.0)) + acos(clamp(dot(-n2, n3), -1.0, 1.0)) + acos(clamp(dot(-n3, n0), -1.0, 1.0)) - 2.0 * PI, 0.0); }
struct Lit { d: vec3f, s: vec3f };
/** direct light from lights[i], shadowed. `specOnly` for water/glass */
fn shadeLight(s: Surf, l: Light, noise: f32, specOnly: bool) -> Lit {
  var o: Lit; let v = l.pos - s.P; let d2 = dot(v, v); let win = lightWindow(d2, l.range); if (win <= 0.0) { return o; }
  let R = reflect(-s.V, s.N);
  if (l.kind == 2u) {
    let nd = dot(-v, l.dir); if (nd <= 0.0) { return o; } let hx = l.right * l.size.x * 0.5; let up = normalize(cross(l.dir, l.right)); let hy = up * l.size.y * 0.5;
    let a = v - hx - hy; let b = v + hx - hy; let c = v + hx + hy; let d = v - hx + hy;
    let far = d2 > 9.0 * l.size.x * l.size.x;   // beyond 3 lengths the tube is a point: < 1 % error, a third of the work
    var sa = 0.0; if (far) { sa = l.size.x * l.size.y * nd / (d2 * sqrt(d2)); } else { sa = rectSolidAngle(a, b, c, d); }
    let nm = normalize(v); if (far && dot(nm, s.N) <= -0.35) { return o; }
    let na = normalize(a); let nb = normalize(b); let nc = normalize(c); let ndd = normalize(d); 
    var sh = 1.0; let any0 = max(max(dot(na, s.N), dot(nb, s.N)), max(max(dot(nc, s.N), dot(ndd, s.N)), dot(nm, s.N))); if (any0 <= -0.3) { return o; }
    // closest point on the tube also counts → smooth when standing right under it
    let q = clamp(dot(-v, l.right), -l.size.x * 0.5, l.size.x * 0.5); let nq = normalize(v + l.right * q);
    if (max3(l.color) * win * sa < s.cut * 4.0) { return o; }
    sh = lightShadow(l, s.P, s.N, noise); if (sh <= 0.0) { return o; }
    if (!specOnly && far) { o.d = diffCos(s, nm) * (diffView(s, nm) * INV_PI * sa * win * sh) * s.diff * l.color; }
    else if (!specOnly) { o.d = (diffCos(s, na) + diffCos(s, nb) + diffCos(s, nc) + diffCos(s, ndd) + diffCos(s, nm) + diffCos(s, nq) * 2.0) * (diffView(s, nq) * INV_PI / 7.0 * sa * win * sh) * s.diff * l.color; }
    // representative point: intersect the reflected ray with the light plane, clamp to the rectangle
    let den = dot(R, l.dir); let t = dot(v, l.dir) / min(den, -1e-3); let hp = R * max(t, 0.0) - v;
    let cx = clamp(dot(hp, l.right), -l.size.x * 0.5, l.size.x * 0.5); let cy = clamp(dot(hp, up), -l.size.y * 0.5, l.size.y * 0.5);
    let pt = v + l.right * cx + up * cy; let dl = length(pt); let Lr = pt / dl;
    let wx = l.size.x / (2.0 * dl + l.size.x); let wy = l.size.y / (2.0 * dl + l.size.y); let al = sqrt(s.a2);
    let H = normalize(Lr + s.V); let NoL = sat(dot(s.N, Lr));
    // normalise per-axis (line-light style): α/(α+w) for each axis
    let nrm = (al / min(al + wx, 1.0)) * (al / min(al + wy, 1.0)); let D = Dggx(sat(dot(s.N, H)), s.a2) * nrm;
    let spec = Fschlick(s.F0, sat(dot(s.V, H))) * D * Vsmith(s.NoV, NoL, s.a2) * NoL * s.ms; let area = l.size.x * l.size.y;
    o.s = min(spec * (area * max(dot(-Lr, l.dir), 0.0) / (dl * dl + 1e-3)), vec3f(1.0)) * l.color * win * sh; return o;
  }
  let d = sqrt(d2); let L = v / max(d, 1e-4); var E = l.color * (win / max(d2 + heroNear(l), 4e-4)); if (l.kind == 1u) { E *= spotFalloff(l, L); }
  if (max3(E) < s.cut) { return o; } let nl = dot(s.N, L); let trans = s.kind == 1u; if (nl <= -0.45 && !trans) { return o; }
  if (nl <= 0.0 && s.kind != 1u && s.kind != 2u) { return o; }
  let sh = lightShadow(l, s.P, select(s.N, normalize(s.N + L * 0.6), trans && nl < 0.1), noise);
  if (sh <= 0.0) { return o; }
  if (!specOnly) { o.d = diffTerm(s, L) * E * sh; if (trans) { let back = pow(sat(dot(-L, s.V) * 0.6 + 0.4), 3.0) * sat(-nl * 0.7 + 0.3); o.d += s.diff * vec3f(1.0, 0.22, 0.10) * E * sh * back * s.aux * 0.35 * INV_PI; } }
  var Ls = L; var widen = 0.0;
  if (l.sourceRadius > 0.0) { let c = dot(v, R) * R - v; let p = v + c * sat(l.sourceRadius / max(length(c), 1e-4)); Ls = normalize(p); widen = l.sourceRadius / (2.0 * d) ; }
  o.s = specTerm(s, Ls, widen) * E * sh; return o;
}

/** box-projected prefiltered probes, normalised by local irradiance; falls back to SH */
fn envSpecular(P: vec3f, R: vec3f, rough: f32, irr: f32) -> vec3f {
  var acc = vec3f(0.0); var wsum = 0.0; let mips = f32(textureNumLevels(reflCube)) - 1.0; let lod = rough * mips;
  for (var i = 0u; i < frame.reflCount; i++) { let p = reflProbes[i]; let inn = min(P - p.boxMin, p.boxMax - P); let e = min(inn.x, min(inn.y, inn.z)); if (e <= 0.0) { continue; }
    var w = sat(e / max(p.fade, 0.01)); w = min(w, 1.0 - wsum); if (w <= 0.0) { break; }
    let t = select(p.boxMin - P, p.boxMax - P, R > vec3f(0.0)) / select(R, vec3f(1e-5), abs(R) < vec3f(1e-5)); let k = min(t.x, min(t.y, t.z)); let dir = mix(P + R * k - p.pos, R * length(P + R * k - p.pos), rough * rough);
    let nrm = clamp(irr / max(p.avgLuma, 1e-4), 0.0, 2.5); acc += textureSampleLevel(reflCube, sampLinear, dir, i32(p.layer), lod).rgb * w * mix(mix(1.0, nrm, 0.55), nrm, rough); wsum += w; if (wsum > 0.999) { break; } }
  if (wsum < 0.999) { acc += probeIrradiance(P, R) * (1.0 - wsum); }
  return acc;
}
fn specOcclusion(NoV: f32, ao: f32, rough: f32) -> f32 { return sat(pow(NoV + ao, exp2(-16.0 * rough - 1.0)) - 1.0 + ao); }
