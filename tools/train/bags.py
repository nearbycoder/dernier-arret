"""CC-BY bag scans/models → normalised soups + 1K textures (work/train/bag*.npz, tex/bag*_{c,n,orm})."""
import bpy,os,sys,numpy as np; from PIL import Image
SRC={'bag1':('94f5ad3433c54aa788cd0d65463027aa',2800),'bag2':('0732e0dfee7747e49cef95f3d179d880',2400)}
def px(im,size=1024):
    w,h=im.size; a=np.empty(w*h*4,np.float32); im.pixels.foreach_get(a); a=(np.clip(a.reshape(h,w,4)[::-1],0,1)*255).astype(np.uint8); return Image.fromarray(a[...,:3]).resize((size,size),Image.LANCZOS)
for k,(u,n) in SRC.items():
    bpy.ops.wm.read_factory_settings(use_empty=True); bpy.ops.import_scene.gltf(filepath=f'work/src/objaverse/{u}/{u}.glb'); obs=[o for o in bpy.data.objects if o.type=='MESH']; print(k,[(o.name,len(o.data.polygons),[m.name for m in o.data.materials]) for o in obs][:8])
    bpy.ops.object.select_all(action='DESELECT'); [o.select_set(True) for o in obs]; bpy.context.view_layer.objects.active=obs[0]; bpy.ops.object.join() if len(obs)>1 else None; o=bpy.context.view_layer.objects.active; bpy.ops.object.parent_clear(type='CLEAR_KEEP_TRANSFORM'); bpy.ops.object.transform_apply(); me=o.data; tr=sum(len(p.vertices)-2 for p in me.polygons)
    if tr>n: m=o.modifiers.new('d','DECIMATE'); m.ratio=n/tr; me=o.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh()
    me.calc_loop_triangles(); t=np.empty(len(me.loop_triangles)*3,np.int32); me.loop_triangles.foreach_get('loops',t); vi=np.empty(len(me.loops),np.int32); me.loops.foreach_get('vertex_index',vi); co=np.empty(len(me.vertices)*3,np.float32); me.vertices.foreach_get('co',co); co=co.reshape(-1,3); uv=np.empty(len(me.loops)*2,np.float32); me.uv_layers[0].data.foreach_get('uv',uv); uv=uv.reshape(-1,2)
    key=np.c_[vi,np.round(uv*8192)]; _,f,inv=np.unique(key,axis=0,return_index=True,return_inverse=True); v=co[vi[f]]; c=(v.min(0)+v.max(0))/2; c[2]=v[:,2].min(); v=(v-c)/np.ptp(v[:,2]); np.savez(f'work/train/{k}.npz',v=v,uv=uv[f],t=inv.ravel()[t].reshape(-1,3)); print(k,'tris',len(t)//3,'ext',np.ptp(v,axis=0).round(2))
    mt=o.data.materials[0]; b=next(q for q in mt.node_tree.nodes if q.type=='BSDF_PRINCIPLED')
    def find(s):
        q=[s]; 
        while q:
            x=q.pop(0)
            for l in x.links:
                if l.from_node.type=='TEX_IMAGE': return l.from_node.image
                q+=list(l.from_node.inputs)
    c=find(b.inputs['Base Color']); nn=find(b.inputs['Normal']); rr=find(b.inputs['Roughness']); px(c).save(f'work/train/tex/{k}_c.jpg',quality=94)
    (px(nn) if nn else Image.new('RGB',(16,16),(128,128,255))).save(f'work/train/tex/{k}_n.jpg',quality=95)
    if rr: q=np.asarray(px(rr)).copy(); q[...,0]=255; q[...,2]=0; Image.fromarray(q).save(f'work/train/tex/{k}_orm.jpg',quality=94)
    else: Image.new('RGB',(16,16),(255,175,0)).save(f'work/train/tex/{k}_orm.jpg')
