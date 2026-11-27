# Turns the held-item models (Downloads/flashlight.blend, trail camera.blend, the Nikon zip or camera.blend, cryptometer.blend), your tyre (TIRE.blend) and your roof camera (roof camera.blend) into models/items.js.
# Your files are only read. Each model is simplified (they're very detailed), turned to face forward in your hand,
# and scaled to real size. Run it again after you change one:
#   "C:\Program Files\Blender Foundation\Blender 4.4\blender.exe" --background --python blender/use_items.py
import bpy, bmesh, os, json, math
from mathutils import Matrix, Vector

DL = os.path.join(os.path.expanduser('~'), 'Downloads')
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'models', 'items.js')
# file, game name, which way the front points in your file (turned to face away from you), real length in metres, colour
ITEMS = [
    ('flashlight.blend', 'flash', '-Y', 0.24, '#2b2e33'),    # the light end points -Y; keeps your colours (see KEEP_COLOURS)
    # the Nikon D7100 from Blend Swap (CC0, by swmo), straight out of its zip: just the body and lens; the lens points +Y
    ('Nikon D7100 SLR Camera  Nikkor 50mm 1.8D Lens.zip/NikonD7100.blend', 'camera', 'Y', 0.15, '#1a1a1c', ('D7100', 'Nikkor50mm1.8D')),
    ('camera.blend', 'camera', 'X', 0.15, '#1f2023'),        # your own camera, if the Nikon isn't there; the lens points +X
    ('cryptometer.blend', 'emf', '-X', 0.2, '#c9a24a'),      # the bar windows face +X: turned toward you
    # your van furniture: the door / cup opening faces +X in your files
    ('fridge.blend', 'myfridge', 'X', 1.0, '#d9d3c2'),       # 1 m tall mini fridge (replaces the made-up one)
    ('coffe maker.blend', 'coffeemaker', 'X', 0.38, '#2a2c30'),
    ('mug 4.0.blend', 'mug', 'Y', 0.13, '#c23a2a'),           # 13 cm across with the handle; the game colours each cup
]
TARGET_TRIS = 3500
KEEP_COLOURS = {'flash'}   # these keep each of your materials with its own colour (from the Base Color in your file)
def base_colour(m):
    c = m.diffuse_color[:3] if m else (0.5, 0.5, 0.5)
    if m and m.use_nodes:
        for n in m.node_tree.nodes:
            if n.type == 'BSDF_PRINCIPLED': c = n.inputs['Base Color'].default_value[:3]
    s = lambda v: round(255*(1.055*max(v, 0)**(1/2.4) - 0.055 if v > 0.0031308 else 12.92*v))   # linear -> sRGB
    return '#%02x%02x%02x' % tuple(min(255, max(0, s(v))) for v in c)
G = lambda v: (v[0], v[2], -v[1])                           # Blender (x, y, z) -> game (x, z, -y)

out = {'materials': {}, 'models': {}}
import zipfile, tempfile
for fname, name, front, length, colour, *only in ITEMS:
    if name in out['models']: continue                      # already have one (the first one found wins)
    if '.zip/' in fname:                                     # a .blend inside a zip you downloaded
        zname, inner = fname.split('.zip/'); zpath = os.path.join(DL, zname + '.zip')
        if not os.path.exists(zpath): print('MISSING', zpath); continue
        tmp = tempfile.mkdtemp(prefix='item_'); zipfile.ZipFile(zpath).extract(inner, tmp); path = os.path.join(tmp, inner)
    else:
        path = os.path.join(DL, fname)
        if not os.path.exists(path): print('MISSING', path); continue
    bpy.ops.wm.open_mainfile(filepath=path)
    meshes = [o for o in bpy.context.scene.objects if o.type == 'MESH' and (not only or o.name in only[0])]
    bm = bmesh.new(); mat_names = []
    for o in meshes:
        tmp = bmesh.new(); tmp.from_mesh(o.data); tmp.transform(o.matrix_world)
        ids = []
        for m in o.data.materials:
            nm = m.name if m else ''
            if nm not in mat_names: mat_names.append(nm)
            ids.append(mat_names.index(nm))
        for f in tmp.faces: f.material_index = ids[f.material_index] if ids else 0
        me = bpy.data.meshes.new('t'); tmp.to_mesh(me); tmp.free(); bm.from_mesh(me)
    src_cols = {nm: base_colour(bpy.data.materials.get(nm)) for nm in mat_names}
    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    # simplify with Blender's own decimate
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    ob = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(ob)
    tris = len(me.polygons)
    if tris > TARGET_TRIS:
        md = ob.modifiers.new('simplify', 'DECIMATE'); md.ratio = TARGET_TRIS/tris
    dg = bpy.context.evaluated_depsgraph_get(); ev = ob.evaluated_get(dg); em = ev.to_mesh()
    # face forward: the front direction becomes Blender +Y (which is the game's -Z, away from you)
    rot = {'Y': Matrix.Identity(4), '-Y': Matrix.Rotation(math.pi, 4, 'Z'), 'X': Matrix.Rotation(math.pi/2, 4, 'Z'), '-X': Matrix.Rotation(-math.pi/2, 4, 'Z')}[front]
    em.transform(rot)
    xs = [v.co for v in em.vertices]
    lo = [min(v[i] for v in xs) for i in range(3)]; hi = [max(v[i] for v in xs) for i in range(3)]
    size = max(hi[i] - lo[i] for i in range(3)); k = length/size
    centre = [(lo[i] + hi[i])/2 for i in range(3)]
    em.transform(Matrix.Scale(k, 4) @ Matrix.Translation([-c for c in centre]))
    for p in em.polygons: p.use_smooth = True
    em.calc_loop_triangles(); nrm = em.corner_normals
    keep = name in KEEP_COLOURS and len(mat_names) > 1
    parts = {}
    for tri in em.loop_triangles:
        mn = name + '_' + ''.join(ch if ch.isalnum() else '_' for ch in mat_names[tri.material_index].lower()).strip('_') if keep else name + '_body'
        P, seen = parts.setdefault(mn, ({'p': [], 'n': [], 'i': []}, {}))
        if keep: out['materials'][mn] = {'c': src_cols[mat_names[tri.material_index]], 'e': 0}
        for li in tri.loops:
            v = em.vertices[em.loops[li].vertex_index].co; n = nrm[li].vector
            key = (round(v.x, 4), round(v.y, 4), round(v.z, 4), round(n.x, 2), round(n.y, 2), round(n.z, 2))
            if key not in seen:
                seen[key] = len(P['p'])//3; P['p'] += [round(c, 4) for c in G(key[:3])]; P['n'] += [round(c, 2) for c in G(key[3:])]
            P['i'].append(seen[key])
    if not keep: out['materials'][name + '_body'] = {'c': colour, 'e': 0}
    gb = [G(lo), G(hi)]
    out['models'][name] = {'nodes': [{'name': name, 'parent': None, 'pos': [0, 0, 0], 'parts': {mn: P for mn, (P, _) in parts.items()}}], 'anchors': {},
                           'size': [round(abs(hi[i] - lo[i])*k, 4) for i in range(3)]}
    print('ITEM', name, tris, '->', sum(len(P['i']) for P, _ in parts.values())//3, 'tris', 'size', out['models'][name]['size'], {k: out['materials'][k]['c'] for k in parts})

# YOUR tyre (Downloads/TIRE.blend) becomes the van's four wheels. In your file the axle runs along Y and the rim faces -Y;
# here it's turned so the rim faces outward (+X), scaled to 0.86 m across, and split into rubber and steel by distance from the axle.
TIRE = os.path.join(DL, 'TIRE.blend')
TIRE_RADIUS, RIM_FRACTION = 0.43, 0.8      # game wheel radius in metres; faces inside 80% of the radius count as the rim
if os.path.exists(TIRE):
    bpy.ops.wm.open_mainfile(filepath=TIRE)
    bm = bmesh.new()
    for o in [o for o in bpy.context.scene.objects if o.type == 'MESH']:
        tmp = bmesh.new(); tmp.from_mesh(o.data); tmp.transform(o.matrix_world)
        me = bpy.data.meshes.new('t'); tmp.to_mesh(me); tmp.free(); bm.from_mesh(me)
    vs = [v.co for v in bm.verts]
    lo = [min(v[i] for v in vs) for i in range(3)]; hi = [max(v[i] for v in vs) for i in range(3)]
    c = [(lo[i] + hi[i])/2 for i in range(3)]; R = max(hi[0] - lo[0], hi[2] - lo[2])/2
    bm.transform(Matrix.Scale(TIRE_RADIUS/R, 4) @ Matrix.Rotation(math.pi/2, 4, 'Z') @ Matrix.Translation([-x for x in c]))
    # rubber or steel, then smooth the round parts but keep real edges sharp
    for f in bm.faces:
        f.material_index = 1 if all(math.hypot(v.co.y, v.co.z) < TIRE_RADIUS*RIM_FRACTION for v in f.verts) else 0
        f.smooth = True
    for e in bm.edges:
        e.smooth = len(e.link_faces) == 2 and e.calc_face_angle(math.pi) < math.radians(40)
    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    me = bpy.data.meshes.new('tire'); bm.to_mesh(me); bm.free()
    me.calc_loop_triangles(); nrm = me.corner_normals
    parts = {}
    for tri in me.loop_triangles:
        mat = ('vanwheel_tyre', 'vanwheel_rim')[tri.material_index]
        P, seen = parts.setdefault(mat, ({'p': [], 'n': [], 'i': []}, {}))
        for li in tri.loops:
            v = me.vertices[me.loops[li].vertex_index].co; n = nrm[li].vector
            key = (round(v.x, 4), round(v.y, 4), round(v.z, 4), round(n.x, 2), round(n.y, 2), round(n.z, 2))
            if key not in seen:
                seen[key] = len(P['p'])//3; P['p'] += [round(q, 4) for q in G(key[:3])]; P['n'] += [round(q, 2) for q in G(key[3:])]
            P['i'].append(seen[key])
    out['materials']['vanwheel_tyre'] = {'c': '#1c1c1e', 'e': 0}
    out['materials']['vanwheel_rim'] = {'c': '#8d9298', 'e': 0}
    out['models']['vanwheel'] = {'nodes': [{'name': 'vanwheel', 'parent': None, 'pos': [0, 0, 0], 'parts': {m: pr[0] for m, pr in parts.items()}}],
                                 'anchors': {}, 'size': [round((hi[1] - lo[1])*TIRE_RADIUS/R, 4), TIRE_RADIUS*2, TIRE_RADIUS*2]}
    print('TIRE', {m: len(pr[0]['i'])//3 for m, pr in parts.items()}, 'tris, width', out['models']['vanwheel']['size'][0])

def tris_by_material(me, names, offset=(0, 0, 0)):
    me.calc_loop_triangles(); nrm = me.corner_normals; parts = {}
    for tri in me.loop_triangles:
        P, seen = parts.setdefault(names[tri.material_index], ({'p': [], 'n': [], 'i': []}, {}))
        for li in tri.loops:
            v = me.vertices[me.loops[li].vertex_index].co; n = nrm[li].vector
            key = (round(v.x - offset[0], 4), round(v.y - offset[1], 4), round(v.z - offset[2], 4), round(n.x, 2), round(n.y, 2), round(n.z, 2))
            if key not in seen:
                seen[key] = len(P['p'])//3; P['p'] += [round(q, 4) for q in G(key[:3])]; P['n'] += [round(q, 2) for q in G(key[3:])]
            P['i'].append(seen[key])
    return {m: pr[0] for m, pr in parts.items()}

# YOUR roof camera (Downloads/roof camera.blend) sits on the van roof. In your file the lens points -Y; it's turned to point
# forward, scaled to 0.5 m tall, and cut in two: the stalk and foot stay bolted to the roof, the body and lens turn on top.
ROOFCAM = os.path.join(DL, 'roof camera.blend')
ROOFCAM_HEIGHT, ROOFCAM_CUT = 0.5, -1.2    # metres tall; in your file, everything below z = -1.2 is the stalk and foot
if os.path.exists(ROOFCAM):
    bpy.ops.wm.open_mainfile(filepath=ROOFCAM)
    bm = bmesh.new()
    for o in [o for o in bpy.context.scene.objects if o.type == 'MESH']:
        tmp = bmesh.new(); tmp.from_mesh(o.data); tmp.transform(o.matrix_world)
        for f in tmp.faces: f.material_index = 2 if o.name.startswith('Cylinder') else 1     # 2 = lens ring, 1 = body
        me = bpy.data.meshes.new('t'); tmp.to_mesh(me); tmp.free(); bm.from_mesh(me)
    for f in bm.faces:
        if all(v.co.z <= ROOFCAM_CUT + 1e-4 for v in f.verts): f.material_index = 0           # 0 = stalk and foot
    # the glass: a dark disc set just inside the lens ring (the lens runs along Y, centred on x = z = 0)
    ring = [v.co.copy() for v in bm.verts if any(f.material_index == 2 for f in v.link_faces)]
    r_in = min(math.hypot(p.x, p.z) for p in ring)
    body_front = min(v.co.y for v in bm.verts if any(f.material_index == 1 for f in v.link_faces))
    disc = bmesh.ops.create_circle(bm, cap_ends=True, segments=24, radius=r_in*0.98)['verts']
    for v in disc: v.co = (v.co.x, body_front - 0.03, v.co.y)
    dfaces = list({f for v in disc for f in v.link_faces})
    bmesh.ops.reverse_faces(bm, faces=dfaces)
    for f in dfaces: f.material_index = 3
    # turn it so the lens points forward, stand the foot on the origin, scale it
    base = [v.co for v in bm.verts if v.co.z < ROOFCAM_CUT - 0.1]
    cx = (min(p.x for p in base) + max(p.x for p in base))/2; cy = (min(p.y for p in base) + max(p.y for p in base))/2
    z0 = min(v.co.z for v in bm.verts); h = max(v.co.z for v in bm.verts) - z0; k = ROOFCAM_HEIGHT/h
    bm.transform(Matrix.Scale(k, 4) @ Matrix.Rotation(math.pi, 4, 'Z') @ Matrix.Translation((-cx, -cy, -z0)))
    for f in bm.faces: f.smooth = True
    for e in bm.edges: e.smooth = len(e.link_faces) == 2 and e.calc_face_angle(math.pi) < math.radians(35)
    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    pivot = (0, 0, (ROOFCAM_CUT - z0)*k)
    lens_front = max(v.co.y for v in bm.verts if any(f.material_index == 2 for f in v.link_faces))
    names = ['roofcam_base', 'roofcam_body', 'roofcam_lens', 'roofcam_glass']
    bb = bm.copy(); bmesh.ops.delete(bb, geom=[f for f in bb.faces if f.material_index != 0], context='FACES')
    bm_head = bm.copy(); bmesh.ops.delete(bm_head, geom=[f for f in bm_head.faces if f.material_index == 0], context='FACES')
    me_b = bpy.data.meshes.new('rb'); bb.to_mesh(me_b); me_h = bpy.data.meshes.new('rh'); bm_head.to_mesh(me_h)
    head_lo = [min(v.co[i] for v in bm_head.verts) for i in range(3)]; head_hi = [max(v.co[i] for v in bm_head.verts) for i in range(3)]
    for m, c in zip(names, ('#26282b', '#34373c', '#8f959b', '#0c1826')): out['materials'][m] = {'c': c, 'e': 0}
    out['models']['roofcam'] = {'nodes': [
        {'name': 'base', 'parent': None, 'pos': [0, 0, 0], 'parts': tris_by_material(me_b, names)},
        {'name': 'head', 'parent': 'base', 'pos': [round(q, 4) for q in G(pivot)], 'parts': tris_by_material(me_h, names, pivot)}],
        'anchors': {'lens': [round(q, 4) for q in G([0, lens_front, (0 - z0)*k - pivot[2]])]},
        'size': [round((head_hi[0] - head_lo[0]), 4), ROOFCAM_HEIGHT, round(head_hi[1] - head_lo[1], 4)],
        'head_box': [[round(q, 4) for q in G([head_lo[0], head_lo[1], head_lo[2] - pivot[2]])], [round(q, 4) for q in G([head_hi[0], head_hi[1], head_hi[2] - pivot[2]])]]}
    print('ROOFCAM', {m: len(p['i'])//3 for n in out['models']['roofcam']['nodes'] for m, p in n['parts'].items()}, 'pivot', pivot, 'anchors', out['models']['roofcam']['anchors'], 'size', out['models']['roofcam']['size'])
# YOUR trail camera (Downloads/"trail camera.blend") replaces the made-up one: the ones you strap to trees, carry, and see on the map.
# In your file the lens (the cylinder) points -Y, like the old one, and the box has a short mounting post under it.
# Scaled so the camera box is 18 cm tall, centred on the box; the box is camo, the post dark, the cylinder the lens.
TRAILCAM = os.path.join(DL, 'trail camera.blend')
TRAILCAM_HEAD = 0.18
if os.path.exists(TRAILCAM):
    bpy.ops.wm.open_mainfile(filepath=TRAILCAM)
    dg = bpy.context.evaluated_depsgraph_get(); bm = bmesh.new()
    for o in [o for o in bpy.context.scene.objects if o.type == 'MESH']:
        me = o.evaluated_get(dg).to_mesh(); me.transform(o.matrix_world)
        t = bmesh.new(); t.from_mesh(me)
        for f in t.faces: f.material_index = 2 if o.name.lower().startswith('cylinder') else 0
        m2 = bpy.data.meshes.new('t'); t.to_mesh(m2); t.free(); bm.from_mesh(m2)
    wide = max(abs(v.co.x) for v in bm.verts)
    head = [v.co for v in bm.verts if abs(v.co.x) > 0.5*wide]          # the post is thin; the box is the wide part
    hlo = [min(v[i] for v in head) for i in range(3)]; hhi = [max(v[i] for v in head) for i in range(3)]
    for f in bm.faces:
        if f.material_index == 0 and all(v.co.z < hlo[2] + 1e-3 for v in f.verts): f.material_index = 1   # the post
    k = TRAILCAM_HEAD/(hhi[2] - hlo[2])
    bm.transform(Matrix.Scale(k, 4) @ Matrix.Translation([-(hlo[i] + hhi[i])/2 for i in range(3)]))
    for f in bm.faces: f.smooth = True
    for e in bm.edges: e.smooth = len(e.link_faces) == 2 and e.calc_face_angle(math.pi) < math.radians(35)
    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    lo = [min(v.co[i] for v in bm.verts) for i in range(3)]; hi = [max(v.co[i] for v in bm.verts) for i in range(3)]
    me = bpy.data.meshes.new('trailcam'); bm.to_mesh(me); bm.free()
    out['models']['trailcam'] = {'nodes': [{'name': 'trailcam', 'parent': None, 'pos': [0, 0, 0], 'parts': tris_by_material(me, ['camo', 'camodark', 'lens'])}], 'anchors': {},
                                 'size': [round(hi[i] - lo[i], 4) for i in (0, 2, 1)]}
    print('TRAILCAM', {m: len(p['i'])//3 for m, p in out['models']['trailcam']['nodes'][0]['parts'].items()}, 'size', out['models']['trailcam']['size'], 'bottom', round(lo[2], 3))
# YOUR character (Downloads/"monster hunter.blend") is how other players see you (replaces the made-up 'player').
# Each bone becomes a moving part the game can swing when walking. It faces -Y in your file, like the old one.
# Scaled to 1.8 m tall with the feet on the ground. Colours by part: head = skin, hips and feet = dark trousers,
# everything else = the coat, which the game paints in each player's own colour.
HUNTER = os.path.join(DL, 'monster hunter.blend')
HUNTER_HEIGHT, HUNTER_TRIS = 1.8, 9000
NODE = {'body part 2': ('body', None), 'body part 1': ('chest', 'body'), 'head': ('head', 'chest'),
        'shoulder.l': ('arm.L', 'chest'), 'elbow.l': ('fore.L', 'arm.L'), 'shoulder.r': ('arm.R', 'chest'), 'elbow.r': ('fore.R', 'arm.R'),
        'hip.l': ('leg.L', None), 'foot.l': ('shin.L', 'leg.L'), 'hip.r': ('leg.R', None), 'foot.r': ('shin.R', 'leg.R')}
PART_MAT = lambda bone: 'skinp' if bone == 'head' else 'coatdark' if bone.startswith(('hip', 'foot')) else 'coat'
if os.path.exists(HUNTER):
    bpy.ops.wm.open_mainfile(filepath=HUNTER)
    arm = next(o for o in bpy.context.scene.objects if o.type == 'ARMATURE')
    body = next(o for o in bpy.context.scene.objects if o.type == 'MESH' and o.parent == arm)
    # arms down at the sides: posed here, so Blender's skinning bends the shoulders smoothly (no gaps)
    for side, ang in (('shoulder.l', math.radians(78)), ('shoulder.r', -math.radians(78))):
        pb = arm.pose.bones.get(side)
        if pb:
            h = pb.bone.head_local
            pb.matrix = Matrix.Translation(h) @ Matrix.Rotation(ang, 4, 'Y') @ Matrix.Translation(-h) @ pb.bone.matrix_local
            bpy.context.view_layer.update()
    for m in list(body.modifiers):
        if m.type != 'ARMATURE': body.modifiers.remove(m)
    md = body.modifiers.new('simplify', 'DECIMATE'); md.ratio = min(1, HUNTER_TRIS/len(body.data.polygons))
    dg = bpy.context.evaluated_depsgraph_get(); me = body.evaluated_get(dg).to_mesh(); me.transform(body.matrix_world)
    zs = [v.co.z for v in me.vertices]; z0 = min(zs); k = HUNTER_HEIGHT/(max(zs) - z0)
    xs = [v.co.x for v in me.vertices]; cx = (min(xs) + max(xs))/2
    to_game = lambda p: Vector(((p[0] - cx)*k, p[1]*k, (p[2] - z0)*k))
    groups = {g.index: g.name for g in body.vertex_groups}
    vbone = [groups[max(v.groups, key=lambda g: g.weight).group] if v.groups else 'body part 2' for v in me.vertices]
    me.calc_loop_triangles(); nrm = me.corner_normals
    pivots = {pb.name: to_game(arm.matrix_world @ pb.head) for pb in arm.pose.bones}   # where each joint is, posed
    parts = {}
    for tri in me.loop_triangles:
        bones = [vbone[me.loops[li].vertex_index] for li in tri.loops]
        bone = max(set(bones), key=bones.count); piv = pivots[bone]
        mat = PART_MAT(bone)
        P, seen = parts.setdefault(bone, {}).setdefault(mat, ({'p': [], 'n': [], 'i': []}, {}))
        for li in tri.loops:
            v = to_game(me.vertices[me.loops[li].vertex_index].co) - piv; n = nrm[li].vector
            key = (round(v.x, 4), round(v.y, 4), round(v.z, 4), round(n.x, 2), round(n.y, 2), round(n.z, 2))
            if key not in seen:
                seen[key] = len(P['p'])//3; P['p'] += [round(q, 4) for q in G(key[:3])]; P['n'] += [round(q, 2) for q in G(key[3:])]
            P['i'].append(seen[key])
    nodes = []
    for bone, (name, parent) in NODE.items():
        rel = pivots[bone] - (pivots[next(b for b, (nm, _) in NODE.items() if nm == parent)] if parent else Vector())
        nodes.append({'name': name, 'parent': parent, 'pos': [round(q, 4) for q in G(rel)], 'parts': {m: P for m, (P, _) in parts.get(bone, {}).items()}})
    out['models']['player'] = {'nodes': nodes, 'anchors': {}, 'size': [round((max(xs) - min(xs))*k, 3), HUNTER_HEIGHT, 0]}
    print('HUNTER', len(me.loop_triangles), 'tris', {n['name']: sum(len(P['i'])//3 for P in n['parts'].values()) for n in nodes})
# YOUR steering wheel (Downloads/"STEERING WHEEL.blend") replaces the made-up one in the van. In your file the wheel is
# flat on top (z = -0.23 to 0.16) with the column going down -Z. Turned so the column points away from the driver like
# the old one, scaled to 44 cm across, and split in two: the column stays put, the wheel turns when you steer.
WHEELF = os.path.join(DL, 'STEERING WHEEL.blend')
if os.path.exists(WHEELF):
    bpy.ops.wm.open_mainfile(filepath=WHEELF)
    dg = bpy.context.evaluated_depsgraph_get(); bm = bmesh.new()
    for o in [o for o in bpy.context.scene.objects if o.type == 'MESH']:
        me = o.evaluated_get(dg).to_mesh(); me.transform(o.matrix_world); t = bmesh.new(); t.from_mesh(me)
        m2 = bpy.data.meshes.new('t'); t.to_mesh(m2); t.free(); bm.from_mesh(m2)
    cut = -0.235; rim = max((v.co.x**2 + v.co.y**2)**0.5 for v in bm.verts if v.co.z > cut)
    zc = (max(v.co.z for v in bm.verts) + cut)/2; k = 0.22/rim
    for f in bm.faces: f.material_index = 1 if f.calc_center_median().z > cut else 0
    bm.transform(Matrix.Rotation(math.pi/2, 4, 'X') @ Matrix.Scale(k, 4) @ Matrix.Translation((0, 0, -zc)))
    for f in bm.faces: f.smooth = True
    for e in bm.edges: e.smooth = len(e.link_faces) == 2 and e.calc_face_angle(math.pi) < math.radians(35)
    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    me = bpy.data.meshes.new('sw'); bm.to_mesh(me); bm.free()
    halves = tris_by_material(me, ['col', 'wheel'])
    out['materials']['swdark'] = {'c': '#1d1e21', 'e': 0}
    out['models']['steeringwheel'] = {'nodes': [
        {'name': 'column', 'parent': None, 'pos': [0, 0, 0], 'parts': {'swdark': halves['col']}},
        {'name': 'wheel', 'parent': 'column', 'pos': [0, 0, 0], 'parts': {'swdark': halves['wheel']}}], 'anchors': {}}
    print('WHEEL', {n: len(p['i'])//3 for n, p in halves.items()}, 'scale', round(k, 3))
# the desk phone from Blend Swap (Downloads/Phone.zip, CC0): sits on the counter in the van and rings with tips
PHONE_ZIP = os.path.join(DL, 'Phone.zip')
if os.path.exists(PHONE_ZIP):
    tmp = tempfile.mkdtemp(prefix='phone_'); z = zipfile.ZipFile(PHONE_ZIP)
    inner = next(n for n in z.namelist() if n.endswith('.blend') and '..' not in n); z.extract(inner, tmp)
    bpy.ops.wm.open_mainfile(filepath=os.path.join(tmp, inner))
    dg = bpy.context.evaluated_depsgraph_get(); bm = bmesh.new()
    for o in [o for o in bpy.context.scene.objects if o.type in ('MESH', 'CURVE')]:
        me = o.evaluated_get(dg).to_mesh(); me.transform(o.matrix_world)
        dark = []
        for m in me.materials:
            c = (m.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value if m and m.use_nodes and 'Principled BSDF' in m.node_tree.nodes else (m.diffuse_color if m else (1, 1, 1, 1)))
            dark.append(sum(c[:3])/3 < 0.15)
        t = bmesh.new(); t.from_mesh(me)
        for f in t.faces: f.material_index = 1 if dark and dark[min(f.material_index, len(dark) - 1)] else 0
        m2 = bpy.data.meshes.new('t'); t.to_mesh(m2); t.free(); bm.from_mesh(m2)
    lo = [min(v.co[i] for v in bm.verts) for i in range(3)]; hi = [max(v.co[i] for v in bm.verts) for i in range(3)]
    k = 0.24/max(hi[0] - lo[0], hi[1] - lo[1])            # 24 cm across
    bm.transform(Matrix.Scale(k, 4) @ Matrix.Translation((-(lo[0] + hi[0])/2, -(lo[1] + hi[1])/2, -lo[2])))
    for f in bm.faces: f.smooth = True
    for e in bm.edges: e.smooth = len(e.link_faces) == 2 and e.calc_face_angle(math.pi) < math.radians(40)
    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    me = bpy.data.meshes.new('phone'); bm.to_mesh(me); bm.free()
    if len(me.polygons) > 6000:
        ob = bpy.data.objects.new('phone', me); bpy.context.scene.collection.objects.link(ob)
        md = ob.modifiers.new('simplify', 'DECIMATE'); md.ratio = 6000/len(me.polygons)
        me = ob.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh()
    parts = tris_by_material(me, ['deskphone_body', 'deskphone_dark'])
    out['materials']['deskphone_body'] = {'c': '#d8d1bf', 'e': 0}; out['materials']['deskphone_dark'] = {'c': '#2a2826', 'e': 0}
    out['models']['deskphone'] = {'nodes': [{'name': 'deskphone', 'parent': None, 'pos': [0, 0, 0], 'parts': parts}], 'anchors': {},
                                  'size': [round((hi[0] - lo[0])*k, 3), round((hi[2] - lo[2])*k, 3), round((hi[1] - lo[1])*k, 3)]}
    print('PHONE', {m: len(p['i'])//3 for m, p in parts.items()}, 'size', out['models']['deskphone']['size'])
os.makedirs(os.path.dirname(OUT), exist_ok=True)
with open(OUT, 'w') as fh:
    fh.write('// Made by blender/use_items.py from your flashlight, camera, cryptometer, tire and roof camera .blend files.\n')
    fh.write('window.ITEM_MODELS = ' + json.dumps(out, separators=(',', ':')) + ';\n')
print('EXPORTED', OUT)
