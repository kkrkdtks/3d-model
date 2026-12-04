"""Template table_pedestal: round / oval / rounded top on ONE central support (cone, cylinder, profiled column),
optional plate under the top and base plate on the floor.

Spec fields read (mm):
  sizes[].W D H                      W = D = diameter for round tops
  parts.top.shape                    round | oval | rounded | stadium           (round)
  parts.top.corner_r, edge, edge_size, thickness
  parts.top.ceramic.t / sub_t / sub_inset / sub_edge / sub_edge_size / sub_edge_lip   thin sheet on substrate
  parts.plate.d / t / edge           disc between column and top (0 = none)      (0 / 18)
  parts.column.section               round | square                               (round)
  parts.column.r_top / r_bottom      radius where it meets the plate / at the floor
  parts.column.profile               [[t, r_mm], ...] t: 0 floor .. 1 top (overrides r_top / r_bottom): hourglass, tulip ...
  parts.column.oval_ratio            depth / width of the column section for oval tables (1)
  parts.base.d / t / edge            base plate on the floor (0 = none: a cone standing directly on the floor)
  parts.plinth.h / inset             recessed plinth: the column stops h above the floor and stands on a ring that is set back
                                     by `inset` from the column's foot (0 = none). The shadow line at the floor of cone bases.
  details.glides.h / count / r / ring  small feet under the base (ring = radius of the circle they sit on)
Material roles: top, top_base, frame (column + plate + base), glide.

Per-size rule: the top's diameter changes; the pedestal stays the same unless a size sets overrides such as
"parts.column.r_bottom" (check the spec drawing: many brands use ONE base for all sizes; record what you saw).
Parts: Top, TopBase, Plate, Column, Plinth, Base, Glide_n.
"""
import math

from flib import parts as P
from flib.common import mm

TYPE = 'table'


def build(S, L):
    W, D, H = S.dims()
    g = S.m
    M = {r: L.get(S.material_spec(r, fb), r) for r, fb in (('top', None), ('top_base', 'frame'), ('frame', None), ('glide', None))}
    shape = S.get('parts.top.shape', 'round')
    corner_r = g('parts.top.corner_r', 60)
    edge, edge_size = S.get('parts.top.edge', 'square'), g('parts.top.edge_size', None)
    cer = S.get('parts.top.ceramic', None)
    if cer:
        cer_t, sub_t = g('parts.top.ceramic.t', 6), g('parts.top.ceramic.sub_t', 15)
        P.ceramic_top('Top', shape, W, D, H, cer_t, sub_t, g('parts.top.ceramic.sub_inset', 0), M['top'], M['top_base'], corner_r,
                      edge, edge_size, S.get('parts.top.ceramic.sub_edge', 'square'), g('parts.top.ceramic.sub_edge_size', None), n=96,
                      sub_edge_lip=g('parts.top.ceramic.sub_edge_lip', None))
        top_t = cer_t + sub_t
    else:
        top_t = g('parts.top.thickness', 25)
        P.top('Top', shape, W, D, H, top_t, M['top'], edge, edge_size, corner_r, n=96)
    z = H - top_t
    pd, pt = g('parts.plate.d', 0), g('parts.plate.t', 18)
    if pd > 0:
        P.top('Plate', 'round', pd, pd, z, pt, M['frame'], S.get('parts.plate.edge', 'bevel'), None, n=64)
        z -= pt
    gl_h = g('details.glides.h', 5)
    bd, bt = g('parts.base.d', 0), g('parts.base.t', 12)
    z0 = gl_h
    if bd > 0:
        P.top('Base', 'round', bd, bd, gl_h + bt, bt, M['frame'], S.get('parts.base.edge', 'bevel'), None, n=64)
        z0 += bt
    ph, pin = g('parts.plinth.h', 0), g('parts.plinth.inset', 12)
    r_foot_nominal = g('parts.column.r_bottom', 60)
    if ph > 0 and not bd:
        pr = (mm(S.get('parts.column.profile')[0][1]) if S.get('parts.column.profile', None) else r_foot_nominal) - pin
        pl = P.leg('Plinth', (0, 0, 0), (0, 0, ph + 0.001), M['frame'], S.get('parts.column.section', 'round'), [(0, pr), (1, pr)], seg=64, bevel=0.001)
        z0, gl_h = ph, 0.0               # the plinth stands on the floor; no separate glides
    else:
        pl = None
    prof = S.get('parts.column.profile', None)
    prof = [(t, mm(r)) for t, r in prof] if prof else None
    r_top, r_bot = g('parts.column.r_top', 60), g('parts.column.r_bottom', 60)
    col = P.leg('Column', (0, 0, z0), (0, 0, z), M['frame'], S.get('parts.column.section', 'round'), prof, r_bot, r_top, seg=64, bevel=0.004)
    ratio = float(S.get('parts.column.oval_ratio', 1.0))
    if ratio != 1.0:
        for ob in (col, pl):
            for v in (ob.data.vertices if ob else []):
                v.co.y *= ratio
    if gl_h > 0:
        n = int(S.get('details.glides.count', 4))
        r_ring = g('details.glides.ring', None) or (bd / 2 if bd else (prof[0][1] if prof else r_bot)) * 0.8
        gr = g('details.glides.r', 15)
        for i in range(n):
            a = math.pi / 4 + 2 * math.pi * i / n
            P.glide(f'Glide_{i + 1}', r_ring * math.cos(a), r_ring * math.sin(a) * ratio, gr, gl_h, M['glide'])
    return {'root': S.get('delivery.root_name', 'Table'), 'groups': {}, 'motions': [], 'notes': []}
