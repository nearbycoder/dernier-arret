from bank import *
B=Bank('guns'); 
def shot(i,t,L=.7,win=.25):
    """cut one recorded shot: loudest onset within +-win of t"""
    x=load(i); a=max(0,int((t-win)*SR)); s=x[a:int((t+win)*SR)]; e=np.abs(s); k=int(np.argmax(e>e.max()*db(-9))); return x[a+k-12:a+k-12+int(L*SR)]
def decay(n,t60,hold=0.): t=np.arange(n)/SR; return 10**(-3*np.maximum(0,t-hold)/t60)
def sub(f0_,f1,tau,dur,g=1.):
    n=int(dur*SR);t=np.arange(n)/SR;f=f1+(f0_-f1)*np.exp(-t/.018);return g*np.sin(2*np.pi*np.cumsum(f)/SR)*np.exp(-t/tau)*np.sin(np.minimum(1,t/.0045)*np.pi/2)**2
def blast(n,tau,lo,hi): return bp(noise(n),lo,hi)*np.exp(-np.arange(n)/SR/tau)
def ons(i,th=-14,gap=.3): x=load(i);return [k/SR for k in onsets(x,th,gap)]
def build(name,crack,body,mech,cfg):
    out=[]
    for k in range(6):
        c=shot(*crack[k%len(crack)]); b=shot(*body[(k*2+1)%len(body)]); L=int(cfg['len']*SR)
        c=np.pad(c,(0,max(0,L-len(c))))[:L]; b=np.pad(b,(0,max(0,L-len(b))))[:L]; c=resamp(c,cfg['pc']*rng.uniform(.98,1.02))[:L];b=resamp(b,cfg['pb']*rng.uniform(.97,1.03))[:L]
        c=c/np.abs(c).max(); b=b/np.abs(b).max(); n0=int(.0025*SR)
        cr=shelf(hp(c,900),4500,3,True)*decay(len(c),cfg['tc'],.004); bo=peak(b,cfg['fb'],5,.8)*decay(len(b),cfg['tb'],.012)
        nw=np.zeros(L); m=int(.003*SR); w=np.r_[1,-.72*np.exp(-np.arange(m)/m*3)]; nw[2:2+len(w)]=w*np.exp(-np.arange(len(w))/(.0009*SR)); nw=lp(nw,15000)  # N-wave/muzzle blast front: guarantees <1 ms rise
        s=sub(cfg['s0'],cfg['s1'],cfg['st'],.32,1.)
        me=mech[k%len(mech)]; me=me/np.abs(me).max()
        y=mix((nw,cfg['gn'],0),(cr/np.abs(cr).max(),cfg['gc'],.00005),(bo/np.abs(bo).max(),0,0),(s,cfg['gs']-3,.0022),(blast(int(.12*SR),.022,180,2600)/3,cfg['gb'],.0004),(me,cfg['gm'],cfg['tm']))
        y=y/np.abs(y).max(); y=sat(y,cfg['dr']); y=shelf(y,90,cfg.get('lo',1.5)-1); y=peak(y,130,2.5,.8); y=peak(y,3200,2.,.9); t=np.arange(len(y))/SR; y=y/np.abs(y).max(); y=np.tanh(y*(1+1.5*np.exp(-t/.0014))*1.15)/np.tanh(1.7); out.append(fade(attack(y,-14),.0001,.08))
    return out
slide=[hp(e,500) for e in best(events(393734,-24,.12,.16),6,.05)]; pumpm=[hp(e,350) for e in best(events(790980,-20,.3,.25),4,.05)]; ar=[hp(e,500) for e in best(events(377551,-18,.1,.16),4,.05)]
P1=[(133966,t) for t in ons(133966)][2:14]; P2=[(377786,t) for t in ons(377786) if t>85][:9]; print('pistol',len(P1),len(P2))
S1=[(619041,t) for t in ons(619041,-8,.35)][:4]; S2=[(232954,t) for t in ons(232954,-3,1.5) if t>8][:4]+[(159710,.07)]; print('shotgun',S1,S2)
M1=[(676588,t) for t in ons(676588,-6,.5) if t<8][:6]; M2=[(676588,t) for t in ons(676588,-6,.5) if t<8][::-1]; print('smg',M1)
R1=[(704511,.12),(404562,.05),(421710,.08),(378204,.04)]; R2=[(402791,t) for t in ons(402791,-4,1.) if 9<t<66][:8]; print('rifle',R2)
CF={'pistol':dict(len=.55,pc=1.,pb=.97,tc=.16,tb=.42,fb=420,s0=190,s1=62,st=.045,gn=-1,gc=-2,gs=-5,gb=-8,gm=-22,tm=.032,dr=1.7),
 'shotgun':dict(len=.8,pc=.92,pb=.86,tc=.2,tb=.62,fb=240,s0=165,s1=50,st=.07,gn=0,gc=-2,gs=-3,gb=-3,gm=-40,tm=.3,dr=2.3,lo=2.5),
 'smg':dict(len=.42,pc=1.06,pb=1.04,tc=.12,tb=.3,fb=520,s0=210,s1=70,st=.036,gn=-2,gc=-1,gs=-7,gb=-8,gm=-17,tm=.022,dr=1.6),
 'rifle':dict(len=.7,pc=1.,pb=.94,tc=.24,tb=.55,fb=330,s0=175,s1=52,st=.06,gn=0,gc=0,gs=-3,gb=-6,gm=-19,tm=.028,dr=2.1,lo=2.)}
G={'pistol':build('pistol',P1,P2,slide,CF['pistol']),'shotgun':build('shotgun',S1,S2,pumpm,CF['shotgun']),'smg':build('smg',M1,M2,ar,CF['smg']),'rifle':build('rifle',R1,R2,ar,CF['rifle'])}
ir=load(OUT+'/ir/hall.wav',mono=False); tun=load(OUT+'/ir/tunnel.wav',mono=False)
for w,v in G.items():
    B.add(f'shot_{w}',v,codec='flac',win=.05)
    # stylised room tail: the hall IR minus its first 25 ms, driven by the shot, compressed so the "métro roar" hangs behind the crack
    T=[];F=[]
    for k in (0,3):
        a=v[k][:int(.3*SR)]; q=ir.copy(); q[:int(.022*SR)]*=np.linspace(0,1,int(.022*SR))[:,None]**2; y=conv(a,q); y=comp(y/np.abs(y).max(),-20,1.7,.004,.2,4); y=shelf(y,160,3); y=lp(sat(y/np.abs(y).max(),1.5),9000); T.append(fade(y[:int(3.0*SR)],.004,.7))
    for k in (1,4,5):
        a=lp(v[k][:int(.5*SR)],1500,1); q=tun[int(.03*SR):]; y=mix((a,-9,0),(conv(a,q).mean(1)/3,0,.008)); y=lp(peak(y,300,4,.7),1300,1); F.append(fade(y[:int(2.6*SR)],.001,.6))
    B.add(f'tail_{w}',T,kbps=128,win=.4); B.add(f'far_{w}',F,kbps=64,win=.4)
B.close()
