"""Contact sheet: waveform(dB env)+log spectrogram for many files, so sounds can be picked/validated by eye.
 sheet.py out.png cols maxsec id|path ..."""
import sys,json,os; sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt, numpy as np
from dsp import *
def draw(ax1,ax2,x,title,seg=True):
    if x.ndim==2: x=x.mean(1)
    n=1024; 
    if len(x)<n*2: x=np.pad(x,(0,n*2-len(x)))
    ix=np.linspace(0,len(x)-n,min(500,(len(x)-n)//32+2)).astype(int)[:,None]+np.arange(n); S=(np.abs(np.fft.rfft(x[ix]*np.hanning(n),axis=1))**2/n).T; f=np.fft.rfftfreq(n,1/SR)
    S=10*np.log10(S+1e-14); fb=np.geomspace(40,20000,90); I=np.stack([np.interp(fb,f,S[:,i]) for i in range(S.shape[1])],1); m=I.max()
    ax2.imshow(I,origin='lower',aspect='auto',extent=[0,len(x)/SR,0,90],vmin=m-75,vmax=m,cmap='magma'); ax2.set_yticks([np.interp(v,fb,np.arange(90)) for v in (100,1000,10000)],['100','1k','10k'],fontsize=5)
    k=max(1,len(x)//900); e=np.abs(x[:len(x)//k*k]).reshape(-1,k).max(1); ax1.plot(np.arange(len(e))*k/SR,todb(e),lw=.5,color='k'); ax1.set_ylim(-60,2); ax1.set_xlim(0,len(x)/SR); ax1.tick_params(labelsize=5,pad=1); ax1.set_yticks([-40,-20,0]); ax1.set_title(title,fontsize=6,pad=2); ax2.tick_params(labelsize=5,pad=1); ax2.set_xlim(0,len(x)/SR)
    if seg:
        for a,b in segs(x): ax1.axvspan(a/SR,b/SR,color='tab:orange',alpha=.2,lw=0)
def sheet(out,items,cols=4,seg=True):
    r=-(-len(items)//cols); fig,ax=plt.subplots(r*2,cols,figsize=(4*cols,1.75*r),gridspec_kw=dict(hspace=.55,wspace=.12),squeeze=False,dpi=95)
    for i,(t,x) in enumerate(items): draw(ax[i//cols*2][i%cols],ax[i//cols*2+1][i%cols],x,t,seg)
    for i in range(len(items),r*cols): ax[i//cols*2][i%cols].axis('off');ax[i//cols*2+1][i%cols].axis('off')
    fig.subplots_adjust(.03,.02,.995,.97); fig.savefig(out); plt.close(fig)
if __name__=='__main__':
    out,cols,mx=sys.argv[1],int(sys.argv[2]),float(sys.argv[3]); it=[]
    for i in sys.argv[4:]:
        x=load(i); m=json.load(open(f'{RAW}/{i}.json')) if os.path.exists(f'{RAW}/{i}.json') else {'title':os.path.basename(i)}
        L=len(x)/SR; it.append((f"{i} {m['title'][:38]} {L:.1f}s pk{todb(np.abs(x).max()):.0f} f0={f0(x[:int(mx*SR)]):.0f}",x[:int(mx*SR)]))
    sheet(out,it,cols)
