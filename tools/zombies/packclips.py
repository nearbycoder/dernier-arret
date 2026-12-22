"""packclips.py — work/zombies/clips/*.npz → public/assets/zombies/clips.glb + clips.json (with sanity checks)"""
import sys; sys.path.insert(0,__file__.rsplit('/',1)[0])
from clips import *
from zcore import Glb
R_=ROOT if 'ROOT' in globals() else W.rsplit('/work/',1)[0]
N=[n for n in CL if os.path.exists(f'{OUT}/{n}.npz')]; print('missing',[n for n in CL if n not in N]); g=Glb(); m={}; bad=[]
for n in N:
    z=np.load(f'{OUT}/{n}.npz'); L,H=z['L'],z['H']; mt=json.loads(str(z['meta'])); q=quats(L)
    if not np.isfinite(q).all() or not np.isfinite(H).all(): bad.append((n,'nan')); continue
    P=fk(l2g(L),H); v=np.abs(np.diff(P,axis=0)).max((1,2))*30; low=P[:,1:,1].min(); el=[float(np.degrees(Ro.from_matrix(L[:,JI[k]]).magnitude()).max()) for k in('l_leg','r_leg','l_forearm','r_forearm')]
    if mt['loop']: d=np.abs(P[0]-P[-1]).max(); 
    else: d=0
    if v.max()>14 or low<-.06 or d>.002 or max(el)>165: bad.append((n,f'vmax {v.max():.1f} low {low:.3f} loopgap {d:.3f} flex {max(el):.0f}'))
    # foot slide during contacts (world)
    sl=[]
    for s_,q_ in(('l','l_toe'),('r','r_toe')):
        for a,b in mt['contacts'].get(s_,[]):
            a,b=int(a*30+.5)+1,int(b*30+.5)-2
            if b-a>2: x=P[a:b,JI[q_]]+np.arange(b-a)[:,None]*[0,0,mt['speed']/30]; sl.append(np.ptp(x[:,[0,2]],axis=0).max())
    mt['_s']=max(sl) if sl else 0
    if mt['_s']>.05 and mt['loop']: bad.append((n,f"slide {mt['_s']*100:.1f} cm"))
    del mt['_s']; g.anim(n,q,H.astype(f32)); m[n]=mt
print('warnings',*bad,sep='\n  ')
os.makedirs(W+'/build',exist_ok=True); g.save(W+'/build/clips.glb'); o=f'{R_}/public/assets/zombies'
json.dump({'fps':30,'clips':m},open(o+'/clips.json','w'),separators=(',',':'))
import subprocess; print(subprocess.run([sys.executable,'-I',R_+'/tools/pack.py',W+'/build/clips.glb',o+'/clips.glb'],capture_output=True,text=True)); print(os.path.getsize(o+'/clips.glb')/1e6,'MB',len(m),'clips')
