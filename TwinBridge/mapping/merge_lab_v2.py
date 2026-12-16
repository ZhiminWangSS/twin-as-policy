"""Add a separate snapshot scene to a copy of the lab, in native Blender XYZ."""
import bpy, json, hashlib, math, sys
from pathlib import Path
from mathutils import Matrix
app=Path(sys.argv[sys.argv.index('--')+1]).resolve()
dest=app/'机器人实验室-V2-雷达对齐.blend'
src=Path(bpy.data.filepath)
report=json.loads((app/'web/lab-v2/alignment.json').read_text())
assert src.resolve()!=dest.resolve() and not dest.exists() and report['local_preview']
assert report['source']['sha256']==hashlib.sha256(src.read_bytes()).hexdigest()
mesh=app/'web/measured'/report['reference']/'lab.glb'
assert hashlib.sha256(mesh.read_bytes()).hexdigest()==report['reference_sha256']
scene=bpy.context.scene.copy()
scene.use_fake_user=True
scene.name='00 | TwinBridge · V2 与 R003'
scene['campus_enu_verified']=False
scene['snapshot']='R003'
bpy.context.window.scene=scene
for c in list(scene.collection.children):
    if c.name.startswith('16 '):scene.collection.children.unlink(c)
assert not any(o.name.startswith('四足机器人') for o in scene.objects)
scene.frame_set(1)
def collection(name):
    c=bpy.data.collections.new(name)
    scene.collection.children.link(c)
    return c
def link(c,name,me=None):
    ob=bpy.data.objects.new(name,me)
    c.objects.link(ob)
    return ob
scan=collection('20  实测 R003  |  显示此集合叠加雷达')
marker=collection('21  Go2  |  采集末帧 · 估计位置与航向')
T=Matrix(report['v2_from_lab'])
root=link(scan,'V2_from_lab  |  米')
root.matrix_world=T
root.empty_display_size=.15
before=set(bpy.data.objects)
bpy.ops.import_scene.gltf(filepath=str(mesh))
obs=set(bpy.data.objects)-before
for ob in obs:
    scan.objects.link(ob)
    for c in list(ob.users_collection):
        if c!=scan:c.objects.unlink(ob)
    if not ob.parent:ob.parent=root
    if ob.name.startswith(('Floor','Ceiling')):
        ob.hide_viewport=True;ob.hide_render=True
assert len(obs)>=6
scan.hide_viewport=True;scan.hide_render=True
x,y,z,a=report['last_body_v2']
v=[];f=[]
for i in range(80):
    for r in (.394,.426):
        t=i*math.pi/40
        v.append((r*math.cos(t),r*math.sin(t),0))
    n=(i+1)%80*2
    f.append((2*i,2*i+1,n+1,n))
v.extend([(.74,0,0),(.492,.126,0),(.492,-.126,0),(-.17,-.025,0),(.36,-.025,0),(.36,.025,0),(-.17,.025,0)])
f.extend([(160,161,162),(163,164,165,166)])
me=bpy.data.meshes.new('Go2 · heading')
me.from_pydata(v,[],f);me.update()
mat=bpy.data.materials.new('Go2 · 珊瑚橙')
mat.diffuse_color=(1.,.12,.016,1.)
mat.use_nodes=True
bs=mat.node_tree.nodes.get('Principled BSDF')
for k in ['Base Color','Emission Color']:bs.inputs[k].default_value=mat.diffuse_color
bs.inputs['Emission Strength'].default_value=.65
me.materials.append(mat)
pin=link(marker,'Go2 • R003 采集末帧',me)
pin.location=(x,y,.04);pin.rotation_euler.z=a
pin['estimated_body_z_m']=z
pin['yaw_degrees']=math.degrees(a)
pin.modifiers.new('标记厚度','SOLIDIFY').thickness=.008
bpy.data.texts.new('TwinBridge 导读').write('默认场景 00 使用 V2 原坐标，米制。橙色圆圈是 R003 末帧机身中心投影，三角指向前方。与园区 ENU 尚未标定。\n开启集合 20 的视口开关可查看雷达叠加，地面和顶板单独隐藏以减少遮挡。21 是位置标记。01 和 02 保留原作品及旧四足模型。三个场景共享原有静态物体，编辑请先另存。\n')
bpy.context.view_layer.update()
assert len([sc for sc in bpy.data.scenes if any(c.name.startswith('16 ') for c in sc.collection.children)])==2
bpy.context.window.scene=scene
print('active',bpy.context.scene.name,[(s.name,s.users,len(s.objects)) for s in bpy.data.scenes])
bpy.context.preferences.filepaths.save_version=0
bpy.ops.wm.save_as_mainfile(filepath=str(dest),compress=True,copy=False)
print('Saved copy',dest)
