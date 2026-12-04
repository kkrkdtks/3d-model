"""Owner-facing images (Korean): flow diagram + coverage table. python owner_images.py <out_dir> <font.ttf>"""
import sys
from PIL import Image, ImageDraw, ImageFont

out, FONT = sys.argv[1], sys.argv[2]


def F(s, bold=False):
    f = ImageFont.truetype(FONT, s)
    try:
        f.set_variation_by_axes([700 if bold else 400])
    except Exception:
        pass
    return f


INK, SUB, LINE, BG = (34, 34, 38), (95, 98, 105), (205, 208, 214), (250, 249, 246)
BLUE, GREEN, AMBER, GREY, RED = (38, 92, 168), (36, 128, 84), (188, 122, 20), (120, 124, 132), (176, 62, 52)


def wrap(d, text, font, width):
    lines = []
    for para in text.split('\n'):
        cur = ''
        for word in para.split(' '):
            t = (cur + ' ' + word).strip()
            if d.textlength(t, font=font) <= width or not cur:
                cur = t
            else:
                lines.append(cur)
                cur = word
        lines.append(cur)
    return lines


def flow():
    W, H = 1600, 1180
    im = Image.new('RGB', (W, H), BG)
    d = ImageDraw.Draw(im)
    d.text((60, 40), '가구 3D 모델 제작 루틴', font=F(44, True), fill=INK)
    d.text((60, 100), '링크 한 줄을 보내면 아래 순서로 진행돼요', font=F(24), fill=SUB)
    steps = [
        ('1', '링크 보내기', '제품 페이지 주소 한 줄\n(사진·도면을 같이 보내도 좋아요)', BLUE, '대표님'),
        ('2', '페이지 읽기', '사진, 치수, 크기·색상 옵션,\n움직이는 그림까지 모두 수집', GREY, '자동'),
        ('3', '종류 판단', '딱딱한 가구 / 푹신한 가구 /\n아직 안 되는 종류로 나눔', GREY, 'Claude'),
        ('4', '설계표 작성', '치수, 부위별 재질과 색, 디테일,\n움직임을 표로 정리 (출처 기록)', GREY, 'Claude'),
        ('5', '자동 제작', '크기별 × 색상별 파일을\n한 번에 만듦', GREY, '자동'),
        ('6', '사진과 비교', '참고 사진 옆에 비슷한 각도로 놓고\n다른 점을 고침 (최대 3번)', GREY, 'Claude'),
        ('7', '자동 검사', '치수, 파일 오류, 용량,\n웹 뷰어에서 열리는지 확인', GREY, '자동'),
        ('8', '전달', '3D 파일 + 미리보기 + 비교 사진\n+ 납품 메모(아직 다른 점 포함)', GREEN, '대표님께'),
    ]
    bw, bh, gx, gy = 330, 190, 50, 80
    x0, y0 = 60, 180
    pos = []
    for i, (n, t, body, col, who) in enumerate(steps):
        r, c = divmod(i, 4)
        if r == 1:
            c = 3 - c                       # second row runs right to left
        x, y = x0 + c * (bw + gx), y0 + r * (bh + gy)
        pos.append((x, y))
        d.rounded_rectangle((x, y, x + bw, y + bh), 18, fill=(255, 255, 255), outline=col, width=3)
        d.ellipse((x + 16, y + 16, x + 60, y + 60), fill=col)
        d.text((x + 38, y + 38), n, font=F(26, True), fill=(255, 255, 255), anchor='mm')
        d.text((x + 74, y + 38), t, font=F(28, True), fill=INK, anchor='lm')
        tw = d.textlength(who, font=F(18))
        d.rounded_rectangle((x + bw - tw - 34, y + 22, x + bw - 14, y + 54), 12, fill=(240, 240, 238))
        d.text((x + bw - 24 - tw, y + 38), who, font=F(18), fill=SUB, anchor='lm')
        for j, line in enumerate(body.split('\n')):
            d.text((x + 20, y + 84 + j * 34), line, font=F(21), fill=SUB)
    for i in range(len(steps) - 1):
        (xa, ya), (xb, yb) = pos[i], pos[i + 1]
        if ya == yb:
            sgn = 1 if xb > xa else -1
            a = (xa + bw if sgn > 0 else xa, ya + bh // 2)
            b = (xb if sgn > 0 else xb + bw, yb + bh // 2)
            d.line((a, b), fill=INK, width=4)
            d.polygon([(b[0], b[1]), (b[0] - sgn * 16, b[1] - 10), (b[0] - sgn * 16, b[1] + 10)], fill=INK)
        else:
            a, b = (xa + bw // 2, ya + bh), (xb + bw // 2, yb)
            d.line((a, b), fill=INK, width=4)
            d.polygon([(b[0], b[1]), (b[0] - 10, b[1] - 16), (b[0] + 10, b[1] - 16)], fill=INK)
    # loop arrow between 6 and 4/5: text only
    y = y0 + 2 * (bh + gy) - 20
    d.text((60, y), '3번에서 나뉘는 세 가지 길', font=F(30, True), fill=INK)
    routes = [
        ('A  새로 제작', '식탁, 벤치·스툴, 협탁·수납장, 침대 프레임,\n의자처럼 판·다리·봉으로 된 가구', '링크만 있으면 돼요.\n치수는 페이지 숫자에 맞춰요.\n(의자는 아직 비슷한 수준이에요)', GREEN),
        ('B  AI 모델 + 받침 교체', '소파, 안락의자처럼 푹신한 가구', '크기마다 스튜디오에서 맞춘 AI 모델이\n필요해요. 쿠션은 그대로, 다리만 새로.\n(시험만 해 봄 · 아직 납품 불가)', AMBER),
        ('C  아직 안 됨', '조명, 조형물, 팔걸이 의자,\n곡선 나무 등받이, 미닫이문 등', '억지로 만들지 않고\n무엇이 안 되는지 바로 알려드려요.', RED),
    ]
    rw = (W - 120 - 2 * 40) // 3
    for i, (t, a, b, col) in enumerate(routes):
        x, yy = 60 + i * (rw + 40), y + 60
        d.rounded_rectangle((x, yy, x + rw, yy + 330), 18, fill=(255, 255, 255), outline=col, width=3)
        d.rectangle((x, yy + 16, x + 10, yy + 314), fill=col)
        d.text((x + 30, yy + 22), t, font=F(27, True), fill=col)
        yy2 = yy + 76
        for line in a.split('\n'):
            d.text((x + 30, yy2), line, font=F(21), fill=INK)
            yy2 += 32
        yy2 += 14
        d.line((x + 30, yy2, x + rw - 30, yy2), fill=LINE, width=2)
        yy2 += 14
        for line in b.split('\n'):
            d.text((x + 30, yy2), line, font=F(21), fill=SUB)
            yy2 += 32
    im.save(out + '/루틴_흐름도.png')


def coverage(rows, title, sub, name):
    cols = ['가구 종류', '크기 옵션', '재질', '색상', '디테일', '움직임', '실제 제품으로 확인한 것']
    cw = [300, 130, 130, 130, 130, 150, 590]
    rh, hh = 96, 64
    W = sum(cw) + 120
    H = 190 + hh + rh * len(rows) + 250
    im = Image.new('RGB', (W, H), BG)
    d = ImageDraw.Draw(im)
    d.text((60, 36), title, font=F(40, True), fill=INK)
    d.text((60, 94), sub, font=F(22), fill=SUB)
    y = 150
    x = 60
    d.rectangle((60, y, W - 60, y + hh), fill=(236, 236, 232))
    for c, w in zip(cols, cw):
        d.text((x + (16 if c in (cols[0], cols[-1]) else w // 2), y + hh // 2), c, font=F(22, True), fill=INK,
               anchor='lm' if c in (cols[0], cols[-1]) else 'mm')
        x += w
    y += hh
    col = {'됨': GREEN, '일부': AMBER, '시험만': BLUE, '아직': RED, '-': GREY}
    fill = {'됨': (226, 243, 233), '일부': (251, 239, 214), '시험만': (224, 233, 246), '아직': (248, 226, 222), '-': (240, 240, 238)}
    for r in rows:
        x = 60
        d.rectangle((60, y, W - 60, y + rh), fill=(255, 255, 255))
        d.line((60, y + rh, W - 60, y + rh), fill=LINE, width=2)
        ls = r[0].split('\n')
        d.text((x + 16, y + rh // 2 - (14 if len(ls) > 1 else 0)), ls[0], font=F(23, True), fill=INK, anchor='lm')
        if len(ls) > 1:
            d.text((x + 16, y + rh // 2 + 16), ls[1], font=F(18), fill=SUB, anchor='lm')
        x += cw[0]
        for v, w in zip(r[1:6], cw[1:6]):
            d.rounded_rectangle((x + 12, y + 24, x + w - 12, y + rh - 24), 14, fill=fill[v])
            d.text((x + w // 2, y + rh // 2), v, font=F(21, True), fill=col[v], anchor='mm')
            x += w
        ls = wrap(d, r[6], F(19), cw[6] - 30)[:3]
        yy = y + rh // 2 - (len(ls) - 1) * 13
        for line in ls:
            d.text((x + 16, yy), line, font=F(19), fill=SUB, anchor='lm')
            yy += 26
        y += rh
    y += 26
    for k, t in (('됨', '실제 제품 페이지로 만들어 보고, 사진 옆에 놓고 눈으로 확인했어요 (남은 차이는 납품 메모에 적어요)'),
                 ('일부', '되는 것과 안 되는 것이 섞여 있어요 (오른쪽 칸과 납품 메모에 적어요)'),
                 ('시험만', '가상의 가구로 치수만 확인했어요. 실제 제품 사진과 비교한 적은 없어요'),
                 ('아직', '아직 못 해요. 약속하지 않아요'),
                 ('-', '해당 없음')):
        d.rounded_rectangle((60, y, 160, y + 36), 12, fill=fill[k])
        d.text((110, y + 18), k, font=F(20, True), fill=col[k], anchor='mm')
        d.text((176, y + 18), t, font=F(20), fill=SUB, anchor='lm')
        y += 44
    im.save(out + '/' + name)


ROWS = [
    ('식탁 (다리 4개)\n확장형 포함', '됨', '됨', '됨', '됨', '됨', '모모 확장형 세라믹식탁: 3크기 × 2색, 펼쳐지는 움직임까지 12개 파일. 크림 색은 페이지 칩과 사진이 달라 확인 필요'),
    ('원형 식탁\n(가운데 기둥 1개)', '됨', '일부', '됨', '됨', '아직', '아르 원형 세라믹식탁: 2크기 × 2색. 기둥 굵기는 사진끼리 달라 확인 필요. 월넛 결 무늬는 공용 무늬(페이지 결 사진이 너무 작음)'),
    ('벤치·스툴', '됨', '됨', '일부', '일부', '-', '오크 패브릭 벤치: 길이 4가지 모두 치수 정확, 모양 가까움(색은 1가지만 해 봄). 둥근 스툴·철제 다리·파이핑은 시험만'),
    ('협탁·수납장·거실장', '일부', '됨', '일부', '일부', '일부', '리얼트리 협탁: 서랍 + 아래 빈 칸, 서랍 열림까지 확인. 여러 칸 거실장·문·손잡이는 시험만. 유리문·미닫이문은 아직'),
    ('침대 프레임', '됨', '됨', '됨', '일부', '아직', '리얼트리 원목침대: 4크기 × 2구성 = 8개. 프레임은 사진과 가까움. 매트리스·베개는 단순한 대역, 이불 없음. 수납 침대는 아직'),
    ('의자', '됨', '됨', '됨', '일부', '아직', '퓨어 체어 2색: 치수는 맞지만 모양은 "비슷한" 수준이라 아직 납품용이 아니에요. 곡선 나무 등받이·팔걸이·회전 의자는 아직'),
    ('러그', '시험만', '시험만', '시험만', '시험만', '-', '가상의 러그 1개로만 확인(납작한 판 + 테두리). 실제 제품과 비교한 적 없음'),
    ('소파·안락의자\n(AI 모델 필요)', '아직', '아직', '아직', '아직', '아직', 'AI 소파 모델의 받침만 새 다리로 바꾸는 시험 1번. 페이지 치수 검사에서 걸림(납품 불가). 크기마다 AI 모델이 따로 필요'),
    ('조명·조형물·커튼', '아직', '아직', '아직', '아직', '아직', '만들 틀이 아직 없어요'),
]
if __name__ == '__main__':
    flow()
    coverage(ROWS, '가구 종류별로 지금 되는 것', '실제로 해 본 것만 "됨"으로 적었어요 · 크기 옵션 / 재질 / 색상 / 디테일 / 움직임', '가구종류별_가능표.png')
