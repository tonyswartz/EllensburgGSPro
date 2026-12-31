#!/usr/bin/env python3
"""Fit the bank around the first-tee buildings at 0.25 m, with the cart bays cut in.

    python3 tools/clubhouse_ground.py [--survey survey]

handoff/ground_course.zip stops at 680264 E, partway through the two-story clubhouse. West of that line the
ground came from the smoother 1 m model. This fits the same raw November 2019 ground points as the course grid.
Every tenth point is kept out of the fit to check it. Writes handoff/ground_clubhouse.asc
(NAVD88 metres, EPSG:26910). The outer 3 m blend into the course grid, or into the 1 m model west of it.
Ground under the buildings is filled in from the sides and is not measured.
"""
import argparse
import csv
import os
import tempfile
import zipfile

import numpy as np
from osgeo import gdal

from ground import CELL, ROOT, fit, ground_points

gdal.UseExceptions()
BOX = 680212, 5209996, 680296, 5210068  # west, south, east, north
BLEND = 3.0


def surface(path):
    d = gdal.Open(path)
    g, a = d.GetGeoTransform(), d.ReadAsArray().astype(float)

    def at(x, y):
        fx, fy = (x - g[0]) / g[1] - .5, (y - g[3]) / g[5] - .5
        j, i = (np.clip(np.floor(v).astype(int), 0, n - 2) for v, n in ((fx, a.shape[1]), (fy, a.shape[0])))
        u, v = np.clip(fx - j, 0, 1), np.clip(fy - i, 0, 1)
        return (a[i, j] * (1 - u) + a[i, j + 1] * u) * (1 - v) + (a[i + 1, j] * (1 - u) + a[i + 1, j + 1] * u) * v
    return at, g[0]


def bays():
    with open(os.path.join(ROOT, "models", "teal_bays.csv")) as f:
        rows = list(csv.DictReader(f))
    return np.array([(float(r["easting_m"]), float(r["northing_m"])) for r in rows]), float(rows[0]["terrain_navd88_m"])


def inside(poly, x, y):
    out = np.ones(np.shape(x), bool)
    (ax, ay), (bx, by) = poly[1] - poly[0], poly[2] - poly[1]
    turn = np.sign(ax * by - ay * bx)
    for a, b in zip(poly, np.roll(poly, -1, 0)):
        out &= turn * ((b[0] - a[0]) * (y - a[1]) - (b[1] - a[1]) * (x - a[0])) >= 0
    return out


def report(name, e):
    print(f"{name}: median {np.median(e) * 100:+.1f} cm, 95% within {np.percentile(abs(e), 95) * 100:.1f} cm, worst {abs(e).max() * 100:.0f} cm")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--survey", default=os.path.join(ROOT, "survey"))
    survey = ap.parse_args().survey
    w, s, e, n = BOX
    pts = ground_points(os.path.join(survey, "lidar_WA_EasternCascades_1_2019.laz"), BOX)
    held = np.arange(len(pts)) % 10 == 0
    xs, ys = np.arange(w + CELL / 2, e, CELL), np.arange(n - CELL / 2, s, -CELL)
    X, Y = np.meshgrid(xs, ys)
    z = fit(pts[~held], np.c_[X.ravel(), Y.ravel()])[0].reshape(X.shape)
    filled = np.isnan(z)
    mem = gdal.GetDriverByName("MEM").Create("", len(xs), len(ys), 1, gdal.GDT_Float32)
    band = mem.GetRasterBand(1)
    band.WriteArray(np.where(filled, -9999, z))
    band.SetNoDataValue(-9999)
    gdal.FillNodata(band, None, 120, 2)
    z = np.where(filled, band.ReadAsArray(), z)
    smooth, _ = surface(os.path.join(survey, "usgs_1m_ground.tif"))
    with tempfile.TemporaryDirectory() as tmp:
        zipfile.ZipFile(os.path.join(ROOT, "handoff", "ground_course.zip")).extract("ground_course.asc", tmp)
        course, edge = surface(os.path.join(tmp, "ground_course.asc"))
        around = np.where(X > edge + CELL, course(X, Y), smooth(X, Y))
        rim = np.minimum.reduce([X - w, e - X, Y - s, n - Y])
        k = np.clip(rim / BLEND, 0, 1)
        z = z * k + around * (1 - k)
        poly, floor = bays()
        z[inside(poly, X, Y)] = floor
        path = os.path.join(ROOT, "handoff", "ground_clubhouse.asc")
        np.savetxt(path, z, fmt="%.3f", comments="", header=f"ncols {len(xs)}\nnrows {len(ys)}\nxllcorner {w}\nyllcorner {s}\ncellsize {CELL}\nNODATA_value -9999")
        patch, _ = surface(path)
        q = pts[held]
        near = np.minimum.reduce([q[:, 0] - w, e - q[:, 0], q[:, 1] - s, n - q[:, 1]]) > BLEND
        mid = poly.mean(0)
        near &= ~inside(mid + (poly - mid) * 1.3, q[:, 0], q[:, 1])
        q = q[near]
        print(f"{len(q)} held-out ground points, cart bays left out; {filled.mean():.0%} of cells filled in under buildings")
        report("this patch", q[:, 2] - patch(q[:, 0], q[:, 1]))
        old = q[q[:, 0] < edge]
        report("1 m model west of the course grid", old[:, 2] - smooth(old[:, 0], old[:, 1]))
        report("this patch, same points", old[:, 2] - patch(old[:, 0], old[:, 1]))


if __name__ == "__main__":
    main()
