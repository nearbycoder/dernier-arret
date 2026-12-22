// Energy-conserving bloom: 13-tap down chain, tent up chain (lerp, never threshold or add).
@group(0) @binding(0) var src: texture_2d<f32>;
@group(0) @binding(1) var smp: sampler;
@vertex fn vs(@builtin(vertex_index) i: u32) -> @builtin(position) vec4f { return vec4f(f32((i << 1u) & 2u) * 2.0 - 1.0, f32(i & 2u) * 2.0 - 1.0, 0.0, 1.0); }
fn t(uv: vec2f) -> vec3f { return textureSampleLevel(src, smp, uv, 0.0).rgb; }
fn kw(c: vec3f) -> f32 { return 1.0 / (1.0 + max(c.x, max(c.y, c.z)) * 0.25); }
fn down(uv: vec2f, px: vec2f, karis: bool) -> vec3f {
  let a = t(uv + px * vec2f(-2, -2)); let b = t(uv + px * vec2f(0, -2)); let c = t(uv + px * vec2f(2, -2)); let d = t(uv + px * vec2f(-2, 0)); let e = t(uv); let f = t(uv + px * vec2f(2, 0)); let g = t(uv + px * vec2f(-2, 2)); let h = t(uv + px * vec2f(0, 2)); let i = t(uv + px * vec2f(2, 2));
  let j = t(uv + px * vec2f(-1, -1)); let k = t(uv + px * vec2f(1, -1)); let l = t(uv + px * vec2f(-1, 1)); let m = t(uv + px * vec2f(1, 1));
  let q0 = (j + k + l + m) * 0.25; let q1 = (a + b + d + e) * 0.25; let q2 = (b + c + e + f) * 0.25; let q3 = (d + e + g + h) * 0.25; let q4 = (e + f + h + i) * 0.25;
  if (karis) { let w0 = 0.5 * kw(q0); let w1 = 0.125 * kw(q1); let w2 = 0.125 * kw(q2); let w3 = 0.125 * kw(q3); let w4 = 0.125 * kw(q4); return (q0 * w0 + q1 * w1 + q2 * w2 + q3 * w3 + q4 * w4) / (w0 + w1 + w2 + w3 + w4); }
  return q0 * 0.5 + (q1 + q2 + q3 + q4) * 0.125;
}
@fragment fn first(@builtin(position) p: vec4f) -> @location(0) vec4f { let s = vec2f(textureDimensions(src)); let u = p.xy * 2.0 / s; let o = 0.9 / s;   // the wide filtering happens in the smaller mips; here 4 bilinear taps, luma-weighted against fireflies
  let a = t(u - o); let b = t(u + o); let c = t(u + vec2f(o.x, -o.y)); let d = t(u + vec2f(-o.x, o.y)); let wa = kw(a); let wb = kw(b); let wc = kw(c); let wd = kw(d); return vec4f(min((a * wa + b * wb + c * wc + d * wd) / (wa + wb + wc + wd), vec3f(400.0)), 1.0); }
@fragment fn dn(@builtin(position) p: vec4f) -> @location(0) vec4f { let s = vec2f(textureDimensions(src)); return vec4f(down(p.xy * 2.0 / s, 1.0 / s, false), 1.0); }
@fragment fn up(@builtin(position) p: vec4f) -> @location(0) vec4f {
  let s = vec2f(textureDimensions(src)); let uv = p.xy * 0.5 / s; let r = 0.55 / s;   // 3×3 tent folded into 4 bilinear taps
  return vec4f((t(uv + r) + t(uv - r) + t(uv + vec2f(r.x, -r.y)) + t(uv + vec2f(-r.x, r.y))) * 0.25, 1.0);
}
