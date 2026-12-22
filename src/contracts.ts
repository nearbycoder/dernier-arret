// Shared typed contract between all modules. Owner: lead. Additive changes OK (append optional fields); never rename/remove.
export type Vec3 = [number, number, number];
export type Quat = [number, number, number, number]; // x y z w
export type Mat4 = Float32Array; // column-major 4x4
export type SurfaceKind = 'concrete' | 'tile' | 'metal' | 'glass' | 'wood' | 'water' | 'dirt' | 'flesh' | 'cloth' | 'plastic';

/* ───────────────────────── ENGINE ───────────────────────── */
import type { GltfModel } from './engine/gltf.ts';

export interface ModelInstance {
  readonly model: GltfModel;
  /** World transform. Mutate then call `touch()`; the engine keeps the previous frame's for motion vectors. */
  transform: Mat4;
  touch(): void;
  /** Model-space matrix of every glTF node (nodes*16). null = rest pose. Skins and rigid node animation both use it. */
  pose: Float32Array | null;
  visible: boolean;
  castShadow: boolean;
  layer: 'world' | 'viewmodel'; // viewmodel: depth-remapped so it never clips into walls
  tint: [number, number, number, number]; // multiplies base colour; a = extra roughness bias
  emissiveBoost: number;                  // multiplies emissive textures (default 1)
  /** Bind-pose-space spheres xyz+radius (max 12). Shader paints a wet gore crater. */
  wounds: Float32Array | null;
  /** 0..1 blood soak; 0..1 dissolve/burn */
  bloodiness: number; dissolve: number;
}

export type LightType = 'point' | 'spot' | 'rect';
export type FlickerKind = 'none' | 'fluoro' | 'broken' | 'fire' | 'pulse';
export interface LightDesc {
  type: LightType; pos: Vec3; dir?: Vec3;          // dir = direction light travels
  color: Vec3; intensity: number;                  // linear RGB; candela (point/spot), nits-ish (rect)
  range: number; inner?: number; outer?: number;   // cone half-angles, radians
  size?: [number, number]; right?: Vec3;           // rect lights (fluorescent tubes = long thin rect)
  shadow?: 'none' | 'static' | 'dynamic';          // static = cached map + dynamic casters composited
  volumetric?: number;                             // 0..1 contribution to froxel fog
  flicker?: FlickerKind; flickerSeed?: number;
  group?: number;                                  // GI group (0 stable, 1 flicker, 2 emergency red, 3 fire)
}
export interface LightHandle { desc: LightDesc; enabled: boolean; /** runtime multiplier */ gain: number; remove(): void; }

export type FxName =
  | 'muzzle' | 'muzzle_smoke' | 'tracer' | 'impact_concrete' | 'impact_tile' | 'impact_metal' | 'impact_glass' | 'impact_wood' | 'impact_water' | 'impact_dirt'
  | 'blood_spray' | 'blood_mist' | 'gib_burst' | 'head_pop' | 'explosion' | 'sparks_burst' | 'dust_fall' | 'splash' | 'powerup_burst' | 'electric_arc';
export type EmitterName = 'fire' | 'fire_small' | 'fire_oil' | 'embers' | 'smoke_column' | 'steam' | 'drip' | 'rain_shaft' | 'dust_motes' | 'sparks_broken' | 'blood_jet' | 'paper_drift' | 'flies' | 'powerup_glow';
export interface FxOpts { dir?: Vec3; normal?: Vec3; scale?: number; color?: Vec3; count?: number; end?: Vec3; velocity?: Vec3; }
export interface EmitterHandle { pos: Vec3; dir: Vec3; gain: number; remove(): void; }

export type DecalKind = 'bullet_concrete' | 'bullet_tile' | 'bullet_metal' | 'bullet_glass' | 'bullet_wood' | 'blood_splat' | 'blood_drip' | 'blood_pool' | 'blood_smear' | 'scorch' | string /* any name in decals/atlas.json */;
export interface DecalSpawn { kind: DecalKind; pos: Vec3; normal: Vec3; size: number | Vec3 /* w,h,depth */; rot?: number; life?: number; color?: Vec3; opacity?: number; growTime?: number; }

export interface PostParams {
  exposureBias: number; damage: number /*0..1 blood vignette + desat*/; glitch: number /*0..1 bodycam digital corruption*/;
  flash: number /*white/yellow hit flash*/; slowmo: number /*0..1 look*/; fisheye: number /*0..1, default 1*/; grain: number; chroma: number; focusBlur: number /*menu DoF 0..1*/;
  hdrOutput: boolean; bodycam: boolean /*overlay look on/off*/; saturation: number; tint: Vec3;
}
export interface CameraState { pos: Vec3; quat: Quat; fovY: number; near: number; /** set by engine */ view: Mat4; proj: Mat4; viewProj: Mat4; }

export type Quality = 'low' | 'medium' | 'high' | 'ultra';
export interface EngineStats { fps: number; cpuMs: number; gpuMs: number; passes: Record<string, number>; draws: number; tris: number; instances: number; lights: number; renderW: number; renderH: number; outW: number; outH: number; }

export interface Engine {
  device: GPUDevice; canvas: HTMLCanvasElement; camera: CameraState; post: PostParams; stats: EngineStats;
  loadModel(url: string): Promise<GltfModel>;                 // cached by url
  addInstance(model: GltfModel, opts?: Partial<Pick<ModelInstance, 'transform' | 'layer' | 'castShadow' | 'visible' | 'tint'>>): ModelInstance;
  removeInstance(i: ModelInstance): void;
  addLight(d: LightDesc): LightHandle;
  spawnDecal(d: DecalSpawn): void; clearDynamicDecals(): void;
  emit(name: FxName, pos: Vec3, opts?: FxOpts): void;
  addEmitter(name: EmitterName, pos: Vec3, opts?: FxOpts): EmitterHandle;
  loadLevel(url: string, onProgress?: (f: number, label: string) => void): Promise<LevelData>;
  /** GI irradiance estimate at a point (luma) — used by gameplay/audio/UI if wanted. */
  setQuality(q: Quality): void; quality: Quality; renderScale: number;
  resize(): void;
  /** dt = scaled sim time, realDt = wall time */
  render(dt: number, realDt: number): void;
  worldToScreen(p: Vec3): { x: number; y: number; visible: boolean }; // CSS px, INCLUDING lens distortion
}

/* ───────────────────────── LEVEL (public/assets/level/level.json) ───────────────────────── */
export interface LevelInstance { glb: string; pos: Vec3; rot: Quat; scale: number | Vec3; castShadow?: boolean; surface?: SurfaceKind; name?: string; }
export interface LevelLight extends LightDesc { name: string; /** realtime=true: engine evaluates direct light; lightmap holds only its bounce. false: fully baked, engine adds nothing (specular from probes). */ realtime: boolean; }
export interface LevelDecal { kind: string; pos: Vec3; normal: Vec3; size: Vec3; rot: number; opacity?: number; color?: Vec3; }
export interface LevelEmitter { name: EmitterName; pos: Vec3; dir?: Vec3; scale?: number; }
export interface SpawnPoint { id: string; pos: Vec3; yaw: number; kind: 'tunnel' | 'corridor' | 'climb' | 'window' | 'floor' | 'train'; zone: string; }
export interface LevelData {
  name: string;
  /** lightmapped static meshes; TEXCOORD_1 is the lightmap UV into `page` */
  statics: { glb: string; page: number }[];
  lightmaps: { page: number; group: number; url: string; /* .bct */ scale: number }[];
  instances: LevelInstance[]; lights: LevelLight[]; decals: LevelDecal[]; emitters: LevelEmitter[];
  probes: { url: string; origin: Vec3; spacing: Vec3; dims: [number, number, number]; groups: number }; // see docs/CONTRACT.md
  reflections: { url: string; pos: Vec3; boxMin: Vec3; boxMax: Vec3 }[];
  water: { y: number; min: [number, number]; max: [number, number] }[];
  fog: { density: number; color: Vec3; heightFalloff: number; baseY: number };
  collision: string; nav: string;
  spawns: SpawnPoint[]; playerSpawn: { pos: Vec3; yaw: number }; pickups: { pos: Vec3; yaw: number; kind: string }[];
  shots: { name: string; pos: Vec3; yaw: number; pitch: number; fov?: number }[]; // beauty cameras (menu + QA)
}

/* ───────────────────────── PHYSICS ───────────────────────── */
export interface RayHit { pos: Vec3; normal: Vec3; dist: number; surface: SurfaceKind; }
export interface PhysicsWorld {
  raycast(o: Vec3, d: Vec3, max: number): RayHit | null;
  /** Swept slide-and-step capsule. pos = feet. */
  moveCapsule(pos: Vec3, radius: number, height: number, delta: Vec3, stepHeight?: number): { pos: Vec3; grounded: boolean; groundNormal: Vec3; surface: SurfaceKind; hitWall: boolean };
  /** Pushes a sphere out of the world, returns corrected pos + contact normal (ragdolls, casings, gibs). */
  collideSphere(p: Vec3, r: number): { pos: Vec3; normal: Vec3; surface: SurfaceKind } | null;
  groundHeight(x: number, z: number, fromY: number): number | null;
  lineOfSight(a: Vec3, b: Vec3): boolean;
}
export interface NavField {
  /** direction to walk (xz unit) from p toward current target; dist along path; null if unreachable */
  sample(p: Vec3): { dir: [number, number]; dist: number; /** (gameplay) set when p is at/near a traversal link the path wants to take: walk to `from`, play the anim, end at `to` */ link?: { kind: 'climb' | 'drop'; from: Vec3; to: Vec3; /** what is being crossed, when it is not a plain ledge */ via?: 'vault' | 'gate' | 'window' } } | null;
  setTarget(p: Vec3): void; // cheap; recomputed incrementally
  walkable(x: number, z: number): boolean; height(x: number, z: number): number;
}

/* ───────────────────────── GAME ───────────────────────── */
export type HitZone = 'head' | 'neck' | 'torso' | 'gut' | 'arm_l' | 'arm_r' | 'leg_l' | 'leg_r';
export type WeaponId = 'pistol' | 'shotgun' | 'smg' | 'rifle';
export type ZombieKind = 'walker' | 'runner' | 'brute' | 'crawler' | 'screamer' | 'burning';
export interface ZombieRayHit { zombie: number; zone: HitZone; pos: Vec3; normal: Vec3; dist: number; node: number; }
export interface DamageInfo { hit: ZombieRayHit; damage: number; dir: Vec3; impulse: number; weapon: WeaponId | 'grenade' | 'fire' | 'melee' | 'env'; distance: number; }
export interface ZombieSystem {
  init(ctx: GameContext): Promise<void>;
  spawn(kind: ZombieKind, at: SpawnPoint | Vec3, opts?: { health?: number; speed?: number; damage?: number }): number;
  update(dt: number): void;
  raycast(o: Vec3, d: Vec3, max: number): ZombieRayHit | null;
  /** all zombies along the ray sorted by distance (penetration) */
  raycastAll(o: Vec3, d: Vec3, max: number): ZombieRayHit[];
  damage(info: DamageInfo): { killed: boolean; dealt: number };
  explode(pos: Vec3, radius: number, damage: number): number; // returns kills
  alive(): number; positions(): { id: number; kind: ZombieKind; pos: Vec3; hp: number }[]; clear(): void;
  /** (gameplay, optional) global locomotion multiplier: last-zombies hunt = 1.6, normal = 1 */ setSpeedScale?(mult: number): void;
  /** (gameplay, optional) silently delete a stuck, unseen zombie so the director can respawn it; no kill event */ remove?(id: number): void;
}
export interface InputState {
  move: [number, number]; look: [number, number] /* accumulated mouse px since last frame */; fire: boolean; firePressed: boolean; aim: boolean; reload: boolean; melee: boolean; grenade: boolean; interact: boolean; flashlight: boolean;
  sprint: boolean; crouch: boolean; jump: boolean; weaponSlot: number /* 0 none, 1..4 */; wheel: number; pause: boolean; locked: boolean;
}
export interface PlayerState {
  pos: Vec3; vel: Vec3; yaw: number; pitch: number; eye: Vec3; hp: number; maxHp: number; grounded: boolean; sprinting: boolean; crouching: boolean; moving: number /*0..1 speed fraction*/; adsT: number; alive: boolean; surface: SurfaceKind; recoilKick: [number, number]; flashlightOn: boolean; /** (gameplay) 0 = not mantling, else 0..1 progress of a ledge climb: lower the weapon */ mantle?: number;
}
export interface WeaponSystem {
  init(ctx: GameContext): Promise<void>; update(dt: number): void;
  current: WeaponId; owned: WeaponId[]; ammo(): { mag: number; magSize: number; reserve: number; };
  give(w: WeaponId): void; addAmmo(w: WeaponId | 'all', n?: number): void; select(w: WeaponId): void; reset(): void;
  /** gameplay modifiers (powerups) */ mods: { damage: number; fireRate: number; infiniteAmmo: boolean; reloadSpeed: number };
  grenades: number;
}
export type PowerupKind = 'instakill' | 'double' | 'maxammo' | 'nuke' | 'medkit' | 'rapid';
export type GamePhase = 'boot' | 'menu' | 'playing' | 'paused' | 'dying' | 'results';
export interface RunStats { score: number; wave: number; kills: number; headshots: number; shots: number; hits: number; bestCombo: number; bestMultikill: number; timeSec: number; }
export interface LeaderboardEntry extends RunStats { name: string; date: string; }

export interface GameEvents {
  phase: { phase: GamePhase; prev: GamePhase };
  shot: { weapon: WeaponId; pos: Vec3; dir: Vec3; mag: number; reserve: number; ads: boolean };
  dryfire: { weapon: WeaponId };
  reload: { weapon: WeaponId; stage: 'start' | 'magOut' | 'magIn' | 'bolt' | 'shellIn' | 'pump' | 'end'; pos: Vec3 };
  weaponSwitch: { from: WeaponId | null; to: WeaponId };
  weaponGiven: { weapon: WeaponId };
  casing: { pos: Vec3; surface: SurfaceKind; weapon: WeaponId };
  impact: { pos: Vec3; normal: Vec3; surface: SurfaceKind; weapon: WeaponId };
  explosion: { pos: Vec3; radius: number };
  melee: { pos: Vec3; hit: boolean };
  zombieHit: { id: number; kind: ZombieKind; zone: HitZone; damage: number; pos: Vec3; dir: Vec3; weapon: DamageInfo['weapon']; killed: boolean };
  zombieKill: { id: number; kind: ZombieKind; zone: HitZone; pos: Vec3; weapon: DamageInfo['weapon']; distance: number; dismember?: HitZone; airborne?: boolean };
  zombieVoice: { id: number; kind: ZombieKind; voice: 'idle' | 'aggro' | 'attack' | 'hurt' | 'death' | 'scream'; pos: Vec3 };
  zombieStep: { id: number; pos: Vec3; surface: SurfaceKind; heavy: boolean };
  bodyFall: { pos: Vec3; speed: number; surface: SurfaceKind };
  playerHit: { damage: number; hp: number; dir: Vec3; from: number };
  playerHeal: { hp: number };
  playerDeath: { pos: Vec3 };
  step: { pos: Vec3; surface: SurfaceKind; sprint: boolean; foot: 0 | 1 };
  land: { speed: number; surface: SurfaceKind };
  waveStart: { wave: number; count: number; title: string; special?: string };
  waveClear: { wave: number; bonus: number; accuracy: number };
  intermission: { seconds: number; nextWave: number };
  /** one line item of points; `pos` = world anchor for the floating number */
  score: { delta: number; total: number; label: string; pos?: Vec3; tier: 0 | 1 | 2 | 3 };
  combo: { mult: number; chain: number; window: number /*sec*/; left: number };
  comboEnd: { mult: number; chain: number };
  /** animated kill reward (medal/ticket punch) */
  reward: { id: string; title: string; subtitle?: string; points: number; tier: 1 | 2 | 3; pos?: Vec3 };
  powerupSpawn: { id: number; kind: PowerupKind; pos: Vec3 };
  powerupTake: { kind: PowerupKind; duration: number; pos: Vec3 };
  powerupEnd: { kind: PowerupKind };
  announce: { text: string; sub?: string; tier: number };
  slowmo: { scale: number; seconds: number };
  lightsFlicker: { strength: number; seconds: number };
  results: { stats: RunStats; rank: number };
}
export interface EventBus { on<K extends keyof GameEvents>(k: K, f: (e: GameEvents[K]) => void): () => void; emit<K extends keyof GameEvents>(k: K, e: GameEvents[K]): void; }

export interface GameTime { t: number; dt: number; realDt: number; scale: number; frame: number; }
export interface GameSettings { quality: Quality; sensitivity: number; fov: number; masterVolume: number; musicVolume: number; sfxVolume: number; invertY: boolean; renderScale: number; bodycam: boolean; motion: number /*head-bob/shake 0..1*/; gore: boolean; hdr: boolean; showFps: boolean; }
export interface GameContext {
  engine: Engine; level: LevelData; physics: PhysicsWorld; nav: NavField; events: EventBus; input: InputState; time: GameTime; player: PlayerState;
  weapons: WeaponSystem; zombies: ZombieSystem; settings: GameSettings; phase: GamePhase; stats: RunStats; rng: () => number;
  /** (gameplay) the ONLY way to damage the player: applies armour/god/iframes, subtracts hp, then emits `playerHit`. dir = unit, from attacker towards player. from = zombie id, -1 = environment */
  hurtPlayer?: (damage: number, dir: Vec3, from: number) => void;
}
export interface GameActions { start(): void; resume(): void; pause(): void; restart(): void; quitToMenu(): void; submitScore(name: string): Promise<{ rank: number; board: LeaderboardEntry[] }>; leaderboard(): Promise<LeaderboardEntry[]>; applySettings(s: Partial<GameSettings>): void; requestLock(): void; }
export interface UISystem { init(ctx: GameContext, actions: GameActions, root: HTMLElement): Promise<void>; bootProgress(f: number, label: string): void; bootError(msg: string): void; /** first visit to the hosted game: says how much will be downloaded, resolves on the player's click */ bootGate(megabytes: number): Promise<void>; update(realDt: number): void; }
export interface AudioSystem { init(ctx: GameContext): Promise<void>; unlock(): void; /* first user gesture */ update(dt: number): void; }
