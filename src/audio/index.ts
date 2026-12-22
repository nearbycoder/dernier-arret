import type { AudioSystem, GameContext, GameEvents, SurfaceKind, Vec3, WeaponId, ZombieKind } from '../contracts.ts';
import { Library } from './loader.ts';
import { Voices, db, type PlayOpts, type Voice } from './voices.ts';
import { Graph } from './graph.ts';
import { Music } from './music.ts';
import { Ambience } from './ambience.ts';

const ROOT = (import.meta.env?.BASE_URL ?? '/') + 'assets/audio/';
const has = <T extends string>(s: string, ...k: T[]) => k.includes(s as T);
/* surface -> bank key */
const STEP: Record<SurfaceKind, string> = { concrete: 'step_concrete', tile: 'step_tile', metal: 'step_metal', glass: 'step_glass', wood: 'step_wood', water: 'step_water', dirt: 'step_dirt', flesh: 'gib_land', cloth: 'step_wood', plastic: 'step_concrete' };
const IMPACT: Record<SurfaceKind, string> = { concrete: 'imp_concrete', tile: 'imp_tile', metal: 'imp_metal', glass: 'imp_glass', wood: 'imp_wood', water: 'imp_water', dirt: 'imp_dirt', flesh: 'imp_flesh', cloth: 'imp_cloth', plastic: 'imp_plastic' };
const VOICES: Record<ZombieKind, string[]> = { walker: ['m1', 'm2', 'm3', 'm4', 'm5', 'm6', 'm7', 'f1', 'f2', 'f3'], runner: ['m3', 'm6', 'm1', 'f1', 'f2', 'm4'], brute: ['brute'], crawler: ['m5', 'm7', 'f3', 'm2'], screamer: ['screamer'], burning: ['m4', 'f2', 'm6', 'm1'] };
const VLEVEL = { idle: -27, aggro: -19, attack: -17, hurt: -20, death: -18, scream: -15 } as const, VPRIO = { idle: 2, aggro: 5, attack: 7, hurt: 4, death: 6, scream: 8 } as const;
const GUN: Record<WeaponId, { lvl: number; tail: number; send: number; duck: number; hold: number }> = { pistol: { lvl: -10.5, tail: -19, send: .55, duck: .4, hold: .1 }, smg: { lvl: -11, tail: -22, send: .42, duck: .45, hold: .07 }, rifle: { lvl: -9, tail: -17.5, send: .6, duck: .3, hold: .1 }, shotgun: { lvl: -9.5, tail: -15.5, send: .8, duck: .22, hold: .2 } };
/** kill-confirm ladder: D minor pentatonic with the raised 7th near the top, one step per kill in the chain */
const LADDER = [-12, -9, -7, -5, -2, 0, 3, 5, 7, 10, 11, 12, 15];
const semi = (n: number) => Math.pow(2, n / 12);

export class AudioEngine implements AudioSystem {
  ctx!: BaseAudioContext; lib!: Library; v!: Voices; g!: Graph; music!: Music; amb!: Ambience; game!: GameContext; ready = false; cpuMs = 0; cpuMax = 0;
  private slow = 1; private slowEnd = 0; private chain = 0; private mult = 1; private vocal = new Map<number, { v: Voice; prio: number }>(); private headKill = new Map<number, number>(); private once = new Map<string, number>(); private nextBeat = 0; private exert = 0; private fear = 0; private loops: Record<string, Voice | null> = {}; private light: boolean | null = null; private wave = 0; private special = false; private lastVol = ''; private follow = 0; private inter = false; private unlocked = false; private offs: (() => void)[] = []; private stepPan = 0; private lastPhase = '';
  constructor(private opt: { context?: BaseAudioContext; root?: string } = {}) {}

  async init(game: GameContext): Promise<void> {
    this.game = game; const ctx = this.ctx = this.opt.context ?? new AudioContext({ sampleRate: 48000, latencyHint: 'interactive' });
    const lib = this.lib = new Library(ctx, this.opt.root ?? ROOT), rest = lib.load(); this.g = new Graph(ctx, lib); this.v = new Voices(ctx, lib, this.g.world); this.v.zoneIn = this.g.zoneIn;
    if (game.physics) this.v.los = (a, b) => game.physics.lineOfSight(a, b); this.g.onZone = z => this.v.zoneChanged(z);
    let all: Promise<void>; try { all = await rest as unknown as Promise<void>; } catch (e) { console.error('audio disabled:', e); return; }
    this.music = new Music(ctx, lib, this.g.music); this.amb = new Ambience(this); await this.g.finish(); await this.g.loadIR();
    this.wire(); this.ready = true; if (this.unlocked) this.unlock();
    void (async () => { // decode order: what you hear first, first. Everything else trickles in while idle.
      await lib.warm(k => /^(shot|tail|imp_flesh|imp_concrete|imp_tile|imp_metal|ding|hit|step_|flap|click|hover|punch)/.test(k), 4); await all; await this.music.preload('menu');
      await lib.warm(k => !/^(mus_|z_)/.test(k), 3); await lib.warm(k => k.startsWith('z_'), 2); await this.music.preload('combat');
    })().catch(e => console.warn('audio warm-up', e));
  }
  unlock(): void { this.unlocked = true; const c = this.ctx as AudioContext | undefined; if (c && 'resume' in c && c.state === 'suspended' && !(typeof OfflineAudioContext !== 'undefined' && c instanceof OfflineAudioContext)) void c.resume(); }

  /* ───────────── small helpers ───────────── */
  play(key: string, o: PlayOpts) { return this.v.play(key, o); }
  private at(key: string, pos: Vec3, level: number, o: Partial<PlayOpts> = {}) { return this.v.play(key, { pos, level, ...o }); }
  uiPlay(key: string, level: number, o: Partial<PlayOpts> = {}) { return this.v.play(key, { level, bus: this.g.ui, slow: false, prio: 6, ...o }); }
  private self(key: string, level: number, o: Partial<PlayOpts> = {}) { return this.v.play(key, { level, send: .3, prio: 7, ...o }); }
  private debounce(k: string, sec: number) { const t = this.ctx.currentTime, l = this.once.get(k); if (l !== undefined && t - l < sec) return true; this.once.set(k, t); return false; }

  /* ───────────── wiring ───────────── */
  private wire() {
    const ev = this.game.events, on = <K extends keyof GameEvents>(k: K, f: (e: GameEvents[K]) => void) => { this.offs.push(ev.on(k, e => { try { f(e); } catch (err) { console.error('audio', k, err); } })); };
    const ui = (k: string, f: (d: any) => void) => { const h = (e: Event) => { try { f((e as CustomEvent).detail ?? {}); } catch (err) { console.error('audio', k, err); } }; window.addEventListener('ui:' + k, h); this.offs.push(() => window.removeEventListener('ui:' + k, h)); };
    on('shot', e => this.shot(e)); on('dryfire', e => { this.self(e.weapon === 'shotgun' ? 'dry_shotgun' : 'dry', -31, { max: 2 }); });
    on('reload', e => this.reload(e)); on('weaponSwitch', e => { this.self('draw', -36, { rate: e.to === 'pistol' ? 1.08 : e.to === 'shotgun' ? .92 : 1 }); if (e.to === 'shotgun') this.self('rl_shotgun_pump', -33, { delay: .28 }); else this.self(`rl_${e.to}_bolt`, -36, { delay: .24, vary: .06 }); });
    on('weaponGiven', e => { this.self('pu_ammo', -27); this.self(e.weapon === 'shotgun' ? 'rl_shotgun_pump' : `rl_${e.weapon}_bolt`, -27, { delay: .35 }); });
    on('casing', e => { const k = e.weapon === 'shotgun' && !has(e.surface, 'water') ? 'casing_shell' : e.surface === 'metal' ? 'casing_metal' : e.surface === 'wood' ? 'casing_wood' : e.surface === 'water' ? 'casing_water' : has(e.surface, 'dirt', 'cloth', 'flesh') ? 'casing_soft' : 'casing_hard'; this.at(k, e.pos, -35, { vary: .09, varyDb: 3, prio: 2, max: 5, gap: .02, occlude: false, send: .8 }); });
    on('impact', e => { const k = IMPACT[e.surface] ?? 'imp_concrete'; this.at(k, e.pos, e.surface === 'water' ? -24 : -20, { ref: 2.2, vary: .1, varyDb: 2, prio: 4, max: 7, gap: .008, occlude: false }); if (has(e.surface, 'metal', 'concrete', 'tile') && this.v.rng() < (e.surface === 'metal' ? .3 : .1)) this.at('ricochet', e.pos, -28, { ref: 2.5, vary: .18, varyDb: 3, prio: 3, max: 2, gap: .15, delay: .01, occlude: false }); if (e.surface === 'tile' && this.v.rng() < .25) this.at('debris', e.pos, -36, { delay: .15 + this.v.rng() * .2, prio: 1, max: 2, vary: .15, rate: 1.3 }); });
    on('explosion', e => this.explode(e)); on('melee', e => { this.self('swing', -29, { vary: .1 }); if (e.hit) this.at('melee_hit', e.pos, -17, { ref: 1.5, delay: .05, prio: 7, occlude: false }); });
    on('zombieHit', e => { const h = e.zone === 'head' || e.zone === 'neck'; this.at('imp_flesh', e.pos, h ? -18 : -20, { ref: 2.6, vary: .1, varyDb: 2, prio: 6, max: 6, gap: .012, occlude: false, rate: h ? 1.12 : e.kind === 'brute' ? .82 : 1 }); if (!has(e.weapon, 'fire', 'env')) this.uiPlay('hit', h ? -33 : -36, { gap: .03, rate: h ? 1.3 : 1, vary: .05 }); });
    on('zombieKill', e => this.kill(e)); on('zombieVoice', e => this.voice(e));
    on('zombieStep', e => { const k = STEP[e.surface] ?? 'step_concrete'; this.at(k, e.pos, e.heavy ? -26 : -35, { rate: e.heavy ? .72 : .92, vary: .1, varyDb: 3, prio: e.heavy ? 4 : 1, max: 6, gap: .02, ref: e.heavy ? 1.8 : 1 }); if (!e.heavy && e.surface !== 'water' && this.v.rng() < .4) this.at('scuff', e.pos, -38, { vary: .15, varyDb: 3, prio: 1, max: 4 }); });
    on('bodyFall', e => { const s = Math.min(1, e.speed / 6), k = e.surface === 'metal' ? 'bodyfall_metal' : e.surface === 'water' ? 'bodyfall_water' : 'bodyfall'; this.at(k, e.pos, -30 + 9 * s, { ref: 1.6, vary: .1, varyDb: 2, prio: 4, max: 4, gap: .05 }); if (s > .4 && this.v.rng() < .5) this.at('gib_land', e.pos, -30, { delay: .06, prio: 2, max: 3 }); });
    on('playerHit', e => { this.self('player_hurt', -22, { max: 1, gap: .28, send: .2, vary: .05 }); this.self('melee_hit', -20, { max: 2, rate: .85, send: .15, pan: this.panOf(e.dir) }); this.fear = 1; this.g.duck(this.g.musicDuck.gain, .55, .15, .4); });
    on('playerHeal', () => { this.uiPlay('pu_med', -28, { gap: .4 }); }); on('playerDeath', () => { this.self('player_death', -20, { gap: 1, send: .4 }); this.self('bodyfall', -20, { delay: .75, rate: .9 }); this.uiPlay('st_death', -15, { gap: 2, delay: .12, vary: 0 }); this.music.stopCombat(.7); this.pa('pa_end', 5.5, 1); });
    on('step', e => { this.stepPan = e.foot ? .16 : -.16; this.self(STEP[e.surface] ?? 'step_concrete', (e.sprint ? -28.5 : -33) + (e.surface === 'water' ? 1 : 0), { vary: .07, varyDb: 2, pan: this.stepPan, prio: 5, max: 4, rate: e.sprint ? 1.04 : .98 }); if (e.sprint || this.v.rng() < .35) this.self('rustle', e.sprint ? -39 : -44, { vary: .15, varyDb: 3, max: 2, send: 0 }); });
    on('land', e => { this.self('land', -34 + Math.min(12, e.speed * 1.5), { gap: .1 }); if (e.surface === 'water') this.self('bodyfall_water', -30, { rate: 1.2 }); else this.self(STEP[e.surface], -30); if (e.speed > 7) this.self('gasp', -32, { delay: .05 }); });
    on('waveStart', e => { this.wave = e.wave; this.inter = false; this.special = !!e.special; this.chain = 0; this.music.wantSet = e.wave % 2 ? 'a' : 'b'; this.music.want = true; this.music.startCombat(); this.sting(e.special ? 'st_special' : 'st_wave', -15); if (e.special || e.wave === 1 || this.v.rng() < .55) this.pa(e.special ? 'pa_special' : 'pa_wave', e.special ? 4.5 : 3.2, 1); });
    on('waveClear', () => { this.inter = true; this.sting('st_clear', -20); this.pa('pa_clear', 5.2, .5); }); on('intermission', () => { this.inter = true; });
    on('score', e => { if (e.tier >= 1) this.uiPlay('score_tick', -36, { gap: .035, rate: semi(e.tier * 2), vary: .02 }); });
    on('combo', e => { if (e.mult > this.mult) this.comboUp(e.mult); this.mult = e.mult; this.chain = e.chain; }); on('comboEnd', e => { this.chain = this.chainLocal = 0; this.lastKill = -9; if (this.mult > 1 || e.mult > 1) this.comboBreak(); this.mult = 1; });
    on('reward', e => { this.uiPlay(`reward_${e.tier}`, -25 + e.tier * 1.5, { delay: this.music.toGrid(1), vary: 0, gap: .12, max: 2 }); if (e.tier === 3) this.sting('st_tier2', -21); });
    on('powerupSpawn', e => { this.at('pu_spawn', e.pos, -24, { ref: 3, prio: 7, vary: .01, occlude: false }); }); on('powerupTake', e => { this.uiPlay('pu_take', -20, { vary: 0, rate: semi(({ instakill: -2, double: 3, maxammo: 0, nuke: -7, medkit: 5, rapid: 2 } as const)[e.kind] ?? 0) }); if (e.kind === 'maxammo') this.uiPlay('pu_ammo', -23, { delay: .4 }); if (e.kind === 'medkit') this.uiPlay('pu_med', -24, { delay: .35 }); if (e.kind === 'nuke') this.sting('st_special', -17); });
    on('powerupEnd', () => { this.uiPlay('pu_end', -29, { vary: 0 }); }); on('announce', e => { this.uiPlay('flutter', -31, { gap: .3 }); if (e.tier >= 2) this.sting(`st_tier${Math.min(3, e.tier)}`, -20); });
    on('slowmo', e => { this.slow = Math.max(.12, e.scale); this.slowEnd = this.ctx.currentTime + e.seconds; this.v.setSlow(Math.pow(this.slow, .75), .06); this.self('swing', -26, { rate: .35, slow: false, send: .5 }); });
    on('lightsFlicker', e => this.amb.flicker(e.strength, e.seconds)); on('results', () => { this.uiPlay('print', -27); this.music.playSolo('mus_results', -25, 2.5); });
    on('phase', e => this.phase(e.phase));
    ui('hover', () => this.uiPlay('hover', -38, { gap: .025, vary: .08 })); ui('click', () => this.uiPlay('click', -28)); ui('flap', () => this.uiPlay('flap', -35, { gap: .016, vary: .08, varyDb: 3, max: 6 })); ui('punch', () => this.uiPlay('punch', -24, { gap: .03 })); ui('stamp', () => this.uiPlay('stamp', -22, { gap: .05 }));
    ui('comboUp', d => this.comboUp(Number(d.mult) || this.mult + 1)); ui('comboBreak', () => this.comboBreak()); ui('waveSlam', () => { this.uiPlay('wave_slam', -19, { gap: .4 }); this.g.duck(this.g.musicDuck.gain, .5, .4, .5); }); ui('tick', () => this.uiPlay('tick', -33, { gap: .03 })); ui('print', () => this.uiPlay('print', -30, { max: 2 }));
  }
  private panOf(dir: Vec3) { const y = this.game.player?.yaw ?? 0, x = -(dir[0] * Math.cos(y) - dir[2] * Math.sin(y)), l = Math.hypot(dir[0], dir[2]) || 1; return Math.max(-.8, Math.min(.8, x / l)); }
  private shot(e: GameEvents['shot']) {
    const w = GUN[e.weapon] ?? GUN.pistol, g = this.g, wz = g.weights, open = wz[0] + wz[4] * .3 + wz[1] * .22 + wz[2] * .1 + wz[3] * .06; const p = this.game.player; g.slaps(p?.eye ?? e.pos, p?.yaw ?? 0, this.game.physics ? (o, d, m) => this.game.physics.raycast(o, d, m) : null);
    this.v.play(`shot_${e.weapon}`, { level: w.lvl, bus: g.guns, vary: .025, varyDb: .7, send: w.send, prio: 10, max: 5 });
    if (open > .1) this.v.play(`tail_${e.weapon}`, { level: w.tail + 20 * Math.log10(open), vary: .03, varyDb: 1, prio: 9, max: 3, delay: .012 });
    g.duck(g.ambDuck.gain, w.duck, w.hold, .42); g.duck(g.musicDuck.gain, .62 + .2 * w.duck, w.hold, .3); let size = 0; try { size = this.game.weapons.ammo().magSize; } catch { /* not ready */ }
    if (size && e.mag / size < .3) this.self('low_mag', -34 + 5 * (1 - e.mag / (size * .3)), { rate: semi(7 * (1 - e.mag / (size * .3))), vary: .01, send: 0, delay: .012 });
  }
  private reload(e: GameEvents['reload']) {
    const k = e.stage === 'start' ? 'rl_start' : e.stage === 'end' ? 'rl_end' : e.stage === 'shellIn' || e.stage === 'pump' ? `rl_shotgun_${e.stage}` : e.weapon === 'shotgun' ? (e.stage === 'bolt' ? 'rl_shotgun_pump' : 'rl_shotgun_shellIn') : `rl_${e.weapon}_${e.stage}`;
    this.self(k, e.stage === 'start' || e.stage === 'end' ? -37 : e.stage === 'bolt' || e.stage === 'pump' ? -25 : -28, { vary: .03, pan: .08, send: .45 });
  }
  private explode(e: GameEvents['explosion']) {
    const o = this.v.eye, d = Math.hypot(e.pos[0] - o[0], e.pos[1] - o[1], e.pos[2] - o[2]); this.at('explosion', e.pos, -7, { ref: 5, prio: 10, vary: .05, send: 1.5, max: 3 }); if (d > 14) this.at('explosion_far', e.pos, -16, { ref: 8, prio: 8 });
    for (let i = 0; i < 3; i++) this.at('debris', [e.pos[0] + (this.v.rng() - .5) * 5, e.pos[1], e.pos[2] + (this.v.rng() - .5) * 5], -26, { ref: 2, delay: .35 + i * .3 + this.v.rng() * .3, vary: .2, prio: 3, max: 4 });
    const k = Math.max(0, Math.min(1, 1.25 - d / (e.radius * 1.6 + 3))); if (k > .08) { this.g.blast(k); this.v.play('ear_ring', { level: -40 + 13 * k, bus: this.g.body, slow: false, prio: 9, max: 1, vary: .02, delay: .05 }); } this.g.duck(this.g.ambDuck.gain, .2, .4, .9); this.fear = Math.max(this.fear, k); this.amb.shake();
  }
  private kill(e: GameEvents['zombieKill']) {
    const head = e.zone === 'head' || e.dismember === 'head', now = this.ctx.currentTime; if (head) { this.headKill.set(e.id, now); this.at('head_pop', e.pos, -12.5, { ref: 2.6, prio: 9, max: 4, gap: .015, occlude: false, vary: .07 }); this.hush(e.id); }
    if (e.dismember && e.dismember !== 'head') this.at('dismember', e.pos, -17, { ref: 2.2, prio: 7, max: 3, occlude: false }); else if (!head || e.weapon === 'shotgun' || e.weapon === 'grenade') this.at('gore', e.pos, -21, { ref: 2, prio: 5, max: 4, delay: .02, vary: .1, occlude: false }); if (head || e.dismember) this.at('gib_land', e.pos, -30, { delay: .45 + this.v.rng() * .25, prio: 2, max: 3 });
    if (has(e.weapon, 'env', 'fire')) return; this.chain = Math.max(this.chain, this.chain > 0 || now - this.lastKill < 3.2 ? this.chainLocal + 1 : 1); this.chainLocal = this.chain; this.lastKill = now;
    const step = LADDER[Math.min(LADDER.length - 1, Math.max(0, this.chain - 1))]; this.uiPlay(head ? 'ding_head' : 'ding', head ? -23 : -25.5, { rate: semi(step), vary: 0, varyDb: .5, delay: .055, max: 4 });
  }
  private chainLocal = 0; private lastKill = -9;
  private hush(id: number) { const o = this.vocal.get(id); if (o) { this.v.stop(o.v, .04); this.vocal.delete(id); } }
  private voice(e: GameEvents['zombieVoice']) {
    const now = this.ctx.currentTime, h = this.headKill.get(e.id); if (h !== undefined && now - h < 2) return; // no throat left to scream with
    const cur = this.vocal.get(e.id), pr = VPRIO[e.voice]; if (cur && !cur.v.dead) { if (cur.prio > pr || (cur.prio === pr && now - cur.v.start < .35)) return; this.v.stop(cur.v, .06); }
    if (e.voice === 'idle' || e.voice === 'hurt') { let n = 0; for (const o of this.vocal.values()) if (!o.v.dead) n++; if (n > 12) return; }
    const set = VOICES[e.kind] ?? VOICES.walker, who = set[Math.abs((e.id * 2654435761) | 0) % set.length], key = `z_${who}_${e.voice}`, loudK = e.kind === 'brute' ? 4 : e.kind === 'crawler' ? -3 : 0, p: Vec3 = [e.pos[0], e.pos[1] + (e.kind === 'crawler' ? .4 : e.pos[1] < this.v.eye[1] - 1 ? 1.5 : 0), e.pos[2]];
    const id = ((e.id * 7919) % 13) / 13 - .5, v = this.at(key, p, VLEVEL[e.voice] + loudK, { ref: e.voice === 'scream' ? 3 : 1.6, prio: pr, rate: (1 + id * .1) * (e.kind === 'burning' ? 1.06 : 1), vary: .035, varyDb: 1.5, tag: e.id }); if (v) this.vocal.set(e.id, { v, prio: pr });
  }
  private comboUp(m: number) { if (this.debounce('comboUp' + m, .25)) return; this.uiPlay('combo_up', -26 + Math.min(4, m * .5), { rate: semi([0, 0, 3, 5, 7, 10, 12, 15, 17][Math.min(8, m)] ?? 17), vary: 0, delay: .09 }); if (m === 4 || m === 6 || m >= 8) this.sting(`st_tier${m >= 8 ? 3 : m === 6 ? 2 : 1}`, -21); }
  private comboBreak() { if (this.debounce('comboBreak', .4)) return; this.uiPlay('combo_break', -28, { vary: 0 }); }
  /** stingers land on the eighth-note grid of whatever is playing */
  private sting(k: string, level: number) { if (this.debounce(k, .8)) return; this.v.play(k, { level, bus: this.g.music, slow: false, vary: 0, varyDb: 0, prio: 9, delay: this.music.toGrid(k.startsWith('st_tier') ? 1 : 3) }); this.g.duck(this.g.ambDuck.gain, .7, .8, .8); }
  /** platform loudspeakers: chime, then a voice that has been talking to nobody for years */
  pa(key: string, delay: number, chance: number) { if (this.v.rng() > chance || this.debounce('pa', 9)) return; const e = this.v.eye, z = Math.max(-34, Math.min(34, Math.round((e[2] - 6) / 12) * 12 + 6)), pos: Vec3 = [e[0] < 0 ? -6.3 : 6.3, 3.4, z], o: Partial<PlayOpts> = { ref: 4, prio: 8, vary: .012, send: 1.4, occlude: false, max: 1 }; this.at('chime', pos, -31, { ...o, delay }); this.at(key, pos, -27, { ...o, delay: delay + 1.45 }); this.at(key.length ? 'glitch' : 'glitch', pos, -34, { ...o, delay: delay + 1.2 }); }
  private phase(p: string) {
    const g = this.g, t = this.ctx.currentTime; if (p === 'menu') { this.music.stopCombat(1.2); this.music.playSolo('mus_menu', -24, 2.5); this.resetRun(); } else if (p === 'playing') { if (this.lastPhase !== 'paused') { this.resetRun(); this.music.fadeSolo(2); } this.music.want = true; this.music.startCombat(); } else if (p === 'results') { this.music.stopCombat(.8); this.music.playSolo('mus_results', -25, 2.5); }
    const paused = p === 'paused'; g.world.gain.setTargetAtTime(paused ? .12 : p === 'menu' ? .6 : 1, t, .12); g.musicLp.frequency.setTargetAtTime(paused ? 520 : 20000, t, .15); g.body.gain.setTargetAtTime(paused || p === 'menu' ? 0 : 1, t, .1); this.lastPhase = p;
  }
  private resetRun() { this.chain = this.chainLocal = 0; this.mult = 1; this.fear = this.exert = 0; this.vocal.clear(); this.headKill.clear(); this.inter = true; this.music.intensity = 0; }

  /* ───────────── per frame ───────────── */
  update(dt: number): void {
    if (!this.ready) return; const T0 = performance.now(), game = this.game, ctx = this.ctx, now = ctx.currentTime, p = game.player, s = game.settings, g = this.g, phase = game.phase; if (phase !== this.lastPhase && phase !== 'boot') this.phase(phase);
    const vol = `${s.masterVolume},${s.musicVolume},${s.sfxVolume},${s.bodycam}`; if (vol !== this.lastVol) { this.lastVol = vol; g.volumes(s.masterVolume, s.musicVolume, s.sfxVolume); g.mic?.parameters.get('amount')?.setTargetAtTime(s.bodycam === false ? .45 : 1, now, .05); }
    // listener = camera (menu shots included)
    const cam = game.engine?.camera, eye = (phase === 'menu' || phase === 'results' || !p?.eye) && cam ? cam.pos : p.eye, L = ctx.listener; let fx = 0, fy = 0, fz = -1, ux = 0, uy = 1, uz = 0; if (cam?.quat) { const [x, y, z, w] = cam.quat; fx = -2 * (x * z + w * y); fy = -2 * (y * z - w * x); fz = -(1 - 2 * (x * x + y * y)); ux = 2 * (x * y - w * z); uy = 1 - 2 * (x * x + z * z); uz = 2 * (y * z + w * x); } else if (p) { fx = -Math.sin(p.yaw); fz = -Math.cos(p.yaw); }
    this.v.eye[0] = eye[0]; this.v.eye[1] = eye[1]; this.v.eye[2] = eye[2]; if (L.positionX) { L.positionX.value = eye[0]; L.positionY.value = eye[1]; L.positionZ.value = eye[2]; L.forwardX.value = fx; L.forwardY.value = fy; L.forwardZ.value = fz; L.upX.value = ux; L.upY.value = uy; L.upZ.value = uz; }
    g.listen(eye, Math.min(.1, dt || .016));
    if (this.slowEnd && now > this.slowEnd) { this.slowEnd = 0; this.slow = 1; this.v.setSlow(1, .12); }
    const live = phase === 'playing' && p?.alive !== false, hp = p ? p.hp / (p.maxHp || 100) : 1, low = live ? Math.max(0, Math.min(1, (.42 - hp) / .36)) : 0; // tone: hurt + slow motion + death
    let cut = 20000 * Math.pow(.13, low) ; if (this.slow < 1) cut = Math.min(cut, 900 + 6000 * this.slow); if (phase === 'paused') cut = 700; if (phase === 'dying') cut = 600; g.tone(cut);
    if (low > .02) { if (now >= this.nextBeat) { this.v.play('heart', { level: -37 + 8 * low, bus: g.body, slow: false, prio: 8, vary: .03 }); this.nextBeat = now + 60 / (78 + 62 * low); } } else this.nextBeat = now;
    this.exert += ((live && p.sprinting && p.moving > .5 ? 1 : 0) - this.exert) * (1 - Math.exp(-dt / (p?.sprinting ? 4.5 : 5))); this.fear = Math.max(0, this.fear - dt * .09);
    this.bodyLoop('breath_run', live ? Math.max(0, this.exert - .25) * 1.3 : 0, -33); this.bodyLoop('breath_fear', live ? Math.min(1, Math.max(low, this.fear * .7)) * (1 - .6 * this.exert) : 0, -34);
    if (p && this.light !== p.flashlightOn) { if (this.light !== null && live) this.self('flashlight', -36); this.light = p.flashlightOn; }
    if (now > this.follow) { this.follow = now + .09; if (this.vocal.size) { let ps: ReturnType<typeof game.zombies.positions> | null = null; try { ps = game.zombies?.positions?.() ?? null; } catch { /* not ready */ } for (const [id, o] of this.vocal) { if (o.v.dead) { this.vocal.delete(id); continue; } const z = ps?.find(q => q.id === id); if (z) this.v.move(o.v, [z.pos[0], z.pos[1] + (z.kind === 'crawler' ? .4 : 1.5), z.pos[2]]); } } if (this.headKill.size > 24) for (const [id, t] of this.headKill) if (now - t > 3) this.headKill.delete(id); }
    let alive = 0; try { alive = game.zombies?.alive?.() ?? 0; } catch { /* not ready */ } this.music.target = phase !== 'playing' ? 0 : this.inter && !alive ? .09 : Math.min(1, .1 + .48 * Math.min(1, alive / 14) + .16 * Math.min(1, this.wave / 12) + .3 * Math.min(1, (this.mult - 1) / 6) + .12 * low + (this.special ? .15 : 0));
    this.music.update(dt); this.amb.update(dt, alive, phase); this.v.update(4); const ms = performance.now() - T0; this.cpuMs += (ms - this.cpuMs) * .05; if (ms > this.cpuMax) this.cpuMax = ms;
  }
  private bodyLoop(k: string, amt: number, level: number) { let v = this.loops[k]; if (v?.dead) v = this.loops[k] = null; if (!v && amt > .04) { v = this.loops[k] = this.v.play(k, { level, bus: this.g.body, loop: true, prio: 8, vary: 0, varyDb: 0, slow: false, fade: .01 }); if (v) { v.gain.gain.cancelScheduledValues(0); v.gain.gain.value = 0; v.amp = 0; } } if (v) { this.v.setGain(v, Math.min(1, amt), .35); if (amt < .01 && v.amp < .012) { this.v.stop(v, .8); this.loops[k] = null; } } }
  stats() { return { ready: this.ready, voices: this.v.list.length, spatial: this.v.spatial(), peak: this.v.peak, stolen: this.v.stolen, dropped: this.v.dropped, started: this.v.started, cpuMs: +this.cpuMs.toFixed(3), cpuMax: +this.cpuMax.toFixed(2), decodedMB: Math.round(this.lib.decodedBytes / 1e6), buffers: this.lib.buffers.size, meter: this.g.meter, intensity: +this.music.intensity.toFixed(2), stems: this.music.stems.filter(x => x.on > 0).map(x => x.key), zone: this.g.zone, state: this.ctx.state }; }
  dispose() { this.offs.forEach(f => f()); this.offs = []; if (typeof AudioContext !== 'undefined' && this.ctx instanceof AudioContext) void (this.ctx as AudioContext).close(); }
}
export function createAudio(opt?: { context?: BaseAudioContext; root?: string }): AudioEngine { return new AudioEngine(opt); }
void db;
