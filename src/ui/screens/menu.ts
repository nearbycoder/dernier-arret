import { assetFetch } from '../../assets.ts';
import type { GameActions, GameContext, LeaderboardEntry } from '../../contracts.ts';
import { anim, fmt, h, motion, tpl, $ } from '../dom.ts';
import { station } from '../line.ts';
import { arrows, lineMenu, panel, type Item, type Screen } from './parts.ts';

export function createMenu(go: (s: string) => void, act: GameActions): Screen & { best(e?: LeaderboardEntry): void } {
  const el = tpl(`<section class="screen menu"><div class="mshade"></div><svg class="mline" aria-hidden="true"><path pathLength="1" d="M4000 482H131a32 32 0 0 0-32 32V534"/></svg><h1 class="lock"><span class="l1">Dernier</span><span class="l2" aria-label="Arrêt">Arret<svg class="cx" viewBox="0 0 92 29" aria-hidden="true"><path d="M0 29V17L36 0H56L92 17V29H78L46 14L14 29Z"/></svg></span></h1><p class="lock-s"><b class="lb">0</b><span>Croix-Noire · direction Au-delà</span></p><aside class="best"></aside></section>`);
  const m = lineMenu([{ fr: 'Descendre', en: 'Start run', run: () => act.start(), big: true }, { fr: 'Départs', en: 'Leaderboard', run: () => go('board') }, { fr: 'Réglages', en: 'Settings', run: () => go('settings') }, { fr: 'Commandes', en: 'Controls', run: () => go('controls') }, { fr: 'Crédits', en: 'Credits', run: () => go('credits') }]);
  el.append(m.el); const best = $(el, '.best'), l1 = $(el, '.l1'), l2 = $(el, '.l2');
  return {
    el,
    best(e) { best.replaceChildren(); if (e) best.append(h('span', '', 'Meilleur trajet · Best run'), h('b', '', fmt(e.score)), h('span', '', `${e.name} — ${station(e.wave)}`)); },
    enter() {
      m.focus(0); const o = { duration: 620, easing: 'cubic-bezier(.16,.9,.2,1)', fill: 'backwards' as const };
      anim(l1, [{ transform: 'translate3d(-60px,0,0)', opacity: 0 }, { transform: 'none', opacity: 1 }], o); anim(l2, [{ transform: 'translate3d(-60px,0,0)', opacity: 0 }, { transform: 'none', opacity: 1 }], { ...o, delay: 90 });
      if (!motion.reduced) $(el, '.mline path').animate([{ strokeDasharray: '1', strokeDashoffset: 1 }, { strokeDasharray: '1', strokeDashoffset: 0 }], { duration: 900, easing: 'cubic-bezier(.4,0,.1,1)' });
      m.btns.forEach((b, i) => anim(b, [{ transform: 'translate3d(-24px,0,0)', opacity: 0 }, { transform: 'none', opacity: 1 }], { duration: 340, delay: 260 + i * 55, easing: 'ease-out', fill: 'backwards' }));
    },
    key(e) { const d = arrows(e); if (d) { m.move(d); return true; } },
  };
}
export function createPause(ctx: GameContext, go: (s: string) => void, act: GameActions): Screen {
  const el = tpl(`<section class="screen veil pause"><div class="p-col"><h2>Arrêt prolongé</h2><p class="p-s">Paused</p></div><dl class="p-st"></dl></section>`); const st = $(el, '.p-st');
  const items: Item[] = [{ fr: 'Reprendre', en: 'Resume', run: () => act.resume(), big: true }, { fr: 'Réglages', en: 'Settings', run: () => go('settings') }, { fr: 'Commandes', en: 'Controls', run: () => go('controls') }, { fr: 'Recommencer', en: 'Restart run', run: () => act.restart() }, { fr: 'Remonter', en: 'Quit to menu', run: () => act.quitToMenu() }];
  const m = lineMenu(items); $(el, '.p-col').append(m.el);
  return { el, enter() { const s = ctx.stats; st.replaceChildren(...([['Score', fmt(s.score)], ['Station', `${s.wave} — ${station(s.wave)}`], ['Kills', fmt(s.kills)]] as const).map(([a, b]) => h('div', '', h('dt', '', a), h('dd', '', b)))); m.focus(0); }, key(e) { const d = arrows(e); if (d) { m.move(d); return true; } if (e.code === 'Escape') { act.resume(); return true; } } };
}
const KEYS: [string, [string[], string][]][] = [
  ['Se déplacer · Move', [[['Z / W', 'Q / A', 'S', 'D'], 'Walk'], [['Shift'], 'Sprint'], [['Ctrl', 'C'], 'Crouch'], [['Space'], 'Jump'], [['F'], 'Weapon light']]],
  ['Tirer · Shoot', [[['Left click'], 'Fire'], [['Right click'], 'Aim'], [['R'], 'Reload'], [['1', '2', '3', '4'], 'Weapons'], [['Wheel'], 'Next weapon']]],
  ['Survivre · Survive', [[['V'], 'Melee'], [['G'], 'Grenade'], [['E'], 'Interact'], [['Esc'], 'Pause']]],
];
export function createControls(back: () => void): Screen {
  const p = panel('Commandes', 'Controls', back, 'controls');
  for (const [t, ks] of KEYS) p.body.append(h('div', 'grp', h('h3', '', t), ...ks.map(([k, a]) => h('div', 'kr', h('span', 'ks', ...k.map(x => h('kbd', '', x))), h('span', '', a)))));
  return p;
}
interface Credit { title: string; author: string; licence: string; source: string; usedFor: string; area?: string; }
export function createCredits(back: () => void): Screen {
  const p = panel('Crédits', 'Credits', back, 'credits'); let loaded = false; p.body.tabIndex = 0;
  return { el: p.el, async enter() {
    p.enter(); p.body.focus({ preventScroll: true }); if (loaded) return; p.body.replaceChildren(h('p', 'lead', 'Loading credits…'));
    try {
      const list: Credit[] = await (await assetFetch('/assets/ui/credits.json')).json(); loaded = true; p.body.replaceChildren(h('p', 'lead', 'Dernier Arrêt is an original game set in an invented station. It is built with the open-licence work below, with thanks to every author.'));
      const by = new Map<string, Credit[]>(); for (const c of list) { const a = c.area || 'other'; by.set(a, [...(by.get(a) || []), c]); }
      for (const [a, cs] of by) p.body.append(h('div', 'cr-g', h('h3', '', a), ...cs.map(c => { const l = h('a', '', c.title); if (/^https?:/.test(c.source)) { l.href = c.source; l.target = '_blank'; l.rel = 'noreferrer noopener'; } return h('div', 'cr', l, h('span', '', c.author), h('em', '', c.licence)); })));
    } catch { p.body.replaceChildren(h('p', 'lead', 'The credits file could not be read. The same list is in the credits folder of the project.')); }
  } };
}
