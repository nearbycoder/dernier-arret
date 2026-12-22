// Loads bodies / clips / gore written by zombie-assets (docs/ZOMBIES.md); degrades to placeholder.glb, then to a procedural mannequin.
import { assetFetch } from '../assets.ts';
import type { Engine, ZombieKind } from '../contracts.ts';
import type { GltfModel } from '../engine/gltf.ts';
import { bake, classify, type Baked, type ClipMeta, type ClipSet } from './clips.ts';
import { buildRig, findRoles, type Rig } from './rig.ts';
import { placeholderModel } from './stub.ts';

export interface BodyDef { id: string; kinds: ZombieKind[]; lod0: string; lod1?: string; lod2?: string; scale: [number, number]; clips?: any; m0: GltfModel; m1: GltfModel | null; m2: GltfModel | null; rig: Rig; uses: number }
export interface GorePart { url: string; offset: [number, number, number]; scale: number; model: GltfModel }
export interface ZAssets { bodies: BodyDef[]; clips: ClipSet; meta: Map<string, ClipMeta>; caps: Map<string, GorePart>; gibs: GorePart[]; placeholder: boolean }
const DIR = '/assets/zombies/';
const json = async (u: string) => { try { const r = await assetFetch(u); if (!r.ok) return null; return await r.json(); } catch { return null; } };
const url = (u: string) => (/^(\/|https?:)/.test(u) ? u : DIR + u);

export async function loadAssets(eng: Pick<Engine, 'loadModel'>): Promise<ZAssets> {
  const [bj, cj, gj] = await Promise.all([json(DIR + 'bodies.json'), json(DIR + 'clips.json'), json(DIR + 'gore.json')]); const bodies: BodyDef[] = []; let placeholder = false;
  const list: any[] = Array.isArray(bj) ? bj : bj?.bodies ?? [];
  await Promise.all(list.map(async b => { try { const [m0, m1, m2] = await Promise.all([eng.loadModel(url(b.lod0 || b.id + '.glb')), b.lod1 ? eng.loadModel(url(b.lod1)).catch(() => null) : null, b.lod1 && b.lod2 ? eng.loadModel(url(b.lod2)).catch(() => null) : null]); bodies.push({ ...b, scale: b.scale || [.96, 1.05], m0, m1, m2, rig: buildRig(m0), uses: 0 }); } catch (e) { console.warn('[zombies] body skipped', b.id, e); } }));
  bodies.sort((a, b) => a.id < b.id ? -1 : 1);
  if (!bodies.length) { placeholder = true; let m: GltfModel; try { m = await eng.loadModel(DIR + 'placeholder.glb'); } catch { m = placeholderModel(); } bodies.push({ id: 'placeholder', kinds: ['walker', 'runner', 'brute', 'crawler', 'screamer', 'burning'], lod0: '', scale: [.95, 1.06], m0: m, m1: null, m2: null, rig: buildRig(m), uses: 0 }); }
  const rig = bodies[0].rig, meta = new Map<string, ClipMeta>(Object.entries(cj?.clips ?? {})); let baked: Baked[] = [];
  if (cj) try { const cm = await eng.loadModel(DIR + 'clips.glb'); baked = cm.clips.map(c => bake(c, cm, rig, findRoles(cm).hips >= 0 ? hipHeight(cm) || rig.hipH : rig.hipH, meta.get(c.name))); } catch (e) { console.warn('[zombies] clips.glb', e); }
  if (!baked.length && bodies[0].m0.clips.length > 3) baked = bodies[0].m0.clips.map(c => bake(c, bodies[0].m0, rig, rig.hipH));
  if (!baked.length) baked = await fallbackClips(rig);
  const caps = new Map<string, GorePart>(), gibs: GorePart[] = []; const part = async (g: any): Promise<GorePart | null> => { try { return { url: g.url, offset: g.offset || [0, 0, 0], scale: g.scale || 1, model: await eng.loadModel(url(g.url)) }; } catch { return null; } };
  if (gj) { await Promise.all(Object.entries(gj.caps ?? {}).map(async ([k, g]) => { const p = await part(g); if (p) caps.set(k, p); })); for (const g of (await Promise.all((gj.gibs ?? []).map((x: any) => part(typeof x === 'string' ? { url: x } : x))))) if (g) gibs.push(g); }
  return { bodies, clips: classify(baked), meta, caps, gibs, placeholder };
}
/** rest height of the hips in a skeleton-only file */
const hipHeight = (m: GltfModel) => { let y = 0; for (let i = findRoles(m).hips; i >= 0; i = m.nodes[i].parent) y += (m.nodes[i] as any).t?.[1] ?? (m.nodes[i] as any).translation?.[1] ?? 0; return y; };
/** procedural clips, retargeted from the mannequin (used until clips.glb exists) */
export async function fallbackClips(rig: Rig): Promise<Baked[]> { const m = placeholderModel(); return m.clips.map(c => bake(c, m, rig, .97)); }
