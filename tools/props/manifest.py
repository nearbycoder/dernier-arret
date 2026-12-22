from lib import *
def ph(name,id,**k): return dict(name=name,src='ph:'+id,**k)
def ob(name,id,**k): return dict(name=name,src='ob:'+id,**k)
def split(names,merge=.01,sort=None,mn=8):
    """split loose clusters; None names are dropped"""
    def f(o):
        ps=loose_parts(o,mn,merge)
        if sort: ps.sort(key=lambda p:tuple(float(V(p).mean(0)[i]*s) for i,s in sort))
        return [(n,p) for n,p in zip(names,ps) if n]
    return f
def ell(fr=.94):
    """crop scan borders to an ellipse of the footprint"""
    def f(o):
        a=V(o); c=(a.min(0)+a.max(0))/2; e=np.ptp(a,axis=0)/2*fr
        ang=lambda p:np.arctan2(p[:,1]-c[1],p[:,0]-c[0])
        crop(o,lambda p:((p[:,0]-c[0])/e[0])**2+((p[:,1]-c[1])/e[1])**2<(1+.07*np.sin(ang(p)*5+1)+.05*np.sin(ang(p)*11))**2)
    return f
def crop_low(frac=.02,relative=True):
    """drop floor plane: faces lower than frac*height above the min"""
    def f(o):
        a=V(o); lo=np.percentile(a[:,2],1); h=a[:,2].max()-lo; crop(o,lambda p:p[:,2]>lo+frac*h)
    return f
def seq(*fs):
    def f(o):
        for g in fs: o=g(o) or o
        return o
    return f
W,M,C,F,K,PL,CL,D,G='wood metal concrete flesh tile plastic cloth dirt glass'.split()
SCAN=dict(scan=True,dust=.15,grime=.12,sat=.7,val=.85,smooth=180,delight=.25,cls='large',pct=1.5,ao_col=.25,ext=.02,keepuv=False)
P=[
 # ── hero rubble scans
 ob('rubble_interior','26a39af9',**{**SCAN,'surface':C,'l':4.6,'tris':22000,'size':2048,'fix':ell(.92),'skirt':.35,'skirtd':.03}),
 ob('rubble_quarry','9593c93b',**{**SCAN,'surface':C,'l':3.8,'tris':22000,'size':2048,'fix':ell(.95),'skirt':.3}),
 ob('rubble_concrete','3f161258',**{**SCAN,'surface':C,'l':3.4,'tris':16000,'size':2048,'skirt':.25,'sat':.45,'val':.8}),
 ob('rubble_demo','f08a1777',**{**SCAN,'surface':C,'l':3.0,'tris':16000,'size':2048,'skirt':.3}),
 ob('rubble_slabs','be4004fb',**{**SCAN,'surface':C,'l':3.0,'tris':14000,'size':2048,'fix':ell(.86),'skirt':.35,'sat':.5,'val':.7}),
 ob('rubble_fine','194bec24',**{**SCAN,'surface':C,'l':2.0,'tris':9000,'size':1024,'skirt':.2,'sat':.4,'val':.75}),
 ob('rubble_roof','c7544d91',**{**SCAN,'surface':C,'l':2.8,'tris':10000,'size':1024,'skirt':.35,'sat':.6}),
 ob('bricks_heap','f76f6ec4',**{**SCAN,'surface':C,'l':2.2,'tris':13000,'size':2048,'skirt':.15}),
 ob('bricks_burst','c8999bf0',**{**SCAN,'surface':C,'l':1.1,'tris':5500,'size':1024,'skirt':.06}),
 ob('debris_flat','659a7206',**{**SCAN,'surface':D,'l':3.0,'tris':9000,'size':1024,'skirt':.35,'skirtd':.02,'fix':ell(.94)}),
 ob('wood_waste','4623014e',**{**SCAN,'surface':W,'l':3.2,'tris':20000,'size':2048,'skirt':.12}),
 ob('steel_scrap','c04d941a',**{**SCAN,'surface':M,'l':2.6,'tris':20000,'size':2048,'skirt':.12}),
 ob('tiles_pile','7e0e4288',**{**SCAN,'surface':K,'l':1.7,'tris':12000,'size':1024,'skirt':.12,'sat':.5}),
 ob('homeless_shelter','c80b6d7e',**{**SCAN,'surface':CL,'l':2.7,'tris':16000,'size':2048,'fix':ell(.88),'skirt':.2}),
 ob('campfire_ash','9ef5ef02',**{**SCAN,'surface':D,'l':1.15,'tris':6000,'size':1024,'fix':ell(.9),'skirt':.2,'val':.7}),
 ob('burnt_engine','48c71eba',**{**SCAN,'surface':M,'l':.95,'tris':12000,'size':1024,'fix':crop_low(.09)}),
 ob('concrete_chunk','0d654a6e',**{**SCAN,'surface':C,'size':1024,'tris':2200,'cls':'med','pct':0},fix=None,split=split(['concrete_chunk_a','concrete_chunk_b','concrete_chunk_c','concrete_chunk_d'],.0,mn=500),per={'concrete_chunk_a':{'l':.62},'concrete_chunk_b':{'l':.48},'concrete_chunk_c':{'l':.42},'concrete_chunk_d':{'l':.3}}),
 ob('brick','dbb2dc5a',l=.215,tris=400,size=512,surface=C,keepuv=True,cls='small'),
 ob('rusty_sheet','b913dca5',**{**SCAN,'surface':M,'l':1.9,'tris':1200,'pct':0,'double':True}),
 ph('stone_a','rock_07',l=.24,tris=500,size=512,surface=C,sat=.15,val=1.1,cls='small'),
 ph('stone_b','rock_09',l=.14,tris=300,size=512,surface=C,sat=.15,val=1.1,cls='small'),
 # ── containers, industrial
 ph('barrel_red','Barrel_01',tris=1800,surface=M), ph('barrel_plastic','Barrel_02',tris=1600,surface=PL), ph('barrel_blue','barrel_03',tris=1500,surface=M,grime=.6),
 ph('trashbag','trashbag',tris=3000,surface=PL,dust=.3,cls='med'),
 ph('cardboard_box','cardboard_box_01',tris=1400,surface=W,grime=.5),
 ob('carton_long','7ec06f3b',l=.7,tris=500,size=512,surface=W,sat=.7,grime=.55,keepuv=False),
 ob('cardboard_heap','72a4804f',l=2.3,tris=3300,surface=W,sat=.75,grime=.5,keepuv=True,double=True,exc='Object_3',cls='large'),
 ph('crate_wood_a','wooden_crate_01',tris=2200,surface=W), ph('crate_wood_b','wooden_crate_02',tris=2000,surface=W),
 ph('crate_milk','plastic_crate_01',tris=4000,surface=PL,size=512), ph('crate_yellow','plastic_crate_02',tris=3000,surface=PL,size=512), ph('crate_red','plastic_crate_03',tris=4500,surface=PL,size=512),
 ph('bin_plastic','industrial_pastic_container',tris=2500,surface=PL,size=512),
 ph('jerrycan_red','metal_jerrycan',tris=2200,surface=M), ob('jerrycan_rust','675aa59e',l=.47,tris=2200,size=1024,surface=M,sat=.8,smooth=70), ph('jerrycan_plastic','plastic_jerrycan',tris=1800,size=512,surface=PL), ph('jug_plastic','plastic_bottle_gallon',tris=1200,size=512,surface=PL),
 ph('trash_can','metal_trash_can',inc='rust',tris=3500,surface=M),
 ob('bucket_zinc','ae38b190',l=.36,tris=1800,size=1024,surface=M,smooth=70,double=True),
 ph('concrete_barrier','concrete_road_barrier_02',tris=2500,surface=C,cls='large'), ph('concrete_barrier_bw','concrete_road_barrier',tris=3000,surface=C,cls='large'),
 ob('barrier_vauban','cecaa44a',l=2.0,tris=2748,surface=M,keepuv=True,cls='large'),
 ph('wet_floor_sign','WetFloorSign_01',tris=300,size=512,surface=PL),
 ph('generator','portable_generator',tris=8000,surface=M,cls='large'), ph('hand_truck','hand_truck',tris=4500,surface=M), ph('tool_cart','tool_cart',tris=6000,surface=M,cls='large'), ph('storage_cart','industrial_storage_cart',tris=6000,surface=M,cls='large'),
 ph('toolbox','metal_toolbox',tris=3000,size=512,surface=M), ph('power_box','power_box_01',tris=3500,surface=M), ph('utility_box','utility_box_01',tris=2500,surface=M,cls='large'),
 ph('tyre','old_tyre',tris=1800,surface=PL,rot=(90,0,0)), ph('wheel_rim','rusted_wheel_rim_01',tris=2200,size=512,surface=M,rot=(90,0,0)),
 ph('ladder_alu','ladder_sectioned_01',tris=4000,surface=M,size=512), ph('ladder_wood','wooden_ladder',tris=2500,surface=W),
 ph('searchlight','portable_searchlight',tris=3000,size=512,surface=M), ph('torch_6v','pastic_torch_6v',tris=1500,size=512,surface=PL),
 ph('security_camera','security_camera_01',tris=2200,size=512,surface=M), ph('caged_light','caged_hanging_light',tris=5000,surface=M),
 ph('fire_alarm','fire_alarm',tris=900,size=512,surface=PL), ph('pipes_valve','modular_industrial_pipes_01',inc='pipe0[5678]',tris=5000,surface=M),
 ph('crowbar','crowbar_01',tris=700,size=512,surface=M,rot=(90,0,0)), ph('spade','rusted_spade_01',tris=1500,size=512,surface=W,rot=(90,0,0)), ph('sledgehammer','sledgehammer_01',tris=900,size=512,surface=M,rot=(90,0,0)), ph('broom','plastic_broom',tris=2500,size=512,surface=PL,rot=(82,0,0)),
 ph('cement_bag','cement_bag',tris=844,surface=CL,grime=.6,sat=.5), ph('megaphone','Megaphone_01',tris=3500,size=512,surface=PL),
 ob('burnt_engine2','48c71eba',l=.8,tris=9000,skip=True),
 # ── furniture
 ph('chair_school','SchoolChair_01',tris=2600,surface=PL,size=512,double=True), ph('chair_monobloc','plastic_monobloc_chair_01',tris=2600,surface=PL,size=512,grime=.7,double=True), ph('stool_folding','folding_wooden_stool',tris=2200,size=512,surface=W), ph('chair_wood','painted_wooden_chair_01',tris=724,size=512,surface=W,grime=.8),
 ph('desk_metal','metal_office_desk',tris=3500,surface=M,cls='large'), ph('shelves_steel','steel_frame_shelves_01',tris=2500,z=1.98,surface=M,cls='large'), ph('bed_frame','old_bed_frame',tris=9000,surface=M,cls='large'), ph('tv_old','Television_01',tris=1900,surface=PL),
 ob('mattress_flat','e914df64',l=1.9,tris=656,surface=CL,keepuv=True,sat=.8,cls='large'),
 ob('mattress_bent','f8bca903',**dict(surface=CL,tris=5000,size=1024,sat=.8,keepuv=True,cls='large',split=split(['mattress_bent'],.0,mn=100),l=1.75)),
 # ── evacuation / people
 ob('suitcase_brown','73505b69',l=.72,tris=1100,surface=W), ph('suitcase_green','vintage_suitcase',inc='_02_',tris=3500,surface=W,rot=(0,0,0)), ph('suitcase_stickers','vintage_suitcase',inc='_01_',tris=3500,surface=W),
 ob('suitcase_yellow','90f9619a',l=.55,tris=3000,surface=W,smooth=60), ob('suitcase_stack','998cccab',l=.68,tris=2626,surface=W),
 ob('briefcase','1c927d39',l=.46,tris=2000,size=512,surface=W),
 ob('handbag','0732e0df',l=.36,tris=2500,size=1024,surface=CL,smooth=70),
 ob('backpack_tan','d4b6b11d',l=.5,tris=3500,size=1024,surface=CL,smooth=80), ob('backpack_olive','bb89dfa7',l=.52,tris=4000,size=1024,surface=CL,keepuv=True),
 ob('pram','2d5a44bc',l=.98,tris=5830,surface=M,keepuv=True,double=True,sat=.75,grime=.5), ob('tricycle','faaf2b38',l=.72,tris=5000,size=1024,surface=M,sat=.75,grime=.6),
 ob('bicycle','08d23d38',l=1.75,tris=5000,surface=M,double=True,keepuv=False),
 ph('wheelchair','wheelchair_01',tris=9000,surface=M,cls='large'), ph('crutches','vintage_crutches_01',tris=2400,size=512,surface=W,rot=(86,0,0)),
 ob('shoe_loafer','29a5ed05',l=.29,tris=1500,size=512,surface=CL,smooth=90), ob('shoe_boot_red','2b65570e',l=.27,tris=1600,size=512,surface=CL,smooth=90), ob('shoe_child','0c5fe228',l=.17,tris=1300,size=512,surface=CL,smooth=90), ob('shoe_dress','0825f868',l=.29,tris=1500,size=512,surface=CL,smooth=90), ob('boots_old','c100d8b9',l=.34,tris=3000,size=512,surface=CL,smooth=90),
 ph('rubber_boots','rubber_boots',inc='dirt',tris=2600,size=512,surface=PL,smooth=90),
  ph('football','dirty_football',tris=1200,size=512,surface=PL,smooth=90), ob('umbrella','ca9bb8c8',l=.95,tris=2274,size=512,surface=CL,double=True,keepuv=True,rot=(118,0,0)),
 ob('accordion','59553fbb',l=.5,tris=5000,size=1024,surface=PL,smooth=60,fix=crop_low(.08)),
 ob('jean_jacket','4348be24',l=.75,tris=6000,surface=CL,double=True,rot=(90,0,0)),
 ob('clothes_folded','07de2b50',l=.52,tris=3500,size=1024,surface=CL,fix=seq(ell(.62),crop_low(.12)),smooth=90,skirt=.05,skirtd=.01),
 ph('pillow','throw_pillows_01',inc='pillow02',tris=1500,size=512,surface=CL,sat=.35,grime=.7),
 ob('sleeping_bag','b1b452fe',l=1.95,tris=610,size=1024,surface=CL,keepuv=True,sat=.8,grime=.5,smooth=80,cls='large'), ob('sleeping_bag_plaid','8098c046',l=1.9,tris=378,surface=CL,keepuv=True,smooth=80,cls='large'),
 
 ob('books','f92ca232',l=.85,tris=3036,surface=W,keepuv=True,grime=.5),
 # ── medical
 ob('stretcher','ec575b9c',inc=r'low_stre',l=1.95,tris=7000,surface=PL,cls='large'), ob('gurney_covered','a74239ec',l=1.95,tris=3600,surface=CL,keepuv=False,smooth=60,cls='large',double=True),
 ob('hospital_bed','3b2ccb0c',l=2.0,tris=8000,surface=M,cls='large',keepuv=False,double=True),
 ob('iv_stand','76521e2f',tris=900,size=512,surface=M,keepuv=True,double=True,split=split(['iv_stand_bag','iv_stand'],.02,sort=[(1,-1)]),z=1.85),
 ob('medkit','ff57f112',l=.38,tris=4200,size=1024,surface=M),
 ob('medical_supplies','eae9fc47',l=.62,tris=11000,size=1024,surface=PL,double=True), ob('bandage_roll','dd33fad8',l=.09,tris=500,size=512,surface=CL,keepuv=True),
 ob('riot_shield','8c86db4c',l=1.0,tris=968,size=512,surface=PL,double=True,rot=(-90,0,0)),
 ob('body_bag','48d33832',tris=2600,size=1024,surface=PL,cls='large',keepuv=False,smooth=80,double=True,split=split(['body_bag_a','body_bag_b',None,'body_bag_c'],.0,mn=60),l=2.05),
 ob('body_covered','1e6ae13f',l=2.05,tris=1501,surface=CL,keepuv=True,smooth=90,cls='large',double=True),
 ph('gas_mask','old_gas_mask',tris=3500,size=512,surface=PL,rot=(84,0,0)),
 # ── food, litter
 ob('baguette','ba8e9641',l=.42,tris=700,size=512,surface=D,smooth=120), ph('can_rusted','can_rusted',tris=700,size=512,surface=M),
 ph('can_beans','long_life_food',inc='beans',tris=500,size=512,surface=M,grime=.6), ph('can_tomato','long_life_food',inc='tomatoes',tris=500,size=512,surface=M,grime=.6), ph('milk_carton','long_life_food',inc='milk',tris=116,size=512,surface=W,grime=.6), ph('sardines','long_life_food',inc='sardines',tris=600,size=512,surface=M),
 ob('soda_can','1a5e3960',l=.122,tris=500,size=512,surface=M,keepuv=True,sat=.6), ob('beer_bottle','c3de7f8b',l=.25,tris=900,size=512,surface=G,mats={'.':dict(color=(.02,.05,.018),rough=.12,metal=0)},dust=.6,rmin=.08), ob('bottle_water','731efe26',l=.24,tris=1200,size=512,surface=PL,mats={'.':dict(color=(.42,.46,.47),rough=.18,metal=0)},dust=.35),
 ph('wine_bottle','wine_bottles_01',inc='bordeaux|burgundy',split=split(['wine_bottle_a','wine_bottle_b'],.0),tris=900,size=512,surface=G,mats={'glass':dict(color=(.015,.03,.012),rough=.1,metal=0)},dust=.6,rmin=.08),
 ob('street_litter','ac3cbefa',tris=700,size=512,surface=W,keepuv=True,double=True,scale=.0052,split=split([f'litter_{i:02d}' for i in range(20)],.0,mn=6)),
 ob('camp_stove','4737490c',l=.24,tris=3000,size=512,surface=M), ph('spray_cans','spray_paint_bottles',tris=1400,size=512,surface=M),
 ob('bones','925518d5',split=split(['bone_a','bone_b','bone_c','bone_d','bone_e'],.0,mn=100),tris=900,size=512,surface=C,rot=(90,0,0),keepuv=True,scale=.0065),
 ph('rat','street_rat',l=.38,tris=3000,size=512,surface=F,smooth=120),
 # ── vending etc
 ob('coffee_machine','eb605bea',z=1.75,tris=7600,size=1024,surface=M,keepuv=False,cls='large'), ob('vending_machine','fb0516c9',z=1.83,tris=714,surface=M,keepuv=True,size=1024,cls='large'), ph('payphone','korean_public_payphone_01',tris=5000,surface=M),
 ph('cash_register','CashRegister_01',tris=5000,surface=M),
 ob('burnt_car','701066df',split=split(['burnt_car_a','burnt_car_b'],.0,mn=150),l=4.2,tris=2000,size=1024,surface=M,keepuv=True,double=True,cls='large',grime=.5),
 ob('plank','1901d8f1',split=split([f'plank_{c}' for c in 'abcde'],.0,mn=100),tris=350,size=512,surface=W,rot=(90,0,0),keepuv=True),
 ob('pallet','dba5c009',split=split(['pallet',None],.0,mn=50),l=1.2,tris=400,size=1024,surface=W,sat=.4,val=.5,grime=.8,keepuv=True),
 ob('corrugated','ea06568a',split=split(['corrugated_a','corrugated_b',None],.0,mn=100),l=1.9,tris=1600,size=1024,surface=M,rot=(0,90,0),double=True,keepuv=True,sat=.6),
 ob('sandbags','8cda4370',split=split(['sandbags_curve','sandbags_wall_a','sandbags_wall_b','sandbag_a'],.05,mn=60),scale=.36,tris=3000,size=1024,surface=CL,keepuv=True,smooth=80,cls='large'),
 ob('sandbag_torn','752cf7c1',l=.6,tris=2700,size=512,surface=CL,smooth=90,double=True),
 # ── gameplay
 ob('gas_canister','18ca9f49',z=.62,tris=3500,size=1024,surface=M,sat=1,val=1,grime=.2,dust=.2), ph('gas_tank_small','small_lpg_tank',tris=3000,surface=M),
 ob('ammo_crate','320d9354',l=.85,tris=1709,size=1024,surface=W,keepuv=False), ph('ammo_can','ammo_box',tris=1500,size=512,surface=M),
 ob('candles_tall','92bb9f59',exc='Flame',tris=3000,size=512,surface=PL,dust=.1,val=.8,grime=.2,smooth=60), ob('rose','74520e87',l=.42,tris=2600,size=512,surface=D,smooth=120,double=True,rot=(84,0,0)),
]
P=[p for p in P if not p.get('skip')]
