#!/usr/bin/env python3
"""Find single trees in the lidar around holes 8 and 9 and check them against the 2023 photo.

    python3 tools/trees.py [--survey survey]

Writes handoff/trees.csv. Heights and crowns are from November 2019, when broadleaf trees were
dropping leaves. That is used to split evergreen from broadleaf: lidar reaches the ground through bare crowns.
Position, height and crown are measured. kind is inferred. species_guess is a guess from shape, place and what
is common around Ellensburg; nobody has checked it on site. Leave out rows marked GONE.
"""
import argparse
import csv
import heapq
import json
import os
import subprocess
import tempfile

import numpy as np
from osgeo import gdal, ogr

gdal.UseExceptions()
ogr.UseExceptions()
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
W, S, E, N = 680335, 5209895, 680505, 5210290
R = 0.5
PHOTO_SHIFTS = {"2019": (0.65, 0.0), "2023": (0.65, -0.45)}  # move each photo onto the lidar, see data/SOURCES.md

# Seen by eye in the 2021 and 2023 photos: position and what it is.
SEEN = [(680374.3, 5210040.5, "GONE: removed between July 2021 and July 2023"), (680366.6, 5210043.7, "GONE: removed between July 2021 and July 2023"),
        (680488.0, 5210209.6, "Colorado blue spruce")]


def blur(a, k=1):
    for _ in range(k):
        a = sum(np.roll(np.roll(a, i, 0), j, 1) * w for i, wi in ((-1, 1), (0, 2), (1, 1)) for j, wj in ((-1, 1), (0, 2), (1, 1)) for w in [wi * wj]) / 16
    return a


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--survey", default=os.path.join(ROOT, "survey"))
    survey = ap.parse_args().survey
    with tempfile.TemporaryDirectory() as tmp:
        f = os.path.join(tmp, "p.csv")
        steps = [os.path.join(survey, "lidar_WA_EasternCascades_1_2019.laz"), {"type": "filters.crop", "bounds": f"([{W},{E}],[{S},{N}])"},
                 {"type": "filters.range", "limits": "Classification[1:2],Classification[20:20]"},
                 {"type": "writers.text", "filename": f, "format": "csv", "order": "X:2,Y:2,Z:2,Classification:0", "keep_unspecified": False}]
        subprocess.run(["pdal", "pipeline", "--stdin"], input=json.dumps(steps), text=True, check=True, capture_output=True)
        p = np.loadtxt(f, delimiter=",", skiprows=1)
    rows, cols = int((N - S) / R), int((E - W) / R)
    i = np.clip(((N - p[:, 1]) / R).astype(int), 0, rows - 1)
    j = np.clip(((p[:, 0] - W) / R).astype(int), 0, cols - 1)
    g = p[:, 3] == 2
    zsum, cnt = np.zeros((rows, cols)), np.zeros((rows, cols))
    np.add.at(zsum, (i[g], j[g]), p[g, 2])
    np.add.at(cnt, (i[g], j[g]), 1)
    ground_hits = cnt.copy()
    while (cnt == 0).any():  # fill gaps from neighbours
        zs, cs = sum(np.roll(zsum, s, a) for s in (-1, 1) for a in (0, 1)), sum(np.roll(cnt, s, a) for s in (-1, 1) for a in (0, 1))
        m = (cnt == 0) & (cs > 0)
        zsum[m], cnt[m] = zs[m] / cs[m], 1
    h = p[:, 2] - (zsum / cnt)[i, j]
    v = ~g & (h > 1.0) & (h < 45)
    chm, hits = np.zeros((rows, cols)), np.zeros((rows, cols))
    np.maximum.at(chm, (i[v], j[v]), h[v])
    np.add.at(hits, (i[v], j[v]), 1)
    pad = chm.copy()
    for a in (0, 1):
        for s in (-1, 1):
            pad = np.maximum(pad, np.where(chm == 0, np.roll(chm, s, a) * 0.9, chm))
    top = blur(pad, 3)
    tall = top > 1.5

    canal = next(ogr.CreateGeometryFromJson(json.dumps(f["geometry"])) for f in json.load(open(os.path.join(ROOT, "shapes/holes_8_9.geojson")))["features"]
                 if f["properties"]["name"] == "canal")
    seeds = []
    for a, b in zip(*np.nonzero(tall)):
        k = max(2, int((0.9 + 0.11 * top[a, b]) / R))  # taller trees have wider crowns
        if top[a, b] >= top[max(0, a - k):a + k + 1, max(0, b - k):b + k + 1].max():
            seeds.append((a, b))
    label = np.zeros((rows, cols), int)
    heap = []
    for n, (a, b) in enumerate(seeds, 1):
        label[a, b] = n
        heapq.heappush(heap, (-top[a, b], a, b))
    while heap:  # grow each crown downhill until it meets the next one
        z, a, b = heapq.heappop(heap)
        for c, d in ((a - 1, b), (a + 1, b), (a, b - 1), (a, b + 1)):
            if 0 <= c < rows and 0 <= d < cols and tall[c, d] and not label[c, d]:
                label[c, d] = label[a, b]
                heapq.heappush(heap, (-top[c, d], c, d))

    merged = True
    while merged:  # join fragments: a small crown whose top barely rises above the dip next to it
        merged = False
        peak = {n: top[label == n].max() for n in np.unique(label) if n}
        size = {n: np.sqrt(4 * (label == n).sum() * R * R / np.pi) for n in peak}
        dip = {}
        for ax in (0, 1):
            other = np.roll(label, 1, ax)
            low = np.minimum(top, np.roll(top, 1, ax))
            for a, b in zip(*np.nonzero((label != other) & (label > 0) & (other > 0))):
                k = tuple(sorted((label[a, b], other[a, b])))
                dip[k] = max(dip.get(k, 0), low[a, b])
        for (x, y), z in sorted(dip.items(), key=lambda t: -t[1]):
            small, big = sorted((x, y), key=lambda n: size[n])
            if z > 0.88 * min(peak[x], peak[y]) and size[small] < 7:
                label[label == small] = big
                merged = True
                break

    ndvi = {}
    for year, (dx, dy) in PHOTO_SHIFTS.items():
        parts = [os.path.join(survey, x) for x in sorted(os.listdir(survey)) if x.startswith(f"naip_{year}")]
        west, north = W - dx, N - dy
        img = gdal.Warp("", parts, format="MEM", dstSRS="EPSG:26910", outputBounds=(west, north - rows * R, west + cols * R, north),
                        xRes=R, yRes=R, resampleAlg="bilinear").ReadAsArray().astype(float)
        ndvi[year] = (img[3] - img[0]) / (img[3] + img[0] + 1)

    out = []
    for n in np.unique(label[label > 0]):
        m = label == n
        area = m.sum() * R * R
        pts = v & (label[i, j] == n)
        if area < 2 or pts.sum() < 15:
            continue
        a, b = np.nonzero(m)
        height = np.percentile(h[pts], 99.5)
        w = np.sqrt(4 * area / np.pi)
        hull = ogr.CreateGeometryFromWkt("MULTIPOINT(" + ",".join(f"{x} {y}" for x, y in p[pts][:, :2]) + ")").ConvexHull().GetArea()
        crown = np.sqrt(4 * hull / np.pi)
        core = m & (np.hypot((np.arange(rows)[:, None] - a.mean()), (np.arange(cols)[None] - b.mean())) * R < max(0.3 * w, 0.7))
        under = ground_hits[core].sum() / max(1, ground_hits[core].sum() + hits[core].sum())
        slim = height > 2.2 * crown and height > 8 and np.percentile(h[pts], 5) < 3  # branches near the ground, so not a piece of a big crown
        kind = "column" if slim else "evergreen" if under < 0.15 else "broadleaf" if under > 0.25 else "unsure"
        near_canal = canal.Distance(ogr.CreateGeometryFromWkt(f"POINT({p[pts][:, 0].mean()} {p[pts][:, 1].mean()})")) < 25
        species = ("Lombardy poplar" if slim else "ponderosa pine" if kind == "evergreen" else
                   "black cottonwood" if near_canal and height > 13 else "green ash" if kind == "broadleaf" else "open")
        e, nn = W + (b.mean() + 0.5) * R, N - (a.mean() + 0.5) * R
        for x, y, what in SEEN:
            if np.hypot(e - x, nn - y) < 4:
                species, note = what, "seen in the photos"
                break
        else:
            note = "standing in 2023"
        if height < 6:
            species = "shrub or young tree"
        out.append({"id": len(out) + 1, "e": round(W + (b.mean() + 0.5) * R, 1), "n": round(N - (a.mean() + 0.5) * R, 1),
                    "height_m": round(float(height), 1), "crown_m": round(float(crown), 1), "crown_base_m": round(float(np.percentile(h[pts], 5)), 1),
                    "light_through": round(float(under), 2), "green_2019": round(float(np.median(ndvi["2019"][m])), 2), "green_2023": round(float(np.median(ndvi["2023"][m])), 2),
                    "kind": kind, "species_guess": species, "note": note})
    path = os.path.join(ROOT, "handoff", "trees.csv")
    with open(path, "w", newline="") as f:
        wr = csv.DictWriter(f, out[0].keys())
        wr.writeheader()
        wr.writerows(out)
    print(len(out), "trees written to", path)


if __name__ == "__main__":
    main()
