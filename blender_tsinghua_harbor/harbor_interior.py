"""Interior fit-out in the calibrated drawing frame. Metres above local floors.
See indoor_reference.py for the source frames. Independent of map and path data.
"""
from math import sin,cos,pi,tau,hypot
import random

finishes={
    'satinSteel':('BBC1C1',.26,.84),'officeWhite':('F1EFEB',.47),
    'charcoal':('24262B',.48),'visionGlass':('DEEFEA',.046,0,.98),
    'frostGlass':('D4E0DC',.39,.01,.64),'downLED':('FFF7E7',.28,0,0,14),
    'panelLED':('FFFBF4',.32,0,0,5),'exitLED':('52FF91',.36,0,0,2.3),
    'walnut':('74432F',.42),'veinStone':('D6CBBE',.26),'skirting':('312F31',.24),
    'polishedTile':('E9E5DB',.089),'darkInlay':('232126',.16),
    'greyMarble':('AEA8A3',.118),'stairRock':('B8B3AF',.24),
    'labCarpet':('97948F',.93),'bronzeLift':('B79778',.25,.84),
    'callLED':('FF3725',.25,0,0,3),'rubber':('32393E',.8),
    'railGreen':('497765',.23,.23),'bowl':('F1EDE6',.2),
    'lance':('195332',.41),'sprout':('428143',.45),
    'marble':('D1CBC3',.118),'mat':('3A4047',.88),'fascia':('F8F7F3',.45),
    'seatPurple':('672852',.21),'cabLight':('FEFBF3',.3,0,0,3),
    'blackBorder':('16161B',.19),'greenRoof':('37704A',.89),
    'wallJoint':('8D8782',.43),'cabCeiling':('DBD9D4',.43),
}
O=(86,-11)
def bladepot(h,b,x,y,z,s=1):
    # Folded, tapering lanceolate leaves. A separate seed keeps the campus unchanged.
    rng=random.Random(int(x*717+y*271))
    def P(a,r,d):return (*h.at((x,y),s*r,a),z+s*d)
    b.rod(P(0,0,0),P(0,0,.42),s*.15,'bowl',16,s*.207)
    h.post(b,x,y,z+s*.419,s*.188,s*.008,'skirting',16)
    for i in range(17):
        a=i*2.4
        v=(i+1)/18
        height=.52+v*.48+rng.uniform(-.13,.1)
        r=.48-v*.32
        pts=[]
        for t in (0,.35,.73,1):
            d=.42+height*(t+(.5-v*.55)*sin(t*pi))
            for side in (-1,0,1):
                w=side*(.014+.064*sin(t*pi))*(.08 if t==1 else 1)
                pts.append(h.add(P(a,.03+r*t*t,d),(s*w*sin(a),-s*w*cos(a),-.28*s*abs(w))))
        b.solid(pts,[(k,k+1,k+4,k+3) for k in (0,1,3,4,6,7)],'lance' if i%4 else 'sprout')

def down(h,b,x,y,z):
    h.post(b,x,y,z-.009,.087,.022,'satinSteel',10)
    h.post(b,x,y,z-.013,.064,.012,'downLED',10)

def band(h,b,center,r1,r2,start,end,base,height,mat,n=4,rise=0):
    # One swept closed solid with shared radial stations. Also used for the soffit.
    pts=[]; faces=[(0,1,2,3)]
    for i in range(n+1):
        a=start+(end-start)*i/n
        pts.extend([(*h.at(center,r,a),base+rise*i/n+dz)
                    for r,dz in ((r1,0),(r2,0),(r2,height),(r1,height))])
        if i:
            for k in range(4):
                p=4*(i-1)+k; q=4*(i-1)+(k+1)%4
                faces.append((p,p+4,q+4,q))
    faces.append(tuple(4*n+j for j in (3,2,1,0)))
    b.solid(pts,faces,mat)

def helical(h,b):
    dt=tau/28
    for j in range(56):
        a=j*dt; c=a+dt; z=h.F+.15*j
        def sweep(r,s,m,offset,height,rise=.15):
            band(h,b,O,r,s,a,c,z+offset,height,m,4,rise)
        # Thin the continuous waist below the nosings to clear the 1F crossing.
        sweep(2.57,4.43,'trim',-.235,.225)
        sweep(2.68,4.31,'stairRock',-.04,.19,0)
        for r,s in ((2.68,2.855),(4.14,4.31)):
            sweep(r,s,'black',.083,.068,0)
        for da in (.011,.021):
            h.strip(b,h.at(O,2.856,a+da),h.at(O,4.14,a+da),.009,z+.15,.001,'skirting')
        for r in (2.64,4.36):
            outer=r>4
            if outer and j%28 in (0,27):continue
            sweep(r-.074,r+.074,'stairRock',-.055,.255)
            sweep(r-.012,r+.012,'visionGlass',.20,.86)
            sweep(r-.013,r+.013,'railGreen',1.053,.009)
            # Paired spider clamps link each curved glass panel to a flat stainless upright.
            def support(t):
                p=h.at(O,r,t)
                h.strip(b,h.at(O,r-.045,t),h.at(O,r+.045,t),.042,z+.17+(t-a)/dt*.15,.95,'steel')
                for d in (.31,.91):
                    start=z+d+(t-a)/dt*.15
                    b.rod((*h.at(O,r-.057,t),start),(*h.at(O,r+.057,t),start),.037,'silver',8)
            if j%2==0 or (outer and j%28==1):support(a)
            if outer and j%28==26:support(c)
            for i in range(4):
                def pt(k):return (*h.at(O,r,a+dt*k/4),z+1.115+.15*k/4)
                b.rod(pt(i),pt(i+1),.043,'silver',10)
    for z in (h.F+4.2,h.L):
        h.wall(b,88.83,90.57,-11.97,-11,z-.18,z,'stairRock')
        if z==h.L:
            h.wall(b,88.83,90.57,-11,-10.04,z-.18,z,'stairRock')
        else:
            h.prism(b,[(90.43,-11),(90.57,-11),(90.57,-10.04),(90.33,-10.04)],z-.18,.18,'stairRock')

def gallery(h,b):
    for z in (h.F+4.2,h.L):
        # Bow the gallery edge out over the lobby, rolling into a straight stair landing.
        stations=[(90.52,-17),(90.52,-12),(90.52,-10)]
        stations += [(90.52-1.75*sin(pi*i/26)**2,-10+.5*i) for i in range(1,27)]
        h.wall(b,90.52,112,-17,40,z-.38,z,'marble')
        h.wall(b,80.95,90.52,3,40,z-.38,z,'marble')
        for i,(p,q) in enumerate(h.pairs(stations)):
            if i>=2:
                h.prism(b,[p,q,(90.52,q[1]),(90.52,p[1])],z-.37,.37,'marble')
                h.prism(b,[p,q,(91.97,q[1]),(91.97,p[1])],z-.42,.061,'fascia')
                h.strip(b,p,q,.156,z-.434,.089,'satinSteel')
            if i==1:continue
            for w,base,height,m in ((.15,-.55,.62,'fascia'),(.055,.065,.08,'steel'),(.018,.14,1,'visionGlass')):
                h.strip(b,p,q,w,z+base,height,m)
            b.rod((*p,z+1.15),(*q,z+1.15),.044,'silver',10)
            for dy in range(5 if i==0 else int(i%2==0)):
                h.post(b,p[0],p[1]+dy,z+.11,.024,1.04,'steel',8)
            if i%3==0:
                down(h,b,p[0]+.48,p[1]+.15,z-.42 if i>=2 else z-.38)
            h.strip(b,(p[0]+.25,p[1]),(q[0]+.25,q[1]),.22,z,.007,'darkInlay')
        for y in (-16,-14,-8.7,-6.6,-4.5,-2.4,-.3,1.8):
            bladepot(h,b,90.93-1.75*sin(pi*(y+10)/13)**2 if y>-10 else 90.96,y,z,.91)
        for y in (-16.55,-10.46,-3.53,2.54):
            b.box(76.4,y,z-4.2,.72,.72,4.2,'veinStone')
        b.box(76.4,-7,z-.6,.68,20,.61,'veinStone')
        for x in (79,85,91):
            b.box(x,-16.66,z-4.2,.74,.62,4.2,'veinStone')
        b.box(85,-16.65,z-.56,18,.65,.56,'veinStone')
        h.strip(b,(80.95,3),(90.52,3),.135,z-.55,.61,'fascia')
        h.strip(b,(80.95,3),(90.52,3),.03,z+.06,1.05,'visionGlass')
        b.rod((80.95,3,z+1.14),(90.52,3,z+1.14),.048,'silver')
        # Jointed service core and glazed doors lining the walk to the stair.
        for y0,y1 in ((-17,-14),(-11.6,-7),(-4.8,-1.7)):
            b.box(94.14,(y0+y1)/2,z,.27,y1-y0,3.78,'veinStone')
            b.box(93.99,(y0+y1)/2,z,.03,y1-y0,.13,'skirting')
            for j in range(1,5):
                b.box(93.999,(y0+y1)/2,z+j*.75,.007,y1-y0,.008,'wallJoint')
        for y in (-12.8,-5.9):
            b.box(94.26,y,z,.04,2.4,3.76,'frostGlass')
            for k in (-1,0,1):b.box(94.02,y+k*1.08,z,.16,.06,3.76,'charcoal')
            for k in (-1,1):h.post(b,93.93,y+k*.13,z+.68,.023,1.12,'satinSteel')
            b.box(94.02,y,z+2.48,.16,2.18,.07,'charcoal')
        b.box(93.08,-9.35,z+3.38,2.1,15.3,.28,'officeWhite')
        for j in range(9):down(h,b,92.85,-16.1+j*1.7,z+3.38)
        for y in (-15.6,-9.6,-2.2):
            b.box(92.55,y,z,3.05,.16,.009,'darkInlay')
    helical(h,b)

def threshold(h,b):
    F=h.F
    for side in (-1,1):
        y=-7+side*2.32
        b.box(76.13,y,F,.13,.11,3.5,'satinSteel')
        b.box(76.39,y,F,.41,.25,3.51,'veinStone')
        # Leaves held open, hardware outside the verified 1F axis.
        y=-7+side*1.83
        b.box(76.86,y,F+.03,1.67,.022,3.22,'visionGlass')
        for t in (76.055,77.675):b.box(t,y,F+.03,.046,.058,3.22,'satinSteel')
        for t in (.03,3.16):b.box(76.86,y,F+t,1.67,.07,.1,'satinSteel')
        b.box(76.86,y,F+1.08,1.67,.025,.085,'frostGlass')
        for k in (-1,1):h.post(b,77.49,y+.095*k,F+.57,.021,1.32,'satinSteel')
        for t in (.68,1.76):b.rod((77.49,y-.09,F+t),(77.49,y+.09,F+t),.018,'satinSteel')
    b.box(76.18,-7,F+3.27,.38,5.26,.29,'satinSteel')
    b.box(76.21,-7,F+3.56,.54,5.42,.53,'veinStone')
    b.box(76.5,-7,F+3.65,.03,.46,.18,'charcoal')
    h.sign(h.IN,'出口','EXIT',(76.53,-7,F+3.74),(1,0),.34,.13,'exitLED')
    for i in range(35):b.box(73.43+.092*i,-7,F+.022,.017,4.9,.005,'rubber')
    for x in (75.85,76,76.15):b.box(x,-7,F+.022,.06,3.56,.005,'satinSteel')
    # Bolted spiders at the four corners of each glazing module.
    for start,end,lo,rows in [(-17,-10.5,F,7),(-3.5,3,F,7),(-10.5,-3.5,4.45,5)]:
        for j in range(1,5):
            y=start+(end-start)*j/5
            for k in range(1,rows):
                z=lo+(12.9-lo)*k/rows
                for u in (-1,1):
                    for v in (-1,1):
                        p=(76.072,y+u*.112,z+v*.11)
                        b.rod((76.21,y,z),p,.014,'satinSteel',5)
                        b.rod(p,(76.037,p[1],p[2]),.037,'satinSteel',7)
    for i in range(10):
        for j in range(11):
            x,y=76+1.8*i,-17+1.8*j
            p=x+.9,y+.9,12.51
            for k in (0,1):
                for l in (0,1):b.rod(p,(x+k*1.8,y+l*1.8,12.94),.026,'satinSteel',6)
            if i<9:b.rod(p,(p[0]+1.8,p[1],p[2]),.032,'steel',6)
            if j<10:b.rod(p,(p[0],p[1]+1.8,p[2]),.032,'steel',6)

def lift(h,b,z):
    # Paired lift bank, one car at each observed stop. Keep the used doorway open.
    for y0,y1 in ((-9,-4.08),(-1.93,-1.06),(1.06,8.5)):
        b.box(100.12,(y0+y1)/2,z,.37,y1-y0,3.78,'veinStone')
        for k in range(1,5):b.box(99.931,(y0+y1)/2,z+k*.74,.01,y1-y0,.008,'wallJoint')
    for y in (0,-3):
        for s in (-1,1):
            b.box(99.91,y+s*.899,z,.33,.225,2.88,'bronzeLift')
            b.box(100.01,y+s*.763,z,.27,.055,2.36,'satinSteel')
            w=.721 if y else .129
            b.box(100.07,y+s*(.369 if y else .68),z+.015,.056,w,2.33,'satinSteel')
            b.box(100.031,y+s*(.013 if y else .616),z+.015,.012,.015,2.33,'skirting')
        b.box(99.91,y,z+2.35,.34,2.025,.53,'bronzeLift')
        b.box(100.04,y,z+2.88,.27,2.16,.78,'veinStone')
        for v in (99.82,99.94,100.06):
            b.box(v,y,z,.102,1.56,.012,'satinSteel')
        b.box(99.726,y,z+2.48,.025,.27,.162,'visor')
        h.sign(h.IN,'3' if z==h.L else '1','F',(99.704,y,z+2.56),(-1,0),.092,.12,'callLED')
    b.box(99.884,-1.5,z+1.48,.145,.95,.19,'bronzeLift')
    b.box(99.91,-1.5,z+.93,.088,.15,.45,'satinSteel')
    for dz in (1.04,1.23):
        b.rod((99.862,-1.5,z+dz),(99.844,-1.5,z+dz),.045,'visor')
        b.rod((99.845,-1.5,z+dz),(99.84,-1.5,z+dz),.026,'callLED' if dz==1.23 else 'silver')
    b.rod((99.922,-1.5,z+2.16),(99.88,-1.5,z+2.16),.22,'ink',28)
    h.sign(h.IN,'3F' if z==h.L else '1F','F',(99.86,-1.5,z+2.16),(-1,0),.27,.21,'brass')
    # Brushed, panelled car, wraparound rail, control column, notice and light diffuser.
    b.box(101.18,0,z,2.12,2.2,.016,'greyMarble')
    b.box(102.28,0,z,.10,2.29,2.63,'charcoal')
    for j in range(3):
        b.box(102.2,(j-1)*.736,z+.1,.065,.727,2.47,'satinSteel')
    b.box(102.094,0,z+.87,.08,2.14,.079,'satinSteel')
    for s in (-1,1):
        b.box(101.14,s*1.147,z,2.29,.1,2.66,'skirting')
        for j in range(4):b.box(100.285+j*.55,s*1.098,z+.1,.54,.078,2.49,'satinSteel')
        b.box(101.18,s*.997,z+.87,1.89,.08,.079,'satinSteel')
        for x in (100.4,101.95):b.box(x,s*1.045,z+.86,.05,.095,.1,'satinSteel')
        b.box(101.14,s*.75,z+2.587,1.97,.26,.024,'cabLight')
        b.box(101.14,s*.49,z+2.587,1.97,.026,.024,'bronzeLift')
    b.box(101.14,0,z+2.61,2.31,2.36,.09,'cabCeiling')
    b.box(100.51,-1.034,z+.61,.265,.046,1.45,'charcoal')
    for j in range(6):
        for i in (-1,1):b.rod((100.51+i*.056,-1.01,z+.84+j*.105),(100.51+i*.056,-.99,z+.84+j*.105),.032,'downLED' if j==1 and i<0 else 'silver')
    b.box(100.51,-1.005,z+1.65,.18,.016,.16,'visor')
    b.box(101.44,1.042,z+1.12,.49,.018,.81,'blue')
    b.box(101.44,1.03,z+1.2,.46,.012,.32,'paint')
    b.box(101.44,1.03,z+1.01,.46,.012,.15,'yellow')
    for j in range(8):b.box(101.44,1.02,z+1.23+.035*j,.37,.012,.008,'ink')
    # Lift hall side walls, ceiling baffles and black granite thresholds.
    b.box(97,-4.42,z,6,.4,3.72,'veinStone')
    if z==h.L:
        b.box(96.14,-4.199,z+.072,.99,.042,2.61,'hallWindow')
        for dx in (-.51,0,.51):b.box(96.14+dx,-4.16,z,.035,.057,2.68,'satinSteel')
        b.box(96.14,-4.15,z+.984,1.06,.061,.052,'satinSteel')
    b.box(98.83,1.76,z,2.28,.35,3.65,'veinStone')
    b.box(97.17,-1.11,z+3.21,5.69,6.19,.31,'officeWhite')
    b.box(98.42,-1.31,z+3.15,1.27,5.56,.07,'visor')
    for j in range(41):b.box(98.42,-4+j*.135,z+3.097,1.27,.071,.061,'charcoal')
    for x in (96.22,98.42,99.48):
        for j in range(4):down(h,b,x,-3.53+1.47*j,z+(3.096 if x==98.42 else 3.207))
    for y in (-4.08,1.45):b.box(98.27,y,z,3.42,.23,.009,'darkInlay')
    b.box(96.9,1.86,z,1.9,.13,.008,'darkInlay')
    for y in (-3.98,1.41):b.box(97.47,y,z,.23,.24,3.18,'greyMarble')
    b.box(97.47,-1.29,z+3,.24,5.51,.21,'greyMarble')
    for x in (97.98,99.19):bladepot(h,b,x,-3.72,z,.93)
    b.box(98.59,-4.19,z+1.24,.81,.068,1.11,'ink')
    b.box(98.59,-4.15,z+2.13,.81,.026,.19,'paint')
    for j in range(7):
        b.box(98.59,-4.148,z+1.35+.105*j,.61,.012,.009,'silver')
        b.box(98.26,-4.144,z+1.35+.105*j,.053,.021,.07,'red')
    if z==h.F:b.box(96.13,2.09,z,7.58,.26,3.87,'veinStone')
    else:b.box(93.93,2.09,z,2.13,.26,3.7,'veinStone')

def logo(h,b,p,normal,w):
    x,y,z=p; u,v=normal
    def point(a,d):return (x-v*a*w,y+u*a*w,z+d*w)
    for j in range(6):
        def corner(k):return point(-.36+.144*cos(k*pi/3),.143*sin(k*pi/3))
        b.solid([point(-.345,.016),corner(j),corner(j+1)],[(0,1,2)],['violet','ink','violet','seatPurple','violet','skirting'][j])
    h.sign(h.IN,'力合','LEA',point(-.046,.055),normal,w*.268,w*.123,'charcoal')
    h.sign(h.IN,'科创','GUER',point(.23,.055),normal,w*.268,w*.123,'charcoal')
    h.sign(h.IN,'Leaguer','Leaguer',point(.09,-.064),normal,w*.54,w*.109,'charcoal')

def lobby(h,b):
    F=h.F
    h.wall(b,79.36,112,3,40,.03,F,'marble')
    h.wall(b,76,112,-17,3,.03,F,'marble')
    h.wall(b,94,112,-35,-17,.03,F,'marble')
    h.line(b,[(77.12,-7),(80,-7),(91,0),(99.78,0)],1.94,F,.012,'mat')
    h.line(b,[(78.7,-7.24),(85,-5.42),(91.15,-5.42),(92.11,-9.72)],1.67,F,.016,'mat')
    h.strip(b,(78.06,-7.7),(81.16,-12.46),1.66,F,.018,'mat')
    for y in (-16.05,1.34,-1.51):b.box(87,y,F,21,.196,.005,'darkInlay')
    for x in (77.07,90.64,93.64):b.box(x,-7,F,.195,18,.006,'darkInlay')
    # Faceted white Leaguer pavilion under the gallery (02:10, 06:32).
    polygon=[(77.22,-2.82),(82.5,-2.82),(85.63,-1.19),(86.28,.08),(86.28,2.67),(77.22,2.67)]
    h.prism(b,polygon,F,.09,'skirting')
    h.prism(b,polygon,F+.09,3.26,'officeWhite')
    h.prism(b,[(77.32,-2.71),(82.45,-2.71),(85.52,-1.08),(86.18,.18),(86.18,2.55),(77.32,2.55)],F+3.35,.04,'greenRoof')
    logo(h,b,(79.68,-2.84,F+2.02),(0,-1),1.41)
    for a,c in [((77.26,3.18),(78.2,.12)),((78.2,.12),(82.4,.12)),((81.02,.12),(82.46,3.29))]:
        b.rod((a[0],-2.824,F+a[1]),(c[0],-2.824,F+c[1]),.006,'wallJoint',5)
    for i in (0,1):
        p,q=[h.mix(polygon[1],polygon[2],t) for t in (.136+.37*i,.494+.37*i)]
        h.strip(b,p,q,.11,F+.09,2.19,'frostGlass')
        h.strip(b,p,q,.14,F+2.27,.09,'satinSteel')
    # Reception counter and staff workstation nestled against the outside curve.
    for r,s,z,d,m in [(4.47,5.19,0,.12,'satinSteel'),(4.5,5.26,.12,.56,'fascia'),
                      (5.12,5.35,.68,.39,'officeWhite'),(4.43,5.18,.72,.054,'bowl'),(5.07,5.39,1.07,.045,'bowl')]:
        band(h,b,O,r,s,2.44,2.91,F+z,d,m,26)
    logo(h,b,(*h.at(O,5.373,2.81),F+.89),(cos(2.81),sin(2.81)),.76)
    for a in (2.54,2.79):
        x,y=h.at(O,4.89,a)
        b.box(x,y,F+.775,.19,.32,.023,'charcoal')
        h.post(b,x,y,F+.79,.023,.23,'satinSteel')
        b.box(x,y,F+.948,.056,.54,.32,'charcoal')
        b.box(x+.03,y,F+.969,.012,.493,.26,'ink')
        b.box(x+.26,y,F+.779,.134,.36,.019,'charcoal')
        x,y=h.at(O,4.16,a)
        h.post(b,x,y,F,.05,.44,'satinSteel')
        b.orb((x,y,F+.475),(.27,.25,.077),'charcoal')
        b.box(x+.22,y,F+.48,.082,.43,.48,'charcoal')
    bladepot(h,b,83.04,-8.1,F,1.02)
    for x,y in [(81.12,-8.61),(81.43,-8.13)]:
        b.box(x,y,F+1.11,.14,.26,.014,'satinSteel')
        b.box(x,y,F+1.124,.023,.225,.17,'officeWhite')
        b.box(x-.014,y,F+1.18,.004,.19,.034,'blue')
    # Veined backdrop, downlights and raised building lettering.
    b.box(93.99,-5.31,F,.4,6.52,3.93,'officeWhite')
    b.box(93.76,-5.31,F,.09,6.52,.108,'skirting')
    h.sign(h.IN,'深圳清华信息港','TUS INFORMATION HARBOR',(93.745,-5.32,F+2.33),(-1,0),4.15,.42,'brass')
    h.sign(h.IN,'SHENZHEN TSINGHUA INFORMATION HARBOR','HARBOR',(93.742,-5.32,F+1.89),(-1,0),4.05,.16,'bronzeLift')
    for i in range(7):down(h,b,91.19,-8.4+i*1.32,F+3.82)
    for x in (92.33,93.33):bladepot(h,b,x,-2.54,F,1.28)
    b.box(94.07,-13.92,F,.36,6.12,3.85,'veinStone')
    # Yellow self-service shop with stocked shelves and transparent display.
    x,y=79.1,-15.06
    b.box(x,y,F,3.25,2.53,.52,'ochre')
    b.box(x,y,F+.52,3.18,2.45,2.16,'officeWhite')
    b.box(x,y,F+2.67,3.34,2.62,.19,'ochre')
    b.box(x,y+1.45,F+.54,3.18,.028,2.07,'visionGlass')
    for i in range(4):
        b.box(x-1.57+i*1.05,y+1.36,F+.51,.043,.25,2.16,'satinSteel')
    for j in range(5):
        b.box(x,y+1.33,F+.54+j*.39,3.18,.26,.034,'trim')
        for i in range(15):
            b.box(x-1.41+i*.2,y+1.33,F+.58+j*.39,.157,.14,.21+(i*7+j)%4*.026,('red','jade','blue','ochre','paint')[(j*7+i//2)%5])
            b.box(x-1.41+i*.2,y+1.41,F+.63+j*.39,.146,.01,.059,'paint')
    # Pearl seats at the curtain wall and queue equipment beside the entrance.
    for j in range(10):
        x=80.97+j*.72
        h.post(b,x,-16.06,F,.21,.11,'skirting')
        b.orb((x,-16.06,F+.25),(.351,.35,.26),'seatPurple' if j in (0,1,9) else 'bowl',14,8)
    for j in range(4):
        y=-14.6+j*.63
        b.box(76.86,y,F,.47,.56,.83,'blue' if j!=1 else 'red')
        b.box(76.86,y,F+.82,.51,.59,.06,'satinSteel')
        b.box(76.86,y,F+.88,.27,.37,.01,'charcoal')
    for y in (-10.69,-11.57):
        h.post(b,77.59,y,F,.169,.045,'satinSteel')
        h.post(b,77.59,y,F,.028,.93,'satinSteel')
    b.box(77.59,-11.13,F+.79,.018,.88,.066,'skirting')
    b.box(77.29,-10.08,F,.48,.47,.83,'officeWhite')
    b.box(77.29,-10.08,F+.83,.195,.469,.88,'satinSteel')
    b.box(77.4,-10.08,F+1.07,.035,.39,.51,'visor')
    b.box(77.43,-10.08,F+1.09,.024,.34,.39,'blue')
    for z in (F,h.L):lift(h,b,z)

def build(h):
    h.PALETTE.update(finishes)
    threshold(h,h.BATCHES['Atrium • spider glazing and layered threshold'])
    lobby(h,h.Batch(h.IN,'L01 • marble lobby, runners, lift cabin'))
    gallery(h,h.Batch(h.IN,'Atrium • galleries and helical stair'))
    b=h.Batch(h.IN,'L03 • lab suite and corridor')
    import harbor_lab,harbor_corridor
    harbor_lab.build(h,b)
    harbor_corridor.build(h,b)
