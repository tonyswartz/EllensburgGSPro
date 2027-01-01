"""Build the houses, power line, bridges and fence as FBX files for Unity, already in position.

  /Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup --python-exit-code 1 --python tools/models.py -- [--zero 457.663157545]

Reads handoff/model_data.json (tools/model_data.py), handoff/surroundings.json and shapes/. Writes models/surroundings/.
In Unity 0,0,0 is the south-west corner of the 1,400 m square, +X is east, +Z is north, and --zero is the NAVD88 height of Y = 0 (the default is the build track's fitted scene, issue 2, 2026-12-31).
Measured: positions, footprints, roof shapes and heights, poles and wires, bridge decks and their low side rails.
Guessed: wall colours and boards, windows, doors, porches, garages, crossarms on the other poles, fence height, and everything named *_height_guessed.
"""
import argparse
import glob
import json
import math
import os
import sys
from unittest.mock import patch

import bpy
import numpy as np
from io_scene_fbx import export_fbx_bin
from mathutils import Vector

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
OUT = os.path.join(ROOT, "models", "surroundings")
WEST, SOUTH = 679878.31, 5209551.51
UP = Vector((0, 0, 1))

ROOFS = {"white": (214, 216, 214), "pale_grey": (172, 178, 178), "sage": (150, 160, 134), "tan": (152, 141, 122), "brown": (122, 110, 97),
         "charcoal": (88, 95, 98), "teal": (92, 138, 128), "blue_grey": (128, 152, 164), "rust": (158, 112, 84)}
METAL = {"white", "pale_grey", "teal", "blue_grey", "rust"}
WALLS = {"white": (222, 221, 214), "cream": (212, 203, 180), "tan": (182, 166, 141), "grey": (156, 162, 164), "sage": (146, 154, 136), "brown": (124, 98, 78),
         "slate_blue": (118, 134, 147), "barn_red": (128, 62, 52)}
BATTENS = {"white": (218, 217, 210), "tan": (172, 154, 128), "grey": (138, 143, 144), "red": (124, 56, 47)}
SHEETS = {"white": (212, 214, 212), "tan": (190, 178, 154), "red": (126, 52, 46), "brown": (96, 82, 72)}


def picture(name, colour, kind):
    """A small tiling picture made here from numbers, so nothing is borrowed. Colour is baked in."""
    size = 512 if kind in ("shingle", "siding", "batten", "metal", "sheet", "garage") else 256
    r = np.random.default_rng(sum(map(ord, name)))
    y, x = np.mgrid[0:size, 0:size] / size
    n = r.normal(0, 1, (size, size))
    f = np.fft.fftfreq(size) * size
    blur = lambda w, sx, sy: (lambda q: (q - q.mean()) / q.std())(np.fft.ifft2(np.fft.fft2(w) * np.exp(-(f / sx) ** 2 - (f[:, None] / sy) ** 2)).real)
    soft, cloud = blur(n, 60, 60), blur(r.normal(0, 1, (size, size)), 3, 3)
    v = 1 + .015 * soft + .012 * cloud
    tint = np.zeros((size, size))
    if kind in ("metal", "sheet"):  # raised ribs, 2 m tile
        ribs = 5 if kind == "metal" else 8
        p = (x * ribs) % 1
        v += np.where(p < .05, .09, 0) - np.where((p > .05) & (p < .11), .15, 0) + np.where(abs(p - .55) < .02, .03, 0)
        v += .025 * blur(r.normal(0, 1, (size, size)), 40, 2)  # streaks down the sheet
    elif kind == "shingle":  # 14 cm courses, 2 m tile
        row = np.floor(y * 14).astype(int)
        p = (y * 14) % 1
        k = x * 8 + r.random(14)[row]
        tab = np.floor(k).astype(int) % 8
        v += r.normal(0, .07, (14, 8))[row, tab] - np.where(p < .12, .26, 0) + .05 * (p - .5) + .02 * n
        v -= np.where(((k % 1) < .04) & (p > .1), .16, 0)
        tint = r.normal(0, .02, (14, 8))[row, tab]
    elif kind == "siding":  # 18 cm boards lapped, 2 m tile
        row = np.floor(y * 11).astype(int)
        p = (y * 11) % 1
        v += r.normal(0, .012, 11)[row] + .06 * (.5 - p) - np.where(p > .93, .30, 0) - np.where((p > .86) & (p <= .93), .08, 0)
        v += .012 * blur(r.normal(0, 1, (size, size)), 4, 120)
        joint = abs(x - r.random(11)[row]) < .002
        v -= np.where(joint, .15, 0)
    elif kind == "batten":  # upright boards with strips over the joints, 2 m tile
        p = (x * 6) % 1
        v += r.normal(0, .02, 6)[np.floor(x * 6).astype(int)] + np.where(p < .16, .05, 0) - np.where((p > .16) & (p < .21), .26, 0)
        v += .02 * blur(r.normal(0, 1, (size, size)), 120, 4)
    elif kind == "wood":  # grain along x
        v += .06 * blur(r.normal(0, 1, (size, size)), 4, 150) + r.normal(0, .04, 4)[np.floor(y * 4).astype(int)] - np.where((y * 4) % 1 < .025, .28, 0)
    elif kind == "brick":  # 1 m tile
        row = np.floor(y * 13).astype(int)
        p = (y * 13) % 1
        k = x * 4 + (row % 2) * .5
        v += r.normal(0, .10, (13, 4))[row, np.floor(k).astype(int) % 4] + .03 * n
        gap = (p < .13) | ((k % 1) < .045)
        v = np.where(gap, 1.25 + .03 * n, v)
        tint = np.where(gap, -.12, 0)
    elif kind == "concrete":
        v += .02 * soft + .01 * n
    elif kind == "glass":  # one whole pane: sky at the top, a dark room, pale curtains at the sides
        v = .55 + 1.5 * np.clip(y - .35, 0, 1) ** 1.5 + .05 * cloud
        fold = .12 * np.sin(x * 150)
        v = np.where((x < .17) | (x > .83), 1.75 + fold + .5 * (y - .5), v)
    elif kind == "panel_door":  # one whole door, six panels
        edge = np.zeros((size, size))
        for px in ((.12, .46), (.54, .88)):
            for pz in ((.06, .32), (.38, .72), (.78, .93)):
                inside = (x > px[0]) & (x < px[1]) & (y > pz[0]) & (y < pz[1])
                core = (x > px[0] + .04) & (x < px[1] - .04) & (y > pz[0] + .02) & (y < pz[1] - .02)
                edge += np.where(inside & ~core, np.where((y - pz[0] < .02) | (x - px[0] < .04), .14, -.22), 0)
        v += edge
        v = np.where(np.hypot((x - .92) * .45, y - .47) < .018, 1.6, v)
    elif kind == "garage":  # one whole door, four rows of panels with a row of windows
        px, pz = (x * 8) % 1, (y * 4) % 1
        inside = (px > .08) & (px < .92) & (pz > .14) & (pz < .86)
        core = (px > .12) & (px < .88) & (pz > .2) & (pz < .8)
        v += np.where(inside & ~core, np.where((pz < .2) | (px < .12), .05, -.14), 0) - np.where(pz < .03, .35, 0)
        v = np.where(core & (y > .75), .28 + .25 * (y - .75) * 4, v)
    elif kind == "vent":
        p = (y * 8) % 1
        v += np.where(p < .35, -.45, .12 * (p - .6))
        v = np.where((x < .1) | (x > .9) | (y < .08) | (y > .92), 1.05, v)
    a = np.ones((size, size, 4), np.float32)
    a[..., :3] = np.array(colour) / 255 * v[..., None]
    a[..., 0] += tint
    a[..., 2] -= tint
    a = a.clip(0, 1)
    img = bpy.data.images.new(name, size, size)
    img.pixels.foreach_set(a.ravel())
    img.filepath_raw, img.file_format = os.path.join(OUT, name + ".png"), "PNG"
    img.save()
    return img


def material(name, colour, kind=None, rough=.85):
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Roughness"].default_value = rough
    if "Specular IOR Level" in b.inputs:
        b.inputs["Specular IOR Level"].default_value = .25
    lin = [((c / 255 + .055) / 1.055) ** 2.4 for c in colour]
    b.inputs["Base Color"].default_value = (*lin, 1)
    m.diffuse_color = (*lin, 1)
    if kind:
        t = m.node_tree.nodes.new("ShaderNodeTexImage")
        t.image = picture(name, colour, kind)
        m.node_tree.links.new(t.outputs[0], b.inputs["Base Color"])
    return m


class Shape:
    """Collects flat faces in the square's own metres, then becomes one object whose origin is at `at`."""

    def __init__(self, name, at):
        self.name, self.at, self.v, self.f, self.uv, self.mats, self.slot = name, Vector(at), [], [], [], [], []

    def face(self, pts, mat, tile=2.0, along=None, uv=None):
        pts = [Vector(p) for p in pts]
        n = sum((pts[i].cross(pts[(i + 1) % len(pts)]) for i in range(len(pts))), Vector())
        if n.length < 1e-6:
            return
        n.normalize()
        u = Vector(along) if along is not None else (UP.cross(n) if abs(n.z) < .999 else Vector((1, 0, 0)))
        u = (u - n * u.dot(n)).normalized()
        w = n.cross(u)
        if mat not in self.mats:
            self.mats.append(mat)
        k = len(self.v)
        self.v += [p - self.at for p in pts]
        self.f.append(range(k, k + len(pts)))
        self.uv += uv or [(p.dot(u) / tile, p.dot(w) / tile) for p in pts]
        self.slot.append(self.mats.index(mat))

    def box(self, c, x, y, z, mat, tile=2.0):
        """Box around centre c with half-size vectors x, y, z (right-handed)."""
        c, x, y, z = map(Vector, (c, x, y, z))
        for a, b, d in ((x, y, z), (y, z, x), (z, x, y)):
            for s in (1, -1):
                q = [c + d * s + a * i + b * j * s for i, j in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
                self.face(q, mat, tile, along=max((x, y, z), key=lambda t: t.length))

    def bar(self, a, b, wide, high, mat):
        a, b = Vector(a), Vector(b)
        d = (b - a) / 2
        side = (UP.cross(d) if abs(d.normalized().z) < .99 else Vector((0, 1, 0)).cross(d)).normalized()
        up = d.cross(side).normalized()
        self.box((a + b) / 2, d, side * wide / 2, up * high / 2, mat)

    def tube(self, pts, radii, sides, mat, cap=True):
        pts = [Vector(p) for p in pts]
        rings = []
        for i, p in enumerate(pts):
            d = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized()
            s = (UP.cross(d) if abs(d.z) < .99 else Vector((0, 1, 0)).cross(d)).normalized()
            t = d.cross(s)
            rings.append([p + (s * math.cos(a) + t * math.sin(a)) * radii[i] for a in (2 * math.pi * k / sides for k in range(sides))])
        for a, b in zip(rings, rings[1:]):
            for k in range(sides):
                self.face([a[k], a[(k + 1) % sides], b[(k + 1) % sides], b[k]], mat, 1.0, along=pts[-1] - pts[0])
        if cap:
            self.face(rings[-1], mat)

    def build(self, smooth=False):
        m = bpy.data.meshes.new(self.name)
        # Stored turned half way round, -X east and -Y north, as in tools/terrain.py. See the export below.
        m.from_pydata([(-p.x, -p.y, p.z) for p in self.v], [], [list(f) for f in self.f])
        for t in self.mats:
            m.materials.append(t)
        m.polygons.foreach_set("material_index", self.slot)
        uv = m.uv_layers.new(name="UVMap")
        uv.data.foreach_set("uv", np.array(self.uv, np.float32).ravel())
        if smooth:
            m.polygons.foreach_set("use_smooth", [True] * len(m.polygons))
        m.update()
        o = bpy.data.objects.new(self.name, m)
        o.location = (-self.at.x, -self.at.y, self.at.z)
        bpy.context.scene.collection.objects.link(o)
        return o


def local(e, n, z=None, zero=0.0):
    return Vector((e - WEST, n - SOUTH, 0 if z is None else z - zero))


def nearest(rgb, table, dim=1.0):
    c = np.array(rgb) * dim
    d = c - c.mean()
    return min(table, key=lambda k: abs(np.array(table[k]).mean() - c.mean()) + 2.2 * abs(np.array(table[k]) - np.mean(table[k]) - d).sum())


class Wall:
    """One wall seen from outside: x runs along it from its middle, z up from the floor, d out from the face."""

    def __init__(self, s, mid, across, floor):
        self.s, self.o, self.a, self.n = s, Vector((mid.x, mid.y, floor)), across, across.cross(UP)

    def at(self, x, z, d=0.0):
        return self.o + self.a * x + UP * z + self.n * d

    def pane(self, x0, x1, z0, z1, d, mat):
        self.s.face([self.at(x0, z0, d), self.at(x1, z0, d), self.at(x1, z1, d), self.at(x0, z1, d)], mat, uv=[(0, 0), (1, 0), (1, 1), (0, 1)])

    def plate(self, x0, x1, z0, z1, d, mat, tile=2.0):
        """A thin board on the wall: its front and four edges, no back."""
        q = [(x0, z0), (x1, z0), (x1, z1), (x0, z1)]
        self.s.face([self.at(*p, d) for p in q], mat, tile, along=self.a)
        for (ax, az), (bx, bz) in zip(q, q[1:] + q[:1]):
            self.s.face([self.at(ax, az), self.at(bx, bz), self.at(bx, bz, d), self.at(ax, az, d)], mat, tile)

    def strip(self, a, b, wide, d, mat):
        """A straight board between two (x, z) points, for braces and gable trim."""
        a, b = Vector(a), Vector(b)
        n = (b - a).normalized()
        n = Vector((-n.y, n.x)) * wide / 2
        self.s.face([self.at(*(a - n), d), self.at(*(b - n), d), self.at(*(b + n), d), self.at(*(a + n), d)], mat)

    def window(self, x, w, z0, z1, m, near, shutter=None):
        t = .09
        self.pane(x - w / 2, x + w / 2, z0, z1, .015, m["glass"])
        if not near:
            for q in ((x - w / 2 - t, x + w / 2 + t, z1, z1 + t), (x - w / 2 - t, x + w / 2 + t, z0 - t, z0), (x - w / 2 - t, x - w / 2, z0, z1), (x + w / 2, x + w / 2 + t, z0, z1)):
                self.pane(*q, .03, m["trim"])
            return
        for q in ((x - w / 2 - t, x + w / 2 + t, z1, z1 + t * 1.3), (x - w / 2 - t, x - w / 2, z0, z1), (x + w / 2, x + w / 2 + t, z0, z1)):
            self.plate(*q, .045, m["trim"])
        self.plate(x - w / 2 - t * 1.5, x + w / 2 + t * 1.5, z0 - .07, z0, .09, m["trim"])
        if w > 1.6:
            for k in (-1, 1):
                self.plate(x + k * w / 4 - .025, x + k * w / 4 + .025, z0, z1, .035, m["trim"])
        else:
            self.plate(x - w / 2, x + w / 2, (z0 + z1) / 2 - .025, (z0 + z1) / 2 + .025, .035, m["trim"])
        if shutter:
            for k in (-1, 1):
                c = x + k * (w / 2 + t + .19)
                self.plate(c - .17, c + .17, z0 - .03, z1 + .04, .04, m[shutter], .5)

    def door(self, x, m, leaf, w=.95, h=2.05):
        self.pane(x - w / 2, x + w / 2, 0, h, .02, m[leaf])
        for q in ((x - w / 2 - .1, x - w / 2, 0, h), (x + w / 2, x + w / 2 + .1, 0, h), (x - w / 2 - .1, x + w / 2 + .1, h, h + .12)):
            self.plate(*q, .05, m["trim"])

    def garage(self, x, w, h, m, z=0.0):
        self.pane(x - w / 2, x + w / 2, z, h, .02, m["garage"])
        for q in ((x - w / 2 - .12, x - w / 2, z, h), (x + w / 2, x + w / 2 + .12, z, h), (x - w / 2 - .12, x + w / 2 + .12, h, h + .14)):
            self.plate(*q, .05, m["trim"])

    def barn_door(self, x, w, h, m, colour, z=0.0):
        """Two sliding leaves with cross braces under a rail."""
        self.plate(x - w / 2 - .3, x + w / 2 + .3, h, h + .16, .14, m["trim"])
        for k in (-1, 1):
            a, b = sorted((x + k * .02, x + k * w / 2))
            self.plate(a, b, z, h, .07, m[colour], 1.2)
            for q in ((a, b, z, z + .14), (a, b, h - .14, h), (a, a + .12, z, h), (b - .12, b, z, h)):
                self.pane(*q, .085, m["trim"])
            self.strip((a + .1, z + .14), (b - .1, h - .14), .12, .082, m["trim"])
            self.strip((b - .1, z + .14), (a + .1, h - .14), .12, .082, m["trim"])


def porch(s, wall, x, w, deep, ground, z, m, roof):
    """A step and a small roof on posts over the front door."""
    c = lambda a, d, h: wall.at(a, h, d)
    s.box(c(x, deep / 2, (ground - .3) / 2), wall.a * w / 2, wall.n * -deep / 2, UP * (.3 - ground) / 2, m["concrete"])
    drop = .28 * deep / 1.6
    top = [c(x - w / 2 - .2, deep + .2, z - drop), c(x + w / 2 + .2, deep + .2, z - drop), c(x + w / 2 + .2, 0, z), c(x - w / 2 - .2, 0, z)]
    s.face(top, roof)
    s.face([p - UP * .16 for p in top][::-1], m["trim"])
    for a, b in zip(top, top[1:]):
        s.face([a - UP * .16, b - UP * .16, b, a], m["trim"])
    s.face([top[3] - UP * .16, top[0] - UP * .16, top[0], top[3]], m["trim"])
    for k in ((-1, 1) if w < 4 else (-1, -.33, .33, 1)):
        p = c(x + k * (w / 2 - .08), deep - .08, 0)
        s.box(p + UP * (z - drop - .1) / 2, wall.a * .06, wall.n * -.06, UP * (z - drop - .1) / 2, m["trim"])


HOUSE_WALLS = ["white", "cream", "slate_blue", "tan", "sage", "grey", "brown", "white", "barn_red", "cream", "grey"]
SHUTTERS = [None, "shutter_dark", None, "shutter_green", None]
DOORS = ["door_red", "door_wood", "door_green", "door_white"]


def building(b, zero, mats, near):
    area = lambda q: (q["rect"][2] - q["rect"][0]) * (q["rect"][3] - q["rect"][1])
    big, ident = max(map(area, b["parts"])), b["id"]
    mid = local(*b["mid"], np.mean(b["ground"]), zero)
    s = Shape(f"building_{ident:02d}", mid)
    colour = nearest(b["roof_rgb"], ROOFS, .82)
    ridge_of = lambda q: q["z"] if q["kind"] == "flat" else q["eave"] + q["pitch"] * (min(q["rect"][2] - q["rect"][0], q["rect"][3] - q["rect"][1]) / 2 if q["kind"] == "hip" else (q["rect"][3] - q["rect"][1] if q["kind"] == "gable_x" else q["rect"][2] - q["rect"][0]) / 2)
    tall = max(ridge_of(q) for q in b["parts"]) - np.mean(b["ground"]) > 5.5
    barn = ident in (2, 4, 17, 42)
    row = ident in (6, 8, 9)  # the long low sheds at the club, given a row of doors
    shed = barn or row or (big < 75 and not tall) or ident in (37, 52, 62, 64, 74)
    roof_m = mats["roof_" + colour]
    if barn:
        wall = "metal_" + ("red" if ident == 2 else "white" if ident == 42 else "tan")
    elif shed:
        wall = "batten_" + ("white" if row or colour in ("white", "pale_grey") else ["tan", "red", "grey"][ident % 3])
    else:
        wall = "wall_" + HOUSE_WALLS[(ident * 7 + ident // 5) % len(HOUSE_WALLS)]
    accent = "batten_" + {"wall_white": "grey", "wall_cream": "tan", "wall_tan": "white", "wall_barn_red": "white"}.get(wall, "white")
    fancy = not shed and ident % 3 != 1
    shutter = None if shed or tall else SHUTTERS[ident % len(SHUTTERS)]
    leaf = "door_wood" if shed else DOORS[(ident * 3 + ident // 4) % len(DOORS)]
    over = .15 if shed else .45
    parts = sorted(b["parts"], key=lambda q: -area(q))
    low, high = (g - zero for g in b["ground"])
    base = low - .5
    has_garage = False
    stacks = sorted((dict(c, part=i) for i, q in enumerate(parts) for c in q["chimneys"] if c["above_roof"] >= .6 and q["misfit_m"][1] < .5), key=lambda c: -c["above_roof"])[:2]
    # The front door goes on the long side that faces the highway. Which side it is really on is not known.
    toward = Vector((-.626, -.78, 0)) if (mid - local(680222.5, 5209978.9)).dot(Vector((.626, .78, 0))) > 0 else Vector((.626, .78, 0))
    for i, q in enumerate(parts):
        x0, y0, x1, y1 = q["rect"]
        W, H, off = x1 - x0, y1 - y0, q["ridge_offset"]
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        U = Vector((*q["along"], 0))
        V = Vector((-U.y, U.x, 0))
        O = local(*q["mid"])
        at = lambda x, y, z: O + U * x + V * y + UP * z

        def z(x, y, q=q):
            if q["kind"] == "flat":
                return q["z"] + q["slope_x"] * (x - cx) + q["slope_y"] * (y - cy) - zero
            f = {"gable_x": H / 2 * (1 + 2 * abs(off)) - abs(y - cy - off * H), "gable_y": W / 2 * (1 + 2 * abs(off)) - abs(x - cx - off * W),
                 "hip": min(x - x0, x1 - x, y - y0, y1 - y)}[q["kind"]]
            return q["eave"] + q["pitch"] * f - zero

        # A wing runs on into the main house, so no gap shows where the roofs meet.
        X0, Y0, X1, Y1 = x0, y0, x1, y1
        if i and q["kind"] != "hip":
            M = parts[0]
            mu, mo = Vector((*M["along"], 0)), local(*M["mid"])
            mv = Vector((-mu.y, mu.x, 0))
            mr = M["rect"]
            touch = lambda x, y: (lambda d: mr[0] - .9 < d.dot(mu) < mr[2] + .9 and mr[1] - .9 < d.dot(mv) < mr[3] + .9)(O + U * x + V * y - mo)
            reach = 2.5 if ridge_of(q) < ridge_of(M) + .3 else 1.0
            X0 -= reach * touch(x0 - .5, cy)
            X1 += reach * touch(x1 + .5, cy)
            Y0 -= reach * touch(cx, y0 - .5)
            Y1 += reach * touch(cx, y1 + .5)
        rx, ry = cx + off * W, cy + off * H
        if q["kind"] == "gable_x":
            sheets, ridge = [[(X0, Y0), (X1, Y0), (X1, ry), (X0, ry)], [(X0, ry), (X1, ry), (X1, Y1), (X0, Y1)]], ((X0, ry), (X1, ry))
        elif q["kind"] == "gable_y":
            sheets, ridge = [[(X0, Y0), (rx, Y0), (rx, Y1), (X0, Y1)], [(rx, Y0), (X1, Y0), (X1, Y1), (rx, Y1)]], ((rx, Y0), (rx, Y1))
        elif q["kind"] == "hip":
            h = min(W, H) / 2
            a, c = ((x0 + h, cy), (x1 - h, cy)) if W >= H else ((cx, y0 + h), (cx, y1 - h))
            sheets, ridge = ([[(x0, y0), (x1, y0), c, a], [(x1, y0), (x1, y1), c], [(x1, y1), (x0, y1), a, c], [(x0, y1), (x0, y0), a]] if W >= H else
                             [[(x0, y0), (x1, y0), a], [(x1, y0), (x1, y1), c, a], [(x1, y1), (x0, y1), c], [(x0, y1), (x0, y0), a, c]]), (a, c)
        else:
            sheets, ridge = [[(X0, Y0), (X1, Y0), (X1, Y1), (X0, Y1)]], None
        thick = .12 if shed else .2
        rim = {}
        for sh in sheets:
            top = [at(x, y, z(x, y)) for x, y in sh]
            s.face(top, roof_m)
            s.face([p - UP * thick for p in top][::-1], mats["trim"])
            for a, c in zip(sh, sh[1:] + sh[:1]):
                key = (min(a, c), max(a, c))
                rim[key] = None if key in rim else (a, c)
        for e in filter(None, rim.values()):
            a, c = (at(*p, z(*p)) for p in e)
            s.face([a - UP * thick, c - UP * thick, c, a], mats["trim"])
            if near and not shed and abs(a.z - c.z) < .02 and q["kind"] != "flat":  # gutter
                out = (c - a).normalized().cross(UP)
                s.box((a + c) / 2 + out * .05 - UP * .07, (c - a) / 2, out * -.05, UP * .05, mats["trim"])
        if ridge and near and (Vector(ridge[0]) - Vector(ridge[1])).length > .5:  # ridge cap, 3 cm proud
            a, c = (at(*p, z(*p) + .03) for p in ridge)
            side = (c - a).normalized().cross(UP) * .16
            for k in (1, -1):
                e, f = a + side * k - UP * (.16 * q["pitch"]), c + side * k - UP * (.16 * q["pitch"])
                s.face([e, f, c, a] if k > 0 else [f, e, a, c], roof_m)
        w = [(X0 + over, Y0 + over), (X1 - over, Y0 + over), (X1 - over, Y1 - over), (X0 + over, Y1 - over)]
        hides = [i and v for v in (Y0 != y0, X1 != x1, Y1 != y1, X0 != x0)]
        free = [k for k in range(4) if not hides[k]]
        length = [W, H, W, H]
        outward = [-V, U, V, -U]
        front = max(free, key=lambda k: outward[k].dot(toward) + (.6 if length[k] == max(W, H) else 0))
        ends = [k for k in free if (q["kind"] == "gable_x" and k in (1, 3)) or (q["kind"] == "gable_y" and k in (0, 2))]
        bay = None
        if not shed and not has_garage and (i or len(parts) == 1 and big > 130):
            fits = [k for k in free if length[k] > (5.8 if i else 7.5) and k != (front if not i else -1)]
            if fits:
                bay, has_garage = max(fits, key=lambda k: outward[k].dot(toward)), True
        # Floors sit a little above the high side of the ground, or lower where the measured eaves leave no room for a full wall.
        lowest = min(z(*p) for p in w) - thick
        floor = max(low + .05, min(high + (.1 if shed else .3), lowest - 2.3))
        for k in range(4):
            a, c = w[k], w[(k + 1) % 4]
            gable = k in ends or (q["kind"] == "gable_x" and k in (1, 3)) or (q["kind"] == "gable_y" and k in (0, 2))
            peak = [((a[0], ry) if q["kind"] == "gable_x" else (rx, a[1]))] if gable else []
            eaves = min(z(*a), z(*c)) - thick
            if gable and fancy and near:  # other boards above the eaves, with a belt board between
                s.face([at(*a, base), at(*c, base), at(*c, eaves), at(*a, eaves)], mats[wall])
                s.face([at(*a, eaves), at(*c, eaves)] + [at(*p, z(*p) - thick) for p in [c, *peak, a] if z(*p) - thick > eaves + .01], mats[accent])
            else:
                s.face([at(*a, base), at(*c, base)] + [at(*p, z(*p) - thick) for p in [c, *peak, a]], mats[wall])
            across = (at(*c, 0) - at(*a, 0)).normalized()
            L = (at(*c, 0) - at(*a, 0)).length
            me = Wall(s, (at(*a, 0) + at(*c, 0)) / 2, across, floor)
            head = eaves - floor
            if hides[k]:
                continue
            if near:
                if not shed:
                    me.plate(-L / 2 - .03, L / 2 + .03, base - floor, -.12, .03, mats["concrete"])  # foundation
                for e in (-1, 1):  # corner boards
                    u = sorted((e * (L / 2 + .035), e * (L / 2 - .1)))
                    me.plate(*u, (-.3 if shed else -.12), head, .035, mats["trim"])
                if gable and not barn:
                    pz = z(*peak[0]) - thick - floor
                    px = (at(*peak[0], 0) - me.o).dot(across)
                    if fancy:
                        me.plate(-L / 2, L / 2, head - .09, head + .09, .04, mats["trim"])
                    if pz - head > 1.0:
                        me.pane(px - .28, px + .28, head + .22, head + .68, .03, mats["vent"])
            if head < 1.9:
                continue
            # The stretches of this wall that no other part of the house stands against.
            open_, runs = [], []
            for t in np.arange(-L / 2 + .15, L / 2, .25):
                p, hit = me.at(t, 0, .7), False
                for j, o in enumerate(parts):
                    if j != i:
                        uu, dd = Vector((*o["along"], 0)), p - local(*o["mid"])
                        hit |= o["rect"][0] < dd.dot(uu) < o["rect"][2] and o["rect"][1] < dd.dot(Vector((-uu.y, uu.x, 0))) < o["rect"][3]
                if not hit:
                    if open_ and t - open_[-1] < .3:
                        runs[-1][1] = t + .1
                    else:
                        runs.append([t - .1, t + .1])
                    open_.append(t)
            runs = [q_ for q_ in runs if q_[1] - q_[0] > 1.4]
            if not runs:
                continue
            best = max(runs, key=lambda q_: q_[1] - q_[0])
            if barn:
                me.plate(-L / 2, L / 2, -.35, .95, .02, mats["metal_brown"])
                if k in ends:
                    me.barn_door(0, min(4.6, L * .42), min(3.7, head + .4 if gable else head - .3), mats, "batten_red" if ident == 2 else "batten_tan", -.1)
                else:
                    n = int(L // 6)
                    for j in range(n):
                        me.window(((j + .5) / n - .5) * L, 1.1, 1.3, 2.0, mats, False)
                continue
            if row:
                if length[k] == max(W, H) and outward[k].dot(Vector((.6, .8, 0))) > (-.6 if ident == 8 else 0):
                    n = max(1, int(L // 3.2))
                    for j in range(n):
                        me.barn_door(((j + .5) / n - .5) * L, 2.1, min(2.05, head - .2), mats, "batten_grey", -.05)
                continue
            if shed:
                if k == front:
                    if L > 5:
                        me.barn_door(-L * .15, min(2.4, L * .4), min(2.1, head - .22), mats, "batten_grey" if "grey" not in wall else "batten_white", -.05)
                        me.window(L * .28, .9, 1.0, min(1.75, head - .2), mats, near)
                    else:
                        me.door(0, mats, leaf, .9, min(1.95, head - .15))
                elif L > 6 and k not in ends:
                    me.window(0, 1.0, 1.0, min(1.75, head - .2), mats, near)
                continue
            top = min(2.12, head - .16)
            span = [q_ for q_ in runs if q_ is not best]
            lo_, hi_ = best
            free_ = hi_ - lo_
            if k == bay and free_ > 3.6:
                gw = 4.8 if free_ > 5.8 else 2.7
                gx = lo_ + gw / 2 + .6 if free_ > gw + 3.5 else (lo_ + hi_) / 2
                me.garage(gx, gw, min(2.15, head - .16), mats, max(-.28, low - floor))
                span.append((gx + gw / 2 + .4, hi_))
            elif k == front and i == 0:
                dx = (lo_ + hi_) / 2 + (0 if free_ < 8 else (-1 if ident % 2 else 1) * free_ * .12)
                me.door(dx, mats, leaf, .95, min(2.05, head - .1))
                pw = [2.2, 5.0, 3.0][ident % 3] if free_ > 10 else min(2.2, free_ - .4)
                porch(s, me, dx, pw, 1.6, low - floor - .2, min(2.5, head - .02), mats, roof_m)
                span += [(lo_, dx - .75), (dx + .75, hi_)]
            else:
                span.append(best)
            for lo_, hi_ in span:
                n = int((hi_ - lo_) // 3.0)
                for j in range(n):
                    x = lo_ + (j + .5) / n * (hi_ - lo_)
                    wide = (1.0, 1.9, 1.3)[(j + ident + k) % 3]
                    me.window(x, wide, 1.25 if wide == 1.0 else .85, top, mats, near, shutter if wide < 1.5 and (hi_ - lo_) / n > 2.6 else None)
            if head > 4.4:  # two floors
                n = max(1, int(L // 3.2))
                for j in range(n):
                    me.window(((j + .5) / n - .5) * L, 1.1, 3.35, min(4.5, head - .16), mats, near)
        for c in (c for c in stacks if c["part"] == i):
            g, size = (c["x"], c["y"]), [min(1.1, max(.55, v)) for v in c["size"]]
            zt, zb = z(*g) + max(.8, c["above_roof"]), z(*g) - .6
            brick = max(c["size"]) > .75
            s.box(at(*g, (zt + zb) / 2), U * size[0] / 2, V * size[1] / 2, UP * (zt - zb) / 2, mats["brick" if brick else "flue"], 1.0)
            s.box(at(*g, zt + .04), U * (size[0] / 2 + .06), V * (size[1] / 2 + .06), UP * .05, mats["concrete"])
        if near and not shed and i == 0:  # plumbing vents
            for t in (.3, .72):
                g = (x0 + W * t, y0 + H * .34) if W >= H else (x0 + W * .34, y0 + H * t)
                s.tube([at(*g, z(*g) - .1), at(*g, z(*g) + .35)], [.05, .05], 6, mats["flue"])
    return s.build()


def later(b, zero, mats, i):
    c = [local(*p) for p in b["corners"]]
    lo, hi = b["ground"][0] - zero, np.mean(b["ground"]) - zero
    mid = sum(c, Vector()) / 4
    known = "in the lidar" in b["what"]
    s = Shape(f"later_{i}_" + "_".join(b["what"].split(",")[0].split()[:3]) + ("" if known else "_height_guessed"), mid + UP * hi)
    if sum(c[k].x * c[(k + 1) % 4].y - c[k].y * c[(k + 1) % 4].x for k in range(4)) < 0:
        c = c[::-1]
    if (c[1] - c[0]).length < (c[2] - c[1]).length:
        c = c[1:] + c[:1]
    a, b1, d, e = c  # a-b1 and e-d are the long sides
    if "greenhouse" in b["what"]:
        n, tall = 10, 3.0
        arc = [(.5 - .5 * math.cos(math.pi * k / n), tall * math.sin(math.pi * k / n)) for k in range(n + 1)]
        ribs = max(3, round((b1 - a).length / 2.5))
        for r in range(ribs + 1):
            t0 = r / ribs
            rib = [a.lerp(b1, t0).lerp(e.lerp(d, t0), t) + UP * (hi - .1 + h * 1.008) for t, h in arc]
            s.tube(rib, [.035] * len(rib), 4, mats["flue"], cap=False)
        L = [a.lerp(e, t) + UP * (hi - .1 + h) for t, h in arc]
        R = [b1.lerp(d, t) + UP * (hi - .1 + h) for t, h in arc]
        for k in range(n):
            s.face([L[k], R[k], R[k + 1], L[k + 1]], mats["plastic"])
        s.face(L, mats["plastic"])
        s.face(R[::-1], mats["plastic"])
        for p, q in ((b1, d), (e, a)):
            x = (q - p).normalized()
            Wall(s, (p + q) / 2, x, hi - .05).door(0, mats, "door_white", 1.4, 2.1)
        return s.build()
    barn, trailer = "barn" in b["what"], "trailer" in b["what"]
    eave, rise, roof = (4.0, 2.2, "teal" if "teal" in b["what"] else "white") if barn else (2.2 if known else 2.8, .25, "white")
    zt = hi + eave
    p, q = (a + e) / 2, (b1 + d) / 2
    for t in ([a, b1, q, p], [p, q, d, e]):
        top = [v + UP * (zt + (rise if v in (p, q) else 0)) for v in t]
        s.face(top, mats["roof_" + roof])
        s.face([v - UP * .14 for v in top][::-1], mats["trim"])
        for v, u in zip(top, top[1:] + top[:1]):
            s.face([v - UP * .14, u - UP * .14, u, v], mats["trim"])
    m = mats["metal_white" if trailer else "metal_tan" if roof == "teal" else "metal_red" if barn else "batten_white"]
    B = UP * (lo - .4)
    ring = [mid + (v - mid) * .98 for v in (a, b1, d, e)]
    pk = {1: mid + (q - mid) * .98, 3: mid + (p - mid) * .98}
    T = UP * (zt - .08)
    for k in range(4):
        v, u = ring[k], ring[(k + 1) % 4]
        s.face([v + B, u + B, u + T] + ([pk[k] + T + UP * rise * .97] if k in pk else []) + [v + T], m)
        x = (u - v).normalized()
        L = (u - v).length
        me = Wall(s, (v + u) / 2, x, hi + (.45 if trailer else 0))
        head = eave - (.53 if trailer else .08)
        for g in (-1, 1):
            me.plate(*sorted((g * (L / 2 + .03), g * (L / 2 - .1))), -.4, head, .035, mats["trim"])
        if barn:
            me.plate(-L / 2, L / 2, -.4, .95, .02, mats["metal_brown"])
            if k in pk:
                me.barn_door(0, 4.0, 3.5, mats, "batten_tan" if roof == "teal" else "batten_red", -.05)
                me.barn_door(0, 1.3, 5.2, mats, "batten_tan" if roof == "teal" else "batten_red", 4.1)
            else:
                for j in range(3):
                    me.window(((j + .5) / 3 - .5) * L, 1.1, 1.4, 2.1, mats, True)
        elif trailer:
            me.plate(-L / 2, L / 2, -.8, 0, .02, mats["shutter_dark"])
            if k == 0:
                me.door(-L * .2, mats, "door_white", .8, 1.95)
            if k in (0, 2):
                me.window(L * .22, 1.2, .95, 1.75, mats, True)
        elif k == 0:
            n = max(1, int(L // 5))
            for j in range(n):
                me.barn_door(((j + .5) / n - .5) * L, 2.4, 1.95, mats, "batten_grey", -.05)
    return s.build()


def pole(s, at, top, across, mats, arms):
    s.tube([at - UP * .8, at + UP * top], [.17, .11], 10, mats["pole_wood"])
    for drop, half in arms:
        c = at + UP * (top - drop)
        s.box(c, across * half, UP * .06, across.cross(UP) * -.05, mats["pole_wood"])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--zero", type=float, default=457.663157545)
    zero = ap.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []).zero
    os.makedirs(OUT, exist_ok=True)
    for old in glob.glob(os.path.join(OUT, "*.png")):
        os.remove(old)
    data = json.load(open(os.path.join(ROOT, "handoff", "model_data.json")))
    src = json.load(open(os.path.join(ROOT, "handoff", "surroundings.json")))
    play, decks = [], []
    for f in glob.glob(os.path.join(ROOT, "shapes", "*.geojson")):
        for g in json.load(open(f))["features"]:
            k, c = g["properties"].get("surface"), g["geometry"]["coordinates"]
            rings = [c[0]] if g["geometry"]["type"] == "Polygon" else [q[0] for q in c]
            if k in ("tee", "fairway", "green"):
                play += [q[:2] for r in rings for q in r]
            if k == "bridge":
                decks += rings
    play = np.array(play)
    far = lambda e, n: np.hypot(*(play - (e, n)).T).min() > 250

    bpy.ops.wm.read_factory_settings(use_empty=True)
    mats = {"roof_" + k: material("roof_" + k, c, "metal" if k in METAL else "shingle", .55 if k in METAL else .95) for k, c in ROOFS.items()}
    mats.update({"wall_" + k: material("wall_" + k, c, "siding") for k, c in WALLS.items()})
    mats.update({"batten_" + k: material("batten_" + k, c, "batten") for k, c in BATTENS.items()})
    mats.update({"metal_" + k: material("metal_" + k, c, "sheet", .55) for k, c in SHEETS.items()})
    for k, c, kind, r in (("trim", (226, 225, 220), None, .7), ("glass", (82, 98, 110), "glass", .12), ("garage", (222, 220, 212), "garage", .7), ("vent", (214, 212, 205), "vent", .8), ("brick", (138, 84, 68), "brick", .95),
                          ("flue", (112, 114, 116), None, .5), ("shutter_dark", (54, 60, 64), None, .8), ("shutter_green", (58, 82, 66), None, .8),
                          ("door_red", (132, 48, 42), "panel_door", .6), ("door_wood", (120, 84, 56), "panel_door", .6), ("door_green", (56, 84, 72), "panel_door", .6), ("door_white", (222, 220, 214), "panel_door", .6), ("pole_wood", (104, 88, 72), "wood", .95),
                          ("deck_wood", (138, 124, 106), "wood", .95), ("concrete", (150, 147, 140), "concrete", .95), ("wire", (42, 42, 44), None, .6), ("fence_white", (228, 228, 224), None, .7),
                          ("plastic", (216, 220, 218), None, .5), ("insulator", (96, 72, 60), None, .4)):
        mats[k] = material(k, c, kind, r)

    groups = {"buildings_near": [], "buildings_far": [], "power_line": [], "bridges_and_fence": []}
    for b in data["buildings"]:
        away = far(*b["mid"])
        groups["buildings_far" if away else "buildings_near"].append(building(b, zero, mats, not away))
    for i, b in enumerate(data["built_after_2019"], 1):
        groups["buildings_far" if far(*np.mean(b["corners"], 0)) else "buildings_near"].append(later(b, zero, mats, i))

    line = data["power_line"]
    P = [local(q["e"], q["n"], q["ground"], zero) for q in line["poles"]]
    wires = {k: [local(*p, zero) for p in w["at_poles"]] for k, w in line["wires"].items()}
    for i, (p, q) in enumerate(zip(P, line["poles"])):
        s = Shape(f"highway_pole_{i + 1:02d}", p)
        x = wires["phase_right"][i] - wires["phase_left"][i]
        x.z = 0
        x.normalize()
        top = wires["phase_middle"][i].z - p.z - .18
        low = max(wires["phase_left"][i].z, wires["phase_right"][i].z)
        pole(s, p, top, x, mats, [(top - (min(wires["phase_left"][i].z, wires["phase_right"][i].z) - p.z - .2), 1.45), (top - (wires["neutral"][i].z - p.z - .2), 1.35)])
        for k in ("phase_left", "phase_middle", "phase_right", "neutral"):
            c = wires[k][i]
            s.tube([c - UP * .2, c - UP * .02], [.05, .035], 6, mats["insulator"])
        groups["power_line"].append(s.build())
    for i in range(len(P) - 1):
        s = Shape(f"highway_wires_{i + 1:02d}", (P[i] + P[i + 1]) / 2)
        for k, w in wires.items():
            g = line["wires"][k]["sag_m"][i]
            pts = [w[i].lerp(w[i + 1], t) - UP * 4 * g * t * (1 - t) for t in np.linspace(0, 1, 13)]
            s.tube(pts, [.02 if k == "telephone" else .012] * 13, 4, mats["wire"], cap=False)
        groups["power_line"].append(s.build())
    # The branch lines: one crossarm for each direction the wires leave a pole, wires measured one by one.
    branch = json.load(open(os.path.join(ROOT, "handoff", "service_lines.json")))
    for name, q in branch["poles"].items():
        p = local(q["e"], q["n"], q["ground"], zero)
        arms = []
        for w in branch["wires"]:
            for end, other in (("start", "end"), ("end", "start")):
                if w["from" if end == "start" else "to"] != name:
                    continue
                c, along = local(*w[end], zero), local(*w[other], zero) - local(*w[end], zero)
                x = Vector((-along.y, along.x, 0)).normalized()
                for a in arms:
                    if abs(a[0].dot(x)) > .9 and abs(a[2] - c.z) < .6:
                        a[1].append(c)
                        break
                else:
                    arms.append((x, [c], c.z))
        s = Shape("branch_pole_" + name + ("_place_estimated" if q["hidden_in_trees"] else ""), p)
        pole(s, p, q["top_m"], Vector((1, 0, 0)), mats, [])
        for x, ends, _ in arms:
            t = [(c - p).dot(x) for c in ends]
            z = sum(c.z for c in ends) / len(ends) - .2
            lo, hi = min(t + [0]) - .12, max(t + [0]) + .12
            if hi - lo > .5:
                s.box(Vector((p.x, p.y, z)) + x * (lo + hi) / 2, x * (hi - lo) / 2, UP * .06, x.cross(UP) * -.05, mats["pole_wood"])
            for c in ends:
                s.tube([c - UP * .2, c - UP * .02], [.05, .035], 6, mats["insulator"])
        groups["power_line"].append(s.build())
    for a, b in dict.fromkeys((w["from"], w["to"]) for w in branch["wires"]):
        mine = [w for w in branch["wires"] if (w["from"], w["to"]) == (a, b)]
        s = Shape(f"branch_wires_{a}_to_{b}", (local(*mine[0]["start"], zero) + local(*mine[0]["end"], zero)) / 2)
        for w in mine:
            c, d = local(*w["start"], zero), local(*w["end"], zero)
            s.tube([c.lerp(d, t) - UP * 4 * w["sag_m"] * t * (1 - t) for t in np.linspace(0, 1, 17)], [.02 if w["wire"] in ("telephone", "drop") else .012] * 17, 4, mats["wire"], cap=False)
        groups["power_line"].append(s.build())
    wired = [local(q["e"], q["n"], q["ground"], zero) for q in branch["poles"].values()]
    O = [local(q["e"], q["n"], q["ground"], zero) for q in data["other_poles"]]
    for i, (p, q) in enumerate(zip(O, data["other_poles"])):
        if min((p - w).length for w in wired) < 3:
            continue
        d = min((o - p for o in O if o is not p), key=lambda t: t.length)
        x = Vector((-d.y, d.x, 0)).normalized()
        s = Shape(f"pole_{i + 1:02d}_{q['e'] - 680000:.0f}_{q['n'] - 5210000:.0f}", p)
        pole(s, p, q["top_m"] - .15, x, mats, [(.35, 1.0)])
        for k in (-.9, 0, .9):
            c = p + x * k + UP * (q["top_m"] - .15 - (.28 if k else 0))
            s.tube([c, c + UP * .15], [.05, .035], 6, mats["insulator"])
        groups["power_line"].append(s.build())

    for ring, info in zip(sorted(decks, key=lambda r: -r[0][0]), src["bridges"]):
        c = [local(*p[:2], info["deck_navd88_m"], zero) for p in ring[:4]]
        if (c[1] - c[0]).length < (c[2] - c[1]).length:
            c = c[1:] + c[:1]
        mid = sum(c, Vector()) / 4
        name = info["name"].replace(" ", "_") if "green" in info["name"] else "canal_bridge_by_9"
        s = Shape(name + "_deck", mid)  # on its own, so it can be swapped or given a collider
        x, y = (c[1] - c[0]) / 2, (c[2] - c[1]) / 2
        if x.cross(y).z < 0:
            y = -y
        n = round(x.length * 2 / .25)
        for k in range(n):  # planks across, with a small gap
            s.box(mid + x * ((k + .5) / n * 2 - 1) - UP * .04, y, -x * (.94 / n), UP * .04, mats["deck_wood"])
        groups["bridges_and_fence"].append(s.build())
        s = Shape(name + "_sides", mid)
        for t in (-.75, 0, .75):
            s.box(mid + y * t - UP * .23, x, y.normalized() * .1, UP * .15, mats["pole_wood"])
        for t in (-1, 1):  # low rail each side, 0.4 m in the raw points
            e = mid + y * t * .95
            s.box(e + UP * .34, x, y.normalized() * .07, UP * .07, mats["deck_wood"])
            for k in range(6):
                s.box(e + x * (k / 2.5 - 1) * .98 + UP * .13, x.normalized() * .07, y.normalized() * .06, UP * .14, mats["deck_wood"])
            s.box(mid + x * t * .97 - UP * .83, x.normalized() * .35, y * 1.05, UP * .74, mats["concrete"])
        groups["bridges_and_fence"].append(s.build())

    f = [local(*p, zero) for p in data["fence_posts"]]
    s = Shape("white_rail_fence_height_guessed", f[0])
    for i, p in enumerate(f):
        s.box(p + UP * .35, (.06, 0, 0), (0, .06, 0), (0, 0, .9), mats["fence_white"])
        if i + 1 < len(f):
            for h in (.35, .72, 1.1):
                s.bar(p + UP * h, f[i + 1] + UP * h, .04, .14, mats["fence_white"])
    groups["bridges_and_fence"].append(s.build())

    report = {"height_zero_navd88_m": zero, "corner": {"west": WEST, "south": SOUTH}, "axes": "Unity: x = metres east of west, y = metres above height zero, z = metres north of south", "files": {}}
    bpy.context.view_layer.update()
    for name, objs in groups.items():
        bpy.ops.object.select_all(action="DESELECT")
        for o in objs:
            o.select_set(True)
        # Blender's usual axis header, the same as models/course_props.py. Unity flips X on reading, which with the half turn puts east on +X and north on +Z.
        # Only file names go in, never this computer's folders.
        with patch.object(export_fbx_bin, "_gen_vid_path", lambda img, _: (os.path.basename(img.filepath_raw),) * 2):
            bpy.ops.export_scene.fbx(filepath=os.path.join(OUT, name + ".fbx"), use_selection=True, object_types={"MESH"}, axis_forward="-Z", axis_up="Y", bake_space_transform=True,
                                     apply_scale_options="FBX_SCALE_ALL", mesh_smooth_type="FACE", bake_anim=False, use_metadata=False, path_mode="STRIP", add_leaf_bones=False)
        tris = sum(len(p.vertices) - 2 for o in objs for p in o.data.polygons)
        report["files"][name + ".fbx"] = {"triangles": tris, "objects": {o.name: [round(-o.location.x, 2), round(o.location.z, 2), round(-o.location.y, 2)] for o in objs}}
        print(name, len(objs), "objects", tris, "triangles")
    json.dump(report, open(os.path.join(OUT, "positions.json"), "w"), indent=1)
    used = {m.name for o in bpy.data.objects for m in o.data.materials}
    for img in list(bpy.data.images):  # drop pictures no material in use needs
        if img.name not in used and os.path.exists(img.filepath_raw):
            os.remove(img.filepath_raw)


main()
