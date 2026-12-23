struct Inst { m0: vec4f, m1: vec4f, m2: vec4f, p0: vec4f, p1: vec4f, p2: vec4f, tint: vec4f, emissive: f32, blood: f32, dissolve: f32, bits: u32 };
@group(0) @binding(0) var<uniform> vp: mat4x4f;
@group(1) @binding(0) var<storage, read> insts: array<Inst>;
@group(1) @binding(1) var<storage, read> visible: array<u32>;
struct Mat { base: vec4f, emissive: vec3f, nScale: f32, metallic: f32, rough: f32, occ: f32, cutoff: f32, uvScale: vec2f, kind: u32, flags: u32, wet: f32, grime: f32, detailScale: f32, transl: f32 };
@group(2) @binding(0) var<uniform> mat: Mat;
@group(2) @binding(1) var tBase: texture_2d<f32>;
@group(2) @binding(6) var sMat: sampler;
fn xf(id: u32, p: vec3f) -> vec4f { let I = insts[id]; let q = vec4f(p, 1.0); return vp * vec4f(dot(I.m0, q), dot(I.m1, q), dot(I.m2, q), 1.0); }
@vertex fn vs(@location(0) p: vec3f, @builtin(instance_index) ii: u32) -> @builtin(position) vec4f { return xf(visible[ii], p); }
struct V { @builtin(position) c: vec4f, @location(0) uv: vec2f };
@vertex fn vsm(@location(0) p: vec3f, @location(4) uv: vec2f, @builtin(instance_index) ii: u32) -> V { var o: V; o.c = xf(visible[ii], p); o.uv = uv * mat.uvScale; return o; }
@fragment fn fsm(v: V) { if (textureSample(tBase, sMat, v.uv).a * mat.base.a < mat.cutoff) { discard; } }
