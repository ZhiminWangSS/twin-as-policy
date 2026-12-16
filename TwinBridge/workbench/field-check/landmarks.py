from fit import *
import contextlib,io
def solve(key):
 with contextlib.redirect_stdout(io.StringIO()):q,w=load(key)
 # Local front-left planar wall corresponding to motif (L01 mission wall) and signed floor.
 a=q[(q[:,0]>-2.9)&(q[:,0]<6.2)&(q[:,1]>1.8)&(q[:,1]<2.8)&(q[:,2]>.25)&(q[:,2]<1.95)]
 b=a.copy()
 for j in range(3):
    m,c=np.polyfit(b[:,0],b[:,1],1)
    b=a[np.abs(a[:,1]-m*a[:,0]-c)<.055]
 th=-np.pi/2-np.arctan(m)
 z=q.copy()
 z[:,:2]=q[:,:2]@rot(-np.arctan(m)).T
 s=b[:,:2]@rot(-np.arctan(m)).T
 lim=np.percentile(s[:,0],[.13,99.87]);d=np.median(s[:,1])
 offsets=lim+[-3.9,-11.2]
 wall=np.array([11.31-d,offsets.mean()])
 print(key,'wall',len(s),'L,R edges',lim,'width',lim[1]-lim[0],'offsets',offsets,'distance',d,'tilt',np.rad2deg(th),'local',wall,'ENU',toenu(*wall,th))
 # Curved side beside the stair. Fit the outside arc and compare the centre with the model.
 b=z[(z[:,0]>4.0)&(z[:,0]<8.75)&(z[:,1]<-.2)&(z[:,1]>-4.9)&(z[:,2]>.2)&(z[:,2]<1.2)]
 b=norm(b,.038)
 u=b[:,:2];p=[7.4,-4.,3.12]
 def err(p):return np.linalg.norm(u-p[:2],axis=1)-p[2]
 for j in range(4):
    p=least_squares(err,p,loss='soft_l1',f_scale=.04,bounds=([6,-5.8,2.2],[9.1,-2.9,4.5])).x
    inl=np.abs(err(p))<.077
    if j<3:u=u[inl]
 arc=np.array([7-p[1],-12.45+p[0]])
 print('arc',p,len(u), 'angle range',np.percentile(np.rad2deg(np.arctan2(u[:,1]-p[1],u[:,0]-p[0])),[1,99]),'local',arc,'ENU',toenu(*arc,th),'diff',np.linalg.norm(arc-wall))
 # Far glass of lobby, verify support in front.
 b=z[(z[:,0]>10.2)&(z[:,0]<13.9)&(abs(z[:,1])<3.5)&(z[:,2]>.25)&(z[:,2]<2.4)]
 print('far',np.percentile(b[:,0],[10,50,80,95]),'expected offset at south wall',np.median(b[:,0])-16.85)
 return q,w,th,wall,arc,z
if __name__=='__main__':
 for name in sys.argv[1:]:solve(name)
