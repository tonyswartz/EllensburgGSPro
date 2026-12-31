"""Small static mesh builder. Metres in Blender, one UV atlas and one draw per LOD."""
from math import cos, sin, tau, pi
import struct
import zlib

import bpy
import numpy as np
from mathutils import Vector, Matrix

# Sixteen 256 px swatches per file. Worn paint varies with the cart.
CART = dict(body="286150", top="dbd1af", seat="c6ae89", steel="968572",
            black="26292a", rubber="303033", shadow="141819", rim="cdc7ae",
            lamp="e9daba", red="a13623", amber="de852d", pipe="474844",
            trim="dbb36b", mat="383838", rust="813c23", pad="71624f")
HOUSE = dict(wall="d4cbb3", metal="4caeaa", cap="deded2", trim="f1e8d3",
             black="222f31", glass="3c5353", shade="354842", frame="345e52",
             wood="865739", slab="98928a", door="59665b", seam="3e8d8b",
             lamp="edd5a1", vent="656c67", brick="9c8069", sill="c4b59c")


def atlas(path, variant, colors=None):
    palette = (CART if variant < 3 else HOUSE).copy()
    if variant == 1:
        palette.update(body="98433a", seat="c8bca3", top="d7cdb5", trim="eadabd")
    if variant == 2:
        palette.update(body="91afae", seat="8a7454", top="bdaf90", rim="988469")
    if colors is not None:
        palette = colors
    rng = np.random.default_rng(815 + variant)
    y, x = np.mgrid[0:256, 0:256] / 256

    def noise(w, h):
        a = rng.standard_normal((h+1, w+1))
        u, v = x*w, y*h
        i, j = u.astype(int), v.astype(int)
        f, g = (u-i)[..., None], (v-j)[..., None]
        b = a[..., None]
        return ((b[j,i]*(1-f) + b[j,i+1]*f)*(1-g)
                + (b[j+1,i]*(1-f) + b[j+1,i+1]*f)*g)[..., 0]

    out = np.zeros((1024, 1024, 3), dtype=np.uint8)
    for index, (name, code) in enumerate(palette.items()):
        cloud = noise(6, 6)*.55 + noise(21, 21)*.4 + noise(55, 55)*.25
        grain = noise(256, 256)
        light = 1 + cloud*.054 + grain*.034
        rgb = np.array(list(bytes.fromhex(code)), float)
        if name in ('body', 'rim', 'steel', 'pipe', 'top', 'seat'):
            # Eroded paint, salt speckles and pits, concentrated on lower edges.
            rim = np.maximum(0, (np.maximum(abs(x-.5), abs(y-.5))-.42)*11)
            field = cloud + noise(38, 8)*.21 + grain*.24 + rim*.9
            threshold = (.89, .74, .60)[variant]
            if name in ('top', 'seat'):
                light -= np.clip(field-.7, 0, 1)*.29
                light -= .15*np.exp(-((y-.08)/.08)**2)
            else:
                if name == 'body':
                    field += np.maximum(.28-y, 0)*1.8
                    light *= (.83 + .22*y)
                mask = np.clip((field-threshold)*7, 0, 1)[..., None]
                oxide = [165, 84, 40] - np.clip(field[..., None]-threshold, 0, 1)*[96,54,27]
                rgb = rgb*(1-mask) + oxide*mask
                light += ((field > threshold-.08) & (field < threshold))*.2
        elif name == "glass":
            tree = .39 + .06*noise(8,1) + .02*noise(31,1)
            rgb = np.where((y>tree)[...,None], [98,133,143], [46,69,58])
            light *= .65+.36*y + .09*np.sin(x*17+y*3)
            light *= 1-.3*np.exp(-((y-.96)/.08)**2)
        elif name == "wall":
            light += noise(128, 3)*.035
            light *= .77+.22*np.sqrt(y) - .15*np.exp(-((y-.98)/.08)**2)
            light -= ((x*18 % 1)<.09)*.14
        elif name in ('mat', 'vent', 'door'):
            light -= ((y*16 % 1)<.12)*.19
        elif name == 'brick':
            light -= (((y*7 % 1)<.06) | ((x*8 + .5*np.floor(y*7)) % 1 < .04))*.25
        elif name == 'wood':
            light += noise(6, 120)*.09
        elif name == 'cap':
            light = 1.05 + grain*.014 + cloud*.018
        elif name == 'metal':
            light = 1 + grain*.023 + cloud*.031
        elif name == 'slab':
            light += grain*.04 + noise(30, 9)*.045
        tile = np.clip(light[..., None]*rgb, 0, 255).astype(np.uint8)
        # Dilate the margin under the UV inset for mipmaps.
        tile = np.pad(tile[9:-9, 9:-9], ((9,9),(9,9),(0,0)), mode="edge")
        row, col = divmod(index, 4)
        out[row*256:row*256+256, col*256:col*256+256] = tile
    def chunk(tag, data):
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag+data))
    raw = b''.join(b'\0'+row.tobytes() for row in out[::-1])
    path.write_bytes(b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack(">2I5B",1024,1024,8,2,0,0,0))
                     + chunk(b'IDAT',zlib.compress(raw,6)) + chunk(b'IEND',b''))


class Mesh:
    def __init__(self, low, palette):
        self.low, self.palette = low, list(palette)
        self.vertices, self.faces, self.uv = [], [], []
        self.transform = Matrix.Identity(4)

    def add(self, points, faces, color):
        base = len(self.vertices)
        points = [Vector(p) for p in points]
        self.vertices.extend(self.transform @ p for p in points)
        lo = [min(p[i] for p in points) for i in range(3)]
        span = [max(p[i] for p in points)-lo[i] for i in range(3)]
        row, col = divmod(self.palette.index(color), 4)
        # Vary the reflected tree line at adjacent panes.
        seed = sin(sum(self.vertices[base])*5.7)
        for face in faces:
            self.faces.append(tuple(base+i for i in face))
            a,b,c = (points[i] for i in face[:3])
            normal = (b-a).cross(c-a)
            omit = max(range(3), key=lambda i: abs(normal[i]))
            axes = [i for i in range(3) if i != omit]
            for j in face:
                u,v = [(points[j][i]-lo[i])/max(1e-6,span[i]) for i in axes]
                if color == "glass":
                    u = (.5 + .37*seed + (u-.5)*.25)
                    v = .48 + .08*seed + (v-.5)*.76
                self.uv.extend(((col+.05+.90*u)/4, (row+.05+.90*v)/4))

    def loft(self, rings, color, caps=True):
        n = len(rings[0])
        faces = [tuple(reversed(range(n))), tuple(range((len(rings)-1)*n,len(rings)*n))] if caps else []
        for k in range(0,(len(rings)-1)*n,n):
            for i in range(n):
                j = (i+1)%n
                faces.append((k+i,k+j,k+j+n,k+i+n))
        self.add([p for ring in rings for p in ring], faces, color)

    def box(self, xyz, size, color, radius=0):
        x,y,z = xyz
        w,d,h = size
        if radius and not self.low:
            r = min(radius,w*.45,d*.45,h*.45)
            self.shell([(z-h/2, x,y,w-r,d-r), (z-h/2+r*.6,x,y,w,d),
                        (z+h/2-r*.6,x,y,w,d), (z+h/2,x,y,w-r,d-r)], color,r,2)
        else:
            self.loft([[(x+i*w/2,y+j*d/2,z+k*h/2) for i,j in ((-1,-1),(1,-1),(1,1),(-1,1))]
                       for k in (-1,1)],color)

    def shell(self, sections, color, r, segments=3):
        rings = []
        count = 1 if self.low else segments
        for z,x,y,w,d in sections:
            s = min(r,w*.48,d*.48)
            ring = []
            for i,(a,b) in enumerate(((1,1),(-1,1),(-1,-1),(1,-1))):
                for j in range(count+1):
                    t = (i+j/count)*pi/2
                    ring.append((x+a*(w/2-s)+s*cos(t),y+b*(d/2-s)+s*sin(t),z))
            rings.append(ring)
        self.loft(rings,color)

    def beam(self, start, end, width, color, sides=0):
        a,b = Vector(start),Vector(end)
        direction = (b-a).normalized()
        u = direction.orthogonal().normalized() if sides else direction.to_track_quat('Z','Y') @ Vector((1,0,0))
        v = direction.cross(u)
        profile = [(cos(tau*i/sides),sin(tau*i/sides)) for i in range(sides)] if sides else [(-1,-1),(1,-1),(1,1),(-1,1)]
        self.loft([[p+(u*i+v*j)*width*.5 for i,j in profile] for p in (a,b)],color)

    def object(self, name, texture):
        data = bpy.data.meshes.new(name)
        data.from_pydata(self.vertices, [], self.faces)
        data.uv_layers.new(name="UVMap").data.foreach_set("uv", self.uv)
        assert not data.validate(), name
        data.update()
        obj = bpy.data.objects.new(name, data)
        bpy.context.collection.objects.link(obj)
        mat = bpy.data.materials.new(texture.stem)
        mat.use_nodes = True
        nodes = mat.node_tree.nodes
        image = nodes.new("ShaderNodeTexImage")
        image.image = bpy.data.images.load(str(texture),check_existing=True)
        shader = nodes.get("Principled BSDF")
        shader.inputs["Roughness"].default_value = .76
        mat.node_tree.links.new(image.outputs["Color"],shader.inputs["Base Color"])
        data.materials.append(mat)
        return obj
