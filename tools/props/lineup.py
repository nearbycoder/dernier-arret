"""lineup.py out_prefix [regex] — true-scale line-ups (ortho, 1.8 m figure + 1 m grid) of all built props; several rows/page"""
import bpy,sys,os,json,math,re,glob
from mathutils import Vector,Matrix
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__))); from lib import *
pre=sys.argv[1]; rx=sys.argv[2] if len(sys.argv)>2 else '.'
ms={os.path.basename(f)[:-5]:json.load(open(f)) for f in glob.glob(META+'/*.json')}; D={n:[m['max'][k]-m['min'][k] for k in range(3)] for n,m in ms.items() if re.search(rx,n) and os.path.exists(f'{OUT}/{n}.glb')}
big=[n for n in sorted(D,key=lambda n:-max(D[n])) if max(D[n])>.55]; small=[n for n in sorted(D,key=lambda n:-max(D[n])) if max(D[n])<=.55]
def page(names,f,W,gap,ref):
    reset(); s=bpy.context.scene; s.render.engine='BLENDER_EEVEE'; s.eevee.taa_render_samples=12; s.render.image_settings.file_format='JPEG'; s.view_settings.view_transform='AgX'
    w=bpy.data.worlds.new('w'); s.world=w; w.use_nodes=True; w.node_tree.nodes['Background'].inputs[0].default_value=(.5,.55,.6,1); w.node_tree.nodes['Background'].inputs[1].default_value=.6
    l=bpy.data.objects.new('l',bpy.data.lights.new('l','SUN')); l.data.energy=3; l.rotation_euler=(.8,.25,.7); s.collection.objects.link(l)
    x=ref*.5; y=0; rd=0; rows=[]; pos=[]; lab=[]
    for n in names:
        d=D[n]
        if x+d[0]>W and x>ref: y+=rd+gap*2.2; rows.append(rd); x=0; rd=0
        pos.append((n,x+d[0]/2,-(y+d[2]/2))); x+=d[0]+gap; rd=max(rd,d[2]+d[1]*1.0)
    y+=rd
    for n,px,py in pos:
        old=set(bpy.data.objects); bpy.ops.import_scene.gltf(filepath=f'{OUT}/{n}.glb'); new=[o for o in bpy.data.objects if o not in old]; m=ms[n]; c=((m['max'][0]+m['min'][0])/2,-(m['max'][2]+m['min'][2])/2)
        for o in new:
            if o.type=='MESH':
                for ca in o.data.color_attributes: ca.data.foreach_set('color',[1.0]*(4*len(ca.data)))
            if o.parent is None: o.location+=Vector((px-c[0],py-c[1],-m['min'][1]))
        for i in bpy.data.images:
            if i.size[0]>512: i.scale(512,512)
    if ref>.5: # 1.8 m figure
        for a,b,r in(((0,0,0),(0,0,1.5),.17),((0,0,1.55),(0,0,1.8),.11)): bpy.ops.mesh.primitive_cylinder_add(radius=r,depth=b[2]-a[2],location=(0,0,(a[2]+b[2])/2))
    else: bpy.ops.mesh.primitive_cube_add(size=1,location=(0,0,.05)); bpy.context.object.scale=(.1,.1,.1)
    bpy.ops.mesh.primitive_plane_add(size=80); fl=bpy.context.object; mt=bpy.data.materials.new('f'); mt.use_nodes=True; b=mt.node_tree.nodes['Principled BSDF']; ck=N(mt.node_tree,'ShaderNodeTexChecker'); g=N(mt.node_tree,'ShaderNodeNewGeometry'); mt.node_tree.links.new(g.outputs['Position'],ck.inputs[0]); ck.inputs['Scale'].default_value=1. if ref>.5 else 10.; ck.inputs[1].default_value=(.09,.09,.09,1); ck.inputs[2].default_value=(.14,.14,.14,1); mt.node_tree.links.new(ck.outputs[0],b.inputs['Base Color']); fl.data.materials.append(mt); fl.location.z=-.001
    cam=bpy.data.objects.new('c',bpy.data.cameras.new('c')); s.collection.objects.link(cam); s.camera=cam; cam.data.type='ORTHO'; p=math.radians(40); d=Vector((0,-math.cos(p),math.sin(p))); H=y*math.sin(p)+2.3*(ref if ref>.5 else .3); wd=W+ref*1.2; cam.data.ortho_scale=max(wd,H); s.render.resolution_x=1500; s.render.resolution_y=int(1500*H/wd); cam.data.sensor_fit='HORIZONTAL'; cam.data.ortho_scale=wd; cam.location=Vector((W/2-ref*.3,-y/2,.35*ref))+d*40; cam.rotation_euler=(-d).to_track_quat('-Z','Y').to_euler(); s.render.filepath=f; bpy.ops.render.render(write_still=True)
    from bpy_extras.object_utils import world_to_camera_view as wc; from PIL import Image,ImageDraw
    im=Image.open(f); dr=ImageDraw.Draw(im)
    for n,px,py in pos: q=wc(s,cam,Vector((px-D[n][0]/2,py-D[n][2]/2-gap*.3,0))); dr.text((q.x*im.width,(1-q.y)*im.height),n,fill=(255,230,80))
    im.save(f,quality=90); print('SAVED',f,im.size)
k=0
for L,W,g,ref,per in((big,14,.22,1.,48),(small,3.4,.06,.2,80)):
    for i in range(0,len(L),per): page(L[i:i+per],f'{pre}_{k}.jpg',W,g,ref); k+=1
