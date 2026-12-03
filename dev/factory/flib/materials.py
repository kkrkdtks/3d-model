"""ONE material library for every template.

A material in a spec is  {"material": "<id>", "hex": "#RRGGBB", "hex_from": "where the colour was read", ...}
optional: "contrast" (0..2, how strongly the texture's own pattern shows, default 1), "scale" (texture size multiplier),
          "roughness" (target mean roughness), "grain" ("x"|"y"|"z": overrides the part's default grain direction),
          "label" (what the PAGE calls this material, in Korean, e.g. "고무나무 원목 · 월넛 색": printed in 납품메모.md
          instead of the library texture's name, because a walnut-coloured rubberwood frame is not walnut).

Ids, in the order they are looked up:
  <studio id>      the 가구스킨스튜디오 library (repo/materials/library.json): leather-*, fabric-*, clione-*, stone-*,
                   wood-*, paint-*, metal-*, glass-*, rattan-*, other-*.  Neutral textures in real-world scale
                   (tileCm x tileHeightCm), colour from the hex.  Same ids as the app, so a model can be re-skinned there.
  ph:<slug>        a CC0 Poly Haven texture set fetched by fetch_assets.py into assets/polyhaven/<slug>/
  swatch:<id>      a material made from the brand's own swatch photo (flib/swatch.py -> <job>/materials/<id>/)

Categories covered (see docs/MATERIALS.md for the full table):
  wood / veneer        wood-walnut, wood-oak, wood-oak-quarter, wood-ash, wood-birch, wood-teak, wood-rubber, ph:*veneer*
  painted              paint-supermatte, paint-matte, paint-satin, paint-gloss, paint-highgloss, paint-sand
  ceramic/stone/marble stone-ceramic, stone-carrara(-honed), stone-calacatta, stone-nero, stone-emperador, stone-travertine,
                       stone-terrazzo, other-concrete
  metal                metal (plain), metal-hairline (brushed), metal-mirror, paint-powder (powder coat), metal-blast,
                       metal-hammered, metal-antique, metal-cast
  glass                glass-clear, glass-frosted
  leather              leather-matte/gloss/vintage/nappa/milled/nubuck/suede/semianiline/pu/croc, clione-leather, clione-biosil
  fabric               fabric-linen/cotton (weave), fabric-boucle, fabric-velvet, fabric-chenille, fabric-corduroy,
                       fabric-herringbone, fabric-tweed, fabric-teddy, fabric-microfiber, clione-woven, clione-flocking

Colour: the hex is the AVERAGE colour the part must have.  Textured materials are recoloured by swatch.tint_albedo
(mean = hex, relative contrast kept, works for light colours too) and the result is embedded, so Blender renders and
every glTF viewer show the same thing.  The material's extras carry {material, colorHex} like the studio app writes.
"""
import hashlib
import json
import os

from . import swatch
from .common import PKG

STUDIO_DIRS = [os.environ.get('FACTORY_STUDIO_MATERIALS', ''), os.path.normpath(os.path.join(PKG, '..', '..', 'materials'))]
PH_DIR = os.path.join(PKG, 'assets', 'polyhaven')
_studio = None


def studio_library():
    """{id: definition} of the studio app's library; empty dict when the repo's materials folder is not there."""
    global _studio
    if _studio is None:
        _studio = {}
        for d in STUDIO_DIRS:
            p = os.path.join(d, 'library.json') if d else ''
            if p and os.path.exists(p):
                lib = json.load(open(p, encoding='utf-8'))
                for m in lib['materials']:
                    m = dict(m)
                    m['_dir'] = d
                    _studio[m['id']] = m
                break
    return _studio


def resolve(mat_id, job_dir=None):
    """Material definition (studio format + '_dir' where its maps live)."""
    if mat_id.startswith('swatch:'):
        d = os.path.join(job_dir or '.', 'materials', mat_id[7:])
        m = json.load(open(os.path.join(d, 'def.json'), encoding='utf-8'))
        m['_dir'] = d
        return m
    if mat_id.startswith('ph:'):
        slug = mat_id[3:]
        d = os.path.join(PH_DIR, slug)
        p = os.path.join(d, 'def.json')
        if not os.path.exists(p):
            raise FileNotFoundError(f'{mat_id}: run  python fetch_assets.py {slug}  first')
        m = json.load(open(p, encoding='utf-8'))
        m['_dir'] = d
        return m
    lib = studio_library()
    if mat_id not in lib:
        raise KeyError(f'unknown material id "{mat_id}" (studio library has {len(lib)} ids; see docs/MATERIALS.md)')
    return lib[mat_id]


class Mat:
    """A built Blender material + what parts need to know to UV-map for it."""

    def __init__(self, bmat, tile_u, tile_v, textured, grain=None, mat_id='', hex_color=None):
        self.bmat, self.tile_u, self.tile_v, self.textured, self.grain = bmat, tile_u, tile_v, textured, grain
        self.id, self.hex = mat_id, hex_color


class Library:
    def __init__(self, job_dir=None, cache_dir=None, max_tex=1024):
        self.job_dir = job_dir
        self.cache = cache_dir or os.path.join(job_dir or PKG, 'build', '_tex')
        self.max_tex = max_tex
        self.made = {}
        self.report = []        # one row per material for the QC report

    def get(self, mspec, role='part'):
        import bpy
        if mspec is None:
            mspec = {'material': 'paint-matte', 'hex': '#808080', 'hex_from': f'no material given for role "{role}"'}
        if isinstance(mspec, str):
            mspec = {'material': mspec}
        key = json.dumps(mspec, sort_keys=True, ensure_ascii=False)
        if key in self.made:
            return self.made[key]
        d = resolve(mspec['material'], self.job_dir)
        hexc = mspec.get('hex')
        photo = d.get('colorMode') == 'photo'
        if hexc is None and not photo:
            hexc = d.get('swatchHex') or '#B0B0B0'
        scale = float(mspec.get('scale', 1.0))
        tile_u = (d.get('tileCm') or 25) / 100.0 * scale
        tile_v = (d.get('tileHeightCm') or d.get('tileCm') or 25) / 100.0 * scale
        maps = d.get('maps') or {}
        name = f"{role}_{mspec['material'].replace(':', '-')}" + (f"_{hexc.lstrip('#')}" if hexc and not photo else '')
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        nt = m.node_tree
        b = nt.nodes['Principled BSDF']
        tag = hashlib.md5(key.encode()).hexdigest()[:10]

        def tex(path, colorspace):
            t = nt.nodes.new('ShaderNodeTexImage')
            t.image = bpy.data.images.load(path, check_existing=True)
            t.image.colorspace_settings.name = colorspace
            return t

        rough = d.get('roughnessMean') if maps.get('orm') else d.get('roughness', 0.5)
        if maps.get('baseColor'):
            src = os.path.join(d['_dir'], maps['baseColor'])
            if hexc and not photo:
                src = swatch.tint_albedo(src, os.path.join(self.cache, f'{tag}_albedo.jpg'), hexc,
                                         float(mspec.get('contrast', 1.0)), self.max_tex)
            t = tex(src, 'sRGB')
            nt.links.new(t.outputs['Color'], b.inputs['Base Color'])
        else:
            lin = [float(v) for v in swatch.hex_to_lin(hexc)]
            b.inputs['Base Color'].default_value = (*lin, 1.0)
        b.inputs['Metallic'].default_value = float(d.get('metallic', 0))
        b.inputs['Roughness'].default_value = float(mspec.get('roughness', d.get('roughness', 0.5)))
        if maps.get('normal'):
            t = tex(os.path.join(d['_dir'], maps['normal']), 'Non-Color')
            nm = nt.nodes.new('ShaderNodeNormalMap')
            nm.inputs['Strength'].default_value = float(mspec.get('normal', d.get('normalScale') or 1.0))
            nt.links.new(t.outputs['Color'], nm.inputs['Color'])
            nt.links.new(nm.outputs['Normal'], b.inputs['Normal'])
        if maps.get('orm'):                      # glTF layout: R occlusion, G roughness, B metallic
            src = os.path.join(d['_dir'], maps['orm'])
            if 'roughness' in mspec:
                src = swatch.scale_roughness(src, os.path.join(self.cache, f'{tag}_orm.png'), float(mspec['roughness']))
                rough = float(mspec['roughness'])
            t = tex(src, 'Non-Color')
            sp = nt.nodes.new('ShaderNodeSeparateColor')
            nt.links.new(t.outputs['Color'], sp.inputs['Color'])
            nt.links.new(sp.outputs['Green'], b.inputs['Roughness'])
            if float(d.get('metallic', 0)) > 0:
                nt.links.new(sp.outputs['Blue'], b.inputs['Metallic'])
        if d.get('sheen'):                       # fabrics: soft lighter rim (KHR_materials_sheen)
            k = float(d['sheen'].get('intensity', 0.5))
            lin = [float(v) for v in swatch.hex_to_lin(hexc)] if hexc else [0.5, 0.5, 0.5]
            b.inputs['Sheen Weight'].default_value = min(1.0, k)
            b.inputs['Sheen Roughness'].default_value = float(d['sheen'].get('roughness', 0.6))
            b.inputs['Sheen Tint'].default_value = (*[min(1.0, c * 0.7 + 0.25) for c in lin], 1.0)
        if d.get('clearcoat'):                   # lacquer (KHR_materials_clearcoat)
            b.inputs['Coat Weight'].default_value = float(d['clearcoat'].get('factor', 1.0))
            b.inputs['Coat Roughness'].default_value = float(d['clearcoat'].get('roughness', 0.1))
        if d.get('alpha') is not None:           # glass: blended, both sides
            b.inputs['Alpha'].default_value = float(d['alpha'])
            m.surface_render_method = 'BLENDED'
            m.use_backface_culling = False
        else:
            m.use_backface_culling = True
        m['material'] = mspec['material']
        if hexc and not photo:
            m['colorHex'] = hexc
        elif photo and d.get('swatchHex'):
            m['swatchHex'] = d['swatchHex']          # photo swatches: mean colour of the brand photo, for the record
        textured = bool(maps.get('baseColor') or maps.get('normal') or maps.get('orm'))
        out = Mat(m, tile_u, tile_v, textured, mspec.get('grain'), mspec['material'], hexc)
        self.made[key] = out
        self.report.append({'role': role, 'material': mspec['material'], 'name': d.get('name'), 'hex': hexc, 'bmat': m.name,
                            'label': mspec.get('label'),
                            'hex_from': mspec.get('hex_from', 'not recorded'), 'tile_cm': [round(tile_u * 100, 1), round(tile_v * 100, 1)],
                            'roughness': rough, 'source': d.get('source'), 'note': mspec.get('note', '')})
        return out


def add_swatch_material(image, crop, real_width_cm, job_dir, mat_id, mode='photo', **kw):
    """Image crop from the product page -> tileable material 'swatch:<mat_id>' in <job_dir>/materials/. See swatch.py."""
    return swatch.add_swatch_material(image, crop, real_width_cm, job_dir, mat_id, mode, **kw)
