"""Parametric 1970s-style steel-wheel métro car (fictional Ligne 0). Blender axes: x across, y along (cab at +y), z up, floor z=0."""
import numpy as np, math
from meshlib import *
from layout import uv as LU, R as LR, bay, SEG
XW,XI=1.20,1.10; HL=7.5; DOORS=[-6,-2,2,6]; DW,DH=1.3,1.95; WINS=[b+s*.64 for b in(-4,0,4) for s in(-1,1)]; WW,WH,WZ=1.12,.90,1.36; ZS0,ZJ=-.20,1.97; FZ=0.
# ---------- body cross-section
def _prof():
    p=[(1.150,ZS0),(1.180,-.05),(1.196,.25),(1.20,.7),(1.198,1.0),(1.188,1.5),(1.172,1.85),(1.165,ZJ)]; p=np.array(p); z=np.linspace(ZS0,ZJ,120); x=np.interp(z,p[:,1],p[:,0]); k=np.ones(15)/15; x2=np.convolve(np.pad(x,7,'edge'),k,'valid')
    t=np.linspace(0,np.pi/2,90)[1:]; n=2.7; xr=1.165*np.cos(t)**(2/n); zr=ZJ+(2.45-ZJ)*np.sin(t)**(2/n); xr[-1]=0
    P=np.r_[np.c_[x2,z],np.c_[xr,zr]]; s=np.r_[0,np.cumsum(np.linalg.norm(np.diff(P,axis=0),axis=1))]; return P,s
PROF,PS=_prof(); SJ=float(np.interp(ZJ,PROF[:120,1],PS[:120])); STOP=PS[-1]
def sofz(z): return np.interp(z,PROF[:,1],PS)
def pxz(s): return np.interp(s,PS,PROF[:,0]),np.interp(s,PS,PROF[:,1])
def xofz(z): return np.interp(z,PROF[:,1],PROF[:,0])
OUT=np.r_[PROF,PROF[::-1][1:]*[-1,1]]  # full outline open at the bottom (CCW seen from +y? x>0 up over to x<0)
def edged(P):
    a=OUT[:-1:2]; b=OUT[1::2]; n=min(len(a),len(b)); a=OUT[:-1]; b=OUT[1:]; d=b-a; r=np.full(len(P),9.)
    for i in range(0,len(P),400):
        q=P[i:i+400]; t=np.clip(((q[:,None]-a)*d).sum(-1)/np.maximum(1e-12,(d*d).sum(-1)),0,1); r[i:i+400]=np.linalg.norm(q[:,None]-(a+t[...,None]*d),axis=-1).min(1)
    return r
RC,RE=.13,.06
def ycab(x,z): return HL-.11*np.maximum(0,z-.95)-.09*(np.abs(x)/1.2)**2.4
def ycabedge(z): return ycab(xofz(z),z)-RC
# ---------- interior section
CE=np.array([(XI,1.97),(1.075,2.005),(.885,2.155),(.80,2.178),(.5,2.225),(0,2.262)]); CES=np.r_[0,np.cumsum(np.linalg.norm(np.diff(CE,axis=0),axis=1))]
def cxz(t): return np.interp(t,CES,CE[:,0]),np.interp(t,CES,CE[:,1])
def half(y,sd): return 0 if y*sd>=0 else 1
def uvside(P,sd,h,reg='side',v0=0.,hh=None):
    """(y,s)→uv. region h0: car half with y*sd>=0"""
    y=P[:,0]*sd; u=y if (h if hh is None else hh)==0 else y+HL; r=reg+str(h); return np.stack(LU(r,np.clip(u,0,HL) if False else u,P[:,1]+v0),1)
class Car(Builder):
    def __init__(s,cfg,seed):
        super().__init__(seed); s.c=cfg; s.scale=dict(steel=.6,rubber=.4,under=1.0,rust=1.0,grp=.8,insul=.5,wood=.6,cable=.3,paint_w=.8,alu=.6); s.lights=[]
        s.L=cfg.get('L',.3); s.wreck=s.diet=cfg['wreck']; s.info=dict(doors=[],windows=[])
        s.shell(); s.front(); s.endwall(); s.liner(); s.doors(); s.windows(); s.furniture(); s.lighting(); s.cab(); s.under(); s.dressing()
    # ===== exterior skin
    def shell(s):
        s.grp='exterior'
        for sd in(1,-1):
            for a0,b0 in SEG: # 4 m modules, seams fall on the window pillars
                cabend=b0==8; a,b=max(a0,-HL+RE),min(b0,HL); sr=np.linspace(0,SJ,9); e=ycabedge(pxz(sr)[1]) if cabend else np.full(9,b); loop=np.r_[np.c_[e,sr],np.c_[np.full(9,a),sr[::-1]]]; holes=[]
                for d in DOORS:
                    if a<d<b: holes.append(rrect(d,(sofz(-.02)+sofz(DH))/2,DW,sofz(DH)-sofz(-.02),.05,3))
                for w in WINS:
                    if a<w<b: holes.append(s.winloop(w,sofz))
                if cabend and s.c.get('cabside',1): holes.append(rrect(7.03,sofz(1.42),.36,.80,.07,4))
                fn=lambda V,sd=sd:np.stack([sd*pxz(V[:,1])[0],V[:,0],pxz(V[:,1])[1]],1)
                def uvf(V,sd=sd): k,u=bay(V[:,0],sd); return np.stack(LU(f'side{k}',u,V[:,1]),1)
                s.surf(fn,loop,holes,'ext',uvf,L=(s.L,s.L*.8),dirv=(sd,0,0),maskfn=s.mext)
            for h in(0,1):
                pos=(h==0)==(sd>0)
                # roof half
                t=np.r_[np.linspace(SJ,SJ+.55,9),np.linspace(SJ+.6,STOP,5)]; ny=int(7.5/max(.3,s.L)); G=[]
                U=[]
                for q in t:
                    x,z=pxz(q); ye=(ycab(x,z)-RC) if pos else -HL+RE; yy=np.linspace(0,ye,ny); G.append(np.c_[np.full(ny,sd*x),yy,np.full(ny,z)]); U.append(np.c_[yy,np.full(ny,(q-SJ)*(1 if sd>0 else -1))])
                G=np.array(G); s.grid(G,'roof',uv=np.array(U),dirv=(sd*.5,0,1),smooth=50,masks=s.mext(None,G.reshape(-1,3)))
                # cantrail gutter
                yy=np.linspace(.0,ycabedge(ZJ)-.02 if pos else -HL+.08,14); x=xofz(ZJ); s.sweep(np.c_[np.full(14,sd*(x+.004)),yy,np.full(14,ZJ+.008)],[(-.012,-.004),(.012,-.004),(.014,.018),(.004,.018),(-.006,.008),(-.012,.008)],'ext_trim' if 0 else 'steel',up=(0,0,1),capsok=True)
        # roof vents and conduits
        for y in(-5.2,-2.4,.6,3.4,5.6):
            s.box((0,y,2.452),(.62,.9,.05),'under',b=.02); 
            for k in range(6): s.box((0,y-.36+k*.145,2.485),(.54,.03,.03),'under',b=.006)
        s.tube(fillet([(.55,-7.2,2.36),(.55,6.6,2.36)],.05),.014,'under',n=6)
        # livery door-side grab rails
    def mext(s,V,P): 
        g=np.clip(.75-P[:,2]*.9,0,1)*.7+.15; g+=np.clip((P[:,2]-2.0)*1.4,0,.5); return np.c_[g,np.zeros(len(P)),np.clip(.25-P[:,2],0,1)*.6+.1]
    def winloop(s,w,f=lambda z:z,grow=0.):
        z0,z1=WZ-WH/2-grow,WZ+WH/2+grow; a,b=float(f(z0)),float(f(z1)); return rrect(w,(a+b)/2,WW+2*grow,b-a,.10+grow,5)
    # ===== cab face
    def front(s):
        s.grp='exterior'; o=OUT[::1]; k=[0,20,45,70,95,119]+list(range(121,208,5))+[208]; q=PROF[k]; o=np.r_[q,q[::-1][1:]*[-1,1]]; o=densify(o,.2)  # closed by the bottom edge
        def fn(V):
            x,z=V[:,0],V[:,1]; d=np.minimum(edged(V),RC); y=ycab(x,z)-RC+np.sqrt(np.maximum(0,RC**2-(RC-d)**2)); return np.stack([x,y,z],1)
        ring=[]
        for d in(.012,.035,.07,.11): ring.append(inset(densify(o,.09),d))
        ws=rrect(0,1.535,2.06,1.09,.17,6); H=[ws]+[rrect(sx*.70,.60,.44,.19,.08,4) for sx in(-1,1)]
        s.front_fn=fn; s.ws=ws
        if s.c['cabopen']: H=[rect(-.62,-.02,.62,2.06)]+[rrect(sx*.86,1.535,.34,1.05,.12,5) for sx in(-1,1)]
        s.surf(fn,o,H,'ext2',lambda V:np.stack(LU('front',1.21-V[:,0],V[:,1]+.22),1),L=min(s.L,.16),steiner=np.concatenate(ring),dirv=(0,1,0),maskfn=s.mext,smooth=50)
        if not s.c['cabopen']:
            f3=lambda d:np.array([fn(np.array([p]))[0]+[0,d,0] for p in ws]); s.gasket(f3(.0),(0,1,0),.022,'rubber')
            g=inset(ws,.01); s.glasspane(lambda V,d:fn(V)-np.stack([0*V[:,0],.012+d+0*V[:,0],0*V[:,0]],1),g,s.c['ws'],lambda V:np.stack(LU('pane1' ,(V[:,0]+1.03)/2.06*1.2,(V[:,1]-.99)/1.09*.96),1),out=(0,1,0),L=.2)
            for sx in(-1,1): # wipers
                b=fn(np.array([[sx*.35,.97]]))[0]; t=fn(np.array([[sx*.62,1.62]]))[0]; s.tube([b+[0,.03,0],(b+t)/2+[0,.055,0],t+[0,.035,0]],.007,'black',n=6); s.box((b+t)/2+A([sx*.09,.03,.18]),(.012,.02,.62),'rubber',b=.003,R=rotm((0,1,0),sx*18)); s.lathe([(0,0),(.03,0),(.03,.03),(.018,.04),(0,.04)],'black',b,(0,1,0),12)
        # light clusters
        for sx in(-1,1):
            c=fn(np.array([[sx*.70,.60]]))[0]; loop=rrect(sx*.70,.60,.44,.19,.08,4); P=np.array([fn(np.array([p]))[0] for p in loop]); s.gasket(P,(0,1,0),.012,'steel')
            s.surf(lambda V:fn(V)-[0,.045,0],loop,[],'black',L=None,dirv=(0,1,0)); s.reveal(P,P-[0,.045,0],'black',c)
            for dx,mat in((.10,'lamp_white'),(-.10,'lamp_red')):
                q=fn(np.array([[sx*.70+sx*dx,.60]]))[0]-[0,.05,0]; s.lathe([(0,.030),(.03,.028),(.055,.018),(.066,.006)],mat,q,(0,1,0),20); s.lathe([(.064,0),(.064,.026),(.070,.032),(.078,.030),(.080,0)],'steel',q,(0,1,0),20)
        # bumper beam with anticlimber ribs + coupler
        yb=ycab(0,0)-.02
        for i,z in enumerate((-.30,-.24,-.18)): s.box((0,yb-.02,z),(1.7,.16,.028),'under',b=.008)
        s.box((0,yb-.09,-.25),(1.75,.10,.2),'under',b=.01)
        s.coupler(yb,1)
    def coupler(s,y,sg):
        s.grp='under'; z=-.42; s.tube([(0,y-sg*.9,z),(0,y+sg*.02,z)],.055,'under',n=12); s.box((0,y+sg*.10,z),(.30,.20,.30),'under',b=.02); s.box((0,y+sg*.215,z),(.24,.04,.24),'steel',b=.01); s.lathe([(0,.07),(.03,.06),(.05,0)],'steel',(-.06,y+sg*.235,z),(0,sg,0),12)
        for x in(-.2,.2): s.tube(fillet([(x,y-sg*.05,-.25),(x*1.2,y+sg*.14,-.33),(x*1.15,y+sg*.10,-.62),(x*.7,y-sg*.05,-.66)],.08),.02,'rubber',n=8)
        s.grp='exterior'
    # ===== passenger end
    def endwall(s):
        s.grp='exterior'; k=[0,20,45,70,95,119]+list(range(121,208,6))+[208]; q=PROF[k]; o=densify(np.r_[q,q[::-1][1:]*[-1,1]],.25); w=.42 if not s.wreck else .58
        def fn(V): d=np.minimum(edged(V),RE); return np.stack([V[:,0],-HL+RE-np.sqrt(np.maximum(0,RE**2-(RE-d)**2)),V[:,1]],1)
        H=[rrect(0,.965,2*w,1.97,.05,3)]+[rrect(sx*(.86 if s.wreck else .80),1.36,.34 if s.wreck else .46,.86,.08,4) for sx in(-1,1)]
        ring=np.concatenate([inset(densify(o,.12),d) for d in(.012,.035,.055)])
        s.surf(fn,o,H,'ext2',lambda V:np.stack(LU('end',V[:,0]+1.21,V[:,1]+.22),1),L=.25,steiner=ring,dirv=(0,-1,0),maskfn=s.mext)
        # inner face + reveals
        yi=-HL+.09; io=np.array([(XI,0),(XI,1.97),(.885,2.155),(.5,2.225),(0,2.262),(-.5,2.225),(-.885,2.155),(-XI,1.97),(-XI,0)]); H2=[np.array([(w,0.0),(w,1.95),(-w,1.95),(-w,0.0)])]
        ho=np.array([(XI,0),(XI,1.97),(.885,2.155),(.5,2.225),(0,2.262),(-.5,2.225),(-.885,2.155),(-XI,1.97),(-XI,0),(-w,0),(-w,1.95),(w,1.95),(w,0)]); s.grp='interior'
        s.surf(lambda V:np.stack([V[:,0],np.full(len(V),yi),V[:,1]],1),ho,H[1:],'int',lambda V:np.stack(LU('wall1',1.2+V[:,0]*.98,np.minimum(V[:,1],1.975)),1),L=.3,dirv=(0,1,0),maskfn=s.mint)
        for lp in H[1:]:
            a=np.c_[lp[:,0],np.full(len(lp),-HL),lp[:,1]]; b=a+[0,.09,0]; s.reveal(a,b,'grp',(a+b).mean(0)/2); s.gasket(a,(0,-1,0),.014,'rubber'); s.gasket(b,(0,1,0),.02,'steel'); g=inset(lp,.004); st='broken' if s.wreck else 'cracked'
            s.glasspane(lambda V,d:np.stack([V[:,0],np.full(len(V),-HL+.02+d),V[:,1]],1),g,st,lambda V,c=lp.mean(0):np.stack(LU('pside',V[:,0]-c[0]+.3,(V[:,1]-c[1])*.5+.22),1),out=(0,-1,0))
        dl=[(w,-HL),(w,yi)]
        for sx in(-1,1): s.box((sx*(w+.012),-HL+.045,.975),(.03,.11,1.96),'steel',b=.005); s.box((sx*(w-.006),-HL-.004,.975),(.022,.03,1.95),'rubber',b=.006)
        s.box((0,-HL+.045,1.962),(2*w+.05,.11,.03),'steel',b=.005); s.box((0,-HL+.04,.004),(2*w,.13,.014),'steel',b=.004)
        if not s.wreck: # communication door, swung open into the car against the wall
            hx=.42; Rm=rotm((0,0,1),-97); s.at(Rm,(hx-.01,yi+.03,0)); 
            fn2=lambda V,d:np.stack([V[:,0],-d+0*V[:,0],V[:,1]],1); s.plate(fn2,rect(-.80,.015,0,1.93),[rrect(-.40,1.38,.50,.80,.07,4)],.034,('grp','steel','grp'),out=(0,1,0)); 
            s.glasspane(lambda V,d:np.stack([V[:,0],-.014-d+0*V[:,0],V[:,1]],1),rrect(-.40,1.38,.51,.81,.07,4),'intact',lambda V:np.stack(LU('pside',V[:,0]+.7,(V[:,1]-1.0)*.5),1),out=(0,1,0)); s.gasket(np.array([(p[0],.002,p[1]) for p in rrect(-.40,1.38,.50,.80,.07,4)]),(0,1,0),.012,'rubber')
            s.tube(fillet([(-.74,.0,.95),(-.74,.05,.95),(-.74,.05,1.15),(-.74,.0,1.15)],.03),.009,'steel'); s.at(None,None)
        s.grp='exterior'; s.coupler(-HL,-1)
        # end grab irons + cables
        for sx in(-1,1): s.tube(fillet([(sx*.62,-HL,.75),(sx*.62,-HL-.07,.75),(sx*.62,-HL-.07,1.7),(sx*.62,-HL,1.7)],.05),.013,'steel',n=8)
    def gasket(s,loop3,out,w,mat,h=None):
        """rubber/alu profile round a closed 3D loop: straddles the cut edge"""
        h=h or w*.55; prof=[(-w,-.002),(-w*.85,h*.7),(-w*.35,h),(w*.35,h),(w*.8,h*.7),(w,-.002)]
        out=A(out,float); L=np.asarray(loop3); T=nrm(np.roll(L,-1,0)-np.roll(L,1,0)); S=np.cross(T,out); P=L[:,None]+A(prof)[None,:,0:1]*nrm(S)[:,None]+A(prof)[None,:,1:2]*out; P=np.concatenate([P,P[:1]]); ll=np.r_[0,np.cumsum(np.linalg.norm(np.diff(P[:,2],axis=0),axis=1))]/s.scale.get(mat,1.); pl=np.r_[0,np.cumsum(np.linalg.norm(np.diff(A(prof),axis=0),axis=1))]/s.scale.get(mat,1.)
        s.grid(P,mat,uv=np.stack(np.broadcast_arrays(ll[:,None],pl[None]),-1),dirv=out,smooth=75)
    def reveal(s,a,b,mat,cen,**k):
        a=np.r_[a,a[:1]]; b=np.r_[b,b[:1]]; c=np.asarray(a).mean(0); sc=1/s.scale.get(mat,1.); ll=np.r_[0,np.cumsum(np.linalg.norm(np.diff(a,axis=0),axis=1))]*sc; w=np.linalg.norm(b[0]-a[0])*sc
        s.grid(np.stack([a,b]),mat,uv=np.stack([np.c_[ll,0*ll],np.c_[ll,0*ll+w]]),dirv=lambda q:(c-q)-((c-q)@nrm((b-a).mean(0)))[:,None]*nrm((b-a).mean(0)),smooth=50,**k)
    # ===== glass
    def glasspane(s,fn,loop,state,uvfn,out,L=None,th=.006):
        g=s.grp; s.grp='glass'; out=A(out,float)
        if state in('intact','cracked','dirty'): s.surf(lambda V:fn(V,0),loop,[],'glass',uvfn,L,dirv=out); s.surf(lambda V:fn(V,th),loop,[],'glass',uvfn,L,dirv=-out)
        elif state in('broken','shards'):
            for poly in s.shatter(loop,keep=.30 if state=='broken' else .12):
                P0,P1=fn(poly,0),fn(poly,th); n=len(poly); U=uvfn(poly); idx=[list(range(n))]; s.add(P0,idx,'glass',uv=U,dirv=out); s.add(P1,idx,'glass',uv=U,dirv=-out); P=np.stack([np.r_[P0,P0[:1]],np.r_[P1,P1[:1]]]); c=P.mean((0,1)); (s.diet and np.ptp(P0,axis=0).max()<.07) or s.grid(P,'glass_edge',dirv=lambda q,c=c:q-c,smooth=20)
        s.grp=g
    def shatter(s,loop,keep):
        """radial/concentric crack cells around an impact, only teeth held by the gasket survive"""
        r=s.rng; lo,hi=loop.min(0),loop.max(0); c=lo+(hi-lo)*r.uniform(.35,.65,2); n=int(r.integers(15,22)); a=np.sort(np.linspace(0,2*np.pi,n,endpoint=False)+r.uniform(-.15,.15,n)); out=[]
        def hit(t,sc=1.):
            d=A([math.cos(t),math.sin(t)]); b=np.roll(loop,-1,0)-loop; q=loop-c; den=d[0]*b[:,1]-d[1]*b[:,0]; den=np.where(np.abs(den)<1e-9,1e-9,den); T=(q[:,0]*b[:,1]-q[:,1]*b[:,0])/den; U=(q[:,0]*d[1]-q[:,1]*d[0])/den; ok=(T>0)&(U>=-1e-6)&(U<=1+1e-6); return c+d*T[ok].min()
        # wide base teeth following the frame
        for i in range(n):
            t0,t1=a[i],a[(i+1)%n]+(2*np.pi if i==n-1 else 0)
            if r.random()>keep*2.4: continue
            e=[hit(t) for t in np.linspace(t0,t1,5)]; m=np.linalg.norm(e[2]-c); dep=min(m*.75,r.gamma(2.2,.055)); k=r.uniform(.2,.8); tip=e[2]*(1-0)+(c-e[2])/m*dep+(e[4]-e[0])*(k-.5); poly=[*e]; 
            if r.random()<.5: poly.append(e[4]+(tip-e[4])*r.uniform(.4,.8)+(e[2]-c)/m*r.uniform(-.01,.012))
            poly.append(tip)
            if r.random()<.4: poly.append(e[0]+(tip-e[0])*r.uniform(.4,.8))
            out.append(A(poly))
        return out
    # ===== interior lining
    def mint(s,V,P):
        z=P[:,2]; g=np.clip(.35-z,0,.35)*1.6+np.clip(z-1.9,0,.4)*.7+.1; n=.5+.5*np.sin(P[:,1]*2.3+P[:,0]*3+np.sin(P[:,1]*5.1)); return np.c_[np.clip(g*(.6+.6*n),0,1),np.clip(.12-z,0,.12)*2,np.full(len(P),.08)]
    def liner(s):
        s.grp='interior'
        for sd in(1,-1):
            for a0,b0 in SEG:
                a,b=max(a0,-HL+.09),min(b0,HL-.30); H=[]; ds=[d for d in DOORS if a<d<b]; loop=[(a,0)]
                for d in ds: loop+=[(d-DW/2,0),(d-DW/2,DH),(d+DW/2,DH),(d+DW/2,0)]
                loop+=[(b,0),(b,1.97),(a,1.97)]; loop=A(loop,float); H=[s.winloop(w,grow=-.02) for w in WINS if a<w<b]
                if b0==8: H.append(rrect(7.03,1.42,.32,.76,.06,4))
                def uvf(V,sd=sd): k,u=bay(V[:,0],sd,True); return np.stack(LU(f'wall{k}',u,V[:,1]),1)
                s.surf(lambda V,sd=sd:np.stack([np.full(len(V),sd*XI),V[:,0],V[:,1]],1),loop,H,'int',uvf,L=s.L,dirv=(-sd,0,0),maskfn=s.mint)
                yy=np.linspace(a,b,max(3,int((b-a)/max(.25,s.L))+1)); T=np.r_[0,.045,CES[2]-.05,CES[2],CES[3],CES[4],CES[5]]; G=[]; U=[]; k,uu=bay(yy,1); uu=uu if k==0 else 4-uu
                for q in T: x,z=cxz(q); G.append(np.c_[np.full(len(yy),sd*x),yy,np.full(len(yy),z)]); U.append(np.stack(LU('ceil',uu,np.full(len(yy),q)),1))
                G=np.array(G); s.grid(G,'floor',uv=np.array(U),dirv=(-sd*.4,0,-1),smooth=30,masks=s.mint(None,G.reshape(-1,3)))
                if sd>0: # floor: every other bay turned 180°
                    s.surf(lambda V:np.stack([V[:,0],V[:,1],np.zeros(len(V))],1),(rect(-XI,a,XI,b) if not(s.wreck and b0>=8) else np.array([(-XI,a),(XI,a),(XI,b),(1.0,7.50),(-1.0,7.50),(-XI,b)],float)),[],'floor',lambda V,a0=a0,k=k:np.stack(LU('floor0',V[:,1]-a0,1.12-V[:,0]) if k==0 else LU('floor0',4-(V[:,1]-a0),1.12+V[:,0]),1),L=s.L if not s.wreck else .15,dirv=(0,0,1),maskfn=s.mfloor)
        if s.wreck: [s.box((x,7.49,-.035),(.52,.05,.085),'rust',b=.006) for x in(-.76,-.25,.26,.77)]
        # skirting + trims
        for sd in(1,-1):
            for a,b in((-5.35,-2.65),(-1.35,1.35),(2.65,5.35)):
                s.sweep(np.array([(sd*XI,y,.0) for y in np.linspace(a+.01,b-.01,9)]),[(0,-.0),(.10,0),(.10,.006),(.03,.012),(.012,.03),(0,.10)] if sd<0 else [(0,0),(0,-.0),(.10,0),(.012,-.03),(.03,-.012),(.0,-.10)][:0] or [(0,0),(.10,0),(.10,-.006),(.03,-.012),(.012,-.03),(0,-.10)],'rubber',up=(0,0,1),capsok=True) if 0 else s.box((sd*(XI-.006),(a+b)/2,.055),(.014,b-a-.02,.11),'rubber',b=.005)
            yy=np.linspace(-HL+.1,HL-.32,18); s.sweep(np.array([(sd*.872,y,2.166) for y in yy]),[(-.006,-.018),(.008,-.018),(.008,.018),(-.006,.018)],'steel',up=(0,0,1),capsok=True)
    def mfloor(s,V,P):
        g=.18+.35*np.clip(np.abs(P[:,0])-.7,0,.4)/.4; wet=np.zeros(len(P))
        for d in DOORS: wet=np.maximum(wet,np.clip(1-np.hypot((np.abs(P[:,0])-1.0)/.8,(P[:,1]-d)/.9),0,1)*.7)
        return np.c_[g,wet,np.clip(1-np.abs(P[:,0])/.6,0,1)*.3]
    # ===== doors
    def doors(s):
        n=0
        for sd in(1,-1):
            for i,d in enumerate(DOORS):
                fr=s.c['doors'][(sd,i)]; s.grp='exterior'; s.info['doors'].append(dict(side=sd,y=d,leaf=fr))
                xo=lambda z:xofz(z)
                for e in(-1,1): # jambs
                    y=d+e*(DW/2+.012); zz=np.linspace(-.02,DH,8)
                    for x0,x1 in((.0,.022),(.062,XW-XI)): 
                        P=np.stack([np.c_[np.full(8,0.),np.full(8,0.),zz]]*2); xa=xo(zz)-x0; xb=np.minimum(xo(zz)-x1,99) if x1<.09 else np.full(8,XI-.002)
                        c=(xa+xb)/2; w=float((xa-xb).mean()); s.sweep(np.c_[sd*c,np.full(8,y),zz],rrect(0,0,w,.026,.004,1),'steel',up=(sd,0,0),capsok=True)
                    s.box((sd*1.145,y+e*.03,.97),(.05,.01,1.95),'black',b=.002)
                s.box((sd*1.15,d,DH+.012),(.11,DW+.05,.026),'steel',b=.005); s.box((sd*1.148,d,-.012),(.125,DW+.05,.022),'steel',b=.004)
                for k in range(5): s.box((sd*(1.108+k*.02),d,.001),(.007,DW-.02,.006),'steel',b=.002)
                for j,e in enumerate((-1,1)):
                    s.leaf(sd,d,e,fr[j],s.c.get('dvar',{}).get((sd,i,j),n%4)); n+=1
    def leaf(s,sd,d,e,f,var):
        """e=-1: leaf at lower y. f open fraction"""
        sh=f*(.60); inner=d-e*0; y0=d+e*sh; W=.648; full=f>.75; vis=.12+.0; tilt=s.rng.normal(0,.4) if .05<f<.95 else 0; s.grp='exterior'
        dep=.020; fn=lambda V,q:np.stack([sd*(xofz(V[:,1])-dep-q),y0+e*V[:,0],V[:,1]],1)
        w0=(.65-sh)+vis if full else W; o=rect(.001,-.005,w0,DH-.004); H=[] if full else [rrect(.335,1.36,.42,.84,.08,4)]
        lr=(e*sd>0) # region u direction
        uo=lambda V:np.stack(LU(f'door{var}',V[:,0] if lr else .65-V[:,0],V[:,1]+.01),1); ui=lambda V:np.stack(LU(f'doorin{var%2}',.65-V[:,0] if lr else V[:,0],V[:,1]+.01),1)
        gm=lambda V:None
        def put():
            s.plate(fn,o,H,.034,('ext2','steel','ext2'),uo,ui,L=s.L*.9,out=(sd,0,0),b=.004)
            s.box((sd*1.142,y0+e*.004,.97),(.045,.03,1.93),'rubber',b=.012)
            if H:
                P=fn(H[0],0); s.gasket(P,(sd,0,0),.016,'rubber'); P2=fn(H[0],.034); s.gasket(P2,(-sd,0,0),.016,'rubber')
                st=s.c.get('dglass',{}).get((sd,DOORS.index(d),0 if e<0 else 1)) or s.rng.choice(['intact','intact','cracked','broken']) ; s.glasspane(lambda V,q:fn(V,.014+q),inset(H[0],-.004),st,lambda V:np.stack(LU('pside' if st!='cracked' else 'pane2',V[:,0]-.1,(V[:,1]-.94)*.5),1),out=(sd,0,0))
            if not full and e*sd>0 or (not full and s.c.get('bothlatch')): 
                for q,sg in((-.0,1),(.034,-1)): # chrome lift latch, in and out
                    b=fn(A([[.075,1.02]]),q)[0]; X=A([sd*sg,0,0.]); s.box(b+X*.004,(.008,.075,.17),'steel',b=.003); s.lathe([(0,.02),(.016,.018),(.020,0)],'steel',b+X*.006+[0,0,-.03],X,14)
                    s.sweep(np.array([b+X*.02+[0,0,-.035],b+X*.034+[0,0,.0],b+X*.040+[0,e*.004,.055],b+X*.030+[0,e*.006,.085]]),rrect(0,0,.007,.028,.003,1),'steel',up=X,capsok=True); s.lathe([(0,.0),(.013,.002),(.017,.014),(.013,.027),(0,.03)],'steel',b+X*.022+[0,e*.006,.088],X,12)
        put()
    # ===== windows
    def windows(s):
        k=0
        for sd in(1,-1):
            for i,w in enumerate(WINS):
                st=s.c['wins'].get((sd,i),'intact'); s.info['windows'].append(dict(side=sd,y=w,state=st)); lo=s.winloop(w,grow=-.006); X=lambda z,d=0.:sd*(xofz(z)-d)
                a=np.c_[X(lo[:,1],0.),lo[:,0],lo[:,1]]; li=s.winloop(w,grow=-.02); b=np.c_[np.full(len(li),sd*XI),li[:,0],li[:,1]]
                s.grp='exterior'; s.gasket(a,(sd,0,0),.020,'rubber'); s.grp='interior'; s.reveal(a-[sd*.006,0,0],b,'grp',None); s.gasket(b,(-sd,0,0),.022,'steel',h=.010)
                # split sash: fixed lower light, drop vent above
                zb=1.545; x=X(zb,.026); s.box((x,w,zb),(.030,WW-.02,.026),'steel',b=.005); vent=s.c.get('vent',{}).get((sd,i),0.)
                gl=s.winloop(w,grow=-.014); lower=A([p for p in gl if p[1]<zb-.05]); lower=np.r_[lower[np.argsort(np.arctan2(lower[:,1]-1.25,lower[:,0]-w))]]; 
                z0=zb; low=A([(w-WW/2+.014,z0),*[p for p in rrect(w,(WZ-WH/2+.014+z0+.2)/2,WW-.028,z0+.2-(WZ-WH/2+.014),.09,5) if p[1]<z0-.02],(w+WW/2-.014,z0)]); low=low[np.argsort(np.arctan2(low[:,1]-1.25,low[:,0]-w))]
                cell=f'pane{(i+ (3 if sd<0 else 0))%2 if st!="cracked" else 2}'; cell='pane3' if st=='dirty' else cell; ufn=lambda V:np.stack(LU(cell,V[:,0]-w+.6,V[:,1]-WZ+.48),1); fn=lambda V,d:np.stack([X(V[:,1],.022+d),V[:,0],V[:,1]],1)
                s.glasspane(fn,low,st,ufn,(sd,0,0),L=None if not s.wreck else .3)
                up=A([(w+WW/2-.014,z0+.012),*[p for p in rrect(w,(WZ+WH/2-.014+z0-.2)/2,WW-.028,WZ+WH/2-.014-z0+.2,.09,5) if p[1]>z0+.03],(w-WW/2+.014,z0+.012)]); up=up[np.argsort(np.arctan2(up[:,1]-1.65,up[:,0]-w))]; vs='intact' if st in('intact','cracked','dirty') else ('broken' if s.rng.random()<.6 else 'intact')
                off=vent*.17; fv=lambda V,d:np.stack([X(V[:,1],.036+d),V[:,0],V[:,1]-off],1); s.glasspane(fv,up,vs,ufn,(sd,0,0)); s.box((X(1.79,.036),w,1.785-off),(.022,WW-.12,.018),'steel',b=.004); s.box((X(1.79,.052),w,1.775-off),(.014,.16,.022),'steel',b=.004)
    # ===== furniture
    def seat(s,w,v,cush=True,back=True):
        """local frame: x 0..w across, y depth (0=front edge → back), z up"""
        r=s.rng; pr=fillet([(0,-.015,.375),(0,0,.418),(0,.12,.430),(0,.41,.405),(0,.475,.50),(0,.555,.93),(0,.575,.95),(0,.60,.945)],.07,4); n=len(pr); xs=np.r_[0,.012,.03,np.linspace(.06,w-.06,5),w-.03,w-.012,w]; edge=np.r_[-.016,-.004,0,0,0,0,0,0,0,-.004,-.016]
        T,N,B=s.frames(pr,up=(0,0,1.)); N=np.cross(np.array([1.,0,0]),T)
        if s.diet: k=np.unique(np.r_[np.arange(0,n,2),n-1]); pr,N=pr[k],N[k]; n=len(k); xs=np.r_[0,.02,w/2,w-.02,w]; edge=np.r_[-.014,0,0,0,-.014]
        G=pr[None]+xs[:,None,None]*A([1.,0,0])+edge[:,None,None]*N[None]; L=np.r_[0,np.cumsum(np.linalg.norm(np.diff(pr,axis=0),axis=1))]
        off=r.uniform(0,.35); U=np.stack(np.broadcast_arrays(*[q for q in LU('shell',xs[:,None]+off*.9,L[None]*.75+.02)]),-1); m=np.zeros((len(xs),n,3)); m[...,0]=.3+.4*(np.abs(xs[:,None]-w/2)>w/2-.03); m[...,2]=.3
        s.grid(G,'seat',uv=U,dirv=N.mean(0)*1.,smooth=60,masks=m.reshape(-1,3)) if 0 else s.grid(G,'seat',uv=U,dirv=lambda c:np.c_[0*c[:,0],.35-c[:,1],c[:,2]*0+.35],smooth=60,masks=m.reshape(-1,3))
        G2=G-N[None]*.018; s.grid(G2,'seat',uv=U,dirv=lambda c:np.c_[0*c[:,0],c[:,1]-.35,c[:,2]*0-.35],smooth=60,masks=m.reshape(-1,3))
        E=np.concatenate([G[:,0],G[-1,1:],G[::-1,-1][1:],G[0,::-1][1:]]); E2=np.concatenate([G2[:,0],G2[-1,1:],G2[::-1,-1][1:],G2[0,::-1][1:]]); cc=G.mean((0,1)); s.grid(np.stack([E,E2]),'seat',uv=np.tile(np.array(LU('shell',.5,.5)),(2,len(E),1))+np.linspace(0,.05,len(E))[None,:,None]*[1,0],dirv=lambda q:q-cc,smooth=60)
        def pad(i0,y0,l0,l1,reg,th):  # cushion inset between arclength l0..l1
            q=np.linspace(0,1,9); u=np.r_[0,.02,.06,np.linspace(.15,.85,6),.94,.98,1]; ll=l0+(l1-l0)*np.r_[0,.02,.07,np.linspace(.17,.83,6),.93,.98,1]
            c=np.stack([np.interp(ll,L,pr[:,k]) for k in range(3)],1); nn=nrm(np.stack([np.interp(ll,L,N[:,k]) for k in range(3)],1)); f=lambda t:np.minimum(1,np.minimum(t,1-t)/.085)**.45; vv=(ll-l0)/(l1-l0); H=th*f(u)[:,None]*f(vv)[None]; sag=.012*np.exp(-((u-.5)/.28)**2)[:,None]*np.exp(-((vv-.45)/.3)**2)[None]*r.uniform(.3,1.3); H=H-sag
            if s.diet: iu,iv=A([0,2,4,6,8,10,11]),A([0,2,4,6,8,10,11]); u,ll,vv,c,nn,H=u[iu],ll[iv],vv[iv],c[iv],nn[iv],H[np.ix_(iu,iv)]
            X=.028+(w-.056)*u; P=c[None]+X[:,None,None]*A([1.,0,0])+H[...,None]*nn[None]+nn[None]*.002; U=np.stack(np.broadcast_arrays(*LU(reg,u[:,None]*.5,vv[None]*.5)),-1); mm=np.zeros((H.size,3)); mm[:,0]=.35; mm[:,2]=.3
            s.grid(P,'seat',uv=U,dirv=lambda c:np.c_[0*c[:,0],.35-c[:,1],c[:,2]*0+.35],smooth=70,masks=mm)
        if cush: pad(0,0,.05,.44,f'cush{v%4}',.034)
        if back: pad(1,0,.56,.99,f'back{(v+1)%4}',.026)
    def seatbase(s,w):
        s.box((w/2,.30,.20),(w-.04,.26,.36),'grp',b=.012); s.box((w/2,.30,.02),(w-.02,.30,.04),'rubber',b=.006); s.box((w/2,.24,.375),(w-.02,.42,.022),'steel',b=.006)
    def frame2(s,o,dx,dy): return (np.stack([A(dx,float),A(dy,float),A([0,0,1.])],1),A(o,float))
    def partition(s,sd,y,face,wd=.508,pole=True,loop=True):
        """laminate modesty panel between seat back and door vestibule; face=±1 direction of the vestibule"""
        cx=sd*(XI-wd/2); s.box((cx,y,.60),(wd,.026,.98),'grp',b=.006); s.box((cx,y,1.095),(wd+.012,.040,.028),'steel',b=.010); s.box((sd*(XI-wd),y,.58),(.024,.038,1.0),'steel',b=.008); s.box((cx,y,.10),(wd-.02,.034,.10),'steel',b=.004)
        x=sd*(XI-wd)
        if loop: s.tube(fillet([(x+sd*.04,y,1.09),(x+sd*.04,y,1.33),(x+sd*.25,y,1.33),(x+sd*.25,y,1.09)],.10,7),.0145,'steel',n=10)
        if pole:
            zt=cxz(CES[-1]*.0+np.interp(abs(x),CE[::-1,0],CES[::-1]))[1]; s.tube([(x-sd*.02,y,.02),(x-sd*.02,y,zt)] if pole!='bent' else fillet([(x-sd*.02,y,.02),(x+sd*.0,y,.62),(x+sd*.17,y+.10*face,1.18),(x+sd*.05,y+.04*face,1.72),(x-sd*.02,y,zt)],.12),.0165,'steel',n=12)
            for z,q in((.0,1),(zt,-1)): s.lathe([(0.017,.03*q),(.024,.028*q),(.030,.010*q),(.042,.006*q),(.044,0)],'steel',(x-sd*.02,y,z),(0,0,1),14)
            for z in(.55,1.0): s.box((x-sd*.006,y,z),(.04,.030,.03),'steel',b=.006)
        for dy in(-.017,.017):
            for zz in(.2,1.0):
                for xx in(-.2,.2): s.lathe([(0,.0022),(.0055,.0016),(.007,0)],'steel',(cx+xx,y+math.copysign(.0125,dy),zz),(0,math.copysign(1,dy),0),8)
    def strapontin(s,sd,y,face,down=False,wd=.40,x=None):
        cx=(sd*(XI-.29)) if x is None else x; r=s.rng; fx=A([1.,0,0]); th=0 if down else 84+r.uniform(-3,3); s.box((cx,y+face*.022,.47),(wd,.02,.12),'steel',b=.004)
        R_=rotm((1,0,0),face*th) ; o=A([cx,y+face*.045,.47]); s.at(R_,o); s.box((0,face*.185,.0),(wd,.36,.022),'grp',b=.010); s.box((0,face*.185,.02),(wd-.04,.32,.026),'vinyl',b=.012); s.box((0,face*.03,-.012),(wd-.06,.03,.02),'steel',b=.004); s.at(None,None)
        for e in(-1,1): s.lathe([(0,-.02),(.022,-.02),(.022,.02),(0,.02)],'steel',(cx+e*wd*.45,y+face*.045,.465),(1,0,0),12)
        s.box((cx,y+face*.024,.80),(wd,.022,.26),'vinyl',b=.010)
    def furniture(s):
        s.grp='interior'; n=0
        for sd in(1,-1):
            for bi,yc in enumerate((-4,0,4)):
                lay=s.c['bays'].get((sd,bi),'pair'); 
                if lay=='empty': continue
                if lay in('pair','pairX'):
                    for e in(-1,1):
                        n+=1; s.partition(sd,yc+e*.835,e,pole=s.c.get('poles',{}).get((sd,bi,e),True))
                        if (sd,bi,e) in s.c.get('noseat',()): s.seatwreck(sd,yc,e,n); continue
                        # seat faces centre: depth axis +y local → e*y world
                        R_,t=s.frame2((sd*XI-(.52 if sd>0 else 0),yc+e*.215,0),(1,0,0),(0,e,0)); 
                        tl=s.c.get('tilt',{}).get((sd,bi,e))
                        if tl: rx,ry,rz,dx,dy,dz=tl; s.at(R_,t); s.box((.26,.30,.02),(.5,.30,.04),'rubber',b=.006); s.at(None,None); Q=rotm((0,0,1),rz)@rotm((1,0,0),rx)@rotm((0,1,0),ry)@R_; t=t+A([dx,dy,dz])+R_@A([.26,.3,.2])-Q@A([.26,.3,.2]); R_=Q
                        s.at(R_,t); s.seatbase(.52); s.seat(.52,n+bi); s.at(None,None)
                        s.strapontin(sd,yc+e*.849,e,down=(sd,bi,e) in s.c.get('sdown',()))
                elif lay=='bench':
                    for e in(-1,1): s.partition(sd,yc+e*.84,e,pole=s.c.get('poles',{}).get((sd,bi,e),True)); s.strapontin(sd,yc+e*.853,e,down=(sd,bi,e) in s.c.get('sdown',()))
                    for k in range(3):
                        n+=1; R_,t=s.frame2((sd*(XI-.51),yc-.81*sd*1.+sd*k*.54,0),(0,sd,0),(sd,0,0)); R_=A(R_,float)@np.diag([1,.84,1.]); s.at(R_,t); s.seatbase(.52); s.seat(.52,n+k); s.at(None,None)
                    s.box((sd*(XI-.03),yc,.93),(.06,1.62,.03),'grp',b=.008)
                # overhead rail along the bay
                x=sd*.60; zt=2.205; rl=s.c.get('rails',{}).get((sd,bi),0.); y0,y1=yc-1.28,yc+1.28; s.tube(fillet([(x,y0,zt),(x,y0,1.955),(x,yc,1.955-rl),(x,y1,1.955),(x,y1,zt)],.07,5),.0145,'steel',n=10)
                for y in(y0,yc,y1):
                    if y==yc and rl==0: s.tube([(x,y,1.96),(x,y,zt)],.010,'steel',n=8)
                    if y!=yc or rl==0: s.lathe([(.016,-.03),(.024,-.026),(.030,-.008),(.040,-.004),(.042,0)],'steel',(x,y,zt+.012),(0,0,1),14)
        # map / notice panels over the doors, on the inclined cantrail
        dirx=nrm(A([CE[2][0]-CE[1][0],CE[2][1]-CE[1][1]])); k=0
        for sd in(1,-1):
            for i,d in enumerate(DOORS):
                u=A([sd*dirx[0],0,dirx[1]]); nn=nrm(A([-sd*dirx[1]*1.,0,dirx[0]*1.])); nn=nn if nn[2]<0 else -nn; c=A([sd*(CE[1][0]+CE[2][0])/2,d,(CE[1][1]+CE[2][1])/2])+nn*.006; h=.205; reg=f'map{(i+(sd<0))%2}'
                g=[c+A([0,1,0])*(-a*.65*sd)+u*(b*h/2) for a,b in((-1,-1),(1,-1),(1,1),(-1,1))]
                if s.c.get('nomap',{}).get((sd,i)): continue
                s.add(g,[(0,1,2,3)],'trim',uv=[LU(reg,(a+1)/2*1.3,(b+1)/2*.205) for a,b in((-1,-1),(1,-1),(1,1),(-1,1))],dirv=nn); s.box(c-nn*.004,(1.32,.004,.22),'steel',b=.0015,R=np.stack([A([0,1.,0]),nn,u],1))
                for e in(-1,1): s.box(c+nn*.004+A([0,e*.652,0]),(.014,.008,.222),'steel',b=.002,R=np.stack([A([0,1.,0]),nn,u],1))
        # alarm handle + stickers on door pillars
        for sd,y,reg,z,w,h in((1,-1.27,'alarm',1.45,.10,.143),(-1,1.27,'alarm',1.45,.10,.143),(1,2.73,'sticker0',1.42,.11,.11),(-1,-2.73,'sticker0',1.42,.11,.11),(1,-5.28,'sticker1',1.42,.11,.11),(-1,5.28,'sticker1',1.42,.11,.11)):
            x=sd*(XI-.0025); g=[(x,y-a*w/2*sd,z+b*h/2) for a,b in((-1,-1),(1,-1),(1,1),(-1,1))]; rr=LR[reg]; s.add(g,[(0,1,2,3)],'trim',uv=[LU(reg,(a+1)/2*rr[3],(b+1)/2*rr[4]) for a,b in((-1,-1),(1,-1),(1,1),(-1,1))],dirv=(-sd,0,0))
        # ceiling ventilation grilles
        for y in(-5,-3,-1,1,3,5):
            if (y in s.c.get('nogrille',())): continue
            g=[(a*.30*1.,y+b*.15,2.252) for a,b in((-1,-1),(1,-1),(1,1),(-1,1))]; s.add(g,[(0,1,2,3)],'trim',uv=[LU('grille',(a+1)/2*.6,(b+1)/2*.3) for a,b in((-1,-1),(1,-1),(1,1),(-1,1))],dirv=(0,0,-1)); 
            for a in(-1,1): s.box((a*.305,y,2.250),(.02,.33,.012),'steel',b=.003); s.box((0,y+a*.158,2.250),(.63,.02,.012),'steel',b=.003)
    def seatwreck(s,sd,yc,e,n): s.at(*s.frame2((sd*XI-(.52 if sd>0 else 0),yc+e*.215,0),(1,0,0),(0,e,0))); s.box((.26,.30,.02),(.5,.30,.04),'rubber',b=.006); s.at(None,None)
    # ===== lighting
    def lighting(s):
        s.grp='interior'
        for sd in(1,-1):
            for i,y in enumerate((-6.0,-4.0,-2.0,0.,2.0,4.0,6.0)):
                st=s.c['lights'].get((sd,i),'dead'); x=sd*.715; z=2.165; 
                if st=='gone': continue
                R_=rotm((0,1,0),sd*11.); hang=st.startswith('hang'); drop=st.startswith('drop'); 
                if y>5.9: y=5.95
                s.at(R_ if not st.startswith('drop') else rotm((1,0,0),(1 if i%2 else -1)*38.)@R_,(x,y+(0 if not st.startswith('drop') else 0),z-(0 if not st.startswith('drop') else .40))); s.box((0,0,.004),(.17,1.30,.05),'paint_w',b=.006); 
                on=st in('lit','hang_lit','bare_lit','flicker'); tm={'flicker':'tube_flicker'}.get(st,'tube_lit') if on else 'tube_dead'
                for q in(-.036,.036): s.tube([(q,-.585,-.040),(q,.585,-.040)],.013,tm,n=10); [s.tube([(q,e*.575,-.040),(q,e*.60,-.040)],.0145,'steel',n=10) for e in(-1,1)]; [s.box((q,e*.610,-.034),(.030,.024,.044),'grp',b=.004) for e in(-1,1)]
                cover=st in('lit','flicker','dead','hang_lit','hang_dead')
                if cover:
                    cm={'flicker':'diffuser_flicker','lit':'diffuser_lit'}.get(st,'diffuser'); a=np.linspace(-1,1,11); prof=np.c_[a*.078,-.024-.045*(1-np.abs(a)**3.2)]; yy=np.linspace(-.635,.635,9); G=np.stack([np.c_[np.full(9,p[0]),yy,np.full(9,p[1])] for p in prof]); lx=np.r_[0,np.cumsum(np.linalg.norm(np.diff(prof,axis=0),axis=1))]; U=np.stack(np.broadcast_arrays(lx[:,None]*4,yy[None]*4),-1)
                    if hang: # one end unclipped, sheet swings down
                        ang=-s.rng.uniform(16,26); Rh=rotm((1,0,0),ang); pv=A([0,-.635,-.02]); G=(G-pv)@Rh.T+pv; G[...,0]+=.02*np.sin(yy*3)[None]
                    s.grid(G,cm,uv=U,dirv=(0,0,-1),smooth=60)
                    ends=[0,8]
                    for e in ends: s.add(np.r_[G[:,e],[G[:,e].mean(0)*[1,1,1]+[0,0,.02]]],[(q,q+1,11) for q in range(10)],cm,dirv=(0,-1 if e==0 else 1,0))
                if drop: [s.tube(fillet([(q*.03,.62*(-1 if i%2 else 1)*-1,.02),(q*.05,.50*(1 if i%2 else -1),.10),(q*.02,.62*(1 if i%2 else -1),.22)],.05),.0035,'cable',n=5) for q in(-1,1)]
                if st in('hang_dead','hang_lit'): s.tube(fillet([(.05,.62,-.02),(.06,.66,-.12),(.03,.60,-.2),(.05,.63,-.3)],.05),.004,'cable',n=5)
                s.at(None,None)
                if on: s.lights.append(dict(y=y,x=x-sd*.012,z=z-.06 ,sd=sd,st=st))
    # ===== cab
    def cab(s):
        s.grp='interior'; yp=6.70
        if s.c['cabopen']:
            for sx in(-1,1): s.box((sx*.86,yp,1.0),(.46,.03,2.0),'grp',b=.004) if sx<0 else s.box((sx*.90,yp,.7),(.38,.03,1.4),'grp',b=.004)
            io=None
        else:
            fn=lambda V,d:np.stack([V[:,0],yp+d+0*V[:,0],V[:,1]],1); o=np.array([(-XI,0),(-.36,0),(-.36,1.93),(.36,1.93),(.36,0),(XI,0),(XI,1.97),(.885,2.15),(.5,2.22),(0,2.26),(-.5,2.22),(-.885,2.15),(-XI,1.97)],float)
            s.plate(fn,o,[rrect(sx*.72,1.36,.46,.80,.06,4) for sx in(-1,1)],.035,('grp','steel','grp'),L=.4,out=(0,-1,0)); 
            for sx in(-1,1):
                lp=rrect(sx*.72,1.36,.46,.80,.06,4); a=np.c_[lp[:,0],np.full(len(lp),yp),lp[:,1]]; s.gasket(a,(0,-1,0),.014,'rubber'); s.glasspane(lambda V,d:np.stack([V[:,0],yp+.012+d+0*V[:,0],V[:,1]],1),inset(lp,-.004),'cracked' if sx>0 else 'dirty',lambda V,c=sx*.72:np.stack(LU('pane2' if c>0 else 'pane3',V[:,0]-c+.5,V[:,1]-.9),1),out=(0,-1,0))
            for sx in(-1,1): s.box((sx*.372,yp+.017,.97),(.028,.055,1.94),'steel',b=.005)
            s.box((0,yp+.017,1.945),(.77,.055,.028),'steel',b=.005)
            # cab door ajar, swings into the saloon
            s.at(rotm((0,0,1),-68),(-.355,yp-.006,0)); f2=lambda V,d:np.stack([V[:,0],d+0*V[:,0],V[:,1]],1); s.plate(f2,rect(.005,.012,.70,1.92),[rrect(.352,1.42,.40,.62,.06,4)],.032,('grp','steel','grp'),out=(0,-1,0)); lp=rrect(.352,1.42,.40,.62,.06,4); s.gasket(np.c_[lp[:,0],0*lp[:,0],lp[:,1]],(0,-1,0),.012,'rubber'); s.glasspane(lambda V,d:np.stack([V[:,0],.012+d+0*V[:,0],V[:,1]],1),inset(lp,-.004),'broken',lambda V:np.stack(LU('pside',V[:,0],(V[:,1]-1.1)*.6),1),out=(0,-1,0))
            for q in(-1,1): s.lathe([(0,.03),(.012,.03),(.012,.012),(.024,.008),(.024,0)],'steel',(.645,-.0 if q<0 else .032,.98),(0,q,0),12); s.tube(fillet([(.645,q*.03+(.016),.98),(.555,q*.034+.016,.98)],.02),.009,'steel',n=8)
            s.at(None,None)
            # door leaf lettering
        # console
        yf=ycab(0,.8)-.10; zc=.86; tilt=s.c['cabopen']
        if not tilt:
            s.box((.0,yf-.23,.42),(1.98,.24,.84),'paint_dark',b=.012); R_=rotm((1,0,0),14.); s.at(R_,(0,yf-.235,.885)); s.box((0,0,0),(1.98,.34,.05),'paint_dark',b=.012); g=[(a*.44+.42,b*.158,.0265) for a,b in((-1,-1),(1,-1),(1,1),(-1,1))]; s.add(g,[(0,1,2,3)],'trim',uv=[LU('console',(a+1)/2,(b+1)/2*.36) for a,b in((-1,-1),(1,-1),(1,1),(-1,1))],dirv=(0,0,1))
            # master controller, brake handle, gauges
            s.lathe([(0,.075),(.05,.072),(.075,.055),(.082,.0)],'paint_dark',(-.38,-.02,.025),(0,0,1),24); s.tube(fillet([(-.38,-.02,.09),(-.38,-.02,.125),(-.27,-.10,.135)],.03),.011,'steel',n=8); s.lathe([(0,-.03),(.018,-.026),(.021,0),(.016,.028),(0,.032)],'black',(-.265,-.104,.135),nrm(A([.8,-.55,.05])),12)
            s.lathe([(0,.05),(.034,.048),(.046,.03),(.05,0)],'steel',(-.70,-.04,.025),(0,0,1),20); s.tube(fillet([(-.70,-.04,.06),(-.70,-.04,.10),(-.60,-.13,.11)],.03),.010,'steel',n=8); s.lathe([(0,0),(.03,.0),(.034,.012),(.026,.024),(0,.03)],'lamp_red',(-.10,-.09,.025),(0,0,1),16)
            for k in range(6): s.box((.0+k*.05-.24,.10,.032),(.018,.03,.014),'black',b=.004)
            s.at(None,None)
            for x in(-.52,-.30): s.lathe([(0,.012),(.062,.010),(.070,.028),(.080,.028),(.084,0),(.084,-.05)],'steel',(x,yf-.115,1.06),nrm(A([0,-1,.25])),24)
            s.box((-.41,yf-.085,1.04),(.46,.06,.24),'paint_dark',b=.015)
            # driver's stool torn, telephone handset dangling
            s.strapontin(1,6.737,1,down=True,x=.72)
            a=np.linspace(0,14*np.pi,90); s.tube(np.c_[.98+.012*np.cos(a),6.86+.012*np.sin(a),1.25-np.linspace(0,.55,90)],.0032,'black',n=4); s.box((.98,6.86,.64),(.045,.05,.18),'black',b=.014); s.box((1.06,6.86,1.30),(.05,.10,.20),'paint_dark',b=.008)
            s.box((1.0,6.80,.55),(.18,.14,1.0),'paint_dark',b=.006)
        # inner lining of the nose (so the cab isn't hollow)
        if not s.c['cabopen']:
            G=[]; xs=np.linspace(-1.1,1.1,15)
            for z in(.84,.975): G.append(np.c_[xs*.96,ycab(xs,np.full(15,z))-.07-.10*(np.abs(xs)/1.1)**8,np.full(15,z)])
            s.grid(np.array(G),'paint_dark',dirv=(0,-1,0)); G=[]
            for z in(2.06,2.25): G.append(np.c_[xs*(.94 if z<2.1 else .78),ycab(xs,np.full(15,z))-.06-.10*(np.abs(xs)/1.1)**8,np.full(15,z)])
            s.grid(np.array(G),'paint_dark',dirv=(0,-1,0)); s.box((0,yf-.21,2.16),(1.3,.12,.16),'paint_dark',b=.01)
            x=.66*0; y=ycab(0,1.98)-.055; g=[(a*.31,y,2.0+b*.08) for a,b in((-1,-1),(1,-1),(1,1),(-1,1))]; s.box((0,y-.03,2.0),(.68,.055,.19),'black',b=.006); s.add(np.array(g)+[0,.0,0],[(0,1,2,3)],'trim_glow',uv=[LU('dest',(1-a)/2*.62,(b+1)/2*.16) for a,b in((-1,-1),(1,-1),(1,1),(-1,1))],dirv=(0,1,0))
        # rear bulkhead gap fillers cab ceiling & floor handled by liner
    # ===== underside
    def bogie(s,yb,parts=None):
        s.grp='under' if parts is None else parts; zc=-.57; rw=.43; g=.7175
        for ax in(-1,1):
            y=yb+ax*.95; s.tube([(-1.02,y,zc),(1.02,y,zc)],.068,'under',n=14)
            for sd in(-1,1):
                # wheel: flange inside
                pr=[(.07,-.09),(.10,-.09),(.11,-.055),(.30,-.045),(.345,-.07),(.43+.028,-.07),(.455,-.045),(.432,-.034),(.428,.065),(.35,.066),(.34,.035),(.13,.012),(.11,.075),(.07,.08)]; s.lathe([(max(r,.0),h) for r,h in pr]+[pr[0]],'wheel',(sd*(g+.02),y,zc),(sd,0,0),32,smooth=30)
                s.box((sd*.98,y,zc),(.20,.24,.24),'under',b=.03); s.lathe([(0,.05),(.05,.045),(.09,.02),(.095,0)],'under',(sd*1.075,y,zc),(sd,0,0),16)
                for q in range(6): a=q*math.pi/3; s.lathe([(0,.012),(.010,.011),(.012,0)],'under',(sd*1.095,y+.07*math.cos(a),zc+.07*math.sin(a)),(sd,0,0),6)
                for e in(-1,1): # rubber-metal chevron springs, brake shoes
                    for q in range(4): s.box((sd*.985,y+e*(.150+q*.022),zc+.06+q*.018),(.17,.016,.20),'rubber' if q%2 else 'under',b=.004,R=rotm((1,0,0),e*14))
                s.box((sd*(g+.045),y-ax*.475,zc+.01),(.085,.055,.30),'rust',b=.02,R=rotm((1,0,0),ax*4)); s.box((sd*(g+.045),y-ax*.53,zc+.10),(.05,.06,.34),'under',b=.012)
        for sd in(-1,1): # side frames
            z=-.40; P=[(sd*.985,yb-1.32,zc+.20),(sd*.985,yb-.60,zc+.23),(sd*.985,yb-.40,zc+.06),(sd*.985,yb+.40,zc+.06),(sd*.985,yb+.60,zc+.23),(sd*.985,yb+1.32,zc+.20)]; s.sweep(fillet(P,.12),rrect(0,0,.17,.14,.02,2),'under',up=(0,0,1),capsok=True)
            for e in(-1,1): s.lathe([(0,0),(.12,0),(.12,.02),(.09,.03)]+[(.09+.018*math.cos(k*math.pi/2),.03+k*.012) for k in range(13)]+[(.12,.20),(.12,.22),(0,.22)],'rubber',(sd*.93,yb+e*.20,zc+.13),(0,0,1),18)
            s.tube([(sd*1.10,yb-.28,zc+.10),(sd*1.10,yb+.05,-.16)],.028,'under',n=10); s.tube([(sd*1.10,yb-.18,zc+.18),(sd*1.10,yb+.05,-.16)],.036,'under',n=10)
            # third-rail shoe beam
            s.box((sd*1.10,yb,zc-.10),(.09,1.5,.13),'wood',b=.012); s.box((sd*1.20,yb,zc-.16),(.16,.24,.035),'rust',b=.008); s.box((sd*1.13,yb,zc-.07),(.06,.16,.2),'under',b=.01); s.tube(fillet([(sd*1.13,yb+.05,zc+.03),(sd*1.08,yb+.25,zc+.16),(sd*.9,yb+.35,zc+.18),(sd*.7,yb+.3,-.2)],.1),.017,'cable',n=6)
        s.box((0,yb,zc+.10),(1.95,.42,.17),'under',b=.03); 
        for e in(-1,1): s.tube([(-.35,yb+e*.55,zc+.02),(.42,yb+e*.55,zc+.02)],.235,'under',n=20); s.box((.1,yb+e*.55,zc+.24),(.5,.3,.06),'under',b=.015); s.box((-.48,yb+e*.80,zc-.02),(.16,.52,.36),'under',b=.05); [s.box((-.20+k*.09,yb+e*.55,zc+.02),(.018,.50,.50),'under',b=.01) for k in range(5)]
    def under(s):
        s.grp='under'; ya,yb=-HL+.07,HL-.28; s.surf(lambda V:np.stack([V[:,0],V[:,1],np.full(len(V),-.16)],1),rect(-1.155,ya,1.155,yb),[],'under',L=1.2,dirv=(0,0,-1))
        for y in np.arange(-7.2,7.2,.75): s.box((0,y,-.185),(2.24,.07,.06),'under',b=.006)
        for x in(-.45,.45): s.box((x,0,-.20),(.09,14.4,.09),'under',b=.008)
        for y in s.c['bogies']: s.bogie(y)
        # equipment cases
        for x,y,w,l,h,m in((-.72,-1.6,.70,1.5,.46,'under'),(.74,-1.0,.66,.9,.50,'under'),(.76,.9,.62,1.6,.42,'under'),(-.74,.6,.62,.8,.5,'under'),(-.74,1.8,.66,.9,.38,'under')):
            s.box((x,y,-.18-h/2),(w,l,h),m,b=.015); sx=math.copysign(1,x); xf=x+sx*w/2
            for k in range(max(1,int(l/.5))): yy=y-l/2+l*(k+.5)/max(1,int(l/.5)); s.box((xf+sx*.006,yy,-.20-h/2),(.012,l/max(1,int(l/.5))-.05,h-.09),m,b=.005); s.box((xf+sx*.018,yy,-.17-h*.25),(.016,.08,.03),'steel',b=.004); [s.box((xf+sx*.013,yy,-.22-h/2-.02*q),(.006,.22,.006),'black',b=.001) for q in range(4)]
        s.tube([(.1,-2.3,-.45),(.1,-1.1,-.45)],.17,'under',n=20); s.tube([(.12,1.0,-.42),(.12,2.0,-.42)],.14,'under',n=20)
        for x,z,r in((-.28,-.27,.022),(-.22,-.27,.016),(.28,-.26,.028),(.20,-.255,.012)): s.tube(fillet([(x,-7.1,z),(x,-3,z),(x*1.05,0,z-.02),(x,3,z),(x,7.0,z)],.2),r,'under' if r>.013 else 'cable',n=8)
        for k in range(7): x=.62+.05*k; s.tube(fillet([(x,-3.6,-.17),(x,-3.0,-.21-.01*(k%3)),(x,-1.5,-.19),(x,2.8,-.20-.01*(k%2)),(x,3.6,-.18)],.1),.011,'cable',n=5)
        for sd in(-1,1): # footboard under doors
            for d in DOORS: s.box((sd*1.165,d,-.19),(.09,1.34,.02),'steel',b=.005); [s.box((sd*1.13,d+e*.5,-.24),(.05,.03,.12),'under',b=.004) for e in(-1,1)]
    # ===== alpha-masked overlays (graffiti, blood)
    def quad(s,reg,o,du,dv,nx=1,ny=1,surf=None,size=None):
        """o = lower-left corner seen from the front; du right, dv up (unit)."""
        _,_,_,w,h,_=LR[reg]; w,h=size or (w,h); uu=np.linspace(0,1,nx+1); vv=np.linspace(0,1,ny+1); U,V=np.meshgrid(uu,vv,indexing='ij'); du,dv=A(du,float),A(dv,float); P=A(o,float)+U[...,None]*w*du+V[...,None]*h*dv
        if surf: P=surf(P)
        s.grid(P,'dec',uv=np.stack(LU(reg,U*LR[reg][3],V*LR[reg][4]),-1),dirv=np.cross(du,dv),smooth=60,masks=np.zeros((U.size,3)))
    def tag_out(s,reg,sd,y,z,size=None):
        w=(size or LR[reg][3:5])[0]; off=.0020 if not s.wreck else .0045; s.grp='exterior'; n=1 if not s.wreck else 10
        def f(P): P=P.copy(); P[...,0]=sd*(xofz(P[...,2])+off); return P
        s.quad(reg,(0,y-sd*w/2,z),(0,sd,0),(0,0,1),nx=n,ny=5,surf=f,size=size)
    def blood_floor(s,reg,x,y,rot,size=None):
        w,h=size or LR[reg][3:5]; a=math.radians(rot); du=A([math.cos(a),math.sin(a),0]); dv=A([-math.sin(a),math.cos(a),0]); s.grp='interior'; s.quad(reg,A([x,y,.0022 if not s.wreck else .006])-du*w/2-dv*h/2,du,dv,nx=1 if not s.wreck else max(4,int(w/.15)),ny=1 if not s.wreck else 6,size=size)
    def overlays(s):
        W=s.wreck; q=-1 if W else 1
        s.tag_out('graf0',q,0,.045); s.tag_out('graf1',-q,-4*q,.04); s.tag_out('graf2',q,4.1*q if not W else -4.3,.10); s.tag_out('graf3',-q,.2,.06)
        for sd in(1,-1): s.tag_out('roundel',sd,-sd*2.95,.66); s.tag_out('cnum',sd,sd*4.95,.70)
        B=s.blood_floor
        if not W: B('drag0',.06,2.45,90); B('pool0',.12,5.02,20); B('drag1',-.22,-3.6,-86); B('pool1',-.42,-6.15,140); B('splat0',.5,1.6,30); B('splat1',-.3,-.55,200)
        else: B('drag0',.05,-3.9,-91); B('pool1',.1,-1.3,60); B('drag1',.0,3.2,92); B('splat0',.4,.4,10); B('pool0',-.45,-6.4,10,)
        s.grp='interior'; hx=XI-.535
        def part(sd,y,face,reg,z,dx=.02): # on a modesty panel, seen from the vestibule (face) side
            w=LR[reg][3]; x0=sd*(XI-.535/2); s.quad(reg,(x0+face*w/2*1.,y+face*.0152,z),(-face,0,0),(0,0,1))
        def pane(sd,w,reg,z=1.0,dy=0.): # wiped on the inside of a window
            ww=LR[reg][3]; f=lambda P:np.concatenate([(sd*(xofz(P[...,2])-.0305))[...,None],P[...,1:]],-1); s.quad(reg,(0,w+dy+sd*ww/2,z),(0,-sd,0),(0,0,1),ny=2,surf=f)
        if not W:
            part(-1,.835,1,'hand1',.55); part(1,-4+.835,1,'splat1',.5); pane(-1,-.64,'hand0',.98); pane(1,3.36,'hand1',1.02,-.1)
            f=lambda P:np.concatenate([(1*(xofz(P[...,2])-.0565))[...,None],P[...,1:]],-1); s.quad('hand0',(0,-6+.33,.48),(0,-1,0),(0,0,1),ny=2,surf=f); s.quad('splat0',(XI-.0015,1.24,.30),(0,-1,0),(0,0,1)); s.quad('hand1',(-XI+.0015,-1.32,.42),(0,1,0),(0,0,1))
        else:
            part(1,.835*1-0,1,'hand1',.5); part(-1,-4+.835,1,'splat0',.45); s.quad('hand0',(XI-.0025,-2.72-.0,.40),(0,-1,0),(0,0,1),nx=4,ny=4); s.quad('splat1',(-XI+.0025,-.6,.42),(0,1,0),(0,0,1),nx=4,ny=4)
    def dressing(s):
        s.overlays()
        import clutter; clutter.dress(s)
