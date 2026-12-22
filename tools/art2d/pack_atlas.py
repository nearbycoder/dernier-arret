"""Packs work/art2d/out/* into public/assets/decals/{albedo,normal,orm}_NN.bct + atlas.json. usage: pack_atlas.py [--size 2048]"""
from lib import *; import re,shutil
from PIL import Image
PAD=8
# longest-side texel caps per family (soft content doesn't need more)
CAP=[('plate_station_large',1536),('plate_station',832),('line_map_platform',1600),('line_map',2016),('sign_direction',1024),('sign_line0',448),('sign|warn',640),('clock',512),('sticker|door_n',320),('piece',1536),('throwup',960),('stencil',576),('tag',576),('tally',512),('marker',576),('msg_ne|msg_trop|msg_dern|msg_ils|msg_sortie',1280),('msg_lucie',1024),('msg',832),('bay',1472),('poster',800),('notice|flyer',416),('paper|ticket',512),('tape',1024),('tactile',704),('puddle_3',768),('puddle_4',384),('puddle',576),('damp',384),('soot',448),('scorch',576),('oil',448),('gum',640),('mould',448),('grime_scuff',512),('grime_edge',768),('leaves',704),('wet_streak',768),('leak_hole',384),('leak|base',768),('rust_run',640),('rust_streak',704),('limescale',704),('crack',832),('tiles_missing',832),('dust_pile_1',576),('dust_pile',832),('blood_pool',512),('blood_drag',1024),('blood_smear',768),('blood_drip',832),('blood_castoff',832),('blood_hand',400),('blood_foot',448),('bullet_glass',448),('blood_splat_?[0-3]?$',832),('blood_splat',480),('blood_dry',640)]
def capped(n,w,h):
    c=next((c for p,c in CAP if re.match(p,n)),4096)*(1. if re.match('line_map',n) else .84 if re.match('plate|sign|warn|notice|flyer|sticker|poster_(evac|zone|mor|mains)|bullet',n) else .66); k=min(1,c/max(w,h)); return (w,h) if k==1 else (max(4,round(w*k/4)*4),max(4,round(h*k/4)*4))
ORDER=['bullet','blood','puddle|damp|oil|wet','lime|rust|leak|base|mould|soot|scorch|grime|crack|tiles|dust|leaves|gum|tactile|litter|paper','sign|plate|door|warn|line|clock|sticker','tag|graf|msg|stencil|throw|piece|tally|arrow|marker','poster|notice|flyer|bay']
class Sky: # skyline bottom-left
    def __init__(s,W): s.W=W; s.sk=[(0,0,W)]; s.items=[]; s.area=0
    def fit(s,w,h):
        best=None
        for i,(x,y,l) in enumerate(s.sk):
            if x+w>s.W: continue
            yy=0; rem=w; j=i
            while rem>0: yy=max(yy,s.sk[j][1]); rem-=s.sk[j][2]; j+=1
            if yy+h<=s.W and (best is None or (yy+h,x)<best[:2]): best=(yy+h,x,yy)
        return best and (best[1],best[2])
    def add(s,x,y,w,h):
        n=[]
        for (a,b,l) in s.sk:
            if a+l<=x or a>=x+w: n.append((a,b,l)); continue
            if a<x: n.append((a,b,x-a))
            if a+l>x+w: n.append((x+w,b,a+l-x-w))
        n.append((x,y+h,w)); n.sort(); m=[n[0]]
        for q in n[1:]:
            if q[1]==m[-1][1]: m[-1]=(m[-1][0],q[1],m[-1][2]+q[2])
            else: m.append(q)
        s.sk=m; s.area+=w*h
def enc(a):
    import pack,hashlib; i,S,items,out=a; hf=f'{R}/work/art2d/cache/layer_{i:02d}.hash'; H=hashlib.md5(repr([(q,os.path.getmtime(f'{OUT}/{q[0]}.{e}.png')) for q in items for e in 'ano']+['v3',S]).encode()).hexdigest()
    if os.path.exists(hf) and open(hf).read()==H and all(os.path.exists(f'{out}/{nm}_{i:02d}.bct') for nm in('albedo','normal','orm')): return i
    A=np.zeros((S,S,4),np.uint8); N=np.zeros((S,S,3),np.uint8); N[:]=(128,128,255); O=np.zeros((S,S,4),np.uint8); O[...,0]=255; O[...,1]=200
    for n,x,y,w,h in items:
        p=f'{OUT}/{n}'; a_=cv2.imread(p+'.a.png',-1)[...,[2,1,0,3]]; n_=cv2.imread(p+'.n.png')[...,::-1]; o_=cv2.imread(p+'.o.png',-1)[...,[2,1,0,3]]
        if a_.shape[:2]!=(h,w): a_,n_,o_=[cv2.resize(np.ascontiguousarray(q),(w,h),interpolation=cv2.INTER_AREA) for q in(a_,n_,o_)]
        for D,s in((A,a_),(N,n_),(O,o_)): b=cv2.copyMakeBorder(np.ascontiguousarray(s),PAD,PAD,PAD,PAD,cv2.BORDER_REPLICATE); D[y:y+h+2*PAD,x:x+w+2*PAD]=b
    for nm,D,role in(('albedo',A,'color'),('normal',N,'normal'),('orm',O,'linear')):
        D=cv2.resize(D,(S//2,S//2),interpolation=cv2.INTER_AREA) if nm!='albedo' else D; im=Image.fromarray(D); f=f'{out}/{nm}_{i:02d}.bct'; open(f+'.tmp','wb').write(pack.encode_mips(im,role,D.shape[0])); os.replace(f+'.tmp',f)
        if nm=='albedo': cv2.imwrite(f'{R}/work/art2d/cache/layer_{i:02d}.jpg',cv2.resize(np.where(D[...,3:]>0,(D[...,2::-1]*(D[...,3:]/255.)+110*(1-D[...,3:]/255.)),70).astype(np.uint8),(1024,1024),interpolation=cv2.INTER_AREA))
    open(hf,'w').write(H); return i
def main():
    import multiprocessing as mp,time; t=time.time(); S=2048; out=R+'/public/assets/decals'; os.makedirs(out,exist_ok=True)
    M={os.path.basename(f)[:-5]:json.load(open(f)) for f in glob.glob(OUT+'/*.json')}; M={k:v for k,v in M.items() if v.get('pack',True)}
    
    for k,v in M.items(): v['px']=capped(k,*v['px'])
    grp=lambda n:next((i for i,p in enumerate(ORDER) if re.match(p,n)),9); bins=[]
    for n in sorted(M,key=lambda n:(-M[n]['px'][1],-M[n]['px'][0],n)):
        w,h=M[n]['px']; W,H=-(-(w+2*PAD)//4)*4,-(-(h+2*PAD)//4)*4
        assert w%4==0 and h%4==0,(n,w,h)
        for b in bins:
            f=b.fit(W,H)
            if f: break
        else: b=Sky(S); bins.append(b); f=b.fit(W,H)
        b.add(*f,W,H); b.items.append((n,*f,w,h)); M[n]['at']=(bins.index(b),*f)
    old=set(glob.glob(out+'/*_[0-9][0-9].bct'))
    with mp.get_context('spawn').Pool(2) as p: list(p.imap_unordered(enc,[(i,S,b.items,out) for i,b in enumerate(bins)]))
    E={}; fam={}
    for n in sorted(M):
        l,x,y=M[n]['at']; w,h=M[n]['px']; x+=PAD;y+=PAD; E[n]={'layer':l,'uv':[x/S,y/S,(x+w)/S,(y+h)/S],'size':M[n]['size']}
        for k in('normalStrength','emissive'):
            if k in M[n]: E[n][k]=M[n][k]
        if re.match('plate|sign|clock|line_map|warn|door|puddle|blood_pool_?[0-2]?$|oil',n): E[n]['normalStrength']=-1 # rigid/liquid: engine ignores the relief underneath
        m=re.fullmatch(r'(.+?)_(\d+)',n); b=m[1] if m and m[1] in M else n; fam.setdefault(b,[]).append(n)
    for b,v in fam.items():
        v.sort(key=lambda s:(len(s),s)); 
        if len(v)>1: E[b]['variants']=len(v)
    for b,v in fam.items():
        if len(v)>1 and b+'_0' not in E: E[b+'_0']={k:x for k,x in E[b].items() if k!='variants'} # exact alias of variant 0
    N=len(bins); L=lambda k:[f'/assets/decals/{k}_{i:02d}.bct' for i in range(N)]
    J={'albedo':L('albedo')[0],'normal':L('normal')[0],'orm':L('orm')[0],'albedoLayers':L('albedo'),'normalLayers':L('normal'),'ormLayers':L('orm'),'layers':N,'size':S,'families':{b:v for b,v in sorted(fam.items()) if len(v)>1},'entries':E}
    json.dump(J,open(out+'/atlas.json.tmp','w'),indent=0); os.replace(out+'/atlas.json.tmp',out+'/atlas.json')
    for f in old-{R+'/public'+u for k in('albedo','normal','orm') for u in L(k)}: os.remove(f)
    print(len(E),'entries',N,'layers fill',[round(b.area/S/S,2) for b in bins],f'{sum(os.path.getsize(f) for f in glob.glob(out+"/*.bct"))/1e6:.0f}MB',round(time.time()-t,1),'s')
if __name__=='__main__': main()
