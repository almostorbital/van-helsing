# Turns the CRT TV you downloaded from Blend Swap (Downloads/"CRT TV.zip") into Downloads/"crt tv.blend",
# laid out like your tv.blend: one mesh, materials "body of tv" and "screen", the screen facing +X.
# make_truck.py then uses it for the big TV and both monitors in the van.
#   "C:\Program Files\Blender Foundation\Blender 4.4\blender.exe" --background --python blender/make_crt_tv.py
#
# Model: "CRT TV" by hecc (Blend Swap #92822), CC-BY. Its textures are from Poliigon.
import bpy, bmesh, os, zipfile, tempfile, math
from mathutils import Matrix, Vector

DL = os.path.join(os.path.expanduser('~'), 'Downloads')
ZIP, OUT = os.path.join(DL, 'CRT TV.zip'), os.path.join(DL, 'crt tv.blend')
TARGET_FACES = 2500

tmp = tempfile.mkdtemp(prefix='crt_')
with zipfile.ZipFile(ZIP) as z:
    name = next(n for n in z.namelist() if n.endswith('.blend') and '..' not in n)
    z.extract(name, tmp)
bpy.ops.wm.open_mainfile(filepath=os.path.join(tmp, name))
dg = bpy.context.evaluated_depsgraph_get()
bm = bmesh.new()
for o in [o for o in bpy.context.scene.objects if o.type == 'MESH' and o.name != 'Plane']:   # the floor it sits on stays behind
    me = o.evaluated_get(dg).to_mesh(); me.transform(o.matrix_world)
    names = [m.name if m else '' for m in me.materials]
    tmpbm = bmesh.new(); tmpbm.from_mesh(me)
    for f in tmpbm.faces: f.material_index = 1 if names[f.material_index] == 'Material.002' else 0   # Material.002 glows: that's the screen
    m2 = bpy.data.meshes.new('t'); tmpbm.to_mesh(m2); tmpbm.free(); bm.from_mesh(m2)
# turn it so the screen faces +X, sitting on its base, centred
scr = Vector()
for f in bm.faces:
    if f.material_index == 1: scr += f.normal*f.calc_area()
bm.transform(Matrix.Rotation(-math.atan2(scr.y, scr.x), 4, 'Z'))
bm.normal_update()
# square it up: the front of the case (the big flat faces pointing roughly +X) should face exactly +X
for _ in range(3):
    fr = Vector()
    for f in bm.faces:
        if f.normal.x > 0.8: fr += f.normal*f.calc_area()
    bm.transform(Matrix.Rotation(-math.atan2(fr.y, fr.x), 4, 'Z')); bm.normal_update()
print('FRONT', [round(x, 3) for x in fr.normalized()])
for f in bm.faces:   # only the glass facing the front is the screen (a little side piece uses the same material)
    if f.material_index == 1 and f.normal.x < 0.5: f.material_index = 0
lo = Vector([min(v.co[i] for v in bm.verts) for i in range(3)]); hi = Vector([max(v.co[i] for v in bm.verts) for i in range(3)])
bm.transform(Matrix.Translation((-(lo.x + hi.x)/2, -(lo.y + hi.y)/2, -lo.z)))
me = bpy.data.meshes.new('Cube'); bm.to_mesh(me); bm.free()
for o in list(bpy.data.objects): bpy.data.objects.remove(o)
for n, col in (('body of tv', (0.42, 0.39, 0.33, 1)), ('screen', (0.015, 0.02, 0.02, 1))):   # old beige plastic, dark glass
    m = bpy.data.materials.get(n) or bpy.data.materials.new(n); m.use_nodes = False; m.diffuse_color = col; me.materials.append(m)
tv = bpy.data.objects.new('Cube', me); bpy.context.scene.collection.objects.link(tv)
if len(me.polygons) > TARGET_FACES:   # lighter, for three of them in the van
    md = tv.modifiers.new('simplify', 'DECIMATE'); md.ratio = TARGET_FACES/len(me.polygons)
    bpy.context.view_layer.objects.active = tv; bpy.ops.object.modifier_apply(modifier=md.name)
for p in me.polygons: p.use_smooth = True
print('CRT', len(me.polygons), 'faces', 'size', [round(x, 2) for x in tv.dimensions], [m.name for m in me.materials])
for im in list(bpy.data.images): bpy.data.images.remove(im)   # the game doesn't use its textures; keeps the file small
bpy.ops.outliner.orphans_purge(do_recursive=True)
bpy.ops.wm.save_as_mainfile(filepath=OUT)
print('SAVED', OUT)
