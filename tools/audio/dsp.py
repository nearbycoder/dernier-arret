"""Shared DSP helpers for the offline audio pipeline (48 kHz float64; mono = (n,), stereo = (n,2))."""
import numpy as np, subprocess, os, json
from scipy import signal as sg
SR=48000
R=os.path.abspath(os.path.join(os.path.dirname(__file__),'../..')); RAW=R+'/work/audio/raw'; OUT=R+'/work/audio/out'; FF=R+'/tools/ffmpeg'
USED=set()
_C={}
def load(i,mono=True,sr=SR):
    k=(str(i),mono,sr)
    if str(i).isdigit(): USED.add(str(i))
    if k in _C: return _C[k].copy()
    if len(_C)>24: _C.clear()
    _C[k]=_load(i,mono,sr); return _C[k].copy()
def _load(i,mono,sr):
    c=f'{R}/work/audio/cache/{i}_{int(mono)}.npy' if os.path.exists(f'{RAW}/{i}.ogg') and sr==SR else None
    if c and os.path.exists(c): return np.load(c).astype(np.float64)
    a=_dec(i,mono,sr)
    if c: np.save(c,a.astype(np.float32))
    return a
def _dec(i,mono,sr):
    p=f'{RAW}/{i}.ogg' if os.path.exists(f'{RAW}/{i}.ogg') else str(i)
    if str(i).endswith('.wav'):
        from scipy.io import wavfile; a=wavfile.read(p)[1].astype(np.float64); return a.mean(1) if mono and a.ndim==2 else a
    ch=1 if mono else 2
    b=subprocess.run([FF,'-v','error','-i',p,'-f','f32le','-ac',str(ch),'-ar',str(sr),'-'],capture_output=True,check=True).stdout
    a=np.frombuffer(b,np.float32).astype(np.float64)
    return a if mono else a.reshape(-1,2)
db=lambda x:10**(x/20)
todb=lambda x:20*np.log10(np.maximum(np.abs(x),1e-9))
def filt(x,kind,f,order=2):
    sos=sg.butter(order,np.minimum(np.array(f,float),SR*.49),kind,fs=SR,output='sos'); return sg.sosfilt(sos,x,axis=0)
hp=lambda x,f,o=2:filt(x,'high',f,o)
lp=lambda x,f,o=2:filt(x,'low',f,o)
bp=lambda x,a,b,o=2:filt(x,'band',[a,b],o)
def _bq(b0,b1,b2,a0,a1,a2,x): return sg.lfilter([b0/a0,b1/a0,b2/a0],[1,a1/a0,a2/a0],x,axis=0)
def peak(x,f,g,q=1.):
    A=10**(g/40);w=2*np.pi*f/SR;al=np.sin(w)/(2*q);c=np.cos(w); return _bq(1+al*A,-2*c,1-al*A,1+al/A,-2*c,1-al/A,x)
def shelf(x,f,g,high=False):
    A=10**(g/40);w=2*np.pi*f/SR;c=np.cos(w);al=np.sin(w)/2*np.sqrt(2);s=2*np.sqrt(A)*al
    if high: return _bq(A*((A+1)+(A-1)*c+s),-2*A*((A-1)+(A+1)*c),A*((A+1)+(A-1)*c-s),(A+1)-(A-1)*c+s,2*((A-1)-(A+1)*c),(A+1)-(A-1)*c-s,x)
    return _bq(A*((A+1)-(A-1)*c+s),2*A*((A-1)-(A+1)*c),A*((A+1)-(A-1)*c-s),(A+1)+(A-1)*c+s,-2*((A-1)+(A+1)*c),(A+1)+(A-1)*c-s,x)
from numba import njit
@njit(cache=True)
def _env(p,ka,kr):
    o=np.zeros(len(p));v=0.
    for i in range(len(p)): k=ka if p[i]>v else kr; v=p[i]+(v-p[i])*k; o[i]=v
    return o
def env(x,atk=.001,rel=.05):
    """peak follower"""
    a=np.abs(x if x.ndim==1 else x.max(1)); n=max(1,int(SR*.0005)); m=len(a)//n+1
    p=np.zeros(m*n);p[:len(a)]=a;p=p.reshape(m,n).max(1);o=_env(p,np.exp(-n/SR/atk),np.exp(-n/SR/rel))
    return np.interp(np.arange(len(a)),np.arange(m)*n,o)
def comp(x,th=-20,ratio=4,atk=.003,rel=.1,make=0):
    g=np.minimum(0,(th-todb(env(x,atk,rel)))*(1-1/ratio)); g=db(g+make); return x*(g if x.ndim==1 else g[:,None])
def sat(x,d=1.): return np.tanh(x*d)/np.tanh(d)
def fade(x,i=.002,o=.01):
    x=x.copy();a=min(int(i*SR),len(x)//2);b=min(int(o*SR),len(x)//2)
    w=lambda n:np.sin(np.linspace(0,np.pi/2,n))**2
    if a: x[:a]*=w(a) if x.ndim==1 else w(a)[:,None]
    if b: x[-b:]*=w(b)[::-1] if x.ndim==1 else w(b)[::-1][:,None]
    return x
def resamp(x,r):
    """play at speed r (r>1 = higher, shorter)"""
    if abs(r-1)<1e-4: return x
    from fractions import Fraction
    f=Fraction(1/r).limit_denominator(400); return sg.resample_poly(x,f.numerator,f.denominator,axis=0)
def varispeed(x,rate):
    """rate: array of instantaneous speed, one per OUTPUT sample"""
    pos=np.cumsum(rate)-rate[0]; pos=pos[pos<len(x)-2]
    f=lambda c:np.interp(pos,np.arange(len(c)),c)
    return f(x) if x.ndim==1 else np.stack([f(x[:,0]),f(x[:,1])],1)
def stretch(x,k,n=2048):
    """phase-vocoder time stretch (k>1 longer), mono, with transient phase reset"""
    if abs(k-1)<1e-3: return x
    h=n//4; w=np.hanning(n+1)[:-1]; x=np.concatenate([np.zeros(n),x,np.zeros(2*n)])
    m=int((len(x)-2*n)*k/h); om=2*np.pi*np.arange(n//2+1)*h/n; y=np.zeros(m*h+2*n); ph=None; pe=0
    for i in range(m):
        p=int(i*h/k); A=np.fft.rfft(x[p:p+n]*w); B=np.fft.rfft(x[p+h:p+h+n]*w); d=np.angle(B)-np.angle(A)-om; d-=2*np.pi*np.round(d/2/np.pi); e=np.sum(np.abs(A))
        if ph is None or e>2.2*pe: ph=np.angle(A)
        y[i*h:i*h+n]+=np.fft.irfft(np.abs(A)*np.exp(1j*ph))*w; ph=ph+om+d; pe=e
    y=y/1.5; return y[int(n*k):int(n*k)+int((len(x)-3*n)*k)]
def formant(x,a,n=1024,lift=40):
    """shift spectral envelope by factor a (>1 = smaller head) without moving pitch"""
    if abs(a-1)<1e-3: return x
    h=n//4;w=np.hanning(n+1)[:-1]; L=len(x); x=np.concatenate([np.zeros(n),x,np.zeros(n)]); m=(len(x)-n)//h; idx=np.arange(m)[:,None]*h+np.arange(n)
    S=np.fft.rfft(x[idx]*w,axis=1); c=np.fft.irfft(np.log(np.abs(S)+1e-7),axis=1); c[:,lift:-lift+1]=0; E=np.fft.rfft(c,axis=1).real
    f=np.arange(n//2+1); g=np.stack([np.interp(f/a,f,e) for e in E])-E; S*=np.exp(np.clip(g,-5,5)); fr=np.fft.irfft(S,axis=1)*w; y=np.zeros(len(x)+n)
    for i in range(m): y[i*h:i*h+n]+=fr[i]
    return y[n:n+L]/1.5
def pitch(x,r,n=2048): return resamp(stretch(x,r,n),r)
def conv(x,ir):
    if x.ndim==1 and ir.ndim==2: x=np.stack([x,x],1)
    return sg.fftconvolve(x,ir,axes=0) if x.ndim==ir.ndim else sg.fftconvolve(x,ir[:,None],axes=0)
def mix(*parts,n=None):
    """parts: (signal, gain_db, offset_s)"""
    st=any(p[0].ndim==2 for p in parts); L=n or max(len(p[0])+int(p[2]*SR) for p in parts); o=np.zeros((L,2) if st else L)
    for s,g,t in parts:
        if st and s.ndim==1: s=np.stack([s,s],1)
        i=int(t*SR); e=min(L,i+len(s)); o[i:e]+=s[:e-i]*db(g)
    return o
# K weighting (BS.1770) at 48k
def kw(x):
    x=sg.lfilter([1.53512485958697,-2.69169618940638,1.19839281085285],[1,-1.69065929318241,0.73248077421585],x,axis=0)
    return sg.lfilter([1,-2,1],[1,-1.99004745483398,0.99007225036621],x,axis=0)
def loud(x,win=.4):
    """max K-weighted loudness over `win` s (LUFS-like); .4 = momentary max"""
    y=kw(x)**2; y=y if y.ndim==1 else y.sum(1); n=int(win*SR); c=np.cumsum(np.concatenate([np.zeros(n),y,np.zeros(1)])); return -0.691+10*np.log10(max((c[n:]-c[:-n]).max()/n,1e-12))
def lufs(x):
    """integrated, gated"""
    y=kw(x)**2; y=y if y.ndim==1 else y.sum(1); n=int(.4*SR);h=n//4; c=np.cumsum(np.r_[0,y]); m=(c[n::h]-c[:-n:h][:len(c[n::h])])/n; l=-0.691+10*np.log10(m+1e-12); g=m[l>-70]
    if not len(g): return -99
    r=-0.691+10*np.log10(g.mean())-10; g=g[-0.691+10*np.log10(g)>r]; return -0.691+10*np.log10(g.mean())
def norm(x,target,win=.1,pk=-1.):
    g=min(target-loud(x,win),pk-todb(np.abs(x).max())); return x*db(g)
def segs(x,th=-38,gap=.12,minlen=.04,pre=.01,post=.08,rel=.03):
    """active segments (start,end in samples), threshold relative to file peak"""
    e=env(x,.001,rel); a=e>e.max()*db(th); d=np.flatnonzero(np.diff(np.r_[0,a.astype(int),0])); s=[list(p) for p in d.reshape(-1,2)]; o=[]
    for p in s:
        if o and p[0]-o[-1][1]<gap*SR: o[-1][1]=p[1]
        else: o.append(p)
    return [(max(0,int(a-pre*SR)),min(len(x),int(b+post*SR))) for a,b in o if b-a>minlen*SR]
def onsets(x,th=-14,gap=.25):
    """sharp onsets: sample idx of attack"""
    e=np.abs(x); n=48; m=len(e)//n; p=e[:m*n].reshape(m,n).max(1); t=p.max()*db(th); o=[];last=-1e9
    for i in np.flatnonzero(p>t):
        if (i-last)*n>gap*SR: o.append(i*n)
        last=i
    return o
def loopify(x,xf=1.0):
    """crossfade tail into head -> seamless loop"""
    n=int(xf*SR); w=np.sin(np.linspace(0,np.pi/2,n)); w=w if x.ndim==1 else w[:,None]; y=x[:-n].copy(); y[:n]=x[:n]*w+x[-n:]*w[::-1]; return y
def f0(x,lo=50,hi=700):
    x=x-x.mean(); n=2048; best=[]; pk=np.abs(x).max()
    for i in range(0,len(x)-n,max(n//2,(len(x)-n)//150+1)):
        s=x[i:i+n]*np.hanning(n); 
        if np.sqrt((s**2).mean())<.02*pk: continue
        r=np.fft.irfft(np.abs(np.fft.rfft(s,2*n))**2)[:n]; a,b=int(SR/hi),int(SR/lo); k=a+np.argmax(r[a:b]); 
        if r[k]>.35*r[0]: best.append(SR/k)
    return float(np.median(best)) if best else 0.
rng=np.random.default_rng(7)
noise=lambda n:rng.standard_normal(n)
def pink(n):
    f=np.fft.rfft(noise(n)); k=np.arange(len(f));k[0]=1; y=np.fft.irfft(f/np.sqrt(k),n); return y/y.std()
def brown(n):
    f=np.fft.rfft(noise(n)); k=np.arange(len(f)).astype(float);k[:4]=4; y=np.fft.irfft(f/k,n); return y/y.std()
def smooth_rand(n,hz,seed=None):
    """band-limited random curve in ~[-1,1] with ~hz changes per second"""
    r=np.random.default_rng(seed) if seed is not None else rng; m=int(n/SR*hz)+4; from scipy.interpolate import CubicSpline
    return np.clip(CubicSpline(np.arange(m),r.uniform(-1,1,m))(np.arange(n)/SR*hz),-1.2,1.2)
def wav(p,x):
    from scipy.io import wavfile; os.makedirs(os.path.dirname(p),exist_ok=True); wavfile.write(p,SR,np.clip(x,-1,1).astype(np.float32))
