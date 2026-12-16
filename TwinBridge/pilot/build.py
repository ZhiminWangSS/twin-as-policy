"""Build a conservative 2.5 cm obstacle projection from the exact decoded web mesh."""
from pathlib import Path
import sys, hashlib,json
import numpy as np
folder=Path(__file__).resolve().parent
src=Path(sys.argv[1])
meta=json.loads((src/'geometry.json').read_text())
assert hashlib.sha256((folder.parent/'web/fusion/campus.glb').read_bytes()).hexdigest()==meta['glb_sha256']
T=np.array(meta['model_enu_from_v2'])
p=np.fromfile(src/'floor.f32','<f4').reshape(-1,3,3)
q=(p-T[:3,3])@T[:3,:3]
hi,lo=q.max(axis=1),q.min(axis=1)
q=q[(hi[:,2]>.035)&(lo[:,2]<.97)&(hi[:,0]>=-.3)&(hi[:,1]>=-.3)&(lo[:,0]<5.6)&(lo[:,1]<6.9)]
r=.025
# Each cell touched by a projected triangle box is occupied, including furniture feet.
grid=np.zeros((224,280),bool)
for tri in q:
    a,b=np.floor(tri[:,:2].min(axis=0)/r).astype(int);c,d=np.floor(tri[:,:2].max(axis=0)/r).astype(int)
    if c>=0 and d>=0:grid[max(0,a):c+1,max(0,b):d+1]=True
pts=(np.argwhere(grid)+.5)*r
pts=pts@T[:2,:2].T+T[:2,3]
(folder/'lab.json').write_text(json.dumps(dict(glb=meta['glb_sha256'],cell=r,mm=(pts*1000).round().astype(int).tolist()),separators=(',',':')))
print(len(q),len(pts),np.linalg.norm(pts-[47.486,62.714],axis=1).min())
