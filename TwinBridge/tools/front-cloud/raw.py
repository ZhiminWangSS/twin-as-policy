from analyze import *
from scipy.spatial.transform import Rotation
from scipy.spatial import cKDTree
import sys
d=json.load(open(D/(sys.argv[1] if len(sys.argv)>1 else 'raw.json')))
L=np.array(d['level'])
O=np.array(d['odom'])
T_imu=np.array([-.011,-.02329,.04412])
print('frames: ',len(d['raw']),len(d['map']),len(O),stats(np.diff(np.array([r[0] for r in d['raw']]))))
def process(key):
 out=[]
 for k,(t,X) in enumerate(d[key]):
  q=np.array(X).reshape(-1,7);r=q[:,:3]/1e3
  near=O[np.argmin(abs(O[:,0]-t))]
  R=Rotation.from_quat(near[[5,6,7,4]]).as_matrix()
  p=near[1:4];u=L@R@L.T;th=np.arctan2(u[1,0],u[0,0]);b=L@p-[.295*np.cos(th),.295*np.sin(th),0]
  body=np.r_[b,th]
  if key=='raw':
   raw=r
   world=(r+T_imu)@R.T+p
  else:
   world=r
   raw=(world-p)@R-T_imu
  X=tobody(world@L.T,body)
  out.append(np.column_stack([X,raw,q[:,3]/10,q[:,4:7],np.full(len(q),k),np.full(len(q),t)]))
 return np.vstack(out)
raw=process('raw');mapped=process('map')
def describe(name,e):
 print(name,len(e))
 if not len(e):return
 x,y,z,a,b,c,I,tag,line,num,k,t=e.T
 print('body xyz / raw xyz / intensity / range / el / az',np.round(np.percentile(np.c_[x,y,z,a,b,c,I,np.linalg.norm(e[:,3:6],axis=1),np.degrees(np.arctan2(c,np.hypot(a,b))),np.degrees(np.arctan2(b,a))],[0,5,50,95,100],axis=0),3))
 print('tag',collections.Counter(tag.astype(int).tolist()).most_common(10),'line',collections.Counter(line.astype(int).tolist()).most_common(10),'nframes',len(set(k)))
def front(q):
 x,y,z=q[:,:3].T
 return (abs(y)<.5)&(x>.48)&(x<1.15)&(z>=.045)&(z<=.97)
if __name__=='__main__':
 r=np.linalg.norm(raw[:,3:6],axis=1)
 e=mapped[front(mapped)]
 describe('map',e)
 f=raw[(r>.45)&front(raw)]
 describe('raw r>.45',f)
 describe('floor',raw[(raw[:,0]>.55)&(raw[:,0]<1.15)&(abs(raw[:,1])<.4)&(abs(raw[:,2])<.025)])
 describe('close',raw[(r<=.45)&front(raw)])
 print('sample raw')
 print(np.round(f[:12,:10],3))
 print('sum',stats(e[:,0]+e[:,2]),'corr',np.corrcoef(e[:,0],e[:,2])[0,1])
 a,b,c=e[:,3:6].T
 K=np.linalg.lstsq(np.c_[a,b,np.ones(len(a))],c,rcond=None)[0];print('fit',K,'resid',stats(c-np.c_[a,b,np.ones(len(a))]@K))
 dist,idx=cKDTree(raw[:,3:6]).query(e[:,3:6])
 print('nearest raw mm',stats(dist*1000), 'tag',collections.Counter(raw[idx,7].astype(int).tolist()))
 print('hists')
 rr=np.linalg.norm(raw[:,3:6],axis=1)
 for i in np.arange(-4,8,1):
  sel=(raw[:,3]>.08)&(np.abs(raw[:,4])<.36)&(rr<1)&(raw[:,5]>=i*.01)&(raw[:,5]<(i+1)*.01)
  if sel.any():print(i,sel.sum(),'range',np.round(np.percentile(rr[sel],[5,50,95]),3),'I',np.percentile(raw[sel,6],[5,50,95]),'h',np.round(np.percentile(raw[sel,2],[5,50,95]),3))
