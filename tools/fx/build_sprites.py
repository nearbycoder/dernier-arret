"""Procedural sprite layers: muzzle (4x4), blood (4x4), misc (8x8) + lens dirt → public/assets/fx. Everything original.
muzzle: RGB=A = sqrt(heat)   blood: R thickness, GB normal.xy, A coverage   misc: R luma, GB normal.xy, A coverage"""
import sys,os,numpy as np,cv2
from PIL import Image
sys.path.insert(0,os.path.join(os.path.dirname(__file__),'..')); import pack
OUT='public/assets/fx'; rs=np.random.default_rng
def fbm(n,seed,base=4,oct=5,gain=.5):
    r=rs(seed); o=np.zeros((n,n),np.float32); a=1.; t=0
    for i in range(oct):
        k=base*2**i
        if k>n: break
        g=r.random((k+3,k+3)).astype(np.float32); o+=a*cv2.resize(g,(int(n*(k+3)/k)+1,)*2,interpolation=cv2.INTER_CUBIC)[:n,:n]; t+=a; a*=gain
    return o/t
def samp(im,x,y): return cv2.remap(im.astype(np.float32),x.astype(np.float32),y.astype(np.float32),cv2.INTER_LINEAR,borderMode=cv2.BORDER_REFLECT)
def grid(n): v=(np.arange(n)+.5)/n*2-1; return np.meshgrid(v,v)
def ss(a,b,x): t=np.clip((x-a)/(b-a),0,1); return t*t*(3-2*t)
def nrm(h,k): 
    n=np.stack([-cv2.Sobel(h,-1,1,0,ksize=3),cv2.Sobel(h,-1,0,1,ksize=3)],-1)*k; return n/np.sqrt(1+(n**2).sum(-1,keepdims=True))
def save(name,o,role='linear',mx=2048):
    im=Image.fromarray((np.clip(o,0,1)*255+.5).astype(np.uint8),'RGBA'); open(f'{OUT}/{name}.bct','wb').write(pack.encode_mips(im,role,mx)); im.resize((1024,1024)).save(f'work/fx/{name}.png'); print(name)
# ── muzzle flash: burning gas = turbulent jets. Front views (0-7) and side views (8-15, bore at the left edge)
def muzzle(seed,side):
    n=512; r=rs(seed); X,Y=grid(n); w1=fbm(n,seed+1,5,5)-.5; w2=fbm(n,seed+2,5,5)-.5; f1=fbm(n,seed+3,16,4)-.5; f2=fbm(n,seed+4,16,4)-.5
    H=np.zeros((n,n),np.float32)
    if side:
        X=(X+1)/2; Y=Y+0.; k=X**.7; X=X+(w1*.25+f1*.07)*k; Y=Y+(w2*.55+f2*.2)*k
        L=r.uniform(.62,.86); wd=.05+.26*np.sin(np.clip(X/L,0,1)*np.pi)**.8*(1-X/L*.35); core=np.exp(-(np.abs(Y)/np.maximum(wd,.02))**2.2*1.6)*(1-ss(L*.6,L*1.05,X))
        H+=core*1.5*(1+1.4*np.exp(-((X-.10)/.07)**2)-.55*np.exp(-((X-.21)/.05)**2))
        for _ in range(r.integers(2,5)):    # brake / side jets, thrown up & down
            s=r.choice([-1,1]); a=s*r.uniform(.45,1.15); l=r.uniform(.25,.5); x0=r.uniform(.02,.1); u=(X-x0)*np.cos(a)+Y*np.sin(a); v=-(X-x0)*np.sin(a)+Y*np.cos(a); t=np.clip(u/l,0,1); H+=np.exp(-(v/(.015+.10*t))**2)*(1-t)**1.2*(u>0)*r.uniform(.5,1.1)
    else:
        R0=np.hypot(X,Y); X=X+(w1*.5+f1*.12)*R0**.6; Y=Y+(w2*.5+f2*.12)*R0**.6; R=np.hypot(X,Y); T=np.arctan2(Y,X)
        H+=np.exp(-(R/r.uniform(.13,.2))**1.6)*2.2+np.exp(-(R/r.uniform(.3,.42))**2)*.35
        m=r.integers(4,7); b=r.uniform(0,6.28)
        for i in range(m):
            a=b+i*2*np.pi/m+r.normal(0,.28); l=r.uniform(.4,.95)*(1 if i%2 else .75); d=np.abs((T-a+np.pi)%(2*np.pi)-np.pi); t=np.clip(R/l,0,1); wd=r.uniform(.05,.12)*(1-t)**.6+.012; H+=np.exp(-(np.sin(np.minimum(d,1.57))*R/wd)**2)*(1-t)**1.1*r.uniform(.5,1.2)*(d<1.57)
    rid=1-np.abs(fbm(n,seed+9,7,5)-.5)*4; rid2=1-np.abs(fbm(n,seed+10,18,4)-.5)*4; H*=np.clip(.45+.75*rid+.35*rid2,.12,2)
    H=np.clip(H-.035,0,None); gx,gy=grid(n); H*=(1-ss(.86,.99,np.abs(gy)))*(1-ss(.86,.99,gx))*(1 if side else 1-ss(.86,.99,-gx)); return np.sqrt(np.clip(H/2.2,0,1))
o=np.zeros((2048,2048,4),np.float32)
for i in range(16): o[i//4*512:i//4*512+512,i%4*512:i%4*512+512]=muzzle(100+i*17,i>=8)[...,None]
save('muzzle',o)
# ── blood: thin-film liquid height fields. 0-7 stringy sheets thrown sideways, 8-11 compact blobs, 12-15 fine droplet clouds
def blood(seed,kind):
    n=512; r=rs(seed); X,Y=grid(n); w=.10 if kind==0 else .05; X=X+(fbm(n,seed+1,4,4)-.5)*w*3; Y=Y+(fbm(n,seed+2,4,4)-.5)*w*3; F=np.zeros((n,n),np.float32)
    def ball(x,y,rd,a=1.): nonlocal F; d2=((X-x)**2+(Y-y)**2)/(rd*rd); F=F+a*np.exp(-d2*1.4)
    def strand(p,q,r0,r1,m=26,sag=0.):
        m=80
        for t in np.linspace(0,1,m): ball(p[0]+(q[0]-p[0])*t+np.sin(t*3.1)*sag,p[1]+(q[1]-p[1])*t+np.sin(t*2.3+seed)*sag,r0*(1-t)+r1*t+.45*r0*np.exp(-((t*4%1)-.5)**2*30)*r.uniform(.6,1),.30)
    if kind==0:
        for _ in range(r.integers(5,9)):
            y=r.normal(0,.3); a=r.normal(0,.35); l=r.uniform(.35,.95); x=r.uniform(-.75,-.1); q=(x+l*np.cos(a),y+l*np.sin(a)*.8); strand((x,y),q,r.uniform(.02,.05),r.uniform(.006,.016),30,r.normal(0,.07)); ball(q[0],q[1],r.uniform(.02,.05),1.3)
        ball(-.2,0,.16,.7); ball(-.05,.07,.11,.6)
        for _ in range(60): ball(r.uniform(-.8,.85),r.normal(0,.34),r.uniform(.006,.024),1.4)
    elif kind==1:
        ball(0,0,.22,1.6)
        for _ in range(7): a=r.uniform(0,6.28); d=r.uniform(.15,.42); ball(d*np.cos(a),d*np.sin(a),r.uniform(.05,.13),1.1)
        for _ in range(4): a=r.uniform(0,6.28); strand((0,0),(.7*np.cos(a),.7*np.sin(a)),.05,.012,24,.05)
        for _ in range(14): a=r.uniform(0,6.28); d=r.uniform(.4,.85); ball(d*np.cos(a),d*np.sin(a),r.uniform(.01,.035),1.4)
    else:
        for _ in range(230): d=abs(r.normal(0,.38)); a=r.uniform(0,6.28); ball(d*np.cos(a),d*np.sin(a),r.lognormal(-4.6,.55),1.5)
    cov=ss(.30,.46,F); h=np.sqrt(np.clip((F-.3)/1.0,0,1.4)); h=cv2.GaussianBlur(h.astype(np.float32),(0,0),1.0); gx,gy=grid(n); cov*=1-ss(.9,.99,np.maximum(abs(gx),abs(gy))); return np.clip(h/1.18,0,1),nrm(h,6.5),cov
o=np.zeros((2048,2048,4),np.float32); o[...,1:3]=.5
for i in range(16):
    h,nn,c=blood(500+i*7,0 if i<8 else 1 if i<12 else 2); s=np.s_[i//4*512:i//4*512+512,i%4*512:i%4*512+512]; o[s+(0,)]=h; o[s+(slice(1,3),)]=nn*.5+.5; o[s+(3,)]=c
save('blood',o)
# ── misc 8x8 @256: row0 ceramic shards, row1 glass shards, row2 wood splinters / concrete chips, row3 dust puffs (soft), row4 splash crown frames, row5 ripple/ring/glow/fly, row6 paper, row7 soft discs
C=256; o=np.zeros((2048,2048,4),np.float32); o[...,1:3]=.5
def put(r,c,l,n,a): s=np.s_[r*C:r*C+C,c*C:c*C+C]; o[s+(0,)]=l; o[s+(slice(1,3),)]=n*.5+.5; o[s+(3,)]=a
def poly(r,m,asp,jag=.0,seed=0):
    a=np.sort(r.uniform(0,6.283,m)); 
    while np.diff(np.r_[a,a[0]+6.283]).max()>2.7: a=np.sort(r.uniform(0,6.283,m))
    p=np.stack([np.cos(a)*r.uniform(.55,.9,m),np.sin(a)*r.uniform(.55,.9,m)*asp],-1); im=np.zeros((C,C),np.uint8); cv2.fillPoly(im,[((p+1)/2*C).astype(np.int32)],255); d=cv2.distanceTransform(im,cv2.DIST_L2,5)/C
    if jag: x,y=np.meshgrid(np.arange(C),np.arange(C)); f=(fbm(C,seed,6,5)-.5)*jag*C; g=(fbm(C,seed+1,6,5)-.5)*jag*C; d=samp(d,x+f,y+g)
    return d
flat=np.zeros((C,C,2),np.float32)
for i in range(8):
    r=rs(900+i); d=poly(r,r.integers(4,7),r.uniform(.45,.95),.10,i*5+1); a=ss(.004,.012,d); bev=np.clip(d/.05,0,1); glaze=poly(rs(900+i),4,.7)*0+1; brk=ss(.0,.07,d+(fbm(C,i+40,6,4)-.5)*.09); l=np.where(brk>.5,.92,.52+.25*fbm(C,i+60,30,3)); put(0,i,l*(.9+.1*fbm(C,i,5,3)),nrm(cv2.GaussianBlur(bev.astype(np.float32),(0,0),2),4),a)
    d=poly(r,r.integers(3,6),r.uniform(.3,.9)); a=ss(.003,.009,d); e=1-ss(.0,.035,d); put(1,i,.25+.75*e,nrm(cv2.GaussianBlur((d*4).astype(np.float32),(0,0),6),5),a*(.35+.65*e))
    d=poly(r,r.integers(5,9),r.uniform(.12,.22) if i<4 else r.uniform(.6,1),.16,i*7+3); a=ss(.004,.014,d); gy=grid(C)[1]; tex=fbm(C,i+80,4,5) if i>3 else fbm(C,i+80,4,5)*.5+.5*(np.sin(gy*90+fbm(C,i,3,3)*14)*.5+.5); put(2,i,.35+.5*tex,nrm((np.clip(d*7,0,1)+tex*.25).astype(np.float32),3),a)
    X,Y=grid(C); R=np.hypot(X+(fbm(C,i*3+200,4,5)-.5)*.9,Y+(fbm(C,i*3+201,4,5)-.5)*.9); a=np.clip(1.05-R*1.35,0,1)**1.3*np.clip(fbm(C,i*3+202,4,6,.6)*2.3-.45,0,1.2); a*=1-ss(.75,.98,np.hypot(X,Y)); put(3,i,.5+.3*(fbm(C,i+300,8,4)-.5),nrm(cv2.GaussianBlur(a.astype(np.float32),(0,0),4),14),np.clip(a,0,1))
    # splash crown: ballistic droplets & sheet from an impact, 8 frames, bottom = surface
    q=rs(1200); t=(i+.6)/8; F=np.zeros((C,C),np.float32); X,Y=grid(C); Y=1-(Y+1)/2
    for k in range(70):
        a=q.normal(0,.42); v=q.uniform(.7,2.1); x=np.sin(a)*v*t*.75; y=np.cos(a)*v*t-2.3*t*t; rr=q.uniform(.012,.045)*(1-.55*t)
        if y>-.02: dx=np.cos(a)*v-4.6*t; F+=1.4*np.exp(-(((X-x)/rr)**2+((Y-y)/(rr*(1+1.6*abs(dx)*(1-t)*.6)))**2))
    F+=.8*np.exp(-((np.abs(X)-t*.45)/.05)**2)*np.clip(1-Y/(.5*np.sin(np.pi*min(1,t*1.15))+.02),0,1)*(fbm(C,900,10,3)>.42); a=ss(.25,.6,F); put(4,i,a,nrm(cv2.GaussianBlur(np.clip(F,0,1.5),(0,0),1.5),5),a)
X,Y=grid(C); R=np.hypot(X,Y)
for i in range(4): t=(i+1)/4; ring=np.exp(-((R-.8*t)/.05)**2)+.6*np.exp(-((R-.55*t)/.04)**2); put(5,i,.5,nrm(ring.astype(np.float32),5),np.clip(ring*(1-t*.6),0,1)*(R<.97))
put(5,4,1,flat,np.clip(np.exp(-(R/.12)**2)+.25*np.exp(-(R/.4)**2)-.01,0,1)*(R<.95))           # spark glow
put(5,5,1,flat,(np.exp(-(Y/.10)**2)*(1-ss(.5,.98,np.abs(X)))))                                  # streak
for i in range(2): wing=np.exp(-(((np.abs(X)-.35)/.32)**2+((Y+(.25 if i else -.05))/.13)**2)); body=np.exp(-((X/.13)**2+(Y/.3)**2)); put(5,6+i,np.where(body>.4,.06,.35),flat,np.clip(ss(.35,.5,body)+ss(.35,.7,wing)*.35,0,1))
for i in range(8):
    r=rs(1500+i); d=poly(r,r.integers(4,6),r.uniform(.7,1.),.05,i*11+7); a=ss(.003,.009,d); l=.78+.12*fbm(C,i+400,4,4); 
    for y in range(20,236,9): l[y:y+4]=np.where(fbm(C,i*50+y,40,1)[y:y+4]>.38,l[y:y+4]*.45,l[y:y+4])
    put(6,i,l,nrm((fbm(C,i+500,3,3)).astype(np.float32),7),a)
    p=[2.,1.3,.8,3.,1.,1.,1.,1.][i]; put(7,i,1,flat,np.clip(1-R,0,1)**p)
save('misc',o)
# ── lens dirt: R = smudges/grease, G = dust specks & scratches (both only visible against strong light)
n=1024; X,Y=grid(n); g=np.clip(fbm(n,1,3,6,.55)-.42,0,1)*2.2; x,y=np.meshgrid(np.arange(n),np.arange(n)); wipe=samp(fbm(n,3,4,4),x*.35+y*.12,y*2.2-x*1.1); g*=.45+.9*wipe; spot=np.zeros((n,n),np.float32); r=rs(5)
for _ in range(520): cv2.circle(spot,(int(r.integers(n)),int(r.integers(n))),int(max(1,r.lognormal(.75,.7))),float(r.uniform(.15,1)),-1,cv2.LINE_AA)
for _ in range(16): p=r.integers(0,n,2); a=r.uniform(0,6.28); l=r.uniform(20,120); cv2.line(spot,tuple(int(v) for v in p),(int(p[0]+l*np.cos(a)),int(p[1]+l*np.sin(a))),float(r.uniform(.2,.6)),1,cv2.LINE_AA)
for _ in range(36):  # dried drops: bright rim
    c=(int(r.integers(n)),int(r.integers(n))); rd=int(r.uniform(5,26)); cv2.circle(spot,c,rd,float(r.uniform(.15,.4)),max(1,rd//6),cv2.LINE_AA)
spot=cv2.GaussianBlur(spot,(0,0),1.1); o=np.zeros((n,n,4),np.float32); o[...,0]=np.clip(g,0,1); o[...,1]=np.clip(spot,0,1); o[...,3]=1; save('lensdirt',o,'linear',1024)
