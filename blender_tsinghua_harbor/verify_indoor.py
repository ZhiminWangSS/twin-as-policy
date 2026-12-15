"""Run in Blender after both build scripts to test the delivered assets."""
from pathlib import Path
import json, sys, struct, base64
import bpy
root=Path(__file__).resolve().parent
sys.path.insert(0,str(root))
import reconstruct_tsinghua_harbor as h

def gltf(path):
    with path.open('rb') as fp:
        magic,v,total,size,tag=struct.unpack('<4sIII4s',fp.read(20))
        assert magic==b'glTF' and v==2 and total==path.stat().st_size and tag==b'JSON'
        return json.loads(fp.read(size))

def names(doc):
    return {n['name'] for n in doc['nodes']}

def verify():
    record=json.loads((root/'campus_manifest.json').read_text())
    nav=record['navigation']
    before=root/'work'/'before_indoor.json'
    if before.exists():
        old=json.loads(before.read_text())
        for k in ('frame','buildings'):assert old[k]==record[k],k
        def graph(n):return {k:v for k,v in n.items() if k!='validation'}
        assert graph(old['navigation'])==graph(nav)
        print('Graph, buildings and calibration match baseline',flush=True)
    grid=json.loads((root/'traversability_grid.json').read_text())
    values=base64.b64decode(grid['data_b64'])
    assert len(values)==grid['width']*grid['height']==353**2
    for i,k in enumerate(('walkable','stairs_or_curb','non_traversable')):
        assert values.count(i)==grid['stats_m2'][k]
    targets={'L03 • lab suite and corridor','L01 • marble lobby, runners, lift cabin',
             'Atrium • galleries and helical stair','Atrium • spider glazing and layered threshold'}
    web=root/'tsinghua_info_harbor_web.glb'
    full=root/'tsinghua_info_harbor.glb'
    w=gltf(web)
    assert all(im['mimeType']=='image/webp' and 'bufferView' in im for im in w['images'])
    assert all('KHR_draco_mesh_compression' in p['extensions'] for mesh in w['meshes'] for p in mesh['primitives'])
    assert not any(s.startswith(('Planned','Unitree')) for s in names(w))
    old_web=root/'work'/'before_indoor.glb'
    if old_web.exists():assert names(gltf(old_web))<=names(w),names(gltf(old_web))-names(w)
    for path in (full,web):
        d=gltf(path)
        assert targets<=names(d)
        assert len(d['images'])>=26
        mapped=set()
        for n in d['nodes']:
            if n['name'] not in targets:continue
            mesh=d['meshes'][n['mesh']]
            triangles=0
            for p in mesh['primitives']:
                m=d['materials'][p['material']]
                triangles+=d['accessors'][p['indices']]['count']//3
                if 'baseColorTexture' in m['pbrMetallicRoughness']:
                    assert 'TEXCOORD_0' in p['attributes'] and 'normalTexture' in m
                    mapped.add(m.get('extras',{}).get('finish',m['name']))
            print(path.name,n['name'],triangles,'triangles',flush=True)
        assert {'labCarpet','marble','greyMarble','veinStone','mat','stairRock','satinSteel','polishedTile'}<=mapped,mapped
        print(path.name,len(d['nodes']),'nodes',len(d['images']),'images',sorted(mapped),flush=True)
    h.verify_exports()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    assert 'FINISHED' in bpy.ops.import_scene.gltf(filepath=str(web))
    bpy.context.view_layer.update()
    # Run the original BVH logic on the *decoded* Draco triangles in world coordinates.
    for ob in bpy.context.scene.objects:
        if ob.type!='MESH' or ob.name.startswith('Sign •'):continue
        b=h.Batch('Decoded',ob.name)
        b.verts=[tuple(ob.matrix_world @ v.co) for v in ob.data.vertices]
        b.faces=[tuple(p.vertices) for p in ob.data.polygons]
    assert targets<=set(h.BATCHES)
    h.NODES.update(nav['waypoints_m'])
    h.EDGES.extend(nav['edges'])
    h.validate_graph(record)
    print('Decoded web mesh verified:',nav['validation'],flush=True)

verify()
