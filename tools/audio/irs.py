"""Geometric-acoustics impulse responses for CROIX-NOIRE, traced in the real blueprint cross-sections (docs/CONTRACT.md).
Each zone = 2-D polygon (x,y) extruded along z + end walls with openings. Path tracing, 7 octave bands, per-material absorption + scattering, air absorption,
next-event estimation for diffuse reflections, receiver sphere for specular, specular orders 1-4 merged per wall sequence into single clean taps (= image sources).
Binaural-ish receiver: +-9 cm ears with frequency dependent head shadow. Amplitude reference: direct sound at 1 m = 1.0 (direct itself is NOT included).
"""
import sys,os; sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import numpy as np, json
from numba import njit, prange
from dsp import *
C=343.; BANDS=np.array([125,250,500,1000,2000,4000,8000.]); AIR=np.array([.0004,.001,.0024,.0042,.009,.026,.085]) # dB/m, 12C 85%RH
M={ # absorption per band, scattering
 'tile':([.034,.026,.02,.021,.026,.034,.05],.12), 'arch':([.2,.19,.18,.18,.18,.19,.2],.35), 'concrete':([.02,.025,.03,.035,.045,.065,.09],.25), 'track':([.14,.17,.21,.25,.28,.33,.4],.7),
 'water':([.01,.01,.012,.015,.02,.025,.03],.1), 'brick':([.03,.03,.035,.045,.06,.075,.1],.35), 'litter':([.05,.07,.1,.13,.15,.18,.22],.5),
 'panel':([.22,.14,.09,.08,.09,.1,.12],.3), 'seats':([.25,.35,.45,.5,.5,.5,.5],.7), 'rubble':([.12,.15,.2,.24,.3,.36,.42],.85), 'open':([.97]*7,.5), 'half':([.5]*7,.4)}
def ell(n=22): t=np.linspace(0,np.pi,n+1); return [(7.5*np.cos(a),5.3*np.sin(a)) for a in t]  # right to left over the crown
def hall():
    p=[(-7.5,0),(-3.4,0),(-3.4,-1.15),(3.4,-1.15),(3.4,0)]+ell(); return p,['litter','concrete','track','concrete','litter']+['tile']*22
def poly_box(w,h,y=0): return [(-w/2,y),(w/2,y),(w/2,y+h),(-w/2,y+h)]
def zones():
    hp_,hm=hall()
    bore=[(-3.4,0),(3.4,0),(3.5,2.2)]+[(3.5*np.cos(a),2.2+2.8*np.sin(a)) for a in np.linspace(0,np.pi,11)[1:]]
    return {# poly, mats, z0,z1, endmat0,endmat1, src, rx, hole(x0,x1,ymin,z0,z1), rubble z-range
     'hall':(hp_,hm,-38,38,'half','half',(-4.2,1.5,5.),(-5.4,1.65,7.4),(-2.5,3,4.6,-31,-25),(-34,-22)),
     'collapse':(hp_,['rubble','rubble','rubble','rubble','rubble']+['brick']*22,-38,-10,'half','open',(-2.,1.9,-26),(-4,1.8,-23.6),(-2.5,3,4.6,-31,-25),(-38,-18)),
     'tunnel':(bore,['track','brick']+['concrete']*10+['brick'],-78,-38,'half','half',(.8,2.7,-48.),(-1,2.7,-45.5),None,None),
     'corridor':(poly_box(3,2.7),['litter','arch','tile','tile'],-15.5,13.5,'tile','tile',(.4,1.5,2.),(-.5,1.65,4.4),None,None),
     'train':(poly_box(2.4,2.3),['seats','panel','panel','panel'],4,19,'half','half',(.3,1.5,10),(-.3,1.65,12.2),None,None)}
@njit(cache=True)
def hit2(P,Q,ox,oy,dx,dy):
    tb=1e9;ib=-1
    for i in range(len(P)):
        ex=Q[i,0]-P[i,0];ey=Q[i,1]-P[i,1];den=dx*ey-dy*ex
        if abs(den)<1e-12: continue
        rx=P[i,0]-ox;ry=P[i,1]-oy;t=(rx*ey-ry*ex)/den;u=(rx*dy-ry*dx)/den
        if t>1e-6 and t<tb and u>=0 and u<=1: tb=t;ib=i
    return tb,ib
@njit(parallel=True,cache=True)
def trace(P,Q,ab,sc,z0,z1,src,rx,hole,rub,air,shade,N,T,seed,nth=8,SPEC=6000):
    nb=ab.shape[1];h=np.zeros((nth,2,nb,T));sp=np.zeros((nth,SPEC,5+nb));ns=np.zeros(nth,np.int64);R=.45;sr=48000.;c=343.;ne=len(P)
    for th in prange(nth):
        np.random.seed(seed+th*977)
        for r in range(N//nth):
            uz=2*np.random.random()-1;ph=2*np.pi*np.random.random();s=np.sqrt(1-uz*uz);d0=s*np.cos(ph);d1=s*np.sin(ph);d2=uz
            x,y,z=src[0],src[1],src[2];e=np.full(nb,4*np.pi/N);L=0.;last_spec=False;order=0;hsh=0;pure=True
            for b in range(400):
                t2,i=hit2(P,Q,x,y,d0,d1);tz=1e9
                if d2>1e-9: tz=(z1-z)/d2
                elif d2<-1e-9: tz=(z0-z)/d2
                end=tz<t2;t=tz if end else t2
                if t>1e8: break
                if last_spec: # receiver sphere
                    wx=rx[0]-x;wy=rx[1]-y;wz=rx[2]-z;tc=wx*d0+wy*d1+wz*d2
                    if tc>0 and tc<t+R:
                        q=wx*wx+wy*wy+wz*wz-tc*tc
                        if q<R*R:
                            D=L+tc;k=int(D/c*sr)
                            if pure and order<=4 and ns[th]<SPEC:
                                j=ns[th];ns[th]+=1;sp[th,j,0]=hsh;sp[th,j,1]=D/c*sr;sp[th,j,2]=-d0;sp[th,j,3]=-d1;sp[th,j,4]=-d2
                                for a in range(nb): sp[th,j,5+a]=e[a]/(np.pi*R*R)*10**(-air[a]*D/10)
                            elif k<T-40:
                                sg_=1. if np.random.random()<.5 else -1.
                                for ear in range(2):
                                    pan=(-d0 if ear else d0);kk=k+int(round(-pan*12));
                                    for a in range(nb): h[th,ear,a,max(0,kk)]+=sg_*np.sqrt(e[a]/(np.pi*R*R)*10**(-air[a]*D/10))*(1-shade[a]*(.5-.5*pan))
                x+=d0*t;y+=d1*t;z+=d2*t;L+=t
                if L/c*sr>T: break
                if end: nx=0.;ny=0.;nz=-1. if d2>0 else 1.;m=ne+(1 if d2>0 else 0)
                else:
                    ex=Q[i,0]-P[i,0];ey=Q[i,1]-P[i,1];l=np.sqrt(ex*ex+ey*ey);nx=-ey/l;ny=ex/l;nz=0.;m=i
                    if nx*d0+ny*d1>0: nx=-nx;ny=-ny
                    if hole[0]<hole[1] and y>hole[2] and x>hole[0] and x<hole[1] and z>hole[3] and z<hole[4]: break
                    if rub[0]<rub[1] and z>rub[0] and z<rub[1] and y<.3: m=ne+2
                x+=nx*1e-5;y+=ny*1e-5;z+=nz*1e-5
                for a in range(nb): e[a]*=1-ab[m,a]
                if e[2]<4*np.pi/N*1e-7: break
                s_=sc[m];vx=rx[0]-x;vy=rx[1]-y;vz=rx[2]-z;dd=np.sqrt(vx*vx+vy*vy+vz*vz);cs=(vx*nx+vy*ny+vz*nz)/dd
                if cs>0 and dd>.5:
                    tv,_=hit2(P,Q,x,y,vx,vy)
                    if tv>=.9999:
                        D=L+dd;k=int(D/c*sr)
                        if k<T-40:
                            sg_=1. if np.random.random()<.5 else -1.
                            for ear in range(2):
                                pan=(vx/dd if not ear else -vx/dd);pan=-pan;pan=-pan  # listener faces -z: right = +x
                                pan=(-vx/dd if ear else vx/dd);kk=k+int(round(-pan*12))
                                for a in range(nb): h[th,ear,a,max(0,kk)]+=sg_*np.sqrt(e[a]*s_*cs/(np.pi*dd*dd)*10**(-air[a]*D/10))*(1-shade[a]*(.5-.5*pan))
                if np.random.random()<s_:
                    pure=False;last_spec=False;uz=np.sqrt(np.random.random());ph=2*np.pi*np.random.random();s=np.sqrt(1-uz*uz)
                    if abs(nz)<.9: tx=ny;ty=-nx;tzz=0.
                    else: tx=1.;ty=0.;tzz=0.
                    bx=ny*tzz-nz*ty;by=nz*tx-nx*tzz;bz=nx*ty-ny*tx
                    d0=nx*uz+(tx*np.cos(ph)+bx*np.sin(ph))*s;d1=ny*uz+(ty*np.cos(ph)+by*np.sin(ph))*s;d2=nz*uz+(tzz*np.cos(ph)+bz*np.sin(ph))*s
                else:
                    q=2*(d0*nx+d1*ny+d2*nz);d0-=q*nx;d1-=q*ny;d2-=q*nz;last_spec=True;order+=1;hsh=(hsh*67+m+1)%1000003
    return h,sp,ns
def bandsplit(h,n):
    f=np.fft.rfftfreq(n,1/SR);lf=np.log2(np.maximum(f,1)/125.);out=0
    for b in range(7):
        w=np.clip(1-np.abs(lf-b),0,1)
        if b==0: w[lf<0]=1
        if b==6: w[lf>6]=1
        out=out+np.fft.rfft(h[b],n)*np.sin(w*np.pi/2)
    return np.fft.irfft(out,n)
def t60(x,lo=-5,hi=-35):
    e=np.cumsum(x[::-1]**2)[::-1];e=10*np.log10(e/e[0]+1e-12);a=np.argmax(e<lo);b=np.argmax(e<hi); return 60/((e[a]-e[b])/((b-a)/SR)) if b>a else 0
def despike(y,t0=.06):
    """late field only: a lone surviving ray is sampling noise, not an echo. Hold samples to 4 sigma of the local level"""
    from scipy.ndimage import median_filter,uniform_filter1d
    a=np.abs(y).max(1);q=a[::16];s=uniform_filter1d(median_filter(q,151,mode='nearest'),151,mode='nearest')*1.6
    # sparse tails: never let the reference fall faster than the fitted decay of the body
    lim=4*np.interp(np.arange(len(a)),np.arange(len(q))*16,s);k=int(t0*SR);lim[:k]=np.inf;g=np.minimum(1,lim/np.maximum(a,1e-12))
    return y*g[:,None]
def report(name,y,taps):
    return dict(name=name,seconds=round(len(y)/SR,2),taps=taps,energy_db=round(10*np.log10((y**2).sum()/2),1),t60={int(BANDS[b]):round(t60(bp(y[:,0],BANDS[b]/1.4,min(BANDS[b]*1.4,20000))),2) for b in range(7)},t60_all=round(t60(y[:,0]),2),first_ms=round(1e3*np.argmax(np.abs(y[:,0])>np.abs(y).max()*.1)/SR,1),
      iacc=round(float(np.corrcoef(y[2400:,0],y[2400:,1])[0,1]),2))
def make(name,N=80000):
    p,mats,z0,z1,m0,m1,src,rx,hole,rub=zones()[name]; P=np.array(p,float);Q=np.roll(P,-1,0); ml=list(mats)+[m0,m1,'rubble']
    ab=np.array([M[m][0] for m in ml]);sc=np.array([M[m][1] for m in ml]);T=int(SR*{'hall':4.2,'collapse':2.6,'tunnel':4.2,'corridor':2.6,'train':.9}[name])
    shade=np.array([.05,.12,.25,.4,.55,.68,.78])
    h,sp,ns=trace(P,Q,ab,sc,float(z0),float(z1),np.array(src),np.array(rx),np.array(hole if hole else (1,0,0,0,0),float),np.array(rub if rub else (1,0),float),AIR,shade,N,T,11)
    h=h.sum(0);S=np.concatenate([sp[i,:ns[i]] for i in range(len(ns))]); taps=0
    for hs in np.unique(S[:,0]):
        g=S[S[:,0]==hs]
        if len(g)<3: continue
        t=np.average(g[:,1],weights=g[:,7]);E=g[:,5:].sum(0);d=g[:,2:5].mean(0);taps+=1
        for ear in range(2):
            pan=d[0]*(-1 if ear==0 else 1); pan=-pan if False else pan
            k=int(round(t-pan*12)); 
            if 0<=k<T: h[ear,:,k]+=np.sqrt(E)*(1-shade*(.5-.5*pan))
    y=np.stack([bandsplit(h[e],T+4096)[:T] for e in (0,1)],1); y=despike(hp(y,45,2))
    e=np.cumsum((y**2).sum(1)[::-1])[::-1];end=min(T,int(np.argmax(e<e[0]*10**-6.2)) or T); y=fade(y[:end],0,.08)
    info=report(name,y,taps)
    return y,info
if __name__=='__main__':
    os.makedirs(OUT+'/ir',exist_ok=True);I={}
    from concurrent.futures import ThreadPoolExecutor
    for n,(y,i) in ((n,make(n)) for n in ('hall','tunnel','corridor','train','collapse')):
        pass;print(i);I[n]=i;wav(f'{OUT}/ir/{n}.wav',y*.5)   # stored at -6 dB, engine compensates
    json.dump(I,open(OUT+'/ir/info.json','w'))
    if '--plot' in sys.argv:
        import matplotlib;matplotlib.use('Agg');import matplotlib.pyplot as plt
        fig,ax=plt.subplots(3,5,figsize=(20,9),dpi=80)
        for k,n in enumerate(I):
            y=load(f'{OUT}/ir/{n}.wav',mono=False);t=np.arange(len(y))/SR
            ax[0][k].plot(t[:4800]*1e3,y[:4800,0],lw=.5);ax[0][k].plot(t[:4800]*1e3,y[:4800,1]-.0,lw=.5,alpha=.6);ax[0][k].set_title(f"{n}: early 100 ms, {I[n]['taps']} specular taps",fontsize=9)
            for b in (125,500,2000,8000):
                z=bp(y[:,0],b/1.4,b*1.4);e=np.cumsum(z[::-1]**2)[::-1];ax[1][k].plot(t,10*np.log10(e/e[0]+1e-9),lw=1,label=f'{b} Hz T60 {I[n]["t60"][b]}s')
            ax[1][k].set_ylim(-65,0);ax[1][k].legend(fontsize=7);ax[1][k].set_title('energy decay (Schroeder)',fontsize=9)
            f,tt,S=sg.spectrogram(y[:,0],SR,nperseg=1024,noverlap=768);ax[2][k].pcolormesh(tt,f[1:],10*np.log10(S[1:]+1e-14),vmin=10*np.log10(S.max())-80,cmap='magma',shading='auto');ax[2][k].set_yscale('log');ax[2][k].set_ylim(60,20000)
        fig.tight_layout();fig.savefig(R+'/work/shots/audio_ir.png')
