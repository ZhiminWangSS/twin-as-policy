"""Rebuild only from the pinned 360 scene. No survey or legacy registration input."""
import hashlib,json,math,shutil,sys,subprocess
from pathlib import Path
import numpy as np
from PIL import Image,ImageDraw
from scipy.ndimage import distance_transform_edt,label
from collections import Counter
root=Path(sys.argv[1]).resolve()
rev='8862940577ffdcf3721affafaaa0d3f04574693a'
src=root/'scenes/harbor_360_v1'
dest=Path('stage')
dest.mkdir(exist_ok=True)
def sha(f):return hashlib.sha256(f.read_bytes()).hexdigest()
def put(name,o):(dest/name).write_text(json.dumps(o,ensure_ascii=False,separators=(',',':')))
for file in ['scene_web.glb','campus_manifest.json','traversability_grid.json','render_ortho_amap.png','traversability_overlay.png','verification.json']:
    f=src/file
    obj=subprocess.check_output(['git','-C',root,'rev-parse',rev+':'+str(f.relative_to(root))]).strip()
    assert subprocess.check_output(['git','-C',root,'hash-object',f]).strip()==obj,file
    shutil.copyfile(f,dest/file)
m=json.loads((src/'campus_manifest.json').read_text())
assert sha(src/'campus_manifest.json')==json.loads((src/'verification.json').read_text())['sha256']['campus_manifest.json']
cal=m['calibration']
assert m['units']=='metre' and m['axes']==['east','north','up'] and m['schema']=='harbor_360_v1.round1'
# Architectural coordinates in site_plan.py. Rotate clockwise .042 from ENU.
u,v=cal['origin_px'];scale=cal['meters_per_pixel']
C,D=math.cos(.042),math.sin(.042)
z=m['waypoints_m']['lab'][2]
T=np.array([[C,D,0,(771.5-u)*scale],[-D,C,0,(v-462)*scale],[0,0,1,z],[0,0,0,1.]])
assert np.allclose(T@[11.8,26.35,0,1],[*m['waypoints_m']['lab'],1],atol=1e-6)
subprocess.run(['node','decode.mjs',src],check=True,stdout=subprocess.DEVNULL)
layers=json.load(open('layers.json'))
mesh=np.fromfile('floor.f32','<f4').reshape(-1,3,3)
assert np.isfinite(mesh).all() and len(mesh)==sum(layers.values())
q=(mesh-T[:3,3])@T[:3,:3]
e=q[:,1:]-q[:,:1]
nz=e[:,0,0]*e[:,1,1]-e[:,1,0]*e[:,0,1]
hi=q[:,:,2].max(axis=1);lo=q[:,:,2].min(axis=1)
# Only supported third-floor surfaces, no lift shaft or inferred floor in the atrium.
third=np.repeat([name.startswith('L03 ') for name in layers],list(layers.values()))
floor=third&(hi-lo<.005)&(hi>-.03)&(hi<.032)&(nz>.008)
ground=q[floor,:,:2]
origin=np.floor(ground.min(axis=(0,1)))-1
step=.05
nx,ny=np.ceil((np.ceil(ground.max(axis=(0,1)))+1-origin)/step).astype(int).tolist()
assert nx*ny<3000000
base=Image.new('L',(nx,ny));obs=Image.new('L',(nx,ny))
uv=np.floor((q[:,:,:2]-origin)/step).astype(int).reshape(-1,6)
d=ImageDraw.Draw(base)
for tri in uv[floor]:d.polygon(tri.tolist(),1)
d=ImageDraw.Draw(obs)
j=0
for name,count in layers.items():
    sl=slice(j,j+count);j+=count
    mask=(hi[sl]>.035)&(lo[sl]<.97)
    if name.startswith('L03 '):
        for tri in uv[sl][mask&(hi[sl]<2.25)]:d.polygon(tri.tolist(),2)
        mask &= hi[sl]>=2.25
    for tri in uv[sl][mask]:d.polygon(tri.tolist(),1)
a=np.array(obs);support=np.array(base)>0
free=(a==0)&support
dist=distance_transform_edt(free)*step
radius=.45
a[free]=3
mask=dist>=radius
a[mask]=4+np.clip(np.floor((dist[mask]-radius)/step),0,12).astype('uint8')
component,k=label(mask)
for index in np.nonzero(np.bincount(component.ravel())[1:]<4)[0]+1:a[component==index]=3
v=a.ravel()
indices=np.r_[0,np.flatnonzero(np.diff(v))+1,len(v)]
runs=(np.diff(indices)*32+v[indices[:-1]]).tolist()
doc=dict(schema='twinbridge.3f.1',glb=sha(src/'scene_web.glb'),width=nx,height=ny,origin=origin.tolist(),cell=step,
         matrix=T.tolist(),radius=radius,runs=runs,frame='harbor_360_v1',floor='3F',simulationOnly=True,commit=rev,
         manifest=sha(src/'campus_manifest.json'),campus=sha(src/'traversability_grid.json'))
put('navigation.json',doc)
print(nx,ny,'area',round((a>=4).sum()*step**2,2),'runs',len(runs),'origin',origin)
for name,p in m['waypoints_m'].items():
    if p[-1]!=z:continue
    xy=((p-T[:3,3])@T[:3,:3])[:2]
    x,y=np.floor((xy-origin)/step).astype(int)
    print(name,xy.round(2),a[y,x],component[y,x],round(dist[y,x],2))
