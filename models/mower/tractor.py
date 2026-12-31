"""Old garden tractor, authored facing Blender -Y. Distances in metres."""
from math import cos, sin, tau, pi
from mathutils import Matrix, Vector
from prop_mesh import Mesh

COLORS = dict(body="c5562e", rim="d6c7a4", steel="968771", black="242528",
              rubber="333336", shadow="131416", cream="f2e3ba", leather="81472e",
              shirt="e7ae4b", rib="b87531", denim="3c5872", cap="233f42",
              skin="c98865", beard="59453a", hair="948471", lens="425a65")

# Driver's left is Blender +X. FBX to Unity mirrors X.
HUBS = {f"Wheel_{axle}{side}": (sign*track, y, radius)
        for axle, track, y, radius in (("F", .352, -.575, .19), ("R", .371, .575, .27))
        for side, sign in (("L", 1), ("R", -1))}
STEER = Vector((0, .002, 1.077))
RIGHT = Vector((1, 0, 0))
DOWN = Vector((0, .80, -.60))
NORMAL = RIGHT.cross(DOWN)


class Part(Mesh):
    def __init__(self, low):
        super().__init__(low, COLORS)
        self.smooth = set()

    def rounded(self, rings, color):
        start = len(self.faces)
        self.loft(rings, color)
        self.smooth.update(range(start+2, len(self.faces)))

    def egg(self, center, radii, color, count=12, bands=7):
        n, layers = (6, 3) if self.low else (count, bands)
        x, y, z = center
        a, b, c = radii
        rings = []
        for k in range(layers+1):
            t = (k/layers-.5)*3.02
            rings.append([(x+a*cos(t)*cos(i*tau/n), y+b*cos(t)*sin(i*tau/n), z+c*sin(t))
                          for i in range(n)])
        self.rounded(rings, color)


def wheel(name, low):
    m = Part(low)
    x, _, r = HUBS[name]
    sign = 1 if x > 0 else -1
    half = .112 if r > .2 else .078
    n = 12 if low else 32
    profile = [(-1,.53), (-.84,1), (.84,1), (1,.53)] if low else [
        (-.87,.48), (-1,.66), (-.99,.82), (-.83,.956),
        (.83,.956), (.99,.82), (1,.66), (.87,.48)]
    m.rounded([[(u*half,v*r*cos(i*tau/n),v*r*sin(i*tau/n)) for i in range(n)]
               for u,v in profile], "rubber")
    m.beam((-half*1.01,0,0),(half*1.01,0,0),r*1.03,"rim",n)
    if low:
        m.beam((sign*half,0,0),(sign*(half+.03),0,0),.33*r,"black",8)
        return m

    # Tread tops follow a circle, so the rolling radius is constant as the hubs turn.
    for i in range(24):
        for side in (-1,1):
            rings = []
            for radius in (.946*r, r):
                ring = []
                for u, delta in ((-.88,-.047),(.88,-.047),(.88,.047),(-.88,.047)):
                    # Put an outer corner exactly at each quarter turn. The route
                    # gets its radius from the unrotated mesh's Y half-extent.
                    a = tau*i/24+delta+side*u*(.047/.88)
                    ring.append(((side*.423+u*.446)*half, radius*cos(a), radius*sin(a)))
                rings.append(ring)
            # X cross tangent is inward.
            m.loft([list(reversed(row)) for row in rings], "black")
    def cap(a, b, radius, color, y=0, z=0, steps=20):
        m.beam((sign*(half+a),y,z),(sign*(half+b),y,z),radius*2,color,steps)
    cap(0,.005,.438*r,"steel",steps=32)
    cap(.004,.011,.338*r,"rim")
    cap(.010,.037,.149*r,"black")
    cap(.036,.041,.121*r,"steel")
    for i in range(5):
        a = tau*i/5
        cap(.010,.021,.009,"steel",.224*r*cos(a),.224*r*sin(a),6)
        cap(.005,.008,.014,"shadow",.38*r*cos(a+.62),.38*r*sin(a+.62),8)
    return m


def steering(m):
    m.beam((0,-.231,.678), STEER, .046, "black", 8)
    m.beam(STEER-.056*NORMAL, STEER+.023*NORMAL, .081, "black", 10)
    n, k = (12,4) if m.low else (32,8)
    rings = []
    for i in range(n+1):
        d = RIGHT*cos(tau*i/n)+DOWN*sin(tau*i/n)
        rings.append([STEER+(.163+.014*cos(tau*j/k))*d-.014*sin(tau*j/k)*NORMAL
                      for j in range(k)])
    m.loft(rings,"black",False)
    for i in range(3):
        a = pi/2+tau*i/3
        m.beam(STEER, STEER+.165*(RIGHT*cos(a)+DOWN*sin(a)),.022,"black")


def chassis(m):
    box, beam = m.box, m.beam
    box((0,0,.309),(.368,1.64,.133),"black")
    for x,y,z in HUBS.values():
        beam((0,y,z),(x,y,z),.082,"black",8)
        box((x*.43,y,z+.048),(.101,.112,.157),"shadow")
    # Twin spindle attachment, rolled lip and a side-discharge hood.
    m.shell([(.065,0,.016,1.11,.491),(.106,0,.016,1.132,.509),
             (.186,0,.016,1.11,.49),(.205,0,.016,1.02,.408)],"body",.224,5)
    m.shell([(.084,0,.016,1.146,.526),(.106,0,.016,1.146,.526)],"steel",.23)
    m.shell([(.079,-.606,.032,.22,.311),(.105,-.604,.032,.225,.325),
             (.179,-.534,.032,.159,.282)],"rubber",.038)
    for s in (-1,1):
        beam((s*.307,.015,.198),(s*.307,.015,.246),.195,"black",10)
        box((s*.301,.017,.332),(.252,.464,.046),"body",.021)
        box((s*.301,.017,.361),(.218,.429,.019),"black")
        box((s*.14,-.921,.32),(.058,.214,.043),"steel")
        for j in range(5 if m.low else 8):
            box((s*.252,-.763+j*(.069 if m.low else .04),.718),(.014,.014,.088),"rubber")
        if not m.low:
            for i in range(9):
                box((s*.3,.044*i-.157,.373),(.194,.017,.007),"rubber")
            for y in (-.13,.163):
                beam((s*.439,y,.178),(s*.193,y,.303),.032,"steel")
            beam((s*.31,.022,.245),(s*.31,.022,.267),.082,"steel",12)
            box((s*.405,-.038,.208),(.045,.121,.027),"steel")
            box((s*.288,-.185,.374),(.106,.069,.014),"rubber")

    # Engine block and sloping, sun-bleached sheet metal bonnet.
    box((0,-.495,.483),(.415,.778,.323),"shadow",.051)
    m.shell([(.478,0,-.553,.447,.781),(.544,0,-.548,.488,.821),
             (.762,0,-.53,.481,.803),(.846,0,-.468,.445,.706),
             (.881,0,-.436,.382,.611)],"body",.091,5)
    box((0,-.956,.62),(.355,.039,.177),"black",.019)
    box((0,-.957,.7),(.364,.051,.079),"rim",.019)
    for s in (-1,1):
        box((s*.107,-.979,.701),(.128,.027,.057),"cream",.013)
        box((s*.24,-.534,.634),(.016,.562,.026),"rim")
        box((s*.243,-.622,.718),(.014,.341,.101),"black")
        if not m.low:
            box((s*.241,-.53,.606),(.017,.542,.01),"black")
            for y in (-.707,-.384):
                beam((s*.236,y,.564),(s*.251,y,.564),.018,"steel",8)
            for j in range(-3,4):
                box((s*.107+j*.015,-.994,.701),(.003,.004,.044),"rim")
            box((s*.217,-.987,.351),(.068,.069,.174),"black")
    box((0,-.991,.302),(.558,.083,.077),"black",.028)
    for i in range(5):
        box((0,-.979,.554+.021*i),(.335,.013,.009),"steel")
    if not m.low:
        for i in range(8):
            box((0,-.604+i*.046,.882),(.244,.022,.009),"black")
        beam((0,-.19,.833),(0,-.16,.881),.119,"black",18)
        beam((0,-.16,.881),(0,-.154,.89),.098,"steel",18)
        beam((-.177,-.21,.812),(-.18,-.10,.92),.015,"steel",8)
        m.egg((-.18,-.10,.92),(.024,.024,.039),"body",8,4)

    # Rear body clears the large tires. Seat sits on sprung runners.
    box((0,.504,.471),(.481,.602,.341),"body",.04)
    box((0,.527,.61),(.541,.554,.116),"black",.03)
    for s in (-1,1):
        m.shell([(.566,s*.37,.544,.273,.614),(.614,s*.37,.552,.274,.622),
                 (.65,s*.36,.545,.241,.547)],"body",.066)
        box((s*.162,.466,.696),(.071,.421,.089),"steel")
        box((s*.37,.85,.604),(.133,.02,.043),"body")
        if not m.low:
            for k in (-1,1):
                beam((s*.37+k*.049,.854,.604),(s*.37+k*.049,.866,.604),.012,"steel",6)
            box((s*.368,.488,.657),(.164,.263,.016),"rubber")
            beam((s*.401,.33,.67),(s*.401,.33,.805),.023,"steel",8)
            beam((s*.401,.33,.793),(s*.401,.641,.756),.033,"black",8)
            beam((s*.401,.641,.756),(s*.401,.641,.647),.023,"steel",8)
            box((s*.38,.274,.507),(.238,.037,.153),"rubber")
    m.shell([(.704,0,.45,.411,.337),(.767,0,.45,.507,.425),
             (.811,0,.46,.485,.411)],"black",.114)
    m.shell([(.741,0,.625,.462,.116),(.881,0,.667,.504,.127),
             (1.082,0,.707,.419,.087),(1.122,0,.708,.325,.064)],"rubber",.042)
    if not m.low:
        # Mismatched travel mug and the lift lever beside the seat.
        beam((-.334,.716,.645),(-.334,.716,.707),.122,"black",14)
        beam((-.334,.716,.702),(-.334,.716,.857),.091,"cap",16)
        beam((-.334,.716,.846),(-.334,.716,.863),.096,"rim",16)
        beam((-.334,.716,.861),(-.334,.716,.879),.099,"shadow",16)
        beam((.294,.389,.644),(.297,.214,.887),.019,"steel",8)
        m.egg((.297,.214,.89),(.026,.023,.044),"shadow",8,5)
        for j in range(6):
            box((0,.804,.419+.027*j),(.286,.021,.016),"black")
    steering(m)
