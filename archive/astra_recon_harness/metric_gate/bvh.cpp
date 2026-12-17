// CPU BVH for exact point-to-triangle distance and first-hit line-of-sight tests.
#include <algorithm>
#include <cmath>
#include <numeric>
#include <vector>
using std::min; using std::max;
struct V {
    double x[3];
    double& operator[](int i){return x[i];}
    V operator-(V b) const {return {x[0]-b[0],x[1]-b[1],x[2]-b[2]};}
    V operator+(V b) const {return {x[0]+b[0],x[1]+b[1],x[2]+b[2]};}
    V operator*(double t) const {return {x[0]*t,x[1]*t,x[2]*t};}
};
double dot(V a,V b){return a[0]*b[0]+a[1]*b[1]+a[2]*b[2];}
V cross(V a,V b){return {a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]};}
double sq(V a){return dot(a,a);}
struct Tri {
    V a,b,c;
    V closest(V p) const {
        V u=b-a,v=c-a,w=p-a,n=cross(u,v);
        double s=dot(cross(w,v),n),t=dot(cross(u,w),n),D=sq(n);
        if(s>=0 && t>=0 && s+t<=D && D>0)return a+u*(s/D)+v*(t/D);
        auto proj=[&](V x,V y){V d=y-x;return x+d*std::clamp(dot(p-x,d)/max(1.e-30,sq(d)),0.,1.);};
        V x=proj(a,b),y=proj(b,c),z=proj(c,a);
        if(sq(y-p)<sq(x-p))x=y;
        return sq(z-p)<sq(x-p)?z:x;
    }
    double hit(V o,V d) const {
        V u=b-a,v=c-a,r=cross(d,v),w=o-a,q=cross(w,u);
        double det=dot(u,r);
        if(std::abs(det)<1.e-14)return INFINITY;
        double x=dot(w,r)/det,y=dot(d,q)/det,s=dot(v,q)/det;
        return x>=-1e-9 && y>=-1e-9 && x+y<=1+1e-9 && s>1e-6?s:INFINITY;
    }
};
struct Node {
    V lo,hi;
    int l=-1,r=-1,a,b;
    double distance(V p){
        double v=0;
        for(int j=0;j<3;j++){double h=max(0.,max(lo[j]-p[j],p[j]-hi[j])); v+=h*h;}
        return v;
    }
    bool intersects(V p,V d,double hi_t){
        double lo_t=0;
        for(int j=0;j<3;j++){
            if(std::abs(d[j])<1.e-14){
                if(p[j]<lo[j]-1e-9 || p[j]>hi[j]+1e-9)return false;
            } else {
                double a=(lo[j]-p[j])/d[j],b=(hi[j]-p[j])/d[j];
                lo_t=max(lo_t,min(a,b)); hi_t=min(hi_t,max(a,b));
                if(lo_t>hi_t+1.e-9)return false;
            }
        }
        return true;
    }
};
struct Tree {
    const Tri* f;
    std::vector<int> ix;
    std::vector<Node> nodes;
    Tree(const Tri* p,int n):f(p),ix(n){std::iota(ix.begin(),ix.end(),0);split(0,n);}
    int split(int a,int b){
        int k=nodes.size();nodes.emplace_back();Node z;
        z.a=a; z.b=b; z.lo=z.hi=f[ix[a]].a;
        for(int i=a;i<b;i++){
            auto q=f[ix[i]];
            for(auto v:{q.a,q.b,q.c}) for(int j=0;j<3;j++){
                z.lo[j]=min(z.lo[j],v[j]);z.hi[j]=max(z.hi[j],v[j]);
            }
        }
        if(b-a>8){
            V e=z.hi-z.lo;int j=0,m=(a+b)/2;
            for(int t=1;t<3;t++)if(e[t]>e[j])j=t;
            auto at=[&](int id){auto v=f[id];return v.a[j]+v.b[j]+v.c[j];};
            std::nth_element(ix.begin()+a,ix.begin()+m,ix.begin()+b,[&](int u,int v){return at(u)<at(v);});
            z.l=split(a,m);z.r=split(m,b);
        }
        nodes[k]=z;return k;
    }
    void nearest(int k,V p,double& d,V& result,int& id){
        Node& z=nodes[k];
        if(z.distance(p)>d)return;
        if(z.l<0){
            for(int j=z.a;j<z.b;j++){
                V q=f[ix[j]].closest(p);double h=sq(q-p);
                if(h<d){d=h;id=ix[j];result=q;}
            }
        }else{
            int l=z.l,r=z.r;
            if(nodes[l].distance(p)>nodes[r].distance(p))std::swap(l,r);
            nearest(l,p,d,result,id);nearest(r,p,d,result,id);
        }
    }
    void ray(int k,V o,V d,double& h,int& id){
        Node& z=nodes[k]; if(!z.intersects(o,d,h))return;
        if(z.l<0){
            for(int j=z.a;j<z.b;j++){
                double v=f[ix[j]].hit(o,d);
                if(v<h){h=v;id=ix[j];}
            }
        }else{ray(z.l,o,d,h,id);ray(z.r,o,d,h,id);}
    }
};
extern "C" void query(int m,const Tri* faces,int n,const V* src,const V* origin,V* closest,int* id){
    Tree tree(faces,m);
    for(int i=0;i<n;i++){
        double h=INFINITY;id[i]=-1;
        if(origin){
            V d=src[i]-origin[0];tree.ray(0,origin[0],d,h,id[i]);
            if(id[i]>=0) closest[i]=origin[0]+d*h;
        }else tree.nearest(0,src[i],h,closest[i],id[i]);
    }
}
