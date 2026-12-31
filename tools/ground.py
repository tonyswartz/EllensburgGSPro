#!/usr/bin/env python3
"""Fit 0.25 m height grids to the raw lidar ground points, check them, and pick pins.

    python3 tools/ground.py [--survey survey]

Every tenth ground point is kept out of the fit and used only to check it.
Writes handoff/greens/*.asc (heights in NAVD88 metres, EPSG:26910) and course_data/pins.json.
"""
import argparse
import glob
import json
import multiprocessing
import os
import re
import subprocess
import tempfile

import numpy as np
from osgeo import ogr

ogr.UseExceptions()
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CELL, REACH = 0.25, 0.9
PAD = 8  # metres of ground kept around each green or bunker


def shapes():
    out = {}
    for path in sorted(glob.glob(os.path.join(ROOT, "shapes", "*.geojson"))):
        for f in json.load(open(path))["features"]:
            out[f["properties"]["name"]] = (f["properties"]["surface"], ogr.CreateGeometryFromJson(json.dumps(f["geometry"])))
    return out


def areas(items):
    """One box per green with the bunkers beside it, and one per group of other bunkers."""
    boxes = []
    for name, (kind, g) in sorted(items.items(), key=lambda i: (i[1][0] != "green", i[0])):
        if kind not in ("green", "bunker"):
            continue
        x0, x1, y0, y1 = g.GetEnvelope()
        for b in boxes:
            if g.Distance(b["shape"]) < (12 if b["name"].startswith("green") or b["name"] == "practice_green" else 14):
                b["box"] = [min(b["box"][0], x0), min(b["box"][1], y0), max(b["box"][2], x1), max(b["box"][3], y1)]
                if kind == "bunker" and b["name"].startswith("bunkers"):
                    b["shape"] = b["shape"].Union(g)
                break
        else:
            label = name.replace(" ", "_") if kind == "green" else "bunkers_" + name.replace(" ", "_")
            boxes.append({"name": label, "shape": g.Clone(), "box": [x0, y0, x1, y1]})
    return {b["name"]: tuple(int(np.floor(v - PAD)) if i < 2 else int(np.ceil(v + PAD)) for i, v in enumerate(b["box"])) for b in boxes}


def ground_points(laz, box):
    w, s, e, n = box
    with tempfile.TemporaryDirectory() as tmp:
        out = os.path.join(tmp, "p.csv")
        steps = [laz, {"type": "filters.crop", "bounds": f"([{w - 2},{e + 2}],[{s - 2},{n + 2}])"},
                 {"type": "filters.range", "limits": "Classification[2:2]"},
                 {"type": "writers.text", "filename": out, "format": "csv", "order": "X:3,Y:3,Z:3", "keep_unspecified": False}]
        subprocess.run(["pdal", "pipeline", "--stdin"], input=json.dumps(steps), text=True, check=True, capture_output=True)
        return np.loadtxt(out, delimiter=",", skiprows=1)


def fit(points, at):
    """Weighted local plane at each position in `at`; NaN where fewer than 6 points are near."""
    order = np.lexsort((points[:, 1], np.floor(points[:, 0])))
    p = points[order]
    col = np.floor(p[:, 0]).astype(int)
    first = {c: (np.searchsorted(col, c), np.searchsorted(col, c, "right")) for c in range(col.min(), col.max() + 1)}
    z, gx, gy = (np.full(len(at), np.nan) for _ in range(3))
    for i, (x, y) in enumerate(at):
        near = []
        for c in range(int(np.floor(x - REACH)), int(np.floor(x + REACH)) + 1):
            if c in first:
                a, b = first[c]
                near.append(p[a + np.searchsorted(p[a:b, 1], y - REACH):a + np.searchsorted(p[a:b, 1], y + REACH)])
        q = np.concatenate(near) if near else p[:0]
        d = np.hypot(q[:, 0] - x, q[:, 1] - y)
        q, d = q[d < REACH], d[d < REACH]
        if len(q) < 6:
            continue
        m = np.c_[np.ones(len(q)), q[:, 0] - x, q[:, 1] - y]
        w = np.exp(-(d / 0.45) ** 2)
        for _ in range(2):
            k = np.linalg.lstsq(m * np.sqrt(w)[:, None], q[:, 2] * np.sqrt(w), rcond=None)[0]
            r = np.abs(q[:, 2] - m @ k)
            w = np.where(r > 0.08, w * 0.1, w)
        z[i], gx[i], gy[i] = k
    return z, gx, gy


def work(job):
    name, box, laz, out = job
    items = shapes()
    w, s, e, n = box
    log, pins = [], []
    pts = ground_points(laz, box)
    held = np.arange(len(pts)) % 10 == 0
    xs, ys = np.arange(w + CELL / 2, e, CELL), np.arange(n - CELL / 2, s, -CELL)
    X, Y = np.meshgrid(xs, ys)
    at = np.c_[X.ravel(), Y.ravel()]
    z, gx, gy = fit(pts[~held], at)
    test = pts[held]
    test = test[(test[:, 0] > w) & (test[:, 0] < e) & (test[:, 1] > s) & (test[:, 1] < n)]
    err = test[:, 2] - fit(pts[~held], test[:, :2])[0]
    ok = ~np.isnan(err)
    log.append(f"{name}: {len(pts)} ground points, {ok.sum()} held out: median {np.median(err[ok]) * 100:+.1f} cm, "
               f"68% within {np.percentile(np.abs(err[ok]), 68) * 100:.1f} cm, 95% within {np.percentile(np.abs(err[ok]), 95) * 100:.1f} cm; "
               f"empty cells {np.isnan(z).mean():.1%}")
    grid = np.where(np.isnan(z), -9999, z).reshape(X.shape)
    np.savetxt(os.path.join(out, name + ".asc"), grid, fmt="%.3f", comments="",
               header=f"ncols {len(xs)}\nnrows {len(ys)}\nxllcorner {w}\nyllcorner {s}\ncellsize {CELL}\nNODATA_value -9999")

    def within(g, m):
        a, b, c, d = g.GetEnvelope()
        return np.array([a - m <= x <= b + m and c - m <= y <= d + m and g.Contains(ogr.CreateGeometryFromWkt(f"POINT({x} {y})")) for x, y in at])

    for label, (kind, g) in items.items():
        env = g.GetEnvelope()
        if kind not in ("green", "bunker") or not (w <= env[0] and env[1] <= e and s <= env[2] and env[3] <= n):
            continue
        inside = within(g, 0)
        if kind == "bunker":
            rim = within(g.Buffer(1.5).Difference(g.Buffer(0.7)), 0)
            log.append(f"   bunker {label}: floor {np.nanmedian(z[rim]) - np.nanpercentile(z[inside], 10):.2f} m below the turf around it")
            continue
        slope = np.hypot(gx, gy) * 100
        log.append(f"   {label}: height range {np.nanmax(z[inside]) - np.nanmin(z[inside]):.2f} m, slope median {np.nanmedian(slope[inside]):.1f}%, "
                   f"steepest tenth over {np.nanpercentile(slope[inside], 90):.1f}%, empty cells on it {np.isnan(z[inside]).sum()}")
        if not label.startswith("green"):
            continue
        good = within(g.Buffer(-3.0), 0) & ~np.isnan(z)
        c = g.Centroid()
        for spot, sx, sy in (("a", -1, 1), ("b", 1, 1), ("c", -1, -1), ("d", 1, -1)):
            here = good & ((at[:, 0] - c.GetX()) * sx > 1) & ((at[:, 1] - c.GetY()) * sy > 1)
            near = [np.nanmax(slope[np.hypot(at[:, 0] - x, at[:, 1] - y) < 1.0]) for x, y in at[here]]
            i = np.flatnonzero(here)[int(np.argmin(near))]
            pins.append({"green": int(label.split()[1]), "pin": spot, "e": round(float(at[i, 0]), 2), "n": round(float(at[i, 1]), 2),
                         "height": round(float(z[i]), 3), "slope_pct": round(float(min(near)), 1)})
    return "\n".join(log), pins


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("--survey", default=os.path.join(ROOT, "survey"))
    laz = os.path.join(a.parse_args().survey, "lidar_WA_EasternCascades_1_2019.laz")
    out = os.path.join(ROOT, "handoff", "greens")
    os.makedirs(out, exist_ok=True)
    jobs = [(name, box, laz, out) for name, box in areas(shapes()).items()]
    pins = []
    with multiprocessing.get_context("spawn").Pool(min(6, os.cpu_count())) as pool:
        for text, found in pool.imap(work, jobs):
            print(text)
            pins += found
    pins.sort(key=lambda p: (p["green"], p["pin"]))
    note = "Estimates. One per quarter of the green, at the flattest spot at least 3 m from the edge. slope_pct is the steepest reading within 1 m. The club's real pins are not known."
    text = json.dumps({"crs": "EPSG:26910 metres, NAVD88 heights", "note": note, "pins": pins}, indent=1)
    text = re.sub(r"\{\s+(\"green\"[^}]*?)\s+\}", lambda m: "{" + re.sub(r"\s+", " ", m.group(1)) + "}", text)
    open(os.path.join(ROOT, "course_data/pins.json"), "w").write(text + "\n")


if __name__ == "__main__":
    main()
