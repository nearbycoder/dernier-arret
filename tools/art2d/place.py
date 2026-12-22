"""Decal placements → work/art2d/placements.json (LevelDecal[]). Ray cast on collision.glb + analytic vault.
u axis of a decal = viewer's right, v = up; on floors u=+x, v=−z at rot 0 (matches src/engine/decals.ts). Order = paint order."""
import json,sys,os,re,numpy as np,trimesh
R=os.path.abspath(os.path.dirname(__file__)+'/../..'); from trimesh.ray.ray_pyembree import RayMeshIntersector
AT=json.load(open(R+'/public/assets/decals/atlas.json')); EN=AT['entries']; FAM=AT['families']
S=trimesh.load(R+'/public/assets/level/collision.glb'); gs=list(S.geometry.values()); MAT=np.concatenate([[g.visual.material.name]*len(g.faces) for g in gs]); M=trimesh.util.concatenate([trimesh.Trimesh(g.vertices,g.faces,process=False) for g in gs]); RAY=RayMeshIntersector(M)
rnd=np.random.default_rng(47); OUT=[]; miss=set(); fails=[]
AX,YC,BY=7.65,.9,4.4
OPEN=[(-1,10.5,13.5,2.55),(-1,-15.3,-12.75,2.55),(1,-6.0,-1.05,2.6),(1,20.1,27.0,2.65),(1,-19.05,-16.95,2.5)]
BAY=[(-1,-35.2,2.4),(-1,-26.2,4),(-1,-20.2,4),(-1,-7.8,4),(-1,-.6,5),(-1,6.,4),(-1,19.,4),(-1,26.,5),(-1,32.6,4),(1,-32.5,4),(1,-23.6,4),(1,-11.4,5),(1,3.4,4),(1,9.6,4),(1,15.8,5),(1,32.4,4)]
def nz(v): v=np.asarray(v,float); return v/np.linalg.norm(v)
def cast(o,d,skip=()):
    o=np.asarray(o,float); d=nz(d)
    for _ in range(6):
        p,_i,t=RAY.intersects_location([o],[d],multiple_hits=False)
        if len(p)==0: return None
        n=M.face_normals[t[0]]; n=n if n@d<0 else -n
        if MAT[t[0]] not in skip: return p[0],n,MAT[t[0]]
        o=p[0]+d*.02
def name(k): # exact variant: "x#0" = base image itself (alias x_0)
    return k
def put(k,p,n,w=None,h=None,rot=0.,o=1.,c=None,d=.2,L=0,s=1.):
    b=k if k in EN else None
    if b is None and re.fullmatch(r'.*_0',k) and k[:-2] in EN: b=k[:-2]
    if b is None: miss.add(k); return
    a,bb=EN[b]['size']; w,h=(w or (h*a/bb if h else a*s)),(h or (w*bb/a if w else bb*s))
    e=dict(kind=k,pos=[round(float(x),3) for x in p],normal=[round(float(x),4) for x in nz(n)],size=[round(float(w),3),round(float(h),3),round(float(d),3)],rot=round(float(rot),3))
    if o<1: e['opacity']=round(float(o),2)
    if c is not None: e['color']=[round(float(x),3) for x in (c if np.iterable(c) else (c,c,c))]
    OUT.append((L,len(OUT),e)); return e
def V(k,i=None): # random family member name
    f=FAM.get(k,[k]); 
    if i is not None: return f[i%len(f)] if i%len(f) else k+'_0' if len(f)>1 else k
    j=int(rnd.integers(len(f))); return (k+'_0' if len(f)>1 else k) if j==0 else f[j]
def size(k): return EN[k if k in EN else k[:-2]]['size'] if (k in EN or k[:-2] in EN) else (1,1)
# ── hall walls (analytic ellipse; normals lean with the vault)
def hall(sd,z,y,k,w=None,h=None,L=1,tol=True,**a):
    H=h or (w*size(k)[1]/size(k)[0] if w else size(k)[1]*a.get('s',1.)); Wd=w or (h*size(k)[0]/size(k)[1] if h else size(k)[0]*a.get('s',1.))
    if tol:
        for s_,z0,z1,cr in OPEN:
            if s_==sd and z+Wd*.42>z0 and z-Wd*.42<z1 and y-H/2<cr: fails.append((k,sd,z,y)); return
    t=np.arcsin(np.clip((y-YC)/BY,-.3,.999)); pt=np.array([sd*AX*np.cos(t),YC+BY*np.sin(t),z]); n=nz([-sd*np.cos(t)/AX,-np.sin(t)/BY,0]); sag=H*H/(8*5.2); return put(k,pt+n*sag*.5,n,w,h,L=L,d=max(a.pop('d',0),.14+2.2*sag),**a)
def ground(x,z,k,y=2.0,L=0,d=.18,top=1.2,**a):
    q=cast((x,y,z),(0,-1,0),skip=('cloth','plastic','glass'))
    if q is None or q[1][1]<.72 or q[0][1]>top: return
    n=q[1] if q[1][1]<.985 else (0,1,0); return put(k,q[0],n,L=L,d=d,**a)
def wall(org,dr,k,L=1,d=.16,flat=True,skip=('cloth','plastic','glass'),**a):
    q=cast(org,dr,skip); 
    if q is None: fails.append((k,"ray",org)); return
    n=q[1]; n=nz([n[0],0,n[2]]) if flat and abs(n[1])<.12 else n; return put(k,q[0],n,L=L,d=d,**a)
def drag(pts,seed,first='blood_drag_start',last='blood_drag_end',mid=('blood_drag_mid_0','blood_drag_mid_1'),o=1.,wd=.72,y=2.):
    """chain of overlapping drag segments along a polyline (x,z)"""
    P=np.asarray(pts,float); sgl=np.linalg.norm(np.diff(P,axis=0),axis=1); T=np.r_[0,np.cumsum(sgl)]; Ln=T[-1]; n=max(2,int(np.ceil(Ln/1.9))); st=Ln/n
    f=lambda t:np.array([np.interp(t,T,P[:,0]),np.interp(t,T,P[:,1])])
    for i in range(n):
        a,b=f(i*st),f((i+1)*st); m=(a+b)/2; r=np.arctan2(-(b-a)[1],(b-a)[0]); k=first if i==0 else last if i==n-1 else mid[i%len(mid)]
        ground(*m,k,y=y,w=st*1.28,h=wd*(1-.12*i/n),rot=r,o=o*(1-.25*i/n),L=6,d=.18,c=(.72,.66,.66))
def steps(p0,p1,o0=.95,o1=.1,L=7,stride=.66,wid=.20):
    a,b=np.array(p0,float),np.array(p1,float); D=np.linalg.norm(b-a); u=(b-a)/D; v=np.array([-u[1],u[0]]); n=int(D/stride); r=np.arctan2(-u[1],u[0])-np.pi/2
    for i in range(n): t=i/max(1,n-1); s=1 if i%2 else -1; p=a+u*stride*i+v*s*wid/2+rnd.normal(0,.02,2); ground(*p,f'blood_foot_{[0,2,1,3][i%4]}',rot=r+s*-.12+rnd.normal(0,.05),o=o0*(1-t)+o1*t,L=L,d=.1)
# ═════════ 1. advertising bays ═════════
bi=0
for sd,z,w in BAY:
    if w==4:
        k=['bay_0','bay_1','bay_2','bay_3'][[0,2,1,3,0,1,3,2,1,0,2][bi]]; bi+=1; hall(sd,z,2.30,k,w=3.96,h=3.10,L=1,c=(.9,.86,.8) if bi%3 else (.78,.76,.74))
    elif w==5: hall(sd,z,2.42,f'plate_station_large_{0 if sd<0 else 1}',w=4.1,L=2,d=.4)
hall(-1,-35.75,2.05,'poster_derniere_rame',w=1.02,L=2); hall(-1,-34.62,2.0,'poster_zone_contaminee',w=.92,L=2)
# fly-posting on top of the bays: crisis posters over old adverts
for sd,z,y,k,w in [(-1,4.9,1.85,'poster_evacuation',.66),(-1,7.2,1.75,'poster_morsure',.66),(-1,-7.0,1.8,'poster_mains',.66),(-1,-8.7,1.82,'poster_evacuation',.66),(-1,19.9,1.8,'poster_zone_contaminee',.66),(-1,17.9,1.75,'poster_morsure',.66),(-1,-19.3,1.8,'poster_zone_contaminee',.66),(1,4.4,1.8,'poster_evacuation',.66),(1,8.5,1.78,'poster_mains',.66),(1,10.7,1.75,'poster_zone_contaminee',.66),(1,-22.6,1.8,'poster_morsure',.66),(1,31.3,1.8,'poster_evacuation',.66),(-1,31.6,1.75,'poster_morsure',.66)]: hall(sd,z,y,k,w=w,L=3,rot=rnd.normal(0,.03))
# single sheets between bays
for sd,z,y,k,w in [(-1,2.95,1.9,'poster_hibou',.8),(-1,-4.45,2.75,'poster_jazz',.6),(-1,29.55,1.95,'poster_boxe',.64),(-1,36.3,1.95,'poster_cirque',.86),(-1,-16.9,1.95,'poster_corbeaux',.64),(-1,-31.6,1.95,'poster_ambreline',.86),(-1,-30.4,1.95,'poster_blandor',.86),
    (1,-36.2,1.95,'poster_vesta',.86),(1,-28.7,1.95,'poster_cap_morgane',.86),(1,-27.4,1.95,'poster_miroir',.64),(1,-20.35,1.95,'poster_marquisette',.86),(1,6.5,1.95,'poster_meridienne',.86),(1,12.4,1.9,'poster_corbeaux',.64),(1,19.2,1.9,'poster_orages',.86),(1,35.9,1.95,'poster_hibou',.86),(1,37.1,1.9,'poster_boxe',.64),(1,-15.4,1.9,'poster_jazz',.64)]: hall(sd,z,y,k,w=w,L=2,rot=rnd.normal(0,.018))
# ═════════ 2. signage ═════════
for sd,zs in ((-1,(9.25,15.2,-11.3,22.3,-23.2,29.6)),(1,(.2,-7.4,-15.4,12.4,28.7,-28.))):
    for i,z in enumerate(zs): hall(sd,z,3.05,f'plate_station_{(i+(sd>0))%2}',w=1.28,L=2)
for sd,z,k,w in [(-1,12.,'sign_sortie_1',1.5),(-1,-14.02,'sign_sortie_2',1.5),(1,-18.,'sign_sortie_0',1.2)]: hall(sd,z,2.98,k,w=w,L=2)
hall(1,-18.,2.98,'msg_cross',w=1.25,h=.62,L=5,tol=False); hall(1,23.5,3.02,'sign_secours',w=.9,L=2); hall(1,-3.5,3.05,'clock_face',w=.62,L=2)
for sd,z,k in [(-1,9.25,'sign_direction_0'),(-1,-11.3,'sign_direction_1'),(1,.2,'sign_direction_2'),(1,19.2,'sign_direction_3'),(-1,36.3,'sign_direction_0'),(1,-20.35,'sign_direction_1')]: hall(sd,z,2.72,k,w=1.6,L=2)
for sd,z in [(-1,9.3),(1,6.5),(-1,-16.9),(1,-7.4)]: hall(sd,z,1.62 if (sd,z)not in((1,6.5),(-1,-16.9)) else 1.02,'line_map_platform',w=1.75 if (sd,z) in((1,6.5),) else 2.0 if (sd,z)!=(-1,-16.9) else 1.9,L=2)
for sd,z,k,w in [(-1,14.0,'sign_ria',.28),(-1,-12.35,'sign_extincteur',.2),(1,19.75,'sign_extincteur',.2),(1,-6.35,'sign_ria',.28),(-1,-15.75,'sign_ria',.28),(1,-16.6,'sign_extincteur',.2),(-1,23.2,'sign_line0',.36),(1,-.65,'sign_line0',.36),(1,1.05,'sign_notice_1',.6),(-1,-3.4,'sign_notice_2',.6),(-1,29.5,'sign_notice_3',.6),(1,-8.4,'sign_notice_4',.6),(-1,16.55,'sign_notice_0',.6),(1,12.4,'notice_5',.32),(-1,-10.15,'notice_5',.32),(-1,21.35,'notice_5',.32)]: hall(sd,z,1.52 if 'notice_5' not in k else 1.5,k,w=w,L=2)
hall(-1,2.95,1.12,'notice_0',w=.30,L=3,rot=.03)
# third rail / platform end warnings + track numbers in the trench wall
for x,z,k,w in [(-3.0,-20,'warn_danger_mort_1',.8),(-3.0,5,'warn_danger_mort_1',.8),(3.0,21.5,'warn_danger_mort_1',.8),(3.0,-13.,'warn_danger_mort_1',.8),(-3.,24,'warn_danger_mort_1',.8),(3.,30,'sign_voie_1',.24),(-3.,14.5,'sign_voie_0',.24)]: wall((x,-.42,z),(np.sign(x),0,0),k,w=w,L=2)
for sx in(-1,1):
    for z0,s in((-39.5,-1),(39.5,1)): wall((sx*1.2,1.5,z0),(sx,0,0),'warn_danger_mort_0',w=.36,L=2)
# ═════════ 3. missing-persons walls (by the triage alcove; smaller one near spawn) ═════════
def cluster(sd,zc,y0,rows,cols,ks,dx=.27,dy=.36,j=.03):
    i=0
    for r_ in range(rows):
        for c_ in range(cols):
            if rnd.random()<.10: continue
            k=ks[i%len(ks)]; i+=1; hall(sd,zc+(c_-(cols-1)/2)*dx+rnd.normal(0,j),y0+(r_-(rows-1)/2)*dy+rnd.normal(0,j),k,s=1.,L=3,rot=rnd.normal(0,.055),d=.12)
F=[f'flyer_{i}' for i in(0,3,5,1,6,2,4,7,0,5,2,6,4)]
cluster(1,28.72,1.62,4,10,F); hall(1,28.1,2.42,'flyer_child',L=4,rot=.06); hall(1,28.62,2.50,'msg_lucie',w=2.35,L=5)
cluster(-1,9.25,1.02,1,5,F[3:]); cluster(-1,-4.45,1.42,3,6,F[5:]); hall(-1,-3.55,2.1,'notice_4',L=4,rot=.02); hall(-1,9.95,2.15,'notice_4',w=.42,L=3); hall(1,19.75,2.0,'notice_2',w=.28,L=4)
# ═════════ 4. graffiti & messages ═════════
G=lambda *a,**k:hall(*a,L=5,**k)
G(-1,15.25,2.05,'msg_ne_montez_pas',w=2.75); G(1,-7.42,2.35,'msg_ils_entendent',w=2.35); G(1,.2,2.12,'msg_trop_longtemps',w=2.05); G(-1,-4.45,2.45,'msg_dernier_train',w=2.45)
G(-1,-23.2,1.95,'msg_priez',w=1.7); G(1,-15.4,1.05,'msg_morts_ici',w=1.6); G(-1,22.25,2.62,'msg_silence',w=1.9); G(1,-28.,1.0,'msg_jour_9',w=1.2); G(1,-20.35,1.0,'tally_0',w=.5)
G(-1,9.25,2.32,'msg_arrow_0',w=1.25); G(-1,-11.35,2.3,'msg_sortie_barree',w=2.4); G(1,12.45,1.05,'stencil_3',w=1.35); G(-1,-31.,1.02,'stencil_0',w=1.0); G(-1,36.3,1.0,'stencil_4',w=.7); G(1,35.9,1.0,'stencil_1',w=.62)
G(-1,-16.95,2.55,'msg_arrow_1',w=1.1,rot=np.pi); G(1,37.0,2.6,'stencil_2',w=1.0)
T=0
for sd,z,y,s in [(-1,8.35,.75,.8),(-1,-5.5,.62,.7),(-1,-10.6,1.15,.9),(-1,-17.6,.9,.8),(-1,-24.0,2.7,.9),(-1,-28.9,1.5,1.),(-1,-33.1,1.25,1.1),(-1,-37.2,1.6,1.2),(-1,2.3,.62,.7),(-1,16.3,.8,.8),(-1,20.9,1.15,.7),(-1,28.9,.95,.8),(-1,30.1,2.8,.9),(-1,35.4,2.6,1.),(-1,37.4,1.8,1.),
    (1,-37.4,1.4,1.1),(1,-35.2,1.0,.9),(1,-29.9,1.4,1.),(1,-26.2,1.1,.8),(1,-19.6,1.7,.55),(1,-14.4,2.4,.9),(1,-8.5,.9,.7),(1,-.55,1.05,.6),(1,1.0,.8,.6),(1,5.75,.7,.6),(1,7.2,.6,.6),(1,11.95,2.6,.6),(1,18.7,.65,.7),(1,27.5,.7,.7),(1,30.0,.75,.7),(1,34.9,1.5,1.),(1,36.6,.75,.9)]: G(sd,z,y,f'tag_{T%12}',s=s,rot=rnd.normal(.04,.07)); T+=5
for sd,z,y,i in [(-1,2.45,1.45,0),(1,6.1,1.35,1),(-1,14.4,1.25,2),(1,1.15,1.35,3),(-1,-11.9,1.75,4),(1,19.55,1.35,1),(1,12.9,1.4,3),(-1,21.8,1.2,2)]: G(sd,z,y,f'marker_{i}',rot=rnd.normal(0,.06),d=.1)
# throw-ups over adverts, tunnel mouths, train flanks
G(-1,-25.4,1.62,'throwup_0',w=2.1); G(1,-33.2,1.7,'throwup_1',w=2.0); G(1,33.2,1.5,'throwup_3',w=2.0); G(-1,33.4,1.6,'throwup_2',w=2.2); G(-1,-21.0,1.55,'tag_4',w=1.5)
for x,z,k,w,y in [(-1.2,-42.6,'piece_1',3.6,1.0),(1.2,-41.8,'throwup_0',2.2,.7),(-1.2,42.6,'throwup_1',2.1,.8),(1.2,42.4,'piece_0',3.4,1.0),(-1.2,-46.6,'throwup_2',2.2,.7),(1.2,-46,'tag_4',1.5,1.1),(-1.2,46.2,'tag_9',1.1,1.0),(1.2,47,'throwup_3',2.,.7),(-1.2,-50,'tag_1',1.6,1.0),(1.4,-51,'tag_6',1.3,1.),(-1.2,51,'tag_7',1.5,.9)]: wall((x*1.6,y,z),(np.sign(x),0,0),k,w=w,L=5,d=.5)
wall((-2.6,-.55,17.),(-1,0,0),'msg_eau_non',w=1.05,L=5); wall((2.7,-.55,-22.),(1,0,0),'tag_3',w=1.1,L=5)
# ═════════ 5. train (car A: x .5…2.9, z 4…19; car B derailed) ═════════
def car(k,z,y,side,L=5,d=.30,x0=1.7,off=2.5,**a): return wall((x0+side*off,y,z),(-side,0,0),k,L=L,d=d,skip=('cloth','plastic','glass'),flat=False,**a)
car('piece_0',8.6,1.02,-1,w=3.7); car('throwup_1',15.6,.95,-1,w=1.9); car('throwup_3',6.0,.95,1,w=1.9,off=1.75); car('piece_1',12.9,1.0,1,w=3.7,off=1.75); car('tag_1',17.6,1.3,-1,w=1.1); car('tag_10',11.7,.7,-1); car('tag_8',16.6,.8,1,w=.9,off=1.75); car('msg_search_mark',5.1,1.5,-1,w=.62)
for z,y,i in((6.8,1.45,0),(10.6,1.5,3),(12.6,1.4,1)): car(f'blood_hand_{i}',z,y,-1,L=7)
B=lambda k,z,y,side,L=5,**a: wall((side*4.2 if side>0 else -4.6,y,z),(-side,0,0),k,L=L,d=.4,flat=False,**a)
B('throwup_2',-5.4,1.1,-1,w=2.0); B('msg_search_mark',-9.2,1.5,-1,w=.8); B('piece_0',-6.0,1.0,1,w=3.4); B('blood_smear_1',-7.6,1.25,-1,L=7,rot=-1.2); B('blood_hand_2',-7.2,1.6,-1,L=7); B('blood_hand_5',-8.0,1.5,-1,L=7,rot=.3); B('tag_0',-1.9,1.2,1); B('soot_1',-3.0,1.3,-1,L=0,o=.7)
# interior of car A
Ii=lambda k,z,y,side,L=2,x=1.7,**a: wall((x,y,z),(side,0,0),k,L=L,d=.12,skip=('cloth','plastic','glass'),flat=False,**a)
for z,s in((6.2,-1),(12.2,1),(16.0,-1)): Ii('line_map',z,2.08,s,w=1.9)
for z,s,k in((9.0,1,'sticker_nosmoking'),(9.0,-1,'sticker_places'),(14.2,1,'sticker_alarme'),(5.0,1,'sticker_mains'),(13.0,-1,'sticker_mains'),(7.5,-1,'door_number')): Ii(k,z,1.62,s)
Ii('marker_0',10.2,1.5,1); Ii('msg_pas_seuls',15.2,1.75,1,w=.9,L=5); Ii('blood_drip_0',7.6,1.5,1,L=7,h=1.0); Ii('blood_hand_4',8.3,1.35,1,L=7); Ii('tally_1',11.2,1.6,-1,L=5)
for x,z,k,w,r in((1.7,8.4,'blood_pool_1',1.15,.4),(1.6,10.2,'blood_splat_3',.8,1.),(1.8,15.6,'puddle_3',1.9,1.57),(1.6,6.0,'paper_litter_2',.7,.4),(1.8,12.6,'paper_litter_1',.9,2.),(1.7,13.8,'grime_scuff_0',1.7,1.57),(1.7,9.6,'grime_scuff_1',1.4,0),(1.65,17.2,'tickets',.4,0)): ground(x,z,k,y=1.9,top=1.3,w=w,rot=r,L=7 if 'blood' in k else 0,d=.16)
drag([(1.7,8.6),(1.75,10.6),(1.65,12.4)],1,first='blood_drag_mid_1',y=1.9,wd=.6)
# ═════════ 6. blood stories ═════════
# a) triage alcove → over the platform edge → into the trench
ground(9.3,23.7,'blood_pool_1',w=1.6,L=6); ground(9.9,24.6,'blood_pool_3',w=.9,L=6,o=.9); drag([(9.1,23.6),(7.9,23.1),(6.4,22.2),(5.0,21.5),(3.75,21.2)],2,wd=.78); wall((2.6,-.35,21.15),(1,0,0),'blood_drip_2',h=1.0,L=7); wall((2.6,-.25,20.7),(1,0,0),'blood_hand_5',L=7,rot=.2); wall((2.6,-.2,21.6),(1,0,0),'blood_hand_2',L=7,rot=-.2)
steps((8.3,24.0),(5.2,27.4)); steps((6.0,22.7),(4.4,17.6),.8,.08); ground(5.6,22.6,'blood_splat_7',L=6,rot=1.)
# b) stationmaster's booth: last stand behind the glass
q=cast((9.0,1.4,-3.6),(1,0,0)); put('blood_splat_1',q[0],q[1],w=1.15,L=7,rot=.4); put('blood_drip_1',q[0]+[0,-.55,.1],q[1],h=1.25,L=7)
wall((9.,1.55,-4.7),(1,0,0),'msg_silence',w=1.3,L=5); wall((9.,1.25,-2.3),(1,0,0),'marker_4',L=5); wall((9.,1.95,-2.6),(1,0,0),'notice_1',L=3,rot=.05); wall((9.,1.55,-5.3),(1,0,0),'notice_5',w=.32,L=2)
ground(9.2,-3.4,'blood_pool_0',w=1.25,L=6); ground(8.6,-4.6,'blood_splat_9',L=6); drag([(9.0,-3.3),(8.4,-2.2),(7.3,-1.6),(5.6,-1.3)],3,first='blood_drag_mid_0',wd=.62); steps((8.2,-2.6),(5.0,-4.8),.9,.1)
for z,y,i in((-4.9,1.55,0),(-3.2,1.35,1),(-2.2,1.6,3),(-5.4,1.3,4)): wall((5.5,y,z),(1,0,0),f'bullet_glass_{i}',L=8,d=.14,skip=('cloth','plastic'))
wall((5.5,1.25,-3.9),(1,0,0),'blood_hand_3',L=7,skip=('cloth','plastic'))
# c) car B: something crawled out from underneath, onto the west platform
ground(-3.9,-7.4,'blood_pool_0',w=1.0,L=6); drag([(-3.6,-7.3),(-4.4,-6.6),(-5.6,-6.1),(-6.9,-5.2)],4,first='blood_drag_mid_1',wd=.66,o=.95); hall(-1,-5.05,.95,'blood_smear_2',L=7,rot=1.25); hall(-1,-5.0,1.35,'blood_hand_3',L=7); wall((-2.2,-.3,-7.3),(-1,0,0),'blood_hand_2',L=7,rot=.1); wall((-2.2,-.35,-7.0),(-1,0,0),'blood_drip_0',h=.9,L=7); steps((-5.3,-6.5),(-6.2,-1.8),.8,.05)
# d) barricade / firing line, west platform z≈22: bullet-riddled wall, bodies dragged to the track
for i in range(17): hall(-1,22.2+rnd.normal(0,.62),1.45+rnd.normal(0,.36),f'bullet_tile_{i%6}',L=8,rot=rnd.uniform(0,6.28),d=.14,s=rnd.uniform(1.25,1.7))
hall(-1,22.4,1.55,'blood_splat_0',w=1.15,L=7,rot=.6); hall(-1,21.75,1.35,'blood_splat_3',w=.9,L=7); hall(-1,22.45,.85,'blood_drip_0',h=1.3,L=7); hall(-1,21.8,.75,'blood_smear_0',L=7,rot=-1.45,w=1.2); hall(-1,22.9,1.75,'blood_castoff_1',w=1.5,L=7,rot=.35)
ground(-6.75,22.2,'blood_pool_1',w=1.5,L=6); ground(-6.6,21.2,'blood_pool_2',w=.9,L=6); drag([(-6.5,22.1),(-5.4,21.6),(-4.3,21.9),(-3.6,21.7)],5,wd=.74); wall((-2.5,-.4,21.7),(-1,0,0),'blood_drip_2',h=1.,L=7); steps((-5.6,22.8),(-5.0,28.5),.9,.06)
# e) corridor: someone felt their way along the wall to the grille stair
for i,(z,y) in enumerate(((9.6,1.35),(8.7,1.4),(7.9,1.3),(6.9,1.35),(5.8,1.2),(4.9,1.1),(3.9,1.0),(3.1,.85))): wall((-14,y,z),(-1,0,0),f'blood_hand_{[0,1,3,4,2,0,5,3][i]}',L=7,rot=.5+rnd.normal(0,.2),o=1-.05*i)
wall((-14,.75,2.35),(-1,0,0),'blood_smear_0',L=7,rot=-1.1,w=1.1); ground(-15.0,2.0,'blood_pool_1',w=1.2,L=6); drag([(-15.0,1.9),(-15.0,.8),(-15.7,.1),(-17.2,0.)],6,first='blood_drag_mid_0',wd=.6,y=2.2)
wall((-14,1.55,.9),(1,0,0),'msg_ne_montez_pas',w=2.2,L=5); wall((-14,1.6,-9.6),(-1,0,0),'msg_ils_entendent',w=1.8,L=5); wall((-14,1.55,-5.2),(1,0,0),'msg_silence',w=1.6,L=5); wall((-14,1.6,6.2),(1,0,0),'msg_arrow_0',w=1.1,L=5); wall((-14,1.6,11.2),(-1,0,0),'line_map_platform',w=2.0,L=2); wall((-14,1.6,-13.4),(-1,0,0),'throwup_0',w=1.8,L=5)
for z,s,k in((9.4,1,'tag_0'),(3.6,1,'tag_5'),(-2.6,-1,'tag_2'),(-7.6,1,'tag_7'),(-11.4,1,'tag_3'),(-6.6,-1,'tag_11'),(7.4,1,'marker_2'),(-3.4,1,'tally_0'),(-12.1,-1,'marker_1')): wall((-14,1.45+rnd.normal(0,.15),z),(s,0,0),k,L=5,rot=rnd.normal(.03,.05))
for z,s,k,w in((4.6,1,'poster_evacuation',.6),(-1.3,1,'poster_morsure',.6),(8.4,1,'poster_mains',.6),(-8.6,-1,'poster_zone_contaminee',.6),(-3.8,-1,'poster_miroir',.6),(-10.2,1,'notice_4',.42),(-7.9,-1,'notice_1',.297),(2.6,1,'flyer_0',.21),(2.3,1,'flyer_5',.21),(2.02,1,'flyer_2',.21)): wall((-14,1.55+rnd.normal(0,.03),z),(s,0,0),k,w=w,L=3,rot=rnd.normal(0,.025))
wall((-14,1.95,-14.),(1,0,0),'sign_sortie_2',w=1.2,L=2); wall((-14,2.0,2.7),(-1,0,0),'sign_sortie_1',w=1.2,L=2)
for z,s in((-6.,1),(-6.3,1),(-5.7,1),(-6.4,1),(-5.4,1)): wall((-14,1.3+rnd.normal(0,.3),z+rnd.normal(0,.15)),(s,0,0),f'bullet_tile_{int(rnd.integers(6))}',L=8,rot=rnd.uniform(0,6),s=1.4)
# f) triage alcove walls
A_=lambda k,z,y,L=5,**a: wall((9.2,y,z),(1,0,0),k,L=L,**a)
A_('msg_jour_9',21.6,1.75,w=1.2); A_('tally_0',21.3,1.4); A_('tally_1',21.8,1.38); A_('notice_2',22.7,1.6,L=3); A_('msg_trop_longtemps',24.4,1.75,w=1.9); A_('sign_secours',25.9,2.05,L=2,w=.6); A_('blood_hand_1',23.2,1.15,L=7); A_('blood_drip_3',23.4,1.1,L=7); A_('flyer_child',26.1,1.45,L=3); A_('notice_3',25.2,1.35,L=3); A_('poster_mains',20.75,1.5,L=2,w=.6)
wall((9.2,1.5,23.5),(0,0,1),'blood_splat_9',w=.9,L=7); wall((9.4,1.55,23.5),(0,0,-1),'msg_priez',w=1.3,L=5)
# g) loose violence elsewhere
for x,z,k,w,r in((-5.2,1.2,'blood_dry_0',.8,.3),(5.6,-9.6,'blood_pool_3',1.1,1.),(4.6,-14.2,'blood_splat_2',.9,2.),(-5.0,-17.4,'blood_splat_5',.6,1.),(4.4,35.6,'blood_pool_0',1.2,.2),(-4.6,31.4,'blood_splat_9',.9,.5),(-6.2,12.2,'blood_dry_1',.8,2.),(-9.6,12.2,'blood_splat_8',.6,2.6),(-13.6,-12.6,'blood_pool_2',.9,.4),(5.4,1.0,'blood_dry_0',.9,3.)): ground(x,z,k,w=w,rot=r,L=6)
drag([(5.5,-9.8),(4.9,-11.4),(5.2,-13.2),(6.1,-15.4),(7.2,-17.6)],7,first='blood_drag_dry',mid=('blood_drag_dry',),last='blood_drag_dry',o=.85); steps((-4.9,11.4),(-7.4,12.1),.5,.4); steps((-8.,12.),(-12.6,11.5),.45,.15); hall(1,-12.95,1.3,'blood_drip_2',h=1.5,L=7,tol=False); hall(1,36.2,1.35,'blood_splat_4',w=.8,L=7); hall(-1,-28.95,1.3,'blood_drip_3',L=7)
for i in range(9): hall(1,36.3+rnd.normal(0,.5),1.4+rnd.normal(0,.35),f'bullet_tile_{i%6}',L=8,rot=rnd.uniform(0,6.28),d=.14,s=rnd.uniform(1.2,1.6))
for i in range(8): hall(1,-14.9+rnd.normal(0,.5),1.7+rnd.normal(0,.4),f'bullet_tile_{(i+2)%6}',L=8,rot=rnd.uniform(0,6.28),d=.14,s=rnd.uniform(1.2,1.6))
for i in range(9): car(f'bullet_metal_{i%6}',11.2+rnd.normal(0,1.3),1.0+rnd.normal(0,.3),-1,L=8,d=.12,s=1.4,rot=rnd.uniform(0,6.28))
for i in range(8): B(f'bullet_metal_{i%6}',-8.4+rnd.normal(0,.9),1.2+rnd.normal(0,.3),-1,L=8,rot=rnd.uniform(0,6.28))
# ═════════ 7. water: puddles under leaks, streaks above them ═════════
LEAK=[(-1,7.6,1.),(-1,-2.6,1.1),(-1,-10.7,1.),(-1,16.2,.9),(-1,24.6,1.1),(-1,31.2,.8),(-1,-18.6,1.),(-1,-29.6,1.3),(-1,-33.4,1.),(1,2.2,1.),(1,7.4,.9),(1,-9.6,1.1),(1,-14.6,1.),(1,-21.2,1.2),(1,-29.4,1.3),(1,-35.4,1.),(1,13.0,.9),(1,18.2,1.),(1,30.2,.9)]
for i,(sd,z,s) in enumerate(LEAK):
    hall(sd,z,3.75,f'wet_streak_{i%3}',h=2.3*s,L=0,tol=False,o=.9); hall(sd,z+rnd.normal(0,.3),4.15,f'limescale_{i%3}',h=1.25*s,L=0,tol=False,o=.9)
    if i%2==0: hall(sd,z+rnd.normal(.2,.3),3.7,f'rust_streak_{i%3}',h=1.1*s,L=0,tol=False)
    x=sd*(6.55 if sd*z not in() else 6.4); ground(x-sd*.35,z+.1,f'puddle_{[0,2,5,1,3][i%5]}',w=[2.0,1.4,2.1,1.7,2.3][i%5]*s,rot=(np.pi/2 if i%5 in(2,4,3) else rnd.uniform(0,6)),L=0,d=.18)
    if i%3==0: ground(x-sd*1.8,z+.7,'puddle_4',w=.8*s,rot=rnd.uniform(0,6),d=.1)
for x,z,k,w,r in [(-5.4,3.4,'puddle_1',2.0,1.4),(-4.6,8.8,'puddle_3',2.4,1.7),(4.7,5.,'puddle_5',2.1,1.5),(5.,-2.6,'puddle_0',2.2,.5),(-4.8,-15.6,'puddle_0',2.5,1.),(-5.6,-21.6,'puddle_0',2.8,2.),(-4.5,-24.2,'puddle_3',2.8,1.3),(4.8,-24.4,'puddle_0',2.7,.7),(5.6,-27.2,'puddle_1',2.2,1.6),(-5.4,-28.,'puddle_5',2.4,1.6),(4.9,-19.4,'puddle_3',2.5,1.8),(5.1,25.,'puddle_1',1.8,.4),(-4.9,35.,'puddle_5',2.,1.5),(5.,12.4,'puddle_3',2.3,1.6),
    (-14.1,8.4,'puddle_3',2.2,1.55),(-13.7,3.6,'puddle_1',1.7,.4),(-14.2,-1.6,'puddle_0',2.3,.8),(-13.8,-6.6,'puddle_5',2.0,1.5),(-14.,-11.6,'puddle_2',1.5,2.),(-10.3,12.1,'puddle_3',2.1,.05),(-10.2,-14.1,'puddle_1',1.8,.1),(9.1,-18.,'puddle_5',1.7,.1),(-6.,-33.,'puddle_0',2.4,2.6),(5.7,-33.4,'puddle_1',2.1,1.)]: ground(x,z,k,w=w,rot=r,L=0,d=.18)
# vault crown: damp, leaks, soot over the fires
def crown(x,z,k,**a):
    q=cast((x,3.6,z),(0,1,0),skip=('metal','cloth','plastic','glass'))
    if q is not None: 
        n=nz([-x/AX**2,-(q[0][1]-YC)/BY**2,0]); put(k,q[0]+n*.06,n,L=0,d=.55,**a)
for x,z,k,w in [(-2.,6.,'leak_moss_0',2.6),(2.2,-3.,'leak_grime',2.4),(.5,14.,'damp_0',2.4),(-1.6,-12.,'leak_moss_1',2.6),(1.4,-19.,'damp_0',2.8),(-2.4,-22.5,'mould_1',2.2),(2.8,-22.6,'leak_moss_0',2.6),(-.6,22.,'leak_hole_0',1.2),(2.4,27.,'damp_1',2.6),(-2.4,30.,'leak_grime',2.4),(0.,36.8,'soot_0',3.6),(1.9,37.,'soot_2',3.4),(-2.2,36.4,'soot_1',3.0),(-1.,-35.,'damp_0',2.8),(1.6,-36.,'leak_moss_1',2.6),(0.,1.,'leak_hole_1',1.1)]: crown(x,z,k,w=w,rot=rnd.uniform(-.3,.3)+(np.pi/2 if 'streak' in k else 0))
hall(1,31.2,2.7,'soot_1',w=2.6,L=6,o=.9); hall(1,30.6,1.2,'soot_2',w=2.4,L=6,o=.85); ground(5.7,31.2,'scorch_0',w=2.2,L=1); ground(5.2,30.2,'soot_0',w=2.2,L=1,o=.7); ground(4.6,14.4,'scorch_1',w=.9,L=1); ground(-5.2,-10.4,'scorch_1',w=.8,L=1,o=.8)
for x,z,s in((.4,40.4,3.),(-1.6,39.,2.2),(1.8,42.,2.4)): ground(x,z,'scorch_2',w=s,L=1,top=.6,d=.3)
# ═════════ 8. grime in every corner, cracks, missing tiles ═════════
def openz(sd,z,m=.7): return any(s==sd and z0-m<z<z1+m for s,z0,z1,_ in OPEN)
i=0
for sd in(-1,1):
    for z in np.arange(-36.8,37.5,2.25):
        i+=1; z=z+rnd.normal(0,.15)
        if openz(sd,z,.9): continue
        hall(sd,z,.30,f'grime_edge_{i%2}',w=2.55,L=0,o=rnd.uniform(.75,1.)); ground(sd*7.12,z,f'grime_edge_{(i+1)%2}',w=2.5,h=.65,rot=(np.pi/2 if sd<0 else -np.pi/2)*-1,L=0,o=rnd.uniform(.7,1.),d=.12)
        if i%3==0: ground(sd*7.05,z+.6,f'dust_pile_{[0,2][i%2]}',w=1.7,rot=(np.pi/2 if sd<0 else -np.pi/2)*-1,L=1,d=.12)
        if z<-15 or i%7==0: hall(sd,z+.5,.22,f'base_moss_{i%3}',w=2.0,L=1)
for z in np.arange(-13.8,12.5,2.3):
    for s in(-1,1):
        i+=1; wall((-14,.28,z),(s,0,0),f'grime_edge_{i%2}',w=2.5,L=0,o=.95); ground(-14+s*1.18,z,f'grime_edge_{(i+1)%2}',w=2.4,h=.6,rot=(np.pi/2 if s<0 else -np.pi/2)*-1,L=0,d=.12)
for z in np.arange(-34,37,4.4): # trench walls: tide marks, rust and moss
    for s in(-1,1): i+=1; wall((s*2.9,-.5,z+rnd.normal(0,.4)),(s,0,0),['leak_grime','base_moss_1','leak_moss_0','rust_streak_2'][i%4],w=2.2,h=.95,L=0,d=.2)
for sd,z,y,k,w in [(-1,2.95,2.75,'crack_1',1.5),(-1,-11.3,.95,'crack_0',1.1),(-1,-17.2,2.9,'crack_2',1.9),(-1,-31.,2.95,'crack_2',2.1),(-1,15.6,1.0,'crack_1',1.4),(-1,29.6,1.2,'crack_0',1.1),(1,.3,1.15,'crack_1',1.3),(1,-7.6,1.15,'crack_0',1.0),(1,-15.,2.9,'crack_2',1.9),(1,-28.4,2.95,'crack_1',1.8),(1,19.1,2.5,'crack_0',1.1),(1,36.,2.9,'crack_2',1.8),(-1,36.8,2.9,'crack_1',1.6),(1,-36.6,2.8,'crack_2',1.9),
    (-1,-16.4,1.3,'tiles_missing_0',1.05),(-1,8.6,1.3,'tiles_missing_2',.75),(-1,-24.,1.1,'tiles_missing_1',1.3),(-1,-29.,.9,'tiles_missing_3',1.8),(1,-29.8,2.35,'tiles_missing_3',1.8),(1,5.8,2.75,'tiles_missing_2',.75),(1,18.8,1.05,'tiles_missing_0',1.05),(1,-8.5,1.55,'tiles_missing_1',1.2),(1,35.,2.75,'tiles_missing_3',1.8),(-1,35.2,1.15,'tiles_missing_1',1.3),(-1,16.5,2.95,'tiles_missing_0',1.)]: hall(sd,z,y,k,w=w,L=1,tol=False,rot=rnd.choice([0,0,np.pi]) if 'tiles' in k else rnd.normal(0,.1))
for x,z,k,w in [(-5.,6.6,'crack_3',2.2),(-6.1,-3.,'crack_2',1.9),(5.4,8.8,'crack_3',2.1),(5.8,-12.2,'crack_2',1.8),(-4.7,18.,'crack_3',2.2),(5.2,28.6,'crack_2',1.9),(-13.7,5.6,'crack_3',2.),(-5.,-19.4,'crack_2',2.2),(4.9,-30.4,'crack_3',2.2)]: ground(x,z,k,w=w,rot=rnd.uniform(0,6.28),L=0,d=.18)
for x,z,w in [(-5.6,7.8,1.1),(-6.3,18.6,1.1),(5.6,3.3,1.1),(6.0,9.8,1.1),(-6.1,-7.6,1.1),(-5.,-1.,1.2),(5.2,-7.6,1.1),(-13.6,10.4,1.2),(-5.8,32.8,1.1),(6.1,-22.8,1.)]: ground(x,z,f'gum_{int(rnd.integers(2))}',w=w,rot=rnd.uniform(0,6.28),L=0,d=.08)
for x,z,k,w in [(-4.8,13.8,'oil_0',1.3),(5.,18.,'oil_1',.9),(-6.,28.,'oil_1',.9),(6.2,-6.2,'oil_0',1.),(5.6,21.6,'oil_1',.8),(0.,24.,'oil_0',1.4),(.2,30.,'oil_0',1.5)]: ground(x,z,k,w=w,rot=rnd.uniform(0,6.28),L=0,top=.6)
for i,z in enumerate(np.arange(-35,36,5.2)):
    for s in(-1,1): ground(s*(5.0+rnd.normal(0,.35)),z+rnd.normal(0,.8),f'grime_scuff_{(i+(s>0))%2}',w=2.0,rot=rnd.normal(np.pi/2,.4),L=0,d=.18,o=.8)
# tactile strip + platform nose wear
for z in np.arange(-36,37,2.0):
    for s in(-1,1): i+=1; ground(s*3.645,z,f'tactile_wear_{i%2}',w=2.0,h=.42,rot=s*np.pi/2,L=1,c=(.74,.72,.68),d=.1)
# ═════════ 9. litter ═════════
for x,z,k,w in [(-5.9,4.4,'paper_litter_0',1.2),(-4.6,1.9,'paper_litter_1',.9),(-6.4,9.8,'tickets',.4),(-8.6,12.4,'tickets',.4),(-9.2,11.4,'paper_litter_3',1.3),(5.9,22.4,'paper_litter_1',1.),(8.6,25.4,'paper_litter_3',1.3),(9.6,21.4,'paper_litter_1',.9),(5.4,28.2,'paper_litter_0',1.2),(6.2,29.2,'paper_litter_1',.9),(9.4,-2.0,'paper_litter_1',.9),(8.4,-5.2,'paper_litter_3',1.2),(-5.6,-4.2,'paper_litter_2',.7),(-6.2,-9.2,'paper_litter_0',1.1),(5.6,.4,'paper_litter_0',1.1),(5.1,7.4,'paper_litter_2',.7),(4.6,-5.2,'tickets',.4),(-14.4,6.6,'paper_litter_3',1.3),(-13.4,1.6,'tickets',.4),(-14.4,-4.2,'paper_litter_1',.9),(-13.6,-9.4,'paper_litter_0',1.1),(-5.9,16.6,'paper_litter_1',1.),(-4.7,24.4,'paper_litter_0',1.2),(-5.8,30.2,'paper_litter_2',.7),(6.,34.,'paper_litter_3',1.2),(5.,-16.6,'paper_litter_2',.7),(8.,-18.,'paper_litter_3',1.2),(-4.9,-13.4,'paper_litter_1',.9)]: ground(x,z,k,w=w,rot=rnd.uniform(0,6.28),L=4,d=.18)
for x,z,w in [(-3.9,-25.,1.5),(4.3,-26.6,1.5),(-5.2,-30.,1.4),(5.6,-31.,1.4),(-5.9,-23.4,1.1),(6.3,-25.,1.1),(-1.6,-31.6,1.5),(1.9,-24.4,1.4),(-15.2,1.,1.2),(-14.4,-1.2,1.),(-17.8,.3,1.1),(4.4,-22.,1.1),(-4.4,-20.4,1.)]: ground(x,z,f'leaves_{int(rnd.integers(3))}',w=w,rot=rnd.uniform(0,6.28),L=4,top=3.5,y=4.,d=.35)
for x,z,r in((-4.7,12.9,.4),(4.7,20.3,1.2),(-13.,-1.4,1.5)): ground(x,z,'tape_cordon',w=1.6,rot=r,L=4,d=.18)
# ═════════ finish ═════════
OUT.sort(key=lambda t:(t[0],t[1])); D=[t[2] for t in OUT]
if __name__=='__main__':
    # overdraw estimate: sample points on surfaces
    P=np.array([d['pos'] for d in D]); N=np.array([d['normal'] for d in D]); Sz=np.array([d['size'] for d in D]); rt=np.array([d['rot'] for d in D]); up=np.where(np.abs(N[:,1:2])>.9,[[0,0,-1]],[[0,1,0]]); rr=np.cross(up,N); rr/=np.linalg.norm(rr,axis=1)[:,None]; uu=np.cross(N,rr); c,s=np.cos(rt)[:,None],np.sin(rt)[:,None]; r2,u2=rr*c+uu*s,uu*c-rr*s
    def cnt(q): d=q[:,None]-P[None]; return ((np.abs((d*r2).sum(-1))<Sz[:,0]/2)&(np.abs((d*u2).sum(-1))<Sz[:,1]/2)&(np.abs((d*N).sum(-1))<Sz[:,2]/2)).sum(1)
    g=np.random.default_rng(0); z=g.uniform(-37,37,6000); fl=np.stack([g.choice([-1,1],6000)*g.uniform(3.5,7.4,6000),z*0,z],-1); y=g.uniform(.05,4.2,6000); wl=np.stack([g.choice([-1,1],6000)*AX*np.sqrt(1-((y-YC)/BY)**2),y,z],-1)
    for n,q in(('platform floor',fl),('hall wall',wl)): k=cnt(q); print(f'overdraw {n}: mean {k.mean():.2f} p95 {np.percentile(k,95):.0f} max {k.max()} worst at {q[k.argmax()].round(1).tolist()}')
    if miss: print('MISSING in atlas:',sorted(miss))
    if fails: print('skipped:',len(fails),fails[:14])
    from collections import Counter; print(len(D),'decals',dict(Counter(re.sub(r'_\d+$','',d['kind']).split('_')[0] for d in D)))
    if '--apply' in sys.argv: # swap our decals inside level.json without a full assemble (others' decals are kept)
        lp=R+'/public/assets/level/level.json'; lv=json.load(open(lp)); old={json.dumps(d,sort_keys=True) for d in json.load(open(R+'/work/art2d/placements.json'))['decals']}; oth=[d for d in lv['decals'] if json.dumps(d,sort_keys=True) not in old]; assert len(oth)<200,len(oth); lv['decals']=D+oth; json.dump(lv,open(lp+'.a2d','w'),indent=0); os.replace(lp+'.a2d',lp); print('applied; foreign decals kept:',len(oth))
    json.dump({'decals':D},open(R+'/work/art2d/placements.json.tmp','w')); os.replace(R+'/work/art2d/placements.json.tmp',R+'/work/art2d/placements.json')
