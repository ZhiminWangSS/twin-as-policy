"""Blender scripting workspace: open and run. Import a separate, local-metric collection."""
from pathlib import Path
import json
import bpy

text=bpy.context.space_data.text if getattr(bpy.context.space_data,'type',None)=='TEXT_EDITOR' else None
src=bpy.path.abspath(text.filepath) if text and text.filepath else __file__
root=Path(src).resolve().parent.parent/'web'/'measured'
rev=json.loads((root/'latest.json').read_text())['version']
doc=json.loads((root/rev/'report.json').read_text())
group=bpy.data.collections.new('Go2 Lab '+rev+' • local metres')
bpy.context.scene.collection.children.link(group)
group['coordinate_frame']='lab_metric'
group['verified_campus_alignment']=False
group['campus_inlier']=doc['campus']['best']['inlier']
before=set(bpy.data.objects)
bpy.ops.import_scene.gltf(filepath=str(root/rev/'lab.glb'))
for ob in set(bpy.data.objects)-before:
    group.objects.link(ob)
    for coll in list(ob.users_collection):
        if coll!=group:coll.objects.unlink(ob)
    if ob.name.startswith('Ceiling'):
        ob.hide_set(True)
        ob.hide_render=True
print('Imported '+rev+' in a local coordinate system. No campus placement was applied.')
