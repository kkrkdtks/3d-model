"""Variety smoke test: build synthetic specs that switch on the options the worked examples do not use
(edge profiles, leg shapes, pedestal with base plate, channel headboard, flat chair back, plinth cabinet ...),
check the size of each against its spec, and render one contact sheet.

    python tests/smoke.py <out_dir> [--no-render]
Exit code 0 only if every case builds and matches its size. This proves "runs and measures right", NOT "looks like a product".
"""
import json
import os
import sys

PKG = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, PKG)
import make  # noqa: E402
from flib import common, render  # noqa: E402

WOOD = {'material': 'wood-oak', 'hex': '#B98E5E', 'hex_from': 'test'}
BLACK = {'material': 'paint-powder', 'hex': '#1E1E1F', 'hex_from': 'test'}
BOUCLE = {'material': 'fabric-boucle', 'hex': '#E4DCCD', 'hex_from': 'test'}
VELVET = {'material': 'fabric-velvet', 'hex': '#6A6A47', 'hex_from': 'test'}
MARBLE = {'material': 'stone-calacatta', 'hex_from': 'library colours'}


def spec(template, size, parts, materials, **kw):
    return dict({'schema': 'furniture-spec/1', 'source': {'brand': 'smoke', 'name': kw.pop('name')}, 'template': template, 'sizes': [size],
                 'options': [{'id': 'a'}], 'materials': materials, 'parts': parts, 'delivery': {'brand': 'smoke', 'product': 'smoke', 'file': 'x'}}, **kw)


CASES = [
    spec('table_4leg', {'id': 's', 'W': 1800, 'D': 900, 'H': 740}, name='오크 통원목 식탁 · 불노즈 모서리 · 사각 다리',
         parts={'top': {'shape': 'rounded', 'corner_r': 20, 'edge': 'bullnose', 'thickness': 40},
                'legs': {'shape': 'square_taper', 'r_top': 35, 'r_bottom': 22, 'inset_x': 60, 'inset_y': 60}, 'apron': {'h': 90, 't': 25, 'setback': 8}},
         materials={'top': WOOD, 'frame': WOOD, 'glide': BLACK}),
    spec('table_4leg', {'id': 's', 'W': 1400, 'D': 800, 'H': 750}, name='대리석 상판 · 나이프 엣지 · 철제 튜브 다리',
         parts={'top': {'shape': 'rect', 'edge': 'knife', 'edge_size': 40, 'thickness': 30},
                'legs': {'shape': 'tube', 'r_top': 20, 'inset_x': 90, 'inset_y': 80, 'splay_x_deg': 4, 'splay_y_deg': 4}, 'apron': {'h': 40, 't': 20, 'setback': 0}},
         materials={'top': MARBLE, 'frame': BLACK, 'glide': BLACK}),
    spec('table_4leg', {'id': 's', 'W': 1200, 'D': 700, 'H': 720}, name='선반목 다리(터닝) 테이블',
         parts={'top': {'shape': 'rounded', 'corner_r': 60, 'edge': 'roundover', 'thickness': 28},
                'legs': {'shape': 'turned', 'inset_x': 80, 'inset_y': 80,
                         'profile': [[0, 14], [0.08, 22], [0.14, 16], [0.45, 26], [0.62, 20], [0.7, 30], [0.76, 24], [1, 34]]}, 'apron': {'h': 80, 't': 22}},
         materials={'top': {'material': 'wood-walnut', 'hex': '#5B3E2B', 'hex_from': 'test'}, 'frame': {'material': 'wood-walnut', 'hex': '#5B3E2B', 'hex_from': 'test'}, 'glide': BLACK}),
    spec('table_pedestal', {'id': 's', 'W': 1600, 'D': 900, 'H': 740}, name='타원 상판 · 기둥 + 원형 받침판',
         parts={'top': {'shape': 'oval', 'edge': 'bevel', 'edge_size': 6, 'thickness': 30}, 'plate': {'d': 420, 't': 18},
                'column': {'profile': [[0, 90], [0.5, 60], [1, 110]]}, 'base': {'d': 700, 't': 14}},
         materials={'top': {'material': 'stone-nero', 'hex_from': 'library colours'}, 'frame': {'material': 'metal-hairline', 'hex': '#C9A15C', 'hex_from': 'test'}, 'glide': BLACK}),
    spec('chair_frame', {'id': 's', 'W': 460, 'D': 520, 'H': 800, 'SH': 460}, name='원목 사각다리 의자 · 평평한 등 쿠션 · 파이핑',
         parts={'seat': {'shape': 'rounded', 'corner_r': 50, 'w': 440, 'd': 430, 't': 60, 'piping': 3.5, 'front_inset': 10},
                'legs': {'shape': 'square_taper', 'r_top': 18, 'r_bottom': 12, 'front': {'foot_w': 460, 'top_w': 440, 'foot_y': 0, 'top_y': 10},
                         'rear': {'foot_w': 424, 'top_w': 380, 'foot_y': 0, 'top_y': 60, 'to': 'back'}},
                'frame': {'type': 'box', 'h': 50, 't': 20},
                'back': {'type': 'pad_flat', 'shape': 'rounded', 'corner_r': 40, 'w': 420, 'h': 260, 't': 40, 'tilt_deg': 10, 'piping': 3.5, 'rail': {'r': 0}}},
         materials={'frame': WOOD, 'seat': BOUCLE, 'glide': BLACK}),
    spec('bed_frame', {'id': 's', 'W': 1700, 'D': 2150, 'H': 1100, 'basis': {'W': 'frame_W', 'D': 'frame_D', 'H': 'frame_H'}}, name='채널 터프팅 헤드보드 침대 · 매트리스',
         parts={'rails': {'h': 200, 't': 40, 'top_z': 330}, 'legs': {'shape': 'tube', 'r_top': 22, 'inset': 60},
                'headboard': {'type': 'channel', 't': 90, 'pad_t': 60, 'channel_w': 170}, 'mattress': {'include': True, 't': 260}},
         materials={'frame': VELVET, 'headboard': VELVET, 'mattress': {'material': 'fabric-cotton', 'hex': '#ECE9E1', 'hex_from': 'test'}, 'glide': BLACK}),
    spec('cabinet', {'id': 's', 'W': 1200, 'D': 450, 'H': 900, 'basis': {'D': 'body_D'}, 'bbox_max': {'D': 480}}, name='서랍장 · 걸레받이 · 손잡이 노브',
         parts={'base': {'type': 'plinth', 'h': 80, 'inset': 30}, 'bays': [{'type': 'drawers', 'count': 4}, {'type': 'drawers', 'count': 4}],
                'handles': {'type': 'knob'}, 'fronts': {'style': 'inset'}},
         materials={'body': {'material': 'paint-satin', 'hex': '#9AA58E', 'hex_from': 'test'}, 'handle': {'material': 'metal-hairline', 'hex': '#C9A15C', 'hex_from': 'test'}}),
    spec('cabinet', {'id': 's', 'W': 900, 'D': 350, 'H': 1800, 'basis': {'D': 'body_D'}}, name='오픈 책장 (선반 4칸) · 슬레드 다리',
         parts={'base': {'type': 'sled', 'h': 120, 'inset': 20}, 'bays': [{'type': 'open', 'count': 4}], 'handles': {'type': 'none'}},
         materials={'body': WOOD, 'legs': BLACK, 'handle': BLACK}),
    spec('cabinet', {'id': 's', 'W': 800, 'D': 400, 'H': 1100, 'basis': {'D': 'body_D'}, 'bbox_max': {'D': 440}}, name='혼합 칸: 서랍 2 + 문 / 오픈 + 서랍 (세로로 쌓기)',
         parts={'base': {'type': 'legs', 'h': 120}, 'body': {'joint': 'top_over'},
                'bays': [{'stack': [{'type': 'drawer', 'h': 140}, {'type': 'drawer', 'h': 140}, {'type': 'door', 'hinge': 'L', 'shelves': 1}]},
                         {'stack': [{'type': 'open', 'h': 300, 'shelves': 1}, {'type': 'drawer', 'h': 200}, {'type': 'doors'}]}],
                'handles': {'type': 'bar', 'length': 96}},
         materials={'body': WOOD, 'fronts': {'material': 'paint-satin', 'hex': '#E9E6DE', 'hex_from': 'test'}, 'handle': BLACK},
         motions=[{'kind': 'doors_open'}, {'kind': 'drawers_open'}]),
    spec('bench_stool', {'id': 's', 'W': 380, 'D': 380, 'H': 450}, name='원형 원목 스툴 · 판 좌판 · 터닝 다리 + 가로대',
         parts={'seat': {'type': 'board', 'shape': 'round', 't': 32, 'edge': 'bullnose'},
                'legs': {'shape': 'turned', 'inset_x': 95, 'inset_y': 95, 'splay_x_deg': 7, 'splay_y_deg': 7,
                         'profile': [[0, 11], [0.12, 15], [0.2, 12], [0.8, 17], [0.9, 14], [1, 18]]},
                'frame': {'type': 'none'}, 'stretcher': {'z': 160}},
         materials={'frame': WOOD, 'glide': BLACK}),
    spec('bench_stool', {'id': 's', 'W': 1200, 'D': 400, 'H': 460}, name='철제 다리 벤치 · 벨벳 방석 · 파이핑',
         parts={'seat': {'type': 'pad', 'shape': 'rounded', 'corner_r': 40, 't': 80, 'crown': 6, 'piping': 3.5, 'board_t': 18},
                'legs': {'shape': 'tube', 'r_top': 12, 'inset_x': 60, 'inset_y': 50}, 'frame': {'type': 'long', 'h': 25, 't': 15}},
         materials={'seat': VELVET, 'frame': BLACK, 'glide': BLACK}),
    spec('rug', {'id': 's', 'W': 2000, 'D': 1400, 'H': 14}, name='러그 · 둥근 모서리 · 테두리 바인딩',
         parts={'rug': {'shape': 'rounded', 'corner_r': 60, 'binding_w': 18}},
         materials={'pile': {'material': 'fabric-teddy', 'hex': '#C9BFAE', 'hex_from': 'test'}, 'binding': {'material': 'fabric-linen', 'hex': '#8A7F6E', 'hex_from': 'test'}}),
]

# cases that MUST FAIL the size check (the QC rules themselves are tested here)
MUST_FAIL = [
    spec('chair_frame', {'id': 's', 'W': 400, 'D': 520, 'H': 800, 'SH': 460, 'basis': {'W': 'leg_footprint_W'}}, name='QC: 다리 폭 400 기준인데 전체 폭이 더 넓은 의자 (한도 없음 → 실패해야 함)',
         parts={'seat': {'shape': 'rounded', 'w': 460, 'd': 430, 't': 60}, 'legs': {'front': {'foot_w': 400, 'top_w': 380}},
                'back': {'type': 'pad_flat', 'shape': 'rounded', 'w': 420, 'h': 260, 't': 40, 'rail': {'r': 0}}},
         materials={'frame': WOOD, 'seat': BOUCLE, 'glide': BLACK}),
    spec('bed_frame', {'id': 's', 'W': 1100, 'D': 2000, 'H': 1000, 'basis': {'W': 'frame_W', 'D': 'frame_D', 'H': 'frame_H'}}, name='QC: 끈이 헤드보드 위로 넘어가는 쿠션 (한도 없음 → 실패해야 함)',
         parts={'head_cushions': {'count': 2, 'w': 680, 'strap': 'over'}},
         materials={'frame': WOOD, 'cushion': BOUCLE}),
]


def main():
    out = sys.argv[1]
    do_render = '--no-render' not in sys.argv
    os.makedirs(out, exist_ok=True)
    rows, shots, ok_all = [], [], True
    for i, sp in enumerate(CASES):
        size = sp['sizes'][0]
        try:
            S, L, res, mots, measured = make.build_variant(sp, size, sp['options'][0], out, 'closed', 512)
            ok, r = make.check_size(size, measured, res, 'closed')
            tris = common.tri_count()
            err = ''
        except Exception as e:           # a failing case must not hide the others
            ok, r, tris, err = False, [], 0, repr(e)[:200]
        ok_all &= ok
        rows.append({'case': sp['source']['name'], 'template': sp['template'], 'ok': ok, 'size_rows': r, 'triangles': tris, 'error': err})
        print('OK  ' if ok else 'FAIL', sp['template'], sp['source']['name'], [x['model_mm'] for x in r], 'tris', tris, err, flush=True)
        if do_render and not err:
            with common.quiet(os.path.join(out, 'blender.log')):
                shot = render.Studio(16).shot(os.path.join(out, f'case_{i}.png'), 32, 20, 70, (520, 400))
            shots.append((sp['source']['name'], shot))
    for sp in MUST_FAIL:
        size = sp['sizes'][0]
        S, L, res, mots, measured = make.build_variant(sp, size, sp['options'][0], out, 'closed', 512)
        ok, r = make.check_size(size, measured, res, 'closed')
        good = not ok
        ok_all &= good
        rows.append({'case': sp['source']['name'], 'template': sp['template'], 'ok': good, 'expected': 'size check fails', 'size_rows': r})
        print('OK  ' if good else 'FAIL', 'expected-fail', sp['source']['name'], '->', '; '.join(x['why'] for x in r if x['why']) or 'PASSED (wrong)', flush=True)
    # bed per-size rule: two 680 mm cushions on an 1100 mm headboard must be narrowed, not overlap
    S, L, res, mots, measured = make.build_variant(dict(MUST_FAIL[1], parts={'headboard': {'type': 'panel', 'cap_h': 22}, 'head_cushions': {'count': 2, 'w': 680}}),
                                                   MUST_FAIL[1]['sizes'][0], {'id': 'a'}, out, 'closed', 512)
    good = abs(measured['W'] - 1100) < 0.5 and any('narrowed' in n for n in res['notes'])
    ok_all &= good
    rows.append({'case': 'bed SS: cushions clamped to the headboard', 'ok': good, 'bbox_W': measured['W']})
    print('OK  ' if good else 'FAIL', 'bed SS cushions stay inside the 1100 frame: outer W', round(measured['W'], 1), flush=True)
    if do_render:      # colour calibration of the preview / comparison renders: a #808080 card must come out #808080
        with common.quiet(os.path.join(out, 'blender.log')):
            got, want = render.grey_card_check(os.path.join(out, 'grey_card.png'))
        good = all(abs(g - w) <= 8 for g, w in zip(got, want))
        ok_all &= good
        rows.append({'case': 'grey card', 'ok': good, 'rendered': got, 'want': want})
        print('OK  ' if good else 'FAIL', 'grey card #808080 renders as', got, flush=True)
    # docs must not name templates that do not exist: every word in the "read by" column of the detail catalogue
    # that looks like a template name has to be a file in templates/
    import re
    from flib import parts as _parts
    tdir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'templates')
    have = {f[:-3] for f in os.listdir(tdir) if f.endswith('.py') and not f.startswith('_')}
    named = set()
    for key, row in _parts.DETAILS.items():
        named |= set(re.findall(r'[a-z0-9]+_[a-z0-9_]+|cabinet|rug', re.sub(r'\(.*?\)', '', row[2])))
    missing = sorted(n for n in named if n not in have)
    good = not missing
    ok_all &= good
    rows.append({'case': 'detail catalogue names only existing templates', 'ok': good, 'missing': missing})
    print('OK  ' if good else 'FAIL', 'detail catalogue names only existing templates', missing or '', flush=True)
    json.dump(rows, open(os.path.join(out, 'smoke.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    if shots:
        from PIL import Image, ImageDraw
        cols = 4
        cell_w, cell_h = 520, 440
        shots = [(lb, p) for lb, p in shots]
        sheet = Image.new('RGB', (cols * cell_w, ((len(shots) + cols - 1) // cols) * cell_h + 50), (255, 255, 255))
        d = ImageDraw.Draw(sheet)
        d.text((12, 10), '틀별 다양성 시험 (가상의 치수 · 실제 제품 아님)', fill=(20, 20, 20), font=render.font(26))
        for k, (label, p) in enumerate(shots):
            x, y = (k % cols) * cell_w, 50 + (k // cols) * cell_h
            sheet.paste(Image.open(p).convert('RGB'), (x, y + 36))
            d.text((x + 10, y + 6), label, fill=(60, 60, 60), font=render.font(18))
        sheet.save(os.path.join(out, '다양성_시험.jpg'), quality=88)
    print('SMOKE', 'ALL OK' if ok_all else 'FAILED', len(rows), 'checks')
    return 0 if ok_all else 2


if __name__ == '__main__':
    sys.exit(main())
