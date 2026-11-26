# Turns your Blender truck into the game's van body (models/truck.js). Your .blend file is only read, never changed.
# After changing the truck in Blender, save it to Downloads (any name starting with "truck") and run this again:
#   "C:\Program Files\Blender Foundation\Blender 4.4\blender.exe" --background --python blender/use_truck.py
# It uses the newest Downloads/truck*.blend. Front of the truck points along Blender +Y.
# Two ways to mark the back doors:
#   - objects named "door L ..." and "door R ..." (what make_truck.py does; any number of objects per door), or
#   - one single mesh where the two small loose pieces are the doors (how your hand-made trucks are built).
# Objects whose name starts with "cut" (hole cutters) and objects hidden from rendering are skipped.
# A cutter named "cut side doorway ..." also tells the game you can walk through that hole.
import bpy, bmesh, os, json, glob

DL = os.path.join(os.path.expanduser('~'), 'Downloads')
SRC = max((f for f in glob.glob(os.path.join(DL, 'truck*.blend')) if os.path.isfile(f)), key=os.path.getmtime)
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'models', 'truck.js')

bpy.ops.wm.open_mainfile(filepath=SRC)
dg = bpy.context.evaluated_depsgraph_get()

NORMALS = {}   # id(point) -> smooth-shading normal, for parts shaded smooth in Blender

def triangles(obj):
    """World-space triangles of an object with its modifiers (cut-outs, bevels) applied: [(material, (p0, p1, p2)), ...]"""
    ev = obj.evaluated_get(dg); me = ev.to_mesh()
    names = [m.name if m else 'none' for m in me.materials] or ['none']
    mw = obj.matrix_world; nm = mw.to_3x3().inverted().transposed()
    me.calc_loop_triangles()
    cn = me.corner_normals
    out = []
    for lt in me.loop_triangles:
        ps = tuple(mw @ me.vertices[i].co for i in lt.vertices)
        if lt.use_smooth:
            for p, li in zip(ps, lt.loops): NORMALS[id(p)] = (nm @ cn[li].vector).normalized()
        out.append((names[min(lt.material_index, len(names) - 1)], ps))
    ev.to_mesh_clear(); return out

def loose_pieces(tris):
    """Split triangles into connected pieces (sharing vertex positions)."""
    key = lambda p: (round(p.x, 4), round(p.y, 4), round(p.z, 4))
    parent = {}
    def find(a):
        while parent.setdefault(a, a) != a: parent[a] = parent[parent[a]]; a = parent[a]
        return a
    for _, ps in tris:
        a = find(key(ps[0]))
        for p in ps[1:]: parent[find(key(p))] = a
    groups = {}
    for t in tris: groups.setdefault(find(key(t[1][0])), []).append(t)
    return sorted(groups.values(), key=len, reverse=True)

meshes = [o for o in bpy.context.scene.objects
          if o.type == 'MESH' and not o.hide_render and not o.name.lower().startswith('cut')]
door_objs = {}
for o in meshes:
    w = o.name.split()
    if w and w[0].lower() == 'door' and len(w) > 1: door_objs.setdefault(w[1].upper(), []).append(o)

if len(door_objs) >= 2:
    body = [t for o in meshes if o not in sum(door_objs.values(), []) for t in triangles(o)]
    doors = [[t for o in objs for t in triangles(o)] for objs in door_objs.values()]
    named_doors = True
else:
    named_doors = False
    biggest = max(meshes, key=lambda o: len(o.data.polygons))
    pieces = loose_pieces(triangles(biggest))
    body, doors = pieces[0], pieces[1:3]
    body += [t for o in meshes if o is not biggest for t in triangles(o)]

pts = lambda tris, mats=None: [p for m, ps in tris if mats is None or m in mats for p in ps]
shell = pts(body, {'vehicle body'}) or pts(body)
floor = min(p.z for p in (pts(body, {'inside'}) or shell))          # the floor you stand on
front = max(p.y for p in pts(body))
# where the back doors close: named doors sit in place; loose-piece doors may be parked anywhere, so use the body's back
rear = max(p.y for d in doors for p in pts(d)) if named_doors else min(p.y for p in shell)
mid = (rear + front) / 2

def pack(tris, ox, oy, normals=None):
    out = {}
    smooth = {m for m, ps in tris if any(id(p) in NORMALS for p in ps)}
    for m, ps in tris:
        arr = out.setdefault(m, [])
        for p in ps:  # Blender (x, y, z) -> game (x, z, -y): game forward is -Z, up is +Y
            arr += [round(p.x - ox, 3), round(p.z - floor, 3), round(-(p.y - oy), 3)]
        if normals is not None and m in smooth:   # smooth shading: one normal per corner
            n = normals.setdefault(m, [])
            if len(n) < len(arr) - 9: n += [0] * (len(arr) - 9 - len(n))   # (never happens: smooth parts are packed in order)
            for p in ps:
                v = NORMALS.get(id(p)) or (ps[1] - ps[0]).cross(ps[2] - ps[0]).normalized()
                n += [round(v.x, 2), round(v.z, 2), round(-v.y, 2)]
    return out

def srgb(c):
    c = max(0.0, min(1.0, c))
    return round(255 * (12.92 * c if c <= 0.0031308 else 1.055 * c ** (1 / 2.4) - 0.055))
mats = {}
for m in bpy.data.materials:
    bsdf = m.node_tree.nodes.get('Principled BSDF') if m.use_nodes and m.node_tree else None
    col = bsdf.inputs['Base Color'].default_value if bsdf else m.diffuse_color
    mats[m.name] = '#%02x%02x%02x' % tuple(srgb(col[i]) for i in range(3))

data = {'materials': mats, 'normals': {}, 'doors': []}
data['body'] = pack(body, 0, mid, data['normals'])
for d in doors:
    dp = pts(d)
    side = -1 if sum(p.x for p in dp) < 0 else 1
    hx = min(p.x for p in dp) if side < 0 else max(p.x for p in dp)   # hinge on the outer edge
    fy = max(p.y for p in dp)                                          # the face that meets the body
    dn = {}
    data['doors'].append({'side': side, 'hinge': round(hx, 3), 'z': round(-(fy - mid), 3), 'tris': pack(d, hx, fy, dn), 'normals': dn})
data['doors'].sort(key=lambda d: d['side'])
# walk-through doorways in the sides: cutters named "cut side doorway ..." (the game lets you walk through these)
data['openings'] = []
for o in bpy.context.scene.objects:
    if o.type == 'MESH' and o.name.lower().startswith('cut side doorway'):
        cs = [o.matrix_world @ v.co for v in o.data.vertices]
        ys = [-(c.y - mid) for c in cs]
        data['openings'].append({'x0': round(min(c.x for c in cs), 3), 'x1': round(max(c.x for c in cs), 3), 'z0': round(min(ys), 3), 'z1': round(max(ys), 3)})
top = max(p.z for p in shell)
walls_ = [p for p in shell if p.z < top - 0.35] or shell
data['size'] = {'halfWidth': round(max(abs(p.x) for p in walls_), 3), 'height': round(max(p.z for p in shell) - floor, 3),
                'front': round(-(front - mid), 3), 'rear': round(-(rear - mid), 3)}
# wheel arches found by make_truck.py (game z)
sc = bpy.context.scene
if 'arch_front' in sc: data['arches'] = {'f': round(-(sc['arch_front'] - mid), 3), 'r': round(-(sc['arch_rear'] - mid), 3)}
os.makedirs(os.path.dirname(OUT), exist_ok=True)
with open(OUT, 'w') as fh:
    fh.write('// Made by blender/use_truck.py from "%s". Run that script again after editing the truck.\n' % os.path.basename(SRC))
    fh.write('window.TRUCK_MODEL = ' + json.dumps(data, separators=(',', ':')) + ';\n')
print('EXPORTED', os.path.basename(SRC), data['size'], 'doors', len(doors), {k: len(v) // 9 for k, v in data['body'].items()})
