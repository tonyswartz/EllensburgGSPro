#!/usr/bin/env python3
"""Find buildings, the canal bridges' deck heights and the roadside power line on and around the course.

    python3 tools/buildings.py [--survey survey]

Writes handoff/surroundings.json. Buildings are smooth surfaces over 2.2 m tall that lidar can't pass through.
"""
import argparse
import glob
import json
import os
import re
import subprocess
import tempfile

import numpy as np
from osgeo import gdal, ogr

gdal.UseExceptions()
ogr.UseExceptions()
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
W, S, E, N = 680020, 5209480, 681120, 5210830
R = 0.5
ROAD_LINE = ((680152.0, 5210033.0), (680865.0, 5209492.0))  # rough ends of the wires beside Thorp Highway

# Built after the 2019 survey, so traced by eye from the 2023 photo (photo position already moved onto the lidar).
NEWER = [("white barn", [[680243, 5209897], [680255, 5209887], [680236, 5209865], [680224, 5209873]]),
         ("teal barn", [[680256, 5209883], [680266, 5209873], [680253, 5209856], [680241, 5209865]]),
         ("long greenhouse, north", [[680636, 5209723], [680657, 5209703], [680651, 5209697], [680630, 5209717]]),
         ("small greenhouse", [[680663, 5209699], [680671, 5209690], [680667, 5209686], [680655, 5209694]]),
         ("long greenhouse, south", [[680654, 5209693], [680677, 5209674], [680672, 5209667], [680648, 5209686]]),
         ("white trailer by the hole 3 tees", [[680596.5, 5210114], [680605.5, 5210118.5], [680607.5, 5210115], [680598.5, 5210110.5]]),
         ("white shed north of the canal, in the lidar at about 2.2 m but under the size limit", [[680301, 5210417], [680306, 5210421], [680321, 5210404], [680316, 5210401]])]


def near(a, k):
    return sum(np.roll(np.roll(a, i, 0), j, 1) for i in range(-k, k + 1) for j in range(-k, k + 1))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--survey", default=os.path.join(ROOT, "survey"))
    survey = ap.parse_args().survey
    with tempfile.TemporaryDirectory() as tmp:
        f = os.path.join(tmp, "p.csv")
        steps = [os.path.join(survey, "lidar_WA_EasternCascades_1_2019.laz"), {"type": "filters.crop", "bounds": f"([{W},{E}],[{S},{N}])"},
                 {"type": "filters.range", "limits": "Classification[1:2],Classification[17:17],Classification[20:20]"},
                 {"type": "writers.text", "filename": f, "format": "csv", "order": "X:2,Y:2,Z:2,Classification:0,NumberOfReturns:0", "keep_unspecified": False}]
        subprocess.run(["pdal", "pipeline", "--stdin"], input=json.dumps(steps), text=True, check=True, capture_output=True)
        p = np.loadtxt(f, delimiter=",", skiprows=1)
    rows, cols = int((N - S) / R), int((E - W) / R)
    i, j = np.clip(((N - p[:, 1]) / R).astype(int), 0, rows - 1), np.clip(((p[:, 0] - W) / R).astype(int), 0, cols - 1)
    g = p[:, 3] == 2
    zs, ct = np.zeros((rows, cols)), np.zeros((rows, cols))
    np.add.at(zs, (i[g], j[g]), p[g, 2])
    np.add.at(ct, (i[g], j[g]), 1)
    for _ in range(200):
        if (ct > 0).all():
            break
        a, b = sum(np.roll(zs, s, x) for s in (-1, 1) for x in (0, 1)), sum(np.roll(ct, s, x) for s in (-1, 1) for x in (0, 1))
        m = (ct == 0) & (b > 0)
        zs[m], ct[m] = a[m] / b[m], 1
    h = p[:, 2] - (zs / np.maximum(ct, 1))[i, j]
    up = ~g & (h > 2.2) & (h < 14)
    n1, hz, hz2, single = (np.zeros((rows, cols)) for _ in range(4))
    for arr, v in ((n1, 1.0), (hz, h[up]), (hz2, h[up] ** 2), (single, (p[up, 4] == 1).astype(float))):
        np.add.at(arr, (i[up], j[up]), v)
    c = near(n1, 1)
    spread = np.sqrt(np.maximum(near(hz2, 1) / np.maximum(c, 1) - (near(hz, 1) / np.maximum(c, 1)) ** 2, 0))
    parts = [os.path.join(survey, x) for x in sorted(os.listdir(survey)) if x.startswith("naip_2023")]
    img = gdal.Warp("", parts, format="MEM", dstSRS="EPSG:26910", outputBounds=(W - 0.65, S + 0.45, E - 0.65, N + 0.45), xRes=R, yRes=R).ReadAsArray().astype(float)
    ndvi = (img[3] - img[0]) / (img[3] + img[0] + 1)
    one = near(single, 2) / np.maximum(near(n1, 2), 1)
    grey = (one > 0.8) & (spread < 0.6) & (ndvi[:rows, :cols] < 0.15)
    painted = (one > 0.96) & (spread < 0.45)  # teal and dark roofs look green to the near-infrared test
    flat = (c >= 12) & (grey | painted)
    flat = near(flat, 1) >= 5
    seen, found = np.zeros_like(flat), []
    for a0, b0 in zip(*np.nonzero(flat)):
        if seen[a0, b0]:
            continue
        stack, cells = [(a0, b0)], []
        seen[a0, b0] = True
        while stack:
            a, b = stack.pop()
            cells.append((a, b))
            for x, y in ((a - 1, b), (a + 1, b), (a, b - 1), (a, b + 1)):
                if 0 <= x < rows and 0 <= y < cols and flat[x, y] and not seen[x, y]:
                    seen[x, y] = True
                    stack.append((x, y))
        if len(cells) * R * R < 25:
            continue
        q = np.array(cells, float)
        xy = np.c_[W + (q[:, 1] + 0.5) * R, N - (q[:, 0] + 0.5) * R]
        best = None
        for t in np.radians(np.arange(0, 90, 1)):  # smallest rectangle that holds it
            rot = xy @ np.array([[np.cos(t), -np.sin(t)], [np.sin(t), np.cos(t)]])
            lo, hi = np.percentile(rot, 1, 0) - R / 2, np.percentile(rot, 99, 0) + R / 2
            if best is None or np.prod(hi - lo) < best[0]:
                best = (np.prod(hi - lo), t, lo, hi)
        _, t, lo, hi = best
        corners = np.array([[lo[0], lo[1]], [hi[0], lo[1]], [hi[0], hi[1]], [lo[0], hi[1]]]) @ np.array([[np.cos(t), np.sin(t)], [-np.sin(t), np.cos(t)]])
        fill = len(cells) * R * R / best[0]
        if fill < (0.3 if len(cells) * R * R > 150 else 0.5) or min(hi - lo) < 3:
            continue
        mask = np.zeros_like(flat)
        mask[q[:, 0].astype(int), q[:, 1].astype(int)] = True
        roof = h[up & mask[i, j]]
        photo = img[:3, q[:, 0].astype(int), q[:, 1].astype(int)]
        found.append({"id": len(found) + 1, "corners": np.round(corners, 1).tolist(), "size_m": np.round(sorted(hi - lo, reverse=True), 1).tolist(),
                      "eave_m": round(float(np.percentile(roof, 10)), 1), "ridge_m": round(float(np.percentile(roof, 98)), 1),
                      "fills_rectangle": round(float(fill), 2), "roof_rgb_2023": np.median(photo, 1).astype(int).tolist()})
    a, b = np.array(ROAD_LINE)
    u = (b - a) / np.hypot(*(b - a))
    along, side = (p[:, :2] - a) @ u, (p[:, 1] - a[1]) * u[0] - (p[:, 0] - a[0]) * u[1]
    crowd = near(n1, 2)[i, j]
    wire = []
    for q in range(0, 800, 20):
        k = ~g & (h > 9) & (h < 16) & (crowd < 40) & (abs(side) < 14) & (along >= q) & (along < q + 20)
        if k.sum() >= 15:
            m = a + u * np.median(along[k]) + np.array([-u[1], u[0]]) * np.median(side[k])
            wire.append([round(float(m[0]), 1), round(float(m[1]), 1), round(float(np.median(h[k])), 1)])
    bridges = []
    for path in sorted(glob.glob(os.path.join(ROOT, "shapes", "*.geojson"))):
        for q in json.load(open(path))["features"]:
            if q["properties"]["surface"] != "bridge":
                continue
            shape = ogr.CreateGeometryFromJson(json.dumps(q["geometry"]))
            x0, x1, y0, y1 = shape.GetEnvelope()
            box = (p[:, 3] == 17) & (p[:, 0] > x0) & (p[:, 0] < x1) & (p[:, 1] > y0) & (p[:, 1] < y1)
            deck = np.array([t[2] for t in p[box] if shape.Contains(ogr.CreateGeometryFromWkt(f"POINT({t[0]} {t[1]})"))])
            low = np.percentile(deck, 15) if len(deck) else np.nan
            deck = deck[deck < low + 0.4]  # the rails sit above the deck
            bridges.append({"name": q["properties"]["name"], "deck_navd88_m": round(float(np.median(deck)), 2) if len(deck) > 30 else None, "points": len(deck)})
    print("bridges", bridges)
    doc = {"crs": "EPSG:26910 metres. Heights are above the ground beside each item.",
           "note": "Measured from the November 2019 lidar and the July 2023 photo. Rectangles simplify L-shaped buildings. Poles, fences and nets are not in here.",
           "power_line": {"what": "Wires beside Thorp Highway, next to hole 1. Points are [east, north, height].", "points": wire}, "bridges": bridges, "buildings": found,
           "built_after_2019": [{"what": n, "corners": c, "height": "unknown unless the name says"} for n, c in NEWER]}
    text = re.sub(r"\[\s+([-\d.,\s]+?)\s+\]", lambda m: "[" + re.sub(r"\s+", " ", m.group(1)) + "]", json.dumps(doc, indent=1))
    with open(os.path.join(ROOT, "handoff", "surroundings.json"), "w") as f:
        f.write(text + "\n")
    print(len(found), "buildings,", len(wire), "wire points")


if __name__ == "__main__":
    main()
