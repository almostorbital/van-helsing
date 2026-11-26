# Smooths your van: rounds off the hard edges and shades it smooth. Your file is only read; the result is saved next to it
# as "<name> smooth.blend", which make_truck.py then uses as the van body.
#   "C:\Program Files\Blender Foundation\Blender 4.4\blender.exe" -b "%USERPROFILE%\Downloads\van better.blend" --python blender/smooth_van.py
import bpy, bmesh, math, os

ob = max((o for o in bpy.context.scene.objects if o.type == 'MESH'), key=lambda o: len(o.data.polygons))
me = ob.data
bpy.context.view_layer.objects.active = ob; ob.select_set(True)
if bpy.context.object.mode != 'OBJECT': bpy.ops.object.mode_set(mode='OBJECT')
# 1. apply your own modifiers, then clean up: weld doubles, point every face outward
for m in list(ob.modifiers): bpy.ops.object.modifier_apply(modifier=m.name)
bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
bm = bmesh.new(); bm.from_mesh(me)
bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.0005)
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
bm.to_mesh(me); bm.free()
# 2. round off every real corner (more than 30 degrees), so flat panels stay flat
bv = ob.modifiers.new('Smooth edges', 'BEVEL')
bv.width = 0.05; bv.segments = 2; bv.limit_method = 'ANGLE'; bv.angle_limit = math.radians(30)
bv.harden_normals = True; bv.miter_outer = 'MITER_ARC'; bv.use_clamp_overlap = True
# 3. smooth shading, with crisp edges kept where they should be
for p in me.polygons: p.use_smooth = True
bpy.ops.object.shade_auto_smooth(angle=math.radians(35))
wn = ob.modifiers.new('Weighted normals', 'WEIGHTED_NORMAL'); wn.keep_sharp = True
src = bpy.data.filepath
out = os.path.join(os.path.dirname(src), os.path.splitext(os.path.basename(src))[0] + ' smooth.blend')
bpy.ops.wm.save_as_mainfile(filepath=out, copy=True)
print('SAVED', out)
