from analyze import *
import contextlib,io
with contextlib.redirect_stdout(io.StringIO()):m=analyze("lab")
for i in range(60,int(m[-1,0])):
 a=m[(m[:,0]>=i)&(m[:,0]<i+1)]
 if len(a):print(i,*np.round(np.median(a[:,[1,2,4,5,6,7,8]],axis=0),3))
