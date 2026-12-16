"""Run inside Blender with the merged Tsinghua Harbor file already open. Never save back."""
from pathlib import Path
from collections import defaultdict
import hashlib,json,sys
import bpy,numpy as np

out=Path(sys.argv[sys.argv.index('--')+1]).resolve()
out.mkdir(exist_ok=True,parents=True)
source=Path(bpy.data.filepath)
assert source.is_file() and source.parent!=out
scene=bpy.context.scene
scene.frame_set(3)    # reveal the moving sectional walls
dep=bpy.context.evaluated_depsgraph_get()
assert scene.unit_settings.scale_length==1 and scene.unit_settings.system=='METRIC'
names=['','Shell','Entrance','Blinds','Cut','Storage','DualScreen','Island','Printer','Seats','Board','Tools','Conveyor','Arm','Platform','Mobile','ArchivedDog','Cabling']
groups=defaultdict(list)
cams=[]
cfg=json.loads(next(t for t in bpy.data.texts if t.name.startswith('01 放置参数')).as_string())
lab=next(c for c in scene.collection.children if c.name.startswith('08  '))
l03=next(o for o in scene.objects if o.name.startswith('L03 •'))
def append(name,o):
    ob=o.evaluated_get(dep)
    mesh=bpy.data.meshes.new_from_object(ob,depsgraph=dep)
    mesh.transform(ob.matrix_world)
    groups[name].append(mesh)
append('Suite',l03)
for o in scene.objects:
    if o.name.startswith('L03 · '):
        key='Baffles' if '走廊百叶' in o.name else 'South' if '南隔墙' in o.name else 'Trim'
        append(key,o)
for co in lab.children:
    if co.name.startswith('门厅接口'):
        for o in co.objects:append('Threshold',o)
        continue
    code=co.name.split()[0]
    for o in co.objects:
        if o.type=='CAMERA' and int(o.name[:2])<10:
            cams.append(dict(name=o.name,eye=list(o.matrix_world.translation),
                forward=(-np.array(o.matrix_world)[:3,2]).tolist(),fov=o.data.angle_y))
        if o.type not in ('MESH','CURVE','FONT') or code in ('16','20'):continue
        name='Hall' if code=='04B' else names[int(code)]
        if code=='04' and o.location.z>2.78:name='Roof'
        if code=='04B' and o.location.z>2.78:name='HallRoof'
        if code=='01' and o.location.z<0:name='Floor'
        if code=='03' and o.name.startswith('叶缘'):continue
        ob=o.evaluated_get(dep)
        mesh=bpy.data.meshes.new_from_object(ob,depsgraph=dep)
        mesh.transform(ob.matrix_world)
        if not len(mesh.polygons):continue
        if o.name.startswith(('铝百叶','方块地毯')):
            # Replace sub-mm bevels with the same oriented envelope for the web.
            verts=[tuple(ob.matrix_world @ __import__('mathutils').Vector(p)) for p in ob.bound_box]
            mat=mesh.materials[0]
            mesh=bpy.data.meshes.new('panel')
            mesh.from_pydata(verts,[],[(0,1,2,3),(4,7,6,5),(0,4,5,1),(3,2,6,7),(1,5,6,2),(0,3,7,4)])
            mesh.materials.append(mat)
        groups[name].append(mesh)

def basic(m):
    nodes=m.node_tree.nodes if m.node_tree else []
    bs=next((n for n in nodes if n.type=='BSDF_PRINCIPLED'),None)
    rgb=list(m.diffuse_color[:3])
    ramp=next((n for n in nodes if n.type=='VALTORGB'),None)
    if ramp:rgb=np.mean([tuple(e.color[:3]) for e in ramp.color_ramp.elements],axis=0).tolist()
    alpha=next((n.inputs[0].default_value for n in nodes if n.type=='MIX_SHADER'),1.)
    metal=bs.inputs['Metallic'].default_value if bs else 0.
    rough=bs.inputs['Roughness'].default_value if bs else .65
    emit=bs.inputs['Emission Strength'].default_value if bs else 0.
    # No video frames, image paths or raw whiteboard notes in the browser.
    if m.name in ['trim','portal','ink','glass','red','jade','steel','silver','halo','mortar','clear','skyglass','timber']:
        alpha={'clear':.22,'skyglass':.48,'glass':.5}.get(m.name,1.)
        if bs:rgb=list(bs.inputs['Base Color'].default_value[:3])
    m.node_tree.nodes.clear()
    bs=m.node_tree.nodes.new('ShaderNodeBsdfPrincipled')
    m.node_tree.links.new(bs.outputs[0],m.node_tree.nodes.new('ShaderNodeOutputMaterial').inputs[0])
    for key,v in [('Base Color',(*rgb,1.)),('Metallic',min(.35,metal)),('Roughness',max(.36,rough)),('Alpha',alpha),
                  ('Emission Color',(*rgb,1.)),('Emission Strength',min(.65,emit))]:
        bs.inputs[key].default_value=v
    if alpha<1:m.surface_render_method='BLENDED'

mats={m for batch in groups.values() for geom in batch for m in geom.materials if m}
for m in mats:basic(m)
dst=bpy.data.scenes.new('Lab V2')
bpy.context.window.scene=dst
surfaces={}
for name,batch in groups.items():
    objs=[bpy.data.objects.new('part',me) for me in batch]
    for ob in objs:dst.collection.objects.link(ob)
    active=objs[0]
    bpy.context.view_layer.objects.active=active
    if len(objs)>1:
        with bpy.context.temp_override(active_object=active,selected_objects=objs,selected_editable_objects=objs):
            assert 'FINISHED' in bpy.ops.object.join()
    active.name='Fusion_'+name
    me=active.data
    me.name=active.name
    v=np.empty(3*len(me.vertices),np.float32)
    me.vertices.foreach_get('co',v)
    ix=np.empty(3*len(me.loop_triangles),np.int32)
    me.loop_triangles.foreach_get('vertices',ix)
    tris=v.reshape(-1,3)[ix.reshape(-1,3)]
    assert len(tris)>0 and np.isfinite(tris).all()
    print(name,len(batch),len(tris),flush=True)
    surfaces[name]=tris
np.savez_compressed(out/'triangles.npz',**surfaces)
info=dict(placement=cfg,source=source.name,sha256=hashlib.sha256(source.read_bytes()).hexdigest(),unit='m',cameras=sorted(cams,key=lambda c:c['name']),
          layers={k:len(v) for k,v in surfaces.items()},objects=sum(len(a) for a in groups.values()))
(out/'source.json').write_text(json.dumps(info,ensure_ascii=False,indent=2))
assert len(dst.objects)==len(groups)
bpy.ops.export_scene.gltf(filepath=str(out/'interior.glb'),export_format='GLB',use_active_scene=True,
    export_cameras=False,export_lights=False,export_animations=False,export_yup=True,
    export_texcoords=False,export_image_format='NONE',export_draco_mesh_compression_enable=True,
    export_draco_position_quantization=16,export_draco_normal_quantization=10)
