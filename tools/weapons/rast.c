// z-buffer triangle rasteriser: X = n*3 (px,py,depth[smaller=near]); out: id (tri or -1), bary u,v
#include <math.h>
#include <stdint.h>
void rast(const float*X,const int32_t*F,int nf,int W,int H,int32_t*id,float*bu,float*bv,float*z,int persp){
 for(long i=0;i<(long)W*H;i++){id[i]=-1;z[i]=1e30f;}
 for(int f=0;f<nf;f++){const float*a=X+3*F[3*f],*b=X+3*F[3*f+1],*c=X+3*F[3*f+2];
  if(persp&&(a[2]<=.01f||b[2]<=.01f||c[2]<=.01f))continue;
  double d=(double)(b[0]-a[0])*(c[1]-a[1])-(double)(b[1]-a[1])*(c[0]-a[0]); if(fabs(d)<1e-12)continue;
  int x0=floorf(fminf(a[0],fminf(b[0],c[0]))),x1=ceilf(fmaxf(a[0],fmaxf(b[0],c[0]))),y0=floorf(fminf(a[1],fminf(b[1],c[1]))),y1=ceilf(fmaxf(a[1],fmaxf(b[1],c[1])));
  if(x0<0)x0=0;if(y0<0)y0=0;if(x1>=W)x1=W-1;if(y1>=H)y1=H-1;
  for(int y=y0;y<=y1;y++)for(int x=x0;x<=x1;x++){double px=x+.5-a[0],py=y+.5-a[1];double u=(px*(c[1]-a[1])-py*(c[0]-a[0]))/d,v=(py*(b[0]-a[0])-px*(b[1]-a[1]))/d;
   if(u<-1e-6||v<-1e-6||u+v>1+1e-6)continue;double zz;
   if(persp){double iz=(1-u-v)/a[2]+u/b[2]+v/c[2];zz=1/iz;u=u/b[2]*zz;v=v/c[2]*zz;}else zz=a[2]*(1-u-v)+b[2]*u+c[2]*v;
   long i=(long)y*W+x;if(zz<z[i]){z[i]=zz;id[i]=f;bu[i]=u;bv[i]=v;}}}
}
