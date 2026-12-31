#!/usr/bin/env python3
"""Check the course shapes, or write them as an SVG for OPCD.

    python3 tools/shapes.py check
    python3 tools/shapes.py svg                 the whole course, handoff/course.svg
    python3 tools/shapes.py svg --holes 8,9     the pilot, handoff/holes_8_9.svg

Shapes live in shapes/*.geojson, in EPSG:26910 metres. The SVG is framed to the
square in course_data/frame.json, 1 mm = 1 m, north up. It follows OPCD's V4 rules: solid
shapes, Bunker and Lake on top, clean overlaps, nothing near the square's edge. Needs the gdal Python module.
"""
import argparse
import glob
import json
import math
import os
from xml.etree import ElementTree

from osgeo import ogr, osr

ogr.UseExceptions()
osr.UseExceptions()
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# OPCD V4 palette, posted by the build track on issue 2, 2026-12-30.
COLOURS = {"rough": "#278438", "semi rough": "#36B74D", "fairway": "#43E561", "path": "#BEBEBB", "tee": "#A0E5B8", "green": "#BCE5A4", "bunker": "#E5E5AA", "water": "#0000C0"}
ORDER = list(COLOURS)  # bottom to top: V4 wants Bunker and Lake above everything else
LABEL = {"semi rough": "semi_rough", "path": "concrete", "water": "lake"}  # the paths are gravel (Tony, 2026-12-30): Concrete is only the OPCD colour, the build track gives it a gravel material
ROUND = {"bunker": 0.5, "water": 1.0}  # corner radius in metres. These two get an 18 cm inset, which fails on sharp corners
EDGE = 20  # metres kept clear inside the square's edge
GAP = 0.6  # two surfaces closer than this are joined, the lower one running under the upper
ROUGH = 25  # metres of rough around everything in play. A choice, not a survey: no rough line shows in the photos
LEFT_OUT = {"bridge": "a built object, added in Unity", "ditch": "wet or dry is not known", "cart tracks": "worn grass, not built paths"}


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
            if g.Intersects(h) and (a := g.Intersection(h).GetArea()) > 0.05 and not {"bridge", "ditch", "semi rough"} & {p["surface"], q["surface"]}:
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


def polygons(g):
    if g is None or g.IsEmpty():
        return []
    if g.GetGeometryName() == "POLYGON":
        return [g.Clone()]
    return [q for i in range(g.GetGeometryCount()) for q in polygons(g.GetGeometryRef(i))]


def joined(parts):
    out = ogr.Geometry(ogr.wkbMultiPolygon)
    for g in parts:
        for q in polygons(g):
            out.AddGeometry(q)
    return out.UnionCascaded() if out.GetGeometryCount() else out


def solid(g):
    """The same area without holes: V4 does not allow hollow shapes."""
    out = []
    for q in polygons(g):
        p = ogr.Geometry(ogr.wkbPolygon)
        p.AddGeometry(q.GetGeometryRef(0))
        out.append(p)
    return joined(out)


def rounded(g, r):
    return g.Buffer(r, 12).Buffer(-2 * r, 12).Buffer(r, 12)


def nodes(g):
    """Outline points with none closer together than 5 cm, and no closing repeat."""
    pts = []
    for p in g.GetGeometryRef(0).GetPoints()[:-1]:
        if not pts or math.dist(p[:2], pts[-1]) >= 0.05:
            pts.append((round(p[0], 2), round(p[1], 2)))
    while math.dist(pts[0], pts[-1]) < 0.05:
        pts.pop()
    return pts


def frame():
    f = load("course_data/frame.json")["square"]
    wgs, utm = osr.SpatialReference(), osr.SpatialReference()
    wgs.ImportFromEPSG(4326)
    wgs.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER)
    utm.ImportFromEPSG(26910)
    x, y, _ = osr.CoordinateTransformation(wgs, utm).TransformPoint(f["center_lon"], f["center_lat"])
    return x, y, f["size_m"]


def layers(size, holes=None):
    """Solid shapes per surface for OPCD, bottom to top. holes: only these holes and the canal beside them."""
    x, y, _ = frame()
    h = size / 2 - EDGE
    inside = ogr.CreateGeometryFromWkt(f"POLYGON(({x - h} {y - h},{x + h} {y - h},{x + h} {y + h},{x - h} {y + h},{x - h} {y - h}))")
    got = {k: [] for k in ORDER}
    for p, g in shapes():
        k = p["surface"]
        if k not in got or p["name"].startswith("cart track"):
            continue
        if holes and not (p["hole"] in holes or p["name"] == "canal"):
            continue
        got[k].append(g)
    out = {}
    for k in ORDER[1:]:
        g = joined(got[k])
        if k in ("fairway", "path"):  # pieces of one surface that nearly meet become one
            g = g.Buffer(0.8).Buffer(-0.8)
        out[k] = solid(rounded(g.Intersection(inside), ROUND.get(k, 0.3)))
    for i, k in enumerate(ORDER[1:]):
        low = out[k]
        for up in (out[u] for u in ORDER[i + 2:]):
            for q in polygons(up):
                if low.Distance(q) < GAP:
                    low = solid(low.Union(q.Intersection(low.Buffer(1.5))).Buffer(GAP / 2 + 0.05).Buffer(-GAP / 2 - 0.05))
        out[k] = low
    # Rough: a band around everything in play, carried up to any water within 15 m and 2 m under it.
    # Pieces with nothing in play are dropped, so no thin strips are left on a far bank.
    # The car park and cart lot do not count as play, or rough would run across the highway.
    lots = joined([g for p, g in shapes() if p.get("lot")]).Buffer(1.5)
    play = joined([out[k] for k in ORDER[1:-1]]).Difference(lots)
    lake = out["water"]
    band = play.Buffer(ROUGH + 15).Buffer(-15).Union(lake).Buffer(15).Buffer(-15).Intersection(play.Buffer(ROUGH + 25))
    keep = [solid(q.Buffer(2)).Intersection(q.Union(lake)) for q in polygons(band.Difference(lake)) if q.Intersects(play)]
    out["rough"] = solid(rounded(joined(keep), 1).Intersection(inside)).SimplifyPreserveTopology(0.1)
    return {k: [q for q in polygons(out[k].SimplifyPreserveTopology(0.01)) if q.GetArea() > (0.5 if k == "bunker" else 5)] for k in ORDER}


def faults(got, size):
    """Everything in the finished layers that breaks one of V4's shape rules."""
    x, y, _ = frame()
    bad = []
    flat = [(k, i, g) for k in ORDER for i, g in enumerate(got[k], 1)]
    for k, i, g in flat:
        name, e = f"{k} {i}", g.GetEnvelope()
        if not g.IsValid() or g.GetGeometryCount() != 1:
            bad.append(f"{name}: not one simple closed outline")
        if min(e[0] - x, x - e[1], e[2] - y, y - e[3]) < EDGE - 0.1 - size / 2:
            bad.append(f"{name}: too close to the square's edge")
        n = nodes(g)
        if min(math.dist(a, b) for a, b in zip(n, n[1:] + n[:1])) < 0.045:
            bad.append(f"{name}: repeated nodes")
        if k in ROUND:
            inset = polygons(g.Buffer(-0.18))
            if len(inset) != 1 or len(polygons(g.Buffer(0.12))[0].GetGeometryRef(0).GetPoints()) < 4:
                bad.append(f"{name}: the 18 cm inset breaks it up")
    for n, (k, i, g) in enumerate(flat):
        for m, j, h in flat[n + 1:]:
            d = g.Distance(h)
            if k == m and d < (1 if k == "rough" else 0.3):
                bad.append(f"{k} {i} and {j}: {d:.2f} m apart")
            elif k != m and 0 < d < GAP - 0.05:
                bad.append(f"{k} {i} and {m} {j}: {d:.2f} m gap")
            elif k != m and d == 0 and not polygons(g.Intersection(h).Buffer(-0.15)):
                bad.append(f"{k} {i} and {m} {j}: only just touch")
    return bad


def uncoloured(path):
    """Read the finished file back: every path must carry its own layer's palette colour in both places."""
    bad, ns = [], "{http://www.w3.org/2000/svg}"
    colour = {LABEL.get(k, k): COLOURS[k].lower() for k in ORDER}
    for layer in ElementTree.parse(path).getroot().iter(ns + "g"):
        want = colour[layer.get("id").removeprefix("layer_")]
        for p in layer.iter(ns + "path"):
            style = dict(s.split(":") for s in (p.get("style") or "").split(";") if s)
            if p.get("fill") != want or style.get("fill") != want:
                bad.append(f"{p.get('id')}: does not carry its own colour {want}")
    return bad


def svg(size, out, holes=None):
    x, y, _ = frame()
    west, north = x - size / 2, y + size / 2
    got = layers(size, holes)
    bad = faults(got, size)
    body = []
    for k in ORDER:
        label, colour = LABEL.get(k, k), COLOURS[k].lower()
        # OPCD's converter reads the colour from each path, not from its layer: without this every surface comes out as Rough
        look = f'fill="{colour}" style="fill:{colour};fill-opacity:1;stroke:none"'
        lines = [f'<path id="{label}_{i}" {look} d="M' + "L".join(f"{a - west:.2f},{north - b:.2f}" for a, b in nodes(g)) + 'Z"/>' for i, g in enumerate(got[k], 1)]
        body.append(f'<g inkscape:groupmode="layer" inkscape:label="{label}" id="layer_{label}" fill="{colour}" stroke="none">\n' + "\n".join(lines) + "\n</g>")
    with open(out, "w") as f:
        f.write(f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:inkscape="http://www.inkscape.org/namespaces/inkscape" '
                f'width="{size}mm" height="{size}mm" viewBox="0 0 {size} {size}">\n' + "\n".join(body) + "\n</svg>\n")
    bad += uncoloured(out)
    print("wrote", out, f"for a {size} m square:", {LABEL.get(k, k): len(v) for k, v in got.items()}, "Left out:", LEFT_OUT)
    print("shape faults:", len(bad), *bad, sep="\n  ")
    return len(bad)


if __name__ == "__main__":
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("what", choices=["check", "svg"])
    a.add_argument("--size", type=int, default=frame()[2], help="metres, default from frame.json")
    a.add_argument("--holes", help="only these holes, such as 8,9")
    a.add_argument("--out")
    a = a.parse_args()
    if a.what == "check":
        raise SystemExit(check() > 0)
    holes = {int(h) for h in a.holes.split(",")} if a.holes else None
    name = "holes_" + a.holes.replace(",", "_") if holes else "course"
    raise SystemExit(svg(a.size, a.out or os.path.join(ROOT, "handoff", name + ".svg"), holes) > 0)
