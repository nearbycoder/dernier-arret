// Mains supply: turns `lightsFlicker` events into real light. Fire and the red emergency lamps are not on the mains.
// A blackout (strength >= 0.95) takes the whole district: the light from outside fades to OUTSIDE as well. That is also what
// makes it visible, because lightmap group 0 bakes the steady tubes together with the skylight and shares one gain. Exposure
// is held down by BIAS stops so the auto-exposure cannot win the light back. The player's torch is untouched.
import type { GameContext, LightHandle } from '../contracts.ts';
import { damp } from '../engine/math.ts';
const OUTSIDE = 0.2, BIAS = -0.8;
export function createPower(ctx: GameContext) {
  let mains: { h: LightHandle; seed: number }[] | null = null, red: LightHandle[] = [], out: LightHandle[] = [], strength = 0, left = 0, age = 0, lit = true, dark = 0;
  // a weaker flicker (a screamer, say) never cuts a stronger one short; only the end of the wave does
  ctx.events.on('lightsFlicker', e => { if (left > 0 && e.strength < strength) return; if (left <= 0 || e.strength > strength) age = 0; strength = e.strength; left = e.seconds; });
  ctx.events.on('waveClear', () => { if (left > 0 && strength >= 0.95) { strength = 0.4; left = 1.5; age = 0; } });
  const find = () => { const by = (ctx.engine as any)?.lightByName as ((n: string) => LightHandle | undefined) | undefined; mains = []; red = []; out = []; if (!by) return; for (const l of ctx.level?.lights ?? []) { const h = by.call(ctx.engine, l.name); if (!h) continue; if (l.flicker === 'fire') continue; if (l.group === 2 || /red|emerg/i.test(l.name)) red.push(h); else if (l.group !== 3 && /day|leak|sky|hole/i.test(l.name)) out.push(h); else if (l.group !== 3 && !/fire|day|leak|glow|sky|hole/i.test(l.name)) mains.push({ h, seed: mains.length * 7.31 }); } };
  return {
    reset() { strength = left = 0; },
    update(dt: number) {
      if (!mains) { if (!ctx.engine || !ctx.level) return; find(); } left -= dt; age += dt; const on = left > 0; if (!on && lit && dark === 0) return; const black = on && strength >= 0.95;
      for (const m of mains!) { let g = 1; if (black) g = age < 0.7 ? (Math.sin(age * 61 + m.seed) * Math.sin(age * 23 + m.seed * 3) > 0.1 ? 0.7 : 0.05) : 0; else if (on) { const n = Math.sin(age * 47 + m.seed) * Math.sin(age * 19.3 + m.seed * 2.1); g = n > strength * 1.1 - 0.55 ? 1 : 1 - strength; } m.h.gain = g; }
      dark = damp(dark, black ? 1 : 0, black ? 3 : 5, dt); if (!black && dark < 0.004) dark = 0;
      for (const h of red) h.gain = 1 + 0.7 * dark; for (const h of out) h.gain = 1 - (1 - OUTSIDE) * dark; if (ctx.engine.post) ctx.engine.post.exposureBias = BIAS * dark; lit = !on; },
  };
}
