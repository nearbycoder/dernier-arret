"""ortho.py id out.png — right / left / top ortho views of the gun node only with a cm grid (root space, metres)"""
import bpy,sys,os,math
from mathutils import Vector
from PIL import Image,ImageDraw
wid,out=sys.argv[1:3]
bpy.ops.wm.read_factory_settings(use_empty=True); sc=bpy.context.scene; bpy.ops.import_scene.gltf(filepath=f'work/weapons/{wid}.glb')
for o in list(bpy.data.objects):
    if o.name.startswith('Icosphere') or o.name.startswith('arms') or o.type=='ARMATURE' and 0: bpy.data.objects.remove(o)
for o in bpy.data.objects:
    if o.animation_data:
        for t in o.animation_data.nla_tracks: t.mute=t.name.split('.')[0]!='idle'
sc.frame_set(0); bpy.context.view_layer.update()
pts=[o.matrix_world@Vector(c) for o in bpy.data.objects if o.type=='MESH' for c in o.bound_box]; g=[(p.x,p.z,-p.y) for p in pts]
z0,z1=min(p[2] for p in g)-.02,max(p[2] for p in g)+.02; y0,y1=min(p[1] for p in g)-.02,max(p[1] for p in g)+.02; L=z1-z0; H=max(y1-y0,.12)
cam=bpy.data.cameras.new('c'); cam.type='ORTHO'; co=bpy.data.objects.new('c',cam); sc.collection.objects.link(co); sc.camera=co; W=1500; hh=int(W*H/L); cam.ortho_scale=L; sc.render.resolution_x=W; sc.render.resolution_y=hh
w=bpy.data.worlds.new('w'); sc.world=w; w.use_nodes=True; w.node_tree.nodes['Background'].inputs[0].default_value=(1,1,1,1); sc.render.engine='BLENDER_EEVEE'; sc.eevee.taa_render_samples=8; sc.view_settings.exposure=1.6
s=bpy.data.lights.new('s','SUN'); s.energy=3; so=bpy.data.objects.new('s',s); so.rotation_euler=(.5,.3,0); sc.collection.objects.link(so)
zc,yc=(z0+z1)/2,(y0+y1)/2; ims=[]
for nm,pos,rot in (('right +x',(2,-zc,yc),(math.pi/2,0,math.pi/2)),('left -x',(-2,-zc,yc),(math.pi/2,0,-math.pi/2)),('top',(0,-zc,2),(0,0,-math.pi/2))):
    co.location=pos; co.rotation_euler=rot; sc.render.filepath=os.path.abspath(f'work/weapons/_o_{wid}.png'); bpy.ops.render.render(write_still=True); im=Image.open(sc.render.filepath).convert('RGB'); im.load(); d=ImageDraw.Draw(im); px=W/L
    st=.02 if L>.4 else .01; n=int(L/st)+2
    for i in range(-80,80):
        v=i*st; u=(zc-v)*px+W/2 if nm!='left -x' else (v-zc)*px+W/2
        if nm=='top': u=(zc-v)*px+W/2
        if 0<=u<W: d.line([(u,0),(u,hh)],fill=(255,120,120) if i%5==0 else (225,225,230)); 
        if 0<=u<W and i%5==0: d.text((u+2,2),f'z{v:.2f}',fill=(200,0,0))
        q=(yc-v)*px+hh/2 if nm!='top' else (v)*px+hh/2
        if 0<=q<hh: d.line([(0,q),(W,q)],fill=(120,120,255) if i%5==0 else (225,225,230)); 
        if 0<=q<hh and i%5==0: d.text((2,q+1),f'{"x" if nm=="top" else "y"}{v:.2f}',fill=(0,0,200))
    im2=Image.open(sc.render.filepath).convert('RGB'); im=Image.blend(im2,im,.45); ImageDraw.Draw(im).text((W-120,hh-14),nm,fill=(0,0,0)); ims.append(im)
S=Image.new('RGB',(W,hh*3)); [S.paste(im,(0,i*hh)) for i,im in enumerate(ims)]; S.save(out)
