"""Blender 5.1.2: run with -- build or -- check and optional render directory."""
from math import tau
from pathlib import Path
from unittest.mock import patch
import sys

import bpy
import numpy as np
from io_scene_fbx import export_fbx_bin, parse_fbx
from mathutils import Matrix, Vector

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent)]
from prop_mesh import atlas
from tractor import Part, HUBS, COLORS, chassis, wheel
from rider import rider

FBX = HERE/"MowerGuy.fbx"
PNG = HERE/"EG_Mower.png"
# Preconvert geometry and translations so FBX transform nodes have no rotations.
Y_UP = Matrix(((1,0,0,0), (0,0,1,0), (0,-1,0,0), (0,0,0,1)))


def pivot(name, xyz=(0,0,0), parent=None):
    obj = bpy.data.objects.new(name, None)
    bpy.context.collection.objects.link(obj)
    obj.parent = parent
    obj.location = Y_UP @ Vector(xyz)
    return obj


def build():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    atlas(PNG, 0, COLORS)
    root = pivot("MowerGuy")
    hubs = {name:pivot(name, xyz, root) for name,xyz in HUBS.items()}
    material = None
    for low in (False, True):
        body = Part(low)
        chassis(body)
        rider(body)
        parts = [(root,"Tractor",body)] + [(obj,name,wheel(name,low)) for name,obj in hubs.items()]
        for parent,name,part in parts:
            obj = part.object(f"{name}_LOD{int(low)}", PNG)
            obj.parent = parent
            obj.data.transform(Y_UP)
            for index in part.smooth:
                obj.data.polygons[index].use_smooth = True
            if material is None:
                material = obj.data.materials[0]
            else:
                obj.data.materials[0] = material
    # Path mode alone still writes the local absolute image path in the video record.
    with patch.object(export_fbx_bin, "_gen_vid_path", return_value=(PNG.name, PNG.name)):
        bpy.ops.export_scene.fbx(filepath=str(FBX), object_types={'MESH','EMPTY'},
            apply_scale_options='FBX_SCALE_UNITS', use_space_transform=False,
            axis_forward='-Z', axis_up='Y', use_triangles=True, bake_anim=False,
            path_mode='RELATIVE', use_metadata=False)


def properties(element):
    return {p.props[0]:p.props[4:] for group in element.elems if group.id==b"Properties70"
            for p in group.elems}


def check_raw():
    raw = FBX.read_bytes()
    assert all(p not in raw for p in (b"/Users/", b"/tmp/", b"/private/", b"C:\\"))
    root,_ = parse_fbx.parse(str(FBX))
    top = {e.id:e for e in root.elems}
    header = properties(top[b"GlobalSettings"])
    assert [header[k][0] for k in (b"UnitScaleFactor",b"UpAxis",b"UpAxisSign",b"FrontAxis",
                                   b"FrontAxisSign",b"CoordAxis",b"CoordAxisSign")] == [100,1,1,2,1,0,1]
    nodes, geometry = {}, {}
    links = {c.props[1]:c.props[2] for c in top[b"Connections"].elems if c.props[0]==b"OO"}
    for elem in top[b"Objects"].elems:
        assert not elem.id.startswith(b"Animation")
        if elem.id == b"Geometry":
            coords = next(q.props[0] for q in elem.elems if q.id==b"Vertices")
            geometry[elem.props[0]] = np.asarray(coords).reshape(-1,3)
        if elem.id != b"Model":
            continue
        name = elem.props[1].split(b"\0")[0].decode()
        props = properties(elem)
        assert np.allclose(props.get(b"Lcl Rotation",[0,0,0]),0), (name,props)
        assert np.allclose(props.get(b"Lcl Scaling",[1,1,1]),1), name
        # Mirror FBX X for Unity. FL is the driver's left, forward is +Z.
        xyz = np.asarray(props.get(b"Lcl Translation",[0,0,0])) * [-1,1,1]
        nodes[elem.props[0]] = (name,xyz)
    assert len(nodes)==15 and len(geometry)==10
    transform = {name:(nodes.get(links[k],(None,None))[0],xyz) for k,(name,xyz) in nodes.items()}
    assert transform["MowerGuy"][0] is None and np.allclose(transform["MowerGuy"][1],0)
    for name,(x,y,r) in HUBS.items():
        parent,xyz = transform[name]
        assert parent=="MowerGuy" and np.allclose(xyz,[-x,r,-y]), (name,xyz)
        print("Unity",name,xyz)
    for token,points in geometry.items():
        name,offset = nodes[links[token]]
        parent = transform[name][0]
        assert np.allclose(offset,0)
        if parent in HUBS:
            assert name.startswith(parent+"_LOD")
            radius = HUBS[parent][2]
            distance = np.linalg.norm(points[:,1:],axis=1)
            assert abs(distance.max()-radius)<.0001
            assert abs(points[:,1].min()+radius)<1e-6
            assert abs(np.ptp(points[:,1])*.5-radius)<1e-6
        else:
            assert parent=="MowerGuy" and name.startswith("Tractor_LOD")
            assert points[:,2].max()>1 and points[:,2].min()>-.9
            assert 1.66 < points[:,1].max() < 1.73


def check():
    check_raw()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=str(FBX), use_image_search=False, use_anim=False)
    scene = bpy.context.scene
    root = scene.objects["MowerGuy"]
    assert len(scene.objects)==15 and root.parent is None and root.location.length<1e-5
    for name,(x,y,r) in HUBS.items():
        hub = scene.objects[name]
        assert hub.parent == root and len(hub.children)==2
        assert (hub.matrix_world.translation-Vector((x,y,r))).length<.0001
        assert (hub.matrix_world.to_3x3() @ Vector((1,0,0))-Vector((1,0,0))).length<.0001
        for level in (0,1):
            obj = scene.objects[f"{name}_LOD{level}"]
            assert obj.parent == hub and obj.location.length < 1e-6
            verts = np.asarray([v.co for v in obj.data.vertices])
            original = np.array(obj.matrix_world)
            for step in range(49):
                hub.rotation_euler.x = tau*step/48
                bpy.context.view_layer.update()
                matrix = np.array(obj.matrix_world)
                z = verts @ matrix[2,:3] + matrix[2,3]
                assert abs(z.min()) < (.01 if level else .002), (name, level, step, z.min())
                assert np.allclose(matrix[:,3], original[:,3])
            assert np.allclose(matrix, original, atol=.00001)
            hub.rotation_euler.x = 0
            bpy.context.view_layer.update()
    for level in (0,1):
        parts = [o for o in scene.objects if o.name.endswith(f"_LOD{level}")]
        assert len(parts)==5 and scene.objects[f"Tractor_LOD{level}"].parent==root
        mat, = {o.data.materials[0] for o in parts}
        img, = [n.image for n in mat.node_tree.nodes if n.type=="TEX_IMAGE"]
        assert Path(bpy.path.abspath(img.filepath)).resolve()==PNG and tuple(img.size)==(1024,1024)
        assert all(len(o.data.uv_layers)==1 and len(o.data.materials)==1 for o in parts)
        assert all(len(p.vertices)==3 and p.area>1e-11 for o in parts for p in o.data.polygons)
        tri = sum(len(o.data.polygons) for o in parts)
        points = np.array([o.matrix_world @ v.co for o in parts for v in o.data.vertices])
        bounds = np.ptp(points,axis=0)
        print(f"LOD{level}: {tri} triangles, width/length/height {bounds}", flush=True)
        assert tri <= (25000,4000)[level]
        assert abs(points[:,2].min())<.0002 and np.allclose(bounds,[1.28,1.88,1.70],atol=.06)


def render(folder):
    folder.mkdir(exist_ok=True,parents=True)
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.samples = 16
    scene.cycles.use_denoising = True
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Medium High Contrast"
    scene.world = bpy.data.worlds.new("Daylight")
    world = scene.world.node_tree
    bg = world.nodes.get("Background")
    bg.inputs["Color"].default_value = (.66,.78,.96,1)
    bg.inputs["Strength"].default_value = 1.15
    bpy.ops.object.light_add(type="SUN")
    sun = bpy.context.object
    sun.rotation_euler = Vector((-4,5,-6)).to_track_quat('-Z','Y').to_euler()
    sun.data.energy = 3.6
    sun.data.angle = .21
    sun.data.color = (1,.86,.71)
    bpy.ops.mesh.primitive_plane_add(size=1000)
    floor = bpy.context.object
    floor.location.z = -.0002
    mat = bpy.data.materials.new("Ground")
    graph = mat.node_tree
    shader = graph.nodes.get("Principled BSDF")
    noise = graph.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 39
    noise.inputs["Detail"].default_value = 5
    coord = graph.nodes.new("ShaderNodeTexCoord")
    ramp = graph.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = (.033,.074,.019,1)
    ramp.color_ramp.elements[1].color = (.22,.296,.087,1)
    graph.links.new(coord.outputs["Object"], noise.inputs["Vector"])
    graph.links.new(noise.outputs["Fac"], ramp.inputs[0])
    graph.links.new(ramp.outputs[0], shader.inputs["Base Color"])
    bump = graph.nodes.new("ShaderNodeBump")
    bump.inputs["Distance"].default_value = .009
    bump.inputs["Strength"].default_value = .34
    graph.links.new(noise.outputs["Fac"], bump.inputs["Height"])
    graph.links.new(bump.outputs["Normal"], shader.inputs["Normal"])
    floor.data.materials.append(mat)
    bpy.ops.object.camera_add()
    camera = scene.camera = bpy.context.object
    target = Vector((-.04,-.092,.84))
    for name,eye,lens,level in (("Front",(0,-5,1.96),58,0), ("Side",(5,0,2.03),58,0),
                                ("ThreeQuarter",(3.39,-4.6,2.32),68,0),
                                ("FarDetail",(3.39,-4.6,2.32),68,1),
                                ("SixtyMetres",(48,-36,1.62),31,1)):
        far = name=="SixtyMetres"
        for obj in scene.objects:
            if "_LOD" in obj.name:
                obj.hide_render = obj.name.endswith(f"_LOD{1-level}")
        camera.location = eye
        camera.rotation_euler = (target-camera.location).to_track_quat('-Z','Y').to_euler()
        camera.data.lens = lens
        scene.cycles.samples = 4 if far else 16
        scene.render.resolution_x,scene.render.resolution_y = (3840,2160) if far else (1440,1080)
        scene.render.resolution_percentage = 100
        scene.render.filepath = str(folder/(name+".png"))
        bpy.ops.render.render(write_still=True)


if __name__=="__main__":
    mode,*output = sys.argv[sys.argv.index("--")+1:]
    assert mode in ("build","check")
    if mode=="build":
        build()
    check()
    if output:
        render(Path(output[0]))
