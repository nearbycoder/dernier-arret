"""Weapon lights, optics and marker nodes. All coordinates in root space (metres, origin = trigger on the bore axis, -Z forward)."""
import numpy as np; from shapes import *
MARK={ # muzzle z/y come from the mesh; the rest measured on the ortho sheets
 'pistol':dict(eject=(.012,.034,-.008),sight=(0,.0435,.07),light=(0,-.0002,-.0765),kind='rail'),
 'shotgun':dict(eject=(.018,.058,-.11),sight=(0,.0935,-.19),light=(.029,.046,-.565),kind='clamp',ax=(0,.060)),
 'smg':dict(eject=(.016,.057,-.072),sight=(0,.1035,.065),light=(.0315,.058,-.205),kind='offset',ax=(0,.060),dot=dict(z=.043,r=.0085)),
 'rifle':dict(eject=(.014,.064,-.105),sight=(0,.0945,-.14),light=(.0285,.047,-.395),kind='clamp',ax=(0,.048)),
}
def torch(L,rh,rb):
    """scout-type light, lens facing -Z, origin at lens. rh head radius, rb body radius"""
    H=[(-.0004,rh*.80),(-.0006,rh*.985),(.0004,rh),(.0045,rh),(.005,rh*.96),(.0062,rh*.96),(.0068,rh)]+knurl(.009,.015,rh,5,.0005)+[(.0165,rh),(.021,rb*1.06),(.0215,rb)]+[(L*.45,rb),(L*.455,rb*.95),(L*.475,rb*.95),(L*.48,rb)]+knurl(L*.62,L*.88,rb,12,.00035)+[(L*.9,rb),(L*.905,rb*1.05),(L-.0012,rb*1.05),(L,rb*.95),(L,0)]
    bez=[(.0052,0),(.0035,rh*.42),(-.0002,rh*.78),(-.0004,rh*.80)]  # reflector bowl
    body=lathe(H,'attach',44); bowl=lathe(bez[::1],'reflector',36,60,0.); bowl['N']*=-1; bowl=fixwind(bowl); lens=lathe([(.0006,0),(.0002,rh*.45),(.0008,rh*.79)],'lampglass',36,60,0); lens['N']=np.tile([0,0,-1.],(len(lens['P']),1)); return body,bowl,fixwind(lens)
def apply(wid,w,mats,pr,restgun,O):
    m=MARK[wid]; mats['attach']=w.mat('attach',color=[.022,.023,.025,1],metal=.55,rough=.52,extras=dict(surface='metal',kind='default',detail=True,wetness=.1,grime=.35)); mats['reflector']=w.mat('reflector',color=[.75,.75,.74,1],metal=1.,rough=.18,extras=dict(surface='metal'))
    mats['lampglass']=w.mat('lampglass',color=[.9,.9,.88,1],metal=0.,rough=.05,emissive=[60,57,52],extras=dict(surface='glass',kind='emissive')); mats['reddot']=w.mat('reddot',color=[0,0,0,1],metal=0.,rough=.5,emissive=[26,1.1,.5],extras=dict(kind='emissive')); mats['lensglass']=w.mat('lensglass',color=[.25,.33,.36,.10],metal=0.,rough=.04,alphaMode='BLEND',extras=dict(surface='glass',kind='glass'))
    Li=np.array(m['light'],float); parts=[]; tail=None
    if m['kind']=='rail':  # compact pistol light clamped on the dust-cover rail
        b,bo,le=torch(.03,.0118,.0108); parts+=[xf(b,None,Li+[0,0,-.0235]),]; parts.append(xf(box(.024,.0245,.036,.003,'attach'),None,Li+[0,.0005,.0165])); parts.append(xf(box(.0275,.008,.03,.0016,'attach'),None,Li+[0,.0125,.012]))
        for s in(-1,1): parts.append(xf(box(.004,.010,.011,.0015,'attach'),rz(12*s),Li+[s*.0125,-.001,.036]))
        parts.append(xf(lathe([(0,0),(0,.0034),(.0006,.004),(.003,.004),(.0034,.0034),(.0034,0)],'attach',20),ry(90),Li+[.0132,.0122,.008])); lens=Li+[0,0,-.0235]
    else:
        L=.092 if wid!='smg' else .078; b,bo,le=torch(L,.0132,.0102); parts.append(xf(b,None,Li)); lens=Li; ax=np.array([*m['ax'],0.]); d=ax-[Li[0],Li[1],0]; ang=np.degrees(np.arctan2(d[1],d[0])); dist=np.linalg.norm(d)
        for z in((.031,.052) if m['kind']=='clamp' else (.036,)):
            c=(Li+[*(d[:2]*.5),z]); parts.append(xf(box(dist*.85,.011,.012 if m['kind']=='clamp' else .03,.0022,'attach'),rz(ang),c)); parts.append(xf(lathe([(-.005,.0125),(-.0045,.0131),(.0045,.0131),(.005,.0125)],'attach',32),None,Li+[0,0,z]))
            if m['kind']=='clamp': R=.0128 if wid=='rifle' else .0138; parts.append(xf(lathe([(-.0058,R-.0006),(-.005,R),(.005,R),(.0058,R-.0006)],'attach',36),None,[*m['ax'],Li[2]+z]))
            q=np.array([np.cos(np.radians(ang+90)),np.sin(np.radians(ang+90)),0]); parts.append(xf(lathe([(0,0),(0,.0026),(.0005,.0031),(.0028,.0031),(.0033,.0025),(.0033,0)],'attach',18),(rx(-90) if abs(q[1])>.7 else ry(90)),c+q*.0045))
    off=np.array([restgun['gun'][0,3],restgun['gun'][1,3],restgun['gun'][2,3]]); Rg=restgun['gun'][:3,:3]; tog=lambda p:xf(xf(p,None,-off),Rg.T)
    pr.extend([tog(p) for p in parts]); pr.append(tog(xf(bo,None,lens)))
    root=np.concatenate([p['P'] for p in pr if p['mat']=='gun'])@Rg.T+off; tip=root[root[:,2]<root[:,2].min()+.006]; mz=(tip.min(0)+tip.max(0))/2; out={'muzzle':(mz[0],mz[1],root[:,2].min()-.002),'eject':m['eject'],'light':tuple(lens+[0,0,-.004]),'sight':m['sight'],'mag_well':(0,0,-.06)}
    E={}
    for k,v in out.items(): M=np.eye(4); M[:3,3]=Rg.T@(np.array(v)-off); M[:3,:3]=Rg.T; E[k]=M
    def child(name,p,at): # separate node so the runtime can switch / move it
        M=np.eye(4); M[:3,:3]=Rg.T; M[:3,3]=Rg.T@(np.array(at)-off); return name,p,M
    kids=[child('lamp',le,lens)]
    if 'dot' in m:
        s=m['sight']; kids.append(child('dot',merge([lathe([(0,0),(0,.00055)],'reddot',14),xf(lathe([(0,0),(0,.00055)],'reddot',14),ry(180))]),(s[0],s[1],m['dot']['z'])))
        gl=lathe([(0,0),(.0006,m['dot']['r']*.6),(.0012,m['dot']['r']*1.12)],'lensglass',28,60,0); pr.append(tog(xf(gl,None,(s[0],s[1],m['dot']['z']-.004))))
    return E,kids,{k:[round(float(x),5) for x in v] for k,v in out.items()},m.get('dot')
