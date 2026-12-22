import os,sys,re; sys.path.insert(0,os.path.dirname(__file__)); from build import Writer; from shapes import *
src=open('src/weapons/test.ts').read(); num=r'\[([-\d., ]+)\]'; w=Writer(); r=w.node('root'); M={}; P=[]
for i,m in enumerate(re.finditer(rf"B\({num}, {num}, '(\w+)', {num}(?:, ([\d.]+))?(?:, ([\d.]+))?\)",src)):
    a,b,c=(np.array([float(x) for x in m[k].split(',')]) for k in(1,2,4)); n=f'{m[3]}_{i}'; M[n]=w.mat(n,color=[*c.tolist(),1],rough=float(m[5] or .8),metal=float(m[6] or 0),extras=dict(surface=m[3],detail=True,wetness=.3,grime=.4)); d=b-a; p=xf(box(*d,.012,n,wear=.3,uvs=1.),None,(a+b)/2); P.append(p)
w.node('room',r,mesh=w.mesh('room',P,M)); w.save('src/weapons/bench_room.glb'); print(len(P),'boxes')
