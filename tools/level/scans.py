"""photogrammetry rubble (CC-BY, matousekfoto) → levelled, decimated raw GLBs in work/level/glb_inst/rub_*.glb"""
import bpy,sys,os,json; import numpy as np; from mathutils import Matrix,Vector
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__))); from lib import W,ROOT
S=dict(bricks=('f76f6ec4e06f4e5d9e1f7273a5bff619',16000,3.0),stones=('3f161258ebde4bd8afc98e57c9e06890',20000,4.2),mixed=('90da4fea10344039af1524951f907342',20000,4.6),slabs=('f08a177759244ed4a944f61b1622c7c2',22000,4.2),chunks=('0d654a6e33624665ad20c5191f5d9d95',9000,None)); os.makedirs(f'{W}/glb_inst',exist_ok=True); info={}
for n,(u,tr,size) in S.items():
    if len(sys.argv)>1 and n not in sys.argv[1:]: continue
    bpy.ops.wm.read_factory_settings(use_empty=True); bpy.ops.import_scene.gltf(filepath=f'{ROOT}/work/src/objaverse/{u}/{u}.glb'); ms=[o for o in bpy.data.objects if o.type=='MESH']
    for o in ms: o.select_set(True)
    bpy.context.view_layer.objects.active=ms[0]; bpy.ops.object.join() if len(ms)>1 else None; o=bpy.context.object; bpy.ops.object.parent_clear(type='CLEAR_KEEP_TRANSFORM'); bpy.ops.object.transform_apply(location=True,rotation=True,scale=True); me=o.data
    bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT'); bpy.ops.mesh.remove_doubles(threshold=1e-4); bpy.ops.object.mode_set(mode='OBJECT')
    P=np.empty(len(me.vertices)*3); me.vertices.foreach_get('co',P); P=P.reshape(-1,3); E=np.empty(len(me.edges)*2,int); me.edges.foreach_get('vertices',E); le=np.empty(len(me.loops),int); me.loops.foreach_get('edge_index',le); c=np.bincount(le,minlength=len(me.edges)); b=np.unique(E.reshape(-1,2)[c==1])
    if n!='chunks' and len(b)>50:
        q=P[b]; m=np.median(q,0)
        for _ in range(6): d=q-m; w=np.linalg.svd(d,full_matrices=False)[2][2]; r=abs(d@w); q=q[r<=np.quantile(r,.85)]; m=q.mean(0)
        if (P.mean(0)-m)@w<0: w=-w
        print('LEVEL',n,w,len(b)); R=Vector(w).rotation_difference(Vector((0,0,1))).to_matrix().to_4x4() if w[2]>.3 else Matrix.Identity(4); me.transform(R)
    me.vertices.foreach_get('co',P.ravel()) if False else None; P=np.array([v.co for v in me.vertices]); lo,hi=np.quantile(P,.01,0),np.quantile(P,.99,0); k=size/max(hi[0]-lo[0],hi[1]-lo[1]) if size else 1.; z0=np.quantile(P[:,2],.04); me.transform(Matrix.Diagonal((k,k,k,1))@Matrix.Translation(-Vector(((lo[0]+hi[0])/2,(lo[1]+hi[1])/2,z0))))
    d=o.modifiers.new('d','DECIMATE'); d.ratio=min(1,tr/len(me.polygons)); bpy.ops.object.modifier_apply(modifier='d')
    if n=='chunks':
        bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT'); bpy.ops.mesh.separate(type='LOOSE'); bpy.ops.object.mode_set(mode='OBJECT'); L=sorted([x for x in bpy.data.objects if x.type=='MESH'],key=lambda x:-len(x.data.polygons)); obs=L[:4]; [bpy.data.objects.remove(x) for x in L[4:]]
    else: obs=[o]
    for i,x in enumerate(obs):
        nm=n+(str(i) if n=='chunks' else '')
        if n=='chunks': Q=np.array([v.co for v in x.data.vertices]); a,b_=Q.min(0),Q.max(0); x.data.transform(Matrix.Translation(-Vector(((a[0]+b_[0])/2,(a[1]+b_[1])/2,a[2]+.04))))
        for m in x.data.materials: m['surface']='concrete'; m['kind']='arch'; m['detail']=True; m['grime']=.2; m.name='concrete.'+nm; bs=next((q for q in m.node_tree.nodes if q.type=='BSDF_PRINCIPLED'),None); bs and setattr(bs.inputs['Metallic'],'default_value',0.); (bs and not bs.inputs['Roughness'].is_linked) and setattr(bs.inputs['Roughness'],'default_value',.9)
        for im in bpy.data.images:
            if max(im.size)>2048: im.scale(2048,2048)
        [setattr(p,'use_smooth',True) for p in x.data.polygons]; bpy.ops.object.select_all(action='DESELECT'); x.select_set(True); bpy.ops.export_scene.gltf(filepath=f'{W}/glb_inst/rub_{nm}.glb',use_selection=True,export_extras=True,export_tangents=True,export_image_format='JPEG',export_yup=True); Q=np.array([v.co for v in x.data.vertices]); print('SCAN',nm,len(x.data.polygons),Q.min(0).round(2),Q.max(0).round(2))
