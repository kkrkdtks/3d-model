"""Download the CC0 assets the factory uses from Poly Haven into assets/hdri and assets/polyhaven (caches; not committed).
The Korean label font assets/NotoSansKR.ttf IS committed with the package (SIL Open Font License, see
assets/NotoSansKR-LICENSE.txt); this script only tries to download it when the file is missing.

    python fetch_assets.py                 # the studio HDRI for preview renders + the default texture sets below
    python fetch_assets.py <slug> [...]    # extra Poly Haven texture sets, usable in a spec as "material": "ph:<slug>"

Each texture set becomes assets/polyhaven/<slug>/{albedo.jpg, normal.jpg, orm.jpg, def.json} in the same definition
format as the 가구스킨스튜디오 library (tileCm from Poly Haven's stated real-world size), so materials.py treats both alike.
Poly Haven assets are CC0 (https://polyhaven.com/license): free to embed in delivered models.
"""
import json
import os
import sys
import urllib.request

PKG = os.path.dirname(os.path.abspath(__file__))
API = 'https://api.polyhaven.com'
UA = {'User-Agent': 'furniture-model-factory'}
DEFAULT_TEXTURES = ['american_walnut_veneer', 'oak_veneer_01', 'fabric_pattern_07', 'leather_white']
HDRI = ('studio_small_09', '1k')


def get(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60) as r:
        return r.read()


def fetch_hdri():
    slug, res = HDRI
    dst = os.path.join(PKG, 'assets', 'hdri', f'{slug}_{res}.hdr')
    if os.path.exists(dst):
        return dst
    files = json.loads(get(f'{API}/files/{slug}'))
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    open(dst, 'wb').write(get(files['hdri'][res]['hdr']['url']))
    return dst


def fetch_texture(slug, res='1k'):
    d = os.path.join(PKG, 'assets', 'polyhaven', slug)
    if os.path.exists(os.path.join(d, 'def.json')):
        return d
    info = json.loads(get(f'{API}/info/{slug}'))
    files = json.loads(get(f'{API}/files/{slug}'))
    os.makedirs(d, exist_ok=True)
    maps = {}
    for key, name in (('Diffuse', 'albedo'), ('nor_gl', 'normal'), ('arm', 'orm')):
        if key in files and res in files[key] and 'jpg' in files[key][res]:
            open(os.path.join(d, name + '.jpg'), 'wb').write(get(files[key][res]['jpg']['url']))
            maps[{'albedo': 'baseColor'}.get(name, name)] = name + '.jpg'
    dims = info.get('dimensions') or [1000, 1000]          # millimetres
    cats = info.get('categories', [])
    definition = {'id': f'ph:{slug}', 'name': info.get('name', slug), 'category': ','.join(cats), 'colorMode': 'tint',
                  'tileCm': dims[0] / 10.0, 'tileHeightCm': dims[1] / 10.0 if len(dims) > 1 else dims[0] / 10.0,
                  'roughness': 1, 'metallic': 0, 'normalScale': 0.6, 'maps': maps, 'roughnessMean': None,
                  'source': f'Poly Haven CC0 https://polyhaven.com/a/{slug} ({res})',
                  'note': 'give a hex to recolour (mean = hex, pattern kept); without a hex the mean colour of the photo scan is kept'}
    # mean colour of the scan = default hex
    try:
        from PIL import Image
        import numpy as np
        a = np.asarray(Image.open(os.path.join(d, 'albedo.jpg')).convert('RGB'), dtype=np.float32).reshape(-1, 3).mean(0)
        definition['swatchHex'] = '#%02X%02X%02X' % tuple(int(v + 0.5) for v in a)
    except Exception:
        pass
    json.dump(definition, open(os.path.join(d, 'def.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    return d


FONT_URL = 'https://raw.githubusercontent.com/google/fonts/main/ofl/notosanskr/NotoSansKR%5Bwght%5D.ttf'      # SIL OFL


def fetch_font():
    """Korean font for the labels on comparison sheets (skipped when a system CJK font or $FACTORY_FONT is used)."""
    os.makedirs(os.path.join(PKG, 'assets'), exist_ok=True)
    dst = os.path.join(PKG, 'assets', 'NotoSansKR.ttf')
    if os.path.exists(dst):
        return dst
    try:
        with open(dst, 'wb') as f:
            f.write(get(FONT_URL))
        print('font', dst)
    except Exception as e:
        if os.path.exists(dst):
            os.remove(dst)
        print('WARNING font NOT downloaded (%s). Comparison sheets need a Korean font: copy any Korean .ttf to assets/NotoSansKR.ttf '
              'or set FACTORY_FONT=/path/to/font.ttf (make.py FAILS the run when no Korean font is found)' % e)
    return dst


if __name__ == '__main__':
    fetch_font()
    print('HDRI', fetch_hdri())
    for s in (sys.argv[1:] or DEFAULT_TEXTURES):
        try:
            print('TEXTURE', fetch_texture(s))
        except Exception as e:
            print('FAILED', s, e)
