"""tiny hard-surface mesh kit (numpy): lathes and bevelled boxes with smooth-group splits, UVs and COLOR_0 wear masks (b = edge)."""
import numpy as np
def merge(ps):
    o=dict(P=[],N=[],uv=[],C=[],I=[]); n=0
    for p in ps:
        for k in('P','N','uv','C'): o[k].append(p[k])
        o['I'].append(p['I']+n); n+=len(p['P'])
    r={k:np.concatenate(v) for k,v in o.items()}; r['mat']=ps[0]['mat']; return r
def xf(p,R=None,t=(0,0,0)):
    p=dict(p); R=np.eye(3) if R is None else R; p['P']=p['P']@R.T+np.array(t,float); p['N']=p['N']@R.T; return p
def lathe(prof,mat,seg=40,crease=25,wear=.6,uvs=40.):
    """prof: [(z,r)] along the axis, revolved about Z. Creased where the profile bends > crease°. Edge rings get wear."""
    pr=np.array(prof,float); m=len(pr); d=np.diff(pr,axis=0); L=np.linalg.norm(d,axis=1); d/=np.maximum(L,1e-9)[:,None]; nrm=np.stack([-d[:,1],d[:,0]],1) # outward (z,r) normal for increasing z
    P=[];N=[];UV=[];C=[];I=[]; th=np.linspace(0,2*np.pi,seg+1); s=0; n=0
    for i in range(m-1):
        if L[i]<1e-7: continue
        ns=[]
        for k,j in((i,i-1),(i+1,i+1)):
            a=nrm[i].copy()
            if 0<=j<m-1 and L[j]>1e-7 and nrm[i]@nrm[j]>np.cos(np.radians(crease)): a=a+nrm[j]; a/=np.linalg.norm(a)
            ns.append((a,not(0<=j<m-1 and L[j]>1e-7 and nrm[i]@nrm[j]>np.cos(np.radians(crease)))))
        for k in(0,1):
            z,r=pr[i+k]; a,e=ns[k]; P.append(np.stack([r*np.cos(th),r*np.sin(th),np.full_like(th,z)],1)); N.append(np.stack([a[1]*np.cos(th),a[1]*np.sin(th),np.full_like(th,a[0])],1)); UV.append(np.stack([th/(2*np.pi)*max(.2,2*np.pi*pr[:,1].max()*uvs),np.full_like(th,(s+k*L[i])*uvs)],1)); C.append(np.tile([.25,0,wear if e else .05,1.],(seg+1,1)))
        a=np.arange(seg); b=n+seg+1; I.append(np.stack([n+a,n+a+1,b+a,n+a+1,b+a+1,b+a],1).ravel()); n+=2*(seg+1); s+=L[i]
    p=dict(P=np.concatenate(P),N=np.concatenate(N),uv=np.concatenate(UV),C=np.concatenate(C),I=np.concatenate(I).astype(np.uint32),mat=mat); return fixwind(p)
def fixwind(p):
    I=p['I'].reshape(-1,3); a,b,c=(p['P'][I[:,k]] for k in range(3)); f=np.cross(b-a,c-a); g=(f*(p['N'][I].sum(1))).sum(1)<0; I[g]=I[g][:,[0,2,1]]; keep=np.linalg.norm(f,axis=1)>1e-14; p['I']=I[keep].ravel(); return p
def box(sx,sy,sz,b,mat,wear=.7,uvs=40.):
    """bevelled box centred at 0, rounded edges (2 segments)"""
    P=[];N=[];UV=[];C=[];I=[];n=0; h=np.array([sx,sy,sz])/2; b=min(b,h.min()*.98); g=[-1,-1+1e-9]; q=np.array([-1,-.5,0,0,.5,1.]) # corner params
    for ax in range(3):
        u,v=(ax+1)%3,(ax+2)%3
        for sg in(-1,1):
            G=[]
            for i in range(6):
                for j in range(6):
                    c=np.zeros(3); du=q[i] if i<3 else q[i]; dv=q[j]; c[u]=(h[u]-b)*(-1 if i<3 else 1); c[v]=(h[v]-b)*(-1 if j<3 else 1); c[ax]=sg*(h[ax]-b)
                    d=np.zeros(3); d[u]=np.tan(du*np.pi/4); d[v]=np.tan(dv*np.pi/4); d[ax]=sg; d/=np.linalg.norm(d); P.append(c+d*b); N.append(d); UV.append([P[-1][u]*uvs,P[-1][v]*uvs]); C.append([.25,0,wear*(max(abs(du),abs(dv))),1.])
            for i in range(5):
                for j in range(5): a=n+i*6+j; I+= [a,a+1,a+6,a+1,a+7,a+6]
            n+=36
    return fixwind(dict(P=np.array(P),N=np.array(N),uv=np.array(UV),C=np.array(C),I=np.array(I,np.uint32),mat=mat))
def ry(d): a=np.radians(d); return np.array([[np.cos(a),0,np.sin(a)],[0,1,0],[-np.sin(a),0,np.cos(a)]])
def rx(d): a=np.radians(d); return np.array([[1,0,0],[0,np.cos(a),-np.sin(a)],[0,np.sin(a),np.cos(a)]])
def rz(d): a=np.radians(d); return np.array([[np.cos(a),-np.sin(a),0],[np.sin(a),np.cos(a),0],[0,0,1]])
def knurl(z0,z1,r,n,dep=.0004):
    z=np.linspace(z0,z1,2*n+1); return [(a,r-(dep if i%2 else 0)) for i,a in enumerate(z)]
