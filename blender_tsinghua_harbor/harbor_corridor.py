"""Level 3, gallery to suite. Dimensions inferred from the two video passes."""
def build(h, b):
    h.PALETTE.update(
        corridorLiner=('4A4845', .68), corridorSlats=('C9C5B9', .43, .23),
        corridorPlaster=('F5F4EE', .79), corridorBezel=('858178', .29, .62),
        portalStone=h.PALETTE['greyMarble'], smokedBacking=('536361', .24),
        hallCrimson=('AB152E', .34, .18), hallWine=('582829', .26),
        hallWindow=('DEE8F1', .34, 0, 0, 2.1))
    def box(x,y,z,w,d,t,m):
        b.box(x,y,h.L+z,w,d,t,m)

    # 54 s: two square porcelain tiles between continuous stone perimeter bands.
    # 58 s: a black threshold separates them from the lift hall's stone floor.
    box(96.3,19,0,2.46,34,.011,'mortar')
    for start,end,n,mat,border in [(2,7.45,7,'greyMarble','darkInlay'),
                                   (7.75,36,35,'polishedTile','greyMarble')]:
        step=(end-start)/n
        for s in (-1,1):
            box(96.3+s*1.015,(start+end)/2,.011,.43,end-start,.009,border)
            for j in range(n):
                box(96.3+s*.4,start+(j+.5)*step,.011,.797,step-.003,.009,mat)
    box(96.3,7.6,.011,2.46,.30,.009,'darkInlay')
    for s in (-1,1):
        box(96.3+s*1.125,7.6,.02,.21,.32,2.61,'portalStone')
    box(96.3,7.6,2.63,2.46,.32,.27,'portalStone')

    def label(x,y,z,s,text,alt,w,t,m):
        h.sign(h.IN,text,alt,(x,y,h.L+z),(s,0),w,t,m)

    # s points from the room into the passage. Negative offsets recess the door.
    for s,x in [(1,95),(-1,97.6)]:
        def panel(offset,y,z,depth,width,height,material):
            box(x+s*offset,y,z,depth,width,height,material)

        def wall(a,c,stone=False):
            if c<=a:
                return
            y=(a+c)/2
            panel(-.006,y,0,.138,c-a,3.71,'mortar' if stone else 'officeWhite')
            if stone:
                for j in range(5):
                    panel(.07,y,.6*j,.014,c-a,.597,'veinStone')
            panel(.074,y,.02,.023,c-a,.118,'skirting')
            panel(.075,y,.138,.022,c-a,.005,'satinSteel')

        def office(y,number,wood=False):
            frame='hallWine' if wood else 'charcoal'
            panel(0,y,2.61,.15,1.84,1.10,'officeWhite' if y>7.6 else 'veinStone')
            panel(.005,y,2.48,.19,1.84,.13,frame)
            panel(-.072,y,.02,.016,1.84,2.46,'hallWine' if wood else 'smokedBacking')
            panel(0,y,0,.19,1.84,.022,'darkInlay')
            for k in (-1,1):
                panel(.005,y+k*.86,.02,.19,.12,2.46,frame)
                panel(-.04,y+k*.40,.035,.037,.792,2.435,'walnut' if wood else 'visionGlass')
                if wood:
                    panel(-.017,y+k*.52,.035,.02,.555,2.435,'hallWine')
                    for j in range(1,5):
                        panel(-.004,y+k*.52,j*.5,.006,.555,.005,'satinSteel')
                else:
                    panel(-.018,y+k*.4,1.02,.005,.79,.232,'frostGlass')
                    panel(-.018,y+k*.4,1.27,.005,.79,.015,'frostGlass')
                    for z in (.04,2.41):
                        panel(-.014,y+k*.71,z,.025,.165,.052,'satinSteel')
                low,high=(.88,1.18) if wood else (.52,1.94)
                for z in (low+.045,high-.045):
                    panel(.017,y+k*.105,z,.094,.028,.024,'satinSteel')
                panel(.064,y+k*.105,low,.032,.032,high-low,'satinSteel' if y<7.6 or wood else frame)
            plaque=y-s*1.115
            panel(.092,plaque,1.52,.032,.265,.114,'satinSteel')
            label(x+s*.111,plaque,1.58,s,number,number,.198,.073,'charcoal')
            panel(.094,plaque,1.27,.048,.104,.174,'charcoal')
            panel(.121,plaque,1.393,.006,.068,.012,'exitLED')

        def suite():
            panel(0,20,2.61,.15,3.08,1.1,'officeWhite')
            panel(.008,20,2.49,.186,3.08,.12,'charcoal')
            panel(0,20,0,.182,3.08,.026,'darkInlay')
            for k in (-1,1):
                panel(.008,20+k*1.48,.02,.186,.12,2.47,'charcoal')
                # Fixed sidelights with clear pinstripes in the privacy film.
                for lo,hi,mat in ((.036,1.02,'frostGlass'),(1.02,1.04,'visionGlass'),
                                  (1.04,1.29,'frostGlass'),(1.29,1.31,'visionGlass'),
                                  (1.31,2.48,'frostGlass')):
                    panel(0,20+k*1.166,lo,.018,.508,hi-lo,mat)
                y=20+k*.949
                panel(.447,y,.048,.885,.015,2.421,'visionGlass')
                for z in (.027,2.427):
                    panel(.079,y,z,.19,.056,.054,'satinSteel')
                for side in (-1,1):
                    panel(.794,y+side*.081,.44,.033,.032,1.64,'charcoal')
                    for z in (.471,2.015):
                        panel(.794,y+side*.04,z,.034,.082,.033,'charcoal')
            panel(.102,18.29,1.29,.062,.15,.285,'charcoal')
            panel(.136,18.29,1.328,.008,.117,.22,'panelLED')

        # 438–452 s: opposing glass entrances, then a timber door opposite the suite.
        doors=([(3.56,'301'),(15.42,'303'),(20,None),(24.02,'307'),(31.6,'309')]
               if s==1 else [(3.56,'302'),(8.86,'304'),(13.95,'306'),(20.4,'308'),(28,'310')])
        cursor=2
        for y,number in doors:
            half=.92 if number else 1.54
            if cursor<7.6<y:
                wall(cursor,7.6,True)
                cursor=7.6
            wall(cursor,y-half,y<7.6)
            if number:
                office(y,number,y==20.4)
            else:
                suite()
            cursor=y+half
        wall(cursor,36)

        # Low green directional panels in a stainless surround.
        for y in ([5.55,17.55,29] if s==1 else [10.85,25.2]):
            panel(.089,y,.297,.032,.39,.157,'satinSteel')
            panel(.108,y,.307,.009,.369,.137,'charcoal')
            label(x+s*.116,y,.375,s,'安全出口','EXIT',.164,.044,'exitLED')
            for k in (-1,1):
                panel(.115,y+k*.124,.368,.006,.058,.014,'exitLED')
                for j in (-1,1):
                    b.rod((x+s*.115,y+k*.159,h.L+.375),
                          (x+s*.115,y+k*.136,h.L+.375+j*.021),.006,'exitLED',6)

        for y in ([5.01,12.32,22.13] if s==1 else [31.9]):
            panel(.107,y,.96,.084,.737,1.183,'hallCrimson')
            panel(.152,y,.967,.017,.728,1.169,'satinSteel')
            panel(.166,y,1.017,.014,.632,1.063,'smokedBacking')
            panel(.176,y,1.104,.008,.546,.598,'hallCrimson')
            label(x+s*.184,y,1.49,s,'消火栓','HYDRANT',.403,.104,'officeWhite')
            label(x+s*.184,y,1.318,s,'119','119',.19,.087,'officeWhite')
            for j in range(3):
                panel(.182,y,1.152+j*.031,.005,.433,.009,'officeWhite')
            panel(.189,y+.301,1.47,.037,.029,.175,'satinSteel')
            if y in (12.32,31.9):
                panel(.225,y,.021,.296,.52,.611,'hallCrimson')
                panel(.227,y,.632,.31,.535,.033,'hallCrimson')
                panel(.379,y,.478,.014,.195,.04,'charcoal')
                label(x+s*.381,y,.31,s,'灭火器','FIRE',.36,.093,'officeWhite')

    # Return view at 442 s, louvered grille and alarm beside the portal.
    box(95.097,6.67,1.62,.037,.73,.876,'satinSteel')
    box(95.119,6.67,1.795,.012,.688,.66,'charcoal')
    for j in range(15):
        box(95.131,6.67,1.81+.043*j,.026,.685,.022,'satinSteel')
    for z in (1.34,2.43):
        box(97.485,7.08,z,.082,.116,.136,'hallCrimson')

    # Recessed twin spots, white gypsum at the landing, open baffles beyond.
    box(96.3,4.8,2.9,2.46,5.6,.14,'corridorPlaster')
    box(96.3,21.8,3.005,2.46,28.4,.08,'corridorLiner')
    for j in range(284):
        box(96.3,7.65+j*.10,2.90,2.46,.063,.105,'corridorSlats')
    for y in [2.8,4.4,6]+[8.48+1.6*i for i in range(17)]:
        for x in (95.73,96.87):
            h.post(b,x,y,h.L+2.862,.092,.055,'corridorBezel',14)
            h.post(b,x,y,h.L+2.857,.071,.006,'downLED',14)
    for j in range(7):
        y=9.25+4*j
        h.post(b,96.3,y,h.L+2.863,.088,.041,'corridorBezel',12)
        h.post(b,96.3,y,h.L+2.839,.052,.024,'corridorPlaster',12)

    # Daylit end window and deep reveals seen in the reverse pass.
    box(96.3,35.98,0,2.46,.1,.79,'officeWhite')
    box(96.3,35.98,2.48,2.46,.1,.62,'officeWhite')
    box(96.3,35.989,.79,2.46,.021,1.69,'hallWindow')
    for x in (95.4,97.2):
        box(x,35.94,.79,.65,.12,1.69,'officeWhite')
    for x in (95.74,96.3,96.86):
        box(x,35.93,.79,.042,.09,1.69,'satinSteel')
    box(96.3,35.88,.78,1.21,.22,.04,'portalStone')
    box(96.3,35.91,2.57,.46,.052,.195,'charcoal')
    h.sign(h.IN,'安全出口','EXIT',(96.3,35.88,h.L+2.668),(0,-1),.39,.09,'exitLED')
