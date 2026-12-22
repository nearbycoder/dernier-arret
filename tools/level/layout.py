"""Shared blueprint constants, materials, lights, shots, spawns (game coords)."""
import numpy as np
from lib import A,W,ROOT
PH=f'{ROOT}/work/src/polyhaven'; T=f'{W}/tex'
def ph(n,scale,**k): return dict(diff=f'{PH}/{n}/{n}_diff_2k.jpg',nor=f'{PH}/{n}/{n}_nor_gl_2k.jpg',arm=f'{PH}/{n}/{n}_arm_2k.jpg',scale=scale,**k)
def tl(n,**k): return dict(diff=f'{T}/{n}_diff.png',nor=f'{T}/{n}_nor.png',arm=f'{T}/{n}_arm.png',scale=1.2,surface='tile',**k)
MATS=dict(
 tile=tl('tile_white',grime=.0,detail=False), trim=tl('tile_trim',grime=.3,detail=False),
 mortar=dict(diff=f'{T}/mortar_diff.png',nor=f'{T}/mortar_nor.png',arm=f'{T}/mortar_arm.png',scale=1.2,grime=.2), strip=dict(diff=f'{T}/strip_diff.png',nor=f'{T}/strip_nor.png',arm=f'{T}/strip_arm.png',scale=.6,grime=.3),
 biscuit=ph('grey_plaster_03',.8,color=(.80,.70,.58),grime=.2), render=ph('grey_plaster_03',1.6,color=(.62,.58,.54),grime=.4), plaster=ph('damaged_plaster',2.4,color=(.80,.84,.84),grime=.4),
 brick=ph('broken_brick_wall',2.0,color=(.46,.50,.52),grime=.5), masonry=ph('rough_plaster_brick_02',2.0,color=(.7,.68,.66),grime=.5),
 floor=ph('asphalt_floor',1.25,color=(.36,.40,.44),grime=.25), floor2=ph('asphalt_02',1.7,color=(1.25,1.2,1.12),grime=.25), floor3=ph('concrete_floor_damaged_01',1.9,color=(1.5,1.5,1.5),grime=.25), slab=ph('dirty_concrete',2.0,color=(.62,.6,.57),grime=.4), concrete=ph('concrete_layers_02',2.5,color=(.6,.57,.53),grime=.5),
 granite=ph('concrete_wall_008',1.5,color=(.75,.75,.78),grime=.3), asphalt=ph('asphalt_02',2.5,grime=.1), mud=ph('brown_mud_02',2.0,surface='dirt',wet=.5,grime=.3),
 ballast=ph('gravel_floor_02',1.3,color=(.27,.24,.21),surface='dirt',grime=.5), rubble=ph('concrete_debris',1.8,color=(.8,.76,.72),surface='dirt',grime=.3),
 sleeper=ph('old_planks_02',1.6,color=(.35,.31,.28),surface='wood',grime=.5), wood=ph('old_planks_02',1.6,surface='wood',grime=.3),
 rust=ph('rust_coarse_01',1.2,color=(.6,.55,.52),surface='metal',kind='default',grime=.2), steel=ph('rusty_metal_02',1.5,color=(.28,.27,.27),surface='metal',kind='default',grime=.3),
 green=ph('green_metal_rust',1.5,surface='metal',kind='default',grime=.35), railtop=dict(color=(.42,.40,.38),rough=.32,metal=1.,surface='metal',kind='default',scale=1.),
 cable=dict(color=(.025,.025,.027),rough=.55,metal=0.,surface='plastic',kind='default',scale=1.), cablegrey=dict(color=(.16,.155,.145),rough=.6,metal=0.,surface='plastic',kind='default',scale=1.),
 white=dict(color=(.62,.61,.56),rough=.5,metal=0.,surface='metal',kind='default',scale=1.), yellow=dict(color=(.62,.40,.05),rough=.6,metal=0.,surface='concrete',kind='arch',scale=1.),
 enamel=dict(color=(.012,.03,.16),rough=.18,metal=0.,surface='metal',kind='default',scale=1.), glass=dict(color=(.75,.82,.8),rough=.08,metal=0.,alpha=.28,mode='BLEND',two=True,surface='glass',kind='glass',scale=1.),
 paper=ph('peeling_painted_wall',2.0,color=(.55,.62,.62),surface='wood',grime=.3), black=dict(color=(.02,.02,.02),rough=.8,metal=0.,surface='metal',kind='default',scale=1.),
 facade=ph('concrete_wall_008',3.0,color=(.55,.53,.5)), sky=dict(color=(0,0,0),rough=1.,metal=0.,emit=(3.4,4.3,5.4),kind='emissive',surface='glass',scale=1.),
 skydim=dict(color=(0,0,0),rough=1.,metal=0.,emit=(1.1,1.4,1.75),kind='emissive',surface='glass',scale=1.),
 tube=dict(color=(.8,.8,.8),rough=.3,metal=0.,emit=(12.,15.,12.5),kind='emissive',surface='glass',scale=1.), tubeoff=dict(color=(.55,.57,.54),rough=.2,metal=0.,surface='glass',kind='default',scale=1.),
)
HX,YC,AX,BY=7.5,.9,7.65,4.4
def vx(y): return AX*np.sqrt(np.clip(1-((np.asarray(y,float)-YC)/BY)**2,0,1))
def vy(x): return YC+BY*np.sqrt(np.clip(1-(np.asarray(x,float)/AX)**2,0,1))
_a=np.linspace(np.pi+np.arcsin(YC/BY),-np.arcsin(YC/BY),4001); _p=np.stack([AX*np.cos(_a),YC+BY*np.sin(_a)],-1); _s=np.r_[0,np.cumsum(np.linalg.norm(np.diff(_p,axis=0),axis=1))]; ST=_s[-1]
def V(s,t):
    """vault map: s arc length west→east, t=z. returns P,N (inward)"""
    s,t=np.broadcast_arrays(np.asarray(s,float),np.asarray(t,float)); a=np.interp(s,_s,_a); x,y=AX*np.cos(a),YC+BY*np.sin(a); n=np.stack([-np.cos(a)/AX,-np.sin(a)/BY,0*a],-1); return np.stack([x,y,t],-1),n/np.linalg.norm(n,axis=-1,keepdims=True)
def s_of_y(y,east=False): i=len(_s)//2; s=np.interp(y,np.maximum.accumulate(_p[:i,1]),_s[:i]); return ST-s if east else s
BED=-1.15; WATER=-.93; PX=3.4
# openings in the vault: side, z0,z1, spring height, crown height
OPEN=[('W',10.5,13.5,1.9,2.55),('W',-15.3,-12.75,1.9,2.55),('E',-6.0,-1.05,2.2,2.6),('E',20.1,27.0,1.9,2.65),('E',-19.05,-16.95,1.9,2.5)]
_sn=lambda z:round((z+38)/.075)*.075-38   # snap to the tile grid so jambs line up with tile joints
OPEN=[(a,_sn(b),_sn(c),d,e) for a,b,c,d,e in OPEN]
CX0,CX1,CZ0,CZ1=-15.5,-12.5,-15.5,13.5   # corridor
HOLE=(.25,-28.,2.75,3.05)
def hole_r(x,z):  # <1 inside hole; ragged
    from lib import vnoise,P3
    dx,dz=(x-HOLE[0])/HOLE[2],(z-HOLE[1])/HOLE[3]; a=np.arctan2(dz,dx); r=np.hypot(dx,dz); n=vnoise(P3(np.cos(a)*1.7+5,np.sin(a)*1.7+5,0),3)*.5+vnoise(P3(np.cos(a)*5+9,np.sin(a)*5,2),4)*.28; return r/(.72+n*.72)
POST_W=[(-35.2,2.4),(-26.2,4),(-20.2,4),(-7.8,4),(-.6,-5),(6.0,4),(19.0,4),(26.0,-5),(32.6,4)]   # (z centre, width) ; negative width = station name plate
POST_E=[(-32.5,4),(-23.6,4),(-11.4,-5),(3.4,4),(9.6,4),(15.8,-5),(32.4,4)]
PY0,PY1=.95,3.55
def tunnel_x(d,sgn): return .0042*d*d*(1 if sgn>0 else -1)   # lateral drift vs distance past portal
# ── LIGHTS (contract units). grp 0 stable 1 fluoro flicker 2 red 3 fire. rt=False → fully baked ─────
FL,WARM,RED,FIRE,DAY=(.80,1.,.78),(1.,.72,.42),(1.,.045,.02),(1.,.40,.10),(.74,.88,1.)
def _l(name,type,pos,color,I,rng,grp=0,rt=True,**k): return dict(name=name,type=type,pos=list(map(float,pos)),color=list(color),intensity=float(I),range=float(rng),group=grp,realtime=rt,**k)
def tube(name,x,y,z,L=330,grp=0,rt=True,axis='z',fl='none',seed=0,rng=11,dir=(0,-1,0),shadow='static',vol=.6): return _l(name,'rect',(x,y,z),FL,L,rng,grp,rt,dir=list(dir),size=[1.2,.06],right=[0,0,1] if axis=='z' else [1,0,0],shadow=shadow,volumetric=vol,flicker=fl,flickerSeed=seed)
LIGHTS=[
 _l('daylight_shaft','spot',(2.6,15.,-26.4),DAY,3900,26,dir=[-.17,-.98,-.105],inner=.13,outer=.27,shadow='static',volumetric=.36),
 _l('fire_wreck','point',(.4,.55,40.4),FIRE,60,24,3,shadow='static',volumetric=.7,flicker='fire',flickerSeed=1),
 _l('fire_platform','point',(5.7,.55,31.2),FIRE,11,10,3,shadow='static',volumetric=.5,flicker='fire',flickerSeed=2),
 tube('tube_spawn',-4.75,3.42,9.0,210), tube('tube_e_broken',4.75,3.42,-9.6,390,1,fl='broken',seed=3), tube('tube_e_north',4.75,3.42,-19.0,90,1,fl='fluoro',seed=11), tube('tube_w_mid',-4.75,3.42,-10.6,195,1,fl='fluoro',seed=4),
 tube('tube_w_south',-4.75,3.42,25.4,110,0), tube('tube_alcove',9.4,2.5,23.4,130,0,rng=8), tube('tube_dangling',4.55,2.75,14.2,110,1,fl='broken',seed=9,dir=(-.35,-.94,0),shadow='none'),
 _l('red_corridor_n','point',(-14.,2.42,7.),RED,5.5,9,2,shadow='static',volumetric=.6,flicker='pulse',flickerSeed=1), _l('red_corridor_s','point',(-14.,2.42,-8.6),RED,5.5,9,2,shadow='static',volumetric=.6,flicker='pulse',flickerSeed=2),
 _l('stair_daylight','spot',(-21.2,4.55,.2),DAY,42,10,dir=[.86,-.5,-.03],inner=.35,outer=.65,shadow='static',volumetric=.9),
 _l('booth_lamp','point',(9.35,1.32,-3.3),WARM,1.1,6,shadow='static',volumetric=.4),
 # baked only
 _l('tunnel_n_glow','point',(-1.,2.6,-55.),DAY,5,20,0,False), _l('tunnel_s_glow','point',(1.5,.6,56.),FIRE,30,22,3,False), tube('tube_n_far',-4.75,3.42,-33.5,90,0,False), tube('tube_s_far',4.75,3.42,35.2,40,1,False),
 _l('estair_leak','point',(11.4,3.2,-18.),DAY,1.2,7,0,False),
]
import json as _j,os as _o
_lay=f'{ROOT}/work/props/layout.json'
if _o.path.exists(_lay):
    _q=_j.load(open(_lay)); LIGHTS+=[dict(l,range=float(l.get('range',5)),realtime=l.get('realtime',True),group=l.get('group',0)) for l in (_q.get('lights',[]) if isinstance(_q,dict) else [])]
_trl=f'{ROOT}/public/assets/train/train_lights.json'; CAR_A=(1.7,0.,11.5)   # car A stands unrotated here: its light file is in car-local axes
if _o.path.exists(_trl): LIGHTS+=[dict(l,pos=[float(a+b) for a,b in zip(l['pos'],CAR_A)]) for l in _j.load(open(_trl))['lights']]
def _sh(name,pos,yaw,pitch=0.,fov=75): return dict(name=name,pos=list(pos),yaw=float(yaw),pitch=float(pitch),fov=fov)
SHOTS=[_sh('spawn',(-5.4,1.65,6.),-.55,.02),_sh('hall_south',(-4.7,1.7,-14.2),np.pi+.1,-.02),_sh('collapse',(-4.7,1.7,-14.5),-.32,.10),_sh('mound_top',(-.4,2.2,-26.),np.pi-.12,-.05),_sh('corridor',(-14.2,1.6,12.3),.03,-.02),_sh('fire',(5.1,1.65,19.),np.pi+.16,-.03),
 _sh('tiles',(-5.6,1.55,1.2),np.pi/2+.35,.0),_sh('booth',(4.4,1.6,-5.4),-np.pi/2-.35,0.),_sh('alcove',(5.6,1.6,21.2),-np.pi/2-.55,-.05),_sh('trench',(-1.7,.45,2.),.12,.05),_sh('stair',(-13.3,1.6,.6),np.pi/2+.1,.16),_sh('hole_up',(-2.4,1.2,-23.4),-.42,.62),_sh('hall_wide',(4.8,2.0,30.),-.0+.14,.02)]
SEATS=[(6.0,5,False),(19.0,5,False),(-20.2,5,False),(-7.8,4,False),(32.6,4,False),(3.4,5,True),(9.6,5,True),(-23.6,4,True),(32.4,4,True)]
