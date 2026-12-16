"""Round 3. Run Blender --factory-startup -b --python-exit-code 1 --python reconstruct_scene.py"""
import bpy,sys,json,os,random
from pathlib import Path
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
from site_plan import *
from mathutils import Vector
from clearance import probe
bpy.ops.wm.read_factory_settings(use_empty=True)
scene=bpy.context.scene
scene.unit_settings.system='METRIC'
scene.unit_settings.scale_length=1
bpy.context.preferences.filepaths.save_version=0
import scene_detail, hashlib
from scene_detail import palette
expected='28e817590f15f7419a1d48ab1a0be4dfb26ed8b7889a1af51abfe301cf288dbb'
frozen=(ROOT/'campus_manifest.json').read_bytes()
assert hashlib.sha256(frozen).hexdigest()==expected
baseline=json.loads(frozen)
from scene_shading import materials, cycles_finishes
mats=materials(palette)
batches={}; buildings=[]; roads=[]; gates={};zones={}
# Amap draws an east access line through the podium. Its grade isn't identified.
# Keep a continuous inferred undercroft below the mapped footprint. Clip lower
# convex wall/slab pieces against both sides of the 8.1 m service corridor.
east_road=trace([(764,357),(784,382),(852,455),(942,562),(953,554)])
def distance_to_axis(p):
    return (p[0]+p[1]-49.42)/math.sqrt(2)
def clipped(poly,side):
    out=[]
    for i,b in enumerate(poly):
        a=poly[i-1]
        da,db=[side*distance_to_axis(q)-4.05 for q in [a,b]]
        if (da>0)!=(db>0):
            out.append(tuple(x+(y-x)*da/(da-db) for x,y in zip(a,b)))
        if db>0:out.append(b)
    return out
def prism(group,p,z,h,m,top=None):
    if (group in ['L01 • Ground north','L01 • slab','Atrium • Glazing','Atrium • Curtain wall'] or group.startswith('06 •') or group in ['02 • 科研楼北裙楼','02 • 科研楼低区','02 • South court']) and z<4.4 and min(map(distance_to_axis,p))<4.05 and max(map(distance_to_axis,p))>-4.05:
        assert not top
        if h>4.4:solid(group,p,4.4,h,m)
        for side in [-1,1]:
            part=clipped(p,side)
            if len(part)>2:solid(group,part,z,min(h,4.4),m)
        return
    solid(group,p,z,h,m,top)
def solid(group,p,z,h,m,top=None):
    assert h>z
    vs,fs,ms=batches.setdefault(group,([],[],[]))
    a=len(vs);n=len(p)
    P=[enu(*q,t) for q,t in zip(p,top if top else [h]*n)]
    if sum(p[i-1][0]*q[1]-p[i-1][1]*q[0] for i,q in enumerate(p))<0:
        P.reverse()
    vs.extend([(x,y,z) for x,y,_ in P]+P)
    fs.extend([tuple(range(a+n-1,a-1,-1)),tuple(range(a+n,a+2*n))])
    fs.extend((a+j,a+(j+1)%n,a+(j+1)%n+n,a+j+n) for j in range(n))
    ms.extend([m]*(n+2))
def box(g,x,y,X,Y,z,h,m):
    assert X>x and Y>y,(g,x,y,X,Y)
    prism(g,rect(x,y,X,Y),z,h,m)
def post(g,x,y,r,z,h,m,n=12):
    prism(g,arc(x,y,r,0,360-360/n,n-1),z,h,m)
def strip(g,a,b,w,z,h,m):
    l=dist(a,b);dx=(a[1]-b[1])*w/(2*l);dy=(b[0]-a[0])*w/(2*l)
    prism(g,[(x+s*dx,y+s*dy) for (x,y),s in [(a,1),(b,1),(b,-1),(a,-1)]],z,h,m)
def offset(p,w):
    normals=[]
    for a,b in zip(p,p[1:]):
        normals.append(((a[1]-b[1])/dist(a,b),(b[0]-a[0])/dist(a,b)))
    out=[]
    for i,(x,y) in enumerate(p):
        a,b=normals[max(0,i-1)],normals[min(i,len(normals)-1)]
        f=w/(1+a[0]*b[0]+a[1]*b[1])
        out.append((x+f*(a[0]+b[0]),y+f*(a[1]+b[1])))
    return out
def path(g,p,w,h,m,z=-.13):
    a,b=offset(p,w/2),offset(p,-w/2)
    for i in range(1,len(p)):
        prism(g,[a[i-1],b[i-1],b[i],a[i]],z,h,m)
def road(name,p,w,h=.01,m='road'):
    path('03 • '+name,p,w,h,m)
    roads.append(dict(name=name,centerline_m=[enu(*q,h) for q in p],width_m=w))
def building(name,p,h,mat,base=0,make=True):
    buildings.append(dict(name=name,footprint_px=[pixels(*q) for q in p],footprint_m=[enu(*q)[:2] for q in p],base_m=base,height_m=h-base))
    if make:prism('02 • '+name,p,base,h,mat)
def zone(name,x,y,X,Y,z):
    zones[name]=[enu(*q,z) for q in rect(x,y,X,Y)]
def bake():
    for name,(v,f,m) in batches.items():
        mesh=bpy.data.meshes.new(name)
        mesh.from_pydata(v,[],f)
        lookup={s:i for i,s in enumerate(sorted(set(m)))}
        for s in lookup:mesh.materials.append(mats[s])
        mesh.polygons.foreach_set('material_index',[lookup[i] for i in m])
        assert not mesh.validate(),name
        mesh.update()
        obj=bpy.data.objects.new(name,mesh)
        key=name.split(' • ')[0]
        if key not in bpy.data.collections:scene.collection.children.link(bpy.data.collections.new(key))
        bpy.data.collections[key].objects.link(obj)
    bpy.context.view_layer.update()

scene_detail.install(globals())
prism('00 • Terrain',trace(rect(-1,-1,1281,1281)),-1.5,-.10,'lot')
for gi,p in enumerate(['0 587 1280 586 1280 755 1020 818 0 744','0 780 307 788 297 1184 240 1180 218 880 0 867','765 1198 1280 1188 1280 1280 767 1280','408 251 688 267 935 339 986 612 405 603','428 0 938 0 937 327 693 275 427 252']):
    prism('00 • Green belts',trace(pairs(p)),-.2,-.084+gi*.003,'grass')
for i,(h,p) in enumerate(CONTEXT):prism('01 • City',trace(pairs(p)),-.12,h,'city')
for i,(w,p) in enumerate(STREETS):
    road(['北环大道辅路北','北环大道辅路南','北环大道北侧','北环大道南侧','南侧匝道','北侧匝道','科苑北路','西侧匝道','北街','高新北六道','郎山路'][i] if i<11 else '街道%02d'%i,trace(pairs(p)),w,-.055+i*.00065,'road' if w>=7 else 'lane')
# North Ring elevated decks span the Keyuan junction.
for j in [2,3]:
    w,p=STREETS[j];p=trace(pairs(p))
    path('01 • 北环高架',p,w,6.4,'road',5.5)
    for side in [-1,1]:path('01 • 高架护栏',offset(p,side*(w/2-.18)),.34,7.25,'step',6.4)
    for a,b in zip(p,p[1:]):
        n=ceil(dist(a,b)/31)
        for k in range(n):
            x,y=[a[i]+(b[i]-a[i])*k/n for i in range(2)]
            if abs(pixels(x,y)[0]-366)>23:post('01 • Bridge piers',x,y,1.3,-.12,5.5,'core')
site=trace(pairs('431 284 656 300 728 309 792 340 841 389 948 562 955 600 934 606 432 587 419 563'))
prism('00 • Campus site',site,-.18,-.015,'lawn')
for i,(name,h,p) in enumerate(CAMPUS):
    building(name,trace(pairs(p)),h,('rd','rd','sky','annex','annex','annex','sky')[i],-.05)
prism('02 • A B main canopy',trace(pairs('601 517 648 519 647 540 600 538')),5.42,5.48,'glass')
prism('00 • R&D apron',trace(pairs('592 504 652 507 651 541 594 538')),-.04,-.006,'plaza')
# Research building. Lighter tower above recessed glass atrium, open southeast court.
main=[(0,-26.4),(16,-26.4),(16,-67.2),(89.5,-67.2),(89,-50.35),(78,-35.5),(35,-35.5),(35,-10.6),(62.5,-10.1),(25,40.6),(0,40.3)]
building('科研楼',main,72,'research',0,False)
north=[(0,-3.4),(16,-3.4),(16,-10.6),(35,-10.6),(62.5,-10.1),(25,40.6),(0,40.3)]
south=[(16,-10.6),(35,-10.6),(35,-35.5),(78,-35.5),(89,-50.35),(89.5,-67.2),(16,-67.2)]
F=.42; H=4.5; T=F+2*H
for name,p,h in [('北塔',north,72),('南翼',south,56)]:
    prism('02 • 科研楼'+name,p,13.9,h,'slate')
    prism('02 • 科研楼'+name,p,h-.38,h+.01,'research')
prism('02 • 科研楼低区',[(22,-35.5),(35,-35.5),(35,-10.6),(62.5,-10.1),(25,40.6),(22,40.55)],-.06,13.9,'sky')
box('02 • 科研楼南区',16,-67.2,35,-35.5,-.06,13.9,'sky')
prism('02 • South court',[(35,-67.2),(89.5,-67.2),(89,-50.35),(78,-35.5),(35,-35.5)],-.06,13.9,'sky')
box('02 • 科研楼南区',16,-35.5,22,-17,-.06,13.9,'sky')
box('02 • Atrium base',0,-26.4,16,-17,-.06,.14,'stone')
box('02 • Atrium return',0,-26.4,16,-25.9,.14,13.8,'sky')
box('02 • Atrium return',0,-25.9,.2,-17,.14,13.8,'glass')
box('Atrium • Skylight',0,-17,16,-3.4,13.6,13.89,'glass')
box('02 • Entry canopy',-7.4,-14,0,1,5.54,5.59,'glass')
box('02 • Roof connector',16,-35,22,40.3,13.65,13.9,'research')
# Parking and the internal street network
for p in ['432 316 479 315 465 577 429 572','643 320 738 337 734 372 644 365','734 357 758 357 749 418 733 415','786 351 830 385 951 565 933 575 849 449']:
    prism('03 • Parking',trace(pairs(p)),-.07,-.003,'step')
lanes=[
('北1门',6,'511 275 510 318'),('北环路',5,'437 562 442 455 452 323 456 315 510 318 572 321 636 318 657 286'),
('西停车道',5,'472 316 462 460 454 574'),('南环路',5,'437 561 443 575 454 579 596 585 765 591 926 597 936 591 943 562'),
('东门道',5,'635 349 690 355 734 359 750 359 766 357 788 333'),('东南门',5,'764 357 784 382 852 455 942 562 953 554'),
('西环支路',5,'442 455 523 463 595 457'),('研发楼北路',5.5,'523 463 524 516 529 526 539 531 624 536 739 540 755 542 763 549 767 557 765 591 757 618 743 636'),
('南支路',5,'630 491 625 536'),('西北支路',3,'633 370 584 368 575 371 569 378 569 395 573 402 631 404'),
('园区东西步道',1.45,'631 404 658 410 688 406 730 410'),('园区南北步道',1.3,'675 354 671 370 673 379 688 406 693 426 688 457'),
('东侧步道',2.5,'733 359 730 410 725 454 722 460 735 474 737 540')]
for i,(name,w,p) in enumerate(lanes):road(name,trace(pairs(p)),w,.001+i*.0006,'lane' if i<9 else 'stone')
for n,u,v,axis in [('北1门',510,303,0),('北2门',637,333,0),('东北3门',717,358,1),('东北门',794,394,1),('东南3门',943,562,1),('南门',760,615,0)]:
    x,y=local(u,v);gates[n]=enu(x,y,0)
    for s in [-1,1]:
        dx,dy=(2.39*s,2.39*s) if n in ['东北门','东南3门'] else (0,4.6*s) if axis else ((6 if n=='北2门' else 4.6)*s,0)
        box('03 • '+n,x+dx-.45,y+dy-.53,x+dx+.45,y+dy+.53,-.06,2.55,'gate')
# Rotary, flagstone paths, elevated garden margins and entrance landings
R=(-78.08,-.52);radius=18.76
ring=arc(*R,radius,0,-360,128)
road('中央环路',ring,4.9,.024)
post('04 • Rotary',*R,16.28,-.09,.145,'park',128)
post('04 • Rotary hedge',*R,15.95,.14,.48,'hedge',128)
post('04 • Central green',*R,14.8,.47,.51,'lawn',128)
for r in [16.31,21.2,22.5]:
    limits=[(0,360)] if r<17 else [(10,76),(104,169),(191,259),(281,350)]
    for a,b in limits:
        p=arc(*R,r,a,b,ceil((b-a)/3))
        path('04 • Curb',p,.19,.16,'curb')
        if r==21.2:path('04 • Rotary sidewalk',arc(*R,21.86,a,b,len(p)-1),1.16,.14,'wood')
north_road=[(-78.75,17),(-78.75,29),(-78.25,48),(-78,76.3)]
road('北2门主路',north_road,8.15,.018)
for j in [-1,1]:
    for a,b in [(23,27),(30.5,45),(50,51.3),(61.2,72)]:
        p=[(-78.75+max(0,y-29)*.017+j*4.12,y) for y in [a,b]]
        path('04 • North curb',p,.14,.14,'curb')
        path('04 • North walk',offset(p,-j*.8),1.53,.135,'wood')
for y in [58.7,61,63.3,65.6]:
    post('04 • Median',-78.18,y,.44,.015,.71,'hedge')
box('04 • Gate kiosk',-79.05,67,-77.3,70,0,2.75,'slate')
for y in [40,57.6,60.5]:
    box('04 • Threshold',-82.1,y,-74.55,y+.28,.018,.075,'stripe')
# Plaza, three risers and side ramp. Architectural coordinates use x east, y north.
box('05 • Plaza',-23.6,-19,0,39,-.08,0,'plaza')
box('05 • Terrace',-7.9,-18,0,31,0,F,'sand')
for i in range(3):box('05 • Entry steps',-9.1+i*.4,-18,-8.7+i*.4,29,0,(i+1)*.14,'step')
prism('05 • Accessible ramp',rect(-13.9,29,-7.9,31),-.01,F,'sand',[0,F,F,0])
for y in range(-16,36,4):
    box('05 • Paving bands',-22.95,y,-9.11,y+.13,0,.002,'step')
for x in [-20,-16,-12]:
    box('05 • Paving bands',x,-17,x+.12,28,0,.003,'step')
road('主轴步行道',[(-57.5,0),(-21,0)],5.8,.013,'stone')
for j in [-1,1]:
    for a,b in [(-54,-48.7),(-46,-35)]:
        strip('05 • Border',(a,j*3.08),(b,j*3.08),.3,-.02,.15,'curb')
        strip('05 • Hedge',(a,j*3.45),(b,j*3.45),.55,-.02,.46,'hedge')
    y,Y=sorted([3.1*j,14.1*j])
    box('05 • Mound',-31,y,-24.55,Y,-.05,.84,'lawn')
    prism('05 • Lawn slope',rect(-40,y,-31,Y),-.07,.84,'lawn',[0,.84,.84,0])
    for s,t in [(y,y+.35),(Y-.35,Y)]:box('05 • Terrace cheek',-31,s,-22.54,t,-.02,.9,'slate')
    for i in range(6):box('05 • Garden stairs',-24.55+i*.39,y+.35,-24.16+i*.39,Y-.35,-.02,.84-.14*i,'slate')
    for x1,x2 in [(-31,-24.55)]:
        strip('05 • Garden border',(x1,j*13.6),(x2,j*13.6),.7,.84,1.18,'hedge')
    ellipsoid('05 • Spherical bollards',(-56.9,j*2.61,.267),(.255,)*3,'core',18,10)
    box('05 • Planters',-57.07,.71*j-.48,-56.56,.71*j+.48,.01,.55,'core')
    box('05 • Planters',-57.02,.71*j-.44,-56.61,.71*j+.44,.55,.81,'hedge')
for y in [15.2,20.25,25.25,30.25,35.25]:
    box('05 • Plaza planters',-23.4,y-1.08,-21.2,y+1.08,-.02,.48,'slate')
    box('05 • Plaza planters',-23.31,y-.98,-21.29,y+.98,.48,.81,'hedge')
# Return walk through lawn and parking corner
brick=[(-74.6,53.5),(-71.2,51.9),(-68,51.45),(-64,52),(-61.5,53.15)]
road('自强不息步道',brick,1.35,.021,'wood')
stones=[(-61.5,53.15),(-59.4,49.4),(-56,45.9),(-50,42.7),(-45,40.1),(-40,36.5),(-36,32),(-33,26),(-30,20),(-27,18),(-23.6,17.6)]
for a,b in zip(stones,stones[1:]):
    L=dist(a,b);n=round(L/.68)
    for i in range(n):
        pts=[tuple(x+(y-x)*(i+k)/n for x,y in zip(a,b)) for k in [.1,.9]]
        strip('04 • Stepping stones',*pts,1.07,-.05,.022,'stone')
for i in range(13):
    x=-59.5+i*2.55
    for y in [49.6,61.4]:box('04 • Bay marks',x,y,x+.09,y+4.65,-.01,.028,'stripe')
# Modeled trunks and planting obstacles; indicative only outside the surveyed route.
import scene_exterior
scene_exterior.setup(globals())
tree=scene_exterior.tree
for i in range(15):
    a=i*tau/15
    scene_exterior.palm(R[0]+12*cos(a),R[1]+12*sin(a),.5)
for j in [-1,1]:
    for x in [-55,-51,-44,-39,-34,-30,-27.6]:tree(x,6*j,.84 if x>=-31 else .15)
    for y in [24,33,41,50,62]:tree(-78+7.9*j,y)
for x,y in [(-64,41),(-57,38),(-48,36),(-42,33),(-41,18),(-52,15),(-60,23),(-69,9),(-65,20),(-40,12),(-36,18),(-28,25),(-28,34),(-38,45),(-49,48),(-32,46),(-54,-14),(-47,-17),(-41,-22),(-58,-26),(-69,-28),(-94,-20),(-105,-17),(-93,21),(-102,24),(-92,44)]:tree(x,y)
# Occupied floors, lift lobbies and shaft. Single cabin, translated by the validator.
for i,z in enumerate([F,F+H,T],1):
    g=f'L0{i} • slab'
    for r in [(0,-17,16.9,40.3)] if i==1 else [(0,-1.35,16.9,40.3),(11.3,-17,16.9,-1.35)]:
        box(g,*r,z-.28,z,'stone')
    for r in [(16.9,-17,22,1.8),(16.9,4.3,22,40.3),(19.5,1.8,22,4.3)]:
        box(g,*r,z-.28,z,'stone')
    if i>1:
        box(g,7,-15.47,11.3,-13.53,z-.24,z,'stone') if i==3 else box(g,10.1,-16.78,11.3,-13.53,z-.24,z,'stone')
    g=f'L0{i} • Lift lobby'
    for x,X in [(16.7,17.42),(18.98,21.97)]:
        box(g,x,1.8,X,1.92,z,z+3.55,'core')
    box(g,16.8,-1.94,21.96,-1.8,z,z+3.55,'core')
    for x in [18.2,20.7]:
        for y in [-1.78,1.77]:
            if x==18.2 and y>0:continue
            box(g,x-.65,y-.025,x+.65,y+.025,z,z+2.45,'steel')
    box(g,17.42,1.8,18.98,1.92,z+2.45,z+3.55,'steel')
    zone(f'L{i}_lift_hall',16.8,-1.8,22,1.8,z)
for x in [16.78,19.5]:
    box('07 • Shaft',x,1.92,x+.1,4.45,-.1,13.7,'steel')
box('07 • Shaft',16.78,4.3,19.6,4.43,-.1,13.7,'steel')
car='LiftCar'
box(car,16.93,1.8,19.47,4.27,F-.19,F,'step')
for x in [16.93,19.4]:box(car,x,1.93,x+.07,4.26,F,F+2.46,'steel')
box(car,16.93,4.19,19.47,4.27,F,F+2.46,'steel')
box(car,16.93,1.94,19.47,4.27,F+2.4,F+2.5,'steel')
for x,X in [(16.93,17.43),(18.97,19.47)]:box(car,x,1.94,X,2.02,F,F+2.42,'steel')
# Envelope and lobby landmarks
for r in [(0,-17,.17,-8.8),(0,-3.55,.17,40.3),(0,40.15,22,40.35),(21.82,-17,22,40.35),(0,-17,22,-16.85)]:
    box('Atrium • Glazing',*r,-.05,13.8,'glass' if r[0]!=21.82 else 'sky')
box('06 • Entry lintel',0,-8.8,.17,-3.55,F+3.35,13.8,'glass')
box('06 • Entry underside',0,-17,22,40.3,-.1,F-.28,'core')
box('06 • Gallery service core',16.58,-16.9,16.8,-2,F,13.7,'annex')
box('L01 • Ground north',.18,1.15,14.23,40.15,F,F+H-.28,'annex')
box('L02 • North',.18,1.15,14.23,40.15,F+H,T-.28,'slate')
zone('科研楼西门',-.5,-8.8,.5,-3.55,F)
zone('共享大厅',0,-17,14.3,-1.35,F)
zone('三楼连廊',11.3,-16.8,16.7,-1.35,T)
# Clockwise descent. Open center, faceted guards and two turns.
cx,cy,rr=7,-12.45,2.05
N=30
def tread(k,r=rr):return (cx-r*sin(tau*k/N),cy-r*cos(tau*k/N))
for k in range(2*N):
    z=T-(k+1)*H/N
    p=[tread(k,1.17),tread(k,2.93),tread(k+1,2.93),tread(k+1,1.17)]
    prism('Atrium • Spiral stair',p,z-.31,z,'stone')
# Second-floor landing outside stair radius, connected at southern tangent
prism('L02 • Mid landing',[tread(k,2.93) for k in range(30,24,-1)]+[(10.1,-13.915),(10.1,-16.78),(7,-16.78)],F+H-.24,F+H,'stone')
import scene_interior, scene_lab
scene_lab.build(globals())
scene_interior.build(globals())
scene_exterior.build(globals())
zone('三楼走廊',14.48,-1.8,16.55,40.15,T)
zone('Velabot.AI',.18,15,14.3,31.9,T)
zone('实验室',10,23.54,13,31.9,T)
bake()
batches.clear()
# Event trace, with dwell intervals retained. Graph stores each undirected link once.
points={};edges=[];events=[];walk=[];seen=set()
def node(n,p):
    v=enu(*p)
    if n in points:assert dist(points[n],v)<1e-6
    points[n]=v
def link(a,b,mode='walk'):
    k=tuple(sorted([a,b]))
    if k in seen:return
    seen.add(k)
    edges.append(dict(source=a,target=b,mode=mode,length_m=dist(points[a],points[b])))
def at(t,n,x=None,y=None,z=T,mode='walk'):
    if x is not None:node(n,(x,y,z))
    if walk and walk[-1]!=n:link(walk[-1],n,mode)
    walk.append(n)
    events.append(dict(t_s=round(t,3),node=n))
def outdoor(t,n,x,y,z=0,mode='walk'):at(t,n,x,y,z,mode)
at(0,'lab',11.8,26.35)
at(4,'lab')
at(7,'lab_inside',12.2,23.45)
at(10,'aisle',12.2,22.34)
at(12,'turn',9.25,22.34)
at(15,'desks',9.24,18.64)
at(20,'windows',1.62,18.64)
at(24,'office',1.45,23.85)
at(28,'side_room',2.65,24.79)
at(31,'side_room')
at(35,'glass',9.25,24.64)
at(37,'turn')
at(40,'aisle')
at(43,'vestibule',13.69,22.34)
at(45,'suite_door',14.41,22.34)
at(46,'suite_junction',15.51,22.34)
at(51,'side_passage',15.51,28.4)
at(55,'window_turn',15.51,32.75)
at(57,'window_turn')
at(60,'side_passage')
at(66,'suite_junction')
at(70,'cabinet',15.51,17.56)
at(76,'portal',15.51,10.45)
at(81,'302A',15.51,5.02)
at(87,'landing3',15.51,0)
at(90,'gallery',13.1,-1.95)
at(95,'gallery_mid',13.1,-7.3)
at(102,'south_window',13.1,-14.5)
at(105,'bridge',9.8,-14.5)
at(108,'stair_head',7.18,-14.5)
for k in range(2*N):
    at(108.3+(k+.5)*31/(2*N),f'spiral_{k+1:02}',*tread(k+.5),T-(k+1)*H/N,'stair')
at(140,'foot',6.78,-14.5,F,'stair')
for t,n,x,y in [(142,'kiosk',4.35,-13.3),(145,'reception',4.3,-8.6),(149,'lobby_pause',5.6,-6.45),(152,'branch',6.92,-5.5),(155,'runner',3.8,-5.9),(160,'west_door',0,-6.2),(165,'canopy',-5,-5),(170,'terrace',-7.7,-3.35)]:
    at(t,n,x,y,F)
for j in range(3):outdoor(170.6+.55*j,f'out_step{j}',-8.1-j*.4,-3.35,.14*(3-j),'stair')
outdoor(172.4,'plaza_base',-9.65,-3.35,0,'stair')
outdoor(177,'plaza_axis',-15.5,-.65)
outdoor(183,'gardens',-22.8,0)
outdoor(189,'walkway',-30,0,.013)
outdoor(198,'walkway_mid',-41,0,.013)
outdoor(204,'stone_cross',-47.55,0,.013)
outdoor(210,'planters',-55.46,-1.78,.013)
outdoor(212,'bollard_gap',-56.9,-1.78,.013)
outdoor(213,'bollard_exit',-57.68,-1.78,.013)
for i,p in enumerate(ring[:97]):
    if i%2==0:
        t=214+(i/32*21 if i<=32 else 21+(i-32)/32*24 if i<=64 else 45+(i-64)/32*26)
        outdoor(t,'ring_%03d'%i,*p,.024)
for t,n,x,y in [(290,'north_junction',-78.75,24.5),(294,'cross_path',-78.75,29),(300,'motto_west',-78.1,37),(306,'main_road',-77.45,44.6),(310,'gate_approach',-76.7,50),(312,'turn_east',-74.89,53.45)]:
    outdoor(t,n,x,y,.018)
for j,(p,t) in enumerate(zip(brick,[313,316,319,322,325])):
    outdoor(t,'brick_%d'%j,*p,.021)
for j,(p,t) in enumerate(zip(stones[1:],[330,334,339,343,348,352,357,362,366,369])):
    outdoor(t,'stone_%d'%j,*p,.02)
outdoor(371,'planter_gap',-21.15,17.6)
outdoor(375,'north_plaza',-17,17.15)
outdoor(381,'oval_view',-12,13)
outdoor(388,'exhibit',-9.65,7)
outdoor(391,'in_base',-9.55,4.45)
for j in range(3):outdoor(391.5+j*.58,f'in_step{j}',-8.9+j*.4,4.45,.14*(j+1),'stair')
outdoor(394,'terrace_return',-7.65,4.45,F,'stair')
for t,n,x,y in [(398,'eco_hub',-5,1.1),(404,'entry_turn',-3.12,-4.3)]:
    at(t,n,x,y,F)
at(410,'west_door')
at(415,'runner')
at(419,'branch')
at(423,'north_runner',9.15,-2.62,F)
at(427,'landing1',15.51,0,F)
at(430,'wait',18.2,.32,F)
at(466,'wait')
at(469,'sill1',18.2,1.76,F)
at(471,'car1',18.2,3,F)
at(478,'car1')
at(485,'car2',18.2,3,F+H,'lift')
at(493,'car2')
at(500,'car3',18.2,3,T,'lift')
at(503,'car3')
at(504,'sill3',18.2,1.76)
at(505,'hall3',18.2,.32)
for t,n in [(507,'landing3'),(511,'302A'),(515,'portal'),(521,'cabinet'),(524.5,'suite_junction'),(526,'suite_door'),(527,'vestibule'),(529.35,'aisle')]:at(t,n)
# Additional choices in the same connected component including the step-free terrace access.
def branch(start,items):
    for item in items:
        if isinstance(item,str):n=item
        else:
            n,*p=item;node(n,p)
        link(start,n);start=n
branch('turn_east',[('gate_lane',-75.65,56,.018),('north2',-75.65,68,.018),('gate_end',-75.65,74,.018)])

for i in range(98,128,2):
    node('ring_%03d'%i,(*ring[i],.024));link('ring_%03d'%(i-2),'ring_%03d'%i)
link('ring_126','ring_000')
branch('ring_032',[('rd_axis',*local(626,514),.005),('rd_plaza',*local(625,536),.005),('rd_canopy',*local(623,538),.005)])
branch('ring_064',[('west_lane',*local(551,460),.005),('west_turn',*local(523,463),.005),('west_branch',*local(462,459),.005)])
branch('north_plaza',[('ramp_low',-14.1,30,0),('ramp_high',-7.76,30,F),('upper_path',-6.9,16,F),'terrace_return'])
branch('cross_path',[('cross_mid',*local(658,410),.01),('path_fork',*local(688,406),.01),'stone_6'])
link('plaza_axis','north_plaza')
link('terrace','terrace_return')
branch('spiral_30',[('mid_exit',*tread(29.5,3.53),F+H),('mid_bridge',10.8,-15.96,F+H),('mid_hall',14.85,-15.96,F+H),('landing2',15.51,0,F+H),('hall2',18.2,.32,F+H),('sill2',18.2,1.76,F+H),'car2'])
def mapbranch(start,coords):
    branch(start,[(n,*local(u,v),.005) for n,u,v in coords])
mapbranch('gate_end',[('north_turn',636,318),('north1_turn',510,318),('north1',510,303),('gate_west',511,280)])
mapbranch('gate_lane',[('park_entry',640,350),('parking',690,355),('ne3',717,358),('park_end',734,359),('east_turn',764,357),('undercroft',784,382),('ne',794,394),('east_court',852,455),('se3',942,562)])
mapbranch('se3',[('se_turn',936,591),('south_lane',926,597),('south_exit',765,591),('south',760,615)])
mapbranch('south_exit',[('south_bend',767,557),('south_bend2',763,549),('south_bend3',755,542),('road_A',739,540)])
link('road_A','rd_plaza')
mapbranch('rd_plaza',[('road_B',539,531),('west_elbow',529,526),('west_elbow2',524,516)])
link('west_elbow2','west_turn')
validation=probe(points,edges)
# True north pinhole-free reference projection, matching all 25 source tiles.
cameras={}
def camera(name,pos,target,scale,w,h):
    data=bpy.data.cameras.new(name);obj=bpy.data.objects.new(name,data)
    scene.collection.objects.link(obj);obj.location=pos
    if pos[:2]!=target[:2]:obj.rotation_euler=(Vector(target)-Vector(pos)).to_track_quat('-Z','Y').to_euler()
    data.type='ORTHO';data.ortho_scale=scale;data.clip_end=1800
    cameras[name]=dict(position_m=pos,target_m=target,rotation_xyz_rad=list(obj.rotation_euler),width_m=scale,resolution=[w,h],projection='orthographic')
    return obj
ortho=camera('ortho_amap',uv(640,640,600),uv(640,640),1280*S,1280,1280)
aerial=camera('aerial',enu(-228,277,360),enu(-48,-1,18),388,1680,1220)
from scene_render import prepare, render
prepare(globals())
cal=json.loads((ROOT/'amap_ref/amap_geo_calibration.json').read_text())
cal.update(origin_px=ORIGIN,origin_gcj02_lon_lat=[113.9471,22.553],pixel_convention='upper left edge, u east v south, sample centers at i+0.5',pixel_to_enu=[[S,0,-S*ORIGIN[0]],[0,-S,S*ORIGIN[1]],[0,0,1]],enu_to_pixel=[[1/S,0,ORIGIN[0]],[0,-1/S,ORIGIN[1]],[0,0,1]],ortho_center_m=uv(640,640),z19='placeholder, excluded')
manifest=dict(schema='harbor_360_v1.round1',site='深圳清华信息港',calibration=cal,axes=['east','north','up'],units='metre',buildings=buildings,roads=roads,gates_m=gates,zones_m=zones,cameras=cameras,waypoints_m=points,edges=edges,directed=False,walkthrough=events,planned_path=[a for i,a in enumerate(walk) if i==0 or a!=walk[i-1]],validation=validation,
 video=dict(path='/Users/zhiminwang/Desktop/VID_20261216_120043_00_001.mp4',projection='equirectangular',resolution=[3840,1920],duration_s=529.35),
 gate_access_nodes=dict(zip(gates,['north1','north2','ne3','ne','se3','south'])),gate_point_kind='Amap POI, may mark booth. Use access nodes for travel.',east_service_access='Inferred 4.4 m high passage below mapped building overlap. Unconfirmed elevation and access. Excluded from the recorded walk.',lift=dict(mesh='LiftCar',stops_m=[F,F+H,T],rest_z_m=F,action='Translate cabin by target floor z minus rest_z_m, in Blender world Z. Open-door boarding state. Car on L1 at rest.'),
 limits=['Manual map tracing. Vector at grade and satellite for roof shape. Context is approximate.','Event-based interpolation from panorama observations. No geotagged pose or measured floor plan. Heights and indoor dimensions estimated.','Clearance in the model only. Static environment, doors open, no dynamic people or vehicle obstacles, no gait simulation.'])
for key in baseline:
    if key!='validation':
        assert json.loads(json.dumps(manifest[key]))==baseline[key],key
assert validation['poses']==baseline['validation']['poses']
assert (ROOT/'campus_manifest.json').read_bytes()==frozen
print('Round 1 SHA and all spatial data verified',flush=True)
bpy.ops.export_scene.gltf(filepath=str(ROOT/'scene.glb'),export_format='GLB',export_yup=True,export_cameras=True,export_extras=True)

cycles_finishes(scene, mats)
bpy.ops.wm.save_as_mainfile(filepath=str(ROOT/'scene.blend'))
render(globals())
