"""Parametric MOMO extension table, built from the product page's spec (sr100 2905).
Run: bv/bin/python build_momo.py W D frame(walnut|cream) out.glb [out.blend]
All sizes in metres. Blender Z up; X = width, Y = depth, front = -Y.
"""
import sys, math, bpy, bmesh
from mathutils import Vector, Matrix

W = float(sys.argv[1]); D = float(sys.argv[2]); FRAME = sys.argv[3]; OUT = sys.argv[4]
BLEND = sys.argv[5] if len(sys.argv) > 5 else None
H = 0.750
WORK = '/tmp/claude-0/s/work/'
TEX = '/tmp/claude-0/s/tex/'

# ---- dimensions (mm read from product photos / spec drawing) ----
CER_T = 0.012          # 12T porcelain ceramic
SUB_T = 0.016          # MDF substrate under the ceramic
SUB_IN = 0.018         # substrate set back from the edge -> thin edge look
CORNER_R = 0.045       # rounded top corners
GAP = 0.0015           # split line between the two top halves
APRON_H = 0.085
APRON_T = 0.022
LEG_TOP_R = 0.0310
LEG_BOT_R = 0.0180
LEG_IN_X = 0.125
LEG_IN_Y = 0.095
SPLAY_X = math.radians(7.5)
SPLAY_Y = math.radians(5.0)
GLIDE_H = 0.006

bpy.ops.wm.read_factory_settings(use_empty=True)
scn = bpy.context.scene
scn.unit_settings.system = 'METRIC'

# ---------------- materials ----------------
def img(path, colorspace='sRGB'):
    im = bpy.data.images.load(path)
    im.colorspace_settings.name = colorspace
    return im

def pbr(name, col=None, nor=None, rough=None, mr=None, rough_val=0.5, metal=0.0, base=None, nor_strength=0.6):
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; b = nt.nodes['Principled BSDF']
    b.inputs['Roughness'].default_value = rough_val
    b.inputs['Metallic'].default_value = metal
    if base: b.inputs['Base Color'].default_value = (*base, 1)
    if col:
        t = nt.nodes.new('ShaderNodeTexImage'); t.image = img(col)
        nt.links.new(t.outputs['Color'], b.inputs['Base Color'])
    if nor:
        t = nt.nodes.new('ShaderNodeTexImage'); t.image = img(nor, 'Non-Color')
        nm = nt.nodes.new('ShaderNodeNormalMap'); nm.inputs['Strength'].default_value = nor_strength
        nt.links.new(t.outputs['Color'], nm.inputs['Color']); nt.links.new(nm.outputs['Normal'], b.inputs['Normal'])
    if rough:
        t = nt.nodes.new('ShaderNodeTexImage'); t.image = img(rough, 'Non-Color')
        mp = nt.nodes.new('ShaderNodeMapRange')
        mp.inputs['To Min'].default_value = 0.42; mp.inputs['To Max'].default_value = 0.72
        nt.links.new(t.outputs['Color'], mp.inputs['Value']); nt.links.new(mp.outputs['Result'], b.inputs['Roughness'])
    if mr:  # glTF style: G = roughness, B = metal
        t = nt.nodes.new('ShaderNodeTexImage'); t.image = img(mr, 'Non-Color')
        sp = nt.nodes.new('ShaderNodeSeparateColor')
        nt.links.new(t.outputs['Color'], sp.inputs['Color'])
        nt.links.new(sp.outputs['Green'], b.inputs['Roughness']); nt.links.new(sp.outputs['Blue'], b.inputs['Metallic'])
    return m

wood_col = WORK + ('walnut_col.jpg' if FRAME == 'walnut' else 'cream_col.jpg')
M_WOOD = pbr('Frame_' + FRAME, col=wood_col, nor=TEX + 'american_walnut_veneer_nor_gl.jpg',
             rough=TEX + 'american_walnut_veneer_rough.jpg', nor_strength=0.35)
M_CER = pbr('Top_Ceramic_SandBeige', col=WORK + 'ceramic_col.jpg', mr=WORK + 'ceramic_mr.png')
M_SUB = pbr('Top_Substrate', base=(0.13, 0.12, 0.11), rough_val=0.8)
M_METAL = pbr('Slide_Metal', base=(0.18, 0.18, 0.19), rough_val=0.35, metal=1.0)
M_GLIDE = pbr('Glide_Felt', base=(0.35, 0.34, 0.33), rough_val=0.9)

# ---------------- helpers ----------------
def new_obj(name, bm, mat):
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    ob = bpy.data.objects.new(name, me); scn.collection.objects.link(ob)
    me.materials.append(mat)
    return ob

def rrect_outline(x0, x1, y0, y1, r, round_left=True, round_right=True, seg=10):
    pts = []
    def arc(cx, cy, a0):
        for i in range(seg + 1):
            a = math.radians(a0 + 90 * i / seg); pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    if round_right: arc(x1 - r, y0 + r, -90); arc(x1 - r, y1 - r, 0)
    else: pts += [(x1, y0), (x1, y1)]
    if round_left: arc(x0 + r, y1 - r, 90); arc(x0 + r, y0 + r, 180)
    else: pts += [(x0, y1), (x0, y0)]
    return pts

def slab(name, pts, z0, z1, mat, bevel=0.0, seg=3):
    bm = bmesh.new()
    vs = [bm.verts.new((x, y, z0)) for x, y in pts]
    f = bm.faces.new(vs)
    ext = bmesh.ops.extrude_face_region(bm, geom=[f])
    for v in [e for e in ext['geom'] if isinstance(e, bmesh.types.BMVert)]: v.co.z = z1
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    ob = new_obj(name, bm, mat)
    if bevel:
        md = ob.modifiers.new('bevel', 'BEVEL'); md.width = bevel; md.segments = seg
        md.limit_method = 'ANGLE'; md.angle_limit = math.radians(40); md.harden_normals = True
    return ob

def box(name, c, s, mat, bevel=0.0015):
    bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts: v.co = Vector((v.co.x * s[0] + c[0], v.co.y * s[1] + c[1], v.co.z * s[2] + c[2]))
    ob = new_obj(name, bm, mat)
    if bevel:
        md = ob.modifiers.new('bevel', 'BEVEL'); md.width = bevel; md.segments = 2; md.harden_normals = True
    return ob

def box_uv(ob, grain='x', tile=0.5):
    """World-metre box projection; wood grain (image u) runs along `grain`."""
    me = ob.data; uv = me.uv_layers.new(name='UVMap')
    mw = ob.matrix_world
    for poly in me.polygons:
        n = mw.to_3x3() @ poly.normal
        ax = max(range(3), key=lambda i: abs(n[i]))
        for li in poly.loop_indices:
            p = mw @ me.vertices[me.loops[li].vertex_index].co
            others = [i for i in range(3) if i != ax]
            g = {'x': 0, 'y': 1, 'z': 2}[grain]
            if g in others:
                u = p[g]; v = p[[o for o in others if o != g][0]]
            else:
                u, v = p[others[0]], p[others[1]]
            uv.data[li].uv = (u / tile, v / tile)

def smooth(ob):
    for p in ob.data.polygons: p.use_smooth = True

# ---------------- top (two halves, extension split in the middle) ----------------
z_top = H; z_cer = H - CER_T; z_sub = z_cer - SUB_T
import os
EXT = float(os.environ.get('EXT', '0')) or W      # opened width (e.g. 1.2) -> halves slide out, leaf in the middle
sh = (EXT - W) / 2
for side, (x0, x1) in (('L', (-W / 2 - sh, -GAP / 2 - sh)), ('R', (GAP / 2 + sh, W / 2 + sh))):
    pts = rrect_outline(x0, x1, -D / 2, D / 2, CORNER_R, round_left=(side == 'L'), round_right=(side == 'R'))
    c = slab(f'Top_{side}', pts, z_cer, z_top, M_CER, bevel=0.0025, seg=4)
    box_uv(c, 'x', tile=0.8)
    xs0 = x0 + (SUB_IN if side == 'L' else 0.0); xs1 = x1 - (SUB_IN if side == 'R' else 0.0)
    sp = rrect_outline(xs0, xs1, -D / 2 + SUB_IN, D / 2 - SUB_IN, CORNER_R - SUB_IN * 0.6,
                       round_left=(side == 'L'), round_right=(side == 'R'))
    s = slab(f'TopBase_{side}', sp, z_sub, z_cer, M_SUB, bevel=0.002); box_uv(s)

if sh > 0:
    lw = 2 * sh - 2 * GAP
    c = slab('Top_Leaf', rrect_outline(-lw / 2, lw / 2, -D / 2, D / 2, 0.001, False, False), z_cer, z_top, M_CER, bevel=0.0025, seg=4)
    box_uv(c, 'x', tile=0.8)
    s = slab('TopBase_Leaf', rrect_outline(-lw / 2, lw / 2, -D / 2 + SUB_IN, D / 2 - SUB_IN, 0.001, False, False), z_sub, z_cer, M_SUB, bevel=0.002); box_uv(s)
# pull tab under the front edge (visible in the spec drawing)
tab = box('PullTab', (0.0, -D / 2 + SUB_IN + 0.012, z_sub - 0.006), (0.22, 0.025, 0.012), M_CER, bevel=0.003)
box_uv(tab, 'x', tile=0.8)

# ---------------- legs ----------------
leg_len = (z_sub - GLIDE_H) / math.cos(math.hypot(SPLAY_X, SPLAY_Y))
leg_objs = []
for sx in (-1, 1):
    for sy in (-1, 1):
        top = Vector((sx * (W / 2 - LEG_IN_X), sy * (D / 2 - LEG_IN_Y), z_sub))
        bm = bmesh.new()
        bmesh.ops.create_cone(bm, cap_ends=True, segments=40, radius1=LEG_BOT_R, radius2=LEG_TOP_R, depth=1.0)
        for v in bm.verts:  # cone centred at 0; move so top at z=0, bottom at z=-1 then scale length
            v.co.z = (v.co.z - 0.5) * leg_len
        # tilt outward: bottom moves outward (+sx in x, +sy in y)
        rot = Matrix.Rotation(-sx * SPLAY_X, 4, 'Y') @ Matrix.Rotation(sy * SPLAY_Y, 4, 'X')
        bmesh.ops.transform(bm, matrix=Matrix.Translation(top) @ rot, verts=bm.verts)
        # trim top flat at z_sub
        for v in bm.verts:
            if v.co.z > z_sub: v.co.z = z_sub
        ob = new_obj(f'Leg_{"L" if sx < 0 else "R"}{"F" if sy < 0 else "B"}', bm, M_WOOD)
        md = ob.modifiers.new('bevel', 'BEVEL'); md.width = 0.003; md.segments = 3
        md.limit_method = 'ANGLE'; md.angle_limit = math.radians(50); md.harden_normals = True
        smooth(ob); box_uv(ob, 'z', tile=0.5)
        leg_objs.append(ob)
        # glide at the foot
        foot = ob.matrix_world @ min((v.co for v in ob.data.vertices), key=lambda c: c.z)
        g = bmesh.new(); bmesh.ops.create_cone(g, cap_ends=True, segments=32, radius1=LEG_BOT_R * 0.85,
                                               radius2=LEG_BOT_R * 0.92, depth=GLIDE_H)
        for v in g.verts: v.co += Vector((foot.x, foot.y, GLIDE_H / 2))
        go = new_obj(ob.name + '_Glide', g, M_GLIDE); smooth(go)

# ---------------- apron rails (between leg tops, flush under the top) ----------------
ax_out = W / 2 - LEG_IN_X; ay_out = D / 2 - LEG_IN_Y
rz = z_sub - APRON_H / 2
off = LEG_TOP_R - APRON_T / 2 - 0.004   # rail face slightly inside the leg's outer face
for sy in (-1, 1):
    r = box(f'Rail_{"F" if sy < 0 else "B"}', (0, sy * (ay_out + off), rz), (2 * ax_out, APRON_T, APRON_H), M_WOOD)
    box_uv(r, 'x')
for sx in (-1, 1):
    r = box(f'Rail_{"L" if sx < 0 else "R"}', (sx * (ax_out + off), 0, rz), (APRON_T, 2 * ay_out, APRON_H), M_WOOD)
    box_uv(r, 'y')

# extension slides (metal runners inside the apron)
for sy in (-1, 1):
    y = sy * (ay_out - 0.06)
    s = box(f'Slide_{"F" if sy < 0 else "B"}', (0, y, z_sub - 0.012), (W - 2 * LEG_IN_X - 0.06, 0.03, 0.022), M_METAL, 0.001)
    box_uv(s)
# stored leaf (folded under the top, between the slides)
lf = None if sh > 0 else box('Leaf_Stored', (0, 0, z_sub - 0.028), (min(0.30, (W - 0.6) + 0.05), 2 * ay_out - 0.20, 0.028), M_SUB, 0.002)
if lf: box_uv(lf)

for ob in scn.objects:
    if ob.type == 'MESH' and ob.name.startswith(('Top_', 'TopBase', 'PullTab', 'Rail', 'Slide', 'Leaf')):
        smooth(ob)

# ---------------- apply modifiers, group, export ----------------
bpy.ops.object.select_all(action='SELECT')
for ob in scn.objects:
    bpy.context.view_layer.objects.active = ob
    for md in list(ob.modifiers): bpy.ops.object.modifier_apply(modifier=md.name)
root = bpy.data.objects.new('MOMO_table', None); scn.collection.objects.link(root)
for ob in scn.objects:
    if ob is not root: ob.parent = root

tris = sum(sum(len(p.vertices) - 2 for p in o.data.polygons) for o in scn.objects if o.type == 'MESH')
print('TRIS', tris, 'OBJECTS', len([o for o in scn.objects if o.type == 'MESH']))
if BLEND: bpy.ops.wm.save_as_mainfile(filepath=BLEND)
bpy.ops.export_scene.gltf(filepath=OUT, export_format='GLB', export_image_format='JPEG',
                          export_jpeg_quality=88, export_apply=True)
print('EXPORTED', OUT)
