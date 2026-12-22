"""Probe-lit dressing → work/level/glb_inst/*.glb, dress.json (instances, boxes, emitters), dress.pkl (for Blender). ~5 s"""
import pickle,os,json,glob; import numpy as np
from lib import *; from layout import *; from mound import mound
rng=np.random.default_rng(5); U=lambda a,b:rng.uniform(a,b); lib={}; inst=[]; boxes=[]; IN={}; OUTD=f'{W}/glb_inst'; os.makedirs(OUTD,exist_ok=True); s_=lambda m:MATS[m]['scale']
def new(): b=Builder(); b.lm=False; return b
def done(name,b,grime=.25):
    r=merge(b.p)
    for (g,m),q in r.items():
        n=fbm(q['P'],2.5,3,3); up=np.clip(q['N'][:,1],0,1); q['M']=np.clip(np.stack([grime+.6*(n-.4)+.35*up,0*n,sstep(.55,.8,fbm(q['P'],6,2,4))],-1),0,1)
    lib[name]=r
def put(name,pos=(0,0,0),R=None,scale=1.,surface='metal',cast=True):
    R=np.eye(3) if R is None else R; inst.append(dict(glb=f'/assets/level/{name}.glb',pos=[float(v) for v in pos],rot=quat(R),scale=scale,castShadow=cast,surface=surface,name=name)); M=np.eye(4); M[:3,:3]=R*scale; M[:3,3]=pos; IN.setdefault(name,[]).append(M)
def sag(a,b,dip,n=9): t=np.linspace(0,1,n)[:,None]; a,b=np.asarray(a,float),np.asarray(b,float); return a+(b-a)*t-A(0,1,0)*(4*t*(1-t))*dip
# ── shell seats (moulded "coque") ────────────────────────────────────────
def seat(mat,name,broken=False):
    b=new(); u=np.linspace(-1,1,15); t=np.linspace(0,1,22)   # t: front lip → seat → back top
    ctrl=np.array([[.44,-.05],[.45,.0],[.40,.025],[.25,.0],[.10,-.012],[.03,.03],[-.01,.15],[-.04,.30],[-.065,.40],[-.085,.425]]); k=np.linspace(0,1,len(ctrl)); from scipy.interpolate import PchipInterpolator as PC; f=PC(k,ctrl); c=f(t); w=.235*(1-.10*sstep(.6,1,t))*np.where(t>.93,np.sqrt(np.clip(1-((t-.93)/.075)**2*.35,0,1)),1)
    U_,T_=np.meshgrid(u,t); dish=(np.abs(U_)**2.6)*(.055*sstep(.05,.3,T_)*(1-.35*sstep(.75,1,T_))); d=norm(np.gradient(c,axis=0)); n=np.stack([d[:,1],-d[:,0]],-1); n=n*np.sign(n[8,1]) if False else n; n=-n if n[8,1]<0 else n
    Q=np.stack([U_*w[:,None],c[:,1:2]+n[:,1:2]*dish,c[:,0:1]+n[:,0:1]*dish],-1); keep=None
    if broken: keep=~((U_[:-1,:-1]>.1)&(T_[:-1,:-1]+.35*vnoise(P3(U_[:-1,:-1]*3,T_[:-1,:-1]*6),2)>.86))
    UV_=np.stack([Q[...,0],T_*.8],-1); b.grid(mat,Q,UV_,keep=keep); N0=np.cross(Q[1,0]-Q[0,0],Q[0,1]-Q[0,0]); 
    off=np.stack([0*U_,n[:,1:2]+0*U_,n[:,0:1]+0*U_],-1)*-.009; b.grid(mat,Q+off,UV_,keep=keep,flip=True)
    if not broken:
        e=np.r_[Q[0],Q[1:,-1],Q[-1,::-1][1:],Q[::-1,0][1:]]; o2=np.r_[off[0],off[1:,-1],off[-1,::-1][1:],off[::-1,0][1:]]; P=np.stack([e,e+o2]); cen=Q.mean((0,1)); ff=np.cross(P[0,1]-P[0,0],P[1,0]-P[0,0]); b.grid(mat,P,np.stack([np.stack([e[:,0],e[:,1]],-1)]*2),flip=ff@(P[0,0]-cen)<0)
    for x in(-.14,.14): b.box('steel',(x,-.03,.2),(.035,.05,.34),bev=.006)
    for q in b.p: q['P'][:,2]*=-1; q['N'][:,2]*=-1; q['F']=q['F'][:,::-1]
    # flip whole normals so that upper face points up
    done(name,b,.35)
MATS['seat_o']=dict(color=(.50,.105,.018),rough=.34,metal=0.,surface='plastic',kind='default',scale=1.,grime=.35); MATS['seat_w']=dict(color=(.50,.46,.38),rough=.38,metal=0.,surface='plastic',kind='default',scale=1.,grime=.4)
seat('seat_o','seat_a'); seat('seat_o','seat_b',True); seat('seat_w','seat_c')
from layout import SEATS
for zc,n,east in SEATS:
    for i in range(n):
        z=zc+(i-(n-1)/2)*.62; r=rng.random(); x=(vx(.8)-.13)*(1 if east else -1)
        if r<.13: continue
        put('seat_b' if r<.24 else 'seat_c' if r<.34 else 'seat_a',(x,.475,z+U(-.01,.01)),rotY((np.pi/2 if east else -np.pi/2)+U(-.03,.03)),surface='plastic')
# ── tube fixtures ────────────────────────────────────────────────────────
def fixture(name,on=True,one=False,rods=True,cover=True,tm='tube'):
    b=new(); b.box('white',(0,.055,0),(.17,.05,1.34),bev=.012); b.sweep('white',[(-.085,.03),(-.12,-.005),(-.118,-.008),(-.083,.026)],[(0,0,-.66),(0,0,.66)],uvs=1.); b.sweep('white',[(.085,.03),(.083,.026),(.118,-.008),(.12,-.005)],[(0,0,-.66),(0,0,.66)],uvs=1.)
    for x in(-.04,.04):
        for z in(-.61,.61): b.box('white',(x,.012,z),(.03,.05,.02),bev=.004)
        if one and x>0: continue
        b.cyl(tm if on else 'tubeoff',(x,.004,-.6),(x,.004,.6),.013,10); [b.cyl('steel',(x,.004,z),(x,.004,z+.03),.0135,10) for z in(-.605,.575)]
    if rods: [b.cyl('steel',(0,.07,z),(0,.98,z),.006,6,cap=False) for z in(-.45,.45)]
    done(name,b,.4)
TL={}
for l in LIGHTS:
    if l['name'].startswith('tube_'):   # one material per lamp so the engine can flicker the tube with its light
        MATS['tube_'+l['name']]=dict(MATS['tube'],emit=tuple(min(1.,l['intensity']/220)*c for c in MATS['tube']['emit']),extras=dict(light=l['name']) if l['realtime'] else dict(group=l['group'])); TL[l['pos'][0]>0,round(l['pos'][2],1)]='fx_'+l['name']
        if l['name']!='tube_dangling': fixture('fx_'+l['name'],tm='tube_'+l['name'])
fixture('fix_off',False); fixture('fix_one',False,True); fixture('fix_dang',True,True,rods=False,tm='tube_tube_dangling'); fixture('fix_dang_off',False,True,rods=False)
LIT={(l['pos'][0]>0,round(l['pos'][2],1)) for l in LIGHTS if l['name'].startswith('tube_')}
FX=[]
for e in(False,True):
    zs=[-34,-29.2,-20.0,-15.3,-10.6,-5.9,-.8,4.1,9.0,14.2,20.3,25.4,30.6,35.2]; zs=[z+1.0 if e else z for z in zs]; zs=[min((q for s,q in LIT if s==e and abs(q-z)<2.2),key=lambda q:abs(q-z),default=z) for z in zs]
    for z in sorted(set(zs)):
        x=4.75 if e else -4.75; y=3.42
        if e and abs(z-14.2)<.1: continue
        lit=(e,round(z,1)) in LIT; FX.append((x,z,e)); r=rng.random()
        if lit:
            put(TL[e,round(z,1)],(x,y+.03,z),cast=False)
            if TL[e,round(z,1)]=='fx_tube_e_north': [U(0,1) for _ in range(1 if r<.75 else 2 if r<.88 else 0)]   # keep the random sequence of everything placed after it (props rely on the lanes)
        elif r<.55: put('fix_off',(x,y+.03,z),rotX(U(-.015,.015)),cast=False)
        elif r<.75: put('fix_one',(x,y+.03,z),rotX(U(-.03,.03)),cast=False)
        elif r<.88: put('fix_dang_off',(x,y-.35,z),rotX(U(.4,.7))@rotZ(U(-.3,.3)),cast=False)
put('fix_dang',(4.55,2.79,14.2),rotX(.20)@rotZ(-.36),cast=False); put('fx_tube_alcove',(9.4,2.53,23.4),cast=False)
b=new(); 
for (x,y,z) in((4.6,2.92,13.65),(4.52,2.72,14.75)): b.tube('cable',np.stack([np.linspace(x,4.75,9)+.05*np.sin(np.linspace(0,5,9)),np.linspace(y,4.36,9),np.linspace(z,14.2+(z-14.2)*.6,9)],-1),.004,5,ups=A(1,0,.2))
done('dangle_wires',b); put('dangle_wires')
# ── cables, trays, conduits along the vault ──────────────────────────────
def vp(y,z,e,off): x=vx(y); n=norm(A(x/AX**2,(y-YC)/BY**2)); s=1 if e else -1; return A(s*(x-n[0]*off),y-n[1]*off,z),A(-s*n[0],-n[1],0)
for i in range(6):
    b=new(); z0,z1=-38+i*12.6667,-38+(i+1)*12.6667
    for e in(False,True):
        br=np.linspace(z0,z1,11); yT=4.02
        for z in br[:-1]:
            if hole_r(np.array(0.),np.array(z))<0: continue
            p,n=vp(yT,z+.6,e,.0); t=norm(np.cross(n,A(0,0,1))); t=t if t[1]>0 else -t; R=np.stack([n,t,np.cross(n,t)],-1); b.box('steel',p+n*.012,(.02,.36,.05),R=R,bev=.003)
            for k in range(4): b.box('steel',p+n*.07+t*(-.13+k*.085),(.12,.012,.035),R=R,bev=.002)
        for k in range(4):
            for c in range(3 if k<3 else 2):
                if rng.random()<.12: continue
                rad=U(.008,.021); off=.04+c*.036+U(-.004,.004); pts=[]; mat='cable' if rng.random()<.7 else 'cablegrey'; fall=rng.random()<.10; fz=rng.integers(1,9)
                for q in range(10):
                    a,_=vp(yT-.13+k*.085+.008+rad,br[q]+.6-1.267*0,e,off); bb,_=vp(yT-.13+k*.085+.008+rad,br[q+1]+.6,e,off); a[2]=max(a[2],z0) if q==0 else a[2]; dip=U(.01,.045)+(U(.35,.8) if fall and q in(fz,) else 0); s=sag(a,bb,dip,6); s[:,0]*=1-(.05 if fall and q==fz else 0)*np.sin(np.linspace(0,np.pi,6)); pts.append(s[:-1])
                pts.append(bb[None]); b.tube(mat,np.concatenate(pts),rad,6,uvs=.5)
        for y,r in((3.72,.016),(.78 if False else 4.5,.02)): # rigid conduits + saddles
            pts=np.array([vp(y,z,e,.03)[0] for z in np.linspace(z0,z1,4)]); b.tube('rust' if y>4 else 'steel',pts,r,8,uvs=1.2)
            for z in np.arange(z0+.4,z1,1.6): p,n=vp(y,z,e,.022); b.box('steel',p,(.055,.075,.022),bev=.003)
    for x,z,e in FX:
        if z0<=z<z1:
            s=1 if e else -1; top=float(vy(4.75)); b.box('steel',(x,top-.03,z),(.09,.05,1.1),bev=.004); 
    pts=np.array([[x_*4.75,float(vy(4.75))-.06,z] for x_ in(1,) for z in np.linspace(z0,z1,4)]); [b.tube('steel',pts*[s,1,1],.013,7,uvs=1.2) for s in(-1,1)]
    done(f'cables_{i}',b,.45); put(f'cables_{i}',cast=True)
# junction boxes with vertical conduits
b=new(); b.box('green',(0,0,.07),(.34,.46,.14),bev=.012,uvs=1.5); b.box('green',(0,0,.145),(.30,.42,.012),bev=.004,uvs=1.5); b.box('steel',(.12,0,.155),(.02,.06,.015),bev=.003); done('jbox',b,.5)
b=new(); b.box('steel',(0,0,.05),(.17,.22,.10),bev=.01); done('jbox_s',b,.5)
jb=new()
for x,z,e in((0,2.65,False),(0,-17.6,False),(0,29.5,False),(0,-23.1,False),(0,12.8,True),(0,6.55,True),(0,-14.6,True),(0,-28.,True),(0,29.7,True)):
    for dz in(-.05,.05): jb.tube('steel',np.array([vp(q,z+dz*(1-.3*(q>2.5)),e,.035)[0] for q in np.linspace(1.6,3.78,14)]),.0115,7,uvs=1.2,ups=A(0,0,1)); [jb.box('steel',vp(q,z+dz,e,.03)[0],(.02,.02,.05),bev=.003) for q in(2.1,2.8,3.4)]
    if rng.random()<.6: jb.tube('rust',np.array([vp(q,z+.08,e,.035)[0] for q in np.linspace(1.4,.02,9)]),.015,7,uvs=1.2,ups=A(0,0,1))
    y=1.5; p,n=vp(y,z,e,.01); f=norm(A(n[0],n[1]*.9,0)); R=np.stack([np.cross(A(0,1,0),f),norm(np.cross(f,np.cross(A(0,1,0),f))),f],-1); put('jbox' if rng.random()<.6 else 'jbox_s',p,R)
done('jb_pipes',jb,.5); put('jb_pipes')
# corridor: conduit + caged red lamps + hanging wires
b=new()
for s,x,z0_,z1_ in((1,CX0+.05,CZ0+.1,-1.75),(1,CX0+.05,3.6,CZ1-.1),(-1,CX1-.05,-12.35,10.1)):   # runs stop short of the stair arch, the SORTIE sign and the hall passages
    n_=max(4,int((z1_-z0_)/1.8))
    for y,r in((2.02,.016),(1.95,.012)): b.tube('steel' if r>.013 else 'cable',np.stack([np.full(n_,x),y+.008*np.sin(np.arange(n_)*2.),np.linspace(z0_,z1_,n_)],-1),r,7,uvs=1.2)
    for z in(z0_,z1_):
        if abs(z-CZ0)>.2 and abs(z-CZ1)>.2: b.box('steel',(x-s*.012,1.985,z),(.075,.16,.12),bev=.006,uvs=1.2)
for z in(7.,-8.6): b.cyl('steel',(-14,2.70,z),(-14,2.60,z),.075,14); b.cyl('redlamp_n' if z>0 else 'redlamp_s',(-14,2.60,z),(-14,2.49,z),.045,12); [b.tube('steel',np.array([[-14+.065*np.cos(a),2.61,z+.065*np.sin(a)],[-14+.07*np.cos(a),2.52,z+.07*np.sin(a)],[-14+.02*np.cos(a),2.465,z+.02*np.sin(a)]]),.0035,5,ups=A(.3,0,.9)) for a in np.arange(6)*np.pi/3]
MATS['redlamp']=dict(color=(.4,.02,.01),rough=.3,metal=0.,emit=(14.,.7,.25),kind='emissive',surface='glass',scale=1.)
for q in'ns': MATS['redlamp_'+q]=dict(MATS['redlamp'],extras=dict(light='red_corridor_'+q))
for i in range(9): x,z=U(-15.2,-12.8),U(-15,13); t=np.linspace(0,1,7); L=U(.3,.8); b.tube('cable',np.stack([x+.12*np.sin(t*3+i),2.6-L*t,z+.10*np.cos(t*4+i)-.1],-1),.004,5,ups=A(1,.1,.2))
done('corridor_bits',b,.5); put('corridor_bits')
# ── folding scissor grilles ──────────────────────────────────────────────
def grille(name,wd,h,bend=0.):
    b=new(); n=int(wd/.13); xs=np.linspace(-wd/2,wd/2,n+1); f=lambda x,y:bend*np.exp(-((x+.25)/.35)**2-((y-1.0)/.6)**2)
    for i,x in enumerate(xs): y=np.linspace(.03,h,12); b.sweep('steel',[(-.010,-.006),(-.010,.006),(.010,.006),(.010,-.006)],np.stack([x+f(x,y)*.6*np.sign(x+.25),y,f(x,y)],-1),closed=True,ups=A(0,0,1),uvs=1.5)
    for y0 in np.arange(.06,h-.25,.26):
        for i in range(n):
            for s in(0,1): q=np.array([[xs[i],y0+(.24 if s else 0)],[xs[i+1],y0+(0 if s else .24)]]); y=q[:,1]; x=q[:,0]; b.sweep('rust',[(-.007,-.002),(-.007,.002),(.007,.002),(.007,-.002)],np.stack([x+f(x,y)*.6*np.sign(x+.25),y,f(x,y)+(.010 if s else -.010)],-1),closed=True,ups=A(0,0,1),uvs=1.5)
    b.box('rust',(0,.012,0),(wd,.024,.05),bev=.004,uvs=1.2); b.box('rust',(0,h+.02,0),(wd,.05,.05),bev=.004,uvs=1.2); done(name,b,.5)
grille('grille_w',2.36,2.22,.14); put('grille_w',(-18.25,1.29,0),rotY(np.pi/2)); grille('grille_e',2.06,2.35,.10); put('grille_e',(9.0,0.,-18.),rotY(np.pi/2))
# ── booth: broken panes, desk ────────────────────────────────────────────
b=new()
for i in range(3):
    z0=-5.93+i*1.287; w,h=1.21,1.10
    for s in range(26):  # shards hanging in the frame: triangles from the border
        side=rng.integers(0,4); t=U(0,1); L=U(.05,.34)*(1.7 if i==0 else 1.); wd=U(.05,.22); c={0:(t*w,0),1:(t*w,h),2:(0,t*h),3:(w,t*h)}[side]; d={0:(U(-.4,.4),1),1:(U(-.4,.4),-1),2:(1,U(-.4,.4)),3:(-1,U(-.4,.4))}[side]; a=np.array(c)-np.array(d)[::-1]*[1,-1]*wd/2; bb=np.array(c)+np.array(d)[::-1]*[1,-1]*wd/2; tip=np.array(c)+np.array(d)*L; P=np.array([a,bb,tip]); P[:,0]=np.clip(P[:,0],0,w); P[:,1]=np.clip(P[:,1],0,h); Q=np.c_[np.full(3,7.40),1.06+P[:,1],z0+.035+P[:,0]]; b.raw('glass',Q,[[0,1,2]],P)
b.box('wood',(9.75,.74,-3.6),(.75,.045,1.7),bev=.006); [b.box('wood',(9.75,.37,z),(.7,.72,.04),bev=.006) for z in(-4.4,-2.8)]; b.box('wood',(9.9,.5,-3.0),(.45,.42,.36),bev=.006); b.box('green',(10.3,1.55,-5.2),(.36,1.1,.9),bev=.01,uvs=1.5)
b.cyl('black',(9.45,.77,-3.3),(9.45,.785,-3.3),.08,14); b.tube('black',np.array([[9.45,.78,-3.3],[9.5,1.0,-3.3],[9.4,1.25,-3.3],[9.35,1.33,-3.3]]),.008,6,ups=A(0,0,1)); done('booth_bits',b,.4); put('booth_bits',surface='wood',cast=True); boxes+=[dict(c=[9.75,.38,-3.6],s=[.75,.76,1.7],surface='wood'),dict(c=[10.3,1.55,-5.2],s=[.36,1.1,.9],surface='metal')]
# gap plates / planks bridging platform edge ↔ car A doors (the 0.5 m gap would swallow the player)
b=new()
for i,z in enumerate((5.5,9.5,13.5,17.5)):
    if i%2==0: b.box('steel',(3.18,.008,z+U(-.05,.05)),(.86,.014,1.16),R=rotY(U(-.04,.04)),bev=.004,uvs=1.5); [b.box('steel',(3.18,.018,z-.45+k*.18),(.78,.006,.02),bev=.002) for k in range(6)]
    else: [b.box('wood',(3.18+U(-.05,.05),.014+.002*k,z-.46+k*.235),(U(.95,1.2),.03,.215),R=rotY(U(-.03,.03)),bev=.004) for k in range(5)]
    boxes.append(dict(c=[3.18,-.03,z],s=[.86,.09,1.2],surface='metal' if i%2==0 else 'wood'))
done('gap_plates',b,.5); put('gap_plates')
# ── tunnel barriers ──────────────────────────────────────────────────────
def beam(b,mat,c,L,h,w,R): b.sweep(mat,[(-w/2,-h/2),(-w/2,-h/2+.012),(-.006,-h/2+.014),(-.006,h/2-.014),(-w/2,h/2-.012),(-w/2,h/2),(w/2,h/2),(w/2,h/2-.012),(.006,h/2-.014),(.006,-h/2+.014),(w/2,-h/2+.012),(w/2,-h/2)],np.stack([c-R[:,2]*L/2,c+R[:,2]*L/2]),ups=R[:,1],closed=True,uvs=1.2,cap=False)
b=new()
for i in range(7): R=rotY(np.pi/2+U(-.5,.5))@rotX(U(-.35,.35)); beam(b,'rust',A(U(-1.2,1.2),BED+.5+i*.23,-42.2+U(-.5,.5)),U(3.6,5.6),.22,.14,R)
for i in range(9): b.box('sleeper',(U(-2.4,2.4),BED+.4+U(0,1.4),-41.6+U(-.6,.5)),(.22,.13,U(1.6,2.6)),R=rotY(U(0,3))@rotX(U(-.7,.7)),bev=.012,uvs=1.6)
done('barrier_n',b,.6); put('barrier_n',surface='metal'); b=new()
# burnt works-train wagon lying on its side
R=rotZ(1.25)@rotY(.10) ; c=A(.1,BED+1.0,42.1); bx=lambda m,p,s,bev=.02:b.box(m,R@np.array(p,float)+c,s,R=R@rotX(U(-.02,.02)),bev=bev,uvs=1.2)
R=rotY(np.pi/2+.12)@rotZ(.9); 
bx('burnt',(0,0,0),(1.9,.16,5.6)); bx('burnt',(-.92,.55,0),(.06,1.1,5.5)); bx('burnt',(.92,.45,0),(.06,.9,5.5)); bx('burnt',(0,.5,2.72),(1.8,1.0,.07)); bx('burnt',(0,.5,-2.72),(1.8,1.0,.07)); [bx('rust',(x,-.2,0),(.12,.24,5.6)) for x in(-.55,.55)]; 
for z in(-1.8,1.8):
    b.cyl('rust',R@A(-.72,-.42,z)+c,R@A(.72,-.42,z)+c,.06,10); [b.cyl('rust',R@A(x-.05,-.42,z)+c,R@A(x+.05,-.42,z)+c,.38,22) for x in(-.72,.72)]
MATS['burnt']=dict(MATS['rust'],color=(.20,.17,.15),grime=.6)
for i in range(6): beam(b,'burnt',A(U(-1.6,1.6),BED+.5+i*.25,41.3+U(-.5,.5)),U(2.4,4.2),.18,.12,rotY(np.pi/2+U(-.7,.7))@rotX(U(-.4,.4)))
done('barrier_s',b,.6); put('barrier_s'); boxes+=[dict(c=[0,.0,-42.2],s=[7.4,2.9,1.3],surface='metal'),dict(c=[0,.0,42.0],s=[7.4,2.9,1.5],surface='metal')]
# ── photogrammetry rubble ────────────────────────────────────────────────
have={os.path.basename(f)[4:-4] for f in glob.glob(f'{OUTD}/rub_*.glb')}
def rub(n,x,z,yaw,s=1.,y=None,tilt=0.):
    if n not in have: print('  no scan',n); return
    y=float(mound(np.array([x]),np.array([z]),False)[0]) if y is None else y; put(f'rub_{n}',(x,y,z),rotY(yaw)@rotX(tilt),s,surface='concrete')
rub('mixed',2.0,-29.6,.4,.62,-.55); rub('slabs',-1.7,-26.6,2.1,.55,-.35); rub('stones',.6,-32.6,1.2,.7,-1.15); rub('bricks',-3.0,-29.4,.9,.62,-.35); rub('bricks',3.5,-26.2,3.6,.55,-.3); rub('mixed',-.4,-23.6,2.6,.6,-1.2); rub('stones',2.4,-24.2,4.,.42,-1.05)
rub('stones',0,-43.6,0,1.35,BED-.1); rub('mixed',-.8,-41.2,1.,1.0,BED-.15); rub('slabs',1.4,-41.3,2.4,.95,BED-.1); rub('bricks',-1.8,40.6,.3,.8,BED-.05); rub('mixed',1.6,40.9,2.,.75,BED-.1)
for i in range(16):
    a=U(0,6.28); r=U(2.2,6.); x,z=.2+np.cos(a)*r*.95,-28+np.sin(a)*r; n=f'chunks{rng.integers(0,4)}'; yy=0. if abs(x)>PX+.3 else float(mound(np.array([x]),np.array([z]),False)[0]); rub(n,float(np.clip(x,-6.6,6.6)),z,U(0,6.28),U(.18,.5),max(yy,float(mound(np.array([x]),np.array([z]),False)[0]))-.03,U(-.4,.4))
for x,z,s in((9.9,-17.6,.35),(8.2,-18.5,.3),(-12.9,-14.9,.3),(-15.1,10.8,.32),(-6.9,-21.8,.35)): rub('bricks',x,z,U(0,6),s,-.02)
# tile shards + mortar crumbs fallen under the bare patches
def shards(name,n,sx,sz,seed):
    r=np.random.default_rng(seed); b=new()
    for i in range(n):
        big=r.random()<.35; k=r.integers(3,6); a=np.sort(r.random(k))*6.283; rad=(r.uniform(.02,.075) if big else r.uniform(.006,.022)); pr=np.stack([np.cos(a)*rad*r.uniform(.6,1.2,k),np.sin(a)*rad*.7*r.uniform(.6,1.2,k)],-1); h=.009 if big else rad*r.uniform(.35,.8); px=r.normal()*sx*.42; pz=r.uniform(-sz,sz); R=rotY(r.uniform(0,6.3))@rotX(r.normal()*.22)@rotZ(r.normal()*.22); c=A(px,h*.5+abs(r.normal())*.008,pz); m='tile' if big or r.random()<.25 else 'render'
        for sg in(-1,1):
            P=np.c_[pr[:,0],np.full(k,sg*h/2),pr[:,1]]; F=[[0,j,j+1] for j in range(1,k-1)]; mt=m if sg>0 else 'render'; uv=pr/(1.2 if mt=='tile' else .8)+(np.array([r.random(),(r.integers(0,8)+.5)/16.]) if mt=='tile' else r.random(2)); b.raw(mt,P@R.T+c,F,uv,N=np.tile(R@A(0,sg,0),(k,1)))
        q=np.r_[pr,pr[:1]]; P=np.stack([np.c_[q[:,0],np.full(k+1,-h/2),q[:,1]],np.c_[q[:,0],np.full(k+1,h/2),q[:,1]]]); nn=np.repeat(norm(np.c_[q[:,0],0*q[:,0],q[:,1]])[None],2,0); b.grid('render',P@R.T+c,np.stack([q,q+.01])/.8,N=(nn@R.T).reshape(-1,3))
    done(name,b,.35)
for i,(n,sx,sz) in enumerate([(170,.55,.9),(130,.45,.8),(90,.7,.6)]): shards(f'shards_{i}',n,sx,sz,40+i)
import pickle as _p
for e in(False,True):
    zs=np.arange(-37,37.5,.7); Pq,_=V(*np.meshgrid(np.linspace(.3,6.5,22) if not e else ST-np.linspace(.3,6.5,22),zs)); from build_miss import vmiss; cov=vmiss(None,None,Pq).mean(1); last=-99
    for z,c in zip(zs,cov):
        if c>.10 and z-last>1.5 and not any(o[0]==('E' if e else 'W') and o[1]-.3<z<o[2]+.3 for o in OPEN) and rng.random()<.8: put(f'shards_{rng.integers(0,3)}',((6.75+U(-.35,.25))*(1 if e else -1),.0,z),rotY(U(-.2,.2)+(np.pi if rng.random()<.5 else 0)),U(.85,1.15),surface='tile',cast=False); last=z
for x,z in((-13.4,3.),(-14.6,-4.5),(-14.9,9.5),(-12.95,-10.),(-10.,11.2),(-9.6,-14.6),(9.6,26.2),(8.5,-18.6),(-2.2,-20.),(1.2,-19.5)): put(f'shards_{rng.integers(0,3)}',(x,0 if abs(x)>3.4 else BED+.06,z),rotY(U(0,6)),1.,surface='tile',cast=False)
# hanging roots/cables in the hole
b=new()
for i in range(12): a=U(0,6.28); x,z=HOLE[0]+np.cos(a)*2.5,HOLE[1]+np.sin(a)*2.8; L=U(.6,2.2); t=np.linspace(0,1,10); b.tube('cable' if i%3 else 'rust',np.stack([x-np.cos(a)*.3*t+.10*np.sin(t*5+i),6.2-L*t,z-np.sin(a)*.3*t+.08*np.cos(t*6+i)],-1),U(.004,.014),5,ups=A(1,.1,.2))
b.cyl('rust',(-1.9,6.05,-31.4),(-1.2,5.9,-28.9),.075,14); b.cyl('steel',(2.9,6.15,-26),(1.7,5.75,-26.6),.11,16); done('hole_bits',b,.5); put('hole_bits')
import struct
for n,c in(('mixed',(.60,.70,.72)),('bricks',(.62,.60,.60)),('stones',(.74,.76,.78)),('slabs',(.85,.88,.9)),*[(f'chunks{i}',(.8,.82,.84)) for i in range(4)]):   # pull scan hues to the station's grey concrete / plaster
    p=f'{OUTD}/rub_{n}.glb'
    if not os.path.exists(p): continue
    q=open(p,'rb').read(); l=struct.unpack_from('<I',q,12)[0]; j=json.loads(q[20:20+l]); c=list(c)+[1.]
    if all(m['pbrMetallicRoughness'].get('baseColorFactor')==c for m in j['materials']): continue
    for m in j['materials']: m['pbrMetallicRoughness']['baseColorFactor']=c
    js=json.dumps(j,separators=(',',':')).encode(); js+=b' '*((-len(js))%4); r=q[20+l:]; open(p,'wb').write(struct.pack('<4sII',b'glTF',2,20+len(js)+len(r))+struct.pack('<I4s',len(js),b'JSON')+js+r)
for f in glob.glob(f'{OUTD}/*.glb'):
    n=os.path.basename(f)[:-4]
    if not n.startswith('rub_') and n not in lib: os.remove(f)
for n,r in lib.items(): write_glb(f'{OUTD}/{n}.glb',[(n,{m:q for (g,m),q in r.items()})],MATS)
json.dump(dict(instances=inst,boxes=boxes,emitters=[]),open(f'{W}/dress.json','w')); pickle.dump(dict(res=lib,inst={k:v for k,v in IN.items() if k in lib},mats=MATS,scans={k:v for k,v in IN.items() if k.startswith('rub_')}),open(f'{W}/dress.pkl','wb'))
print(len(lib),'models',sum(len(q['F']) for r in lib.values() for q in r.values()),'tris;',len(inst),'instances;',sum(len(q['F'])*len(IN[n]) for n,r in lib.items() for q in r.values()),'instanced tris')
