"""clips.py [names…] [--strip out.png] — builds every clip → work/zombies/clips/*.npz ; pack with packclips.py"""
import sys; sys.path.insert(0,__file__.rsplit('/',1)[0])
from mocap import *
from scipy.interpolate import PchipInterpolator, CubicSpline
OUT=W+'/clips'; os.makedirs(OUT,exist_ok=True); CL={}
def clip(f): CL[f.__name__]=f; return f
def keys(k,T,smooth=True):
    """[(frame,value|vec)…] → (T,…)"""
    t=np.array([a for a,_ in k],float); v=np.array([b for _,b in k],float); x=np.clip(np.arange(T),t[0],t[-1]); return PchipInterpolator(t,v,axis=0)(x) if len(t)>1 else np.repeat(v[:1],T,0)
def src(f,a=None,b=None):
    ca=f'{W}/cache/ret_{f}.npz'
    if os.path.exists(ca): z=np.load(ca); return z['R'][a:b].astype(float),z['H'][a:b].astype(float)
    k='cmu' if f[:2].isdigit() else 'style'; d=retarget(f'{SRC}/{k}/{f}.bvh',None,None,k); R,H=d['R'],d['H']; P=fk(R,H); tz=np.minimum(P[:,JI['l_toe'],1],P[:,JI['r_toe'],1]); lo,hi=(20,None) if k=='cmu' else (300//2,len(H)-60); g=np.percentile(tz[lo:hi],10)-SP[JI['l_toe'],1]; H=H-[0,g,0]; np.savez(ca,R=R.astype(f32),H=H.astype(f32)); return R[a:b].copy(),H[a:b].copy()
S_=np.diag([-1.,1,1]); MI=np.array([JI['r_'+n[2:]] if n[:2]=='l_' else JI['l_'+n[2:]] if n[:2]=='r_' else JI[n] for n in J])
def mirror(R,H): return np.einsum('ab,tjbc,cd->tjad',S_,R[:,MI],S_),H*[-1,1,1]
def add(L,n,x=0,y=0,z=0): L[:,JI[n]]=eul(np.broadcast_to(x,len(L)),np.broadcast_to(y,len(L)),np.broadcast_to(z,len(L)))@L[:,JI[n]]
def lean(L,d,neck=.35,head=.45):
    for n in('spine','spine1','spine2'): add(L,n,np.asarray(d)/3)
    add(L,'neck',-np.asarray(d)*neck); add(L,'head',-np.asarray(d)*head)
def bend(L,x=0,y=0,z=0):
    for n in('spine','spine1','spine2'): add(L,n,np.asarray(x)/3,np.asarray(y)/3,np.asarray(z)/3)
def arcs(u,v):
    u=nrm(u);v=nrm(v);x=np.cross(u,v);s=np.linalg.norm(x,axis=-1,keepdims=True); a=np.arctan2(s,(u*v).sum(-1,keepdims=True)); return x/np.maximum(s,1e-8)*a
def aim(R,j,child,d,w=1.):
    """swing global rot of joint j (and its subtree) so that the bone j→child points along d (T,3) with weight w"""
    cur=np.einsum('tab,b->ta',R[:,j],OFF[child]); r=arcs(cur,np.broadcast_to(d,cur.shape))*np.broadcast_to(np.asarray(w,float),len(R))[:,None]; q=Ro.from_rotvec(r).as_matrix(); sub=[j]
    for k in range(j+1,NJ):
        if PI[k] in sub: sub.append(k)
    for k in sub: R[:,k]=q@R[:,k]
    return R
def chest(R): """yaw-pitch frame of the chest""" ; return R[:,JI['spine2']]
def armdir(R,q,up,fo,w=1.,wf=None,rel='yaw'):
    """up/fo = direction of upper arm / forearm in (outward, up, forward) of the character"""
    sg=1 if q=='l_' else -1; F=chest(R) if rel=='chest' else RA('y',np.arctan2(chest(R)[:,0,2],chest(R)[:,2,2])); f=lambda d:np.einsum('tab,tb->ta',F,np.broadcast_to(np.asarray(d,float),(len(R),3))*[sg,1,1])
    aim(R,JI[q+'arm'],JI[q+'forearm'],f(up),w); aim(R,JI[q+'forearm'],JI[q+'hand'],f(fo),w if wf is None else wf); return R
def handto(R,H,q,tgt,w):
    """IK the hand to model-space tgt (T,3)"""
    return ik2(R,H,JI[q+'arm'],JI[q+'forearm'],JI[q+'hand'],tgt,np.broadcast_to(np.asarray(w,float),len(R)))[0]
def jaw(L,a): L[:,JI['jaw']]=RA('x',np.clip(np.broadcast_to(a,(len(L),)),0,38),True)
def retime(R,H,warp):
    """warp: source frame positions (float) per output frame"""
    w=np.clip(np.asarray(warp,float),0,len(R)-1); i=np.floor(w).astype(int); k=np.minimum(i+1,len(R)-1); f=w-i; return qblend(R[i],R[k],np.broadcast_to(f[:,None],(len(w),NJ))),H[i]*(1-f)[:,None]+H[k]*f[:,None]
def warp(k,T): return keys(k,T)
def zp(L,seed,loop=True,hunch=14,tilt=6,amp=1.,drop=0,jawo=7,shr=4,per=40):
    """zombie posture + life: hunched thorax, lolling head, tics, slack jaw"""
    T=len(L); n=lambda k,p=per:noise(T,seed*31+k,p,loop); lean(L,hunch+3*amp*n(0),.3,.35); add(L,'spine2',0,3*amp*n(1),3*amp*n(2)+tilt*.3); add(L,'neck',drop*.4+3*amp*n(3),4*amp*n(4),tilt*.4); add(L,'head',drop*.6+4*amp*n(5,28),6*amp*n(6,30),tilt+5*amp*n(7,34))
    for s,q in((1,'l_'),(-1,'r_')): add(L,q+'shoulder',0,-s*shr,s*(shr*.4+2*n(8+s))); add(L,q+'hand',6*n(11+s,22),5*n(14+s,26),0)
    jaw(L,jawo+5*n(20,22)+2.5*np.abs(n(21,9)))
def finish(name,R,H,loop,speed=0.,fing=(.45,.45),claw=.5,seed=1,vth=.35,plantit=True,ground=True,tags=(),minlen=3,cm=None,yawm=False,ym=None,**meta):
    """foot plant in world, fingers, store"""
    T=len(R); L=g2l(R)
    C={'l_':[],'r_':[]}
    if plantit:
        if loop: # tile 3 cycles in world space, plant, take the middle one
            n=T-1; v=speed/30; R3=np.concatenate([R[:-1]]*3+[R[:1]]); H3=np.concatenate([H[:-1]]*3+[H[:1]])+np.arange(3*n+1)[:,None]*[0,0,v]; R3,H3,C3=plant(R3,H3,vth=vth,minlen=minlen,ground=ground); R=R3[n:2*n+1]; H=H3[n:2*n+1]-np.arange(n,2*n+1)[:,None]*[0,0,v]; R[-1]=R[0]; H[-1]=H[0]
            for q in C3: C[q]=[(max(0,a-n),min(n,b-n)) for a,b in C3[q] if b>n and a<2*n]
        else: R,H,C=plant(R,H,cm,vth=vth,minlen=minlen,ground=ground)
        L=g2l(R)
    fingers(L,fing[0],fing[1],seed,loop,claw)
    if loop: L[-1]=L[0]
    rm=None
    if not loop and not name.startswith('hit_'):
        q=np.stack([gaussian_filter1d(np.pad(H[:,k]-H[0,k],(12,12),mode='edge'),3.)[12:-12] for k in(0,2)],1); q-=q[0]; yw=np.zeros(T); yy=np.zeros(T); R=l2g(L)
        if yawm: yw=gaussian_filter1d(np.pad(heading(R),(12,12),mode='edge'),3.)[12:-12]; yw-=yw[0]
        if ym is not None: yy=np.asarray(ym,float)
        rp=np.stack([q[:,0],yy,q[:,1]],1); H=H-rp; Y=RA('y',-yw); H=np.einsum('tab,tb->ta',Y,H); R=np.einsum('tab,tjbc->tjac',Y,R); L=g2l(R)
        if np.abs(rp).max()>.03 or np.abs(yw).max()>.05: ix=sorted(set(list(range(0,T,3))+[T-1])); rm=[[round(i/30,3),*np.round(rp[i],3).tolist(),round(float(yw[i]),3)] for i in ix]
    m=dict(duration=round((T-1)/30,4),loop=bool(loop),speed=round(float(speed),3),contacts={q[0]:[[round(a/30,3),round(b/30,3)] for a,b in C[q]] for q in C},tags=list(tags),**({'rootMotion':rm} if rm else {}),**meta)
    np.savez(f'{OUT}/{name}.npz',L=L,H=H,meta=json.dumps(m)); return L,H,m
def loco(name,f,lo=80,hi=170,rng=None,seed=1,mir=False,vth=.35,post={},arms=None,tags=(),fing=(.45,.45),claw=.5,straight=.25,sm=0,pick=0,rate=1.,bl=10,vmin=0):
    R,H=src(f)
    if rng: R,H=R[rng[0]:rng[1]],H[rng[0]:rng[1]]
    if mir: R,H=mirror(R,H)
    if sm: R=smooth(R,sm)
    o=find_loop(R,H,lo,hi,straight,vmin); c,s,e=o[pick]; R,H,v=make_loop(R,H,s,e,bl)
    if rate!=1: n=int(round((len(R)-1)/rate)); R,H=retime(R,H,np.linspace(0,len(R)-1,n+1)); v*=rate
    L=g2l(R); zp(L,seed,**post); R=l2g(L)
    if arms: R=arms(R,H)
    L,H,m=finish(name,R,H,True,v,fing,claw,seed,vth,tags=tags); print(f'{name:14s} src {f} [{s},{e}] cost {c:.2f} dur {m["duration"]} speed {v:.2f}',flush=True); return L,H,m
sin=lambda T,k,ph=0:np.sin(np.linspace(0,2*np.pi*k,T)+ph)
# ───────── locomotion ─────────
def W_(R,s,p=40): return noise(len(R),s,p)
@clip
def shamble_1(): return loco('shamble_1','120_22',60,150,(45,330),1,straight=.5,post=dict(hunch=4,tilt=5,amp=.8),tags=['shamble','walker'])
@clip
def shamble_2():
    def a(R,H): armdir(R,'r_',(.25,-.85,.35),(.05,-.2,.95),.75+.15*W_(R,5)); return R
    return loco('shamble_2','DragLeftLeg_FW',90,170,(250,5100),2,post=dict(hunch=16,tilt=-9),arms=a,tags=['shamble','walker','limp'])
@clip
def shamble_3(): return loco('shamble_3','Drunk_FW',90,190,(250,3700),3,straight=.4,post=dict(hunch=15,tilt=8,amp=1.4,drop=8),rate=.85,tags=['shamble','walker','drunk'])
@clip
def shamble_4():
    def a(R,H): armdir(R,'l_',(.3,-.95,.1),(.12,-.9,.4),.9); armdir(R,'r_',(.2,-.5,.8),(-.05,-.1,1),.35+.2*W_(R,3)); return R
    return loco('shamble_4','Zombie_FW',90,170,(250,4900),4,post=dict(hunch=10,tilt=-12),arms=a,tags=['shamble','walker','reach'])
@clip
def shamble_5(): return loco('shamble_5','91_25',90,190,(330,740),5,mir=True,straight=.5,post=dict(hunch=8,tilt=10,drop=10),tags=['shamble','walker','limp','slow'])
@clip
def shamble_6():
    def a(R,H): armdir(R,'l_',(.45,-.8,.35),(.0,-.35,.9),.6); armdir(R,'r_',(.45,-.85,.25),(.05,-.5,.85),.6+.2*W_(R,9)); return R
    return loco('shamble_6','OnToesCrouched_FW',80,160,(250,4500),6,post=dict(hunch=8,tilt=6,amp=1.2),arms=a,tags=['shamble','stalk','screamer'])
@clip
def shamble_7(): return loco('shamble_7','LimpRight_FW',80,170,(250,4500),7,post=dict(hunch=20,tilt=-6,drop=12,amp=1.2),tags=['shamble','walker','limp'])
@clip
def walk_1():
    def a(R,H): armdir(R,'l_',(.3,-.6,.7),(-.05,-.1,1),.7+.2*W_(R,3)); armdir(R,'r_',(.35,-.8,.45),(.0,.0,1),.55+.25*W_(R,4)); return R
    return loco('walk_1','BentForward_FW',60,140,(250,3400),8,post=dict(hunch=-8,tilt=6,amp=1.2,jawo=12),arms=a,rate=1.25,tags=['fastwalk','walker'],claw=.8)
@clip
def walk_2(): return loco('walk_2','Drunk_FR',36,110,None,9,straight=.5,vth=.6,post=dict(hunch=18,tilt=-7,amp=1.2,jawo=12),tags=['fastwalk','walker'],claw=.7,vmin=1.3)
@clip
def walk_3(): return loco('walk_3','Heavyset_FW',60,140,(250,3500),10,post=dict(hunch=12,tilt=4,amp=.7,shr=8),tags=['fastwalk','brute'],rate=1.1,claw=.6,vmin=.8)
def runarms(a,b,s):
    def f(R,H):
        armdir(R,'l_',(.3,-.35,.9),(-.1,.05,1),np.clip(a+.25*W_(R,s,14),0,1)); armdir(R,'r_',(.35,-.45,.85),(-.1,.0,1),np.clip(b+.25*W_(R,s+1,14),0,1)); return R
    return f
@clip
def run_1(): return loco('run_1','16_35',18,60,None,11,straight=.6,vth=1.2,post=dict(hunch=26,tilt=5,amp=1.3,jawo=18,per=20),arms=runarms(.35,.75,1),tags=['sprint','runner'],claw=1,bl=6,vmin=3.4,rate=1.1)
@clip
def run_2(): return loco('run_2','WildArms_FR',36,110,None,12,straight=.6,vth=1.,post=dict(hunch=22,tilt=-6,amp=1.2,jawo=16,per=20),rate=1.45,tags=['sprint','runner'],claw=1,bl=8,vmin=1.9)
@clip
def run_3(): return loco('run_3','127_03',18,60,None,13,straight=.8,vth=1.4,post=dict(hunch=30,tilt=8,amp=1.5,jawo=20,per=18),arms=runarms(.8,.5,7),tags=['sprint','runner'],claw=1,bl=6,vmin=3.6,rate=1.2)
@clip
def run_4(): return loco('run_4','Rushed_FR',30,90,None,14,straight=.6,vth=1.,post=dict(hunch=24,tilt=-9,amp=1.2,jawo=15,per=20),arms=runarms(.2,.45,4),rate=1.3,tags=['sprint','runner','walker'],claw=.9,bl=8,vmin=2.)
# ───────── idles ─────────
def idle(name,f,seed,dur,post,arms=None,tags=(),extra=None,rng=(200,-60),fing=(.45,.45)):
    R,H=src(f,*rng); n=dur*30; o=find_loop(R,H,n-12,n+12,9.); c,s,e=o[0]; y=heading(R)[s]; R,H=yawrot(R,H,-y,H[s]*[1,0,1]); L_=e-s; RR=R[s:e+1].copy(); HH=H[s:e+1].copy(); bl=min(20,s) or 15
    for i in range(bl+1):
        w=i/bl; w=w*w*(3-2*w); k=L_-bl+i; j=max(0,s-bl+i); RR[k]=qblend(R[s+k],R[j],w); HH[k]=H[s+k]*(1-w)+H[j]*w
    RR[-1]=RR[0]; HH[-1]=HH[0]; L=g2l(RR); zp(L,seed,**post)
    if extra: extra(L,HH)
    R=l2g(L); 
    if arms: R=arms(R,HH)
    r=finish(name,R,HH,True,0,fing,.5,seed,.5,tags=['idle',*tags]); print(name,'cost',round(float(c),2),r[2]['duration'],flush=True); return r
HANG=lambda a,b:(lambda R,H:armdir(armdir(R,'l_',(.22,-.95,.2),(.05,-.85,.5),a),'r_',(.2,-.95,.15),(.05,-.8,.55),b))
@clip
def idle_1(): return idle('idle_1','Drunk_ID',21,5,dict(hunch=18,tilt=9,amp=1.6,drop=10),HANG(.4,.4))
@clip
def idle_2(): return idle('idle_2','DragLeftLeg_ID',22,6,dict(hunch=22,tilt=-13,amp=1.3,drop=14),HANG(.3,.8))
@clip
def idle_3(): return idle('idle_3','OnToesCrouched_ID',23,4,dict(hunch=6,tilt=6,amp=1.8,jawo=11,per=26),lambda R,H:armdir(armdir(R,'l_',(.45,-.8,.4),(0,-.4,.9),.6),'r_',(.45,-.85,.3),(0,-.5,.85),.6),['runner'])
@clip
def sniff():
    def x(L,H): T=len(L); u=keys([(0,0),(18,1),(70,1),(90,0),(T-1,0)],T); add(L,'neck',-14*u,22*u*np.sin(np.arange(T)/13.),0); add(L,'head',-18*u+3*u*np.sin(np.arange(T)*1.1),16*u*np.sin(np.arange(T)/13.-.5),6*u); jaw(L,6+u*3)
    return idle('sniff','Drunk_ID',24,4,dict(hunch=16,tilt=4,amp=.7,drop=2),HANG(.4,.4),['sniff'],x)
@clip
def twitch():
    def x(L,H):
        T=len(L); r=np.random.default_rng(5)
        for c in(14,19,43,47,52,83):
            g=np.exp(-((np.arange(T)-c)/2.2)**2)-.4*np.exp(-((np.arange(T)-c-5)/3.)**2); s=r.choice([-1,1]); add(L,'head',8*g,16*s*g,20*s*g); add(L,'spine2',5*g,-7*s*g,5*s*g); q=r.choice(['l_','r_']); add(L,q+'arm',-22*g,0,14*g*(1 if q=='l_' else -1)); add(L,q+'hand',-25*g)
    return idle('twitch','DragLeftLeg_ID',25,4,dict(hunch=20,tilt=-8,amp=1.,drop=8),HANG(.5,.5),['twitch'],x,rng=(260,-40))
def turn(name,sgn):
    best=None
    for f in('Zombie_TR1','DragLeftLeg_TR1','Drunk_TR1','LimpLeft_TR1','120_22','91_25'):
        try: R,H=src(f)
        except FileNotFoundError: continue
        y=gaussian_filter1d(heading(R),4)
        for n in(30,36,42,48):
            d=y[n:]-y[:-n]; dist=np.linalg.norm(H[n:]-H[:-n],axis=1)
            for m in(1,-1):
                c=np.abs(d*m-sgn*np.pi/2)*2+dist*2+np.abs(np.gradient(y))[n:]*3+np.abs(np.gradient(y))[:-n]*3; c[:200 if f[0]!='1' and f[0]!='9' else 40]=9; i=int(np.argmin(c))
                if best is None or c[i]<best[0]: best=(c[i],f,i,n,m)
    c,f,i,n,m=best; R,H=src(f); 
    if m<0: R,H=mirror(R,H)
    R,H=yawrot(R[i:i+n+1],H[i:i+n+1],-gaussian_filter1d(heading(R),4)[i],H[i]*[1,0,1]); L=g2l(R); zp(L,31,False,12,5*sgn); R=l2g(L); armdir(R,'l_',(.3,-.9,.3),(.05,-.6,.8),.6); armdir(R,'r_',(.3,-.9,.2),(.05,-.7,.7),.6); y=heading(R); print(name,f,i,n,'turn',round(float(y[-1]-y[0]),2),'dist',H[-1]-H[0],flush=True)
    return finish(name,R,H,False,0,vth=.5,tags=['turn'],yawm=True,turn=round(float(y[-1]-y[0]),3))
@clip
def turn_l(): return turn('turn_l',1)
@clip
def turn_r(): return turn('turn_r',-1)
# ───────── attacks ─────────
def base_stance(T,seed=3):
    """hunched ready stance held with life, feet planted (from idle_1 first frames)"""
    z=np.load(OUT+'/idle_1.npz'); i=np.arange(T)%(len(z['L'])-1); return z['L'][i].copy(),z['H'][i].copy()
def fromidle(R,H,a=7,b=9,idle='idle_1'):
    """ease from/to the idle_1 stance at the ends so that blends are clean. hips keep their own world path"""
    z=np.load(f'{OUT}/{idle}.npz'); R0=l2g(z['L'][:1])[0]; T=len(R); w=np.ones(T); w[:a]=np.linspace(0,1,a); w[T-b:]=np.minimum(w[T-b:],np.linspace(1,0,b)); w=w*w*(3-2*w); hy=heading(R); Y0=RA('y',hy[0]); 
    Q=np.einsum('tab,jbc->tjac',RA('y',hy),R0); H=H.copy(); H[:,1]=z['H'][0,1]*(1-w)+H[:,1]*w; return qblend(Q,R,w[:,None]),H
def norm0(R,H,i=0): return yawrot(R,H,-heading(R)[i],H[i]*[1,0,1])
def attack(name,f,a,b,hit,mir=False,post=None,spd=1.,layer=None,hand='r',jawk=None,tags=(),curl=.25,seed=40,ends=(6,9),vth=.45,strike=None):
    R,H=src(f,a,b)
    if mir: R,H=mirror(R,H)
    R=smooth(R,.6); T=int(round((len(R)-1)/spd))+1; R,H=retime(R,H,np.linspace(0,len(R)-1,T)); R,H=norm0(R,H); h=int((hit-a)/spd); L=g2l(R); p=dict(hunch=16,tilt=5,amp=.8,jawo=8); p.update(post or {}); zp(L,seed,False,**p); u=keys([(0,0),(max(1,h-7),.4),(h,1),(min(T-1,h+8),.7),(T-1,0)] if h>8 else [(0,0),(h,1),(T-1,0)],T); jaw(L,8+24*u); add(L,'neck',-6*u); add(L,'head',-8*u); R=l2g(L)
    if layer: R,H=layer(R,H,h,T)
    if strike: # steer so that the blow lands straight ahead
        P=fk(R,H); d=P[h,JI[strike+'hand']]-P[h,JI['spine2']]; hy=heading(R); yo=keys([(0,-hy[0]-.15),(max(2,h-7),-hy[max(2,h-7)]*.45),(h,-np.arctan2(d[0],d[2])),(h+8,-np.arctan2(d[0],d[2])*.9),(T-1,-hy[-1])],T); Y=RA('y',yo); c=H*[1,0,1]; R=np.einsum('tab,tjbc->tjac',Y,R); dH=np.gradient(c,axis=0); H=H*[0,1,0]+np.cumsum(np.einsum('tab,tb->ta',Y,dH),0)
    P=fk(R,H); lo=np.minimum(P[:,JI['l_toe'],1],P[:,JI['r_toe'],1]); H=H-[0,np.percentile(lo[4:-4],15)-SP[JI['l_toe'],1],0]
    R,H=fromidle(R,H,*ends); g=keys([(0,.5),(max(1,h-4),.15),(h,.2),(min(T-1,h+5),.95),(T-1,.5)],T); r=finish(name,R,H,False,0,(g,g),1.,seed,vth,tags=['attack',*tags],hit=round(h/30,3),hand=hand); P=fk(l2g(r[0]),r[1]); print(name,'T',T,'hit',h,'reach l/r',np.round(P[h,[JI['l_hand'],JI['r_hand']]],2).tolist(),'end',np.round(r[1][-1],2),flush=True); return r
def off_arm(q,w=.6,up=(.35,-.75,.5),fo=(-.1,-.1,1)): return lambda R,H,h,T:(armdir(R,q,up,fo,keys([(0,.1),(h,w),(T-1,.1)],T)),H)
@clip
def attack_r(): return attack('attack_r','56_02',768,814,790,post=dict(hunch=20,tilt=-6),layer=off_arm('l_',.5),tags=['overhand'])
@clip
def attack_l():
    def l(R,H,h,T): armdir(R,'l_',(.12,-.12,1),(-.35,-.15,.9),keys([(0,0),(h-4,.1),(h,.75),(h+4,.4),(T-1,0)],T)); return off_arm('r_',.5)(R,H,h,T)
    return attack('attack_l','113_13',38,82,54,True,dict(hunch=18,tilt=6),layer=l,hand='l',tags=['hook','step'],strike='l_')
@clip
def attack_double():
    def l(R,H,h,T):
        for q in('l_','r_'): armdir(R,q,(.12,-.05,1),(-.12,-.45,.9),keys([(0,0),(h-3,.0),(h,.85),(h+5,.5),(T-1,0)],T))
        return R,H
    return attack('attack_double','120_02',160,197,184,post=dict(hunch=6,tilt=3),layer=l,hand='both',tags=['slam','brute'],spd=.95)
@clip
def attack_bite():
    def l(R,H,h,T):
        k=keys([(0,0),(h-9,.8),(h-2,1),(h+8,1),(T-1,0)],T)
        for q in('l_','r_'): armdir(R,q,(.25,-.12,1),(-.3,-.05,.95),k)
        L=g2l(R); s=keys([(0,0),(h-6,-10),(h,20),(h+4,14),(h+8,22),(h+12,14),(T-1,0)],T); bend(L,s*.8); add(L,'neck',s*.7); add(L,'head',-s*.8,0,keys([(0,0),(h-5,-6),(h,14),(h+6,-14),(h+11,12),(T-1,0)],T)); jaw(L,keys([(0,8),(h-7,20),(h-2,36),(h+1,4),(h+4,30),(h+7,4),(h+11,24),(T-1,8)],T)); H=H+keys([(0,(0,0,0)),(h-6,(0,-.02,-.04)),(h,(0,-.05,.16)),(h+10,(0,-.05,.17)),(T-1,(0,0,.1))],T); return l2g(L),H
    return attack('attack_bite','54_12',234,282,256,post=dict(hunch=8,tilt=4),layer=l,hand='mouth',tags=['bite','grab'])
@clip
def attack_lunge():
    def l(R,H,h,T):
        k=keys([(0,0),(h-6,.6),(h,1),(h+10,.8),(T-1,0)],T)
        for q in('l_','r_'): armdir(R,q,(.18,.05,1),(-.12,-.05,1),k)
        L=g2l(R); bend(L,keys([(0,0),(h-8,-4),(h,22),(h+10,16),(T-1,0)],T)); return l2g(L),H
    return attack('attack_lunge','113_13',140,190,160,True,dict(hunch=16,tilt=-4),layer=l,hand='both',tags=['lunge','runner'],spd=1.1,strike='l_')
# ───────── hit reacts (short impulse layers on the stance) ─────────
def react(name,imp,T=22,step=None,tags=(),hipk=None,armk=None):
    L,H=base_stance(T); t=np.arange(T)/30.; e=lambda d=0,w=13.,z=.42:np.where(t>=d,np.exp(-w*z*(t-d))*np.sin(w*np.sqrt(1-z*z)*np.maximum(t-d,0)),0)*1.9; fade=keys([(0,1),(T-8,1),(T-1,0)],T)
    for n,(x,y,z,d) in imp.items(): g=e(d)*fade; add(L,n,x*g,y*g,z*g)
    if hipk: H=H+(e(.02,9.)*fade)[:,None]*np.array(hipk)
    jaw(L,8+16*np.abs(e())*fade); R=l2g(L)
    if armk: 
        for q,up,fo,w in armk: armdir(R,q,up,fo,np.clip(e(.03,8.)*fade,0,1)*w)
    return finish(name,R,H,False,0,(.3,.3),.9,50,.8,tags=['hit',*tags],ground=False,cm={'l_':np.ones(T,bool),'r_':np.ones(T,bool)})
FL=lambda q,w=.8:(q,(.75,-.35,.2),(.45,.1,.8),w)
@clip
def hit_head_l(): return react('hit_head_l',{'head':(-12,-38,-26,0),'neck':(-10,-22,-16,.01),'spine2':(-5,-16,-6,.03),'spine1':(-3,-9,-3,.04)},armk=[FL('r_',.5)],hipk=(-.05,-.01,-.04))
@clip
def hit_head_r(): return react('hit_head_r',{'head':(-12,38,26,0),'neck':(-10,22,16,.01),'spine2':(-5,16,6,.03),'spine1':(-3,9,3,.04)},armk=[FL('l_',.5)],hipk=(.05,-.01,-.04))
@clip
def hit_head_b(): return react('hit_head_b',{'head':(-48,5,8,0),'neck':(-30,0,4,.01),'spine2':(-18,4,0,.03),'spine1':(-10,0,0,.04),'spine':(-6,0,0,.05)},24,armk=[FL('l_',.7),FL('r_',.7)],hipk=(0,-.02,-.09))
@clip
def hit_chest(): return react('hit_chest',{'spine2':(-20,6,4,0),'spine1':(-12,3,0,.01),'neck':(20,0,0,.02),'head':(24,-6,5,.03)},22,armk=[(q,(.45,-.4,.85),(.1,-.1,1),.8) for q in('l_','r_')],hipk=(0,-.02,-.1))
@clip
def hit_gut(): return react('hit_gut',{'spine':(24,0,0,0),'spine1':(20,4,0,.01),'spine2':(12,-4,3,.02),'neck':(-8,0,0,.03),'head':(14,0,4,.04)},26,armk=[(q,(.2,-.8,.5),(-.75,-.25,.6),.8) for q in('l_','r_')],hipk=(0,-.05,-.13))
@clip
def hit_shoulder_l(): return react('hit_shoulder_l',{'spine2':(-8,-0,-6,0),'spine1':(-4,20,-4,.01),'spine':(0,12,0,.02),'l_shoulder':(0,-18,8,0),'neck':(0,-14,0,.02),'head':(4,-12,-10,.03)} ,22,armk=[('l_',(.8,-.45,-.5),(.6,-.4,-.1),.9)],hipk=(-.02,0,-.06))
@clip
def hit_shoulder_r(): return react('hit_shoulder_r',{'spine2':(-8,0,6,0),'spine1':(-4,-20,4,.01),'spine':(0,-12,0,.02),'r_shoulder':(0,18,-8,0),'neck':(0,14,0,.02),'head':(4,12,10,.03)},22,armk=[('r_',(.8,-.45,-.5),(.6,-.4,-.1),.9)],hipk=(.02,0,-.06))
def legreact(name,mir):
    T=40; L,H=base_stance(T); 
    if mir: R,H=mirror(l2g(L),H); L=g2l(R)
    k=keys([(0,0),(5,1),(11,.75),(20,.5),(32,.12),(T-1,0)],T); H=H+k[:,None]*[.10,-.19,.06]; bend(L,16*k,-8*k,-13*k); add(L,'head',-10*k,0,14*k); jaw(L,8+16*k); R=l2g(L); armdir(R,'l_',(.35,-.85,.35),(-.05,-.75,.6),k*.8); armdir(R,'r_',(.95,-.1,.15),(.7,.2,.6),k*.7); P=fk(R,H); c={'l_':np.ones(T,bool),'r_':np.ones(T,bool)}; 
    if mir: R,H=mirror(R,H)
    return finish(name,R,H,False,0,(.35,.35),.7,51,.8,tags=['hit','stumble'],ground=False,cm=c)
@clip
def hit_leg_l(): return legreact('hit_leg_l',False)
@clip
def hit_leg_r(): return legreact('hit_leg_r',True)
# ───────── falls / get up ─────────
def seq(name,f,a,b,W=None,T=None,post=None,mir=False,yaw0=None,ends=None,tags=(),jawk=8,layer=None,plantit=True,rng_g=None,**meta):
    R,H=src(f,a,b); 
    if mir: R,H=mirror(R,H)
    R=smooth(R,.8)
    if W is not None: R,H=retime(R,H,warp(W,T))
    i=0 if yaw0 is None else yaw0; R,H=yawrot(R,H,-heading(R)[i],H[i]*[1,0,1]); L=g2l(R)
    if post is not None: 
        w=np.asarray(post(len(L)))[...,None,None] if callable(post) else 1; L0=L.copy(); zp(L,60,False,14,6,1.,6); L=qblend(L0,L,np.broadcast_to((post(len(L)))[:,None],L.shape[:2]))
    jaw(L,jawk+3*noise(len(L),9,15,False)); R=l2g(L)
    if layer: R,H=layer(R,H)
    if ends: R,H=fromidle(R,H,*ends)
    H=noclip(R,H); R=hfloor(R,H); r=finish(name,R,H,False,0,(.4,.4),.6,61,.35,plantit=plantit,ground=False,tags=tags,**meta); print(name,'T',len(R),'hips y',np.round(r[1][[0,-1],1],2),'end',np.round(r[1][-1],2),'yaw end',round(float(heading(l2g(r[0]))[-1]),2),flush=True); return r
RAD=np.array([.04 if any(k in n for k in('hand','thumb','index','mid')) else .02 if 'toe' in n else .05 if 'foot' in n else .055 if n.endswith('leg') and 'up' not in n else .08 if 'upleg' in n else .045 if 'arm' in n else .09 if n in('head','jaw') else .06 if n=='neck' else .1 if n in('spine','spine1','spine2') else .11 if n=='hips' else .06 for n in J]); RAD[0]=-9
def noclip(R,H,s=2.):
    """raise the body when joints would sink into the floor (capsule radii)"""
    P=fk(R,H); d=np.maximum(0,(RAD-P[:,:,1])[:,[JI[n] for n in('hips','spine1','spine2','head','l_leg','r_leg','l_forearm','r_forearm','l_hand','r_hand')]]).max(1); return H+np.stack([d*0,gaussian_filter1d(d,s),d*0],1)
def hfloor(R,H,fl=0.,z0=None):
    """hands never sink into the floor: IK the wrist up, then flatten palm + fingers"""
    for q in('l_','r_'):
        h,m=JI[q+'hand'],JI[q+'mid1']; P=fk(R,H); y=P[:,h,1]-fl; k=np.log1p(np.exp((.045-y)/.012))*.012; k=np.where(k<1e-3,0,k)
        if k.max()>0: R=ik2(R,H,JI[q+'arm'],JI[q+'forearm'],h,P[:,h]+k[:,None]*[0,1,0],np.ones(len(R)))[0]
        for a,b in((h,m),(m,JI[q+'mid2']),(JI[q+'index1'],JI[q+'index2']),(JI[q+'thumb1'],JI[q+'thumb2'])):
            P=fk(R,H); d=P[:,b]-P[:,a]; L_=np.linalg.norm(d,axis=1); need=.022+fl-P[:,a,1]; dy=np.maximum(d[:,1],np.minimum(need,L_*.9)); hz=np.sqrt(np.maximum(L_**2-dy**2,1e-8)); dh=nrm(d*[1,0,1]+1e-9); aim(R,a,b,dh*hz[:,None]+dy[:,None]*[0,1,0],(d[:,1]<need).astype(float)[:]) if (d[:,1]<need).any() else None
    return R
UP=lambda a,b:(lambda T:keys([(0,0),(a,0),(b,1),(T-1,1)],T))
@clip
def getup_front(): return seq('getup_front','140_01',12,150,post=UP(70,115),ends=(0,14),tags=['getup'],yaw0=-1)
@clip
def getup_back(): return seq('getup_back','140_08',14,172,W=[(0,0),(125,157)],T=126,post=UP(70,110),ends=(0,14),tags=['getup'],yaw0=-1)
@clip
def knockdown_back():
    def l(R,H): T=len(R); [armdir(R,q,(.8,.1,.55),(.5,.35,.7),keys([(0,0),(6,.6),(15,.8),(24,.3),(T-1,.1)],T)) for q in('l_','r_')]; L=g2l(R); add(L,'head',keys([(0,0),(8,24),(15,20),(18,-14),(21,3),(T-1,0)],T)); H=H+keys([(0,(0,0,0)),(18,(0,0,-.55)),(26,(0,0,-.7)),(T-1,(0,0,-.72))],T); return l2g(L),H
    return seq('knockdown_back','90_18',18,62,tags=['knockdown'],ends=(5,1),layer=l,jawk=14,impact=.52)
@clip
def knockdown_front(): return seq('knockdown_front','140_01',12,150,W=[(0,132),(5,122),(12,92),(20,58),(26,22),(29,6),(44,0)],T=45,tags=['knockdown'],ends=(6,1),jawk=14,impact=.86,plantit=False)
@clip
def death_1(): # shot in the chest: thrown back, one arm flung
    def l(R,H): T=len(R); armdir(R,'l_',(.9,.3,.2),(.6,.6,.3),keys([(0,0),(7,.8),(18,.8),(T-1,.6)],T)); L=g2l(R); bend(L,0,keys([(0,0),(8,-22),(20,-14),(T-1,-8)],T)); add(L,'head',keys([(0,0),(4,-25),(12,16),(18,-12),(T-1,-4)],T),keys([(0,0),(20,20),(T-1,26)],T)); return l2g(L),H+keys([(0,(0,0,0)),(18,(0,0,-.4)),(T-1,(0,0,-.5))],T)
    return seq('death_1','90_18',19,75,tags=['death','back'],ends=(4,1),layer=l,jawk=16,ragdollAt=.35)
@clip
def death_2(): # legs switch off, straight down then forward
    return seq('death_2','140_01',12,150,W=[(0,132),(7,112),(15,88),(24,60),(31,22),(34,4),(55,0)],T=56,tags=['death','front'],ends=(6,1),jawk=12,plantit=False,ragdollAt=.5)
@clip
def death_3(): # crumples to the side
    return seq('death_3','140_03',14,165,W=[(0,148),(7,128),(16,96),(26,52),(33,20),(37,4),(58,0)],T=59,tags=['death','side'],ends=(6,1),jawk=12,plantit=False,ragdollAt=.55)
@clip
def death_4(): # head shot: instant limp, sits back and rolls over
    return seq('death_4','140_08',14,172,W=[(0,150),(6,132),(13,112),(22,78),(31,38),(36,14),(58,0)],T=59,tags=['death','back','headshot'],ends=(5,1),jawk=18,plantit=False,ragdollAt=.45)
# ───────── crawls ─────────
@clip
def crawl_1():
    R,H=src('133_01',140,236); o=find_loop(R,H,34,74,9.); c,s,e=o[0]; R,H,v=make_loop(R,H,s,e,6); L=g2l(R); T=len(L); add(L,'neck',-12); add(L,'head',-14+4*noise(T,3,20),7*noise(T,4,24),9+6*noise(T,5,24)); jaw(L,12+5*noise(T,6,14)); R=l2g(L); P=fk(R,H); H=H+[0,.055-np.percentile(P[:,[JI['l_leg'],JI['r_leg']],1].min(1),20),0]; R=hfloor(R,H)
    print('crawl_1',s,e,round(float(c),2),'speed',round(v,2)); return finish('crawl_1',R,H,True,v,(.3,.3),.6,70,plantit=False,tags=['crawl'])
def prone(T,k=1):
    """prone drag-crawl on the elbows/hands: arms pull alternately, chest sways, legs trail limp"""
    ph=np.linspace(0,2*np.pi*k,T); z=np.load(OUT+'/idle_1.npz'); R=np.tile(np.eye(3),(T,NJ,1,1)); L=g2l(R); sw=np.sin(ph); H=np.stack([.05*sw,.13+.012*np.cos(2*ph),0*ph],1)
    L[:,1]=eul(82+3*np.cos(2*ph),0*ph,0*ph)@eul(0*ph,8*sw,6*np.cos(ph)); 
    for n in('spine','spine1','spine2'): add(L,n,-13+1.5*np.cos(2*ph),0,0); L[:,JI[n]]=L[:,JI[n]]@eul(0*ph,-7*sw,6*np.cos(ph))
    add(L,'neck',-24+3*np.cos(2*ph)); add(L,'head',-22+4*np.sin(2*ph+.6),5*noise(T,8,20),8+6*noise(T,9,22))
    for s,q in((1,'l_'),(-1,'r_')): add(L,q+'upleg',6+4*np.sin(ph+s),6*s*np.sin(ph),-5*s); add(L,q+'leg',9+7*np.sin(ph+1.3*s)); add(L,q+'foot',38)
    return L,H,ph
def crawlarms(L,H,ph,v,T):
    R=l2g(L)
    for s,q in((1,'l_'),(-1,'r_')):
        u=((ph+(0 if s>0 else np.pi))/(2*np.pi))%1; st=.62  # stance fraction: hand fixed in world → moves back at −v
        cyc=(T-1)/30; dz=v*cyc*st; reach=np.where(u<st,.68-dz*(u/st),.68-dz+dz*(1-np.cos(np.pi*(u-st)/(1-st)))/2); lift=np.where(u<st,.035,.035+.11*np.sin(np.pi*(u-st)/(1-st))); P=fk(R,H); tgt=np.stack([s*(.25+.05*np.where(u<st,0,np.sin(np.pi*(u-st)/(1-st)))),lift,P[:,JI['spine2'],2]*0+.42+reach*.62],1)
        armdir(R,q,(.75,-.1,.6),(-.1,-.25,1),1.); R=handto(R,H,q,tgt,1.); 
        fl=np.where(u<st,1,.4)[:,None]; hd=nrm(np.stack([-.15*s*np.ones(T),np.where(u<st,-.05,-.35),np.ones(T)],1)); aim(R,JI[q+'hand'],JI[q+'mid1'],hd,.9)
    return R
@clip
def crawl_2():
    T=49; v=.42; L,H,ph=prone(T); jaw(L,14+6*noise(T,3,12)); R=crawlarms(L,H,ph,v,T); return finish('crawl_2',R,H,True,v,(.35,.35),.9,71,plantit=False,tags=['crawl','crawler','legless'])
@clip
def crawl_attack():
    T=34; L,H,ph=prone(T,0); k=keys([(0,0),(8,-.35),(13,1),(18,.8),(T-1,0)],T); bend(L,-16*k); add(L,'neck',-8*k); jaw(L,12+22*np.maximum(0,k)); H=H+np.outer(k,[0,.05,.12]); R=l2g(L); armdir(R,'l_',(.75,-.3,.5),(-.1,-.25,1),1.); R=handto(R,H,'l_',np.tile([.3,.035,.62],(T,1)),1.); armdir(R,'r_',(.6,.1,.75),(-.1,-.1,1),1.); tg=keys([(0,(-.3,.035,.62)),(7,(-.34,.42,.52)),(13,(-.06,.34,1.0)),(18,(-.0,.12,.92)),(T-1,(-.3,.035,.62))],T); R=handto(R,H,'r_',tg,1.); aim(R,JI['l_hand'],JI['l_mid1'],np.array([-.15,-.05,1]),.9); aim(R,JI['r_hand'],JI['r_mid1'],keys([(0,(.15,-.05,1)),(7,(.1,.8,.6)),(13,(.1,-.3,1)),(T-1,(.15,-.05,1))],T),.9); return finish('crawl_attack',R,H,False,0,(.3,.3),1.,72,plantit=False,tags=['attack','crawl','crawler'],hit=.43,hand='r')
# ───────── traversal ─────────
@clip
def climb_ledge():
    """slaps both hands on a 1.15 m ledge whose face is 0.45 m ahead, heaves the chest over, drags the legs up, rises (tail = getup_front)"""
    LH,LZ=1.15,.45; g=np.load(OUT+'/getup_front.npz'); n0=52; Lg,Hg=g['L'][n0:],g['H'][n0:]+[0,LH,0]; A=50; L,H=base_stance(A); H=H*[0,1,0]; R0=l2g(L); k=np.arange(A)
    L2,_,_=prone(A,0); pit=keys([(0,0),(8,22),(14,30),(22,34),(30,58),(38,76),(A-1,84)],A); P2=l2g(L2); base=RA('x',np.radians(pit-82)); P2=np.einsum('tab,tjbc->tjac',base,P2); w=keys([(0,0),(9,.55),(20,.9),(30,1),(A-1,1)],A); R=qblend(R0,P2,w[:,None]); L=g2l(R)
    bend(L,keys([(0,0),(10,14),(20,10),(30,-4),(A-1,0)],A),7*np.sin(k/4.),5*np.sin(k/5.)); jaw(L,12+8*np.abs(np.sin(k/6.))); R=l2g(L)
    y0=H[0,1]; H=keys([(0,(0,y0,0)),(8,(0,y0-.10,-.02)),(14,(.01,y0-.16,.02)),(22,(.02,y0+.16,.08)),(30,(.02,1.22,.26)),(38,(.01,1.32,.50)),(A-1,(0,1.36,.72))],A)
    P=fk(R,H); fy=SP[JI['l_foot'],1]; f0={q:fk(R0,np.repeat(np.array([[0,y0,0.]]),A,0))[0,JI[q+'foot']] for q in('l_','r_')}
    for s_,q,d in((1,'l_',0),(-1,'r_',4)):
        f=f0[q]; tg=keys([(0,f),(15+d//2,f),(21+d,(f[0],.42,LZ-.16)),(27+d,(f[0]*1.1,.74,LZ-.10)),(34+d,(f[0]*1.8,LH+.22,LZ-.12)),(A-1,(f[0]*1.3,LH+.11,LZ-.02))],A); R=ik2(R,H,JI[q+'upleg'],JI[q+'leg'],JI[q+'foot'],tg,keys([(0,1),(34+d,1),(A-1,.6)],A))[0]
        P=fk(R,H); h0=P[0,JI[q+'hand']]; top=np.array([s_*.27,LH+.035,LZ+.16]); hg=keys([(0,h0),(7+d//2,(s_*.33,1.42,.36)),(11+d//2,top),(26,top+[0,0,.02]),(32+d//2,top+[s_*.03,.10,.28]),(37+d//2,top+[s_*.03,0,.45]),(A-1,top+[s_*.02,0,.62])],A); armdir(R,q,(.55,-.45,.7),(-.1,.1,1),keys([(0,0),(8,1),(A-1,1)],A)); R=handto(R,H,q,hg,1.); fl=keys([(0,0),(9,.3),(13,1),(A-1,1)],A); aim(R,JI[q+'hand'],JI[q+'mid1'],np.array([-.12*s_,-.05,1.]),fl)
    Rg=l2g(Lg); dy=np.arctan2(*(R[-1,1]@[0,1,0])[[0,2]])-np.arctan2(*(Rg[0,1]@[0,1,0])[[0,2]]); o=Hg[0]*[1,0,1]; Rg,Hx=yawrot(Rg,Hg-o,dy); Hg=Hx+H[-1]*[1,0,1]; B=14; e=heading(Rg)[-1]; RR=np.concatenate([qblend(R,np.repeat(Rg[:1],A,0),keys([(0,0),(A-B,0),(A-1,1)],A)[:,None]),Rg]); hh=H[-1]-Hg[0]; HH=np.concatenate([H-np.outer(keys([(0,0),(A-B,0),(A-1,1)],A),hh),Hg]); HH[A-6:A+6]=gaussian_filter1d(HH,2.,axis=0)[A-6:A+6]
    up=np.zeros(len(HH)); up[38:]=LH; fl=HH-np.outer(up,[0,1,0]); HH[38:]=noclip(RR[38:],fl[38:])+[0,LH,0]; RR[40:]=hfloor(RR[40:],HH[40:],LH); T=len(HH); yr=LH*keys([(0,0),(15,0),(42,1),(T-1,1)],T); P=fk(RR,HH); print('climb T',T,'end yaw',round(float(e),2),'end',np.round(HH[-1],2),'toe',np.round(P[-1,[JI['l_toe'],JI['r_toe']],1],2),'hands@14',np.round(P[14,[JI['l_hand'],JI['r_hand']]],2).tolist()); return finish('climb_ledge',RR,HH,False,0,(.3,.3),.7,81,plantit=False,tags=['traverse','climb'],ym=yr,height=LH,ledgeZ=LZ,endYaw=round(float(e),3))
@clip
def drop_land():
    R,H=src('118_01',110,166); R=smooth(R,.7); T=46; R,H=retime(R,H,warp([(0,0),(7,9),(18,13),(45,55)],T)); R,H=norm0(R,H,-1); P=fk(R,H); tz=np.minimum(P[:,JI['l_toe'],1],P[:,JI['r_toe'],1])-SP[JI['l_toe'],1]; c=max(4,int(np.argmax(tz<.03))); k=keys([(0,0),(c,0),(c+6,1),(c+14,.75),(T-1,0)],T); H=H+np.outer(k,[0,-.3,.05]); L=g2l(R); zp(L,82,False,14,-6,.9); bend(L,30*k); add(L,'head',-14*k); jaw(L,8+16*k); R=l2g(L); [armdir(R,q,(.5,-.55,.7),(-.05,-.8,.6),k*.9) for q in('l_','r_')]; [armdir(R,q,(.7,.5,.3),(.3,.8,.4),keys([(0,.8),(c-2,.6),(c+3,0),(T-1,0)],T)) for q in('l_','r_')]; R,H=fromidle(R,H,0,12); m=np.arange(T)>=c; print('land contact frame',c); return finish('drop_land',R,H,False,0,(.3,.3),.7,83,cm={'l_':m,'r_':m},ground=False,tags=['traverse','drop'],land=round(c/30,3))
@clip
def window_out():
    """slides head-first over a 0.95 m sill, hands reach the floor, tumbles down and rises (blends into getup_front)"""
    g=np.load(OUT+'/getup_front.npz'); Lg,Hg=g['L'],g['H']; n0=16; A=46; L,H,ph=prone(A,0); L=np.repeat(L[:1],A,0); k=np.arange(A); tilt=keys([(0,-14),(14,-4),(26,34),(34,28),(42,0),(A-1,0)],A); L[:,1]=eul(82+tilt,0*k,6*np.sin(k/6.)); bend(L,keys([(0,-14),(18,8),(30,16),(40,-6),(A-1,0)],A),8*np.sin(k/5.)); add(L,'l_upleg',keys([(0,0),(20,-6),(30,-26),(40,0),(A-1,0)],A)); add(L,'r_upleg',keys([(0,0),(22,8),(32,-10),(40,0),(A-1,0)],A)); add(L,'l_leg',keys([(0,8),(26,38),(38,10),(A-1,0)],A)); add(L,'r_leg',keys([(0,4),(30,50),(40,12),(A-1,0)],A)); add(L,'neck',keys([(0,-6),(26,10),(A-1,0)],A)); jaw(L,16); H=keys([(0,(0,1.10,-.75)),(12,(0,1.12,-.35)),(22,(0,1.06,.06)),(30,(.02,.72,.34)),(38,(.03,.22,.62)),(41,(.03,.13,.68)),(A-1,(.03,.13,.7))],A)
    R=l2g(L); P=fk(R,H); 
    for s,q in((1,'l_'),(-1,'r_')):
        sill=np.array([s*.27,.98,.08]); fl=np.array([s*.3,.05,.98]); tg=keys([(0,sill+[0,.12,-.05]),(6,sill),(16 if s>0 else 19,sill+[0,.02,.12]),(26,fl+[0,.18,-.05]),(32,fl),(A-1,fl+[0,0,.12])],A); armdir(R,q,(.6,-.3,.7),(-.1,-.5,.9),1.); R=handto(R,H,q,tg,1.)
    Rg=l2g(Lg)[n0:]; Hg=Hg[n0:]+[0,0,0]; y=0; o=H[-1]*[1,0,1]-Hg[0]*[1,0,1]; Hg=Hg+o; B=12; 
    # yaw of prone vs getup start
    f0=R[-1,1]@[0,1,0]; f1=Rg[0,1]@[0,1,0]; dy=np.arctan2(f0[0],f0[2])-np.arctan2(f1[0],f1[2]); Rg,Hx=yawrot(Rg,Hg-Hg[0]*[1,0,1],dy); Hg=Hx+Hg[0]*[1,0,1]; e=heading(Rg)[-1]
    RR=np.concatenate([R[:-B],qblend(R[-B:],np.repeat(Rg[:1],B,0),np.linspace(0,1,B)[:,None]**1.5),Rg]); HH=np.concatenate([H,Hg]); HH[len(H)-4:len(H)+6]=gaussian_filter1d(HH,2,axis=0)[len(H)-4:len(H)+6]; HH[A-10:]=noclip(RR[A-10:],HH[A-10:]); RR[A-16:]=hfloor(RR[A-16:],HH[A-16:]); print('window T',len(RR),'end yaw',round(float(e),2),'end',np.round(HH[-1],2)); return finish('window_out',RR,HH,False,0,(.3,.3),.7,84,plantit=False,tags=['traverse','window'],yawm=False,height=.95,endYaw=round(float(e),3))
# ───────── specials ─────────
@clip
def scream():
    R,H=src('137_11',915,1030); R=smooth(R,.8); R,H=norm0(R,H); T=78; R,H=retime(R,H,np.linspace(0,len(R)-1,T)); L=g2l(R); zp(L,90,False,10,3,.8); k=keys([(0,0),(12,-.7),(24,1),(58,1),(T-1,0)],T); tr=k*np.sin(np.arange(T)*1.9)*.5*(k>0); bend(L,-12*np.maximum(k,0)+16*np.maximum(-k,0)+3*tr); add(L,'neck',-6*k+3*tr); add(L,'head',-12*k,4*tr,5*tr); jaw(L,6+30*np.maximum(k,0)+2*tr); H=H+np.outer(np.maximum(-k,0),[0,-.05,0]); R=l2g(L); [armdir(R,q,(.6,-.65,-.15),(.5,-.35,.75),np.maximum(k,0)*.85) for q in('l_','r_')]; R,H=fromidle(R,H,8,12); return finish('scream',R,H,False,0,(.12,.12),1.4,91,.6,tags=['scream','screamer'],hit=.8)
@clip
def feed():
    """kneeling over a corpse, both hands digging at z≈0.55, tears back with the teeth"""
    T=121; L,H=base_stance(T); L=np.repeat(L[:1],T,0); t=np.arange(T); u=noise(T,3,18); b=np.clip(sin(T,6),0,1)**.7; tear=np.clip(sin(T,2,-.8)-.55,0,1)*2.2; R=l2g(L); R=np.repeat(np.eye(3)[None,None],T,0).repeat(NJ,1); L=g2l(R)
    H=np.stack([.012*u,.36-.012*b+.02*tear,.01*b-.03*tear],1); L[:,1]=eul(24-7*tear,3*u,2*u); bend(L,52+7*b-26*tear,7*noise(T,4,40),4*u); add(L,'neck',6+8*b-20*tear); add(L,'head',-6+10*b-12*tear,14*tear*sin(T,14)+5*noise(T,5,30),8*u+12*tear*sin(T,14,1)); jaw(L,8+22*np.abs(sin(T,9))*(1-.6*np.clip(tear,0,1))); R=l2g(L)
    for s,q,kz in((1,'l_',.80),(-1,'r_',.86)): aim(R,JI[q+'upleg'],JI[q+'leg'],np.array([s*.30,-.66,kz])); aim(R,JI[q+'leg'],JI[q+'foot'],np.array([-s*.10,.02,-1.])); aim(R,JI[q+'foot'],JI[q+'toe'],np.array([-s*.05,-.25,-1.]))
    P=fk(R,H); kn=min(P[:,JI['l_leg'],1].min(),P[:,JI['r_leg'],1].min()); H=H+[0,.065-kn,0]; P=fk(R,H)
    for s,q in((1,'l_'),(-1,'r_')): tg=np.stack([s*(.12+.03*noise(T,7+s,20)),.17+.05*noise(T,9+s,16)+.26*np.clip(tear,0,1)*(s>0),.56+.05*noise(T,11+s,18)-.12*np.clip(tear,0,1)*(s>0)],1); armdir(R,q,(.45,-.6,.65),(-.3,-.6,.7),1.); R=handto(R,H,q,tg,1.); aim(R,JI[q+'hand'],JI[q+'mid1'],np.array([-.2*s,-.75,.6]),.8)
    P=fk(R,H); print('feed knees',np.round(P[0,[JI['l_leg'],JI['r_leg']]],2).tolist(),'head',np.round(P[0,JI['head']],2)); return finish('feed',R,H,True,0,(.7,.75),.8,92,cm=None,tags=['feed','idle'],plantit=False)
def _one(a):
    n,st=a; L,H,m=CL[n]()
    if not st: return None
    import strip as S; return S.strip(l2g(L),H,st,(55,),f"{n} {m['duration']}s v={m['speed']} hit={m.get('hit')}",w=132,h=190,scale=80,gy=172)
if __name__=='__main__':
    from multiprocessing import Pool
    a=sys.argv[1:]; out=None; nf=0
    if '--strip' in a: i=a.index('--strip'); out=a[i+1]; del a[i:i+2]; nf=14
    N=a or list(CL); first=[n for n in N if n in('idle_1','getup_front')]
    res={n:_one((n,nf)) for n in sorted(first,key=lambda x:x!='idle_1')}
    with Pool(2) as p: rest=[n for n in N if n not in first]; res.update(zip(rest,p.map(_one,[(n,nf) for n in rest],1)))
    if out:
        import strip as S
        for k in range(0,len(N),9): S.save([res[n] for n in N[k:k+9]],out.replace('.png',f'_{k//9}.png'))
