"""Check the FBX files the way Unity will read them, then draw pictures.

  Blender -b --factory-startup --python-exit-code 1 --python tools/check_models.py -- [--pictures DIR]

Reads the raw numbers in each file, flips X like Unity does, and compares with handoff/model_data.json.
"""
import csv
import glob
import json
import math
import os
import sys

import bpy
import numpy as np
from io_scene_fbx import parse_fbx
from mathutils import Matrix, Vector

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
OUT = os.path.join(ROOT, "models", "surroundings")


def unity(path):
    """name -> (origin, corners) in Unity metres, straight from the file."""
    raw = open(path, "rb").read()
    assert not any(p in raw for p in (b"/Users/", b"/tmp/")), "a folder from this computer is in " + path
    root, _ = parse_fbx.parse(path)
    top = {e.id: e for e in root.elems}
    scale = next(p.props[4] for p in top[b"GlobalSettings"].elems[1].elems if p.props[0] == b"UnitScaleFactor") / 100
    head = {p.props[0]: p.props[4] for p in top[b"GlobalSettings"].elems[1].elems if len(p.props) > 4}
    assert (head[b"UpAxis"], head[b"UpAxisSign"], head[b"FrontAxis"], head[b"FrontAxisSign"], head[b"CoordAxis"], head[b"CoordAxisSign"]) == (1, 1, 2, 1, 0, 1)
    mesh, model = {}, {}
    for e in top[b"Objects"].elems:
        if e.id == b"Geometry":
            mesh[e.props[0]] = np.array(next(c for c in e.elems if c.id == b"Vertices").props[0]).reshape(-1, 3)
        if e.id == b"Model":
            t = {p.props[0]: p.props[4:7] for c in e.elems if c.id == b"Properties70" for p in c.elems}
            model[e.props[0]] = (e.props[1].split(b"\0")[0].decode(), t)
    out = {}
    for c in top[b"Connections"].elems:
        if c.props[1] in mesh and c.props[2] in model:
            name, t = model[c.props[2]]
            assert np.allclose(t.get(b"Lcl Rotation", (0, 0, 0)), 0) and np.allclose(t.get(b"Lcl Scaling", (1, 1, 1)), 1), (name, t)
            at = np.array(t.get(b"Lcl Translation", (0, 0, 0)))
            out[name] = ((at * scale) * (-1, 1, 1), ((mesh[c.props[1]] + at) * scale) * (-1, 1, 1))
    return out


def main():
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    data = json.load(open(os.path.join(ROOT, "handoff", "model_data.json")))
    rep = json.load(open(os.path.join(OUT, "positions.json")))
    w, s, z0 = rep["corner"]["west"], rep["corner"]["south"], rep["height_zero_navd88_m"]
    seen = {}
    for f, r in rep["files"].items():
        got = unity(os.path.join(OUT, f))
        assert set(got) == set(r["objects"]), f
        assert max(np.abs(got[k][0] - r["objects"][k]).max() for k in got) < .02, f
        seen.update(got)
    worst = 0
    for b in data["buildings"]:
        at, v = seen[f"building_{b['id']:02d}"]
        # The biggest roof must have a corner at each measured corner, and a point at the measured ridge height.
        q = max(b["parts"], key=lambda q: (q["rect"][2] - q["rect"][0]) * (q["rect"][3] - q["rect"][1]))
        x0, y0, x1, y1 = q["rect"]
        u = np.array(q["along"])
        half = {"gable_x": (y1 - y0) / 2 * (1 + 2 * abs(q["ridge_offset"])), "gable_y": (x1 - x0) / 2 * (1 + 2 * abs(q["ridge_offset"])), "hip": min(x1 - x0, y1 - y0) / 2}
        top = q["eave"] + q["pitch"] * half[q["kind"]] if q["kind"] != "flat" else q["z"] + abs(q["slope_x"]) * (x1 - x0) / 2 + abs(q["slope_y"]) * (y1 - y0) / 2
        plan = [np.array(q["mid"]) + u * x + np.array([-u[1], u[0]]) * y - (w, s) for x in (x0, x1) for y in (y0, y1)]
        miss = max(np.abs(v[:, 1] - top + z0).min(), *(np.hypot(*(v[:, [0, 2]] - c).T).min() for c in plan))
        worst = max(worst, miss)
    print(f"{len(data['buildings'])} buildings: farthest any main roof corner or ridge sits from the measured one, {worst:.3f} m")
    for i, q in enumerate(data["power_line"]["poles"]):
        at, v = seen[f"highway_pole_{i + 1:02d}"]
        assert np.abs(at - (q["e"] - w, q["ground"] - z0, q["n"] - s)).max() < .02
    branch = json.load(open(os.path.join(ROOT, "handoff", "service_lines.json")))
    for name, q in branch["poles"].items():
        at, v = seen[f"branch_pole_{name}" + ("_place_estimated" if q["hidden_in_trees"] else "")]
        assert np.abs(at - (q["e"] - w, q["ground"] - z0, q["n"] - s)).max() < .02, name
    for q in branch["wires"]:
        v = seen[f"branch_wires_{q['from']}_to_{q['to']}"][1]
        for end in ("start", "end"):
            e, n, z = q[end]
            assert np.linalg.norm(v - (e - w, z - z0, n - s), axis=1).min() < .05, (q["from"], q["to"], q["wire"])
    print(f"{len(branch['poles'])} branch poles and {len(branch['wires'])} wires at the measured spots")
    for name, h in (("canal_bridge_by_green_1", 486.78), ("canal_bridge_by_9", 487.0)):
        top = seen[name + "_deck"][1][:, 1].max()
        assert abs(top + z0 - h) < .001
        print(f"{name}: deck top at Y {top:.5f}")
    print("poles at the measured spots; triangles", {k: r["triangles"] for k, r in rep["files"].items()})
    if "--pictures" not in args:
        return
    # Read back through Blender's own importer, so textures and faces are tested too.
    out = args[args.index("--pictures") + 1]
    bpy.ops.wm.read_factory_settings(use_empty=True)
    for f in rep["files"]:
        bpy.ops.import_scene.fbx(filepath=os.path.join(OUT, f))
    with open(os.path.join(ROOT, "models", "course_props.csv")) as f:  # the carts and first-tee buildings, stood where the list says
        for p in csv.DictReader(f):
            path = os.path.join(ROOT, "models", "clubhouse" if p["asset"] in ("Clubhouse", "Teal") else "carts", p["asset"] + "_LOD0.fbx")
            bpy.ops.import_scene.fbx(filepath=path)
            for o in bpy.context.selected_objects:
                o.location = (-float(p["x_from_west_m"]), -float(p["z_from_south_m"]), float(p["navd88_m"]) - z0)
    bpy.context.view_layer.update()
    for o in list(bpy.data.objects):  # the files hold everything turned half way round for Unity
        o.matrix_world = Matrix.Rotation(math.pi, 4, "Z") @ o.matrix_world
    lost = [i.name for i in bpy.data.images if not i.has_data and not i.size[0]]
    print("pictures not found:", lost)
    sc = bpy.context.scene
    W = np.load(os.path.join(out, "ground.npy")) + (0, 0, 474.0 - z0)  # x, y, z grid in the square's metres
    n = W.shape[0]
    m = bpy.data.meshes.new("ground")
    m.from_pydata(W.reshape(-1, 3).tolist(), [], [(i * n + j, i * n + j + 1, (i + 1) * n + j + 1, (i + 1) * n + j) for i in range(n - 1) for j in range(n - 1)])
    g = bpy.data.objects.new("ground", m)
    mat = bpy.data.materials.new("grass")
    mat.use_nodes = True
    mat.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (.09, .15, .035, 1)
    mat.node_tree.nodes["Principled BSDF"].inputs["Specular IOR Level"].default_value = 0
    m.materials.append(mat)
    # Gravel wherever the traced paths and lots are.
    stone = bpy.data.materials.new("gravel")
    stone.use_nodes = True
    nodes, links = stone.node_tree.nodes, stone.node_tree.links
    noise, ramp, spot = nodes.new("ShaderNodeTexNoise"), nodes.new("ShaderNodeValToRGB"), nodes.new("ShaderNodeTexCoord")
    noise.inputs["Scale"].default_value, noise.inputs["Detail"].default_value = 38, 6
    ramp.color_ramp.elements[0].position, ramp.color_ramp.elements[1].position = .3, .7
    ramp.color_ramp.elements[0].color, ramp.color_ramp.elements[1].color = (.20, .18, .15, 1), (.40, .36, .295, 1)
    links.new(spot.outputs["Object"], noise.inputs["Vector"])
    links.new(noise.outputs["Fac"], ramp.inputs["Fac"])
    links.new(ramp.outputs["Color"], nodes["Principled BSDF"].inputs["Base Color"])
    nodes["Principled BSDF"].inputs["Specular IOR Level"].default_value = 0
    m.materials.append(stone)
    mid = (W[:-1, :-1, :2] + W[1:, 1:, :2]).reshape(-1, 2) / 2
    kind = np.zeros(len(mid), int)
    for path in glob.glob(os.path.join(ROOT, "shapes", "*.geojson")):
        for f in json.load(open(path))["features"]:
            if f["properties"]["surface"] == "path":
                p = np.array(f["geometry"]["coordinates"][0]) - (w, s)
                odd = np.zeros(len(mid), bool)
                for (ax, ay), (bx, by) in zip(p[:-1], p[1:]):
                    if ay != by:
                        odd ^= ((ay > mid[:, 1]) != (by > mid[:, 1])) & (mid[:, 0] < (bx - ax) * (mid[:, 1] - ay) / (by - ay) + ax)
                kind[odd] = 1
    m.polygons.foreach_set("material_index", kind)
    m.polygons.foreach_set("use_smooth", [True] * len(m.polygons))
    sc.collection.objects.link(g)
    sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
    sun.data.energy, sun.rotation_euler = 3.5, (math.radians(48), 0, math.radians(150))
    sc.collection.objects.link(sun)
    sc.world = bpy.data.worlds.new("w")
    sc.world.use_nodes = True
    sc.world.node_tree.nodes["Background"].inputs[0].default_value = (.45, .62, .9, 1)
    sc.world.node_tree.nodes["Background"].inputs[1].default_value = .8
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    cam.data.clip_end = 3000
    sc.collection.objects.link(cam)
    sc.camera = cam
    sc.render.engine = "BLENDER_EEVEE"
    sc.view_settings.view_transform = "Standard"
    sc.render.resolution_x, sc.render.resolution_y = 1600, 900
    for name, eye, look, lens in json.load(open(os.path.join(out, "views.json"))):
        eye, look = (Vector(v) + Vector((0, 0, 474.0 - z0)) for v in (eye, look))  # the views were written for a zero of 474
        cam.location, cam.data.lens = eye, lens
        cam.rotation_euler = (Vector(look) - Vector(eye)).to_track_quat("-Z", "Y").to_euler()
        sc.render.filepath = os.path.join(out, name + ".png")
        bpy.ops.render.render(write_still=True)


main()
