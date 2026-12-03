"""Template bench_stool: backless seat = upholstered pad (or a wooden seat board) on four legs with apron rails.
Dining benches, entry benches, low stools, square / round ottoman-style stools on legs.

Spec fields read (mm / degrees):
  sizes[].W D H                      W x D = outline of the seat (the widest part), H = highest point of the seat
  parts.seat.type                    pad | board                      (pad = upholstered cushion, board = solid wooden seat)
  parts.seat.shape / corner_r / power   rounded | stadium | round | oval | superellipse | rect ; plan corner radius (120)
  parts.seat.t                       side height of the pad, or board thickness (65 / 30)
  parts.seat.crown / edge_r / bottom_r / belly / piping / seam      cushion details (see parts.pad)  (8 / 25 / 18 / 0 / - / -)
  parts.seat.edge / edge_size        edge profile of a board seat (roundover)
  parts.seat.board_t / board_inset   hard board visible under the pad, set in from the pad edge (0 = none / 15)
  parts.legs.shape                   round_taper | square_taper | turned | tube        (round_taper)
  parts.legs.r_top / r_bottom        radius (round) or half side (square)             (21 / 15)
  parts.legs.profile                 [[t, r_mm], ...] for turned legs
  parts.legs.inset_x / inset_y       leg axis at its top, measured in from the seat's edge (75 / 60)
  parts.legs.splay_x_deg / splay_y_deg   lean outwards along the length / the depth (0 / 0)
  parts.frame.type                   box | long | none : rails on all four sides, only the two long ones, or none (box)
  parts.frame.h / t / setback        rail height, thickness, set-back of the rail face from the leg face (40 / 20 / 0)
  parts.stretcher.z                  height of an H-stretcher between the leg pairs (0 = none)
  details.glides.h                   glide height under each leg (3); 0 = none
Material roles: seat (falls back to upholstery), frame (legs + rails), glide.

Per-size rule: W (and D) change the seat and the rails ONLY. Leg section, leg inset from the seat's ends, splay, rail
section and pad thickness stay the same for every size: a longer bench is the same bench with a longer seat.
QC: the feet must stay inside the seat outline (otherwise the bounding box is larger than the page size and QC fails;
reduce the splay or increase the inset, or give sizes[].basis + bbox_max with evidence).
NOT YET: backs and arms (use chair_frame for a back), storage benches (box with a lid), bar-stool foot rings, swivel.
Parts: Seat(+_Piping,_Seam), SeatBoard, Leg_LF/LB/RF/RB(+_Glide), Rail_F/B/L/R, Stretcher_L/R/Mid.
"""
import math

from flib import parts as P
from flib.common import mm

TYPE = 'chair'


def build(S, L):
    W, D, H = S.dims()
    g = S.m
    M = {r: L.get(S.material_spec(r, fb), r) for r, fb in (('seat', 'upholstery'), ('frame', None), ('glide', None))}
    notes, measures = [], {}
    stype = S.get('parts.seat.type', 'pad')
    shape = S.get('parts.seat.shape', 'rounded')
    cr = g('parts.seat.corner_r', 120)
    if stype == 'pad':
        st, crown = g('parts.seat.t', 65), g('parts.seat.crown', 8)
        objs = P.pad('Seat', W, D, st, M['seat'], shape, cr, float(S.get('parts.seat.power', 3.0)), crown, g('parts.seat.edge_r', 25),
                     g('parts.seat.belly', 0), bottom_r=g('parts.seat.bottom_r', 18), piping=g('parts.seat.piping', None),
                     seam=S.get('parts.seat.seam', None), n=72, grain='x')
        z_under = H - st - crown
        for o in objs:
            P.place(o, loc=(0, 0, z_under))
        bt = g('parts.seat.board_t', 0)
        if bt:
            bi = g('parts.seat.board_inset', 15)
            P.top('SeatBoard', shape if shape != 'superellipse' else 'rounded', W - 2 * bi, D - 2 * bi, z_under, bt, M['frame'], 'underround', None,
                  max(cr - bi, 0.005))
            z_under -= bt
    else:
        st = g('parts.seat.t', 30)
        P.top('Seat', shape, W, D, H, st, M['frame'], S.get('parts.seat.edge', 'roundover'), g('parts.seat.edge_size', None), cr)
        z_under = H - st

    # ---- legs
    lshape = S.get('parts.legs.shape', 'round_taper')
    r_top, r_bot = g('parts.legs.r_top', 21), g('parts.legs.r_bottom', 15)
    if lshape == 'tube':
        r_bot = r_top
    in_x, in_y = g('parts.legs.inset_x', 75), g('parts.legs.inset_y', 60)
    spx, spy = math.radians(S.get('parts.legs.splay_x_deg', 0)), math.radians(S.get('parts.legs.splay_y_deg', 0))
    gl = g('details.glides.h', 3)
    prof = S.get('parts.legs.profile', None)
    prof = [(t, mm(r)) for t, r in prof] if prof else None
    lh = z_under - gl
    ax, ay = W / 2 - in_x, D / 2 - in_y
    feet = {}
    for sx, sxn in ((-1, 'L'), (1, 'R')):
        for sy, syn in ((-1, 'F'), (1, 'B')):
            head = (sx * ax, sy * ay, z_under)
            foot = (head[0] + sx * math.tan(spx) * lh, head[1] + sy * math.tan(spy) * lh, gl)
            feet[sxn + syn] = (foot, head)
            P.leg(f'Leg_{sxn}{syn}', foot, head, M['frame'], 'square' if lshape == 'square_taper' else 'round', prof, r_bot, r_top, seg=24)
            if gl > 0:
                P.glide(f'Leg_{sxn}{syn}_Glide', foot[0], foot[1], r_bot * 0.85, gl, M['glide'])
    reach_x = ax + math.tan(spx) * lh + r_bot
    reach_y = ay + math.tan(spy) * lh + r_bot
    if reach_x > W / 2 + 1e-5 or reach_y > D / 2 + 1e-5:
        notes.append(f'feet reach {reach_x * 2000:.0f} x {reach_y * 2000:.0f} mm, outside the seat outline {W * 1000:.0f} x {D * 1000:.0f} mm')
    measures['seat_W'], measures['seat_D'], measures['seat_h'] = W, D, H
    measures['foot_span_W'], measures['foot_span_D'] = reach_x * 2, reach_y * 2

    # ---- rails
    ftype = S.get('parts.frame.type', 'box')
    fh, ft, setb = g('parts.frame.h', 40), g('parts.frame.t', 20), g('parts.frame.setback', 0)
    if ftype != 'none' and fh > 0:
        off = r_top - ft / 2 - setb
        rz = z_under - fh / 2
        for sy, n in ((-1, 'F'), (1, 'B')):
            P.box(f'Rail_{n}', (0, sy * (ay + off), rz), (2 * ax, ft, fh), M['frame'], grain='x')
        if ftype == 'box':
            for sx, n in ((-1, 'L'), (1, 'R')):
                P.box(f'Rail_{n}', (sx * (ax + off), 0, rz), (ft, 2 * ay, fh), M['frame'], grain='y')
    sz = g('parts.stretcher.z', 0)
    if sz > 0:
        t = (sz - gl) / lh
        mids = {}
        for sxn in ('L', 'R'):
            pts = []
            for syn in ('F', 'B'):
                foot, head = feet[sxn + syn]
                pts.append(tuple(foot[i] + (head[i] - foot[i]) * t for i in range(3)))
            P.sweep(f'Stretcher_{sxn}', pts, M['frame'], rect=(0.018, 0.028), up=(0, 0, 1), grain='y')
            mids[sxn] = tuple((pts[0][i] + pts[1][i]) / 2 for i in range(3))
        P.sweep('Stretcher_Mid', [mids['L'], mids['R']], M['frame'], rect=(0.018, 0.028), up=(0, 0, 1), grain='x')
    return {'root': S.get('delivery.root_name', 'Bench'), 'groups': {}, 'motions': [], 'notes': notes, 'measures': measures}
