from bank import *
B=Bank('foley')
E=lambda i,n=6,**k: best(events(i,**{kk:v for kk,v in k.items() if kk!='win'}),n,k.get('win',.05))
cut=lambda i,a,b: fade(load(i)[int(a*SR):int(b*SR)],.001,.03)
def tidy(x,h=120,g=0,f=3000): return peak(hp(x,h),f,g,.8) if g else hp(x,h)
def join(*p): return mix(*p)
# ---------- reload foley (each stage its own real event) ----------
cloth=[die(c,.16,.06) for c in E(658410,8,th=-20,gap=.2,mx=.5)]; rust=[die(cut(850705,a,a+.6),.2,.1) for a in (1.6,3,5.2,6.6,8,9.6)]
slides=E(393734,8,th=-24,gap=.35,mx=.55); slr=E(842731,8,th=-22,gap=.5,mx=.6); mags=E(456195,12,th=-24,gap=.3,mx=.6); g854=E(854460,8,th=-24,gap=.3,mx=.6)
B.add('rl_start',[mix((c,0,0),(r,-3,.03),(tidy(s[:int(.12*SR)],700),-14,.1)) for c,r,s in zip(cloth,rust,slides)],win=.1)
B.add('rl_pistol_magOut',[mix((tidy(m,200),0,0),(c[:int(.3*SR)],-12,.02)) for m,c in zip(mags[::2],cloth)][:5],win=.05)
B.add('rl_pistol_magIn',[mix((tidy(m,90,2,2500),0,0),(lp(m,400),3,0)) for m in g854[:3]+[cut(432139,.53,.86),cut(379977,.08,.42)]],win=.05)
B.add('rl_pistol_bolt',[tidy(m,150,2,3500) for m in slr[:5]],win=.05)
ar=[cut(377551,.12,.42),cut(377551,.75,1.2),cut(377551,2.05,2.6),cut(377551,2.72,3.15)]; ak=E(122690,10,th=-18,gap=.25,mx=.6)
rif=E(725403,14,th=-16,gap=.3,mx=.6)
B.add('rl_rifle_magOut',[mix((tidy(a,150),0,0),(tidy(b[:int(.25*SR)],200),-7,.05)) for a,b in zip((ar[0],ak[0],ak[2],rif[1]),(rif[2],rif[3],rif[5],rif[6]))],win=.05)
B.add('rl_rifle_magIn',[mix((tidy(cut(174057,.0,.6),70),0,0),(ar[1],-8,.02)),mix((tidy(cut(171209,1.18,1.55),60),0,0),(tidy(rif[7],300),-6,.01)),mix((tidy(cut(555754,.17,.42),80),0,0),(lp(cut(174057,.2,.5),500),-3,.0)),mix((ar[2],0,0),(lp(cut(171209,1.2,1.5),300),0,.05))],win=.05)
bar=cut(855599,.0,.86)
B.add('rl_rifle_bolt',[bar,mix((ar[3],0,.12),(ar[2][:int(.2*SR)],-4,0)),mix((resamp(bar,1.08),0,0),(tidy(rif[8],500),-9,.05)),mix((resamp(bar,.94),0,0),(ar[3],-5,.4))],win=.05)
B.add('rl_smg_magOut',[resamp(mix((tidy(a,250),0,0),(tidy(b,300),-5,.03)),1.12) for a,b in zip((ak[1],ar[0],rif[4],mags[1]),(mags[3],mags[5],mags[7],mags[2]))],win=.05)
B.add('rl_smg_magIn',[resamp(x,1.14) for x in (cut(174057,.12,.6),cut(555754,.17,.42),cut(171209,1.18,1.5),cut(35798,.4,.75))],win=.05)
B.add('rl_smg_bolt',[resamp(x,1.18) for x in (bar,ar[3],slr[5],slr[6])],win=.05)
sh=E(790979,5,th=-16,gap=.5,mx=.75)+[cut(500293,.0,.5),cut(500293,.55,.98)]+E(882671,3,th=-12,gap=.25,mx=.6)
B.add('rl_shotgun_shellIn',[tidy(x,110,2,2200) for x in sh[:7]],win=.05)
pump=E(755495,7,th=-22,gap=.4,mx=.8)+[cut(449614,0,.48)]
B.add('rl_shotgun_pump',[tidy(x,70,1.5,1800) for x in pump[:6]],win=.05)
B.add('rl_end',[mix((c[:int(.35*SR)],0,0),(tidy(s[:int(.1*SR)],600),-10,.08)) for c,s in zip(cloth[::-1],slides[::-1])][:5])
dry=E(486226,8,th=-20,gap=.5,mx=.18)+[cut(467183,0,.2),cut(842748,0,.12)]
B.add('dry',[tidy(x,200) for x in dry[:6]],win=.03); B.add('dry_shotgun',[tidy(x,120) for x in E(790976,5,th=-24,gap=.5,mx=.3)],win=.03)
B.add('draw',[mix((c,0,0),(tidy(r,250),-5,.12),(tidy(s,500),-9,.2)) for c,r,s in zip(cloth,rif[8:14]+rif[:2],slides)][:6])
# ---------- casings ----------
br=E(494402,14,th=-26,gap=.35,mx=.9)+E(210102,4,th=-14,gap=.5,mx=.7)
brass=[hp(x,900) for x in br][:10]; shell=[hp(x,250) for x in E(147261,8,th=-14,gap=.4,mx=.8)+E(436070,3,th=-20,gap=.5,mx=.8)+E(742952,3,th=-20,gap=.4,mx=.6)][:8]
B.add('casing_hard',brass[:8],win=.05); B.add('casing_metal',[mix((resamp(b,1.05),0,0),(hp(m,500)[:int(.4*SR)],-9,.002)) for b,m in zip(brass,E(687242,6,th=-12,gap=.5,mx=.5))],win=.05)
wd=[cut(592675,.26,.5)]; B.add('casing_wood',[mix((lp(b[:int(.4*SR)],7000),-5,0),(resamp(wd[0],r),0,0)) for b,r in zip(brass[2:7],(.9,1,1.1,1.2,.95))],win=.05)
drop=[cut(267221,0,.3),cut(166325,.2,.4),cut(842164,.4,.62)]; plip=[mix((hp(resamp(d,r),300),0,0),(hp(b[:int(.05*SR)],2500),-14,0)) for d,r,b in ((drop[0],1.2,brass[0]),(drop[1],1.1,brass[1]),(drop[2],1.3,brass[2]),(drop[0],.9,brass[3]))]
B.add('casing_water',plip,win=.05); B.add('casing_soft',[lp(b[:int(.12*SR)],2600) for b in brass[:4]],win=.05); B.add('casing_shell',shell,win=.05)
# ---------- bullet impacts: supersonic smack + real debris ----------
def smack(br=6000,t=.004,L=.09): n=int(L*SR); y=lp(noise(n),br)*np.exp(-np.arange(n)/SR/t); y[:3]+=6; return y/np.abs(y).max()
def thud(f=140,t=.03,L=.18): n=int(L*SR);k=np.arange(n)/SR;t*=.62; y=np.sin(2*np.pi*(f*k+f*1.1*.012*(1-np.exp(-k/.012))))*np.exp(-k/t)*np.minimum(1,k/.001); z=bp(noise(n),f*.6,f*2.6)*np.exp(-k/t); return .6*y+.55*z/np.abs(z).max()  # half pitched, half noise: a hit, not a tom
rock=[attack(x) for x in E(847898,8,th=-14,gap=.3,mx=.7)]+[cut(539178,.17,1.05),cut(105287,.05,.9)]; tiles=[attack(x) for x in E(554367,6,th=-14,gap=.6,mx=1.)]+[attack(cut(583310,0,.5)),attack(cut(148036,.13,1.2)),attack(cut(383720,.95,1.7)),attack(cut(383720,11.,11.8))]
def imp(deb,k,br=7000,f=150,gs=0,gt=-4,gd=-3,h=90,tau=.16): 
    d=die(deb,tau); d=d/np.abs(d).max(); y=mix((smack(br,rng.uniform(.002,.005)),gs,0),(thud(f*rng.uniform(.85,1.15)),gt,0),(hp(d,h),gd,.0015)); return fade(sat(y/np.abs(y).max(),1.4),.0001,.06)
B.add('imp_concrete',[imp(d[:int(.7*SR)],k,6500,130,0,-3,-4) for k,d in enumerate(rock[:8])],win=.06)
B.add('imp_tile',[imp(d,k,12000,210,-2,-10,0,250,.26) for k,d in enumerate(tiles[:9])],win=.06)
met=[attack(x) for x in E(371353,6,th=-14,gap=.35,mx=.6)]+[attack(cut(330803,.08,.7)),attack(cut(455184,0,.3)),attack(cut(244983,0,.8)),attack(cut(525,0,.8))]+[attack(x) for x in E(181277,4,th=-10,gap=.7,mx=.8)]
B.add('imp_metal',[imp(resamp(d,rng.uniform(1.,1.35)),k,14000,260,-3,-14,0,160,.3) for k,d in enumerate(met[:10])],win=.06)
gl=[attack(cut(i,a,b)) for i,a,b in ((41348,0,.9),(440773,.42,1.4),(244238,.3,1.4),(68449,0,1.),(344272,.53,1.6),(233607,.14,.9),(212698,.49,1.2))]
B.add('imp_glass',[imp(d,k,14000,300,-4,-16,0,400,.3) for k,d in enumerate(gl)],win=.06)
wo=[attack(x) for x in (cut(98056,.07,.55),cut(96167,.24,.7),cut(96167,.93,1.3),cut(183453,.05,.6),cut(183453,1.0,1.5),cut(164472,.15,.45),cut(352207,.55,.95))]
B.add('imp_wood',[imp(d,k,5000,170,-4,-3,0,80) for k,d in enumerate(wo)],win=.06)
sp=[attack(x,-14) for x in (cut(416710,.36,1.2),cut(398032,.1,.8),cut(540886,.5,1.2),cut(583348,.1,.9),cut(468526,.3,.7))]
B.add('imp_water',[imp(d,k,4000,110,-9,-6,0,120) for k,d in enumerate(sp)],win=.08)
dirt=[attack(x) for x in E(556002,8,th=-16,gap=.3,mx=.35)]; B.add('imp_dirt',[imp(d,k,2600,95,-3,-5,-1,60) for k,d in enumerate(dirt[:6])],win=.06)
B.add('imp_plastic',[imp(lp(d,6000)[:int(.18*SR)],k,4500,240,-3,-6,-1,200) for k,d in enumerate(shell[:5])],win=.06); B.add('imp_cloth',[imp(c[:int(.2*SR)],k,1800,110,-6,0,-10,60) for k,c in enumerate(cloth[:4])],win=.06)
ric=[x for x in (cut(30932,0,.5),cut(30932,.53,.97),cut(30932,.98,1.6),cut(30932,1.62,2.35),cut(392975,0,.5),cut(78092,0,.6))]
B.add('ricochet',[hp(attack(resamp(r,p)),700) for r,p in zip(ric,(1,1.1,.92,1.05,1.2,.95))],win=.1)
# ---------- flesh ----------
stab=[attack(x) for x in E(259542,8,th=-18,gap=.5,mx=.3)]; punch=[attack(x) for x in E(208791,6,th=-18,gap=.5,mx=.35)+E(847838,4,th=-16,gap=.5,mx=.4)]; squ=[attack(x) for x in E(873150,10,th=-16,gap=.5,mx=.6)]; mel=[attack(x) for x in E(743650,8,th=-14,gap=.5,mx=.5)]+[attack(cut(461048,.04,.4))]
wet=[attack(x) for x in (cut(516189,.62,1.05),cut(516189,1.9,2.2),cut(521958,.68,1.1),cut(739188,1.0,1.35),cut(739188,1.8,2.1),cut(204038,1.1,1.6),cut(204038,2.3,2.8))]
nn=lambda x: x/np.abs(x).max()
B.add('imp_flesh',[fade(sat(nn(mix((smack(3200,.003),-6,0),(thud(115*rng.uniform(.85,1.2),.028),-6,0),(nn(p),0,.001),(nn(s),-5,.004),(nn(hp(w,500)),-7,.012))),1.6),.0001,.06) for p,s,w in zip((punch*2)[:9],(stab*2)[:9],(squ+wet)[:9])],win=.06)
bone=[attack(x) for x in E(189736,6,th=-16,gap=.3,mx=.5)+E(574752,6,th=-10,gap=.3,mx=.4)]+[attack(cut(21915,.18,.4)),attack(cut(488659,.02,.3))]
B.add('head_pop',[fade(sat(nn(mix((smack(9000,.0025),0,0),(nn(bone[k]),-1,.0005),(nn(mel[k%len(mel)]),0,.003),(nn(wet[k%len(wet)]),-3,.018),(thud(170,.035),-1,0),(nn(hp(squ[k%len(squ)],700)),-7,.09))),1.8),.0001,.1) for k in range(7)],win=.08)
carc=[cut(166488,a,a+.9) for a in (1.2,2.9,4.6,6.1,7.8,9.4)]; cab=[cut(607909,a,a+.8) for a in (.9,2.2,5.8,7.6,11.6,13.4)]
B.add('gore',[fade(sat(nn(mix((nn(w),0,0),(nn(c),-4,.02),(nn(s),-3,.05),(nn(cb),-8,.03),(thud(90,.05),-5,0))),1.4),.001,.15) for w,c,s,cb in zip(wet,carc,squ,cab)],win=.1)
B.add('dismember',[fade(sat(nn(mix((nn(bone[k+4]),0,0),(nn(carc[k]),-2,.01),(nn(wet[k]),-1,.06),(nn(mel[k]),-2,0),(nn(squ[k+3]),-5,.16))),1.5),.0002,.15) for k in range(6)],win=.1)
bf=[attack(x,-14) for x in E(388891,3,th=-20,gap=.4,mx=.6)+[cut(417994,.2,1.2),cut(261298,.55,1.0),cut(504617,.28,1.1),cut(160742,.24,.6),cut(181177,.95,1.9),cut(181177,6.7,7.5)]]
B.add('bodyfall',[fade(sat(nn(mix((nn(b),0,0),(thud(68*rng.uniform(.9,1.2),.09,.3),-4,.004),(nn(c),-14,.02))),1.4),.0005,.1) for b,c in zip(bf,cloth*2)],win=.1)
B.add('bodyfall_metal',[mix((nn(b),0,0),(nn(m),-5,.004),(thud(85,.09,.4),-4,0)) for b,m in zip(bf,[attack(x) for x in E(181277,6,th=-10,gap=.7,mx=1.)])][:5],win=.1)
B.add('bodyfall_water',[mix((nn(b),-4,0),(nn(cut(i,a,z)),0,.005)) for b,(i,a,z) in zip(bf,((583348,.05,2.),(398032,.05,1.3),(416710,.3,1.6),(583348,.6,2.4)))],win=.1)
B.add('gib_land',[fade(mix((nn(s),0,0),(nn(st[:int(.15*SR)]),-3,.0)),.0005,.05) for s,st in zip(squ,stab)][:6],win=.05)
# ---------- footsteps ----------
def steps(key,ev,n,h=70,g=0,win=.08): B.add(key,[tidy(attack(x,-20,.004),h,g) for x in best(ev,n,win)],win=win)
steps('step_concrete',events(816019,th=-17,gap=.2,mx=.32)+events(459964,th=-24,gap=.18,mx=.3),10)
steps('step_tile',events(170501,th=-24,gap=.2,mx=.3)+events(349865,th=-22,gap=.25,mx=.34),10,90)
steps('step_metal',events(696374,th=-26,gap=.4,mx=.55)+events(208101,th=-20,gap=.4,mx=.45,lo=11),9,60)
steps('step_wood',events(459970,th=-24,gap=.15,mx=.32),9); steps('step_dirt',events(556002,th=-24,gap=.25,mx=.38),10,80)
w=[]; 
for i,lo in ((329607,0),(861369,.8),(553238,1.5)): w+=events(i,th=-13,gap=.12,mx=.45,lo=lo)
steps('step_water',w,10,90); steps('step_glass',[mix((nn(a),0,0),(nn(hp(b[int(.1*SR):int(.4*SR)],1500)),-7,.02)) for a,b in zip(events(556002,th=-24,gap=.25,mx=.38),gl)],6,120)
grit=events(384082,th=-18,gap=.12,mx=.5); B.add('scuff',[hp(lp(resamp(x,.8),6000),120) for x in best(grit,8,.1)],win=.1)
B.add('land',[mix((nn(a),0,0),(nn(b),-1,.018),(thud(72,.05),-3,.002),(nn(c),-10,.02)) for a,b,c in zip(best(events(816019,th=-17,gap=.2,mx=.32),4),best(events(459964,th=-24,gap=.18,mx=.3),4),cloth)],win=.08)
B.add('rustle',[lp(c,7000) for c in rust+cloth[:4]],win=.15,kbps=64)
# ---------- melee / grenade / light ----------
B.add('swing',[resamp(cut(i,a,b),r) for i,a,b,r in ((12658,0,.4,1),(683101,.17,.42,1),(60004,0,.38,.9),(127197,0,.25,1),(461017,.45,.9,1.2))],win=.1)
B.add('melee_hit',[sat(nn(mix((nn(p),0,0),(nn(b),-7,.004),(thud(105,.05),-2,0),(nn(w),-9,.02))),1.6) for p,b,w in zip(punch[::-1],bone,wet)][:5],win=.06)
B.add('pin',[cut(93837,.44,.72),cut(93837,1.48,1.78)],win=.05); B.add('flashlight',[cut(557509,0,.12),cut(557509,.225,.35),cut(435845,.06,.2),cut(187335,.31,.45)],win=.03)
B.close()
