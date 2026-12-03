"""QC.md (for the person/agent checking the build) and 납품메모.md (plain Korean note for the owner)."""
import json
import os

FROM_KO = {'page_text': '상세페이지 글', 'spec_drawing': '치수 도면', 'measured_photo': '사진에서 잰 값', 'assumed': '가정한 값',
           'template_default': '기본값(페이지에 정보 없음)', 'owner': '대표님이 알려준 값', 'unlabelled': '출처 미기록', 'size_override': '사이즈별 값'}


FAIL_KO = {'size': '치수가 페이지와 다름', 'file_matches_build': '압축한 파일의 치수가 다름', 'validator': '파일 형식 오류',
           'triangle_budget': '면 개수가 한도를 넘음', 'file_size_budget': '용량이 한도를 넘음', 'clips': '움직임이 빠짐',
           'template_notes': '부품 치수가 서로 맞지 않음 (자세한 내용은 QC.md)',
           'model-viewer test did not run': '웹 뷰어 확인을 못 돌림',
           'model-viewer: not loaded': '웹 뷰어에서 안 열림',
           'model-viewer: clips missing or the picture did not change when played': '웹 뷰어에서 움직임이 안 보임',
           'no Korean font: comparison sheet labels unreadable': '한글 글꼴 없음'}


def _fail_ko(x):
    """Plain Korean for a failed check (the owner reads 납품메모.md); size reasons like 'D 1298.0 mm, page 1100 mm' are kept."""
    if x in FAIL_KO:
        return FAIL_KO[x]
    return (x.replace('outer', '바깥').replace('is larger than the allowed', '> 허용')
             .replace(', page', ' / 페이지').replace('(sizes[].bbox_max)', '(사진·도면으로 정한 한도)')
             .replace('(= page number; give sizes[].bbox_max with evidence if the product really is larger)', '(= 페이지 숫자)'))


def _viewer_word(qc, v):
    if not qc.get('viewer_checked'):
        return 'NOT RUN' if qc.get('viewer') == 'skipped' else 'TEST DID NOT RUN'
    return ('loaded' + (', moves' if v.get('viewer_moved') else '')) if v.get('viewer_loaded') else 'FAILED'


def write_qc_md(qc, path):
    result = 'CHECKS FAILED' if not qc['all_ok'] else 'ALL OK' if qc.get('viewer_checked') else 'OK EXCEPT VIEWER (model-viewer test not run)'
    L = [f"# QC: {qc['brand']} {qc['product']}", '', f"template `{qc['template']}`, mode `{qc['mode']}`, floor lift {qc['floor_lift_mm']} mm, "
         f"built in {qc['seconds']} s, result: **{result}**", '']
    if qc.get('font_warning'):
        L += [f"**{qc['font_warning']}**", '']
    if isinstance(qc.get('viewer'), dict) and qc['viewer'].get('error'):
        L += [f"**model-viewer: {qc['viewer']['error']}**", '']
    L += ['| file | W D H page (mm) | W D H model (mm) | basis | outer box (mm) | tris | MB | validator err/warn | clips | viewer 3.5.0 | ok |',
          '|---|---|---|---|---|---|---|---|---|---|---|']
    for v in qc['variants']:
        r = v['size_rows']
        val = v.get('validator') or {}
        L.append(f"| {os.path.basename(v['file'])} | {' x '.join(str(x['page_mm']) for x in r)} | {' x '.join(str(x['model_mm']) for x in r)} | "
                 f"{', '.join(x['basis'] for x in r)} | {' x '.join(str(x['bbox_mm']) for x in r)} | {v['triangles']} | {(v['bytes'] or 0) / 1e6:.2f} | {val.get('errors')}/{val.get('warnings')} | "
                 f"{', '.join(a['name'] for a in v.get('animations') or []) or '-'} | {_viewer_word(qc, v)} | {'OK' if v['ok'] else 'FAIL: ' + '; '.join(v.get('fail', []))} |")
    L += ['', 'Size rule: the measure named under "basis" must equal the page within the tolerance (0.5 mm; hybrid: the stated tolerance). '
          'Where the basis is not the bounding box, the outer box may not exceed `sizes[].bbox_max` (or the page number when none is given).']
    notes = sorted({n for v in qc['variants'] for n in v.get('notes', [])})
    if notes:
        L += ['', '## Template notes'] + [f'- {n}' for n in notes]
    L += ['', '## Materials (only those that are on a part)', '| role | material | page calls it | hex | hex taken from | tile cm |', '|---|---|---|---|---|---|']
    L += [f"| {m['role']} | {m['material']} ({m['name']}) | {m.get('label') or '-'} | {m['hex']} | {m['hex_from']} | {m['tile_cm'][0]} x {m['tile_cm'][1]} |" for m in qc['materials']]
    L += ['', '## Where every number came from', '| spec field | value | from | note |', '|---|---|---|---|']
    L += [f"| {k} | {p['value']} | {p['from']} | {p['note']} |" for k, p in qc['provenance'].items() if not isinstance(p['value'], (dict, list))]
    L += ['', '## Comparison sheets (look at them, then edit the spec)'] + [f'- {s}' for s in qc.get('compare_sheets', [])]
    open(path, 'w', encoding='utf-8').write('\n'.join(L) + '\n')


def write_delivery_note(spec, qc, path):
    src = spec['source']
    L = [f"# {qc['brand']} · {qc['product']} 3D 모델 납품 메모", '', f"- 참고한 페이지: {src.get('url', '-')}",
         f"- 만든 방식: {'치수대로 새로 만든 모델(부품별 분리)' if qc['mode'] == 'rebuild' else 'AI 모델 + 다리·프레임만 새로 만든 혼합 방식'}",
         f"- 파일 수: {len(qc['variants'])}개 (미터 단위, 바닥 가운데 기준" + (f", 바닥에서 {qc['floor_lift_mm']}mm 띄움)" if qc['floor_lift_mm'] else ')'), '',
         '## 파일과 크기 확인', '', '| 파일 | 페이지 크기 (가로×깊이×높이 mm) | 모델 크기 | 용량 | 움직임 | 검사 |', '|---|---|---|---|---|---|']
    viewer_ok = bool(qc.get('viewer_checked'))
    for v in qc['variants']:
        r = v['size_rows']
        model = ' × '.join(f"{x['model_mm']:g}" for x in r)
        extra = '' if all(x['basis'] == 'bbox' for x in r) else ' (전체 외곽 ' + ' × '.join(f"{x['bbox_mm']:g}" for x in r) + ')'
        clips = ', '.join(a['name'] for a in v.get('animations') or [])
        page = ' × '.join(f"{x['page_mm']:g}" for x in r)
        L.append(f"| {os.path.basename(v['file'])} | {page} | {model}{extra} | {(v['bytes'] or 0) / 1e6:.1f}MB | "
                 f"{clips or '없음'} | {('통과' if viewer_ok else '치수·파일 검사 통과 (웹 뷰어 확인 안 함)') if v['ok'] else '확인 필요'} |")
    if not viewer_ok:
        L += ['', '※ 이번에는 웹 뷰어(배치 사이트와 같은 뷰어)에서 열리는지 확인하지 않았어요. 납품 전에 다시 확인해야 해요.']
    if qc.get('font_warning'):
        L += ['', '※ 한글 글꼴이 없어서 비교 그림의 글자가 깨졌어요. 글꼴을 넣고 다시 만들어야 해요.']
    bad = [v for v in qc['variants'] if not v['ok']]
    if bad:
        L += ['', '※ 검사를 통과하지 못한 파일이 있어요. 이 파일은 납품하지 않아요:']
        L += [f"  - {os.path.basename(v['file'])}: {'; '.join(_fail_ko(x) for x in v.get('fail', [])) or '확인 필요'}" for v in bad]
    if any(x['basis'] not in ('bbox', 'open_pose') for v in qc['variants'] for x in v['size_rows']):
        L += ['', '※ 페이지에 적힌 치수가 가장 바깥 크기가 아닌 제품이에요(예: 의자 다리 폭, 침대 프레임 크기). 그 기준대로 맞추고, 실제 가장 바깥 크기를 괄호 안에 적었어요. '
              '바깥 크기가 도면·사진으로 확인한 한도를 넘으면 검사에서 걸러요.']
    if any(x.get('tol_mm', 0.5) > 0.5 for v in qc['variants'] for x in v['size_rows']):
        L += ['', f"※ AI 모델을 쓰는 혼합 방식은 치수를 새로 만들지 않고 받은 모델의 크기를 확인만 해요(허용 차이 {max(x.get('tol_mm', 0.5) for v in qc['variants'] for x in v['size_rows']):g}mm)."]
    if any(x['basis'] == 'open_pose' for v in qc['variants'] for x in v['size_rows']):
        L += ['', '※ 문·서랍을 연 모습 파일은 열린 만큼 크기가 커져요. 닫힌 파일의 크기가 페이지 치수와 같아요.']
    L += ['', '## 색과 재질', '', '| 부분 | 재질 | 색 | 색을 가져온 곳 |', '|---|---|---|---|']
    names = {m['material']: m.get('name') for m in qc.get('materials', []) if m.get('name')}     # Korean library names
    try:
        lib = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), '..', '..', 'materials', 'library.json')
        with open(lib, encoding='utf-8') as f:
            names.update({m['id']: m['name'] for m in json.load(f)['materials'] if m.get('name')})
    except Exception:
        pass
    seen = set()
    used = {(m['material'], m.get('hex')) for m in qc.get('materials', [])}       # skip roles whose material is on no part (e.g. handles: none)
    for o in spec['options']:
        for role, m in {**spec.get('materials', {}), **o.get('materials', {})}.items():
            key = (role, m.get('material'), m.get('hex'))
            if key in seen or (used and (m.get('material'), m.get('hex')) not in used):
                continue
            seen.add(key)
            mid = str(m.get('material'))
            ko = '브랜드 사진에서 만든 재질' if mid.startswith('swatch:') else '공개 재질 (Poly Haven)' if mid.startswith('ph:') else names.get(mid) or mid
            if m.get('label'):               # what the page calls it; the library texture is only the look that was used
                ko = f"{m['label']} (무늬 표현: {ko})"
            L.append(f"| {o.get('label', o['id'])} · {ROLE_KO.get(role, role)} | {ko} | {m.get('hex', '-')} | {m.get('hex_from', '기록 없음')} |")
    prov = qc.get('provenance', {})
    assumed = [(k, p) for k, p in prov.items() if p['from'] in ('assumed',) and not isinstance(p['value'], (dict, list))]
    measured = [k for k, p in prov.items() if p['from'] == 'measured_photo']
    defaults = [k for k, p in prov.items() if p['from'] == 'template_default' and p['value'] is not None]
    L += ['', '## 치수의 출처', '', f"- 페이지 글·도면에서 그대로 가져온 값: {sum(1 for p in prov.values() if p['from'] in ('page_text', 'spec_drawing'))}개",
          f"- 사진에서 비율로 잰 값: {len(measured)}개 (±5~10mm 정도 오차가 있을 수 있어요)",
          f"- 페이지에 정보가 없어 가정한 값: {len(assumed)}개, 기본값 사용: {len(defaults)}개"]
    L += [f"  - {k} = {p['value']} ({p['note'] or '근거 없음'})" for k, p in assumed]
    for a in spec.get('assumptions', []):
        L.append(f'- {a}')
    rv = spec.get('review', {})
    L += ['', '## 자체 검수']
    if rv.get('rounds'):
        for i, r in enumerate(rv['rounds'], 1):
            L.append(f"- {i}차: {r}")
    else:
        L.append('- 아직 비교 검수를 기록하지 않았어요.')
    L += ['', '## 참고 사진과 아직 다른 점 (솔직하게)']
    L += [f'- {x}' for x in rv.get('remaining', ['(기록 없음)'])]
    if rv.get('verdict'):
        L += ['', f"**판정: {rv['verdict']}**"]
    L += ['', '비교 이미지: ' + ', '.join(os.path.basename(s) for s in qc.get('compare_sheets', [])) if qc.get('compare_sheets') else '']
    open(path, 'w', encoding='utf-8').write('\n'.join(L) + '\n')


ROLE_KO = {'top': '상판', 'top_base': '상판 아래판', 'frame': '프레임·다리', 'metal': '철물', 'glide': '발굽', 'seat': '좌판', 'back': '등받이',
           'upholstery': '쿠션', 'legs': '다리', 'headboard': '헤드보드', 'mattress': '매트리스', 'body': '몸통', 'fronts': '문·서랍', 'handle': '손잡이',
           'cushion': '쿠션', 'strap': '끈', 'piping': '파이핑', 'underside': '바닥판', 'pile': '러그 면', 'binding': '러그 테두리'}
