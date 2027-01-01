"""Six scientific models, built and animated procedurally in Blender.

blender -b --factory-startup -P render/models.py -- NAME OUTDIR START END STEP [--samples N] [--brain FILE] [--scale PCT]
NAME: physics | neuro | quantum | hardware | crypto | verify
"""
import math
import sys
import time
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector

argv = sys.argv[sys.argv.index("--") + 1:]
NAME, OUT = argv[0], Path(argv[1])
START, END, STEP = map(int, argv[2:5])
def opt(k, d): return argv[argv.index(k) + 1] if k in argv else d
SAMPLES, BRAIN, SCALE = int(opt("--samples", 32)), opt("--brain", ""), int(opt("--scale", 100))
W, H, FPS, SECONDS = 600, 300, 15, 12.0
N = int(FPS * SECONDS)
TAU = 2 * math.pi
EXPORT = opt("--export", "")                          # write browser geometry instead of rendering
bpy.ops.wm.read_factory_settings(use_empty=True)
S = bpy.context.scene


# ---------------------------------------------------------------- helpers
def act(): return bpy.context.active_object


def link(o, parent=None):
    S.collection.objects.link(o)
    if parent: o.parent = parent
    return o


def empty(name, parent=None): return link(bpy.data.objects.new(name, None), parent)


def pbr(name, color, rough, metal=0., emit=None, strength=0., coat=0., alpha=1., trans=0., ior=1.45, aniso=0.):
    m = bpy.data.materials.new(name); m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"].inputs
    b["Base Color"].default_value = (*color, 1); b["Roughness"].default_value = rough; b["Metallic"].default_value = metal
    b["Coat Weight"].default_value = coat; b["Alpha"].default_value = alpha; b["Transmission Weight"].default_value = trans; b["IOR"].default_value = ior
    b["Anisotropic"].default_value = aniso
    if emit: b["Emission Color"].default_value = (*emit, 1); b["Emission Strength"].default_value = strength
    return m


def glow(name, color, strength, alpha=1.):
    """Emission mixed with transparency."""
    m = bpy.data.materials.new(name); m.use_nodes = True; n, l = m.node_tree.nodes, m.node_tree.links; n.clear()
    e, t, x, o = n.new("ShaderNodeEmission"), n.new("ShaderNodeBsdfTransparent"), n.new("ShaderNodeMixShader"), n.new("ShaderNodeOutputMaterial")
    e.inputs[0].default_value = (*color, 1); e.inputs[1].default_value = strength; x.inputs[0].default_value = alpha
    l.new(t.outputs[0], x.inputs[1]); l.new(e.outputs[0], x.inputs[2]); l.new(x.outputs[0], o.inputs[0])
    return m


def attr_glow(name, strength=1., additive=True):
    """Emission driven by the vertex colour 'col' (animated per frame)."""
    m = bpy.data.materials.new(name); m.use_nodes = True; n, l = m.node_tree.nodes, m.node_tree.links; n.clear()
    a, e, o = n.new("ShaderNodeAttribute"), n.new("ShaderNodeEmission"), n.new("ShaderNodeOutputMaterial")
    a.attribute_name = "col"; e.inputs[1].default_value = strength; l.new(a.outputs["Color"], e.inputs[0])
    if additive:
        t, x = n.new("ShaderNodeBsdfTransparent"), n.new("ShaderNodeAddShader")
        l.new(t.outputs[0], x.inputs[0]); l.new(e.outputs[0], x.inputs[1]); l.new(x.outputs[0], o.inputs[0])
    else: l.new(e.outputs[0], o.inputs[0])
    return m


def mesh(name, v, f, mat, parent=None, smooth=True):
    v, f = np.asarray(v, np.float32), np.asarray(f, np.int32)
    me = bpy.data.meshes.new(name); k = f.shape[1]
    me.vertices.add(len(v)); me.vertices.foreach_set("co", v.reshape(-1))
    me.loops.add(f.size); me.loops.foreach_set("vertex_index", f.reshape(-1))
    me.polygons.add(len(f)); me.polygons.foreach_set("loop_start", np.arange(0, f.size, k, dtype=np.int32))
    me.update(calc_edges=True); me.polygons.foreach_set("use_smooth", np.full(len(f), smooth))
    me.materials.append(mat); return link(bpy.data.objects.new(name, me), parent)


def set_col(o, c):
    me = o.data
    a = me.color_attributes.get("col") or me.color_attributes.new("col", "FLOAT_COLOR", "POINT")
    a.data.foreach_set("color", np.concatenate([np.asarray(c, np.float32), np.ones((len(c), 1), np.float32)], 1).reshape(-1)); me.update()


def set_co(o, v): o.data.vertices.foreach_set("co", np.asarray(v, np.float32).reshape(-1)); o.data.update()


class Tubes:
    """Many polylines as one tube mesh whose points and colours can be updated each frame."""
    def __init__(self, name, count, length, mat, parent=None, sides=6):
        if EXPORT: sides = min(sides, 5)
        self.c, self.n, self.s = count, length, sides
        i, j, k = np.meshgrid(np.arange(count), np.arange(length - 1), np.arange(sides), indexing="ij")
        b = lambda j, k: (i * length + j) * sides + k % sides
        f = np.stack([b(j, k), b(j, k + 1), b(j + 1, k + 1), b(j + 1, k)], -1).reshape(-1, 4)
        self.o = mesh(name, np.zeros((count * length * sides, 3)), f, mat, parent); self.o["tube"] = [count, length, sides]

    def update(self, p, r, col=None):
        p = np.asarray(p, float); t = np.gradient(p, axis=1); t /= np.linalg.norm(t, axis=-1, keepdims=True) + 1e-9
        up = np.where(abs(t[..., 2:]) > .9, [[[1., 0, 0]]], [[[0, 0, 1.]]])
        a = np.cross(t, up); a /= np.linalg.norm(a, axis=-1, keepdims=True) + 1e-9; b = np.cross(t, a)
        q = TAU * np.arange(self.s) / self.s
        r = np.broadcast_to(r, p.shape[:2])[..., None, None]
        set_co(self.o, p[:, :, None] + r * (np.cos(q)[:, None] * a[:, :, None] + np.sin(q)[:, None] * b[:, :, None]))
        if col is not None: set_col(self.o, np.repeat(np.broadcast_to(col, (*p.shape[:2], 3)).reshape(-1, 3), self.s, 0))


def sphere(r, loc, mat, parent=None, seg=48):
    if EXPORT: seg = max(10, seg // 2)
    bpy.ops.mesh.primitive_uv_sphere_add(segments=seg, ring_count=seg // 2, radius=r, location=loc); o = act()
    bpy.ops.object.shade_smooth(); o.data.materials.append(mat); o.parent = parent; return o


def cyl(r, z0, z1, mat, parent=None, xy=(0, 0), seg=96, bevel=0.):
    if EXPORT: seg, bevel = (max(6, seg // 2) if seg > 20 else max(5, seg * 3 // 5) if seg > 6 else 6), (bevel if r > .9 else 0.)
    bpy.ops.mesh.primitive_cylinder_add(vertices=seg, radius=r, depth=z1 - z0, location=(*xy, (z0 + z1) / 2)); o = act()
    if bevel:
        b = o.modifiers.new("b", "BEVEL"); b.width = bevel; b.segments = 1 if EXPORT else 3; b.limit_method = "ANGLE"
    bpy.ops.object.shade_smooth_by_angle(angle=math.radians(35)); o.data.materials.append(mat); o.parent = parent; return o


def box(size, loc, mat, parent=None, bevel=0.):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc); o = act(); o.scale = size; bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    if bevel:
        b = o.modifiers.new("b", "BEVEL"); b.width = bevel; b.segments = 3
    bpy.ops.object.shade_smooth_by_angle(angle=math.radians(35)); o.data.materials.append(mat); o.parent = parent; return o


def softbox(loc, size, color, power, target=(0, 0, 0)):
    d = bpy.data.lights.new("softbox", "AREA"); d.shape = "RECTANGLE"; d.size, d.size_y = size; d.color = color; d.energy = power
    o = link(bpy.data.objects.new("softbox", d)); o.location = loc
    o.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler(); return d


def camera(loc, target, width):
    """Long lens; `width` is the framed width at the target."""
    c = bpy.data.cameras.new("cam"); o = link(bpy.data.objects.new("cam", c)); S.camera = o; o.location = loc
    o.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    c.sensor_width = 36; c.lens = 36 * (Vector(target) - Vector(loc)).length / width; c.clip_end = 500; return o


def studio(k=1.):
    softbox((-5, -6, 7), (5, 3), (1, .97, .93), 620 * k); softbox((7, -3, 3), (1.6, 6), (.72, .78, 1), 420 * k)
    softbox((-7, 1, 1), (1.2, 6), (1, .80, .55), 300 * k); softbox((1, 7, 5), (6, 2), (.74, .66, 1), 460 * k)


def smooth01(x): x = np.clip(x, 0, 1); return x * x * (3 - 2 * x)


# ---------------------------------------------------------------- 01 curved spacetime
def physics():
    """Flamm-like well with a polar grid. Test bodies follow Newtonian ellipses drawn on the sheet;
    an outgoing quadrupole ripple (m = 2) modulates the surface."""
    root = empty("root"); RM = 4.6; M = attr_glow("grid", 1.)
    def z(x, y, t):
        r = np.hypot(x, y); th = np.arctan2(y, x)
        well = -3.0 / np.sqrt(1 + (r / .58) ** 2)
        return well + .058 * np.sin(2 * th + 3.1 * r - TAU * t * 4) * smooth01((r - .7) / 1.6) * np.exp(-r * .10)
    nr, na, L = 15, 40, 130
    rad = .20 + (RM - .20) * (np.arange(nr) / (nr - 1)) ** 1.45
    rings = Tubes("rings", nr, L, M, root); spokes = Tubes("spokes", na, 90, M, root)
    th = np.linspace(0, TAU, L); sp = .20 + (RM - .2) * np.linspace(0, 1, 90) ** 1.5
    sheet_m = pbr("sheet", (.02, .008, .05), .35, emit=(.14, .03, .38), strength=.05, alpha=.30)
    gr, ga = 70, 140
    R, A = np.meshgrid(.18 + (RM - .18) * np.linspace(0, 1, gr) ** 1.5, np.linspace(0, TAU, ga, endpoint=False), indexing="ij")
    i, j = np.meshgrid(np.arange(gr - 1), np.arange(ga), indexing="ij"); j2 = (j + 1) % ga
    sheet = mesh("sheet", np.zeros((gr * ga, 3)), np.stack([i * ga + j, i * ga + j2, (i + 1) * ga + j2, (i + 1) * ga + j], -1).reshape(-1, 4), sheet_m, root)
    body_m = glow("body", (.95, .86, 1.), 9)
    orb = [(1.35, .22, .3, 5), (2.15, .12, 2.1, 3), (2.95, .28, 4.0, 2), (3.65, .08, 5.2, 1)]
    bodies = [sphere(.075, (0, 0, 0), body_m, root, 24) for _ in orb]; trails = Tubes("trails", len(orb), 70, attr_glow("trail", 1.), root, 6)
    ells = Tubes("orbits", len(orb), 140, M, root, 5)
    def kepler(a, e, w, Mn):
        E = Mn + e * np.sin(Mn)
        for _ in range(8): E = E - (E - e * np.sin(E) - Mn) / (1 - e * np.cos(E))
        x, y = a * (np.cos(E) - e), a * math.sqrt(1 - e * e) * np.sin(E)
        return x * math.cos(w) - y * math.sin(w), x * math.sin(w) + y * math.cos(w)
    def color(r, t):
        c = np.stack([np.interp(r, [.2, .9, 2.2, RM], v) for v in ([1.5, .66, .27, .012], [.72, .18, .06, .002], [2.0, 1.5, .78, .05])], -1)
        return c * (1 + .5 * np.exp(-((r - (t * 2 % 1) * 5.5) / .35) ** 2))[..., None]
    camera((0, -13.5, 4.9), (0, 0, -.98), 9.7)
    def frame(t):
        root.rotation_euler = (0, 0, TAU * t / 8 * 1)                       # 40 spokes: 1/8 turn is invisible at the seam
        rt = root.rotation_euler[2]
        zz = lambda x, y: z(x * math.cos(rt) - y * math.sin(rt), x * math.sin(rt) + y * math.cos(rt), t)
        x, y = rad[:, None] * np.cos(th), rad[:, None] * np.sin(th); r = np.hypot(x, y)
        rings.update(np.stack([x, y, zz(x, y)], -1), .0125, color(r, t))
        a = TAU * np.arange(na)[:, None] / na; x, y = sp * np.cos(a), sp * np.sin(a)
        spokes.update(np.stack([x, y, zz(x, y)], -1), .0115, color(np.hypot(x, y), t))
        x, y = R * np.cos(A), R * np.sin(A); set_co(sheet, np.stack([x, y, zz(x, y) - .012], -1))
        P, C = [], []; pe = []
        for k, (ax, e, w, n) in enumerate(orb):
            Mn = TAU * (t * n + k * .27)
            px, py = kepler(ax, e, w - rt, np.array([Mn])); bodies[k].location = (px[0], py[0], float(zz(px, py)[0]) + .075)
            q = np.linspace(0, 1, 70); tx, ty = kepler(ax, e, w - rt, Mn - 1.25 * q); P.append(np.stack([tx, ty, zz(tx, ty) + .07], -1))
            C.append((1 - q)[:, None] ** 2 * np.array([2.4, 1.9, 2.6]))
            ex, ey = kepler(ax, e, w - rt, np.linspace(0, TAU, 140)); pe.append(np.stack([ex, ey, zz(ex, ey) + .03], -1))
        trails.update(np.array(P), .024, np.array(C)); ells.update(np.array(pe), .011, np.array([.30, .16, .50]))
    return frame


# ---------------------------------------------------------------- 02 brain
def neuro():
    """Cortical surface from the Colin27 template. Sulcal depth and grazing angle drive the glass;
    impulses run along geodesic paths on the cortex."""
    d = np.load(BRAIN); V, F, depth = d["V"], d["F"], d["depth"]
    root = empty("root"); tilt = empty("tilt"); root.parent = tilt
    o = mesh("cortex", V, F, None or pbr("tmp", (1, 1, 1), 1), root)
    dm = o.modifiers.new("d", "DECIMATE"); dm.ratio = .075 if EXPORT else .28; bpy.context.view_layer.objects.active = o; o.select_set(True)
    a = o.data.attributes.new("depth", "FLOAT", "POINT"); a.data.foreach_set("value", depth.astype(np.float32))
    bpy.ops.object.modifier_apply(modifier="d")
    sm = o.modifiers.new("s", "SMOOTH"); sm.factor = .5; sm.iterations = 7; bpy.ops.object.modifier_apply(modifier="s"); bpy.ops.object.shade_smooth()
    nv = len(o.data.vertices); P = np.empty(nv * 3, np.float32); o.data.vertices.foreach_get("co", P); P = P.reshape(-1, 3)
    D = np.empty(nv, np.float32); o.data.attributes["depth"].data.foreach_get("value", D)
    nrm = np.empty(nv * 3, np.float32); o.data.vertices.foreach_get("normal", nrm); nrm = nrm.reshape(-1, 3)
    E = np.empty(len(o.data.edges) * 2, np.int32); o.data.edges.foreach_get("vertices", E); E = E.reshape(-1, 2)
    m = bpy.data.materials.new("cortex glass"); m.use_nodes = True; n, l = m.node_tree.nodes, m.node_tree.links; n.clear()
    N_ = lambda t: n.new("ShaderNode" + t)
    out, tr, em, add, gl, mix = N_("OutputMaterial"), N_("BsdfTransparent"), N_("Emission"), N_("AddShader"), N_("BsdfGlossy"), N_("MixShader")
    lw = N_("LayerWeight"); lw.inputs[0].default_value = .5
    fr = N_("Math"); fr.operation = "POWER"; l.new(lw.outputs["Facing"], fr.inputs[0]); fr.inputs[1].default_value = 3.0
    dp = N_("Attribute"); dp.attribute_name = "depth"
    mr = N_("MapRange"); l.new(dp.outputs["Fac"], mr.inputs[0]); mr.inputs[1].default_value = 1.5; mr.inputs[2].default_value = 8; mr.inputs[3].default_value = .0; mr.inputs[4].default_value = .17
    su = N_("Math"); su.operation = "ADD"; l.new(fr.outputs[0], su.inputs[0]); l.new(mr.outputs[0], su.inputs[1])
    cr = N_("ValToRGB"); l.new(su.outputs[0], cr.inputs[0]); cr.color_ramp.elements[0].color = (.002, .009, .040, 1); cr.color_ramp.elements[1].color = (.50, .80, 1, 1)
    e = cr.color_ramp.elements.new(.45); e.color = (.035, .19, .66, 1)
    l.new(cr.outputs[0], em.inputs[0]); em.inputs[1].default_value = .95
    col = N_("Attribute"); col.attribute_name = "col"; em2 = N_("Emission"); em2.inputs[1].default_value = 1.; l.new(col.outputs["Color"], em2.inputs[0]); ad2 = N_("AddShader")
    tr.inputs[0].default_value = (.10, .15, .27, 1); gl.inputs["Roughness"].default_value = .22; gl.inputs["Color"].default_value = (.75, .88, 1, 1)
    l.new(tr.outputs[0], mix.inputs[1]); l.new(gl.outputs[0], mix.inputs[2]); mix.inputs[0].default_value = .07
    l.new(mix.outputs[0], add.inputs[0]); l.new(em.outputs[0], add.inputs[1]); l.new(add.outputs[0], ad2.inputs[0]); l.new(em2.outputs[0], ad2.inputs[1]); l.new(ad2.outputs[0], out.inputs[0])
    o.data.materials.clear(); o.data.materials.append(m)
    # geodesic tracts
    import heapq
    nb = [[] for _ in range(nv)]
    w = np.linalg.norm(P[E[:, 0]] - P[E[:, 1]], axis=1) * (1 + .25 * np.minimum(D[E].mean(1), 8))
    for (p, q), c in zip(E.tolist(), w.tolist()): nb[p].append((q, c)); nb[q].append((p, c))
    rng = np.random.default_rng(4); outer = np.where(D < 2.2)[0]
    def path(s, g):
        dist, prev, h = {s: 0}, {}, [(0, s)]
        while h:
            c, u = heapq.heappop(h)
            if u == g: break
            if c > dist[u]: continue
            for v, k in nb[u]:
                if c + k < dist.get(v, 9e9): dist[v] = c + k; prev[v] = u; heapq.heappush(h, (c + k, v))
        r = [g]
        while r[-1] != s: r.append(prev[r[-1]])
        return np.array(r[::-1])
    paths = []
    while len(paths) < (30 if EXPORT else 46):
        s, g = rng.choice(outer, 2)
        if .35 < np.linalg.norm(P[s] - P[g]) < .95: paths.append(path(s, g))
    L = 80; pts = []  # smoothed and lifted slightly off the cortex
    for p in paths:
        q = P[p] + nrm[p] * .010; k = np.ones(5) / 5
        if len(q) > 9: q[2:-2] = np.stack([np.convolve(q[:, c], k, "valid") for c in range(3)], 1)
        s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(q, axis=0), axis=1))]; u = np.linspace(0, s[-1], L); pts.append(np.stack([np.interp(u, s, q[:, c]) for c in range(3)], 1))
    pts = np.array(pts); tubes = Tubes("tracts", len(pts), L, attr_glow("impulse", 1.), root, 5)
    speed = rng.integers(1, 4, len(pts)); ph = rng.random(len(pts)); u = np.linspace(0, 1, L)
    ends = pts[:, -1]; near = [np.linalg.norm(P - e, axis=1) for e in ends]
    softbox((-3, -4, 4), (3, 2), (.8, .9, 1), 70); softbox((3, 2, 3), (2, 3), (.5, .7, 1), 70)
    camera((0, -7, .65), (0, 0, -.02), 3.28)
    tilt.rotation_euler = (math.radians(4), 0, 0)
    def frame(t):
        root.rotation_euler = (0, 0, math.radians(90) + math.radians(24) * math.sin(TAU * t))      # lateral view, slow swing
        x = (t * speed + ph) % 1 * 1.5 - .15
        g = np.exp(-((u[None] - x[:, None]) / .07) ** 2) + .35 * np.exp(-np.clip(x[:, None] - u[None], 0, 9) * 9) * (u[None] < x[:, None])
        tubes.update(pts, .0042 + .0035 * g, .05 * np.array([.25, .6, 1.]) + g[..., None] * np.array([1.0, 2.0, 3.0]))
        c = np.zeros(nv)
        for k, d_ in enumerate(near):
            s = x[k] - 1
            if 0 < s < .35: c += np.exp(-(d_ / (.05 + .25 * s)) ** 2) * (1 - s / .35) * min(1, s / .04)
        set_col(o, c[:, None] * np.array([.35, .9, 1.7]))
    return frame


# ---------------------------------------------------------------- 03 dilution refrigerator
def quantum():
    """Gold-plated stages (50 K to mixing chamber), supports, coax loops, attenuators and the sample can."""
    root = empty("root")
    gold = pbr("gold", (1.0, .62, .22), .17, 1., aniso=.35); gold2 = pbr("gold satin", (.95, .56, .19), .32, 1.)
    steel = pbr("steel", (.78, .79, .82), .20, 1.); copper = pbr("copper", (.90, .42, .22), .24, 1.); dark = pbr("seal", (.05, .05, .06), .4)
    plates = [(2.10, 2.00, .17), (1.72, .80, .11), (1.42, -.36, .10), (1.02, -1.26, .10)]
    for r, z, h in plates:
        cyl(r, z, z + h, gold, root, seg=160, bevel=.018); cyl(r * .985, z - .028, z + .002, gold2, root, seg=160, bevel=.006)
        n = 2 * int(r * 8.5)
        for k in range(n):
            a = TAU * k / n; cyl(.028, z + h, z + h + .032, steel, root, (r * .93 * math.cos(a), r * .93 * math.sin(a)), 6); cyl(.024, z - .06, z - .02, steel, root, (r * .93 * math.cos(a), r * .93 * math.sin(a)), 6)
    z = [p[1] for p in plates]
    for k, (r, n) in enumerate(((1.55, 6), (1.25, 6), (.86, 6))):                      # supports
        for i in range(n):
            a = TAU * i / n + .3 * k; p = (r * math.cos(a), r * math.sin(a)); cyl(.040, z[k + 1] + .08, z[k], steel, root, p, 20)
            cyl(.062, z[k + 1] + .10, z[k + 1] + .20, gold, root, p, 24); cyl(.062, z[k] - .12, z[k], gold, root, p, 24)
    for k, (r, n) in enumerate(((1.02, 20), (.98, 20), (.62, 16))):                    # coax runs with attenuators
        for i in range(n):
            a = TAU * (i + .5) / n; p = (r * math.cos(a), r * math.sin(a)); cyl(.0155, z[k + 1] + .08, z[k], steel if i % 5 else copper, root, p, 10)
            c = z[k + 1] + .30 + .12 * (i % 2); cyl(.038, c, c + .15, gold if i % 2 else copper, root, p, 6)
    for q in (1, -1):                                                              # paired pulse-tube stages
        cyl(.24, .98, 1.86, gold2, root, (.40 * q, .14 * q), bevel=.02); cyl(.10, .92, 1.95, steel, root, (-.20 * q, .46 * q), bevel=.01)
        for k in range(7): cyl(.28, 1.05 + k * .11, 1.075 + k * .11, gold, root, (.40 * q, .14 * q))
    cyl(.34, -.24, .34, gold, root, (0, .0), bevel=.03); cyl(.25, .34, .78, steel, root, bevel=.01)
    for k in range(5): cyl(.36, -.18 + k * .11, -.15 + k * .11, copper, root)
    cyl(.27, -1.16, -.55, gold2, root, bevel=.02); cyl(.14, -.55, -.36, steel, root)
    cyl(.30, -1.82, -1.26, gold, root, bevel=.03); cyl(.33, -1.40, -1.30, gold2, root, bevel=.01); cyl(.20, -2.06, -1.82, copper, root, bevel=.03)
    # return loops from the 100 mK plate to the sample can
    nl = 24; u = np.linspace(0, 1, 60); P = []
    for i in range(nl):
        a = TAU * i / nl; r0 = 1.22 if i % 2 else .80; zt = z[2] if i % 2 else z[3]; lo = -2.02 - .10 * (i % 3)
        r = np.interp(u, [0, .5, .62, .74, .86, 1], [r0, r0, r0 * .93, r0 * .66, .40, .22]); zz = np.interp(u, [0, .5, .62, .74, .86, 1], [zt, lo + .32, lo + .09, lo, lo + .02, lo + .16])
        for _ in range(5): r[1:-1] = (r[:-2] + 2 * r[1:-1] + r[2:]) / 4; zz[1:-1] = (zz[:-2] + 2 * zz[1:-1] + zz[2:]) / 4
        P.append(np.stack([r * math.cos(a), r * math.sin(a), zz], 1))
    P = np.array(P); loops = Tubes("coax loops", nl, 60, pbr("loop", (.95, .66, .32), .2, 1.), root, 10); loops.update(P, .019)
    # signal pulses: short bright sleeves on the vertical lines and loops
    vert = [np.stack([np.full(60, 1.02 * math.cos(TAU * (i + .5) / 20)), np.full(60, 1.02 * math.sin(TAU * (i + .5) / 20)), np.linspace(2, .88, 60)], 1) for i in range(0, 20, 2)]
    Q = np.array(vert + list(P[::2])); sig = Tubes("signals", len(Q), 60, attr_glow("signal", 1.), root, 8); ph = np.random.default_rng(2).random(11); ph = np.concatenate([np.tile(ph[:5], 2), np.tile(ph[5:], 2)])
    softbox((-5, -6, 4), (4, 5), (1, .95, .86), 900); softbox((6, -4, 1), (1.4, 7), (1, .90, .74), 520); softbox((-6, -1, -2), (1.2, 6), (1, .72, .42), 420)
    softbox((0, 6, 5), (6, 3), (.80, .84, 1), 520); softbox((0, -5, -5), (5, 2), (1, .78, .5), 160)
    camera((0, -15, .9), (0, 0, .03), 9.7)
    def frame(t):
        root.rotation_euler = (0, 0, TAU * t / 2)
        x = ((2 * t + ph) % 1) * 1.3 - .15; g = np.exp(-((u[None] - x[:, None]) / .045) ** 2)
        sig.update(Q, .0155 + .016 * g, g[..., None] * np.array([2.6, 1.9, 3.0]))
    return frame


# ---------------------------------------------------------------- 04 exploded processor
def hardware():
    root = empty("root"); rng = np.random.default_rng(8)
    steel = pbr("heat spreader", (.72, .73, .78), .24, 1., aniso=.5); pcb = pbr("substrate", (.014, .018, .030), .38, coat=.5)
    gold = pbr("gold", (1, .60, .20), .22, 1.); rim = pbr("frame", (.30, .31, .36), .30, 1.); die = pbr("silicon", (.035, .018, .08), .16, .6, coat=1.)
    L = [empty(n, root) for n in ("socket", "substrate", "die", "interconnect", "spreader")]
    # socket: frame, pin field, edge contacts
    box((3.5, 3.5, .15), (0, 0, 0), pcb, L[0], .03)
    for s in (-1, 1): box((3.5, .10, .09), (0, s * 1.70, .10), rim, L[0], .015); box((.10, 3.5, .09), (s * 1.70, 0, .10), rim, L[0], .015)
    def pins(pos, size, mat, parent):
        c = np.array([[x, y, z] for x in (-.5, .5) for y in (-.5, .5) for z in (-.5, .5)]) * size
        q = np.array([[0, 1, 3, 2], [4, 6, 7, 5], [0, 4, 5, 1], [2, 3, 7, 6], [0, 2, 6, 4], [1, 5, 7, 3]])
        pos = np.asarray(pos); return mesh("pins", (pos[:, None] + c).reshape(-1, 3), (q[None] + 8 * np.arange(len(pos))[:, None, None]).reshape(-1, 4), mat, parent, False)
    g = np.linspace(-1.42, 1.42, 23); pins([(x, y, .13) for x in g for y in g if max(abs(x), abs(y)) > .62], (.055, .055, .13), gold, L[0])
    e = np.linspace(-1.55, 1.55, 15)
    for s in (-1, 1):
        pins([(x, s * 1.80, -.02) for x in e], (.10, .16, .05), gold, L[0]); pins([(x, s * 1.875, -.17) for x in e], (.10, .04, .34), gold, L[0])
        pins([(s * 1.80, y, -.02) for y in e], (.16, .10, .05), gold, L[0]); pins([(s * 1.875, y, -.17) for y in e], (.04, .10, .34), gold, L[0])
    # package substrate with routed fan-out traces
    box((2.7, 2.7, .11), (0, 0, 0), pcb, L[1], .025)
    pins([(x, y, -.085) for x in np.linspace(-1.2, 1.2, 19) for y in np.linspace(-1.2, 1.2, 19)], (.05, .05, .07), gold, L[1])
    for k in range(40):
        a = k // 10; x = -1.05 + (k % 10) * .233; p = {0: (x, -1.20), 1: (x, 1.20), 2: (-1.20, x), 3: (1.20, x)}[a]; box((.10, .06, .05) if a < 2 else (.06, .10, .05), (*p, .08), rim if k % 3 else gold, L[1], .006)
    T = []
    for side in range(4):
        for k in range(16):
            o = -.60 + k * .08; f = -1.12 + k * .149; u = [(o, .74), (o, .82 + .012 * abs(k - 7.5)), (f, .98 + .0 * k), (f, 1.13)]
            s = np.linspace(0, 1, 40); px, py = np.interp(s, [0, .2, .75, 1], [q[0] for q in u]), np.interp(s, [0, .2, .75, 1], [q[1] for q in u])
            c, d = [(1, 0), (0, 1), (-1, 0), (0, -1)][side]; T.append(np.stack([px * c - py * d, px * d + py * c, np.full(40, .063)], 1))
    T = np.array(T); tr = Tubes("fanout", len(T), 40, attr_glow("trace", 1., False), L[1], 4); tph = rng.random(len(T))
    # die: floorplan blocks and cells
    box((1.42, 1.42, .07), (0, 0, 0), die, L[2], .01)
    cells, q = [], [(-.68, -.68, 1.36, 1.36, 0)]
    while q:
        x, y, w, h, d = q.pop()
        if d > 7 or (d > 4 and rng.random() < .25): cells.append((x, y, w, h)); continue
        f = rng.uniform(.34, .66)
        q += [(x, y, w * f, h, d + 1), (x + w * f, y, w * (1 - f), h, d + 1)] if w > h else [(x, y, w, h * f, d + 1), (x, y + h * f, w, h * (1 - f), d + 1)]
    cells = np.array(cells); nc = len(cells); gp = .012
    cv = np.array([[[x + gp, y + gp, .040], [x + w - gp, y + gp, .040], [x + w - gp, y + h - gp, .040], [x + gp, y + h - gp, .040]] for x, y, w, h in cells]).reshape(-1, 3)
    blocks = mesh("floorplan", cv, np.arange(nc * 4).reshape(-1, 4), attr_glow("logic", 1., False), L[2], False); base = rng.random(nc); cph = rng.random(nc)
    # interconnect: three translucent metal layers
    glass = pbr("dielectric", (.20, .48, .80), .08, alpha=.16, coat=1.); wires = []
    for k in range(3):
        box((2.15, 2.15, .018), (0, 0, k * .10), glass, L[3], .004); nw = 26
        for i in range(nw):
            o = -1.0 + 2.0 * i / (nw - 1); a, b = sorted(rng.uniform(-1, 1, 2)); b = max(b, min(1, a + .7)); s = np.linspace(a, b, 24)
            wires.append(np.stack([s, np.full(24, o), np.full(24, k * .10 + .014)] if k % 2 else [np.full(24, o), s, np.full(24, k * .10 + .014)], 1))
    wires = np.array(wires); wt = Tubes("metal layers", len(wires), 24, attr_glow("wire", 1., False), L[3], 4); wph = rng.random(len(wires))
    # heat spreader
    box((2.45, 2.45, .13), (0, 0, .03), steel, L[4], .05); box((2.05, 2.05, .10), (0, 0, .12), steel, L[4], .04)
    softbox((-5, -6, 4), (4, 2), (1, .95, .9), 330); softbox((7, -3, 2.5), (1.6, 5), (.72, .74, 1), 360); softbox((-7, 1, 1), (1.2, 6), (1, .78, .5), 240); softbox((-3, 5, 8), (4, 1.0), (.86, .84, 1), 170, (0, 0, 2))
    camera((0, -13, 6.6), (0, 0, .95), 10.2)
    su, sw = np.linspace(0, 1, 40), np.linspace(0, 1, 24)
    def frame(t):
        root.rotation_euler = (0, 0, math.radians(45) + math.radians(24) * math.sin(TAU * t))
        x = .5 - .5 * math.cos(TAU * t); k = 1 - float(smooth01((x - .62) / .38)) * .92   # open, close, reopen
        for o, z0, z1 in zip(L, (0, .17, .275, .335, .60), (-.25, .62, .98, 1.62, 2.42)): o.location.z = z0 + (z1 - z0) * k
        p = ((3 * t + tph) % 1) * 1.4 - .2; g = np.exp(-((su[None] - p[:, None]) / .09) ** 2)[..., None]
        tr.update(T, .0085, np.array([.55, .30, .10]) * .55 + g * np.array([2.2, 1.3, 3.0]))
        p = ((2 * t + wph) % 1) * 1.4 - .2; g = np.exp(-((sw[None] - p[:, None]) / .10) ** 2)[..., None]
        wt.update(wires, .0085, np.array([.10, .30, .62]) * .8 + g * np.array([.9, 1.8, 2.6]))
        a = (.10 + .38 * base + .75 * np.maximum(0, np.sin(TAU * (3 * t + cph))) ** 6)[:, None] * np.where(base[:, None] > .82, [[.55, .5, 1.6]], [[.62, .16, 1.25]])
        set_col(blocks, np.repeat(a, 4, 0))
    return frame


# ---------------------------------------------------------------- 05 lattice surface
def crypto():
    """Genus-5 quartic (the tanglecube) twisted by a gyroid term, wrapped in its integer coordinate lattice.
    Surface, colour and particles are symmetric under (x, y, z) -> (y, z, x), so a third of a turn closes the loop."""
    nod = empty("nod"); root2 = empty("turn", nod); root = empty("root", root2)
    root.rotation_mode = "QUATERNION"; root.rotation_quaternion = Vector((1, 1, 1)).rotation_difference(Vector((0, 0, 1)))
    irid = bpy.data.materials.new("iridescent"); irid.use_nodes = True; n, l = irid.node_tree.nodes, irid.node_tree.links; b = n["Principled BSDF"].inputs
    b["Metallic"].default_value = .75; b["Roughness"].default_value = .22; b["Coat Weight"].default_value = 1.; b["Alpha"].default_value = .88
    c = n.new("ShaderNodeAttribute"); c.attribute_name = "col"; l.new(c.outputs["Color"], b["Base Color"])
    l.new(c.outputs["Color"], b["Emission Color"]); b["Emission Strength"].default_value = .05
    b["Thin Film Thickness"].default_value = 420; b["Thin Film IOR"].default_value = 1.5
    from itertools import product
    # implicit surface by marching tetrahedra on a fixed grid, refined by Newton projection every frame
    G = 46 if EXPORT else 66; ax = np.linspace(-1.62, 1.62, G)
    X, Y, Z = np.meshgrid(ax, ax, ax, indexing="ij")
    def field(x, y, z, a):
        x, y, z = x * 1.66, y * 1.66, z * 1.66
        q = x ** 4 - 5 * x * x + y ** 4 - 5 * y * y + z ** 4 - 5 * z * z + 11.1 + 1.1 * a
        g = np.sin(1.9 * x) * np.cos(1.9 * y) + np.sin(1.9 * y) * np.cos(1.9 * z) + np.sin(1.9 * z) * np.cos(1.9 * x)
        return q + (1.5 - 3.0 * a) * g
    def extract(a):
        f = field(X, Y, Z, a); c8 = np.array(list(product((0, 1), repeat=3))); tets = [(0, 5, 1, 7), (0, 1, 3, 7), (0, 3, 2, 7), (0, 2, 6, 7), (0, 6, 4, 7), (0, 4, 5, 7)]
        idx = np.arange(G ** 3).reshape(G, G, G); base = idx[:-1, :-1, :-1].reshape(-1); off = (c8 * [G * G, G, 1]).sum(1); ff = f.reshape(-1)
        tri = []
        for tt in tets:
            v = base[:, None] + off[list(tt)]; s = ff[v] < 0; cnt = s.sum(1)
            v = v[(cnt > 0) & (cnt < 4)]; s = ff[v] < 0
            o = np.argsort(~s, axis=1, kind="stable"); v = np.take_along_axis(v, o, 1); cnt = s.sum(1)
            for m, es in ((1, [((0, 1), (0, 2), (0, 3))]), (3, [((3, 0), (3, 1), (3, 2))]), (2, [((0, 2), (0, 3), (1, 3)), ((0, 2), (1, 3), (1, 2))])):
                q = v[cnt == m]
                for e in es: tri.append(np.stack([np.sort(q[:, list(x)], 1) for x in e], 1))
        tri = np.concatenate(tri).reshape(-1, 2); key = tri[:, 0].astype(np.int64) * G ** 3 + tri[:, 1]; uq, inv = np.unique(key, return_inverse=True)
        a0, b0 = uq // G ** 3, uq % G ** 3; fa, fb = ff[a0], ff[b0]; w = (fa / (fa - fb))[:, None]
        pos = np.stack([X.reshape(-1), Y.reshape(-1), Z.reshape(-1)], 1); return pos[a0] * (1 - w) + pos[b0] * w, inv.reshape(-1, 3)
    line = attr_glow("lattice", 1.); parts = {}
    rng = np.random.default_rng(1); mp = glow("mote", (1., .8, .5), 6); motes = [sphere(.014, (0, 0, 0), mp, root, 12) for _ in range(27)]; mq = rng.normal(size=(9, 3)); mq /= np.linalg.norm(mq, axis=1)[:, None]; mk = np.tile(rng.integers(1, 3, 9), 3); mq = np.concatenate([mq, np.roll(mq, 1, 1), np.roll(mq, 2, 1)]); mw = rng.normal(size=(9, 3)); mw = np.concatenate([mw, np.roll(mw, 1, 1), np.roll(mw, 2, 1)])
    studio(.30); softbox((-4, -4, -3), (3, 3), (1, .55, .2), 150); softbox((4, -4, 2), (3, 3), (.5, .3, 1), 230)
    camera((0, -9, 1.0), (0, 0, 0), 8.9)
    def frame(t):
        a = .5 - .5 * math.cos(TAU * t); V, F = extract(a)
        for o in parts.values(): bpy.data.meshes.remove(o.data)
        # orient faces outward along the field gradient
        e = 1e-3; gr = lambda p: np.stack([field(p[:, 0] + e * (k == 0), p[:, 1] + e * (k == 1), p[:, 2] + e * (k == 2), a) for k in range(3)], 1) - field(p[:, 0], p[:, 1], p[:, 2], a)[:, None]
        cn = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]]); bad = (cn * gr(V[F].mean(1))).sum(1) < 0; F[bad] = F[bad][:, ::-1]
        parts["s"] = mesh("surface", V, F, irid, root)
        g = gr(V); g /= np.linalg.norm(g, axis=1)[:, None] + 1e-12
        cyc = lambda f: f(V[:, 0], V[:, 1]) + f(V[:, 1], V[:, 2]) + f(V[:, 2], V[:, 0])
        s = .5 + .5 * np.sin(1.15 * V.sum(1) + 1.1 * cyc(lambda p, q: np.sin(1.9 * p + .8 * q)) + .4)[:, None]; q = .5 + .5 * np.sin(1.5 * cyc(lambda p, q: np.sin(1.5 * p - 1.2 * q)) + .8 * g.sum(1))[:, None]
        col = (s * np.array([1.0, .40, .09]) + (1 - s) * np.array([.34, .08, .95])) * (1 - .55 * q) + .55 * q * np.array([.07, .26, .95]); set_col(parts["s"], col)
        # coordinate lattice: intersections with three families of planes, as thin tubes
        seg, cs = [], []
        for d in range(3):
            h = V[:, d] / .105; fh = h[F]; lo, hi = np.ceil(fh.min(1)), np.floor(fh.max(1)); ok = lo <= hi; tf, lv = F[ok], lo[ok]; hh = h[tf] - lv[:, None]
            pts, cnt = np.zeros((len(tf), 2, 3)), np.zeros(len(tf), int)
            for i, j in ((0, 1), (1, 2), (2, 0)):
                x = (hh[:, i] * hh[:, j] < 0) & (cnt < 2); w = (hh[x, i] / (hh[x, i] - hh[x, j]))[:, None]
                pts[np.where(x)[0], cnt[x]] = V[tf[x, i]] * (1 - w) + V[tf[x, j]] * w; cnt[x] += 1
            seg.append(pts[cnt == 2]); cs.append(col[tf[cnt == 2, 0]])
        seg, cs = np.concatenate(seg), np.concatenate(cs); nn = gr(seg[:, 0]); nn /= np.linalg.norm(nn, axis=1)[:, None] + 1e-12; seg = seg + nn[:, None] * .006
        d = seg[:, 1] - seg[:, 0]; side = np.cross(d, nn); side /= np.linalg.norm(side, axis=1)[:, None] + 1e-12; side *= .0052
        rib = np.stack([seg[:, 0] - side, seg[:, 0] + side, seg[:, 1] + side, seg[:, 1] - side], 1).reshape(-1, 3)
        parts["l"] = mesh("lattice", rib, np.arange(len(rib)).reshape(-1, 4), line, root, False)
        sweep = np.exp(-((((seg[:, 0].sum(1) / 3 ** .5) - (3.6 * t - 1.8)) / .22) ** 2))[:, None]; lc = (cs * .75 + .12) * (1 + 2.2 * sweep); set_col(parts["l"], np.repeat(lc, 4, 0))
        root2.rotation_euler = (0, 0, TAU * t / 3); nod.rotation_euler = (math.radians(20 + 12 * math.sin(TAU * t)), math.radians(8 * math.cos(TAU * t)), 0)
        for k, m in enumerate(motes):
            p = TAU * (mk[k] * t + (k % 9) / 9); u = mq[k]; v = np.cross(u, mw[k]); v /= np.linalg.norm(v); m.location = (1.95 + .10 * math.sin(p * 2)) * (u * math.cos(p) + v * math.sin(p))
    return frame


# ---------------------------------------------------------------- 06 finite-state machine
def verify():
    """Six states, labelled transitions, three accepting runs explored in turn. A state lights when its
    invariant has been checked; the whole graph settles to 'proved' before the loop restarts."""
    P = np.array([(.05, .1, 1.32), (-2.02, -.25, .36), (1.95, .15, .28), (-.10, -.75, -.14), (-1.28, .35, -1.16), (1.14, -.20, -1.14)]); RAD = [.44, .44, .46, .45, .37, .37]
    ED = [(1, 0, .42), (0, 2, .42), (0, 3, .12), (1, 3, .0), (3, 2, .25), (4, 1, .25), (4, 5, .0), (3, 5, -.18), (5, 2, -.28), (3, 4, .18)]
    runs = [[(1, 0), (0, 2)], [(1, 3), (3, 5), (5, 2)], [(1, 0), (0, 3), (3, 4), (4, 5), (5, 2)]]
    root = empty("root"); wire = attr_glow("edge", 1., False)
    L = 60; C = []
    for a, b, k in ED:
        p, q = P[a], P[b]; d = q - p; nrm = np.cross(d / np.linalg.norm(d), (0, -1, 0)); u = np.linspace(0, 1, 400)[:, None]; c = p + d * u + nrm * k * 4 * u * (1 - u) + np.array([0, -.25 * abs(k), 0]) * 4 * u * (1 - u)
        ok = (np.linalg.norm(c - p, axis=1) > RAD[a] * 1.03) & (np.linalg.norm(c - q, axis=1) > RAD[b] * 1.06 + .10); c = c[ok]; C.append(c[np.linspace(0, len(c) - 1, L).astype(int)])
    C = np.array(C); ed = Tubes("transitions", len(C), L, wire, root, 8)
    heads = []; hv = np.array([(0, 0, .19)] + [(.068 * math.cos(TAU * i / 20), .068 * math.sin(TAU * i / 20), 0) for i in range(20)] + [(0, 0, .035)]); hf = [(0, 1 + i, 1 + (i + 1) % 20) for i in range(20)] + [(21, 1 + (i + 1) % 20, 1 + i) for i in range(20)]
    for c in C:
        o = mesh("arrow", hv, hf, wire, root, False); o.location = c[-1]; o.rotation_euler = Vector(c[-1] - c[-4]).to_track_quat("Z", "Y").to_euler(); heads.append(o)
    cores, rings = [], []
    for k, (p, r) in enumerate(zip(P, RAD)):
        m = bpy.data.materials.new(f"state{k}"); m.use_nodes = True; n, l = m.node_tree.nodes, m.node_tree.links; n.clear(); N_ = lambda t: n.new("ShaderNode" + t)
        # glass shell: refraction, clear highlights and a blue rim that carries the state colour
        out, gl, em, add, lw, pw, ml = N_("OutputMaterial"), N_("BsdfPrincipled"), N_("Emission"), N_("AddShader"), N_("LayerWeight"), N_("Math"), N_("Math")
        gi = gl.inputs; gi["Base Color"].default_value = (.50, .62, 1, 1); gi["Roughness"].default_value = .02; gi["Transmission Weight"].default_value = 1; gi["IOR"].default_value = 1.38; gi["Coat Weight"].default_value = 1
        lw.inputs[0].default_value = .5; pw.operation = "POWER"; pw.inputs[1].default_value = 2.6; ml.operation = "MULTIPLY_ADD"; ml.inputs[1].default_value = 1.; ml.inputs[2].default_value = .045
        l.new(lw.outputs["Facing"], pw.inputs[0]); l.new(pw.outputs[0], ml.inputs[0]); l.new(ml.outputs[0], em.inputs[1]); l.new(gl.outputs[0], add.inputs[0]); l.new(em.outputs[0], add.inputs[1]); l.new(add.outputs[0], out.inputs[0])
        sphere(r, p, m, root, 96); cores.append((em, ml))
    for p, r in zip(P[[2]], [.46]):                                   # accepting state: double ring
        bpy.ops.mesh.primitive_torus_add(major_radius=r * 1.17, minor_radius=.013, major_segments=96, location=p, rotation=(math.pi / 2, 0, 0)); o = act(); o.data.materials.append(glow("accept", (.25, 1., .45), 1.2)); o.parent = root
    pulse = [sphere(.070, (0, 0, 0), glow("pulse", (1, .72, .28), 10), root, 20)]
    studio(.55); softbox((0, -4, 7), (4, 1), (1, 1, 1), 240); softbox((-3, -7, -1), (.7, 3), (.7, .85, 1), 130)
    camera((0, -12, .8), (0, 0, .10), 7.4); key = {(a, b): i for i, (a, b, _) in enumerate(ED)}
    slots = [(.03, .22), (.27, .52), (.57, .88)]; ev = []
    for run, (s, e) in zip(runs, slots):
        w = (e - s) / len(run); ev += [(key[x], x[0], x[1], s + i * w, s + (i + 1) * w, i == 0) for i, x in enumerate(run)]
    def frame(t):
        fade = 1 - float(smooth01((t - .94) / .06)); q = np.zeros((len(ED), L)); done = np.zeros(len(ED)); lit = np.zeros(6); hot = np.zeros(6); pulse[0].scale = (0, 0, 0); u = np.linspace(0, 1, L)
        for i, a, b, s, e, first in ev:
            x = (t - s) / (e - s)
            if first and x > -.15: hot[a] = max(hot[a], math.exp(-((x) / .35) ** 2))
            if 0 <= x < 1:
                pulse[0].location = C[i][min(L - 1, int(x * L))]; pulse[0].scale = (1, 1, 1); q[i] = np.maximum(q[i], np.exp(-np.clip(x - u, 0, 9) * 7) * (u <= x))
            if x >= 1: done[i] = 1; lit[b] = 1; lit[a] = 1; hot[b] = max(hot[b], math.exp(-(x - 1) * 2.2))
            elif x > 0: lit[a] = 1
        done, lit = done * fade, lit * fade; edge = np.array([.62, .66, .78])[None, None] * .85 + q[..., None] * np.array([2.4, 1.5, .5]) + (done[:, None, None] * np.array([.45, .28, .02]))
        ed.update(C, .0165 + .008 * q, np.broadcast_to(edge, (len(ED), L, 3)))
        for i, h in enumerate(heads): set_col(h, np.tile(np.array([1.1, .80, .52]) * (1 + done[i] * .7 + q[i, -1] * 1.5), (22, 1)))
        for k, (em, ml) in enumerate(cores):
            c = np.array([.12, .24, 1.]) * (1 - .6 * lit[k]) + np.array([.14, .62, 1.]) * .6 * lit[k] + hot[k] * np.array([1.1, .55, .08])
            em.inputs[0].default_value = (*c, 1); ml.inputs[1].default_value = .95 + .5 * lit[k] + .8 * hot[k]; ml.inputs[2].default_value = .04 + .07 * lit[k] + .13 * hot[k]
        root.rotation_euler = (math.radians(5 * math.sin(TAU * t + 1.)), 0, math.radians(17 * math.sin(TAU * t)))
    return frame


# ---------------------------------------------------------------- render
frame = globals()[NAME]()
if EXPORT:
    import json
    import struct
    frame(.25 if NAME == "hardware" else 0.)
    if NAME == "hardware": S.objects["root"].rotation_euler = (0, 0, math.radians(45))
    bpy.context.view_layer.update(); dg = bpy.context.evaluated_depsgraph_get(); groups = {}
    for o in S.objects:
        if o.type != "MESH" or o.name.startswith("lattice"): continue
        par = o.parent.name if o.parent else ""; layer = par if par in ("socket", "substrate", "die", "interconnect", "spreader") else ""
        ev = o.evaluated_get(dg); me = ev.to_mesh(); me.calc_loop_triangles(); nv, nt = len(me.vertices), len(me.loop_triangles)
        v = np.empty(nv * 3, np.float32); me.vertices.foreach_get("co", v); M = np.array((S.objects[layer].matrix_world.inverted() @ o.matrix_world) if layer else o.matrix_world); v = v.reshape(-1, 3) @ M[:3, :3].T + M[:3, 3]
        t = np.empty(nt * 3, np.int32); me.loop_triangles.foreach_get("vertices", t)
        col = np.zeros((nv, 3), np.float32); c = me.color_attributes.get("col")
        if c: q = np.empty(nv * 4, np.float32); c.data.foreach_get("color", q); col = q.reshape(-1, 4)[:, :3]
        mat = o.data.materials[0].name; key = (o.name if "tube" in o.keys() or mat.startswith("state") else mat, layer); g = groups.setdefault(key, dict(v=[], t=[], c=[], n=0, mat=mat, tube=list(o["tube"]) if "tube" in o.keys() else None, center=list(o.matrix_world.translation) if mat.startswith("state") else None, z=S.objects[layer].location.z if layer else 0.))
        g["v"].append(v); g["t"].append(t + g["n"]); g["c"].append(col); g["n"] += nv; ev.to_mesh_clear()
    blob, meta = b"", []
    for (name, layer), g in groups.items():
        v, t, c = np.concatenate(g["v"]), np.concatenate(g["t"]), np.concatenate(g["c"]); lo, hi = v.min(0), v.max(0); sp = np.maximum(hi - lo, 1e-6)
        q = np.round((v - lo) / sp * 65535).astype("<u2").tobytes(); q += b"\0" * (-len(q) % 4); ix = t.astype("<u4").tobytes(); hc = bool(c.any()); cc = np.clip(c * 85, 0, 255).astype("u1").tobytes() if hc else b""; cc += b"\0" * (-len(cc) % 4)
        meta.append(dict(name=name, material=g["mat"], layer=layer, z=g["z"], tube=g["tube"], center=g["center"], min=lo.tolist(), size=sp.tolist(), vertices=len(v), indices=len(t), position=len(blob), index=len(blob) + len(q), color=len(blob) + len(q) + len(ix) if hc else None)); blob += q + ix + cc
    h = json.dumps(meta, separators=(",", ":")).encode(); h += b" " * (-len(h) % 4); Path(EXPORT).parent.mkdir(parents=True, exist_ok=True); Path(EXPORT).write_bytes(struct.pack("<I", len(h)) + h + blob)
    print("EXPORT", NAME, len(meta), sum(m["vertices"] for m in meta), round(Path(EXPORT).stat().st_size / 1e6, 2), "MB", flush=True); sys.exit()
w = bpy.data.worlds.new("black"); S.world = w; w.use_nodes = True
bg, lp = w.node_tree.nodes["Background"], w.node_tree.nodes.new("ShaderNodeLightPath")
sub = w.node_tree.nodes.new("ShaderNodeMath"); sub.operation = "SUBTRACT"; sub.inputs[0].default_value = 1.; mul = w.node_tree.nodes.new("ShaderNodeMath"); mul.operation = "MULTIPLY"; mul.inputs[1].default_value = .035
w.node_tree.links.new(lp.outputs["Is Camera Ray"], sub.inputs[1]); w.node_tree.links.new(sub.outputs[0], mul.inputs[0]); w.node_tree.links.new(mul.outputs[0], bg.inputs[1]); bg.inputs[0].default_value = (.5, .55, 1, 1)
R = S.render; R.engine = "CYCLES"; C_ = S.cycles; C_.samples = SAMPLES; C_.use_denoising = True; C_.adaptive_threshold = .02; C_.max_bounces = 10; C_.transparent_max_bounces = 24; C_.caustics_reflective = C_.caustics_refractive = False
C_.sample_clamp_indirect = 4; R.resolution_x, R.resolution_y, R.resolution_percentage = W, H, SCALE; R.use_persistent_data = True
R.image_settings.file_format = "PNG"; R.image_settings.color_mode = "RGB"; R.image_settings.color_depth = "16"; S.view_settings.view_transform = "Standard"
if "--eevee" in argv:                                   # GPU path for the purely emissive scene
    R.engine = "BLENDER_EEVEE"; S.eevee.taa_render_samples = 48; S.eevee.use_raytracing = False
    for m in bpy.data.materials:
        if m.name in ("grid", "trail", "sheet"): m.surface_render_method = "BLENDED"; m.use_transparency_overlap = True
OUT.mkdir(parents=True, exist_ok=True)
for f in range(START, END, STEP):
    p = OUT / f"{f:04d}.png"
    if p.exists(): continue
    t0 = time.time(); frame((f % N) / N); R.filepath = str(p.resolve()); t1 = time.time(); bpy.ops.render.render(write_still=True); print("FRAME", NAME, f, round(t1 - t0, 1), round(time.time() - t1, 1), flush=True)
