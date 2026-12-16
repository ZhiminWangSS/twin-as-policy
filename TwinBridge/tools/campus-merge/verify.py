import bpy,sys,json,math
from pathlib import Path
from mathutils import Matrix as M, Vector as V
root=Path(sys.argv[sys.argv.index('--')+1])
wd=root/'work/campusmerge'
D=bpy.data;s=bpy.context.scene
assert len(D.scenes)==1 and s.frame_current==1 and s.camera.name.startswith('01') and len(s.objects)>5400
assert len(D.images)==2 and all(i.packed_file for i in D.images) and not D.libraries
assert all(n.sky_type=='NISHITA' for n in s.world.node_tree.nodes if n.type=='TEX_SKY')
assert not any(o.type=='MESH' and not o.data for o in s.objects)
orig=json.loads((wd/'original.json').read_text())
def meshinfo(o):return [len(o.data.vertices),len(o.data.polygons)]
for name,counts in orig.items():
 if name.startswith('L03'):continue
 if name.startswith('科研楼 • north'):
  parts=[meshinfo(o) for o in s.objects if o.name.startswith(('科研楼 • north','科研楼 · 4 至','科研楼 · 通高'))]
  assert [sum(v) for v in zip(*parts)]==counts
 else:assert meshinfo(s.objects[name])==counts
doc=json.loads(D.texts['01 放置参数 · 仅供核对.json'].as_string())
E=M(doc['site_from_floorplan']);T=M(doc['model_enu_from_v2'])
assert abs(T.to_3x3().determinant()-1)<.0001 and not doc['survey_verified']
def by(txt):return next(o for o in s.objects if o.name.startswith(txt))
m=by('3F · 实验室原点').matrix_world
assert all((m[i]-T[i]).length<.00005 for i in range(4))
def point(p):return E@V(p)
dep=bpy.context.evaluated_depsgraph_get()
def cast(p,d,length):
 hit,co,n,ix,o,mat=s.ray_cast(dep,point(p),E.to_3x3()@V(d),distance=length)
 return (o.name, list(E.inverted()@co)) if hit else None
result={}
for i in [1,2,3,4,5,6,1,6,2,1]:
 s.frame_set(i);bpy.context.view_layer.update()
 assert s.camera==sorted(s.timeline_markers,key=lambda x:x.frame)[i-1].camera
 for obj in [by('科研楼 · 4 至'),by('科研楼 · 通高'),by('顶面'),by('L03 · 走廊百叶')]:
  assert obj.visible_get()==(i>=3) and obj.hide_render==(i<3),(i,obj.name,obj.hide_render,obj.visible_get())
 assert by('隔断立框').visible_get()==(i>1)
 assert by('Go2 · R003').visible_get() and not by('Unitree Go2').visible_get()
 assert by('工具台').visible_get() and by('实木门扇').visible_get()
 if i==3:
  records=[]
  for j in range(9):
   for h in [.22,.65,1.25,1.9]:
    y=19.66+.085*j
    q=cast((96.35,y,8.845+h),(-1,0,0),7.86)
    if q:records.append((j,h,q))
  print('walkthrough blockers',len(records),records[:3])
  result['blocked_rays']=len(records)
  floor=[cast((96.35-j*.041,20,9.03),(0,0,-1),.28) for j in range(193)]
  print('floor misses',sum(v is None for v in floor),'floor levels',sorted(set(round(p[1][2],3) for p in floor if p)),flush=True)
  result.update(floor_misses=sum(v is None for v in floor))
  assert all(floor)
  assert not records
 print(i,s.camera.name, 'OK',flush=True)
print('checked campus meshes',len(orig),'total objects',len(s.objects),'two embedded images',len(D.images),'libraries',len(D.libraries),flush=True)
(wd/'verification.json').write_text(json.dumps(result))
