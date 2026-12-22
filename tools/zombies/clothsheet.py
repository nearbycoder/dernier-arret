"""contact sheet of fitted garments: clothsheet.py out.png name…   (software textured raster)"""
import sys; sys.path.insert(0,__file__.rsplit('/',1)[0]); from zcore import *
import cv2
from multiprocessing import Pool
def raster(V,F,UV,FT,tex,w,h,scale,cy,yaw,bg=None):
    c,s=np.cos(yaw),np.sin(yaw); q=np.stack([V[:,0]*c+V[:,2]*s,V[:,1],-V[:,0]*s+V[:,2]*c],1); p=np.stack([q[:,0]*scale+w/2,h/2-(q[:,1]-cy)*scale],1)
    img=np.full((h,w,3),45,np.uint8) if bg is None else bg[0]; Z=np.full((h,w),-9.,f32) if bg is None else bg[1]; T=p[F]; A=(T[:,1,0]-T[:,0,0])*(T[:,2,1]-T[:,0,1])-(T[:,2,0]-T[:,0,0])*(T[:,1,1]-T[:,0,1]); n=nrm(np.cross(q[F[:,1]]-q[F[:,0]],q[F[:,2]]-q[F[:,0]])); H,W_=tex.shape[:2]
    for i in np.where(np.abs(A)>.05)[0]:
        t=T[i]; x0,y0=np.maximum(np.floor(t.min(0)).astype(int),0); x1,y1=np.minimum(np.ceil(t.max(0)).astype(int)+1,[w,h]); 
        if x1<=x0 or y1<=y0: continue
        X,Y=np.meshgrid(np.arange(x0,x1)+.5,np.arange(y0,y1)+.5); b=((t[1,0]-X)*(t[2,1]-Y)-(t[2,0]-X)*(t[1,1]-Y))/A[i]; c_=((t[2,0]-X)*(t[0,1]-Y)-(t[0,0]-X)*(t[2,1]-Y))/A[i]; d=1-b-c_; m=(b>=0)&(c_>=0)&(d>=0); z=b*q[F[i,0],2]+c_*q[F[i,1],2]+d*q[F[i,2],2]; m&=z>Z[y0:y1,x0:x1]
        if not m.any(): continue
        uv=b[m][:,None]*UV[FT[i,0]]+c_[m][:,None]*UV[FT[i,1]]+d[m][:,None]*UV[FT[i,2]]; px=tex[((1-uv[:,1])%1*(H-1)).astype(int),((uv[:,0]%1)*(W_-1)).astype(int)]; sh=.35+.65*abs(n[i]@np.array([.3,.4,.86])); a=px[:,3]>90 if tex.shape[2]==4 else np.ones(len(px),bool); yy,xx=np.where(m); yy=yy[a]+y0; xx=xx[a]+x0; img[yy,xx]=(px[a][:,:3]*sh).astype(np.uint8); Z[yy,xx]=z[m][a]
    return img,Z
def one(n):
    try:
        g=0 if 'female' in n or 'lady' in n else 1; V=conform(morph(macro(gender=g,weight=.4,muscle=.45))); m=fit(rf'/{n}\.mhclo$',V); im=teximg(m,'diffuseTexture'); tx=np.asarray((im or Image.new('RGBA',(8,8),(150,150,150,255))).convert('RGBA').resize((512,512))); b=m['V']; cy=(b[:,1].min()+b[:,1].max())/2; sz=max(np.ptp(b[:,1]),np.ptp(b[:,0]))
        r=np.concatenate([raster(m['V'],m['F'],m['T'],m['FT'],tx,150,220,min(200/np.ptp(b[:,1]),140/np.ptp(b[:,0])),cy,y)[0] for y in(-.5,2.6)],1); cv2.putText(r,f"{n[-26:]}",(3,11),0,.36,(255,240,90),1); cv2.putText(r,f"{len(m['F'])}t {im.size if im else None}",(3,215),0,.33,(200,200,200),1); return r
    except Exception as e: r=np.full((220,300,3),20,np.uint8); cv2.putText(r,f"{n} {str(e)[:30]}",(3,100),0,.3,(255,90,90),1); return r
if __name__=='__main__':
    with Pool(2) as p: R_=p.map(one,sys.argv[2:],2)
    c=6; R_+=[np.zeros_like(R_[0])]*((-len(R_))%c); Image.fromarray(np.concatenate([np.concatenate(R_[i:i+c],1) for i in range(0,len(R_),c)],0)).save(sys.argv[1])
