/** Kill rewards: a cardboard ticket feeds in from the right edge, is punched and stamped, then joins the stack. */
import { anim, clock, flag, fmt, h, motion, sfx, $ } from '../dom.ts';
import type { GameEvents } from '../../contracts.ts';

type Reward = GameEvents['reward'] & { n?: number };
interface Live { el: HTMLElement; body: HTMLElement; t: number; life: number; slot: number; punched: boolean; stamped: boolean; tier: number; out: boolean; }
const SLOTS = 3, meter = document.createElement('canvas').getContext('2d')!;
export function createTickets(root: HTMLElement) {
  const el = h('section', 'tickets'); el.setAttribute('aria-label', 'Rewards'); root.append(el);
  const queue: Reward[] = [], live: Live[] = []; let gate = 0, serial = 2347;

  function print(r: Reward) {
    const card = h('div', `ticket t${r.tier}`), body = h('div', 'tk-body');
    const n = r.n && r.n > 1 ? ` ×${r.n}` : '';
    const title = h('strong', '', r.title + n); { const room = r.tier === 3 ? 262 : 232, max = r.tier === 3 ? 39 : 34; meter.font = `850 ${max}px "DA Num"`; const w = meter.measureText((r.title + n).toUpperCase()).width; if (w > room) { const px = Math.max(20, Math.floor(max * room / w)); title.style.fontSize = `${px}px`; title.style.lineHeight = `${max * .92}px`; } }
    body.append(h('div', 'tk-band', h('b', '', r.tier === 3 ? '★' : '0')), h('div', 'tk-main', title, h('span', '', r.subtitle || 'Ligne 0 · aller simple'), h('small', '', `№ ${String(++serial).padStart(6, '0')}`)),
      h('div', 'tk-pts', `+${fmt(r.points)}`), h('div', 'tk-stamp', h('em', '', 'COMPOSTÉ'), h('em', '', clock.hhmm)));
    if (r.tier === 3) { body.append(h('div', 'tk-sheen')); card.append(h('div', 'tk-cover', h('b', '', 'CARNET'), h('span', '', 'Ligne 0'))); }
    card.append(body); el.append(card);
    const L: Live = { el: card, body, t: 0, life: [0, 2.3, 2.8, 3.8][r.tier] / (queue.length > 2 ? 1.6 : 1), slot: 0, punched: false, stamped: false, tier: r.tier, out: false };
    for (const o of live) if (!o.out) place(o, o.slot + 1);
    live.push(L); place(L, 0);
    // stepped feed, like a dot-matrix printer pushing card
    anim(body, [{ transform: 'translate3d(112%,0,0)' }, { transform: 'translate3d(70%,0,0)', offset: .25 }, { transform: 'translate3d(66%,0,0)', offset: .38 }, { transform: 'translate3d(24%,0,0)', offset: .66 }, { transform: 'translate3d(21%,0,0)', offset: .76 }, { transform: 'none' }], { duration: r.tier === 3 ? 300 : 230, easing: 'linear', fill: 'backwards' });
    const cover = card.querySelector('.tk-cover');
    if (cover) { anim(cover, [{ transform: 'translate3d(112%,0,0)' }, { transform: 'none', offset: .3 }, { transform: 'rotateY(0deg)', offset: .5, easing: 'cubic-bezier(.5,0,.2,1)' }, { transform: 'rotateY(-168deg)' }], { duration: 620, fill: 'both' }).onfinish = () => cover.remove(); if (motion.reduced) cover.remove(); }
    sfx('print', { tier: r.tier });
  }
  function place(l: Live, slot: number) {
    l.slot = slot; if (slot >= SLOTS) return leave(l);
    l.el.style.zIndex = String(10 - slot); l.el.style.transform = slot ? `translate3d(${slot * 5}px,${slot * 27}px,0) scale(${1 - slot * .045}) rotate(${slot % 2 ? .8 : -.7}deg)` : 'none'; flag(l.el, 'under', slot > 0);
  }
  function leave(l: Live) {
    if (l.out) return; l.out = true;
    anim(l.el, [{ transform: getComputedStyle(l.el).transform, opacity: 1 }, { transform: `translate3d(20px,${l.slot * 27 + 46}px,0) rotate(5deg) scale(.86)`, opacity: 0 }], { duration: 260, easing: 'cubic-bezier(.5,0,.9,.6)', fill: 'forwards' }).onfinish = () => { l.el.remove(); live.splice(live.indexOf(l), 1); };
    if (motion.reduced) setTimeout(() => l.el.remove(), 170);
  }
  function punch(l: Live) {
    l.punched = true; l.body.classList.add('punched');
    const s = l.tier === 3 ? 1.6 : 1;
    anim(l.el, [{ translate: '0 0' }, { translate: `${-3 * s}px ${5 * s}px`, offset: .25 }, { translate: `${2 * s}px ${-2 * s}px`, offset: .6 }, { translate: '0 0' }] as Keyframe[], { duration: 150 });
    if (!motion.reduced) { const chad = h('i', 'chad'); l.el.append(chad); anim(chad, [{ transform: 'none', opacity: 1 }, { transform: 'translate3d(-14px,-10px,0) rotate(70deg)', opacity: 1, offset: .2, easing: 'cubic-bezier(.4,0,1,.6)' }, { transform: 'translate3d(-34px,150px,0) rotate(400deg)', opacity: 0 }], { duration: 620, fill: 'forwards' }).onfinish = () => chad.remove(); }
    sfx('punch', { tier: l.tier });
  }
  return {
    el,
    push(r: Reward) {
      const same = queue.find(q => q.id === r.id); if (same) { same.n = (same.n || 1) + 1; same.points += r.points; if (r.tier > same.tier) same.tier = r.tier; return; }
      queue.push({ ...r }); if (queue.length > 6) queue.splice(queue.reduce((m, q, i) => (q.tier < queue[m].tier ? i : m), 0), 1);
    },
    update(dt: number) {
      gate -= dt;
      if (queue.length && gate <= 0) { const r = queue.shift()!; gate = r.tier === 3 ? .75 : queue.length > 2 ? .24 : .42; print(r); }
      for (let i = live.length - 1; i >= 0; i--) {
        const l = live[i]; if (l.out) continue; l.t += dt; const lag = l.tier === 3 ? .34 : 0;
        if (!l.punched && l.t > .3 + lag) punch(l);
        if (!l.stamped && l.t > .44 + lag) { l.stamped = true; l.body.classList.add('stamped'); const s = $(l.body, '.tk-stamp'); anim(s, [{ transform: 'rotate(-9deg) scale(2.1)', opacity: 0 }, { transform: 'rotate(-9deg) scale(.93)', opacity: 1, offset: .55 }, { transform: 'rotate(-9deg) scale(1)', opacity: .86 }], { duration: 150, easing: 'ease-in' }); sfx('stamp', { tier: l.tier }); }
        if (l.t > l.life) leave(l);
      }
    },
    reset() { queue.length = 0; for (const l of live) l.el.remove(); live.length = 0; },
  };
}
