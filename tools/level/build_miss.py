"""where tiles are missing on the hall vault (shared by build + dress)"""
from lib import *; from layout import *
def vmiss(s,t,P):
    x,y,z=P[...,0],P[...,1],P[...,2]; hr=hole_r(x,z); crown=sstep(3.6,5.0,y); n=fbm(P,.42,5,21,.55); th=.735-.10*crown-.05*sstep(1.2,.2,y)-.10*sstep(-6,-30,z); f=n+.05*(fbm(P,4,2,3)-.5)
    return (f>th)|((hr<1.9+1.5*(fbm(P,1.1,3,8)-.5)*2)&(y>3.0))|((y<.18)&(fbm(P,2.2,2,9)>.62))
