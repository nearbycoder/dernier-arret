"""arms.py [size] — hero arms: subdivide + sculpt the shared arm mesh, add a wristwatch, bake 3 procedural maps from bind-pose position maps.
→ work/weapons/arms.npz, work/weapons/up/arms_{alb,mr,nrm}.png.  CPU only. size 2048 for drafts, 4096 final."""
import sys,os; sys.path.insert(0,os.path.dirname(__file__)); import numpy as np; from PIL import Image,ImageDraw,ImageFont
from scipy.ndimage import gaussian_filter as gf,distance_transform_edt as edt,zoom,map_coordinates; from scipy.spatial import cKDTree
from clay import *; import shapes as sh
SZ=int(sys.argv[1]) if len(sys.argv)>1 else 4096; MM=8.5; rng=np.random.default_rng(5); ss=lambda a,b,x:(lambda t:t*t*(3-2*t))(np.clip((x-a)/(b-a),0,1)); mix=lambda a,b,t:a+(b-a)*t
nrm=lambda v:v/np.maximum(1e-9,np.linalg.norm(v,axis=-1,keepdims=True))
def loop(P,F,A):
    """one Loop step. P welded positions via attribute split: A=(k-dim attributes per split vertex), P per split vertex"""
    w=np.unique(P.round(4),axis=0,return_inverse=True)[1].ravel(); nw=w.max()+1; Pw=np.zeros((nw,3)); Pw[w]=P; G=w[F]
    E=np.sort(np.stack([G,np.roll(G,-1,1)],-1).reshape(-1,2),1); op=np.roll(G,-2,1).reshape(-1); ue,ei=np.unique(E,axis=0,return_inverse=True); ei=ei.ravel(); cnt=np.bincount(ei); so=np.zeros((len(ue),3)); np.add.at(so,ei,Pw[op]); a,b=Pw[ue[:,0]],Pw[ue[:,1]]; bd=cnt!=2
    ep=np.where(bd[:,None],(a+b)/2,.375*(a+b)+.125*so); nb=np.zeros((nw,3)); va=np.zeros(nw); np.add.at(nb,ue[:,0],b); np.add.at(nb,ue[:,1],a); np.add.at(va,ue.ravel(),1); be=(.625-(.375+.25*np.cos(2*np.pi/np.maximum(va,3)))**2)/np.maximum(va,1); vp=Pw*(1-va*be)[:,None]+nb*be[:,None]
    bs=np.zeros((nw,3)); bc=np.zeros(nw); np.add.at(bs,ue[bd][:,0],b[bd]); np.add.at(bs,ue[bd][:,1],a[bd]); np.add.at(bc,ue[bd].ravel(),1); q=bc==2; vp[q]=.75*Pw[q]+.125*bs[q]
    S=np.sort(np.stack([F,np.roll(F,-1,1)],-1).reshape(-1,2),1); us,si,inv=np.unique(S,axis=0,return_index=True,return_inverse=True); inv=inv.ravel(); n=len(P); P2=np.concatenate([vp[w],ep[ei[si]]]); A2=np.concatenate([A,(A[us[:,0]]+A[us[:,1]])/2]); m=n+inv.reshape(-1,3)
    return P2,np.concatenate([np.stack([F[:,0],m[:,0],m[:,2]],1),np.stack([F[:,1],m[:,1],m[:,0]],1),np.stack([F[:,2],m[:,2],m[:,1]],1),m]),A2
def normals(P,F):
    w=np.unique(P.round(4),axis=0,return_inverse=True)[1].ravel(); n=np.zeros((w.max()+1,3)); f=np.cross(P[F[:,1]]-P[F[:,0]],P[F[:,2]]-P[F[:,0]]); [np.add.at(n,w[F[:,k]],f) for k in range(3)]; return nrm(n)[w]
src=build.Src('rA'); M0=load(None,src); JN=build.JN; W0,B0=frame(src); jp=lambda n:(src.bind['L_'+n][:3,3]-W0)@B0.T*MM
def side_arm(s):
    lw=np.zeros((len(M0['P']),len(JN))); np.add.at(lw,(np.arange(len(lw))[:,None],M0['J']),M0['W']); isl=lw[:,:19].sum(1)>.5; F=M0['I'].reshape(-1,3); F=F[(isl if s=='L' else ~isl)[F].all(1)]; u,i=np.unique(F,return_inverse=True); F=i.reshape(-1,3)
    P=M0['P'][u].astype(float); mir=np.array([-1.,1,1]) if s=='R' else np.ones(3); P=P*mir; H=(P-W0)@B0.T*MM
    if s=='R': F=F[:,::-1]
    # the hand gets one more level than the sleeve gets where it is never seen
    A=np.c_[M0['uv'][u],lw[u]]; H,F,A=loop(H,F,A); return H,F,A
def sculpt(H,F):
    N=normals(H,F); d=np.zeros(len(H)); do=ss(.1,.7,-N[:,2])
    for k,(a,r) in {'point1':(1.7,10),'middle1':(2.0,10),'ring1':(1.8,10),'pink1':(1.5,9),'point2':(.9,7),'middle2':(.9,7),'ring2':(.9,6.5),'pink2':(.8,6)}.items(): d+=do*a*np.exp(-((H-jp(k)-np.array([0,0,-7]))**2).sum(1)/(2*(r*.75)**2))
    for k in('point','middle','ring','pink'): # extensor tendons
        a=jp(k+'1'); b=np.array([12,a[1]*.25,-14]); t=np.clip(((H-b)@(a-b))/((a-b)@(a-b)),0,1); q=b+t[:,None]*(a-b); d+=do*.7*np.sin(np.pi*np.clip(t,0,1))*np.exp(-((H-q)[:,1]**2)/(2*2.4**2))
    t=(H[:,0]+30); d+=ss(-70,-45,t)*0
    H=H+N*d[:,None]; return H,normals(H,F)
L=side_arm('L'); HL,FL,AL=L; HL,NL=sculpt(HL,FL); uvL=AL[:,:2]; print('left arm',len(HL),'v',len(FL),'t')
# ───────── position maps
def noise(px,seed,oct=4,gain=.55,asp=(1,1),n=SZ):
    o=np.zeros((n,n),np.float32); a=1.; r=np.random.default_rng(seed)
    for k in range(oct):
        s=px*(n/4096)/2**k; g=max(4,int(n/max(s,1)/asp[1])),max(4,int(n/max(s,1)/asp[0])); g=min(g[0],n),min(g[1],n); q=r.standard_normal(g).astype(np.float32); q=np.pad(q,2,mode='wrap'); yy=np.linspace(2,g[0]+2,n,endpoint=False,dtype=np.float32); xx=np.linspace(2,g[1]+2,n,endpoint=False,dtype=np.float32)
        def ax(p,m): i=np.floor(p).astype(int); f=(p-i)[:,None]; f=f*f*(3-2*f); return i,f
        iy,fy=ax(yy,0); ix,fx=ax(xx,0); t=q[iy]*(1-fy)+q[iy+1]*fy; t=t[:,ix]*(1-fx.T)+t[:,ix+1]*fx.T; o+=t*a; a*=gain
    return o/o.std()
id,bu,bv,_=rast(np.c_[uvL*SZ,np.zeros(len(uvL))],FL,SZ,SZ); cov=id>=0
def fill(X,it=None):
    ix=edt(~cov,return_distances=False,return_indices=True); return X[ix[0],ix[1]]
IX=edt(~cov,return_distances=False,return_indices=True); fil=lambda X:X[IX[0],IX[1]]; Pm=fil(interp(HL.astype(np.float32),FL,id,bu,bv)); Nm=fil(interp(NL.astype(np.float32),FL,id,bu,bv)); lab=np.zeros(len(uvL),int)
lab=np.where(uvL[:,1]>.4659,0,np.where((uvL[:,0]>.3725)&(uvL[:,1]>.149),2,1)); lm=fil(np.where(cov,lab[FL[:,0]][np.maximum(id,0)],0)); SL,BK,PA=[(lm==i) for i in(0,1,2)]
# texel metric per triangle (mm per texel along u and v)
e1=HL[FL[:,1]]-HL[FL[:,0]]; e2=HL[FL[:,2]]-HL[FL[:,0]]; d1=(uvL[FL[:,1]]-uvL[FL[:,0]])*SZ; d2=(uvL[FL[:,2]]-uvL[FL[:,0]])*SZ; r=d1[:,0]*d2[:,1]-d2[:,0]*d1[:,1]; r=np.where(abs(r)<1e-9,1e-9,r)[:,None]; mu=np.linalg.norm((e1*d2[:,1:]-e2*d1[:,1:])/r,axis=1); mv=np.linalg.norm((e2*d1[:,:1]-e1*d2[:,:1])/r,axis=1); f_=np.median(mu),np.median(mv); print('mm/texel',f_)
Mu=gf(fil(np.where(cov,np.clip(mu,.3*f_[0],3*f_[0])[np.maximum(id,0)],0)).astype(np.float32),SZ/300); Mv=gf(fil(np.where(cov,np.clip(mv,.3*f_[1],3*f_[1])[np.maximum(id,0)],0)).astype(np.float32),SZ/300)
# ───────── seams: ordered UV-border polylines → distance (mm) and arc length (mm)
E=np.sort(np.stack([FL,np.roll(FL,-1,1)],-1).reshape(-1,2),1); ue,c=np.unique(E,axis=0,return_counts=True); be=ue[c==1]; nb={}
for a,b in be: nb.setdefault(a,[]).append(b); nb.setdefault(b,[]).append(a)
seen=set(); pts=[];arc=[];kind=[]; wl=np.unique(HL.round(3),axis=0,return_inverse=True)[1].ravel(); wc=np.bincount(wl[np.unique(be)],minlength=wl.max()+1)
for s0 in nb:
    if s0 in seen: continue
    ch=[s0]; seen.add(s0); cur=s0
    while True:
        q=[x for x in nb[cur] if x not in seen]
        if not q: break
        cur=q[0]; seen.add(cur); ch.append(cur)
    ch.append(s0); s=0.
    for a,b in zip(ch[:-1],ch[1:]):
        l=np.linalg.norm(HL[a]-HL[b]); n=max(2,int(l/.15)); t=np.arange(n)/n; pts.append(uvL[a]+(uvL[b]-uvL[a])*t[:,None]); arc.append(s+l*t); kind.append(np.full(n,lab[a])); s+=l
pts=np.concatenate(pts)*SZ; arc=np.concatenate(arc); band=(edt(cov)<14/min(f_))|~cov; band&=edt(~cov)<12; yy,xx=np.nonzero(band); dd,ii=cKDTree(pts).query(np.c_[xx+.5,yy+.5],workers=4)
D=np.full((SZ,SZ),99.,np.float32); Sx=np.zeros((SZ,SZ),np.float32); D[yy,xx]=dd*(.5*(Mu+Mv))[yy,xx]; Sx[yy,xx]=arc[ii]
# ───────── height (mm)
x,y,z=Pm[...,0],Pm[...,1],Pm[...,2]; U=(np.arange(SZ,dtype=np.float32)[None]+.5)*f_[0]; V=(np.arange(SZ,dtype=np.float32)[:,None]+.5)*f_[1]; k4=4096/SZ
n1,n2,n3,n4=noise(420,1),noise(90,2),noise(22,3,3),noise(6,4,2); nl=noise(900,9,3)
H=np.zeros((SZ,SZ),np.float32)
tw=lambda p,a:.5+.5*np.sin(2*np.pi*((U*np.cos(a)+V*np.sin(a))/p)+n2*.25)
twill=(tw(.95,1.0)**1.5)*.6+tw(.62,-.55)*.25; H+=SL*(.055*twill+.02*n4)                    # canvas twill
kx,ky=U/1.25*2*np.pi,V/1.25*2*np.pi; knit=np.abs(np.sin(kx*.5+np.sin(ky)*.5))*np.abs(np.sin(ky*.5)); H+=BK*(.075*knit+.015*n4)       # stretch knit
cell=noise(16,12,2); pore=np.exp(-(cell/.35)**2); H+=PA*(-.045*pore+.02*n3)                  # goat leather grain
dors=ss(.15,.6,-Nm[...,2])
def seg(a,b):
    a,b=np.array(a,float),np.array(b,float); ab=b-a; t=np.clip(((x-a[0])*ab[0]+(y-a[1])*ab[1])/(ab[0]**2+ab[1]**2),0,1); return np.hypot(x-a[0]-t*ab[0],y-a[1]-t*ab[1]),t
pad=np.zeros_like(H); ribs=np.zeros_like(H)
for k,w in(('point',8.2),('middle',8.4),('ring',8.0),('pink',7.2)):
    a,b=jp(k+'1'),jp(k+'2'); d=nrm((b-a)[:2]); q,t=seg(a[:2]-d*13,a[:2]+d*7); near=ss(20,16,np.sqrt((x-a[0])**2+(y-a[1])**2+(z-a[2]+6)**2)); p=ss(w,w-1.5,q)*dors*BK*near; pad=np.maximum(pad,p); al=(x-a[0])*d[0]+(y-a[1])*d[1]; ribs=np.where(p>.02,ss(.25,.6,np.abs(((al/4.2)%1)-.5)*2),ribs)
    c=jp(k+'2'); e=nrm((jp(k+'3')-c)); q=np.sqrt(((Pm-c)**2).sum(-1)); al=((Pm-c)@e); p2=ss(5.6,4.4,np.abs(al+1))*ss(.35,.7,-(Nm@nrm(np.cross(e,[0,1,0])*-1)) if False else dors)*BK*ss(15,12,q); pad=np.maximum(pad,p2*.7); ribs=np.where(p2>.1,ss(.25,.6,np.abs(((al/2.6)%1)-.5)*2),ribs)
H=H*(1-pad*.85)+pad*(1.15-.45*(1-ribs)*pad)+pad*.03*n4
# reinforcement overlays on the back: black leather on fingertips, thumb and the thumb/index saddle, with a raised stitched edge
def dseg(a,b): a,b=np.array(a,float),np.array(b,float); ab=b-a; t=np.clip(((Pm-a)@ab)/(ab@ab),0,1); return np.sqrt(((Pm-a-t[...,None]*ab)**2).sum(-1))
ov=np.full_like(H,99.)
for k in('point','middle','ring','pink'): a=jp(k+'3'); e=nrm(a-jp(k+'2')); ov=np.minimum(ov,-((Pm-a)@e)+np.where(np.sqrt(((Pm-a)**2).sum(-1))<32,0,99)-1)
ov=np.minimum(ov,dseg(jp('thumb2')*.6+jp('thumb1')*.4,jp('thumb3')*1.3-jp('thumb2')*.3)-17); ov=np.minimum(ov,dseg(jp('thumb2'),jp('point1')*.75+jp('thumb1')*.25)-10); ov=np.where(BK,ov+.8*n2*.4,99.); lea=ss(.35,-.35,ov); grain=np.exp(-(noise(13,51,2)/.4)**2)
H=H*(1-lea*.8)+lea*(.34-.07*grain+.03*n3); H-=.28*np.exp(-((ov+2.1)/.45)**2)*(1-pad)
# flexion creases: palm side across each phalanx, back side wrinkles over the joints
cr=np.zeros_like(H)
for k in('point','middle','ring','pink','thumb'):
    for j in(2,3):
        c=jp(f'{k}{j}'); e=nrm(c-jp(f'{k}{j-1}')); q=np.sqrt(((Pm-c)**2).sum(-1)); al=(Pm-c)@e+n2*.7; g=ss(17,10,q)
        for o,a in((0,1.),(2.6,.55),(-2.4,.5),(5.,.25)): cr=np.maximum(cr,g*a*np.exp(-((al-o)/.55)**2)*np.where(PA,1,.55)*(1-pad))
for a,b in(((88,34),(66,-40)),((62,40),(20,2)),((96,22),(84,-36))): q,t=seg(a,b); cr=np.maximum(cr,PA*.8*np.exp(-((q+n2*1.2)/.8)**2)*ss(.25,.7,Nm[...,2]))
H-=cr*.60
glove=BK|PA; hem=D; seam=np.exp(-(D/.75)**2); H-=seam*np.where(glove,.75,.6)                 # stitched ditch
H+=.30*np.exp(-((D-2.4)/1.7)**2)*(D<9)                                                          # rolled allowance
def stitch(off,per,w,ln):
    q=(Sx/per)%1; al=(np.abs(q-.5)-(.5-ln/2/per))*per if False else np.abs(q-.5)*per-ln/2; dx=np.maximum(al,0); return ss(w,w*.35,np.hypot(dx,D-off)),ss(w*2.2,w,np.hypot(dx,D-off))
s1,g1=stitch(2.5,3.0,.42,1.7); s2,g2=stitch(4.6,3.0,.42,1.7); s2=np.where(glove,0,s2); g2=np.where(glove,0,g2); st=np.maximum(s1,s2)*(lm>=0); H-=.22*np.maximum(g1,g2)*(1-st); H+=st*.20
# sleeve crumple: directional pinches near cuff and elbow
wr=noise(150,21,3,.5,(1,2.6)); wr=np.sign(wr)*np.abs(wr)**1.2; fold=SL*(.75*ss(.2,1.6,wr)-.60*ss(.3,1.7,-wr)); H+=fold*(.4+.8*np.exp(-((x+55)/40)**2)+.7*np.exp(-((x+270)/60)**2)); w1=noise(130,22,3,.55,(2.4,1)); w2=noise(46,23,2,.5,(1.9,1)); H+=glove*(1-pad)*(.26*np.abs(w1)*-1+.10*w2)
# ───────── normal
gx=(np.roll(H,-1,1)-np.roll(H,1,1))/(2*Mu); gy=(np.roll(H,-1,0)-np.roll(H,1,0))/(2*Mv); up=lambda f:np.asarray(Image.open(f).convert('RGB').resize((SZ,SZ),Image.BICUBIC),np.float32)/255
sn=up('work/weapons/tex/rA_arms_nrm.png')*2-1; sg=np.stack([-sn[...,0],sn[...,1]],-1)/np.maximum(.3,sn[...,2:3]); sg=np.stack([gf(sg[...,i],2.2*SZ/2048*1.0) for i in(0,1)],-1); edge=ss(1.2,5,D)[...,None]; sg=np.clip(sg,-1.2,1.2)*np.where(SL,.62,.5)[...,None]*edge
gx=gx+sg[...,0]; gy=gy+sg[...,1]; n=nrm(np.stack([-gx,gy,np.ones_like(gx)],-1))
# ───────── masks & colour
sm=up('work/weapons/tex/rA_arms_mr.png'); blur=lambda X,mm:gf(X,mm/f_[0]); cav=np.clip((blur(H,.9)-H)*2.2,0,1); hi=np.clip((H-blur(H,2.5))*2.2,0,1); cav2=np.clip((blur(H,3.)-blur(H,.5))*1.6,0,1)
src_alb=up('work/weapons/tex/rA_arms_alb.png')**2.2; lum=src_alb.mean(-1); lum=lum/np.maximum(1e-5,blur(lum,25)); lum=np.clip(lum,.6,1.6)[...,None]
C=np.zeros((SZ,SZ,3),np.float32); R=np.zeros((SZ,SZ),np.float32)
sl=np.array([.052,.057,.046]); bk=np.array([.030,.031,.034]); pa=np.array([.082,.056,.036]); ru=np.array([.026,.0265,.028]); th=np.array([.165,.155,.125]) # measured range for dyed ripstop, black knit, tan goat leather, thread
C[:]=sl*SL[...,None]+bk*BK[...,None]+pa*PA[...,None]; C*=(1+.09*n1+.07*n2+.05*n3)[...,None]*(.75+.25*lum); R[:]=.86*SL+.82*BK+.62*PA; C*=1-.55*cav[...,None]; C*=(1-.38*np.clip(cr,0,1)-.30*SL*np.clip(-fold/.6,0,1)+.22*SL*np.clip(fold/.75,0,1))[...,None]; C=mix(C,np.array([.022,.021,.020])*(1+.25*n3[...,None]-.35*grain[...,None]),(lea*(1-pad))[...,None]); R=mix(R,.50+.10*grain+.05*n2,lea*(1-pad)); C=mix(C,ru*.7,pad[...,None]); R=mix(R,.52+.05*n2,pad)
C*=(1+(SL*.35*(twill-.4)+BK*1.1*(knit-.33)))[...,None]; C=mix(C,th,(st*.9)[...,None]); R=mix(R,.7,st)
wear=np.clip(ss(.35,1.3,hi*1.6+.35*n2+.35*nl-.25)*1.,0,1)*.8; tip=np.zeros_like(H)
for k in('point','middle','ring','pink','thumb'): c=jp(k+'3'); tip=np.maximum(tip,ss(26,8,np.sqrt(((Pm-c-nrm(c-jp(k+'2'))*12)**2).sum(-1))))
wear=np.clip(wear+.55*tip*ss(-.6,1.,n2)+pad*ss(.4,1.,ribs)*ss(-.2,1.4,n2+.4*nl)*.8+.55*ss(3,1.6,np.abs(D-2.))*ss(-.2,1.2,n2),0,1)
C=mix(C,np.where(PA[...,None],np.array([.170,.125,.085]),np.where(SL[...,None],np.array([.135,.135,.120]),np.array([.095,.088,.078]))),(wear*.5)[...,None]); R=np.where(PA|(pad>.5),R-.12*wear,R+.04*wear)
scr=np.zeros_like(H)
im=Image.new('L',(SZ,SZ)); dr=ImageDraw.Draw(im)
for _ in range(620): a,b=rng.uniform(0,.72)*SZ,rng.uniform(0,1)*SZ; t=rng.normal(.6,.9); l=rng.exponential(1.)*3.2/f_[0]; q=[(a+l*s*np.cos(t)+rng.normal(0,.6),b+l*s*np.sin(t)+rng.normal(0,.6)) for s in np.linspace(0,1,5)]; dr.line(q,fill=int(rng.uniform(60,220)),width=max(1,int(rng.choice([1,1,2])*SZ/4096)))
scr=np.asarray(im.filter(__import__('PIL.ImageFilter',fromlist=['x']).GaussianBlur(.6)),np.float32)/255*np.where(SL,.35,1); C=mix(C,C*1.5+np.where(SL,.02,.035)[...,None],(scr*.8)[...,None])
mud=np.clip(ss(.7,2.4,nl*.6+n1*.4+.6*n2+.35*n3+.7*tip+.5*np.exp(-((x+20)/24)**2)*SL+.35*pad)+.0,0,1)*ss(-1.2,.9,n3+1.2*cav+.5); mud*=np.where(SL,.28+.6*ss(-120,-20,x),1.); mud=np.clip(mud*.75+.35*cav2*ss(-.5,1.2,n1),0,1); mc=np.array([.062,.048,.034])*(1+.18*n3[...,None]); C=mix(C,mc,(mud*np.where(SL,.5,.42))[...,None]); R=mix(R,.93,mud*.8)
dust=np.clip(.10+.10*n1+.25*hi,0,.35); C=mix(C,np.array([.13,.122,.108]),(dust*np.where(SL,.13,.07))[...,None])
b0=noise(260,31,4,.6); b1=b0*.75+.45*n2+.22*n3; bl=ss(.95,1.9,b1+.45*tip)*glove*.85+ss(1.5,2.3,b1)*SL*.7; bl*=1-.35*hi
sp=Image.new('L',(SZ,SZ)); dr=ImageDraw.Draw(sp)
for _ in range(300): a,b=rng.normal(.30,.2)*SZ,rng.normal(.36,.16)*SZ; r=min(1.8,rng.exponential(.42)+.12)/f_[0]; dr.ellipse([a-r,b-r*rng.uniform(.8,1.7),a+r,b+r],fill=int(rng.uniform(140,255)))
bl=np.clip(np.maximum(bl,np.asarray(sp,np.float32)/255),0,1); C=mix(C,C*np.array([.75,.22,.17])+np.array([.013,.0012,.0008])*(1+.25*n2[...,None]),(bl*.92)[...,None]); R=mix(R,.42+.10*np.clip(n3,-1,1),bl*.75)
AO=np.clip(gf(sm[...,0],2)*1.,0,1); AO=mix(AO,1,.35)*(1-.5*cav2)*(1-.55*seam*(D<3)); metal=np.zeros_like(H); snap=0
R=np.clip(R+.035*n4*.5,.2,1)
# ───────── watch (inner side of the left wrist, over the cuff, face toward the wearer when the palm is up)
uvA=(.765,.012,.225); X0,Y0,S0=[int(q*SZ) for q in uvA]; sb=(.765,.26,.225,.10)
def dial(n):
    q=4096//SZ; N_=n; im=Image.new('RGB',(N_,N_),(5,5,6)); d=ImageDraw.Draw(im); c=N_/2; f=lambda s:ImageFont.truetype('/System/Library/Fonts/Supplemental/Arial Bold.ttf',int(s)); P=lambda r,a:(c+r*N_*np.sin(a),c-r*N_*np.cos(a))
    for i in range(60): a=i*np.pi/30; d.line([P(.47,a),P(.44 if i%5 else .415,a)],fill=(168,168,160),width=max(1,int(N_*(.004 if i%5 else .011))))
    for i in range(1,13): a=i*np.pi/6; p=P(.35,a); d.text(p,str(i),font=f(N_*.098),fill=(196,206,178),anchor='mm')
    d.text((c,c+N_*.14),'AUTOMATIQUE',font=f(N_*.028),fill=(150,150,145),anchor='mm'); d.text((c,c+N_*.175),'20 ATM',font=f(N_*.026),fill=(170,60,40),anchor='mm')
    for a,l,w in((np.radians(343),.23,.03),(np.radians(282-360),.34,.021)): d.line([P(-.05,a),P(l,a)],fill=(200,205,190),width=int(N_*w)); d.line([P(.05,a),P(l*.92,a)],fill=(150,175,130),width=int(N_*w*.55))
    d.line([P(-.09,2.2),P(.40,2.2)],fill=(190,60,30),width=max(1,int(N_*.007))); d.ellipse([c-N_*.022,c-N_*.022,c+N_*.022,c+N_*.022],fill=(170,170,165)); return np.asarray(im,np.float32)/255
C=np.clip(C,.004,.9); srgb=lambda c:np.where(c<=.0031308,c*12.92,1.055*np.maximum(c,1e-6)**(1/2.4)-.055); A=srgb(C); MR=np.stack([AO,R,metal],-1); NR=n*.5+.5
dl=dial(S0*2); dl=dl.reshape(S0,2,S0,2,3).mean((1,3)); A[Y0:Y0+S0,X0:X0+S0]=dl; sub=n2[:S0,:S0]; MR[Y0:Y0+S0,X0:X0+S0]=np.stack([np.ones((S0,S0)),np.clip(.10+.10*ss(.3,1.6,sub)+.25*(scr[:S0,:S0]>.5),.05,.5),np.zeros((S0,S0))],-1); NR[Y0:Y0+S0,X0:X0+S0]=[.5,.5,1]
a,b,w_,h_=[int(q*SZ) for q in sb]; yy,xx=np.mgrid[0:h_,0:w_]; vv=yy/h_; web=.5+.5*np.sin(xx*2*np.pi/(SZ/4096*12))*np.sign(np.sin(yy*2*np.pi/(SZ/4096*24))); bh=ss(.0,.06,vv)*ss(1,.94,vv); q=np.array([.036,.039,.029]); g=np.gradient(web*1.2)
A[b:b+h_,a:a+w_]=srgb(np.clip(q*(.6+.55*web*bh+.15*n2[:h_,:w_])[...,None]+.02*ss(.5,1.5,n1[:h_,:w_])[...,None],.004,1)); MR[b:b+h_,a:a+w_]=np.stack([.6+.4*bh,np.full((h_,w_),.88),np.zeros((h_,w_))],-1); NR[b:b+h_,a:a+w_]=nrm(np.stack([-g[1]*.7*4096/SZ*.5,g[0]*.7*4096/SZ*.5,np.ones((h_,w_))],-1))*.5+.5
mb=(.765,.38,.225,.225); a,b,w_,h_=[int(q*SZ) for q in mb]; br=noise(40,41,3,.6,(14,1))[:h_,:w_]; ww=ss(.6,1.8,n2[:h_,:w_]+.4*nl[:h_,:w_]); base=mix(np.array([.055,.055,.057]),np.array([.34,.33,.31]),(ww*.7)[...,None])*(1+.05*br[...,None]); A[b:b+h_,a:a+w_]=srgb(np.clip(base,.004,1)); MR[b:b+h_,a:a+w_]=np.stack([np.ones((h_,w_)),np.clip(.40+.05*br-.10*ww,.1,1),np.full((h_,w_),1.)],-1); NR[b:b+h_,a:a+w_]=[.5,.5,1]
def watch():
    cx=-24.; HW=HL; near=np.abs(HW[:,0]-cx)<11; Q=HW[near]; cen=np.array([cx,(Q[:,1].min()+Q[:,1].max())/2,(Q[:,2].min()+Q[:,2].max())/2]); th=np.arctan2(Q[:,1]-cen[1],Q[:,2]-cen[2]); rr=np.hypot(Q[:,1]-cen[1],Q[:,2]-cen[2]); nt=72; T=np.linspace(-np.pi,np.pi,nt+1)
    rad=np.array([np.max(np.append(rr[np.abs(np.angle(np.exp(1j*(th-t))))<.10],0)) for t in T]); rad=np.convolve(np.r_[rad[-6:-1],rad,rad[1:6]],np.ones(5)/5,'same')[5:-5]+.7; parts=[]; ps=[]
    # strap: closed band, 20 mm wide, 1.5 thick
    prof=[(-10,.0,-1,0),(-10,1.1,-1,0),(-9.6,1.5,0,1),(9.6,1.5,0,1),(10,1.1,1,0),(10,.0,1,0)]; V=[];Nn=[];UV=[];I=[]
    for i,(ox,h,na,nr) in enumerate(prof):
        for j,t in enumerate(T): d=np.array([0,np.sin(t),np.cos(t)]); V.append(cen+[ox,0,0]+d*(rad[j]+h)); Nn.append(nrm(np.array([na*.8,0,0])+d*(nr+.35))); UV.append([sb[0]+sb[2]*(j/nt),sb[1]+sb[3]*np.clip((ox+10)/20,.02,.98)])
    for i in range(len(prof)-1):
        for j in range(nt): a=i*(nt+1)+j; I+=[[a,a+1,a+nt+1],[a+1,a+nt+2,a+nt+1]]
    ps.append(dict(P=np.array(V),N=np.array(Nn),uv=np.array(UV),I=np.array(I).ravel(),C=np.tile([.3,0,.2,1.],(len(V),1)),mat='x'))
    # case: lathe along +Z(local) placed radially on the palmar side (t=t0)
    t0=np.radians(12); d=np.array([0,np.sin(t0),np.cos(t0)]); r0=np.interp(t0,T,rad)+.9; X=np.array([0,-np.cos(t0),np.sin(t0)]); X=np.array([0.,np.cos(t0),-np.sin(t0)]); Rm=np.stack([X,np.cross(d,X),d],1); met=lambda p:p.update(uv=np.c_[mb[0]+mb[2]*(.05+.9*(p['uv'][:,0]/max(1e-6,np.ptp(p['uv'][:,0])))),mb[1]+mb[3]*(.05+.9*((p['uv'][:,1]-p['uv'][:,1].min())/max(1e-6,np.ptp(p['uv'][:,1]))))]) or p
    case=sh.lathe([(0,0),(0,16.5),(1.2,18.2),(6.2,18.6),(7.,18.0),(7.2,17.6),(7.3,18.3),(9.2,18.3),(9.9,17.4),(9.9,16.2),(9.2,15.6)],'x',56,28,.5,1.); ps.append(met(case))
    gl=sh.lathe([(9.2,15.7),(9.75,15.2),(10.05,10),(10.15,0)],'x',56,60,0,1.); p=gl['P']; gl['uv']=np.c_[uvA[0]+uvA[2]*(.5+p[:,0]/15.7/2),uvA[1]+uvA[2]*(.5-p[:,1]/15.7/2)]; gl['N']=nrm(np.array([0,0,1.])+.10*np.c_[p[:,:2]/15,np.zeros(len(p))]); ps.append(sh.fixwind(gl))
    # lugs along the strap direction (local ±X = around the wrist), crown on local +Y
    for sx in(-1,1):
        for sy in(-1,1): b=sh.box(9,3.2,5,1.,'x',.6,1.); ps.append(met(sh.xf(b,sh.ry(sx*24),[sx*18.2,sy*11.4,2.6])))
    cn=sh.lathe([(0,0),(0,2.6),(.4,3.)]+sh.knurl(.6,3.4,3.,7,.35)+[(3.7,2.7),(3.8,0)],'x',26,25,.6,1.); ps.append(met(sh.xf(cn,sh.rx(-90),[0,18.4,4.6])))
    for p in ps[1:]: p['P']=p['P']@Rm.T+cen+d*r0; p['N']=p['N']@Rm.T; sh.fixwind(p)
    o=sh.merge([sh.fixwind(p) for p in ps]); wt=AL[near][:,2:].mean(0); keep=np.argsort(-wt)[:4]; w4=np.zeros(len(wt)); w4[keep]=wt[keep]; w4/=w4.sum(); print('watch',len(o['P']),'v',len(o['I'])//3,'t radius',rad.min().round(1),rad.max().round(1),[JN[k] for k in keep]); return o,w4
# ───────── assemble both arms
R_=side_arm('R'); HR,FR,AR=R_; HR,NR_=sculpt(HR,FR); out=dict(P=[],N=[],uv=[],I=[],W=[],C=[]); base=0
def masks(H,s):
    r=np.random.default_rng(3 if s=='L' else 8); c=np.zeros((len(H),4)); c[:,3]=1; f=sum(np.sin(H@(r.normal(0,.05,3))+r.uniform(0,6)) for _ in range(5))/2; c[:,0]=np.clip(.16+.16*f,0,.45); c[:,1]=np.clip(.08*f,0,.2); return c
for s,(H_,F_,A_,N_) in {'L':(HL,FL,AL,NL),'R':(HR,FR,AR,NR_)}.items():
    P=H_/MM@B0+W0; N=N_@B0
    if s=='R': P=P*[-1,1,1]; N=N*[-1,1,1]; F_=F_[:,::-1]
    for k,v in dict(P=P,N=N,uv=A_[:,:2],I=F_.ravel()+base,W=A_[:,2:],C=masks(H_,s)).items(): out[k].append(v)
    base+=len(P)
wt,w4=watch(); 
for k,v in dict(P=wt['P']/MM@B0+W0,N=nrm(wt['N'])@B0,uv=wt['uv'],I=wt['I']+base,W=np.tile(w4,(len(wt['P']),1)),C=wt['C']).items(): out[k].append(v)
o={k:np.concatenate(v) for k,v in out.items()}; J=np.argsort(-o['W'],1)[:,:4]; w=np.take_along_axis(o['W'],J,1); o['W']=w/w.sum(1,keepdims=True); o['J']=J; np.savez('work/weapons/arms.npz',**o); os.makedirs('work/weapons/up',exist_ok=True)
print('arms total',len(o['P']),'v',len(o['I'])//3,'t'); tex={'alb':A,'mr':MR,'nrm':NR}
for k,v in tex.items(): Image.fromarray((np.clip(v,0,1)*255+.5).astype(np.uint8)).save(f'work/weapons/up/arms_{k}.png',compress_level=1)
sheet(o,src,'work/weapons/arms_look.png',{k:v.astype(np.float32) for k,v in tex.items()},exposure=1.5)
