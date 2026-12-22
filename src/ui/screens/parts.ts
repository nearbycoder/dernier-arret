import { anim, h, sfx, tpl } from '../dom.ts';

export interface Screen { el: HTMLElement; enter?(): void; leave?(): void; key?(e: KeyboardEvent): boolean | void; update?(dt: number): void; }
export interface Item { fr: string; en: string; run(): void; big?: boolean; }

/** Menu as a line diagram: each option is a stop, the train waits at the focused one. */
export function lineMenu(items: Item[]) {
  const el = h('nav', 'lmenu'); const train = h('i', 'lm-cab'), rail = h('i', 'lm-rail'); el.append(rail, train);
  const btns = items.map((it, i) => {
    const b = h('button', it.big ? 'stopb big' : 'stopb', h('i', 'sd'), h('span', 'fr', it.fr), h('span', 'en', it.en)); b.type = 'button';
    b.addEventListener('click', () => { sfx('click'); anim(b, [{ transform: 'none' }, { transform: 'translate3d(6px,0,0)' }, { transform: 'none' }], { duration: 120 }); it.run(); });
    b.addEventListener('pointerenter', () => b.focus({ preventScroll: true }));
    b.addEventListener('focus', () => { if (cur !== i) { cur = i; sfx('hover'); } place(i); });
    el.append(b); return b;
  });
  let cur = -1;
  const y = (i: number) => btns[i].offsetTop + btns[i].offsetHeight / 2;
  function place(i: number) { train.style.transform = `translate3d(0,${y(i)}px,0)`; btns.forEach((b, j) => b.classList.toggle('on', j === i)); }
  return { el, btns, focus(i = 0) { cur = i; btns[i].focus({ preventScroll: true }); place(i); }, move(d: number) { const i = (cur + d + btns.length) % btns.length; btns[i].focus({ preventScroll: true }); } };
}
export const arrows = (e: KeyboardEvent) => (e.code === 'ArrowDown' ? 1 : e.code === 'ArrowUp' ? -1 : 0);
export const enamel = (html: string, cls = '') => tpl(`<div class="enamel plate ${cls}"><div class="chip-c"><i class="chip a"></i><i class="chip b"></i></div><div class="pl-in">${html}</div></div>`);

/** Framed panel with an enamel header; body scrolls if the window is short. */
export function panel(fr: string, en: string, back: () => void, cls = '') {
  const el = h('section', `screen veil ${cls}`), box = h('div', 'panel'), body = h('div', 'p-body');
  const b = h('button', 'back', h('kbd', '', 'Esc'), h('span', '', 'Back')); b.type = 'button'; b.addEventListener('click', () => { sfx('click'); back(); }); b.addEventListener('pointerenter', () => sfx('hover'));
  box.append(h('header', 'enamel', h('h2', '', fr), h('span', '', en), b), body); el.append(box);
  return { el, body, back: b, enter() { anim(box, [{ opacity: 0, transform: 'translate3d(0,22px,0)' }, { opacity: 1, transform: 'none' }], { duration: 220, easing: 'cubic-bezier(.2,.8,.2,1)' }); (body.querySelector<HTMLElement>('[tabindex="0"],input') ?? b).focus({ preventScroll: true }); body.scrollTop = 0; } };
}
