"""Render a GLB in a neutral product studio. Usage: render.py in.glb out.png [yaw_deg] [elev_deg] [samples] [res]
Model is normalised: centred on X/Y, floor at z=0 (sizes untouched)."""
import sys, math, bpy
from mathutils import Vector
IN, OUT = sys.argv[1], sys.argv[2]
YAW = float(sys.argv[3]) if len(sys.argv) > 3 else 35
ELEV = float(sys.argv[4]) if len(sys.argv) > 4 else 22
SPP = int(sys.argv[5]) if len(sys.argv) > 5 else 96
RES = int(sys.argv[6]) if len(sys.argv) > 6 else 1400

bpy.ops.wm.read_factory_settings(use_empty=True)
scn = bpy.context.scene
bpy.ops.import_scene.gltf(filepath=IN)
meshes = [o for o in scn.objects if o.type == 'MESH']
mn = Vector((1e9,) * 3); mx = Vector((-1e9,) * 3)
for o in meshes:
    for c in o.bound_box:
        w = o.matrix_world @ Vector(c)
        mn = Vector(map(min, mn, w)); mx = Vector(map(max, mx, w))
roots = [o for o in scn.objects if o.parent is None]
shift = Vector((-(mn.x + mx.x) / 2, -(mn.y + mx.y) / 2, -mn.z))
for r in roots: r.location += shift
size = mx - mn
print('SIZE_MM', [round(s * 1000) for s in size])

# floor shadow catcher
bpy.ops.mesh.primitive_plane_add(size=30)
fl = bpy.context.active_object; fl.is_shadow_catcher = True

# studio HDRI + soft key light
w = bpy.data.worlds.new('w'); scn.world = w; w.use_nodes = True
nt = w.node_tree; bg = nt.nodes['Background']
env = nt.nodes.new('ShaderNodeTexEnvironment'); env.image = bpy.data.images.load('/tmp/claude-0/s/tex/studio_small_09.hdr')
nt.links.new(env.outputs['Color'], bg.inputs['Color']); bg.inputs['Strength'].default_value = 0.9
bpy.ops.object.light_add(type='AREA', location=(-1.6, -2.0, 3.0))
k = bpy.context.active_object; k.data.energy = 170; k.data.size = 4.0
k.rotation_euler = (Vector((0, 0, 0.5)) - k.location).to_track_quat('-Z', 'Y').to_euler()

# camera
diag = size.length
cam_d = diag * 2.9
yaw, el = math.radians(YAW), math.radians(ELEV)
import os
tgt = Vector((0, 0, size.z * 0.45))
if os.environ.get('TGT'): tgt = Vector([float(v) for v in os.environ['TGT'].split(',')])
pos = tgt + Vector((math.sin(yaw) * math.cos(el), -math.cos(yaw) * math.cos(el), math.sin(el))) * cam_d
bpy.ops.object.camera_add(location=pos)
cam = bpy.context.active_object; scn.camera = cam
cam.rotation_euler = (tgt - pos).to_track_quat('-Z', 'Y').to_euler()
cam.data.lens = float(os.environ.get('LENS', '85'))

scn.render.engine = 'CYCLES'; scn.cycles.device = 'CPU'
scn.cycles.samples = SPP; scn.cycles.use_denoising = True
scn.render.film_transparent = True
scn.render.resolution_x = RES; scn.render.resolution_y = int(RES * 0.75)
scn.view_settings.view_transform = 'AgX'; scn.view_settings.look = 'AgX - Base Contrast'
scn.render.filepath = OUT
bpy.ops.render.render(write_still=True)
print('RENDERED', OUT)
