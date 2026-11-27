# Builds the Van Helsing van in Blender and saves it as Downloads/"truck AI.blend".
# Open that file in Blender to look at it or change it. Every part is its own object with a clear name;
# the windows, doorway and wheel arches are cut by the wire "cut ..." objects (move them to move the holes).
#   "C:\Program Files\Blender Foundation\Blender 4.4\blender.exe" --background --python blender/make_truck.py
# Then run blender/use_truck.py to put it in the game.
#
# Layout (Blender units = metres): front points along +Y, the floor you stand on is at Z = 0.
# Objects named "door L ..." and "door R ..." become the two swinging back doors.
import bpy, bmesh, math, os
from mathutils import Vector, Matrix

OUT = os.path.join(os.path.expanduser('~'), 'Downloads', 'truck AI.blend')
# Your own van body. If this file is in Downloads, it becomes the shell (turned to face +Y and scaled 1.25x),
# and everything else (rust, ladder, lights, the whole inside) is fitted around it. Delete or rename it to get the old box van back.
# Each of your vans, newest first; the first one found is used. The numbers say how it's turned, scaled and placed,
# and where its windshield, cab window and dashboard end up (all in the finished van's metres).
VANS = [
    dict(only_when_asked=True, file='commer shell.blend',   # the Commer Walk-Thru van, made into a body by make_commer_shell.py
         k=1, move=(0, 0, 0), solid=0.04, roofz=2.405, ri=2.405,
         ws=(2.85, 0.475, 1.4), glass_z=(1.1, 2.1), own_front=True, own_glass=True, bare=True, ready_doors=True, keep_post=True,
         inside_z=1.0,                 # (1.0: same heights, but still slide things in off its rounded roof edges)
         arches=(2.816, -1.408),       # where its wheels are
         side_doorways=[(1.05, 2.25)], # its open walk-thru doorways, both sides
         mats={'BODY': 'vehicle body', 'GLASS': 'window', 'HEAD LIGHT': 'LIGHT', 'TAIL': 'TAIL LIGHTS', 'MARKER': 'marker',
               'CHROME': 'chrome', 'GRILLE': 'grille', 'TRIM': 'trim'},
         door_outer=None, post_x=0.1, arch_x=1.2, mirror_y=2.6, wiper_z=1.2, roof_marker_y=0.5, stripe_end=2.0,
         cab_glass=(2.3, 3.0, 1.1, 2.1), dash=(2.8, 3.0), hatch=None, ladder_x=0.0),   # dash well forward, so the seats clear the doorways
    dict(file='van for game smooth.blend',
         k=1.25 / 0.882, move=(0, 0.4345, 0.2433),  # walls at x = +-1.25, back wall at y = -3.1, floor at z = 0
         solid=0.06,                 # your walls are single sheets: give them (and the doors) 6 cm of thickness
         roofz=2.586, ri=2.406,      # roof top; ceiling inside is ri - 0.06
         ws=(3.199, 0.194, 0.81), glass_z=(0.9, 1.86),
         own_front=True,             # you made the headlights, vent and trim, so don't add mine
         mats={'BODY': 'vehicle body', 'HEAD LIGHT': 'LIGHT', 'ENGINE VENT': 'grille'},
         door_outer=1.19, post_x=0.13, arch_x=1.22,
         mirror_y=3.05, wiper_z=0.92, roof_marker_y=2.85, stripe_end=2.15,
         cab_glass=(2.2, 3.25, 0.8, 1.95), dash=(2.45, 3.12), hatch=(-0.85, 0.85, -2.8, -0.85), ladder_x=0.14,
         keep_post=True,             # the post between your back doors stays
         tail_lights=False),
    dict(file='van better smooth.blend',
         k=1.25, move=(0, 0.235, 0.3175), solid=0, roofz=2.62, ri=2.555,
         ws=(2.65, 0.225, 0.99), glass_z=(1.0, 2.15), own_front=False, mats={},
         door_outer=None, post_x=0.115, arch_x=1.245,
         mirror_y=2.48, wiper_z=1.02, roof_marker_y=2.3, stripe_end=2.85,
         cab_glass=(0.95, 2.1, 1.25, 2.2), dash=(1.78, 2.2), hatch=None, ladder_x=0.09),
    dict(file='chevy shell.blend',   # last, so your own van wins;  the Chevy Express from Sketchfab, made into a body by make_chevy_shell.py (CC-BY-4.0, Ddiaz Design)
         k=1, move=(0, 0, 0), solid=0.04, roofz=2.05, ri=2.05,
         ws=(2.66, 1.03, 1.2), glass_z=(1.1, 1.85), own_front=True, own_glass=True, bare=True, ready_doors=True, keep_post=True,
         inside_z=0.85,              # it's lower inside than your van, so the shelves, map and couch are squashed down to fit
         arches=(2.656, -1.679),     # where its wheels are
         mats={'BODY': 'vehicle body', 'GLASS': 'window', 'GRILLE': 'grille', 'TAIL': 'TAIL LIGHTS', 'MARKER': 'marker',
               'HEAD LIGHT': 'LIGHT', 'LAMP': 'chrome', 'TRIM': 'trim', 'UNDER': 'bumper', 'INSIDE': 'inside wall'},
         door_outer=None, post_x=0.1, arch_x=1.2, mirror_y=2.6, wiper_z=1.15, roof_marker_y=0.5, stripe_end=2.0,
         cab_glass=(1.0, 2.1, 1.0, 1.85), dash=(2.1, 2.75), hatch=None, ladder_x=-0.1),
]
V = next((v for v in VANS if not v.get('only_when_asked') and os.path.exists(os.path.join(os.path.expanduser('~'), 'Downloads', v['file']))), None)
SHELL = V is not None
SHELL_FILE = os.path.join(os.path.expanduser('~'), 'Downloads', V['file']) if SHELL else None
OWN_FRONT = SHELL and V['own_front']
BARE = SHELL and V.get('bare', False)   # a van that brings its own mirrors, lights and trim: skip the extras made for the box van

COLORS = {
    'vehicle body': '#cdc2a3',   # old cream paint, gone a bit grubby
    'stripe': '#3f6f6a',         # teal stripe, matches the VAN HELSING sign
    'trim': '#242426',           # rubber seals, wheel wells, mirrors
    'rust': '#8a4520',
    'rust dark': '#4a2210',
    'ladder': '#6e7175',
    'crate': '#8a7350',          # cardboard evidence boxes
    'shelf': '#5e4027',
    'couch': '#3b2a20',
    'cushion': '#7a3b2e',          # rust-orange 70s corduroy
    'blanket': '#4f6b5a',
    'pillow': '#c9a24a',
    'pizza box': '#b89a6a',
    'wall panel': '#7a5634',
    'headliner': '#5d5046',
    'rope': '#a08b62',
    'garlic': '#ece6d6',
    'lava': '#ff6a3a',
    'appliance': '#2a2c30',
    'coffee': '#3a1e10',
    'mug': '#c23a2a',
    'extinguisher': '#c0281e',
    'first aid': '#ece9e2',
    'map': '#d8cfb0',
    'chrome': '#a9aeb4',
    'bumper': '#8d9298',
    'grille': '#1b1b1d',
    'marker': '#e0891e',         # amber marker lights
    'LIGHT': '#fff2c0',          # headlights and ceiling lights
    'TAIL LIGHTS': '#c0281e',
    'window': '#9fc3d6',
    'inside': '#3b3b3e',
    'dashboard': '#2b2b2e',
    'dashboard computer': '#18201d',
    'table': '#6b4a2e',
    'cork board': '#a07a4c',
    'inside wall': '#6f5a44',    # the inside of your walls, doors and roof: warm brown, not the outside paint
}

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene

def lin(h):
    c = [int(h[i:i+2], 16) / 255 for i in (1, 3, 5)]
    return [x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c]

def mat(name):
    m = bpy.data.materials.get(name)
    if m: return m
    m = bpy.data.materials.new(name); m.use_nodes = True
    r, g, b = lin(COLORS[name])
    bsdf = m.node_tree.nodes['Principled BSDF']
    bsdf.inputs['Base Color'].default_value = (r, g, b, 1); m.diffuse_color = (r, g, b, 1)
    if name in ('LIGHT', 'TAIL LIGHTS', 'marker'):
        bsdf.inputs['Emission Color'].default_value = (r, g, b, 1); bsdf.inputs['Emission Strength'].default_value = 2
    if name == 'window':
        bsdf.inputs['Alpha'].default_value = 0.25; m.diffuse_color = (r, g, b, 0.25)
        try: m.surface_render_method = 'BLENDED'
        except Exception: pass
    if name in ('chrome', 'bumper'):
        bsdf.inputs['Metallic'].default_value = 0.8; bsdf.inputs['Roughness'].default_value = 0.3
    return m

VAN = bpy.data.collections.new('Van'); scene.collection.children.link(VAN)
CUTS = bpy.data.collections.new('Cutters (holes)'); scene.collection.children.link(CUTS)

def make(name, bm, m):
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    o = bpy.data.objects.new(name, me)
    if name.startswith('cut'):
        CUTS.objects.link(o); o.display_type = 'WIRE'; o.hide_render = True
    else:
        VAN.objects.link(o)
    me.materials.append(mat(m))
    return o

def box(name, x0, x1, y0, y1, z0, z1, m):
    bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1)
    for v in bm.verts:
        v.co = Vector(((x0 + x1) / 2 + v.co.x * (x1 - x0), (y0 + y1) / 2 + v.co.y * (y1 - y0), (z0 + z1) / 2 + v.co.z * (z1 - z0)))
    return make(name, bm, m)

def prism(name, pts, x0, x1, m):
    """A side profile (list of (y, z) points) pushed out sideways from x0 to x1."""
    bm = bmesh.new()
    a = [bm.verts.new((x0, y, z)) for y, z in pts]; b = [bm.verts.new((x1, y, z)) for y, z in pts]
    bm.faces.new(a); bm.faces.new(list(reversed(b)))
    for i in range(len(pts)):
        j = (i + 1) % len(pts); bm.faces.new((a[i], b[i], b[j], a[j]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    return make(name, bm, m)

def cyl(name, axis, c, r, length, m, segs=24):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=segs, radius1=r, radius2=r, depth=length)
    rot = {'x': Matrix.Rotation(math.pi / 2, 4, 'Y'), 'y': Matrix.Rotation(math.pi / 2, 4, 'X'), 'z': Matrix()}[axis]
    bmesh.ops.transform(bm, matrix=Matrix.Translation(Vector(c)) @ rot, verts=bm.verts)
    return make(name, bm, m)

def ring_x(name, x0, x1, y, z, r_in, r_out, m, segs=28):
    """A flat ring (like a window frame) facing sideways, between x0 and x1."""
    bm = bmesh.new()
    rings = [[bm.verts.new((x, y + r * math.cos(a), z + r * math.sin(a))) for a in (i * 2 * math.pi / segs for i in range(segs))]
             for x, r in ((x0, r_in), (x0, r_out), (x1, r_out), (x1, r_in))]
    for k in range(4):
        A, B = rings[k], rings[(k + 1) % 4]
        for i in range(segs):
            j = (i + 1) % segs; bm.faces.new((A[i], A[j], B[j], B[i]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    return make(name, bm, m)

def cut(target, cutter):
    md = target.modifiers.new(cutter.name, 'BOOLEAN')
    md.operation = 'DIFFERENCE'; md.solver = 'EXACT'; md.object = cutter
    md.material_mode = 'TRANSFER'   # the hole's walls take the cutter's material
    return md

import random
RNG = random.Random(7)  # same rust every time you rebuild

# The game now paints the rust (and grime) straight onto the panels, which blends in far better than
# these raised patches. Set this to False to get the Blender rust patches back.
RUST_PAINTED_IN_GAME = True

def plate(name, plane, pos, cu, cv, ru, rv, m, jag=0.35, n=14):
    """A thin, ragged patch lying on a flat surface: plane 'x' (side), 'y' (front/back) or 'z' (roof).
    pos = how far out along that axis (pos[0] to pos[1]), (cu, cv) = centre, (ru, rv) = size."""
    if RUST_PAINTED_IN_GAME and m.startswith('rust'):
        for _ in range(n): RNG.random()   # keep the random numbers in step so nothing else moves
        return None
    pts = []
    for i in range(n):
        a = i * 2 * math.pi / n
        k = 1 - jag / 2 + RNG.random() * jag
        pts.append((cu + math.cos(a) * ru * k, cv + math.sin(a) * rv * k))
    bm = bmesh.new()
    def P(u, v, w):
        return {'x': (w, u, v), 'y': (u, w, v), 'z': (u, v, w)}[plane]
    a = [bm.verts.new(P(u, v, pos[0])) for u, v in pts]; b = [bm.verts.new(P(u, v, pos[1])) for u, v in pts]
    bm.faces.new(a); bm.faces.new(list(reversed(b)))
    for i in range(n):
        j = (i + 1) % n; bm.faces.new((a[i], b[i], b[j], a[j]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    return make(name, bm, m)

def rust(name, plane, out, cu, cv, ru, rv, sign=1):
    """A rust patch: orange-brown blotch with a darker pitted middle. out = surface position, sign = which way is outside."""
    plate(name, plane, sorted((out + sign * 0.004, out + sign * 0.008)), cu, cv, ru, rv, 'rust')
    plate(name + ' pit', plane, sorted((out + sign * 0.008, out + sign * 0.011)), cu + RNG.uniform(-0.2, 0.2) * ru,
          cv + RNG.uniform(-0.2, 0.2) * rv, ru * 0.5, rv * 0.5, 'rust dark', jag=0.6)

# ---------------- body shell: a boxy step van ----------------
# side profile (y = front/back, z = up): tall flat box, a nearly upright windshield under a roof visor, a short stubby hood
REAR = -3.1
if SHELL:
    ROOFZ, RI = V['roofz'], V['ri']   # outside roof top; RI - 0.06 is the ceiling inside
    def ws_y(z, inset=0.0):    # where your windshield is at height z
        return V['ws'][0] - V['ws'][1] * (z - V['ws'][2]) - inset
else:
    ROOFZ = RI = 2.45
    def ws_y(z, inset=0.0):  # where the windshield is at height z
        return 2.12 - 0.15 * (z - 1.3) - inset
WIN = (-2.35, -0.85, 1.3, 1.95)  # the side window (old box van only): y from, y to, z from, z to
ARCH_F, ARCH_R = 2.4, -1.85

if SHELL:
    # ---------------- body shell: your van ----------------
    with bpy.data.libraries.load(SHELL_FILE) as (src, dst):
        dst.objects = [n for n in src.objects]
    meshes = [o for o in dst.objects if o is not None and o.type == 'MESH']
    src_ob = max(meshes, key=lambda o: len(o.data.polygons))
    # a body that comes with its doors already cut out as their own objects ("door L", "door R")
    READY = [o for o in meshes if o is not src_ob and o.name.startswith('door')] if V.get('ready_doors') else []
    for o in [src_ob] + READY:
        VAN.objects.link(o)
        bpy.context.view_layer.objects.active = o
        for q in bpy.context.view_layer.objects: q.select_set(q is o)
        for md in list(o.modifiers): bpy.ops.object.modifier_apply(modifier=md.name)
        # turn it round (your van's front points along -Y), scale it 1.25x, floor at z = 0, back wall at y = REAR
        o.matrix_world = Matrix.Translation(V['move']) @ Matrix.Scale(V['k'], 4) @ Matrix.Rotation(math.pi, 4, 'Z') @ o.matrix_world
        bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    src_ob.name = 'body'
    bpy.context.view_layer.objects.active = src_ob
    for q in bpy.context.view_layer.objects: q.select_set(q is src_ob)
    if V['solid']:
        so = src_ob.modifiers.new('thickness', 'SOLIDIFY'); so.thickness = V['solid']; so.offset = -1; so.use_even_offset = False; so.use_quality_normals = True
        # the new inside layer gets its own material slots, so the inside can be a different colour from the outside
        n_out = len(src_ob.data.materials); so.material_offset = n_out; so.material_offset_rim = 0
        for _ in range(n_out): src_ob.data.materials.append(mat('inside wall'))
        bpy.ops.object.modifier_apply(modifier=so.name)
        # redo the shading on the thicker shell: smooth over the rounded edges, flat on the flat panels
        bpy.ops.mesh.customdata_custom_splitnormals_clear()
        bm = bmesh.new(); bm.from_mesh(src_ob.data)
        for e in bm.edges:
            e.smooth = len(e.link_faces) == 2 and e.calc_face_angle(math.pi) < math.radians(35)
        for f in bm.faces: f.smooth = True
        bm.to_mesh(src_ob.data); bm.free()
    # your colours: the body gets the old cream paint, your headlights glow; the rest keep the colour you gave them
    for ob in [src_ob] + READY:
        for i, um in enumerate(ob.data.materials):
            if um and um.name == 'inside wall': continue
            nm = (um.name if um else 'vehicle body').split('.')[0].strip()
            tgt = next((t for key, t in V['mats'].items() if key in nm.upper()), None)
            if tgt is None:
                tgt = nm.lower() if nm.lower() not in COLORS else 'your ' + nm.lower()
                if tgt not in COLORS:
                    c = um.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value if um and um.use_nodes else um.diffuse_color
                    srgb = [(1.055 * x ** (1 / 2.4) - 0.055) if x > 0.0031308 else 12.92 * x for x in c[:3]]
                    COLORS[tgt] = '#%02x%02x%02x' % tuple(max(0, min(255, round(x * 255))) for x in srgb)
            ob.data.materials[i] = mat(tgt)
    if not V['mats']:
        src_ob.data.materials.clear(); src_ob.data.materials.append(mat('vehicle body'))
    if READY:
        parts = [src_ob] + READY
    else:
        bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT')
        bpy.ops.mesh.separate(type='LOOSE'); bpy.ops.object.mode_set(mode='OBJECT')
        parts = sorted([o for o in VAN.objects if o.name.startswith('body')], key=lambda o: len(o.data.vertices), reverse=True)
    body = parts[0]; body.name = 'body'
    # the two smaller pieces are your back doors: close them onto the back of the van
    SHELL_DOORS = []
    for d in parts[1:3]:
        xs = [v.co.x for v in d.data.vertices]; ys = [v.co.y for v in d.data.vertices]
        d.name = 'door %s' % ('L' if sum(xs) < 0 else 'R')
        if READY:   # already the right shape and in the right place
            SHELL_DOORS.append((d.name, min(xs), max(xs), min(ys))); continue
        shift = REAR - max(ys)
        # no post between the doors (you'd walk through it), so each door grows a little to meet in the middle
        outer = max(abs(x) for x in xs); inner = min(abs(x) for x in xs)
        new_outer = V['door_outer'] or outer
        new_inner = inner if V.get('keep_post') else 0.004
        k = (new_outer - new_inner) / (outer - inner)
        for v in d.data.vertices:
            v.co.y += shift
            sx = 1 if v.co.x > 0 else -1
            v.co.x = sx * (new_outer - (outer - abs(v.co.x)) * k)
        xs = [v.co.x for v in d.data.vertices]
        SHELL_DOORS.append((d.name, min(xs), max(xs), min(v.co.y for v in d.data.vertices)))
    # take out the post in the middle of the back doorway
    DOOR_TOP = max(v.co.z for v in parts[1].data.vertices)
    bm = bmesh.new(); bm.from_mesh(body.data)
    inpost = lambda v: abs(v.co.x) < V['post_x'] and v.co.y < REAR + 0.12 and -0.01 < v.co.z < DOOR_TOP + 0.12
    post = [f for f in bm.faces if all(inpost(v) for v in f.verts)
            or (abs(f.normal.x) > 0.99 and max(abs(v.co.x) for v in f.verts) < 0.002 and sum(inpost(v) for v in f.verts) >= 2)]  # the seam down the middle
    print('POST FACES REMOVED', len(post))
    if V.get('keep_post'): post = []
    bmesh.ops.delete(bm, geom=post, context='FACES')
    bm.to_mesh(body.data); bm.free()
    for o in parts[3:]: o.name = 'body bit'
    # find your wheel arches: where the bottom of the side wall lifts up
    from mathutils.bvhtree import BVHTree
    dgb = bpy.context.evaluated_depsgraph_get(); tree = BVHTree.FromObject(body, dgb)
    lifted = []
    for i in range(330):
        y = -3.1 + i * 0.02
        h = tree.ray_cast(Vector((V['arch_x'], y, -1.0)), Vector((0, 0, 1)), 3.0)
        if h[0] is not None and 0.03 < h[0].z < 0.9: lifted.append(y)
    groups = []
    for y in lifted:
        if groups and y - groups[-1][-1] < 0.05: groups[-1].append(y)
        else: groups.append([y])
    centres = [(g[0] + g[-1]) / 2 for g in groups if len(g) > 3]
    print('ARCHES FOUND', [round(c, 2) for c in centres])
    if len(centres) >= 2: ARCH_F, ARCH_R = max(centres), min(centres)
    if V.get('arches'): ARCH_F, ARCH_R = V['arches']
    scene['arch_front'] = ARCH_F; scene['arch_rear'] = ARCH_R
    # glass in your windshield
    g0z, g1z = V['glass_z']; gi = 0.035 + V['solid'] / 2
    GL = [(ws_y(g1z, gi), g1z), (ws_y(g1z, gi - 0.01), g1z), (ws_y(g0z, gi - 0.01), g0z), (ws_y(g0z, gi), g0z)]
    if not V.get('own_glass'): prism('windshield glass', GL, -1.15, 1.15, 'window')
    # glass in the windows of your back doors: find the holes by looking straight through each door
    from mathutils.bvhtree import BVHTree as _B
    for nm, x0, x1, yout in ([] if V.get('own_glass') else SHELL_DOORS):
        d = bpy.data.objects[nm]; me = d.data
        t = _B.FromPolygons([v.co.copy() for v in me.vertices], [tuple(p.vertices) for p in me.polygons])
        z0d, z1d = min(v.co.z for v in me.vertices), max(v.co.z for v in me.vertices)
        holes = []
        for i in range(1, 40):
            for j in range(1, 60):
                x, z = x0 + (x1 - x0) * i / 40, z0d + (z1d - z0d) * j / 60
                if t.ray_cast(Vector((x, REAR - 1, z)), Vector((0, 1, 0)), 2)[0] is None: holes.append((x, z))
        if holes:
            hx, hz = [h[0] for h in holes], [h[1] for h in holes]
            box(nm + ' glass', min(hx) - 0.02, max(hx) + 0.02, (yout + REAR) / 2 - 0.005, (yout + REAR) / 2 + 0.005, min(hz) - 0.02, max(hz) + 0.02, 'window')
else:
    OUTER = [(REAR, -0.12), (2.95, -0.12), (3.1, 0.05), (3.12, 0.85), (3.0, 1.05), (2.2, 1.2), (2.12, 1.3),
             (1.97, 2.3), (2.1, 2.33), (2.1, ROOFZ), (REAR, ROOFZ)]
    body = prism('body', OUTER, -1.25, 1.25, 'vehicle body')
    bev = body.modifiers.new('rounded edges', 'BEVEL')
    bev.width = 0.06; bev.segments = 3; bev.limit_method = 'ANGLE'; bev.angle_limit = math.radians(25)

    # hollow it out: everything inside becomes the room you walk around in
    cut(body, prism('cut inside', [(REAR + 0.06, 0), (ws_y(1.3, 0.06), 0), (ws_y(1.3, 0.06), 1.3), (ws_y(ROOFZ - 0.06, 0.06), ROOFZ - 0.06),
                                   (REAR + 0.06, ROOFZ - 0.06)], -1.19, 1.19, 'inside'))
    # back doorway
    cut(body, box('cut back doorway', -1.12, 1.12, REAR - 0.15, REAR + 0.12, -0.005, 2.2, 'trim'))
    # windshield, two halves with a pillar between
    for i, (x0, x1) in enumerate([(-1.15, -0.04), (0.04, 1.15)]):
        cut(body, box('cut windshield %d' % i, x0, x1, 1.75, 2.3, 1.4, 2.2, 'trim'))
    # cab side windows (both sides), slanted at the front to follow the windshield
    CABWIN = [(1.0, 1.3), (ws_y(1.3, 0.09), 1.3), (ws_y(2.15, 0.09), 2.15), (1.0, 2.15)]
    cut(body, prism('cut cab windows', CABWIN, -1.45, 1.45, 'trim'))
    # one long rectangular window on the left side of the back
    cut(body, box('cut side window', -1.45, -1.0, WIN[0], WIN[1], WIN[2], WIN[3], 'trim'))
    # wheel arches
    for name, y in ARCHES:
        for sx in (-1, 1):
            cut(body, cyl('cut arch %s %s' % (name, 'L' if sx < 0 else 'R'), 'x', (sx * 1.165, y, -0.12), 0.55, 0.57, 'trim'))

    # glass
    GL = [(ws_y(2.2, 0.035), 2.2), (ws_y(2.2, 0.025), 2.2), (ws_y(1.4, 0.025), 1.4), (ws_y(1.4, 0.035), 1.4)]
    prism('windshield glass', GL, -1.15, 1.15, 'window')
    for sx in (-1, 1):
        prism('cab window glass %s' % ('L' if sx < 0 else 'R'), CABWIN, sx * 1.215, sx * 1.225, 'window')
    box('side window glass', -1.225, -1.215, WIN[0], WIN[1], WIN[2], WIN[3], 'window')
    # rubber frame around the side window
    for nm, (y0, y1, z0, z1) in {'top': (WIN[0] - 0.05, WIN[1] + 0.05, WIN[3], WIN[3] + 0.05), 'bottom': (WIN[0] - 0.05, WIN[1] + 0.05, WIN[2] - 0.05, WIN[2]),
                                 'back': (WIN[0] - 0.05, WIN[0], WIN[2], WIN[3]), 'front': (WIN[1], WIN[1] + 0.05, WIN[2], WIN[3])}.items():
        box('side window frame %s' % nm, -1.262, -1.25, y0, y1, z0, z1, 'trim')
    # visor lip over the windshield
    box('windshield visor', -1.2, 1.2, 2.05, 2.16, 2.3, 2.36, 'trim')

ARCHES = (('front', ARCH_F), ('rear', ARCH_R))

# paint stripes and trim on the outside
for sx in (-1, 1):
    s = 'L' if sx < 0 else 'R'
    x0, x1 = sorted((sx * 1.25, sx * 1.257))
    SE = V['stripe_end'] if SHELL else 2.85
    if not BARE: box('stripe %s' % s, x0, x1, REAR + 0.06, SE, 0.86, 0.98, 'stripe')
    if not BARE: box('pinstripe %s' % s, x0, x1, REAR + 0.06, SE, 0.78, 0.81, 'stripe')
    if not SHELL: box('cab door seam %s' % s, x0, x1, 0.93, 0.955, 0.05, 2.25, 'trim')
    # mirrors on long arms, like a delivery van
    ax0, ax1 = sorted((sx * 1.22, sx * 1.5))
    MY = V['mirror_y'] if SHELL else 2.0
    if not BARE: box('mirror arm %s' % s, ax0, ax1, MY, MY + 0.04, 1.62, 1.66, 'trim')
    mx0, mx1 = sorted((sx * 1.46, sx * 1.53))
    if not BARE: box('mirror %s' % s, mx0, mx1, MY - 0.06, MY + 0.06, 1.4, 1.9, 'trim')
    # amber marker lights on the sides
    kx0, kx1 = sorted((sx * 1.25, sx * 1.265))
    if not OWN_FRONT: box('marker front %s' % s, kx0, kx1, 2.75, 2.88, 0.35 if SHELL else 0.55, 0.42 if SHELL else 0.62, 'marker')
    if not BARE: box('marker rear %s' % s, kx0, kx1, REAR + 0.15, REAR + 0.3, 2.15, 2.22, 'marker')
    # tail lights in the corners beside the doorway
    if BARE or (SHELL and V.get('tail_lights') is False): pass
    elif OWN_FRONT:   # your doors fill the whole back, so the tail lights go on the ends of the side walls
        tx0, tx1 = sorted((sx * 1.2, sx * 1.28))
        box('tail light %s' % s, tx0, tx1, REAR - 0.075, REAR - 0.005, 0.45, 1.15, 'TAIL LIGHTS')
    else:
        tx0, tx1 = sorted((sx * 1.13, sx * 1.215))
        box('tail light %s' % s, tx0, tx1, REAR - 0.015, REAR + 0.01, 0.45, 1.15, 'TAIL LIGHTS')
    # rear wheel tubs inside (cover the wheel tops)
    ux0, ux1 = sorted((sx * 0.84, sx * 1.19))
    box('wheel tub %s' % s, ux0, ux1, ARCH_R - 0.6, ARCH_R + 0.6, 0, 0.5, 'inside')
# roof marker lights along the visor
for i in range(5):
    x = -0.5 + i * 0.25
    RMY = V['roof_marker_y'] if SHELL else 1.98
    if not BARE: box('roof marker %d' % i, x - 0.05, x + 0.05, RMY, RMY + 0.08, RI - 0.02, ROOFZ + 0.05, 'marker')

# front end: grille, headlights, bumper
if OWN_FRONT:   # you made your own headlights and engine vent
    pass
elif SHELL:   # your nose: a flat face from the ground up to ~0.57 at y = NOSE, then the hood slopes back
    NOSE = 3.25
    box('grille', -0.5, 0.5, NOSE - 0.02, NOSE + 0.012, 0.16, 0.46, 'grille')
    for i, z in enumerate((0.23, 0.31, 0.39)):
        box('grille bar %d' % i, -0.5, 0.5, NOSE + 0.012, NOSE + 0.022, z - 0.012, z + 0.012, 'chrome')
    for sx in (-1, 1):
        s_ = 'L' if sx < 0 else 'R'
        cyl('headlight rim %s' % s_, 'y', (sx * 0.82, NOSE + 0.01, 0.33), 0.14, 0.04, 'chrome')
        cyl('headlight %s' % s_, 'y', (sx * 0.82, NOSE + 0.025, 0.33), 0.11, 0.03, 'LIGHT')
    box('front bumper', -1.3, 1.3, NOSE - 0.03, NOSE + 0.18, -0.1, 0.1, 'bumper')
else:
    box('grille', -0.55, 0.55, 3.06, 3.125, 0.3, 0.75, 'grille')
    for i, z in enumerate((0.4, 0.52, 0.64)):
        box('grille bar %d' % i, -0.55, 0.55, 3.125, 3.135, z - 0.012, z + 0.012, 'chrome')
    for sx in (-1, 1):
        s = 'L' if sx < 0 else 'R'
        cyl('headlight rim %s' % s, 'y', (sx * 0.85, 3.115, 0.55), 0.165, 0.05, 'chrome')
        cyl('headlight %s' % s, 'y', (sx * 0.85, 3.13, 0.55), 0.13, 0.04, 'LIGHT')
    box('front bumper', -1.3, 1.3, 3.05, 3.27, -0.08, 0.18, 'bumper')
if not BARE: box('rear step bumper', -1.25, 1.25, REAR - 0.22, REAR - 0.07, -0.12, -0.01, 'bumper')

# ladder on the right back corner, up and over the roof edge
LY = (-2.98, -2.62)  # the two rails
LX = V['ladder_x'] if SHELL else 0.0   # push it out past the roof lip
for i, y in enumerate(LY):
    box('ladder rail %d' % i, 1.29 + LX, 1.33 + LX, y - 0.02, y + 0.02, 0.35, ROOFZ + 0.3, 'ladder')
    box('ladder hoop %d' % i, 1.0, 1.33 + LX, y - 0.02, y + 0.02, ROOFZ + 0.26, ROOFZ + 0.3, 'ladder')
    box('ladder hoop foot %d' % i, 1.0, 1.04, y - 0.02, y + 0.02, ROOFZ, ROOFZ + 0.28, 'ladder')
    for j, z in enumerate((0.6, 1.5, 2.3)):
        box('ladder bracket %d %d' % (i, j), 1.25, 1.3 + LX, y - 0.015, y + 0.015, z - 0.015, z + 0.015, 'ladder')
z = 0.5
while z < ROOFZ + 0.2:
    box('ladder rung %.2f' % z, 1.29 + LX, 1.33 + LX, LY[0], LY[1], z - 0.015, z + 0.015, 'ladder'); z += 0.3

# ---------------- rust ----------------
def off_glass(sx, y, z, ry, rz):  # keep rust off the windows
    boxes = [V['cab_glass'] if SHELL else (1.0 - 0.05, 2.1, 1.25, 2.2)] + ([(WIN[0] - 0.08, WIN[1] + 0.08, WIN[2] - 0.08, WIN[3] + 0.08)] if sx < 0 else [])
    return all(y + ry < a or y - ry > b or z + rz < c or z - rz > d for a, b, c, d in boxes)
def spot(sx):
    while True:
        y, z, ry, rz = RNG.uniform(-2.8, 1.7), RNG.uniform(0.3, 2.2), RNG.uniform(0.05, 0.14), RNG.uniform(0.04, 0.1)
        if off_glass(sx, y, z, ry, rz): return y, z, ry, rz
for sx in (-1, 1):
    s = 'L' if sx < 0 else 'R'
    out = sx * 1.257  # just outside the stripes
    # along the bottom edge and above the wheel arches, where water sits
    rust('rust rear arch %s' % s, 'x', out, ARCH_R + RNG.uniform(-0.1, 0.1), 0.6, 0.75, 0.13, sx)
    rust('rust front arch %s' % s, 'x', out, ARCH_F + RNG.uniform(-0.1, 0.1), 0.58, 0.6, 0.11, sx)
    rust('rust rear corner %s' % s, 'x', out, -2.85, 0.12, 0.22, 0.2, sx)
    rust('rust sill %s' % s, 'x', out, 0.25 + RNG.uniform(-0.3, 0.3), 0.04, 0.6, 0.09, sx)
    rust('rust cab corner %s' % s, 'x', out, 1.45, 0.08, 0.25, 0.11, sx)
    # spots and scabs higher up
    for k in range(5):
        rust('rust spot %s %d' % (s, k), 'x', out, *spot(sx), sx)
    # drips running down from the roof seam
    for k in range(4):
        y = RNG.uniform(-2.9, 0.8)
        while not off_glass(sx, y, 2.1, 0.03, 0.25): y = RNG.uniform(-2.9, 0.8)
        plate('rust drip %s %d' % (s, k), 'x', sorted((out + sx * 0.004, out + sx * 0.007)), y, 2.12, 0.025, RNG.uniform(0.12, 0.25), 'rust', jag=0.2, n=8)
# drips under the side window corners
for k, y in enumerate(() if SHELL else (WIN[0] + 0.1, WIN[1] - 0.15)):
    plate('rust window drip %d' % k, 'x', (-1.268, -1.265), y, WIN[2] - 0.25, 0.03, 0.22, 'rust', jag=0.2, n=8)
# roof
HATCH = V['hatch'] if SHELL else None
for k in range(6):
    while True:
        rx, ry, rw, rh = RNG.uniform(-0.9, 0.9), RNG.uniform(-2.8, 1.6), RNG.uniform(0.1, 0.35), RNG.uniform(0.1, 0.4)
        if not HATCH or rx + rw < HATCH[0] or rx - rw > HATCH[1] or ry + rh < HATCH[2] or ry - rh > HATCH[3]: break
    plate('rust roof %d' % k, 'z', (ROOFZ + 0.002, ROOFZ + 0.006), rx, ry, rw, rh, 'rust' if k % 2 else 'rust dark')
# front, under the headlights and around the bumper
for sx in (() if OWN_FRONT else (-1, 1)):
    rust('rust nose %s' % ('L' if sx < 0 else 'R'), 'y', 3.26 if SHELL else 3.11, sx * 0.85, 0.12 if SHELL else 0.22, 0.25, 0.08 if SHELL else 0.1)
# back corners beside the doors
for sx in (-1, 1):
    plate('rust back corner %s' % ('L' if sx < 0 else 'R'), 'y', (REAR - 0.014, REAR - 0.01), sx * 1.18, 0.2, 0.05, 0.18, 'rust')

# ---------------- back doors ----------------
if BARE: pass               # a van with its own doors, handles and all
elif SHELL:   # your doors, with the teal stripe carried over and some rust along the bottom
    for nm, x0, x1, yo in SHELL_DOORS:
        sx = -1 if nm.endswith('L') else 1; c = (x0 + x1) / 2
        box(nm + ' stripe', x0 + 0.02, x1 - 0.02, yo - 0.008, yo, 0.86, 0.98, 'stripe')
        box(nm + ' pinstripe', x0 + 0.02, x1 - 0.02, yo - 0.008, yo, 0.78, 0.81, 'stripe')
        plate(nm + ' rust', 'y', (yo - 0.014, yo - 0.01), c, 0.2, 0.3, 0.1, 'rust')
        plate(nm + ' rust pit', 'y', (yo - 0.018, yo - 0.014), c - sx * 0.05, 0.18, 0.15, 0.05, 'rust dark', jag=0.6)
        plate(nm + ' rust spot', 'y', (yo - 0.014, yo - 0.01), c + sx * 0.2, 0.62, 0.07, 0.05, 'rust')
else:
    for sx in (-1, 1):
        s = 'L' if sx < 0 else 'R'
        x0, x1 = sorted((sx * 1.115, sx * 0.006))
        d = box('door %s' % s, x0, x1, REAR - 0.06, REAR, 0.0, 2.14, 'vehicle body')
        wx0, wx1 = sorted((sx * 0.95, sx * 0.25))
        cut(d, box('cut door %s window' % s, wx0, wx1, REAR - 0.3, REAR + 0.2, 1.2, 1.9, 'trim'))
        box('door %s glass' % s, wx0, wx1, REAR - 0.035, REAR - 0.025, 1.2, 1.9, 'window')
        box('door %s stripe' % s, x0, x1, REAR - 0.067, REAR - 0.06, 0.86, 0.98, 'stripe')
        box('door %s pinstripe' % s, x0, x1, REAR - 0.067, REAR - 0.06, 0.78, 0.81, 'stripe')
        if sx > 0:
            box('door R handle', 0.08, 0.26, REAR - 0.09, REAR - 0.06, 1.05, 1.09, 'chrome')
        # rust along the bottom of each door and a spot under the window
        plate('door %s rust' % s, 'y', (REAR - 0.075, REAR - 0.071), sx * 0.55, 0.15, 0.4, 0.12, 'rust')
        plate('door %s rust pit' % s, 'y', (REAR - 0.078, REAR - 0.075), sx * 0.5, 0.13, 0.2, 0.06, 'rust dark', jag=0.6)
        plate('door %s rust spot' % s, 'y', (REAR - 0.075, REAR - 0.071), sx * 0.75, 1.1, 0.08, 0.06, 'rust')

# ---------------- inside ----------------
DASH_BACK = V['dash'][0] if SHELL else ws_y(1.3, 0.06) - 0.42
box('dashboard', -1.19, 1.19, DASH_BACK, V['dash'][1] if SHELL else ws_y(1.3, 0.06), 0, 0.95, 'dashboard')
g0, g1 = DASH_BACK + 0.07, DASH_BACK + 0.35
prism('gauge pod', [(g0, 0.95), (g1, 0.95), (g1, 1.1), (g0, 0.97)], -1.05, -0.35, 'dashboard')
prism('dashboard computer', [(g0, 0.975), (g1, 1.105), (g1, 1.125), (g0, 0.995)], -1.03, -0.37, 'dashboard computer')
box('counter', 0.62, 1.19, REAR + 0.1, 0.5, 0, 0.8, 'table')
box('cork board', -1.19, -1.16, -0.55, 0.45, 0.95, 1.85, 'cork board')
for i, (y0, y1) in enumerate(((-0.4, 0.4), (-2.3, -1.5))):
    box('ceiling light %d' % i, -0.3, 0.3, y0, y1, RI - 0.085, RI - 0.065, 'LIGHT')

# ---------------- extra details ----------------
# riveted panel seams on the cargo sides
for sx in (() if BARE else (-1, 1)):
    s = 'L' if sx < 0 else 'R'
    x0, x1 = sorted((sx * 1.25, sx * 1.256))
    for y in (-2.62, -0.62):
        box('panel seam %s %.1f' % (s, y), x0, x1, y - 0.008, y + 0.008, 0.02, RI - 0.06, 'trim')
        rx0, rx1 = sorted((sx * 1.25, sx * 1.262))
        z = 0.12
        while z < RI - 0.1:
            if not (0.76 < z < 1.0):  # not on the stripes
                box('rivet %s %.1f %.2f' % (s, y, z), rx0, rx1, y - 0.06, y - 0.035, z - 0.012, z + 0.012, 'chrome')
                box('rivet %s %.1f %.2f b' % (s, y, z), rx0, rx1, y + 0.035, y + 0.06, z - 0.012, z + 0.012, 'chrome')
            z += 0.22
# roof seam rail along both top edges
for sx in (-1, 1):
    if not BARE: box('roof rail %s' % ('L' if sx < 0 else 'R'), *sorted((sx * 1.16, sx * 1.22)), REAR + 0.1, V['dash'][0] if SHELL else 1.95, ROOFZ, ROOFZ + 0.035, 'trim')
# windshield wipers, parked at the bottom
for sx in (-1, 1):
    WZ = V['wiper_z'] if SHELL else 1.45
    if not BARE: box('wiper %s' % ('L' if sx < 0 else 'R'), sx * 0.55 - 0.42, sx * 0.55 + 0.42, ws_y(WZ) + 0.012, ws_y(WZ) + 0.03, WZ - 0.01, WZ + 0.01, 'trim')
# amber turn signals beside the headlights
for sx in (() if OWN_FRONT else (-1, 1)):
    box('turn signal %s' % ('L' if sx < 0 else 'R'), *sorted((sx * 1.05, sx * 1.2)), *((3.24, 3.27, 0.28, 0.38) if SHELL else (3.1, 3.135, 0.5, 0.62)), 'marker')
# radio antenna (for listening to static), roof vent, fuel cap, mud flaps
cyl('antenna base', 'z', (1.0, 1.6, ROOFZ + 0.02), 0.04, 0.05, 'trim', segs=10)
cyl('antenna', 'z', (1.0, 1.6, ROOFZ + 0.42), 0.008, 0.8, 'chrome', segs=6)
if not (SHELL and V['hatch']):   # your roof hatch is already there
    box('roof vent', -0.35, 0.35, -2.55, -2.0, ROOFZ, ROOFZ + 0.1, 'trim')
    box('roof vent lid', -0.38, 0.38, -2.58, -1.97, ROOFZ + 0.1, ROOFZ + 0.13, 'bumper')
if not BARE: cyl('fuel cap', 'x', (1.255, -0.35, 0.55), 0.08, 0.03, 'chrome', segs=14)
for sx in (-1, 1):
    if not BARE: box('mud flap %s' % ('L' if sx < 0 else 'R'), *sorted((sx * 0.95, sx * 1.22)), ARCH_R - 0.6, ARCH_R - 0.58, -0.38, 0.0, 'trim')

# ---------------- more inside ----------------
# a shelf over the side window, loaded with evidence boxes
box('shelf', -1.19, -0.82, -2.9, -0.7, 2.05, 2.08, 'shelf')
box('shelf lip', -0.84, -0.82, -2.9, -0.7, 2.08, 2.14, 'shelf')
for i, (y, w, h) in enumerate(((-2.7, 0.35, 0.2), (-2.25, 0.4, 0.22), (-1.75, 0.3, 0.16), (-1.3, 0.42, 0.21), (-0.95, 0.28, 0.18))):
    box('evidence box %d' % i, -1.17, -0.86, y - w / 2, y + w / 2, 2.08, 2.08 + h, 'crate')
# couch along the left wall, under the window (it sits over the wheel tub)
box('couch base', -1.19, -0.72, -2.43, -0.95, 0, 0.5, 'couch')
box('couch seat cushion', -1.15, -0.74, -2.4, -0.98, 0.5, 0.62, 'cushion')
box('couch back cushion', -1.19, -1.05, -2.4, -0.98, 0.62, 1.2, 'cushion')
box('blanket', -1.06, -0.7, -2.1, -1.55, 0.6, 0.65, 'blanket')
box('blanket drape', -0.72, -0.7, -2.1, -1.55, 0.25, 0.65, 'blanket')
box('pillow', -1.04, -0.9, -2.38, -2.05, 0.62, 0.9, 'pillow')
box('pizza box', -1.0, -0.76, -1.35, -1.08, 0.62, 0.66, 'pizza box')
# warm wood panelling on the lower walls and a vinyl ceiling liner
box('wall panel L front', -1.19, -1.184, -0.95, 0.95, 0.0, 0.95, 'wall panel')
box('wall panel L back', -1.19, -1.184, REAR + 0.06, -2.43, 0.0, 0.95, 'wall panel')
for y in (-0.6, -0.25, 0.1, 0.45, 0.8):
    box('panel groove %.2f' % y, -1.185, -1.182, y - 0.006, y + 0.006, 0.0, 0.95, 'trim')
box('wall panel trim L', -1.19, -1.175, REAR + 0.06, 0.95, 0.95, 0.98, 'shelf')
box('ceiling liner', -1.185, 1.185, REAR + 0.06, ws_y(RI - 0.06, 0.06) - 0.02, RI - 0.075, RI - 0.069, 'headliner')
for y in (-2.6, -1.9, -1.1, -0.45, 0.6, 1.3):
    box('ceiling rib %.1f' % y, -1.185, 1.185, y - 0.02, y + 0.02, RI - 0.095, RI - 0.075, 'shelf')
# a string of garlic by the back doors (it IS called Van Helsing)
gy = REAR + 0.25
pts = [(-1.05 + i * 0.21, RI - 0.1 - 0.16 * math.sin(math.pi * i / 10)) for i in range(11)]
for i in range(10):
    (x0, z0), (x1, z1) = pts[i], pts[i + 1]
    box('garlic rope %d' % i, min(x0, x1), max(x0, x1) + 0.01, gy - 0.006, gy + 0.006, min(z0, z1) - 0.006, max(z0, z1) + 0.006, 'rope')
for i in range(1, 10, 2):
    x, z = pts[i]
    bm = bmesh.new(); bmesh.ops.create_icosphere(bm, subdivisions=1, radius=0.05)
    bmesh.ops.scale(bm, vec=(1, 1, 1.15), verts=bm.verts); bmesh.ops.translate(bm, vec=(x, gy, z - 0.07), verts=bm.verts)
    make('garlic %d' % i, bm, 'garlic')
    box('garlic stem %d' % i, x - 0.008, x + 0.008, gy - 0.008, gy + 0.008, z - 0.03, z, 'rope')
# lava lamp, coffee maker and a mug on the counter
cyl('lava lamp base', 'z', (1.05, -1.42, 0.86), 0.07, 0.12, 'chrome', segs=12)
cyl('lava lamp glass', 'z', (1.05, -1.42, 1.04), 0.05, 0.24, 'lava', segs=12)
cyl('lava lamp cap', 'z', (1.05, -1.42, 1.19), 0.035, 0.06, 'chrome', segs=12)
box('coffee maker', 0.92, 1.16, 0.12, 0.42, 0.8, 1.15, 'appliance')
box('coffee maker top', 0.82, 1.16, 0.12, 0.42, 1.15, 1.2, 'appliance')
cyl('coffee pot', 'z', (0.86, 0.27, 0.88), 0.06, 0.14, 'coffee', segs=12)
cyl('mug', 'z', (0.75, -0.05, 0.85), 0.045, 0.1, 'mug', segs=12)
# safety first: fire extinguisher and first aid kit on the left wall
cyl('fire extinguisher', 'z', (-1.1, -2.85, 1.2), 0.07, 0.42, 'extinguisher', segs=12)
cyl('extinguisher top', 'z', (-1.1, -2.85, 1.45), 0.03, 0.08, 'trim', segs=8)
box('first aid kit', -1.19, -1.11, -0.79, -0.6, 1.0, 1.2, 'first aid')
box('first aid cross a', -1.112, -1.108, -0.715, -0.675, 1.04, 1.16, 'extinguisher')
box('first aid cross b', -1.112, -1.108, -0.755, -0.635, 1.08, 1.12, 'extinguisher')
# a map of the woods on the right wall, above the monitors (the game draws on it)
box('map', 1.183, 1.19, -1.35, 0.35, 1.42, 2.02, 'map')

# your TV, standing on the counter and facing into the van, plus two smaller copies of it as the work monitors
TV_FILE = os.path.join(os.path.expanduser('~'), 'Downloads', 'tv.blend')
CRT_FILE = os.path.join(os.path.expanduser('~'), 'Downloads', 'crt tv.blend')   # the CRT from make_crt_tv.py wins if it's there
USE_CRT = False   # True: the CRT from make_crt_tv.py instead of your tv.blend
if USE_CRT and os.path.exists(CRT_FILE): TV_FILE = CRT_FILE
TVS = [  # name, width, y position, screen material name (the game shows something different on each)
    ('tv', 0.9, -2.05, 'screen'),
    ('monitor periscope', 0.5, -0.95, 'screen periscope'),
    ('monitor tracker', 0.5, -0.3, 'screen tracker'),
]
if os.path.exists(TV_FILE):
    with bpy.data.libraries.load(TV_FILE) as (src, dst):
        dst.objects = [n for n in src.objects]
    base = next((o for o in dst.objects if o is not None and o.type == 'MESH'), None)
    if base:
        dims = max(base.dimensions)
        lo_z = min(Vector(c).z for c in base.bound_box) * base.scale.z
        for name, width, y, screen in TVS:
            o = base.copy(); o.data = base.data.copy(); o.name = name
            for i, m in enumerate(o.data.materials):   # give each TV its own screen
                if m and m.name.startswith('screen') and m.name != screen:
                    sm = m.copy(); sm.name = screen; o.data.materials[i] = sm
            VAN.objects.link(o)
            sz = width / dims
            o.scale = [v * sz for v in base.scale]
            o.rotation_euler = (0, 0, math.pi)              # screen faces into the van
            o.location = (min(0.97 if width < 0.8 else 0.95, 1.17 - base.dimensions.x * sz / 2), y, 0.8 - lo_z * sz)   # a deep TV backs up to the wall

# walk-thru doorways in the sides (the game lets you walk through these)
for y0, y1 in (V.get('side_doorways') or []) if SHELL else []:
    for sx in (-1, 1): box('cut side doorway %s' % ('L' if sx < 0 else 'R'), *sorted((sx*1.05, sx*1.5)), y0, y1, 0, 2.2, 'trim')

# a lower van: squash the inside down to fit under its roof (V['inside_z'] = how much)
IZ = V.get('inside_z') if SHELL else None
if IZ:
    INSIDE_PARTS = ('dashboard', 'gauge pod', 'counter', 'cork board', 'shelf', 'evidence box', 'couch', 'blanket', 'pillow', 'pizza box',
                    'wall panel', 'panel groove', 'lava lamp', 'coffee', 'mug', 'fire extinguisher', 'extinguisher top', 'first aid', 'map', 'wheel tub')
    for o in VAN.objects:
        if o.name.startswith(INSIDE_PARTS) and o.type == 'MESH':
            for v in o.data.vertices: v.co.z *= IZ
            o.location.z *= IZ
        elif o.name.startswith(('tv', 'monitor')): o.location.z *= IZ
    # its walls lean in toward the roof: slide anything poking through them back inside
    from mathutils.bvhtree import BVHTree
    bpy.context.view_layer.update()
    wall = BVHTree.FromObject(bpy.data.objects['body'], bpy.context.evaluated_depsgraph_get())
    def inner_x(sx, y, z):
        h = wall.ray_cast(Vector((0, y, z)), Vector((sx, 0, 0)), 3)
        return abs(h[0].x) if h[0] else 9
    for o in VAN.objects:
        if o.type != 'MESH' or not o.name.startswith(INSIDE_PARTS + ('tv', 'monitor', 'cork', 'garlic', 'ceiling liner', 'ceiling rib', 'ceiling light')): continue
        pts = [o.matrix_world @ v.co for v in o.data.vertices]
        for sx in (-1, 1):
            over = max((p.x*sx - (inner_x(sx, p.y, p.z) - 0.02) for p in pts if p.x*sx > 0.3 and p.z > 1.0), default=0)   # up where the walls lean in (not down by the wheel wells)
            if over > 0 and not o.name.startswith(('ceiling', 'garlic')): o.location.x -= sx*over
            elif over > 0:   # things that span the van: squeeze them narrower instead
                for v in o.data.vertices:
                    if v.co.x*sx > 0: v.co.x -= sx*over

# ---------------- a nice view when you open the file ----------------
sun = bpy.data.objects.new('Sun', bpy.data.lights.new('Sun', 'SUN')); scene.collection.objects.link(sun)
sun.rotation_euler = (math.radians(50), 0, math.radians(35)); sun.data.energy = 3
cam = bpy.data.objects.new('Camera', bpy.data.cameras.new('Camera')); scene.collection.objects.link(cam)
cam.location = (7.5, 7.5, 3.6)
cam.rotation_euler = (Vector((0, 0, 1.0)) - cam.location).to_track_quat('-Z', 'Y').to_euler()
scene.camera = cam
bpy.ops.wm.save_as_mainfile(filepath=OUT)
print('SAVED', OUT)
