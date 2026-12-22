#!/usr/bin/env python3
"""zipget.py URL list [regex] | get REGEX OUTDIR — remote zip partial extraction via HTTP range requests"""
import sys,re,os,io,zipfile,urllib.request
class R(io.RawIOBase):
    def __init__(s,u):
        s.u=u; s.p=0; r=urllib.request.urlopen(urllib.request.Request(u,method='HEAD')); s.u=r.geturl(); s.n=int(r.headers['Content-Length']); s.c={}
    def seekable(s): return True
    def readable(s): return True
    def seek(s,o,w=0): s.p=o if w==0 else s.p+o if w==1 else s.n+o; return s.p
    def tell(s): return s.p
    def rng(s,a,b):
        for k in range(5):
            try: return urllib.request.urlopen(urllib.request.Request(s.u,headers={'Range':f'bytes={a}-{b-1}'}),timeout=120).read()
            except Exception as e: err=e
        raise err
    def readinto(s,b):
        d=s.rng(s.p,min(s.n,s.p+len(b))) if s.p<s.n else b''; b[:len(d)]=d; s.p+=len(d); return len(d)
z=zipfile.ZipFile(io.BufferedReader(R(sys.argv[1]),1<<20))
rx=re.compile(sys.argv[3] if len(sys.argv)>3 else '.')
for i in z.infolist():
    if not rx.search(i.filename): continue
    print(i.filename,i.file_size,i.compress_size,flush=True)
    if sys.argv[2]=='get' and not i.is_dir():
        o=os.path.join(sys.argv[4],os.path.basename(i.filename))
        if not os.path.exists(o): open(o,'wb').write(z.read(i))
