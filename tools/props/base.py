"""base.py → work/props/base.npz : level collision (without props) + train collision, from the level agent's own builder; snapshot fallback."""
import sys,os; ROOT=os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); sys.path[:0]=[ROOT+'/tools/level']; os.chdir(ROOT)
import numpy as np
import collide; from mound import mound; from lib import *
C=collide.base(lambda X,Z:mound(X,Z,False)); level=np.concatenate([t for v in C.t.values() for t in v])
D=collide.Col()
import json
pl=json.load(open('work/train/placement.json')) if os.path.exists('work/train/placement.json') else {}
for n,p in(('car_a',(1.7,0,11.5)),('car_b',(.1,0,-4.2))):
    R=np.eye(3) if n=='car_a' else rotY(np.radians(25.2))@rotZ(np.radians(-3.5))
    if n in pl: from scipy.spatial.transform import Rotation; p=pl[n]['pos']; R=Rotation.from_quat(pl[n]['rot']).as_matrix()
    for mn,P,N,uv,F in read_glb(f'public/assets/train/{n}_collision.glb')[0]: D.tri('metal',P@R.T+np.array(p,float),F)
cars=np.concatenate([t for v in D.t.values() for t in v]); np.savez_compressed('work/props/base.npz',level=level,cars=cars); print('level',len(level),'cars',len(cars),cars.reshape(-1,3).min(0),cars.reshape(-1,3).max(0))
