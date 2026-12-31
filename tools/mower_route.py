#!/usr/bin/env python3
"""Plan where the man on the riding mower drives (Tony's idea, for fun).

    python3 tools/mower_route.py

A closed loop at each spot: he mows four stripes across the fairway, stops on the line of play partway through the
first one, then parks in the rough at the side before starting again. The ground heights and tilt come from
handoff/ground_course.zip. Everything about the driving is made up.
Writes handoff/mower_route_2.csv and handoff/mower_route_7.csv for models/mower/MowerClip.cs.
"""
import csv
import json
import os
import tempfile
import zipfile

import numpy as np
from osgeo import ogr

from clubhouse_ground import surface
from ground import ROOT, shapes

WEST, SOUTH, ZERO = 679878.31, 5209551.51, 457.663157545
SPEED, EASE, STEP = 2.2, 0.8, 0.1  # m/s, m/s2, seconds between rows
R = 3.0  # turning circle
# start of the first stripe, heading across the fairway, side the next stripes go to (1 = right), stripe length, run-in from the parking spot, stop (s) on the line, stop (s) parked
SPOTS = {2: dict(at=(680500.5, 5209900.5), heading=90, side=-1, length=32, run=9, pause=8, park=25, tee="white"),
         7: dict(at=(680664, 5210298), heading=170, side=1, length=26, run=8, pause=8, park=25, tee="white")}


def loop(s):
    """The loop as points 5 cm apart, starting at the parking spot. u runs across the fairway, v from stripe to stripe."""
    L, P = s["length"], s["run"]
    arc = lambda u, v, r, a, b: np.c_[u + r * np.cos(t := np.linspace(a, b, 200)), v + r * np.sin(t)]
    q = np.pi / 2
    p = np.concatenate([[(-P, 0), (L, 0)], arc(L, R, R, -q, q), [(0, 2 * R)], arc(0, 3 * R, R, 3 * q, q), [(L, 4 * R)], arc(L, 5 * R, R, -q, q), [(-P, 6 * R)], arc(-P, 3 * R, 3 * R, q, 3 * q)])
    d = np.r_[0, np.cumsum(np.hypot(*np.diff(p, axis=0).T))]
    along = np.linspace(0, d[-1], int(d[-1] / .05) + 1)
    u, v = np.interp(along, d, p[:, 0]), np.interp(along, d, p[:, 1])
    h = np.radians(s["heading"])
    a, b = np.array([np.sin(h), np.cos(h)]), np.array([np.cos(h), -np.sin(h)]) * s["side"]
    return along, np.array(s["at"]) + u[:, None] * a + v[:, None] * b


def drive(total, stops):
    """Distance along the loop at every step, easing off before each stop: stops are (distance, seconds)."""
    x, v, out, wait = 0.0, 0.0, [], 0
    stops = sorted(stops)
    dt = STEP / 10
    n = 0
    while stops:
        goal, pause = stops[0]
        if n % 10 == 0:
            out.append(x)
        n += 1
        v = min(v + EASE * dt, SPEED, np.sqrt(max(0, 2 * EASE * (goal - x))) + .02)
        x = min(goal, x + v * dt)
        if goal - x < .002:
            x, v = goal, 0
            wait += dt
            if wait >= pause:
                stops.pop(0)
                wait = 0
    return np.r_[out, total]


def turn(f, u):
    """Quaternion (x, y, z, w) that Unity's LookRotation gives for a forward and an up direction."""
    f = f / np.linalg.norm(f)
    r = np.cross(u, f)
    r /= np.linalg.norm(r)
    m = np.c_[r, np.cross(f, r), f]
    w = np.sqrt(max(0, 1 + m[0, 0] + m[1, 1] + m[2, 2])) / 2
    if w > .1:
        return np.array([m[2, 1] - m[1, 2], m[0, 2] - m[2, 0], m[1, 0] - m[0, 1], 4 * w * w]) / (4 * w)
    y = np.sqrt(max(0, 1 - m[0, 0] + m[1, 1] - m[2, 2])) / 2  # about half a turn from north
    return np.array([m[0, 1] + m[1, 0], 4 * y * y, m[1, 2] + m[2, 1], m[0, 2] - m[2, 0]]) / (4 * y)


def main():
    items = shapes()
    with open(os.path.join(ROOT, "handoff", "trees.csv")) as f:
        trees = np.array([(float(t["e"]), float(t["n"]), float(t["crown_m"]), float(t["crown_base_m"])) for t in csv.DictReader(f) if not t["species_guess"].startswith(("GONE", "PART", "NOT"))])
    tees = json.load(open(os.path.join(ROOT, "course_data", "tees.json")))["tees"]
    with tempfile.TemporaryDirectory() as tmp:
        zipfile.ZipFile(os.path.join(ROOT, "handoff", "ground_course.zip")).extract("ground_course.asc", tmp)
        ground, _ = surface(os.path.join(tmp, "ground_course.asc"))
        for hole, s in SPOTS.items():
            along, p = loop(s)
            tee = next(np.array([t["e"], t["n"]]) for t in tees if t["hole"] == hole and t["set"] == s["tee"])
            g = items[f"green {hole}"][1].Centroid()
            line = np.array([g.GetX(), g.GetY()]) - tee
            side = np.cross(np.r_[line / np.hypot(*line), 0], np.c_[p - tee, np.zeros(len(p))])[:, 2]
            cross = along[np.argmax(side[:-1] * side[1:] <= 0)]
            d = drive(along[-1], [(cross, s["pause"]), (along[-1], s["park"])])
            t = np.arange(len(d)) * STEP
            x, y = np.interp(d, along, p[:, 0]), np.interp(d, along, p[:, 1])
            fwd = np.stack([np.interp(d + .1, along, p[:, k], period=along[-1]) - np.interp(d - .1, along, p[:, k], period=along[-1]) for k in (0, 1)], 1)
            fwd /= np.hypot(*fwd.T)[:, None]
            # Tilt from the ground under four corners of a 1.3 x 0.9 m footprint
            c = {(i, j): ground(x + fwd[:, 0] * .65 * i + fwd[:, 1] * .45 * j, y + fwd[:, 1] * .65 * i - fwd[:, 0] * .45 * j) for i in (-1, 1) for j in (-1, 1)}
            z = sum(c.values()) / 4
            pitch, roll = (c[1, 1] + c[1, -1] - c[-1, 1] - c[-1, -1]) / 2.6, (c[1, 1] + c[-1, 1] - c[1, -1] - c[-1, -1]) / 1.8
            quat = []
            for f, a, b in zip(fwd, pitch, roll):
                f3, r3 = np.array([f[0], a, f[1]]), np.array([f[1], b, -f[0]])
                q = turn(f3, np.cross(f3, r3))
                quat.append(-q if quat and q @ quat[-1] < 0 else q)
            quat = np.array(quat)
            out = os.path.join(ROOT, "handoff", f"mower_route_{hole}.csv")
            with open(out, "w", newline="") as f:
                w = csv.writer(f)
                w.writerow("seconds,x,y,z,qx,qy,qz,qw,metres_driven".split(","))
                w.writerows([f"{a:.1f}", *(f"{v:.3f}" for v in (b - WEST, h - ZERO, n - SOUTH)), *(f"{v:.5f}" for v in q), f"{m:.3f}"] for a, b, n, h, q, m in zip(t, x, y, z, quat, d))
            near = np.hypot(trees[:, 0, None] - x, trees[:, 1, None] - y).min(1)
            i = int(np.argmin(near))
            path = ogr.CreateGeometryFromWkt("LINESTRING(" + ",".join(f"{a} {b}" for a, b in p[::10]) + ")")
            hits = [n for n, (k, q) in items.items() if k in ("bunker", "water", "ditch", "green", "tee", "bridge") and path.Distance(q) < 1.5]
            off = np.abs(np.interp(d, along, side)) < 4
            slope = np.degrees(np.arctan(np.hypot(pitch, roll))).max()
            print(f"hole {hole}: loop {along[-1]:.0f} m, {t[-1]:.0f} s, {np.hypot(*(p[np.searchsorted(along, cross)] - tee)) / .9144:.0f} yards from the {s['tee']} tee, within 4 m of the line {off.sum() * STEP:.0f} s in all, "
                  f"parks {abs(side[0]):.0f} m to the side, nearest tree {near[i]:.1f} m (crown {trees[i, 2]:.1f} m), steepest {slope:.0f} deg, too close to: {hits or 'nothing'}")
            assert not hits and near[i] > 2 and np.isfinite(z).all() and np.hypot(x[0] - x[-1], y[0] - y[-1]) < .05 and abs(quat[0] @ quat[-1]) > .9999


if __name__ == "__main__":
    main()
