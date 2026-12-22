"""Stand-alone full-resolution printed matter/signs → public/assets/art/<name>_{albedo,normal,orm}.bct + index.json (sizes in metres). Unchanged items are skipped."""
import sys,os,glob,json,re,numpy as np,cv2
R=os.path.abspath(os.path.dirname(__file__)+'/../..'); sys.path[:0]=[R+'/work/art2d/pylib',R+'/tools']
from PIL import Image
IN=R+'/work/art2d/out'; OUT=R+'/public/assets/art'; SEL=r'(poster_.*|bay(_\d)?|notice(_\d)?|flyer(_\d|_child)?|plate_station.*|line_map.*|clock_face|sign_direction(_\d)?)'
def one(n):
    import pack; fs=[f'{OUT}/{n}_{k}.bct' for k in('albedo','normal','orm')]; src=max(os.path.getmtime(f'{IN}/{n}.{e}.png') for e in 'ano')
    if not(all(os.path.exists(f) for f in fs) and min(os.path.getmtime(f) for f in fs)>src):
        for e,f,role,div in(('a',fs[0],'color',1),('n',fs[1],'normal',2),('o',fs[2],'linear',2)):
            a=cv2.imread(f'{IN}/{n}.{e}.png',-1); a=a[...,[2,1,0,3]] if a.shape[2]==4 else a[...,::-1]; h,w=a.shape[:2]; k=min(1,1200/max(h,w))/div; W,H=max(4,round(w*k/4)*4),max(4,round(h*k/4)*4); a=cv2.resize(np.ascontiguousarray(a),(W,H),interpolation=cv2.INTER_AREA) if (W,H)!=(w,h) else np.ascontiguousarray(a)
            open(f+'.tmp','wb').write(pack.encode_mips(Image.fromarray(a),role,4096)); os.replace(f+'.tmp',f)
    return n
if __name__=='__main__':
    import multiprocessing as mp; os.makedirs(OUT,exist_ok=True); N=sorted(os.path.basename(f)[:-5] for f in glob.glob(IN+'/*.json')); N=[n for n in N if re.fullmatch(SEL,n)]
    with mp.get_context('spawn').Pool(2) as p: list(p.imap_unordered(one,N))
    I={n:{'size':json.load(open(f'{IN}/{n}.json'))['size'],**{k:f'/assets/art/{n}_{k}.bct' for k in('albedo','normal','orm')}} for n in N}; json.dump(I,open(OUT+'/index.json','w'),indent=0,ensure_ascii=False); print(len(N),'items',f"{sum(os.path.getsize(f) for f in glob.glob(OUT+'/*.bct'))/1e6:.0f}MB")
