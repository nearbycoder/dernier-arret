"""Prop pipeline library (Blender 5.3 bpy). All geometry Z-up in Blender metres."""
import bpy,bmesh,os,sys,json,math,re,glob,time,subprocess
import numpy as np
from mathutils import Vector,Matrix,Euler,kdtree
ROOT=os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUT=ROOT+'/work/props/out'; META=ROOT+'/work/props/meta'; PUB=ROOT+'/public/assets/props'
for d in(OUT,META,PUB): os.makedirs(d,exist_ok=True)
def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True); s=bpy.context.scene; s.render.engine='CYCLES'
    p=bpy.context.preferences.addons.get('cycles')
    if not p: bpy.ops.preferences.addon_enable(module='cycles'); p=bpy.context.preferences.addons['cycles']
    p.preferences.compute_device_type='METAL'; p.preferences.kernel_optimization_level='OFF'; p.preferences.get_devices()
    for d in p.preferences.devices: d.use=d.type=='METAL'
    s.cycles.device=os.environ.get('DEV','CPU'); s.render.threads_mode='FIXED'; s.render.threads=2; s.cycles.samples=1; s.cycles.use_denoising=False; return s
def act(o,sel=None):
    bpy.context.view_layer.update()
    for x in list(bpy.context.view_layer.objects):
        if x: x.select_set(False)
    for x in (sel or [o]): x.select_set(True)
    bpy.context.view_layer.objects.active=o
def path(src):
    k,i=src.split(':',1)
    if k=='ph': return glob.glob(f'{ROOT}/work/src/polyhaven/{i}/*.gltf')[0]
    if k=='ob':
        g=[d for d in os.listdir(ROOT+'/work/src/objaverse') if d.startswith(i)]; return f'{ROOT}/work/src/objaverse/{g[0]}/{g[0]}.glb'
def load(src,inc=None,exc=None):
    old=set(bpy.data.objects); bpy.ops.import_scene.gltf(filepath=path(src)); bpy.context.view_layer.update()
    new=[o for o in bpy.data.objects if o not in old]; ms=[]
    for o in new:
        if o.type!='MESH': continue
        if (inc and not re.search(inc,o.name)) or (exc and re.search(exc,o.name)): continue
        ms.append(o)
    for o in ms:
        m=o.matrix_world.copy(); o.parent=None
        if o.data.users>1: o.data=o.data.copy()
        cn=o.data.attributes.get('custom_normal')
        if cn and len(o.data.polygons)>6000: o.data.attributes.remove(cn); o.data.polygons.foreach_set('use_smooth',[True]*len(o.data.polygons)); o.data.set_sharp_from_angle(angle=.9)   # custom normals make every bmesh edit crawl
        if o.data.shape_keys: o.shape_key_clear()
        for md in list(o.modifiers): o.modifiers.remove(md)
        o.data.transform(m); 
        if m.determinant()<0: o.data.flip_normals()
        o.matrix_world=Matrix.Identity(4)
    for o in new:
        if o not in ms: bpy.data.objects.remove(o,do_unlink=True)
    return ms
def join(ms,name='obj'):
    if not ms: raise Exception('no meshes')
    # unify UV layer names so join keeps them
    for o in ms:
        ul=o.data.uv_layers
        while len(ul)>1: ul.remove(ul[-1])
        if ul: ul[0].name='UVMap'
        while o.data.color_attributes: o.data.color_attributes.remove(o.data.color_attributes[0])
    act(ms[0],ms)
    if len(ms)>1: bpy.ops.object.join()
    o=bpy.context.view_layer.objects.active; o.name=o.data.name=name; return o
def V(o):
    a=np.empty(len(o.data.vertices)*3,np.float32); o.data.vertices.foreach_get('co',a); return a.reshape(-1,3)
def setV(o,a): o.data.vertices.foreach_set('co',np.asarray(a,np.float32).ravel()); o.data.update()
def tris(o): return len(o.data.polygons) if False else int(sum(np.array(_lt(o))-2))
def _lt(o): a=np.empty(len(o.data.polygons),np.int32); o.data.polygons.foreach_get('loop_total',a); return a
def weld(o,d=1e-5):
    act(o); bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT'); bpy.ops.mesh.remove_doubles(threshold=d*max(np.ptp(V(o),axis=0))); bpy.ops.object.mode_set(mode='OBJECT')
def xf(o,m): o.data.transform(m); o.data.update()
def rot(o,x=0,y=0,z=0): xf(o,Euler([math.radians(v) for v in(x,y,z)]).to_matrix().to_4x4())
def scale_to(o,axis,size):
    a=V(o); e=np.ptp(a,axis=0); d=max(e) if axis=='l' else e['xyz'.index(axis)]; xf(o,Matrix.Scale(size/d,4))
def ground(o,pct=0.0,center=True):
    a=V(o); z=np.percentile(a[:,2],pct) if pct else a[:,2].min(); c=(a.min(0)+a.max(0))/2
    xf(o,Matrix.Translation((-c[0] if center else 0,-c[1] if center else 0,-z)))
def loose_parts(o,min_tris=8,merge=0.0):
    """split into spatially clustered loose parts → objects (largest first)"""
    act(o); bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT'); bpy.ops.mesh.remove_doubles(threshold=1e-6); bpy.ops.mesh.separate(type='LOOSE'); bpy.ops.object.mode_set(mode='OBJECT')
    ps=[x for x in bpy.context.selected_objects if x.type=='MESH']; B=[(V(p).min(0)-merge,V(p).max(0)+merge) for p in ps]; g=list(range(len(ps)))
    def f(i):
        while g[i]!=i: g[i]=g[g[i]]; i=g[i]
        return i
    for i in range(len(ps)):
        for j in range(i):
            if (B[i][0]<=B[j][1]).all() and (B[j][0]<=B[i][1]).all(): g[f(i)]=f(j)
    G={}
    for i,p in enumerate(ps): G.setdefault(f(i),[]).append(p)
    r=[join(v,o.name+f'_{n}') for n,v in enumerate(G.values())]; r=[x for x in r if tris(x)>=min_tris or bpy.data.objects.remove(x)]
    r.sort(key=lambda x:-np.prod(np.ptp(V(x),axis=0)+1e-4)); return r
def decimate(o,n):
    t=tris(o)
    if t<=n*1.05: return
    for _ in range(3):
        m=o.modifiers.new('d','DECIMATE'); m.ratio=n/tris(o); m.use_collapse_triangulate=True; act(o); bpy.ops.object.modifier_apply(modifier='d')
        if tris(o)<=n*1.1: break
def clean(o):
    bm=bmesh.new(); bm.from_mesh(o.data); bmesh.ops.dissolve_degenerate(bm,dist=1e-6,edges=bm.edges[:]); loose=[v for v in bm.verts if not v.link_faces]; bmesh.ops.delete(bm,geom=loose,context='VERTS'); bm.to_mesh(o.data); bm.free()
def crop(o,fn):
    """keep faces whose centre satisfies fn(xyz array)->bool mask"""
    n=len(o.data.polygons); c=np.empty(n*3,np.float32); o.data.polygons.foreach_get('center',c); keep=fn(c.reshape(-1,3))
    bm=bmesh.new(); bm.from_mesh(o.data); bm.faces.ensure_lookup_table(); bmesh.ops.delete(bm,geom=[bm.faces[i] for i in np.nonzero(~keep)[0]],context='FACES'); bm.to_mesh(o.data); bm.free(); o.data.update()
def biggest_island(o,keep=1):
    ps=loose_parts(o,1); ps.sort(key=lambda p:-tris(p))
    for p in ps[keep:]: bpy.data.objects.remove(p)
    return join(ps[:keep],'main') if keep>1 else ps[0]
def skirt(o,falloff,depth=.05):
    """push open border of a ground scan under the floor so piles never float"""
    from scipy.spatial import cKDTree
    a=V(o); ne=len(o.data.edges); ed=np.empty(ne*2,np.int32); o.data.edges.foreach_get('vertices',ed); ed=ed.reshape(-1,2)
    le=np.empty(len(o.data.loops),np.int32); o.data.loops.foreach_get('edge_index',le); cnt=np.bincount(le,minlength=ne); be=ed[cnt==1]
    if not len(be): return
    B=np.unique(be); c=(a.min(0)+a.max(0))/2; e=np.ptp(a,axis=0)/2; q=(a[B]-c)/e
    # outer boundary only: farthest per angular sector, ±15 %
    ang=((np.arctan2(q[:,1],q[:,0])+math.pi)/(2*math.pi)*72).astype(int)%72; r=np.hypot(q[:,0],q[:,1]); R=np.zeros(72); np.maximum.at(R,ang,r); B=B[r>R[ang]*.85]
    d,_=cKDTree(a[B][:,:2]).query(a[:,:2],distance_upper_bound=falloff); w=np.clip(1-np.minimum(d,falloff)/falloff,0,1); w=w*w*(3-2*w)
    a[:,2]=a[:,2]*(1-w)+np.minimum(a[:,2],-depth)*w; setV(o,a)
def smartuv(o,angle=66,margin=.003):
    while o.data.uv_layers: o.data.uv_layers.remove(o.data.uv_layers[0])
    o.data.uv_layers.new(name='UVMap'); act(o); bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.smart_project(angle_limit=math.radians(angle),island_margin=margin,area_weight=.3,scale_to_bounds=False); bpy.ops.object.mode_set(mode='OBJECT')
# ───────── materials
def N(nt,t,**k):
    n=nt.nodes.new(t)
    for a,b in k.items(): setattr(n,a,b)
    return n
def override(mat,mode,opt):
    """rewire material so its emission = channel. mode: color|orm"""
    nt=mat.node_tree; L=nt.links; out=next((n for n in nt.nodes if n.type=='OUTPUT_MATERIAL' and n.is_active_output),None) or N(nt,'ShaderNodeOutputMaterial'); bs=next((n for n in nt.nodes if n.type=='BSDF_PRINCIPLED'),None)
    em=nt.nodes.get('EMO') or N(nt,'ShaderNodeEmission',name='EMO')
    def src(sock,d):
        if bs is None: return None,d
        s=bs.inputs[sock]; return (s.links[0].from_socket if s.links else None),s.default_value
    ov={}
    for k,v in (opt.get('mats') or {}).items():
        if re.search(k,mat.name): ov=v
    if bs is None:   # unlit / emission material
        e=next((n for n in nt.nodes if n.type=='TEX_IMAGE'),None); cs=e.outputs[0] if e else None; cd=(.5,.5,.5,1); rs=None; rd=.8; ms=None; md=0
    else: cs,cd=src('Base Color',0); rs,rd=src('Roughness',0); ms,md=src('Metallic',0)
    if 'color' in ov: cs,cd=None,(*ov['color'],1)
    if 'rough' in ov: rs,rd=None,ov['rough']
    if 'metal' in ov: ms,md=None,ov['metal']
    # dust mask
    dust=opt.get('dust',.55); geo=N(nt,'ShaderNodeNewGeometry'); sx=N(nt,'ShaderNodeSeparateXYZ'); L.new(geo.outputs['Normal'],sx.inputs[0])
    tc=N(nt,'ShaderNodeNewGeometry'); nz=N(nt,'ShaderNodeTexNoise'); nz.inputs['Scale'].default_value=opt.get('dust_scale',9); nz.inputs['Detail'].default_value=6; L.new(tc.outputs['Position'],nz.inputs['Vector'])
    r1=N(nt,'ShaderNodeMapRange'); r1.inputs[1].default_value=.2; r1.inputs[2].default_value=1; L.new(sx.outputs[2],r1.inputs[0])
    r2=N(nt,'ShaderNodeMapRange'); r2.inputs[1].default_value=.32; r2.inputs[2].default_value=.72; r2.inputs[3].default_value=.25; L.new(nz.outputs[0],r2.inputs[0])
    m=N(nt,'ShaderNodeMath',operation='MULTIPLY'); L.new(r1.outputs[0],m.inputs[0]); L.new(r2.outputs[0],m.inputs[1]); m2=N(nt,'ShaderNodeMath',operation='MULTIPLY'); L.new(m.outputs[0],m2.inputs[0]); m2.inputs[1].default_value=dust
    if mode=='color':
        hs=N(nt,'ShaderNodeHueSaturation'); hs.inputs['Saturation'].default_value=opt.get('sat',.88); hs.inputs['Value'].default_value=opt.get('val',.9)
        if cs: L.new(cs,hs.inputs['Color'])
        else: hs.inputs['Color'].default_value=(cd[0],cd[1],cd[2],1)
        # overall grime darkening
        n3=N(nt,'ShaderNodeTexNoise'); n3.inputs['Scale'].default_value=opt.get('grime_scale',4); n3.inputs['Detail'].default_value=8; n3.inputs['Roughness'].default_value=.7; L.new(tc.outputs['Position'],n3.inputs['Vector'])
        r3=N(nt,'ShaderNodeMapRange'); r3.inputs[1].default_value=.35; r3.inputs[2].default_value=.7; r3.inputs[3].default_value=0; r3.inputs[4].default_value=opt.get('grime',.45); L.new(n3.outputs[0],r3.inputs[0])
        g=N(nt,'ShaderNodeMix',data_type='RGBA',blend_type='MULTIPLY'); L.new(r3.outputs[0],g.inputs[0]); L.new(hs.outputs[0],g.inputs[6]); g.inputs[7].default_value=(.42,.36,.29,1)
        mx=N(nt,'ShaderNodeMix',data_type='RGBA'); L.new(m2.outputs[0],mx.inputs[0]); L.new(g.outputs[2],mx.inputs[6]); mx.inputs[7].default_value=(*opt.get('dust_col',(.23,.205,.175)),1); L.new(mx.outputs[2],em.inputs[0])
    else:
        cb=N(nt,'ShaderNodeCombineColor'); cb.inputs[0].default_value=1
        ad=N(nt,'ShaderNodeMath',operation='ADD'); ad.use_clamp=True; ad.inputs[1].default_value=opt.get('rough_add',0)
        if rs: L.new(rs,ad.inputs[0])
        else: ad.inputs[0].default_value=rd
        mr=N(nt,'ShaderNodeMix',data_type='FLOAT'); L.new(m2.outputs[0],mr.inputs[0]); L.new(ad.outputs[0],mr.inputs[2]); mr.inputs[3].default_value=.92
        mm=N(nt,'ShaderNodeMix',data_type='FLOAT'); L.new(m2.outputs[0],mm.inputs[0]); mm.inputs[3].default_value=0
        if ms: L.new(ms,mm.inputs[2])
        else: mm.inputs[2].default_value=md
        L.new(mr.outputs[0],cb.inputs[1]); L.new(mm.outputs[0],cb.inputs[2]); L.new(cb.outputs[0],em.inputs[0])
    for l in list(out.inputs[0].links): L.remove(l)
    L.new(em.outputs[0],out.inputs[0]); out.inputs['Displacement'].links and L.remove(out.inputs['Displacement'].links[0])
    return bs
def restore(mat,bs):
    if bs: out=next(n for n in mat.node_tree.nodes if n.type=='OUTPUT_MATERIAL'); mat.node_tree.links.new(bs.outputs[0],out.inputs[0])
def ensure_mats(o):
    if not o.data.materials: m=bpy.data.materials.new('def'); m.use_nodes=True; o.data.materials.append(m)
    for i,m in enumerate(o.data.materials):
        if m is None: m=bpy.data.materials.new('def'); m.use_nodes=True; o.data.materials[i]=m
def img(name,s,noncolor,fill=(0,0,0,0)):
    i=bpy.data.images.new(name,s,s,alpha=True,float_buffer=False); i.colorspace_settings.name='Non-Color' if noncolor else 'sRGB'; i.generated_color=fill; return i
def bake(high,low,size,opt):
    """bake high(list)→low. low must have UVs. returns (base,orm,normal) images, assigns final material"""
    s=bpy.context.scene; own=high is None; hs=[low] if own else high
    for h in hs: ensure_mats(h)
    mats={m for h in hs for m in h.data.materials}; name=opt['name']
    B=img(name+'_base',size,False); O=img(name+'_orm',size,True); NM=img(name+'_nrm',size,True,(.5,.5,1,1)); hs2=max(256,size//2); A=img(name+'_ao',hs2,True,(1,1,1,1))
    if not own: bm=bpy.data.materials.new('bake'); bm.use_nodes=True; low.data.materials.clear(); low.data.materials.append(bm); tm=[bm]
    else: tm=list(mats)
    e=float(max(np.ptp(V(low),axis=0))); ext=opt.get('ext',.012)*e
    bk=s.render.bake; bk.use_selected_to_active=not own; bk.cage_extrusion=ext; bk.max_ray_distance=ext*opt.get('ray',3); bk.margin=max(4,size//64); bk.margin_type='EXTEND'; bk.normal_space='TANGENT'
    def run(kind,im,smp=1):
        for m in tm:
            nt=m.node_tree; n=nt.nodes.get('BK') or N(nt,'ShaderNodeTexImage',name='BK'); n.image=im
            for x in nt.nodes: x.select=False
            n.select=True; nt.nodes.active=n
        for h in hs: h.hide_render=False
        act(low,[low] if own else hs+[low]); s.cycles.samples=smp; bpy.ops.object.bake(type=kind)
    run('NORMAL',NM,2); 
    if opt.get('ao',1): s.world=s.world or bpy.data.worlds.new('w'); s.world.light_settings.distance=opt.get('ao_dist',e*.25); run('AO',A,16)
    for mode,im in(('color',B),('orm',O)):
        bs={m:override(m,mode,opt) for m in mats}; run('EMIT',im,2)
        for m,b in bs.items(): restore(m,b)
    px=lambda i:np.array(i.pixels[:],np.float32).reshape(size,size,4) if False else _px(i,size)
    b,o=px(B),px(O); a=_px(A,hs2)[...,0]
    if hs2!=size: from PIL import Image; a=np.asarray(Image.fromarray(a).resize((size,size),Image.BICUBIC),np.float32)
    a=a[...,None]
    if opt.get('ao',1):
        ao=a[...,0]; o[...,0]=np.clip(ao,0,1); k=opt.get('ao_col',.35); b[...,:3]*=(1-k+k*ao)[...,None]
    dl=opt.get('delight',0)
    if dl:
        from PIL import Image,ImageFilter
        l=b[...,:3]@np.array([.3,.6,.1],np.float32); im=Image.fromarray(np.uint8(np.clip(l,0,1)*255)).filter(ImageFilter.GaussianBlur(size/90)); L=np.asarray(im,np.float32)/255+.02; t=np.median(L); g=np.clip((t/L)**dl,.6,2.2); b[...,:3]=np.clip(b[...,:3]*g[...,None],0,1)
    if 'gain' in opt: b[...,:3]=np.clip(b[...,:3]*np.array(opt['gain'],np.float32),0,1)
    b[...,3]=1; o[...,3]=1; o[...,1]=np.clip(o[...,1],opt.get('rmin',.18),1)
    for i,p in((B,b),(O,o)): i.pixels.foreach_set(p.ravel()); i.update()
    for i in(B,O,NM): i.pack()
    m=bpy.data.materials.new(name); finalmat(m,B,O,NM,opt); low.data.materials.clear(); low.data.materials.append(m)
    for p in low.data.polygons: p.material_index=0
    return B,O,NM
def _px(i,s): a=np.empty(s*s*4,np.float32); i.pixels.foreach_get(a); return a.reshape(s,s,4)
def finalmat(m,B,O,NM,opt,alpha=None):
    m.use_nodes=True; nt=m.node_tree; L=nt.links; bs=next(n for n in nt.nodes if n.type=='BSDF_PRINCIPLED')
    t=N(nt,'ShaderNodeTexImage',image=B); L.new(t.outputs[0],bs.inputs['Base Color'])
    if alpha=='MASK':
        r=N(nt,'ShaderNodeMath',operation='GREATER_THAN'); r.inputs[1].default_value=.5; L.new(t.outputs[1],r.inputs[0]); L.new(r.outputs[0],bs.inputs['Alpha'])
    if O:
        t2=N(nt,'ShaderNodeTexImage',image=O); sp=N(nt,'ShaderNodeSeparateColor'); L.new(t2.outputs[0],sp.inputs[0]); L.new(sp.outputs[1],bs.inputs['Roughness']); L.new(sp.outputs[2],bs.inputs['Metallic'])
        g=bpy.data.node_groups.get('glTF Material Output')
        if not g: g=bpy.data.node_groups.new('glTF Material Output','ShaderNodeTree'); g.interface.new_socket('Occlusion',in_out='INPUT',socket_type='NodeSocketFloat')
        gn=N(nt,'ShaderNodeGroup'); gn.node_tree=g; L.new(sp.outputs[0],gn.inputs[0])
    else: bs.inputs['Roughness'].default_value=opt.get('rough',.8)
    if NM: t3=N(nt,'ShaderNodeTexImage',image=NM); nm=N(nt,'ShaderNodeNormalMap'); L.new(t3.outputs[0],nm.inputs[1]); L.new(nm.outputs[0],bs.inputs['Normal'])
    m.use_backface_culling=not opt.get('double',False)
    m['surface']=opt.get('surface','plastic'); m['kind']=opt.get('kind','default'); m['wetness']=float(opt.get('wetness',.1)); m['grime']=float(opt.get('matgrime',.25)); m['detail']=bool(opt.get('detail',False))
def masks(o,opt):
    a=V(o); h=max(1e-3,np.ptp(a[:,2])); g0=opt.get('vgrime',.3); low=np.clip(1-(a[:,2]-a[:,2].min())/min(h,.35),0,1)
    n=.5+.5*np.sin(a[:,0]*7.1+np.sin(a[:,1]*5.3)*2)*np.sin(a[:,1]*6.7+a[:,2]*9); r=np.clip(g0*(.5+.5*n)+low*.35,0,1); w=np.clip(low*.3*opt.get('vwet',1),0,1); d=np.full(len(a),opt.get('vdamage',.15))
    c=np.stack([r,w,d,np.ones(len(a))],-1).astype(np.float32); at=o.data.color_attributes.new('Color','FLOAT_COLOR','POINT'); at.data.foreach_set('color',c.ravel()); o.data.color_attributes.active_color=at; o.data.color_attributes.render_color_index=0
def shade(o,ang=40):
    act(o); bpy.ops.object.shade_smooth()
    if ang<180: bpy.ops.object.shade_smooth_by_angle(angle=math.radians(ang)); [bpy.ops.object.modifier_apply(modifier=m.name) for m in list(o.modifiers)]
def export(o,opt):
    n=opt['name']; o.name=o.data.name=n; act(o); a=V(o)
    if not o.data.color_attributes: masks(o,opt)
    f=f'{OUT}/{n}.glb'
    bpy.ops.export_scene.gltf(filepath=f,export_format='GLB',use_selection=True,export_yup=True,export_extras=True,export_tangents=True,export_image_format='AUTO',export_vertex_color='ACTIVE',export_all_vertex_colors=False,export_animations=False,export_materials='EXPORT')
    import importlib.util
    global _pk
    if '_pk' not in globals(): sp=importlib.util.spec_from_file_location('pack',ROOT+'/tools/pack.py'); _pk=importlib.util.module_from_spec(sp); sp.loader.exec_module(_pk)
    av=sys.argv; sys.argv=['pack.py',f,f'{PUB}/{n}.glb','--max',str(opt.get('size',1024)),'--tex-dir',ROOT+'/public/assets/tex']
    try: _pk.main()
    finally: sys.argv=av
    lo,hi=a.min(0),a.max(0)
    if not opt.get('nometa'): json.dump({'name':n,'min':[float(lo[0]),float(lo[2]),float(-hi[1])],'max':[float(hi[0]),float(hi[2]),float(-lo[1])],'tris':tris(o),'surface':opt.get('surface','plastic'),'src':opt.get('src'),'tex':opt.get('size',1024),'cls':opt.get('cls','med')},open(f'{META}/{n}.json','w'))
    print('OK',n,'tris',tris(o),'dim',(hi-lo).round(3),flush=True)
def finish(high,opt):
    """high: joined object at final scale/pose. decimate+uv+bake+export"""
    size=opt.get('size',1024); t=opt.get('tris',4000); e=float(max(np.ptp(V(high),axis=0)))
    if e>6.5: raise Exception(f'{opt["name"]} is {e:.1f} m: scale bug?')
    if not opt.get('hi') and opt['name'] not in ('generator','pram','bed_frame','tool_cart','storage_cart','medkit','gas_canister','ammo_crate','hospital_bed','accordion','bicycle','wheelchair'): t=min(t,300 if e<=.16 else 1500 if e<=.5 else 2500 if e<=1. else 4000 if e<=1.5 else 8000)   # lead's triangle budget
    shade_a=opt.get('smooth',40); ensure_mats(high)
    single=len({m for m in high.data.materials})==1 and high.data.uv_layers
    keep=opt.get('keepuv',single and opt.get('src','').startswith('ph'))
    if tris(high)<=t*1.05 and keep and single: low=high; hs=None
    else:
        low=high.copy(); low.data=high.data.copy(); bpy.context.collection.objects.link(low)
        if opt.get('weld',1): act(low); bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT'); bpy.ops.mesh.remove_doubles(threshold=1e-5*max(1,max(np.ptp(V(low),axis=0)))); bpy.ops.object.mode_set(mode='OBJECT')
        decimate(low,t); hs=[high]
        if not keep: clean(low); low.data.attributes.get('custom_normal') and low.data.attributes.remove(low.data.attributes['custom_normal']); shade(low,opt.get('smooth',70)); smartuv(low,opt.get('uvang',66),opt.get('uvm',.004))
    bake(hs,low,size,opt); export(low,opt); return low
