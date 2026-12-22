"""tune.py — surgical edits on the generated layout (keeps every other instance exactly where it is): layout_952.json → layout.json"""
import json,math,os
from collections import Counter
os.chdir(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))); J=json.load(open('work/props/layout_952.json')); I=J['instances']; C=J['collision']
qm=lambda a,b:[a[3]*b[0]+a[0]*b[3]+a[1]*b[2]-a[2]*b[1],a[3]*b[1]-a[0]*b[2]+a[1]*b[3]+a[2]*b[0],a[3]*b[2]+a[0]*b[1]-a[1]*b[0]+a[2]*b[3],a[3]*b[3]-a[0]*b[0]-a[1]*b[1]-a[2]*b[2]]
def find(L,n,x,z,key,r=.6):
    c=sorted((math.hypot(o['pos'][0]-x,o['pos'][2]-z),k) for k,o in enumerate(L) if key(o)==n); return c[0][1] if c and c[0][0]<r else None
gi=lambda o:o['glb'].split('/')[-1][:-4]; gc=lambda o:o['name']
def rm(n,x,z):
    k=find(I,n,x,z,gi); c=find(C,n,x,z,gc,.9); print('rm',n,x,z,k is not None,c is not None)
    if k is not None: I.pop(k)
    if c is not None: C.pop(c)
def mv(n,x,z,dx=0,dz=0,turn=0):
    i=I[find(I,n,x,z,gi)]; k=find(C,n,x,z,gc,.9); q=[0,math.sin(turn/2),0,math.cos(turn/2)]; px,pz=i['pos'][0],i['pos'][2]; i['pos'][0]+=dx; i['pos'][2]+=dz; i['rot']=qm(q,i['rot'])
    if k is not None: c=C[k]; a,b=c['pos'][0]-px,c['pos'][2]-pz; s,t=math.sin(turn),math.cos(turn); c['pos'][0]=px+dx+a*t+b*s; c['pos'][2]=pz+dz-a*s+b*t; c['rot']=qm(q,c['rot']); c['center']=c['pos'][:]; c['yaw']+=turn
exec(open('work/props/tune_ops.txt').read())
json.dump(J,open('work/props/layout.json.tmp','w')); os.replace('work/props/layout.json.tmp','work/props/layout.json'); print('instances',len(I),'colliders',len(C))
