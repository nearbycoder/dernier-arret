// Runs on the audio thread. "mic" = bodycam capsule + AGC + preamp clipping; "limit" = 2 ms look-ahead brick-wall master limiter + meter.
class Mic extends AudioWorkletProcessor {
  static get parameterDescriptors() { return [{ name: 'amount', defaultValue: 1, minValue: 0, maxValue: 1, automationRate: 'k-rate' }]; }
  constructor() { super(); this.env = 0; this.s = [new Float64Array(8), new Float64Array(8)]; const w = f => { const k = Math.tan(Math.PI * f / sampleRate); return k; };
    const hp = w(68), n = 1 / (1 + Math.SQRT2 * hp + hp * hp); this.h = [n, 2 * (hp * hp - 1) * n, (1 - Math.SQRT2 * hp + hp * hp) * n];
    const lp = w(12500), m = 1 / (1 + Math.SQRT2 * lp + lp * lp); this.l = [lp * lp * m, 2 * (lp * lp - 1) * m, (1 - Math.SQRT2 * lp + lp * lp) * m];
    this.at = Math.exp(-1 / (sampleRate * .0006)); this.rl = Math.exp(-1 / (sampleRate * .19)); }
  process(inp, out, p) {
    const i = inp[0], o = out[0]; if (!i.length) return true; const A = p.amount[0], L = i[0], R = i[1] || i[0], oL = o[0], oR = o[1] || o[0], n = L.length, [h0, ha, hb] = this.h, [l0, la, lb] = this.l, s = this.s; let e = this.env;
    for (let k = 0; k < n; k++) {
      const a = Math.max(Math.abs(L[k]), Math.abs(R[k])); e = a > e ? a + (e - a) * this.at : a + (e - a) * this.rl;
      const over = e > .22 ? Math.pow(.22 / e, .5 * A) : 1; // 2:1 above -13 dBFS: guns pump the room down, exactly like a cheap AGC
      for (let c = 0; c < 2; c++) { const z = s[c], x = c ? R[k] : L[k];
        const y = h0 * (x - 2 * z[0] + z[1]) - ha * z[2] - hb * z[3]; z[1] = z[0]; z[0] = x; z[3] = z[2]; z[2] = y;
        let v = y * over * (1 + .35 * A); const b = v < 0 ? -v : v; if (b > .55) { const q = (b - .55) / .45; v = (v < 0 ? -1 : 1) * (.55 + .45 * q / Math.pow(1 + q * q * q, 1 / 3)); } // soft knee to 1.0
        const f = l0 * (v + 2 * z[4] + z[5]) - la * z[6] - lb * z[7]; z[5] = z[4]; z[4] = v; z[7] = z[6]; z[6] = f;
        (c ? oR : oL)[k] = f * A + v * (1 - A); } }
    this.env = e < 1e-9 ? 0 : e; return true; }
}
class Limit extends AudioWorkletProcessor {
  constructor() { super(); this.N = 96; this.d = [new Float32Array(this.N), new Float32Array(this.N)]; this.g = new Float32Array(this.N).fill(1); this.b = new Float32Array(this.N).fill(1); this.sum = this.N; this.i = 0; this.r = 1; this.rel = 1 - Math.exp(-1 / (sampleRate * .11)); this.pk = 0; this.sq = 0; this.gr = 1; this.c = 0; }
  process(inp, out) {
    const i = inp[0], o = out[0], N = this.N, C = .891; if (!i.length) { return true; } const L = i[0], R = i[1] || i[0], oL = o[0], oR = o[1] || o[0], [dL, dR] = this.d; let j = this.i, r = this.r;
    for (let k = 0; k < L.length; k++) {
      const a = Math.max(Math.abs(L[k]), Math.abs(R[k])), t = a > C ? C / a : 1; this.g[j] = t; let m = t; if (r < 1 || t < 1) for (let q = 0; q < N; q++) if (this.g[q] < m) m = this.g[q];
      r = m < r ? m : r + (m - r) * this.rel; this.sum += r - this.b[j]; this.b[j] = r; const g = Math.min(1, this.sum / N);
      const x = dL[j] * g, y = dR[j] * g; dL[j] = L[k]; dR[j] = R[k]; oL[k] = x > .97 ? .97 : x < -.97 ? -.97 : x; if (o[1]) oR[k] = y > .97 ? .97 : y < -.97 ? -.97 : y;
      const p = Math.max(Math.abs(x), Math.abs(y)); if (p > this.pk) this.pk = p; this.sq += x * x + y * y; if (g < this.gr) this.gr = g; j = j + 1 === N ? 0 : j + 1; }
    if (r > .99999) r = 1; this.i = j; this.r = r; this.c += L.length; if (this.c >= sampleRate / 10) { this.port.postMessage([this.pk, Math.sqrt(this.sq / this.c / 2), this.gr]); this.pk = this.sq = this.c = 0; this.gr = 1; this.sum = 0; for (let q = 0; q < N; q++) this.sum += this.b[q]; }
    return true; }
}
registerProcessor('da-mic', Mic); registerProcessor('da-limit', Limit);
