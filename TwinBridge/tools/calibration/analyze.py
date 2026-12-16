import numpy as np,json,sys,math,csv
with open('work/fast_lio_calib.json') as f:L=np.array(json.load(f)['R_level']).reshape(3,3)
def R(q):
 w,x,y,z=q/np.linalg.norm(q)
 return np.array([[1-2*(y*y+z*z),2*(x*y-z*w),2*(x*z+y*w)],[2*(x*y+z*w),1-2*(x*x+z*z),2*(y*z-x*w)],[2*(x*z-y*w),2*(y*z+x*w),1-2*(x*x+y*y)]])
def local(p,y):
 a=np.median(y[:20]);c,s=np.cos(a),np.sin(a)
 return (p-np.median(p[:20],0))@np.array([[c,-s],[s,c]])
def analyze(name):
 rows=[]
 for line in open('work/'+name+'.jsonl'):
  try:rows.append(json.loads(line))
  except:pass
 o=np.array([x[1:10] for x in rows if x[0]=='O']);b=np.array([x[1:] for x in rows if x[0]=='S'])
 t=o[:,1];ts=b[:,0];Q=np.array([L@R(q)@L.T for q in o[:,5:9]])
 y=np.unwrap(np.arctan2(Q[:,1,0],Q[:,0,0]));v=np.unwrap(b[:,6]);p=o[:,2:5]@L.T
 a=local(p[:,:2]-.20*np.c_[np.cos(y),np.sin(y)],y);d=local(b[:,1:3],v)
 u=np.rad2deg(y-np.median(y[:20]));w=np.interp(t,ts,np.rad2deg(v-np.median(v[:20])))
 print(name,len(o),len(b),'duration',np.ptp(t),'age',np.percentile(o[:,0]-t,[0,50,95,100]),'gap',max(np.diff(t)))
 print('yaw0',np.rad2deg([np.median(y[:20]),np.median(v[:20])]),'tilt',np.rad2deg(np.arccos(Q[0,2,2])),'body rpy',np.rad2deg(b[0,4:7]))
 m=np.c_[t-t[0],a,p[:,2]-np.median(p[:20,2]),u,np.interp(t,ts,d[:,0]),np.interp(t,ts,d[:,1]),w,u-w]
 print('min max',m.min(0).round(4),m.max(0).round(4))
 print('tail',m[-1].round(4))
 for i in range(0,len(m),10):
  if i==0 or abs(m[i,4]-m[i-10,4])>1 or np.linalg.norm(m[i,1:3]-m[i-10,1:3])>.03: print(m[i].round(3))
 return m
if __name__=='__main__':
 for name in sys.argv[1:]:analyze(name)
