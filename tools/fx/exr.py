"""Minimal reader for uncompressed/ZIP scanline EXR (all the Unity Labs flipbooks need)."""
import struct,zlib,numpy as np
def read(fn):
    b=open(fn,'rb').read(); assert b[:4]==b'\x76\x2f\x31\x01'; o=8; H={}
    while b[o]:
        e=b.index(0,o); n=b[o:e].decode(); o=e+1; e=b.index(0,o); o=e+1; s=struct.unpack_from('<i',b,o)[0]; o+=4
        if n=='channels': # Unity's writer stores a wrong size here: walk the list instead
            p=o
            while b[p]: p=b.index(0,p)+17
            s=p+1-o
        H[n]=b[o:o+s]; o+=s
    o+=1; ch=[]; c=H['channels']; p=0
    while c[p]: e=c.index(0,p); ch.append((c[p:e].decode(),struct.unpack_from('<i',c,e+1)[0])); p=e+17
    x0,y0,x1,y1=struct.unpack('<4i',H['dataWindow']); w,h=x1-x0+1,y1-y0+1; comp=H['compression'][0]; lines={0:1,1:1,2:1,3:16}[comp]
    assert len({t for _,t in ch})==1; dt={1:'<f2',2:'<f4'}[ch[0][1]]; bpp=np.dtype(dt).itemsize
    nb=(h+lines-1)//lines; off=struct.unpack_from(f'<{nb}Q',b,o); out=np.zeros((h,w,len(ch)),np.float32)
    for q in off:
        y,s=struct.unpack_from('<ii',b,q); y-=y0; n=min(lines,h-y); raw=b[q+8:q+8+s]; full=n*w*len(ch)*bpp
        if comp and s<full:
            assert comp in(2,3); d=np.frombuffer(zlib.decompress(raw),np.uint8).astype(np.int64); d[1:]-=128; d=(np.cumsum(d)&255).astype(np.uint8)
            m=(len(d)+1)//2; u=np.empty(len(d),np.uint8); u[0::2]=d[:m]; u[1::2]=d[m:]; raw=u.tobytes()
        out[y:y+n]=np.frombuffer(raw,dt,n*w*len(ch)).reshape(n,len(ch),w).transpose(0,2,1)
    names=[c for c,_ in ch]; idx=[names.index(k) for k in 'RGBA' if k in names] or [0]
    return out[...,idx],names
