# A realistic brown bear for the site (replaces the low-poly one).
#   blender --background --factory-startup --python make_bear_real.py -- <out.glb> [preview_dir]
# Anatomy from metaballs (body, head, four legs as separate parts so the page can walk it),
# a shaggy surface from displacement, and fur colour + strand normals baked from a procedural shader.
import bpy, bmesh, sys, os, math, random
from mathutils import Vector, Quaternion

args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT = args[0] if args else os.path.join(os.path.dirname(__file__), "..", "models", "bear.glb")
TEX = 1024

for o in list(bpy.data.objects):
    bpy.data.objects.remove(o, do_unlink=True)
sc = bpy.context.scene
sc.render.engine = "CYCLES"
sc.cycles.device = "CPU"
sc.cycles.samples = 4

def link(o):
    sc.collection.objects.link(o)
    return o

def quat_x_to(d):
    return Vector((1, 0, 0)).rotation_difference(d.normalized())

def meta(name, parts, res=0.022):
    """Sculpt a part from overlapping volumes fused by a voxel remesh.
    parts: ('e', center, (rx, ry, rz)) ellipsoid or ('c', a, b, r) capsule (a chain of spheres)."""
    obs = []
    def sphere(c, r3):
        bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=16, radius=1, location=c)
        o = bpy.context.active_object
        o.scale = r3
        obs.append(o)
    for p in parts:
        if p[0] == "e":
            sphere(p[1], p[2])
        else:
            _, a, b, r = p
            a, b = Vector(a), Vector(b)
            n = max(2, int((b - a).length / (r * 0.35)) + 1)
            for i in range(n):
                sphere(a.lerp(b, i / (n - 1)), (r, r, r))
    bpy.ops.object.select_all(action="DESELECT")
    for o in obs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = obs[0]
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    bpy.ops.object.join()
    ob = bpy.context.view_layer.objects.active
    ob.name = name.replace("MB", "")
    m = ob.modifiers.new("Remesh", "REMESH")
    m.mode = "VOXEL"; m.voxel_size = res * 0.55
    bpy.ops.object.modifier_apply(modifier=m.name)
    # blend the joins into one muscular form
    m = ob.modifiers.new("Blend", "CORRECTIVE_SMOOTH")
    m.factor = 1.0; m.iterations = 18; m.use_only_smooth = True
    bpy.ops.object.modifier_apply(modifier=m.name)
    # origin back to the world origin so set_origin works in world space
    bpy.ops.object.origin_set(type="ORIGIN_CURSOR")
    return ob

def mod_apply(ob, kind, **kw):
    m = ob.modifiers.new(kind, kind)
    for k, v in kw.items():
        setattr(m, k, v)
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.modifier_apply(modifier=m.name)

def fur_surface(ob, tris, shag=0.014, seed=1):
    # shaggy fur clumps: a stretched noise pushes the surface in and out
    tex = bpy.data.textures.new(ob.name + "Shag", "CLOUDS")
    tex.noise_scale = 0.045
    tex.noise_depth = 3
    mod_apply(ob, "SMOOTH", factor=0.6, iterations=6)
    mod_apply(ob, "DISPLACE", texture=tex, strength=shag, mid_level=0.5)
    mod_apply(ob, "SMOOTH", factor=0.3, iterations=1)
    n = len(ob.data.polygons)
    if n > tris:
        mod_apply(ob, "DECIMATE", ratio=tris / n)
    for p in ob.data.polygons:
        p.use_smooth = True

def set_origin(ob, point):
    point = Vector(point)
    ob.data.transform(__import__("mathutils").Matrix.Translation(-point))
    ob.location = point

# ---------------------------------------------------------------- anatomy (front is -Y, ground z = 0)
PARTS = [
    ("e", (0, 0.08, 0.80), (0.38, 0.72, 0.37)),      # barrel
    ("e", (0, -0.34, 1.02), (0.31, 0.34, 0.27)),     # shoulder hump
    ("e", (0, -0.58, 0.76), (0.31, 0.3, 0.36)),      # chest
    ("e", (0, 0.62, 0.80), (0.34, 0.36, 0.34)),      # rump
    ("e", (0, 0.12, 0.57), (0.3, 0.55, 0.2)),        # belly sag
    ("e", (0, -0.5, 0.52), (0.25, 0.22, 0.16)),      # brisket ruff
    ("c", (0, -0.62, 0.92), (0, -0.95, 0.9), 0.22),  # neck
    ("e", (0, 0.97, 0.86), (0.07, 0.07, 0.06)),      # tail
    ("e", (0, -1.07, 0.92), (0.2, 0.21, 0.19)),      # cranium
    ("e", (0.11, -1.06, 0.86), (0.12, 0.14, 0.13)),  # cheeks
    ("e", (-0.11, -1.06, 0.86), (0.12, 0.14, 0.13)),
    ("c", (0, -1.16, 0.87), (0, -1.38, 0.83), 0.085),  # muzzle
    ("e", (0, -1.27, 0.785), (0.07, 0.11, 0.045)),   # lower jaw
    ("e", (0.135, -1.02, 1.08), (0.055, 0.035, 0.055)),  # ears
    ("e", (-0.135, -1.02, 1.08), (0.055, 0.035, 0.055)),
]
for s_, side in ((-1, "L"), (1, "R")):
    x = 0.2 * s_
    PARTS += [
        ("c", (x, -0.52, 0.8), (x * 1.05, -0.56, 0.4), 0.17),          # upper arm
        ("c", (x * 1.05, -0.56, 0.42), (x * 1.05, -0.6, 0.12), 0.13),  # forearm
        ("e", (x * 1.05, -0.565, 0.33), (0.155, 0.14, 0.15)),          # elbow ruff
        ("e", (x * 1.05, -0.66, 0.06), (0.13, 0.18, 0.06)),            # paw
    ]
    x = 0.21 * s_
    PARTS += [
        ("e", (x, 0.58, 0.66), (0.18, 0.28, 0.31)),                    # thigh
        ("c", (x * 1.05, 0.5, 0.42), (x * 1.05, 0.62, 0.13), 0.125),   # shin
        ("e", (x * 1.05, 0.56, 0.06), (0.12, 0.2, 0.06)),              # hind foot
    ]
body = meta("BodyMB", PARTS, res=0.016)
fur_surface(body, 30000, 0.013, 1)

# skeleton: a spine, the head and one bone per leg (the page swings them)
arm_data = bpy.data.armatures.new("BearRig")
rig = link(bpy.data.objects.new("BearRig", arm_data))
bpy.ops.object.select_all(action="DESELECT")
rig.select_set(True); bpy.context.view_layer.objects.active = rig
bpy.ops.object.mode_set(mode="EDIT")
eb = arm_data.edit_bones
def bone(name, h, t, parent=None):
    b = eb.new(name); b.head = h; b.tail = t; b.roll = 0
    if parent: b.parent = eb[parent]
    return b
bone("Spine", (0, 0.75, 0.86), (0, -0.62, 0.9))
bone("Head", (0, -0.8, 0.92), (0, -1.38, 0.88), "Spine")
bone("LegFL", (-0.2, -0.52, 0.84), (-0.21, -0.6, 0.08), "Spine")
bone("LegFR", (0.2, -0.52, 0.84), (0.21, -0.6, 0.08), "Spine")
bone("LegBL", (-0.21, 0.58, 0.84), (-0.22, 0.6, 0.08), "Spine")
bone("LegBR", (0.21, 0.58, 0.84), (0.22, 0.6, 0.08), "Spine")
bpy.ops.object.mode_set(mode="OBJECT")
head = rig  # small parts attach to bones below
legs = {n: n for n in ("LegFL", "LegFR", "LegBL", "LegBR")}

# ---------------------------------------------------------------- fur shader (baked to images)
def fur_material(name, muzzle=False):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    N, L = nt.nodes, nt.links
    bsdf = next(n for n in N if n.type == "BSDF_PRINCIPLED")
    geo = N.new("ShaderNodeNewGeometry")
    # strands: noise stretched along the body (y) and down the legs (z)
    mp = N.new("ShaderNodeMapping"); mp.inputs["Scale"].default_value = (150, 26, 70)
    L.new(geo.outputs["Position"], mp.inputs["Vector"])
    strands = N.new("ShaderNodeTexNoise"); strands.inputs["Scale"].default_value = 1.0
    strands.inputs["Detail"].default_value = 6
    L.new(mp.outputs["Vector"], strands.inputs["Vector"])
    clumps = N.new("ShaderNodeTexNoise"); clumps.inputs["Scale"].default_value = 9.0
    clumps.inputs["Detail"].default_value = 4
    L.new(geo.outputs["Position"], clumps.inputs["Vector"])
    mix = N.new("ShaderNodeMath"); mix.operation = "MULTIPLY_ADD"
    mix.inputs[2].default_value = 0.0
    cl = N.new("ShaderNodeMath"); cl.operation = "MULTIPLY"; cl.inputs[1].default_value = 0.45
    L.new(clumps.outputs["Fac"], cl.inputs[0])
    mix.inputs[1].default_value = 0.55
    L.new(strands.outputs["Fac"], mix.inputs[0]); L.new(cl.outputs[0], mix.inputs[2])
    ramp = N.new("ShaderNodeValToRGB")
    cr = ramp.color_ramp
    cr.elements[0].position = 0.2; cr.elements[0].color = (0.011, 0.0055, 0.003, 1)
    cr.elements[1].position = 0.55; cr.elements[1].color = (0.15, 0.08, 0.032, 1)
    e = cr.elements.new(0.36); e.color = (0.042, 0.021, 0.009, 1)
    L.new(mix.outputs[0], ramp.inputs["Fac"])
    # darker legs and belly, grizzled lighter back
    sep = N.new("ShaderNodeSeparateXYZ"); L.new(geo.outputs["Position"], sep.inputs[0])
    shade = N.new("ShaderNodeMapRange")
    shade.inputs["From Min"].default_value = 0.15; shade.inputs["From Max"].default_value = 1.15
    shade.inputs["To Min"].default_value = 0.5; shade.inputs["To Max"].default_value = 1.1
    L.new(sep.outputs["Z"], shade.inputs["Value"])
    tone = N.new("ShaderNodeMixRGB"); tone.blend_type = "MULTIPLY"; tone.inputs["Fac"].default_value = 1
    L.new(ramp.outputs["Color"], tone.inputs[1])
    L.new(shade.outputs["Result"], tone.inputs[2])
    out_col = tone.outputs["Color"]
    if muzzle:
        # a tan muzzle in front of the eyes (y below -1.2)
        mz = N.new("ShaderNodeMapRange")
        mz.inputs["From Min"].default_value = -1.25; mz.inputs["From Max"].default_value = -1.32
        L.new(sep.outputs["Y"], mz.inputs["Value"])
        tan = N.new("ShaderNodeMixRGB"); tan.blend_type = "MIX"
        tan.inputs[2].default_value = (0.11, 0.065, 0.032, 1)
        L.new(mz.outputs["Result"], tan.inputs["Fac"])
        L.new(out_col, tan.inputs[1])
        out_col = tan.outputs["Color"]
    L.new(out_col, bsdf.inputs["Base Color"])
    bump = N.new("ShaderNodeBump"); bump.inputs["Strength"].default_value = 0.55
    bump.inputs["Distance"].default_value = 0.01
    L.new(mix.outputs[0], bump.inputs["Height"])
    L.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    bsdf.inputs["Roughness"].default_value = 0.9
    return m

def bake(ob, size, muzzle=False):
    import os as _os
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=0.004)
    bpy.ops.object.mode_set(mode="OBJECT")
    m = fur_material(ob.name + "Fur", muzzle)
    ob.data.materials.clear(); ob.data.materials.append(m)
    N = m.node_tree.nodes
    imgs = {}
    for kind in ("DIFFUSE", "NORMAL"):
        img = bpy.data.images.new(ob.name + "_" + kind.lower(), size, size, alpha=False)
        if kind == "NORMAL":
            img.colorspace_settings.name = "Non-Color"
        node = N.new("ShaderNodeTexImage"); node.image = img
        for n in N:
            n.select = False
        node.select = True
        N.active = node
        m.node_tree.nodes.active = node
        if _os.environ.get('BEAR_DEBUG'):
            print('ACTIVE', N.active, node.select, ob.active_material, ob.active_material == m)
        if kind == "DIFFUSE":
            r = bpy.ops.object.bake(type="DIFFUSE", pass_filter={"COLOR"}, margin=6, use_clear=True); print("BAKEOP", r)
        else:
            bpy.ops.object.bake(type="NORMAL", margin=6)
        import numpy as np
        arr = np.empty(size * size * 4, dtype=np.float32); img.pixels.foreach_get(arr)
        print('BAKED', ob.name, kind, arr.reshape(-1, 4)[:, :3].mean(0).round(3), arr.reshape(-1, 4)[:, :3].max(0).round(3))
        if len(args) > 1:
            img.filepath_raw = os.path.join(args[1], img.name + '.png'); img.file_format = 'PNG'; img.save()
        img.pack()
        imgs[kind] = img
        N.remove(node)
    # the exported material: baked colour + strand normals, a little sheen for fur
    fm = bpy.data.materials.new(ob.name + "Baked")
    fm.use_nodes = True
    nt = fm.node_tree
    b = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    t = nt.nodes.new("ShaderNodeTexImage"); t.image = imgs["DIFFUSE"]
    nt.links.new(t.outputs["Color"], b.inputs["Base Color"])
    tn = nt.nodes.new("ShaderNodeTexImage"); tn.image = imgs["NORMAL"]
    nm = nt.nodes.new("ShaderNodeNormalMap"); nm.inputs["Strength"].default_value = 1.0
    nt.links.new(tn.outputs["Color"], nm.inputs["Color"])
    nt.links.new(nm.outputs["Normal"], b.inputs["Normal"])
    b.inputs["Roughness"].default_value = 0.88
    for key in ("Specular IOR Level", "Specular"):
        if key in b.inputs:
            b.inputs[key].default_value = 0.22
            break
    ob.data.materials.clear(); ob.data.materials.append(fm)

import os as _os
if _os.environ.get('BEAR_DEBUG'):
    print('UV', body.data.uv_layers[:], len(body.data.polygons))
bake(body, 2048, muzzle=True)

# ---------------------------------------------------------------- eyes, nose, claws
bpy.ops.object.select_all(action="DESELECT")
body.select_set(True); rig.select_set(True); bpy.context.view_layer.objects.active = rig
bpy.ops.object.parent_set(type="ARMATURE_AUTO")
print("GROUPS", [g.name for g in body.vertex_groups])

SMALL = []
def to_bone(o, bone_name):
    # small parts are joined into the skinned mesh, fully weighted to one bone
    bpy.context.view_layer.update()
    bpy.ops.object.select_all(action="DESELECT")
    o.select_set(True); bpy.context.view_layer.objects.active = o
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    vg = o.vertex_groups.new(name=bone_name)
    vg.add(list(range(len(o.data.vertices))), 1.0, "REPLACE")
    SMALL.append(o)

def simple_mat(name, rgb, rough, metal=0.0):
    m = bpy.data.materials.new(name); m.use_nodes = True
    b = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    b.inputs["Base Color"].default_value = (*rgb, 1); b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    return m
EYE = simple_mat("Eye", (0.012, 0.008, 0.006), 0.08)
NOSE = simple_mat("Nose", (0.018, 0.015, 0.014), 0.32)
CLAW = simple_mat("Claw", (0.22, 0.19, 0.15), 0.45)
MOUTH = simple_mat("Lip", (0.03, 0.02, 0.018), 0.6)

def uv_sphere(name, loc, size, mat, bone_name, seg=16):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=seg, ring_count=seg // 2, radius=1, location=loc)
    o = bpy.context.active_object; o.name = name; o.scale = size
    o.data.materials.append(mat)
    for p in o.data.polygons: p.use_smooth = True
    to_bone(o, bone_name)
    return o

for s in (-1, 1):
    uv_sphere("Eye" + ("L" if s < 0 else "R"), (0.09 * s, -1.235, 0.962), (0.019, 0.018, 0.017), EYE, "Head")
uv_sphere("Nose", (0, -1.425, 0.855), (0.052, 0.04, 0.036), NOSE, "Head", seg=20)
for s in (-1, 1):
    uv_sphere("Nostril" + ("L" if s < 0 else "R"), (0.022 * s, -1.458, 0.852), (0.012, 0.006, 0.008), MOUTH, "Head", seg=10)

def claw(name, base, bone_name, length=0.09):
    bpy.ops.mesh.primitive_cone_add(vertices=8, radius1=0.014, radius2=0.002, depth=length, location=(0, 0, 0))
    o = bpy.context.active_object; o.name = name; o.data.materials.append(CLAW)
    bm = bmesh.new(); bm.from_mesh(o.data)
    for v in bm.verts:   # curl the claw downwards
        t = (v.co.z + length / 2) / length
        v.co.y -= t * t * 0.03
    bm.to_mesh(o.data); bm.free()
    for p in o.data.polygons: p.use_smooth = True
    o.rotation_euler = (math.radians(105), 0, 0)
    o.location = base
    to_bone(o, bone_name)

for name in ("LegFL", "LegFR", "LegBL", "LegBR"):
    front = name.startswith("LegF")
    sgn = 1 if name.endswith("R") else -1
    x = 0.21 * sgn * (1.0 if front else 1.05)
    y = -0.8 if front else 0.37
    for k, dx in enumerate((-0.07, -0.035, 0.0, 0.035, 0.07)):
        claw("%s_Claw%d" % (name, k), (x + dx, y, 0.03), name, 0.1 if front else 0.07)

bpy.ops.object.select_all(action="DESELECT")
for o in SMALL:
    o.select_set(True)
body.select_set(True); bpy.context.view_layer.objects.active = body
bpy.ops.object.join()

# ---------------------------------------------------------------- export
body.name = "BearBody"
bpy.ops.object.select_all(action="SELECT")
bpy.ops.export_scene.gltf(filepath=OUT, export_format="GLB", use_selection=True, export_apply=False,
                          export_yup=True, export_skins=True, export_image_format="JPEG", export_jpeg_quality=80)
tris = sum(len(o.data.polygons) for o in bpy.data.objects if o.type == "MESH")
print("EXPORTED", OUT, os.path.getsize(OUT), "faces", tris)
