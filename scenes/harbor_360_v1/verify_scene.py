"""Run blender --factory-startup -b --python-exit-code 1 --python verify_scene.py"""
import bpy,sys,json,math,hashlib
from mathutils import Vector
from pathlib import Path
root=Path(__file__).resolve().parent
sys.path.insert(0,str(root))
from clearance import probe
assert hashlib.sha256((root/'campus_manifest.json').read_bytes()).hexdigest()=='28e817590f15f7419a1d48ab1a0be4dfb26ed8b7889a1af51abfe301cf288dbb'
from scene_views import views
m=json.loads((root/'campus_manifest.json').read_text())
pts=m['waypoints_m'];edges=m['edges'];walk=m['walkthrough']
adj={k:set() for k in pts}
for e in edges:
    a,b=e['source'],e['target']
    assert abs(math.dist(pts[a],pts[b])-e['length_m'])<1e-6 and b not in adj[a]
    adj[a].add(b);adj[b].add(a)
connected=set()
stack=[walk[0]['node']]
while stack:
    a=stack.pop()
    if a in connected:continue
    connected.add(a);stack.extend(adj[a]-connected)
assert connected==set(pts)
for i,j in zip(walk,walk[1:]):
    assert j['t_s']>i['t_s']
    assert j['node']==i['node'] or j['node'] in adj[i['node']]
assert m['planned_path']==[x['node'] for i,x in enumerate(walk) if not i or x['node']!=walk[i-1]['node']]
assert walk[0]['t_s']==0 and walk[-1]['t_s']==m['video']['duration_s']
stats=dict(nodes=len(pts),edges=len(edges),connected=True,events=len(walk),trace_length_m=sum(math.dist(pts[a],pts[b]) for a,b in zip(m['planned_path'],m['planned_path'][1:])))
for ext in ['blend','glb']:
    path=root/('scene.'+ext)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    if ext=='blend':result=bpy.ops.wm.open_mainfile(filepath=str(path))
    else:result=bpy.ops.import_scene.gltf(filepath=str(path))
    assert result=={'FINISHED'}
    bpy.context.view_layer.update()
    objs=[o for o in bpy.context.scene.objects if o.type=='MESH']
    assert len(objs)>50 and any(o.name=='LiftCar' for o in objs)
    assert all(len(o.data.polygons) and not o.data.validate(verbose=True) for o in objs)
    assert all(any(o.name.startswith(level+' • ') for o in objs) for level in ['L01','L02','L03','Atrium'])
    if ext=='blend':
        assert all(bpy.data.collections.get(level) for level in ['L01','L02','L03','Atrium'])
        assert all(bpy.data.objects[n]['timestamp_s']==v[0] for n,v in views.items())
    coords=[o.matrix_world@v.co for o in objs for v in o.data.vertices]
    assert all(math.isfinite(u) for p in coords for u in p)
    bounds=[[f(q) for q in zip(*coords)] for f in [min,max]]
    triangles=sum(len(p.vertices)-2 for o in objs for p in o.data.polygons)
    v=probe(pts,edges)
    assert not v['failures'] and v['poses']==m['validation']['poses']
    stats[ext]=dict(meshes=len(objs),triangles=triangles,bounds=bounds,poses=v['poses'],failures=v['failures'],downward_locations=v['downward_rays'],max_step_m=max(row['max_step_m'] for row in v['per_edge']))
    del coords
    if ext=='blend':
        cam=bpy.data.objects['ortho_amap']
        assert abs(cam.data.ortho_scale-705.92)<.0001 and Vector(cam.rotation_euler).length<1e-6
        assert math.dist(list(cam.location)[:2],m['calibration']['ortho_center_m'][:2])<.0001
assert stats['blend']['triangles']==stats['glb']['triangles']
assert all(math.dist(a,b)<1e-4 for a,b in zip(stats['blend']['bounds'],stats['glb']['bounds']))
import verify_trunks
stats['trunks']=dict(bases=verify_trunks.total,road_axes=len(m['roads']),intrusions=len(verify_trunks.flags))
stats['sha256']={f:hashlib.sha256((root/f).read_bytes()).hexdigest() for f in ['scene.blend','scene.glb','campus_manifest.json']}
print(json.dumps(stats,indent=2))
(root/'verification.json').write_text(json.dumps(stats,indent=2)+'\n')
