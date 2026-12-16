import time,json,urllib.request,io
import numpy as np
from PIL import Image
get=urllib.request.build_opener(urllib.request.ProxyHandler({})).open
base='http://127.0.0.1:8765/api/'
frames=[];poses=[]
begin=time.monotonic()
while time.monotonic()-begin<30:
 try:
  obj=json.load(get(base+'odom',timeout=1))
  p=obj['leveled_body']
  poses.append([p[k] for k in ['stamp','x','y','z','yaw','latency']])
  r=get(base+'front.jpg',timeout=1); t=float(r.headers['X-Frame-Time'])
  if not frames or frames[-1][0]!=t:
   img=np.asarray(Image.open(io.BytesIO(r.read())).convert('L').resize((320,180))).astype(float)
   if not frames: ref=img
   h=np.corrcoef(ref.ravel(),img.ravel())[1,0]
   frames.append((t,round(h,4),round(np.mean(abs(ref-img)),2)))
 except Exception as e: print(str(e)[:90])
 time.sleep(.175)
if len(poses):
 A=np.array(poses);d=np.linalg.norm(A[:,1:3]-np.median(A[:,1:3],axis=0),axis=1)
 print(len(poses),'age ms',np.percentile(A[:,5],[0,50,95,100]).round(2),'x y z yaw span', np.ptp(A[:,1:5],axis=0).round(4))
 print('frame, vs first corr, MAE, closest odom dXY m, age ms')
 for t,h,l in frames:
  i=np.argmin(abs(A[:,0]-t))
  print(round(t,2),h,l,round(d[i],3),round(A[i,5]))
