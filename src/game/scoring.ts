// Points, combo chain, rewards. Pure event consumer: reads zombieHit/zombieKill/shot/…, writes stats and emits score/combo/reward.
import type { GameContext, GameEvents, HitZone, Vec3, ZombieKind } from '../contracts.ts';
import { v3 } from '../engine/math.ts';

export const ZONE_KILL: Record<HitZone, number> = { head: 100, neck: 80, torso: 50, gut: 45, arm_l: 30, arm_r: 30, leg_l: 30, leg_r: 30 };
export const ZONE_HIT: Record<HitZone, number> = { head: 20, neck: 15, torso: 10, gut: 8, arm_l: 5, arm_r: 5, leg_l: 5, leg_r: 5 };
export const KIND_BONUS: Record<ZombieKind, number> = { walker: 0, runner: 30, crawler: 20, burning: 50, screamer: 80, brute: 400 };
/** chain "heat" needed for ×1, ×2 … ; beyond the table +16 per tier, no cap below ×25 */
export const COMBO_AT = [0, 3, 7, 12, 18, 25, 33, 42, 52, 63]; export const MAX_MULT = 25;
export const comboThreshold = (mult: number) => (mult <= COMBO_AT.length ? COMBO_AT[mult - 1] : COMBO_AT[COMBO_AT.length - 1] + (mult - COMBO_AT.length) * 16);
export const comboWindow = (mult: number) => Math.max(2.8, 5.2 - 0.27 * (mult - 1));
export const MULTI_WINDOW = 1.7;

export interface RewardDef { title: string; sub: string; pts: number; tier: 1 | 2 | 3; cd?: number /* min seconds between two of the same */ }
/** Titles = métro signage; subtitle says what you did. */
export const REWARDS: Record<string, RewardDef> = {
  double: { title: 'CORRESPONDANCE', sub: 'Double kill', pts: 100, tier: 1 }, triple: { title: 'TRIPLE CORRESPONDANCE', sub: 'Triple kill', pts: 250, tier: 2 }, quad: { title: 'HEURE DE POINTE', sub: 'Quad kill', pts: 500, tier: 2 },
  penta: { title: 'RAME COMPLÈTE', sub: '5 at once', pts: 1000, tier: 3 }, octo: { title: 'TOUT LE MONDE DESCEND', sub: '8 at once', pts: 2500, tier: 3 },
  punch3: { title: 'COMPOSTÉ', sub: '3 headshots in a row', pts: 150, tier: 1 }, punch6: { title: 'DOUBLE COMPOSTAGE', sub: '6 headshots in a row', pts: 400, tier: 2 }, punch10: { title: 'CARNET DE DIX', sub: '10 headshots in a row', pts: 1200, tier: 3 },
  melee: { title: 'SANS TICKET', sub: 'Melee kill', pts: 120, tier: 1 }, close: { title: 'PLEIN TARIF', sub: 'Point-blank kill', pts: 60, tier: 1, cd: 4 }, saved: { title: 'IL ÉTAIT MOINS UNE', sub: 'Killed it as it struck', pts: 150, tier: 2, cd: 3 },
  long: { title: 'GRANDE LIGNE', sub: 'Long-range kill', pts: 100, tier: 1, cd: 2 }, express: { title: 'EXPRESS', sub: 'Long-range headshot', pts: 220, tier: 2, cd: 2 }, last: { title: 'DERNIER TICKET', sub: 'Last bullet in the mag', pts: 150, tier: 2 },
  collateral: { title: 'MÊME DIRECTION', sub: 'Two with one bullet', pts: 250, tier: 2 }, air: { title: 'ATTENTION À LA MARCHE', sub: 'Airborne kill', pts: 150, tier: 2 }, gibs: { title: 'BAGAGES OUBLIÉS', sub: '5 dismemberments', pts: 200, tier: 2 },
  env: { title: 'INCIDENT TECHNIQUE', sub: 'Gas canister kill', pts: 150, tier: 2 }, envMulti: { title: 'TRAFIC INTERROMPU', sub: '4+ in one blast', pts: 800, tier: 3 }, parcel: { title: 'COLIS SUSPECT', sub: 'Grenade multi-kill', pts: 300, tier: 2 },
  onemag: { title: 'SANS ARRÊT', sub: '6 kills, one magazine', pts: 350, tier: 2 }, alarm: { title: "SIGNAL D'ALARME", sub: 'Kill on your last legs', pts: 100, tier: 1, cd: 6 }, doors: { title: 'FERMETURE DES PORTES', sub: '5 kills inside the train', pts: 300, tier: 2 },
  brute: { title: 'ENCOMBRANT', sub: 'Brute down', pts: 500, tier: 3 }, silence: { title: 'SILENCE, SVP', sub: 'Screamer cut off', pts: 200, tier: 2 }, revenge: { title: 'RÉCLAMATION', sub: 'Killed the one that hit you', pts: 80, tier: 1 },
  untouched25: { title: 'VOYAGEUR FRÉQUENT', sub: '25 kills untouched', pts: 1000, tier: 2 }, untouched50: { title: 'CARTE INTÉGRALE', sub: '50 kills untouched', pts: 3000, tier: 3 },
  x5: { title: 'ABONNÉ', sub: 'Combo ×5', pts: 250, tier: 2 }, x10: { title: 'PREMIÈRE CLASSE', sub: 'Combo ×10', pts: 1000, tier: 3 }, x15: { title: 'LIGNE DIRECTE', sub: 'Combo ×15', pts: 2500, tier: 3 },
  terminus: { title: 'TERMINUS', sub: 'Last one of the wave', pts: 200, tier: 2 }, flawless: { title: 'SERVICE IRRÉPROCHABLE', sub: 'Wave without a scratch', pts: 1000, tier: 3 }, punctual: { title: 'RÉGULARITÉ', sub: 'Wave accuracy ≥ 80 %', pts: 500, tier: 2 },
};
const FLAT = new Set(['x5', 'x10', 'x15', 'flawless', 'punctual', 'untouched25', 'untouched50']); // paid without the multiplier

export interface Scoring {
  update(dt: number, decay: number): void; reset(): void; hurt(damage: number, from: number): void; add(points: number, label: string, tier: 0 | 1 | 2 | 3, pos?: Vec3, multiplied?: boolean): number; reward(id: string, pos?: Vec3): void;
  readonly mult: number; readonly chain: number; doublePoints: boolean; /** what the next explosion's kills count as */ blast: 'env' | 'grenade' | null; /** suppress combo/rewards (nuke) */ flat: boolean; wave: { shots: number; hits: number; hurt: number; kills: number }; refresh(): void; holding: number;
  onMulti: ((n: number, pos: Vec3) => void) | null;
}
export function createScoring(ctx: GameContext, inCar: () => boolean): Scoring {
  const E = ctx.events, S = ctx.stats; let heat = 0, mult = 1, left = 0, best = 1, tick = 0, now = 0; let multiN = 0, multiT = -9, headStreak = 0, shotId = 0, shotKills = 0, shotHit = false, shotMag = 1, shotWeapon = '', magKills = 0, gibs = 0, carKills = 0, untouched = 0, lastHurtBy = -1, lastHurtT = -9; const hitThisShot = new Set<number>(), cds = new Map<string, number>(), given = new Set<string>(); let blastKills = 0, blastT = -9, blastPos: Vec3 = [0, 0, 0], blastKind: 'env' | 'grenade' = 'env', envGiven = false; const screamed = new Set<number>(), striking = new Map<number, number>();
  const emitCombo = () => { tick = 0; E.emit('combo', { mult, chain: Math.floor(heat), window: comboWindow(mult), left: Math.max(0, left) }); };
  const setMult = () => { let m = 1; while (m < MAX_MULT && heat >= comboThreshold(m + 1)) m++; const up = m > mult; mult = m; if (up) { S.bestCombo = Math.max(S.bestCombo, m); if (m > best) { best = m; } for (const [k, v] of [['x5', 5], ['x10', 10], ['x15', 15]] as const) if (m >= v && !given.has(k)) { given.add(k); api.reward(k); } } };
  const endCombo = () => { const m = mult, c = Math.floor(heat); heat = 0; mult = 1; left = 0; given.delete('x5'); given.delete('x10'); given.delete('x15'); if (c > 0) E.emit('comboEnd', { mult: m, chain: c }); emitCombo(); };
  const api: Scoring = {
    get mult() { return mult; }, get chain() { return heat; }, doublePoints: false, blast: null, flat: false, wave: { shots: 0, hits: 0, hurt: 0, kills: 0 }, onMulti: null, holding: 0,
    add(points, label, tier, pos, multiplied = true) { const d = Math.round(points * (multiplied ? mult : 1) * (api.doublePoints ? 2 : 1)); S.score += d; E.emit('score', { delta: d, total: S.score, label, pos, tier }); return d; },
    reward(id, pos) { const r = REWARDS[id]; if (!r) return; const t = cds.get(id); if (r.cd && t !== undefined && now - t < r.cd) return; cds.set(id, now); if (!FLAT.has(id)) heat += 0.35 * r.tier; const points = api.add(r.pts, r.title, r.tier, undefined, !FLAT.has(id)); E.emit('reward', { id, title: r.title, subtitle: r.sub, points, tier: r.tier, pos }); },
    refresh() { if (heat > 0) { left = comboWindow(mult); emitCombo(); } },
    hurt(_d, from) { api.wave.hurt++; untouched = 0; carKills = 0; lastHurtBy = from; lastHurtT = now; if (mult > 1) { heat = comboThreshold(mult - 1); mult--; left = Math.max(left, 1.2); emitCombo(); } },
    reset() { heat = 0; mult = 1; left = 0; best = 1; multiN = 0; multiT = -9; headStreak = magKills = gibs = carKills = untouched = 0; api.doublePoints = false; api.flat = false; api.blast = null; api.wave = { shots: 0, hits: 0, hurt: 0, kills: 0 }; cds.clear(); given.clear(); screamed.clear(); striking.clear(); Object.assign(S, { score: 0, wave: 0, kills: 0, headshots: 0, shots: 0, hits: 0, bestCombo: 1, bestMultikill: 0, timeSec: 0 }); emitCombo(); },
    update(dt, decay) { now += dt; if (heat > 0) { left -= dt * decay; if (left <= 0) endCombo(); else if ((tick += dt) > 0.1) emitCombo(); }
      if (blastKills && now - blastT > 0.12) { if (blastKind === 'env' && blastKills >= 4) api.reward('envMulti', blastPos); else if (blastKind === 'grenade' && blastKills >= 2) api.reward('parcel', blastPos); blastKills = 0; envGiven = false; } },
  };
  E.on('shot', e => { shotId++; shotKills = 0; shotHit = false; hitThisShot.clear(); shotMag = e.mag; if (e.weapon !== shotWeapon) { shotWeapon = e.weapon; magKills = 0; } S.shots++; api.wave.shots++; });
  E.on('reload', e => { if (e.stage === 'start') magKills = 0; });
  E.on('zombieVoice', e => { if (e.voice === 'scream') screamed.add(e.id); if (e.voice === 'attack') striking.set(e.id, now); });
  const isGun = (w: string) => w === 'pistol' || w === 'shotgun' || w === 'smg' || w === 'rifle';
  E.on('zombieHit', (e: GameEvents['zombieHit']) => {
    if (api.flat) return; if (isGun(e.weapon)) { if (!shotHit) { shotHit = true; S.hits++; api.wave.hits++; } if (hitThisShot.has(e.id)) return; hitThisShot.add(e.id); if (!e.killed && e.zone !== 'head' && e.zone !== 'neck') headStreak = Math.max(0, headStreak); }
    if (e.killed) return; heat += heat > 0 ? 0.12 : 0.05; if (left > 0) left = Math.min(comboWindow(mult), left + 0.35); else left = comboWindow(mult) * 0.6; setMult(); if (e.weapon !== 'fire') api.add(ZONE_HIT[e.zone], '', 0, e.pos); });
  E.on('zombieKill', (e: GameEvents['zombieKill']) => {
    S.kills++; api.wave.kills++; const head = e.zone === 'head', w = api.blast ?? e.weapon; if (api.flat) { api.add(50 + KIND_BONUS[e.kind], '', 0, e.pos, false); return; }
    const gun = isGun(w), near = v3.dist(e.pos, ctx.player.pos); untouched++;
    // chain first, so the kill that reaches a tier is paid at that tier
    heat += 1 + (head && gun ? 0.9 : 0) + (w === 'melee' ? 0.6 : 0) + (e.kind === 'brute' ? 3 : 0); setMult(); left = comboWindow(mult); emitCombo();
    let base = ZONE_KILL[e.zone] + KIND_BONUS[e.kind]; const label = head && gun ? 'COMPOSTÉ' : e.zone === 'neck' && gun ? 'NUQUE' : w === 'melee' ? 'MÊLÉE' : w === 'fire' ? 'BRÛLÉ' : ''; if (gun) base += Math.round(Math.max(0, e.distance - 8) * 2.5); if (e.dismember) base += 25;
    api.add(base, label, head ? 1 : 0, e.pos);
    // ── multikill
    multiN = now - multiT < MULTI_WINDOW ? multiN + 1 : 1; multiT = now; if (multiN > S.bestMultikill) S.bestMultikill = multiN; const mk = ({ 2: 'double', 3: 'triple', 4: 'quad', 5: 'penta', 8: 'octo' } as Record<number, string>)[multiN]; if (mk) api.reward(mk, e.pos); if (multiN >= 4) api.onMulti?.(multiN, e.pos);
    if (head && gun) { S.headshots++; headStreak++; if (headStreak === 3) api.reward('punch3', e.pos); else if (headStreak === 6) api.reward('punch6', e.pos); else if (headStreak % 10 === 0) api.reward('punch10', e.pos); } else if (gun) headStreak = 0;
    if (gun) { shotKills++; magKills++; if (shotKills === 2 && shotWeapon !== 'shotgun') api.reward('collateral', e.pos); if (shotMag === 0) api.reward('last', e.pos); if (magKills === 6) api.reward('onemag', e.pos);
      if (e.distance > 26 && head) api.reward('express', e.pos); else if (e.distance > 24) api.reward('long', e.pos); else if (e.distance < 1.9 && near < 2.4) api.reward('close', e.pos); }
    if (w === 'melee') api.reward('melee', e.pos); if (w === 'env' || w === 'grenade') { if (now - blastT > 0.12) blastKills = 0; blastKills++; blastT = now; blastPos = e.pos; blastKind = w; if (w === 'env' && !envGiven) { envGiven = true; api.reward('env', e.pos); } }
    const st = striking.get(e.id); if (st !== undefined && now - st < 0.7 && near < 2.2 && w !== 'env') api.reward('saved', e.pos); striking.delete(e.id);
    if (e.airborne || (!ctx.player.grounded && !ctx.player.mantle && gun)) api.reward('air', e.pos); if (e.dismember && ++gibs % 5 === 0) api.reward('gibs', e.pos); if (ctx.player.hp < 25) api.reward('alarm', e.pos);
    if (inCar()) { if (++carKills % 5 === 0) api.reward('doors', e.pos); } else carKills = 0;
    if (e.kind === 'brute') api.reward('brute', e.pos); if (e.kind === 'screamer' && !screamed.has(e.id)) api.reward('silence', e.pos); if (e.id === lastHurtBy && now - lastHurtT < 4) { api.reward('revenge', e.pos); lastHurtBy = -1; }
    if (untouched === 25) api.reward('untouched25'); else if (untouched % 50 === 0) api.reward('untouched50'); });
  return api;
}
