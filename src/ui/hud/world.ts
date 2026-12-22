/** World-anchored and reticle feedback: hit numbers, hit/kill marker, centre dot, damage arcs, power-up beacons. */
import { anim, clamp, flag, fmt, h, motion, prefs, text, tpl, $ } from '../dom.ts';
import { POWER } from '../line.ts';
import type { GameContext, GameEvents, PowerupKind, Vec3 } from '../../contracts.ts';

const N = 22, LIFE = [.8, .9, 1.05, 1.35];
interface Num { el: HTMLElement; p: Vec3; t: number; life: number; v: number; head: boolean; tier: number; dx: number; bump: number; /** px pushed up by newer numbers at the same spot (target, current) */ up: number; lift: number; sx: number; sy: number; on: boolean; }
export function createWorldFx(ctx: GameContext, root: HTMLElement) {
  const layer = h('div', 'wfx'); root.append(layer);
  const nums: Num[] = Array.from({ length: N }, () => { const el = h('div', 'num'); layer.append(el); return { el, p: [0, 0, 0], t: 9, life: 0, v: 0, head: false, tier: 0, dx: 0, bump: 0, up: 0, lift: 0, sx: 0, sy: 0, on: false }; });
  const ret = tpl(`<div class="reticle"><i class="dot"></i><svg class="hit" viewBox="-20 -20 40 40"><path d="M-12-12l5 5M12-12l-5 5M-12 12l5-5M12 12l-5-5"/></svg><svg class="kill" viewBox="-30 -30 60 60"><circle r="15"/><path d="M-22-22l9 9M22-22l-9 9M-22 22l9-9M22 22l-9-9"/></svg></div>`);
  const arcs = tpl(`<div class="arcs">${'<svg viewBox="-200 -200 400 400"><path class="g" d="M-92-152A178 178 0 0 1 92-152A132 132 0 0 0-92-152" transform="translate(0 -6)"/><path d="M-70-164A178 178 0 0 1 70-164A205 205 0 0 0-70-164"/></svg>'.repeat(4)}</div>`);
  root.append(ret, arcs);
  const dot = $(ret, '.dot'), hit = $(ret, '.hit'), kill = $(ret, '.kill');
  const A = [...arcs.children].map(el => ({ el: el as HTMLElement, t: 0, from: [0, 0] as [number, number] })); let ai = 0, dotO = -1, lastHead = -1, lastKill = -1, headAt: Vec3 = [0, 0, 0], now = 0;
  const beacons: { el: HTMLElement; d: HTMLElement; kind: PowerupKind; pos: Vec3; t: number }[] = [];
  const near = (a: Vec3, b: Vec3, r: number) => (a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2 + (a[2] - b[2]) ** 2 < r * r;

  return {
    onScore(e: GameEvents['score']) {
      if (!e.pos || !e.delta) return;
      const head = /head|t[êe]te|compost/i.test(e.label) || (now - lastHead < .06 && near(e.pos, headAt, .9));
      const kill = now - lastKill < .06, tier = Math.max(e.tier, kill ? (head || e.delta >= 1000 ? 2 : 1) : 0, e.delta >= 5000 ? 3 : 0) as 0 | 1 | 2 | 3;
      let n = nums.find(q => q.on && q.t < .13 && near(q.p, e.pos!, 1.1)); // shotgun pellets and stacked line items become one number
      if (n) { n.v += e.delta; n.tier = Math.max(n.tier, tier); n.head ||= head; n.bump = 1; }
      else {
        n = nums.find(q => !q.on) ?? nums.reduce((a, b) => (a.t / a.life > b.t / b.life ? a : b));
        n.on = true; n.v = e.delta; n.tier = tier; n.head = head; n.t = 0; n.bump = 1; n.dx = (Math.random() - .5) * 34; n.p = [...e.pos]; n.sx = 0; n.sy = 0; n.up = n.lift = 0; for (const q of nums) if (q !== n && q.on && near(q.p, n.p, 1.5)) q.up += tier ? 30 : 19;
      }
      n.life = LIFE[n.tier]; n.el.className = `num on n${n.tier}${n.head ? ' head' : ''}`; text(n.el, `${n.tier ? '+' : ''}${fmt(n.v)}`);
    },
    onHit(e: GameEvents['zombieHit']) {
      if (e.zone === 'head') { lastHead = now; headAt = e.pos; }
      if (e.killed) lastKill = now; hit.classList.toggle('head', e.zone === 'head');
      if (!e.killed) anim(hit, [{ opacity: 1, transform: 'scale(1.35)' }, { opacity: 1, transform: 'scale(1)', offset: .3 }, { opacity: 0, transform: 'scale(.92)' }], { duration: 210 });
    },
    onKill(e: GameEvents['zombieKill']) { kill.classList.toggle('head', e.zone === 'head'); anim(kill, [{ opacity: 1, transform: 'scale(1.5)' }, { opacity: 1, transform: 'scale(.94)', offset: .22 }, { opacity: .9, transform: 'scale(1)', offset: .5 }, { opacity: 0, transform: 'scale(1.12)' }], { duration: 380 }); },
    onPlayerHit(e: GameEvents['playerHit']) {
      const a = A[ai++ % A.length], pl = ctx.player; const z = ctx.zombies?.positions?.().find(q => q.id === e.from);
      a.from = z ? [z.pos[0] - pl.pos[0], z.pos[2] - pl.pos[2]] : [-e.dir[0], -e.dir[2]]; a.t = 1.25; a.el.style.setProperty('--w', String(clamp(.8 + e.damage / 40, .8, 1.5)));
    },
    beacon(e: GameEvents['powerupSpawn']) { const p = POWER[e.kind], el = h('div', 'beacon', h('b', p.code.length < 2 && /\W/.test(p.code) ? 'sym' : '', p.code), h('span')); el.style.setProperty('--c', p.c.bg); el.style.setProperty('--f', p.c.fg); layer.append(el); beacons.push({ el, d: el.lastElementChild as HTMLElement, kind: e.kind, pos: e.pos, t: 0 }); },
    unbeacon(k: PowerupKind, pos: Vec3) { let i = beacons.findIndex(b => b.kind === k && near(b.pos, pos, 2.5)); if (i < 0) i = beacons.findIndex(b => b.kind === k); if (i >= 0) { beacons[i].el.remove(); beacons.splice(i, 1); } },
    update(dt: number) {
      now += dt; const w2s = ctx.engine?.worldToScreen;
      for (const n of nums) if (n.on) {
        n.t += dt; const f = n.t / n.life; if (f >= 1) { n.on = false; n.el.className = 'num'; n.el.style.opacity = '0'; continue; }
        const s = w2s?.call(ctx.engine, n.p); if (s?.visible) { n.sx = s.x; n.sy = s.y; } else if (!n.sx) continue;
        n.bump = Math.max(0, n.bump - dt * 7); n.lift += (n.up - n.lift) * Math.min(1, dt * 16); const rise = n.lift + (motion.reduced ? 20 : 26 + 54 * (1 - (1 - f) ** 3)), k = motion.reduced ? 1 : 1 + n.bump * n.bump * .55;
        n.el.style.transform = `translate3d(${(n.sx + n.dx * Math.min(1, f * 2.5)).toFixed(1)}px,${(n.sy - rise).toFixed(1)}px,0) scale(${k.toFixed(3)})`; n.el.style.opacity = f < .62 ? '1' : (1 - (f - .62) / .38).toFixed(2);
      }
      for (const a of A) if (a.t > 0) {
        a.t -= dt; const y = ctx.player.yaw, [x, z] = a.from, fwd = -x * Math.sin(y) - z * Math.cos(y), right = x * Math.cos(y) - z * Math.sin(y);
        a.el.style.transform = `rotate(${Math.atan2(right, fwd).toFixed(3)}rad)`; a.el.style.opacity = clamp(a.t * 1.6).toFixed(2);
      }
      const want = prefs.dot ? Math.round((1 - clamp(ctx.player.adsT * 1.6)) * (ctx.player.sprinting ? .35 : .9) * 20) / 20 : 0;
      if (want !== dotO) dot.style.opacity = String(dotO = want);
      for (let i = beacons.length - 1; i >= 0; i--) {
        const b = beacons[i]; b.t += dt; if (b.t > 30) { b.el.remove(); beacons.splice(i, 1); continue; }
        const s = w2s?.call(ctx.engine, [b.pos[0], b.pos[1] + .65, b.pos[2]]); flag(b.el, 'on', !!s?.visible); if (!s?.visible) continue;
        b.el.style.transform = `translate3d(${s.x.toFixed(1)}px,${s.y.toFixed(1)}px,0)`; text(b.d, `${Math.round(Math.hypot(b.pos[0] - ctx.player.pos[0], b.pos[2] - ctx.player.pos[2]))} m`);
      }
    },
    reset() { for (const n of nums) { n.on = false; n.el.className = 'num'; n.el.style.opacity = '0'; } for (const a of A) { a.t = 0; a.el.style.opacity = '0'; } for (const b of beacons) b.el.remove(); beacons.length = 0; },
  };
}
