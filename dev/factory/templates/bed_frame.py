"""Template bed_frame: side rails + foot rail + corner posts / legs + headboard, optional mattress and hanging head cushions.

Spec fields read (mm):
  sizes[].W D H                      outer width, outer length, height of the headboard top
  parts.rails.h / t / top_z          side-rail height, thickness, height of the rail's top edge above the floor (140 / 25 / 290)
  parts.rails.setback                rail faces set back from the corner-post faces (2): the joint line between post and rail
  parts.rails.platform_drop          mattress platform below the rail top (40)
  parts.legs.shape                   square_taper | round_taper | tube        (square_taper)
  parts.legs.r_top / r_bottom        half side (square) or radius             (27 / 18)
  parts.legs.taper                   "inside" (outer faces stay vertical, like most wooden beds) | "centre"
  parts.legs.inset                   leg faces set in from the frame corner (0)
  parts.legs.post                    true (default when inset = 0): the foot-end legs are corner POSTS that run up to the top of
                                     the rails, and the rails butt into them (no gap under the rail). false: legs stop under the rails.
  parts.headboard.type               flat | panel | channel   (flat board | boards with grooves + end stiles | channel-tufted upholstery)
  parts.headboard.t                  thickness (35)
  parts.headboard.bottom_z           lower edge above the floor (default: rail bottom)
  parts.headboard.w_extra            wider than the frame by this much in total (0)
  parts.headboard.stile_w / panels   end stiles and number of centre panels (panel type)     (100 / 2)
  parts.headboard.cap_h              top cap rail across the whole width with a shadow gap under it (panel type) (0 = none)
  parts.headboard.channel_w / pad_t  nominal channel width and padding thickness (channel type) (150 / 60)
  parts.mattress.include / t / inset / corner_r     optional mattress (false / 250 / 15 / 60)
  parts.head_cushions.count / w / h / t / strap_w   pillows hung on the headboard with straps (0 / 620 / 400 / 110 / 50)
  parts.head_cushions.gap            smallest space between two cushions and to the headboard ends (30)
  parts.head_cushions.drop           top edge of the cushion below the headboard top (60)
  parts.head_cushions.power          squareness of the pillow outline (6; higher = sharper corners)
  parts.head_cushions.strap          "slot" (straps end in the gap under the cap rail; needs cap_h) | "over" (straps go over the top)
Size basis: the page gives the FRAME size; with mattress / cushions use sizes[].basis {"W": "frame_W", "D": "frame_D", "H": "frame_H"}
(measured on the built frame parts only).  The outer box may then not exceed the page number unless sizes[].bbox_max says so
(straps that go over the top add about 5 mm to H and D: state it there).
Material roles: frame, headboard (falls back to frame; upholstery for the channel type), mattress, cushion, strap, glide.

Per-size rule: W changes the foot rail, platform, headboard and mattress. Legs, rail section and headboard height stay.
Channel headboards keep the channel WIDTH and change the channel COUNT (round(W / channel_w)); panel headboards keep
the stile width and stretch only the centre panels.  Head cushions keep their height and thickness; their WIDTH is
clamped so that `count` cushions fit side by side with `gap` between them (a narrow bed gets narrower cushions, never
overlapping ones); set the count per size with sizes[].overrides {"parts.head_cushions.count": 1} when the page says so.
Parts: Rail_L/R/Foot, Platform, Leg_HL/HR/FL/FR, Headboard(_n | _Stile_L/R | _Cap | _Backing), Mattress(+_Piping), HeadCushion_n, Strap_n.
"""
import bpy

from flib import parts as P

TYPE = 'bed'


def build(S, L):
    W, D, H = S.dims()
    g = S.m
    M = {r: L.get(S.material_spec(r, fb), r) for r, fb in (('frame', None), ('headboard', 'frame'))}
    rh, rt, rtop = g('parts.rails.h', 140), g('parts.rails.t', 25), g('parts.rails.top_z', 290)
    setb = g('parts.rails.setback', 2)
    hb_t = g('parts.headboard.t', 35)
    y_head = D / 2 - hb_t                   # front face of the headboard; rails run from the foot posts to here
    zc = rtop - rh / 2
    shape = S.get('parts.legs.shape', 'square_taper')
    r_top, r_bot = g('parts.legs.r_top', 27), g('parts.legs.r_bottom', 18)
    if shape == 'tube':
        r_bot = r_top
    inset = g('parts.legs.inset', 0)
    post = bool(S.get('parts.legs.post', inset == 0))
    p2 = 2 * r_top if post else 0.0         # the foot-end corner posts take this much of the rails' length
    xo = setb if post else 0.0              # rails sit a little behind the post faces
    y0 = -D / 2 + p2
    ylen = y_head - y0
    yc = (y0 + y_head) / 2
    for sx, n in ((-1, 'L'), (1, 'R')):
        P.box(f'Rail_{n}', (sx * (W / 2 - xo - rt / 2), yc, zc), (rt, ylen, rh), M['frame'], bevel=0.003, grain='y')
    P.box('Rail_Foot', (0, -D / 2 + xo + rt / 2, zc), (W - 2 * (p2 if post else rt) - 0.0006, rt, rh), M['frame'], bevel=0.003, grain='x')
    drop = g('parts.rails.platform_drop', 40)
    py0 = -D / 2 + xo + rt
    P.box('Platform', (0, (py0 + y_head) / 2, rtop - drop - 0.009), (W - 2 * (xo + rt) - 0.002, y_head - py0 - 0.002, 0.018), M['frame'], bevel=0.001, grain='x')

    # ---- legs / corner posts
    inside = S.get('parts.legs.taper', 'inside') == 'inside'
    gl = g('details.glides.h', 0)
    Mg = L.get(S.material_spec('glide'), 'glide') if gl else None
    z_rail0 = rtop - rh
    sec = 'square' if shape == 'square_taper' else 'round'
    for sy, yn, yface in ((-1, 'F', -D / 2), (1, 'H', D / 2)):
        for sx, xn in ((-1, 'L'), (1, 'R')):
            hx, hy = sx * (W / 2 - inset - r_top), yface - sy * (inset + r_top)
            d = (r_top - r_bot) if inside else 0.0
            name = f'Leg_{yn}{xn}'
            if post and yn == 'F':
                # tapered below the rails, straight post beside them: one object, the rails butt into it
                lower = P.leg(name, (hx + sx * d, hy + sy * d, gl), (hx, hy, z_rail0), M['frame'], sec,
                              [(0.0, r_bot), (1.0, r_top)], r_bot, r_top, seg=20)
                if sec == 'square':
                    upper = P.box(name + '_post', (hx, hy, zc), (2 * r_top, 2 * r_top, rh), M['frame'], bevel=0.003, grain='z')
                else:
                    upper = P.leg(name + '_post', (hx, hy, z_rail0), (hx, hy, rtop), M['frame'], sec, [(0.0, r_top), (1.0, r_top)], seg=20)
                P.join(name, [lower, upper])
            else:
                z_top = z_rail0 + (0.0 if inset == 0 else 0.02)
                P.leg(name, (hx + sx * d, hy + sy * d, gl), (hx, hy, z_top), M['frame'], sec, None, r_bot, r_top, seg=20)
            if gl:
                P.glide(f'{name}_Glide', hx + sx * d, hy + sy * d, r_bot * 0.85, gl, Mg)

    # ---- headboard
    htype = S.get('parts.headboard.type', 'flat')
    hw = W + g('parts.headboard.w_extra', 0)
    hz0 = g('parts.headboard.bottom_z', None)
    hz0 = z_rail0 if hz0 is None else hz0
    hh = H - hz0
    ych = D / 2 - hb_t / 2
    notes = []
    cap_h = g('parts.headboard.cap_h', 0) if htype == 'panel' else 0.0
    slot = 0.004 if cap_h else 0.0          # shadow gap under the cap rail (straps disappear into it)
    if htype == 'flat':
        P.box('Headboard', (0, ych, hz0 + hh / 2), (hw, hb_t, hh), M['headboard'], bevel=0.003, grain='x')
    elif htype == 'panel':
        sw, n = g('parts.headboard.stile_w', 100), int(S.get('parts.headboard.panels', 2))
        gap = 0.003
        ph = hh - cap_h - slot              # stiles and panels end under the cap rail
        if cap_h:
            P.box('Headboard_Cap', (0, ych, H - cap_h / 2), (hw, hb_t, cap_h), M['headboard'], bevel=0.002, grain='x')
            P.box('Headboard_Slot', (0, ych + 0.004, H - cap_h - slot / 2), (hw - 0.01, hb_t - 0.012, slot + 0.002), M['headboard'], bevel=0.0, grain='x')
        for sx, nm in ((-1, 'L'), (1, 'R')):
            P.box(f'Headboard_Stile_{nm}', (sx * (hw / 2 - sw / 2), ych, hz0 + ph / 2), (sw, hb_t, ph), M['headboard'], bevel=0.002, grain='z')
        # thin backing so the grooves between boards read as dark lines, not as see-through slits
        P.box('Headboard_Backing', (0, D / 2 - 0.004, hz0 + ph / 2), (hw - 0.012, 0.006, ph - 0.004), M['headboard'], bevel=0.0, grain='z')
        pw = (hw - 2 * sw - gap * (n + 1)) / n
        for i in range(n):
            x = -hw / 2 + sw + gap + pw / 2 + i * (pw + gap)
            P.box(f'Headboard_{i + 1}', (x, ych + 0.002, hz0 + ph / 2), (pw, hb_t - 0.004, ph), M['headboard'], bevel=0.002, grain='z')
    elif htype == 'channel':
        pad_t = g('parts.headboard.pad_t', 60)
        cw = g('parts.headboard.channel_w', 150)
        n = max(2, round(hw / cw))
        Mu = L.get(S.material_spec('headboard', 'upholstery'), 'headboard')
        P.box('Headboard_Board', (0, D / 2 - (hb_t - pad_t) / 2 if hb_t > pad_t else D / 2 - 0.009, hz0 + hh / 2),
              (hw - 0.004, max(hb_t - pad_t, 0.018), hh - 0.004), M['frame'], bevel=0.002)
        P.channel_panel('Headboard', hw, hh, pad_t, Mu, channels=n, y_front=D / 2 - max(hb_t, pad_t + 0.018), z0=hz0, crown=g('parts.headboard.crown', 14))
        notes.append(f'channel headboard: {n} channels of {hw / n * 1000:.0f} mm')
    else:
        raise ValueError(f'unknown headboard type {htype}')

    # ---- optional mattress
    if S.get('parts.mattress.include', False):
        Mm = L.get(S.material_spec('mattress'), 'mattress')
        mt, mi = g('parts.mattress.t', 250), g('parts.mattress.inset', 15)
        mw, ml = W - 2 * (xo + rt) - 2 * mi, y_head - py0 - 2 * mi
        objs = P.pad('Mattress', mw, ml, mt, Mm, 'rounded', g('parts.mattress.corner_r', 60), crown=0.012, edge_r=0.03, belly=0.004,
                     piping=0.004, n=48, crown_rings=4)
        for o in objs:
            P.place(o, loc=(0, (py0 + y_head) / 2, rtop - drop))

    # ---- optional head cushions (pillows) on straps
    nc = int(S.get('parts.head_cushions.count', 0))
    if nc:
        Mc = L.get(S.material_spec('cushion'), 'cushion')
        Ms = L.get(S.material_spec('strap', 'cushion'), 'strap')
        cw, ch, ct = g('parts.head_cushions.w', 620), g('parts.head_cushions.h', 400), g('parts.head_cushions.t', 110)
        stw, cgap = g('parts.head_cushions.strap_w', 50), g('parts.head_cushions.gap', 30)
        pitch = hw / nc
        if cw > pitch - cgap:               # per-size rule: cushions never overlap or stick out past the headboard
            notes.append(f'head cushions narrowed from {cw * 1000:.0f} to {(pitch - cgap) * 1000:.0f} mm so that {nc} fit on a {hw * 1000:.0f} mm headboard')
            cw = pitch - cgap
        ztop = H - g('parts.head_cushions.drop', 60)
        mode = S.get('parts.head_cushions.strap', 'slot' if cap_h else 'over')
        edge_t = min(0.03, ct * 0.3)
        for i in range(nc):
            x = -hw / 2 + pitch * (i + 0.5)
            # pillow: thin seamed edge all round, square corners, strongly domed front, flat back against the headboard
            c = P.pad(f'HeadCushion_{i + 1}', cw, ch, edge_t, Mc, 'superellipse', 0.03, power=float(S.get('parts.head_cushions.power', 6.0)),
                      crown=ct - edge_t, edge_r=edge_t * 0.45, n=72, crown_rings=10, grain='x')[0]
            P.place(c, rot=(90, 0, 0))
            P.place(c, loc=(x, y_head - 0.004, ztop - ch / 2))
            for j, sx in enumerate((-1, 1)):
                xs = x + sx * (cw / 2 - stw / 2 - min(0.045, cw * 0.08))
                yf = y_head - 0.003
                if mode == 'slot':          # from the pillow's top edge up into the gap under the cap rail
                    P.box(f'Strap_{i + 1}{"ab"[j]}', (xs, yf, (ztop - 0.03 + H - cap_h) / 2), (stw, 0.004, H - cap_h - ztop + 0.03), Ms, bevel=0.001, grain='z')
                else:                       # over the top of the headboard and 20 cm down its back
                    P.sweep(f'Strap_{i + 1}{"ab"[j]}', [(xs, yf, ztop - 0.03), (xs, yf, H + 0.0025), (xs, D / 2 + 0.0025, H + 0.0025), (xs, D / 2 + 0.0025, H - 0.20)],
                            Ms, rect=(stw, 0.003), up=(1, 0, 0), bend_r=0.003, bend_seg=3, grain='z')
        notes.append('head cushions hang on straps ' + ('that end in the gap under the cap rail (nothing is added to the frame size)' if mode == 'slot'
                     else 'that go over the headboard: they add about 4 mm to H and to D (state it in sizes[].bbox_max)'))
    from flib.common import bbox
    mn, mx = bbox([o for o in bpy.context.scene.objects if not o.name.startswith(('Strap', 'HeadCushion', 'Mattress'))])
    measures = {'frame_W': mx.x - mn.x, 'frame_D': mx.y - mn.y, 'frame_H': mx.z}
    return {'root': S.get('delivery.root_name', 'Bed'), 'groups': {}, 'motions': [], 'notes': notes, 'measures': measures}
