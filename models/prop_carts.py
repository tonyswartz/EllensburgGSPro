"""Three original two-seaters. Front is local -Y. No manufacturer artwork."""
from math import cos, sin, tau, pi
from mathutils import Matrix, Vector
from prop_mesh import Mesh, CART


def wheel(m, x, y, flat):
    n = 12 if m.low else 24
    z = .128 if flat else .226
    side = 1 if x > 0 else -1
    # Sidewall bulges over the squashed contact patch, rim stays round.
    def ring(offset, radius):
        points = []
        for i in range(n):
            t = tau*i/n
            h = z + radius*sin(t)
            bulge = max(0,.065-h)*.25 if flat else 0
            points.append((x+offset*(1+bulge*10),y+radius*cos(t),max(0,h)))
        return points

    profile = [(-.105,.115),(-.093,.226),(.093,.226),(.105,.115)] if m.low else [
        (-.095,.109),(-.112,.153),(-.105,.197),(-.085,.226),
        (.085,.226),(.105,.197),(.112,.153),(.095,.109)]
    m.loft([ring(*p) for p in profile],"rubber")
    hub_width = .108 if m.low else .101
    m.beam((x-hub_width,y,z),(x+hub_width,y,z),.228,"rim",n)
    if m.low:
        return
    for i in range(18):
        t = tau*i/18
        if z+.23*sin(t)<.016:
            continue
        m.transform = Matrix.Translation((x,y,z)) @ Matrix.Rotation(t,4,'X')
        m.box((0,.226,0),(.169,.009,.021),"black")
    m.transform = Matrix.Identity(4)
    def hub(u, v, r, color, dy=0, dz=0, steps=12):
        m.beam((x+u*side,y+dy,z+dz),(x+v*side,y+dy,z+dz),r*2,color,steps)
    hub(.10,.106,.086,"steel",steps=20)
    hub(.105,.128,.038,"pipe")
    hub(.127,.133,.032,"rim")
    for i in range(5):
        t = tau*i/5
        hub(.106,.111,.013,"shadow",.066*cos(t),.066*sin(t),6)
        hub(.106,.118,.009,"rim",.046*cos(t+.6),.046*sin(t+.6),5)


def steering(m):
    center = Vector((.245,-.29,1.008))
    u, v = Vector((1,0,0)), Vector((0,.79,-.613)).normalized()
    axis = u.cross(v)
    m.beam((.245,-.62,.64),center,.043,"pipe",8)
    m.beam(center-.04*axis,center+.019*axis,.083,"black",10)
    n = 10 if m.low else 20
    rings = []
    for i in range(n+1):
        t = i*tau/n
        r = u*cos(t)+v*sin(t)
        rings.append([center+(.18+.015*cos(a))*r-.015*sin(a)*axis
                      for a in [j*tau/(4 if m.low else 7) for j in range(4 if m.low else 7)]])
    m.loft(rings,"black",False)
    for i in range(3):
        t = pi/2 + i*tau/3
        m.beam(center,center+.18*(u*cos(t)+v*sin(t)),.024,"pipe")


def cart(variant, low):
    m = Mesh(low,CART)
    box,beam = m.box,m.beam
    wreck = variant == 2
    for y in (-.805,.775):
        for x in (-.475,.475):
            wheel(m,x,y,wreck and x>0 and y<0)
        beam((-.48,y,.226),(.48,y,.128 if wreck and y<0 else .226),.082,"black",8)
    if wreck:
        m.transform = Matrix.Translation((0,0,-.048)) @ Matrix.Rotation(.055,4,'Y') @ Matrix.Rotation(.038,4,'X')
    body = m.transform.copy()
    # Spine, running boards, floor, footwell and two separate bumper bars.
    box((0,0,.255),(.644,1.91,.142),"shadow")
    box((0,.013,.314),(1.118,1.046,.078),"black",.03)
    box((0,-.173,.359),(1.063,.677,.027),"mat")
    for s in (-1,1):
        box((s*.566,-.01,.346),(.065,1.02,.045),"steel")
        box((0,s*1.118,.347),(1.145,.125,.112),"black",.047)
        if not low:
            for x in (-.27,.27):
                box((x,s*.985,.316),(.067,.263,.062),"pipe")
            box((s*.536,-.01,.384),(.019,.981,.023),"black")
    # Narrow under-cowl leaves space for the front wheels. Rounded hood tapers to dash.
    box((0,-.783,.429),(.693,.61,.271),"body",.052)
    m.shell([(.474,0,-.82,1.096,.662),(.515,0,-.828,1.163,.66),
             (.67,0,-.789,1.145,.63),(.817,0,-.656,1.10,.445),
             (.848,0,-.64,1.046,.385)],"body",.127)
    box((0,-.452,.752),(1.048,.123,.181),"black",.028)
    box((0,-1.153,.537),(1.023,.026,.038),"trim")
    # Engine box, rear fenders, bag well, battery access seam.
    box((0,.355,.493),(1.037,.4,.273),"body",.044)
    box((0,.797,.402),(.686,.534,.21),"body",.03)
    m.shell([(.476,0,.631,1.119,.937),(.553,0,.622,1.157,.946),
             (.682,0,.565,1.116,.834)],"body",.103)
    box((0,.85,.696),(.85,.336,.04),"mat")
    box((0,.343,.673),(1.099,.476,.048),"black")
    for s in (-1,1):
        box((s*.572,.496,.594),(.015,.474,.028),"trim")
        box((s*.36,-1.117,.619),(.272,.05,.103),"black",.019)
        box((s*.356,-1.147,.621),(.203,.026,.072),"lamp",.012)
        box((s*.456,1.074,.556),(.145,.046,.076),"red",.013)
        if not low:
            box((s*.477,-1.144,.62),(.043,.024,.07),"amber")
            box((s*.301,-.387,.75),(.324,.018,.103),"shadow")
            box((s*.443,-.363,.78),(.07,.07,.074),"pipe")
            for i in range(4):
                box((s*.527,.267+i*.056,.49),(.015,.018,.113),"black")
            box((s*.511,.82,.705),(.044,.344,.076),"pipe")
    if not low:
        for i in range(4):
            box((0,-1.098,.402+i*.02),(.433,.033,.012),"shadow")
        for x in (.153,.324):
            box((x,-.362,.397),(.099,.135,.043),"pipe")
        box((0,-.379,.777),(.139,.021,.06),"steel")
    # Bench, stitched piping, grab rails and a hoop for bags.
    box((0,.35,.751),(1.13,.478,.136),"seat",.066)
    if not low:
        m.shell([(.75,0,.35,1.135,.485),(.762,0,.35,1.135,.485)],"pad",.067)
    for s in (-1,1):
        x = .581*s
        for y in (.215,.542):
            beam((x*.91,y,.635),(x,y,.905),.031,"pipe",6)
        beam((x,.215,.905),(x,.542,.905),.042,"black",6)
        beam((s*.36,.67,.695),(s*.36,.728,1.13),.036,"pipe")
        if not low:
            beam((s*.36,.728,1.046),(s*.36,.937,1.046),.026,"pipe")
    if not low:
        box((0,.936,1.046),(.753,.03,.044),"black")
        for x in (-.18,.18):
            box((x,.961,1.046),(.075,.022,.065),"steel")
    m.transform = body @ Matrix.Translation((0,.634,1.037)) @ Matrix.Rotation(-.13,4,'X')
    if variant == 1:
        box((0,0,0),(1.08,.12,.321),"seat",.053)
    else:
        for s in (-1,1):
            box((s*.276,0,(-.058 if wreck and s<0 else 0)),(.509,.125,.331),"seat",.05)
    m.transform = body
    steering(m)
    # Bent driver-side roof on the abandoned cart.
    for s in (-1,1):
        x = s*.518
        beam((x,-.649,.783),(x,-.502,1.75-.124*(wreck and s>0)),.035,"pipe")
        beam((x,.713,.63),(x,.76,1.75-.124*(wreck and s>0)),.04,"pipe")
    m.transform = body @ Matrix.Translation((0,0,1.752-.062*wreck)) @ Matrix.Rotation(.118*wreck,4,'Y')
    for y in (-.502,.76):
        box((0,y,-.008),(1.097,.041,.035),"pipe")
    m.shell([(.001,0,.063,1.217,1.874),(.04,0,.063,1.232,1.889),
             (.086,0,.063,1.103,1.737)],"top",.148)
    if not low:
        for x in (-.412,-.213,0,.213,.412):
            box((x,.064,.09),(.038,1.487,.015),"top")
        box((0,-.501,-.077),(.219,.048,.094),"black")
        box((0,-.474,-.077),(.197,.011,.077),"steel")
    return m
