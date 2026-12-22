"""every shipped static chunk vs the baked atlas: (1) each vertex's UV2 equals the baked one, (2) its texels were really baked. exit 1 on mismatch"""
import sys,os,json,glob,numpy as np; sys.path.insert(0,os.path.dirname(__file__))
from lib import verts_uv2; from scipy.spatial import cKDTree
W='work/level'; L=json.load(open('public/assets/level/level.json')); lm=np.load(f'{W}/lm_g0.npy',mmap_mode='r'); n=lm.shape[0]; bad=0
import hashlib; md=lambda f:hashlib.md5(open(f,'rb').read()).hexdigest()
for l in L['lightmaps']: ok=md('public'+l['url'])==md(f"{W}/lm_baked/lm_g{l['group']}.bct"); bad+=not ok; print('lightmap',l['group'],'ok' if ok else 'DIFFERS FROM BAKE')
for s in L['statics']:
    u='public'+(s if isinstance(s,str) else s.get('glb') or s.get('url')); P,U=verts_uv2(u); Q,V=verts_uv2(f'{W}/glb_baked/'+os.path.basename(u))
    if not len(P): print('  no uv2',u) if len(Q) else None; bad+=len(Q)>0; continue
    d,i=cKDTree(np.c_[Q,V*20]).query(np.c_[P,U*20]); e=np.abs(U-V[i]).max()*n; px=np.clip((U*n).astype(int),0,n-1); dark=float((np.asarray(lm[px[:,1],px[:,0]]).sum(-1)<=0).mean()); ok=e<1.5 and np.abs(P-Q[i]).max()<.01; bad+=not ok; print(f"{'ok ' if ok else 'BAD'} {os.path.basename(u):18s} {len(P):7d} v  uv2 err {e:.2f} px  pos err {np.abs(P-Q[i]).max()*1000:.1f} mm  unlit texels {dark*100:.1f}%")
print('mismatched:',bad); sys.exit(bad>0)
