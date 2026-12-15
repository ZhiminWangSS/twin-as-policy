"""Embed repeating ground finishes for viewers without Cycles. No position/index edits."""
import struct
import zlib
import math
import numpy as np


def png(rgb):
    def chunk(tag, data):
        return struct.pack('>I',len(data))+tag+data+struct.pack('>I',zlib.crc32(tag+data))
    h,w,_=rgb.shape
    pixels=np.clip(rgb,0,255).astype('uint8')
    rows=b''.join(b'\0'+row.tobytes() for row in pixels)
    return (b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('>IIBBBBB',w,h,8,2,0,0,0))+
            chunk(b'IDAT',zlib.compress(rows,4))+chunk(b'IEND',b''))


def texture(kind):
    # Bake periodic noise at multiple physical frequencies, with a separate
    # tangent-space normal map. glTF samples sRGB colour and linear normals.
    n=512
    rng=np.random.default_rng(9471)
    t=(np.arange(n)+.5)/n
    def noise(count):
        knots=rng.standard_normal((count,count))
        def interp(a):
            ix=(t*count).astype(int)
            u=(t*count-ix)[:,None]
            u=u*u*(3-2*u)
            return a[ix]*(1-u)+a[(ix+1)%count]*u
        return interp(interp(knots).T).T
    grain=rng.standard_normal((n,n))
    cloud=noise(7)*.045+noise(26)*.035+noise(92)*.032
    relief=grain*.065
    lum=.82+cloud+grain*.06
    if kind=='brick':
        # Periodic herringbone at 45 degrees, in image space (+V south).
        x=(t[None,:]+t[:,None])*12
        y=(t[None,:]-t[:,None])*12
        i,j=np.floor(x).astype(int),np.floor(y).astype(int)
        m=(i-j)%4
        u,v=x-i+(m==1),y-j+(m==2)
        dist=np.minimum(np.minimum(u,1+(m<2)-u),np.minimum(v,1+(m>=2)-v))
        mask=np.clip(1-dist/.04,0,1)
        seed=rng.uniform(-.14,.14,(12,12))[(i-(m==1))%12,(j-(m==2))%12]
        lum+=seed-.34*mask
        relief-=.34*mask
    elif kind=='pavers':
        rows,cols=5,5
        v=t[:,None]*rows
        u=t[None,:]*cols
        joint=np.minimum((.5-np.abs(u%1-.5))/cols,(.5-np.abs(v%1-.5))/rows)
        mask=np.clip(1-joint*n/1.3,0,1)
        lum+=rng.uniform(-.09,.09,(rows,cols))[v.astype(int),u.astype(int)%cols]-.36*mask
        relief-=.36*mask
    elif kind=='turf':
        lum+=noise(3)*.078+grain*.051
        relief+=grain*.15
    elif kind=='road':
        lum+=grain*.064
        relief+=grain*.08
    grad=np.stack([(np.roll(relief,1,i)-np.roll(relief,-1,i)) for i in (1,0)]+[np.ones_like(lum)],2)
    normal=grad/np.linalg.norm(grad,axis=2,keepdims=True)
    rgb=lum[:,:,None]*np.array([255.,255.,255.])
    if kind=='turf':
        rgb[:,:,0]+=cloud*140
        rgb[:,:,2]-=cloud*120
    return png(rgb),png((normal+1)*127.5)


def ground_maps(doc, binary, origin, angle):
    # Buffer views are relative to BIN. Preserve the exporter's entire prefix.
    assert binary[4:8]==b'BIN\0'
    buf=bytearray(binary[8:])
    def append(data,**fields):
        view=dict(buffer=0,byteOffset=len(buf),byteLength=len(data),**fields)
        doc['bufferViews'].append(view)
        buf.extend(data)
        buf.extend(bytes(-len(buf)%4))
        return len(doc['bufferViews'])-1
    def image_index(label,data):
        imgs=doc.setdefault('images',[])
        imgs.append(dict(name=label,bufferView=append(data),mimeType='image/png'))
        textures=doc.setdefault('textures',[])
        textures.append(dict(source=len(imgs)-1))
        return len(textures)-1
    finishes={
        'pavers':('pavers',5.75,54,-26),'walk':('pavers',6.25,18,-3.5),
        'terraceN':('pavers',4.5,70,3),'terraceC':('pavers',4.5,70,-17),
        'terraceS':('pavers',4.5,70,-23),'brick':('brick',1.92,0,0),'clay':('brick',1.76,0,0),
        'street':('road',7,0,0),'asphalt':('road',6,0,0),'turf':('turf',13,0,0),
        'concrete':('stone',3,0,0),'granite':('stone',2,0,0),'stone':('stone',2,0,0),
        'soil':('road',1,0,0),'bed':('turf',13,0,0),'riser':('stone',2,0,0),
        'stepStone':('stone',2,0,0),'kerbGold':('stone',1,0,0),'kerbBlack':('stone',1,0,0)}
    cache={}
    for mat in doc['materials']:
        if mat['name'] not in finishes:continue
        k=finishes[mat['name']][0]
        if k not in cache:
            col,norm=texture(k)
            cache[k]=(image_index(k+' colour',col),image_index(k+' relief',norm))
        albedo,normal=cache[k]
        pbr=mat['pbrMetallicRoughness']
        pbr['baseColorTexture']=dict(index=albedo)
        pbr['baseColorFactor']=[min(1,v*1.48) for v in pbr['baseColorFactor'][:3]]+[1.]
        mat['normalTexture']=dict(index=normal)
    def vectors(accessor):
        a=doc['accessors'][accessor]
        v=doc['bufferViews'][a['bufferView']]
        assert a['componentType']==5126 and a['type']=='VEC3'
        return np.ndarray((a['count'],3),'<f4',buf,v.get('byteOffset',0)+a.get('byteOffset',0),
                          strides=(v.get('byteStride',12),4)).copy()
    c,s=math.cos(angle),math.sin(angle)
    for mesh in doc['meshes']:
        for prim in mesh['primitives']:
            name=doc['materials'][prim['material']]['name']
            if name not in finishes:continue
            _,size,x0,y0=finishes[name]
            attr=prim['attributes']
            east,z,south=vectors(attr['POSITION']).T
            nx,nz,ns=vectors(attr['NORMAL']).T
            x=c*(east-origin[0])-s*(south+origin[1])-x0
            y=-s*(east-origin[0])-c*(south+origin[1])-y0
            sides=np.abs(nz)<.5
            u=np.where(sides & (np.abs(nx)>np.abs(ns)),y,x)
            uv=np.stack((u,np.where(sides,-z,-y)),1)/size
            view=append(uv.astype('<f4').tobytes(),target=34962)
            attr['TEXCOORD_0']=len(doc['accessors'])
            doc['accessors'].append(dict(bufferView=view,componentType=5126,count=len(uv),type='VEC2'))
    doc['buffers'][0]['byteLength']=len(buf)
    return struct.pack('<I4s',len(buf),b'BIN\0')+buf
