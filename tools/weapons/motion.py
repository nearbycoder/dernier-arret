"""motion.py key — per-frame part motion relative to base (cm-ish units) to find clip boundaries + events"""
import sys; sys.path.insert(0,'tools/weapons')
from glbio import *
for k in sys.argv[1:]:
    g=Glb(srcpath(k)); ix={n:i for i,n in enumerate(g.names)}; dur=max(a[2][-1] for a in g.an); N=int(round(dur*30))
    base=ix['base']; parts=[n for n in ('slide','clip','mag','bullet','bullet2','bullet_1','bolt','pump','slug','lid','slidecatch','release','trigger','handle') if n in ix]
    lw=[i for i,n in enumerate(g.names) if n.startswith('L_wrist')][0]; rw=[i for i,n in enumerate(g.names) if n.startswith('R_wrist')][0]
    W=[g.world(f/30) for f in range(N+1)]; B=[np.linalg.inv(w[base])for w in W]; s=np.linalg.norm(W[0][base][:3,0])
    print('==',k,'N',N,'scale',s,'parents',{p:g.names[g.parent[ix[p]]] for p in parts})
    P={p:np.array([(b@w[ix[p]])[:3,3] for b,w in zip(B,W)]) for p in parts}; L=np.array([(b@w[lw])[:3,3] for b,w in zip(B,W)]); R=np.array([(b@w[rw])[:3,3] for b,w in zip(B,W)]); BP=np.array([w[base][:3,3] for w in W])
    F=np.array([w[base][:3,:3]/s for w in W])
    print('frame | '+' '.join(f'{p[:6]:>6}' for p in parts)+' |  Lwr   Rwr | basepos | baseRotDeg')
    for f in range(0,N+1):
        q=np.degrees(np.arccos(np.clip((np.trace(F[f]@F[0].T)-1)/2,-1,1)))
        print(f'{f:4d}  | '+' '.join(f'{np.linalg.norm(P[p][f]-P[p][0]):6.1f}' for p in parts)+f' | {np.linalg.norm(L[f]-L[0]):5.1f} {np.linalg.norm(R[f]-R[0]):5.1f} | {np.linalg.norm(BP[f]-BP[0]):5.1f} | {q:5.1f}')
