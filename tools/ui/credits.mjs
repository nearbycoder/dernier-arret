// Merges credits/*.json → public/assets/ui/credits.json (run after any credits change: node tools/ui/credits.mjs)
import { readdirSync, readFileSync, writeFileSync } from 'node:fs';
const root = new URL('../../', import.meta.url), out = [], names = { ui: 'interface', fx: 'effects', level: 'station', train: 'rolling stock', props: 'props', art2d: 'posters and decals', zombies: 'passengers', weapons: 'weapons', audio: 'sound' };
const lic = l => l.replace(/^CC0.*$/, 'CC0 1.0').replace(/^CC-BY(-SA)?[- ]/, (_, sa) => `CC BY${sa || ''} `), order = ['level', 'train', 'props', 'art2d', 'zombies', 'weapons', 'fx', 'ui', 'audio'], at = f => { const i = order.indexOf(f.replace('.json', '')); return i < 0 ? 7.5 : i; };
for (const f of readdirSync(new URL('credits/', root)).filter(f => f.endsWith('.json')).sort((a, b) => at(a) - at(b))) {
  let l; try { l = JSON.parse(readFileSync(new URL('credits/' + f, root), 'utf8')); } catch (e) { console.error('skipped', f, e.message); continue; }
  const area = f.replace('.json', ''); for (const c of Array.isArray(l) ? l : l.credits || []) out.push({ title: String(c.title || ''), author: String(c.author || ''), licence: lic(String(c.licence || c.license || '')), source: String(c.source || ''), usedFor: String(c.usedFor || ''), area: names[area] || area });
}
writeFileSync(new URL('public/assets/ui/credits.json', root), JSON.stringify(out, null, 1)); console.log(out.length, 'credits');
