from report import *
def e(x):
 return np.array([np.cos(np.deg2rad(x[4])),np.sin(np.deg2rad(x[4]))])
a,b,c=med(67,69),med(73,75),med(89,92)
def fit(a,b):
 u=e(b)-e(a);v=b[1:3]-a[1:3]+.20*u;w=b[5:7]-a[5:7]
 print('u,v,w',u,v,w,'best',u@(v-w)/(u@u),'static',u@v/(u@u),'orth err',np.linalg.norm(v-w-u*((v-w)@u)/(u@u)))
 for r in [.2,.25,.26,.27,.28,.29,.30]:print(r,np.linalg.norm(v-r*u),np.linalg.norm(v-r*u-w))
fit(a,b);fit(b,c);print(a,b,c)
import pathlib,struct
for f in pathlib.Path('work').iterdir():
 if f.suffix.lower()==".stl":
  t=np.fromfile(f,dtype=[('n','3f'),('p','(3,3)f'),('c','u2')],offset=84)['p'].reshape(-1,3)
  print(f.name,t.min(0),t.max(0),np.ptp(t,0))
for i,j,x,r in [(70,73,a,.296),(77,89,b,.295)]:
 z=m[(m[:,0]>=i)&(m[:,0]<j)]
 for radius in [.2,r]:
  D=z[:,1:3]-x[1:3]-(z[:,5:7]-x[5:7])+(.2-radius)*(np.array([e(t) for t in z])-e(x))
  print(i,radius,len(z),np.sqrt(np.mean(np.sum(D**2,axis=1))))
