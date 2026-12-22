"""Evidence: gunshot transients (rise time), envelopes against raw range recordings, spectra, tails."""
from bank import *
import matplotlib;matplotlib.use('Agg');import matplotlib.pyplot as plt
g=OUT+'/guns/'; W=['pistol','smg','rifle','shotgun']; REF={'pistol':(377786,97.),'smg':(676588,1.42),'rifle':(402791,12.24),'shotgun':(619041,.8)}
fig,ax=plt.subplots(4,5,figsize=(21,11),dpi=75)
def edb(x,ms=2): n=int(ms*SR/1e3);m=len(x)//n;return 10*np.log10((x[:m*n].reshape(m,n)**2).mean(1)+1e-9)
for r,w in enumerate(W):
    xs=[load(f'{g}shot_{w}_{k}.wav') for k in range(6)]; rise=[]
    for x in xs: a=np.abs(x);p=np.argmax(a>a.max()*.9);q=np.argmax(a>a.max()*.1);rise.append((p-q)/SR*1e3)
    for x in xs[:3]: ax[r][0].plot(np.arange(480)/48,x[:480],lw=.7)
    ax[r][0].set_title(f'{w}: first 10 ms; rise 10-90% {np.min(rise):.2f}..{np.max(rise):.2f} ms',fontsize=8)
    i,t=REF[w]; X=load(i); s=X[int((t-.25)*SR):int((t+.3)*SR)]; k=int(np.argmax(np.abs(s)>np.abs(s).max()*.35)); ref=X[int((t-.25)*SR)+k-10:][:int(.7*SR)]
    for x in xs[:3]: e=edb(x);ax[r][1].plot(np.arange(len(e))*2,e-e.max(),lw=.8)
    e=edb(ref);ax[r][1].plot(np.arange(len(e))*2,e-e.max(),'k--',lw=1,label=f'reference {i} (raw)');ax[r][1].set_ylim(-70,2);ax[r][1].legend(fontsize=7);ax[r][1].set_title('2 ms envelope dB vs reference',fontsize=8)
    for y,c,l in ((xs[0],'C0','game'),(xs[1],'C1','game'),(ref,'k','reference')):
        n=16384;z=np.pad(y,(0,max(0,n-len(y))))[:n];P=np.abs(np.fft.rfft(z))**2;f=np.fft.rfftfreq(n,1/SR);fb=np.geomspace(30,20000,60);v=[10*np.log10(P[(f>=a/1.12)&(f<a*1.12)].mean()*a+1e-12) for a in fb];v=np.array(v);ax[r][2].semilogx(fb,v-v.max(),c,lw=1,ls='--' if l[0]=='r' else '-')
    ax[r][2].set_ylim(-50,2);ax[r][2].set_title('spectrum (per 1/3 oct)',fontsize=8)
    T=load(f'{g}tail_{w}_0.wav');F=load(f'{g}far_{w}_0.wav')
    f,tt,S=sg.spectrogram(xs[0],SR,nperseg=512,noverlap=448);ax[r][3].pcolormesh(tt,f[1:],10*np.log10(S[1:]+1e-14),vmin=10*np.log10(S.max())-80,cmap='magma',shading='auto');ax[r][3].set_yscale('log');ax[r][3].set_title('close shot',fontsize=8)
    for y,l in ((T,'tail'),(F,'far')): e=edb(y,10);ax[r][4].plot(np.arange(len(e))/100,e-e.max(),lw=1,label=l)
    ax[r][4].legend(fontsize=7);ax[r][4].set_ylim(-70,2);ax[r][4].set_title('baked tail / far layers',fontsize=8)
    print(w,'rise ms',np.round(rise,2),'crest',[round(float(todb(np.abs(x).max())-10*np.log10((x**2).mean())),1) for x in xs[:3]],'loud50',[round(loud(x,.05),1) for x in xs])
fig.tight_layout();fig.savefig(R+'/work/shots/audio_gunshots.png')
