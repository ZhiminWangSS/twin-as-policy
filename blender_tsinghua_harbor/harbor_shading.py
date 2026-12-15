"""Cycles shading for the calibrated campus. All texture coordinates are in metres."""
import math
import bpy

def daylight(model, enu):
    scene = model.scene
    c = scene.cycles
    c.samples = 40
    c.adaptive_min_samples = 8
    c.adaptive_threshold = .032
    c.use_adaptive_sampling = c.use_denoising = True
    c.denoiser = 'OPENIMAGEDENOISE'
    c.denoising_input_passes = 'RGB_ALBEDO_NORMAL'
    c.denoising_prefilter = 'ACCURATE'
    c.denoising_quality = 'HIGH'
    c.max_bounces, c.diffuse_bounces, c.glossy_bounces = 10, 4, 4
    c.transparent_max_bounces, c.transmission_bounces = 16, 8
    c.sample_clamp_indirect = 8
    scene.view_settings.view_transform = 'AgX'
    scene.view_settings.look = 'AgX - Medium High Contrast'
    scene.view_settings.exposure = -.65
    world = scene.world = bpy.data.worlds.new('Shenzhen • coastal daylight')
    if world.node_tree is None:
        world.use_nodes = True
    nodes, links = world.node_tree.nodes, world.node_tree.links
    bg = next(n for n in nodes if n.type=='BACKGROUND')
    sky = nodes.new('ShaderNodeTexSky')
    sky.location = (-530,300)
    sky.sky_type = 'MULTIPLE_SCATTERING'
    # Cycles sky azimuth is measured from +Y towards +X.
    elev, az = math.radians(41), math.radians(254)
    sky.sun_elevation, sky.sun_rotation = elev, az
    sky.air_density, sky.aerosol_density, sky.ozone_density = 1.08, 1.24, 1.18
    sky.altitude = 30
    sky.sun_disc = False  # sole direct source below, same vector, finite angular diameter
    # Increase sky saturation above the humid horizon on visible sky rays.
    ray = nodes.new('ShaderNodeLightPath')
    ray.location=(-1020,-220)
    coord = nodes.new('ShaderNodeTexCoord')
    coord.location=(-1240,200)
    split = nodes.new('ShaderNodeSeparateXYZ')
    split.location=(-1030,200)
    links.new(coord.outputs['Generated'],split.inputs[0])
    altitude = nodes.new('ShaderNodeMapRange')
    altitude.location=(-815,200)
    altitude.inputs['From Max'].default_value=.44
    links.new(split.outputs[2],altitude.inputs[0])
    gradient = nodes.new('ShaderNodeMath')
    gradient.operation='MULTIPLY'
    gradient.location=(-570,-275)
    links.new(altitude.outputs[0],gradient.inputs[0])
    links.new(ray.outputs['Is Camera Ray'],gradient.inputs[1])
    tint = nodes.new('ShaderNodeMixRGB')
    tint.location=(-320,310)
    tint.blend_type='MULTIPLY'
    links.new(gradient.outputs[0],tint.inputs[0])
    links.new(sky.outputs[0],tint.inputs[1])
    tint.inputs[2].default_value=(.49,.78,1.,1.)
    links.new(tint.outputs[0],bg.inputs['Color'])
    bg.inputs['Strength'].default_value = .24
    lamp = bpy.data.lights.new('Sun • 41°','SUN')
    lamp.energy, lamp.angle = 7.8, math.radians(.85)
    lamp.color = (1,.905,.786)
    sun = model.link('06  Cameras and sun','Southwest daylight',lamp,False)
    sun.location = (100*math.cos(elev)*math.sin(az),100*math.cos(elev)*math.cos(az),100*math.sin(elev))
    sun.rotation_euler = (-sun.location).to_track_quat('-Z','Y').to_euler()
    # Diffuse fill under the space frame and warm recessed sources inside the lobby.
    for i,(x,y,z,power,size,warm) in enumerate([
        (84,-6,12.18,980,10,False),(93,-4,12,690,6,False),
        (79,-7,6.9,500,4,True),(79,-1,5.6,470,3,True),
        (79,-13.6,4.2,490,2.5,True),(89,-9,8.1,570,4,True)]):
        light=bpy.data.lights.new('Lobby downlight' if warm else 'Atrium bounce','AREA')
        light.energy,light.shape,light.size=power,'DISK',size
        light.color=(1,.61,.32) if warm else (.88,.94,1)
        source=model.link('Lighting','Interior %02d'%i,light,False)
        source.location=enu((x,y,z))


    def panel(x,y,z,watts,w,d,target=None):
        lamp=bpy.data.lights.new('Recessed interior','AREA')
        lamp.energy,lamp.shape,lamp.size,lamp.size_y=watts,'RECTANGLE',w,d
        lamp.color=(1,.944,.865)
        lamp.specular_factor=.16
        ob=model.link('Lighting','Ceiling pool',lamp,False)
        ob.location=enu((x,y,z))
        if target:
            from mathutils import Vector
            ob.rotation_euler=(Vector(enu(target))-ob.location).to_track_quat('-Z','Y').to_euler()
    for x in (84.3,88.4,92.9):
        for y in (16.3,20.2,24.2,28.9):
            panel(x,y,11.90,114,3.1,1.6)
    panel(92.56,23.5,11.89,38,1.2,.35,(91.88,23.5,10.9))
    for y in [2.8,4.4,6]+[8.48+1.6*i for i in range(17)]:
        panel(96.3,y,11.64,23,1.28,.38)
    panel(96.3,35.7,10.54,120,1.9,1.4,(96.3,28,10))
    for z in (.42,8.82):
        for y in (-3,-.32):
            panel(98.17,y,z+3.03,76,2,1.26)
        panel(101.23,0,z+2.55,38,1.47,1.48)
        for y in (-12,-6,0):panel(92.64,y,z+3.27,88,2.4,3.6)
    panel(89,-4,4.0,160,3,3,(93.9,-5,2.5))


class Finish:
    """Small node helpers. Scalar sockets are linear values, colours are scene-linear."""
    def __init__(self, mat, p, origin, angle):
        self.nodes, self.links = mat.node_tree.nodes, mat.node_tree.links
        self.p = p
        self.base = tuple(mat.diffuse_color)
        self.out = next(n for n in self.nodes if n.type=='OUTPUT_MATERIAL')
        self.shader = p.outputs[0]
        self.geo = self.node('NewGeometry')
        # Invert the drawing transform only in the shader, never on the mesh.
        m = self.node('Mapping')
        m.vector_type = 'TEXTURE'
        self.set(m, 'Location', origin)
        self.set(m, 'Rotation', (0,0,angle))
        self.set(m, 'Vector', self.geo.outputs['Position'])
        self.xyz = m.outputs[0]

    def set(self,n,key,x):
        if isinstance(x,bpy.types.NodeSocket):
            self.links.new(x,n.inputs[key])
        else:
            n.inputs[key].default_value=x

    def node(self,kind,*args,**opts):
        n=self.nodes.new('ShaderNode'+kind)
        for k,v in opts.items():setattr(n,k,v)
        for i,value in enumerate(args):self.set(n,i,value)
        return n

    def math(self,op,*args):
        return self.node('Math',*args,operation=op).outputs[0]

    def adjust(self,v,scale,offset):
        return self.math('MULTIPLY_ADD',v,scale,offset)

    def mix(self,f,a,b,mode='MIX'):
        return self.node('MixRGB',f,a,b,blend_type=mode).outputs[0]

    def noise(self,freq,detail=2,coord=None):
        n=self.node('TexNoise',self.xyz if coord is None else coord)
        self.set(n,'Scale',freq)
        self.set(n,'Detail',detail)
        return n.outputs[0]

    def ramp(self,v,lo,hi,a=0.,b=1.):
        n=self.node('MapRange',v,lo,hi,a,b)
        n.clamp=True
        return n.outputs[0]

    def tint(self,color,value):
        return self.mix(1.,color,value,'MULTIPLY')

    def bump(self,height,distance,strength=.5):
        n=self.node('Bump')
        for key,v in [('Height',height),('Distance',distance),('Strength',strength)]:
            self.set(n,key,v)
        if self.p.inputs['Normal'].is_linked:
            self.set(n,'Normal',self.p.inputs['Normal'].links[0].from_socket)
        self.set(self.p,'Normal',n.outputs[0])

    def wear(self,color,distance):
        n=self.node('AmbientOcclusion')
        n.samples=3
        self.set(n,'Distance',distance)
        return self.tint(color,self.adjust(n.outputs['AO'],.54,.46))

    def pattern(self,width,height,offset,stagger,joint):
        # Align each mortar centre with its existing narrow physical inlay.
        coord=self.node('VectorMath',self.xyz,offset,operation='SUBTRACT').outputs[0]
        n=self.node('TexBrick',coord)
        n.offset=stagger
        n.offset_frequency=2
        for key,value in [('Color1',(.74,)*3+(1,)),('Color2',(1.22,)*3+(1,)),
                          ('Mortar',(.35,)*3+(1,)),('Scale',1.),('Mortar Size',joint),
                          ('Mortar Smooth',.86),('Brick Width',width),('Row Height',height)]:
            self.set(n,key,value)
        return n.outputs['Color'],n.outputs['Fac']

    def herringbone(self):
        # (cell X - cell Y) mod 4 gives two horizontal then two vertical
        # half-bricks. Hash their common anchor for a consistent fired colour.
        grid=self.node('Mapping',self.xyz)
        self.set(grid,'Rotation',(0,0,math.pi/4))
        self.set(grid,'Scale',(9,9,9))
        x,y,_=self.node('SeparateXYZ',grid.outputs[0]).outputs
        op=self.math
        i,j=op('FLOOR',x),op('FLOOR',y)
        phase=op('FLOORED_MODULO',op('SUBTRACT',i,j),4)
        left,down=op('COMPARE',phase,1,.1),op('COMPARE',phase,2,.1)
        anchor=self.node('CombineXYZ',op('SUBTRACT',i,left),op('SUBTRACT',j,down),0)
        rnd=self.node('TexWhiteNoise',anchor.outputs[0]).outputs[0]
        def edge(axis,second,wide):
            t=op('ADD',op('FRACT',axis),second)
            return op('MINIMUM',t,op('SUBTRACT',self.adjust(wide,1,1),t))
        d=op('MINIMUM',edge(x,left,op('LESS_THAN',phase,2)),edge(y,down,op('GREATER_THAN',phase,1)))
        seam=self.ramp(d,.008,.034,1,0)
        fired=self.mix(self.ramp(rnd,.04,.72),(.42,.29,.16,1),(.24,.096,.056,1))
        stone=self.mix(self.ramp(rnd,.72,.8),fired,(.22,.21,.20,1))
        return self.mix(seam,stone,(.075,.068,.056,1)),seam

    def shadow_filter(self,amount):
        ray=self.node('LightPath').outputs['Is Shadow Ray']
        self.shader=self.node('MixShader',self.math('MULTIPLY',amount,ray),
                              self.shader,self.node('BsdfTransparent').outputs[0]).outputs[0]

    def stone(self,name):
        # Running bond on the trails. Main plaza and terrace have separate origins.
        grids={'pavers':(1.15,1.15,(54,-26,0),0,.011),
               'walk':(1.25,1.25,(18,-3.5,0),0,.011),
               'terrace':(.9,.9,(70,self.terrace_y,0),0,.009),
               'marble':(1.2,1.2,(76,-17,0),0,.003)}
        color=self.base
        if name in ('brick','clay'):
            color,seam=self.herringbone()
            if name=='clay':color=self.tint(color,(1.1,.9,.83,1))
            self.bump(self.adjust(seam,-1,1),.003,.67)
        elif name in grids:
            stone,seam=self.pattern(*grids[name])
            color=self.tint(color,stone)
            self.bump(self.adjust(seam,-1,1),.0035,.75)
        fleck=self.noise(145,1)
        cloud=self.noise(1.6,5)
        grain=self.noise(21,2)
        color=self.tint(color,self.ramp(cloud,.28,.72,.84,1.15))
        color=self.tint(color,self.ramp(grain,.31,.69,.84,1.13))
        color=self.tint(color,self.ramp(fleck,.28,.72,.54,1.42))
        if name=='riser':
            z=self.node('SeparateXYZ',self.xyz).outputs[2]
            foot=self.math('FLOORED_MODULO',z,.14)
            staining=self.ramp(foot,0,.067,.55,1)
            nz=self.node('SeparateXYZ',self.geo.outputs['True Normal']).outputs[2]
            color=self.tint(color,self.math('MAXIMUM',staining,nz))
        if name=='stepStone':
            color=self.tint(color,self.adjust(self.geo.outputs['Random Per Island'],.44,.78))
            z=self.node('SeparateXYZ',self.xyz).outputs[2]
            color=self.tint(color,self.ramp(z,.026,.053,.54,1))
            # Only the coincident top skins can self-shadow at path bends.
            near=self.math('LESS_THAN',self.node('LightPath').outputs['Ray Length'],.001)
            self.shader=self.node('MixShader',near,self.shader,self.node('BsdfTransparent').outputs[0]).outputs[0]
        if name=='walk':
            # AO also traces the masked grid. Use the modeled
            # curb distance for weathering along this overlapping strip.
            y=self.node('SeparateXYZ',self.xyz).outputs[1]
            edge=self.ramp(self.math('ABSOLUTE',y),3.09,3.4,1,.62)
            color=self.tint(color,edge)
        elif name!='stepStone':
            color=self.wear(color,.36)
        self.set(self.p,'Base Color',color)
        polished=name in ('granite','marble','portal')
        self.set(self.p,'Roughness',self.ramp(cloud,.3,.68,.16 if polished else .32,.41 if polished else .72))
        self.bump(fleck,.00055 if polished else .0016,.42)
        self.bump(grain,.0008 if polished else .0021,.38)
        if polished:
            self.set(self.p,'Coat Weight',.22)
            self.set(self.p,'Coat Roughness',.14)
            self.bump(self.noise(.73),.003,.35)

    def road(self,name):
        x,y,_=self.node('SeparateXYZ',self.xyz).outputs
        grit=self.noise(94,2)
        patches=self.noise(.38,5)
        c=self.tint(self.base,self.ramp(patches,.3,.7,.58,1.35))
        c=self.tint(c,self.ramp(self.noise(7,3),.32,.68,.75,1.2))
        c=self.tint(c,self.ramp(grit,.32,.71,.5,1.6))
        rough=self.ramp(patches,.3,.7,.61,.93)
        if name=='asphalt':
            # Paired tracks on each half of the north drive and on the rotary.
            def pair(axis,centre):
                d=self.math('ABSOLUTE',self.adjust(axis,1,-centre))
                return self.ramp(self.math('ABSOLUTE',self.adjust(d,1,-.84)),.07,.42,1,0)
            radius=self.node('VectorMath',self.xyz,operation='LENGTH').outputs['Value']
            ring=pair(radius,18.95)
            straight=self.math('MULTIPLY',pair(self.math('ABSOLUTE',x),2.32),
                               self.math('MULTIPLY',self.ramp(y,21,25),self.ramp(y,85,79)))
            lanes=self.math('MAXIMUM',ring,straight)
            c=self.tint(c,self.adjust(lanes,-.23,1))
            rough=self.math('ADD',rough,self.adjust(lanes,-.15,0))
        self.set(self.p,'Base Color',self.wear(c,.22))
        self.set(self.p,'Roughness',rough)
        self.bump(grit,.004,.64)

    def garden(self,name):
        leaf=name.startswith('leaf')
        patch=self.noise(2.8 if leaf else .096,4)
        cell=self.node('TexVoronoi',self.xyz)
        self.set(cell,'Scale',15 if leaf else 1.7)
        v=cell.outputs['Distance']
        c=self.mix(self.ramp(patch,.29,.7),self.tint(self.base,(.49,.59,.54,1)),
                   self.tint(self.base,(1.51,1.32,.95,1)))
        c=self.tint(c,self.ramp(v,.1,.87,1.2 if leaf else 1.12,.68 if leaf else .86))
        grain=self.noise(30 if leaf else 100,1)
        c=self.tint(c,self.ramp(grain,.3,.7,.41,1.53))
        self.bump(grain,.012,.76)
        if leaf:
            # Perforated clusters let daylight through the existing canopy hulls.
            mask=self.math('ADD',self.noise(6,2),self.adjust(grain,.63,0))
            facing=self.node('LayerWeight').outputs['Facing']
            mask=self.math('ADD',mask,self.adjust(facing,-.28,.06))
            opacity=self.ramp(mask,.72,.81)
            warmth=self.geo.outputs['Random Per Island']
            c=self.tint(c,self.mix(warmth,(.86,.93,1,1),(1.21,1.07,.78,1)))
            self.set(self.p,'Alpha',opacity)
            self.set(self.p,'Sheen Weight',.14)
            back=self.node('BsdfTranslucent',self.tint(c,(1.45,1.08,.52,1)))
            self.shader=self.node('MixShader',self.adjust(opacity,.24,0),self.shader,back.outputs[0]).outputs[0]
        else:
            self.bump(self.noise(9,3),.026,.55)
            if name!='soil':
                blades=self.node('VectorMath',self.xyz,(1,.18,1),operation='MULTIPLY').outputs[0]
                blade=self.noise(155,1,blades)
                straw=self.ramp(self.math('ADD',self.noise(1.05,4),self.adjust(blade,.6,0)),.87,1.19,0,.68)
                c=self.mix(straw,c,(.36,.235,.078,1))
                c=self.tint(c,self.ramp(blade,.31,.66,.52,1.35))
                self.bump(blade,.006,.84)
                if name=='bed':
                    self.shadow_filter(.78)
            c=self.wear(c,.33)
        self.set(self.p,'Base Color',c)

    def glazing(self,name):
        rnd=self.geo.outputs['Random Per Island']
        if name=='reflect':
            _,y,z=self.node('SeparateXYZ',self.xyz).outputs
            u=self.math('FLOOR',self.adjust(y,1/1.375,-7.5/1.375))
            v=self.math('FLOOR',self.adjust(z,6/7.94,-.42*6/7.94))
            cell=self.node('CombineXYZ',u,v,0)
            rnd=self.node('TexWhiteNoise',cell.outputs[0]).outputs[0]
            self.bump(self.noise(.74,1),self.adjust(rnd,.024,.002),.48)
        self.set(self.p,'IOR',1.51)
        self.set(self.p,'Base Color',self.tint(self.base,self.adjust(rnd,.44,.74) if name=='reflect' else self.adjust(rnd,.085,.94)))
        self.set(self.p,'Roughness',self.adjust(rnd,.016,.015 if name in ('reflect','clear') else .068))
        self.bump(self.noise(.52,1),.012,.58)
        if name=='clear':
            # Reduce the lobby hot spots and diffusion through the interior railings.
            x,y,z=self.node('SeparateXYZ',self.xyz).outputs
            front=self.math('MULTIPLY',self.ramp(x,76.25,76.03),self.ramp(z,7.3,6.2))
            self.set(self.p,'Base Color',self.mix(front,self.base,(.49,.61,.64,1)))
            self.set(self.p,'Roughness',self.adjust(rnd,.018,.03))
            # Neutral shadow transmission through the solid modeled panes, without caustics.
            light=self.node('LightPath')
            trans=self.node('BsdfTransparent',(.83,.91,.91,1))
            self.shader=self.node('MixShader',light.outputs['Is Shadow Ray'],self.shader,trans.outputs[0]).outputs[0]
        else:
            self.set(self.p,'Coat Weight',.48)
            self.set(self.p,'Coat Roughness',.063)

    def interior(self,name):
        stone=name in ('marble','greyMarble','stairRock','portalStone','polishedTile','veinStone','darkInlay')
        wall=name in ('veinStone','walnut')
        coord=self.node('VectorMath',self.xyz,(1,1,16) if wall else (1.4,3.1,2),operation='MULTIPLY').outputs[0]
        broad=self.noise(1.16,5,coord)
        fine=self.noise(48,3)
        fleck=self.noise(183,2)
        dark=name in ('greyMarble','stairRock','portalStone','darkInlay')
        amp=.47 if dark else .076 if name=='polishedTile' else .22
        color=self.tint(self.base,self.ramp(broad,.27,.74,1-amp,1+amp))
        if stone and not wall:
            # Folds in the mineral veins, finer mottling in the stair stone.
            vein=self.math('ABSOLUTE',self.adjust(broad,1,-.48))
            color=self.tint(color,self.ramp(vein,.002,.024,.64 if dark else .84,1.))
        color=self.tint(color,self.ramp(fine,.27,.73,.63 if dark else .91,1.19 if dark else 1.07))
        color=self.tint(color,self.ramp(fleck,.25,.75,.57 if dark else .86,1.38 if dark else 1.1))
        if name in ('marble','labCarpet'):
            pitch=1.2 if stone else .6
            _,seam=self.pattern(pitch,pitch,(76,-17,0),0,.0025)
            color=self.tint(color,self.adjust(seam,-.32 if stone else -.16,1))
            self.bump(self.adjust(seam,-1,1),.001,.5)
        if stone:
            self.set(self.p,'Coat Weight',.23)
            self.set(self.p,'Coat Roughness',.105)
            self.bump(broad,.00065,.34)
        self.bump(fleck,.00014 if stone else .0011,.34)
        self.set(self.p,'Base Color',color)

    def finish(self,name):
        self.terrace_y={'terraceS':-23,'terraceC':-17,'terraceN':3}.get(name)
        if self.terrace_y is not None:name='terrace'
        if name in ('marble','greyMarble','stairRock','portalStone','polishedTile','veinStone','darkInlay','labCarpet','walnut'):
            self.interior(name)
        elif name in ('visionGlass','frostGlass'):
            self.shadow_filter(.95)
        elif name in ('asphalt','street'):
            self.road(name)
        elif name in ('kerbGold','kerbBlack'):
            grit=self.noise(92,2)
            chip=self.ramp(self.math('ADD',self.noise(13,4),self.adjust(grit,.48,0)),.87,.98)
            c=self.mix(chip,self.base,(.27,.245,.21,1))
            c=self.tint(c,self.ramp(grit,.24,.74,.49,1.28))
            self.set(self.p,'Base Color',self.wear(c,.12))
            self.bump(grit,.0029,.62)
        elif name=='drain':
            damp=self.noise(2,4)
            self.set(self.p,'Base Color',self.tint(self.base,self.ramp(damp,.27,.69,.42,1.42)))
            self.set(self.p,'Roughness',self.ramp(damp,.35,.65,.055,.4))
            self.set(self.p,'Coat Weight',.65)
            self.set(self.p,'Coat Roughness',.07)
            self.bump(self.noise(13,3),.006,.54)
        elif name=='walkGrout':
            x=self.node('SeparateXYZ',self.xyz).outputs[0]
            self.set(self.p,'Alpha',self.math('LESS_THAN',x,54))
        elif name in ('turf','bed','soil') or name.startswith('leaf'):
            self.garden(name)
        elif name in ('reflect','clear','window','bright','pane','deepglass','glass','skyglass','lobby'):
            self.glazing(name)
        elif name in ('steel','alloy','silver','duct','brass','carbon','bronzeLift','satinSteel'):
            self.set(self.p,'Anisotropic',.46)
            self.set(self.p,'Metallic',.83 if name!='carbon' else .55)
            brushed=self.node('VectorMath',self.xyz,(2,2,160),operation='MULTIPLY').outputs[0]
            self.set(self.p,'Roughness',self.ramp(self.noise(2,1,brushed),.27,.73,.17,.39))
        elif name in ('pavers','walk','terrace','marble','brick','clay','stone','granite','concrete','portal','joint','limestone','stepStone','riser'):
            self.stone(name)
        elif name in ('wall','blush','shell','trim','roof','yellow','black','paint','bark','grout','mat','timber'):
            if name=='grout':
                # The higher walk crosses the plaza's last three metres.
                x,y,_=self.node('SeparateXYZ',self.xyz).outputs
                cover=self.math('MULTIPLY',self.math('LESS_THAN',x,57),
                                self.math('LESS_THAN',self.math('ABSOLUTE',y),3.87))
                self.set(self.p,'Alpha',self.adjust(cover,-1,1))
            grit=self.noise(62,2)
            c=self.tint(self.base,self.ramp(self.noise(.078 if name=='roof' else 3,4),.28,.7,
                      .71 if name=='bark' else .84,1.14))
            c=self.tint(c,self.ramp(grit,.28,.71,.8,1.12))
            self.set(self.p,'Base Color',c)
            self.bump(grit,.0018,.46)
        self.set(self.out,'Surface',self.shader)
        # Arrange the graph by dependency depth for inspection in the Shader Editor.
        levels={}
        def place(n,level):
            if levels.get(n,-1)>=level:return
            levels[n]=level
            for socket in n.inputs:
                for link in socket.links:place(link.from_node,level+1)
        place(self.out,0)
        top={}
        for n,level in levels.items():
            n.location=(540-level*245,top.get(level,400))
            top[level]=n.location.y-185-24*len(n.inputs)
        for n in list(self.nodes):
            if n not in levels:self.nodes.remove(n)
