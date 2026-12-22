"""patch.py — repaint English words on the baked base colour of finished props into French, rewrite the raw GLB, re-pack. Idempotent (keeps <n>.orig.glb)."""
import sys,os,json,struct,io,shutil,subprocess
import numpy as np
from PIL import Image,ImageDraw,ImageFont,ImageFilter
ROOT=os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); os.chdir(ROOT)
C='/System/Library/Fonts/Supplemental/DIN Condensed Bold.ttf'; A='/System/Library/Fonts/Supplemental/DIN Alternate Bold.ttf'
cem=lambda b,r,c:((b[0]-600)/900,b[1]/900,(b[2]-600)/900,b[3]/900,'CIMENT',r,c,A)
w=lambda b,t,r:(b[0]/512,b[1]/512,b[2]/512,b[3]/512,t,r,(28,27,22),C)
K=(52,47,44); PK=(196,122,120)
JOBS=dict(wet_floor_sign=[w((30,296,98,316),'ATTENTION',180),w((28,197,101,216),'SOL GLISSANT',180),w((64,410,84,480),'ATTENTION',90),w((166,408,184,482),'SOL GLISSANT',90)],
 cement_bag=[cem((680,178,730,442),90,K),cem((910,542,966,835),270,PK),cem((1238,534,1284,754),270,K),cem((1340,453,1386,674),90,K),cem((662,46,930,102),180,(150,132,112)),cem((1134,34,1402,90),180,(150,132,112))])
g=lambda b,t,r,c=(205,198,188):(b[0]/1024,b[1]/1024,b[2]/1024,b[3]/1024,t,r,c,C)
JOBS['gas_canister']=[g((694,262,722,384),'PROPANE',90),g((544,262,572,340),'13 kg',90)]
e=lambda b,bg=None:(b[0]/1024,b[1]/1024,b[2]/1024,b[3]/1024,'',0,bg,C)   # erase only
JOBS['jean_jacket']=[e((624,605,646,624),(38,40,58))]; JOBS['accordion']=[e((40,528,76,672))]; JOBS['cash_register']=[e((35,775,98,789),(40,42,42))]
def unprint(I):
    """remove the white printing (author's pen name, English small print): fill bright grey pixels from nearby paint"""
    from scipy.ndimage import binary_dilation,distance_transform_edt
    a=np.asarray(I).astype(np.float32); Z=np.zeros(a.shape[:2],bool)
    for x0,y0,x1,y1 in((284,205,484,432),(500,240,746,490),(505,490,750,738),(566,790,778,1015)): Z[y0:y1,x0:x1]=1
    m=binary_dilation((a.min(2)>88)&Z,iterations=3); i=distance_transform_edt(m,return_distances=False,return_indices=True); r=np.random.default_rng(1); b=a[i[0],i[1]]+r.normal(0,5,a.shape[:2])[...,None]; a[m]=b[m]; return Image.fromarray(np.uint8(np.clip(a,0,255)))
only=[x for x in sys.argv[1:] if x[0]!='-']
for n,js in JOBS.items():
    if only and n not in only: continue
    f=f'work/props/out/{n}.glb'; o=f'work/props/orig_{n}.glb'
    if not os.path.exists(f): continue
    if not os.path.exists(o) or os.path.getmtime(o)<os.path.getmtime(f)-1 and '--fresh' in sys.argv: shutil.copy2(f,o)
    b=open(o,'rb').read(); l=struct.unpack_from('<I',b,12)[0]; j=json.loads(b[20:20+l]); B=bytearray(b[28+l:]); ii=j['textures'][j['materials'][0]['pbrMetallicRoughness']['baseColorTexture']['index']]['source']; im=j['images'][ii]; v=j['bufferViews'][im['bufferView']]; p=v.get('byteOffset',0); I=Image.open(io.BytesIO(bytes(B[p:p+v['byteLength']]))).convert('RGB'); I=unprint(I) if n=='gas_canister' else I; W,H=I.size; rg=np.random.default_rng(3)
    for x0,y0,x1,y1,t,r,c,fo in js:
        x0,x1,y0,y1=int(x0*W),int(x1*W),int(y0*H),int(y1*H); a=np.asarray(I.crop((x0,y0,x1,y1)),np.float32); m=np.asarray(I.crop((x0-4,y0-4,x1+4,y1+4)),np.float32); e=np.concatenate([m[:3].reshape(-1,3),m[-3:].reshape(-1,3),m[:,:3].reshape(-1,3),m[:,-3:].reshape(-1,3)]); bg=np.array(c,float) if t=='' and c else np.median(e,0)
        fill=Image.fromarray(np.uint8(np.clip(bg+rg.normal(0,2.2,a.shape[:2])[...,None],0,255))); ws,hs=(x1-x0,y1-y0) if r==180 else (y1-y0,x1-x0)
        if t=='': I.paste(fill.filter(ImageFilter.GaussianBlur(.6)),(x0,y0)); continue
        T=Image.new('L',(ws*4,hs*4),0); k=int(hs*4*1.2); d=ImageDraw.Draw(T); F=ImageFont.truetype(fo,k); q=d.textbbox((0,0),t,font=F); G=Image.new('L',(q[2]-q[0],q[3]-q[1]),0); ImageDraw.Draw(G).text((-q[0],-q[1]),t,font=F,fill=255); G=G.resize((int(ws*4*.94),int(hs*4*.86)),Image.LANCZOS); T.paste(G,((T.width-G.width)//2,(T.height-G.height)//2)); T=T.rotate(r,expand=True).resize((x1-x0,y1-y0),Image.LANCZOS)
        wr=Image.fromarray(np.uint8(rg.integers(120,256,((y1-y0)//5+2,(x1-x0)//5+2)))).resize((x1-x0,y1-y0),Image.BICUBIC); T=Image.fromarray(np.uint8(np.asarray(T,np.float32)*np.clip(np.asarray(wr,np.float32)/190,.55,.95)))
        fill.paste(Image.new('RGB',fill.size,c),(0,0),T); I.paste(fill,(x0,y0))
    s=io.BytesIO(); I.save(s,'PNG'); s=s.getvalue(); 
    while len(B)%4: B.append(0)
    j['bufferViews'].append(dict(buffer=0,byteOffset=len(B),byteLength=len(s))); im['bufferView']=len(j['bufferViews'])-1; im['mimeType']='image/png'; B+=s
    while len(B)%4: B.append(0)
    j['buffers'][0]['byteLength']=len(B); J=json.dumps(j,separators=(',',':')).encode(); J+=b' '*(-len(J)%4); open(f,'wb').write(struct.pack('<III',0x46546C67,2,28+len(J)+len(B))+struct.pack('<II',len(J),0x4E4F534A)+J+struct.pack('<II',len(B),0x4E4942)+bytes(B)); I.save(f'work/props/render/patch_{n}.png')
    if '--nopack' not in sys.argv: print(subprocess.run([sys.executable,'-I','tools/pack.py',f,f'public/assets/props/{n}.glb','--max','1024','--tex-dir','public/assets/tex'],capture_output=True,text=True).stdout[-200:])
