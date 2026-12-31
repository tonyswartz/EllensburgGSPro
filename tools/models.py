"""Build the houses, power line, bridges and fence as FBX files for Unity, already in position.

  /Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup --python-exit-code 1 --python tools/models.py -- [--zero 457.663157545]

Reads handoff/model_data.json (tools/model_data.py), handoff/surroundings.json and shapes/. Writes models/surroundings/.
In Unity 0,0,0 is the south-west corner of the 1,400 m square, +X is east, +Z is north, and --zero is the NAVD88 height of Y = 0 (the default is the build track's fitted scene, issue 2, 2026-12-31).
Measured: positions, footprints, roof shapes and heights, poles and wires along the highway, bridge decks and their low side rails.
Guessed: wall colours, windows, doors, crossarms on the other poles, fence height, and everything named *_height_guessed.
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
WALLS = {"white": (222, 221, 214), "cream": (212, 203, 180), "tan": (182, 166, 141), "grey": (156, 162, 164), "sage": (146, 154, 136), "brown": (124, 98, 78)}


def picture(name, colour, kind, size=256):
    """A small tiling picture made here from numbers, so nothing is borrowed. Colour is baked in."""
    r = np.random.default_rng(sum(map(ord, name)))
    y, x = np.mgrid[0:size, 0:size] / size
    n = r.normal(0, 1, (size, size))
    soft = sum(np.roll(n, (i, j), (0, 1)) for i in range(-3, 4) for j in range(-3, 4)) / 7
    v = 1 + .018 * soft + .012 * n
    if kind == "metal":      # standing ribs every 0.4 m, 2 m tile
        p = (x * 5) % 1
        v += np.where(p < .06, .10, 0) - np.where((p > .06) & (p < .12), .16, 0)
    elif kind == "shingle":  # 14 cm courses, 2 m tile
        row = np.floor(y * 14)
        p = (y * 14) % 1
        tab = np.floor((x * 7 + (row % 2) * .5)) % 7
        v += r.normal(0, .05, (14, 7))[row.astype(int), tab.astype(int)] - np.where(p < .13, .20, 0) + .03 * n
        v -= np.where(((x * 7 + (row % 2) * .5) % 1) < .035, .12, 0)
    elif kind == "siding":   # 20 cm boards, 2 m tile
        p = (y * 10) % 1
        v += .05 * (p - .5) - np.where(p < .09, .24, 0)
    elif kind == "wood":     # grain along x
        g = r.normal(0, 1, size)
        v += .07 * np.convolve(np.r_[g, g, g], np.ones(3) / 1.7, "same")[size:2 * size][:, None] + .02 * soft
        v -= np.where((y * 4) % 1 < .03, .25, 0)
    a = np.ones((size, size, 4), np.float32)
    a[..., :3] = (np.array(colour) / 255 * v[..., None]).clip(0, 1)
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

    def face(self, pts, mat, tile=2.0, along=None):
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
        self.uv += [(p.dot(u) / tile, p.dot(w) / tile) for p in pts]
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


def opening(s, a, across, out, wide, low, high, glass, trim, wall_z):
    """A window or door: a trim plate just off the wall with the pane or leaf just off that."""
    for w, lo, hi, off, mat in ((wide + .2, low - .1, high + .1, .03, trim), (wide, low, high, .05, glass)):
        p = a + out * off
        s.face([p - across * w / 2 + UP * (wall_z + lo), p + across * w / 2 + UP * (wall_z + lo), p + across * w / 2 + UP * (wall_z + hi), p - across * w / 2 + UP * (wall_z + hi)], mat)


def building(b, zero, mats):
    big = max((q["rect"][2] - q["rect"][0]) * (q["rect"][3] - q["rect"][1]) for q in b["parts"])
    mid = local(*b["mid"], np.mean(b["ground"]), zero)
    s = Shape(f"building_{b['id']:02d}", mid)
    colour = nearest(b["roof_rgb"], ROOFS, .82)
    barn = b["id"] in (4, 17, 42)
    ridge_of = lambda q: q["z"] if q["kind"] == "flat" else q["eave"] + q["pitch"] * (min(q["rect"][2] - q["rect"][0], q["rect"][3] - q["rect"][1]) / 2 if q["kind"] == "hip" else (q["rect"][3] - q["rect"][1] if q["kind"] == "gable_x" else q["rect"][2] - q["rect"][0]) / 2)
    tall = max(ridge_of(q) for q in b["parts"]) - np.mean(b["ground"]) > 5.5
    shed = barn or (big < 75 and not tall) or b["id"] in (6, 8, 9, 37, 52, 62, 64, 74)
    roof_m = mats["roof_" + colour]
    wall = "wall_" + (("white" if colour in ("white", "pale_grey") else "tan" if colour in ("tan", "brown", "rust") else "grey") if shed else list(WALLS)[(b["id"] * 7 + b["id"] // 5) % len(WALLS)])
    over = .15 if shed else .45
    parts = sorted(b["parts"], key=lambda q: -(q["rect"][2] - q["rect"][0]) * (q["rect"][3] - q["rect"][1]))
    floor = b["ground"][1] - zero + .25
    base = b["ground"][0] - zero - .5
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
            sheets = [[(X0, Y0), (X1, Y0), (X1, ry), (X0, ry)], [(X0, ry), (X1, ry), (X1, Y1), (X0, Y1)]]
        elif q["kind"] == "gable_y":
            sheets = [[(X0, Y0), (rx, Y0), (rx, Y1), (X0, Y1)], [(rx, Y0), (X1, Y0), (X1, Y1), (rx, Y1)]]
        elif q["kind"] == "hip":
            h = min(W, H) / 2
            a, c = ((x0 + h, cy), (x1 - h, cy)) if W >= H else ((cx, y0 + h), (cx, y1 - h))
            sheets = ([[(x0, y0), (x1, y0), c, a], [(x1, y0), (x1, y1), c], [(x1, y1), (x0, y1), a, c], [(x0, y1), (x0, y0), a]] if W >= H else
                      [[(x0, y0), (x1, y0), a], [(x1, y0), (x1, y1), c, a], [(x1, y1), (x0, y1), c], [(x0, y1), (x0, y0), a, c]])
        else:
            sheets = [[(X0, Y0), (X1, Y0), (X1, Y1), (X0, Y1)]]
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
        # Walls follow the underside of the roof.
        w = [(X0 + over, Y0 + over), (X1 - over, Y0 + over), (X1 - over, Y1 - over), (X0 + over, Y1 - over)]
        for k in range(4):
            a, c = w[k], w[(k + 1) % 4]
            peak = [(a[0], ry)] if q["kind"] == "gable_x" and k in (1, 3) else [(rx, a[1])] if q["kind"] == "gable_y" and k in (0, 2) else []
            up = [c, *peak, a]
            s.face([at(*a, base), at(*c, base)] + [at(*p, z(*p) - thick) for p in up], mats[wall])
            span = Vector((*c, 0)) - Vector((*a, 0))
            L = span.length
            across = (at(*c, 0) - at(*a, 0)).normalized()
            out = across.cross(UP)
            head = min(z(*a), z(*c)) - thick - floor
            here = lambda t: at(a[0] + (c[0] - a[0]) * t, a[1] + (c[1] - a[1]) * t, 0)
            hidden = i and ((k == 0 and Y0 != y0) or (k == 1 and X1 != x1) or (k == 2 and Y1 != y1) or (k == 3 and X0 != x0))
            if hidden or head < 2.0:
                continue
            if barn:
                if k in (1, 3):
                    opening(s, here(.5), across, out, min(4.2, L * .4), -.2, min(3.6, head - .15), mats["door"], mats["trim"], floor)
                continue
            if shed:
                if k == (0 if L > 3 else 1):
                    opening(s, here(.5), across, out, min(2.4, L * .4), -.2, min(2.1, head - .1), mats["door"], mats["trim"], floor)
                continue
            n = int(L // 3.4)
            door = k == 0 and i == 0 and n > 1
            for j in range(n):
                t = here((j + .5) / n)
                if door and j == n // 2:
                    opening(s, t, across, out, 1.0, -.1, 2.0, mats["door"], mats["trim"], floor)
                else:
                    opening(s, t, across, out, 1.3 if (j + b["id"]) % 3 else 1.9, .9, min(2.1, head - .12), mats["glass"], mats["trim"], floor)
                if head > 4.6:  # two floors
                    opening(s, t, across, out, 1.2, 3.4, 4.5, mats["glass"], mats["trim"], floor)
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
        L = [a.lerp(e, t) + UP * (hi - .1 + h) for t, h in arc]
        R = [b1.lerp(d, t) + UP * (hi - .1 + h) for t, h in arc]
        for k in range(n):
            s.face([L[k], R[k], R[k + 1], L[k + 1]], mats["plastic"])
        s.face(L[::-1][::-1], mats["plastic"])
        s.face(R[::-1], mats["plastic"])
        return s.build()
    barn = "barn" in b["what"]
    eave, rise, roof = (4.0, 2.2, "teal" if "teal" in b["what"] else "white") if barn else (2.2 if known else 2.8, .25, "white")
    zt = hi + eave
    p, q = (a + e) / 2, (b1 + d) / 2
    for t in ([a, b1, q, p], [p, q, d, e]):
        top = [v + UP * (zt + (rise if v in (p, q) else 0)) for v in t]
        s.face(top, mats["roof_" + roof])
        s.face([v - UP * .1 for v in top][::-1], mats["trim"])
    m = mats["wall_white" if roof == "white" else "wall_grey"]
    B = UP * (lo - .4)
    ring = [mid + (v - mid) * .98 for v in (a, b1, d, e)]
    pk = [mid + (v - mid) * .98 for v in (q, p)]
    T = UP * (zt - .05)
    s.face([ring[0] + B, ring[1] + B, ring[1] + T, ring[0] + T], m)
    s.face([ring[1] + B, ring[2] + B, ring[2] + T, pk[0] + T + UP * rise * .97, ring[1] + T], m)
    s.face([ring[2] + B, ring[3] + B, ring[3] + T, ring[2] + T], m)
    s.face([ring[3] + B, ring[0] + B, ring[0] + T, pk[1] + T + UP * rise * .97, ring[3] + T], m)
    if barn:
        x = (ring[2] - ring[1]).normalized()
        opening(s, (ring[1] + ring[2]) / 2, x, x.cross(UP), 3.6, -.1, 3.4, mats["door"], mats["trim"], hi)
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
    for k, c, kind, r in (("trim", (226, 225, 220), None, .7), ("glass", (38, 48, 56), None, .15), ("door", (98, 88, 78), None, .7), ("pole_wood", (104, 88, 72), "wood", .95),
                          ("deck_wood", (138, 124, 106), "wood", .95), ("concrete", (150, 147, 140), None, .95), ("wire", (42, 42, 44), None, .6), ("fence_white", (228, 228, 224), None, .7),
                          ("plastic", (216, 220, 218), None, .5), ("insulator", (96, 72, 60), None, .4)):
        mats[k] = material(k, c, kind, r)

    groups = {"buildings_near": [], "buildings_far": [], "power_line": [], "bridges_and_fence": []}
    for b in data["buildings"]:
        groups["buildings_far" if far(*b["mid"]) else "buildings_near"].append(building(b, zero, mats))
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
    O = [local(q["e"], q["n"], q["ground"], zero) for q in data["other_poles"]]
    for i, (p, q) in enumerate(zip(O, data["other_poles"])):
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
    for k in {*ROOFS, *WALLS}:
        for pre in ("roof_", "wall_"):
            if pre + k in mats and pre + k not in used:
                os.remove(os.path.join(OUT, pre + k + ".png"))


main()
