"""casings + grenade small GLBs"""
import os,sys; sys.path.insert(0,os.path.dirname(__file__)); import subprocess,numpy as np; from build import Writer; from shapes import *
def out(name,prims,mats):
    w=Writer(); M={k:w.mat(k,**v) for k,v in mats.items()}; r=w.node('root'); w.node(name,r,mesh=w.mesh(name,prims,M)); w.save(f'work/weapons/{name}.glb'); subprocess.run(['work/venv/bin/python','-I','tools/pack.py',f'work/weapons/{name}.glb',f'public/assets/weapons/{name}.glb'],check=True)
brass=dict(color=[.78,.55,.24,1],metal=1.,rough=.27,extras=dict(surface='metal',detail=True,grime=.2)); inner=dict(color=[.05,.045,.04,1],metal=.3,rough=.8); steel=dict(color=[.33,.29,.2,1],metal=.9,rough=.42,extras=dict(surface='metal',detail=True)); red=dict(color=[.30,.018,.014,1],metal=0.,rough=.38,extras=dict(surface='plastic',detail=True,grime=.3))
def case(L,r,neck=None):
    n=neck or [(L/2-.0002,r*.985)]; e=n[-1]; o=[(-L/2,0),(-L/2,r*.3),(-L/2+.0004,r*.32),(-L/2,r*.36),(-L/2,r*.93),(-L/2+.0004,r),(-L/2+.0011,r),(-L/2+.0014,r*.86),(-L/2+.0022,r*.86),(-L/2+.0028,r*.985)]+n+[(e[0]+.0001,e[1]*.95)]; a=lathe(o,'brass',24); b=lathe([(-L/2+.004,0),(-L/2+.004,e[1]*.9),(e[0]+.0001,e[1]*.95)],'inner',24); b['N']*=-1; return [a,fixwind(b)]
out('casing_pistol',case(.0191,.00496),dict(brass=brass,inner=inner))
out('casing_rifle',case(.0395,.005,[(.0075,.0046),(.0115,.0031),(.0197,.0031)]),dict(brass=steel,inner=inner))
L=.067;R=.0102; out('casing_shell',[lathe([(-L/2,0),(-L/2,R*1.06),(-L/2+.0006,R*1.1),(-L/2+.0014,R*1.1),(-L/2+.0018,R),(-L/2+.0155,R),(-L/2+.0157,R*.99)],'brass',28),lathe([(-L/2+.0155,R*.985),(L/2-.004,R*.985),(L/2-.0014,R*.93),(L/2-.0004,R*.80)],'red',28),xf(lathe([(L/2-.007,0),(L/2-.006,R*.72),(L/2-.0004,R*.80)],'inner',28),None)],dict(brass=brass,red=red,inner=inner))
od=dict(color=[.026,.030,.016,1],metal=0.,rough=.62,extras=dict(surface='metal',detail=True,grime=.15)); met=dict(color=[.20,.19,.17,1],metal=1.,rough=.5,extras=dict(surface='metal',detail=True,grime=.2)); yel=dict(color=[.45,.29,.02,1],metal=0.,rough=.6)
z=np.linspace(-.036,.030,22); body=[(-.0375,0),(-.0375,.012)]+[(a,.0285*max(0,1-abs((a+.003)/.0365)**2.6)**.42+(.0 if i%3 else -.0009)+.004) for i,a in enumerate(z)]+[(.033,.011),(.035,.011)]
fz=[lathe(body,'od',36,35),lathe([(.0345,0),(.0345,.0095),(.037,.0105),(.047,.0105),(.049,.009),(.049,0)],'met',24),lathe([(.0302,.0165),(.0322,.0135)],'yel',30)]
fz+=[xf(box(.012,.0022,.062,.0009,'met'),rx(9),(0,.0275,.017)),xf(box(.012,.016,.003,.001,'met'),None,(0,.019,.0475))]
t=np.linspace(0,2*np.pi,30); ring=[]; 
for a,b in zip(t[:-1],t[1:]): ring.append(xf(box(.0013,.0013,.0030,.0005,'met'),ry(90)@rx(np.degrees((a+b)/2)),(.0125,.013*np.cos((a+b)/2)-.004,.046+.013*np.sin((a+b)/2)-.013)))
def grp(ps): d={}; [d.setdefault(p['mat'],[]).append(p) for p in ps]; return [merge(v) for v in d.values()]
out('grenade',grp(fz+ring),dict(od=od,met=met,yel=yel))
