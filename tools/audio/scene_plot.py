"""scene_plot.py in.wav out.png [t:label ...] -> waveform, momentary loudness and spectrogram of an engine render, plus numbers"""
import sys, numpy as np, soundfile as sf, pyloudnorm as pl, matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
from scipy import signal as S
x,sr=sf.read(sys.argv[1],dtype='float32'); marks=[a.split(':') for a in sys.argv[3:]]
m=x.mean(1); T=len(x)/sr
sos=S.butter(2,[60,12000],'bandpass',fs=sr,output='sos'); w=S.sosfilt(sos,x,axis=0)**2; h=int(.1*sr); n=len(w)//h
e=w[:n*h].reshape(n,h,2).mean(1).sum(1); mom=10*np.log10(np.convolve(e,np.ones(4)/4,'same')+1e-12)-.7
print(f'I {pl.Meter(sr).integrated_loudness(x):.1f} LUFS  peak {20*np.log10(np.abs(x).max()):.2f} dBFS  truepk {20*np.log10(np.abs(S.resample_poly(x[:,0],4,1)).max()):.2f}  nan {np.isnan(x).sum()}  corr {np.corrcoef(x.T)[0,1]:.2f}  dc {x.mean():.5f}')
print('momentary/s:',' '.join(f'{v:.0f}' for v in mom[5::10]))
f,ax=plt.subplots(3,1,figsize=(22,12),sharex=True,facecolor='#111',gridspec_kw=dict(height_ratios=[1,1,2.4]))
for a in ax: a.set_facecolor('#111'); a.tick_params(colors='#aaa')
ax[0].plot(np.arange(0,len(m),8)/sr,x[::8,0],lw=.4,c='#7fd0b8'); ax[0].set_ylim(-1,1)
ax[1].plot(np.arange(n)*.1,mom,c='#e0a35a'); ax[1].set_ylim(-60,0); ax[1].grid(alpha=.2)
F,t,Z=S.stft(m,sr,nperseg=4096,noverlap=2048); ax[2].pcolormesh(t[::2],F[1:],20*np.log10(np.abs(Z[1:,::2])+1e-7),vmin=-100,vmax=-20,cmap='magma',shading='auto'); ax[2].set_yscale('log'); ax[2].set_ylim(30,20000)
for a,l in marks: ax[0].text(float(a),.82,l,color='w',fontsize=8); [q.axvline(float(a),c='w',lw=.3,alpha=.5) for q in ax]
ax[2].set_xlim(0,T); plt.tight_layout(); plt.savefig(sys.argv[2],dpi=70)
