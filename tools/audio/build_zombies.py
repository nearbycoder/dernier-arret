"""12 individuals. Human recordings -> per-individual size (formant+pitch), throat (subharmonic growl), wetness, age, damage. No creature-library feel: consonants, breath and choking stay audible."""
import sys
from bank import *
from concurrent.futures import ProcessPoolExecutor
cut=lambda i,a,b: fade(load(i)[int(a*SR):int(b*SR)],.012,.06)
S={ # hand-picked from the contact sheets: (id, start, end)
 'idleM':[(133974,.25,2.5),(221688,.1,3.),(58626,3,5.4),(58626,6.2,8),(58626,8.6,11.2),(58626,14.2,16.4),(426628,.3,3.6),(169843,.6,2.6),(173128,.4,3),(173128,8.,10.6),(173128,15.,17.8),(213835,1,3.2),(213835,7,9.4),(213835,18,20.2),(213835,30,32.5),(213835,44,46),(612699,.2,2.6),(612699,2.6,5),(496080,.1,2.5),(496080,3.8,6.4),(463721,.1,1.9),(370036,1.4,2.6),(125405,3,5.4),(125405,14,16.4),(125405,27,29.6),(483823,0,1.35),(813270,0,2.6),(813270,5,7.4)],
 'aggroM':[(171638,.75,3.3),(171638,4.1,5.8),(42201,.05,1.6),(42201,1.7,2.6),(42201,2.65,3.95),(193759,.12,1.7),(323819,.05,2.6),(157010,0,1.3),(157010,2.2,3.7),(245223,.2,2.4),(242195,14.1,16.4),(612699,5,7.6),(454836,.4,1.45),(315847,1.6,3.8)],
 'attackM':[(614674,.75,1.35),(172004,0,.5),(218895,.1,.65),(218895,2.6,3.1),(218895,4.1,4.7),(218895,8.2,8.8),(184677,6.3,7.7),(184677,11.8,13),(348310,.15,1.05),(42201,1.7,2.55),(157010,3.8,4.9),(256603,.12,.9),(256603,3.6,4.3),(454836,.42,1.3)],
 'hurtM':[(211536,.12,.55),(211536,1.3,1.8),(211536,2.2,2.8),(211536,4.2,4.8),(211536,5.4,6.),(643670,.05,.6),(643670,3.2,3.9),(643670,6.5,7.1),(643670,9.,9.7),(610998,1,2),(610998,5,6.2),(610998,10.2,11.4),(80438,0,.55),(80438,1.75,2.35),(80438,5.6,6.4),(404327,.6,1.2),(404327,2.4,3.3),(547209,0,.3),(50924,0,.35)],
 'deathM':[(166943,3.7,4.7),(166943,4.9,7),(166943,7,8.1),(564253,.8,2.3),(564253,3.4,5.0),(610998,12.6,14.4),(610998,16,18),(417539,.22,1.45),(426637,.35,2.2),(426637,2.7,3.7),(813270,16.5,19.4),(51136,.4,2.),(51136,2.5,3.4),(612699,10,13.4),(845162,5.6,8.8)],
 'screamM':[(9432,.45,3.2),(221544,.3,1.65),(540821,.1,3.7),(540821,5.5,8.4),(540821,12.8,14.1),(845162,.2,2.6),(845162,3.3,4.8),(845162,9.3,12),(435651,.05,2.1)],
 'idleF':[(319537,2,3.2),(319537,4,6.2),(319537,7.2,8.8),(127005,1,3.6),(127005,8.5,11),(127005,18.6,21),(127005,30,32),(113364,1.7,2.3),(113364,2.6,3.1),(113364,3.8,4.6),(688417,1.3,3.2),(688417,5,7),(688417,15,17)],
 'aggroF':[(179345,.05,.9),(179345,.9,1.85),(179345,1.85,2.6),(42849,.2,1.4),(42849,1.4,2.45),(333832,.1,2.4),(319258,2.6,4.)],
 'attackF':[(319258,1.3,2.1),(319258,2.,2.8),(319258,3.6,4.4),(319258,5.2,6.),(179345,.9,1.8),(319258,7.4,8.2),(42849,1.45,2.3)],
 'hurtF':[(319258,8.8,9.4),(319258,10.2,10.8),(319258,11.4,12.),(319258,12.6,13.2),(113364,5.2,5.8),(113364,6.5,7.1),(277564,0,.9)],
 'deathF':[(208893,1.15,2.2),(169810,2.3,4.2),(319537,9.2,11.4),(127005,35,38),(42849,2.55,4.3)],
 'screamF':[(9429,.28,2.6),(208893,4.4,6.05),(169810,.25,2.),(169810,5.2,6.9),(355741,0,3.2),(333832,.1,3.2),(42849,2.55,4.4)]}
_e=lambda i,mx: [(i,a/SR,min(b/SR,a/SR+mx)) for a,b in segs(load(i),-26,.1,.12,.01,.08) ]
S['attackF']=_e(319258,.95)[:9]+S['attackF'][4:5]+S['attackF'][6:]; S['hurtF']=_e(319258,.7)[9:18]+S['hurtF'][4:]
S['hurtF']=[s for s in S['hurtF'] if os.path.exists(f'{RAW}/{s[0]}.ogg')]
def track(x):  # crude f0 contour for growl sync
    n=1024;o=[];h=256;last=110.
    for i in range(0,max(1,len(x)-n),h):
        s=x[i:i+n]*np.hanning(n);r=np.fft.irfft(np.abs(np.fft.rfft(s,2*n))**2)[:n];a,b=SR//520,SR//75;k=a+int(np.argmax(r[a:b]))
        if r[k]>.3*r[0]: last=.7*last+.3*SR/k
        o.append(last)
    return np.interp(np.arange(len(x)),np.arange(len(o))*h+n/2,o)
def voice(x,p):
    """p: size (formant), pit (pitch ratio), str (stretch), growl 0..1, wet 0..1, breath 0..1, air (high damp), q (nasal/hollow resonance)"""
    r=np.random.default_rng(p['seed']); x=hp(x,70); x=x/np.abs(x).max()
    k=p['pit']*r.uniform(.95,1.05); y=resamp(x,k); L0=len(y)            # tape-style first: keeps throat texture phase-true
    y=formant(y,p['size']/k)                                            # then put the vocal tract where this body wants it
    s=p['str']*r.uniform(.95,1.12)*k**.6
    if abs(s-1)>.06: y=stretch(y,s)
    n=len(y); e=env(y,.004,.05); e/=e.max(); t=np.arange(n)/SR
    # throat: aperiodic amplitude flutter at f0/2..f0/4 (false folds)
    f=track(y); f=np.clip(f,60,420)/(3 if f.mean()>220 else 2); f=f*(1+.12*smooth_rand(n,13,p['seed'])); ph=np.cumsum(f)/SR; am=.5+.5*np.sin(2*np.pi*ph+1.3*np.sin(2*np.pi*ph*.5)); g=p['growl']
    y=y*(1-g*.75*am**1.5*(.7+.3*smooth_rand(n,5,p['seed']+1)))
    low=lp(resamp(np.r_[y,np.zeros(int(n*.02))],.5)[:n] if n>4000 else y,900); y=mix((y,0,0),(low[:n],-15+11*g,.004))[:n]
    # breath and fluid modulated by the voice itself
    br=bp(r.standard_normal(n),900,5200)*e**.8*(.6+.4*smooth_rand(n,9,p['seed']+2)); y=mix((y/np.abs(y).max(),0,0),(br/np.abs(br).max(),-26+15*p['breath'],0))
    if p['wet']>0:
        w=np.zeros(n)
        for _ in range(int(n/SR*r.uniform(14,30)*p['wet'])+2): # popping saliva/blood bubbles: short upward chirps
            i=int(r.uniform(0,max(1,n-2600))); m=int(r.uniform(.006,.026)*SR); q=np.arange(m)/m; fr=r.uniform(260,900); w[i:i+m]+=np.sin(2*np.pi*np.cumsum(fr*(1+1.1*q**2))/SR)*np.sin(np.pi*q)**2*r.uniform(.2,1)*(.05+e[i])
        y=mix((y,0,0),(w,-13+6*p['wet'],0))[:n]
    y=peak(y,p['q'],p.get('qg',4),2.2); y=comp(y/np.abs(y).max(),-12,1.8,.006,.14,2); y=sat(y/np.abs(y).max(),1.05+.8*g); y=lp(shelf(y,180,2+2*g),p['air']); y=hp(y,75)
    y=head(y,-22,.012); n=len(y); t=np.linspace(0,1,n); y=y*(1-.8*np.clip((t-.62)/.38,0,1)**1.4); return fade(y,.006,min(.3,n/SR*.25))  # breath runs out instead of a tape cut
V=[ # name, sex, params
 ('m1','M',dict(size=.96,pit=.88,str=1.05,growl=.45,wet=.5,breath=.5,air=9000,q=620)), ('m2','M',dict(size=.88,pit=.76,str=1.1,growl=.6,wet=.7,breath=.3,air=7000,q=430)),
 ('m3','M',dict(size=1.06,pit=1.02,str=1.,growl=.35,wet=.3,breath=.75,air=11000,q=980)), ('m4','M',dict(size=.92,pit=.92,str=1.25,growl=.75,wet=.2,breath=.6,air=6500,q=520)),
 ('m5','M',dict(size=1.0,pit=.82,str=1.15,growl=.3,wet=.95,breath=.4,air=8500,q=760)), ('m6','M',dict(size=1.1,pit=1.12,str=.95,growl=.5,wet=.4,breath=.45,air=10500,q=1250)),
 ('m7','M',dict(size=.84,pit=.7,str=1.2,growl=.5,wet=.55,breath=.65,air=7500,q=360)), ('f1','F',dict(size=1.0,pit=.86,str=1.05,growl=.4,wet=.45,breath=.55,air=10000,q=1100)),
 ('f2','F',dict(size=1.1,pit=1.0,str=1.,growl=.6,wet=.3,breath=.7,air=11500,q=1500)), ('f3','F',dict(size=.92,pit=.72,str=1.15,growl=.7,wet=.6,breath=.4,air=8000,q=700)),
 ('brute','M',dict(size=.7,pit=.55,str=1.15,growl=.85,wet=.6,breath=.5,air=5200,q=240,qg=6)), ('screamer','F',dict(size=1.14,pit=1.08,str=1.1,growl=.55,wet=.15,breath=.8,air=14000,q=2300,qg=6))]
N={'idle':4,'aggro':3,'attack':4,'hurt':4,'death':3,'scream':2}; MX={'idle':2.6,'aggro':2.2,'attack':1.,'hurt':.8,'death':2.6,'scream':3.}
def one(vi):
    name,sex,p=V[vi]; o={}; r=np.random.default_rng(100+vi)
    for c,n in N.items():
        pool=S[c+sex]; n+=(name=='screamer' and c=='scream')*2; st=vi if sex=='M' else vi*2; ks=[(st*n+j*(1 if len(pool)<8 else 3)+j)%len(pool) for j in range(n)]
        ks=list(dict.fromkeys(ks)); q=0
        while len(ks)<min(n,len(pool)):
            if q not in ks: ks.append(q)
            q+=1
        o[c]=[]
        for j,k in enumerate(ks):
            i,a,b=pool[k]; y=voice(cut(i,a,min(b,a+MX[c]*p['pit']**.5+.2)),dict(p,seed=vi*1000+j*10+len(c))); o[c].append(y)
    return name,o,sorted(__import__('dsp').USED)
if __name__=='__main__':
    B=Bank('zombies'); import dsp
    with ProcessPoolExecutor(3) as ex:
        for name,o,u in ex.map(one,range(len(V))):
            dsp.USED|=set(u)
            for c,y in o.items(): B.add(f'z_{name}_{c}',y,win=.2,kbps=64)
    n=int(1.0*SR)
    x=hp(load(155973),200); B.add('z_bite',[attack(e,-16) for e in best(events(155973,th=-16,gap=.3,mx=1.1),7,.1)],win=.1,kbps=72)
    B.close()
