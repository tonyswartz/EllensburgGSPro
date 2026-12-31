#!/usr/bin/env python3
"""Make the ground mesh, a Unity heightmap and an aerial picture of the whole square.

    python3 tools/terrain.py [--size 1400] [--step 2]

Writes handoff/terrain_<size>m.zip. The square is centred on course_data/frame.json.
Ground is the public USGS 1 m model made from the same November 2019 lidar as everything else here.
The mesh is only for lining shapes up in Blender: OPCD supplies the terrain the course is built on.
"""
import argparse
import json
import os
import subprocess
import tempfile
import zipfile

import numpy as np
from osgeo import gdal, osr

gdal.UseExceptions()
osr.UseExceptions()
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TILE = "/vsicurl/https://prd-tnm.s3.amazonaws.com/StagedProducts/Elevation/1m/Projects/WA_EasternCascades_2019_B19/TIFF/USGS_1M_10_{}_WA_EasternCascades_2019_B19.tif"
TILES = ("x67y521", "x67y522", "x68y521", "x68y522")
PHOTO_SHIFT = (0.65, -0.45)  # moves the 2023 photo onto the lidar, see data/SOURCES.md


def centre():
    f = json.load(open(os.path.join(ROOT, "course_data", "frame.json")))["square"]
    wgs, utm = osr.SpatialReference(), osr.SpatialReference()
    wgs.ImportFromEPSG(4326)
    wgs.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER)
    utm.ImportFromEPSG(26910)
    x, y, _ = osr.CoordinateTransformation(wgs, utm).TransformPoint(f["center_lon"], f["center_lat"])
    return x, y, f["size_m"]


def model(survey, x, y):
    path = os.path.join(survey, "usgs_1m_ground.tif")
    if not os.path.exists(path):
        gdal.Warp(path, [TILE.format(t) for t in TILES], outputBounds=(x - 1300, y - 1300, x + 1300, y + 1300), xRes=1, yRes=1, resampleAlg="bilinear")
    return path


def sample(path, west, south, size, count):
    """Heights at count x count points, the first and last exactly on the square's edges. Row 0 is north."""
    step = size / (count - 1)
    h = step / 2
    d = gdal.Warp("", path, format="MEM", outputBounds=(west - h, south - h, west + size + h, south + size + h), width=count, height=count, resampleAlg="bilinear")
    return d.ReadAsArray().astype(float)


def check(survey, path):
    """Compare the 1 m model with raw lidar ground points inside the course."""
    with tempfile.TemporaryDirectory() as tmp:
        out = os.path.join(tmp, "p.csv")
        steps = [os.path.join(survey, "lidar_WA_EasternCascades_1_2019.laz"), {"type": "filters.range", "limits": "Classification[2:2]"},
                 {"type": "filters.crop", "bounds": "([680250,680950],[5209750,5210680])"}, {"type": "filters.decimation", "step": 40},
                 {"type": "writers.text", "filename": out, "format": "csv", "order": "X:2,Y:2,Z:3", "keep_unspecified": False}]
        subprocess.run(["pdal", "pipeline", "--stdin"], input=json.dumps(steps), text=True, check=True, capture_output=True)
        p = np.loadtxt(out, delimiter=",", skiprows=1)
    d = gdal.Open(path)
    g, a = d.GetGeoTransform(), d.ReadAsArray().astype(float)
    fx, fy = (p[:, 0] - g[0]) / g[1] - 0.5, (p[:, 1] - g[3]) / g[5] - 0.5
    i, j = np.floor(fy).astype(int), np.floor(fx).astype(int)
    u, v = fx - j, fy - i
    z = (a[i, j] * (1 - u) + a[i, j + 1] * u) * (1 - v) + (a[i + 1, j] * (1 - u) + a[i + 1, j + 1] * u) * v
    e = p[:, 2] - z
    print(f"{len(p)} raw ground points on the course against the 1 m model: median {np.median(e) * 100:+.1f} cm, "
          f"68% within {np.percentile(abs(e), 68) * 100:.1f} cm, 95% within {np.percentile(abs(e), 95) * 100:.1f} cm")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--survey", default=os.path.join(ROOT, "survey"))
    ap.add_argument("--size", type=int, help="metres, default from frame.json")
    ap.add_argument("--step", type=float, default=2.0)
    a = ap.parse_args()
    x, y, size = centre()
    a.size = a.size or size
    west, south, size = x - a.size / 2, y - a.size / 2, a.size
    path = model(a.survey, x, y)
    check(a.survey, path)
    out = os.path.join(ROOT, "handoff", f"terrain_{size}m.zip")
    n = int(round(size / a.step)) + 1
    z = sample(path, west, south, size, n)
    base = float(np.floor(z.min()))
    with tempfile.TemporaryDirectory() as tmp:
        # Blender's default OBJ import turns (x, y, z) into (x, -z, y). These values come out as
        # X = -(metres east of the square's west edge), Y = -(metres north of its south edge), Z = height above base.
        ax = np.linspace(0, size, n)
        with open(os.path.join(tmp, "ground.obj"), "w") as f:
            f.write(f"# Ellensburg, {size} m square, {a.step:g} m grid. Height 0 is {base:g} m NAVD88.\no ground\n")
            for r in range(n):
                north = size - ax[r]
                f.write("".join(f"v {-e:.2f} {h - base:.3f} {north:.2f}\n" for e, h in zip(ax, z[r])))
            for r in range(n - 1):
                k = r * n + 1
                f.write("".join(f"f {k + c} {k + c + n} {k + c + n + 1} {k + c + 1}\n" for c in range(n - 1)))
        m = 1025
        t = sample(path, west, south, size, m)
        top = float(np.ceil(t.max() - base))
        np.round((t[::-1] - base) / top * 65535).clip(0, 65535).astype("<u2").tofile(os.path.join(tmp, "heightmap_1025.raw"))
        parts = [os.path.join(a.survey, f) for f in sorted(os.listdir(a.survey)) if f.startswith("naip_2023")]
        w, s = west - PHOTO_SHIFT[0], south - PHOTO_SHIFT[1]
        img = gdal.Warp("", parts, format="MEM", dstSRS="EPSG:26910", outputBounds=(w, s, w + size, s + size), xRes=0.5, yRes=0.5, resampleAlg="cubic", srcNodata=0)
        gdal.Translate(os.path.join(tmp, "aerial_2023.jpg"), img, format="JPEG", bandList=[1, 2, 3], creationOptions=["QUALITY=88"])
        note = {"square": {"west": round(west, 2), "south": round(south, 2), "size_m": size, "crs": "EPSG:26910"}, "height_zero_navd88_m": base,
                "ground.obj": f"{n} x {n} points, {a.step:g} m apart. After Blender's default OBJ import: X = -(m east of the west edge), Y = -(m north of the south edge), Z up.",
                "heightmap_1025.raw": f"Unity RAW import: 16 bit, 1025 x 1025, Windows byte order, first row is south, no vertical flip. Terrain size {size} x {size}, height {top:g} m.",
                "aerial_2023.jpg": "USDA NAIP, July 2023, 0.5 m per pixel, north up, shifted onto the lidar.",
                "status": "Heights checked against raw lidar. Not yet opened in Blender or Unity."}
        json.dump(note, open(os.path.join(tmp, "READ_ME.json"), "w"), indent=1)
        with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as zf:
            for name in ("READ_ME.json", "ground.obj", "heightmap_1025.raw", "aerial_2023.jpg"):
                zf.write(os.path.join(tmp, name), name)
    print(f"wrote {out}, {os.path.getsize(out) / 1e6:.1f} MB; heights {z.min():.1f} to {z.max():.1f} m, empty cells {np.isnan(z).sum()}")


if __name__ == "__main__":
    main()
