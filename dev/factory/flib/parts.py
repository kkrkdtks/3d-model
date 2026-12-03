"""Reusable furniture part generators.  Every function makes ONE named object in world metres
(Blender Z up, X width, front = -Y), with smooth shading + sharp edges by angle, small bevels where real
furniture has them, and a box UV in real-world metres scaled to the material's tile size (grain along `grain`).

Building blocks
  outline / rrect        2D outlines (rect, rounded, round, oval, superellipse), optional inset, constant vertex count
  loft / slab            rings -> mesh ; outline + edge profile -> a board with a proper edge
  edge_profile           square | bevel | bullnose | roundover | knife   (table tops, shelves, seats)
  top                    table top (one piece or a half for extension tables); ceramic_top = thin ceramic on a set-back substrate
  leg                    round taper | square taper | turned (profile) ; horizontal cut ends, exact heights
  sweep                  tube / flat bar along a path with rounded bends: metal tube legs, sled bases, chair rails, handles
  box / boxes            bevelled boards: aprons, rails, stretchers, carcass panels, door and drawer fronts
  pad                    upholstered cushion: rounded sides, crowned top, optional piping / seam line; bend_z wraps it (chair backs)
  carcass_boards, profile_board, handle   cabinet body as separate boards (own grain each, butt / mitre joints, chamfered
                         front edge), handles bar | knob | edge | none
  channel_panel          channel-tufted upholstered panel (headboards, bench backs)
  glide                  floor glide / foot cap

DETAILS (bottom of this file) is the catalogue of detail switches a spec can set, with the evidence that triggers each.
"""
import math

import bmesh
import bpy
from mathutils import Matrix, Vector

AX = {'x': 0, 'y': 1, 'z': 2}


# ------------------------------------------------------------------ object creation, shading, UVs

def box_uv(ob, grain='x', tile_u=0.5, tile_v=None):
    """Box projection in world metres. Image u (the grain / weave direction of the texture) runs along `grain`
    wherever that axis lies in the face's plane; u / tile_u, v / tile_v = real-world scale."""
    tile_v = tile_v or tile_u
    me = ob.data
    uv = me.uv_layers.new(name='UVMap') if not me.uv_layers else me.uv_layers[0]
    g = AX[grain]
    verts = me.vertices
    for poly in me.polygons:
        n = poly.normal
        ax = max(range(3), key=lambda i: abs(n[i]))
        others = [i for i in range(3) if i != ax]
        if g in others:
            ui, vi = g, [o for o in others if o != g][0]
        else:
            ui, vi = others[0], others[1]
        for li in poly.loop_indices:
            p = verts[me.loops[li].vertex_index].co
            uv.data[li].uv = (p[ui] / tile_u, p[vi] / tile_v)


def finish(name, bm, mat=None, grain='x', sharp=35.0, uv=True):
    """bmesh -> linked object: outward normals, smooth faces, sharp edges where faces meet at more than `sharp` degrees."""
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    lim = math.radians(sharp)
    for f in bm.faces:
        f.smooth = True
    for e in bm.edges:
        if len(e.link_faces) == 2 and e.calc_face_angle(0.0) > lim:
            e.smooth = False
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    if mat is not None:
        me.materials.append(mat.bmat)
        if uv and mat.textured:
            box_uv(ob, mat.grain or grain, mat.tile_u, mat.tile_v)
    return ob


def place(ob, loc=(0, 0, 0), rot=(0, 0, 0), order='XYZ'):
    """Bake a rotation (degrees, about the origin) then a translation into the mesh; the object stays at identity."""
    from mathutils import Euler
    m = Matrix.Translation(Vector(loc)) @ Euler([math.radians(a) for a in rot], order).to_matrix().to_4x4()
    ob.data.transform(m)
    ob.data.update()
    return ob


def bend_z(ob, radius, y0=0.0):
    """Wrap an upright panel around a vertical axis: x becomes arc length. Centre of curvature at y = y0 - radius,
    so with radius > 0 the two ends come FORWARD (towards -Y, the front) like a chair back hugging the sitter."""
    cy = y0 - radius
    for v in ob.data.vertices:
        th = v.co.x / radius
        rho = radius + (v.co.y - y0)
        v.co.x = rho * math.sin(th)
        v.co.y = cy + rho * math.cos(th)
    ob.data.update()
    return ob


def join(name, objs):
    """Join objects into one (same material slots kept)."""
    ctx = bpy.context
    bpy.ops.object.select_all(action='DESELECT')
    for o in objs:
        o.select_set(True)
    ctx.view_layer.objects.active = objs[0]
    bpy.ops.object.join()
    objs[0].name = name
    objs[0].data.name = name
    return objs[0]


# ------------------------------------------------------------------ outlines

def rrect(x0, x1, y0, y1, r, corners=(True, True, True, True), seg=8):
    """Counter-clockwise rectangle outline; corners = (front-right, back-right, back-left, front-left) rounded or sharp.
    Always the same vertex count for the same flags, so rings with different insets can be lofted."""
    pts = []
    spec = (((x1, y0), -90), ((x1, y1), 0), ((x0, y1), 90), ((x0, y0), 180))
    for k, ((cx, cy), a0) in enumerate(spec):
        if corners[k] and r > 0:
            ox = cx - r if cx == x1 else cx + r
            oy = cy + r if cy == y0 else cy - r
            for i in range(seg + 1):
                a = math.radians(a0 + 90.0 * i / seg)
                pts.append((ox + r * math.cos(a), oy + r * math.sin(a)))
        else:
            pts.append((cx, cy))
    return pts


def outline(shape, W, D, r=0.0, inset=0.0, seg=8, n=64, power=3.0):
    """Closed CCW outline centred on the origin. shape: rect | rounded | stadium | round | oval | superellipse | dshape."""
    a, b = W / 2 - inset, D / 2 - inset
    if shape == 'rect':
        return [(a, -b), (a, b), (-a, b), (-a, -b)]
    if shape in ('rounded', 'stadium'):
        rr = min(a, b) if shape == 'stadium' else r - inset
        rr = max(min(rr, a - 1e-5, b - 1e-5), 0.0004)
        return rrect(-a, a, -b, b, rr, seg=seg)
    if shape in ('round', 'oval'):
        return [(a * math.cos(2 * math.pi * i / n), b * math.sin(2 * math.pi * i / n)) for i in range(n)]
    if shape == 'superellipse':
        e = 2.0 / power
        out = []
        for i in range(n):
            t = 2 * math.pi * i / n
            c, s = math.cos(t), math.sin(t)
            out.append((a * math.copysign(abs(c) ** e, c), b * math.copysign(abs(s) ** e, s)))
        return out
    if shape == 'dshape':            # seat outline: squarer front (towards -Y, exponent `power`), round back (ellipse)
        out = []
        for i in range(n):
            t = 2 * math.pi * i / n
            c, s = math.cos(t), math.sin(t)
            e = 2.0 / power if s < 0 else 1.0
            out.append((a * math.copysign(abs(c) ** e, c), b * math.copysign(abs(s) ** e, s)))
        return out
    raise ValueError(f'unknown outline shape {shape}')


# ------------------------------------------------------------------ loft / slab / edge profiles

def loft(rings, cap0=True, cap1=True, bm=None, closed=True):
    bm = bm or bmesh.new()
    vr = [[bm.verts.new(p) for p in ring] for ring in rings]
    n = len(rings[0])
    for a, b in zip(vr, vr[1:]):
        for i in range(n if closed else n - 1):
            j = (i + 1) % n
            bm.faces.new((a[i], a[j], b[j], b[i]))
    if cap0:
        bm.faces.new(list(reversed(vr[0])))
    if cap1:
        bm.faces.new(vr[-1])
    return bm


def edge_profile(edge, z0, z1, size=None, micro=0.0008, arc=6, lip=None):
    """(inset, z) points from the bottom face to the top face of a board with thickness z1 - z0.

    square     crisp edge with a 0.8 mm micro-bevel (catches a highlight like a real cut edge)
    bevel      chamfer of `size` on the top edge (default 3 mm)
    roundover  quarter-round of radius `size` on the top edge, micro-bevel below (default 40 % of the thickness)
    underround quarter-round of radius `size` on the BOTTOM edge (soft underside of a sub-top or seat board)
    bullnose   full half-round edge
    knife      underside cut back by `size` (default 35 mm) leaving a visible edge of `lip` (default 4 mm): the 'floating thin top' look
    """
    t = z1 - z0
    if edge == 'square':
        return [(micro, z0), (0, z0 + micro), (0, z1 - micro), (micro, z1)]
    if edge == 'bevel':
        c = min(size or 0.003, t * 0.8)
        return [(micro, z0), (0, z0 + micro), (0, z1 - c), (c, z1)]
    if edge == 'roundover':
        r = min(size or t * 0.4, t - micro)
        pts = [(micro, z0), (0, z0 + micro)]
        return pts + [(r - r * math.cos(math.radians(90 * i / arc)), z1 - r + r * math.sin(math.radians(90 * i / arc))) for i in range(arc + 1)]
    if edge == 'underround':
        r = min(size or t * 0.6, t - micro)
        pts = [(r - r * math.sin(math.radians(90 * i / arc)), z0 + r - r * math.cos(math.radians(90 * i / arc))) for i in range(arc + 1)]
        return pts + [(0, z1 - micro), (micro, z1)]
    if edge == 'bullnose':
        r = t / 2
        return [(r - r * math.cos(math.radians(a)), z0 + r + r * math.sin(math.radians(a)))
                for a in [-90 + 180 * i / (2 * arc) for i in range(2 * arc + 1)]]
    if edge == 'knife':
        k = size or 0.035
        lip = min(0.004, t * 0.3) if lip is None else min(lip, t - micro)
        return [(k, z0), (0, z1 - lip), (0, z1 - micro), (micro, z1)]
    raise ValueError(f'unknown edge profile {edge}')


def slab(name, ring_fn, profile, mat, grain='x', sharp=35.0):
    """Board from an outline function ring_fn(inset) -> [(x, y)] and an edge profile [(inset, z)] bottom -> top."""
    rings = [[(x, y, z) for x, y in ring_fn(ins)] for ins, z in profile]
    return finish(name, loft(rings), mat, grain, sharp)


def top(name, shape, W, D, z_top, t, mat, edge='square', edge_size=None, corner_r=0.03, grain='x', seg=10, n=72,
        half=None, gap=0.0, inset=0.0, lip=None):
    """Table top / shelf / seat board. half = 'L' | 'R' makes one half of a top split across X (extension tables):
    the outer corners keep their radius and edge profile, the seam side is cut square, `gap` wide in total."""
    prof = edge_profile(edge, z_top - t, z_top, edge_size, lip=lip)
    if half is None:
        return slab(name, lambda i: outline(shape, W, D, corner_r, i + inset, seg, n), prof, mat, grain)
    assert shape in ('rect', 'rounded'), 'split tops are implemented for rect / rounded outlines'
    r = corner_r if shape == 'rounded' else 0.0

    def ring(i):
        i += inset
        rr = max(r - i, 0.0004) if r else 0.0
        if half == 'L':
            return rrect(-W / 2 + i, -gap / 2, -D / 2 + i, D / 2 - i, rr, (False, False, bool(r), bool(r)), seg)
        return rrect(gap / 2, W / 2 - i, -D / 2 + i, D / 2 - i, rr, (bool(r), bool(r), False, False), seg)
    return slab(name, ring, prof, mat, grain)


def ceramic_top(name, shape, W, D, z_top, cer_t, sub_t, sub_inset, mat_cer, mat_sub, corner_r=0.03, edge='square',
                edge_size=None, sub_edge='square', sub_edge_size=None, half=None, gap=0.0, grain='x', n=72, sub_edge_lip=None):
    """Thin ceramic / stone sheet on a substrate board (MDF, plywood). sub_inset > 0 sets the substrate back from the
    edge so only the thin sheet reads from the side; sub_edge='knife' gives a chamfered underside instead.
    Returns (ceramic, substrate); names: <name>, <name>Base (suffix _L/_R goes last)."""
    suf = f'_{half}' if half else ''
    base = name[:-len(suf)] if suf and name.endswith(suf) else name
    c = top(base + suf, shape, W, D, z_top, cer_t, mat_cer, edge, edge_size, corner_r, grain, half=half, gap=gap, n=n)
    s = top(base + 'Base' + suf, shape, W, D, z_top - cer_t, sub_t, mat_sub, sub_edge, sub_edge_size,
            max(corner_r - sub_inset * 0.6, 0.001), grain, half=half, gap=gap, inset=sub_inset, n=n, lip=sub_edge_lip)
    return c, s


# ------------------------------------------------------------------ legs, columns

def leg(name, foot, head, mat, section='round', profile=None, r_foot=0.018, r_head=0.03, seg=24, grain='z', bevel=0.003):
    """Leg / post / column between two points with HORIZONTAL cut ends (so heights are exact even when splayed).

    section 'round'  : circular; 'square': square with a small corner bevel (r = half the side)
    profile          : [(t, radius)] with t 0 = foot .. 1 = head.  Default = straight taper r_foot -> r_head.
                       Many points = a turned leg (beads, vases); 2 equal radii = a plain tube or column."""
    foot, head = Vector(foot), Vector(head)
    profile = profile or [(0.0, r_foot), (1.0, r_head)]
    rings = []
    eb = min(bevel, 0.4 * profile[0][1])
    et = min(bevel, 0.4 * profile[-1][1])
    L = (head.z - foot.z) or 1e-6

    def R(t):                       # radius of the given profile at t (linear between its points)
        for (t0, r0), (t1, r1) in zip(profile, profile[1:]):
            if t <= t1:
                return r0 + (r1 - r0) * (t - t0) / max(t1 - t0, 1e-9)
        return profile[-1][1]
    prof = ([(0.0, profile[0][1] - eb), (eb / L, R(eb / L))] + list(profile[1:-1])
            + [(1 - et / L, R(1 - et / L)), (1.0, profile[-1][1] - et)])
    for t, r in prof:
        c = foot.lerp(head, t)
        if section == 'round':
            ring = [(c.x + r * math.cos(2 * math.pi * i / seg), c.y + r * math.sin(2 * math.pi * i / seg), c.z) for i in range(seg)]
        else:
            ring = [(c.x + x, c.y + y, c.z) for x, y in rrect(-r, r, -r, r, min(bevel * 1.5, r * 0.3), seg=2)]
        rings.append(ring)
    return finish(name, loft(rings), mat, grain, sharp=40.0)


def glide(name, x, y, r, h, mat, z0=0.0):
    return leg(name, (x, y, z0), (x, y, z0 + h), mat, profile=[(0, r * 0.9), (1, r)], seg=20, bevel=0.0008)


# ------------------------------------------------------------------ sweep (tubes, bars, piping)

def fillet_path(pts, r, seg=6, closed=False):
    """Round every interior corner of a polyline with radius r."""
    pts = [Vector(p) for p in pts]
    if r <= 0 or len(pts) < 3:
        return pts
    out = []
    n = len(pts)
    rng = range(n) if closed else range(1, n - 1)
    if not closed:
        out.append(pts[0])
    for i in rng:
        p0, p1, p2 = pts[i - 1], pts[i], pts[(i + 1) % n]
        a, b = (p0 - p1), (p2 - p1)
        la, lb = a.length, b.length
        a.normalize(); b.normalize()
        ang = a.angle(b)
        if ang > math.pi - 1e-3:
            out.append(p1)
            continue
        d = min(r / math.tan(ang / 2), la * 0.49, lb * 0.49)
        rr = d * math.tan(ang / 2)
        centre = p1 + (a + b).normalized() * (rr / math.sin(ang / 2))
        s, e = p1 + a * d, p1 + b * d
        v0, v1 = (s - centre).normalized(), (e - centre).normalized()
        for k in range(seg + 1):
            out.append(centre + v0.slerp(v1, k / seg).normalized() * rr)
    if not closed:
        out.append(pts[-1])
    return out


def sweep(name, path, mat, radius=0.01, rect=None, seg=12, bend_r=0.0, bend_seg=6, closed=False, radii=None, up=None,
          grain='x', cap_round=False, sharp=35.0):
    """Section swept along a path. Round tube (radius, or radii=(start, end) for a taper) or flat bar rect=(w, h)
    where h lies along `up` (give `up` = the normal of the plane the path lies in)."""
    P = fillet_path(path, bend_r, bend_seg, closed)
    n = len(P)
    tang = []
    for i in range(n):
        a = P[i - 1] if (i > 0 or closed) else P[i]
        b = P[(i + 1) % n] if (i < n - 1 or closed) else P[i]
        tang.append((b - a).normalized())
    frames = []
    if up is not None:
        upv = Vector(up).normalized()
        for t in tang:
            nrm = (upv - t * upv.dot(t))
            nrm = nrm.normalized() if nrm.length > 1e-6 else t.orthogonal().normalized()
            frames.append((t.cross(nrm).normalized(), nrm))
    else:
        nrm = tang[0].orthogonal().normalized()
        for i, t in enumerate(tang):
            if i:
                axis = tang[i - 1].cross(t)
                if axis.length > 1e-8:
                    nrm = Matrix.Rotation(tang[i - 1].angle(t), 3, axis.normalized()) @ nrm
            nrm = (nrm - t * nrm.dot(t)).normalized()
            frames.append((t.cross(nrm).normalized(), nrm))
    if rect:
        w, h = rect
        bev = min(0.0015, w * 0.2, h * 0.2)
        sec = rrect(-w / 2, w / 2, -h / 2, h / 2, bev, seg=1)
    else:
        sec = None
    lens = [0.0]
    for i in range(1, n):
        lens.append(lens[-1] + (P[i] - P[i - 1]).length)
    total = lens[-1] or 1.0
    rings = []
    for i in range(n):
        s, u = frames[i]
        if sec:
            ring = [tuple(P[i] + s * x + u * y) for x, y in sec]
        else:
            r = radius if not radii else radii[0] + (radii[1] - radii[0]) * lens[i] / total
            ring = [tuple(P[i] + s * (r * math.cos(2 * math.pi * k / seg)) + u * (r * math.sin(2 * math.pi * k / seg))) for k in range(seg)]
        rings.append(ring)
    if cap_round and not closed and not sec:      # small dome at both ends (soft tube ends)
        r0 = radius if not radii else radii[0]
        r1 = radius if not radii else radii[1]
        for end, (c, t, r) in enumerate(((P[0], -tang[0], r0), (P[-1], tang[-1], r1))):
            s, u = frames[0 if end == 0 else -1]
            dome = []
            for a in (30, 60, 80):
                rr, off = r * math.cos(math.radians(a)), r * math.sin(math.radians(a))
                dome.append([tuple(c + t * off + s * (rr * math.cos(2 * math.pi * k / seg)) + u * (rr * math.sin(2 * math.pi * k / seg))) for k in range(seg)])
            rings = (list(reversed(dome)) + rings) if end == 0 else (rings + dome)
    if closed:
        rings.append(rings[0])
    bm = loft(rings, cap0=not closed, cap1=not closed)
    if closed:
        bmesh.ops.remove_doubles(bm, verts=bm.verts[:], dist=1e-6)
    return finish(name, bm, mat, grain, sharp)


# ------------------------------------------------------------------ boards

def boxes(name, parts, mat, bevel=0.0015, grain='x', seg=2):
    """One object made of axis-aligned boards: parts = [(centre, size), ...]; every edge gets a small bevel."""
    bm = bmesh.new()
    for c, s in parts:
        r = bmesh.ops.create_cube(bm, size=1.0)
        for v in r['verts']:
            v.co = Vector((v.co.x * s[0] + c[0], v.co.y * s[1] + c[1], v.co.z * s[2] + c[2]))
    if bevel:
        b = min([bevel] + [min(s) * 0.3 for _, s in parts])
        bmesh.ops.bevel(bm, geom=bm.edges[:], offset=b, segments=seg, profile=0.5, affect='EDGES', clamp_overlap=True)
    return finish(name, bm, mat, grain)


def box(name, c, s, mat, bevel=0.0015, grain='x', seg=2):
    return boxes(name, [(c, s)], mat, bevel, grain, seg)


# ------------------------------------------------------------------ upholstery

def pad(name, W, D, T, mat, shape='rounded', corner_r=0.05, power=3.0, crown=0.008, edge_r=0.015, belly=0.0, n=56,
        crown_rings=5, bottom_r=None, piping=None, seam=None, mat_piping=None, grain='x', arc=5):
    """Upholstered cushion lying flat, centred on the origin, bottom at z = 0, side height T, top crowned by `crown`.

    shape/corner_r/power  outline (see outline()); edge_r = rounding of the top edge; bottom_r of the bottom edge
    belly                 sideways bulge of the side wall (soft, filled cushions)
    piping = radius       a welt cord around the top edge;  seam = height (0..1 of T) of a seam line around the side
    Returns [pad, (piping), (seam)] : move them together with place()."""
    er = min(edge_r, T * 0.48)
    br = min(er if bottom_r is None else bottom_r, T * 0.48)
    seg = max(3, n // 8)

    def ring_xy(inset):
        return outline(shape, W, D, corner_r, inset, seg=seg, n=n, power=power)

    def bulge(z):
        return -belly * math.sin(math.pi * max(0.0, min(1.0, z / T))) if belly else 0.0

    prof = [(br * (1 - math.sin(math.radians(90 * k / arc))), br * (1 - math.cos(math.radians(90 * k / arc)))) for k in range(arc + 1)]
    if T - er - br > 1e-4 and belly:
        prof += [(0.0, br + (T - er - br) * k / 4) for k in range(1, 4)]
    k0 = 1 if T - er - br < 1e-4 else 0
    prof += [(er * (1 - math.cos(math.radians(90 * k / arc))), T - er + er * math.sin(math.radians(90 * k / arc))) for k in range(k0, arc + 1)]
    rings = [[(x, y, z) for x, y in ring_xy(ins + bulge(z))] for ins, z in prof]
    base = ring_xy(er)
    for k in range(1, crown_rings):
        s = 1.0 - k / crown_rings
        rings.append([(x * s, y * s, T + crown * (1 - s * s)) for x, y in base])
    # the bottom gets inner rings too (not one n-gon), so the pad can be bent or wrapped afterwards
    b0 = ring_xy(prof[0][0])
    under = [[(x * s, y * s, 0.0) for x, y in b0] for s in (0.34, 0.67)]
    rings = under + rings
    bm = loft(rings, cap0=False, cap1=False)
    allv = bm.verts[:]
    for ring, z, flip in ((allv[:len(base)], 0.0, True), (allv[-len(base):], T + crown, False)):
        c = bm.verts.new((0, 0, z))
        for i in range(len(ring)):
            a, b = ring[i], ring[(i + 1) % len(ring)]
            bm.faces.new((b, a, c) if flip else (a, b, c))
    out = [finish(name, bm, mat, grain, sharp=50.0)]
    if piping:
        ring = [Vector((x, y, T - er * 0.35)) for x, y in ring_xy(er * 0.25 - piping * 0.5)]
        out.append(sweep(name + '_Piping', ring, mat_piping or mat, radius=piping, seg=6, closed=True, grain=grain))
    if seam:
        ring = [Vector((x, y, T * seam)) for x, y in ring_xy(bulge(T * seam) - 0.0006)]
        out.append(sweep(name + '_Seam', ring, mat_piping or mat, radius=0.0016, seg=5, closed=True, grain=grain))
    return out


def channel_panel(name, W, H, T, mat, channels=6, y_front=0.0, z0=0.0, gap=0.004, crown=0.012, direction='vertical', edge_r=0.02):
    """Channel-tufted upholstered panel standing upright, its FRONT face at y = y_front looking to -Y, bottom at z0.
    `channels` rolls side by side (vertical) or stacked (horizontal); each is its own crowned pad segment, one object."""
    objs = []
    for i in range(channels):
        if direction == 'vertical':
            cw = W / channels
            p = pad(f'{name}_{i}', cw - gap, H, T, mat, 'rounded', corner_r=min(0.02, cw * 0.2), crown=crown, edge_r=edge_r, n=32, crown_rings=3, grain='y')[0]
            place(p, rot=(90, 0, 0))                                   # top face -> front (-Y), pad's D -> world Z
            place(p, loc=(-W / 2 + cw * (i + 0.5), y_front + T, z0 + H / 2))
        else:
            ch = H / channels
            p = pad(f'{name}_{i}', W, ch - gap, T, mat, 'rounded', corner_r=min(0.02, ch * 0.2), crown=crown, edge_r=edge_r, n=32, crown_rings=3, grain='x')[0]
            place(p, rot=(90, 0, 0))
            place(p, loc=(0, y_front + T, z0 + ch * (i + 0.5)))
        objs.append(p)
    return join(name, objs)


# ------------------------------------------------------------------ cabinets

def carcass(name, W, D, H, z0, t, mat, back=True, back_t=0.006, y_front=None, grain='x'):
    """Open box: sides, top, bottom (+ thin back). Centred on X, front face at y_front (default -D/2). One object."""
    y0 = -D / 2 if y_front is None else y_front
    yc = y0 + D / 2
    parts = [((-W / 2 + t / 2, yc, z0 + H / 2), (t, D, H)), ((W / 2 - t / 2, yc, z0 + H / 2), (t, D, H)),
             ((0, yc, z0 + H - t / 2), (W - 2 * t, D, t)), ((0, yc, z0 + t / 2), (W - 2 * t, D, t))]
    if back:
        parts.append(((0, y0 + D - back_t / 2, z0 + H / 2), (W - 2 * t, back_t, H - 2 * t)))
    return boxes(name, parts, mat, bevel=0.001, grain=grain)


def profile_board(name, a, b, inward, profile, mat, grain='x', mitre_a=False, mitre_b=False):
    """One board of a frame, given by its cross-section: carcass sides / tops with a chamfered front edge, mitred corners.

    a, b      the two OUTER corner points of the board in the X-Z plane: (x, z)
    inward    unit vector in the X-Z plane pointing into the frame (the board's thickness direction)
    profile   closed cross-section [(n, y)]: n = distance inwards from the outer face, y = depth coordinate (world)
    mitre_a/b cut that end at 45 degrees (the point at inset n is moved n along the board), else square."""
    ax, az = a
    bx, bz = b
    L = math.hypot(bx - ax, bz - az)
    dx, dz = (bx - ax) / L, (bz - az) / L
    rings = []
    for (ex, ez), sgn, mit in (((ax, az), 1.0, mitre_a), ((bx, bz), -1.0, mitre_b)):
        rings.append([(ex + inward[0] * n + (dx * n * sgn if mit else 0.0), y, ez + inward[1] * n + (dz * n * sgn if mit else 0.0)) for n, y in profile])
    return finish(name, loft(rings), mat, grain, sharp=25.0)


def board_section(t, y_front, y_back, chamfer=None, micro=0.0006):
    """Cross-section for profile_board: thickness t (n: 0 outer .. t inner), from y_front to y_back.
    chamfer = (across, deep): the front INNER edge is cut back, `across` of the thickness and `deep` along the depth
    (the 'picture frame' look of solid-wood carcasses); None = square front with a hairline bevel."""
    if chamfer and chamfer[0] > 0 and chamfer[1] > 0:
        ca, cd = min(chamfer[0], t - 0.001), chamfer[1]
        return [(0.0, y_front + micro), (micro, y_front), (t - ca, y_front), (t, y_front + cd), (t, y_back), (0.0, y_back)]
    return [(0.0, y_front + micro), (micro, y_front), (t - micro, y_front), (t, y_front + micro), (t, y_back), (0.0, y_back)]


def carcass_boards(name, W, D, H, z0, t, mat, back=True, back_t=0.006, y_front=None, joint='butt', chamfer=None):
    """Open box made of SEPARATE boards so that each one gets its own grain direction: sides (grain up),
    top and bottom (grain along the width), thin back.  joint: 'butt' (top / bottom between the sides) |
    'top_over' (top lies on the sides) | 'mitre' (45 degree corners).  chamfer: see board_section.
    Objects: <name>_Side_L/R, <name>_Top, <name>_Bottom, <name>_Back.  Returns them as a list."""
    y0 = -D / 2 if y_front is None else y_front
    sec = board_section(t, y0, y0 + D, chamfer)
    x0, x1, z1 = -W / 2, W / 2, z0 + H
    out = []
    if joint == 'mitre':
        out.append(profile_board(f'{name}_Side_L', (x0, z0), (x0, z1), (1, 0), sec, mat, 'z', True, True))
        out.append(profile_board(f'{name}_Top', (x0, z1), (x1, z1), (0, -1), sec, mat, 'x', True, True))
        out.append(profile_board(f'{name}_Side_R', (x1, z1), (x1, z0), (-1, 0), sec, mat, 'z', True, True))
        out.append(profile_board(f'{name}_Bottom', (x1, z0), (x0, z0), (0, 1), sec, mat, 'x', True, True))
    else:
        zt = z1 - t if joint == 'top_over' else z1          # sides stop under the top board for 'top_over'
        out.append(profile_board(f'{name}_Side_L', (x0, z0), (x0, zt), (1, 0), sec, mat, 'z'))
        out.append(profile_board(f'{name}_Side_R', (x1, zt), (x1, z0), (-1, 0), sec, mat, 'z'))
        xa, xb = (x0, x1) if joint == 'top_over' else (x0 + t, x1 - t)
        out.append(profile_board(f'{name}_Top', (xa, z1), (xb, z1), (0, -1), sec, mat, 'x'))
        out.append(profile_board(f'{name}_Bottom', (x1 - t, z0), (x0 + t, z0), (0, 1), sec, mat, 'x'))
    if back:
        out.append(box(f'{name}_Back', (0, y0 + D - back_t / 2 - 0.002, z0 + H / 2), (W - 2 * t + 0.002, back_t, H - 2 * t + 0.002), mat, bevel=0.0, grain='z'))
    return out


def handle(name, kind, x, y_face, z, mat, length=0.128, vertical=False, proj=0.028, r=0.005):
    """Handle on a front whose outer face is at y_face (front looks to -Y), centred at (x, z).
    bar: round bar on two posts | knob: round knob | edge: thin lip pull on the top edge | none/push: nothing."""
    if kind in (None, 'none', 'push', 'groove'):
        return None
    if kind == 'knob':
        ob = leg(name, (0, 0, 0), (0, 0, proj), mat, profile=[(0, r * 1.2), (0.45, r * 1.0), (0.7, r * 2.6), (1, r * 2.2)], seg=20, bevel=0.0015)
        return place(place(ob, rot=(90, 0, 0)), loc=(x, y_face, z))
    if kind == 'edge':
        return box(name, (x, y_face - 0.006, z), (length, 0.012, 0.004) if not vertical else (0.004, 0.012, length), mat, bevel=0.001)
    h = length / 2
    d = (0, 0, 1) if vertical else (1, 0, 0)
    a = Vector((x, y_face, z)) - Vector(d) * h
    b = Vector((x, y_face, z)) + Vector(d) * h
    off = Vector((0, -proj, 0))
    return sweep(name, [a, a + off, b + off, b], mat, radius=r, seg=10, bend_r=r * 1.6, bend_seg=4)


# ------------------------------------------------------------------ detail catalogue

DETAILS = {
    # key: (what it does, which reference evidence switches it on, templates that READ the switch (checked by tests/smoke.py),
    #       proven: the real product it was compared with on a sheet, or "smoke test only" (made-up product, never compared))
    'top.edge=square':        ('crisp edge with 0.8 mm micro-bevel', 'side photo shows a flat vertical edge', 'table_4leg, table_pedestal, cabinet (top board)', 'smoke test only'),
    'top.edge=bevel':         ('chamfered top edge', 'close-up shows a slanted facet on the edge', 'table_4leg, table_pedestal', '모모 식탁 (세라믹 모서리 2.5 mm)'),
    'top.edge=roundover':     ('quarter-round top edge', 'page text "라운드 엣지" or a soft highlight along the edge', 'table_4leg, table_pedestal, bench_stool (board seat), rug', '아르 식탁'),
    'top.edge=underround':    ('rounded underside edge', 'close-up from below shows a soft lower edge', 'table_4leg, table_pedestal (substrate)', '모모 식탁 (상판 아래판)'),
    'top.edge=bullnose':      ('half-round edge', 'edge reads as a full roll in the side photo', 'table_4leg, table_pedestal, bench_stool (board seat)', 'smoke test only'),
    'top.edge=knife':         ('underside cut back, thin floating edge', 'spec drawing shows a slanted underside; edge looks thinner than the stated thickness', 'table_4leg, table_pedestal', '아르 식탁 (아래판)'),
    'top.ceramic':            ('thin ceramic sheet on a substrate, substrate set back or chamfered', 'page states e.g. "12T 세라믹 + MDF"; two layers visible at the edge', 'table_4leg, table_pedestal', '모모 식탁, 아르 식탁'),
    'legs.shape=round_taper': ('round leg, thinner at the floor', 'leg outline converges; round highlight', 'table_4leg, chair_frame, bench_stool, bed_frame, cabinet, hybrid_soft', '모모 식탁, 퓨어 체어'),
    'legs.shape=square_taper': ('square leg, thinner at the floor', 'flat faces with a corner line', 'table_4leg, chair_frame, bench_stool, bed_frame, cabinet, hybrid_soft', '오크 벤치, 리얼트리 침대'),
    'legs.shape=turned':      ('lathe profile with beads / vases', 'close-up shows rings or swellings', 'table_4leg, bench_stool', 'smoke test only'),
    'legs.shape=tube':        ('constant metal tube', 'page says 철제/스틸; constant thickness', 'table_4leg, chair_frame, bench_stool, bed_frame, hybrid_soft', 'smoke test only'),
    'base.type=sled':         ('flat bar loop on the floor under a carcass', 'legs joined along the floor', 'cabinet', 'smoke test only (sled bases for tables / chairs: NOT YET)'),
    'column (pedestal)':      ('central column (cone, cylinder, profile) + optional plate and base plate', 'single central support', 'table_pedestal', '아르 식탁 (cone); profile + base plate: smoke test only'),
    'plinth (recessed)':      ('column stands on a set-back ring: shadow line at the floor', 'dark ring where a cone base meets the floor', 'table_pedestal', '아르 식탁'),
    'legs.splay':             ('legs lean outwards', 'front and side photos: foot outside the top joint', 'table_4leg, bench_stool (degrees); chair_frame (foot / top spacing)', '모모 식탁, 오크 벤치, 퓨어 체어'),
    'legs.shoulder':          ('leg runs on above the frame to the top underside with a rounded shoulder', 'close-up of the corner: leg top visible in the shadow gap', 'table_4leg', '모모 식탁'),
    'legs.post':              ('foot-end legs are corner posts as high as the rails; rails butt into them', 'corner photo: leg face continues up beside the rail', 'bed_frame', '리얼트리 침대'),
    'apron.shadow_gap':       ('gap between top and frame', 'dark line under the top in side photos', 'table_4leg', '모모 식탁'),
    'apron.setback':          ('rails set in from the leg faces', 'leg face proud of the rail in close-ups', 'table_4leg, bench_stool, bed_frame (rails.setback)', '모모 식탁, 오크 벤치, 리얼트리 침대'),
    'apron.recess':           ('recess in the top edge of the long rails (finger pull)', 'front photo: the rail dips under the leaf pull', 'table_4leg', '모모 식탁'),
    'stretchers':             ('cross stretchers under the top / H-stretcher between the legs', 'visible in photos', 'table_4leg (under the top), bench_stool (H-stretcher)', '모모 식탁 (under the top); H-stretcher: smoke test only'),
    'glides':                 ('floor glides under feet', 'close-up of the foot; "수평조절"', 'table_4leg, table_pedestal, chair_frame, bench_stool, bed_frame', '모모 식탁, 퓨어 체어, 오크 벤치'),
    'hardware.slides':        ('extension runners, leaf carrier (kept dark and set in)', 'gif of the mechanism; underside photo', 'table_4leg', '모모 식탁'),
    'body.joint=mitre|butt|top_over': ('how carcass boards meet; each board has its own grain direction', 'front photo: 45 degree lines at the corners = mitre', 'cabinet', '리얼트리 협탁 (mitre); others: smoke test only'),
    'body.front_chamfer':     ('front inner edge of the carcass cut back ("picture frame")', 'front photo: narrow flat face then a slope inwards', 'cabinet', '리얼트리 협탁'),
    'bays.stack':             ('drawers / doors / open niches stacked in one bay', 'front photo: e.g. a drawer above an open niche', 'cabinet', '리얼트리 협탁 (drawer over niche); door stacks: smoke test only'),
    'fronts.gap / recess / grow': ('shadow gaps between fronts; inset fronts set back or covering a chamfer', 'always for cabinets; 3/4 photo shows how far the front sits back', 'cabinet', '리얼트리 협탁'),
    'handles=bar|knob|edge|none': ('handle type per front', 'close-up of the fronts', 'cabinet', 'none: 리얼트리 협탁; bar / knob / edge: smoke test only'),
    'headboard.type=flat|panel|channel': ('flat board, stiles + panels (+ cap rail), or channel-tufted upholstery', 'front photo of the headboard', 'bed_frame', 'panel + cap rail: 리얼트리 침대; flat / channel: smoke test only'),
    'head_cushions':          ('pillows hung on straps; width clamped per size', 'front photo; option list ("헤드쿠션 2EA")', 'bed_frame', '리얼트리 침대 Q (stand-in quality)'),
    'cushion.crown':          ('domed top of a cushion', 'highlight falls off towards the edges', 'chair_frame, bench_stool, bed_frame (mattress, pillows)', '퓨어 체어, 오크 벤치'),
    'cushion.piping':         ('welt cord along the edge', 'visible cord line in close-ups', 'chair_frame, bench_stool, bed_frame (mattress)', 'smoke test only'),
    'cushion.seam':           ('seam line around the side', 'stitch line in close-ups', 'chair_frame, bench_stool', '퓨어 체어'),
    'cushion.tufting=channel': ('parallel channels', 'vertical / horizontal rolls', 'bed_frame (headboard.type=channel)', 'smoke test only'),
    'rug.binding / rug.image': ('edge binding tape; a top-view photo mapped once as the pattern', 'top-view photo of the rug', 'rug', 'smoke test only'),
    'cushion.stitches':       ('visible top-stitch thread', 'NOT YET: needs a normal-map decal; record in remaining differences', '-', 'NOT YET'),
    'cushion.tufting=button': ('button tufting, diamond folds', 'NOT YET (needs sculpted folds); use hybrid route', '-', 'NOT YET'),
    'curved rear posts, arms': ('chair posts that curve into the back rail, armrests', 'NOT YET', '-', 'NOT YET'),
}
