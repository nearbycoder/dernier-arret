#!/usr/bin/env python3
"""work/venv/bin/python tools/train/build.py [a] [b] [bogie] [coll] [--nopack]   (textures: tools/train/textures.py first)"""
import sys,os,time,json,subprocess,math; H=os.path.dirname(os.path.abspath(__file__)); ROOT=os.path.dirname(os.path.dirname(H)); sys.path.insert(0,H); os.chdir(ROOT)
import bpy,numpy as np
from meshlib import *
import car as C, configs
T='work/train/tex/'; OUT='work/train/'; PUB='public/assets/train/'
# name: (base/tex set, metallic, roughness, extras, opts)
S=lambda surface,kind='default',**k:dict(surface=surface,kind=kind,**k)
MATS={
 'ext':('ext',1,1,S('metal',detail=True,detailScale=80,grime=.35,wetness=.1),{}),'ext2':('ext2',1,1,S('metal',detail=True,detailScale=80,grime=.35,wetness=.1),{}),'roof':('roof',1,1,S('metal',detail=True,detailScale=30,grime=.5,wetness=.15),{}),'dec':('dec',0,1,S('metal',grime=.1),dict(mask=.5)),'int':('int',1,1,S('metal',detail=True,detailScale=80,grime=.3,wetness=.05),{}),'floor':('floor',1,1,S('metal',grime=.4,wetness=.1),{}),
 'burnt':('rust',.2,1,S('metal',grime=.15),dict(tint=(1.,.86,.76))),'grp_burnt':('grp',0,1,S('plastic',grime=.5),dict(tint=(.40,.36,.31))),
 'nose':('nose',1,1,S('metal',grime=.1,wetness=.05),{}),'nosef':('nosef',1,1,S('metal',grime=.1,wetness=.05),{}),
 'seat':('seat',1,1,S('cloth',grime=.3,wetness=0.),{}),'trim':('trim',1,1,S('plastic',grime=.2,wetness=0.),{}),'trim_glow':('trim',1,1,S('plastic',kind='emissive'),dict(em=(1.6,1.35,.85),emtex=True)),
 'steel':('steel',1,1,S('metal',grime=.3,wetness=.05),{}),'rubber':('rubber',0,1,S('plastic',grime=.4,wetness=0.),{}),'under':('under',1,1,S('metal',detail=True,grime=.6,wetness=.1),{}),'rust':('rust',1,1,S('metal',detail=True,grime=.2,wetness=.1),{}),
 'wheel':('wheel',1,1,S('metal',grime=.5,wetness=.05),{}),'grp':('grp',0,1,S('plastic',detail=True,detailScale=40,grime=.35,wetness=0.),{}),'vinyl':('vinyl',0,1,S('cloth',grime=.3,wetness=0.),{}),'wood':('under',0,.95,S('wood',grime=.4),dict(tint=(1.2,.8,.55))),
 'black':(None,0,.55,S('plastic',grime=.4),dict(col=(.018,.018,.02))),'cable':(None,0,.6,S('plastic',grime=.3),dict(col=(.022,.021,.022))),'paint_w':('grp',0,.5,S('metal',grime=.4),{}),'paint_dark':('under',.0,.6,S('metal',grime=.3),dict(tint=(.9,1.05,1.1))),
 'glass':('glass',0,1,S('glass',kind='glass',grime=.4,wetness=.1),dict(alpha=True)),'glass_edge':(None,0,.15,S('glass',kind='glass'),dict(col=(.10,.22,.18),a=.7)),
 'lamp_white':(None,0,.2,S('glass'),dict(col=(.35,.34,.30))),'lamp_red':(None,0,.25,S('glass'),dict(col=(.30,.012,.01))),
 'tube_lit':(None,0,.4,S('glass',kind='emissive'),dict(col=(.9,.88,.8),em=(9.,7.7,5.9))),'tube_flicker':(None,0,.4,S('glass',kind='emissive',flicker='fluoro',group=1),dict(col=(.9,.88,.8),em=(9.,7.7,5.9))),'tube_dead':(None,0,.35,S('glass'),dict(col=(.55,.54,.50))),
 'diffuser_lit':('diff',0,1,S('plastic',kind='emissive'),dict(em=(2.6,2.25,1.75),emtex=True)),'diffuser_flicker':('diff',0,1,S('plastic',kind='emissive',flicker='fluoro',group=1),dict(em=(2.6,2.25,1.75),emtex=True)),'diffuser':('diff',0,1,S('plastic',grime=.4),dict(two=True)),
 'canvas':('canvas',0,1,S('cloth',grime=.3),dict(two=True)),'paper':('trim',0,.95,S('cloth',grime=.3),dict(two=True)),'bag1':('bag1',0,1,S('cloth',grime=.3),{}),'bag2':('bag2',0,1,S('cloth',grime=.3),{}),'bottle':(None,0,.12,S('glass'),dict(col=(.03,.085,.035))),'can':(None,1,.32,S('metal'),dict(col=(.45,.12,.10))),
 'copper':(None,1,.35,S('metal'),dict(col=(.5,.2,.08))),'insul':('insul',0,1,S('cloth',grime=.2),{}),
}
def reset(): bpy.ops.wm.read_factory_settings(use_empty=True)
def material(name):
    if name in bpy.data.materials: return bpy.data.materials[name]
    tx,me,ro,ex,o=MATS[name]; m=bpy.data.materials.new(name); m.use_nodes=True; nt=m.node_tree; N=nt.nodes; L=nt.links; b=next(n for n in N if n.type=='BSDF_PRINCIPLED'); b.inputs['Metallic'].default_value=me; b.inputs['Roughness'].default_value=ro
    for k,v in ex.items(): m[k]=v
    if 'col' in o: b.inputs['Base Color'].default_value=(*o['col'],1)
    if 'a' in o: b.inputs['Alpha'].default_value=o['a']; m.surface_render_method='BLENDED'
    def img(suf,cs):
        for e in('.png','.jpg'):
            p=os.path.abspath(T+tx+suf+e)
            if os.path.exists(p):
                i=bpy.data.images.load(p,check_existing=True); i.colorspace_settings.name=cs; n=N.new('ShaderNodeTexImage'); n.image=i; return n
    if tx:
        c=img('_c','sRGB')
        if c is None: print('!! missing texture',tx); return m
        if 'tint' in o:
            mx=N.new('ShaderNodeMix'); mx.data_type='RGBA'; mx.blend_type='MULTIPLY'; mx.inputs[0].default_value=1; mx.inputs[7].default_value=(*[min(1,x) for x in o['tint']],1); L.new(c.outputs['Color'],mx.inputs[6]); L.new(mx.outputs[2],b.inputs['Base Color'])
        else: L.new(c.outputs['Color'],b.inputs['Base Color'])
        if o.get('alpha'): L.new(c.outputs['Alpha'],b.inputs['Alpha']); m.surface_render_method='BLENDED'
        r=img('_orm','Non-Color')
        if r:
            sp=N.new('ShaderNodeSeparateColor'); L.new(r.outputs['Color'],sp.inputs[0]); L.new(sp.outputs[1],b.inputs['Roughness'])
            if me: L.new(sp.outputs[2],b.inputs['Metallic'])
            g=bpy.data.node_groups.get('glTF Material Output')
            if not g: g=bpy.data.node_groups.new('glTF Material Output','ShaderNodeTree'); g.interface.new_socket('Occlusion',in_out='INPUT',socket_type='NodeSocketFloat'); g.nodes.new('NodeGroupInput')
            q=N.new('ShaderNodeGroup'); q.node_tree=g; L.new(sp.outputs[0],q.inputs[0])
        n=img('_n','Non-Color')
        if n: nm=N.new('ShaderNodeNormalMap'); L.new(n.outputs['Color'],nm.inputs['Color']); L.new(nm.outputs[0],b.inputs['Normal'])
        if o.get('emtex'): L.new(c.outputs['Color'],b.inputs['Emission Color'])
    if 'em' in o:
        s=max(o['em']); b.inputs['Emission Strength'].default_value=s
        if not o.get('emtex'): b.inputs['Emission Color'].default_value=(*[x/s for x in o['em']],1)
    m.use_backface_culling=not o.get('two',False); return m
def to_objects(data,prefix):
    obs=[]; tot=0
    for g,ms in sorted(data.items()):
        for mname,(v,n,uv,col,t) in sorted(ms.items()):
            me=bpy.data.meshes.new(f'{prefix}_{g}_{mname}'); me.vertices.add(len(v)); me.vertices.foreach_set('co',v.astype(np.float32).ravel()); me.loops.add(len(t)*3); me.loops.foreach_set('vertex_index',t.astype(np.int32).ravel()); me.polygons.add(len(t)); me.polygons.foreach_set('loop_start',np.arange(0,len(t)*3,3,dtype=np.int32)); me.polygons.foreach_set('use_smooth',np.ones(len(t),bool))
            u=me.uv_layers.new(name='UV0'); u.data.foreach_set('uv',uv[t.ravel()].astype(np.float32).ravel()); ca=me.color_attributes.new('Color','BYTE_COLOR','CORNER'); lin=col[t.ravel()].astype(np.float32); ca.data.foreach_set('color',lin.ravel()); me.color_attributes.render_color_index=0; me.color_attributes.active_color_index=0
            me.update(); me.validate(clean_customdata=False); 
            if len(me.loops)==len(t)*3: me.normals_split_custom_set(n[t.ravel()].astype(np.float32).tolist())
            else: print('!! validate changed',me.name,len(me.loops),len(t)*3)
            me.materials.append(material(mname)); o=bpy.data.objects.new(me.name,me); bpy.context.scene.collection.objects.link(o); obs.append(o); tot+=len(t)
    return obs,tot
def tangents(v,n,uv,t):
    a,b,c=v[t[:,0]],v[t[:,1]],v[t[:,2]]; ua,ub,uc=uv[t[:,0]],uv[t[:,1]],uv[t[:,2]]; e1,e2=b-a,c-a; d1,d2=ub-ua,uc-ua; det=d1[:,0]*d2[:,1]-d2[:,0]*d1[:,1]; r=np.where(np.abs(det)<1e-14,0,1/np.where(det==0,1,det))[:,None]; T=(e1*d2[:,1:]-e2*d1[:,1:])*r; B=(e2*d1[:,:1]-e1*d2[:,:1])*r; ar=np.linalg.norm(np.cross(e1,e2),axis=1)[:,None]; T=nrm(T)*ar; B=nrm(B)*ar; TT=np.zeros_like(v); BB=np.zeros_like(v)
    for k in range(3):
        for q in range(3): TT[:,q]+=np.bincount(t[:,k],T[:,q],len(v)); BB[:,q]+=np.bincount(t[:,k],B[:,q],len(v))
    TT-=n*(TT*n).sum(1,keepdims=True); bad=np.linalg.norm(TT,axis=1)<1e-12; TT[bad]=np.cross(n[bad],[0.31,.77,.55]); TT=nrm(TT); return np.c_[TT,np.where((np.cross(n,TT)*BB).sum(1)<0,-1.,1.)]
def export(data,prefix,path):
    """direct GLB writer: soups are already glTF-shaped; images embedded byte for byte"""
    import struct
    J=dict(asset=dict(version='2.0',generator='dernier-arret train'),scene=0,scenes=[dict(nodes=[])],nodes=[],meshes=[],materials=[],textures=[],images=[],samplers=[dict(magFilter=9729,minFilter=9987)],accessors=[],bufferViews=[]); buf=bytearray(); mi={}; ti={}
    def bv(b,target=None):
        buf.extend(b'\0'*(-len(buf)%4)); J['bufferViews'].append(dict(buffer=0,byteOffset=len(buf),byteLength=len(b),**({'target':target} if target else {}))); buf.extend(b); return len(J['bufferViews'])-1
    def acc(a,ty,ct,norm=False,mm=False,target=34962): J['accessors'].append(dict(bufferView=bv(a.tobytes(),target),componentType=ct,count=len(a) if ty!='SCALAR' else a.size,type=ty,**({'normalized':True} if norm else {}),**(dict(min=a.min(0).tolist(),max=a.max(0).tolist()) if mm else {}))); return len(J['accessors'])-1
    def tex(n,suf):
        for e,mt in(('.png','image/png'),('.jpg','image/jpeg')):
            f=T+n+suf+e
            if os.path.exists(f):
                if f not in ti: J['images'].append(dict(bufferView=bv(open(f,'rb').read()),mimeType=mt,name=n+suf)); J['textures'].append(dict(source=len(J['images'])-1,sampler=0)); ti[f]=len(J['textures'])-1
                return dict(index=ti[f])
    def mat(n):
        if n in mi: return mi[n]
        tx,me,ro,ex,o=MATS[n]; p=dict(metallicFactor=me,roughnessFactor=ro); m=dict(name=n,extras=ex,pbrMetallicRoughness=p); col=o.get('col',o.get('tint',(1,1,1))); p['baseColorFactor']=[*[min(1,x) for x in col],o.get('a',1.)]
        if tx:
            p['baseColorTexture']=tex(tx,'_c'); q=tex(tx,'_orm'); 
            if q: p['metallicRoughnessTexture']=q; m['occlusionTexture']=q; 
            if q: p['roughnessFactor']=1.0
            q=tex(tx,'_n'); 
            if q: m['normalTexture']=q
        if o.get('alpha') or 'a' in o: m['alphaMode']='BLEND'
        if 'mask' in o: m['alphaMode']='MASK'; m['alphaCutoff']=o['mask']
        if 'em' in o:
            s=max(o['em']); m['emissiveFactor']=[x/s for x in o['em']]; m['extensions']=dict(KHR_materials_emissive_strength=dict(emissiveStrength=s)); J['extensionsUsed']=['KHR_materials_emissive_strength']
            if o.get('emtex'): m['emissiveTexture']=tex(tx,'_c')
        if o.get('two'): m['doubleSided']=True
        J['materials'].append(m); mi[n]=len(J['materials'])-1; return mi[n]
    Y=lambda a:np.stack([a[:,0],a[:,2],-a[:,1]],1); tot=0
    for g,ms in sorted(data.items()):
        prims=[]
        for n,(v,nn,uv,col,t) in sorted(ms.items()):
            used,inv=np.unique(t,return_inverse=True); v,nn,uv,col=v[used],nn[used],uv[used],col[used]; t=inv.reshape(-1,3); ta=tangents(v,nn,uv,t); U=np.c_[uv[:,0],1-uv[:,1]]; tg=np.c_[Y(ta[:,:3]),ta[:,3]]
            at=dict(POSITION=acc(Y(v).astype('<f4'),'VEC3',5126,mm=True),NORMAL=acc(Y(nn).astype('<f4'),'VEC3',5126),TANGENT=acc(tg.astype('<f4'),'VEC4',5126),TEXCOORD_0=acc(U.astype('<f4'),'VEC2',5126),COLOR_0=acc((np.clip(col,0,1)*65535).astype('<u2'),'VEC4',5123,norm=True)); prims.append(dict(attributes=at,indices=acc(t.astype('<u4').ravel(),'SCALAR',5125,target=34963),material=mat(n))); tot+=len(t)
        J['meshes'].append(dict(name=f'{prefix}_{g}',primitives=prims)); J['nodes'].append(dict(name=f'{prefix}_{g}',mesh=len(J['meshes'])-1)); J['scenes'][0]['nodes'].append(len(J['nodes'])-1)
    buf.extend(b'\0'*(-len(buf)%4)); J['buffers']=[dict(byteLength=len(buf))]; js=json.dumps(J,separators=(',',':')).encode(); js+=b' '*(-len(js)%4)
    with open(path,'wb') as f: f.write(struct.pack('<4sII',b'glTF',2,28+len(js)+len(buf))); f.write(struct.pack('<I4s',len(js),b'JSON')+js); f.write(struct.pack('<I4s',len(buf),b'BIN\0')); f.write(buf)
    print(path,round((len(buf)+len(js))/1e6,1),'MB',tot,'tris')
def pack(src,name): subprocess.run(['work/venv/bin/python','-I','tools/pack.py',src,PUB+name,'--max','2048'],check=True)
def rot180(d):
    for g in d.values():
        for a in g.values(): a[0]=a[0]*[-1,-1,1]; a[1]=a[1]*[-1,-1,1]
    return d
def report(data,name):
    r={g:sum(len(a[4]) for a in ms.values()) for g,ms in data.items()}; P=np.concatenate([a[0] for ms in data.values() for a in ms.values()]); print(name,'tris',sum(r.values()),r,'min',P.min(0).round(3),'max',P.max(0).round(3)); bad=sum(int((~np.isfinite(a[i])).sum()) for ms in data.values() for a in ms.values() for i in range(4)); assert bad==0,bad
def make(which):
    t0=time.time(); reset()
    if which=='a':
        c=C.Car(configs.cfgA(),7); d=c.finish(); rot180(d)
        import extras; extras.lights(c,PUB)
    elif which=='b':
        import wreck; c=C.Car(configs.cfgB(),11); d=wreck.finish(c)
    elif which=='bogie':
        class B(C.Car):
            def __init__(s): Builder.__init__(s,3); s.scale=dict(steel=.6,rubber=.4,under=1.0,rust=1.0,wood=.6,cable=.3); s.bogie(0,'bogie')
        c=B(); d=c.finish()
        for g in d.values():
            for a in g.values(): a[0]=a[0]+[0,0,1.0]   # rail height = 0
    report(d,which); nm={'a':'car_a','b':'car_b','bogie':'bogie'}[which]; export(d,nm,OUT+nm+'.glb'); 
    if '--noblend' not in sys.argv: to_objects(d,nm); bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(OUT+nm+'.blend'))
    print('built',nm,round(time.time()-t0,1),'s')
    if '--nopack' not in sys.argv: pack(OUT+nm+'.glb',nm+'.glb')
if __name__=='__main__':
    for w in [a for a in sys.argv[1:] if not a.startswith('-')] or ['a','b','bogie','coll']:
        if w=='coll': import collision; collision.main()
        else: make(w)
