// Scripted shot sequences for test.html?job=<name>
type J = (T: any) => Promise<any>;
export const jobs: Record<string, J> = {
  async bursts(T) {
    T.go([-5.4, 1.65, 4], 0, -.05); await T.step(30);
    await T.strip('muzzle', [.017, .034, .25, .7], () => T.emit('muzzle', [-5.22, 1.5, 3.1], { dir: [0, 0, -1] })); await T.step(150);
    await T.strip('impact', [.034, .1, .25, .6], () => { T.emit('impact_tile', [-6.0, 1.5, 1.4], { dir: [-.6, 0, -.8], normal: [1, 0, 0] }); T.emit('impact_metal', [-4.6, 1.4, 1.4], { dir: [0, 0, -1], normal: [0, 0, 1] }); }); await T.step(150);
    await T.strip('blood', [.05, .1, .2, .4], () => T.emit('blood_spray', [-5.2, 1.35, 2.2], { dir: [.5, 0, -.86], normal: [-.3, 0, .9] })); await T.step(80);
    await T.strip('headpop', [.05, .1, .2, .4], () => T.emit('head_pop', [-5.3, 1.65, 2], { dir: [0, 0, -1], normal: [0, 0, 1] }));
  },
  async blood(T) { T.go([-5.4, 1.65, 4], 0, -.05); await T.step(40); await T.strip('headpop', [.05, .1, .2, .4], () => T.emit('head_pop', [-5.3, 1.65, 2], { dir: [0, 0, -1], normal: [0, 0, 1] })); await T.step(120); await T.strip('blood', [.05, .1, .2, .4], () => T.emit('blood_spray', [-5.2, 1.35, 2.2], { dir: [.5, 0, -.86], normal: [-.3, 0, .9] })); await jobs.boom(T); },
  async more(T) { T.go([-5.4, 1.65, 4], 0, -.05); await T.step(40); const P = [-5.3, 1.5, 1.8], N = [0, 0, 1], D = [0, 0, -1]; const L: any[] = [['impact_glass', P], ['impact_wood', P], ['impact_dirt', [-5.3, .02, 1.6]], ['splash', [-5.3, .05, 1.6]], ['sparks_burst', P], ['electric_arc', P], ['powerup_burst', P], ['gib_burst', [-5.3, 1.1, 1.2]], ['dust_fall', [-5.3, 3, 1]]];
    for (const [n, p] of L) { await T.strip('b_' + n, [.034, .12, .3, .7], () => T.emit(n, p, { dir: D, normal: n === 'impact_dirt' ? [0, 1, 0] : N }), 640); await T.step(100); } },
  async emit(T) { T.go([-5.4, 1.65, 4], 0, -.12); await T.step(20); for (const n of ['fire', 'fire_small', 'fire_oil', 'smoke_column', 'embers', 'rain_shaft', 'steam', 'drip', 'dust_motes', 'sparks_broken', 'blood_jet', 'flies', 'paper_drift', 'powerup_glow']) { const big = /rain|oil|column|paper|motes/.test(n); const e = T.addEmitter(n, [-5.3, n === 'drip' ? 3.2 : n === 'rain_shaft' ? 6 : n === 'flies' || n === 'powerup_glow' || n === 'blood_jet' ? 1.2 : .05, big ? -1.5 : 1.2], { dir: n === 'blood_jet' ? [.6, .7, 0] : undefined }); await T.step(170); await T.save('e_' + n, 1000); e.remove(); T.parts.clear(); await T.step(6); } },
  async boom(T) { T.go([-5.4, 1.65, 4], -.5, -.12); await T.step(20); await T.strip('explosion', [.017, .06, .15, .35, .7, 1.2, 2.2, 3.5, 5], () => T.emit('explosion', [-1.2, -1, -4], {}), 700); },
};
