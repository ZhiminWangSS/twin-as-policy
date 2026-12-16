"""Observed exterior details. Plan units are metres in the rotated architectural frame."""
from math import *
import random
rng=random.Random(8136)
def setup(d):
    globals().update({k:v for k,v in d.items() if not k.startswith('_')})

def shrub(g,x,y,z,r):
    ellipsoid(g,(x,y,z+r*.86),(r,r,.88*r),'olive',10,6)
    for k in range(7):
        a=tau*k/7
        ellipsoid(g,(x+.54*r*cos(a),y+.54*r*sin(a),z+1.09*r),(.53*r,.5*r,r*rng.uniform(.48,.74)),rng.choice(['leaf','olive','sage']),7,4)
def tree(x,y,z=0):
    g='Park • Shade trees'
    # Embed the base through the lawn even along the sloping garden margins.
    h=rng.uniform(5.6,9.4)
    r=rng.uniform(2.05,3.5)
    beam(g,(x,y,z-.38),(x+.11,y,z+h*.72),.172,'bark')
    for j in range(6):
        a=j*2.4
        dx,dy=cos(a)*r*.56,sin(a)*r*.56
        b=(x+dx,y+dy,z+h*rng.uniform(.68,.87))
        beam(g,(x+.04,y,z+h*(.39+.035*j)),b,.081,'bark',6)
        for k in range(4):
            t=a+1.57*k
            size=r*rng.uniform(.32,.52)
            ellipsoid(g,(b[0]+.28*r*cos(t),b[1]+.28*r*sin(t),b[2]+.23*r*k), (size,size*.93,size*.89),rng.choice(['pine','sage','olive','hedge'] if k>1 else ['pine','sage']),7,4)
def palm(x,y,z):
    g='Park • Royal palms'
    h=z+rng.uniform(7.9,11.7)
    post(g,x,y,.195,z-.2,h-1,'clad')
    post(g,x,y,.157,h-1,h+.25,'olive')
    for j in range(14):
        a=2.4*j
        v=[];f=[]
        for k in range(7):
            t=k/6;u=t*(2.7+.3*cos(j));w=.018+.32*sin(pi*t)**.68
            for s in [-1,0,1]:
                v.append((x+u*cos(a)-s*w*sin(a),y+u*sin(a)+s*w*cos(a),h+1.42*sin(t*pi*.86)+(j/6-1.98)*t-abs(s)*.14))
            if k:
                for i in (3*k-3,3*k-2):f.append((i,i+3,i+4,i+1))
        surface(g,v,f,rng.choice(['olive','sage','pine','leaf']))

def facade(a,b,low,high,n,kind,normal):
    # Along the actual edge, set glazing back from deep projecting spandrels.
    l=dist(a,b)
    tx,ty=(b[0]-a[0])/l,(b[1]-a[1])/l
    nx,ny=-ty*normal,tx*normal
    g='Skin • '+kind
    def band(u,v,d,D,z,Z,m):
        prism(g,[(a[0]+tx*s+nx*k,a[1]+ty*s+ny*k) for s,k in [(u,d),(v,d),(v,D),(u,D)]],z,Z,m)
    lab=kind.startswith('科研')
    pitch=(high-low)/n
    count=max(1,round(l/(1.52 if lab else 1.75)))
    for i in range(n):
        z=low+pitch*i;Z=z+pitch
        tint='pane' if lab else 'mirror'
        band(0,l,.006,.076,z,Z-.04,tint)
        band(0,l,.04,.36,z,z+pitch*.43,('clad' if lab else 'annex'))
        band(0,l,.04,.28,Z-.29,Z,'ash' if lab else 'annex')
        band(0,l,.076,.138,Z-.91,Z-.84,'charcoal' if lab else 'white')
        if lab:
            for j in range(0,count,3):
                x=j*l/count
                band(x,min(x+3*l/count-.05,l),.076,.084,z+pitch*.43,Z-.92,rng.choice(['pane','glint','tint','pane']))
        if kind=='科研楼 • West':
            for j in range(2,count,6):
                u=j*l/count
                band(u+.04,u+l/count-.04,.084,.19,z+pitch*.43,Z-.94,'mirror')
                beam(g,(-.19,a[1]+u+.03,Z-.94),(-.48,a[1]+u+.03,z+pitch*.43),.04,'charcoal')
    for j in range(count+1):
        u=j*l/count
        band(u-.036,u+.036,.085,.153,low,high,'charcoal' if lab else 'aluminium')
    if not lab:
        for u in (0,l-2.2):
            if l>4:band(u,u+2.2,.12,.42,low,high,'rd')
    elif kind=='科研楼 • West':
        for u in [1.1,7.7,14.3,20.9]:
            if u<l:band(u,u+1.08,.16,.53,low,high,'research')
    band(0,l,.01,.44,high-.48,high,'research' if lab else 'trim')

def skin():
    for name,h,coords in CAMPUS:
        p=trace(pairs(coords))
        if name=='研发楼连廊':continue
        if name=='科研楼北裙楼':
            facade(p[-1],p[0],.06,10,3,name,-1)
            facade(p[-2],p[-1],.06,10,3,name,-1)
            continue
        for a,b in zip(p,p[1:]+p[:1]):
            facade(a,b,.16,h,round(h/3.8),name,1)
    for p,h,n in [(north,72,14),(south,56,10)]:
        for a,b in zip(p,p[1:]+p[:1]):
            if a[0]==b[0]==0:facade(b,a,13.9,h,n,'科研楼 • West',1)
            else:facade(a,b,13.9,h,n,'科研楼 • Ribbon',-1 if p is north else 1)
    # Suspended screen above the recessed entry, within the west outline.
    facade((0,-26.4),(0,-3.4),13.9,38.8,6,'科研楼 • West',1)
    g='Skin • Research lettering'
    for i,ch in enumerate('科研楼'):
        label(g,ch,-.55,-11.56,18.9-1.55*i,(-1,0),.88,'ink')
    # R&D canopy follows its traced parallelogram.
    g='Skin • R&D atrium'
    a,b,c,d=trace(pairs('601 517 648 519 647 540 600 538'))
    def mix(a,b,t):return tuple(u+t*(v-u) for u,v in zip(a,b))
    for j in range(19):
        v,w=mix(a,b,j/18),mix(d,c,j/18)
        strip(g,v,w,.112,5.18,5.43,'aluminium')
        if j%3==0:
            for k in range(8):
                beam(g,(*mix(v,w,k/8),5.2),(*mix(v,w,(k+1)/8),6.19),.046,'aluminium')
            strip(g,v,w,.097,6.17,6.25,'aluminium')
            if j in [0,18]:post(g,*v,.16,-.02,5.25,'aluminium')
    for j in range(9):strip(g,mix(a,d,j/8),mix(b,c,j/8),.094,5.31,5.44,'aluminium')
    for x,y,t in [(-97.8,-45.4,'B'),(-65,-45.97,'A')]:
        box(g,x-3,y-.55,x+3,y+.18,.02,52.97,'rd')
        for k,ch in enumerate('研发楼'+t+'座'):label(g,ch,x,y+.21,22-k*2.15,(0,1),1.44,'white')
        for i in range(12):
            for s in (-2.3,2.3):box(g,x+s-.29,y+.18,x+s+.29,y+.215,3.5+i*4,5.5+i*4,'mirror')
    for j in range(16):
        top=13-j*.002
        strip(g,mix(d,c,j/16),mix(d,c,(j+1)/16),.16,.03,top,'tint')
        post(g,*mix(d,c,j/16),.066,.02,13,'aluminium')

def west():
    g='Atrium • Curtain wall'
    for i in range(39):
        y=-16.96+1.5*i
        z=3.78 if -8.8<y<-3.55 else .15
        box(g,-.054,y-.033,.214,y+.033,z,13.79,'charcoal')
        for k in range(1,9):
            if 1.5*k>z:beam(g,(-.08,y,1.5*k),(.24,y,1.5*k),.053,'chrome')
    for k in range(1,10):
        for y,Y in ([(-17,-8.8),(-3.55,40.2)] if k<3 else [(-17,40.2)]):
            box(g,-.06,y,.2,Y,k*1.5-.038,k*1.5+.027,'charcoal')
    for z in [4.43,8.95]:
        box(g,.17,-17,.42,-1.33,z-.17,z+.53,'annex')
    for y in [-16.75,-9.35,-3.18]:
        box(g,.17,y-.31,.42,y+.31,.28,13.78,'annex')
    for j in range(15):
        x=j*1.49
        box(g,x,40.09,x+.064,40.4,.02,13.74,'ink')
    for z in [F+H,T,T+3.2]:box(g,0,40.08,22,40.37,z-.14,z+.05,'aluminium')
    # Structural frame and glass transom.
    g='West • Portal'
    for j in range(4):
        x=-.9+j*.21
        y=-10.28+j*.36;Y=-2.07-j*.36;h=6.3-j*.79
        for a,b in [(y,y+.36),(Y-.36,Y)]:
            box(g,x,a,.02,b,F,h,'granite' if j%2==0 else 'bluestone')
        box(g,x,y+.36,.02,Y-.36,h-.79,h,'granite' if j%2==0 else 'bluestone')
    for a,b in [(-8.8,-8.18),(-4.17,-3.55)]:
        box(g,.02,a,.12,b,F,3.8,'glass')
        for y in (a,b):post(g,.06,y,.029,F,3.8,'chrome')
    box(g,-1.99,-9.05,-.01,-3.32,F,F+.012,'carpet')
    for k in range(29):
        x=-1.96+k*.067
        box(g,x,-9,x+.016,-.05-3.33,F+.012,F+.016,'ink')
    for y in [-10.88,-1.52]:
        for j in range(4):
            x=-.61-.48*j
            post(g,x,y,.22,F,F+.33,'white')
            shrub(g,x,y,F+.3,.33 if j else .6)
    for j in range(4):
        y=-15.7+j*.63
        box(g,-.83,y,-.12,y+.58,F,F+1.02,'aluminium')
        box(g,-.84,y+.045,-.83,y+.535,F+.12,F+.8,['blue','blue','red','leaf'][j])
        box(g,-.85,y+.09,-.83,y+.49,F+.84,F+.95,'ink')
    box(g,-.17,-15.96,-.1,-13.07,2.12,2.86,'trim')
    label(g,'垃圾分类',-.18,-14.51,2.49,(-1,0),.29,'ink')
    label(g,'深圳模力营AI生态社区',-.13,-.07,3.03,(-1,0),.28,'blue')
    label(g,'SHENZHEN FOUNDATION MODEL AI ECO-HUB',-.13,-.07,2.72,(-1,0),.105,'blue')
    g='West • Cantilever'
    for j in range(17):
        y=-14+j*.9375
        box(g,-7.44,y-.07,-.05,y+.07,5.26,5.55,'charcoal')
        if j%2==0:
            beam(g,(-7.08,y,5.54),(-.11,y,10.52),.065,'chrome')
            beam(g,(-7.08,y,5.52),(-6.86,y,5.65),.14,'steel')
    for j in range(10):
        x=-7.4+.81*j
        box(g,x-.062,-14.08,x+.062,1.08,5.32,5.62,'ink')
    for j in range(16):
        y=-14+j*.9375
        box(g,-7.14,y,-7.09,y+.925,5.61,6.75,'glass')
        post(g,-7.115,y,.027,5.5,6.76,'steel')
    box(g,-7.52,-14.12,-7.34,1.12,5.22,5.68,'charcoal')
    g='West • Eco gallery'
    for y,Y in [(1.6,2.94),(26,30)]:
        box(g,-.85,y,.01,Y,F,10.45,'granite')
    box(g,-.85,2.94,.01,26,8.2,10.45,'granite')
    for i in range(16):
        y=3.24+1.5*i
        box(g,-.082,y-.034,.01,y+.034,F,8.2,'steel')
    for i in range(20):
        y=2.95+1.15*i
        box(g,-.092,y,-.084,y+.014,8.22,10.42,'ink')
    for y in [10,16,22]:
        for z in [1.7,6.4]:
            a=[(-.47,y,z),(-.47,y+1.33,z),(-.1,y+1.33,z+1.28),(-.1,y,z+1.28)]
            surface(g,a,[(0,3,2,1)],'pane')
            for u,v in zip(a,a[1:]+a[:1]):beam(g,u,v,.034,'ink')
    y0=6.1
    box(g,-.12,y0-1.4,-.07,y0+1.4,F,3.13,'mirror')
    # Elliptical mouth with flared deep reveal clipped by terrace.
    profiles=[(-.15,2.97,1.64),(-1.27,2.97,1.64),(-1.28,2.56,1.5),(-.24,1.52,1.31),(-.15,1.52,1.31)]
    for (x,r,h),(X,R,H1) in zip(profiles,profiles[1:]):
        def point(j,x,r,h):
            a=asin((F-1.3)/h);t=a+(pi-2*a)*j/60
            return x,y0+r*cos(t),1.3+h*sin(t)
        v=[point(j,*b) for j in range(61) for b in [(x,r,h),(X,R,H1)]]
        surface(g,v,[(i,i+1,i+3,i+2) for i in range(0,120,2)],'white')
    label(g,'力合微智慧物联生态馆',-.19,6.95,3.57,(-1,0),.34,'white')
    label(g,'IoT Ecosystem',-.19,4.23,3.57,(-1,0),.124,'white')
    for x in [-7.89,-4.7,-1.7]:box(g,x,-18,x+.08,28,F,F+.004,'step')
    for y in [-15,-9.25,-3.24,1.1,5.27,10,15,20,25]:
        box(g,-7.9,y,-.1,y+.115,F,F+.006,'granite')
    for i in range(3):
        x=-9.1+.4*i
        box(g,x-.01,-18,x+.042,29,.14*i+.089,.14*i+.14,'granite')
    for y in (29.12,30.88):
        end=-8.56 if y<30 else -7.97
        for x in [-13.8,-11,end]:post(g,x,y,.036,.42*(x+13.9)/6-.02,.93+.42*(x+13.9)/6,'steel')
        beam(g,(-13.8,y,.937),(end,y,.93+.42*(end+13.9)/6),.04,'chrome')

def build(d):
    setup(d)
    skin()
    west()
    park()
    garden()
    finish()

def vehicle(x,y,paint,suv):
    g='Park • Parked vehicles'
    def body(w,L,h,k,m):box(g,x-w,y-L,x+w,y+L,h,k,m)
    body(.84,2.09,.24,.8,paint)
    body(.86,2.13,.34,.48,'charcoal')
    body(.83,2.06,.79,.9,paint)
    top=1.61 if suv else 1.41
    # Four raked panes between shoulder and roof.
    base=[(x+dx,y+dy,.9) for dx,dy in rect(-.8,-1.68 if suv else -1.41,.8,1.56)]
    roof=[(x+dx,y+dy,top) for dx,dy in rect(-.66,-1.35 if suv else -.92,.66,.9)]
    surface(g,base+roof,[(i,(i+1)%4,(i+1)%4+4,i+4) for i in range(4)],'tint')
    for a,b in zip(base,roof):beam(g,a,b,.042,paint)
    box(g,x-.69,roof[0][1],x+.69,roof[2][1],top,top+.047,paint)
    for s in [-1,1]:
        beam(g,(x+s*.8,y,.9),(x+s*.66,y,top),.038,'rubber')
        ellipsoid(g,(x+s*.864,y+.81,1.06),(.155,.104,.077),paint)
        for t in (-1,1):
            p=y+1.43*t
            beam(g,(x+.73*s,p,.31),(x+.913*s,p,.31),.317,'rubber',16)
            beam(g,(x+.91*s,p,.31),(x+.918*s,p,.31),.19,'aluminium',14)
            for k in range(5):
                a=tau*k/5
                beam(g,(x+.919*s,p,.31),(x+.919*s,p+.174*sin(a),.31+.174*cos(a)),.022,'steel',5)
        box(g,x+s*.59-.196,y+2.08,x+s*.59+.196,y+2.11,.63,.756,'white')
        box(g,x+s*.59-.196,y-2.11,x+s*.59+.196,y-2.08,.63,.756,'red')
        box(g,x-.19,y+s*2.1-.025,x+.19,y+s*2.1+.025,.47,.59,'blue')
    box(g,x-.38,y+2.09,x+.38,y+2.1,.62,.78,'ink')
def park():
    g='Park • North entry'
    for i in range(12):
        x=-58.23+i*2.55
        for j,y in enumerate([51.88,63.68]):
            if (i+2*j)%7!=4:vehicle(x,y,rng.choice(['white','white','red','pane','aluminium','mirror','charcoal']),i%3==0)
    for i in range(7):
        x=-59.5+i*5.1
        post(g,x,65.6,.073,-.02,2.67,'trim')
        beam(g,(x,65.6,2.3),(x,61.6,2.95),.071,'white')
        if i:prism(g,rect(x-5.1,61.55,x,65.8),2.97,3.07,'trim')
        post(g,x,65.6,.066,2.6,3,'white')
    for x,word in [(-85.8,'厚德载物'),(-71,'自强不息')]:
        outline=[(-1.74,0),(-1.77,.53),(-1.07,1.64),(-.49,1.84),(0,1.62),(.33,1.92),(1.24,1.72),(1.65,1.4),(1.73,.03)]
        for j in [0,1]:
            pts=[(x+u,47+j,h-.08) for u,h in outline]
            surface(g,pts,[tuple(range(9)) if j else tuple(reversed(range(9)))],'rock')
            if j:label(g,word,x,48.018,.83,(0,1),.52,'red')
            else:label(g,word,x,46.982,.83,(0,-1),.52,'red')
        surface(g,[(x+u,47+j,h-.08) for j in range(2) for u,h in outline],[(i,i+9,9+(i+1)%9,(i+1)%9) for i in range(9)],'rock')
        for i in range(11):shrub(g,x-1.65+i*.33,48.29,-.04,.32)
    for y in (58.7,61,63.3,65.6):shrub(g,-78.18,y,.51,.48)
    for s in (-1,1):
        x=-78.17+s*4.7
        box(g,x-.62,63.7,x+.62,67.9,-.03,4.1,'granite')
        box(g,x-.68,63.63,x+.68,67.94,4.1,4.28,'ash')
    box(g,-79.29,66.74,-77.06,70.22,2.74,2.93,'ivory')
    label(g,'北2门',-78.16,66.98,2.34,(0,-1),.3,'white')
    for i in range(10):
        y=23.8+3.8*i
        x=-78.72+max(0,y-29)*.017
        box(g,x-.06,y,x+.06,y+1.97,.018,.022,'white')
    for x in [-80.43,-76.45]:
        for y in [27,43,52]:
            s=1 if x>-78 else -1
            box(g,x-.08,y-1.3,x+.08,y+1.3,.019,.024,'white')
            prism(g,[(x-.33,y+s),(x+.33,y+s),(x,y+2*s)],.019,.026,'white')
    for y in [40,57.6,60.5]:
        for i in range(19):
            x=-82.1+.397*i
            box(g,x,y,x+.396,y+.28,.075,.078,'rubber' if i%2 else 'yellow')
    for s in [-1,1]:
        for a,b in [(23,27),(30.5,45),(50,51.3),(61.2,72)]:
            n=round((b-a)/.58)
            for j in range(n):
                y=a+(b-a)*j/n;x=-78.75+max(0,y-29)*.017+s*4.12
                box(g,x-.089,y,x+.089,y+(b-a)/n,.025,.145,'yellow' if j%2 else 'ink')
    g='Park • Rotary curbs'
    for r in [16.31,21.2]:
        for a,b in ([(0,360)] if r<17 else [(10,76),(104,169),(191,259),(281,350)]):
            p=arc(*R,r,a,b,round(r*radians(b-a)/.57))
            for j,(u,v) in enumerate(zip(p,p[1:])):
                strip(g,u,v,.226,.022,.167,'yellow' if j%2 else 'ink')
            path(g,arc(*R,r+(.24 if r<17 else -.24),a,b,len(p)-1),.096,.029,'yellow',.024)
            path(g,arc(*R,r+(-.76 if r<17 else 1.87),a,b,len(p)-1),.87,.7 if r<17 else .56,'hedge',.05 if r<17 else -.02)
    for j in range(36):
        t=tau*j/36
        shrub(g,R[0]+14.2*cos(t),R[1]+14.2*sin(t),.49,rng.uniform(.63,1.04))
        if j%3==0:tree(R[0]+8.75*cos(t),R[1]+8.75*sin(t),.5)
        if j%2==0 and j not in (0,8,18,26,28):tree(R[0]+26*cos(t+.09),R[1]+26*sin(t+.09))
    for j in [5,20,65,111,156,195,258,295]:
        t=radians(j);x=R[0]+15*cos(t);y=R[1]+15*sin(t)
        post(g,x,y,.045,.5,2.65,'aluminium')
        for r,m,z in [(.44,'blue',2.46),(.285,'red',1.63),(.233,'white',1.63)]:
            a=(x+cos(t)*.08,y+sin(t)*.08,z)
            beam(g,(x,y,z),a if m!='white' else (x+cos(t)*.095,y+sin(t)*.095,z),r,m,24)
        for txt,h,z,m in [('5',.29,1.63,'ink'),('→',.41,2.46,'white')]:
            label(g,txt,x+cos(t)*.11,y+sin(t)*.11,z,(cos(t),sin(t)),h,m)
    for x,y in [(-86,59),(-66,49),(-72,34),(-83,35),(-91,34),(-61,28),(-87,-31),(-73,-30),(-64,-34),(-54,-39),(-95,-34),(-111,-29),(-106,8),(-102,18),(-116,-11),(-12,-22),(-8,-27),(-2,-29),(-1,-37),(-30,-37),(-26,-32),(-38,-35),(-47,-36),(-39,-28),(-22,-24),(-94,43),(-93,53)]:
        tree(x,y)
    for x in (-84,-72.35):
        for y in ((26,38,44,57) if x==-84 else (26,38,46,54)):palm(x,y,0)

def garden():
    g='Park • Walkway'
    for x in range(-57,-22):
        box(g,x,-2.9,x+(.12 if x%5==0 else .011),2.9,.013,.015,'joint')
    for y in range(-2,3):
        box(g,-57,y,-23,y+.011,.013,.014,'joint')
    for s in [-1,1]:
        for a,b in [(-54,-48.7),(-46,-35)]:
            for j in range(ceil(b-a)*2):
                x=a+j*.5
                if x>=b:continue
                box(g,x,s*3.08-.165,min(b,x+.5),s*3.08+.165,.015,.154,'yellow' if j%2 else 'ink')
                if j%2==0:shrub(g,x+.23,s*3.49,.17,.33)
        for x in [-55,-43,-34]:
            lamp(g,x,4.17*s,.01)
        for j in range(7):shrub(g,-56.82,s*.71+(j-3)*.127,.57,.19)
        y=s*2.61
        post(g,-56.9,y,.255,.231,.279,'red',24)
        for i in range(6):
            x=-24.16+i*.39
            a,b=sorted([3.45*s,13.75*s])
            box(g,x-.036,a,x+.007,b,.803-.14*i,.842-.14*i,'charcoal')
        for y in (3.29*s,13.89*s):
            for j in range(5):shrub(g,-28.8+j*.96,y,.89,.57)
    for y in [15.2,20.25,25.25,30.25,35.25]:
        x=-22.3
        box(g,x-1.14,y-1.13,x+1.14,y+1.13,.43,.52,'bluestone')
        post(g,x,y,.097,.55,1.97,'bark')
        for j in range(4):
            a=j*2.4
            t=(x+cos(a)*.51,y+sin(a)*.51,1+j*.27)
            beam(g,(x,y,.83),t,.047,'bark')
            shrub(g,*t,.416)
    for x,y in [(-45,36),(-49,40),(-49,25.5),(-33,32.3),(-59,44),(-62,49),(-27,23),(-27,25),(-49,6),(-37,7),(-42,13),(-48,-7),(-29,-10)]:shrub(g,x,y,-.015,.81)
    for x,y in [(-35.3,34.6),(-28,23.5),(-44,38),(-58,50),(-52,46.7)]:lamp(g,x,y,-.02)
    for x,y in [(-22,14),(-22,-14),(-31,5)]:
        post(g,x,y,.089,-.03,.69,'red')
        beam(g,(x-.17,y,.5),(x+.17,y,.5),.057,'red')
        ellipsoid(g,(x,y,.69),(.115,.115,.092),'red')
def lamp(g,x,y,z):
    box(g,x-.109,y-.109,x+.109,y+.109,z,z+3.4,'steel')
    box(g,x-.085,y-.112,x+.085,y+.112,z+1.71,z+3.35,'mist')
    for j in range(9):
        for s in [-1,1]:
            beam(g,(x+s*.086,y-.12,z+1.74+j*.17),(x-s*.086,y-.12,z+1.91+j*.17),.012,'steel',5)

def finish():
    g='Skin • Roof details'
    # Amap z18 shows pale gridded roofs and closely spaced R&D plant banks.
    for i,(name,h,data) in enumerate(CAMPUS):
        if i==2:continue
        p=trace(pairs(data))
        prism(g,p,h,h+.06,'research')
        for a,b in zip(p,p[1:]+p[:1]):strip(g,a,b,.26,h,h+.68,'annex')
        if i>=2:continue
        for j in range(11):
            x=p[0][0]+5.2+j*4.96
            for k in range(3):
                y=p[0][1]-5.2-4.8*k
                box(g,x-1.71,y-1.23,x+1.71,y+1.23,h,h+1.31,'ash')
                for dx in [-.77,.77]:
                    post(g,x+dx,y,.675,h+1.31,h+1.36,'charcoal')
                    post(g,x+dx,y,.17,h+1.36,h+1.42,'aluminium')
                    for r in range(4):
                        t=r*pi/2
                        beam(g,(x+dx,y,h+1.375),(x+dx+.63*cos(t),y+.63*sin(t),h+1.375),.061,'steel',5)
            strip(g,(x-2,p[0][1]-2),(x-2,p[0][1]-20),.08,h+.05,h+.08,'clad')
    for p,h in [(north,72),(south,56)]:
        for a,b in zip(p,p[1:]+p[:1]):strip(g,a,b,.22,h,h+.44,'research')
        for i in range(4):
            x=21.5 if h==72 else 28
            y=5+4*i if h==72 else -58+4*i
            box(g,x-2.33,y-1.67,x+2.33,y+1.67,h,h+1.63,'ash')
            for dx in [-1.2,1.2]:post(g,x+dx,y,.92,h+1.62,h+1.68,'charcoal')
    for i in range(5):
        for j in range(6):
            x=1+i*4.55;y=1+j*6.3
            box(g,x,y,x+4.5,y+6.25,72.01,72.034,'annex')
    # Clad end return, head and sill of the west infill screen.
    g='Skin • West return'
    for z in [13.79,38.61]:
        box(g,0,-26.4,16,-17,z,z+.19,'roof')
        box(g,0,-17,.58,-3.4,z,z+.19,'roof')
    facade((0,-26.4),(16,-26.4),13.8,38.8,6,'科研楼 • Ribbon',-1)
    for j in range(6):
        z=13.8+j*4.16
        box(g,.03,-26.4,16,-26.25,z,z+4.16,'tint')
        box(g,.025,-26.4,.15,-3.4,z,z+4.16,'tint')
    for j in range(7):
        y=-25.8+j*3.54
        box(g,.1,y,.64,y+.53,13.79,38.8,'clad')
    for j in range(8):
        y=-25.97+j*1.2
        box(g,-.08,y,.22,y+.058,.13,13.82,'charcoal')
    for z in [4.68,9.18,13.62]:
        box(g,-.26,-26.4,.34,-17,z-.4,z+.16,'clad')
        box(g,0,-26.4,16,-25.53,z-.4,z+.16,'clad')
    for x in [1.3,4.35,8.35,12.04,14.97]:
        tree(x,-22,.14)
    g='Skin • R&D doors'
    for i in range(19):
        x=-93+i*1.28
        box(g,x,-45.1,x+.094,-44.91,3.54 if -81<x<-77 else .02,12.98,'aluminium')
    for z in [1.8,3.55,7.25,10.11,12.85]:
        box(g,-93,-45,-70,-44.82,z,z+.103,'aluminium')
    for x in (-90,-86.8,-83.6,-77.2,-74):
        box(g,x,-45.31,x+2.9,-44.76,.03,3.39,'mirror')
        for dx in (.01,1.44,2.87):box(g,x+dx,-44.76,x+dx+.031,-44.71,.03,3.39,'chrome')
        for dx in (1.26,1.62):post(g,x+dx,-44.65,.029,.81,1.82,'aluminium')
    for x in [-92,-87,-75,-72]:
        post(g,x,-37.16,.161,-.05,5.35,'aluminium')
        for s in (-1,1):beam(g,(x,-37.16,3.22),(x+s*1.73,-37.16,5.3),.072,'aluminium')
    for x,y in [(-62,-25),(-67,-26.9),(-71,-27.1),(-88,-27),(-96,-22),(-102,-18)]:
        shrub(g,x,y,-.05,1.42)
    g='Park • Planting and drainage'
    for y in [54.18,61.21]:
        box(g,-59.54,y,-28.92,y+.13,.013,.024,'yellow')
        box(g,-59.54,y-.23,-28.92,y-.08,.013,.022,'steel')
    for x in [-58,-54,-45,-38,-32,-26]:tree(x,68)
    for x in [-65,-68,-72.5]:tree(x,43)
    for j in range(8):
        x=-74.6+j*1.42
        for y in [49.8,50.3]:shrub(g,x,y,-.03,.37)
    for i in range(14):
        x=-29+.49*i
        box(g,x,3.15,x+.49,3.45,.828,.92,'bluestone')
    for j in range(23):
        y=-17.8+2*j
        box(g,-9.32,y,-9.182,y+1.98,0,.006,'charcoal')
        for k in range(9):box(g,-9.32,y+.22*k,-9.182,y+.22*k+.021,.006,.009,'ash')
    for i in range(5):
        x=-21.01
        y=14.8+5.05*i
        post(g,x,y,.054,-.03,4.95,'white')
        beam(g,(x,y,4.91),(x+1,y,4.91),.046,'white')
        box(g,x+.55,y-.1,x+1.16,y+.1,4.813,4.96,'aluminium')
    # Small cobbles at the brick entrance to the park.
    for a,b in zip(brick,brick[1:]):
        n=ceil(dist(a,b)/.32)
        def pt(t):return tuple(u+(v-u)*t/n for u,v in zip(a,b))
        for i in range(n):strip(g,pt(i),pt(i+.08),1.34,.021,.023,'joint')
    # Secondary pavers branching across the grass, as at 05:45.
    for j in range(7):
        p=(-44+j*.67,38-j*.96)
        strip(g,p,(p[0]+.32,p[1]-.42),.97,-.021,.017,'step')
    g='West • Portal details'
    for y in (5.46,6.74):
        box(g,-.212,y-.624,-.124,y+.624,F,2.32,'tint')
        post(g,-.236,y+(.54 if y<6.1 else -.54),.023,.85,1.66,'steel')
    for s in [-1,1]:
        for j in range(4):
            y=6.1+s*1.99
            box(g,-.91,y-.139,-.89,y+.139,1.22+.103*j,1.247+.103*j,'steel')
    for j in range(8):
        y=-14+j*1.875
        beam(g,(-7.11,y,5.58),(-7.11,y+1.23,6.75),.053,'aluminium')
        beam(g,(-7.11,y,5.58),(-6.1,y,6.79),.049,'chrome')
