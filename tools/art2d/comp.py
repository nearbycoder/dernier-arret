"""composite tests: python comp.py '<regex>' <bgkind> <out.png> [cell_m] [ppm] [cols] [scale]"""
from lib import *; import re
def _cell(a):
    n,kind,c,px,i=a; s=json.load(open(f'{OUT}/{n}.json'))['size']; c=c or max(s)*1.06; W,H=c,c*min(1,max(s[1]/s[0]*1.02,.3)) if s[0]>=s[1] else c; ppm=px/c; bg=wall(kind,c,H,min(ppm*1.0,2600),3+i%3); stamp(bg,n,c/2,H/2)
    im=shade(bg,[(-.55*c,H*.12,.62*c,5.2*c*c,(1,.95,.86)),(c*.9,H*1.2,1.2*c,1.6*c*c,(.6,.75,1.))],cam=(c*.5,-H*.6,1.5*c),amb=.10); cv2.putText(im,f'{n} {s[0]:.2f}x{s[1]:.2f}m',(4,im.shape[0]-6),0,.4,(0,0,0),3,cv2.LINE_AA); cv2.putText(im,f'{n} {s[0]:.2f}x{s[1]:.2f}m',(4,im.shape[0]-6),0,.4,(255,255,255),1,cv2.LINE_AA); return im
def grid_test(names,kind,out,cell=None,px=320,cols=6):
    import multiprocessing as mp; kinds=kind.split(',')
    with mp.get_context('spawn').Pool(2) as p: I=p.map(_cell,[(n,kinds[0],cell,px,i) for i,n in enumerate(names)],chunksize=2)
    rows=[]
    for i in range(0,len(I),cols):
        R_=I[i:i+cols]; h=max(q.shape[0] for q in R_); row=np.full((h+4,cols*(px+4),3),40,np.uint8)
        for j,q in enumerate(R_): row[:q.shape[0],j*(px+4):j*(px+4)+q.shape[1]]=q
        rows.append(row)
    cv2.imwrite(out,np.vstack(rows),[cv2.IMWRITE_JPEG_QUALITY,92] if out.endswith('jpg') else [])
def names(p): return sorted([os.path.basename(f)[:-5] for f in glob.glob(OUT+'/*.json') if re.fullmatch(p,os.path.basename(f)[:-5])],key=lambda s:[int(t) if t.isdigit() else t for t in re.split(r'(\d+)',s)])
if __name__=='__main__':
    a=sys.argv; grid_test(names(a[1]),a[2],a[3],float(a[4]) if len(a)>4 and a[4]!='-' else None,int(a[5]) if len(a)>5 else 320,int(a[6]) if len(a)>6 else 6)
