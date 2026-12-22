/** Bottom band and bodycam overlay: pouls ECG, ammunition, power-up stubs, prompts, OSD. */
import { anim, clamp, clock, flag, h, mmss, motion, prefs, sfx, text, tpl, $ } from '../dom.ts';
import { POWER, WEAPON } from '../line.ts';
import type { GameContext, GameEvents, PowerupKind } from '../../contracts.ts';

export function createVitals(ctx: GameContext, root: HTMLElement) {
  const el = tpl(`<section class="vitals" aria-label="Health"><div class="v-l"><b>100</b><span>Pouls</span></div><canvas></canvas><div class="v-bar"><i></i></div></section>`); root.append(el);
  const cv = $<HTMLCanvasElement>(el, 'canvas'), g = cv.getContext('2d')!, num = $(el, 'b'), bar = $(el, '.v-bar i'), W = 210, H = 46, D = 2; cv.width = W * D; cv.height = H * D; g.scale(D, D);
  let x = 0, py = H / 2, ph = 0, hp = -1, col = '';
  const wave = (p: number) => { const b = (c: number, w: number, a: number) => a * Math.exp(-(((p - c) / w) ** 2)); return b(.18, .03, .12) - b(.27, .010, .16) + b(.30, .012, 1) - b(.335, .013, .3) + b(.52, .045, .22); };
  return {
    el,
    hurt() { anim(el, [{ transform: 'none' }, { transform: 'translate3d(-7px,3px,0)', offset: .2 }, { transform: 'translate3d(5px,-2px,0)', offset: .5 }, { transform: 'none' }], { duration: 220 }); },
    update(dt: number) {
      const p = ctx.player, f = clamp(p.hp / (p.maxHp || 100)), n = Math.ceil(f * 100);
      if (n !== hp) { hp = n; text(num, String(n)); bar.style.transform = `scaleX(${f})`; col = f > .55 ? '#e9e6da' : f > .28 ? '#f2b632' : '#ff5a3c'; el.style.setProperty('--h', col); flag(el, 'low', f <= .28); }
      const bpm = f <= 0 ? 0 : 64 + (1 - f) * 92 + (p.sprinting ? 18 : 0), adv = Math.min(dt, .05) * 78, nx = x + adv;
      g.fillStyle = '#000'; g.globalCompositeOperation = 'destination-out'; g.fillRect(nx, 0, 20, H); if (nx + 20 > W) g.fillRect(0, 0, nx + 20 - W, H); g.globalCompositeOperation = 'source-over';
      g.strokeStyle = col; g.lineWidth = 2; g.lineCap = 'round'; g.beginPath(); g.moveTo(x, py);
      for (let i = 1; i <= 3; i++) { ph = (ph + (Math.min(dt, .05) / 3) * bpm / 60) % 1; py = H * .66 - (bpm ? wave(ph) : 0) * H * .56; g.lineTo(x + (adv * i) / 3, py); }
      g.stroke(); x = nx; if (x > W) { x -= W; }
    },
  };
}

export function createAmmo(ctx: GameContext, root: HTMLElement) {
  const el = tpl(`<section class="ammo" aria-label="Ammunition"><div class="a-top"><span class="a-name"></span><span class="a-slots"></span></div>
    <div class="a-row"><span class="a-gren"><svg viewBox="0 0 20 26"><path d="M7 2h7v4H7zM14 3l4 3v6"/><path class="b" d="M4 12a6.5 6.5 0 0 1 13 0v5a6.5 6.5 0 0 1-13 0z"/></svg><b>0</b><kbd>G</kbd></span><span class="a-mag"><b>0</b><b>0</b></span><span class="a-res">0</span></div><div class="a-ticks"></div></section>`); root.append(el);
  const name = $(el, '.a-name'), slots = $(el, '.a-slots'), mag = [...el.querySelectorAll<HTMLElement>('.a-mag b')], res = $(el, '.a-res'), gr = $(el, '.a-gren'), grN = $(el, '.a-gren b'), ticks = $(el, '.a-ticks');
  const hint = tpl(`<div class="hint"><kbd>R</kbd><span>Recharger</span></div>`), hintT = $(hint, 'span'); root.append(hint);
  let last = '', lm = -1, size = 0, tk: Element[] = [], reloading = false, own = '';
  return {
    el,
    dry() { anim(el, [{ transform: 'none' }, { transform: 'translate3d(6px,0,0)', offset: .3 }, { transform: 'translate3d(-4px,0,0)', offset: .6 }, { transform: 'none' }], { duration: 160 }); },
    reload(e: GameEvents['reload']) { reloading = e.stage !== 'end'; },
    update() {
      const w = ctx.weapons; if (!w?.ammo) return; const a = w.ammo(); if (!a) return; const inf = w.mods?.infiniteAmmo;
      const key = `${w.current}|${a.mag}|${a.magSize}|${a.reserve}|${w.grenades}|${reloading}|${inf}`; const o = (w.owned || []).join() + w.current;
      if (o !== own) { own = o; slots.replaceChildren(...(w.owned || []).map(q => { const b = h('i', q === w.current ? 'on' : '', WEAPON[q].key); return b; })); }
      if (key === last) return; last = key;
      text(name, WEAPON[w.current]?.fr ?? ''); text(res, inf ? '∞' : String(a.reserve)); text(grN, String(w.grenades | 0)); flag(gr, 'none', !w.grenades);
      if (a.mag !== lm) { const s = String(Math.min(99, a.mag)).padStart(2, '0'); mag.forEach((m, i) => { if (m.textContent !== s[i]) { m.textContent = s[i]; anim(m, [{ transform: 'rotateX(-70deg)', opacity: .5 }, { transform: 'none', opacity: 1 }], { duration: 90, easing: 'ease-out' }); } }); lm = a.mag; }
      if (a.magSize !== size) { size = a.magSize; ticks.replaceChildren(...Array.from({ length: Math.min(45, size) }, () => h('i'))); tk = [...ticks.children].reverse(); }
      tk.forEach((t, i) => flag(t, 'x', i >= a.mag));
      const low = a.mag <= Math.max(1, Math.floor(a.magSize * .25)), empty = a.mag + a.reserve <= 0; flag(el, 'low', low && !inf); flag(el, 'reloading', reloading);
      flag(hint, 'on', low && !reloading && !inf); flag(hint, 'crit', a.mag === 0); flag(hint, 'none', empty || a.reserve <= 0); text(hintT, a.reserve > 0 ? (a.mag ? 'Low — reload' : 'Empty — reload') : a.mag ? 'Last rounds' : 'No ammunition');
    },
    reset() { last = ''; reloading = false; },
  };
}

export function createStubs(root: HTMLElement) {
  const el = h('section', 'stubs'); el.setAttribute('aria-label', 'Power-ups'); root.append(el);
  const m = new Map<PowerupKind, { el: HTMLElement; bar: HTMLElement; s: HTMLElement; t: number; d: number; timed: boolean }>();
  const drop = (k: PowerupKind) => { const o = m.get(k); if (!o) return; m.delete(k); o.el.classList.add('torn'); anim(o.el, [{ transform: 'none', opacity: 1 }, { transform: 'translate3d(6px,-4px,0) rotate(3deg)', opacity: 1, offset: .25 }, { transform: 'translate3d(-30px,70px,0) rotate(-16deg)', opacity: 0 }], { duration: 480, easing: 'cubic-bezier(.4,0,.8,.6)', fill: 'forwards' }).onfinish = () => o.el.remove(); };
  return {
    el,
    take(kind: PowerupKind, dur: number) {
      const p = POWER[kind]; m.get(kind)?.el.remove(); const s = h('span', 'st-t'), bar = h('i', 'st-bar'), timed = dur > 0.5;
      const e = h('div', 'stub', h('b', p.code.length < 2 && /\W/.test(p.code) ? 'st-c sym' : 'st-c', p.code), h('div', 'st-n', h('strong', '', p.fr), h('small', '', p.en)), s, bar); e.style.setProperty('--c', p.c.bg); e.style.setProperty('--f', p.c.fg); el.prepend(e);
      m.set(kind, { el: e, bar, s, t: timed ? dur : 2.6, d: timed ? dur : 2.6, timed }); if (!timed) s.textContent = 'utilisé';
      anim(e, [{ transform: 'translate3d(-115%,0,0)' }, { transform: 'translate3d(-40%,0,0)', offset: .4 }, { transform: 'translate3d(-36%,0,0)', offset: .55 }, { transform: 'none' }], { duration: 260 }); sfx('print', { tier: 1 });
    },
    end: drop,
    update(simDt: number) { for (const [k, o] of m) { o.t -= simDt; if (o.t <= -.4 || (!o.timed && o.t <= 0)) { drop(k); continue; } const t = Math.max(0, o.t); o.bar.style.transform = `scaleX(${(t / o.d).toFixed(3)})`; if (o.timed) text(o.s, `${Math.ceil(t)} s`); flag(o.el, 'end', o.timed && t < 5); } },
    reset() { m.clear(); el.replaceChildren(); },
  };
}

/** Contextual prompt. Gameplay raises it with `window.dispatchEvent(new CustomEvent('hud:prompt', {detail:{key:'E', text:'…', sub:'…'}}))`; detail null hides it. */
export function createPrompt(root: HTMLElement) {
  const el = tpl(`<div class="prompt"><kbd>E</kbd><span><b></b><small></small></span></div>`); root.append(el); const k = $(el, 'kbd'), b = $(el, 'b'), s = $(el, 'small');
  return { el, set(d: { key?: string; text: string; sub?: string } | null) { flag(el, 'on', !!d); if (d) { text(k, d.key || 'E'); text(b, d.text); text(s, d.sub || ''); } } };
}

export function createOsd(ctx: GameContext, root: HTMLElement) {
  // text rides arcs so the overlay follows the barrel of the lens in that corner
  const el = tpl(`<svg class="osd" viewBox="0 0 400 96" aria-hidden="true"><defs><path id="oa" d="M0 13Q230 11 392 25"/><path id="ob" d="M0 34Q230 32 392 46"/><path id="oc" d="M0 55Q230 53 392 67"/></defs>
    <text><textPath href="#oa" startOffset="100%"><tspan class="rec">● REC</tspan><tspan dx="9" class="tm"></tspan></textPath></text>
    <text class="s"><textPath href="#ob" startOffset="100%">ORPHÉE C2 · UNITÉ 0417</textPath></text>
    <text class="s"><textPath href="#oc" startOffset="100%" class="osl"></textPath></text></svg>`); root.append(el);
  const tm = $(el, '.tm'), ln = $(el, '.osl'), rec = $(el, '.rec'), fps = h('div', 'fps'); root.append(fps); let last = -1, ft = 0;
  return {
    el,
    /** Recording cut: the camera marks the clip as ended. */
    stop(on: boolean) { rec.textContent = on ? '■ STOP' : '● REC'; rec.setAttribute('opacity', '1'); last = -1; },
    glitch(k: number) { if (motion.reduced) return; const j = () => `translate3d(${((Math.random() - .5) * 46 * k).toFixed(0)}px,${((Math.random() - .5) * 10 * k).toFixed(0)}px,0) skewX(${((Math.random() - .5) * 40 * k).toFixed(0)}deg)`; anim(el, [{ transform: j() }, { transform: j(), opacity: .3 }, { transform: j() }, { transform: 'none', opacity: 1 }], { duration: 150 + 160 * k, easing: 'steps(4,end)' }); },
    update(dt: number) {
      flag(el, 'off', !ctx.settings.bodycam); const s = Math.floor(clock.t * 2);
      if (s !== last) { last = s; text(tm, `${clock.date} ${clock.full}`); rec.setAttribute('opacity', s & 1 && ctx.phase !== 'dying' ? '.25' : '1'); const bat = Math.max(4, 61 - Math.floor(clock.t / 22)); text(ln, `CROIX-NOIRE · LIGNE 0 · BAT ${bat} %`); }
      flag(fps, 'on', ctx.settings.showFps); if (ctx.settings.showFps && (ft -= dt) <= 0 && ctx.engine?.stats) { ft = .5; const q = ctx.engine.stats; text(fps, `${Math.round(q.fps)} fps · cpu ${q.cpuMs.toFixed(1)} · gpu ${q.gpuMs.toFixed(1)} ms · ${q.renderW}×${q.renderH}`); }
    },
  };
}
export { mmss, prefs };
