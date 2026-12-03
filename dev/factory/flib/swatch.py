"""Texture maths without Blender: hex tint of neutral textures, and brand swatch photo -> tileable material.

Used by materials.py (inside Blender's python) and from the command line:

    python -m flib.swatch <image> <x0,y0,x1,y1 | full> <real width of the crop in cm> <job_dir> <id> [photo|neutral] [--grain-vertical] [--force]
    python -m flib.swatch hex <image> <x0,y0,x1,y1>          # median colour of a box, for colour options and chips

  --grain-vertical  the wood grain / stripes run top-to-bottom in the crop (it is turned to the library's direction)
  --force           make the material although the crop is too small (see below)
A swatch is only good for what its crop can show.  A crop under 512 px or under 30 cm of real width repeats visibly on
anything bigger than a chair leg and cannot carry a large figure (cathedral grain, marble veins): the command REFUSES
such a crop unless --force is given, and the definition then carries "small": true.  For large surfaces use a library
wood / stone with the swatch's mean colour as hex instead (the command prints that hex).

  photo   keep the swatch's own colours (marble, wood with coloured figure)
  neutral keep only the structure; the colour then comes from a hex in the spec (fabric, leather)
The result is <job_dir>/materials/<id>/{albedo.jpg, normal.png, def.json}; use it in a spec as  "material": "swatch:<id>".
"""
import json
import os
import sys

import numpy as np
from PIL import Image


def srgb_to_lin(c):
    c = np.asarray(c, dtype=np.float32)
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def lin_to_srgb(c):
    c = np.clip(np.asarray(c, dtype=np.float32), 0, 1)
    return np.where(c <= 0.0031308, c * 12.92, 1.055 * c ** (1 / 2.4) - 0.055)


def hex_to_srgb(h):
    h = h.lstrip('#')
    return np.array([int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4)], dtype=np.float32)


def hex_to_lin(h):
    return srgb_to_lin(hex_to_srgb(h))


def tint_albedo(src, dst, hex_color, contrast=1.0, max_size=1024):
    """Recolour a texture so that its AVERAGE colour is exactly `hex_color` while its light/dark pattern keeps
    the same relative contrast:  out = hex * (texture / mean(texture)) ** contrast   (linear light, per channel).
    Unlike a plain multiply (baseColorFactor <= 1) this also works for colours LIGHTER than the texture."""
    im = Image.open(src).convert('RGB')
    if max(im.size) > max_size:
        im = im.resize((max_size, max_size * im.height // im.width), Image.LANCZOS)
    lin = srgb_to_lin(np.asarray(im, dtype=np.float32) / 255.0)
    mean = lin.reshape(-1, 3).mean(0)
    ratio = (lin / np.maximum(mean, 1e-4)) ** contrast
    ratio /= ratio.reshape(-1, 3).mean(0)
    out = lin_to_srgb(hex_to_lin(hex_color) * ratio)
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    Image.fromarray((out * 255 + 0.5).astype(np.uint8)).save(dst, quality=93)
    return dst


def scale_roughness(src, dst, target_mean):
    """ORM texture with the roughness (G) channel rescaled so that its mean is `target_mean`."""
    a = np.asarray(Image.open(src).convert('RGB'), dtype=np.float32) / 255.0
    g = a[..., 1]
    a[..., 1] = np.clip(g * (target_mean / max(float(g.mean()), 1e-3)), 0.02, 1.0)
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    Image.fromarray((a * 255 + 0.5).astype(np.uint8)).save(dst)
    return dst


def _blur(a, radius):
    """Gaussian blur of a float image with wrap-around (FFT), so tileable images stay tileable."""
    h, w = a.shape[:2]
    fy = np.fft.fftfreq(h)[:, None]
    fx = np.fft.fftfreq(w)[None, :]
    g = np.exp(-2 * np.pi ** 2 * (radius ** 2) * (fx ** 2 + fy ** 2))
    if a.ndim == 2:
        return np.real(np.fft.ifft2(np.fft.fft2(a) * g)).astype(np.float32)
    return np.stack([np.real(np.fft.ifft2(np.fft.fft2(a[..., i]) * g)) for i in range(a.shape[2])], -1).astype(np.float32)


def make_tileable(a, margin=0.18):
    """Blend opposite borders into each other (cosine cross-fade over `margin` of the size), then crop them off."""
    h, w = a.shape[:2]
    mx, my = int(w * margin), int(h * margin)
    out = a.copy()
    if mx > 1:
        t = (0.5 - 0.5 * np.cos(np.linspace(0, np.pi, mx)))[None, :, None]
        left, right = out[:, :mx].copy(), out[:, w - mx:].copy()
        out[:, :mx] = right * (1 - t) + left * t
        out = out[:, :w - mx]
    if my > 1:
        t = (0.5 - 0.5 * np.cos(np.linspace(0, np.pi, my)))[:, None, None]
        top, bot = out[:my].copy(), out[h - my:].copy()
        out[:my] = bot * (1 - t) + top * t
        out = out[:h - my]
    return out


def normal_from_height(hgt, strength=2.0):
    dx = np.roll(hgt, -1, 1) - np.roll(hgt, 1, 1)
    dy = np.roll(hgt, -1, 0) - np.roll(hgt, 1, 0)
    n = np.stack([-dx * strength, dy * strength, np.ones_like(hgt)], -1)
    n /= np.linalg.norm(n, axis=-1, keepdims=True)
    return ((n * 0.5 + 0.5) * 255 + 0.5).astype(np.uint8)


MIN_PX, MIN_CM = 512, 30.0


def add_swatch_material(image, crop, real_width_cm, job_dir, mat_id, mode='photo', roughness=0.55, size=1024, bump=1.5,
                        category='swatch', note='', grain_vertical=False, force=False):
    """Brand swatch photo (or a crop of a product photo) -> seamless material.

    crop = (x0, y0, x1, y1) in pixels or None for the whole image; real_width_cm = how wide that crop is in reality.
    grain_vertical=True when the wood grain / stripes run top-to-bottom in the photo (it is turned to the library's u axis).
    Steps: crop -> remove the photo's uneven lighting (divide by a wide blur) -> cross-fade the borders so it tiles
    -> normal map from the fine brightness structure.  mode 'neutral' also divides out the mean colour, so a hex in
    the spec can give the colour (the swatch's mean is stored as swatchHex).  Returns the material definition."""
    im = Image.open(image).convert('RGB')
    if crop:
        im = im.crop(tuple(crop))
    small = min(im.size) < MIN_PX or real_width_cm < MIN_CM
    if small and not force:
        a = np.asarray(im, dtype=np.float32).reshape(-1, 3)
        mean = lin_to_srgb(srgb_to_lin(a / 255.0).mean(0)) * 255
        raise ValueError(f'swatch crop is {im.width} x {im.height} px = {real_width_cm:g} cm wide: too small for a tileable material '
                         f'(needs >= {MIN_PX} px and >= {MIN_CM} cm). Use a library material with hex '
                         f'#%02X%02X%02X (mean of this crop) for large parts, or pass --force / force=True for small parts only.' % tuple(int(v + 0.5) for v in mean))
    if grain_vertical:                 # library convention: grain / weave runs along the image's u (x) axis
        im = im.transpose(Image.ROTATE_90)
        real_width_cm = real_width_cm * im.width / im.height
    k = size / max(im.size)
    if k < 1:
        im = im.resize((max(8, round(im.width * k)), max(8, round(im.height * k))), Image.LANCZOS)
    lin = srgb_to_lin(np.asarray(im, dtype=np.float32) / 255.0)
    mean = lin.reshape(-1, 3).mean(0)
    lum = lin @ np.array([0.2126, 0.7152, 0.0722], dtype=np.float32)
    shade = _blur(lum, max(lin.shape[:2]) / 6.0)                     # uneven light / vignetting of the photo
    flat = lin / np.maximum(shade / shade.mean(), 0.2)[..., None]
    margin = 0.18
    til = make_tileable(flat, margin)
    width_cm = real_width_cm * (1 - margin)
    height_cm = width_cm * til.shape[0] / til.shape[1]
    lum2 = til @ np.array([0.2126, 0.7152, 0.0722], dtype=np.float32)
    fine = lum2 - _blur(lum2, 6.0)
    normal = normal_from_height(fine / max(float(np.abs(fine).max()), 1e-4), bump)
    if mode == 'neutral':
        til = til / np.maximum(til.reshape(-1, 3).mean(0), 1e-4) * 0.6
    out_dir = os.path.join(job_dir, 'materials', mat_id)
    os.makedirs(out_dir, exist_ok=True)
    Image.fromarray((lin_to_srgb(til) * 255 + 0.5).astype(np.uint8)).save(os.path.join(out_dir, 'albedo.jpg'), quality=93)
    Image.fromarray(normal).save(os.path.join(out_dir, 'normal.png'))
    sw = (lin_to_srgb(mean) * 255 + 0.5).astype(int)
    d = {'id': f'swatch:{mat_id}', 'name': mat_id, 'category': category, 'colorMode': 'photo' if mode == 'photo' else 'tint',
         'tileCm': round(width_cm, 2), 'tileHeightCm': round(height_cm, 2), 'roughness': roughness, 'metallic': 0,
         'normalScale': 0.6, 'maps': {'baseColor': 'albedo.jpg', 'normal': 'normal.png'},
         'swatchHex': '#%02X%02X%02X' % tuple(sw), 'source': f'swatch photo {os.path.basename(image)} crop {crop}', 'note': note,
         'small': bool(small), 'grainVertical': bool(grain_vertical)}
    if small:
        print(f'WARNING swatch {mat_id}: small crop ({im.width} x {im.height} px, {real_width_cm:g} cm): use it on small parts only', file=sys.stderr)
    json.dump(d, open(os.path.join(out_dir, 'def.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    return d


def sample_hex(image, box):
    """Median colour of a pixel box (x0, y0, x1, y1) as hex: how colour options are read from page swatches."""
    a = np.asarray(Image.open(image).convert('RGB').crop(tuple(box)), dtype=np.float32).reshape(-1, 3)
    m = np.median(a, 0)
    return '#%02X%02X%02X' % tuple(int(v + 0.5) for v in m)


if __name__ == '__main__':
    argv = [a for a in sys.argv[1:] if not a.startswith('--')]
    flags = {a for a in sys.argv[1:] if a.startswith('--')}
    if len(argv) >= 3 and argv[0] == 'hex':          # python -m flib.swatch hex image x0,y0,x1,y1
        print(sample_hex(argv[1], [int(v) for v in argv[2].split(',')]))
    elif len(argv) >= 5:
        crop = None if argv[1] == 'full' else [int(v) for v in argv[1].split(',')]
        try:
            d = add_swatch_material(argv[0], crop, float(argv[2]), argv[3], argv[4], *(argv[5:6] or ['photo']),
                                    grain_vertical='--grain-vertical' in flags, force='--force' in flags)
        except ValueError as e:
            print('REFUSED:', e, file=sys.stderr)
            sys.exit(2)
        print(json.dumps(d, ensure_ascii=False))
    else:
        print(__doc__)
