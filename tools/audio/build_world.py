from bank import *
B=Bank('world'); ST=lambda i,a,b: load(i,mono=False)[int(a*SR):int(b*SR)]
MO=lambda i,a,b: load(i)[int(a*SR):int(b*SR)]
nn=lambda x:x/np.abs(x).max(); cut=lambda i,a,b: fade(MO(i,a,b),.003,.05)
E=lambda i,n=6,**k: best(events(i,**k),n,.05)
hall=load(OUT+'/ir/hall.wav',mono=False); tun=load(OUT+'/ir/tunnel.wav',mono=False)
def wetm(x,ir,d=-3,w=0,L=None): y=conv(x,ir); y=y.mean(1) if y.ndim==2 else y; return mix((nn(x),d,0),(nn(y),w,0))[:L]
# --- loops (circular crossfade, seam-free) ---
def lo(key,x,xf=1.5,kbps=80,**k): B.add(key,[loopify(x,xf)],loop=1,win=.4,kbps=kbps,**k)
lo('rain_open',shelf(hp(ST(717571,20,50),110),6000,2,True),2,112); lo('rain_drip',hp(MO(614204,30,54),250),2,88)       # shaft: wide rain + splatter on rubble
lo('fire_big',mix((nn(hp(MO(17554,15,41),45)),0,0),(nn(hp(MO(181563,2,28),700)),-6,0)),2,88); lo('fire_small',hp(MO(563766,5,25),90),2)
lo('tone_hall',mix((nn(lp(ST(629864,5,37),420)),-4,0),(nn(hp(lp(ST(98690,10,42),2500),80)),-3,0)),3,80); lo('tone_tunnel',mix((nn(ST(454356,8,40)),0,0),(nn(lp(ST(852822,20,52),1500)),-8,0)),3,80)
n=30*SR; hum=sum(np.sin(2*np.pi*f*np.arange(n)/SR+p)*g for f,g,p in ((100,1,0),(200,.5,1),(300,.42,2),(400,.12,.4),(500,.2,3),(700,.1,1),(900,.05,2)))
def buzz(seed,b): # magnetic ballast: 100 Hz comb + arc hiss gated at 100 Hz + recorded fixture
    t=np.arange(12*SR)/SR; am=np.maximum(0,np.sin(2*np.pi*50*t))**6+np.maximum(0,-np.sin(2*np.pi*50*t))**6*.8; h=bp(noise(len(t)),2200,9000)*am*(1+.4*smooth_rand(len(t),6,seed)); s=sg.sawtooth(2*np.pi*100*t)*.12
    return mix((nn(hp(hum[:len(t)],90)),-6,0),(nn(hp(s,400)),-9,0),(nn(h),-10+b,0),(nn(hp(MO(537769,10+seed,22+seed),120)),-2,0))
lo('fluoro_a',buzz(1,0),.5,64); lo('fluoro_b',resamp(buzz(5,4),1.02),.5,64)
lo('train_hum',mix((nn(lp(hum[:24*SR],900)),-8,0),(nn(lp(MO(17601,48,72),700)),-4,0),(nn(bp(MO(537769,40,64),100,4000)),-10,0)),1.5,64)
lo('corridor_tone',mix((nn(lp(ST(852822,60,86),900)),-2,0),(nn(lp(ST(629864,20,46),200)),-6,0)),3,72); lo('wind_shaft',hp(ST(438861,4,34),140),3,80); lo('flies',hp(MO(46938,2,22),180),1.5,64)
lo('water_flow',hp(MO(136692,4,26),160),2,72)
lo('alarm_pulse',(lambda t:nn(lp(np.sin(2*np.pi*437*t)+.5*np.sin(2*np.pi*874*t+.3)+.3*np.sin(2*np.pi*1311*t),1600)*(((t%2.5)<.9)*np.minimum(1,(t%2.5)/.02)*np.minimum(1,np.maximum(0,.9-(t%2.5))/.05))+1e-4*noise(len(t))))(np.arange(int(20.5*SR))/SR),.5,48)
# --- one-shots ---
dr=[hp(cut(267221,0,.35),200),cut(166325,.2,.42),cut(842164,.39,.6),cut(842164,.19,.33)]+[hp(x,350) for x in E(12653,3,th=-20,gap=.3,mx=.35)]+[hp(x,500) for x in E(177958,5,th=-24,gap=.6,mx=.5)]
B.add('drip',[attack(x,-20) for x in dr],win=.05,kbps=64)
B.add('arc',[hp(sat(nn(x),1.5),140) for x in (cut(19487,.07,1.3),cut(398274,.3,.75),cut(398274,1.4,2.1),cut(396240,.12,.8),cut(396240,1.55,2.3),cut(210878,1,1.7),cut(393822,10.1,10.5),cut(393822,14.8,15.3))],win=.1)
B.add('starter',[hp(cut(i,a,b),200) for i,a,b in ((399365,0,.4),(399365,19.4,19.9),(268220,3.9,4.6),(268220,7.9,8.4),(53679,.0,.5) if os.path.exists(RAW+'/53679.ogg') else (125064,.2,.6))],win=.05)
tr=MO(17830,8,44); B.add('train_far',[fade(lp(wetm(lp(x,500),tun,0,-1,int(L*SR)),380),2.5,4) for x,L in ((tr,34),(MO(181928,0,30),28),(MO(181929,24,46),22))],win=.4,kbps=56,match=True)
mg=[cut(380403,a,b) for a,b in ((6.5,12.8),(16.5,22),(29,34.5))]+[cut(340145,a,b) for a,b in ((5.8,9.5),(15,19))]+[cut(585323,a,b) for a,b in ((8.6,12),(16.9,20))]+[cut(379803,0,2.1),cut(27553,0,8)]
B.add('groan',[fade(peak(lp(resamp(x,r),4500),240,4,.7),.02,.5) for x,r in zip(mg,(.8,.75,.7,.85,.8,.7,.75,.6,.55))],win=.4,kbps=64)
# distant people: real screams swallowed by the tunnel
sc=[(208893,1.15,2.2,.96),(208893,4.4,6.,.92),(319258,1.3,4.2,.95),(9432,.45,3.2,.93),(221544,.3,1.6,.95),(169810,.3,1.9,.92),(845162,.2,2.5,.93),(127005,20,25,.93)]
B.add('scream_far',[fade(shelf(lp(bp(wetm(resamp(cut(i,a,b),r),tun,-16,0),240,2400),1700),300,-3),.02,.6) for i,a,b,r in sc],win=.4,kbps=56)
rk=[cut(675741,a,b) for a,b in ((.1,1.4),(2.55,3.7),(4.4,5.6),(6.55,8))]+[cut(847898,a,a+1.) for a in (0.,1.2,2.4)]+[cut(555048,a,a+2.2) for a in (1,6,14)]
B.add('debris',[hp(fade(head(die(x,.55,.5),-20,.004),.002,.3),70) for x in rk],win=.1,kbps=72)
B.add('gate',[cut(31370,a,b) for a,b in ((.6,2.6),(3.3,5.4),(13.8,16.2))]+[cut(438439,a,b) for a,b in ((6.4,9.),(23.3,26))]+[cut(219587,3,5)],win=.2,kbps=72)
B.add('car_settle',[fade(lp(cut(i,a,b),3500),.02,.4) for i,a,b in ((31240,1,5),(625616,1,3.2),(625616,8.7,11.6),(492177,6.4,9.5))],win=.3,kbps=64)
# --- explosion: near = transient + layered real blasts + sub drop + debris; far = tunnel version ---
def boom(k):
    a,b,c=[nn(attack(load(i),-8)) for i in ((235968,156031,753843),(156031,753843,136765),(136765,235968,753843),(753843,136765,563010))[k]]
    t=np.arange(int(1.6*SR))/SR; s=np.sin(2*np.pi*np.cumsum(28+75*np.exp(-t/.09))/SR)*np.exp(-t/.42)*np.minimum(1,t/.006); f=np.zeros(int(.02*SR)); f[1:120]=np.exp(-np.arange(119)/18.)
    y=mix((f,4,0),(shelf(die(b[:int(3.5*SR)],.75,.05),2500,4,True),0,0),(a[:int(4*SR)]*np.exp(-np.arange(len(a[:int(4*SR)]))/SR/.8),-2,.003),(die(c[:int(3*SR)],.6),-3,.006),(s,-1,.002),(die(nn(cut(555048,2+4*k,5+4*k)),1.,.4),-13,.35),(nn(tiles_(k)),-15,.5))
    return fade(sat(nn(y),2.4),.0001,.8)
def tiles_(k): return hp(cut(554367,(0,1.55,3,4.5)[k],(1,2.5,4.3,5.4)[k]),400)
bm=[boom(k)[:int(4.2*SR)] for k in range(4)]; B.add('explosion',bm,win=.4,kbps=144)
B.add('explosion_far',[fade(lp(wetm(lp(b[:int(1.5*SR)],700),tun,-10,0),500),.002,.8)[:int(4*SR)] for b in bm[:2]],win=.4,kbps=72)
t=np.arange(int(7*SR))/SR; ring=sum(g*np.sin(2*np.pi*f*t+p)*(1+.15*np.sin(2*np.pi*r*t)) for f,g,r,p in ((5230,1,.7,0),(5251,.7,1.1,1),(7410,.4,.5,2),(3180,.22,.9,3)))+.12*bp(noise(len(t)),4500,6500)
B.add('ear_ring',[fade(ring*np.minimum(1,t/.05)*np.exp(-t/2.1),.01,.5)],win=.4,kbps=64)
B.close()
