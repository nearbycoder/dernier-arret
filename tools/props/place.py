"""Placement engine in game coords (Y up). Used by layout.py"""
import sys,os,json,struct,math,random
import numpy as np
from scipy.spatial import ConvexHull
from scipy.spatial.transform import Rotation as Rn
try: import bpy
except ImportError: pass
from mathutils.bvhtree import BVHTree
from mathutils import Vector
ROOT=os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); OUT=ROOT+'/work/props/out'
def glb(f,want=('POSITION',)):
    b=open(f,'rb').read(); l=struct.unpack_from('<I',b,12)[0]; j=json.loads(b[20:20+l]); B=memoryview(b)[28+l:]; r=[]
    def acc(i):
        a=j['accessors'][i]; v=j['bufferViews'][a['bufferView']]; o=v.get('byteOffset',0)+a.get('byteOffset',0); t={5126:'f4',5123:'u2',5125:'u4',5121:'u1'}[a['componentType']]; n={'SCALAR':1,'VEC3':3,'VEC2':2,'VEC4':4}[a['type']]; return np.frombuffer(B,t,a['count']*n,o).reshape(-1,n)
    for nd in j['nodes']:
        if 'mesh' not in nd: continue
        T=np.array(nd.get('translation',[0,0,0])); Q=Rn.from_quat(nd.get('rotation',[0,0,0,1])).as_matrix(); S=np.array(nd.get('scale',[1,1,1]))
        for p in j['meshes'][nd['mesh']]['primitives']: r.append((j['materials'][p['material']]['name'],(acc(p['attributes']['POSITION'])*S)@Q.T+T,acc(p['indices']).reshape(-1,3).astype(np.int64)))
    return r
def eul(x=0,y=0,z=0): return Rn.from_euler('xyz',[x,y,z],degrees=True).as_matrix()
def ry(a): c,s=math.cos(a),math.sin(a); return np.array([[c,0,s],[0,1,0],[-s,0,c]])
class Prop:
    C={}
    @staticmethod
    def get(n):
        if n not in Prop.C: f=f'{OUT}/{n}.glb'; Prop.C[n]=Prop(n,f) if all(map(os.path.exists,(f,f'{ROOT}/public/assets/props/{n}.glb',f'{ROOT}/work/props/meta/{n}.json'))) else None
        return Prop.C[n]
    def __init__(s,n,f):
        s.n=n; g=glb(f); s.V=np.concatenate([x[1] for x in g]).astype(float); o=0; F=[]
        for _,v,t in g: F.append(t+o); o+=len(v)
        s.F=np.concatenate(F); s.lo,s.hi=s.V.min(0),s.V.max(0); s.dim=s.hi-s.lo; s.meta=json.load(open(f'{ROOT}/work/props/meta/{n}.json')); s._p=None; s._b=None
        try: h=ConvexHull(s.V); s.H=s.V[h.vertices]; s.hull=h
        except Exception: s.H=s.V; s.hull=None
    def bvh(s):
        if s._b is None: s._b=BVHTree.FromPolygons([Vector(v) for v in s.V],[tuple(int(i) for i in t) for t in s.F])
        return s._b
    def poses(s):
        """stable resting orientations [(R,prob)]: hull facets whose polygon contains the projected centre of mass"""
        if s._p is None:
            h=s.hull; com=(s.lo+s.hi)/2*.5+s.H.mean(0)*.5; fac={}
            for i,e in enumerate(h.equations): fac.setdefault(tuple((e[:3]*8).round().astype(int)),[]).append(i)
            r=[]; tot=0
            for k,ii in fac.items():
                n=h.equations[ii,:3].mean(0); n/=np.linalg.norm(n); P=s.V[np.unique(h.simplices[ii])]; A=np.cross(n,[1,0,0] if abs(n[0])<.8 else [0,1,0]); A/=np.linalg.norm(A); B=np.cross(n,A); q=np.stack([(P-com)@A,(P-com)@B],-1)
                if len(q)<3: continue
                try: e=ConvexHull(q).equations
                except Exception: continue
                m=(-e[:,2]).min()
                if m<=0: continue
                hgt=-(P-com)@n; w=math.atan2(m,max(abs(hgt.mean()),1e-4)); R=Rn.align_vectors([[0,-1,0]],[n])[0].as_matrix(); r.append((R,w**2)); tot+=w**2
            r.sort(key=lambda x:-x[1]); s._p=[(R,w/tot) for R,w in r[:8] if w/tot>.03] or [(np.eye(3),1)]
        return s._p
class World:
    def __init__(s,tris,seed=1):
        V=tris.reshape(-1,3); s.base=BVHTree.FromPolygons([Vector(v) for v in V],[(i,i+1,i+2) for i in range(0,len(V),3)]); s.r=random.Random(seed); s.inst=[]; s.col=[]; s.sup=[]; s.foot=[]; s.missing={}; s.story=None; s.rej=0
    def ray(s,x,y,z,props=False,d=(0,-1,0),mx=30):
        o=Vector((x,y,z)); D=Vector(d); h=s.base.ray_cast(o,D,mx); best=(h[0],h[1],h[3]) if h[0] else (None,None,1e9)
        if props:
            for P,R,T,sc,c,rad in s.sup:
                if d[1] and (x-c[0])**2+(z-c[2])**2>rad*rad: continue
                lo=Vector(R.T@(np.array((x,y,z))-T)/sc); ld=Vector(R.T@np.array(d)); k=P.bvh().ray_cast(lo,ld,mx/sc)
                if k[0] and k[3]*sc<best[2]: q=R@np.array(k[0])*sc+T; best=(Vector(q),Vector(R@np.array(k[1])),k[3]*sc)
        return best
    def gy(s,x,z,yf=2.4,props=False): h=s.ray(x,yf,z,props); return h[0].y if h[0] else None
    def poly(s,p):
        q=p[:,[0,2]]
        try: return q[ConvexHull(q).vertices]
        except Exception: return q
    @staticmethod
    def sat(a,b):
        for p in(a,b):
            e=np.roll(p,-1,0)-p; n=np.stack([-e[:,1],e[:,0]],-1); A=a@n.T; B=b@n.T
            if ((A.max(0)<=B.min(0)+1e-3)|(B.max(0)<=A.min(0)+1e-3)).any(): return False
        return True
    def hits(s,poly,y0,y1,shrink=.96):
        c=poly.mean(0); p=(poly-c)*shrink+c
        for q,a,b in s.foot:
            if y0<b-.02 and y1>a+.02 and np.hypot(*(q.mean(0)-c))<4 and s.sat(p,q): return True
        return False
    def put(s,name,R,T,sc=1.,col=None,cast=None,support=None,foot=True):
        P=Prop.get(name); R=np.asarray(R,float); T=np.asarray(T,float); m=P.meta; p=P.H*sc@R.T+T; h=np.ptp(p[:,1]); cls=m.get('cls'); y0,y1=p[:,1].min(),p[:,1].max()
        s.inst.append(dict(glb=f'/assets/props/{name}.glb',pos=[round(float(v),4) for v in T],rot=[round(float(v),5) for v in Rn.from_matrix(R).as_quat()],scale=round(float(sc),4),castShadow=bool(cast if cast is not None else (cls!='scatter' and max(P.dim)*sc>=.35)),surface=m['surface'],name=s.story or 'scatter'))
        big=h>.3 and min(np.ptp(p[:,0]),np.ptp(p[:,2]))>.22 and cls!='scatter'
        if col if col is not None else big: sz=P.dim*sc*np.array([.92,.97,.92]); c=R@((P.lo+P.hi)/2*sc)+T; q=Rn.from_matrix(R).as_quat(); f=R@np.array([0,0,1]); s.col.append(dict(pos=c.round(3).tolist(),size=np.maximum(sz,.03).round(3).tolist(),rot=q.round(5).tolist(),i=len(s.inst)-1,surface=m['surface'],center=c.round(3).tolist(),half=(sz/2).round(3).tolist(),yaw=round(math.atan2(f[0],f[2]),4),name=name))
        if support if support is not None else (h>.12 and cls!='scatter'): c=(p.max(0)+p.min(0))/2; s.sup.append((P,R,T,sc,c,float(np.hypot(np.ptp(p[:,0]),np.ptp(p[:,2]))/2+.02)))
        if foot and h>.07 and cls!='scatter': s.foot.append((s.poly(p),y0,y1))
        return dict(P=P,R=R,T=T,sc=sc,top=y1,y0=y0,p=p,name=name)
    def place(s,name,x,z,yaw=None,rest=None,sc=1.,yf=2.4,on=False,align=None,sink=.004,force=True,tol=.1,col=None,wall=None,gap=.015,jit=0,cast=None,avoid=False,y=None):
        """yaw radians (None random). rest: None upright | 'any' stable pose | int | 3x3. wall: ('x',±val) or ('z',val) pushes the prop so its extreme touches the plane"""
        P=Prop.get(name)
        if P is None: s.missing[name]=s.missing.get(name,0)+1; return None
        if yf==2.4 and (abs(z+28)>9 or abs(x)>5.6): yf=1.1   # away from the mound: never land on poster frames / cornices
        r=s.r; yaw=r.random()*6.283 if yaw is None else yaw+r.uniform(-jit,jit)
        if rest is None: L=np.eye(3)
        elif isinstance(rest,str):
            ps=P.poses(); t=r.random()*sum(w for _,w in ps); L=ps[0][0]
            for q,w in ps:
                t-=w
                if t<=0: L=q; break
        elif isinstance(rest,int): L=P.poses()[min(rest,len(P.poses())-1)][0]
        else: L=np.asarray(rest)
        R=ry(yaw)@L; p=P.H*sc@R.T
        if wall:
            a='xz'.index(wall[0])*2; v=wall[1]; sg=wall[2] if len(wall)>2 else (1 if v>0 else -1); off=(v-gap-p[:,a].max()) if sg>0 else (v+gap-p[:,a].min()); x,z=(off,z) if a==0 else (x,off)
        elif y is None or y<1:   # keep footprints out of the walls
            lo,hi=p[:,0].min()+x,p[:,0].max()+x
            if 3<x<7.5 and hi>7.4 and not(20<z<27.1 or -19.2<z<-16.8 or -6.2<z<-.9): x-=hi-7.4
            elif -7.5<x<-3 and lo<-7.4 and not(10.3<z<13.7 or -15.5<z<-12.6): x+=-7.4-lo
            elif -15.5<x<-12.5 and not(-1.6<z<1.9):
                if lo<-15.42: x+=-15.42-lo
                elif hi>-12.58 and not(10.3<z<13.7 or z<-12.6): x-=hi+12.58
        flat=P.meta.get('cls')=='scatter'; align=flat if align is None else align
        lowy=p[:,1].min(); low=p[p[:,1]<lowy+max(.03,.05*np.ptp(p[:,1]))]
        if flat: low=P.V[::max(1,len(P.V)//24)]*sc@R.T
        if len(low)>18: low=low[np.linspace(0,len(low)-1,18).astype(int)]
        G=[(q,s.gy(x+q[0]*.92,z+q[2]*.92,yf,on)) for q in low]; G=[(q,g) for q,g in G if g is not None]
        if not G: s.rej+=1; return None
        g=np.array([h for _,h in G])
        if align and len(G)>5:
            Q=np.array([[q[0],q[2],1] for q,_ in G]); c,res,_,_=np.linalg.lstsq(Q,g,rcond=None); e=np.abs(Q@c-g).max(); n=np.array([-c[0],1,-c[1]]); n/=np.linalg.norm(n)
            if n[1]<.7 or (e>tol*1.6 and not force): s.rej+=1; return None
            A=Rn.align_vectors([n],[[0,1,0]])[0].as_matrix(); R=A@R; p=P.H*sc@R.T; Y=c[2]-(0 if flat else (p[:,1]-(-p[:,0]*n[0]-p[:,2]*n[2])/n[1]).min())-sink
        else:
            if np.ptp(g)>tol and not force: s.rej+=1; return None
            Y=max(h-q[1] for q,h in G)-sink
        if y is not None: Y=y-lowy
        T=np.array([x,Y,z]); p=p+T
        if avoid and s.hits(s.poly(p),p[:,1].min(),p[:,1].max()): s.rej+=1; return None
        return s.put(name,R,T,sc,col,cast)
    def on(s,base,name,u=.5,v=.5,yaw=None,rest=None,sc=1.):
        """put on top of a placed prop at footprint fraction u,v"""
        if not base: return None
        lo,hi=base['p'].min(0),base['p'].max(0); return s.place(name,lo[0]+(hi[0]-lo[0])*u,lo[2]+(hi[2]-lo[2])*v,yaw,rest,sc,yf=hi[1]+.4,on=True,col=False)
    def lean(s,name,wx,z,ang=12,axis='x',roll=0,sc=1.,x=None,yf=1.2):
        """longest axis up, thin axis to the wall, leaning ang° . wall plane coordinate wx on axis"""
        P=Prop.get(name)
        if P is None: s.missing[name]=s.missing.get(name,0)+1; return None
        o=np.argsort(-P.dim); L=np.zeros((3,3)); L[1,o[0]]=1; L[2,o[1]]=1; L[0,o[2]]=1
        if np.linalg.det(L)<0: L[2]*=-1
        sg=1 if wx>0 else -1
        if axis=='z': L=ry(math.pi/2)@L; T=eul(ang*sg,0,0)
        else: T=eul(0,0,-ang*sg)
        R=T@eul(0,roll,0)@L; return s.place(name,wx if axis=='x' else x,z if axis=='x' else wx,0,R,sc,yf=yf,wall=(axis,wx,sg),align=False)
    def scatter(s,names,n,box,k=1,edge=None,**kw):
        """n random props in xz box (x0,x1,z0,z1); edge=('x',v,falloff) biases toward a wall"""
        x0,x1,z0,z1=box; c=0
        for _ in range(n):
            for t in range(6):
                x,z=s.r.uniform(x0,x1),s.r.uniform(z0,z1)
                if edge: d=abs(s.r.expovariate(1/edge[2])); v=edge[1]-math.copysign(min(d,abs(x1-x0) if edge[0]=='x' else abs(z1-z0)),edge[1]-((x0+x1)/2 if edge[0]=='x' else (z0+z1)/2)); x,z=(v,z) if edge[0]=='x' else (x,v)
                if s.place(s.r.choice(names),x,z,**{'rest':'any','force':False,'avoid':True,**kw}): c+=1; break
        return c
    def pile(s,items,c,half,walls=(),frames=140,h0=.5,step=.45,seed=0,floor=None,col=True):
        """rigid-body drop of items (name|(name,scale)) into the region c(x,z)±half; walls=[('x',v,sign)…]"""
        import bpy
        items=[(i,1.) if isinstance(i,str) else i for i in items]
        for n,_ in items:
            if Prop.get(n) is None: s.missing[n]=s.missing.get(n,0)+1
        items=[i for i in items if Prop.get(i[0])]
        if not items: return []
        r=random.Random(seed); bpy.ops.wm.read_factory_settings(use_empty=True); sc=bpy.context.scene; sc.gravity=(0,-9.81,0); bpy.ops.rigidbody.world_add(); w=sc.rigidbody_world; w.substeps_per_frame=12; w.solver_iterations=20; w.point_cache.frame_end=frames
        def add(name,V,F,act,fric=.75):
            me=bpy.data.meshes.new(name); me.from_pydata([tuple(v) for v in V],[],F); o=bpy.data.objects.new(name,me); sc.collection.objects.link(o); bpy.context.view_layer.objects.active=o; bpy.ops.rigidbody.object_add(); b=o.rigid_body; b.type='ACTIVE' if act else 'PASSIVE'; b.collision_shape='CONVEX_HULL' if act else 'MESH'; b.friction=fric; b.restitution=.05; b.use_margin=True; b.collision_margin=.004; b.linear_damping=.15; b.angular_damping=.3; return o
        # local floor patch sampled from the level
        X=np.linspace(c[0]-half[0]-1.2,c[0]+half[0]+1.2,22); Z=np.linspace(c[1]-half[1]-1.2,c[1]+half[1]+1.2,22); yf=(floor if floor is not None else (s.gy(*c) or 0))+1.6; V=[(x,(s.gy(x,z,yf) if s.gy(x,z,yf) is not None else yf-1.6),z) for x in X for z in Z]; add('floor',V,[(i*22+j,i*22+j+1,(i+1)*22+j+1,(i+1)*22+j) for i in range(21) for j in range(21)],False)
        for a,v,sg in walls:
            e=np.array([half[0]+3,3,half[1]+3],float); k=0 if a=='x' else 2; e[k]=.2; cc=np.array([c[0],yf,c[1]],float); cc[k]=v+sg*.2; B=[cc+e*np.array(q) for q in((-1,-1,-1),(-1,-1,1),(-1,1,-1),(-1,1,1),(1,-1,-1),(1,-1,1),(1,1,-1),(1,1,1))]; o=add('w',B,[(0,1,3,2),(4,6,7,5),(0,4,5,1),(2,3,7,6),(0,2,6,4),(1,5,7,3)],False,.3)
        obs=[]
        for i,(n,sc_) in enumerate(items):
            P=Prop.get(n); h=P.H*sc_; ce=h.mean(0); q=ConvexHull(h-ce); o=add(n,h-ce,[tuple(int(k) for k in t) for t in q.simplices],True); o.rigid_body.mass=max(2,np.prod(np.ptp(h,axis=0))*300); o.rotation_mode='QUATERNION'
            L=P.poses()[r.randrange(min(3,len(P.poses())))][0]; R=ry(r.random()*6.283)@eul(r.uniform(-20,20),0,r.uniform(-20,20))@L; k=Rn.from_matrix(R).as_quat(); o.rotation_quaternion=(k[3],k[0],k[1],k[2]); o.location=(c[0]+r.uniform(-1,1)*half[0]*.8,yf-1.6+h0+i*step,c[1]+r.uniform(-1,1)*half[1]*.8); obs.append((o,n,sc_,ce))
        for f in range(1,frames+1): sc.frame_set(f)
        dg=bpy.context.evaluated_depsgraph_get(); res=[]
        for o,n,k,ce in obs:
            M=np.array(o.evaluated_get(dg).matrix_world); R=M[:3,:3]; R/=np.linalg.norm(R,axis=0); T=M[:3,3]-R@ce
            if abs(M[0,3]-c[0])>half[0]+1.3 or abs(M[2,3]-c[1])>half[1]+1.3 or M[1,3]<yf-2.8: continue
            res.append(s.put(n,R,T,k,col=None if col else False))
        return res
