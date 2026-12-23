// The browser side of host/host.blood: one function per `js_*` symbol, nothing else. No game logic lives here.
import { assetFetch, net, visited, LOCAL } from './assets.js';
import { runLods, closeLods } from './lods.js';

const FIRST = 16, H = new Array(FIRST).fill(null), S = new Uint8Array(1 << 20).fill(1), E = new Map(), free = [];
let X, U8, dev, cctx, ctxFmt, view = null, depth = 0, ev = null, lost = 0, game = 0n; const late = [], dec = new TextDecoder(), enc = new TextEncoder();
const u8 = () => (U8.buffer === X.memory.buffer ? U8 : (U8 = new Uint8Array(X.memory.buffer)));
const str = (p, n) => dec.decode(u8().subarray(p >>>= 0, p + Number(n)));
const put = o => { if (o === undefined || o === null) return 0; const h = free.pop() ?? H.length; H[h] = o; S[h] = 1; return h; };
const drop = h => { if (h < FIRST || H[h] === undefined) return; H[h] = undefined; E.delete(h); free.push(h); };
const track = p => { const h = put({}); const mark = H[h]; S[h] = 0; const ok = () => H[h] === mark; p.then(v => { if (ok()) { H[h] = v ?? 1; S[h] = 1; } }, e => { if (ok()) { S[h] = 2; E.set(h, String(e?.message ?? e)); } }); return h; };
const REF = /^@(\d+)$/, revive = (_, v) => { if (typeof v === 'string') { const m = REF.exec(v); if (m) return H[+m[1]]; } return v; };
const json = (p, n) => (Number(n) ? JSON.parse(str(p, n), revive) : undefined);
const blob = s => put(typeof s === 'string' ? enc.encode(s) : s);
const walk = (o, path) => { const k = path.split('.'), last = k.pop(); for (const a of k) o = o?.[a]; return [o, last]; };
const errOnce = (() => { const seen = new Set(); return (k, ...a) => { if (!seen.has(k)) { seen.add(k); console.error(...a); } }; })();
const canvasView = () => (view ??= cctx.getCurrentTexture().createView({ format: ctxFmt }));
const MAKE = ['createBuffer', 'createTexture', 'createSampler', 'createBindGroupLayout', 'createPipelineLayout', 'createBindGroup', 'createRenderPipeline', 'createComputePipeline', 'createRenderPipelineAsync', 'createComputePipelineAsync', 'createQuerySet'];
const stamps = (qs, q) => (qs ? { querySet: H[qs], beginningOfPassWriteIndex: q, endOfPassWriteIndex: q + 1 } : undefined);
const write = (b, off, p, bytes) => { if (bytes) dev.queue.writeBuffer(H[b], off >>> 0, X.memory.buffer, p >>> 0, bytes); };
const tex = (t, ap, data, layout) => { const a = new Uint32Array(X.memory.buffer, ap >>> 0, 9); dev.queue.writeTexture({ texture: H[t], mipLevel: a[0], origin: [a[1], a[2], a[3]] }, data, { offset: layout, bytesPerRow: a[7] || undefined, rowsPerImage: a[8] || undefined }, [a[4], a[5], a[6]]); };
const PARAM = [(p, v) => (p.value = v), (p, v, t) => p.setValueAtTime(v, t), (p, v, t, c) => p.setTargetAtTime(v, t, c), (p, v, t) => p.linearRampToValueAtTime(v, t), (p, v, t) => p.exponentialRampToValueAtTime(v, t), (p, _, t) => p.cancelScheduledValues(t)];
const size = { w: 1, h: 1 }, over = [];

const env = {
  js_log: (l, p, n) => console[['log', 'warn', 'error'][l]](str(p, n)), js_now: () => performance.now(), js_seed: () => Date.now() & 0x7fffffff,
  js_drop: drop, js_state: h => S[h], js_error: h => blob(E.get(h) ?? ''),
  js_blob_len: h => H[h]?.byteLength ?? 0,
  js_blob_read: (h, off, p, n) => { const s = H[h].subarray(off >>> 0, (off >>> 0) + Number(n)); u8().set(s, p >>> 0); return s.length; },
  js_blob_read4f: (h, off, p, n) => env.js_blob_read(h, off, p, Number(n) * 4) >> 2, js_blob_read4u: (h, off, p, n) => env.js_blob_read(h, off, p, Number(n) * 4) >> 2,
  js_blob_new: (p, n) => put(u8().slice(p >>> 0, (p >>> 0) + Number(n))),
  js_query: (p, n) => { const v = new URLSearchParams(location.search).get(str(p, n)); return v === null ? 0 : blob(v); },
  js_store_get: (p, n) => { try { const v = localStorage.getItem(str(p, n)); return v === null ? 0 : blob(v); } catch { return 0; } },
  js_store_set: (p, n, q, m) => { try { localStorage.setItem(str(p, n), str(q, m)); } catch { /* private window */ } },

  js_fetch: (p, n) => { const u = str(p, n); return track(assetFetch(u).then(async r => { if (!r.ok) throw new Error(`${r.status} ${u}`); return new Uint8Array(await r.arrayBuffer()); })); },
  js_request: (p, n, q, m, b, k) => { const method = str(p, n), url = str(q, m), body = str(b, k); return track(fetch(url, { method, body: body || undefined, headers: body ? { 'content-type': 'application/json' } : undefined }).then(async r => { if (!r.ok) throw new Error(`${r.status} ${url}`); return new Uint8Array(await r.arrayBuffer()); })); },
  js_net_got: () => net.got, js_net_quiet: () => (performance.now() - net.last) / 1000, js_is_local: () => +LOCAL, js_visited: () => track(visited().then(v => (v ? 1 : 0.5))),
  js_lods: h => track(runLods(H[h])), js_lods_close: closeLods,

  js_call: (h, p, n, q, m) => { const o = H[h], r = o[str(p, n)](...(json(q, m) ?? [])); return r instanceof Promise ? track(r) : put(r); },
  js_get: (h, p, n) => { const [o, k] = walk(H[h], str(p, n)); return put(o?.[k]); },
  js_set: (h, p, n, q, m) => { const [o, k] = walk(H[h], str(p, n)); if (o) o[k] = json(q, m); },
  js_set_num: (h, p, n, v) => { const [o, k] = walk(H[h], str(p, n)); if (o) o[k] = v; }, js_set_str: (h, p, n, q, m) => { const [o, k] = walk(H[h], str(p, n)); if (o) o[k] = str(q, m); },
  js_num: (h, p, n) => { if (!Number(n)) return +H[h]; const [o, k] = walk(H[h], str(p, n)); return +(o?.[k] ?? 0); },
  js_str: (h, p, n) => { const [o, k] = walk(H[h], str(p, n)); return blob(String(o?.[k] ?? '')); },

  js_dom_query: (h, p, n) => put(H[h].querySelector(str(p, n))), js_dom_create: (p, n, q, m) => { const e = document.createElement(str(p, n)); if (Number(m)) e.className = str(q, m); return put(e); },
  js_dom_template: (p, n) => { const t = document.createElement('template'); t.innerHTML = str(p, n).trim(); return put(t.content.firstElementChild); },
  js_dom_append: (a, b) => H[a].append(H[b]), js_dom_remove: h => { H[h]?.remove?.(); drop(h); }, js_dom_clear: h => H[h].replaceChildren(),
  js_dom_text: (h, p, n) => { H[h].textContent = str(p, n); }, js_dom_attr: (h, p, n, q, m) => H[h].setAttribute(str(p, n), str(q, m)), js_dom_class: (h, p, n, on) => H[h].classList.toggle(str(p, n), !!on),
  js_dom_style: (h, p, n, q, m) => H[h].style.setProperty(str(p, n), str(q, m)),
  js_dom_rect: (h, p) => { const r = H[h].getBoundingClientRect(); new Float32Array(X.memory.buffer, p >>> 0, 4).set([r.x, r.y, r.width, r.height]); },
  js_dom_animate: (h, p, n, q, m) => put(H[h].animate(json(p, n), json(q, m))),
  js_listen: (h, p, n, tag, f) => H[h].addEventListener(str(p, n), e => { if (f & 1) e.preventDefault?.(); if (f & 2) e.stopPropagation?.(); deliver(tag >>> 0, e); }, { capture: !!(f & 4), once: !!(f & 8), passive: !!(f & 16) }),
  js_event_text: (p, n) => { const w = str(p, n), t = ev?.target; return blob(String(w === 'value' ? t?.value ?? '' : w === 'id' ? t?.closest?.('[data-id]')?.dataset.id ?? '' : ev?.[w] ?? '')); }, js_event_prevent: () => ev?.preventDefault?.(),
  js_gamepad: (p, n) => { const g = [...(navigator.getGamepads?.() ?? [])].find(g => g?.mapping === 'standard'); if (!g) return 0; const o = new Float32Array(X.memory.buffer, p >>> 0, Number(n)); for (let i = 0; i < 4; i++) o[i] = g.axes[i] ?? 0; for (let i = 0; i + 4 < o.length; i++) o[i + 4] = g.buttons[i]?.value ?? 0; return 1; },
  js_rumble: (a, b, ms) => { for (const g of navigator.getGamepads?.() ?? []) g?.vibrationActuator?.playEffect?.('dual-rumble', { duration: ms, strongMagnitude: a, weakMagnitude: b })?.catch?.(() => {}); },

  js_gpu_init: () => track((async () => { const ad = await navigator.gpu?.requestAdapter({ powerPreference: 'high-performance' }); if (!ad?.features.has('texture-compression-bc')) throw new Error('WEBGPU_UNSUPPORTED');
    const want = ['shader-f16', 'subgroups', 'timestamp-query', 'float32-filterable', 'rg11b10ufloat-renderable', 'texture-compression-bc', 'float32-blendable', 'texture-formats-tier1', 'texture-formats-tier2', 'bgra8unorm-storage', 'dual-source-blending'].filter(f => ad.features.has(f)), L = ad.limits, lim = {};
    for (const k of ['maxSampledTexturesPerShaderStage', 'maxStorageBuffersPerShaderStage', 'maxStorageTexturesPerShaderStage', 'maxColorAttachmentBytesPerSample', 'maxBufferSize', 'maxStorageBufferBindingSize', 'maxComputeWorkgroupStorageSize', 'maxComputeInvocationsPerWorkgroup', 'maxInterStageShaderVariables', 'maxTextureDimension2D']) if (L[k] !== undefined) lim[k] = L[k];
    dev = H[5] = await ad.requestDevice({ requiredFeatures: want, requiredLimits: lim });
    dev.lost.then(i => { if (i.reason !== 'destroyed') lost = 1; }); dev.onuncapturederror = e => errOnce(e.error.message.slice(0, 160), '[gpu]', e.error.message); cctx = H[3].getContext('webgpu');
    return enc.encode(JSON.stringify({ vendor: ad.info?.vendor ?? '', architecture: ad.info?.architecture ?? '', features: want, format: navigator.gpu.getPreferredCanvasFormat(), limits: { maxStorageBufferBindingSize: L.maxStorageBufferBindingSize, maxTextureDimension2D: L.maxTextureDimension2D } })); })()),
  js_gpu_configure: (p, n) => { const d = json(p, n); d.device = dev; ctxFmt = d.viewFormats?.[0] ?? d.format; cctx.configure(d); view = null; },
  js_canvas_size: p => new Float32Array(X.memory.buffer, p >>> 0, 3).set([size.w, size.h, devicePixelRatio]), js_canvas_resize: (w, h) => { H[3].width = w; H[3].height = h; view = null; },
  js_gpu_make: (k, p, n) => { const r = dev[MAKE[k]](json(p, n)); return r instanceof Promise ? track(r) : put(r); },
  js_gpu_shader: (p, n, q, m) => { const label = str(p, n), code = str(q, m), s = dev.createShaderModule({ label, code }); s.getCompilationInfo().then(i => { const e = i.messages.filter(x => x.type === 'error'), L = code.split('\n'); if (e.length) errOnce('sh:' + label, `[wgsl] ${label}\n` + e.slice(0, 6).map(x => `  ${x.message}\n    ${x.lineNum}: ${L[x.lineNum - 1]?.trim().slice(0, 200)}`).join('\n')); }); return put(s); },
  js_gpu_view: (t, p, n) => put(H[t].createView(json(p, n))), js_gpu_layout_of: (p, g) => put(H[p].getBindGroupLayout(g)), js_gpu_destroy: h => { H[h]?.destroy?.(); drop(h); },
  js_gpu_write_f32: (b, o, p, n) => write(b, o, p, Number(n) * 4), js_gpu_write_u32: (b, o, p, n) => write(b, o, p, Number(n) * 4), js_gpu_write_u16: (b, o, p, n) => write(b, o, p, Number(n) * 2), js_gpu_write_u8: (b, o, p, n) => write(b, o, p, Number(n)),
  js_gpu_write_blob: (b, o, h, from, len) => dev.queue.writeBuffer(H[b], o >>> 0, H[h], from >>> 0, len >>> 0),
  js_gpu_write_tex: (t, a, _, p, n) => tex(t, a, u8().subarray(p >>> 0, (p >>> 0) + Number(n)), 0), js_gpu_write_tex_f32: (t, a, _, p, n) => tex(t, a, u8().subarray(p >>> 0, (p >>> 0) + Number(n) * 4), 0),
  js_gpu_write_tex_blob: (t, a, _, h, from, len) => tex(t, a, H[h].subarray(from >>> 0, (from >>> 0) + (len >>> 0)), 0),
  js_enc_new: () => put(dev.createCommandEncoder()), js_desc: (p, n) => put(json(p, n)),
  js_begin_render: (e, d, qs, q) => { const D = { ...H[d], timestampWrites: stamps(qs, q) }; if (D.colorAttachments) D.colorAttachments = D.colorAttachments.map(a => (a?.view === '@canvas' ? { ...a, view: canvasView() } : a)); return put(H[e].beginRenderPass(D)); },
  js_begin_compute: (e, p, n, qs, q) => put(H[e].beginComputePass({ label: str(p, n), timestampWrites: stamps(qs, q) })),
  js_pass_end: p => { H[p].end(); drop(p); }, js_pass_pipeline: (p, h) => H[p].setPipeline(H[h]), js_pass_group: (p, i, g) => H[p].setBindGroup(i, g === 8 ? canvasView() : H[g]),
  js_pass_group_dyn: (p, i, g, o, n) => H[p].setBindGroup(i, H[g], new Uint32Array(X.memory.buffer, o >>> 0, Number(n)), 0, Number(n)),
  js_pass_vertex: (p, s, b, o) => H[p].setVertexBuffer(s, H[b], o >>> 0), js_pass_index: (p, b, w, o) => H[p].setIndexBuffer(H[b], w ? 'uint32' : 'uint16', o >>> 0),
  js_pass_draw: (p, v, i, fv, fi) => H[p].draw(v >>> 0, i >>> 0, fv >>> 0, fi >>> 0), js_pass_draw_indexed: (p, c, i, f, b, fi) => H[p].drawIndexed(c >>> 0, i >>> 0, f >>> 0, b, fi >>> 0),
  js_pass_dispatch: (p, x, y, z) => H[p].dispatchWorkgroups(x, y, z), js_pass_viewport: (p, x, y, w, h) => H[p].setViewport(x, y, w, h, 0, 1), js_pass_scissor: (p, x, y, w, h) => H[p].setScissorRect(x, y, w, h), js_pass_blend: (p, r, g, b, a) => H[p].setBlendConstant({ r, g, b, a }),
  js_enc_copy_buffer: (e, s, so, d, o, n) => H[e].copyBufferToBuffer(H[s], so >>> 0, H[d], o >>> 0, n >>> 0), js_enc_copy_texture: (e, d) => { const D = H[d]; H[e].copyTextureToTexture(D.source, D.destination, D.size); },
  js_enc_clear_buffer: (e, b, o, n) => H[e].clearBuffer(H[b], o >>> 0, n >>> 0), js_enc_resolve: (e, q, f, c, d, o) => H[e].resolveQuerySet(H[q], f, c, H[d], o >>> 0), js_enc_submit: e => { dev.queue.submit([H[e].finish()]); drop(e); },
  js_gpu_read: (b, o, n) => { const B = H[b]; return track(B.mapAsync(1, o >>> 0, n >>> 0).then(() => { const r = new Uint8Array(B.getMappedRange(o >>> 0, n >>> 0)).slice(); B.unmap(); return r; })); },
  js_gpu_done: () => track(dev.queue.onSubmittedWorkDone()), js_gpu_lost: () => lost,

  js_au_init: (p, n) => { const c = (H[6] = new AudioContext({ sampleRate: 48000, latencyHint: 'interactive' })), u = str(p, n); return track(u ? c.audioWorklet.addModule(new URL(u, document.baseURI)) : Promise.resolve()); }, js_au_time: () => H[6].currentTime,
  js_au_node: (p, n, q, m) => { const k = str(p, n), o = json(q, m) ?? {}; return put(k === 'AudioWorkletNode' ? new AudioWorkletNode(H[6], o.name, o) : new globalThis[k](H[6], o)); },
  js_au_connect: (a, b) => { H[a].connect(H[b] === H[6] ? H[6].destination : H[b]); }, js_au_connect_out: (a, b, o, i) => { H[a].connect(H[b], o, i); }, js_au_connect_param: (a, b, p, n) => { H[a].connect(H[b][str(p, n)]); }, js_au_disconnect: a => H[a]?.disconnect(),
  js_au_param: (h, p, n, op, v, t, c) => { const k = str(p, n), P = H[h][k] ?? H[h].parameters?.get(k); PARAM[op](P, v, t, c); },
  js_au_start: (h, w, o, d) => (H[h].buffer !== undefined ? (d < 0 ? H[h].start(w, o) : H[h].start(w, o, d)) : H[h].start(w)),
  js_au_stop: (h, w) => { const n = H[h]; if (!n) return; n.addEventListener('ended', () => { if (H[h] === n) drop(h); }); try { n.stop(w); } catch { drop(h); } },
  js_au_decode: (h, f, n) => track(H[6].decodeAudioData(H[h].slice(f >>> 0, (f >>> 0) + (n >>> 0)).buffer)), js_au_buffer: (c, n, r) => put(H[6].createBuffer(c, n, r)),
  js_au_buffer_write: (b, c, p, n) => H[b].copyToChannel(new Float32Array(X.memory.buffer, p >>> 0, Number(n)), c), js_au_buffer_read: (b, c, f, p, n) => H[b].copyFromChannel(new Float32Array(X.memory.buffer, p >>> 0, Number(n)), c, f),
  js_au_ended: h => (h ? (H[h].addEventListener('ended', () => over.push(h)), 0) : over.shift() ?? 0),

  js_event_stop: () => { ev?.preventDefault?.(); ev?.stopImmediatePropagation?.(); },
  js_canvas: (h, p, n) => { const g = H[h], a = new Float64Array(X.memory.buffer, p >>> 0, Number(n)); for (let i = 0; i < a.length;) switch (a[i++]) { case 0: g.fillRect(a[i++], a[i++], a[i++], a[i++]); break; case 1: g.drawImage(H[a[i++]], a[i++], a[i++], a[i++], a[i++], a[i++], a[i++], a[i++], a[i++]); break; case 2: g.beginPath(); break; case 3: g.moveTo(a[i++], a[i++]); break; case 4: g.lineTo(a[i++], a[i++]); break; case 5: g.stroke(); break; case 6: g.globalCompositeOperation = a[i++] ? 'destination-out' : 'source-over'; break; default: return; } },
};

/** calls an export; browser events raised meanwhile (focus, blur …) wait until it has returned */
function enter(f, ...a) { depth++; try { return f(...a); } catch (e) { errOnce(String(e), e, trapText()); throw e; } finally { if (!--depth) while (late.length) { const [t, e] = late.shift(); deliver(t, e); } } }
const trapText = () => { try { const p = X.__blood_last_trap_ptr?.() >>> 0; if (!p) return ''; const b = u8(); let n = p; while (b[n]) n++; return dec.decode(b.subarray(p, n)); } catch { return ''; } };
function deliver(tag, e) { if (!game) return; if (depth) { late.push([tag, e]); return; } ev = e; const w = e.type === 'wheel', x = w ? e.deltaX : e.movementX ?? e.clientX ?? 0, y = w ? e.deltaY : e.movementY ?? 0;
  try { enter(X.app_event, game, tag, x, y, e.clientX ?? 0, e.clientY ?? 0, (e.button ?? 0) | (e.shiftKey ? 256 : 0) | (e.ctrlKey ? 512 : 0) | (e.altKey ? 1024 : 0) | (e.metaKey ? 2048 : 0) | (e.repeat ? 4096 : 0) | (e.isTrusted ? 8192 : 0)); } finally { ev = null; } }

/** a trap in the WebAssembly code ends the run for good: say so instead of showing a frozen picture */
function stopped(root) { document.exitPointerLock?.(); H[6]?.suspend?.(); const d = document.createElement('div'); d.style.cssText = 'position:fixed;inset:0;z-index:99;display:grid;place-content:center;justify-items:center;gap:18px;background:rgba(5,6,7,.82);color:#e9e6dc;font:18px/1.5 system-ui,sans-serif;text-align:center'; d.append('The game ran into an error and stopped. Your settings and scores are safe.'); const b = document.createElement('button'); b.textContent = 'Restart'; b.style.cssText = 'font:inherit;padding:10px 26px;cursor:pointer'; b.onclick = () => location.reload(); d.append(b); root.append(d); b.focus(); }

export async function start(canvas, root, dir = './') {
  H[1] = window; H[2] = document; H[3] = canvas; H[4] = root; H[7] = document.documentElement; H[9] = navigator;
  const [{ instance }, shaders] = await Promise.all([WebAssembly.instantiateStreaming(fetch(dir + 'app.wasm'), { env }), fetch(dir + 'shaders.txt').then(r => r.text())]); H[10] = enc.encode(shaders); X = instance.exports; U8 = new Uint8Array(X.memory.buffer); X.__wasm_call_ctors?.();
  Object.defineProperty(H, 8, { get: canvasView });
  const measure = () => { const r = canvas.getBoundingClientRect(); size.w = Math.max(1, r.width); size.h = Math.max(1, r.height); }; measure(); new ResizeObserver(measure).observe(canvas); addEventListener('resize', measure);
  game = enter(X.app_new);
  const cmd = s => { view = null; /* a command may draw frames outside requestAnimationFrame: last frame's texture is gone by then */ const b = enc.encode(s), p = X.blood_alloc(b.length || 1, 16) >>> 0; u8().set(b, p); const h = enter(X.app_command, game, p, b.length); X.blood_free(p, b.length || 1); const r = h ? dec.decode(H[h]) : ''; drop(h); return r ? JSON.parse(r) : undefined; };
  globalThis.__game = new Proxy({ exports: X, handles: () => H.length - free.length, /** what the handles hold, to find leaks */ kinds: () => { const n = {}; for (const h of H) if (h != null) { const k = h.constructor?.name ?? typeof h; n[k] = (n[k] ?? 0) + 1; } return n; },
    /** like step, but lets the graphics card catch up every `chunk` frames: for long runs */ async stepAsync(n, dt = 1 / 60, chunk = 20, every = 1) { let t; for (let i = 0; i < n; i += chunk) { t = globalThis.__game.step(Math.min(chunk, n - i), dt, every); await dev?.queue.onSubmittedWorkDone(); } return t; }, done: () => dev.queue.onSubmittedWorkDone() }, { get: (t, k) => t[k] ?? ((...a) => cmd(JSON.stringify([k, ...a]))) });
  let dead = false; const frame = t => { if (dead) return; view = null; try { enter(X.app_frame, game, t); } catch (e) { dead = true; stopped(root); console.error('stopped', e, trapText()); globalThis.__dead = String(e) + ' ' + trapText(); } requestAnimationFrame(frame); }; requestAnimationFrame(frame);
}
export const test = { env, H, setExports: x => { X = x; U8 = new Uint8Array(x.memory.buffer); }, enter };
