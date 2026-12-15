#!/usr/bin/env python3
"""Dựng ảnh cờ cho «Truyện chiến tranh» -> assets/env/flags/<id>.png (480x360).

Cờ các nước lấy từ gói npm `flag-icons` (MIT, https://github.com/lipis/flag-icons): chạy `npm pack flag-icons`, giải nén,
rồi `python3 tools/flags/make_flags.py <thư mục package>`. Hai lá cờ lịch sử không có trong gói (Liên Xô `su`, Nam Việt Nam `sv`)
được vẽ riêng ở đây. Không vẽ cờ Đức quốc xã (xem src/life-nations.cjs): phe Đức hai cuộc thế chiến dùng `de_bwr`,
cờ ba sọc đen-trắng-đỏ có chữ thập sắt (Eisernes Kreuz) ở giữa, vẽ bằng Pillow ở đây.
"""
import json, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'assets' / 'env' / 'flags'
W, H = 480, 360   # tỉ lệ 4:3 đúng như ảnh gốc, khi dựng vải cờ dùng h = w * 0.75
FROM_PACKAGE = ['us', 'gb', 'fr', 'pl', 'jp', 'it', 'au', 'ca', 'nl', 'gr', 'fi', 'tw', 'vn', 'kr', 'nz']

def star(cx, cy, r, fill, stroke=None, sw=0):
    import math
    pts = []
    for i in range(10):
        a = -math.pi / 2 + i * math.pi / 5
        rr = r if i % 2 == 0 else r * .382
        pts.append('%.1f,%.1f' % (cx + rr * math.cos(a), cy + rr * math.sin(a)))
    s = ' stroke="%s" stroke-width="%d" stroke-linejoin="round"' % (stroke, sw) if stroke else ''
    return '<polygon points="%s" fill="%s"%s/>' % (' '.join(pts), fill, s)

SU = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 800 600"><rect width="800" height="600" fill="#cc0000"/>'
      '<g fill="none" stroke="#ffd900" stroke-linecap="round" stroke-linejoin="round">'
      '<path d="M52 211 A58 58 0 1 1 153 153" stroke-width="17"/>'
      '<line x1="52" y1="211" x2="36" y2="225" stroke-width="22"/>'
      '<line x1="150" y1="238" x2="58" y2="122" stroke-width="13"/></g>'
      '<rect x="20" y="102" width="74" height="34" rx="5" fill="#ffd900" transform="rotate(-52 58 119)"/>'
      + star(112, 46, 34, '#ffd900') + '</svg>')
SV = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 800 600"><rect width="800" height="600" fill="#ffd200"/>'
      '<rect y="225" width="800" height="30" fill="#da251d"/><rect y="285" width="800" height="30" fill="#da251d"/>'
      '<rect y="345" width="800" height="30" fill="#da251d"/></svg>')

def iron_cross(d, cx, cy, r, fill, edge):
    # chữ thập sắt: bốn cánh hẹp ở giữa, loe ra ở đầu (cross pattée), viền trắng
    def arm(k, rr, w0, w1):
        import math
        a = k * math.pi / 2; ux, uy = math.cos(a), math.sin(a); vx, vy = -uy, ux
        return [(cx + vx * w0, cy + vy * w0), (cx + ux * rr + vx * w1, cy + uy * rr + vy * w1),
                (cx + ux * rr - vx * w1, cy + uy * rr - vy * w1), (cx - vx * w0, cy - vy * w0)]
    for k in range(4): d.polygon(arm(k, r + 9, 20, r * .56 + 9), fill=edge)
    for k in range(4): d.polygon(arm(k, r, 12, r * .56), fill=fill)

def draw_de(path):
    from PIL import Image, ImageDraw
    im = Image.new('RGB', (W, H)); d = ImageDraw.Draw(im)
    for i, c in enumerate(['#000000', '#ffffff', '#dd0000']): d.rectangle([0, H * i // 3, W, H * (i + 1) // 3], fill=c)
    iron_cross(d, W / 2, H / 2, 112, '#000000', '#ffffff'); im.save(path)

def render(svg_path, name):
    subprocess.run(['rsvg-convert', '-w', str(W), '-h', str(H), '-o', str(OUT / (name + '.png')), str(svg_path)], check=True)

def main():
    pkg = Path(sys.argv[1]) if len(sys.argv) > 1 else None
    OUT.mkdir(parents=True, exist_ok=True)
    for name, svg in (('su', SU), ('sv', SV)):
        p = OUT / (name + '.svg'); p.write_text(svg, encoding='utf-8'); render(p, name); p.unlink()
    draw_de(OUT / 'de_bwr.png')
    if pkg:
        for f in FROM_PACKAGE:
            render(pkg / 'flags' / '4x3' / (f + '.svg'), f)
    ids = sorted(p.stem for p in OUT.glob('*.png'))
    (OUT / 'CREDITS.md').write_text(
        '# Cờ\n\nCờ các nước: gói npm `flag-icons` 7.8.0 (MIT, © Panayiotis Lipiridis và cộng sự, https://github.com/lipis/flag-icons).\n'
        'Cờ Liên Xô (`su`), Nam Việt Nam (`sv`) và cờ Đức đen-trắng-đỏ có chữ thập sắt (`de_bwr`): vẽ riêng cho dự án này (hình học đơn giản, không có bản quyền).\n'
        'Dựng bằng tools/flags/make_flags.py. Không có cờ Đức quốc xã, không có chữ vạn.\n\nCó: ' + ', '.join(ids) + '\n', encoding='utf-8')
    print(len(ids), 'flags:', ' '.join(ids))

main()
