#include <common>
@group(1) @binding(0) var src: texture_depth_2d;
@group(1) @binding(1) var srcM: texture_2d<f32>;
@group(1) @binding(2) var dst: texture_storage_2d<r32float, write>;
@compute @workgroup_size(8, 8) fn first(@builtin(global_invocation_id) id: vec3u) { let d = textureLoad(src, id.xy, 0); textureStore(dst, id.xy, vec4f(select(linearZ(d), 5000.0, d <= 0.0))); }
// checkerboard min/max keeps both edges represented at half res
@compute @workgroup_size(8, 8) fn down(@builtin(global_invocation_id) id: vec3u) { let p = vec2i(id.xy) * 2; let m = vec2i(textureDimensions(srcM)) - 1;
  let a = textureLoad(srcM, min(p, m), 0).x; let b = textureLoad(srcM, min(p + vec2i(1, 0), m), 0).x; let c = textureLoad(srcM, min(p + vec2i(0, 1), m), 0).x; let d = textureLoad(srcM, min(p + vec2i(1, 1), m), 0).x;
  textureStore(dst, id.xy, vec4f(min(min(a, b), min(c, d)))); }
