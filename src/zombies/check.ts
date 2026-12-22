// node src/zombies/check.ts — numeric ragdoll stability checks
import { boxPhysics, placeholderModel } from './stub.ts';
import { B, BNAME, NB, buildRig } from './rig.ts';
import { Ragdoll } from './ragdoll.ts';
import { mulberry } from '../engine/math.ts';
import { qexp } from './m.ts';
const rig = buildRig(placeholderModel()), phys = boxPhysics(), rnd = mulberry(7);
let bad = 0, worst = 0, sumMs = 0, steps = 0, late = 0, slept = 0; const N = 60, sleepT: number[] = [];
for (let k = 0; k < N; k++) {
  const r = new Ragdoll(rig), q = [0, 0, 0, 1], x = rnd() * 6 - 1, z = rnd() * 6 - 4, yaw = rnd() * 6.28; qexp(q, 0, 0, yaw, 0);
  for (let b = 0; b < NB; b++) { const c = rig.com, s = Math.sin(yaw), co = Math.cos(yaw), cx = c[b * 3], cz = c[b * 3 + 2]; r.P.set([x + cx * co + cz * s, c[b * 3 + 1] + .02 + k % 3 * .5, z - cx * s + cz * co], b * 3); r.Q.set(q, b * 4); }
  r.start(.95 + rnd() * .12, (1 << NB) - 1); r.tone.fill(k % 2 ? .4 : 0);
  const b = [B.chest, B.head, B.thighL, B.pelvis][k % 4], J = [60, 25, 60, 300][k % 4]; r.impulse(b, (rnd() - .5) * 2 * J, J * .3, (rnd() - .5) * 2 * J, r.P[b * 3] + .05, r.P[b * 3 + 1] + .1, r.P[b * 3 + 2]);
  let eEnd = 0, je = 0; const t0 = performance.now(); let i = 0; for (; i < 60 * 8; i++) { r.step(phys, 1 / 60); for (let j = 0; j < NB; j++) r.tone[j] *= .95; if (i > 3 && r.maxErr > je) { je = r.maxErr; if (je > .02) console.log('  err', k, i, BNAME[r.errJ], (je * 100).toFixed(2), 'E', r.energy().toFixed(0)); } if (r.asleep) break; eEnd = r.energy(); if (i > 60 * 4) late = Math.max(late, eEnd); }
  sumMs += performance.now() - t0; steps += i; if (r.asleep) { slept++; sleepT.push(i / 60); } worst = Math.max(worst, je);
  if (r.P.some(v => !Number.isFinite(v)) || Math.max(...r.P) > 40) bad++;
}
sleepT.sort((a, b) => a - b);
console.log({ runs: N, nanOrExploded: bad, worstJointErrPct: +(worst * 100).toFixed(2), slept, sleepMedianS: sleepT[sleepT.length >> 1], sleepMaxS: sleepT.at(-1), maxEnergyAfter4s_J: +late.toFixed(2), msPerRagdollFrame: +(sumMs / steps).toFixed(3) });
if (bad || worst > .02) (globalThis as any).process.exitCode = 1;
