"""Third-floor walkthrough. Distances in the frozen local building frame."""
from math import sin, cos, tau

def build(d):
    globals().update({k:v for k,v in d.items() if not k.startswith('_')})
    corridor()
    offices()
    furnishings()

def block(x,y,X,Y,z,h,m):
    box(G,x,y,X,Y,T+z,T+h,m)

def rod(a,b,r,m):
    beam(G,(*a[:2],a[2]+T),(*b[:2],b[2]+T),r,m)

def shaft(x,y,r,z,h,m,n=10):
    post(G,x,y,r,T+z,T+h,m,n)

def oval(x,y,z,a,b,c,m):
    ellipsoid(G,(x,y,z+T),(a,b,c),m,8,4)

def sign(s,x,y,z,n,h,m):
    label(G,s,x,y,T+z,n,h,m)

def plant(x,y):
    shaft(x,y,.155,.01,.27,'walnut')
    shaft(x,y,.169,.235,.27,'oak')
    shaft(x,y,.032,.27,1.42,'walnut')
    for i in range(14):
        a=i*2.4
        z=.68+i*.058
        b=x+.2*cos(a),y+.2*sin(a),z
        rod((x,y,z-.22),b,.012,'leaf')
        oval(*b,.14,.13,.09,'leaf' if i%2 else 'hedge')

def corridor():
    global G
    G='L03 • Corridor shell'
    block(14.29,1.42,16.75,40.15,.001,.009,'joint')
    for a,b,m,trim in [(1.42,10.45,'stone','ink'),(10.45,40.15,'ivory','granite')]:
        for x in [14.46,16.28]:
            block(x,a,x+.28,b,.009,.017,trim)
        n=round((b-a)/.81)
        for i in range(n):
            y=a+i*(b-a)/n
            block(14.74,y,16.28,y+(b-a)/n-.004,.009,.016,m)
    block(14.3,1.42,16.75,10.45,2.72,2.92,'white')
    block(14.3,10.45,16.75,40.15,2.9,3.02,'charcoal')
    for i in range(212):
        y=10.45+i*.14
        block(14.44,y,16.58,y+.037,2.72,2.903,'white')
    for i in range(21):
        for x in [14.96,16.06]:
            y=2.12+1.85*i
            shaft(x,y,.094,2.695,2.73,'chrome')
            shaft(x,y,.074,2.687,2.696,'light')
    for x in [14.46,16.48]:
        block(x,10.32,x+.09,10.57,.01,2.71,'granite')
    block(14.46,10.32,16.57,10.57,2.41,2.74,'granite')
    block(14.46,10.32,16.57,10.57,.01,.022,'granite')
    for x,X in [(14.47,14.93),(16.09,16.56)]:
        block(x,35,X,35.16,.01,2.72,'white')
    block(14.47,35,16.56,35.16,2.19,2.72,'white')
    block(15.32,34.95,15.7,35.01,2.28,2.44,'ink')
    sign('EXIT',15.51,34.941,2.36,(0,-1),.09,'leaf')

    G='L03 • Door leaves, pulls and stone portals'
    for x,s,doors in [(14.48,1,[(5,1.78,'glass'),(11.74,1,'sky'),(22.34,3.12,'open'),(27.6,1.95,'slate'),(33.88,1.2,'walnut')]),
                       (16.55,-1,[(2.94,1.25,'walnut'),(5.34,1.5,'sky'),(12.62,1.95,'slate'),(18.59,1.98,'glass'),(23.48,1.56,'walnut'),(27.96,1.4,'core')])]:
        def side(a,b,l,r,z,h,m):
            X,Y=sorted((x+a*s,x+b*s))
            block(X,l,Y,r,z,h,m)
        last=1.42 if s==1 else 1.86
        for y,w,kind in doors+[(40.15,0,None)]:
            lo,hi=y-w/2,y+w/2
            if last<10.45:
                side(-.18,0,last,min(10.45,lo),0,3.22,'annex')
                for j in range(1,4):
                    side(0,.003,last,min(10.45,lo),.69*j,.69*j+.006,'joint')
            if lo>10.45:
                side(-.18,0,max(10.45,last),lo,0,3.22,'white')
            if not kind: break
            last=hi
            trim='walnut' if kind=='walnut' else 'ink'
            side(-.18,0,lo,hi,2.36,3.22,'white' if y>10.45 else 'annex')
            side(-.205,.037,lo,hi,2.22,2.39,trim)
            for j in [lo,hi-.095]:
                side(-.205,.037,j,j+.095,.015,2.23,trim)
            side(-.2,.04,lo,hi,.012,.024,trim)
            if kind=='open':
                side(-.1,-.08,lo+.095,y-.56,.027,2.23,'glass')
                side(-.1,-.08,y+.56,hi-.095,.027,2.23,'glass')
                for j in [lo+.095,y+.56]:
                    side(-.11,-.102,j,j+.84,.44,1.84,'glass')
                side(-.82,-.09,y+.555,y+.574,.027,2.2,'glass')
                side(-.8,-.77,y+.49,y+.59,.48,1.84,'ink')
                side(0,.065,lo-.18,lo-.012,1.1,1.37,'ink')
                side(.064,.07,lo-.164,lo-.028,1.13,1.35,'sky')
                side(.014,.035,lo-.32,lo-.024,2.08,2.197,'blue')
                sign('Velabot.AI',x+.039,lo-.173,2.136,(1,0),.041,'white')
                hand=[y-.61]
            else:
                side(-.105,-.076,lo+.095,hi-.095,.02,2.23,kind)
                if kind=='walnut':
                    side(-.076,-.071,y-.14,y+.14,.02,2.23,'oak')
                    for z in [.58,1.18,1.73]:
                        side(-.071,-.069,lo+.095,hi-.095,z,z+.005,'chrome')
                side(-.07,-.066,y-.005,y+.005,.02,2.23,'ink')
                hand=[y-.063,y+.063]
            for j in hand:
                z,h=(.92,1.15) if trim=='walnut' else (.45,1.85)
                side(-.019,.01,j-.016,j+.016,z,h,'chrome' if trim=='walnut' else 'ink')
                for H in [z,h-.03]:side(-.082,.01,j-.016,j+.016,H,H+.03,'ink')
        for y in ([12.94,20,32.71] if s>0 else [8.18,30.97]):
            side(0,.016,y-.17,y+.17,.26,.38,'ink')
            sign('EXIT',x+s*.019,y,.32,(s,0),.076,'leaf')

    G='L03 • Fire cabinets'
    for x,y,s in [(14.48,16.72,1),(14.48,25.22,1),(14.48,30.3,1),(16.55,4.08,-1)]:
        def front(a,b,w,z,h,m):
            X,Y=sorted((x+s*a,x+s*b))
            block(X,y-w/2,Y,y+w/2,z,h,m)
        front(0,.107,.7,.66,1.65,'red')
        front(.107,.13,.7,.66,1.65,'chrome')
        front(.13,.135,.603,.72,1.58,'charcoal')
        front(.135,.14,.438,.76,1.17,'red')
        front(.14,.143,.415,1.023,1.043,'white')
        front(.14,.143,.17,1.05,1.21,'white')
        sign('消火栓',x+s*.145,y,.925,(s,0),.088,'white')
        if y==16.72:
            front(0,.235,.38,.017,.46,'red')
            sign('灭火器',x+s*.24,y,.31,(s,0),.062,'white')
    G='L03 • 302A'
    block(14.48,5.99,14.515,6.44,1.49,1.65,'ink')
    sign('302A',14.52,6.215,1.57,(1,0),.092,'white')
    block(11.8,2.2,11.92,8,0,3.25,'lawn')
    for y in [2.2,8]:block(11.9,y,14.3,y+.09,0,3.25,'white')
    block(11.8,2.2,14.32,8,2.75,2.97,'white')
    for y in [3.94,5.96]:plant(12.34,y)
    sign('广东深宏盾律师事务所',11.94,5.03,1.81,(1,0),.138,'ink')
    surface(G,[(11.935,y,T+z) for y,z in [(3.8,1.98),(3.81,1.79),(3.88,1.65),(4.02,1.53),(4.16,1.65),(4.23,1.79),(4.24,1.98),(4.02,2.04)]],[tuple(range(8))],'red')
    sign('S',11.94,4.02,1.81,(1,0),.26,'white')
    sign('知识产权 · 创业服务',11.94,5.03,1.58,(1,0),.096,'ink')
    for y in [17.5,19.62]:
        block(16.73,y,21.83,y+.08,0,2.9,'glass')
        for i in range(4):
            x=16.73+i*1.42
            block(x,y,x+.055,y+.08,0,2.9,'ink')
    block(16.73,17.5,21.83,19.7,2.76,2.88,'white')
    plant(20.6,17.9)

def offices():
    global G
    G='L03 • Suite ceiling and carpet'
    block(.17,15,14.32,31.98,.001,.012,'carpet')
    block(.17,15,14.32,31.98,2.97,3.09,'white')
    block(.2,16,11.58,21.79,2.95,2.971,'ink')
    for i in range(74):
        x=.25+i*.154
        block(x,16,x+.061,21.79,2.82,2.96,'charcoal')
    for x in [1.25,3.74,6.23,8.72,11.21]:
        for j in range(4):
            y=16.15+j*1.4
            block(x,y,x+.089,y+1.24,2.794,2.82,'light')
    for y in [15.6,22.45,24.54,27,30]:
        for x in [1,3,5,7,9,11,13]:
            shaft(x,y,.068,2.95,2.973,'light')
    for y in [25.6,28.2,30.8]:
        block(10.39,y,13.9,y+.56,2.926,2.971,'light')
    G='L03 • Offices and venetian blinds'
    for y in [14.86,31.9]:block(.17,y,14.31,y+.14,0,3.22,'white')
    block(9.89,22.94,10.1,25.2,0,2.97,'white')
    block(8.48,26,8.62,31.9,0,2.97,'white')
    block(8.45,21.5,8.72,22.91,.01,2.97,'white')
    block(8.431,21.57,8.45,22.82,.99,1.77,'oak')
    for i in range(25):
        y=21.61+i%5*.238
        z=1.03+i//5*.14
        block(8.42,y,8.432,y+.165,z,z+.106,'white')
        block(8.414,y+.012,8.421,y+.155,z+.02,z+.095,['sky','walnut','leaf','joint'][i%4])
    def blinds(x,y,l,n,flip=False):
        def piece(a,b,z,h,w,m):
            if flip:block(x,y+a,x+w,y+b,z,h,m)
            else:block(x+a,y,x+b,y+w,z,h,m)
        piece(0,l,.01,2.97,.021,'glass')
        for i in range(n+1):
            a=(l-.043)*i/n
            piece(a,a+.043,.01,2.97,.079,'ink')
        for i in range(53):
            z=.065+.054*i
            piece(.01,l-.01,z,z+.029,.04,'aluminium')
        for z in [.01,2.9]:piece(0,l,z,z+.063,.068,'ink')
    blinds(.2,26,8.28,8)
    blinds(9.89,25.19,6.71,6,True)
    blinds(4.4,23.46,4.1,4)
    blinds(4.38,23.51,.58,3,True)
    block(.2,23.45,.79,23.54,.01,2.97,'white')
    block(2.38,23.45,4.4,23.54,.01,2.97,'white')
    for x in [.79,2.35]:block(x,23.42,x+.052,23.55,.01,2.4,'ink')
    block(.79,23.42,2.41,23.55,2.36,2.43,'ink')
    block(.79,23.55,.81,24.54,.014,2.37,'glass')
    block(.807,24.4,.852,24.435,.73,1.47,'ink')
    for x in [11.24,12.91]:
        block(x,25.13,x+.055,25.99,.012,2.38,'walnut')
        block(x,25.11,x+.055,25.26,.01,2.42,'ink')
    block(10.1,25.14,11.24,25.24,0,2.97,'white')
    block(12.96,25.14,14.3,25.24,0,2.97,'white')
    block(11.24,25.14,12.96,25.24,2.38,2.97,'white')
    # Side lounge
    block(.3,25.39,2.5,25.95,.012,.36,'ivory')
    block(.3,25.75,2.5,25.95,.36,.84,'white')
    for x in [.3,2.39]:block(x,25.39,x+.11,25.95,.25,.61,'oak')
    for x in [.52,1.0]:
        shaft(x,24.91,.12,.012,.31,'walnut')
        shaft(x,24.91,.18,.31,.36,'white')
    block(3.9,23.65,4.36,24.1,.01,2.16,'white')
    for z in [.82,1.38]:block(3.887,23.72,3.91,24.06,z,z+.51,'glass')
    G='L03 • Velabot.AI'
    sign('Velabot.AI',10.114,24.3,1.97,(1,0),.212,'ink')
    sign('远行光年科技（深圳）有限公司',10.114,24.07,1.61,(1,0),.118,'ink')
    # The two swept strokes of the blue mark on the lobby panel.
    for border in [[(23.135,2.067),(23.202,1.864),(23.27,1.978),(23.249,2.047),(23.185,2.068)],
                   [(23.197,1.804),(23.308,1.866),(23.415,2.005),(23.522,2.226),(23.393,2.139),(23.316,2.041)]]:
        pts=[(10.112,y,T+z) for y,z in border]
        surface(G,pts,[tuple(range(len(pts)))],'blue')
    plant(10.51,24.91)
    block(13.79,24.24,13.91,25.07,.99,1.49,'ink')
    for y in [24.39,24.93]:
        block(13.83,y,13.87,y+.03,.012,.99,'ink')
        block(13.65,y,14.03,y+.04,.012,.04,'ink')
    block(14.25,22.1,14.3,22.62,2.44,2.63,'ink')
    sign('EXIT',14.238,22.36,2.54,(-1,0),.09,'leaf')

def desk(x,y,s=1,chair=True):
    block(x-.659,y-.329,x+.659,y+.329,.719,.76,'white')
    for a in [x-.54,x+.54]:
        block(a-.034,y-.042,a+.034,y+.042,.042,.72,'white')
        block(a-.043,y-.31,a+.043,y+.31,.012,.043,'white')
    block(x-.118,y-.105,x+.118,y+.105,.76,.78,'ink')
    shaft(x,y-.14*s,.023,.76,1.14,'charcoal')
    rod((x,y, .775),(x,y-.14*s,.775),.013,'ink')
    rod((x,y-.14*s,1.09),(x,y-.077*s,1.09),.027,'ink')
    j=y-.07*s
    block(x-.311,j-.027,x+.311,j+.027,.922,1.282,'ink')
    k=j+.028*s
    block(x-.299,k-.003,x+.299,k+.003,.938,1.27,'screen')
    b=y+.223*s
    block(x-.219,b-.072,x+.219,b+.072,.76,.78,'charcoal')
    oval(x+.315,b,.774,.039,.059,.023,'ink')
    for i in range(3):
        a=x-.57+i*.053
        block(a,b-.04,a+.05,b+.055,.76,.8+.04*i,['orange','blue','ivory'][i])
    shaft(x+.53,j,.038,.76,.94,'sky')
    if not chair:return
    y+=.66*s
    shaft(x,y,.036,.09,.445,'steel')
    for i in range(5):
        a=x+.292*sin(i*tau/5)
        b=y+.292*cos(i*tau/5)
        rod((x,y,.15),(a,b,.076),.021,'white')
        shaft(a,b,.03,.012,.079,'rubber',6)
    oval(x,y,.468,.261,.26,.069,'joint')
    b=y+.223*s
    rod((x,y,.45),(x,b,.64),.039,'white')
    shaft(x,b,.021,.9,1.,'white')
    block(x-.205,b-.032,x+.205,b+.032,.51,.927,'white')
    oval(x,b,.753,.181,.05,.165,'joint')
    oval(x,b,.988,.137,.054,.063,'joint')
    for j in [x-.217,x+.217]:
        shaft(j,y,.017,.47,.655,'white')
        block(j-.03,y-.095,j+.03,y+.095,.65,.68,'joint')

def furnishings():
    global G
    G='L03 • White task desks and casters'
    for x in [2.71,4.04,5.37,6.7,8.03]:
        desk(x,19.962,-1)
        desk(x,20.638,1)
    for x in [2.69,4.03]:
        desk(x,16,1)
        desk(x,22.88,-1)
    for x in [10.85,12.2,13.55]:
        desk(x,30.95,-1)
        if x!=12.2:desk(x,28.77,1,False)
    desk(10.85,27.27,1)
    desk(13.55,26.88,1)
    desk(10.6,17.69,1)
    G='L03 • Workshop and pantry'
    for x,y in [(3.1,17.42),(5.88,16.51),(7.12,16.05),(8.24,17.08),(10.32,16.1)]:
        shaft(x,y,.019,.18,1.96,'ink')
        for j in range(3):
            a=tau*j/3
            rod((x,y,.76),(x+.368*sin(a),y+.368*cos(a),.012),.012,'ink')
        block(x-.065,y-.05,x+.067,y+.05,1.89,1.99,'charcoal')
    for x,y in [(5.05,17.06),(7.66,16.3),(10.12,16.11)]:
        block(x-.6,y-.022,x+.6,y+.022,.014,1.92,'ivory')
        for a in [x-.61,x+.61]:shaft(a,y,.014,.012,1.97,'chrome')
    shaft(7.83,17.49,.178,.012,.061,'white')
    shaft(7.83,17.49,.025,.06,1.18,'white')
    oval(7.83,17.49,1.17,.05,.229,.228,'white')
    block(13.48,15.44,14.3,19.06,.012,.966,'white')
    block(13.4,15.44,14.3,19.06,.966,1.018,'oak')
    for y in [16.14,16.95,17.79,18.61]:
        shaft(13.08,y,.038,.012,.651,'chrome')
        shaft(13.08,y,.173,.65,.71,'oak')
        shaft(13.08,y,.17,.012,.03,'chrome')
    block(13.48,19.18,14.3,20.05,.012,1.892,'aluminium')
    for z in [.32,.61]:block(13.47,19.18,13.48,20.05,z,z+.02,'ink')
    block(13.47,19.59,13.48,19.61,.61,1.89,'ink')
    # Wheeled dual-arm platform at the vestibule.
    x,y=12.62,21.06
    shaft(x,y,.294,.012,.237,'ink')
    shaft(x,y,.18,.22,1.04,'charcoal')
    oval(x,y,1.04,.156,.255,.154,'charcoal')
    shaft(x,y,.073,1.08,1.28,'ink')
    oval(x,y,1.357,.116,.118,.144,'ink')
    for s in [-1,1]:
        a=(x,y+s*.234,1.08)
        b=(x+.112,y+s*.395,.845)
        c=(x+.304,y+s*.36,.923)
        rod(a,b,.063,'charcoal')
        rod(b,c,.052,'charcoal')
        for p in (a,b,c):oval(*p,.071,.071,.071,'ink')
    for i in range(24):
        a=i*tau/24
        rod((7.889,17.49,1.17),(7.884,17.49+.211*cos(a),1.17+.211*sin(a)),.004,'steel')
    oval(7.891,17.49,1.17,.019,.055,.055,'aluminium')
    block(.23,20.32,.31,21.84,.012,2.41,'walnut')
    for z in [.1,.66,1.22,1.78,2.35]:
        block(.24,20.32,.65,21.84,z,z+.046,'walnut')
        if z<2:
            for i in range(5):block(.33,20.61+i*.102,.59,20.70+i*.102,z+.046,z+.29,['ivory','steel','blue'][i%3])
    for y in [27.7,28.38,30.11]:
        shaft(10.23,y,.019,.01,2.27,'ink')
        oval(10.23,y,2.26,.068,.068,.045,'ink')
    block(13.54,29.19,14.22,30.48,.012,.92,'walnut')
    for x in [13.61,14.15]:
        for y in [29.22,30.42]:shaft(x,y,.02,.92,2.04,'aluminium')
    for z in [.92,1.27,1.62,1.96]:
        block(13.55,29.19,14.22,30.46,z,z+.037,'white')
        for j in range(3):block(13.59,29.29+.32*j,13.88,29.53+.32*j,z+.037,z+.18,['oak','joint','blue'][j])
