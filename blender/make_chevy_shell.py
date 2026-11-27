# Turns the Chevy Express cargo van you downloaded from Sketchfab (Downloads/2003_chevrolet_express_gmc_savana_2500_cargo_van.zip)
# into a van body for make_truck.py: the body, plus the two back doors cut out of it so they can swing open.
#   "C:\Program Files\Blender Foundation\Blender 4.4\blender.exe" --background --python blender/make_chevy_shell.py
# Saves Downloads/"chevy shell.blend". make_truck.py picks it up (it's first in its VANS list), then run use_truck.py.
#
# Model: "2003 Chevrolet Express GMC Savana 2500 Cargo Van" by Ddiaz Design, CC-BY-4.0
# https://sketchfab.com/3d-models/2003-chevrolet-express-gmc-savana-2500-cargo-van-ed2a0b37a01e4e51ba5b82c35d4a9dae
import bpy, bmesh, os, zipfile, tempfile, math
from mathutils import Vector, Matrix

DL = os.path.join(os.path.expanduser('~'), 'Downloads')
ZIP = os.path.join(DL, '2003_chevrolet_express_gmc_savana_2500_cargo_van.zip')
OUT = os.path.join(DL, 'chevy shell.blend')
KXY, KZ = 1.25, 1.4          # 25% bigger to match your van's width, and 40% taller so you can stand up in the back
FLOOR = 0.11                 # height of the cargo floor in the downloaded model (its metres)
REAR_Y = 2.59                # its back doors

tmp = tempfile.mkdtemp(prefix='chevy_')
with zipfile.ZipFile(ZIP) as z:
    for n in z.namelist():
        if n.endswith(('.gltf', '.bin', '.png')) and '..' not in n: z.extract(n, tmp)
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=os.path.join(tmp, 'scene.gltf'))

# which part of the model each piece is, and what it should be called for make_truck.py
def kind(name):
    n = name.lower()
    if any(k in n for k in ('cal_', 'badge', 'licenseplat', 'interior')) or n.startswith('cg:w'): return None   # badges, plate, its seats and wheels: the game has its own
    for key, k in (('carpaint', 'BODY'), ('chassis', 'UNDER'), ('glassopaque', 'GLASS'), ('grille', 'GRILLE'), ('lightglass_max', 'TAIL'),
                   ('lightglass_.001', 'LIGHTGLASS'), ('lightglass_', 'MARKER'), ('trafficlight_max', 'LAMP'), ('opaque_chro', 'TRIM')):
        if key in n: return k
    return 'TRIM'
COL = {'BODY': '#e6e1d3', 'UNDER': '#2a2a2c', 'GLASS': '#9fc3d6', 'GRILLE': '#1b1b1d', 'TAIL': '#8a1a12', 'MARKER': '#e0891e',
       'HEAD LIGHT': '#fff2c0', 'LAMP': '#b8bcc2', 'TRIM': '#1f1f21', 'INSIDE': '#6f5a44'}
mats = {}
def mat(n):
    if n not in mats:
        m = bpy.data.materials.new(n); c = int(COL[n][1:], 16)
        m.diffuse_color = (*[((v/255 + 0.055)/1.055)**2.4 for v in ((c >> 16) & 255, (c >> 8) & 255, c & 255)], 1); mats[n] = m
    return mats[n]
NAMES = ['BODY', 'UNDER', 'GLASS', 'GRILLE', 'TAIL', 'MARKER', 'HEAD LIGHT', 'LAMP', 'TRIM', 'INSIDE']

body, doorL, doorR = bmesh.new(), bmesh.new(), bmesh.new()
def in_door(c): return abs(c.x) < 0.79 and c.y > 2.33 and 0.1 < c.z < 1.5          # the back doors fill this box
for o in [o for o in bpy.context.scene.objects if o.type == 'MESH']:
    k = kind(o.name)
    if not k: continue
    bm = bmesh.new(); bm.from_mesh(o.data); bm.transform(o.matrix_world)
    bm.transform(Matrix.Diagonal((100, 100, 100, 1)))                               # the download is in centimetres
    for f in bm.faces:
        kk = k
        c = f.calc_center_median()
        if k == 'LIGHTGLASS': kk = 'HEAD LIGHT' if c.y < -2.3 and c.z < 0.6 else 'TAIL' if c.y > 2.2 else 'GLASS'   # this one is the headlights, tail lights AND windshield
        if k == 'GLASS' and abs(f.normal.y) > 0.7 and -0.9 < c.y < -0.5: kk = 'GONE'                               # a glass wall behind the seats: you walk through there
        f.material_index = NAMES.index(kk) if kk != 'GONE' else 99
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.material_index == 99], context='FACES')
    me = bpy.data.meshes.new('t'); bm.to_mesh(me); bm.free()
    tmpbm = bmesh.new(); tmpbm.from_mesh(me)
    door_faces = {f for f in tmpbm.faces if in_door(f.calc_center_median())}
    for side, dst in ((-1, doorL), (1, doorR)):
        part = tmpbm.copy()
        bmesh.ops.delete(part, geom=[f for f in part.faces if not (in_door(f.calc_center_median()) and (f.calc_center_median().x < 0) == (side < 0))], context='FACES')
        m2 = bpy.data.meshes.new('d'); part.to_mesh(m2); part.free(); dst.from_mesh(m2)
    bmesh.ops.delete(tmpbm, geom=list(door_faces), context='FACES')
    m3 = bpy.data.meshes.new('b'); tmpbm.to_mesh(m3); tmpbm.free(); body.from_mesh(m3)

# a cargo floor (the download is open underneath) and a back wall above the doors' top edge
lo = Vector([min(v.co[i] for v in body.verts) for i in range(3)]); hi = Vector([max(v.co[i] for v in body.verts) for i in range(3)])
def addbox(bm, x0, x1, y0, y1, z0, z1, m):
    r = bmesh.ops.create_cube(bm, size=1)
    bmesh.ops.transform(bm, matrix=Matrix.Translation(((x0+x1)/2, (y0+y1)/2, (z0+z1)/2)) @ Matrix.Diagonal((x1-x0, y1-y0, z1-z0, 1)), verts=r['verts'])
    for f in {f for v in r['verts'] for f in v.link_faces}: f.material_index = NAMES.index(m)
addbox(body, -0.96, 0.96, -1.3, REAR_Y - 0.03, FLOOR - 0.04, FLOOR, 'INSIDE')

# to the game's size and place: floor at z = 0, back of the doors at y = -3.1 once make_truck.py turns it round
ty = 3.1 - REAR_Y*KXY
M = Matrix.Translation((0, ty, -FLOOR*KZ)) @ Matrix.Diagonal((KXY, KXY, KZ, 1))
out_objs = []
for name, bm in (('body', body), ('door L', doorL), ('door R', doorR)):
    bm.transform(M)
    bmesh.ops.remove_doubles(bm, verts=bm.verts[:], dist=0.0005)
    for f in bm.faces: f.smooth = True
    for e in bm.edges: e.smooth = len(e.link_faces) == 2 and e.calc_face_angle(math.pi) < math.radians(35)
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    for n in NAMES: me.materials.append(mat(n))
    o = bpy.data.objects.new(name, me); out_objs.append(o)
for o in list(bpy.context.scene.objects): bpy.data.objects.remove(o)
for o in out_objs: bpy.context.scene.collection.objects.link(o)
for o in out_objs:
    vs = [v.co for v in o.data.vertices]
    print('PART', o.name, len(vs), 'verts', [round(min(v[i] for v in vs), 2) for i in range(3)], [round(max(v[i] for v in vs), 2) for i in range(3)])
bpy.ops.wm.save_as_mainfile(filepath=OUT)
print('SAVED', OUT)
