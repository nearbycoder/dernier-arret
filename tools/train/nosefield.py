"""Crush fields of car B's nose, pure numpy: the SAME functions drive the geometry (nose.py) and the paint (textures.py nose/nosef),
so paint cracks, scrapes and rust sit exactly on the creases and torn edges. Skin coords: Y (car axis), S (perimeter 0..2*STOP, x>0 first). Front plate coords: x,z."""
import numpy as np,os
A=np.array; sst=lambda a,b,x:(lambda t:t*t*(3-2*t))(np.clip((x-a)/(b-a),0,1)); Y0,Y1=5.65,7.5; CACHE='work/train/nosefield.npz'
_z=np.load('work/train/prof.npz') if os.path.exists('work/train/prof.npz') else None
PROF,PS=(_z['PROF'],_z['PS']) if _z else (None,None); STOP=float(PS[-1]) if _z else 3.55; HL,RC=7.5,.13
def noise(a,b,f,s,o=4):
    """cheap band-limited 2D noise, about -1..1; f = cycles per metre"""
    r=np.random.default_rng(s); v=np.zeros(np.broadcast(a,b).shape,np.float32)
    for i in range(o):
        for _ in range(3): t=r.uniform(0,6.28); k=6.283*f*(1.7**i); v=v+np.sin(k*(a*np.cos(t)+b*np.sin(t))+r.uniform(0,6.28))/1.6**i/2.2
    return v/1.5
def skin(S):
    q=np.where(S<=STOP,S,2*STOP-S); x=np.interp(q,PS,PROF[:,0]); z=np.interp(q,PS,PROF[:,1]); sg=np.where(S<=STOP,1.,-1.); e=.02; dx=np.interp(q+e,PS,PROF[:,0])-np.interp(q-e,PS,PROF[:,0]); dz=np.interp(q+e,PS,PROF[:,1])-np.interp(q-e,PS,PROF[:,1]); l=np.hypot(dx,dz)+1e-9; return x*sg,z,dz/l*sg,-dx/l
def yedge(S): x,z,_,_=skin(S); return HL-.11*np.maximum(0,z-.95)-.09*(np.abs(x)/1.2)**2.4-RC
# fold families: angle of the wave vector to the first axis, wavelength (m), amplitude (m)
FAM=[(24.,.42,.026),(-33.,.33,.020),(6.,.155,.0095),(71.,.46,.010)]
def phases(a,b):
    return [ (a*np.cos(np.radians(t))+b*np.sin(np.radians(t)))/l+.30*noise(a,b,.55,90+i,2) for i,(t,l,_) in enumerate(FAM)]
def tri(p): return 4*np.abs(p-np.floor(p)-.5)-1          # sharp ridges: slope flips where 2p is an integer
def creased(p,l): t=2*p; return np.abs(t-np.round(t))*l/2 # metres to the nearest crease
def kink(a,b,ph=None):
    ph=phases(a,b) if ph is None else ph; return sum(0 if i==2 else m*tri(p)*(.62+.55*noise(a,b,.9,70+i,2)) for i,(p,(_,l,m)) in enumerate(zip(ph,FAM)))
def kskin(Y,S): _,z,_,_=skin(S); door=sst(5.2,5.35,Y)*(1-sst(6.62,6.86,Y))*(1-sst(1.93,2.05,z)); return sst(5.68,6.75,Y+.25*noise(Y,S,.5,11,2))*(1-.93*door)*(.35+.65*sst(.0,.5,z))
def teeth(t,n,s,lo=.25):
    """triangular flaps along a 0..1 coordinate"""
    r=np.random.default_rng(s); ph=np.sort(r.uniform(0,1,n)); am=r.uniform(lo,1.,n)**1.3; w=r.uniform(.3,.8,n)/n; sk=r.uniform(-.6,.6,n); o=np.zeros(np.shape(t),np.float32)
    for p,a,q,k in zip(ph,am,w,sk): d=np.mod(t-p+.5,1)-.5; o=np.maximum(o,a*np.clip(1-np.abs(d)/(q*(1+k*np.sign(d))),0,1))
    return o
def tear_skin(Y,S):
    """>0 = metal left (≈ metres from the torn edge)"""
    x,z,_,_=skin(S); hi=sst(.45,1.5,z); u=S/(2*STOP); bump=.34*np.exp(-((S-STOP+.42)/.38)**2)+.26*np.exp(-((S-STOP-.75)/.22)**2)+.12*np.exp(-((S-1.75)/.16)**2)+.10*np.exp(-((S-2*STOP+1.45)/.20)**2)
    rf=.40+.60*sst(1.75,2.2,z); base=.012+hi*rf*(.12+.08*noise(S,0*S,.8,21,3))+hi*bump; d=yedge(S)-Y-base-.030*noise(Y*.4,S,4.5,22,3)*(.25+hi)+hi*rf*(.21*teeth(u,26,23)+.045*teeth(u,70,24)-.10)
    h=.86-noise(Y,S,1.35,25,3)-.45*sst(6.65,7.15,Y)*hi*rf+1.4*(1-sst(6.45,6.8,Y))*(z<2.0)+.9*(1-sst(5.9,6.3,Y)); return np.minimum(d,h*.16)
def tear_front(x,z,ed):
    """ed = distance to the front's outer outline"""
    ang=np.arctan2(z-1.1,x)/6.2832; hi=sst(.80,1.35,z); zc=1.50+.74*sst(.15,-.62,x)+.10*noise(x,z*.3,1.3,31,3); top=zc-z+.34*teeth(x/2.6+.5,9,32)-.05*noise(x,z,5.,33,3); rim=ed-hi*(.075+.05*noise(x,z,1.7,34,3))+hi*.09*teeth(ang,34,35)+(1-hi)*.02
    h=.84-noise(x,z,1.6,36,3)+.8*(1-hi); return np.minimum(np.minimum(top,rim),h*.14)
