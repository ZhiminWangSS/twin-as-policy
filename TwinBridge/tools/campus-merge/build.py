import bpy, math, sys, json, hashlib, collections, numpy as np
from pathlib import Path
from mathutils import Matrix as M,Vector as V
root=Path(sys.argv[sys.argv.index('--')+1])
labfile=Path(sys.argv[sys.argv.index('--')+2]).resolve()
sitefile=Path(bpy.data.filepath)
alignment=json.loads((root/'web/lab-v2/alignment.json').read_text())
manifest=json.loads((sitefile.parent/'campus_manifest.json').read_text())
wd=root/'work/campusmerge'
wd.mkdir(parents=True,exist_ok=True)
dest=wd/'campus.blend'
if dest.exists():raise FileExistsError(dest)
D=bpy.data
s=bpy.context.scene
s.name='清华信息港  |  科研楼 3F · 机器人实验室 V2'
assert s.unit_settings.scale_length==1 and len(s.objects)==56
sha=lambda f:hashlib.sha256(f.read_bytes()).hexdigest()
assert sha(sitefile)=='4ea0fe9135e35a9aa4ad62a40f8bee555d6d202458692f4c6ab07880ac5b5c5b'
assert sha(labfile)==alignment['source']['sha256']
meta={o.name:[len(o.data.vertices),len(o.data.polygons)] for o in s.objects if o.type=='MESH'}
u,v=manifest['frame']['origin_pixel_z18']
A=-math.atan(.04)
E=M.Translation(((630-u)*.5515,(v-457)*.5515,0)) @ M.Rotation(A,4,'Z')
# Hall eastern finish sits flush against the original lobby wall. Keep its exit centered on the 1.80 m opening.
x0,y0,L=94.925-10.805,20-(4.876+6.466)*.5,8.845
T=E @ M.Translation((x0,y0,L))
s['laboratory_placement']='模型对齐 · 三层原门洞中线与 V2 门厅相接，未现场测量。'
s['laboratory_scale']=1.0
s['absolute_registration_verified']=False
if 'manifest' in s:del s['manifest']
s['原场景资料']='原园区路径、航点和校验数据未更新，不能用于本室内布局。'
assert (E @ V((84,21.7,L))-V(manifest['navigation']['waypoints_m']['lab'])).length<.001
def group(key,parent=None):
    g=D.collections.new(key)
    (parent or s.collection).children.link(g)
    return g
def put(col,n,data=None):
    o=D.objects.new(n,data);col.objects.link(o);return o
def bind(o,parent):
    o.parent=parent;o.matrix_parent_inverse=M.Identity(4)
def child(col,n,pos=(0,0,0),parent=None):
    o=put(col,n);o.empty_display_size=.18
    if parent:bind(o,parent)
    o.location=pos;return o
def prefix(txt):return next(o for o in s.objects if o.name.startswith(txt))
def hide(o,frames):
    o.animation_data_clear()
    for k,h in frames:
        o.hide_render=o.hide_viewport=h
        o.keyframe_insert(data_path='hide_viewport',frame=k)
        o.keyframe_insert(data_path='hide_render',frame=k)
def hide_top(o):hide(o,[(1,True),(3,False)])
def hide_front(o):hide(o,[(1,True),(2,False)])
def pack_right(m):
    return [[float(n) for n in row] for row in m]
arch=group('07  科研楼  |  三楼剖切与衔接')
suite=group('08  机器人实验室 V2  |  科研楼三层')
walls=group('门厅接口与地坪',suite)
shots=group('09  视角  |  第 1 至 6 帧')
anchor=child(suite,'3F · 实验室原点  |  整体移动请选此项')
anchor.matrix_world=T;anchor.empty_display_type='PLAIN_AXES'
anchor['note']='按双开门中线与主走廊对接。V2 原轴向，1 单位 = 1 米。'
# Keep unmodified sub-mesh components of the source. No boolean cuts into arbitrary furnishings.
def islands(obj):
    me=obj.data
    pos=np.empty(len(me.vertices)*3,dtype=np.float32);me.vertices.foreach_get('co',pos)
    pos=pos.reshape(-1,3)
    m=np.array(E.inverted()@obj.matrix_world)
    site=np.einsum('ik,jk->ij',pos,m[:3,:3])+m[:3,3]
    uf=list(range(len(pos)))
    def up(i):
        while uf[i]!=i:
            uf[i]=uf[uf[i]];i=uf[i]
        return i
    for edge in me.edges:
        a,b=edge.vertices;uf[up(a)]=up(b)
    verts=collections.defaultdict(list);faces=collections.defaultdict(list)
    for i in range(len(pos)):verts[up(i)].append(i)
    for f in me.polygons:
        faces[up(f.vertices[0])].append((tuple(f.vertices),f.material_index,f.use_smooth))
    for id,ix in verts.items():
        p=site[ix];yield ix,faces[id],p.min(0),p.max(0),pos
def partition(obj,rule,extra):
    batches={k:([],[],[],[]) for k in ['keep',*extra]}
    me=obj.data;counts=collections.Counter()
    for ix,fs,lo,hi,pos in islands(obj):
        a,b,c=(lo+hi)*.5
        what=rule(a,b,c,lo,hi,me.materials[fs[0][1]].name) if fs else 'keep'
        counts[what]+=1
        if what=='skip':continue
        vs,polys,mats,smooth=batches[what]
        conv={j:i+len(vs) for i,j in enumerate(ix)}
        for ids,k,sm in fs:
            polys.append([conv[i] for i in ids]);mats.append(k);smooth.append(sm)
        if what=='row':
            shift=np.array(E.to_3x3()@V((0,.58,0)))
            vs.extend((pos[ix]+shift).tolist())
        else:vs.extend(pos[ix].tolist())
    print(obj.name,counts,flush=True)
    for key,(vs,polys,mats,smooth) in batches.items():
        if not vs:continue
        n=extra.get(key,obj.name)
        geom=D.meshes.new(n+' · original components')
        geom.from_pydata(vs,[],polys)
        for mat in me.materials:geom.materials.append(mat)
        geom.polygons.foreach_set('material_index',mats);geom.polygons.foreach_set('use_smooth',smooth)
        geom.update()
        if key=='keep':obj.data=geom
        else:
            o=put(arch,n,geom)
            if key=='top':hide_top(o)
            if key=='south':hide_front(o)
    if not me.users:D.meshes.remove(me)
building=prefix('科研楼 • north')
def shellpart(a,b,c,lo,hi,m):
    if lo[2]>=12.59:return 'top'
    if hi[2]>12.65:
        print('full-height pier',a,b,m,lo,hi,flush=True)
        return 'piers'
    return 'keep'
partition(building,shellpart,dict(top='科研楼 · 4 至 11 层与屋顶',piers='科研楼 · 通高壁柱'))
piers=prefix('科研楼 · 通高壁柱')
hide_top(piers)
l03=prefix('L03 •')
mat={m.name:m for m in l03.data.materials}
def changes(a,b,c,lo,hi,m):
    if m=='mortar':return 'skip'
    if abs(a-88)<.01 and abs(b-14)<.01:return 'south'
    if abs(a-96.3)<.01 and lo[2]>11.5:return 'top'
    if abs(a-86)<.01 and lo[2]>12.2 :return 'top'
    if 82.9<a<91.1 and 16.9<b<18.7 and hi[2]<11:return 'skip'
    if 89.2<a<90.8 and 22.95<b<24.35 and hi[2]<11:return 'row'
    if m in ('clear','skyglass') and abs(a-94.86)<.05:return 'skip'
    if m=='portal' and abs(a-95)<.02:return 'skip'
    return 'keep'
partition(l03,changes,dict(top='L03 · 走廊百叶顶与灯带',row='L03 · 北排工位避让门厅',south='L03 · 南隔墙'))
def block(col,n,lo,hi,material,parent=None):
    size=V(hi)-V(lo);origin=(V(hi)+V(lo))*.5
    assert min(size)>0,(n,lo,hi)
    vs=[(i*size.x/2,j*size.y/2,k*size.z/2) for k in (-1,1) for i,j in [(-1,-1),(1,-1),(1,1),(-1,1)]]
    mesh=D.meshes.new(n);mesh.from_pydata(vs,[],[(3,2,1,0),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)])
    mesh.materials.append(material);mesh.update()
    ob=put(col,n,mesh)
    if parent:bind(ob,parent);ob.location=origin
    else:ob.matrix_world=E@M.Translation(origin)
    return ob
for ix,fs,lo,hi,pos in islands(piers):
    assert len(ix)==8 and lo[2]<12.59
    hi[2]=12.59
    low=block(arch,'剖面 · 三层壁柱',lo,hi,piers.data.materials[fs[0][1]])
    hide(low,[(1,False),(3,True)])
# Inlay the carpet into the existing 25 mm floor finish instead of overlaying coplanar meshes.
cut=[(x0,x0+5.29,y0,y0+6.58),(x0+5.29,94.925,y0+3.71,y0+9.01)]
xset=sorted({81.4,94.925,*[i for r in cut for i in r[:2]]})
for x1,x2 in zip(xset,xset[1:]):
    ys=[14,32]
    for xlo,xhi,ylo,yhi in cut:
        if xlo<(x1+x2)/2<xhi:ys.extend([ylo,yhi])
    for a,b in zip(sorted(ys)[::2],sorted(ys)[1::2]):
        block(arch,'L03 · 地坪收口',(x1,a,8.82),(x2,b,L),mat['mortar'])
for a,b in [(14,y0+3.71),(y0+9.03,28)]:
    block(arch,'L03 · 原走廊玻璃',(94.846,a,8.82),(94.914,b,12.28),mat['clear'])
    block(arch,'L03 · 玻璃腰带',(94.805,a,9.82),(94.895,b,10.64),mat['skyglass'])
for a,b in [(2,19.1),(20.9,36)]:
    block(arch,'L03 · 原踢脚线',(94.925,a,8.82),(95.27,b,8.84),mat['portal'])
# Append native meshes, fonts, curves, parenting, packed images and material graphs.
with D.libraries.load(str(labfile),link=False) as (src,to):
    to.collections=[c for c in src.collections if c.split()[0] in {'04B',*[f'{i:02}' for i in range(1,20)]}]
cols={c.name.split()[0]:c for c in to.collections}
assert len(cols)==20,len(cols)
remove=[];roof=[];front=[]
for code,c in cols.items():
    suite.children.link(c)
    if code=='16':
        c.hide_render=True;c.hide_viewport=True;c.name='16  旧四足模型  |  保留 · 隐藏'
    if code=='19':
        c.name='19  原实验室机位 · 备用'
    for o in list(c.objects):
        if not o.parent:bind(o,anchor)
        if code not in ('04','03','04B','01','02'):continue
        a,b,z=o.location
        if code in ('03','04','04B'):
            o.animation_data_clear();o.hide_render=o.hide_viewport=False
        if code=='01' and o.name.startswith('楼板'):remove.append(o)
        if code=='02' and o.location.z<-.01:remove.append(o)
        if code=='03':front.append(o)
        if code=='04':
            if z>2.78:roof.append(o)
            else:front.append(o)
        if code=='04B':
            if z>2.78:roof.append(o)
            elif abs(a-10.745)<.005 or (a>10.5 and abs(b-7.705)<.01):
                # Original hall has a solid proxy exit with an unrelated perpendicular offset.
                # Build a through opening in the same end wall below.
                remove.append(o)
            elif abs(a-8.13)<.005 and z<0:remove.append(o)
for o in remove:D.objects.remove(o,do_unlink=True)
print('appended',len(cols),'removed',len(remove),'front',len(front),'roof',len(roof),flush=True)
# Keep envelope objects directly editable in the Outliner, sharing a single visibility action.
def shared_hide(obs,maker):
    first=obs[0];maker(first)
    for o in obs[1:]:
        o.animation_data_create().action=first.animation_data.action
        if hasattr(o.animation_data,'action_slot'):o.animation_data.action_slot=first.animation_data.action_slot
shared_hide(roof,hide_top)
shared_hide(front,hide_front)
# Structural underlay for the 5 mm carpet. Original slab below finished floor is supplied by the building.
block(walls,'实验室 · 地毯垫层',(0,0,-.025),(5.29,6.58,-.005),mat['mortar'],anchor)
carpet=next(m for m in D.materials if m.name.startswith('短绒方块地毯'))
block(walls,'门厅 · 地毯收边',(5.29,3.71,-.025),(10.805,9.01,0),carpet,anchor)
wall=next(m for m in D.materials if m.name.startswith('墙面 • 白乳胶漆'))
for left,right in [(3.71,4.771),(6.571,9.01)]:
    block(walls,'门厅 · 接入原走廊',(10.685,left,0),(10.805,right,2.866),wall,anchor)
for left,right in [(4.771,4.821),(6.521,6.571)]:
    block(walls,'门厅 · 门套',(10.659,left,0),(10.98,right,2.42),mat['steel'],anchor)
block(walls,'门厅 · 门楣',(10.685,4.771,2.42),(10.955,6.571,2.866),wall,anchor)
block(walls,'门厅 · 顶框',(10.659,4.771,2.38),(10.98,6.571,2.42),mat['steel'],anchor)
block(walls,'门厅 · 收边条',(10.805,4.771,-.025),(10.98,6.571,0),mat['silver'],anchor)
ramp=block(walls,'门厅 · 地坪过渡',(10.98,4.821,-.026),(11.23,6.521,0),mat['silver'],anchor)
for v in ramp.data.vertices:
    if v.co.x>0 and v.co.z>0:v.co.z-=.024
block(walls,'门厅 · 出口灯',(10.623,5.49,2.485),(10.683,5.852,2.612),mat['ink'],anchor)
block(walls,'门厅 · 出口灯带',(10.615,5.54,2.54),(10.625,5.802,2.579),mat['jade'],anchor)
# Insert the original campus Go2 at the existing scan estimate. Its native mesh faces -X in site coordinates.
nav=prefix('Unitree Go2')
nav.hide_render=nav.hide_viewport=True
path=prefix('Plaza →');path.hide_render=path.hide_viewport=True
pose=group('20  Go2 · 采集末帧示意  |  可隐藏',suite)
dog=nav.copy();pose.objects.link(dog);bind(dog,anchor)
dog.name='Go2 · R003 位置估计 · 非实时'
x,y,z,a=alignment['last_body_v2'];dog.location=(x,y,.009)
dog.rotation_euler.z=a-math.pi-A;dog.hide_render=dog.hide_viewport=False
dog['R003_body_in_lab_v2']=alignment['last_body_v2']
# Make room for the joined ceiling; preserve the original light for the rest of the suite.
prefix('Interior 03').location=E@V((87,26,11.58))
# Saved cameras switch the architectural section at the same time as the view.
def shot(frame,label,eye,tar,ortho=None,lens=22):
    name='%02d  %s'%(frame,label);cam=put(shots,name,D.cameras.new(name))
    cam.location=E@V(eye)
    cam.rotation_euler=((E@V(tar))-cam.location).to_track_quat('-Z','Y').to_euler()
    cam.data.clip_start=.025;cam.data.clip_end=1800
    if ortho:cam.data.type='ORTHO';cam.data.ortho_scale=ortho
    else:cam.data.lens=lens
    s.timeline_markers.new(name,frame=frame).camera=cam
    return cam
one=shot(1,'三楼剖面 · 实验室与门厅',(96.8,4.5,33.6),(90.44,18.98,9.46),18.3)
two=shot(2,'科研楼 · 三楼与中庭',(56,46,81),(89.8,15.4,8.7),53)
three=shot(3,'从走廊看进实验室',(96.69,19.97,10.34),(86.7,20,10.03),lens=21)
four=shot(4,'实验室 · 白板与双开门',(85.89,16.82,10.44),(87.79,20.44,9.68),lens=18)
five=shot(5,'科研楼 · 全楼外立面',(8,56,58),(94,6,18.5),139)
six=prefix('View • aerial')
six.data.ortho_scale=371
s.timeline_markers.new('06  清华信息港 · 园区全景',frame=6).camera=six
# The repository uses Blender 5.3's multiple scattering model. Recreate its sky using the 4.5 engine.
world=s.world.node_tree
old=next(n for n in world.nodes if n.type=='TEX_SKY')
target=old.outputs[0].links[0].to_socket
sky=world.nodes.new('ShaderNodeTexSky')
sky.sky_type='NISHITA'
sky.location=old.location
sky.sun_elevation=math.radians(41);sky.sun_rotation=math.radians(254);sky.sun_disc=False
sky.altitude=30;sky.air_density=1.08;sky.dust_density=1.24;sky.ozone_density=1.18
world.nodes.remove(old);world.links.new(sky.outputs[0],target)
s.frame_start=1;s.frame_end=6
s.render.fps=1
s.render.resolution_x=1600;s.render.resolution_y=1050;s.render.resolution_percentage=100
s.render.filepath='//清华信息港-三层-';s.render.image_settings.file_format='PNG'
s.render.engine='CYCLES';s.cycles.samples=28;s.cycles.use_denoising=True;s.cycles.max_bounces=6
s.cycles.sample_clamp_indirect=3
s.frame_set(3);s.frame_set(1);s.camera=one
bpy.context.view_layer.update()
bpy.ops.object.select_all(action='DESELECT')
bpy.context.view_layer.objects.active=anchor
for screen in D.screens:
    for area in screen.areas:
        if area.type=='VIEW_3D':
            sp=area.spaces.active
            sp.clip_start=.015;sp.clip_end=1800
            sp.overlay.show_overlays=False;sp.shading.type='SOLID';sp.shading.color_type='MATERIAL'
            sp.shading.show_cavity=True;sp.shading.cavity_type='WORLD';sp.shading.light='STUDIO';sp.shading.studio_light='paint.sl'
            sp.region_3d.view_perspective='CAMERA';sp.region_3d.view_camera_zoom=6
            sp.region_3d.view_location=E@V((90.44,18.98,9.46));sp.region_3d.view_distance=15
            sp.region_3d.view_rotation=one.rotation_euler.to_quaternion()
        if area.type=='OUTLINER':area.spaces.active.show_restrict_column_viewport=True
D.texts.new('00 请先读我 · 科研楼 3F').write("""清华信息港 · 科研楼 3F · 机器人实验室 V2
同一个场景，单位为米，园区保留原 ENU 坐标。按左右方向键逐帧切换镜头，小键盘 0 回到相机。
1 实验室与门厅剖切    2 三楼与中庭   3 走廊望向实验室
4 室内望向双开门      5 科研楼全貌   6 园区总览
帧 1 与 2 隐藏科研楼四层以上及室内顶板。第 1 帧额外打开南隔墙和两面剖切墙。第 3 帧起恢复完整建筑。
08 集合内可独立编辑 V2 的门、墙、家具和设备。20 集合里的 Go2 沿用 R003 末帧局部估计，仅作标记。
V2 双开门经门厅对接原有三楼走廊。室内相对楼层的位置由模型推定，未实地测定。室外原始路径、旧四足模型和广场的 Go2 已隐藏。
原始白板图像已打包，请仅限内部使用。旧航点和路线未根据新室内几何更新，不用于导航。
""")
D.texts.new('01 放置参数 · 仅供核对.json').write(json.dumps(dict(source_campus=sha(sitefile),source_lab=sha(labfile),
    site_from_floorplan=pack_right(E),model_enu_from_v2=pack_right(T),lab_origin_in_floorplan_m=[x0,y0,L],
    metric_scale=1,survey_verified=False,for_navigation=False),ensure_ascii=False,indent=2))
(wd/'original.json').write_text(json.dumps(meta))
print('scene',len(s.objects),'light',len(D.lights),'cameras',len(D.cameras),'images',[(i.name,bool(i.packed_file)) for i in D.images],flush=True)
bpy.context.preferences.filepaths.save_version=0
bpy.context.preferences.filepaths.file_preview_type='NONE'
bpy.ops.wm.save_as_mainfile(filepath=str(dest),compress=True)
