"""Simplified closed collision boxes; material name = SurfaceKind. Same axes as the visual cars."""
import numpy as np,json
import configs
from car import DOORS,WINS,DW,DH,WW,XI,XW
F=np.array([(0,2,1),(1,2,3),(4,5,6),(5,7,6),(0,1,4),(1,5,4),(2,6,3),(3,6,7),(0,4,2),(2,4,6),(1,3,5),(3,7,5)])
class Col:
    def __init__(s): s.b={}; 
    def box(s,x0,x1,y0,y1,z0,z1,m,div=None):
        x0,x1=min(x0,x1),max(x0,x1); y0,y1=min(y0,y1),max(y0,y1); n=1 if not div else max(1,int(np.ceil((y1-y0)/div))); ys=np.linspace(y0,y1,n+1); V=np.array([(x,y,z) for y in ys for x,z in((x0,z0),(x1,z0),(x1,z1),(x0,z1))]); T=[]
        for i in range(n):
            for k in range(4): a,b=i*4+k,i*4+(k+1)%4; T+=[(a,b,b+4),(a,b+4,a+4)]
        e=n*4; T+=[(0,2,1),(0,3,2),(e,e+1,e+2),(e,e+2,e+3)]; T=np.array(T); s.add(V,T,m)
    def prism(s,poly,y0,y1,m,div=None):
        """convex poly in (x,z)"""
        n=1 if not div else max(1,int(np.ceil((y1-y0)/div))); k=len(poly); V=np.array([(x,y,z) for y in np.linspace(y0,y1,n+1) for x,z in poly]); T=[]
        for i in range(n):
            for q in range(k): a,b=i*k+q,i*k+(q+1)%k; T+=[(a,b,b+k),(a,b+k,a+k)]
        e=n*k; T+=[(0,q+1,q) for q in range(1,k-1)]+[(e,e+q,e+q+1) for q in range(1,k-1)]; s.add(V,np.array(T),m)
    def add(s,V,T,m):
        a=V[T]; vol=np.einsum('ij,ij->i',a[:,0]-V.mean(0),np.cross(a[:,1]-a[:,0],a[:,2]-a[:,0])).sum()
        if vol<0: T=T[:,::-1]
        s.b.setdefault(m,[]).append((V,T))
def build(cfg):
    c=Col(); dv=.35 if cfg['wreck'] else None; W=cfg['wreck']; glass=lambda st:st in('intact','cracked','dirty')
    c.box(-XW,XW,-7.44,7.36 if not W else 7.54,-.16,0,'metal',dv)
    for sd in(1,-1):
        a,b=sd*XI,sd*XW; ed=[-7.44]+[q for d in DOORS for q in(d-DW/2,d+DW/2)]+[7.34]
        for i in range(0,len(ed),2):
            y0,y1=ed[i],ed[i+1]; ws=[(k,w) for k,w in enumerate(WINS) if y0<w<y1]
            if not ws: c.box(a,b,y0,y1,0,1.97,'metal',dv); continue
            c.box(a,b,y0,y1,0,.91,'metal',dv); c.box(a,b,y0,y1,1.81,1.97,'metal',dv); xs=[y0]+[q for k,w in ws for q in(w-WW/2,w+WW/2)]+[y1]
            for j in range(0,len(xs),2): c.box(a,b,xs[j],xs[j+1],.91,1.81,'metal',dv)
            for k,w in ws:
                if glass(cfg['wins'].get((sd,k),'intact')): c.box(sd*1.165,sd*1.18,w-WW/2,w+WW/2,.91,1.81,'glass',dv)
        for i,d in enumerate(DOORS):
            for j,e in enumerate((-1,1)):
                f=cfg['doors'][(sd,i)][j]; w=.65-f*.60
                if w<.12: continue
                c.box(sd*1.13,sd*1.18,d+e*(.65-w),d+e*.65,0,DH,'metal',dv)
        # roof: cantrail wedge and lid
        c.prism([(sd*1.10,1.97),(sd*1.20,1.97),(sd*1.05,2.30),(sd*.87,2.17)],-7.44,7.3,'metal',dv)
        for bi,yc in enumerate((-4,0,4)):
            lay=cfg['bays'].get((sd,bi),'pair'); wd=.52
            for e in(-1,1): c.box(sd*(XI-wd),sd*XI,yc+e*.815,yc+e*.90,0,1.10,'plastic')
            if lay=='bench': c.box(sd*(XI-.52),sd*XI,yc-.815,yc+.815,0,.43,'cloth'); c.box(sd*(XI-.12),sd*XI,yc-.815,yc+.815,.43,.93,'cloth')
            else:
                for e in(-1,1):
                    if (sd,bi,e) in cfg.get('noseat',()): continue
                    c.box(sd*(XI-.52),sd*XI,yc+e*.215,yc+e*.815,0,.43,'cloth'); c.box(sd*(XI-.52),sd*XI,yc+e*.69,yc+e*.815,.43,.95,'cloth')
    hole=dict(roof=(.9,3.3)) if W else None
    segs=[(-7.44,7.3)] if not W else [(-7.44,.9),(3.3,7.3)]
    for y0,y1 in segs: c.prism([(-.87,2.17),(0,2.26),(.87,2.17),(1.05,2.30),(.7,2.42),(0,2.45),(-.7,2.42),(-1.05,2.30)],y0,y1,'metal',dv)
    w=.42 if not W else .58; [c.box(sx*w,sx*XW,-7.5,-7.41,0,1.97,'metal') for sx in(-1,1)]; c.box(-w,w,-7.5,-7.41,1.95,2.2,'metal')
    if not W:
        for sx in(-1,1): c.box(sx*.36,sx*XI,6.70,6.735,0,2.1,'plastic')
        c.box(-.36,.36,6.70,6.735,1.93,2.2,'plastic'); c.box(-1.08,1.08,7.02,7.36,0,.93,'metal'); c.box(-1.15,1.15,7.28,7.47,.0,.98,'metal'); c.box(-1.10,1.10,7.24,7.32,.98,2.1,'glass')
    else:
        for sx in(-1,1): c.box(sx*.64,sx*1.15,7.28,7.44,0,.98,'metal')
    for y in cfg['bogies']: c.box(-1.08,1.08,y-1.42,y+1.42,-1.0,-.16,'metal')
    c.box(-1.05,1.05,-2.4,2.6,-.66,-.16,'metal'); return c
def main():
    import build as B, bpy, wreck
    for n,cfg in(('car_a',configs.cfgA()),('car_b',configs.cfgB())):
        B.reset(); c=build(cfg); tot=0
        for m,L in c.b.items():
            V=np.concatenate([v for v,_ in L]); o=np.cumsum([0]+[len(v) for v,_ in L]); T=np.concatenate([t+o[i] for i,(_,t) in enumerate(L)])
            V=wreck.deform(V) if cfg['wreck'] else V*[-1,-1,1]; me=bpy.data.meshes.new(m); me.from_pydata(V.tolist(),[],T.tolist()); mt=bpy.data.materials.new(m); mt['surface']=m; me.materials.append(mt); ob=bpy.data.objects.new(f'{n}_col_{m}',me); bpy.context.scene.collection.objects.link(ob); tot+=len(T)
        p=f'public/assets/train/{n}_collision.glb'; bpy.ops.export_scene.gltf(filepath=p,export_format='GLB',export_yup=True,export_extras=True,export_animations=False); print(p,tot,'tris',list(c.b))
