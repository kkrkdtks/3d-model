"""Template hybrid_soft (mode "hybrid"): soft upholstery that cannot be rebuilt parametrically yet (sofas, armchairs,
upholstered beds).  Input = the owner's AI GLB AFTER she fixed size / material / colour in 가구스킨스튜디오.

What it does today (each step is listed in docs/HYBRID.md with its status):
  1. import the AI GLB (meshopt files are decoded first), drop node transforms, centre on the floor origin
  2. CHECK the size against the page (never rescale silently: a mismatch fails QC and goes back to the owner)
  3. cut away everything below hybrid.base_cut_mm (the AI's lumpy feet / base) and close the hole with a flat underside
  4. build new feet / legs parametrically from hybrid.legs (same generators as the hard-surface templates)
  5. keep the AI cushions and their baked texture untouched ("Body_AI"); optional triangle reduction to hybrid.target_tris
NOT YET (do not promise): size variants (a wider sofa = more seat modules), re-skinning the body per colour option
here (do that in the studio app before the hand-over), seam / piping clean-up, splitting cushions into separate parts,
recliner / headrest motions.

Spec fields read (mm):
  hybrid.input                       path of the AI GLB inside the job folder
  hybrid.normalize                   "studio" (default: input is already real size, only checked) | "tripo_raw" (raw AI export:
                                     drop the node yaw and scale UNIFORMLY to the page width; D and H are then checked)
  hybrid.front                       which way the input's front looks in glTF axes: "+z" (default) | "-z" | "+x" | "-x"
  hybrid.base_cut_mm                 remove the input below this height (0 = keep everything)
  hybrid.underside                   close the cut with a flat underside (true); built from strips that follow the cut outline
  hybrid.underside_inset / _strips   set back from the outline (12) / number of strips across the width (48)
  hybrid.target_tris                 reduce the body to about this many triangles (0 = keep)
  hybrid.legs.shape / r_top / r_bottom / h      new feet: round_taper | square_taper | tube ; h defaults to base_cut_mm
  hybrid.legs.positions              [[x, y], ...] foot centres in mm from the centre (y negative = front)
  hybrid.size_tolerance_mm           allowed difference between input and page size (10)
Material roles: legs, underside.
Parts: Body_AI, Underside, Leg_n.
"""
import math
import os
import subprocess

import bmesh
import bpy
from mathutils import Matrix, Vector

from flib import parts as P
from flib.common import PKG, bbox, mm

TYPE = 'hybrid'


def build(S, L):
    W, D, H = S.dims()
    src = os.path.join(S.job_dir, S.get('hybrid.input', required=True))
    plain = os.path.join(S.job_dir, 'build', 'hybrid_input_plain.glb')
    os.makedirs(os.path.dirname(plain), exist_ok=True)
    if not os.path.exists(plain) or os.path.getmtime(plain) < os.path.getmtime(src):
        subprocess.run(['node', os.path.join(PKG, 'tools', 'decode.mjs'), src, plain], check=True, cwd=PKG, capture_output=True)
    bpy.ops.import_scene.gltf(filepath=plain, merge_vertices=True)
    meshes = [o for o in bpy.context.scene.objects if o.type == 'MESH']
    bpy.ops.object.select_all(action='DESELECT')
    for o in meshes:
        o.select_set(True)
    bpy.context.view_layer.objects.active = meshes[0]
    raw = S.get('hybrid.normalize', 'studio') == 'tripo_raw'
    if raw:                                   # raw Tripo export: axis-aligned mesh under a node that carries a yaw
        bpy.ops.object.parent_clear(type='CLEAR')
        for o in meshes:
            o.rotation_mode = 'XYZ'
            o.rotation_euler = (0, 0, 0)
            o.location = (0, 0, 0)
            o.scale = (1, 1, 1)
    else:
        bpy.ops.object.parent_clear(type='CLEAR_KEEP_TRANSFORM')
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    if len(meshes) > 1:
        bpy.ops.object.join()
    body = bpy.context.view_layer.objects.active
    body.name = body.data.name = 'Body_AI'
    for o in [o for o in bpy.context.scene.objects if o is not body]:
        bpy.data.objects.remove(o)
    turn = {'+z': 0, '-z': 180, '+x': -90, '-x': 90}[S.get('hybrid.front', '+z')]
    if turn:
        body.data.transform(Matrix.Rotation(math.radians(turn), 4, 'Z'))
    mn, mx = bbox([body])
    if raw:                                   # uniform scale to the page width (what the studio app's 'keep proportions' does)
        body.data.transform(Matrix.Scale(W / (mx.x - mn.x), 4))
        mn, mx = bbox([body])
    body.data.transform(Matrix.Translation((-(mn.x + mx.x) / 2, -(mn.y + mx.y) / 2, -mn.z)))
    mn, mx = bbox([body])
    notes = [f'input size {1000 * (mx.x - mn.x):.0f} x {1000 * (mx.y - mn.y):.0f} x {1000 * mx.z:.0f} mm, '
             f'{sum(len(p.vertices) - 2 for p in body.data.polygons)} triangles']
    tol = S.m('hybrid.size_tolerance_mm', 10)
    for ax, got, want in (('W', mx.x - mn.x, W), ('D', mx.y - mn.y, D), ('H', mx.z, H)):
        if abs(got - want) > tol:
            notes.append(f'INPUT SIZE MISMATCH {ax}: input {got * 1000:.0f} mm, page {want * 1000:.0f} mm -> fix the size in the studio app first')

    cut = S.m('hybrid.base_cut_mm', 0)
    target = int(S.get('hybrid.target_tris', 0))
    bm = bmesh.new()
    bm.from_mesh(body.data)
    if cut > 0:
        geom = bm.verts[:] + bm.edges[:] + bm.faces[:]
        r = bmesh.ops.bisect_plane(bm, geom=geom, plane_co=(0, 0, cut), plane_no=(0, 0, 1), clear_inner=True)
    bm.to_mesh(body.data)
    bm.free()
    body.data.update()
    if target:
        tris = sum(len(p.vertices) - 2 for p in body.data.polygons)
        if tris > target:
            m = body.modifiers.new('dec', 'DECIMATE')
            m.ratio = target / tris
            bpy.context.view_layer.objects.active = body
            bpy.ops.object.modifier_apply(modifier='dec')
            notes.append(f'body reduced {tris} -> about {target} triangles')
    if cut > 0 and S.get('hybrid.underside', True):
        # flat underside slightly inside the cut outline: hides the open bottom from low camera angles
        low = [v.co for v in body.data.vertices if v.co.z < cut + 0.004]
        if low:
            # strips across the width, each as deep as the cut outline is there: follows L-shapes and rounded fronts
            # instead of a rectangle that would stick out of the sofa
            x0, x1 = min(c.x for c in low), max(c.x for c in low)
            n = max(8, int(S.get('hybrid.underside_strips', 48)))
            inset = S.m('hybrid.underside_inset', 12)
            w = (x1 - x0) / n
            bins = [[] for _ in range(n)]
            for c in low:
                bins[min(n - 1, int((c.x - x0) / w))].append(c.y)
            strips = []
            for i, ys in enumerate(bins):
                if len(ys) >= 2 and max(ys) - min(ys) > 2 * inset + 0.01:
                    sw = w - (inset if i in (0, n - 1) else 0.0)
                    xc = x0 + (i + 0.5) * w + (inset / 2 if i == 0 else -inset / 2 if i == n - 1 else 0.0)
                    strips.append(((xc, (min(ys) + max(ys)) / 2, cut + 0.004), (sw + 0.0004, max(ys) - min(ys) - 2 * inset, 0.006)))
            if strips:
                Mu = L.get(S.material_spec('underside') or {'material': 'paint-matte', 'hex': '#1E1D1C', 'hex_from': '기본값 (어두운 바닥판)'}, 'underside')
                P.boxes('Underside', strips, Mu, bevel=0.0)
    Ml = L.get(S.material_spec('legs'), 'legs')
    shape = S.get('hybrid.legs.shape', 'round_taper')
    r_top, r_bot = S.m('hybrid.legs.r_top', 25), S.m('hybrid.legs.r_bottom', 20)
    lh = S.m('hybrid.legs.h', None) or cut
    for i, (x, y) in enumerate(S.get('hybrid.legs.positions', [])):
        P.leg(f'Leg_{i + 1}', (mm(x), mm(y), 0), (mm(x), mm(y), lh + 0.004), Ml, 'square' if shape == 'square_taper' else 'round',
              None, r_bot if shape != 'tube' else r_top, r_top, seg=24)
    return {'root': S.get('delivery.root_name', 'Sofa'), 'groups': {}, 'motions': [], 'notes': notes, 'size_tol_mm': tol * 1000}
