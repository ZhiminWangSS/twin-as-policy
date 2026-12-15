"""深圳清华信息港 | GCJ-02 / local metric reconstruction, Blender 5.3.1.
Run /opt/homebrew/bin/blender --factory-startup -b --python reconstruct_tsinghua_harbor.py
The graph follows visual events. Interior dimensions and heights are estimates.
The site drawing frame centres on the roundabout and is rotated into true
map axes exactly once, before mesh creation. Source photos are never textures.
"""
import json
import math
import os
import random
import sys
from pathlib import Path
from math import cos, sin, pi, tau, sqrt, dist

OUT = Path(__file__).resolve().parent
NAV = 'Navigation_Twin'
RNG = random.Random(1139471)
BATCHES = {}
SIGNS = []
NODES = {}
EDGES = []
ROUTE = []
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

    def box(self, x, y, z, w, d, h, mat, rise=(0, 0)):
        """Bottom z, centred XY. Optional full-span rise of upper plane in X/Y."""
        assert min(w, d, h) > 0 and h > (abs(rise[0])+abs(rise[1]))/2
        pts = [(x+i*w/2, y+j*d/2, z+k*(h+(i*rise[0]+j*rise[1])/2))
               for k in (0, 1) for i, j in ((-1,-1),(1,-1),(1,1),(-1,1))]
        self.solid(pts, [(3,2,1,0),(4,5,6,7),(0,1,5,4),(1,2,6,5),
                         (2,3,7,6),(3,0,4,7)], mat)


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
    b.verts = [add((-p[1],p[0],p[2]),DOG) for p in b.verts]


CAL = json.loads((OUT/'amap_ref/amap_geo_calibration.json').read_text())
S = CAL['meters_per_pixel']
Z = 2**CAL['zoom']
U = ((CAL['center_lon_gcj02']+180)*Z/360-CAL['tile_x_range'][0])*256
V = ((1-math.asinh(math.tan(math.radians(CAL['center_lat_gcj02'])))/pi)*Z/2-CAL['tile_y_range'][0])*256
A = -math.atan(.04)
C,D = cos(A),sin(A)
def enu(p):
    x,y,*z=p
    return (S*(630-U)+C*x-D*y,S*(V-457)+D*x+C*y,*z)
def uv(x,y):
    a,b=(x-630)*S,(457-y)*S
    return (C*a+D*b,-D*a+C*b)
def px(p):
    x,y=p[:2]
    return U+x/S,V-y/S
def rot(p,a):
    x,y=p
    return x*cos(a)-y*sin(a),x*sin(a)+y*cos(a)
def at(p,r,t):
    return p[0]+r*cos(t),p[1]+r*sin(t)
def mix(a,b,f):
    return tuple(i+(j-i)*f for i,j in zip(a,b))
def pairs(points):
    return zip(points,points[1:])
def rect(x,y,w,d):
    return [(x-w/2,y-d/2),(x+w/2,y-d/2),(x+w/2,y+d/2),(x-w/2,y+d/2)]
def prism(b,ps,z,h,m):
    n=len(ps)
    if sum(x*v-y*u for (x,y),(u,v) in pairs(ps+[ps[0]]))<0: ps=ps[::-1]
    b.solid([(x,y,k) for k in (z,z+h) for x,y in ps],
            [tuple(reversed(range(n))),tuple(range(n,n*2))]+[(i,(i+1)%n,(i+1)%n+n,i+n) for i in range(n)],m)
def strip(b,a,c,w,z,h,m):
    l=dist(a,c)
    x,y=(a[1]-c[1])*w/(2*l),(c[0]-a[0])*w/(2*l)
    prism(b,[add(p,(i*x,i*y)) for p,i in [(a,-1),(c,-1),(c,1),(a,1)]],z,h,m)
def line(b,ps,w,z,h,m):
    for i,(a,c) in enumerate(pairs(ps)):strip(b,a,c,w,z,h+.0007*(i%2),m)
    for x,y in ps[1:-1]:b.rod((x,y,z),(x,y,z+h+.002),w/2,m,16)
def arc(p,r,t1=0,t2=tau,n=96):
    return [at(p,r,t1+(t2-t1)*i/n) for i in range(n+1)]
def post(b,x,y,z,r,h,m,n=12):
    b.rod((x,y,z),(x,y,z+h),r,m,n)
def grid(b,x0,x1,y0,y1,z,step,mat,w=.018):
    for i in range(1,math.ceil((x1-x0)/step)):
        b.box(x0+i*step,(y0+y1)/2,z,w,y1-y0,.002,mat)
    for j in range(1,math.ceil((y1-y0)/step)):
        b.box((x0+x1)/2,y0+j*step,z,x1-x0,w,.0025,mat)
def wall(b,x0,x1,y0,y1,z,top,m):
    b.box((x0+x1)/2,(y0+y1)/2,z,x1-x0,y1-y0,top-z,m)
def footprint(name,ps,h,floors,source='z18 vector + satellite'):
    world=list(map(enu,ps))
    BUILDINGS.append(dict(name=name,footprint_m=world,z18_px=list(map(px,world)),height_estimate_m=h,
                          storeys_estimate=floors,source=source))
BUILDINGS=[]
DOG=(54.3,.42,.01)
ARCH='01  科研楼  |  West front'
IN='02  Walkthrough  |  L01–L03'
PARK='03  主题园区  |  Gardens'
ROAD='04  Streets  |  北2门'
SITE='05  园区  |  Urban fabric'
PALETTE.update({
 'wall':('F3EDE4',.63),'blush':('CD9F94',.62),'reveal':('65605D',.69),
 'portal':('373C40',.33,.14),'tile':('837F79',.61),'mortar':('908D88',.8),
 'marble':('E2DCD1',.2),'silver':('CFD2D1',.32,.52),'black':('252528',.62),
 'window':('628295',.15,.42),'pane':('455766',.17,.36),'bright':('A8BDCB',.13,.4),
 'reflect':('759AA8',.028,.72,.08),'clear':('E5F6F5',.034,.025,.97),
 'shade':('2D4349',.17,.35),'mat':('434547',.92),'blue':('2364A6',.38,.27),
 'red':('BD342B',.52),'ochre':('DAAC68',.72),'clay':('B36F56',.84),
 'brick':('A38972',.8),'turf':('8D9D52',.97),'leaf0':('2E522E',.8),
 'leaf1':('426A32',.8),'leaf2':('648A37',.83),'leaf3':('90AD47',.85),
 'asphalt':('52535A',.95),'pavers':('BDBFC0',.86),'joint':('73767A',.77),
 'stone':('BBB9B3',.85),'granite':('60615F',.6),'yellow':('F5C34D',.62),
 'violet':('663E74',.57),'roof':('DAD2BD',.9),'bark':('6A5340',.92),'concrete':('AAA79C',.9),
 'path':('00CFED',.3,.26,0,1.95),'halo':('FFF3D1',.23,0,0,6)})
def fenestrate(b,p,q,z,h,n,m='wall',balcony=False,detail=False):
    # CCW polygon. Outward normal is clockwise from the tangent.
    L=dist(p,q)
    t=((q[0]-p[0])/L,(q[1]-p[1])/L)
    v=t[1],-t[0]
    def band(start,end,off,depth,base,height,mat):
        a=add(add(p,mul(t,start)),mul(v,off))
        strip(b,a,add(a,mul(t,end-start)),depth,base,height,mat)
    dz=h/n
    count=max(2,round(L/(1.22 if detail else 1.8)))
    for j in range(n):
        base=z+j*dz
        wh=dz*.475
        band(0,L,.13,.33,base,dz-wh,m)
        band(0,L,.23,.25,base+dz-wh-.08,.09,'silver')
        band(0,L,.07,.11,base+dz-wh,wh,'pane')
        for i in range(count):
            a,c=L*i/count,L*(i+1)/count
            if RNG.random()<.72:
                band(a,c,.13,.02,base+dz-wh,wh,RNG.choice(['window','window','bright','pane']))
            band(a-.025,a+.025,.167,.095,base+dz-wh,wh,'silver')
            if detail and RNG.random()<.055:
                band(a,c,.29,.24,base+dz-wh+.05,wh*.66,'shade')
        if detail:band(0,L,.174,.05,base+dz-.43,.045,'silver')
        if balcony:
            end=min(12,L*.26)
            band(0,end,1.18,2.44,base,.29,m)
            band(0,end,.36,.04,base+.29,dz-.29,'reveal')
            for k in (.34,.78,1.12):band(0,end,2.36,.06,base+k,.078,'trim')
            for i in range(9):band(i*end/8-.03,i*end/8+.03,2.36,.06,base,.13+1,'trim')
def rooftop(b,ps,h):
    prism(b,ps,h-.23,.265,'roof')
    for a,c in pairs(ps+[ps[0]]): strip(b,a,c,.26,h,.74,'wall')
def vents(b,x,y,z,n=3):
    for i in range(n):
        a=x+i*2.6
        b.box(a,y,z,2.24,3.4,1.3,'duct')
        for k in (-.79,.79):
            post(b,a,y+k,z+1.3,.67,.1,'steel',16)
            post(b,a,y+k,z+1.4,.2,.06,'duct')
def slab(name,ps,h,n,pink=False,simple=False):
    b=Batch(SITE,name)
    footprint(name,ps,h,n)
    prism(b,ps,-.15,h+.15,'reveal')
    for j,(p,q) in enumerate(pairs(ps+[ps[0]])):
        fenestrate(b,p,q,0,h,n,'wall' if pink else 'shell',pink and j==2,not simple)
        if pink:
            strip(b,p,mix(p,q,.082),.81,0,h+.5,'blush')
    rooftop(b,ps,h)
    return b
def context():
    for title,x,w in [('研发楼A座',38,60),('研发楼B座',-47,61)]:
        b=slab(title,rect(x,-56.7,w,21.4),44,12,True)
        for j in range(2):
            b.box(x+(-1)**j*18,-56.7,44,7,11,3.5,'shell')
            vents(b,x-11,-61+j*8,44,9)
        for y in [-66,-47]:
            b.box(x,y,44,w,1.2,1.9,'wall')
    b=slab('研发楼 • 连接体',rect(-4.25,-55.5,23.5,15),12,3)
    b.box(-4,-55,12,20,10,.5,'skyglass')
    slab('西南翼',rect(-70,-33.5,15,23.6),16,4,False,True)
    for label,x,y,w,d,h in [('西区 • 北',-56,61,50,15,24),('西区 • 西',-74,33,14,41,24),
                              ('西区 • 中庭南',-48,17,38,21,10),('西区 • 东',-36,40,11,26,19)]:
        b=slab(label,rect(x,y,w,d),h,round(h/3.6),False,True)
        vents(b,x-4,y,h,3)
    b=slab('科研楼 • 南翼',[(94,-68),(165,-68),(165,-56),(157,-42),(112,-42),(112,-35),(94,-35)],36,10,True,True)
    vents(b,103,-52,36,5)
    b.box(103,-44,36,8,10,3,'wall')
    slab('科研楼 • 东翼',[(112,-12),(141,-12),(129,1),(112,26)],16,4,False,True)
    # Surrounding streets and low-detail context blocks read in the same image frame.
    b=Batch(SITE,'Surrounding blocks • indicative roofs')
    for u,v,w,d,h in [(561,233,108,19,19),(561,181,110,20,18),(563,130,114,18,18),
        (471,189,37,115,21),(804,269,78,43,22),(850,295,75,43,25),(856,165,89,44,25),
        (884,215,24,54,25),(978,205,60,197,28),(992,440,81,170,26),(338,400,70,210,25),
        (328,230,87,45,28),(309,539,130,46,27),(650,852,116,45,24),(904,850,125,50,28)]:
        x,y=uv(u,v)
        ps=rect(x,y,w*S,d*S)
        prism(b,ps,-.5,h+.5,'wall')
        for a,c in pairs(ps+[ps[0]]):
            for j in range(2,h,4):strip(b,a,c,.13,j,1.95,'pane')
        rooftop(b,ps,h)
        vents(b,x-3,y,h)
    for x,h in [(114,112),(171,130)]:
        b.box(x,-235,0,38,36,h,'window')
        for i in range(30):b.box(x-18+i*1.24,-217,0,.14,.26,h,'skyglass')
    b.box(142,-235,89,56,17,9,'glass')


F=.42
L=F+8.4
def pot(b,x,y,z,s=.36):
    b.rod((x,y,z),(x,y,z+s*1.4),s*.75,'trim',16,s)
    for j in range(10):
        a=j*tau/10
        b.orb((*at((x,y),s*.65,a),z+s*(1.7+RNG.random()*.7)),(s*.64,s*.64,s*.69),'leaf'+str(j%3),6,4,.16)
def westwall(b,x,y0,y1,z0,z1,m):
    b.box(x,(y0+y1)/2,z0,.1,y1-y0,z1-z0,m)
def glazing(b,x,y0,y1,z0,z1,n,k,clear=False):
    for j in range(n):
        y=y0+(y1-y0)*j/n
        w=(y1-y0)/n
        westwall(b,x,y,y+w,z0,z1,'clear' if clear else 'reflect')
        b.box(x-.09,y,z0,.19,.063,z1-z0,'shade' if clear else 'silver')
        for l in range(1,k):
            z=z0+l*(z1-z0)/k
            if clear:
                for i in (-1,1):
                    b.rod((x-.13,y+i*.105,z),(x-.22,y+i*.105,z),.04,'silver',7)
    for j in range(k+1):
        b.box(x-.07,(y0+y1)/2,z0+j*(z1-z0)/k,.14,y1-y0,.052,'shade' if clear else 'silver')
def research():
    b=Batch(ARCH,'科研楼 • north bar and east return')
    ps=[(79,-6),(94,-6),(94,-35),(112,-35),(112,26),(102,40),(79,40)]
    footprint('科研楼 • 主体',ps,40,11)
    prism(b,ps,12.6,27.4,'reveal')
    rooftop(b,ps,40)
    for j,(p,q) in enumerate(pairs(ps+[ps[0]])):
        fenestrate(b,p,q,12.6,27.4,8,'wall',j==0,True)
        if j not in (0,1,6):
            strip(b,p,q,.28,0,12.6,'reveal')
            fenestrate(b,p,q,0,12.6,3,'wall')
    fenestrate(b,(94,-17),(94,-35),0,12.6,3,'wall')
    b.box(94,-32,0,.85,4.5,40.3,'blush')
    b.box(79,38.8,0,.98,2.4,40.35,'wall')
    b.box(79,16.9,40,1,44,1.4,'wall')
    vents(b,84,15,40,7)
    vents(b,99,-18,40,4)
    b.box(97,28,40,9,11,3.1,'shell')
    b.box(105,-4,40,7,9,3.8,'wall')
    # Granite portal faces west. Return wall over the oval side entrance.
    b=Batch(ARCH,'Granite portal • 力合展厅')
    for a,c in [(3,7.5),(35,40)]:
        b.box(79,(a+c)/2,0,1,c-a,10,'granite')
        grid_face(b,78.49,a,c,.4,10)
    b.box(79,21.5,8.35,1,28,1.65,'granite')
    grid_face(b,78.49,7.5,35,8.35,10)
    glazing(b,79.35,7.5,35,F,8.36,20,6)
    glazing(b,79.23,3,40,10,12.6,30,2)
    b.box(79,21.5,12.52,2.05,37,.55,'wall')
    b.box(80.7,21,0,.2,36,8.45,'shade')
    y0=15.1
    # Cut off the foot of the white lenticular surround at finished floor level.
    def egg(angle,outer,x):
        w,h=(3.63,1.98) if outer else (1.92,1.62)
        return (x,y0+w*cos(angle),max(F,F+1.25+h*sin(angle)))
    for i in range(80):
        a,c=i*tau/80,(i+1)*tau/80
        if sin(a)<-.79 and sin(c)<-.79:continue
        rings=[]
        for t in [a,c]:
            rings+= [egg(t,True,79.26),egg(t,True,78.08),egg(t,False,78.08),egg(t,False,79.23)]
        b.solid(rings,[(0,4,5,1),(1,5,6,2),(2,6,7,3),(3,7,4,0)],'trim')
    rim=arc((0,0),1,-.76,pi+.76,48)
    for (y,z),(yy,zz) in pairs(rim):
        b.rod((78.17,y0+1.91*y,F+1.25+1.61*z),(78.17,y0+1.91*yy,F+1.25+1.61*zz),.075,'stone',8)
    b.box(79.15,y0,F,.12,4.15,2.95,'visor')
    b.box(79.03,y0,F,.13,1.65,2.6,'black')
    for y in (y0-2.65,y0+2.65):
        for i in range(4):
            b.box(78.044,y,F+1.12+i*.133,.027,.36 if i<3 else .52,.028,'granite')
    b.box(79.04,y0+.6,F+.2,.22,.055,2.25,'steel')
    sign(ARCH,'力合数智物联生态馆','AI-IoT', (79.01,y0+1,4.53),(-1,0),6,.51,'trim')
    sign(ARCH,'AI-IoT Ecosystem Hall','AI-IoT', (79.01,y0-3.6,4.47),(-1,0),3,.24,'trim')
    # Projecting atrium encloses three levels below a space frame.
    footprint('科研楼 • 玻璃中庭',rect(85,-7,18,20),13,3,'plaza edge + frames 11, 19, 52')
    b=Batch(ARCH,'Atrium • spider glazing and layered threshold')
    for a,c in [(-17,-10.5),(-3.5,3)]:glazing(b,76,a,c,F,12.9,5,7,True)
    glazing(b,76,-10.5,-3.5,4.45,12.9,5,5,True)
    for y,x1 in [(-17,94),(3,79)]:
        b.box((76+x1)/2,y,F,x1-76,.1,12.5,'clear')
        for i in range(round(x1-76)):
            b.box(76+i,y,F,.075,.145,12.5,'steel')
        for j in range(1,8):b.box((76+x1)/2,y,F+j*1.73,x1-76,.12,.08,'steel')
    for i in range(5):
        w=5.7+i*.56
        x=75.8-i*.13
        m='portal' if i%2==0 else 'granite'
        for k in [-1,1]:b.box(x,-7+k*w/2,F,.5,.34,3.65+i*.33,m)
        b.box(x,-7,F+3.5+i*.33,.5,w,.37,m)
    for y in (-9.2,-4.8):
        b.box(76,y,F,.05,1.02,3.5,'clear')
        b.box(75.94,y,F+1.1,.025,1.02,.09,'silver')
    b.box(75.2,-7,F,.1+3.7,5,.022,'mat')
    for y in (-9.12,-4.88):
        b.box(75.79,y,F,.025,1.24,3.45,'shade')
        b.box(75.75,y,F+1.02,.027,1.24,.055,'silver')
    for i in range(5):pot(b,75.19,2.15-1.06*i,F,.31)
    for y in [-11.93,-2.12]:
        pot(b,74.6,y,F,.7)
        post(b,74.6,y,F,.1,2.4,'bark')
        for j in range(3):b.orb((74.6,y,F+1.52+j*.56),(.85-.17*j,.94-.18*j,.48),'leaf1',12,6,.17)
        for j in range(36):post(b,*at((74.6,y),.94,j*tau/36),F,.062,.42,'trim',6)
    sign(ARCH,'深圳湾  大模型AI生态社区','AI', (75.74,.57,3.65),(-1,0),4.6,.39,'blue')
    for a,c,m in [((2.82,3.37),(2.82,3.98),'blue'),((2.82,3.98),(2.28,3.37),'jade'),((2.28,3.37),(2.28,3.98),'blue')]:
        b.rod((75.7,*a),(75.7,*c),.083,m,6)
    sign(ARCH,'FOUNDATION MODEL AI ECO-HUB','AI', (75.74,.57,3.28),(-1,0),4.5,.19,'blue')
    for j,m in enumerate(['blue','jade','red','steel']):
        b.box(75,-14-j*.56,F,.58,.5,.89,m)
        b.box(75,-14-j*.56,F+.89,.61,.54,.1,'steel')
    b=Batch(ARCH,'Steel canopy • laminated panes')
    b.box(72,-7,7.858,8.25,19.8,.098,'clear')
    for j in range(13):
        y=-16.9+j*1.65
        b.box(72,y,7.49,8.4,.17,.36,'steel')
        if j%3==0:b.rod((68.3,y,7.9),(76,y,10.9),.038,'silver')
    for i in range(9):b.box(67.85+i*1.022,-7,7.46,.16,19.95,.39,'steel')
    b.box(67.8,-7,7.4,.24,20.05,.56,'portal')
    b.box(85,-7,13,18,20,.09,'clear')
    for i in range(10):
        for j in range(11):
            x,y=76+i*1.8,-17+j*1.8
            for k in [-1,1]:
                b.rod((x,y+.9-k*.9,12.96),(x+1.8,y+.9+k*.9,12.96),.023,'silver',6)
            if i%2==0:b.box(x,y+.9,12.55,.18,1.8,.43,'wall')
    for j in range(12):b.box(85,-17+j*1.8,12.86,18,.07,.14,'silver')
def grid_face(b,x,a,c,lo,hi):
    for i in range(1,round((c-a)/1.06)):b.box(x,a+i*1.06,lo,.015,.016,hi-lo,'reveal')
    for i in range(1,round((hi-lo)/.86)):b.box(x,(a+c)/2,lo+i*.86,.015,c-a,.018,'reveal')

def interiors():
    b=Batch(IN,'L01 • marble lobby, runners, lift cabin')
    wall(b,79.36,112,3,40,.03,F,'marble')
    wall(b,76,112,-17,3,.03,F,'marble')
    wall(b,94,112,-35,-17,.03,F,'marble')
    line(b,[(77,-7),(80,-7),(91,0),(100,0)],1.74,F,.012,'mat')
    strip(b,(80,-7),(90,-12),1.5,F,.01,'mat')
    b.box(78.5,-15.15,F,3,2.3,2.7,'ochre')
    b.box(78.5,-13.95,F+1.04,2.75,.14,1.4,'glass')
    b.box(78.5,-13.75,F+.95,3.17,.48,.12,'trim')
    b.box(78.5,-13.73,F+2.3,3.2,.61,.19,'light')
    b.box(78.5,-15.15,F+2.45,3.55,2.82,.4,'trim')
    b.box(77.15,-15.15,F+.95,.38,2.25,1.4,'clear')
    b.box(84,-1.46,F,3.05,1.75,2.15,'trim')
    b.box(84,-1.46,F+2.15,3.11,1.81,.052,'silver')
    for j in range(3):
        b.box(83.3+j*.66,-1.03,F+2.205,.52,.13,.15,'steel')
    for j in range(2):
        b.box(83.8+j*.45,-2.36,F+.37,.22,.035,1.7,'stone')
    sign(IN,'力合','Leaguer',(82.44,-1.46,2.32),(-1,0),1.5,.47,'ink')
    sign(IN,'Leaguer','Leaguer',(82.44,-1.46,1.91),(-1,0),1.6,.29,'ink')
    for i in range(8):strip(b,*arc((85,-9),2.45,pi+.18+i*.16,pi+.34+i*.16,1),.68,F,1+.002*i,'trim')
    for z in (F,L):
        b.box(102.25,0,z,.2,2.42,2.95,'silver')
        for k in (-1,1):
            b.box(101.1,k*1.17,z,2.3,.12,2.95,'silver')
            b.box(99.97,k*.935,z,.14,.46,2.9,'portal')
            b.box(101,k*1.07,z+.91,2.12,.08,.09,'steel')
            pot(b,99.2,k*2.02,z,.36)
        b.box(101.1,0,z+2.9,2.4,2.38,.12,'halo')
        b.box(99.98,0,z+2.3,.28,2.3,.56,'portal')
        sign(IN,'3' if z==L else '1','F',(99.8,0,z+2.58),(-1,0),.2,.25,'light')
        for y in (-5,5):b.box(100,y,z,.22,7.5,3.65,'sand')
    for y in (-10,5):
        b.box(94,y,F,.25,7.5,4.05,'marble')
    b=Batch(IN,'Atrium • galleries and helical stair')
    # Two full turns. Clear centreline, real tread geometry on both flights.
    for z in (F+4.2,L):
        # Tangential landing on the last tread. Leave the rising flight open.
        wall(b,88.9,90.34,-11.64,-10.99,z-.16,z+.004,'stone')
        wall(b,90.3,112,-17,40,z-.34,z,'marble')
        wall(b,81,90.3,3,40,z-.34,z,'marble')
        for y in (-16,-14,-6,-4,-2,0,2):
            pot(b,90.79,y,z,.28)
        for a,c in [(-17,-12),(-10,3)]:
            b.box(90.31,(a+c)/2,z,.073,c-a,1.04,'clear')
            b.box(90.31,(a+c)/2,z+1,.08,c-a,.075,'silver')
        for y in (-16.5,-10.5,-3.5,2.5):b.box(76.36,y,z-4.2,.52,.48,4.2,'wall')
        b.box(76.4,-7,z-.4,.47,20,.42,'wall')
    for j in range(56):
        a,c=tau*j/28,tau*(j+1)/28
        z=F+j*.15
        for r,s,m in [(2.65,2.85,'black'),(2.85,4.21,'stone'),(4.21,4.4,'black')]:
            prism(b,[at((86,-11),u,t) for u,t in [(r,a),(s,a),(s,c),(r,c)]],z-.2,.35,m)
        for r in (2.65,4.4):
            if r>4 and j%28 in (0,27): continue
            p,q=at((86,-11),r,a),at((86,-11),r,c)
            # Sloped white stringer follows the pitch, independent of the treads.
            corners=[(*at((86,-11),radius,angle),z+u+dz)
                     for u in (-.43,.015)
                     for radius,angle,dz in ((r-.062,a,0),(r+.062,a,0),(r+.062,c,.15),(r-.062,c,.15))]
            b.solid(corners,[(3,2,1,0),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)],'trim')
            post(b,*p,z,.037,1.12,'steel')
            strip(b,p,q,.042,z+.15,.88,'clear')
            b.rod((*p,z+1.08),(*q,z+1.23),.057,'silver')
    b=Batch(IN,'L03 • lab suite and corridor')
    for x in (95,97.6):
        for a,c in ([(2,19.1),(20.9,36)] if x==95 else [(2,36)]):
            b.box(x,(a+c)/2,L,.15,c-a,3.71,'trim')
            b.box(x,(a+c)/2,L,.54,c-a,.02,'portal')
    for i in range(6):
        y=4+i*5.4
        b.box(97.51,y,L,.11,1.66,2.58,'ink')
        b.box(97.43,y,L+.06,.07,1.46,2.4,'glass')
    for y in [6,17]:
        b.box(95.16,y,L+.72,.22,.92,1.24,'red')
        b.box(95.17,y,L+1,.24,.68,.68,'trim')
        b.box(97.44,y,L+.22,.22,.57,.2,'jade')
    b.box(96.3,18.5,L+3,2.6,34,.12,'steel')
    for j in range(114):b.box(96.3,1.6+j*.29,L+2.9,2.56,.15,.1,'silver')
    for i in range(15):post(b,96.3,2+i*2.2,L+2.84,.12,.05,'halo')
    wall(b,81.4,94.9,14,32,L,L+.025,'mortar')
    for y in [14,32]:b.box(88,y,L,14,.15,3.75,'trim')
    for y in (16.5,25.5):
        b.box(94.88,y,L,.068,5,3.46,'clear')
        b.box(94.85,y,L+1,.09,5,.82,'skyglass')
    b.box(92,16,L+.32,3.2,.52,.14,'timber')
    for x in [90.6,93.4]:b.box(x,16,L,.18,.44,.35,'timber')
    for x in [84,87,90]:
        for y in [18,24,27]:
            b.box(x,y,L+.74,1.5,.8,.07,'trim')
            for k in (-1,1):b.box(x+k*.6,y,L,.07,.66,.74,'silver')
            b.box(x,y+.24,L+.93,.77,.08,.46,'ink')
            b.box(x,y-.7,L+.4,.5,.48,.1,'steel')
            b.box(x,y-.94,L+.4,.48,.07,.52,'steel')
            post(b,x,y-.7,L,.08,.4,'silver')
    for y in [16,20,24,28]:b.box(86,y,L+3.56,7,.12,.08,'halo')


def hedge(b,p,q,w=.9,h=.73,z=0):
    strip(b,p,q,w*.93,z,h,'leaf1')
    rng=random.Random(str(p))
    if dist(p,q)>4 or z==1:
        for j in range(round(dist(p,q)*6)):
            x,y=mix(p,q,rng.random())
            k=1 if j%2 else -1
            b.orb((x+rng.uniform(-.14,.14),y+k*w*.44,z+h+rng.uniform(-.12,.14)),
                  (.195,.19,.173),'leaf'+str(rng.randrange(1,4)),6,4,.24)
    n=max(1,round(dist(p,q)/.44))
    for i in range(n):
        x,y=mix(p,q,(i+.5)/n)
        b.orb((x,y,z+h),(.47*w,.54*w,.22*w),RNG.choice(['leaf1','leaf2','leaf2','leaf3']),6,4,.19)
def tree(b,x,y,h=8,z=0,palm=False,simple=False):
    r=h*.015
    post(b,x,y,z,r,h*.77,'bark',8)
    if palm:
        for j in range(13):
            a=j*2.4
            u,v=at((x,y),h*.28,a)
            t=z+h*(.78+RNG.random()*.19)
            p=(x,y,z+h*.77)
            q=(u,v,t-.84)
            b.rod(p,q,.07,'leaf1',5,.018)
            for k in range(1,7):
                l=k/7
                m=mix(p,q,l)
                b.orb((m[0],m[1],m[2]+sin(pi*l)*.57),(.43,.43,.19),'leaf'+str((j+k//4)%3),5,3,.21)
        return
    if simple:
        b.orb((x,y,z+h*.77),(h*.34,h*.34,h*.32),'leaf'+str(RNG.randrange(3)),8,5,.23)
        return
    for i in range(6):
        a=i*2.4
        u,v=at((x,y),RNG.uniform(.1,.26)*h,a)
        k=z+h*(.64+i*.045)
        b.rod((x,y,z+h*.32),(u,v,k),r*.65,'bark',6,r*.23)
        b.orb((u,v,k),(h*.22,h*.21,h*.19),'leaf'+str(i%3),8,5,.24)
        for j in range(17):
            px,py=at((u,v),h*RNG.uniform(.14,.245),j*2.4)
            b.orb((px,py,k+h*RNG.uniform(-.1,.17)),(h*.068,h*.072,h*.065),
                  'leaf'+str(RNG.randrange(0,4 if j>16 else 3)),6,4,.31)
def lamp(b,x,y):
    post(b,x,y,0,.099,5.8,'silver')
    b.rod((x,y,5.79),(x+.85,y,6.18),.058,'silver')
    b.box(x+1,y,6.1,1.05,.28,.13,'trim')
    b.box(x+1,y,6.05,.94,.26,.06,'light')
def plaza():
    b=Batch(PARK,'Plaza • honed granite and banded slabs')
    b.box(67,3,-.15,26,58,.1507,'pavers')
    grid(b,54,80,-26,32,.001,1.15,'stone',.017)
    grid(b,54,80,-26,32,.004,6,'joint',.29)
    for y0,y1,x1 in [(-23,-17,80),(-17,3,76),(3,34,79.36)]:
        wall(b,70,x1,y0,y1,0,F,'limestone')
        grid(b,70,x1,y0,y1,F,.9,'stone',.012)
    for y in (-19,-7,6,15.1,24):
        end=76 if y==-7 else 79.33
        b.box((70+end)/2,y,F+.003,end-70,.148,.004,'joint')
    for i in range(3):
        b.box(69.0+i*.4,4,0,.4,54,.14*(i+1),'stone')
        b.box(68.81+i*.4,4,.14*i+.03,.033,54,.059,'granite')
    # Flush end of terrace via side ramp, clear of the approach and garden.
    b.box(73,34,-.1,6,2,.523,'limestone')
    b.box(66.4,33,-.1,7.2,3.8,.31,'stone',rise=(F,0))
    b.box(64,33,-.19,23,7,.193,'pavers')
    for y in [-4.2,4.2]:
        k=1 if y>0 else -1
        for j in range(6):
            b.box(54-j*.44,y+k*7.45,-.04,.45,14.9,.185+j*.145,'granite')
            b.box(54.2-j*.44,y+k*7.45,.121+j*.145,.044,14.9,.027,'stone')
        b.box(52.8,y-k*.31,-.04,3.2,.65,.058,'black')
        b.box(52.8,y-k*.645,0,3.27,.084,.103,'stone')
        b.box(51.758,y,.43,.03,.34,.42,'violet')
        sign(PARK,'小心台阶','Steps',(51.78,y,.68),(1,0),.31,.092,'trim')
        b.box(50.55,y,-.05,2.36,1.45,1.05,'granite')
        hedge(b,(49.8,y),(51.2,y),1,.56,1)
        post(b,50.45,y,1,.075,1.3,'bark')
        b.orb((50.45,y,2.21),(.68,.68,.83),'leaf1',13,9,.11)
        wall(b,33,51.55,min(k*4,k*19),max(k*4,k*19),-.05,.866,'turf')
    wall(b,18,57,-3.87,3.87,-.07,.0024,'pavers')
    grid(b,18,55,-3.5,3.5,.005,1.25,'stone')
    for i in range(7):b.box(22+5*i,0,.007,.16,7,.004,'joint')
    for k in [-1,1]:
        for i in range(60):b.box(20.5+i*.5,k*3.46,0,.49,.16,.16,'yellow' if i%2 else 'black')
        hedge(b,(21,k*4.15),(49.4,k*4.15),1.08,.7)
    for y in [-3.05,3.05]:
        b.orb((22.7,y,.32),(.33,.33,.33),'stone',18,9)
        b.ring(22.7,y,.32,.329,.012,'red',28)
    for y in [-1.38,1.38]:
        b.box(22.7,y,0,.8,1.16,.64,'concrete')
        hedge(b,(22.7,y-.4),(22.7,y+.4),.79,.23,.64)
    for y in [-22,25]:
        wall(b,50,55,y-1,y+1,0,.86,'granite')
        hedge(b,(50.5,y),(54.5,y),1.3,.68,.86)
    for x,y in [(28,5),(45,-5.4),(55,22),(54,-19),(40,26),(13,33),(-6,36),(7,65)]:lamp(b,x,y)
    post(b,38,6,.87,.12,.78,'red')
    b.rod((38,5.7,1.54),(38,6.3,1.54),.09,'red')
    b.box(73,-26,.01,10,3,3,'shell')
    b.box(70,-24.42,.01,1.5,.16,2.4,'window')
    b.box(70,-24.31,0,.06,.09,2.41,'trim')
    b.box(70,-24.3,1.72,1.53,.09,.08,'trim')
    b.box(68.55,-24.38,1.35,.67,.1,1.02,'blue')
    sign(PARK,'洗手间','WC',(68.55,-24.29,1.94),(0,1),.62,.2,'trim')
    sign(PARK,'WC','WC',(68.55,-24.29,1.72),(0,1),.47,.14,'trim')
    hedge(b,(73,-23.9),(78,-23.9),1.32,2.8)
    for x in [63,66,80,83]:hedge(b,(x,-25),(x+2,-25),2,3.8)
def circulation():
    b=Batch(ROAD,'Urban roads • 北环大道 and 高新北六道')
    b.box(0,0,-1.1,760,760,.96,'turf')
    offset=0
    def road(points,w,z=-.097,mat='street'):
        nonlocal offset
        offset+=.00053
        z+=offset
        line(b,[uv(*p) for p in points],w,z-.18,.18,mat)
    for j in [650,702]:
        road([(260,j-20),(474,j-5),(770,j+21),(892,j+29),(1200,j+20)],22)
        for off in [-12,0,12]:
            road([(260,j-20+off),(474,j-5+off),(770,j+21+off),(892,j+29+off),(1200,j+20+off)],.15,-.078,'stone')
    road([(300,599),(560,620),(795,637),(950,645),(1140,625)],9)
    road([(410,0),(404,485),(398,613),(372,820)],20)
    road([(355,260),(649,286),(734,300),(808,338),(861,389),(977,576),(1050,622)],12)
    road([(680,102),(663,256),(650,287),(611,318),(441,313)],9)
    road([(453,313),(436,566),(466,583),(929,596),(945,573)],6)
    road([(795,334),(960,589)],6)
    road([(450,455),(523,463),(597,456)],6.2)
    road([(523,463),(524,520),(538,533),(751,542),(764,553),(760,635)],6)
    road([(630,490),(626,536)],3.2)
    road([(738,455),(736,540)],4)
    road([(685,405),(569,400),(570,368),(635,370)],2.6,-.075,'clay')
    road([(729,460),(733,360),(782,355),(799,333)],4.3)
    road([(633,348),(730,359)],5)
    b=Batch(ROAD,'Roundabout • painted kerbs and entry lane')
    post(b,0,0,-.23,23,.19,'turf',96)
    post(b,0,0,-.29,22.32,.29,'asphalt',128)
    post(b,0,0,0,15.63,.11,'turf',128)
    for ps,w in [([(436,456),(598,456)],6.2),([(630,490),(626,536)],3.2),
                 ([(524,521),(538,533),(751,542)],6),([(738,508),(736,540)],4),
                 ([(634,347),(730,359),(782,355)],5),([(765,360),(786,365),(821,382),(845,410),(874,452),(898,487),(942,564)],4.1),
                 ([(638,331),(649,287)],6.5),([(611,318),(638,318)],6.5)]:
        line(b,[uv(*p) for p in ps],w,-.115,.115+ps[0][0]*.000004,'asphalt')
    b.box(0,56,-.2,9.8,72,.205,'asphalt')
    for k in (-1,1):
        b.box(k*5.96,56,-.15,2.12,71,.21,'brick')
        b.box(k*4.59,56,.006,.095,69,.012,'yellow')
        for i in range(106):
            if 21+i*.56>74.7 or (k>0 and 49<21+i*.56<53.5):continue
            b.box(k*4.91,21+i*.56,.01,.16,.562,.11,'black' if i%2 else 'yellow')
    b.box(4.6,51.35,-.06,.62,4.2,.0925,'stone',rise=(.055,0))
    for r in [15.7,22.2]:
        for i in range(200):
            a,c=tau*i/200,tau*(i+1)/200
            if r>20 and (abs(cos(a))<.27 or abs(sin(a))<.2): continue
            strip(b,at((0,0),r,a),at((0,0),r,c),.18,0,.14,'yellow' if i%2 else 'black')
            strip(b,at((0,0),r+(.24 if r<20 else -.24),a),at((0,0),r+(.24 if r<20 else -.24),c),.094,.004,.01,'yellow')
    for p,q in pairs(arc((0,0),14.65,n=42)):hedge(b,p,q,1.16,.58,.12)
    for i in range(14):b.box(-4.3+i*.66,25,0,.623,.36,.029,'black' if i%2 else 'paint')
    for k in (-1,1):
        x=2.3*k
        b.box(x,39,0,.21,3,.019,'paint')
        prism(b,[(x-.62,39+k),(x+.62,39+k),(x,39+2.7*k)],.005,.016,'paint')
    for i in range(5):
        post(b,0,44+2*i,.01,.36,.51,'granite')
        b.orb((0,44+2*i,.69),(.53,.53,.42),'leaf1')
    # Ramp to raised road edge below the lowered boom on the footway side.
    b.box(0,80,-.14,22,10,.157,'asphalt')
    prism(b,[(7.1,75),(23,72),(27,83),(7.1,85)],-.21,.23,'concrete')
    for k in (-1,1):
        b.box(k*13.8,70,-.3,13.5,10,.302,'turf')
    b.box(5.75,76,-.14,2.6,6,.179,'brick')
    line(b,[(0,80),(5,94)],8,-.24,.25,'asphalt')
    for i in range(-7,8):b.box(i*1.15,90,.016,.59,4,.012,'paint')
    for k in [-1,1]:
        for i in range(-3,4):
            strip(b,(-1.5+i*1.4,80-3*k),(1.5+i*1.4,80+3*k),.085,.02,.015,'yellow')
    b=Batch(ROAD,'北2门 • guardhouse and comb walls')
    for k in (-1,1):
        for i in range(9):
            a=(8+i*1.65)*k
            y=68+i*.64+i*i*.025
            b.box(a,y,-.22,.45,1.23,3.82,'stone')
            if i<8:
                strip(b,(a,y),(a+k*1.65,y+.665+.05*i),1.29,3.32,.47,'stone')
        b.box(k*9,67.8,-.21,3.1,2.4,3.95,'concrete')
    strip(b,(10,69.5),(20,74.7),1.35,-.18,1.67,'portal')
    hedge(b,(9.1,70.7),(19.5,76.2),1.18,.71,-.12)
    for i in range(8):
        x,y=8+i*1.65,68+i*.64+i*i*.025
        for k in (-.31,.12,.55):
            strip(b,(x,y+k),(x+1.65,y+k+.665+.05*i),.16,3.17,.17,'concrete')
    for i in range(6):tree(b,11+i*2.4,65+i*.72,7.2+i%2,-.1,simple=True)
    normal=(-.461,.887)
    for label,z,h in [('深圳清华信息港',1.99,.95),('Shenzhen Tsinghua Hi-tech Park',1.02,.42)]:
        sign(ROAD,label,'Tsinghua',(14.62,72.84,z),normal,9.5,h,'silver')
    b.box(0,66,0,1.65,4,1.11,'portal')
    b.box(0,66,1.11,1.65,4,1.36,'window')
    b.box(0,66,2.47,2.1,4.5,.27,'portal')
    b.box(0,69,0,1,1,1.3,'black')
    for k in [-1,1]:
        for j in range(8):b.box(k*(.75+j*.52),69,1.01,.522,.095,.115,'red' if j%2 else 'trim')
        for j in range(4):
            x,y=k*4.6,56+j*2
            b.rod((x,y,0),(x,y,.83),.21,'leaf3',10,.065)
            post(b,x,y,.65,.103,.09,'black')
    for i in range(3):post(b,-10-i*1.5,61,0,.077,10,'silver')
def garden():
    b=Batch(PARK,'Park • brick path, fence and stepping stones')

    b.box(31,39,-.2,48,32,.195,'turf')
    b.box(39,12,-.18,33,24,.17,'turf')
    line(b,[(1,28),(18,29),(32,27),(47,28),(55,29)],1.65,-.13,.148,'brick')
    line(b,[(20,56),(21,48),(28,37),(32,27),(31,4)],1.55,-.12,.144,'clay')
    line(b,[(0,49),(-32,49),(-34,30),(-1,29)],1.48,-.13,.137,'brick')
    trail=[(6,51),(9,49),(12,47),(15,44),(16,40),(18,37),(22,35)]
    line(b,trail,2.25,-.14,.205,'brick')
    for a,c in pairs(trail):
        n=math.ceil(dist(a,c)/.24)
        v=unit((a[1]-c[1],c[0]-a[0]))
        for i in range(n):
            p=mix(a,c,i/n)
            for k in (-1,1):
                q=add(p,mul(v,k*1.16))
                strip(b,q,add(q,mul(v,.046)),.112,0,.65,'timber')
                for j in range(4):
                    t=add(p,mul(v,k*(.138+.273*j)))
                    s=add(t,mul(v,.122*k))
                    e=add(add(mix(a,c,(i+.49)/n),mul(v,k*(.016+.273*j))),(0,0))
                    strip(b,s,e,.145,.064,.012,RNG.choice(['brick','clay','ochre','stone']))
        for k in (-1,1):strip(b,add(a,mul(v,k*1.16)),add(c,mul(v,k*1.16)),.085,.37,.1,'timber')
    steps=[(22,35),(28,31),(32,27),(36,24),(43,24),(48,21),(53,19.8),(55,19.8)]
    line(b,steps,1.85,-.11,.139,'turf')
    for a,c in pairs(steps):
        n=round(dist(a,c)/.83)
        v=unit((a[1]-c[1],c[0]-a[0]))
        for i in range(n):
            p=mix(a,c,i/n)
            strip(b,add(p,mul(v,-.85)),add(p,mul(v,.85)),.5,-.08,.137,'stone')
    for p,q in [((28,21),(32,27)),((28,21),(31,5))]:
        for i in range(round(dist(p,q))):
            x,y=mix(p,q,i/round(dist(p,q)))
            b.box(x,y,0,1.5,.49,.08,'stone')
    for x,y in [(31,36),(38,32),(46,31),(26,16),(46,19.5),(11,31),(14,55),(30,42)]:
        post(b,x,y,0,.06,1.28,'bark')
        b.orb((x,y,1.42),(1.22,1.17,.98),'leaf1',10,6,.12)
    for x,y in [(33,36),(47,36),(11,26)]:
        for j in range(4):b.box(x,y+j*.126,.43,2,.115,.064,'timber')
        for k in (-1,1):b.box(x+k*.86,y+.19,0,.1,.51,.435,'steel')
    b.box(39,51,-.13,35,8.6,.135,'asphalt')
    for i in range(13):b.box(21.71+i*2.87,51,.006,.078,5,.008,'paint')
    for x in [25,32,39,46,53]:
        b.box(x,51,.01,2.05,4.54,1,'shell' if x%2 else 'steel')
        b.box(x,51.2,1.01,1.92,2.6,.69,'pane')
        for k in [-1,1]:
            for j in [-1,1]:b.rod((x+k*.94,51+j*1.48,.36),(x+k*1.1,51+j*1.48,.36),.35,'tire',12)
    b=Batch(PARK,'Foliage • courtyard, palms and street trees')
    for i in range(12):tree(b,*at((0,0),11,i*tau/12),RNG.uniform(9,14),.11,True)
    for k in [-1,1]:
        for i in range(6):tree(b,k*(10.3 if i==4 else 8.3),25+6*i,10+i%3,0,i%2==0)
        for i in range(4):tree(b,27+i*6,k*(7+i%2*4),RNG.uniform(7,11),.86 if i>=1 else 0)
    for x,y in [(16,29),(22,29),(20,42),(24,46),(28,40),(34,33),(38,43),(43,34),(49,28),(49,38),(48,16),(36,16),(29,15),(45,-15),(56,-22)]:
        tree(b,x,y,RNG.uniform(6,10),.86 if 33<x<52 and 4<abs(y)<19 else 0)
    for x,y in [(-17,18),(-21,14),(-24,6),(-24,-6),(-26,-11),(-30,-13),(15,21),
                (48,-13),(38,-14),(34,11),(39,13),(26,-9),(-15,-21),(9,-20)]:
        tree(b,x,y,RNG.uniform(7,12),.87 if x>=33 else 0)
    for i in range(245):
        x=RNG.uniform(-86,51);y=RNG.uniform(-40,58)
        if (-27<x<-6 and y>22) or (-55<x<42 and -39<y<-24) or (-60<x<-26 and -20<y<-4):
            if abs(x)>4 and abs(x+58)>4:tree(b,x,y,RNG.uniform(6,12),simple=True)
    for j in range(4):
        for x in (-64,-40,-16,8,32,56):
            for y in (-32,-15):
                if x>=50:continue
                if abs(x)<20 and y>-30:continue
                a=x+RNG.uniform(-7,7)
                if abs(a)>4 and abs(a+58)>4:tree(b,a,y+RNG.uniform(-4,4),RNG.uniform(5,10),simple=True)
    for i in range(54):
        if abs(-93+i*4.9-75)>4:tree(b,-93+i*4.9,-76+RNG.uniform(-2,2),RNG.uniform(7,12),simple=True)
        tree(b,-92+i*4.8,-98+RNG.uniform(-1,1),RNG.uniform(6,9),simple=True)
    for i in range(34):
        if abs(68-i*4.2)>5:tree(b,-96.5,68-i*4.2,8,simple=True)
        if i not in (0,1,2,3,4):tree(b,101+i*3.21,75-i*4.45,9,simple=True)
        if abs(-114+i*6-6)>8:tree(b,-114+i*6,102+RNG.uniform(-2,2),8,simple=True)


WALK=[]
def graph():
    def key(name,t,x,y,z=0,kind='walk'):
        if WALK:
            a=WALK[-1]['node']
            EDGES.append(dict(start=a,end=name,mode=kind,length_m=round(dist(NODES[a],(x,y,z)),3)))
        WALK.append(dict(node=name,video_s=t))
        NODES[name]=(x,y,z)
    key('lab',3,84,21.7,L+.025)
    key('desks',18,89,21.7,L+.025)
    key('vestibule',37,93,20,L+.025)
    key('suite door',44,96.3,20,L)
    key('corridor',60,96.3,6,L)
    key('lift landing',68,96.3,0,L)
    key('gallery',76,92,0,L)
    key('stair approach',94,92,-11,L)
    key('stair top',96,89.55,-11,L)
    for i in range(1,57):
        key('spiral %02d'%i,round(96+i*25.5/56,2),*at((86,-11),3.55,-(i-.5)*tau/28),L-(i-1)*.15,'stair')
    key('stair foot',122,89.55,-11.48,F,'stair')
    key('reception',124,88,-13.6,F)
    key('kiosk',126,83.3,-13.55,F)
    key('runner',128,80,-10,F)
    key('lobby',130,79,-7,F)
    key('glass doors',136,76,-7,F)
    key('terrace',139,70.3,-7,F)
    key('forecourt',143,68.3,-7,0,'stair')
    key('canopy lookback',154,66,-6)
    key('plaza axis',158,64.5,-.7)
    key('Go2',160,*DOG)
    key('garden threshold',162,52,.35)
    key('hedges',175,33,0)
    key('planter gap',181,22.7,0)
    key('rotary',184,19,0,0,'shared road')
    for i in range(1,11):key('ring %02d'%i,round(184+1.65*i,2),*at((0,0),19,i*pi/20),0,'shared road')
    key('speed bump',204,2.5,25,.029,'shared road')
    key('entry drive',218,2.5,45,0,'shared road')
    key('footway',224,5.95,54,.06,'curb')
    key('boom bypass',233,5.95,70,.06)
    key('gate view',240,6.2,77,.06)
    key('crossing view',247,1,78,.01)
    key('gate view',250,6.2,77,.06)
    key('back inside',254,5.95,69,.06)
    key('path turn',265,6,51,.06)
    for i,p in enumerate([(9,49),(12,47),(15,44),(16,40),(18,37),(22,35)]):
        key('brick %d'%i,[268,272,274,310,314,319][i],*p,.073,'brick')
    for i,p in enumerate([(28,31),(32,27),(36,24),(43,24),(48,21),(53,19.8),(55,19.8)]):
        key('slabs %d'%i,[326,333,340,347,354,360,362][i],*p,.057,'stepping stones')
    key('plaza north',369,60,17)
    key('oval hall view',376,67.6,14)
    key('terrace top',378,70.5,12,F,'stair')
    key('porch',383,72,-7,F)
    key('entry',386,76,-7,F)
    key('mat',389,80,-7,F)
    key('fork',393,91,0,F)
    key('lift lobby',398,98,0,F)
    key('cab 1',405,101,0,F)
    key('cab 3',431,101,0,L,'lift')
    key('lift landing',433,96.3,0,L)
    key('suite door',448,96.3,20,L)
    key('vestibule',451,93,20,L+.025)
    key('desks',455,89,21.7,L+.025)
    key('lab',458.9,84,21.7,L+.025)
    ROUTE.extend(['Go2','garden threshold','hedges','planter gap','rotary']+['ring %02d'%i for i in range(1,11)]+['speed bump','entry drive','footway','boom bypass'])
    for name,p in [('ramp foot',(62.8,33,0)),('ramp top',(70,33,F)),('ramp turn',(72,33,F))]:
        NODES[name]=p
    for a,c in pairs(['plaza north','ramp foot','ramp top','ramp turn','terrace top']):
        EDGES.append(dict(start=a,end=c,mode='ramp' if a=='ramp foot' else 'walk',length_m=dist(NODES[a],NODES[c])))
def camera(eye,target,f,ortho=False):
    return dict(eye=enu(eye),target=enu(target),**{('ortho_width_m' if ortho else 'lens_mm'):f})
CENTER=enu(uv(680,445))
VIEWS={
 'ortho_amap':dict(eye=(*CENTER,430),target=(*CENTER,0),ortho_width_m=640*S),
 'research_bldg':camera((60.4,18,1.63),(71,-8.2,4.55),19),
 'go2_pov':camera((56.42,.37,1.05),(41,4.85,.31),17),
 'aerial':camera((-136,90,198),(36,-7,21),307,True),
 'gate':camera((5.6,81,1.58),(14.6,72,1.8),21),
 'hall':camera((65.6,9.7,1.54),(79,17.7,2.51),20),
 'atrium':camera((89.9,1.88,10.46),(82,-9.6,4.3),15)}
for key,view in VIEWS.items():
    view['resolution_px']={'ortho_amap':(1280,1280),'aerial':(1600,1260)}.get(key,(1600,900))

def scene_data():
    context(); circulation(); garden(); plaza(); research(); interiors(); graph(); go2()
    for b in BATCHES.values():b.verts=[enu(p) for p in b.verts]
    for i,(g,title,alt,p,v,w,h,m) in enumerate(SIGNS):SIGNS[i]=(g,title,alt,enu(p),rot(v,A),w,h,m)
    for k,p in NODES.items():NODES[k]=enu(p)
    for a,c in pairs(ROUTE):
        assert any(e['start']==a and e['end']==c for e in EDGES)
    for edge in EDGES:
        edge['planned']=(edge['start'],edge['end']) in pairs(ROUTE)
    return dict(schema_version='2.0',site='深圳清华信息港 · 科研楼与主题园区',frame=dict(
        units='m',axes=['east','north','up'],glb_xyz=['east','up','-north'],origin='GCJ-02 anchor; z=0 plaza paving',
        calibration=CAL,origin_pixel_z18=[U,V],pixel_to_ENU='E=(u-u0)*0.5515, N=(v0-v)*0.5515',
        ortho=dict(zoom_source=18,source_crop_px=[360,125,1000,765],center_m=CENTER,width_m=640*S,meters_per_pixel=640*S/1280,
        z19='Both supplied files contain no-imagery placeholders. Comparison uses a z18 crop at equivalent coverage.')),
        evidence=dict(video='d7fadc463ca1ef2100982d0705ed649c.mp4',duration_s=458.97,
        limitations='Manually digitised map, local scale and visual estimates. No camera GPS, survey or metric SLAM. 北2门 assignment inferred. Heights, terrain, indoor layout and individual clearances are hypotheses. Context outside campus schematic.',
        references={'11–19':'gallery, spiral stair and space frame','21–28':'plaza, gardens, roundabout','31–38':'north gate and signed wall','39–51':'path, pause and return','52–56':'entrance and atrium','57–64':'lift to 3 and lab'}),
        buildings=BUILDINGS,cameras=VIEWS,navigation=dict(waypoints_m=NODES,edges=EDGES,walkthrough=WALK,
        planned_path=ROUTE,planned_length_m=round(sum(dist(NODES[a],NODES[c]) for a,c in pairs(ROUTE)),3),time_basis='Approximate video event associations, including pauses and camera turns. The Go2 pose is illustrative. Do not interpolate timestamps for odometry or velocity.',graph_note='Directed observations, repeated node names are revisits. Lift is a transition, stair and stepping stones require separate locomotion. Ramp is inferred. Traffic excluded. Not a field safety assessment.',
        landmarks_m={k:enu(p) for k,p in {'roundabout':(0,0,0),'gate':(0,69,0),'hall':(78,15.1,F),'door':(76,-7,F),'stair axis':(86,-11,F)}.items()},
        geometry_m=dict(roundabout_radii=[15.7,22.2],bollards=[enu((22.7,y,0)) for y in [-3.05,3.05]],planters=[enu((22.7,y,0)) for y in [-1.38,1.38]],center_gap=1.60,terrace_risers=3,terrace_rise=.42,ramp_run=7.2,stair_risers=56,stair_riser=.15)))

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
    if name=='clear':
        p.inputs['Emission Color'].default_value=(.33,.56,.57,1)
        p.inputs['Emission Strength'].default_value=.041
    if name in ('pavers','stone','granite','marble','limestone','turf','roof'):
        nodes,links=mat.node_tree.nodes,mat.node_tree.links
        tex=nodes.new('ShaderNodeTexNoise')
        tex.inputs['Scale'].default_value={'turf':.6,'roof':.9,'wall':5}.get(name,19)
        tex.inputs['Detail'].default_value=4
        links.new(nodes.new('ShaderNodeTexCoord').outputs['Object'],tex.inputs['Vector'])
        ramp=nodes.new('ShaderNodeValToRGB')
        amount=.20 if name in ('turf','roof') else .14
        for i,f in enumerate([1-amount,1+amount]):
            el=ramp.color_ramp.elements[i]
            el.position=.31+i*.38
            el.color=tuple(v*f for v in linear(color)[:3])+(1,)
        links.new(tex.outputs['Fac'],ramp.inputs[0])
        links.new(ramp.outputs[0],p.inputs['Base Color'])
        if name in ('turf','roof','marble','limestone'):return mat
        bump=nodes.new('ShaderNodeBump')
        bump.inputs['Strength'].default_value=.21
        bump.inputs['Distance'].default_value=.014 if name!='turf' else .18
        links.new(tex.outputs['Fac'],bump.inputs['Height'])
        links.new(bump.outputs[0],p.inputs['Normal'])
    return mat


def glb_palette(dest):
    """The Blender exporter omits factors driven by procedural noise.
    Preserve their nominal linear base colours in the portable PBR version.
    Only rewrite the JSON chunk. Buffer offsets are relative to BIN.
    """
    import struct
    raw=dest.read_bytes()
    magic,version,size,first,tag=struct.unpack_from('<4sIII4s',raw)
    assert magic==b'glTF' and version==2 and size==len(raw) and tag==b'JSON'
    doc=json.loads(raw[20:20+first])
    for mat in doc['materials']:
        name=mat['name']
        if name in PALETTE:
            mat.setdefault('pbrMetallicRoughness',{})['baseColorFactor']=linear(PALETTE[name][0])
    data=json.dumps(doc,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode()
    data+=b' '*(-len(data)%4)
    binary=raw[20+first:]
    assert binary[4:8]==b'BIN\x00'
    out=struct.pack('<4sIII4s',magic,version,20+len(data)+len(binary),len(data),tag)
    tmp=dest.with_suffix('.glb.tmp')
    tmp.write_bytes(out+data+binary)
    tmp.replace(dest)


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
        data.bevel_depth = .069
        data.bevel_resolution = 4
        data.use_fill_caps = True
        data.twist_mode = 'Z_UP'
        obj = self.link(NAV,'Plaza → 北2门',data,False)
        obj.scale.z = .31
        if hasattr(obj,'visible_shadow'):
            obj.visible_shadow = False
        data.materials.append(self.materials['path'])
        pts = []
        for name in ROUTE:
            x,y,z = NODES[name]
            pts.append((x,y,z,1))
        s = data.splines.new('POLY')
        s.points.add(len(pts)-1)
        for point,(x,y,z,r) in zip(s.points,pts):
            point.co = (x,y,(z+.053)/obj.scale.z,1)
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
        glb_palette(dest)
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
    scene.cycles.samples = max(1,int(os.environ.get('HARBOR_SAMPLES','6')))
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = .055
    scene.cycles.use_denoising = True
    scene.cycles.max_bounces = 6
    scene.cycles.diffuse_bounces = 2
    scene.cycles.glossy_bounces = 2
    scene.cycles.transmission_bounces = 5
    scene.cycles.sample_clamp_indirect = 3
    scene.render.use_persistent_data = True
    scene.render.resolution_x = 1600
    scene.render.resolution_y = 1260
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
    mix.inputs[1].default_value = (.75,.84,1,1)
    mix.inputs[2].default_value = (.48,.98,1.87,1)
    links.new(lightpath.outputs['Is Camera Ray'],mix.inputs[0])
    links.new(mix.outputs[0],bg.inputs['Color'])
    bg.inputs['Strength'].default_value = .88
    lamp = bpy.data.lights.new('Late morning','SUN')
    lamp.energy = 4.4
    lamp.color = (1,.895,.76)
    lamp.angle = math.radians(6)
    sun = model.link('06  Cameras and sun','Southwest daylight',lamp,False)
    sun.location = (-48,-92,140)
    sun.rotation_euler = (-sun.location).to_track_quat('-Z','Y').to_euler()
    for i,(x,y,z,power,size) in enumerate([(84,-6,12.18,2500,10),(81,-12,8.3,940,6),
                (93,-4,12,1300,6),(96,12,11.48,850,10),(90,21,11.6,750,6),(72,-7,7.33,490,7)]):
        light=bpy.data.lights.new('Atrium bounce','AREA')
        light.energy=power
        light.shape='DISK'
        light.size=size
        light.color=(1,.961,.885)
        source=model.link('Lighting','Skylight fill %02d'%i,light,False)
        source.location=enu((x,y,z))
    cameras = {}
    for key,view in VIEWS.items():
        data = bpy.data.cameras.new(key)
        cam = model.link('06  Cameras and sun','View • '+key,data,False)
        cam.location = view['eye']
        cam.rotation_euler = (0,0,0) if key=="ortho_amap" else (Vector(view['target'])-cam.location).to_track_quat('-Z','Y').to_euler()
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


def validate_graph(record):
    """Probe rendered meshes, including small features, with Blender's BVH.
    Horizontal body samples are two overlapping spheres. Steps and lift transitions
    need their own controller and are intentionally excluded from the flat test.
    """
    from mathutils.bvhtree import BVHTree
    vs,fs,owners=[],[],[]
    for b in BATCHES.values():
        if b.group==NAV:continue
        j=len(vs)
        vs.extend(b.verts)
        fs.extend([tuple(k+j for k in f) for f in b.faces])
        owners.extend([b.name]*len(b.faces))
    tree=BVHTree.FromPolygons(vs,fs)
    tests=0
    failures=[]
    for edge in EDGES:
        a,c=edge['start'],edge['end']
        if edge['mode'] in ('lift','stair'):
            edge['mesh_check']='special transition'
            continue
        n=max(1,math.ceil(edge['length_m']/.085))
        for i in range(n+1):
            x,y,z=mix(NODES[a],NODES[c],i/n)
            tests+=1
            p,normal,index,d=tree.ray_cast((x,y,z+.16),(0,0,-1),.34)
            issue=None
            if p is None:
                issue='no support'
            else:
                for level in (.265,.455):
                    q,_,j,_=tree.find_nearest((x,y,p.z+level),.234)
                    if q is not None:
                        issue=[owners[j],list(p),list(q)]
                        break
            if issue:
                failures.append([a,c,i/n,issue])
                break
        edge['mesh_check']='review' if issue else 'sampled clear'
    tread_offsets=[]
    for i in range(1,57):
        x,y,z=NODES['spiral %02d'%i]
        q,_,_,_=tree.ray_cast((x,y,z+.085),(0,0,-1),.18)
        assert q is not None and abs(q.z-z)<.01, ('tread mismatch',i,q,z)
        tread_offsets.append(abs(q.z-z))
    assert not failures, failures
    record['navigation']['validation']=dict(checked_points=tests,flags=failures,
        stair_center_rays=len(tread_offsets),max_tread_center_z_error_m=max(tread_offsets),
        method='Sample interval at most 0.085 m. Downward center ray (+0.16 to -0.18 m from expected z), then two radius 0.234 m proximity tests 0.265 and 0.455 m above support against static batch surfaces. Excludes lettering, overlay, stairs, lift and dynamic obstacles. Not a swept body, gait or slope certificate.')
    print('Mesh probes:',tests,failures,flush=True)


def run_blender(record):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.name = 'Twin as Policy • 清华信息港'
    scene.unit_settings.system = 'METRIC'
    scene.unit_settings.scale_length = 1.
    scene.unit_settings.length_unit = 'METERS'
    scene['frame'] = 'Local ENU • GCJ-02 anchor 113.9471, 22.553 • approximate reconstruction'
    scene['gcj02_lon_lat']=[CAL['center_lon_gcj02'],CAL['center_lat_gcj02']]
    scene['manifest'] = 'campus_manifest.json'
    model = Model(scene)
    for batch in BATCHES.values():
        model.mesh(batch)
        batch.faces.clear()
        batch.slots.clear()
        batch.verts.clear()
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
    # Include the full campus, including the highest roofs, in the aerial.
    from bpy_extras.object_utils import world_to_camera_view
    for building in BUILDINGS:
        for x,y in building['footprint_m']:
            for z in [0,building['height_estimate_m']+4]:
                framing=world_to_camera_view(scene,scene.camera,Vector((x,y,z)))
                assert .01<framing.x<.99 and .01<framing.y<.99,(building['name'],framing)

    blend = OUT/'tsinghua_info_harbor.blend'
    if 'FINISHED' not in bpy.ops.wm.save_as_mainfile(filepath=str(blend)):
        raise RuntimeError('Scene save failed')
    assert blend.stat().st_size > 1024
    path = OUT/'campus_manifest.json'
    path.write_text(record,encoding='utf-8')
    json.loads(path.read_text(encoding='utf-8'))
    model.export(OUT/'tsinghua_info_harbor.glb')
    selected=os.getenv('HARBOR_VIEWS','').split(',')
    for key,cam in cameras.items():
        if selected!=[''] and key not in selected:continue
        scene.camera = cam
        scene.render.resolution_x,scene.render.resolution_y=VIEWS[key]['resolution_px']
        model.route_object.hide_render = key!='go2_pov'
        bpy.data.objects['Unitree Go2 • articulated study'].hide_render = key!='go2_pov'
        scene.cycles.samples = 3 if key=='ortho_amap' else int(os.environ.get('HARBOR_SAMPLES','6'))
        dest = OUT/('render_'+key+'.png')
        scene.render.filepath = str(dest)
        if 'FINISHED' not in bpy.ops.render.render(write_still=True):
            raise RuntimeError('Render failed: '+key)
        with dest.open('rb') as f:
            header = f.read(24)
            assert header[:8]==b'\x89PNG\r\n\x1a\n'
            assert tuple(int.from_bytes(header[i:i+4],'big') for i in (16,20))==(scene.render.resolution_x,scene.render.resolution_y)
    print('Verified campus outputs in',OUT,flush=True)
    # Pillow is available in the host Python, independently of Blender.
    import subprocess, shutil
    helper=OUT/'calibration_sheet.py'
    py=shutil.which('python3')
    if helper.exists() and py:
        subprocess.run([py,str(helper)],cwd=OUT,check=True)


def verify_exports():
    """Set HARBOR_VERIFY_ONLY=1 to reopen both files with Blender, without rebuilding."""
    import bpy
    record=json.loads((OUT/'campus_manifest.json').read_text())
    nav=record['navigation']
    assert not nav['validation']['flags']
    assert nav['validation']['stair_center_rays']==56
    plan=nav['planned_path']
    points=nav['waypoints_m']
    for a,b in pairs(plan):
        assert any(e['start']==a and e['end']==b and e['mesh_check']=='sampled clear' for e in nav['edges'])
    assert abs(nav['planned_length_m']-sum(dist(points[a],points[b]) for a,b in pairs(plan)))<.001
    for i,edge in enumerate(nav['edges']):
        a,b=edge['start'],edge['end']
        assert abs(dist(points[a],points[b])-edge['length_m'])<.00051
        if i<len(nav['walkthrough'])-1:
            assert [a,b]==[k['node'] for k in nav['walkthrough'][i:i+2]]
    assert 'FINISHED' in bpy.ops.wm.open_mainfile(filepath=str(OUT/'tsinghua_info_harbor.blend'),load_ui=False,use_scripts=False)
    ortho=bpy.data.objects['View • ortho_amap']
    assert ortho.rotation_euler.to_matrix().is_identity
    assert abs(ortho.data.ortho_scale-640*S)<.0001
    assert dist(ortho.location.xy,record['frame']['ortho']['center_m'])<.0001
    for key in VIEWS:
        assert dist(bpy.data.objects['View • '+key].location,record['cameras'][key]['eye'])<.001
    def check_meshes():
        meshes=[o for o in bpy.context.scene.objects if o.type=='MESH']
        dog=next(o for o in meshes if o.name.startswith('Unitree'))
        assert dist(dog.matrix_world.translation,points['Go2'])<.0001
        assert all(len(o.data.polygons)>0 for o in meshes)
        return {o.name for o in meshes}
    names=check_meshes()
    print('BLEND reopened. Cameras, robot and graph verified.',len(names),'meshes',flush=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    assert 'FINISHED' in bpy.ops.import_scene.gltf(filepath=str(OUT/'tsinghua_info_harbor.glb'))
    bpy.context.view_layer.update()
    imported=check_meshes()
    assert names<=imported and 'Planned path' in imported, names-imported
    assert dist(bpy.data.materials['turf'].diffuse_color[:3],linear(PALETTE['turf'][0])[:3])<.001
    print('GLB reimport verified.',len(imported),'meshes',flush=True)


if __name__ == '__main__' and os.getenv('HARBOR_VERIFY_ONLY'):
    verify_exports()
elif __name__ == '__main__':
    record=scene_data()
    DOG=enu(DOG)
    assert all(a['video_s'] < b['video_s'] for a,b in pairs(WALK))
    if '--check' not in sys.argv:
        import bpy
        from mathutils import Vector
        validate_graph(record)
        if os.getenv('HARBOR_PROBE_ONLY'):
            (OUT/'work').mkdir(exist_ok=True)
            (OUT/'work'/'probe.json').write_text(json.dumps(record,ensure_ascii=False,indent=2))
        else:
            run_blender(json.dumps(record,indent=2,ensure_ascii=False,allow_nan=False)+"\n")
