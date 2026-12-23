"""Builds the 3D street, bakes day and night light, and exports it for js/street.js.
Run: blender --background --python blender/street.py -- street   (or: -- shops)
Coordinates in this file are x right, y up, z towards the viewer, like three.js.
"""
import bpy, bmesh, math, os, random, sys
from mathutils import Vector, Matrix

MODE = sys.argv[sys.argv.index('--') + 1] if '--' in sys.argv else 'street'
DRAFT = 'draft' in sys.argv
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, 'models')
os.makedirs(OUT, exist_ok=True)
random.seed(4)
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene

def B(x, y, z): return Vector((x, -z, y))

# ---------- materials
def lin(h):
    c = [((h >> s) & 255) / 255 for s in (16, 8, 0)]
    return [v / 12.92 if v <= .04045 else ((v + .055) / 1.055) ** 2.4 for v in c] + [1]
mats = {}
def mat(color, kind='plain'):
    key = (color, kind)
    if key in mats: return mats[key]
    m = bpy.data.materials.new(f'{kind}_{color:06x}')
    m.use_nodes = True
    n, l = m.node_tree.nodes, m.node_tree.links
    n.clear()
    out = n.new('ShaderNodeOutputMaterial'); d = n.new('ShaderNodeBsdfDiffuse')
    d.inputs[0].default_value = lin(color)
    if kind.startswith('glow'):
        e = n.new('ShaderNodeEmission'); e.name = 'GLOW'; e.inputs[0].default_value = lin(0xffc766); e.inputs[1].default_value = 0
        a = n.new('ShaderNodeAddShader'); l.new(d.outputs[0], a.inputs[0]); l.new(e.outputs[0], a.inputs[1]); l.new(a.outputs[0], out.inputs[0])
        m['glow'] = {'glow': 1.0, 'glowlamp': 1.6}[kind]
    else:
        l.new(d.outputs[0], out.inputs[0])
    if kind in ('brick', 'tile', 'cobble', 'water', 'leaf', 'stone'):
        geo = n.new('ShaderNodeNewGeometry'); sep = n.new('ShaderNodeSeparateXYZ'); l.new(geo.outputs['Position'], sep.inputs[0])
        add = n.new('ShaderNodeMath'); l.new(sep.outputs[0], add.inputs[0]); l.new(sep.outputs[1], add.inputs[1])
        com = n.new('ShaderNodeCombineXYZ'); l.new(add.outputs[0], com.inputs[0]); l.new(sep.outputs[2], com.inputs[1])
        def shade(f): return [min(1, v * f) for v in lin(color)[:3]] + [1]
        if kind in ('brick', 'tile', 'stone'):
            t = n.new('ShaderNodeTexBrick'); l.new(com.outputs[0], t.inputs['Vector'])
            t.inputs['Color1'].default_value = shade(1.12); t.inputs['Color2'].default_value = shade(.8); t.inputs['Mortar'].default_value = shade({'brick': 1.5, 'tile': .5, 'stone': .7}[kind])
            t.inputs['Scale'].default_value = 1; t.inputs['Bias'].default_value = 0
            w, h, s = {'brick': (.25, .088, .009), 'tile': (.2, .15, .014), 'stone': (.6, .3, .01)}[kind]
            t.inputs['Brick Width'].default_value = w; t.inputs['Row Height'].default_value = h; t.inputs['Mortar Size'].default_value = s
            l.new(t.outputs[0], d.inputs[0])
        else:
            r = n.new('ShaderNodeValToRGB')
            if kind == 'cobble':
                t = n.new('ShaderNodeTexVoronoi'); t.feature = 'DISTANCE_TO_EDGE'; t.inputs['Scale'].default_value = 4.2; l.new(geo.outputs['Position'], t.inputs['Vector']); src = t.outputs['Distance']
                r.color_ramp.elements[0].color = shade(.68); r.color_ramp.elements[1].color = shade(1.05); r.color_ramp.elements[1].position = .09
            else:
                t = n.new('ShaderNodeTexNoise'); t.inputs['Scale'].default_value = 1.4 if kind == 'water' else 5; t.inputs['Detail'].default_value = 4; l.new(geo.outputs['Position'], t.inputs['Vector']); src = t.outputs[0]
                if kind == 'water':
                    mp = n.new('ShaderNodeMapping'); mp.inputs['Scale'].default_value = (.7, 3, 1); l.new(geo.outputs['Position'], mp.inputs[0]); l.new(mp.outputs[0], t.inputs['Vector'])
                r.color_ramp.elements[0].position = .35; r.color_ramp.elements[1].position = .68
                r.color_ramp.elements[0].color = shade(.75); r.color_ramp.elements[1].color = shade(1.45)
            l.new(src, r.inputs[0]); l.new(r.outputs[0], d.inputs[0])
    mats[key] = m
    return m

STONE, DARK, WHITE, SLATE = 0xd9d1bf, 0x22384a, 0xf3efe5, 0x4d5964
GLASS = lambda: mat(0x33566a, 'glow') if random.random() < .78 else mat(0x2b4656)

# ---------- parts collect into named groups; each group becomes one object
groups, movers = {}, {}
cur = None
def group(name, origin=(0, 0, 0), mover=False):
    global cur
    cur = name
    groups[name] = {'objs': [], 'origin': B(*origin)}
    if mover: movers[name] = True
def put(me, m, x, y, z, rot=None, smooth=False):
    o = bpy.data.objects.new('p', me); scene.collection.objects.link(o)
    me.materials.append(m)
    o.matrix_world = Matrix.Translation(groups[cur]['origin'] + B(x, y, z)) @ (rot or Matrix())
    for p in me.polygons: p.use_smooth = smooth
    groups[cur]['objs'].append(o)
    return o
def M(m): return m if isinstance(m, bpy.types.Material) else mat(m)
def rot(ax=0, ay=0, az=0):
    # angles around the three.js axes
    return Matrix.Rotation(ay, 4, 'Z') @ Matrix.Rotation(ax, 4, 'X') @ Matrix.Rotation(-az, 4, 'Y')
def box(w, h, d, m, x, y, z, r=None, bevel=0):
    bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1); bmesh.ops.scale(bm, vec=(w, d, h), verts=bm.verts)
    if bevel: bmesh.ops.bevel(bm, geom=bm.edges[:], offset=bevel, segments=1, affect='EDGES')
    me = bpy.data.meshes.new('b'); bm.to_mesh(me); bm.free()
    return put(me, M(m), x, y, z, r)
def cyl(r1, r2, h, m, x, y, z, seg=10, r=None, smooth=True, sx=1, sz=1):
    bm = bmesh.new(); bmesh.ops.create_cone(bm, cap_ends=True, segments=seg, radius1=r1, radius2=r2, depth=h); bmesh.ops.scale(bm, vec=(sx, sz, 1), verts=bm.verts)
    me = bpy.data.meshes.new('c'); bm.to_mesh(me); bm.free()
    o = put(me, M(m), x, y, z, r, smooth)
    for p in me.polygons:
        if len(p.vertices) > 4 or seg <= 8: p.use_smooth = False
    return o
def ball(rad, m, x, y, z, sub=2, noise=0, sy=1):
    bm = bmesh.new(); bmesh.ops.create_icosphere(bm, subdivisions=sub, radius=rad)
    for v in bm.verts: v.co *= 1 + random.uniform(-noise, noise); v.co.z *= sy
    me = bpy.data.meshes.new('s'); bm.to_mesh(me); bm.free()
    return put(me, M(m), x, y, z, smooth=True)
def prism(pts, depth, m, x, y, z, r=None):
    """2D outline in x/y, extruded from z to z+depth."""
    bm = bmesh.new()
    f = [bm.verts.new((px, -depth, py)) for px, py in pts]; k = [bm.verts.new((px, 0, py)) for px, py in pts]
    bm.faces.new(f); bm.faces.new(k[::-1])
    for i in range(len(pts)): j = (i + 1) % len(pts); bm.faces.new((f[i], k[i], k[j], f[j]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new('pr'); bm.to_mesh(me); bm.free()
    return put(me, M(m), x, y, z, r)
def text(s, size, m, x, y, z, maxw=None):
    c = bpy.data.curves.new('t', 'FONT'); c.body = s; c.size = size; c.extrude = .008; c.align_x = 'CENTER'; c.align_y = 'CENTER'; c.resolution_u = 2
    c.font = bpy.data.fonts.load('C:/Windows/Fonts/arialbd.ttf', check_existing=True)
    o = bpy.data.objects.new('t', c); scene.collection.objects.link(o); bpy.context.view_layer.update()
    k = min(1, maxw / o.dimensions.x) if maxw else 1
    me = bpy.data.meshes.new_from_object(o); bpy.data.objects.remove(o)
    me.transform(Matrix.Scale(k, 4)); me.materials.clear()
    return put(me, M(m), x, y, z, Matrix.Rotation(math.pi / 2, 4, 'X'))

# ---------- buildings
def window(x, y, w, h, z, sill=True, arch=False):
    t = .045
    box(w, h, .02, GLASS(), x, y, z + .01)
    for s in (-1, 1): box(t, h + 2 * t, .07, WHITE, x + s * (w + t) / 2, y, z + .035)
    for s in (-1, 1): box(w, t, .07, WHITE, x, y + s * (h + t) / 2, z + .035)
    box(.025, h, .04, WHITE, x, y, z + .02); box(w, .025, .04, WHITE, x, y + h * .18, z + .02)
    if sill:
        box(w + .2, .05, .14, STONE, x, y - h / 2 - .07, z + .07)
        box(w + .16, .08, .06, STONE, x, y + h / 2 + .085, z + .03)

def house(w, h, color, x, z, steps=4, label=None, shop=None, awning=True, name_color=WHITE, trim=STONE):
    d = 2.8; f = d / 2; rise = w * .82; brick = mat(color, 'brick')
    def X(v): return x + v
    box(w, h, d, brick, x, h / 2, z)
    # stepped gable with stone caps
    sw = w * .4 / steps; sh = rise / steps; pts = [(-w / 2, 0)]; px, py = -w / 2, 0; right = [(w / 2, 0)]; caps = []
    for i in range(steps):
        py += sh; pts.append((px, py)); right.append((-px, py)); caps.append((px + sw / 2, py)); px += sw; pts.append((px, py)); right.append((-px, py))
    prism(pts + right[::-1], .26, brick, x, h, z + f - .1)
    for cx, cy in caps:
        for s in (-1, 1): box(sw + .07, .06, .34, trim, X(s * cx), h + cy + .03, z + f + .03)
    box(w - 2 * w * .4 + .06, .08, .36, trim, x, h + rise + .02, z + f + .03)
    ball(.08, trim, x, h + rise + .13, z + f + .03, 1)
    # roof
    rh = rise * .8
    prism([(-w / 2 - .02, 0), (w / 2 + .02, 0), (0, rh)], d - .1, mat(SLATE, 'tile'), x, h, z - f)
    box(.09, .07, d - .1, 0x39434c, x, h + rh, z - .05)
    box(.34, .8, .34, brick, X(w * .24), h + rh * .75, z - .55); box(.42, .07, .42, trim, X(w * .24), h + rh * .75 + .42, z - .55)
    for s in (-1, 1): cyl(.05, .04, .2, 0xb0583c, X(w * .24 + s * .08), h + rh * .75 + .53, z - .55, 8)
    face = z + f + .16
    prism([(-w / 2, 0), (w / 2, 0), (w / 2, h), (-w / 2, h)], .16, brick, x, 0, z + f)
    box(w + .04, .1, .07, trim, x, h + .02, face + .03)
    cols = 3 if w > 2.6 else 2
    levels = []; y = 2.12
    while y < h - .35: levels.append(y); y += 1.12
    for y in levels:
        for i in range(cols): window(X(((i + .5) / cols - .5) * w * .88), y, .4, .66, face)
    window(x, h + rise * .36, .4, .52, face)
    if rise > 1.9: cyl(.13, .13, .04, GLASS(), x, h + rise * .72, face + .01, 16, Matrix.Rotation(math.pi / 2, 4, 'X'))
    box(w, .16, .05, trim, x, .08, face + .02)
    if shop:
        dark = mat(shop)
        sx = -w * .15; sww = w * .56
        box(w * .96, .09, .1, dark, x, 1.27, face + .04)
        box(sww, .8, .02, mat(0x33566a, 'glow'), X(sx), .68, face + .01)
        for k in range(4): box(.045, .86, .08, dark, X(sx + (k / 3 - .5) * sww), .68, face + .04)
        box(sww + .05, .16, .12, dark, X(sx), .22, face + .05); box(sww + .05, .03, .06, dark, X(sx), .9, face + .04)
        dx = w * .32
        box(.44, 1.08, .04, dark, X(dx), .6, face + .02); box(.3, .6, .02, mat(0x33566a, 'glow'), X(dx), .76, face + .045); box(.03, .14, .04, 0xe2b04a, X(dx - .17), .55, face + .06)
        if awning:
            n = 9; sl = w * .96 / n
            for i in range(n):
                c = WHITE if i % 2 else shop; xx = X(((i + .5) / n - .5) * w * .96)
                box(sl, .025, .74, c, xx, 1.2, face + .4, rot(ax=.42)); box(sl, .13, .02, c, xx, .99, face + .74)
    else:
        box(.62, 1.24, .06, trim, x, .62, face + .02); box(.48, 1.08, .05, DARK, x, .6, face + .05)
        for s in (-1, 1): box(.17, .36, .02, 0x31506a, X(s * .11), .42, face + .08); box(.17, .3, .02, mat(0x33566a, 'glow'), X(s * .11), .86, face + .08)
        box(.8, .09, .3, trim, x, .045, face + .2)
        for s in (-1, 1): window(X(s * w * .33), .78, .38, .62, face)
    if label:
        box(w * .86, .3, .05, shop or DARK, x, 1.5, face + .05)
        text(label, .25, name_color, x, 1.49, face + .085, w * .74)
    # wall lamp
    for s in (-1, 1): ball(.045, mat(0xfff0cc, 'glowlamp'), X(s * w * .46), 1.5, face + .12, 1)

def tree(x, z, s=1.0):
    box(.7, .05, .7, 0x6b5a49, x, .02, z)
    cyl(.085 * s, .05 * s, 1.0 * s, 0x6b4e3a, x, .5 * s, z, 8)
    g = mat(random.choice([0x4c8a5f, 0x5a9665, 0x417a58]), 'leaf')
    for dx, dy, dz, r in ((0, 1.35, 0, .5), (.3, 1.15, .1, .34), (-.28, 1.2, .12, .36), (.05, 1.1, -.3, .34), (.02, 1.15, .32, .33), (0, 1.75, .02, .3)):
        ball(r * s, g, x + dx * s, dy * s, z + dz * s, 2, .05)
def lamp(x, z):
    cyl(.09, .07, .14, DARK, x, .07, z, 8); cyl(.03, .025, 1.7, DARK, x, .9, z, 6)
    box(.03, .03, .03, DARK, x, 1.77, z); cyl(.06, .11, .22, mat(0xfff0cc, 'glowlamp'), x, 1.86, z, 6, smooth=False); cyl(.14, .02, .1, DARK, x, 2.02, z, 6, smooth=False)
    lamps.append((x, 1.75, z))
lamps = []
def bench(x, z, r=0):
    for k in range(3): box(.8, .03, .07, 0x9a6a43, x, .24, z - .09 + k * .09)
    for k in range(2): box(.8, .07, .03, 0x9a6a43, x, .34 + k * .1, z - .16)
    for s in (-1, 1): box(.04, .24, .26, DARK, x + s * .32, .12, z)
def bike(x, z, c):
    for s in (-1, 1):
        bm = bmesh.new(); bmesh.ops.create_circle(bm, segments=14, radius=.17)
        me = bpy.data.meshes.new('w'); bm.to_mesh(me); bm.free()
        cv = bpy.data.objects.new('w', me); scene.collection.objects.link(cv); mod = cv.modifiers.new('s', 'SKIN')
        for v in me.skin_vertices[0].data: v.radius = (.012, .012)
        bpy.context.view_layer.update(); me2 = bpy.data.meshes.new_from_object(cv.evaluated_get(bpy.context.evaluated_depsgraph_get())); bpy.data.objects.remove(cv)
        me2.materials.clear(); put(me2, mat(0x2a2f35), x + s * .23, .18, z, Matrix.Rotation(math.pi / 2, 4, 'X'))
    box(.34, .02, .02, c, x, .34, z); box(.02, .26, .02, c, x - .1, .28, z, rot(az=.35)); box(.02, .3, .02, c, x + .19, .32, z, rot(az=.3)); box(.28, .02, .02, c, x + .03, .26, z, rot(az=.7))
    box(.12, .03, .06, 0x2a2f35, x - .16, .42, z); box(.02, .02, .2, 0x2a2f35, x + .15, .47, z)

def cathedral(x, z):
    s = mat(STONE, 'stone'); sd = STONE
    box(4.2, 3.6, 3, s, x + .2, 1.8, z - .4)
    prism([(-2.2, 0), (2.2, 0), (0, 1.7)], 3, mat(SLATE, 'tile'), x + .2, 3.6, z - 1.9)
    def tower(tx, h, w):
        box(w, h, w, s, tx, h / 2, z + 1.1)
        for sx in (-1, 1):
            for sz in (-1, 1): box(.2, h, .2, sd, tx + sx * w / 2, h / 2, z + 1.1 + sz * w / 2); cyl(.14, .01, .55, sd, tx + sx * w / 2, h + .27, z + 1.1 + sz * w / 2, 4, smooth=False)
        y = 1.6
        while y < h - .3:
            box(w + .12, .07, w + .12, sd, tx, y, z + 1.1)
            for k in (-1, 1): prism([(-.1, 0), (.1, 0), (.1, .55), (0, .75), (-.1, .55)], .04, mat(0x33566a, 'glow'), tx + k * w * .21, y + .25, z + 1.1 + w / 2)
            y += 1.25
    tower(x - 1.5, 6.4, 1.35); tower(x + 1.6, 4.9, 1.35)
    # open spire
    tx, tz = x - 1.5, z + 1.1
    box(1.0, 1.5, 1.0, s, tx, 7.15, tz)
    for sx in (-1, 1):
        for sz in (-1, 1): cyl(.09, .09, 1.8, sd, tx + sx * .5, 7.3, tz + sz * .5, 6); cyl(.12, .01, .6, sd, tx + sx * .5, 8.5, tz + sz * .5, 4, smooth=False)
    for k in (-1, 1): prism([(-.13, 0), (.13, 0), (.13, .75), (0, 1), (-.13, .75)], .04, mat(0x33566a, 'glow'), tx + k * .22, 6.65, tz + .5)
    cyl(.36, .36, .9, s, tx, 8.35, tz, 8, smooth=False); cyl(.46, .46, .08, sd, tx, 8.8, tz, 8, smooth=False)
    cyl(.34, .03, 2.3, sd, tx, 9.95, tz, 8, smooth=False); ball(.07, 0xe2b04a, tx, 11.15, tz, 1); box(.03, .4, .03, 0xe2b04a, tx, 11.35, tz); box(.2, .03, .03, 0xe2b04a, tx, 11.4, tz)
    cyl(.8, .8, .6, 0x5d7f78, x + 1.6, 5.2, z + 1.1, 8, smooth=False); ball(.75, 0x5d7f78, x + 1.6, 5.5, z + 1.1, 2, 0, .8)
    # clock and rose window
    cyl(.42, .42, .06, 0x22384a, tx, 5.75, tz + .72, 24, Matrix.Rotation(math.pi / 2, 4, 'X')); cyl(.36, .36, .06, mat(0xf4ead0, 'glow'), tx, 5.75, tz + .74, 24, Matrix.Rotation(math.pi / 2, 4, 'X'))
    box(.03, .28, .02, DARK, tx, 5.86, tz + .79); box(.2, .03, .02, DARK, tx + .08, 5.75, tz + .79)
    cyl(.62, .62, .08, sd, x + .05, 3.5, z + 1.14, 24, Matrix.Rotation(math.pi / 2, 4, 'X')); cyl(.5, .5, .1, mat(0x7a5a86, 'glow'), x + .05, 3.5, z + 1.15, 24, Matrix.Rotation(math.pi / 2, 4, 'X'))
    for k in range(4): box(1.0, .04, .03, sd, x + .05, 3.5, z + 1.215, rot(az=k * math.pi / 4))

def container(c, x, y, z, w=1.4):
    box(w, .56, .6, c, x, y, z)
    n = int(w / .14)
    for i in range(n): box(.05, .5, .64, c, x + ((i + .5) / n - .5) * (w - .08), y, z)
    for s in (-1, 1): box(w + .02, .05, .66, c, x, y + s * .27, z)

# ---------- scenes
def shops(x, z, step=2.36):
    group('bakery', (x - step, 0, z)); house(2.26, 3.2, 0xe0aa42, 0, 0, 4, 'Bakkerij', 0x2f5fa5)
    group('cafe', (x, 0, z)); house(2.26, 4.25, 0xa84030, 0, 0, 5, 'Café', 0x1d5a45)
    group('salon', (x + step, 0, z)); house(2.26, 3.6, 0xefe9dc, 0, 0, 4, 'Kapsalon', 0xa63d2c)
    # outside each shop
    cur_box = lambda key: globals().update(cur=key)
    cur_box('cafe')
    for tx in (-.65, .35):
        cyl(.22, .22, .03, WHITE, tx, .42, 2.45, 14); cyl(.02, .02, .42, DARK, tx, .21, 2.45, 6)
        for s in (-1, 1): box(.2, .03, .2, 0x1d5a45, tx + s * .34, .26, 2.45); box(.03, .25, .2, 0x1d5a45, tx + s * .44, .38, 2.45); cyl(.02, .02, .26, DARK, tx + s * .34, .13, 2.45, 6)
    cur_box('bakery')
    box(.36, .5, .05, DARK, .85, .27, 2.35, rot(ax=-.2)); box(.28, .38, .02, WHITE, .85, .29, 2.38, rot(ax=-.2))
    cur_box('salon')
    cyl(.07, .07, .5, WHITE, -1.0, 1.05, 1.68, 10); cyl(.09, .09, .05, 0xa63d2c, -1.0, 1.32, 1.68, 10); cyl(.09, .09, .05, 0x2f5fa5, -1.0, .8, 1.68, 10)
    for tx in (-.95, .3): cyl(.13, .17, .28, 0xb0583c, tx, .14, 2.0, 10); ball(.23, mat(0x4c8a5f, 'leaf'), tx, .42, 2.0, 2, .06)

def pavement(x0, x1, z0, z1): box(x1 - x0, .06, z1 - z0, mat(0xc9c3b6, 'stone'), (x0 + x1) / 2, .0, (z0 + z1) / 2)

if MODE == 'shops':
    group('base')
    box(8.8, .5, 6.4, mat(0xa9b0b0, 'cobble'), 0, -.25, 0, bevel=.05); pavement(-4.4, 4.4, -3, 1.35)
    tree(-3.9, 1.0, .95); tree(3.95, .3, .8); lamp(3.75, 1.7); lamp(-2.7, 2.5); bench(-3.6, 2.4); bike(3.0, 2.0, 0xa63d2c)
    shops(0, -1.2)
else:
    group('base')
    box(21.6, .7, 13.4, mat(0xaeb3b1, 'cobble'), -2.5, -.35, -.9, bevel=.06)
    box(5.6, .35, 13.4, mat(0x3f8398, 'water'), 11.1, -.5, -.9)
    box(5.6, .3, 13.4, 0x2d5f70, 11.1, -.82, -.9)
    box(.3, .16, 13.4, STONE, 8.2, .06, -.9)
    for z in (-6, -4, 0, 2, 4, 5.4): cyl(.09, .07, .26, DARK, 8.2, .26, z, 10); cyl(.12, .12, .05, DARK, 8.2, .4, z, 10)
    pavement(-13.2, 8, -4.3, .02)
    box(20.9, .05, 1.35, 0x6d777c, -2.6, .0, .78)
    for z in (.5, 1.06): box(20.9, .02, .05, 0xc9d0d2, -2.6, .035, z)
    cathedral(-5.0, -5.6)
    for t in ((-12.4, -5.6, 1.1), (-9.6, -6, 1.2), (.4, -5.4, 1.2), (2.4, -6.2, 1), (-12.7, 4.9, .95), (-4.3, 4.6, 1.05), (-3.9, 2.0, .85), (4.2, 5.0, 1), (6.9, 4.9, .9), (3.9, 2.0, .8)): tree(*t)
    for p in ((-12.5, 1.75), (-4.7, 3.2), (3.6, 3.6), (7.4, 1.8), (3.2, -.3), (-7.6, -.25), (7.4, 4.0)): lamp(*p)
    bench(-4.0, 3.4); bench(5.4, 4.6); bench(-9.8, 5.35)
    for i, c in enumerate((0xa63d2c, 0x2f6f7e, 0xe2b04a)): bike(5.0 + i * .75, 2.2, c)
    shops(1.05, -2.4)

    group('unloyal', (-11.7, 0, -2.4)); house(2.4, 4.0, 0x3a3338, 0, 0, 5, 'unloyal', 0x7a0f20, awning=False, trim=0xb9b2b0)
    # rack of clothes outside
    for s in (-1, 1): cyl(.018, .018, .95, 0xc9d0d2, s * .52, .5, 2.15, 6); box(.03, .03, .3, 0xc9d0d2, s * .52, .04, 2.15)
    box(1.08, .03, .03, 0xc9d0d2, 0, .97, 2.15)
    for i, c in enumerate((0x7a0f20, 0xe9e2d3, 0x24324e, 0x7a0f20, 0x1d1b1e, 0xe9e2d3)):
        prism([(-.02, .5), (.02, .5), (.03, .42), (.03, .0), (-.03, .0), (-.03, .42)], .34, c, -.4 + i * .16, .42, 1.98)
    group('gatam', (-9.2, 0, -2.4)); house(2.34, 3.6, 0x5a8fa2, 0, 0, 4, 'GATAM')
    group('analyzer', (-6.3, 0, -2.4)); house(3.2, 4.0, 0xc7694a, 0, 0, 5, 'AP')

    group('steelduxx', (5.6, 0, -2.6))
    box(3.7, 2.1, 3.2, 0x82919a, -.4, 1.05, -.2)
    for i in range(22): box(.05, 2.0, .05, 0x92a1a9, -.4 + ((i + .5) / 22 - .5) * 3.7, 1.05, 1.4)
    for i in range(18): box(.05, 2.0, .05, 0x92a1a9, 1.45, 1.05, -.2 + ((i + .5) / 18 - .5) * 3.2)
    prism([(-2, 0), (2, 0), (0, .85)], 3.5, mat(SLATE, 'tile'), -.4, 2.1, -1.95)
    prism([(-1.85, 0), (1.85, 0), (0, .78)], .1, 0x92a1a9, -.4, 2.1, 1.48)
    box(1.3, 1.4, .06, DARK, -.9, .7, 1.43)
    for k in range(6): box(1.24, .025, .03, 0x35526a, -.9, .2 + k * .22, 1.47)
    window(.75, 1.1, .7, .45, 1.41)
    box(2.7, .4, .07, DARK, -.4, 1.82, 1.46); text('Steelduxx', .33, WHITE, -.4, 1.81, 1.51, 2.4)
    for c, x, y, z in ((0xa63d2c, -1.2, .29, 2.2), (0xe0aa42, .35, .29, 2.2), (0x2f6f7e, -.6, .87, 2.2)): container(c, x, y, z)
    yel = 0xe0a936
    for sx in (-1, 1):
        for sz in (-1, 1): box(.13, 3.7, .13, yel, 1.95 + sx * .5, 1.85, 2.6 + sz * .5); box(.24, .12, .3, DARK, 1.95 + sx * .5, .06, 2.6 + sz * .5)
        for k in range(3):
            y = .75 + k * 1.1
            for sg in (-1, 1): box(.05, 1.42, .05, yel, 1.95 + sx * .5, y, 2.6, rot(ax=sg * .73)); box(1.42, .05, .05, yel, 1.95, y, 2.6 + sx * .5, rot(az=sg * .82))
    box(1.35, .16, 1.35, yel, 1.95, 3.75, 2.6); cyl(.4, .4, .16, DARK, 1.95, 3.9, 2.6, 16)

    group('crane', (7.55, 4.0, 0), True)
    box(.75, .7, .7, WHITE, 0, .35, 0); box(.5, .34, .04, mat(0x33566a, 'glow'), .1, .42, .36); box(.04, .34, .5, mat(0x33566a, 'glow'), .39, .42, 0)
    for sy, sz in ((0, -1), (0, 1), (1, 0)): box(5.4, .055, .055, yel, 1.25, .8 + sy * .34, sz * .17)
    for i in range(13):
        xx = -1.3 + i * .41
        box(.45, .03, .03, yel, xx + .2, .97, .09, rot(ax=.45, az=.85 if i % 2 else -.85)); box(.45, .03, .03, yel, xx + .2, .97, -.09, rot(ax=-.45, az=.85 if i % 2 else -.85)); box(.03, .03, .34, yel, xx, .8, 0)
    box(.7, .5, .55, SLATE, -1.35, .75, 0); cyl(.05, .03, .9, yel, 0, 1.5, 0, 6)
    box(1.75, .02, .02, DARK, -.7, 1.52, 0, rot(az=.55)); box(3.2, .02, .02, DARK, 1.5, 1.5, 0, rot(az=-.27))
    for s in (-1, 1): box(.02, 1.7, .02, DARK, 3.5 + s * .3, -.08, 0)
    container(0xa63d2c, 3.5, -1.2, 0, 1.1)

    group('racing', (-8.6, 0, 3.25))
    def ell(rx, rz, m, y, seg=56, h=.05): cyl(1, 1, h, m, 0, y, 0, seg, sx=rx, sz=rz)
    ell(3.55, 2.1, mat(0x67a077, 'leaf'), .03); ell(3.2, 1.8, 0x3e4a54, .05); ell(1.95, .8, mat(0x67a077, 'leaf'), .07)
    for rx, rz, n in ((3.2, 1.8, 52), (1.95, .8, 30)):
        for i in range(n):
            a = i / n * 2 * math.pi; tx, tz = -rx * math.sin(a), rz * math.cos(a); L = 2 * math.pi / n * math.hypot(tx, tz)
            box(L, .05, .11, 0xb8402f if i % 2 else WHITE, rx * math.cos(a), .09, rz * math.sin(a), rot(ay=-math.atan2(tz, tx)))
    for i in range(8):
        for j in range(2): box(.11, .012, .115, WHITE if (i + j) % 2 else 0x1d2328, -.05 + j * .11, .083, .88 + i * .115)
    for s in (.76, 1.92): cyl(.035, .035, 1.05, DARK, 0, .55, s, 8)
    box(.1, .3, 1.24, 0xb8402f, 0, 1.05, 1.34); text('VR', .2, WHITE, 0, .1, 0)
    for i in range(5): cyl(.1, .1, .08, 0x23282d, -1 + i * .21, .13, 0, 10); cyl(.1, .1, .08, WHITE, -1 + i * .21, .21, 0, 10)
    for k in range(3): box(1.1, .1, .16, 0x7f8f98, .85, .12 + k * .1, .12 - k * .16)

    def car(c, name, x):
        group(name, (x, .1, 4.55), True)
        box(.7, .09, .24, c, 0, .1, 0, bevel=.02); box(.3, .1, .16, c, -.1, .18, 0, bevel=.02); box(.12, .06, .12, DARK, .02, .22, 0)
        box(.05, .1, .34, DARK, -.34, .24, 0); box(.05, .03, .36, DARK, .36, .07, 0); ball(.06, WHITE, -.04, .26, 0, 1)
        for sx in (-.22, .24):
            for sz in (-1, 1): cyl(.085, .085, .07, 0x1d2328, sx, .085, sz * .17, 10, Matrix.Rotation(math.pi / 2, 4, 'X'))
        for sz in (-1, 1): box(.02, .03, .05, mat(0xfff0cc, 'glowlamp'), .355, .11, sz * .08)
    car(0xb8402f, 'car1', -8); car(0xe0aa42, 'car2', -10)

    group('tennis', (-.2, 0, 3.5))
    box(6.6, .08, 3.7, 0x3f7f63, 0, .04, 0); box(4.9, .03, 2.5, 0xc4623f, 0, .085, 0)
    for w, d, x, z in ((4.9, .05, 0, 1.23), (4.9, .05, 0, -1.23), (4.9, .04, 0, .93), (4.9, .04, 0, -.93), (.05, 2.5, -2.43, 0), (.05, 2.5, 2.43, 0), (2.6, .04, 0, 0), (.04, 1.86, -1.3, 0), (.04, 1.86, 1.3, 0)): box(w, .014, d, WHITE, x, .105, z)
    for s in (-1, 1): cyl(.03, .03, .5, DARK, 0, .33, s * 1.45, 8)
    for i in range(24): box(.012, .32, .012, 0x2a3138, 0, .3, -1.42 + i * .1235)
    for k in range(5): box(.012, .012, 2.86, 0x2a3138, 0, .16 + k * .068, 0)
    box(.03, .05, 2.86, WHITE, 0, .46, 0)
    for s in (-1, 1):
        for k in range(5): cyl(.018, .018, .85, 0x2b5a47, s * 3.25, .5, -1.8 + k * .9, 6)
        for y in (.5, .9): box(.02, .02, 3.6, 0x2b5a47, s * 3.25, y, 0)
    box(.4, .04, .4, WHITE, 0, .78, -1.72)
    for sx in (-1, 1):
        for sz in (-1, 1): box(.03, .75, .03, WHITE, sx * .16, .4, -1.72 + sz * .1)
    def player(c, name, x):
        group(name, (x, .1, 3.5), True)
        for s in (-1, 1): box(.07, .28, .08, 0xc58c6a, 0, .14, s * .06); box(.12, .05, .08, WHITE, .02, .025, s * .06)
        box(.12, .12, .22, WHITE, 0, .32, 0, bevel=.02); box(.13, .26, .24, c, 0, .49, 0, bevel=.03); ball(.095, 0xc58c6a, 0, .73, 0, 2); ball(.1, 0x3b2a22, -.015, .77, 0, 2, 0, .7)
        box(.26, .05, .05, 0xc58c6a, .14, .52, .15); cyl(.013, .013, .16, DARK, .3, .57, .15, 6, rot(az=-.6)); cyl(.1, .1, .015, 0xe4e85a, .39, .69, .15, 12, rot(ax=1.57, az=0))
    player(0x2f5fa5, 'player1', -2.7); player(0xb8402f, 'player2', 2.3)
    group('ball', (0, .9, 3.5), True); ball(.075, 0xe4ee4a, 0, 0, 0, 1)

    group('tram', (-3, .05, .78), True)
    box(3.6, .72, .62, WHITE, 0, .62, 0, bevel=.06); box(3.62, .2, .64, 0xb8402f, 0, .32, 0, bevel=.03); box(3.3, .07, .5, 0xb9c2c4, 0, 1.01, 0)
    for s in (-1, 1):
        for i in range(8): box(.34, .3, .02, mat(0x33566a, 'glow'), -1.47 + i * .42, .72, s * .315)
        box(.02, .34, .46, mat(0x33566a, 'glow'), s * 1.805, .7, 0)
        for k in (-.08, .08): ball(.035, mat(0xfff0cc, 'glowlamp'), s * 1.82, .34, k * 2.4, 1)
        for sx in (-1.1, 1.1): cyl(.13, .13, .05, DARK, sx + s * .2, .13, .27, 12, Matrix.Rotation(math.pi / 2, 4, 'X'))
    for s in (-1, 1): box(.5, .025, .025, DARK, .2 + s * .0, 1.17 + s * .1, 0, rot(az=s * .8))
    box(.03, .03, .5, DARK, .38, 1.4, 0)

    group('barge', (10.4, -.28, 1.6), True)
    prism([(-.85, -1.9), (.85, -1.9), (.85, 1.3), (.45, 2.1), (0, 2.4), (-.45, 2.1), (-.85, 1.3)], .5, DARK, 0, -.05, 0, Matrix.Rotation(-math.pi / 2, 4, 'X'))
    box(1.75, .07, 3.2, 0xb8402f, 0, .3, .3); box(1.2, .62, .8, WHITE, 0, .72, 1.45); box(1.3, .06, .95, DARK, 0, 1.06, 1.45)
    for s in (-1, 1): box(.02, .26, .5, mat(0x33566a, 'glow'), s * .61, .8, 1.45)
    box(.9, .26, .02, mat(0x33566a, 'glow'), 0, .8, 1.04); box(.9, .26, .02, mat(0x33566a, 'glow'), 0, .8, 1.86)
    for c, y, z in ((0xe0aa42, .58, .55), (0x2f6f7e, .58, -.15), (0xa63d2c, .58, -.85), (0xefe9dc, 1.15, .2)): container(c, 0, y, z, 1.35)

    # Egypt Day Tours: a felucca
    group('egypt', (11.6, -.3, -3.6), True)
    hull = [(-1.3, .42), (-1.15, .1), (-.8, -.08), (.8, -.08), (1.2, .12), (1.5, .55), (1.2, .4), (-1.0, .34)]
    prism(hull, .74, WHITE, 0, .1, -.37); box(2.3, .05, .8, 0x2f6f7e, 0, .42, 0); box(1.9, .05, .56, 0x9a6a43, 0, .47, 0)
    for k in (-.6, 0, .6): box(.2, .08, .6, 0xe0aa42, k, .52, 0)
    cyl(.035, .025, 2.5, 0x7a5537, .25, 1.65, 0, 8); cyl(.025, .012, 3.4, 0x7a5537, -.05, 2.35, 0, 8, rot(az=-.62))
    prism([(-1.05, .75), (.98, 3.75), (.62, .95)], .03, 0xfbf3df, 0, 0, -.015)

    group('plane', (3, 8.2, 0), True)
    cyl(.2, .2, 1.25, WHITE, 0, 0, 0, 14, rot(az=math.pi / 2)); ball(.2, WHITE, .62, 0, 0, 3); cyl(.2, .06, .5, WHITE, -.87, .03, 0, 14, rot(az=-math.pi / 2))
    prism([(-.15, 0), (.25, 0), (-.05, 1.25), (-.25, 1.25)], .04, 0xe9eef0, 0, 0, 0, Matrix.Rotation(-math.pi / 2, 4, 'X')); prism([(-.15, 0), (.25, 0), (-.05, -1.25), (-.25, -1.25)], .04, 0xe9eef0, 0, 0, 0, Matrix.Rotation(-math.pi / 2, 4, 'X'))
    prism([(-.1, 0), (.12, 0), (-.1, .42), (-.24, .42)], .04, 0xb8402f, -.9, .1, -.02)
    box(.2, .03, .8, 0xb8402f, -.98, .08, 0)
    for s in (-1, 1):
        cyl(.075, .075, .28, 0x7f8f98, .12, -.1, s * .5, 10, rot(az=math.pi / 2))
        for i in range(6): box(.06, .06, .02, mat(0x33566a, 'glow'), -.4 + i * .17, .06, s * .185)

# ---------- join, clean, unwrap
objs = []
for name, g in groups.items():
    bpy.ops.object.select_all(action='DESELECT')
    for o in g['objs']: o.select_set(True)
    bpy.context.view_layer.objects.active = g['objs'][0]
    bpy.ops.object.join(); o = bpy.context.object; o.name = o.data.name = name
    o.data.transform(o.matrix_world); o.data.transform(Matrix.Translation(-g['origin'])); o.matrix_world = Matrix.Translation(g['origin'])
    if name not in movers:  # the visitor never sees the back or the underside
        bm = bmesh.new(); bm.from_mesh(o.data)
        bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.normal.y > .92 or f.normal.z < -.92], context='FACES'); bm.to_mesh(o.data); bm.free()
    objs.append(o)
bpy.ops.object.select_all(action='DESELECT')
for o in objs: o.select_set(True)
bpy.context.view_layer.objects.active = objs[0]
bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT')
bpy.ops.uv.smart_project(angle_limit=math.radians(50), island_margin=0)
bpy.ops.uv.select_all(action='SELECT'); bpy.ops.uv.average_islands_scale()
bpy.ops.uv.pack_islands(margin_method='FRACTION', margin=.0012, rotate=True, shape_method='AABB')
bpy.ops.object.mode_set(mode='OBJECT')
print('TRIS', sum(len(p.vertices) - 2 for o in objs for p in o.data.polygons))

# ---------- light and bake
R = scene.render; R.engine = 'CYCLES'; C = scene.cycles; C.samples = 48 if DRAFT else 256; C.max_bounces = 5; C.use_denoising = False
prefs = bpy.context.preferences.addons['cycles'].preferences
for kind in ('OPTIX', 'CUDA', 'HIP', 'ONEAPI'):
    try:
        prefs.compute_device_type = kind; prefs.get_devices()
        if any(d.type == kind for d in prefs.devices):
            for d in prefs.devices: d.use = True
            C.device = 'GPU'; print('GPU', kind); break
    except TypeError: pass
world = scene.world = bpy.data.worlds.new('w'); world.use_nodes = True
bg = next(n for n in world.node_tree.nodes if n.type == 'BACKGROUND')
sun = bpy.data.objects.new('sun', bpy.data.lights.new('sun', 'SUN')); scene.collection.objects.link(sun)
sun.rotation_euler = (-B(-9, 14, 11)).to_track_quat('-Z', 'Y').to_euler(); sun.data.angle = math.radians(2.5)
night = []
def point(x, y, z, power, color=0xffb65c, r=.15):
    d = bpy.data.lights.new('l', 'POINT'); d.energy = power; d.color = lin(color)[:3]; d.shadow_soft_size = r
    o = bpy.data.objects.new('l', d); scene.collection.objects.link(o); o.location = B(x, y, z); night.append(o)
for x, y, z in lamps: point(x, y - .3, z + .02, 26)
for name in ('bakery', 'cafe', 'salon', 'unloyal'):
    if name in groups: gx, gz = groups[name]['origin'].x, -groups[name]['origin'].y; point(gx - .3, .75, gz + 2.2, 13)
if MODE == 'street': point(-6.5, 4.6, -2.2 - 1.2, 40, 0xffc98a, .4); point(-3.4, 1.4, -3.0, 0.1); point(7.5, 3.2, 1.6, 22); point(-.2, 3.2, 5.2, 34, 0xfff0d8, .4); point(-8.6, 2.6, 3.3, 24, 0xfff0d8, .4); point(5.2, 2.3, .3, 14)
for o in objs:
    if o.name in movers and o.name not in ('barge', 'egypt'): o.visible_shadow = o.visible_diffuse = False
SIZE = 2048 if DRAFT or MODE == 'shops' else 4096
def bake(which):
    is_night = which == 'night'
    bg.inputs[0].default_value = lin(0x35528c if is_night else 0xbfdcf2); bg.inputs[1].default_value = .42 if is_night else .95
    sun.data.color = lin(0x9fbcf0 if is_night else 0xffe6c4)[:3]; sun.data.energy = .28 if is_night else 2.6
    for l in night: l.hide_render = not is_night
    img = bpy.data.images.new(which, SIZE, SIZE, float_buffer=True)
    for m in mats.values():
        nt = m.node_tree; t = nt.nodes.get('BAKE') or nt.nodes.new('ShaderNodeTexImage'); t.name = 'BAKE'; t.image = img; nt.nodes.active = t
        if 'GLOW' in nt.nodes: nt.nodes['GLOW'].inputs[1].default_value = m['glow'] if is_night else 0
    bpy.ops.object.select_all(action='DESELECT')
    for o in objs: o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.object.bake(type='COMBINED', margin=6, use_clear=True)
    s = R.image_settings; scene.view_settings.view_transform = 'Standard'; scene.view_settings.look = 'None'
    s.file_format = 'WEBP'; s.color_mode = 'RGB'; s.quality = 82
    for suffix, size in (('', SIZE), ('-small', SIZE // 2)):
        if img.size[0] != size: img.scale(size, size)
        img.save_render(os.path.join(OUT, f'{MODE}-{which}{suffix}.webp'), scene=scene)
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(ROOT, 'blender', f'{MODE}.blend'), compress=True)
bake('day'); bake('night')

# ---------- export: shape and UV only, the light is in the images
for o in objs: o.data.materials.clear()
bpy.ops.object.select_all(action='DESELECT')
for o in objs: o.select_set(True)
bpy.ops.export_scene.gltf(filepath=os.path.join(OUT, f'{MODE}.glb'), use_selection=True, export_format='GLB', export_normals=False, export_materials='NONE', export_animations=False)
print('DONE')
