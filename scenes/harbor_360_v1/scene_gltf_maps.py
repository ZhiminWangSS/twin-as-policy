"""Periodic metric surface bakes for Cycles and glTF. No geometry operations.

Generate sRGB diffuse and +Y tangent normal PNGs in Blender's bundled numpy.
All height data is in mm. Rows advance with V until the final PNG flip.
"""
from pathlib import Path
import hashlib
import struct
import zlib

import bpy
import numpy as np
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from site_plan import C, D, enu

# repeat in metres, resolution, base sRGB, roughness
RECIPES = {
    'plaza': (4,1024,'999894',.60),
    'walk': (4,1024,'979492',.57),
    'step': (2,512,'797779',.56),
    'sand': (2.4,768,'c5ac81',.66),
    'steppers': (2,512,'928889',.67),
    'wood': (2,768,'995849',.71),  # brick walk in the historical palette
    'road': (4,1024,'504e52',.82),
    'yellow': (1,512,'d8a64b',.63),
    'black': (1,512,'322f2c',.65),
    'lawn': (4,1024,'84854d',.90),
    'carpet': (2,512,'383d46',.89),
    'stone': (3.2,1024,'928f86',.082),
    'porcelain': (3.08,768,'c2b9ab',.062),
    'granite': (2.4,512,'504a4b',.19),
    'rock': (3,512,'a67756',.79),
    'bark': (1,512,'574c42',.86),
    'crown': (2,512,'547437',.78),
    'shrub': (1.2,512,'698236',.79),
}
CACHE = Path(__file__).parent/'work'/'r3'/'maps'
VERSION = hashlib.sha256(Path(__file__).read_bytes().partition(b'def assign_uv')[0]).hexdigest()[:12]


def png(path, pixels):
    def chunk(tag,data):
        return struct.pack('>I',len(data))+tag+data+struct.pack('>I',zlib.crc32(tag+data))
    n,_,channels = pixels.shape
    rows=np.clip(pixels[::-1]+.5,0,255).astype('u1').reshape(n,-1)
    data=np.pad(rows,((0,0),(1,0))).tobytes()
    hdr=struct.pack('>2I5B',n,n,8,6 if channels==4 else 2,0,0,0)
    path.write_bytes(b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',hdr)+chunk(b'IDAT',zlib.compress(data,4))+chunk(b'IEND',b''))


def generate(key, paths):
    size,n,hexcolor,_=RECIPES[key]
    base=np.array(list(bytes.fromhex(hexcolor)),dtype='f')
    rng=np.random.default_rng(zlib.crc32(key.encode()))
    t=(np.arange(n,dtype='f')+.5)/n
    x,y=t[None,:],t[:,None]

    def noise(w,h=None):
        # Periodic interpolated, unit deviation value noise.
        def grid(k):
            u=t*k
            i=u.astype('i')
            a=u-i.astype('f')
            return i,(i+1)%k,a*a*(3-2*a)
        i,j,a=grid(w)
        p,q,b=grid(h or w)
        g=rng.standard_normal((h or w,w),dtype='f')
        v=g[:,i]*(1-a)+g[:,j]*a
        return 1.34*(v[p]*(1-b[:,None])+v[q]*b[:,None])

    cloud=noise(5)*.74+noise(12)*.55+noise(29)*.32
    grain=rng.standard_normal((n,n),dtype='f')
    grit=noise(n//3)*.7+grain*.65
    dust=noise(80)*.65+noise(175)*.35
    tone=4*cloud+4*dust+11*grit
    height=.16*grit+.09*dust
    tint=cloud[:,:,None]*[2.,.4,-2.]
    alpha=None
    if key in ('plaza','walk','sand','wood','stone','porcelain','granite','step'):
        # Square plaza, staggered footpath, random fired-clay batches, lobby stone.
        nx,ny={'plaza':(6,6),'walk':(4,8),'sand':(6,8),'wood':(10,20),
               'stone':(4,4),'porcelain':(4,4),'granite':(3,4),'step':(2,4)}[key]
        v=y*ny
        u=x*nx+(.5*(v.astype('i')%2) if key in ('walk','wood','sand') else 0)
        tile=rng.standard_normal((ny,nx),dtype='f')[v.astype('i'),u.astype('i')%nx]
        d=np.minimum((.5-abs(u%1-.5))*size/nx,(.5-abs(v%1-.5))*size/ny)*1000
        polished=key in ('stone','porcelain','granite')
        if polished:
            phase=2*np.pi*(x*2-y*3)+cloud*1.5+dust*.38
            vein=np.exp(-abs(np.sin(phase))*13)
            tone=(tile*3+cloud*6+dust*6+grit*9+vein*19)
            if key=='porcelain':
                tone=tone*.24+1.4*noise(5,125)
            height*=.035
        elif key=='wood':
            light=rng.random((ny,nx))[v.astype('i'),u.astype('i')%nx]<.13
            tone=tile*14+cloud*7+grit*9+dust*5+light*28
            tint+=light[:,:,None]*[-4,10,8]
        else:
            if key in ('plaza','walk'):
                tone*=.61
                height*=.68
            tone+=tile*(12 if key=='plaza' else 8)+cloud*3
            tone+=np.where(grit>1.42,14,np.where(grit< -1.42,-13,0))
            if key=='sand':
                tone+=cloud*6+dust*6
            if key=='step':
                tone+=grit*10
        d+=grit*(.28 if polished else .78)
        width=2.2 if polished else 3.3 if key=='wood' else 3.2
        seam=np.clip((width-d)/(width*.68),0,1)
        tone-=seam*(39 if polished else 53)+np.exp(-np.maximum(d,0)/19)*(4 if polished else 11+5*dust)
        height-=seam*(.37 if polished else 1.65)
    elif key=='road':
        chips=np.maximum(grit-1.15,0)
        tone=4*cloud+2.5*dust+8*grit+chips*18+noise(9,2)*3
        height=.25*grit+.18*chips+.2*dust
    elif key in ('yellow','black'):
        flake=np.clip((.48*cloud+dust+.39*grit-1.23)*4,0,1)
        tone=6*cloud+5*dust+grit*10
        tint+=flake[:,:,None]*(np.array([149,140,130])-base)
        height-=flake*.68
    elif key=='steppers':
        scored=np.minimum(abs(x*32%1-.5),abs(y*32%1-.5))<.044
        tone+=cloud*6+scored*(10+5*dust)
        height-=scored*.9
    elif key=='lawn':
        thatch=noise(350,115)*.54+noise(128,416)*.46
        tone=cloud*6+dust*12+thatch*15+grain*10
        tint+=noise(11)[:,:,None]*[5,1,-1]
        height=thatch*.85+grit*.57+dust*1.2
    elif key=='carpet':
        weave=np.where((x*4).astype(int)%2==(y*4).astype(int)%2,noise(221,21),noise(21,221))
        tone=grain*6+weave*3+noise(8)*1.5
        height=grain*.12+weave*.21
        tint*=.17
    elif key in ('crown','shrub'):
        # Overlapping lanceolate leaves in clusters with holes for sun and sky.
        field=noise(18)+.38*noise(61)
        alpha=np.zeros((n,n),dtype='f')
        tone=field*14+cloud*12-22
        for _ in range(7200):
            i,j=rng.integers(0,n,2)
            if field[i,j]<-.82:continue
            r=rng.uniform(6,14)
            a=rng.uniform(0,np.pi)
            v,u=np.mgrid[-14:15,-14:15]
            s=(u*np.cos(a)+v*np.sin(a))/r
            b=abs(v*np.cos(a)-u*np.sin(a))/r
            mask=b<.48*(1-s*s)
            index=((i+v[mask])%n,(j+u[mask])%n)
            alpha[index]=255
            tone[index]=rng.uniform(-28,31)+field[i,j]*9+14*s[mask]-32*b[mask]
            height[index]=1.35-2*b[mask]
        tone+=grain*3
        if key=='shrub':alpha=None
    elif key=='bark':
        fissure=noise(60,6)+noise(110,17)*.6
        tone+=fissure*10+cloud*8
        height+=fissure*.9
    elif key=='rock':
        tone+=cloud*14+noise(7,22)*7
        height+=dust*.6
    rgb=base+tone[:,:,None]+tint
    if alpha is not None:rgb=np.dstack((rgb,alpha))
    png(paths[0],rgb)
    def slope(axis):
        return (np.roll(height,1,axis)-np.roll(height,-1,axis))*n/(2000*size)
    normal=np.stack([slope(1),slope(0),np.ones_like(height)],-1)
    normal/=np.linalg.norm(normal,axis=-1,keepdims=True)
    png(paths[1],127.5*(1+normal))


def files(key):
    CACHE.mkdir(exist_ok=True,parents=True)
    paths=[CACHE/f'{key}_{s}.png' for s in ('color','normal')]
    stamp=CACHE/(key+'.version')
    if not (stamp.exists() and stamp.read_text()==VERSION and all(p.exists() for p in paths)):
        generate(key,paths)
        stamp.write_text(VERSION)
    return paths


if __name__=='__main__':
    for key in RECIPES:
        files(key)
        print('Baked',key,flush=True)


def assign_uv(mesh, keys):
    """Metric box projection in the original architectural frame, per corner."""
    def read(collection,field,dtype,width=1):
        result=np.empty(len(collection)*width,dtype=dtype)
        collection.foreach_get(field,result)
        return result.reshape(-1,width) if width>1 else result
    indices=read(mesh.loops,'vertex_index','i')
    xyz=read(mesh.vertices,'co','f',3)[indices]-enu(0,0)
    # Project on the dominant signed face, keeping U cross V outward.
    def local(a):
        x,y,z=a.T
        return np.stack([C*x-D*y,D*x+C*y,z],1)
    p=local(xyz)
    normals=local(read(mesh.polygons,'normal','f',3))
    axis=abs(normals).argmax(1)
    face=np.repeat(np.arange(len(axis)),read(mesh.polygons,'loop_total','i'))
    ids=read(mesh.polygons,'material_index','i')[face]
    scale=np.array([RECIPES[k][0] if k else 1 for k in keys])[ids]
    signs=np.where(normals[np.arange(len(axis)),axis]<0,-1,1)[face]
    axis=axis[face]
    x,y,z=p.T
    u=np.where(axis==0,y,np.where(axis==1,-x,x))*signs
    v=np.where(axis==2,y,z)
    if 'wood' in keys:
        mask=ids==keys.index('wood')
        # Running bond crosswise on the eastbound motto path.
        if '自强不息' in mesh.name or mesh.name=='Park • Planting and drainage':
            u[mask],v[mask]=v[mask],-u[mask]
    if 'porcelain' in keys:
        mask=ids==keys.index('porcelain')
        u[mask]-=14.74
        v[mask]=(v[mask]-10.45)*(.77*37/29.7)
    uv=mesh.uv_layers.new(name='Surface',do_init=False)
    uv.data.foreach_set('uv',(np.stack([u,v],1)/scale[:,None]).astype('f').ravel())


def bind(material,key):
    tree=material.node_tree
    bs=tree.nodes.get('Principled BSDF')
    bs.inputs['Roughness'].default_value=RECIPES[key][3]
    bs.inputs['Metallic'].default_value=0
    for j,path in enumerate(files(key)):
        tex=tree.nodes.new('ShaderNodeTexImage')
        tex.location=(-770,310-370*j)
        tex.image=bpy.data.images.load(str(path),check_existing=True)
        if j:tex.image.colorspace_settings.name='Non-Color'
        if not tex.image.packed_file:tex.image.pack()
        if j:
            normal=tree.nodes.new('ShaderNodeNormalMap')
            normal.location=(-420,-115)
            tree.links.new(tex.outputs[0],normal.inputs['Color'])
            tree.links.new(normal.outputs[0],bs.inputs['Normal'])
        else:
            tree.links.new(tex.outputs[0],bs.inputs['Base Color'])
            if key=='crown':
                clip=tree.nodes.new('ShaderNodeMath')
                clip.operation='GREATER_THAN'
                clip.location=(-440,190)
                clip.inputs[1].default_value=.56
                tree.links.new(tex.outputs[1],clip.inputs[0])
                tree.links.new(clip.outputs[0],bs.inputs['Alpha'])


def recipe(obj,k):
    if obj=='Park • Planting and drainage':
        if k=='joint':return 'wood'
        if k=='step':return 'steppers'
    if obj=='Skin • R&D doors' and k in ('leaf','hedge','olive','sage'):return 'shrub'
    if k in ('leaf','hedge') and any(n in obj for n in ('Velabot','planting','Mission wall','Balcony','Reception','Lift','302A')):return 'shrub'
    if k=='stone':
        if 'Stepping stones' in obj:return 'steppers'
        if obj.startswith(('L0','Atrium')):return 'stone'
        return 'walk'
    if k=='ivory' and 'Corridor shell' in obj:return 'porcelain'
    if k=='lane' or obj=='03 • Parking':return 'road'
    if k=='ink' and obj in ('Park • Rotary curbs','Park • Walkway','Park • North entry'):return 'black'
    if k in ('pine','sage','olive','hedge','leaf') and obj.startswith(('Park','04','05','West')):
        return 'crown' if 'Shade trees' in obj or 'Royal palms' in obj else 'shrub'
    if k=='grass':return 'lawn'
    if k=='lawn' and obj.startswith('L0'):return None
    if obj=='05 • Paving bands':return 'granite'
    if k in RECIPES:return k


def install(scene):
    maps={}
    for obj in list(scene.objects):
        if obj.type!='MESH':continue
        mesh=obj.data
        keys=[recipe(obj.name,m.name) for m in mesh.materials]
        if not any(keys):continue
        assign_uv(mesh,keys)
        for i,key in enumerate(keys):
            if not key:continue
            # Distinct slots stay distinct even when they share an atlas.
            name=key+' / '+mesh.materials[i].name
            if name not in maps:
                if key=='bark':
                    m=mesh.materials[i]  # preserve tree-base probe identifier
                else:
                    m=mesh.materials[i].copy()
                    m.name=name
                bind(m,key)
                maps[name]=m
            mesh.materials[i]=maps[name]
