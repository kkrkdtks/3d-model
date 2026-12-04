"""Build every size x option variant of one product from <job_dir>/spec.json.

    python make.py <job_dir> [--only <size_id>[,<option_id>]] [--no-render] [--no-viewer] [--spp 32] [--max-tex 1024] [--note-only] [--verbose]

  --only 950,walnut   build just those size / option ids (any mix, e.g. --only 1300,1500) (use it for the review rounds; run once without --only before delivery,
                      because QC.md / 납품메모.md list only what the last run built)
  --no-viewer         skip the model-viewer test; the result then says "viewer NOT checked" everywhere, never "통과"
  --verbose           show Blender / Cycles / exporter output (normally it goes to <job>/build/blender.log)

Run with a python that has bpy 4.5 (pip install bpy==4.5.*), pillow, numpy; node >= 18 with `npm install` done here.

For each variant:  template.build(spec) -> motions -> measure -> export raw GLB -> tools/finish.mjs (WebP + meshopt,
Khronos validator, measure the compressed file) -> preview render.  Per product: reference-vs-model comparison sheets,
model-viewer 3.5.0 load test, QC.json / QC.md and the Korean delivery note 납품메모.md.

Outputs (all under <job_dir>/out/):
    <brand>/<product>/<file name>.glb          delivery files: metres, floor-centre origin, +Y up, front +Z
    <brand>/<product>/미리보기/<file name>.jpg   studio preview per variant
    <brand>/<product>/비교_<n>.jpg              reference photo next to the model at a similar angle (set by eye) + colour chips
    <brand>/<product>/납품메모.md                 Korean note: files, size check, colours, assumptions, remaining differences
    QC.json, QC.md                               machine + human readable checks
Exit code 0 only when every variant passed size / outer-size / validator / budget / clip checks AND loaded in
model-viewer 3.5.0 (a viewer test that could not run is a FAILURE; with --no-viewer the exit code is 0 but every
report says the viewer was not checked).
"""
import argparse
import importlib
import json
import os
import subprocess
import sys
import time

PKG = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, PKG)

from flib import common, materials, motions as motions_lib, render, report  # noqa: E402

TOL_MM = 0.5            # allowed difference between the page size and the built model
TRI_BUDGET = {'table': 30000, 'chair': 40000, 'bed': 60000, 'cabinet': 40000, 'rug': 8000, 'hybrid': 300000, 'default': 60000}
SIZE_BUDGET_MB = {'hybrid': 12.0, 'default': 3.0}


def node(script, *args):
    r = subprocess.run(['node', os.path.join(PKG, 'tools', script), *args], capture_output=True, text=True, cwd=PKG, timeout=600)
    return r.returncode, r.stdout.strip(), r.stderr.strip()


def fmt_name(pattern, spec, size, option):
    d = spec.get('delivery', {})
    return pattern.format(brand=d.get('brand', spec['source'].get('brand', 'brand')), product=d.get('product', spec['source'].get('name', 'product')),
                          size=size.get('label', size['id']), option=option.get('label', option['id']),
                          size_id=size['id'], option_id=option['id']).replace('/', '-').replace(' ', '_')


def spec_motions(spec):
    """Motions given directly in the spec as tracks (mm / degrees) -> motions.py format (metres)."""
    out = []
    for m in spec.get('motions', []):
        if 'tracks' not in m:
            continue                      # template-specific kinds (e.g. extension_leaf) are resolved by the template
        tr = []
        for t in m['tracks']:
            k = 0.001 if t['type'] == 'slide' else 1.0
            t2 = {'part': t['part'], 'type': t['type'], 'axis': t['axis'], 'keys': [(f, v * k) for f, v in t['keys']]}
            if 'pivot' in t:
                t2['pivot'] = tuple(p * 0.001 for p in t['pivot'])
            tr.append(t2)
        out.append({'clip': m['clip'], 'reverse_clip': m.get('reverse_clip'), 'frames': m['frames'], 'tracks': tr})
    return out


def build_variant(spec, size, option, job_dir, pose, max_tex):
    """Build one variant in a fresh scene. pose: 'anim' (rest pose + clips) | 'open' (static, last key) | 'closed'."""
    import bpy
    common.reset(int(spec.get('fps', 30)))
    S = common.Spec(spec, size, option, job_dir)
    L = materials.Library(job_dir, max_tex=max_tex)
    tpl = importlib.import_module(f"templates.{spec['template']}")
    res = tpl.build(S, L)
    common.finalize_meshes()
    mots = list(res.get('motions', [])) + spec_motions(spec)
    present = {o.name for o in bpy.context.scene.objects}
    mots = [m for m in mots if all(t['part'] in present for t in m['tracks'])]
    motions_lib.apply_pivots(mots)
    for par, kids in res.get('groups', {}).items():
        for k in kids:
            if k in present and par in present:
                motions_lib.parent_keep(bpy.data.objects[k], bpy.data.objects[par])
    root = common.make_root(res.get('root', 'Furniture'))
    root['brand'] = spec['source'].get('brand', '')
    root['product'] = spec['source'].get('name', '')
    root['size'] = size['id']
    root['option'] = option['id']
    root['source_url'] = spec['source'].get('url', '')
    mn, mx = common.bbox()
    measured = {'W': (mx.x - mn.x) * 1000, 'D': (mx.y - mn.y) * 1000, 'H': mx.z * 1000, 'floor': mn.z * 1000,
                'centre_x': (mx.x + mn.x) * 500, 'centre_y': (mx.y + mn.y) * 500}
    measured.update({k: v * 1000 for k, v in res.get('measures', {}).items()})
    if mots and pose == 'anim':
        motions_lib.add_motions(mots)
        bpy.context.scene.frame_set(0)
    elif mots and pose == 'open':
        motions_lib.set_pose(mots, end=True)
        mn, mx = common.bbox()
        measured.update({'W': (mx.x - mn.x) * 1000, 'D': (mx.y - mn.y) * 1000, 'H': mx.z * 1000})
    root.location.z = float(spec.get('floor_lift_mm', 0)) / 1000.0
    return S, L, res, mots, measured


def _plain(x):
    return x['v'] if isinstance(x, dict) and 'v' in x else x


def check_size(size, measured, res, pose):
    """Compare with the page.

    sizes[].basis may name another measure than the bounding box for an axis, e.g. {"W": "leg_footprint_W"} when the
    page's W is not the widest point.  The OUTER size is then bounded as well: it may not exceed sizes[].bbox_max[axis]
    (a number backed by the drawing or a photo, with provenance); without bbox_max it may not exceed the page number
    at all.  So a chair whose page says W 400 cannot silently come out 600 wide, and add-on parts (cushions, straps)
    cannot stick out past the frame unless the spec says by how much and why."""
    want = dict(W=size['W'], D=size['D'], H=size['H'])
    if pose == 'open' and res.get('open_size'):
        want = {k: v * 1000 for k, v in res['open_size'].items()}
    tol = float(res.get('size_tol_mm', TOL_MM))
    rows, ok = [], True
    for ax in ('W', 'D', 'H'):
        basis = size.get('basis', {}).get(ax, 'bbox')
        got = measured[ax] if basis == 'bbox' else measured.get(basis)
        good = got is not None and abs(got - want[ax]) <= tol
        why, limit = '', None
        if got is None:
            why = f'template reports no measure "{basis}"'
        elif not good:
            why = f'{ax} {got:.1f} mm, page {want[ax]:g} mm'
        open_free = pose == 'open' and not res.get('open_size') and ax != 'H'   # opened doors / drawers reach outside the page box
        if open_free and got is not None and got > want[ax] + tol:
            good, basis, why = True, 'open_pose', ''     # the closed file of the same variant is checked strictly
        elif basis != 'bbox' and good and not open_free:
            limit = _plain(size.get('bbox_max', {}).get(ax))
            limit = float(want[ax] if limit is None else limit)
            if measured[ax] > limit + tol:
                good = False
                why = (f'outer {ax} {measured[ax]:.1f} mm is larger than the allowed {limit:g} mm '
                       + ('(sizes[].bbox_max)' if ax in size.get('bbox_max', {}) else '(= page number; give sizes[].bbox_max with evidence if the product really is larger)'))
        ok &= good
        rows.append({'axis': ax, 'page_mm': want[ax], 'model_mm': None if got is None else round(got, 2), 'basis': basis,
                     'bbox_mm': round(measured[ax], 2), 'bbox_max_mm': limit, 'tol_mm': tol, 'ok': good, 'why': why})
    return ok, rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('job_dir')
    ap.add_argument('--only', default='')
    ap.add_argument('--no-render', action='store_true')
    ap.add_argument('--no-viewer', action='store_true')
    ap.add_argument('--spp', type=int, default=32)
    ap.add_argument('--max-tex', type=int, default=1024)
    ap.add_argument('--note-only', action='store_true', help='rewrite QC.md and 납품메모.md from spec.json + the existing QC.json (after editing review / assumptions)')
    ap.add_argument('--verbose', action='store_true', help='show Blender output instead of writing it to <job>/build/blender.log')
    a = ap.parse_args()
    t_start = time.time()
    job = os.path.abspath(a.job_dir)
    spec = common.load_json(os.path.join(job, 'spec.json'))
    d = spec.get('delivery', {})
    brand, product = d.get('brand', spec['source'].get('brand', 'brand')), d.get('product', spec['source'].get('name', 'product'))
    out_dir = os.path.join(job, 'out', brand, product)
    prev_dir = os.path.join(out_dir, '미리보기')
    raw_dir = os.path.join(job, 'build', 'raw')
    for p in (out_dir, prev_dir, raw_dir):
        os.makedirs(p, exist_ok=True)
    if a.note_only:
        qc = common.load_json(os.path.join(job, 'out', 'QC.json'))
        report.write_qc_md(qc, os.path.join(job, 'out', 'QC.md'))
        report.write_delivery_note(spec, qc, os.path.join(out_dir, '납품메모.md'))
        print('notes rewritten ->', out_dir)
        return 0 if qc['all_ok'] else 2
    pattern = d.get('file', '{product}_{size}_{option}')
    only = [s for s in a.only.split(',') if s]         # ids of sizes and / or options, e.g. --only 950,walnut or --only 1300,1500
    only_sizes = [t for t in only if t in {z['id'] for z in spec['sizes']}]
    only_opts = [t for t in only if t in {o['id'] for o in spec['options']}]
    if [t for t in only if t not in only_sizes + only_opts]:
        print('unknown id in --only:', [t for t in only if t not in only_sizes + only_opts])
        return 2
    refs = spec.get('references', [])
    qc = {'product': product, 'brand': brand, 'template': spec['template'], 'mode': spec.get('mode', 'rebuild'), 'variants': [],
          'floor_lift_mm': spec.get('floor_lift_mm', 0)}
    compare_rows, glbs, prov, mat_report = [], [], {}, []
    log = os.path.join(job, 'build', 'blender.log')
    if os.path.exists(log):
        os.remove(log)

    class _loud:
        def __enter__(self):
            return self

        def __exit__(self, *e):
            return False
    hush = (lambda: _loud()) if a.verbose else (lambda: common.quiet(log))

    for size in spec['sizes']:
        for option in spec['options']:
            if only_sizes and size['id'] not in only_sizes or only_opts and option['id'] not in only_opts:
                continue
            name = fmt_name(pattern, spec, size, option)
            has_motion = bool(spec.get('motions'))
            poses = ['anim'] + (['open'] if has_motion and d.get('static_open', True) else [])
            for pose in poses:
                fname = name + ('' if pose == 'anim' else d.get('open_suffix', '_펼침'))
                with hush():
                    S, L, res, mots, measured = build_variant(spec, size, option, job, pose, a.max_tex)
                    raw = common.export_glb(os.path.join(raw_dir, fname + '.glb'), animated=bool(mots) and pose == 'anim')
                    used_mats = common.used_material_names()
                final = os.path.join(out_dir, fname + '.glb')
                code, out, err = node('finish.mjs', raw, final, str(d.get('max_tex', a.max_tex)))
                info = json.loads(out.splitlines()[-1]) if code == 0 and out else {'error': err[-400:]}
                size_ok, rows = check_size(size, measured, res, pose)
                lift = float(spec.get('floor_lift_mm', 0))
                file_ok = 'bbox_mm' in info
                if file_ok:      # the compressed file itself: glTF axes are X width, Y up, Z depth
                    bs, bmin = info['bbox_mm']['size'], info['bbox_mm']['min']
                    file_dims = {'W': bs[0], 'H': bs[1] + bmin[1] - lift, 'D': bs[2], 'floor_y': bmin[1]}
                    file_ok = all(abs(file_dims[r['axis']] - r['bbox_mm']) <= 1.0 for r in rows) and abs(bmin[1] - lift) <= 1.0
                else:
                    file_dims = None
                ttype = getattr(importlib.import_module(f"templates.{spec['template']}"), 'TYPE', 'default')
                budget = TRI_BUDGET.get(ttype, 60000)
                mb_budget = SIZE_BUDGET_MB.get(ttype, SIZE_BUDGET_MB['default'])
                v = {'file': os.path.relpath(final, job), 'size': size['id'], 'option': option['id'], 'pose': pose,
                     'size_ok': size_ok, 'size_rows': rows, 'file_dims_mm': file_dims, 'file_matches_build': file_ok,
                     'triangles': info.get('triangles'), 'tri_budget': budget, 'bytes': info.get('bytes'),
                     'animations': info.get('animations'), 'validator': info.get('validator'), 'error': info.get('error'),
                     'textures': info.get('textures'), 'notes': res.get('notes', []),
                     'clips_expected': [c for m in mots for c in (m['clip'], m.get('reverse_clip')) if c] if pose == 'anim' else []}
                checks = {'size': size_ok, 'file_matches_build': file_ok, 'validator': info.get('validator', {}).get('errors', 1) == 0,
                          'triangle_budget': (info.get('triangles') or 1e9) <= budget, 'file_size_budget': (info.get('bytes') or 1e12) <= mb_budget * 1e6,
                          'template_notes': not any('MISMATCH' in n for n in res.get('notes', [])),
                          'clips': sorted(c['name'] for c in info.get('animations', [])) == sorted(v['clips_expected'])}
                v['checks'] = checks
                v['fail'] = [k for k, good in checks.items() if not good] + [r['why'] for r in rows if r['why']]
                v['ok'] = all(checks.values())
                glbs.append(final)
                if pose == 'anim':
                    prov = S.used
                    for m in L.report:               # only materials that are on a part, collected over all variants
                        row = dict(m, bmat=None)
                        if m.get('bmat') in used_mats and row not in mat_report:
                            mat_report.append(row)
                if not a.no_render:
                    st = None
                    if pose == 'anim':
                        with hush():
                            st = render.Studio(a.spp)
                            v['preview'] = os.path.relpath(st.shot(os.path.join(prev_dir, fname + '.png'), 32, 18, 70, (800, 600)), job)
                    for i, r in enumerate(refs):
                        if r.get('size', size['id']) != size['id'] or r.get('option', option['id']) != option['id'] or r.get('pose', 'anim') != pose:
                            continue
                        from PIL import Image
                        from flib import swatch
                        full = Image.open(os.path.join(job, r['image'])).convert('RGB')
                        ref = full.crop(tuple(r['crop'])) if r.get('crop') else full
                        res_px = (800, max(300, min(1000, round(800 * ref.height / ref.width))))
                        with hush():
                            st = st or render.Studio(a.spp)
                            shot = st.shot(os.path.join(job, 'build', f'cmp_{i}.png'), r.get('yaw', 30), r.get('elev', 15), r.get('lens', 60), res_px,
                                           target=[x / 1000.0 for x in r['target_mm']] if r.get('target_mm') else None, fit=r.get('fit', 1.15))
                        chips = []       # colour is judged on chips: photo sample (box in the ORIGINAL photo's pixels) next to the spec hex
                        for c in r.get('chips', []):
                            ms = S.material_spec(c['role']) or {}
                            photo_hex = swatch.sample_hex(os.path.join(job, r['image']), c['box']) if c.get('box') else None
                            chips.append((c.get('label') or report.ROLE_KO.get(c['role'], c['role']), photo_hex, ms.get('hex'), ms.get('hex_from', '기록 없음')))
                        compare_rows.append((r.get('label', f'사진 {i + 1}') + f' [{size.get("label", size["id"])} {option.get("label", option["id"])}]', ref, shot, chips))
                qc['variants'].append(v)
                print(('OK  ' if v['ok'] else 'FAIL'), fname, 'W/D/H', [r['model_mm'] for r in rows], 'outer', [r['bbox_mm'] for r in rows],
                      'tris', v['triangles'], 'bytes', v['bytes'], 'validator', v['validator'], ('<- ' + '; '.join(v['fail'])) if v['fail'] else '', flush=True)

    sheets = []
    for i in range(0, len(compare_rows), 2):
        p = os.path.join(out_dir, f'비교_{i // 2 + 1}.jpg')
        render.compare_sheet(compare_rows[i:i + 2], p, f'{brand} {product} · 참고 사진과 비교')
        sheets.append(os.path.relpath(p, job))
    qc['compare_sheets'] = sheets

    if a.no_viewer:
        qc['viewer'] = 'skipped'
        qc['viewer_checked'] = False
    elif glbs:
        vj = os.path.join(job, 'build', 'viewer.json')
        if os.path.exists(vj):
            os.remove(vj)                    # never read the result of an earlier run
        code, out, err = node('viewer_check.cjs', vj, os.path.join(job, 'build', 'viewer_shots'), *glbs)
        data = None
        if code in (0, 3) and os.path.exists(vj):        # 0 = all loaded, 3 = some failed; anything else = the test itself did not run
            try:
                data = json.load(open(vj))
            except Exception:
                data = None
        qc['viewer_checked'] = isinstance(data, list)
        if not qc['viewer_checked']:
            qc['viewer'] = {'error': f'viewer test did not run (exit {code}): ' + (err or out)[-400:]}
            print('FAIL viewer test did not run:', (err or out).strip().splitlines()[-1][:200] if (err or out).strip() else f'exit {code}', flush=True)
            for v in qc['variants']:
                v['viewer_loaded'] = False
                v['fail'].append('model-viewer test did not run')
                v['ok'] = False
        else:
            qc['viewer'] = data
            by = {r['file']: r for r in data}
            for v in qc['variants']:
                r = by.get(os.path.basename(v['file']), {})
                v['viewer_loaded'] = bool(r.get('loaded'))
                v['viewer_animations'] = (r.get('info') or {}).get('animations')
                v['viewer_dims_mm'] = (r.get('info') or {}).get('dims_mm')
                good = v['viewer_loaded'] and sorted(v['viewer_animations'] or []) == sorted(v['clips_expected'])
                if v['clips_expected']:                  # a moving file must really move in the viewer (picture changes at the end pose)
                    v['viewer_moved'] = bool((r.get('after_play') or {}).get('moved'))
                    good = good and v['viewer_moved']
                if not good:
                    v['fail'].append('model-viewer: not loaded' if not v['viewer_loaded'] else 'model-viewer: clips missing or the picture did not change when played')
                v['ok'] = v['ok'] and good
    if render.FONT_WARNING:
        qc['font_warning'] = render.FONT_WARNING[0]
        for v in qc['variants']:
            v['fail'].append('no Korean font: comparison sheet labels unreadable')
            v['ok'] = False
    qc['provenance'] = {k: {'value': v[0], 'from': v[1], 'note': v[2]} for k, v in sorted(prov.items())}
    qc['materials'] = mat_report
    qc['all_ok'] = bool(qc['variants']) and all(v['ok'] for v in qc['variants'])
    qc['seconds'] = round(time.time() - t_start)
    json.dump(qc, open(os.path.join(job, 'out', 'QC.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    report.write_qc_md(qc, os.path.join(job, 'out', 'QC.md'))
    report.write_delivery_note(spec, qc, os.path.join(out_dir, '납품메모.md'))
    head = ('ALL OK' if qc.get('viewer_checked') else 'ALL OK EXCEPT VIEWER (model-viewer test NOT run: --no-viewer)') if qc['all_ok'] else 'SOME CHECKS FAILED'
    print(head, '-', len(qc['variants']), 'files,', qc['seconds'], 's ->', out_dir)
    return 0 if qc['all_ok'] else 2


if __name__ == '__main__':
    sys.exit(main())
