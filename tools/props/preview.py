"""preview.py out.jpg cols cell name... — EEVEE contact sheet of work/props/out glbs on a dim concrete floor with 1.8 m reference in the corner of each tile"""
import bpy,sys,os,json,math,subprocess
from mathutils import Vector
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__))); from lib import *
out,cols,cell=sys.argv[1],int(sys.argv[2]),int(sys.argv[3]); names=sys.argv[4:]; T=ROOT+'/work/props/render/t'; os.makedirs(T,exist_ok=True); fs=[]
reset(); s=bpy.context.scene; s.render.engine='BLENDER_EEVEE'; s.eevee.taa_render_samples=16; s.render.resolution_x=s.render.resolution_y=cell; s.render.image_settings.file_format='JPEG'; s.render.image_settings.quality=92; s.eevee.use_raytracing=False
w=bpy.data.worlds.new('w'); s.world=w; w.use_nodes=True; w.node_tree.nodes['Background'].inputs[0].default_value=(.5,.55,.6,1); w.node_tree.nodes['Background'].inputs[1].default_value=.5
l=bpy.data.objects.new('l',bpy.data.lights.new('l','SUN')); l.data.energy=3; l.data.angle=.1; l.rotation_euler=(.8,.25,.7); s.collection.objects.link(l); s.view_settings.view_transform='AgX'
bpy.ops.mesh.primitive_plane_add(size=60); fl=bpy.context.object; m=bpy.data.materials.new('f'); m.use_nodes=True; b=m.node_tree.nodes['Principled BSDF']; b.inputs['Roughness'].default_value=.8; ck=N(m.node_tree,'ShaderNodeTexChecker'); ck.inputs['Scale'].default_value=60; ck.inputs[1].default_value=(.10,.10,.10,1); ck.inputs[2].default_value=(.13,.13,.13,1); m.node_tree.links.new(ck.outputs[0],b.inputs['Base Color']); fl.data.materials.append(m)
cam=bpy.data.objects.new('c',bpy.data.cameras.new('c')); s.collection.objects.link(cam); s.camera=cam; cam.data.lens=60
yaw=float(os.environ.get('YAW','35')); pit=float(os.environ.get('PITCH','24'))
for n in names:
    g=f'{OUT}/{n}.glb'
    if not os.path.exists(g): print('missing',n); continue
    old=set(bpy.data.objects); bpy.ops.import_scene.gltf(filepath=g); new=[o for o in bpy.data.objects if o not in old]; bpy.context.view_layer.update()
    for o in new:
        if o.type=='MESH':
            for ca in o.data.color_attributes: ca.data.foreach_set('color_srgb' if 0 else 'color',[1.0]*(4*len(ca.data)))
    P=[o.matrix_world@Vector(c) for o in new if o.type=='MESH' for c in o.bound_box]; lo=Vector([min(p[i] for p in P) for i in range(3)]); hi=Vector([max(p[i] for p in P) for i in range(3)]); c=(lo+hi)/2; r=(hi-lo).length/2
    d=Vector((math.sin(math.radians(yaw))*math.cos(math.radians(pit)),-math.cos(math.radians(yaw))*math.cos(math.radians(pit)),math.sin(math.radians(pit)))); D=r/math.tan(cam.data.angle/2)*1.05; cam.location=c+d*D; cam.data.clip_start=D*.02; cam.rotation_euler=(-d).to_track_quat('-Z','Y').to_euler()
    f=f'{T}/{n}.jpg'; s.render.filepath=f; bpy.ops.render.render(write_still=True); fs.append(f)
    for o in new: bpy.data.objects.remove(o,do_unlink=True)
from PIL import Image,ImageDraw
rows=(len(fs)+cols-1)//cols; im=Image.new('RGB',(cols*cell,rows*(cell+14))); d=ImageDraw.Draw(im)
for i,f in enumerate(fs):
    n=os.path.basename(f)[:-4]; j=json.load(open(f'{META}/{n}.json')); e=[round(j['max'][k]-j['min'][k],2) for k in range(3)]; x,y=(i%cols)*cell,(i//cols)*(cell+14); im.paste(Image.open(f),(x,y)); d.text((x+2,y+cell+1),f"{n} {e[0]}x{e[1]}x{e[2]} {j['tris']}t",fill=(255,230,90))
im.save(out,quality=90)
