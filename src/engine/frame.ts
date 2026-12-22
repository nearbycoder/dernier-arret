// Types shared between the renderer core and pluggable passes. Owner: engine-core. See docs/ENGINE.md
import type { CameraState, EmitterHandle, EmitterName, FxName, FxOpts, PostParams, Quality, Vec3 } from '../contracts.ts';
export type ResName = 'depth' | 'albedo' | 'normal' | 'orm' | 'velocity' | 'gi' | 'hdr' | 'hdr2' | 'prevLit' | 'prevDepth' | 'linZ';
export interface Resources {
  readonly tex: Record<ResName, GPUTexture>;
  /** cached default view (depth: depth-only) */
  view(name: ResName): GPUTextureView;
}
export interface GpuTimerLike { pass(name: string): (GPURenderPassTimestampWrites & GPUComputePassTimestampWrites) | undefined; }
export interface PassContext {
  device: GPUDevice; swapFormat: GPUTextureFormat; hdrOutput: boolean; quality: Quality;
  hasF16: boolean; hasSubgroups: boolean; hasFloat32Filterable: boolean;
  width: number; height: number;   // allocated size of render-size targets; what is drawn may be less (FrameInfo.width)
  outW: number; outH: number;      // canvas size
  sceneBGL: GPUBindGroupLayout;    // group 0
  res: Resources;
  post: PostParams; camera: CameraState; timer: GpuTimerLike;
  /** resolves #include <file>, #ifdef NAME/#else/#endif from `defines` */
  shader(code: string, label: string, defines?: string[]): GPUShaderModule;
  samplers: { linear: GPUSampler; repeat: GPUSampler; point: GPUSampler };
  noise3d: GPUTexture; blueNoise: GPUTexture;
}
export interface FrameInfo {
  index: number; dt: number; realDt: number; time: number; realTime: number;
  sceneBG: GPUBindGroup; res: Resources; camera: CameraState; post: PostParams;
  /** drawn part of the render-size targets this frame (dynamic resolution): set the viewport to it */ width: number; height: number;
  /** current image; passes may replace it */
  color: GPUTexture;
  /** the render-res HDR texture that is not `color` */
  otherHdr(): GPUTexture;
  swapView: GPUTextureView;
  jitter: [number, number];        // render px
  cameraCut: boolean;
  fogVolume: GPUTextureView | null;   // set by fog (3D, rgb inscatter a transmittance) for particles
  fogParams: GPUBuffer | null;        // set by fog if particles need it
  exposureBuffer: GPUBuffer | null;   // set by exposure
  bloom: GPUTextureView | null;       // set by bloom
}
export interface Pass { readonly name: string; init(ctx: PassContext): void | Promise<void>; resize(ctx: PassContext): void; encode(enc: GPUCommandEncoder, frame: FrameInfo): void; }
export interface ParticlesPassLike extends Pass { emit(name: FxName, pos: Vec3, opts?: FxOpts): void; addEmitter(name: EmitterName, pos: Vec3, opts?: FxOpts): EmitterHandle; clear?(): void; }
export interface LensPassLike extends Pass { distort(ndc: [number, number]): [number, number]; }
export interface TaaPassLike extends Pass { reset?(): void; }
