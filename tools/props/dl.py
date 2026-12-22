import json,gzip,os,urllib.request,sys
from concurrent.futures import ThreadPoolExecutor
P=json.load(gzip.open('work/objaverse/object-paths.json.gz')); M=json.load(open('work/obja.json'))
def g(u):
    d=f'work/src/objaverse/{u}'; os.makedirs(d,exist_ok=True); f=f'{d}/{u}.glb'
    assert M[u]['l'] in('by','cc0','by-sa'),(u,M[u]['l'])
    if not os.path.exists(f):
        for _ in range(4):
            try: urllib.request.urlretrieve('https://huggingface.co/datasets/allenai/objaverse/resolve/main/'+P[u],f+'.part'); os.rename(f+'.part',f); break
            except Exception as e: err=e
        else: print('FAIL',u,err); return
    print(u,round(os.path.getsize(f)/1e6,1),M[u]['l'],M[u]['n'][:40],flush=True)
us=[u for a in sys.argv[1:] for u in (open(a).read().split() if os.path.exists(a) else [a])]
with ThreadPoolExecutor(10) as ex: list(ex.map(g,us))
print('ALLDONE')
