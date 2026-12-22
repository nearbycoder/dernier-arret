/** Dernier Arrêt overlay. DOM/SVG/2D canvas above the WebGPU canvas; see docs/UI.md. */
import './ui.css';
import type { GameActions, GameContext, GamePhase, UISystem } from '../contracts.ts';
import { anim, clock, flag, h, motion, savePrefs, prefs, sfx } from './dom.ts';
import { createScore } from './hud/score.ts';
import { createLineMap } from './hud/linemap.ts';
import { createTickets } from './hud/tickets.ts';
import { createWorldFx } from './hud/world.ts';
import { createAmmo, createOsd, createPrompt, createStubs, createVitals } from './hud/status.ts';
import { createPlates } from './hud/plate.ts';
import { createBoot } from './screens/boot.ts';
import { createSettings } from './screens/settings.ts';
import { createControls, createCredits, createMenu, createPause } from './screens/menu.ts';
import { createBoard } from './screens/board.ts';
import { createResults } from './screens/results.ts';
import type { Screen } from './screens/parts.ts';

export function createUI(): UISystem {
  let ctx: GameContext, act: GameActions, fresh = false, root: HTMLElement | null = null, ready = false, phase: GamePhase = 'boot', active: Screen | null = null, activeName = '', recorded = false, fade: Animation | undefined;
  const boot = createBoot(), screens: Record<string, Screen> = { boot }, parts: { update(dt: number, sim: number): void; reset?(): void }[] = [];
  const wrap = h('div', 'da'), hud = h('div', 'hud z'), fx = h('div', 'fx'), scr = h('div', 'screens z'), sig = h('div', 'signal', h('i', 'sn'), h('i', 'tear'), h('div', 'sg-t', h('b', '', 'Signal perdu'), h('span')), h('i', 'blk'));
  let osdStop: ((on: boolean) => void) | undefined, menu: ReturnType<typeof createMenu>, board: ReturnType<typeof createBoard>, results: ReturnType<typeof createResults>;

  function mount(r: HTMLElement) { if (root) return; root = r; wrap.append(fx, hud, sig, scr); r.append(wrap); savePrefs({}); resize(); addEventListener('resize', resize); show('boot'); }
  function resize() { const z = Math.max(.72, Math.min(2.2, Math.min(innerWidth / 1600, innerHeight / 900))); wrap.style.setProperty('--z', z.toFixed(4)); }
  function show(name: string) {
    if (name === activeName) return; const prev = active; prev?.leave?.(); active = screens[name] ?? null; activeName = active ? name : '';
    if (prev) { const p = prev.el; if (prev === boot && !motion.reduced) { boot.done(); p.classList.add('bye'); fade = anim(p, [{ opacity: 1 }, { opacity: 0 }], { duration: 700, easing: 'ease-in', fill: 'forwards' }); fade.onfinish = () => p.remove(); } else p.remove(); }
    if (active) { if (active === boot) { active.el.classList.remove('bye'); fade?.cancel(); } scr.prepend(active.el); active.enter?.(); } flag(wrap, 'modal', !!active);
  }
  const home = () => show(phase === 'paused' ? 'pause' : phase === 'menu' ? 'menu' : phase === 'results' ? 'board' : '');
  function resetRun() { for (const p of parts) p.reset?.(); clock.t = 0; recorded = false; }
  function setPhase(p: GamePhase) {
    const prev = phase; if (p === prev) return; phase = p; flag(hud, 'on', p === 'playing' || p === 'dying'); flag(fx, 'on', p === 'playing'); flag(sig, 'on', p === 'dying'); flag(hud, 'dead', p === 'dying'); osdStop?.(p === 'dying');
    if (p === 'playing') { if (prev !== 'paused' || fresh) resetRun(); fresh = false; show(''); (document.activeElement as HTMLElement | null)?.blur?.(); }
    else if (p === 'menu') { show('menu'); act.leaderboard().then(b => menu.best(b.filter(e => !(e as { house?: boolean }).house && !e.name.startsWith('MAISON ·')).sort((x, y) => y.score - x.score)[0])).catch(() => {}); }
    else if (p === 'paused') show('pause');
    else if (p === 'dying') { sig.querySelector('.sg-t span')!.textContent = `ORPHÉE C2 · ${clock.date} ${clock.full}`; }
    else if (p === 'results') { if (!recorded) results.open(ctx.stats, 0); show('results'); }
  }

  return {
    async init(c, a, r) {
      ctx = c; act = Object.assign(Object.create(a) as GameActions, { restart() { fresh = true; a.restart(); } }); mount(r); const E = ctx.events;
      const score = createScore(ctx, hud), map = createLineMap(hud), osd = createOsd(ctx, hud), tickets = createTickets(hud), stubs = createStubs(hud), vit = createVitals(ctx, hud), ammo = createAmmo(ctx, hud), plates = createPlates(hud), prompt = createPrompt(hud), world = createWorldFx(ctx, fx);
      parts.push({ update: (d, s) => score.update(d, s), reset: () => score.reset() }, { update: (_d, s) => map.update(s), reset: () => map.reset() }, osd, tickets, { update: (_d, s) => stubs.update(s), reset: () => stubs.reset() }, vit, ammo, plates, world, { update() {}, reset: () => prompt.set(null) }); map.reset();
      osdStop = on => osd.stop(on);
      const go = (s: string) => show(s), replay = () => act.restart();
      menu = createMenu(go, act); board = createBoard(act, { back: () => (phase === 'results' ? act.quitToMenu() : home()), replay: () => (phase === 'results' ? replay() : act.start()), canReplay: () => true });
      results = createResults(act, { board: (rows, me) => { show('board'); if (rows.length) board.show(rows, me); }, replay, menu: () => act.quitToMenu() });
      Object.assign(screens, { menu, board, results, pause: createPause(ctx, go, act), settings: createSettings(ctx, act, home), controls: createControls(home), credits: createCredits(home) });

      E.on('phase', e => setPhase(e.phase)); E.on('playerDeath', () => osd.glitch(1));
      E.on('score', e => { score.onScore(e.delta, e.total); world.onScore(e); });
      E.on('combo', e => score.onCombo(e)); E.on('comboEnd', e => score.onComboEnd(e)); E.on('reward', e => tickets.push(e));
      E.on('waveStart', e => { map.waveStart(e.wave, e.count, e.special); plates.wave(e); }); E.on('waveClear', e => { map.clear(); plates.clear(e); }); E.on('intermission', e => map.intermission(e.seconds, e.nextWave));
      E.on('zombieHit', e => world.onHit(e)); E.on('zombieKill', e => { world.onKill(e); map.kill(); });
      E.on('playerHit', e => { world.onPlayerHit(e); vit.hurt(); osd.glitch(Math.min(1, .3 + e.damage / 40)); }); E.on('explosion', () => osd.glitch(.35));
      E.on('dryfire', () => ammo.dry()); E.on('reload', e => ammo.reload(e)); E.on('weaponSwitch', () => ammo.reload({ stage: 'end', weapon: ctx.weapons.current, pos: [0, 0, 0] }));
      E.on('powerupSpawn', e => world.beacon(e)); E.on('powerupTake', e => { world.unbeacon(e.kind, e.pos); stubs.take(e.kind, e.duration); }); E.on('powerupEnd', e => stubs.end(e.kind)); E.on('announce', e => plates.announce(e));
      E.on('results', e => { recorded = true; results.open(e.stats, e.rank); if (activeName === 'results') results.enter?.(); });
      window.addEventListener('hud:prompt', e => prompt.set((e as CustomEvent).detail));
      window.addEventListener('keydown', e => {
        if (!active || active === boot || e.repeat && !e.code.startsWith('Arrow') && e.code !== 'Backspace') return;
        if (active.key?.(e)) { e.preventDefault(); e.stopImmediatePropagation(); return; }
        if (e.code === 'Escape' && ['settings', 'controls', 'credits'].includes(activeName)) { e.preventDefault(); e.stopImmediatePropagation(); sfx('click'); home(); }
      }, true);
      ready = true;
    },
    bootProgress(f, label) { mount(document.getElementById('ui') ?? document.body); boot.progress(f, label); },
    bootGate(mb) { mount(document.getElementById('ui') ?? document.body); return boot.gate(mb); },
    bootError(m) { mount(document.getElementById('ui') ?? document.body); show('boot'); boot.fail(m); },
    update(dt) {
      if (!ready) return; if (ctx.phase !== phase && ctx.phase) setPhase(ctx.phase);
      const sim = ctx.time?.dt ?? dt;
      if (phase === 'playing' || phase === 'dying') { if (phase === 'playing') clock.t += sim; for (const p of parts) p.update(dt, sim); }
      active?.update?.(dt);
    },
  };
}
export { prefs as uiPrefs };
