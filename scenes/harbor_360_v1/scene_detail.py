"""Shared mesh primitives in architectural coordinates. All lettering baked as triangles."""
from math import *
from mathutils import Vector
import bpy
from site_plan import enu
palette=dict(white='f9f9f6',ivory='efebe1',ink='212225',aluminium='b2b4b6',glass='90c6c7',teal='307e83',oak='cc9c69',walnut='613e30',red='bc2727',blue='19589c',light='fff8e8',granite='50484a',charcoal='353638',chrome='b8c2c6',screen='19212d',gold='c6a163',orange='ec9223',leaf='659239',rubber='191a1b',carpet='444652',joint='79746d',
    road='555257',lane='68666a',plaza='a5a2a1',step='827e79',sand='d6c3a7',stone='bdbab3',wood='9e6859',slate='434c51',sky='3a5862',hedge='608330',lawn='788348',park='45572a',rd='b99388',annex='d9cdbb',research='c7c3bb',core='999794',glassblue='6293ac',lime='91b838',pine='254329',olive='526832',bark='514334',yellow='efb345',bluestone='363639',curb='29282b',tint='32434b',bronze='765751',rock='b6845e',pane='758e9e',mist='b7c9ce',glint='95a8b4',roof='a6a6a2',clad='847c77',mirror='3d4650',sage='385a3b',ash='969da2')
def install(d):
    global batches,fonts
    batches=d['batches']
    fonts=[bpy.data.fonts.load('/System/Library/Fonts/'+x) for x in ('STHeiti Medium.ttc','Supplemental/Arial Bold.ttf')]
    d.update(beam=beam,label=label,ellipsoid=ellipsoid,surface=surface)
def surface(g,v,f,m):
    vs,fs,ms=batches.setdefault(g,([],[],[]))
    a=len(vs)
    vs.extend(enu(*q) for q in v)
    fs.extend(tuple(a+i for i in face) for face in f)
    ms.extend([m]*len(f))
def beam(g,a,b,r,m,n=8):
    a,b=Vector(a),Vector(b)
    axis=(b-a).normalized()
    u=axis.orthogonal().normalized();v=axis.cross(u)
    rim=[(u*cos(tau*i/n)+v*sin(tau*i/n))*r for i in range(n)]
    surface(g,[p+d for p in (a,b) for d in rim],[tuple(reversed(range(n))),tuple(range(n,2*n))]+[(i,(i+1)%n,(i+1)%n+n,i+n) for i in range(n)],m)
def ellipsoid(g,xyz,radii,m,n=10,rings=6):
    x,y,z=xyz;rx,ry,rz=radii
    v=[(x,y,z-rz)]
    for j in range(1,rings):
        a=pi*(j/rings-.5)
        v.extend((x+rx*cos(a)*cos(tau*i/n),y+ry*cos(a)*sin(tau*i/n),z+rz*sin(a)) for i in range(n))
    k=len(v);v.append((x,y,z+rz))
    f=[]
    for i in range(n):
        p=1+i;q=1+(i+1)%n
        f.extend([(0,q,p),(k,p+k-n-1,q+k-n-1)])
        for j in range(rings-2):
            t=j*n;f.append((p+t,q+t,q+t+n,p+t+n))
    surface(g,v,f,m)
cache={}
def label(g,text,x,y,z,normal_xy,height,material):
    if text not in cache:
        c=bpy.data.curves.new('Typeset',type='FONT')
        c.body=text;c.font=fonts[int(text.isascii())];c.resolution_u=3;c.fill_mode='FRONT'
        o=bpy.data.objects.new('Typeset',c)
        bpy.context.scene.collection.objects.link(o)
        deps=bpy.context.evaluated_depsgraph_get()
        me=bpy.data.meshes.new_from_object(o.evaluated_get(deps))
        pts=[(p.co.x,p.co.y) for p in me.vertices]
        assert pts,text
        X,Y=zip(*pts);cx=(min(X)+max(X))/2;cy=(min(Y)+max(Y))/2;h=max(Y)-min(Y)
        cache[text]=([((u-cx)/h,(v-cy)/h) for u,v in pts],[tuple(p.vertices) for p in me.polygons])
        bpy.data.objects.remove(o,do_unlink=True);bpy.data.meshes.remove(me);bpy.data.curves.remove(c)
    pts,f=cache[text]
    a,b=Vector(normal_xy).normalized()
    surface(g,[(x-b*u*height,y+a*u*height,z+height*v) for u,v in pts],f,material)
palette.update(violet='562a70',bronze='89603e',mint='a5c5bf',butter='f0d68a')
