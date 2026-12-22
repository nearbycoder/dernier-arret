"""build.py [name-regex] — builds props from tools/props/manifest.py. Skips existing unless FORCE=1."""
import sys,os,re,json,time,traceback; sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from lib import *; from manifest import P
pat=sys.argv[1] if len(sys.argv)>1 else '.'; force=os.environ.get('FORCE'); mx=int(os.environ.get('MAXN','9999')); nb=0; MORE=ROOT+'/work/props/.more'
if os.path.exists(MORE): os.remove(MORE)
SKIP=('payphone','fire_alarm','vending_machine','suitcase_yellow','rubble_quarry','rubble_interior')   # 1–2.7 M tris sources: thrash the shared machine, and the level ships its own rubble scans
def cost(e):
    import struct
    f=path(e['src'])
    if f.endswith('.glb'): h=open(f,'rb'); h.seek(12); l=struct.unpack('<I',h.read(4))[0]; h.read(4); j=json.loads(h.read(l))
    else: j=json.load(open(f))
    return sum(j['accessors'][p['indices']]['count'] for m in j['meshes'] for p in m['primitives'] if 'indices' in p)
GF=ROOT+'/work/props/groups.json'; GR=json.load(open(GF)) if os.path.exists(GF) else {}   # split sources → the names they really produced
def todo(e): return force or not all(os.path.exists(f'{META}/{n}.json') for n in (e.get('outs') or GR.get(e['name']) or [e['name']]))
for e in sorted([e for e in P if (e.get('outs') or [e['name']])[0] not in SKIP and todo(e)],key=cost):
    outs=e.get('outs') or [e['name']]
    if not any(re.search(pat,n) for n in outs): continue
    if nb>=mx: open(MORE,'w').write('1'); break
    nb+=1; t=time.time()
    try:
        reset(); ms=load(e['src'],e.get('inc'),e.get('exc')); o=join(ms)
        if e.get('scan'): weld(o,1e-6)
        if e.get('fix'): o=e['fix'](o) or o
        items=e['split'](o) if 'split' in e else [(e['name'],o)]
        if 'split' in e: GR[e['name']]=[n for n,_ in items]; json.dump(GR,open(GF,'w'))
        for n,x in items:
            opt={**e,**(e.get('per',{}).get(n,{})),'name':n}
            if 'rot' in opt: rot(x,*opt['rot'])
            for k in 'xyzl':
                if k in opt: scale_to(x,k,opt[k])
            if 'scale' in opt: xf(x,Matrix.Scale(opt['scale'],4))
            ground(x,opt.get('pct',0))
            if 'post' in opt: x=opt['post'](x) or x
            if 'skirt' in opt: skirt(x,opt['skirt'],opt.get('skirtd',.05))
            for y in bpy.data.objects: y.hide_render=y is not x
            finish(x,opt)
    except Exception as ex: print('ERR',outs,ex); traceback.print_exc()
    print('time',outs[0],round(time.time()-t,1),flush=True)
