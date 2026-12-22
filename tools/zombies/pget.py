#!/usr/bin/env python3
"""pget.py URL OUT [N] — segmented range download"""
import sys,os,urllib.request
from concurrent.futures import ThreadPoolExecutor
u,o=sys.argv[1:3]; N=int(sys.argv[3]) if len(sys.argv)>3 else 16
r=urllib.request.urlopen(urllib.request.Request(u,method='HEAD'),timeout=60); n=int(r.headers['Content-Length']); C=2<<20
d=bytearray(n)
def f(a):
    for k in range(8):
        try: b=urllib.request.urlopen(urllib.request.Request(u,headers={'Range':f'bytes={a}-{min(n,a+C)-1}'}),timeout=90).read(); d[a:a+len(b)]=b; return
        except Exception as e: err=e
    raise err
with ThreadPoolExecutor(N) as ex: list(ex.map(f,range(0,n,C)))
open(o+'.p','wb').write(d); os.rename(o+'.p',o); print(o,n)
