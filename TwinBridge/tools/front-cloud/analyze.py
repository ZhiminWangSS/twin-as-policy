import numpy as np, json, collections
from pathlib import Path
D=Path(__file__).resolve().parent
T=D.parent.parent
m=json.load(open(T/'web/fusion/match.json'))
a=m['latest']
M=np.array(a['model_from_odom']);Z=m['model_enu_from_v2'][2][3]
def tobody(p,body=a['body_odom']):
 t=M[:3,:3]@body[:3]+M[:3,3]
 vec=M[:3,:3]@np.array([np.cos(body[3]),np.sin(body[3]),0])
 c,s=vec[:2]/np.linalg.norm(vec[:2])
 b=p@M[:3,:3].T+M[:3,3]-[t[0],t[1],Z]
 return b@np.array([[c,-s,0],[s,c,0],[0,0,1]])
def stats(p):
 if len(p)==0:return 'empty'
 return np.round(np.percentile(p,[0,5,50,95,100],axis=0),4)
if __name__=='__main__':
 frames=[json.loads(l) for l in open(D/'scan.jsonl') if l[0]=='[']
 print('n',len(frames))
 d=np.concatenate([np.c_[tobody(np.asarray(p).reshape(-1,3)/1e3,[-.30292,-.01758,.00093,.00038]),np.full(len(p)//3,i)] for i,(t,p) in enumerate(frames)])
 x,y,z,i=d.T
 e=d[(abs(y)<.48)&(x>-.4)&(x<1.2)&(z>=.045)&(z<=.97)]
 print('front obstacle',len(e),'in',len(set(e[:,3])),stats(e))
 print('x',collections.Counter(np.round(e[:,0],2)).most_common(20))
 print('z',collections.Counter(np.round(e[:,2],2)).most_common(20))
 print('ex',e[:17])
 for a0 in np.arange(.3,1.31,.1):
  f=d[(x>a0)&(x<a0+.1)&(abs(y)<.3)&(z<.97)]
  if len(f):print(round(a0,1),len(f),np.round(np.percentile(f[:,2],[0,5,50,95,100]),4))
 print('history')
 for directory in sorted((T/'surveys').iterdir())[-9:]:
  if not (directory/'session.json').exists():continue
  info=json.load(open(directory/'session.json'));p=np.loadtxt(directory/'scan.ply',skiprows=8)
  b=info['path'][-1]['body_O'];q=p-np.array([b[k] for k in ('x','y','z')])
  u,v=np.cos(b['yaw']),np.sin(b['yaw']);x,y,z=q@np.array([u,v,0]),q@np.array([-v,u,0]),q[:,2]+.427
  obs=np.column_stack([x,y,z])[(x>.45)&(x<1.18)&(abs(y)<.36)&(z>=.045)&(z<.97)]
  print(directory.name,len(obs),np.around(np.median(obs,axis=0),3) if len(obs) else None,'body',np.round(list(b.values()),2))
