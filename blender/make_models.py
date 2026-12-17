# Wildbound site models. Run:
#   blender --background --factory-startup --python make_models.py -- <out_dir>
# Builds low-poly models in the game's style and exports one GLB per model.
# Blender axes: -Y is the model's front (becomes +Z, facing the camera, in glTF/three.js).
import bpy, bmesh, sys, os, math, random
from mathutils import Vector, Matrix, Euler

OUT = sys.argv[sys.argv.index("--") + 1] if "--" in sys.argv else os.path.join(os.path.dirname(__file__), "..", "models")
os.makedirs(OUT, exist_ok=True)

MATS = {}
def mat(name, rgb, rough=0.85, metal=0.0, emit=0.0):
    if name in MATS:
        return MATS[name]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    bsdf = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    col = (*[c / 255 for c in rgb], 1.0)
    bsdf.inputs["Base Color"].default_value = col
    bsdf.inputs["Roughness"].default_value = rough
    bsdf.inputs["Metallic"].default_value = metal
    if emit:
        for key in ("Emission Color", "Emission"):
            if key in bsdf.inputs:
                bsdf.inputs[key].default_value = col
                break
        bsdf.inputs["Emission Strength"].default_value = emit
    MATS[name] = m
    return m

def reset():
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o, do_unlink=True)
    for me in list(bpy.data.meshes):
        bpy.data.meshes.remove(me)

def finish(o, m, name, parent=None):
    o.name = name
    o.data.materials.clear()
    o.data.materials.append(m)
    for p in o.data.polygons:
        p.use_smooth = False
    if parent:
        o.parent = parent
    return o

def jitter(o, amt, seed):
    rnd = random.Random(seed)
    for v in o.data.vertices:
        v.co += Vector((rnd.uniform(-amt, amt), rnd.uniform(-amt, amt), rnd.uniform(-amt, amt)))

def ico(name, m, loc, scale=(1, 1, 1), r=1.0, sub=1, parent=None, rot=(0, 0, 0), jit=0.0, seed=1):
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=sub, radius=r, location=loc, rotation=rot)
    o = bpy.context.active_object
    o.scale = scale
    if jit:
        jitter(o, jit, seed)
    return finish(o, m, name, parent)

def cyl(name, m, loc, r, depth, verts=6, rot=(0, 0, 0), parent=None, r2=None, scale=(1, 1, 1)):
    if r2 is None:
        bpy.ops.mesh.primitive_cylinder_add(vertices=verts, radius=r, depth=depth, location=loc, rotation=rot)
    else:
        bpy.ops.mesh.primitive_cone_add(vertices=verts, radius1=r, radius2=r2, depth=depth, location=loc, rotation=rot)
    o = bpy.context.active_object
    o.scale = scale
    return finish(o, m, name, parent)

def box(name, m, loc, size, rot=(0, 0, 0), parent=None):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc, rotation=rot)
    o = bpy.context.active_object
    o.scale = size
    return finish(o, m, name, parent)

def shift_origin(o, offset):
    """Move the mesh by -offset so the object's origin sits at offset (in local space)."""
    o.data.transform(Matrix.Translation(-Vector(offset)))
    o.location = o.location + Vector(offset)

def root(name):
    e = bpy.data.objects.new(name, None)
    bpy.context.scene.collection.objects.link(e)
    return e

def export(name):
    bpy.ops.object.select_all(action="SELECT")
    path = os.path.join(OUT, name + ".glb")
    bpy.ops.export_scene.gltf(filepath=path, export_format="GLB", use_selection=True,
                              export_apply=True, export_yup=True)
    print("EXPORTED", path, os.path.getsize(path))

# ---------------------------------------------------------------- palette (from the game)
FUR = mat("Fur", (112, 72, 44))
FUR_D = mat("FurDark", (74, 46, 28))
MUZZLE = mat("Muzzle", (170, 128, 88))
BLACK = mat("Black", (24, 20, 18), rough=0.4)
WOOD = mat("Wood", (150, 98, 54))
WOOD_D = mat("WoodDark", (104, 66, 36))
WOOD_L = mat("WoodLight", (196, 146, 92))
IRON = mat("Iron", (70, 74, 80), rough=0.45, metal=0.7)
GOLD = mat("Gold", (226, 172, 64), rough=0.35, metal=0.9)
STONE = mat("Stone", (140, 140, 136))
STONE_D = mat("StoneDark", (104, 104, 102))
ASH = mat("Ash", (54, 48, 44))
FLAME_O = mat("FlameOuter", (255, 120, 30), rough=1, emit=4.0)
FLAME_Y = mat("FlameInner", (255, 214, 90), rough=1, emit=6.0)
EMBER = mat("Ember", (255, 80, 20), rough=1, emit=3.0)
PINE = mat("Pine", (58, 112, 58))
PINE_D = mat("PineDark", (42, 88, 46))
BARK = mat("Bark", (92, 60, 38))
SNOW = mat("Snow", (236, 242, 248), rough=0.6)
GRASS = mat("Grass", (98, 150, 70))
DIRT = mat("Dirt", (120, 86, 58))
ROCK = mat("Rock", (112, 108, 104))
FISH_B = mat("FishBack", (64, 110, 128), rough=0.4)
FISH_S = mat("FishBelly", (214, 222, 220), rough=0.4)
FIN = mat("Fin", (196, 120, 80), rough=0.6)
STEEL = mat("Steel", (176, 182, 190), rough=0.3, metal=0.9)
LINE = mat("Line", (236, 236, 228))
RED = mat("Red", (200, 52, 40))

# ---------------------------------------------------------------- bear
def make_bear():
    reset()
    R = root("Bear")
    BF = mat("BearFur", (122, 78, 46), rough=0.95)
    BD = mat("BearFurDark", (80, 51, 30), rough=0.95)
    BL = mat("BearFurLight", (150, 103, 64), rough=0.95)
    BM = mat("BearMuzzle", (188, 146, 102), rough=0.9)
    EAR = mat("BearEarInner", (156, 100, 84), rough=0.9)
    CLAW = mat("Claw", (230, 218, 190), rough=0.5)
    NOSE = mat("Nose", (22, 18, 16), rough=0.22)
    MATTE = mat("Matte", (8, 6, 5), rough=0.9)
    SHINE = mat("Shine", (255, 255, 255), rough=0.2, emit=1.5)
    BH = mat("BearFurMid", (104, 67, 40), rough=0.95)
    # body: chest, barrel, rump and the shoulder hump a brown bear is known by
    ico("Body", BF, (0, 0.05, 1.0), (0.57, 0.9, 0.58), sub=2, parent=R, jit=0.015, seed=3)
    ico("Chest", BF, (0, -0.5, 0.95), (0.5, 0.42, 0.52), sub=2, parent=R, jit=0.012, seed=4)
    ico("Rump", BF, (0, 0.55, 1.02), (0.52, 0.42, 0.55), sub=2, parent=R, jit=0.012, seed=5)
    ico("Belly", BL, (0, 0.02, 0.62), (0.44, 0.62, 0.28), sub=1, parent=R)
    ico("Hump", BH, (0, -0.32, 1.36), (0.44, 0.42, 0.3), sub=2, parent=R, jit=0.01, seed=6)
    # fur tufts along the spine and on the shoulders (cones lean backwards)
    for i, (y, z) in enumerate(((-0.52, 1.55), (-0.32, 1.63), (-0.1, 1.59), (0.15, 1.54), (0.4, 1.48), (0.66, 1.4))):
        cyl("Tuft%d" % i, BH, (0, y, z), 0.06, 0.14, verts=4, r2=0.0, rot=(-0.7, 0, 0), parent=R)
    for s in (-1, 1):
        for k in range(2):
            cyl("ShoulderTuft%d%d" % (s, k), BF, (0.47 * s, -0.42 + k * 0.2, 1.18 - k * 0.06), 0.06, 0.14, verts=4,
                r2=0.0, rot=(-0.6, 1.1 * s, 0), parent=R)
    ico("Tail", BD, (0, 0.95, 1.14), (0.11, 0.09, 0.11), sub=1, parent=R)

    # head
    head = root("Head"); head.parent = R; head.location = (0, -0.9, 1.26)
    ico("Skull", BF, (0, -0.05, 0.05), (0.37, 0.36, 0.33), sub=2, parent=head, jit=0.008, seed=8)
    for s in (-1, 1):
        side = "L" if s < 0 else "R"
        # cheek ruff with three tufts sticking out sideways
        ico("Cheek" + side, BF, (0.27 * s, 0.0, -0.06), (0.16, 0.2, 0.2), sub=1, parent=head, jit=0.01, seed=11 + s)
        for k in range(3):
            cyl("CheekTuft%s%d" % (side, k), BF, (0.39 * s, 0.02 + k * 0.07, -0.02 - k * 0.07), 0.055, 0.15,
                verts=4, r2=0.0, rot=(0.25, 1.95 * s, 0.35 * k * s), parent=head)
        # ears: dark outside, warm inside
        ico("Ear" + side, BD, (0.25 * s, 0.03, 0.33), (0.12, 0.075, 0.12), sub=1, rot=(0, 0.3 * s, 0), parent=head)
        ico("EarIn" + side, EAR, (0.25 * s, -0.03, 0.32), (0.07, 0.03, 0.075), sub=1, rot=(0, 0.3 * s, 0), parent=head)
        # eyes: a dark socket, the eye, a highlight, a brow
        ico("Socket" + side, BD, (0.15 * s, -0.39, 0.14), (0.075, 0.04, 0.065), sub=1, parent=head)
        ico("Eye" + side, NOSE, (0.15 * s, -0.418, 0.142), (0.046, 0.034, 0.048), sub=2, parent=head)
        ico("Glint" + side, SHINE, (0.15 * s - 0.012, -0.449, 0.16), (0.012, 0.008, 0.012), sub=1, parent=head)
        box("Brow" + side, BD, (0.15 * s, -0.405, 0.205), (0.1, 0.035, 0.03), rot=(0, -0.15 * s, 0), parent=head)
        # nostrils and the mouth line
        ico("Nostril" + side, MATTE, (0.034 * s, -0.716, -0.02), (0.019, 0.01, 0.012), sub=1, parent=head)
    ico("Snout", BM, (0, -0.43, -0.06), (0.17, 0.24, 0.14), sub=2, parent=head)
    ico("Bridge", BM, (0, -0.37, 0.04), (0.11, 0.2, 0.075), sub=1, parent=head)
    ico("Chin", BM, (0, -0.44, -0.18), (0.12, 0.14, 0.07), sub=1, parent=head)
    ico("Nose", NOSE, (0, -0.655, -0.01), (0.09, 0.065, 0.065), sub=2, parent=head)
    ico("NoseGlint", SHINE, (-0.025, -0.69, 0.035), (0.02, 0.01, 0.009), sub=1, parent=head)
    box("Philtrum", MATTE, (0, -0.655, -0.085), (0.012, 0.03, 0.05), parent=head)
    ico("Mouth", MATTE, (0, -0.565, -0.14), (0.105, 0.06, 0.014), sub=2, parent=head)
    head.scale = (1.12, 1.12, 1.12)

    # legs: origin at the hip so the page can swing them; four ivory claws on every paw
    def claws(prefix, hip, y, z, length):
        for k, x in enumerate((-0.09, -0.03, 0.03, 0.09)):
            cyl("%s_Claw%d" % (prefix, k), CLAW, (x, y, z), 0.026, length, verts=5, r2=0.0, rot=(1.99, 0, 0), parent=hip)
    for name, x, y in (("LegFL", -0.3, -0.5), ("LegFR", 0.3, -0.5)):
        hip = root(name); hip.parent = R; hip.location = (x, y, 0.95)
        ico(name + "_Shoulder", BF, (0, 0, -0.15), (0.22, 0.24, 0.32), sub=2, parent=hip, jit=0.01, seed=21)
        cyl(name + "_Arm", BF, (0, 0, -0.52), 0.165, 0.6, verts=8, r2=0.19, parent=hip)
        ico(name + "_Paw", BD, (0, -0.05, -0.84), (0.19, 0.23, 0.1), sub=2, parent=hip)
        claws(name, hip, -0.27, -0.88, 0.1)
    for name, x, y in (("LegBL", -0.32, 0.55), ("LegBR", 0.32, 0.55)):
        hip = root(name); hip.parent = R; hip.location = (x, y, 0.95)
        ico(name + "_Thigh", BF, (0, 0.02, -0.12), (0.24, 0.32, 0.36), sub=2, parent=hip, jit=0.01, seed=22)
        cyl(name + "_Shin", BF, (0, 0.05, -0.55), 0.15, 0.55, verts=8, r2=0.18, parent=hip)
        ico(name + "_Paw", BD, (0, -0.02, -0.84), (0.19, 0.26, 0.1), sub=2, parent=hip)
        claws(name, hip, -0.27, -0.885, 0.08)
    export("bear-lowpoly")

# ---------------------------------------------------------------- chest
def make_chest():
    reset()
    R = root("Chest")
    W, D, H = 1.2, 0.74, 0.58
    # three stacked planks for the box
    for i in range(3):
        h = H / 3
        box("Plank%d" % i, WOOD if i % 2 == 0 else WOOD_L, (0, 0, h * i + h / 2), (W - 0.02 * (i % 2), D - 0.02 * (i % 2), h - 0.015), parent=R)
    box("Bottom", WOOD_D, (0, 0, 0.02), (W + 0.04, D + 0.04, 0.04), parent=R)
    for s in (-1, 1):
        box("BandBox%d" % s, IRON, (0.42 * s, 0, H / 2), (0.08, D + 0.03, H + 0.01), parent=R)
    # lid: half cylinder hinged at the back top edge
    hinge = root("Lid"); hinge.parent = R; hinge.location = (0, D / 2, H)
    lid = cyl("LidShell", WOOD, (0, -D / 2, 0), D / 2, W, verts=12, rot=(0, math.pi / 2, 0), parent=hinge)
    bm = bmesh.new(); bm.from_mesh(lid.data)
    bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=(0, 0, 0), plane_no=(1, 0, 0), clear_outer=True)
    # cylinder axis is local Z after rotation; cut by local +X keeps the upper half in world
    bmesh.ops.contextual_create(bm, geom=[e for e in bm.edges if e.is_boundary])
    bm.to_mesh(lid.data); bm.free()
    for p in lid.data.polygons:
        p.use_smooth = False
    lid.scale = (1, 1, 1)
    for s in (-1, 1):
        band = cyl("BandLid%d" % s, IRON, (0.42 * s, -D / 2, 0), D / 2 + 0.015, 0.08, verts=12, rot=(0, math.pi / 2, 0), parent=hinge)
        bm = bmesh.new(); bm.from_mesh(band.data)
        bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=(0, 0, 0), plane_no=(1, 0, 0), clear_outer=True)
        bm.to_mesh(band.data); bm.free()
    box("Clasp", GOLD, (0, -D - 0.01, -0.02), (0.14, 0.04, 0.16), parent=hinge)
    box("LockPlate", GOLD, (0, -D / 2 - 0.02, H - 0.1), (0.2, 0.03, 0.16), parent=R)
    box("Keyhole", BLACK, (0, -D / 2 - 0.035, H - 0.12), (0.035, 0.01, 0.07), parent=R)
    # loot glimmer inside (only seen when the lid is open)
    ico("Loot", GOLD, (0, 0, H - 0.02), (0.42, 0.24, 0.06), sub=1, parent=R, jit=0.02, seed=9)
    export("chest")

# ---------------------------------------------------------------- campfire
def make_campfire():
    reset()
    R = root("Campfire")
    cyl("Ash", ASH, (0, 0, 0.02), 0.5, 0.04, verts=10, parent=R)
    n = 10
    for i in range(n):
        a = i / n * math.tau
        s = random.Random(i).uniform(0.85, 1.15)
        ico("Stone%d" % i, STONE if i % 2 else STONE_D, (math.cos(a) * 0.62, math.sin(a) * 0.62, 0.1),
            (0.17 * s, 0.14 * s, 0.12 * s), sub=1, rot=(0, 0, a), parent=R, jit=0.12, seed=i + 20)
    # tepee of logs leaning to the centre
    for i in range(5):
        a = i / 5 * math.tau + 0.3
        base = Vector((math.cos(a) * 0.46, math.sin(a) * 0.46, 0.05))
        tip = Vector((math.cos(a) * 0.04, math.sin(a) * 0.04, 0.62))
        d = tip - base
        o = cyl("Log%d" % i, WOOD_D if i % 2 else BARK, (0, 0, 0), 0.065, d.length, verts=7, parent=R)
        o.rotation_mode = "QUATERNION"
        o.rotation_quaternion = d.normalized().to_track_quat("Z", "Y")
        o.location = (base + tip) / 2
    ico("Embers", EMBER, (0, 0, 0.08), (0.28, 0.28, 0.08), sub=1, parent=R, jit=0.03, seed=5)
    # flames: origin at the base so the page can scale them
    for i, (x, y, h, r, m) in enumerate(((0, 0, 0.9, 0.24, FLAME_O), (0.1, 0.06, 0.6, 0.15, FLAME_O),
                                         (-0.1, -0.05, 0.65, 0.16, FLAME_O), (0, 0, 0.55, 0.13, FLAME_Y))):
        f = cyl("Flame%d" % i, m, (x, y, 0.1 + h / 2), r, h, verts=6, r2=0.0, parent=R)
        shift_origin(f, (0, 0, -h / 2))
        f.location = (x, y, 0.1)
    export("campfire")

# ---------------------------------------------------------------- pine trees
def make_pine(name, snow):
    reset()
    R = root(name)
    cyl("Trunk", BARK, (0, 0, 0.35), 0.13, 0.7, verts=6, parent=R)
    tiers = ((0.95, 1.0, 0.55), (0.78, 0.9, 1.05), (0.6, 0.8, 1.5), (0.4, 0.7, 1.92))
    for i, (r, h, z) in enumerate(tiers):
        cyl("Tier%d" % i, PINE if i % 2 == 0 else PINE_D, (0, 0, z + h / 2), r, h, verts=7, r2=0.02, parent=R,
            rot=(0, 0, i * 0.45))
        if snow:
            cyl("Snow%d" % i, SNOW, (0, 0, z + h * 0.62), r * 0.82, h * 0.6, verts=7, r2=0.02, parent=R,
                rot=(0, 0, i * 0.45 + 0.2))
    export(name.lower())

# ---------------------------------------------------------------- island (hero ground)
def make_island():
    reset()
    R = root("Island")
    top = cyl("Grass", GRASS, (0, 0, -0.1), 4.2, 0.2, verts=14, parent=R)
    jitter(top, 0.08, 2)
    cyl("Soil", DIRT, (0, 0, -0.55), 4.15, 0.7, verts=14, r2=3.6, parent=R, rot=(0, 0, 0.1))
    rock = cyl("Rock", ROCK, (0, 0, -2.0), 3.6, 2.2, verts=9, r2=0.4, parent=R, rot=(0, 0, 0.3))
    jitter(rock, 0.25, 7)
    rnd = random.Random(4)
    for i in range(7):
        a = rnd.uniform(0, math.tau); d = rnd.uniform(2.4, 3.8); s = rnd.uniform(0.18, 0.4)
        ico("Boulder%d" % i, STONE if i % 2 else STONE_D, (math.cos(a) * d, math.sin(a) * d, s * 0.4),
            (s * 1.3, s, s * 0.8), sub=1, parent=R, jit=s * 0.25, seed=i + 40)
    export("island")

# ---------------------------------------------------------------- fish
def make_fish():
    reset()
    R = root("Fish")
    body = ico("Body", FISH_B, (0, 0, 0), (0.13, 0.46, 0.19), sub=2, parent=R, jit=0.008, seed=2)
    ico("Belly", FISH_S, (0, -0.02, -0.05), (0.11, 0.38, 0.13), sub=2, parent=R)
    for s in (-1, 1):
        ico("Eye%d" % s, BLACK, (0.085 * s, -0.29, 0.05), (0.03, 0.03, 0.03), sub=1, parent=R)
    # tail fin (a flat wedge) with its origin at the tail root so it can wag
    me = bpy.data.meshes.new("TailMesh")
    v = [(0, 0, 0), (0, 0.32, 0.2), (0, 0.32, -0.2), (0.015, 0.2, 0), (-0.015, 0.2, 0)]
    f = [(0, 3, 1), (0, 2, 3), (0, 1, 4), (0, 4, 2), (3, 2, 1), (4, 1, 2)]
    me.from_pydata(v, [], f); me.update()
    tail = bpy.data.objects.new("Tail", me); bpy.context.scene.collection.objects.link(tail)
    finish(tail, FIN, "Tail", R); tail.location = (0, 0.4, 0)
    me2 = bpy.data.meshes.new("DorsalMesh")
    me2.from_pydata([(0, -0.12, 0.17), (0, 0.18, 0.15), (0, 0.06, 0.32), (0.01, 0.03, 0.2), (-0.01, 0.03, 0.2)], [],
                    [(0, 3, 2), (0, 2, 4), (3, 1, 2), (4, 2, 1), (0, 1, 3), (0, 4, 1)])
    me2.update()
    dor = bpy.data.objects.new("Dorsal", me2); bpy.context.scene.collection.objects.link(dor)
    finish(dor, FIN, "Dorsal", R)
    export("fish")

# ---------------------------------------------------------------- fishing rod + axe (tools)
def make_rod():
    reset()
    R = root("Rod")
    cyl("Pole", WOOD_L, (0, 0, 1.6), 0.03, 3.2, verts=6, r2=0.012, parent=R)
    cyl("Grip", WOOD_D, (0, 0, 0.3), 0.05, 0.6, verts=8, parent=R)
    cyl("Reel", IRON, (0.08, 0, 0.75), 0.09, 0.06, verts=10, rot=(0, math.pi / 2, 0), parent=R)
    cyl("Tip", RED, (0, 0, 3.22), 0.016, 0.08, verts=6, parent=R)
    export("rod")

def make_axe():
    reset()
    R = root("Axe")
    cyl("Handle", WOOD, (0, 0, 0.55), 0.045, 1.1, verts=8, parent=R)
    cyl("Wrap", WOOD_D, (0, 0, 0.16), 0.052, 0.28, verts=8, parent=R)
    me = bpy.data.meshes.new("HeadMesh")
    t = 0.05
    v = [(-0.06, -t, 0.12), (-0.06, t, 0.12), (-0.06, -t, -0.12), (-0.06, t, -0.12),
         (0.36, -0.008, 0.22), (0.36, 0.008, 0.22), (0.36, -0.008, -0.2), (0.36, 0.008, -0.2)]
    f = [(0, 1, 3, 2), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3), (4, 6, 7, 5)]
    me.from_pydata(v, [], f); me.update()
    head = bpy.data.objects.new("Head", me); bpy.context.scene.collection.objects.link(head)
    finish(head, STEEL, "Head", R); head.location = (0, 0, 0.98); head.scale = (0.72, 1, 0.72)
    box("Poll", IRON, (-0.1, 0, 1.0), (0.1, 0.11, 0.2), parent=R)
    export("axe")

# ---------------------------------------------------------------- stump with chips (for the axe)
def make_stump():
    reset()
    R = root("Stump")
    st = cyl("Bark", BARK, (0, 0, 0.32), 0.42, 0.64, verts=11, r2=0.36, parent=R)
    jitter(st, 0.02, 31)
    cyl("Top", WOOD_L, (0, 0, 0.645), 0.37, 0.02, verts=11, parent=R)
    for i, r in enumerate((0.26, 0.15, 0.06)):
        cyl("Ring%d" % i, WOOD if i % 2 == 0 else WOOD_L, (0, 0, 0.652 + i * 0.002), r, 0.012, verts=11, parent=R)
    for i in range(5):   # roots
        a = i / 5 * math.tau + 0.4
        o = cyl("Root%d" % i, BARK, (math.cos(a) * 0.42, math.sin(a) * 0.42, 0.08), 0.1, 0.34, verts=6, r2=0.03,
                rot=(0, math.radians(70), a), parent=R)
    rnd = random.Random(12)
    for i in range(9):   # wood chips on the ground
        a = rnd.uniform(0, math.tau); d = rnd.uniform(0.55, 1.1)
        box("Chip%d" % i, WOOD_L, (math.cos(a) * d, math.sin(a) * d, 0.012), (rnd.uniform(0.06, 0.13), rnd.uniform(0.03, 0.06), 0.02),
            rot=(0, 0, rnd.uniform(0, 3)), parent=R)
    export("stump")

make_stump()
make_bear()
make_chest()
make_campfire()
make_pine("Pine", False)
make_pine("SnowPine", True)
make_island()
make_fish()
make_rod()
make_axe()
print("DONE")
