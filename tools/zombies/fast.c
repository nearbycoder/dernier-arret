// clang -O3 -ffast-math -shared -o work/zombies/cache/fast.dylib tools/zombies/fast.c
#include <math.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
static inline float mn(float a,float b){return a<b?a:b;} static inline float mx(float a,float b){return a>b?a:b;}
// rasterise triangles P (n*3*2 pixel coords) with depth Z (n*3) → id (w*h, -1 empty), bary (w*h*2). zb is in/out (greater = nearer). conservative adds a tolerance in pixels
void raster(const float*P,const float*Z,int n,int w,int h,int32_t*id,float*ba,float*zb,float tol){
  for(int i=0;i<n;i++){const float*t=P+i*6; float A=(t[2]-t[0])*(t[5]-t[1])-(t[4]-t[0])*(t[3]-t[1]); if(fabsf(A)<1e-7f)continue; float iA=1/A;
    int x0=(int)floorf(mn(t[0],mn(t[2],t[4]))-tol),x1=(int)ceilf(mx(t[0],mx(t[2],t[4]))+tol),y0=(int)floorf(mn(t[1],mn(t[3],t[5]))-tol),y1=(int)ceilf(mx(t[1],mx(t[3],t[5]))+tol); if(x0<0)x0=0;if(y0<0)y0=0;if(x1>w-1)x1=w-1;if(y1>h-1)y1=h-1;
    float e=tol*sqrtf(fabsf(iA)); for(int y=y0;y<=y1;y++)for(int x=x0;x<=x1;x++){float X=x+.5f,Y=y+.5f; float b0=((t[2]-X)*(t[5]-Y)-(t[4]-X)*(t[3]-Y))*iA,b1=((t[4]-X)*(t[1]-Y)-(t[0]-X)*(t[5]-Y))*iA,b2=1-b0-b1; if(b0<-e||b1<-e||b2<-e)continue; float z=b0*Z[i*3]+b1*Z[i*3+1]+b2*Z[i*3+2]; int k=y*w+x; if(z<=zb[k])continue; zb[k]=z; id[k]=i; ba[k*2]=b0; ba[k*2+1]=b1;}}}
static inline uint32_t hs(int x,int y,int z,uint32_t s){uint32_t h=(uint32_t)x*374761393u+(uint32_t)y*668265263u+(uint32_t)z*2147483647u*1274126177u+(uint32_t)z*1911520717u+s*2654435761u; h=(h^(h>>13))*1274126177u; h^=h>>16; h*=2246822519u; return h^(h>>13);}
static inline float gr(uint32_t h,float x,float y,float z){switch(h&15){case 0:return x+y;case 1:return -x+y;case 2:return x-y;case 3:return -x-y;case 4:return x+z;case 5:return -x+z;case 6:return x-z;case 7:return -x-z;case 8:return y+z;case 9:return -y+z;case 10:return y-z;case 11:return -y-z;case 12:return x+y;case 13:return -y+z;case 14:return -x+y;default:return -y-z;}}
static float pn(float x,float y,float z,uint32_t s){int X=(int)floorf(x),Y=(int)floorf(y),Z=(int)floorf(z);x-=X;y-=Y;z-=Z;float u=x*x*x*(x*(x*6-15)+10),v=y*y*y*(y*(y*6-15)+10),w=z*z*z*(z*(z*6-15)+10);
#define L(a,b,t) ((a)+((b)-(a))*(t))
#define G(i,j,k) gr(hs(X+i,Y+j,Z+k,s),x-i,y-j,z-k)
  return L(L(L(G(0,0,0),G(1,0,0),u),L(G(0,1,0),G(1,1,0),u),v),L(L(G(0,0,1),G(1,0,1),u),L(G(0,1,1),G(1,1,1),u),v),w);}
void fbm(const float*P,int n,float f,int oct,float gain,uint32_t s,int ridged,float*o){for(int i=0;i<n;i++){float a=1,t=0,N=0,q=f;for(int k=0;k<oct;k++){float v=pn(P[i*3]*q+k*17.3f,P[i*3+1]*q-k*9.1f,P[i*3+2]*q+k*5.7f,s+k); if(ridged)v=1-2*fabsf(v); t+=a*v;N+=a;a*=gain;q*=2.03f;} o[i]=t/N;}}
// worley: o[n*3] = F1, F2, cell hash 0..1
void worley(const float*P,int n,float f,uint32_t s,float*o){for(int i=0;i<n;i++){float x=P[i*3]*f,y=P[i*3+1]*f,z=P[i*3+2]*f;int X=(int)floorf(x),Y=(int)floorf(y),Z=(int)floorf(z);float a=9,b=9;uint32_t c=0;for(int k=-1;k<2;k++)for(int j=-1;j<2;j++)for(int l=-1;l<2;l++){uint32_t h=hs(X+l,Y+j,Z+k,s);float dx=X+l+(h&1023)/1023.f-x,dy=Y+j+((h>>10)&1023)/1023.f-y,dz=Z+k+((h>>20)&1023)/1023.f-z,d=dx*dx+dy*dy+dz*dz;if(d<a){b=a;a=d;c=h;}else if(d<b)b=d;}o[i*3]=sqrtf(a);o[i*3+1]=sqrtf(b);o[i*3+2]=((c>>7)&4095)/4095.f;}}
// push-pull free dilation: fill empty texels (mask 0) from nearest filled neighbours, it iterations
void dilate(float*I,uint8_t*m,int w,int h,int c,int it){uint8_t*t=malloc((size_t)w*h);int d[8][2]={{1,0},{-1,0},{0,1},{0,-1},{1,1},{-1,1},{1,-1},{-1,-1}};for(;it--;){memcpy(t,m,(size_t)w*h);for(int y=0;y<h;y++)for(int x=0;x<w;x++){int k=y*w+x;if(t[k])continue;float s[8]={0};int n=0;for(int q=0;q<8;q++){int X=x+d[q][0],Y=y+d[q][1];if(X<0||Y<0||X>=w||Y>=h||!t[Y*w+X])continue;n++;for(int e=0;e<c;e++)s[e]+=I[(size_t)(Y*w+X)*c+e];}if(n){for(int e=0;e<c;e++)I[(size_t)k*c+e]=s[e]/n;m[k]=1;}}}free(t);}
// alpha-tested perspective raster: Z = 1/depth per corner; uv n*3*2; al = aw*ah uint8 or NULL; ids offset by off
void rastera(const float*P,const float*Z,const float*U,int n,int w,int h,int32_t*id,float*ba,float*zb,const uint8_t*al,int aw,int ah,int cut,int off){
  for(int i=0;i<n;i++){const float*t=P+i*6,*z=Z+i*3; if(z[0]<=0||z[1]<=0||z[2]<=0)continue; float A=(t[2]-t[0])*(t[5]-t[1])-(t[4]-t[0])*(t[3]-t[1]); if(fabsf(A)<1e-9f)continue; float iA=1/A;
    int x0=(int)floorf(mn(t[0],mn(t[2],t[4]))),x1=(int)ceilf(mx(t[0],mx(t[2],t[4]))),y0=(int)floorf(mn(t[1],mn(t[3],t[5]))),y1=(int)ceilf(mx(t[1],mx(t[3],t[5]))); if(x0<0)x0=0;if(y0<0)y0=0;if(x1>w-1)x1=w-1;if(y1>h-1)y1=h-1;
    for(int y=y0;y<=y1;y++)for(int x=x0;x<=x1;x++){float X=x+.5f,Y=y+.5f; float b0=((t[2]-X)*(t[5]-Y)-(t[4]-X)*(t[3]-Y))*iA,b1=((t[4]-X)*(t[1]-Y)-(t[0]-X)*(t[5]-Y))*iA,b2=1-b0-b1; if(b0<0||b1<0||b2<0)continue; float q0=b0*z[0],q1=b1*z[1],q2=b2*z[2],q=q0+q1+q2; int k=y*w+x; if(q<=zb[k])continue; q0/=q;q1/=q;q2/=q;
      if(al){const float*u=U+i*6; float a=u[0]*q0+u[2]*q1+u[4]*q2,b=u[1]*q0+u[3]*q1+u[5]*q2; a-=floorf(a);b-=floorf(b); int p=(int)(a*aw),r=(int)(b*ah); if(p>=aw)p=aw-1; if(r>=ah)r=ah-1; if(al[r*aw+p]<cut)continue;}
      zb[k]=q; id[k]=i+off; ba[k*2]=q0; ba[k*2+1]=q1;}}}
