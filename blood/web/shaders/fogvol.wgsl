// Froxel fog lookup for anything that draws after the fog pass. Needs <common>; declare
//   @group(1) @binding(n) var<uniform> fogp: FogParams;  and a texture_3d<f32> with the integrated volume.
struct FogParams {
  dims: vec4f,                 // xyz grid, w = 1/ln(far/near)
  range: vec4f,                // near, far, history valid, puff count
  jitter: vec4f,               // froxel jitter xyz, w = weight of history
  phase: vec4f,                // g forward, g back, forward share, hero scale
  wind: vec4f,                 // xyz noise scroll, w wisp contrast
  puffs: array<vec4f, 16>,     // xyz pos, w radius
  puffDensity: array<vec4f, 4>,
  extra: vec4f,                // x = scattering gain of world spotlights (light shafts: dust & drizzle under the hole)
  made: mat4x4f,               // un-jittered view-projection of the frame the volume in use was made in (range.z = 2: an earlier one, look it up through this)
};
fn fogW(p: FogParams, z: f32) -> f32 { return log(max(z, p.range.x) / p.range.x) * p.dims.w; }
fn fogLookup(p: FogParams, vol: texture_3d<f32>, uv: vec2f, z: f32) -> vec4f {
  let w = fogW(p, z); let v = textureSampleLevel(vol, sampLinear, vec3f(uv, w - 0.5 / p.dims.z), 0.0);
  let k = sat(w * p.dims.z);   // fade in over the first slice
  return mix(vec4f(0.0, 0.0, 0.0, 1.0), v, k);
}
