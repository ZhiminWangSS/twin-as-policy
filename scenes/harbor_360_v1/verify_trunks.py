"""Cross-check the entire mapped road widths against exported tree/palm base rings."""
import json,struct,math,hashlib
from pathlib import Path
root=Path(__file__).resolve().parent
m=json.loads((root/'campus_manifest.json').read_text())
data=(root/'scene.glb').read_bytes()
size=struct.unpack_from('<I',data,12)[0]
g=json.loads(data[20:20+size])
print('GLB',hashlib.sha256(data).hexdigest())
def distedge(x,y,a,b):
 d,e=b[0]-a[0],b[1]-a[1]
 if not d and not e:return 1e6
 t=min(max(((x-a[0])*d+(y-a[1])*e)/(d*d+e*e),0),1)
 return math.hypot(x-a[0]-d*t,y-a[1]-e*t)
def tolocal(x,y):
 u,v=m['calibration']['origin_px']
 a,b=x+(u-771.5)*.5515,y+(462-v)*.5515
 return (round(math.cos(.042)*a-math.sin(.042)*b,2),round(math.sin(.042)*a+math.cos(.042)*b,2))
flags=[];total=0
for mesh in g['meshes']:
 if mesh['name'] not in ('Park • Shade trees','Park • Royal palms'):continue
 for p in mesh['primitives']:
  if g['materials'][p['material']]['name'] not in ('bark','clad'):continue
  a=g['accessors'][p['attributes']['POSITION']];b=g['bufferViews'][a['bufferView']]
  off=size+28+b.get('byteOffset',0)+a.get('byteOffset',0)
  bases=[]
  for i in range(a['count']):
   x,z,y=struct.unpack_from('<fff',data,off+i*b.get('byteStride',12));y=-y
   if z>.95:continue
   for ring in bases:
    if math.dist(ring[0],(x,y))<.41:ring.append((x,y));break
   else:bases.append([(x,y)])
  for ring in bases:
   x,y=[(min(A)+max(A))*.5 for A in zip(*ring)]
   rad=max(math.dist((x,y),p) for p in ring); total+=1
   for r in m['roads']:
    p=r['centerline_m']
    margin=min(distedge(x,y,a,b) for a,b in zip(p,p[1:]))-r['width_m']/2-rad
    if margin<0:flags.append((mesh['name'],tolocal(x,y),r['name'],round(margin,3)))
print(total,'tree and palm bases checked against',len(m['roads']),'road centerlines including full widths.',len(flags),'intrusions.')
for f in flags:print(f)
assert total>100 and not flags
