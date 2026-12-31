#!/usr/bin/env python3
"""Check the course shapes, or write them as an SVG for OPCD.

    python3 tools/shapes.py check
    python3 tools/shapes.py svg --size 1500

Shapes live in shapes/*.geojson, in EPSG:26910 metres. The SVG is framed to the
square in course_data/frame.json, 1 mm = 1 m, north up. Needs the gdal Python module.
"""
import argparse
import glob
import json
import math
import os

from osgeo import ogr, osr

ogr.UseExceptions()
osr.UseExceptions()
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# UNCONFIRMED: taken from a public OPCD project's notes. Replace once OPCD's own list is posted (step B4).
COLOURS = {"rough": "#278438", "water": "#0000C0", "fairway": "#43E561", "tee": "#A0E5B8", "bunker": "#E5E5AA", "green": "#BCE5A4"}
LEFT_OUT = {"path": "no confirmed OPCD colour yet", "bridge": "a built object, not a ground shape", "ditch": "wet or dry is not known"}


def load(name):
    with open(os.path.join(ROOT, name)) as f:
        return json.load(f)


def shapes():
    out = []
    for path in sorted(glob.glob(os.path.join(ROOT, "shapes", "*.geojson"))):
        for f in load(path)["features"]:
            out.append((f["properties"], ogr.CreateGeometryFromJson(json.dumps(f["geometry"]))))
    return out


def tee_distances():
    """(hole, tee set, pad name, straight-line yards to the green's centre, card yards)"""
    card = {h["hole"]: h for h in load("course_data/scorecard.json")["holes"]}
    tees = load("course_data/tees.json")["tees"]
    greens = {p["hole"]: g.Centroid() for p, g in shapes() if p["surface"] == "green"}
    for t in tees:
        h = card[t["hole"]]
        c = greens[h["green"]]
        yards = math.hypot(t["e"] - c.GetX(), t["n"] - c.GetY()) / 0.9144
        yield t["hole"], t["set"], t["pad"], yards, next(h[k]["yards"] for k in ("men", "ladies") if h[k]["tee"] == t["set"])


def check():
    bad = 0
    items = shapes()
    for p, g in items:
        if not g.IsValid():
            bad += 1
            print("NOT VALID:", p["name"])
    for i, (p, g) in enumerate(items):
        for q, h in items[i + 1:]:
            if g.Intersects(h) and (a := g.Intersection(h).GetArea()) > 0.05 and not {"bridge", "ditch"} & {p["surface"], q["surface"]}:
                bad += 1
                print(f"OVERLAP: {p['name']} and {q['name']}, {a:.2f} m2")
    for p, g in items:
        print(f"{p['surface']:8} {p['name']:34} {g.GetArea():8.1f} m2  {p['confidence']}")
    print("\nTee to green centre, straight line, against the card")
    pads = {p["name"]: g for p, g in items if p["surface"] == "tee"}
    for t in load("course_data/tees.json")["tees"]:
        point = ogr.CreateGeometryFromWkt(f"POINT({t['e']} {t['n']})")
        if not pads[t["pad"]].Contains(point):
            bad += 1
            print("NOT ON ITS PAD:", t["hole"], t["set"])
    for hole, name, pad, yards, card in tee_distances():
        print(f"hole {hole:2} {name:7} {yards:6.1f} yd  card {card}  {yards - card:+5.1f}  {pad}{'   MISMATCH' if abs(yards - card) > 1.5 else ''}")
    print("\nproblems:", bad)
    return bad


def svg(size, out):
    frame = load("course_data/frame.json")["square"]
    wgs, utm = osr.SpatialReference(), osr.SpatialReference()
    wgs.ImportFromEPSG(4326)
    wgs.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER)
    utm.ImportFromEPSG(26910)
    x, y, _ = osr.CoordinateTransformation(wgs, utm).TransformPoint(frame["center_lon"], frame["center_lat"])
    west, north = x - size / 2, y + size / 2
    layers = {k: [] for k in COLOURS}
    square = ogr.CreateGeometryFromWkt(f"POLYGON(({west} {north},{west + size} {north},{west + size} {north - size},{west} {north - size},{west} {north}))")
    layers["rough"].append(f'<path id="rough" d="M0,0H{size}V{size}H0Z"/>')
    for p, g in shapes():
        if p["surface"] in LEFT_OUT:
            continue
        g = g.Intersection(square)
        d = ""
        for part in [g] if g.GetGeometryName() == "POLYGON" else [g.GetGeometryRef(k) for k in range(g.GetGeometryCount())]:
            for i in range(part.GetGeometryCount()):
                pts = part.GetGeometryRef(i).GetPoints()[:-1]
                d += "M" + "L".join(f"{a[0] - west:.2f},{north - a[1]:.2f}" for a in pts) + "Z"
        if not d:
            continue
        layers[p["surface"]].append(f'<path id="{p["name"].replace(" ", "_").replace(",", "")}" d="{d}"/>')
    body = "\n".join(f'<g inkscape:groupmode="layer" inkscape:label="{k}" id="layer_{k}" fill="{COLOURS[k]}" fill-rule="evenodd" stroke="none">\n'
                     + "\n".join(v) + "\n</g>" for k, v in layers.items())
    with open(out, "w") as f:
        f.write(f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:inkscape="http://www.inkscape.org/namespaces/inkscape" '
                f'width="{size}mm" height="{size}mm" viewBox="0 0 {size} {size}">\n{body}\n</svg>\n')
    print("wrote", out, "for a", size, "m square. Left out:", LEFT_OUT)


if __name__ == "__main__":
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("what", choices=["check", "svg"])
    a.add_argument("--size", type=int)
    a.add_argument("--out", default=os.path.join(ROOT, "handoff", "course.svg"))
    a = a.parse_args()
    if a.what == "check":
        raise SystemExit(1 if check() else 0)
    if not a.size:
        raise SystemExit("--size is the square's width in metres")
    svg(a.size, a.out)
