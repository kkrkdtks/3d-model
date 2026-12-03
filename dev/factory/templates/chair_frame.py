"""Template chair_frame: dining / cafe chair = 4 legs (wood or metal) + upholstered seat pad + upholstered back.

Sizes are met BY CONSTRUCTION, never by stretching:
  height  the back's highest point is moved to H; the seat's highest point to SH
  depth   the front group (seat, front legs) is moved so its front-most point is at -D/2,
          the rear group (rear legs, back, back rail) so its rear-most point is at +D/2
  width   front feet outer faces are parts.legs.front.foot_w apart (default: W). When the page's W is that leg
          footprint and not the widest point, set sizes[].basis = {"W": "leg_footprint_W"}; QC then checks the
          footprint against the page and reports the full bounding box next to it.

Spec fields read (mm / degrees):
  sizes[].W D H SH                   SH = seat height (top of the seat cushion)
  parts.seat.shape/w/d/t             outline (superellipse | dshape | rounded | round | stadium), width, depth, side thickness
                                     (dshape = squarer front, round back)
  parts.seat.power/corner_r/crown/edge_r/bottom_r/belly/piping/seam   cushion details (see parts.pad)
  parts.seat.front_inset             seat front behind the front-most point (0)
  parts.seat.board_t                 hard board under the cushion, 0 = none (0)
  parts.legs.shape                   round_taper | square_taper | tube
  parts.legs.r_top / r_bottom        radius (or half side)
  parts.legs.front.foot_w / top_w    spacing of the two front legs (outer faces) at the floor / under the seat
  parts.legs.front.foot_y / top_y    foot and top position measured back from the front-most point
  parts.legs.rear.foot_w / top_w     spacing (centres) of the rear legs at the floor / at their top
  parts.legs.rear.foot_y / top_y     foot / top position measured forward from the rear-most point (before fitting)
  parts.legs.rear.to                 "seat" | "back": rear legs stop under the seat or run up to the back rail
  parts.frame.type                   v | box | none : seat support bars (v = from each front leg to the rear post)
  parts.frame.h / t                  bar section
  parts.back.type                    pad_wrap (upholstered, wrapped around a vertical axis) | pad_flat | board
  parts.back.w / h / t               arc length (width), height, thickness of the back
  parts.back.bend_r                  wrap radius (pad_wrap); parts.back.tilt_deg leaning backwards
  parts.back.power/corner_r/crown/edge_r/piping/seam
  parts.back.rail.r / z              round rail hugging the outside of the back at height z (r 0 = none)
  parts.back.rail.end_inset / wrap_deg   the rail ends this far before the pad's side edge, measured along the arc (40);
                                     wrap_deg may shorten it further but can never make it longer than the pad
  parts.back.type = none             no back at all is NOT a chair: use the bench_stool template
  details.glides.h
Material roles: frame, seat (upholstery), back (falls back to seat), glide.
NOT YET: arms, swivel bases, cantilever frames, visible stitching (see docs/COVERAGE.md).
Parts: Seat(+_Piping,_Seam), SeatBoard, Back(+_Piping,_Seam), BackRail, Leg_FL/FR/RL/RR(+_Glide), Frame_n.
"""
import math

from mathutils import Vector

from flib import parts as P

TYPE = 'chair'


def _shift(objs, dx=0.0, dy=0.0, dz=0.0):
    for o in objs:
        for v in o.data.vertices:
            v.co.x += dx
            v.co.y += dy
            v.co.z += dz
        o.data.update()


def _ext(objs, axis, fn):
    return fn(v.co[axis] for o in objs for v in o.data.vertices)


def build(S, L):
    W, D, H = S.dims()
    g = S.m
    SH = S.size.get('SH', 450) / 1000.0
    M = {r: L.get(S.material_spec(r, fb), r) for r, fb in (('frame', None), ('seat', 'upholstery'), ('back', 'seat'), ('glide', None))}
    gl = g('details.glides.h', 4)
    notes, measures = [], {}

    # ---- seat (front group)
    sw, sd, st = g('parts.seat.w', 450), g('parts.seat.d', 450), g('parts.seat.t', 50)
    crown = g('parts.seat.crown', 8)
    seat = P.pad('Seat', sw, sd, st, M['seat'], S.get('parts.seat.shape', 'superellipse'), g('parts.seat.corner_r', 80),
                 float(S.get('parts.seat.power', 2.8)), crown, g('parts.seat.edge_r', 20), g('parts.seat.belly', 0),
                 bottom_r=g('parts.seat.bottom_r', None), piping=g('parts.seat.piping', None), seam=S.get('parts.seat.seam', None), n=64)
    z_seat0 = SH - st - crown
    y_seat = -D / 2 + g('parts.seat.front_inset', 0) + sd / 2
    for o in seat:
        P.place(o, loc=(0, y_seat, z_seat0))
    front = list(seat)
    bt = g('parts.seat.board_t', 0)
    if bt:
        front.append(P.top('SeatBoard', 'superellipse' if S.get('parts.seat.shape', 'superellipse') == 'superellipse' else 'rounded',
                           sw - 0.04, sd - 0.04, z_seat0, bt, M['frame'], 'underround', None, g('parts.seat.corner_r', 80)))
    z_under = z_seat0 - bt

    # ---- legs
    shape = S.get('parts.legs.shape', 'round_taper')
    r_top, r_bot = g('parts.legs.r_top', 14), g('parts.legs.r_bottom', 9)
    if shape == 'tube':
        r_bot = r_top
    sec = 'square' if shape == 'square_taper' else 'round'
    f_foot_w, f_top_w = g('parts.legs.front.foot_w', None) or W, g('parts.legs.front.top_w', None) or W - 0.05
    f_foot_y, f_top_y = g('parts.legs.front.foot_y', 20), g('parts.legs.front.top_y', 45)
    heads = {}
    for sx, n in ((-1, 'L'), (1, 'R')):
        foot = (sx * (f_foot_w / 2 - r_bot), -D / 2 + f_foot_y + r_bot, gl)
        head = (sx * (f_top_w / 2 - r_top), -D / 2 + f_top_y + r_top, z_under)
        front.append(P.leg(f'Leg_F{n}', foot, head, M['frame'], sec, None, r_bot, r_top, seg=20))
        heads[f'F{n}'] = Vector(head)
        if gl:
            front.append(P.glide(f'Leg_F{n}_Glide', foot[0], foot[1], r_bot * 0.9, gl, M['glide']))
    measures['leg_footprint_W'] = f_foot_w
    dy = -D / 2 - _ext(front, 1, min)              # front-most point exactly on -D/2
    _shift(front, dy=dy)
    for k in heads:
        heads[k].y += dy

    # ---- rear group, built relative to y = 0 = nominal rear limit, then fitted
    rear = []
    r_foot_w, r_top_w = g('parts.legs.rear.foot_w', 330), g('parts.legs.rear.top_w', 240)
    r_foot_y, r_top_y = g('parts.legs.rear.foot_y', 30), g('parts.legs.rear.top_y', 45)
    to_back = S.get('parts.legs.rear.to', 'back') == 'back'
    bw, bh, btk = g('parts.back.w', 560), g('parts.back.h', 200), g('parts.back.t', 45)
    btype = S.get('parts.back.type', 'pad_wrap')
    bend = g('parts.back.bend_r', 235)
    tilt = float(S.get('parts.back.tilt_deg', 8))
    rail_r, rail_z = g('parts.back.rail.r', 11), g('parts.back.rail.z', 600)
    z_rear_top = (rail_z if rail_r else H - bh * 0.5) if to_back else z_under
    for sx, n in ((-1, 'L'), (1, 'R')):
        foot = (sx * r_foot_w / 2, -r_foot_y, gl)
        head = (sx * r_top_w / 2, -r_top_y, z_rear_top)
        t_seat = (z_under - gl) / (z_rear_top - gl)
        prof = [(0, r_bot), (min(t_seat, 0.98), r_top), (1, r_top * 0.85)] if to_back and t_seat < 0.97 else None
        rear.append(P.leg(f'Leg_R{n}', foot, head, M['frame'], sec, prof, r_bot, r_top, seg=20))
        heads[f'R{n}'] = Vector(foot).lerp(Vector(head), (z_under - 0.012 - gl) / (z_rear_top - gl))
        if gl:
            rear.append(P.glide(f'Leg_R{n}_Glide', foot[0], foot[1], r_bot * 0.9, gl, M['glide']))
    if btype in ('pad_wrap', 'pad_flat'):
        back = P.pad('Back', bw, bh, btk, M['back'], S.get('parts.back.shape', 'superellipse'), g('parts.back.corner_r', 70),
                     float(S.get('parts.back.power', 2.6)), g('parts.back.crown', 10), g('parts.back.edge_r', 18), g('parts.back.belly', 0),
                     piping=g('parts.back.piping', None), seam=S.get('parts.back.seam', None), n=72, crown_rings=5)
        for o in back:
            P.place(o, rot=(90, 0, 0))                    # upright: cushion top looks to the front (-Y), height along Z
            P.place(o, loc=(0, 0, 0))
            if btype == 'pad_wrap':
                P.bend_z(o, bend, y0=0.0)
            if tilt:
                P.place(o, rot=(-tilt, 0, 0))                 # lean back: top goes towards +Y
        rear += back
    else:
        back = [P.top('Back', 'rounded', bw, bh, 0, btk, M['frame'], 'roundover', None, g('parts.back.corner_r', 40))]
        P.place(back[0], rot=(90 - tilt, 0, 0))
        rear += back
    _shift(back, dz=H - _ext(back, 2, max))           # highest point of the back exactly on H
    if rail_r and to_back:
        # the rail hugs the pad and ENDS on the pad: its wrap angle comes from the pad's arc length, never past the pad's ends
        R_bend = bend if btype == 'pad_wrap' else 2.0
        pad_half = (bw / 2) / R_bend
        end_in = g('parts.back.rail.end_inset', 40)
        half = max(pad_half - end_in / R_bend, 0.05)
        want = S.get('parts.back.rail.wrap_deg', None)
        if want is not None:
            if math.radians(float(want) / 2) > half + 1e-6:
                notes.append(f'back rail wrap {float(want):.0f} deg is longer than the pad allows; shortened to {math.degrees(half) * 2:.0f} deg so that it ends on the pad')
            half = min(half, math.radians(float(want) / 2))
        cy_pad = _ext(back, 1, max)                   # rear-most point of the pad at rail height (approx.)
        mid = [v.co for v in back[0].data.vertices if abs(v.co.x) < 0.03]     # rear face along the centre line
        zc = (min(c.z for c in mid) + max(c.z for c in mid)) / 2
        lo = max((c for c in mid if c.z < zc), key=lambda c: c.y)
        hi = max((c for c in mid if c.z >= zc), key=lambda c: c.y)
        y_out = lo.y + (hi.y - lo.y) * (rail_z - lo.z) / max(hi.z - lo.z, 1e-6) if lo.z < rail_z < hi.z else cy_pad
        R = (bend if btype == 'pad_wrap' else 2.0) + rail_r * 0.6
        cy = y_out + rail_r * 0.6 - R
        path = [Vector((R * math.sin(a), cy + R * math.cos(a), rail_z)) for a in [-half + 2 * half * i / 28 for i in range(29)]]
        rear.append(P.sweep('BackRail', path, M['frame'], radius=rail_r, seg=14, cap_round=True))
        # rear posts meet the rail: move their heads onto it
        for sx, n in ((-1, 'L'), (1, 'R')):
            ob = next(o for o in rear if o.name == f'Leg_R{n}')
            a = math.asin(max(-1, min(1, sx * r_top_w / 2 / R)))
            target_y = cy + R * math.cos(a)
            top_z = max(v.co.z for v in ob.data.vertices)
            for v in ob.data.vertices:                       # shear the post so its top sits under the rail
                v.co.y += (target_y - (-r_top_y)) * (v.co.z - gl) / (top_z - gl)
            ob.data.update()
            heads[f'R{n}'].y += (target_y - (-r_top_y)) * (heads[f'R{n}'].z - gl) / (top_z - gl)
    dy = D / 2 - _ext(rear, 1, max)                   # rear-most point exactly on +D/2
    _shift(rear, dy=dy)
    for k in ('RL', 'RR'):
        heads[k].y += dy

    # ---- seat support frame
    ftype = S.get('parts.frame.type', 'v')
    fh, ft = g('parts.frame.h', 25), g('parts.frame.t', 18)
    zf = z_under - fh / 2 - 0.002
    if ftype == 'v':
        for i, (a, b) in enumerate((('FL', 'RL'), ('FR', 'RR'))):
            pa, pb = Vector((heads[a].x, heads[a].y, zf)), Vector((heads[b].x, heads[b].y, zf))
            P.sweep(f'Frame_{i + 1}', [pa, pb], M['frame'], rect=(ft, fh), up=(0, 0, 1))
        P.sweep('Frame_3', [Vector((heads['RL'].x, heads['RL'].y, zf)), Vector((heads['RR'].x, heads['RR'].y, zf))], M['frame'], rect=(ft, fh), up=(0, 0, 1))
        P.sweep('Frame_4', [Vector((heads['FL'].x, heads['FL'].y, zf)), Vector((heads['FR'].x, heads['FR'].y, zf))], M['frame'], rect=(ft, fh), up=(0, 0, 1))
    elif ftype == 'box':
        ring = [Vector((heads[k].x, heads[k].y, zf)) for k in ('FL', 'FR', 'RR', 'RL')]
        for i in range(4):
            P.sweep(f'Frame_{i + 1}', [ring[i], ring[(i + 1) % 4]], M['frame'], rect=(ft, fh), up=(0, 0, 1))
    seat_top = _ext(seat[:1], 2, max)
    measures['seat_h'] = seat_top
    if abs(seat_top - SH) > 0.0005:
        notes.append(f'seat top is {seat_top * 1000:.1f} mm, page SH {SH * 1000:.0f}')
    return {'root': S.get('delivery.root_name', 'Chair'), 'groups': {}, 'motions': [], 'notes': notes, 'measures': measures}
