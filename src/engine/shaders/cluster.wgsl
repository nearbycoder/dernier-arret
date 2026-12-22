#include <common>
@group(1) @binding(0) var<storage, read_write> outC: array<vec4u>;
@group(1) @binding(1) var<storage, read> L: array<Light>;
@group(1) @binding(2) var<uniform> F: Frame;
@compute @workgroup_size(4, 4, 4) fn main(@builtin(global_invocation_id) id: vec3u) {
  if (id.x >= CLUSTER_X || id.y >= CLUSTER_Y || id.z >= CLUSTER_Z) { return; }
  let zs = F.clusterZ; let z0 = select(exp2((f32(id.z) - zs.y) / zs.x), 0.0, id.z == 0u); let z1 = select(exp2((f32(id.z + 1u) - zs.y) / zs.x), 1000.0, id.z == CLUSTER_Z - 1u);
  let g = vec2f(f32(CLUSTER_X), f32(CLUSTER_Y)); let a = vec2f(id.xy) / g; let b = vec2f(id.xy + 1u) / g; let lo = vec2f(a.x, 1.0 - b.y) * 2.0 - 1.0; let hi = vec2f(b.x, 1.0 - a.y) * 2.0 - 1.0;
  let t = F.projInfo.xy; let l0 = min(lo * t * z0, lo * t * z1); let h0 = max(hi * t * z0, hi * t * z1); let mn = vec3f(l0, -z1); let mx = vec3f(h0, -z0); let cc = (mn + mx) * 0.5; let cr = length(mx - mn) * 0.5;
  var m = vec4u(0u);
  for (var i = 0u; i < F.lightCount; i++) { let l = L[i]; let p = (F.view * vec4f(l.pos, 1.0)).xyz; let q = clamp(p, mn, mx) - p; if (dot(q, q) > l.range * l.range || max(l.color.x, max(l.color.y, l.color.z)) <= 0.0) { continue; }
    if (l.kind == 1u && cr < 200.0) { let dv = (F.view * vec4f(l.dir, 0.0)).xyz; let v = cc - p; let along = dot(v, dv); let s2 = sqrt(max(1.0 - l.cosOuter * l.cosOuter, 0.0)); let dist = l.cosOuter * sqrt(max(dot(v, v) - along * along, 0.0)) - along * s2; if (dist > cr || along < -cr) { continue; } }
    m[i / 32u] |= 1u << (i % 32u); }
  outC[id.x + CLUSTER_X * (id.y + CLUSTER_Y * id.z)] = m;
}
