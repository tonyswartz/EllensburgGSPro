"""Run with blender -b --factory-startup --python-exit-code 1 -P models/course_props.py -- build|build-buildings|check [render_dir]."""
from pathlib import Path
import json
import csv
import io
from unittest.mock import patch
import sys
import bpy
from mathutils import Matrix, Vector
from io_scene_fbx import export_fbx_bin, parse_fbx

ROOT = Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
from prop_mesh import atlas
from prop_carts import cart
from prop_buildings import (main_building, teal, CLUB, TEAL, TEAL_FRAME,
                            BAY_BACK, BAY_FRONT, BAY_END, SLAB, PARKED,
                            DECK_TOP, DECK_TEE, DECK_HILL, DECK_OUT)

SURVEY = json.loads((ROOT.parent/"handoff"/"surroundings.json").read_text())
ASSETS = ("Fir", "Clay", "Flats", "Clubhouse", "Teal")


def clear():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def build(index, low, path, texture):
    clear()
    if index < 3:
        mesh = cart(index,low)
    elif index == 3:
        mesh = main_building(SURVEY,low)
    else:
        mesh = teal(low)
    obj = mesh.object(path.stem,texture)
    # Match tools/terrain.py. After Blender import, -X is east and -Y north.
    # Baked FBX axes before Unity converts handedness: -X east, +Z north.
    if index >= 3:
        obj.data.transform(Matrix.Diagonal((-1, -1, 1, 1)))
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    # Blender also writes absolute source paths in RELATIVE mode. Keep both
    # fields portable in public exports. Only one texture is used per file.
    with patch.object(export_fbx_bin, '_gen_vid_path', return_value=(texture.name,texture.name)):
        bpy.ops.export_scene.fbx(filepath=str(path), use_selection=True, object_types={'MESH'},
            apply_scale_options='FBX_SCALE_UNITS', bake_space_transform=True,
            axis_forward='-Z',axis_up='Y', use_triangles=True, bake_anim=False,
            path_mode='RELATIVE',use_metadata=False)


def check(index, low, path, texture):
    clear()
    root,_ = parse_fbx.parse(str(path))
    settings = {p.props[0]:p.props[-1] for e in root.elems if e.id==b"GlobalSettings"
                for group in e.elems for p in group.elems}
    assert (settings[b"UpAxis"], settings[b"UpAxisSign"], settings[b"UnitScaleFactor"]) == (1,1,100)
    assert b"/Users/" not in path.read_bytes()
    bpy.ops.import_scene.fbx(filepath=str(path),use_image_search=False,bake_space_transform=True)
    obj, = bpy.context.scene.objects
    assert obj.type == 'MESH' and obj.location.length < .0001
    assert (obj.scale-Vector((1,1,1))).length < .0001
    data = obj.data
    if index == 3:
        # Catch a 180-degree turn or lost north wing even if overall bounds match.
        for part in SURVEY["buildings_by_hand"]:
            for e,n in part["corners"]:
                target = Vector((CLUB[0]-e, CLUB[1]-n, part["roof_navd88_m"]-CLUB[2]))
                assert min((v.co-target).length for v in data.vertices) < .001
    if index == 4:
        # Cast from the tee side after reimport. A solid face at the old garage
        # door line, a missing cart or a floor above the tires fails this check.
        def hit(x, y, z, direction):
            to_mesh = Matrix.Diagonal((-1,-1,1,1)) @ TEAL_FRAME
            origin = to_mesh @ Vector((x,y,z))
            ray = to_mesh.to_3x3() @ Vector(direction)
            ok, point, _, _ = obj.ray_cast(origin,ray)
            assert ok
            return to_mesh.inverted() @ point
        for x,y,_ in PARKED:
            nose = hit(7,y,SLAB+.59,(-1,0,0))
            assert x+.78 < nose.x < min(BAY_FRONT,x+1.20), nose
        for y in (-4.10,-1.19,2.96):
            assert hit(7,y,.55,(-1,0,0)).x < BAY_BACK+.20
            assert abs(hit(5.27,y,1,(0,0,-1)).z-SLAB) < .001
        assert abs(hit(0,0,8,(0,0,-1)).z+TEAL[2]-494.664)<.001
        # The measured deck: level to its edges, open air under the tee end, doors in the wall behind it.
        for x in (DECK_HILL+.20,.8,DECK_TEE-.20):
            assert abs(hit(x,DECK_OUT-.25,3.2,(0,0,-1)).z-DECK_TOP) < .003
        assert BAY_END-.02 < hit(DECK_TEE-.6,9.5,1.6,(0,-1,0)).y < BAY_END+.02
        assert BAY_END+.10 < hit(.45,DECK_OUT-.3,DECK_TOP+1.5,(0,-1,0)).y < BAY_END+.20
    mat, = data.materials
    img, = [node.image for node in mat.node_tree.nodes if node.type == 'TEX_IMAGE']
    assert Path(bpy.path.abspath(img.filepath)).resolve() == texture
    assert tuple(img.size) == (1024,1024) and len(data.uv_layers)==1
    assert all(len(p.vertices)==3 and p.area>1e-10 for p in data.polygons)
    tri = len(data.polygons)
    bounds = [obj.matrix_world @ Vector(v) for v in obj.bound_box]
    center = sum(bounds,Vector())/8
    size = [max(p[i] for p in bounds)-min(p[i] for p in bounds) for i in range(3)]
    print(path.stem,tri,"triangles",*[round(v,4) for v in size],"center",center,flush=True)
    assert abs(min(v.z for v in bounds))<.001 and abs(center.x)<.07 and abs(center.y)<.02
    # The main building's metal gutters project beyond the low-detail fascia.
    main_bounds = (38.70,44.85,5.37) if low else (38.735,44.872,5.37)
    expected = (1.23,2.36,1.85) if index<3 else (main_bounds if index==3 else (18.47,18.2,6.86))
    assert all(abs(d-t)<(.10 if index<3 else .015) for d,t in zip(size,expected))
    if index<3:
        assert tri<2000 if low else 5000<=tri<=8000
    else:
        assert tri < 15000
    return obj,tri


def render(obj,index,path):
    if index >= 3:
        # Turn the model toward the east-facing studio light after all file checks.
        obj.rotation_euler.z = 3.14159265
    scene = bpy.context.scene
    scene.render.engine = 'CYCLES'
    scene.cycles.samples = 12
    scene.cycles.use_denoising = True
    scene.render.resolution_x,scene.render.resolution_y = 1080,810
    scene.render.resolution_percentage = 100
    scene.world = bpy.data.worlds.new("Outside")
    scene.world.color = (.81,.88,1.0)
    scene.view_settings.view_transform = 'AgX'
    scene.view_settings.look = 'AgX - Medium High Contrast'
    bpy.ops.object.light_add(type='SUN',location=(6,-4,8))
    sun = bpy.context.object
    sun.data.energy = 3.2
    sun.data.color = (1,.89,.75)
    sun.data.angle = .16
    sun.rotation_euler = Vector((5 if index==1 else -6,-1 if index>=3 else 3,-7)).to_track_quat('-Z','Y').to_euler()
    bpy.ops.mesh.primitive_plane_add(size=600)
    plane = bpy.context.object
    plane.location.z = -.002
    floor = bpy.data.materials.new("Studio")
    floor.use_nodes = True
    floor.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (.14,.17,.18,1)
    plane.data.materials.append(floor)
    if index==3:
        # Show the exposed NE garden elevation, hiding the buried foundation.
        plane.location.z = 1.93
    bpy.ops.object.camera_add()
    camera = scene.camera = bpy.context.object
    camera.data.type = 'ORTHO'
    camera.data.ortho_scale = (3.64,3.64,3.64,56,26)[index]
    target = Vector((0,0,(.91,.91,.91,3.2,3.3)[index]))
    eye = ((4,-5,2.3),(-3.6,-5,2.3),(5,-4,1.8),(36,17,19),(30,9,15))[index]
    camera.location = target+Vector(eye)
    camera.rotation_euler = (-Vector(eye)).to_track_quat('-Z','Y').to_euler()
    scene.render.filepath = str(path)
    bpy.ops.render.render(write_still=True)


def placement(mode):
    rows = io.StringIO()
    writer = csv.writer(rows,lineterminator="\n")
    writer.writerow(["asset","easting_m","northing_m","navd88_m","x_from_west_m","z_from_south_m"])
    carts = [(p["e"],p["n"],p["ground_navd88_m"]) for p in SURVEY["old_golf_carts"]]
    for name,(e,n,h) in zip(ASSETS,[*carts,CLUB,TEAL],strict=True):
        writer.writerow([name, e, n, h, round(e-679878.31,2), round(n-5209551.51,2)])
    path = ROOT/"course_props.csv"
    if mode == "build":
        path.write_text(rows.getvalue())
    assert path.read_text() == rows.getvalue()

    # Footprint for trimming the interpolated bank out of the parking bays.
    outline = io.StringIO()
    writer = csv.writer(outline,lineterminator="\n")
    writer.writerow(["easting_m","northing_m","x_from_west_m","z_from_south_m","terrain_navd88_m","terrain_unity_y"])
    for x,y in ((BAY_BACK,-BAY_END),(BAY_FRONT,-BAY_END),(BAY_FRONT,BAY_END),(BAY_BACK,BAY_END)):
        delta = TEAL_FRAME @ Vector((x,y,0))
        e,n = TEAL[0]+delta.x, TEAL[1]+delta.y
        writer.writerow([round(e,3),round(n,3),round(e-679878.31,3),round(n-5209551.51,3),
                         TEAL[2],round(TEAL[2]-457.663157545,6)])
    path = ROOT/"teal_bays.csv"
    if mode in ("build","build-buildings"):
        path.write_text(outline.getvalue())
    assert path.read_text() == outline.getvalue()


def main(mode, render_dir=None):
    assert mode in ('build','build-buildings','check')
    placement(mode)
    if render_dir:
        Path(render_dir).mkdir(parents=True,exist_ok=True)
    for i,name in enumerate(ASSETS):
        folder = ROOT/("carts" if i<3 else "clubhouse")
        texture = folder/("EG_"+(name if i<3 else 'Buildings')+".png")
        if mode=='build' and i<4:
            atlas(texture,i)
        for low in (False,True):
            path = folder/f"{name}_LOD{int(low)}.fbx"
            if mode=='build' or (mode=='build-buildings' and i>=3):
                build(i,low,path,texture)
            obj,tri = check(i,low,path,texture)
            if low:
                assert tri < full*.55
            else:
                full = tri
            if render_dir and (mode!='build-buildings' or i>=3):
                render(obj,i,Path(render_dir)/(path.stem+'.png'))


if __name__=='__main__':
    main(*sys.argv[sys.argv.index('--')+1:])
