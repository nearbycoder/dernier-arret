"""fast software preview of animation: strips of a skinned mesh"""
import sys; sys.path.insert(0,__file__.rsplit('/',1)[0])
from mocap import *
import cv2
_m=None
def mesh():
    global _m
    if _m is None:
        b=base(); V=conform(morph(macro(gender=1,weight=.35,muscle=.45))); k=b['G']==list(b['names']).index('body'); F,_=tri_quads(b['F'][k],b['FT'][k]); X=weights_mh()
        import collections; 
        V2,F2,X2=compact(V,F,X); # cluster decimate
        key=np.round(V2/.022).astype(int); key[V2[:,1]>1.5]=np.round(V2[V2[:,1]>1.5]/.012).astype(int); hd=np.abs(V2[:,0])>.44; key[hd]=np.round(V2[hd]/.009).astype(int)+1000; _,i,inv=np.unique(key,axis=0,return_index=True,return_inverse=True); inv=inv.reshape(-1); F3=inv[F2]; F3=F3[(F3[:,0]!=F3[:,1])&(F3[:,1]!=F3[:,2])&(F3[:,0]!=F3[:,2])]; _m=(V2[i],F3,X2[i])
    return _m
COL=np.full((36,3),.62); 
for n,c in dict(l_=(.45,.62,.8),r_=(.82,.55,.42)).items():
    for j in J:
        if j.startswith(n): COL[JI[j]]=c
COL[JI['head']]=(.75,.75,.6); COL[JI['jaw']]=(.8,.3,.3)
def render(R,H,yaw=40,w=200,h=300,scale=125,cx=None,gy=265,pitch=8,ground=0.):
    V,F,X=mesh(); P=fk(R[None],H[None])[0]; v=np.einsum('vj,jab,vb->va',X,R,V)+X@(P-np.einsum('jab,jb->ja',R,SP)); c=np.array([H[0] if cx is None else cx[0],0,H[2] if cx is None else cx[1]]); q=v-c; M=Ro.from_euler('xy',[pitch,yaw],degrees=True).as_matrix(); q=q@M.T; n=np.cross(q[F[:,1]]-q[F[:,0]],q[F[:,2]]-q[F[:,0]]); n=nrm(n); vis=n[:,2]>0; f=F[vis]; n=n[vis]; z=q[f][:,:,2].mean(1); o=np.argsort(z); img=np.full((h,w,3),38,np.uint8)
    g=np.array([[-.8,0,-.8],[.8,0,-.8],[.8,0,.8],[-.8,0,.8]])+[0,ground,0]; g=g@M.T; gp=np.stack([g[:,0]*scale+w/2,gy-g[:,1]*scale],1).astype(np.int32); cv2.fillConvexPoly(img,gp,(58,58,58)); 
    for s in np.arange(-.8,.81,.4):
        for l in(([s,ground,-.8],[s,ground,.8]),([-.8,ground,s],[.8,ground,s])): a=np.array(l)@M.T; cv2.line(img,(int(a[0,0]*scale+w/2),int(gy-a[0,1]*scale)),(int(a[1,0]*scale+w/2),int(gy-a[1,1]*scale)),(80,80,80),1)
    p=np.stack([q[:,0]*scale+w/2,gy-q[:,1]*scale],1); col=COL[X.argmax(1)][f[:,0]]; sh=np.clip(n@nrm(np.array([-.5,.7,.6])),0,1)*.75+.25; col=(col*sh[:,None]*255).astype(int)
    pi=(p*16).astype(np.int32)
    for i in o: cv2.fillConvexPoly(img,pi[f[i]],tuple(int(x) for x in col[i]),cv2.LINE_8,4)
    return img
def strip(R,H,n=10,yaws=(40,),label='',cx=None,**k):
    T=len(R); rows=[]
    for y in yaws: rows.append(np.concatenate([render(R[t],H[t],y,cx=cx,**k) for t in np.linspace(0,T-1,n).astype(int)],1))
    im=np.concatenate(rows,0); cv2.putText(im,label,(6,16),cv2.FONT_HERSHEY_SIMPLEX,.5,(120,230,255)[::-1],1); return im
def save(rows,p): m=max(r.shape[1] for r in rows); rows=[np.pad(r,((0,0),(0,m-r.shape[1]),(0,0))) for r in rows]; Image.fromarray(np.concatenate(rows,0)).save(p)
