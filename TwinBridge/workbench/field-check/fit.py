import numpy as np,json,sys
from pathlib import Path
from scipy.spatial import cKDTree
from scipy.ndimage import maximum_filter,gaussian_filter
from scipy.optimize import least_squares,minimize
from scipy.spatial.transform import Rotation
pdir=Path('../harbor360/stage')
T=np.array(json.load(open(pdir/'navigation.json'))['matrix'])
def load(key):
 d=[json.loads(s) for s in open(key+'-cloud.ndjson') if s.startswith('[')]
 a,b=[json.load(open(key+'-'+k+'.json'))['odom'] for k in ['begin','end']]
 w=np.array([(a[k]+b[k])/2 for k in ['x','y','z','yaw']]);print('time',d[0][0],d[-1][0],a['stamp'],b['stamp'],'odom',w)
 v=np.concatenate([np.reshape(row[1],(-1,3)) for row in d])/1000
 q=(v-w[:3])@Rotation.from_euler('z',w[3]).as_matrix()
 r=np.linalg.norm(q[:,:2],axis=1)
 k=(r<6)&(r>.65)&(q[:,2]<-.18)&(q[:,2]>-.94)
 for j in range(4):
  u=q[k];x=np.column_stack((u[:,:2],np.ones(len(u))))
  f=np.linalg.lstsq(x,u[:,2],rcond=None)[0];err=q[:,2]-q[:,:2]@f[:2]-f[2];k=(r<7)&(r>.65)&(abs(err)<.045)
 print('floor',f,'inliers',k.sum(),'p95',np.percentile(abs(err[k]),95))
 R=Rotation.align_vectors([0,0,1],[-f[0],-f[1],1])[0].as_matrix()
 q[:,2]-=f[2]
 q=q@R.T
 print('n',len(q),'pct',np.round(np.percentile(q,[1,5,25,50,75,95,99],axis=0),2))
 return q,w
def model():
 layers=json.load(open('layers.json'));tri=np.fromfile('floor.f32','<f4').reshape(-1,3,3)
 tri=(tri-T[:3,3])@T[:3,:3];tri[:,:,2]+=9
 ids=np.repeat(list(layers),list(layers.values()))
 keep=np.logical_and.reduce([(tri[:,:,j].min(axis=1)<mx)&(tri[:,:,j].max(axis=1)>mn) for j,(mn,mx) in enumerate([(-8,24),(-22,7),(.13,6.5)])])
 return tri[keep],ids[keep]
def top(q,box,cell=.23,limits=(.13,2.25),th=1):
 x0,x1,y0,y1=box;v=q[(q[:,2]>limits[0])&(q[:,2]<limits[1])]
 H=np.histogram2d(v[:,1],v[:,0],bins=[np.arange(y0,y1,cell),np.arange(x0,x1,cell)])[0]
 for i,row in enumerate(H[::-1]):
  y=y0+cell*(len(H)-1-i+.5)
  if max(row)<th:continue
  print('%5.1f '%y+''.join('@' if abs(y)<cell*.5 and abs(x0+cell*(j+.5))<cell*.5 else ('#' if v>=th*6 else '+' if v>=th*2 else '.' if v>=th else ' ') for j,v in enumerate(row)).rstrip())
def norm(q,step=.08):
 i=np.unique(np.floor(q/step).astype(int),axis=0,return_index=True)[1];return q[i]
def rot(t):
 c,s=np.cos(t),np.sin(t);return np.array([[c,-s],[s,c]])
def toenu(x,y,t):
 return np.r_[T[:2,:2]@np.r_[x,y]+T[:2,3],.42,np.rad2deg(t-.042)]
if __name__=='__main__':
 q,w=load(sys.argv[1]);top(q,(-8,14,-8,8),.28,th=7)
