"""soft.py in.glb out.png --views face,face34,front,back --light torch|day --res WxH [--clip NAME --times 0,.3] [--jaw deg] — CPU textured PBR preview (flashlight + shadow map + cheap SSS); no GPU"""
import sys; sys.path.insert(0,__file__.rsplit('/',1)[0])
import numpy as np, json, struct, io, argparse, ctypes as Ct, cv2, os
from PIL import Image, ImageDraw
import fast; cv2.setNumThreads(2); f32=np.float32; _p=lambda a:a.ctypes.data_as(Ct.c_void_p); nrm=lambda a:a/np.maximum(np.linalg.norm(a,axis=-1,keepdims=True),1e-9)
def load(p):
    b=open(p,'rb').read(); n=struct.unpack('<I',b[12:16])[0]; j=json.loads(b[20:20+n]); d=b[28+n:]
    def acc(i): a=j['accessors'][i]; v=j['bufferViews'][a['bufferView']]; t={5126:'f4',5125:'u4',5123:'u2',5121:'u1'}[a['componentType']]; k={'SCALAR':1,'VEC2':2,'VEC3':3,'VEC4':4,'MAT4':16}[a['type']]; return np.frombuffer(d,t,a['count']*k,v.get('byteOffset',0)+a.get('byteOffset',0)).reshape(-1,k)
    im={}
    def img(t):
        if t is None: return None
        s=j['textures'][t['index']]['source']
        if s not in im: v=j['bufferViews'][j['images'][s]['bufferView']]; im[s]=np.asarray(Image.open(io.BytesIO(d[v['byteOffset']:v['byteOffset']+v['byteLength']])).convert('RGBA'),np.uint8)
        return im[s]
    P=[]
    for nd in j['nodes']:
        if 'mesh' not in nd: continue
        for q in j['meshes'][nd['mesh']]['primitives']:
            m=j['materials'][q['material']]; A=q['attributes']; pb=m['pbrMetallicRoughness']; P.append(dict(name=nd['name'],V=acc(A['POSITION'])+np.array(nd.get('translation',[0,0,0]),f32),N=acc(A['NORMAL']),T=acc(A['TANGENT']),U=acc(A['TEXCOORD_0']),F=acc(q['indices']).reshape(-1,3).astype(np.int64),J=acc(A['JOINTS_0']) if 'JOINTS_0' in A else None,W=acc(A['WEIGHTS_0']) if 'JOINTS_0' in A else None,col=img(pb.get('baseColorTexture')),orm=img(pb.get('metallicRoughnessTexture')),nm=img(m.get('normalTexture')),cut=int(255*m.get('alphaCutoff',.5)) if m.get('alphaMode')=='MASK' else 0,kind=m.get('extras',{}).get('kind',''),base=pb.get('baseColorFactor',[1,1,1,1]),bs=j))
    return P
def pose(P,R,Pj,SP):
    for m in P:
        if m['J'] is None: continue
        X=np.zeros((len(m['V']),4,3,3),f32); X=R[m['J']]; w=m['W'][...,None]; r=m['V'][:,None]-SP[m['J']]; m['V']=((np.einsum('vkab,vkb->vka',X,r)+Pj[m['J']])*w).sum(1).astype(f32); M=(X*w[...,None]).sum(1); m['N']=nrm(np.einsum('vab,vb->va',M,m['N'])).astype(f32); t=nrm(np.einsum('vab,vb->va',M,m['T'][:,:3])); m['T']=np.concatenate([t,m['T'][:,3:]],1).astype(f32)
def cam(eye,to,fov,w,h):
    f=nrm(np.array(to,float)-eye); r=nrm(np.cross(f,[0,1,0])); u=np.cross(r,f); k=h/2/np.tan(np.radians(fov)/2); return np.array(eye,float),np.stack([r,u,f]),k,w,h
def proj(c,V): e,M,k,w,h=c; q=(V-e)@M.T; z=np.maximum(q[:,2],1e-3); return np.stack([q[:,0]/z*k+w/2,h/2-q[:,1]/z*k],1).astype(f32),np.where(q[:,2]>.02,1/z,-1).astype(f32)
def ras(c,P):
    w,h=c[3:]; id=np.full((h,w),-1,np.int32); ba=np.zeros((h,w,2),f32); zb=np.zeros((h,w),f32); off=0
    for m in P:
        p,z=proj(c,m['V']); F=m['F']; a=None if not m['cut'] else np.ascontiguousarray(m['col'][...,3]); pp=np.ascontiguousarray(p[F]); zz=np.ascontiguousarray(z[F]); uu=np.ascontiguousarray(m['U'][F].astype(f32)); fast._l.rastera(_p(pp),_p(zz),_p(uu),len(F),w,h,_p(id),_p(ba),_p(zb),_p(a) if a is not None else None,a.shape[1] if a is not None else 0,a.shape[0] if a is not None else 0,m['cut'],off); off+=len(F)
    return id,ba,zb
s2l=lambda x:np.where(x<=.04045,x/12.92,((x+.055)/1.055)**2.4)
def samp(I,uv): h,w=I.shape[:2]; x=(uv[:,0]*w-.5).astype(f32); y=(uv[:,1]*h-.5).astype(f32); n=len(x); W=2048; pd=(-n)%W; o=cv2.remap(I,np.pad(x,(0,pd)).reshape(-1,W),np.pad(y,(0,pd)).reshape(-1,W),cv2.INTER_LINEAR,borderMode=cv2.BORDER_WRAP); return o.reshape(-1,I.shape[2])[:n].astype(f32)/255
def mipd(m,s):
    k=(id(m['V']),s); 
    for a in('col','orm','nm'):
        if m[a] is not None and s>1: I=m[a]; m.setdefault('_o',{}).setdefault(a,I); I=m['_o'][a]; m[a]=cv2.resize(I,(I.shape[1]//s,I.shape[0]//s),interpolation=cv2.INTER_AREA)
VW={'face':((0,1.655,1.02),(0,1.63,.05),21),'face34':((.55,1.68,.86),(0,1.63,.05),21),'faceside':((1.0,1.64,.10),(0,1.63,.04),21),'faceside2':((-.75,1.66,.62),(0,1.62,.04),21),'bust':((.35,1.6,1.5),(0,1.42,0),30),'torso':((.4,1.35,1.7),(0,1.2,0),32),'hand':((.62,1.0,.75),(.47,.92,.12),20),'hand2':((-.62,1.0,.75),(-.47,.92,.12),20),'legs':((.5,.7,1.7),(0,.42,0),32),'front':((0,1.2,4.2),(0,.92,0),28),'side':((4.2,1.2,0),(0,.92,0),28),'back':((0,1.2,-4.2),(0,.92,0),28),'q':((2.2,1.5,3.5),(0,.92,0),28),'qb':((-2.4,1.5,-3.4),(0,.92,0),28),'top':((.2,2.35,.55),(0,1.7,0),24),'headback':((-.5,1.75,-.9),(0,1.64,0),21),'fps':((.12,1.62,1.7),(0,1.3,0),55),'low':((.5,.55,1.5),(0,.2,.1),36),'eyes':((.0,1.672,.42),(0,1.668,.1),15),'close':((.1,1.65,.55),(.01,1.61,.09),24)}
def shade(c,P,light,exp=1.):
    ss_=2; e,M,k,w,h=c; c=(e,M,k*ss_,w*ss_,h*ss_); id,ba,zb=ras(c,P); w,h=c[3:]; out=np.zeros((h*w,3),f32); E=np.zeros((h*w,3),f32); alb=np.zeros((h*w,3),f32); spec=np.zeros((h*w,3),f32); skin=np.zeros(h*w,f32)
    yy,xx=np.mgrid[0:h,0:w]; rd=nrm(np.stack([(xx+.5-w/2)/c[2],-(yy+.5-h/2)/c[2],np.ones_like(xx,float)],-1).reshape(-1,3)@M).astype(f32)
    if light=='torch': LS=[(e+M[0]*.13-M[1]*.10,C3(1,.95,.87)*(np.linalg.norm(e)*0+6.5*max(.35,np.linalg.norm(e-np.array([0,1.2,0]))**1.9)),'spot'),(np.array([-2.2,2.6,-2.0]),C3(1,.35,.10)*5,'pt')]; amb=C3(.012,.017,.02)
    else: LS=[(np.array([1.8,3.1,2.6]),C3(1,.95,.88)*36,'pt'),(np.array([-2.6,2.2,1.2]),C3(.6,.78,1)*10,'pt'),(np.array([-1.5,2.8,-2.6]),C3(.8,.9,1)*22,'pt')]; amb=C3(.20,.22,.25)
    shm=[]
    for (lp,lc,ty) in LS:
        if ty=='pt' and (tuple(lp),e[1]>1.4) in _sc: shm.append(_sc[(tuple(lp),e[1]>1.4)]); continue
        t=np.array([0,1.45 if e[1]>1.4 else .95,0]); t=t if ty=='pt' else e+M[2]*np.linalg.norm(e-t); lcam=cam(lp,t,60 if ty=='pt' and np.linalg.norm(lp-t)<4 else 50,1400,1400); shm.append((lcam,ras(lcam,P)[2])); _sc[(tuple(lp),e[1]>1.4)]=shm[-1]
    off=0; idf=id.reshape(-1); baf=ba.reshape(-1,2)
    for m in P:
        F=m['F']; ix=np.where((idf>=off)&(idf<off+len(F)))[0]; f=F[idf[ix]-off]; off+=len(F)
        if not len(ix): continue
        b=np.concatenate([baf[ix],1-baf[ix].sum(1,keepdims=True)],1)[...,None]; at=lambda A:(A[f]*b).sum(1); X=at(m['V']); N=nrm(at(m['N'])); T=at(m['T']); uv=at(m['U']); V=-rd[ix]; fl=np.sign((N*V).sum(1)); 
        if m['cut']: N=N*np.where(fl==0,1,fl)[:,None]
        c4=samp(m['col'],uv) if m['col'] is not None else np.ones((len(ix),4),f32)*f32(m['base']); a=s2l(c4[:,:3]); o=samp(m['orm'],uv) if m['orm'] is not None else np.tile(f32([1,.8,0,1]),(len(ix),1))
        if m['nm'] is not None: n=samp(m['nm'],uv)[:,:3]*2-1; t=nrm(T[:,:3]-N*(N*T[:,:3]).sum(1,keepdims=True)); bt=np.cross(N,t)*T[:,3:]; Ng=N; N=nrm(t*n[:,:1]+bt*n[:,1:2]+N*n[:,2:3])
        rg=np.clip(o[:,1],.06,1); al=rg*rg; me=o[:,2:3]; f0=.04*(1-me)+a*me; nv=np.clip((N*V).sum(1),.02,1); Es=amb*o[:,:1]*(.6+.4*N[:,1:2]); sp=0; hairk=m['kind']=='hair'
        for (lp,lc,ty),(lcam,lz) in zip(LS,shm):
            Lv=lp-X; d2=(Lv**2).sum(1,keepdims=True); L=Lv/np.sqrt(d2); nl=(N*L).sum(1); pp,z=proj(lcam,X+Ng*.004 if m['nm'] is not None else X+N*.004); s=0
            for dx,dy in((0,0),(1.5,.6),(-.7,1.4),(-1.3,-.9),(.8,-1.5)): px=np.clip(pp[:,0]+dx*1.6,0,1399).astype(int); py=np.clip(pp[:,1]+dy*1.6,0,1399).astype(int); s=s+(1/np.maximum(z,1e-3)<1/np.maximum(lz[py,px],1e-3)+.008)/5.
            I=lc/d2*s[:,None]
            if ty=='spot': ct=(-L@M[2]); I=I*(np.clip((ct-.90)/(.985-.90),0,1)**1.5*.95+.05)[:,None]
            wr=.22 if m['kind']=='skin' else .3 if hairk else 0; dif=np.clip((nl+wr)/(1+wr),0,1)[:,None]; Es=Es+I*dif; nl=np.clip(nl,0,1); H=nrm(L+V); nh=np.clip((N*H).sum(1),0,1); vh=np.clip((V*H).sum(1),0,1); D=al**2/(np.pi*((nh*nh)*(al**2-1)+1)**2); kk=(rg+1)**2/8; G=1/((nl*(1-kk)+kk)*(nv*(1-kk)+kk)*4); sp=sp+(f0+(1-f0)*((1-vh)**5)[:,None])*np.minimum(D*G,30)[:,None]*I*nl[:,None]*(.5 if hairk else 1)*o[:,:1]
        E[ix]=Es; alb[ix]=a*(1-me)/np.pi; spec[ix]=sp; skin[ix]=m['kind']=='skin'
    E=E.reshape(h,w,3); sk=skin.reshape(h,w)
    for ch,mm in((0,.0042),(1,.0016),(2,.0008)):
        z=np.median(zb[sk>0]) if (sk>0).any() else 1; sg=mm*c[2]*z; 
        if sg>.6: nu=cv2.GaussianBlur(E[...,ch]*sk,(0,0),sg)/np.maximum(cv2.GaussianBlur(sk,(0,0),sg),.05); E[...,ch]=np.where(sk>0,.35*E[...,ch]+.65*nu,E[...,ch])
    out=(E.reshape(-1,3)*alb+spec)*exp; bg=C3(.004,.005,.006) if light=='torch' else C3(.16,.17,.18); out[idf<0]=bg; x=out.reshape(h,w,3); x=cv2.resize(x,(w//ss_,h//ss_),interpolation=cv2.INTER_AREA); x=x*.85; x=np.clip((x*(2.51*x+.03))/(x*(2.43*x+.59)+.14),0,1); return (np.where(x<=.0031308,x*12.92,1.055*x**(1/2.4)-.055)*255).astype(np.uint8)
_sc={}
C3=lambda *a:np.array(a,f32)
if __name__=='__main__':
    ap=argparse.ArgumentParser(); ap.add_argument('inp'); ap.add_argument('out'); ap.add_argument('--views',default='face,face34,front,back'); ap.add_argument('--light',default='torch'); ap.add_argument('--res',default='480x640'); ap.add_argument('--clip'); ap.add_argument('--times',default='.3'); ap.add_argument('--jaw',type=float,default=0); ap.add_argument('--exp',type=float,default=1.); ap.add_argument('--cols',type=int,default=0); ap.add_argument('--label',default=''); ap.add_argument('--only',default=''); A=ap.parse_args()
    w,h=map(int,A.res.split('x')); ims=[]
    def go(P):
        for l in A.light.split(','):
            for v in A.views.split(','):
                e,t,f=VW[v]; far=np.linalg.norm(np.array(e)-t)>1.3
                ims.append(shade(cam(np.array(e,float),t,f,w,h),P,l,A.exp))
    P=load(A.inp)
    if A.only: P=[m for m in P if m['name'] in A.only.split(',')]
    if A.clip or A.jaw:
        from zcore import shared,JI,PI,J; SP=shared()[0]; L=np.tile(np.eye(3),(len(J),1,1)); V0=[(m['V'],m['N'],m['T']) for m in P]
        for t in map(float,A.times.split(',')):
            H=SP[1].astype(float)
            if A.clip: z=np.load(f"{os.path.dirname(__file__)}/../../work/zombies/clips/{A.clip}.npz"); i=int(t*(len(z['L'])-1)); L=z['L'][i].copy(); H=z['H'][i]
            if A.jaw: a=np.radians(A.jaw); L[JI['jaw']]=[[1,0,0],[0,np.cos(a),-np.sin(a)],[0,np.sin(a),np.cos(a)]]
            R=L.copy(); X=SP.astype(float).copy(); X[1]=H; R[1]=L[1]
            for k in range(2,len(J)): R[k]=R[PI[k]]@L[k]; X[k]=X[PI[k]]+R[PI[k]]@(SP[k]-SP[PI[k]])
            for m,(a,b,c) in zip(P,V0): m['V'],m['N'],m['T']=a,b,c
            _sc.clear(); pose(P,R.astype(f32),X.astype(f32),SP); go(P)
    else: go(P)
    n=A.cols or len(ims); r=(len(ims)+n-1)//n; S=Image.new('RGB',(w*n,h*r)); [S.paste(Image.fromarray(x),(i%n*w,i//n*h)) for i,x in enumerate(ims)]
    if A.label: ImageDraw.Draw(S).text((6,6),A.label,fill=(255,220,90))
    S.save(A.out)
