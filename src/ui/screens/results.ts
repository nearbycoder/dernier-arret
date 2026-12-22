/** End of the line: receipt prints upward out of the slot, rank flips in, name goes on the ticket. */
import type { GameActions, LeaderboardEntry, RunStats } from '../../contracts.ts';
import { anim, clock, fmt, h, mmss, motion, sfx, text, tpl, $ } from '../dom.ts';
import { grade, station } from '../line.ts';
import type { Screen } from './parts.ts';

const AB = 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', MIN = 3, MAX = 8;
export function createResults(act: GameActions, nav: { board(rows: LeaderboardEntry[], me: LeaderboardEntry | null): void; replay(): void; menu(): void }): Screen & { open(s: RunStats, rank: number): void } {
  const el = tpl(`<section class="screen veil results"><div class="rc-col"><div class="rc-win"><div class="receipt"></div></div><div class="slot"><i></i></div></div>
    <div class="rs-col"><p class="rs-k">Terminus</p><h2 class="rs-st"></h2><div class="rk"><span class="rk-l">Rang<small>Rank</small></span><b class="rk-n"></b><span class="rk-g"></span></div>
    <div class="nm"><p class="nm-l">Type your name for the board</p><div class="nm-c" role="textbox" aria-label="Name, 3 to 8 letters" tabindex="0">${'<b></b>'.repeat(MAX)}</div><p class="nm-h"></p></div>
    <footer class="acts"><button type="button" class="btn pri sv"><kbd>Enter</kbd><span>Sign</span></button><button type="button" class="btn rp"><kbd>Tab</kbd>Rejouer</button><button type="button" class="btn sk"><kbd>Esc</kbd>Skip</button></footer></div></section>`);
  const paper = $(el, '.receipt'), cells = [...el.querySelectorAll<HTMLElement>('.nm-c b')], hint = $(el, '.nm-h'), rkN = $(el, '.rk-n'), sv = $<HTMLButtonElement>(el, '.sv'), svT = $(sv, 'span'), side = $(el, '.rs-col');
  let name = '', fresh = true, stats: RunStats | null = null, rank = 0, lines: HTMLElement[] = [], li = 0, lt = 0, total = 0, printed = false, state: 'print' | 'name' | 'send' | 'gone' = 'print', stamp: HTMLElement;
  const last = () => { try { return (localStorage.getItem('da.name') || '').replace(/[^A-Z]/g, '').slice(0, MAX); } catch { return ''; } };
  function draw(pop = -1) { cells.forEach((c, i) => { const ch = name[i] || ''; if (c.textContent !== ch) { c.textContent = ch; } c.classList.toggle('cur', i === Math.min(name.length, MAX - 1) && state !== 'send'); c.classList.toggle('opt', i >= MIN); if (i === pop) anim(c, [{ transform: 'rotateX(-88deg)' }, { transform: 'rotateX(14deg)', offset: .7 }, { transform: 'none' }], { duration: 150 }); }); sv.disabled = name.length < MIN; text(hint, name.length < MIN ? `${MIN - name.length} more letter${MIN - name.length > 1 ? 's' : ''}` : fresh && name ? 'Enter to sign, or type a new name' : `${MIN} to ${MAX} letters`); }
  function finishPrint() { if (printed) return; printed = true; li = lines.length; paper.style.transform = 'none'; anim(stamp, [{ transform: 'rotate(-12deg) scale(2.4)', opacity: 0 }, { transform: 'rotate(-12deg) scale(.94)', opacity: 1, offset: .6 }, { transform: 'rotate(-12deg) scale(1)', opacity: .88 }], { duration: 190, easing: 'ease-in', fill: 'backwards' }); stamp.style.visibility = 'visible'; sfx('stamp', { tier: 3 }); anim($(el, '.rc-col'), [{ transform: 'none' }, { transform: 'translate3d(2px,5px,0)' }, { transform: 'none' }], { duration: 140 }); }
  function reveal() { state = 'name'; side.classList.add('in'); text(rkN, rank > 0 ? String(rank) : '—'); anim(rkN, [{ transform: 'rotateX(-90deg)', opacity: 0 }, { transform: 'rotateX(24deg)', opacity: 1, offset: .55 }, { transform: 'rotateX(-8deg)', offset: .8 }, { transform: 'none' }], { duration: 480 }); sfx('flap', { intensity: 1 }); draw(); $(el, '.nm-c').focus({ preventScroll: true }); }
  async function send() {
    if (state !== 'name' || name.length < MIN) return; state = 'send'; try { localStorage.setItem('da.name', name); } catch { /* private window */ } text(svT, 'Signing'); sfx('stamp', { tier: 2 }); cells.forEach((c, i) => anim(c, [{ transform: 'none' }, { transform: 'translate3d(0,5px,0)' }, { transform: 'none' }], { duration: 130, delay: i * 18 }));
    try { const r = await act.submitScore(name); if (state !== 'send') return; state = 'gone'; const me = r.board.find(b => b.name === name && b.score === stats!.score) ?? null; nav.board(r.board, me); }
    catch { state = 'name'; text(svT, 'Sign'); text(hint, 'Could not save the run. Press Enter to try again.'); }
  }
  const replay = () => { state = 'gone'; nav.replay(); };
  sv.addEventListener('click', send); $(el, '.rp').addEventListener('click', () => { sfx('click'); replay(); }); const skip = () => { state = 'gone'; nav.board([], null); }; $(el, '.sk').addEventListener('click', () => { sfx('click'); skip(); });
  el.addEventListener('pointerdown', e => { if (state === 'print' && !(e.target as Element).closest('button')) finishPrint(); });
  return {
    el,
    open(s, r) {
      stats = { ...s }; rank = r; state = 'print'; printed = false; li = 0; lt = .25; name = last(); fresh = true; side.classList.remove('in'); text(svT, 'Sign'); text($(el, '.rs-st'), station(s.wave)); const [, gf, ge] = grade(s.score); $(el, '.rk-g').replaceChildren(h('b', '', gf), h('small', '', r === 1 ? `${ge} · new best run` : ge));
      const L = (a: string, b: string, c = '') => h('div', `ln ${c}`, h('span', '', a), h('i'), h('b', '', b)); const pct = (a: number, b: number) => `${b ? Math.round((a / b) * 100) : 0} %`;
      stamp = h('div', 'rc-stamp', h('b', '', gf), h('span', '', `${clock.date} · ${clock.hhmm}`));
      const bars = tpl(`<svg class="bars" viewBox="0 0 300 46" preserveAspectRatio="none"></svg>`); { let x = 0, q = (s.score * 2654435761 + 7) >>> 0, m = ''; while (x < 298) { q = (q * 1664525 + 1013904223) >>> 0; const w = 1 + (q >>> 29) * .7, gp = 1.4 + ((q >>> 24) & 7) * .5; m += `<rect x="${x.toFixed(1)}" width="${w.toFixed(1)}" height="46"/>`; x += w + gp; } bars.innerHTML = m; }
      lines = [h('div', 'rc-h', h('b', '', 'Ligne 0'), h('span', '', 'Croix-Noire → Au-delà')), h('div', 'rc-s', `Aller simple · ${clock.date} · ${clock.hhmm}`), h('hr'), L('Station reached', `${s.wave}`), L('Kills', fmt(s.kills)), L('Headshots', `${fmt(s.headshots)} · ${pct(s.headshots, s.kills)}`), L('Accuracy', pct(s.hits, s.shots)), L('Longest chain', `×${String(s.bestCombo).replace('.', ',')}`), L('Best multi-kill', fmt(s.bestMultikill)), L('Time underground', mmss(s.timeSec)), h('hr'), L('Total', fmt(s.score), 'tot'), h('div', 'bw', bars), h('div', 'rc-s', 'Titre non remboursable. À conserver.')];
      paper.replaceChildren(...lines, stamp); stamp.style.visibility = 'hidden';
    },
    enter() { total = paper.offsetHeight; paper.style.transition = 'none'; paper.style.transform = `translate3d(0,${total + 10}px,0)`; void paper.offsetHeight; paper.style.transition = ''; draw(); if (motion.reduced) { finishPrint(); reveal(); } },
    leave() { state = 'gone'; },
    update(dt) {
      if (state !== 'print') return; lt -= dt; if (lt > 0) return;
      if (li < lines.length) { const l = lines[li++]; paper.style.transform = `translate3d(0,${Math.max(0, total - l.offsetTop - l.offsetHeight - 14)}px,0)`; const slow = l.classList.contains('tot'); lt = slow ? .3 : l.tagName === 'HR' ? .05 : .115; sfx('print', { line: li, total: slow }); }
      else if (!printed) { lt = .28; finishPrint(); } else reveal();
    },
    key(e) {
      if (state === 'gone') return; if (e.code === 'Tab' || (state !== 'name' && e.code === 'KeyR')) { sfx('click'); replay(); return true; }
      if (state === 'print') { if (['Enter', 'Space', 'Escape'].includes(e.code)) { finishPrint(); lt = .1; return true; } return; }
      if (state === 'send') return true; if (e.code === 'Escape') { skip(); return true; } if (e.code === 'Enter') { if ((document.activeElement as HTMLElement)?.matches('.rp,.sk')) return; send(); return true; }
      if (e.code === 'Backspace') { name = fresh ? '' : name.slice(0, -1); fresh = false; sfx('flap', { intensity: .2 }); draw(); return true; }
      const d = e.code === 'ArrowUp' ? 1 : e.code === 'ArrowDown' ? -1 : 0;
      if (d) { fresh = false; if (!name) name = 'A'; else name = name.slice(0, -1) + AB[(AB.indexOf(name.at(-1)!) + d + 26) % 26]; sfx('flap', { intensity: .2 }); draw(name.length - 1); return true; }
      if (e.code === 'ArrowRight' && name.length < MAX) { fresh = false; name += 'A'; draw(name.length - 1); return true; }
      if (e.key.length === 1 && !e.ctrlKey && !e.metaKey) { const c = e.key.normalize('NFD')[0].toUpperCase(); if (AB.includes(c)) { if (fresh) name = ''; fresh = false; if (name.length < MAX) { name += c; sfx('flap', { intensity: .3 }); draw(name.length - 1); } return true; } }
    },
  };
}
