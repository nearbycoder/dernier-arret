from lib import *
def crackset(r,c,n,L,ppm,branch=.5,wob=.16,step=.004):
    """radial cracks: list of polylines (px) from centre outward with jitter & branches"""
    segs=[]; ths=np.sort((np.arange(n)+r.uniform(-.38,.38,n))/n*2*np.pi+r.random()*6.28)
    def walk(p,th,l,w0,depth):
        pts=[p]; t=0
        while t<l:
            s=step*r.uniform(.6,1.8); th+=r.normal(0,wob); p=p+np.array([np.cos(th),np.sin(th)])*s*ppm; pts.append(p); t+=s
            if depth<2 and r.random()<branch*s/l*2: walk(p,th+r.choice([-1,1])*r.uniform(.35,.9),(l-t)*r.uniform(.3,.8),w0*.6,depth+1)
        segs.append((np.array(pts),w0,max(.35,w0*.3)))
    for th in ths: walk(np.array(c,float),th,L*r.uniform(.45,1.25),1,0)
    return segs,ths
def facets(r,h,w,c,Rpx,n,ppm,tilt):
    a=r.random(n)*6.28; d=Rpx*r.random(n)**.75*1.1; pts=np.c_[c[0]+np.cos(a)*d,c[1]+np.sin(a)*d]; i,d1,d2=voronoi(r,h,w,pts); y,x=np.mgrid[0:h,0:w]
    gx=r.normal(0,tilt,n)+np.cos(a)*tilt*1.2; gy=r.normal(0,tilt,n)+np.sin(a)*tilt*1.2
    return i,((x-pts[i,0])*gx[i]+(y-pts[i,1])*gy[i]).astype(f32)/ppm,r.standard_normal(n)[i].astype(f32),d2-d1
def concrete(k):
    r=rgen(f'bc{k}'); S=.2; N=768; ppm=N/S; x,y=grid(N,N,ppm); rr=np.hypot(x,y); th=np.arctan2(y,x)
    R0=[.022,.03,.036,.026,.042,.018][k]; ex=r.uniform(-.3,.35)
    rw=rr*(1+.17*ang_noise(r,th,4,2,.5))*(1+ex*np.cos(2*(th-r.random()*6)))+fbm(r,N,N,.016*ppm,6,.62)*.0030*np.clip(R0/.028,.5,1.3)
    i,pl,off,ed=facets(r,N,N,(N/2,N/2),R0*ppm,30,ppm,.20)
    t=np.clip(rw/R0,0,1); D=R0*.34; inside=sm(R0*1.0,R0*.955,rw)
    hf=-D*(1-t**1.6)*.85-.0022+pl*.55*sm(0,.4,t)+off*.0006
    hf=np.minimum(hf,-.0006)+fbm(r,N,N,.005*ppm,5,.7)*.00042
    # aggregate stones
    pts=r.random((900,2))*N; si,d1,d2=voronoi(r,N,N,pts); sr=r.uniform(.0012,.0042,900)[si]*ppm; stone=sm(sr,sr*.8,d1)*(r.random(900)[si]>.45); hf+=stone*.0005*(1-(d1/sr)**2).clip(0)
    hole=sm(.0062,.0045,rr*(1+.12*ang_noise(r,th,7,3))); hf-=hole*.012
    # outer shallow flake ring
    R1=R0*1.32; r1=rr*(1+.13*ang_noise(r,th,4,2,.5))+fbm(r,N,N,.014*ppm,6,.6)*.0032; fl=sm(R1,R1*.97,r1)*(1-inside)*sm(-.1,.25,ang_noise(r,th,5,2)); 
    h=hf*inside-fl*.0011*(1+.3*off)
    segs,_=crackset(r,(N/2,N/2),r.integers(4,8),R0*2.1,ppm); cr=lines(N,N,[(p,w0*2.2,.6) for p,w0,_ in segs])*(1-inside)
    h=blur(h,.7)-cr*.0009
    g=fbm(r,N,N,.02*ppm,6,.6)
    base=mix(hexl('b3aa9b'),hexl('8d8577'),np.clip(.5+.3*g,0,1)); sc=np.array([hexl(c) for c in('6f6a63','a89b86','c2b8a6','5b5a59','8a7a66')])[r.integers(0,5,900)][si]; base=mix(base,sc,stone*.65)
    base=base*(1+.22*np.clip(-pl*300,-1,1)[...,None]*0+.08*off[...,None])
    base=mix(base,hexl('d6cfc2'),np.clip(sm(.75,1.,t)*inside*.55+fl*.5,0,1)); lead=sm(.012,.003,rr)*np.clip(.6+.3*g,0,1); base=mix(base,hexl('3a3a3b'),lead*.75)
    base=mix(base,hexl('1b1a19'),np.maximum(hole*.9,0))
    dust=np.exp(-(np.maximum(rr*(1+.25*ang_noise(r,th,9,3))-R0,0)/.018)**1.1)*np.clip(.62+.28*g,0,1)*.62*(1-inside)*(1-fl)
    a=np.maximum(np.maximum(inside,fl*.95),np.maximum(dust,cr*.85)); rgb=mix(base,hexl('c9c2b4'),(dust>np.maximum(inside,fl))*1.*(1-cr)); rgb=mix(rgb,hexl('2e2b27'),cr*(1-inside)*(1-fl))
    ao=ao_from_h(h,ppm,.005,.8); rgb=rgb*(.6+.4*ao[...,None])*1.12
    save('bullet_concrete'+(f'_{k}' if k else ''),(S,S),rgb,a,h=h,ao=ao,rough=.93-.0*g,na=np.maximum(np.maximum(inside,fl),cr*.8),ss=3)
def tile(k):
    r=rgen(f'btl{k}'); S=.24; N=1024; ppm=N/S; x,y=grid(N,N,ppm); rr=np.hypot(x,y); th=np.arctan2(y,x)
    R0=[.019,.027,.014,.034,.023,.03][k]; Rh=[.007,.011,.006,.013,.008,.012][k]; n=int(r.integers(7,13)); L=[.05,.075,.045,.085,.06,.07][k]
    segs,ths=crackset(r,(N/2,N/2),n,L,ppm,.55,.10,.006)
    # polygonal glaze loss: straight-edged shards between crack directions
    rad=R0*r.uniform(.55,1.5,n); an=np.r_[ths,ths[0]+2*np.pi]; rd=np.r_[rad,rad[0]]; t0=(th-ths[0])%(2*np.pi)+ths[0]; j=np.clip(np.searchsorted(an,t0,'right')-1,0,n-1)
    a0,a1,r0,r1=an[j],an[j+1],rd[j],rd[j+1]; pr=(r0*r1*np.sin(a1-a0))/np.maximum(1e-5,r0*np.sin(t0-a0)+r1*np.sin(a1-t0)); pr=np.clip(np.where((a1-a0)>2.2,R0,pr),R0*.45,R0*1.6)
    nz=fbm(r,N,N,.006*ppm,5,.62); edge=pr-rr+nz*.0005+ang_noise(r,th,18,3)*.0009
    spall=sm(0,.0004,edge)
    # extra detached chips along cracks
    for p,_,_ in segs:
        if r.random()<.4:
            q=p[int(len(p)*r.uniform(.3,.9))]; dd=np.hypot(x-(q[0]-N/2)/ppm,y-(q[1]-N/2)/ppm); aa=np.arctan2(y-(q[1]-N/2)/ppm,x-(q[0]-N/2)/ppm); rc=r.uniform(.0015,.0048); spall=np.maximum(spall,sm(rc,rc*.88,dd*np.maximum(.55,1+.3*ang_noise(r,aa,5,3))))
    i,pl,off,_=facets(r,N,N,(N/2,N/2),R0*ppm,26,ppm,.25)
    hole=sm(Rh,Rh*.8,rr*(1+.25*ang_noise(r,th,6,4))+nz*.0004)
    bis=-.0011-.0016*sm(R0,Rh,rr)+pl*.22+nz*.00012+off*.00012; hh=bis*spall-hole*(.0045+.004*sm(Rh,0,rr))*(1+.12*nz)
    # shards sit at slightly different angles
    sec=np.clip(np.searchsorted(ths,th%(2*np.pi)) ,0,n)%n if (ths>=0).all() and (ths<2*np.pi).all() else j
    ring=(rr*(1+.2*ang_noise(r,th,6,3))>L*.42).astype(int); sid=j*2+ring; tx,ty=r.normal(0,.016,(2,2*n+2)); near=sm(L*.95,L*.3,rr); hs=(x*tx[sid]+y*ty[sid])*near*(1-spall)
    cw=lines(N,N,[(p,2.6*w0,.7) for p,w0,_ in segs])
    # concentric arcs
    arcs=[]
    for q in range(r.integers(2,5)):
        rc=L*r.uniform(.3,.75); s=r.integers(0,n); a_,b_=an[s],an[s+1]
        if b_-a_>1.6: continue
        tt=np.linspace(a_,b_,8); rj=rc*(1+r.normal(0,.05,8)); arcs.append((np.c_[N/2+np.cos(tt)*rj*ppm,N/2+np.sin(tt)*rj*ppm],1.8,1.))
    cw=np.maximum(cw,lines(N,N,arcs))
    cr=cw*(1-spall); h=hh+hs-blur(cr,.8)*.0009
    g=fbm(r,N,N,.03*ppm,6,.6); bc_=mix(hexl('c9ad8a'),hexl('a98762'),np.clip(.45+.3*nz,0,1)); bc_=mix(bc_,hexl('e6ddcc'),np.clip(sm(.0022,0,edge)*.9+sm(.3,1.4,off)*.35,0,1)); mort=mix(hexl('8f8a80'),hexl('5d5850'),np.clip(.5+.35*nz,0,1)); mort=mix(mort,hexl('2a2724'),sm(.6*Rh,0,rr)*.8)
    body=mix(bc_,mort,hole); halo=np.exp(-np.maximum(rr-R0*.6,0)/.012)*np.clip(.5+.3*g,0,1)*.42
    dirt=mix(hexl('2b2620'),hexl('6b5f50'),np.clip(.4+.3*g,0,1))
    a=np.maximum(np.maximum(spall,hole),np.maximum(cr*.9,halo*(1-spall))); rgb=mix(hexl('ddd6c8'),dirt,cr); rgb=mix(rgb,body,np.maximum(spall,hole))
    ao=ao_from_h(h,ppm,.003,1.2); rgb=rgb*(.4+.6*ao[...,None]); na=np.maximum(np.maximum(spall,hole),np.maximum(cr,near*.55*(rr<L)*sm(L,L*.7,rr)))
    rough=mix(mix(.16,.75,np.clip(halo*1.6,0,1)),.92,np.maximum(np.maximum(spall,hole),cr))
    save('bullet_tile'+(f'_{k}' if k else ''),(S,S),rgb,a,h=h,ao=ao,rough=rough,na=na,ss=2 if N==1024 else 1)
def metal(k):
    r=rgen(f'bm{k}'); S=.12; N=768; ppm=N/S; x,y=grid(N,N,ppm); graze=k==3; nz=fbm(r,N,N,.01*ppm,6,.6); fine=fbm(r,N,N,.0012*ppm,2)
    if graze: x2=(x+.004)/3.2; rr=np.hypot(np.where(x2<0,x2*2.2,x2),y)
    else: rr=np.hypot(x,y)
    th=np.arctan2(y,x); Rh=[.0052,.0058,.0,.0,.0046,.0055][k]; dent=[.016,.02,.013,.007,.013,.024][k]; dd=[.0035,.005,.0032,.0016,.003,.0055][k]
    h=-dd*np.exp(-(rr/dent)**2*1.3); m=1+.10*ang_noise(r,th,6,3)
    if Rh:
        rh=rr*m; pet=ang_noise(r,th,7,3); lip=np.exp(-((rh-Rh*1.25)/(.0011))**2)*(.0011+.0007*pet); h+=lip; hole=sm(Rh,Rh*.9,rh); h-=hole*.007
    else: hole=np.zeros_like(rr); h+=nz*.00016*sm(.012,.0,rr)
    bare_r=[.0098,.0125,.0085,.0056,.009,.013][k]; e=rr*(1+.2*ang_noise(r,th,8,5,.75))+nz*.0008; bare=sm(bare_r,bare_r*.96,e); prim=sm(bare_r*1.28,bare_r*1.22,e+fbm(r,N,N,.004*ppm,4)*.0005)*(1-bare)
    h-=(bare*.0002+prim*.0001); streak=ang_noise(r,th,90,3,.8); 
    steel=mix(hexl('c8c6c2'),hexl('8e8c89'),np.clip(.4+.25*streak+.15*fine,0,1)); lead=sm(bare_r*.9,Rh,rr)*np.clip(.5+.4*streak,0,1); steel=mix(steel,hexl('5b5a5b'),lead*.7)
    rust=np.clip(.2+.3*nz,0,1)*bare*sm(bare_r*.6,bare_r,e); rgb=mix(hexl('74382a') if k%2==0 else hexl('9a968c'),hexl('6b655c'),np.clip(.3+.2*nz,0,1)); soot=np.exp(-(np.maximum(rr-bare_r*.8,0)/.009))*np.clip(.55+.25*nz+.15*streak,0,1)*.55
    rgb=mix(hexl('2a2826'),rgb,np.clip(prim,0,1)); rgb=mix(rgb,steel,bare); rgb=mix(rgb,hexl('7a4a2a'),rust*.35); rgb=mix(rgb,hexl('060606'),hole)
    a=np.maximum(np.maximum(bare,prim),np.maximum(hole,soot)); dentm=sm(dent*2.0,dent*.9,rr)
    met=bare*(1-hole)*(1-.35*rust); ao=mix(ao_from_h(h,ppm,.003,.8),.15,hole)
    save('bullet_metal'+(f'_{k}' if k else ''),(S,S),rgb,a,h=blur(h,.8)+fine*.000006*bare,ao=ao,rough=mix(mix(.45,.34+.1*np.clip(streak,-1,1),bare),.9,hole),metal=met,na=np.maximum(dentm*.45,np.maximum(np.maximum(bare,prim),hole)),ss=3)
def glass(k):
    r=rgen(f'bg{k}'); S=.42; N=1536; ppm=N/S; x,y=grid(N,N,ppm); rr=np.hypot(x,y); th=np.arctan2(y,x); n=int(r.integers(11,20)); L=[.12,.17,.1,.16,.19][k]; Rh=[.005,.007,.0045,.009,.006][k]
    segs,ths=crackset(r,(N/2,N/2),n,L,ppm,.5,.035,.012); S2=[(p,2.4,.6) for p,_,_ in segs]
    rings=np.cumsum(r.uniform(.008,.024,9))*L/.13+Rh*1.8
    for rc in rings:
        for q in range(n):
            a0,a1=ths[q],ths[(q+1)%n]+(2*np.pi if q==n-1 else 0)
            if r.random()<np.exp(-rc/(L*.42))*1.05 and rc<L*.8: 
                j0,j1=rc*(1+r.normal(0,.10)),rc*(1+r.normal(0,.10)); S2.append((np.array([[N/2+np.cos(a0)*j0*ppm,N/2+np.sin(a0)*j0*ppm],[N/2+np.cos((a0+a1)/2)*(j0+j1)/2*.985*ppm,N/2+np.sin((a0+a1)/2)*(j0+j1)/2*.985*ppm],[N/2+np.cos(a1)*j1*ppm,N/2+np.sin(a1)*j1*ppm]]),2.,1.4))
    cr=lines(N,N,S2); glow=blur(cr,3.5)*.55; nz=fbm(r,N,N,.004*ppm,5,.7); rm=rr*(1+.25*ang_noise(r,th,11,4,.7)); crush=sm(Rh*3.6,Rh*1.2,rm); hole=sm(Rh,Rh*.86,rm)
    var=np.clip(.72+.35*fbm(r,N,N,.02*ppm,4),.15,1.); a=np.clip(np.maximum(cr*.92*var,glow*.5*var)+crush*np.clip(.72+.3*nz,0,1),0,.97)
    sec=((np.searchsorted(ths%(2*np.pi) if False else ths,(th-ths[0])%(2*np.pi)+ths[0])-1)%n); tilt=r.normal(0,1,(2,n)); near=sm(L*.9,L*.25,rr)
    h=(x*tilt[0][sec]+y*tilt[1][sec])*.012*near-blur(cr,1.2)*.0006+nz*.0002*crush-hole*.004
    rgb=mix(hexl('b9c8c4'),hexl('f2f6f4'),np.clip(.45+.3*nz+cr*.4,0,1)); a=mix(a,.96,hole); rgb=mix(rgb,hexl('0b0d0d'),hole)
    save('bullet_glass'+(f'_{k}' if k else ''),(S,S),rgb,a,h=h,ao=mix(1.,.3,hole),rough=mix(.12,.7,np.clip(cr+crush,0,1)),na=np.maximum(np.maximum(cr,crush),near*.6),ss=3)
def wood(k):
    r=rgen(f'bw{k}'); S=.16; N=768; ppm=N/S; x,y=grid(N,N,ppm); nz=fbm(r,N,N,.012*ppm,6,.6); fib=fbm(r,N,N,.0011*ppm,3,.7,(26,1)); fib2=fbm(r,N,N,.004*ppm,3,.6,(14,1))
    Rh=[.005,.006,.0045,.0055][k]; L=[.034,.046,.026,.055][k]; W=[.009,.012,.0075,.010][k]; ey=y+fib2*.0012; el=np.where(x<0,L*r.uniform(.6,1.),L*r.uniform(.7,1.1)); q=np.sqrt((x/el)**2+(ey/(W*(1+.35*fib2)))**2)+fib*.10
    torn=sm(1.,.93,q); rr=np.hypot(x,y); hole=sm(Rh,Rh*.85,rr+fib*.0004); bigs=sm(1.7,1.5,q+fib*.25)*(fib2>.55)*(1-torn)
    h=(-.0028*(1-np.clip(q,0,1)**1.4)-.0006)*torn+fib*.00038*torn-hole*.01+bigs*.0008*(1+.5*fib)
    segs=[]
    for s in(-1,1):
        for _ in range(3): 
            p=np.array([N/2+s*Rh*ppm,N/2+r.normal(0,W*.4)*ppm]); pts=[p]
            for _ in range(12): p=p+np.array([s*L*ppm*r.uniform(.08,.17),r.normal(0,.0005)*ppm]); pts.append(p)
            segs.append((np.array(pts),2.6,.6))
    cr=lines(N,N,segs); h-=cr*.0012
    rgb=mix(hexl('d8b17c'),hexl('9a6d3e'),np.clip(.42+.26*fib+.2*fib2,0,1)); rgb=mix(rgb,hexl('4a3220'),np.clip(sm(.012,.004,rr)*.7,0,1)); rgb=mix(rgb,hexl('2a1b10'),np.clip(cr,0,1)*.9*(1-hole)); rgb=mix(rgb,hexl('0a0705'),hole)
    smud=np.exp(-rr/.012)*.4*np.clip(.6+.3*nz,0,1); a=np.maximum(np.maximum(torn,bigs*.9),np.maximum(cr*.9,np.maximum(hole,smud*(1-torn)))); rgb=mix(hexl('2b211a'),rgb,np.clip(np.maximum(np.maximum(torn,bigs),np.maximum(cr,hole)),0,1)); ao=ao_from_h(h,ppm,.003,1.)
    save('bullet_wood'+(f'_{k}' if k else ''),(S,S),rgb*(.45+.55*ao[...,None]),a,h=blur(h,.6),ao=ao,rough=.88,na=np.maximum(np.maximum(torn,bigs),cr),ss=3)
for f,n in((concrete,6),(tile,6),(metal,6),(glass,5),(wood,4)):
    for k in range(n): 
        g=(lambda f,k:lambda:f(k))(f,k); g.__name__=f'{f.__name__}{k}'; globals()[g.__name__]=g; JOBS[g.__name__]=(g,(),())
if __name__=='__main__': main('bullets')
