import ctypes as C, numpy as np, os
_r=os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
_l=C.CDLL(_r+'/work/zombies/cache/fast.dylib'); _p=lambda a:a.ctypes.data_as(C.c_void_p); f32=np.float32
def raster(P,Z,w,h,tol=0.,zb=None):
    P=np.ascontiguousarray(P,f32); Z=np.ascontiguousarray(Z,f32); id=np.full((h,w),-1,np.int32); ba=np.zeros((h,w,2),f32); zb=np.full((h,w),-1e9,f32) if zb is None else zb; _l.raster(_p(P),_p(Z),len(P),w,h,_p(id),_p(ba),_p(zb),C.c_float(tol)); return id,ba,zb
from concurrent.futures import ThreadPoolExecutor as _TP
_ex=_TP(2)
def _par(f,P,o):
    n=len(P)
    if n<20000: f(P,o); return
    b=np.linspace(0,n,9).astype(int); list(_ex.map(lambda i:f(P[b[i]:b[i+1]],o[b[i]:b[i+1]]),range(8)))
def fbm(P,f,oct=4,gain=.5,seed=0,ridged=False): P=np.ascontiguousarray(P,f32); s=P.shape[:-1]; P=P.reshape(-1,3); o=np.empty(len(P),f32); _par(lambda a,b:_l.fbm(_p(a),len(a),C.c_float(f),oct,C.c_float(gain),C.c_uint32(seed*101+7),int(ridged),_p(b)),P,o); return o.reshape(s)
def worley(P,f,seed=0): P=np.ascontiguousarray(P,f32); s=P.shape[:-1]; P=P.reshape(-1,3); o=np.empty((len(P),3),f32); _par(lambda a,b:_l.worley(_p(a),len(a),C.c_float(f),C.c_uint32(seed*77+3),_p(b)),P,o); return o.reshape(s+(3,))
def dilate(I,m,it=8): I=np.ascontiguousarray(I,f32).copy(); m=np.ascontiguousarray(m,np.uint8).copy(); h,w=I.shape[:2]; c=1 if I.ndim==2 else I.shape[2]; _l.dilate(_p(I),_p(m),w,h,c,it); return I,m
