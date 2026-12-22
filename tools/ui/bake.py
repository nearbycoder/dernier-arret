"""Bakes the UI material textures (enamel, card, foil, faience wall, chips) → public/assets/ui/*.webp.  Procedural, no third-party input."""
import numpy as np, os
from PIL import Image, ImageFilter
from scipy.ndimage import gaussian_filter as G, distance_transform_edt as edt, zoom
OUT = os.path.join(os.path.dirname(__file__), '../../public/assets/ui'); os.makedirs(OUT, exist_ok=True)
R = np.random.default_rng(47)
def noise(h, w, s, wrap=True):
    n = G(R.standard_normal((h, w)), s, mode='wrap' if wrap else 'reflect'); return n / (n.std() + 1e-9)
def fbm(h, w, s, o=4):
    a = np.zeros((h, w)); k = 1.
    for i in range(o): a += k * noise(h, w, max(.6, s / 2**i)); k *= .55
    return a / a.std()
def save(name, a, q=88, alpha=None):
    a = np.clip(a, 0, 1)
    if alpha is not None: a = np.dstack([a, np.clip(alpha, 0, 1)])
    Image.fromarray((a * 255 + .5).astype(np.uint8)).save(f'{OUT}/{name}.webp', quality=q, method=6); print(name, a.shape, os.path.getsize(f'{OUT}/{name}.webp')//1024, 'KB')
def srgb(h): return np.array([int(h[i:i+2], 16)/255 for i in (0, 2, 4)])
smooth = lambda a, b, x: (lambda t: t*t*(3-2*t))(np.clip((x-a)/(b-a), 0, 1))
def shade(hf, k, l=(-.45, -.75, .5)):
    gy, gx = np.gradient(hf); n = np.dstack([-gx*k, -gy*k, np.ones_like(hf)]); n /= np.linalg.norm(n, axis=2, keepdims=True); l = np.array(l)/np.linalg.norm(l); return n, np.clip(n @ l, 0, 1)

# ── enamel: neutral light/dark modulation around mid-grey, used with background-blend over any plate colour
h, w = 512, 1024
peel = noise(h, w, 2.2)*.5 + noise(h, w, 5)*.5; n, d = shade(peel, .05); d = (d - d.mean())
dirt = smooth(.4, 2.6, fbm(h, w, 60)); runs = smooth(1.2, 3., G(R.standard_normal((h, w)), (90, 1.6), mode='wrap')/G(R.standard_normal((h, w)), (90, 1.6), mode='wrap').std())
speck = (G(R.random((h, w)) > .9994, .8).astype(float) if False else G((R.random((h, w)) > .9993).astype(float), .8)); speck /= speck.max()
scr = np.zeros((h, w))
for _ in range(70):
    x, y, a, L = R.random()*w, R.random()*h, R.normal(.15, .5), R.integers(20, 160)
    t = np.arange(L); scr[((y+np.sin(a)*t).astype(int)) % h, ((x+np.cos(a)*t).astype(int)) % w] = R.random()*.8
v = .5 + d*.9 + noise(h, w, 40)*.012 - dirt*.10 - runs*.05 + G(scr, .6)*.10 - speck*.3
save('enamel', np.dstack([v*1.0, v*.995, v*.98]), 86)

# ── chips: enamel knocked off around a screw, black undercoat + rust, alpha
def chip(name, s, seed, rad):
    global R; R = np.random.default_rng(seed)
    y, x = np.mgrid[0:s, 0:s]; r = np.hypot(x-s/2, y-s/2)/(s/2); e = r + fbm(s, s, 9)*.07 + noise(s, s, 14)*.08
    al = 1 - smooth(rad, rad+.035, e); core = 1 - smooth(rad*.72, rad*.86, e + noise(s, s, 3)*.03)
    F = fbm(s, s, 5); rust = np.stack([.34+.09*F, .17+.05*F, .085+.025*F], 2); black = np.ones((s, s, 3))*srgb('15181c')
    c = black*(1-core[..., None]) + rust*core[..., None]
    rim = np.clip(smooth(rad-.03, rad, e)*al, 0, 1)[..., None]; c = c*(1-rim*.5) + srgb('d8dccf')*rim*.5
    halo = np.exp(-np.maximum(e-rad, 0)*9)*.38*(y > s*.2)
    a = np.maximum(al, halo); c = c*al[..., None] + srgb('4a2714')*(1-al[..., None]); save(name, c, 90, a)
chip('chip1', 128, 3, .42); chip('chip2', 128, 8, .30); chip('chip3', 192, 21, .5); R = np.random.default_rng(12)

# ── card stock (ticket) – tileable, neutral-warm
h, w = 512, 512
fib = np.zeros((h, w))
for _ in range(1500):
    x, y, a, L, b = R.random()*w, R.random()*h, R.random()*6.3, R.integers(4, 13), R.normal(0, .06)
    t = np.arange(L); aa = a + b*t; fib[((y+np.cumsum(np.sin(aa))).astype(int)) % h, ((x+np.cumsum(np.cos(aa))).astype(int)) % w] += R.choice([-1, -1, 1])*R.random()
f = G(fib, .55, mode='wrap'); v = .93 + f*.085 + noise(h, w, .8)*.012 + noise(h, w, 30)*.012
save('card', np.dstack([v, v*.985, v*.955]), 84)
# ── gold foil on card
br = G(R.standard_normal((h, w)), (.7, 26), mode='wrap'); br /= br.std(); cr = np.abs(noise(h, w, 16)); cr = 1 - smooth(0, .03, cr)
v = .76 + br*.016 + noise(h, w, 50)*.05 - cr*.10*(noise(h, w, 30) > .6)
save('gold', np.dstack([v*1.22, v*.98, v*.50]), 88)

# ── faience wall: bevelled 75x150 tiles, running bond, raking light, cracks, missing patches
W, H = 2400, 1500; tw, th = 150, 75; R = np.random.default_rng(1913)
y, x = np.mgrid[0:H, 0:W].astype(np.float32); row = (y//th).astype(int); ox = (row % 2)*(tw/2); col = ((x+ox)//tw).astype(int)
lx = (x+ox) % tw; ly = y % th; ed = np.minimum(np.minimum(lx, tw-lx), np.minimum(ly, th-ly))
hgt = np.clip((ed-1.6)/11., 0, 1); hgt = np.where(hgt < 1, hgt, 1)*9
rid = lambda s, lo, hi: np.random.default_rng(s).uniform(lo, hi, (64, 64))[row % 64, col % 64]
tx, ty = rid(1, -.022, .022), rid(2, -.022, .022); hgt = hgt + (lx-tw/2)*tx + (ly-th/2)*ty + noise(H, W, 7)*.05 + noise(H, W, 26)*.22
grout = ed < 1.7; miss = np.zeros((H, W), bool); M = np.random.default_rng(5); nr, nc = H//th+1, W//tw+2; mm = np.zeros((64, 64), bool)
for cx, cy, k in [(14.2, 4.3, 2.3), (1.6, 15.5, 2.6), (15.3, 17.5, 1.6)]:
    for r in range(nr):
        for c in range(nc):
            if np.hypot((c-cx), (r-cy)*.62) + M.normal(0, .35) < k*.62: mm[r, c] = True
miss = mm[row % 64, col % 64]
rough = fbm(H, W, 22)*.9 + fbm(H, W, 4)*.35; hgt = np.where(miss, rough*1.0-7, hgt); hgt = np.where(grout & ~miss, noise(H, W, 1.2)*.25-1, hgt)
# cracks: voronoi edges in selected tiles
pts = np.random.default_rng(9).random((900, 2))*[H, W]
from scipy.spatial import cKDTree
q = np.stack([y+noise(H, W, 9)*3, x+noise(H, W, 9)*3], -1).reshape(-1, 2); dd, _ = cKDTree(pts).query(q, k=2, workers=-1); cr = (dd[:, 1]-dd[:, 0]).reshape(H, W)
crk = (cr < 1.1) & (rid(4, 0, 1) < .16) & ~miss
n, _ = shade(hgt, .55); px, py = x/W, y/H
Lp = np.array([.30, -.25, .55]); L = np.dstack([Lp[0]-px, (Lp[1]-py)*H/W, np.full_like(px, Lp[2])]); dist = np.linalg.norm(L, axis=2); L /= dist[..., None]
nl = np.clip((n*L).sum(2), 0, 1); att = .52/(dist**2.6+.12)
hv = L + np.array([0, 0, 1.]); hv /= np.linalg.norm(hv, axis=2, keepdims=True); sp = np.clip((n*hv).sum(2), 0, 1)**90
yel = rid(6, 0, 1); alb = srgb('d9d5c4')[None, None]*(1-.10*rid(7, 0, 1))[..., None]; alb = alb*(1-yel[..., None]*np.array([0, .035, .13]))
grime = np.clip(smooth(-.2, 2.2, fbm(H, W, 90))*.55 + (1-smooth(1.7, 7, ed))*.55 + smooth(.55, 1.1, py + noise(H, W, 40)*.05)*.6 + smooth(1.3, 3., G(R.standard_normal((H, W)), (120, 3))/G(R.standard_normal((H, W)), (120, 3)).std())*.35, 0, 1)
alb = alb*(1-grime[..., None]*np.array([.62, .68, .76])); alb = np.where((grout & ~miss)[..., None], srgb('2c2a26'), alb)
sub = srgb('5c5347')*(1+rough[..., None]*.13); alb = np.where(miss[..., None], sub, alb); alb = np.where(crk[..., None], alb*.35, alb)
ao = np.clip(1-G(miss.astype(float), 9)*.0 - (miss & (edt(miss) < 12))*.45, 0, 1)
c = alb*(nl*att*ao+.012)[..., None]*np.array([1., .985, .90]) + (sp*att*.55*(1-grime*.8)*(~miss)*(~grout))[..., None]*np.array([1, .98, .9])
c = c/(1+c*.55); save('faience', np.clip(c, 0, 1)**(1/2.2)*.98 + R.standard_normal((H, W, 1))*.008, 80)
