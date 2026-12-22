"""sheet.py key start end step [az el] : contact sheet of a source animation from the FP camera."""
import bpy,sys,os,math
from mathutils import Vector,Matrix
U=dict(pA='b7c78c533ced40cd986c44594b778ed6',pB='a8cdd6c2e936484aaf67e1786c8320d9',pC='30d1b612b2334a8294b02692b8c10cf1',sA='226237e0f49c4f69a9fc5a78df6a236c',sB='c3d3cf425869463a84d650c15e3af0d2',mA='ea3dad7478624495a5a46f40127b0579',mB='e77e2cd81dc048b998fd4652da644eb0',rA='b0b1bae40337449189483f6187cf7af7',rB='62977bb4c53047a185b9f3a0cdf56b87')
k=sys.argv[1]; a,b,st=map(int,sys.argv[2:5]); W=int(sys.argv[5]) if len(sys.argv)>5 else 320
bpy.ops.wm.read_factory_settings(use_empty=True); sc=bpy.context.scene; sc.render.fps=30
bpy.ops.import_scene.gltf(filepath=f'work/src/objaverse/{U[k]}/{U[k]}.glb')
for o in list(bpy.data.objects):
    if o.name.startswith('Icosphere'): bpy.data.objects.remove(o)
s=.4 if k=='rB' else 1.0
cam=bpy.data.cameras.new('c'); co=bpy.data.objects.new('c',cam); sc.collection.objects.link(co); sc.camera=co
u=1/45. if k=='rB' else 1
cam.angle=math.radians(75); cam.clip_start=.01; cam.clip_end=1000
co.location=Vector((-4*u*0,38*u,34*u)); co.rotation_euler=(Vector((0,-40*u,10*u))-co.location).to_track_quat('-Z','Y').to_euler()
w=bpy.data.worlds.new('w'); sc.world=w; w.use_nodes=True; w.node_tree.nodes['Background'].inputs[0].default_value=(.35,.4,.45,1)
sun=bpy.data.lights.new('s','SUN'); sun.energy=3; so=bpy.data.objects.new('s',sun); so.rotation_euler=(.6,.5,0); sc.collection.objects.link(so)
sc.render.engine='BLENDER_EEVEE'; sc.eevee.taa_render_samples=8
sc.render.resolution_x=W; sc.render.resolution_y=int(W*.62)
d=f'work/weapons/sheets/{k}'; os.makedirs(d,exist_ok=True)
from PIL import Image,ImageDraw
ims=[]
for f in range(a,b+1,st):
    sc.frame_set(f); sc.render.filepath=os.path.abspath(f'{d}/{f:03d}.png'); bpy.ops.render.render(write_still=True); im=Image.open(sc.render.filepath).convert('RGB'); ImageDraw.Draw(im).text((4,4),str(f),fill=(255,60,60)); ims.append(im)
n=6; r=(len(ims)+n-1)//n; h=ims[0].height; S=Image.new('RGB',(n*W,r*h))
for i,im in enumerate(ims): S.paste(im,((i%n)*W,(i//n)*h))
S.save(f'work/weapons/sheets/{k}_{a}_{b}.png')
