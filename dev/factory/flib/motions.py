"""Generic furniture 'motions' -> Blender NLA tracks -> glTF animation clips.  Shared by the parametric templates.

A motion is declared as data (the same shape a product spec can carry):

    MOTIONS = [{
        'clip': 'Extend',            # glTF animation name, played forward = towards the opened state
        'reverse_clip': 'Close',     # optional: the same motion time-mirrored, for viewers that cannot play backwards
        'frames': 84,                # length in frames (fps from the scene)
        'tracks': [
            {'part': 'Top_L',  'type': 'slide',  'axis': 'x', 'keys': [(0, 0.0), (34, -0.17), (58, -0.17), (84, -0.125)]},
            {'part': 'Back_L', 'type': 'rotate', 'axis': 'x', 'pivot': (0.0, 0.37, 0.40), 'keys': [(0, 0.0), (60, -25.0)]},
        ]}]

  slide : keys are metres, an offset from the modelled position along the PARENT's axis (Blender axes: X width, Y depth, Z up)
  rotate: keys are degrees about `axis` through `pivot` (a point on the hinge line, world metres as modelled).
          apply_pivots(MOTIONS) moves each part's origin onto its hinge; call it BEFORE parenting the parts.
Only object location / rotation is keyed, so the export contains plain node translation / rotation channels,
which every glTF viewer that supports animation can play (no shape keys, no bones).
"""
import math
import bpy
from mathutils import Matrix, Vector

AX = {'x': 0, 'y': 1, 'z': 2}
PATH = {'slide': 'location', 'rotate': 'rotation_euler'}


def set_pivot(ob, pivot):
    """Move the origin of `ob` to `pivot` (world metres) without moving its geometry.
    Call it before parenting and before any transform is applied to the object."""
    p = Vector(pivot) - ob.location
    ob.data.transform(Matrix.Translation(-p))
    ob.location = Vector(pivot)


def apply_pivots(motions):
    """Put the origin of every rotating part on its declared hinge point. Call before parenting."""
    done = {}
    for m in motions:
        for t in m['tracks']:
            if t['type'] != 'rotate' or 'pivot' not in t: continue
            p = tuple(t['pivot'])
            assert done.setdefault(t['part'], p) == p, f"{t['part']}: one part can only have one hinge point"
            if tuple(bpy.data.objects[t['part']].location) != p: set_pivot(bpy.data.objects[t['part']], p)


def parent_keep(child, parent):
    """Parent without moving the child (needed once the parent's origin is not at the world origin)."""
    bpy.context.view_layer.update()
    child.parent = parent
    child.matrix_parent_inverse = parent.matrix_world.inverted()


def _value(track, v):
    return v if track['type'] == 'slide' else math.radians(v)


def add_motions(motions, gap=36):
    """Create one NLA track per clip on every part the clip moves. Clips are laid one after another on the
    timeline with NOTHING extrapolation, so each can be exported alone and frame 0 shows the rest pose.
    Returns ({(clip, part, data_path, index): fcurve}, {clip: (first_frame, last_frame)})."""
    O = bpy.data.objects
    base = {}
    for m in motions:
        for t in m['tracks']:
            ob = O[t['part']]
            ob.rotation_mode = 'XYZ'
            base.setdefault((t['part'], PATH[t['type']]), tuple(getattr(ob, PATH[t['type']])))
    curves, ranges, start = {}, {}, 0
    for m in motions:
        variants = [(m['clip'], False)] + ([(m['reverse_clip'], True)] if m.get('reverse_clip') else [])
        by_part = {}
        for t in m['tracks']: by_part.setdefault(t['part'], []).append(t)
        for clip, mirrored in variants:
            for part, tracks in by_part.items():
                ob = O[part]
                ad = ob.animation_data or ob.animation_data_create()
                act = bpy.data.actions.new(f'{clip}_{part}')
                ad.action = act
                for t in tracks:
                    path, i = PATH[t['type']], AX[t['axis']]
                    keys = sorted((m['frames'] - f, v) for f, v in t['keys']) if mirrored else t['keys']
                    for f, v in keys:
                        getattr(ob, path)[i] = base[(part, path)][i] + _value(t, v)
                        ob.keyframe_insert(data_path=path, index=i, frame=start + f)
                for fc in act.fcurves:
                    for kp in fc.keyframe_points:      # ease in / ease out, flat at every key: no overshoot
                        kp.interpolation = 'BEZIER'; kp.handle_left_type = kp.handle_right_type = 'AUTO_CLAMPED'
                    fc.update()
                    curves[(clip, part, fc.data_path, fc.array_index)] = fc
                tr = ad.nla_tracks.new(); tr.name = clip
                st = tr.strips.new(clip, start, act)
                st.extrapolation = 'NOTHING'; st.blend_type = 'REPLACE'
                ad.action = None
            ranges[clip] = (start, start + m['frames'])
            start += m['frames'] + gap
    set_pose(motions, base, end=False)
    return curves, ranges


def set_pose(motions, base=None, end=False):
    """Put every moved part on the first (rest) or last (opened) key of its forward clip."""
    O = bpy.data.objects
    for m in motions:
        for t in m['tracks']:
            ob = O[t['part']]; path, i = PATH[t['type']], AX[t['axis']]
            b = base[(t['part'], path)][i] if base else 0.0
            getattr(ob, path)[i] = b + _value(t, t['keys'][-1 if end else 0][1])
    bpy.context.view_layer.update()


EXPORT_KW = dict(export_animations=True, export_animation_mode='NLA_TRACKS', export_force_sampling=True,
                 export_anim_slide_to_zero=True, export_optimize_animation_size=True, export_frame_range=False)
