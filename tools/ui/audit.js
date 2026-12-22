// Layout audit for the UI bench. In the bench tab: const {audit} = await import('/tools/ui/audit.js'); audit([[1280,720]], ['fight']).then(r => window.R = r)
export const STATES = { fight: 5200, special: 1900, low: 900, clear: 4200, menu: 1200, settings: 900, controls: 900, credits: 900, pause: 900, results: 5500, board: 3000, unsupported: 500, error: 500, boot: 700 };
const wait = ms => new Promise(r => setTimeout(r, ms));
async function one(w, h, s) {
  const f = document.createElement('iframe'); f.style.cssText = `position:absolute;left:0;top:0;border:0;width:${w}px;height:${h}px`; f.src = '/src/ui/test.html?clean&s=' + s; document.body.append(f);
  await new Promise(r => f.onload = r); const W = f.contentWindow; for (let i = 0; i < 60 && !W.S; i++) await wait(200); await wait(STATES[s]);
  const D = W.document, bad = [], box = [];
  for (const e of D.querySelectorAll('.da *')) {
    const own = [...e.childNodes].filter(c => c.nodeType === 3 && c.textContent.trim()); if (!own.length || e.closest('.fx,.reel,.dg') || !e.checkVisibility({ opacityProperty: true, visibilityProperty: true })) continue;
    const g = D.createRange(); g.selectNodeContents(e); const r = e.closest('svg') ? e.getBoundingClientRect() : g.getBoundingClientRect(); if (!r.width) continue; const c = W.getComputedStyle(e), nm = `${e.localName}:${e.textContent.trim().slice(0, 20)}`;
    let clip = null; for (let p = e.parentElement; p && p !== D.body; p = p.parentElement) if (W.getComputedStyle(p).overflow !== 'visible') { clip = p; break; }
    if (!clip && (r.left < -1 || r.top < -1 || r.right > w + 1 || r.bottom > h + 1)) bad.push(`OFF ${nm}`);
    if (e.clientWidth && e.scrollWidth > e.clientWidth + 2 && c.overflowX !== 'visible') bad.push(`CLIP ${nm}`);
    const P = e.closest('.pl-in,.panel,.btn,.tk-main,.receipt,.fault-c'), b = P && P.getBoundingClientRect(); if (b && (r.right > b.right + 2 || r.left < b.left - 2)) bad.push(`OUT ${nm}`);
    const px = parseFloat(c.fontSize) * (e.currentCSSZoom || 1); if (px < 9.9) bad.push(`SMALL ${nm} ${px.toFixed(1)}`);
    if (!e.closest('.ticket,.rc-stamp,svg')) box.push([e, r, nm]);
  }
  for (let i = 0; i < box.length; i++) for (let j = i + 1; j < box.length; j++) { const [a, A, n] = box[i], [b, B, m] = box[j]; if (a.contains(b) || b.contains(a)) continue; const x = Math.min(A.right, B.right) - Math.max(A.left, B.left), y = Math.min(A.bottom, B.bottom) - Math.max(A.top, B.top); if (x > 3 && y > Math.min(A.height, B.height) * .45) bad.push(`OVER ${n} × ${m}`); }
  for (const e of D.querySelectorAll('.screens *')) if (e.scrollHeight > e.clientHeight + 3 && /auto|scroll/.test(W.getComputedStyle(e).overflowY)) bad.push(`SCROLL ${e.className}`);
  f.remove(); return { v: `${w}x${h}`, s, n: box.length, bad: bad.slice(0, 16) };
}
export async function audit(sizes, states = Object.keys(STATES), lanes = 2) { const q = sizes.flatMap(([w, h]) => states.map(s => [w, h, s])), out = []; await Promise.all(Array.from({ length: lanes }, async () => { for (let j; j = q.shift();) out.push(await one(...j).catch(e => ({ v: j.join(), bad: ['FAIL ' + e] }))); })); return out; }
