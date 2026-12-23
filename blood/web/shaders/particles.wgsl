#include <common>
#include <fogvol>
#include <exposure_buf>
// GPU particles. Two pools in one buffer: [0, SORTED) alpha-blended & depth-sorted (smoke, fire, sheets of blood), [SORTED, …) small stuff (sparks, drops, chips).
struct Particle {
  pos: vec3f, age: f32,        // age < 0 = waiting to start
  vel: vec3f, life: f32,
  size0: f32, size1: f32, rot: f32, spin: f32,
  color: vec4f,                // albedo or emission tint, a = opacity
  drag: f32, grav: f32, turb: f32, kind: u32,
  seed: f32, floorY: f32, gain: f32, grow: f32,   // gain = emission, grow = size curve exponent
};
struct Spawn { p: Particle, slot: u32, _a: u32, _b: u32, _c: u32 };
struct Kind {
  layer: f32, cols: f32, rows: f32, frames: f32,
  first: f32, fps: f32, mode: f32, orient: f32,   // fps > 0 loop, 0 = over life, −1 = random still
  aspect: f32, fadeIn: f32, fadeOut: f32, soft: f32,
  stretch: f32, bounce: f32, onHit: f32, react: f32,   // onHit: 0 ignore 1 bounce 2 die 3 become `next`
  next: f32, pivotY: f32, heat: f32, occl: f32,
};
struct Sim { nSorted: u32, nSmall: u32, spawns: u32, pow2: u32, dt: f32, shutter: f32, smallBase: u32, _p: u32, kinds: array<Kind, 48> };
const M_SMOKE = 0.0; const M_FIRE = 1.0; const M_BLAST = 2.0; const M_MUZZLE = 3.0; const M_LIQUID = 4.0; const M_CHIP = 5.0; const M_SPARK = 6.0; const M_MOTE = 7.0; const M_HEAT = 8.0; const M_WATER = 9.0; const M_GLASS = 10.0; const M_GLOW = 11.0;
@group(1) @binding(0) var<uniform> sim: Sim;

// ───────── compute ─────────
@group(1) @binding(1) var<storage, read_write> parts: array<Particle>;
@group(1) @binding(2) var<storage, read> spawns: array<Spawn>;
@group(1) @binding(3) var<storage, read_write> order: array<u32>;
@group(1) @binding(4) var<storage, read_write> lit: array<array<u32, 8>>;    // rgb9e5 irradiance from ±right ±up ±toCamera, dominant light dir (oct), dominant E
@group(1) @binding(5) var depthTex: texture_depth_2d;
@group(1) @binding(6) var normalTex: texture_2d<f32>;

fn packE5(c0: vec3f) -> u32 { let c = clamp(c0, vec3f(0.0), vec3f(65408.0)); let m = max(max3(c), 1e-7); let e = max(-16.0, floor(log2(m))) + 16.0; var d = exp2(e - 24.0); var ee = e; if (floor(m / d + 0.5) >= 512.0) { d *= 2.0; ee += 1.0; } let q = vec3u(floor(c / d + 0.5)); return q.x | (q.y << 9u) | (q.z << 18u) | (u32(ee) << 27u); }
fn unpackE5(u: u32) -> vec3f { return vec3f(f32(u & 511u), f32((u >> 9u) & 511u), f32((u >> 18u) & 511u)) * exp2(f32(u >> 27u) - 24.0); }

@compute @workgroup_size(64) fn spawn(@builtin(global_invocation_id) id: vec3u) { if (id.x < sim.spawns) { let s = spawns[id.x]; parts[s.slot] = s.p; } }

fn turbulence(p: vec3f) -> vec3f { let q = p * 0.42 + vec3f(0.0, -frame.time * 0.05, frame.time * 0.03);
  return vec3f(textureSampleLevel(noise3d, sampRepeat, q, 0.0).r, textureSampleLevel(noise3d, sampRepeat, q.yzx + 0.33, 0.0).r, textureSampleLevel(noise3d, sampRepeat, q.zxy + 0.71, 0.0).r) * 2.0 - 1.0; }

@compute @workgroup_size(64) fn simulate(@builtin(global_invocation_id) id: vec3u) {
  var i = id.x; if (i >= sim.nSorted) { i = i - sim.nSorted + sim.smallBase; if (i >= sim.smallBase + sim.nSmall) { return; } }
  var p = parts[i]; if (p.age >= p.life) { return; }
  p.age += sim.dt; if (p.age < 0.0) { parts[i].age = p.age; return; }
  let k = sim.kinds[p.kind]; let dt = sim.dt;
  if (p.turb > 0.0) { p.vel += turbulence(p.pos + p.seed * 0.8) * p.turb * dt; }
  p.vel.y -= p.grav * dt; p.vel *= exp(-p.drag * dt); var np = p.pos + p.vel * dt; p.rot += p.spin * dt;
  if (k.onHit > 0.5) {
    var hit = false; var N = vec3f(0.0, 1.0, 0.0);
    if (np.y < p.floorY && p.vel.y < 0.0) { hit = true; np.y = p.floorY + 0.002; }
    else {
      let v = (frame.view * vec4f(np, 1.0)).xyz;
      if (v.z < -0.3) { let uv = viewToUv(v); if (all(uv > vec2f(0.0)) && all(uv < vec2f(1.0))) {
        let px = vec2i(uv * frame.renderSize); let d = textureLoad(depthTex, px, 0); let z = linearZ(d);
        if (d < VM_DEPTH && -v.z > z && -v.z < z + max(0.35, length(p.vel) * dt * 1.5)) { let n = normalize(textureLoad(normalTex, px, 0).xyz + 1e-5); if (dot(n, p.vel) < 0.0) { hit = true; N = n; np = p.pos; } }
      } }
    }
    if (hit) {
      if (k.onHit < 1.5) {
        let vn = dot(p.vel, N); let h = fract(p.seed * 17.31 + p.age * 3.7); p.vel = (p.vel - N * vn) * (0.72 - 0.3 * h) - N * vn * k.bounce * (0.6 + 0.8 * h);
        p.spin *= 0.55; if (length(p.vel) < 0.35 && N.y > 0.6) { p.vel = vec3f(0.0); p.spin = 0.0; p.grav = 0.0; p.turb = 0.0; }
      } else if (k.onHit < 2.5) { p.age = p.life; }
      else { p.kind = u32(k.next); p.age = 0.0; p.life = 0.10 + 0.10 * fract(p.seed * 7.7); p.vel = vec3f(0.0); p.grav = 0.0; p.turb = 0.0; p.rot = 0.0; p.size0 = 0.010 + 0.022 * fract(p.seed * 3.3); p.size1 = p.size0 * 1.7; p.color.a = 0.45; }
    }
  }
  p.pos = np; parts[i] = p;
}

@compute @workgroup_size(64) fn light(@builtin(global_invocation_id) id: vec3u) {
  var i = id.x; if (i >= sim.nSorted) { i = i - sim.nSorted + sim.smallBase; if (i >= sim.smallBase + sim.nSmall) { return; } }
  let p = parts[i]; if (p.age >= p.life || p.age < 0.0) { return; }
  let m0 = sim.kinds[p.kind].mode; if (m0 == M_FIRE || m0 == M_MUZZLE || m0 == M_SPARK || m0 == M_HEAT || m0 == M_GLOW) { return; }
  let v = (frame.view * vec4f(p.pos, 1.0)).xyz; if (v.z > 0.5) { return; }
  let R = frame.invView[0].xyz; let U = frame.invView[1].xyz; let B = frame.invView[2].xyz;
  var e: array<vec3f, 6>; let uvw = ((p.pos - frame.probeOrigin) * frame.probeInvSpacing + 0.5) / frame.probeDims;
  let pr = textureSampleLevel(probeR, sampLinear, uvw, 0.0); let pg = textureSampleLevel(probeG, sampLinear, uvw, 0.0); let pb = textureSampleLevel(probeB, sampLinear, uvw, 0.0);
  let ax = array<vec3f, 6>(R, -R, U, -U, B, -B);
  for (var a = 0; a < 6; a++) { let q = vec4f(1.0, ax[a]); e[a] = max(vec3f(dot(pr, q), dot(pg, q), dot(pb, q)), vec3f(0.0)) * frame.giScale * PI; }
  var dom = vec3f(0.0); var domE = vec3f(0.0); let uv = clamp(viewToUv(vec3f(v.xy, min(v.z, -0.05))), vec2f(0.0), vec2f(0.999)); let m = clusters[clusterIndex(uv, max(-v.z, 0.05))];
  for (var w = 0u; w < 4u; w++) { var b = m[w]; while (b != 0u) {
    let li = w * 32u + firstTrailingBit(b); b &= b - 1u; let l = lights[li]; let q = lightAt(l, p.pos); if (max3(q.E) < 1e-3) { continue; }
    let sz2 = sq(mix(p.size0, p.size1, p.age / p.life)); let near = select(select(1.0, 0.12, (l.flags & 16u) != 0u), min(1.0, sq(q.dist / 2.0)), i32(li) == frame.heroLight); let E = q.E * near * lightShadowFast(l, p.pos + q.L * 0.05) * (q.dist * q.dist / (q.dist * q.dist + sz2 * 1.5 + 0.10)); /* a sprite is a volume: no 1/d² spike at its centre */ let x = vec3f(dot(q.L, R), dot(q.L, U), dot(q.L, B)); let s = x * x;   // squared weights sum to 1
    e[select(1, 0, x.x > 0.0)] += E * s.x; e[select(3, 2, x.y > 0.0)] += E * s.y; e[select(5, 4, x.z > 0.0)] += E * s.z; dom += x * luma(E); domE += E;
  } }
  var o: array<u32, 8>; for (var a = 0; a < 6; a++) { o[a] = packE5(e[a]); } o[6] = pack2x16snorm(octEncode(normalize(dom + vec3f(0.0, 1e-4, 1e-5)))); o[7] = packE5(domE); lit[i] = o;
}

var<workgroup> keys: array<u32, 4096>;
@compute @workgroup_size(256) fn sort(@builtin(local_invocation_index) li: u32) {   // bitonic, whole pool in one workgroup: key = depth(20) | slot(12)
  let n = sim.pow2;
  for (var i = li; i < n; i += 256u) {
    var k = 0xffffffffu; if (i < sim.nSorted) { let p = parts[i]; if (p.age < p.life && p.age >= 0.0) { let z = -(frame.view * vec4f(p.pos, 1.0)).z + sim.kinds[p.kind].occl * 0.0; k = (u32(sat(1.0 - log2(max(z, 0.05) * 20.0) / 12.0) * 1048574.0) << 12u) | i; } else { k = (0xfffffu << 12u) | i; } }
    keys[i] = k;
  }
  workgroupBarrier();
  for (var s = 2u; s <= n; s <<= 1u) { for (var h = s >> 1u; h > 0u; h >>= 1u) {
    for (var t = li; t < n / 2u; t += 256u) { let a = (t / h) * h * 2u + (t % h); let b = select(a + h, (t / h) * h * 2u + 2u * h - 1u - (t % h), h == (s >> 1u)); let x = keys[a]; let y = keys[b]; if (x > y) { keys[a] = y; keys[b] = x; } }
    workgroupBarrier(); } }
  for (var i = li; i < sim.nSorted; i += 256u) { order[i] = keys[i] & 4095u; }
}

// ───────── draw ─────────
@group(1) @binding(10) var<storage, read> rparts: array<Particle>;
@group(1) @binding(11) var<storage, read> rorder: array<u32>;
@group(1) @binding(12) var<storage, read> rlit: array<array<u32, 8>>;
@group(1) @binding(13) var atlas: texture_2d_array<f32>;
@group(1) @binding(14) var fogVol: texture_3d<f32>;
@group(1) @binding(15) var<uniform> fogp: FogParams;
@group(1) @binding(16) var sceneDepth: texture_depth_2d;
struct V {
  @builtin(position) pos: vec4f, @location(0) uv: vec2f, @location(1) @interpolate(flat) id: u32, @location(2) @interpolate(flat) fr: vec4f,   // frame a, frame b, blend, layer
  @location(3) @interpolate(flat) a: f32, @location(4) z: f32, @location(5) @interpolate(flat) ax: vec4f, @location(6) fogc: vec4f, @location(7) @interpolate(flat) life: f32, @location(8) @interpolate(flat) nz: vec3f,
};
fn vert(i: u32, vi: u32) -> V {
  var o: V; o.pos = vec4f(0.0, 0.0, -1.0, 1.0); let p = rparts[i]; if (p.age >= p.life || p.age < 0.0) { return o; }
  let k = sim.kinds[p.kind]; let t = p.age / p.life; let c = vec2f(f32(vi & 1u) * 2.0 - 1.0, f32(vi >> 1u) * 2.0 - 1.0);
  let R = frame.invView[0].xyz; let U = frame.invView[1].xyz; let B = frame.invView[2].xyz; let toCam = frame.camPos - p.pos; let dist = length(toCam);
  var size = mix(p.size0, p.size1, pow(t, p.grow)); var alpha = p.color.a * smoothstep(0.0, max(k.fadeIn, 1e-4), t) * (1.0 - smoothstep(1.0 - k.fadeOut, 1.0, t));
  // never thinner than ~1.3 render px: fade instead of flicker
  let pxW = dist * frame.projInfo.y * 2.0 * frame.invRenderSize.y; var w = size; let minW = pxW * 0.65; if (w < minW) { let c = w / minW; alpha *= clamp(select(c * c, c, k.orient == 1.0), 0.03, 1.0); w = minW; }
  var h = w * k.aspect; var X = R; var Y = U; var ctr = p.pos; var n = B; let ca = cos(p.rot); let sa = sin(p.rot);
  if (k.orient < 0.5) { X = R * ca + U * sa; Y = U * ca - R * sa; }
  else if (k.orient < 1.5) {          // stretched along motion, by real shutter time. X = long axis
    let vv = p.vel - B * dot(p.vel, B); let sp = length(vv); let d = select(normalize(p.vel + 1e-4), vv / max(sp, 1e-4), sp > 1e-3); let tc = normalize(toCam); X = d; Y = normalize(cross(tc, d)); let len = max(sp * sim.shutter * k.stretch, 0.0);
    let vis = w * k.aspect; h = w; w = vis + len * 0.5; if (k.mode == M_SPARK || k.mode == M_WATER) { alpha *= 1.0; } }
  else if (k.orient < 2.5) { let tc = normalize(vec3f(toCam.x, toCam.y * 0.25, toCam.z)); X = normalize(cross(vec3f(0.0, 1.0, 0.0), tc)); Y = normalize(vec3f(0.0, 1.0, 0.0) + X * sin(p.rot) * 0.22); if (fract(p.seed * 13.7) > 0.5) { X = -X; } }
  else if (k.orient < 3.5) { X = vec3f(ca, 0.0, sa); Y = vec3f(-sa, 0.0, ca); n = vec3f(0.0, 1.0, 0.0); }
  else if (k.orient < 4.5) {          // jet: anchored at its left edge, axis = vel, rolls to face the camera; collapses when seen end-on
    let d = normalize(p.vel + 1e-4); let s = cross(normalize(toCam), d); let sl = length(s); X = d; Y = s / max(sl, 1e-3) * select(-1.0, 1.0, fract(p.seed * 5.3) > 0.5); alpha *= smoothstep(0.12, 0.45, sl); ctr += d * w; }
  else { let a1 = p.rot; let axis = normalize(vec3f(sin(p.seed * 40.0), cos(p.seed * 71.0), sin(p.seed * 93.0 + 1.0)) + 0.01); let q = basis(axis); X = q[0] * cos(a1) + q[1] * sin(a1); Y = normalize(cross(axis * 0.55 + q[1] * cos(a1) * 0.8, X)); n = cross(X, Y); if (p.vel.y == 0.0 && p.grav == 0.0) { X = normalize(vec3f(X.x, 0.0, X.z) + 1e-3); Y = cross(vec3f(0.0, 1.0, 0.0), X); n = vec3f(0.0, 1.0, 0.0); } }
  let P = ctr + X * c.x * w + Y * (c.y + k.pivotY) * h; let clip = frame.viewProj * vec4f(P, 1.0);
  if (alpha < 0.002) { return o; }
  o.pos = clip; o.z = clip.w; o.uv = vec2f(c.x, -c.y) * 0.5 + 0.5; o.id = i;
  // flipbook
  var f = 0.0; let rnd = fract(p.seed * 91.7); if (k.fps > 0.0) { f = rnd * k.frames + p.age * k.fps * (0.85 + 0.3 * fract(p.seed * 7.1)); } else if (k.fps > -0.5) { f = pow(t, 0.72) * (k.frames - 1.01); } else { f = floor(rnd * k.frames); }
  let fa = floor(f); var fb = fa + 1.0; if (k.fps > 0.0) { fb = fb % k.frames; } else { fb = min(fb, k.frames - 1.0); }
  o.fr = vec4f((fa % k.frames) + k.first, fb + k.first, f - fa, k.layer);
  o.a = alpha * smoothstep(0.10, 0.10 + min(0.5, size * 0.8 + 0.05), dist); o.ax = vec4f(dot(X, R), dot(X, U), dot(Y, R), dot(Y, U)); o.life = t; o.nz = vec3f(dot(n, R), dot(n, U), dot(n, B)); if (o.nz.z < 0.0) { o.nz = -o.nz; }
  let ndc = clip.xy / max(clip.w, 0.01); o.fogc = fogLookup(fogp, fogVol, vec2f(ndc.x * 0.5 + 0.5, 0.5 - ndc.y * 0.5), max(clip.w, 0.01));
  return o;
}
@vertex fn vsSorted(@builtin(vertex_index) vi: u32, @builtin(instance_index) ii: u32) -> V { return vert(rorder[ii], vi); }
@vertex fn vsSmall(@builtin(vertex_index) vi: u32, @builtin(instance_index) ii: u32) -> V { return vert(ii + sim.smallBase, vi); }

/** Planck ratios at 620/540/455 nm: red-hot → yellow-white. x is a relative temperature 0..1 */
fn blackbody(T: f32) -> vec3f { return vec3f(1.0, 1.99 * exp(-3438.0 / T), 4.70 * exp(-8415.0 / T)); }
fn six(L: array<u32, 8>, n: vec3f, wrap: f32) -> vec3f {   // irradiance towards n (camera space), 6-axis
  let a = max(n + wrap, vec3f(0.0)) / (1.0 + wrap); let b = max(-n + wrap, vec3f(0.0)) / (1.0 + wrap);
  return unpackE5(L[0]) * a.x + unpackE5(L[1]) * b.x + unpackE5(L[2]) * a.y + unpackE5(L[3]) * b.y + unpackE5(L[4]) * a.z + unpackE5(L[5]) * b.z; }
struct O { @location(0) c: vec4f, @location(1) m: vec4f };
@fragment fn fs(v: V) -> O {
  let k = sim.kinds[rparts[v.id].kind]; let p = rparts[v.id]; let cell = 1.0 / vec2f(k.cols, k.rows); let gx = dpdx(v.uv) * cell; let gy = dpdy(v.uv) * cell;
  let q = clamp(v.uv, vec2f(0.004), vec2f(0.996)); let lay = i32(v.fr.w);
  let ua = (vec2f(v.fr.x % k.cols, floor(v.fr.x / k.cols)) + q) * cell; var s = textureSampleGrad(atlas, sampLinear, ua, lay, gx, gy);
  if (k.fps > -0.5) { let ub = (vec2f(v.fr.y % k.cols, floor(v.fr.y / k.cols)) + q) * cell; s = mix(s, textureSampleGrad(atlas, sampLinear, ub, lay, gx, gy), v.fr.z); }
  let d = textureLoad(sceneDepth, vec2i(v.pos.xy), 0); let sz = select(linearZ(d), 1e4, d <= 0.0); let soft = sat((sz - v.z) / max(k.soft, 0.004)); var a = v.a * soft;
  var o: O; o.c = vec4f(0.0); o.m = vec4f(0.0); if (a < 0.002) { discard; }
  let nt = s.yz * 2.0 - 1.0; let nxy = v.ax.xy * nt.x + v.ax.zw * nt.y; var rgb = vec3f(0.0); var al = 0.0; var occ = 1.0;   // rgb premultiplied
  if (k.mode == M_SMOKE || k.mode == M_BLAST) {
    al = sat(s.a * a); if (al < 0.003) { discard; } let L = rlit[v.id]; let nz = sqrt(max(1.0 - dot(nxy, nxy), 0.02)); let th = s.a * (0.6 + 0.4 * a);
    // 6-way: side lights shaped by the baked normal, front light scatters back, back light leaks through where thin
    var e = unpackE5(L[0]) * sq(0.5 + 0.5 * nxy.x) + unpackE5(L[1]) * sq(0.5 - 0.5 * nxy.x) + unpackE5(L[2]) * sq(0.5 + 0.5 * nxy.y) + unpackE5(L[3]) * sq(0.5 - 0.5 * nxy.y);
    e += unpackE5(L[4]) * (0.30 + 0.45 * nz) + unpackE5(L[5]) * exp(-th * 3.2) * 1.5;
    let det = select(mix(0.55, 1.45, s.r), 1.0, k.mode == M_BLAST); rgb = p.color.rgb * e * det * (0.75 * INV_PI) * al;
    if (k.mode == M_BLAST) { let f = (exp(s.r * 6.18) - 1.0) / 8.0 * p.gain; rgb += f * blackbody(1250.0 + 1150.0 * sat(s.r * 1.05)) * al; }
  } else if (k.mode == M_FIRE) {
    let x = s.r; if (x < 0.02) { discard; } let T = mix(1180.0, 2150.0, x) - 180.0 * v.life; let i = pow(x, 2.6) * p.gain; rgb = blackbody(T) * p.color.rgb * i * a; al = sat(x * x * k.occl * a);
    rgb += vec3f(0.012, 0.03, 0.14) * smoothstep(0.80, 1.0, v.uv.y) * x * p.gain * 0.02 * a;
  } else if (k.mode == M_MUZZLE) {
    let x = s.r; let c = mix(blackbody(1750.0) * 1.1, vec3f(1.0, 0.80, 0.52), smoothstep(0.35, 0.95, x)); rgb = c * p.color.rgb * (pow(x, 3.2) * p.gain + pow(x, 1.6) * p.gain * 0.06) * a; al = sat(x * 0.4 * a);
  } else if (k.mode == M_LIQUID || k.mode == M_WATER) {
    if (k.orient > 2.5) { al = s.a * a; } else { al = sat(s.a * a * 1.2); } if (al < 0.004) { discard; } let L = rlit[v.id]; var nn = nxy; if (k.layer > 11.5 && k.first > 50.0) { let c = vec2f(v.uv.x, 1.0 - v.uv.y) * 2.0 - 1.0; nn = (v.ax.xy * c.x + v.ax.zw * c.y) * 0.97; } let n = normalize(vec3f(nn, sqrt(max(1.0 - dot(nn, nn), 0.04)))); let D = octDecode(unpack2x16snorm(L[6])); let E = unpackE5(L[7]); let H = normalize(D + vec3f(0.0, 0.0, 1.0));
    let fr = 0.03 + 0.55 * pow(1.0 - n.z, 4.0); let env = six(L, reflect(vec3f(0.0, 0.0, -1.0), n), 0.1) * INV_PI; let sp = E * (pow(max(dot(n, H), 0.0), 160.0) * 0.035 + pow(max(dot(n, H), 0.0), 18.0) * 0.0025);
    if (k.mode == M_LIQUID) { let ab = p.color.rgb * exp(-vec3f(1.1, 4.2, 4.6) * s.r * 1.5); let thru = E * pow(max(-D.z, 0.0), 2.0) * vec3f(0.07, 0.001, 0.001) * (1.0 - s.r * 0.7); rgb = (ab * six(L, n, 0.35) * INV_PI + env * fr * 0.05 + sp + thru * INV_PI) * al; }
    else { rgb = (env * (0.35 + fr) + sp * 2.0 + E * 0.05 * (0.4 + pow(max(-D.z, 0.0), 3.0) * 2.0)) * p.color.rgb * al; al *= 0.30; }
  } else if (k.mode == M_CHIP) {
    if (s.a < 0.35) { discard; } al = min(1.0, a * smoothstep(0.35, 0.6, s.a)); let L = rlit[v.id]; let n = normalize(vec3f(nxy, 0.0) * 0.9 + v.nz); let D = octDecode(unpack2x16snorm(L[6])); let sp = pow(max(dot(n, normalize(D + vec3f(0.0, 0.0, 1.0))), 0.0), 40.0) * p.gain; rgb = (p.color.rgb * s.r * six(L, n, 0.15) * INV_PI + unpackE5(L[7]) * sp * 0.4) * al;
  } else if (k.mode == M_GLASS) {
    if (s.a < 0.02) { discard; } let L = rlit[v.id]; let n = normalize(vec3f(nxy, 0.0) * 0.6 + v.nz); let D = octDecode(unpack2x16snorm(L[6])); let sp = pow(max(dot(n, normalize(D + vec3f(0.0, 0.0, 1.0))), 0.0), 70.0) * 5.0; al = s.a * a * 0.35; rgb = (six(L, n, 0.5) * INV_PI * vec3f(0.55, 0.75, 0.68) * s.r + unpackE5(L[7]) * sp * s.a) * a;
  } else if (k.mode == M_SPARK) {
    let c = v.uv * 2.0 - 1.0; let hd = exp(-c.y * c.y * 5.5) * smoothstep(1.0, 0.2, abs(c.x)) * mix(0.25, 1.0, sat(c.x * 0.5 + 0.5)); let T = mix(2700.0, 1150.0, pow(v.life, 0.65)); rgb = mix(blackbody(T), vec3f(1.0), 0.0) * p.color.rgb * hd * p.gain * a * mix(1.0, 0.10, v.life); al = 0.0;
  } else if (k.mode == M_MOTE) {
    let c = v.uv * 2.0 - 1.0; let r = sat(1.0 - dot(c, c)); let L = rlit[v.id]; let e = (unpackE5(L[0]) + unpackE5(L[1]) + unpackE5(L[2]) + unpackE5(L[3]) + unpackE5(L[4]) * 0.8 + unpackE5(L[5]) * 2.6) * INV_PI; let tw = 0.45 + 0.55 * sin(p.age * (2.0 + p.seed * 7.0) + p.seed * 60.0); al = r * a; rgb = p.color.rgb * e * al * tw * 0.5; al *= 0.4;
  } else if (k.mode == M_GLOW) { rgb = p.color.rgb * p.gain * s.a * a; al = 0.0; }
  else { o.m = vec4f(0.0, s.a * a, 0.0, 0.0); return o; }   // heat shimmer
  rgb = rgb * v.fogc.a + v.fogc.rgb * al; o.c = vec4f(rgb, al);
  let em = luma(rgb) * expo.value; o.m = vec4f(sat(al * k.react + em / (1.0 + em) * k.react), 0.0, 0.0, 0.0); return o;
}
@group(1) @binding(17) var<storage, read> expo: Exposure;
