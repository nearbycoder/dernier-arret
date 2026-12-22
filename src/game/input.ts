// Pointer-lock mouse + physical-key keyboard + optional gamepad → one InputState per frame.
// KeyboardEvent.code is positional, so KeyW/A/S/D is WASD on QWERTY and ZQSD on AZERTY with no setting.
import type { GameSettings, InputState } from '../contracts.ts';

export type Held = 'forward' | 'back' | 'left' | 'right' | 'fire' | 'aim' | 'sprint' | 'crouch';
export type Edge = 'firePressed' | 'reload' | 'melee' | 'grenade' | 'interact' | 'flashlight' | 'jump' | 'pause' | 'slot1' | 'slot2' | 'slot3' | 'slot4';
export interface InputController {
  state: InputState; poll(): void; requestLock(): void; exitLock(): void; dispose(): void;
  /** called when an active pointer lock is lost (Esc, alt-tab) */ onLockLost: (() => void) | null;
  /** called last in poll(): bots/scripts rewrite the frame's state here */ override: ((s: InputState) => void) | null;
  /** false disables device input (deterministic stepping) */ devices: boolean;
}
export const emptyInput = (): InputState => ({ move: [0, 0], look: [0, 0], fire: false, firePressed: false, aim: false, reload: false, melee: false, grenade: false, interact: false, flashlight: false, sprint: false, crouch: false, jump: false, weaponSlot: 0, wheel: 0, pause: false, locked: false });

const HELD: Record<string, Held> = { KeyW: 'forward', ArrowUp: 'forward', KeyS: 'back', ArrowDown: 'back', KeyA: 'left', ArrowLeft: 'left', KeyD: 'right', ArrowRight: 'right', ShiftLeft: 'sprint', ShiftRight: 'sprint', ControlLeft: 'crouch' };
const EDGE: Record<string, Edge> = { KeyR: 'reload', KeyV: 'melee', KeyG: 'grenade', KeyE: 'interact', KeyF: 'flashlight', Space: 'jump', KeyP: 'pause', Escape: 'pause', Digit1: 'slot1', Digit2: 'slot2', Digit3: 'slot3', Digit4: 'slot4' };

export function createInput(canvas: HTMLElement, _settings: GameSettings): InputController {
  const s = emptyInput(), keys = new Set<string>(), edges = new Set<Edge>(), btn = new Set<number>();
  let lx = 0, ly = 0, wheel = 0, crouchToggle = false, wasLocked = false, retry = 0, padPrev = 0, aimWasDown = false;
  const doc = document, locked = () => doc.pointerLockElement === canvas, off: (() => void)[] = [];
  const on = (t: EventTarget, k: string, f: (e: any) => void, o?: AddEventListenerOptions) => { t.addEventListener(k, f, o); off.push(() => t.removeEventListener(k, f, o)); };
  const typing = (e: Event) => { const el = e.target as HTMLElement | null; return !!el && (el.tagName === 'INPUT' || el.tagName === 'TEXTAREA' || el.isContentEditable); };
  on(window, 'keydown', (e: KeyboardEvent) => { if (typing(e)) return; if (locked() && (EDGE[e.code] || HELD[e.code] || e.code === 'Tab')) e.preventDefault(); if (e.repeat || e.metaKey) return; keys.add(e.code); if (EDGE[e.code]) edges.add(EDGE[e.code]); if (e.code === 'KeyC') crouchToggle = !crouchToggle; });
  on(window, 'keyup', (e: KeyboardEvent) => { keys.delete(e.code); if (e.key === 'Meta') keys.clear(); }); // macOS swallows keyups while ⌘ is down
  const release = () => { keys.clear(); btn.clear(); }; on(window, 'blur', release);
  on(doc, 'mousemove', (e: MouseEvent) => { if (!locked()) return; if (Math.abs(e.movementX) > 700 || Math.abs(e.movementY) > 700) return; lx += e.movementX; ly += e.movementY; }); // drop the occasional bogus warp delta
  on(doc, 'mousedown', (e: MouseEvent) => { if (!locked()) return; e.preventDefault(); btn.add(e.button); if (e.button === 0) edges.add('firePressed'); if (e.button === 1 || e.button === 3) edges.add('melee'); if (e.button === 4) edges.add('grenade'); });
  on(doc, 'mouseup', (e: MouseEvent) => { btn.delete(e.button); });
  on(canvas, 'contextmenu', (e: Event) => e.preventDefault());
  on(window, 'wheel', (e: WheelEvent) => { if (locked()) { e.preventDefault(); wheel += Math.sign(e.deltaY); } }, { passive: false });
  on(doc, 'pointerlockchange', () => { const l = locked(); if (l) { retry = 0; edges.clear(); btn.clear(); } if (wasLocked && !l) { release(); c.onLockLost?.(); } wasLocked = l; });
  const lock = async () => { if (locked()) return; const el = canvas as any; try { await el.requestPointerLock({ unadjustedMovement: true }); } catch (e: any) { if (e?.name === 'NotSupportedError') { try { await el.requestPointerLock(); return; } catch { /* retried below */ } }
    if (retry > 0) { retry--; setTimeout(lock, 250); } } }; // Chrome refuses a re-lock for ~1.3 s after Esc
  const c: InputController = {
    state: s, onLockLost: null, override: null, devices: true,
    requestLock() { retry = 8; void lock(); }, exitLock() { retry = 0; wasLocked = false; if (locked()) doc.exitPointerLock(); }, dispose() { off.forEach(f => f()); },
    poll() {
      const h = (a: Held) => { for (const k of keys) if (HELD[k] === a) return 1; return 0; };
      if (this.devices) {
        s.move[0] = h('right') - h('left'); s.move[1] = h('forward') - h('back'); s.look[0] = lx; s.look[1] = ly; s.sprint = !!h('sprint'); if (s.sprint && s.move[1] > 0) crouchToggle = false; s.crouch = !!h('crouch') || crouchToggle;
        s.fire = btn.has(0); s.aim = btn.has(2); s.firePressed = edges.has('firePressed'); if (s.firePressed) s.fire = true; // a click shorter than a frame still fires
        s.reload = edges.has('reload'); s.melee = edges.has('melee'); s.grenade = edges.has('grenade'); s.interact = edges.has('interact'); s.flashlight = edges.has('flashlight'); s.jump = edges.has('jump'); s.pause = edges.has('pause');
        s.weaponSlot = edges.has('slot1') ? 1 : edges.has('slot2') ? 2 : edges.has('slot3') ? 3 : edges.has('slot4') ? 4 : 0; s.wheel = wheel; s.locked = locked(); pad();
        const l = Math.hypot(s.move[0], s.move[1]); if (l > 1) { s.move[0] /= l; s.move[1] /= l; }
      } else Object.assign(s, emptyInput(), { locked: true });
      lx = ly = wheel = 0; edges.clear(); this.override?.(s);
    },
  };
  let padT = 0;
  function pad() {
    const p = navigator.getGamepads?.().find(g => g && g.mapping === 'standard'); const now = performance.now(), dt = Math.min(0.05, (now - padT) / 1000); padT = now; if (!p) return;
    const dz = (v: number) => (Math.abs(v) < 0.14 ? 0 : (v - Math.sign(v) * 0.14) / 0.86), x = dz(p.axes[0]), y = dz(p.axes[1]), rx = dz(p.axes[2]), ry = dz(p.axes[3]);
    if (x || y) { s.move[0] = x; s.move[1] = -y; } const curve = (v: number) => Math.sign(v) * v * v; s.look[0] += curve(rx) * 1500 * dt * (aimWasDown ? 0.6 : 1); s.look[1] += curve(ry) * 950 * dt * (aimWasDown ? 0.6 : 1);
    let m = 0; p.buttons.forEach((b, i) => { if (b.pressed || b.value > 0.4) m |= 1 << i; }); const down = (i: number) => !!(m & (1 << i)), hit = (i: number) => down(i) && !(padPrev & (1 << i));
    if (down(7)) s.fire = true; if (hit(7)) s.firePressed = true; aimWasDown = down(6); if (aimWasDown) s.aim = true; if (hit(0)) s.jump = true; if (hit(1)) crouchToggle = !crouchToggle; if (hit(2)) { s.reload = true; s.interact = true; } if (hit(3)) s.wheel += 1; if (hit(5)) s.grenade = true; if (hit(11)) s.melee = true; if (down(10)) s.sprint = true; if (hit(12)) s.flashlight = true; if (hit(9)) s.pause = true; padPrev = m;
  }
  return c;
}
