"""Intake step 1: download a product page into a job folder so the reference can be analysed offline.

    python fetch_page.py <product page URL> <job_dir> [--max-images 80]
    python fetch_page.py <product page URL> --jobs jobs/        # job folder named by the one rule: jobs/<site>_<product no>
    python fetch_page.py --local <folder with saved images> <job_dir>
                         # no URL: reference images / screenshots / a spec drawing the owner sent (jpg, png, webp, gif;
                         # an optional page.txt or *.txt with the page's text). Same tiles, frames, sheets and INTAKE.md.

Works on cafe24-style shop pages (sr100.co.kr and similar): one HTML page with the product photos,
option <select>s and a long detail area made of tall image strips and gifs.  Plain python 3.9+ with pillow.

Writes into <job_dir>/page/ :
    page.html, page_text.txt     raw page and its visible text (sizes and materials are often only here)
    page.json                    title, options (names + values), price, every image with its role and size
    images/main_NN.*             product photos (1000 px squares on cafe24)
    images/detail_NN.*           images of the detail area, in page order
    tiles/detail_NN_tMM.jpg      long strips cut into readable tiles (overlapping, <= 1500 px high)
    frames/detail_NN_fM.jpg      gif -> a few evenly spaced frames (motions are usually shown as gifs)
    sheets/sheet_NN.jpg          contact sheets: every main photo / tile / frame as a labelled thumbnail,
                                 look at these first, then open only the tiles that matter
    INTAKE.md                    index + the place to start the analysis checklist
Nothing is interpreted here: reading sizes, materials and details is the analysis step (docs/ANALYSIS_CHECKLIST.md).
"""
import argparse
import html as htmllib
import io
import json
import os
import re
import sys
import urllib.parse
import urllib.request

from PIL import Image, ImageDraw, ImageFont, ImageSequence

UA = 'Mozilla/5.0 (X11; Linux x86_64) furniture-model-factory'
SKIP = ('img.echosting.cafe24.com', '/btn_', '/ico_', 'icon_', '/txt_', 'review_banner', 'header_', '/category/',
        'logo', 'sns', 'banner')


def get(url, timeout=40):
    req = urllib.request.Request(url, headers={'User-Agent': UA, 'Referer': url})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def visible_text(h):
    h = re.sub(r'(?is)<(script|style|noscript)\b.*?</\1>', ' ', h)
    h = re.sub(r'(?i)<br\s*/?>|</(p|div|li|tr|h\d|option|th|td)>', '\n', h)
    t = htmllib.unescape(re.sub(r'<[^>]+>', ' ', h))
    lines = [re.sub(r'[ \t\xa0]+', ' ', ln).strip() for ln in t.split('\n')]
    out = []
    for ln in lines:
        if ln and (not out or out[-1] != ln):
            out.append(ln)
    return '\n'.join(out)


def parse_options(h):
    """cafe24 keeps option values in <select option_title=...> and in the option_stock_data JSON."""
    opts = []
    for m in re.finditer(r'(?is)<select[^>]*option_title="([^"]*)"[^>]*>(.*?)</select>', h):
        vals = [htmllib.unescape(re.sub(r'<[^>]+>', '', v)).strip()
                for v in re.findall(r'(?is)<option[^>]*value="(?!\*)[^"]+"[^>]*>(.*?)</option>', m.group(2))]
        vals = [v for v in vals if v and not set(v) <= set('-')]
        if vals:
            opts.append({'name': htmllib.unescape(m.group(1)), 'values': vals})
    stock = []
    m = re.search(r"option_stock_data\s*=\s*'(.*?)';", h, re.S)
    if m:
        try:
            raw = m.group(1).encode('utf-8').decode('unicode_escape').encode('latin-1', 'ignore').decode('utf-8', 'ignore')
            data = json.loads(json.loads('"' + m.group(1) + '"')) if False else json.loads(
                m.group(1).replace('\\"', '"').replace('\\\\', '\\'))
            for v in data.values():
                stock.append({'value': v.get('option_value'), 'price': v.get('option_price')})
        except Exception:
            del raw
    return opts, stock


def find_images(h, base):
    """(role, url) in page order, de-duplicated. role: main | detail."""
    out, seen = [], set()

    def add(role, u):
        u = urllib.parse.urljoin(base, htmllib.unescape(u.strip()))
        if u in seen or any(s in u for s in SKIP):
            return
        seen.add(u)
        out.append((role, u))

    for u in re.findall(r'["\'(]((?:https?:)?//[^"\'() ]+/web/product/(?:extra/)?big/[^"\'() ]+\.(?:jpe?g|png|webp|gif))', h, re.I):
        add('main', u)
    # detail area: everything after the product detail anchor if present
    i = max(h.find('prdDetail'), 0)
    body = h[i:]
    for u in re.findall(r'(?:ec-data-src|data-src|src)\s*=\s*["\']([^"\']+\.(?:jpe?g|png|webp|gif))(?:\?[^"\']*)?["\']', body, re.I):
        if '/web/product/' in u and ('/big/' in u or '/medium/' in u or '/small/' in u or '/tiny/' in u):
            continue
        add('detail', u)
    return out


def font(size):
    for p in (os.environ.get('FACTORY_FONT', ''), os.path.join(os.path.dirname(os.path.abspath(__file__)), 'assets', 'NotoSansKR.ttf'),
              '/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc', '/usr/share/fonts/truetype/nanum/NanumGothic.ttf',
              '/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc', '/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf'):
        if p and os.path.exists(p):
            try:
                return ImageFont.truetype(p, size)
            except Exception:
                pass
    return ImageFont.load_default()


def contact_sheets(items, out_dir, cols=5, cell=300):
    """items = [(label, path)] -> sheets of labelled thumbnails."""
    os.makedirs(out_dir, exist_ok=True)
    f = font(15)
    per = cols * 4
    paths = []
    for s in range(0, len(items), per):
        chunk = items[s:s + per]
        rows = (len(chunk) + cols - 1) // cols
        sheet = Image.new('RGB', (cols * cell, rows * (cell + 22)), (245, 245, 245))
        d = ImageDraw.Draw(sheet)
        for k, (label, p) in enumerate(chunk):
            try:
                im = Image.open(p).convert('RGB')
            except Exception:
                continue
            im.thumbnail((cell - 8, cell - 8))
            x, y = (k % cols) * cell, (k // cols) * (cell + 22)
            sheet.paste(im, (x + (cell - im.width) // 2, y + 22 + (cell - 8 - im.height) // 2))
            d.text((x + 4, y + 2), label, fill=(20, 20, 20), font=f)
        p = os.path.join(out_dir, f'sheet_{s // per + 1:02d}.jpg')
        sheet.save(p, quality=85)
        paths.append(p)
    return paths


def job_slug(url):
    """The ONE job-folder naming rule (also used by batch.py): <site>_<product number>, e.g. sr100_2905."""
    m = re.search(r'product_no=(\d+)|/(\d+)/category', url)
    host = re.sub(r'^www\.', '', re.sub(r'https?://([^/]+).*', r'\1', url)).split('.')[0]
    return f"{host}_{(m.group(1) or m.group(2)) if m else re.sub(r'[^0-9a-zA-Z]+', '_', url)[-24:]}"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('url', help='product page URL, or with --local a folder of saved reference images')
    ap.add_argument('job_dir', nargs='?')
    ap.add_argument('--jobs', help='parent folder: the job folder is named <site>_<product no> inside it')
    ap.add_argument('--local', action='store_true', help='the first argument is a folder of images, not a URL')
    ap.add_argument('--max-images', type=int, default=80)
    ap.add_argument('--tile-ratio', type=float, default=1.3, help='tile height = ratio x strip width')
    a = ap.parse_args()
    if not a.job_dir:
        if not a.jobs or a.local:
            ap.error('give a job_dir (or --jobs <parent folder> with a URL)')
        a.job_dir = os.path.join(a.jobs, job_slug(a.url))

    page = os.path.join(a.job_dir, 'page')
    for sub in ('images', 'tiles', 'frames', 'sheets'):
        os.makedirs(os.path.join(page, sub), exist_ok=True)
    if a.local:
        src = a.url
        files = sorted(f for f in os.listdir(src) if f.lower().endswith(('.jpg', '.jpeg', '.png', '.webp', '.gif')))
        text = '\n'.join(open(os.path.join(src, f), encoding='utf-8', errors='replace').read() for f in sorted(os.listdir(src)) if f.lower().endswith('.txt'))
        h = ''
        a.url = 'local:' + os.path.abspath(src)
        found = [('ref', os.path.join(src, f)) for f in files]
    else:
        raw = get(a.url)
        h = raw.decode('utf-8', 'replace')
        open(os.path.join(page, 'page.html'), 'w', encoding='utf-8').write(h)
        text = visible_text(h)
        found = find_images(h, a.url)
    open(os.path.join(page, 'page_text.txt'), 'w', encoding='utf-8').write(text)

    def meta(prop):
        m = re.findall(r'<meta[^>]+property="%s"[^>]+content="([^"]*)"' % re.escape(prop), h)
        return htmllib.unescape(m[-1]) if m else None

    title = meta('og:title') or (re.findall(r'<title>(.*?)</title>', h, re.S) or [''])[0].strip() or os.path.basename(a.job_dir.rstrip('/'))
    options, stock = parse_options(h)
    info = {'url': a.url, 'title': title, 'description': meta('og:description'),
            'price': meta('product:price:amount') or meta('product:sale_price:amount'),
            'options': options, 'option_stock': stock, 'images': []}

    sheet_items, n = [], {'main': 0, 'detail': 0, 'ref': 0}
    for role, u in found[:a.max_images]:
        try:
            data = open(u, 'rb').read() if a.local else get(u)
            im = Image.open(io.BytesIO(data))
        except Exception as e:  # blocked host, 404, not an image
            info['images'].append({'role': role, 'url': u, 'error': str(e)[:120]})
            continue
        if min(im.size) < 200:            # icons, badges
            continue
        n[role] += 1
        ext = (im.format or 'JPEG').lower().replace('jpeg', 'jpg')
        name = f'{role}_{n[role]:02d}'
        path = os.path.join(page, 'images', f'{name}.{ext}')
        open(path, 'wb').write(data)
        rec = {'role': role, 'url': u, 'file': os.path.relpath(path, a.job_dir), 'w': im.width, 'h': im.height, 'tiles': [], 'frames': []}
        if ext == 'gif' and getattr(im, 'n_frames', 1) > 1:
            total = im.n_frames
            picks = sorted({round(i * (total - 1) / 5) for i in range(6)})
            for j, fr in enumerate(ImageSequence.Iterator(im)):
                if j in picks:
                    fp = os.path.join(page, 'frames', f'{name}_f{picks.index(j) + 1}.jpg')
                    fr.convert('RGB').save(fp, quality=88)
                    rec['frames'].append(os.path.relpath(fp, a.job_dir))
                    sheet_items.append((f'{name} f{picks.index(j) + 1}/{len(picks)} (gif)', fp))
            rec['gif_frames'] = total
        elif im.height > 1.8 * im.width:   # long strip -> overlapping tiles
            th = int(im.width * a.tile_ratio)
            step = th - int(th * 0.08)
            rgb = im.convert('RGB')
            k, y = 0, 0
            while y < im.height:
                k += 1
                tile = rgb.crop((0, y, im.width, min(y + th, im.height)))
                if tile.height > 80:
                    tp = os.path.join(page, 'tiles', f'{name}_t{k:02d}.jpg')
                    tile.save(tp, quality=90)
                    rec['tiles'].append({'file': os.path.relpath(tp, a.job_dir), 'y0': y, 'y1': min(y + th, im.height)})
                    sheet_items.append((f'{name} t{k:02d}', tp))
                if y + th >= im.height:
                    break
                y += step
        else:
            sheet_items.append((name, path))
        info['images'].append(rec)

    sheets = contact_sheets(sheet_items, os.path.join(page, 'sheets'))
    info['sheets'] = [os.path.relpath(p, a.job_dir) for p in sheets]
    json.dump(info, open(os.path.join(page, 'page.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)

    size_lines = [ln for ln in text.split('\n') if re.search(r'\d{3,4}\s*(?:mm|㎜|[xX×*]\s*\d{3,4})|[WDH]\s*\d{3,4}|사이즈|규격|소재|재질|색상|컬러', ln)][:60]
    md = [f'# Intake: {title}', '', f'- URL: {a.url}', f'- main photos: {n["main"]}, detail images: {n["detail"]}, local reference images: {n["ref"]}, contact sheets: {len(sheets)}',
          '', '## Options found on the page']
    md += [f'- {o["name"]}: ' + ' / '.join(o['values']) for o in options] or ['- (none found: read them from the detail images)']
    md += ['', '## Text lines that mention sizes / materials / colours (check against the spec drawing)'] + [f'- {ln[:160]}' for ln in size_lines]
    md += ['', '## Next', '1. Look at page/sheets/sheet_*.jpg (thumbnails of everything).',
           '2. Open only the tiles that show: the spec drawing, straight front / side photos, colour swatches, close-ups, gifs of moving parts.',
           '3. Fill spec.json by following docs/ANALYSIS_CHECKLIST.md (every number gets a provenance).', '']
    open(os.path.join(a.job_dir, 'INTAKE.md'), 'w', encoding='utf-8').write('\n'.join(md))
    print(f'OK {title!r} -> {a.job_dir}: main {n["main"]}, detail {n["detail"]}, local {n["ref"]}, tiles {sum(len(i.get("tiles", [])) for i in info["images"])}, '
          f'gif frames {sum(len(i.get("frames", [])) for i in info["images"])}, sheets {len(sheets)}, options {len(options)}')


if __name__ == '__main__':
    sys.exit(main())
