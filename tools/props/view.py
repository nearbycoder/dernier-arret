"""view.py out.jpg cam[,cam…] [W H] [mood] — EEVEE views of the dressed level (raw level glbs + props, textures ≤512). cam = name from CAMS or 'x,y,z,yaw,pitch,fov' joined by ':'"""
import bpy,sys,os,json,math,glob
import numpy as np
from mathutils import Matrix,Quaternion,Vector
ROOT=os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); G2B=Matrix(((1,0,0,0),(0,0,-1,0),(0,1,0,0),(0,0,0,1)))
out=sys.argv[1]; cams=sys.argv[2].split(','); W,H=(int(sys.argv[3]),int(sys.argv[4])) if len(sys.argv)>4 else (800,500); mood='mood' in sys.argv
pi=math.pi
CAMS=dict(spawn=(-5.4,1.65,6,-.55,-.05,75),triage=(5.4,1.65,21.4,-pi/2-.45,-.18,75),bodies=(4.6,1.6,26.2,pi+.55,-.28,70),barricade=(-13.1,1.6,-1.6,.32,-.18,75),memorial=(-5.0,1.4,-.4,pi/2+.25,-.32,65),machines=(4.6,1.5,-6.0,-pi/2-.1,-.2,75),pram=(-5.9,1.5,13.6,pi+.75,-.35,70),cara=(1.7,1.6,14.2,pi,-.3,75),stand=(-4.6,1.65,30.6,pi+.35,-.25,75),rats=(4.3,1.5,10.2,-pi/2-.7,-.35,70),luggage=(-4.6,1.65,-15.0,.25,-.2,75),busker=(-8.0,1.5,11.4,pi/2+.35,-.25,70),child=(-14.6,1.5,10.4,-.75,-.3,70),rescue=(-4.4,1.6,-5.2,.45,-.25,75),car=(-1.6,1.9,-29.0,-.35,-.25,75),wreck=(.2,.5,33.5,pi,.02,65),mound=(-5.6,1.7,-20.6,-.45,-.1,75),east_n=(4.6,1.65,-6.5,-.12,-.12,75),east_s=(4.6,1.65,1.0,pi+.1,-.12,75),west_s=(-4.6,1.65,9,pi-.12,-.12,75),west_n=(-4.7,1.65,3.5,.12,-.12,75),trench=(0,.2,36,.0,-.1,75),north=(.0,.6,-35.0,0,-.03,65),booth=(5.6,1.6,-3.2,-pi/2,-.2,75),corr=(-14.0,1.6,12.6,.0,-.15,75),corr_s=(-13.6,1.6,-9.0,pi-.1,-.15,75),fire=(4.6,1.6,28.2,pi+.3,-.2,75),alc2=(9.8,1.6,20.8,pi+.2,-.3,80))
bpy.ops.wm.read_factory_settings(use_empty=True); s=bpy.context.scene; s.render.engine='BLENDER_EEVEE'; s.eevee.taa_render_samples=24; s.render.resolution_x=W; s.render.resolution_y=H; s.render.image_settings.file_format='JPEG'; s.view_settings.view_transform='AgX'; s.eevee.use_raytracing=False
def shrink(mx):
    for i in bpy.data.images:
        if i.size[0]>mx: i.scale(mx,max(1,int(i.size[1]*mx/i.size[0])))
C=[CAMS[c] if c in CAMS else tuple(float(v) for v in c.split(':')) for c in cams]
near=lambda p,R:any(math.dist(p,c[:3])<R for c in C)
for f in glob.glob(ROOT+'/work/level/glb/*.glb'):
    bpy.ops.import_scene.gltf(filepath=f); shrink(512)
for f in('car_a','car_b'):
    p=f'{ROOT}/work/train/{f}.glb'
J=json.load(open(os.environ.get('LIN',ROOT+'/work/props/layout.json'))); L=json.load(open(ROOT+'/public/assets/level/level.json')); M={}
col=bpy.data.collections.new('props'); s.collection.children.link(col)
for i in J['instances']+[k for k in L['instances'] if '/props/' not in k['glb']]:
    tr='/props/' not in i['glb']
    if not tr and not near(i['pos'],22): continue
    n=i['glb'].split('/')[-1][:-4]
    if n not in M:
        p=f'{ROOT}/work/{"train" if "/train/" in i["glb"] else "level/glb_inst" if tr else "props/out"}/{n}.glb'
        if not os.path.exists(p): M[n]=[]; continue
        old=set(bpy.data.objects); bpy.ops.import_scene.gltf(filepath=p); new=[o for o in bpy.data.objects if o not in old]; bpy.context.view_layer.update(); M[n]=[(o.data,o.matrix_world.copy()) for o in new if o.type=='MESH']
        for d,_ in M[n]:
            for ca in d.color_attributes: ca.data.foreach_set('color',[1.0]*(4*len(ca.data)))
        for o in new: bpy.data.objects.remove(o)
        shrink(512)
    sc=i['scale']; sc=(sc,)*3 if isinstance(sc,(int,float)) else sc; q=i['rot']; T=G2B@(Matrix.Translation(i['pos'])@Quaternion((q[3],q[0],q[1],q[2])).to_matrix().to_4x4()@Matrix.Diagonal((*sc,1)))@G2B.inverted()
    for d,mw in M[n]: o=bpy.data.objects.new(n,d); col.objects.link(o); o.matrix_world=T@mw
for me in bpy.data.meshes:
    for ca in me.color_attributes: ca.data.foreach_set('color',[1.0]*(4*len(ca.data)))
w=bpy.data.worlds.new('w'); s.world=w; w.use_nodes=True; bg=w.node_tree.nodes['Background']; bg.inputs[0].default_value=(.5,.6,.65,1); bg.inputs[1].default_value=.06 if mood else .9
b=lambda p:(p[0],-p[2],p[1])
def light(l,k=1.):
    t=l['type']; I=l['intensity']; d=bpy.data.lights.new('l',{'point':'POINT','spot':'SPOT','rect':'AREA'}[t]); d.color=l['color']; 
    if t=='rect': sz=l.get('size',[1,.1]); d.shape='RECTANGLE'; d.size,d.size_y=sz; d.energy=pi*I*sz[0]*sz[1]*k
    else: d.energy=4*pi*I*k; d.shadow_soft_size=.08
    if t=='spot': d.spot_size=2*l.get('outer',.5); d.spot_blend=.5
    o=bpy.data.objects.new('l',d); s.collection.objects.link(o); o.location=b(l['pos'])
    if 'dir' in l: 
        z=-Vector(b(l['dir'])).normalized(); x=Vector(b(l['right'])).normalized() if 'right' in l else z.orthogonal().normalized(); y=z.cross(x); o.matrix_world=Matrix.Translation(o.location)@Matrix((x,y,z)).transposed().to_4x4()
if mood: [light(l) for l in L['lights']+J['lights']]
cam=bpy.data.objects.new('c',bpy.data.cameras.new('c')); s.collection.objects.link(cam); s.camera=cam; cam.data.clip_start=.05; fs=[]
hl=bpy.data.objects.new('h',bpy.data.lights.new('h','SPOT')); s.collection.objects.link(hl); hl.data.energy=4*pi*(60 if mood else 40); hl.data.spot_size=1.5; hl.data.spot_blend=.9; hl.data.shadow_soft_size=.03
if mood: s.view_settings.exposure=.6
for n,c in zip(cams,C):
    cam.data.sensor_fit='VERTICAL'; cam.data.angle=math.radians(c[5]); R=Matrix.Rotation(c[3],4,'Y')@Matrix.Rotation(c[4],4,'X'); cam.matrix_world=G2B@Matrix.Translation(c[:3])@R; hl.matrix_world=cam.matrix_world@Matrix.Translation((.15,-.2,0)); f=f'{ROOT}/work/props/render/v_{n.replace(":","_")[:30]}.jpg'; s.render.filepath=f; bpy.ops.render.render(write_still=True); fs.append(f)
from PIL import Image,ImageDraw
k=1 if len(fs)==1 else 2; im=Image.new('RGB',(k*W,((len(fs)+k-1)//k)*H))
for i,f in enumerate(fs): t=Image.open(f); ImageDraw.Draw(t).text((6,4),cams[i],fill=(255,255,0)); im.paste(t,((i%k)*W,(i//k)*H))
im.save(out,quality=88); print('SAVED',out)
