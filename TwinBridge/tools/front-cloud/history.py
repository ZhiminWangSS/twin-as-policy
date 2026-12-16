from analyze import *
import sys
sys.path.insert(0,str(T/'mapping'))
from observations import horizontal,apply
from scipy.spatial import cKDTree
def get(id):
 d=T/'surveys'/str(id);s=json.load(open(d/'session.json'));p=np.loadtxt(d/'scan.ply',skiprows=8)
 b=s['path'][-1]['body_O']
 F,_=horizontal(p,b['z'])
 x,y,z=apply(p,F).T
 c=apply(np.array([[b['x'],b['y'],b['z']]]),F)[0]
 u,v=np.cos(b['yaw']),np.sin(b['yaw'])
 dx=(x-c[0])*u+(y-c[1])*v;dy=-(x-c[0])*v+(y-c[1])*u
 band=(dx>.48)&(dx<1.15)&(abs(dy)<.4)&(z>=.045)&(z<=.97)
 print(id,'body',c.round(3),'band',band.sum(),'median',np.median(dx[band]),'world',np.median(np.c_[x,y][band],axis=0))
 return np.c_[p[:,:2],z],c,band
if len(sys.argv)<3:raise SystemExit('history.py BASE_CAPTURE COMPARISON_CAPTURE [...]')
A,oa,ia=get(int(sys.argv[1]))
for id in map(int,sys.argv[2:]):
 B,ob,ib=get(id)
 print('delta',np.linalg.norm(ob[:2]-oa[:2]))
 m=B[ib,:2]
 d,idx=cKDTree(A[:,:2]).query(m)
 print('previous (within .06)',sum(d<.06),stats(A[idx[d<.06],2]))
 match=cKDTree(m).query(A[:,:2])[0]<.06
 print('n prev',sum(match),'n elevated',sum(match&(A[:,2]>.045)),'stats',stats(A[match,2]))
