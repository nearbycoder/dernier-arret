"""proc.py [regex] — props modelled/simulated in bpy."""
import sys,os,random,traceback; sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from lib import *
from mathutils import noise as mn
ART=ROOT+'/work/props/art/'; TX=ROOT+'/work/src/polyhaven/'
def im(f,nc=False):
    i=bpy.data.images.load(f,check_existing=True); i.colorspace_settings.name='Non-Color' if nc else 'sRGB'; return i
def phmat(name,tex,opt,tint=None):
    d=TX+tex+'/'; fs=os.listdir(d); g=lambda k:d+next(f for f in fs if k in f)
    m=bpy.data.materials.new(name); B=im(g('_diff')); O=im(g('_arm'),1); NM=im(g('_nor_gl'),1)
    if tint is not None:
        a=np.empty(B.size[0]*B.size[1]*4,np.float32); B.pixels.foreach_get(a); a=a.reshape(-1,4); l=a[:,:3]@np.array([.3,.6,.1]); s=tint.get('sat',1); a[:,:3]=np.clip((l[:,None]*(1-s)+a[:,:3]*s)*np.array(tint.get('mul',(1,1,1))),0,1); a=a.astype(np.float32)
        B2=bpy.data.images.new(name+'_b',*B.size); B2.pixels.foreach_set(a.ravel()); B2.pack(); B=B2
    finalmat(m,B,O,NM,opt); return m
def simple(name,col,rough=.6,metal=0,**k):
    m=bpy.data.materials.new(name); m.use_nodes=True; b=next(n for n in m.node_tree.nodes if n.type=='BSDF_PRINCIPLED'); b.inputs['Base Color'].default_value=(*col,1); b.inputs['Roughness'].default_value=rough; b.inputs['Metallic'].default_value=metal; return m
def imgmat(name,f,rough=.75,metal=0):
    m=simple(name,(1,1,1),rough,metal); b=next(n for n in m.node_tree.nodes if n.type=='BSDF_PRINCIPLED'); t=N(m.node_tree,'ShaderNodeTexImage',image=im(f)); m.node_tree.links.new(t.outputs[0],b.inputs['Base Color']); return m
class MB:
    """mesh builder with uv+material index"""
    def __init__(s): s.v=[];s.f=[];s.uv=[];s.mi=[]
    def add(s,v,f,uv,mi=0):
        o=len(s.v); s.v+= [tuple(x) for x in v]; s.f+=[tuple(i+o for i in q) for q in f]; s.uv+=uv; s.mi+=[mi]*len(f)
    def obj(s,name,mats,smooth=None):
        me=bpy.data.meshes.new(name); me.from_pydata(s.v,[],s.f); ul=me.uv_layers.new(name='UVMap'); ul.data.foreach_set('uv',np.array([c for u in s.uv for c in u],np.float32).ravel()); [me.materials.append(m) for m in mats]; me.polygons.foreach_set('material_index',s.mi); me.update(); o=bpy.data.objects.new(name,me); bpy.context.collection.objects.link(o)
        if smooth is not None: shade(o,smooth)
        return o
def hull(pts):
    bm=bmesh.new(); [bm.verts.new(p) for p in pts]; r=bmesh.ops.convex_hull(bm,input=bm.verts[:]); bmesh.ops.delete(bm,geom=[g for g in r['geom_unused']+r['geom_interior'] if isinstance(g,bmesh.types.BMVert)],context='VERTS'); bm.verts.index_update(); v=[x.co.copy() for x in bm.verts]; f=[[l.index for l in q.verts] for q in bm.faces]; bm.free(); return v,f
def boxuv(v,f,s,off=(0,0)):
    r=[]
    for q in f:
        a=[Vector(v[i]) for i in q]; n=(a[1]-a[0]).cross(a[2]-a[0]); k=max(range(3),key=lambda i:abs(n[i])); i,j=[(1,2),(0,2),(0,1)][k]; r.append([(p[i]*s+off[0],p[j]*s+off[1]) for p in a])
    return r
def box(b,c,e,s=1,mi=0,m=None,off=(0,0)):
    x,y,z=[k/2 for k in e]; v=[Vector((a*x,bb*y,cc*z)) for a in(-1,1) for bb in(-1,1) for cc in(-1,1)]; f=[(0,1,3,2),(4,6,7,5),(0,4,5,1),(2,3,7,6),(0,2,6,4),(1,5,7,3)]; uv=boxuv(v,f,s,off)
    if m is not None: v=[m@p for p in v]
    b.add([p+Vector(c) for p in v],f,uv,mi)
def tube(b,pts,r,n=6,mi=0,us=1,vs=1,cap=True):
    pts=[Vector(p) for p in pts]; V_=[];F_=[];U=[]; T=(pts[1]-pts[0]).normalized(); up=Vector((0,0,1)) if abs(T.z)<.9 else Vector((1,0,0)); A=T.cross(up).normalized(); L=0
    for i,p in enumerate(pts):
        t=((pts[min(i+1,len(pts)-1)]-pts[max(i-1,0)])).normalized(); A=(A-t*A.dot(t)).normalized(); B=t.cross(A); L+= (p-pts[i-1]).length if i else 0
        rr=r(i/(len(pts)-1)) if callable(r) else r
        for k in range(n): a=2*math.pi*k/n; V_.append(p+(A*math.cos(a)+B*math.sin(a))*rr)
        if i:
            for k in range(n): k2=(k+1)%n; F_.append(((i-1)*n+k,(i-1)*n+k2,i*n+k2,i*n+k)); U.append([(k/n*us,(L-(p-pts[i-1]).length)*vs),((k+1)/n*us,(L-(p-pts[i-1]).length)*vs),((k+1)/n*us,L*vs),(k/n*us,L*vs)])
    if cap: F_.append(tuple(range(n-1,-1,-1))); U.append([(0,0)]*n); m=(len(pts)-1)*n; F_.append(tuple(m+k for k in range(n))); U.append([(0,0)]*n)
    b.add(V_,F_,U,mi)
def eul(x=0,y=0,z=0): return Euler((x,y,z)).to_matrix()
def fin(o,name,opt): opt={**opt,'name':name}; ground(o,0,opt.get('center',False)) if opt.get('gr',True) else None; [m.__setitem__('surface',opt['surface']) for m in o.data.materials]; export(o,opt)
Rn=random.Random
BUILD={}
def prop(*names):
    def d(f): BUILD[names]=f; return f
    return d
def scatter_pos(r,R,k=1.6): a=r.random()*6.283; d=R*r.random()**k; return d*math.cos(a),d*math.sin(a),d/R
# ───── debris scatters (tiling materials: crisp at any distance)
@prop('chips_a','chips_b','chips_c')
def chips():
    for i,n in enumerate(['chips_a','chips_b','chips_c']):
        reset(); r=Rn(40+i); b=MB(); R=[.75,1.0,.55][i]; mats=[phmat('conc','granular_concrete',dict(surface='concrete'),dict(sat=.4,mul=(.62,.6,.57))),phmat('brick','red_brick_plaster_patch_02',dict(surface='concrete'),dict(sat=.6,mul=(.75,.7,.65)))]
        for q in range([150,170,110][i]):
            x,y,d=scatter_pos(r,R,[.75,.62,.9][i]); s=(.004+.028*r.random()**3.2+(.035 if r.random()<.05 else 0))*(1.15-.6*d); e=[s*r.uniform(.6,1.6) for _ in range(2)]+[s*r.uniform(.35,.9)]; pts=[Vector([r.gauss(0,1) for _ in range(3)]).normalized() for _ in range(5 if s<.012 else 8)]; m=eul(r.uniform(-.3,.3),r.uniform(-.3,.3),r.random()*6.3); pts=[m@Vector([p[k]*e[k] for k in range(3)]) for p in pts]; zm=min(p.z for p in pts); pts=[p+Vector((x,y,-zm-s*.12)) for p in pts]; v,f=hull(pts); b.add(v,f,boxuv(v,f,2.2,(r.random(),r.random())),0 if r.random()<.86 else 1)
        o=b.obj(n,mats,35); fin(o,n,dict(surface='concrete',size=1024,gr=False,cls='scatter'))
def tilemat():
    """512 atlas: left 3/4 glazed bevelled tile faces with crackle, right 1/4 clay body"""
    S=512; r=np.random.default_rng(4); rep=lambda k:np.asarray(bpy_noise(S,k,r))
    n1,n2=rep(4),rep(24); a=np.ones((S,S,3),np.float32)*np.array([.60,.575,.49]); a*=1-np.clip(n1-.35,0,1)[...,None]*np.array([.3,.4,.6]); ck=np.abs(rep(18)-.5); ck2=np.abs(rep(9)-.5); c=np.clip(1-np.minimum(ck,ck2)*55,0,1)*.45; a*=(1-c)[...,None]
    H=np.ones((S,S),np.float32)*0; x=np.arange(S); L=384
    # 2x4 tiles 192x... each tile 192px wide × 96px tall region
    tx=(x[:L]%192)/192*.15; ty=(x%96)/96*.075; dx=np.minimum(tx,.15-tx); dy=np.minimum(ty,.075-ty); bev=np.minimum(np.minimum(dx[None,:],dy[:,None])/.009,1); H[:,:L]=bev*.0022; edge=np.clip(1-np.minimum(dx[None,:],dy[:,None])/.004,0,1); a[:,:L]*=(1-edge*.35)[...,None]
    n3=rep(40); clay=np.array([.36,.22,.135])*(.7+.6*n3[:,L:,None]); a[:,L:]=clay; H[:,L:]=n3[:,L:]*.0012
    px=.15/192; gy,gx=np.gradient(H,px); nm=np.stack([-gx,-gy,np.ones_like(gx)],-1); nm/=np.linalg.norm(nm,axis=-1,keepdims=True); rg=np.full((S,S),.22,np.float32)+np.clip(n1-.45,0,1)*.9+c*.4; rg[:,L:]=.92
    def I(nm_,arr,nc): i=bpy.data.images.new(nm_,S,S); i.colorspace_settings.name='Non-Color' if nc else 'sRGB'; z=np.ones((S,S,4),np.float32); z[...,:3]=arr; i.pixels.foreach_set(z.ravel()); i.pack(); return i
    m=bpy.data.materials.new('tile'); finalmat(m,I('tile_base',np.clip(a,0,1)**(1/2.2)*.98,0),I('tile_orm',np.stack([np.ones((S,S)),np.clip(rg,0,1),np.zeros((S,S))],-1),1),I('tile_nrm',nm*.5+.5,1),dict(surface='tile')); return m
def bpy_noise(S,k,r):
    from PIL import Image
    a=np.zeros((S,S),np.float32); amp=1
    for i in range(5): q=k*2**i; q=min(q,S); a+=np.asarray(Image.fromarray(np.uint8(r.random((q,q))*255)).resize((S,S),Image.BICUBIC),np.float32)/255*amp; amp*=.55
    a-=a.min(); return a/a.max()
def shard(r,full=.12):
    """polygon in tile space 0..150 x 0..75 mm"""
    from mathutils.geometry import convex_hull_2d
    P=[(0,0),(.15,0),(.15,.075),(0,.075)]
    if r.random()<full: return P
    for _ in range(r.choice([1,2,2,3])):
        cx,cy=r.uniform(.03,.12),r.uniform(.015,.06); t=r.random()*6.283; nx,ny=math.cos(t),math.sin(t); o=nx*cx+ny*cy; Q=[]
        for i in range(len(P)):
            a,b=P[i],P[(i+1)%len(P)]; da,db=nx*a[0]+ny*a[1]-o,nx*b[0]+ny*b[1]-o
            if da<=0: Q.append(a)
            if da*db<0: k=da/(da-db); Q.append((a[0]+(b[0]-a[0])*k,a[1]+(b[1]-a[1])*k))
        if len(Q)>=3: P=Q
    return P
def addshard(b,r,M,T,full=.12,flip=False,sc=1):
    P=shard(r,full); cx=sum(p[0] for p in P)/len(P); cy=sum(p[1] for p in P)/len(P); th=.008; n=len(P); tu,tv=r.randrange(2)*192/512,r.randrange(5)*96/512; j=r.uniform(.0,.002)
    top=[Vector(((p[0]-cx)*sc,(p[1]-cy)*sc,th/2)) for p in P]; bot=[Vector((p.x*.97,p.y*.97,-th/2)) for p in top]; v=[M@p+T for p in top+bot]; f=[tuple(range(n)),tuple(range(2*n-1,n-1,-1))]; uv=[[(tu+p[0]/.15*192/512,tv+p[1]/.075*96/512) for p in P],[(.76+ (P[i][0])/.15*.22,.1+P[i][1]*4) for i in range(n-1,-1,-1)]]
    for i in range(n): k=(i+1)%n; f.append((i,i+n,k+n,k)); u=.76+r.random()*.1; uv.append([(u,.2),(u+.03,.2),(u+.03,.4),(u,.4)])
    b.add(v,f,uv,0)
@prop('tile_shard_a','tile_shard_b','tile_scatter_a','tile_scatter_b','tile_scatter_c','tile_heap')
def tiles():
    for i,(n,cnt,R,h) in enumerate([('tile_shard_a',1,0,0),('tile_shard_b',3,.1,0),('tile_scatter_a',70,.8,0),('tile_scatter_b',110,1.0,.0),('tile_scatter_c',38,.5,0),('tile_heap',240,.62,.2)]):
        reset(); r=Rn(70+i); b=MB(); m=tilemat()
        for q in range(cnt):
            x,y,d=scatter_pos(r,R,.75 if not h else .7) if R else (0,0,0); z=.005+ (h*(1-d)**1.3*r.random() if h else r.random()*.006); tl=.09 if not h else .6; fl=r.random()<.3; M=eul(r.uniform(-tl,tl)+(math.pi if fl else 0),r.uniform(-tl,tl),r.random()*6.283); addshard(b,r,M,Vector((x,y,z+.001*q/cnt)),.1 if cnt>1 else 0,sc=1)
        o=b.obj(n,[m],30); fin(o,n,dict(surface='tile',size=512,gr=False,cls='scatter' if cnt>3 else 'small'))
@prop('glass_scatter')
def glass():
    reset(); r=Rn(5); b=MB()
    for q in range(120):
        x,y,d=scatter_pos(r,.6,.7); s=.006+.05*r.random()**3; a0=r.random()*6; k=r.choice([3,4,4,5]); P=[(x+s*r.uniform(.4,1.2)*math.cos(a0+6.283*i/k),y+s*r.uniform(.4,1.2)*math.sin(a0+6.283*i/k),.003+r.random()*.004) for i in range(k)]; Q=[(p[0],p[1],p[2]-.003) for p in P]; f=[tuple(range(k)),tuple(range(2*k-1,k-1,-1))]+[(i,i+k,(i+1)%k+k,(i+1)%k) for i in range(k)]; b.add(P+Q,f,[[(.5,.5)]*len(g) for g in f])
    m=bpy.data.materials.new('gl'); m.use_nodes=True; bs=m.node_tree.nodes['Principled BSDF']; bs.inputs['Base Color'].default_value=(.16,.2,.19,1); bs.inputs['Roughness'].default_value=.06; m['kind']='default'; fin(b.obj('glass_scatter',[m]),'glass_scatter',dict(surface='glass',gr=False,cls='scatter'))
# ───── paper
PR=json.load(open(ART+'paper.json')) if os.path.exists(ART+'paper.json') else {}
def papermat():
    m=bpy.data.materials.new('paper'); finalmat(m,im(ART+'paper.png'),None,None,dict(surface='wood',double=True,rough=.82,kind='default')); return m
def sheet(b,r,key,T,yaw,w,curl=1,n=5,back=False,wet=0):
    x,y,pw,ph=PR[key]; h=w*ph/pw; c1=r.uniform(-.25,.25)*curl; amp=r.uniform(.05,.22)*w*curl; ph1=r.random()*6; dirc=r.random()*3.14; crn=r.randrange(4); V_=[];F_=[];U=[]
    M=eul(r.uniform(-.03,.03),r.uniform(-.03,.03),yaw)
    for j in range(n+1):
        for i in range(n+1):
            u,v=i/n,j/n; px,py=(u-.5)*w,(v-.5)*h; k=(px*math.cos(dirc)+py*math.sin(dirc))/w; z=amp*max(0,k*2.2)**2*.7+amp*.25*(1+math.sin(k*6+ph1))*abs(k)+.004*r.random()*curl
            du=[u+v,1-u+v,u+1-v,2-u-v][crn]; z+=max(0,.45-du)**1.5*w*.5*curl; V_.append(M@Vector((px*(1-abs(z)/w*.4),py*(1-abs(z)/w*.3),z))+Vector(T))
    zm=min(p.z for p in V_)-T[2]; V_=[p-Vector((0,0,zm-.0015)) for p in V_]
    uv=lambda i,j:((x+2+(pw-4)*(i/n if not back else 1-i/n))/1024,1-(y+2+(ph-4)*(1-j/n))/1024)
    for j in range(n):
        for i in range(n): a=j*(n+1)+i; F_.append((a,a+1,a+n+2,a+n+1)); U.append([uv(i,j),uv(i+1,j),uv(i+1,j+1),uv(i,j+1)])
    b.add(V_,F_,U)
def crumple(b,r,key,T,s):
    x,y,pw,ph=PR[key]; bm=bmesh.new(); bmesh.ops.create_icosphere(bm,subdivisions=2,radius=1); o=Vector([r.random()*50 for _ in range(3)])
    for v in bm.verts: v.co*=s*(.75+.5*mn.noise(v.co*2.3+o)+.25*mn.noise(v.co*5+o)); v.co.z*=.8
    zm=min(v.co.z for v in bm.verts); V_=[v.co+Vector(T)-Vector((0,0,zm)) for v in bm.verts]; F_=[[v.index for v in f.verts] for f in bm.faces]; b.add(V_,F_,[[((x+pw*(.5+.45*math.sin(V_[i].x*17/s*.06)))/1024,1-(y+ph*(.5+.45*math.sin((V_[i].y+V_[i].z)*17/s*.06)))/1024) for i in f] for f in F_]); bm.free()
@prop('papers_a','papers_b','papers_c','leaflets_a','tickets_a','news_open','news_flat','paper_ball','forms_stack')
def papers():
    N_=['news_a','news_b','news_c']; L_=['evac','evac_b','disparu','form']; T_=[f'tk{i}' for i in range(6)]
    J=[('papers_a',.9,[('n',5),('l',6),('t',7),('b',2)]),('papers_b',1.1,[('n',3),('l',9),('t',4),('b',3)]),('papers_c',.6,[('n',2),('l',4),('t',3),('b',1)]),('leaflets_a',.8,[('l',14)]),('tickets_a',.6,[('t',34)]),('news_open',.01,[('n',1)]),('news_flat',.03,[('N',1)]),('paper_ball',.0,[('b',1)]),('forms_stack',.05,[('f',11)])]
    for q,(n,R,its) in enumerate(J):
        reset(); r=Rn(90+q); b=MB(); z=0
        for k,c in its:
            for _ in range(c):
                x,y,d=scatter_pos(r,R,.6) if R else (0,0,0); yaw=r.random()*6.283
                if k in 'nN': sheet(b,r,r.choice(N_),(x,y,z),yaw,.38,.8 if k=='n' else .25,7,r.random()<0)
                if k=='l': sheet(b,r,r.choice(L_),(x,y,z),yaw,.21,r.choice([.25,.6,1.1]),5)
                if k=='f': sheet(b,r,r.choice(L_),(x,y,z*1.6),r.gauss(0,.25),.21,.12,4)
                if k=='t': sheet(b,r,r.choice(T_),(x,y,z),yaw,.057,.5,2)
                if k=='b': crumple(b,r,r.choice(N_+L_+['blank']),(x,y,0),r.uniform(.03,.055))
                z+=.0007
        fin(b.obj(n,[papermat()],80),n,dict(surface='wood',size=1024,gr=False,cls='scatter' if R>.3 else 'small'))
# ───── steel
def wob(r,p,a): return Vector([p[i]+r.uniform(-a,a) for i in range(3)])
def bez(P,n):
    P=[Vector(p) for p in P]; out=[]
    for s in range(n+1):
        t=s/n*(len(P)-1); i=min(int(t),len(P)-2); u=t-i; p0,p1,p2,p3=P[max(i-1,0)],P[i],P[i+1],P[min(i+2,len(P)-1)]; out.append(.5*((2*p1)+(-p0+p2)*u+(2*p0-5*p1+4*p2-p3)*u*u+(-p0+3*p1-3*p2+p3)*u**3))
    return out
@prop('rebar_a','rebar_b','rebar_hang')
def rebar():
    for q,n in enumerate(['rebar_a','rebar_b','rebar_hang']):
        reset(); r=Rn(20+q); b=MB(); m=phmat('rust','rusty_metal_02',dict(surface='metal'),dict(mul=(.62,.52,.45)))
        if q==0:
            for i in range(9): y=(i-4)*.12+r.uniform(-.04,.04); tube(b,bez([(-1.1+r.uniform(-.2,.2),y,.02),(-.3,y+r.uniform(-.1,.1),.03+r.random()*.05),(.4,y+r.uniform(-.2,.2),.1+r.random()*.2),(1.0,y+r.uniform(-.4,.4),.35+r.random()*.6)],12),.007,6,0,1,4)
            for i in range(4): x=-.9+i*.38; tube(b,bez([(x,-.6,.035),(x+.03,0,.05),(x+r.uniform(-.1,.1),.6,.06+r.random()*.1)],8),.005,5,0,1,4)
        elif q==1:
            for i in range(7): a=r.random()*6.28; tube(b,bez([(0+r.uniform(-.2,.2),r.uniform(-.2,.2),0),(.1*math.cos(a),.1*math.sin(a),.4),(.35*math.cos(a),.35*math.sin(a),.8+r.random()*.3),(.8*math.cos(a),.8*math.sin(a),.7+r.random()*.6)],12),.007,6,0,1,4)
        else:
            for i in range(8): x=(i-3.5)*.16; tube(b,bez([(x,.25,.02),(x,.0,.0),(x+r.uniform(-.1,.1),-.3,-.12-r.random()*.2),(x+r.uniform(-.25,.25),-.55-r.random()*.3,-.5-r.random()*.8)],12),.007,6,0,1,4)
            for i in range(2): tube(b,bez([(-.62,-.1-i*.25,-.03-i*.12),(0,-.12-i*.25,-.06-i*.12),(.62,-.1-i*.25,-.04-i*.1)],8),.005,5,0,1,4)
        fin(b.obj(n,[m],50),n,dict(surface='metal',size=512,gr=False))
@prop('cables_hang_a','cables_hang_b','cables_floor','cable_coil')
def cables():
    for q,n in enumerate(['cables_hang_a','cables_hang_b','cables_floor','cable_coil']):
        reset(); r=Rn(31+q); b=MB(); mats=[simple('blk',(.022,.022,.024),.55),simple('gry',(.12,.12,.115),.6),simple('org',(.28,.09,.02),.6),simple('cop',(.45,.2,.09),.35,1)]
        if q<2:
            for i in range([11,7][q]):
                L=r.uniform(.5,[1.9,2.6][q]); x=r.uniform(-.35,.35); rr=r.choice([.005,.007,.011,.016]); y=r.uniform(-.06,.06); e=(x+r.uniform(-.35,.35),y+r.uniform(-.25,.25),-L); p=bez([(x-r.uniform(-.2,.3),y,.03),(x,y,-.06),(x+r.uniform(-.15,.15),y+r.uniform(-.1,.1),-L*.5),e],14); mi=r.choice([0,0,0,1,2]); tube(b,p,rr,6,mi); 
                if rr>.006:
                    for k in range(3): tube(b,[p[-1],p[-1]+Vector((r.uniform(-.02,.02),r.uniform(-.02,.02),-.03)),p[-1]+Vector((r.uniform(-.05,.05),r.uniform(-.05,.05),-.06))],.0018,4,3)
            for i in range(2): x0=-.45; tube(b,bez([(-.5,0,0),(-.1,r.uniform(-.1,.1),-.4-.3*i),(.55,0,.0)],14),.009,6,0)
        elif q==2:
            for i in range(5): tube(b,bez([(-1.2+r.uniform(-.2,.2),r.uniform(-.3,.3),.012)]+[(-.8+k*.4,r.uniform(-.45,.45),.012+(.02 if k%2 else 0)) for k in range(5)]+[(1.3,r.uniform(-.4,.4),.012)],30),r.choice([.008,.012]),6,r.choice([0,0,1,2]))
        else:
            for c in range(3): tube(b,[( (.24+.012*c+.02*math.sin(i*.7+c))*math.cos(i*.42),(.24+.012*c+.02*math.sin(i*.9))*math.sin(i*.42),.012+.009*c+.0009*i+.006*math.sin(i*1.3)) for i in range(62)],.0095,6,0)
            tube(b,bez([(.25,0,.03),(.45,.1,.012),(.6,-.1,.012),(.95,.0,.012)],12),.0095,6,0)
        o=b.obj(n,mats,60); o['x']=1; opt=dict(name=n,surface='plastic',size=512,tris=99999,keepuv=False,dust=.35,grime=.4,cls='med',ao=0); 
        smartuv(o); hi=o.copy(); hi.data=o.data.copy(); bpy.context.collection.objects.link(hi); bake([hi],o,512,opt); export(o,opt)
@prop('ceiling_panels','ceiling_panel_b')
def ceil():
    for q,n in enumerate(['ceiling_panels','ceiling_panel_b']):
        reset(); r=Rn(61+q); b=MB(); mats=[phmat('min','white_plaster_rough_01',dict(surface='concrete'),dict(sat=.7,mul=(.62,.58,.5))),simple('alu',(.35,.35,.34),.45,.8)]; mats[1]=phmat('alu','green_metal_rust',dict(surface='metal'),dict(sat=.15,mul=(.9,.9,.9)))
        for i in range([4,1][q]):
            P=[(-.3,-.3),(.3,-.3),(.3,.3),(-.3,.3)]
            if r.random()<.8: k=r.randrange(4); c=P[k]; a,bb=P[k-1],P[(k+1)%4]; f1,f2=r.uniform(.3,.8),r.uniform(.3,.8); P=P[:k]+[(c[0]+(a[0]-c[0])*f1,c[1]+(a[1]-c[1])*f1),(c[0]*.5+r.uniform(-.05,.05),c[1]*.5),(c[0]+(bb[0]-c[0])*f2,c[1]+(bb[1]-c[1])*f2)]+P[k+1:]
            m=eul(r.uniform(-.12,.12)-.1*i,r.uniform(-.2,.2),r.random()*6.3); T=Vector((r.uniform(-.35,.35),r.uniform(-.35,.35),.05+.075*i)) if q==0 else Vector((0,0,.03)); k=len(P); v=[m@Vector((p[0],p[1],z))+T for z in(.009,-.009) for p in P]; tri=[tuple(range(k)),tuple(range(2*k-1,k-1,-1))]+[(j,j+k,(j+1)%k+k,(j+1)%k) for j in range(k)]; b.add(v,tri,boxuv([(p[0],p[1],z) for z in(.009,-.009) for p in P],tri,1.2,(r.random(),r.random())))
        if q==0:
            for i in range(3): m=eul(0,0,r.random()*3); box(b,(r.uniform(-.2,.2),r.uniform(-.3,.3),.03+.05*i),(1.25,.024,.032),2,1,m@eul(r.uniform(-.1,.1),r.uniform(-.12,.12),0))
        fin(b.obj(n,mats,30),n,dict(surface='concrete',size=512))
def batten(b,L,tube_on=True,mi0=0):
    box(b,(0,0,.03),(L,.09,.05),1,0); 
    for s in(-1,1): box(b,(s*(L/2-.03),0,-.01),(.05,.075,.05),1,1); 
    v=[Vector((x,y,z)) for x in(-L/2+.05,L/2-.05) for y,z in((-.045,.006),(-.11,.045),(-.112,.045),(-.047,.004),(.045,.006),(.11,.045),(.112,.045),(.047,.004))]; f=[(0,8,9,1),(2,10,11,3),(4,5,13,12),(6,7,15,14)]; b.add(v,f,boxuv(v,f,1),0)
@prop('fluo_broken','fluo_hang','fluo_tube','fluo_tube_broken')
def fluo():
    W_=lambda:[phmat('wh','green_metal_rust',dict(surface='metal'),dict(sat=.2,mul=(1.5,1.45,1.3))),simple('pl',(.4,.38,.33),.5),simple('tb',(.62,.63,.6),.15),simple('al',(.5,.5,.5),.35,.9),simple('blk',(.02,.02,.02),.5)]
    for n in ['fluo_broken','fluo_hang','fluo_tube','fluo_tube_broken']:
        reset(); r=Rn(12); b=MB(); L=1.25
        def tb(x0,x1,y,z,rot=None):
            p=[Vector((x,y,z)) for x in(x0,x1)]; p=[rot@q for q in p] if rot else p; tube(b,p,.0185,10,2); 
        if n=='fluo_broken': batten(b,L); [setattr(b,'v',[tuple(eul(math.pi+.12,.05,0)@Vector(v)) for v in b.v])]; tb(-.55,-.1,.09,.02); tube(b,bez([(.6,0,0),(.75,.1,-.02),(.9,-.05,-.04),(1.05,.05,-.05)],10),.006,5,4)
        elif n=='fluo_hang':
            batten(b,L); tb(-.58,.58,0,-.02); b.v=[tuple(eul(0,.42,0)@Vector((v[0]+.6,v[1],v[2]-.03))) for v in b.v]; tube(b,[(0,0,0),(0,0,.25)],.004,5,4); tube(b,bez([(1.0,0,-.42),(1.1,.05,-.1),(1.0,0,.25)],10),.005,5,4)
        elif n=='fluo_tube': tb(-.6,.6,0,.0185); tube(b,[(-.605,0,.0185),(-.58,0,.0185)],.0192,10,3); tube(b,[(.605,0,.0185),(.58,0,.0185)],.0192,10,3)
        else:
            tb(-.6,-.12,0,.0185); tube(b,[(-.605,0,.0185),(-.58,0,.0185)],.0192,10,3)
            for i in range(26): x,y,_=scatter_pos(r,.3,.8); s=.01+.03*r.random(); a=r.random()*6; P=[(.05+x+s*math.cos(a+k*2.1),y+s*math.sin(a+k*2.1),.003+(.006 if k==1 else 0)) for k in range(3)]; b.add(P,[(0,1,2)],[[(0,0),(1,0),(0,1)]],2)
        o=b.obj(n,W_(),40); opt=dict(name=n,surface='metal',size=512,dust=.4,grime=.45,cls='med',double=True); 
        if n!='fluo_hang': ground(o,0,False)
        hi=o; lo=o.copy(); lo.data=o.data.copy(); bpy.context.collection.objects.link(lo); smartuv(lo); bake([hi],lo,512,opt); export(lo,opt)
# ───── cloth sims
def sim(cloth,frames,q=8):
    s=bpy.context.scene; s.frame_start=1; s.frame_end=frames; cloth.modifiers[-1].point_cache.frame_end=frames
    for f in range(1,frames+1): s.frame_set(f)
    dg=bpy.context.evaluated_depsgraph_get(); me=bpy.data.meshes.new_from_object(cloth.evaluated_get(dg)); o=bpy.data.objects.new('res',me); bpy.context.collection.objects.link(o); return o
def grid(w,h,n,m,z=0,name='cloth'):
    b=MB(); v=[((i/n-.5)*w,(j/m-.5)*h,z) for j in range(m+1) for i in range(n+1)]; f=[(j*(n+1)+i,j*(n+1)+i+1,(j+1)*(n+1)+i+1,(j+1)*(n+1)+i) for j in range(m) for i in range(n)]; b.add(v,f,[[((k%(n+1))/n,(k//(n+1))/m) for k in q] for q in f]); return b.obj(name,[])
def cloth_mod(o,mass=.3,bend=.5,pin=None,air=1,selfc=True):
    m=o.modifiers.new('c','CLOTH'); s=m.settings; s.quality=7; s.mass=mass; s.tension_stiffness=s.compression_stiffness=20; s.shear_stiffness=6; s.bending_stiffness=bend; s.air_damping=air; m.collision_settings.distance_min=.006; m.collision_settings.use_self_collision=selfc; m.collision_settings.self_distance_min=.004; m.collision_settings.collision_quality=3
    if pin: s.vertex_group_mass=pin
def collider(o): m=o.modifiers.new('k','COLLISION'); m.settings.thickness_outer=.006; o.collision.cloth_friction=25
def floor_():
    bpy.ops.mesh.primitive_plane_add(size=8); f=bpy.context.object; collider(f); return f
def capsule(p,q,r,r2=None):
    bpy.ops.object.metaball_add
    n=(Vector(q)-Vector(p)); b=MB(); k=7; pts=[Vector(p)+n*(i/k) for i in range(k+1)]; r2=r2 or r; tube(b,pts,lambda t:(r+(r2-r)*t),12); o=b.obj('cap',[]); 
    for c,rr in((p,r),(q,r2)): bpy.ops.mesh.primitive_uv_sphere_add(segments=14,ring_count=8,radius=rr,location=c); o=join([o,bpy.context.object],'cap')
    return o
def body(pose):
    H=[] 
    if pose==0: H=[((0,.70,.12),(0,.72,.13),.10,.10),((0,.52,.12),(0,.2,.12),.135,.13),((0,.15,.11),(0,-.02,.11),.14,.14),((-.19,.46,.09),(-.24,.18,.07),.05,.045),((-.24,.18,.07),(-.2,-.06,.07),.042,.035),((.19,.46,.09),(.27,.2,.07),.05,.045),((.27,.2,.07),(.23,-.05,.07),.042,.035),((-.09,-.05,.09),(-.12,-.46,.08),.08,.06),((-.12,-.46,.08),(-.14,-.86,.07),.055,.045),((.09,-.05,.09),(.12,-.46,.08),.08,.06),((.12,-.46,.08),(.15,-.86,.07),.055,.045),((-.14,-.88,.07),(-.17,-.9,.2),.045,.035),((.15,-.88,.07),(.2,-.9,.19),.045,.035)]
    else: H=[((-.12,.66,.12),(-.12,.68,.13),.10,.10),((-.05,.5,.14),(.06,.2,.15),.14,.13),((.06,.15,.14),(.08,.0,.14),.14,.14),((-.2,.48,.09),(-.42,.3,.06),.05,.045),((-.42,.3,.06),(-.5,.08,.05),.042,.035),((.06,-.02,.12),(-.28,-.26,.12),.085,.065),((-.28,-.26,.12),(-.02,-.58,.08),.055,.045),((.12,-.02,.1),(-.1,-.38,.08),.08,.06),((-.1,-.38,.08),(.12,-.72,.07),.055,.045),((.12,-.74,.07),(.02,-.8,.08),.04,.035)]
    o=join([capsule(*h) for h in H],'body'); m=o.modifiers.new('r','REMESH'); m.mode='VOXEL'; m.voxel_size=.02; m2=o.modifiers.new('s','SMOOTH'); m2.iterations=6; act(o); [bpy.ops.object.modifier_apply(modifier=x) for x in('r','s')]; return o
def clothmat(name,color_img,tex='rough_linen',scale=6,mul=None):
    """cotton: image * weave normal"""
    m=imgmat(name,color_img,.9); nt=m.node_tree; d=TX+tex+'/'; fs=os.listdir(d); t=N(nt,'ShaderNodeTexImage',image=im(d+next(f for f in fs if '_nor_gl' in f),1)); uv=N(nt,'ShaderNodeUVMap'); uv.uv_map='UVMap'; mp=N(nt,'ShaderNodeMapping'); mp.inputs['Scale'].default_value=(scale,scale,scale); nt.links.new(uv.outputs[0],mp.inputs[0]); nt.links.new(mp.outputs[0],t.inputs[0]); nm=N(nt,'ShaderNodeNormalMap'); nm.inputs[0].default_value=.6; nt.links.new(t.outputs[0],nm.inputs[1]); nt.links.new(nm.outputs[0],next(n for n in nt.nodes if n.type=='BSDF_PRINCIPLED').inputs['Normal']); return m
def finish_cloth(o,name,mat,opt,thick=.003,sub=1):
    o.data.materials.clear(); o.data.materials.append(mat); act(o)
    if sub: m=o.modifiers.new('s','SUBSURF'); m.levels=sub; bpy.ops.object.modifier_apply(modifier='s')
    shade(o,180); finish(o,{**dict(name=name,surface='cloth',kind='cloth',cls='large',double=True,keepuv=True,smooth=180,dust=.2,grime=.35,vgrime=.35,ext=.006),**opt})
@prop('corpse_sheet_a','corpse_sheet_b')
def corpses():
    for q,n in enumerate(['corpse_sheet_a','corpse_sheet_b']):
        reset(); r=Rn(3+q); floor_(); b=body(q); collider(b); c=grid(1.55,2.15,78,108,.42); xf(c,eul(0,0,[.03,-.12][q]).to_4x4()); a=V(c); a[:,2]+=np.array([.02*mn.noise(Vector((p[0]*3,p[1]*3,q*7))) for p in a]); setV(c,a); cloth_mod(c,.25,.12); o=sim(c,64); a=V(o); a[:,2]-=.004; setV(o,a)
        finish_cloth(o,n,clothmat('sheet',ART+['sheet_a','sheet_b'][q]+'.png'),dict(tris=5200,size=1024,sat=.9))
@prop('tarp_hang','tarp_heap','blanket_crumpled')
def tarps():
    # hung sheet partition 2.2 wide × 1.9 tall pinned along a rope with sag; heap: dropped tarp
    reset(); c=grid(2.6,1.95,84,64); xf(c,Matrix.Translation((0,0,1.02))@Matrix.Rotation(math.pi/2,4,'X')); a=V(c); g=c.vertex_groups.new(name='pin'); top=a[:,2].max()
    for i in np.nonzero(a[:,2]>top-.001)[0]:
        if int(round((a[i,0]+1.3)/2.6*84))%12<2: g.add([int(i)],1,'ADD')
    a[:,0]*=.86; a[:,1]+=.03*np.sin(a[:,0]*17); setV(c,a); floor_(); cloth_mod(c,.3,.2,'pin'); o=sim(c,70); finish_cloth(o,'tarp_hang',clothmat('sh',ART+'sheet_b.png'),dict(tris=4200,size=1024,sat=.6,grime=.6))
    reset(); floor_(); obs=[]
    for p,s in(((.1,.1,.12),.2),((-.35,-.1,.08),.14),((.45,-.2,.06),.1)): bpy.ops.mesh.primitive_cube_add(size=s*1.6,location=p,rotation=(.2,.1,.5)); obs.append(bpy.context.object); collider(obs[-1])
    c=grid(1.9,1.5,76,60,.5); a=V(c); a[:,2]+=.12*np.sin(a[:,0]*6)*np.cos(a[:,1]*5); a[:,0]*=.72; a[:,1]*=.75; setV(c,a); cloth_mod(c,.35,.6); o=sim(c,60); finish_cloth(o,'tarp_heap',simple('tarp',(.035,.075,.12),.42),dict(tris=4200,size=1024,surface='plastic',kind='default',dust=.6,grime=.5))
    reset(); floor_(); bpy.ops.mesh.primitive_uv_sphere_add(radius=.13,location=(.05,0,.05)); collider(bpy.context.object); c=grid(1.5,1.2,76,60,.45); a=V(c); a[:,2]+=.1*np.sin(a[:,0]*9+1)*np.cos(a[:,1]*8); a[:,0]*=.6; a[:,1]*=.6; setV(c,a); cloth_mod(c,.4,.25); o=sim(c,60)
    m=phmat('wool','terry_cloth',{},dict(sat=.6,mul=(.42,.34,.27))); finish_cloth(o,'blanket_crumpled',m,dict(tris=4000,size=1024))
@prop('jacket_heap','clothes_heap')
def clothes():
    """real garment scans dropped with cloth physics"""
    for n,src,sz,mt in(('jacket_heap','ob:4348be24',.8,None),('clothes_heap','ob:6dca9cd8',1.05,None)):
        reset(); f=floor_(); o=join(load(src)); weld(o,1e-5); decimate(o,7000); scale_to(o,'l',sz); rot(o,82,0,0); ground(o); xf(o,Matrix.Translation((0,0,.12))); bpy.ops.mesh.primitive_cube_add(size=.22,location=(.05,.0,.06),rotation=(.3,.2,.4)); collider(bpy.context.object); cloth_mod(o,.35,.3,selfc=False); q=sim(o,55); q.data.materials.clear(); [q.data.materials.append(m) for m in o.data.materials]; 
        for x in list(bpy.data.objects):
            if x is not q: bpy.data.objects.remove(x,do_unlink=True)
        ground(q); shade(q,180); finish(q,dict(name=n,src=src,surface='cloth',kind='cloth',double=True,tris=5500,size=1024,keepuv=True,smooth=180,dust=.25,grime=.55,sat=.75,ext=.006))
# ───── furniture & kit
def hard(b,mats,name,opt,ang=40):
    o=b.obj(name,mats,ang); opt={**dict(name=name,surface='metal',size=1024,dust=.45,grime=.5),**opt}; hi=o; act(hi)
    if opt.get('bevel'): m=hi.modifiers.new('b','BEVEL'); m.width=opt['bevel']; m.segments=1; m.limit_method='ANGLE'; m.harden_normals=False; bpy.ops.object.modifier_apply(modifier='b'); shade(hi,50)
    if opt.get('gr',True): ground(hi,0,opt.get('center',True))
    lo=hi.copy(); lo.data=hi.data.copy(); bpy.context.collection.objects.link(lo); smartuv(lo,66,.006); bake([hi],lo,opt['size'],opt); export(lo,opt)
@prop('bench_wood')
def bench():
    reset(); r=Rn(2); b=MB(); mats=[phmat('w','worn_planks',{},dict(sat=.6,mul=(.6,.52,.45))),phmat('g','green_metal_rust',{},dict(sat=.8,mul=(.6,.6,.6)))]
    for i in range(5): box(b,(0,-.19+i*.095,.44+ (.012 if i in(0,4) else 0)),(1.9,.082,.03),1.1,0,off=(r.random(),r.random()))
    for i in range(3): m=eul(-.18,0,0); box(b,(0,.27+i*.022,.6+i*.11),(1.9,.026,.09),1.1,0,m,off=(r.random(),r.random()))
    for x in(-.75,0,.75):
        for y in(-.17,.17): box(b,(x,y,.21),(.045,.045,.42),2,1)
        box(b,(x,0,.41),(.05,.46,.035),2,1); box(b,(x,0,.02),(.06,.46,.03),2,1); box(b,(x,.3,.6),(.045,.03,.44),2,1,eul(-.18,0,0))
    hard(b,mats,'bench_wood',dict(surface='wood',bevel=.004,cls='large',tris=9999))
@prop('seat_shell','seat_row')
def seat():
    """moulded fibreglass station seat on a wall beam"""
    for n in('seat_shell','seat_row'):
        reset(); r=Rn(8); k=1 if n=='seat_shell' else 3; obs=[]
        for s in range(k):
            b=MB(); nu,nv=12,18; vv=[]
            for j in range(nv+1):
                t=j/nv
                for i in range(nu+1):
                    u=(i/nu-.5)*2
                    if t<.5: a=t/.5; y=-.21+a*.34; z=.015*(1-a)**2+(-.03)*math.sin(a*3.14)
                    else: a=(t-.5)/.5; y=.13+.09*a+.05*math.sin(a*1.57); z=.0+a*.40
                    ed=abs(u)**3; w=.215*(1-.12*max(0,t-.8)/.2); vv.append((u*w,y-ed*(.05 if t>.5 else 0),z+ed*(.055 if t<=.55 else .02)))
            f=[(j*(nu+1)+i,j*(nu+1)+i+1,(j+1)*(nu+1)+i+1,(j+1)*(nu+1)+i) for j in range(nv) for i in range(nu)]; b.add(vv,f,[[(0,0)]*4]*len(f)); o=b.obj('s',[simple('or',(.42,.105,.02),.32)]); m=o.modifiers.new('s','SOLIDIFY'); m.thickness=.007; act(o); bpy.ops.object.modifier_apply(modifier='s'); shade(o,60); xf(o,Matrix.Translation(((s-(k-1)/2)*.52,0,.45 if k>1 else .03))); obs.append(o)
            if n=='seat_row' and s==1: xf(o,Matrix.Translation((.0,-.02,-.05))@Matrix.Rotation(.0,4,'X'))
        if k>1:
            b=MB(); box(b,(0,0,.38),(1.7,.07,.07),2); 
            for x in(-.7,.7): box(b,(x,0,.19),(.05,.05,.36),2); box(b,(x,0,.01),(.16,.3,.014),2)
            for s in range(3): box(b,((s-1)*.52,0,.425),(.12,.2,.03),2)
            obs.append(b.obj('beam',[phmat('m','rusty_metal_02',{},dict(sat=.5,mul=(.5,.5,.5)))],40))
        hi=join(obs,n); opt=dict(name=n,surface='plastic',size=1024 if k>1 else 512,dust=.6,grime=.75,tris=9999,cls='large' if k>1 else 'med',double=False,sat=.85); ground(hi); lo=hi.copy(); lo.data=hi.data.copy(); bpy.context.collection.objects.link(lo); smartuv(lo,70,.006); bake([hi],lo,opt['size'],opt); export(lo,opt)
@prop('cot_camp')
def cot():
    reset(); b=MB(); al=phmat('m','green_metal_rust',{},dict(sat=.15,mul=(.8,.8,.8))); 
    for y in(-.33,.33): tube(b,[(-.95,y,.4),(.95,y,.4)],.014,8)
    for x in(-.72,0,.72):
        tube(b,[(x-.12,-.33,.4),(x+.12,.3,.012)],.011,6); tube(b,[(x+.12,.33,.4),(x-.12,-.3,.012)],.011,6); tube(b,[(x-.13,-.3,.012),(x-.1,.3,.012)],.01,6)
    n,m=24,12; v=[(-.93+1.86*i/n,-.335+.67*j/m,.408-.05*math.sin(math.pi*j/m)*(.6+.4*math.sin(math.pi*i/n))+.004*mn.noise(Vector((i*.6,j*.6,0)))) for j in range(m+1) for i in range(n+1)]; f=[(j*(n+1)+i,j*(n+1)+i+1,(j+1)*(n+1)+i+1,(j+1)*(n+1)+i) for j in range(m) for i in range(n)]; f+=[q[::-1] for q in f]; v2=v+[(p[0],p[1],p[2]-.004) for p in v]; k=len(v); f=f[:len(f)//2]+[tuple(i+k for i in q) for q in f[len(f)//2:]]; b.add(v2,f,boxuv(v2,f,2.5),1)
    hard(b,[al,clothmat('cv',ART+'sheet_b.png') if 0 else phmat('cv','rough_linen',{},dict(sat=.7,mul=(.3,.33,.24)))],'cot_camp',dict(surface='cloth',cls='large',tris=9999),60)
@prop('ticket_machine')
def tmach():
    reset(); b=MB(); fm=imgmat('front',ART+'machine.png',.55); body_=phmat('bd','green_metal_rust',{},dict(sat=.25,mul=(.95,.85,.65))); dk=simple('dk',(.02,.02,.022),.6); st=simple('st',(.35,.35,.34),.4,.9)
    W_,D_,H_=.86,.62,1.78; box(b,(0,.02,H_/2),(W_,D_-.04,H_),1,1)
    # front face quads with recesses (dispense tray and door ajar)
    y=-D_/2; ux=lambda x:(x+W_/2)/W_; vz=lambda z:z/H_
    def quad(x0,x1,z0,z1,yy=y,mi=0,uv=None): v=[(x0,yy,z0),(x1,yy,z0),(x1,yy,z1),(x0,yy,z1)]; b.add(v,[(0,1,2,3)],[uv or [(ux(p[0]),vz(p[2])) for p in v]],mi)
    X=[-W_/2,-.28,.275,W_/2]; Z=[.42,.52,.725,H_]
    quad(X[0],X[3],Z[2],Z[3]); quad(X[0],X[1],Z[1],Z[2]); quad(X[2],X[3],Z[1],Z[2]); quad(X[0],X[3],Z[0],Z[1])
    box(b,((X[1]+X[2])/2,y+.1,.62),(.555,.002,.205),1,2); quad(X[1],X[2],.521,.522,y+.05,2); v=[(X[1],y,.52),(X[2],y,.52),(X[2],y+.1,.54),(X[1],y+.1,.54)]; b.add(v,[(0,1,2,3)],[[(0,0)]*4],3); v=[(X[1],y,.725),(X[1],y+.1,.725),(X[2],y+.1,.725),(X[2],y,.725)]; b.add(v,[(0,1,2,3)],[[(0,0)]*4],2)
    for x in(X[1],X[2]): v=[(x,y,.52),(x,y+.1,.52),(x,y+.1,.725),(x,y,.725)]; b.add(v,[(0,1,2,3),(3,2,1,0)],[[(0,0)]*4]*2,2)
    # pried lower door
    box(b,(0,y+.03,.21),(W_-.06,.004,.40),1,2); dm=eul(0,0,-.75); piv=Vector((-W_/2+.02,y-.004,0)); v=[Vector((0,0,.02)),Vector((W_-.04,-.03,.03)),Vector((W_-.05,.035,.41)),Vector((0,0,.415))]; v=[dm@p+piv for p in v]; b2=[p+Vector((.0,.012,0)) for p in v]; b.add(v,[(0,1,2,3)],[[(0.02,.0),(.98,0),(.98,.225),(.02,.225)]],0); b.add(b2,[(3,2,1,0)],[[(0,0)]*4],3)
    box(b,(.12,y-.01,.2),(.3,.02,.18),1,3,eul(.3,0,.1)); box(b,(-.15,y+.0,.12),(.2,.05,.12),1,2)
    # screen recess frame, keys, coin slot lips
    for (x,z,w,h) in((-.145,1.31,.44,.025),(-.145,.945+.18,.44,.02)): box(b,(x,y-.008,z+.0),(w,.02,h),1,3)
    for i in range(4): box(b,(.238,y-.006,1.44-i*.087),(.225,.014,.06),1,3)
    for x0,w in((-.215,.03),(.162,.25)): box(b,(x0,y-.006,.915),(w+.03,.012,.02),1,3)
    box(b,(0,.02,H_+.012),(W_+.03,D_+.0,.03),1,1); box(b,(0,.02,.03),(W_-.05,D_-.0,.06),1,2)
    hard(b,[fm,body_,dk,st],'ticket_machine',dict(size=2048,cls='large',tris=9999,dust=.35,grime=.35,sat=.9,ext=.003),30)
@prop('burnt_wagon') if 0 else (lambda f:f)
def wagon():
    """flat maintenance trolley, burnt: 5 m on the 1.435 gauge; long axis Y"""
    reset(); r=Rn(17); b=MB(); ru=phmat('r','rusty_metal_02',{},dict(sat=.8,mul=(.42,.36,.33))); ch=phmat('c','worn_planks',{},dict(sat=.15,mul=(.12,.11,.10)))
    for x in(-.95,.95): box(b,(x,0,.72),(.1,5,.2),1.2,0)
    for y in np.linspace(-2.4,2.4,7): box(b,(0,y,.72),(1.85,.1,.14),1.2,0)
    for i in range(20):
        y=-2.4+i*.25
        if r.random()<.72: L=r.uniform(1.2,2.05); box(b,(r.uniform(-.15,.15) if L<1.7 else 0,y,.84+r.uniform(0,.02)),(L,.22,.045),1.2,1,eul(r.uniform(-.03,.03),r.uniform(-.06,.06),r.uniform(-.05,.05)),(r.random(),r.random()))
    for y in(-1.6,1.6):
        for x in(-.72,.72):
            k=20; v=[];f=[];uv=[]
            for xx,rr in((x-.05,.36),(x+.05,.34),(x+.05,.3),(x-.05,.3)): v+= [(xx,y+rr*math.cos(6.283*i/k),.36+rr*math.sin(6.283*i/k)) for i in range(k)]
            for a in range(3): f+=[(a*k+i,a*k+(i+1)%k,(a+1)*k+(i+1)%k,(a+1)*k+i) for i in range(k)]
            f+=[tuple(range(k)),tuple(range(4*k-1,3*k-1,-1)),tuple(range(2*k+0,3*k))]; b.add(v,f,boxuv(v,f,1.5),0); box(b,(x*1.08,y,.42),(.08,.5,.3),1.5,0)
        tube(b,[(-.8,y,.36),(.8,y,.36)],.07,10,0,1,1)
    for s in(-1,1): 
        for x in(-.6,.6): tube(b,[(x,s*2.5,.72),(x,s*2.78,.72)],.06,10,0); tube(b,[(x,s*2.76,.72),(x,s*2.8,.72)],.15,14,0)
    for x,y,h in((-.93,2.3,1.0),(.93,2.3,.7),(-.93,-2.3,.9),(.95,-2.3,1.1)): tube(b,bez([(x,y,.8),(x+r.uniform(-.05,.05),y,.8+h*.5),(x+r.uniform(-.25,.25),y+r.uniform(-.2,.2),.8+h)],6),.03,6,0)
    hard(b,[ru,ch],'burnt_wagon',dict(size=2048,cls='large',tris=99999,dust=.15,grime=.6,sat=.8),40)
@prop('sandbag_b')
def sb():
    reset(); bm=bmesh.new(); bmesh.ops.create_cube(bm,size=1); bmesh.ops.subdivide_edges(bm,edges=bm.edges[:],cuts=14,use_grid_fill=True)
    for v in bm.verts:
        p=v.co; x,y,z=p.x*2,p.y*2,p.z*2; e=(1-abs(x)**6)*(1-abs(y)**6); q=Vector((x*.29*(1-.06*abs(y)**2),y*.18*(1-.1*x*x),z*(.02+.06*e))); q+=q.normalized()*.012*mn.noise(q*14)+Vector((0,0,.01*mn.noise(q*5))); v.co=q
    me=bpy.data.meshes.new('s'); bm.to_mesh(me); bm.free(); o=bpy.data.objects.new('s',me); bpy.context.collection.objects.link(o); o.data.uv_layers.new(name='UVMap'); m=phmat('j','rough_linen',{},dict(sat=.9,mul=(.5,.43,.3))); o.data.materials.append(m); smartuv(o,80); shade(o,180); ground(o); finish(o,dict(name='sandbag_b',surface='cloth',tris=700,size=512,keepuv=False,smooth=180,dust=.5,grime=.6))
@prop('tape_a','tape_b')
def tapes():
    for n,w,s in(('tape_a',2.6,.22),('tape_b',1.7,.75)):
        reset(); r=Rn(5); b=MB(); k=26; v=[];f=[];uv=[]
        for i in range(k+1):
            t=i/k; x=(t-.5)*w; z=-s*(1-(2*t-1)**2) if n=='tape_a' else -s*t**.7*1.2; tw=.5*math.sin(t*5)+.8*(t if n=='tape_b' else math.sin(t*3.14)); d=eul(tw,0,0)@Vector((0,0,.035)); y=.04*math.sin(t*9)
            if n=='tape_b': x*=.5
            v+= [Vector((x,y,z))+d,Vector((x,y,z))-d]
            if i: f.append((2*i-2,2*i-1,2*i+1,2*i)); u0,u1=(t-1/k)*w/.56,t*w/.56; uv.append([(u0,1),(u0,0),(u1,0),(u1,1)])
        b.add(v,f,uv); m=bpy.data.materials.new('tape'); finalmat(m,im(ART+'tape.png'),None,None,dict(surface='plastic',double=True,rough=.45)); fin(b.obj(n,[m],180),n,dict(surface='plastic',size=512,gr=False,cls='med'))
@prop('casings_a','casings_b')
def casings():
    for n,k,R in(('casings_a',38,.45),('casings_b',16,.25)):
        reset(); r=Rn(6); b=MB()
        for i in range(k):
            x,y,_=scatter_pos(r,R,.7); sh=r.random()<.25; L,rr=(.065,.0098) if sh else (.019,.0048); a=r.random()*6.28; d=Vector((math.cos(a),math.sin(a),0)); c=Vector((x,y,rr)); tube(b,[c-d*L/2,c-d*(L/2-.002),c-d*(L/2-.0021),c+d*L/2],rr,8,1 if sh else 0); 
            if sh: tube(b,[c-d*L/2,c-d*(L/2-.014)],rr*1.06,8,0)
        fin(b.obj(n,[simple('brass',(.55,.36,.12),.3,1),simple('red',(.3,.03,.02),.45)],50),n,dict(surface='metal',gr=False,cls='small'))
@prop('candle_cluster','grave_lantern')
def candles():
    for n in('candle_cluster','grave_lantern'):
        reset(); r=Rn(14); b=MB(); wax=simple('wax',(.62,.56,.42),.4); gl=simple('gl',(.32,.02,.012),.12); fl=simple('fl',(1,.5,.12),.5); wk=simple('wk',(.01,.01,.01),.9); mt=simple('mt',(.45,.33,.12),.35,1)
        P=[(0,0,.03,.12),(.09,.03,.026,.07),(-.07,.06,.03,.05),(.03,-.09,.022,.095),(-.09,-.05,.028,.035),(.14,-.05,.02,.03),(.0,.13,.02,.022)] if n=='candle_cluster' else [(0,0,.036,.11)]
        for i,(x,y,rr,h) in enumerate(P):
            red=n=='grave_lantern'; k=12; prof=[(rr*1.15,0),(rr*1.02,.006),(rr,.012),(rr*.98,h*.8),(rr*.92,h),(rr*.7,h-.006),(0.002,h-.012)] if not red else [(rr*.85,0),(rr,.02),(rr,h),(rr*.93,h),(rr*.93,h*.45),(.002,h*.45)]
            v=[(x+q*math.cos(6.283*j/k)*(1+.06*mn.noise(Vector((j,i,z*30)))),y+q*math.sin(6.283*j/k),z) for q,z in prof for j in range(k)]; f=[(a*k+j,a*k+(j+1)%k,(a+1)*k+(j+1)%k,(a+1)*k+j) for a in range(len(prof)-1) for j in range(k)]; b.add(v,f,[[(0,0)]*4]*len(f),1 if red else 0)
            z=h-.012 if not red else h*.45; tube(b,[(x,y,z),(x+.001,y,z+.012)],.0012,4,3)
            if red: tube(b,[(x,y,h),(x,y,h+.012)],rr*1.06,12,4,1,1,False); 
        o=b.obj(n,[wax,gl,fl,wk,mt],60); opt=dict(name=n,surface='plastic',size=512,dust=.12,grime=.2,cls='small'); lo=o.copy(); lo.data=o.data.copy(); bpy.context.collection.objects.link(lo); smartuv(lo); bake([o],lo,512,opt); export(lo,opt)
@prop('bouquet_a','bouquet_wilted')
def bouquets():
    for n,k in(('bouquet_a',6),('bouquet_wilted',5)):
        reset(); r=Rn(3); ms=load('ob:74520e87'); s=join(ms); weld(s,1e-6); decimate(s,900 if n=='bouquet_a' else 900); scale_to(s,'l',.42); ground(s); rs=[]
        for i in range(k):
            c=s.copy(); c.data=s.data.copy(); bpy.context.collection.objects.link(c); rot(c,0,0,r.random()*360); M=Matrix.Rotation(math.radians(84),4,'X')@Matrix.Rotation(r.uniform(-.28,.28),4,'Y'); xf(c,Matrix.Translation((r.uniform(-.03,.03),0,.04+.015*(i%3)))@M); rs.append(c)
        bpy.data.objects.remove(s); b=MB(); nn=14; v=[];f=[]
        for j in range(6):
            t=j/5
            for i in range(nn+1): a=(i/nn)*4.9-1.0; rr=.022+.085*t+.008*math.sin(i*2.1)*t; v.append((rr*math.cos(a)*1.1,.03-.34*t+ (.02*math.sin(i*3.3) if j==5 else 0),.055+rr*math.sin(a)*.62))
        f=[(j*(nn+1)+i,j*(nn+1)+i+1,(j+1)*(nn+1)+i+1,(j+1)*(nn+1)+i) for j in range(5) for i in range(nn)]; b.add(v,f,[[(0,0)]*4]*len(f)); pc=b.obj('pc',[simple('kraft',(.32,.22,.13) if n=='bouquet_a' else (.5,.5,.48),.75)]); m=pc.modifiers.new('s','SOLIDIFY'); m.thickness=.0015; act(pc); bpy.ops.object.modifier_apply(modifier='s'); shade(pc,80)
        o=join(rs+[pc],n); ground(o); opt=dict(name=n,surface='dirt',tris=6500,size=1024,keepuv=False,double=True,smooth=100,dust=.15,grime=.35,sat=.8 if n=='bouquet_a' else .35,val=.85 if n=='bouquet_a' else .5,src='ob:74520e87'); finish(o,opt)
# ───── gameplay
@prop('ticket')
def ticket():
    reset(); b=MB(); w,h=.18,.18*500/1024; n=8; v=[];f=[];uv=[]; T=.0012
    z=lambda x:.006*math.sin((x/w+.5)*3.14)
    for s in(1,-1):
        for j in(0,1):
            for i in range(n+1): x=(i/n-.5)*w; v.append((x,(j-.5)*h,z(x)+s*T/2))
    q=n+1; top=[(i,i+1,q+i+1,q+i) for i in range(n)]; bot=[(2*q+i+1,2*q+i,3*q+i,3*q+i+1) for i in range(n)]
    for i in range(n): u0,u1=i/n,(i+1)/n; uv.append([(u0,1-500/1024),(u1,1-500/1024),(u1,1),(u0,1)])
    for i in range(n): u0,u1=1-i/n,1-(i+1)/n; uv.append([(u1,0),(u0,0),(u0,500/1024),(u1,500/1024)])
    sd=[]
    for i in range(n): sd+=[(2*q+i,2*q+i+1,i+1,i),(q+i,q+i+1,3*q+i+1,3*q+i)]
    sd+=[(0,q,3*q,2*q),(q-1,3*q-1,4*q-1,2*q-1)]; b.add(v,top+bot+sd,uv+[[(.5,.6)]*4]*len(sd)); m=bpy.data.materials.new('ticket'); finalmat(m,im(ART+'ticket.png'),None,None,dict(surface='wood',rough=.62,matgrime=.05,wetness=0)); fin(b.obj('ticket',[m],60),'ticket',dict(surface='wood',size=1024,gr=False,vgrime=.0,cls='small'))
@prop('grenade')
def gren():
    """generic oval fragmentation grenade: segmented cast body, fuze, spoon, ring"""
    reset(); b=MB(); gr=simple('body',(.05,.062,.03),.62,.1); st=simple('st',(.28,.27,.24),.42,.9); bz=simple('bz',(.12,.12,.10),.5,.7); k=40; prof=[]
    for j in range(25): t=j/24; prof.append((.0285*math.sin(max(.12,t*3.0416+.05))**.62,.0045+.072*t))
    v=[(0,0,.0035)];f=[];
    for q,z in prof:
        for i in range(k): a=6.283*i/k; gx=min(1,abs(((i/5)%1)-.5)*2/.72); gz=min(1,abs(((z-.0045)/.072*6)%1-.5)*2/.75); d=(1-gx**8*.0)-(.0023/.028)*(max(gx**10,gz**10)) if .08<(z/.08)<.9 else 1; v.append((q*d*math.cos(a),q*d*math.sin(a),z))
    f+=[(0,1+(i+1)%k,1+i) for i in range(k)]; f+=[(1+j*k+i,1+j*k+(i+1)%k,1+(j+1)*k+(i+1)%k,1+(j+1)*k+i) for j in range(24) for i in range(k)]; b.add(v,f,[[(0,0)]*len(q) for q in f],0)
    tube(b,[(0,0,.072),(0,0,.082)],.0115,16,2); tube(b,[(0,0,.082),(0,0,.092)],.0085,12,1); box(b,(0,.001,.0955),(.013,.026,.009),1,1)
    L=bez([(0,.0125,.1),(0,.021,.0985),(0,.0285,.088),(0,.0345,.066),(0,.0345,.045),(0,.0315,.026)],16)
    for a,c in zip(L,L[1:]): d=(c-a); box(b,(a+c)/2,(.0115,d.length+.0008,.0017),1,1,Matrix.Rotation(math.atan2(d.z,d.y),3,'X'))
    tube(b,[(-.012,-.006,.0955),(.012,-.006,.0955)],.0011,6,1); tube(b,[(.0215+.0115*math.cos(a),-.006+.004*math.sin(a),.089+.0115*math.sin(a)) for a in np.linspace(0,6.283,25)],.0009,6,1)
    hard(b,[gr,bz,st],'grenade',dict(size=512,tris=9999,dust=.15,grime=.3,cls='small',ext=.01),40)
# ───── bundled papers (own mastheads) + teddy (source scan has no texture)
@prop('newspaper_stack','newspaper_stack_b')
def bundles():
    for q,(n,N,ky) in enumerate([('newspaper_stack',9,'news_a'),('newspaper_stack_b',13,'news_b')]):
        reset(); r=Rn(300+q); b=MB(); z=0; w,h=.37,.27
        for i in range(N):
            t=r.uniform(.009,.016); top=i==N-1; k=ky if top else r.choice(['news_a','news_b','news_c']); x,y,pw,ph=PR[k]; ph*=.52; X,Y,PW,PH=PR['blank']; M=eul(0,0,r.gauss(0,.05)+(math.pi if r.random()<.3 else 0)*(not top)); ox,oy=r.gauss(0,.007),r.gauss(0,.006); G=6; V_=[]; F_=[]; U=[]
            for s in(0,1):
                for j in range(G+1):
                    for l in range(G+1): u,v=l/G,j/G; e=min(u,1-u,v)*6; V_.append(M@Vector(((u-.5)*w,(v-.5)*h,0))+Vector((ox,oy,z+(t*(.62+.38*min(1,e))+(.012*max(0,u-.6)*max(0,.5-v)*10*(1 if top else 0)) if s else 0)+.0025*math.sin(u*5+i)*(1 if i else 0))))
            o=(G+1)**2; uv=lambda l,j:((x+3+(pw-6)*l/G)/1024,1-(y+3+(ph-6)*(1-j/G))/1024)
            for j in range(G):
                for l in range(G): a=o+j*(G+1)+l; F_.append((a,a+1,a+G+2,a+G+1)); U.append([uv(l,j),uv(l+1,j),uv(l+1,j+1),uv(l,j+1)])
            rim=[l for l in range(G)]+[G+j*(G+1) for j in range(G)]+[o-1-l for l in range(G)]+[(G-j)*(G+1) for j in range(G)]
            for c,d in zip(rim,rim[1:]+rim[:1]): F_.append((c,d,d+o,c+o)); k=.1+.8*((c*7)%11)/11; U.append([((X+PW*k)/1024,1-(Y+PH*.2)/1024),((X+PW*(k+.05))/1024,1-(Y+PH*.2)/1024),((X+PW*(k+.05))/1024,1-(Y+PH*.28)/1024),((X+PW*k)/1024,1-(Y+PH*.28)/1024)])
            b.add(V_,F_,U); z+=t*.93
        m=papermat(); sm=bpy.data.materials.new('string'); sm.use_nodes=True; sm.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value=(.30,.24,.15,1); H=z+.004
        for ax in(0,1): R=eul(0,0,ax*1.571+.03); L=(h if ax==0 else w)/2+.006; tube(b,[R@Vector((.02,s*L,zz)) for s,zz in((-1,.002),(-1,H*.5),(-.97,H),(-.4,H+.001),(.4,H+.001),(.97,H),(1,H*.5),(1,.002))],.0016,5,1)
        o=b.obj(n,[m,sm],50); finish(o,dict(name=n,surface='wood',size=1024,tris=1500,cls='med',dust=.5,grime=.4,hi=1,ext=.004))
@prop('teddy')
def teddy():
    reset(); o=join(load('ob:cb81496a')); scale_to(o,'l',.34); ground(o); o.data.materials.clear(); o.data.materials.append(phmat('plush','terry_cloth',{},dict(sat=.7,mul=(1.5,1.0,.58)))); act(o); bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT'); bpy.ops.uv.cube_project(cube_size=.16); bpy.ops.object.mode_set(mode='OBJECT')
    finish(o,dict(name='teddy',src='ob:cb81496a',surface='cloth',size=512,tris=1500,cls='small',keepuv=False,smooth=90,grime=.6))
if __name__=='__main__':
    pat=sys.argv[1] if len(sys.argv)>1 else '.'; force=os.environ.get('FORCE')
    for ns,f in BUILD.items():
        if not any(re.search(pat,n) for n in ns) or (not force and all(os.path.exists(f'{META}/{n}.json') for n in ns)): continue
        t=time.time()
        try: f()
        except Exception as e: print('ERR',ns,e); traceback.print_exc()
        print('time',ns[0],round(time.time()-t,1),flush=True)
