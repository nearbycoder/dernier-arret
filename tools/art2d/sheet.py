import sys,os; sys.path.append(os.path.join(os.path.dirname(os.path.abspath(__file__)),'../../work/art2d/pylib'))
import cv2,numpy as np,glob
def sheet(items,out,cols=7,cell=260,bg=(150,150,150)):
    """items: [(label,bgr or bgra uint8)]"""
    rows=(len(items)+cols-1)//cols; S=np.zeros((rows*(cell+18),cols*cell,3),np.uint8); S[:]=60
    for i,(l,im) in enumerate(items):
        if im is None: continue
        if im.ndim==2: im=cv2.cvtColor(im,cv2.COLOR_GRAY2BGR)
        k=(cell-6)/max(im.shape[:2]); im=cv2.resize(im,None,fx=k,fy=k,interpolation=cv2.INTER_AREA)
        if im.shape[2]==4: a=im[...,3:].astype(np.float32)/255; im=(im[...,:3]*a+np.array(bg)*(1-a)).astype(np.uint8)
        y=(i//cols)*(cell+18); x=(i%cols)*cell; S[y:y+im.shape[0],x:x+im.shape[1]]=im
        cv2.putText(S,l[:36],(x+2,y+cell+10),0,.4,(255,255,255),1,cv2.LINE_AA)
    cv2.imwrite(out,S)
if __name__=='__main__':
    R=os.path.join(os.path.dirname(os.path.abspath(__file__)),'../../work/art2d')
    it=[]
    for d in sorted(glob.glob(R+'/dl/*')):
        c=[f for f in glob.glob(d+'/*') if f.endswith('Color.jpg') or 'Diffuse' in f or (f.endswith('Color.png'))]
        o=[f for f in glob.glob(d+'/*Opacity*')]
        if not c: it.append((os.path.basename(d)+'?',None)); continue
        im=cv2.imread(c[0])
        im=cv2.resize(im,None,fx=.25,fy=.25,interpolation=cv2.INTER_AREA)
        if o: a=cv2.resize(cv2.imread(o[0],0),im.shape[1::-1],interpolation=cv2.INTER_AREA); im=np.dstack([im,a])
        it.append((os.path.basename(d),im))
    sheet(it,R+'/cache/src_sheet.jpg',cols=9,cell=200)
