"""Scene helpers shared by every template: units, spec access with provenance, hierarchy, measuring, export.

Conventions (never change per product):
  * spec numbers are millimetres, geometry is metres
  * Blender Z up, X = width, Y = depth, FRONT of the furniture looks towards -Y
    (the glTF exporter turns this into +Y up, front +Z)
  * origin = centre of the footprint on the floor (z = 0); floor lift is applied to the root at export
"""
import json
import math
import os

import bpy
from mathutils import Vector

PKG = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))     # .../dev/factory
PROVENANCE = ('page_text', 'spec_drawing', 'measured_photo', 'assumed', 'template_default', 'owner')


def mm(x):
    return float(x) / 1000.0


class Spec:
    """Read-only view on one variant (size x option) of a product spec.

    A value in the spec is either a plain number/string, or {"v": value, "from": provenance, "note": "..."}.
    get() unwraps it and remembers where it came from, so the QC report can list every number that was
    assumed and every template default that was used because the spec said nothing."""

    def __init__(self, spec, size, option, job_dir):
        self.raw, self.size, self.option, self.job_dir = spec, size, option, job_dir
        self.used = {}          # dotted path -> (value, provenance, note)
        over = dict(size.get('overrides', {}))
        over.update(option.get('overrides', {}))
        self.over = over

    def get(self, path, default=None, required=False):
        if path in self.over:
            node, found = self.over[path], True
        else:
            node, found = self.raw, True
            for key in path.split('.'):
                if isinstance(node, list):
                    key = int(key)
                    found = key < len(node)
                else:
                    found = isinstance(node, dict) and key in node
                if not found:
                    break
                node = node[key]
        if not found:
            if required:
                raise KeyError(f'spec is missing "{path}"')
            self.used[path] = (default, 'template_default', '')
            return default
        if isinstance(node, dict) and 'v' in node:
            self.used[path] = (node['v'], node.get('from', 'assumed'), node.get('note', ''))
            return node['v']
        if not isinstance(node, (dict, list)):
            self.used[path] = (node, 'unlabelled' if path not in self.over else 'size_override', '')
        return node

    def m(self, path, default_mm=None, required=False):
        v = self.get(path, default_mm, required)
        return None if v is None else mm(v)

    def dims(self):
        """W, D, H of this size in metres (the page's numbers; QC compares the result with them)."""
        s = self.size
        return mm(s['W']), mm(s['D']), mm(s['H'])

    def material_spec(self, role, fallback=None):
        mats = self.option.get('materials', {})
        if role in mats:
            return mats[role]
        if fallback and fallback in mats:
            return mats[fallback]
        common = self.raw.get('materials', {})
        if role in common:
            return common[role]
        if fallback and fallback in common:
            return common[fallback]
        return None


def reset(fps=30):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scn = bpy.context.scene
    scn.unit_settings.system = 'METRIC'
    scn.render.fps = fps
    return scn


def make_root(name, children=None):
    scn = bpy.context.scene
    root = bpy.data.objects.new(name, None)
    scn.collection.objects.link(root)
    for ob in list(scn.objects):
        if ob is not root and ob.parent is None and (children is None or ob in children):
            ob.parent = root
    return root


def parent(children, to):
    O = bpy.data.objects
    to = O[to] if isinstance(to, str) else to
    for c in children:
        c = O[c] if isinstance(c, str) else c
        c.parent = to


def bbox(objs=None):
    """World bounding box (min, max) of mesh objects in the pose they are in now."""
    bpy.context.view_layer.update()
    mn = Vector((1e9,) * 3)
    mx = Vector((-1e9,) * 3)
    for o in (objs or bpy.context.scene.objects):
        if o.type != 'MESH':
            continue
        mw = o.matrix_world
        for v in o.data.vertices:
            w = mw @ v.co
            mn = Vector(map(min, mn, w))
            mx = Vector(map(max, mx, w))
    return mn, mx


def tri_count():
    return sum(sum(len(p.vertices) - 2 for p in o.data.polygons) for o in bpy.context.scene.objects if o.type == 'MESH')


def finalize_meshes():
    """Triangulate n-gons (lets the exporter write tangents) on every mesh."""
    import bmesh
    for o in bpy.context.scene.objects:
        if o.type != 'MESH':
            continue
        bm = bmesh.new()
        bm.from_mesh(o.data)
        ng = [f for f in bm.faces if len(f.verts) > 4]
        if ng:
            bmesh.ops.triangulate(bm, faces=ng)
            bm.to_mesh(o.data)
        bm.free()


def export_glb(path, animated=False, extra_kw=None):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    kw = dict(filepath=path, export_format='GLB', export_image_format='AUTO', export_apply=True,
              export_tangents=True, export_extras=True, export_yup=True)
    if animated:
        from . import motions
        kw.update(motions.EXPORT_KW)
    else:
        kw['export_animations'] = False
    if extra_kw:
        kw.update(extra_kw)
    bpy.ops.export_scene.gltf(**kw)
    return path


class quiet:
    """Send everything Blender / Cycles / the exporter print (C-level stdout) to a log file, so the OK / FAIL lines of
    make.py stay readable.  Python prints made inside the block go to the log as well."""

    def __init__(self, log_path):
        self.log_path = log_path

    def __enter__(self):
        import sys
        sys.stdout.flush()
        os.makedirs(os.path.dirname(self.log_path), exist_ok=True)
        self.saved = os.dup(1)
        self.fd = os.open(self.log_path, os.O_WRONLY | os.O_CREAT | os.O_APPEND)
        os.dup2(self.fd, 1)
        return self

    def __exit__(self, *exc):
        import sys
        sys.stdout.flush()
        os.dup2(self.saved, 1)
        os.close(self.saved)
        os.close(self.fd)
        return False


def used_material_names():
    """Names of the Blender materials that are on at least one mesh in the scene."""
    return {s.material.name for o in bpy.context.scene.objects if o.type == 'MESH' for s in o.material_slots if s.material}


def load_json(path):
    with open(path, encoding='utf-8') as f:
        return json.load(f)


def deg(a):
    return math.radians(a)
