"""Cycles lightmaps (4 GI groups) → public/assets/level/lm_g*.bct + lightmaps.json ; then probes.py
usage: tools/gpulock.sh work/venv/bin/python tools/level/bake.py [--size 4096] [--spp 64] [--groups 0,1,2,3] [--sub 2048]"""
import bpy,sys,time,struct,pickle,os,math,json; import numpy as np
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__))); from blend import *; import glob
SZ=arg('--size',4096); SPP=arg('--spp',64); GR=[int(x) for x in arg('--groups','0,1,2,3').split(',')]; SUB=arg('--sub',2048); OUT=f'{ROOT}/public/assets/level'; t0=time.time()
def occluders():
    """train + large props as occluders/bouncers (flat average colour)"""
    L=json.load(open(f'{OUT}/level.json')); n=0; cache={}; C=np.array([[1,0,0,0],[0,0,-1,0],[0,1,0,0],[0,0,0,1.]]); from scipy.spatial.transform import Rotation as Ro
    for i in L['instances']:
        p=f'{ROOT}/public{i["glb"]}'
        if i['glb'].startswith('/assets/level/') or not os.path.exists(p): continue
        if p not in cache:
            ms,j,_=read_glb(p); P=[];F=[];o=0
            tr={m['name'] for m in j.get('materials',[]) if m.get('alphaMode')=='BLEND' or m.get('extras',{}).get('kind')=='glass'}
            for mn,q,N,uv,f in ms:
                if mn in tr: continue
                P.append(q);F.append(f+o);o+=len(q)
            if not P: cache[p]=None; continue
            P=np.concatenate(P);F=np.concatenate(F); 
            if np.ptp(P,axis=0).max()<.35: cache[p]=None; continue
            me=bpy.data.meshes.new('occ'); me.from_pydata(g2b(P).tolist(),[],F.tolist()) if len(F)<2000 else fast(me,P,F); me.materials.append(occm('car' in p)); cache[p]=me
        if cache[p] is None: continue
        o=bpy.data.objects.new('occ',cache[p]); s.collection.objects.link(o); M=np.eye(4); sc=i.get('scale',1); M[:3,:3]=Ro.from_quat(i['rot']).as_matrix()@np.diag(np.broadcast_to(sc,3)); M[:3,3]=i['pos']; o.matrix_world=Matrix((C@M@np.linalg.inv(C)).tolist()); n+=1
    print('occluders',n)
def fast(me,P,F):
    P=g2b(P).astype(np.float32); n=len(F); me.vertices.add(len(P)); me.vertices.foreach_set('co',P.ravel()); me.loops.add(n*3); me.polygons.add(n); me.loops.foreach_set('vertex_index',F.astype(np.int32).ravel()); me.polygons.foreach_set('loop_start',np.arange(0,n*3,3,dtype=np.int32)); me.polygons.foreach_set('loop_total',np.full(n,3,np.int32)); me.update()
_o={}
def occm(car):
    if car not in _o: m=bpy.data.materials.new('occ'); m.use_nodes=True; t=m.node_tree; t.nodes.clear(); d=t.nodes.new('ShaderNodeBsdfDiffuse'); d.inputs[0].default_value=(.32,.34,.32,1) if car else (.2,.18,.16,1); q=t.nodes.new('ShaderNodeOutputMaterial'); t.links.new(d.outputs[0],q.inputs[0]); _o[car]=m
    return _o[car]
def bct9e5(a,path,mips=4):
    def e(a):
        a=np.clip(a,0,65408.); m=a.max(-1); ex=np.maximum(-16,np.floor(np.log2(np.maximum(m,1e-30))))+16; ex=np.clip(ex,0,31); den=2.**(ex-24); mm=np.floor(m/den+.5); ex=np.where(mm==512,ex+1,ex); den=2.**(ex-24); q=np.floor(a/den[...,None]+.5).astype(np.uint32); return (q[...,0]|(q[...,1]<<9)|(q[...,2]<<18)|(ex.astype(np.uint32)<<27)).astype('<u4').tobytes()
    h,w=a.shape[:2]; out=[]; 
    for k in range(mips): out.append(e(a)); a=(a[0::2,0::2]+a[1::2,0::2]+a[0::2,1::2]+a[1::2,1::2])/4
    open(path,'wb').write(struct.pack('<4s4I',b'BCT1',4,w,h,mips)+b''.join(out))
def denoise(a):
    """OIDN through a tiny compositor render. The temp image must stay Non-Color (is_data): any other colour space makes .save() write sRGB-encoded values"""
    sc=bpy.data.scenes.new('dn'); h,w=a.shape[:2]; im=bpy.data.images.new('dn_in',w,h,float_buffer=True,is_data=True); im.pixels.foreach_set(np.concatenate([a,np.ones((h,w,1),np.float32)],-1).astype(np.float32).ravel()); im.update(); p=f'{W}/dn_in.exr'; im.filepath_raw=p; im.file_format='OPEN_EXR'; im.save(); bpy.data.images.remove(im); im=bpy.data.images.load(p); im.colorspace_settings.name='Linear Rec.709'
    sc.render.resolution_x,sc.render.resolution_y,sc.render.resolution_percentage=w,h,100; ng=bpy.data.node_groups.new('dn','CompositorNodeTree'); sc.compositing_node_group=ng; ng.interface.new_socket('Image',in_out='OUTPUT',socket_type='NodeSocketColor'); i=ng.nodes.new('CompositorNodeImage'); i.image=im; d=ng.nodes.new('CompositorNodeDenoise'); o=ng.nodes.new('NodeGroupOutput'); ng.links.new(i.outputs[0],d.inputs[0]); ng.links.new(d.outputs[0],o.inputs[0]); 
    c=bpy.data.cameras.new('q'); co=bpy.data.objects.new('q',c); sc.collection.objects.link(co); sc.camera=co; sc.render.use_compositing=True; sc.render.engine='BLENDER_WORKBENCH'; sc.render.image_settings.file_format='OPEN_EXR'; sc.render.image_settings.color_depth='32'; sc.render.image_settings.color_mode='RGB'; sc.view_settings.view_transform='Raw'; sc.render.filepath=f'{W}/dn_out.exr'; bpy.ops.render.render(write_still=True,scene='dn'); r=bpy.data.images.load(f'{W}/dn_out.exr'); q=np.empty(w*h*4,np.float32); r.pixels.foreach_get(q); bpy.data.images.remove(r); bpy.data.images.remove(im); bpy.data.scenes.remove(sc); return q.reshape(h,w,4)[...,:3]
if __name__=='__main__':
    import shutil; shutil.copy(f'{W}/geo.pkl',f'{W}/geo_next.pkl'); shutil.rmtree(f'{W}/glb_next',ignore_errors=True); shutil.copytree(f'{W}/glb',f'{W}/glb_next')
    s=reset(); d=pickle.load(open(f'{W}/geo.pkl','rb')); names=[];Ps=[];Fs=[];Ns=[];U=[];U2=[];M=[];mi=[];o=0
    for (g,m),r in d['res'].items():
        if m in('sky','skydim') or r['UV2'] is None: continue
        if m not in names: names.append(m)
        if m=='glass': continue
        Ps.append(r['P']);Ns.append(r['N']);U.append(r['UV']);U2.append(r['UV2']);M.append(r['M']);Fs.append(r['F']+o);mi.append(np.full(len(r['F']),names.index(m)));o+=len(r['P'])
    R=dict(P=np.concatenate(Ps),N=np.concatenate(Ns),UV=np.concatenate(U),UV2=np.concatenate(U2),M=np.concatenate(M),F=np.concatenate(Fs),mi=np.concatenate(mi)); mats=[mk_mat(n,True) if n!='glass' else mk_mat('white',True) for n in names]; arch=mk_mesh('arch',R,mats); occluders()
    # blackout hull: no sky light may enter through hairline gaps, only through the collapse
    h=[]; x0,x1,y0,y1,z0,z1=-24.,14.,-3.,6.66,-65.,65.; hx0,hx1,hz0,hz1=-6.,6.5,-34.5,-21.5; q=lambda *v:h.append([g2b(p).tolist() for p in v])
    for x in(x0,x1): q((x,y0,z0),(x,y0,z1),(x,y1,z1),(x,y1,z0))
    for z in(z0,z1): q((x0,y0,z),(x1,y0,z),(x1,y1,z),(x0,y1,z))
    q((x0,y0,z0),(x1,y0,z0),(x1,y0,z1),(x0,y0,z1)); q((x0,y1,z0),(x1,y1,z0),(x1,y1,hz0),(x0,y1,hz0)); q((x0,y1,hz1),(x1,y1,hz1),(x1,y1,z1),(x0,y1,z1)); q((x0,y1,hz0),(hx0,y1,hz0),(hx0,y1,hz1),(x0,y1,hz1)); q((hx1,y1,hz0),(x1,y1,hz0),(x1,y1,hz1),(hx1,y1,hz1))
    me=bpy.data.meshes.new('hull'); me.from_pydata([tuple(v) for f in h for v in f],[],[tuple(range(i*4,i*4+4)) for i in range(len(h))]); bm=bpy.data.materials.new('blk'); bm.use_nodes=True; t_=bm.node_tree; t_.nodes.clear(); dd=t_.nodes.new('ShaderNodeBsdfDiffuse'); dd.inputs[0].default_value=(0,0,0,1); t_.links.new(dd.outputs[0],t_.nodes.new('ShaderNodeOutputMaterial').inputs[0]); me.materials.append(bm); s.collection.objects.link(bpy.data.objects.new('hull',me))
    im=bpy.data.images.new('bake',SZ,SZ,float_buffer=True,is_data=True)
    for m in mats: n=m.node_tree.nodes.new('ShaderNodeTexImage'); n.image=im; m.node_tree.nodes.active=n; n.select=True
    arch.data.uv_layers.active=arch.data.uv_layers['lm']; arch.data.uv_layers['uv'].active_render=True
    # ShaderNodeTexImage without a vector uses the render-active uv ('uv')
    s.cycles.samples=SPP; s.cycles.use_denoising=False; s.cycles.max_bounces=8; s.cycles.diffuse_bounces=8; s.cycles.sample_clamp_indirect=8; s.cycles.use_adaptive_sampling=False; s.render.use_persistent_data=True; s.render.bake.margin=6; s.render.bake.margin_type='EXTEND'; s.render.bake.use_clear=True
    s.world.use_nodes=True; bg=s.world.node_tree.nodes['Background']; po=bpy.data.lights.new('portal','AREA'); po.shape='RECTANGLE'; po.size,po.size_y=6.6,7.2; po.cycles.is_portal=True; p=bpy.data.objects.new('portal',po); s.collection.objects.link(p); p.location=g2b((layout.HOLE[0],7.0,layout.HOLE[1]))
    li=mk_lights(); by={l['name']:(l,o) for l,o in zip(LIGHTS,li)}; bpy.ops.object.select_all(action='DESELECT'); arch.select_set(True); bpy.context.view_layer.objects.active=arch
    def bake(sel,world,passes):
        for l,o in by.values(): o.hide_render=not sel(l)
        bg.inputs[0].default_value=(*[c/5.4 for c in MATS['sky']['emit']],1); bg.inputs[1].default_value=5.4 if world else 0.
        p.hide_render=not world; bpy.ops.object.bake(type='DIFFUSE',pass_filter=passes); a=np.empty(SZ*SZ*4,np.float32); im.pixels.foreach_get(a); return a.reshape(SZ,SZ,4)[...,:3].copy()
    lm=[]
    for g in range(4):
        path=f'{W}/lm_g{g}.bct'; npy=f'{W}/lm_g{g}.npy'
        if g in GR:
            a=bake(lambda l:l['group']==g and l['realtime'],False,{'INDIRECT'}); n=[l for l in LIGHTS if l['group']==g and not l['realtime']]
            if n or g==0: a=a+bake(lambda l:l['group']==g and not l['realtime'],g==0,{'DIRECT','INDIRECT'})
            a=np.nan_to_num(a); print(f'g{g} baked {time.time()-t0:.0f}s',a.mean(),a.max(),flush=True); r_=a.mean(); a=np.maximum(denoise(a),0); assert abs(a.mean()/max(r_,1e-9)-1)<.12,f'denoise changed the energy: {r_} → {a.mean()} (colour space?)'; np.save(npy,a.astype(np.float16)); f=a  # row 0 = v 0 (UV2 is written unflipped)
            q=SUB if g else SZ
            while f.shape[0]>q: f=(f[0::2,0::2]+f[1::2,0::2]+f[0::2,1::2]+f[1::2,1::2])/4
            bct9e5(f,path); print(f'g{g} written {time.time()-t0:.0f}s',flush=True)
        lm.append(dict(page=0,group=g,url=f'/assets/level/lm_g{g}.bct',scale=1.))
    # publish atomically: lightmaps + matching statics
    # (into work/ only: assemble.py ships lightmaps and statics to public/ in one step, so the game never sees new lightmaps on old UVs)
    LB=f'{W}/lm_baked'; os.makedirs(LB,exist_ok=True); [shutil.copy(f'{W}/lm_g{g}.bct',f'{LB}/lm_g{g}.bct') for g in range(4)]; json.dump(lm,open(f'{LB}/lightmaps.json','w'))
    from lib import uv2_print; json.dump({os.path.basename(f):uv2_print(f) for f in sorted(glob.glob(f'{W}/glb_next/*.glb'))},open(f'{LB}/uv2.json','w'),indent=0)
    shutil.rmtree(f'{W}/glb_baked',ignore_errors=True); os.rename(f'{W}/glb_next',f'{W}/glb_baked'); os.replace(f'{W}/geo_next.pkl',f'{W}/geo_baked.pkl'); print('published',f'{time.time()-t0:.0f}s')
