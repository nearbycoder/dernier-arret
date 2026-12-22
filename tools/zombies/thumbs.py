"""thumbs.py out.png file.glb... — quick Workbench/Cycles contact sheet of GLBs (front view)"""
import bpy,sys,os,math,mathutils
from PIL import Image,ImageDraw
out=sys.argv[1]; fs=sys.argv[2:]; ims=[]
for f in fs:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    try: bpy.ops.import_scene.gltf(filepath=os.path.abspath(f))
    except Exception as e: print(f,e); continue
    sc=bpy.context.scene; dg=bpy.context.evaluated_depsgraph_get(); P=[]
    for o in sc.objects:
        if o.type=='MESH':
            e=o.evaluated_get(dg); P+=[o.matrix_world@mathutils.Vector(c) for c in e.bound_box]
    if not P: continue
    lo=[min(p[i] for p in P) for i in range(3)]; hi=[max(p[i] for p in P) for i in range(3)]
    c=mathutils.Vector([(a+b)/2 for a,b in zip(lo,hi)]); s=max(hi[2]-lo[2],hi[0]-lo[0],1e-3)
    cam=bpy.data.objects.new('c',bpy.data.cameras.new('c')); sc.collection.objects.link(cam); sc.camera=cam; cam.data.type='ORTHO'; cam.data.ortho_scale=s*1.08; cam.data.clip_end=s*20; cam.data.clip_start=s*.01
    d=mathutils.Vector((.35,-1,.1)).normalized(); cam.location=c+d*s*3; cam.rotation_euler=(-d).to_track_quat('-Z','Y').to_euler()
    l=bpy.data.objects.new('l',bpy.data.lights.new('l','SUN')); l.data.energy=4; l.rotation_euler=(.9,.1,.6); sc.collection.objects.link(l)
    w=bpy.data.worlds.new('w'); sc.world=w; w.use_nodes=True; w.node_tree.nodes['Background'].inputs[0].default_value=(.25,.25,.28,1)
    sc.render.engine='CYCLES'; pr=bpy.context.preferences.addons['cycles'].preferences; pr.compute_device_type='METAL'; pr.get_devices(); [setattr(x,'use',True) for x in pr.devices]; sc.cycles.device='GPU'; sc.cycles.samples=12; sc.cycles.use_denoising=True; sc.cycles.max_bounces=3
    sc.render.resolution_x=420; sc.render.resolution_y=560; sc.render.filepath=os.getcwd()+'/work/zombies/cache/_t.png'; sc.view_settings.view_transform='AgX'
    bpy.ops.render.render(write_still=True); im=Image.open('work/zombies/cache/_t.png').convert('RGB'); ImageDraw.Draw(im).text((4,4),os.path.basename(f)[:12],fill=(255,255,0)); ims.append(im)
n=6; r=(len(ims)+n-1)//n; S=Image.new('RGB',(420*n,560*r)); [S.paste(im,((i%n)*420,(i//n)*560)) for i,im in enumerate(ims)]; S.save(out)
