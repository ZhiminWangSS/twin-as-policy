"""Calibration of daylight, luminaires and shading only. No displacement."""
from math import radians, sin, cos
import bpy
from mathutils import Vector
from site_plan import enu


def materials(palette):
    palette.update(grass='889976',city='b9c4c3',lot='cdd0c6',trim='fbf6e9',gate='ce8b45',steel='495d63',stripe='faf3ca')
    mats={}
    for k,v in palette.items():
        m=bpy.data.materials.new(k)
        m.diffuse_color=[(int(v[j:j+2],16)/255)**2.2 for j in (0,2,4)]+[1]
        m.roughness=.92
        m.use_nodes=True
        bs=m.node_tree.nodes.get('Principled BSDF')
        bs.inputs['Base Color'].default_value=m.diffuse_color
        bs.inputs['Roughness'].default_value=.92
        rough=.24 if k in ['chrome','glass','glassblue','mirror','pane','tint','glint','screen'] else .42 if k in ['granite','stone','gold','aluminium','steel','ivory'] else .79
        bs.inputs['Roughness'].default_value=rough
        if k in ['chrome','aluminium','steel','gold','mirror','pane','glint','glassblue','tint']:
            bs.inputs['Metallic'].default_value=.56
        if k=='glass':
            bs.inputs['Alpha'].default_value=.115
            m.surface_render_method='DITHERED'
            m.diffuse_color[3]=.115
        if k=='bronze':bs.inputs['Metallic'].default_value=.72
        if k=='light':
            bs.inputs['Emission Color'].default_value=m.diffuse_color
            bs.inputs['Emission Strength'].default_value=3
        mats[k]=m
    return mats


def interior(scene):
    lights=bpy.data.collections.new('Lighting');scene.collection.children.link(lights)
    def soft(x,y,z,p,size):
        l=bpy.data.lights.new('Diffuser','AREA')
        l.energy=p
        l.shape='DISK'
        l.size=size
        l.color=(.87,.94,1) if y>10 else (1,.91,.78)
        obj=bpy.data.objects.new('Diffuser',l);lights.objects.link(obj);obj.location=enu(x,y,z)
        obj.visible_glossy=False
    for z in [.42,4.92,9.42]:
        soft(19.3,0,z+3.09,105,3.1)
        for y in [-4,-10,-14.6]:soft(14,y,z+3.32,150,3.7)
        soft(15,0,z+2.66,80,2.5)
    soft(18.2,3,2.71,47,1.75)
    for x in (3,8):
        for y in (-5,-12):soft(x,y,12.61,164,5.3)
    soft(7,-6.3,4.25,98,2.3)
    for x in [2.5,6.4,10.7]:
        for y in [16.6,20.29,22.76]:soft(x,y,11.94,80,3.1)
    for x,y in [(11.3,24),(11.8,27),(11.8,30),(5,24.8),(4,28.6),(13,22.36)]:soft(x,y,11.96,66,1.94)
    for i in range(12):soft(15.5,2.75+3.2*i,11.93,36,1.62)
    soft(2.65,-6.1,3.98,84,2.1)
    soft(9.1,-3.1,4.1,72,2.3)


def exposure(key):
    return {'workbench':-.64,'office':.04,'gallery':.23,'lab':-.21,
            'corridor':-.45,'lift':-1.58,'lobby':-1.39,'stair':-.32,
            'go2_pov':.61,'garden':.24,'motto':-.22,'entrance':-.22,
            'approach':-.44,'rotary':-.16,'eco':-.28}.get(key,0)


def setup(scene,mats):
    scene.render.engine='CYCLES'
    c=scene.cycles
    c.device='CPU'
    prefs=bpy.context.preferences.addons['cycles'].preferences
    for backend in ('OPTIX','CUDA'):
        try:
            prefs.compute_device_type=backend
            prefs.refresh_devices()
        except (TypeError,RuntimeError):
            continue
        if any(d.type==backend for d in prefs.devices):
            for d in prefs.devices:d.use=d.type==backend
            c.device='GPU'
            break
    c.samples=12
    c.max_bounces=3
    c.diffuse_bounces=2
    c.glossy_bounces=3
    c.transparent_max_bounces=20
    c.use_denoising=True
    c.denoiser='OPENIMAGEDENOISE'
    c.sample_clamp_indirect=5
    scene.render.use_persistent_data=True
    scene.view_settings.view_transform='AgX'
    scene.view_settings.look='AgX - Medium High Contrast'
    scene.render.image_settings.file_format='PNG'
    scene.render.image_settings.color_mode='RGB'
    scene.render.resolution_x=960
    scene.render.resolution_y=600
    scene.render.resolution_percentage=100
    world=bpy.data.worlds.new('Pearl River delta • daylight')
    scene.world=world
    world.use_nodes=True
    tree=world.node_tree
    sky=tree.nodes.new('ShaderNodeTexSky')
    sky.location=(-510,300)
    sky.sky_type='MULTIPLE_SCATTERING'
    # Sun disk disabled so the directional source contributes only once.
    alt,az=radians(47),radians(36)
    sky.sun_elevation=alt
    sky.sun_rotation=az
    sky.sun_disc=False
    sky.aerosol_density=3.5
    bg=tree.nodes.get('Background')
    haze=tree.nodes.new('ShaderNodeMixRGB')
    haze.location=(-280,330)
    haze.inputs[0].default_value=.65
    haze.inputs[2].default_value=(4.75,4.42,4.21,1)
    tree.links.new(sky.outputs[0],haze.inputs[1])
    tree.links.new(haze.outputs[0],bg.inputs[0])
    bg.inputs[1].default_value=.22
    sun=bpy.data.lights.new('Winter sun','SUN')
    sun.energy=2.3
    sun.angle=radians(1.3)
    sun.color=(1,.92,.81)
    obj=bpy.data.objects.new(sun.name,sun)
    scene.collection.objects.link(obj)
    obj.rotation_euler=Vector((sin(az)*cos(alt),cos(az)*cos(alt),-sin(alt))).to_track_quat('-Z','Y').to_euler()
    interior(scene)
    for k,color in {'pane':(.114,.157,.174),'mirror':(.047,.064,.071),
                    'glint':(.16,.22,.25),'tint':(.02,.046,.054),
                    'glass':(.27,.50,.53),'clad':(.144,.142,.147),
                    'joint':(.064,.059,.055)}.items():
        bs=mats[k].node_tree.nodes.get('Principled BSDF')
        bs.inputs['Base Color'].default_value=(*color,1)
        if k in ('pane','mirror','glint','tint'):
            bs.inputs['Roughness'].default_value=.108
            bs.inputs['Metallic'].default_value=.71
            bs.inputs['Coat Weight'].default_value=.54
            bs.inputs['Coat Roughness'].default_value=.07
    glass=mats['glass'].node_tree.nodes.get('Principled BSDF')
    glass.inputs['Alpha'].default_value=.29
    glass.inputs['Roughness'].default_value=.072
    glass.inputs['Metallic'].default_value=.35
    mats['bronze'].node_tree.nodes.get('Principled BSDF').inputs['Roughness'].default_value=.26
    mats['light'].node_tree.nodes.get('Principled BSDF').inputs['Emission Strength'].default_value=8
    mats['light'].node_tree.nodes.get('Principled BSDF').inputs['Emission Color'].default_value=(.91,.96,1,1)


    # The deep light well is enclosed by the frozen west infill screen.
    # Model sky scattered by its opal roof with a diffuse radiance term.
    def finish(obj,key,name):
        slot=bpy.data.objects[obj].material_slots[key]
        m=slot.material.copy()
        m.name=name
        slot.material=m
        return m.node_tree.nodes.get('Principled BSDF').inputs
    roof=finish('Atrium • Skylight','glass','Opal roof')
    roof['Emission Color'].default_value=(.36,.86,1,1)
    roof['Emission Strength'].default_value=1.72
    roof['Roughness'].default_value=.33
    roof['Metallic'].default_value=0
    roof['Alpha'].default_value=.84
    for name in ('L03 • Corridor shell','L01 • Door motif'):
        led=finish(name,'light','Downlights '+name[:3])
        led['Emission Strength'].default_value=32
    # Reflective backing on the unoccupied podium. Preserve its opaque shell.
    sky=mats['sky'].node_tree.nodes.get('Principled BSDF').inputs
    sky['Metallic'].default_value=.64
    sky['Roughness'].default_value=.18
    sky['Coat Weight'].default_value=.45
    sky['Coat Roughness'].default_value=.1


def cycles_finishes(scene,mats):
    """Extend the portable Principled graphs with ray-dependent Cycles shading."""
    tree=mats['glass'].node_tree
    bs=tree.nodes.get('Principled BSDF')
    bs.inputs['Alpha'].default_value=1
    bs.inputs['Metallic'].default_value=1
    bs.inputs['Base Color'].default_value=(.75,.91,.96,1)
    bs.inputs['Roughness'].default_value=.047
    bs.location=(-260,50)
    def add(kind,x,y):
        node=tree.nodes.new('ShaderNode'+kind)
        node.location=(x,y)
        return node
    f=add('Fresnel',-480,420)
    f.inputs['IOR'].default_value=2.04
    # No total internal reflection on exit. A straight transparent ray has
    # never refracted into the volume, so only the coated front reflects.
    geo=add('NewGeometry',-950,770)
    front=add('Math',-700,775)
    front.operation='SUBTRACT'
    front.inputs[0].default_value=1
    tree.links.new(geo.outputs['Backfacing'],front.inputs[1])
    factor=add('Math',-225,570)
    factor.operation='MULTIPLY'
    tree.links.new(front.outputs[0],factor.inputs[0])
    tree.links.new(f.outputs[0],factor.inputs[1])
    # Treat each boundary as a thin coated sheet, avoiding refraction through
    # the thick structural prisms and preserving direct light through the roof.
    transparent=add('BsdfTransparent',-270,265)
    transparent.inputs[0].default_value=(.76,.917,.933,1)
    mix=add('MixShader',65,360)
    for i,n in enumerate([factor,transparent,bs]):tree.links.new(n.outputs[0],mix.inputs[i])
    tree.links.new(mix.outputs[0],tree.nodes.get('Material Output').inputs[0])
    # Lower transmission on the west curtain wall to cut veiling glare
    # from the light wall behind the exhibition portal.
    west=mats['glass'].copy()
    west.name='West solar glass'
    west.node_tree.nodes.get('Transparent BSDF').inputs[0].default_value=(.54,.65,.67,1)
    bpy.data.objects['Atrium • Glazing'].material_slots['glass'].material=west
    # Shade foliage with interpolated normals without changing a face,
    # triangle, smoothing flag, or exported vertex.
    import numpy as np
    for obj in scene.objects:
        if obj.type=='MESH' and any(m.name.startswith(('crown /','shrub /')) for m in obj.data.materials):
            mesh=obj.data
            normals=np.empty(3*len(mesh.vertices),dtype='f')
            mesh.vertices.foreach_get('normal',normals)
            mesh.attributes.new('Leaf normals','FLOAT_VECTOR','POINT').data.foreach_set('vector',normals)
    for m in bpy.data.materials:
        if ' / ' not in m.name:continue
        key=m.name.split(' / ')[0]
        tree=m.node_tree
        bs=tree.nodes.get('Principled BSDF')
        if key in ('crown','shrub'):
            bs.inputs['Specular IOR Level'].default_value=.22
            bs.inputs['Sheen Weight'].default_value=.045
            attr=add('Attribute',-670,-450)
            attr.attribute_name='Leaf normals'
            blend=add('VectorMath',-210,-300)
            blend.operation='ADD'
            tree.links.new(attr.outputs['Vector'],blend.inputs[0])
            tree.links.new(bs.inputs['Normal'].links[0].from_socket,blend.inputs[1])
            norm=add('VectorMath',30,-305)
            norm.operation='NORMALIZE'
            tree.links.new(blend.outputs[0],norm.inputs[0])
            tree.links.new(norm.outputs[0],bs.inputs['Normal'])
        if key in ('stone','porcelain','walk','plaza','sand','step','granite','road','wood','rock','lawn'):
            coord=add('TexCoord',-1260,-445)
            noise=add('TexNoise',-1000,-460)
            noise.inputs['Scale'].default_value=2.65
            noise.inputs['Detail'].default_value=5
            tree.links.new(coord.outputs['Object'],noise.inputs[0])
            scale=add('MapRange',-675,-470)
            rough=bs.inputs['Roughness'].default_value
            scale.inputs['To Min'].default_value=rough*.56
            scale.inputs['To Max'].default_value=min(1,rough*1.44)
            tree.links.new(noise.outputs[0],scale.inputs[0])
            tree.links.new(scale.outputs[0],bs.inputs['Roughness'])
