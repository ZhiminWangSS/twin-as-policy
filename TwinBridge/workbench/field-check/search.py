from fit import *
import time
from scipy.ndimage import distance_transform_edt,map_coordinates,minimum_filter
from scipy.signal import find_peaks
import os
def target():
 if Path('hall-model.npz').exists():
    a=np.load('hall-model.npz');return a['pts'],a['id'],a['names']
 tri,names=model()
 names,nums=np.unique(names,return_inverse=True)
 areas=np.linalg.norm(np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0]),axis=1)/2
 # Sample surfaces, retaining thin railings and pillars. Coordinates here are site_plan local.
 rng=np.random.default_rng(6)
 out=[];ids=[]
 for i in range(len(names)):
    which=np.where(nums==i)[0]
    area=areas[which];idx=np.repeat(which,np.minimum(260000,(area*550).astype(int)+1))
    r=rng.random((len(idx),2));mask=r.sum(axis=1)>1;r[mask]=1-r[mask]
    pts=tri[idx,0]+r[:,:1]*(tri[idx,1]-tri[idx,0])+r[:,1:]*(tri[idx,2]-tri[idx,0])
    pts=pts[(pts[:,2]>.12)&(pts[:,2]<6.5)&(pts[:,0]>-6)&(pts[:,0]<23)&(pts[:,1]>-21)&(pts[:,1]<7)]
    out.append(pts);ids.extend([i]*len(pts))
 pts=np.vstack(out);ids=np.array(ids)
 np.savez('hall-model.npz',pts=pts,id=ids,names=names)
 return pts,ids,names
def search(q,pts):
 # 3-D distance field with Huber-like clipped loss. Search whole ground floor lobby across 360 degrees.
 cell=.125;minpt=np.array([-6,-21,0])
 shape=(232,224,35);idx=np.floor((pts-minpt)/cell).astype(int);idx=idx[((idx>=0)&(idx<shape)).all(axis=1)]
 vol=np.ones(shape,np.uint8);vol[tuple(idx.T)]=0
 d=distance_transform_edt(vol)*cell;d=gaussian_filter(np.minimum(d,.90),.68)
 pts0=norm(q,.33)
 # Prefer vertical structures; ceiling height in the model is estimated.
 xx,yy=np.meshgrid(np.arange(.5,16.6,.25),np.arange(-16.5,1.3,.25))
 off=np.stack([xx.ravel(),yy.ravel()],1);ix=((off-minpt[:2])/cell).astype(int)
 keep=(d[ix[:,0],ix[:,1],2:7].min(axis=1)>.33)
 ix=ix[keep];off=off[keep];bases=(ix[:,0]*shape[1]+ix[:,1])*shape[2]
 d=np.pad(d,((70,70),(70,70),(0,0)),constant_values=.9)
 def offset(i,j):return (i*d.shape[1]+j)*d.shape[2]
 base=offset(ix[:,0]+70,ix[:,1]+70);ds=d.ravel().astype('f')
 H=np.zeros((90,len(ix)))
 for i in range(len(H)):
    a=i*np.pi/45
    xy=np.floor(pts0[:,:2]@rot(a).T/cell).astype(int);z=np.floor(pts0[:,2]/cell).astype(int)
    H[i]=ds[base[:,None]+(offset(*xy.T)+z)[None,:]].mean(axis=1)
 cand=[]
 for ii in np.argsort(H.ravel()):
    i,j=divmod(ii,H.shape[1]);p=[*off[j],i*np.pi/45]
    if any(np.linalg.norm(off[j]-k[:2])<1 and np.cos(p[2]-k[2])>.94 for k in cand):continue
    cand.append(p)
    if len(cand)==16:break
 return cand
def quality(q,p,tree):
 a=q.copy();a[:,:2]=q[:,:2]@rot(p[2]).T+p[:2]
 return tree.query(a,distance_upper_bound=1.4)
def fine(q,tree,init):
 def cost(p):return np.minimum(.8,quality(q,p,tree)[0]).mean()
 res=minimize(cost,init,method='Powell',bounds=[(init[0]-.65,init[0]+.65),(init[1]-.65,init[1]+.65),(init[2]-.10,init[2]+.10)],options=dict(xtol=1e-4,ftol=1e-4,maxiter=12))
 return res.fun,res.x
def stats(q,p,tree):
 d,i=quality(q,p,tree)
 return np.round([np.mean(d<.18),np.median(d),np.mean(d<.35),np.mean(d<.6)],3)
if __name__=='__main__':
 q,w=load(sys.argv[1]);pts,idx,names=target();print(pts.shape,flush=True)
 r=np.linalg.norm(q[:,:2],axis=1)
 use=q[(q[:,2]>.16)&(q[:,2]<2.23)&(r>.65)&(r<8.3)]
 candidates=search(use,pts)
 small=norm(use,.19);tree=cKDTree(pts);result=[]
 print('search',len(small),len(use),len(candidates),flush=True)
 for p in candidates:
    f,p=fine(small,tree,p);result.append([f,*p])
 result=np.array(sorted(result))
 np.save(sys.argv[1]+'-results.npy',result)
 sample=norm(use,.08)
 for f,x,y,t in result[:8]:
    p=[x,y,t];print('fit',round(f,3),np.round([x,y,(np.rad2deg(t)+180)%360-180],3),stats(sample,p,tree), 'enu',np.round(toenu(*p),2))
 d,i=quality(sample,result[0,1:],tree)
 for key in np.unique(idx[i[d<1.3]]):
    match=d[(i<len(pts))&(idx[np.minimum(len(pts)-1,i)]==key)]
    if len(match)>25:print(names[key],len(match),np.round([np.median(match),np.mean(match<.18)],2))
