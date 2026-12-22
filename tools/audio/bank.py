"""Bank builder: collects round-robin groups, level-matches variants, writes wavs + bank json (consumed by pak.py)."""
import sys,os; sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
for k in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','VECLIB_MAXIMUM_THREADS'): os.environ.setdefault(k,'1')
from dsp import *
import dsp
def events(i,th=-22,gap=.18,mx=1.0,pre=.002,post=.06,rel=.02,src=None,lo=0,hi=1e9):
    """onset-aligned one-shots from a take"""
    x=load(i) if src is None else src; o=[]; S=segs(x,th,gap,.008,pre,0,rel); e=env(x,.001,.02)
    for j,(a,b) in enumerate(S):
        if not lo<=a/SR<=hi: continue
        lim=min(len(x),a+int(mx*SR),S[j+1][0]-int(.004*SR) if j+1<len(S) else len(x)); pk=e[a:b].max() if b>a else 0; q=np.flatnonzero(e[b:lim]<pk*db(-42)) # let it ring out: until -42 dB, the next event, or mx
        c=b+q[0] if len(q) else max(b,lim); s=x[a:min(c,lim)]; o.append(fade(s,.0005,min(.08,len(s)/SR/3)))
    return [k for k in o if len(k)>.02*SR]
def die(x,tau,hold=.02): t=np.arange(len(x))/SR; return x*np.exp(-np.maximum(0,t-hold)/tau)
def head(x,th=-24,pre=.004): """trim leading silence of voices"""; e=env(x,.001,.02); return fade(x[max(0,int(np.argmax(e>e.max()*db(th)))-int(pre*SR)):],.003,.05)
def best(ev,n,win=.1):
    """n events closest to the upper-median loudness (rejects quiet takes and outliers)"""
    if len(ev)<=n: return ev
    l=np.array([loud(e,win) for e in ev]); t=np.quantile(l,.7); k=np.sort(np.argsort(np.abs(l-t))[:n]); return [ev[j] for j in k]
def attack(x,th=-10,pre=.0003):
    """trim so the sound starts pre s before its first strong sample"""
    a=np.abs(x if x.ndim==1 else x.max(1)); i=max(0,int(np.argmax(a>a.max()*db(th)))-int(pre*SR)); return fade(x[i:],.0002,.01)
class Bank:
    def __init__(s,name): s.name=name; s.g={}; s.d=f'{OUT}/{name}'; os.makedirs(s.d,exist_ok=True); [os.remove(f'{s.d}/{f}') for f in os.listdir(s.d)]; s.arr={}
    def add(s,key,items,kbps=80,win=.1,pk=-1.,codec='opus',loop=None,match=True):
        items=[np.asarray(x,float) for x in items]; assert items,key
        for x in items: assert np.isfinite(x).all() and np.abs(x).max()>1e-6,key
        items=[hp(x,24,1) if not loop else x for x in items]
        cap=[pk-todb(np.abs(x).max()) for x in items]; l=[loud(x,win) for x in items]
        if match: t=min(a+c for a,c in zip(l,cap)); lo=np.median([a+c for a,c in zip(l,cap)]); t=max(t,lo-6); gs=[min(t-a,c) for a,c in zip(l,cap)]
        else: gs=cap
        fs=[]
        for k,(x,g) in enumerate(zip(items,gs)):
            y=x*db(g); f=f'{key}_{k}.wav'
            if loop: n=int(.1*SR); y=np.concatenate([y[-n:],y,y[:n]])   # circular pre/post-roll: codec delay can never click
            wav(f'{s.d}/{f}',y); fs.append(f)
        s.g[key]=dict(files=fs,lu=round(float(np.mean([a+g for a,g in zip(l,gs)])),2),kbps=kbps,codec=codec,ch=2 if items[0].ndim==2 else 1,dur=[round(len(x)/SR,3) for x in items],**({'loop':1} if loop else {})); s.arr[key]=items
    def close(s):
        json.dump(dict(groups=s.g,sources=sorted(dsp.USED)),open(f'{s.d}/bank.json','w'),indent=0); n=sum(len(v['files']) for v in s.g.values()); print(f'bank {s.name}: {len(s.g)} groups, {n} files, {sum(sum(v["dur"]) for v in s.g.values()):.0f}s')
