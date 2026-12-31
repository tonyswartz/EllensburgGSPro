#!/usr/bin/env python3
"""Build the water: surfaces for the canal, river and ponds, and a bed under them.

    python3 tools/water.py [--survey survey] [--check]

The lidar flew in November 2019 and does not see through water, so the ground files stop AT the November water.
Water laid at that height is hidden in the ground. This puts the surfaces at the summer level and drops the
ground below them.

Summer level: on the July 2021 and 2023 photos, find where the dark water ends on open bank (infrared darker than
green), then read the lidar ground height there. --check prints those readings.
Bed depths are guesses. Nothing public gives them.

Writes models/water/Water.fbx, handoff/water_bed.zip (1 m grid, NAVD88 metres, empty off the water) and
handoff/water_levels.csv. Coordinates are EPSG:26910.
"""
import csv
import json
import os
import sys

import numpy as np

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
OUT = os.path.join(ROOT, "models", "water")
WEST, SOUTH, SIZE, ZERO = 679878.31, 5209551.51, 1400, 457.663157545
# name: rise from November to summer, reach under the bank, mesh spacing, deepest bed (guess)
WATER = {"canal": (None, 2.0, 3, 1.3), "canal part 2": (None, 2.0, 3, 1.3), "canal part 3": (.1, 1.5, 4, 1.3), "canal part 4": (.1, 1.5, 4, 1.3),
         "Yakima River": (.2, 4, 8, 1.2), "pond across the river": (0, 2, 15, 1.5), "gravel pit pond, east": (0, 2, 15, 1.5)}


def rise(name, n):
    """Metres from the November 2019 level to the July level. Beside the course the canal comes up 0.45 m, upstream 0.3 m."""
    r = WATER[name][0]
    return np.full(np.shape(n), r, float) if r is not None else np.interp(n, [5210150, 5210450], [.45, .30])


def square():
    from osgeo import ogr
    e, n = WEST + SIZE, SOUTH + SIZE
    return ogr.CreateGeometryFromWkt(f"POLYGON(({WEST} {SOUTH},{e} {SOUTH},{e} {n},{WEST} {n},{WEST} {SOUTH}))")


def outlines():
    from osgeo import ogr
    with open(os.path.join(ROOT, "shapes", "water.geojson")) as f:
        got = {q["properties"]["name"]: ogr.CreateGeometryFromJson(json.dumps(q["geometry"])) for q in json.load(f)["features"]}
    return {k: got[k].Intersection(square()) for k in WATER}


def island():
    from osgeo import ogr
    with open(os.path.join(ROOT, "handoff", "pond_island.csv")) as f:
        p = [(float(r["easting_m"]), float(r["northing_m"])) for r in csv.DictReader(f)]
    return ogr.CreateGeometryFromWkt("POLYGON((" + ",".join(f"{x} {y}" for x, y in p + p[:1]) + "))")


def cells(g, step):
    """Centres of the cells of a step-metre grid over the whole square that fall inside g, as a mask."""
    from osgeo import gdal, ogr
    n = int(SIZE / step)
    d = gdal.GetDriverByName("MEM").Create("", n, n, 1, gdal.GDT_Byte)
    d.SetGeoTransform((WEST, step, 0, SOUTH + SIZE, 0, -step))
    v = ogr.GetDriverByName("MEM").CreateDataSource("")
    layer = v.CreateLayer("a")
    f = ogr.Feature(layer.GetLayerDefn())
    f.SetGeometry(g)
    layer.CreateFeature(f)
    gdal.RasterizeLayer(d, [1], layer, burn_values=[1])
    return d


def level(name, g, ground):
    """November water height, smoothed over about 25 m, plus the rise to summer."""
    a = cells(g, 2).ReadAsArray() > 0
    i, j = np.nonzero(a)
    p = np.c_[WEST + (j + .5) * 2, SOUTH + SIZE - (i + .5) * 2]
    z = np.asarray(ground(*p.T))
    if name.startswith("canal"):  # leave out the banks: the outline runs 0.3 m above the water
        near = np.array([z[np.hypot(*(p - q).T) < 12].min() for q in p])
        p, z = p[z < near + .08], z[z < near + .08]
    if len(z) > 6000:
        p, z = p[::len(z) // 6000 + 1], z[::len(z) // 6000 + 1]

    def at(e, n):
        e, n = np.atleast_1d(e), np.atleast_1d(n)
        out = np.empty(len(e))
        for k in range(0, len(e), 400):
            d = (e[k:k + 400, None] - p[:, 0]) ** 2 + (n[k:k + 400, None] - p[:, 1]) ** 2
            w = np.exp(-(d - d.min(1, keepdims=True)) / (2 * 25 ** 2))
            out[k:k + 400] = (w * z).sum(1) / w.sum(1)
        return out + rise(name, n)
    return at


def check(survey, ground):
    """Water's edge on open bank in two July photos, as a height above the November water."""
    import glob
    from osgeo import gdal
    from model_data import PHOTOS
    from shapes import polygons
    for year in ("2021", "2023"):
        a = np.zeros((SIZE * 2, SIZE * 2, 4))
        for f in glob.glob(os.path.join(survey, f"naip_{year}*")):
            t = gdal.Warp("", f, format="MEM", outputBounds=(WEST, SOUTH, WEST + SIZE, SOUTH + SIZE), width=SIZE * 2, height=SIZE * 2, resampleAlg="bilinear").ReadAsArray()[:4].transpose(1, 2, 0)
            a[t.sum(2) > 0] = t[t.sum(2) > 0]
        dx, dy = PHOTOS[year]
        for name, g in outlines().items():
            if "pond" in name:
                continue
            q = np.array(max(polygons(g), key=lambda v: v.GetArea()).GetGeometryRef(0).GetPoints())[:, :2]
            step = np.diff(q, axis=0)
            long = np.hypot(*step.T)
            turn = np.sign((q[:-1, 0] * q[1:, 1] - q[1:, 0] * q[:-1, 1]).sum())
            got = []
            for p, s, m in zip(q, step, long):
                for k in range(int(m // 3) + 1):
                    x, y = p + s * min(1, k * 3 / max(m, .01))
                    out = np.arange(-5, 7, .25)
                    e, n = x + turn * s[1] / max(m, .01) * out, y - turn * s[0] / max(m, .01) * out
                    i, j = ((SOUTH + SIZE - n + dy) * 2).astype(int), ((e - dx - WEST) * 2).astype(int)
                    if min(i.min(), j.min()) < 0 or max(i.max(), j.max()) >= SIZE * 2:
                        continue
                    c = a[i, j]
                    wet = c[:, 3] < c[:, 1]
                    b = int(np.argmin(wet))
                    if not wet[:6].all() or wet[b:].any() or b > 38 or c[b + 3:b + 8].mean() < 85:  # not a clean edge, or leaves and shade over it
                        continue
                    h = np.asarray(ground(e, n))
                    got.append(h[b] - h[:4].min())
            if len(got) < 10:
                continue
            print(f"July {year}  {name:14} {len(got):4} open spots, water's edge above November: quarter {np.percentile(got, 25):.2f}, middle {np.median(got):.2f}, three quarters {np.percentile(got, 75):.2f} m")


def build(survey, ground, tmp):
    import zipfile
    from osgeo import gdal
    from shapes import joined, polygons
    n = SIZE
    X, Y = np.meshgrid(WEST + np.arange(n) + .5, SOUTH + SIZE - np.arange(n) - .5)
    bed = np.full((n, n), -9999.0)
    rows, parts = [], []
    for name, g in outlines().items():
        _, reach, step, deep = WATER[name]
        if g.Intersects(island()):
            g = g.Difference(island())
        at = level(name, g, ground)
        # Bed: a slope of one in two from the edge down to the guessed depth
        d = cells(g, 1)
        far = gdal.GetDriverByName("MEM").Create("", n, n, 1, gdal.GDT_Float32)
        off = gdal.GetDriverByName("MEM").Create("", n, n, 1, gdal.GDT_Byte)
        m = d.ReadAsArray() > 0
        off.GetRasterBand(1).WriteArray((~m).astype("u1"))
        gdal.ComputeProximity(off.GetRasterBand(1), far.GetRasterBand(1), ["VALUES=1"])
        z = at(X[m], Y[m])
        top = np.asarray(ground(np.clip(X[m], WEST + 2, WEST + SIZE - 2), np.clip(Y[m], SOUTH + 2, SOUTH + SIZE - 2)))
        bed[m] = np.minimum(top, z - np.minimum(deep, .5 * (far.ReadAsArray()[m] - 1)))
        # Surface: carried a little way under the bank, so the shore is where the ground cuts it
        for k, q in enumerate(polygons(g.Buffer(reach, 4).SimplifyPreserveTopology(.15).Intersection(square()))):
            rings = []
            for r in range(q.GetGeometryCount()):
                p = np.array(q.GetGeometryRef(r).GetPoints())[:-1, :2]
                s = [np.linspace(a, b, max(1, int(np.hypot(*(b - a)) / step)), endpoint=False) for a, b in zip(p, np.roll(p, -1, 0))]
                rings.append(np.concatenate(s))
            e0, e1, n0, n1 = q.GetEnvelope()
            x, y = (v.ravel() for v in np.meshgrid(np.arange(e0, e1, step), np.arange(n0, n1, step)))
            i, j = ((SOUTH + SIZE - y) * 2).astype(int), ((x - WEST) * 2).astype(int)
            ok = (i >= 0) & (j >= 0) & (i < SIZE * 2) & (j < SIZE * 2)
            x, y, i, j = x[ok], y[ok], i[ok], j[ok]
            ok = cells(q.Buffer(-step / 2), .5).ReadAsArray()[i, j] > 0
            p = np.concatenate(rings + [np.c_[x[ok], y[ok]]])
            h = at(*p.T)
            label = name.replace(" ", "_").replace(",", "") + (f"_{k + 1}" if k else "")
            parts.append({"name": label, "p": (p - [WEST, SOUTH]).tolist(), "z": (h - ZERO).tolist(), "rings": [len(r) for r in rings]})
            rim = np.concatenate(rings)
            keep = (abs(rim - [WEST + SIZE / 2, SOUTH + SIZE / 2]) < SIZE / 2 - 3).all(1)
            under = np.asarray(ground(*rim[keep].T)) - at(*rim[keep].T)
            print(f"{label:24} level {h.min():.2f} to {h.max():.2f} m, bank covers the edge at {(under > 0).mean():.0%} of the rim")
        s = np.unique(np.round(np.c_[X[m], Y[m]] / 40), axis=0) * 40
        near = np.array([np.c_[X[m], Y[m]][np.argmin(np.hypot(X[m] - a, Y[m] - b))] for a, b in s])
        for (a, b), v in zip(near, at(*near.T)):
            rows.append([name, f"{a:.1f}", f"{b:.1f}", f"{v - float(rise(name, b)):.2f}", f"{v:.2f}", f"{a - WEST:.2f}", f"{v - ZERO:.3f}", f"{b - SOUTH:.2f}"])
    with open(os.path.join(ROOT, "handoff", "water_levels.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow("water,easting_m,northing_m,november_2019_navd88_m,summer_navd88_m,unity_x,unity_y,unity_z".split(","))
        w.writerows(rows)
    path = os.path.join(tmp, "water_bed.asc")
    np.savetxt(path, bed, fmt="%.2f", comments="", header=f"ncols {n}\nnrows {n}\nxllcorner {WEST}\nyllcorner {SOUTH}\ncellsize 1\nNODATA_value -9999")
    with zipfile.ZipFile(os.path.join(ROOT, "handoff", "water_bed.zip"), "w", zipfile.ZIP_DEFLATED) as f:
        f.write(path, "water_bed.asc")
    return parts


def blender(path):
    import bpy
    from mathutils import Vector
    from mathutils.geometry import delaunay_2d_cdt
    bpy.ops.wm.read_factory_settings(use_empty=True)
    total, mat = 0, bpy.data.materials.new("water")
    mat.diffuse_color = (.08, .15, .13, 1)
    mat.use_nodes = True
    mat.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (.08, .15, .13, 1)
    for w in json.load(open(path)):
        edges, start = [], 0
        for n in w["rings"]:
            edges += [(start + i, start + (i + 1) % n) for i in range(n)]
            start += n
        p, _, faces, was, _, _ = delaunay_2d_cdt([Vector(q) for q in w["p"]], edges, [], 2, 1e-4)
        z = [w["z"][q[0]] if q else None for q in was]
        assert None not in z
        m = bpy.data.meshes.new(w["name"])
        m.from_pydata([(-a.x, -a.y, h) for a, h in zip(p, z)], [], faces)  # half a turn, as in tools/models.py
        if m.polygons[0].normal.z < 0:
            m.flip_normals()
        assert min(q.normal.z for q in m.polygons) > .9 and len(p) < 65000
        m.uv_layers.new(name="UVMap").data.foreach_set("uv", [v for k in m.loops for v in (-m.vertices[k.vertex_index].co.x / 10, -m.vertices[k.vertex_index].co.y / 10)])
        m.materials.append(mat)
        o = bpy.data.objects.new(w["name"], m)
        bpy.context.scene.collection.objects.link(o)
        o.select_set(True)
        total += len(faces)
    out = os.path.join(OUT, "Water.fbx")
    bpy.ops.export_scene.fbx(filepath=out, use_selection=True, object_types={"MESH"}, axis_forward="-Z", axis_up="Y", bake_space_transform=True,
                             apply_scale_options="FBX_SCALE_ALL", mesh_smooth_type="OFF", bake_anim=False, use_metadata=False, path_mode="STRIP", add_leaf_bones=False)
    raw = open(out, "rb").read()
    assert b"/Users/" not in raw and b"/tmp/" not in raw
    print("Water.fbx", len(bpy.data.objects), "pieces,", total, "triangles")


def main():
    if "bpy" in sys.modules or sys.argv[0].endswith("Blender"):
        return blender(sys.argv[sys.argv.index("--") + 1])
    import argparse
    import subprocess
    import tempfile
    from model_data import Ground
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--survey", default=os.path.join(ROOT, "survey"))
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--blender", default="/Applications/Blender.app/Contents/MacOS/Blender")
    a = ap.parse_args()
    ground = Ground(a.survey)
    if a.check:
        return check(a.survey, ground)
    os.makedirs(OUT, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        path = os.path.join(tmp, "w.json")
        parts = build(a.survey, ground, tmp)
        json.dump(parts, open(path, "w"))
        r = subprocess.run([a.blender, "-b", "--factory-startup", "--python-exit-code", "1", "--python", os.path.abspath(__file__), "--", path], capture_output=True, text=True)
        print("\n".join(x for x in r.stdout.splitlines() if "triangles" in x) or r.stdout[-1500:] + r.stderr[-1500:])


if __name__ == "__main__":
    main()
