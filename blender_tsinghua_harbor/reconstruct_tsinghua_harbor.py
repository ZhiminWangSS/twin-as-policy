#!/usr/bin/env python3
"""Tsinghua Information Harbor • procedural outdoor navigation study.

blender --background --python reconstruct_tsinghua_harbor.py
python3 reconstruct_tsinghua_harbor.py --check  # no Blender or file writes

Builds a new scene (use a fresh Blender process). Outputs go beside the script.
HARBOR_SAMPLES overrides the Cycles sample count. No external assets required.
Site topology is a design hypothesis in the supplied local frame, not a survey.
Coordinates describe finished surfaces. Building heights include parapets, with
roof equipment recorded separately. Mesh batches preserve semantic ownership.
"""
import json
import math
import os
import random
import sys
from collections import defaultdict
from pathlib import Path
from math import cos, sin, pi, tau, sqrt, dist

OUT = Path(__file__).resolve().parent
NAV = 'Navigation_Twin'
ROAD = -0.15
RNG = random.Random(1139471)
BATCHES = {}
SIGNS = []
BLOCKERS = []
BUILDINGS = []
RAMPS = []
NODES = {}
EDGES = []
ROUTE = []
ANCHORS = []
DOG = (0, -8, 0)

# sRGB, roughness, metallic, transmission, emission strength
PALETTE = {
    'limestone': ('F4F0E6', .64), 'shell': ('E3E2DA', .58),
    'trim': ('FCF9F0', .44), 'sand': ('D0C3AC', .78),
    'duct': ('93A4A7', .48, .38), 'steel': ('435960', .4, .48),
    'ink': ('203744', .43, .2), 'glass': ('648A9E', .2, .26, .19),
    'skyglass': ('86AABC', .21, .23, .17), 'deepglass': ('416677', .18, .27, .22),
    'lobby': ('8BBAC2', .15, .13, .4), 'timber': ('B08258', .63),
    'brass': ('CCA76B', .34, .45), 'asphalt': ('596774', .91),
    'street': ('485662', .85), 'paint': ('F9F6E7', .68),
    'yellow': ('EDB858', .63), 'pavers': ('D3D1C8', .82),
    'joints': ('A6AFAC', .85), 'basalt': ('82949A', .79),
    'stone': ('BBC3BD', .74), 'water': ('3C9FA6', .14, .22, .18),
    'foam': ('B6E4DD', .25, .15), 'jade': ('1A847F', .38, .16),
    'turf': ('93AE83', .89), 'soil': ('546D55', .92),
    'leaf0': ('487963', .81), 'leaf1': ('679276', .85),
    'leaf2': ('89AD83', .81), 'leaf3': ('A7BF88', .83),
    'bark': ('826C56', .9), 'plinth': ('E0E5E4', .88),
    'path': ('00DAEF', .26, .14, 0, 1.65),
    'skylight': ('DCF4F7', .08, 0, .94), 'indigo': ('5035FF', .22, .2, 0, 2.3),
    'pulse': ('C2EFFF', .28, 0, 0, 2.4), 'carbon': ('172731', .32, .42),
    'alloy': ('B8C9CF', .29, .65), 'tire': ('152129', .79),
    'visor': ('071620', .15, .4), 'led': ('63FFCE', .25, 0, 0, 2),
    'light': ('FFE3A9', .35, 0, 0, 1.3),
}


def add(a, b):
    return tuple(x+y for x, y in zip(a, b))


def mul(a, s):
    return tuple(x*s for x in a)


def cross(a, b):
    x, y, z = a
    u, v, w = b
    return y*w-z*v, z*u-x*w, x*v-y*u


def unit(a):
    return mul(a, 1/sqrt(sum(v*v for v in a)))


def block(kind, x, y, w, d, base, top):
    """Conservative horizontal collision envelopes for low-height planning."""
    BLOCKERS.append(dict(kind=kind, bounds_m=[x-w/2, y-d/2, x+w/2, y+d/2],
                         z_range_m=[base, top], collision=True))


class Batch:
    """Accumulate disconnected solids without thousands of scene/depsgraph updates."""
    def __init__(self, group, name, bevel=0):
        self.group, self.name, self.bevel = group, name, bevel
        self.verts, self.faces, self.slots = [], [], []
        assert name not in BATCHES
        BATCHES[name] = self

    def solid(self, points, faces, mat):
        idx = len(self.verts)
        self.verts.extend(points)
        for face in faces:
            self.faces.append(tuple(idx+i for i in face))
            self.slots.append(mat)

    def box(self, x, y, z, w, d, h, mat, obstacle=None, rise=(0, 0)):
        """Bottom z, centred XY. Optional full-span rise of upper plane in X/Y."""
        assert min(w, d, h) > 0 and h > (abs(rise[0])+abs(rise[1]))/2
        pts = [(x+i*w/2, y+j*d/2, z+k*(h+(i*rise[0]+j*rise[1])/2))
               for k in (0, 1) for i, j in ((-1,-1),(1,-1),(1,1),(-1,1))]
        self.solid(pts, [(3,2,1,0),(4,5,6,7),(0,1,5,4),(1,2,6,5),
                         (2,3,7,6),(3,0,4,7)], mat)
        if obstacle:
            block(obstacle, x, y, w, d, z, z+h)

    def rod(self, a, b, r, mat, n=10, tip=None):
        axis = unit(add(b, mul(a, -1)))
        u = unit(cross(axis, (1,0,0) if abs(axis[0]) < .9 else (0,1,0)))
        v = cross(axis, u)
        pts = [add(p, add(mul(u, radius*cos(i*tau/n)), mul(v, radius*sin(i*tau/n))))
               for p, radius in ((a, r), (b, r if tip is None else tip)) for i in range(n)]
        faces = [tuple(reversed(range(n))), tuple(range(n, n*2))]
        faces.extend((i, (i+1)%n, n+(i+1)%n, n+i) for i in range(n))
        self.solid(pts, faces, mat)

    def orb(self, center, radii, mat, n=9, m=6, irregular=0):
        x, y, z = center
        a, b, c = radii
        pts = [(x,y,z-c)]
        faces = []
        for j in range(1, m):
            phi = pi*j/m
            for i in range(n):
                t = (i + .34*(j%2))*tau/n
                k = 1 + RNG.uniform(-irregular, irregular) if irregular else 1
                pts.append((x+a*sin(phi)*cos(t)*k, y+b*sin(phi)*sin(t)*k, z-c*cos(phi)*k))
                l = 1+(j-1)*n+i
                q = 1+(j-1)*n+(i+1)%n
                if j == 1:
                    faces.append((0,q,l))
                else:
                    faces.extend(((l-n,q-n,l),(l,q-n,q)))
                if j == m-1:
                    faces.append((l,q,1+n*(m-1)))
        pts.append((x,y,z+c))
        self.solid(pts, faces, mat)

    def ring(self, x, y, z, radius, tube, mat, n=80, m=8):
        pts, faces = [], []
        for i in range(n):
            t = i*tau/n
            for j in range(m):
                q = j*tau/m
                r = radius+tube*cos(q)
                pts.append((x+r*cos(t), y+r*sin(t), z+tube*sin(q)))
                a, b = i*m, (i+1)%n*m
                k = (j+1)%m
                faces.append((a+j,b+j,b+k,a+k))
        self.solid(pts, faces, mat)


def sign(group, title, alt, pos, normal, width, height, material='trim'):
    SIGNS.append((group, title, alt, pos, normal, width, height, material))


def spans(start, end, gaps):
    for low, high in sorted(gaps):
        if low > start:
            yield (start+low)/2, low-start
        start = max(start, high)
    if start < end:
        yield (start+end)/2, end-start


def site():
    g = '01 • Streets and hardscape'
    b = Batch(g, 'Campus datum')
    b.box(0,0,-2,260,200,1.83,'plinth')
    # Split the island around the south and east curb cuts.
    for x in (-48,48):
        b.box(x,-53.5,-.17,88,3,.17,'pavers')
    b.box(-1.5,3,-.17,181,110,.17,'pavers')
    b.box(90.5,-29,-.17,3,46,.17,'pavers')
    b.box(90.5,32,-.17,3,52,.17,'pavers')
    # Sloped curb openings allow step-free transfers to both access roads.
    b.box(0,63,-.17,204,10,.02,'asphalt')
    b.box(0,-60,-.17,204,10,.02,'asphalt')
    for x in (-97,97):
        b.box(x,1.5,-.17,10,113,.02,'asphalt')
    b.box(0,92,-.17,260,16,.02,'street')
    b.box(-8,-93,-.17,244,14,.02,'street')
    b.box(122,-8,-.17,16,184,.02,'street')
    b.box(0,76,-.17,260,16,.17,'turf')
    b.box(-116,1.5,-.17,28,133,.17,'turf')
    for mid, length in spans(-65,68,[(-6,6)]):
        b.box(108,mid,-.17,12,length,.17,'turf')
    b.box(108,0,-.17,12,12,.02,'asphalt')
    for mid, length in spans(-130,114,[(-11,11)]):
        b.box(mid,-75.5,-.17,length,21,.17,'turf')
    b.box(0,-75.5,-.17,22,21,.02,'asphalt')
    b.box(0,92,ROAD,260,1.75,.23,'turf')
    b.box(0,71,.0,260,3,.025,'stone')
    b.box(0,82,0,260,2,.025,'stone')
    for x in (-97,97,122):
        for y in range(-55,59,6):
            if abs(y) > 6:
                b.box(x,y,ROAD,.12,3,.007,'paint')
    for y in (63,-60,-93,88,96):
        for x in range(-125,128,6):
            if (y in (63,-60) and (abs(x)>90 or abs(x)<6)) or (y==-93 and abs(x)<12):
                continue
            b.box(x,y,ROAD,3,.12,.007,'paint')
    for s in (-1,1):
        b.box(s*5.6,-75.5,ROAD,.12,20,.006,'yellow')
        b.box(s*8,-75.5,ROAD,.12,20,.006,'paint')
        for y in range(-84,-66,4):
            b.box(s*3.5,y,ROAD,.1,1.8,.007,'paint')
    curb = Batch(g, 'Curb edges and crossings', .025)
    for y in (-55,58,-65,68):
        gaps = [(-11,11)] if y == -65 else [(-4,4)] if y == -55 else []
        for mid, length in spans(-92 if y in (-55,58) else -102,
                                 92 if y in (-55,58) else 102, gaps):
            curb.box(mid,y,ROAD,length,.24,.22,'stone','curb')
    for x in (-102,-92,92,102):
        for mid, length in spans(-55,58,[(-6,6)] if x>0 else []):
            curb.box(x,mid,ROAD,.24,length,.22,'stone','curb')
    for i in range(-4,5):
        b.box(.81*i,-60,ROAD, .45,9.65,.01,'paint')
        b.box(97,.81*i,ROAD,9.65,.45,.01,'paint')
    b.box(0,-53.5,-.19,8,3,.115,'stone',rise=(0,.15))
    b.box(90.5,0,-.19,3,12,.115,'stone',rise=(-.15,0))
    RAMPS.extend([dict(start=[0,-55,ROAD],end=[0,-52,0],width_m=8),
                  dict(start=[92,0,ROAD],end=[89,0,0],width_m=12)])
    p = Batch(g, 'Granite score lines and inlays')
    for i in range(-90,92,2):
        for mid, length in spans(-55,58,[(-55,-52)] if abs(i)<=4 else [(-6,6)] if i>=89 else []):
            p.box(i,mid,0,.022,length,.002,'joints')
    for i in range(-54,58,2):
        for mid, length in spans(-92,92,[(-4,4)] if i<=-52 else [(89,92)] if abs(i)<=6 else []):
            p.box(mid,i,0,length,.022,.002,'joints')
    for x in (-4.6,4.6):
        p.box(x,-25,.002,.32,58,.004,'basalt')
        p.box(x+.24,-25,.002,.045,58,.004,'brass')
    for y in (-18,-16,16,18):
        p.box(0,y,.002,86,.24,.005,'stone')
    for x in (-86,86):
        for side in (-1,1):
            y = side*32
            p.box(x,y,0,6,42,.008,'basalt')
            for i in range(16):
                p.box(x,y-21+2.8*i,.008,5.8,.09,.006,'paint')
                if i < 15:
                    p.box(x-(2.2 if x>0 else -2.2),y-19.6+2.8*i,.01,.2,1.65,.12,'stone','wheel stop')
    for x,y,mat in [(-86,18,'trim'),(-86,-32,'ink'),(86,29,'trim'),(86,34.6,'steel'),
                    (86,-18,'jade'),(-86,37.6,'steel'),(86,-40.4,'sand')]:
        car = Batch(g, 'Parked EV %s %s' % (x,y), .12)
        car.box(x,y,.21,4.45,1.86,.76,mat,'vehicle')
        car.box(x,y,.91,2.72,1.69,.57,'deepglass')
        car.box(x,y,1.44,2.35,1.56,.09,mat)
        for i in (-1,1):
            for j in (-1,1):
                b.rod((x+1.4*i,y+.76*j,.32),(x+1.4*i,y+.97*j,.32),.31,'tire',16)


# centre, footprint dimensions, ground-inclusive floor count, outward entry normal
SCHEDULE = [
    ('R','科研楼','RESEARCH',12,40,72,28,12,(0,-1)),
    ('A','研发楼 A 座','R&D  A',-52,11,28,52,11,(1,0)),
    ('B','研发楼 B 座','R&D  B',-54,-38,54,22,10,(0,1)),
    ('C','综合楼','INCUBATOR',65,22,32,56,9,(-1,0)),
    ('D','学术交流中心','CONFERENCE',55,-37,54,22,3,(0,1)),
]


class Elevation:
    """Cardinal local frame. Along facade U, positive into building V."""
    def __init__(self, x, y, w, d, normal):
        self.nx, self.ny = normal
        self.length, self.depth = (d,w) if self.nx else (w,d)
        self.x, self.y = x+self.nx*w/2, y+self.ny*d/2

    def pt(self, u, v, z=0):
        return (self.x-self.ny*u-self.nx*v, self.y+self.nx*u-self.ny*v, z)

    def box(self, batch, u, v, z, length, depth, height, material, obstacle=None):
        w, d = (depth,length) if self.nx else (length,depth)
        batch.box(*self.pt(u,v,z),w,d,height,material,obstacle)


def building(key, title, english, x, y, w, d, floors, front):
    group = '02 • '+key+'  '+title
    base = Batch(group, key+' • Structural shell')
    skin = Batch(group, key+' • Curtain wall and reveals')
    details = Batch(group, key+' • Solar screens')
    roof = Batch(group, key+' • Plant and parapet')
    f = Elevation(x,y,w,d,front)
    h0, pitch = 5.15, 3.78
    roof_z = h0+(floors-1)*pitch
    scheme = 'limestone' if key in 'RAC' else 'shell'
    BUILDINGS.append(dict(id=key, name_zh=title, name_en=english, floors=floors,
        footprint_m=[[x+i*w/2,y+j*d/2] for i,j in ((-1,-1),(1,-1),(1,1),(-1,1))],
        height_m=round(roof_z+1,3), max_height_m=round(roof_z+3.1,3),
        entrance_m=f.pt(0,0), lobby_m=f.pt(0,3), outward_xy=front,
        portal_width_m=8, accessible_depth_m=6, graph_node='door_'+key))
    # An actual traversable vestibule, 8 x 6 m clear to the rear screen.
    f.box(base,0,(f.depth+6)/2,0,f.length-1.1,f.depth-7.1,h0,'ink','envelope '+key)
    for s in (-1,1):
        length = f.length/2-4.55
        f.box(base,s*(4+length/2),3.55,0,length,6,h0,'ink','envelope '+key)
        f.box(skin,s*3.95,3,.01,.1,5.95,h0-.02,'lobby','vestibule glazing')
        f.box(details,s*3.86,3,0,.06,5.8,.18,'steel')
        f.box(details,s*6.5,-3.9,0,.45,.45,4.37,'steel','canopy post')
        f.box(details,s*6.5,-3.9,.06,.63,.63,.46,'stone','canopy footing')
        f.box(details,s*4.06,.1,0,.29,.6,4.8,'trim','jamb')
    f.box(base,0,3,.004,7.76,6,.015,'stone')
    f.box(details,0,6,0,7.9,.15,h0,'timber','reception screen')
    f.box(details,0,5.9,1.7,5,.05,1.48,'ink')
    sign(group, title, english, f.pt(0,5.86,2.42),front,4.3,.74)
    f.box(details,0,-2.05,4.3,14.2,5.5,.46,'trim')
    f.box(details,0,-2.05,4.24,13.9,5.2,.065,'timber')
    for u in (-3,0,3):
        f.box(details,u,-.3,4.195,.1,8.8,.055,'light')
    f.box(details,0,-.46,4.88,13.4,.45,1.75,'jade')
    sign(group, title, english, f.pt(0,-.71,5.76),front,11,.97)
    base.box(x,y,h0,w-1.38,d-1.38,roof_z-h0,'steel')
    for normal in ((0,-1),(1,0),(0,1),(-1,0)):
        a = Elevation(x,y,w,d,normal)
        L = a.length
        nbay = max(5, round(L/3.55))
        step = (L-1.1)/nbay
        for side in (-1,1):
            a.box(base,side*(L/2-.37),.42,0,.72,.83,roof_z+.2,scheme,'corner pier')
        # Double-height visual rhythm at the open ground storey.
        for mid, length in spans(-L/2+.59,L/2-.59,[(-4,4)] if normal==front else []):
            a.box(skin,mid,.42,.13,length,.15,h0-.13,'lobby','curtain wall')
            a.box(skin,mid,.28,.04,length,.23,.24,'basalt')
            a.box(details,mid,.27,3.45,length,.18,.107,'steel')
            n = math.ceil(length/1.9)
            for j in range(n+1):
                a.box(details,mid+length*(j/n-.5),.28,0,.086,.2,h0,'steel')
        for j in range(nbay+1):
            u = (j-nbay/2)*step
            if j%2 == 0 and (normal != front or abs(u)>4.55):
                a.box(base,u,.08,0,.56,.86,h0,scheme,'facade pier')
            if j % (4 if key in 'AB' else 5) == 0 and 0 < j < nbay:
                a.box(details,u,.0,h0,.55,.93,roof_z-h0+.35,scheme)
            elif key in 'RD' or L < 32:
                a.box(details,u,.14,h0,.135,.63,roof_z-h0,'trim')
            a.box(skin,u,.33,h0,.118,.29,roof_z-h0,'steel')
        for level in range(floors-1):
            z = h0+level*pitch
            a.box(skin,0,.29,z,L,.77,1.12,scheme)
            a.box(details,0,.0,z+1.06,L+.12,.63,.13,'trim')
            a.box(details,0,.16,z+pitch-.22,L,.56,.18,'shell')
            a.box(details,0,.25,z+2.84,L-.76,.13,.068,'steel')
            for j in range(nbay):
                u = (j+.5-nbay/2)*step
                shade = RNG.choices(('skyglass','glass','deepglass'),(3,6,2))[0]
                a.box(skin,u,.47,z+1.11,step-.05,.14,pitch-1.24,shade)
                a.box(details,u,.33,z+1.11,.064,.175,pitch-1.25,'steel')
            if key == 'D':
                for j in range(nbay*3):
                    a.box(details,(j+.5-nbay*1.5)*step/3,-.19,z+1.15,.105,.39,2.34,'timber')
        a.box(roof,0,.12,roof_z,L+.4,.45,1,scheme)
        a.box(roof,0,-.05,roof_z,L+.65,.73,.23,'trim')
    roof.box(x,y,roof_z-.15,w,d,.19,'stone')
    roof.box(x,y,roof_z+.04,12,7,2.82,'shell')
    roof.box(x,y,roof_z+2.84,12.65,7.65,.26,'trim')
    for i in (-1,1):
        for j in range(3):
            xx, yy = (x+13*i, y+4*(j-1)) if w>d else (x+4*(j-1),y+11*i)
            roof.box(xx,yy,roof_z+.05,3.35,3.25,1.32,'duct')
            roof.rod((xx,yy,roof_z+1.36),(xx,yy,roof_z+1.47),1.25,'steel',20)
            for k in range(-4,5):
                roof.box(xx+.24*k,yy,roof_z+1.47,.095,2.4,.07,'duct')
    # Luminous atrium marker above the pedestrian entrance.
    if key != 'D':
        f.box(details,0,-.25,h0+2,6,.37,roof_z-h0-2,'deepglass')
        for i in range(-3,4):
            f.box(details,i,-.53,h0+1.98,.095,.27,roof_z-h0-1.75,'trim')
        f.box(details,0,-.67,roof_z-4.8,5.7,.18,5.3,'jade')
        sign(group,key,key,f.pt(0,-.79,roof_z-2.2),front,3.6,3.65)


def gate_and_walks():
    g = '03 • Gate and galleries'
    b = Batch(g, 'Xindong entry pavilion',.045)
    for x in (-10,10):
        b.box(x,-78,ROAD,1.4,3.6,6.15,'limestone','gate pier')
        b.box(x,-79.82,.08,.83,.08,5.57,'basalt')
    b.box(0,-78,5.67,25,4.8,1.35,'trim')
    b.box(0,-78,5.57,24,4.45,.12,'timber')
    b.box(0,-80.43,5.7,21,.09,1.23,'jade')
    sign(g,'深圳清华信息港','TSINGHUA  INFORMATION  HARBOR',(0,-80.50,6.31),(0,-1),18,.93)
    for x in (-5.5,5.5):
        b.box(x,-74,ROAD,2.4,8,.26,'stone','traffic island')
        b.box(x,-74,.1,2,3.6,.97,'limestone','gatehouse')
        b.box(x,-74,1.07,2,3.6,1.65,'glass')
        b.box(x,-74,2.72,2.5,4.12,.28,'trim')
        for i in (-1,1):
            for j in (-1,1):
                b.box(x+.97*i,-74+1.77*j,1,.09,.09,1.73,'ink')
    b.box(-22,-81,0,17,1.1,2.3,'ink','monument')
    sign(g,'清华信息港','TSINGHUA INFO HARBOR',(-22,-81.59,1.23),(0,-1),14,1.48)
    # A continuous arcade between B, A and R. Breaks between roof panels
    # are glazed skylights. Pairs of piers stay clear of all junctions.
    roof = Batch(g,'Colonnade • skylights and fascia')
    piers = Batch(g,'Colonnade • portal frames',.026)

    def gallery(x,y,length,along_x,posts):
        def piece(batch,u,v,z,w,d,h,mat,ob=None):
            if along_x:
                batch.box(x+u,y+v,z,w,d,h,mat,ob)
            else:
                batch.box(x+v,y+u,z,d,w,h,mat,ob)
        piece(roof,0,0,3.88,length,2.4,.09,'skylight')
        for s in (-1,1):
            piece(roof,0,1.84*s,3.72,length,1.33,.35,'trim')
            piece(roof,0,2.49*s,3.8,length,.08,.16,'jade')
            piece(roof,0,1.36*s,3.65,length,.08,.08,'light')
        count = math.ceil(length/1.55)
        for j in range(count):
            piece(roof,(j/count-.5)*length,0,3.75,.087,4.7,.13,'shell')
        for u in posts:
            piece(piers,u,0,3.49,.28,4.5,.24,'shell')
            for s in (-1,1):
                piece(piers,u,2.08*s,0,.34,.34,3.55,'limestone','colonnade')
                piece(piers,u,2.08*s,0,.52,.52,.47,'basalt','column foot')
    gallery(-32,-4.25,45.5,False,[-16,-10,-4,2,8,12,20])
    gallery(-10,21,49,True,[-18,-12,-6,0,6,12,18])
    gallery(-36.25,11,3.5,True,[])
    gallery(12,24.75,2.5,False,[])
    gallery(-44.25,-24.5,19.5,True,[-7,-1,5])
    gallery(43,-.75,50.5,False,[-20,-14,-8,-3,5,11,17,20])
    gallery(47.25,22,3.5,True,[])
    gallery(50.25,-23.5,9.5,True,[0])


def landscape():
    g = '04 • Gardens and furnishings'
    bed = Batch(g,'Raised gardens • solid curbs',.045)
    leaves = Batch(g,'Subtropical canopy')
    wood = Batch(g,'Tree trunks and scaffold limbs')
    trim = Batch(g,'Site furniture',.021)

    def tree(x,y,z=0,scale=1):
        h = scale*RNG.uniform(4.7,6.2)
        rad = h*RNG.uniform(.39,.54)
        wood.rod((x,y,z),(x+.11,y,z+h),.205*scale,'bark',9,.1)
        block('tree trunk',x,y,.52*scale,.52*scale,z,z+h)
        tone = RNG.randrange(3)
        for j in range(4):
            a = tau*j/4 + RNG.uniform(-.35,.35)
            dx, dy = rad*.56*cos(a),rad*.56*sin(a)
            limb = (x+dx,y+dy,z+h*RNG.uniform(.83,1.08))
            wood.rod((x,y,z+h*.49),limb,.12*scale,'bark',7,.054)
            leaves.orb(limb,(rad*.74,rad*.68,rad*.63),'leaf'+str(tone+(j%2)),8,5,.165)
        leaves.orb((x,y,z+h*1.22),(rad*.82,rad*.82,rad*.7),'leaf'+str(tone+1),9,5,.14)

    def planter(x,y,w,d,trees=1):
        bed.box(x,y,0,w,d,.52,'shell')
        block('raised planter',x,y,w+.04,d+.04,0,.895)
        bed.box(x,y,.52,w+.04,d+.04,.075,'sand')
        bed.box(x,y,.595,w-.47,d-.47,.08,'soil')
        bed.box(x,y,.675,w-.65,d-.65,.22,'turf')
        for i in range(int((w+d)*.8)):
            u,v = RNG.uniform(-.5,.5)*(w-1.68),RNG.uniform(-.5,.5)*(d-1.68)
            leaves.orb((x+u,y+v,.91),(.72,.7,RNG.uniform(.28,.65)),
                       'leaf'+str(RNG.randrange(4)),7,4,.17)
        for j in range(trees):
            t = (j+.5)/trees-.5
            tree(x+(w*t if w>d else 0),y+(d*t if w<=d else 0),.71,RNG.uniform(.86,1.21))

    for args in [(-14,-10,13,5,2),(-25,1,5,8,1),(-8,13,11,4,2),
                 (30,-6,5,19,3),(31,13,12,5,2),
                 (-31,43,7,16,2),(-74,13,7,42,5),(-52,47,25,6,3),
                 (65,-13,23,5,3),(-14,-45,12,6,2),(15,-45,12,6,2),
                 (32,-50,7,5,1),(64,-51,19,3,2),(-18,-21,13,4,2),
                 (19,-21,12,4,2),(-53,-19,12,3,1),(37,6,3,5,1)]:
        planter(*args)
    for x in range(-125,128,8):
        tree(x,76+RNG.uniform(-1.3,1.3),0,RNG.uniform(.95,1.4))
        if abs(x)>15 and x<111:
            tree(x,-72+RNG.uniform(-1,1),0,.93)
    for y in range(-57,65,8):
        tree(-108,y,0,1.1)
        tree(-121,y+2,0,1.34)
        if abs(y)>8:
            tree(108,y)
    # Reflection basin with inset coping, raised spillways and concentric ripples.
    pool = Batch(g,'Reflecting pool • no traverse',.025)
    pool.box(14,-3,0,18,26,.13,'basalt')
    block('water basin',14,-3,18,26,0,.29)
    pool.box(14,-3,.13,17.42,25.42,.085,'water')
    for s in (-1,1):
        pool.box(14+8.83*s,-3,.13,.34,26,.16,'trim')
        pool.box(14,-3+12.83*s,.13,17.32,.34,.16,'trim')
    ripple = Batch(g,'Water • ripple lines')
    for y in (-11,-3,5):
        pool.box(16,y,.18,2.6,2.6,.27,'steel')
        pool.box(16,y,.45,2.3,2.3,.08,'water')
        for r in (2.15,2.45,2.87):
            ripple.ring(16,y,.215,r,.015,'foam',52,5)
        for i in (-.65,0,.65):
            ripple.rod((16,y+i,.5),(16,y+i,1.07-abs(i)*.33),.052,'foam',10,.017)
    for s in (-1,1):
        # Symmetric viewing decks. 450 mm rise, three risers and a 1:16 ramp.
        x = 18*s
        trim.box(x,-33,0,10,7,.45,'sand')
        for j in range(3):
            trim.box(x,-28.5-.4*j,0,5,.4,.15*(j+1),'stone')
        trim.box(9.4*s,-33,-.025,7.2,3,.25,'stone',rise=(s*.45,0))
        RAMPS.append(dict(start=[s*5.8,-33,0],end=[s*13,-33,.45],width_m=3))
        for side in (-1,1):
            yy = -33+side*1.43
            for j in range(5):
                xx,zz = s*(5.8+1.8*j),.1125*j
                trim.rod((xx,yy,zz),(xx,yy,zz+.91),.034,'steel')
                block('handrail',xx,yy,.08,.08,zz,zz+.91)
            trim.rod((s*5.8,yy,.9),(s*13,yy,1.35),.045,'steel')
        for y in (-48,-39,-29,-18):
            for x0 in (2.9,4):
                xx = x0*s
                trim.rod((xx,y,0),(xx,y,.65),.116,'steel',12)
                trim.rod((xx,y,.52),(xx,y,.6),.122,'light',12)
                block('bollard',xx,y,.25,.25,0,.65)
    for x,y,z in [(-14,-6.75,0),(-9,10.3,0),(29,9.65,0),(-18,-35,.45),
                  (18,-35,.45),(18,-17.1,0),(-17,-17.95,0)]:
        for s in (-1,1):
            trim.box(x+s*1.36,y,z,.19,.57,.43,'steel','bench foot')
        for j in range(5):
            trim.box(x,y-.28+j*.14,z+.43,3.6,.12,.083,'timber')
        block('bench',x,y,3.65,.74,z,z+.53)
    for x,y in [(s*7,y) for s in (-1,1) for y in (-49,-26)]+[
            (-20,-4),(26,-12),(26,7),(-21,17),(-36,3),(38,-16),(37,18)]:
        trim.rod((x,y,0),(x,y,4.12),.092,'steel',10,.064)
        trim.rod((x,y,4),(x,y,4.12),.43,'steel',16)
        trim.rod((x,y,3.96),(x,y,4),.39,'light',16)
        block('lamp post',x,y,.22,.22,0,4.12)
    for x,y,label in [(-5.7,-13,'01   /   PLAZA'),(-28,6,'02   /   A'),(6,17,'03   /   R')]:
        trim.box(x,y,0,1.5,.22,2.38,'ink','wayfinding')
        trim.box(x,y,2.38,1.5,.22,.14,'jade')
        sign(g,label,label,(x,y-.12,1.8),(0,-1),1.31,.24)
        for j in range(4):
            trim.box(x-.17,y-.115,1.2-j*.16,.89-j*.1,.015,.027,'stone')


def graph():
    def node(name,x,y,z=0):
        assert name not in NODES
        NODES[name] = (x,y,z)
        return name

    def chain(kind, *names):
        for a,b in zip(names,names[1:]):
            EDGES.append(dict(u=a,v=b,surface=kind,
                              length_m=round(dist(NODES[a],NODES[b]),5),
                              step_free=kind!='steps'))

    for building_record in BUILDINGS:
        key = building_record['id']
        node('door_'+key,*building_record['entrance_m'])
        node('lobby_'+key,*building_record['lobby_m'])
        chain('lobby','door_'+key,'lobby_'+key)
    chain('ring road',node('south',0,-60,ROAD),node('SW',-97,-60,ROAD),
          node('NW',-97,63,ROAD),node('NE',97,63,ROAD),node('east',97,0,ROAD),
          node('SE',97,-60,ROAD),'south')
    chain('access',node('gate',0,-79,ROAD),node('gate_apron',0,-65,ROAD))
    chain('crosswalk','gate_apron','south',node('south_cut',0,-55,ROAD))
    chain('ramp','south_cut',node('south_walk',0,-52))
    chain('plaza','south_walk',node('decks',0,-33),node('forecourt',0,-25),
          node('Go2',*DOG),node('plaza',0,0),node('turn',-10,0),node('approach',-21,11),
          node('arcade',-32,11))
    chain('covered','arcade','door_A')
    chain('lobby','lobby_A',node('exit_A',-41,13),node('threshold_A',-38,13))
    chain('covered','threshold_A',node('arcade_n',-32,13),node('elbow',-32,21),
          node('north_link',0,21),node('R_porch',12,21),'door_R')
    chain('covered','arcade','arcade_n')
    chain('covered','arcade',node('B_link',-32,-24.5),node('B_porch',-54,-24.5),'door_B')
    chain('plaza','plaza','north_link')
    chain('plaza',node('east_turn',35,-25),node('east_walk',35,0),
          node('C_link',43,0))
    chain('plaza','C_link',node('C_south',43,-7.6),node('carpark',85,-7.6),
          node('east_cut_top',89,0))
    chain('covered','C_link',node('C_porch',43,22),'door_C')
    chain('covered','C_south',node('D_link',43,-23.5),node('D_porch',55,-23.5),'door_D')
    chain('ramp','east_cut_top',node('east_cut',92,0,ROAD))
    chain('crosswalk','east_cut','east',node('east_gate',102,0,ROAD))
    chain('access','east_gate',node('xindong',113,0,ROAD))
    for s,k in ((1,'E'),(-1,'W')):
        chain('plaza','decks',node(k+'foot',5.8*s,-33))
        chain('ramp',k+'foot',node(k+'top',13*s,-33,.45))
        chain('terrace',k+'top',node(k+'deck',18*s,-33,.45),node(k+'stair',18*s,-30.3,.45))
        chain('steps',k+'stair',node(k+'landing',18*s,-27.5))
        chain('plaza',k+'landing',node(k+'join',18*s,-25),'forecourt')
    chain('plaza','Ejoin','east_turn')
    ROUTE.extend('gate gate_apron south south_cut south_walk decks forecourt Go2 plaza turn approach arcade door_A lobby_A exit_A threshold_A arcade_n elbow north_link R_porch door_R'.split())
    for i,name in enumerate(('forecourt','plaza','approach'),1):
        ANCHORS.append(dict(id='GPT-%02d'%i,node=name,position_m=NODES[name]))


def go2():
    """Stylized standing envelope 0.70 long by 0.31 wide by 0.40 m, +Y forward."""
    b = Batch(NAV,'Unitree Go2 • articulated study',.006)
    # Model in the body frame, then translate once to the graph pose.
    b.box(0,0,.255,.185,.485,.116,'carbon')
    b.box(0,-.005,.344,.177,.475,.056,'alloy')
    b.box(0,-.03,.372,.164,.36,.025,'shell')
    b.box(0,-.266,.28,.149,.07,.094,'visor')
    b.box(0,-.303,.336,.132,.009,.013,'led')
    b.box(0,.263,.28,.16,.11,.104,'alloy')
    b.box(0,.318,.29,.143,.033,.078,'visor')
    b.rod((0,.319,.323),(0,.35,.323),.046,'carbon',24)
    b.rod((0,.348,.323),(0,.352,.323),.031,'deepglass',24)
    b.rod((0,-.289,.32),(0,-.35,.29),.014,'tire',10,.009)
    for i in range(9):
        b.box(0,-.153+i*.015,.397,.105,.006,.003,'steel')
    for side in (-1,1):
        x = .12*side
        b.box(.094*side,-.022,.295,.012,.193,.044,'steel')
        b.box(.101*side,-.026,.312,.003,.16,.007,'led')
        for end in (-1,1):
            y = end*.19
            p = side*end
            knee = (x,y+.087+.021*p,.175)
            foot = (x,y-.035*p,.024)
            hip = (x,y,.303)
            b.rod((side*.073,y,.303),(side*.151,y,.303),.052,'carbon',20)
            b.rod(hip,knee,.038,'alloy',14,.026)
            b.rod(knee,foot,.023,'carbon',12,.012)
            b.rod((x+side*.013,knee[1],.176),(x+side*.011,foot[1],.048),.007,'alloy',10)
            for pt,r in ((hip,.042),(knee,.027)):
                b.rod(add(pt,(-side*.027,0,0)),add(pt,(side*.035,0,0)),r,'steel',20)
                b.rod(add(pt,(side*.035,0,0)),add(pt,(side*.036,0,0)),r*.68,'alloy',20)
                b.rod(add(pt,(side*.036,0,0)),add(pt,(side*.037,0,0)),r*.3,'carbon',16)
            b.orb(foot,(.023,.03,.024),'tire',12,7)
    b.verts = [add(p,DOG) for p in b.verts]


def overlay():
    for entry in ANCHORS:
        x,y,z = entry['position_m']
        b = Batch(NAV,entry['id']+' • relocalization')
        b.ring(x,y,z+.105,1.51,.087,'indigo')
        b.ring(x,y,z+.10,1.71,.021,'indigo')
        for i in range(12):
            t = i*tau/12
            b.rod((x+1.26*cos(t),y+1.26*sin(t),z+.105),
                  (x+1.39*cos(t),y+1.39*sin(t),z+.105),.026,'pulse',6)
    go2()


def intersects(a, b, bounds, pad):
    """Exact segment vs inflated XY rectangle, including both endpoints."""
    t0, t1 = 0., 1.
    for i in range(2):
        low, high = bounds[i]-pad, bounds[i+2]+pad
        v = b[i]-a[i]
        if abs(v) < 1e-9:
            if not low <= a[i] <= high:
                return False
        else:
            s,t = sorted(((low-a[i])/v,(high-a[i])/v))
            t0,t1 = max(s,t0),min(t,t1)
            if t0>t1:
                return False
    return True


CLEARANCE = .42


def validate():
    adj = defaultdict(set)
    for batch in BATCHES.values():
        assert len(batch.faces)==len(batch.slots)>0
        assert set(batch.slots).issubset(PALETTE)
        assert all(0 <= min(f) and max(f)<len(batch.verts) for f in batch.faces)
        assert all(math.isfinite(v) for point in batch.verts for v in point)
    for e in EDGES:
        u,v = e['u'], e['v']
        a,b = NODES[u],NODES[v]
        assert e['length_m']>0
        if e['step_free']:
            assert abs(a[2]-b[2])*12 <= dist(a[:2],b[:2])+1e-6
            adj[u].add(v)
            adj[v].add(u)
        for obstacle in BLOCKERS:
            if intersects(a,b,obstacle['bounds_m'],CLEARANCE):
                raise ValueError(f"Blocked edge {u} -> {v}: {obstacle}")
    visited, todo = set(), ['gate']
    while todo:
        u = todo.pop()
        if u not in visited:
            visited.add(u)
            todo.extend(adj[u]-visited)
    assert visited==set(NODES), set(NODES)-visited
    assert all(v in adj[u] for u,v in zip(ROUTE,ROUTE[1:]))
    assert all(a['node'] in ROUTE for a in ANCHORS) and len(ANCHORS)==3
    # Project the subject bounds before spending time rendering. Blender's
    # automatic sensor fit uses the 36 mm horizontal dimension in landscape.
    for key in ('aerial','go2_pov'):
        view = VIEWS[key]
        eye = view['eye']
        forward = unit(add(view['target'],mul(eye,-1)))
        right = unit(cross(forward,(0,0,1)))
        up = cross(right,forward)
        for batch in BATCHES.values():
            if key=='go2_pov' and not batch.name.startswith('Unitree'):
                continue
            for xyz in batch.verts:
                delta = add(xyz,mul(eye,-1))
                dx,dy,dz = (sum(a*b for a,b in zip(delta,axis)) for axis in (right,up,forward))
                width = view['ortho_width_m'] if key=='aerial' else 36*dz/view['lens_mm']
                assert dz>0 and max(abs(dx),abs(dy)*16/9)<.487*width, (key,batch.name,xyz)

    print('Checked %d batches, %d faces, %d obstacles, %d nodes and %d edges.' %
          (len(BATCHES),sum(len(b.faces) for b in BATCHES.values()),len(BLOCKERS),
           len(NODES),len(EDGES)), flush=True)


def manifest():
    return {
        'schema_version':'1.0',
        'site':'深圳清华信息港 / Tsinghua Information Harbor',
        'address':'深圳市南山区松坪山新东路1号',
        'frame':dict(units='metre',handedness='right',axes=['east','north','up'],
                     origin='central plaza finished surface',extent_xy_m=[[-130,-100],[130,100]],
                     approximate_lat_lon_from_brief=[22.5530,113.9471],
                     glb_coordinates='glTF Y-up, (x,y,z) = (east, up, -north)'),
        'provenance':{
            'status':'Procedural approximation. No surveyed coordinates or registration.',
            'assumptions':'Block dimensions, entrances, annex, landscaping and routes are modeled. '
                          'Beihuan is north per brief. A published site description places it south of B.',
            'references':['https://hi-tech.org.cn/aldetail24_420',
                          'https://image.dxhbsz.com/storage/8495/file/20231117/1700184640882623.pdf#page=25',
                          'https://www.unitree.com/go2/']},
        'buildings':BUILDINGS,
        'roads':dict(internal_ring_width_m=10, surface_z_m=ROAD,
                     north='北环大道',east_south='松坪山新东路', main_gate_m=NODES['gate']),
        'ramps':RAMPS,
        'steps':dict(risers=3,rise_m=.15,tread_m=.40,width_m=5,
                     lower_landings_m=[NODES['Elanding'],NODES['Wlanding']]),
        'obstacles':BLOCKERS,
        'obstacle_convention':'Low-level no-go AABBs. bounds_m = xmin,ymin,xmax,ymax. '
                              'Keep out of every XY envelope, including water and planters. '
                              'Vertical ranges describe local blocking elements, not overhead geometry.',
        'waypoint_graph':dict(directed=False,nodes_m=NODES,edges=EDGES,weight='length_m',
                             validated_xy_padding_m=CLEARANCE,
                             note='Point-to-point centre lines. Exclude steps for step-free routing. '
                                  'Landing nodes bound the stair flights. No traffic simulation.'),
        'navigation':dict(collection=NAV,route=ROUTE,route_xyz_m=[NODES[k] for k in ROUTE],
                          length_m=round(sum(dist(NODES[a],NODES[b]) for a,b in zip(ROUTE,ROUTE[1:])),4),
                          anchors=ANCHORS, robot=dict(model='Unitree Go2, stylized',position_m=DOG,
                          forward=[0,1,0],nominal_lwh_m=[.70,.31,.40])),
        'views':VIEWS,
    }


def build():
    site()
    for spec in SCHEDULE:
        building(*spec)
    gate_and_walks()
    landscape()
    graph()
    overlay()
    validate()


# position, aim, horizontal focal length (mm); aerial uses orthographic width (m).
VIEWS = {
    'aerial':dict(eye=[68,-310,252],target=[0,0,2],ortho_width_m=322),
    'plaza':dict(eye=[26,-24,9],target=[-17,14,10.7],lens_mm=22),
    'go2_pov':dict(eye=[.52,-9.38,.53],target=[-.16,-7.75,.30],lens_mm=29),
}


def linear(hex_color):
    def srgb(c):
        return c/12.92 if c<=.04045 else ((c+.055)/1.055)**2.4
    return tuple(srgb(c/255.) for c in bytes.fromhex(hex_color))+(1.,)


def make_material(name, color, rough, metal=0, transmission=0, emission=0):
    mat = bpy.data.materials.new(name)
    mat.diffuse_color = linear(color)
    if mat.node_tree is None:
        mat.use_nodes = True
    p = next(node for node in mat.node_tree.nodes if node.type=='BSDF_PRINCIPLED')
    p.inputs['Base Color'].default_value = mat.diffuse_color
    p.inputs['Roughness'].default_value = rough
    p.inputs['Metallic'].default_value = metal
    if transmission:
        p.inputs['Transmission Weight'].default_value = transmission
        p.inputs['IOR'].default_value = 1.46
    if emission:
        p.inputs['Emission Color'].default_value = mat.diffuse_color
        p.inputs['Emission Strength'].default_value = emission
    return mat


class Model:
    def __init__(self,scene):
        self.scene = scene
        self.groups = {}
        self.materials = {key:make_material(key,*spec) for key,spec in PALETTE.items()}
        self.export_objects = []

    def link(self, group, name, data, export=True):
        if group not in self.groups:
            col = bpy.data.collections.new(group)
            self.scene.collection.children.link(col)
            self.groups[group] = col
        obj = bpy.data.objects.new(name,data)
        self.groups[group].objects.link(obj)
        obj['semantic_collection'] = group
        obj['visualization_only'] = group==NAV
        if export:
            self.export_objects.append(obj)
        return obj

    def mesh(self,batch):
        mesh = bpy.data.meshes.new(batch.name)
        origin = DOG if batch.name.startswith('Unitree') else (0,0,0)
        verts = batch.verts if origin==(0,0,0) else [add(p,mul(origin,-1)) for p in batch.verts]
        mesh.from_pydata(verts,[],batch.faces)
        lookup = {}
        for key in dict.fromkeys(batch.slots):
            lookup[key] = len(lookup)
            mesh.materials.append(self.materials[key])
        mesh.polygons.foreach_set('material_index',[lookup[k] for k in batch.slots])
        mesh.update()
        obj = self.link(batch.group,batch.name,mesh)
        obj.location = origin
        if batch.name.startswith('Raised gardens'):
            obj['collision'] = 'solid'
        if batch.bevel:
            mod = obj.modifiers.new('Edge highlights','BEVEL')
            mod.width = batch.bevel
            mod.segments = 2
            mod.limit_method = 'ANGLE'
            mod.harden_normals = True
        return obj

    def wayfinding(self):
        # Bake optional local Chinese type to meshes so the saved scene is portable.
        font = None
        for filename in ('/System/Library/Fonts/STHeiti Medium.ttc',
                         '/System/Library/Fonts/Hiragino Sans GB.ttc',
                         '/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc',
                         'C:/Windows/Fonts/msyh.ttc'):
            if Path(filename).is_file():
                try:
                    font = bpy.data.fonts.load(filename)
                    break
                except RuntimeError:
                    continue
        for group,title,alt,pos,normal,width,height,mat in SIGNS:
            text = bpy.data.curves.new('Lettering','FONT')
            text.align_x = 'CENTER'
            text.align_y = 'CENTER'
            text.extrude = .009
            text.resolution_u = 5
            text.body = title if font else alt
            if font:
                text.font = font
            obj = self.link(group,'Sign • '+title,text)
            bpy.context.view_layer.update()
            mesh = bpy.data.meshes.new_from_object(obj.evaluated_get(bpy.context.evaluated_depsgraph_get()))
            if not mesh.vertices:
                raise RuntimeError('No font outlines for '+title)
            # Preserve native glyph aspect ratio and centre on the mounting panel.
            size = [max(v.co[i] for v in mesh.vertices)-min(v.co[i] for v in mesh.vertices)
                    for i in (0,1)]
            scale = min(width/max(size[0],.001),height/max(size[1],.001))
            self.export_objects.pop()
            bpy.data.objects.remove(obj,do_unlink=True)
            bpy.data.curves.remove(text)
            obj = self.link(group,'Sign • '+title,mesh)
            obj.scale = (scale,scale,min(scale,1.7))
            obj.rotation_euler = (pi/2,0,math.atan2(normal[0],-normal[1]))
            obj.location = pos
            obj.data.materials.append(self.materials[mat])
        if font and font.users==0:
            bpy.data.fonts.remove(font)

    def path(self):
        # Elliptic section with a narrow footprint near the feet. Preserve an
        # editable POLY spline in the blend, bake a temporary copy for glTF.
        data = bpy.data.curves.new('Planned centre line','CURVE')
        data.dimensions = '3D'
        data.resolution_u = 1
        data.bevel_depth = .185
        data.bevel_resolution = 4
        data.use_fill_caps = True
        data.twist_mode = 'Z_UP'
        obj = self.link(NAV,'Gate → Plaza → A → Research',data,False)
        obj.scale.z = .31
        if hasattr(obj,'visible_shadow'):
            obj.visible_shadow = False
        data.materials.append(self.materials['path'])
        pts = []
        for name in ROUTE:
            x,y,z = NODES[name]
            if name=='Go2':
                pts.extend([(x,y-2,z,1),(x,y-.65,z,.21),(x,y,z,.21),
                            (x,y+.65,z,.21),(x,y+2,z,1)])
            else:
                pts.append((x,y,z,1))
        s = data.splines.new('POLY')
        s.points.add(len(pts)-1)
        for point,(x,y,z,r) in zip(s.points,pts):
            point.co = (x,y,(z+.084)/obj.scale.z,1)
            point.radius = r
        self.route_object = obj
        obj['waypoints'] = ' > '.join(ROUTE)

    def export(self, dest):
        if not hasattr(bpy.ops.export_scene,'gltf'):
            raise RuntimeError('Blender glTF 2.0 exporter unavailable')
        bpy.context.view_layer.update()
        obj = self.route_object
        mesh = bpy.data.meshes.new_from_object(obj.evaluated_get(bpy.context.evaluated_depsgraph_get()))
        temp = self.link(NAV,'Planned path',mesh,False)
        temp.matrix_world = obj.matrix_world.copy()
        try:
            bpy.ops.object.select_all(action='DESELECT')
            for item in self.export_objects+[temp]:
                item.select_set(True)
            result = bpy.ops.export_scene.gltf(filepath=str(dest),export_format='GLB',
                       use_selection=True,export_apply=True,export_yup=True,export_extras=True,
                       export_materials='EXPORT',export_cameras=False,export_lights=False)
            if 'FINISHED' not in result:
                raise RuntimeError('GLB export did not finish')
        finally:
            bpy.data.objects.remove(temp,do_unlink=True)
            bpy.data.meshes.remove(mesh)
            bpy.ops.object.select_all(action='DESELECT')
        with dest.open('rb') as f:
            assert f.read(4)==b'glTF' and int.from_bytes(f.read(4),'little')==2
            assert int.from_bytes(f.read(4),'little')==dest.stat().st_size
            size = int.from_bytes(f.read(4),'little')
            assert f.read(4)==b'JSON'
            doc = json.loads(f.read(size))
            names = {n.get('name') for n in doc['nodes']}
            assert 'Planned path' in names and all(b in names for b in BATCHES)


def setup_render(model):
    scene = model.scene
    scene.render.engine = 'CYCLES'
    scene.cycles.device = 'CPU'
    scene.cycles.samples = max(1,int(os.environ.get('HARBOR_SAMPLES','14')))
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = .055
    scene.cycles.use_denoising = True
    scene.cycles.max_bounces = 5
    scene.cycles.diffuse_bounces = 2
    scene.cycles.glossy_bounces = 2
    scene.cycles.transmission_bounces = 4
    scene.cycles.sample_clamp_indirect = 3
    scene.render.resolution_x = 1600
    scene.render.resolution_y = 900
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = 'PNG'
    scene.render.image_settings.color_mode = 'RGB'
    scene.render.film_transparent = False
    scene.view_settings.view_transform = 'AgX'
    try:
        scene.view_settings.look = 'AgX - Medium High Contrast'
    except (TypeError,ValueError):
        pass
    world = bpy.data.worlds.new('Pearl daylight')
    scene.world = world
    if world.node_tree is None:
        world.use_nodes = True
    nodes, links = world.node_tree.nodes, world.node_tree.links
    bg = next(n for n in nodes if n.type=='BACKGROUND')
    # Independent backdrop value keeps the model base legible at the edges.
    lightpath = nodes.new('ShaderNodeLightPath')
    mix = nodes.new('ShaderNodeMixRGB')
    mix.inputs[1].default_value = (.69,.82,1,1)
    mix.inputs[2].default_value = (1.95,2.26,2.56,1)
    links.new(lightpath.outputs['Is Camera Ray'],mix.inputs[0])
    links.new(mix.outputs[0],bg.inputs['Color'])
    bg.inputs['Strength'].default_value = .88
    lamp = bpy.data.lights.new('Late morning','SUN')
    lamp.energy = 3.45
    lamp.color = (1,.895,.76)
    lamp.angle = math.radians(6)
    sun = model.link('05 • Editorial','Southeast daylight',lamp,False)
    sun.location = (72,-94,128)
    sun.rotation_euler = (-sun.location).to_track_quat('-Z','Y').to_euler()
    cameras = {}
    for key,view in VIEWS.items():
        data = bpy.data.cameras.new(key)
        cam = model.link('05 • Editorial','View • '+key,data,False)
        cam.location = view['eye']
        cam.rotation_euler = (Vector(view['target'])-cam.location).to_track_quat('-Z','Y').to_euler()
        data.clip_start = .03 if key=='go2_pov' else .2
        data.clip_end = 1200
        if 'ortho_width_m' in view:
            data.type = 'ORTHO'
            data.ortho_scale = view['ortho_width_m']
        else:
            data.lens = view['lens_mm']
        cameras[key] = cam
    scene.camera = cameras['aerial']
    return cameras


def run_blender(record):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.name = 'Twin as Policy • 清华信息港'
    scene.unit_settings.system = 'METRIC'
    scene.unit_settings.scale_length = 1.
    scene.unit_settings.length_unit = 'METERS'
    scene['frame'] = 'Local ENU • origin at Central Plaza • approximate reconstruction'
    scene['manifest'] = 'campus_manifest.json'
    model = Model(scene)
    for batch in BATCHES.values():
        model.mesh(batch)
    model.wayfinding()
    model.path()
    cameras = setup_render(model)
    bpy.context.view_layer.update()
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type=='VIEW_3D':
                area.spaces.active.clip_end = 1800
                area.spaces.active.region_3d.view_distance = 250
                area.spaces.active.region_3d.view_perspective = 'CAMERA'
                area.spaces.active.overlay.show_overlays = False
                area.spaces.active.shading.color_type = 'MATERIAL'
    bpy.context.preferences.filepaths.save_version = 0
    scene.render.filepath = '//render_aerial.png'
    blend = OUT/'tsinghua_info_harbor.blend'
    if 'FINISHED' not in bpy.ops.wm.save_as_mainfile(filepath=str(blend)):
        raise RuntimeError('Scene save failed')
    assert blend.stat().st_size > 1024
    path = OUT/'campus_manifest.json'
    path.write_text(record,encoding='utf-8')
    json.loads(path.read_text(encoding='utf-8'))
    model.export(OUT/'tsinghua_info_harbor.glb')
    for key,cam in cameras.items():
        scene.camera = cam
        dest = OUT/('render_'+key+'.png')
        scene.render.filepath = str(dest)
        if 'FINISHED' not in bpy.ops.render.render(write_still=True):
            raise RuntimeError('Render failed: '+key)
        with dest.open('rb') as f:
            header = f.read(24)
            assert header[:8]==b'\x89PNG\r\n\x1a\n'
            assert tuple(int.from_bytes(header[i:i+4],'big') for i in (16,20))==(1600,900)
    print('Verified campus outputs in',OUT,flush=True)


if __name__ == '__main__':
    build()
    payload = json.dumps(manifest(),indent=2,ensure_ascii=False,allow_nan=False)+'\n'
    if '--check' not in sys.argv:
        import bpy
        from mathutils import Vector
        run_blender(payload)
