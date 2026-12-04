"""Template rug: a flat rug / mat = one thin slab with a soft edge, optional edge binding, optional pattern photo.

Spec fields read (mm):
  sizes[].W D H                      W x D = outline, H = pile height (total thickness, usually 8 - 25)
  parts.rug.shape                    rect | rounded | round | oval | stadium            (rect)
  parts.rug.corner_r                 corner radius for rounded (30)
  parts.rug.edge_r                   rounding of the top edge (40 % of H)
  parts.rug.binding_w                flat binding tape around the edge, width seen from above (0 = none)
  parts.rug.image / image_crop       a straight TOP-VIEW photo of the rug from the page (path inside the job folder,
                                     crop [x0, y0, x1, y1]): mapped ONCE over the whole top, so the real pattern shows.
                                     Use it only for a photo taken from straight above with even light; otherwise leave it out.
Material roles: pile (the rug surface: a library fabric such as fabric-teddy / fabric-chenille / fabric-tweed with a hex;
its structure is kept as the normal map when a pattern photo is used), binding (falls back to pile).

Per-size rule: W and D change the outline only; pile height, edge and binding stay. A pattern photo is stretched to
the new outline (fine for plain or evenly patterned rugs, WRONG for rugs whose pattern is re-drawn per size: say so).
NOT YET: fringes / tassels, shaggy long pile (needs hair cards), folds and wrinkles, rugs lying over other furniture.
Parts: Rug, Rug_Binding.
"""
import os

import bpy

from flib import parts as P

TYPE = 'rug'


def build(S, L):
    W, D, H = S.dims()
    g = S.m
    Mp = L.get(S.material_spec('pile'), 'pile')
    shape = S.get('parts.rug.shape', 'rect')
    cr = g('parts.rug.corner_r', 30)
    er = g('parts.rug.edge_r', None) or H * 0.4
    bw = g('parts.rug.binding_w', 0)
    Hp = H - (0.001 if bw > 0 else 0.0)     # the binding tape stands 1 mm proud of the pile; the TAPE top is the page height
    rug = P.top('Rug', shape, W, D, Hp, Hp, Mp, 'roundover', min(er, Hp * 0.9), cr, n=96)
    notes = []
    img = S.get('parts.rug.image', None)
    if img:
        from PIL import Image
        src = os.path.join(S.job_dir, img)
        crop = S.get('parts.rug.image_crop', None)
        im = Image.open(src).convert('RGB')
        if crop:
            im = im.crop(tuple(crop))
        k = 1024 / max(im.size)
        if k < 1:
            im = im.resize((max(8, round(im.width * k)), max(8, round(im.height * k))), Image.LANCZOS)
        dst = os.path.join(S.job_dir, 'build', '_tex', 'rug_pattern.jpg')
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        im.save(dst, quality=92)
        m = Mp.bmat.copy()
        m.name = 'pile_pattern'
        nt = m.node_tree
        b = nt.nodes['Principled BSDF']
        t = nt.nodes.new('ShaderNodeTexImage')
        t.image = bpy.data.images.load(dst, check_existing=True)
        uvn = nt.nodes.new('ShaderNodeUVMap')
        uvn.uv_map = 'Pattern'
        nt.links.new(uvn.outputs['UV'], t.inputs['Vector'])
        for ln in list(b.inputs['Base Color'].links):
            nt.links.remove(ln)
        nt.links.new(t.outputs['Color'], b.inputs['Base Color'])
        m['material'] = f"photo:{os.path.basename(img)}"
        if 'colorHex' in m:
            del m['colorHex']
        rug.data.materials[0] = m
        uv = rug.data.uv_layers.new(name='Pattern')          # second UV set: the photo once over the whole outline
        for poly in rug.data.polygons:
            for li in poly.loop_indices:
                p = rug.data.vertices[rug.data.loops[li].vertex_index].co
                uv.data[li].uv = ((p.x + W / 2) / W, (p.y + D / 2) / D)
        notes.append(f'pattern photo {os.path.basename(img)} mapped once over {W * 1000:.0f} x {D * 1000:.0f} mm (stretched to each size)')
    if bw > 0:
        Mb = L.get(S.material_spec('binding', 'pile'), 'binding')
        ring = [(x, y, H * 0.5) for x, y in P.outline(shape, W - bw, D - bw, cr, 0.0, 8, 96)]
        from mathutils import Vector
        P.sweep('Rug_Binding', [Vector(p) for p in ring], Mb, rect=(bw, H), up=(0, 0, 1), closed=True, grain='x')
    return {'root': S.get('delivery.root_name', 'Rug'), 'groups': {}, 'motions': [], 'notes': notes}
