# Turns YOUR held-item models (Downloads/flashlight.blend, camera.blend, cryptometer.blend) into models/items.js.
# Your files are only read. Each model is simplified (they're very detailed), turned to face forward in your hand,
# and scaled to real size. Run it again after you change one:
#   "C:\Program Files\Blender Foundation\Blender 4.4\blender.exe" --background --python blender/use_items.py
import bpy, bmesh, os, json, math
from mathutils import Matrix

DL = os.path.join(os.path.expanduser('~'), 'Downloads')
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'models', 'items.js')
# file, game name, which way the front points in your file (turned to face away from you), real length in metres, colour
ITEMS = [
    ('flashlight.blend', 'flash', 'Y', 0.24, '#2b2e33'),     # the light end points +Y
    ('camera.blend', 'camera', 'X', 0.15, '#1f2023'),        # the lens points +X
    ('cryptometer.blend', 'emf', '-X', 0.2, '#c9a24a'),      # the bar windows face +X: turned toward you
]
TARGET_TRIS = 3500
G = lambda v: (v[0], v[2], -v[1])                           # Blender (x, y, z) -> game (x, z, -y)

out = {'materials': {}, 'models': {}}
for fname, name, front, length, colour in ITEMS:
    path = os.path.join(DL, fname)
    if not os.path.exists(path): print('MISSING', path); continue
    bpy.ops.wm.open_mainfile(filepath=path)
    meshes = [o for o in bpy.context.scene.objects if o.type == 'MESH']
    bm = bmesh.new()
    for o in meshes:
        tmp = bmesh.new(); tmp.from_mesh(o.data); tmp.transform(o.matrix_world)
        me = bpy.data.meshes.new('t'); tmp.to_mesh(me); tmp.free(); bm.from_mesh(me)
    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    # simplify with Blender's own decimate
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    ob = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(ob)
    tris = len(me.polygons)
    if tris > TARGET_TRIS:
        md = ob.modifiers.new('simplify', 'DECIMATE'); md.ratio = TARGET_TRIS/tris
    dg = bpy.context.evaluated_depsgraph_get(); ev = ob.evaluated_get(dg); em = ev.to_mesh()
    # face forward: the front direction becomes Blender +Y (which is the game's -Z, away from you)
    rot = {'Y': Matrix.Identity(4), 'X': Matrix.Rotation(math.pi/2, 4, 'Z'), '-X': Matrix.Rotation(-math.pi/2, 4, 'Z')}[front]
    em.transform(rot)
    xs = [v.co for v in em.vertices]
    lo = [min(v[i] for v in xs) for i in range(3)]; hi = [max(v[i] for v in xs) for i in range(3)]
    size = max(hi[i] - lo[i] for i in range(3)); k = length/size
    centre = [(lo[i] + hi[i])/2 for i in range(3)]
    em.transform(Matrix.Scale(k, 4) @ Matrix.Translation([-c for c in centre]))
    for p in em.polygons: p.use_smooth = True
    em.calc_loop_triangles(); nrm = em.corner_normals
    P = {'p': [], 'n': [], 'i': []}; seen = {}
    for tri in em.loop_triangles:
        for li in tri.loops:
            v = em.vertices[em.loops[li].vertex_index].co; n = nrm[li].vector
            key = (round(v.x, 4), round(v.y, 4), round(v.z, 4), round(n.x, 2), round(n.y, 2), round(n.z, 2))
            if key not in seen:
                seen[key] = len(P['p'])//3; P['p'] += [round(c, 4) for c in G(key[:3])]; P['n'] += [round(c, 2) for c in G(key[3:])]
            P['i'].append(seen[key])
    mat = name + '_body'
    out['materials'][mat] = {'c': colour, 'e': 0}
    gb = [G(lo), G(hi)]
    out['models'][name] = {'nodes': [{'name': name, 'parent': None, 'pos': [0, 0, 0], 'parts': {mat: P}}], 'anchors': {},
                           'size': [round(abs(hi[i] - lo[i])*k, 4) for i in range(3)]}
    print('ITEM', name, tris, '->', len(P['i'])//3, 'tris', 'size', out['models'][name]['size'])
os.makedirs(os.path.dirname(OUT), exist_ok=True)
with open(OUT, 'w') as fh:
    fh.write('// Made by blender/use_items.py from your flashlight, camera and cryptometer .blend files.\n')
    fh.write('window.ITEM_MODELS = ' + json.dumps(out, separators=(',', ':')) + ';\n')
print('EXPORTED', OUT)
