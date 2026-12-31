#!/usr/bin/env python3
"""Make the real ridges around the valley, for beyond the edge of the Unity terrain.

    python3 tools/far_hills.py [--cache DIR]          downloads, measures, writes textures, then runs Blender
    python3 tools/far_hills.py --check [--cache DIR]  only compares the shape with the USGS heights

Heights are USGS 3DEP 1/3 arc-second, colours USDA NAIP through the USGS image service. Both are public domain.
Writes models/far_hills/FarHills.fbx and four textures. The land out to 95 km is pulled in to 9.5 km, for cameras that
stop drawing far away. Seen from the middle of the course every ridge keeps its direction and height in the sky.
"""
import json
import math
import os
import sys

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "models", "far_hills")
CX, CY = 680578.31, 5210251.51  # middle of the 1,400 m square
WEST, SOUTH, ZERO = 679878.31, 5209551.51, 457.663157545  # the build track's scene corner and zero height
EYE = 476.0  # eye height near the middle of the course
EDGE = 1666.0  # half the build track's outer terrain square
SPOKES, SECTORS = 1080, 4
START, FAR, END = 1500.0, 30000.0, 95000.0
NEAR_RINGS, FAR_RINGS = 90, 130  # close rings widen with distance, the far ones are 500 m apart so no peak is skipped
RINGS = NEAR_RINGS + FAR_RINGS
HAZE = 95000.0  # metres. A clear day: the Stuart Range, 53 km off, keeps over half its own colour
PHOTO = 96000  # half the side of the wide photo, metres
BEND = 6371000 / 0.87  # earth radius, stretched for normal refraction
NAMES = ("north_east", "south_east", "south_west", "north_west")


def rings():
    """Metres from the middle, spoke by ring. The inner rings are square, like the terrain they sit under."""
    az = np.arange(SPOKES + 1) * 2 * np.pi / SPOKES
    d = np.r_[START * (FAR / START) ** (np.arange(NEAR_RINGS) / NEAR_RINGS), np.linspace(FAR, END, FAR_RINGS)]
    square = 1 / np.maximum(abs(np.sin(az)), abs(np.cos(az)))
    k = np.clip((5000 - d) / 3400, 0, 1)
    return az, d[None] * (1 + (square[:, None] - 1) * k[None])


def pulled_in(d):
    return np.where(d <= 2500, d, 2500 + 1750 * np.log1p(np.maximum(d - 2500, 0) / 1750))


def heights(cache):
    from osgeo import gdal
    gdal.UseExceptions()
    gdal.SetConfigOption("GDAL_HTTP_TIMEOUT", "60")
    url = "/vsicurl/https://prd-tnm.s3.amazonaws.com/StagedProducts/Elevation/13/TIFF/current/{0}/USGS_13_{0}.tif"
    got = {}
    for name, half, res in (("mid", 14000, 20), ("wide", 100000, 100)):
        path = os.path.join(cache, name + ".tif")
        if not os.path.exists(path):
            tiles = [url.format(f"n{n}w{w}") for n in (47, 48) for w in (120, 121, 122)]
            gdal.Warp(path, tiles, dstSRS="EPSG:26910", outputBounds=(CX - half, CY - half, CX + half, CY + half), xRes=res, yRes=res, resampleAlg="average")
        got[name] = (gdal.Open(path).ReadAsArray(), half, res)

    def at(e, n):
        out = None
        for name in ("wide", "mid"):
            a, half, res = got[name]
            z = bilinear(a, (e - CX + half) / res - .5, (CY + half - n) / res - .5)
            inside = (abs(e - CX) < half - 100) & (abs(n - CY) < half - 100)
            out = z if out is None else np.where(inside, z, out)
        return out
    return at


def bilinear(a, c, r):
    j, i = np.clip(np.floor(c).astype(int), 0, a.shape[1] - 2), np.clip(np.floor(r).astype(int), 0, a.shape[0] - 2)
    u, v = np.clip(c - j, 0, 1), np.clip(r - i, 0, 1)
    if a.ndim == 3:
        u, v = u[..., None], v[..., None]
    return (a[i, j] * (1 - u) + a[i, j + 1] * u) * (1 - v) + (a[i + 1, j] * (1 - u) + a[i + 1, j + 1] * u) * v


def photo(cache, name, x, y, side):
    """One square aerial picture. The service times out on big requests, so ask for 2,000 pixels at a time."""
    import urllib.parse
    import urllib.request

    from PIL import Image
    path = os.path.join(cache, name + ".jpg")
    if not os.path.exists(path):
        q = {"bbox": f"{CX + x},{CY + y},{CX + x + side},{CY + y + side}", "bboxSR": 26910, "imageSR": 26910, "size": "2000,2000", "format": "jpgpng", "bandIds": "0,1,2", "f": "image"}
        url = "https://imagery.nationalmap.gov/arcgis/rest/services/USGSNAIPImagery/ImageServer/exportImage?" + urllib.parse.urlencode(q)
        raw = urllib.request.urlopen(url, timeout=90).read()
        with open(path, "wb") as f:
            f.write(raw)
    return np.asarray(Image.open(path).convert("RGB")).astype(np.float32)


def mosaic(cache, key, n, half):
    side = 2 * half / n
    rows = [np.concatenate([photo(cache, f"{key}{i}{j}", -half + i * side, -half + j * side, side) for i in range(n)], 1) for j in range(n - 1, -1, -1)]
    return np.concatenate(rows, 0)


def textures(cache):
    """Pictures laid out by direction (across) and ring (up), with the blue haze of distance painted in."""
    from PIL import Image
    mid, wide = mosaic(cache, "m", 4, 14000), mosaic(cache, "x", 4, PHOTO)
    az0, d0 = rings()
    w, h = 4096, 1024
    for s, name in enumerate(NAMES):
        f = (s + (np.arange(w) + .5) / w) * SPOKES / SECTORS
        r = (1 - (np.arange(h) + .5) / h) * (RINGS - 1)
        F, Q = np.meshgrid(f, r)
        a, d = F * 2 * np.pi / SPOKES, bilinear(d0.astype(np.float32), Q, F)
        e, n = d * np.sin(a), d * np.cos(a)
        far = bilinear(wide, (e + PHOTO) / 24 - .5, (PHOTO - n) / 24 - .5)
        near = bilinear(mid, (e + 14000) / 3.5 - .5, (14000 - n) / 3.5 - .5)
        k = np.clip((13500 - np.maximum(abs(e), abs(n))) / 1500, 0, 1)[..., None]
        rgb = near * k + far * (1 - k)
        haze = (1 - np.exp(-d / HAZE))[..., None]
        rgb = rgb * (1 - haze) + np.array([158, 180, 208]) * haze
        Image.fromarray(np.clip(rgb, 0, 255).astype(np.uint8)).save(os.path.join(OUT, f"far_hills_{name}.jpg"), quality=88)


def eyes(at):
    """Every tee and green centre, at head height and 30 m up for ball cameras: east, north, height."""
    with open(os.path.join(ROOT, "course_data", "tees.json")) as f:
        spots = [(t["e"], t["n"]) for t in json.load(f)["tees"]]
    for p in ("holes_1_7", "holes_8_9"):
        with open(os.path.join(ROOT, "shapes", p + ".geojson")) as f:
            spots += [tuple(np.mean(g["geometry"]["coordinates"][0], 0)[:2]) for g in json.load(f)["features"] if g["properties"]["surface"] == "green"]
    return [(e, n, float(at(np.array(e), np.array(n))) + up) for e, n in spots for up in (1.7, 30)]


def geometry(at):
    az, d = rings()
    e, n = CX + d * np.sin(az)[:, None], CY + d * np.cos(az)[:, None]
    real = at(e, n)
    reach = d * np.maximum(abs(np.sin(az)), abs(np.cos(az)))[:, None]  # how far out on the square
    bent = real - d ** 2 / 2 / BEND
    # The first rings tuck under the terrain's edge, then rise to the real ground by 2.4 km.
    z = bent - np.interp(reach, [START, EDGE - 20, EDGE + 20, 2400], [25, 10, 5, 0])
    seen = np.zeros(d.shape, bool)
    look = np.r_[np.arange(100, 14000, 40), np.arange(14000, 97000, 200)]
    for ex, ey, ez in eyes(at):
        a = np.radians(np.arange(0, 361, 1.0))
        line = at(ex + np.outer(np.sin(a), look), ey + np.outer(np.cos(a), look)) - look ** 2 / 2 / BEND
        top = np.maximum.accumulate(np.degrees(np.arctan2(line - ez, look)), 1)
        dx, dy = e - ex, n - ey
        far = np.hypot(dx, dy)
        up = np.degrees(np.arctan2(real - far ** 2 / 2 / BEND - ez, far))
        i, j = np.round(np.degrees(np.arctan2(dx, dy)) % 360).astype(int), np.clip(np.searchsorted(look, far) - 1, 0, len(look) - 1)
        seen |= up > top[i, j] - .12
    keep = seen.copy()
    for ax, sh in ((0, 1), (0, -1), (1, 1), (1, -1)):  # one more cell all round, so no holes show
        keep |= np.roll(seen, sh, ax)
    keep[:, :9] = True
    keep[0] |= keep[-1]
    keep[-1] = keep[0]
    cell = keep[:-1, :-1] | keep[1:, :-1] | keep[:-1, 1:] | keep[1:, 1:]
    p = pulled_in(d)
    near = np.stack([CX + p * np.sin(az)[:, None] - WEST, CY + p * np.cos(az)[:, None] - SOUTH, EYE + (z - EYE) * p / d - ZERO], -1)
    return near, cell


def compare(at, v, cell):
    """How high the ridges stand from the course, in the model and in the USGS heights."""
    look = np.r_[np.arange(1800, 14000, 20), np.arange(14000, 95000, 100)]
    a = np.radians(np.arange(.25, 360, .5))
    for name, spot in (("middle", (CX, CY)), ("2 white", None), ("3 white", None), ("4 white", None), ("8 white", None), ("9 white", None)):
        if spot is None:
            h, s = name.split()
            with open(os.path.join(ROOT, "course_data", "tees.json")) as f:
                spot = next((t["e"], t["n"]) for t in json.load(f)["tees"] if t["hole"] == int(h) and t["set"] == s)
        ez = EYE if name == "middle" else float(at(np.array(spot[0]), np.array(spot[1]))) + 1.7
        real = np.degrees(np.arctan2(at(spot[0] + np.outer(np.sin(a), look), spot[1] + np.outer(np.cos(a), look)) - look ** 2 / 2 / BEND - ez, look)).max(1)
        used = np.zeros(v.shape[:2], bool)
        for i, j in ((0, 0), (1, 0), (0, 1), (1, 1)):
            used[i:SPOKES + i, j:RINGS - 1 + j] |= cell
        used[:, :9] = False
        dx, dy = v[..., 0] + WEST - spot[0], v[..., 1] + SOUTH - spot[1]
        up = np.where(used, np.degrees(np.arctan2(v[..., 2] + ZERO - ez, np.hypot(dx, dy))), -9)
        top = np.full(720, -9.0)
        np.maximum.at(top, (np.degrees(np.arctan2(dx, dy)) % 360 / .5).astype(int) % 720, up)
        off = abs(top - real)[top > -5]
        print(f"{name:8} skyline off by {np.median(off):.2f} deg at the middle, 95% within {np.percentile(off, 95):.2f}; real skyline up to {real.max():.1f} deg")
        if name == "4 white":
            k = (np.degrees(a) > 308) & (np.degrees(a) < 346)
            print(f"         toward the fairway, 308 to 346 degrees: mountains up to {real[k].max():.1f} deg, model up to {top[k].max():.1f}, off by {np.median(abs(top - real)[k]):.2f} at the middle")


def blender(path):
    import bpy
    from unittest.mock import patch
    from io_scene_fbx import export_fbx_bin, parse_fbx
    z = np.load(path)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    v, cell = z["v"], z["cell"]
    step = SPOKES // SECTORS
    total = 0
    for s, side in enumerate(NAMES):
        p = v[s * step:(s + 1) * step + 1]
        c = cell[s * step:(s + 1) * step]
        at = lambda i, j: i * RINGS + j
        i, j = np.nonzero(c)
        quads = np.stack([at(i, j), at(i + 1, j), at(i + 1, j + 1), at(i, j + 1)], 1)
        used, quads = np.unique(quads, return_inverse=True)
        quads = quads.reshape(-1, 4)
        pts = p.reshape(-1, 3)[used] * (-1, -1, 1)  # half a turn, as in tools/models.py
        m = bpy.data.meshes.new("FarHills_" + side)
        m.from_pydata(pts.tolist(), [], quads.tolist())
        m.polygons.foreach_set("use_smooth", [True] * len(quads))
        uv = np.stack([used // RINGS / step, used % RINGS / (RINGS - 1)], 1)[quads.ravel()]
        m.uv_layers.new(name="UVMap").data.foreach_set("uv", uv.ravel())
        mat = bpy.data.materials.new("far_hills_" + side)
        mat.use_nodes = True
        img = mat.node_tree.nodes.new("ShaderNodeTexImage")
        img.image = bpy.data.images.load(os.path.join(OUT, f"far_hills_{side}.jpg"))
        b = mat.node_tree.nodes["Principled BSDF"]
        mat.node_tree.links.new(img.outputs["Color"], b.inputs["Base Color"])
        b.inputs["Roughness"].default_value = 1
        m.materials.append(mat)
        o = bpy.data.objects.new("FarHills_" + side, m)
        bpy.context.scene.collection.objects.link(o)
        o.select_set(True)
        total += len(quads) * 2
        assert len(used) < 65000 and np.mean([q.normal.z for q in m.polygons]) > .5
    with patch.object(export_fbx_bin, "_gen_vid_path", lambda img, _: (os.path.basename(img.filepath_raw),) * 2):
        bpy.ops.export_scene.fbx(filepath=os.path.join(OUT, "FarHills.fbx"), use_selection=True, object_types={"MESH"}, axis_forward="-Z", axis_up="Y", bake_space_transform=True,
                                 apply_scale_options="FBX_SCALE_ALL", mesh_smooth_type="OFF", bake_anim=False, use_metadata=False, path_mode="STRIP", add_leaf_bones=False)
    raw = open(os.path.join(OUT, "FarHills.fbx"), "rb").read()
    assert b"/Users/" not in raw and b"/tmp/" not in raw
    # Read the file back and flip X, as Unity does: every point must be where it was planned.
    root, _ = parse_fbx.parse(os.path.join(OUT, "FarHills.fbx"))
    top = {e.id: e for e in root.elems}
    unit = next(p.props[4] for p in top[b"GlobalSettings"].elems[1].elems if p.props[0] == b"UnitScaleFactor") / 100
    got = [np.array(next(c for c in e.elems if c.id == b"Vertices").props[0]).reshape(-1, 3) * unit * (-1, 1, 1) for e in top[b"Objects"].elems if e.id == b"Geometry"]
    plan = {tuple(np.round(q, 0)) for q in v[..., [0, 2, 1]].reshape(-1, 3)}
    lost = np.mean([tuple(q) not in plan for q in np.round(np.concatenate(got), 0)])
    assert len(got) == SECTORS and lost < .01, (len(got), lost)  # a few land on the other side of a rounding step
    print("FarHills", total, "triangles, read back in place, largest part", max(map(len, got)), "points")


def main():
    if "bpy" in sys.modules or sys.argv[0].endswith("Blender"):
        return blender(sys.argv[sys.argv.index("--") + 1])
    import argparse
    import subprocess
    import tempfile
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--cache", default=os.path.join(ROOT, "survey", "far_hills"))
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--blender", default="/Applications/Blender.app/Contents/MacOS/Blender")
    a = ap.parse_args()
    os.makedirs(a.cache, exist_ok=True)
    os.makedirs(OUT, exist_ok=True)
    at = heights(a.cache)
    v, cell = geometry(at)
    compare(at, v, cell)
    if a.check:
        return
    textures(a.cache)
    with tempfile.TemporaryDirectory() as tmp:
        path = os.path.join(tmp, "g.npz")
        np.savez(path, v=v, cell=cell)
        r = subprocess.run([a.blender, "-b", "--factory-startup", "--python-exit-code", "1", "--python", os.path.abspath(__file__), "--", path], capture_output=True, text=True)
        print("\n".join(x for x in r.stdout.splitlines() if "triangles" in x) or r.stdout[-1500:] + r.stderr[-1500:])


if __name__ == "__main__":
    main()
