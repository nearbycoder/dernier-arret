"""geometry → work/level/geo.pkl + packed GLBs. usage: build.py [--nopack] [--noao]"""
import sys,time,pickle; import numpy as np
from lib import *; from layout import *; from mound import mound; from lib import _h
t0=time.time(); B=Builder(); rng=np.random.default_rng(11); U=lambda a,b:rng.uniform(a,b)
def S(m): return MATS[m]['scale']
def zchunk(z): return np.clip(((np.asarray(z)+38)//12.667).astype(int),0,5)
# ── generic tiled surface ────────────────────────────────────────────────
def tilewall(gfn,mp,L,t0,t1,void,miss,bands=None,rows=None,dens=1.,chunk=12.667,side=3,layers=True,grimefn=None,seed=0):
    nr=int(round(L/.075)); rh=L/nr; nc=int(round((t1-t0)/.075)); r=np.arange(nr); g=np.random.default_rng(seed+5)
    # half-cell occupancy: 0 tile 1 missing 2 void
    rr=np.repeat(r,nc//2+2); kk=np.tile(np.arange(nc//2+2),nr); j0=2*kk-(rr%2); j1=j0+2; ok=(j1>0)&(j0<nc); rr,j0,j1=rr[ok],np.clip(j0[ok],0,nc),np.clip(j1[ok],0,nc)
    hv=[void((rr+.5)*rh,t0+(j+.5)*.075,mp((rr+.5)*rh,t0+(j+.5)*.075)[0],0) for j in(j0,j1-1)]; full_=j1-j0==2; j0,j1=j0+(full_&hv[0]&~hv[1]),j1-(full_&hv[1]&~hv[0])   # cut bricks at jambs instead of letting half of one poke through the frame
    sc,tc=(rr+.5)*rh,t0+(j0+j1)*.0375; P,N=mp(sc,tc); vd=void(sc,tc,P,0); ms=(~vd)&miss(sc,tc,P); st=np.where(vd,2,np.where(ms,1,0)); occ=np.full((nr,nc),2,np.int8)
    for q in(0,1): j=j0+q; m=j<j1; occ[rr[m],j[m]]=st[m]
    if bands is None: bands={}
    oc=np.pad(occ,1,constant_values=0); R_,J0,J1=rr+1,j0+1,j1; mL,mR=(oc[R_,J0-1]==1),(oc[R_,J1+1]==1); mU,mD=(oc[R_+1,J0]==1)|(oc[R_+1,J1]==1),(oc[R_-1,J0]==1)|(oc[R_-1,J1]==1); dv=np.stack([mR*1.-mL,mU*1.-mD],-1); edge=(st==0)&(mL|mR|mU|mD); fr=g.random(len(rr)); brk=edge&(fr<.62)&(j1-j0==2); loose=edge&(fr>.955)&(j1-j0==2); kp=(st==1)&(g.random(len(rr))<.012)&(j1-j0==2)&layers   # lone survivors
    loose|=kp; brk&=layers; loose&=layers; TB=np.where(brk|loose)[0]; st=np.where(brk|loose,1,st)
    for q in(0,1): j=j0+q; m=(j<j1)&(brk|loose); occ[rr[m],j[m]]=1
    pres=st==0; kidx=(j0+(rr%2))//2; pair=np.zeros(len(rr),bool); nxt=np.r_[(rr[1:]==rr[:-1])&pres[1:]&pres[:-1],False]; pair=nxt&(kidx%2==0); second=np.r_[False,pair[:-1]]
    em=pres&~second; e1=np.where(pair,np.r_[j1[1:],0],j1)[em]; e0=j0[em]; er=rr[em]; n=len(er); full=(e1-e0)
    s0,s1=er*rh,(er+1)*rh; a,b=t0+e0*.075,t0+e1*.075; ch=np.clip(((a+b)/2-t0)//chunk,0,max(0,np.ceil((t1-t0)/chunk)-1)).astype(int); sd=np.minimum((er*side)//nr,side-1)
    sm,tm=(s0+s1)/2,(a+b)/2; Pm,_=mp(sm,tm); gr=(fbm(Pm*[1,1,1],.35,4,seed+1)-.5)*1.5+.35 if grimefn is None else grimefn(sm,tm,Pm); gr=gr+g.uniform(-.08,.08,n)
    zone=np.where(gr<.45,g.integers(0,8,n),np.where(gr<.72,g.integers(5,10,n),g.integers(8,12,n))); near=np.zeros((nr+2,nc+2),bool); near[1:-1,1:-1]=occ==1; nb=near.copy()
    for _ in range(2): nb=nb|np.roll(nb,1,0)|np.roll(nb,-1,0)|np.roll(nb,1,1)|np.roll(nb,-1,1)
    dm=nb[er+1,np.minimum(e0,nc-1)+1]|(g.random(n)<.035); zone=np.where(dm,np.where(gr<.6,g.integers(12,15,n),15),zone); u0=(g.integers(0,8,n)+np.where((e0==0)&(full%2==1),.5,0))/8.; mat=np.zeros(n,int)
    for (r0,r1),z in bands.items(): q=(er>=r0)&(er<r1); mat[q]=1; zone[q]=np.where(dm[q],z[1],g.integers(z[0],z[1],q.sum()))
    CH={}
    for c in np.unique(ch):
        for d in range(side):
            for mt in(0,1):
                q=np.where((ch==c)&(sd==d)&(mat==mt))[0]
                if not len(q): continue
                ss=np.stack([s0[q],s0[q],s1[q],s1[q]],1); tt=np.stack([a[q],b[q],b[q],a[q]],1); P,N=mp(ss,tt); us=np.stack([u0[q],u0[q]+full[q]/16,u0[q]+full[q]/16,u0[q]],1); vs=np.stack([zone[q],zone[q],zone[q]+1,zone[q]+1],1)/16.
                LM=np.stack([tt-tt.min(),ss-ss.min()],-1); m=len(q); i=np.arange(m)[:,None]*4; F=np.r_[i+[[0,1,2]],i+[[0,2,3]]]
                CH[c,d]=(B.raw('trim' if mt else 'tile',P,F,np.stack([us,vs],-1),LM,LM.reshape(-1,2).max(0),N=N,group=gfn(c,d),dens=dens),tt.min(),ss.min()) if mt==0 or (c,d) not in CH else (CH[c,d] if B.raw('trim',P,F,np.stack([us,vs],-1),LM,LM.reshape(-1,2).max(0),N=N,group=gfn(c,d),dens=dens) is not None else 0)
    broken_tiles(TB,rr,j0,j1,dv,loose,rh,nr,side,chunk,t0,t1,mp,CH,gfn,g)
    if not layers or not (occ==1).any(): return occ
    # tile edge skirts
    for ax in(0,1):
        o=np.pad(occ,1,constant_values=2)
        for sg in(-1,1):
            sh=np.roll(o,-sg,ax)[1:-1,1:-1]; ri,ci=np.where((occ==0)&(sh==1)); 
            if not len(ri): continue
            if ax==0: ed=(ri+(sg>0))*rh; p=[(ed,t0+ci*.075),(ed,t0+(ci+1)*.075)]
            else: ed=t0+(ci+(sg>0))*.075; p=[(ri*rh,ed),((ri+1)*rh,ed)]
            pts=[mp(*x) for x in p]; dp=.027; P=np.stack([pts[0][0],pts[1][0],pts[1][0]-pts[1][1]*dp,pts[0][0]-pts[0][1]*dp],1); dirn=(mp(ed+sg*.01,p[0][1])[0]-mp(ed,p[0][1])[0]) if ax==0 else (mp(p[0][0],ed+sg*.01)[0]-mp(p[0][0],ed)[0]); N=np.repeat(norm(dirn)[:,None],4,1)
            for c in np.unique(np.clip(ci*.075//chunk,0,99).astype(int)):
                q=np.clip(ci*.075//chunk,0,99).astype(int)==c; k=q.sum(); i=np.arange(k)[:,None]*4; uv=np.stack([P[q][...,2]*3+P[q][...,0],P[q][...,1]*3+np.array([0,0,.03,.03])],-1); sq=np.stack([p[0][0][q],p[1][0][q],p[1][0][q],p[0][0][q]],1)+(sg*np.array([.0,.0,.03,.03]) if ax==0 else 0); tq=np.stack([p[0][1][q],p[1][1][q],p[1][1][q],p[0][1][q]],1)+(sg*np.array([.0,.0,.03,.03]) if ax==1 else 0)
                dd=np.minimum(ri[q]*side//nr,side-1)
                for d in np.unique(dd):
                    if (c,d) not in CH: continue
                    z=dd==d; ch_,tm,sm_=CH[c,d]; kz=z.sum(); i=np.arange(kz)[:,None]*4; lm=np.stack([tq[z]-tm,sq[z]-sm_],-1); B.raw('biscuit',P[q][z],np.r_[i+[[0,1,2]],i+[[0,2,3]]],uv[z],lm,None,N=N[q][z],group=gfn(c,d),share=ch_)
    # render coat (fine displaced grid) and brick behind
    m1=occ==1; mm=m1.copy()
    for _ in range(2): mm=mm|np.roll(mm,1,0)|np.roll(mm,-1,0)|np.roll(mm,1,1)|np.roll(mm,-1,1)
    mm&=occ!=2 if False else True
    for c in range(int(np.ceil((t1-t0)/chunk))):
        for d in range(side):
            r0,r1=nr*d//side,nr*(d+1)//side; c0,c1=int(round(c*chunk/.075)),min(nc,int(round((c+1)*chunk/.075))); K=mm[r0:r1,c0:c1]
            if not K.any(): continue
            sg,tg=np.meshgrid(np.arange(r0,r1+1)*rh,t0+np.arange(c0,c1+1)*.075,indexing='ij'); P,N=mp(sg,tg); bn=sstep(.57,.62,fbm(P,.8,4,seed+9)*.72+fbm(P,3.,3,seed+4)*.28+.01); dp=.016+.010*fbm(P,5,3,seed+3)+.055*bn; vc=void((sg[:-1,:-1]+sg[1:,1:])/2,(tg[:-1,:-1]+tg[1:,1:])/2,(P[:-1,:-1]+P[1:,1:])/2,1); K=K&~vc
            o1=np.pad(occ==1,1)[r0:r1+2,c0:c1+2].astype(float); cv=(o1[:-1,:-1]+o1[1:,:-1]+o1[:-1,1:]+o1[1:,1:])/4; M=np.stack([.15+.75*(1-cv)+.25*bn,0*cv,0*cv],-1)
            B.grid('mortar',P-N*dp[...,None],np.stack([np.broadcast_to((np.arange(c0,c1+1))/16.,tg.shape),np.broadcast_to(np.arange(r0,r1+1)[:,None]/16.,tg.shape)],-1),keep=K,group=gfn(c,d),dens=dens*.6,flip=gridflip(P,N),M=M)
            K2=K&((bn[:-1,:-1]+bn[1:,1:]+bn[:-1,1:]+bn[1:,:-1])>.02)
            for _ in range(2): K2=K2|np.roll(K2,1,0)|np.roll(K2,-1,0)|np.roll(K2,1,1)|np.roll(K2,-1,1)
            K2&=~vc
            if K2.any(): B.grid('brick',P-N*(.052+.012*fbm(P,7,2,3))[...,None],np.stack([tg,sg],-1)/S('brick'),keep=K2,group=gfn(c,d),dens=dens*.5,flip=gridflip(P,N))
    return occ
def broken_tiles(TB,rr,j0,j1,dv,loose,rh,nr,side,chunk,t0,t1,mp,CH,gfn,g):
    acc={}
    for i in TB:
        r,a,b=rr[i],j0[i],j1[i]; w=(b-a)*.075; c=int(np.clip((a+b)*.0375//chunk,0,max(0,np.ceil((t1-t0)/chunk)-1))); d=min(r*side//nr,side-1)
        if (c,d) not in CH: continue
        ta,sa=t0+a*.075,r*rh; q=np.array([[0,0],[w,0],[w,rh],[0,rh]]); cut=np.zeros(4,bool); uo,vo=g.integers(0,8)/8.,g.integers(12,16)/16. if g.random()<.6 else g.integers(3,9)/16.
        n_=dv[i]*[1.,.8]+g.normal(size=2)*.55; n_/=np.linalg.norm(n_)+1e-6; off=g.uniform(-.030,.038) if not loose[i] else 9.
        s_=(q-[w/2,rh/2])@n_-off; out=[]; cf=[]
        for k in range(4):
            p0,p1,s0_,s1_=q[k],q[(k+1)%4],s_[k],s_[(k+1)%4]
            if s0_<=0: out.append(p0); cf.append(False)
            if (s0_<0)!=(s1_<0):
                x=p0+(p1-p0)*s0_/(s0_-s1_); out.append(x); cf.append(s0_<0)   # leaving → next edge is the cut
        if len(out)<3: continue
        P2=[];C2=[]
        for k in range(len(out)):
            P2.append(out[k]); C2.append(cf[k])
            if cf[k]:
                e=out[(k+1)%len(out)]-out[k]; L=np.linalg.norm(e); m=max(1,int(L/.022))
                for z in range(1,m): P2.append(out[k]+e*(z/m+g.uniform(-.2,.2)/m)+n_*g.uniform(-.0075,.0045)); C2.append(True)
        q=np.clip(np.array(P2),0,[w,rh]); m=len(q); S,T=sa+q[:,1],ta+q[:,0]; P,N=mp(S,T); ch,tm,sm_=CH[c,d]; lm=np.stack([T-tm,S-sm_],-1); uv=np.stack([uo+q[:,0]/1.2,vo+q[:,1]/rh/16*.98],-1)
        if loose[i]:
            cen=P.mean(0); ax=norm(P[1]-P[0]); up=norm(P[3]-P[0]); nn=N[0]; tl_=g.uniform(.12,.55); hinge=P[2:4].mean(0) if g.random()<.75 else P[0:2].mean(0); from scipy.spatial.transform import Rotation as Ro
            RR=Ro.from_rotvec(ax*tl_*(1 if np.dot(hinge-cen,up)>0 else -1)).as_matrix()@Ro.from_rotvec(nn*g.normal()*.12).as_matrix(); test=(P.mean(0)-hinge)@RR.T; 
            if test@nn<0: RR=RR.T
            P=(P-hinge)@RR.T+hinge+nn*.004; N=N@RR.T; C2=[True]*m
        A_=acc.setdefault((c,d),dict(P=[],N=[],F=[],U=[],L=[],o=0,P2=[],N2=[],F2=[],U2=[],L2=[],o2=0)); o=A_['o']; A_['P'].append(P);A_['N'].append(N);A_['U'].append(uv);A_['L'].append(lm);A_['F'].append([[o,o+k,o+k+1] for k in range(1,m-1)]); A_['o']+=m
        dp=.012 if loose[i] else .024
        for k in range(m):
            kk=(k+1)%m; e=P[kk]-P[k]; nn=norm(np.cross(e,N[k])); 
            if nn@(P[k]-P.mean(0))<0: nn=-nn
            o=A_['o2']; A_['P2'].append([P[k],P[kk],P[kk]-N[kk]*dp,P[k]-N[k]*dp]);A_['N2'].append([nn]*4);A_['F2'].append([[o,o+1,o+2],[o,o+2,o+3]]);A_['U2'].append([uv[k]*3,uv[kk]*3,uv[kk]*3+.01,uv[k]*3+.01]);A_['L2'].append([lm[k],lm[kk],lm[kk],lm[k]]);A_['o2']+=4
        if loose[i]: o=A_['o2']; A_['P2'].append(P-N*dp);A_['N2'].append(-N);A_['U2'].append(uv*2);A_['L2'].append(lm);A_['F2'].append([[o,o+k,o+k+1] for k in range(1,m-1)]);A_['o2']+=m
    J=np.concatenate
    for (c,d),a in acc.items():
        sh=CH[c,d][0]; B.raw('tile',J(a['P']),J(a['F']),J(a['U']),J(a['L']),None,N=J(a['N']),group=gfn(c,d),share=sh); B.raw('biscuit',J(a['P2']),J(a['F2']),J(a['U2']),J(a['L2']),None,N=J(a['N2']),group=gfn(c,d),share=sh)
def gridflip(P,N):
    f=np.cross(P[0,1]-P[0,0],P[1,1]-P[0,0]); return f@N[0,0]<0
def frame(mp,path,outn,prof,mat,group,v0=0,uvs=None,closed=False,dens=1.,sharp=35):
    """moulding laid on surface mp along 2D (s,t) path with outward 2D normals; prof [(o,h)]"""
    path,outn,prof=map(lambda q:np.asarray(q,float),(path,outn,prof)); L=np.r_[0,np.cumsum(np.linalg.norm(np.diff(path,axis=0),axis=1))]; pl=np.r_[0,np.cumsum(np.linalg.norm(np.diff(prof,axis=0),axis=1))]; d=norm(np.diff(prof,axis=0))
    cuts=[0]+[i for i in range(1,len(prof)-1) if np.degrees(np.arccos(np.clip(d[i-1]@d[i],-1,1)))>sharp]+[len(prof)-1]
    for a,b in zip(cuts,cuts[1:]):
        q=prof[a:b+1]; st=path[None]+outn[None]*q[:,0][:,None,None]; P,N=mp(st[...,0],st[...,1]); P=P+N*q[:,1][:,None,None]; 
        UV=np.stack(np.broadcast_arrays(L[None]/1.2,v0+pl[a:b+1][:,None]/1.2),-1); f=np.cross(P[0,1]-P[0,0],P[1,1]-P[0,0]); dq=q[1]-q[0]; want=N[0,0]*dq[0]+norm(mp(*(path[0]-outn[0]*.01))[0]-mp(*path[0])[0])*dq[1]; B.grid(mat,P,UV,flip=f@want<0,group=group,dens=dens)
# ── HALL VAULT ───────────────────────────────────────────────────────────
def in_open(side,z,y,grow=0.):
    r=np.zeros(np.shape(z),bool)
    for sd,z0,z1,ys,yc in OPEN:
        if sd!=side: continue
        c,h=(z0+z1)/2,(z1-z0)/2+grow; q=np.abs(z-c)<h; top=ys+(yc-ys+grow)*np.sqrt(np.clip(1-((z-c)/h)**2,0,1)); r|=q&(y<top)
    return r
def vvoid(s,t,P,layer):
    x,y,z=P[...,0],P[...,1],P[...,2]; w=s<ST/2; r=np.where(w,in_open('W',z,y),in_open('E',z,y)); hr=hole_r(x,z)
    r|=(hr<(1. if layer else 1.))&(y>4.2)
    for lst,ww in((POST_W,True),(POST_E,False)):
        for zc,wd in lst: 
            if wd>0: r|=(w==ww)&(np.abs(z-zc)<abs(wd)/2-.05)&(y>PY0+.08)&(y<PY1-.08)
    return r
from build_miss import vmiss
def vgrime(s,t,P):
    y=P[...,1]; return .22+(fbm(P,.3,4,31)-.5)*1.7+.55*sstep(1.5,.1,y+.7*(fbm(P,1.3,2,6)-.5))+.4*sstep(4.0,5.2,y)*fbm(P,.5,3,7)*1.3
band_s=[int(s_of_y(3.86)/.075),int(s_of_y(.62)/.075)]; nr=int(round(ST/.075)); bands={(band_s[0],band_s[0]+2):(0,3),(nr-band_s[0]-2,nr-band_s[0]):(0,3),(0,2):(8,11),(nr-2,nr):(8,11)}
SIDE=['W','C','E']
tilewall(lambda c,d:f'hall{c}{SIDE[d]}',V,ST,-38.,38.,vvoid,vmiss,bands,grimefn=vgrime,seed=1)
# poster bays & station-name bays
def bay(zc,wd,east):
    w=abs(wd)/2; name=wd<0; s0,s1=s_of_y(PY0,east),s_of_y(PY1,east); 
    if east: s0,s1=s1,s0
    g=f'hall{int(zchunk(zc))}{"E" if east else "W"}'; prof=[(-.01,0.),(0,.045),(.03,.062),(.07,.066),(.10,.05),(.13,.05),(.15,.03),(.19,.022),(.20,0)]; v0=4/16+.002
    ns=14; ts=np.linspace(-1,1,9)
    for sd in range(4):
        if sd==0: path=[(s0,zc+u*w) for u in ts]; on=[(-1,(u if abs(u)==1 else 0)) for u in ts]
        if sd==1: path=[(s1,zc+u*w) for u in ts]; on=[(1,(u if abs(u)==1 else 0)) for u in ts]
        if sd in(2,3): e=-1 if sd==2 else 1; path=[(s0+(s1-s0)*i/ns,zc+e*w) for i in range(ns+1)]; on=[((-1 if i==0 else 1 if i==ns else 0),e) for i in range(ns+1)]
        frame(V,path,on,prof,'trim',g,v0=v0)
    sg,tg=np.meshgrid(np.linspace(s0-.02,s1+.02,ns+1),np.linspace(zc-w-.02,zc+w+.02,17),indexing='ij'); P,N=V(sg,tg); u=(tg-zc+w)/(2*w); u=u if not east else 1-u; u=1-u; v=(sg-s0)/(s1-s0); v=v if not east else 1-v
    if not name: B.grid('render',P+N*.004,np.stack([u*2*w,v*2.7],-1)/S('render'),flip=gridflip(P,N),group=g)
    return dict(z=zc,w=2*w,east=east,name=name,s0=s0,s1=s1)
BAYS=[bay(z,w,False) for z,w in POST_W]+[bay(z,w,True) for z,w in POST_E]
# tiled seat plinths under the bays
for zc,n,e in SEATS:
    x0=float(vx(.2)); w=n*.62+.12; sg=1 if e else -1; g=f'hall{int(zchunk(zc))}{"E" if e else "W"}'; c=(sg*(x0-.24),.2,zc)
    B.box('trim',(c[0],.215,zc),(.5,.43,w),bev=.01,uvs=1.2,uvo=(0,12/16),group=g,skip='y'+('X' if e else 'x')); B.box('granite',(c[0]-sg*.012,.445,zc),(.54,.035,w+.03),bev=.01,uvs=1.5,group=g)
# ── openings: arch trim + passage lining ─────────────────────────────────
def arch_path(z0,z1,ys,yc,n=14,y0=0.):
    c,h=(z0+z1)/2,(z1-z0)/2; a=np.linspace(np.pi,0,n+1); return np.r_[[[z0,y] for y in np.linspace(y0,ys,8)[:-1]],np.stack([c+h*np.cos(a),ys+(yc-ys)*np.sin(a)],-1),[[z1,y] for y in np.linspace(ys,y0,8)[1:]]]
def path_n(p): t=norm(np.gradient(p,axis=0)); n=np.stack([-t[:,1],t[:,0]],-1); return n
def lining(path,xs,xe,gname,closed_floor=None,seed=0,miss=.7,dens=1.,void=None):
    """tiled passage: profile path (z,y) extruded in x from xs(y) to xe"""
    L=np.r_[0,np.cumsum(np.linalg.norm(np.diff(path,axis=0),axis=1))]; n=path_n(path); T=abs((xe if np.isscalar(xe) else xe[1][0])-xs(0.))
    def mp(s,t):
        s,t=np.broadcast_arrays(np.asarray(s,float),np.asarray(t,float)); z,y=np.interp(s,L,path[:,0]),np.interp(s,L,path[:,1]); x0=xs(y); x1=xe if np.isscalar(xe) else np.interp(y,xe[0],xe[1]); x=x0+(x1-x0)*t/T; return np.stack([x,y,z],-1),norm(np.stack([0*x,-np.interp(s,L,n[:,1]),-np.interp(s,L,n[:,0])],-1))
    nr=int(round(L[-1]/.075)); T_=round(T/.075)*.075
    tilewall(lambda c,d:gname,mp,L[-1],0.,T_,(lambda s,t,P,l:np.zeros(np.shape(s),bool)) if void is None else void,lambda s,t,P:fbm(P,.7,4,40+seed)>miss,{(0,2):(8,11),(nr-2,nr):(8,11)},seed=60+seed,dens=dens,grimefn=lambda s,t,P:.3+(fbm(P,.5,4,32)-.5)*1.6+.6*sstep(1.3,.1,P[...,1]))
wx=lambda y:-vx(y)+.0
for sd,z0,z1,ys,yc in OPEN:
    e=sd=='E'; p=arch_path(z0,z1,ys,yc); sp=np.stack([s_of_y(p[:,1],e),p[:,0]],-1); nn=path_n(p); on=np.stack([nn[:,1]*(-1 if e else 1),nn[:,0]],-1); g=f'hall{int(zchunk((z0+z1)/2))}{sd}'
    frame(V,sp,on,[(-.012,-.04),(-.005,.03),(.012,.048),(.05,.05),(.07,.034),(.13,.034),(.15,.05),(.17,.03),(.18,0)],'trim',g,v0=1/16+.002 if not e else 5/16+.002)
# corridor N–S: vertical walls to 2.2, flat arch 2.7 at centre
def corr_prof():
    a=np.linspace(np.pi,0,17); cx=(CX0+CX1)/2; return np.r_[[[CX0,y] for y in np.linspace(0,2.15,6)[:-1]],np.stack([cx+1.5*np.cos(a),2.15+.55*np.sin(a)],-1),[[CX1,y] for y in np.linspace(2.15,0,6)[1:]]]
cp=corr_prof(); cL=np.r_[0,np.cumsum(np.linalg.norm(np.diff(cp,axis=0),axis=1))]; cn=path_n(cp); _r=cp[len(cp)//2:][::-1]; XE=(_r[:,1],_r[:,0]-.0)
for o,g,sd in((OPEN[0],'corrN',1),(OPEN[1],'corrS',2)): lining(arch_path(*o[1:]),wx,XE,g,seed=sd)
def CM(s,t): s,t=np.broadcast_arrays(np.asarray(s,float),np.asarray(t,float)); return np.stack([np.interp(s,cL,cp[:,0]),np.interp(s,cL,cp[:,1]),t],-1),norm(np.stack([-np.interp(s,cL,cn[:,0]),-np.interp(s,cL,cn[:,1]),0*s],-1))
STZ0,STZ1=-1.2,1.2
def cvoid(s,t,P,l):
    x,y,z=P[...,0],P[...,1],P[...,2]; e=s>cL[-1]/2; f=lambda z0,z1,ys,yc:(np.abs(z-(z0+z1)/2)<(z1-z0)/2)&(y<ys+(yc-ys)*np.sqrt(np.clip(1-((z-(z0+z1)/2)/((z1-z0)/2))**2,0,1))); return (e&(f(*OPEN[0][1:])|f(*OPEN[1][1:])))|(~e&f(STZ0,STZ1,1.95,2.3))
ncr=int(round(cL[-1]/.075)); tilewall(lambda c,d:f'corr{"SMN"[min(c,2)]}',CM,cL[-1],CZ0,CZ1,cvoid,lambda s,t,P:(fbm(P,.5,5,51)>.66-.06*sstep(2.1,2.6,P[...,1])),{(0,2):(8,11),(ncr-2,ncr):(8,11),(16,18):(4,7),(ncr-18,ncr-16):(4,7)},chunk=9.675,seed=3,grimefn=lambda s,t,P:.35+(fbm(P,.4,4,33)-.5)*1.7+.5*sstep(1.2,.1,P[...,1])+.4*sstep(2.2,2.7,P[...,1])*fbm(P,1,2,3))
def cs(y,e): return np.interp(y,cp[:12,1],cL[:12]) if not e else cL[-1]-np.interp(y,cp[:12,1],cL[:12])
for e,z0,z1,ys,yc in((True,*OPEN[0][1:]),(True,*OPEN[1][1:]),(False,STZ0,STZ1,1.95,2.3)):
    p=arch_path(z0,z1,ys,yc); sp=np.stack([cs(p[:,1],e),p[:,0]],-1); nn=path_n(p); on=np.stack([nn[:,1]*(-1 if e else 1),nn[:,0]],-1); frame(CM,sp,on,[(-.012,-.04),(-.005,.02),(.01,.03),(.10,.03),(.12,0)],'trim','corrM' if abs(z0)<5 else 'corrN' if z0>0 else 'corrS',v0=5/16+.002)
# end walls of the corridor
for z,sgn,g in((CZ0,1,'corrS'),(CZ1,-1,'corrN')):
    c=np.array([(CX0+CX1)/2,1.1]); q=cp; P=np.stack([np.r_[[[*c]],q][:,0],np.r_[[[*c]],q][:,1],np.full(len(q)+1,z)],-1); F=np.array([[0,i,i+1] for i in range(1,len(q))]+[[0,len(q),1]]); uv=P[:,:2]/1.2; uv=uv*[1,1]; B.raw('render',P,F,P[:,:2]/1.6,P[:,:2]-[CX0,0],(3.,2.75),N=np.tile([0,0,sgn],(len(P),1)),group=g)
# floors
def floorgrid(mat,x0,x1,z0,z1,y,g,step=.4,hf=None,dens=1.,ang=0.,uo=None):
    nx,nz=max(1,int(round((x1-x0)/step))),max(1,int(round((z1-z0)/step))); X,Z=np.meshgrid(np.linspace(x0,x1,nx+1),np.linspace(z0,z1,nz+1)); Y=np.full(X.shape,float(y)) if hf is None else hf(X,Z); c,s=np.cos(ang),np.sin(ang); uo=rng.random(2) if uo is None else uo; B.grid(mat,np.stack([X,Y,Z],-1),np.stack([X*c-Z*s,X*s+Z*c],-1)/S(mat)+uo,flip=True,group=g,dens=dens)
def patch(cx,cz,g):
    w,h=U(.35,1.3),U(.4,1.9); n=28; a=np.linspace(0,2*np.pi,n+1); q=np.stack([np.sign(np.cos(a))*np.abs(np.cos(a))**.35*w/2,np.sign(np.sin(a))*np.abs(np.sin(a))**.35*h/2],-1)*(1+.05*(vnoise(P3(np.cos(a)*4+cx,np.sin(a)*4+cz,1),3)-.5)[:,None]*2); q[-1]=q[0]; y=.006; m=rng.choice(['floor','floor2','floor3']); xf=lambda k:np.stack([cx+q[:,0]*k,np.full(n+1,y if k<1 else -.03),cz+q[:,1]*k],-1)
    P=np.stack([np.repeat([[cx,y,cz]],n+1,0),xf(.5),xf(.985),xf(1.02)]); B.grid(m,P,P[...,[0,2]]/S(m)+U(0,1),flip=True,group=g,N=np.tile([0,1.,0],(P.shape[0]*P.shape[1],1)))
def pfloor(X,Z): return -.012*fbm(P3(X,0,Z),.8,3,71)-.010*sstep(.62,.8,fbm(P3(X,0,Z),.45,3,72))
for i in range(6):
    z0,z1=-38+i*12.6667,-38+(i+1)*12.6667
    for sd,(xa,xb) in(('W',(-7.56,-PX-.42)),('E',(PX+.42,7.56))):
        # bitumen laid in bays with random texture rotation
        zz=np.r_[z0,np.sort([z0+4.2+U(-.5,.5),z0+8.4+U(-.5,.5)]),z1]
        for a,b in zip(zz,zz[1:]): floorgrid(rng.choice(['floor','floor','floor2','floor3'],p=[.4,.2,.25,.15]),xa,xb,a,b,0,f'hall{i}{sd}',.35,pfloor,ang=rng.integers(0,4)*np.pi/2+U(-.03,.03))
        for _ in range(3): patch(xa+U(.7,3.),U(z0+1,z1-1),f'hall{i}{sd}')
        s=-1 if sd=='W' else 1; g=f'hall{i}{sd}'; n=10
        for k in range(n):   # granite nosing slabs
            a,b=z0+(z1-z0)*k/n+.004,z0+(z1-z0)*(k+1)/n-.004; B.box('granite',(s*(PX+.18),-.045+U(-.004,.004),(a+b)/2),(.46,.09,b-a),R=rotZ(U(-.006,.006)),bev=.018,uvs=S('granite'),group=g)
        yy=PX+.46; X_,Z_=np.meshgrid([s*(yy+.0),s*(yy+.11)],np.linspace(z0,z1,40)); B.grid('strip',np.stack([X_,pfloor(X_,Z_)+.0035,Z_],-1),np.stack([Z_,X_],-1)/.6,flip=s>0,group=g,dens=.7)
        # platform face
        P=[[s*PX,BED-.05,z0],[s*PX,BED-.05,z1],[s*PX,-.085,z1],[s*PX,-.085,z0]]; X=np.linspace(z0,z1,24); Y=np.linspace(BED-.05,-.085,4); zz_,yy_=np.meshgrid(X,Y); q=np.stack([np.full(zz_.shape,s*(PX+.03)),yy_,zz_],-1); B.grid('concrete',q,np.stack([zz_,yy_],-1)/S('concrete'),flip=s<0,group=f'hall{i}C'); 
floorgrid('floor2',CX0,CX1,CZ0,-5,0,'corrS',.4,pfloor,uo=(0,0)); floorgrid('floor2',CX0,CX1,-5,5,0,'corrM',.4,pfloor,uo=(0,0)); floorgrid('floor2',CX0,CX1,5,CZ1,0,'corrN',.4,pfloor,uo=(0,0)); floorgrid('floor',CX1,-7.45,10.5,13.5,0,'corrN',.4,pfloor); floorgrid('floor',CX1,-7.45,-15.3,-12.75,0,'corrS',.4,pfloor)
floorgrid('floor3',7.45,11,20.1,27,0,'alcove',.4,pfloor); floorgrid('wood',7.45,10.5,-6,-1.05,.0,'booth',.5); floorgrid('floor',7.45,9.2,-19.05,-16.95,0,'estair',.4,pfloor)
# ── STAIRS west (z≈0) and east (z=-18) ───────────────────────────────────
def stairs(x0,dirx,zc,wd,n,g,rise=.17,run=.30):
    for i in range(n):
        x=x0+dirx*i*run; a,b=zc-wd/2,zc+wd/2; y=i*rise; B.plane('slab',A(x,y,a if dirx<0 else b),A(0,0,(b-a) if dirx<0 else (a-b)),A(0,rise,0),4,1,uvs=S('slab'),uvo=(i*.37,0),group=g,flip=True); B.box('granite',(x+dirx*(run/2-.01),y+rise-.02,zc),(run+.03,.04,wd),bev=.012,uvs=S('granite'),group=g,skip='y')
    xe=x0+dirx*n*run; return xe,n*rise
xe,ye=stairs(-16.1,-1,0,2.4,15,'stair'); floorgrid('floor',-16.1,CX0,STZ0,STZ1,0,'stair',.3); floorgrid('floor',xe-1.4,xe,STZ0,STZ1,ye,'stair',.4)
def stairshell(x0,x1,xs0,dirx,slope,ye,zc,wd,g,h=2.3,cap=True):
    xs=np.linspace(x0,x1,28); fl=np.clip((xs-xs0)*dirx*slope,0,ye); ce=np.clip(fl+h,h,ye+h) 
    for sg in(-1,1):
        z=zc+sg*wd/2; q=np.stack([np.stack([xs,fl-.05+(ce-fl+.05)*v,np.full_like(xs,z)],-1) for v in np.linspace(0,1,6)]); B.grid('plaster',q,np.stack([q[...,0],q[...,1]],-1)/2.4,N=np.tile([0,0,-sg],(q.shape[0]*q.shape[1],1)),group=g)
    q=np.stack([np.stack([xs,ce,np.full_like(xs,zc+u*wd/2)],-1) for u in np.linspace(-1,1,5)]); B.grid('plaster',q,np.stack([q[...,0],q[...,2]],-1)/2.4,N=np.tile([0,-1,0],(q.shape[0]*q.shape[1],1)),group=g)
    if cap: q=[[x1,ye-.1,zc-wd/2],[x1,ye-.1,zc+wd/2],[x1,ye+h,zc+wd/2],[x1,ye+h,zc-wd/2]]; q=np.array(q).reshape(2,2,3); q=np.array([[q[0,0],q[0,1]],[q[1,1],q[1,0]]]); B.grid('plaster',q,np.array([[[0,0],[1,0]],[[0,1],[1,1.]]]),N=np.tile([-dirx,0,0],(4,1)),group=g)
stairshell(CX0,-21.8,-16.1,-1,.17/.3,ye,0,2.4,'stair'); B.plane('skydim',A(-21.78,ye-.05,1.2),A(0,0,-2.4),A(0,2.3,0),group='stair',dens=.2)
for i in range(4): B.box('slab',(-21.32-.12*i,ye+.08+.16*i,0),(.12,.16+.32*i,2.38),bev=.01,uvs=S('slab'),group='stair',dens=.5,skip='y')
for i in range(11): B.box('black',(-21.74,ye+1.05,-1.1+.22*i),(.022,.95,.022),bev=.003,group='stair',dens=.3)
B.box('black',(-21.74,ye+1.53,0),(.05,.045,2.36),group='stair',dens=.3); B.box('black',(-21.74,ye+.62,0),(.03,.03,2.36),group='stair',dens=.3); B.box('black',(-21.76,ye+1.6,.55),(.09,1.6,.09),group='stair',dens=.3)
xe2,ye2=stairs(9.2,1,-18,2.1,8,'estair'); stairshell(7.35,xe2+1.2,9.2,1,.17/.3,ye2,-18,2.1,'estair',h=2.45); floorgrid('floor',xe2,xe2+1.2,-19.05,-16.95,ye2,'estair',.4)
# ── BOOTH & ALCOVE shells ────────────────────────────────────────────────
def recess(x1,z0,z1,h,g,tile=True,seed=0):
    ex=lambda y:vx(y)-.02; D=x1-7.4
    for z,sg in((z0,1),(z1,-1)):
        mp=lambda s,t,z=z,sg=sg:(np.stack(np.broadcast_arrays(ex(s)+(x1-ex(s))*np.asarray(t,float)/D,np.asarray(s,float),z),-1),np.broadcast_to(A(0,0,sg),np.broadcast(s,t).shape+(3,))); tilewall(lambda c,d:g,mp,h,0.,round(D/.075)*.075,lambda s,t,P,l:np.zeros(np.shape(s),bool),lambda s,t,P:fbm(P,.7,4,80+seed)>.66,{(0,2):(8,11)},side=1,seed=80+seed)
    mp=lambda s,t:(np.stack(np.broadcast_arrays(x1,np.asarray(s,float),np.asarray(t,float)),-1),np.broadcast_to(A(-1,0,0),np.broadcast(s,t).shape+(3,))); tilewall(lambda c,d:g,mp,h,z0,z1,lambda s,t,P,l:np.zeros(np.shape(s),bool),lambda s,t,P:fbm(P,.6,4,85+seed)>.64,{(0,2):(8,11),(18,19):(4,7)},side=1,seed=81+seed)
    n=12; X,Z=np.meshgrid(np.linspace(7.0,x1,n),np.linspace(z0,z1,n)); Y=np.full(X.shape,h)+.0; B.grid('render',np.stack([X,Y,Z],-1),np.stack([X,Z],-1)/1.6,N=np.tile([0,-1,0],(n*n,1)),group=g)
recess(10.5,-6,-1.05,2.6,'booth',seed=1); recess(11.,20.1,27.,2.65,'alcove',seed=2)
# booth front: timber/steel partition with glazing x≈7.42, door gap z∈[-2.05,-1.1]
bx=7.40
for z in np.linspace(-5.96,-2.1,4): B.box('green',(bx,1.3,z),(.07,2.6,.07),group='booth',uvs=1.5)
B.box('green',(bx,.5,-4.03),(.05,1.0,3.86),group='booth',uvs=1.5); B.box('green',(bx,1.03,-4.03),(.34,.045,3.95),group='booth',uvs=1.5,bev=.01); B.box('green',(bx,2.2,-4.03),(.06,.08,3.86),group='booth',uvs=1.5); B.box('green',(bx,2.4,-3.5),(.05,.34,4.95),group='booth',uvs=1.5)
# ── TRENCH / TRACK ───────────────────────────────────────────────────────
def bed(X,Z):
    n=fbm(P3(X,0,Z),1.6,4,91); ax=np.abs(X); tie=np.exp(-((ax-1.7)/1.25)**6); y=BED+.075*tie+.05*(n-.5)+.03*fbm(P3(X,0,Z),14,2,92); ch=sstep(.24,.16,ax); return y*(1-ch)+(BED-.10+.03*n)*ch
def track(z0,z1,g,mat,xf=lambda x,z:x+0*z,step=.10,dens=1.,rails=True,wid=PX+.03):
    nx,nz=int(2*wid/step),int((z1-z0)/step); X,Z=np.meshgrid(np.linspace(-wid,wid,nx+1),np.linspace(z0,z1,nz+1)); Y=bed(X,Z); B.grid(mat,np.stack([xf(X,Z),Y,Z],-1),np.stack([X,Z],-1)/S(mat),flip=True,group=g,dens=dens)
    zs=np.linspace(z0,z1,max(2,int((z1-z0)/2)+1))
    for tx in(-1.7,1.7):
        for i,z in enumerate(np.arange(z0+.3,z1,.62)):
            B.box('sleeper',(xf(tx+U(-.03,.03),z),BED+.075+U(-.012,.008),z+U(-.02,.02)),(2.15+U(-.05,.05),.13,.22),R=rotY(U(-.02,.02)),bev=.012,uvs=S('sleeper'),group=g,skip='yXx',dens=.7)
        for q in(-.7475,.7475):
            pts=np.stack([xf(tx+q,zs),np.full_like(zs,BED+.14),zs],-1); pr=np.array([(-.065,0),(-.065,.012),(-.012,.028),(-.009,.10),(-.033,.112),(-.034,.138),(-.028,.145),(.028,.145),(.034,.138),(.033,.112),(.009,.10),(.012,.028),(.065,.012),(.065,0)])
            B.sweep('rust',pr,pts,uvs=1.2,group=g,dens=.6,sharp=50,flip=True); B.sweep('railtop',[(-.024,.1455),(.024,.1455)],pts,group=g,dens=.6,flip=True)
        s=-np.sign(tx); pts=np.stack([xf(tx+s*1.13,zs),np.full_like(zs,BED+.24),zs],-1); B.sweep('rust',[(-.04,0),(-.04,.08),(.04,.08),(.04,0)],pts,uvs=1.2,group=g,dens=.5,flip=True)
        for z in np.arange(z0+1.2,z1,2.4): B.box('white',(xf(tx+s*1.13,z),BED+.16,z),(.13,.16,.10),bev=.02,group=g,dens=.5,skip='y')
for i in range(6): track(-38+i*12.6667,-38+(i+1)*12.6667,f'hall{i}C','ballast' if i>2 else 'mud',step=.09 if i>2 else .14)
for x,z,s in((-PX,30,1),(PX,26,-1),(-PX,-18,1)):   # trench service steps
    for k in range(3): h=BED+(k+1)*(-BED)/4; B.box('slab',(x+s*(.8-(k+.5)*.8/3),(BED+h)/2-.02,z),(.8/3+.002,h-BED+.04,1.0),bev=.02,uvs=S('slab'),group=f'hall{int(zchunk(z))}C')
# ── TUNNELS ──────────────────────────────────────────────────────────────
def bore(n=26):
    a=np.linspace(np.pi+.30,-.30,n+1); r=3.55; return np.stack([r*np.cos(a),BED+1.45+3.52*np.sin(a)],-1)
bp=bore(); bp=np.r_[[[bp[0,0],BED-.05]],bp,[[bp[-1,0],BED-.05]]]
for sg,g0 in((-1,'tunN'),(1,'tunS')):
    for h in range(2):
        d=np.linspace(h*13,(h+1)*13,27); z=sg*(38+d); g=f'{g0}{h}'; xo=tunnel_x(d,sg); nn=path_n(bp); q=bp[:,None]; ds=.10*(fbm(P3(q[...,0],q[...,1],z[None]),.9,4,5)-.5)
        P=np.stack([q[...,0]+xo[None]-nn[:,None,0]*ds,q[...,1]-nn[:,None,1]*ds,np.broadcast_to(z,ds.shape)],-1); L=np.r_[0,np.cumsum(np.linalg.norm(np.diff(bp,axis=0),axis=1))]; B.grid('masonry',P,np.stack(np.broadcast_arrays(z[None],L[:,None]),-1)/S('masonry'),flip=sg>0,group=g,dens=.5)
        for k in range(4 if h==0 else 3): # concrete ring ribs
            dd=1.6+h*13+k*3.4; zz=sg*(38+dd); xx=tunnel_x(dd,sg); r=bp[1:-1]; pth=np.stack([r[:,0]*.985+xx,(r[:,1]-.3)*.985+.3,np.full(len(r),zz)],-1); B.sweep('concrete',[(-.2,-.1),(-.2,.10),(-.17,.13),(.17,.13),(.2,.10),(.2,-.1)],pth,ups=np.c_[-norm(r-[0,.3]),np.zeros(len(r))],uvs=S('concrete'),group=g,dens=.5,flip=True)
        xf=lambda x,z,sg=sg:x+tunnel_x(np.abs(z)-38,sg); a,b=sorted((sg*(38+h*13),sg*(38+(h+1)*13))); track(a,b,g,'mud' if sg<0 else 'ballast',xf=xf,step=.25,dens=.5,wid=3.5)
    xe_=tunnel_x(25,sg); B.plane('black',A(xe_-4*sg,BED-.2,sg*62.9),A(8*sg,0,0),A(0,6,0),group=f'{g0}1',dens=.1,flip=True)
    # portal wall: loft vault ellipse → bore
    aa=np.linspace(0,1,61); s=aa*ST; P0,_=V(s,sg*38.); L=np.r_[0,np.cumsum(np.linalg.norm(np.diff(bp[1:-1],axis=0),axis=1))]
    # angular pairing around (0,.6)
    ang=np.arctan2(P0[:,1]-.6,P0[:,0]); ba=np.arctan2(bp[1:-1,1]-.6,bp[1:-1,0]); un=lambda a:np.where(a<-np.pi/2,a+2*np.pi,a); ba=un(ba); an=un(ang); o=np.argsort(ba); bx_,by_=np.interp(an,ba[o],bp[1:-1,0][o]),np.interp(an,ba[o],bp[1:-1,1][o])
    W_=np.linspace(-.03,1,6)[:,None]; q=np.stack([P0[:,0]*(1-W_)+bx_*W_,P0[:,1]*(1-W_)+by_*W_,np.full((6,61),sg*38.)],-1); B.grid('render',q,q[...,:2]/1.9,N=np.tile([0,0,-sg],(6*61,1)),group=f'hall{0 if sg<0 else 5}C')
    rr=bp; B.sweep('trim',[(-.0,-.02),(-.12,-.02),(-.12,.30),(.02,.30)],np.stack([rr[:,0],rr[:,1],np.full(len(rr),sg*38.)],-1),ups=np.c_[path_n(rr),np.zeros(len(rr))]*1,uvs=1.2,uvo=(0,12/16),group=f'hall{0 if sg<0 else 5}C',flip=False) if False else None
    for sx in(-1,1): # wall below platform level beside bore
        xa,xb=sorted((sx*3.3,sx*7.56)); B.plane('concrete',A(xa,BED,sg*38.) if sg<0 else A(xb,BED,sg*38.),A(xb-xa,0,0)*(1 if sg<0 else -1),A(0,1.9,0),8,3,uvs=2.4,group=f'hall{0 if sg<0 else 5}C')
# ── COLLAPSE ─────────────────────────────────────────────────────────────
a=np.linspace(0,2*np.pi,97)[:-1]
def hr_at(a,k): 
    r=np.linspace(.2,8,400); X=HOLE[0]+np.cos(a)[:,None]*r*HOLE[2]; Z=HOLE[1]+np.sin(a)[:,None]*r*HOLE[3]; v=hole_r(X,Z); i=(v>k).argmax(1); return r[i]
R1=hr_at(a,1.)
def ring(k,y,rough,seed): 
    r=R1*k+rough*(vnoise(P3(np.cos(a)*9+seed,np.sin(a)*9,seed),seed)-.5)*2; x,z=HOLE[0]+np.cos(a)*r*HOLE[2],HOLE[1]+np.sin(a)*r*HOLE[3]; return np.stack([x,vy(x)-.03 if y is None else np.full(96,float(y)),z],-1)
def loft(rs,mat,uvs,sharp=True):
    for p,q in zip(rs,rs[1:]):
        P=np.stack([p,q]); P=np.concatenate([P,P[:,:1]],1); L=np.r_[0,np.cumsum(np.linalg.norm(np.diff(P[0],axis=0),axis=1))]; f=np.cross(P[0,1]-P[0,0],P[1,0]-P[0,0]); c=A(*(HOLE[0],P[0,0,1]-1.2,HOLE[1]))-P[0,0]; u_=np.stack([np.stack([L,L]),np.stack([L*0,L*0+np.linalg.norm(q-p,axis=1).mean()])+p[0,1]],-1)/uvs; B.grid(mat,P,u_,flip=(f@c)<0,group='collapse'); B.grid('mud',P+norm((P-A(HOLE[0],0,HOLE[1]))*[1,0,1])*.02,u_,flip=(f@c)>=0,group='collapse',dens=.3)
# (1) ragged inner lip of the vault, (2) individual bricks per course, (3) dark rubble/earth behind, (4) fractured concrete slab with angular outline, (5) asphalt

back=[ring(1.05,None,.05,3)]+[ring(1.12+.03*i,None,.10,10+i)+A(0,.13*i,0) for i in range(1,6)]; loft(back,'masonry',S('masonry')); top=back[-1]
# chunky earth/stone band
A2=np.linspace(0,2*np.pi,241); R2=np.interp(A2,np.r_[a,2*np.pi],np.r_[R1,R1[0]]); vv=np.linspace(0,1,9)
def band(y0,y1,k0,k1,rough,mat,uvs,sd,cell=5.,ang=None):
    ya=y0 if not np.isscalar(y0) else np.full(241,y0); Y=ya[None]*(1-vv[:,None])+y1*vv[:,None]; k=k0+(k1-k0)*vv[:,None]; X=HOLE[0]+np.cos(A2)*R2*HOLE[2]*k; Z=HOLE[1]+np.sin(A2)*R2*HOLE[3]*k; Q=np.stack([X,Y,Z],-1); n=vor(Q*cell,sd)*.65+fbm(Q,7,3,sd)*.35; rad=norm(np.stack([X-HOLE[0],0*X,Z-HOLE[1]],-1)); Q=Q-rad*((n-.4)*rough+(0 if ang is None else ang[None]))[...,None]; Q[:,-1]=Q[:,0]; f=np.cross(Q[0,1]-Q[0,0],Q[1,0]-Q[0,0]); L=np.r_[0,np.cumsum(np.linalg.norm(np.diff(Q[0],axis=0),axis=1))]; B.grid(mat,Q,np.stack([np.broadcast_to(L,X.shape),Y],-1)/uvs,flip=f@(A(HOLE[0],0,HOLE[1])-Q[0,0])<0,group='collapse'); q_=Q+rad*.02+A(0,.02,0); B.grid('mud',q_[::2,::3],np.stack([np.broadcast_to(L,X.shape),Y],-1)[::2,::3]/1.6,flip=f@(A(HOLE[0],0,HOLE[1])-Q[0,0])>=0,group='collapse',dens=.3); return Q   # + dark back side: slits between rings show earth, never sky
def vor(P,sd):
    i=np.floor(P).astype(np.int64); b1=np.full(P.shape[:-1],9.); v=np.zeros(P.shape[:-1])
    for dx in(-1,0,1):
        for dy in(-1,0,1):
            for dz in(-1,0,1): c=[i[...,0]+dx,i[...,1]+dy,i[...,2]+dz]; p=np.stack([c[0]+_h(*c,sd),c[1]+_h(*c,sd+1),c[2]+_h(*c,sd+2)],-1); d=((P-p)**2).sum(-1); m=d<b1; b1=np.where(m,d,b1); v=np.where(m,_h(*c,sd+3),v)
    return v
_vt=lambda k:float(1)*k
lip=band(vy(HOLE[0]+np.cos(A2)*R2*HOLE[2]*1.13)+.012,0,1.13,1.0,0.,'masonry',1.4,70) if False else None
q0=np.stack([np.stack([HOLE[0]+np.cos(A2)*R2*HOLE[2]*k,0*A2,HOLE[1]+np.sin(A2)*R2*HOLE[3]*k],-1) for k in np.linspace(1.12,.985,9)]); q0[...,1]=vy(q0[...,0])+.03+.10*np.linspace(0,1,9)[:,None]**2-(vor(q0*7.,71)*.5+fbm(q0,6,3,72)*.5)*.07*np.sin(np.linspace(0,np.pi,9))[:,None]; q0[1:,:,[0,2]]+=((fbm(q0[1:],5,3,73)-.5)*.10)[...,None]*norm(q0[1:]-[HOLE[0],0,HOLE[1]])[...,[0,2]]; q0[:,-1]=q0[:,0]; f=np.cross(q0[0,1]-q0[0,0],q0[1,0]-q0[0,0]); B.grid('masonry',q0,q0[...,[0,2]]/1.4,flip=f[1]>0,group='collapse')
yt=np.interp(A2,np.r_[a,2*np.pi],np.r_[top[:,1],top[0,1]]); band(yt-.05,6.24,1.30,1.16,.42,'mud',1.6,50,2.6)
# fractured slab outline: piecewise linear angular offsets
kn=np.sort(rng.random(19))*2*np.pi; kv=rng.uniform(-.30,.42,19); kn=np.r_[kn-2*np.pi,kn,kn+2*np.pi]; ang=np.interp(A2,kn,np.tile(kv,3))
sf=band(6.22,6.24,1.30,1.04,.03,'slab',S('slab'),60,3.,ang*np.linspace(.6,1,241)*0+ang*.9); sl_=band(6.24,6.50,1.02,1.03,.13,'slab',S('slab'),61,9.,ang); st2=band(6.50,6.64,1.05,1.08,.06,'masonry',1.4,62,9.,ang*.9); as_=band(6.64,6.72,1.05,1.06,.05,'asphalt',1.6,63,7.,ang*.9)
# brick courses at the broken vault
def rawbrick(c,R,sz,m,g='collapse'):
    q=np.array([[x,y,z] for x in(-1,1) for y in(-1,1) for z in(-1,1)],float)*np.array(sz)/2*(1+rng.uniform(-.07,.07,(8,3))); P=[];F=[];UV_=[];LM=[]; o=0; uo=rng.random(2)
    for ax in range(3):
        for sg in(-1,1):
            i=[j for j in range(8) if (q[j,ax]>0)==(sg>0)]; i=[i[0],i[1],i[3],i[2]]; a1,a2=(ax+1)%3,(ax+2)%3; V4=q[i]; f=np.cross(V4[1]-V4[0],V4[2]-V4[0])[ax]*sg; F+=[[o,o+1,o+2],[o,o+2,o+3]] if f>0 else [[o,o+2,o+1],[o,o+3,o+2]]; P.append(V4); uv=np.stack([V4[:,2] if ax!=2 else V4[:,0],V4[:,1] if ax!=1 else V4[:,0]],-1); UV_.append(uv*.45/S(m)*1.+uo); LM.append(np.tile([(ax*2+(sg>0))*.05+.02,.03],(4,1))+uv*.06); o+=4
    P=np.concatenate(P); B.raw(m,P@R.T+c,F,np.concatenate(UV_),np.concatenate(LM)-np.concatenate(LM).min(0),(.33,.06),group=g)
for lay in range(7):
    n=74
    for i in range(n):
        if rng.random()<.10+.03*lay: continue
        t=(i+.5*(lay%2)+U(-.08,.08))/n*2*np.pi; r=np.interp(t%(2*np.pi),A2,R2); k=1.05+.022*lay+U(-.05,.045); x,z=HOLE[0]+np.cos(t)*r*HOLE[2]*k,HOLE[1]+np.sin(t)*r*HOLE[3]*k; y=float(vy(x))+.03+lay*.077; R=rotY(-t+(np.pi/2 if rng.random()<.3 else 0)+U(-.12,.12))@rotX(U(-.09,.09))@rotZ(U(-.10,.10)); rawbrick(A(x,y,z),R,(.22,.066,.11),'brick' if rng.random()<.8 else 'biscuit')
sl=[None,sl_[1,:-1][::1],sl_[5,:-1]]; lo=[np.stack([np.interp(np.linspace(0,239,96),np.arange(240),as_[-1,:-1,c]) for c in range(3)],-1)]
st=[lo[-1]]+[np.stack([HOLE[0]+(lo[-1][:,0]-HOLE[0])*k,np.full(96,6.71),HOLE[1]+(lo[-1][:,2]-HOLE[1])*k],-1) for k in(1.6,3.,6.)]
for p,q in zip(st,st[1:]): P=np.concatenate([np.stack([p,q]),np.stack([p,q])[:,:1]],1); B.grid('asphalt',P,P[...,[0,2]]/2.5,N=np.tile([0,1,0],(2*97,1)),group='street',dens=.15); B.grid('mud',P-A(0,.03,0),P[...,[0,2]]/1.6,N=np.tile([0,-1,0],(2*97,1)),flip=True,group='collapse',dens=.1)
nn_=240
for i in range(0,nn_,5): # rebar curtain: main bars every ~0.35 m + a few distribution bars
    k=(i+rng.integers(0,3))%nn_; p=sl_[3,k]; c=A(HOLE[0],p[1],HOLE[1]); d=norm((c-p)*[1,0,1]); L=U(.18,1.5)*(1 if rng.random()<.75 else .3); t=np.linspace(0,1,9); drop=U(-.05,1.1)*L; side=np.cross(d,A(0,1,0)); pth=p-d*.12+d*(t*L*U(.45,1.))[:,None]+A(0,-1,0)*(t**2.0*drop)[:,None]+side*(t**2*U(-.4,.4)*L+.012*np.sin(t*9+i))[:,None]; B.tube('rust',pth,U(.006,.009),6,group='collapse',dens=.5,ups=A(.1,.2,1))
    if rng.random()<.28: rawbrick(pth[rng.integers(4,8)],rotY(U(0,6))@rotX(U(0,6)),(U(.07,.2),U(.06,.12),U(.07,.16)),'slab')
for y_,q in((6.34,.9),(6.40,.45)):
    for i in range(4): k0=rng.integers(0,nn_); w=rng.integers(16,40); ks=(k0+np.arange(0,w,4))%nn_; p=sl_[4,ks].copy(); c=A(HOLE[0],0,HOLE[1]); d=norm((c-p)*[1,0,1]); p=p+d*U(.1,.4)+A(0,-1,0)*(U(.02,.3)*np.sin(np.linspace(0,np.pi,len(ks))))[:,None]; B.tube('rust',p,.006,5,group='collapse',dens=.5,ups=A(.1,1,.2))
# façades + sky seen through the hole
for (x,z,sx,sz) in((-16,-28,1,70),(17,-28,1,70)): B.box('facade',(x,14,z),(sx,16,sz),group='street',uvs=3,dens=.05,skip='y')
for i in range(22):
    for f in range(4):
        for x in(-15.49,16.49): B.box('black',(x,8.6+f*3.3,-60+i*3),(.05,1.9,1.15),group='street',dens=.05,skip='xX'[x>0])
# blackout hull around the whole station (open only above the collapse): hairline gaps show black, never sky
def hullq(o,u,v):
    o,u,v=A(*o),A(*u),A(*v); n=np.cross(u,v); c=A(-5,2,0)-(o+(u+v)/2); B.plane('black',o,u,v,group='hull',dens=.02,flip=n@c<0)
hx=(-24.,14.); hy=(-3.,6.66); hz=(-65.,65.); ho=(-6.,6.5,-34.5,-21.5)
for x in hx: hullq((x,hy[0],hz[0]),(0,0,130),(0,9.66,0))
for z in hz: hullq((hx[0],hy[0],z),(38,0,0),(0,9.66,0))
hullq((hx[0],hy[0],hz[0]),(38,0,0),(0,0,130)); hullq((hx[0],hy[1],hz[0]),(38,0,0),(0,0,ho[2]-hz[0])); hullq((hx[0],hy[1],ho[3]),(38,0,0),(0,0,hz[1]-ho[3])); hullq((hx[0],hy[1],ho[2]),(ho[0]-hx[0],0,0),(0,0,ho[3]-ho[2])); hullq((ho[1],hy[1],ho[2]),(hx[1]-ho[1],0,0),(0,0,ho[3]-ho[2]))
B.plane('sky',A(-60,34,-90),A(120,0,0),A(0,0,120),group='street',dens=.02)
X,Z=np.meshgrid(np.linspace(-6.3,6.3,190),np.linspace(-35,-21,212)); Y=mound(X,Z,False)
def blocky(X,Z,cell,sd):   # voronoi blocks with individual height + tilt
    px,pz=X/cell+.35*(vnoise(P3(X/cell*1.3,0,Z/cell*1.3),sd)-.5),Z/cell; i,j=np.floor(px).astype(int),np.floor(pz).astype(int); b1=np.full(X.shape,9.); h=np.zeros(X.shape); k0=np.zeros_like(i)
    for dx in(-1,0,1):
        for dz in(-1,0,1): c=(i+dx,j+dz,k0); qx,qz=c[0]+_h(*c,sd),c[1]+_h(*c,sd+1); d=(px-qx)**2+(pz-qz)**2; m=d<b1; b1=np.where(m,d,b1); h=np.where(m,_h(*c,sd+2)-.5+(px-qx)*(_h(*c,sd+3)-.5)*1.3+(pz-qz)*(_h(*c,sd+4)-.5)*1.3,h)
    return h
amt=sstep(6.4,4.2,np.hypot(X/1.15,(Z+28)*.95)); Y=Y+(blocky(X,Z,.62,300)*.30+blocky(X,Z,.27,310)*.15+(fbm(P3(X,0,Z),9,3,320)-.5)*.06)*amt-.03; base=np.where(np.abs(X)>PX+.05,0.,BED); K=(Y>base-.10); kk=K[:-1,:-1]|K[1:,1:]|K[1:,:-1]|K[:-1,1:]
_P=np.stack([X,Y,Z],-1); _h1,_w1=X.shape; _i=np.arange(_h1*_w1).reshape(_h1,_w1); _q=np.stack([_i[:-1,:-1],_i[1:,:-1],_i[1:,1:],_i[:-1,1:]],-1)[kk]; _f=np.abs(norm(np.cross(_P.reshape(-1,3)[_q[:,2]]-_P.reshape(-1,3)[_q[:,0]],_P.reshape(-1,3)[_q[:,3]]-_P.reshape(-1,3)[_q[:,1]])))
_c=np.where(_f[:,1]>.62,1,np.where(_f[:,0]>_f[:,2],0,2)); _N=np.cross(np.gradient(_P,axis=0),np.gradient(_P,axis=1)); _N=norm(_N*np.sign(_N[...,1:2]+1e-9)).reshape(-1,3); _q=_q+(_c*_h1*_w1)[:,None]   # box projection per quad: no stretched texture on steep chunk faces; one shared lightmap chart
_us=np.unique(_q); _v=_us%(_h1*_w1); _k=_us//(_h1*_w1); _m=np.full(3*_h1*_w1,-1); _m[_us]=np.arange(len(_us)); _q=_m[_q]; _p=_P.reshape(-1,3)[_v]; _uv=np.where((_k==1)[:,None],_p[:,[0,2]],np.where((_k==0)[:,None],_p[:,[2,1]],_p[:,[0,1]]))/S('rubble'); _lm=_p[:,[0,2]]-_p[:,[0,2]].min(0); B.raw('rubble',_p,np.r_[_q[:,[0,1,2]],_q[:,[0,2,3]]],_uv,_lm*1.25,_lm.max(0)*1.25,N=_N[_v],group='collapse')
def mblock(c,R,sz,mat,tiled=False,sd=0,g='collapse'):
    """broken masonry/concrete block: displaced box with worn corners, optional tiled face (+y)"""
    n=[max(2,int(v/.09)+1) for v in sz]; h=np.array(sz)/2
    for ax in range(3):
        for sg in(-1,1):
            a1,a2=(ax+1)%3,(ax+2)%3; u,v=np.meshgrid(np.linspace(-1,1,n[a1]+1),np.linspace(-1,1,n[a2]+1)); q=np.zeros(u.shape+(3,)); q[...,ax]=sg; q[...,a1]=u; q[...,a2]=v; e=np.sort(np.abs(q),-1)[...,1]; Q=q*h; flat=tiled and ax==1 and sg>0
            dn=norm(q**7+1e-9)*np.sign(1); Q=Q-dn*(((fbm(Q+sd*3.1,5,3,sd)-.25)*.10+.05*sstep(.75,1,e))*min(1,min(sz)/.25))[...,None]*(1 if not flat else .0)
            if flat: Q[...,1]=h[1]*.93; Q[...,[0,2]]*=.93
            m='tile' if flat else mat; uv=Q[...,[a1,a2]]/S(m)+(np.array([.125*(sd%8),(sd%2)*.5]) if flat else sd*.37); f=np.cross(Q[0,1]-Q[0,0],Q[1,0]-Q[0,0])[ax]*sg; W_=Q@R.T+c; B.grid(m,W_,uv if not flat else uv[...,::-1],flip=f<0,group=g,dens=.7)
for i in range(110):
    a_=U(0,6.28); r=abs(rng.normal())*.55+.12; x,z=.2+np.cos(a_)*4.6*r,-28+np.sin(a_)*5.6*r
    if abs(x)>6.4 or abs(z+28)>6.6: continue
    y=max(float(mound(np.array([x]),np.array([z]),False)[0]),0. if abs(x)>PX+.2 else BED+.05); k=rng.random(); s_=U(.14,.42)*(1.35 if k<.12 else 1); sz=(s_*U(1.,1.8),s_*U(.4,.8),s_*U(.8,1.3)); mblock(A(x,y+sz[1]*U(-.05,.32),z),rotY(U(0,6.28))@rotX(rng.normal()*.35)@rotZ(rng.normal()*.35),sz,'masonry' if k<.55 else 'slab' if k<.88 else 'brick',tiled=k<.30,sd=i)
for i in range(420):   # loose bricks + crumbs
    a_=U(0,6.28); r=abs(rng.normal())*.6+.1; x,z=.2+np.cos(a_)*5.0*r,-28+np.sin(a_)*6.0*r
    if abs(x)>6.9 or abs(z+28)>8.: continue
    y=max(float(mound(np.array([x]),np.array([z]),False)[0]),0. if abs(x)>PX+.2 else BED+.05); k=rng.random(); sz=(.22,.066,.11) if k<.45 else (U(.05,.16),U(.04,.09),U(.05,.13)); rawbrick(A(x,y+U(-.01,.07),z),rotY(U(0,6.28))@rotX(rng.normal()*.5)@rotZ(rng.normal()*.5),sz,'brick' if k<.45 else 'slab' if k<.75 else 'masonry')
for i in range(26): # rebar sticking out of the heap
    x,z=U(-3.6,3.8),U(-32.5,-23.5); y=float(mound(np.array([x]),np.array([z]),False)[0]); t=np.linspace(0,1,7); L=U(.35,1.1); an=U(0,6.28); B.tube('rust',np.stack([x+np.cos(an)*L*t*U(.3,.9),y-.1+L*np.sin(t*U(1.2,2.6))*.7,z+np.sin(an)*L*t*U(.3,.9)],-1),U(.006,.010),6,group='collapse',dens=.4,ups=A(.3,.2,1))
def slabchunk(c,size,R,g='collapse',mat='slab',lay=None,seed=0):
    r=np.random.default_rng(seed); n=r.integers(6,10); an=np.sort(r.random(n))*2*np.pi; pr=np.stack([np.cos(an)*size[0]/2*r.uniform(.7,1.1,n),np.sin(an)*size[2]/2*r.uniform(.7,1.1,n)],-1); h=size[1]/2; m=pr.mean(0)
    for sg in(-1,1):
        P=np.c_[pr[:,0],np.full(n,sg*h),pr[:,1]]; P=np.r_[P,[[m[0],sg*h,m[1]]]]; F=np.array([[i,(i+1)%n,n] for i in range(n)]); B.raw('asphalt' if (sg>0 and lay) else mat,P@R.T+c,F,P[:,[0,2]]/S(mat)+seed*.3,P[:,[0,2]]-pr.min(0),np.ptp(pr,axis=0)+.001,N=np.tile(R@A(0,sg,0),(n+1,1)),group=g)
    q=np.r_[pr,pr[:1]]; L=np.r_[0,np.cumsum(np.linalg.norm(np.diff(q,axis=0),axis=1))]; k=np.linspace(0,1,int(L[-1]/.12)+2); qx,qz=np.interp(k*L[-1],L,q[:,0]),np.interp(k*L[-1],L,q[:,1]); v=np.linspace(-1,1,5); X_=np.stack([qx+0*v[:,None],v[:,None]*h+0*qx,qz+0*v[:,None]],-1); d=(fbm(X_,9,3,seed)-.5)*.09*(1-np.abs(v[:,None])**4); rad=X_*[1,0,1]-[m[0],0,m[1]]; X_=X_+norm(rad)*d[...,None]; f=np.cross(X_[0,1]-X_[0,0],X_[1,0]-X_[0,0]); B.grid(mat,X_@R.T+c,np.stack([k*L[-1]+0*v[:,None],v[:,None]*h+0*k],-1)/S(mat),flip=f@rad[0,0]<0,group=g)
for i,(x,z,s) in enumerate([(1.9,-26.6,1.7),(-1.6,-29.6,1.4),(-3.9,-26.4,1.0),(3.6,-30.5,1.2),(.2,-32.3,1.1),(-.6,-24.3,.9),(2.6,-23.6,.8),(4.9,-27.3,.7),(-4.8,-29.0,.8),(-2.5,-24.9,.7)]):
    y=float(mound(np.array([x]),np.array([z]),False)[0]); R=rotY(U(0,6))@rotX(U(-.42,.42))@rotZ(U(-.35,.35)); slabchunk(A(x,max(y,0 if abs(x)>PX else BED)+.05,z),(s,.17,s*.8),R,lay=i%2==0,seed=i+3)
print('geometry',f'{time.time()-t0:.1f}s',sum(len(p["F"]) for p in B.p),'tris')
# ── pack + masks ─────────────────────────────────────────────────────────
TPM=pack(B.p,4096,46.); res=merge(B.p)
def masks(P,N,mat,ao,M0=None):
    y=P[:,1]; x,z=P[:,0],P[:,2]; low=fbm(P,.45,4,200); st_=fbm(P*[3.2,.35,3.2],1.,4,201); wall=1-np.abs(N[:,1]); up=np.clip(N[:,1],0,1)
    g=.10+.75*sstep(.42,.75,low)*.7+wall*.5*sstep(.52,.72,st_)+wall*.45*sstep(1.4,-.1,y+(low-.5)*1.2)*(y>-.2)+.5*(1-ao)+.35*sstep(3.9,5.3,y)*sstep(.35,.7,low); 
    leak=sstep(.60,.72,fbm(P*[1.5,.12,1.5],1.,3,205)); w=wall*leak*.7+.75*sstep(9,2,np.hypot(x-.2,z+28))*(.5+.5*low)+up*sstep(.52,.62,fbm(P,.33,4,206))*.95*(y<.4)+(y<WATER+.12)*(z<-1.5)*(x>-9)*(x<7)*.9
    if mat in('tile','trim'):
        soot=sstep(26,37.5,z)*sstep(1.5,4.5,y)*.8+sstep(3,.6,np.hypot(x-5.7,z-31.2)*.7)*.8; nic=sstep(.45,.75,fbm(P,.22,3,230))*sstep(2.6,5.,y)*.45; base=sstep(1.1,-.05,y+(low-.5)*1.3)*(y>-.2)*.65; stre=wall*sstep(.60,.76,st_)*.55; g=.03+np.maximum.reduce([soot*(.4+.9*low),nic,base,stre,sstep(.62,.85,low)*.5])+.35*(1-ao)
    if M0 is not None: g=g*.6+M0[:,0]*.7
    d=sstep(.55,.8,fbm(P,1.4,4,207))*(.0 if mat in('tile','trim') else .7)+(.0 if mat in('tile','trim') else .3)*(1-ao); return np.clip(np.stack([g,w,d],-1),0,1)
import trimesh
if '--noao' not in sys.argv:
    allP=[];allF=[];o=0
    for (g,m),r in res.items():
        if g=='street' or m in('glass','sky'): continue
        allP.append(r['P']); allF.append(r['F']+o); o+=len(r['P'])
    from embreex.rtcore_scene import EmbreeScene; from embreex.mesh_construction import TriangleMesh; from embreex import rtcore as rtc
    sc=EmbreeScene(); vv=np.concatenate(allP).astype(np.float32); TriangleMesh(sc,vv[np.concatenate(allF)].astype(np.float32)); K=14; dirs=norm(np.random.default_rng(1).normal(size=(K,3)))
    from concurrent.futures import ThreadPoolExecutor
    def ao1(r):
        P,N=r['P'],r['N']; a=np.zeros(len(P)); 
        for d in dirs: dd=norm(N*1.05+d); h=sc.run((P+N*.012).astype(np.float32),dd.astype(np.float32),query='DISTANCE'); a+=np.clip(h/.7,0,1)
        return a/K
    with ThreadPoolExecutor(4) as ex: [r.__setitem__("ao",a) for r,a in zip(res.values(),ex.map(ao1,res.values()))]
for (g,m),r in res.items(): r['M']=masks(r['P'],r['N'],m,r.get('ao',np.ones(len(r['P']))),r['M'] if r['M'].any() else None)
pickle.dump(dict(res=res,bays=BAYS,tpm=TPM),open(f'{W}/geo.pkl','wb')); print('masks',f'{time.time()-t0:.1f}s'); groups=sorted({g for g,_ in res})
for g in groups: write_glb(f'{W}/glb/{g}.glb',[(g,{m:r for (gg,m),r in res.items() if gg==g})],MATS); print(g,sum(len(r['F']) for (gg,m),r in res.items() if gg==g),end=' | ')
print(f'\nwritten {time.time()-t0:.1f}s')
