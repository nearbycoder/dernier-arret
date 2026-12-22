"""scout.py <listfile> <outdir> — quick EEVEE thumbs of source objaverse glbs + stats json."""
import bpy,sys,os,json,math,time
from mathutils import Vector
L,O=sys.argv[-2:]; os.makedirs(O,exist_ok=True)
stats={}
SF=O+'/stats.json'
if os.path.exists(SF): stats=json.load(open(SF))
def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True); s=bpy.context.scene
    s.render.engine='BLENDER_EEVEE'; s.eevee.taa_render_samples=8
    s.render.resolution_x=s.render.resolution_y=256; s.render.image_settings.file_format='JPEG'
    w=bpy.data.worlds.new('w'); s.world=w; w.use_nodes=True; w.node_tree.nodes['Background'].inputs[0].default_value=(.75,.8,.9,1); w.node_tree.nodes['Background'].inputs[1].default_value=.8
    l=bpy.data.objects.new('l',bpy.data.lights.new('l','SUN')); l.data.energy=3; l.rotation_euler=(.7,.2,.6); s.collection.objects.link(l)
    s.view_settings.view_transform='AgX'
    return s
for u in open(L).read().split():
    f=f'work/src/objaverse/{u}/{u}.glb'
    if len(u)<32:
        import glob; f=(glob.glob(f'work/src/polyhaven/{u}/*.gltf') or ['-'])[0]
    o=f'{O}/{u}.jpg'
    if not os.path.exists(f) or os.path.exists(o): continue
    t=time.time(); s=reset()
    try:
        bpy.ops.import_scene.gltf(filepath=f)
        ms=[x for x in bpy.data.objects if x.type=='MESH']; bpy.context.view_layer.update()
        P=[x.matrix_world@Vector(c) for x in ms for c in x.bound_box]
        lo=Vector([min(p[i] for p in P) for i in range(3)]); hi=Vector([max(p[i] for p in P) for i in range(3)]); c=(lo+hi)/2; r=(hi-lo).length/2 or 1
        cam=bpy.data.objects.new('c',bpy.data.cameras.new('c')); s.collection.objects.link(cam); s.camera=cam
        cam.data.type='ORTHO'; cam.data.ortho_scale=r*1.75; cam.data.clip_end=r*20; cam.data.clip_start=r*.01
        d=Vector((.7,-1,.65)).normalized(); cam.location=c+d*r*4; cam.rotation_euler=(-d).to_track_quat('-Z','Y').to_euler()
        s.render.filepath=os.path.abspath(o); bpy.ops.render.render(write_still=True)
        stats[u]={'dim':[round(v,3) for v in hi-lo],'tris':sum(len(m.data.loop_triangles) or sum(len(p.vertices)-2 for p in m.data.polygons) if len(m.data.polygons)<300000 else len(m.data.polygons) for m in ms),'meshes':[[m.name,len(m.data.polygons)] for m in ms][:40],'imgs':[[i.name[:30],*i.size] for i in bpy.data.images][:12]}
        json.dump(stats,open(SF,'w'))
    except Exception as e: print('ERR',u,e)
    print(u,round(time.time()-t,1),flush=True)
