import fs from 'node:fs';
export async function connect(P = 9397) { let t; for (let i = 0; i < 40 && !t; i++) { try { t = (await (await fetch(`http://127.0.0.1:${P}/json`)).json()).find(x => x.type === 'page'); } catch { } if (!t) await sleep(250); }
  const ws = new WebSocket(t.webSocketDebuggerUrl); await new Promise(r => (ws.onopen = r)); let id = 0; const w = new Map(), logs = [], bad = [];
  ws.onmessage = m => { const d = JSON.parse(m.data); if (d.id) { w.get(d.id)?.(d); w.delete(d.id); } else if (d.method === 'Runtime.consoleAPICalled' && /error|warn/.test(d.params.type)) logs.push(d.params.type + ' ' + d.params.args.map(a => a.value ?? a.description ?? '').join(' ').slice(0, 300)); else if (d.method === 'Runtime.exceptionThrown') logs.push('EXC ' + JSON.stringify(d.params.exceptionDetails).slice(0, 400)); else if (d.method === 'Network.responseReceived' && d.params.response.status >= 400) bad.push(d.params.response.status + ' ' + d.params.response.url); else if (d.method === 'Network.loadingFailed' && !d.params.canceled) bad.push('FAILED ' + d.params.errorText); };
  const call = (method, params = {}) => new Promise(r => { w.set(++id, d => r(d.result ?? d)); ws.send(JSON.stringify({ id, method, params })); });
  await call('Runtime.enable'); await call('Network.enable'); await call('Page.enable'); await call('Emulation.setFocusEmulationEnabled', { enabled: true });
  const size = (width, height, deviceScaleFactor = 1) => call('Emulation.setDeviceMetricsOverride', { width, height, deviceScaleFactor, mobile: false });
  const ev = async code => { const r = await call('Runtime.evaluate', { expression: `(async()=>{${code}})()`, awaitPromise: true, returnByValue: true }); return r.exceptionDetails ? { error: r.exceptionDetails.exception?.description } : r.result?.value; };
  const shot = async f => { const r = await call('Page.captureScreenshot', { format: 'jpeg', quality: 88 }); fs.writeFileSync(f, Buffer.from(r.data, 'base64')); };
  const key = async (code, down, k = code) => call('Input.dispatchKeyEvent', { type: down ? 'keyDown' : 'keyUp', code, key: k, windowsVirtualKeyCode: k.length === 1 ? k.toUpperCase().charCodeAt(0) : k === 'Escape' ? 27 : k === 'Shift' ? 16 : 0 });
  const mouse = (type, x, y, button = 'none', buttons = 0) => call('Input.dispatchMouseEvent', { type, x, y, button, buttons, clickCount: type === 'mouseMoved' ? 0 : 1 });
  return { call, ev, shot, key, mouse, size, logs, bad, close: () => ws.close() }; }
export const sleep = ms => new Promise(r => setTimeout(r, ms));
