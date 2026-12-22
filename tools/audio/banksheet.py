"""banksheet.py out.png bank key[ key...] -> all variants of the given groups"""
import sys; from sheet import *
import json
out,bank=sys.argv[1:3]; b=json.load(open(f'{OUT}/{bank}/bank.json'))['groups']; it=[]
for k in sys.argv[3:]:
    for f in b[k]['files']: x=load(f'{OUT}/{bank}/{f}'); it.append((f"{f[:-4]} {len(x)/SR:.2f}s lu{b[k]['lu']:.0f}",x))
sheet(out,it,8,False)
