"""PIL-drawn paper/label textures for litter, ticket, ticket machine. All text is fictional, French."""
import random,math,os,sys
from PIL import Image,ImageDraw,ImageFont,ImageFilter,ImageChops
import numpy as np
ROOT=os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); D=ROOT+'/work/props/art'; os.makedirs(D,exist_ok=True)
S='/System/Library/Fonts/Supplemental/'; H='/System/Library/Fonts/Helvetica.ttc'
def F(n,s):
    p={'times':S+'Times New Roman.ttf','timesb':S+'Times New Roman Bold.ttf','arial':S+'Arial.ttf','arialb':S+'Arial Bold.ttf','black':S+'Arial Black.ttf','narrow':S+'Arial Narrow Bold.ttf','georgia':S+'Georgia Bold.ttf','impact':S+'Impact.ttf','courier':S+'Courier New Bold.ttf','futura':S+'Futura.ttc','din':S+'DIN Condensed Bold.ttf','hand':S+'Bradley Hand Bold.ttf'}[n]
    return ImageFont.truetype(p,s)
rng=random.Random(7); nr=np.random.default_rng(3)
def noise(w,h,o=5,base=4):
    a=np.zeros((h,w),np.float32); amp=1
    for i in range(o):
        k=base*2**i; n=Image.fromarray(np.uint8(nr.random((k,k))*255)).resize((w,h),Image.BICUBIC); a+=np.asarray(n,np.float32)/255*amp; amp*=.55
    a-=a.min(); return a/a.max()
def age(im,yellow=.5,stain=.5,blood=0,crease=1):
    w,h=im.size; a=np.asarray(im.convert('RGB'),np.float32)/255; n=noise(w,h); n2=noise(w,h,6,3)
    a*=1-yellow*np.array([.08,.16,.36])*(.6+.6*n[...,None]); st=np.clip((n2-.55)*4,0,1)*stain; a*=1-st[...,None]*np.array([.35,.45,.6])
    if crease:
        c=np.ones((h,w),np.float32)
        for _ in range(7):
            x0,y0,t=rng.random()*w,rng.random()*h,rng.random()*math.pi; yy,xx=np.mgrid[0:h,0:w]; d=np.abs((xx-x0)*math.sin(t)-(yy-y0)*math.cos(t)); c*=1-.22*np.exp(-d/1.5); c*=1+.05*np.exp(-((d-4)**2)/8)
        a*=c[...,None]
    if blood:
        b=np.clip((noise(w,h,6,4)-(1-blood))*9,0,1)[...,None]; a=a*(1-b)+np.array([.16,.02,.015])*b
    a*=.82; return Image.fromarray(np.uint8(np.clip(a,0,1)*255))
W1='la le les des une dans pour avec contre ville nuit matin autorités quartier population évacuation lignes station service fermeture préfecture couvre-feu hôpital témoins fumée tunnel quai silence origine inconnue contagion morsure fièvre blessés secours armée barrage pont fleuve ravitaillement eau courant coupure écoles rumeur appel calme consigne familles disparus attente trains voyageurs'.split()
def col(d,x,y,w,h,fs,fill=(40,38,36)):
    f=F('times',fs); 
    while h>fs:
        l=''
        while d.textlength(l,font=f)<w-fs*2.5: l+=rng.choice(W1)+' '
        d.text((x,y),l,font=f,fill=fill); y+=int(fs*1.12); h-=int(fs*1.12)
def photo(w,h):
    a=noise(w,h,6,3); g=np.linspace(.9,.35,h)[:,None]; a=a*.5+g*.5; im=Image.fromarray(np.uint8(a*200)); d=ImageDraw.Draw(im)
    for _ in range(9): x=rng.randrange(w); hh=rng.randrange(h//4,int(h*.7)); ww=rng.randrange(w//14,w//6); d.rectangle((x,h-hh,x+ww,h),fill=rng.randrange(20,90))
    return im.filter(ImageFilter.GaussianBlur(1.2)).convert('RGB')
def news(w,h,title,head,sub,front=True):
    im=Image.new('RGB',(w,h),(226,222,212)); d=ImageDraw.Draw(im); y=14
    if front:
        ts=int(w*.115)
        while d.textlength(title,font=F('timesb',ts))>w-24: ts-=1
        d.text((w/2,y),title,font=F('timesb',ts),fill=(20,20,20),anchor='ma'); y+=int(w*.14); d.line((12,y,w-12,y),fill=(30,30,30),width=2); d.text((14,y+3),'ÉDITION SPÉCIALE',font=F('arialb',int(w*.024)),fill=(30,30,30)); d.text((w-14,y+3),'N° 11 407',font=F('arial',int(w*.024)),fill=(30,30,30),anchor='ra'); y+=int(w*.04); d.line((12,y,w-12,y),fill=(30,30,30),width=1); y+=8
    for l in head: d.text((w/2,y),l,font=F('georgia',int(w*.078)),fill=(15,15,15),anchor='ma'); y+=int(w*.09)
    d.text((w/2,y),sub,font=F('times',int(w*.036)),fill=(30,30,30),anchor='ma'); y+=int(w*.055)
    ph=int(h*.28); im.paste(photo(int(w*.62),ph),(14,y)); col(d,int(w*.62)+24,y,w-int(w*.62)-34,ph,int(w*.021)); y+=ph+8
    n=4; cw=(w-28)//n
    for i in range(n): col(d,14+i*cw,y,cw-10,h-y-14,int(w*.021)); i and d.line((14+i*cw-6,y,14+i*cw-6,h-14),fill=(120,118,112))
    return im
def leaflet(w,h,bg,lines,fg=(20,20,20),band=None):
    im=Image.new('RGB',(w,h),bg); d=ImageDraw.Draw(im); y=int(h*.05)
    if band: d.rectangle((0,0,w,int(h*.17)),fill=band[0]); d.text((w/2,h*.085),band[1],font=F('narrow',int(w*.13)),fill=(245,245,240),anchor='mm'); y=int(h*.2)
    for t,f,s in lines:
        if t=='~': col(d,int(w*.08),y,int(w*.84),int(h*s),int(w*.034),fg); y+=int(h*s)+6; continue
        d.text((w/2,y),t,font=F(f,int(w*s)),fill=fg,anchor='ma'); y+=int(w*s*1.2)
    return im
def ticket_small(w,h):
    im=Image.new('RGB',(w,h),(228,196,108)); d=ImageDraw.Draw(im); d.rectangle((0,int(h*.42),w,int(h*.58)),fill=(70,45,30)); d.text((w*.06,h*.05),'MÉTRO',font=F('arialb',int(h*.3)),fill=(40,30,60)); d.text((w*.94,h*.05),'2e CL.',font=F('arialb',int(h*.24)),fill=(40,30,60),anchor='ra'); d.text((w*.06,h*.66),'VALABLE 1 TRAJET  04387',font=F('courier',int(h*.2)),fill=(40,30,60)); return im
def paper_atlas():
    A=Image.new('RGB',(1024,1024),(200,196,186)); R={}
    def put(n,im,x,y): A.paste(im,(x,y)); R[n]=(x,y,*im.size)
    put('news_a',age(news(360,500,'LA GAZETTE DU SOIR',['NE DESCENDEZ PLUS','DANS LE MÉTRO'],'La ligne 0 fermée « jusqu’à nouvel ordre »'),.6,.5),0,0)
    put('news_b',age(news(360,500,'L’ÉCHO DE LA CAPITALE',['PARIS SE VIDE'],'Les gares prises d’assaut, les ponts bouclés cette nuit'),.5,.6,.28),364,0)
    put('news_c',age(news(292,400,'',['LES HÔPITAUX','NE RÉPONDENT PLUS'],'Témoignages, page 4',False),.7,.6),728,0)
    put('evac',age(leaflet(250,354,(236,226,190),[('CONSIGNES À LA POPULATION','arialb',.055),('~',0,.18),('N’APPORTEZ QU’UN BAGAGE','arialb',.06),('~',0,.14),('GARDEZ LE SILENCE','narrow',.095),('~',0,.12)],(25,20,20),((160,28,24),'ÉVACUATION')),.3,.5),0,504)
    put('evac_b',age(leaflet(250,354,(205,220,226),[('POINT DE TRI MÉDICAL','arialb',.07),('STATION CROIX-NOIRE','arialb',.06),('~',0,.2),('FIÈVRE ? MORSURE ?','narrow',.1),('SIGNALEZ-VOUS','narrow',.12),('~',0,.12)],(20,30,50)),.35,.6,.3),254,504)
    put('disparu',age(leaflet(220,310,(238,236,230),[('DISPARU','narrow',.2),('~',0,.001),('Vu pour la dernière fois','arial',.06),('station Croix-Noire','arial',.06),('le 14, vers 22 h','arial',.06),('~',0,.3),('MERCI D’APPELER','arialb',.07)]),.3,.4),508,504)
    put('form',age(leaflet(220,310,(230,230,224),[('FICHE DE TRI','arialb',.09),('~',0,.6)]),.25,.4,.3),732,504)
    for i in range(6): put(f'tk{i}',age(ticket_small(132,64),.2,.5,.2 if i==3 else 0,0),508+(i%3)*136,820+(i//3)*68)
    put('blank',age(Image.new('RGB',(100,300),(222,219,210)),.4,.5),924,820-0) if 0 else put('blank',age(Image.new('RGB',(104,190),(222,219,210)),.4,.5),918,820)
    put('card',age(Image.new('RGB',(500,150),(168,132,92)),.2,.6),0,864)
    A.save(D+'/paper.png'); import json; json.dump(R,open(D+'/paper.json','w'))
def ticket_big():
    """1970s style oversized ticket, front/back 1024x~470 each stacked in 1024²"""
    w,h=1024,500; Y=(233,193,92); INK=(52,36,66); im=Image.new('RGB',(1024,1024),Y); d=ImageDraw.Draw(im)
    d.text((44,26),'MÉTRO',font=F('futura',150),fill=INK); d.text((w-44,40),'2e classe',font=F('futura',62),fill=INK,anchor='ra'); d.text((w-44,112),'SÉRIE  M 407',font=F('courier',40),fill=INK,anchor='ra')
    d.rectangle((0,206,w,296),fill=(74,44,30)); [d.line((x,206,x+3,296),fill=(88,56,40)) for x in range(0,w,9)]
    d.text((44,318),'VALABLE POUR UN SEUL TRAJET',font=F('arialb',42),fill=INK); d.text((44,372),'À conserver jusqu’à la sortie',font=F('arial',36),fill=INK); d.text((44,430),'0 4 3 8 7 1',font=F('courier',50),fill=(150,30,26)); d.text((w-44,420),'LIGNE 0',font=F('arialb',58),fill=INK,anchor='ra')
    o=h+12; 
    for i in range(-10,30): d.line((i*60,o,i*60+h,o+h),fill=(224,180,78),width=16)
    d.text((w/2,o+70),'CROIX-NOIRE',font=F('futura',110),fill=INK,anchor='ma'); d.text((w/2,o+230),'DERNIER ARRÊT',font=F('futura',72),fill=(150,30,26),anchor='ma'); d.rectangle((60,o+340,w-60,o+344),fill=INK); d.text((w/2,o+365),'Tout voyageur sans titre valable est passible d’une amende',font=F('arial',30),fill=INK,anchor='ma')
    a=np.asarray(im,np.float32)/255; n=noise(1024,1024,6,4)[...,None]; a*=1-np.clip((n-.55)*2,0,1)*np.array([.18,.25,.35]); a*=1-.06*noise(1024,1024,4,64)[...,None]; Image.fromarray(np.uint8(np.clip(a,0,1)*255)).save(D+'/ticket.png')
def machine():
    """ticket vending machine front 512x1024 colour + emissive-free"""
    w,h=1024,2048; im=Image.new('RGB',(w,h),(176,160,122)); d=ImageDraw.Draw(im)
    d.rectangle((0,0,w,250),fill=(28,58,104)); d.text((w/2,125),'BILLETS',font=F('futura',170),fill=(235,232,220),anchor='mm')
    d.rectangle((90,330,600,760),fill=(38,40,42)); d.rectangle((112,352,578,738),fill=(14,22,20)); d.text((345,470),'HORS',font=F('din',120),fill=(40,70,56),anchor='mm'); d.text((345,600),'SERVICE',font=F('din',120),fill=(40,70,56),anchor='mm')
    for i in range(4):
        y=350+i*100; d.rounded_rectangle((660,y,930,y+76),12,fill=(210,205,190),outline=(60,58,52),width=4); d.text((795,y+38),['PLEIN TARIF','RÉDUIT','CARNET 10','ANNULER'][i],font=F('arialb',34),fill=(140,28,24) if i==3 else (30,34,60),anchor='mm')
    d.rounded_rectangle((90,820,420,1090),10,fill=(70,72,74)); d.text((255,850),'PIÈCES',font=F('arialb',40),fill=(225,222,210),anchor='mm'); d.rectangle((235,900,275,1050),fill=(8,8,8))
    d.rounded_rectangle((480,820,930,1090),10,fill=(70,72,74)); d.text((705,850),'CARTE',font=F('arialb',40),fill=(225,222,210),anchor='mm'); d.rectangle((560,960,850,985),fill=(8,8,8))
    d.text((90,1130),'1  Choisissez votre billet    2  Payez    3  Retirez',font=F('arialb',34),fill=(40,44,70))
    d.rounded_rectangle((180,1210,840,1450),16,fill=(18,18,18)); d.text((w/2,1490),'BILLETS ET MONNAIE',font=F('arialb',44),fill=(40,44,70),anchor='ma')
    d.line((40,1600,w-40,1600),fill=(90,80,60),width=6); d.rectangle((40,1620,w-40,h-60),outline=(120,108,82),width=6)
    d.ellipse((880,1780,930,1830),fill=(50,50,50))
    a=np.asarray(im,np.float32)/255; n=noise(w,h,7,4)[...,None]; n2=noise(w,h,7,24)[...,None]; a*=1-np.clip((n-.4)*1.6,0,1)*np.array([.35,.42,.5]); r=np.clip((n2*.6+n*.4-.66)*14,0,1)*np.linspace(.25,1,h)[:,None,None]; a=a*(1-r)+np.array([.2,.09,.045])*(.6+.6*n2)*r; Image.fromarray(np.uint8(np.clip(a,0,1)*255)).save(D+'/machine.png')
def tape():
    im=Image.new('RGB',(512,64),(222,218,210)); d=ImageDraw.Draw(im); 
    for i in range(-1,9): d.polygon([(i*64*2,0),(i*128+64,0),(i*128+32,64),(i*128-32,64)],fill=(170,26,22))
    age(im,.2,.6,0,1).save(D+'/tape.png')
def cloth_blood(n,seed,amount,base=(188,184,172)):
    global nr; nr=np.random.default_rng(seed); w=1024; a=np.ones((w,w,3),np.float32)*np.array(base)/255; n1=noise(w,w,7,4); n2=noise(w,w,7,6); a*=1-np.clip(n1-.35,0,1)[...,None]*np.array([.25,.33,.45])
    yy,xx=np.mgrid[0:w,0:w]/w; f=np.zeros((w,w),np.float32)
    for cx,cy,r in [(.5,.74,.11),(.44,.52,.13),(.6,.4,.06),(.52,.2,.05)][:amount]: f=np.maximum(f,1-np.hypot(xx-cx,(yy-cy)*1.2)/r*(.75+.9*(n2-.5)))
    core=np.clip(f*3,0,1)[...,None]; halo=np.clip(f*2.2+.55,0,1)[...,None]*.6; a=a*(1-halo)+np.array([.32,.14,.07])*halo; a=a*(1-core)+np.array([.12,.018,.012])*(.7+.6*n2[...,None])*core
    Image.fromarray(np.uint8(np.clip(a,0,1)*255)).save(f'{D}/{n}.png')
if __name__=='__main__': paper_atlas(); ticket_big(); machine(); tape(); cloth_blood('sheet_a',5,3); cloth_blood('sheet_b',9,4,(170,172,170))
