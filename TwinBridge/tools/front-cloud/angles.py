from raw import *
rr=np.linalg.norm(raw[:,3:6],axis=1)
x,y,z,a,b,c,I,tag,line,num,k,t=raw.T
u=raw[:,3:6]/rr[:,None]
Q=(rr>.45)&front(raw)
F=(abs(z)<.025)&(abs(y)<.68)&(x>.65)&(x<1.3)
fidx=np.where(F)[0];qidx=np.where(Q)[0]
dist,kd=cKDTree(u[F]).query(u[Q])
for angle in (.1,.2,.3,.5):
 inds=cKDTree(u[F]).query_ball_point(u[Q],np.radians(angle))
 totals=[len(np.unique(k[fidx[ids]])) for ids in inds]
 print(angle,np.sum(np.array(totals)>=1),np.sum(np.array(totals)>=3),stats(totals))
print('gap',stats(rr[fidx[kd]]-rr[Q]))
print('raw by line')
for i in range(4):
 cond=(line==i)&(abs(y)<.48)&(a>0)&(rr<1.15)&(x>.45)
 print(i,cond.sum(),(cond&Q).sum(),stats(np.rad2deg(np.arcsin(u[cond,2]))))
for angle in (.15,.3,.5,.7):
 dist2,idx=cKDTree(u[Q]).query(u[Q],k=20,distance_upper_bound=np.radians(angle))
 close=[]
 for j,row in enumerate(idx):
  ii=qidx[row[row<len(idx)]]
  close.append(len(np.unique(k[ii[abs(rr[ii]-rr[qidx[j]])<.025]])))
 print('echo consistent across frames',angle,stats(close))
print('max time delta')
print(raw[:1,11],mapped[:1,11])
for dt in [0,-1,1]:
 dd=[];diff=[]
 for ki in np.unique(mapped[:,10]):
  subset=mapped[(mapped[:,10]==ki)&front(mapped)]
  if len(subset)==0:continue
  ti=subset[0,11]
  tf=np.array([t for t,p in d['raw']])
  sel=np.argmin(abs(tf-ti))+dt
  if not 0<=sel<len(tf):continue
  raws=raw[(k==sel)&(num%3==0)]
  if len(raws)==0:continue
  dd.extend(cKDTree(raws[:,3:6]).query(subset[:,3:6])[0])
  diff.append(ti-tf[sel])
 print('time gap',dt,stats(diff),stats(dd),len(dd),sum(np.array(dd)<.02))
