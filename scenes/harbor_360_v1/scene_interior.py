"""The filmed atrium (01:28–02:40, 06:50–07:10), lift (07:10–08:26).
Dimensions in the frozen local frame. Fixed decoration is batched by floor,
but the cab lining, light strips and controls travel with the lift platform.
"""
def build(d):
    globals().update({k:v for k,v in d.items() if not k.startswith('_')})
    trusses()
    helix()
    for i,z in enumerate([F,F+H,T],1):
        lifts(i,z)
        if i>1: gallery(i,z)
    cabin()
    lobby()

def slope(g,a,b,c,d,z,Z,height,m):
    # a,b across the starting end, c,d across the finishing end.
    vs,fs,ms=batches.setdefault(g,([],[],[]))
    pts=[(*a,z),(*b,z),(*d,Z),(*c,Z)]
    if sum(p[1]*pts[i-1][0]-p[0]*pts[i-1][1] for i,p in enumerate(pts))<0:
        pts.reverse()
    k=len(vs)
    vs.extend(enu(x,y,h+t) for t in (0,height) for x,y,h in pts)
    for f in [(3,2,1,0),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)]:
        fs.append(tuple(k+j for j in f))
        ms.append(m)

def pot(g,x,y,z,s=1):
    post(g,x,y,.21*s,z,z+.035*s,'white')
    post(g,x,y,.173*s,z+.025*s,z+.31*s,'ivory')
    post(g,x,y,.193*s,z+.28*s,z+.33*s,'white')
    post(g,x,y,.17*s,z+.33*s,z+.335*s,'walnut')
    for j in range(11):
        a=j*2.4
        r=s*(.11+.07*(j%3))
        u,v=cos(a),sin(a)
        p=(x+u*.06*s,y+v*.06*s,z+.32*s)
        q=(x+u*r,y+v*r,z+s*(.85-.12*(j%3)))
        beam(g,p,q,.047*s,'leaf' if j%3 else 'hedge',5)
        beam(g,q,(x+u*r*1.23,y+v*r*1.23,q[2]+.08*s),.027*s,'leaf',5)

def rail(g,a,b,z):
    strip(g,a,b,.025,z+.12,z+1.05,'glass')
    strip(g,a,b,.095,z,z+.13,'ink')
    beam(g,(*a,z+1.07),(*b,z+1.07),.032,'chrome')
    n=ceil(dist(a,b)/1.38)
    for j in range(n):
        x,y=[u+(v-u)*j/n for u,v in zip(a,b)]
        post(g,x,y,.032,z,z+1.07,'aluminium',8)
        for h in [.22,.88]:post(g,x,y,.044,z+h,z+h+.054,'chrome',8)

def helix():
    g='Atrium • Spiral stone nosings'
    for k in range(2*N):
        z=T-k*H/N
        Z=z-H/N
        for i in (1.22,2.77):
            prism(g,[tread(k,i),tread(k,i+.10),tread(k+1,i+.10),tread(k+1,i)],Z-.005,Z+.004,'ink')
        for i in [k+.79,k+.88]:
            strip(g,tread(i,1.33),tread(i,2.76),.012,Z-.005,Z+.003,'steel')
        # Plaster soffit and closed ribbon stringers follow pitch, not steps.
        for a,b,h in [(1.165,2.935,.25),(1.145,1.18,.393),(2.92,2.955,.393)]:
            slope('Atrium • Helical soffit',tread(k,a),tread(k,b),tread(k+1,a),tread(k+1,b),
                  z-.56,Z-.56,h,'white')
        for r in (1.208,2.88):
            if r>2 and k in (28,29):continue
            w='Atrium • Helical balustrade'
            slope(w,tread(k,r-.013),tread(k,r+.013),tread(k+1,r-.013),tread(k+1,r+.013),
                  z+.017,Z+.017,.965,'glass')
            beam(w,(*tread(k,r),z+1.005),(*tread(k+1,r),Z+1.005),.035,'chrome')
            if k%2==0:
                x,y=tread(k+.05,r)
                post(w,x,y,.036,Z,Z+1.15,'aluminium',8)
                for h in [.07,.37,.98]:post(w,x,y,.055,Z+h,Z+h+.046,'chrome',8)
    # L2 uses the short opening on the outside of the helix.
    box('L02 • Stair bridge',6.84,-16.78,7.01,-15.39,F+H-.24,F+H,'white')
    for a,b in [((6.91,-15.4),(6.91,-16.72)),((6.91,-16.72),(11.3,-16.72)),
                ((9.78,-13.53),(11.3,-13.53))]:
        rail('L02 • Stair bridge',a,b,F+H)
    for y in [-15.43,-13.585]:
        rail('L03 • Stair bridge',(7,y),(11.3,y),T)
        box('L03 • Stair bridge',7,y-.038,11.3,y+.038,T-.44,T,'white')

def trusses():
    g='Atrium • Space frame'
    box(g,.16,-1.55,11.32,-1.26,12.68,13.62,'white')
    box(g,11.12,-16.85,11.36,-1.3,12.68,13.62,'white')
    box(g,.16,-16.88,11.31,-16.6,12.68,13.62,'white')
    # Triangulated booms under translucent roof seen clearly at 01:44.
    for j in range(9):
        y=-16.77+j*1.91
        for i in range(7):
            x=.18+1.58*i
            beam(g,(x,y,13.53),(x+1.58,y,13.53),.056,'white')
            if j==8:continue
            p=(x+.79,y+.955,12.75)
            for dx in [0,1.58]:
                for dy in [0,1.91]:
                    beam(g,p,(x+dx,y+dy,13.53),.027,'ivory',6)
            if i<6:beam(g,p,(x+2.37,y+.955,12.75),.024,'white')
            if j<7:beam(g,p,(x+.79,y+2.865,12.75),.03,'white')
            ellipsoid(g,p,(.075,)*3,'white',8,4)
    for i in range(8):
        x=.18+1.58*i
        beam(g,(x,-16.78,13.52),(x,-1.38,13.52),.072,'white')
    beam(g,(.17,-16.45,12.58),(16.55,-16.45,12.58),.083,'red')
    for x in range(1,17,2):
        beam(g,(x,-16.45,12.58),(x+.07,-16.45,12.58),.115,'red')
        post(g,x,-16.45,.027,12.65,13.6,'steel')
    g='Atrium • South glazing'
    for i in range(11):
        x=.26+1.55*i
        box(g,x-.048,-16.88,x+.048,-16.72,F,13.61,'charcoal')
        if i%4==0:box(g,x-.21,-16.89,x+.21,-16.53,F,13.6,'ivory')
    for z in [F,F+H,T]:
        box(g,.17,-16.86,16,-16.76,z+1.73,z+1.79,'charcoal')
        box(g,.17,-16.92,16,-16.68,z-.47,z+.12,'ivory')

def gallery(i,z):
    group=f'L0{i} • '
    g=group+'Curved balcony'
    pts=[(11.31-.96*sin(pi*j/22)**2,-13.53+12.18*j/22) for j in range(23)]
    for j,(a,b) in enumerate(zip(pts,pts[1:])):
        prism(g,[a,b,(11.4,b[1]),(11.4,a[1])],z-.6,z,'white')
        if i==2:
            for h in [.35,.39,.43,.47]:
                strip(g,a,b,.028,z-h,z-h+.031,'charcoal')
        if j<19:rail(g,a,b,z)
        if j%4==1:pot(group+'Balcony planting',a[0]+.36,a[1],z)
    rail(g,(9.62,-1.31),(.2,-1.31),z)
    box(g,.18,-1.38,11.35,-1.22,z-.6,z,'white')
    box(g,11.33,-16.84,16.58,-1.38,z-.6,z-.27,'white')
    if i==3:
        # safety tape marks on the floor at the opening
        for x in [13.87,14.11]:
            for j in range(38):
                y=-5.82+j*.18
                prism(g,[(x,y),(x+.055,y+.05),(x+.055,y+.23),(x,y+.18)],
                      z+.005,z+.008,'red' if j%2 else 'white')
        box(g,13.89,-.96,13.95,.89,z+2.48,z+2.98,'ink')
        for y in [-.77,.72]:post(g,13.92,y,.015,z+2.98,13.61,'steel')
        label(g,'305 - 310',13.957,-.03,z+2.83,(1,0),.126,'white')
        label(g,'301 - 304',13.957,-.03,z+2.62,(1,0),.126,'white')
    g=group+'Gallery bays'
    for y in [-15.5,-10,-5,-1.32]:
        box(g,11.35,y,16.6,y+.177,z,z+.004,'ink')
    box(g,16.31,-16.8,16.59,-2,z,z+.11,'ink')
    for y in [-12.55,-4.92]:
        box(g,16.44,y-.82,16.58,y+.82,z,z+2.59,'granite')
        for d in [-.398,.398]:
            box(g,16.405,y+d-.384,16.45,y+d+.384,z+.02,z+2.5,'ivory')
            post(g,16.375,y+.24*d,.023,z+.94,z+1.23,'chrome')
        box(g,16.4,y-.2,16.48,y+.2,z+2.71,z+2.89,'hedge')
    if i==3:
        box(g,11.3,-16.81,16.65,1.34,z+3.82,z+3.93,'white')
    for x in (12.2,15.65):
        for j in range(10):
            h=T-.60 if i==2 else z+3.82
            post(g,x,-16+j*1.78,.095,h-.026,h,'light',10)

def lifts(level,z):
    g=f'L0{level} • Bronze lift surrounds'
    box(g,16.63,-1.84,21.85,1.89,z+3.23,z+3.51,'ivory')
    box(g,16.62,-.64,21.87,.64,z+3.19,z+3.23,'ink')
    box(g,16.52,-1.87,16.72,1.92,z+3.05,z+3.42,'granite')
    box(g,21.54,-1.75,21.82,1.75,z,z+3.3,'ivory')
    for y in [-.77,0,.77]:pot(g,21.22,y,z)
    box(g,21.51,-.82,21.56,.82,z+1.42,z+2.52,'violet')
    box(g,21.49,-.77,21.51,.77,z+1.46,z+2.33,'white')
    label(g,'信息公告',21.48,0,z+2.15,(-1,0),.12,'ink')
    for j in range(3):
        for i in range(6):
            y=-.671+j*.46
            box(g,21.481,y,21.489,y+.38,z+1.56+i*.073,z+1.58+i*.073,'ash' if i else 'violet')
    for s in [-1,1]:
        def panel(x,w,a,b,m,y=1.69):
            u,v=sorted([s*y,s*(y+.09)])
            box(g,x-w/2,u,x+w/2,v,z+a,z+b,m)
        panel(16.62,.2,0,3.16,'granite',1.63)
        for x,w in [(16.975,.7),(20.425,2.7)]:panel(x,w,0,3.22,'ivory',1.74)
        panel(19.44,.78,.05,2.21,'ivory',1.675)
        panel(19.44,.8,1.96,2.26,'bronze',1.65)
        panel(19.44,.18,1.1,1.68,'ink',1.64)
        for h in [1.24,1.39]:
            ellipsoid(g,(19.44,s*1.627,z+h),(.045,.019,.045),'orange')
        # Floor indicator between the facing pairs of doors
        ellipsoid(g,(19.44,s*1.654,z+2.7),(.237,.05,.237),'blue')
        label(g,str(level),19.44,s*1.59,z+2.7,(0,-s),.232,'white')
        for x in [18.2,20.65]:
            post(g,x,s*1.18,.085,z+3.196,z+3.24,'light')
            for e in [-1,1]:panel(x+.803*e,.087,.01,3.23,'bronze',1.61)
            panel(x,1.66,2.39,3.21,'bronze',1.61)
            if x!=18.2 or s<0:
                for e in [-1,1]:panel(x+.378*e,.747,.01,2.4,'bronze',1.683)
                panel(x,.011,.01,2.4,'ink',1.68)
            panel(x,1.52,.001,.008,'charcoal',1.54)

def cabin():
    g='LiftCar'
    for x,s in [(17.01,1),(19.39,-1)]:
        u=x+s*.18
        beam(g,(u,2.13,F+.89),(u,4.13,F+.89),.034,'chrome')
        for y in [2.21,4.08]:beam(g,(x-s*.02,y,F+.89),(u,y,F+.89),.027,'chrome')
        box(g,u-.115,2.04,u+.115,4.19,F+2.34,F+2.41,'chrome')
        for i in range(13):post(g,u,2.17+.154*i,.046,F+2.32,F+2.34,'light')
        for y,m in [(2.64,'mint'),(3.59,'blue')]:
            box(g,x-.014,y-.315,x+.014,y+.315,F+1.08,F+1.94,'white')
            box(g,x-.019,y-.296,x+.019,y+.296,F+1.13,F+1.88,m)
        for y in [2.21,3.12,4.04]:
            box(g,x-.013,y,x+.013,y+.015,F,F+2.37,'chrome')
    box(g,19,2.016,19.28,2.058,F+.65,F+2.24,'ink')
    for i in range(7):
        for x in (19.08,19.2):
            ellipsoid(g,(x,2.062,F+.89+i*.092),(.031,.013,.031),'orange' if i in [0,2] else 'chrome')

def brand(g,x,y,z,n,s,m='violet'):
    u,v=-n[1],n[0]
    def p(t,h):return (x+t*u*s,y+t*v*s,z+h*s)
    for j in range(6):
        a,b=j*pi/3,(j+1)*pi/3
        beam(g,p(cos(a),sin(a)),p(cos(b),sin(b)),.22*s,m)
    beam(g,p(-.15,.75),p(-.15,-.4),.22*s,m)
    beam(g,p(-.15,-.4),p(.81,-.04),.22*s,m)
    for txt,h in [('力合科创',.43),('Leaguer',-.42)]:
        label(g,txt,*p(3.48,h),n,.756*s,'ink' if m=='violet' else m)

def lobby():
    g='L01 • Leaguer pavilion'
    shape=[(.21,-3.33),(4.24,-3.33),(4.96,-3.11),(6.1,-.99),(6.17,.69),(5.83,1.03),(.21,1.03)]
    prism(g,shape,F,F+3.55,'white')
    prism(g,shape,F+3.55,F+3.62,'hedge')
    brand(g,1.68,-3.39,F+1.76,(0,-1),.19)
    # Angled mint double doors turn towards the incoming runner.
    for j in range(2):
        strip(g,(5.04+.577*j,-3.11+1.06*j),(5.6+.577*j,-2.08+1.06*j),.14,F,F+2.6,'mint')
    prism(g,[(5.01,-3.08),(6.18,-.95),(5.8,-.78),(4.79,-2.99)],F+2.6,F+3.55,'white')
    post(g,5.68,-2.09,.031,F,F+2.6,'steel')
    for j in range(3):
        beam(g,(1+j,-3.335,F),(2+j,-3.335,F+3.55),.008,'step')
    box(g,.24,-1.41,6.21,-1.365,F+3.6,13.55,'teal')
    for x in range(1,7):box(g,x,-1.44,x+.036,-1.4,F+3.6,13.55,'ink')
    for j in range(6):
        h=F+4.1+1.55*j
        box(g,.21,-1.44,6.21,-1.4,h,h+.042,'ink')
    g='L01 • Mission wall'
    box(g,11.31,-11.2,14.28,-3.9,F,F+3.9,'white')
    box(g,11.26,-11.21,14.29,-3.89,F,F+.099,'ink')
    brand(g,11.27,-4.42,F+2.65,(-1,0),.15,'gold')
    label(g,'提供一流科创服务  培育一流科技企业',11.28,-6.21,F+2.14,(-1,0),.189,'gold')
    for j in range(29):
        y=-10.91+.18*j
        h=.2+(.21*j)%.42
        box(g,11.29,y,11.32,y+.155,F+.097,F+h,'core')
    g='L01 • Entry runners'
    box(g,.17,-8.52,2.42,-3.72,F,F+.009,'charcoal')
    path(g,[(2.35,-6.2),(4.82,-6.1),(6.92,-5.5),(9.15,-2.62),(12.42,-.25),(15.66,0)],1.72,F+.012,'carpet',F)
    path(g,[(1.79,-7.19),(3.68,-9.44),(4.08,-12.48)],1.62,F+.013,'carpet',F)
    path(g,[(4.01,-8.62),(4.48,-7.74),(6.3,-6.69),(9.87,-6.44)],1.27,F+.014,'carpet',F)
    g='L01 • Sense MartGo'
    shape=[(.3,-16.58),(2.21,-16.58),(2.44,-16.26),(2.44,-12.19),(2.21,-11.89),(.3,-11.89)]
    for a,b,m in [(0,.48,'butter'),(.48,2.2,'glass'),(2.2,2.73,'butter')]:
        prism(g,shape,F+a,F+b,m)
    box(g,.31,-16.48,.67,-11.97,F+.42,F+2.22,'ivory')
    for i in range(4):
        z=F+.5+i*.39
        box(g,.6,-16.43,1.25,-12,z,z+.054,'white')
        for j in range(16):
            post(g,1,-16.2+.24*j,.089,z+.055,z+.272,['orange','blue','mint','white'][(j+i)%4],6)
    box(g,1.84,-15.55,2.41,-12.67,F+.47,F+1.14,'white')
    box(g,.44,-11.985,2.29,-11.865,F+2.70,F+3.18,'red')
    label(g,'Sense',1.91,-11.85,F+3.07,(0,1),.145,'white')
    label(g,'MartGo 烧卖购',1.365,-11.85,F+2.85,(0,1),.166,'white')
    ellipsoid(g,(1.32,-11.877,F+3.22),(.258,.054,.24),'white')
    ellipsoid(g,(1.32,-11.827,F+3.22),(.124,.042,.106),'ink')
    for x in (1.19,1.45):
        ellipsoid(g,(x,-11.895,F+3.452),(.071,.04,.074),'bronze')
        ellipsoid(g,(1.32+(x-1.32)*.42,-11.789,F+3.23),(.014,.014,.014),'white')
    for i in range(8):
        ellipsoid(g,(2.99+.74*i,-16.07,F+.239),(.362,.339,.252),'violet' if i in (0,7) else 'ivory')
    g='L01 • Reception'
    for i in range(22):
        a,b=arc(8.24,-11.35,3,50+i*3.8,53.8+i*3.8,1)
        strip(g,a,b,.185,F,F+1.08,'white')
        strip(g,a,b,.336,F+1.08,F+1.129,'ivory')
    box(g,6.41,-9.65,9.97,-8.69,F+.724,F+.81,'ivory')
    for x in (6.52,9.86):box(g,x-.06,-9.65,x+.06,-8.69,F,F+.76,'white')
    brand(g,8.51,-8.217,F+.69,(0,1),.125)
    post(g,8.17,-8.99,.05,F+.81,F+1.29,'ink')
    box(g,7.85,-9.02,8.49,-8.956,F+1.012,F+1.382,'ink')
    box(g,7.872,-9.028,8.468,-9.02,F+1.028,F+1.359,'screen')
    for x in [7.12,8.27]:
        post(g,x,-9.85,.063,F,F+.473,'steel')
        ellipsoid(g,(x,-9.85,F+.46),(.27,.26,.081),'ink')
        box(g,x-.23,-10.1,x+.23,-10,F+.45,F+.98,'ink')
    for x,y,s in [(10.12,-8.11,1.67),(.76,-9.97,1.28),(13.22,.76,1.28)]:pot(g,x,y,F,s)
    g='L01 • Door motif'
    for j in range(6):
        a,b=j*pi/3,(j+1)*pi/3
        beam(g,(5.71+.078*cos(a),-2.14+.142*cos(a),F+1.39+.158*sin(a)),(5.71+.078*cos(b),-2.14+.142*cos(b),F+1.39+.158*sin(b)),.031,'violet')
    for x in (7.5,9.1,10.7,12.3,13.9,15.5):
        for y in (-.81,.46):
            post(g,x,y,.078,F+H-.333,F+H-.28,'light')
    for y in range(-15,0,2):
        for x in (12.14,15.69):post(g,x,y,.093,F+H-.631,F+H-.595,'light')
    for z in (F+H,T):
        p=arc(9.62,-3.0,1.66,0,90,12)
        for a,b in zip(p,p[1:]):
            prism('Atrium • Rounded returns',[a,b,(11.35,-1.28)],z-.6,z,'white')
            rail('Atrium • Rounded returns',a,b,z)
    g='L01 • Kiosk service window'
    box(g,.38,-11.95,2.22,-11.76,F+.48,F+.97,'butter')
    box(g,.36,-11.96,2.3,-11.68,F+.97,F+1.03,'white')
    box(g,.4,-11.92,2.2,-11.88,F+1.03,F+2.22,'glass')
    for x in (.41,1.32,2.18):post(g,x,-11.83,.025,F+1.03,F+2.26,'aluminium')
    slope(g,(.27,-11.92),(2.32,-11.92),(.27,-11.28),(2.32,-11.28),F+2.61,F+2.21,.081,'butter')
    box(g,.27,-11.34,2.32,-11.28,F+2.1,F+2.25,'butter')
    box(g,.29,-11.13,.97,-10.25,F,F+1.44,'ink')
    box(g,.97,-11.06,.99,-10.32,F+.53,F+1.1,'pane')
    box(g,.32,-10.24,.89,-10.21,F+.94,F+1.24,'aluminium')
