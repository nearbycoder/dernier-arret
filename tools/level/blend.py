"""bpy scene from geo.pkl. render: blend.py <shot,shot|all> [--spp 48] [--w 960] [--out prefix] [--clay] [--ev E]"""
import bpy,sys,pickle,math,os,json,glob; import numpy as np; from mathutils import Matrix,Vector
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__))); from lib import *; import layout
from layout import MATS,LIGHTS,SHOTS
arg=lambda k,d:type(d)(sys.argv[sys.argv.index(k)+1]) if k in sys.argv else d
def g2b(p): p=np.asarray(p,float); return np.stack([p[...,0],-p[...,2],p[...,1]],-1)
LMIMG=None
def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True); s=bpy.context.scene; s.render.engine='CYCLES'; pr=bpy.context.preferences.addons['cycles'].preferences; pr.compute_device_type='METAL'; pr.get_devices(); [setattr(d,'use',d.type=='METAL') for d in pr.devices]; s.cycles.device='GPU'; s.view_settings.view_transform='AgX'; w=bpy.data.worlds.new('w'); s.world=w; return s
def mk_mat(n,simple=False,masks=True):
    m=MATS[n]; b=bpy.data.materials.new(n); b.use_nodes=True; t=b.node_tree; t.nodes.clear(); N=t.nodes.new; L=t.links.new; out=N('ShaderNodeOutputMaterial')
    if m.get('emit'): e=N('ShaderNodeEmission'); e.inputs[0].default_value=(*[c/max(m['emit']) for c in m['emit']],1); e.inputs[1].default_value=max(m['emit']); L(e.outputs[0],out.inputs[0]); return b
    def img(p,cs):
        i=N('ShaderNodeTexImage'); i.image=bpy.data.images.load(p,check_existing=True); i.image.colorspace_settings.name=cs
        if simple and i.image.size[0]>512: i.image.scale(512,512)
        return i
    col=N('ShaderNodeRGB'); col.outputs[0].default_value=(*[c for c in m.get('color',(1,1,1))],1); c=col.outputs[0]
    def mix(ty,a,b_,f):
        x=N('ShaderNodeMix'); x.data_type='RGBA'; x.blend_type=ty; x.clamp_result=False; L(a,x.inputs[6]); (L(b_,x.inputs[7]) if not isinstance(b_,tuple) else setattr(x.inputs[7],'default_value',b_)); (L(f,x.inputs[0]) if not isinstance(f,float) else setattr(x.inputs[0],'default_value',f)); return x.outputs[2]
    def ma(op,a,b_): x=N('ShaderNodeMath'); x.operation=op; [L(q,x.inputs[i]) if not isinstance(q,float) else setattr(x.inputs[i],'default_value',q) for i,q in enumerate((a,b_))]; return x.outputs[0]
    if m.get('diff'): c=mix('MULTIPLY',c,img(m['diff'],'sRGB').outputs[0],1.)
    if masks and m.get('kind')not in('glass',):
        at=N('ShaderNodeVertexColor'); at.layer_name='mask'; sp=N('ShaderNodeSeparateColor'); L(at.outputs[0],sp.inputs[0]); c=mix('MULTIPLY',c,(.36,.31,.25,1),ma('MULTIPLY',sp.outputs[0],.85)); c=mix('MULTIPLY',c,(.55,.53,.5,1),sp.outputs[1])
    if simple:
        d=N('ShaderNodeBsdfDiffuse'); L(c,d.inputs[0]); L(d.outputs[0],out.inputs[0])
        if LMIMG is not None: uvn=N('ShaderNodeUVMap'); uvn.uv_map='lm'; li=N('ShaderNodeTexImage'); li.image=LMIMG; L(uvn.outputs[0],li.inputs[0]); e=N('ShaderNodeEmission'); L(mix('MULTIPLY',c,li.outputs[0],1.),e.inputs[0]); ad=N('ShaderNodeAddShader'); L(d.outputs[0],ad.inputs[0]); L(e.outputs[0],ad.inputs[1]); L(ad.outputs[0],out.inputs[0])
        return b
    p=N('ShaderNodeBsdfPrincipled'); L(c,p.inputs['Base Color']); L(p.outputs[0],out.inputs[0]); p.inputs['Metallic'].default_value=m.get('metal',0.); r=m.get('rough',.8); p.inputs['Roughness'].default_value=r
    if m.get('arm'): s=N('ShaderNodeSeparateColor'); L(img(m['arm'],'Non-Color').outputs[0],s.inputs[0]); L(s.outputs[2],p.inputs['Metallic']); ro=s.outputs[1]
    else: v=N('ShaderNodeValue'); v.outputs[0].default_value=r; ro=v.outputs[0]
    if masks and m.get('kind') not in('glass',): ro=ma('ADD',ro,ma('MULTIPLY',sp.outputs[0],.22)); ro=ma('MAXIMUM',ma('MULTIPLY',ro,ma('SUBTRACT',1.,ma('MULTIPLY',sp.outputs[1],.85))),.05)
    L(ro,p.inputs['Roughness'])
    if LMIMG is not None and m.get('kind')!='glass':
        uvn=N('ShaderNodeUVMap'); uvn.uv_map='lm'; li=N('ShaderNodeTexImage'); li.image=LMIMG; L(uvn.outputs[0],li.inputs[0]); e=mix('MULTIPLY',c,li.outputs[0],1.); L(e,p.inputs['Emission Color']); p.inputs['Emission Strength'].default_value=1.
    if m.get('nor'): nm=N('ShaderNodeNormalMap'); L(img(m['nor'],'Non-Color').outputs[0],nm.inputs['Color']); L(nm.outputs[0],p.inputs['Normal'])
    if m.get('kind')=='glass': p.inputs['Transmission Weight'].default_value=1.; p.inputs['IOR'].default_value=1.02
    return b
def mk_mesh(name,r,mats,lm=True):
    me=bpy.data.meshes.new(name); P=g2b(r['P']).astype(np.float32); F=r['F'].astype(np.int32); me.vertices.add(len(P)); me.vertices.foreach_set('co',P.ravel()); n=len(F); me.loops.add(n*3); me.polygons.add(n); me.loops.foreach_set('vertex_index',F.ravel()); me.polygons.foreach_set('loop_start',np.arange(0,n*3,3,dtype=np.int32)); me.polygons.foreach_set('loop_total',np.full(n,3,np.int32))
    fi=F.ravel(); u=me.uv_layers.new(name='uv'); u.data.foreach_set('uv',r['UV'][fi].astype(np.float32).ravel())
    if r.get('UV2') is not None and lm: u2=me.uv_layers.new(name='lm'); u2.data.foreach_set('uv',r['UV2'][fi].astype(np.float32).ravel())
    c=me.color_attributes.new('mask','FLOAT_COLOR','POINT'); c.data.foreach_set('color',np.c_[r.get('M',np.zeros((len(P),3))),np.ones(len(P))].astype(np.float32).ravel()); me.polygons.foreach_set('use_smooth',np.ones(n,bool)); 
    if 'mi' in r: me.polygons.foreach_set('material_index',r['mi'].astype(np.int32))
    [me.materials.append(m) for m in mats]; me.update(); me.normals_split_custom_set_from_vertices(g2b(r['N']).astype(np.float32)); o=bpy.data.objects.new(name,me); bpy.context.scene.collection.objects.link(o); return o
def mk_lights(sel=lambda l:True,gain=1.):
    out=[]
    for l in LIGHTS:
        if not sel(l): continue
        I=l['intensity']; ty=dict(point='POINT',spot='SPOT',rect='AREA')[l['type']]; d=bpy.data.lights.new(l['name'],ty); d.color=l['color']
        if ty=='AREA': d.shape='RECTANGLE'; d.size,d.size_y=l['size']; d.energy=I*l['size'][0]*l['size'][1]*math.pi*gain
        else: d.energy=4*math.pi*I*gain; d.shadow_soft_size=.22 if l['group']==3 else .05
        if ty=='SPOT': d.spot_size=2*l['outer']; d.spot_blend=1-math.cos(0) if False else .6; d.shadow_soft_size=.6 if l['name'].startswith('day') else .1
        o=bpy.data.objects.new(l['name'],d); bpy.context.scene.collection.objects.link(o); z=-Vector(g2b(l.get('dir',(0,-1,0)))).normalized(); x=Vector(g2b(l.get('right',(1,0,0)))); x=(x-z*x.dot(z)).normalized() if abs(x.normalized().dot(z))<.99 else z.orthogonal().normalized(); y=z.cross(x); M=Matrix((x,y,z)).transposed().to_4x4(); M.translation=Vector(g2b(l['pos'])); o.matrix_world=M; out.append(o)
    return out
def camera(sh,s):
    c=bpy.data.cameras.new('c'); o=bpy.data.objects.new('c',c); s.collection.objects.link(o); y,p=sh['yaw'],sh['pitch']; f=np.array([-math.sin(y)*math.cos(p),math.sin(p),-math.cos(y)*math.cos(p)]); o.location=g2b(sh['pos']); o.rotation_mode='QUATERNION'; o.rotation_quaternion=Vector(g2b(f)).to_track_quat('-Z','Y'); c.sensor_fit='HORIZONTAL'; c.angle=2*math.atan(math.tan(math.radians(sh['fov'])/2)*16/10) ; c.clip_start=.03; s.camera=o; return o
def load(simple=False,lm=True):
    d=pickle.load(open(f'{W}/geo_baked.pkl' if '--lm' in sys.argv or '--baked' in sys.argv else f'{W}/geo.pkl','rb')); mats={}; obs=[]
    for (g,m),r in d['res'].items():
        if m not in mats: mats[m]=mk_mat(m,simple)
        obs.append(mk_mesh(f'{g}.{m}',r,[mats[m]],lm))
    if os.path.exists(f'{W}/dress.pkl') and '--nodress' not in sys.argv:
        q=pickle.load(open(f'{W}/dress.pkl','rb'))
        MATS.update(q['mats'])
        for k,ins in q['scans'].items():
            before=set(bpy.data.objects); bpy.ops.import_scene.gltf(filepath=f'{W}/glb_inst/{k}.glb'); new=[o for o in bpy.data.objects if o not in before]; 
            for o in new:
                if o.type!='MESH': continue
                for M in ins: C=np.array([[1,0,0,0],[0,0,-1,0],[0,1,0,0],[0,0,0,1.]]); x=bpy.data.objects.new(k,o.data); bpy.context.scene.collection.objects.link(x); x.matrix_world=Matrix((C@np.asarray(M)@np.linalg.inv(C)).tolist()); x['dress']=1
                o.hide_render=True
        for k,ins in q['inst'].items():
            for (g,m),r in q['res'][k].items():
                if m not in mats: mats[m]=mk_mat(m,simple)
                me=mk_mesh(f'd_{k}.{m}',r,[mats[m]],False); bpy.context.scene.collection.objects.unlink(me)
                for M in ins: o=bpy.data.objects.new(me.name,me.data); bpy.context.scene.collection.objects.link(o); C=np.array([[1,0,0,0],[0,0,-1,0],[0,1,0,0],[0,0,0,1.]]); o.matrix_world=Matrix((C@np.asarray(M)@np.linalg.inv(C)).tolist()); o['dress']=1; obs.append(o)
    return obs,mats
if __name__=='__main__':
    s=reset(); LM='--lm' in sys.argv
    if LM:  # runtime look-alike: albedo*lightmap + direct of realtime lights only
        a=sum(np.load(f).astype(np.float32) for f in sorted(glob.glob(f'{W}/lm_g*.npy'))); h=a.shape[0]; LMIMG=bpy.data.images.new('lmsum',h,h,float_buffer=True,is_data=True); LMIMG.pixels.foreach_set(np.concatenate([a,np.ones((h,h,1),np.float32)],-1).ravel()); LMIMG.update(); LMIMG.pack()
    load('--simple' in sys.argv); w=arg('--w',960); s.render.resolution_x=w; s.render.resolution_y=int(w*10/16); s.cycles.samples=arg('--spp',40); s.cycles.use_denoising=True; s.cycles.max_bounces=5; s.cycles.sample_clamp_indirect=6; s.render.image_settings.file_format='JPEG'; s.render.image_settings.quality=90; s.view_settings.exposure=arg('--ev',1.5); s.render.use_persistent_data=True
    if not LM: s.world.use_nodes=True; bg=s.world.node_tree.nodes['Background']; bg.inputs[0].default_value=(*[c/5.4 for c in MATS['sky']['emit']],1); bg.inputs[1].default_value=5.4
    if '--clay' in sys.argv: s.world.use_nodes=True; s.world.node_tree.nodes['Background'].inputs[1].default_value=.5; [bpy.context.scene.collection.objects.link(o) for o in []]
    mk_lights((lambda l:l['realtime']) if LM else (lambda l:True))
    if LM: s.cycles.max_bounces=0
    if '--fill' in sys.argv:
        for z in range(-34,38,9): d=bpy.data.lights.new('f','POINT'); d.energy=600; d.shadow_soft_size=.5; o=bpy.data.objects.new('f',d); o.location=(0,-z,3.6); s.collection.objects.link(o)
    if '--exr' in sys.argv: s.render.image_settings.file_format='OPEN_EXR'; s.render.image_settings.color_depth='32'; s.cycles.max_bounces=0 if LM else 12; s.cycles.diffuse_bounces=0 if LM else 12; s.cycles.sample_clamp_indirect=0   # scene-linear, for measuring
    want=sys.argv[1].split(',')
    for sh in SHOTS:
        if want!=['all'] and sh['name'] not in want: continue
        camera(sh,s); s.render.filepath=f"{arg('--out',W+'/r_')}{sh['name']}"+('.exr' if '--exr' in sys.argv else '.jpg'); bpy.ops.render.render(write_still=True)
