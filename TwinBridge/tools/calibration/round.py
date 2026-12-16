from analyze import np,json,R,L,math,sys
import datetime as dt
rows=[]
for line in open('work/round2.jsonl'):
 try:rows.append(json.loads(line))
 except ValueError:pass
assert all(x[10:]==['camera_init','body'] for x in rows if x[0]=='O')
o=np.array([x[1:10] for x in rows if x[0]=='O']);b=np.array([x[1:] for x in rows if x[0]=='S'])
T=o[:,1];t=T-T[0];tb=b[:,0]-T[0]
assert (np.diff(t)>0).all() and (np.diff(tb)>0).all()
Q=np.array([L@R(q)@L.T for q in o[:,5:9]])
a=np.unwrap(np.arctan2(Q[:,1,0],Q[:,0,0]));p=(o[:,2:5]@L.T)[:,:2]
u=np.unwrap(b[:,6]);v=b[:,1:3]
def filt(z,i,j):
 return (z>=i)&(z<j)
def med(y,i,j):
 return np.median(y[filt(t,i,j)],axis=0)
def xy(P,h):
 c,s=np.cos(h),np.sin(h)
 return P@np.array([[c,-s],[s,c]])
def local(i,j,lag=0):
 B=np.stack([np.interp(t+lag,tb,z) for z in [v[:,0],v[:,1],u]],1)
 a0=med(a,i,j);b0=med(B[:,2],i,j)
 w=xy(B[:,:2]-med(B[:,:2],i,j),b0)
 h=np.column_stack([np.cos(a),np.sin(a)])
 def comp(r):
  q=p-r*h;return xy(q-med(q,i,j),a0)
 return np.c_[t,comp(.2),comp(.295),w,np.rad2deg(a-a0),np.rad2deg(B[:,2]-b0),1000*(o[:,0]-T)]
def norm(x):return np.linalg.norm(x,axis=-1)
def info():
 print('t',t[-1],'n',len(t),len(tb),'lag ms',np.percentile((o[:,0]-T)*1000,[0,50,95,100]),'max gaps',max(np.diff(t)),max(np.diff(tb)))
 A=local(1,4)
 print('t | X20 Y20 | X29.5 Y29.5 | xGo yGo | yawL yawG')
 for k in range(int(t[-1])):
  y=med(A,k,k+1)
  if k%10==0 or norm(y[1:3]-prev[1:3])>.01 or abs(y[7]-prev[7])>.5 or k==int(t[-1])-1:print(k,*np.round(y[1:9],3))
  prev=y
if __name__=='__main__':info()
def metric(i,j,k,l,lag=0):
 A=local(i,j,lag)
 B=A[filt(t,j,k)]
 z=med(A,k,l)
 aa=med(a,i,j);ab=med(a,k,l)
 h=np.array([np.cos(ab-aa)-1,np.sin(ab-aa)])
 delta=z[1:3]-z[5:7]
 r=.2+h@delta/(h@h) if abs(ab-aa)>.6 else None
 dr=[norm(z[n:n+2]) for n in [1,3,5]]
 endpoints=[norm(z[n:n+2]-z[5:7]) for n in [1,3]]
 rms=[np.sqrt(np.mean(norm(B[:,n:n+2]-B[:,5:7])**2)) for n in [1,3]]
 return dict(window=[i,j,k,l],n=len(B),yaw=z[7:9].tolist(),dist=dr,end=endpoints,rms=rms,r=r,pos=z[1:7].tolist())
wins=[(40.3,41.1),(45.,45.8),(50.,50.8),(56.6,57.4)]
segments=[wins[i]+wins[i+1] for i in range(3)]
if __name__=='__main__':
 for seg in segments:print(metric(*seg))
 print(metric(*wins[0],*wins[2]))
