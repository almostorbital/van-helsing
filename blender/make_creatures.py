# Builds every creature and prop for the game in Blender and saves Downloads/"creatures.blend".
# Each model is its own collection, laid out in a row so you can look at them. Moving parts (legs, arms, head,
# jaw, wings) are separate objects parented to each other: their origin is the joint they swing around.
#   "C:\Program Files\Blender Foundation\Blender 4.4\blender.exe" --background --python blender/make_creatures.py
# Then run blender/use_creatures.py to put them in the game.
# Creatures face Blender -Y (the game turns that into "forward"). Feet / ground at Z = 0.
import bpy, bmesh, math, os, random
from mathutils import Vector, Matrix

OUT = os.environ.get('CREATURES_BLEND') or os.path.join(os.path.expanduser('~'), 'Downloads', 'creatures.blend')
R = random.Random(13)

# colour, glow strength (0 = none)
COLORS = {
    # Gary
    'fur': ('#16180f', 0), 'moss': ('#2f3a1e', 0), 'skin': ('#3d3a33', 0), 'bone': ('#d6ccb2', 0), 'antler': ('#3a2c20', 0),
    'socket': ('#030303', 0), 'eye': ('#fff1a8', 3), 'tooth': ('#c9bf9f', 0),
    'wskin': ('#7d817c', 0), 'wdark': ('#1d1a19', 0), 'hide': ('#3b3128', 0), 'blood': ('#5a0f0b', 0), 'claw': ('#151311', 0),
    'crack': ('#3a352c', 0), 'weye': ('#bfe6ff', 3),
    # Kevin
    'mothfur': ('#bfb08c', 0), 'mothdark': ('#2b2117', 0), 'redeye': ('#ff2a10', 3), 'wing': ('#a89a76', 0), 'wingdark': ('#2a1f14', 0),
    'wingeye': ('#e7dcc2', 0),
    # Lake Thing
    'lakeskin': ('#2a3530', 0), 'lakebelly': ('#5d6458', 0), 'lakebone': ('#bdb6a0', 0), 'paleeye': ('#dff0ff', 3), 'weed': ('#2c4220', 0),
    # peeper
    'peepskin': ('#0e0f0c', 0), 'peepeye': ('#d8ff7a', 3),
    # trees and nature
    'bark': ('#2f2419', 0), 'needles': ('#ffffff', 0), 'deadbark': ('#4a4038', 0), 'bush': ('#ffffff', 0), 'rock': ('#ffffff', 0),
    # props
    'camo': ('#4f4a30', 0), 'camodark': ('#2e2b1c', 0), 'lens': ('#1d2a38', 0), 'ir': ('#2a0c0c', 0), 'led': ('#400000', 0),
    'tent': ('#5e6b33', 0), 'tentdark': ('#0b0d08', 0), 'pole': ('#8d9298', 0), 'stone': ('#4a4c50', 0), 'log': ('#2a1d12', 0), 'ember': ('#ff5a1a', 0),
    'cooler': ('#2a5a8a', 0), 'coolerlid': ('#e9e4d4', 0),
    # player
    'coat': ('#ffffff', 0), 'coatdark': ('#ffffff', 0), 'furtrim': ('#d9cfb8', 0), 'pants': ('#2a2c33', 0), 'boot': ('#3a2a1c', 0),
    'skinp': ('#e0b898', 0), 'glove': ('#1e1e22', 0), 'pack': ('#4a3a2a', 0), 'scarf': ('#a33a2a', 0),
}

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene

def lin(h):
    c = [int(h[i:i+2], 16)/255 for i in (1, 3, 5)]
    return [x/12.92 if x <= 0.04045 else ((x + 0.055)/1.055)**2.4 for x in c]

def mat(name):
    m = bpy.data.materials.get(name)
    if m: return m
    m = bpy.data.materials.new(name); m.use_nodes = True
    col, emit = COLORS[name]; r, g, b = lin(col)
    bs = m.node_tree.nodes['Principled BSDF']
    bs.inputs['Base Color'].default_value = (r, g, b, 1); m.diffuse_color = (r, g, b, 1)
    if emit: bs.inputs['Emission Color'].default_value = (r, g, b, 1); bs.inputs['Emission Strength'].default_value = emit
    return m

OFF = Vector((0, 0, 0))   # where the current model sits in the file (the game ignores this)

class Part:
    """One object: a body part that can move around its pivot (its origin)."""
    def __init__(self, coll, name, pivot=(0, 0, 0), parent=None, smooth=True):
        self.coll, self.name, self.parent, self.smooth = coll, name, parent, smooth
        self.pivot = Vector(pivot) + OFF
        self.bm = bmesh.new(); self.mats = []
    def P(self, p): return Vector(p) + OFF
    def _tag(self, verts, m):
        if m not in self.mats: self.mats.append(m)
        mi = self.mats.index(m)
        for f in {f for v in verts for f in v.link_faces}: f.material_index = mi
        return verts
    def cyl(self, p0, p1, r0, r1, m, segs=8, cap=True):
        p0, p1 = self.P(p0), self.P(p1); d = p1 - p0
        res = bmesh.ops.create_cone(self.bm, cap_ends=cap, cap_tris=False, segments=segs, radius1=r0, radius2=max(r1, 0.0004), depth=d.length)
        rot = d.to_track_quat('Z', 'Y').to_matrix().to_4x4()
        bmesh.ops.transform(self.bm, matrix=Matrix.Translation((p0 + p1)/2) @ rot, verts=res['verts'])
        return self._tag(res['verts'], m)
    def cone(self, base, tip, r, m, segs=6): return self.cyl(base, tip, r, 0.0004, m, segs)
    def chain(self, pts, r0, r1, m, segs=8):
        """a bent tube through several points, tapering from r0 to r1 (with balls at the joints so it looks smooth)"""
        n = len(pts) - 1
        for i in range(n):
            a, b = r0 + (r1 - r0)*i/n, r0 + (r1 - r0)*(i + 1)/n
            self.cyl(pts[i], pts[i + 1], a, b, m, segs)
            if i: self.sphere(pts[i], (a, a, a), m, segs, max(4, segs//2))
    def sphere(self, c, sc, m, segs=10, rings=7, jitter=0.0):
        res = bmesh.ops.create_uvsphere(self.bm, u_segments=segs, v_segments=rings, radius=1.0)
        c = self.P(c)
        for v in res['verts']:
            j = Vector((R.uniform(-1, 1), R.uniform(-1, 1), R.uniform(-1, 1)))*jitter
            v.co = Vector((v.co.x*sc[0], v.co.y*sc[1], v.co.z*sc[2])) + c + j
        return self._tag(res['verts'], m)
    def ico(self, c, sc, m, sub=1, jitter=0.0):
        res = bmesh.ops.create_icosphere(self.bm, subdivisions=sub, radius=1.0)
        c = self.P(c)
        for v in res['verts']:
            k = 1 + R.uniform(-jitter, jitter)
            v.co = Vector((v.co.x*sc[0]*k, v.co.y*sc[1]*k, v.co.z*sc[2]*k)) + c
        return self._tag(res['verts'], m)
    def box(self, c, size, m):
        res = bmesh.ops.create_cube(self.bm, size=1.0); c = self.P(c)
        for v in res['verts']: v.co = Vector((v.co.x*size[0], v.co.y*size[1], v.co.z*size[2])) + c
        return self._tag(res['verts'], m)
    def flat(self, pts, z, m, lift=0.0):
        """a flat shape (wings, patterns) in the XY plane at height z"""
        vs = [self.bm.verts.new(self.P((x, y, z + lift))) for x, y in pts]
        f = self.bm.faces.new(vs)
        if m not in self.mats: self.mats.append(m)
        f.material_index = self.mats.index(m)
        return vs
    def disc(self, c, r, z, m, n=16, lift=0.0, sy=1.0):
        return self.flat([(c[0] + math.cos(a)*r, c[1] + math.sin(a)*r*sy) for a in (i*2*math.pi/n for i in range(n))], z, m, lift)
    def jag_cone(self, z0, h, r, m, segs=10, droop=0.35):
        """a pine-tree layer: a cone whose bottom edge is ragged, with branch tips drooping"""
        res = bmesh.ops.create_cone(self.bm, cap_ends=True, cap_tris=False, segments=segs, radius1=r, radius2=0.0004, depth=h)
        for v in res['verts']:
            if v.co.z < -h/2 + 1e-4:
                k = R.uniform(0.8, 1.25); v.co.x *= k; v.co.y *= k; v.co.z -= R.uniform(0, droop)
        bmesh.ops.translate(self.bm, vec=self.P((0, 0, z0 + h/2)), verts=res['verts'])
        return self._tag(res['verts'], m)
    def done(self):
        me = bpy.data.meshes.new(self.name)
        for v in self.bm.verts: v.co -= self.pivot
        self.bm.normal_update(); self.bm.to_mesh(me); self.bm.free()
        for m in self.mats: me.materials.append(mat(m))
        for poly in me.polygons: poly.use_smooth = self.smooth
        o = bpy.data.objects.new(self.name, me); self.coll.objects.link(o)
        if self.parent: o.parent = self.parent.obj; o.location = self.pivot - self.parent.pivot
        else: o.location = self.pivot
        self.obj = o
        return self

def model(name, x):
    """start a new model: its own collection, placed at x along the row"""
    global OFF
    OFF = Vector((x, 0, 0))
    c = bpy.data.collections.new(name); scene.collection.children.link(c); c['ox'] = x
    return c

def mirror(fn):
    for s in (1, -1): fn(s, 'L' if s > 0 else 'R')

# =====================================================================================
# GARY, THE WENDIGO: starved and far too tall, grey frostbitten skin stretched over bones, a deer skull for a face,
# huge antlers, arms that hang down past its knees, long claws, and eyes that glow in the dark.
# (same joints and part names as before, so all of Gary's moves still work)
# =====================================================================================
RW = random.Random(77)          # its own dice, so the other creatures come out exactly the same as before
C = model('gary', 0)
hips = Part(C, 'hips', (0, 0, 1.38))
hips.sphere((0, 0.03, 1.42), (0.15, 0.12, 0.11), 'wskin')
hips.sphere((0, 0.06, 1.38), (0.17, 0.1, 0.06), 'bone', 10, 5)                    # hip bones poking out
for i in range(10):                                                              # a ragged loincloth of old hide
    a = math.pi*(0.15 + 0.7*i/9)
    hips.cone((math.cos(a)*0.15, -math.sin(a)*0.1 + 0.02, 1.4), (math.cos(a)*0.2, -math.sin(a)*0.14, 1.02 + RW.uniform(-0.08, 0.08)), 0.045, 'hide', 4)
hips.done()
def gary_leg(s, n):
    th = Part(C, 'thigh.' + n, (s*0.15, 0, 1.34), hips)
    th.cyl((s*0.15, 0, 1.34), (s*0.15, -0.07, 0.76), 0.05, 0.03, 'wskin')            # thin as a broom handle
    th.sphere((s*0.155, -0.02, 1.1), (0.055, 0.05, 0.16), 'wskin', 8, 6)              # a little wasted muscle
    for i in range(3): th.cone((s*(0.17 + RW.uniform(-0.02, 0.03)), RW.uniform(-0.04, 0.05), 1.28 - i*0.12), (s*0.19, RW.uniform(0.0, 0.06), 1.0 - i*0.1), 0.025, 'hide', 4)
    th.done()
    kn = Part(C, 'knee.' + n, (s*0.15, -0.07, 0.76), th)
    kn.sphere((s*0.15, -0.075, 0.76), (0.055, 0.05, 0.05), 'bone', 8, 5)             # knobbly knee
    kn.cyl((s*0.15, -0.07, 0.76), (s*0.15, 0.13, 0.17), 0.03, 0.02, 'wskin')         # backward-bending shin, like a deer
    kn.cyl((s*0.15, 0.13, 0.17), (s*0.15, -0.04, 0.03), 0.02, 0.022, 'wdark')        # blackened, frostbitten feet
    for dx in (-0.04, 0.0, 0.04): kn.cone((s*0.15 + dx, -0.04, 0.035), (s*0.15 + dx*1.8, -0.3, 0.0), 0.016, 'claw', 5)
    kn.done()
mirror(gary_leg)
torso = Part(C, 'torso', (0, 0, 1.38), hips)
torso.cyl((0, 0.02, 1.42), (0, -0.03, 1.84), 0.1, 0.17, 'wskin')                  # a horribly thin waist, sucked in
torso.sphere((0, -0.02, 2.0), (0.24, 0.19, 0.31), 'wskin', 14, 9)                 # rib cage
for i in range(8):                                                               # every rib showing
    z = 1.76 + i*0.065; pts = []
    for k in range(11):
        a = math.pi*(0.1 + 0.8*k/10)
        pts.append((math.cos(a)*0.252, -math.sin(a)*0.2 - 0.02, z - abs(k - 5)*0.011))
    for k in range(10): torso.cyl(pts[k], pts[k + 1], 0.014, 0.014, 'bone', 5)
torso.cyl((0, -0.215, 1.78), (0, -0.215, 2.22), 0.02, 0.02, 'bone', 5)            # breastbone
for i in range(9): torso.sphere((0, 0.19 - i*0.004, 1.5 + i*0.09), (0.035, 0.04, 0.03), 'bone', 6, 4)   # spine knobs down the back
torso.sphere((0, 0.0, 2.25), (0.34, 0.19, 0.1), 'wskin', 12, 6)                    # bony hunched shoulders
for s in (1, -1): torso.sphere((s*0.3, -0.02, 2.27), (0.07, 0.07, 0.05), 'bone', 8, 5)   # shoulder blades poking up
for i in range(14):                                                              # strips of rotten hide hanging off its back and shoulders
    a = RW.uniform(0.15, 0.85)*math.pi + math.pi; zb = RW.uniform(2.0, 2.3)
    base = (math.cos(a)*0.3, -math.sin(a)*0.18 + 0.04, zb)
    torso.cone(base, (base[0]*1.1, base[1] + 0.06, zb - RW.uniform(0.3, 0.75)), RW.uniform(0.03, 0.05), 'hide' if i % 3 else 'wdark', 4)
for k in range(5):                                                               # old wounds and stains on the chest
    torso.sphere((RW.uniform(-0.15, 0.15), -0.205, RW.uniform(1.85, 2.15)), (0.03, 0.01, 0.025), 'blood', 6, 4)
torso.done()
def gary_arm(s, n):
    a = Part(C, 'arm.' + n, (s*0.31, -0.02, 2.22), torso)
    a.sphere((s*0.31, -0.02, 2.22), (0.06, 0.06, 0.06), 'bone', 8, 5)
    a.cyl((s*0.31, -0.02, 2.22), (s*0.37, 0.0, 1.55), 0.045, 0.03, 'wskin')          # stick-thin upper arm
    a.cone((s*0.34, 0.03, 2.1), (s*0.4, 0.08, 1.7), 0.03, 'hide', 4)
    a.done()
    f = Part(C, 'fore.' + n, (s*0.37, 0.0, 1.55), a)
    f.sphere((s*0.37, 0, 1.55), (0.045, 0.045, 0.045), 'bone', 8, 5)                # pointy elbow
    f.cyl((s*0.37, 0, 1.55), (s*0.4, -0.06, 0.66), 0.033, 0.026, 'wskin')            # forearm, much longer than a person's
    f.cyl((s*0.395, -0.05, 0.86), (s*0.4, -0.06, 0.66), 0.03, 0.03, 'wdark')        # hands black with frostbite
    f.sphere((s*0.4, -0.07, 0.62), (0.05, 0.035, 0.07), 'wdark', 8, 6)
    for k, dx in enumerate((-0.035, -0.012, 0.012, 0.035)):                         # long bony fingers ending in hooked claws
        top = (s*(0.4 + dx), -0.08, 0.57)
        mid = (s*(0.4 + dx*1.6), -0.12, 0.38 + abs(dx))
        f.cyl(top, mid, 0.011, 0.008, 'wdark', 5)
        f.cone(mid, (s*(0.4 + dx*2), -0.22, 0.16 + abs(dx)*2), 0.009, 'claw', 5)
    f.done()
mirror(gary_arm)
head = Part(C, 'head', (0, -0.12, 2.38), torso)
head.cyl((0, -0.04, 2.3), (0, -0.2, 2.5), 0.05, 0.045, 'wskin')                    # long thin neck
for i in range(3): head.sphere((0, -0.03 - i*0.07, 2.33 + i*0.07), (0.03, 0.03, 0.03), 'bone', 6, 4)
head.sphere((0, -0.28, 2.56), (0.12, 0.17, 0.12), 'bone', 12, 8)                  # deer skull
head.cyl((0, -0.38, 2.55), (0, -0.68, 2.47), 0.085, 0.032, 'bone', 10)            # long snout
head.sphere((0, -0.33, 2.64), (0.115, 0.06, 0.035), 'bone', 10, 5)                # brow ridge
head.sphere((0, -0.5, 2.535), (0.05, 0.12, 0.012), 'crack', 6, 4)                 # a crack down the snout
for s in (1, -1):
    head.sphere((s*0.07, -0.37, 2.585), (0.046, 0.032, 0.044), 'socket', 8, 6)    # deep black eye sockets...
    head.sphere((s*0.072, -0.392, 2.585), (0.022, 0.014, 0.022), 'weye', 8, 6)   # ...with cold glowing eyes deep inside
    head.sphere((s*0.02, -0.68, 2.5), (0.012, 0.012, 0.012), 'socket', 6, 4)     # nostrils
    for i in range(6): head.cone((s*0.042, -0.4 - i*0.045, 2.49 - i*0.006), (s*0.044, -0.41 - i*0.045, 2.42 - i*0.006), 0.011, 'tooth', 4)   # long fangs
    head.sphere((s*0.045, -0.5, 2.47), (0.02, 0.1, 0.012), 'blood', 6, 4)        # blood round the mouth
    # huge antlers like dead branches, lots of points
    b0, b1, b2, b3, b4 = (s*0.07, -0.25, 2.66), (s*0.26, -0.17, 2.98), (s*0.45, -0.05, 3.25), (s*0.5, 0.06, 3.5), (s*0.44, 0.14, 3.68)
    head.chain([b0, b1, b2, b3, b4], 0.034, 0.01, 'antler', 6)
    head.chain([b1, (s*0.2, -0.38, 3.14), (s*0.24, -0.48, 3.28)], 0.02, 0.007, 'antler', 5)
    head.chain([b2, (s*0.66, -0.18, 3.36), (s*0.78, -0.22, 3.5)], 0.018, 0.006, 'antler', 5)
    head.chain([b2, (s*0.55, 0.16, 3.42), (s*0.6, 0.22, 3.55)], 0.016, 0.006, 'antler', 5)
    head.chain([b3, (s*0.68, 0.02, 3.66)], 0.014, 0.005, 'antler', 5)
    head.chain([b3, (s*0.36, -0.1, 3.72)], 0.013, 0.005, 'antler', 5)
    for k in range(3):                                                           # rags of velvet and moss caught on them
        p = (s*RW.uniform(0.28, 0.5), RW.uniform(-0.15, 0.05), RW.uniform(3.0, 3.4))
        head.cone(p, (p[0], p[1] + 0.02, p[2] - RW.uniform(0.15, 0.3)), 0.015, 'hide', 4)
head.done()
jaw = Part(C, 'jaw', (0, -0.3, 2.5), head)
jaw.cyl((0, -0.32, 2.49), (0, -0.62, 2.42), 0.06, 0.026, 'bone', 8)
for s in (1, -1):
    for i in range(6): jaw.cone((s*0.037, -0.4 - i*0.045, 2.49), (s*0.038, -0.41 - i*0.045, 2.56), 0.01, 'tooth', 4)
jaw.sphere((0, -0.45, 2.47), (0.035, 0.1, 0.01), 'blood', 6, 4)
jaw.done()

# =====================================================================================
# KEVIN: a moth the size of a door. The pattern on his wings looks like a screaming face
# =====================================================================================
C = model('kevin', 4)
body = Part(C, 'body', (0, 0, 0))
body.sphere((0, 0.4, 0), (0.19, 0.46, 0.17), 'mothfur', 12, 9)
for i in range(5): body.sphere((0, 0.15 + i*0.13, 0.01), (0.2 - i*0.02, 0.03, 0.18 - i*0.02), 'mothdark', 12, 4)
body.sphere((0, -0.08, 0.02), (0.22, 0.22, 0.2), 'mothfur', 12, 8)
for i in range(30):
    a = R.uniform(0, 2*math.pi); y = R.uniform(-0.25, 0.1)
    p = (math.cos(a)*0.2, y, math.sin(a)*0.18 + 0.02)
    body.cone(p, (p[0]*1.6, y + R.uniform(-0.05, 0.05), p[2]*1.6), 0.03, 'mothfur', 4)
body.sphere((0, -0.33, 0.0), (0.14, 0.13, 0.13), 'mothfur', 10, 7)
for s in (1, -1):
    body.sphere((s*0.1, -0.4, 0.03), (0.08, 0.07, 0.08), 'redeye', 10, 8)        # huge glowing red eyes
    body.cyl((s*0.05, -0.43, 0.1), (s*0.3, -0.85, 0.38), 0.012, 0.006, 'mothdark', 5)  # feathery antennae
    for k in range(7):
        t = (k + 1)/8; b = (s*(0.05 + 0.25*t), -0.43 - 0.42*t, 0.1 + 0.28*t)
        body.cyl(b, (b[0] + s*0.07, b[1] + 0.04, b[2] + 0.03), 0.005, 0.002, 'mothdark', 3)
        body.cyl(b, (b[0] - s*0.03, b[1] + 0.06, b[2] - 0.05), 0.005, 0.002, 'mothdark', 3)
    for k, y in enumerate((-0.2, -0.08, 0.04)):                                    # six dangling legs
        knee = (s*0.28, y - 0.05, -0.16); foot = (s*0.34, y - 0.12, -0.42)
        body.cyl((s*0.12, y, -0.08), knee, 0.016, 0.012, 'mothdark', 5)
        body.cyl(knee, foot, 0.012, 0.005, 'mothdark', 5)
body.done()
def kevin_wing(s, n, fore):
    name = ('wing%s1' if fore else 'wing%s2') % n
    pv = (s*0.16, -0.12 if fore else 0.15, 0.05)
    w = Part(C, name, pv, body, smooth=False)
    if fore:
        out = [(0.0, -0.22), (0.35, -0.42), (0.8, -0.48), (1.25, -0.38), (1.42, -0.18), (1.3, 0.08), (0.9, 0.22), (0.45, 0.22), (0.05, 0.12)]
    else:
        out = [(0.0, -0.05), (0.3, -0.12), (0.7, -0.05), (0.92, 0.2), (0.8, 0.55), (0.45, 0.7), (0.12, 0.45), (0.0, 0.2)]
    P = lambda x, y: (pv[0] + s*x, pv[1] + y)
    pts = [P(x, y) for x, y in out]
    if s < 0: pts.reverse()
    w.flat(pts, pv[2], 'wing')
    for lift in (0.004, -0.004):
        # dark wing edge
        w.flat([P(x*0.97, y*0.97) for x, y in out[1:5]] + [P(x*0.88, y*0.88) for x, y in reversed(out[1:5])] if s > 0 else
               list(reversed([P(x*0.97, y*0.97) for x, y in out[1:5]] + [P(x*0.88, y*0.88) for x, y in reversed(out[1:5])])), pv[2], 'wingdark', lift)
        if fore:   # the eye of the "face": a dark ring, a pale iris and a glowing pupil
            c = P(0.78, -0.12)
            w.disc(c, 0.2, pv[2], 'wingdark', 18, lift*1.0)
            w.disc(c, 0.13, pv[2], 'wingeye', 18, lift*1.5)
            w.disc((c[0] - s*0.02, c[1] + 0.01), 0.055, pv[2], 'redeye', 14, lift*2.0)
            for k in range(4):   # veins
                a = P(0.1, 0.0); b = P(1.2 - k*0.12, -0.35 + k*0.15)
                d = Vector((b[0] - a[0], b[1] - a[1], 0)).normalized(); nrm = Vector((-d.y, d.x, 0))*0.008
                w.flat([(a[0] + nrm.x, a[1] + nrm.y), (b[0] + nrm.x, b[1] + nrm.y), (b[0] - nrm.x, b[1] - nrm.y), (a[0] - nrm.x, a[1] - nrm.y)] if s > 0 else
                       [(a[0] - nrm.x, a[1] - nrm.y), (b[0] - nrm.x, b[1] - nrm.y), (b[0] + nrm.x, b[1] + nrm.y), (a[0] + nrm.x, a[1] + nrm.y)], pv[2], 'wingdark', lift*0.5)
        else:      # the "mouth": a dark, gaping oval on the hind wing
            w.disc(P(0.48, 0.3), 0.18, pv[2], 'wingdark', 18, lift, sy=1.4)
            w.disc(P(0.48, 0.3), 0.1, pv[2], 'mothdark', 14, lift*1.5, sy=1.6)
    w.done()
mirror(lambda s, n: kevin_wing(s, n, True))
mirror(lambda s, n: kevin_wing(s, n, False))

# =====================================================================================
# THE LAKE THING: a long wet neck, a pale horse skull, a jaw that hangs open
# =====================================================================================
C = model('lake', 8)
neck = Part(C, 'neck', (0, 0, 0))
spine = [(0, 0.38, -0.7), (0, 0.32, 0.2), (0, 0.18, 1.0), (0, -0.02, 1.7), (0, -0.26, 2.28), (0, -0.42, 2.62)]
neck.chain(spine, 0.32, 0.13, 'lakeskin', 12)
for i in range(1, len(spine)):
    a, b = Vector(spine[i - 1]), Vector(spine[i])
    for k in range(3):
        p = a.lerp(b, k/3)
        neck.cone((p.x, p.y + 0.16, p.z), (p.x, p.y + 0.34, p.z + 0.12), 0.05, 'lakeskin', 5)   # spines down its back
        neck.sphere((p.x, p.y - 0.1, p.z), (0.12, 0.08, 0.14), 'lakebelly', 8, 5)
for i in range(14):   # weed and slime hanging off it
    p = Vector(spine[R.randrange(1, 5)]) + Vector((R.uniform(-0.15, 0.15), R.uniform(0.0, 0.15), 0))
    neck.cone(p, p + Vector((R.uniform(-0.05, 0.05), R.uniform(0.0, 0.1), -R.uniform(0.4, 0.9))), 0.03, 'weed', 4)
neck.done()
lhead = Part(C, 'head', (0, -0.42, 2.62), neck)
lhead.sphere((0, -0.66, 2.7), (0.15, 0.3, 0.15), 'lakebone', 14, 9)
lhead.cyl((0, -0.85, 2.68), (0, -1.12, 2.6), 0.11, 0.06, 'lakebone', 10)
lhead.sphere((0, -0.7, 2.81), (0.13, 0.12, 0.05), 'lakeskin', 10, 5)                     # wet skin draped over the skull
for s in (1, -1):
    lhead.sphere((s*0.1, -0.67, 2.77), (0.06, 0.05, 0.055), 'socket', 10, 7)
    lhead.sphere((s*0.105, -0.705, 2.765), (0.014, 0.01, 0.014), 'paleeye', 8, 6)        # tiny pale pupils in black sockets
    lhead.cone((s*0.09, -0.5, 2.82), (s*0.2, -0.3, 2.98), 0.04, 'lakeskin', 5)            # ears, or fins
    for i in range(6): lhead.cone((s*0.06, -0.8 - i*0.05, 2.62), (s*0.062, -0.81 - i*0.05, 2.56), 0.012, 'tooth', 4)
    for i in range(3): lhead.cone((s*0.08, -0.6 - i*0.08, 2.62), (s*0.1, -0.58 - i*0.08, 2.2 - i*0.1), 0.02, 'weed', 4)
lhead.done()
ljaw = Part(C, 'jaw', (0, -0.6, 2.6), lhead)
ljaw.cyl((0, -0.62, 2.6), (0, -1.06, 2.56), 0.08, 0.04, 'lakebone', 9)
for s in (1, -1):
    for i in range(7): ljaw.cone((s*0.05, -0.68 - i*0.05, 2.62), (s*0.052, -0.69 - i*0.05, 2.69), 0.011, 'tooth', 4)
ljaw.done()

# =====================================================================================
# PEEPER: a thin crouching thing with huge eyes
# =====================================================================================
C = model('peeper', 11)
pp = Part(C, 'peeper', (0, 0, 0))
pp.sphere((0, 0.02, 0.24), (0.14, 0.12, 0.2), 'peepskin', 10, 7)
pp.sphere((0, -0.06, 0.48), (0.15, 0.13, 0.12), 'peepskin', 10, 7)
for s in (1, -1):
    pp.sphere((s*0.065, -0.17, 0.5), (0.048, 0.03, 0.048), 'peepeye', 10, 7)
    pp.cone((s*0.08, -0.02, 0.56), (s*0.3, 0.05, 0.8), 0.04, 'peepskin', 5)             # long ears
    pp.cyl((s*0.12, -0.05, 0.36), (s*0.16, -0.18, 0.02), 0.022, 0.012, 'peepskin', 5)   # thin arms on the ground
    for dx in (-0.025, 0, 0.025): pp.cone((s*0.16 + dx, -0.18, 0.02), (s*0.16 + dx*2, -0.3, 0.0), 0.007, 'peepskin', 4)
    pp.cyl((s*0.1, 0.05, 0.1), (s*0.14, -0.05, 0.0), 0.03, 0.015, 'peepskin', 5)
pp.done()

# =====================================================================================
# TREES, BUSHES, ROCKS
# =====================================================================================
def pine(name, x, layers, top, r0, darker=False):
    C = model(name, x)
    t = Part(C, name, (0, 0, 0), smooth=False)
    t.cyl((0, 0, 0), (0, 0, top), 0.3, 0.1, 'bark', 7)
    for i in range(layers):
        k = i/(layers - 1)
        t.jag_cone(1.4 + k*(top - 3.2), 2.6 - k*0.9, r0*(1 - k*0.78), 'needles', 11, 0.45 - k*0.2)
    t.done()
pine('pine', 14, 5, 9.5, 2.6)
pine('pine_tall', 20, 7, 12.0, 2.1)
C = model('deadtree', 26)
t = Part(C, 'deadtree', (0, 0, 0), smooth=False)
t.chain([(0, 0, 0), (0.05, 0, 2.5), (-0.05, 0.05, 5), (0.1, 0, 7)], 0.26, 0.05, 'deadbark', 7)
for i in range(8):
    z = R.uniform(1.8, 6); a = R.uniform(0, 2*math.pi); L = R.uniform(1.0, 2.2)
    p0 = (math.cos(a)*0.08, math.sin(a)*0.08, z); p1 = (math.cos(a)*L*0.6, math.sin(a)*L*0.6, z + L*0.35); p2 = (math.cos(a + 0.4)*L, math.sin(a + 0.4)*L, z + L*0.6)
    t.chain([p0, p1, p2], 0.07, 0.01, 'deadbark', 5)
t.done()
C = model('bush', 30)
t = Part(C, 'bush', (0, 0, 0), smooth=False)
for i in range(6): t.ico((R.uniform(-0.5, 0.5), R.uniform(-0.5, 0.5), R.uniform(0.3, 0.7)), (R.uniform(0.4, 0.7),)*3, 'bush', 1, 0.15)
t.done()
C = model('rock', 33)
t = Part(C, 'rock', (0, 0, 0), smooth=False); t.ico((0, 0, 0.15), (0.6, 0.5, 0.38), 'rock', 1, 0.22); t.done()

# =====================================================================================
# PROPS: trail camera, tent, campfire, cooler
# =====================================================================================
C = model('trailcam', 36)
t = Part(C, 'trailcam', (0, 0, 0), smooth=False)
t.box((0, 0, 0), (0.16, 0.09, 0.24), 'camo'); t.box((0, -0.046, 0), (0.135, 0.004, 0.2), 'camodark')
t.box((0, 0.03, 0.13), (0.12, 0.05, 0.03), 'camo')                                # rain hood
t.cyl((0, -0.045, -0.02), (0, -0.062, -0.02), 0.028, 0.026, 'lens', 14)
t.box((0, -0.05, 0.07), (0.1, 0.006, 0.05), 'ir')
t.sphere((0.05, -0.05, -0.085), (0.009, 0.006, 0.009), 'led', 6, 4)
t.box((0.085, 0, -0.03), (0.012, 0.05, 0.06), 'camodark')                         # latch
t.done()
C = model('tent', 39)
t = Part(C, 'tent', (0, 0, 0), smooth=False)
bm = t.bm
H, Wd, L = 1.6, 1.5, 2.2
v = [bm.verts.new(t.P(p)) for p in [(-Wd, -L/2, 0), (Wd, -L/2, 0), (0, -L/2, H), (-Wd, L/2, 0), (Wd, L/2, 0), (0, L/2, H)]]
for f in [(v[0], v[2], v[5], v[3]), (v[1], v[4], v[5], v[2]), (v[3], v[5], v[4]), (v[0], v[1], v[2])]:
    face = bm.faces.new(f)
t.mats.append('tent')
t.cyl((0, -L/2 - 0.1, 0), (0, -L/2 - 0.1, H + 0.15), 0.02, 0.02, 'pole', 6)
t.cyl((0, L/2 + 0.1, 0), (0, L/2 + 0.1, H + 0.15), 0.02, 0.02, 'pole', 6)
t.box((0, -L/2 - 0.01, 0.5), (0.9, 0.01, 1.0), 'tentdark')                         # the dark doorway
for s in (1, -1):
    t.cyl((s*Wd*0.6, -L/2 - 0.6, 0), (0, -L/2 - 0.1, H), 0.004, 0.004, 'pole', 3)  # guy lines
t.done()
C = model('campfire', 43)
t = Part(C, 'campfire', (0, 0, 0), smooth=False)
for i in range(10):
    a = i/10*2*math.pi; t.ico((math.cos(a)*0.62, math.sin(a)*0.62, 0.09), (0.16, 0.13, 0.11), 'stone', 1, 0.2)
for i in range(4):
    a = i/4*2*math.pi + 0.3; t.cyl((math.cos(a)*0.55, math.sin(a)*0.55, 0.05), (math.cos(a)*0.05, math.sin(a)*0.05, 0.4), 0.06, 0.045, 'log', 7)
for i in range(8): t.ico((R.uniform(-0.2, 0.2), R.uniform(-0.2, 0.2), 0.04), (0.06,)*3, 'ember', 0, 0.3)
t.done()
C = model('cooler', 46)
t = Part(C, 'cooler', (0, 0, 0), smooth=False)
t.box((0, 0, 0.2), (0.7, 0.42, 0.4), 'cooler'); t.box((0, 0, 0.43), (0.72, 0.44, 0.06), 'coolerlid'); t.done()

# =====================================================================================
# PLAYER: a hunter in a big parka (the game paints the coat each player's colour)
# =====================================================================================
C = model('player', 49)
pb = Part(C, 'body', (0, 0, 0.88))
pb.cyl((0, 0, 0.82), (0, 0, 1.45), 0.25, 0.22, 'coat', 12)
pb.sphere((0, 0, 1.45), (0.22, 0.2, 0.08), 'coat', 12, 6)
pb.cyl((0, 0, 0.8), (0, 0, 0.88), 0.255, 0.255, 'coatdark', 12)                  # hem
pb.box((0, -0.24, 1.15), (0.02, 0.01, 0.55), 'coatdark')                          # zip
pb.box((0, 0.26, 1.15), (0.32, 0.16, 0.42), 'pack'); pb.box((0, 0.27, 1.42), (0.3, 0.17, 0.12), 'pack')
pb.cyl((0, 0, 1.47), (0, 0, 1.55), 0.13, 0.12, 'scarf', 12)
pb.done()
ph = Part(C, 'head', (0, 0, 1.52), pb)
ph.sphere((0, -0.02, 1.64), (0.115, 0.12, 0.125), 'skinp', 12, 8)
ph.sphere((0, 0.01, 1.68), (0.155, 0.16, 0.16), 'coat', 12, 8)                     # hood
ph.cyl((0, -0.1, 1.64), (0, -0.13, 1.64), 0.15, 0.15, 'furtrim', 14, False)        # fur trim around the face
for s in (1, -1): ph.sphere((s*0.04, -0.12, 1.66), (0.012, 0.006, 0.012), 'socket', 6, 4)
ph.done()
def p_arm(s, n):
    a = Part(C, 'arm.' + n, (s*0.27, 0, 1.4), pb)
    a.cyl((s*0.27, 0, 1.4), (s*0.31, -0.02, 0.98), 0.075, 0.06, 'coat', 8)
    a.sphere((s*0.31, -0.03, 0.94), (0.05, 0.05, 0.06), 'glove', 8, 5)
    a.done()
def p_leg(s, n):
    l = Part(C, 'leg.' + n, (s*0.1, 0, 0.84), pb)
    l.cyl((s*0.1, 0, 0.84), (s*0.1, 0, 0.12), 0.085, 0.07, 'pants', 8)
    l.box((s*0.1, -0.04, 0.06), (0.11, 0.24, 0.12), 'boot')
    l.done()
mirror(p_arm); mirror(p_leg)

# =====================================================================================
# PINE HOLLOW (the town you start in) and landmarks out in the woods
# "anchor.*" empties mark spots the game uses: where to paint a sign, where a light goes.
# =====================================================================================
COLORS.update({
    'siding': ('#4e6460', 0), 'siding2': ('#7a6a52', 0), 'siding3': ('#6a5a4a', 0), 'roofdark': ('#25272b', 0), 'roofred': ('#5e2620', 0),
    'window_lit': ('#ffc77a', 2), 'windowdark': ('#0c0f13', 0), 'door': ('#3a2a20', 0), 'awning': ('#a33a2a', 0), 'awningw': ('#e3d8bf', 0),
    'canopy': ('#d2cec6', 0), 'redband': ('#b2302a', 0), 'pump': ('#bfc3c7', 0), 'signboard': ('#2a2520', 0), 'wood': ('#5a4330', 0),
    'neon': ('#ff4f9a', 3), 'lamp': ('#ffd9a0', 3), 'metal': ('#4e5258', 0), 'tank': ('#8e979c', 0), 'rust': ('#6a3a22', 0),
    'glassdark': ('#0a0d11', 0), 'stone2': ('#5e6064', 0), 'rock2': ('#47494d', 0), 'redlight': ('#ff2010', 3), 'logwall': ('#4a3424', 0),
    'brick': ('#5e3428', 0), 'asphalt': ('#1d1f22', 0), 'paint': ('#d8cf9c', 0), 'grass2': ('#26311d', 0),
})
def anchor(coll, name, pos, size=(1, 1, 1)):
    e = bpy.data.objects.new('anchor.' + name, None); coll.objects.link(e)
    e.location = Vector(pos) + OFF; e.scale = size; e.empty_display_type = 'CUBE'; e.empty_display_size = 0.5
    return e

def house_box(t, w, d, h, wall, y0=0.0, x0=0.0):
    t.box((x0, y0, h/2), (w, d, h), wall)
def gable(t, w, d, z, h, m, over=0.3, x0=0.0, y0=0.0):
    """a pitched roof running along X"""
    bm = t.bm; W, D = w/2 + over, d/2 + over
    v = [bm.verts.new(t.P(p)) for p in [(x0 - W, y0 - D, z), (x0 + W, y0 - D, z), (x0 + W, y0, z + h), (x0 - W, y0, z + h),
                                        (x0 - W, y0 + D, z), (x0 + W, y0 + D, z)]]
    fs = [bm.faces.new(f) for f in [(v[0], v[1], v[2], v[3]), (v[3], v[2], v[5], v[4]), (v[0], v[3], v[4]), (v[1], v[5], v[2])]]
    if m not in t.mats: t.mats.append(m)
    for f in fs: f.material_index = t.mats.index(m)
    # the triangular gable ends
    for sx in (-1, 1):
        e = [bm.verts.new(t.P(p)) for p in [(x0 + sx*w/2, y0 - d/2, z), (x0 + sx*w/2, y0 + d/2, z), (x0 + sx*w/2, y0, z + h)]]
        f = bm.faces.new(e if sx > 0 else list(reversed(e))); f.material_index = t.mats.index(m)
def windows(t, xs, y, z, w, h, lit=True):
    for x in xs:
        t.box((x, y, z), (w, 0.06, h), 'window_lit' if lit else 'windowdark')
        t.box((x, y - 0.01, z - h/2 - 0.05), (w + 0.12, 0.1, 0.06), 'wood')

# the diner (front faces -Y, which the game turns toward the street)
C = model('diner', 0); C['ox'] = 0
OFF = Vector((0, 30, 0)); C['ox'] = 0; C['oy'] = 30
t = Part(C, 'diner', (0, 0, 0), smooth=False)
house_box(t, 12, 7, 4, 'siding')
t.box((0, 0, 4.1), (12.3, 7.3, 0.2), 'roofdark')
t.box((0, -3.56, 1.5), (11.2, 0.05, 1.6), 'window_lit')                            # big front windows
for x in (-5.6, -2.8, 0, 2.8, 5.6): t.box((x, -3.58, 1.5), (0.12, 0.08, 1.7), 'siding')
t.box((4.4, -3.6, 1.1), (1.1, 0.1, 2.2), 'door'); t.box((4.4, -3.62, 1.6), (0.7, 0.05, 0.6), 'window_lit')
for i in range(10): t.box((-5.4 + i*1.2, -4.2, 2.65), (1.2, 1.3, 0.06), 'awning' if i % 2 else 'awningw')   # striped awning
t.box((0, -3.4, 4.9), (7, 0.2, 1.4), 'signboard'); t.box((-3, -3.3, 4.3), (0.1, 0.1, 0.6), 'metal'); t.box((3, -3.3, 4.3), (0.1, 0.1, 0.6), 'metal')
t.box((4, 2, 4.6), (0.8, 0.8, 1.2), 'metal')                                     # kitchen vent
t.done()
anchor(C, 'sign:THE BLURRY BEAN|DINER · OPEN LATE', (0, -3.52, 4.9), (6.6, 1, 1.2))
anchor(C, 'light', (0, -5, 3))

# gas station
C = model('gas', 0); OFF = Vector((16, 30, 0)); C['ox'] = 16; C['oy'] = 30
t = Part(C, 'gas', (0, 0, 0), smooth=False)
for x, y in ((-4, -2.5), (4, -2.5), (-4, 2.5), (4, 2.5)): t.cyl((x, y, 0), (x, y, 4.4), 0.15, 0.15, 'canopy', 8)
t.box((0, 0, 4.6), (10, 6.6, 0.5), 'canopy'); t.box((0, 0, 4.45), (10.05, 6.65, 0.18), 'redband')
t.box((0, 0, 4.33), (9.6, 6.2, 0.04), 'lamp')                                     # lights under the canopy
for x in (-2, 2):
    t.box((x, 0, 0.1), (1.6, 0.9, 0.2), 'stone2'); t.box((x, 0, 0.95), (0.7, 0.45, 1.5), 'pump'); t.box((x, -0.24, 1.3), (0.4, 0.03, 0.3), 'window_lit')
    t.cyl((x + 0.37, 0, 1.1), (x + 0.45, -0.2, 0.6), 0.03, 0.03, 'roofdark', 5)
house_box(t, 4.5, 4, 3.2, 'siding2', 6.5, 0)
t.box((0, 4.48, 1.4), (3.2, 0.05, 1.2), 'window_lit'); t.box((0, 6.5, 3.3), (4.8, 4.3, 0.2), 'roofdark')
t.cyl((-6.5, -2, 0), (-6.5, -2, 6), 0.12, 0.12, 'metal', 6); t.box((-6.5, -2, 6.6), (2.2, 0.25, 1.4), 'signboard')
t.done()
anchor(C, 'sign:GAS · 2.99|"LAST GAS FOR 40 MI"', (-6.5, -2.14, 6.6), (2.0, 1, 1.2))
anchor(C, 'light', (0, 0, 4))

# general store: two floors, red roof, a porch
C = model('store', 0); OFF = Vector((32, 30, 0)); C['ox'] = 32; C['oy'] = 30
t = Part(C, 'store', (0, 0, 0), smooth=False)
house_box(t, 10, 8, 6, 'siding3')
gable(t, 10, 8, 6, 2.6, 'roofred')
windows(t, (-3, 3), -4.02, 1.6, 1.6, 1.3); windows(t, (-3, 0, 3), -4.02, 4.3, 1.1, 1.1, lit=False)
t.box((0, -4.05, 1.2), (1.3, 0.1, 2.4), 'door')
t.box((0, -5, 0.15), (10, 2, 0.3), 'wood'); t.box((0, -5, 3.0), (10.4, 2.2, 0.15), 'roofred')
for x in (-4.8, -1.6, 1.6, 4.8): t.cyl((x, -5.9, 0.3), (x, -5.9, 3.0), 0.08, 0.08, 'wood', 6)
t.box((0, -4.1, 3.5), (6, 0.15, 0.9), 'signboard')
t.done()
anchor(C, 'sign:PINE HOLLOW SUPPLY|bait · batteries · socks', (0, -4.2, 3.5), (5.6, 1, 0.8))
anchor(C, 'light', (0, -6, 2.5))

# motel
C = model('motel', 0); OFF = Vector((0, 48, 0)); C['ox'] = 0; C['oy'] = 48
t = Part(C, 'motel', (0, 0, 0), smooth=False)
house_box(t, 18, 6, 3.2, 'brick')
t.box((0, 0, 3.3), (18.4, 6.4, 0.2), 'roofdark'); t.box((0, -3.8, 3.0), (18.4, 1.8, 0.12), 'roofdark')
for i in range(6):
    x = -7.5 + i*3
    t.box((x - 0.6, -3.03, 1.05), (0.9, 0.08, 2.1), 'door')
    t.box((x + 0.6, -3.03, 1.6), (1.0, 0.06, 0.9), 'window_lit' if i in (1, 4) else 'windowdark')
for x in (-9, -3, 3, 9): t.cyl((x, -4.6, 0), (x, -4.6, 3.0), 0.08, 0.08, 'metal', 6)
t.cyl((10.5, -4, 0), (10.5, -4, 5), 0.1, 0.1, 'metal', 6); t.box((10.5, -4, 5.4), (2.6, 0.3, 1.0), 'signboard')
t.box((10.5, -4.17, 4.6), (1.6, 0.04, 0.4), 'neon')
t.done()
anchor(C, 'sign:MOTEL|VACANCY (always)', (10.5, -4.18, 5.4), (2.4, 1, 0.9))

# the team's HQ: a barn-like garage
C = model('hq', 0); OFF = Vector((18, 48, 0)); C['ox'] = 18; C['oy'] = 48
t = Part(C, 'hq', (0, 0, 0), smooth=False)
house_box(t, 9, 9, 4.5, 'roofred')
gable(t, 9, 9, 4.5, 3, 'roofdark', 0.4)
t.box((0, -4.53, 1.8), (5, 0.08, 3.6), 'door')
for z in (0.6, 1.4, 2.2, 3.0): t.box((0, -4.58, z), (5.02, 0.04, 0.05), 'wood')
t.box((0, -4.6, 5.3), (4, 0.12, 0.8), 'signboard')
windows(t, (-3.2, 3.2), -4.52, 2.6, 0.8, 0.8)
t.done()
anchor(C, 'sign:VAN HELSING HQ|paranormal photography', (0, -4.68, 5.3), (3.8, 1, 0.7))

# water tower
C = model('watertower', 0); OFF = Vector((36, 48, 0)); C['ox'] = 36; C['oy'] = 48
t = Part(C, 'watertower', (0, 0, 0), smooth=False)
for a in range(4):
    ang = a*math.pi/2 + math.pi/4
    t.cyl((math.cos(ang)*3, math.sin(ang)*3, 0), (math.cos(ang)*2, math.sin(ang)*2, 12), 0.14, 0.12, 'metal', 6)
    ang2 = ang + math.pi/2
    for z in (3, 7): t.cyl((math.cos(ang)*(3 - z/12), math.sin(ang)*(3 - z/12), z), (math.cos(ang2)*(3 - (z + 2.5)/12), math.sin(ang2)*(3 - (z + 2.5)/12), z + 2.5), 0.05, 0.05, 'metal', 4)
t.cyl((0, 0, 12), (0, 0, 16), 3.2, 3.2, 'tank', 18); t.cone((0, 0, 16), (0, 0, 17.6), 3.4, 'tank', 18)
t.cyl((0, 0, 13.4), (0, 0, 14.6), 3.22, 3.22, 'paint', 18)
t.done()
anchor(C, 'sign:PINE HOLLOW', (0, -3.25, 14), (5, 1, 1.0))
anchor(C, 'redlight', (0, 0, 17.8))

# street lamp, bench, payphone, notice board
C = model('streetlamp', 0); OFF = Vector((44, 30, 0)); C['ox'] = 44; C['oy'] = 30
t = Part(C, 'streetlamp', (0, 0, 0), smooth=False)
t.cyl((0, 0, 0), (0, 0, 4.6), 0.07, 0.05, 'metal', 6); t.cyl((0, 0, 4.6), (0, -0.9, 4.75), 0.04, 0.04, 'metal', 5)
t.box((0, -0.95, 4.65), (0.35, 0.35, 0.15), 'metal'); t.box((0, -0.95, 4.55), (0.25, 0.25, 0.05), 'lamp')
t.done()
anchor(C, 'light', (0, -0.95, 4.3))
C = model('bench', 0); OFF = Vector((47, 30, 0)); C['ox'] = 47; C['oy'] = 30
t = Part(C, 'bench', (0, 0, 0), smooth=False)
for x in (-0.8, 0.8): t.box((x, 0, 0.22), (0.08, 0.45, 0.44), 'metal')
t.box((0, 0, 0.46), (1.8, 0.45, 0.05), 'wood'); t.box((0, 0.22, 0.75), (1.8, 0.05, 0.4), 'wood'); t.done()
C = model('payphone', 0); OFF = Vector((50, 30, 0)); C['ox'] = 50; C['oy'] = 30
t = Part(C, 'payphone', (0, 0, 0), smooth=False)
t.box((0, 0, 1.1), (0.9, 0.9, 2.2), 'glassdark'); t.box((0, 0, 2.25), (1.0, 1.0, 0.12), 'redband')
t.box((0, 0.3, 1.3), (0.35, 0.15, 0.5), 'metal'); t.box((0, -0.46, 1.2), (0.7, 0.02, 1.8), 'window_lit'); t.done()
C = model('noticeboard', 0); OFF = Vector((53, 30, 0)); C['ox'] = 53; C['oy'] = 30
t = Part(C, 'noticeboard', (0, 0, 0), smooth=False)
for x in (-0.9, 0.9): t.cyl((x, 0, 0), (x, 0, 2.2), 0.06, 0.06, 'wood', 6)
t.box((0, 0, 1.5), (2.0, 0.08, 1.2), 'wood'); t.box((0, 0, 2.2), (2.3, 0.4, 0.1), 'roofred'); t.done()
anchor(C, 'flyers', (0, -0.05, 1.5), (1.8, 1, 1.0))

# out in the woods: an old cabin, a radio tower, a fire lookout, an old car, a little graveyard, a mine
C = model('cabin', 0); OFF = Vector((60, 30, 0)); C['ox'] = 60; C['oy'] = 30
t = Part(C, 'cabin', (0, 0, 0), smooth=False)
for z in range(10): t.cyl((-3.2, -2.5 + 0, 0.15 + z*0.3), (3.2, -2.5, 0.15 + z*0.3), 0.16, 0.16, 'logwall', 7); t.cyl((-3.2, 2.5, 0.15 + z*0.3), (3.2, 2.5, 0.15 + z*0.3), 0.16, 0.16, 'logwall', 7)
for z in range(10): t.cyl((-3.0, -2.6, 0.3 + z*0.3), (-3.0, 2.6, 0.3 + z*0.3), 0.16, 0.16, 'logwall', 7); t.cyl((3.0, -2.6, 0.3 + z*0.3), (3.0, 2.6, 0.3 + z*0.3), 0.16, 0.16, 'logwall', 7)
gable(t, 6.4, 5.4, 3.1, 2.0, 'roofdark', 0.4)
t.box((-1.6, -2.68, 1.6), (1.0, 0.06, 0.8), 'windowdark'); t.box((1.2, -2.68, 1.1), (1.0, 0.08, 2.0), 'door')
t.box((0, -3.6, 0.1), (6, 1.6, 0.2), 'wood'); t.cyl((2.4, -2.9, 0), (2.6, -2.9, 0.9), 0.04, 0.04, 'wood', 4)
t.box((0.4, 0.6, 5.0), (0.6, 0.6, 1.6), 'stone2')                                 # chimney
t.done()
C = model('radiotower', 0); OFF = Vector((68, 30, 0)); C['ox'] = 68; C['oy'] = 30
t = Part(C, 'radiotower', (0, 0, 0), smooth=False)
pts = [(-1.2, -1.2), (1.2, -1.2), (1.2, 1.2), (-1.2, 1.2)]
for (x, y) in pts: t.cyl((x, y, 0), (x*0.15, y*0.15, 32), 0.08, 0.05, 'metal', 5)
for z in range(0, 30, 3):
    k0, k1 = 1 - z/32*0.85, 1 - (z + 3)/32*0.85
    for i in range(4):
        (ax, ay), (bx, by) = pts[i], pts[(i + 1) % 4]
        t.cyl((ax*k0, ay*k0, z), (bx*k1, by*k1, z + 3), 0.025, 0.025, 'metal', 4)
t.cyl((0, 0, 32), (0, 0, 36), 0.05, 0.03, 'metal', 5)
t.box((1.6, 0, 0.9), (1.2, 1.6, 1.8), 'metal')
t.done()
anchor(C, 'redlight', (0, 0, 36.2))
C = model('lookout', 0); OFF = Vector((74, 30, 0)); C['ox'] = 74; C['oy'] = 30
t = Part(C, 'lookout', (0, 0, 0), smooth=False)
for (x, y) in ((-1.8, -1.8), (1.8, -1.8), (1.8, 1.8), (-1.8, 1.8)):
    t.cyl((x*1.4, y*1.4, 0), (x, y, 11), 0.12, 0.1, 'wood', 6)
for z in (3, 6.5, 9.5):
    for (a, b) in (((-1, -1), (1, -1)), ((1, -1), (1, 1)), ((1, 1), (-1, 1)), ((-1, 1), (-1, -1))):
        k = 1.8*(1.4 - 0.4*z/11)
        t.cyl((a[0]*k, a[1]*k, z), (b[0]*k, b[1]*k, z), 0.06, 0.06, 'wood', 4)
t.box((0, 0, 11.1), (4.4, 4.4, 0.2), 'wood'); t.box((0, 0, 12.3), (3.6, 3.6, 2.2), 'siding2')
for s in (-1, 1): t.box((0, s*1.81, 12.6), (2.8, 0.05, 1.0), 'window_lit' if s < 0 else 'windowdark'); t.box((s*1.81, 0, 12.6), (0.05, 2.8, 1.0), 'windowdark')
t.cone((0, 0, 13.4), (0, 0, 15), 3.1, 'roofdark', 4)
t.done()
C = model('oldcar', 0); OFF = Vector((80, 30, 0)); C['ox'] = 80; C['oy'] = 30
t = Part(C, 'oldcar', (0, 0, 0), smooth=False)
t.box((0, 0, 0.6), (1.8, 4.6, 0.6), 'rust'); t.box((0, 0.2, 1.15), (1.6, 2.2, 0.55), 'rust')
t.box((0, -0.92, 1.15), (1.5, 0.04, 0.45), 'glassdark'); t.box((0, 1.32, 1.15), (1.5, 0.04, 0.45), 'glassdark')
for s in (1, -1): t.box((s*0.81, 0.2, 1.15), (0.04, 1.9, 0.42), 'glassdark')
for x, y in ((-0.85, -1.4), (0.85, -1.4), (-0.85, 1.4), (0.85, 1.4)): t.cyl((x - 0.1*math.copysign(1, x), y, 0.32), (x + 0.1*math.copysign(1, x), y, 0.32), 0.32, 0.32, 'roofdark', 10)
t.box((1.4, -0.3, 0.9), (0.08, 1.0, 0.7), 'rust')                                 # a door hanging open
t.done()
C = model('graveyard', 0); OFF = Vector((88, 30, 0)); C['ox'] = 88; C['oy'] = 30
t = Part(C, 'graveyard', (0, 0, 0), smooth=False)
for i in range(9):
    x, y = -4 + (i % 3)*3.5 + R.uniform(-0.4, 0.4), -3 + (i//3)*3 + R.uniform(-0.3, 0.3); tilt = R.uniform(-0.15, 0.15)
    if i % 3 == 1: t.box((x, y, 0.5), (0.7, 0.15, 1.0), 'stone2'); t.cyl((x - 0.35, y, 1.0), (x + 0.35, y, 1.0), 0.075, 0.075, 'stone2', 8)
    elif i % 3 == 0: t.box((x, y, 0.7), (0.12, 0.12, 1.4), 'stone2'); t.box((x, y, 1.05), (0.6, 0.12, 0.12), 'stone2')
    else: t.box((x, y, 0.35), (0.6, 0.2, 0.7), 'stone2')
for i in range(30):
    a = i/30*2*math.pi; x, y = math.cos(a)*7.5, math.sin(a)*6
    if abs(a - 4.7) < 0.25: continue                                              # the gate gap
    t.cyl((x, y, 0), (x, y, 1.4), 0.025, 0.025, 'metal', 4); t.cone((x, y, 1.4), (x, y, 1.6), 0.05, 'metal', 4)
for k in (0.5, 1.2):
    for i in range(30):
        a0, a1 = i/30*2*math.pi, (i + 1)/30*2*math.pi
        if abs(a0 - 4.7) < 0.3: continue
        t.cyl((math.cos(a0)*7.5, math.sin(a0)*6, k), (math.cos(a1)*7.5, math.sin(a1)*6, k), 0.015, 0.015, 'metal', 3)
t.done()
C = model('mine', 0); OFF = Vector((100, 30, 0)); C['ox'] = 100; C['oy'] = 30
t = Part(C, 'mine', (0, 0, 0), smooth=False)
t.ico((0, 3, 1.5), (7, 6, 4), 'rock2', 2, 0.15)
t.box((0, -2.6, 1.4), (2.6, 0.5, 2.8), 'socket')
for x in (-1.4, 1.4): t.box((x, -2.9, 1.5), (0.3, 0.3, 3.0), 'wood')
t.box((0, -2.9, 3.05), (3.4, 0.35, 0.35), 'wood'); t.box((0, -3.05, 3.5), (2.6, 0.1, 0.6), 'signboard')
for x in (-0.5, 0.5): t.cyl((x, -2.5, 0.05), (x, -9, 0.05), 0.04, 0.04, 'metal', 4)
for i in range(8): t.box((0, -3 - i*0.8, 0.03), (1.4, 0.2, 0.06), 'wood')
t.box((0.2, -7.5, 0.5), (1.0, 1.4, 0.6), 'rust')                                  # an old ore cart
t.done()
anchor(C, 'sign:DANGER · KEEP OUT|(Gary, this means you)', (0, -3.11, 3.5), (2.4, 1, 0.5))

# =====================================================================================
# VAN STUFF: seats, steering wheel, bobblehead, fridge, heater, roof rack, periscope, wheels
# (the game puts these in the van; Blender -Y becomes the game's +Z)
# =====================================================================================
COLORS.update({
    'vinyl': ('#6a3a26', 0), 'vinyldark': ('#3a2116', 0), 'chrome': ('#a9aeb4', 0), 'darkplastic': ('#1e1f22', 0),
    'fridge': ('#e2dccb', 0), 'magnet': ('#c23a2a', 0), 'magnet2': ('#3f6f6a', 0), 'heater': ('#7a2a1e', 0), 'coil': ('#ff6a20', 0),
    'tyre': ('#151515', 0), 'rim': ('#5c5249', 0), 'hubcap': ('#9aa0a6', 0), 'crate': ('#6b4a2e', 0), 'strap': ('#2f5a3a', 0),
})
def ring_xz(t, cy, r, tube, m, n=24):
    """a ring standing in the XZ plane (its axis along Y)"""
    pts = [(math.cos(a)*r, cy, math.sin(a)*r) for a in (i*2*math.pi/n for i in range(n + 1))]
    for i in range(n): t.cyl(pts[i], pts[i + 1], tube, tube, m, 6)

C = model('seat', 110)
t = Part(C, 'seat', (0, 0, 0))
t.box((0, 0, 0.12), (0.34, 0.34, 0.24), 'darkplastic')                            # pedestal
t.box((0, 0.02, 0.33), (0.58, 0.56, 0.18), 'vinyl'); t.box((0, 0.02, 0.43), (0.54, 0.52, 0.04), 'vinyldark')
for x in (-0.18, 0, 0.18): t.box((x, 0.02, 0.455), (0.012, 0.5, 0.01), 'vinyldark')  # tufted stitching
back = [(-0.29, -0.24), (0.29, -0.24)]
t.box((0, -0.28, 0.85), (0.58, 0.14, 0.8), 'vinyl')
for z in (0.62, 0.82, 1.02): t.box((0, -0.205, z), (0.5, 0.01, 0.012), 'vinyldark')
t.box((0, -0.3, 1.37), (0.36, 0.12, 0.22), 'vinyl'); for_x = [-0.12, 0.12]
for x in for_x: t.cyl((x, -0.3, 1.26), (x, -0.3, 1.18), 0.012, 0.012, 'chrome', 6)
t.done()

C = model('steeringwheel', 112)
col = Part(C, 'column', (0, 0, 0)); col.cyl((0, 0, 0), (0, 0.42, 0), 0.035, 0.05, 'darkplastic', 10); col.done()
wh = Part(C, 'wheel', (0, 0, 0), col)
ring_xz(wh, 0, 0.2, 0.022, 'darkplastic', 28)
for a in (0, 2.3, 3.98):
    wh.cyl((0, 0, 0), (math.cos(a + 1.57)*0.19, 0, math.sin(a + 1.57)*0.19), 0.014, 0.012, 'chrome', 6)
wh.cyl((0, -0.03, 0), (0, 0.03, 0), 0.06, 0.06, 'darkplastic', 14); wh.cyl((0, -0.035, 0), (0, -0.03, 0), 0.04, 0.04, 'chrome', 14)
wh.done()

C = model('bobblehead', 114)
base = Part(C, 'base', (0, 0, 0))
base.cyl((0, 0, 0), (0, 0, 0.03), 0.04, 0.04, 'darkplastic', 12)
base.cyl((0, 0, 0.03), (0, 0, 0.12), 0.03, 0.022, 'fur', 8)                       # a tiny Gary
base.done()
bh = Part(C, 'head', (0, 0, 0.13), base)
bh.sphere((0, -0.02, 0.17), (0.045, 0.06, 0.045), 'bone', 10, 7)
bh.cone((0, -0.06, 0.165), (0, -0.11, 0.155), 0.025, 'bone', 8)
for s in (1, -1):
    bh.sphere((s*0.022, -0.065, 0.18), (0.012, 0.008, 0.012), 'socket', 6, 4); bh.sphere((s*0.022, -0.072, 0.18), (0.005, 0.003, 0.005), 'eye', 6, 4)
    bh.chain([(s*0.02, -0.02, 0.21), (s*0.06, -0.01, 0.27), (s*0.08, 0.01, 0.31)], 0.006, 0.003, 'antler', 4)
bh.done()

C = model('fridge', 116)
t = Part(C, 'fridge', (0, 0, 0), smooth=False)
t.box((0, 0, 0.44), (0.5, 0.55, 0.88), 'fridge'); t.sphere((0, 0, 0.88), (0.25, 0.275, 0.05), 'fridge', 12, 4)
t.box((0.252, 0, 0.62), (0.01, 0.53, 0.005), 'darkplastic')                       # door seam
t.box((0.27, -0.2, 0.55), (0.03, 0.03, 0.3), 'chrome')                            # handle
for (z, y, m) in ((0.75, 0.05, 'magnet'), (0.7, 0.15, 'magnet2'), (0.35, 0.1, 'magnet')): t.box((0.256, y, z), (0.01, 0.06, 0.06), m)
t.box((0.256, 0.0, 0.48), (0.005, 0.16, 0.2), 'wingeye')                          # a note stuck on it
t.done()

C = model('heater', 118)
t = Part(C, 'heater', (0, 0, 0), smooth=False)
t.box((0, 0, 0.22), (0.24, 0.3, 0.38), 'heater'); t.cyl((0, -0.1, 0.42), (0, 0.1, 0.42), 0.025, 0.025, 'darkplastic', 6)
for z in (0.1, 0.18, 0.26, 0.34): t.cyl((0.125, -0.12, z), (0.125, 0.12, z), 0.012, 0.012, 'coil', 6)
for y in (-0.12, -0.04, 0.04, 0.12): t.cyl((0.135, y, 0.06), (0.135, y, 0.38), 0.005, 0.005, 'chrome', 4)   # grille
t.box((0, 0, 0.02), (0.3, 0.36, 0.04), 'darkplastic')
t.done()

C = model('roofrack', 120)
t = Part(C, 'roofrack', (0, 0, 0), smooth=False)
for x in (-0.92, 0.92): t.cyl((x, -1.6, 0.1), (x, 1.6, 0.1), 0.025, 0.025, 'chrome', 6)
for y in (-1.5, -0.75, 0, 0.75, 1.5):
    t.cyl((-0.92, y, 0.1), (0.92, y, 0.1), 0.02, 0.02, 'chrome', 6)
    for x in (-0.92, 0.92): t.cyl((x, y, 0), (x, y, 0.1), 0.02, 0.02, 'chrome', 5)
t.box((-0.35, 0.6, 0.32), (0.7, 0.5, 0.42), 'crate'); t.box((-0.35, 0.6, 0.32), (0.72, 0.06, 0.44), 'strap')
t.cyl((0.4, -0.7, 0.12), (0.4, -0.7, 0.36), 0.36, 0.36, 'tyre', 16); t.cyl((0.4, -0.7, 0.36), (0.4, -0.7, 0.37), 0.2, 0.2, 'rim', 12)
t.done()

C = model('periscope', 122)
pole = Part(C, 'pole', (0, 0, 0), smooth=False)
pole.cyl((0, 0, 0), (0, 0, 0.36), 0.05, 0.04, 'chrome', 10); pole.cyl((0, 0, 0), (0, 0, 0.04), 0.1, 0.1, 'darkplastic', 12); pole.done()
ph = Part(C, 'head', (0, 0, 0.47), pole, smooth=False)
ph.box((0, -0.03, 0.47), (0.26, 0.36, 0.2), 'darkplastic'); ph.box((0, -0.03, 0.585), (0.28, 0.4, 0.03), 'chrome')
ph.cyl((0, 0.15, 0.47), (0, 0.22, 0.47), 0.07, 0.065, 'chrome', 16); ph.cyl((0, 0.22, 0.47), (0, 0.225, 0.47), 0.05, 0.05, 'lens', 16)
ph.done()

C = model('vanwheel', 124)
t = Part(C, 'vanwheel', (0, 0, 0))
for i in range(28):   # chunky tread around the tyre (axle along X)
    a0, a1 = i*2*math.pi/28, (i + 1)*2*math.pi/28
    t.cyl((-0.14, math.cos(a0)*0.36, math.sin(a0)*0.36), (-0.14, math.cos(a1)*0.36, math.sin(a1)*0.36), 0.065, 0.065, 'tyre', 6)
    t.cyl((0.14, math.cos(a0)*0.36, math.sin(a0)*0.36), (0.14, math.cos(a1)*0.36, math.sin(a1)*0.36), 0.065, 0.065, 'tyre', 6)
    if i % 2 == 0: t.box((0, math.cos(a0)*0.41, math.sin(a0)*0.41), (0.27, 0.05, 0.05), 'tyre')
t.cyl((-0.15, 0, 0), (0.15, 0, 0), 0.4, 0.4, 'tyre', 24)
t.cyl((-0.12, 0, 0), (0.155, 0, 0), 0.27, 0.27, 'rim', 18)
t.cyl((0.155, 0, 0), (0.19, 0, 0), 0.12, 0.09, 'hubcap', 14)
for k in range(5):
    a = k*2*math.pi/5; t.cyl((0.155, math.cos(a)*0.17, math.sin(a)*0.17), (0.18, math.cos(a)*0.17, math.sin(a)*0.17), 0.018, 0.018, 'hubcap', 6)
t.done()

# a light and a camera so the file looks nice when you open it
sun = bpy.data.objects.new('Sun', bpy.data.lights.new('Sun', 'SUN')); scene.collection.objects.link(sun); sun.rotation_euler = (0.9, 0, 0.6)
cam = bpy.data.objects.new('Camera', bpy.data.cameras.new('Camera')); scene.collection.objects.link(cam)
cam.location = (24, -30, 6); cam.rotation_euler = (Vector((24, 0, 2)) - cam.location).to_track_quat('-Z', 'Y').to_euler(); scene.camera = cam
bpy.ops.wm.save_as_mainfile(filepath=OUT)
print('SAVED', OUT)
