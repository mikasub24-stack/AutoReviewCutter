"""Vẽ hình que từ clips.json để xem chuyển động trước khi gắn vào lính (không cần Blender).

python -I stick.py <clips.json> <tên clip> <ảnh ra.png> [số khung cần vẽ=8]
Mỗi khung vẽ hai góc: trước mặt (X-Z) và bên cạnh (Y-Z). Hệ trục như khung xương Mixamo trong Muse: Z lên, mặt hướng -Y, tay trái +X.
"""
import json, math, sys
import numpy as np
from PIL import Image, ImageDraw

DIRS = json.load(open(__file__.replace('stick.py', 'tpose_dirs.json')))
UP = (0., 0., 1.)
# (xương, xương cha, gốc đặt ở đâu nếu không phải đuôi xương cha, chiều dài m)
SK = [
    ('Hips', None, (0, 0, 0), .10), ('Spine', 'Hips', None, .11), ('Spine1', 'Spine', None, .12), ('Spine2', 'Spine1', None, .14),
    ('Neck', 'Spine2', None, .09), ('Head', 'Neck', None, .18),
    ('LeftShoulder', 'Spine2', None, .13), ('LeftArm', 'LeftShoulder', None, .28), ('LeftForeArm', 'LeftArm', None, .26), ('LeftHand', 'LeftForeArm', None, .09),
    ('RightShoulder', 'Spine2', None, .13), ('RightArm', 'RightShoulder', None, .28), ('RightForeArm', 'RightArm', None, .26), ('RightHand', 'RightForeArm', None, .09),
    ('LeftUpLeg', 'Hips', (.09, 0, 0), .44), ('LeftLeg', 'LeftUpLeg', None, .43), ('LeftFoot', 'LeftLeg', None, .15),
    ('RightUpLeg', 'Hips', (-.09, 0, 0), .44), ('RightLeg', 'RightUpLeg', None, .43), ('RightFoot', 'RightLeg', None, .15),
]
HIP_H = .95


def qmat(w, x, y, z):
    return np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
                     [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                     [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])


def pose(data, clip, f):
    c = data['clips'][clip]
    idx = {n: i for i, n in enumerate(data['bones'])}
    row = c['q'][f]
    hip = np.array([0, 0, HIP_H * (1 + c['dz'][f])])
    head, tail = {}, {}
    for n, p, at, ln in SK:
        full = 'mixamorig:' + n
        i = idx[full]
        R = qmat(*row[i * 4:i * 4 + 4])
        d = np.array(DIRS.get(full, UP))
        if p is None:
            h = hip
        elif at is not None:
            hi = idx['mixamorig:Hips'] * 4
            h = head['Hips'] + qmat(*row[hi:hi + 4]) @ np.array(at)
        else:
            h = tail[p]
        head[n], tail[n] = h, h + R @ d * ln
    return head, tail


def draw(data, clip, out, count=8):
    c = data['clips'][clip]
    n = c['n']
    frames = [int(round(i * (n - 1) / max(1, count - 1))) for i in range(count)]
    S, P = 150, 10
    im = Image.new('RGB', (count * S, 2 * S + 20), 'white')
    g = ImageDraw.Draw(im)
    g.text((4, 2 * S + 4), f'{clip}: {n} khung · hàng trên: trước mặt, hàng dưới: bên cạnh (mặt quay sang trái)', fill='black')
    for k, f in enumerate(frames):
        head, tail = pose(data, clip, f)
        for row, (a, b) in enumerate(((0, 2), (1, 2))):
            ox, oy = k * S + S / 2, row * S + S - P
            sc = (S - 2 * P) / 2.0
            g.rectangle([k * S, row * S, k * S + S - 1, row * S + S - 1], outline='#ddd')
            g.text((k * S + 3, row * S + 3), str(f), fill='#888')
            g.line([k * S + 5, oy, k * S + S - 5, oy], fill='#bbb')
            for nm, _, _, _ in SK:
                h, t = head[nm], tail[nm]
                sx = lambda v: ox + v[a] * sc
                col = '#c22' if nm.startswith('Left') else '#22c' if nm.startswith('Right') else '#222'
                g.line([sx(h), oy - h[b] * sc, sx(t), oy - t[b] * sc], fill=col, width=3)
    im.save(out)


if __name__ == '__main__':
    d = json.load(open(sys.argv[1]))
    draw(d, sys.argv[2], sys.argv[3], int(sys.argv[4]) if len(sys.argv) > 4 else 8)
