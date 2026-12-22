"""preview.py id out.png clip:frame[,frame..] ... [--cam x,y,z] [--look x,y,z] [--fov d] [--w px] [--n cols] [--cycles] — renders work/weapons/<id>.glb (game coords for cam)"""
import bpy,sys,os,math,argparse
from mathutils import Vector
from PIL import Image,ImageDraw
A=argparse.ArgumentParser(); A.add_argument('id'); A.add_argument('out'); A.add_argument('clips',nargs='+'); A.add_argument('--cam',default='-.03,.16,.36'); A.add_argument('--look',default='-.03,.02,-1'); A.add_argument('--fov',type=float,default=80); A.add_argument('--w',type=int,default=480); A.add_argument('--n',type=int,default=4); A.add_argument('--cycles',type=int,default=0); A.add_argument('--dark',action='store_true'); a=A.parse_args([x.replace('=-','=-') for x in sys.argv[1:]])
g2b=lambda v:Vector((v[0],-v[2],v[1])); V=lambda s:g2b([float(x) for x in s.split(',')])
bpy.ops.wm.read_factory_settings(use_empty=True); sc=bpy.context.scene; sc.render.fps=60
bpy.ops.import_scene.gltf(filepath=f'work/weapons/{a.id}.glb')
for o in list(bpy.data.objects):
    if o.name.startswith('Icosphere'): bpy.data.objects.remove(o)
cam=bpy.data.cameras.new('c'); co=bpy.data.objects.new('c',cam); sc.collection.objects.link(co); sc.camera=co; cam.angle=math.radians(a.fov); cam.clip_start=.01
co.location=V(a.cam); co.rotation_euler=(V(a.look)-co.location).to_track_quat('-Z','Y').to_euler()
w=bpy.data.worlds.new('w'); sc.world=w; w.use_nodes=True; w.node_tree.nodes['Background'].inputs[0].default_value=(.02,.025,.03,1) if a.dark else (.3,.33,.36,1)
def area(p,t,e,s,c): l=bpy.data.lights.new('l','AREA'); l.energy=e; l.size=s; l.color=c; o=bpy.data.objects.new('l',l); o.location=V(p); o.rotation_euler=(V(t)-o.location).to_track_quat('-Z','Y').to_euler(); sc.collection.objects.link(o)
area('-1.2,1.4,-.6','0,0,-.2',30,.7,(.85,.95,1)); area('1.3,.5,.3','0,0,-.2',10,.4,(1,.75,.5)); area('0,1.6,.9','0,0,-.2',10,1,(1,1,1))
if a.cycles: sc.render.engine='CYCLES'; sc.cycles.samples=a.cycles; sc.cycles.use_denoising=True; sc.cycles.device='GPU'; p=bpy.context.preferences.addons['cycles'].preferences; p.compute_device_type='METAL'; p.get_devices(); [setattr(d,'use',True) for d in p.devices]
else: sc.render.engine='BLENDER_EEVEE'; sc.eevee.taa_render_samples=16
sc.view_settings.view_transform='AgX'
sc.render.resolution_x=a.w; sc.render.resolution_y=int(a.w*.625); ims=[]
for cs in a.clips:
    c,fs=cs.split(':'); 
    for o in bpy.data.objects:
        if o.animation_data:
            o.animation_data.action=None
            for t in o.animation_data.nla_tracks: t.mute=t.name.split('.')[0]!=c and t.name!=c
    fl=[]
    for x in fs.split(','):
        if '-' in x: r,st=x.split('/'); s,e=map(int,r.split('-')); fl+=list(range(s,e+1,int(st)))
        else: fl.append(int(x))
    for f in fl:
        sc.frame_set(f); sc.render.filepath=os.path.abspath(f'work/weapons/_p_{a.id}.png'); bpy.ops.render.render(write_still=True); im=Image.open(sc.render.filepath).convert('RGB'); im.load(); ImageDraw.Draw(im).text((5,4),f'{a.id} {c} {f}',fill=(255,90,60)); ims.append(im)
n=min(a.n,len(ims)); h=ims[0].height; S=Image.new('RGB',(n*a.w,((len(ims)+n-1)//n)*h))
for i,im in enumerate(ims): S.paste(im,((i%n)*a.w,(i//n)*h))
S.save(a.out)
