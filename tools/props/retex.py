"""retex.py — re-pack every shipped prop at a texel density that suits its size (geometry untouched), drop unshipped props, prune only texture files that nothing references any more"""
import sys,os,json,glob,struct,re,importlib.util,time
ROOT=os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); os.chdir(ROOT); T='public/assets/tex/'
def refs(f):
    b=open(f,'rb').read(); l=struct.unpack_from('<I',b,12)[0]; return {os.path.basename(i['uri']) for i in json.loads(b[20:20+l]).get('images',[]) if i.get('uri')}
mine=glob.glob('public/assets/props/*.glb'); old=set().union(*map(refs,mine)); L=json.load(open('work/props/layout.json')); use={i['glb'].split('/')[-1][:-4] for i in L['instances']}; GP={'gas_canister':1024,'medkit':512,'ammo_crate':1024,'grenade':512,'ticket':1024}
sz=lambda s:sum(os.path.getsize(T+x) for x in s if os.path.exists(T+x)); print('before',len(old),round(sz(old)/1e6),'MB; used only',round(sz(set().union(*[refs(f'public/assets/props/{n}.glb') for n in use|set(GP)]))/1e6))
if '--go' not in sys.argv: sys.exit()
sp=importlib.util.spec_from_file_location('pack','tools/pack.py'); pk=importlib.util.module_from_spec(sp); sp.loader.exec_module(pk)
BIG={'suitcase_brown','generator','tool_cart','ticket_machine','coffee_machine'}
os.makedirs('work/props/unshipped',exist_ok=True)
for f in mine:
    n=os.path.basename(f)[:-4]; b=n.replace('_lod1','')
    if b not in use and b not in GP: os.replace(f,'work/props/unshipped/'+n+'.glb'); continue
    if n!=b: continue
    m=json.load(open(f'work/props/meta/{b}.json')); e=max(m['max'][k]-m['min'][k] for k in range(3)); s=GP.get(b) or (1024 if m.get('cls')=='scatter' and 'uses paper/tile atlas' and b.startswith(('papers','leaf','tickets','tile')) or b in BIG or b.startswith(('news','forms')) else 256 if e<=.2 else 512 if e<=1.35 else 1024)
    s=min(s,m['tex']); src=f'work/props/out/{b}.glb'; lod=f'work/props/out/{b}_lod1.glb'
    for a,o in((src,f),)+(((lod,f.replace('.glb','_lod1.glb')),) if os.path.exists(f.replace('.glb','_lod1.glb')) else ()):
        sys.argv=['pack.py',a,o,'--max',str(s),'--tex-dir',ROOT+'/public/assets/tex']; pk.main()
new=set().union(*map(refs,glob.glob('public/assets/props/*.glb'))); allr=set()
for f in glob.glob('public/**/*.glb',recursive=True): allr|=refs(f)
for f in glob.glob('public/**/*.json',recursive=True)+glob.glob('src/**/*.ts',recursive=True): allr|=set(re.findall(r'[0-9a-f]{16}\.bct',open(f,errors='ignore').read()))
dead=[x for x in old-allr if os.path.exists(T+x)]; d=sz(dead); [os.remove(T+x) for x in dead]
print('after',len(new),round(sz(new)/1e6),'MB; pruned',len(dead),'own orphan files',round(d/1e6),'MB; missing',[x for x in new if not os.path.exists(T+x)][:3])
