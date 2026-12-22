"""lane widths on the shipped nav grid: widest path from the player to key places, and where it is tightest. usage: check.py [min_width=1.4]"""
import json,sys,heapq,numpy as np
D='public/assets/level'; n=json.load(open(f'{D}/nav.json')); L=json.load(open(f'{D}/level.json')); nx,nz=n['dims']; b=open(f'{D}/nav.bin','rb').read(); H=np.frombuffer(b,'<f4',nx*nz).reshape(nz,nx); C=np.frombuffer(b,np.uint8,nx*nz,nx*nz*4).reshape(nz,nx)*.1
o,c=n['origin'],n['cell']; WANT=float(sys.argv[1]) if len(sys.argv)>1 else 1.4
def cell(p,r=4):
    i,j=int((p[2]-o[1])/c),int((p[0]-o[0])/c); q=[(abs(a)+abs(d)+4*abs(H[i+a,j+d]-p[1]),i+a,j+d) for a in range(-r,r+1) for d in range(-r,r+1) if 0<=i+a<nz and 0<=j+d<nx and H[i+a,j+d]>-900]; return min(q)[1:] if q else None
lk={}
for l in n['links']:
    if l['kind'] in('climb','drop'): a,d=cell(l['a'],1),cell(l['b'],1); a and d and lk.setdefault(a,[]).append(d)
W=np.full((nz,nx),-1.); prev={}; s=cell(L['playerSpawn']['pos']); W[s]=9; q=[(-9.,s)]
while q:   # max-min (bottleneck) search over free width = 2·(clearance + 0.27 body radius) − one cell of quantisation is NOT credited
    w,u=heapq.heappop(q); w=-w
    if w<W[u]: continue
    for v,link in [((u[0]+a,u[1]+d),0) for a,d in((0,1),(1,0),(0,-1),(-1,0))]+[(v,1) for v in lk.get(u,[])]:
        if not(0<=v[0]<nz and 0<=v[1]<nx) or H[v]<-900 or (not link and abs(H[v]-H[u])>.36): continue
        k=min(w,9 if link else 2*(C[v]+.27)); 
        if k>W[v]: W[v]=k; prev[v]=u; heapq.heappush(q,(-k,v))
def tight(t):
    m=(9,t); u=t
    while u in prev: m=min(m,(2*(C[u]+.27),u)); u=prev[u]
    i,j=m[1]; return [round(o[0]+(j+.5)*c,1),round(o[1]+(i+.5)*c,1)]
KEY=dict(west_n=(-5.4,0,-34),west_mid=(-5.4,0,-8),west_s=(-5.4,0,34),east_n=(5.4,0,-34),east_mid=(5.4,0,0),east_s=(5.4,0,33),corridor_n=(-14,0,-10),corridor_s=(-13.5,0,8),mound=(0,.6,-28),alcove=(8.6,0,24),booth=(9,0,-3),car_a=(1.7,0,11.5),car_b=(.1,0,-4),track_w=(-1.7,-1.15,20),track_e=(1.7,-1.15,27)); bad=0
for k,p in KEY.items():
    t=cell(p,6); w=-1 if t is None else W[t]; ok=w>=WANT-.01 or (k in('car_a','car_b','booth') and w>.5); bad+=not ok; print(f"{'ok ' if ok else 'BAD'} {k:11s} {w:5.2f} m  tightest at {tight(t) if t else None}")
print('lanes below',WANT,':',bad); sys.exit(bad>0)
