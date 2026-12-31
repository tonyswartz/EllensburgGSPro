"""Roof geometry from handoff and lidar. Fenestration and finishes are illustrative."""
from math import atan2, hypot, atan, pi
from mathutils import Matrix, Vector
from prop_mesh import Mesh, HOUSE
from prop_carts import cart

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


def entry(m, x, floor, width=2.74):
    """Shallow metal canopy on timber brackets and a pair of wall lights."""
    box = m.box
    box((x,.55,floor+2.34),(width,1.19,.14),"frame")
    box((x,.57,floor+2.44),(width+.08,1.22,.07),"metal")
    if m.low:
        return
    for s in (-1,1):
        u = x+s*(width/2-.17)
        box((u,.11,floor+1.19),(.122,.22,2.33),"wood")
        m.beam((u,.15,floor+1.94),(u,.82,floor+2.29),.087,"wood")
        v = x+s*.814
        box((v,.195,floor+1.77),(.139,.16,.312),"lamp")
        for z in (1.60,1.94):
            box((v,.195,floor+z),(.178,.19,.05),"black")
    box((x,1.15,floor+2.32),(width+.06,.08,.086),"trim")


def main_building(data, low):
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
            # A continuous fascia with projecting gutter and a contrasting drip edge.
            box((0,.17,roof-.277),(w,.19,.097),"wood")
            if not low:
                box((0,.269,roof-.174),(w,.125,.112),"frame")
                box((0,.32,roof-.111),(w,.054,.027),"sill")
                box((0,.055,ground+.481),(w,.121,.057),"sill")
                for s in (-1,1):
                    box((s*(w/2-.09),.064,ground+1.32),(.146,.155,2.65),"trim")
                if w>9:
                    x = w/2-.37
                    box((x,.146,(roof-.2)/2),(.086,.088,roof-.2),"frame")
                    m.beam((x,.238,roof-.18),(x,.146,roof-.40),.093,"frame")
                    for z in (ground+.56,ground+2.22):
                        box((x,.145,z),(.103,.109,.042),"sill")
            if wing:
                if i == 1:
                    for j in range(5):
                        window(m,(j-2)*2.38,ground+.77,1.7,1.33)
                if i == 3:
                    entry(m,-1.9,ground)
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
                    if door:
                        entry(m,x,ground+.05)
                    elif not low and i in (3,5) and j%3 == 0:
                        # Shaded cedar infill panels under selected windows.
                        for k in range(3):
                            box((x,.092,ground+.12+.142*k),
                                ((w-1.01)/count-.37,.071,.121),"wood")
                    if not low and j and i in (3,5):
                        u = x-(w-1.01)/count/2
                        box((u,.11,ground+1.29),(.105,.203,2.58),"frame")
                        box((u,.226,ground+1.29),(.067,.047,2.58),"wood")
            if i == 4:
                box((0,.05,ground+1.56),(w-.48,.109,1.94),"wood")
                if not low:
                    for k in range(-6,7):
                        box((k*.205,.124,ground+1.56),(.047,.051,1.946),"sill")
            if not low and (i==3 or i==5):
                for x in (-w*.31, w*.32):
                    # A low striped awning over paired windows.
                    if i==3 and x>0 or i==5 and x<0:
                        continue
                    box((x,.385,ground+2.38),(4.75,.79,.107),"frame")
                    box((x,.762,ground+2.291),(4.75,.07,.117),"frame")
                    for k in range(-8,9):
                        box((x+k*.275,.808,ground+2.297),(.089,.031,.106),"trim")
            # Concrete walk along the long course wall.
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


# Teal's local +X faces the white tee. +Y runs along the ridge toward the NW.
TEAL_FRAME = Matrix.Rotation(atan2(.7766,.63),4,'Z')
BAY_BACK, BAY_FRONT, BAY_END = 1.20, 5.52, 6.05  # end walls from lidar returns under the eaves
BAY = 3.95  # spacing of the three openings
POSTS = (-BAY_END+.24, -BAY/2, BAY/2, BAY_END-.24)
SLAB, UPPER = .085, 2.40
# Upstairs deck on the NW end, measured: top 490.33 m, tee end 5.20, hill end -3.70, outer edge 7.83 from the pivot.
DECK_TOP, DECK_TEE, DECK_HILL, DECK_OUT, RAIL = 490.33-TEAL[2], 5.20, -3.70, 7.83, .80
PARKED = ((3.91,-4.93,.024), (3.73,-3.18,-.061), (3.98,.48,.073), (3.80,4.04,-.04))


def parked_cart(m, pose, n):
    """Reuse the cart LOD1 mesh with the building palette to keep a single material."""
    x,y,angle = pose
    transform = TEAL_FRAME @ Matrix.Translation((x,y,SLAB)) @ Matrix.Rotation(pi/2+angle,4,'Z')
    body = ("frame","trim","sill","frame")[n]
    if m.low:
        # At a distance retain only the silhouette, cowl, bench and canopy.
        m.transform = transform
        m.box((0,0,.32),(1.12,2.16,.19),"black")
        m.box((0,-.76,.59),(1.12,.66,.42),body)
        m.box((0,.54,.58),(1.12,.86,.48),body)
        m.box((0,.63,1.03),(1.10,.12,.31),"sill")
        for side in (-1,1):
            for u in (-.79,.79):
                m.beam((side*.384,u,.226),(side*.576,u,.226),.452,"black",8)
            m.beam((side*.518,-.649,.78),(side*.518,-.502,1.76),.041,"black")
            m.beam((side*.518,.68,.71),(side*.518,.76,1.76),.041,"black")
        m.box((0,.063,1.795),(1.23,1.89,.09),"trim")
        return
    source = cart(n%2,True)
    offset = len(m.vertices)
    m.vertices.extend(transform @ v for v in source.vertices)
    m.faces.extend(tuple(offset+i for i in f) for f in source.faces)
    colors = dict(body=body, top="trim", seat="sill", steel="vent", black="black",
                  rubber="black", shadow="black", rim="slab", lamp="lamp", red="brick",
                  amber="wood", pipe="black", trim="metal", mat="vent", rust="brick", pad="wood")
    for u,v in zip(source.uv[::2],source.uv[1::2]):
        tile = source.palette[int(v*4)*4+int(u*4)]
        row,col = divmod(m.palette.index(colors[tile]),4)
        m.uv.extend(((col+(u*4)%1)/4, (row+(v*4)%1)/4))


def cart_bays(m):
    m.transform = TEAL_FRAME
    box = m.box
    back,front,end = BAY_BACK,BAY_FRONT,BAY_END
    # Retaining wall and side walls terminate behind the open faces.
    box(((back-front)/2,0,UPPER/2),(front+back,end*2,UPPER),"slab")
    box((back+.035,0,1.14),(.09,2*end-.08,2.28),"black")
    box(((front+back)/2,0,SLAB/2),(front-back,2*end,SLAB),"slab")
    box(((front+back)/2,0,UPPER-.09),(front-back,2*end,.18),"shade")
    for s in (-1,1):
        box(((front+back)/2,s*(end-.099),1.14),(front-back,.198,2.28),"brick")
    box((front,0,2.242),(.369,2*end,.237),"frame")
    for y in POSTS:
        box((front-.118,y,1.13),(.259,.253,2.216),"wood")
        box((front-.107,y,.33),(.41,.423,.66),"brick")
        box((front-.107,y,.672),(.457,.472,.071),"sill")
        if not m.low:
            box((front-.09,y,2.059),(.348,.399,.149),"wood")
            box((front+.055,y,1.58),(.103,.134,.276),"lamp")
            box((front+.055,y,1.747),(.156,.185,.068),"black")
            for s in (-1,1):
                if abs(y+s*.67)<end:
                    m.beam((front-.121,y,1.72),(front-.121,y+s*.67,2.16),.119,"wood")
    if not m.low:
        for y in (-BAY,0,BAY):
            box((3.31,y,2.19),(1.22,.177,.069),"trim")
            box((back+.12,y,1.43),(.09,1.04,.56),"vent")
    for n,pose in enumerate(PARKED):
        parked_cart(m,pose,n)


def deck(m):
    """Measured platform and rail height. Posts, boards, pickets and steps are illustrative."""
    m.transform = TEAL_FRAME
    box, top = m.box, DECK_TOP
    mid, wide = (DECK_TEE+DECK_HILL)/2, DECK_TEE-DECK_HILL
    y0 = BAY_END+.10
    # Boards run along the wall. The low model has one slab of the same outline.
    if m.low:
        box((mid,(y0+DECK_OUT)/2,top-.02),(wide,DECK_OUT-y0,.04),"wood")
    else:
        n = 11
        pitch = (DECK_OUT-y0)/n
        for i in range(n):
            box((mid,y0+(i+.5)*pitch,top-.019),(wide,pitch-.012,.038),"wood")
        for i in range(12):
            box((DECK_HILL+.06+i*(wide-.12)/11,(y0+DECK_OUT)/2,top-.14),(.05,DECK_OUT-y0-.10,.20),"frame")
    box((mid,DECK_OUT-.03,top-.165),(wide,.06,.25),"trim")
    for x in (DECK_HILL+.03,DECK_TEE-.03):
        box((x,(y0+DECK_OUT)/2,top-.165),(.06,DECK_OUT-y0,.25),"trim")
    # Carrying posts reach below the measured bank, which is 490.0 to 488.3 m along the outer edge.
    for x in (DECK_HILL+.12,-.72,2.24,DECK_TEE-.12):
        box((x,DECK_OUT-.14,(top-.29+.25)/2),(.14,.14,top-.29-.25),"wood")
        if not m.low and x > 0:
            for s in (-1,1):
                if DECK_HILL < x+s*.6 < DECK_TEE:
                    m.beam((x,DECK_OUT-.14,top-.95),(x+s*.6,DECK_OUT-.14,top-.32),.085,"wood")
    # Rail on the outer and tee sides. The hill end stays open for two steps from the patio grade.
    outer, end = DECK_OUT-.06, DECK_TEE-.06
    for x in [DECK_HILL+.06+i*(wide-.12)/6 for i in range(7)]:
        box((x,outer,top+RAIL/2),(.09,.09,RAIL),"trim")
    for z,h in ((RAIL-.02,.045),(.11,.05)):
        d = .14 if z > .5 else .05
        box((mid,outer,top+z),(wide,d,h),"trim")
        box((end,(y0+outer)/2,top+z),(d,outer-y0,h),"trim")
    box((end,y0+.05,top+RAIL/2),(.09,.09,RAIL),"trim")
    if m.low:
        for i in range(1,18):
            box((DECK_HILL+i*wide/18,outer,top+.44),(.045,.03,.62),"trim")
    else:
        for i in range(1,72):
            box((DECK_HILL+.06+i*(wide-.12)/72,outer,top+.44),(.026,.026,.62),"trim")
        for i in range(1,13):
            box((end,y0+.05+i*(outer-y0-.05)/13,top+.44),(.026,.026,.62),"trim")
    for i in range(2):
        box((DECK_HILL-.15-.30*i,(y0+DECK_OUT)/2,(top-.13*(i+1)+1.95)/2),(.30,1.1,top-.13*(i+1)-1.95),"slab")


def teal(low):
    m = Mesh(low,HOUSE)
    box = m.box
    # Normal of the NW-SE ridge in UTM. Half run 6.05 m, pitch 1:3.
    local = TEAL_FRAME
    m.transform = local
    peak = 494.625-TEAL[2]
    half = 6.05
    depth = 13.9
    wall, end = BAY_FRONT, BAY_END
    h = peak-wall/3-.145
    cart_bays(m)
    deck(m)
    m.transform = local
    box((0,0,(h+UPPER)/2),(2*wall,2*end,h-UPPER),"wall")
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
        box((0,.092,UPPER),(w+.05,.21,.138),"wood")
        box((0,.081,h-.093),(w+.07,.188,.161),"frame")
        for s in (-1,1):
            box((s*(w/2-.087),.061,(h+UPPER)/2),(.148,.129,h-UPPER),"trim")
        if i in (1,3):
            box((0,.063,h+.439),(1.059,.13,.694),"vent")
            for x in (-3.54,0,3.54):
                if i == 3 or x:
                    window(m,x,3.011,2.22,1.311)
            if i == 1:
                # Pair of glazed doors from the main upstairs room onto the deck.
                for s in (-1,1):
                    window(m,s*.50,DECK_TOP+.03,.92,2.04,True)
            if not low:
                for s in (-1,1):
                    m.beam((0,.133,h+1.642),(s*3.35,.133,h),.116,"wood")
                box((0,.138,h+.803),(.117,.15,1.60),"wood")
            continue
        if i == 0:
            # Southwest patio at about 490.1 m. Shallow landing and glazed entry.
            box((0,.705,UPPER-.169),(3.53,1.49,.329),"slab")
            window(m,0,UPPER+.018,1.183,2.078,True)
            entry(m,0,UPPER-.073)
            for x in (-4.96,-2.68,2.68,4.96):
                window(m,x,3.05,1.826,1.29)
            continue
        # Three wide banks of windows above the open cart bays.
        box((0,.174,2.495),(w+.144,.44,.078),"trim")
        for x in (-BAY,0,BAY):
            for s in (-1,1):
                window(m,x+s*.925,2.914,1.705,1.466)
            box((x,.096,2.688),(3.638,.15,.24),"wood")
            if not low:
                for k in range(-5,6):
                    box((x+k*.306,.185,2.688),(.038,.054,.241),"sill")
        for y in POSTS:
            box((y,.14,3.626),(.145,.255,2.212),"frame")
            if not low:
                m.beam((y,.156,4.231),(y,.52,4.604),.097,"wood")
        for s in (-1,1):
            box((s*(BAY_END-.105),.192,h/2),(.103,.104,h),"seam")
    return m
