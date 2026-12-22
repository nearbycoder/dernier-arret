"""Merge everything that exists right now → public/assets/level/level.json (+ packed statics/instances, collision, nav). Re-run any time:
   work/venv/bin/python tools/level/assemble.py            (~15 s; packs only changed GLBs)"""
import json,glob,os,shutil,subprocess,sys,time,hashlib,struct; import numpy as np
from concurrent.futures import ThreadPoolExecutor
from lib import *; from layout import *; from mound import mound; import collide
t0=time.time(); OUT=f'{ROOT}/public/assets/level'; os.makedirs(OUT,exist_ok=True); PY=f'{ROOT}/work/venv/bin/python'; os.chdir(ROOT); J=lambda p,d:json.load(open(p)) if os.path.exists(p) else d
# statics must match the baked lightmap UVs → bake.py snapshots build output into glb_baked
SD='glb' if '--unbaked' in sys.argv or not os.path.isdir(f'{W}/glb_baked') else 'glb_baked'; srcs=sorted(glob.glob(f'{W}/{SD}/*.glb')); inst=sorted(glob.glob(f'{W}/glb_inst/*.glb'))
def pk(f):
    o=f'{OUT}/{os.path.basename(f)}'
    if os.path.exists(o) and os.path.getmtime(o)>os.path.getmtime(f): return ''
    r=subprocess.run([PY,'-I','tools/pack.py',f,o,'--max','2048'],capture_output=True,text=True); return r.stdout.strip().split('/')[-1] or r.stderr[-400:]
AL=sorted(srcs+inst,key=lambda f:-('hall1C' in f)*3-('collapse' in f)*2-('booth.' in f)); [print(' ',r) for r in map(pk,AL[:3]) if r]  # these hold nearly every texture → avoids duplicate encodes
with ThreadPoolExecutor(3) as ex: [print(' ',r) for r in ex.map(pk,AL[3:]) if r]
keep={os.path.basename(f) for f in srcs+inst}|{'collision.glb'}
for f in glob.glob(f'{OUT}/*.glb'):
    if os.path.basename(f) not in keep: print('stale',f); os.remove(f)
name=lambda f:os.path.basename(f)[:-4]; statics=[dict(glb=f'/assets/level/{name(f)}.glb',page=0) for f in srcs]
instances=[]; I=[0,0,0,1]; qy=lambda a:[0,float(np.sin(a/2)),0,float(np.cos(a/2))]
CARS=[('car_a',(1.7,0,11.5),I),('car_b',(.1,0.,-4.2),None)]
def carb_R(): return rotY(np.radians(25.2))@rotZ(np.radians(-3.5))
C=collide.base(lambda X,Z:mound(X,Z,False)); 
def addglb(path,R,t,s=1.):
    ms,_,_=read_glb(path)
    for mn,P,N,uv,F in ms: m=mn.split('.')[0]; C.tri(m if m in('concrete','tile','metal','glass','wood','water','dirt','flesh','cloth','plastic') else 'metal',(P*s)@R.T+t,F)
train=J(f'{ROOT}/work/train/placement.json',{})
for n,p,q in CARS:
    R=np.eye(3) if q else carb_R()
    if n in train: from scipy.spatial.transform import Rotation; p=train[n]['pos']; R=Rotation.from_quat(train[n]['rot']).as_matrix()
    if os.path.exists(f'public/assets/train/{n}.glb'): instances.append(dict(glb=f'/assets/train/{n}.glb',pos=list(map(float,p)),rot=quat(R),scale=1,castShadow=True,surface='metal',name=n))
    cp=f'public/assets/train/{n}_collision.glb'
    if os.path.exists(cp): addglb(cp,R,np.array(p,float))
    else:  # placeholder car: floor, roof, sides with door gaps
        def b(c,s): C.box('metal',R@np.array(c,float)+p,s,R)
        b((0,-.5,0),(2.4,1.,15)); b((0,2.35,0),(2.4,.2,15))
        for sx in(-1,1):
            z=-7.5
            for d in(-6,-2,2,6): b((sx*1.17,1.1,(z+d-.65)/2),(.06,2.4,d-.65-z)); z=d+.65
            b((sx*1.17,1.1,(z+7.5)/2),(.06,2.4,7.5-z))
        if n=='car_a': [b((0,1.1,s*7.47),(2.4,2.4,.06)) for s in(-1,1)]
dr=J(f'{W}/dress.json',dict(instances=[],boxes=[])); instances+=dr['instances']; [C.box(b.get('surface','concrete'),b['c'],b['s'],rotY(b.get('yaw',0))) for b in dr['boxes']]
for zc,n,e in SEATS: C.box('tile',((1 if e else -1)*(float(vx(.2))-.26),.24,zc),(.56,.5,n*.62+.15)); C.box('plastic',((1 if e else -1)*(float(vx(.2))-.12),.68,zc),(.2,.45,n*.62+.05))
# props layout: {instances:[LevelInstance], collision:[{pos|c,size|s,yaw|rot,surface}], pickups?, emitters?, lights?}
pl=J(f'{ROOT}/work/props/layout.json',{}); pl=dict(instances=pl) if isinstance(pl,list) else pl; ni=0
from scipy.spatial.transform import Rotation as Ro
def huge(url,sc=1.):
    """wrong-unit guard: a prop taller/wider than 6 m would wall off the station; skip it and its collider, loudly"""
    b=open(f'public{url}','rb').read(); j=json.loads(b[20:20+int.from_bytes(b[12:16],'little')]); A=[j['accessors'][p['attributes']['POSITION']] for m in j['meshes'] for p in m['primitives']]
    return all('scale' not in n and 'matrix' not in n for n in j['nodes']) and max(np.max([a['max'] for a in A],0)-np.min([a['min'] for a in A],0))*np.max(sc)>6
HG={u for u in {i['glb'] for i in pl.get('instances',[])} if os.path.exists(f'public{u}') and huge(u)}
if HG: print('  !! WRONG SCALE, skipped with collider:',*HG); pl['instances']=[i for i in pl['instances'] if i['glb'] not in HG]; pl['collision']=[b for b in pl.get('collision',[]) if max(b.get('size',b.get('s')))<=6]
for i in pl.get('instances',[]):
    if os.path.exists(f'public{i["glb"]}'): instances.append(i); ni+=1
    else: print('  missing prop',i['glb'])
for b in pl.get('collision',pl.get('boxes',[])):
    q=b.get('rot',b.get('quat')); R=rotY(b.get('yaw',0.)) if q is None or np.isscalar(q) else Ro.from_quat(q).as_matrix(); C.box(b.get('surface','wood'),b.get('pos',b.get('c',b.get('center'))),b.get('size',b.get('s')),R)
decals=J(f'{ROOT}/work/art2d/placements.json',[]); decals=decals.get('decals',[]) if isinstance(decals,dict) else decals
# collision.glb
mats={k:dict(color=(.5,.5,.5),surface=k) for k in C.t}; T={k:np.concatenate(v) for k,v in C.t.items()}; ms={}
for k,v in T.items():
    ar=np.linalg.norm(np.cross(v[:,1]-v[:,0],v[:,2]-v[:,0]),axis=1); v=v[ar>1e-7]; T[k]=v; P=v.reshape(-1,3); up,ix=np.unique(np.round(P,4),axis=0,return_inverse=True); n=norm(np.cross(v[:,1]-v[:,0],v[:,2]-v[:,0])); ms[k]=dict(P=up,N=np.tile([0,1.,0],(len(up),1)),UV=up[:,[0,2]],F=ix.reshape(-1,3),M=np.zeros((len(up),3)))
write_glb(f'{OUT}/collision.glb',[('collision',ms)],mats); tris=np.concatenate(list(T.values())); print(f'  collision {len(tris)} tris'); G,links,(x0_,z0_,cell_),reg=collide.nav(tris,OUT)
lm=[]
if SD!='glb':   # lightmaps ship here, together with the statics they were baked for; a chunk whose UV2 differs from the baked one is an error, not a warning
    FP=J(f'{W}/lm_baked/uv2.json',None); lm=J(f'{W}/lm_baked/lightmaps.json',[]); bad=[os.path.basename(f) for f in srcs if FP is not None and FP.get(os.path.basename(f))!=uv2_print(f)]
    if FP is None or bad: sys.exit(f'STALE LIGHTMAPS: re-run bake.py ({bad})')
    for g in range(4):
        a,b_=f'{W}/lm_baked/lm_g{g}.bct',f'{OUT}/lm_g{g}.bct'
        if not os.path.exists(b_) or os.path.getmtime(a)>os.path.getmtime(b_): shutil.copyfile(a,b_+'.tmp'); os.replace(b_+'.tmp',b_)
pr=J(f'{OUT}/probes.json',None); rf=J(f'{OUT}/reflections.json',[])
if pr is None:
    dims=[4,2,8]; a=np.zeros((4,8,2,4,12),'<f2'); 
    for g,c in enumerate([(.10,.115,.12),(.02,.025,.02),(.012,.001,.0),(.03,.012,.003)]): a[g,...,0],a[g,...,4],a[g,...,8]=c
    open(f'{OUT}/probes.bin','wb').write(a.tobytes()+np.ones((8,2,4),'<f2').tobytes()); pr=dict(url='/assets/level/probes.bin',origin=[-22,-1,-63],spacing=[12,6,18],dims=dims,groups=4)
em=lambda n,p,**k:dict(name=n,pos=list(p),**k)
EM=[em('rain_shaft',(.2,5.2,-28),dir=[-.1,-1,-.05],scale=2.4),em('fire_oil',(.4,-.2,40.4),scale=2.2),em('embers',(.4,.8,40.),scale=2.),em('smoke_column',(.4,1.6,40.4),scale=2.),em('fire_small',(5.7,.15,31.2),scale=.9),em('embers',(5.7,.5,31.2),scale=.7),em('dust_motes',(-3,2,6),scale=6),em('dust_motes',(3,2,-12),scale=6),em('dust_motes',(0,2,24),scale=6),em('dust_motes',(-14,1.5,0),scale=4),em('sparks_broken',(4.55,2.7,14.8),dir=[0,-1,0],scale=.6),em('sparks_broken',(4.75,3.3,-9.0),dir=[0,-1,0],scale=.4),em('steam',(-3.1,-.9,16.),dir=[.2,1,0],scale=1.),em('flies',(9.5,1.,24.),scale=1.),em('paper_drift',(-5,1,-20),scale=2.)]+[em('drip',(x,4.6,z)) for x,z in((-3.6,-20),(-1,-12),(2.5,-6.5),(-5.2,-2),(4.8,-15),(-14.2,-4),(1,3),(-3,33))]+dr.get('emitters',[])+pl.get('emitters',[])
sp=lambda i,p,yaw,k,z:dict(id=i,pos=[float(v) for v in p],yaw=float(yaw),kind=k,zone=z); pi=np.pi
SP=[sp('tun_n1',(-1.4,BED+.05,-47),pi,'tunnel','north'),sp('tun_n2',(1.6,BED+.05,-49),pi,'tunnel','north'),sp('tun_n3',(.2,BED+.05,-53),pi,'tunnel','north'),sp('tun_s1',(-1.3,BED+.05,47),0,'tunnel','south'),sp('tun_s2',(1.7,BED+.05,49),0,'tunnel','south'),sp('tun_s3',(.4,BED+.05,53),0,'tunnel','south'),
 sp('cor_n',(-14,0,12.6),0,'corridor','corridor'),sp('cor_s',(-14,0,-14.8),pi,'corridor','corridor'),sp('grille',(-20.2,2.4,0),-pi/2,'window','corridor'),sp('estair',(12.2,1.36,-18),pi/2,'window','east'),sp('booth',(9.8,0,-5.2),pi/2,'window','east'),
 sp('hole1',(-.4,5.6,-27.4),pi,'floor','collapse'),sp('hole2',(1.2,5.6,-29),pi,'floor','collapse'),sp('under_b1',(-1.9,BED+.05,-2.2),pi/2,'train','mid'),sp('under_b2',(2.2,BED+.05,-8.6),-pi/2,'train','mid')]+[sp(f'climb_{s}{i}',(x,BED+.05,z),yw,'climb','trench') for s,x,yw in(('w',-3.0,pi/2),('e',3.0,-pi/2)) for i,z in enumerate((-20.,-14.,-1.,6.,16.,22.,28.,35.)) if not(s=='e' and 3<z<20)]
pk_=lambda p,yaw,k:dict(pos=list(p),yaw=yaw,kind=k); PU0=[pk_((9.3,1.1,-4.8),.4,'shotgun'),pk_((-13.,.9,-2.5),0,'smg'),pk_((10.2,.9,25.8),1.,'rifle'),pk_((-6.8,.5,20.),0,'ammo'),pk_((6.6,.5,-22.),0,'ammo'),pk_((10.4,.9,21.2),0,'medkit'),pk_((-14.8,.4,12.6),0,'grenade')]
PU=pl.get('pickups') or []; PU=PU+[q for q in PU0 if q['kind'] not in {p['kind'] for p in PU}]   # props' pickups replace mine of the same kind
from scipy.ndimage import distance_transform_edt as _edt; _cl=_edt(np.pad(G>-900,1))[1:-1,1:-1]*cell_   # standing room
def reach(q,rad=1.05,need=4):
    """≥ need connected walkable cells within arm's reach; otherwise slide the item up to 0.3 m along its surface towards them, else put it on the nearest free floor"""
    p0=q['pos']; x,y,z=p0; iz,ix=np.where((_cl>.3)&(reg==reg[int((6-z0_)/cell_),int((-5.4-x0_)/cell_)])); cx,cz=x0_+(ix+.5)*cell_,z0_+(iz+.5)*cell_; h=G[iz,ix]; m=(y-h<1.35)&(y-h>-.3)
    cnt=lambda x,z:int((m&(np.hypot(cx-x,cz-z)<rad)).sum())
    if cnt(x,z)>=need: return
    near=np.argsort(np.where(m,np.hypot(cx-x,cz-z),99))[:6]; d=np.array([cx[near].mean()-x,cz[near].mean()-z]); d/=max(np.linalg.norm(d),1e-6)
    for t in(.1,.15,.2,.25,.3):
        if m.any() and cnt(x+d[0]*t,z+d[1]*t)>=need: q['pos']=[float(x+d[0]*t),y,float(z+d[1]*t)]; print('  pickup slid',q['kind'],p0,'→',[round(v,2) for v in q['pos']]); return
    c_=np.array([np.hypot(cx-x,cz-z)[k] if (np.hypot(cx-cx[k],cz-cz[k])<.6).sum()>=6 else 99 for k in np.argsort(np.hypot(cx-x,cz-z))[:60]]); k=np.argsort(np.hypot(cx-x,cz-z))[:60][int(np.argmin(c_))]; q['pos']=[float(cx[k]),float(h[k])+.35,float(cz[k])]; print('  pickup moved',q['kind'],p0,'→',[round(v,2) for v in q['pos']])
[reach(q) for q in PU]
L=dict(name='CROIX-NOIRE',sky=list(MATS['sky']['emit']),statics=statics,lightmaps=lm,instances=instances,lights=[{k:v for k,v in l.items() if v is not None} for l in LIGHTS]+[],decals=decals+pl.get('decals',[])+dr.get('decals',[]),emitters=EM,probes=pr,reflections=rf,water=[dict(y=WATER,min=[-3.42,-63.],max=[3.42,-2.])],fog=dict(density=.022,color=[.50,.56,.60],heightFalloff=.22,baseY=-1.1),collision='/assets/level/collision.glb',nav='/assets/level/nav.json',spawns=SP,playerSpawn=dict(pos=[-5.4,0,6],yaw=-.55),pickups=PU,shots=[dict(s,fov=s['fov']*np.pi/180) if False else s for s in SHOTS])
json.dump(L,open(f'{OUT}/level.json.tmp','w'),indent=0,default=float); os.replace(f'{OUT}/level.json.tmp',f'{OUT}/level.json')
print(f"level.json: {len(statics)} statics, {len(instances)} instances ({ni} props), {len(decals)} decals, {len(L['lights'])} lights, {len(lm)} lightmaps, {time.time()-t0:.1f}s")
