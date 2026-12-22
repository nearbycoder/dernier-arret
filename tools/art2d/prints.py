"""Printed matter: fictional adverts, films, health/evacuation/quarantine notices, missing-person flyers, décollage bays, litter."""
from sk import *; from graffiti import layout,marker,resamp,place,cr,Paint,edgefade_
CA=R+'/work/art2d/cache/'
OV,UN,MU,SC,CL,PL=skia.BlendMode.kOverlay,None,skia.BlendMode.kMultiply,skia.BlendMode.kScreen,skia.BlendMode.kClear,skia.BlendMode.kPlus
def path(*a): 
    p=skia.Path()
    for q in a:
        {'M':p.moveTo,'L':p.lineTo,'Q':p.quadTo,'C':p.cubicTo}[q[0]](*q[1:]) if q[0]!='Z' else p.close()
    return p
def dots(c,x,y,w,h,step,fn,colr,ang=.35):
    """decorative/photomechanical halftone: fn(x,y)->0..1 coverage"""
    ca,sa=np.cos(ang),np.sin(ang); L=int((w+h)/step)+2; P=c.P(colr)
    for i in range(-L,L):
        for j in range(-L,L):
            X=x+w/2+(i*ca-j*sa)*step; Y=y+h/2+(i*sa+j*ca)*step
            if x<X<x+w and y<Y<y+h:
                v=fn(X,Y)
                if v>.02: c.c.drawCircle(X,Y,step*.72*np.sqrt(v),P)
# ── adverts (units mm). every draw fn: (c,w,h)
def ambreline(c,w,h):
    c.rect(0,0,w,h,'f0dfb8'); cx,cy=w*.62,h*.60; R_=max(w,h)*.80
    for i,q in enumerate(('6b2c14','b34a1a','dd7420','eda52e','f3c95a','e98a24','c4511c','7c3216')): c.circ(cx,cy,R_*(1-.105*i),q)
    k=h/1200; 
    c.c.save(); c.c.translate(cx,cy+60*k); c.c.scale(k*1.05,k*1.05) # tulip glass
    g=path(('M',-120,-250),('C',-150,-20,-60,40,-14,60),('L',-14,270),('C',-20,300,-110,300,-120,318),('L',120,318),('C',110,300,20,300,14,270),('L',14,60),('C',60,40,150,-20,120,-250),('Z',)); c.c.drawPath(g,c.P('fff6df',.38)); c.c.drawPath(path(('M',-129,-130),('C',-128,-10,-52,34,0,46),('C',52,34,128,-10,129,-130),('Z',)),c.P('8a2f0c',.92)); c.c.drawPath(path(('M',-129,-130),('C',-60,-105,60,-155,129,-130),('L',127,-112),('C',60,-135,-60,-85,-127,-112),('Z',)),c.P('f7b64a')); c.c.drawPath(g,c.P('fff6df',stroke=5)); c.circ(118,-258,46,'f2b21e'); c.circ(118,-258,37,'fbe08a'); [c.line(118,-258,118+36*np.cos(a),-258+36*np.sin(a),'f2b21e',4) for a in np.arange(0,6.28,.785)]; c.rect(-92,-226,10,150,'ffffff',r=5,a=.55); c.c.restore()
    c.text('Ambreline',w*.06,h*.175,'caprasimo',h*.150 if w<h else h*.21,'5a2210',fit=w*.88); c.text("l’heure dorée",w*.075,h*.235 if w<h else h*.285,'shrikhand',h*.042,'b34a1a'); c.text('APÉRITIF AU VIN ET AUX ÉCORCES D’ORANGES',w*.94,h*.955,'josefinsans',h*.0185,'f6e6c4','r',wght=600,ls=1.2*k,fit=w*.8)
def blandor(c,w,h):
    k=h/1200; c.rect(0,0,w,h,'1a86c8'); cx,cy=w*.5,h*.56
    for i in range(28): a=i*np.pi/14; b=a+np.pi/28; L=max(w,h)*1.2; c.poly([(cx,cy),(cx+np.cos(a)*L,cy+np.sin(a)*L),(cx+np.cos(b)*L,cy+np.sin(b)*L)],'59b4e6')
    c.c.drawCircle(cx,cy,330*k,c.P(None,shader=c.rgrad(cx,cy,330*k,['ffffff','cfeaf8','59b4e6'],[0,.55,1])))
    c.c.save(); c.c.translate(cx,cy); c.c.scale(k*1.25,k*1.25); sh=path(('M',-70,-190),('Q',0,-150,70,-190),('L',150,-160),('L',235,-20),('L',165,25),('L',128,-30),('L',134,210),('L',-134,210),('L',-128,-30),('L',-165,25),('L',-235,-20),('L',-150,-160),('Z',)); c.c.drawPath(sh,c.P('0e4f80',.35,blur=14)); c.c.drawPath(sh,c.P('ffffff')); c.c.drawPath(sh,c.P('9fc8e0',stroke=4)); [c.line(0,-160+j*58,0,-159+j*58,'9fc8e0',11) for j in range(1,7)]; c.line(0,-150,0,208,'c9e2f0',3); c.poly([(-70,-190),(0,-152),(-34,-112)],'e6f3fa'); c.poly([(70,-190),(0,-152),(34,-112)],'e6f3fa'); c.c.restore()
    c.text('BLANDOR',w/2,h*.185,'bowlbyone',h*.155,'ffffff','c',fit=w*.90); c.text('BLANDOR',w/2+5*k,h*.185+7*k,'bowlbyone',h*.155,'d4212a','c',fit=w*.90); c.text('BLANDOR',w/2,h*.185,'bowlbyone',h*.155,'ffe23a','c',fit=w*.90)
    c.c.save(); sx,sy=(w*.80,h*.34) if w<h else (w*.84,h*.42); c.c.rotate(12,sx,sy); q=[(sx+np.cos(i*np.pi/16)*(118 if i%2 else 92)*k,sy+np.sin(i*np.pi/16)*(118 if i%2 else 92)*k) for i in range(32)]; c.poly(q,'d4212a'); c.text('NOUVEAU',sx,sy-4*k,'anton',38*k,'ffffff','c'); c.text('aux enzymes',sx,sy+30*k,'kaushanscript',25*k,'ffe23a','c'); c.c.restore()
    c.rect(0,h*.885,w,h*.115,'d4212a'); c.text('Plus blanc. Même à froid.',w/2,h*.958,'lilitaone',h*.058,'ffffff','c',fit=w*.9)
def rame(c,w,h):
    k=h/1200; c.c.drawRect(skia.Rect.MakeWH(w,h),c.P(None,shader=c.grad(0,0,0,h,['05080c','0b1a22','122a33','06090c']))); cx,cy=w*.5,h*.50
    for i in range(9): s=1.32**(-i); q=['0d1b22','0a151b'][i%2]; t=.10*i; c.c.drawOval(skia.Rect.MakeXYWH(cx-430*k*s*w/(800*k),cy-420*k*s,860*k*s*w/(800*k),900*k*s),c.P(['16303a','0c1a21'][i%2],stroke=34*k*s)); 
    for s,x in((1,-62),(1,62)):
        for r_,a in((260,.10),(150,.20),(80,.5),(34,1.)): c.c.drawCircle(cx+x*k,cy+20*k,r_*k,c.P(None,a=a,shader=c.rgrad(cx+x*k,cy+20*k,r_*k,['fff6cf',skia.ColorSetARGB(0,255,214,120)]),mode=SC))
    [c.poly([(cx+s*24*k,cy+110*k),(cx+s*30*k,cy+110*k),(cx+s*330*k,h),(cx+s*270*k,h)],'2f4c55',a=.8) for s in(-1,1)]
    fx,fy=cx+8*k,cy+250*k; c.c.drawOval(skia.Rect.MakeXYWH(fx-22*k,fy-196*k,44*k,54*k),c.P('030405')); c.c.drawPath(path(('M',fx-20*k,fy-140*k),('Q',fx-66*k,fy-130*k,fx-64*k,fy-20*k),('L',fx-54*k,fy+96*k),('L',fx-30*k,fy+96*k),('L',fx-26*k,fy+230*k),('L',fx-6*k,fy+230*k),('L',fx,fy+100*k),('L',fx+8*k,fy+230*k),('L',fx+30*k,fy+230*k),('L',fx+32*k,fy+96*k),('L',fx+56*k,fy+96*k),('L',fx+62*k,fy-20*k),('Q',fx+62*k,fy-130*k,fx+20*k,fy-140*k),('Z',)),c.P('030405'))
    c.text('LA DERNIÈRE',w*.5,h*.135,'anton',h*.110,'d3201c','c',fit=w*.86,ls=3*k); c.text('RAME',w*.5,h*.285,'anton',h*.170,'d3201c','c',fit=w*.86,ls=6*k); c.text('UN FILM DE MARC-ANTOINE VERDIÈRE',w/2,h*.325,'oswald',h*.020,'cfd8d6','c',ls=3*k,wght=500,fit=w*.8)
    c.text('« Personne ne descend. »',w/2,h*.815,'playfairdisplay-italic',h*.030,'e9e2cf','c',wght=500); c.para('HÉLÈNE ROCQUAIN   JEAN-LOUP TESSIER   IRÈNE VASSALO   avec la participation de RAOUL DEMEESTER\nscénario PAULE KERVADEC   musique original e de GEORGES ALMAR   image SACHA LUNDI   montage ODILE PRÉVERT'.replace('original e','originale'),w*.06,h*.856,w*.88,'leaguegothic',h*.0205,'9fb0ae',1.2,'c'); c.text('LE 11 MARS',w/2,h*.978,'anton',h*.030,'d3201c','c',ls=2*k)
def orages(c,w,h):
    k=h/1200; c.c.drawRect(skia.Rect.MakeWH(w,h),c.P(None,shader=c.grad(0,0,0,h*.62,['3b2a63','b0496b','f0905a','fbd58a']))); c.circ(w*.5,h*.50,150*k,'fff0b8'); c.rect(0,h*.55,w,h*.45,'274b63')
    for i in range(26): y=h*(.555+.0165*i); ww=(170-abs(i-6)*5)*k*(1+.02*i); r=np.random.default_rng(i); [c.rect(w*.5+r.normal(0,ww*.6),y,r.uniform(30,140)*k,4*k,'fbd58a',a=.75-i*.02,r=2*k) for _ in range(4)]
    c.c.drawPath(path(('M',0,h),('L',0,h*.83),('C',w*.3,h*.76,w*.6,h*.90,w,h*.80),('L',w,h),('Z',)),c.P('151a2e'))
    for x,s,f in((w*.40,1.,1),(w*.52,.93,-1)): y=h*.83; c.circ(x,y-262*k*s,27*k,'151a2e'); c.c.drawPath(path(('M',x-14*k,y-238*k*s),('Q',x-50*k,y-215*k*s,x-44*k,y-90*k*s),('L',x-(30 if f>0 else 64)*k,y+20*k),('L',x+(30 if f>0 else 64)*k,y+20*k),('L',x+44*k,y-90*k*s),('Q',x+50*k,y-215*k*s,x+14*k,y-238*k*s),('Z',)),c.P('151a2e'))
    c.line(w*.43,h*.83-120*k,w*.49,h*.83-108*k,'151a2e',15*k)
    c.text('L’été',w*.07,h*.13,'dmserifdisplay-regular',h*.12,'fff3d6'); c.text('des orages',w*.07,h*.235,'dmserifdisplay-regular',h*.12,'fff3d6',fit=w*.86); c.text('un film de Claire Aumont-Dey',w*.075,h*.278,'cormorantgaramond-italic',h*.030,'fff3d6',wght=600); c.text('SÉLECTION OFFICIELLE — FESTIVAL DE MORNAC 1979',w/2,h*.955,'josefinsans',h*.017,'f0905a','c',wght=600,ls=2*k,fit=w*.86)
def crow(c,x,y,k,q): c.c.save(); c.c.translate(x,y); c.c.scale(k,k); c.c.drawPath(path(('M',-300,40),('C',-250,-10,-200,-60,-130,-80),('C',-120,-150,-60,-180,-10,-160),('C',30,-150,60,-120,80,-90),('C',160,-60,220,20,330,150),('L',250,140),('L',300,230),('L',210,180),('L',220,270),('L',130,190),('C',60,220,-20,210,-60,150),('L',-80,260),('L',-120,262),('L',-84,140),('C',-140,90,-140,20,-150,-20),('C',-190,-10,-240,30,-300,40),('Z',)),c.P(q)); c.c.drawCircle(-78,-112,13,c.P('000000',mode=CL) if q=='CL' else c.P('f4e81e')); c.c.restore()
def corbeaux(c,w,h):
    k=h/1200; c.rect(0,0,w,h,'f0e41c'); dots(c,0,h*.22,w,h*.55,15*k,lambda x,y:np.clip(.75-np.hypot((x-w*.5)/w,(y-h*.5)/h*1.4)*1.55,0,.9),'e0327e',.26); crow(c,w*.5,h*.50,1.12*k*w/(800*k),'121212')
    for i,q in enumerate((-60,-20,24,70)): c.poly([(w*.5+q*k,h*.27),(w*.5+(q+34)*k,h*.33),(w*.5+(q+12)*k,h*.335),(w*.5+(q+40)*k,h*.40),(w*.5+(q-14)*k,h*.35),(w*.5+(q+6)*k,h*.343)],'121212')
    c.rect(0,0,w,h*.205,'121212'); c.text('LES CORBEAUX',w/2,h*.080,'dokdo',h*.092,'f0e41c','c',fit=w*.92); ww=c.text('ELECTRIQUES',w/2,h*.190,'dokdo',h*.092,'f0e41c','c',fit=w*.92); c.line(w/2-ww/2+26*k,h*.112,w/2-ww/2+58*k,h*.095,'f0e41c',9*k)
    with c.rot(-3,w/2,h*.84): c.rect(w*.05,h*.755,w*.90,h*.075,'121212'); c.text('+ NÉON BLAFARD + SŒUR MORPHINE'.replace('MORPHINE','AGONIE'),w/2,h*.812,'specialelite',h*.036,'f0e41c','c',fit=w*.84)
    c.text('VENDREDI 13 OCTOBRE — 21 H',w/2,h*.892,'anton',h*.044,'121212','c',fit=w*.86); c.text('LA FONDERIE — 9 quai du Chantier — 45 F',w/2,h*.932,'specialelite',h*.024,'121212','c',fit=w*.86); c.text('ne pas jeter sur la voie publique',w/2,h*.975,'specialelite',h*.013,'121212','c')
def jazz(c,w,h):
    k=h/1200; c.rect(0,0,w,h,'ece4d2'); u=w/6; sq=.905; P=['1d2a44','d8432e','e9a92c','2f7f7a','ece4d2']; r=np.random.default_rng(12)
    for i in range(6):
        for j in range(6):
            x,y=i*u,h*.24+j*u; q=r.integers(0,5)
            if j==5: r.integers(0,4),r.integers(0,5); continue
            a,b=P[r.integers(0,4)],P[r.integers(0,5)]; c.rect(x,y,u+.5,u+.5,b)
            if q==0: c.circ(x+u/2,y+u/2,u*.46,a)
            elif q==1: c.c.drawArc(skia.Rect.MakeXYWH(x-u,y-u if j%2 else y,2*u,2*u),0 if j%2 else -90,90,True,c.P(a))
            elif q==2: [c.rect(x+u*.08+s*u*.23,y+u*.06,u*.13,u*.88,a) for s in range(4)]
            elif q==3: c.circ(x+u/2,y+u/2,u*.40,a,stroke=u*.13); c.circ(x+u/2,y+u/2,u*.12,a)
            else: c.poly([(x,y),(x+u,y+u),(x,y+u)],a)
    c.text('Jazz',w*.05,h*.135,'archivoblack',h*.135,'1d2a44'); c.text('sous les voûtes',w*.055,h*.200,'archivoblack',h*.058,'d8432e',fit=w*.88); y=h*.24+5*u+h*.035
    c.text('6 – 22 mai 1983',w*.055,y+h*.018,'worksans',h*.036,'1d2a44',wght=700); c.para('Solène Abadie Quartet · Trio Mandragore · Big Band des Tanneries · Otto Klemm · Les Sœurs Falconetti',w*.055,y+h*.062,w*.88,'worksans',h*.024,'1d2a44',1.3,wght=500)
def morgane(c,w,h):
    k=h/1200; c.c.drawRect(skia.Rect.MakeWH(w,h),c.P(None,shader=c.grad(0,0,0,h*.6,['1f6f8f','6fc0bd','f6e3b0']))); sx=w*.30; c.circ(sx,h*.40,120*k,'f7c948')
    for i in range(14): a=i*np.pi/14+np.pi; c.poly([(sx+np.cos(a)*140*k,h*.40+np.sin(a)*140*k),(sx+np.cos(a+.10)*900*k,h*.40+np.sin(a+.10)*900*k),(sx+np.cos(a-.02)*900*k,h*.40+np.sin(a-.02)*900*k)],'fff3c4',a=.35)
    c.rect(0,h*.52,w,h*.5,'1b5b7a')
    for i in range(7): y=h*(.55+.05*i); p=skia.Path(); p.moveTo(-50*k,y); n=int(w/(110*k))+2; [p.rQuadTo(55*k,-30*k,110*k,0) for _ in range(n)]; p.lineTo(w,h); p.lineTo(0,h); p.close(); c.c.drawPath(p,c.P(['2a86a0','1b5b7a','3aa0a8','174d69','2a86a0','123e57','0e3147'][i]))
    c.c.drawPath(path(('M',w,h*.36),('L',w-150*k,h*.37),('L',w-210*k,h*.43),('L',w-300*k,h*.45),('L',w-330*k,h*.55),('L',w-400*k,h*.60),('L',w-370*k,h*.70),('L',w,h*.76),('Z',)),c.P('d98548')); c.c.drawPath(path(('M',w,h*.44),('L',w-110*k,h*.47),('L',w-170*k,h*.56),('L',w-260*k,h*.60),('L',w-250*k,h*.72),('L',w,h*.76),('Z',)),c.P('9c4a2c')); c.c.drawPath(path(('M',w,h*.36),('L',w-150*k,h*.37),('L',w-210*k,h*.43),('L',w-120*k,h*.405),('L',w,h*.40),('Z',)),c.P('4d7a3e'))
    lx=w-120*k; c.poly([(lx-24*k,h*.365),(lx+24*k,h*.365),(lx+16*k,h*.22),(lx-16*k,h*.22)],'fbf4e2'); [c.poly([(lx-(23-j*3)*k,h*(.345-.045*j)),(lx+(23-j*3)*k,h*(.345-.045*j)),(lx+(21-j*3)*k,h*(.322-.045*j)),(lx-(21-j*3)*k,h*(.322-.045*j))],'c8372a') for j in range(3)]; c.rect(lx-14*k,h*.196,28*k,h*.024,'22333f'); c.poly([(lx-18*k,h*.197),(lx+18*k,h*.197),(lx,h*.178)],'c8372a')
    c.poly([(w*.22,h*.60),(w*.22,h*.49),(w*.33,h*.60)],'fbf4e2'); c.poly([(w*.215,h*.60),(w*.215,h*.51),(w*.14,h*.60)],'f3d9a4'); c.poly([(w*.12,h*.607),(w*.35,h*.607),(w*.31,h*.628),(w*.16,h*.628)],'7c2a20')
    c.text('CAP MORGANE',w/2,h*.125 if w<h else h*.17,'limelight',h*.115,'fbf4e2','c',fit=w*.90,ls=3*k); c.text('SES FALAISES · SES BAINS · SON CASINO',w/2,h*.165 if w<h else h*.225,'josefinsans',h*.022,'fbf4e2','c',wght=600,ls=3*k,fit=w*.82); c.text('CHEMINS DE FER DU PONANT',w/2,h*.955,'limelight',h*.034,'f7c948','c',ls=2*k,fit=w*.85)
def vesta(c,w,h):
    k=h/1200; c.c.drawRect(skia.Rect.MakeWH(w,h),c.P(None,shader=c.grad(0,0,0,h,['0b0524','2a0b57','8a1a7a','12061f'],[0,.42,.62,.63]))); r=np.random.default_rng(3); [c.circ(r.random()*w,r.random()*h*.55,r.uniform(.8,3)*k,'ffffff',a=r.uniform(.3,1)) for _ in range(130)]
    hy=h*.63; cx=w/2
    for i in range(-22,23): c.line(cx+i*26*k,hy,cx+i*230*k,h,'ff3fb4',2.6*k)
    for i in range(16): y=hy+(h-hy)*(i/15)**2.2; c.line(0,y,w,y,'ff3fb4',2.6*k)
    R_=215*k; cy=h*.44; c.c.drawCircle(cx,cy,R_,c.P(None,shader=c.grad(0,cy-R_,0,cy+R_,['ffe36b','ff8a3c','ff2e88']))); [c.rect(cx-R_*1.1,cy+R_*(.12+.15*j),R_*2.2,(5+j*4)*k,'3c0f63') for j in range(6)]; c.c.save(); c.c.rotate(-16,cx,cy); c.c.drawOval(skia.Rect.MakeXYWH(cx-R_*1.6,cy-R_*.28,R_*3.2,R_*.56),c.P('6fe8ff',stroke=9*k)); c.c.restore()
    c.text('36 15',cx,h*.120,'michroma',h*.070,'6fe8ff','c',ls=4*k); c.text('VESTA',cx,h*.215,'michroma',h*.098,'ffffff','c',ls=6*k,fit=w*.86); c.text('VOTRE AVENIR PAR TÉLÉMATIQUE',cx,h*.80,'michroma',h*.0205,'ffffff','c',ls=1*k,fit=w*.86); c.text('Astres · Amour · Travail · Tarots',cx,h*.838,'kaushanscript',h*.036,'ffe36b','c'); c.text('24 H SUR 24 — 2,19 F LA MINUTE',cx,h*.955,'michroma',h*.0155,'6fe8ff','c',fit=w*.8)
def hibou(c,w,h):
    k=h/1200; c.rect(0,0,w,h,'b7261b'); c.circ(w/2,h*.47,330*k,'e8b93b'); c.circ(w/2,h*.47,305*k,'15131a'); cx,cy=w/2,h*.47
    c.c.drawPath(path(('M',cx-170*k,cy-190*k),('Q',cx,cy-120*k,cx+170*k,cy-190*k),('C',cx+230*k,cy,cx+190*k,cy+250*k,cx,cy+300*k),('C',cx-190*k,cy+250*k,cx-230*k,cy,cx-170*k,cy-190*k),('Z',)),c.P('a5733a'))
    for j in range(6):
        for i in range(-3,4): X=cx+(i+.5*(j%2))*46*k; Y=cy+(70+j*36)*k; (abs(X-cx)<(150-j*16)*k) and c.c.drawArc(skia.Rect.MakeXYWH(X-24*k,Y-24*k,48*k,48*k),0,180,True,c.P('e2c08a' if (i+j)%2 else '6e4420'))
    for s in(-1,1): c.circ(cx+s*82*k,cy-62*k,84*k,'f2e2bd'); c.circ(cx+s*82*k,cy-62*k,60*k,'f39c1d'); c.circ(cx+s*82*k,cy-62*k,34*k,'15131a'); c.circ(cx+s*92*k,cy-76*k,10*k,'ffffff')
    c.poly([(cx-24*k,cy-26*k),(cx+24*k,cy-26*k),(cx,cy+34*k)],'15131a'); fx=cx+215*k; c.line(fx,cy+260*k,fx-40*k,cy-60*k,'f2e2bd',18*k); fy=cy-110*k; c.c.drawPath(path(('M',fx-44*k,fy-80*k),('C',fx+20*k,fy-10*k,fx+6*k,fy+50*k,fx-40*k,fy+58*k),('C',fx-96*k,fy+50*k,fx-86*k,fy-6*k,fx-44*k,fy-80*k),('Z',)),c.P('f39c1d')); c.c.drawPath(path(('M',fx-44*k,fy-20*k),('C',fx-14*k,fy+16*k,fx-20*k,fy+44*k,fx-42*k,fy+48*k),('C',fx-68*k,fy+42*k,fx-64*k,fy+10*k,fx-44*k,fy-20*k),('Z',)),c.P('fff0a8'))
    c.text('LE HIBOU',w/2,h*.155,'gravitasone',h*.110,'f2e2bd','c',fit=w*.88); c.text('ALLUMETTES DE SÛRETÉ',w/2,h*.81,'limelight',h*.044,'f2e2bd','c',fit=w*.86); c.text('« Il veille quand vous dormez »',w/2,h*.862,'playfairdisplay-italic',h*.034,'e8b93b','c',wght=600,fit=w*.8); c.text('MANUFACTURE BONNEVAL & CIE — SAINT-AMBROIX-LE-VIEUX',w/2,h*.955,'josefinsans',h*.0155,'f2e2bd','c',wght=600,ls=1.5*k,fit=w*.86)
def boxe(c,w,h):
    k=h/1200; c.c.drawRect(skia.Rect.MakeWH(w,h),c.P(None,shader=c.grad(0,0,0,h,['e2542a','ea8a2a','f0c43c','4aa08a','2a5f8f']))); q='17130f'; y=h*.02
    for t,f,sz,col_ in(('SALLE MONTREVEL','alfaslabone',.052,q),('GALA DE','anton',.115,q),('BOXE','ultra',.215,q)): y+=h*sz*.80; c.text(t,w/2,y,f,h*sz,col_,'c',fit=w*.90,sx=1.); y+=h*.020
    c.rect(w*.05,y,w*.9,6*k,q); y+=h*.012; c.text('LUCIEN « LE DOCKER » FARGE',w/2,y+h*.052,'anton',h*.056,q,'c',fit=w*.9); c.text('CONTRE',w/2,y+h*.090,'playfairdisplay-italic',h*.030,q,'c',wght=700); c.text('KID MANZONI',w/2,y+h*.168,'alfaslabone',h*.082,q,'c',fit=w*.9); y+=h*.185; c.rect(w*.05,y,w*.9,6*k,q)
    for i,t in enumerate(('GARCIN · DUBREUIL','AZOULAY · PETITJEAN','LE BRETON · MOKRANI')): c.text(t,w/2,y+h*(.040+.036*i),'oswald',h*.033,q,'c',wght=700,ls=2*k)
    c.rect(0,h*.885,w,h*.115,q); c.text('SAMEDI 4 DÉC. 20 H 30',w/2,h*.945,'anton',h*.050,'f0c43c','c',fit=w*.88); c.text('Places de 8 à 40 francs — Location sur place',w/2,h*.978,'oswald',h*.020,'f0c43c','c',wght=500)
def miroir(c,w,h):
    k=h/1200; c.rect(0,0,w,h,'d9d3c4'); cx,cy=w/2,h*.46; c.c.drawOval(skia.Rect.MakeXYWH(cx-240*k,cy-330*k,480*k,660*k),c.P('1a1a1a')); c.c.drawOval(skia.Rect.MakeXYWH(cx-216*k,cy-306*k,432*k,612*k),c.P('b42318'))
    c.c.save(); c.c.clipPath(path(('M',cx-216*k,cy-60*k),('Q',cx,cy-260*k,cx+216*k,cy-60*k),('Q',cx,cy+140*k,cx-216*k,cy-60*k),('Z',)),True); c.rect(0,0,w,h,'efe9da'); c.circ(cx,cy-60*k,112*k,'1a1a1a'); c.circ(cx,cy-60*k,112*k,'b42318',stroke=8*k); [c.line(cx+np.cos(a)*50*k,cy-60*k+np.sin(a)*50*k,cx+np.cos(a)*106*k,cy-60*k+np.sin(a)*106*k,'efe9da',2.4*k,a=.6) for a in np.arange(0,6.28,.131)]; c.circ(cx+34*k,cy-96*k,20*k,'efe9da'); c.c.restore()
    r=np.random.default_rng(8); 
    for i in range(11): a=i*.571+.2; p=[(cx-40*k,cy+60*k)]; 
    [c.poly([(cx-40*k,cy+60*k),(cx-40*k+np.cos(a)*130*k,cy+60*k+np.sin(a)*130*k+10*k),(cx-40*k+np.cos(a+.08)*340*k,cy+60*k+np.sin(a+.08)*340*k)],'d9d3c4',close=False,stroke=2.6*k) for a in np.arange(.2,6.4,.63)]
    c.text('THÉÂTRE DES TROIS PONTS',w/2,h*.075,'josefinsans',h*.030,'1a1a1a','c',wght=600,ls=6*k,fit=w*.88); c.text('Le Miroir',w/2,h*.835,'playfairdisplay-italic',h*.105,'1a1a1a','c',wght=800,fit=w*.8); c.text('AVEUGLE',w/2,h*.905,'archivoblack',h*.070,'b42318','c',ls=10*k,fit=w*.8); c.text('d’Anselme Courvoisier — mise en scène Ludmilla Ferrand — du 9 janvier au 28 février',w/2,h*.955,'worksans',h*.0165,'1a1a1a','c',wght=500,fit=w*.88)
def cirque(c,w,h):
    k=h/1200; c.rect(0,0,w,h,'f1dfae'); cx=w/2; ay=h*.30
    for i in range(12): a=i/12; b=(i+1)/12; c.c.drawPath(path(('M',cx,ay),('Q',cx+(a-.5)*w*.4,h*.45,(a*1.2-.1)*w,h*.60),('L',(b*1.2-.1)*w,h*.60),('Q',cx+(b-.5)*w*.4,h*.45,cx,ay),('Z',)),c.P('c22a22' if i%2 else 'f8efd2'))
    for i in range(12): X=(i*1.2/12-.1)*w; c.c.drawArc(skia.Rect.MakeXYWH(X,h*.57,w*.1,h*.06),0,180,True,c.P('1f4d8a' if i%2 else 'e3a82a')); c.rect(X,h*.60,w*.1+1,h*.24,'c22a22' if i%2 else 'f8efd2')
    c.poly([(cx-90*k,h*.84),(cx,h*.62),(cx+90*k,h*.84)],'1a1420'); c.line(cx,ay,cx,ay-60*k,'1a1420',6*k); c.poly([(cx,ay-60*k),(cx+70*k,ay-42*k),(cx,ay-22*k)],'1f4d8a'); r=np.random.default_rng(5)
    for _ in range(26): X,Y,s=r.random()*w,h*(.21+.22*r.random()),r.uniform(8,24)*k; abs(X-cx)>140*k and c.poly([(X+np.cos(i*np.pi/5-1.57)*(s if i%2==0 else s*.4),Y+np.sin(i*np.pi/5-1.57)*(s if i%2==0 else s*.4)) for i in range(10)],'c22a22' if _%2 else '1f4d8a')
    c.text('CIRQUE',w/2,h*.090,'ultra',h*.070,'1f4d8a','c',ls=8*k,fit=w*.7); c.text('ZAVARDINE',w/2,h*.195,'chango',h*.120,'c22a22','c',fit=w*.92); c.rect(0,h*.84,w,h*.16,'1f4d8a'); c.text('ÉLÉPHANTS · TRAPÉZISTES · 14 CLOWNS',w/2,h*.892,'alfaslabone',h*.032,'f1dfae','c',fit=w*.9); c.text('Esplanade du Guet — jusqu’au 30 avril',w/2,h*.948,'lilitaone',h*.040,'e3a82a','c',fit=w*.86)
def meridienne(c,w,h):
    k=h/1200; c.rect(0,0,w,h,'efe8dc'); c.rect(0,0,w*.42,h,'d9b7ae'); cx,cy=w*.52,h*.56
    c.c.drawPath(path(('M',cx-60*k,cy+30*k),('C',cx-70*k,cy+130*k,cx-40*k,cy+190*k,cx-60*k,cy+260*k),('C',cx-160*k,cy+300*k,cx-250*k,cy+340*k,cx-300*k,h),('L',cx+280*k,h),('C',cx+240*k,cy+350*k,cx+170*k,cy+300*k,cx+70*k,cy+262*k),('C',cx+50*k,cy+190*k,cx+90*k,cy+140*k,cx+86*k,cy+20*k),('Z',)),c.P('241f26')); c.c.drawOval(skia.Rect.MakeXYWH(cx-92*k,cy-120*k,190*k,250*k),c.P('f4d9c4')); c.c.save(); c.c.rotate(-14,cx,cy-60*k); c.c.drawOval(skia.Rect.MakeXYWH(cx-330*k,cy-160*k,660*k,190*k),c.P('b5202a')); c.c.drawOval(skia.Rect.MakeXYWH(cx-150*k,cy-250*k,300*k,220*k),c.P('b5202a')); c.rect(cx-150*k,cy-140*k,300*k,34*k,'241f26'); c.c.restore(); c.c.drawPath(path(('M',cx-14*k,cy+84*k),('Q',cx+12*k,cy+72*k,cx+38*k,cy+84*k),('Q',cx+12*k,cy+106*k,cx-14*k,cy+84*k),('Z',)),c.P('b5202a')); c.circ(cx+104*k,cy+80*k,13*k,'efe8dc')
    c.text('Méridienne',w/2,h*.145,'abrilfatface',h*.125,'241f26','c',fit=w*.90); c.text('GRANDS MAGASINS',w/2,h*.180 if w<h else h*.20,'josefinsans',h*.022,'241f26','c',wght=600,ls=8*k,fit=w*.7); c.text('Le blanc.',w*.50,h*.915,'playfairdisplay-italic',h*.092,'f3ece0','c',wght=800,fit=w*.5); c.text('du 3 au 21 janvier',w*.50,h*.958,'worksans',h*.026,'f3ece0','c',wght=600)
def marquisette(c,w,h):
    k=h/1200; c.rect(0,0,w,h,'4a1d4f'); 
    for i in range(12): c.c.drawPath(path(('M',-50*k,h*(.38+.05*i)),('C',w*.3,h*(.24+.05*i),w*.6,h*(.56+.05*i),w+50*k,h*(.36+.05*i)),('L',w+50*k,h*1.2),('L',-50*k,h*1.2),('Z',)),c.P(mixhex('6a2b6e','3a1410',i/11)))
    c.c.save(); c.c.translate(w*.5,h*.60); c.c.rotate(-16); c.c.scale(k*1.2,k*1.2); c.rect(-232,-142,480,300,'1a0a08',r=14,blur=18,a=.6); c.rect(-240,-150,480,300,'5a2c18',r=12)
    for i in range(5):
        for j in range(3): X,Y=-228+i*92,-138+j*93; c.rect(X,Y,86,87,'6f3a20',r=6); c.poly([(X+10,Y+77),(X+10,Y+10),(X+76,Y+10),(X+66,Y+20),(X+20,Y+20),(X+20,Y+67)],'9a5a34'); c.poly([(X+76,Y+10),(X+76,Y+77),(X+10,Y+77),(X+20,Y+67),(X+66,Y+67),(X+66,Y+20)],'44200f'); c.text('M',X+43,Y+57,'abrilfatface',36,'4d2612','c')
    c.poly([(-250,-160),(-60,-160),(-85,-110),(-70,-60),(-95,-10),(-78,50),(-100,110),(-84,162),(-250,162)],'d9b24a'); c.poly([(-250,-160),(-100,-160),(-120,162),(-250,162)],'f1e6cf'); c.c.save(); c.c.rotate(-90,-172,0); c.text('MARQUISETTE',-172,14,'abrilfatface',42,'4a1d4f','c',fit=290); c.c.restore(); c.c.restore()
    c.text('Marquisette',w/2,h*.165,'abrilfatface',h*.13,'e9c766','c',fit=w*.90); c.text('le chocolat qui fait taire',w/2,h*.225,'parisienne',h*.056,'f1e6cf','c',fit=w*.8); c.text('CONFISERIE FONDÉE EN 1891',w/2,h*.955,'josefinsans',h*.019,'e9c766','c',ls=4*k,wght=600)
def mixhex(a,b,t): f=lambda h,i:int(h[i:i+2],16); return ''.join('%02x'%int(f(a,i)*(1-t)+f(b,i)*t) for i in(0,2,4))
def mains(c,w,h):
    k=h/1200; c.rect(0,0,w,h,'eef4f5'); c.rect(0,0,w,h*.225,'0a6fa8'); c.text('LAVEZ-VOUS',w*.06,h*.095,'archivoblack',h*.074,'ffffff',fit=w*.88); c.text('LES MAINS',w*.06,h*.185,'archivoblack',h*.074,'ffd23f',fit=w*.88); T=['Mouillez','Savonnez 30 s','Rincez','Séchez']
    for i in range(4):
        x,y=w*(.06+.455*(i%2)),h*(.265+.28*(i//2)); s=w*.425; c.rect(x,y,s,h*.255,'ffffff',r=16*k); c.rect(x,y,s,h*.255,'0a6fa8',r=16*k,stroke=5*k); c.circ(x+38*k,y+38*k,25*k,'0a6fa8'); c.text(str(i+1),x+38*k,y+50*k,'archivoblack',34*k,'ffffff','c'); X,Y=x+s*.55,y+h*.115
        for sgn in(-1,1): c.c.save(); c.c.translate(X+sgn*32*k,Y+16*k); c.c.scale(sgn*k,k); c.c.rotate(-18); c.rect(-30,-8,60,66,'f0b48a',r=16); [c.rect(-30+j*15.5,-62+abs(j-1.4)*9,13,66,'f0b48a',r=6.5) for j in range(4)]; c.c.save(); c.c.rotate(48,30,30); c.rect(24,-14,14,46,'f0b48a',r=7); c.c.restore(); c.c.restore()
        if i in(0,2): [c.c.drawPath(path(('M',X+(j*30-45)*k,Y-86*k-(j%2)*18*k),('C',X+(j*30-28)*k,Y-58*k-(j%2)*18*k,X+(j*30-62)*k,Y-58*k-(j%2)*18*k,X+(j*30-45)*k,Y-86*k-(j%2)*18*k),('Z',)),c.P('2e9bd6')) for j in range(4)]
        if i==1: r=np.random.default_rng(1); [c.circ(X+r.normal(0,60)*k,Y+r.normal(-10,34)*k,r.uniform(5,17)*k,'cfeaf5',a=.9) or c.circ(X+r.normal(0,60)*k,Y+r.normal(-10,34)*k,r.uniform(5,15)*k,'2e9bd6',stroke=2*k) for _ in range(16)]
        if i==3: c.rect(X-80*k,Y+44*k,160*k,34*k,'ffd23f',r=6*k); [c.line(X-70*k,Y+(52+q*8)*k,X+70*k,Y+(52+q*8)*k,'e0a800',2*k) for q in range(3)]
        c.text(T[i],x+s/2,y+h*.238,'worksans',h*.028,'0a3f60','c',wght=700)
    c.rect(0,h*.845,w,h*.155,'0a6fa8'); c.text('Un geste simple contre la contagion',w/2,h*.905,'worksans',h*.032,'ffffff','c',wght=700,fit=w*.88); c.text('Comité national d’hygiène — Info santé 0 800 000 047 (appel gratuit)',w/2,h*.948,'worksans',h*.018,'d5ecf7','c',wght=500,fit=w*.88)
def morsure(c,w,h):
    k=h/1200; c.rect(0,0,w,h,'f5c400'); [c.poly([(i*90*k-60*k,0),(i*90*k-15*k,0),(i*90*k-65*k,50*k),(i*90*k-110*k,50*k)],'141414') for i in range(14)]; [c.poly([(i*90*k-60*k,h-50*k),(i*90*k-15*k,h-50*k),(i*90*k-65*k,h),(i*90*k-110*k,h)],'141414') for i in range(14)]
    y=h*.05
    for t in('FIÈVRE ?','CONFUSION ?','MORSURE ?'): y+=h*.105; c.text(t,w*.06,y,'archivoblack',h*.098,'141414',fit=w*.88)
    c.rect(w*.06,h*.395,w*.88,h*.27,'141414'); X,Y=w*.24,h*.53
    c.circ(X,Y-72*k,40*k,'f5c400'); c.c.drawPath(path(('M',X-78*k,Y+120*k),('C',X-80*k,Y-10*k,X-40*k,Y-26*k,X,Y-26*k),('C',X+40*k,Y-26*k,X+80*k,Y-10*k,X+78*k,Y+120*k),('Z',)),c.P('f5c400')); [c.c.drawArc(skia.Rect.MakeXYWH(X+(14+i*0)*k-14*k*i,Y+(16-10*i)*k,40*k+28*k*i,40*k+20*k*i),190,160,False,c.P('c4201a',stroke=7*k)) for i in range(2)]; [c.circ(X+(20+i*11)*k,Y+(38-4*abs(i-1.5))*k,4.4*k,'c4201a') for i in range(4)]
    c.para('N’ATTENDEZ PAS.\nISOLEZ-VOUS.\nSIGNALEZ-VOUS.',w*.44,h*.462,w*.6,'archivoblack',h*.0325,'f5c400',1.9); c.para('Ne montez pas dans une rame. Ne touchez pas les autres voyageurs. Présentez-vous au poste de triage le plus proche.',w*.06,h*.704,w*.88,'worksans',h*.0265,'141414',1.25,wght=700); c.text('0 800 000 047',w*.06,h*.893,'archivoblack',h*.070,'c4201a',fit=w*.88); c.text('Cellule sanitaire — 24 h / 24',w*.06,h*.922,'worksans',h*.024,'141414',wght=600)
def coat(c,x,y,s,q): # invented municipal-style mark: laurel + bridge arches (no real emblem)
    c.circ(x,y,s,q,stroke=s*.07); [c.c.drawArc(skia.Rect.MakeXYWH(x-s*.72+i*s*.48,y-s*.12,s*.48,s*.6),180,180,False,c.P(q,stroke=s*.08)) for i in range(3)]; c.line(x-s*.76,y-s*.18,x+s*.76,y-s*.18,q,s*.08); [c.line(x-s*.6+i*s*.3,y+s*.42,x-s*.45+i*s*.3,y+s*.36,q,s*.05) for i in range(5)]; c.poly([(x,y-s*.78),(x+s*.09,y-s*.40),(x-s*.09,y-s*.40)],q)
def evac(c,w,h):
    k=h/1200; c.rect(0,0,w,h,'f3f0e6'); c.rect(0,0,w,h*.20,'c4201a'); c.text('ÉVACUATION',w/2,h*.115,'archivoblack',h*.098,'ffffff','c',fit=w*.90); c.text('GÉNÉRALE DU RÉSEAU',w/2,h*.172,'archivoblack',h*.042,'ffffff','c',fit=w*.86); T=[('Gardez votre calme.','Ne courez pas, ne criez pas : le bruit les attire.'.replace(' : le bruit les attire','')),('Laissez vos bagages.','Un seul sac par personne.'),('Suivez le balisage orange.','Les escaliers mécaniques sont coupés.'),('Montez dans la dernière rame.','Direction Val-des-Ormes — départ 23 h 47.')]
    for i,(a,b) in enumerate(T): y=h*(.262+.078*i); c.circ(w*.10,y+4*k,28*k,'c4201a'); c.text(str(i+1),w*.10,y+17*k,'archivoblack',37*k,'ffffff','c'); c.text(a,w*.165,y+4*k,'worksans',h*.030,'191919',wght=800,fit=w*.78); c.text(b,w*.165,y+34*k,'worksans',h*.0205,'333333',wght=500,fit=w*.78)
    y=h*.575; c.rect(w*.06,y,w*.88,h*.285,'ffffff'); c.rect(w*.06,y,w*.88,h*.285,'191919',stroke=4*k); X0,Y0=w*.10,y+20*k; c.rect(X0,Y0+70*k,w*.80,46*k,'d8d4c6'); c.rect(X0,Y0+170*k,w*.80,46*k,'d8d4c6'); [c.line(X0,Y0+q*k,X0+w*.8,Y0+q*k,'191919',3*k) for q in(70,116,170,216)]; c.rect(X0,Y0+124*k,w*.8,38*k,'9fb2bd'); c.text('VOIES',X0+w*.4,Y0+152*k,'worksans',24*k,'191919','c',wght=700); c.text('QUAI EST',X0+w*.12,Y0+103*k,'worksans',22*k,'191919','c',wght=700); c.text('QUAI OUEST',X0+w*.13,Y0+203*k,'worksans',22*k,'191919','c',wght=700)
    for x,s,yy in((.62,-1,70),(.30,1,216)): X=X0+w*.8*x; c.rect(X-22*k,Y0+(yy-54 if s<0 else yy)*k,44*k,54*k,'d8d4c6'); [c.line(X-22*k,Y0+(yy+s*(8+9*j))*k,X+22*k,Y0+(yy+s*(8+9*j))*k,'191919',2.4*k) for j in range(5)]
    c.poly([(X0+w*.35,Y0+93*k),(X0+w*.56,Y0+93*k),(X0+w*.62*.8+w*.0,Y0+30*k)],'e07b1a',close=False,stroke=9*k); c.poly([(X0+w*.62,Y0+193*k),(X0+w*.24,Y0+193*k),(X0+w*.24,Y0+255*k)],'e07b1a',close=False,stroke=9*k); c.circ(X0+w*.70,Y0+93*k,17*k,'0e7a45'); c.text('TRIAGE',X0+w*.73,Y0+101*k,'worksans',20*k,'0e7a45',wght=800); c.circ(X0+w*.45,Y0+193*k,12*k,'c4201a'); c.text('VOUS ÊTES ICI',X0+w*.475,Y0+200*k,'worksans',17*k,'c4201a',wght=800)
    coat(c,w*.12,h*.925,38*k,'191919'); c.text('PRÉFECTURE — CELLULE DE CRISE',w*.20,h*.920,'worksans',h*.024,'191919',wght=800,fit=w*.72); c.text('Affiche n° 3 / 7 — à apposer dans toutes les stations',w*.20,h*.947,'worksans',h*.0175,'444444',wght=500,fit=w*.72)
def zone(c,w,h):
    k=h/1200; q='c4201a'; c.rect(0,0,w,h,'f1ece0'); c.rect(22*k,22*k,w-44*k,h-44*k,q,stroke=16*k); c.rect(44*k,44*k,w-88*k,h-88*k,q,stroke=3*k); coat(c,w/2,h*.115,60*k,'191919'); c.text('PRÉFECTURE',w/2,h*.215,'librebaskerville',h*.052,'191919','c',ls=8*k,fit=w*.76,wght=700); c.line(w*.38,h*.235,w*.62,h*.235,'191919',4*k)
    c.text('ZONE',w/2,h*.365,'archivoblack',h*.135,q,'c',fit=w*.78); c.text('CONTAMINÉE',w/2,h*.475,'archivoblack',h*.12,q,'c',fit=w*.82); tr=[(w/2+np.sin(a)*95*k,h*.60-np.cos(a)*95*k) for a in(0,2.094,4.189)]; c.c.drawPath(path(('M',*tr[0]),('L',*tr[1]),('L',*tr[2]),('Z',)),c.P('191919',stroke=16*k)); c.rect(w/2-8*k,h*.60-40*k,16*k,52*k,'191919',r=6*k); c.circ(w/2,h*.60+30*k,10*k,'191919')
    c.para('Par arrêté du 14 novembre, l’accès aux emprises souterraines de la Ligne 0 est INTERDIT à toute personne non habilitée. Toute sortie de la zone est soumise à examen. Les contrevenants s’exposent à l’usage de la force.',w*.12,h*.700,w*.76,'librebaskerville',h*.0195,'191919',1.42,wght=500); c.text('Le Préfet, par délégation',w*.88,h*.893,'librebaskerville',h*.018,'191919','r',wght=500)
    c.c.drawPath(path(('M',w*.60,h*.928),('C',w*.64,h*.88,w*.66,h*.95,w*.70,h*.905),('C',w*.73,h*.885,w*.72,h*.94,w*.77,h*.91),('C',w*.80,h*.895,w*.82,h*.93,w*.89,h*.915)),c.P('1b2f7a',stroke=5*k)); c.c.save(); c.c.rotate(-13,w*.28,h*.90); c.circ(w*.28,h*.90,64*k,'2d3f9a',stroke=6*k,a=.75); c.circ(w*.28,h*.90,44*k,'2d3f9a',stroke=3*k,a=.75); c.text('CELLULE',w*.28,h*.897,'worksans',18*k,'2d3f9a','c',wght=800,a=.8); c.text('DE CRISE',w*.28,h*.914,'worksans',18*k,'2d3f9a','c',wght=800,a=.8); c.c.restore()
POST=[('ambreline',ambreline,.8,1.2,0),('blandor',blandor,.8,1.2,0),('derniere_rame',rame,.8,1.2,0),('orages',orages,.8,1.2,0),('corbeaux',corbeaux,.6,.9,0),('jazz',jazz,.6,.9,0),('cap_morgane',morgane,.8,1.2,0),('vesta',vesta,.8,1.2,0),('hibou',hibou,.8,1.2,0),('boxe',boxe,.6,.9,0),('miroir',miroir,.6,.9,0),('cirque',cirque,.8,1.2,0),('meridienne',meridienne,.8,1.2,0),('marquisette',marquisette,.8,1.2,0),('mains',mains,.6,.9,1),('morsure',morsure,.6,.9,1),('evacuation',evac,.6,.9,1),('zone_contaminee',zone,.6,.9,1)]
def design(fn,w,h,px): # w,h metres → sRGB float array, cached
    f=f'{CA}des_{fn.__name__}_{w}_{h}_{px}.png'
    if os.path.exists(f) and os.path.getmtime(f)>os.path.getmtime(__file__): return cv2.imread(f)[...,::-1].astype(f32)/255
    c=C(w*1000,h*1000,px/(w*1000),'ffffff'); fn(c,w*1000,h*1000); A=c.arr()[...,:3]; cv2.imwrite(f,(A[...,::-1]*255+.5).astype(np.uint8)); return A
# ── paper physics
def wrinkle(r,H,W,ppm,amt=1.,folds=None):
    """height (m): glue bubbles, paste creases, optional fold grid"""
    a=fbm(r,H,W,.16*ppm,3,.45,(.55,1.6)); rd=fbm(r,H,W,.11*ppm,4,.5,(.5,1.7),ridged=True); cre=sm(1.1,2.6,rd); h=a*.0008+cre*.0018*np.clip(.5+.5*fbm(r,H,W,.3*ppm,2),0,1.4); bub=sm(1.0,2.3,fbm(r,H,W,.045*ppm,2)); h+=bub*.0009
    if folds:
        y,x=np.mgrid[0:H,0:W].astype(f32)
        for n,q,L in((folds[0],x,W),(folds[1],y,H)):
            for i in range(1,n): d=(q-L*i/n)/ppm; s=1 if i%2 else -1; h+=s*(.0011*np.exp(-np.abs(d)/.0035)+.0022*np.exp(-np.abs(d)/.05))
    return (h*amt).astype(f32),cre
def inkage(r,rgb,ppm,fade=.35,yellow=.4,dirt=.3,paper='e9e0c8',grain=.035,rub=None):
    H,W=rgb.shape[:2]; pc=hexl(paper); g=fbm(r,H,W,.25*ppm,6,.55); f=fbm(r,H,W,.004*ppm,3,.7); dens=1-np.clip(rgb,.004,1)**(1/2.2); fd=np.clip(fade*(1+.45*g),0,.85)[...,None]*np.array([.75,.95,1.15],f32); dens=dens*(1-fd*np.array([1.,.92,1.1],f32)*.62); dens=dens*(1+grain*f[...,None]); ink=(1-np.clip(dens,0,1))**2.2; out=ink*pc
    out=out*mix(np.ones(3,f32),hexl('cdb27a')/hexl('f0ead8'),np.clip(yellow*(.8+.5*g),0,1)); st=fbm(r,H,W,.05*ppm,5,.62,(.55,4.)); y=np.linspace(0,1,H,dtype=f32)[:,None]; d=np.clip(dirt*(.40+.35*g+.45*np.clip(st,0,2)*(1-.5*y)),0,.8); out=mix(out,hexl('3d3120'),d)
    tid=fbm(r,H,W,.35*ppm,4,.5); w_=sm(.75,.8,tid)*.22+np.exp(-((tid-.77)/.03)**2)*.35; return mix(out,hexl('6b5227'),np.clip(w_*yellow*1.4,0,.6))
def tearmask(r,H,W,ppm,amt=.3,corners=.5,holes=.2,scale=.25):
    """signed distance-ish field (m): >0 paper remains"""
    y,x=np.mgrid[0:H,0:W].astype(f32)/ppm; w,h=W/ppm,H/ppm; q_=min(1.,min(w,h)/.6); scale*=max(q_,.3); g=fbm(r,H,W,scale*ppm,7,.56); f=fbm(r,H,W,.012*ppm,4,.65); ed=np.minimum(np.minimum(x,w-x),np.minimum(y,h-y)); v=ed-.05*q_*amt*np.clip(g-.62,0,3)*3.2
    for cx,cy in((0,0),(w,0),(0,h),(w,h)):
        if r.random()<corners: R_=r.uniform(.04,.24)*min(w,h)*(.5+amt); a=r.uniform(.5,1.8); v=np.minimum(v,(np.hypot((x-cx)*a,(y-cy)/a)-R_)+g*.02)
    if holes: v=np.minimum(v,(1.55-holes*1.25-fbm(r,H,W,scale*1.4*ppm,6,.55,(.75,1.5)))*.06+.0)
    return v+f*.0010
def printed(name,A,size,fade=.35,yellow=.4,dirt=.3,tear=.3,corners=.5,holes=.1,folds=None,wr=1.,paper='e9e0c8',tape=0,gloss=.42,edge=2,shadow=True,litter=False,pack=True,grain=.035,seed=None):
    r=rgen(seed or name); H,W=A.shape[:2]; ppm=W/size[0]; rgb=inkage(r,s2l(A),ppm,fade,yellow,dirt,paper,grain); hw,cre=wrinkle(r,H,W,ppm,wr,folds); 
    if folds: y,x=np.mgrid[0:H,0:W].astype(f32); fx=min(1,1); m=np.zeros((H,W),f32); 
    if folds:
        for n,q,L in((folds[0],x,W),(folds[1],y,H)):
            for i in range(1,n): m=np.maximum(m,np.exp(-np.abs(q-L*i/n)/ppm/.0014))
        rgb=mix(rgb,hexl(paper)*.95,m*np.clip(.45+.35*fbm(r,H,W,.02*ppm,3),0,.9))
    rgb=mix(rgb,hexl(paper)*.95,cre*.35*np.clip(fbm(r,H,W,.006*ppm,3),0,1)*fade*2)
    v=tearmask(r,H,W,ppm,tear,corners,holes); a=sm(-.0004,.0007,v); wrim=.0018+.0045*np.clip(.4+.6*fbm(r,H,W,.05*ppm,4),0,2)*(.4+tear); core=sm(wrim,wrim*.72,v)*a; nf=fbm(r,H,W,.0035*ppm,3,.7); 
    ed0=np.minimum.reduce([*(lambda y,x:(y,H/ppm-y,x,W/ppm-x))(*(q.astype(f32)/ppm for q in np.mgrid[0:H,0:W]))]); core=core*sm(.0005,.002,ed0-v*.0+.0*nf) if tear<.05 else core
    rgb=mix(rgb,hexl('dcd3bd')*(1+.10*nf[...,None]),core*.92); curl=np.exp(-np.maximum(v,0)/.012)*np.clip(.4+.7*fbm(r,H,W,.09*ppm,3),0,2)*.0022; h=hw+curl*a-core*.00012+a*.0002
    if tape:
        for cx,cy,an in((.5,.0,0),(.0,.02,-.8),(1.,.02,.8),(.03,1.,.8),(.97,1.,-.8))[:1 if tape==1 else 5]:
            X=np.mgrid[0:H,0:W][1]/ppm-size[0]*(.5+(cx-.5)*.94); Y=np.mgrid[0:H,0:W][0]/ppm-size[1]*(.5+(cy-.5)*.96); u=X*np.cos(an)+Y*np.sin(an); w_=-X*np.sin(an)+Y*np.cos(an); t=(sm(.0125,.012,np.abs(w_))*sm(.042,.0415,np.abs(u)+.0008*np.sin(w_*2600))).astype(f32); rgb=mix(rgb,mix(rgb,hexl('c9a45a'),.5),t*.7*a); rgb=mix(rgb,hexl('c9a45a'),t*(1-a)); a=np.maximum(a,t*.75); h=h+t*.0002
    sh=0
    if shadow: sh=np.clip(blur(a,.006*ppm)-a,0,1)*.7; sh=np.roll(sh,int(.002*ppm),0)
    glue=0
    if not litter: glue=(1-a)*np.clip(sm(.2,1.3,fbm(r,H,W,.03*ppm,5,.65,(.6,1.5)))*sm(-.12,.0,v),0,1)*.45*(ed0>.004)
    al=np.maximum(a,np.maximum(sh,glue)); rgb=mix(mix(hexl('14110c'),hexl('a59878'),np.clip(glue/(np.maximum(sh,glue)+1e-3),0,1)) if not np.isscalar(glue) else hexl('14110c'),rgb,np.clip(a/np.maximum(al,1e-3),0,1))
    ro=np.clip(mix(gloss+.25*dirt,.88,core)+.06*fbm(r,H,W,.1*ppm,4),.2,1); save(name,size,rgb,al*(1 if edge else 1),h=blur(h.astype(f32),.8),rough=ro,na=np.maximum(a,al*.5),edge=edge,ns=1.,pack=pack)
def poster(k):
    n,fn,w,h,new=POST[k]; A=design(fn,w,h,1024 if w>.7 else 832); old=not new; printed('poster_'+n,A,(w,h),fade=.42 if old else .10,yellow=.45 if old else .12,dirt=.34 if old else .16,tear=[.55,.35,.7,.5][k%4] if old else .22,corners=.55 if old else .25,holes=[.28,.12,.34,.2][k%4] if old else .0,folds=(2,4) if w>.7 and old else ((2,3) if new else None),wr=1. if old else .6)
def bay(k):
    """4×3 m billboard bay: décollage of up to 5 pasted layers over board"""
    r=rgen(f'bay{k}'); W,H=1600,1200; size=(4.,3.); ppm=400; SETS=[(ambreline,morgane,blandor),(vesta,meridienne,marquisette),(morgane,rame,ambreline),(blandor,marquisette,vesta)][k]
    g=fbm(r,H,W,.5*ppm,7,.55); base=mix(hexl('8d8068'),hexl('4d4332'),np.clip(.5+.35*g+.1*fbm(r,H,W,6,3),0,1)); rgb=base; h=fbm(r,H,W,.02*ppm,5,.6)*.0004; top=np.zeros((H,W),f32); y,x=np.mgrid[0:H,0:W].astype(f32); L=[]
    small=[POST[j] for j in r.permutation(14)[:5]]
    for q,fn in enumerate(SETS): 
        w_,h_=(4.,3.); A=design(fn,w_,h_,1600); cov=[-.55,.05,.42][q]+[0,.1,-.12,.05][k]; L.append((s2l(A),0,0,A.shape,cov,.55 if q<2 else .35,True))
        if q==1: # fly-posted small sheets between campaigns
            for (n,f2,pw,ph,_) in small: A2=design(f2,pw,ph,int(pw*400)//4*4); L.append((s2l(A2),int(r.uniform(.03,.97-pw/4)*W),int(r.uniform(.05,.95-ph/3)*H),A2.shape,-.35+r.uniform(-.3,.5),.45,False))
    for (A,x0,y0,s,cov,fd,full) in L:
        hh,ww=s[:2]; rr=np.random.default_rng(r.integers(1<<30)); p=inkage(rr,A,ppm,fd,.42,.30,grain=.05); sc=.55 if full else .22; n=fbm(rr,hh,ww,sc*ppm,8,.60,(.8,1.35)); f=fbm(rr,hh,ww,.02*ppm,4,.65); v=(n+cov*-1. if False else (-n-cov))*.09+f*.0022
        if full: # sheets: tears follow the 8-sheet seams, strips pulled downwards
            sx=np.abs(((x/ppm)%1.)-.0); st=fbm(rr,hh,ww,.12*ppm,4,.6,(.35,5.)); v+=st*.022
        else: ed=np.minimum(np.minimum(np.mgrid[0:hh,0:ww][1],ww-1-np.mgrid[0:hh,0:ww][1]),np.minimum(np.mgrid[0:hh,0:ww][0],hh-1-np.mgrid[0:hh,0:ww][0]))/ppm; v=np.minimum(v,ed-.0+f*.0008)
        a=sm(-.0012,.0022,v).astype(f32); rim=.004+.016*np.clip(.35+.7*fbm(rr,hh,ww,.12*ppm,5,.6),0,2.2); core=(sm(rim,rim*.7,v)*a).astype(f32); under=rim*1.0
        S=(slice(y0,y0+hh),slice(x0,x0+ww)); hw,cre=wrinkle(rr,hh,ww,ppm*.55,1.6); sh=np.clip(np.roll(blur(a,5),4,0)-a,0,1); rgb[S]=rgb[S]*(1-.6*sh)[...,None]; p=mix(p,hexl('dcd2ba')*(1+.08*f[...,None]),core*.94); p=mix(p,hexl('d8cdb2'),cre*.25*np.clip(f,0,1)); rgb[S]=mix(rgb[S],p,a); 
        if full:
            for i in range(1,4): d=np.abs(x-W*i/4)/ppm; p2=np.exp(-d/.0035)*a; rgb=rgb*(1-.30*p2[...,None]); h=h+np.where(x<W*i/4,.0002,0)*a
            d=np.abs(y-H/2)/ppm; rgb=rgb*(1-.30*(np.exp(-d/.0035)*a)[...,None])
        h[S]=mix(h[S]*.55,h[S]*.55+hw+.0004+np.exp(-np.maximum(v,0)/.02)*np.clip(.3+.7*n,0,2)*.0035,a)
    st=fbm(r,H,W,.10*ppm,6,.6,(.4,5.)); d=np.clip(.10+.12*g+.26*np.clip(st,0,2)*np.linspace(1,.35,H)[:,None],0,.7); rgb=mix(rgb,hexl('2e2517'),d); d2=np.exp(-y/ppm/.18)*.35+np.exp(-(H-y)/ppm/.12)*.45; rgb=mix(rgb,hexl('1f1910'),np.clip(d2*(1+.3*g),0,.85))
    save('bay'+(f'_{k}' if k else ''),size,rgb.astype(f32),np.ones((H,W),f32),h=blur(h.astype(f32),.9),rough=np.clip(.62+.10*g+d*.2,.3,1),na=1.,edge=2,ns=1.)
# ── small notices & flyers
def hand(c,t,x,y,s,f='reeniebeanie',q='1a2550',**k): c.text(t,x,y,f,s,q,**k)
def n_voyageurs(c,w,h): c.rect(0,0,w,h,'f4f0e4'); c.rect(12,12,w-24,h-24,'1f3f7a',stroke=3); c.text('AVIS AUX VOYAGEURS',w/2,56,'worksans',22,'1f3f7a','c',wght=800,fit=w*.86); c.line(30,70,w-30,70,'1f3f7a',2); c.para('En raison d’un incident technique, la station CROIX-NOIRE n’est plus desservie à compter du 12 novembre.\nLes correspondances sont suspendues jusqu’à nouvel ordre.\nVeuillez nous excuser pour la gêne occasionnée.',30,92,w-60,'worksans',10.2,'222222',1.42,wght=500); c.text('La Direction du Réseau',w-30,h-24,'worksans',9.5,'222222','r',wght=600)
def n_desinf(c,w,h): c.rect(0,0,w,h,'f6e14a'); c.rect(0,0,w,62,'151515'); c.text('DÉSINFECTION',w/2,44,'archivoblack',34,'f6e14a','c',fit=w*.9); c.para('Local traité le : .................\nProduit : hypochlorite 5 %\nNe pas pénétrer avant : ...........',22,96,w-20,'courierprime-bold',11.2,'151515',2.9); hand(c,'14/11',152,94,24,f='nothingyoucoulddo',q='1b2f8a'); hand(c,'JAMAIS',176,163,27,f='permanentmarker',q='b3160f')
def n_triage(c,w,h): c.rect(0,0,w,h,'ffffff'); c.rect(0,0,w,h*.42,'0e7a45'); x=w/2; c.rect(x-14,18,28,84,'ffffff'); c.rect(x-42,46,84,28,'ffffff'); c.text('POSTE DE TRIAGE',w/2,h*.56,'archivoblack',30,'0e7a45','c',fit=w*.9); c.para('Attendez votre tour derrière la ligne.\nMontrez vos bras et votre cou.',18,h*.66,w-36,'worksans',14,'151515',1.4,'c',wght=600); hand(c,'COMPLET — ALLEZ À LA RAME',w/2,h*.90,20,f='permanentmarker',q='b3160f',al='c',fit=w*.92)
def n_rations(c,w,h): c.rect(0,0,w,h,'efe6d4'); hand(c,'1 RATION',w/2,64,52,f='permanentmarker',q='1a1510',al='c',fit=w*.86); hand(c,'PAR PERSONNE !',w/2,112,38,f='permanentmarker',q='1a1510',al='c',fit=w*.86); hand(c,'les enfants d’abord',w/2,158,34,f='coveredbyyourgrace',q='7a1510',al='c'); c.line(50,120,w-60,117,'1a1510',5)
def n_couvrefeu(c,w,h): c.rect(0,0,w,h,'efeadc'); c.text('COUVRE-FEU',w/2,72,'archivoblack',50,'b3160f','c',fit=w*.88); c.text('DE 18 H À 7 H',w/2,120,'archivoblack',36,'151515','c',fit=w*.7); c.para('Il est interdit de circuler sur la voie publique et dans les couloirs du métropolitain entre 18 heures et 7 heures. Tirs sans sommation.',26,156,w-52,'librebaskerville',13,'151515',1.5,wght=500); coat(c,46,h-48,22,'151515'); c.text('PRÉFECTURE — Arrêté n° 0-47',80,h-42,'worksans',13,'151515',wght=700)
def n_horaires(c,w,h):
    c.rect(0,0,w,h,'f3f1ea'); c.rect(0,0,w,44,'1f3f7a'); c.circ(26,22,14,'d8a019'); c.text('0',26,31,'cabin',26,'151515','c',wght=700); c.text('Horaires — dir. Val-des-Ormes',50,29,'cabin',18,'ffffff',wght=700); r=np.random.default_rng(4)
    for i in range(19): y=62+i*(h-76)/19; c.text(f'{(5+i)%24:02d} h',14,y,'cabin',11.5,'1f3f7a',wght=700); i%2==0 and c.rect(8,y-10,w-16,(h-76)/19,'1f3f7a',a=.08); m=np.cumsum(r.integers(3,9 if 2<i<15 else 14,14)); [c.text(f'{q:02d}',48+j*20,y,'cabin',10.5,'222222',wght=500) for j,q in enumerate(m[m<60])]
NOTICES=[('notice',n_voyageurs,.297,.21,0),('notice_1',n_desinf,.297,.21,1),('notice_2',n_triage,.297,.42,4),('notice_3',n_rations,.42,.24,0),('notice_4',n_couvrefeu,.42,.30,0),('notice_5',n_horaires,.32,.45,0)]
def notices():
    for i,(n,f,w,h,t) in enumerate(NOTICES): A=design(f,w,h,int(w*1500)//4*4); printed(n,A,(w,h),fade=.12,yellow=.25,dirt=.22,tear=.22,corners=.35,holes=0,folds=(2,2) if i in(1,4) else None,wr=.35,tape=t,paper='b78f5e' if i==3 else 'ece6d6',gloss=.62)
FL=[('LUCIE MARCHAND','9 ans — 1 m 32','Manteau rouge, sac à dos jaune','bob',1),('SAMIR BELKHIR','31 ans — 1 m 78','Veste de chantier orange','court',0),('JEANNE THÉVENOT','74 ans','Désorientée. Porte un foulard bleu','chignon',1),('PAUL QUILLET','52 ans — conducteur ligne 0','Vu pour la dernière fois quai Est','casquette',0),('ÉLOÏSE GARNIER','24 ans — cheveux longs','Tatouage hirondelle au poignet','long',1),('NOUR ET ADAM','6 et 4 ans','Ne se lâchent jamais la main','deux',2),('TOMASZ WILK','40 ans','Barbe, bonnet noir','barbe',0),('BISCUIT','petit chien roux','Répond à son nom — récompense','chien',3)]
def bust(c,x,y,s,kind,q='2b2b2b',l='b9b4a8'):
    def head(x,y,s,kind):
        if kind=='long': c.c.drawPath(path(('M',x-.62*s,y+.9*s),('C',x-.9*s,y-.9*s,x+.9*s,y-.9*s,x+.62*s,y+.9*s),('Z',)),c.P(q))
        if kind=='bob': c.c.drawPath(path(('M',x-.60*s,y+.35*s),('C',x-.8*s,y-.95*s,x+.8*s,y-.95*s,x+.60*s,y+.35*s),('Z',)),c.P(q))
        c.c.drawPath(path(('M',x-1.05*s,y+1.6*s),('C',x-1.0*s,y+.85*s,x-.35*s,y+.85*s,x-.24*s,y+.62*s),('L',x+.24*s,y+.62*s),('C',x+.35*s,y+.85*s,x+1.0*s,y+.85*s,x+1.05*s,y+1.6*s),('Z',)),c.P(mixhex(q,l,.18))); c.c.drawOval(skia.Rect.MakeXYWH(x-.44*s,y-.58*s,.88*s,1.22*s),c.P(l))
        hair={'court':(-.50,-.70,1.0,.62),'bob':(-.54,-.74,1.08,.60),'long':(-.54,-.74,1.08,.58),'chignon':(-.52,-.72,1.04,.60),'casquette':(-.52,-.74,1.04,.58),'barbe':(-.52,-.78,1.04,.72)}[kind]; c.c.drawArc(skia.Rect.MakeXYWH(x+hair[0]*s,y+hair[1]*s,hair[2]*s,hair[3]*s*1.7),180,180,True,c.P(q))
        if kind=='chignon': c.circ(x,y-.82*s,.24*s,q)
        if kind=='casquette': c.rect(x-.2*s,y-.24*s,.86*s,.12*s,q,r=.05*s)
        if kind=='barbe': c.c.drawArc(skia.Rect.MakeXYWH(x-.46*s,y-.28*s,.92*s,1.02*s),0,180,True,c.P(q))
    if kind=='deux': head(x-.55*s,y+.1*s,s*.78,'court'); head(x+.60*s,y+.32*s,s*.68,'bob')
    elif kind=='chien': c.c.drawPath(path(('M',x-.5*s,y+1.5*s),('C',x-.7*s,y+.6*s,x-.5*s,y+.3*s,x-.38*s,y+.1*s),('L',x+.38*s,y+.1*s),('C',x+.5*s,y+.3*s,x+.7*s,y+.6*s,x+.5*s,y+1.5*s),('Z',)),c.P('8a6a48')); c.c.drawOval(skia.Rect.MakeXYWH(x-.48*s,y-.6*s,.96*s,1.0*s),c.P('a07b52')); [c.c.drawOval(skia.Rect.MakeXYWH(x+q_*.62*s-.17*s,y-.62*s,.34*s,.86*s),c.P('5d4128')) for q_ in(-1,1)]; c.c.drawOval(skia.Rect.MakeXYWH(x-.26*s,y-.06*s,.52*s,.42*s),c.P('d9c4a0')); c.c.drawOval(skia.Rect.MakeXYWH(x-.10*s,y-.02*s,.20*s,.14*s),c.P('1a1210')); [c.circ(x+q_*.2*s,y-.2*s,.055*s,'1a1210') for q_ in(-1,1)]
    else: head(x,y,s,kind)
def flyer(k):
    nm,a,b,kd,g=FL[k]; w,h=.21,.297; r=np.random.default_rng(k); c=C(210,297,3.6,['f6f3ea','f6f3ea','f3ecd2','f6f3ea','f4e9ee','f6f3ea','eaf0f4','f3ecd2'][k]); hw=k in(2,5,7); T=['DISPARU','DISPARUE','DISPARUS','PERDU'][g]; q=['b3160f','151515','b3160f','151515','b3160f','1a2550','151515','1a2550'][k]
    if hw: hand(c,T,105,42,46,f='permanentmarker',q=q,al='c',fit=180)
    else: c.rect(0,0,210,48,q); c.text(T,105,39,'archivoblack',40,'ffffff','c',fit=186)
    c.rect(45,58,120,124,'d8d3c6'); c.c.save(); c.c.clipRect(skia.Rect.MakeXYWH(45,58,120,124)); c.c.drawRect(skia.Rect.MakeXYWH(45,58,120,124),c.P(None,shader=c.grad(45,58,165,182,['c9c4b8','8f8a80']))); bust(c,105,112,46,kd); c.c.restore(); f='reeniebeanie' if hw else 'worksans'
    dots(c,45,58,120,124,2.3,lambda x,y:.20,'1a1a1a',.6)
    if hw: hand(c,nm,105,206,30,q='1a2550',al='c',fit=190,f='permanentmarker'); hand(c,a,105,228,24,al='c',fit=190); hand(c,b,105,248,22,al='c',fit=194)
    else: c.text(nm,105,204,'worksans',19,'151515','c',wght=800,fit=190); c.text(a,105,220,'worksans',12,'151515','c',wght=600,fit=190); c.para(b,14,236,182,'worksans',11,'333333',1.3,'c',wght=500)
    hand(c,['Maman te cherche','Appelle Leïla','','Sa fille l’attend','ON T’AIME','','Kasia',''][k],105,177,17,f='nothingyoucoulddo',q='b3160f' if k!=3 else '1a2550',al='c')
    for i in range(9):
        x=i*210/9; c.line(x,262,x,297,'777777',.4)
        with c.rot(-90,x+13.5,279): c.text('01 00 00 0'+str(k)+' 47',x+13.5,282,'courierprime-bold',5.2,'222222','c')
    A=c.arr()[...,:3]; H,W=A.shape[:2]; sv='flyer'+(f'_{k}' if k else ''); printed(sv,A,(w,h),fade=.10+.1*(k%3),yellow=.2+.12*(k%2),dirt=.18,tear=.12,corners=.3,holes=0,folds=(2,3) if k%3==0 else None,wr=.35,tape=[5,1,5,1,5,1,5,5][k],paper='ece6d6',gloss=.62)
    # torn-off phone tabs
    D={q:cv2.imread(f'{OUT}/{sv}.{q}.png',-1) for q in 'ano'}; H,W=D['a'].shape[:2]
    for i in r.permutation(9)[:[5,3,2,1,6,7,2,4][k]]: x0,x1=int(i*W/9)+1,int((i+1)*W/9); j=np.arange(x1-x0); cut=(262/297*H+3*np.sin(j*.7+i)+r.normal(0,1,len(j))).astype(int); [D['a'].__setitem__((slice(cy,None),x0+jj,3),0) or D['o'].__setitem__((slice(cy,None),x0+jj,3),0) for jj,cy in enumerate(cut)]
    for q in 'ao': cv2.imwrite(f'{OUT}/{sv}.{q}.png',D[q])
def child():
    r=rgen('child'); w,h=.297,.21; W,H=1188,840; pt=Paint(W,H); f=lambda pts,cl,R_=5:(lambda P:(marker(P,r,[cr(p)+r.normal(0,1.2,cr(p).shape) for p in pts],R_),pt.lay(P*np.clip(.75+.5*fbm(r,H,W,5,3,.8),.1,1.4),cl,1.4,.9)))(pt.new())
    f([[(60,700),(400,690),(800,705),(1130,695)]],'3c8a34',7); f([[(130,690),(135,400)],[(135,400),(420,405)],[(420,405),(415,695)],[(110,410),(275,250),(445,408)]],'b3201a'); f([[(240,690),(242,560),(310,560),(312,690)]],'6a3f1d'); f([[(980,130),(1040,150),(1050,210),(990,240),(930,200),(940,140),(985,128)]]+[[(985+np.cos(a)*80,185+np.sin(a)*75),(985+np.cos(a)*130,185+np.sin(a)*125)] for a in np.arange(0,6.2,.7)],'e8b41c',6)
    for x,s,cl in((540,1.,'1c4a9c'),(660,.92,'b03a7a'),(770,.6,'d8641a')): b=690; t=np.linspace(0,6.5,16); f([[(x+np.cos(q)*34*s,b-235*s+np.sin(q)*36*s) for q in t],[(x,b-198*s),(x,b-90*s)],[(x-60*s,b-160*s),(x,b-170*s),(x+60*s,b-160*s)],[(x,b-90*s),(x-34*s,b)],[(x,b-90*s),(x+34*s,b)],[(x-14*s,b-228*s),(x,b-218*s),(x+14*s,b-228*s)]],cl)
    f([[(900,690),(890,560),(880,470)],[(890,560),(935,500)],[(860,480),(900,440),(940,470),(900,500),(862,482)]],'151515',6)
    f(place(layout(r,'PAPA REVIENS',74,jit=.10,gap=.22)[0],330,130),'7a2f9a',5); bg=np.ones((H,W,3),f32)*hexl('f3efe2'); A=l2s(mix(bg,pt.rgb,pt.a)); printed('flyer_child',A,(w,h),fade=.05,yellow=.2,dirt=.15,tear=.08,corners=.2,holes=0,folds=(2,2),wr=.4,tape=5,paper='f3efe2',gloss=.6)
# ── litter
def news(c,w,h,seed=1):
    r=np.random.default_rng(seed); c.rect(0,0,w,h,'dfd8c6'); c.text("L’ÉCHO DES FAUBOURGS",w/2,44,'playfairdisplay[',34,'1a1a1a','c',wght=900,fit=w*.9); c.line(14,54,w-14,54,'1a1a1a',1.5); c.text('Mercredi 13 novembre — édition du soir — 7 F',w/2,64,'librebaskerville',7,'1a1a1a','c',wght=500); c.text('LE MÉTRO FERME',w/2,106,'anton',44,'1a1a1a','c',fit=w*.92); c.text('« Restez chez vous » : la capitale coupée en deux',w/2,122,'playfairdisplay-italic',13,'1a1a1a','c',wght=600,fit=w*.9); c.rect(14,132,w*.55,118,'8d877a'); c.c.drawRect(skia.Rect.MakeXYWH(14,132,w*.55,118),c.P(None,shader=c.grad(0,132,0,250,['b9b3a4','3a3833']))); [c.c.drawArc(skia.Rect.MakeXYWH(14+w*.275-q,250-q*1.1,2*q,2.2*q),180,180,False,c.P('1f1d1a',stroke=5)) for q in(30,52,78)]; dots(c,14,132,w*.55,118,3,lambda x,y:.25,'1a1a1a',.7)
    def colm(x,y,ww,n): [c.rect(x,y+i*4.6,ww*(r.uniform(.4,.8) if i%9==8 else 1),2.,'3a3833',a=.75) for i in range(n)]
    colm(20+w*.55,134,w*.39,25); cw=(w-28-20)/4; [colm(14+j*(cw+6.6),260,cw,int((h-275)/4.6)) for j in range(4)]
def sheetA4(c,w,h,seed=0):
    r=np.random.default_rng(seed); c.rect(0,0,w,h,'f0ece0'); c.text(['FICHE DE TRIAGE','ORDRE DE MISSION','RELEVÉ DES ENTRÉES','INVENTAIRE'][seed%4],16,26,'worksans',12,'222222',wght=800); [c.rect(16,44+i*9.5,(w-32)*r.uniform(.3,1),2.4,'444444',a=.8) for i in range(24)]; c.rect(16,h-46,60,28,'444444',stroke=1); r.random()<.8 and hand(c,['MORDU','R.A.S.','ISOLER','†'][seed%4],w*.62,h-26,22,f='permanentmarker',q='b3160f')
def litter(k):
    """loose sheets composited flat with crumple shading and contact shadow"""
    r=rgen(f'lit{k}'); S=[1.2,.9,.7,1.3,.35][k]; N=1024; ppm=N/S; D=dict(rgb=np.zeros((N,N,3),f32),a=np.zeros((N,N),f32),h=np.zeros((N,N),f32)); it=[]
    if k==0: it=[('n',.38,.54,1)]+[('a',.21,.297,i) for i in range(3)]
    elif k==1: it=[('a',.21,.297,i) for i in range(5)]
    elif k==2: it=[('n',.38,.54,2)]
    elif k==3: it=[('n',.38,.54,3),('n',.38,.54,4)]+[('a',.21,.297,i) for i in range(6)]
    else: it=[('t',.066,.030,i) for i in range(16)]
    for kind,w,h,sd in it:
        px=int(w*ppm*1.0)//2*2+2; c=C(w*1000,h*1000,px/(w*1000)); (news(c,w*1000,h*1000,sd) if kind=='n' else sheetA4(c,w*1000,h*1000,sd) if kind=='a' else (c.rect(0,0,66,30,['c9b6d8','e6d9a0','b9d3c4'][sd%3]),c.rect(0,20,66,5,'2b211a'),c.text('LIGNE 0',5,10,'worksans',7,'2a2a3a',wght=800),c.text('CROIX-NOIRE  2e CL.',5,17,'worksans',4.4,'2a2a3a',wght=600))); A=s2l(c.arr()[...,:3]); hh,ww=A.shape[:2]; A=inkage(r,A,ppm,.12,.3,.25+.2*r.random(),grain=.05); hw,cre=wrinkle(r,hh,ww,ppm*.6,1.6 if kind!='t' else .3); cr_=np.zeros((hh,ww),f32)
        if kind!='t': pts=r.random((26,2))*[ww,hh]; i,d1,d2=voronoi(r,hh,ww,pts); tx,ty=r.normal(0,.075,(2,26)); yy,xx=np.mgrid[0:hh,0:ww]; cr_=(((xx-pts[i,0])*tx[i]+(yy-pts[i,1])*ty[i])/ppm).astype(f32); cr_=blur(cr_,.004*ppm)*np.clip(r.random()*1.6,.2,1.3); A=mix(A,hexl('e6dfcc'),np.exp(-(d2-d1)/2.)*.25)
        m=sm(0,.0012,tearmask(r,hh,ww,ppm,.12 if kind!='t' else .0,.35 if kind!='t' else .08,0)); H_=hw*.6+cr_+.0006; th=r.random()*6.28; cx,cy=(N/2+r.normal(0,N*.14),N/2+r.normal(0,N*.14)) if len(it)>1 else (N/2,N/2); ca,sa=np.cos(th),np.sin(th); M=np.array([[ca,sa,0],[-sa,ca,0]]); M[:,2]=[cx,cy]-M[:,:2]@np.array([ww/2,hh/2]); wp=lambda q:cv2.warpAffine(q,M,(N,N),flags=cv2.INTER_LINEAR); a=wp(m); sh=np.clip(np.roll(blur(a,.008*ppm),3,0)-a,0,1)*.65; D['rgb']=mix(D['rgb'],np.zeros(3,f32)+.008,sh*(D['a']>0)*1.); D['rgb']=np.where((D['a']<.02)[...,None],.008,D['rgb']); D['a']=np.maximum(D['a'],sh); D['rgb']=mix(D['rgb'],wp(A),a); D['h']=mix(D['h'],D['h']*.4+wp(H_),a); D['a']=np.maximum(D['a'],a)
    wet=fbm(r,N,N,.2*ppm,5,.55); D['rgb']*=(1-.35*np.clip(wet,0,1.2))[...,None]; save('paper_litter'+(f'_{k}' if k else '') if k<4 else 'tickets',(S,S),D['rgb'],D['a']*edgefade_((N,N),12),h=D['h'],rough=.72-.3*np.clip(wet,0,1),na=D['a'],ns=1.)
def tape_barrier(): # red/white cordon tape strip torn at the ends
    w,h=1.6,.075; c=C(1600,75,.64*1.0,'f1efe8'); [c.poly([(i*130-60,0),(i*130+5,0),(i*130-35,75),(i*130-100,75)],'c4201a') for i in range(15)]; A=c.arr()[...,:3]; printed('tape_cordon',A[:48],(w,.075),fade=.1,yellow=.1,dirt=.3,tear=.2,corners=1.,holes=.05,wr=.8,gloss=.25)
for k in range(len(POST)): globals()[f'poster{k}']=(lambda k:lambda:poster(k))(k); JOBS[f'poster{k}']=(globals()[f'poster{k}'],(),())
for k in range(4): globals()[f'bay{k}']=(lambda k:lambda:bay(k))(k); JOBS[f'bay{k}']=(globals()[f'bay{k}'],(),())
for k in range(8): globals()[f'flyer{k}']=(lambda k:lambda:flyer(k))(k); JOBS[f'flyer{k}']=(globals()[f'flyer{k}'],(),())
for k in range(5): globals()[f'litter{k}']=(lambda k:lambda:litter(k))(k); JOBS[f'litter{k}']=(globals()[f'litter{k}'],(),())
for f in(notices,child,tape_barrier): JOBS[f.__name__]=(f,(),())
if __name__=='__main__':
    if len(sys.argv)>2: # design-only sheet
        from sheet import sheet; sheet([(p[0],(design(p[1],p[2],p[3],480)[...,::-1]*255).astype(np.uint8)) for p in POST]+[(n[0],(design(n[1],n[2],n[3],480)[...,::-1]*255).astype(np.uint8)) for n in NOTICES],CA+'designs.jpg',6,400)
    else: main('prints')
