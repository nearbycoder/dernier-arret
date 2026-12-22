"""clay.py out.png [mesh.npz] [--tex] [--right] — look render of one arm in bind pose (back, palm, thumb side, pinky side, 2 close-ups). CPU, ~3 s."""
import sys,os; sys.path.insert(0,os.path.dirname(__file__)); import numpy as np
from glbio import *; import build; from rast import *; from PIL import Image
def frame(src):
    b=src.bind; w,md,pk,ix=[b[f'L_{k}'][:3,3] for k in('wrist','middle2','pink1','point1')]; ax=md-w; ax/=np.linalg.norm(ax); side=ix-pk; side=side-ax*(side@ax); side/=np.linalg.norm(side); up=np.cross(ax,side); return w,np.stack([ax,side,up])
def leftarm(m,src):
    F=m['I'].reshape(-1,3); left=(np.array([n[0]=='L' for n in build.JN])[m['J']]*m['W']).sum(1)>.5; F=F[left[F].all(1)]; u,inv=np.unique(F,return_inverse=True); return u,inv.reshape(-1,3)
def load(f,src):
    if f: z=np.load(f); return {k:z[k] for k in z.files}
    m=build.load_arms(src,True)[0]; m['W']=m['Wt']; return m
def sheet(m,src,out,tex=None,W=640,H=480,exposure=1.):
    u,F=leftarm(m,src); w,B=frame(src); P=(m['P'][u]-w)@B.T*.085; N=m['N'][u]@B.T; uv=m['uv'][u]; V=[((-.4,0,6),(-.4,0,0)),((-.4,0,-6),(-.4,0,0)),((-.2,6,1.),(-.4,0,0)),((-.2,-6,1.),(-.4,0,0)),((2.6,1.7,3.4),(.85,.1,0)),((2.2,1.4,-3.6),(.85,.1,0))]; o=Image.new('RGB',(W*3,H*2))
    for i,(e,a) in enumerate(V): o.paste(Image.fromarray(view(P,N,F,e,a,W,H,35,up=(0,1,0) if i<2 else (0,0,1),uv=uv,tex=tex,exposure=exposure)),((i%3)*W,(i//3)*H))
    o.save(out); return P,F
if __name__=='__main__':
    a=[x for x in sys.argv[1:] if not x.startswith('--')]; src=build.Src('rA'); m=load(a[1] if len(a)>1 else None,src); tex=None
    if '--tex' in sys.argv: tex={k:np.asarray(Image.open(f'work/weapons/up/arms_{k}.png').convert('RGB'),np.float32)/255 for k in('alb','mr','nrm')}
    P,F=sheet(m,src,a[0],tex,exposure=2.5 if tex else 1.); print(len(F),P.min(0),P.max(0))
