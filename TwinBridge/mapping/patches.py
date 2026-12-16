"""Versioned evidence: a hit is counted at most once per disjoint capture window."""
import numpy as np
from scipy.spatial import cKDTree
from observations import grid,sparse

CELL=.06
def evidence(groups):
    pts=[]
    for p in groups:
        q=sparse(p,CELL)
        pts.append(q)
    p=np.vstack(pts);k=grid(p,CELL)
    uniq,ind,count=np.unique(k,return_inverse=True,return_counts=True)
    mean=np.column_stack([np.bincount(ind,weights=x)/count for x in p.T])
    return mean,count

def ray_clear(points,observations,radius=.055):
    """Require 3 independent windows and two distinct origins to retire a stale surface.
    Merely falling outside the field of view never removes a point.
    """
    if not len(points):return np.zeros(0,bool)
    miss=np.zeros(len(points),int);start=np.zeros_like(points);moved=np.zeros(len(points),bool)
    for cloud,origins in observations:
        if not len(cloud):continue
        # Group by a small sensor-origin cell. Exact 3-D rays decide free space.
        _,batch=np.unique(grid(origins,.10),return_inverse=True)
        seen=np.zeros(len(points),bool)
        for j in np.unique(batch):
            idx=batch==j
            o=origins[idx];p=cloud[idx]
            if len(p)<20:continue
            vec=p-o;L=np.linalg.norm(vec,axis=1)
            rays=vec/np.maximum(.001,L[:,None])
            near=points-o.mean(axis=0)
            unit=near/np.maximum(.001,np.linalg.norm(near,axis=1)[:,None])
            _,match=cKDTree(rays).query(unit,k=3)
            v=points[:,None,:]-o[match]
            t=np.sum(v*rays[match],axis=2)
            dist=np.linalg.norm(v-t[:,:,None]*rays[match],axis=2)
            clear=((t>.55)&(dist<radius)&(t<L[match]-.28)).sum(axis=1)>=2
            fresh=clear&(miss==0)&~seen
            start[fresh]=o.mean(axis=0)
            moved|=clear&(np.linalg.norm(start-o.mean(axis=0),axis=1)>.38)
            seen|=clear
        miss+=seen
    return (miss>=3)&moved

def fuse(base,observations,protect=True):
    if len(observations)<2:raise ValueError('at least two disjoint observation windows required')
    q,count=evidence([c for c,o in observations])
    required=min(3,len(observations))
    valid=q[count>=required]
    if len(valid)<20:raise ValueError('insufficient repeated hits')
    tree=cKDTree(valid)
    neighbors=tree.query_ball_point(valid,.165,return_length=True)
    stable=valid[neighbors>=4]
    if not len(stable):raise ValueError('no supported geometry')
    if len(base):
        offset=cKDTree(base).query(stable)[0]
        new=stable[offset>.057]
        # Large changes must have spatial extent. Do not call densification a moved object.
        candidate=stable[(offset>.18)&(cKDTree(stable).query_ball_point(stable,.2,return_length=True)>=9)]
        idx=np.flatnonzero(cKDTree(q).query(base)[0]>.14)
        gone=np.zeros(len(base),bool)
        if len(idx) and not protect:
            gone[idx]=ray_clear(base[idx],observations)
    else:
        new=stable;candidate=np.empty((0,3));gone=np.zeros(0,bool)
    result=sparse(np.vstack([base[~gone],new]),CELL)
    stats=dict(windows=len(observations),required=required,single_window_voxels=int((count==1).sum()),
               supported=int(len(stable)),before=len(base),after=len(result),removed=int(gone.sum()),
               added=len(result)-len(base)+int(gone.sum()),novel_support=len(candidate))
    return result,stats,candidate,base[gone]
