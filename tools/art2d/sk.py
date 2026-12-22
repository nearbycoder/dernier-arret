"""skia canvas helpers. y down, units = design units scaled by `s` px/unit."""
from lib import *; import skia
FD=R+'/work/art2d/fonts/'; _T={}
def tf(name,wght=None,wdth=None):
    k=(name,wght,wdth)
    if k not in _T:
        f=[x for x in sorted(os.listdir(FD)) if x.lower().startswith(name.lower())]
        assert f,name; f=min(f,key=len) if '-' not in name and '[' not in name else f[0]; q=FD+f
        if (wght or wdth) and '[' in f: # static instance via fontTools (skia-python ignores the axes on macOS)
            q=f'{FD}../cache/inst_{f.split("[")[0]}_{wght}_{wdth}.ttf'
            if not os.path.exists(q):
                from fontTools import ttLib; from fontTools.varLib import instancer
                T=ttLib.TTFont(FD+f); ax={x.axisTag:x for x in T['fvar'].axes}; loc={t:x.defaultValue for t,x in ax.items()}
                if wght and 'wght' in ax: loc['wght']=min(max(wght,ax['wght'].minValue),ax['wght'].maxValue)
                if wdth and 'wdth' in ax: loc['wdth']=min(max(wdth,ax['wdth'].minValue),ax['wdth'].maxValue)
                instancer.instantiateVariableFont(T,loc,inplace=True); tmp=f'{q}.{os.getpid()}'; T.save(tmp); os.replace(tmp,q)
        t=skia.Typeface.MakeFromFile(q)
        _T[k]=t
    return _T[k]
def col(h,a=1.):
    if not isinstance(h,str): return h
    h=h.lstrip('#'); return skia.Color(int(h[:2],16),int(h[2:4],16),int(h[4:6],16),int(255*a))
class C:
    def __init__(s,w,h,scale=1.,bg=None):
        s.W,s.H=int(round(w*scale)),int(round(h*scale)); s.w,s.h=w,h; s.k=scale; s.surf=skia.Surface(s.W,s.H); s.c=s.surf.getCanvas(); s.c.scale(scale,scale)
        if bg: s.c.clear(col(bg))
    def P(s,c,a=1.,stroke=0,cap=True,blur=0,shader=None,mode=None):
        p=skia.Paint(AntiAlias=True)
        p.setColor(col(c,a) if c else skia.ColorBLACK)
        if shader is not None: p.setShader(shader); p.setAlphaf(a)
        if stroke: p.setStyle(skia.Paint.kStroke_Style); p.setStrokeWidth(stroke); p.setStrokeCap(skia.Paint.kRound_Cap if cap else skia.Paint.kButt_Cap); p.setStrokeJoin(skia.Paint.kRound_Join if cap else skia.Paint.kMiter_Join)
        if blur: p.setMaskFilter(skia.MaskFilter.MakeBlur(skia.kNormal_BlurStyle,blur))
        if mode: p.setBlendMode(mode)
        return p
    def font(s,f,size,wght=None,wdth=None,sx=1.,skew=0): F=skia.Font(tf(f,wght,wdth),size); F.setSubpixel(True); F.setEdging(skia.Font.Edging.kAntiAlias); F.setScaleX(sx); F.setSkewX(skew); return F
    def width(s,t,F,ls=0): return F.measureText(t)+ls*max(0,len(t)-1)
    def text(s,t,x,y,f,size,c='000000',al='l',ls=0,wght=None,wdth=None,sx=1.,skew=0,fit=None,a=1.,stroke=0,paint=None):
        """baseline text; fit = max width (shrinks scaleX)"""
        F=s.font(f,size,wght,wdth,sx,skew); w=s.width(t,F,ls)
        if fit and w>fit: F.setScaleX(sx*fit/w); ls*=fit/w; w=s.width(t,F,ls)
        x-= {'l':0,'c':w/2,'r':w}[al]; p=paint or s.P(c,a,stroke)
        if ls==0: s.c.drawString(t,x,y,F,p)
        else:
            for ch in t: s.c.drawString(ch,x,y,F,p); x+=F.measureText(ch)+ls
        return w
    def para(s,t,x,y,w,f,size,c='000000',lead=1.25,al='l',**k):
        F=s.font(f,size,k.get('wght'),k.get('wdth'),k.get('sx',1.)); 
        for line in t.split('\n'):
            cur=''
            for word in line.split(' '):
                n=(cur+' '+word).strip()
                if F.measureText(n)>w and cur: s.text(cur,x if al=='l' else x+w/2 if al=='c' else x+w,y,f,size,c,al,**k); y+=size*lead; cur=word
                else: cur=n
            s.text(cur,x if al=='l' else x+w/2 if al=='c' else x+w,y,f,size,c,al,**k); y+=size*lead
        return y
    def rect(s,x,y,w,h,c,r=0,**k): s.c.drawRoundRect(skia.Rect.MakeXYWH(x,y,w,h),r,r,s.P(c,**k))
    def circ(s,x,y,r,c,**k): s.c.drawCircle(x,y,r,s.P(c,**k))
    def line(s,x0,y0,x1,y1,c,w,**k): s.c.drawLine(x0,y0,x1,y1,s.P(c,stroke=w,**k))
    def poly(s,pts,c,close=True,**k):
        p=skia.Path(); p.moveTo(*pts[0]); [p.lineTo(*q) for q in pts[1:]]; close and p.close(); s.c.drawPath(p,s.P(c,**k))
    def svg(s,d,c,x=0,y=0,k=1.,**kw):
        p=skia.ParsePath.FromSVGString(d) if hasattr(skia,'ParsePath') else skia.Path(); s.c.save(); s.c.translate(x,y); s.c.scale(k,k); s.c.drawPath(p,s.P(c,**kw)); s.c.restore()
    def grad(s,x0,y0,x1,y1,cs,pos=None): return skia.GradientShader.MakeLinear([skia.Point(x0,y0),skia.Point(x1,y1)],[col(c) if isinstance(c,str) else c for c in cs],pos)
    def rgrad(s,x,y,r,cs,pos=None): return skia.GradientShader.MakeRadial(skia.Point(x,y),r,[col(c) if isinstance(c,str) else c for c in cs],pos)
    def rot(s,a,x=0,y=0): 
        class _:
            def __enter__(q): s.c.save(); s.c.rotate(a,x,y)
            def __exit__(q,*e): s.c.restore()
        return _()
    def arr(s): 
        a=s.surf.makeImageSnapshot().toarray(colorType=skia.kRGBA_8888_ColorType,alphaType=skia.kUnpremul_AlphaType).astype(f32)/255; return a
