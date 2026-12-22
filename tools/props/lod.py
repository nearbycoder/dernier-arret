"""lod.py — <name>_lod1.glb (~25 %) for every prop whose instanced cost matters: (>4k tris and >2 uses) or tris*uses>9000. Reads layout.json, decimates the finished low mesh keeping UVs, so textures are shared with LOD0. Names → work/props/lods.json"""
import sys,os,json; sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from collections import Counter
from lib import *
J=json.load(open(os.environ.get('LIN',ROOT+'/work/props/layout.json'))); c=Counter(i['glb'].split('/')[-1][:-4] for i in J['instances']); done=[]
for n,k in c.items():
    m=json.load(open(f'{META}/{n}.json')); t=m['tris']
    if not((t>4000 and k>2) or (t*k>9000 and t>700)): continue
    f=f'{PUB}/{n}_lod1.glb'; done.append(n)
    if os.path.exists(f) and os.path.getmtime(f)>os.path.getmtime(f'{PUB}/{n}.glb'): continue
    reset(); bpy.ops.import_scene.gltf(filepath=f'{OUT}/{n}.glb'); o=join([x for x in bpy.data.objects if x.type=='MESH'],n+'_lod1')
    if m.get('cls')=='scatter':   # drop three quarters of the loose bits instead of melting them
        act(o); bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT'); bpy.ops.mesh.remove_doubles(threshold=1e-6); bpy.ops.mesh.separate(type='LOOSE'); bpy.ops.object.mode_set(mode='OBJECT')
        P=sorted([x for x in bpy.data.objects if x.type=='MESH'],key=lambda x:-max(np.ptp(V(x),axis=0))); kp=[]; s=0
        for x in P:
            if s<t*.3: kp.append(x); s+=tris(x)
        for x in P:
            if x not in kp: bpy.data.objects.remove(x)
        o=join(kp,n+'_lod1')
    else: act(o); bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT'); bpy.ops.mesh.remove_doubles(threshold=1e-6); bpy.ops.object.mode_set(mode='OBJECT'); decimate(o,max(60,int(t*.25)))
    export(o,dict(name=n+'_lod1',size=m['tex'],nometa=1)); print('LOD',n,k,t,'→',tris(o),flush=True)
json.dump(sorted(done),open(ROOT+'/work/props/lods.json','w')); print(len(done),'lods')
