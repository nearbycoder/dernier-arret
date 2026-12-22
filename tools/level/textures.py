"""Procedural hero textures (bevelled métro tiles + trim) → work/level/tex. ~10 s."""
import numpy as np, cv2, os, sys
from lib import W
rng=np.random.default_rng(7); O=f'{W}/tex'; os.makedirs(O,exist_ok=True); N=2048
def pn(sc,seed,oct=4):  # periodic noise 0..1
    r=np.zeros((N,N),np.float32); a=1; t=0; g=np.random.default_rng(seed)
    for o in range(oct):
        k=int(sc*2**o); n=g.random((k,k),np.float32); n=np.pad(n,2,mode='wrap'); f=cv2.resize(n,(int(N*(k+4)/k),)*2,interpolation=cv2.INTER_CUBIC); e=int(round(2*N/k)); r+=a*f[e:e+N,e:e+N]; t+=a; a*=.55
    r/=t; return np.clip((r-r.mean())/(r.std()*4)+.5,0,1)
def ss(a,b,x): t=np.clip((x-a)/(b-a),0,1); return t*t*(3-2*t)
def lin(c): c=np.array(c,np.float32)/255; return np.where(c<.04045,c/12.92,((c+.055)/1.055)**2.4)
def crackle(cells,seed,w):  # periodic voronoi edges
    g=np.random.default_rng(seed); k=cells; y,x=np.mgrid[0:N,0:N].astype(np.float32)*k/N; wx=(pn(12,seed+5)-.5)*1.1; wy=(pn(12,seed+6)-.5)*1.1; x=x+wx; y=y+wy; pts=g.random((k,k,2),np.float32); ix,iy=np.floor(x).astype(int),np.floor(y).astype(int); d1=np.full((N,N),9.,np.float32); d2=d1.copy()
    for a in(-1,0,1):
        for b in(-1,0,1):
            q=pts[(iy+a)%k,(ix+b)%k]; d=np.hypot(ix+b+q[...,0]-x,iy+a+q[...,1]-y); m=d<d1; d2=np.where(m,d1,np.minimum(d2,d)); d1=np.where(m,d,d1)
    return 1-ss(0,w,d2-d1)
def save(name,alb,h,rough,ao,metal=0,px=1200/N,ns=1.):
    s=lambda x:np.where(x<=.0031308,x*12.92,1.055*np.clip(x,0,1)**(1/2.4)-.055)
    gy,gx=np.gradient(h); hp=np.pad(h,1,mode='wrap'); gx=(hp[1:-1,2:]-hp[1:-1,:-2])/2; gy=(hp[2:,1:-1]-hp[:-2,1:-1])/2
    n=np.stack([-gx/px*ns,gy/px*ns,np.ones_like(h)],-1); n/=np.linalg.norm(n,axis=-1,keepdims=True)
    w=lambda f,a:cv2.imwrite(f'{O}/{name}_{f}.png',(np.clip(a,0,1)[...,::-1]*255+.5).astype(np.uint8),[cv2.IMWRITE_PNG_COMPRESSION,2])
    w('diff',s(alb)); w('nor',n*.5+.5); w('arm',np.stack([ao,rough,np.full_like(h,metal)],-1))
def tiles(name,rows,flat=()):
    """rows: 16 × dict(col,jit,grime,crack,chip)"""
    tw,th=N//8,N//16; y,x=np.mgrid[0:N,0:N]; tx,ty=x//tw,(N-1-y)//th; u,v=(x%tw)/tw*150,((N-1-y)%th)/th*75   # mm in tile, v up
    wob=(pn(24,1)-.5)*1.2; ed=np.minimum(np.minimum(u,150-u),np.minimum(v,75-v))-1.3+wob*.5   # distance to edge (grout half-width 1.3mm)
    R=lambda k:rng.random((16,8))[ty,tx].astype(np.float32) if k else 0
    g=lambda key:np.array([r[key] for r in rows],np.float32)[ty]
    fl=np.isin(ty,list(flat)); bev=np.where(fl,2.5,11.); top=ss(0,1,np.clip(ed/bev,0,1))*.35+np.clip(ed/bev,0,1)*.65
    h=top*np.where(fl,1.6,4.6)+(R(1)-.5)*.9; h+=((u-75)*(R(1)-.5)*.018+(v-37)*(R(1)-.5)*.03)+(pn(10,3)-.5)*.25; tile=ss(-.25,.35,ed)
    fine=pn(160,4); mid=pn(28,5); low=pn(6,6); grout=-.8+(fine-.5)*.7
    # biscuit chips on edges & corners
    cn=pn(30,8,5); chip=ss(.0,.05,cn-(.80-g('chip')*.33)-np.clip(ed/40,0,.35)*1.)*tile
    # through cracks per tile (random line w/ noise)
    a=R(1)*3.1416; off=(R(1)-.5)*50; dl=abs((u-75)*np.sin(a)+(v-37)*np.cos(a)-off+(pn(40,9)-.5)*22); has=R(1)<g('crack'); crk=np.where(has,1-ss(.25,.9,dl),0)*tile
    cz=crackle(110,11,.05)*ss(.45,.75,pn(9,12))*.8*tile   # crazing
    H=np.where(tile>0,h*tile+grout*(1-tile),grout); H-=chip*(1.5+fine*1.4); H-=crk*.8; H+=has*np.sign((u-75)*np.sin(a)+(v-37)*np.cos(a)-off)*.12
    col=np.stack([np.stack([lin(r['col'])])[0] for r in rows])[ty]; j=(R(1)-.5)*g('jit'); yel=(R(1)**2)*g('jit')*1.5
    alb=col*(1+j[...,None]*.5)*np.stack([1-yel*.10,1-yel*.22,1-yel*.62],-1); alb*=(.94+.12*mid)[...,None]
    dirt=lin((62,52,40)); soot=lin((30,27,24)); bis=lin((186,160,126))
    mixc=lambda A,c,t:A*(1-t[...,None])+c*t[...,None]
    gr=g('grime'); alb=mixc(alb,lin((120,95,62)),cz*(.25+gr*.4))
    film=np.clip(gr*(.25+1.0*ss(.35,.75,low*.5+mid*.5))+ss(6,0,ed)*(.12+gr*.55)+ss(20,0,v)*gr*.25,0,.95); alb=mixc(alb,dirt,film*.85)
    sp=ss(.93,1.,pn(230,14,2)+.10*(low-.5))*(.10+gr*.8); alb=mixc(alb,soot,sp)
    alb=mixc(alb,bis*(.7+.5*fine)[...,None],chip*.92); alb=mixc(alb,soot,crk*.85)
    galb=lin((112,100,84))*(.55+.7*mid)[...,None]*(1-gr*.5)[...,None]; alb=alb*tile[...,None]+galb*(1-tile[...,None])
    rough=.09+.10*mid+film*.55+cz*.15; rough=np.clip(np.maximum(rough,chip*.9)+crk*.4+sp*.3,.06,.95); rough=rough*tile+.93*(1-tile)
    ao=np.clip(.55+.45*tile*ss(-1,5,ed)+.2*tile,0,1)*(1-crk*.4)
    save(name,alb,H,rough,ao)
W_=lambda col,jit=.25,grime=.12,crack=.04,chip=.05:dict(col=col,jit=jit,grime=grime,crack=crack,chip=chip)
iv=(226,227,223)
tiles('tile_white',[W_(iv,.10,.07,.03,.04)]*5+[W_((221,220,210),.18,.14,.08,.08)]*3+[W_((214,206,182),.32,.30,.1,.12)]*2+[W_((186,180,164),.3,.85,.15,.2)]*2+[W_(iv,.14,.22,.75,.5)]*3+[W_((206,200,182),.3,.65,.8,.8)])
bl=(24,52,120); br=(112,62,26); bk=(38,36,36); gn=(36,70,58)
tiles('tile_trim',[W_(bl,.5,.15)]*3+[W_(bl,.5,.5,.5,.5)]+[W_(br,.5,.15)]*3+[W_(br,.5,.5,.5,.6)]+[W_(bk,.6,.3,.2,.3)]*4+[W_((205,204,194),.2,.35,.2,.25)]*3+[W_(gn,.5,.3,.2,.3)],flat=(8,9,10,11,12,13,14))
# bedding mortar with ghost grid of the lost tiles (running bond, 8×16 cells)
y,x=np.mgrid[0:N,0:N]; th=N//16; tw=N//8; ty=(N-1-y)//th; xx=(x+(ty%2)*tw//2)%N; tx=xx//tw; u,v=(xx%tw)/tw*150,((N-1-y)%th)/th*75; ed=np.minimum(np.minimum(u,150-u),np.minimum(v,75-v))+(pn(40,51)-.5)*3
rn=rng.random((16,8)).astype(np.float32)[ty,tx]; f=pn(140,52); m=pn(22,53,5); l=pn(5,54); rid=ss(4.,1.2,ed)*ss(.25,.6,pn(14,55)+.15); comb=np.sin((v+(m-.5)*8)*2*np.pi/9.+rn*6)*.5*ss(.35,.65,pn(8,56)); blob=ss(.62,.72,pn(16,57,5))
h=(rn-.5)*1.2+comb*.7+rid*3.4+(m-.5)*5+(f-.5)*1.2-blob*3.5; c=lin((150,143,131))*(.72+.5*m)[...,None]*(.9+.25*(rn-.5))[...,None]; c=c*(1-blob*.35)[...,None]+rid[...,None]*lin((178,172,160))*.25; c=c*(1-ss(.55,.9,l)*.35)[...,None]; save('mortar',c,h,.86+.1*f,np.clip(1-blob*.3-(1-rid)*.12,0,1))
# worn yellow edge paint (0.6 m tile)
w=pn(9,61,6)*.55+pn(60,62)*.45; pt=1-ss(.50,.60,w+ss(.4,.8,pn(4,63))*.12); con=lin((118,115,108))*(.7+.6*pn(90,64))[...,None]; yl=lin((196,150,34))*(.55+.5*pn(18,65))[...,None]; d=pn(12,66); yl=yl*(1-ss(.45,.85,d)*.6)[...,None]
save('strip',con*(1-pt[...,None])+yl*pt[...,None],pt*.5+pn(200,67)*.6,.88-pt*.3+d*.1,np.ones_like(pt),px=600/N)
