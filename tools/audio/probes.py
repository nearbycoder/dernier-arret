"""numbers from the bench probes: reverb time per zone through the full chain, kill-ladder pitch"""
import numpy as np, soundfile as sf
from scipy import signal as S
x,sr=sf.read('work/audio/render/zones.wav',dtype='float32')
for i,n in enumerate(['hall','tunnel','corridor','train','collapse']):
    a=int((i*5+1.48)*sr); y=x[a:a+int(3.4*sr)]; r=[]
    pk=20*np.log10(abs(y).max()); 
    for f in (500,1000,2000):
        z=S.sosfiltfilt(S.butter(3,[f/1.41,f*1.41],'bandpass',fs=sr,output='sos'),y.mean(1)); z=z[int(.03*sr):]; e=np.cumsum(z[::-1]**2)[::-1]; d=10*np.log10(e/e[0]+1e-12); u=np.argmax(d<-5); v=np.argmax(d<-25); r.append(round(3*(v-u)/sr,2))
    k=int(np.argmax(abs(y).max(1))); rms=lambda s,l:10*np.log10((y[k+int(s*sr):k+int((s+l)*sr)]**2).mean()+1e-12)
    print(f'{n:9s} peak {pk:.1f} dBFS  T20x3 @500/1k/2k {r}  level re peak at 100ms {rms(.1,.05)-pk:.0f} 500ms {rms(.5,.1)-pk:.0f} 1s {rms(1,.1)-pk:.0f} dB')
x,sr=sf.read('work/audio/render/ladder.wav',dtype='float32'); m=x.mean(1); out=[]
for i in range(11):
    y=m[int((1+i*.8+.075)*sr):][:int(.35*sr)]*np.hanning(int(.35*sr)); F=abs(np.fft.rfft(y,1<<18)); f=np.fft.rfftfreq(1<<18,1/sr); q=(f>150)&(f<6000); out.append(round(float(f[q][F[q].argmax()])))
print('ladder dominant Hz',out)
