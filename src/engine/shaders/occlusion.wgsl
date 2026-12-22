// farthest linear depth per 16×16 tile. Sky and the viewmodel never occlude (the gun moves too fast).
struct Out { w: f32, near: f32, a: f32, b: f32, z: array<f32> };
@group(0) @binding(0) var depth: texture_depth_2d;
@group(0) @binding(1) var<storage, read_write> o: Out;
var<workgroup> far: atomic<u32>;
@compute @workgroup_size(8, 8) fn main(@builtin(workgroup_id) g: vec3u, @builtin(local_invocation_id) l: vec3u, @builtin(local_invocation_index) li: u32) {
  let mx = textureDimensions(depth) - 1u; let p = g.xy * 16u + l.xy * 2u; var d = 1.0;
  for (var i = 0u; i < 4u; i++) { let v = textureLoad(depth, min(p + vec2u(i & 1u, i >> 1u), mx), 0); d = min(d, select(v, 0.0, v > 0.9)); }
  atomicMax(&far, bitcast<u32>(select(1e6, o.near / d, d > 0.0))); workgroupBarrier();
  if (li == 0u) { o.z[g.y * u32(o.w) + g.x] = bitcast<f32>(atomicLoad(&far)); }
}
