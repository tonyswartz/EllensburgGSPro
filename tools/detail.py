#!/usr/bin/env python3
"""Make one seamless 0.25 m ground patch for a group of holes, sharp enough to keep the bunkers.

    python3 tools/detail.py [--holes 8,9] [--survey survey]

The usual 1 m ground model smooths bunker floors and lips by up to 20 cm. This patch is fitted to the raw
lidar points, falls back to the 1 m model where there are none and on the water and its banks (brush there
makes the fine fit rough, except where a path meets a bridge), and fades into the
1 m model over its outer 6 m, so it can replace that area of a terrain without leaving a step.
Writes handoff/ground_<holes>.zip (ground_course.zip for all nine; allow a few minutes), holding one .asc grid in NAVD88 metres, EPSG:26910.
"""
import argparse
import multiprocessing
import os

os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")  # one thread per worker, or the workers fight over the processor
import zipfile

import numpy as np
from osgeo import gdal, ogr, osr

import ground
import shapes
import terrain

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CELL, FADE, TILE, BANK = 0.25, 6.0, 40, 4.0


def tile(job):
    laz, w, s, e, n = job
    xs, ys = np.arange(w + CELL / 2, e, CELL), np.arange(n - CELL / 2, s, -CELL)
    X, Y = np.meshgrid(xs, ys)
    points = np.atleast_2d(ground.ground_points(laz, (w, s, e, n)))
    if points.size < 60:
        return w, n, np.full(X.shape, np.nan)
    return w, n, ground.fit(points, np.c_[X.ravel(), Y.ravel()])[0].reshape(X.shape)


def blur(a, k):
    """Mean over a (2k+1) square, edges padded."""
    for axis in (0, 1):
        p = np.pad(a, [(k + 1, k) if i == axis else (0, 0) for i in (0, 1)], mode="edge")
        c = np.cumsum(p, axis=axis)
        a = (np.take(c, range(2 * k + 1, c.shape[axis]), axis) - np.take(c, range(c.shape[axis] - 2 * k - 1), axis)) / (2 * k + 1)
    return a


def covered(shape, w, n, rows, cols):
    """True for every cell whose middle is inside the shape."""
    grid = gdal.GetDriverByName("MEM").Create("", cols, rows, 1, gdal.GDT_Byte)
    grid.SetGeoTransform((w, CELL, 0, n, 0, -CELL))
    srs = osr.SpatialReference()
    srs.ImportFromEPSG(26910)
    grid.SetProjection(srs.ExportToWkt())
    src = (ogr.GetDriverByName("MEM") or ogr.GetDriverByName("Memory")).CreateDataSource("s")
    layer = src.CreateLayer("s", srs)
    f = ogr.Feature(layer.GetLayerDefn())
    f.SetGeometry(shape)
    layer.CreateFeature(f)
    gdal.RasterizeLayer(grid, [1], layer, burn_values=[1])
    return grid.ReadAsArray() > 0


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--holes", default="8,9")
    ap.add_argument("--survey", default=os.path.join(ROOT, "survey"))
    a = ap.parse_args()
    x, y, size = terrain.centre()
    play = shapes.layers(size, {int(h) for h in a.holes.split(",")})
    box = shapes.joined([g for k in ("fairway", "tee", "green", "bunker") for g in play[k]]).GetEnvelope()
    margin = 15
    w, e = int(box[0]) - margin, int(box[1]) + margin + 1
    s, n = int(box[2]) - margin, int(box[3]) + margin + 1
    laz = os.path.join(a.survey, "lidar_WA_EasternCascades_1_2019.laz")
    jobs = [(laz, i, j, min(i + TILE, e), min(j + TILE, n)) for i in range(w, e, TILE) for j in range(s, n, TILE)]
    rows, cols = int((n - s) / CELL), int((e - w) / CELL)
    fine = np.full((rows, cols), np.nan)
    with multiprocessing.get_context("spawn").Pool(min(8, os.cpu_count())) as pool:
        for tw, tn, z in pool.imap_unordered(tile, jobs):
            r, c = int((n - tn) / CELL), int((tw - w) / CELL)
            fine[r:r + z.shape[0], c:c + z.shape[1]] = z
    model = terrain.model(a.survey, x, y)
    coarse = gdal.Warp("", model, format="MEM", outputBounds=(w, s, e, n), width=cols, height=rows, resampleAlg="bilinear").ReadAsArray().astype(float)
    have = np.isfinite(fine) & ~covered(shapes.joined(play["water"]).Buffer(BANK).Difference(shapes.joined(play["path"]).Buffer(1.5)), w, n, rows, cols)
    extra = np.where(have, fine - coarse, 0.0)
    extra = np.where(have, extra, blur(extra, 6))
    r, c = np.mgrid[0:rows, 0:cols]
    edge = np.minimum(np.minimum(r, rows - 1 - r), np.minimum(c, cols - 1 - c)) * CELL
    out = coarse + extra * np.clip(edge / FADE, 0, 1)
    label = "course" if len(set(a.holes.split(","))) == 9 else a.holes.replace(",", "_")
    name = f"ground_{label}.asc"
    text = [f"ncols {cols}", f"nrows {rows}", f"xllcorner {w}", f"yllcorner {s}", f"cellsize {CELL}", "NODATA_value -9999"]
    text += [" ".join(f"{v:.3f}" for v in row) for row in out]
    path = os.path.join(ROOT, "handoff", f"ground_{label}.zip")
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        z.writestr(name, "\n".join(text) + "\n")
    print(f"wrote {path}, {os.path.getsize(path) / 1e6:.1f} MB: {cols} x {rows} cells, E {w} to {e}, N {s} to {n}, "
          f"{have.mean():.0%} from raw points, empty {np.isnan(out).sum()}, steepest step between cells {max(np.abs(np.diff(out, axis=0)).max(), np.abs(np.diff(out, axis=1)).max()):.2f} m")


if __name__ == "__main__":
    main()
