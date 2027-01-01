#!/usr/bin/env python3
"""Measure the power lines that leave the highway and cross the course, from the raw 2019 lidar.

    python3 tools/service_lines.py [--survey survey]

An earlier look found bare poles here. These wires return only a few points per metre, so they were missed.
Each wire starts from a reading off a plot of the thin points and is then fitted to the raw points: a straight line
in plan and a parabola for the sag. A wire seen in the next span but not in this one is filled in and marked.
Writes handoff/service_lines.json (EPSG:26910, NAVD88 metres) and prints how each wire passes the tees of 8 and 17.
"""
import argparse
import json
import os
import subprocess
import tempfile

import numpy as np

from model_data import LAZ, ROOT, Ground

E0, N0 = 680000, 5210000
# Poles in metres from E0, N0. "hidden": stands among trees, placed where the wires from both sides meet or end.
POLES = {"highway_03": (162.08, 26.54, ""), "field": (293.25, 154.20, ""), "by_8_tees": (356.10, 215.50, ""), "by_7_green": (448.0, 265.0, "hidden"),
         "canal_trees": (316.2, 273.9, "hidden"), "canal_gate": (263.80, 368.20, ""), "farm": (206.5, 470.7, ""),
         "lane_south": (567.2, -166.8, ""), "lane_middle": (564.8, -51.3, ""), "lane_north": (563.0, 55.7, ""), "lane_canal": (641.0, -235.0, "hidden"),
         "highway_04": (222.52, -21.07, ""), "car_park": (232.90, -7.20, ""), "clubhouse_wall": (232.8, 20.0, "wall")}
# Span: wire name, metres right of the line at each end, height at each end, sag. None for a wire only seen next door.
SPANS = [("highway_03", "field", {"right": (1.58, 1.38, 508.8, 496.8, 6.0), "middle": (.8, .57, 508.8, 496.7, 6.1), "left": (-.9, -1.12, 508.6, 496.9, 5.7), "telephone": (.1, -.45, 509.4, 496.9, 8.9)}),
         ("field", "by_8_tees", {"right": (1.43, 1.09, 496.7, 496.3, .9), "middle": (.85, .46, 496.8, 496.2, 1.3), "left": (-.95, -1.4, 496.9, 496.0, 1.2), "telephone": (-.5, -.16, 496.8, 493.6, 1.95)}),
         ("by_8_tees", "by_7_green", {"right": (1.21, 2.04, 496.2, 494.0, 1.7), "middle": (.58, .72, 496.2, 494.2, 2.4), "left": (-1.3, -.57, 496.0, 494.2, 1.7), "telephone": (-.06, .45, 493.6, 491.1, 2.5)}),
         ("by_8_tees", "canal_trees", {"north_right": (1.3, 1.2, 495.4, 497.3, .7), "north_left": (-1.3, -1.3, 495.2, 497.2, .7)}),
         ("canal_trees", "canal_gate", {"north_right": (1.1, 1.25, 497.3, 497.0, 1.9), "north_left": (-1.3, -1.25, 497.3, 497.0, 1.9)}),
         ("canal_gate", "farm", {"north_right": (1.26, 1.45, 497.0, 497.0, 3.2), "north_left": (-1.26, -1.16, 497.0, 496.8, 3.1)}),
         ("lane_south", "lane_middle", {"right": (.87, 1.38, 496.6, 495.3, 3.9), "left": (-1.47, -1.19, 496.35, 495.4, 4.0)}),
         ("lane_middle", "lane_north", {"right": (1.35, 1.05, 495.3, 494.1, 2.0), "left": (-1.25, -1.5, 495.4, 494.2, 2.1)}),
         ("lane_south", "lane_canal", {"canal_right": (1.52, .63, 496.4, 495.9, 1.9), "canal_left": (-.99, -1.78, 496.5, 495.9, 2.0)}),
         ("highway_04", "car_park", {"drop": (.3, .15, 503.0, 503.3, .65)}),
         ("car_park", "clubhouse_wall", {"drop": (.35, -.3, 504.3, 499.7, 1.8)})]


def cloud(survey):
    """Points 3.5 to 20 m up with few others around them: wires, pole tops and the edges of trees."""
    with tempfile.TemporaryDirectory() as tmp:
        f = os.path.join(tmp, "p.csv")
        steps = [os.path.join(survey, LAZ), {"type": "filters.crop", "bounds": "([680140,680660],[5209750,5210490])"}, {"type": "filters.hag_dem", "raster": os.path.join(survey, "usgs_1m_ground.tif")},
                 {"type": "filters.range", "limits": "HeightAboveGround[3.5:20]"}, {"type": "writers.text", "filename": f, "format": "csv", "order": "X:2,Y:2,Z:2", "keep_unspecified": False}]
        subprocess.run(["pdal", "pipeline", "--stdin"], input=json.dumps(steps), text=True, check=True, capture_output=True)
        p = np.unique(np.loadtxt(f, delimiter=",", skiprows=1), axis=0) - (E0, N0, 0)
    c = np.floor(p - p.min(0)).astype(np.int64) + 1
    n = c.max(0) + 3
    k = (c[:, 0] * n[1] + c[:, 1]) * n[2] + c[:, 2]
    near = np.bincount(k, minlength=int(np.prod(n))).reshape(n).astype(np.int32)
    for axis in range(3):
        near = near + np.roll(near, 1, axis) + np.roll(near, -1, axis)
    return p[near.ravel()[k] < 16]


def fit(p, a, b, first):
    d = np.hypot(*(b - a))
    s = (b - a) / d
    u, v = (p[:, :2] - a) @ s, (p[:, 0] - a[0]) * s[1] - (p[:, 1] - a[1]) * s[0]
    k = (u > 1.5) & (u < d - 1.5)
    u, v, z = u[k], v[k], p[k, 2]
    v0, v1, z0, z1, sag = first
    side, curve = np.array([(v1 - v0) / d, v0]), np.array([4 * sag / d ** 2, (z1 - z0 - 4 * sag) / d, z0])
    for reach in (.45, .35, .25, .2, .2):
        on = (abs(np.polyval(side, u) - v) < reach) & (abs(np.polyval(curve, u) - z) < reach)
        if on.sum() < 6 or np.ptp(u[on]) < d * .5:
            return None
        side, curve = np.polyfit(u[on], v[on], 1), np.polyfit(u[on], z[on], 2)
    miss = np.polyval(curve, u[on]) - z[on]
    return [np.polyval(side, 0), np.polyval(side, d), np.polyval(curve, 0), np.polyval(curve, d), curve[0] * d * d / 4], int(on.sum()), float(np.std(miss))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--survey", default=os.path.join(ROOT, "survey"))
    survey = ap.parse_args().survey
    ground, p = Ground(survey), cloud(survey)
    at = {k: np.array(v[:2]) for k, v in POLES.items()}
    ends, spans = {}, []
    for a, b, wires in SPANS:
        d = np.hypot(*(at[b] - at[a]))
        s = (at[b] - at[a]) / d
        right = np.array([s[1], -s[0]])
        for name, first in wires.items():
            got = fit(p, at[a], at[b], first)
            v0, v1, z0, z1, sag = got[0] if got else first
            spans.append({"from": a, "to": b, "wire": name, "start": [*(at[a] + right * v0), z0], "end": [*(at[b] + right * v1), z1], "sag_m": sag, "points": got[1] if got else 0})
            for pole, q in ((a, spans[-1]["start"]), (b, spans[-1]["end"])):
                ends.setdefault((pole, name), []).append((np.array(q), bool(got)))
            print(f"{a:>12} to {b:14} {d:4.0f} m  {name:11} " + (f"{got[1]:3} points, off by {got[2] * 100:.0f} cm, sag {sag:.1f} m" if got else "not seen here, filled in"))
    # Where a wire runs on past a pole, both spans get the same point: the middle of what they measured.
    joint = {}
    for key, v in ends.items():
        seen = [q for q, ok in v if ok] or [q for q, _ in v]
        joint[key] = np.mean(seen, 0)
        if len(seen) > 1:
            print("joint", *key, "two spans differ by %.2f m sideways, %.2f m in height" % (np.hypot(*(seen[0] - seen[1])[:2]), abs(seen[0][2] - seen[1][2])))
    lift = lambda q: [round(float(q[0]) + E0, 2), round(float(q[1]) + N0, 2), round(float(q[2]), 2)]
    for w in spans:
        w["start"], w["end"] = lift(joint[w["from"], w["wire"]]), lift(joint[w["to"], w["wire"]])
        w["sag_m"] = round(float(w["sag_m"]), 2)
    poles = {}
    for k, (e, n, note) in POLES.items():
        if k.startswith("highway") or note == "wall":
            continue
        g = float(ground(e + E0, n + N0))
        poles[k] = {"e": round(e + E0, 2), "n": round(n + N0, 2), "ground": round(g, 2), "top_m": round(max(q[2] for (a, _), q in joint.items() if a == k) + .2 - g, 2), "hidden_in_trees": note == "hidden"}
    with open(os.path.join(ROOT, "handoff", "service_lines.json"), "w") as f:
        json.dump({"crs": "EPSG:26910 metres, heights NAVD88 metres", "note": "points is how many raw lidar points the wire was fitted to; 0 means it was only seen in the next span", "poles": poles, "wires": spans}, f, indent=1)

    with open(os.path.join(ROOT, "shapes", "holes_1_7.geojson")) as f, open(os.path.join(ROOT, "shapes", "holes_8_9.geojson")) as g:
        greens = {q["properties"]["hole"]: np.mean(q["geometry"]["coordinates"][0], 0)[:2] for x in (f, g) for q in json.load(x)["features"] if q["properties"]["surface"] == "green"}
    for t in json.load(open(os.path.join(ROOT, "course_data", "tees.json")))["tees"]:
        a, b = np.array([t["e"], t["n"]]), greens[(t["hole"] - 1) % 9 + 1]
        z = float(ground(*a))
        hits = []
        for w in spans:
            c, d = np.array(w["start"]), np.array(w["end"])
            m = np.c_[b - a, c[:2] - d[:2]]
            i, j = np.linalg.solve(m, c[:2] - a)
            if 0 < i < 1 and 0 < j < 1:
                h = c[2] + (d[2] - c[2]) * j - 4 * w["sag_m"] * j * (1 - j)
                r = i * np.hypot(*(b - a))
                hits.append((r / .9144, h - float(ground(*(a + (b - a) * i))), np.degrees(np.arctan2(h - z, r)), w["wire"]))
        if hits:
            print(f"hole {t['hole']:2} {t['set']:6} wires " + ", ".join(f"{n} {r:.0f} yd out, {h:.1f} m up, {k:.0f} deg above the ball" for r, h, k, n in sorted(hits)))


if __name__ == "__main__":
    main()
