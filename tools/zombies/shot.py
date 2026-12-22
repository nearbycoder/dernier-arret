"""shot.py in.glb out.png [--views front,side,back,face,face34] [--light day|torch] [--clip clips.glb:name] [--frames n] [--res 480x640] [--spp 24] — Cycles preview of raw glb"""
import bpy,sys,os,math,argparse,json
from mathutils import Vector,Euler,Matrix,Quaternion
from PIL import Image,ImageDraw
import numpy as np
ap=argparse.ArgumentParser(); ap.add_argument('inp'); ap.add_argument('out'); ap.add_argument('--views',default='front,side,back'); ap.add_argument('--light',default='day'); ap.add_argument('--clip'); ap.add_argument('--times',default=''); ap.add_argument('--n',type=int,default=8); ap.add_argument('--res',default='420x640'); ap.add_argument('--spp',type=int,default=20); ap.add_argument('--cols',type=int,default=0); ap.add_argument('--exp',type=float,default=0); ap.add_argument('--sss',type=int,default=1); ap.add_argument('--jaw',type=float,default=0); ap.add_argument('--root',type=int,default=0)
A=ap.parse_args(); ims=[]
bpy.ops.wm.read_factory_settings(use_empty=True); bpy.ops.import_scene.gltf(filepath=os.path.abspath(A.inp)); sc=bpy.context.scene
arm=[o for o in sc.objects if o.type=='ARMATURE']; arm=arm[0] if arm else None
for m in bpy.data.materials:
    if m.get('kind')=='skin' and A.sss and m.use_nodes:
        b=[n for n in m.node_tree.nodes if n.type=='BSDF_PRINCIPLED']
        if b: b[0].inputs['Subsurface Weight'].default_value=.35; b[0].inputs['Subsurface Radius'].default_value=(1,.3,.15); b[0].inputs['Subsurface Scale'].default_value=.006
fl=bpy.data.meshes.new('f'); fl.from_pydata([(-4,-4,0),(4,-4,0),(4,4,0),(-4,4,0)],[],[(0,1,2,3)]); fo=bpy.data.objects.new('f',fl); sc.collection.objects.link(fo); fm=bpy.data.materials.new('f'); fm.use_nodes=True; fm.node_tree.nodes['Principled BSDF'].inputs[0].default_value=(.12,.12,.13,1); fl.materials.append(fm)
def light(t,e,loc,to,size=.5,col=(1,1,1),spot=None):
    l=bpy.data.lights.new('l',t); l.energy=e; l.color=col
    if t=='AREA': l.size=size
    if t=='SPOT': l.spot_size=spot; l.spot_blend=.6; l.shadow_soft_size=.02
    o=bpy.data.objects.new('l',l); sc.collection.objects.link(o); o.location=loc; o.rotation_euler=(Vector(to)-Vector(loc)).to_track_quat('-Z','Y').to_euler(); return o
w=bpy.data.worlds.new('w'); sc.world=w; w.use_nodes=True; bg=w.node_tree.nodes['Background'].inputs
if A.light=='day': bg[0].default_value=(.5,.55,.6,1); bg[1].default_value=.9; light('AREA',300,(-2.2,-3,3),(0,0,1),1.6,(1,.95,.9)); light('AREA',110,(3,1.5,2.5),(0,0,1.2),1.,(.7,.85,1))
else: bg[0].default_value=(.02,.03,.035,1); bg[1].default_value=.5; light('AREA',16,(2.4,2.2,2.6),(0,0,1.2),.6,(1,.45,.15))
cam=bpy.data.objects.new('c',bpy.data.cameras.new('c')); sc.collection.objects.link(cam); sc.camera=cam
RX,RY=map(int,A.res.split('x')); r=sc.render; r.resolution_x=RX; r.resolution_y=RY; r.engine='CYCLES'; pr=bpy.context.preferences.addons['cycles'].preferences; pr.compute_device_type='METAL'; pr.get_devices(); [setattr(x,'use',True) for x in pr.devices]; c=sc.cycles; c.device='GPU'; c.samples=A.spp; c.use_denoising=True; c.max_bounces=4; c.transparent_max_bounces=16; r.use_persistent_data=True
sc.view_settings.view_transform='AgX'; sc.view_settings.exposure=A.exp
tmp=os.path.abspath(A.out)+'.t.png'; torch=None
def shoot(view,label=''):
    global torch
    hd=(0,-.05,1.62)
    V={'front':((0,-4.2,1.15),(0,0,.92),72),'side':((4.2,0,1.15),(0,0,.92),72),'back':((0,4.2,1.15),(0,0,.92),72),'q':((2.2,-3.6,1.5),(0,0,.92),72),'qb':((-2.4,3.5,1.5),(0,0,.92),72),'face':((0,-.95,1.64),hd,62),'face34':((.55,-.8,1.68),hd,62),'faceside':((.95,-.05,1.64),hd,62),'bust':((.35,-1.5,1.6),(0,0,1.42),50),'torso':((.4,-1.7,1.35),(0,0,1.2),45),'hand':((.75,-.9,1.0),(.42,-.05,.95),70),'legs':((.6,-1.9,.6),(0,0,.42),45),'fps':((.15,-1.6,1.62),(0,0,1.3),24)}[view]
    cam.location=V[0]; cam.rotation_euler=(Vector(V[1])-Vector(V[0])).to_track_quat('-Z','Y').to_euler(); cam.data.lens=V[2]
    if A.light=='torch':
        if torch: bpy.data.objects.remove(torch)
        d=(Vector(V[0])-Vector(V[1])).length; torch=light('SPOT',38*d*d*1.0,Vector(V[0])+Vector((.13,0,-.1)),V[1],spot=.75,col=(1,.96,.9))
    r.filepath=tmp; bpy.ops.render.render(write_still=True); im=Image.open(tmp).convert('RGB').copy(); 
    if label: ImageDraw.Draw(im).text((5,5),label,fill=(255,230,90))
    ims.append(im)
if A.jaw and arm: b=arm.pose.bones['jaw']; b.rotation_mode='QUATERNION'; m=arm.data.bones['jaw'].matrix_local.to_3x3(); q=m.inverted()@Matrix.Rotation(math.radians(A.jaw),3,'X')@m; b.rotation_quaternion=q.to_quaternion()
if A.clip:
    f,name=A.clip.rsplit(':',1); before=set(bpy.data.objects); bpy.ops.import_scene.gltf(filepath=os.path.abspath(f)); new=[o for o in bpy.data.objects if o not in before]
    for nm in name.split(','):
        act=bpy.data.actions.get(nm) or [a for a in bpy.data.actions if a.name.startswith(nm)][0]
        arm.animation_data_create(); arm.animation_data.action=act
        try: arm.animation_data.action_slot=act.slots[0]
        except Exception as e: pass
        for o in new: o.hide_render=True
        a,b=act.frame_range
        for i in range(A.n):
            fr=a+(b-a)*i/max(1,A.n-1); sc.frame_set(int(fr),subframe=fr%1)
            for v in A.views.split(','): shoot(v,f'{nm} {fr/24:.2f}s' if i==0 else f'{fr/24:.2f}')
else: [shoot(v) for v in A.views.split(',')]
os.remove(tmp); n=A.cols or len(ims); k=(len(ims)+n-1)//n; S=Image.new('RGB',(RX*n,RY*k)); [S.paste(im,((i%n)*RX,(i//n)*RY)) for i,im in enumerate(ims)]; S.save(A.out)
