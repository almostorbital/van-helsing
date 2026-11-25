# Prints what's in a .blend: objects, sizes, materials, loose pieces. Usage: blender -b --python inspect_any.py -- file.blend
import bpy, bmesh, sys, mathutils
bpy.ops.wm.open_mainfile(filepath=sys.argv[sys.argv.index('--') + 1])
for ob in bpy.context.scene.objects:
    line = ['OBJ', ob.name, ob.type, 'loc', tuple(round(v, 3) for v in ob.location), 'rot', tuple(round(v, 2) for v in ob.rotation_euler), 'dims', tuple(round(v, 3) for v in ob.dimensions)]
    if ob.type == 'MESH':
        line += ['mods', [m.type for m in ob.modifiers], 'faces', len(ob.data.polygons), 'mats', [m.name if m else None for m in ob.data.materials]]
    print(*line)
    if ob.type == 'MESH':
        bm = bmesh.new(); bm.from_mesh(ob.data); bm.transform(ob.matrix_world)
        names = [m.name if m else 'none' for m in ob.data.materials] or ['none']
        per = {}
        for f in bm.faces:
            n = names[min(f.material_index, len(names) - 1)]
            for v in f.verts:
                lo, hi = per.setdefault(n, [[1e9] * 3, [-1e9] * 3])
                for k in range(3): lo[k] = min(lo[k], v.co[k]); hi[k] = max(hi[k], v.co[k])
        for n, (lo, hi) in per.items(): print('   MAT', n, [round(x, 3) for x in lo], [round(x, 3) for x in hi])
for m in bpy.data.materials:
    b = m.node_tree.nodes.get('Principled BSDF') if m.use_nodes and m.node_tree else None
    print('MATERIAL', m.name, [round(x, 3) for x in (b.inputs['Base Color'].default_value if b else m.diffuse_color)],
          'emit', round(b.inputs['Emission Strength'].default_value, 2) if b else '', 'img', [n.image.name for n in (m.node_tree.nodes if m.node_tree else []) if n.type == 'TEX_IMAGE' and n.image])
