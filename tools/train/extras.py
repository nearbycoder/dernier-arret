import json
def lights(c,pub):
    """interior lamps in car-local GAME coords (after the 180° export turn). Origin = car centre at floor."""
    L=[]
    for i,l in enumerate(sorted(c.lights,key=lambda q:q['y'])):
        x,y,z=-l['x'],-l['y'],l['z']; fl=l['st']=='flicker'; bare=l['st'].startswith('bare')
        L.append(dict(name=f'car_a_tube_{i}',type='rect',pos=[round(x,3),round(z-.03,3),round(-y,3)],dir=[0,-1,0],right=[0,0,1],size=[1.2,.15 if not bare else .06],color=[1.0,.86,.66],intensity=8.0 if not bare else 20.,range=6.0,shadow='static' if i%2==0 else 'none',volumetric=.6,flicker='fluoro' if fl else 'none',flickerSeed=17+i,group=1 if fl else 0,realtime=True))
    json.dump(dict(space='car_a local, game axes (y up), origin centre at floor',lights=L),open(pub+'train_lights.json','w'),indent=1); print(len(L),'lights')

def info(pub='public/assets/train/'):
    """openings + anchors in glTF/game car-local coords (x,y,z), for AI pathing, fx and level dressing"""
    import configs,json
    out={}
    for n,cfg,f in(('car_a',configs.cfgA(),-1),('car_b',configs.cfgB(),1)):  # A is turned 180° on export
        D=[];W=[]
        for (sd,i),(l,r) in sorted(cfg['doors'].items()):
            y=[-6,-2,2,6][i]; a,b=.65*(-l),.65*r; w=(l+r)*.65*.92; D.append(dict(x=1.15*sd*f,z=round(-(y+(a+b)/2)*f,2),width=round(w,2),height=1.95,passable=w>.7))
        for (sd,i),st in sorted(cfg['wins'].items()):
            y=[-4,0,4][i//2]+(.64 if i%2 else -.64); W.append(dict(x=1.15*sd*f,y=1.36,z=round(-y*f,2),size=[1.12,.90],state=st,open=st in('broken','shards')))
        out[n]=dict(doors=D,windows=W,floorY=0.,railY=-1.0,aisle=dict(width=1.1,height=1.95))
    json.dump(out,open(pub+'train_info.json','w'),indent=1); return out
if __name__=='__main__':
    o=info(); print({k:(sum(d['passable'] for d in v['doors']),len(v['doors'])) for k,v in o.items()})
