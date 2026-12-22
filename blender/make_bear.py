# Brown bear for the site, sculpted from the proportions of real photographs (profile, front, head).
#   blender --background --factory-startup --python make_bear.py -- <out.glb>
# The body is one signed-distance sculpt turned into a mesh; the fur itself is drawn by the page
# (js/fur.js) from per-vertex data saved here: fur colour, fur length and combing direction.
import bpy, sys, os, math
import numpy as np
import openvdb as vdb
from mathutils import Vector

args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT = args[0] if args else os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "models", "bear.glb")
for o in list(bpy.data.objects):
    bpy.data.objects.remove(o, do_unlink=True)
sc = bpy.context.scene
F = np.float32

# ================================================================ distance helpers (front is -Y, ground z = 0)
def smin(a, b, k):
    h = np.clip(0.5 + 0.5 * (b - a) / k, 0, 1)
    return b + (a - b) * h - k * h * (1 - h)
def smax(a, b, k):
    return -smin(-a, -b, k)
def ell(P, c, r):
    q = [(P[i] - c[i]) / r[i] for i in range(3)]
    k0 = np.sqrt(q[0] ** 2 + q[1] ** 2 + q[2] ** 2)
    k1 = np.sqrt((q[0] / r[0]) ** 2 + (q[1] / r[1]) ** 2 + (q[2] / r[2]) ** 2) + 1e-6
    return k0 * (k0 - 1) / k1
def cone(P, a, b, ra, rb):
    a, b = np.array(a, F), np.array(b, F)
    ab = b - a
    t = np.clip(sum((P[i] - a[i]) * ab[i] for i in range(3)) / (ab @ ab), 0, 1)
    d = np.sqrt(sum((P[i] - (a[i] + ab[i] * t)) ** 2 for i in range(3)))
    return d - (ra + (rb - ra) * t)
def loft(P, rows, p=2.2, soft=5):
    """rows: (y, top, bottom, half width), front to back; a body drawn by its outline."""
    r = np.array(sorted(rows), F)
    ys = np.linspace(r[0, 0], r[-1, 0], 400, dtype=F)
    k = np.ones(soft * 6 + 1) / (soft * 6 + 1)
    tab = []
    for c in (1, 2, 3):
        v = np.interp(ys, r[:, 0], r[:, c])
        tab.append(np.convolve(np.pad(v, soft * 3, mode="edge"), k, "valid"))
    y = np.clip(P[1], ys[0], ys[-1])
    top, bot, w = (np.interp(y, ys, t).astype(F) for t in tab)
    c, h = (top + bot) / 2, np.maximum((top - bot) / 2, 0.004)
    w = np.maximum(w, 0.004)
    rr = (np.abs(P[0] / w) ** p + np.abs((P[2] - c) / h) ** p) ** (1 / p)
    return np.sqrt(((np.maximum(rr - 1, 0)) * np.minimum(w, h)) ** 2 + (P[1] - y) ** 2) + np.minimum(rr - 1, 0) * np.minimum(w, h)

# ================================================================ head frame: local origin in the skull, pitched down
HC = np.array([0, -1.06, 1.0], F)
HS = 1.14                                  # a brown bear has a big head
PITCH = math.radians(13)
cp, sp = math.cos(PITCH), math.sin(PITCH)
def to_head(P):
    y, z = (P[1] - HC[1]) / HS, (P[2] - HC[2]) / HS
    return (P[0] / HS, y * cp + z * sp, -y * sp + z * cp)
def from_head(v):
    x, y, z = (c * HS for c in v)
    return (x, HC[1] + y * cp - z * sp, HC[2] + y * sp + z * cp)

EYE = (0.080, -0.166, 0.056)
EAR = (0.148, 0.060, 0.142)
NOSE = (0, -0.402, 0.018)

# ---------------------------------------------------------------- outlines read off the side photographs
TORSO = [  # y, top, bottom, half width
    (0.76, 0.86, 0.66, 0.07), (0.72, 0.96, 0.56, 0.18), (0.63, 1.05, 0.48, 0.27), (0.50, 1.105, 0.45, 0.325),
    (0.30, 1.13, 0.43, 0.36), (0.10, 1.13, 0.41, 0.375), (-0.10, 1.135, 0.40, 0.375), (-0.27, 1.155, 0.41, 0.355),
    (-0.42, 1.180, 0.44, 0.335), (-0.58, 1.180, 0.49, 0.31), (-0.72, 1.165, 0.57, 0.275), (-0.86, 1.150, 0.62, 0.245),
    (-1.00, 1.115, 0.73, 0.205), (-1.06, 1.07, 0.84, 0.13)]
HEAD = [
    (0.20, 0.08, -0.12, 0.10), (0.12, 0.145, -0.165, 0.158), (0.03, 0.166, -0.180, 0.176), (-0.06, 0.156, -0.175, 0.166),
    (-0.125, 0.130, -0.162, 0.140), (-0.175, 0.095, -0.150, 0.110), (-0.23, 0.071, -0.140, 0.090), (-0.30, 0.060, -0.130, 0.080),
    (-0.350, 0.053, -0.120, 0.074), (-0.376, 0.044, -0.108, 0.064), (-0.390, 0.030, -0.092, 0.050)]
LEG_F = [(0.245, -0.44, 0.80), (0.250, -0.35, 0.47), (0.240, -0.45, 0.13), (0.235, -0.63, 0.03)]
LEG_B = [(0.190, 0.40, 0.78), (0.240, 0.27, 0.45), (0.230, 0.53, 0.17), (0.235, 0.24, 0.03)]
TOES = (-0.064, -0.033, 0.0, 0.033, 0.064)
def toe_pos(front, k):
    dx = TOES[k]
    base = LEG_F[3] if front else LEG_B[3]
    w = 1.12 if front else 1.0
    return (base[0] + dx * w, base[1] + 0.02 + abs(dx) * 0.45, 0.036)

def field(P):
    A = (np.abs(P[0]), P[1], P[2])       # mirrored
    d = loft(P, TORSO, 2.25)
    d = smin(d, ell(A, (0.17, -0.42, 0.86), (0.165, 0.24, 0.29)), 0.07)      # shoulder mass
    d = smin(d, ell(A, (0.0, -0.40, 1.07), (0.14, 0.30, 0.125)), 0.10)       # low hump over the shoulders
    d = smin(d, ell(A, (0.165, 0.40, 0.72), (0.205, 0.31, 0.33)), 0.09)        # haunch
    d = smin(d, ell(A, (0.0, -0.64, 0.68), (0.20, 0.17, 0.20)), 0.10)        # chest
    d = smin(d, ell(A, (0.0, 0.765, 0.86), (0.034, 0.035, 0.05)), 0.05)         # stub tail
    # front leg: a straight pillar
    a, b, c, e = LEG_F
    leg = cone(A, (a[0] - 0.035, a[1], 0.74), b, 0.150, 0.122)
    leg = smin(leg, cone(A, b, c, 0.118, 0.092), 0.06)
    leg = smin(leg, ell(A, (b[0], b[1] + 0.05, b[2] + 0.01), (0.075, 0.08, 0.09)), 0.05)
    paw = ell(A, (e[0], -0.525, 0.058), (0.090, 0.125, 0.060))
    paw = smin(paw, ell(A, (c[0], c[1] - 0.005, 0.10), (0.082, 0.09, 0.085)), 0.04)
    for k in range(5):
        t = toe_pos(True, k)
        paw = smin(paw, ell(A, t, (0.0215, 0.042, 0.032)), 0.010)
    leg = smin(leg, paw, 0.035)
    d = smin(d, leg, 0.10)
    # hind leg: thigh, hock, flat foot
    a, b, c, e = LEG_B
    leg = cone(A, (0.200, 0.40, 0.68), (b[0], b[1] + 0.07, b[2]), 0.20, 0.155)
    leg = smin(leg, cone(A, (b[0], b[1] + 0.09, b[2]), c, 0.145, 0.092), 0.07)
    foot = cone(A, (c[0], c[1] - 0.01, 0.075), (e[0], e[1] + 0.09, 0.055), 0.070, 0.064)
    foot = smin(foot, ell(A, (e[0], e[1] + 0.085, 0.05), (0.088, 0.10, 0.052)), 0.03)
    foot = smin(foot, cone(A, c, (c[0], c[1] - 0.01, 0.08), 0.092, 0.080), 0.04)
    for k in range(5):
        t = toe_pos(False, k)
        foot = smin(foot, ell(A, t, (0.0205, 0.040, 0.030)), 0.010)
    leg = smin(leg, foot, 0.04)
    d = smin(d, leg, 0.06)
    # head
    H = to_head(A)
    h = loft(H, HEAD, 2.35, 3)
    h = smin(h, ell(H, (0.105, -0.01, -0.055), (0.095, 0.115, 0.105)), 0.05)  # cheeks: the broad face
    h = smin(h, ell(H, (0.060, -0.145, 0.095), (0.042, 0.055, 0.026)), 0.035)  # brow
    h = smin(h, ell(H, (0.034, -0.325, -0.050), (0.042, 0.066, 0.046)), 0.025)  # upper lip pads
    h = smin(h, ell(H, (0.0, -0.26, -0.124), (0.054, 0.108, 0.032)), 0.022)   # lower jaw
    # mouth line, eye sockets
    my = np.clip((-0.215 - H[1]) / 0.03, 0, 1)
    line = np.abs(H[2] - (-0.100 - 0.26 * np.clip(H[1] + 0.33, -0.05, 0.12)))
    h = h + 0.0035 * my * np.exp(-(line / 0.006) ** 2)
    h = smax(h, -ell(H, (EYE[0] + 0.008, EYE[1] - 0.012, EYE[2]), (0.020, 0.022, 0.016)), 0.018)
    # round ears, turned a little out, with a hollow in front
    ex, ey, ez = H[0] - EAR[0], H[1] - EAR[1], H[2] - EAR[2]
    ca, sa = math.cos(0.42), math.sin(0.42)
    E = (ex * ca + ey * sa, -ex * sa + ey * ca, ez)
    ear = ell(E, (0, 0, 0), (0.058, 0.032, 0.056))
    ear = smin(ear, ell(E, (-0.012, 0.0, -0.045), (0.058, 0.036, 0.045)), 0.03)
    ear = smax(ear, -ell(E, (0.004, -0.030, 0.006), (0.037, 0.026, 0.037)), 0.012)
    h = smin(h, ear, 0.022)
    d = smin(d, h * HS, 0.075)
    return smax(d, -(P[2] - 0.004), 0.01)      # flat on the ground

def mesh_from(fn, lo, hi, vox, name):
    ax = [np.arange(l, h, vox, dtype=F) for l, h in zip(lo, hi)]
    P = np.meshgrid(*ax, indexing="ij")
    v = fn(P).astype(F)
    g = vdb.FloatGrid(1.0)
    g.copyFromArray(np.clip(v, -vox * 4, vox * 4))
    pts, quads = g.convertToQuads(0.0)
    pts = pts * vox + np.array(lo)
    me = bpy.data.meshes.new(name)
    me.from_pydata(pts.tolist(), [], quads[:, ::-1].tolist())
    me.update()
    ob = bpy.data.objects.new(name, me)
    sc.collection.objects.link(ob)
    return ob
def only(*obs):
    bpy.ops.object.select_all(action="DESELECT")
    for o in obs: o.select_set(True)
    bpy.context.view_layer.objects.active = obs[-1]
def apply_mod(ob, kind, **kw):
    m = ob.modifiers.new(kind, kind)
    for k, v in kw.items(): setattr(m, k, v)
    only(ob)
    bpy.ops.object.modifier_apply(modifier=m.name)

body = mesh_from(field, (-0.56, -1.56, -0.04), (0.56, 1.12, 1.34), 0.0075, "BearBody")
n = np.array([p.normal[:] for p in body.data.polygons[:2000]]); c = np.array([p.center[:] for p in body.data.polygons[:2000]])
print("SCULPT", len(body.data.polygons))
# keep the face and paws dense, the torso light
vg = body.vertex_groups.new(name="keep")
co = np.empty(len(body.data.vertices) * 3, F); body.data.vertices.foreach_get("co", co); co = co.reshape(-1, 3)
hl = to_head(co.T)
keep = np.clip((0.10 - hl[1]) / 0.12, 0, 1) * (co[:, 1] < -0.8)
keep = np.maximum(keep, (hl[2] > 0.13) * (hl[1] < 0.18) * 0.7)
keep = np.maximum(keep, (co[:, 2] < 0.1) * 0.55)
for lvl in np.unique(np.round(keep, 1)):
    if lvl > 0: vg.add(np.nonzero(np.round(keep, 1) == lvl)[0].tolist(), float(lvl), "REPLACE")
apply_mod(body, "TRIANGULATE")
apply_mod(body, "DECIMATE", ratio=60000 / len(body.data.polygons))
apply_mod(body, "DECIMATE", ratio=19000 / len(body.data.polygons), vertex_group="keep", invert_vertex_group=True, vertex_group_factor=0.12)
body.vertex_groups.clear()
apply_mod(body, "TRIANGULATE")
for p in body.data.polygons: p.use_smooth = True
# outward normals
import bmesh
bm = bmesh.new(); bm.from_mesh(body.data); bmesh.ops.recalc_face_normals(bm, faces=bm.faces); bm.to_mesh(body.data); bm.free()
print("BODY", len(body.data.polygons), "tris", len(body.data.vertices), "verts")

# uv: even density everywhere, the page grows the strands in uv space
only(body)
bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.mesh.select_all(action="SELECT")
bpy.ops.uv.smart_project(angle_limit=math.radians(75), island_margin=0.002)
bpy.ops.object.mode_set(mode="OBJECT")

# ================================================================ fur data per vertex
me = body.data
nv = len(me.vertices)
co = np.empty(nv * 3, F); me.vertices.foreach_get("co", co); co = co.reshape(-1, 3)
no = np.array([v.normal[:] for v in me.vertices], F)
ax_ = np.abs(co[:, 0])
hx, hy, hz = to_head((ax_, co[:, 1], co[:, 2]))
def step(a, b, v):
    t = np.clip((v - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)
is_head = step(0.16, 0.02, hy) * step(-0.24, -0.15, hz)
is_muz = step(-0.13, -0.29, hy) * is_head
legz = step(0.62, 0.30, co[:, 2]) * step(0.08, 0.16, ax_)
belly = step(0.62, 0.48, co[:, 2]) * step(-0.75, -0.55, co[:, 1]) * (1 - legz)
ear = step(0.11, 0.15, hz) * step(0.09, 0.105, ax_) * step(-0.02, 0.02, hy) * step(0.2, 0.14, hy)
paw = step(0.15, 0.05, co[:, 2])
ruff = step(-0.45, -0.75, co[:, 1]) * (1 - is_head)
eye_d = np.sqrt((hx - EYE[0]) ** 2 + (hy - EYE[1]) ** 2 + (hz - EYE[2]) ** 2)
nose_d = np.sqrt((hx) ** 2 + (hy - NOSE[1]) ** 2 + (hz - NOSE[2] + 0.005) ** 2)
lip = step(-0.2, -0.24, hy) * np.exp(-((hz - (-0.100 - 0.26 * np.clip(hy + 0.33, -0.05, 0.12))) / 0.009) ** 2)

L = np.full(nv, 0.080, F)
L += 0.020 * belly + 0.030 * ruff
L += 0.012 * step(0.4, 0.72, co[:, 1])
L = L * (1 - legz) + 0.060 * legz
L = L * (1 - paw) + 0.016 * paw
L = L * (1 - is_head) + 0.034 * is_head
L += 0.026 * is_head * step(-0.08, 0.06, hy) * step(0.06, -0.1, hz)       # cheek ruff
L = L * (1 - is_muz) + 0.0065 * is_muz
L = L * (1 - ear) + 0.020 * ear
L *= step(0.022, 0.050, eye_d) * step(0.034, 0.055, nose_d) * (1 - 0.8 * lip)
L *= step(0.004, 0.03, co[:, 2])

# combing direction: back along the body, down the flanks and legs, back from the nose on the face
def norm(v): return v / (np.linalg.norm(v, axis=1, keepdims=True) + 1e-6)
sx = np.sign(co[:, 0])
D = np.stack([sx * 0.10, np.full(nv, 0.85), -0.35 - 0.9 * step(1.05, 0.7, co[:, 2])], 1)
D = D * (1 - legz[:, None]) + np.stack([sx * 0.0, np.full(nv, 0.25), np.full(nv, -1.0)], 1) * legz[:, None]
back = np.array([0, cp, sp]); up = np.array([0, -sp, cp])
face = back[None] * 0.9 + up[None] * (0.25 * step(0.0, 0.1, hz) - 0.75 * step(0.0, -0.12, hz))[:, None] + np.stack([sx * 0.45, 0 * sx, 0 * sx], 1)
D = D * (1 - is_head[:, None]) + face * is_head[:, None]
earv = np.stack([sx * 0.5, 0 * sx + 0.1, 0 * sx + 1.0], 1)
D = D * (1 - ear[:, None]) + earv * ear[:, None]
D = norm(D)
D = D - no * (D * no).sum(1, keepdims=True)
D = D / np.maximum(np.linalg.norm(D, axis=1, keepdims=True), 0.35)

# colour (linear): warm brown coat, golden shoulders and back, dark legs, tan muzzle
def srgb(r, g, b):
    c = np.array([r, g, b]) / 255.0
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)
rng = np.random.default_rng(4)
def blotch(freq, seed):
    r = np.random.default_rng(seed); s = np.zeros(nv)
    for _ in range(14):
        d = r.normal(size=3); d /= np.linalg.norm(d)
        s += np.sin((co @ d) * freq * r.uniform(0.6, 1.5) + r.uniform(0, 6.28))
    return s / 14 ** 0.5
def mixc(C, col, w): return C * (1 - w[:, None]) + col[None] * w[:, None]
C = np.tile(srgb(116, 84, 60), (nv, 1))
C = mixc(C, srgb(150, 114, 82), step(0.80, 1.12, co[:, 2]) * 0.55)
C = mixc(C, srgb(160, 122, 88), step(-0.2, -0.5, co[:, 1]) * step(0.75, 1.05, co[:, 2]) * (1 - is_head) * 0.45)
C = mixc(C, srgb(92, 68, 51), belly * 0.7)
C = mixc(C, srgb(94, 69, 52), legz * 0.95)
C = mixc(C, srgb(76, 56, 44), paw * 0.8)
C = mixc(C, srgb(134, 98, 68), is_head * 0.8)
C = mixc(C, srgb(108, 77, 54), is_head * step(-0.02, -0.12, hy) * step(0.10, 0.03, ax_) * step(0.05, 0.11, hz) * 0.5)
C = mixc(C, srgb(156, 124, 94), is_muz * 0.85)
C = mixc(C, srgb(138, 104, 76), ear * 0.6)
inner = ear * step(0.2, -0.4, no @ back)
C = mixc(C, srgb(74, 48, 34), inner * 0.8)
C *= (1 + 0.13 * blotch(9, 1) + 0.09 * blotch(26, 2))[:, None]
C = mixc(C, srgb(34, 23, 19), step(0.040, 0.024, eye_d) * 0.95)       # dark eyelids
C = mixc(C, srgb(28, 21, 19), step(0.050, 0.036, nose_d))
C = mixc(C, srgb(34, 23, 20), lip * 0.95)
C = np.clip(C, 0.002, 1)

a = me.color_attributes.new("Color", "FLOAT_COLOR", "POINT")
a.data.foreach_set("color", np.hstack([C, np.ones((nv, 1))]).astype(F).ravel())
a = me.attributes.new("_comb", "FLOAT_VECTOR", "POINT"); a.data.foreach_set("vector", D.astype(F).ravel())
a = me.attributes.new("_len", "FLOAT", "POINT"); a.data.foreach_set("value", L.astype(F))
print("LEN", L.min(), L.max())

# ================================================================ skeleton: spine, neck, head, three joints a leg
arm = bpy.data.armatures.new("BearRig"); rig = bpy.data.objects.new("BearRig", arm); sc.collection.objects.link(rig)
only(rig); bpy.ops.object.mode_set(mode="EDIT")
eb = arm.edit_bones
def bone(name, h, t, parent=None):
    b = eb.new(name); b.head = h; b.tail = t; b.roll = 0
    if parent: b.parent = eb[parent]
bone("Hips", (0, 0.20, 0.84), (0, 0.65, 0.84))
bone("Spine", (0, 0.20, 0.84), (0, -0.55, 0.88), "Hips")
bone("Neck", (0, -0.55, 0.90), (0, -0.95, 0.96), "Spine")
bone("Head", (0, -0.95, 0.96), from_head((0, -0.38, -0.03)), "Neck")
for s, tag in ((-1, "L"), (1, "R")):
    for pts, pre, par in ((LEG_F, "F", "Spine"), (LEG_B, "B", "Hips")):
        q = [(p[0] * s, p[1], p[2]) for p in pts]
        bone("Leg" + pre + tag, q[0], q[1], par)
        bone("Shin" + pre + tag, q[1], q[2], "Leg" + pre + tag)
        bone("Paw" + pre + tag, q[2], q[3], "Shin" + pre + tag)
bpy.ops.object.mode_set(mode="OBJECT")
only(body, rig)
bpy.ops.object.parent_set(type="ARMATURE_AUTO")
# the face must not stretch
names = {g.index: g.name for g in body.vertex_groups}
hg = body.vertex_groups["Head"]
stiff = np.nonzero((hy < 0.02) & (co[:, 1] < -0.85))[0]
for g in body.vertex_groups:
    if g.name != "Head": g.remove(stiff.tolist())
hg.add(stiff.tolist(), 1.0, "REPLACE")
w0 = sum(1 for v in me.vertices if sum(g.weight for g in v.groups) < 0.01)
print("UNWEIGHTED", w0)

# ================================================================ eyes, nose, claws
def mat(name, rgb, rough, spec=0.5):
    m = bpy.data.materials.new(name); m.use_nodes = True
    b = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    b.inputs["Base Color"].default_value = (*rgb, 1); b.inputs["Roughness"].default_value = rough
    return m
def vcol_mat(name):
    m = mat(name, (1, 1, 1), 0.95)
    b = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    v = m.node_tree.nodes.new("ShaderNodeVertexColor"); v.layer_name = "Color"
    m.node_tree.links.new(v.outputs["Color"], b.inputs["Base Color"])
    return m
me.materials.append(vcol_mat("Fur"))
EYEM, IRIS = mat("Eye", (0.006, 0.004, 0.003), 0.06), mat("Iris", (0.075, 0.030, 0.010), 0.10)
NOSEM, CLAWM = mat("Nose", (0.012, 0.010, 0.010), 0.38), mat("Claw", (0.050, 0.036, 0.026), 0.38)

def skin_to(o, bone_name):
    only(o); bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    g = o.vertex_groups.new(name=bone_name); g.add(list(range(len(o.data.vertices))), 1.0, "REPLACE")
    for p in o.data.polygons: p.use_smooth = True
    o.parent = rig
    m = o.modifiers.new("Armature", "ARMATURE"); m.object = rig
SMALL = []
for s in (-1, 1):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=20, ring_count=12, radius=0.0155 * HS, location=from_head((EYE[0] * s, EYE[1], EYE[2])))
    e = bpy.context.active_object
    e.data.materials.append(IRIS); e.data.materials.append(EYEM)
    look = Vector((0.55 * s, -1.0, -0.05)).normalized()
    for p in e.data.polygons:
        p.material_index = 1 if (p.center.normalized().dot(look) > 0.93 or p.center.normalized().dot(look) < 0.62) else 0
    skin_to(e, "Head"); SMALL.append(e)

def nose_field(P):
    X = np.abs(P[0]); y, z = P[1], P[2]
    d = ell((X, y, z), (0.0, 0.012, 0.004), (0.043, 0.034, 0.029))
    d = smin(d, ell((X, y, z), (0.022, 0.012, -0.002), (0.022, 0.030, 0.021)), 0.012)
    d = smin(d, ell((X, y, z), (0.0, 0.010, -0.026), (0.013, 0.022, 0.020)), 0.012)
    d = smax(d, -ell((X, y, z), (0.021, -0.020, 0.000), (0.0095, 0.018, 0.0085)), 0.005)      # nostrils
    d = smax(d, -ell((X, y, z), (0.036, -0.010, -0.007), (0.012, 0.018, 0.0045)), 0.004)      # side slits
    return d + 0.0035 * np.exp(-(X / 0.0022) ** 2) * (z < 0.004)
nose = mesh_from(nose_field, (-0.06, -0.045, -0.06), (0.06, 0.06, 0.05), 0.0017, "NoseMesh")
apply_mod(nose, "SMOOTH", factor=0.5, iterations=3)
apply_mod(nose, "DECIMATE", ratio=2200 / (2 * len(nose.data.polygons)))
bm = bmesh.new(); bm.from_mesh(nose.data); bmesh.ops.recalc_face_normals(bm, faces=bm.faces); bm.to_mesh(nose.data); bm.free()
nose.data.materials.append(NOSEM)
nose.location = from_head(NOSE); nose.rotation_euler = (PITCH, 0, 0); nose.scale = (HS, HS, HS)
skin_to(nose, "Head"); SMALL.append(nose)

def claw(front, k, s):
    t = toe_pos(front, k)
    ln, r = (0.072, 0.0095) if front else (0.046, 0.0085)
    seg, ring = 7, 8
    v, f = [], []
    for i in range(seg + 1):
        u = i / seg
        y = -ln * (u - 0.12 * u * u); z = 0.004 - 0.030 * u * u * (ln / 0.07); rr = r * (1 - u) ** 0.65 + 0.0006
        for j in range(ring):
            a = j / ring * 2 * math.pi
            v.append((math.cos(a) * rr * 0.72, y, z + math.sin(a) * rr * 1.15))
    for i in range(seg):
        for j in range(ring):
            q = (j + 1) % ring
            f.append((i * ring + j, i * ring + q, (i + 1) * ring + q, (i + 1) * ring + j))
    m = bpy.data.meshes.new("Claw"); m.from_pydata(v, [], f); m.update()
    o = bpy.data.objects.new("Claw", m); sc.collection.objects.link(o); m.materials.append(CLAWM)
    bm = bmesh.new(); bm.from_mesh(m); bmesh.ops.recalc_face_normals(bm, faces=bm.faces); bm.to_mesh(m); bm.free()
    o.location = (t[0] * s, t[1] - 0.030, t[2] + 0.002); o.rotation_euler = (0, 0, TOES[k] * 1.6 * s)
    skin_to(o, "Paw" + ("F" if front else "B") + ("R" if s > 0 else "L")); SMALL.append(o)
for s in (-1, 1):
    for front in (True, False):
        for k in range(5): claw(front, k, s)
only(*SMALL); bpy.ops.object.join()
small = bpy.context.view_layer.objects.active; small.name = "BearParts"

bpy.ops.object.select_all(action="SELECT")
bpy.ops.export_scene.gltf(filepath=OUT, export_format="GLB", use_selection=True, export_yup=True, export_skins=True,
                          export_attributes=True, export_vertex_color="MATERIAL", export_animations=False)
print("EXPORTED", OUT, os.path.getsize(OUT))
