from analyze import *
import contextlib,io
with contextlib.redirect_stdout(io.StringIO()): m=analyze('lab')
def med(i,j):return np.median(m[(m[:,0]>=i)&(m[:,0]<j)],0)
def align(m):
 m=m.copy();b=med(61,63)
 for j,k in [(1,4),(5,7)]:
  h=np.deg2rad(b[k]);c,s=np.cos(h),np.sin(h)
  m[:,j:j+2]=(m[:,j:j+2]-b[j:j+2])@np.array([[c,-s],[s,c]])
  m[:,k]-=b[k]
 m[:,8]=m[:,4]-m[:,7];m[:,3]-=b[3]
 return m
m=align(m)
def measures(windows):
 last=None
 for i,j in windows:
  x=med(i,j);print(i,j,x.round(4))
  if last is not None:
   dx=x-last
   print('movement',np.linalg.norm(dx[1:3]),np.linalg.norm(dx[5:7]),dx[[4,7,8]])
  last=x
if __name__=='__main__':measures([(61,63),(67,69),(73,75),(85,87)])
