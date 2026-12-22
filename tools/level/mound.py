"""rubble mound height function (shared by build + collision)"""
from lib import *; from layout import *
def mound(X,Z,fine=True):
    dx,dz=X/4.2,(Z+28)/5.4; r=np.hypot(dx*(np.abs(X)<99),dz); e=np.exp(-(dz/.62)**4)*(1-sstep(.75,1.35,np.abs(X)/4.2)); y=BED-.35+(.45-BED+.35)*np.exp(-(dz*1.02)**2*1.5)*(1-.95*sstep(3.9,6.2,np.abs(X-.2)))
    n=(fbm(P3(X,0,Z),.55,3,120)-.5)*.42; y=y+n*np.exp(-dz**2)
    return y+((fbm(P3(X,0,Z),3.2,4,121)-.5)*.16+(RD(X,Z)-.5)*.13 if fine else 0)
import cv2,glob
_d=glob.glob(f'{PH}/rubble/*disp*')
_D=cv2.GaussianBlur(cv2.imread(_d[0],0).astype(np.float32)/255,(0,0),4) if _d else np.zeros((8,8))+.5
def RD(X,Z): n=_D.shape[0]; return _D[((Z/1.8)%1*n).astype(int)%n,((X/1.8)%1*n).astype(int)%n]
