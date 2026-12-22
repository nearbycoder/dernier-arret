"""Spray / marker / brush / stencil simulation along hand-designed single-stroke letterforms and brush-font masks."""
from sk import *; from blood import run,film,drops,ntab
# ── single-stroke hand alphabet: cap height 1, y up. '~' smooth stroke, '-' straight polyline
AB={'A':'- 0,0 .36,1 .72,0|- .12,.36 .62,.38','B':'- .02,0 .04,1|~ .04,1 .52,.96 .5,.6 .06,.53|~ .06,.53 .66,.46 .62,.04 .02,0','C':'~ .66,.84 .42,1.02 .06,.72 .04,.3 .34,-.03 .68,.16','D':'- .03,0 .05,1|~ .05,1 .62,.88 .68,.36 .36,0 .03,0','E':'- .6,1 .05,.98 .03,0 .62,.02|- .05,.52 .48,.54','F':'- .6,1 .05,.98 .03,0|- .05,.5 .46,.54','G':'~ .68,.84 .4,1.02 .05,.7 .06,.25 .36,-.03 .7,.12 .7,.45|- .4,.46 .74,.46','H':'- .04,1 .03,0|- .64,1 .66,0|- .04,.5 .65,.53','I':'- .06,1 .05,0','J':'~ .46,1 .47,.3 .3,-.02 .02,.16','K':'- .04,1 .03,0|- .62,1 .06,.44 .66,0','L':'- .05,1 .03,.02 .56,.0','M':'- .0,0 .1,1 .42,.38 .76,1 .84,0','N':'- .02,0 .06,1 .62,.02 .66,1','O':'~ .4,1 .08,.8 .04,.3 .34,-.02 .7,.24 .7,.76 .38,1.01','P':'- .03,0 .05,1|~ .05,1 .6,.96 .6,.52 .05,.46','Q':'~ .4,1 .08,.8 .04,.3 .34,-.02 .7,.24 .7,.76 .38,1.01|- .42,.26 .78,-.12','R':'- .03,0 .05,1|~ .05,1 .6,.98 .58,.54 .05,.48|- .26,.48 .66,0','S':'~ .6,.88 .34,1.03 .06,.8 .3,.54 .6,.28 .4,-.02 .02,.12','T':'- .0,.98 .72,1|- .37,.99 .35,0','U':'~ .05,1 .04,.3 .3,-.03 .62,.22 .66,1','V':'- .0,1 .34,.0 .7,1','W':'- .0,1 .2,0 .44,.66 .68,0 .9,1','X':'- .02,1 .66,0|- .64,1 .0,0','Y':'- .0,1 .34,.5|- .68,1 .26,-.02','Z':'- .04,.98 .64,1 .02,.02 .68,.03',
'0':'~ .36,1 .06,.72 .06,.28 .34,-.01 .62,.28 .6,.74 .34,1.01','1':'- .04,.76 .28,1 .27,0','2':'~ .04,.78 .3,1.02 .58,.74 .3,.34 .02,.02|- .02,.02 .64,.03','3':'~ .05,.9 .36,1.02 .56,.76 .24,.54|~ .24,.54 .64,.4 .46,.0 .02,.08','4':'- .44,0 .46,1 .02,.32 .66,.34','5':'- .56,1 .12,.98 .08,.56|~ .08,.56 .5,.62 .58,.2 .3,-.02 .03,.1','6':'~ .5,.98 .16,.66 .06,.24 .32,-.02 .58,.22 .36,.48 .08,.3','7':'- .03,.98 .62,1 .22,0','8':'~ .34,.54 .08,.76 .32,1.02 .56,.78 .3,.5 .04,.24 .32,-.02 .6,.24 .34,.54','9':'~ .54,.62 .3,.46 .08,.72 .32,1.01 .56,.76 .5,.3 .24,0',
"'":'- .10,1.08 .02,.72','.':'- .04,.02 .05,.0','!':'- .08,1.02 .06,.28|- .05,.04 .06,.0','?':'~ .02,.8 .28,1.03 .54,.76 .28,.46 .26,.26|- .26,.02 .27,.0','-':'- .06,.48 .4,.5',':':'- .06,.66 .07,.62|- .06,.16 .07,.12','>':'- .0,.5 1.5,.52|- 1.1,.86 1.52,.52 1.08,.16','+':'- .3,.8 .3,.2|- .02,.5 .58,.5','/':'- .5,1.05 .0,-.05',' ':''}
ACC={'É':('E','- .2,1.14 .44,1.3'),'È':('E','- .16,1.3 .42,1.14'),'Ê':('E','- .12,1.14 .32,1.32 .52,1.13'),'À':('A','- .2,1.32 .46,1.14'),'Ç':('C','~ .38,-.02 .46,-.14 .28,-.22'),'Ô':('O','- .18,1.14 .38,1.32 .58,1.13'),'Î':('I','- -.12,1.14 .06,1.3 .26,1.13')}
WID={' ':.42,'I':.12,"'":.12,'.':.1,'!':.14,':':.14,'M':.86,'W':.92,'>':1.6,'-':.46,'1':.34,'F':.6,'L':.58,'J':.5}
def cr(P,n=14):
    P=np.array(P,float); 
    if len(P)<3: return P
    Q=np.vstack([2*P[0]-P[1],P,2*P[-1]-P[-2]]); o=[]
    for i in range(1,len(Q)-2):
        t=np.linspace(0,1,n,endpoint=False)[:,None]; a,b,c,d=Q[i-1:i+3]; o.append(.5*((2*b)+(c-a)*t+(2*a-5*b+4*c-d)*t*t+(3*b-3*c+d-a)*t**3))
    return np.vstack(o+[P[-1:]])
def glyph(ch):
    if ch in ACC: b,a=ACC[ch]; s=AB[b]+'|'+a; w=WID.get(b,.70)
    else: s=AB[ch]; w=WID.get(ch,.70)
    st=[]
    for q in s.split('|'):
        if not q: continue
        pts=[tuple(map(float,p.split(','))) for p in q[1:].split()]; st.append((cr(pts) if q[0]=='~' else np.array(pts),q[0]))
    return st,w
def layout(r,txt,H,gap=.24,jit=.05,slant=.0,wob=.0,rise=0.,sx=1.,sw=.0,scale=None):
    """→ list of strokes (px, y DOWN, baseline y=0,x from 0), list of per-letter ids"""
    x=0.; S=[]; I=[]; y=0.
    for i,ch in enumerate(txt.upper()):
        st,w=glyph(ch); k=(1+r.normal(0,jit*1.2))*(scale(i,len(txt)) if scale else 1); rt=r.normal(0,jit*.9); dy=r.normal(0,jit*.8)+wob*np.sin(i*1.1); c,s=np.cos(rt),np.sin(rt)
        for p,t in st:
            q=p.copy(); q=q+r.normal(0,jit*.32,q.shape) if t=='-' else q+cr(np.r_[[r.normal(0,jit*.5,2) for _ in range(4)]],max(2,len(q)//3+1))[:len(q)][np.minimum(np.arange(len(q)),3*max(2,len(q)//3+1))] if len(q)<=3*max(2,len(q)//3+1) else q
            if t=='-': # slight bow between corners
                o=[]
                for a,b in zip(q[:-1],q[1:]): u=np.linspace(0,1,9,endpoint=False)[:,None]; nrm=np.array([-(b-a)[1],(b-a)[0]]); o.append(a+(b-a)*u+nrm*np.sin(u*np.pi)*r.normal(0,jit*.7))
                q=np.vstack(o+[q[-1:]])
            q=(q-[w/2,.5])@np.array([[c,s],[-s,c]])*k+[w/2,.5]; q[:,0]=q[:,0]*sx+q[:,1]*slant; q[:,1]+=dy+rise*x; S.append(np.c_[(q[:,0]+x),-q[:,1]]*H); I.append(i)
        x+=(w*k*sx+gap)
    return S,I,x*H
def resamp(p,step):
    d=np.r_[0,np.cumsum(np.hypot(*np.diff(p,axis=0).T))]; 
    if d[-1]<1e-3: return np.repeat(p[:1],3,0)
    n=max(2,int(d[-1]/step)); t=np.linspace(0,d[-1],n); return np.c_[np.interp(t,d,p[:,0]),np.interp(t,d,p[:,1])]
@nb.njit(cache=True,fastmath=True)
def dabs(P,X,Y,Rr,F,hard):
    H,W=P.shape
    for i in range(len(X)):
        R_=Rr[i]; e=R_*2.3
        for y in range(max(0,int(Y[i]-e)),min(H,int(Y[i]+e)+1)):
            for x in range(max(0,int(X[i]-e)),min(W,int(X[i]+e)+1)):
                q=((x-X[i])**2+(y-Y[i])**2)/(R_*R_); P[y,x]+=F[i]*np.exp(-(q**hard)*1.15)
@nb.njit(cache=True)
def specks(P,X,Y,S,A):
    H,W=P.shape
    for i in range(len(X)):
        s=S[i]; e=int(s+1.5); 
        for y in range(max(0,int(Y[i])-e),min(H,int(Y[i])+e+1)):
            for x in range(max(0,int(X[i])-e),min(W,int(X[i])+e+1)): 
                c=min(1.,max(0.,s-np.sqrt((x-X[i])**2+(y-Y[i])**2)+.5)); P[y,x]=max(P[y,x],P[y,x]*.6+c*A[i])
def spray(P,r,strokes,R_,flow=1.,hard=1.25,drip=.35,speck=1.,taper=.0,ppm=600,dl=.22):
    """accumulate paint thickness P (0..~3) along strokes; R_ px core radius"""
    for p in strokes:
        q=resamp(p,R_*.22); n=len(q)
        if n<2: continue
        L=n*R_*.22; vel=1+.28*np.interp(np.arange(n),np.linspace(0,n,max(4,n//18)),r.standard_normal(max(4,n//18))); vel=np.clip(vel,.45,1.8); t=np.linspace(0,1,n); 
        ends=np.exp(-t*n/7.)+np.exp(-(1-t)*n/7.); vel=vel/(1+.55*ends); rad=R_*(1+.07*np.interp(np.arange(n),np.linspace(0,n,max(3,n//25)),r.standard_normal(max(3,n//25))))*(1-taper*t**2); f=flow*.155/vel; dabs(P,q[:,0]+r.normal(0,R_*.02,n),q[:,1],rad,f,hard)
        m=int(n*9*speck); i=r.integers(0,n,m); rr=np.abs(r.normal(0,1,m))**1.25*R_*1.35+R_*.55; a=r.random(m)*6.283; sz=np.clip(np.exp(r.normal(np.log(R_*.028+.28),.5,m)),.3,R_*.16+.6); specks(P,q[i,0]+np.cos(a)*rr,q[i,1]+np.sin(a)*rr,sz,r.uniform(.25,1.1,m)*min(1.,flow))
        for e in range(max(1,int(L/(R_*9)))):
            if r.random()<drip:
                j=int(r.choice([0,n-1,r.integers(0,n)])); run(P,q[j,0]+r.normal(0,R_*.35),q[j,1]+R_*.3,max(1.3,R_*r.uniform(.12,.22)),min(P.shape[0]-q[j,1]-R_-4,R_*np.exp(r.normal(np.log(dl*30),.6))),r.uniform(1.,1.7),int(r.integers(1,1e6)),ppm)
def brush(P,r,strokes,R_,flow=1.,drip=.5,ppm=600,dry=.5):
    """loaded flat brush: bristle streaks along the stroke, thick edges, running dry"""
    nb_=int(max(14,R_*1.8)); 
    for p in strokes:
        q=resamp(p,1.1); n=len(q); 
        if n<4: continue
        g=np.gradient(q,axis=0); g=cv2.GaussianBlur(g.astype(f32),(1,0+1),0) if False else g; g/=np.maximum(1e-6,np.hypot(*g.T))[:,None]; nx=np.c_[-g[:,1],g[:,0]]; w=ndi.gaussian_filter1d(nx,6,axis=0); t=np.linspace(0,1,n)
        for b in range(nb_):
            o=(b/(nb_-1)*2-1); lo=np.interp(np.arange(n),np.linspace(0,n,max(4,n//30)),r.standard_normal(max(4,n//30))); load=1.15+.35*lo+(.5 if abs(o)>.86 else 0)+r.normal(0,.35)-dry*t*1.5; f=np.clip(load,0,1.6)*flow; s0=int(abs(r.normal(0,.6))*3); X=q[:,0]+w[:,0]*o*R_+r.normal(0,.25); Y=q[:,1]+w[:,1]*o*R_; k=f>.12; k[:s0]=False
            if k.any(): dabs(P,X[k],Y[k],np.full(k.sum(),R_/nb_*1.7+.55),f[k]*.42,1.4)
        for e in range(max(1,n//int(R_*7))):
            if r.random()<drip: j=int(n*r.random()**1.6); j=min(j,n-1); run(P,q[j,0]+r.normal(0,R_*.6),q[j,1]+R_*.6,R_*r.uniform(.09,.18)+.8,min(P.shape[0]-q[j,1]-R_-4,R_*np.exp(r.normal(np.log(4.),.8))),r.uniform(1.1,1.9),int(r.integers(1,1e6)),ppm)
def marker(P,r,strokes,R_,flow=1.,ppm=1000):
    for p in strokes:
        q=resamp(p,.9); n=len(q); t=np.linspace(0,1,n)
        for b in np.linspace(-1,1,max(3,int(R_*1.6))): # chisel nib at fixed angle
            f=np.clip(1.0+.16*r.normal()+.12*np.interp(np.arange(n),np.linspace(0,n,max(4,n//12)),r.standard_normal(max(4,n//12)))+.5*np.exp(-t*n/5)+.4*np.exp(-(1-t)*n/5)-.35*(r.random()<.12),.1,2)*flow; dabs(P,q[:,0]+b*R_*.8,q[:,1]-b*R_*.45,np.full(n,.85),f*.33,1.6)
def fontmask(txt,f,size,W,H,x,y,skew=0,rot=0,al='c',ls=0,sx=1.,wght=None):
    c=C(W,H,1.); 
    with c.rot(rot,x,y): c.text(txt,x,y,f,size,'ffffff',al,ls=ls,skew=skew,sx=sx,wght=wght)
    return c.arr()[...,3]
def masked(P,r,m,flow=1.,soft=1.2,speck=1.,R_=8,drip=6,ppm=600,streak=0):
    """deposit through an arbitrary letter mask as if painted freehand"""
    H,W=m.shape; g=fbm(r,H,W,R_*5,4,.55); P+=blur(m,soft)*flow*np.clip(1.15+.28*g,.35,2.); ys,xs=np.nonzero(m>.5)
    if len(ys)==0: return
    n=int(len(ys)/(R_*3)*speck); i=r.integers(0,len(ys),n); a=r.random(n)*6.28; d=np.abs(r.normal(0,1,n))**1.3*R_*1.2; specks(P,xs[i]+np.cos(a)*d,ys[i]+np.sin(a)*d,np.clip(np.exp(r.normal(np.log(.55),.5,n)),.3,2.2),r.uniform(.2,1,n)*min(1,flow)); P+=blur(m,R_*.8)*.16*flow*speck
    for _ in range(drip): j=r.integers(len(ys)); run(P,float(xs[j]),float(ys[j]),R_*r.uniform(.10,.2)+.8,min(H-ys[j]-4,R_*np.exp(r.normal(np.log(6.),.7))),1.3,int(r.integers(1,1e6)),ppm)
class Paint:
    """layered paint compositing in linear light"""
    def __init__(s,W,H): s.rgb=np.zeros((H,W,3),f32); s.a=np.zeros((H,W),f32); s.t=np.zeros((H,W),f32); s.H,s.W=H,W
    def new(s): return np.zeros((s.H,s.W),f32)
    def lay(s,P,c,k=1.9,cap=.97,var=.10,r=None):
        a=np.minimum(1-np.exp(-k*np.maximum(P,0)**1.15),cap); c=hexl(c) if isinstance(c,str) else c; c=c*(1+var*np.clip(P-1,-.6,1.2))[...,None] if c.ndim==1 else c
        s.rgb=mix(s.rgb*s.a[...,None],c,a)/np.maximum(a+s.a*(1-a),1e-4)[...,None]; s.a=a+s.a*(1-a); s.t=np.maximum(s.t*(1-a*.3),np.minimum(P,2)); return s
def finish(name,pt,size,r,age=.4,rough=.42,ss=2,wear=None,na=.42,crop=True):
    a=pt.a; H,W=a.shape; ppm=W/size[0]; g=fbm(r,H,W,.10*ppm,6,.62); f=fbm(r,H,W,.006*ppm,4,.72); w=age if wear is None else wear
    fl=1-sm(1.75-1.25*w,1.95-1.25*w,g*.75+f*.55)*.92; joints=1.; a=a*fl*(1-.12*age*np.clip(g,0,2)); rgb=mix(pt.rgb,hexl('8b8270'),.10+.16*age*np.clip(.5+.4*g,0,1)); rgb=rgb*(1-.16*age*np.clip(-g,0,1.5))[...,None]
    h=np.minimum(pt.t,1.6)*.00010
    arrs=[a,rgb,h]
    if crop: size,arrs=crop_sq(size,a,arrs,.9985,sq=False,mult=8,pad=.012)
    a,rgb,h=arrs; a=a*edgefade_(a.shape); save(name,size,rgb,a,h=blur(h,.8),rough=rough+.10*(1-np.clip(a,0,1)),na=a*na,ss=ss)
def edgefade_(s,n=16): from blood import edgefade; return edgefade(s,n)
def place(S,x,y): return [p+[x,y] for p in S]
def msg(name,lines_,cap,ppm,tool,colr,R_=.018,age=.25,seed=None,al='l',pad=.18,jit=.055,lead=1.55,extra=None,under=None,drip=.35,**k):
    """survivor message. cap = cap height (m)"""
    r=rgen(seed or name); q=ppm*2; Hc=cap*q; L=[layout(r,t,Hc,jit=jit,**k) for t in lines_]; W=int(max(l[2] for l in L)+2*pad*q); H=int(Hc*(1+lead*(len(L)-1))+2*pad*q+cap*q*.9); W,H=W//8*8,H//8*8; pt=Paint(W,H); P=pt.new(); S=[]
    for i,(s,_,w) in enumerate(L): S+=place(s,pad*q+(0 if al=='l' else (W-2*pad*q-w)/2)+r.normal(0,Hc*.1),pad*q+Hc*(1.05+lead*i))
    if under: U=pt.new(); under(U,r,W,H,q); pt.lay(U,'b9b4a6',1.2,.8)
    if extra: S+=extra(r,W,H,Hc,pad*q)
    {'spray':lambda:spray(P,r,S,R_*q,1.,drip=drip,ppm=q),'fat':lambda:spray(P,r,S,R_*q*1.5,.85,hard=1.0,drip=drip*1.5,ppm=q,speck=1.6),'brush':lambda:brush(P,r,S,R_*q*1.25,1.,drip=drip,ppm=q),'marker':lambda:marker(P,r,S,R_*q,1.,ppm=q),'blood':lambda:brush(P,r,S,R_*q,1.1,drip=.55,ppm=q,dry=.75)}[tool]()
    if tool=='blood':
        from blood import fin; T=np.minimum(P,3)*.85; D=ntab(r); size,(T,)=crop_sq((W/q,H/q),1-np.exp(-3*T),[T],.9985,sq=False,pad=.015); fin(name,size,T*edgefade_(T.shape),q,r,dry=.35,bg=.3); return
    if tool=='chalk': pass
    P=P*{'spray':1.9,'fat':2.2,'brush':1.25,'marker':2.3}[tool]; pt.lay(P,colr,var=.06); finish(name,pt,(W/q,H/q),r,age,rough={'spray':.42,'fat':.42,'brush':.30,'marker':.35}[tool])
def underline(*o): 
    def f(r,W,H,Hc,p): y=H-p-Hc*.45; return [cr([(p*.8,y+r.normal(0,8)),(W*.4,y-Hc*.05),(W*.8,y+Hc*.03),(W-p,y-Hc*.12)])]
    return f
def messages():
    msg('msg_ne_montez_pas',['NE MONTEZ','PAS'],.34,300,'brush','b01712',.026,al='c',drip=.55)
    msg('msg_ils_entendent',['ILS','ENTENDENT'],.26,340,'blood','',.017,jit=.07)
    msg('msg_trop_longtemps',['ON EST RESTÉS','TROP LONGTEMPS'],.15,430,'spray','15161a',.0105,jit=.05)
def messages2():
    msg('msg_dernier_train',['DERNIER TRAIN','23H47'],.20,370,'spray','14151a',.0135,al='c',extra=underline())
    msg('msg_lucie',["LUCIE ATTENDS-MOI"],.17,430,'spray','1c4a9c',.0115,jit=.06)
    msg('msg_silence',['SILENCE !'],.24,340,'fat','b51a12',.0135)
def messages3():
    r=rgen('sb'); base=load('msg_sortie_barree') if False else None
    # crossed-out exit: green underneath, red cross over
    q=680; Hc=.26*q; S,_,w=layout(r,'SORTIE >',Hc); p=.18*q; W,H=int(w+2*p)//8*8,int(Hc*1.9+2*p)//8*8; pt=Paint(W,H); P=pt.new(); spray(P,r,place(S,p,p+Hc),.0135*q,ppm=q); pt.lay(P,'1f7440'); P=pt.new(); y=p+Hc*.5; spray(P,r,[cr([(p*.4,y-Hc*.45),(W*.5,y),(W-p*.5,y+Hc*.55)]),cr([(p*.5,y+Hc*.6),(W*.5,y+Hc*.04),(W-p*.4,y-Hc*.5)])],.017*q,1.15,drip=.8,ppm=q); pt.lay(P,'b8160f'); finish('msg_sortie_barree',pt,(W/q,H/q),r,.2)
    msg('msg_pas_seuls',["ON N'EST",'PAS SEULS'],.13,480,'marker','14151a',.0055,jit=.06)
    msg('msg_priez',['PRIEZ POUR','NOUS'],.18,400,'brush','171a24',.0135)
    msg('msg_jour_9',['JOUR 9',"PLUS D'EAU"],.12,500,'marker','8f1712',.006,jit=.06)
    msg('msg_eau_non',['EAU NON','POTABLE'],.16,430,'spray','1b4fa0',.009)
    msg('msg_morts_ici',['14 MORTS ICI'],.16,430,'spray','14141a',.009,extra=underline())
def tally(k):
    r=rgen(f'tal{k}'); q=[1300,1100][k]; n=[23,41][k]; H_=.09*q; S=[]; x=0; y=0
    for i in range(n):
        if i%5==4: S.append(np.array([[x-H_*1.02,y+H_*.72+r.normal(0,3)],[x+H_*.12,y+H_*.2+r.normal(0,3)]])); x+=H_*.42
        else: S.append(np.array([[x+r.normal(0,2.5),y+r.normal(0,4)],[x+r.normal(0,4),y+H_*(.98+r.normal(0,.05))]])); x+=H_*.23
        if i%5==4 and (i//5)%[3,4][k]==[2,3][k]: x=0; y+=H_*1.35
    m=np.vstack(S); lo=m.min(0); hi=m.max(0); p=.04*q; W,H=int(hi[0]-lo[0]+2*p)//8*8,int(hi[1]-lo[1]+2*p)//8*8; pt=Paint(W,H); P=pt.new()
    if k: marker(P,r,place(S,p-lo[0],p-lo[1]),.0042*q); pt.lay(P,'17181b'); finish('tally'+(f'_{k}' if k else ''),pt,(W/q,H/q),r,.3)
    else: # scratched into the glaze
        c=lines(H,W,[(resamp(s,9)+r.normal(0,.8,resamp(s,9).shape),4.5,2.5) for s in place(S,p-lo[0],p-lo[1])]); g=fbm(r,H,W,9,4,.7); c=np.clip(c*(1+.2*g),0,1); chip=sm(.35,.6,blur(c,3)*(1+.6*g)); a=np.maximum(c,chip*.9); save('tally',(W/q,H/q),mix(hexl('c9b48f'),hexl('4d4335'),c*.6),a,h=-chip*.0005-c*.0006,rough=.9,na=a,ss=2)
def arrows():
    for k,(d,cl) in enumerate(((0,'c2221a'),(1,'e8e5dc'))):
        r=rgen(f'arw{k}'); q=700; W,H=1008,560; pt=Paint(W,H); P=pt.new(); s=[cr([(90,300),(400,268),(860,290)]),cr([(640,110),(790,210),(880,290)]),cr([(880,290),(780,380),(650,470)])]; (spray if k==0 else brush)(P,r,s,[13,17][k],1.05,drip=.7,ppm=q); pt.lay(P,cl); finish('msg_arrow'+(f'_{k}' if k else ''),pt,(W/q,H/q),r,.2)
    r=rgen('cr'); q=700; W,H=800,800; pt=Paint(W,H); P=pt.new(); spray(P,r,[cr([(110,120),(400,410),(690,690)]),cr([(690,110),(400,400),(120,700)])],17,1.2,drip=.9,ppm=q); pt.lay(P,'b8160f'); finish('msg_cross',pt,(W/q,H/q),r,.15)
    r=rgen('ci'); pt=Paint(W,H); P=pt.new(); t=np.linspace(-1.2,5.6,90); spray(P,r,[np.c_[400+np.cos(t)*(270+t*6),400+np.sin(t)*(265-t*5)]],14,1.,drip=.7,ppm=q); spray(P,r,place(layout(r,'14',190)[0],265,490),12,1.,ppm=q); pt.lay(P,'d8641a'); finish('msg_search_mark',pt,(W/q,H/q),r,.2) # search-team marking: circled number
# ── vandal graffiti (pre-event, older)
TAGS=[('KEOPS','sedgwickavedisplay','14151a',.0),('RIVAL','ro','1b3f8f',0),('SNEK 93','lay','14151a',0),('ZONARD','permanentmarker','8d1512',0),('OZER','lay','16171c',0),('MOTUS','sedgwickavedisplay','5a2b86',0),('TRAK!','lay','1e6b3b',0),('NUIT','dokdo','14151a',0),('ESKA','kolkerbrush','b3201a',0),('VOLT','lay','e0b51c',0),('CRUEL','covered','14151a',0),('ODEON 7','lay','2a62a8',0)]
def tags_a(): [tag(k) for k in range(0,4)]
def tags_b(): [tag(k) for k in range(4,8)]
def tags_c(): [tag(k) for k in range(8,12)]
def flourish(r,w,Hc,kind):
    if kind==0: return [cr([(-Hc*.2,Hc*.28),(w*.4,Hc*.16),(w*1.02,Hc*.10),(w*1.08,Hc*.26),(w*.5,Hc*.36)])]
    if kind==1: return [cr([(w*.02,-Hc*1.42),(w*.04,-Hc*1.2)]),np.array([[0,-Hc*1.25],[w*.05,-Hc*1.62],[w*.10,-Hc*1.32],[w*.15,-Hc*1.66],[w*.20,-Hc*1.26],[0,-Hc*1.22]])]
    if kind==2: return [cr([(w*1.02,-Hc*.1),(w*.5,Hc*.32),(-Hc*.1,Hc*.22)]),np.array([[w*1.08,-Hc*.9],[w*1.12,-Hc*.7]]),np.array([[w*1.14,-Hc*.92],[w*1.18,-Hc*.72]])]
    t=np.linspace(0,6.6,60); return [np.c_[w*.5+np.cos(t)*w*.62,-Hc*.5+np.sin(t)*Hc*.95]]
def tag(k):
    t,st,cl,_=TAGS[k]; r=rgen(f'tag{k}'); q=1100; Hc=[.24,.20,.19,.17,.30,.22,.23,.26,.24,.26,.16,.18][k]*q; W=int(Hc*(len(t)*1.0+2.2))//8*8; H=int(Hc*3.0)//8*8; pt=Paint(W,H); P=pt.new(); R_=[.0085,.0055,.008,.005,.0125,.008,.0085,.010,.009,.011,.0045,.008][k]*q
    if st=='lay':
        S,I,w=layout(r,t,Hc,gap=[.02,.02,.0,.02,-.04,.02,.0,.02,.0,-.02,.0,.02][k],jit=.075,slant=r.uniform(.12,.34),rise=r.uniform(-.02,.05),sx=r.uniform(.78,1.0),scale=lambda i,n:1.28 if i==0 else 1.0+.12*(i==n-1)); S=place(S+flourish(r,w,Hc,k%4),Hc*.85,Hc*1.95); spray(P,r,S,R_,1.,drip=.45,ppm=q,taper=.15)
    else:
        f={'ro':'rocksalt','covered':'coveredbyyourgrace'}.get(st,st); F=C(8,8).font(f,100); sz=min(Hc*1.5,(W-Hc*1.3)/F.measureText(t)*100); m=fontmask(t,f,sz,W,H,W/2,H*.62,skew=-.12,rot=r.uniform(-7,2)); 
        ys,xs=np.nonzero(m>.5); masked(P,r,m,1.15,soft=1.6 if R_>6 else .9,speck=1. if R_>6 else .25,R_=R_,drip=5 if R_>6 else 1,ppm=q); w=xs.max()-xs.min(); (spray if R_>6 else marker)(P,r,place(flourish(r,w,Hc*.8,k%4),xs.min(),ys.max()-Hc*.1),R_*.8,ppm=q)
    pt.lay(P*1.5,cl,var=.05); finish('tag'+(f'_{k}' if k else ''),pt,(W/q,H/q),r,[.45,.6,.35,.7,.4,.55,.5,.3,.45,.5,.65,.5][k])
def contour(m,minlen=30,smooth=3):
    cs,_=cv2.findContours((blur(m,smooth)>.5).astype(np.uint8),cv2.RETR_CCOMP,cv2.CHAIN_APPROX_NONE); return [np.r_[c[:,0].astype(float),c[:3,0].astype(float)] for c in cs if len(c)>minlen]
def hatch(r,m,R_,ang,gap=1.5):
    """quick back-and-forth fill strokes clipped to the mask bounding box"""
    ys,xs=np.nonzero(m>.5); cx,cy=xs.mean(),ys.mean(); L=np.hypot(np.ptp(xs),np.ptp(ys))*.55; c,s=np.cos(ang),np.sin(ang); o=[]; d=-L; pts=[]
    while d<L: a=np.array([cx-s*d-c*L,cy+c*d-s*L]); b=np.array([cx-s*d+c*L,cy+c*d+s*L]); pts+= [a,b] if len(pts)//2%2==0 else [b,a]; d+=R_*gap*r.uniform(.75,1.3)
    return [np.array(pts)+r.normal(0,R_*.3,(len(pts),2))]
def throwup(k):
    t,fill,line_,back=[('ZORK','c9ced2','15161a','b3201a'),('MOB','e7c21b','15161a',None),('KESH','e8e5dc','1b3f8f','8fb6dd'),('ONSE','d07fa8','2a1740',None)][k]; r=rgen(f'thr{k}'); q=620; W,H=[(1272,792),(1032,744),(1272,744),(1272,712)][k]; pt=Paint(W,H); Hc=H*.50; L=[]; x=W*.17; n=len(t)
    for i,ch in enumerate(t):
        st,w=glyph(ch); kx=Hc*1.02; rt=r.normal(0,.10); c,s=np.cos(rt),np.sin(rt); m=np.zeros((H,W),np.uint8); yo=H*.72+r.normal(0,Hc*.07); sc=r.uniform(.92,1.12)*(1.12 if i==0 else 1)
        for p,_ in st: u=(p-[w/2,.5])@np.array([[c,s],[-s,c]])*sc+[w/2,.5]; u=np.c_[u[:,0]*kx+x,yo-u[:,1]*Hc]; cv2.polylines(m,[np.round(u*8).astype(np.int32)],False,255,int(Hc*.40),cv2.LINE_AA,3)
        m=blur(m.astype(f32)/255,Hc*.05); m=sm(.44,.56,m); L.append(m); x+=(W*.66/n)*(1.15 if w>.8 else 1)
    allm=np.maximum.reduce(L); 
    if back: b=sm(.06,.5,blur(allm,Hc*.07)+.05*fbm(r,H,W,60,4)); P=pt.new(); P+=b*np.clip(.9+.25*fbm(r,H,W,120,4),.2,1.5); spray(P,r,contour(b,60,4),Hc*.05,.5,hard=1.,drip=.1,ppm=q); pt.lay(P,back,1.3,.9)
    for i,m in enumerate(L):
        F_=pt.new(); spray(F_,r,hatch(r,m,Hc*.06,r.uniform(.3,1.1)),Hc*.062,.62,hard=1.,drip=0,speck=.4,ppm=q); F_=(F_+.55*np.clip(.8+.3*fbm(r,H,W,90,4),0,1.4))*blur(m,3); c_=mix(hexl(fill)*1.0,hexl(fill)*.62,np.clip((np.linspace(0,1,H)[:,None]-.35)*1.4+0*m,0,1).astype(f32)); pt.lay(F_,c_,2.,.97)
        P=pt.new(); spray(P,r,contour(m,40,4),Hc*.034,1.15,drip=.10,ppm=q,speck=.8); pt.lay(P,line_,2.2)
        P=pt.new(); ys,xs=np.nonzero(m>.5); x0,y0=np.percentile(xs,14),np.percentile(ys,14); spray(P,r,[cr([(x0,y0+Hc*.22),(x0+Hc*.02,y0+Hc*.08),(x0+Hc*.12,y0)])],Hc*.018,1.1,drip=0,speck=.4,ppm=q); P*=m; pt.lay(P,'f1efe8',2.)
    if k in(0,2): P=pt.new(); spray(P,r,contour(sm(.02,.12,blur(allm,Hc*.055)),60,5),Hc*.022,1.,drip=.15,ppm=q); pt.lay(P,line_ if k==2 else 'e9e6dd',2.)
    finish('throwup'+(f'_{k}' if k else ''),pt,(W/q,H/q),r,[.45,.35,.5,.55][k],ss=1)
def piece(k):
    t,f,g1,g2,g3,sh,bk=[('SPECTR','rammettoone','f2d021','e0621a','a3171d','131320','2d6fb0'),('NOCTURNE','bagelfatone','9fe0d2','2a8fa8','2a2f7a','17101f','c94f86')][k]; r=rgen(f'pc{k}'); q=[600,562][k]; W,H=[(1920,840),(1920,760)][k]; pt=Paint(W,H); n=len(t); L=[]; x=W*.09; Hc=H*.62; F=C(8,8).font(f,100); ws=[F.measureText(c) for c in t]; tot=sum(ws)*.86; k_=W*.80/tot
    for i,ch in enumerate(t):
        c=C(W,H,1.); ang=r.uniform(-9,9); sy=Hc/72*r.uniform(.95,1.15); c.c.save(); c.c.translate(x+ws[i]*k_*.43,H*.80+r.normal(0,H*.02)); c.c.rotate(ang); c.c.scale(k_*1.06,sy); c.c.skew(-.14+.05*np.sin(i*2),.05*np.cos(i*1.7)); c.text(ch,0,0,f,100,'ffffff','c'); c.c.restore(); m=c.arr()[...,3]
        yy,xx=np.mgrid[0:H,0:W].astype(f32); m=cv2.remap(m,xx+np.sin(yy/H*7+i)*H*.018,yy+np.sin(xx/W*22+i*2)*H*.022,cv2.INTER_LINEAR); L.append(sm(.4,.6,blur(m,3))); x+=ws[i]*k_*.86
    A=np.maximum.reduce(L); d=np.array([-1,.8]); dep=int(H*.085); ext=np.zeros_like(A)
    for j in range(0,dep,3): ext=np.maximum(ext,np.roll(np.roll(A,int(d[0]*j),1),int(d[1]*j),0))
    cl=sm(.10,.5,blur(ext,H*.055)+.12*fbm(r,H,W,H*.22,3)); P=pt.new(); P+=cl*np.clip(.85+.3*fbm(r,H,W,H*.15,5),.1,1.5); spray(P,r,contour(cl,80,6),H*.030,.5,hard=1.,drip=.12,ppm=q); pt.lay(P,mix(hexl(bk),hexl(bk)*.45,np.clip(np.linspace(-.2,1.1,H)[:,None]+.12*fbm(r,H,W,200,4),0,1).astype(f32)),1.5,.95)
    P=pt.new(); spray(P,r,contour(sm(.03,.1,blur(ext,H*.012)),60,4),H*.013,1.,drip=.1,ppm=q); pt.lay(P,'eeeae0',2.)
    P=pt.new()+ext*np.clip(1.4+.2*fbm(r,H,W,80,3),.5,2); pt.lay(P,sh,2.2)
    hi=np.clip(np.roll(np.roll(A,-dep//3,1),dep//3,0)-A,0,1)*np.clip(.4+.4*fbm(r,H,W,120,3),0,1); pt.lay(blur(hi,2),mix(hexl(sh),hexl(bk),.5),1.)
    y=np.linspace(0,1,H)[:,None].astype(f32)+.05*fbm(r,H,W,H*.25,4); grd=mix(mix(hexl(g1),hexl(g2),sm(.25,.52,y)),hexl(g3),sm(.50,.80,y))
    for i,m in enumerate(L):
        F_=m*np.clip(1.3+.25*fbm(r,H,W,100,4),.4,2.); pt.lay(F_,grd,2.2); P=pt.new()
        for _ in range(9): ys,xs=np.nonzero(m>.5); j=r.integers(len(ys)); rr=H*np.exp(r.normal(np.log(.018),.5)); th=np.linspace(0,6.5,30); spray(P,r,[np.c_[xs[j]+np.cos(th)*rr,ys[j]+np.sin(th)*rr]],H*.0045,1.,drip=0,speck=.2,ppm=q)
        P*=m; pt.lay(P,mix(hexl(g1),np.ones(3,f32)*.85,.6),1.6)
        crk=pt.new(); 
        P=pt.new(); spray(P,r,contour(m,50,3),H*.0095,1.25,drip=.07,ppm=q,speck=.6); pt.lay(P,'101014',2.4)
        e=np.clip(m-np.roll(np.roll(m,int(H*.012),1),int(H*.012),0),0,1); pt.lay(blur(e,1.5)*1.1*sm(0,.4,fbm(r,H,W,90,3)+.4),'f6f3ea',1.8)
    P=pt.new(); S,_,w=layout(r,'NOX 98' if k==0 else 'AZE ONE',H*.08,slant=.2,jit=.07); spray(P,r,place(S,W*.80,H*.95),H*.006,1.,ppm=q,drip=.1); pt.lay(P,'eeeae0' if k==0 else '15161a')
    finish('piece'+(f'_{k}' if k else ''),pt,(W/q,H/q),r,[.42,.55][k],ss=1)
def stencil(k):
    r=rgen(f'ste{k}'); q=[1100,1100,1200,1000,1100][k]; W,H=[(1152,768),(1024,1024),(1280,512),(1664,640),(896,1088)][k]; c=C(W,H,1.); w='ffffff'
    if k==0: c.text('ZONE',W/2,H*.44,'stardosstencil-bold',300,w,'c',fit=W*.7); c.text('INTERDITE',W/2,H*.78,'stardosstencil-bold',230,w,'c',fit=W*.72)
    elif k==1: # biohazard-like custom warning: skull stencil
        c.circ(W/2,H*.42,250,w); c.rect(W/2-140,H*.56,280,170,w,r=40); o=skia.BlendMode.kClear; P_=c.P('000000',mode=o); [c.c.drawOval(skia.Rect.MakeXYWH(W/2+s*105-68,H*.38-60,136,140),P_) for s in(-1,1)]; pth=skia.Path(); pth.moveTo(W/2,H*.52); pth.lineTo(W/2-34,H*.60); pth.lineTo(W/2+34,H*.60); pth.close(); c.c.drawPath(pth,P_); [c.c.drawRect(skia.Rect.MakeXYWH(W/2+i*62-9,H*.65,18,100),P_) for i in(-1,0,1)]; c.c.drawRect(skia.Rect.MakeXYWH(W/2-9,0,18,H*.36),P_)
    elif k==2: c.text('LIGNE 0',W*.5,H*.60,'sairastencilone',250,w,'c',fit=W*.8); c.text('PK 04.217',W*.5,H*.85,'sairastencilone',95,w,'c')
    elif k==3: c.text('PAS DE LUMIÈRE',W/2,H*.44,'stardosstencil-bold',190,w,'c',fit=W*.8); c.text('PAS DE BRUIT',W/2,H*.78,'stardosstencil-bold',190,w,'c',fit=W*.72)
    else: # eye
        p=skia.Path(); p.moveTo(110,H*.45); p.quadTo(W/2,H*.12,W-110,H*.45); p.quadTo(W/2,H*.78,110,H*.45); c.c.drawPath(p,c.P(w)); o=c.P('000000',mode=skia.BlendMode.kClear); c.c.drawCircle(W/2,H*.45,170,o); c.circ(W/2,H*.45,135,w); c.c.drawCircle(W/2+35,H*.41,42,o); c.c.drawRect(skia.Rect.MakeXYWH(W/2-10,0,20,H*.32),o); c.text('IL NOUS VOIT',W/2,H*.86,'stardosstencil-bold',120,w,'c',fit=W*.8)
    m=c.arr()[...,3]; X,Y=grid(H,W,1.); g=fbm(r,H,W,W*.18,5,.55); den=np.clip(1.25-.9*np.maximum(np.abs(X/W*2),np.abs(Y/H*2))**3+.38*g,0,1.7); leak=blur(m,5)*.35+blur(m,1.3)*.75; card=(np.abs(X)<W*.44)&(np.abs(Y)<H*.44); P=leak*den+ (1-card)*np.exp(-np.maximum(np.maximum(np.abs(X)-W*.44,np.abs(Y)-H*.44),0)/9)*np.clip(g*.7-.35,0,1)*.7; sp=np.zeros_like(P); n=900; specks(sp,r.random(n)*W,r.random(n)*H,np.exp(r.normal(np.log(.9),.4,n)),r.random(n)); P+=sp*(blur(m,16)*.9)
    for _ in range(4): ys,xs=np.nonzero(m*den>1.2); j=r.integers(max(1,len(ys))); run(P,float(xs[j]),float(ys[j]),2.6,r.uniform(20,150),1.2,int(r.integers(1,1e6)),q)
    pt=Paint(W,H); pt.lay(P.astype(f32),['b3201a','14151a','e9e6dd','b3201a','14151a'][k],2.); finish('stencil'+(f'_{k}' if k else ''),pt,(W/q,H/q),r,.4)
def scribbles():
    for k,(L_,cl) in enumerate(((['M + J','AVRIL 96'],'1c2f7a'),(['OU ES TU','SAMIR ?'],'14151a'),(['0143 ???','APPELER MAMAN'],'14151a'),(['VOTEZ RIEN'],'7a1512'),(['ICI ON A DORMI','4 NUITS'],'14151a'))): msg('marker'+(f'_{k}' if k else ''),L_,.055,900,'marker',cl,.0026,age=.45,pad=.05,jit=.075,slant=r_(k),gap=.16)
def r_(k): return [.12,.05,.2,.0,.1][k]
for k in range(4): globals()[f'throwup{k}']=(lambda k:lambda:throwup(k))(k)
for k in range(2): globals()[f'piece{k}']=(lambda k:lambda:piece(k))(k); globals()[f'tally{k}']=(lambda k:lambda:tally(k))(k)
for k in range(5): globals()[f'stencil{k}']=(lambda k:lambda:stencil(k))(k)
for n in ['messages','messages2','messages3','arrows','tags_a','tags_b','tags_c','scribbles']+[f'throwup{k}' for k in range(4)]+['piece0','piece1','tally0','tally1']+[f'stencil{k}' for k in range(5)]: JOBS[n]=(globals()[n],(),())
if __name__=='__main__': main('graffiti')
