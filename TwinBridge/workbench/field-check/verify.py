from landmarks import *
from search import *
pts,ids,names=target()
tree=cKDTree(pts)
for k in sys.argv[1:]:
 q,w,th,wall,arc,z=solve(k)
 u=z[(z[:,0]>4)&(z[:,0]<8.8)&(z[:,1]<-.2)&(z[:,1]>-5)&(z[:,2]>.25)&(z[:,2]<1.2),:2]
 p=least_squares(lambda p:np.linalg.norm(u-p,axis=1)-2.93,[7.4,-4],loss='soft_l1',f_scale=.05).x
 e=np.abs(np.linalg.norm(u-p,axis=1)-2.93)
 arc=np.array([7-p[1],-12.45+p[0]])
 print('fixed outer radius',p,np.mean(e<.1),np.median(e),len(e), 'wall/arc separation',np.linalg.norm(arc-wall),'ENU',toenu(*arc,th))
 r=np.linalg.norm(q[:,:2],axis=1)
 b=norm(q[(q[:,2]>.16)&(q[:,2]<2.23)&(r>.65)&(r<8.3)],.08)
 for name,p0 in [('wall',wall),('stair',arc),('mid',(wall+arc)/2)]:
  a=np.r_[p0,th];print(name,stats(b,a,tree),toenu(*a))
 result=Path(k+'-results.npy')
 if result.exists():
  print('first blind solution',stats(b,np.load(result)[0,1:],tree))
