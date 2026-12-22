import type { GameActions, GameContext, GameSettings } from '../../contracts.ts';
import { h, prefs, savePrefs, sfx, text } from '../dom.ts';
import { panel, type Screen } from './parts.ts';

type NumKey = 'sensitivity' | 'fov' | 'masterVolume' | 'musicVolume' | 'sfxVolume' | 'renderScale' | 'motion';
export function createSettings(ctx: GameContext, act: GameActions, back: () => void): Screen {
  const p = panel('Réglages', 'Settings', back, 'settings'); const sync: (() => void)[] = []; const S = () => ctx.settings;
  const set = (s: Partial<GameSettings>) => { act.applySettings(s); Object.assign(ctx.settings, s); sync.forEach(f => f()); };
  let col: HTMLElement; const group = (t: string) => { const g = h('fieldset', 'grp', h('legend', '', t)); col.append(g); return g; };
  const row = (g: HTMLElement, label: string, help: string, ctl: HTMLElement) => { g.append(h('div', 'row', h('div', 'rl', h('span', '', label), help ? h('small', '', help) : null), ctl)); };
  function slider(g: HTMLElement, k: NumKey, label: string, help: string, min: number, max: number, step: number, show: (v: number) => string) {
    const i = h('input', 'rng'); i.type = 'range'; i.min = String(min); i.max = String(max); i.step = String(step); i.setAttribute('aria-label', label); const o = h('output'); const w = h('div', 'sl', i, o);
    const up = () => { const v = S()[k]; if (document.activeElement !== i || +i.value !== v) i.value = String(v); i.style.setProperty('--p', `${((v - min) / (max - min)) * 100}%`); text(o, show(v)); };
    i.addEventListener('input', () => { set({ [k]: +i.value }); sfx('tick', { ui: true }); }); sync.push(up); row(g, label, help, w);
  }
  function choice<T extends string | boolean>(g: HTMLElement, label: string, help: string, opts: [T, string][], get: () => T, put: (v: T) => void) {
    const w = h('div', 'seg'); w.setAttribute('role', 'radiogroup'); w.setAttribute('aria-label', label);
    const bs = opts.map(([v, t]) => { const b = h('button', '', t); b.type = 'button'; b.setAttribute('role', 'radio'); b.addEventListener('click', () => { put(v); sfx('punch', { ui: true }); sync.forEach(f => f()); }); w.append(b); return b; });
    w.addEventListener('keydown', e => { const d = e.code === 'ArrowRight' ? 1 : e.code === 'ArrowLeft' ? -1 : 0; if (!d) return; e.preventDefault(); const i = (bs.indexOf(document.activeElement as HTMLButtonElement) + d + bs.length) % bs.length; bs[i].focus(); bs[i].click(); });
    sync.push(() => bs.forEach((b, i) => { const on = get() === opts[i][0]; b.setAttribute('aria-checked', String(on)); b.tabIndex = on ? 0 : -1; })); row(g, label, help, w);
  }
  const yn = (g: HTMLElement, k: 'invertY' | 'bodycam' | 'gore' | 'hdr' | 'showFps', label: string, help = '') => choice<boolean>(g, label, help, [[true, 'On'], [false, 'Off']], () => S()[k], v => set({ [k]: v }));
  const pct = (v: number) => `${Math.round(v * 100)} %`;
  const L = h('div', 'col'), R = h('div', 'col'); p.body.append(L, R);
  col = L; let g = group('Image');
  choice(g, 'Quality', '', [['low', 'Low'], ['medium', 'Medium'], ['high', 'High'], ['ultra', 'Ultra']], () => S().quality, v => set({ quality: v }));
  slider(g, 'renderScale', 'Render scale', 'Lower is faster', .5, 1.5, .05, pct);
  if (S().fov > 5) slider(g, 'fov', 'Field of view', '', 60, 110, 1, v => `${v}°`); else slider(g, 'fov', 'Field of view', '', .8, 1.25, .01, pct);
  yn(g, 'hdr', 'HDR output', 'Needs an HDR display'); yn(g, 'bodycam', 'Bodycam overlay', 'Recording text and lens'); yn(g, 'gore', 'Gore'); yn(g, 'showFps', 'Frame rate');
  col = R; g = group('Son · Sound');
  slider(g, 'masterVolume', 'Master', '', 0, 1, .01, pct); slider(g, 'musicVolume', 'Music', '', 0, 1, .01, pct); slider(g, 'sfxVolume', 'Effects', '', 0, 1, .01, pct);
  g = group('Visée · Aim'); slider(g, 'sensitivity', 'Mouse sensitivity', '', .1, 3, .05, v => v.toFixed(2)); yn(g, 'invertY', 'Invert vertical');
  choice<boolean>(g, 'Centre dot', 'Hides while aiming', [[true, 'On'], [false, 'Off']], () => prefs.dot, v => savePrefs({ dot: v }));
  g = group('Confort · Comfort'); slider(g, 'motion', 'Camera movement', 'Head-bob and shake', 0, 1, .05, pct);
  choice<boolean>(g, 'Interface motion', '', [[false, 'Full'], [true, 'Reduced']], () => prefs.calm, v => savePrefs({ calm: v }));
  return { el: p.el, enter() { sync.forEach(f => f()); p.enter(); } };
}
