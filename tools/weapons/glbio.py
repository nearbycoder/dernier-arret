"""Minimal GLB reader / FK sampler / writer (numpy only)."""
import json,struct,numpy as np
CT={5120:np.int8,5121:np.uint8,5122:np.int16,5123:np.uint16,5125:np.uint32,5126:np.float32}; NC={'SCALAR':1,'VEC2':2,'VEC3':3,'VEC4':4,'MAT4':16}
SRC=dict(pA='b7c78c533ced40cd986c44594b778ed6',pB='a8cdd6c2e936484aaf67e1786c8320d9',sA='226237e0f49c4f69a9fc5a78df6a236c',mB='e77e2cd81dc048b998fd4652da644eb0',rA='b0b1bae40337449189483f6187cf7af7',rB='62977bb4c53047a185b9f3a0cdf56b87',mA='ea3dad7478624495a5a46f40127b0579')
def srcpath(k): return f'work/src/objaverse/{SRC[k]}/{SRC[k]}.glb'
def trs(t,r,s):
    x,y,z,w=r; R=np.array([[1-2*(y*y+z*z),2*(x*y-z*w),2*(x*z+y*w)],[2*(x*y+z*w),1-2*(x*x+z*z),2*(y*z-x*w)],[2*(x*z-y*w),2*(y*z+x*w),1-2*(x*x+y*y)]]); M=np.eye(4); M[:3,:3]=R*np.asarray(s); M[:3,3]=t; return M
def m2q(R):
    R=np.asarray(R); K=np.array([[R[0,0]-R[1,1]-R[2,2],0,0,0],[R[0,1]+R[1,0],R[1,1]-R[0,0]-R[2,2],0,0],[R[0,2]+R[2,0],R[1,2]+R[2,1],R[2,2]-R[0,0]-R[1,1],0],[R[2,1]-R[1,2],R[0,2]-R[2,0],R[1,0]-R[0,1],R.trace()]])/3
    w,v=np.linalg.eigh(K); q=v[:,-1]; return q if q[3]>=0 else -q
def ortho(M):
    U,_,V=np.linalg.svd(M[:3,:3]); R=U@V; return R
class Glb:
    def __init__(s,f):
        b=open(f,'rb').read(); jl=struct.unpack_from('<I',b,12)[0]; s.j=json.loads(b[20:20+jl]); s.bin=b[20+jl+8:]
        s.nodes=s.j['nodes']; s.parent=[-1]*len(s.nodes); s.names=[n.get('name','') for n in s.nodes]
        for i,n in enumerate(s.nodes):
            for c in n.get('children',[]): s.parent[c]=i
        s.order=[]; 
        def v(i):
            s.order.append(i); [v(c) for c in s.nodes[i].get('children',[])]
        [v(i) for i,p in enumerate(s.parent) if p<0]
        s.an=None
        if s.j.get('animations'):
            a=s.j['animations'][0]; s.an=[(c['target']['node'],c['target']['path'],s.acc(a['samplers'][c['sampler']]['input']).ravel(),s.acc(a['samplers'][c['sampler']]['output'])) for c in a['channels']]
    def acc(s,i):
        a=s.j['accessors'][i]; bv=s.j['bufferViews'][a['bufferView']]; t=CT[a['componentType']]; n=NC[a['type']]; o=bv.get('byteOffset',0)+a.get('byteOffset',0); st=bv.get('byteStride') or n*np.dtype(t).itemsize
        r=np.ndarray((a['count'],n),t,s.bin,o,(st,np.dtype(t).itemsize)).copy(); return r
    def image(s,i):
        bv=s.j['bufferViews'][s.j['images'][i]['bufferView']]; o=bv.get('byteOffset',0); return s.bin[o:o+bv['byteLength']]
    def world(s,t=None):
        T={}
        for i,n in enumerate(s.nodes):
            T[i]=[np.array(n.get('translation',[0,0,0]),float),np.array(n.get('rotation',[0,0,0,1]),float),np.array(n.get('scale',[1,1,1]),float),np.array(n['matrix'],float).reshape(4,4).T if 'matrix' in n else None]
        if t is not None:
            for nd,p,tt,v in s.an:
                k=np.clip(np.searchsorted(tt,t+1e-6)-1,0,len(tt)-1); k2=min(k+1,len(tt)-1); f=0 if k2==k else np.clip((t-tt[k])/(tt[k2]-tt[k]),0,1); a,b=v[k].astype(float),v[k2].astype(float)
                if p=='rotation' and a@b<0: b=-b
                x=a*(1-f)+b*f
                if p=='rotation': x/=np.linalg.norm(x)
                if p in('translation','rotation','scale'): T[nd][{'translation':0,'rotation':1,'scale':2}[p]]=x; T[nd][3]=None
        W=np.zeros((len(s.nodes),4,4))
        for i in s.order:
            L=T[i][3] if T[i][3] is not None else trs(*T[i][:3]); W[i]=L if s.parent[i]<0 else W[s.parent[i]]@L
        return W
