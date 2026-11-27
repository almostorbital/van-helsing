# Turns Downloads/"creatures.blend" (made by make_creatures.py, or edited by you) into the game's models/creatures.js.
#   "C:\Program Files\Blender Foundation\Blender 4.4\blender.exe" --background --python blender/use_creatures.py
# Every collection becomes one model. Objects keep their parent/child joints, so legs, wings and jaws can still move.
# "anchor.*" empties are exported as named spots (signs, lights).
import bpy, os, json, re
# Blender renames a second "head" to "head.001"; inside one model the names are unique, so drop that suffix
base = lambda n: re.sub(r'\.\d{3}$', '', n)
SRC = os.environ.get('CREATURES_BLEND') or os.path.join(os.path.expanduser('~'), 'Downloads', 'creatures.blend')
OUT = os.environ.get('CREATURES_JS') or os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'models', 'creatures.js')
bpy.ops.wm.open_mainfile(filepath=SRC)
dg = bpy.context.evaluated_depsgraph_get()
G = lambda v: (v[0], v[2], -v[1])          # Blender (x, y, z) -> game (x, z, -y)

def srgb(c):
    c = max(0.0, min(1.0, c)); return round(255*(12.92*c if c <= 0.0031308 else 1.055*c**(1/2.4) - 0.055))
mats = {}
for m in bpy.data.materials:
    bs = m.node_tree.nodes.get('Principled BSDF') if m.use_nodes and m.node_tree else None
    col = bs.inputs['Base Color'].default_value if bs else m.diffuse_color
    emit = bs.inputs['Emission Strength'].default_value if bs else 0
    mats[m.name] = {'c': '#%02x%02x%02x' % tuple(srgb(col[i]) for i in range(3)), 'e': 1 if emit > 0 else 0}

def mesh_parts(o):
    ev = o.evaluated_get(dg); me = ev.to_mesh()
    names = [m.name if m else 'none' for m in me.materials] or ['none']
    me.calc_loop_triangles()
    nrm = me.corner_normals
    parts = {}
    for tri in me.loop_triangles:
        P = parts.setdefault(names[min(tri.material_index, len(names) - 1)], {'p': [], 'n': [], 'i': [], 'k': {}})
        for li in tri.loops:
            v = me.vertices[me.loops[li].vertex_index].co; n = nrm[li].vector
            key = (round(v.x, 3), round(v.y, 3), round(v.z, 3), round(n.x, 2), round(n.y, 2), round(n.z, 2))
            idx = P['k'].get(key)
            if idx is None:
                idx = P['k'][key] = len(P['p'])//3
                P['p'] += [round(c, 3) for c in G(key[:3])]; P['n'] += [round(c, 2) for c in G(key[3:])]
            P['i'].append(idx)
    ev.to_mesh_clear()
    for P in parts.values(): del P['k']
    return parts

out = {'materials': mats, 'models': {}}
for coll in bpy.data.collections:
    ox, oy = coll.get('ox', 0), coll.get('oy', 0)
    nodes, anchors = [], {}
    objs = [o for o in coll.objects if o.type == 'MESH']
    for o in objs:
        loc = o.location if o.parent else o.location - type(o.location)((ox, oy, 0))
        nodes.append({'name': base(o.name), 'parent': base(o.parent.name) if o.parent else None, 'pos': [round(c, 3) for c in G(loc)], 'parts': mesh_parts(o)})
    for o in coll.objects:
        if o.type == 'EMPTY' and o.name.startswith('anchor.'):
            p = o.location - type(o.location)((ox, oy, 0))
            anchors.setdefault(o.name[7:].split('.')[0] if not o.name[7:].startswith('sign:') else o.name[7:], []).append({'pos': [round(c, 3) for c in G(p)], 'w': round(o.scale.x, 2), 'h': round(o.scale.z, 2)})
    out['models'][coll.name] = {'nodes': nodes, 'anchors': anchors}
os.makedirs(os.path.dirname(OUT), exist_ok=True)
with open(OUT, 'w') as fh:
    fh.write('// Made by blender/use_creatures.py from creatures.blend. Run it again after editing the models.\n')
    fh.write('window.CREATURE_MODELS = ' + json.dumps(out, separators=(',', ':')) + ';\n')
print('EXPORTED', {k: sum(len(p['i'])//3 for n in v['nodes'] for p in n['parts'].values()) for k, v in out['models'].items()})
