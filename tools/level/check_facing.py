"""rays from every walkable place: which first hits are BACK faces (culled in the engine = see-through)? usage: check_facing.py [geo.pkl|geo_baked.pkl]"""
import sys,os,pickle,numpy as np; sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from embreex.rtcore_scene import EmbreeScene; from embreex.mesh_construction import TriangleMesh; import json; from layout import MATS
g=pickle.load(open('work/level/'+(sys.argv[1] if len(sys.argv)>1 else 'geo.pkl'),'rb')); R=g['res'] if isinstance(g,dict) and 'res' in g else g; T=[];N=[];K=[];names=[]
for (gr,m),d in R.items():
        if MATS.get(m,{}).get('two'): continue
        t=np.asarray(d['P'])[np.asarray(d['F']).reshape(-1,3)]; T.append(t); n=np.asarray(d['N'])[np.asarray(d['F']).reshape(-1,3)].mean(1); N.append(n); K+= [len(names)]*len(t); names.append((gr,m))
T=np.concatenate(T).astype(np.float32); N=np.concatenate(N); K=np.array(K); fn=np.cross(T[:,1]-T[:,0],T[:,2]-T[:,0]); ar=np.linalg.norm(fn,axis=1); fn/=np.maximum(ar,1e-12)[:,None]
w=(fn*N).sum(1)<-.2; print('winding against vertex normal:',int(w.sum()),{names[k]:int((K[w]==k).sum()) for k in np.unique(K[w])} if w.any() else '')
n=json.load(open('public/assets/level/nav.json')); nx,nz=n['dims']; H=np.frombuffer(open('public/assets/level/nav.bin','rb').read(),'<f4',nx*nz).reshape(nz,nx); iz,ix=np.where(H>-900); rng=np.random.default_rng(1); s=rng.choice(len(iz),1500,replace=False)
O=np.stack([n['origin'][0]+(ix[s]+.5)*.25,H[iz[s],ix[s]]+rng.uniform(.6,1.7,len(s)),n['origin'][1]+(iz[s]+.5)*.25],-1); q=600; O=np.repeat(O,q,0).astype(np.float32); d=rng.normal(size=O.shape); d/=np.linalg.norm(d,axis=1)[:,None]; d=d.astype(np.float32)
from layout import HOLE   # + rays aimed at the ceiling hole and its rings from all over the north hall
m=120000; o2=np.stack([rng.uniform(-6,6,m),rng.uniform(.5,1.7,m),rng.uniform(-36,-14,m)],-1); a=rng.uniform(0,6.28,m); rr=np.sqrt(rng.uniform(0,1,m))*1.35; t2=np.stack([HOLE[0]+np.cos(a)*rr*HOLE[2],rng.uniform(5.3,6.8,m),HOLE[1]+np.sin(a)*rr*HOLE[3]],-1); d2=t2-o2; d2/=np.linalg.norm(d2,axis=1)[:,None]; O=np.r_[O,o2].astype(np.float32); d=np.r_[d,d2].astype(np.float32)
sc=EmbreeScene(); TriangleMesh(sc,T); r=sc.run(O,d,output=1); h=r['primID']>=0; pid=r['primID']; back=h&((fn[np.maximum(pid,0)]*d).sum(1)>.02); print('rays',len(O),'miss',int((~h).sum()),'back-face first hits',int(back.sum()),f'{back.mean()*100:.2f}%')
P=O+d*r['tfar'][:,None]
for k in np.unique(K[pid[back]]):
    m=back&(K[np.maximum(pid,0)]==k); c=P[m]; tot=int((h&(K[np.maximum(pid,0)]==k)).sum())
    if m.sum()>15: print(f'{names[k][0]:9s}{names[k][1]:10s} {int(m.sum()):6d} / {tot:7d}  x {np.percentile(c[:,0],5):.1f}..{np.percentile(c[:,0],95):.1f}  y {np.percentile(c[:,1],5):.1f}..{np.percentile(c[:,1],95):.1f}  z {np.percentile(c[:,2],5):.1f}..{np.percentile(c[:,2],95):.1f}')
if (~h).any(): m=P[~h]; print('misses from', np.round(np.percentile(O[~h],[5,50,95],axis=0),1).tolist())
# what the engine sees: culled faces are transparent → follow each such ray to its first FRONT face; LEAK = it ends in the sky or nowhere
i=np.where(back)[0]; o=P[i]+d[i]*.002; dd=d[i]; src=K[pid[i]]; end=np.full(len(i),-2); act=np.arange(len(i))
for _ in range(12):
    if not len(act): break
    r2=sc.run(o[act].astype(np.float32),dd[act],output=1); q=r2['primID']; miss=q<0; bk=~miss&((fn[np.maximum(q,0)]*dd[act]).sum(1)>.02); end[act[miss]]=-1; f=act[~miss&~bk]; end[f]=K[q[~miss&~bk]]; o[act]+=dd[act]*(r2['tfar'][:,None]+.002)*(~miss)[:,None]; act=act[bk]
sk=[k for k,nm in enumerate(names) if nm[1] in('sky','skydim') or nm[0]=='street']; lk=(end==-1)|np.isin(end,sk); real=lk&(np.array([names[k][0]!='street' for k in src]))
print('LEAKS (see-through to sky/nothing):',int(real.sum()),f'of {len(O)} rays')
for k in np.unique(src[real]): c=P[i[real&(src==k)]]; e=O[i[real&(src==k)]]; print('  ',names[k],len(c),'at',np.round(np.median(c,0),1).tolist(),'seen from',np.round(np.median(e,0),1).tolist())
# rays that end in nothing/sky although they do not leave through the collapse opening = hairline gaps the hull failed to cover
e2=np.where(~h)[0]; t=(6.6-O[e2,1])/np.where(np.abs(d[e2,1])<1e-6,1e-6,d[e2,1]); q=O[e2]+d[e2]*t[:,None]; thr=(t>0)&(q[:,0]>-6)&(q[:,0]<6.5)&(q[:,2]>-34.5)&(q[:,2]<-21.5); print('GAPS to nothing outside the collapse:',int((~thr).sum()))
