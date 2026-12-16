"""Cycles comparison plates. All views saved as native Blender cameras."""
import bpy,os
from math import *
from mathutils import Vector
from scene_views import views
from surface_views import surfaces
from site_plan import enu
from scene_shading import exposure
def prepare(d):
    scene=d['scene']
    import scene_shading, scene_gltf_maps
    scene_shading.setup(scene, d['mats'])
    scene_gltf_maps.install(scene)
    cams=bpy.data.collections.new('Walkthrough');scene.collection.children.link(cams)
    for name,(t,yaw,pitch,hf,vf,(x,y,z),az) in {**views,**surfaces}.items():
        a=radians(az);p=radians(pitch)
        data=bpy.data.cameras.new(name);cam=bpy.data.objects.new(name,data)
        cams.objects.link(cam);cam.location=enu(x,y,z)
        target=enu(x+cos(a),y+sin(a),z+tan(p))
        cam.rotation_euler=(Vector(target)-cam.location).to_track_quat('-Z','Y').to_euler()
        data.angle=radians(hf);data.clip_start=.04;data.clip_end=1300
        cam['timestamp_s']=t;cam['yaw_deg']=yaw;cam['pitch_deg']=pitch
    scene.camera=bpy.data.objects['entrance']
    bpy.context.view_layer.update()
def render(d):
    scene=d['scene']
    names=os.environ.get('PLATES',','.join(['stair','gallery','entrance','eco','corridor','lobby',*[n for n in views if n not in ('stair','gallery','entrance','eco','corridor','lobby')],*surfaces,'aerial','ortho_amap'])).split(',')
    for name in names:
        if not name:continue
        scene.camera=bpy.data.objects[name]
        w,h={'aerial':(1512,1098),'ortho_amap':(1280,1280)}.get(name,(960,600))
        scene.render.resolution_x,scene.render.resolution_y=w,h
        scene.render.resolution_percentage=int(os.environ.get('SCALE',100))
        key=name.removeprefix('detail_')
        scene.cycles.samples=int(os.environ.get('SPP',(10 if key in ('office','lab','workbench','lobby','corridor','lift','gallery','stair') else 8) if key in views else 5))
        scene.view_settings.exposure=exposure(key)
        scene.render.filepath=str(d['ROOT']/os.environ.get('OUT','')/('render_'+name+'.png'))
        bpy.ops.render.render(write_still=True)
