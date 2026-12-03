"""Template cabinet: sideboard / TV unit / chest / shelf / nightstand = carcass on a plinth or legs, with bays side by
side.  A bay is a VERTICAL STACK of drawers, doors and open niches (a drawer over an open niche, doors under a row of
drawers, ...).  Optional door / drawer opening clips.

Spec fields read (mm):
  sizes[].W D H                      overall size (H includes legs / plinth)
  parts.body.t / back                board thickness (18), back panel yes/no (true)
  parts.body.joint                   butt | top_over | mitre : how the boards meet at the corners (butt)
  parts.body.front_chamfer           [across, deep]: front inner edge of the carcass boards cut back ("picture frame" look)
  parts.body.top_overhang / top_t    separate top board sticking out by this much on front and sides (0 = top is part of the carcass)
  parts.base.type                    legs | plinth | sled | none        (legs)
  parts.base.h                       height of legs / plinth (150)
  parts.base.inset                   legs set in from the corner / plinth set back from the front (30)
  parts.legs.shape / r_top / r_bottom  as in the other templates (round_taper / 16 / 10)
  parts.bays                         list, left to right.  Each bay: {"w": weight or mm, ...} and EITHER
        "stack": [item, ...]         items from TOP to BOTTOM:
                                       {"type": "drawer", "h": front height mm}       (h omitted = shares the free height)
                                       {"type": "door" | "doors", "h": .., "hinge": "L"|"R", "shelves": n}
                                       {"type": "open", "h": .., "shelves": n}
                                     "board_below": false on an item = no fixed board between it and the next item
                                     (default: a board under doors and open niches, none between two drawers)
        or the short forms           {"type": "door"|"doors"|"drawers"|"open", "count": drawers or shelves, "hinge": ..}
  sizes[].overrides "parts.bays"     a wider size normally gets MORE bays, not wider doors: give the bay list per size
  parts.fronts.gap / t / style       shadow gap (3), front thickness (18), overlay (fronts cover the carcass edges) | inset
  parts.fronts.recess                inset fronts sit this far behind the carcass front (0)
  parts.fronts.grow                  inset fronts are this much larger than the inner opening on every side (0): fronts that
                                     sit inside a chamfered frame and cover part of the chamfer
  parts.drawers.inner_w / inner_d / inner_h   inside size of the drawer box when the page states it (else derived from the bay)
  parts.handles.type / length / z    bar | knob | edge | none ; bar length ; "top" | "centre"
  motions[kind=doors_open].angle     hinged doors swing open (degrees, default 95)       -> clip "Open" / "Close"
  motions[kind=drawers_open].travel  drawers slide out (mm, default 60 % of the depth)   -> same clips
Size basis: handles stick out in front of the page's depth; use sizes[].basis {"D": "body_D"} (measured without handles)
and sizes[].bbox_max {"D": page depth + handle projection}.
Material roles: body, fronts (falls back to body), top (falls back to body), legs (falls back to body), handle.
Grain: sides and vertical dividers run UP, top / bottom / shelves along the width, drawer fronts along the width,
door fronts up (override per role with "grain" in the material).

Per-size rule: W changes the carcass, top and the bay widths (or the bay list via overrides); D and H change the
carcass; leg section, board thickness, gaps and handles stay.
NOT YET: sliding doors, glass doors with frames, tambour, curved fronts, drawers inside doors, bays of different depth.
Parts: Body_Side_L/R, Body_Top, Body_Bottom, Body_Back, Top, Plinth | Leg_n, Divider_n, Board_b_n, Shelf_b_n,
       Door_b_n[a|b], Drawer_b_n (+ _Box, _Handle).
"""
from flib import parts as P
from flib.common import mm

TYPE = 'cabinet'


def _stack(bay):
    """Normalise a bay to a list of stack items, top to bottom."""
    if 'stack' in bay:
        return [dict(it) for it in bay['stack']]
    typ = bay.get('type', 'door')
    if typ == 'drawers':
        return [{'type': 'drawer'} for _ in range(int(bay.get('count', 3)))]
    if typ in ('door', 'doors'):
        return [{'type': typ, 'hinge': bay.get('hinge', 'L'), 'shelves': int(bay.get('count', 1))}]
    return [{'type': 'open', 'shelves': int(bay.get('count', 1))}]


def build(S, L):
    W, D, H = S.dims()
    g = S.m
    htype, hlen = S.get('parts.handles.type', 'bar'), g('parts.handles.length', 128)
    M = {r: L.get(S.material_spec(r, fb), r) for r, fb in (('body', None), ('fronts', 'body'), ('top', 'body'), ('legs', 'body'))}
    M['handle'] = L.get(S.material_spec('handle'), 'handle') if htype not in (None, 'none', 'push', 'groove') else None
    t = g('parts.body.t', 18)
    btype = S.get('parts.base.type', 'legs')
    bh = g('parts.base.h', 150) if btype != 'none' else 0.0
    binset = g('parts.base.inset', 30)
    over, top_t = g('parts.body.top_overhang', 0), g('parts.body.top_t', 22)
    gap, ft = g('parts.fronts.gap', 3), g('parts.fronts.t', 18)
    bays = S.get('parts.bays', [{'type': 'doors'}])
    stacks = [_stack(b) for b in bays]
    has_fronts = any(it['type'] != 'open' for st in stacks for it in st)
    overlay = S.get('parts.fronts.style', 'overlay') == 'overlay' and has_fronts     # open shelving: carcass uses the full depth
    recess = 0.0 if overlay else g('parts.fronts.recess', 0)
    cw = W - 2 * over                       # carcass width
    cd = D - over - (ft + 0.001 if overlay else 0.0)
    ch = H - bh - (top_t if over else 0.0)
    y_front_carcass = -D / 2 + over + (ft + 0.001 if overlay else 0.0)
    cham = S.get('parts.body.front_chamfer', None)
    cham = (mm(cham[0]), mm(cham[1])) if cham else None
    P.carcass_boards('Body', cw, cd, ch, bh, t, M['body'], back=bool(S.get('parts.body.back', True)), y_front=y_front_carcass,
                     joint=S.get('parts.body.joint', 'butt'), chamfer=cham)
    if over:
        P.top('Top', 'rounded', W, D, H, top_t, M['top'], S.get('parts.body.top_edge', 'square'), None, 0.003)
    # ---- base
    if btype == 'plinth':
        P.box('Plinth', (0, y_front_carcass + cd / 2 + binset / 2, bh / 2), (cw - 2 * binset, cd - binset, bh), M['legs'], bevel=0.001)
    elif btype == 'legs':
        r_top, r_bot = g('parts.legs.r_top', 16), g('parts.legs.r_bottom', 10)
        sec = 'square' if S.get('parts.legs.shape', 'round_taper') == 'square_taper' else 'round'
        xs = [-(cw / 2 - binset - r_top), cw / 2 - binset - r_top]
        if cw > 1.6:
            xs.insert(1, 0.0)               # long sideboards get a centre pair
        k = 0
        for x in xs:
            for y in (y_front_carcass + binset + r_top, y_front_carcass + cd - binset - r_top):
                k += 1
                P.leg(f'Leg_{k}', (x, y, 0), (x, y, bh), M['legs'], sec, None, r_bot, r_top, seg=20)
    elif btype == 'sled':
        for i, x in enumerate((-(cw / 2 - binset - 0.01), cw / 2 - binset - 0.01)):
            y0, y1 = y_front_carcass + binset, y_front_carcass + cd - binset
            P.sweep(f'Leg_{i + 1}', [(x, y0, bh), (x, y0, 0.006), (x, y1, 0.006), (x, y1, bh)], M['legs'], rect=(0.02, 0.012), up=(1, 0, 0), bend_r=0.02)

    # ---- bays
    inner_w = cw - 2 * t
    weights = [b.get('w', 1) for b in bays]
    if any(w > 20 for w in weights):        # widths given in mm
        widths = [mm(w) for w in weights]
        scale = inner_w / sum(widths)
        widths = [w * scale for w in widths]
    else:
        widths = [inner_w * w / sum(weights) for w in weights]
    y_face = -D / 2 + over + recess         # outer face of the fronts
    yc_front = y_face + ft / 2
    y_back_in = y_front_carcass + cd - (0.008 if S.get('parts.body.back', True) else 0.0)
    y_in0 = (y_face + ft + 0.002) if not overlay else y_front_carcass          # inside parts start behind the fronts
    z0, z1 = bh, bh + ch
    grow = 0.0 if overlay else g('parts.fronts.grow', 0)
    fz0, fz1 = (z0 + gap / 2, z1 - gap / 2) if overlay else (z0 + t + gap - grow, z1 - t - gap + grow)
    door_ang = next((m.get('angle', 95) for m in S.raw.get('motions', []) if m.get('kind') == 'doors_open'), None)
    drw_trav = next((m.get('travel', None) or D * 600 for m in S.raw.get('motions', []) if m.get('kind') == 'drawers_open'), None)
    hz_mode = S.get('parts.handles.z', 'centre')
    in_w, in_d, in_h = g('parts.drawers.inner_w', None), g('parts.drawers.inner_d', None), g('parts.drawers.inner_h', None)
    tracks, groups, notes = [], {}, []
    x = -inner_w / 2
    for bi, (stack, bw) in enumerate(zip(stacks, widths)):
        xa, xb = x, x + bw
        xc = (xa + xb) / 2
        if bi:
            P.box(f'Divider_{bi}', (xa, y_front_carcass + cd / 2 + 0.002, z0 + ch / 2), (t, cd - 0.004, ch - 2 * t), M['body'], bevel=0.001, grain='z')
        fa = xa - (t / 2 - gap / 2 if overlay else -gap) if bi else xa - (t - gap / 2 if overlay else grow - gap)
        fb = xb + (t / 2 - gap / 2 if overlay else -gap) if bi < len(bays) - 1 else xb + (t - gap / 2 if overlay else grow - gap)
        # heights: fixed "h" first, the rest share what is left (one gap between neighbours)
        n = len(stack)
        fixed = sum(mm(it['h']) for it in stack if it.get('h'))
        nflex = sum(1 for it in stack if not it.get('h'))
        free = (fz1 - fz0) - gap * (n - 1) - fixed
        if free < -1e-6 or (nflex == 0 and abs(free) > 0.0015):
            notes.append(f'bay {bi + 1}: stack heights {fixed * 1000:.0f} mm do not fit the opening {(fz1 - fz0 - gap * (n - 1)) * 1000:.0f} mm (MISMATCH)')
        zt = fz1
        for si, it in enumerate(stack):
            ih = mm(it['h']) if it.get('h') else max(free, 0.0) / max(nflex, 1)
            za, zb = zt - ih, zt
            zc = (za + zb) / 2
            typ = it.get('type', 'open')
            tag = f'{bi + 1}_{si + 1}'
            nxt = stack[si + 1]['type'] if si + 1 < n else None
            board = it.get('board_below', nxt is not None and not (typ == 'drawer' and nxt == 'drawer'))
            if board and nxt is not None:           # fixed board under this item, centred in the gap line
                P.box(f'Board_{tag}', (xc, (y_in0 + y_back_in) / 2, za - gap / 2), (bw - 0.0006, y_back_in - y_in0, t), M['body'], bevel=0.001, grain='x')
            if typ == 'drawer':
                nm = f'Drawer_{tag}'
                P.box(nm, ((fa + fb) / 2, yc_front, zc), (fb - fa, ft, ih), M['fronts'], bevel=0.0012, grain='x')
                yb = y_face + ft
                dw = min(in_w + 0.024 if in_w else bw - 0.030, bw - 0.004)      # never wider than the bay
                dd = in_d + 0.024 if in_d else (y_back_in - yb) * 0.9
                dd = min(dd, y_back_in - yb - 0.004)
                dh = min(in_h + 0.008 if in_h else ih - 0.04, ih - 0.012)
                bx = P.boxes(nm + '_Box', [((xc - (dw / 2 - 0.006), yb + dd / 2, zc), (0.012, dd, dh)),
                                           ((xc + (dw / 2 - 0.006), yb + dd / 2, zc), (0.012, dd, dh)),
                                           ((xc, yb + dd / 2, zc - dh / 2 + 0.010), (dw - 0.024, dd, 0.008)),
                                           ((xc, yb + dd - 0.006, zc), (dw - 0.024, 0.012, dh))], M['body'], bevel=0.0008, grain='y')
                h = P.handle(nm + '_Handle', htype, (fa + fb) / 2, y_face, zc if hz_mode == 'centre' else zb - 0.03, M['handle'], hlen)
                groups[nm] = [bx.name] + ([h.name] if h else [])
                if drw_trav:
                    tracks.append({'part': nm, 'type': 'slide', 'axis': 'y', 'keys': [(0, 0.0), (45, -mm(drw_trav))]})
            elif typ in ('door', 'doors'):
                leaves = [(fa, fb, it.get('hinge', 'L'))] if typ == 'door' else [(fa, (fa + fb) / 2 - gap / 2, 'L'), ((fa + fb) / 2 + gap / 2, fb, 'R')]
                for li, (a, b, hinge) in enumerate(leaves):
                    nm = f'Door_{tag}' + ('ab'[li] if typ == 'doors' else '')
                    P.box(nm, ((a + b) / 2, yc_front, zc), (b - a, ft, ih), M['fronts'], bevel=0.0012, grain='z')
                    hx = (b - 0.04) if hinge == 'L' else (a + 0.04)
                    h = P.handle(nm + '_Handle', htype, hx, y_face, zc if hz_mode == 'centre' else zb - 0.06, M['handle'], hlen, vertical=True)
                    groups[nm] = [h.name] if h else []
                    if door_ang:
                        px = a if hinge == 'L' else b
                        tracks.append({'part': nm, 'type': 'rotate', 'axis': 'z', 'pivot': (px, y_face + 0.002, 0.0),
                                       'keys': [(0, 0.0), (45, -door_ang if hinge == 'L' else door_ang)]})
            ns = int(it.get('shelves', 0)) if typ != 'drawer' else 0
            for k in range(ns):
                zs = za + ih * (k + 1) / (ns + 1)
                ys0 = y_in0 + (0.004 if typ != 'open' else 0.0)
                P.box(f'Shelf_{tag}_{k + 1}', (xc, (ys0 + y_back_in) / 2, zs), (bw - 0.002, y_back_in - ys0, t), M['body'], bevel=0.001, grain='x')
            zt = za - gap
        x = xb
    motions = [{'clip': 'Open', 'reverse_clip': 'Close', 'frames': 45, 'tracks': tracks}] if tracks else []
    notes.append('overlay fronts' if overlay else 'inset fronts')
    import bpy
    from flib.common import bbox
    mn, mx = bbox([o for o in bpy.context.scene.objects if 'Handle' not in o.name])
    measures = {'body_W': mx.x - mn.x, 'body_D': mx.y - mn.y, 'body_H': mx.z}
    return {'root': S.get('delivery.root_name', 'Cabinet'), 'groups': groups, 'motions': motions, 'notes': notes, 'measures': measures}
