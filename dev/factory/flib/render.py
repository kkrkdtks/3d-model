"""Neutral studio renders of the scene that was just built (Cycles CPU, small and quick) and the
'reference photo next to the model at a SIMILAR angle' sheet used by the self-review loop.

Colour: the view transform is Standard (no AgX / filmic curve) and the light level is calibrated so that a flat
#808080 card facing the camera renders as about #808080 (tests/smoke.py checks this: grey_card_check()).  A render is
still a lit picture (tops are brighter than sides, shadows are darker), so colours are judged on the CHIP ROW of the
comparison sheet (hex sampled from the photo next to the hex that went into the model), not on the render itself.
Angles: yaw / elev / lens of each reference are set by eye; the sheet says so."""
import math
import os

import bpy
from mathutils import Vector
from PIL import Image, ImageDraw, ImageFont

from .common import PKG, bbox

HDRI = os.path.join(PKG, 'assets', 'hdri', 'studio_small_09_1k.hdr')
FONT = os.path.join(PKG, 'assets', 'NotoSansKR.ttf')


FONT_FALLBACKS = ('/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc', '/usr/share/fonts/truetype/nanum/NanumGothic.ttf',
                  '/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc', '/usr/share/fonts/truetype/wqy/wqy-microhei.ttc',
                  '/usr/share/fonts/truetype/unfonts-core/UnDotum.ttf')
FONT_WARNING = []        # filled once when no Korean font was found; make.py copies it into QC.json and fails the run

# Light level calibrated with grey_card_check(): Standard view transform, #808080 card facing the camera -> ~#808080.
WORLD_STRENGTH = 0.574
KEY_ENERGY = 24.1        # W per m2 of scene diagonal squared (area light, size 2 x diagonal)


def font_path():
    for p in (os.environ.get('FACTORY_FONT', ''), FONT) + FONT_FALLBACKS:
        if p and os.path.exists(p):
            try:
                ImageFont.truetype(p, 20)
                return p
            except Exception:
                pass
    return None


def font(size):
    """Korean label font: $FACTORY_FONT, then assets/NotoSansKR.ttf (committed with the package, SIL OFL), then a system
    CJK font.  Without any of them Korean labels would come out as empty boxes: that is reported loudly, never silently."""
    p = font_path()
    if p:
        return ImageFont.truetype(p, size)
    if not FONT_WARNING:
        FONT_WARNING.append('NO KOREAN FONT: labels on comparison sheets are unreadable. Put a Korean .ttf at assets/NotoSansKR.ttf '
                            'or set FACTORY_FONT=/path/to/font.ttf, then rebuild.')
        print('WARNING', FONT_WARNING[0], flush=True)
    return ImageFont.load_default()


class Studio:
    """Floor shadow catcher + studio HDRI + one soft key light around whatever is in the scene."""

    def __init__(self, spp=32):
        scn = bpy.context.scene
        self.mn, self.mx = bbox()
        self.size = self.mx - self.mn
        bpy.ops.mesh.primitive_plane_add(size=40, location=(0, 0, self.mn.z - 0.0002))
        fl = bpy.context.active_object
        fl.name = '_floor'
        fl.is_shadow_catcher = True
        w = bpy.data.worlds.new('studio')
        scn.world = w
        w.use_nodes = True
        bg = w.node_tree.nodes['Background']
        if os.path.exists(HDRI):
            env = w.node_tree.nodes.new('ShaderNodeTexEnvironment')
            env.image = bpy.data.images.load(HDRI, check_existing=True)
            w.node_tree.links.new(env.outputs['Color'], bg.inputs['Color'])
            sat = w.node_tree.nodes.new('ShaderNodeHueSaturation')      # neutral light: the HDRI's own tint must not colour the model
            sat.inputs['Saturation'].default_value = 0.0
            w.node_tree.links.new(env.outputs['Color'], sat.inputs['Color'])
            w.node_tree.links.new(sat.outputs['Color'], bg.inputs['Color'])
            bg.inputs['Strength'].default_value = WORLD_STRENGTH
        else:
            bg.inputs['Color'].default_value = (0.8, 0.8, 0.8, 1)
        d = max(self.size.length, 0.8)
        bpy.ops.object.light_add(type='AREA', location=(-0.8 * d, -1.0 * d, 1.5 * d + self.mx.z))
        k = bpy.context.active_object
        k.name = '_key'
        k.data.energy = KEY_ENERGY * d * d
        k.data.size = 2.0 * d
        k.rotation_euler = (Vector((0, 0, self.size.z * 0.5)) - k.location).to_track_quat('-Z', 'Y').to_euler()
        bpy.ops.object.camera_add()
        self.cam = bpy.context.active_object
        self.cam.name = '_cam'
        scn.camera = self.cam
        scn.render.engine = 'CYCLES'
        scn.cycles.device = 'CPU'
        scn.cycles.samples = spp
        scn.cycles.use_denoising = True
        scn.render.film_transparent = True
        scn.view_settings.view_transform = 'Standard'       # no tone curve: a colour in = the same colour out at calibrated light
        scn.view_settings.look = 'None'
        scn.view_settings.exposure = 0.0
        scn.view_settings.gamma = 1.0
        scn.display_settings.display_device = 'sRGB'

    def shot(self, path, yaw=35, elev=20, lens=70, res=(900, 675), target=None, fit=1.12, bg=(244, 242, 238)):
        """yaw 0 = straight front. Positive yaw = the camera moves to the VIEWER'S right, so you see the side of the
        furniture that is on the right in a front photo. elev = degrees above the horizon.
        The camera distance is solved so the whole model fits the frame, for landscape AND portrait pictures."""
        scn = bpy.context.scene
        c = (self.mn + self.mx) / 2
        tgt = Vector(target) if target else Vector((c.x, c.y, self.mn.z + self.size.z * 0.5))
        y, e = math.radians(yaw), math.radians(elev)
        direction = Vector((math.sin(y) * math.cos(e), -math.cos(y) * math.cos(e), math.sin(e)))
        cam = self.cam
        cam.data.lens = lens
        cam.data.sensor_fit = 'HORIZONTAL'      # sensor_width always spans the picture WIDTH (default AUTO crops portrait frames)
        scn.render.resolution_x, scn.render.resolution_y = res
        cam.rotation_euler = (-direction).to_track_quat('-Z', 'Y').to_euler()
        # distance so that all 8 bbox corners fit
        rot = cam.rotation_euler.to_matrix()
        right, up, fwd = rot @ Vector((1, 0, 0)), rot @ Vector((0, 1, 0)), rot @ Vector((0, 0, -1))
        sw = cam.data.sensor_width
        th = sw / 2 / lens                    # tan(half horizontal fov)
        tv = th * res[1] / res[0]
        need = 0.1
        for cx in (self.mn.x, self.mx.x):
            for cy in (self.mn.y, self.mx.y):
                for cz in (self.mn.z, self.mx.z):
                    p = Vector((cx, cy, cz)) - tgt
                    need = max(need, abs(p.dot(right)) / th * fit - p.dot(fwd), abs(p.dot(up)) / tv * fit - p.dot(fwd))
        cam.location = tgt + direction * need
        cam.data.clip_end = need * 4 + 50
        scn.render.filepath = path
        bpy.ops.render.render(write_still=True)
        if bg:
            im = Image.open(path).convert('RGBA')
            base = Image.new('RGBA', im.size, (*bg, 255))
            base.alpha_composite(im)
            path = os.path.splitext(path)[0] + '.jpg'
            base.convert('RGB').save(path, quality=90)
            os.remove(scn.render.filepath) if scn.render.filepath != path and os.path.exists(scn.render.filepath) else None
        return path


def grey_card_check(out_png, hex_color='#808080', yaw=32, elev=18, spp=24, res=96):
    """Calibration test: a flat matte card of `hex_color` facing the camera, in an otherwise empty scene, rendered with
    the same Studio as every preview.  Returns (rendered mean RGB 0..255 of the card centre, expected RGB)."""
    import numpy as np
    from . import common
    common.reset()
    bpy.ops.mesh.primitive_plane_add(size=0.6)
    card = bpy.context.active_object
    y, e = math.radians(yaw), math.radians(elev)
    direction = Vector((math.sin(y) * math.cos(e), -math.cos(y) * math.cos(e), math.sin(e)))
    card.rotation_euler = direction.to_track_quat('Z', 'Y').to_euler()
    card.location = (0, 0, 0.45)
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    m = bpy.data.materials.new('card')
    m.use_nodes = True
    b = m.node_tree.nodes['Principled BSDF']
    want = [int(hex_color.lstrip('#')[i:i + 2], 16) for i in (0, 2, 4)]
    lin = [((c / 255 + 0.055) / 1.055) ** 2.4 if c / 255 > 0.04045 else c / 255 / 12.92 for c in want]
    b.inputs['Base Color'].default_value = (*lin, 1)
    b.inputs['Roughness'].default_value = 1.0
    b.inputs['Specular IOR Level'].default_value = 0.0
    card.data.materials.append(m)
    st = Studio(spp)
    p = st.shot(out_png, yaw, elev, 70, (res, res), fit=0.9, bg=None)
    a = np.asarray(Image.open(p).convert('RGB'), dtype=np.float32)
    c = a[res // 3: 2 * res // 3, res // 3: 2 * res // 3].reshape(-1, 3).mean(0)
    return [round(float(v), 1) for v in c], want


def _hex_rgb(h):
    h = h.lstrip('#')
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def compare_sheet(rows, out_path, title, cell=640, notes=None):
    """rows = [(label, reference image, render path, chips)] -> one sheet, reference left, model right.
    chips = [(part label, hex sampled from the photo or None, hex used in the model, where the model hex came from)]:
    drawn as a chip row under the pair, because colour must be judged on flat chips, not on a lit render."""
    f, fb, fs = font(22), font(30), font(17)
    pad, head = 14, 64
    W = pad * 3 + cell * 2
    rows = [tuple(r) + (None,) * (4 - len(r)) for r in rows]
    chip_h = [(34 + 58 * ((len(r[3]) + 1) // 2) if r[3] else 0) for r in rows]
    Ht = head + sum(cell + 44 + ch for ch in chip_h) + (30 * len(notes) + 20 if notes else 0)
    sheet = Image.new('RGB', (W, Ht), (255, 255, 255))
    d = ImageDraw.Draw(sheet)
    d.text((pad, 14), title, fill=(20, 20, 20), font=fb)
    y = head
    for (label, ref, ren, chips), ch in zip(rows, chip_h):
        for k, (src, cap) in enumerate(((ref, '참고 사진 (상세페이지)'), (ren, '만든 3D 모델 · 비슷한 각도 (눈으로 맞춤)'))):
            im = (Image.open(src) if isinstance(src, str) else src).convert('RGB')
            im.thumbnail((cell, cell))
            x = pad + k * (cell + pad)
            sheet.paste(im, (x + (cell - im.width) // 2, y + 32 + (cell - im.height) // 2))
            d.text((x, y), f'{label} · {cap}', fill=(60, 60, 60), font=f)
        y += cell + 44
        if chips:
            d.text((pad, y), '색 비교 : 왼쪽 칩 = 이 사진에서 뽑은 색 (사진 속 조명 그대로), 오른쪽 칩 = 모델에 넣은 색', fill=(60, 60, 60), font=fs)
            for i, (part, photo_hex, model_hex, src) in enumerate(chips):
                cx = pad + (i % 2) * (cell + pad)
                cy = y + 30 + 58 * (i // 2)
                for j, hx in enumerate((photo_hex, model_hex)):
                    box = (cx + j * 66, cy, cx + j * 66 + 60, cy + 46)
                    if hx:
                        d.rectangle(box, fill=_hex_rgb(hx), outline=(150, 150, 150))
                    else:
                        d.rectangle(box, fill=(255, 255, 255), outline=(190, 190, 190))
                        d.line((box[0], box[1], box[2], box[3]), fill=(190, 190, 190))
                d.text((cx + 142, cy + 1), f'{part}: 사진 {photo_hex or "안 뽑음"} / 모델 {model_hex or "-"}', fill=(30, 30, 30), font=fs)
                line = f'모델 색 출처: {src}'
                while len(line) > 8 and d.textlength(line, font=fs) > cell - 150:   # stay inside this chip's column
                    line = line[:-2].rstrip() + '…'
                d.text((cx + 142, cy + 24), line, fill=(110, 110, 110), font=fs)
            y += ch
    for n in notes or []:
        d.text((pad, y), n, fill=(90, 60, 30), font=f)
        y += 30
    sheet.save(out_path, quality=90)
    return out_path
