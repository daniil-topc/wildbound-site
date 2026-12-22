# Wildbound site: house pieces and the four biome dioramas. Run:
#   blender --background --factory-startup --python make_world.py -- <out_dir>
# The house pieces follow ReplicatedStorage.Survival.BuildModels: same sizes (studs), same colours.
import os
here = os.path.dirname(os.path.abspath(__file__))
src = open(os.path.join(here, "make_models.py"), encoding="utf8").read()
exec(src.split("# ---------------------------------------------------------------- bear")[0])  # helpers + palette

def join(parent, objs, name):
    """one mesh per material: few draw calls on the page"""
    by = {}
    for o in objs:
        by.setdefault(o.data.materials[0].name, []).append(o)
    for m, group in by.items():
        bpy.ops.object.select_all(action="DESELECT")
        for o in group:
            o.select_set(True)
        bpy.context.view_layer.objects.active = group[0]
        bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
        if len(group) > 1:
            bpy.ops.object.join()
        o = bpy.context.view_layer.objects.active
        o.name = name + "_" + m
        o.parent = parent

# ================================================================ house (game axes: X, Y up, Z)
CELL, H, THICK = 8, 8, 0.5
WALL_H = H - THICK
LOG = mat("HLog", (150, 108, 70)); LOG2 = mat("HLog2", (134, 94, 59)); CORE = mat("HCore", (90, 63, 41))
POST = mat("HPost", (112, 78, 50)); PLANK = mat("HPlank", (172, 130, 87)); PLANK2 = mat("HPlank2", (158, 117, 77))
DARK = mat("HDark", (104, 72, 48)); SH1 = mat("HShingle", (122, 70, 50)); SH2 = mat("HShingle2", (104, 60, 44))
METAL = mat("HMetal", (70, 70, 76), rough=0.4, metal=0.7)
GLASS = mat("HGlass", (190, 220, 235), rough=0.1)

def gbox(m, size, pos, rx=0.0, bevel=0.06):
    """box in game coordinates; rx turns about X (same angle in both systems)"""
    sx, sy, sz = size; x, y, z = pos
    o = box("p", m, (x, -z, y), (sx, sz, sy), rot=(rx, 0, 0))
    if bevel and min(size) > bevel * 3:
        bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
        b = o.modifiers.new("b", "BEVEL"); b.width = bevel; b.segments = 1
        bpy.ops.object.modifier_apply(modifier="b")
    return o

def glog(m, x1, x2, y):
    d = WALL_H / 7 + 0.05
    return cyl("p", m, ((x1 + x2) / 2, 0, y), d / 2, x2 - x1, verts=10, rot=(0, math.pi / 2, 0))

def wall(hole=None):
    out = []; row = WALL_H / 7; L = CELL / 2
    if hole:
        x1, x2, a, b = hole; y1, y2 = (a - 1) * row, b * row
        out += [gbox(CORE, (x1 + L, WALL_H, .7), ((x1 - L) / 2, WALL_H / 2, 0)),
                gbox(CORE, (L - x2, WALL_H, .7), ((x2 + L) / 2, WALL_H / 2, 0)),
                gbox(CORE, (x2 - x1, WALL_H - y2, .7), ((x1 + x2) / 2, (WALL_H + y2) / 2, 0))]
        if y1 > 0: out.append(gbox(CORE, (x2 - x1, y1, .7), ((x1 + x2) / 2, y1 / 2, 0)))
        for i in range(1, 8):
            y = (i - .5) * row; m = LOG if i % 2 == 0 else LOG2
            out += [glog(m, -L, x1, y), glog(m, x2, L, y)] if a <= i <= b else [glog(m, -L, L, y)]
        for x in (x1, x2): out.append(gbox(PLANK, (.35, y2 - y1 + .3, 1.35), (x, (y1 + y2) / 2, 0)))
        out.append(gbox(PLANK, (x2 - x1 + .7, .35, 1.4), ((x1 + x2) / 2, y2, 0)))
        if y1 > 0: out.append(gbox(PLANK, (x2 - x1 + .9, .3, 1.7), ((x1 + x2) / 2, y1, 0)))
    else:
        out.append(gbox(CORE, (CELL, WALL_H, .7), (0, WALL_H / 2, 0)))
        out += [glog(LOG if i % 2 == 0 else LOG2, -L, L, (i - .5) * row) for i in range(1, 8)]
    out += [gbox(POST, (1.3, WALL_H, 1.3), (x, WALL_H / 2, 0), bevel=.14) for x in (-L, L)]
    return out

def planks(y, z0, z1, thick):
    n = 8; w = CELL / n
    return [gbox(PLANK if i % 2 else PLANK2, (w - .04, thick, z1 - z0), (-CELL / 2 + (i + .5) * w, y, (z0 + z1) / 2)) for i in range(n)]

def make_house():
    reset()
    def piece(name, objs):
        r = root(name); join(r, objs, name); return r
    piece("Foundation", planks(-.2, -4, 4, .4) + [gbox(DARK, (CELL - .3, 1.5, CELL - .3), (0, -1.1, 0))])
    piece("Wall", wall())
    row = WALL_H / 7; y = 4.5 * row
    piece("Window", wall((-1.5, 1.5, 4, 6)) + [gbox(GLASS, (3, 3 * row, .12), (0, y, 0), bevel=0),
          gbox(PLANK, (.16, 3 * row, .24), (0, y, 0), bevel=0), gbox(PLANK, (3, .16, .24), (0, y, 0), bevel=0)])
    door = piece("Door", wall((-1.7, 1.7, 1, 6)))
    h = WALL_H / 7 * 6
    # the leaf: its origin on the hinges (x = -1.65), so the page can swing it
    leaf = root("Leaf"); leaf.parent = door; leaf.location = (-1.65, 0, 0)
    objs = [gbox(PLANK if i % 2 else PLANK2, (.8, h - .1, .3), (.4 + i * .825 - .0 + .01, h / 2, 0)) for i in range(4)]
    objs += [gbox(DARK, (3.1, .5, .46), (1.65, yy, 0)) for yy in (1, h - 1)]
    objs += [gbox(METAL, (.2, .7, .2), (2.9, h / 2, z), bevel=0) for z in (-.3, .3)]
    join(leaf, objs, "Leaf")
    # roof slope: the ridge on +Z, the eaves on -Z
    rise = CELL / 2; ln = math.hypot(CELL, rise); tilt = math.atan2(rise, CELL); over = .9
    me = bpy.data.meshes.new("Wedge"); L = CELL / 2; b = -THICK
    g = [(-L, b, -L), (L, b, -L), (L, b, L), (-L, b, L), (L, rise + b, L), (-L, rise + b, L)]
    me.from_pydata([(x, -z, yy) for x, yy, z in g], [], [(0, 1, 2, 3), (3, 2, 4, 5), (0, 5, 4, 1), (1, 4, 2), (0, 3, 5)])
    me.update()
    wedge = bpy.data.objects.new("Wedge", me); bpy.context.scene.collection.objects.link(wedge); finish(wedge, LOG2, "Wedge")
    bpy.context.view_layer.objects.active = wedge
    bpy.ops.object.select_all(action="DESELECT"); wedge.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.mesh.select_all(action="SELECT"); bpy.ops.mesh.normals_make_consistent(inside=False); bpy.ops.object.mode_set(mode="OBJECT")
    def sl(yy, z):  # a point on the slope: z runs up it, yy out of it
        c, s = math.cos(-tilt), math.sin(-tilt)
        return (0, rise / 2 - THICK + yy * c - z * s, yy * s + z * c)
    objs = [wedge, gbox(DARK, (CELL, .2, ln + over), sl(.1, -over / 2), rx=-tilt)]
    rows, cols = 6, 5; step = (ln + over) / rows; cw = CELL / cols
    for i in range(1, rows + 1):
        z = -ln / 2 - over + (i - .5) * step
        for k in range(cols):
            p = sl(.32, z)
            objs.append(gbox(SH1 if (i + k) % 2 else SH2, (cw - .05, .2, step + .35), (-CELL / 2 + (k + .5) * cw, p[1], p[2]), rx=-tilt + math.radians(4)))
    piece("Roof", objs)
    export("house")

# ================================================================ biomes: four islands with one size
SAND = mat("Sand", (226, 186, 124)); SAND_D = mat("SandDark", (196, 148, 92)); SANDSTONE = mat("Sandstone", (206, 170, 120))
SNOW_D = mat("SnowShade", (204, 218, 232)); ICE = mat("Ice", (160, 208, 232), rough=.15)
CACT = mat("Cactus", (78, 140, 84)); WATER = mat("Water", (74, 158, 196), rough=.12)
LEAF = mat("Leaf", (112, 168, 74)); LEAF_D = mat("LeafDark", (84, 142, 62)); PEAK = mat("Peak", (124, 128, 138)); PEAK_D = mat("PeakDark", (98, 102, 114))
MOSS = mat("Moss", (112, 136, 88)); CAVE = mat("Cave", (26, 24, 34)); CRYSTAL = mat("Crystal", (40, 170, 255), rough=.2, emit=1.1)
PIX = mat("SnowPineGreen", (66, 112, 90)); WINDOW = mat("WindowLit", (255, 206, 120), emit=3.0); BLOOM = mat("Bloom", (236, 110, 120))

def ground(top, soil, rock, seed):
    t = cyl("g", top, (0, 0, -.12), 4.2, .24, verts=22); jitter(t, .06, seed)
    s = cyl("g", soil, (0, 0, -.62), 3.5, .8, verts=22, r2=4.12)
    r = cyl("g", rock, (0, 0, -1.9), .7, 1.8, verts=11, r2=3.5, rot=(0, 0, .3)); jitter(r, .22, seed + 1)
    return [t, s, r]

def pine(x, y, s, g1, g2, snow=False, seed=0):
    out = [cyl("g", BARK, (x, y, .35 * s), .12 * s, .7 * s, verts=6)]
    for i, (r, h, z) in enumerate(((.95, 1.0, .5), (.78, .9, 1.0), (.6, .8, 1.45), (.4, .75, 1.88))):
        out.append(cyl("g", g1 if i % 2 == 0 else g2, (x, y, (z + h / 2) * s), r * s, h * s, verts=8, r2=.02, rot=(0, 0, i * .45 + seed)))
        if snow:
            out.append(cyl("g", SNOW, (x, y, (z + h * .64) * s), r * .74 * s, h * .62 * s, verts=8, r2=.02, rot=(0, 0, i * .45 + seed)))
    return out

def oak(x, y, s, seed):
    rnd = random.Random(seed)
    out = [cyl("g", BARK, (x, y, .7 * s), .17 * s, 1.4 * s, verts=7, r2=.12 * s)]
    for i, (dx, dy, z, r) in enumerate(((0, 0, 2.0, .72), (.42, .12, 1.65, .5), (-.4, -.15, 1.7, .52), (.05, -.38, 1.62, .46))):
        out.append(ico("g", LEAF if i % 2 == 0 else LEAF_D, (x + dx * s, y + dy * s, z * s), (1, 1, .88), r=r * s, sub=2, jit=.05 * s, seed=seed + i))
    return out

def rockm(x, y, s, m, seed):
    return ico("g", m, (x, y, s * .35), (1.25, 1, .8), r=s, sub=1, jit=s * .16, seed=seed, rot=(0, 0, seed))

def flat(m, pts, z):
    me = bpy.data.meshes.new("Flat"); me.from_pydata([(x, y, z) for x, y in pts], [], [tuple(range(len(pts)))]); me.update()
    o = bpy.data.objects.new("Flat", me); bpy.context.scene.collection.objects.link(o)
    return finish(o, m, "Flat")

def cabin(x, y, rz, s):
    """a small log cabin under snow, door to -Y"""
    out = []
    c, sn = math.cos(rz), math.sin(rz)
    def P(a, b, z): return (x + (a * c - b * sn) * s, y + (a * sn + b * c) * s, z * s)
    for i in range(6):
        m = LOG if i % 2 else LOG2
        for b in (-.62, .62): out.append(cyl("g", m, P(0, b, .12 + i * .2), .115 * s, 1.9 * s, verts=7, rot=(0, math.pi / 2, rz)))
        for a in (-.82, .82): out.append(cyl("g", m, P(a, 0, .12 + i * .2), .115 * s, 1.5 * s, verts=7, rot=(0, math.pi / 2, rz + math.pi / 2)))
    out.append(box("g", CORE, P(0, 0, .6), (1.6 * s, 1.2 * s, 1.2 * s), rot=(0, 0, rz)))
    for k in range(4): out.append(box("g", CORE, P(0, 0, 1.28 + k * .16), (1.62 * s, (1.2 - k * .33) * s, .17 * s), rot=(0, 0, rz)))
    for sgn in (-1, 1):
        a = math.atan2(.72, .85) * sgn
        out.append(box("g", SNOW, P(0, .46 * -sgn, 1.56), (2.2 * s, 1.18 * s, .17 * s), rot=(a, 0, rz)))
        out.append(box("g", DARK, P(0, .46 * -sgn, 1.45), (2.1 * s, 1.14 * s, .08 * s), rot=(a, 0, rz)))
    out.append(box("g", DARK, P(-.32, -.73, .5), (.42 * s, .09 * s, .9 * s), rot=(0, 0, rz)))
    out.append(box("g", WINDOW, P(.38, -.74, .72), (.38 * s, .06 * s, .34 * s), rot=(0, 0, rz)))
    out.append(box("g", STONE_D, P(.5, .3, 1.8), (.3 * s, .3 * s, .8 * s), rot=(0, 0, rz)))
    return out

def make_forest():
    reset(); R = root("Forest"); o = ground(GRASS, DIRT, ROCK, 2)
    o.append(flat(SAND, [(-4.0, -1.2), (-2.6, -1.9), (-1.0, -1.7), (.6, -2.3), (1.7, -3.75), (.1, -4.1), (-1.5, -3.85), (-3.0, -2.85)], .062))
    o.append(flat(WATER, [(-4.02, -1.55), (-2.6, -2.2), (-1.1, -2.0), (.35, -2.6), (1.2, -3.95), (.1, -4.12), (-1.5, -3.88), (-3.0, -2.9)], .085))
    for x, y, s, k in ((-2.6, 1.7, 1.25, 1), (-1.3, 2.7, 1.5, 2), (.6, 2.9, 1.2, 3), (2.9, 1.5, 1.35, 4), (-3.3, .3, .9, 5), (1.9, 2.4, .95, 6)):
        o += pine(x, y, s, PINE, PINE_D, seed=k)
    for x, y, s, k in ((2.4, -.6, 1.05, 11), (-.5, 1.3, .95, 14)): o += oak(x, y, s, k)
    o.append(cyl("g", BARK, (.9, -.7, .2), .2, 1.7, verts=9, rot=(0, math.pi / 2, .5)))
    for sx in (-1, 1): o.append(cyl("g", WOOD_L, (.9 + sx * .75, -.7 + sx * .41, .2), .165, .06, verts=9, rot=(0, math.pi / 2, .5)))
    for x, y, s, k in ((-1.9, -.7, .3, 3), (3.2, -1.7, .36, 5), (1.5, .9, .22, 8)): o.append(rockm(x, y, s, STONE, k))
    rnd = random.Random(5)
    for i in range(26):
        a, d = rnd.uniform(0, math.tau), rnd.uniform(.6, 3.6); x, y = math.cos(a) * d, math.sin(a) * d
        if y < -1.2 and x < 2: continue
        o.append(cyl("g", LEAF if i % 2 else LEAF_D, (x, y, .13), .05, .24, verts=4, r2=0, rot=(rnd.uniform(-.3, .3), rnd.uniform(-.3, .3), 0)))
        if i % 6 == 0: o.append(ico("g", BLOOM, (x + .1, y, .2), r=.055, sub=1))
    join(R, o, "Forest"); export("biome-forest")

def make_snow():
    reset(); R = root("Snow"); o = ground(SNOW, SNOW_D, PEAK, 12)
    o += cabin(.7, .3, .35, 1.25)
    for x, y, s, k in ((-2.7, 1.5, 1.35, 1), (-1.4, 2.7, 1.55, 2), (1.2, 3.0, 1.2, 3), (3.0, 1.6, 1.4, 4), (-3.1, -.5, .95, 5), (3.3, -.9, .85, 6)):
        o += pine(x, y, s, PIX, PINE_D, snow=True, seed=k)
    o.append(flat(ICE, [(-2.9, -1.9), (-1.7, -1.5), (-.6, -1.9), (-.5, -2.7), (-1.5, -3.2), (-2.6, -2.8)], .075))
    for x, y, s, k in ((-3.0, -1.6, .3, 3), (.3, -2.9, .34, 5), (2.3, -2.4, .28, 8)):
        o.append(rockm(x, y, s, PEAK, k)); o.append(ico("g", SNOW, (x, y, s * .72), (1.05, .85, .42), r=s, sub=1, jit=.02, seed=k))
    for x, y, s in ((1.9, -1.6, .8), (-1.3, .3, .7), (-.2, -3.4, .5)): o.append(ico("g", SNOW, (x, y, -.04), (1.5, 1, .34), r=s * .7, sub=2, jit=.02, seed=4))
    join(R, o, "Snow"); export("biome-snow")

def cactus(x, y, s, rz=0):
    out = [cyl("g", CACT, (x, y, .8 * s), .2 * s, 1.6 * s, verts=8), ico("g", CACT, (x, y, 1.6 * s), r=.2 * s, sub=2)]
    for sg, z, h in ((-1, .72, .5), (1, .98, .42)):
        dx, dy = math.cos(rz) * sg, math.sin(rz) * sg
        out.append(cyl("g", CACT, (x + dx * .28 * s, y + dy * .28 * s, z * s), .115 * s, .5 * s, verts=7, rot=(0, math.pi / 2, rz)))
        out.append(cyl("g", CACT, (x + dx * .5 * s, y + dy * .5 * s, (z + h / 2) * s), .12 * s, h * s, verts=7))
        out.append(ico("g", CACT, (x + dx * .5 * s, y + dy * .5 * s, (z + h) * s), r=.12 * s, sub=1))
        out.append(ico("g", CACT, (x + dx * .5 * s, y + dy * .5 * s, z * s), r=.12 * s, sub=1))
    out.append(ico("g", BLOOM, (x, y, 1.82 * s), r=.07 * s, sub=1))
    return out

def make_desert():
    reset(); R = root("Desert"); o = ground(SAND, SAND_D, SANDSTONE, 22)
    for x, y, s, sx in ((-2.4, 1.9, 1.1, 1.5), (2.5, 2.2, 1.0, 1.4), (-2.6, -2.0, .8, 1.5)): o.append(ico("g", SAND, (x, y, -.12), (sx, 1, .5), r=s, sub=2, jit=.03, seed=6))
    # ruins: a broken colonnade on a step
    o.append(box("g", SANDSTONE, (.5, .9, .1), (3.6, 2.3, .2), rot=(0, 0, .12))); o.append(box("g", SAND_D, (.5, .95, .26), (3.1, 1.8, .14), rot=(0, 0, .12)))
    for i, (x, y, h) in enumerate(((-.75, 1.45, 2.0), (.25, 1.6, 2.0), (1.25, 1.72, 1.35), (1.75, .5, .75), (-.55, .25, .5))):
        o.append(cyl("g", SANDSTONE, (x, y, .32 + h / 2), .2, h, verts=10, r2=.17)); o.append(box("g", SAND_D, (x, y, .38), (.52, .52, .14), rot=(0, 0, .12)))
        if h > 1.9: o.append(box("g", SAND_D, (x, y, .36 + h), (.5, .5, .14), rot=(0, 0, .12)))
    o.append(box("g", SANDSTONE, (-.25, 1.53, 2.56), (1.65, .5, .28), rot=(0, 0, .12)))
    o.append(cyl("g", SANDSTONE, (2.5, -.4, .18), .19, 1.1, verts=10, rot=(0, math.pi / 2, .7)))
    o.append(box("g", SANDSTONE, (-1.6, -.4, .16), (.55, .4, .34), rot=(.1, .1, .5)))
    # a chest among the stones
    o += [box("g", WOOD, (.55, .75, .5), (.62, .4, .34), rot=(0, 0, .12)), box("g", IRON, (.38, .73, .52), (.06, .43, .36), rot=(0, 0, .12)),
          box("g", IRON, (.72, .77, .52), (.06, .43, .36), rot=(0, 0, .12)), box("g", GOLD, (.575, .54, .56), (.1, .03, .12), rot=(0, 0, .12))]
    for x, y, s, r in ((-2.5, .2, 1.15, .3), (2.9, .9, .9, 1.0), (-1.1, -2.3, .8, -.5), (1.6, -2.6, 1.05, .5)): o += cactus(x, y, s, r)
    for x, y, s, k in ((3.1, -1.4, .34, 3), (-3.3, -.9, .3, 6), (.4, -3.2, .26, 9), (.3, -1.5, .16, 2)): o.append(rockm(x, y, s, SAND_D, k))
    join(R, o, "Desert"); export("biome-desert")

def peak(x, y, r, h, seed):
    b = cyl("g", PEAK if seed % 2 else PEAK_D, (x, y, h / 2), r, h, verts=9, r2=.06, rot=(0, 0, seed)); jitter(b, r * .07, seed)
    k = .42
    c = cyl("g", SNOW, (x, y, h * (1 - k / 2) + .05), r * k * 1.12, h * k, verts=9, r2=.03, rot=(0, 0, seed)); jitter(c, r * .05, seed + 3)
    return [b, c]

def make_mountain():
    reset(); R = root("Mountain"); o = ground(MOSS, PEAK_D, PEAK, 32)
    for x, y, r, h, k in ((-.2, 1.9, 2.0, 3.85, 1), (2.0, 1.5, 1.5, 2.8, 2), (-2.3, 1.2, 1.5, 3.0, 3), (.9, .8, 1.15, 2.0, 4), (-1.1, .5, 1.0, 1.7, 5)): o += peak(x, y, r, h, k)
    # the cave: a rock hood round a dark mouth, crystals glowing in it
    o.append(ico("g", PEAK_D, (.05, -.35, .55), (1.25, .95, 1.0), r=1.05, sub=2, jit=.09, seed=7))
    mouth = cyl("g", CAVE, (.05, -1.18, .5), .6, .5, verts=10, rot=(math.pi / 2, 0, 0), scale=(1, 1.05, 1)); o.append(mouth)
    for i in range(9):
        a = math.pi * i / 8
        o.append(ico("g", PEAK if i % 2 else PEAK_D, (.05 + math.cos(a) * .72, -1.33, .42 + math.sin(a) * .72), (1, .9, 1), r=.22, sub=1, jit=.05, seed=i))
    for x, z, h, t in ((-.22, .12, .5, .25), (0, .1, .72, -.05), (.24, .1, .44, -.35), (.38, .08, .26, -.5)):
        o.append(cyl("g", CRYSTAL, (.05 + x, -1.52, z + h / 2), .085, h, verts=6, r2=.015, rot=(0, -t, 0)))
    for x, y, h, t in ((-1.15, -1.5, .42, .3), (1.3, -1.6, .5, -.2), (1.5, -1.45, .3, -.5)): o.append(cyl("g", CRYSTAL, (x, y, h / 2), .075, h, verts=6, r2=.012, rot=(0, -t, 0)))
    for x, y, s, k in ((-3.2, -.6, .8, 1), (-2.5, -1.5, .95, 2), (3.1, -.5, .9, 3), (2.6, -1.9, .7, 4)): o += pine(x, y, s, PINE, PINE_D, seed=k)
    for x, y, s, k in ((-1.4, -2.7, .42, 3), (1.0, -2.9, .3, 6), (2.0, -.7, .4, 9), (-.4, -3.4, .22, 2)): o.append(rockm(x, y, s, PEAK, k))
    join(R, o, "Mountain"); export("biome-mountain")

def make_lot():
    reset(); R = root("Lot"); o = ground(GRASS, DIRT, ROCK, 2)
    for x, y, s, k in ((-3.3, .6, .3, 3), (2.9, -2.4, .3, 5), (.9, -3.5, .2, 8), (3.6, .4, .22, 9)): o.append(rockm(x, y, s, STONE, k))
    rnd = random.Random(9)
    for i in range(34):
        a, d = rnd.uniform(0, math.tau), rnd.uniform(2.9, 3.9); x, y = math.cos(a) * d, math.sin(a) * d
        o.append(cyl("g", LEAF if i % 2 else LEAF_D, (x, y, .11), .045, .22, verts=4, r2=0, rot=(rnd.uniform(-.3, .3), rnd.uniform(-.3, .3), 0)))
    join(R, o, "Lot"); export("lot")

# deeper colours: the palette is written in sRGB, the renderer reads it as linear light
for m in MATS.values():
    b = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    c = b.inputs["Base Color"].default_value
    k = 1.12 if "Snow" in m.name else 1.25 if m.name.startswith("H") else 1.5
    b.inputs["Base Color"].default_value = (*[v ** k for v in c[:3]], 1)

make_house(); make_lot(); make_forest(); make_snow(); make_desert(); make_mountain()
print("DONE")
