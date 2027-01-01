#!/usr/bin/env python3
"""Measure what tools/models.py builds: roof shapes and the highway power line, from the raw 2019 lidar.

Writes handoff/model_data.json. Needs pdal and gdal. Coordinates are EPSG:26910 metres, heights NAVD88 metres.
"""
import argparse
import json
import os
import subprocess
import tempfile

import numpy as np
from osgeo import gdal, ogr

gdal.UseExceptions()
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
SKIP = {12}  # the teal building, modelled with the clubhouse in models/clubhouse
# Roofs the automatic outline cut badly, redrawn from the raw points: rectangles as four corners, metres from E 680000, N 5210000.
REDRAWN = {9: [[(212.5, 40.3), (222.2, 53.6), (228.0, 49.4), (218.3, 36.1)]],
           19: [[(650.4, -20.4), (667.5, -16.2), (670.5, -28.5), (653.4, -32.7)], [(667.1, -31.1), (678.8, -32.4), (677.9, -40.7), (666.2, -39.4)],
                [(667.1, -27.0), (670.9, -27.0), (671.2, -32.5), (667.3, -32.5)]]}
LAZ = "lidar_WA_EasternCascades_1_2019.laz"
PHOTOS = {"2023": (0.65, -0.45), "2021": (0.85, -0.75), "2019": (0.65, 0.0), "2017": (0.0, 0.0)}  # photo shift onto the lidar


def points(survey, polygons, tmp):
    f = os.path.join(tmp, "p.csv")
    steps = [os.path.join(survey, LAZ), {"type": "filters.crop", "polygon": polygons},
             {"type": "writers.text", "filename": f, "format": "csv", "order": "X:2,Y:2,Z:2,Classification:0", "keep_unspecified": False}]
    subprocess.run(["pdal", "pipeline", "--stdin"], input=json.dumps(steps), text=True, check=True, capture_output=True)
    return np.unique(np.loadtxt(f, delimiter=",", skiprows=1), axis=0)


class Ground:
    def __init__(self, survey):
        g = gdal.Open(os.path.join(survey, "usgs_1m_ground.tif"))
        self.t, self.a = g.GetGeoTransform(), g.ReadAsArray().astype(float)

    def __call__(self, e, n):
        x, y = (np.asarray(e) - self.t[0]) / self.t[1] - .5, (np.asarray(n) - self.t[3]) / self.t[5] - .5
        j, i = np.floor(x).astype(int), np.floor(y).astype(int)
        u, v, a = x - j, y - i, self.a
        return (a[i, j] * (1 - u) + a[i, j + 1] * u) * (1 - v) + (a[i + 1, j] * (1 - u) + a[i + 1, j + 1] * u) * v


def inside(poly, x, y):
    c = np.zeros(np.shape(x), bool)
    for (x1, y1), (x2, y2) in zip(poly, np.roll(poly, -1, 0)):
        if y1 != y2:
            c ^= ((y1 > y) != (y2 > y)) & (x < (x2 - x1) * (y - y1) / (y2 - y1) + x1)
    return c


def rectangles(poly):
    """Cover a roof outline with one to three rectangles. poly is already turned so its walls run along x and y."""
    s = 0.5
    lo, hi = poly.min(0), poly.max(0)
    nx, ny = np.ceil((hi - lo) / s).astype(int)
    X, Y = np.meshgrid(lo[0] + (np.arange(nx) + .5) * s, lo[1] + (np.arange(ny) + .5) * s, indexing="ij")
    m, out, total = inside(poly, X, Y), [], None
    total = m.sum()
    if total / m.size >= 0.86:
        q = 0.15
        return [[lo[0] + q, lo[1] + q, hi[0] - q, hi[1] - q]]
    left = m.copy()
    for turn in range(3):
        w = np.where(left, 1.0, np.where(m, -0.15, -1.3))
        c = np.pad(w.cumsum(0).cumsum(1), ((1, 0), (1, 0)))
        best = (0, None)
        for a in range(nx):
            for b in range(a + 5, nx + 1):
                r = c[b] - c[a]
                low = np.minimum.accumulate(r)
                gain = r - low
                k = int(gain.argmax())
                if gain[k] > best[0]:
                    best = (gain[k], (a, int(np.nonzero(r[:k + 1] == low[k])[0][-1]), b, k))
        if best[1] is None or best[0] * s * s < (0 if turn == 0 else max(10, 0.06 * total * s * s)):
            break
        a, y0, b, y1 = best[1]
        if y1 - y0 < 4:
            break
        out.append([lo[0] + a * s, lo[1] + y0 * s, lo[0] + b * s, lo[1] + y1 * s])
        left[a:b, y0:y1] = False
    return out


def roof(p, r):
    """Best simple roof over rectangle r: gable either way, hip, or one plane. p is x, y, z."""
    x0, y0, x1, y1 = r
    k = (p[:, 0] > x0 + .2) & (p[:, 0] < x1 - .2) & (p[:, 1] > y0 + .2) & (p[:, 1] < y1 - .2)
    q = p[k]
    if len(q) < 20:
        return None
    x, y, z = q.T
    W, H = x1 - x0, y1 - y0
    tries = []
    for off in np.arange(-.2, .21, .05):
        tries.append(("gable_x", off, H / 2 * (1 + 2 * abs(off)) - abs(y - (y0 + y1) / 2 - off * H)))  # ridge runs along x
        tries.append(("gable_y", off, W / 2 * (1 + 2 * abs(off)) - abs(x - (x0 + x1) / 2 - off * W)))
    tries.append(("hip", 0.0, np.minimum(np.minimum(x - x0, x1 - x), np.minimum(y - y0, y1 - y))))
    out = []
    for kind, off, f in tries + [("flat", 0.0, None)]:
        A = np.c_[f, np.ones(len(z))] if f is not None else np.c_[x - (x0 + x1) / 2, y - (y0 + y1) / 2, np.ones(len(z))]
        use = z > np.percentile(z, 3) - .3
        for _ in range(8):
            s, *_ = np.linalg.lstsq(A[use], z[use], rcond=None)
            e = abs(A @ s - z)
            use = e < max(.15, 2.2 * np.percentile(e, 60))
        # Score every point, capped, so a shape cannot win by throwing its misses away.
        score = np.minimum(e, .8).mean() + (.03 if abs(off) > .01 else 0) + (.04 if kind == "hip" else 0) + (0 if f is not None and .04 < s[0] < 1.6 else .05 if f is None else 9)
        out.append((score, kind, off, s, float(np.median(e)), float(np.percentile(e, 90))))
    _, kind, off, s, mid, worst = min(out, key=lambda t: t[0])
    d = {"rect": np.round(r, 2).tolist(), "kind": kind, "ridge_offset": round(float(off), 2), "misfit_m": [round(mid, 2), round(worst, 2)], "points": int(len(q))}
    if kind == "flat":
        d["slope_x"], d["slope_y"], d["z"] = (round(float(v), 4) for v in s)
    else:
        d["pitch"], d["eave"] = round(float(s[0]), 3), round(float(s[1]), 2)
    return d


def chimneys(p, d):
    """Small upright things standing out of a fitted roof. p is x, y, z in the roof's own directions."""
    x0, y0, x1, y1 = d["rect"]
    W, H, cx, cy, off = x1 - x0, y1 - y0, (x0 + x1) / 2, (y0 + y1) / 2, d["ridge_offset"]
    k = (p[:, 0] > x0 + .5) & (p[:, 0] < x1 - .5) & (p[:, 1] > y0 + .5) & (p[:, 1] < y1 - .5)
    x, y, z = p[k].T
    if d["kind"] == "flat" or d["misfit_m"][1] > .8 or not len(x):
        return []
    f = {"gable_x": H / 2 * (1 + 2 * abs(off)) - abs(y - cy - off * H), "gable_y": W / 2 * (1 + 2 * abs(off)) - abs(x - cx - off * W),
         "hip": np.minimum(np.minimum(x - x0, x1 - x), np.minimum(y - y0, y1 - y))}[d["kind"]]
    r = z - d["eave"] - d["pitch"] * f
    q, r = np.c_[x, y][r > .4], r[r > .4]
    out = []
    while len(q):
        near = np.hypot(*(q - q[r.argmax()]).T) < 1.3
        g, h = q[near], r[near]
        wide = np.ptp(g, axis=0)
        if len(g) >= 5 and wide.max() < 1.7 and h.max() < 2.2 and near.sum() > .6 * (np.hypot(*(q - g.mean(0)).T) < 3).sum():
            out.append({"x": round(float(np.median(g[:, 0])), 2), "y": round(float(np.median(g[:, 1])), 2), "above_roof": round(float(np.percentile(h, 90)), 2),
                        "size": [round(float(max(.4, v)), 2) for v in wide], "points": int(len(g))})
        q, r = q[~near], r[~near]
    return out


def photo_colour(survey, poly):
    for year, (dx, dy) in PHOTOS.items():
        parts = [os.path.join(survey, f) for f in sorted(os.listdir(survey)) if f.startswith("naip_" + year)]
        w, s, e, n = *poly.min(0), *poly.max(0)
        a = gdal.Warp("", parts, format="MEM", dstSRS="EPSG:26910", outputBounds=(w - dx, s - dy, e - dx, n - dy), xRes=.5, yRes=.5).ReadAsArray()[:3]
        X, Y = np.meshgrid(w + (np.arange(a.shape[2]) + .5) * .5, n - (np.arange(a.shape[1]) + .5) * .5)
        c = a[:, inside(poly, X, Y)]
        c = c[:, c.sum(0) > 0]
        if c.shape[1] > 30:
            return np.percentile(c, 60, axis=1).astype(int).tolist(), year
    return [150, 145, 138], "guess, no photo covers it"


def buildings(survey, ground, tmp):
    src = json.load(open(os.path.join(ROOT, "handoff", "surroundings.json")))
    todo = [b for b in src["buildings"] if b["id"] not in SKIP]
    polys = ["POLYGON((" + ",".join(f"{x} {y}" for x, y in b["corners"] + b["corners"][:1]) + "))" for b in todo]
    wide = []
    for w in polys:
        wide.append(ogr.CreateGeometryFromWkt(w).Buffer(3).ExportToWkt())
    p = points(survey, wide, tmp)
    out = []
    for b in todo:
        c, o = np.array(b["corners"], float), np.array(b["outline"], float)
        g = float(np.median(ground(o[:, 0], o[:, 1])))
        sheets = [np.array(r) + (680000, 5210000) for r in REDRAWN.get(b["id"], [])] or [c]
        parts = []
        for r in sheets:
            u = r[1] - r[0]
            if np.hypot(*(r[2] - r[1])) > np.hypot(*u):
                u = r[2] - r[1]
            u /= np.hypot(*u)
            M, mid = np.array([u, [-u[1], u[0]]]), r.mean(0)
            t = (p[:, :2] - mid) @ M.T
            local = ((o if r is c else r) - mid) @ M.T
            k = (abs(t) < abs(local).max(0) + 1).all(1) & np.isin(p[:, 3], (1, 6, 17, 20)) & (p[:, 2] - g > 1.8) & (p[:, 2] - g < b["ridge_m"] + 1.0)
            q = np.c_[t, p[:, 2]][k]
            boxes = rectangles(local) if r is c else [[*local.min(0), *local.max(0)]]
            parts += [{"mid": np.round(mid, 2).tolist(), "along": np.round(u, 5).tolist(), **d, "chimneys": chimneys(q, d)} for d in (roof(q, x) for x in boxes) if d]
        rgb, year = photo_colour(survey, o)
        gr = ground(o[:, 0], o[:, 1])
        out.append({"id": b["id"], "mid": np.round(c.mean(0), 2).tolist(), "ground": [round(float(gr.min()), 2), round(float(gr.max()), 2)],
                    "parts": parts, "roof_rgb": rgb, "roof_rgb_from": year})
    return out


POLES = [-212.4, -131.0, -77.2, 0.0, 76.7, 155.5, 240.4, 319.7, 400.8, 486.5, 578.5, 656.0, 752.0]  # metres along the line from the first pole by the hole 1 tees
CROSS = [-2.8, -2.2, -1.8, -0.6, 0.2, 0.2, -6.4, -4.8, 0.0, 4.2, 8.8, 13.5, 19.4]                    # metres sideways; both read off a plot of the raw points
WIRES = {"phase_left": (-1.2, -.5), "phase_middle": (.05, 0.0), "phase_right": (1.35, -.25), "neutral": (1.2, -3.2), "telephone": (.05, -4.9)}  # sideways, below the top


def power_line(survey, ground, tmp):
    a, b = np.array([680222.9, 5209979.4]), np.array([680535.4, 5209728.4])
    u = (b - a) / np.hypot(*(b - a))
    n = np.array([-u[1], u[0]])
    P = np.array([a + u * s + n * t for s, t in zip(POLES, CROSS)])
    side = np.array([P[0] - u * 10, *P, P[-1] + u * 6])
    ring = [*(side + n * 5), *(side - n * 5)[::-1]]
    p = points(survey, "POLYGON((" + ",".join(f"{x} {y}" for x, y in [*ring, ring[0]]) + "))", tmp)
    h = p[:, 2] - ground(p[:, 0], p[:, 1])
    p, h = p[h > 1], h[h > 1]
    # Settle each pole on the narrow stack of returns nearest the first reading.
    for i in range(len(P)):
        k = (np.hypot(*(p[:, :2] - P[i]).T) < 2.5) & (h > 2) & (h < 14.5)
        best = (0, P[i])
        for dx in np.arange(-1.2, 1.21, .1):
            for dy in np.arange(-1.2, 1.21, .1):
                c = P[i] + (dx, dy)
                near = np.hypot(*(p[k, :2] - c).T) < .25
                v = len(np.unique((h[k][near] * 2).astype(int))) - .3 * np.hypot(dx, dy)
                if v > best[0]:
                    best = (v, c)
        P[i] = best[1]
    d = np.diff(P, axis=0)
    d /= np.hypot(*d.T)[:, None]
    tang = np.array([d[0], *(d[:-1] + d[1:]), d[-1]])
    tang /= np.hypot(*tang.T)[:, None]
    normal = np.c_[-tang[:, 1], tang[:, 0]]
    gr = ground(P[:, 0], P[:, 1])
    # One height for the top of every pole and one sag for every span, whichever puts the most raw points on the wires.
    tops, base = np.arange(11.0, 15.6, .05), {}
    span = []
    for i in range(len(P) - 1):
        L = np.hypot(*(P[i + 1] - P[i]))
        w = p[:, :2] - P[i]
        s, t = w @ d[i] / L, w @ np.array([-d[i][1], d[i][0]])
        k = (s > 0) & (s < 1) & (abs(t) < 3) & (h > 5.5) & (h < 17)
        span.append((s[k], t[k], p[k, 2]))
    top = np.full(len(P), 13.5)

    def fit(i, z0, z1, sag):
        s, t, z = span[i]
        hit = 0
        for dt, dz in list(WIRES.values())[:3]:
            on = (abs(t - dt) < .45) & (abs(z - (z0 + (z1 - z0) * s - 4 * sag * s * (1 - s) + dz)) < .15)
            hit += len(np.unique((s[on] * 60).astype(int)))
        return hit

    sag = np.full(len(P) - 1, 1.0)
    for _ in range(4):
        for i in range(len(P)):
            sc = [sum(fit(j, gr[j] + (v if j == i else top[j]), gr[j + 1] + (v if j + 1 == i else top[j + 1]), sag[j]) for j in (i - 1, i) if 0 <= j < len(sag)) for v in tops]
            top[i] = tops[int(np.argmax(sc))]
            for j in (i - 1, i):
                if 0 <= j < len(sag):
                    v = np.arange(0, 3.01, .05)
                    sag[j] = v[int(np.argmax([fit(j, gr[j] + top[j], gr[j + 1] + top[j + 1], g) for g in v]))]
    wires, off = {}, []
    for name, (dt, dz) in WIRES.items():
        # Each wire then settles on its own height at every pole. Moving away from the usual spacing costs a little, so empty spans stay plain.
        z0, own = gr + top + dz, sag.copy()

        def hits(i, a, b, g):
            s, t, z = span[i]
            on = (abs(t - dt) < .45) & (abs(z - (a + (b - a) * s - 4 * g * s * (1 - s))) < .12)
            return len(np.unique((s[on] * 60).astype(int)))

        for _ in range(3):
            for i in range(len(P)):
                v = np.arange(-1.2, 1.21, .1)
                sc = [sum(hits(j, z0[j] + (d_ if j == i else 0), z0[j + 1] + (d_ if j + 1 == i else 0), own[j]) for j in (i - 1, i) if 0 <= j < len(own)) - 3 * abs(z0[i] + d_ - gr[i] - top[i] - dz) for d_ in v]
                z0[i] += v[int(np.argmax(sc))]
                for j in (i - 1, i):
                    if 0 <= j < len(own):
                        v2 = np.arange(.3, 2.31, .05)
                        own[j] = v2[int(np.argmax([hits(j, z0[j], z0[j + 1], g) - 2 * abs(g - 1) for g in v2]))]
        line = [[round(float(q), 2) for q in (*(P[i] + normal[i] * dt), z0[i])] for i in range(len(P))]
        wires[name] = {"at_poles": line, "sag_m": np.round(own, 2).tolist()}
        off += [(name, i, hits(i, z0[i], z0[i + 1], own[i])) for i in range(len(own))]
    return {"poles": [{"e": round(float(e), 2), "n": round(float(m), 2), "ground": round(float(g), 2), "top_m": round(float(t), 2)} for (e, m), g, t in zip(P, gr, top)], "wires": wires}, off


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--survey", default=os.path.join(ROOT, "survey"))
    survey = ap.parse_args().survey
    ground = Ground(survey)
    with tempfile.TemporaryDirectory() as tmp:
        line, off = power_line(survey, ground, tmp)
        b = buildings(survey, ground, tmp)
    src = json.load(open(os.path.join(ROOT, "handoff", "surroundings.json")))
    at = lambda e, n: round(float(ground(e, n)), 2)
    # The highway poles are measured above, so only the others are listed here. Their wires are measured in tools/service_lines.py.
    others = [{"e": e, "n": n, "ground": at(e, n), "top_m": h} for e, n, h in src["poles"] if min(np.hypot(e - q["e"], n - q["n"]) for q in line["poles"]) > 3]
    posts = []
    for a, c in zip(src["fences"][0]["line"], src["fences"][0]["line"][1:]):
        k = max(1, round(np.hypot(c[0] - a[0], c[1] - a[1]) / 2.4))
        posts += [[a[0] + (c[0] - a[0]) * i / k, a[1] + (c[1] - a[1]) * i / k] for i in range(k + (c == src["fences"][0]["line"][-1]))]
    fence = [[round(e, 2), round(n, 2), at(e, n)] for e, n in posts]
    later = [{**x, "ground": [min(at(*c) for c in x["corners"]), max(at(*c) for c in x["corners"])]} for x in src["built_after_2019"]]
    out = os.path.join(ROOT, "handoff", "model_data.json")
    with open(out, "w") as f:
        json.dump({"crs": "EPSG:26910 metres, heights NAVD88 metres", "buildings": b, "power_line": line, "other_poles": others, "fence_posts": fence, "built_after_2019": later}, f, indent=1)
    print("poles", [(q["e"], q["n"], q["top_m"]) for q in line["poles"]])
    for name, w in line["wires"].items():
        print(name, "sag", w["sag_m"], "| sixtieths of each span with a raw point within 0.12 m", [o[2] for o in off if o[0] == name])
    fits = [(q["misfit_m"][0], q["misfit_m"][1], x["id"], q["kind"]) for x in b for q in x["parts"]]
    print(len(b), "buildings,", len(fits), "roof parts; median miss", np.median([q[0] for q in fits]), "m; none:", [x["id"] for x in b if not x["parts"]])
    print("worst", sorted(fits, key=lambda q: -q[1])[:14])


if __name__ == "__main__":
    main()
