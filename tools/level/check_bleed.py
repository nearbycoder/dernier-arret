"""light bleeding between neighbouring lightmap charts: bilinear value at every architecture vertex vs the value a little inside its own triangle. usage: check_bleed.py"""
import numpy as np,pickle,glob
R=pickle.load(open('work/level/geo_baked.pkl','rb'))['res']; a=sum(np.load(f).astype(np.float32) for f in sorted(glob.glob('work/level/lm_g*.npy')))@np.array([.2126,.7152,.0722],np.float32); n=a.shape[0]
mips=[a]; 
for _ in range(3): b=mips[-1]; mips.append((b[::2,::2]+b[1::2,::2]+b[::2,1::2]+b[1::2,1::2])/4)
def bil(b,u):
    q=u*b.shape[0]-.5; i=np.floor(q).astype(int); f=q-i; g=lambda dx,dy:b[np.clip(i[:,1]+dy,0,b.shape[0]-1),np.clip(i[:,0]+dx,0,b.shape[0]-1)]; return (g(0,0)*(1-f[:,0])+g(1,0)*f[:,0])*(1-f[:,1])+(g(0,1)*(1-f[:,0])+g(1,1)*f[:,0])*f[:,1]
tot=np.zeros(4); cnt=0; per={}
for (g,m),r in R.items():
    if g in('street','hull') or r.get('UV2') is None or m in('sky','skydim'): continue
    T=r['UV2'][r['F']]; c=T.mean(1,keepdims=True); e=T.reshape(-1,2); ref=bil(mips[0],(T*.0+c).reshape(-1,2)); 
    v=[(bil(b,e)>3*ref+.03) for b in mips]; tot+=[x.sum() for x in v]; cnt+=len(e); per[m]=per.get(m,np.zeros(5))+np.r_[[x.sum() for x in v],len(e)]
print(f'{n}²: corners clearly brighter than their own triangle, by mip 0..3:',np.round(tot/cnt*100,2),'%')
for m,x in sorted(per.items(),key=lambda q:-q[1][0]/q[1][4])[:9]: print(f'  {m:10s}',np.round(x[:4]/x[4]*100,1),int(x[4]))
