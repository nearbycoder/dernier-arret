import sys; sys.path.insert(0,__file__.rsplit('/',1)[0]); from zcore import *
b=base(); V=conform(morph(macro(gender=1,weight=.35,muscle=.45))); body=b['G']==list(b['names']).index('body'); F,FT=tri_quads(b['F'][body],b['FT'][body]); X=weights_mh(); N=vnormals(V,F)
v,t,f,n,x=unweld(V,b['T'],F,FT,N,X); t=t*[1,-1]+[0,1]
P,E=shared(); [print(f'{n:12s}',PAR[n],np.round(P[i],4)) for i,n in enumerate(J)]
print('bbox',v.min(0),v.max(0),'tris',len(f))
g=Glb(); m=g.material('body_skin',color=zimg(r'skins/young_caucasian_male2/.*diffuse2.png').convert('RGB'),rough=.55,extras={'kind':'skin','surface':'flesh','wetness':.3}); g.mesh('body',[g.prim(v,f,n,t,m,x)]); g.save(W+'/glb/placeholder.glb')
