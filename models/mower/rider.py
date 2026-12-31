"""Original seated groundskeeper, with both grips tied to the steering rim."""
from math import pi, tau, cos, sin
from mathutils import Matrix, Vector
from tractor import STEER, RIGHT, NORMAL, DOWN


def horizontal(m, rows, color, n=16):
    # Each section gives height, fore/aft centre, half width and half depth.
    count = 8 if m.low else n
    m.rounded([[(a*cos(i*tau/count), y+b*sin(i*tau/count), z)
                for i in range(count)] for z,y,a,b in rows], color)


def limb(m, start, end, sections, color, n=12):
    a, b = Vector(start), Vector(end)
    d = (b-a).normalized()
    v = d.cross(RIGHT).normalized()
    u = v.cross(d)
    count = 6 if m.low else n
    m.rounded([[a.lerp(b,t)+u*rx*cos(i*tau/count)+v*ry*sin(i*tau/count)
                for i in range(count)] for t,rx,ry in sections], color)


def legs(m, s):
    hip = (s*.106,.414,.892)
    knee = (s*.204,-.005,.821)
    ankle = (s*.28,-.02,.476)
    limb(m, hip, knee, [(-.16,.092,.093),(.06,.114,.104),(.54,.104,.095),
                       (.93,.086,.089),(1.094,.063,.066)], "denim")
    limb(m, knee, ankle, [(-.15,.062,.064),(.083,.088,.085),(.35,.081,.089),
                          (.73,.07,.073),(.81,.08,.078),(.88,.076,.076),(.954,.08,.078)], "denim")
    m.transform = Matrix.Translation(ankle) @ Matrix.Rotation(-s*.118,4,'Z')
    m.shell([(-.093,0,-.065,.125,.261),(-.037,0,-.067,.138,.266),
             (-.006,0,-.049,.134,.221),(.018,0,-.017,.125,.154),(.049,0,.004,.114,.117)],"leather",.059)
    m.box((0,-.063,-.093),(.137,.271,.028),"black",.014)
    if not m.low:
        m.shell([(.012,-.002,0,.153,.163),(.038,-.004,0,.161,.167)],"denim",.066)
        for j in range(3):
            m.beam((-.034,-.139+.019*j,.002+.01*j),(.034,-.139+.019*j,.002+.01*j),
                   .006,"beard",5)
    m.transform = Matrix.Identity(4)
    if not m.low:
        m.egg(knee,(.087,.085,.083),"denim",14,8)
        limb(m,knee,ankle,[(.68,.075,.077),(.745,.079,.077),(.81,.073,.073)],"denim")


def arms(m, s):
    shoulder = Vector((s*.183,.354,1.334))
    elbow = Vector((s*.275,.282,1.066+.022*s))
    angle = -.26 if s==1 else pi+.068
    radial = RIGHT*cos(angle) + DOWN*sin(angle)
    grip = STEER+.163*radial
    wrist = grip+Vector((s*.043,.065,.006))
    limb(m, shoulder, elbow, [(.29,.059,.063),(.68,.055,.062),(.985,.05,.048),
                              (1.08,.035,.032)],"skin")
    limb(m, elbow, wrist, [(-.11,.035,.032),(.14,.054,.05),(.41,.048,.046),
                           (.83,.032,.032),(1.06,.029,.026)],"skin")
    limb(m, shoulder, elbow, [(-.19,.039,.04),(-.08,.074,.076),(.12,.086,.089),
                              (.44,.077,.078),(.59,.075,.081)],"shirt")
    if not m.low:
        limb(m, shoulder, elbow, [(.55,.077,.082),(.59,.076,.082)],"rib")
        if s==1:
            limb(m, elbow, wrist, [(.796,.036,.036),(.889,.036,.036)],"black")
            m.egg(wrist+Vector((.033,.029,.012)),(.012,.022,.022),"steel",10,5)
            m.egg(wrist+Vector((.039,.028,.014)),(.008,.018,.018),"shadow",10,4)
        m.egg(elbow,(.051,.052,.05),"skin",12,7)
    # Hook the knuckles around the outside, thumb over the inside.
    m.egg(grip+Vector((s*.013,.019,.011)),(.042,.059,.04),"skin",12,7)
    if not m.low:
        for j in range(4):
            offset = (j-1.5)*.017
            p = grip+DOWN*offset
            limb(m, p+radial*.029+NORMAL*.018, p+radial*.021-NORMAL*.027,
                 [(0,.01,.008),(.5,.011,.009),(1,.009,.008)],"skin",6)
            m.beam(p+radial*.021-NORMAL*.023,p-radial*.005-NORMAL*.022,.016,"skin",6)
        m.egg(grip-radial*.015+NORMAL*.019,(.017,.035,.02),"skin",8,5)


def face(m):
    # Chin as origin. A slight turn, relaxed jaw, broad nose and short greying beard.
    m.transform = (Matrix.Translation((-.023,.279,1.441))
                   @ Matrix.Rotation(.193,4,'Z') @ Matrix.Rotation(-.041,4,'Y') @ Matrix.Rotation(-.042,4,'X'))
    head = m.transform.copy()
    horizontal(m,[(.007,-.039,.032,.041),(.03,-.021,.063,.067),
                  (.065,-.009,.076,.09),(.108,-.005,.085,.099),
                  (.144,.001,.086,.098),(.192,.005,.084,.092),
                  (.224,.011,.057,.061)],"skin",20)
    # Cropped hair around the back, then beard below the cheekbones.
    m.egg((0,.049,.128),(.084,.064,.092),"beard",16,9)
    beard_start = len(m.vertices)
    horizontal(m,[(-.003,-.049,.034,.036),(.013,-.037,.058,.059),
                  (.042,-.026,.071,.078),(.063,-.014,.076,.087)],"beard",18)
    # Rise along the jaw to the ear, leaving the cheeks and upper lip clear.
    for vertex in m.vertices[beard_start:]:
        q = head.inverted() @ vertex
        if q.z > .057:
            q.z += .032*(abs(q.x)/.076)**3
            q.x *= 1.09
            vertex[:] = head @ q
    if not m.low:
        horizontal(m,[(.075,-.098,.017,.013),(.088,-.106,.022,.021),
                      (.103,-.1,.014,.02),(.141,-.087,.011,.014)],"skin",12)
        m.egg((0,-.103,.048),(.029,.007,.007),"leather",12,4)
        m.egg((0,-.106,.046),(.023,.005,.0025),"shadow",10,4)
        m.egg((0,-.081,.016),(.032,.011,.012),"hair",10,4)
        for s in (-1,1):
            m.egg((s*.081,.006,.101),(.016,.021,.034),"skin",10,6)
            m.egg((s*.094,.004,.101),(.005,.013,.021),"skin",8,4)
            m.egg((s*.018,-.099,.085),(.012,.016,.011),"skin",8,5)
            m.egg((s*.018,-.101,.064),(.021,.01,.009),"beard",10,5)
            m.egg((s*.076,-.008,.125),(.01,.023,.043),"hair",9,5)
            m.egg((s*.073,-.031,.073),(.009,.014,.031),"beard",10,5)
    else:
        m.egg((0,-.10,.092),(.021,.022,.024),"skin")
        m.egg((0,-.095,.054),(.026,.009,.009),"beard")
    # Wraparound sunglasses, separate temples and highlights.
    for s in (-1,1):
        m.transform = head @ Matrix.Translation((s*.045,-.097,.124)) @ Matrix.Rotation(s*.345,4,'Z')
        m.egg((0,0,0),(.045,.015,.03),"shadow",14,7)
        if not m.low:
            m.egg((0,-.006,0),(.04,.013,.025),"lens",14,7)
            m.beam((s*.002,-.018,.012),(s*.023,-.016,.013),.003,"steel",5)
        m.transform = head
        m.beam((s*.08,-.084,.135),(s*.09,.013,.128),.011,"black")
    m.box((0,-.109,.133),(.032,.014,.011),"black")
    # Faded green ball cap with a curved peak.
    horizontal(m,[(.158,0,.095,.109),(.19,0,.094,.108),(.22,.002,.083,.093),
                  (.241,.005,.055,.064),(.248,.007,.019,.024)],"cap",20)
    if not m.low:
        m.egg((0,.007,.249),(.012,.012,.006),"cap",10,4)
        for s in (-1,1):
            m.egg((s*.069,.006,.225),(.004,.004,.004),"black",8,4)
    rings = []
    count = 6 if m.low else 20
    for j in range(count+1):
        t = j*2/count-1
        z = .169-.021*t*t
        fore = -.182+.073*t*t
        rings.append([(.093*t,fore,z-.016),(.093*t,-.042,z-.006),
                      (.093*t,-.042,z+.004),(.093*t,fore,z-.006)])
    m.loft(rings,"cap")
    m.transform = Matrix.Identity(4)


def rider(m):
    m.egg((0,.429,.886),(.208,.166,.111),"denim",16,7)
    for s in (-1,1):
        legs(m,s)
    shirt_start = len(m.vertices)
    horizontal(m,[(.916,.426,.178,.134),(.956,.414,.194,.149),
                  (.988,.409,.19,.154),(1.004,.405,.2,.153),
                  (1.023,.404,.187,.154),(1.067,.398,.19,.164),
                  (1.155,.371,.173,.142),(1.258,.361,.196,.138),
                  (1.342,.354,.209,.123),(1.383,.35,.176,.101),
                  (1.409,.332,.081,.082)],"shirt",20)
    limb(m,(0,.344,1.373),(0,.31,1.525),
         [(0,.075,.077),(.33,.062,.068),(1,.055,.058)],"skin",16)
    horizontal(m,[(1.385,.346,.114,.092),(1.408,.336,.093,.087),(1.416,.334,.072,.077)],"rib")
    if not m.low:
        horizontal(m,[(.944,.414,.195,.149),(.962,.414,.196,.153)],"rib",20)
        # Soft sleeve and chest seams, no lettering.
        for s in (-1,1):
            m.beam((s*.091,.281,1.391),(s*.19,.314,1.354),.005,"rib",5)
        m.transform = Matrix.Translation((.096,.245,1.252)) @ Matrix.Rotation(.39,4,'Z')
        m.box((0,0,0),(.077,.021,.081),"shirt",.004)
        m.box((0,-.01,.038),(.077,.007,.006),"rib")
        m.transform = Matrix.Identity(4)
    for vertex in m.vertices[shirt_start:]:
        # Shift the shoulders slightly to the right without shifting either grip.
        vertex.x -= .018*max(0,(vertex.z-.96)/.45)
        vertex.z += vertex.x*.054
    for s in (-1,1):
        arms(m,s)
    face(m)
