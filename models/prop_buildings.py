"""Roof geometry from handoff and lidar. Fenestration and finishes are illustrative."""
from math import atan2, hypot, atan
from mathutils import Matrix, Vector
from prop_mesh import Mesh, HOUSE

# Horizontal midpoint of roof extents, vertical datum at low exposed foundation.
CLUB = (680239.07, 5210028.95, 488.10)
TEAL = (680263.27, 5210023.65, 487.80)


def frame(a, b):
    dx,dy = b[0]-a[0],b[1]-a[1]
    return (Matrix.Translation(((a[0]+b[0])/2,(a[1]+b[1])/2,0))
            @ Matrix.Rotation(atan2(dy,dx),4,'Z')), hypot(dx,dy)


def window(m, x, bottom, width, height, door=False):
    box = m.box
    z = bottom+height/2
    box((x,.056,z),(width+.13,.112,height+.11),"frame")
    box((x,.125,z),(width,.042,height),"glass")
    if door:
        box((x,.16,bottom+.31),(width,.051,.62),"frame")
        box((x,.193,bottom+1.0),(.045,.061,.37),"sill")
    if m.low:
        return
    box((x,.123,bottom+height+.095),(width+.25,.245,.07),"trim")
    if not door:
        box((x,.143,bottom-.078),(width+.26,.278,.074),"sill")
        box((x,.167,z),(.057,.05,height),"trim")
    box((x,.166,bottom+height-.31),(width,.05,.043),"trim")
    for side in (-1,1):
        box((x+side*(width/2+.022),.16,z),(.05,.045,height+.07),"trim")


def clubhouse(data, low):
    m = Mesh(low,HOUSE)
    box = m.box
    for wing,part in enumerate(data['buildings_by_hand']):
        roof = part['roof_navd88_m']-CLUB[2]
        ground = part['ground_on_the_course_side_navd88_m']-CLUB[2]
        path = [(e-CLUB[0],n-CLUB[1]) for e,n in part['corners']]
        # Clockwise survey polygons. Common wall gets no outside trim.
        m.transform = Matrix.Identity(4)
        for bottom,top,color in ((0,ground-.08,"slab"),(ground-.08,roof-.24,"wall"),
                                 (roof-.24,roof,"cap")):
            m.loft([[(x,y,z) for x,y in reversed(path)] for z in (bottom,top)],color)
        for i,(a,b) in enumerate(zip(path,path[1:]+path[:1])):
            if i == (4 if wing else 1):
                continue
            m.transform,w = frame(a,b)
            box((0,.10,roof-.185),(w+.20,.26,.205),"frame")
            box((0,.112,roof-.052-.003*i),(w+.23,.29,.092),"trim")
            box((0,.034,ground+.196),(w,.084,.54),"brick")
            if not low:
                box((0,.055,ground+.481),(w,.121,.057),"sill")
                for s in (-1,1):
                    box((s*(w/2-.09),.064,ground+1.32),(.146,.155,2.65),"trim")
                if w>9:
                    x = w/2-.37
                    box((x,.146,(roof-.2)/2),(.086,.088,roof-.2),"frame")
                    for z in (ground+.56,ground+2.22):
                        box((x,.145,z),(.103,.109,.042),"sill")
            if wing:
                if i == 1:
                    for j in range(5):
                        window(m,(j-2)*2.38,ground+.77,1.7,1.33)
                if i == 3:
                    window(m,-1.9,ground+.01,1.01,2.21,True)
                    window(m,1.02,ground+.78,2.19,1.37)
                if i == 2:
                    window(m,0,ground+.75,1.59,1.37)
                continue
            if i in (0,2,3,5):
                count = {0:7,2:2,3:5,5:8}[i]
                for j in range(count):
                    x = (j-(count-1)/2)*(w-1.01)/count
                    door = (i,j) in ((3,3),(5,1))
                    window(m,x,ground+(.055 if door else .705),
                           1.14 if door else (w-1.01)/count-.41,2.16 if door else 1.51,door)
                    if not low and door:
                        for s in (-1,1):
                            box((x+s*.964,.18,ground+1.95),(.18,.19,.321),"lamp")
                            box((x+s*.964,.18,ground+2.12),(.225,.236,.091),"black")
                        box((x,.488,ground+2.389),(2.74,1.04,.144),"frame")
                        box((x,.489,ground+2.48),(2.79,1.09,.054),"trim")
            # Concrete walk along the long course wall. Footings disappear in the bank.
            if i == 5:
                box((0,1.11,ground-.132),(w,2.25,.467),"slab")
                for x in (-2.8,3.3,8.17):
                    for k in range(3 if not low else 1):
                        box((x,.78+.165*k,ground+.57),(1.981,.152 if not low else .49,.076),"wood")
                    for s in (-1,1):
                        box((x+s*.731,.944,ground+.293),(.144,.431,.491),"frame")
                    if not low:
                        for k in range(2):
                            box((x,.702,ground+.784+k*.162),(1.981,.063,.143),"wood")
                        for s in (-1,1):
                            box((x+s*.731,.645,ground+.705),(.076,.073,.659),"frame")
                if not low:
                    for j in range(1,10):
                        box(((j/10-.5)*w,1.14,ground+.104),(.013,2.177,.009),"vent")
            if i == 6:
                window(m,-2.51,ground+.94,1.71,1.21)
    m.transform = Matrix.Identity(4)
    # Small vents near raised returns on the white roof. Their type is inferred.
    for e,n in [(235.1,35.1),(232.3,28.9),(247.6,19.9)]:
        x,y = e+680000-CLUB[0], n+5210000-CLUB[1]
        if low:
            box((x,y,5.125),(.46,.46,.49),"slab")
        else:
            box((x,y,4.945),(.69,.69,.127),"vent")
            m.beam((x,y,4.97),(x,y,5.29),.318,"slab",12)
            m.beam((x,y,5.29),(x,y,5.37),.457,"cap",12)
    return m


def teal(low):
    m = Mesh(low,HOUSE)
    box = m.box
    # Normal of the NW-SE ridge in UTM. Half run 6.05 m, pitch 1:3.
    local = Matrix.Rotation(atan2(.7766,.63),4,'Z')
    m.transform = local
    peak = 494.625-TEAL[2]
    half = 6.05
    depth = 13.9
    wall = 5.52
    end = 6.42
    h = peak-wall/3-.145
    box((0,0,.34),(2*wall,2*end,.68),"slab")
    box((0,0,(h+.68)/2),(2*wall,2*end,h-.68),"wall")
    # Roof infill, extruded toward -Y.
    m.loft([[(-wall,y,h),(wall,y,h),(0,y,peak-.145)] for y in (end,-end)],"wall")
    angle = atan(1/3)
    for s in (-1,1):
        m.transform = local @ Matrix.Translation((0,0,peak)) @ Matrix.Rotation(s*angle,4,'Y')
        length = hypot(half,half/3)
        box((s*length/2,0,-.084),(length,depth,.168),"metal")
        for k in (-1,1):
            box((s*length/2,k*depth/2,-.113),(length,.071,.225),"trim")
        box((s*length,0,-.123),(.064,depth,.243),"seam")
        if not low:
            for i in range(-15,16):
                box((s*length/2,i*.446,.012),(length,.031,.035),"seam")
    m.transform = local
    box((0,0,peak),(.236,depth+.101,.078),"seam")
    corners = [(-wall,-end),(-wall,end),(wall,end),(wall,-end)]
    for i,(a,b) in enumerate(zip(corners,corners[1:]+corners[:1])):
        side,w = frame(a,b)
        m.transform = local @ side
        for s in (-1,1):
            box((s*(w/2-.068),.034,h/2),(.168,.117,h),"trim")
        if i in (1,3):
            box((0,.063,h+.439),(1.059,.13,.694),"vent")
            box((0,.057,h-.086),(w,.141,.138),"trim")
            for x in (-3.74,0,3.74):
                window(m,x,2.96,1.644,1.049)
            continue
        if i == 0:
            for x in (-4.34,-1.56,1.56,4.34):
                window(m,x,3.049,1.941,1.135)
            continue
        # The lower, cart-lot side faces the 1st tee.
        for x in (-3.97,0,3.97):
            box((x,.056,1.698),(3.67,.15,3.396),"frame")
            box((x,.138,1.596),(3.31,.076,3.149),"door")
            for j in range(-1,2):
                box((x+j*.95,.191,2.603),(.84,.053,.396),"glass")
            if not low:
                for j in range(1,6):
                    box((x,.186,j*.53-.016),(3.318,.035,.033),"shade")
                box((x,.248,.865),(.362,.08,.049),"black")
                box((x,.272,3.794),(.396,.29,.17),"lamp")
                box((x,.274,3.915),(.454,.342,.094),"frame")
        for s in (-1,1):
            box((s*6.011,.173,h/2),(.12,.122,h),"seam")
    return m
