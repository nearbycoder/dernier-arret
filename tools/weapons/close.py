"""close.py out.png key:frame:cx,cy,cz:px,py,pz:fov ... — close-up EEVEE renders tiled 2 wide"""
import bpy,sys,os,math
from mathutils import Vector
from PIL import Image
exec(open('tools/weapons/sheet.py').read().split("k=sys.argv[1]")[0])
out=sys.argv[1]; ims=[]
for spec in sys.argv[2:]:
    k,f,c,t,fov=spec.split(':'); c=[float(x) for x in c.split(',')]; t=[float(x) for x in t.split(',')]
    bpy.ops.wm.read_factory_settings(use_empty=True); sc=bpy.context.scene; sc.render.fps=30
    p=f'work/src/objaverse/{U[k]}/{U[k]}.glb' if k in U else k
    bpy.ops.import_scene.gltf(filepath=p)
    for o in list(bpy.data.objects):
        if o.name.startswith('Icosphere'): bpy.data.objects.remove(o)
    cam=bpy.data.cameras.new('c'); co=bpy.data.objects.new('c',cam); sc.collection.objects.link(co); sc.camera=co
    cam.angle=math.radians(float(fov)); cam.clip_start=.01; cam.clip_end=1000
    co.location=Vector(c); co.rotation_euler=(Vector(t)-co.location).to_track_quat('-Z','Y').to_euler()
    w=bpy.data.worlds.new('w'); sc.world=w; w.use_nodes=True; w.node_tree.nodes['Background'].inputs[0].default_value=(.3,.33,.36,1)
    sun=bpy.data.lights.new('s','SUN'); sun.energy=4; so=bpy.data.objects.new('s',sun); so.rotation_euler=(.7,.7,.4); sc.collection.objects.link(so)
    sc.render.engine='BLENDER_EEVEE'; sc.eevee.taa_render_samples=32; sc.render.resolution_x=800; sc.render.resolution_y=560
    sc.frame_set(int(f)); sc.render.filepath=os.path.abspath('work/weapons/_c.png'); bpy.ops.render.render(write_still=True); ims.append(Image.open(sc.render.filepath).convert('RGB').copy())
S=Image.new('RGB',(1600,560*((len(ims)+1)//2)))
for i,im in enumerate(ims): S.paste(im,((i%2)*800,(i//2)*560))
S.save(out)
