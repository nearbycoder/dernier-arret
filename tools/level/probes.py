"""SH probe volume + reflection probes, ray traced (embree, CPU) against the lightmapped scene. work/venv/bin/python tools/level/probes.py  (~1 min)"""
import numpy as np, pickle, json, struct, os, time, cv2, sys
from concurrent.futures import ThreadPoolExecutor
from lib import *; from layout import *
from embreex.rtcore_scene import EmbreeScene; from embreex.mesh_construction import TriangleMesh; from scipy.spatial.transform import Rotation as Ro
t0=time.time(); OUT=f'{ROOT}/public/assets/level'; d=pickle.load(open(f'{W}/geo_baked.pkl','rb')); lin=lambda c:np.where(c<.04045,c/12.92,((c+.055)/1.055)**2.4)
tex=[]; V0=[];UV=[];U2=[];MK=[];TI=[];NN=[]; mt={}
def material(n,m):
    if n not in mt:
        col=np.array(m.get('color',(1,1,1)),np.float32); im=np.ones((4,4,3),np.float32)
        if m.get('diff'): q=cv2.imread(m['diff']); im=lin(cv2.resize(q,(512,512),interpolation=cv2.INTER_AREA)[...,::-1].astype(np.float32)/255)
        im=cv2.resize(im,(512,512))*col; mt[n]=len(tex); tex.append((im.astype(np.float16),np.array(m.get('emit',(0,0,0)),np.float32)*(1 if n=='sky' else .6)))
    return mt[n]
def add(P,N,uv,u2,M,F,ti): V0.append(P[F].astype(np.float32)); NN.append(N[F[:,0]].astype(np.float32)); UV.append(uv[F].astype(np.float32)); U2.append(u2[F].astype(np.float32) if u2 is not None else np.full((len(F),3,2),-1,np.float32)); MK.append(M[F].mean(1).astype(np.float32)); TI.append(np.full(len(F),ti,np.int16))
for (g,m),r in d['res'].items():
    if g=='hull': continue   # else every probe between the walls and the hull counts as valid and bleeds black onto anything near a wall
    if m=='glass': continue
    add(r['P'],r['N'],r['UV'],r['UV2'],r['M'],r['F'],material(m,MATS[m]))
L=json.load(open(f'{OUT}/level.json')); cache={}
def glbmat(j,bn,mn,uri):
    m=next((x for x in j.get('materials',[]) if x['name']==mn),{}); pb=m.get('pbrMetallicRoughness',{}); c=pb.get('baseColorFactor',[1,1,1,1])[:3]; em=np.array(m.get('emissiveFactor',[0,0,0]),float)*m.get('extensions',{}).get('KHR_materials_emissive_strength',{}).get('emissiveStrength',1.)
    return dict(color=np.array(c)*(.32 if 'baseColorTexture' in pb else 1.),emit=em if em.max()>0 and 'emissiveTexture' not in m else (0,0,0))
for i in L['instances']:
    p=f'{ROOT}/public{i["glb"]}'
    if not os.path.exists(p): continue
    if p not in cache: 
        ms,j,bn=read_glb(p); big=max((np.ptp(q[1],axis=0).max() for q in ms),default=0)>.35; cache[p]=(ms if big else None,j)
    ms,j=cache[p]
    if ms is None: continue
    M=Ro.from_quat(i['rot']).as_matrix(); s=np.broadcast_to(i.get('scale',1),3)
    for mn,P,N,uv,F in ms:
        x=next((x for x in j.get('materials',[]) if x['name']==mn),{})
        if x.get('alphaMode')=='BLEND' or x.get('extras',{}).get('kind')=='glass': continue
        Q=(P*s)@M.T+i['pos']; n=np.zeros_like(P)+[0,1.,0] if N is None else N@M.T; add(Q,n,uv,None,np.zeros((len(P),3)),F,material(p+mn,glbmat(j,None,mn,p)))
V0,NN,UV,U2,MK,TI=map(np.concatenate,(V0,NN,UV,U2,MK,TI)); T=np.stack([a for a,_ in tex]); EM=np.stack([e for _,e in tex]); sc=EmbreeScene(); TriangleMesh(sc,V0); G=norm(np.cross(V0[:,1]-V0[:,0],V0[:,2]-V0[:,0])); G=np.where((G*NN).sum(1,keepdims=True)<0,-G,G)
LMS=[np.load(f'{W}/lm_g{g}.npy') for g in range(4)]; print(f'{len(V0)} tris, scene {time.time()-t0:.1f}s',flush=True); LG=[(l,np.array(l['pos'],np.float32),norm(np.array(l.get('dir',(0,-1,0)),float)).astype(np.float32),np.array(l['color'],np.float32)*l['intensity']*(l['size'][0]*l['size'][1] if l['type']=='rect' else 1)) for l in LIGHTS]
def direct(P,N,sel):
    """E/pi per group"""
    out=np.zeros((4,len(P),3),np.float32)
    for l,lp,ld,lc in LG:
        if not sel(l): continue
        v=lp-P; r=np.linalg.norm(v,axis=1); w=v/np.maximum(r,.05)[:,None]; c=np.clip((w*N).sum(1),0,1); at=c/np.maximum(r,.12)**2
        if l['type']!='point': k=-(w@ld); at=at*(np.clip(k,0,1) if l['type']=='rect' else sstep(np.cos(l['outer']),np.cos(l['inner']),k))
        q=np.where((at*lc.max()>2e-3)&(r<l['range']*1.6))[0]
        if not len(q): continue
        h=sc.run(P[q]+N[q]*.01,w[q].astype(np.float32),query='DISTANCE',dists=r[q]-.12) if False else sc.run((P[q]+N[q]*.01).astype(np.float32),w[q].astype(np.float32),output=1)['tfar']; vis=h>r[q]-.15; out[l['group'],q[vis]]+=(at[q[vis],None]*lc/np.pi)
    return out
SHV=None
def shade(o,dr,hi=False):
    """→ radiance [4,n,3], dist, back"""
    r=sc.run(o.astype(np.float32),dr.astype(np.float32),output=1); p=r['primID']; hit=p>=0; q=np.where(hit)[0]; out=np.zeros((4,len(o),3),np.float32); t=np.where(hit,r['tfar'],1e3); up=(~hit)&(dr[:,1]>.05); k_=(6.6-o[:,1])/np.maximum(dr[:,1],.05); up&=(hole_r(o[:,0]+dr[:,0]*k_,o[:,2]+dr[:,2]*k_)<1.35)|(o[:,1]>6.6); out[0,up]=MATS['sky']['emit']
    if not len(q): return out,t,np.zeros(len(o),bool)
    i=p[q]; u,v=r['u'][q],r['v'][q]; b=np.stack([1-u-v,u,v],-1)[...,None]; uv=(UV[i]*b).sum(1); u2=(U2[i]*b).sum(1); x=((uv[:,0]%1)*512).astype(int)%512; y=((1-uv[:,1]%1)*512).astype(int)%512; alb=T[TI[i],y,x].astype(np.float32); m=MK[i]; alb=alb*(1-m[:,:1]*.85*(1-np.array([.36,.31,.25])))*(1-m[:,1:2]*.45); N=G[i]; back=(N*dr[q]).sum(1)>0; P=(o[q]+dr[q]*t[q,None]).astype(np.float32); D=direct(P,np.where(back[:,None],-N,N).astype(np.float32),lambda l:l['realtime'])
    has=u2[:,0]>=0; S=LMS[0].shape[0]; X=np.clip((u2*S).astype(int),0,S-1)
    for g in range(4):
        E=D[g]; E[has]+=LMS[g][X[has,1],X[has,0]].astype(np.float32)
        if SHV is not None and (~has).any(): E[~has]+=sample(P[~has]+N[~has]*.3,N[~has],g)
        out[g,q]=alb*E
    out[0,q]+=EM[TI[i]]; bk=np.zeros(len(o),bool); bk[q]=back&has; return out,t,bk
OR=np.array([-22.,-.9,-62.5]); SP=np.array([1.,.8,1.]); DM=(36,8,126)
def sample(P,N,g):
    f=(P-OR)/SP; i=np.clip(np.round(f).astype(int),0,np.array(DM)-1); c=SHV[g,i[:,2],i[:,1],i[:,0]]; return np.stack([np.clip(c[:,k*4]+(c[:,k*4+1:k*4+4]*N).sum(1),0,None) for k in range(3)],-1)
def fib(n): i=np.arange(n)+.5; y=1-2*i/n; a=np.pi*(1+5**.5)*i; r=np.sqrt(1-y*y); return np.stack([np.cos(a)*r,y,np.sin(a)*r],-1).astype(np.float32)
Z,Y,X=np.meshgrid(*[np.arange(n) for n in(DM[2],DM[1],DM[0])],indexing='ij'); PP=np.stack([X,Y,Z],-1).reshape(-1,3)*SP+OR; pool=ThreadPoolExecutor(5)
d0=fib(32); r=sc.run(np.repeat(PP,32,0).astype(np.float32),np.tile(d0,(len(PP),1)),output=1); pi_=r['primID'].reshape(-1,32); bk=(pi_>=0)&((G[np.maximum(pi_,0)]*d0).sum(-1)>0)&(U2[np.maximum(pi_,0),0,0]>=0); near=(r['tfar'].reshape(-1,32)<.12).mean(1); valid=(bk.mean(1)<.2)&((pi_>=0).mean(1)>.5)&(near<.3); vi=np.where(valid)[0]; print('valid probes',len(vi),'of',len(PP),flush=True); assert len(vi)<14000,'probes outside the rooms are being counted as valid'
def run(nray,seed):
    D=fib(nray); sh=np.zeros((4,len(PP),12),np.float32)
    def job(ix):
        P=PP[ix].astype(np.float32); n=len(ix); R=Ro.random(n,random_state=seed+int(ix[0])).as_matrix().astype(np.float32); dr=np.einsum('nij,kj->nki',R,D).reshape(-1,3); L_,t,b=shade(np.repeat(P,nray,0),dr); L_=np.minimum(L_,30).reshape(4,n,nray,3); w=dr.reshape(n,nray,3)
        for k in range(3): sh[:,ix,k*4]=L_[...,k].mean(2); sh[:,ix,k*4+1:k*4+4]=2*np.einsum('gnr,nra->gna',L_[...,k],w)/nray
        for l,lp,ld,lc in LG:   # baked-only lights: direct part
            if l['realtime']: continue
            v=lp-P; rr=np.linalg.norm(v,axis=1); w_=v/rr[:,None]; e=1/np.maximum(rr,.3)**2*(np.clip(-(w_@ld),0,1) if l['type']=='rect' else 1); vis=sc.run(P,w_.astype(np.float32),output=1)['tfar']>rr-.15; e=(e*vis)[:,None]*lc/(4*np.pi)
            for k in range(3): sh[l['group'],ix,k*4]+=e[:,k]; sh[l['group'],ix,k*4+1:k*4+4]+=2*e[:,k:k+1]*w_
    list(pool.map(job,np.array_split(vi,max(1,len(vi)//400)))); return sh
def fill(sh):
    a=sh.reshape(4,DM[2],DM[1],DM[0],12).copy(); v=valid.reshape(DM[2],DM[1],DM[0]).astype(np.float32); a*=v[None,...,None]; w=v.copy()
    for it in range(4):
        A_=np.zeros_like(a); W_=np.zeros_like(w)
        for ax in range(3):
            for s in(-1,1):
                m=np.roll(w,s,ax); sl=[slice(None)]*3; sl[ax]=0 if s>0 else -1; m[tuple(sl)]=0; W_+=m; A_+=np.roll(a,s,ax+1)*m[None,...,None]
        n=(w==0)&(W_>0); a[:,n]=A_[:,n]/W_[n][None,:,None]; w[n]=1
    return a
if '--reflonly' in sys.argv: SHV=np.load(f'{W}/sh.npy').astype(np.float32)
else:
    SHV=fill(run(64,0)); print(f'pass 1 {time.time()-t0:.1f}s',flush=True); SHV=fill(run(int(os.environ.get('RAYS',224)),7)); np.save(f'{W}/sh.npy',SHV)
    open(f'{OUT}/probes.bin','wb').write(SHV.astype('<f2').tobytes()+valid.astype('<f2').tobytes()); json.dump(dict(url='/assets/level/probes.bin',origin=OR.tolist(),spacing=SP.tolist(),dims=list(DM),groups=4),open(f'{OUT}/probes.json','w')); print(f'probes {time.time()-t0:.1f}s',flush=True)
RP=[('spawn',(-5.2,1.7,5.),(-7.6,-1.2,-12),(7.6,5.3,18)),('mid_e',(5.2,1.7,-4),(-7.6,-1.2,-14),(7.6,5.3,10)),('mid_n',(-1.,1.4,-15),(-7.6,-1.2,-24),(7.6,5.3,-8)),('collapse',(-.2,1.9,-27.5),(-7.6,-1.2,-38),(7.6,6.8,-20)),('south',(-5.,1.7,22),(-7.6,-1.2,12),(7.6,5.3,38)),('fire',(1.,1.2,33),(-7.6,-1.2,26),(7.6,5.3,38)),('south_e',(5.,1.6,16),(-7.6,-1.2,8),(7.6,5.3,30)),('corr_n',(-14,1.4,7),(-15.5,0,-1),(-12.5,2.7,13.5)),('corr_s',(-14,1.4,-8),(-15.5,0,-15.5),(-12.5,2.7,1)),('pass_n',(-10,1.4,12),(-12.5,0,10.5),(-7.2,2.55,13.5)),('car_a',(1.7,1.3,11.5),(.5,0,4),(2.9,2.3,19)),('alcove',(9.2,1.4,23.5),(7.4,0,20.1),(11,2.65,27)),('booth',(9.1,1.4,-3.6),(7.4,0,-6),(10.5,2.6,-1.05)),('tun_n',(0,.6,-44),(-3.6,-1.2,-63),(3.6,3.9,-38)),('tun_s',(-1.,.8,45),(-3.6,-1.2,38),(3.6,3.9,63))]
S_=128; g=(np.arange(S_)+.5)/S_*2-1; a_,b_=np.meshgrid(g,g); o=np.ones_like(a_); FD=[norm(np.stack(x,-1)) for x in((o,-b_,-a_),(-o,-b_,a_),(a_,o,b_),(a_,-o,-b_),(a_,-b_,o),(-a_,-b_,-o))]
D=np.concatenate([f.reshape(-1,3) for f in FD]).astype(np.float32); rf=[]
def refl(r):
    n,p,lo,hi=r; ss=np.zeros((len(D),3),np.float32)
    for k in range(4): j=norm(D+np.random.default_rng(k).normal(size=D.shape)*.45/S_).astype(np.float32); L_,_,_=shade(np.broadcast_to(np.array(p,np.float32),D.shape).copy(),j); ss+=np.minimum(L_.sum(0),40)/4
    q=np.c_[ss,np.ones(len(ss))].astype('<f2').reshape(6*S_,S_,4); open(f'{OUT}/refl_{n}.bct','wb').write(struct.pack('<4s4I',b'BCT1',5,S_,6*S_,1)+q.tobytes()); return dict(url=f'/assets/level/refl_{n}.bct',pos=list(p),boxMin=list(lo),boxMax=list(hi)),ss.reshape(6,S_,S_,3)
rs=list(pool.map(refl,RP)); json.dump([r for r,_ in rs],open(f'{OUT}/reflections.json','w')); im=np.concatenate([np.concatenate(list(x),1) for _,x in rs],0); cv2.imwrite(f'{W}/refl.jpg',(np.clip(im*1.6/(1+im),0,1)**(1/2.2)*255)[...,::-1]); print(f'reflections {time.time()-t0:.1f}s')
