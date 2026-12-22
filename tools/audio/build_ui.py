from bank import *
import subprocess,tempfile
B=Bank('ui'); nn=lambda x:x/(np.abs(x).max()+1e-12); hz=lambda m:440*2**((m-69)/12)
MO=lambda i,a,b: load(i)[int(a*SR):int(b*SR)]; cut=lambda i,a,b: fade(MO(i,a,b),.001,.03); E=lambda i,n=6,win=.05,**k: best(events(i,**k),n,win)
hall=load(OUT+'/ir/hall.wav',mono=False)
def thud(f=80,t=.05,L=.25): n=int(L*SR);k=np.arange(n)/SR; return np.sin(2*np.pi*np.cumsum(f+f*1.5*np.exp(-k/.01))/SR)*np.exp(-k/t)*np.minimum(1,k/.0008)
def bell(f,part,L,seed=0): # struck enamel/brass: inharmonic partials with individual decays
    n=int(L*SR);t=np.arange(n)/SR;r=np.random.default_rng(seed); return sum(a*np.sin(2*np.pi*f*k*t+r.uniform(0,6))*np.exp(-t/d) for k,a,d in part)*np.minimum(1,t/.0006)
# ---- split-flap: one leaf = paper/plastic slap + frame resonance ----
card=[attack(x) for x in E(319154,10,th=-14,gap=.25,mx=.12)]
def leaf(k,p=1.): c=resamp(nn(card[k%len(card)]),1.25*p)[:int(.05*SR)]; n=int(.045*SR);t=np.arange(n)/SR; body=np.sin(2*np.pi*640*p*t)*np.exp(-t/.006)+.6*np.sin(2*np.pi*1720*p*t)*np.exp(-t/.004); return fade(mix((hp(c,250),0,0),(body,-6,0),(thud(150,.012,.05),-9,0)),.0002,.012)
B.add('flap',[leaf(k,1+.04*((k*5)%7-3)) for k in range(9)],win=.03,kbps=72)
def flutter(L,r0,r1,seed):
    r=np.random.default_rng(seed);o=np.zeros(int((L+.15)*SR));t=0;k=0
    while t<L: l=leaf(int(r.integers(9)),r.uniform(.9,1.1))*r.uniform(.55,1);i=int(t*SR);o[i:i+len(l)]+=l[:len(o)-i];t+=r.uniform(.85,1.15)/(r0+(r1-r0)*(t/L)**2);k+=1
    l=leaf(3,.8);o[int(L*SR):int(L*SR)+len(l)]+=1.3*l[:len(o)-int(L*SR)]; return o
B.add('flutter',[flutter(.75,34,13,s) for s in (1,2,3)]+[flutter(1.1,38,10,4)],win=.1)
B.add('hover',[hp(resamp(leaf(k,1.5),1.3),900)[:int(.025*SR)] for k in range(6)],win=.02,kbps=64)
B.add('click',[mix((leaf(k),0,0),(hp(cut(435845,.06,.12),700),-5,.003),(thud(130,.009,.05),-7,0)) for k in range(4)],win=.03)
hpn=[attack(x) for x in E(388946,6,th=-18,gap=.12,mx=.18)]; tk=attack(MO(23215,.004,.12)); st=[attack(x) for x in E(461888,6,th=-18,gap=.3,mx=.4)+E(448474,4,th=-14,gap=.1,mx=.3)+[cut(470710,.48,.95)]]
B.add('punch',[sat(nn(mix((nn(h),0,0),(nn(resamp(tk,r)),-3,.006),(thud(95,.02,.1),-6,0),(nn(hpn[(k+2)%len(hpn)]),-8,.055))),1.4) for k,(h,r) in enumerate(zip(hpn,(1,1.06,.94,1.1,.9)))],win=.05)
B.add('stamp',[sat(nn(mix((nn(s),0,0),(thud(70,.032,.2),-6,0),(nn(hp(s,1500)),-5,0),(lp(nn(s),500),0,.002))),1.7) for s in st[:7]],win=.06)
B.add('tick',[mix((leaf(k,1.35),-4,0),(nn(hp(cut(557509,0,.05) if k%2 else cut(557509,.225,.28),900)),0,0),(bell(2350,((1,.3,.03),(2.7,.2,.015)),.1),-10,0)) for k in range(4)],win=.03)
pr=[cut(345057,.1,1.0),cut(345057,2.2,3.2),cut(217181,.4,1.5),cut(217181,3.1,4.2)]; B.add('print',[lp(hp(x,180),9500) for x in pr],win=.2)
gt=attack(MO(219587,3,4.6)); mt=[attack(x) for x in E(181277,5,th=-10,gap=.7,mx=.8)]
B.add('wave_slam',[fade(sat(nn(mix((flutter(.42,40,30,20+k),-9,0),(nn(gt),-2,.45),(nn(mt[k]),-3,.45),(thud(44,.22,1.1),2,.45),(nn(st[k]),-2,.45),(conv(nn(resamp(mt[k+1],.6))[:int(.3*SR)],hall).mean(1)*.35,-3,.45))),1.5)[:int(2.6*SR)],.001,.6) for k in range(3)],win=.2,kbps=112)
# ---- kill confirm: dry "tac" of a punch + small enamel bell. Tuned to D6, engine re-pitches in scale with the combo ----
B1=((1,1,.16),(2.01,.45,.1),(2.76,.35,.07),(4.1,.2,.035),(5.43,.14,.022)); f=hz(86)
B.add('ding',[fade(mix((bell(f*(1+.0015*k),B1,.55,k),0,0),(nn(hp(hpn[k],1200)),-7,0),(thud(150,.012,.06),-12,0)),.0002,.1) for k in range(3)],win=.1)
B.add('ding_head',[fade(mix((bell(f,B1,.8,k),0,0),(bell(f*1.5,B1,.7,k+5),-3,.055),(bell(f*2,((1,1,.22),(2.76,.3,.05)),.7,k+9),-6,.11),(nn(hp(attack(cut(41348,.0,.35)),3500)),-15,.0),(nn(hp(hpn[k],1500)),-6,0)),.0002,.12) for k in range(3)],win=.1)
B.add('hit',[fade(mix((hp(nn(hpn[k]),1800)[:int(.03*SR)],0,0),(bell(1900,((1,1,.012),),.05),-9,0)),.0001,.008) for k in range(5)],win=.02,kbps=64)
B.add('combo_up',[fade(mix((bell(hz(74),((1,1,.3),(2,.5,.22),(3.01,.3,.12),(4.2,.15,.05)),.9,k),0,0),(leaf(k),-5,0),(nn(tk),-9,.0)),.0003,.2) for k in range(2)],win=.1)
t=np.arange(int(1.1*SR))/SR; dn=np.sin(2*np.pi*np.cumsum(294*2**(-t*1.6))/SR); dn=(dn+.4*np.sign(dn)*.5)*np.exp(-t/.28)
B.add('combo_break',[fade(mix((lp(dn,1400),-5,0),(varispeed(np.r_[flutter(.6,30,20,31),np.zeros(SR)],np.maximum(.15,1-t/1.1)),-2,0),(thud(58,.1,.5),-2,.02)),.001,.25)],win=.1)
B.add('score_tick',[mix((hp(leaf(k,1.7),1200),0,0),(bell(3400,((1,1,.012),),.05),-8,0)) for k in range(4)],win=.02,kbps=64)
for tier,(ms,L) in enumerate((((74,81),.9),((74,77,81),1.2),((74,77,81,86,89),1.7)),1):
    B.add(f'reward_{tier}',[fade(mix(*[(bell(hz(m)*(1+.002*k),B1,.9,m+k),-3*(j<len(ms)-1),.07*j) for j,m in enumerate(ms)],*[(nn(hpn[(j+k)%len(hpn)]),-6,.07*j) for j in range(len(ms))],(thud(70,.08,.4),-4+2*tier,.07*(len(ms)-1)),(nn(st[k]),-7+tier,.07*(len(ms)-1))),.0003,.3) for k in range(2)],win=.15,kbps=96)
sh=sum(bell(hz(m),((1,1,.5),(2.76,.2,.1)),2.2,m)*(.6+.4*np.sin(2*np.pi*(5+m%5)*np.arange(int(2.2*SR))/SR)) for m in (81,86,88,93))
B.add('pu_spawn',[fade(mix((nn(sh),0,0),(nn(bp(noise(int(1.4*SR)),3000,9000)*np.hanning(int(1.4*SR))),-16,0)),.02,.8)],win=.3)
up=np.arange(int(.9*SR))/SR; ris=svfl=bp(noise(len(up)),300,8000)*(up/.9)**2.5
B.add('pu_take',[fade(mix((nn(ris)[int(.45*SR):],-8,0),(bell(hz(74),B1,1.2),-2,.42),(bell(hz(81),B1,1.2),-3,.49),(bell(hz(86),B1,1.4),0,.56),(thud(55,.16,.7),1,.42),(nn(st[1]),-4,.42)),.002,.4)],win=.2,kbps=96)
B.add('pu_ammo',[mix(*[(nn(cut(174057,.1,.5) if j%2 else cut(555754,.17,.42)),-2*j%3,.11*j) for j in range(4)],(nn(cut(855599,.42,.86)),0,.46))],win=.2)
B.add('pu_med',[fade(mix((nn(hp(bp(noise(int(.5*SR)),1500,9000)*np.exp(-np.arange(int(.5*SR))/SR/.13),800)),-8,.05),(nn(hpn[1]),-6,0),(bell(hz(69),((1,1,.6),(2,.3,.3)),1.6),-6,.1),(bell(hz(74),((1,1,.7),(2,.3,.3)),1.6),-5,.25)),.002,.5)],win=.3)
B.add('pu_end',[fade(mix(*[(bell(hz(m),B1,.6,m),0,.09*j) for j,m in enumerate((81,77,74))],(leaf(2,.7),-3,.2)),.0005,.2)],win=.15)
B.add('low_mag',[hp(bell(2900,((1,1,.03),(1.72,.6,.02),(2.9,.4,.012)),.14,k),900) for k in range(3)],win=.03,kbps=64)
B.add('glitch',[fade(np.concatenate([np.tile(np.round(x[i:i+m]*6)/6,r) for i,m,r in ((800,220,9),(3000,96,22),(5200,480,5))]),.001,.01) for x in (nn(MO(702908,1,1.5)),nn(MO(398274,1,1.5)),nn(MO(17601,20,20.5)))],win=.05,kbps=72)
# original 4-note station chime (A4 D5 F5 C#5: D-minor with an unresolved leading tone; deliberately unlike any operator's jingle), worn speaker
def horn(x,d=2.2): x=bp(x,330,3900,2); x=peak(peak(x,950,6,2),2100,5,2.5); x=sat(nn(x),d); return bp(x,300,4600,1)
def chime(det=0): return fade(mix(*[(bell(hz(m)*(1+det*j),((1,1,.55),(2,.32,.35),(3,.12,.2),(4.02,.05,.1)),1.5,m),0,.30*j) for j,m in enumerate((69,74,77,73))]),0,.6)
B.add('chime',[fade(horn(chime(),1.3),.001,.3),fade(varispeed(np.r_[horn(chime(-.004),1.6),np.zeros(SR)],1-.05*np.clip(np.sin(np.arange(int(2.7*SR))/SR*3.1),0,1)**3),.001,.3)],win=.4,kbps=80)
# ---------------- PA announcements ----------------
PA={'pa_wave':[("Thomas","Un train va entrer en gare. Éloignez-vous de la bordure du quai."),("Thomas","Votre attention. Affluence sur le quai."),("Jacques","Mesdames et messieurs. Ne montez pas."),("Thomas","Correspondance, suspendue. Correspondance, suspendue.")],
 'pa_special':[("Thomas","Attention. Affluence exceptionnelle, sur l'ensemble de la ligne zéro."),("Jacques","Attention. Un objet abandonné... respire encore.")],
 'pa_clear':[("Thomas","Prochain train, dans quelques instants."),("Thomas","Merci de votre patience."),("Jacques","Le trafic reprend. Le trafic reprend. Le trafic...")],
 'pa_idle':[("Thomas","La station Croix-Noire est fermée au public. Veuillez ne pas rester sur les quais."),("Jacques","Le dernier train est parti."),("Thomas","Ils entendent. Merci de garder le silence."),("Thomas","Assistance médicale demandée, quai est. Personne ne viendra.")],
 'pa_end':[("Thomas","Terminus. Tous les voyageurs sont invités à descendre."),("Jacques","Dernier arrêt. Dernier arrêt.")]}
def pa(voice,text,seed):
    r=np.random.default_rng(seed); p=f'{R}/work/audio/cache/pa_siwis_{seed}.wav'
    if not os.path.exists(p): # Piper + the open "siwis" voice (CC-BY 4.0); PIPER = python with piper-tts, SIWIS = fr_FR-siwis-medium.onnx
        subprocess.run([os.environ['PIPER'],'-m','piper','-m',os.environ['SIWIS'],'-f',p,'--length-scale','1.12' if voice=='Thomas' else '1.0','--sentence-silence','.45'],input=text,text=True,check=True)
    x=np.frombuffer(subprocess.run([FF,'-v','error','-i',p,'-f','f32le','-ac','1','-ar',str(SR),'-'],capture_output=True).stdout,np.float32).astype(float); x=resamp(nn(x),.95 if voice=='Thomas' else .78) # second announcer: the same voice, slowed until it is not quite right
    o=[];i=0 # glitches: stuck buffer repeats, dropouts, sagging motor speed
    while i<len(x):
        m=int(r.uniform(.25,.8)*SR); s=x[i:i+m]; q=r.random()
        if q<.16 and len(s)>6000: g=int(r.uniform(.045,.12)*SR); s=np.concatenate([np.tile(s[:g],int(r.integers(2,6))),s])
        elif q<.26: s=s*(r.random(len(s)//400+1)>.35).repeat(400)[:len(s)]
        elif q<.36: s=varispeed(s,1-.3*np.sin(np.linspace(0,np.pi,len(s)))**2)
        elif q<.42: s=np.round(s*9)/9
        o.append(s); i+=m
    y=np.concatenate(o); n=len(y); h=np.sin(2*np.pi*100*np.arange(n)/SR)*.035+.02*noise(n); y=horn(y+h,3.2); cr=np.zeros(n); cr[r.integers(0,n,int(n/SR*9))]=r.uniform(-.7,.7,int(n/SR*9)); y=y+bp(cr,600,5000)*1.6
    y=mix((y,0,0),(lp(y,2300),-7,.047),(lp(y,1700),-10,.112)); return fade(y,.01,.12)
s=0
for k,v in PA.items(): B.add(k,[pa(a,b,(s:=s+1)) for a,b in v],win=.4,kbps=64)
# ---------------- player body (close, inside the bodycam housing) ----------------
near=lambda x: peak(lp(hp(x,90),7500),350,3,.7)
B.add('breath_run',[near(loopify(MO(456037,9,22),.8))],loop=1,win=.4,kbps=72); B.add('breath_fear',[near(loopify(MO(554307,4,17),.8))],loop=1,win=.4,kbps=72)
B.add('player_hurt',[head(near(resamp(cut(i,a,b),.95))) for i,a,b in ((80438,0,.55),(80438,1.75,2.35),(80438,3.6,4.3),(404327,.6,1.2),(404327,1.5,2.2),(547209,0,.3),(643670,5.3,6.),(643670,11.6,12.3))],win=.1)
B.add('player_death',[head(near(cut(417539,.22,1.45))),head(near(resamp(cut(610998,18.9,20.9),.95)))],win=.2); B.add('gasp',[near(cut(316948,.29,.62)),near(resamp(cut(240867,1,2.4),1.1))],win=.1)
hb=lambda g:mix((thud(52,.055,.3),0,0),(lp(nn(attack(MO(273150,.28,.5) if g else MO(273150,1.48,1.75),-12)),260),-2,0),(thud(44,.05,.3),-4,.24),(lp(nn(attack(MO(273150,.5,.75) if g else MO(273150,1.75,2.),-12)),220),-6,.24))
B.add('heart',[fade(hb(g),.001,.05) for g in (0,1)],win=.2)
B.close()
