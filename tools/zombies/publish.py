"""publish.py id… — pack built bodies (work/zombies/build) with all LODs, prune the textures they replaced, rewrite bodies.json from everything published"""
import sys,os,json,subprocess,struct,glob,re
R=os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); B=R+'/work/zombies/build'; O=R+'/public/assets/zombies'
def halform(src,dst,mx=1024):
    """copy a GLB with its occlusion/roughness maps limited to mx px (invisible at game distance, saves ~4 MB VRAM per map)"""
    import io; from PIL import Image
    b=open(src,'rb').read(); n=struct.unpack('<I',b[12:16])[0]; j=json.loads(b[20:20+n]); B_=b[28+n:]; orm={j['textures'][m['pbrMetallicRoughness']['metallicRoughnessTexture']['index']]['source'] for m in j['materials'] if 'metallicRoughnessTexture' in m.get('pbrMetallicRoughness',{})}
    imv={im['bufferView']:i for i,im in enumerate(j['images'])}; out=b''
    for k,v in enumerate(j['bufferViews']):
        d=B_[v.get('byteOffset',0):v.get('byteOffset',0)+v['byteLength']]
        if imv.get(k) in orm:
            im=Image.open(io.BytesIO(d))
            if max(im.size)>mx: q=mx/max(im.size); im=im.resize((round(im.width*q),round(im.height*q)),Image.BOX); o=io.BytesIO(); im.save(o,'PNG',compress_level=1); d=o.getvalue(); j['images'][imv[k]]['mimeType']='image/png'
        out+=b'\0'*(-len(out)%16); v['byteOffset']=len(out); v['byteLength']=len(d); out+=d
    out+=b'\0'*(-len(out)%4); j['buffers'][0]['byteLength']=len(out); h=json.dumps(j).encode(); h+=b' '*(-len(h)%4)
    open(dst,'wb').write(struct.pack('<4sII',b'glTF',2,28+len(h)+len(out))+struct.pack('<I4s',len(h),b'JSON')+h+struct.pack('<I4s',len(out),b'BIN\0')+out)
def uris(f):
    try: b=open(f,'rb').read(); n=struct.unpack('<I',b[12:16])[0]; return {os.path.basename(i['uri']) for i in json.loads(b[20:20+n]).get('images',[]) if 'uri' in i}
    except Exception: return set()
for n in sys.argv[1:]:
    old=set().union(*[uris(f'{O}/{n}{s}.glb') for s in('','_lod1','_lod2')])
    for x in(n,n+'_lod1',n+'_lod2'):
        t=f'{O}/{x}.tmp.glb'; h=f'{B}/{x}.pub.glb'; halform(f'{B}/{x}.glb',h); p=subprocess.run([sys.executable,'-I',R+'/tools/pack.py',h,t,'--max','2048'],capture_output=True,text=True)
        if p.returncode: sys.exit(p.stderr[-800:])
        os.remove(h); os.replace(t,f'{O}/{x}.glb'); print(x,p.stdout.strip()[-60:])
    new=set().union(*[uris(f'{O}/{n}{s}.glb') for s in('','_lod1','_lod2')]); dead=old-new
    if dead:   # only textures this body used before and that no file in public/ mentions any more
        ref=set(); 
        for f in glob.glob(R+'/public/**/*',recursive=True):
            if f.endswith(('.glb','.json')): ref|=set(re.findall(r'[0-9a-f]{16}\.bct',open(f,'rb').read().decode('latin1')))
        for d in dead-ref:
            try: os.remove(f'{R}/public/assets/tex/{d}')
            except FileNotFoundError: pass
        print('pruned',len(dead-ref))
L=[]
for f in sorted(os.listdir(B)):
    if f.endswith('.json') and os.path.exists(f'{O}/{f[:-5]}.glb'):
        d=json.load(open(f'{B}/{f}')); n=f[:-5]; e=dict(id=n,kinds=d['kinds'],lod0=n+'.glb',lod1=n+'_lod1.glb',scale=d['scale'],girth=d['girth'],clips=d['clips'],tris=d['tris'],parts={'body':'skin','cloth':'cloth','head_parts':'head','hair':'head'})
        if os.path.exists(f'{O}/{n}_lod2.glb'): e['lod2']=n+'_lod2.glb'
        L.append(e)
json.dump(L,open(O+'/bodies.json.t','w'),indent=1); os.replace(O+'/bodies.json.t',O+'/bodies.json'); print('bodies.json',[b['id'] for b in L])
