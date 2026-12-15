"""Third-floor robotics suite, visual estimates from indoor 0–50s and 454–458s."""
from math import cos, sin, tau
from random import Random


def build(h, b):
    rng = Random(456)
    h.PALETTE.update({
        'robotJoint': ('313438', .34, .18), 'labMesh': ('767778', .94), 'labSeat': ('BAB9B2', .91),
        'labSlate': ('3C4147', .82), 'labFrame': ('DEDFDA', .38),
        'labLCD': ('131720', .19, .13), 'labPaper': ('DFEAFC', .42, 0, 0, .84),
        'labUI': ('8399C5', .44, 0, 0, .38), 'labLogo': ('153F9F', .26, .12),
        'labKraft': ('B88F60', .86), 'labOak': ('D7B383', .51),
        'labBlind': ('BBC4C5', .52, .13), 'labDay': ('D8F3FF', .48, 0, 0, 1.5),
        'labCurtain': ('F1EEE5', .84), 'labTape': ('F0AE24', .5),
    })
    base = h.L + .025
    white, black, metal = 'officeWhite', 'charcoal', 'satinSteel'

    def p(x, y, z):
        return x, y, base+z

    def box(x, y, z, w, d, height, mat=white):
        b.box(x, y, base+z, w, d, height, mat)

    def rod(a, c, r, mat=black, n=6, tip=None):
        b.rod(p(*a), p(*c), r, mat, n, tip)

    def post(x, y, z, r, height, mat=black, n=10, tip=None):
        rod((x,y,z),(x,y,z+height),r,mat,n,tip)

    def orb(x, y, z, a, c, d, mat, n=8):
        b.orb(p(x,y,z),(a,c,d),mat,n,10 if mat=='robotJoint' else 5)

    def label(s, alt, x, y, z, w, height, mat=black, side=1):
        h.sign(h.IN,s,alt,p(x,y,z),(side,0),w,height,mat)

    # Keep the existing 84→89 m aisle and the diagonal into the vestibule clear.
    h.wall(b,81.4,94.91,14,32,h.L,base,'labCarpet')
    box(88.155,23,3.30,13.51,18,.08)
    for y in (14.06,31.94):
        box(88.155,y,0,13.51,.12,3.30)
        box(88.155,y,0,13.51,.15,.082,'skirting')
    box(81.46,23,0,.12,17.76,3.30)
    box(81.52,23,0,.03,17.76,.082,'skirting')
    for j in range(9):
        y = 15.32+1.91*j
        box(81.54,y,.78,.028,1.89,2.22,'labDay')
        box(81.60,y,1.01 if j%3 else .81,.038,1.858,2.21 if j%3 else 2.41,'labCurtain')
        box(81.60,y,.98 if j%3 else .78,.043,1.86,.031,'labBlind')
    # Recessed black baffles with transverse linear luminaires.
    box(86.25,22.5,3.28,8.5,12,.02,black)
    for j in range(76):
        box(82.05+j*.112,22.5,3.17,.054,12,.111,'portal')
    for x in (84.3,88.4):
        for j in range(8):
            y=17.25+j*1.50
            box(x,y,3.14,3.46,.115,.05,'labFrame')
            for k in (-1,0,1):
                box(x+k*1.136,y,3.136,1.12,.09,.005,'panelLED')
    for x in (82.6,84.55,86.5,88.45,90.4,92.35,94.22):
        for y in (15.15,17.2,19.25,21.3,23.35,25.4,27.45,29.5,31.15):
            if x<90.5 and 16.5<y<28.5:
                continue
            post(x,y,3.282,.085,.018,'labFrame',14)
            post(x,y,3.278,.066,.005,'downLED',14)

    # Flush acoustic perimeter tiles and recessed square troffers.
    for x0,x1,y0,y1 in ((81.45,94.9,14.1,16.5),(81.45,94.9,28.5,31.9),(90.5,94.9,16.5,28.5)):
        for i in range(1,int((x1-x0)/.6)+1):
            box(x0+.6*i,(y0+y1)/2,3.295,.009,y1-y0,.005,'labBlind')
        for j in range(1,int((y1-y0)/.6)+1):
            box((x0+x1)/2,y0+.6*j,3.295,x1-x0,.009,.005,'labBlind')
    for y in (27.6,30.6):
        box(93.2,y,3.274,1.2,.6,.025,'labFrame')
        box(93.2,y,3.27,1.14,.54,.008,'panelLED')
    box(81.665,21.58,2.68,.078,.61,.22,black)
    label('← 出口','EXIT',81.712,21.58,2.79,.47,.141,'exitLED')
    box(81.67,16.46,0,.088,1.19,2.3,'walnut')
    box(81.724,16.83,.95,.076,.192,.032,metal)
    # Reception return, raised lettering and the two lobes of the blue V.
    box(91.78,23.66,0,.20,4.60,3.30,'veinStone')
    box(93.395,25.91,0,3.03,.10,3.30)
    label('Velabot.AI','Velabot.AI',91.897,23.86,2.16,1.93,.31)
    label('远行光年科技（深圳）有限公司','Velabot.AI Shenzhen',91.897,23.54,1.71,2.84,.166)
    for outline in [
        [(22.47,1.928),(22.313,2.291),(22.431,2.27),(22.538,2.214)],
        [(22.492,1.914),(22.627,2.24),(22.718,2.39),(22.891,2.49),(22.75,2.16),(22.644,2.02)]
    ]:
        n=len(outline)
        b.solid([p(x,y,z) for x in (91.882,91.92) for y,z in outline],
                [tuple(range(n)),tuple(reversed(range(n,2*n)))]+
                [(j,n+j,n+(j+1)%n,(j+1)%n) for j in range(n)],'labLogo')
    for y in (22.1,23,23.9,24.8):
        box(92.54,y,3.25,.12,.25,.05,black)
        box(92.54,y,3.245,.07,.19,.006,'downLED')
    box(92.14,23.78,0,.39,1.51,.192,'labKraft')
    for y in (23.10,23.57,24.05,24.48):
        box(92.14,y,0,.395,.014,.195,black)
    box(92.339,23.9,.068,.005,.096,.07)
    post(92.28,25.35,0,.15,.34,'portal',14,.202)
    for j in range(5):
        a=j*tau/5
        x,y=92.28+.17*cos(a),25.35+.17*sin(a)
        z=1.24+.185*j
        rod((92.28,25.35,.32),(x,y,z),.032,'bark',7,.011)
        for k in range(6):
            t=k*tau/6
            orb(x+.15*cos(t),y+.15*sin(t),z+rng.uniform(-.12,.12),.151,.134,.106,'leaf'+str(k%3),6)
    # TV on a wheeled stand opposite the reception lettering.
    box(94.56,22.92,.055,.48,.69,.043,black)
    for y in (22.7,23.14):
        box(94.65,y,.095,.046,.032,1.4,black)
    box(94.58,22.92,1.04,.07,1.42,.81,black)
    box(94.54,22.92,1.062,.01,1.38,.77,'labLCD')

    # Office fronts, integral venetian blinds and a small meeting room.
    def partition(x,y,length,count,across=False):
        def pane(s,z,w,d,height,mat):
            if across:
                box(x+s,y,z,w,d,height,mat)
            else:
                box(x,y+s,z,d,w,height,mat)
        span=length/count
        for j in range(count):
            pane((j+.5)*span,.04,span-.026,.034,3.18,'frostGlass' if j else 'visionGlass')
        for j in range(count+1):
            pane(j*span,0,.038,.09,3.30,black)
        for z in (0,3.22):
            pane(length*.5,z,length,.095,.078,black)
        for j in range(62):
            pane((length+span)*.5,.15+j*.048,length-span,.05,.020,'labBlind')
        pane(.83*span,.9,.025,.154,.79,black)

    partition(91.78,25.96,5.92,6)
    partition(88.94,27.34,4.54,4)
    partition(88.94,27.34,2.84,3,True)
    box(90.35,29.66,.72,1.08,2.7,.047,'labOak')
    for y in (28.7,30.63):
        box(90.35,y,0,.78,.08,.72,metal)
    box(93.42,29.13,.71,1.18,2.76,.055)
    for y in (28,30.2):
        box(93.42,y,0,.76,.085,.71,metal)
    for x,y in ((91.64,26.23),(88.80,27.59)):
        box(x,y,.29,.06,.38,.166,black)
        label('← 出口','EXIT',x-.042,y,.376,.30,.10,'exitLED',-1)
    for x,y in ((88.46,31.56),(89.65,31.56),(90.84,31.56),(82.87,14.43)):
        box(x,y,0,1.19,.61,3.29,'walnut')
        for s in (-1,1):
            for z,height in ((.08,.71),(.81,2.4)):
                box(x+s*.295,y+(.32 if y<20 else -.32),z,.578,.037,height,'walnut')
                box(x+s*.061,y+(.355 if y<20 else -.355),z+height*.47,.018,.042,.16,black)

    def chair(x,y,angle,tint):
        # A swivel base, shaped seat, lumbar opening, curved back and headrest.
        def local(u,v,z):
            return x+u*cos(angle)-v*sin(angle),y+u*sin(angle)+v*cos(angle),z
        def strut(a,c,r,mat='labFrame'):
            rod(local(*a),local(*c),r,mat)
        post(x,y,.086,.044,.31,metal)
        post(x,y,.11,.057,.151,'portal')
        for i in range(5):
            t=angle+i*tau/5
            u,v=x+.304*cos(t),y+.304*sin(t)
            rod((x,y,.165),(u,v,.069),.036,'labFrame',5,.022)
            rod((u-.026*sin(t),v+.026*cos(t),.037),(u+.026*sin(t),v-.026*cos(t),.037),.037,black,8)
        def cushion(u,v,z,w,d,height,mat):
            # Rounded corner perimeter swept through a vertical section.
            pts=[]
            for dz,r in ((0,.83),(.027,1),(height-.022,.995),(height,.87)):
                for j in range(12):
                    a=tau*j/12
                    dx,dy=cos(a),sin(a)
                    pts.append(p(*local(u+w*r*.5*dx/(abs(dx)+.0001)**.46,
                                        v+d*r*.5*dy/(abs(dy)+.0001)**.46,z+dz)))
            faces=[tuple(reversed(range(12))),tuple(range(36,48))]
            for k in range(3):
                for j in range(12):
                    i,l=k*12+j,k*12+(j+1)%12
                    faces.append((i,l,l+12,i+12))
            b.solid(pts,faces,mat)
        cushion(0,0,.374,.482,.485,.102,tint)
        for s in (-1,1):
            v=s*.245
            strut((0,v*.74,.391),(.036,v,.634),.022)
            strut((-.112,v,.65),(.116,v,.65),.033,tint)
            strut((.05,0,.388),(.258,v*.77,.566),.022)
            strut((.258,v*.77,.566),(.313,v*.86,.98),.023)
        strut((.256,-.18,.562),(.256,.18,.562),.049,tint)
        cushion(.265,0,.659,.094,.421,.34,'labMesh' if tint=='labSeat' else tint)
        strut((.31,0,.842),(.359,0,1.111),.027)
        cushion(.303,0,1.063,.136,.291,.139,tint)

    def desk(x,y,s,i):
        def part(u,v,z,w,d,height,mat=white):
            box(x+s*u,y+s*v,z,w,d,height,mat)
        part(0,0,.714,.75,1.44,.036)
        part(-.058,0,.635,.091,1.33,.079,'labFrame')
        for t in (-.622,.622):
            part(0,t,.018,.675,.067,.03)
            part(0,t,.048,.115,.071,.47)
            part(0,t,.518,.097,.063,.196,'labFrame')
        if i%3==0:
            part(.029,-.452,.045,.52,.353,.574,'labFrame')
            for j in range(3):
                part(.301,-.452,.07+j*.173,.028,.336,.161)
                part(.32,-.452,.191+j*.173,.014,.115,.012,metal)
        else:
            part(-.134,-.45,.01,.431,.206,.466,'portal')
            part(.087,-.45,.01,.015,.199,.459,black)
            part(.097,-.45,.372,.006,.044,.006,'pulse')
        for j in range(1+(i%3!=1)):
            v=(-.313+j*.62) if i%3!=1 else 0
            part(-.204,v,.751,.201,.215,.014,black)
            part(-.238,v,.765,.041,.049,.36,black)
            part(-.17,v,.903,.047,.612,.362,black)
            on=(i+j)%4==0 or (s>0 and i==1)
            part(-.144,v,.921,.008,.597,.334,'labPaper' if on else 'labLCD')
            if on:
                part(-.138,v,1.227,.005,.597,.026,'labUI')
                part(-.138,v,.924,.005,.596,.012,'labLogo')
                for k in range(7):
                    width=rng.uniform(.118,.41)
                    part(-.138,v-.25+width/2,1.177-.027*k,.003,width,.006,'labUI')
            part(-.14,v-.262,.91,.004,.008,.003,'led')
        part(.204,-.044,.751,.151,.437,.016,black)
        for k in range(5):
            part(.149+.027*k,-.046,.767,.019,.418,.005,'portal')
        part(.198,.30,.751,.182,.148,.004,'labSlate')
        orb(x+s*.204,y+s*.3,.777,.051,.032,.025,black)
        for k in range(3):
            part(.108,-.505,.751+k*.017,.197,.136,.016,('labOak','labUI','trim')[k])
        for k in range(3):
            u,v=rng.uniform(-.255,.23),.42+.102*k
            height=rng.uniform(.105,.228)
            post(x+s*u,y+s*v,.75,.039,height,('labTape','labFrame','labBlind','labLogo')[(i+k)%4],9)
            post(x+s*u,y+s*v,.75+height,.033,.012,black,8)
        # slack cable from the back of the display to the under-desk tray
        wire=[(-.2,.06,1.05),(-.36,.10,.84),(-.388,.18,.73),(-.34,.22,.534),(-.08,.1,.632)]
        for a,c in zip(wire,wire[1:]):
            rod((x+s*a[0],y+s*a[1],a[2]),(x+s*c[0],y+s*c[1],c[2]),.005,black,4)
        chair(x+s*rng.uniform(.68,.87),y+rng.uniform(-.125,.125),
              (0 if s>0 else tau/2)+rng.uniform(-.49,.49),'labSeat' if i%3 else 'labSlate')

    for i,y in enumerate((17.08,18.53,19.98,23.43,24.88,26.33,27.78,29.23)):
        for s in (-1,1):
            desk(85.73+s*.399,y,s,i+(s<0))
    for x in (90.35,93.42):
        for s in (-1,1):
            for y in (28.91,29.93):
                chair(x+s*.91,y,0 if s>0 else tau/2,'labSlate')

    # South pantry, brushed steel French-door refrigerator and high stools.
    box(91.75,14.56,0,.905,.78,1.94,'portal')
    for s in (-1,1):
        box(91.75+s*.224,14.985,.85,.439,.092,1.09,metal)
        box(91.75+s*.048,15.046,1.28,.024,.042,.237,black)
    for z in (.048,.447):
        box(91.75,14.985,z,.89,.09,.367,metal)
    box(93.65,14.54,0,2.35,.804,.942,'labFrame')
    box(93.65,14.55,.942,2.39,.85,.047)
    for x in (92.8,93.36,93.92,94.48):
        box(x,14.965,.092,.55,.043,.831)
        box(x,14.99,.806,.141,.015,.017,metal)
    box(92.95,14.53,.989,.57,.425,.333)
    box(92.901,14.75,1.032,.39,.015,.23,'labLCD')
    box(89.56,14.54,.979,2.75,.755,.04,'labOak')
    for x in (88.29,90.83):
        for y in (14.25,14.81):
            box(x,y,0,.055,.055,.979)
    for x,y in ((88.63,15.17),(89.6,15.44),(90.45,15.21),(86.76,16.37)):
        post(x,y,.705,.176,.058,'labOak',16)
        for k in range(4):
            t=k*tau/4
            rod((x+.226*cos(t),y+.226*sin(t),0),(x+.115*cos(t),y+.115*sin(t),.705),.014,white)
        b.ring(x,y,base+.223,.191,.012,white,16,5)
    for j in range(3):
        box(90.41,14.47,1.019+.115*j,.45,.34,.114,'red')
    for j in range(12):
        post(88.49+.115*j,14.5+rng.uniform(-.15,.15),1.019,.045,rng.uniform(.12,.29),
             ('labFrame','labBlind',metal)[j%3])

    # Studio stands, drape, workbench with green conveyor and calibration props.
    def tripod(x,y,height,soft=False):
        post(x,y,.175,.016,height-.175)
        for j in range(3):
            a=j*tau/3
            rod((x,y,.56),(x+.401*cos(a),y+.401*sin(a),.01),.015)
        box(x,y,height,.15,.092,.09,black)
        if soft:
            box(x+.101,y,height-.228,.116,.573,.648,'portal')
            box(x+.164,y,height-.223,.013,.565,.635,'labCurtain')
        else:
            rod((x,y,height+.04),(x+.201,y+.064,height-.095),.012)
    tripod(88.32,16.72,1.64,True)
    tripod(82.45,16.54,1.82)
    tripod(85.46,16.12,1.7)
    tripod(84.36,16.21,1.61)
    tripod(82.48,18.22,1.73)
    tripod(83.47,15.22,1.66,True)
    rod((87.78,15.61,2.12),(87.78,17.99,2.12),.021)
    for j in range(15):
        box(87.78+.022*sin(j*2),15.73+.101*j,.05,.04,.102,2.05,'labCurtain')
    for x in (82.22,84.7):
        box(x,15.40,.716,1.21,.714,.05,metal)
        box(x,15.40,.776,1.18,.584,.082,'jade')
        for u in (-.55,.55):
            for v in (-.32,.32):
                box(x+u,15.40+v,0,.041,.041,.716,metal)
            rod((x+u,15.06,.813),(x+u,15.74,.813),.053,metal,10)
    for x in (82.23,83.42):
        for j in range(4):
            box(x+.137*j,15.97,.001,.107,.027,.002,('blue','red')[j%2])
    # Low instrument rack and carry case below the first occupied station.
    for x in (82.16,83.42):
        for y in (17.09,17.59):post(x,y,0,.018,1.35,metal)
    for z in (.12,.68,1.32):
        box(82.79,17.34,z,1.31,.56,.031,metal)
        for j in range(3):
            box(82.38+.408*j,17.34,z+.04,.345,.42,.229,(black,'labFrame','labKraft')[j])
            box(82.38+.408*j,17.555,z+.14,.143,.018,.064,'labBlind')
    box(86.84,17.35,.028,.31,.48,.204,black)
    for k in (-1,1):
        box(86.84,17.35+.149*k,.016,.126,.024,.226,'labSlate')
        rod((86.84,17.35+.086*k,.204),(86.84,17.35+.086*k,.27),.013)
    rod((86.84,17.264,.27),(86.84,17.436,.27),.014)
    # Equipment trolley beside the office fronts.
    for x in (89.36,89.91):
        for y in (23.46,24.65):
            post(x,y,.05,.018,1.23,metal)
            orb(x,y,.05,.048,.045,.05,black)
    for j in range(4):
        z=.112+.347*j
        box(89.64,24.06,z,.63,1.27,.031,'walnut')
        for k in range(3):
            box(89.62,23.64+.416*k,z+.031,rng.uniform(.28,.49),.352,
                rng.uniform(.106,.266),(black,'labKraft','labFrame')[(j+k)%3])
    box(90.28,23.65,0,.345,.47,.686,metal)
    box(90.28,23.65,.684,.351,.477,.053,black)
    box(90.28,23.65,.737,.268,.376,.004,'labLCD')

    # Mobile dual-arm platform and its luminous waist ring, seen at 38/454 s.
    x,y=91.45,18.48
    box(x,y,.072,.717,.588,.19,black)
    for s in (-1,1):
        for t in (-1,1):
            rod((x+s*.226,y+t*.215,.111),(x+s*.226,y+t*.321,.111),.111,'tire',12)
        box(x+s*.362,y,.16,.012,.194,.025,'pulse')
    post(x,y,.253,.311,.084,'portal',16)
    post(x,y,.337,.226,.611,'labSlate',16,.139)
    post(x,y,.948,.15,.042,'pulse',20)
    post(x,y,.991,.151,.304,black,14,.191)
    orb(x,y,1.326,.171,.247,.132,'robotJoint',24)
    post(x,y,1.398,.058,.146,metal)
    orb(x,y,1.60,.123,.112,.151,'robotJoint',24)
    orb(x-.068,y,1.616,.075,.103,.092,'visor',12)
    for s in (-1,1):
        joints=[(x,y+s*.23,1.342),(x+.089,y+s*.389,1.02),
                (x-.196,y+s*.391,1.122),(x-.306,y+s*.272,1.101)]
        for j,(a,c) in enumerate(zip(joints,joints[1:])):
            orb(*a,.081,.078,.082,'robotJoint',16)
            u,v,w=a
            rod((u,v,w),(u,v+s*.08,w),.053,'labSlate',20)
            rod((u,v+s*.08,w),(u,v+s*.083,w),.041,black,20)
            rod((u,v+s*.083,w),(u,v+s*.085,w),.012,metal,12)
            rod(a,c,.071-j*.011,'labSlate',24,.061-j*.011)
        for t in (-1,1):
            rod(joints[-1],(x-.427,y+s*.272+t*.038,1.08),.014)
    cable=[(91.71,18.49,.199),(92.14,18.4,.011),(92.15,17.93,.011),
           (91.85,17.66,.011),(91.53,17.93,.011),(91.91,18.13,.009),(92.4,17.57,.009),
           (92.41,15.1,.009),(92.44,14.17,.25)]
    for a,c in zip(cable,cable[1:]):
        rod(a,c,.007)
