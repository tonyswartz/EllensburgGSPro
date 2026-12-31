#!/usr/bin/env python3
"""Find single trees in the lidar on and around the course and check them against the 2023 photo.

    python3 tools/trees.py [--survey survey]

Writes handoff/trees.csv. Heights and crowns are from November 2019, when broadleaf trees were
dropping leaves. That is used to split evergreen from broadleaf: lidar reaches the ground through bare crowns.
Position, height and crown are measured. kind is inferred. species_guess is a guess from shape, place and what
is common around Ellensburg; nobody has checked it on site. Leave out rows whose
species_guess starts with GONE, PART OF or NOT A TREE.
to_play_m is the distance to the nearest tee, fairway, bunker or green, so far-off trees can be planted more simply.
Run tools/buildings.py first: roofs are taken out using its list.
"""
import argparse
import csv
import glob
import heapq
import json
import multiprocessing
import os
import subprocess
import tempfile

import numpy as np
from osgeo import gdal, ogr

gdal.UseExceptions()
ogr.UseExceptions()
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WHOLE = 680230, 5209720, 680990, 5210800  # west, south, east, north
TILE, EDGE = 130, 14  # metres; EDGE is overlap, so crowns on a tile border are seen whole
R = 0.5
PHOTO_SHIFTS = {"2019": (0.65, 0.0), "2023": (0.65, -0.45)}  # move each photo onto the lidar, see data/SOURCES.md

ROAD_LINE = ((680152.0, 5210033.0), (680865.0, 5209492.0))  # wires beside Thorp Highway, as in buildings.py

# Checked by eye on the 2021 and 2023 photos: position and what it is. Every row within 30 m of play was looked at. Farther out only rows that
# are sparse like a wire or pole, or have lost their green since 2019.
SEEN = [(680374.3, 5210040.5, "GONE: removed between July 2021 and July 2023"), (680366.6, 5210043.7, "GONE: removed between July 2021 and July 2023"),
        (680409.0, 5209847.0, "GONE: removed between September 2019 and July 2021"), (680415.0, 5209839.0, "GONE: removed between September 2019 and July 2021"),
        (680421.0, 5209843.0, "GONE: removed between September 2019 and July 2021"), (680413.9, 5209966.7, "GONE: removed between July 2021 and July 2023"),
        (680488.0, 5210209.6, "Colorado blue spruce"),
        (680893.2, 5210324.6, "GONE: removed between July 2021 and July 2023"),
        (680940.1, 5210322.0, "GONE: removed between July 2021 and July 2023"),
        (680897.5, 5210321.8, "GONE: removed between July 2021 and July 2023"),
        (680908.3, 5210320.8, "GONE: removed between July 2021 and July 2023"),
        (680904.5, 5210315.1, "GONE: removed between July 2021 and July 2023"),
        (680859.5, 5210320.9, "GONE: removed between November 2019 and July 2021"),
        (680866.3, 5210312.4, "GONE: removed between November 2019 and July 2021"),
        (680576.3, 5209786.9, "GONE: removed between November 2019 and July 2021"),
        (680765.2, 5210474.2, "GONE: removed between November 2019 and July 2021"),
        (680759.2, 5210469.4, "GONE: removed between November 2019 and July 2021"),
        (680760.5, 5210460.5, "GONE: removed between November 2019 and July 2021"),
        (680760.0, 5210441.5, "GONE: removed between November 2019 and July 2021"),
        (680758.0, 5210436.8, "GONE: removed between November 2019 and July 2021"),
        (680560.4, 5209832.2, "NOT A TREE: equipment by the pole"),
        (680558.8, 5209829.5, "NOT A TREE: equipment by the pole"),
        (680253.0, 5209955.4, "NOT A TREE: highway power wires"),
        (680256.6, 5209952.3, "NOT A TREE: highway power wires"),
        (680392.6, 5209837.1, "NOT A TREE: highway power wires"),
        (680399.0, 5209830.8, "NOT A TREE: highway power wires"),
        (680402.8, 5209827.7, "NOT A TREE: highway power wires"),
        (680426.8, 5209806.2, "NOT A TREE: highway power wires"),
        (680513.6, 5209744.3, "NOT A TREE: highway power wires"),
        (680250.0, 5210046.5, "NOT A TREE: parked golf cart"),
        (680258.6, 5210043.3, "NOT A TREE: parked golf cart"),
        (680356.1, 5210215.5, "NOT A TREE: power pole, see surroundings.json"),
        (680292.9, 5210153.9, "NOT A TREE: power pole, see surroundings.json"),
        (680233.1, 5209992.9, "NOT A TREE: power pole, see surroundings.json"),
        (680564.9, 5209948.7, "NOT A TREE: power pole, see surroundings.json"),
        (680567.0, 5209832.9, "NOT A TREE: power pole, see surroundings.json"),
        (680406.8, 5209823.9, "NOT A TREE: power pole, see surroundings.json"),
        (680408.9, 5209764.8, "NOT A TREE: power pole, see surroundings.json"),
        (680535.4, 5209728.4, "NOT A TREE: power pole, see surroundings.json"),
        (680282.6, 5210402.9, "NOT A TREE: power pole, see surroundings.json"),
        (680572.5, 5209753.3, "NOT A TREE: shed or vehicle"),
        (680594.1, 5210115.7, "NOT A TREE: something small by the trailer"),
        (680521.2, 5209738.0, "PART OF the tree at 680526.9, 5209723.4: the height is the power wires above it"),
        (680526.8, 5209735.2, "PART OF the tree at 680526.9, 5209723.4: the height is the power wires above it"),
        (680531.8, 5209731.3, "PART OF the tree at 680526.9, 5209723.4: the height is the power wires above it"),
        # no lidar returns near the ground, so limbs of the tree named, not trees
        (680372.0, 5210126.7, "PART OF the tree at 680365.4, 5210130.7: no trunk of its own"),
        (680370.0, 5210097.3, "PART OF the tree at 680364.8, 5210090.2: no trunk of its own"),
        (680403.4, 5209981.9, "PART OF the tree at 680397.2, 5209985.6: no trunk of its own"),
        (680398.1, 5209979.3, "PART OF the tree at 680397.2, 5209985.6: no trunk of its own")]

# Position and note, for crowns whose trunk is not under the centre.
CHECKED = [(680334.7, 5210268.0, "crown hangs over the canal: put the trunk on the bank near 680338.0, 5210269.1"),
           (680341.1, 5210263.9, "crown hangs over the canal: put the trunk on the bank near 680343.4, 5210262.8"),
           # trunks picked from the lowest lidar returns, within a metre or two
           (680544.3, 5210639.0, "trunk estimate 680541.1, 5210639.5: in the tree row west of the pad"),
           (680794.8, 5210299.2, "trunk estimate 680790.6, 5210303.4: north-west of the pad and shared with the smaller crown there"),
           (680937.4, 5210290.0, "nothing below 3 m within 4 m of the centre, so the pad is clear underneath: trunk estimate 680930.6, 5210288.0"),
           (680941.0, 5210276.8, "almost nothing below 3 m within 4 m of the centre, so the pad is clear underneath: trunk estimate 680937.5, 5210272.3"),
           (680669.1, 5210245.0, "a real tree standing alone, seen in all four photos: trunk estimate 680667.8, 5210248.1"),
           (680242.7, 5210042.3, "trunk estimate 680241.7, 5210038.3: in the courtyard south-west of the north wing, crown over its roof"),
           (680850.9, 5210315.2, "several stems: strongest at 680857.1, 5210316.7 and 680854.7, 5210318.4"),
           (680933.7, 5210330.9, "several stems: strongest at 680935.9, 5210335.7 and 680937.5, 5210335.7"),
           (680549.6, 5210738.7, "trunk estimate 680548.2, 5210739.2")]
BROADLEAF = [(680334.7, 5210268.0), (680354.5, 5210267.1), (680363.6, 5210265.7), (680379.8, 5210263.5), (680407.4, 5209960.0)]  # dense, but round and leafy in the photos


def blur(a, k=1):
    for _ in range(k):
        a = sum(np.roll(np.roll(a, i, 0), j, 1) * w for i, wi in ((-1, 1), (0, 2), (1, 1)) for j, wj in ((-1, 1), (0, 2), (1, 1)) for w in [wi * wj]) / 16
    return a


def shapes():
    for path in sorted(glob.glob(os.path.join(ROOT, "shapes", "*.geojson"))):
        for f in json.load(open(path))["features"]:
            yield f["properties"], ogr.CreateGeometryFromJson(json.dumps(f["geometry"]))


def work(job):
    p, (w0, s0, e0, n0), survey = job
    W, S, E, N = w0 - EDGE, s0 - EDGE, e0 + EDGE, n0 + EDGE
    canals, play = ogr.Geometry(ogr.wkbMultiPolygon), ogr.Geometry(ogr.wkbMultiPolygon)
    for q, g in shapes():
        if q["surface"] == "water" and not q["name"].startswith("pond"):
            canals.AddGeometry(g)
        if q["surface"] in ("tee", "fairway", "bunker", "green"):
            play.AddGeometry(g)
    roofs = []
    around = json.load(open(os.path.join(ROOT, "handoff", "surroundings.json")))
    for b in around["buildings"] + around["buildings_by_hand"][:1]:  # a real tree stands over the north wing
        ring = ",".join(f"{x} {y}" for x, y in b["corners"] + b["corners"][:1])
        roofs.append(ogr.CreateGeometryFromWkt(f"POLYGON(({ring}))").Buffer(1.0))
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
    top[:2] = top[-2:] = 0  # np.roll wraps round, so keep the border empty
    top[:, :2] = top[:, -2:] = 0
    tall = top > 1.5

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
        ce, cn = W + (b.mean() + 0.5) * R, N - (a.mean() + 0.5) * R
        if not (w0 <= ce < e0 and s0 <= cn < n0):
            continue
        spot = ogr.CreateGeometryFromWkt(f"POINT({ce} {cn})")
        if any(r.Contains(spot) for r in roofs):
            continue
        height = np.percentile(h[pts], 99.5)
        w = np.sqrt(4 * area / np.pi)
        hull = ogr.CreateGeometryFromWkt("MULTIPOINT(" + ",".join(f"{x} {y}" for x, y in p[pts][:, :2]) + ")").ConvexHull().GetArea()
        crown = min(np.sqrt(4 * hull / np.pi), 1.4 * w)
        core = m & (np.hypot((np.arange(rows)[:, None] - a.mean()), (np.arange(cols)[None] - b.mean())) * R < max(0.3 * w, 0.7))
        under = ground_hits[core].sum() / max(1, ground_hits[core].sum() + hits[core].sum())
        slim = height > 2.2 * crown and height > 8 and np.percentile(h[pts], 5) < 3  # branches near the ground, so not a piece of a big crown
        kind = "column" if slim else "evergreen" if under < 0.15 else "broadleaf" if under > 0.25 else "unsure"
        if kind == "evergreen" and height >= 6 and crown > 0.8 * height:
            kind = "unsure"  # too wide for a pine; a dense broadleaf that kept its leaves looks the same to lidar
        leafy = any(np.hypot(ce - x, cn - y) < 1 for x, y in BROADLEAF)
        kind = "broadleaf" if leafy else kind
        near_canal = canals.Distance(ogr.CreateGeometryFromWkt(f"POINT({p[pts][:, 0].mean()} {p[pts][:, 1].mean()})")) < 25
        species = ("Lombardy poplar" if slim else "willow or cottonwood" if leafy else "ponderosa pine" if kind == "evergreen" else
                   "black cottonwood" if near_canal and height > 13 else "green ash" if kind == "broadleaf" else "open")
        e, nn = W + (b.mean() + 0.5) * R, N - (a.mean() + 0.5) * R
        for x, y, what in SEEN:
            if np.hypot(e - x, nn - y) < 1.5:
                species, note = what, "seen in the photos"
                break
        else:
            note = next((what for x, y, what in CHECKED if np.hypot(e - x, nn - y) < 1), "")
        if height < 6 and not note:
            species = "shrub or young tree"
        out.append({"e": round(W + (b.mean() + 0.5) * R, 1), "n": round(N - (a.mean() + 0.5) * R, 1),
                    "height_m": round(float(height), 1), "crown_m": round(float(crown), 1), "crown_base_m": round(float(np.percentile(h[pts], 5)), 1),
                    "light_through": round(float(under), 2), "green_2019": round(float(np.median(ndvi["2019"][m])), 2), "green_2023": round(float(np.median(ndvi["2023"][m])), 2),
                    "kind": kind, "species_guess": species, "to_play_m": round(float(play.Distance(spot)), 1), "note": note,
                    "single": round(float((p[pts][:, 4] == 1).mean()), 2)})
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--survey", default=os.path.join(ROOT, "survey"))
    survey = ap.parse_args().survey
    w, s, e, n = WHOLE
    with tempfile.TemporaryDirectory() as tmp:
        f = os.path.join(tmp, "p.csv")
        steps = [os.path.join(survey, "lidar_WA_EasternCascades_1_2019.laz"), {"type": "filters.crop", "bounds": f"([{w - EDGE},{e + EDGE}],[{s - EDGE},{n + EDGE}])"},
                 {"type": "filters.range", "limits": "Classification[1:2],Classification[20:20]"},
                 {"type": "writers.text", "filename": f, "format": "csv", "order": "X:2,Y:2,Z:2,Classification:0,NumberOfReturns:0", "keep_unspecified": False}]
        subprocess.run(["pdal", "pipeline", "--stdin"], input=json.dumps(steps), text=True, check=True, capture_output=True)
        p = np.fromfile(f, dtype=np.uint8)
        p = np.fromstring(bytes(p[np.flatnonzero(p == 10)[0] + 1:]).replace(b"\n", b",").rstrip(b",").decode(), sep=",").reshape(-1, 5)
    jobs = []
    for x in range(w, e, TILE):
        for y in range(s, n, TILE):
            box = (x, y, min(x + TILE, e), min(y + TILE, n))
            m = (p[:, 0] > box[0] - EDGE) & (p[:, 0] < box[2] + EDGE) & (p[:, 1] > box[1] - EDGE) & (p[:, 1] < box[3] + EDGE)
            if m.sum() > 1000:
                jobs.append((p[m], box, survey))
    with multiprocessing.get_context("spawn").Pool(min(8, os.cpu_count())) as pool:
        out = [t for part in pool.imap(work, jobs) for t in part]
    out.sort(key=lambda t: (-t["n"], t["e"]))
    (ax, ay), (bx, by) = ROAD_LINE
    kept = []
    for t in out:
        side = ((t["n"] - ay) * (bx - ax) - (t["e"] - ax) * (by - ay)) / np.hypot(bx - ax, by - ay)
        dull = max(t["green_2019"], t["green_2023"]) < 0.15
        if (dull and abs(side) < 14 and t["height_m"] > 9) or (t["single"] > 0.85 and t["height_m"] < 3 and t["green_2019"] < 0.15):
            continue  # wires and poles beside the highway, parked cars
        if dull and t["crown_m"] < 2.6 and t["height_m"] > 3 and not t["note"]:
            t["note"] = "may be a pole or post, not a tree"
        kept.append(t)
    path = os.path.join(ROOT, "handoff", "trees.csv")
    old = list(csv.DictReader(open(path))) if os.path.exists(path) else []  # keep each tree's id for good, the build uses them
    spots = np.array([[float(t["e"]), float(t["n"])] for t in old]).reshape(-1, 2)
    free, out = max([int(t["id"]) for t in old], default=0), []
    for t in kept:
        d = np.hypot(spots[:, 0] - t["e"], spots[:, 1] - t["n"]) if old else np.array([9.0])
        free += d.min() > 0.3
        out.append({"id": int(old[d.argmin()]["id"]) if d.min() <= 0.3 else free, **{k: v for k, v in t.items() if k != "single"}})
    out.sort(key=lambda t: t["id"])
    with open(path, "w", newline="") as f:
        wr = csv.DictWriter(f, out[0].keys())
        wr.writeheader()
        wr.writerows(out)
    print(len(out), "trees written to", path)


if __name__ == "__main__":
    main()
