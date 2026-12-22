/** Tiny DOM toolkit for the overlay: element builder, WAAPI helper, sound hooks, formatting. */
export type UiSound = 'hover' | 'click' | 'flap' | 'punch' | 'stamp' | 'comboUp' | 'comboBreak' | 'waveSlam' | 'tick' | 'print';
export const sfx = (name: UiSound, detail: Record<string, unknown> = {}) => { window.dispatchEvent(new CustomEvent('ui:' + name, { detail })); };

type Kid = Node | string | null | undefined | false;
export function h<K extends keyof HTMLElementTagNameMap>(tag: K, cls = '', ...kids: Kid[]): HTMLElementTagNameMap[K] {
  const e = document.createElement(tag); if (cls) e.className = cls;
  for (const k of kids) if (k) e.append(k);
  return e;
}
/** Parses static (trusted, authored here) markup into one element. Never pass user text. */
export function tpl<T extends Element = HTMLElement>(markup: string): T {
  const t = document.createElement('template'); t.innerHTML = markup.trim(); return t.content.firstElementChild as T;
}
export const $ = <T extends Element = HTMLElement>(root: ParentNode, sel: string) => root.querySelector(sel) as T;

export const motion = { reduced: matchMedia('(prefers-reduced-motion: reduce)').matches };
export function anim(el: Element, frames: Keyframe[] | PropertyIndexedKeyframes, o: KeyframeAnimationOptions & { duration: number }): Animation {
  if (motion.reduced) { // keep opacity changes, drop travel/scale/shake
    const f = (Array.isArray(frames) ? frames : []).map(({ transform: _t, clipPath: _c, ...r }) => r as Keyframe);
    return el.animate(f.some(k => 'opacity' in k) ? f : [], { ...o, duration: Math.min(o.duration, 160) });
  }
  return el.animate(frames, o);
}
export const clamp = (x: number, a = 0, b = 1) => (x < a ? a : x > b ? b : x);
export const lerp = (a: number, b: number, t: number) => a + (b - a) * t;
export const NB = '\u202f';
export const fmt = (n: number) => Math.round(n).toString().replace(/\B(?=(\d{3})+(?!\d))/g, NB);
export const pad = (n: number, w = 2) => Math.floor(n).toString().padStart(w, '0');
export const mmss = (s: number) => `${pad(s / 60)}:${pad(s % 60)}`;
/** textContent writer that skips identical writes (no needless layout). */
export function text(el: Element & { _t?: string }, s: string) { if (el._t !== s) { el._t = s; el.textContent = s; } }
export function flag(el: Element, cls: string, on: boolean) { if (el.classList.contains(cls) !== on) el.classList.toggle(cls, on); }

/** In-fiction clock: the recording starts at 23:47:00 on the last night of service. */
export const clock = { t: 0, get hhmm() { const m = 23 * 60 + 47 + Math.floor(this.t / 60); return `${pad((m / 60) % 24)}:${pad(m % 60)}`; }, get full() { return `${this.hhmm}:${pad(this.t % 60)}`; }, get date() { return this.t >= 780 ? '15-11-2027' : '14-11-2027'; } };

/** Preferences that belong to the overlay only (GameSettings stays the engine/gameplay contract). */
export interface UiPrefs { dot: boolean; calm: boolean; }
const KEY = 'da.ui';
export const prefs: UiPrefs = { dot: true, calm: motion.reduced, ...read() };
function read(): Partial<UiPrefs> { try { return JSON.parse(localStorage.getItem(KEY) || '{}'); } catch { return {}; } }
export function savePrefs(p: Partial<UiPrefs>) { Object.assign(prefs, p); motion.reduced = prefs.calm; document.documentElement.classList.toggle('da-calm', prefs.calm); try { localStorage.setItem(KEY, JSON.stringify(prefs)); } catch { /* private window */ } }
