// A browser's sound API that makes no sound: it runs a clock, ends sources and writes down everything it is told. Both games play into it.
import { createHash } from 'node:crypto';
export const clock = { t: 0, ms: 0 };
export let rec; export const begin = names => (rec = { log: [], fresh: [], counts: {}, live: new Set(), jobs: [], names, latency: 0, errors: [], frame: 0, started: 0 });
const say = (...a) => rec.log.push([rec.frame, ...a]);
class Param {
  constructor(node, name, v) { this.node = node; this.name = name; this.v = Math.fround(v); }
  get value() { return this.v; } set value(v) { if (!Number.isFinite(v)) throw new TypeError(`${this.node.id}.${this.name} = ${v}`); this.v = Math.fround(v); if (this.node.old) say(this.node.id, this.name, 'value', this.v, 0, 0); }
  op(k, v, t, c = 0) { if (![v, t, c].every(Number.isFinite) || t < 0) throw new RangeError(`${this.node.id}.${this.name}.${k}(${v}, ${t}, ${c})`); say(this.node.id, this.name, k, v, t, c); if (this.name === 'playbackRate') this.v = v; }
  setValueAtTime(v, t) { this.op('at', v, t); } setTargetAtTime(v, t, c) { this.op('target', v, t, c); } linearRampToValueAtTime(v, t) { this.op('linear', v, t); } cancelScheduledValues(t) { this.op('cancel', 0, t); }
}
const KINDS = {
  GainNode: { params: { gain: 1 } }, BiquadFilterNode: { params: { frequency: 350, Q: 1, gain: 0, detune: 0 }, type: 'lowpass' }, StereoPannerNode: { params: { pan: 0 } }, DelayNode: { params: { delayTime: 0 }, maxDelayTime: 1 },
  PannerNode: { params: { positionX: 0, positionY: 0, positionZ: 0, orientationX: 1, orientationY: 0, orientationZ: 0 }, panningModel: 'equalpower', distanceModel: 'inverse', refDistance: 1, rolloffFactor: 1, maxDistance: 10000 }, ConvolverNode: { params: {}, normalize: true, buffer: null },
  AudioBufferSourceNode: { params: { playbackRate: 1, detune: 0 }, buffer: null, loop: false, loopStart: 0, loopEnd: 0 }, AudioWorkletNode: { params: {} }, AudioListener: { params: Object.fromEntries('positionX positionY positionZ forwardX forwardY forwardZ upX upY upZ'.split(' ').map(k => [k, 0])) }, AudioDestinationNode: { params: {} }, DynamicsCompressorNode: { params: { threshold: -24, ratio: 12, attack: .003, release: .25, knee: 30 } },
};
class Node_ {
  constructor(kind, ctx, o = {}) {
    const d = KINDS[kind], n = (rec.counts[kind] = (rec.counts[kind] ?? 0) + 1); this.kind = kind; this.id = kind.replace('Node', '') + n; this.old = false; this.keys = Object.keys(d).filter(k => k !== 'params'); this.on = []; this.channelCount = 2; this.channelCountMode = 'max'; this.context = ctx;
    for (const k in d.params) this[k] = new Param(this, k, d.params[k]); for (const k of this.keys) this[k] = d[k];
    for (const k in o) { if (k === 'disableNormalization') this.normalize = !o[k]; else if (k in d.params) this[k].v = Math.fround(o[k]); else if (this.keys.includes(k) || k.startsWith('channel')) this[k] = o[k]; else if (kind !== 'AudioWorkletNode') throw new TypeError(`${kind}: option ${k}`); }
    if (kind === 'AudioWorkletNode') { this.id += o.processor; this.port = { start() {}, set onmessage(_) {} }; this.parameters = new Map([['amount', new Param(this, 'amount', 1)]]); } rec.fresh.push(this); rec.log.made?.add(this.id);
  }
  connect(b) { if (!(b instanceof Node_)) throw new TypeError('connect to ' + b); say(this.id, 'connect', b.id); return b; }
  disconnect(b) { if (this.kind !== 'StereoPannerNode') say(this.id, 'disconnect', b ? b.id : '*'); }
  addEventListener(k, f) { if (k === 'ended') this.on.push(f); }
  start(when, off) { if (this.started) throw new Error('started twice'); if (!this.buffer) throw new Error('no buffer'); this.started = true; this.when = when; this.pos = off ?? 0; this.until = Infinity; rec.live.add(this); rec.started++; say(this.id, 'start', this.buffer.name, this.playbackRate.v, when, off ?? 0); }
  stop(when) { if (!this.started) throw new Error('stopped before start'); this.until = when; say(this.id, 'stop', when, 0, 0); }
  /** what a node looked like at the end of the frame that made it */
  shape() { return this.keys.map(k => `${k}=${this[k]?.name ?? (typeof this[k] === 'number' ? this[k].toFixed(5) : this[k])}`).concat(`${this.channelCount}${this.channelCountMode}`).join(' '); }
}
const make = kind => class extends Node_ { constructor(ctx, o) { super(kind, ctx, o); } };
for (const k in KINDS) globalThis[k] = make(k);
globalThis.AudioWorkletNode = class extends Node_ { constructor(ctx, name, o) { super('AudioWorkletNode', ctx, { ...o, processor: name }); } };
globalThis.AudioContext = class {
  constructor(o) { this.sampleRate = o?.sampleRate; this.state = 'suspended'; this.destination = new AudioDestinationNode(this); this.listener = new AudioListener(this); this.audioWorklet = { addModule: async () => { if (rec.noWorklet) throw new Error('no worklets here'); } }; if (this.sampleRate !== 48000) throw new Error('sample rate ' + this.sampleRate); }
  get currentTime() { return clock.t; } async resume() { this.state = 'running'; } async close() {}
  createGain() { return new GainNode(this); } createBiquadFilter() { return new BiquadFilterNode(this); } createStereoPanner() { return new StereoPannerNode(this); } createDelay(m) { return new DelayNode(this, { maxDelayTime: m }); } createPanner() { return new PannerNode(this); } createConvolver() { return new ConvolverNode(this); } createBufferSource() { return new AudioBufferSourceNode(this); }
  createDynamicsCompressor() { return new DynamicsCompressorNode(this); }
  decodeAudioData(b) { const h = hash(new Uint8Array(b)), n = rec.names.get(h); return new Promise((ok, no) => rec.jobs.push([rec.frame + rec.latency, () => (n ? ok({ name: n[0], duration: n[1], numberOfChannels: 1, length: n[1] * 48000 }) : no(new Error('unknown clip')))])); }
};
export const hash = u => createHash('md5').update(u).digest('hex');
/** one step of time between two frames: sources play on and end, decodes finish */
export async function tick(dt) {
  await settle(); flush(); // what the last frame left to promises happens before time goes on
  rec.frame++; clock.t += dt; clock.ms += dt * 1000;
  for (const s of [...rec.live]) { s.pos += Math.max(0, Math.min(dt, clock.t - s.when)) * s.playbackRate.v; if (clock.t >= s.until || (!s.loop && s.pos >= s.buffer.duration)) { rec.live.delete(s); s.onended?.(); for (const f of s.on) f(); } }
  for (let k = 0; k < 400 && rec.jobs.some(j => j[0] <= rec.frame); k++) { const due = rec.jobs.filter(j => j[0] <= rec.frame); rec.jobs = rec.jobs.filter(j => j[0] > rec.frame); for (const j of due) j[1](); await settle(); }
  await settle();
}
export const settle = () => new Promise(r => setImmediate(r));
/** the frame is over: nodes made in it are described once, as they are now */
export function flush() { for (const n of rec.fresh) { say(n.id, 'new', n.shape()); for (const k in KINDS[n.kind].params) say(n.id, k, 'born', n[k].v, 0, 0); n.old = true; } rec.fresh.length = 0; }
