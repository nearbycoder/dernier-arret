/** Score rolls like a split-flap counter; the combo is the line bullet in front of it. */
import { anim, clamp, flag, fmt, h, motion, sfx, text, tpl, $ } from '../dom.ts';
import { comboColour, tierOf } from '../line.ts';
import type { GameContext } from '../../contracts.ts';

const CELLS = 7, H = 58, STRIP = '01234567890'.split('').map(d => `<i>${d}</i>`).join('');
const R = 45, C = 2 * Math.PI * R;
const cracks = '<svg class="crack" viewBox="0 0 100 100"><path d="M52 2 L46 24 L58 38 L43 55 L55 72 L48 98 M58 38 L82 30 M43 55 L16 62 M46 24 L24 16" /></svg>';

export function createScore(ctx: GameContext, root: HTMLElement) {
  const el = tpl(`<section class="score" aria-label="Score">
    <div class="bullet" data-idle="1"><svg class="ring" viewBox="0 0 100 100"><circle class="rt" cx="50" cy="50" r="${R}"/><circle class="rv" cx="50" cy="50" r="${R}" stroke-dasharray="${C}"/></svg><div class="disc"><b>×1</b></div></div>
    <div class="sc-r"><div class="flaps">${`<span class="cell"><span class="strip">${STRIP}</span></span>`.repeat(CELLS)}</div>
    <div class="sc-sub"><span class="chain"><b>0</b> <em>chained</em></span><span class="gain"></span></div></div></section>`);
  root.append(el);
  const bullet = $(el, '.bullet'), disc = $(el, '.disc'), num = $(el, '.disc b'), ring = $<SVGCircleElement>(el, '.rv');
  const cells = [...el.querySelectorAll<HTMLElement>('.cell')].reverse(), strips = cells.map(c => c.firstElementChild as HTMLElement);
  const chain = $(el, '.chain'), chainN = $(el, '.chain b'), gain = $(el, '.gain');
  const pos = new Float64Array(CELLS), tgt = new Float64Array(CELLS), vel = new Float64Array(CELLS), drawn = new Float64Array(CELLS).fill(-1);
  let total = 0, mult = 1, win = 1, left = 0, lastRing = -1, pend = 0, pendT = 0, tick = 0;

  function setTotal(v: number, instant = false) {
    v = Math.min(9999999, Math.max(0, Math.round(v))); total = v; let q = v;
    for (let i = 0; i < CELLS; i++) {
      tgt[i] = q; // absolute count, so every digit keeps rolling forward
      if (instant || Math.abs(tgt[i] - pos[i]) > 12) pos[i] = instant ? q : q - 12;
      flag(cells[i], 'lead', q === 0 && i > 0); q = Math.floor(q / 10);
    }
  }
  setTotal(0, true);

  function breakBullet(chainN: number) {
    if (!motion.reduced) for (const side of ['a', 'b']) {
      const half = h('div', `disc shard ${side}`); half.style.background = disc.style.background; half.style.color = disc.style.color; half.innerHTML = `<b>${num.textContent}</b>${cracks}`;
      bullet.append(half); const s = side === 'a' ? -1 : 1;
      anim(half, [
        { transform: 'translate3d(0,0,0)', opacity: 1, offset: 0 }, { transform: `translate3d(${s * 2}px,1px,0) rotate(${s * 2}deg)`, opacity: 1, offset: .22, easing: 'cubic-bezier(.5,0,.9,.5)' },
        { transform: `translate3d(${s * 26}px,190px,0) rotate(${s * 58}deg)`, opacity: 0 }], { duration: 820, fill: 'forwards' }).onfinish = () => half.remove();
    }
    sfx('comboBreak', { chain: chainN });
  }

  return {
    el,
    onScore(delta: number, t: number) {
      setTotal(t); pend = pendT > 0 ? pend + delta : delta; pendT = 1.1;
      text(gain, `+${fmt(pend)}`); anim(gain, [{ transform: 'translateY(9px)', opacity: .2 }, { transform: 'none', opacity: 1 }], { duration: 140, easing: 'ease-out' });
      gain.style.opacity = '1';
    },
    onCombo(e: { mult: number; chain: number; window: number; left: number }) {
      const up = e.mult > mult, down = e.mult < mult && e.chain > 0, changed = e.mult !== mult; win = e.window || 1; left = e.left; mult = e.mult;
      if (changed) { const c = comboColour(mult); disc.style.background = c.bg; disc.style.color = c.fg; ring.style.stroke = c.bg; text(num, `×${String(mult).replace('.', ',')}`); }
      flag(bullet, 'on', mult > 1 || e.chain > 0); flag(bullet, 'long', String(mult).length > 1); flag(chain, 'on', e.chain > 1); text(chainN, String(e.chain));
      if (down) { // a hit costs one line
        anim(bullet, [{ transform: 'none' }, { transform: 'translate3d(-6px,5px,0) rotate(-12deg)', offset: .2 }, { transform: 'translate3d(4px,2px,0) rotate(7deg)', offset: .5 }, { transform: 'none' }], { duration: 260 }); sfx('comboBreak', { chain: e.chain, partial: true });
      } else if (up) {
        const k = 1 + .16 + Math.min(.34, tierOf(mult) * .04);
        anim(bullet, [{ transform: 'scale(1)' }, { transform: `scale(${k}) rotate(-7deg)`, offset: .16 }, { transform: `scale(${k * .96}) rotate(6deg)`, offset: .3 }, { transform: `scale(${1 + (k - 1) * .4}) rotate(-3deg)`, offset: .48 }, { transform: 'scale(.97)', offset: .72 }, { transform: 'none' }], { duration: 460, easing: 'ease-out' });
        if (!motion.reduced) { const w = h('div', 'wave'); w.style.borderColor = comboColour(mult).bg; bullet.append(w); anim(w, [{ transform: 'scale(.9)', opacity: .9 }, { transform: 'scale(2.1)', opacity: 0 }], { duration: 520, easing: 'cubic-bezier(.1,.7,.3,1)' }).onfinish = () => w.remove(); }
        sfx('comboUp', { mult, tier: tierOf(mult) });
      } else if (e.left >= win * .98) anim(disc, [{ transform: 'scale(1.09)' }, { transform: 'none' }], { duration: 150, easing: 'ease-out' });
    },
    onComboEnd(e: { mult: number; chain: number }) {
      if (e.mult > 1) breakBullet(e.chain);
      mult = 1; left = 0; const c = comboColour(1); disc.style.background = c.bg; disc.style.color = c.fg; text(num, '×1');
      flag(bullet, 'on', false); flag(bullet, 'long', false); flag(chain, 'on', false);
      if (e.mult > 1) anim(disc, [{ transform: 'scale(.4)', opacity: 0 }, { transform: 'scale(.4)', opacity: 0, offset: .4 }, { transform: 'none', opacity: 1 }], { duration: 620, easing: 'cubic-bezier(.2,1.5,.4,1)' });
    },
    update(dt: number, simDt: number) {
      if (ctx.stats && ctx.stats.score !== total && pendT <= 0) setTotal(ctx.stats.score, ctx.stats.score < total);
      for (let i = 0; i < CELLS; i++) {
        const d = tgt[i] - pos[i];
        if (d !== 0 || vel[i] !== 0) { // critically damped-ish spring with a hair of overshoot
          if (motion.reduced) { pos[i] = tgt[i]; vel[i] = 0; } else {
            const s = Math.min(dt, 1 / 30); vel[i] += (d * 210 - vel[i] * 23) * s; pos[i] += vel[i] * s;
            if (Math.abs(tgt[i] - pos[i]) < .004 && Math.abs(vel[i]) < .05) { pos[i] = tgt[i]; vel[i] = 0; }
          }
        }
        if (drawn[i] !== pos[i]) { drawn[i] = pos[i]; const m = ((pos[i] % 10) + 10) % 10; strips[i].style.transform = `translate3d(0,${(-m * H).toFixed(1)}px,0)`; }
      }
      if (pendT > 0 && (pendT -= dt) <= 0) gain.style.opacity = '0';
      if (left > 0) left = Math.max(0, left - simDt);
      const f = clamp(left / win), q = Math.round(f * 240);
      if (q !== lastRing) { lastRing = q; ring.style.strokeDashoffset = String(C * (1 - f)); flag(bullet, 'hot', f < .3 && f > 0 && mult > 1); }
      if (f < .3 && f > 0 && mult > 1 && (tick -= dt) <= 0) { tick = .16 + f * .5; sfx('tick', { left, mult }); }
    },
    reset() { setTotal(0, true); this.onComboEnd({ mult: 1, chain: 0 }); pendT = 0; gain.style.opacity = '0'; },
  };
}
