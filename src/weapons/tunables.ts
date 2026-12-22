import type { Vec3, WeaponId } from '../contracts.ts';
/** Everything a designer may want to touch. Live-editable: `__weapons.defs` / `__weapons.motion` in the console, or the sliders on /src/weapons/test.html. */
export interface WeaponDef {
  label: string; auto: boolean; rpm: number; mag: number; reserve: number; maxReserve: number; chamber: boolean /* +1 on tactical reload */;
  damage: number; pellets: number; falloff: [near: number, far: number, minMul: number]; penetration: number /* extra zombies */; penMul: number; impulse: number;
  spreadHip: number; spreadAds: number; spreadMove: number; bloom: number; bloomMax: number; bloomDecay: number; // degrees
  weight: number;               // 0.6 light … 1.6 heavy: lag, sway, ADS time, sprint-out
  adsTime: number; hip: Vec3; hipRot: Vec3 /* deg pitch,yaw,roll: how the gun is presented to the lens at the hip; shots and light stay on the aim */; ads: Vec3 /* trigger position in camera space; y is derived from the sight height */; adsDrop: number /* m the sight line sits below the lens axis */; adsFov: number;
  kick: { pitch: number; yaw: number; roll: number; back: number; up: number }; // impulse: deg peak-ish / metres
  climb: number; pattern: [number, number][]; // permanent aim climb (deg) × learnable (yaw,pitch) steps
  spring: { up: number; w: number; z: number; push: number }; // rad/s: snap up, return, damping ratio, shove along the barrel
  pivot: Vec3;                                // what the gun turns about, root space: wrists for a handgun, butt in the shoulder for long guns
  cam: { kick: number; vib: number; back: number }; flash: number; smoke: number; casing: 'pistol' | 'rifle' | 'shell'; eject: Vec3 /* m/s right, up, back */;
  meleeTime: number; shoulder: [hip: Vec3, ads: Vec3] /* right-shoulder offset, mirrored for the left */; retractLen: number; sprint: { pos: Vec3; rot: Vec3 }; // rot = pitch,yaw,roll deg
}
export const DEFS: Record<WeaponId, WeaponDef> = {
  pistol: { label: 'P-15', auto: false, rpm: 420, mag: 15, reserve: 75, maxReserve: 150, chamber: true, damage: 36, pellets: 1, falloff: [14, 45, 0.55], penetration: 0, penMul: 0.5, impulse: 2.2,
    spreadHip: 0.55, spreadAds: 0.12, spreadMove: 0.9, bloom: 0.35, bloomMax: 1.6, bloomDecay: 5, weight: 0.65, adsTime: 0.16, hip: [0.058, -0.074, -0.275], hipRot: [2.5, 17, -9], ads: [0.002, 0, -0.33], adsDrop: 0.008, adsFov: 0.86,
    kick: { pitch: 9.5, yaw: 1.3, roll: 2.6, back: 0.017, up: 0.006 }, climb: 0.34, pattern: [[0.15, 1], [-0.2, 1], [0.25, 0.9], [0.1, 1.05], [-0.3, 0.95]], spring: { up: 40, w: 17, z: 0.6, push: 44 }, pivot: [0, -0.06, 0.085], cam: { kick: 0.55, vib: 0.3, back: 0.004 }, flash: 0.8, smoke: 0.06, casing: 'pistol', eject: [1.9, 1.5, 0.5], meleeTime: 0.55, shoulder: [[0, 0, 0], [0, -0.03, 0]], retractLen: 0.3,
    sprint: { pos: [-0.02, -0.03, 0.06], rot: [-30, 12, 6] } },
  shotgun: { label: 'CHEVROTINE 12', auto: false, rpm: 78, mag: 7, reserve: 28, maxReserve: 56, chamber: false, damage: 17, pellets: 9, falloff: [7, 24, 0.3], penetration: 1, penMul: 0.6, impulse: 7.5,
    spreadHip: 3.4, spreadAds: 2.5, spreadMove: 0.6, bloom: 0, bloomMax: 0, bloomDecay: 5, weight: 1.45, adsTime: 0.26, hip: [0.066, -0.14, -0.3], hipRot: [1, 8, -5], ads: [0.0025, 0, -0.27], adsDrop: 0.010, adsFov: 0.88,
    kick: { pitch: 10.5, yaw: 1.8, roll: 3.4, back: 0.07, up: 0.01 }, climb: 1.25, pattern: [[0.35, 1], [-0.25, 1.05], [0.3, 0.95]], spring: { up: 30, w: 9.5, z: 0.7, push: 26 }, pivot: [0, -0.05, 0.3], cam: { kick: 1.5, vib: 0.75, back: 0.013 }, flash: 1.45, smoke: 0.22, casing: 'shell', eject: [2.3, 1.2, 0.5], meleeTime: 0.62, shoulder: [[0.04, -0.12, 0.16], [0.04, -0.13, 0.15]], retractLen: 0.62,
    sprint: { pos: [-0.05, -0.03, 0.08], rot: [-20, 40, 14] } },
  smg: { label: 'PM-9', auto: true, rpm: 820, mag: 32, reserve: 128, maxReserve: 256, chamber: true, damage: 25, pellets: 1, falloff: [11, 38, 0.5], penetration: 0, penMul: 0.5, impulse: 1.6,
    spreadHip: 0.85, spreadAds: 0.25, spreadMove: 0.8, bloom: 0.14, bloomMax: 1.7, bloomDecay: 6, weight: 0.85, adsTime: 0.19, hip: [0.058, -0.13, -0.3], hipRot: [1, 8, -5], ads: [0.0015, 0, -0.25], adsDrop: 0.0035, adsFov: 0.84,
    kick: { pitch: 1.5, yaw: 0.7, roll: 1.3, back: 0.011, up: 0.002 }, climb: 0.2, pattern: [[0, 1], [0.1, 1], [0.25, 0.95], [0.35, 0.8], [0.2, 0.8], [-0.2, 0.75], [-0.45, 0.7], [-0.4, 0.7], [0, 0.75], [0.35, 0.7]], spring: { up: 62, w: 27, z: 0.5, push: 60 }, pivot: [0, -0.045, 0.2], cam: { kick: 0.2, vib: 0.26, back: 0.003 }, flash: 0.75, smoke: 0.045, casing: 'pistol', eject: [2.1, 1.3, 0.3], meleeTime: 0.5, shoulder: [[0.02, -0.08, 0.12], [0.02, -0.1, 0.12]], retractLen: 0.42,
    sprint: { pos: [-0.04, -0.035, 0.08], rot: [-24, 38, 12] } },
  rifle: { label: 'FA-74', auto: true, rpm: 610, mag: 30, reserve: 90, maxReserve: 210, chamber: true, damage: 46, pellets: 1, falloff: [25, 70, 0.7], penetration: 2, penMul: 0.65, impulse: 3.4,
    spreadHip: 0.75, spreadAds: 0.12, spreadMove: 0.9, bloom: 0.16, bloomMax: 1.5, bloomDecay: 5.5, weight: 1.2, adsTime: 0.24, hip: [0.062, -0.135, -0.31], hipRot: [1, 7, -5], ads: [0.002, 0, -0.27], adsDrop: 0.008, adsFov: 0.82,
    kick: { pitch: 2.9, yaw: 1.0, roll: 1.9, back: 0.027, up: 0.004 }, climb: 0.36, pattern: [[0.05, 1.1], [0.15, 1], [0.3, 0.95], [0.4, 0.85], [0.15, 0.85], [-0.3, 0.8], [-0.5, 0.7], [-0.45, 0.7], [-0.1, 0.8], [0.35, 0.75], [0.5, 0.7]], spring: { up: 44, w: 18, z: 0.58, push: 38 }, pivot: [0, -0.05, 0.3], cam: { kick: 0.42, vib: 0.42, back: 0.006 }, flash: 1.15, smoke: 0.07, casing: 'rifle', eject: [3.0, 1.7, -0.6], meleeTime: 0.6, shoulder: [[0.02, -0.08, 0.12], [0.02, -0.1, 0.12]], retractLen: 0.68,
    sprint: { pos: [-0.05, -0.03, 0.08], rot: [-22, 40, 13] } },
};
export const MOTION = {
  fovY: 74 * Math.PI / 180, camOffset: [-0.035, -0.17, -0.05] as Vec3, // chest/shoulder mount relative to the eyes (camera yaw space)
  look: { w: 19, z: 0.68, maxYaw: 7.5, maxPitch: 5, dead: 2.4, deadGain: 0.3, adsMax: 2.6, adsDead: 0.5, adsW: 27 },   // camera chases the aim
  breath: { hz: 0.27, pitch: 0.28, y: 0.0045, exert: 2.6 }, sway: { deg: 0.34, ads: 0.3, hz: 0.55 },
  step: { stride: 0.78, sprintStride: 1.15, y: 0.24, pitch: 13, roll: 11, side: 0.12, sprint: 1.9, gun: 0.55 },        // velocity impulses at heel strike
  land: 0.42, strafeTilt: 1.9, accelLag: 0.011, turnRoll: 0.018, reloadCam: 0.16, sprintBlend: 7,
  light: { intensity: 600, range: 45, inner: 5, outer: 40, color: [1, 0.965, 0.9] as Vec3 }, flashLight: 0 /* extra muzzle light on top of the 'muzzle' effect's own, cd */, fill: 0.08 /* light bouncing back from the scene onto hands and gun, cd */, grenade: { fuse: 2.3, radius: 6, damage: 260, speed: 13.5, max: 4 }, melee: { range: 1.75, damage: 75, impulse: 6 },
};
