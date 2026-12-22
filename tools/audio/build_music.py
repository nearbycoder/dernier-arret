"""Original adaptive score "Ligne 0" - 12/8, dotted-quarter = 131.87 BPM (eighth = 7280 samples, so every bar is sample exact), D minor.
Idea: the wagon-wheel rhythm of rail joints (ta-dam ta-dam) drives an industrial shuffle; a worn-out musette waltz sits on top in 3:2 hemiola (two waltz bars per 12/8 bar).
Two harmonic sets (A: i-VI-iv-V..., B: chromatic lament) share bed/pulse/drums. All stems are 16 bars, seamless, start together."""
from bank import *
E=7280; BAR=12*E; N=16*BAR; TAIL=int(4*SR); B=Bank('music') if __name__=='__main__' else None
hall=load(OUT+'/ir/hall.wav',mono=False); train=load(OUT+'/ir/train.wav',mono=False); corr=load(OUT+'/ir/corridor.wav',mono=False)
nn=lambda x:x/(np.abs(x).max()+1e-12); hz=lambda m:440*2**((m-69)/12)
R_=np.random.default_rng(11)
def canvas(L=N): return np.zeros((L+TAIL,2))
def put(c,x,t,g=0.,pan=0.):
    i=int(t); 
    if i<0: x=x[-i:]; i=0
    e=min(len(c),i+len(x)); x=x[:e-i]
    if x.ndim==1: a=(pan+1)*np.pi/4; x=np.stack([x*np.cos(a),x*np.sin(a)],1)*1.2
    c[i:e]+=x*db(g)
def wrap(c,L=N): y=c[:L].copy(); y[:TAIL]+=c[L:L+TAIL]; return y
def verb(c,ir=hall,w=-8,pre=.0,lo=180,hi=6000):
    y=conv(c,ir)[:len(c)]; y=lp(hp(y,lo),hi); 
    if pre: y=np.roll(y,int(pre*SR),0)
    return c+y*db(w)
def cwrap(c,f,L=N):
    """run a time-variant/IIR/reverb process circularly so the loop point stays seamless"""
    x=wrap(c,L); p=min(L,int(4*SR)); y=f(np.concatenate([x[-p:],x])); return y[p:p+L]
# ---------------- instruments ----------------
def table(h,n=2048):
    k=np.arange(1,len(h)+1); ph=np.random.default_rng(3).uniform(0,2*np.pi,len(h))*.25; t=np.arange(n)/n; return (np.array(h)[:,None]*np.sin(2*np.pi*k[:,None]*t+ph[:,None])).sum(0)
def osc(tab,f): p=np.cumsum(f)/SR*len(tab); i=p.astype(int); a=p-i; m=len(tab); return tab[i%m]*(1-a)+tab[(i+1)%m]*a
def reed(m,dur,vel=.8,reeds=(-13,0,15),low=0,scoop=1.):
    """musette free reed: three beating reeds, formant box, bellows, key click"""
    n=int((dur*E if dur>.01 else 0)+.11*SR); f0_=hz(m); nh=int(min(46,13000/f0_)); k=np.arange(1,nh+1); f=k*f0_
    box=1+1.6*np.exp(-(np.log2(f/900)/.55)**2)+1.1*np.exp(-(np.log2(f/2500)/.45)**2)-.5*np.exp(-(np.log2(f/1500)/.25)**2)
    h=k**-(.75+.45*(1-vel))*box/(1+(f/5200)**3)*(1+.35*np.cos(np.pi*k)); tab=table(h); t=np.arange(n)/SR
    bel=1+.07*smooth_rand(n,3.1,abs(int(m*7+dur*3))); at=np.minimum(1,t/(.018+.02*(1-vel)))**.8; rel=np.clip((dur*E/SR+.07-t)/.07,0,1)**1.5; y=0
    for c in reeds: y=y+osc(tab,f0_*2**(c/1200)*(1-scoop*.006*np.exp(-t/.03))*(1+.0008*smooth_rand(n,5,abs(int(abs(c)+m)))))
    if low: y=y+low*osc(tab,np.full(n,f0_/2)*1.0015)
    click=np.zeros(n); q=min(n,900); click[:q]=bp(noise(q),900,4200)*np.exp(-np.arange(q)/170.)*.16
    return ((y/ (np.abs(y).max()+1e-9)*bel+.012*bp(noise(n),1200,6000))*at*rel+click)*vel
def saws(m,n,det=(-9,-3,4,11),seed=0):
    f=hz(m); k=np.arange(1,int(16000/f)+1); tab=table(1/k); r=np.random.default_rng(abs(int(seed))); return sum(osc(np.roll(tab,r.integers(2048)),np.full(n,f*2**(d/1200))) for d in det)/len(det)
def svf(x,fc,q=1.2):
    """time-variant lowpass (4 pole-ish), numba"""
    return _svf(_svf(x,np.broadcast_to(fc,x.shape).astype(float),q),np.broadcast_to(fc,x.shape).astype(float),.7)
from numba import njit
@njit(cache=True)
def _svf(x,fc,q):
    a=0.;b=0.;o=np.zeros(len(x))
    for i in range(len(x)):
        g=np.tan(np.pi*min(fc[i],20000.)/48000);k=1/q;h=1/(1+g*(g+k));v=x[i]-b;v1=h*(a+g*v);v2=b+g*v1;a=2*v1-a;b=2*v2-b;o[i]=v2
    return o
def kick(L=.38,f=47): n=int(L*SR);t=np.arange(n)/SR; y=np.sin(2*np.pi*np.cumsum(f+230*np.exp(-t/.009)+45*np.exp(-t/.05))/SR)*np.exp(-t/.13); y+=bp(noise(n),1500,7000)*np.exp(-t/.004)*.35; return fade(np.tanh(y*2.6),.0003,.05)
rail=[attack(x) for x in best(events(371353,th=-14,gap=.35,mx=.5),5)]; pipe=[attack(x) for x in best(events(687242,th=-12,gap=.5,mx=.9),6)]; sheet=[attack(x) for x in best(events(181277,th=-10,gap=.7,mx=.8),6)]; gates=[attack(x,-14) for x in best(events(219587,th=-20,gap=.6,mx=1.),2)]
def snare(k): n=int(.42*SR);t=np.arange(n)/SR; y=mix((nn(sheet[k%len(sheet)])[:n],-3,0),(nn(bp(noise(n),900,9000))*np.exp(-t/.075),-5,0),(np.sin(2*np.pi*(178*t+3*np.exp(-t/.01)))*np.exp(-t/.06),-3,0),(nn(gates[k%len(gates)])[:n],-9,0)); y=np.tanh(nn(y)*2.2); y*=np.clip((.24-t)/.05,0,1)**.7*.85+.15*np.exp(-t/.12); return fade(y,.0003,.05)
def hat(L,seed,b=7000): n=int(L*4*SR)+400; return hp(np.random.default_rng(seed).standard_normal(n),b)*np.exp(-np.arange(n)/SR/L)*np.minimum(1,np.arange(n)/60)
# ---------------- harmony ----------------
D,Eb,Ee,F,Gb,G,Ab,A,Bb,Bn,C,Db=range(2,14)   # pitch classes (D=2 .. C#=13)
A_=[('Dm',2,[62,65,69])]*2+[('Bb',10,[62,65,70])]*2+[('Gm',7,[62,67,70])]*2+[('A',9,[61,64,69])]*2+[('Dm',2,[62,65,69])]*2+[('F',5,[60,65,69])]*2+[('Em7b5',4,[62,67,70])]+[('Gm6',7,[62,64,70])]+[('A7',9,[61,64,67])]*2
B8=[('Dm',2,[62,65,69]),('Dm/C#',1,[62,65,69]),('Dm/C',0,[62,65,69]),('Bdim',11,[62,65,68]),('Bb',10,[62,65,70]),('Bb',10,[62,65,70]),('Eb',3,[63,67,70]),('A7',9,[61,64,67])]; B_=B8+B8
SET={'a':A_,'b':B_}
def root(pc,lo=33): return lo+(pc-lo)%12   # A1..G#2
# ---------------- stems ----------------
def bed():
    c=canvas(); t=np.arange(N+TAIL)/SR; L=N/SR; w=lambda k:2*np.pi*k/L  # all LFOs periodic in the loop
    fq=lambda f:round(f*L)/L
    y=sum(g*np.sin(2*np.pi*fq(f)*t+p) for f,g,p in ((36.7,.9,0),(36.95,.6,1),(73.4,.45,2),(73.9,.3,0),(110.1,.12,1),(77.8,.10,4)))*(1+.35*np.sin(w(2)*t)); put(c,np.tanh(y*1.4),0,-12)
    def res(i,a,sp,f,q=18): x=resamp(load(i)[int(a*SR):int((a+16)*SR)],sp); return nn(sum(peak(bp(x,f*k*.9,f*k*1.1),f*k,12,q) for k in (1,2,3)))
    for i,a,sp,f,st,g,p in ((197302,6,.5,146.8,0,-6,-.6),(580261,28,.5,220,4,-8,.6),(27553,0,.62,155.6,8,-7,-.2),(197302,22,.45,110,10.5,-6,.5),(580261,8,.5,293.7,12.5,-11,-.7),(132293,3,.4,311,6,-13,.7)):
        x=res(i,a,sp,f); x=x[:int(6*BAR)]; put(c,fade(x,2.5,min(5,len(x)/SR/2.2)),st*BAR,g,p)
    wn=np.stack([pink(N),pink(N)],1); wn=bp(wn,180,900)*(.5+.5*np.sin(w(3)*t[:N]))[:,None]**2; put(c,nn(wn),0,-24)
    return cwrap(c,lambda x:lp(verb(sat(x*.9,1.2),hall,-7),5200))
def pulse():
    c=canvas()
    for b in range(16):
        for h in range(2 if b%4==3 or b>=8 else 1):
            for j,(e,v) in enumerate(((0,0),(1,-4),(3,-2),(4,-6))):
                t=(b*12+h*6+e)*E+R_.integers(-140,140); k=(b*3+j)%5; r=lp(resamp(nn(rail[k]),.62+.05*(j%2)),2600); n=int(.2*SR);q=np.arange(n)/SR; th=np.sin(2*np.pi*(62*q+1.6*np.exp(-q/.012)))*np.exp(-q/.045)
                put(c,r,t,v-6-h*2,-.25+.5*(j%2)); put(c,th,t,v-3-h*2)
        for e in range(12): put(c,hat(.016 if e%3 else .035,b*12+e,4200),(b*12+e)*E,-25+(4 if e%3==0 else 0)+(2.5 if e%3==2 else 0)+R_.uniform(-1.5,1),.35*np.sin(e*.9))
        if b%2: put(c,resamp(nn(pipe[b//2%6]),.7),(b*12+10)*E,-17,.5 if b%4==1 else -.5)
    return cwrap(c,lambda x:sat(verb(x,train,-3)+conv(x,corr)[:len(x)]*.12,1.6))
def drums():
    c=canvas(); K=kick()
    for b in range(16):
        fill=b in (7,15)
        for e,v in ((0,0),(5,-5),(6,-1),(11,-7)) if b%2==0 else ((0,0),(2,-6),(6,-1),(8,-4)): put(c,K,(b*12+e)*E,v-3)
        for e in (3,9): put(c,snare(b*2+e),(b*12+e)*E+90,-5)
        if fill:
            for j,e in enumerate((6,7,8,9,10,11)): put(c,resamp(snare(j),1-.05*j),(b*12+e)*E,-11+j,-.5+.2*j)
        for e in (0,2,3,5,6,8,9,11): put(c,hat(.03 if e%3==0 else .05,900+b*12+e,6500),(b*12+e)*E+R_.integers(-60,120),-21+(2 if e%3==2 else 0),.3)
        if b%8==0: put(c,resamp(nn(gates[0]),.6),b*BAR,-9,-.3); put(c,resamp(nn(sheet[1]),.5),b*BAR,-10,.4)
    return cwrap(c,lambda x:comp(sat(verb(x,corr,-17),1.4),-14,3,.008,.12,3))
def bass(s):
    c=canvas(); P=SET[s]
    for b,(nm,pc,ch) in enumerate(P):
        r=root(pc); nx=root(P[(b+1)%16][1]); pat=[(0,2,0),(2,1,0),(3,2,12),(5,1,0),(6,2,0),(8,1,0),(9,2,7 if nm[-1]!='m' or 1 else 7),(11,1,0)]
        if nx!=r: pat[-1]=(11,1,(nx-r)+(1 if nx<r else -1))
        for e,d,o in pat:
            n=int(d*E*.93); t=np.arange(n)/SR; m=r+o; x=saws(m,n,(-6,6),b*12+e)+.5*np.sign(np.sin(2*np.pi*hz(m)*t)); ac=1. if e%3==0 else .7; op=.5+.5*np.sin(2*np.pi*(b*12+e)/192-1.2)
            x=svf(x,90+(500+1500*op)*ac*np.exp(-t/.07)+160,2.2); x=np.tanh(x*2.4)*.8+np.sin(2*np.pi*hz(m)*t)*.7; put(c,fade(x*ac,.002,.012),(b*12+e)*E,-7)
    return cwrap(c,lambda x:peak(lp(hp(sat(x*.9,1.8),34),3800),900,2,.8).mean(1)[:,None]*np.ones(2))
W={'a':[ # melody fragments, (bar, eighth, dur, midi) - silence between them matters
 (0,0,3,69),(0,3,1,70),(0,4,1,69),(0,5,1,68),(0,6,4,69),(0,10,1,74),(0,11,1,76),(1,0,4,77),(1,4,1,76),(1,5,1,74),(1,6,3,73),(1,9,1,74),(1,10,2,69),
 (2,0,3,70),(2,3,1,72),(2,4,2,74),(2,6,2,77),(2,8,2,74),(2,10,2,70),(3,0,6,65),
 (5,6,2,79),(5,8,2,77),(5,10,2,74),(6,0,3,76),(6,3,1,77),(6,4,2,76),(6,6,2,73),(6,8,2,69),(6,10,2,64),(7,0,8,73),
 (8,0,2,81),(8,2,1,82),(8,3,1,81),(8,4,2,77),(8,6,2,74),(8,8,2,77),(8,10,2,81),(9,0,5,80),(9,5,1,81),(9,6,6,81),
 (12,0,2,79),(12,2,2,76),(12,4,2,74),(12,6,2,76),(12,8,2,70),(12,10,2,67),(13,0,2,74),(13,2,2,70),(13,4,2,67),(13,6,6,64),(14,0,1,69),(14,1,1,73),(14,2,1,76),(14,3,1,79),(14,4,2,82),(14,6,6,81),(15,0,2,79),(15,2,2,76),(15,4,2,73),(15,6,5,69)],
 'b':[(0,0,2,74),(0,2,2,77),(0,4,2,81),(0,6,4,80),(0,10,2,81),(1,0,2,77),(1,2,2,73),(1,4,2,74),(1,6,6,69),(2,0,2,72),(2,2,2,77),(2,4,2,81),(2,6,2,79),(2,8,2,77),(2,10,2,74),(3,0,8,80),
 (4,6,1,70),(4,7,1,72),(4,8,1,74),(4,9,1,76),(4,10,1,77),(4,11,1,79),(5,0,3,82),(5,3,1,81),(5,4,2,77),(5,6,6,74),(6,0,2,79),(6,2,1,80),(6,3,1,79),(6,4,2,75),(6,6,2,70),(6,8,2,67),(6,10,2,75),(7,0,3,73),(7,3,1,74),(7,4,2,76),(7,6,5,79),
 (8,0,1,86),(8,1,1,85),(8,2,2,86),(8,4,2,81),(8,6,1,77),(8,7,1,76),(8,8,2,77),(8,10,2,74),(9,0,8,73),(10,0,1,84),(10,1,1,83),(10,2,2,84),(10,4,2,81),(10,6,2,77),(10,8,2,72),(10,10,2,69),(11,0,4,80),(11,4,2,77),(11,6,5,74),
 (13,0,2,82),(13,2,2,81),(13,4,2,79),(13,6,2,77),(13,8,2,76),(13,10,2,74),(14,0,6,75),(14,6,3,79),(14,9,1,77),(14,10,2,75),(15,0,2,73),(15,2,2,76),(15,4,2,79),(15,6,1,82),(15,7,1,81),(15,8,1,79),(15,9,1,76),(15,10,2,73)]}
def decay_tape(x,seed,amt=1.,noise_db=-46):
    """found-on-a-reel: wow, flutter, dropouts, band loss, hiss. wow is periodic so the loop closes"""
    n=len(x); t=np.arange(n)/n; r=np.random.default_rng(seed); w=sum(r.uniform(.3,1)*np.sin(2*np.pi*k*t+r.uniform(0,6.28)) for k in (9,14,23,37))*.0016*amt+.0006*amt*np.sin(2*np.pi*round(6.3*n/SR)*t); d=np.cumsum(w); d-=np.linspace(0,d[-1],n)
    p=np.arange(n)+d; o=np.stack([np.interp(p,np.arange(n),x[:,k],period=n) for k in (0,1)],1); g=np.ones(n)
    for _ in range(int(5*amt)): i=r.integers(n-9000); m=r.integers(1500,8000); g[i:i+m]*=1-.75*np.sin(np.linspace(0,np.pi,m))
    o=o*g[:,None]; o=lp(hp(sat(o*1.1,1.5),190),5200,1); return o+np.stack([noise(n),noise(n)],1)*db(noise_db)*.4
def acc(s):
    c=canvas(); P=SET[s]
    for b,e,d,m in W[s]:
        v=.7+.2*(e%6==0); put(c,reed(m,d*.94,v),(b*12+e)*E+R_.integers(-90,260),-6,.12)
        if d>=4: put(c,reed(m-12,d*.94,.5,(0,9)),(b*12+e)*E,-15,-.2)
    for b,(nm,pc,ch) in enumerate(P): # left hand oom-pah-pah in quarters (2E); drops out where the reel is "broken"
        if s=='a' and b in (4,10,11): continue
        for w in (0,6):
            put(c,reed(root(pc)+12+(7 if w else 0),1.5,.75,(-4,5),.7),(b*12+w)*E,-10,-.3)
            for q in (2,4):
                for m in ch: put(c,reed(m,.85,.5,(-11,12)),(b*12+w+q)*E+R_.integers(0,200),-18,-.3)
    return cw2(decay_tape(wrap(c),5 if s=='a' else 9),lambda x:verb(x,hall,-6))
def cw2(y,f): p=int(4*SR); return f(np.concatenate([y[-p:],y]))[p:p+len(y)]
def lead(s):
    c=canvas(); P=SET[s]
    for b in range(16): # metallic arpeggio, 12 per bar, FM bell-ish, filtered through slow swell
        ch=P[b][2]; seq=[ch[0]+12,ch[1]+12,ch[2]+12,ch[1]+24,ch[2]+12,ch[1]+12]*2
        for e,m in enumerate(seq):
            n=int(.32*SR); t=np.arange(n)/SR; f=hz(m); ix=2.6*np.exp(-t/.05); y=np.sin(2*np.pi*f*t+ix*np.sin(2*np.pi*f*1.414*t)+.5*ix*np.sin(2*np.pi*f*3.01*t))*np.exp(-t/.1); put(c,y,(b*12+e)*E,-15+(3 if e%3==0 else 0)+3*np.sin(b/16*np.pi),.65*(-1)**e)
    H=[(0,4,81,80),(4,4,86,85),(8,4,81,82),(12,4,88,81)] if s=='a' else [(0,4,86,80),(4,4,82,85),(8,4,86,89),(12,4,87,85)]
    for b,L,m,m2 in H: # bowed-metal/string siren, slides into the next pitch
        n=L*BAR; t=np.arange(n)/n; f=hz(m)*(hz(m2)/hz(m))**(np.clip((t-.72)/.2,0,1)**2)*(1+.0045*np.sin(2*np.pi*5.4*np.arange(n)/SR)*np.clip(t*3,0,1)); k=np.arange(1,14); tab=table(1/k*(1+.5*(-1)**k)); y=sum(osc(tab,f*2**(d/1200)) for d in (-12,-4,5,13))/4; y=svf(y,700+3800*t**1.5,1.); y*=np.minimum(1,t/.35)**1.5*np.clip((1-t)/.05,0,1); y=y+.25*nn(bp(noise(n),2500,5000))*y; put(c,y,b*BAR,-11,.0)
    return cwrap(c,lambda x:hp(verb(sat(x,1.3),hall,-5),240))
def wall(s):
    c=canvas(); P=SET[s]; b=0
    while b<16:
        L=1
        while b+L<16 and P[b+L][:2]==P[b][:2] and L<2: L+=1
        r=root(P[b][1],38); n=int(L*BAR*.985); t=np.arange(n)/SR; th=[r,r+7,r+12]+[m-12 for m in P[b][2]]
        for j,m in enumerate(th):
            for side in (-1,1):
                x=saws(m,n,(-14*side,-2,9*side),j*7+side+b); put(c,x*np.minimum(1,t/.012)*(.72+.28*np.exp(-t/.25)),b*BAR,-14-(3 if j>2 else 0),side*.8)
        for m in P[b][2]: put(c,reed(m,L*12*.97,.9,(-19,0,21),.8),b*BAR,-14)
        b+=L
    def f(x):
        n=len(x); y=np.stack([np.tanh(3.2*peak(x[:,k],700,4,.8)) for k in (0,1)],1); y=lp(y,4300); y=peak(y,2400,3,1.); e=np.arange(n)%E/E; gate=.55+.45*np.clip(1.4-e*1.3,0,1); return hp(verb(y*gate[:,None],corr,-16),70)
    return cwrap(c,f)
def waltz(name,bars,q,mel,ch,extra=None,tapeamt=1.6,rails=True,vb=-3,seed=3):
    """slow 3/4 pieces: q = samples per quarter"""
    L=bars*3*q; c=canvas(L); k=q/2/E
    for (b,e,d,m) in mel: put(c,reed(m,d*k*.95,.62+.15*(e==0),(-10,0,12),scoop=1.6),(b*6+e)*q//2+R_.integers(-300,500),-7,.1)
    for b,(pc,hs) in enumerate(ch):
        if pc is None: continue
        put(c,reed(root(pc)+12,k*2.2,.5,(-3,4),.6),b*3*q,-13,-.25)
        for j in (1,2):
            for m in hs: put(c,reed(m,k*1.1,.34,(-9,10)),(b*3+j)*q+R_.integers(0,500),-20,-.25)
    y=cw2(decay_tape(wrap(c,L),seed,tapeamt,-42),lambda x:verb(x,hall,vb,.02,160,4200)); t=np.arange(L)/SR; T=L/SR; fq=lambda f:round(f*T)/T
    dr=np.tanh(sum(g*np.sin(2*np.pi*fq(f)*t+p) for f,g,p in ((36.7,.8,0),(37.0,.5,1),(73.4,.4,2),(110.1,.14,0),(146.2,.06,1)))*1.2)*(.8+.2*np.sin(2*np.pi*3*t/T)); y=y+dr[:,None]*.13
    if rails:
        r=canvas(L)
        for b in range(0,bars,2):
            for e in (0,.42,1.5,1.92): put(r,lp(resamp(nn(rail[(b+int(e))%5]),.5),900),int((b*3+e)*q),-16,.4)
        y=y+cw2(wrap(r,L),lambda x:verb(lp(x,700),hall,2))*.8
    return y
M1=[(0,0,3,69),(0,3,1,70),(0,4,2,69),(1,0,6,65),(2,0,3,67),(2,3,1,69),(2,4,2,67),(3,0,6,62),(4,0,2,70),(4,2,2,74),(4,4,2,79),(5,0,4,77),(5,4,2,74),(6,0,3,76),(6,3,1,77),(6,4,2,76),(7,0,5,73),
 (8,0,3,81),(8,3,1,82),(8,4,2,81),(9,0,4,77),(9,4,2,74),(10,0,3,79),(10,3,1,77),(10,4,2,74),(11,0,6,70),(12,0,2,76),(12,2,2,74),(12,4,2,70),(13,0,2,69),(13,2,2,67),(13,4,2,64),(14,0,6,62),
 (16,0,4,77),(16,4,2,76),(17,0,4,74),(17,4,2,72),(18,0,4,70),(18,4,2,69),(19,0,6,67),(20,0,4,75),(20,4,2,74),(21,0,4,70),(21,4,2,67),(22,0,2,73),(22,2,2,76),(22,4,2,79),(23,0,6,81),
 (24,0,3,86),(24,3,1,85),(24,4,2,86),(25,0,4,81),(25,4,2,77),(26,0,3,82),(26,3,1,81),(26,4,2,79),(27,0,6,74),(28,0,2,76),(28,2,2,79),(28,4,2,82),(29,0,3,81),(29,3,1,79),(29,4,2,73),(30,0,8,74)]
Dm,Bb_,Gm,A7,FF,Eb_,Em=(2,[62,65,69]),(10,[62,65,70]),(7,[62,67,70]),(9,[61,64,67]),(5,[60,65,69]),(3,[63,67,70]),(4,[62,67,70])
C1=[Dm,Dm,Gm,Dm,Gm,Bb_,A7,A7,Dm,Bb_,Gm,Gm,Em,A7,Dm,(None,[]),FF,Dm,Bb_,Gm,Eb_,Eb_,A7,A7,Dm,Dm,Gm,Bb_,Em,A7,Dm,(None,[])]
M2=[(0,0,6,69),(1,0,4,65),(1,4,2,64),(2,0,6,62),(4,0,4,70),(4,4,2,69),(5,0,6,67),(6,0,2,64),(6,2,2,67),(6,4,2,70),(7,0,6,69),(8,0,6,74),(9,0,4,72),(9,4,2,70),(10,0,6,68),(11,0,6,65),(12,0,4,67),(12,4,2,65),(13,0,6,64),(14,0,10,62)]
C2=[Dm,Dm,Bb_,Bb_,Gm,Gm,Em,A7,Dm,(0,[62,65,69]),(11,[62,65,68]),Bb_,Gm,A7,Dm,(None,[])]
# ---------------- stingers (one-shots, in key; start is musically quantised by the engine) ----------------
def rd(m,dur,*a,**k):
    x=reed(m,dur,*a,**k); n=len(x); t=np.arange(n)/n; return x*(1-np.clip((t-.25)/.75,0,1)**.8)**1.3 if dur>3 else x  # bellows run out of air
def sting():
    S={}; L=int(3.4*SR)
    def new(L_=L): return np.zeros((L_,2))
    c=new(); rv=nn(resamp(gates[0],.5))[::-1][:int(.0*SR)] # wave start: iron + sub drop + low reeds on a tritone, no brass cliché
    n=int(2.4*SR);t=np.arange(n)/SR; put(c,np.sin(2*np.pi*np.cumsum(31+70*np.exp(-t/.16))/SR)*np.exp(-t/.5)*np.clip((2.4-t)/.8,0,1),0,-2); put(c,resamp(nn(gates[0]),.42),0,-4,-.3); put(c,resamp(nn(sheet[2]),.38),0,-5,.4); put(c,nn(pipe[2]),0,-9)
    for m,g in ((38,-8),(45,-11),(50,-12),(56,-14)): put(c,rd(m,8,.95,(-22,0,25),.9)*np.exp(-np.arange(int(8*E+.11*SR))/SR/.9),200,g,.0)
    S['st_wave']=[fade(verb(np.tanh(c*1.3),hall,-4),.0005,.8)]
    c=new(int(5*SR)) # clear: tired Picardy cadence on the accordion + far bell
    for j,(m,s_,d) in enumerate(((69,0,2),(70,2,2),(73,4,2),(74,6,12),(66,6,12),(69,6,12),(62,6,12),(78,8,10))): put(c,rd(m,d,.6,(-12,0,14)),s_*E,-9-(3 if j>3 else 0),(-1)**j*.25)
    put(c,rd(50,12,.6,(-3,4),.8),6*E,-9); bl=nn(attack(load(411089))[:int(2*SR)]); put(c,resamp(bl,.5),6*E,-17,.5)
    S['st_clear']=[fade(verb(decay_tape(c,4,1.2,-60),hall,-5),.002,1.2)]
    for k,ns in enumerate(([62,69,74],[62,65,69,74,77],[62,65,69,74,77,81,86])): # tier-ups: fast rising rail-bell/accordion run that lands on iron
        c=new(int((1.6+.5*k)*SR))
        for j,m in enumerate(ns): put(c,rd(m+0,.9 if j<len(ns)-1 else 5,.9,(-14,0,16)),j*E*.5,-8,.4*(-1)**j); f=hz(m+12);n=int(.5*SR);t=np.arange(n)/SR; put(c,np.sin(2*np.pi*f*t+1.6*np.exp(-t/.05)*np.sin(2*np.pi*2.76*f*t))*np.exp(-t/.16),j*E*.5,-13,-.4*(-1)**j)
        e=(len(ns)-1)*E*.5; put(c,resamp(nn(sheet[k]),.7-.1*k),e,-9+k); put(c,kick(.4,45),e,-7+k*2); S[f'st_tier{k+1}']=[fade(verb(np.tanh(c*1.4),hall,-9),.001,.5)]
    c=new(int(7*SR)) # death: the reel runs down
    for m in (62,65,69,74,57,50): put(c,rd(m,22,.8,(-16,0,18),.5),0,-10)
    put(c,np.concatenate([nn(pulse()[:int(3.4*SR)]).mean(1)]),0,-8); r=np.maximum(.02,1-(np.arange(int(5.2*SR))/SR/3.6)**1.4); y=varispeed(c,r)[:int(4.2*SR)]; y=np.concatenate([y,np.zeros((int(2.5*SR),2))]); n=int(3*SR);t=np.arange(n)/SR; put(y,np.sin(2*np.pi*np.cumsum(27+40*np.exp(-t/.5))/SR)*np.exp(-t/1.1),int(.05*SR),-3)
    S['st_death']=[fade(verb(lp(y,3000),hall,0),.001,1.5)]
    c=new(int(4.5*SR)) # special wave: reversed iron + siren reeds
    x=nn(resamp(gates[1],.35)); x=x[:int(1.5*SR)][::-1]*np.linspace(0,1,min(len(x),int(1.5*SR)))**2; put(c,x,0,-6); 
    for m,g in ((50,-7),(56,-8),(62,-10),(68,-12)): q=rd(m,11,1,(-25,0,28),.8); put(c,q*np.minimum(1,np.arange(len(q))/SR/.05),int(1.5*SR),g)
    put(c,kick(1.2,32),int(1.5*SR),-1); put(c,resamp(nn(sheet[3]),.33),int(1.5*SR),-3); S['st_special']=[fade(verb(np.tanh(c*1.6),hall,-3),.002,1.)]
    return S
def add(key,y): B.add(key,[y],loop=1,kbps=112,win=3.); print(key,round(lufs(y),1),flush=True)
JOBS={'mus_bed':bed,'mus_pulse':pulse,'mus_drums':drums,**{f'mus_{k}_{x}':(lambda f=f,x=x:f(x)) for x in 'ab' for k,f in (('bass',bass),('acc',acc),('lead',lead),('wall',wall))},
 'mus_menu':lambda:waltz('menu',32,30720,M1,C1),'mus_results':lambda:waltz('results',16,36000,M2,C2,tapeamt=2.2,rails=False,vb=-1,seed=8),'stings':sting}
def job(k):
    import zlib,dsp; dsp.rng=globals()['rng']; y=JOBS[k](); return k,y,sorted(dsp.USED)
if __name__=='__main__':
    from concurrent.futures import ProcessPoolExecutor; import dsp
    res={}
    with ProcessPoolExecutor(3) as ex:
        for k,y,u in ex.map(job,JOBS): res[k]=y; dsp.USED|=set(u); print(k,round(lufs(y),1) if k!='stings' else list(y),flush=True)
    for k,y in res.items():
        if k!='stings': B.add(k,[y],loop=1,kbps=112,win=3.)
    for k,v in res['stings'].items(): B.add(k,v,kbps=128,win=.4)
    json.dump(dict(eighth=E,bar=BAR,bars=16),open(B.d+'/meta.json','w')); B.close()
