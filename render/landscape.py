"""Blender scene: astronaut on a lunar knoll, lit by the accretion disk.

blender -b --factory-startup -P render/landscape.py -- TERRAIN.npy BH.png OUTDIR START END STEP [--samples N]
Renders RGBA frames with a transparent sky; banner.py composites them over the black hole.
"""
import math
import sys
import time
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector

argv = sys.argv[sys.argv.index("--") + 1:]
TERRAIN, BH, OUT = argv[0], argv[1], Path(argv[2])
START, END, STEP = map(int, argv[3:6])
SAMPLES = int(argv[argv.index("--samples") + 1]) if "--samples" in argv else 40
CROP = "--crop" in argv
W, H, FPS, LOOP = 1280, 460, 15, 20.0
FOCAL, HORIZON, CAM_Z = 1490.0, 330.0, 0.42
AX, AY = -2.17, 24.6
TAU = 2 * math.pi

bpy.ops.wm.read_factory_settings(use_empty=True)
S = bpy.context.scene


def material(name, color, rough, metal=0.0, coat=0.0, bump=0.0, scale=40.0):
    m = bpy.data.materials.new(name); m.use_nodes = True
    n, l = m.node_tree.nodes, m.node_tree.links
    b = n["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*color, 1); b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal; b.inputs["Coat Weight"].default_value = coat
    b.inputs["Coat Roughness"].default_value = .06
    if bump:
        t = n.new("ShaderNodeTexNoise"); t.inputs["Scale"].default_value = scale; t.inputs["Detail"].default_value = 6
        g = n.new("ShaderNodeTexCoord"); l.new(g.outputs["Object"], t.inputs["Vector"])
        u = n.new("ShaderNodeBump"); u.inputs["Strength"].default_value = bump; u.inputs["Distance"].default_value = .02
        l.new(t.outputs["Fac"], u.inputs["Height"]); l.new(u.outputs["Normal"], b.inputs["Normal"])
    return m


# ---- terrain
v = np.load(TERRAIN); nv, nu = v.shape[:2]
idx = np.arange(nv * nu, dtype=np.int32).reshape(nv, nu)
quads = np.stack([idx[:-1, :-1], idx[:-1, 1:], idx[1:, 1:], idx[1:, :-1]], -1).reshape(-1, 4)
me = bpy.data.meshes.new("terrain")
me.vertices.add(nv * nu); me.vertices.foreach_set("co", v.reshape(-1))
me.loops.add(quads.size); me.loops.foreach_set("vertex_index", quads.reshape(-1))
me.polygons.add(len(quads)); me.polygons.foreach_set("loop_start", np.arange(0, quads.size, 4, dtype=np.int32))
me.update(); me.polygons.foreach_set("use_smooth", np.ones(len(quads), bool))
terrain = bpy.data.objects.new("terrain", me); S.collection.objects.link(terrain)
reg = material("regolith", (.23, .23, .26), .95, bump=.45, scale=7)
me.materials.append(reg)

# ---- astronaut, modelled at the origin facing +y and then turned toward the black hole
suit = material("suit", (.74, .74, .78), .62, bump=.22, scale=34)
shell = material("shell", (.82, .82, .86), .20, coat=1.0)
dark = material("rubber", (.035, .035, .045), .5)
metal = material("metal", (.55, .55, .6), .28, 1.0)
visor = material("visor", (.05, .045, .08), .04, 1.0, 1.0)
root = bpy.data.objects.new("astronaut", None); S.collection.objects.link(root)
upper = bpy.data.objects.new("upper", None); S.collection.objects.link(upper); upper.parent = root
head = bpy.data.objects.new("head", None); S.collection.objects.link(head); head.parent = upper


def act(): return bpy.context.active_object


def ball(c, r, scale=(1, 1, 1), rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=40, ring_count=24, radius=r, location=c, rotation=rot)
    act().scale = scale; return act()


def limb(a, b, ra, rb, folds=0, amp=.010, squash=1.0):
    """Tapered fabric tube between two joints with circumferential folds."""
    a, b = Vector(a), Vector(b); d = b - a; L = d.length; n, m = 56, 36
    vs, fs = [], []
    for i in range(n + 1):
        t = i / n
        r = ra + (rb - ra) * t
        if folds: r += amp * math.cos(TAU * folds * t) * math.sin(math.pi * t) ** .5
        for j in range(m):
            q = TAU * j / m
            k = r * (1 + .025 * math.sin(3 * q + 9 * t) + .018 * math.sin(5 * q - 14 * t))
            vs.append((k * math.cos(q), k * math.sin(q) * squash, L * t))
    for i in range(n):
        for j in range(m):
            fs.append((i * m + j, i * m + (j + 1) % m, (i + 1) * m + (j + 1) % m, (i + 1) * m + j))
    fs += [tuple(range(m))[::-1], tuple(n * m + j for j in range(m))]
    x = bpy.data.meshes.new("limb"); x.from_pydata(vs, [], fs); o = bpy.data.objects.new("limb", x)
    S.collection.objects.link(o); o.location = a; o.rotation_euler = d.to_track_quat("Z", "Y").to_euler(); return o


def merge(objs, name, mat, voxel, smooth=4, parent=root):
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs: o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    if len(objs) > 1: bpy.ops.object.join()
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    o = act(); o.name = name
    if voxel:
        r = o.modifiers.new("r", "REMESH"); r.mode = "VOXEL"; r.voxel_size = voxel
        s = o.modifiers.new("s", "SMOOTH"); s.iterations = smooth; s.factor = .5
        bpy.ops.object.modifier_apply(modifier="r"); bpy.ops.object.modifier_apply(modifier="s")
    bpy.ops.object.shade_smooth(); o.data.materials.clear(); o.data.materials.append(mat); o.parent = parent
    return o


def box(c, size, mat, bevel=.02, parent=upper, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_cube_add(size=1, location=c, rotation=rot); o = act(); o.scale = size
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    b = o.modifiers.new("b", "BEVEL"); b.width = bevel; b.segments = 4
    bpy.ops.object.shade_smooth(); o.data.materials.append(mat); o.parent = parent; return o


def ring(c, R, r, mat, parent, scale=(1, 1, 1), rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_torus_add(major_radius=R, minor_radius=r, major_segments=64, minor_segments=14, location=c, rotation=rot)
    o = act(); o.scale = scale; bpy.ops.object.shade_smooth(); o.data.materials.append(mat); o.parent = parent; return o


# legs: slightly apart, relaxed stance
legs = []
for s in (-1, 1):
    hip, knee, ank = (s * .112, 0, .90), (s * .160, .035 if s > 0 else .015, .50), (s * .190, 0, .12)
    legs += [limb(hip, knee, .130, .100, 3, .008), limb(knee, ank, .103, .088, 4, .008), ball(knee, .103)]
legs += [ball((0, 0, .93), .20, (1.06, .82, .80)), limb((0, 0, .90), (0, 0, 1.04), .195, .19, 1, .006, .80)]
legs = merge(legs, "legs", suit, .0085, 3)
for s in (-1, 1):
    boot = [limb((s * .190, 0, .03), (s * .190, 0, .20), .090, .093, 2, .006), ball((s * .198, .075, .055), .085, (.98, 1.65, .66)), ball((s * .190, -.03, .05), .088, (1, 1.05, .6))]
    merge(boot, "boot", dark if False else suit, .0085, 3)
    box((s * .196, .035, .012), (.175, .335, .034), dark, .015, root)
    ring((s * .188, 0, .205), .092, .010, dark, root)
    ring((s * .160, .02, .50), .104, .006, dark, root, rot=(.05, 0, 0))

# torso and arms
up = [limb((0, 0, .98), (0, -.01, 1.44), .188, .215, 2, .006, .78), ball((0, -.005, 1.40), .215, (1.08, .80, .70)), ball((0, 0, 1.02), .19, (1.03, .80, .7))]
for s in (-1, 1):
    sh, el, wr = (s * .235, 0, 1.415), (s * .335, .01, 1.14), (s * .345, .085, .90)
    up += [ball(sh, .118), limb(sh, el, .108, .088, 4, .009), ball(el, .090), limb(el, wr, .090, .074, 4, .008)]
torso = merge(up, "torso", suit, .0085, 3, upper)
for s in (-1, 1):
    wr = (s * .345, .085, .90)
    ring(wr, .070, .012, metal, upper, rot=(-.33, 0, 0))
    ring((s * .335, .012, 1.14), .092, .005, dark, upper, rot=(-.2, s * .2, 0))
    g = [ball((s * .345, .105, .835), .056, (.72, 1.0, 1.15)), ball((s * .340, .135, .775), .040, (.75, 1.05, 1.25)), ball((s * .315, .145, .825), .024, (1, 1, 1.9))]
    merge(g, "glove", dark, .006, 3, upper)
ring((0, 0, 1.00), .186, .016, dark, upper, (1, .80, 1))
# life-support pack
box((0, -.255, 1.245), (.400, .190, .560), shell, .045)
box((0, -.352, 1.245), (.330, .016, .480), suit, .008)
box((0, -.364, 1.385), (.180, .012, .070), dark, .006)
box((-.02, -.364, 1.130), (.085, .012, .075), dark, .006)
box((.115, -.364, 1.130), (.028, .012, .100), metal, .005)
box((0, -.235, 1.555), (.300, .130, .070), shell, .025)
for s in (-1, 1):
    box((s * .205, -.255, 1.20), (.020, .120, .34), dark, .008)
    h = limb((s * .11, -.23, 1.02), (s * .19, .02, 1.00), .014, .014); merge([h], "hose", dark, 0, 0, upper)
bpy.ops.mesh.primitive_cylinder_add(radius=.004, depth=.20, location=(-.15, -.27, 1.62)); act().data.materials.append(metal); act().parent = upper
# helmet
head.location = (0, .01, 1.50)
ring((0, 0, .0), .150, .022, metal, head)
hm = ball((0, 0, .155), .182, (1, 1.06, 1.04)); bpy.ops.object.shade_smooth(); hm.data.materials.append(shell); hm.parent = head
vs = ball((0, .040, .150), .172, (.98, 1.02, .90)); bpy.ops.object.shade_smooth(); vs.data.materials.append(visor); vs.parent = head
vs.location.y = .052
ring((0, .068, .152), .164, .013, shell, head, (1, .94, 1), (math.pi / 2, 0, 0))
for s in (-1, 1):
    bpy.ops.mesh.primitive_cylinder_add(radius=.036, depth=.030, location=(s * .183, .01, .15), rotation=(0, math.pi / 2, 0))
    act().data.materials.append(metal); act().parent = head
ASTRO_YAW = math.radians(-34)                          # turned right, toward the black hole
root.location = (AX, AY, -.012)
root.scale = (1.045,) * 3

# ---- light: two lavender sources on the disk's side and a faint sky fill
def area(name, az, el, dist, size, color, power):
    d = bpy.data.lights.new(name, "AREA"); d.shape = "RECTANGLE"; d.size, d.size_y = size; d.color = color; d.energy = power
    o = bpy.data.objects.new(name, d); S.collection.objects.link(o)
    p = Vector((math.sin(az) * math.cos(el), math.cos(az) * math.cos(el), math.sin(el))) * dist + Vector((0, 20, 0))
    o.location = p; o.rotation_euler = (Vector((0, 20, 0)) - p).to_track_quat("-Z", "Y").to_euler(); return d


def sun(name, az, el, ang, color, power):
    d = bpy.data.lights.new(name, "SUN"); d.angle = math.radians(ang); d.color = color; d.energy = power
    o = bpy.data.objects.new(name, d); S.collection.objects.link(o)
    az, el = math.radians(az), math.radians(el)
    o.rotation_euler = Vector((-math.sin(az) * math.cos(el), -math.cos(az) * math.cos(el), -math.sin(el))).to_track_quat("-Z", "Y").to_euler()
    return d


key = sun("disk key", 64, 10.5, 3.0, (.76, .73, 1.0), 6.0)
rim = sun("disk rim", 16, 9, 9, (.66, .50, 1.0), 2.2)
side = sun("lensed arc", 104, 24, 22, (.60, .64, 1.0), .16)
w = bpy.data.worlds.new("space"); S.world = w; w.use_nodes = True
w.node_tree.nodes["Background"].inputs[0].default_value = (.10, .11, .26, 1); w.node_tree.nodes["Background"].inputs[1].default_value = .045

# the rendered black hole, visible only in reflections (helmet, visor, metal)
bpy.ops.mesh.primitive_plane_add(size=1); card = act(); card.name = "reflected black hole"
D = 120.0; card.scale = (W / FOCAL * D, H / FOCAL * D, 1)
card.location = (0, D, CAM_Z + (HORIZON - H / 2) / FOCAL * D); card.rotation_euler = (math.pi / 2, 0, 0)
m = bpy.data.materials.new("bh"); m.use_nodes = True; n, l = m.node_tree.nodes, m.node_tree.links; n.clear()
tx = n.new("ShaderNodeTexImage"); tx.image = bpy.data.images.load(str(Path(BH).resolve())); em = n.new("ShaderNodeEmission"); o = n.new("ShaderNodeOutputMaterial")
l.new(tx.outputs[0], em.inputs[0]); l.new(em.outputs[0], o.inputs[0]); card.data.materials.append(m)
for a in ("visible_camera", "visible_diffuse", "visible_shadow", "visible_transmission", "visible_volume_scatter"): setattr(card, a, False)

# ---- camera
cam = bpy.data.cameras.new("cam"); camo = bpy.data.objects.new("cam", cam); S.collection.objects.link(camo); S.camera = camo
cam.sensor_width = 36; cam.lens = FOCAL / W * 36; cam.clip_end = 5000
cam.shift_y = (HORIZON - H / 2) / W
camo.rotation_euler = (math.pi / 2, 0, 0)

R = S.render
R.engine = "CYCLES"; S.cycles.samples = SAMPLES; S.cycles.use_denoising = True; S.cycles.max_bounces = 4
S.cycles.adaptive_threshold = .03; R.use_persistent_data = True
R.resolution_x, R.resolution_y = W, H; R.film_transparent = True
R.image_settings.file_format = "PNG"; R.image_settings.color_mode = "RGBA"; R.image_settings.color_depth = "16"
S.view_settings.view_transform = "Standard"
if CROP:
    R.use_border = R.use_crop_to_border = True
    R.border_min_x, R.border_max_x, R.border_min_y, R.border_max_y = .33, .47, .15, .55
    R.resolution_percentage = 400


def pose(t):
    a = TAU * t / LOOP
    breath = .5 - .5 * math.cos(a * 5)
    sway = math.sin(a) + .35 * math.sin(2 * a + .8)
    root.rotation_euler = (0, math.radians(.35) * sway, ASTRO_YAW + math.radians(.5) * math.sin(a + 1))
    upper.location = (.004 * sway, 0, .0045 * breath)
    upper.rotation_euler = (math.radians(.5) * breath - math.radians(.5), math.radians(-.55) * sway, math.radians(.9) * math.sin(a + .4))
    torso.scale = (1 + .006 * breath, 1 + .016 * breath, 1)
    head.rotation_euler = (math.radians(-3.0 + 1.6 * math.sin(a + 2.2)), math.radians(.9 * sway), math.radians(4.2 * math.sin(a - .6) + 1.5 * math.sin(2 * a)))
    flick = 1 + .055 * math.sin(3 * a) + .035 * math.sin(7 * a + 1.3) + .02 * math.sin(11 * a + .5)
    key.energy = 6.0 * flick; rim.energy = 2.2 * (1 + .09 * math.sin(4 * a + .7)); em.inputs[1].default_value = 5.0 * flick
    camo.location = (.055 * math.sin(a), 0, CAM_Z + .010 * math.sin(a + 1.2))


if "--eevee" in argv:                                   # GPU path: ray-traced shadows, screen-space reflections
    R.engine = "BLENDER_EEVEE"; E = S.eevee
    for k, val in dict(taa_render_samples=SAMPLES, use_raytracing=True, use_shadows=True, shadow_ray_count=2, shadow_step_count=8, use_shadow_jitter_viewport=True,
                       fast_gi_distance=3.0, shadow_resolution_scale=1.0).items():
        if hasattr(E, k): setattr(E, k, val)
    for o in S.objects:
        if o.type == "LIGHT":
            for k, val in dict(use_shadow_jitter=True, shadow_maximum_resolution=.001, shadow_filter_radius=1.0).items():
                if hasattr(o.data, k): setattr(o.data, k, val)
    card.visible_camera = True; card.hide_render = True   # EEVEE has no ray visibility: keep it out of the frame

OUT.mkdir(parents=True, exist_ok=True)
for f in range(START, END, STEP):
    p = OUT / f"{f:04d}.png"
    if p.exists(): continue
    pose(f / FPS); R.filepath = str(p.resolve()); t0 = time.time(); bpy.ops.render.render(write_still=True); print("FRAME", f, round(time.time() - t0, 1), flush=True)
