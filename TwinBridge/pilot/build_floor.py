"""Project the decoded, merged 3F web mesh to a floor-supported planning grid."""
import json,sys,hashlib
from pathlib import Path
import numpy as np
from PIL import Image,ImageDraw
from scipy.ndimage import distance_transform_edt, label

src=Path(sys.argv[1])
web=Path(__file__).resolve().parents[1]/'web'
meta=json.loads((src/'geometry.json').read_text())
official=bool(meta.get('git'))
dest=web/('blender_tsinghua_harbor' if official else 'fusion')
asset='tsinghua_info_harbor_web.glb' if official else 'campus.glb'
digest=hashlib.sha256((dest/asset).read_bytes()).hexdigest()
assert digest==meta['glb_sha256'] and digest==hashlib.sha256((src/'campus.glb').read_bytes()).hexdigest()
T=np.array(meta['model_enu_from_v2'])
mesh=np.fromfile(src/'floor.f32','<f4').reshape(-1,3,3)
assert np.isfinite(mesh).all() and len(mesh)==sum(meta['layers'].values())
q=(mesh-T[:3,3])@T[:3,:3]
edges=q[:,1:]-q[:,:1]
nz=edges[:,0,0]*edges[:,1,1]-edges[:,1,0]*edges[:,0,1]
hi=q[:,:,2].max(axis=1);lo=q[:,:,2].min(axis=1)
# Require a positive, horizontal supporting surface at the registered level.
floor=(hi-lo<.005)&(hi>-.03)&(hi<.032)&(nz>.008)
ground=q[floor,:,:2]
origin=np.floor(ground.min(axis=(0,1)))-1
step=.05
nx,ny=np.ceil((np.ceil(ground.max(axis=(0,1)))+1-origin)/step).astype(int).tolist()
base=Image.new('L',(nx,ny));obs=Image.new('L',(nx,ny))
d=ImageDraw.Draw(base)
uv=np.floor((q[:,:,:2]-origin)/step).astype(int).reshape(-1,6)
for tri in uv[floor]:d.polygon(tri.tolist(),1)
d=ImageDraw.Draw(obs)
j=0
for name,count in meta['layers'].items():
    sl=slice(j,j+count);j+=count
    kind=2 if name in {'Fusion_Cabling','Fusion_Mobile','Fusion_Platform','Fusion_Arm','Fusion_Conveyor','Fusion_Tools','Fusion_Board','Fusion_Seats','Fusion_Printer','Fusion_Island','Fusion_DualScreen','Fusion_Storage'} else 1
    mask=(hi[sl]>.035)&(lo[sl]<.97)
    if official and name.startswith('L03 '):
        # Lab furniture is batched with walls in the upstream mesh.
        for tri in uv[sl][mask&(hi[sl]<2.25)]:d.polygon(tri.tolist(),2)
        mask &= hi[sl]>=2.25
    for tri in uv[sl][mask]:d.polygon(tri.tolist(),kind)
a=np.array(obs);support=np.array(base)>0
free=(a==0)&support
dist=distance_transform_edt(free)*step
# 0 unknown, 1 structure, 2 furnishings, 3 buffer, 4..16 cost by clearance.
radius=.45
a[free]=3
mask=dist>=radius
a[mask]=4+np.clip(np.floor((dist[mask]-radius)/step),0,12).astype('uint8')
component,k=label(mask)
for index in np.nonzero(np.bincount(component.ravel())[1:]<4)[0]+1:a[component==index]=3
v=a.ravel()
indices=np.r_[0,np.flatnonzero(np.diff(v))+1,len(v)]
runs=(np.diff(indices)*32+v[indices[:-1]]).tolist()
doc=dict(schema='twinbridge.3f.1',glb=digest,width=nx,height=ny,origin=origin.tolist(),cell=step,
         matrix=T.tolist(),radius=radius,runs=runs,frame='3F grid' if official else 'V2',floor='3F',simulationOnly=True)
if official:
    doc.update(commit=meta['git'],blend=meta['source'],reference=meta['reference'])
(dest/'navigation.json').write_text(json.dumps(doc,separators=(',',':')))
print(nx,ny,'area',round((a>=4).sum()*step**2,2),'runs',len(runs),'origin',origin)
