#!/usr/bin/env python3
"""tools/train/render.py <car_a|car_b|bogie> <shot> [w h spp]  — Cycles look-dev through the exported .blend (dim lighting)."""
import sys,os,math,json; H=os.path.dirname(os.path.abspath(__file__)); os.chdir(os.path.dirname(os.path.dirname(H)))
import bpy,numpy as np
from mathutils import Vector
name,shots=sys.argv[1],sys.argv[2].split(','); W,HH,spp=[int(x) for x in (sys.argv[3:6]+['800','500','48'][len(sys.argv)-3:])]
bpy.ops.wm.read_factory_settings(use_empty=True); bpy.ops.import_scene.gltf(filepath=os.path.abspath(f'work/train/{name}.glb')); sc=bpy.context.scene; sc.render.engine='CYCLES'; pr=bpy.context.preferences.addons['cycles'].preferences; pr.compute_device_type='METAL'; pr.get_devices(); [setattr(d,'use',d.type!='CPU') for d in pr.devices]; sc.cycles.device='GPU'
sc.cycles.samples=spp; sc.cycles.use_denoising=True; sc.cycles.max_bounces=6; sc.render.resolution_x=W; sc.render.resolution_y=HH; sc.view_settings.view_transform='AgX'; sc.view_settings.look='AgX - Medium High Contrast'; sc.cycles.sample_clamp_indirect=4
# vertex mask r → grime, like the engine would
for m in bpy.data.materials:
    if not m.use_nodes: continue
    nt=m.node_tree; b=next((n for n in nt.nodes if n.type=='BSDF_PRINCIPLED'),None)
    if b is None: continue
    if m.name.startswith('dec'):
        im=next(n for n in nt.nodes if n.type=='TEX_IMAGE' and '_c' in n.image.name[-6:]); nt.links.new(im.outputs[0],b.inputs['Base Color']); mt=nt.nodes.new('ShaderNodeMath'); mt.operation='GREATER_THAN'; mt.inputs[1].default_value=.5; nt.links.new(im.outputs[1],mt.inputs[0]); nt.links.new(mt.outputs[0],b.inputs['Alpha']); continue
    if m.name.startswith('glass_edge'): continue
    if m.name.startswith(('glass','blood')):
        im=next(n for n in nt.nodes if n.type=='TEX_IMAGE' and '_c' in n.image.name[-6:]); nt.links.new(im.outputs[0],b.inputs['Base Color']); nt.links.new(im.outputs[1],b.inputs['Alpha']); continue
    im=next((n for n in nt.nodes if n.type=='TEX_IMAGE' and n.image and '_c' in n.image.name[-6:]),None); fac=1.
    if im is None:
        for l in list(b.inputs['Base Color'].links): nt.links.remove(l)
        import ast,re; q=re.search(r"'"+m.name.split('.')[0]+r"':.*?col=\(([^)]*)\)",open('tools/train/build.py').read()); b.inputs['Base Color'].default_value=(*[float(x) for x in q.group(1).split(',')],1) if q else (.3,.3,.3,1)
        continue
    if 1: s=im.outputs[0]; a=nt.nodes.new('ShaderNodeVertexColor'); a.layer_name=''; sp=nt.nodes.new('ShaderNodeSeparateColor'); nt.links.new(a.outputs[0],sp.inputs[0]); mx=nt.nodes.new('ShaderNodeMix'); mx.data_type='RGBA'; mx.inputs[7].default_value=(.035,.028,.02,1); mu=nt.nodes.new('ShaderNodeMath'); mu.operation='MULTIPLY'; mu.inputs[1].default_value=.55; nt.links.new(sp.outputs[0],mu.inputs[0]); nt.links.new(mu.outputs[0],mx.inputs[0]); nt.links.new(s,mx.inputs[6]); nt.links.new(mx.outputs[2],b.inputs['Base Color'])
w=bpy.data.worlds.new('w'); sc.world=w; w.use_nodes=True; w.node_tree.nodes['Background'].inputs[0].default_value=(.5,.65,.8,1); w.node_tree.nodes['Background'].inputs[1].default_value=.05
def area(p,t,size,col,e):
    l=bpy.data.lights.new('a','AREA'); l.size=size[0]; l.size_y=size[1]; l.shape='RECTANGLE'; l.color=col; l.energy=e; o=bpy.data.objects.new('a',l); o.location=p; o.rotation_euler=(Vector(t)-Vector(p)).to_track_quat('-Z','Y').to_euler(); sc.collection.objects.link(o); o.visible_camera=False
def spot(p,t,ang,e,col=(1,.96,.88)):
    l=bpy.data.lights.new('s','SPOT'); l.spot_size=math.radians(ang); l.energy=e; l.color=col; l.spot_blend=.7; l.shadow_soft_size=.03; o=bpy.data.objects.new('s',l); o.location=p; o.rotation_euler=(Vector(t)-Vector(p)).to_track_quat('-Z','Y').to_euler(); sc.collection.objects.link(o)
# floor & platform for scale outside
S={ # name: (pos, target, fov, torch)
 'int_long':((.0,6.3,1.62),(0,-2,1.25),86,0),'int_back':((0,-6.6,1.62),(0,2,1.2),86,0),'int_seat':((.15,.35,1.45),(-.9,-.75,.55),75,0),'int_seat2':((-.1,-4.2,1.5),(.95,-3.4,.7),75,0),'int_door':((-.4,2.0,1.55),(1.1,2.1,1.25),80,0),'int_ceil':((0,-1,1.35),(.5,1.5,2.2),80,0),'int_floor':((.1,-1.2,1.65),(0,.5,0),75,0),
 'cab':((0.05,-5.9,1.6),(-.05,-7.4,1.15),80,8),'ext_side':((4.6,3.4,1.5),(0,-.5,.7),70,0),'ext_front':((2.9,-11.2,1.3),(0,-6.2,.7),60,0),'ext_close':((2.35,.9,1.55),(1.15,2.6,1.05),75,30),'ext_low':((3.6,-7.6,-.2),(0,-3.5,-.3),70,30),
 'nose_n':((-1.9,11.6,1.62),(.1,6.9,1.15),52,70),'nose_l':((-1.75,9.3,1.6),(-.6,6.9,1.75),60,60),'nose_r':((2.6,9.6,1.0),(.7,6.8,1.3),60,60),'b_long':((0,-6.9,1.62),(0,1,1.15),88,14),'b_nose':((.1,2.4,1.6),(0,7,1.2),88,22),'b_ext':((4.6,9.8,1.7),(0,4.2,.8),65,0),'b_ext2':((-4.8,8.0,1.4),(0,3,.9),70,0),'b_side':((5.,0,1.8),(0,-1.5,.9),80,0),'b_roof':((.2,.2,1.5),(.0,2.6,2.3),85,14),'b_top':((3.8,-.6,4.),(0,2.3,2),70,0),'bogie':((2.6,-2.6,1.2),(0,0,.35),50,0),
}
for s in shots:
    for o in [o for o in sc.objects if o.type in('LIGHT','CAMERA')]: bpy.data.objects.remove(o)
    p,t,f,tq=S[s]; c=bpy.data.cameras.new('c'); c.lens_unit='FOV'; c.angle=math.radians(f); c.clip_start=.02; o=bpy.data.objects.new('c',c); o.location=p; o.rotation_euler=(Vector(t)-Vector(p)).to_track_quat('-Z','Y').to_euler(); sc.collection.objects.link(o); sc.camera=o
    if s.startswith(('ext','b_','bogie')): area((5.,-3,4.6),(0,0,.5),(.3,5),(.75,1,.85),130); area((-5,6,4.6),(0,2,.5),(.3,4),(.75,1,.85),60); area((0,-16,1.5),(0,-6,.5),(3,2),(1,.45,.15),90 if s!='b_long' else 10)
    if name=='car_a':
        for q in json.load(open('public/assets/train/train_lights.json'))['lights']:
            x,y,z=q['pos']; l=q['size']; k={8.0:8.,2.6:8.,6.5:20.}.get(q['intensity'],20.); area((x,-z,y-.02),(x*.55,-z,0),(l[1],l[0]),q['color'],math.pi*k*l[0]*l[1])
    if tq: spot(Vector(p)+Vector((.12,0,-.15)),t,62,tq*4)
    sc.view_settings.exposure={'int':1.1,'cab':1.4}.get(s.split('_')[0],1.3); sc.render.filepath=os.path.abspath(f'work/shots/train_{name}_{s}.png'); bpy.ops.render.render(write_still=True); print('shot',s)
