#include <common>
struct Inst { m0: vec4f, m1: vec4f, m2: vec4f, p0: vec4f, p1: vec4f, p2: vec4f, tint: vec4f, emissive: f32, blood: f32, dissolve: f32, bits: u32 };
@group(1) @binding(0) var<storage, read> insts: array<Inst>;
@group(1) @binding(1) var<storage, read> visible: array<u32>;
@group(1) @binding(2) var<storage, read> wounds: array<vec4f>;
@group(1) @binding(3) var detailTex: texture_2d<f32>;
struct Mat { base: vec4f, emissive: vec3f, nScale: f32, metallic: f32, rough: f32, occ: f32, cutoff: f32, uvScale: vec2f, kind: u32, flags: u32, wet: f32, grime: f32, detailScale: f32, transl: f32 };
@group(2) @binding(0) var<uniform> mat: Mat;
@group(2) @binding(1) var tBase: texture_2d<f32>;
@group(2) @binding(2) var tNormal: texture_2d<f32>;
@group(2) @binding(3) var tMr: texture_2d<f32>;
@group(2) @binding(4) var tOcc: texture_2d<f32>;
@group(2) @binding(5) var tEmis: texture_2d<f32>;
@group(2) @binding(6) var sMat: sampler;
#ifdef LIGHTMAP
@group(3) @binding(0) var lm0: texture_2d<f32>;
@group(3) @binding(1) var lm1: texture_2d<f32>;
@group(3) @binding(2) var lm2: texture_2d<f32>;
@group(3) @binding(3) var lm3: texture_2d<f32>;
@group(3) @binding(4) var<uniform> lmScale: vec4f;
#endif

struct VIn {
  @location(0) pos: vec3f,
#ifdef SKINNED
  @location(1) prev: vec3f, @location(7) bind: vec3f,
#endif
  @location(2) n: vec4f, @location(3) t: vec4f, @location(4) uv: vec2f, @location(5) uv1: vec2f, @location(6) mask: vec4f,
};
struct V {
  @builtin(position) clip: vec4f, @location(0) wp: vec3f, @location(1) n: vec3f, @location(2) t: vec4f, @location(3) uv: vec4f, @location(4) mask: vec3f,
  @location(5) bind: vec3f, @location(6) @interpolate(flat) id: u32,
#ifdef SKINNED
  @location(7) prev: vec3f,
#endif
};
@vertex fn vs(v: VIn, @builtin(instance_index) ii: u32) -> V {
  let id = visible[ii]; let I = insts[id]; var o: V; let p = vec4f(v.pos, 1.0);
#ifdef SKINNED
  let pp = vec4f(v.prev, 1.0); o.bind = v.bind; o.prev = (frame.prevViewProjNJ * vec4f(dot(I.p0, pp), dot(I.p1, pp), dot(I.p2, pp), 1.0)).xyw; let vn = v.n.xyz; let vt = v.t;
#else
  o.bind = v.pos; let vn = octDecode(v.n.xy); let vt = vec4f(octDecode(v.t.xy), v.mask.w * 2.0 - 1.0);
#endif
  o.wp = vec3f(dot(I.m0, p), dot(I.m1, p), dot(I.m2, p));
  let r0 = I.m0.xyz; let r1 = I.m1.xyz; let r2 = I.m2.xyz; // normal: cofactor matrix handles non-uniform scale and mirroring
  o.n = vec3f(dot(cross(r1, r2), vn), dot(cross(r2, r0), vn), dot(cross(r0, r1), vn)); o.n *= sign(dot(r0, cross(r1, r2))) / max(length(o.n), 1e-12);
  o.t = vec4f(dot(r0, vt.xyz), dot(r1, vt.xyz), dot(r2, vt.xyz), vt.w * sign(dot(r0, cross(r1, r2))));
  o.clip = frame.viewProj * vec4f(o.wp, 1.0);
  o.uv = vec4f(v.uv * mat.uvScale, v.uv1); o.mask = v.mask.xyz; o.id = id; return o;
}
struct G { @location(0) albedo: vec4f, @location(1) normal: vec4f, @location(2) orm: vec4f, @location(3) vel: vec2f, @location(4) gi: vec4f };

/** Mikkelsen bump: perturb N by a scalar height (metres) using screen derivatives */
fn bump(P: vec3f, N: vec3f, h: f32) -> vec3f { let sx = dpdx(P); let sy = dpdy(P); let r1 = cross(sy, N); let r2 = cross(N, sx); let d = dot(sx, r1); let g = sign(d) * (dpdx(h) * r1 + dpdy(h) * r2); let k = max(abs(d), 1e-12) * N - g; return normalize(k + N * 1e-9); }

@fragment fn fs(v: V, @builtin(front_facing) ff: bool) -> G {
  let I = insts[v.id]; var g: G; let dyn = (I.bits & 1u) != 0u;
  var base = textureSampleBias(tBase, sMat, v.uv.xy, frame.mipBias) * vec4f(mat.base) * vec4f(I.tint.rgb, 1.0);
  let mrS = textureSampleBias(tMr, sMat, v.uv.xy, frame.mipBias).xyz; let nS = textureSampleBias(tNormal, sMat, v.uv.xy, frame.mipBias).xy; var occS = 1.0; if (mat.occ > 0.0 && (mat.flags & 4u) == 0u) { occS = textureSampleBias(tOcc, sMat, v.uv.xy, frame.mipBias).x; } var emS = vec3f(0.0); if (max3(mat.emissive) > 0.0) { emS = textureSampleBias(tEmis, sMat, v.uv.xy, frame.mipBias).xyz; }
#ifdef MASK
  { // sharpened alpha test (keeps coverage under minification) + dissolve
    let a = (base.a - mat.cutoff) / max(fwidth(base.a), 1e-3) + 0.5; if (a < 0.5) { discard; }
  }
#endif
#ifdef P_FLAT
  g.albedo = vec4f(base.rgb, 1.0); g.normal = vec4f(v.n, 0.0); g.orm = vec4f(1.0, 0.7, 0.0, 0.0); g.gi = vec4f(0.05); return g;
#endif
  var N0 = normalize(v.n); if (!ff) { N0 = -N0; }
  let T = normalize(v.t.xyz - N0 * dot(v.t.xyz, N0) + vec3f(1e-9)); let B = cross(N0, T) * v.t.w * select(-1.0, 1.0, ff);
  var tn = vec3f((nS * 2.0 - 1.0) * mat.nScale, 0.0); tn.z = sqrt(max(1.0 - dot(tn.xy, tn.xy), 0.04));
  var ao = select(1.0, select(occS, mrS.x, (mat.flags & 4u) != 0u), mat.occ > 0.0); ao = mix(1.0, ao, mat.occ);
  var rough = clamp(mrS.y * mat.rough + I.tint.a, 0.03, 1.0); var metal = mrS.z * mat.metallic; var alb = base.rgb;
  let duv = v.uv.xy * mat.detailScale * 3.7 * f32(textureDimensions(detailTex).x); let dlod = max(0.5 * log2(max(dot(dpdx(duv), dpdx(duv)), dot(dpdy(duv), dpdy(duv)))) * 0.5 + 0.5 * log2(max(min(dot(dpdx(duv), dpdx(duv)), dot(dpdy(duv), dpdy(duv))), 1e-6)) * 0.5 + frame.mipBias, 0.0);
  if ((mat.flags & 1u) != 0u) { let d = textureSampleBias(detailTex, sMat, v.uv.xy * mat.detailScale, frame.mipBias); let k = 0.55; tn = vec3f(tn.xy + (d.xy * 2.0 - 1.0) * k, tn.z); alb *= 0.86 + 0.28 * d.z; rough = clamp(rough + (d.z - 0.5) * 0.12, 0.03, 1.0); ao *= mix(1.0, d.w, 0.35);
    // second octave at arm's length: pores, grit and hairline scratches where the base texture runs out of texels
    let near = 1.0 - smoothstep(1.4, 4.5, distance(v.wp, frame.camPos)); if (near > 0.0) { let e = textureSampleLevel(detailTex, sMat, v.uv.yx * mat.detailScale * 3.7 + 0.31, dlod); tn = vec3f(tn.xy + (e.xy * 2.0 - 1.0) * 0.5 * near, tn.z); alb *= 1.0 + (e.z - 0.5) * 0.34 * near; rough = clamp(rough + (e.z - 0.5) * 0.16 * near, 0.03, 1.0); } }
  tn = normalize(tn); var N = normalize(T * tn.x + B * tn.y + N0 * tn.z);
  var kind = mat.kind; var aux = mat.transl; let P = v.wp; var emis = mat.emissive * emS * I.emissive;

  let isArch = kind == 5u; let grimeIn = max(v.mask.x, mat.grime); let wetIn = max(v.mask.y, mat.wet); let dmg = v.mask.z;
#ifdef P_NONOISE
  if (false) {
#else
  if (isArch || grimeIn > 0.01 || wetIn > 0.01 || dmg > 0.01) {
#endif
    let q = select(P, v.bind, dyn); let qx = dpdx(q); let qy = dpdy(q); let ql = 0.5 * log2(max(max(dot(qx, qx), dot(qy, qy)), 1e-12)) + 6.2 + frame.fast * 0.6; // one LOD for all octaves, no anisotropic fetches, no sharpening bias: 3D fetches that miss the cache were half of this pass
    let vert = 1.0 - abs(N0.y); let nB = textureSampleLevel(noise3d, sampRepeat, q * 0.71 + 0.3, ql - 0.49);
    // each octave only where something uses it: broad tint on masonry and wet floors, streaks on walls, grit under dirt, water and damage
    var nA = vec4f(0.5); if (isArch || wetIn > 0.01) { nA = textureSampleLevel(noise3d, sampRepeat, q * 0.13, ql - 2.94); } var nC = vec4f(0.5); if (vert > 0.04 && (grimeIn > 0.02 || wetIn > 0.01)) { nC = textureSampleLevel(noise3d, sampRepeat, q * vec3f(2.1, 0.16, 2.1), ql + 0.49); } var nD = vec4f(0.5); if (grimeIn > 0.10 || wetIn > 0.01 || dmg > 0.01) { nD = textureSampleLevel(noise3d, sampRepeat, q * 4.3, ql + 2.10); }
    if (isArch) { alb *= 0.80 + 0.40 * nA.x; alb *= mix(vec3f(1.05, 1.0, 0.93), vec3f(0.95, 1.0, 1.05), nB.x); rough = clamp(rough + (nB.x - 0.5) * 0.24, 0.04, 1.0); }
    // grime: soot film gathers in cavities, streaks down walls
    let cav = 1.0 - ao; let gm = sat(grimeIn * 1.5 * (0.35 + 0.9 * nB.x + 0.5 * cav) + (nC.x - 0.55) * 1.6 * vert * grimeIn - 0.12);
    alb = mix(alb, alb * vec3f(0.30, 0.255, 0.20) + vec3f(0.010, 0.008, 0.006), gm * 0.92); rough = mix(rough, max(rough, 0.72) + 0.12 * (nD.x - 0.5), gm * 0.85); metal *= 1.0 - gm * 0.7;
    // edge wear / spalling
    if (dmg > 0.01) { let nE = textureSampleLevel(noise3d, sampRepeat, q * 11.0 + 0.17, ql + 3.46); let k = smoothstep(0.46, 0.66, dmg * 0.85 + (nD.x - 0.5) * 0.42 + (nE.x - 0.5) * 0.40 + (nB.x - 0.5) * 0.3); let core = mix(alb * 0.75, vec3f(0.20, 0.182, 0.158), 0.55) * (0.55 + 0.75 * nE.x); alb = mix(alb, select(core, vec3f(0.20, 0.10, 0.055) * (0.4 + nE.x), metal > 0.5), k * 0.8); rough = mix(rough, 0.86, k); metal *= 1.0 - k; N = normalize(mix(N, bump(P, N0, k * 0.004 + nD.x * 0.003), k * 0.8)); }
    // wet layer: puddles fill the low parts of floors, films run down walls
    if (wetIn > 0.01) {
      let floorK = smoothstep(0.75, 0.96, N0.y); let nF = textureSampleLevel(noise3d, sampRepeat, q * 1.9 + 0.61, ql + 0.93); let h = nB.x * 0.34 + nA.x * 0.26 + nF.x * 0.22 + 0.20 * nD.x - (1.0 - ao) * 0.35 + luma(base.rgb) * 0.35 + (1.0 - tn.z) * 0.5;
      let film = sat(wetIn * 1.35 - 0.10 + (nB.x - 0.5) * 0.7); let run = smoothstep(0.50, 0.72, nC.x + (nB.z - 0.6) * 0.35 + wetIn * 0.25) * vert * sat(wetIn * 1.6);
      let pud = smoothstep(0.0, 0.055, wetIn * 1.12 - h) * floorK; let shore = smoothstep(-0.16, 0.0, wetIn * 1.12 - h) * floorK; let damp = max(max(film * 0.8, run), max(pud, shore));
      let poro = sat((rough - 0.25) * 1.7) * (1.0 - metal); alb *= mix(1.0, 0.42, damp * poro); alb = pow(max(alb, vec3f(1e-5)), vec3f(1.0 + 0.18 * damp * poro));
      rough = mix(rough, max(0.16, rough * 0.42), damp * 0.85); rough = mix(rough, 0.10, run * 0.8);
      N = normalize(mix(N, N0, max(damp * 0.35, run * 0.5)));
      if (pud > 0.003) { let r = rippleN(P, frame.time) * 0.8; rough = mix(rough, 0.035, pud); N = normalize(mix(N, normalize(N0 + vec3f(r.x, 0.0, r.y)), pud)); ao = mix(ao, 1.0, pud * 0.7); alb = mix(alb, alb * 0.55, pud); metal *= 1.0 - pud; }
    }
  }
  if (kind == 1u) { let d = textureSampleBias(detailTex, sMat, v.uv.xy * 22.0, frame.mipBias); N = normalize(N + T * (d.x - 0.5) * 0.45 + B * (d.y - 0.5) * 0.45); rough = clamp(rough + (d.z - 0.5) * 0.18, 0.12, 1.0); }

  // ── gore ───────────────────────────────────────────────────────────────────
  let nw = (I.bits >> 8u) & 0xffu;
  if (nw > 0u || I.blood > 0.001) {
    let nq = textureSampleGrad(noise3d, sampRepeat, v.bind * 5.0, dpdx(v.bind) * 5.0, dpdy(v.bind) * 5.0); let nf = textureSampleGrad(noise3d, sampRepeat, v.bind * 23.0, dpdx(v.bind) * 23.0, dpdy(v.bind) * 23.0);
    var dMin = 9.0; var stain = 0.0; let wb = (I.bits >> 16u) * 12u;
    for (var i = 0u; i < nw; i++) { let w = wounds[wb + i]; let e = v.bind - w.xyz; let d = length(e) / w.w * (1.0 + (nq.x - 0.5) * 0.75 + (nf.x - 0.5) * 0.35); dMin = min(dMin, d);
      let dn = max(-e.y, 0.0) / w.w; let side = length(e.xz) / w.w; stain = max(stain, (1.0 - smoothstep(0.9, 2.3, d)) * 0.95); stain = max(stain, (1.0 - smoothstep(0.3, 0.95, side + (nq.z - 0.6) * 0.8)) * (1.0 - smoothstep(1.0, 6.0, dn)) * step(e.y, 0.0) * 0.9); }
    let soak = smoothstep(0.0, 0.22, I.blood * 1.25 - nq.x * 0.75 - nf.x * 0.2); stain = max(stain * (0.7 + 0.6 * nf.x), soak);
    let bl = sat(stain); let bcol = mix(vec3f(0.055, 0.0026, 0.002), vec3f(0.014, 0.0014, 0.0012), sat(nf.x * 0.9 + bl * 0.3));
    alb = mix(alb * pow(vec3f(0.15, 0.010, 0.008), vec3f(sat(bl * 3.0))), bcol, bl * 0.93); /* thin film filters what is under it, thick film hides it */ rough = mix(rough, select(0.20, 0.42, kind == 2u) + 0.25 * nf.x, bl * 0.8);   /* cloth soaks it up: damp, not varnished */ metal *= 1.0 - bl;
    if (dMin < 1.12) {
      let depth = smoothstep(1.05, 0.10, dMin); let rim = smoothstep(1.12, 0.98, dMin) * (1.0 - smoothstep(0.78, 0.60, dMin) ); let inner = smoothstep(0.98, 0.84, dMin);
      let fib = nf.z; let flesh = mix(vec3f(0.17, 0.014, 0.010), vec3f(0.036, 0.0025, 0.0025), sat(depth * 1.1 + (nf.x - 0.5) * 0.9)); let fat = vec3f(0.30, 0.15, 0.06);
      var c = mix(flesh, fat, smoothstep(0.70, 0.86, dMin + (nf.x - 0.5) * 0.22) * inner * 0.55 * step(0.45, fib)); c = mix(c, vec3f(0.30, 0.23, 0.16), smoothstep(0.30, 0.12, dMin) * step(0.62, nf.x) * 0.7);
      alb = mix(alb, c, inner); alb = mix(alb, vec3f(0.022, 0.006, 0.005), rim * 0.85);
      let hgt = -0.020 * depth + 0.006 * (nf.x - 0.5) * inner + 0.005 * rim + 0.004 * fib * inner; N = normalize(mix(N, bump(P, N0, hgt), max(inner, rim)));
      rough = mix(rough, mix(0.12, 0.30, nf.w), inner); ao *= mix(1.0, 0.42, depth); metal *= 1.0 - inner; if (inner > 0.5) { kind = 1u; aux = 0.35; }
    }
  }
#ifdef MASK
  if (I.dissolve > 0.0) { let nq = textureSampleLevel(noise3d, sampRepeat, v.bind * 4.0, 0.0); let k = nq.x * 0.75 + nq.w * 0.25 - I.dissolve * 1.15 + 0.08; if (k < 0.0) { discard; }
    alb = mix(alb, vec3f(0.012), smoothstep(0.35, 0.05, k) * sat(I.dissolve * 6.0)); let e = smoothstep(0.045, 0.0, k) * sat(I.dissolve * 8.0); if (e > 0.02) { emis = vec3f(9.0, 2.2, 0.35) * e; kind = 4u; } }
#endif
  var id = kind; if (id == 4u && max3(emis) < 1e-5) { id = 0u; }
  if (id != 4u && max3(emis) > 1e-3) { id = 4u; }
  var gi = emis; var lmBit = 0u;
#ifdef LIGHTMAP
  if (id != 4u) {
    lmBit = 128u; let gg = frame.groupGain * lmScale;
    gi = vec3f(0.0); // a lamp group that is off costs nothing
    if (gg.x > 0.0) { gi += textureSampleLevel(lm0, sampLinear, v.uv.zw, 0.0).rgb * gg.x; }
    if (gg.y > 0.0) { gi += textureSampleLevel(lm1, sampLinear, v.uv.zw, 0.0).rgb * gg.y; }
    if (gg.z > 0.0) { gi += textureSampleLevel(lm2, sampLinear, v.uv.zw, 0.0).rgb * gg.z; }
    if (gg.w > 0.0) { gi += textureSampleLevel(lm3, sampLinear, v.uv.zw, 0.0).rgb * gg.w; }
    let sh = probeLuma(P + N0 * 0.18); let a = max(sh.x + dot(sh.yzw, N0), 0.0); let b = max(sh.x + dot(sh.yzw, N), 0.0); gi *= clamp((b + 1e-4) / (a + 1e-4), 0.45, 1.7);   // normal-mapped response from the SH direction
  }
#endif
  if (kind == 2u) { rough = max(rough, select(0.85, 0.70, I.blood > 0.2)); } else if (kind == 1u && I.blood < 0.001) { rough = max(rough, 0.40); }   // the torch sits beside the lens: any gloss on cloth mirrors it straight back, bleaching dark suits and turning blood pink
  // specular anti-aliasing (Tokuyoshi): widen roughness where the normal varies inside the pixel
  let dN = dpdx(N) ; let dM = dpdy(N); let vr = 0.18 * (dot(dN, dN) + dot(dM, dM)); rough = sqrt(sqrt(min(1.0, sq(rough * rough) + min(vr, 0.16))));
  g.albedo = vec4f(clamp(alb, vec3f(0.0), vec3f(0.96)), 1.0); g.normal = vec4f(N, clamp(aux, 0.0, 1.0) + select(0.0, 2.0, dyn)); g.orm = vec4f(ao, rough, metal, f32(id | lmBit) / 255.0);
  // motion: per pixel from world / object position (fewer interpolants = less tile memory)
  let cq = frame.viewProjNJ * vec4f(v.wp, 1.0); let c = cq.xy / cq.w;
#ifdef SKINNED
  let p = v.prev.xy / v.prev.z;
#else
  let b4 = vec4f(v.bind, 1.0); let pq = frame.prevViewProjNJ * vec4f(dot(I.p0, b4), dot(I.p1, b4), dot(I.p2, b4), 1.0); let p = pq.xy / pq.w;
#endif
  g.vel = (c - p) * vec2f(0.5, -0.5); g.gi = vec4f(gi, 1.0); return g;
}
#include <ripples>
