/** Leaderboard: a split-flap departures board drawn on one canvas (≈450 flaps). */
import type { GameActions, LeaderboardEntry } from '../../contracts.ts';
import { anim, clock, h, mmss, motion, sfx, text, tpl, $ } from '../dom.ts';
import { station } from '../line.ts';
import type { Screen } from './parts.ts';

const SET = ' ABCDEFGHIJKLMNOPQRSTUVWXYZÀÂÉÈÊÔÎÇ0123456789-’:+.%', ROWS = 10;
const COLS = [{ k: 'Rang', e: 'Rank', n: 2, r: 1 }, { k: 'Voyageur', e: 'Name', n: 15 }, { k: 'Terminus', e: 'Reached', n: 20 }, { k: 'Têtes', e: 'Headshots', n: 4, r: 1 }, { k: 'Durée', e: 'Time', n: 5 }, { k: 'Score', e: 'Score', n: 7, r: 1 }];
const CW = 22, CH = 35, PIT = 23.6, GAP = 20, RH = 44, NC = COLS.reduce((a, c) => a + c.n, 0), W = NC * PIT + (COLS.length - 1) * GAP, HH = ROWS * RH;
const X: number[] = []; { let x = 0; for (const c of COLS) { for (let i = 0; i < c.n; i++, x += PIT) X.push(x); x += GAP; } }

type Row = LeaderboardEntry & { house?: boolean };
const isHouse = (e: Row) => !!e.house || e.name.startsWith('MAISON ·');
export function createBoard(act: GameActions, nav: { back(): void; replay(): void; canReplay(): boolean }): Screen & { show(rows: LeaderboardEntry[], me?: LeaderboardEntry | null): void } {
  const el = tpl(`<section class="screen veil boardS"><div class="board"><header><h2>Départs</h2><span>Leaderboard</span><div class="tabs" role="tablist"><button role="tab" type="button">Aujourd’hui<small>Today</small></button><button role="tab" type="button">Toujours<small>All time</small></button></div><time></time></header><div class="b-cols"></div><canvas role="img" aria-label="Departures board"></canvas><p class="b-empty"></p><p class="b-note">Grey rows are house scores to beat.</p></div><footer class="acts"><button type="button" class="btn pri rj"><kbd>R</kbd>Rejouer</button><button type="button" class="btn bk"><kbd>Esc</kbd>Menu</button></footer><table class="sr"></table></section>`);
  const cv = $<HTMLCanvasElement>(el, 'canvas'), g = cv.getContext('2d', { alpha: false })!, tabs = [...el.querySelectorAll<HTMLButtonElement>('.tabs button')], time = $(el, 'time'), empty = $(el, '.b-empty'), rj = $(el, '.rj');
  const heads = $(el, '.b-cols'); { let i = 0; for (const c of COLS) { const s = h('span', '', c.e); s.style.left = `${X[i]}px`; if (c.r) { s.style.left = `${X[i + c.n - 1] + CW}px`; s.className = 'r'; } heads.append(s); i += c.n; } }
  const D = Math.min(2.5, Math.max(1.5, devicePixelRatio * 1.1)); cv.width = W * D; cv.height = HH * D; cv.style.width = `${W}px`; cv.style.height = `${HH}px`;
  const N = NC * ROWS, cur = new Uint8Array(N), goal = new Uint8Array(N), steps = new Uint8Array(N), wait = new Float32Array(N), ph = new Float32Array(N), hue = new Uint8Array(ROWS), dirty = new Uint8Array(N).fill(1);
  let all: LeaderboardEntry[] = [], me: LeaderboardEntry | null = null, tab = 1, atlas: HTMLCanvasElement[] | null = null, busy = false, snd = 0;

  function makeAtlas() {
    return ['#f0ecdf', '#f7c02f', '#a5a8ae'].map(col => {
      const a = document.createElement('canvas'); a.width = SET.length * CW * D; a.height = CH * D; const c = a.getContext('2d')!; c.scale(D, D); c.textAlign = 'center'; c.textBaseline = 'alphabetic'; c.font = '700 33px "DA Num"';
      for (let i = 0; i < SET.length; i++) {
        const x = i * CW, t = c.createLinearGradient(0, 0, 0, CH); t.addColorStop(0, '#24272d'); t.addColorStop(.49, '#1b1e23'); t.addColorStop(.5, '#101216'); t.addColorStop(1, '#191c21'); c.fillStyle = t; c.beginPath(); c.roundRect(x + .3, .3, CW - .6, CH - .6, 2.5); c.fill();
        c.fillStyle = col; c.fillText(SET[i], x + CW / 2, 28.6); c.fillStyle = 'rgba(0,0,0,.75)'; c.fillRect(x, CH / 2 - .6, CW, 1.2); c.fillStyle = 'rgba(255,255,255,.07)'; c.fillRect(x, CH / 2 + .6, CW, .6);
      }
      return a;
    });
  }
  function cell(i: number) {
    const r = Math.floor(i / NC), x = X[i % NC], y = r * RH + (RH - CH) / 2, A = atlas![hue[r]], sw = CW * D, h2 = CH / 2; g.fillStyle = '#0a0b0d'; g.fillRect(x - .8, y - 1, CW + 1.6, CH + 2);
    const half = (ch: number, top: boolean, k: number) => { const hh = h2 * k; g.drawImage(A, ch * sw, top ? 0 : h2 * D, sw, h2 * D, x, top ? y + h2 - hh : y + h2, CW, hh); };
    if (!steps[i] || wait[i] > 0) { g.drawImage(A, cur[i] * sw, 0, sw, CH * D, x, y, CW, CH); return; }
    const nx = steps[i] === 1 ? goal[i] : (cur[i] + 1) % SET.length, p = ph[i]; half(nx, true, 1); half(cur[i], false, 1);
    if (p < .5) half(cur[i], true, 1 - p * 2); else half(nx, false, p * 2 - 1);
  }
  const code = (c: string) => Math.max(0, SET.indexOf(c));
  function set(rows: Row[], ranks: number[]) {
    for (let r = 0; r < ROWS; r++) {
      const e = rows[r]; let s = ''; hue[r] = e && e === me ? 1 : e && !isHouse(e) ? 0 : 2;
      const v = e ? [String(ranks[r]), e.name.replace(/^MAISON · /, '').replaceAll("'", '’'), station(e.wave), `${Math.round((e.headshots / Math.max(1, e.kills)) * 100)}%`, e.timeSec ? mmss(e.timeSec) : '--:--', String(e.score)] : ['', '', '', '', '', ''];
      COLS.forEach((c, i) => { const t = v[i].toUpperCase().slice(0, c.n); s += c.r ? t.padStart(c.n) : t.padEnd(c.n); });
      for (let i = 0; i < NC; i++) { const q = r * NC + i, t = code(s[i]); goal[q] = t; dirty[q] = 1; const mine = e && e === me; if (motion.reduced) { cur[q] = t; steps[q] = 0; continue; } if (cur[q] === t && !mine) continue; steps[q] = 3 + ((q * 7919) % 6) + (mine ? 7 : 0); wait[q] = r * .045 + (i / NC) * .22 + (mine ? .5 : 0); ph[q] = 0; cur[q] = (t - steps[q] + SET.length * 2) % SET.length; }
    }
    busy = true;
  }
  const today = (e: LeaderboardEntry) => { const d = new Date(e.date); return !isNaN(+d) && d.toDateString() === new Date().toDateString(); };
  function pick(i: number, quiet = false) {
    tab = i; tabs.forEach((t, j) => { t.setAttribute('aria-selected', String(i === j)); t.tabIndex = i === j ? 0 : -1; }); if (!quiet) sfx('click'); const full = i ? all : all.filter(today), rows = full.slice(0, ROWS), ranks = rows.map((_, k) => k + 1), mi = me ? full.indexOf(me) : -1; if (mi >= ROWS) { rows[ROWS - 1] = me!; ranks[ROWS - 1] = mi + 1; } if (atlas) set(rows, ranks); $(el, '.b-note').style.visibility = rows.some(isHouse) ? 'visible' : 'hidden';
    text(empty, rows.length ? '' : i ? 'No departures yet. The first run you finish goes up here.' : 'Nobody has come back up today.');
    $(el, '.sr').replaceChildren(...rows.map((e, k) => h('tr', '', h('td', '', `${ranks[k]}`), h('td', '', e.name), h('td', '', `station ${e.wave}`), h('td', '', String(e.score)))));
  }
  tabs.forEach((t, i) => { t.addEventListener('click', () => pick(i)); t.addEventListener('pointerenter', () => sfx('hover')); });
  rj.addEventListener('click', () => { sfx('click'); nav.replay(); }); $(el, '.bk').addEventListener('click', () => { sfx('click'); nav.back(); });
  return {
    el,
    show(rows, mine = null) { all = [...rows].sort((a, b) => b.score - a.score); me = mine ? all.find(e => e === mine || (e.name === mine.name && e.score === mine.score)) ?? null : null; pick(tab, true); },
    enter() {
      text(rj.lastChild as unknown as HTMLElement, 'Rejouer'); anim($(el, '.board'), [{ opacity: 0, transform: 'translate3d(0,-26px,0)' }, { opacity: 1, transform: 'none' }], { duration: 260, easing: 'cubic-bezier(.2,.8,.2,1)' }); rj.focus({ preventScroll: true });
      document.fonts.load('700 33px "DA Num"', 'A0É').then(() => { atlas ??= makeAtlas(); g.fillStyle = '#0a0b0d'; g.setTransform(D, 0, 0, D, 0, 0); g.fillRect(0, 0, W, HH); dirty.fill(1); cur.fill(0); pick(tab, true); });
      text(empty, ''); act.leaderboard().then(b => { if (!all.length || !me) this.show(b, me); }).catch(() => text(empty, 'The board is unreachable. Your run is still counted here.'));
    },
    leave() { me = null; all = []; },
    key(e) { if (e.code === 'ArrowLeft' || e.code === 'ArrowRight') { pick(1 - tab); return true; } if (e.code === 'KeyR' || (e.code === 'Enter' && !(document.activeElement?.closest('.bk,.tabs')))) { nav.replay(); return true; } if (e.code === 'Escape') { nav.back(); return true; } },
    update(dt) {
      text(time, clock.hhmm); if (!busy || !atlas) return; let n = 0, moved = 0;
      for (let i = 0; i < N; i++) {
        if (steps[i]) { n++; if (wait[i] > 0) { wait[i] -= dt; if (dirty[i]) { cell(i); dirty[i] = 0; } continue; } ph[i] += dt * 17; if (ph[i] >= 1) { cur[i] = steps[i] === 1 ? goal[i] : (cur[i] + 1) % SET.length; steps[i]--; ph[i] = 0; moved++; } cell(i); }
        else if (dirty[i]) { cell(i); dirty[i] = 0; }
      }
      if (moved && (snd -= dt) <= 0) { snd = .035; sfx('flap', { intensity: Math.min(1, moved / 40) }); } busy = n > 0;
    },
  };
}
