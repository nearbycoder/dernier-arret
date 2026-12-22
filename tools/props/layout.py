"""layout.py → work/props/layout.json. Deterministic; props that are not built yet are skipped (rerun later)."""
import sys,os,json,math; sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from place import *
B=np.load(ROOT+'/work/props/base.npz'); XT=[]; XF=[]
for i in json.load(open(ROOT+'/work/level/dress.json'))['instances']:   # the level agent's own dressing: rubble = ground, the rest = obstacles
    n=i['glb'].split('/')[-1][:-4]; f=f'{ROOT}/work/level/glb_inst/{n}.glb'
    if not os.path.exists(f) or n.startswith(('cables','fix','dangle','shards','hole')): continue
    R=Rn.from_quat(i['rot']).as_matrix(); k=i['scale']
    for _,v,tr in glb(f):
        v=v*k@R.T+np.array(i['pos'])
        if n.startswith(('rub','barrier','booth')): XT.append(v[tr].astype('f4'))
        if n.startswith(('seat','jbox')): XF.append(v)
w=World(np.concatenate([B['level'],B['cars'],*XT]),seed=11)
for v in XF: w.foot.append((w.poly(v),v[:,1].min()-.45,v[:,1].max())); r=w.r; pi=math.pi
EM=[];LI=[];DE=[];ST=[];PK=[]
WX,EX=-7.49,7.49; BED=-1.1; WATER=-.93
def story(id,title,pos,text=''): w.story=id; ST.append(dict(id=id,title=title,pos=pos,text=text))
def em(n,p,scale=1.,d=None): e=dict(name=n,pos=[round(float(x),3) for x in p],scale=scale); d and e.__setitem__('dir',d); EM.append(e)
def dec(kind,x,z,size,rot=None,y=None,normal=(0,1,0),op=1.,yf=2.4):
    gy=y if y is not None else w.gy(x,z,yf)
    if gy is not None: DE.append(dict(kind=kind,pos=[round(x,3),round(gy,3),round(z,3)],normal=list(normal),size=[size,size,.25] if np.isscalar(size) else list(size),rot=round(r.random()*6.28 if rot is None else rot,3),opacity=op))
P,S=w.place,w.scatter
SMALL=['soda_can','can_rusted','can_beans','can_tomato','sardines','milk_carton','bottle_water','paper_ball','news_open','news_flat','news_flat','litter_06','litter_07','litter_11','litter_13','brick','tile_shard_a','tile_shard_b','tile_shard_b','stone_a','stone_b','beer_bottle']
SHOES=['shoe_loafer','shoe_boot_red','shoe_child','shoe_dress']
CASES=['suitcase_brown','suitcase_green','suitcase_stickers','suitcase_stickers','briefcase']
BAGS=['backpack_tan','backpack_olive','handbag']
R90=eul(90,0,0); RZ=eul(0,0,90)
# ══ STORIES ══════════════════════════════════════════════════════════════════
story('triage_camp','Triage camp overrun',[9.2,0,23.5],'Improvised field hospital in the east alcove: cots, drips, one body never collected.')
P('hospital_bed',10.4,23.35,.0,wall=('x',10.95)); P('cot_camp',8.25,26.5,.03); c=P('cot_camp',8.2,24.5,pi/2+.1); P('gurney_covered',8.05,22.2,pi/2+.09); dec('blood_pool',9.6,22.2,.9); 
for x,z in((10.6,24.75),(7.6,25.3)): P('iv_stand_bag',x,z)
w.on(c,'blanket_crumpled',.5,.4)
t=P('desk_metal',10.2,20.75,0,wall=('z',20.12,-1)); 
if t:
    w.on(t,'medical_supplies',.3,.5); w.on(t,'bandage_roll',.45,.2,rest='any'); w.on(t,'bandage_roll',.5,.7); w.on(t,'forms_stack',.85,.4); PK.append(dict(pos=[10.55,round(float(t['top'])+.08,3),20.62],yaw=0,kind='medkit'))
t=P('tool_cart',10.45,26.4,pi/2,wall=('x',10.95)); 
if t: PK.append(dict(pos=[round(float(t['T'][0]),2),round(float(t['top'])+.03,3),26.4],yaw=1.,kind='rifle'))
P('stretcher',6.7,23.2,1.25); P('tarp_hang',8.1,20.55,.04,y=0.02,col=False); P('trashbag',10.6,25.3); P('trashbag',10.3,25.05); P('bucket_zinc',7.9,24.0); P('wheelchair',7.0,26.9,2.3); P('crutches',7.5,22.9); P('stool_folding',7.2,23.9); P('searchlight',9.0,20.5); P('blanket_crumpled',9.5,24.2,sc=.8)
S(['bandage_roll','forms_stack','news_flat','paper_ball','bottle_water','litter_07'],14,(7.7,10.7,20.6,26.7),sc=1); P('leaflets_a',8.9,23.3); P('papers_c',9.8,25.6); P('glass_scatter',9.4,21.3,sc=.7)
story('body_row','Bodies nobody came back for',[6.6,0,29],'Tagged bodies lined along the east wall, a candle at each head.')
for i,(n,z) in enumerate([('body_bag_a',27.9),('corpse_sheet_a',28.75),('body_bag_b',29.6),('body_bag_c',30.35)]): P(n,6.35,z,pi/2+r.uniform(-.09,.09)); P('candle_cluster' if i%2 else 'grave_lantern',7.25,z+.12); P('forms_stack' if i==1 else 'news_flat',5.25,z,sc=.6)
dec('blood_pool',6.0,28.8,.8); dec('blood_drag_start',5.6,27.6,[1.6,.5,.3],.4)
story('barricade','The corridor barricade',[-14.6,0,-5.2],'Station furniture stacked against whatever came up from the tunnel. Breached on one side.')
bar=w.pile(['desk_metal','bench_wood','shelves_steel','chair_school','chair_monobloc','bench_wood','chair_wood','tv_old','chair_school','crate_wood_a','chair_wood','suitcase_stack','tyre','stool_folding'],(-14.75,-5.2),(.55,.95),[('x',-15.45,-1),('x',-13.98,1)],150,.55,.42,5)
w.lean('plank_b',-15.42,-3.7,18); w.lean('plank_e',-15.42,-6.9,24); P('plank_a',-14.1,-4.0,.4); P('plank_c',-14.3,-6.9,1.9); dec('blood_smear',-13.4,-5.3,1.1); dec('blood_drag_mid',-13.3,-7.2,[2.4,.6,.3],0); P('casings_a',-13.6,-3.4); P('chips_b',-14.2,-4.2); P('news_open',-13.4,-6.5); P('tape_b',-13.7,-6.3,.2,y=1.0,col=False) if 0 else None
story('memorial','Memorial under the station name',[-7,0,-1.6],'Candles, flowers and children’s shoes under the enamel plate.')
P('candle_cluster',-7.12,-1.6); P('candle_cluster',-6.95,-.7,2.); P('candles_tall',-7.2,-1.05); [P('grave_lantern',-7.2+r.uniform(-.05,.35),z) for z in(-2.3,-2.05,-1.3,-.35,.05,.3)]; P('bouquet_a',-6.75,-1.95,1.2); P('bouquet_wilted',-6.7,-1.25,1.9); P('bouquet_wilted',-7.0,-.1,.7); P('bouquet_a',-6.8,.45,2.3); P('teddy',-7.15,-2.75,pi/2+.2); P('shoe_child',-6.62,-.72,.4); P('shoe_child',-6.55,-.55,.55); P('football',-7.1,.75); P('leaflets_a',-6.7,-1.,sc=.75); [P('rose',-6.6+r.uniform(-.2,.3),z) for z in(-2.5,-1.6,-.4,.2)]; P('forms_stack',-7.0,-1.85,.3,sc=.8)
LI.append(dict(name='memorial_candles',type='point',pos=[-6.9,.28,-1.2],color=[1,.5,.16],intensity=1.1,range=4,flicker='fire',flickerSeed=31,group=0,shadow='none',volumetric=.1,realtime=True))
story('looted_machines','Looted ticket and coffee machines',[7,0,-7.6],'Prised open for coins and calories.')
P('ticket_machine',7.1,-7.35,-pi/2,wall=('x',7.44)); P('coffee_machine',7.1,.05,pi/2,wall=('x',7.44)); P('vending_machine',6.6,-.72-.2+1.75,rest=None,yaw=0) if 0 else None; P('tickets_a',6.3,-7.3); P('tickets_a',6.6,-6.7,sc=.7); P('glass_scatter',6.35,.1); P('crowbar',6.55,-7.0); S(['soda_can','milk_carton','litter_06','soda_can','bottle_water'],9,(5.7,7.0,-.7,.9)); P('casings_b',5.6,-6.9); dec('blood_hand',7.4,-6.6,.3,y=1.2,normal=(-1,0,0)); em('sparks_broken',[7.0,1.2,-7.2],.6)
story('pram','The pram at the platform edge',[-4.1,0,15.6],'Abandoned mid-step. A child’s shoe lies between the rails.')
P('pram',-4.05,15.55,-.55); P('shoe_child',-2.75,15.2,yf=0); P('teddy',-2.35,16.1,2.1,rest='any',yf=0); P('handbag',-4.5,16.3); dec('blood_drag_end',-3.8,14.6,[1.5,.5,.3],1.3); dec('blood_foot',-4.4,14.4,.5)
story('car_a_camp','Someone lived in car A',[1.7,0,18.0],'Bed, stove and tins behind the last doors of the lit carriage.')
yf=1.6; P('campfire_ash',1.75,17.55,yf=yf,sc=.62,col=False); [P('brick',1.75+.42*math.cos(a),17.55+.42*math.sin(a),a,yf=yf) for a in np.arange(0,6.2,.8)]; em('fire_small',[1.75,.1,17.55],.55); LI.append(dict(name='car_camp_fire',type='point',pos=[1.75,.38,17.55],color=[1,.42,.12],intensity=3.2,range=5,flicker='fire',flickerSeed=12,group=0,shadow='none',volumetric=.2,realtime=True))
P('sleeping_bag',1.1,18.05,.05,yf=.5,sc=.82) if 0 else None; P('blanket_crumpled',2.25,18.35,yf=yf,sc=.7); P('backpack_olive',1.2,18.55,2.9,yf=yf); P('camp_stove',2.35,17.7,yf=yf); P('can_beans',2.2,17.35,yf=yf); P('can_tomato',2.32,17.25,yf=yf,rest='any'); P('sardines',1.3,17.9,yf=yf); P('jug_plastic',2.6,18.5,yf=yf); P('wine_bottle_a',1.15,17.2,yf=yf,rest='any'); P('books',.98,18.2,pi/2,yf=yf,sc=.5) if 0 else None; P('news_flat',1.7,16.9,yf=yf)
for x,z,n in((1.5,8.0,'papers_c'),(1.8,11.6,'leaflets_a'),(1.7,14.2,'chips_c'),(1.6,5.9,'glass_scatter'),(1.7,9.6,'papers_c')): P(n,x,z,yf=yf,sc=.65)
for x,z,n in((2.2,6.7,'suitcase_stickers'),(1.25,10.4,'handbag'),(2.1,12.6,'shoe_dress'),(1.4,7.2,'shoe_boot_red'),(1.9,8.9,'soda_can'),(1.4,12.9,'umbrella'),(2.0,15.7,'backpack_tan')): P(n,x,z,yf=yf,rest='any',col=False)
dec('blood_smear',1.7,9.2,.9,yf=yf); dec('blood_hand',2.88,9.0,.3,y=1.3,normal=(-1,0,0))
story('last_stand','Last stand of the escort',[-6.2,0,33.8],'Sandbags, spent brass, a riot shield. They were facing the south tunnel.')
P('sandbags_wall_a',-6.45,35.2,.06,sc=1); P('sandbags_curve',-6.5,33.7,2.6); P('sandbag_b',-4.7,34.5); P('sandbag_b',-5.1,33.8); P('riot_shield',-6.3,31.3,rest='any'); P('casings_a',-5.9,33.9); P('casings_a',-5.3,34.3); P('casings_b',-6.4,34.4); P('ammo_can',-6.9,34.2); P('ammo_crate',-7.0,32.9,pi/2,wall=('x',WX)); P('corpse_sheet_b',-6.0,32.3,.5); P('megaphone',-5.5,32.9,rest='any'); P('torch_6v',-6.7,33.5,rest='any'); P('barrier_vauban',-4.45,36.4,.3); dec('blood_pool',-6.1,32.6,1.1); dec('blood_splat',-5.5,33.8,1.3); dec('blood_castoff',-6.5,34.9,1.)
story('rat_supper','Rat supper',[6.6,0,12.4],'A family meal interrupted; the rats finished it.')
P('homeless_shelter',6.35,12.5,.2,sc=.72,col=False); P('baguette',5.35,11.6); P('sardines',5.15,11.9); P('can_beans',5.4,12.1,rest='any'); P('milk_carton',5.0,12.4,rest='any'); [P('rat',x,z,a) for x,z,a in((5.55,11.45,2.6),(5.05,11.65,5.1),(5.2,12.2,1.2),(5.75,13.0,.2))]; P('jug_plastic',5.7,13.6); P('crate_milk',6.9,13.9); P('bone_a',4.9,12.1); P('bone_c',5.3,12.6); em('flies',[5.3,.35,11.9],.6)
story('luggage_trail','Evacuation luggage trail',[-5,0,-20],'One bag per person. They dropped them one by one on the way into the north tunnel.')
w.pile(['suitcase_brown','suitcase_green','suitcase_stickers','suitcase_stickers','suitcase_stack','backpack_tan','briefcase','suitcase_brown','suitcase_green','backpack_olive','handbag'],(-6.55,-19.6),(.6,1.1),[('x',WX,-1)],130,.3,.3,9)
for i in range(26):
    t=i/25; z=-15.6-t*26; x=-5.2+1.2*math.sin(i*1.9) if z>-21 else -5.6+1.1*math.sin(i*2.3)
    if z<-36.5: x=-1.6+1.2*math.sin(i*2.7)
    if -34<z<-22 and r.random()<.4: continue
    P(r.choice(CASES+BAGS+SHOES+SHOES+['jacket_heap','clothes_heap','jean_jacket','umbrella']),x,z,rest='any' if r.random()<.75 else None,avoid=True,force=False,tol=.25,align=True,col=None)
P('wheelchair',-5.9,-33.6,2.7); P('clothes_heap',-5.0,-18.0); P('jacket_heap',-5.9,-22.0,align=True)
story('busker','The busker’s pitch',[-10.4,0,12.9],'Accordion, stool, tickets thrown instead of coins.')
P('stool_folding',-10.4,12.95,.2); P('accordion',-9.75,12.75,.5); P('suitcase_stickers',-10.5,12.2,.1); P('tickets_a',-10.4,12.0,sc=.45); P('wine_bottle_b',-10.95,13.1); P('newspaper_stack',-11.4,13.1,.2)
story('child_corner','A child’s corner',[-13.0,0,10],'Tricycle, football, plaid sleeping bag laid out behind crates.')
P('sleeping_bag_plaid',-12.95,8.8,.05,wall=('x',-12.52)); P('pillow',-12.85,7.95,.4); P('tricycle',-13.2,6.9,1.1); P('football',-13.6,8.3); P('teddy',-12.75,9.75,-1.6); P('crate_yellow',-12.8,10.1,.1); P('crate_red',-12.85,6.2,.3); P('books',-12.72,7.2,pi/2,sc=.6)
story('rescue_site','Cutting crew at car B',[-5.6,0,-9.6],'Generator still warm. The crew never finished cutting people out.')
P('generator',-6.75,-8.5,.5); P('jerrycan_red',-7.05,-7.7); P('jerrycan_rust',-6.8,-7.45,.7); P('cable_coil',-5.9,-8.2); P('cables_floor',-5.6,-9.6,1.3); P('toolbox',-6.7,-10.6,1.7); P('sledgehammer',-6.1,-10.9); P('ladder_alu',-6.9,-12.0,rest=eul(0,0,90)) if 0 else w.lean('ladder_alu',WX,-11.9,14); P('hand_truck',-7.0,-6.6,1.2); P('stretcher',-5.9,-12.4,.15); P('wet_floor_sign',-4.6,-7.2); P('barrier_vauban',-4.75,-5.6,1.45); dec('blood_drag_mid',-5.0,-11.2,[2.,.6,.3],.5); dec('oil',-6.6,-8.3,.9)
story('fallen_car','The car that fell through the street',[1.4,0,-32.5],'A burnt-out car slid off the crater edge and down the back of the mound.')
P('burnt_car_a',1.15,-33.2,.32,align=True,yf=1.5,sink=.06,tol=2); P('wheel_rim',-1.2,-33.4,rest='any',yf=0); P('tyre',-2.0,-32.2,align=True,yf=1); em('smoke_column',[1.1,.3,-33.4],.35)
story('burnt_wreck','The burning works train',[0,-1.1,42],'A maintenance trolley loaded with fuel rammed the tunnel mouth. It still burns.')
# the wagon + beams themselves are the level agent's barrier_s; keep the vault landings (x=0,-1.6 z=40.1) clear
for n,x,z,ya,k in(('steel_scrap',2.35,40.7,.4,.62),('wood_waste',-2.75,41.0,2.1,.6),('rubble_demo',2.9,41.4,1.1,.6)): P(n,x,z,ya,sc=k,yf=0,sink=.06,align=False,tol=9)
for n,x,z,rs in(('barrel_red',1.35,39.6,None),('barrel_blue',1.0,38.7,'any'),('barrel_blue',2.0,39.4,None),('barrel_red',2.75,39.3,1),('barrel_blue',-2.85,39.7,'any'),('tyre',.95,40.45,None),('tyre',1.0,40.5,None),('tyre',2.2,38.2,'any'),('corrugated_a',-2.75,38.6,None),('gas_tank_small',1.6,38.3,'any'),('burnt_engine',-2.7,37.2,None)): P(n,x,z,rest=rs,yf=0,on=n=='tyre')
w.lean('rusty_sheet',3.1,40.4,16,yf=0) if 0 else None
for p,k in(([1.7,-.5,40.9],1.1),([-2.3,-.3,41.4],1.)): em('fire_oil',p,k)
em('fire',[1.0,-1.0,40.0],.7); em('embers',[.3,.9,41.4],1.5); em('smoke_column',[.3,1.4,42],1.6); em('smoke_column',[2.,.8,42],1.1); dec('soot',0,38.8,3.,yf=0); dec('scorch',.4,39.4,2.2,yf=0); dec('oil',-1.,38.6,1.4,yf=0)
story('platform_fire','Trash fire on the east platform',[5.7,0,31.2],'A brazier the wounded were kept warm by.')
P('trash_can',5.72,31.25,.3); em('fire',[5.72,.82,31.25],.55); em('embers',[5.72,1.1,31.25],.5); P('pallet',6.9,32.2,.3); w.lean('pallet',EX,33.1,14); P('plank_c',6.2,31.9); P('plank_a',5.2,30.6,2.); P('chair_monobloc',6.3,30.2,-2.2); P('stool_folding',6.4,30.9+1.3,1.); dec('soot',5.7,31.2,1.8); dec('scorch',5.7,31.3,1.2)
story('north_barrier','The flooded north barrier',[0,-1.1,-42],'Army blocks and scrap where the evacuation went in. Water now stands knee-deep.')
for n,x,z,ya,rs in(('concrete_barrier',-2.35,-40.6,.12,None),('concrete_barrier_bw',-1.35,-41.15,-.1,None),('barrier_vauban',.85,-41.1,.1,'any'),('barrier_vauban',2.95,-39.6,1.3,None)): P(n,x,z,ya,rs,yf=0)
for n,x,z,ya,k in(('wood_waste',2.9,-41.0,1.2,.55),('steel_scrap',-2.9,-39.3,.2,.5)): P(n,x,z,ya,sc=k,yf=0,sink=.08,align=False,tol=9)
P('sandbags_wall_a',-1.9,-39.9,.1,yf=0,sc=.8); P('pallet',-1.0,-38.7,.4,rest='any',yf=0); P('tape_a',-.9,-40.45,0,y=-.1,col=False)
story('booth','The stationmaster stayed',[9.2,0,-3.6],'Announcements until the end: megaphone, cold coffee, a chair knocked over.')
# desk + wall panel are the level agent's booth_bits (top y≈.76)
for n,x,z,ya,rs,k in(('megaphone',9.62,-3.05,2.,None,1.),('cash_register',9.8,-4.15,-pi/2,None,1.),('news_flat',9.7,-3.5,None,None,.7),('wine_bottle_a',9.95,-2.95,0,None,1.),('forms_stack',9.8,-3.7,.4,None,.7),('can_beans',9.55,-3.35,0,None,1.)): P(n,x,z,ya,rs,k,yf=1.3,col=False)
P('chair_wood',8.9,-2.6,rest='any'); P('shelves_steel',10.1,-1.4,0,wall=('z',-1.08,1)); P('papers_c',8.7,-4.2); P('newspaper_stack_b',8.2,-1.5); P('glass_scatter',7.95,-3.4,sc=.8); P('glass_scatter',6.8,-4.0,sc=.9); P('trash_can',8.0,-5.5)
# ══ LANDMARK CLUTTER ═══════════════════════════════════════════════════════
w.story='collapse'
for n,x,z,ya,k in(('rubble_concrete',-5.3,-28.6,.4,.7),('rubble_concrete',5.9,-26.2,1.7,.7),('rubble_demo',5.7,-30.8,.9,.62),('rubble_slabs',-5.9,-24.6,2.3,.62),('rubble_concrete',-6.0,-32.0,.3,.6),('rubble_fine',6.4,-22.9,.2,.8),('rubble_demo',1.9,-22.9,2.6,.75),('rubble_fine',-1.6,-22.4,1.,.95),('rubble_demo',-.2,-28.2,1.3,.95),('rubble_roof',2.6,-30.2,.4,.8),('bricks_heap',-6.7,-21.6,.6,.6)): P(n,x,z,ya,sc=k,align=True,sink=.03,tol=9,yf=1.8,col=False if n in('rubble_interior',) else None)
for i in range(34): a=r.random()*6.28; d=r.random()**.6; P(r.choice(['concrete_chunk_a','concrete_chunk_b','concrete_chunk_c','concrete_chunk_d','concrete_chunk_d','brick','brick','stone_a','sandbag_b']),5.6*d*math.cos(a),-28+6.5*d*math.sin(a),rest='any',align=True,force=False,tol=.4,sink=.02,avoid=True,sc=r.uniform(.7,1.25))
P('rebar_a',.8,-25.2,.7,align=True,sink=.05); P('rebar_b',-1.6,-29.6,align=True,sink=.05); P('rebar_a',-2.2,-31.6,2.4,align=True,sink=.05); P('rebar_b',2.7,-26.8,align=True,sink=.05)
w.story='maintenance'
P('storage_cart',6.75,-13.6,pi/2,wall=('x',EX)); P('toolbox',6.7,-12.4,.3); P('cement_bag',6.8,-14.9,1.4); P('cement_bag',6.75,-14.95,1.7,on=True); P('cement_bag',6.2,-15.4,.6); P('utility_box',7.1,-11.1-.7,-pi/2,wall=('x',EX)); w.lean('ladder_wood',EX,-15.9,10); P('spade',6.3,-14.3); P('broom',5.7,-13.2); P('barrel_plastic',6.9,-16.3); P('bucket_zinc',6.2,-16.5,rest='any'); P('wet_floor_sign',5.0,-11.2,rest='any'); P('spray_cans',6.3,-11.6); w.lean('plank_b',EX,-10.4,14); w.lean('plank_d',EX,-10.15,19)
w.story='pickup_support'
for n,x,z,k in(('crate_wood_a',-6.75,21.15,'ammo'),('crate_wood_a',6.75,-21.4,'ammo'),('crate_wood_b',-15.0,12.75,'grenade'),('barrel_plastic',-12.95,-2.5,'smg')):
    t=P(n,x,z,pi/2 if abs(x)<8 else 0)
    if k=='ammo' and t: t=P(n,float(t['T'][0]),z+.03,pi/2+.14,on=True) or t
    t and PK.append(dict(pos=[round(x,3),round(float(t['top'])+.03,3),round(z,3)],yaw=.3,kind=k))
w.story='west_platform'
for n,x,z,k in(('trashbag',-7.0,3.3,{}),('trashbag',-6.75,3.75,{}),('cardboard_heap',-6.5,-14.4,dict(sc=.75)),('crate_milk',-7.1,4.3,{}),('mattress_bent',-6.9,24.3,{}),('barrel_plastic',-7.1,8.2,{}),('trash_can',-7.1,9.0,{}),('concrete_barrier',-5.2,-15.9,dict(yaw=.35)),('barrier_vauban',-5.6,28.6,dict(yaw=1.25)),('barrier_vauban',-4.3,20.9,dict(yaw=1.5,rest='any')),('security_camera',-7.15,9.75,dict(yaw=1.2,y=2.75,col=False)),('chair_school',-6.3,17.6,dict(rest='any')),('tile_heap',-6.8,-3.6,{}),('tile_heap',-6.9,27.0,{}),('bricks_burst',-7.0,30.8,{}),('bicycle',-6.6,10.0-3.1,dict(rest='any')),('carton_long',-7.0,-13.0,{}),('cardboard_box',-6.3,25.2,{}),('newspaper_stack',-7.1,19.0,{}),('bench_wood',-6.9,13.0-1.2+5.2-2,dict(yaw=pi/2)) ,('seat_row',-6.9,23.0-.4+3.2,dict(yaw=pi/2)),('seat_shell',-5.9,26.1,dict(rest='any')),('fluo_broken',-5.4,11.0,{}),('fluo_tube_broken',-5.2,10.2,{}),('tarp_heap',-6.6,30.0,{}),('jerrycan_plastic',-7.0,31.6,{}),('suitcase_brown',-5.9,3.0,dict(rest='any')),('shoe_loafer',-5.1,4.1,{}),('umbrella',-6.2,1.9,dict(rest='any')),('corpse_sheet_a',-6.3,-13.6+22.7-9.7+18,{})): P(n,x,z,**k)
dec('blood_pool',-6.3,17.3,1.); dec('blood_drag_mid',-5.4,7.8,[2.6,.7,.3],.3); dec('blood_drag_start',-5.0,10.0,[1.8,.6,.3],.1)
w.story='east_platform'
for n,x,z,k in(('mattress_flat',6.8,3.6,dict(yaw=pi/2+.1)),('blanket_crumpled',6.7,3.9,{}),('cot_camp',6.95,17.2,dict(yaw=pi/2+.06)),('sleeping_bag',6.6,10.0,dict(yaw=pi/2+.15)),('suitcase_stack',7.05,7.9,dict(yaw=1.6)),('trashbag',7.0,15.4,{}),('trashbag',6.7,14.9,{}),('trashbag',7.0,14.6,{}),('barrel_blue',7.0,18.7,{}),('barrel_blue',6.95,19.35,{}),('tarp_heap',6.7,6.2,{}),('concrete_barrier_bw',6.55,-20.3,dict(yaw=.12)),('barrier_vauban',3.95,-14.6,dict(yaw=1.52)),('tile_heap',6.9,2.0,{}),('bricks_burst',6.9,-23.7,{}),('ceiling_panels',5.4,15.9,{}),('chair_monobloc',5.4,3.0,dict(rest='any')),('wheelchair',6.7,34.1,dict(yaw=1.)),('mattress_bent',6.9,35.2,{}),('crate_red',6.9,10.6,{}),('crate_yellow',6.95,11.1,{}),('seat_row',7.0,34.4-10.9+13,dict(yaw=-pi/2)),('tv_old',6.8,-9.3,dict(rest='any')),('briefcase',5.3,6.6,{}),('jean_jacket',5.1,7.9,{}),('backpack_tan',6.2,8.3,{})):
    if x<20: P(n,x,z,**k)
w.story='corridor'
for n,x,z,k in(('trashbag',-15.1,4.0,{}),('trashbag',-15.0,4.5,{}),('cardboard_heap',-14.8,1.9+.6,dict(sc=.6)),('mattress_bent',-15.05,10.9,dict(yaw=1.6,sc=.85)),('ceiling_panels',-14.2,4.9,{}),('ceiling_panel_b',-13.3,3.4,{}),('fluo_broken',-13.4,-.3,{}),('fluo_tube_broken',-14.2,-9.4,{}),('wheelchair',-14.9,-10.4,dict(yaw=.7)),('tarp_heap',-15.0,-12.6,{}),('trash_can',-12.9,-11.6,{}),('hand_truck',-12.95,3.9,dict(yaw=-1.4)),('utility_box',-12.8,-8.3,dict(yaw=-pi/2,wall=('x',-12.52))),('suitcase_green',-13.2,.9,dict(rest='any')),('body_covered',-14.6,-13.9,dict(yaw=.8)),('newspaper_stack',-15.2,10.3,{}),('barrier_vauban',-9.6,-13.2,dict(yaw=.2,rest='any')),('bucket_zinc',-10.2,-14.9,{}),('carton_long',-9.0,-15.0,{}),('cardboard_box',-8.6,10.9,{}),('tile_heap',-11.6,-15.0,{}),('bricks_burst',-15.1,6.4,{}),('shoe_boot_red',-13.6,-1.4,{}),('crutches',-13.8,-12.3,{}),('chair_school',-16.6,.7,dict(rest='any')),('bone_b',-15.6,-.8,{}),('blanket_crumpled',-16.0,-.7,{})): P(n,x,z,**k)
dec('blood_pool',-14.6,-13.6,1.); dec('blood_drag_mid',-13.7,-1.8,[2.6,.7,.3],.1); dec('blood_hand',-12.51,-4.6,.3,y=1.3,normal=(-1,0,0))
# ══ HANGING ═════════════════════════════════════════════════════════════════
w.story='hanging'
def hang(n,x,z,yaw=None,sc=1.):
    h=w.ray(x,1.,z,d=(0,1,0)); p=Prop.get(n)
    if h[0] and p: w.put(n,ry(r.random()*6.28 if yaw is None else yaw),(x,h[0].y-.02,z),sc,col=False,support=False,foot=False)
    elif p is None: w.missing[n]=1
for n,x,z in(('cables_hang_a',-2.4,-24.4),('cables_hang_b',2.9,-24.7),('cables_hang_a',3.3,-30.6),('cables_hang_b',-2.8,-31.4),('cables_hang_a',-3.8,-12.2),('cables_hang_b',.4,-12.6),('cables_hang_a',4.7,14.9),('cables_hang_b',4.1,22.3),('cables_hang_a',-4.4,31.2),('cables_hang_a',-14.6,4.8),('cables_hang_b',-13.4,-9.4),('cables_hang_b',-13.8,-4.7),('cables_hang_a',5.4,-9.4),('cables_hang_b',9.2,25.4),('cables_hang_b',2.2,37.6),('cables_hang_a',-1.8,37.4),('fluo_hang',4.4,34.9),('fluo_hang',-13.9,.4)): hang(n,x,z,sc=.8 if x<-12 else 1.)
for x,z,yw,s in((-4.6,28.9,1.45,1.),(-5.3,-16.2,.35,1.),(4.8,-14.1,1.4,1.),(-13.2,-6.6,.05,.55)): P('tape_a',x,z,yw,y=.62,col=False,sc=s,align=False)
# ══ GENERAL LITTER ═══════════════════════════════════════════════════════════
w.story='scatter'
CH=['chips_a','chips_b','chips_c']; TI=['tile_scatter_a','tile_scatter_b','tile_scatter_c']; PA=['papers_a','papers_b','papers_c','papers_c','leaflets_a']
for side in(-1,1):
    wx=7.5*side
    for z in np.arange(-36.5,37,1.75):
        z+=r.uniform(-.5,.5); dcol=abs(z+28)
        if r.random()<.72: P(r.choice(CH),wx-side*r.uniform(.5,1.1),z,sc=r.uniform(.8,1.25),force=False,tol=.05)
        if r.random()<.42+(.3 if dcol<9 else 0): P(r.choice(TI),wx-side*r.uniform(.5,1.2),z+.5,sc=1.,force=False,tol=.05)
        if r.random()<.3: P(r.choice(CH),wx-side*r.uniform(1.8,3.4),z,sc=r.uniform(.7,1.1),force=False,tol=.05)
        if r.random()<.42: P(r.choice(PA),wx-side*r.choice([r.uniform(.7,1.4),r.uniform(1.2,3.)]),z+.9,sc=1.,force=False,tol=.05)
        if r.random()<.14: P('tickets_a',wx-side*r.uniform(1.,3.),z,force=False,tol=.05)
    S(SMALL,48,(min(wx,wx-side*3.8),max(wx,wx-side*3.8),-36,37),edge=('x',wx-side*.12,.75),tol=.05)
    S(SHOES+['handbag','umbrella','clothes_heap','jacket_heap','backpack_tan','suitcase_brown','suitcase_green','briefcase'],12,(min(wx-side*.8,wx-side*3.4),max(wx-side*.8,wx-side*3.4),-20,36),tol=.05)
for z in np.arange(-14.6,13,1.9):
    for x,n in((-15.0,CH),(-13.0,TI),(-14.2,PA)):
        if r.random()<.62: P(r.choice(n),x+r.uniform(-.2,.2),z+r.uniform(-.6,.6),sc=.8,force=False,tol=.05)
S(SMALL,20,(-15.3,-14.2,-15,13),edge=('x',-15.4,.3)); S(SMALL,20,(-13.6,-12.6,-15,13),edge=('x',-12.6,.3)); S(SMALL,10,(-12,-8,11,13.3)); S(SMALL,10,(-12,-8,-15.1,-13)); 
for x,z in((-9.2,11.9),(-11.6,11.6),(-9.4,-14.1),(-11.4,-13.6)): P(r.choice(CH),x,z,sc=.9); P(r.choice(PA),x+.7,z+.4,sc=.9)
# trench: things thrown or fallen off the edges; floats north of z=-2
w.story='trench'
TR=SMALL+['tyre','plank_a','plank_c','crate_milk','jug_plastic','jerrycan_plastic','cardboard_box','trashbag','cable_coil','suitcase_brown','shoe_dress','sandbag_b','concrete_chunk_c','concrete_chunk_d','bottle_water','bottle_water','wheel_rim']
S(TR,44,(-3.2,3.2,-1.5,39),yf=0,tol=.2); S(TR,8,(-3.2,3.2,39,40),yf=0,tol=.2)
for z in np.arange(-1.5,38,2.6):
    for x in(-2.9,2.9,0):
        if r.random()<.5: P(r.choice(CH+PA[:3]),x,z+r.uniform(-1,1),yf=0,sc=.75,force=False,tol=.12)
for i in range(36):
    z=r.uniform(-39,-2.6); x=r.uniform(-3.1,3.1)
    if -34.5<z<-21.5: continue
    if (w.ray(x,.2,z)[0] or Vector((0,-9,0))).y>-1.0: continue
    n=r.choice(['bottle_water','bottle_water','jug_plastic','paper_ball','news_flat','papers_c','leaflets_a','football','plank_a','plank_c','soda_can','milk_carton','shoe_child','crate_red','wine_bottle_a']); P(n,x,z,rest='any' if n not in('papers_c','leaflets_a','news_flat') else None,y=WATER-(.0 if n in('papers_c','leaflets_a','news_flat') else .03 if n!='crate_red' else .12),col=False,align=False)
w.story='tunnels'
for z0,z1 in((44.5,60),(-60,-45)): S(TR+['barrel_blue','cardboard_box'],14,(-2.4,2.4,z0,z1),yf=0,tol=.3,avoid=True,col=False)
# collapsed-tile heaps under the big missing patches + emitters
for z in(-9.,-20.5,2.5,17.5,29.5): em('drip',[r.uniform(-3,3),4.6,z],1.)
em('steam',[7.1,.3,-11.2],.7); em('dust_motes',[1.7,1.2,11.5],1.); em('paper_drift',[-1,2.5,-20],.6); em('flies',[9.8,.9,22.6],.8); em('flies',[6.3,.4,29.],1.); em('sparks_broken',[-13.9,2.2,.6],.7)
# ══ lane check ════════════════════════════════════════════════════════════════
def span(c,ax,z):
    R=Rn.from_quat(c['rot']).as_matrix(); e=np.abs(R)@(np.array(c['size'])/2); p=c['pos']
    if p[1]+e[1]<.36 or p[1]-e[1]>1.6 or abs(p[2-ax]-z)>=e[2-ax]: return None
    return (p[ax]-e[ax],p[ax]+e[ax])
def gap(iv,x0,x1):
    cur=x0; best=0
    for a,b in sorted(iv): best=max(best,min(a,x1)-cur); cur=max(cur,b)
    return max(best,x1-cur)
LN=[('W',np.arange(-21,38,.25),-7.4,-3.4,0),('E',np.arange(-21,38,.25),3.4,7.4,0),('corridor',np.arange(-15,13.4,.25),-15.5,-12.5,0),('N link',np.arange(-15.5,-7.5,.25),-15.2,-12.8,1),('S link',np.arange(-15.5,-7.5,.25),10.6,13.4,1)]
def lanes(fix=False):
    bad=[]
    for tag,zs,x0,x1,ax in LN:
        for z in zs:
            while True:
                cs=[(c,q) for c in w.col for q in [span(c,ax,z)] if q and q[1]>x0 and q[0]<x1]; g=gap([q for _,q in cs],x0,x1)
                if g>=1.4: break
                if not fix or not cs: bad.append((tag,round(float(z),2),round(float(g),2))); break
                c=max(cs,key=lambda k:gap([q for d,q in cs if d is not k[0]],x0,x1)-(.0 if w.inst[k[0]['i']]['name'] in('scatter','luggage_trail') else .3))[0]; w.col.remove(c); DROP.add(c['i']); print('lane fix: removed',c['name'],c['pos'],'for',tag,round(float(z),2),round(float(g),2))
    return bad
DROP=set()
# floor kept free in front of the pickups (alcove desk / tool cart / west ammo crate)
def clear(x,z,rad,keep=()):
    for k,o in enumerate(w.inst):
        n=o['glb'].split('/')[-1][:-4]; P_=Prop.get(n)
        if n in keep or P_.meta.get('cls')=='scatter': continue
        p=P_.H*o['scale']@Rn.from_quat(o['rot']).as_matrix().T+np.array(o['pos']); h=np.ptp(p[:,1]); q=p[:,[0,2]]
        if h<.12 or p[:,1].min()>.5: continue
        lo,hi=q.min(0),q.max(0); d=np.hypot(max(lo[0]-x,0,x-hi[0]),max(lo[1]-z,0,z-hi[1]))
        if d<rad: DROP.add(k); w.col[:]=[c for c in w.col if c['i']!=k]; print('keep-clear: removed',n,o['pos'])
clear(10.45,21.6,.45,('desk_metal',)); clear(9.65,26.35,.4,('tool_cart','cot_camp','hospital_bed')); clear(-5.9,21.15,.5,('crate_wood_a',))
def reach():
    """flood fill on a 0.1 m grid with colliders grown by a 0.32 m body, alcove + east platform"""
    X=np.arange(3.6,10.7,.1); Z=np.arange(17,30,.1); gx,gz=np.meshgrid(X,Z,indexing='ij'); fr=(gx<7.2)|((gz>20.4)&(gz<26.75))
    for c in w.col:
        R=Rn.from_quat(c['rot']).as_matrix(); h=np.array(c['size'])/2; p=np.array(c['pos']); e=np.abs(R)@h
        if p[1]+e[1]<.36 or p[1]-e[1]>1.8: continue
        q=w.poly(np.array([[a*h[0],b*h[1],d*h[2]] for a in(-1,1) for b in(-1,1) for d in(-1,1)])@R.T+p); q=q if len(q)>2 else None
        if q is None: continue
        d=np.full(gx.shape,-1e9)
        for a,b in zip(q,np.roll(q,-1,0)): n=np.array([(b-a)[1],-(b-a)[0]]); n/=np.linalg.norm(n)+1e-9; d=np.maximum(d,(gx-a[0])*n[0]+(gz-a[1])*n[1])
        fr&=d>.32
    from scipy.ndimage import label
    L,_=label(fr); at=lambda x,z:L[int(round((x-3.6)/.1)),int(round((z-17)/.1))]; near=lambda x,z:set(L[(np.hypot(gx-x,gz-z)<1.0)&fr].tolist()); s=set(L[(gx<5)&fr].tolist()); return {k:bool(near(*g)&s) for k,g in dict(medkit=(10.55,20.62),rifle=(10.56,26.4)).items()}
lanes(True); bad=lanes(); print('lane<1.4m:',bad,'pickup reach',reach()); print('pickups',PK)
w.inst=[o for k,o in enumerate(w.inst) if k not in DROP]; [c.pop('i') for c in w.col]
for c in w.col: assert max(c['size'])<4.8,('oversized collider',c)
J=dict(instances=w.inst,collision=w.col,emitters=EM,lights=LI,decals=DE,pickups=PK,stories=ST)
def cl(o):
    if isinstance(o,dict): return {k:cl(v) for k,v in o.items()}
    if isinstance(o,(list,tuple)): return [cl(v) for v in o]
    return round(float(o),4) if isinstance(o,(float,np.floating)) else o
json.dump(cl(J),open(os.environ.get('LOUT',ROOT+'/work/props/layout_wip.json'),'w')); mt=lambda n:Prop.get(n).meta['tris']
from collections import Counter
cn=Counter(i['glb'].split('/')[-1][:-4] for i in w.inst); print('instances',len(w.inst),'unique',len(cn),'tris',sum(mt(n)*k for n,k in cn.items()),'collision',len(w.col),'emitters',len(EM),'rejected',w.rej); print('missing',dict(w.missing)); print(cn.most_common(25))
