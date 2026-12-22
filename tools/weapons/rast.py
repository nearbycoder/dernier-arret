"""CPU rasteriser bindings: UV-space attribute baking + quick look renders (no GPU, no Blender)."""
import os,subprocess,ctypes,numpy as np
_d=os.path.dirname(os.path.abspath(__file__)); _o='work/weapons/bin/rast.dylib'
if not os.path.exists(_o) or os.path.getmtime(_o)<os.path.getmtime(_d+'/rast.c'): os.makedirs(os.path.dirname(_o),exist_ok=True); subprocess.check_call(['clang','-O3','-shared','-o',_o,_d+'/rast.c'])
_l=ctypes.CDLL(os.path.abspath(_o)); _p=lambda a:a.ctypes.data_as(ctypes.c_void_p)
def rast(X,F,W,H,persp=False):
    X=np.ascontiguousarray(X,np.float32); F=np.ascontiguousarray(F,np.int32); id=np.empty((H,W),np.int32); u=np.zeros((H,W),np.float32); v=np.zeros((H,W),np.float32); z=np.empty((H,W),np.float32); _l.rast(_p(X),_p(F),len(F),W,H,_p(id),_p(u),_p(v),_p(z),int(persp)); return id,u,v,z
def interp(A,F,id,u,v):
    """vertex attribute A (n,k) → (H,W,k) (0 where empty)"""
    m=id>=0; f=F[id[m]]; uu=u[m][:,None]; vv=v[m][:,None]; o=np.zeros(id.shape+(A.shape[1],),np.float32); o[m]=A[f[:,0]]*(1-uu-vv)+A[f[:,1]]*uu+A[f[:,2]]*vv; return o
def bil(T,uv):
    """bilinear wrap sample; uv in 0..1 with v down (glTF)"""
    h,w=T.shape[:2]; x=uv[...,0]*w-.5; y=uv[...,1]*h-.5; x0=np.floor(x).astype(int); y0=np.floor(y).astype(int); fx=(x-x0)[...,None]; fy=(y-y0)[...,None]; g=lambda a,b:T[np.mod(b,h),np.mod(a,w)]; return (g(x0,y0)*(1-fx)+g(x0+1,y0)*fx)*(1-fy)+(g(x0,y0+1)*(1-fx)+g(x0+1,y0+1)*fx)*fy
def tangents(P,N,uv,F):
    e1=P[F[:,1]]-P[F[:,0]]; e2=P[F[:,2]]-P[F[:,0]]; d1=uv[F[:,1]]-uv[F[:,0]]; d2=uv[F[:,2]]-uv[F[:,0]]; r=d1[:,0]*d2[:,1]-d2[:,0]*d1[:,1]; r=np.where(np.abs(r)<1e-14,1e-14,r)[:,None]; t=(e1*d2[:,1:]-e2*d1[:,1:])/r; b=(e2*d1[:,:1]-e1*d2[:,:1])/r
    T=np.zeros_like(P); B=np.zeros_like(P); ar=np.linalg.norm(np.cross(e1,e2),axis=1)[:,None]; t*=ar/np.maximum(1e-12,np.linalg.norm(t,axis=1,keepdims=True)); b*=ar/np.maximum(1e-12,np.linalg.norm(b,axis=1,keepdims=True))
    for k in range(3): np.add.at(T,F[:,k],t); np.add.at(B,F[:,k],b)
    T-=N*(T*N).sum(1,keepdims=True); T/=np.maximum(1e-9,np.linalg.norm(T,axis=1,keepdims=True)); w=-np.sign((np.cross(N,T)*B).sum(1)); w[w==0]=1; return np.c_[T,w]  # B points to image-up: normal maps are OpenGL (green up)
def look(eye,at,up=(0,1,0)):
    f=np.subtract(at,eye).astype(float); f/=np.linalg.norm(f); r=np.cross(f,up); r/=np.linalg.norm(r); return np.stack([r,np.cross(r,f),f])
def view(P,N,F,eye,at,W=640,H=480,fov=35,up=(0,0,1),uv=None,tex=None,ss=2,lights=None,base=(.34,.33,.31),rough=.5,exposure=1.):
    """GGX look render. tex = dict(alb,mr,nrm) float arrays 0..1 (alb sRGB)"""
    W2,H2=W*ss,H*ss; R=look(eye,at,up); C=(P-np.array(eye))@R.T; s=H2/2/np.tan(np.radians(fov)/2); X=np.c_[C[:,0]/np.maximum(C[:,2],1e-4)*s+W2/2,-C[:,1]/np.maximum(C[:,2],1e-4)*s+H2/2,C[:,2]]; id,u,v,z=rast(X,F,W2,H2,True); m=id>=0
    pw=interp(P,F,id,u,v)[m]; n=interp(N,F,id,u,v)[m]; n/=np.maximum(1e-9,np.linalg.norm(n,axis=1,keepdims=True)); V=np.array(eye)-pw; V/=np.linalg.norm(V,axis=1,keepdims=True); ng=np.where((n*V).sum(1,keepdims=True)<0,-n,n) ; alb=np.tile(np.array(base,float),(len(n),1)); ro=np.full(len(n),rough); me=np.zeros(len(n)); ao=np.ones(len(n)); n=ng
    if tex is not None:
        q=interp(uv,F,id,u,v)[m]; alb=bil(tex['alb'],q)[:,:3]**2.2; a=bil(tex['mr'],q); ao,ro,me=a[:,0],a[:,1],a[:,2]; t=bil(tex['nrm'],q)[:,:3]*2-1; TT=interp(tangents(P,N,uv,F),F,id,u,v)[m]; T=TT[:,:3]-n*(TT[:,:3]*n).sum(1,keepdims=True); T/=np.maximum(1e-9,np.linalg.norm(T,axis=1,keepdims=True)); B=np.cross(n,T)*np.sign(TT[:,3:]); n=T*t[:,:1]+B*t[:,1:2]+n*t[:,2:3]; n/=np.linalg.norm(n,axis=1,keepdims=True)
    col=alb*(1-me[:,None])*ao[:,None]*(.10+.07*n[:,2:3])*np.array([.8,.9,1.1]); f0=.04*(1-me[:,None])+alb*me[:,None]
    for d,e in (lights or [((.5,.35,.8),2.4),((-.8,.3,-.2),.5),((.1,-.9,.15),.7),((.3,.2,-.9),1.6)]):
        L=np.array(d,float); L/=np.linalg.norm(L); hh=V+L; hh/=np.linalg.norm(hh,axis=1,keepdims=True); nl=np.clip(n@L,0,1); nh=np.clip((n*hh).sum(1),0,1); nv=np.clip((n*V).sum(1),1e-3,1); a2=np.maximum(ro,.06)**4; D=a2/(np.pi*(nh*nh*(a2-1)+1)**2); k=(ro+1)**2/8; G=1/((nl*(1-k)+k)*(nv*(1-k)+k))/4; Fr=f0+(1-f0)*(1-np.clip((V*hh).sum(1),0,1))[:,None]**5; col+=(alb*(1-me[:,None])/np.pi+Fr*(D*G)[:,None])*nl[:,None]*e*np.pi*.8
    im=np.full((H2,W2,3),.045); c=col*exposure; c=c*(2.51*c+.03)/(c*(2.43*c+.59)+.14); im[m]=np.clip(c,0,1)**(1/2.2); return (im.reshape(H,ss,W,ss,3).mean((1,3))*255).astype(np.uint8)
