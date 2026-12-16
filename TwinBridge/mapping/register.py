"""Absolute XY/yaw search on an independent floor. No use of the initial lab waypoint."""
from observations import ROOT,apply,planar,sparse,axes
import json
import numpy as np
from scipy.spatial import cKDTree
from scipy.signal import fftconvolve
from scipy.ndimage import maximum_filter,distance_transform_edt

def model_surface():
    m=json.loads((ROOT/'l03.json').read_text())
    surfaces=[]
    for part in m['parts']:
        vert=np.array(part['vertices'])
        for tri in np.array(part['faces']):
            a,b,c=vert[tri]
            if max(a[2],b[2],c[2])<8.97 or min(a[2],b[2],c[2])>11.4:continue
            n=max(1,int(np.ceil(max(np.linalg.norm(b-a),np.linalg.norm(c-a),np.linalg.norm(c-b))/.065)))
            i,j=np.triu_indices(n+1)
            surfaces.append(a+((b-a)*i[:,None]+(c-a)*(n-j[:,None]))/n)
    q=np.vstack(surfaces);q[:,2]-=8.82
    return sparse(q[(q[:,2]>=.14)&(q[:,2]<2.48)],.06)

def xyz_features(p,r=.11):
    return sparse(p[(p[:,2]>.16)&(p[:,2]<2.38)],r)
def raster(p,res=.18):
    q=np.floor(p[:,:2]/res).astype(int)
    base=q.min(axis=0);q-=base
    if np.max(q)>650:raise ValueError('implausible map extent')
    a=np.zeros((4,*(q.max(axis=0)+1)),np.float32)
    z=np.searchsorted([.54,.91,1.46],p[:,2])
    a[z,q[:,0],q[:,1]]=1
    return a,base
def coarse(source,target,res=.18):
    # Unknown heading. Search the entire target, including all four Manhattan orientations.
    T,base=raster(target,res)
    fields=np.array([np.exp(-.5*(distance_transform_edt(1-a)*res/.23)**2) if a.any() else a for a in T],np.float32)
    sdir,ss=axes(source);tdir,ts=axes(target)
    offsets=np.arange(0,360,5)*np.pi/180
    if min(ss,ts)>.25:offsets=np.r_[offsets,tdir-sdir+np.arange(4)*np.pi/2]
    seeds=[]
    for a in offsets:
        S,b=raster(apply(source,planar(a,0,0)),res)
        v=fftconvolve(fields,S[:,::-1,::-1],axes=(1,2)).sum(axis=0)/S.sum()
        k=np.flatnonzero(maximum_filter(v,size=9)==v)
        for flat in k[np.argsort(v.flat[k])[-4:]]:
            ix=np.array(np.unravel_index(flat,v.shape))
            xy=res*(ix-np.array(S.shape[1:])+1+base-b)
            seeds.append((float(v.flat[flat]),a,*xy))
    out=[]
    for v,a,x,y in sorted(seeds,reverse=True):
        if any(np.hypot(x-u,y-w)<.7 and np.cos(a-t)>.966 for _,t,u,w in out):continue
        out.append((v,a,x,y))
        if len(out)>=12:break
    return out

def refine(s,t,tree,init):
    M=init.copy()
    for n in range(28):
        q=apply(s,M)
        d,i=tree.query(q,distance_upper_bound=max(.19,.65*.91**n))
        valid=np.isfinite(d)
        if valid.sum()<50:break
        u=q[valid,:2];v=t[i[valid],:2];w=1/(.13**2+d[valid]**2)
        u0=np.average(u,axis=0,weights=w);v0=np.average(v,axis=0,weights=w)
        C=((u-u0)*w[:,None]).T@(v-v0)
        da=np.arctan2(C[0,1]-C[1,0],C[0,0]+C[1,1])
        R=planar(da,0,0);delta=v0-R[:2,:2]@u0;R[:2,3]=delta
        M=R@M
        if np.linalg.norm(delta)<.0003 and abs(da)<.0002:break
    return M

def register(src,dst,*,multistart=False,indexed=False):
    s=xyz_features(src,.12)
    t=dst if indexed else xyz_features(dst,.075)
    if min(len(s),len(t))<180:raise ValueError('insufficient stable geometry')
    seeds=coarse(s,t)
    tree=cKDTree(t); results=[]
    s=s[::max(1,len(s)//3800)]
    def evaluate(init):
        M=refine(s,t,tree,init)
        p=apply(s,M);d,i=tree.query(p,distance_upper_bound=.5)
        inlier=d<.18
        ratio=float(inlier.mean())
        high=p[:,2]>1.53
        high_ratio=float(inlier[high].mean()) if high.any() else 0.
        med=float(np.median(np.minimum(d,1)))
        span=np.linalg.eigvalsh(np.cov(p[inlier,:2].T)) if inlier.sum()>10 else [0,0]
        score=float(np.mean(np.exp(-.5*(d/.14)**2)))
        results.append(dict(matrix=M.tolist(),xy_m=M[:2,3].round(4).tolist(),yaw_deg=round(float(np.degrees(np.arctan2(M[1,0],M[0,0]))),3),
                    inlier=round(ratio,4),wall_support=round(high_ratio,4),median_m=round(med,4),spread_m=round(float(np.sqrt(max(0,span[0]))),3),score=round(score,4)))
    for _,angle,x,y in seeds:
        evaluate(planar(angle,x,y))
    if multistart:
        # ICP may settle on the adjacent surface of a desk or partition. Search
        # one coarse raster cell in each direction and retain all competing fits.
        for candidate in tuple(results):
            if candidate['score']<.5:continue
            center=np.array(candidate['matrix'])
            for dx in (-.18,0,.18):
                for dy in (-.18,0,.18):
                    if dx or dy:evaluate(planar(0,dx,dy)@center)
    unique=[]
    for r in sorted(results,key=lambda x:-x['score']):
        if not any(np.linalg.norm(np.subtract(r['xy_m'],q['xy_m']))<.6 and np.cos(np.radians(r['yaw_deg']-q['yaw_deg']))>.9848 for q in unique):unique.append(r)
    top=unique[0]
    margin=top['score']-unique[1]['score'] if len(unique)>1 else 0.
    checks={'inlier':top['inlier']>=.68,'walls':top['wall_support']>=.6,'median':top['median_m']<=.115,
            'ambiguity':margin>=.1,'spread':top['spread_m']>=.45}
    return dict(accepted=all(checks.values()),checks=checks,margin=round(margin,4),best=top,alternatives=unique[1:4],features=len(s))
