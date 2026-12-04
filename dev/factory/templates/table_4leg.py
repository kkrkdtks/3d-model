"""Template table_4leg: rectangular / rounded top on four legs with apron rails. Optional extension mechanism.

Spec fields read (mm / degrees; every one may carry provenance {"v":..,"from":..}):
  sizes[].W D H                      overall size closed. H = floor to top surface.
  parts.top.shape                    rect | rounded                      (default rounded)
  parts.top.corner_r                 corner radius                       (45)
  parts.top.edge / edge_size         square|bevel|roundover|bullnose|knife (square)
  parts.top.thickness                board thickness when not ceramic    (25)
  parts.top.ceramic.t / sub_t / sub_inset / sub_edge / sub_edge_size   thin sheet on a substrate (switches ceramic_top on)
  parts.legs.shape                   round_taper | square_taper | turned | tube   (round_taper)
  parts.legs.r_top / r_bottom        radius (round) or half side (square)         (31 / 18)
  parts.legs.profile                 [[t, r_mm], ...] for turned legs (t: 0 floor .. 1 top)
  parts.legs.inset_x / inset_y       leg axis at the frame top, measured in from the top's edge (125 / 95)
  parts.legs.splay_x_deg / splay_y_deg   lean outwards along width / depth (0 / 0)
  parts.legs.shoulder                true = the leg runs on above the frame, through the shadow gap, to the underside of the top
                                     and ends in a rounded shoulder (needs parts.apron.gap > 0)            (false)
  parts.legs.shoulder_r              radius of the leg where it meets the top's underside (70 % of r_top)
  parts.apron.h / t / setback        rail height, thickness, set-back of the rail face from the leg face (85 / 22 / 4)
  parts.apron.gap                    shadow gap between frame and top underside (0; the MOMO stores its leaf there: 36)
  parts.apron.recess_w / recess_h    recess cut into the TOP edge of the two long rails at the centre (finger pull under an
                                     extension leaf): width along the rail and depth (0 / 0 = straight rail)
  details.hardware.inset             extension runners set in from the long rails (55): larger = deeper under the top, less visible
  parts.stretchers.count             cross stretchers under the top between the long rails (0)
  details.glides.h                   glide height under each leg (6); 0 = none
  motions[kind=extension_leaf].open_W  opened width (per size via sizes[].overrides "motions.0.open_W")
       .over_travel / frames         how far the halves over-travel while the leaf rises (45) / clip length (84)
Material roles: top, top_base (substrate), frame (legs + rails), metal (runners), glide.

Per-size rule: W and D change the top, rails, runners and leaf only. Leg section, inset from the corner, splay
and apron section stay the same for every size (that is how the real product family is built).
Parts: Top[_L|_R], TopBase[_L|_R], Top_Leaf, TopBase_Leaf, Leaf_Lift, Leg_LF/LB/RF/RB(+_Glide), Rail_F/B/L/R,
       Stretcher_n, Slide_F/B, Runner_LF/LB/RF/RB.
"""
import math

from flib import parts as P
from flib.common import mm

TYPE = 'table'


def build(S, L):
    W, D, H = S.dims()
    g = S.m
    M = {r: L.get(S.material_spec(r, fb), r) for r, fb in (('top', None), ('top_base', 'frame'), ('frame', None), ('metal', None), ('glide', None))}
    shape = S.get('parts.top.shape', 'rounded')
    corner_r = g('parts.top.corner_r', 45)
    edge = S.get('parts.top.edge', 'square')
    edge_size = g('parts.top.edge_size', None)
    cer = S.get('parts.top.ceramic', None)
    ext = next((m for i, m in enumerate(S.raw.get('motions', [])) if m.get('kind') == 'extension_leaf'), None)
    ext_i = S.raw.get('motions', []).index(ext) if ext else None
    gap = 0.0015 if ext else 0.0
    notes = []

    if cer:
        cer_t, sub_t = g('parts.top.ceramic.t', 12), g('parts.top.ceramic.sub_t', 16)
        sub_in = g('parts.top.ceramic.sub_inset', 18)
        sub_edge = S.get('parts.top.ceramic.sub_edge', 'square')
        top_t = cer_t + sub_t
    else:
        top_t = g('parts.top.thickness', 25)
    z_under = H - top_t
    shadow = g('parts.apron.gap', 0)
    z_frame = z_under - shadow

    def make_top(name, half=None):
        if cer:
            return P.ceramic_top(name, shape, W, D, H, cer_t, sub_t, sub_in, M['top'], M['top_base'], corner_r, edge, edge_size,
                                 sub_edge, g('parts.top.ceramic.sub_edge_size', None), half=half, gap=gap)
        return (P.top(name, shape, W, D, H, top_t, M['top'], edge, edge_size, corner_r, half=half, gap=gap),)

    groups, motions = {}, []
    in_y_pre = g('parts.legs.inset_y', 95)
    if ext:
        open_W = mm(S.get(f'motions.{ext_i}.open_W', required=True))
        sh = (open_W - W) / 2
        lw = 2 * sh - gap
        for side in ('L', 'R'):
            objs = make_top(f'Top_{side}', side)
            groups[f'Top_{side}'] = [o.name for o in objs[1:]]
        # leaf, modelled flush (open position); the closed pose lowers it into the shadow gap
        if cer:
            P.top('Top_Leaf', 'rect', lw, D, H, cer_t, M['top'], edge, edge_size)
            P.top('TopBase_Leaf', 'rect', lw, D - 2 * sub_in, H - cer_t, sub_t, M['top_base'])
            groups['Top_Leaf'] = ['TopBase_Leaf']
        else:
            P.top('Top_Leaf', 'rect', lw, D, H, top_t, M['top'], edge, edge_size)
            groups['Top_Leaf'] = []
        fl_y, fl_h = min(D / 2 - 0.045, D / 2 - in_y_pre - g('details.hardware.inset', 55) + 0.02), 0.022
        P.boxes('Leaf_Lift', [((0, 0, z_under - 0.0015), (lw - 0.03, 2 * fl_y, 0.003)),
                              ((0, -fl_y, z_under - fl_h / 2), (lw - 0.03, 0.003, fl_h)),
                              ((0, fl_y, z_under - fl_h / 2), (lw - 0.03, 0.003, fl_h))], M['metal'], bevel=0.0008)
        groups['Top_Leaf'].append('Leaf_Lift')
        if shadow < top_t + 0.004:
            notes.append(f'apron.gap {shadow * 1000:.0f} mm is smaller than the leaf thickness: the stored leaf would not fit; check the page')
    else:
        make_top('Top')

    # ---- legs
    lshape = S.get('parts.legs.shape', 'round_taper')
    r_top, r_bot = g('parts.legs.r_top', 31), g('parts.legs.r_bottom', 18)
    in_x, in_y = g('parts.legs.inset_x', 125), g('parts.legs.inset_y', 95)
    spx, spy = math.radians(S.get('parts.legs.splay_x_deg', 0)), math.radians(S.get('parts.legs.splay_y_deg', 0))
    gl_h = g('details.glides.h', 6)
    prof = S.get('parts.legs.profile', None)
    prof = [(t, mm(r)) for t, r in prof] if prof else None
    if lshape == 'tube':
        r_bot = r_top
    leg_mat = M['metal'] if lshape == 'tube' and S.material_spec('legs') is None and S.get('parts.legs.metal', False) else M['frame']
    if S.material_spec('legs'):
        leg_mat = L.get(S.material_spec('legs'), 'legs')
    lh = z_frame - gl_h
    shoulder = bool(S.get('parts.legs.shoulder', False)) and shadow > 0.004
    sh_r = g('parts.legs.shoulder_r', None) or r_top * 0.7
    for sx, sxn in ((-1, 'L'), (1, 'R')):
        for sy, syn in ((-1, 'F'), (1, 'B')):
            head = (sx * (W / 2 - in_x), sy * (D / 2 - in_y), z_frame)
            foot = (head[0] + sx * math.tan(spx) * lh, head[1] + sy * math.tan(spy) * lh, gl_h)
            lprof = prof
            if shoulder:                 # same axis continued up to the top's underside; rounded shoulder above the frame
                k = (z_under - 0.0005 - gl_h) / lh
                head2 = tuple(foot[i] + (head[i] - foot[i]) * k for i in range(3))
                tf = 1.0 / k
                base = prof or [(0.0, r_bot), (1.0, r_top)]
                lprof = [(t * tf, r) for t, r in base] + [(tf + (1 - tf) * 0.45, r_top * 0.97), (tf + (1 - tf) * 0.8, (r_top + sh_r) / 2 * 1.04), (1.0, sh_r)]
                head = head2
            P.leg(f'Leg_{sxn}{syn}', foot, head, leg_mat, 'square' if lshape == 'square_taper' else 'round', lprof, r_bot, r_top, seg=32)
            if gl_h > 0:
                P.glide(f'Leg_{sxn}{syn}_Glide', foot[0], foot[1], r_bot * 0.9, gl_h, M['glide'])

    # ---- apron rails between the leg heads
    ah, at, setb = g('parts.apron.h', 85), g('parts.apron.t', 22), g('parts.apron.setback', 4)
    ax, ay = W / 2 - in_x, D / 2 - in_y
    if ah > 0:
        off = r_top - at / 2 - setb
        rz = z_frame - ah / 2
        rw, rd = g('parts.apron.recess_w', 0), g('parts.apron.recess_h', 0)
        for sy, n in ((-1, 'F'), (1, 'B')):
            if rw > 0 and rd > 0 and rw < 2 * ax - 0.1:      # three boards: full height left and right, lower in the middle
                side = (2 * ax - rw) / 2
                P.boxes(f'Rail_{n}', [((-(rw + side) / 2, sy * (ay + off), rz), (side, at, ah)), (((rw + side) / 2, sy * (ay + off), rz), (side, at, ah)),
                                      ((0, sy * (ay + off), rz - rd / 2), (rw + 0.004, at - 0.0006, ah - rd))], M['frame'], grain='x')
            else:
                P.box(f'Rail_{n}', (0, sy * (ay + off), rz), (2 * ax, at, ah), M['frame'], grain='x')
        for sx, n in ((-1, 'L'), (1, 'R')):
            P.box(f'Rail_{n}', (sx * (ax + off), 0, rz), (at, 2 * ay, ah), M['frame'], grain='y')
        nst = int(S.get('parts.stretchers.count', 2 if ext else 0))
        sl_top, sl_h = z_frame - 0.002, 0.030
        for i in range(nst):
            x = ax * 0.55 * (-1 + 2 * i / max(nst - 1, 1)) if nst > 1 else 0.0
            P.box(f'Stretcher_{i + 1}', (x, 0, (sl_top - sl_h - 0.022) if ext else rz), (0.045, 2 * (ay + off) - at, 0.040), M['frame'], grain='y')

    # ---- extension hardware + motion
    if ext:
        sl_y = ay - g('details.hardware.inset', 55)
        sl_top, sl_h = z_frame - 0.002, 0.030
        for sy, n in ((-1, 'F'), (1, 'B')):
            P.box(f'Slide_{n}', (0, sy * sl_y, sl_top - sl_h / 2), (2 * ax - 0.012, 0.024, sl_h), M['metal'], 0.001)
        rn_z0, rn_h = z_frame + 0.001, 0.014
        x_in, x_out = lw / 2 + 0.020, W / 2 - 0.060
        if shadow > rn_h + 0.004 and x_out - x_in > 0.08:
            for side, sx in (('L', -1), ('R', 1)):
                for fb, sy in (('F', -1), ('B', 1)):
                    br_h = z_under - (rn_z0 + rn_h)
                    pp = [((sx * (x_in + x_out) / 2, sy * sl_y, rn_z0 + rn_h / 2), (x_out - x_in, 0.018, rn_h))]
                    pp += [((sx * bx, sy * sl_y, z_under - br_h / 2), (0.030, 0.026, br_h)) for bx in (x_in + 0.03, x_out - 0.03)]
                    P.boxes(f'Runner_{side}{fb}', pp, M['metal'], 0.001)
                    groups[f'Top_{side}'].append(f'Runner_{side}{fb}')
        over = g(f'motions.{ext_i}.over_travel', 45)
        F = int(S.get(f'motions.{ext_i}.frames', 84))
        lift = top_t + 0.003
        a, b, c, e = round(F * 0.40), round(F * 0.69), round(F * 0.36), round(F * 0.67)
        motions.append({'clip': ext.get('clip', 'Extend'), 'reverse_clip': ext.get('reverse_clip', 'Close'), 'frames': F, 'tracks': [
            {'part': 'Top_L', 'type': 'slide', 'axis': 'x', 'keys': [(0, 0.0), (a, -(sh + over)), (b, -(sh + over)), (F, -sh)]},
            {'part': 'Top_R', 'type': 'slide', 'axis': 'x', 'keys': [(0, 0.0), (a, sh + over), (b, sh + over), (F, sh)]},
            {'part': 'Top_Leaf', 'type': 'slide', 'axis': 'z', 'keys': [(0, -lift), (c, -lift), (e, 0.0), (F, 0.0)]}]})
        # clearance check as data: while the leaf is level with the halves the opening must be wider than the leaf
        notes.append(f'extension: closed {W * 1000:.0f} -> open {open_W * 1000:.0f} mm, leaf {lw * 1000:.1f} mm, stored {lift * 1000:.0f} mm below')

    return {'root': S.get('delivery.root_name', 'Table'), 'groups': groups, 'motions': motions, 'notes': notes,
            'open_size': ({'W': open_W, 'D': D, 'H': H} if ext else None)}
