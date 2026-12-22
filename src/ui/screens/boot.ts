/** Loading, unsupported and fault screens – all on the same tiled wall, before any WebGPU exists. */
import { anim, clamp, h, text, tpl, $ } from '../dom.ts';
import { enamel, type Screen } from './parts.ts';

const TIPS = ['Headshots end the conversation. Aim for the lamp of the eyes, not the coat.', 'Keep the chain alive: the ring around the line bullet is your transfer time.', 'The trench is slow and wet. The train car is dry, lit and loud.', 'A dead end is only a dead end if you walk into it backwards.', 'Reload behind something. Ils entendent.', 'Every fifth station is an interchange. Something else gets off there.', 'Fire is the only thing on this line that still runs on time.'];
const STOPS = 6;
export function createBoot(): Screen & { progress(f: number, label: string): void; done(): void; gate(mb: number): Promise<void>; fail(msg: string): void } {
  const el = h('section', 'screen boot'); const wall = h('div', 'wall'); el.append(wall);
  const plate = enamel('<strong>Croix-Noire</strong>', 'wallplate'); const lamp = h('div', 'lamp');
  const load = tpl(`<div class="load"><div class="ld-line"><i class="r"></i><i class="r d"></i>${Array.from({ length: STOPS }, (_, i) => `<b style="left:${(i / (STOPS - 1)) * 100}%"></b>`).join('')}<div class="ld-train"><svg viewBox="0 0 92 30"><path class="bd" d="M4 26V9Q4 3 11 3H74Q86 4 90 20V26Z"/><path class="wn" d="M11 9h13v8H11zM29 9h13v8H29zM47 9h13v8H47zM66 9h9q6 1 8 8H66z"/><path class="tr" d="M4 21h86"/></svg></div></div>
    <div class="ld-cap"><span class="ld-l"></span><span class="ld-p"><b>0</b> %</span></div><p class="ld-tip"></p></div>`);
  el.append(lamp, plate, load);
  const train = $(load, '.ld-train'), d = $(load, '.r.d'), lab = $(load, '.ld-l'), pc = $(load, '.ld-p b'), stops = [...load.querySelectorAll('b')].slice(0, STOPS), tip = $(load, '.ld-tip'); text(tip, TIPS[Math.floor(Math.random() * TIPS.length)]);
  let timer = window.setInterval(() => { let n = tip.textContent; while (n === tip.textContent) n = TIPS[Math.floor(Math.random() * TIPS.length)]; anim(tip, [{ opacity: 1 }, { opacity: 0 }], { duration: 200 }).onfinish = () => { text(tip, n!); anim(tip, [{ opacity: 0 }, { opacity: 1 }], { duration: 300 }); }; }, 6500);
  return {
    el,
    progress(f, label) { f = clamp(f); train.style.transform = `translate3d(${f * 1080}px,0,0)`; d.style.transform = `scaleX(${f})`; text(lab, label); text(pc, String(Math.round(f * 100))); stops.forEach((s, i) => s.classList.toggle('ok', f >= i / (STOPS - 1) - .001)); },
    done() { clearInterval(timer); timer = 0; },
    gate(mb) { return new Promise(go => {
      load.style.visibility = 'hidden'; const card = h('div', 'fault-c gate', h('h2', '', 'Dernier Arrêt'), h('p', '', `A free, open-source zombie shooter that runs in your browser. The station is about ${mb} MB to download the first time; after that it stays on this computer. Best with a mouse, headphones and a recent graphics card.`));
      const b = h('button', 'btn pri', 'Download and descend'), a = h('a', 'btn', 'Source on GitHub'); b.type = 'button'; a.href = 'https://github.com/nearbycoder/dernier-arret'; a.target = '_blank'; a.rel = 'noreferrer noopener'; card.append(h('div', 'gate-b', b, a)); el.append(card); b.focus();
      b.addEventListener('click', () => { card.remove(); load.style.visibility = ''; go(); }, { once: true }); }); },
    fail(msg) {
      clearInterval(timer); load.remove(); el.querySelector('.fault-c')?.remove(); const no = /WEBGPU_UNSUPPORTED|webgpu.*(support|avail)/i.test(msg), lost = /device lost/i.test(msg); el.classList.add('fault'); plate.classList.add('red'); $(plate, 'strong').textContent = 'Service interrompu';
      const card = h('div', 'fault-c', h('h2', '', no ? 'This browser can’t run WebGPU' : lost ? 'The graphics card stopped responding' : 'The game could not start'),
        h('p', '', no ? 'Dernier Arrêt draws everything with WebGPU. Open it in a current desktop version of Chrome or Edge, with hardware acceleration turned on.' : lost ? 'The browser lost its connection to the graphics card, so the run cannot continue. Reload to go back down.' : 'Something failed while the station was loading. Reloading usually clears it. If it comes back, the line below says what broke.'));
      if (!no && !lost) card.append(h('code', '', msg)); const b = h('button', 'btn pri', 'Reload'); b.type = 'button'; b.addEventListener('click', () => location.reload()); card.append(b); el.append(card); b.focus();
    },
  };
}
