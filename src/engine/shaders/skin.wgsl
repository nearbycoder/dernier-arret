struct P { src: u32, dst: u32, count: u32, pal: u32 };
@group(0) @binding(0) var<uniform> p: P;
@group(0) @binding(1) var<storage, read> pos: array<f32>;
@group(0) @binding(2) var<storage, read> attr: array<u32>;   // 6 u32 per vertex, see packVertices
fn octDecode(e: vec2f) -> vec3f { var n = vec3f(e, 1.0 - abs(e.x) - abs(e.y)); let t = max(-n.z, 0.0); n = vec3f(n.xy + select(vec2f(t), vec2f(-t), n.xy >= vec2f(0.0)), n.z); return normalize(n); }
@group(0) @binding(3) var<storage, read> jw: array<vec4u>;   // joints u16x4, weights unorm16x4
@group(0) @binding(4) var<storage, read> cur: array<vec4f>;
@group(0) @binding(5) var<storage, read> prev: array<vec4f>;
@group(0) @binding(6) var<storage, read_write> dst: array<u32>; // pos3 prev3 n2 t2
@compute @workgroup_size(64) fn main(@builtin(global_invocation_id) id: vec3u) {
  if (id.x >= p.count) { return; }
  let s = p.src + id.x; let o = (p.dst + id.x) * 10u; let v = jw[s];
  let j = vec4u(v.x & 0xffffu, v.x >> 16u, v.y & 0xffffu, v.y >> 16u) + p.pal; let w = vec4f(unpack2x16unorm(v.z), unpack2x16unorm(v.w));
  let P = vec4f(pos[s * 3u], pos[s * 3u + 1u], pos[s * 3u + 2u], 1.0);
  var a = vec4f(0.0); var b = vec4f(0.0); var c = vec4f(0.0); var pa = vec4f(0.0); var pb = vec4f(0.0); var pc = vec4f(0.0);
  for (var k = 0u; k < 4u; k++) { let W = w[k]; if (W > 0.0) { let q = j[k] * 3u; a += cur[q] * W; b += cur[q + 1u] * W; c += cur[q + 2u] * W; pa += prev[q] * W; pb += prev[q + 1u] * W; pc += prev[q + 2u] * W; } }
  let n0 = octDecode(unpack2x16snorm(attr[s * 6u])); let t0 = vec4f(octDecode(unpack2x16snorm(attr[s * 6u + 1u])), select(-1.0, 1.0, (attr[s * 6u + 5u] >> 31u) == 1u));
  let n = normalize(vec3f(dot(a.xyz, n0), dot(b.xyz, n0), dot(c.xyz, n0)) + 1e-9); let t = normalize(vec3f(dot(a.xyz, t0.xyz), dot(b.xyz, t0.xyz), dot(c.xyz, t0.xyz)) + 1e-9);
  dst[o] = bitcast<u32>(dot(a, P)); dst[o + 1u] = bitcast<u32>(dot(b, P)); dst[o + 2u] = bitcast<u32>(dot(c, P));
  dst[o + 3u] = bitcast<u32>(dot(pa, P)); dst[o + 4u] = bitcast<u32>(dot(pb, P)); dst[o + 5u] = bitcast<u32>(dot(pc, P));
  dst[o + 6u] = pack2x16snorm(n.xy); dst[o + 7u] = pack2x16snorm(vec2f(n.z, 0.0)); dst[o + 8u] = pack2x16snorm(t.xy); dst[o + 9u] = pack2x16snorm(vec2f(t.z, t0.w));
}
