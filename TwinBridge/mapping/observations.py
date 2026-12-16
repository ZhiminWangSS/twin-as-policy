"""Read only complete or atomically closed blocks. Never splice incompatible O frames."""
import json,gzip
from pathlib import Path
import numpy as np
from scipy.spatial import cKDTree
from scipy.ndimage import label, binary_closing

ROOT=Path(__file__).resolve().parent
APP=ROOT.parent

def read(block):
    obj=json.loads(gzip.decompress(Path(block).read_bytes()))
    if obj.get('schema')!='go2.scan.block.v1' or len(obj['records'])>50: raise ValueError('invalid scan block')
    p=[];pos=[];t=[];origin=[]
    for stamp,pose,xyz in obj['records']:
        if len(xyz)%3 or len(xyz)>9000:raise ValueError('invalid point data')
        body=np.asarray(pose,float)
        sensor=body[:3]+[.295*np.cos(body[3]),.295*np.sin(body[3]),0.]
        q=np.reshape(xyz,(-1,3)).astype(float)/1000.
        r=np.linalg.norm(q[:,:2]-sensor[:2],axis=1)
        q=q[(r>.5)&(r<14)&(np.abs(q[:,2]-sensor[2])<4.)]
        pos.append(body);p.append(q);origin.append(np.broadcast_to(sensor,q.shape));t.append(stamp)
    t=np.array(t);pos=np.array(pos);p=np.vstack(p);origin=np.vstack(origin)
    if not (np.all(np.diff(t)>0) and np.isfinite(pos).all() and np.isfinite(p).all() and len(p)>500):raise ValueError('nonfinite or out of sequence')
    return obj['epoch'],t,pos,p,origin

def grid(p,cell):
    q=np.floor(p/cell).astype(np.int64)
    if (np.abs(q)>=30000).any():raise ValueError('grid range exceeded')
    return np.sum((q+32000)*(65536**np.arange(q.shape[1])),axis=1)

def sparse(p,cell,minimum=1,counts=False):
    key,idx,n=np.unique(grid(p,cell),return_index=True,return_counts=True)
    ok=n>=minimum
    return (p[idx[ok]],n[ok]) if counts else p[idx[ok]]

def horizontal(p,base):
    # Fit the local ground to the lower horizontal peak, not to an assumed level height.
    d=p[::max(1,len(p)//250000)]
    d=d[(d[:,2]>base-.82)&(d[:,2]<base-.08)]
    if len(d)<500:raise ValueError('insufficient floor')
    hist,edges=np.histogram(d[:,2],np.arange(base-.82,base-.07,.025))
    h=edges[hist.argmax()]+.0125
    coef=np.array([0.,0.,h])
    X=np.column_stack([d[:,:2],np.ones(len(d))])
    for tol in [.17,.09,.05,.034,.027]:
        keep=np.abs(X@coef-d[:,2])<tol
        if keep.sum()<350:raise ValueError('floor fit too weak')
        coef=np.linalg.lstsq(X[keep],d[keep,2],rcond=None)[0]
    a,b,z=coef
    if np.hypot(a,b)>.12:raise ValueError('large tilt, inspect leveling')
    normal=np.array([-a,-b,1.]); normal/=np.linalg.norm(normal)
    # Shortest rotation from the fitted normal to +Z, including SciPy 1.3 on Go2.
    x,y,nz=normal
    K=np.array([[0.,0.,-x],[0.,0.,-y],[x,y,0.]])
    R=np.eye(3)+K+K@K/(1+nz)
    T=np.eye(4);T[:3,:3]=R;T[2,3]=-z*normal[2]
    return T,{'samples':int(keep.sum()),'floor_at_origin_m':round(z,4),'p95_m':round(float(np.percentile(np.abs(X[keep]@coef-d[keep,2]),95)),4)}

def apply(p,T):return p@T[:3,:3].T+T[:3,3]
def planar(angle,x,y,z=0):
    c=np.cos(angle);s=np.sin(angle)
    return np.array([[c,-s,0,x],[s,c,0,y],[0,0,1,z],[0,0,0,1]],float)
def pose_to(a,T):
    q=apply(a[:,:3],T)
    u=np.column_stack([np.cos(a[:,3]),np.sin(a[:,3]),np.zeros(len(a))])@T[:3,:3].T
    return np.column_stack([q,np.arctan2(u[:,1],u[:,0])])

def axes(points):
    # Dominant Manhattan direction via robust, local XY line tangents.
    p=points[(points[:,2]>1.35)&(points[:,2]<2.42),:2]
    p=sparse(p,.055)
    if len(p)<35:return 0.,0.
    idx=cKDTree(p).query(p,k=12)[1]
    a=p[idx];a-=a.mean(axis=1,keepdims=True)
    v,V=np.linalg.eigh(a.transpose(0,2,1)@a)
    mask=(v[:,0]<v[:,1]*.05)&(v[:,1]>.03)
    if not mask.any():return 0.,0.
    th=np.arctan2(V[mask,1,1],V[mask,0,1])
    z=np.mean(np.exp(4j*th))
    return np.angle(z)/4,np.abs(z)

def load_runs(paths):
    poses=[];times=[];clouds=[];origins=[];epoch=None;ids=[]
    for f in sorted(paths):
        e,t,b,p,o=read(f)
        if epoch and e!=epoch:raise ValueError('different odometry epochs')
        if times and t[0]<=times[-1][-1]:raise ValueError('duplicate or overlapping capture')
        epoch=e
        # Preserve point -> observation origin for free-space tests.
        _,idx=np.unique(grid(p,.035),return_index=True)
        poses.append(b);times.append(t);clouds.append(p[idx]);origins.append(o[idx]);ids.append(f.parent.name+'/'+f.name)
    if not poses:raise ValueError('no observations')
    return epoch,np.concatenate(times),np.vstack(poses),clouds,origins,ids

def walls(data,hi=2.38):
    # Estimate finite wall runs on both axes. Require support at several heights.
    H=data[(data[:,2]>.32)&(data[:,2]<hi)]
    planes=[]
    for axis in range(2):
        if not len(H):continue
        a,b=H[:,axis],H[:,1-axis];z=H[:,2]
        bins=np.arange(a.min()-.05,a.max()+.11,.05)
        n,ed=np.histogram(a[z>1.52],bins)
        found=[]
        for i in np.argsort(n)[::-1]:
            if n[i]<32 or len(found)>=55:break
            m=(ed[i]+ed[i+1])/2
            if any(abs(x-m)<.18 for x in found):continue
            found.append(m)
            take=np.abs(a-m)<.065
            cells=np.floor(b[take]/.12).astype(int)
            bands=np.floor((z[take]-.32)/.36).astype(int)
            u=np.unique(np.column_stack([cells,bands]),axis=0)
            C,c=np.unique(u[:,0],return_counts=True)
            good=C[(c>=3)&np.isin(C,u[u[:,1]>=3,0])]
            for run in np.split(good,np.where(np.diff(good)>3)[0]+1):
                if len(run)<7 or run[-1]-run[0]<7:continue
                left=run[0]*.12;right=(run[-1]+1)*.12
                sel=take&(b>=left)&(b<=right)
                if sel.sum()<55 or len(run)/(run[-1]-run[0]+1)<.52:continue
                m0=float(np.median(a[sel]))
                h=float(np.percentile(z[sel],99))
                planes.append(dict(axis=axis,at=m0,lo=left,hi=right,height=h,support=int(sel.sum())))
    return sorted(planes,key=lambda w:w['hi']-w['lo'],reverse=True)

def desks(data):
    d=data[(data[:,2]>=.66)&(data[:,2]<=.86)]
    if len(d)<100:return []
    out=[];r=.07
    # Keep only tight, horizontal height peaks with actual area support.
    heights=np.arange(.66,.865,.01);v,ed=np.histogram(d[:,2],heights)
    h=ed[np.argmax(v)]+.005
    q=d[np.abs(d[:,2]-h)<.032]
    if len(q)<50:return []
    k=np.floor(q[:,:2]/r).astype(int);base=k.min(axis=0)-3;k-=base
    grid2=np.zeros(k.max(axis=0)+4,bool);grid2[tuple(k.T)]=True
    lab,n=label(binary_closing(grid2,structure=np.ones((3,3))))
    ids=lab[tuple(k.T)]
    for i in range(1,n+1):
        sel=ids==i
        if sel.sum()<35:continue
        piece=q[sel];lo,hi=np.percentile(piece[:,:2],[1,99],axis=0)
        size=hi-lo
        occ=grid2[lab==i].sum()*r*r
        if min(size)<.26 or max(size)<.5 or max(size)>5 or occ<.18 or occ<.29*size.prod():continue
        out.append(dict(center=((hi+lo)/2).tolist(),size=size.tolist(),height=float(np.median(piece[:,2])),support=int(sel.sum())))
    return out
