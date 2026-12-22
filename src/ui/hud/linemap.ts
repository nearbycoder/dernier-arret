/** Wave progress = line map. Every wave is a station; the current dot fills as passengers are "carried". */
import { anim, clamp, flag, h, sfx, text, tpl, $ } from '../dom.ts';
import { isInterchange, station } from '../line.ts';

const GAP = 128, LEFT = 150, R = 7.2, C = 2 * Math.PI * R;
export function createLineMap(root: HTMLElement) {
  const el = tpl(`<section class="linemap" aria-label="Wave progress"><div class="lm-win"><div class="lm-track"><div class="rail"></div><div class="rail done"></div><div class="lm-train"></div></div></div>
    <div class="lm-cap"><b></b><span></span></div></section>`);
  root.append(el);
  const track = $(el, '.lm-track'), done = $(el, '.rail.done'), train = $(el, '.lm-train'), name = $(el, '.lm-cap b'), info = $(el, '.lm-cap span');
  const stops = new Map<number, HTMLElement>(), special = new Map<number, boolean>();
  let heading = 0, wave = 0, count = 0, kills = 0, travel = -1, travelT = 0, lastF = -1, lastSec = -1;
  const x = (w: number) => (w - 1) * GAP;

  function stop(w: number) {
    let s = stops.get(w); if (s) return s;
    s = h('div', 'stop'); s.style.transform = `translate3d(${x(w)}px,0,0)`;
    s.innerHTML = `<svg viewBox="-16 -16 32 32"><rect class="cap" x="-10" y="-15" width="20" height="30" rx="10"/><circle class="o" r="10"/><circle class="f" r="${R}" stroke-dasharray="${C}" stroke-dashoffset="${C}" transform="rotate(-90)"/></svg><i></i>`;
    $(s, 'i').textContent = String(w); track.append(s); stops.set(w, s); return s;
  }
  function layout() {
    for (let w = Math.max(1, wave - 2); w <= wave + 5; w++) { const s = stop(w); flag(s, 'past', w < wave); flag(s, 'cur', w === wave); flag(s, 'x', special.get(w) ?? isInterchange(w)); }
    for (const [w, s] of stops) if (w < wave - 2 || w > wave + 6) { s.remove(); stops.delete(w); }
    track.style.transform = `translate3d(${LEFT - x(Math.max(1, wave))}px,0,0)`;
    done.style.transform = `translate3d(${-GAP * 3}px,0,0) scaleX(${(x(Math.max(1, wave)) + GAP * 3) / 100})`;
  }
  function fill(f: number) { const c = stops.get(wave)?.querySelector<SVGElement>('.f'); if (c) c.style.strokeDashoffset = String(C * (1 - f)); }
  return {
    el,
    waveStart(w: number, n: number, sp?: string) {
      heading = 0; wave = w; count = n; kills = 0; travel = -1; flag(el, 'moving', false); special.set(w, !!sp || isInterchange(w)); layout(); fill(0); text(name, station(w)); this.info();
      const s = stop(w); anim(s.firstElementChild!, [{ transform: 'scale(.5)' }, { transform: 'scale(1.5)', offset: .4 }, { transform: 'none' }], { duration: 420, easing: 'ease-out' });
    },
    kill() { kills++; fill(clamp(kills / Math.max(1, count))); this.info(); const s = stops.get(wave); if (s) anim(s.firstElementChild!, [{ transform: 'scale(1.22)' }, { transform: 'none' }], { duration: 170, easing: 'ease-out' }); },
    info() { const n = Math.max(0, count - kills); text(info, n ? `${n} left` : 'cleared'); },
    clear() { fill(1); text(info, 'cleared'); },
    /** The train physically travels the segment while the break counts down. */
    intermission(sec: number, next: number) { if (next <= wave) return; if (travel > 0 && next === heading) { const el2 = travel - sec; if (Math.abs(el2 - travelT) > 1.2) travelT = Math.max(0, el2); return; } heading = next; travel = Math.max(1, sec); travelT = 0; lastSec = -1; lastF = -1; stop(next); flag(el, 'moving', true); text(name, station(next)); },
    update(simDt: number) {
      if (travel <= 0) return;
      travelT = Math.min(travel, travelT + simDt); const f = travelT / travel, e = f * f * (3 - 2 * f), q = Math.round(e * 400), s = Math.ceil(travel - travelT);
      if (q !== lastF) { lastF = q; const px = x(wave) + e * GAP; train.style.transform = `translate3d(${px}px,0,0)`; done.style.transform = `translate3d(${-GAP * 3}px,0,0) scaleX(${(px + GAP * 3) / 100})`; }
      if (s !== lastSec) { lastSec = s; text(info, s > 0 ? `arriving in ${s} s` : 'arriving'); if (s <= 3 && s > 0) sfx('tick', { left: s }); }
    },
    reset() { wave = 0; count = kills = 0; travel = -1; special.clear(); for (const s of stops.values()) s.remove(); stops.clear(); flag(el, 'moving', false); wave = 1; layout(); text(name, station(1)); text(info, ''); },
  };
}
