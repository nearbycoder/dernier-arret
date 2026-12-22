/** Station plate slam + announcements (upper third, never over the aim point). */
import { anim, clamp, fmt, h, motion, sfx, tpl, $ } from '../dom.ts';
import { station } from '../line.ts';
import type { GameEvents } from '../../contracts.ts';

export function createPlates(root: HTMLElement) {
  const el = h('section', 'plates'); el.setAttribute('aria-live', 'polite'); root.append(el);
  let title = '', cur: HTMLElement | null = null, t = 0; const q: GameEvents['announce'][] = []; let note: HTMLElement | null = null, nt = 0;
  return {
    el,
    wave(e: GameEvents['waveStart']) {
      cur?.remove(); note?.remove(); note = null; const nm = station(e.wave), sub = e.title && e.title.toLowerCase() !== nm.toLowerCase() && !/^(wave|vague|station)\s*\d*$/i.test(e.title) ? e.title : '';
      const p = tpl(`<div class="slam"><div class="enamel plate"><div class="chip-c"><i class="chip a"></i><i class="chip b"></i></div><div class="pl-in"><span class="pl-k"></span><strong></strong></div></div><div class="hang enamel"><b class="lb">✦</b><span></span></div></div>`);
      $(p, '.pl-k').textContent = `Station ${e.wave}`; const st = $(p, 'strong'); st.textContent = nm; if (nm.length > 17) st.classList.add('long');
      const hang = $(p, '.hang'), txt = sub || (e.special ? e.special : ''); if (txt) $(hang, 'span').textContent = txt; else hang.remove(); if (e.special) p.classList.add('special');
      el.append(p); cur = p; title = e.title; t = 2.7; const pl = $(p, '.plate');
      anim(pl, [{ transform: 'translate3d(0,-26px,0) scale(1.75)', opacity: 0, easing: 'cubic-bezier(.6,0,1,.7)' }, { transform: 'scale(.975)', opacity: 1, offset: .32 }, { transform: 'translate3d(3px,3px,0) rotate(.35deg)', offset: .42 }, { transform: 'translate3d(-2px,-1px,0) rotate(-.2deg)', offset: .56 }, { transform: 'none', opacity: 1 }], { duration: 560 });
      if (txt) anim(hang, [{ transform: 'rotateX(-100deg)', opacity: 0 }, { transform: 'rotateX(34deg)', opacity: 1, offset: .4 }, { transform: 'rotateX(-18deg)', offset: .65 }, { transform: 'rotateX(8deg)', offset: .84 }, { transform: 'none' }], { duration: 760, delay: 260, fill: 'backwards' });
      if (!motion.reduced) for (let i = 0; i < 9; i++) { const c = h('i', 'flake'); c.style.left = `${8 + i * 10.5}%`; p.append(c); const d = (i - 4) * 16; anim(c, [{ transform: 'none', opacity: 0 }, { transform: `translate3d(${d * .3}px,4px,0)`, opacity: 1, offset: .04 }, { transform: `translate3d(${d}px,${90 + (i * 37) % 60}px,0) rotate(${d * 9}deg)`, opacity: 0 }], { duration: 700 + (i * 53) % 260, delay: 175, easing: 'cubic-bezier(.3,.1,.8,.6)', fill: 'both' }).onfinish = () => c.remove(); }
      setTimeout(() => sfx('waveSlam', { wave: e.wave, special: e.special }), motion.reduced ? 0 : 175);
    },
    clear(e: GameEvents['waveClear']) { this.announce({ text: 'Station desservie', sub: `+${fmt(e.bonus)} · précision ${Math.round(clamp(e.accuracy > 1 ? e.accuracy / 100 : e.accuracy) * 100)} %`, tier: 2 }); },
    announce(a: GameEvents['announce']) {
      if (cur && a.text === title) { const g = cur.querySelector('.hang'); if (g && a.sub) g.append(h('small', '', a.sub)); return; } // the wave title already hangs under the plate
      if (q.length > 3) q.shift(); q.push(a); },
    update(dt: number) {
      if (cur && (t -= dt) <= 0) { const c = cur; cur = null; const o = anim(c, [{ transform: 'none', opacity: 1, easing: 'cubic-bezier(.6,0,.8,.4)' }, { transform: 'translate3d(0,-128px,0) scale(.3)', opacity: 0 }], { duration: 330, fill: 'forwards' }); o.onfinish = () => c.remove(); }
      if (note && (nt -= dt) <= 0) { const n = note; note = null; anim(n, [{ opacity: 1, transform: 'none' }, { opacity: 0, transform: 'translate3d(0,-10px,0)' }], { duration: 200, fill: 'forwards' }).onfinish = () => n.remove(); }
      if (!note && !cur && q.length) {
        const a = q.shift()!; const n = h('div', `note k${a.tier}`, h('i', 'tact'), h('div', 'nt', h('strong', '', a.text), a.sub ? h('span', '', a.sub) : null), h('i', 'tact')); el.append(n); note = n; nt = q.length ? 1.1 : 1.9;
        anim(n, [{ clipPath: 'inset(0 50% 0 50%)', opacity: 1 }, { clipPath: 'inset(0 0 0 0)', opacity: 1 }], { duration: 240, easing: 'cubic-bezier(.2,.9,.2,1)' });
      }
    },
    reset() { cur?.remove(); note?.remove(); cur = note = null; q.length = 0; },
  };
}
