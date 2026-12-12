"""Thế giới chân thực hơn cho «Chiến tranh»: cây có thân, cành và lá từng chiếc; lều, công sự, pháo đài; xe, máy bay, tàu thuyền.

Nạp (exec) sau life-env.py trong cùng không gian tên của life-blender.py nên dùng được S, box, shape, paint, pbr, cloth_mat, trunk...
Các hàm cùng tên với life-env.py (tree, treeline, bush, a_tent, pine_proto, broad_proto) được ghi đè ở đây.
Không cần tải thêm gì: lá và cành thông được vẽ bằng numpy thành ảnh có kênh trong suốt ngay lúc chạy.
"""
import math, random
import numpy as np
import bmesh
from mathutils import Vector, Matrix, noise as _noise

HAVE_WORLD = True
_WI = {}     # ảnh lá đã vẽ
_WM = {}     # vật liệu đã tạo
_env_reset_old = env_reset


def GZ(x, y):
    return 0.


def env_reset():
    global GZ
    _env_reset_old()
    _WI.clear()
    _WM.clear()
    GZ = lambda x, y: 0.       # hàm độ cao mặt đất: địa hình có đồi đặt lại hàm này để cây/bụi đứng đúng trên sườn dốc


# ------------------------------------------------------------------------------------------------ vẽ ảnh lá bằng numpy
def _seg(img, p0, p1, w, col, soft=1.0):
    """Vẽ đoạn thẳng có độ dày w (điểm ảnh), khử răng cưa. img[hàng, cột, RGBA]; hàng 0 là đáy ảnh."""
    H, W = img.shape[:2]
    r = w / 2 + 2
    x0, x1 = int(max(0, min(p0[0], p1[0]) - r)), int(min(W, max(p0[0], p1[0]) + r + 1))
    y0, y1 = int(max(0, min(p0[1], p1[1]) - r)), int(min(H, max(p0[1], p1[1]) + r + 1))
    if x0 >= x1 or y0 >= y1:
        return
    ys, xs = np.mgrid[y0:y1, x0:x1].astype(np.float32)
    dx, dy = p1[0] - p0[0], p1[1] - p0[1]
    L2 = dx * dx + dy * dy + 1e-6
    t = np.clip(((xs - p0[0]) * dx + (ys - p0[1]) * dy) / L2, 0, 1)
    d = np.hypot(xs - (p0[0] + t * dx), ys - (p0[1] + t * dy))
    a = np.clip((w / 2 + .5 - d) / soft, 0, 1)
    sub = img[y0:y1, x0:x1]
    m = a[..., None]
    sub[..., :3] = sub[..., :3] * (1 - m) + np.array(col, np.float32) * m
    sub[..., 3] = np.maximum(sub[..., 3], a)


def _leaf(img, cx, cy, ang, a, b, col, rib=(.07, .16, .05)):
    """Một chiếc lá hình thoi nhọn hai đầu, có gân giữa. a nửa dài, b nửa rộng (điểm ảnh)."""
    H, W = img.shape[:2]
    R = int(max(a, b)) + 3
    x0, x1 = int(max(0, cx - R)), int(min(W, cx + R + 1))
    y0, y1 = int(max(0, cy - R)), int(min(H, cy + R + 1))
    if x0 >= x1 or y0 >= y1:
        return
    ys, xs = np.mgrid[y0:y1, x0:x1].astype(np.float32)
    dx, dy = xs - cx, ys - cy
    ca, sa = math.cos(ang), math.sin(ang)
    u = (dx * ca + dy * sa) / a
    v = (-dx * sa + dy * ca)
    lim = np.clip(1 - u * u, 0, 1) ** .62 * b
    edge = np.clip((lim - np.abs(v)) / 1.2, 0, 1) * (np.abs(u) <= 1)
    if edge.max() <= 0:
        return
    shade = (.82 + .30 * np.clip(v / (b + 1e-6), -1, 1) * .5 + .12 * (1 - np.abs(u)))[..., None]
    c = np.array(col, np.float32) * shade
    vein = (np.abs(v) < .9)[..., None] & (np.abs(u) < .92)[..., None]
    c = np.where(vein, np.array(rib, np.float32) * 1.6 + c * .35, c)
    sub = img[y0:y1, x0:x1]
    m = edge[..., None]
    sub[..., :3] = sub[..., :3] * (1 - m) + np.clip(c, 0, 1) * m
    sub[..., 3] = np.maximum(sub[..., 3], edge)


def _to_image(name, arr):
    H, W = arr.shape[:2]
    arr = np.clip(arr, 0, 1)
    rgb = arr[..., :3]
    a = arr[..., 3:4]
    arr = np.concatenate([rgb * 1.0, a], axis=2)
    im = bpy.data.images.new(name, W, H, alpha=True)
    im.colorspace_settings.name = 'sRGB'
    im.alpha_mode = 'STRAIGHT'
    im.pixels.foreach_set(arr.astype(np.float32).reshape(-1))
    im.update()
    im.pack()
    return im


def leaf_atlas(kind='broad'):
    """Ảnh chùm lá (broad), cành thông (fir) hoặc tán lá cọ/dương xỉ (frond) có kênh trong suốt."""
    if kind in _WI:
        return _WI[kind]
    r = random.Random({'broad': 11, 'fir': 23, 'frond': 37, 'maple': 41, 'grass': 53}[kind])
    if kind in ('broad', 'maple'):
        W = H = 512
        img = np.zeros((H, W, 4), np.float32)
        # nhánh con làm nền (cành nâu mảnh) rồi lá phủ dần từ tối ra sáng
        for k in range(7):
            ang = r.uniform(0, 6.283)
            ln = r.uniform(120, 230)
            _seg(img, (256, 256), (256 + math.cos(ang) * ln, 256 + math.sin(ang) * ln), 3.2, (.20, .14, .09))
        pal = [(.20, .38, .09), (.25, .45, .10), (.31, .52, .12), (.38, .58, .14), (.45, .64, .17), (.55, .70, .22)]
        order = []
        for i in range(150):
            ang = r.uniform(0, 6.283)
            rad = 235 * math.sqrt(r.random()) * (.95 if kind == 'broad' else .9)
            order.append((rad, ang))
        order.sort(key=lambda t: -t[0])    # lá ngoài rìa vẽ trước (nằm dưới), lá gần tâm phủ lên trên
        for rad, ang in order:
            cx, cy = 256 + math.cos(ang) * rad, 256 + math.sin(ang) * rad
            la = r.uniform(30, 44) if kind == 'broad' else r.uniform(34, 50)
            lb = la * (r.uniform(.40, .50) if kind == 'broad' else r.uniform(.62, .78))
            tone = pal[min(len(pal) - 1, int(r.random() ** 1.3 * len(pal)))]
            jit = r.uniform(.88, 1.10)
            col = tuple(min(1., c * jit) for c in tone)
            _leaf(img, cx, cy, ang + r.uniform(-.7, .7), la, lb, col)
        im = _to_image('muse_leaf_broad' if kind == 'broad' else 'muse_leaf_maple', img)
    elif kind == 'fir':
        W, H = 256, 512
        img = np.zeros((H, W, 4), np.float32)
        cx = W / 2
        _seg(img, (cx, 4), (cx, H - 14), 4.0, (.16, .11, .07))
        y = 12
        while y < H - 20:
            frac = y / H
            side_len = 78 * (1 - .78 * frac) + 8
            for sgn in (-1, 1):
                ang = r.uniform(.78, 1.12)      # tia bên chếch về phía ngọn
                ex = cx + sgn * math.sin(ang) * side_len
                ey = y + math.cos(ang) * side_len * .55
                _seg(img, (cx, y), (ex, ey), 2.4, (.14, .11, .07))
                nn = int(side_len / 5)
                for n in range(nn):
                    t = (n + 1) / (nn + 1)
                    px, py = cx + (ex - cx) * t, y + (ey - y) * t
                    nl = 15 + 10 * math.sin(t * 3.1) + r.uniform(-2, 2)
                    for s2 in (-1, 1):
                        a2 = r.uniform(.5, .95)
                        tone = r.uniform(.78, 1.12)
                        col = (.07 * tone, .21 * tone, .09 * tone) if r.random() < .75 else (.11 * tone, .28 * tone, .11 * tone)
                        _seg(img, (px, py), (px + s2 * math.sin(a2) * nl * .55, py + math.cos(a2) * nl), 2.0, col)
            y += 9
        for n in range(26):      # chùm kim ở ngọn
            a2 = r.uniform(-.5, .5)
            _seg(img, (cx, H - 40), (cx + math.sin(a2) * 18, H - 40 + math.cos(a2) * 26), 2.0, (.10, .27, .11))
        im = _to_image('muse_leaf_fir', img)
    elif kind == 'grass':      # túm cỏ: nhiều lá cỏ mảnh cong, gốc sẫm ngọn sáng
        W, H = 256, 256
        img = np.zeros((H, W, 4), np.float32)
        blades = []
        for i in range(52):
            x0 = W / 2 + r.gauss(0, 34)
            hh = r.uniform(.45, .98) * (H - 10) * (1 - .35 * abs(x0 - W / 2) / 110)
            lean = r.gauss(0, .32) + (x0 - W / 2) / 260.
            blades.append((hh, x0, lean, r.uniform(.8, 1.15)))
        blades.sort(key=lambda b: b[0])
        for hh, x0, lean, tone in blades:
            px, py = x0, 3.
            n = 7
            for k in range(1, n + 1):
                t = k / n
                nx = x0 + lean * hh * t * t * 1.15 + math.sin(t * 2.2 + x0) * 2.0
                ny = 3 + hh * t
                w = 5.2 * (1 - t) ** .8 + .8
                shade = .55 + .55 * t
                col = (.17 * tone * shade + .08 * t, .33 * tone * shade + .12 * t, .08 * tone * shade)
                _seg(img, (px, py), (nx, ny), w, col)
                px, py = nx, ny
        im = _to_image('muse_leaf_grass', img)
    else:      # frond: lá dài kép (dương xỉ, chuối, cọ) — trục đứng, lá chét hai bên
        W, H = 256, 512
        img = np.zeros((H, W, 4), np.float32)
        cx = W / 2
        _seg(img, (cx, 4), (cx, H - 12), 3.6, (.20, .30, .10))
        y = 24
        while y < H - 20:
            frac = y / H
            ln = 108 * (1 - frac) ** .6 + 14
            for sgn in (-1, 1):
                ang = .95 + .2 * frac
                ex, ey = cx + sgn * math.sin(ang) * ln, y + math.cos(ang) * ln * .8
                tone = r.uniform(.85, 1.1)
                _leaf(img, (cx + ex) / 2, (y + ey) / 2, math.atan2(ey - y, ex - cx), ln / 2 + 2, 9 + 4 * (1 - frac), (.16 * tone, .36 * tone, .10 * tone))
            y += 17
        im = _to_image('muse_leaf_frond', img)
    _WI[kind] = im
    return im


# màu lá theo mùa: (dịch sắc 0.5 = giữ nguyên, độ bão hoà, độ sáng) — lá xanh trong ảnh được xoay sắc sang vàng, cam, đỏ
SEASON_HSV = {'spring': (.465, 1.05, 1.22), 'autumn_y': (.395, 1.30, 1.18), 'autumn_o': (.325, 1.40, 1.10), 'autumn_r': (.275, 1.45, .98),
              'dry': (.445, .62, .96), 'lush': (.505, 1.15, .90), 'straw': (.355, .52, 1.12)}


def foliage_mat(kind='broad', tint='FFFFFF', rough=.62, gain=1.0, season=None):
    """Vật liệu lá: ảnh lá nhân màu riêng từng cây (tint) + độ trong của lá khi sáng ngược."""
    key = (kind, tint, gain, season)
    if key in _WM:
        return _WM[key]
    m = bpy.data.materials.new('foliage ' + kind + ' ' + tint + (' ' + season if season else ''))
    m.use_nodes = True
    for a in ('surface_render_method',):
        if hasattr(m, a):
            try:
                setattr(m, a, 'DITHERED')
            except Exception:
                pass
    if hasattr(m, 'blend_method'):
        try:
            m.blend_method = 'HASHED'
        except Exception:
            pass
    nt = m.node_tree
    b = nt.nodes['Principled BSDF']
    ti = nt.nodes.new('ShaderNodeTexImage')
    ti.image = leaf_atlas(kind)
    ti.interpolation = 'Linear'
    ti.extension = 'CLIP'
    mx = nt.nodes.new('ShaderNodeMixRGB')
    mx.blend_type = 'MULTIPLY'
    mx.inputs['Fac'].default_value = 1.
    c = _rgb(tint)
    mx.inputs['Color2'].default_value = (min(1., c[0] * gain), min(1., c[1] * gain), min(1., c[2] * gain), 1)
    nt.links.new(ti.outputs['Color'], mx.inputs['Color1'])
    cur = mx.outputs['Color']
    if season in SEASON_HSV:
        hs = nt.nodes.new('ShaderNodeHueSaturation')
        hs.inputs['Hue'].default_value, hs.inputs['Saturation'].default_value, hs.inputs['Value'].default_value = SEASON_HSV[season]
        nt.links.new(cur, hs.inputs['Color'])
        cur = hs.outputs['Color']
    # lá thật không đồng màu: từng chùm lệch sắc/độ sáng (nhiễu theo toạ độ vật), phần thấp và trong tán tối hơn
    tcn = nt.nodes.new('ShaderNodeTexCoord')
    nzf = nt.nodes.new('ShaderNodeTexNoise')
    nzf.inputs['Scale'].default_value = 1.7
    nzf.inputs['Detail'].default_value = 3.
    nt.links.new(tcn.outputs['Object'], nzf.inputs['Vector'])
    hv = nt.nodes.new('ShaderNodeHueSaturation')
    hr = nt.nodes.new('ShaderNodeMapRange')                      # lệch sắc nhẹ hai phía (±~15 độ)
    hr.inputs['From Min'].default_value = .3
    hr.inputs['From Max'].default_value = .7
    hr.inputs['To Min'].default_value = .455
    hr.inputs['To Max'].default_value = .545
    hr.clamp = True
    nt.links.new(nzf.outputs['Fac'], hr.inputs['Value'])
    nt.links.new(hr.outputs['Result'], hv.inputs['Hue'])
    hv.inputs['Saturation'].default_value = 1.05
    nt.links.new(cur, hv.inputs['Color'])
    vr = nt.nodes.new('ShaderNodeMapRange')
    vr.inputs['From Min'].default_value = .3
    vr.inputs['From Max'].default_value = .7
    vr.inputs['To Min'].default_value = .62
    vr.inputs['To Max'].default_value = 1.22
    nt.links.new(nzf.outputs['Fac'], vr.inputs['Value'])
    sz = nt.nodes.new('ShaderNodeSeparateXYZ')
    nt.links.new(tcn.outputs['Object'], sz.inputs['Vector'])
    zr = nt.nodes.new('ShaderNodeMapRange')
    zr.inputs['From Min'].default_value = 1.2
    zr.inputs['From Max'].default_value = 7.
    zr.inputs['To Min'].default_value = .62
    zr.inputs['To Max'].default_value = 1.
    zr.clamp = True
    nt.links.new(sz.outputs['Z'], zr.inputs['Value'])
    vm = nt.nodes.new('ShaderNodeMath')
    vm.operation = 'MULTIPLY'
    nt.links.new(vr.outputs['Result'], vm.inputs[0])
    nt.links.new(zr.outputs['Result'], vm.inputs[1])
    cm = nt.nodes.new('ShaderNodeMixRGB')
    cm.blend_type = 'MULTIPLY'
    cm.inputs['Fac'].default_value = 1.
    nt.links.new(hv.outputs['Color'], cm.inputs['Color1'])
    nt.links.new(vm.outputs[0], cm.inputs['Color2'])
    nt.links.new(cm.outputs['Color'], b.inputs['Base Color'])
    nt.links.new(ti.outputs['Alpha'], b.inputs['Alpha'])
    b.inputs['Roughness'].default_value = rough
    for k in ('Specular IOR Level', 'Specular'):
        if k in b.inputs:
            b.inputs[k].default_value = .18
    for k, v in (('Subsurface Weight', .18), ('Transmission Weight', .0)):
        if k in b.inputs:
            try:
                b.inputs[k].default_value = v
            except Exception:
                pass
    _WM[key] = m
    return m


# ------------------------------------------------------------------------------------------------ hình học: ống (thân, cành) và tấm lá
def _frames(pts):
    """Khung cuốn dọc đường gấp khúc: trả về (tiếp tuyến, trục1, trục2) cho từng điểm."""
    n = len(pts)
    tans = []
    for i in range(n):
        a = pts[max(0, i - 1)]
        b = pts[min(n - 1, i + 1)]
        t = (b - a)
        t = t.normalized() if t.length > 1e-9 else Vector((0, 0, 1))
        tans.append(t)
    ref = Vector((1, 0, 0)) if abs(tans[0].x) < .9 else Vector((0, 1, 0))
    u = tans[0].cross(ref).normalized()
    out = []
    for t in tans:
        u = (u - t * u.dot(t))
        u = u.normalized() if u.length > 1e-9 else t.orthogonal().normalized()
        v = t.cross(u).normalized()
        out.append((t, u, v))
    return out


def tube(bm, pts, radii, seg=7, cap=True):
    """Ống liền khối đi qua pts với bán kính radii (đổi dần), để thân và cành không bị gãy khúc."""
    pts = [Vector(p) for p in pts]
    fr = _frames(pts)
    rings = []
    for p, r, (t, u, v) in zip(pts, radii, fr):
        ring = []
        for k in range(seg):
            a = 6.2831853 * k / seg
            ring.append(bm.verts.new(p + (u * math.cos(a) + v * math.sin(a)) * r))
        rings.append(ring)
    for i in range(len(rings) - 1):
        for k in range(seg):
            k2 = (k + 1) % seg
            try:
                bm.faces.new((rings[i][k], rings[i][k2], rings[i + 1][k2], rings[i + 1][k]))
            except ValueError:
                pass
    if cap:
        try:
            bm.faces.new(rings[-1][::-1])
        except ValueError:
            pass
    return rings


def card(bm, uvl, c, ax_u, ax_v, w, h, bend=.0, rot=0., sag=0., nu=2, nv=2, flip=False):
    """Tấm lá: lưới nu×nv ô, uốn cong theo bend (phình giữa) và sag (rủ ngọn). ax_u, ax_v là hai trục của tấm."""
    c = Vector(c)
    u = Vector(ax_u).normalized()
    v = Vector(ax_v).normalized()
    if rot:
        cr, sr = math.cos(rot), math.sin(rot)
        u, v = u * cr + v * sr, v * cr - u * sr
    n = u.cross(v).normalized()
    verts = []
    for j in range(nv + 1):
        row = []
        for i in range(nu + 1):
            s, t = i / nu, j / nv
            p = c + u * ((s - .5) * w) + v * ((t - .5) * h) + n * (bend * (1 - (2 * s - 1) ** 2) + 0.) + Vector((0, 0, -sag * t * t * h))
            row.append((bm.verts.new(p), s, t))
        verts.append(row)
    for j in range(nv):
        for i in range(nu):
            a, b2, c2, d = verts[j][i], verts[j][i + 1], verts[j + 1][i + 1], verts[j + 1][i]
            try:
                f = bm.faces.new((a[0], b2[0], c2[0], d[0]))
            except ValueError:
                continue
            for lp, (vv, s, t) in zip(f.loops, (a, b2, c2, d)):
                lp[uvl].uv = (s, t)


def _obj_from(bm, name, mats, loc=(0, 0, 0), smooth_=True):
    bm.normal_update()
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for m in mats:
        me.materials.append(m)
    if smooth_:
        for p in me.polygons:
            p.use_smooth = True
    o = bpy.data.objects.new(name, me)
    o.location = loc
    S.collection.objects.link(o)
    return o


def _tint_of(rng, base, spread=.18):
    c = _rgb(base)
    k = 1 + rng.uniform(-spread, spread)
    t = rng.uniform(-spread, spread) * .6
    r, g, b = min(1., max(0., c[0] * k + t * .4)), min(1., max(0., c[1] * k + t * .15)), min(1., max(0., c[2] * k - t * .3))
    return '%02X%02X%02X' % tuple(int(max(0., min(1., v)) ** (1 / 2.2) * 255) for v in (r, g, b))


# ------------------------------------------------------------------------------------------------ cây thật
TREE_SP = {   # loài cây lá rộng: hệ số cho thân, cành và tán (mặc định = cây lá rộng chung)
    'broad': {},
    'oak': dict(trunk=(.26, .34), r0=1.55, nb=(6, 8), el=(.30, .70), Lb=(.40, .52), size=(.21, .26), jit=(-.06, .16), sub=(.58, .78)),
    'poplar': dict(trunk=(.20, .28), r0=.75, nb=(8, 10), el=(.95, 1.30), Lb=(.20, .28), size=(.17, .21), jit=(-.02, .22), sub=(.50, .66)),
    'willow': dict(trunk=(.24, .32), r0=1.25, nb=(6, 8), el=(.25, .75), Lb=(.38, .50), size=(.15, .19), jit=(-.55, -.12), sub=(.60, .80)),
    'birch': dict(trunk=(.50, .62), r0=.62, nb=(4, 6), el=(.60, 1.10), Lb=(.22, .30), size=(.15, .19), jit=(-.12, .14), sub=(.50, .66)),
    'fruit': dict(trunk=(.24, .32), r0=1.0, nb=(5, 7), el=(.35, .80), Lb=(.38, .48), size=(.22, .28), jit=(-.08, .16), sub=(.55, .72)),
    'jungle': dict(trunk=(.58, .72), r0=1.05, nb=(5, 7), el=(.20, .55), Lb=(.22, .30), size=(.17, .22), jit=(-.12, .12), sub=(.52, .70)),
}


def _broad_tree_bm(h, rng, crown_card, sp=None, bare=False):
    """Thân + cành đệ quy + chùm lá. Trả về (bmesh thân, bmesh lá) quanh gốc (0,0,0)."""
    bw, bl = bmesh.new(), bmesh.new()
    uvl = bl.loops.layers.uv.new()
    sp = TREE_SP.get(sp, {}) if isinstance(sp, str) or sp is None else sp
    r0 = (h * .030 + .08) * sp.get('r0', 1.)
    lean = Vector((rng.uniform(-.06, .06), rng.uniform(-.06, .06), 0))
    nT = 6
    ht = h * rng.uniform(*sp.get('trunk', (.34, .46)))
    pts = [Vector((lean.x * (ht * i / nT) * 1.5, lean.y * (ht * i / nT) * 1.5, ht * i / nT)) for i in range(nT + 1)]
    for p in pts[1:]:
        p.x += rng.uniform(-.05, .05)
        p.y += rng.uniform(-.05, .05)
    rad = [r0 * (1.75 if i == 0 else 1.25 if i == 1 else 1.0) * (1 - .38 * i / nT) for i in range(nT + 1)]
    tube(bw, pts, rad, 9, cap=False)
    top = pts[-1]
    st = {'cards': 0, 'budget': 0 if bare else int(h * 90 + 120)}
    size = h * rng.uniform(*sp.get('size', (.20, .25)))
    jit = sp.get('jit', (-.10, .20))
    sub = sp.get('sub', (.52, .72))

    def leaves(p, d, scale=1.):
        k = rng.choice((3, 4, 4, 5))
        for _ in range(k):
            if st['cards'] >= st['budget']:
                return
            n = (d + Vector((rng.uniform(-.7, .7), rng.uniform(-.7, .7), rng.uniform(-.2, .9)))).normalized()
            ref = Vector((0, 0, 1)) if abs(n.z) < .9 else Vector((1, 0, 0))
            au = n.cross(ref).normalized()
            av = n.cross(au).normalized()
            ctr = p + n * size * .22 + Vector((rng.uniform(-.2, .2), rng.uniform(-.2, .2), rng.uniform(-.1, .2))) * size
            card(bl, uvl, ctr, au, av, size * scale * rng.uniform(.85, 1.2), size * scale * rng.uniform(.85, 1.2), rng.uniform(.0, .06) * size, rng.uniform(0, 6.28), 0., 2, 2)
            st['cards'] += 1

    def branch(p, d, L, r, depth):
        n = 4
        pp = [Vector(p)]
        dd = Vector(d)
        for i in range(n):
            dd = (dd + Vector((rng.uniform(-.28, .28), rng.uniform(-.28, .28), rng.uniform(*jit)))).normalized()
            pp.append(pp[-1] + dd * (L / n))
        rr = [r * (1 - .72 * i / n) for i in range(n + 1)]
        tube(bw, pp, rr, 6 if depth > 0 else 5, cap=False)
        if depth == 0 or r < .014:
            leaves(pp[-1], dd, 1.05)
            leaves(pp[-2], dd, .95)
            leaves(pp[-3], dd, .85)
            return
        if depth == 1:
            leaves(pp[2], dd, .8)
        # cành con ở giữa và ngọn
        for t in (.45, .72, 1.0):
            idx = max(1, min(n, int(round(t * n))))
            base = pp[idx]
            for _ in range(rng.choice((1, 2)) if t < 1 else 2):
                a = Vector((rng.uniform(-1, 1), rng.uniform(-1, 1), rng.uniform(-.1, .55)))
                nd = (dd * .7 + a.normalized() * .8).normalized()
                branch(base, nd, L * rng.uniform(*sub), r * rng.uniform(.45, .62), depth - 1)
        leaves(pp[-1], dd, .9)

    nb = rng.randint(*sp.get('nb', (5, 7)))
    a0 = rng.uniform(0, 6.28)
    Lb = h * rng.uniform(*sp.get('Lb', (.30, .40)))
    for i in range(nb):
        a = a0 + i * 6.283 / nb + rng.uniform(-.35, .35)
        el = rng.uniform(*sp.get('el', (.45, .95)))       # độ vươn lên so với phương ngang
        d = Vector((math.cos(a) * math.cos(el * .9), math.sin(a) * math.cos(el * .9), math.sin(el * .9) + .25)).normalized()
        zb = top.z - rng.uniform(0, h * .10)
        branch(Vector((top.x, top.y, zb)), d, Lb * rng.uniform(.8, 1.15), r0 * rng.uniform(.34, .46), 3)
    leaves(top + Vector((0, 0, h * .06)), Vector((0, 0, 1)), 1.2)
    return bw, bl


def _pine_tree_bm(h, rng):
    bw, bl = bmesh.new(), bmesh.new()
    uvl = bl.loops.layers.uv.new()
    r0 = h * .022 + .06
    nT = 8
    lean = Vector((rng.uniform(-.03, .03), rng.uniform(-.03, .03), 0))
    pts = [Vector((lean.x * h * (i / nT) ** 2, lean.y * h * (i / nT) ** 2, h * .97 * i / nT)) for i in range(nT + 1)]
    rad = [r0 * (1.5 if i == 0 else 1.0) * (1 - .90 * (i / nT) ** .9) + .004 for i in range(nT + 1)]
    tube(bw, pts, rad, 8, cap=False)

    def at(z):
        f = max(0., min(1., z / (h * .97)))
        i = min(nT - 1, int(f * nT))
        t = f * nT - i
        return pts[i].lerp(pts[i + 1], t)

    nw = max(7, int(h * 1.5))
    z0 = h * rng.uniform(.14, .22)
    for w in range(nw):
        f = w / (nw - 1)
        z = z0 + (h * .96 - z0) * f
        nb = rng.randint(5, 7) if f < .75 else rng.randint(3, 5)
        a0 = rng.uniform(0, 6.28)
        Lb = (h * .36) * (1 - f) ** .85 + h * .045
        for i in range(nb):
            a = a0 + i * 6.283 / nb + rng.uniform(-.25, .25)
            p = at(z + rng.uniform(-.05, .05) * h)
            droop = rng.uniform(.10, .38) * (1 - .5 * f)
            d = Vector((math.cos(a), math.sin(a), -droop)).normalized()
            Ls = Lb * rng.uniform(.82, 1.15)
            tip = p + d * Ls
            # thân cành mảnh
            tube(bw, [p, p.lerp(tip, .5) + Vector((0, 0, Ls * .03)), tip], [r0 * .26 * (1 - f * .5), r0 * .16, r0 * .05], 5, cap=False)
            ax_v = d
            ax_u = Vector((-math.sin(a), math.cos(a), 0))
            wd = Ls * rng.uniform(.62, .80)
            for off, sc, tw in ((0, 1., 0.), (.04, .92, .35)):
                ctr = p + d * (Ls * .5) + Vector((0, 0, off * Ls))
                card(bl, uvl, ctr, ax_u, ax_v, wd * sc, Ls * 1.0 * sc, Ls * .05, tw, droop * .4, 2, 4)
    # ngọn
    card(bl, uvl, Vector((pts[-1].x, pts[-1].y, h * .93)), Vector((1, 0, 0)), Vector((0, 0, 1)), h * .09, h * .17, 0, 0, 0, 1, 2)
    card(bl, uvl, Vector((pts[-1].x, pts[-1].y, h * .93)), Vector((0, 1, 0)), Vector((0, 0, 1)), h * .09, h * .17, 0, 0, 0, 1, 2)
    return bw, bl


TREE_SEASON = [None]      # mùa của cảnh hiện tại: None (mùa hè), 'spring', 'autumn_y|o|r', 'dry', 'lush'; war_env đặt lại cho từng cảnh
BROAD_KINDS = ('broad', 'oak', 'poplar', 'willow', 'birch', 'fruit', 'jungle')
_BARK_SP = {   # loài → (ảnh vỏ, tỉ lệ lặp, màu pha, độ pha)
    'oak': ('bark_brown_02', 1.0, '4A3F34', .35), 'poplar': ('bark_brown_02', 1.3, '8A7F70', .30), 'willow': ('bark_brown_02', 1.2, '5A5446', .30),
    'birch': ('bark_brown_02', 1.6, 'E4E0D6', .86), 'fruit': ('bark_brown_02', 1.3, '6B5846', .25), 'jungle': ('bark_brown_02', .9, '7A6F5C', .35),
}
_LEAF_SP = {   # loài → danh sách màu nền lá (nhân với ảnh lá)
    'oak': ('E6F2C8', 'F0F8D4', 'D8EAC0'), 'poplar': ('F2FFC8', 'EAF8BE', 'F8FFD0'), 'willow': ('F6FFC4', 'EEFAB8', 'FAFFD0'), 'birch': ('FFFFD2', 'F8FFC8', 'F2FFC0'),
    'fruit': ('C8E4A8', 'BFDFA0', 'D2EAB0'), 'jungle': ('C8E8B8', 'BCDDAA', 'D4F0C4'),
}


def tree(x, y, h, rng, kind='broad', bark=None, leaf=None):
    """Cây thật: thân thon có gốc nở, cành chia nhánh, lá là các tấm ảnh lá có kênh trong suốt (không còn khối cầu bông).
    Loài: broad (chung), oak (sồi tán rộng), poplar (dương tán thon cao), willow (liễu rủ), birch (bạch dương vỏ trắng), fruit (cây ăn quả có quả), jungle (cây rừng nhiệt đới cao tán ô);
    pine (thông). Mùa lấy từ TREE_SEASON (lá đổi sắc, mùa đông trụi lá)."""
    season = TREE_SEASON[0]
    fruit_bm = None
    if kind in BROAD_KINDS:
        if kind != 'broad':
            nm, tile, tcol, amt = _BARK_SP[kind]
            bark = pbr(nm, tile, tint=tcol, amt=amt, antitile=False, bump=.6, vary=.15)
        elif bark is None:
            bark = pbr('bark_brown_02', 1.2, antitile=False, bump=.6, vary=.15)
        base = rng.choice(_LEAF_SP.get(kind, ('FFFFFF', 'F2FFDD', 'E4F5C0', 'FFF0B8', 'D8F0D0', 'F4FFC8')))
        bare = season == 'winter'
        bw, bl = _broad_tree_bm(h, rng, None, kind if kind != 'broad' else None, bare=bare)
        ssn = season if season in SEASON_HSV else None
        if ssn and ssn.startswith('autumn') and kind in ('jungle',):
            ssn = None
        lm = foliage_mat('broad', _tint_of(rng, base, .10), gain=1.0, season=ssn)
        if kind == 'fruit' and not bare:                         # quả / hoa nhỏ rải trong tán
            fruit_bm = bmesh.new()
            col = rng.choice(('D8452A', 'E8A02A', 'D86A2A', 'F2E2E8'))
            n_fr = rng.randint(14, 30)
            for _ in range(n_fr):
                a, rr, zz2 = rng.uniform(0, 6.28), rng.uniform(.25, 1.) * h * .28, h * rng.uniform(.40, .78)
                bmesh.ops.create_uvsphere(fruit_bm, u_segments=6, v_segments=4, radius=h * .014 + .03, matrix=Matrix.Translation((math.cos(a) * rr, math.sin(a) * rr, zz2)))
            fm = wmat('fruit' + col, col, .5)
    else:
        if bark is None:
            bark = pbr('bark_brown_02', 1.2, antitile=False, bump=.6, vary=.15)
        base = rng.choice(('FFFFFF', 'E8F6EC', 'F2FFE0', 'DCEBE0'))
        bw, bl = _pine_tree_bm(h, rng)
        lm = foliage_mat('fir', _tint_of(rng, base, .10), gain=1.0)
    zz = GZ(x, y) - .05
    ow = _obj_from(bw, 'Trunk', [bark], (x, y, zz))
    ol = _obj_from(bl, 'Foliage', [lm], (x, y, zz))
    rz = rng.uniform(0, 6.28)
    ow.rotation_euler.z = ol.rotation_euler.z = rz
    ol.visible_shadow = True
    if fruit_bm is not None:
        of = _obj_from(fruit_bm, 'Fruit', [fm], (x, y, zz))
        of.rotation_euler.z = rz
        of.visible_shadow = False
    return ow


def treeline(rng, y, h0, h1, n, x0, x1, bark, leaf, kind='broad'):
    """Hàng cây: pha loài (rộng/thông), cao thấp khác nhau, có cây nhỏ xen giữa, không đều tăm tắp."""
    for i in range(n):
        k = kind if rng.random() < .62 else ('pine' if kind == 'broad' else 'broad')
        if k == 'broad':
            k = _temperate(rng)
        hh = rng.uniform(h0, h1) * (rng.uniform(.55, .8) if rng.random() < .2 else 1.)
        tree(rng.uniform(x0, x1), y + rng.uniform(-3.5, 3.5) + (i % 3) * 1.1, hh, rng, k, bark, leaf)


def grass_clump(x, y, s=1., rng=None):
    """Bụi cỏ cao: nhiều tấm ảnh cỏ (lá cỏ mảnh cong có kênh trong suốt) đan chéo, không phải khối xanh."""
    rng = rng or random.Random(int(abs(x * 977 + y * 131 + s * 17) * 1000) % 99991)
    bl = bmesh.new()
    uvl = bl.loops.layers.uv.new()
    n = rng.randint(7, 10)
    a0 = rng.uniform(0, 3.14)
    for i in range(n):
        a = a0 + i * 3.14159 / n + rng.uniform(-.15, .15)
        r = rng.uniform(0, .28) * s
        w = s * rng.uniform(.75, 1.2)
        h = s * rng.uniform(.55, .95)
        card(bl, uvl, (math.cos(a + 1.3) * r, math.sin(a + 1.3) * r, h * .46 - .03), (math.cos(a), math.sin(a), 0), (0, 0, 1), w, h, 0., 0., .12 * h, 1, 2)
    tint = rng.choice(('FFFFFF', 'F2FFD8', 'E6F6C0', 'F6F0C0'))
    o = _obj_from(bl, 'GrassClump', [foliage_mat('grass', _tint_of(rng, tint, .08), rough=.8, season=('straw' if TREE_SEASON[0] == 'winter' else None))], (x, y, GZ(x, y)))
    o.rotation_euler.z = rng.uniform(0, 6.28)
    o.visible_shadow = False
    return o


def bush(x, y, s=1., fern=False):
    """Bụi cây / dương xỉ bằng tấm lá ảnh thật. Bụi cây: nhiều cành gỗ mảnh cong toả ra, mỗi cành mang vài tấm lá nhỏ thưa (nhìn thấy khoảng hở và cành),
    không còn là một cục xanh đặc; một phần bụi nhỏ được thay bằng bụi cỏ cao."""
    rng = random.Random(int(abs(x * 977 + y * 131 + s * 17) * 1000) % 99991)
    if not fern and s < 1.25 and rng.random() < .42:
        return grass_clump(x, y, s * rng.uniform(.9, 1.3), rng)
    bl = bmesh.new()
    uvl = bl.loops.layers.uv.new()
    if fern:
        for i in range(rng.randint(9, 13)):
            a = rng.uniform(0, 6.28)
            el = rng.uniform(.30, .80)
            d = Vector((math.cos(a) * math.cos(el), math.sin(a) * math.cos(el), math.sin(el)))
            L = s * rng.uniform(.75, 1.25)
            ctr = d * L * .5 + Vector((0, 0, .05))
            card(bl, uvl, ctr, Vector((-math.sin(a), math.cos(a), 0)), d, L * .42, L, L * .05, 0, .5, 2, 4)
        lm = foliage_mat('frond', _tint_of(rng, rng.choice(('F0FFE0', 'E4F6D0', 'F6FFD8')), .12), gain=1.0)
        o = _obj_from(bl, 'Fern', [lm], (x, y, GZ(x, y)))
        o.rotation_euler.z = rng.uniform(0, 6.28)
        o.visible_shadow = True
        return o
    bw = bmesh.new()
    for i in range(rng.randint(8, 12)):                          # cành
        a = rng.uniform(0, 6.28)
        el = rng.uniform(.45, 1.1)
        L = s * rng.uniform(.55, 1.0)
        d = Vector((math.cos(a) * math.cos(el * .8), math.sin(a) * math.cos(el * .8), math.sin(el * .8)))
        p0 = Vector((math.cos(a) * .04 * s, math.sin(a) * .04 * s, 0.))
        pm = p0 + d * L * .5 + Vector((0, 0, .06 * L))
        p1 = p0 + d * L + Vector((0, 0, -.03 * L))
        tube(bw, [p0, pm, p1], [.016 * s + .004, .010 * s + .003, .004], 5, cap=False)
        for t in (.5, .75, 1.0):                                  # lá mọc dọc cành, mỗi cụm nhỏ
            pc = p0 + (p1 - p0) * t
            for _ in range(2 if t < 1. else 3):
                n = (d + Vector((rng.uniform(-.9, .9), rng.uniform(-.9, .9), rng.uniform(-.2, .9)))).normalized()
                ref = Vector((0, 0, 1)) if abs(n.z) < .9 else Vector((1, 0, 0))
                au = n.cross(ref).normalized()
                av = n.cross(au).normalized()
                sz = s * rng.uniform(.30, .46)
                card(bl, uvl, pc + n * sz * .25, au, av, sz, sz * rng.uniform(.85, 1.15), .025 * s, rng.uniform(0, 6.28), .02, 2, 2)
    lm = foliage_mat('broad', _tint_of(rng, rng.choice(('FFFFFF', 'F0F8D0', 'E8F0C0', 'DDF2D0', 'C8E4B0')), .12), gain=1.0)
    ow = _obj_from(bw, 'BushStems', [wmat('twig', '4A3A2A', .9)], (x, y, GZ(x, y)))
    o = _obj_from(bl, 'Bush', [lm], (x, y, GZ(x, y)))
    rz = rng.uniform(0, 6.28)
    ow.rotation_euler.z = o.rotation_euler.z = rz
    o.visible_shadow = True
    ow.visible_shadow = False
    return o


# ------------------------------------------------------------------------------------------------ cây ở xa (đồi, rặng): hình khối đủ biến dạng để không thấy hình nón/cầu đồ chơi
def pine_proto():
    if 'p' in _PINE:
        return _PINE['p']
    r = random.Random(5)
    bm = bmesh.new()
    for k in range(9):
        f = k / 8
        rad = (1.0 - .86 * f) * r.uniform(.82, 1.12)
        z = .5 + 4.4 * f
        bmesh.ops.create_cone(bm, cap_ends=True, segments=9, radius1=rad, radius2=rad * .12, depth=1.45 - .5 * f, matrix=Matrix.Translation((r.uniform(-.06, .06), r.uniform(-.06, .06), z + .35)))
    for v in bm.verts:
        v.co.x *= 1 + .22 * _noise.noise(v.co * 2.3)
        v.co.y *= 1 + .22 * _noise.noise(v.co * 2.3 + Vector((9, 0, 0)))
    me = bpy.data.meshes.new('PineFar')
    bm.to_mesh(me)
    bm.free()
    _PINE['p'] = me
    return me


def broad_proto():
    if 'b' in _PINE:
        return _PINE['b']
    r = random.Random(8)
    bm = bmesh.new()
    for (x, y, z, rad) in ((0, 0, 1.9, 1.05), (.8, .2, 1.6, .8), (-.75, -.15, 1.55, .85), (.15, .5, 2.5, .8), (-.3, -.4, 2.35, .75), (.55, -.35, 2.2, .7), (0, 0, 3.0, .55)):
        bmesh.ops.create_icosphere(bm, subdivisions=2, radius=rad, matrix=Matrix.Translation((x, y, z)))
    for v in bm.verts:
        n = _noise.fractal(v.co * 2.6, .9, 2., 3)
        v.co *= 1 + .26 * n
    bmesh.ops.create_cone(bm, cap_ends=False, segments=6, radius1=.12, radius2=.07, depth=1.6, matrix=Matrix.Translation((0, 0, .8)))
    me = bpy.data.meshes.new('BroadFar')
    bm.to_mesh(me)
    bm.free()
    for p in me.polygons:
        p.use_smooth = True
    _PINE['b'] = me
    return me


# ================================================================================================ bộ dựng khối + vật liệu dùng chung
_BX = {}


def wmat(name, hexcol, rough=.7, metal=0., spec=.35):
    key = (name, hexcol, rough, metal)
    if key in _WM:
        return _WM[key]
    m = bpy.data.materials.new('w_' + name)
    m.use_nodes = True
    b = m.node_tree.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = _rgb(hexcol)
    b.inputs['Roughness'].default_value = rough
    b.inputs['Metallic'].default_value = metal
    for k in ('Specular IOR Level', 'Specular'):
        if k in b.inputs:
            b.inputs[k].default_value = spec
    _WM[key] = m
    return m


class MB:
    """Gom nhiều khối vào một vật: hộp, ống, nón, cầu, lăng trụ đùn, lofting. Mỗi khối gắn chỉ số vật liệu."""

    def __init__(s):
        s.bm = bmesh.new()
        s.mats = []

    def mi(s, m):
        if isinstance(m, int):
            return m
        if m not in s.mats:
            s.mats.append(m)
        return s.mats.index(m)

    def _tag(s, res, mi):
        for v in res.get('verts', []):
            for f in v.link_faces:
                f.material_index = mi

    def box(s, c, sz, m=0, rot=(0, 0, 0), bevel=0.):
        M = Matrix.Translation(c) @ Euler(rot).to_matrix().to_4x4() @ Matrix.Diagonal((sz[0], sz[1], sz[2], 1.))
        r = bmesh.ops.create_cube(s.bm, size=1., matrix=M)
        s._tag(r, s.mi(m))

    def cyl(s, p0, p1, r0, r1=None, m=0, seg=12, cap=True):
        p0, p1 = Vector(p0), Vector(p1)
        d = p1 - p0
        if d.length < 1e-6:
            return
        rot = d.to_track_quat('Z', 'Y').to_matrix().to_4x4()
        r = bmesh.ops.create_cone(s.bm, cap_ends=cap, segments=seg, radius1=r0, radius2=r0 if r1 is None else r1, depth=d.length, matrix=Matrix.Translation((p0 + p1) / 2) @ rot)
        s._tag(r, s.mi(m))

    def sph(s, c, r, m=0, seg=12, sc=(1., 1., 1.)):
        M = Matrix.Translation(c) @ Matrix.Diagonal((sc[0], sc[1], sc[2], 1.))
        res = bmesh.ops.create_uvsphere(s.bm, u_segments=seg, v_segments=max(4, seg // 2), radius=r, matrix=M)
        s._tag(res, s.mi(m))

    def poly(s, pts, m=0):
        vs = [s.bm.verts.new(p) for p in pts]
        try:
            f = s.bm.faces.new(vs)
            f.material_index = s.mi(m)
        except ValueError:
            pass

    def quad(s, a, b, c, d, m=0):
        s.poly([a, b, c, d], m)

    def prism(s, prof, y0, y1, m=0):
        """Lăng trụ: mặt cắt prof [(x,z)] đùn dọc trục y từ y0 đến y1."""
        n = len(prof)
        A = [s.bm.verts.new((x, y0, z)) for x, z in prof]
        B = [s.bm.verts.new((x, y1, z)) for x, z in prof]
        mi = s.mi(m)
        for i in range(n):
            j = (i + 1) % n
            try:
                f = s.bm.faces.new((A[i], A[j], B[j], B[i]))
                f.material_index = mi
            except ValueError:
                pass
        for ring in (A[::-1], B):
            try:
                f = s.bm.faces.new(ring)
                f.material_index = mi
            except ValueError:
                pass

    def loft(s, secs, m=0, close_ends=True):
        """Thân tàu/máy bay: secs = [(vị trí dọc trục y, [(x,z),...])] cùng số điểm; nối các mặt cắt liên tiếp."""
        mi = s.mi(m)
        rows = [[s.bm.verts.new((x, y, z)) for x, z in pts] for y, pts in secs]
        n = len(rows[0])
        for a, b in zip(rows[:-1], rows[1:]):
            for i in range(n):
                j = (i + 1) % n
                try:
                    f = s.bm.faces.new((a[i], a[j], b[j], b[i]))
                    f.material_index = mi
                except ValueError:
                    pass
        if close_ends:
            for ring in (rows[0][::-1], rows[-1]):
                try:
                    f = s.bm.faces.new(ring)
                    f.material_index = mi
                except ValueError:
                    pass

    def xform(s, loc=(0, 0, 0), rot=(0, 0, 0), scale=1.):
        M = Matrix.Translation(loc) @ Euler(rot).to_matrix().to_4x4() @ Matrix.Scale(scale, 4)
        bmesh.ops.transform(s.bm, matrix=M, verts=list(s.bm.verts))

    def obj(s, name, smooth_=False, shadow=True, bevel=0.):
        bmesh.ops.recalc_face_normals(s.bm, faces=list(s.bm.faces))
        me = bpy.data.meshes.new(name)
        s.bm.to_mesh(me)
        s.bm.free()
        for m in s.mats:
            me.materials.append(m)
        if smooth_:
            for p in me.polygons:
                p.use_smooth = True
        o = bpy.data.objects.new(name, me)
        S.collection.objects.link(o)
        o.visible_shadow = shadow
        if bevel:
            b = o.modifiers.new('Bevel', 'BEVEL')
            b.width = bevel
            b.segments = 2
            b.limit_method = 'ANGLE'
            b.angle_limit = math.radians(35)
        return o


from mathutils import Euler


def _rr(rng, a, b):
    return rng.uniform(a, b)


def canvas(base, var=.2, weave=90.):
    key = ('canvas', base, var)
    if key not in _WM:
        _WM[key] = cloth_mat(base, var, weave)
    return _WM[key]


# ================================================================================================ lều, ngụy trang
CAMO = {'ww2': ('5E6642', '4A5233', '7A7650'), 'vietnam': ('4E5A36', '3D4A2A', '6B6A3C'), 'ancient': ('8A7A58', '6F6246', 'A39470'), 'fiction': ('7A6A52', '5C5048', '8E8064')}


def _wrinkle(mb, mat, amp=.035, cuts=5, sag=.05, seed=0.):
    """Vải lều thật không phẳng: chia nhỏ các mặt vải rồi cho võng xuống giữa hai điểm tựa và nhăn theo nhiễu (nếp vải), pháp tuyến mịn."""
    bm = mb.bm
    mi = mb.mi(mat)
    faces = [f for f in bm.faces if f.material_index == mi]
    if not faces:
        return
    edges = list({e for f in faces for e in f.edges})
    try:
        bmesh.ops.subdivide_edges(bm, edges=edges, cuts=cuts, use_grid_fill=True)
    except Exception:
        return
    bm.normal_update()
    zs = [v.co.z for v in bm.verts]
    zmax = max(zs) if zs else 1.
    for f in bm.faces:
        if f.material_index != mi:
            continue
        for v in f.verts:
            if getattr(v, 'tag', False):
                continue
            v.tag = True
            n = v.normal
            c = v.co
            w = _noise.fractal(Vector((c.x * 2.1 + seed, c.y * 2.1, c.z * 2.6)), .8, 2., 3)
            fold = math.sin((c.x + c.y * .7) * 5.5 + seed) * .35
            edge = 1. if 0.12 < c.z < zmax * .97 else .25         # gần mép đất và ngọn thì ít nhăn
            d = (w * amp + fold * amp * .45) * edge
            v.co = c + n * d + Vector((0, 0, -sag * (1. - abs(math.sin(c.z / max(zmax, .5) * 3.14))) * .4))
    for v in bm.verts:
        v.tag = False


def tent(x, y, kind, rng, rot=0., col=None, era='ww2', side_col=None):
    """Lều đúng cỡ thật: pup (2 người), ridge (tiểu đội), pyramid (kiểu Mỹ), bell (hình chuông), pavilion (cổ đại), poncho (hầm trú mưa).
    Có cọc, dây giằng, cửa lều, sườn tường; vải loang ngụy trang hoặc màu phe."""
    cam = CAMO.get(era, CAMO['ww2'])
    base = col or rng.choice(cam)
    cvs = canvas(base, .24, 80.)
    dark = wmat('tentdark', '1C1A16', .95)
    rope = wmat('rope', '8B7B58', .9)
    wood = wmat('tentpole', '6F5436', .8)
    mb = MB()
    if kind == 'pup':       # lều hai người: dài 2.0 × rộng 1.5 × cao 1.15
        L, W, H = 2.1, 1.55, 1.15
        mb.prism([(-W / 2, 0), (W / 2, 0), (0, H)], -L / 2, L / 2, cvs)
        mb.prism([(-.32, 0), (.32, 0), (0, .62)], L / 2 + .003, L / 2 + .006, dark)
        mb.cyl((0, -L / 2 - .25, H), (0, L / 2 + .25, H), .012, m=wood, seg=6)
        pegs = [(-W / 2 - .30, -L / 2 - .2), (W / 2 + .30, -L / 2 - .2), (-W / 2 - .30, L / 2 + .2), (W / 2 + .30, L / 2 + .2)]
        for px, py in pegs:
            mb.cyl((px, py, .0), (px * .85, py * .85, .22), .008, m=wood, seg=5)
            mb.cyl((px * .85, py * .85, .2), (0, math.copysign(L / 2, py), H * .85), .004, m=rope, seg=4)
    elif kind == 'ridge':   # lều tiểu đội: 5.0 × 3.0, tường 1.35, nóc 2.3
        L, W, Hw, H = 5.0, 3.0, 1.35, 2.3
        mb.prism([(-W / 2, 0), (W / 2, 0), (W / 2, Hw), (0, H), (-W / 2, Hw)], -L / 2, L / 2, cvs)
        mb.prism([(-.6, 0), (.6, 0), (.6, 1.45), (0, 1.80), (-.6, 1.45)], L / 2 + .004, L / 2 + .008, dark)
        for k in (-1, 1):
            mb.cyl((k * .62, L / 2 + .012, 0), (k * .62, L / 2 + .012, 1.5), .018, m=wood, seg=6)
        mb.cyl((0, -L / 2 - .12, H + .03), (0, L / 2 + .12, H + .03), .03, m=wood, seg=6)
        for sy in (-L / 2, L / 2):
            for sx in (-W / 2 - .55, W / 2 + .55):
                mb.cyl((sx, sy, 0), (sx * .9, sy * 1.0, .30), .012, m=wood, seg=5)
                mb.cyl((sx * .9, sy, .28), (math.copysign(W / 2, sx), sy, Hw), .006, m=rope, seg=4)
        for sy in (-L / 2 + .8, 0, L / 2 - .8):   # đường may và nếp vải
            mb.box((0, sy, H * .55), (W * 1.02, .03, .03), cvs, rot=(0, .0, 0))
    elif kind == 'pyramid':  # lều kim tự tháp: đáy 4.0, tường 1.6, đỉnh 3.3
        B, Hw, H = 4.0, 1.55, 3.2
        h2 = B / 2
        pts = [(-h2, -h2), (h2, -h2), (h2, h2), (-h2, h2)]
        for i in range(4):
            a, b = pts[i], pts[(i + 1) % 4]
            mb.quad((a[0], a[1], 0), (b[0], b[1], 0), (b[0], b[1], Hw), (a[0], a[1], Hw), cvs)
            mb.poly([(a[0], a[1], Hw), (b[0], b[1], Hw), (0, 0, H)], cvs)
        mb.box((0, -h2 - .008, .85), (1.05, .02, 1.7), dark)
        mb.cyl((0, 0, 0), (0, 0, H + .25), .04, m=wood, seg=6)
        for sx, sy in pts:
            mb.cyl((sx * 1.18, sy * 1.18, 0), (sx * 1.12, sy * 1.12, .28), .012, m=wood, seg=5)
            mb.cyl((sx * 1.12, sy * 1.12, .26), (sx, sy, Hw), .006, m=rope, seg=4)
    elif kind == 'bell':     # lều chuông tròn Ø4.2 cao 3.0
        R, H = 2.1, 3.0
        mb.cyl((0, 0, 0), (0, 0, 1.0), R, R, m=cvs, seg=24, cap=False)
        mb.cyl((0, 0, 1.0), (0, 0, H), R, .05, m=cvs, seg=24, cap=False)
        mb.box((0, -R + .02, .8), (.95, .05, 1.6), dark)
        mb.cyl((0, 0, 0), (0, 0, H + .4), .05, m=wood, seg=6)
        for a in range(8):
            ang = a * .7854
            mb.cyl((math.cos(ang) * (R + .9), math.sin(ang) * (R + .9), 0), (math.cos(ang) * (R + .8), math.sin(ang) * (R + .8), .25), .012, m=wood, seg=5)
            mb.cyl((math.cos(ang) * (R + .8), math.sin(ang) * (R + .8), .24), (math.cos(ang) * R * .98, math.sin(ang) * R * .98, 1.0), .006, m=rope, seg=4)
    elif kind == 'pavilion':  # lều chỉ huy thời cổ: 6×4, mái nhô, cờ đuôi nheo
        L, W, Hw, H = 6.0, 4.4, 2.0, 3.4
        sc = canvas(side_col or base, .18, 70.)
        mb.prism([(-W / 2, 0), (W / 2, 0), (W / 2, Hw), (0, H), (-W / 2, Hw)], -L / 2, L / 2, sc)
        mb.prism([(-W / 2 - .45, Hw - .2), (W / 2 + .45, Hw - .2), (W / 2 + .45, Hw - .12), (0, H + .12), (-W / 2 - .45, Hw - .12)], -L / 2 - .3, L / 2 + .3, sc)
        mb.prism([(-.9, 0), (.9, 0), (.9, 1.9), (0, 2.5), (-.9, 1.9)], L / 2 + .004, L / 2 + .01, dark)
        for k in (-1, 1):
            for yy in (-L / 2 - .3, L / 2 + .3):
                mb.cyl((k * (W / 2 + .45), yy, 0), (k * (W / 2 + .45), yy, Hw - .1), .05, m=wood, seg=6)
        mb.cyl((0, 0, H), (0, 0, H + 1.6), .035, m=wood, seg=6)
        pen = canvas(side_col or '8A2A22', .12, 40.)
        mb.poly([(0, 0, H + 1.55), (0, 0, H + 1.05), (0, .0, H + 1.05)], pen)
        mb.quad((0, .0, H + 1.55), (.0, .0, H + 1.05), (0, 1.0, H + 1.3), (0, 1.0, H + 1.52), pen)
    else:                    # poncho: mái che lệch nhìn ra phía trước, hai cọc, một góc thấp
        mb.quad((-1.2, -.9, 1.3), (1.2, -.9, 1.3), (1.4, 1.2, .55), (-1.4, 1.2, .55), cvs)
        for sx in (-1.2, 1.2):
            mb.cyl((sx, -.9, 0), (sx, -.9, 1.3), .02, m=wood, seg=6)
        for sx in (-1.4, 1.4):
            mb.cyl((sx, 1.2, 0), (sx * 1.1, 1.5, .0), .006, m=rope, seg=4)
    if kind != 'poncho':
        _wrinkle(mb, cvs, amp=.03 if kind in ('pup', 'poncho') else .045, cuts=4 if kind == 'pup' else 6, seed=rng.uniform(0, 20))
    else:
        _wrinkle(mb, cvs, amp=.05, cuts=6, seed=rng.uniform(0, 20))
    mb.xform((x, y, 0.), (0, 0, rot))
    o = mb.obj('Tent_' + kind, smooth_=True)
    return o


def camo_net(x, y, w, d, h, rng, rot=0., era='ww2', sag=.35, posts=True):
    """Lưới ngụy trang căng giữa các cọc: tấm lưới võng nhẹ phủ mảng lá/vải loang, cho bóng đổ lốm đốm."""
    cam = CAMO.get(era, CAMO['ww2'])
    mb = MB()
    nx, ny = int(w / .5) + 1, int(d / .5) + 1
    grid = []
    for j in range(ny + 1):
        row = []
        for i in range(nx + 1):
            u, v = i / nx, j / ny
            z = h - sag * math.sin(u * math.pi) * math.sin(v * math.pi) + .08 * _noise.noise(Vector((u * 6, v * 6, 3.))) - .12 * v
            row.append(mb.bm.verts.new(((u - .5) * w, (v - .5) * d, z)))
        grid.append(row)
    mnet = wmat('camonet', cam[1], .95)
    mi = mb.mi(mnet)
    for j in range(ny):
        for i in range(nx):
            try:
                f = mb.bm.faces.new((grid[j][i], grid[j][i + 1], grid[j + 1][i + 1], grid[j + 1][i]))
                f.material_index = mi
            except ValueError:
                pass
    if posts:
        for sx in (-w / 2, w / 2):
            for sy in (-d / 2, d / 2):
                mb.cyl((sx, sy, 0), (sx, sy, h + .02), .045, m=wmat('post', '5A4630', .85), seg=6)
    mb.xform((x, y, 0.), (0, 0, rot))
    o = mb.obj('CamoNet')
    # mảng lá phủ trên lưới (thẻ lá thật, nằm ngang)
    bl = bmesh.new()
    uvl = bl.loops.layers.uv.new()
    n = int(w * d * 2.2)
    for i in range(n):
        u, v = rng.uniform(.03, .97), rng.uniform(.03, .97)
        z = h - sag * math.sin(u * math.pi) * math.sin(v * math.pi) + .06 - .12 * v
        px, py = (u - .5) * w, (v - .5) * d
        c, s_ = math.cos(rot), math.sin(rot)
        card(bl, uvl, Vector((x + px * c - py * s_, y + px * s_ + py * c, z)), Vector((1, 0, 0)), Vector((0, 1, 0)), rng.uniform(.5, .9), rng.uniform(.5, .9), 0., rng.uniform(0, 6.28), 0., 1, 1)
    lm = foliage_mat('broad', _tint_of(rng, rng.choice(('C8B070', 'A8A060', 'B8C080', '9AA860')), .12), gain=.85)
    _obj_from(bl, 'CamoLeaves', [lm])
    return o


def sandbags_row(mb, x0, x1, y, z0, rows, rng, mats, h=.17, thick=.38):
    for r in range(rows):
        off = (r % 2) * .25
        x = x0 + off
        while x < x1:
            L = rng.uniform(.5, .62)
            mb.box((x + L / 2, y + rng.uniform(-.015, .015), z0 + h * (r + .5)), (L, thick, h * .96), rng.choice(mats), rot=(0, 0, rng.uniform(-.04, .04)))
            x += L + .005


# ================================================================================================ địa hình mới + biến thể cho từng nơi
_war_env_old = war_env
ENV_VISIT = 0      # lần ghé thứ mấy vào nơi này trong truyện (life-blender.py đặt trước khi dựng cảnh): lần sau phải khác lần trước


def _mat_snow():
    key = ('snow',)
    if key in _WM:
        return _WM[key]
    m = bpy.data.materials.new('snow')
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes['Principled BSDF']
    g = nt.nodes.new('ShaderNodeNewGeometry')
    n = nt.nodes.new('ShaderNodeTexNoise')
    n.inputs['Scale'].default_value = .9
    n.inputs['Detail'].default_value = 7.
    nt.links.new(g.outputs['Position'], n.inputs['Vector'])
    ramp = nt.nodes.new('ShaderNodeValToRGB')
    ramp.color_ramp.elements[0].color = (.58, .64, .72, 1)
    ramp.color_ramp.elements[1].color = (.93, .95, .98, 1)
    nt.links.new(n.outputs['Fac'], ramp.inputs['Fac'])
    nt.links.new(ramp.outputs['Color'], b.inputs['Base Color'])
    n2 = nt.nodes.new('ShaderNodeTexNoise')
    n2.inputs['Scale'].default_value = 22.
    n2.inputs['Detail'].default_value = 8.
    nt.links.new(g.outputs['Position'], n2.inputs['Vector'])
    bm = nt.nodes.new('ShaderNodeBump')
    bm.inputs['Strength'].default_value = .35
    bm.inputs['Distance'].default_value = .05
    nt.links.new(n2.outputs['Fac'], bm.inputs['Height'])
    nt.links.new(bm.outputs['Normal'], b.inputs['Normal'])
    b.inputs['Roughness'].default_value = .62
    for k in ('Subsurface Weight',):
        if k in b.inputs:
            b.inputs[k].default_value = .25
    _WM[key] = m
    return m


def water_mat(deep='0E3342', shallow='2F6B78', rough=.06, scale=.55, bump=.5, foam=False):
    key = ('water', deep, shallow, rough, scale)
    if key in _WM:
        return _WM[key]
    m = bpy.data.materials.new('water')
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes['Principled BSDF']
    b.inputs['Roughness'].default_value = rough
    for k in ('Specular IOR Level', 'Specular'):
        if k in b.inputs:
            b.inputs[k].default_value = .7
    g = nt.nodes.new('ShaderNodeNewGeometry')
    n = nt.nodes.new('ShaderNodeTexNoise')
    n.inputs['Scale'].default_value = scale
    n.inputs['Detail'].default_value = 5.
    n.inputs['Roughness'].default_value = .55
    mp = nt.nodes.new('ShaderNodeMapping')
    mp.inputs['Scale'].default_value = (1., 3.2, 1.)        # sóng dài theo phương ngang
    nt.links.new(g.outputs['Position'], mp.inputs['Vector'])
    nt.links.new(mp.outputs['Vector'], n.inputs['Vector'])
    ramp = nt.nodes.new('ShaderNodeValToRGB')
    ramp.color_ramp.elements[0].color = (*_rgb(deep)[:3], 1)
    ramp.color_ramp.elements[1].color = (*_rgb(shallow)[:3], 1)
    nt.links.new(n.outputs['Fac'], ramp.inputs['Fac'])
    nt.links.new(ramp.outputs['Color'], b.inputs['Base Color'])
    bp = nt.nodes.new('ShaderNodeBump')
    bp.inputs['Strength'].default_value = bump
    bp.inputs['Distance'].default_value = .35
    n2 = nt.nodes.new('ShaderNodeTexNoise')
    n2.inputs['Scale'].default_value = 3.5
    n2.inputs['Detail'].default_value = 6.
    nt.links.new(mp.outputs['Vector'], n2.inputs['Vector'])
    nt.links.new(n2.outputs['Fac'], bp.inputs['Height'])
    nt.links.new(bp.outputs['Normal'], b.inputs['Normal'])
    _WM[key] = m
    return m


def water(rng, z=-.05, x0=-120, x1=120, y0=-20, y1=300, mat=None, amp=.0, step=2.5, seed=0.):
    mat = mat or water_mat()
    nx, ny = int((x1 - x0) / step) + 1, int((y1 - y0) / step) + 1
    bm = bmesh.new()
    grid = []
    for j in range(ny):
        row = []
        for i in range(nx):
            x, y = x0 + i * step, y0 + j * step
            row.append(bm.verts.new((x, y, z + amp * _noise.noise(Vector((x * .09, y * .22, seed))))))
        grid.append(row)
    for j in range(ny - 1):
        for i in range(nx - 1):
            bm.faces.new((grid[j][i], grid[j][i + 1], grid[j + 1][i + 1], grid[j + 1][i]))
    me = bpy.data.meshes.new('Water')
    bm.to_mesh(me)
    bm.free()
    o = bpy.data.objects.new('Water', me)
    S.collection.objects.link(o)
    smooth(o)
    o.data.materials.append(mat)
    o.visible_shadow = False
    return o


def far_hills(rng, tod, snow=False, rocky=False, y=60., height=22., col='42623B', n=2):
    """Dãy đồi/núi xa nhiều lớp: lớp xa nhạt hơn (sương), đỉnh có thể phủ tuyết hoặc đá."""
    haze_far = {'morning': 'A6AEB2', 'day': '9AA8B2', 'evening': 'C2977E', 'night': '18203A'}[tod]
    for i in range(n):
        base = 'D8DEE6' if snow else ('7A7468' if rocky else col)
        ridge(y + i * 26, height * (1 + .5 * i), rng, haze_mat(base, haze_far, .10 + .13 * i), x0=-120, x1=120, depth=34., seed=rng.uniform(1, 30), rough=1.4 if rocky else 1.)


def scatter(rng, n, xr, yr, fn, avoid=(-5.5, 5.5, -9, 2.8)):
    for _ in range(n):
        x, y = rng.uniform(*xr), rng.uniform(*yr)
        if avoid[0] < x < avoid[1] and avoid[2] < y < avoid[3]:
            continue
        fn(x, y)


TEMPERATE = ('broad', 'oak', 'oak', 'poplar', 'birch', 'fruit', 'broad')


def _temperate(rng, wet=False):
    """Chọn loài cây lá rộng cho vùng ôn đới; gần nước thì thêm liễu."""
    return 'willow' if wet and rng.random() < .45 else rng.choice(TEMPERATE)


def _trees(rng, n, xr, yr, hr, kind='mix', bark=None, avoid=(-6, 6, -9, 5)):
    bark = bark or pbr('bark_brown_02', 1.2, antitile=False, bump=.6, vary=.15)
    for _ in range(n):
        x, y = rng.uniform(*xr), rng.uniform(*yr)
        if avoid[0] < x < avoid[1] and avoid[2] < y < avoid[3]:
            continue
        k = kind if kind != 'mix' else ('pine' if rng.random() < .5 else 'broad')
        if k == 'broad':
            k = _temperate(rng)
        tree(x, y, rng.uniform(*hr), rng, k, bark if k == 'broad' else None, None)


def thatch_mat(base='A58C4E'):
    return canvas(base, .30, 260.)


def house(x, y, w, d, rot, rng, style='eu', wall_hex=None, roof_hex=None, hgt=2.7):
    """Nhà thật: tường, mái dốc có hiên, cửa, cửa sổ, ống khói; style eu (vữa + ngói), thatch (lợp tranh), stilts (nhà sàn tre), timber (khung gỗ)."""
    mb = MB()
    if style == 'stilts':
        wallm = wmat('bamboo', rng.choice(('B8A266', 'A8924E', 'C2AC74')), .85)
        roofm = thatch_mat(rng.choice(('A58C4E', '9A8248', 'B49C5C')))
        post = wmat('bpost', '8A7440', .85)
        zf = 1.5
        for sx in (-w / 2 + .15, w / 2 - .15):
            for sy in (-d / 2 + .15, d / 2 - .15):
                mb.cyl((sx, sy, 0), (sx, sy, zf + hgt), .09, m=post, seg=6)
        mb.box((0, 0, zf), (w, d, .12), wallm)
        for sgn in (-1, 1):
            mb.box((sgn * w / 2, 0, zf + hgt / 2 - .2), (.06, d, hgt * .75), wallm)
        mb.box((0, d / 2, zf + hgt / 2 - .2), (w, .06, hgt * .75), wallm)
        mb.box((0, -d / 2, zf + hgt / 2 - .2), (w, .06, hgt * .75), wallm)
        mb.box((0, -d / 2 - .02, zf + .8), (.9, .05, 1.6), wmat('dark', '1A1710', .9))
        mb.prism([(-w / 2 - .6, zf + hgt - .6), (w / 2 + .6, zf + hgt - .6), (0, zf + hgt + 1.9)], -d / 2 - .7, d / 2 + .7, roofm)
        mb.box((0, -d / 2 - .55, zf * .5), (.55, 1.2, .08), wallm, rot=(.55, 0, 0))
    else:
        wallm = wmat('plaster', wall_hex or rng.choice(('D8CDB4', 'CDBE9E', 'C4B496', 'E0D6C0', 'B9A98C')), .92)
        if style == 'timber':
            wallm = wmat('plastert', wall_hex or rng.choice(('C9B58E', 'B8A27A', 'D4C4A0')), .92)
        roofm = wmat('tiles', roof_hex or rng.choice(('8A4A32', '7E4630', '964E36', '6E4A3A')), .85) if style == 'eu' else thatch_mat()
        mb.box((0, 0, hgt / 2), (w, d, hgt), wallm)
        rh = 2.0 + w * .12
        mb.prism([(-w / 2 - .3, hgt - .02), (w / 2 + .3, hgt - .02), (0, hgt + rh)], -d / 2 - .35, d / 2 + .35, roofm)
        mb.prism([(-w / 2, hgt), (w / 2, hgt), (0, hgt + rh - .12)], d / 2 + .004, d / 2 + .006, wallm)
        mb.prism([(-w / 2, hgt), (w / 2, hgt), (0, hgt + rh - .12)], -d / 2 - .006, -d / 2 - .004, wallm)
        dk = wmat('dark', '221A12', .9)
        mb.box((rng.uniform(-w * .25, w * .25), -d / 2 - .02, 1.05), (1.0, .06, 2.1), wmat('door', '4A3220', .8))
        for k in range(rng.randint(1, 3)):
            mb.box((-w / 2 + .9 + k * (w - 1.8) / max(1, 2), -d / 2 - .02, 1.65), (.8, .06, 1.0), dk)
            mb.box((-w / 2 + .9 + k * (w - 1.8) / max(1, 2), -d / 2 - .03, 1.65), (.9, .03, .06), wmat('frame', '5A4A38', .8))
        if style == 'timber':
            for k in range(int(w / 1.3) + 1):
                mb.box((-w / 2 + k * 1.3, -d / 2 - .03, hgt / 2), (.12, .05, hgt), wmat('beam', '3A2C1E', .85))
            mb.box((0, -d / 2 - .03, hgt - .1), (w, .05, .14), wmat('beam', '3A2C1E', .85))
        if style == 'eu' and rng.random() < .8:
            mb.box((w * .28, 0, hgt + rh * .75), (.55, .55, 1.6), wmat('brickc', '8C5A46', .9))
    mb.xform((x, y, 0.), (0, 0, rot))
    return mb.obj('House', bevel=.02)


def church(x, y, rot, rng):
    mb = MB()
    wallm = wmat('churchw', 'CFC6B2', .92)
    roofm = wmat('churchr', '6A4A3A', .85)
    mb.box((0, 0, 3.6), (7.0, 14.0, 7.2), wallm)
    mb.prism([(-3.9, 7.1), (3.9, 7.1), (0, 11.0)], -7.4, 7.4, roofm)
    mb.box((0, -8.4, 7.0), (4.4, 4.4, 14.0), wallm)
    mb.cyl((0, -8.4, 14.0), (0, -8.4, 21.0), 3.0, .06, m=roofm, seg=4)
    mb.box((0, -8.4, 11.5), (1.2, 4.6, 2.2), wmat('dark', '241C14', .9))
    mb.box((0, -10.65, 2.2), (1.8, .1, 4.4), wmat('door', '4A3220', .8))
    mb.xform((x, y, 0.), (0, 0, rot))
    return mb.obj('Church', bevel=.03)


def palm(x, y, h, rng):
    """Cây dừa/cọ: thân cong, tán lá kép rủ."""
    bw, bl = bmesh.new(), bmesh.new()
    uvl = bl.loops.layers.uv.new()
    lean = Vector((rng.uniform(-.15, .15), rng.uniform(-.15, .15), 0)) * h
    pts = [Vector((lean.x * (i / 6) ** 2, lean.y * (i / 6) ** 2, h * i / 6)) for i in range(7)]
    tube(bw, pts, [.22 - .09 * i / 6 for i in range(7)], 8, cap=False)
    top = pts[-1]
    for i in range(rng.randint(9, 13)):
        a = rng.uniform(0, 6.283)
        d = Vector((math.cos(a), math.sin(a), rng.uniform(.25, .85))).normalized()
        L = rng.uniform(2.6, 3.6)
        card(bl, uvl, top + d * L * .5 - Vector((0, 0, .15)), Vector((-math.sin(a), math.cos(a), 0)), d, L * .55, L, L * .03, 0., .65, 2, 3)
    bark = pbr('bark_brown_02', 1.2, antitile=False, bump=.6, vary=.15)
    ow = _obj_from(bw, 'PalmTrunk', [bark], (x, y, 0))
    _obj_from(bl, 'PalmLeaves', [foliage_mat('frond', _tint_of(rng, 'F4FFD8', .08), gain=1.0)], (x, y, 0))
    return ow


# ------------------------------------------------------------------------------------------------ tiện ích dựng cảnh
def _tod_haze(tod):
    return {'morning': 'A6AEB2', 'day': '9AA8B2', 'evening': 'C2977E', 'night': '18203A'}[tod]


def _nat(i):
    """Mã nước của phe a/b (nếu truyện có SIDES), dùng chọn kiểu xe/máy bay/tàu đúng nước."""
    try:
        return SIDES[i]['id'] if SIDES and len(SIDES) > i and SIDES[i].get('id') else ('us' if i == 0 else 'de')
    except Exception:
        return 'us' if i == 0 else 'de'


def _veh_nation(era, i):
    n = _nat(i)
    if era == 'vietnam' and n not in ('vn', 'sv', 'us', 'kr', 'au', 'nz'):
        return 'us' if i == 0 else 'vn'
    return n


def deck_steel(hexcol='6E7377'):
    return pbr('green_metal_rust', 1.8, tint=hexcol, amt=.9, rough=1.7, bump=.35, vary=.25)


def railing(mb, p0, p1, h=1.05, post=1.6, m=0, mr=0, rails=3):
    a, b = Vector(p0), Vector(p1)
    n = max(1, int((b - a).length / post))
    for i in range(n + 1):
        p = a.lerp(b, i / n)
        mb.cyl((p.x, p.y, p.z), (p.x, p.y, p.z + h), .03, m=m, seg=6)
    for k in range(rails):
        z = h * (k + 1) / rails
        mb.cyl((a.x, a.y, a.z + z), (b.x, b.y, b.z + z), .015, m=mr, seg=5)


def crate_stack(rng, x, y, n=3, spread=1.2):
    for i in range(n):
        place(rng.choice(('old_military_crate', 'wooden_military_crate', 'ammo_box', 'barrel_03', 'metal_jerrycan_green')), x + rng.uniform(-spread, spread), y + rng.uniform(-spread * .6, spread * .6), 0, rng.uniform(0, 6.28), 1.0)


def fire_smoke(rng, x, y, size=1.5, big=True):
    fire(x, y, 0, size, 28., 700.)
    smoke_col(x, y + 1, rng, 9 if big else 6, 1.5)


def _deckhouse(mb, cx, cy, m_steel, m_dark, m_rail):
    """Lầu boong tàu: tầng dưới và tầng lái nhỏ hơn, mặt cắt bát giác vát góc, thành hơi thu vào khi lên cao (không phải hộp vuông);
    dải cửa sổ tối ở tầng lái, cửa thép, ô cửa tròn, mái chìa và cột ăng-ten."""
    mi, md = mb.mi(m_steel), mb.mi(m_dark)
    bm = mb.bm

    def tier(w, d, z0, z1, ch, shrink):
        def ring(z, k):
            hw, hd, c = w / 2 - k, d / 2 - k, ch
            pts = [(-hw + c, -hd), (hw - c, -hd), (hw, -hd + c), (hw, hd - c), (hw - c, hd), (-hw + c, hd), (-hw, hd - c), (-hw, -hd + c)]
            return [bm.verts.new((cx + x, cy + y, z)) for x, y in pts]
        r0, r1 = ring(z0, 0.), ring(z1, shrink)
        for i in range(8):
            f = bm.faces.new((r0[i], r0[(i + 1) % 8], r1[(i + 1) % 8], r1[i]))
            f.material_index = mi
        f = bm.faces.new(r1)
        f.material_index = mi
    tier(3.6, 3.6, 0., 2.4, .55, .08)
    tier(4.0, 4.0, 2.4, 2.55, .6, -.05)              # gờ mái chìa
    tier(2.6, 2.5, 2.55, 4.0, .45, .1)
    tier(3.0, 2.9, 4.0, 4.12, .5, -.04)
    for x in (-.95, -.32, .32, .95):                  # dải cửa sổ tầng lái nhìn về mũi tàu
        mb.box((cx + x, cy - 1.22, 3.35), (.5, .06, .55), m_dark)
    mb.box((cx, cy - 1.78, 1.05), (.85, .06, 1.9), m_dark)          # cửa thép
    mb.box((cx, cy - 1.8, 1.05), (.95, .03, 2.0), m_steel)
    for y in (-.6, .6):                                              # ô cửa tròn hai bên
        for sx in (-1, 1):
            mb.cyl((cx + sx * 1.74, cy + y, 1.55), (cx + sx * 1.8, cy + y, 1.55), .17, m=m_dark, seg=12)
    mb.cyl((cx + .6, cy + .4, 4.1), (cx + .6, cy + .4, 7.2), .06, .035, m=m_rail, seg=6)
    mb.cyl((cx + .1, cy + .4, 6.4), (cx + 1.1, cy + .4, 6.4), .03, m=m_rail, seg=5)
    railing(mb, (cx - 1.4, cy - 1.4, 4.12), (cx + 1.4, cy - 1.4, 4.12), .8, 1.0, m_rail, m_rail, rails=2)


# ================================================================================================ BIỂN: boong tàu
def build_sea(tod, rng, era, var):
    modern = era in ('ww2', 'vietnam')
    hullc = rng.choice(('6E7479', '7A8085', '656C72'))
    steel = deck_steel(hullc)
    wood = pbr('weathered_planks', 1.4, bump=.7, vary=.20)
    kind = ('landing', 'warship', 'patrol') if era == 'vietnam' else ('warship', 'landing', 'warship')
    if not modern:
        kind = ('galley', 'galley', 'cog')
    k = kind[var % 3]
    globals()['DECK_KIND'] = k
    sea_col = ('0E3342', '163C4C', '0B2E3C')[rng.randint(0, 2)]
    if era == 'vietnam' and rng.random() < .6:
        sea_col = '4A3F2C'                      # sông đục
    water(rng, z=-4.2 if modern else -1.6, mat=water_mat(sea_col, '3B7A86' if sea_col != '4A3F2C' else '6B5A3A', .05, .5), amp=.18, seed=rng.uniform(0, 9))
    mb = MB()
    mat_d = steel if modern else wood
    X0, X1, Y0, Y1 = -9.5, 9.5, -8.5, 6.5
    zb = -4.2 if modern else -1.6
    mb.box(((X0 + X1) / 2, (Y0 + Y1) / 2, -.1), (X1 - X0, Y1 - Y0, .2), mat_d)
    for sgn, xx in ((-1, X0), (1, X1)):         # mạn tàu
        mb.box((xx, (Y0 + Y1) / 2, (zb) / 2), (.35, Y1 - Y0, -zb), mat_d)
    mb.box((0, Y1, zb / 2), (X1 - X0, .35, -zb), mat_d)
    rail_m, rail_r = wmat('rail', '3A3B3C', .6, .6), wmat('rails', '6A6A66', .5, .8)
    if k == 'galley':
        for i in range(12):                      # ghế chèo
            mb.box((X0 + 1.6 + i * 1.4, 2.5, .22), (.3, 5.0, .08), mat_d)
        for sgn, xx in ((-1, X0), (1, X1)):
            railing(mb, (xx, Y0, 0), (xx, Y1, 0), .95, 1.2, rail_m, wmat('rope', '8B7B58', .9))
        for i in range(14):                      # khiên treo mạn
            for xx in (X0 - .02, X1 + .02):
                mb.cyl((xx - .06, Y0 + 1 + i * 1.05, .72), (xx + .06, Y0 + 1 + i * 1.05, .72), .45, m=wmat('shield' + str(i % 3), ['A23A2E', 'D8C060', '2E4A7A'][i % 3], .7), seg=14)
        mb.cyl((0, 3.0, 0), (0, 3.0, 12), .17, .12, m=wmat('mast', '4A3626', .9), seg=8)
        mb.box((0, 3.0, 10.6), (13, .06, 5.4), canvas(rng.choice(('B9A98A', '9A3B35', '2F5D8A')), .15, 40.))
        mb.cyl((-6.6, 3.0, 13.3), (6.6, 3.0, 13.3), .1, m=wmat('mast', '4A3626', .9), seg=6)
    elif k == 'cog':
        mb.box((0, 5.2, 1.6), (X1 - X0, 2.4, 3.2), mat_d)               # lầu mũi
        mb.box((0, -8.5, 1.4), (X1 - X0, 1.2, 2.8), mat_d)
        railing(mb, (X0, Y0, 0), (X0, Y1, 0), .95, 1.2, rail_m, wmat('rope', '8B7B58', .9))
        railing(mb, (X1, Y0, 0), (X1, Y1, 0), .95, 1.2, rail_m, wmat('rope', '8B7B58', .9))
        mb.cyl((0, 1.5, 0), (0, 1.5, 15), .26, .18, m=wmat('mast', '4A3626', .9), seg=8)
        mb.box((0, 1.6, 10.6), (15, .06, 7.8), canvas(rng.choice(('2F5D8A', 'A23A2E', 'C8B890')), .15, 40.))
    else:
        railing(mb, (X0, Y1, 0), (X1, Y1, 0), 1.05, 1.5, rail_m, rail_r)
        railing(mb, (X0, Y0, 0), (X0, Y1, 0), 1.05, 1.5, rail_m, rail_r)
        railing(mb, (X1, Y0, 0), (X1, Y1, 0), 1.05, 1.5, rail_m, rail_r)
        _deckhouse(mb, -6.5, 2.8, mat_d, wmat('dark', '10100F', .9), rail_m)   # lầu boong: hai tầng vát góc, cửa, ô cửa sổ, cột ăng-ten
        if k == 'warship':
            if 'deck_gun' in globals():
                deck_gun(mb, 5.6, 1.4, 0.)
            else:
                mb.cyl((5.6, 3.4, 0), (5.6, 3.4, .8), 1.9, m=steel, seg=16)
                mb.cyl((5.6, 3.4, .8), (5.6, 3.4, 1.8), 1.6, 1.3, m=steel, seg=16)
                for dx in (-.25, .25):
                    mb.cyl((5.6 + dx, 3.4, 1.35), (5.6 + dx, 8.2, 1.9), .09, m=wmat('barrel', '1E1F20', .5, .7), seg=10)
        elif k == 'landing':
            mb.box((0, Y1 - .05, .7), (X1 - X0 - 9., .12, 1.4), mat_d)                  # cửa dốc nâng thấp, có gân dọc và gờ trên
            for i in range(9):
                mb.box((-4.4 + i * 1.1, Y1 - .16, .7), (.09, .12, 1.36), mat_d)
            mb.box((0, Y1 - .12, 1.42), (X1 - X0 - 8.8, .26, .07), mat_d)
            for sgn in (-1, 1):                                                         # hai bên cửa: mạn thấp + lan can, nhìn thấy biển
                mb.box((sgn * 7.3, Y1 - .05, .45), (4.4, .14, .9), mat_d)
                railing(mb, (sgn * 5.1, Y1 - .05, .9), (sgn * 9.5, Y1 - .05, .9), .6, 1.4, rail_m, rail_r, rails=2)
            for i in range(6):
                mb.box((X0 + 2 + i * 3.2, Y0 + 1, .45), (.5, .5, .9), wmat('bench', '4A4E40', .8))
        else:
            for sgn in (-1, 1):                                       # tường bao cát quanh thuyền tuần tra
                sandbags_row(mb, X0 + 1, X1 - 1, Y1 - 1.0, 0, 3, rng, [wmat('bag', '9B8760', .95), wmat('bag2', '85785A', .95)])
            if 'deck_gun' not in globals():                           # bản cũ: trụ súng đơn giản (bản mới đặt súng máy thật)
                mb.cyl((7.5, 3.8, 0), (7.5, 3.8, 1.0), .12, m=wmat('dark', '1A1B1B', .6, .5), seg=8)
                mb.cyl((7.5, 3.8, 1.0), (7.5, 5.4, 1.15), .05, m=wmat('dark', '1A1B1B', .6, .5), seg=8)
    mb.cyl((7.5, -1.5, 0), (7.5, -1.5, 3.4), .13, m=rail_m, seg=8) if modern else None
    o = mb.obj('ShipDeck', bevel=.03)
    # tàu khác ở xa
    n_far = rng.randint(2, 4)
    kinds = ['destroyer', 'landing_craft', 'patrol_boat'] if era == 'ww2' else ['patrol_boat', 'sampan', 'landing_craft'] if era == 'vietnam' else ['galley', 'longship', 'cog']
    for i in range(n_far):
        kd = rng.choice(kinds)
        x = rng.uniform(-95, 95)
        y = rng.uniform(60, 190)
        if abs(x) < 20 and y < 90:
            x += 40
        vehicle(kd, x, y, rng.uniform(-.6, .6) + (1.5708 if rng.random() < .5 else -1.5708), z=zb + (.4 if modern else 0.), rng=rng, nation=_veh_nation(era, rng.randint(0, 1)), **({'side_hex': rng.choice(('9A3B35', '2F5D8A', 'C8B890'))} if kd in ('galley', 'longship', 'cog') else {}))
    if modern and rng.random() < .8:
        smoke_col(rng.uniform(-60, 60), rng.uniform(70, 120), rng, 14, 2.4)
    far_hills(rng, tod, y=240., height=26., n=1, col='4A6A5C')
    return True


# ================================================================================================ KHÔNG CHIẾN: trong khoang máy bay / trực thăng nhìn ra trời
def build_sky(tod, rng, era, var):
    modern = era in ('ww2', 'vietnam')
    heli = era == 'vietnam' or var % 2 == 1
    alu = pbr('green_metal_rust', 1.6, tint='7C8068' if era == 'ww2' else '55603F', amt=.85, rough=.62, bump=.3)
    dark = wmat('dark', '1A1B1B', .7, .5)
    mb = MB()
    zlow = -.02
    mb.box((0, -.2, zlow - .06), (11.5, 9.0, .12), wmat('grate', '3E4044', .7, .6))
    for k in range(11):
        mb.box((-5.5 + k * 1.1, -.2, zlow + .02), (.04, 9.0, .05), dark)
    # vách sau có cửa sổ lớn / cửa mở: các trụ giữa khoảng trống để thấy bầu trời
    wall_y = 3.1
    npan = 5
    for i in range(npan + 1):
        x = -6.0 + i * (12.0 / npan)
        mb.box((x, wall_y, 1.4), (.30, .22, 2.9), alu)
    mb.box((0, wall_y, .45), (12.2, .22, .9), alu)
    mb.box((0, wall_y, 2.75), (12.2, .22, .3), alu)
    for i in range(npan):               # khung cửa sổ
        x = -6.0 + (i + .5) * (12.0 / npan)
        for sgn in (-1, 1):
            mb.box((x + sgn * (12.0 / npan / 2 - .12), wall_y - .1, 1.8), (.06, .08, 1.7), dark)
        mb.box((x, wall_y - .1, .98), (12.0 / npan - .2, .08, .06), dark)
        mb.box((x, wall_y - .1, 2.62), (12.0 / npan - .2, .08, .06), dark)
    # sườn khoang cong (khung elip) + dầm dọc + tấm vỏ phía dưới có đinh tán
    ribs = 7
    pts = [(-6.0 * math.cos(math.pi * j / 14.), .15 + 2.95 * math.sin(math.pi * j / 14.) ** .85) for j in range(15)]
    for k in range(ribs):
        yy = -4.2 + k * 1.3
        for (xa, za), (xb, zb) in zip(pts[:-1], pts[1:]):
            mb.cyl((xa, yy, za), (xb, yy, zb), .05, m=alu, seg=6)
    for j in (2, 4, 7, 10, 12):
        xj, zj = pts[j]
        mb.cyl((xj, -4.4, zj), (xj, 4.4, zj), .03, m=alu, seg=5)
    for sgn in (-1, 1):
        for k in range(ribs - 1):                                                         # tấm vỏ ốp phần thấp hai bên
            yy = -3.55 + k * 1.3
            mb.box((sgn * 5.97, yy, .55), (.03, 1.24, 1.0), alu)
            for q in range(5):
                mb.cyl((sgn * 5.94, yy - .5 + q * .25, .25), (sgn * 5.94, yy - .5 + q * .25, .27), .016, m=dark, seg=5)
    # ghế băng bạt dọc hai bên, dây đai, thùng đạn, dây cáp nhảy dù
    canvas = wmat('canvas', '6B6A4A' if era == 'ww2' else '4F5538', .95)
    for sgn in (-1, 1):
        mb.box((sgn * 5.30, -.8, .52), (.50, 6.6, .06), canvas)
        mb.box((sgn * 5.78, -.8, .95), (.06, 6.6, .80), canvas)
        for k in range(4):
            mb.cyl((sgn * 5.30, -3.5 + k * 1.9, .0), (sgn * 5.30, -3.5 + k * 1.9, .50), .02, m=dark, seg=5)
            mb.box((sgn * 5.52, -3.5 + k * 1.9, .65), (.30, .05, .34), wmat('strap', '7A6A40', .9))
    for q in range(5):
        mb.box((rng.uniform(-4.2, 4.2), rng.uniform(-3.8, -1.2), .15), (.55, .32, .30), wmat('ammobox', '4A4E38', .8))
    mb.cyl((-1.6, -4.4, 2.75), (-1.6, 4.4, 2.75), .02, m=dark, seg=6)
    if heli:
        mb.box((-5.9, 0, 1.0), (.1, 8, .06), dark)
        for sx in (-4.8, 4.8):
            mb.cyl((sx, wall_y - .15, .0), (sx, wall_y - .15, 3.0), .05, m=dark, seg=8)
    ob = mb.obj('Cabin', bevel=.02)
    # trời + đất rất xa phía dưới + máy bay khác
    base_z = -420.
    gnd = {'day': '4F6A3C', 'morning': '56684A', 'evening': '4A4A3A', 'night': '10161C'}[tod]
    bpy.ops.mesh.primitive_plane_add(size=3000, location=(0, 400, base_z))
    g = bpy.context.object
    g.name = 'FarGround'
    g.data.materials.append(wmat('farground', gnd if era != 'ww2' or rng.random() < .65 else '2C4C66', .95))
    g.visible_shadow = False
    bag = rng.randint(3, 6)
    for i in range(bag):
        x = rng.uniform(-70, 70)
        y = rng.uniform(40, 150)
        z = rng.uniform(-20, 60)
        if era == 'ww2':
            kd = 'bomber' if (var % 2 == 0 and i % 2 == 0) else 'fighter'
            vehicle(kd, x, y, rng.uniform(-.5, .5) + 1.57, z=z, rng=rng, nation=_veh_nation(era, i % 2), tilt=(rng.uniform(-.2, .2), rng.uniform(-.25, .25)))
        else:
            vehicle('helicopter', x, y, rng.uniform(-.5, .5) + 1.57, z=z, rng=rng, nation=_veh_nation(era, 0), tilt=(rng.uniform(-.1, .1), rng.uniform(-.2, .2)))
    if era == 'ww2' and rng.random() < .8:
        smoke_col(rng.uniform(-40, 40), rng.uniform(60, 110), rng, 18, 2.2, lift=.4)
    return True


# ================================================================================================ SÂN BAY / BÃI ĐỔ TRỰC THĂNG
def build_airfield(tod, rng, era, var):
    modern = era in ('ww2', 'vietnam')
    if era == 'vietnam' or var % 2 == 1:
        pad = pbr('green_metal_rust', 2.0, tint='5A6044', amt=.85, bump=.4, vary=.2)       # tấm thép PSP
    else:
        pad = pbr('concrete_wall_008', 3.0, tint='B8B4AA', amt=.5, bump=.4, vary=.3)
    terrain(rng, pbr('dry_ground_01', 2.6, tint='8C7753', amt=.74, bump=.5, vary=.28), flat=14., amp=.5, seed=rng.uniform(0, 9))
    mb = MB()
    mb.box((0, 18, .02), (60, 36, .05), pad)
    mb.box((0, 0, .03), (80, 7, .05), pad)
    o = mb.obj('Apron')
    if era == 'ww2':
        hang = MB()
        hm = wmat('hangar', '8A8A78', .75, .3)
        hang.prism([(-14, 0), (14, 0), (14, 5.5), (10, 9), (0, 10.8), (-10, 9), (-14, 5.5)], 0, 28, hm)
        hang.box((0, -.05, 3.6), (22, .12, 7.2), wmat('dark', '16160F', .9))
        hang.xform((rng.choice((-24, 24)), 32, 0), (0, 0, rng.uniform(-.2, .2)))
        hang.obj('Hangar')
    nat_a, nat_b = _veh_nation(era, 0), _veh_nation(era, 1)
    n = rng.randint(3, 5)
    for i in range(n):
        x = -26 + i * (52 / max(1, n - 1)) + rng.uniform(-3, 3)
        y = rng.uniform(10, 24)
        nat = nat_a if rng.random() < .7 else nat_b
        if era == 'vietnam':
            vehicle('helicopter', x, y, rng.uniform(0, 6.28), rng=rng, nation=nat)
        else:
            kd = 'bomber' if rng.random() < .28 else 'fighter'
            vehicle(kd, x, y, rng.uniform(-.8, .8) + 1.5708 * rng.choice((0, 1)), rng=rng, nation=nat)
    for i in range(rng.randint(2, 4)):
        vehicle(rng.choice(('truck', 'jeep', 'howitzer')) if i else 'truck', rng.uniform(-14, 14), rng.uniform(5, 9), rng.uniform(-.5, .5) + (0 if rng.random() < .5 else 3.14), rng=rng, nation=nat_a)
    crate_stack(rng, rng.uniform(-8, 8), 4.8, 4, 1.8)
    for k in range(rng.randint(2, 3)):
        sandbag_ring = MB()
        cx, cy = rng.uniform(-30, 30), rng.uniform(14, 28)
        for a in range(10):
            ang = a * .628
            sandbag_ring.box((cx + math.cos(ang) * 4.6, cy + math.sin(ang) * 3.2, .5), (1.2, .6, 1.0), wmat('bag', '9B8760', .95), rot=(0, 0, ang + 1.57))
        sandbag_ring.obj('Revetment')
    if modern:
        flag_pole(-18, 6, 6, 'a', side_col('a', 0), pbr('bark_brown_02', 1.2, antitile=False, bump=.6, vary=.15), .9)
        smoke_col(rng.uniform(-30, 30), rng.uniform(40, 70), rng, 10, 1.6)
    far_hills(rng, tod, y=70, height=14, n=2)
    _trees(rng, 14, (-50, 50), (40, 70), (7, 11), 'mix')
    return True


# ================================================================================================ LÀNG MẠC
def build_village(tod, rng, era, var):
    ground = {'ww2': pbr('leafy_grass', 3.0, tint='7FB052', amt=1., bump=.55, vary=.38), 'vietnam': pbr('red_laterite_soil_stones', 2.4, bump=.6, vary=.3)}.get(era, pbr('dry_ground_01', 2.6, tint='8C7753', amt=.74, bump=.5, vary=.28))
    terrain(rng, ground, flat=4.0, amp=.45, seed=rng.uniform(0, 9))
    road = pbr('brown_mud_02', 2.0, tint='B8A488', amt=.7, bump=.6, vary=.3)
    mb = MB()
    mb.box((0, 8, .015), (5.0, 60, .02), road)
    mb.obj('Road')
    if era == 'vietnam':
        for i in range(rng.randint(5, 8)):
            x = rng.choice((-1, 1)) * rng.uniform(5, 18)
            house(x, rng.uniform(8, 24), rng.uniform(4.0, 6.0), rng.uniform(3.4, 4.6), rng.uniform(-.3, .3) + (1.57 if x < 0 else -1.57) * 0, rng, 'stilts')
        for i in range(26):
            palm(rng.uniform(-30, 30), rng.uniform(5, 34), rng.uniform(7, 11), rng)
        for k in range(rng.randint(3, 5)):      # ruộng lúa
            cx, cy = rng.uniform(-24, 24), rng.uniform(22, 38)
            wm = water_mat('3E4A28', '6E8046', .1, 3.0, .15)
            mbp = MB()
            mbp.box((cx, cy, -.02), (10, 7, .04), wm)
            mbp.obj('Paddy')
        scatter(rng, 18, (-28, 28), (6, 30), lambda x, y: bush(x, y, rng.uniform(.9, 1.6), fern=rng.random() < .5))
    else:
        style = 'eu' if era == 'ww2' else rng.choice(('timber', 'thatch'))
        for i in range(rng.randint(6, 9)):
            x = rng.choice((-1, 1)) * rng.uniform(6, 22)
            house(x, rng.uniform(8, 26), rng.uniform(5.0, 8.5), rng.uniform(4.5, 6.5), (1.57 if x < 0 else -1.57) + rng.uniform(-.25, .25), rng, style)
        if era == 'ww2' or var % 2 == 0:
            church(rng.choice((-17, 17)), rng.uniform(24, 32), rng.uniform(-.2, .2), rng)
        # tường đá thấp, xe ngựa, đống rơm, giếng
        for k in range(rng.randint(2, 4)):
            m2 = MB()
            x0 = rng.uniform(-24, 18)
            m2.box((x0, rng.uniform(5, 9), .5), (rng.uniform(5, 10), .5, 1.0), wmat('stone', '8A8478', .95))
            m2.obj('Wall')
        for k in range(2):
            vehicle('cart', rng.uniform(-14, 14), rng.uniform(6, 12), rng.uniform(0, 6.28), rng=rng, nation='a')
        if era == 'ww2' and rng.random() < .6:
            vehicle(rng.choice(('tank', 'truck')), rng.uniform(-12, 12), rng.uniform(12, 20), rng.uniform(-.6, .6) + 1.57, rng=rng, nation=_veh_nation(era, rng.randint(0, 1)), wreck=rng.random() < .5)
        _trees(rng, 16, (-34, 34), (10, 40), (6, 11), 'broad')
    smoke_col(rng.uniform(-14, 14), rng.uniform(12, 24), rng, 8, 1.2)
    far_hills(rng, tod, y=62, height=12, n=2)
    return True


# ================================================================================================ ĐỒI NÚI
def build_mountain(tod, rng, era, var):
    snowy = var % 3 == 2 or tod == 'night' and rng.random() < .3
    rock = pbr('rock_boulder_cracked', 2.4, tint='B8B2A6' if not snowy else 'D8DCE0', amt=.5 if not snowy else .8, bump=.9, vary=.3)
    terrain(rng, rock if not snowy else _mat_snow(), flat=3.6, amp=3.4 + rng.uniform(0, 1.6), seed=rng.uniform(0, 30), raise_=(6, 30, rng.uniform(8, 14)), y1=60)
    for i in range(rng.randint(9, 14)):
        place(rng.choice(('rock_07', 'rock_09')), rng.uniform(-24, 24), rng.uniform(5, 32), -.3, rng.uniform(0, 6.28), rng.uniform(3, 9))
    for i in range(rng.randint(10, 20)):
        place(rng.choice(('rock_07', 'rock_09')), rng.uniform(-9, 9), rng.uniform(-6, -.8), -.05, rng.uniform(0, 6.28), rng.uniform(.4, 1.2))
    _trees(rng, 20 if not snowy else 12, (-40, 40), (8, 40), (6, 12), 'pine')
    far_hills(rng, tod, snow=True, rocky=True, y=60., height=34., n=3)
    if era in ('ww2', 'vietnam') and rng.random() < .5:
        sandbag_pos = MB()
        sandbags_row(sandbag_pos, -4, 5, 5.6, 0, 3, rng, [wmat('bag', '9B8760', .95), wmat('bag2', '85785A', .95)])
        sandbag_pos.obj('Sangar')
    elif era in ('ancient', 'fiction') and rng.random() < .6:
        mbw = MB()
        for i in range(24):
            mbw.cyl((-9 + i * .8, 6.0, 0), (-9 + i * .8, 6.0, 2.0 + rng.uniform(-.3, .3)), .13, .1, m=wmat('stake', '5A4630', .9), seg=7)
        mbw.obj('Palisade')
    flag_pole(rng.choice((-10, 10)), 7.0, 5.2, 'a', side_col('a', 0), pbr('bark_brown_02', 1.2, antitile=False, bump=.6, vary=.15), .9)
    smoke_col(rng.uniform(-20, 20), rng.uniform(18, 34), rng, 10, 1.4)
    return True


# ================================================================================================ BÃI BIỂN ĐỔ BỘ
def build_beach(tod, rng, era, var):
    sand = pbr('coast_sand_01', 2.6, bump=.6, vary=.3)
    terrain(rng, sand, flat=6.0, amp=.5, seed=rng.uniform(0, 9), y1=22)
    shore_y = rng.uniform(15, 20)
    water(rng, z=-.30, x0=-140, x1=140, y0=shore_y, y1=400, mat=water_mat('1C5260', '5FA0A0', .05, .5), amp=.12, seed=rng.uniform(0, 9))
    mbs = MB()
    mbs.box((0, shore_y - .4, -.1), (140, 1.6, .06), wmat('foam', 'D8E4E4', .6))
    mbs.obj('Shoreline')
    nat = _veh_nation(era, 0)
    if era in ('ww2', 'vietnam'):
        for i in range(rng.randint(2, 4)):
            vehicle('landing_craft', rng.uniform(-40, 40), shore_y + rng.uniform(-1, 8), rng.uniform(-.15, .15) + 1.5708 * 0, rng=rng, nation=nat, z=-.4)
        for i in range(rng.randint(5, 9)):      # nhím chống đổ bộ
            x, y = rng.uniform(-22, 22), rng.uniform(8, 16)
            mbh = MB()
            for a in range(3):
                mbh.cyl((0, 0, 0), (math.cos(a * 2.09) * .8, math.sin(a * 2.09) * .8, 1.2), .05, m=wmat('iron', '3A3B3E', .5, .8), seg=5)
            mbh.xform((x, y, .5), (rng.uniform(-.3, .3), rng.uniform(-.3, .3), rng.uniform(0, 6)), 1.2)
            mbh.obj('Hedgehog')
        barbed_wire(-14, 14, 4.2, rng, pbr('pine_bark', 1.2, antitile=False, bump=.6, vary=.12), None)
        if era == 'vietnam':
            for i in range(14):
                palm(rng.uniform(-40, 40), rng.uniform(-2, 8) + (i % 3) * 5, rng.uniform(7, 11), rng)
        else:
            for sx in (-1, 1):          # mỏm đá ở hai đầu bãi, bãi trống ở giữa nhìn ra biển
                for j in range(rng.randint(4, 7)):
                    place(rng.choice(('rock_07', 'rock_09')), sx * rng.uniform(26, 44), rng.uniform(2, 20), -.4, rng.uniform(0, 6.28), rng.uniform(4, 9))
            for i in range(rng.randint(3, 5)):          # tàu lớn ngoài khơi
                vehicle(rng.choice(('destroyer', 'destroyer', 'landing_craft')), rng.uniform(-90, 90), shore_y + rng.uniform(110, 190), 1.5708 + rng.uniform(-.2, .2), z=-.3, rng=rng, nation=nat)
        smoke_col(rng.uniform(-30, 30), shore_y + rng.uniform(30, 60), rng, 10, 1.8)
    else:
        for i in range(rng.randint(2, 3)):
            vehicle(rng.choice(('galley', 'longship')), rng.uniform(-60, 60), shore_y + rng.uniform(4, 18), 1.5708 * rng.choice((0, 1)) + rng.uniform(-.3, .3), rng=rng, nation='a', z=-.3, side_hex=rng.choice(('9A3B35', '2F5D8A')))
        for i in range(10):
            place('kite_shield', rng.uniform(-10, 10), rng.uniform(6, 13), .02, rng.uniform(0, 6.28), 1.0, rng.uniform(-1.2, -1.45), 0)
        _trees(rng, 8, (-40, 40), (26, 40), (6, 9), 'broad')
    far_hills(rng, tod, y=140., height=18., n=1, col='4A6A5C')
    return True


# ================================================================================================ SA MẠC
def build_desert(tod, rng, era, var):
    sand = pbr('coast_sand_01', 2.8, tint='D8B982', amt=.55, bump=.5, vary=.35)
    terrain(rng, sand, flat=3.4, amp=2.6, seed=rng.uniform(0, 9), y1=52)
    for i in range(rng.randint(10, 18)):
        place(rng.choice(('rock_07', 'rock_09')), rng.uniform(-28, 28), rng.uniform(6, 40), -.2, rng.uniform(0, 6.28), rng.uniform(1.6, 5.0))
    scatter(rng, 30, (-30, 30), (3, 36), lambda x, y: bush(x, y, rng.uniform(.5, 1.0)))
    nat = _veh_nation(era, 0)
    if era in ('ww2', 'vietnam'):
        for i in range(rng.randint(1, 3)):
            vehicle(rng.choice(('tank', 'truck', 'jeep', 'halftrack')), rng.uniform(-18, 18), rng.uniform(9, 24), rng.uniform(-.8, .8) + 1.57 * rng.choice((0, 1)), rng=rng, nation=_veh_nation(era, rng.randint(0, 1)), wreck=rng.random() < .45)
        for i in range(rng.randint(1, 3)):
            tent(rng.uniform(-24, 24), rng.uniform(12, 26), rng.choice(('ridge', 'pyramid', 'pup')), rng, rng.uniform(0, 6), era=era, col=rng.choice(('B9A67A', 'A8956A', 'C2B088')))
        smoke_col(rng.uniform(-20, 20), rng.uniform(16, 30), rng, 10, 1.6)
    else:
        for i in range(rng.randint(2, 4)):
            tent(rng.uniform(-24, 24), rng.uniform(10, 26), rng.choice(('pavilion', 'bell', 'ridge')), rng, rng.uniform(0, 6), era=era, col=rng.choice(('B9A67A', 'C2B088', 'A8956A')), side_col=rng.choice(('9A3B35', '2F5D8A', 'C8B890')))
        vehicle('catapult', rng.uniform(-12, 12), rng.uniform(14, 22), rng.uniform(0, 6.28), rng=rng, nation='a')
    if rng.random() < .5:
        for i in range(rng.randint(3, 6)):
            palm(rng.uniform(-6, 6) + 22, rng.uniform(16, 24) + (i % 2) * 2, rng.uniform(7, 10), rng)
    far_hills(rng, tod, rocky=True, y=70, height=14, n=2, col='B79E74')
    return True


# ================================================================================================ ĐỒNG TUYẾT
def build_snow(tod, rng, era, var):
    snow = _mat_snow()
    terrain(rng, snow, flat=3.4, amp=1.4, seed=rng.uniform(0, 9), y1=50)
    _trees(rng, 26, (-40, 40), (8, 40), (6, 11), 'pine')
    for i in range(rng.randint(6, 10)):            # đụn tuyết
        mb = MB()
        mb.sph((rng.uniform(-18, 18), rng.uniform(5, 20), 0), rng.uniform(1.2, 3), snow, 10, sc=(1.6, 1.0, .35))
        mb.obj('Drift')
    nat = _veh_nation(era, 0)
    if era in ('ww2', 'vietnam'):
        if rng.random() < .7:
            vehicle(rng.choice(('tank', 'truck', 'halftrack')), rng.uniform(-14, 14), rng.uniform(10, 22), rng.uniform(-.6, .6) + 1.57, rng=rng, nation=_veh_nation(era, rng.randint(0, 1)), wreck=rng.random() < .35)
        for i in range(rng.randint(1, 3)):
            tent(rng.uniform(-24, 24), rng.uniform(10, 26), rng.choice(('ridge', 'pyramid', 'pup')), rng, rng.uniform(0, 6), era=era, col=rng.choice(('D8DCD8', 'C8CCC0', '9AA08A')))
        barbed_wire(-12, 12, 6.0, rng, pbr('pine_bark', 1.2, antitile=False, bump=.6, vary=.12), None)
    else:
        for i in range(rng.randint(2, 3)):
            tent(rng.uniform(-22, 22), rng.uniform(10, 24), rng.choice(('pavilion', 'ridge', 'bell')), rng, rng.uniform(0, 6), era=era, col='D8DCD8', side_col=rng.choice(('9A3B35', '2F5D8A')))
    fire_smoke(rng, rng.uniform(-8, 8), rng.uniform(6, 10), 1.3, big=False)
    far_hills(rng, tod, snow=True, y=64, height=24, n=2)
    return True


# ================================================================================================ SÔNG VÀ CẦU
def build_river(tod, rng, era, var):
    grass = pbr('leafy_grass', 3.2, tint='86AA56', amt=.92, bump=.5, vary=.30)
    terrain(rng, grass, flat=3.6, amp=.5, seed=rng.uniform(0, 9), y1=14)
    ry0, ry1 = 9.0, rng.uniform(19, 25)
    water(rng, z=-.5, x0=-120, x1=120, y0=ry0, y1=ry1, mat=water_mat('1E3A34', '4F7A66', .06, .45), amp=.04, step=2.0)
    far = pbr('leafy_grass', 3.0, tint='86AA56', amt=.92, bump=.5, vary=.30)
    mbf = MB()
    mbf.box((0, ry1 + 22, -.3), (240, 44, .5), far)
    mbf.obj('FarBank')
    bridge = MB()
    wood = pbr('weathered_planks', 1.4, bump=.7, vary=.20)
    if era in ('ww2', 'vietnam') and var % 2 == 0:
        bridge.box((0, (ry0 + ry1) / 2, .6), (4.0, ry1 - ry0 + 5, .3), wood)
        for sgn in (-1, 1):
            bridge.box((sgn * 1.9, (ry0 + ry1) / 2, 1.2), (.15, ry1 - ry0 + 5, .9), wood)
        for yy in range(int(ry0), int(ry1), 3):
            for sgn in (-1, 1):
                bridge.cyl((sgn * 1.6, yy, -.6), (sgn * 1.6, yy, .6), .12, m=wmat('piling', '4A3A2A', .9), seg=6)
        bridge.xform((rng.uniform(-10, 10), 0, 0), (0, 0, 1.5708 * 0))
    else:
        bridge.prism([(-2.2, .4), (2.2, .4), (2.4, .8), (-2.4, .8)], ry0 - 2.5, ry1 + 2.5, wood)
        for yy in range(int(ry0), int(ry1), 4):
            for sgn in (-1, 1):
                bridge.cyl((sgn * 1.9, yy, -.7), (sgn * 1.9, yy, .6), .15, m=wmat('piling', '4A3A2A', .9), seg=6)
        bridge.xform((rng.uniform(-8, 8), 0, 0))
    bridge.obj('Bridge', bevel=.02)
    scatter(rng, 40, (-40, 40), (4, 9), lambda x, y: bush(x, y, rng.uniform(.8, 1.5), fern=rng.random() < .6))
    _trees(rng, 18, (-44, 44), (ry1 + 4, ry1 + 24), (7, 12), 'mix')
    if era in ('ww2', 'vietnam') and rng.random() < .5:
        vehicle('patrol_boat' if era == 'vietnam' else 'landing_craft', rng.uniform(-14, 14), (ry0 + ry1) / 2, 1.5708, z=-.5, rng=rng, nation=_veh_nation(era, 0))
    elif era in ('ancient', 'fiction'):
        vehicle('longship', rng.uniform(-14, 14), (ry0 + ry1) / 2, 1.5708, z=-.4, rng=rng, nation='a')
    smoke_col(rng.uniform(-20, 20), rng.uniform(ry1 + 8, ry1 + 20), rng, 8, 1.2)
    far_hills(rng, tod, y=ry1 + 36, height=16, n=2)
    return True


NEW_PLACES = {'sea': build_sea, 'sky': build_sky, 'airfield': build_airfield, 'hamlet': build_village, 'mountain': build_mountain,
              'landing': build_beach, 'desert': build_desert, 'snow': build_snow, 'river': build_river}


# ================================================================================================ ĐỊA HÌNH CÓ ĐỒI + VẬT LIỆU THEO ĐỘ DỐC
def _hexmul(hexcol, k):
    c = _rgb(hexcol)
    return '%02X%02X%02X' % tuple(max(0, min(255, int(round((v ** (1 / 2.2)) * k * 255)))) for v in c[:3])


def _tex_out(nt, geo, name, tile, tint=None, amt=1.):
    """Ảnh vật liệu chiếu theo toạ độ thế giới, trộn hai cỡ ô để không lộ ô vuông lặp."""
    d = ENV / 'textures' / name
    f = d / f'{name}_diff.jpg'
    if not f.exists():
        f = d / f'{name}_diff.png'
    outs = []
    for sc, rot in ((tile, 0.), (tile * 2.63, .64)):
        mp = nt.nodes.new('ShaderNodeMapping')
        mp.inputs['Scale'].default_value = (1 / sc,) * 3
        mp.inputs['Rotation'].default_value = (0, 0, rot)
        nt.links.new(geo.outputs['Position'], mp.inputs['Vector'])
        n = nt.nodes.new('ShaderNodeTexImage')
        n.image = _load(f, 'sRGB')
        n.projection = 'BOX'
        n.projection_blend = .25
        nt.links.new(mp.outputs['Vector'], n.inputs['Vector'])
        outs.append(n.outputs['Color'])
    nz = nt.nodes.new('ShaderNodeTexNoise')
    nz.inputs['Scale'].default_value = .18
    nz.inputs['Detail'].default_value = 2.
    nt.links.new(geo.outputs['Position'], nz.inputs['Vector'])
    mx = nt.nodes.new('ShaderNodeMixRGB')
    nt.links.new(nz.outputs['Fac'], mx.inputs['Fac'])
    nt.links.new(outs[0], mx.inputs['Color1'])
    nt.links.new(outs[1], mx.inputs['Color2'])
    col = mx.outputs['Color']
    if tint:
        mt = nt.nodes.new('ShaderNodeMixRGB')
        mt.blend_type = 'MULTIPLY'
        mt.inputs['Fac'].default_value = amt
        mt.inputs['Color2'].default_value = _rgb(tint)
        nt.links.new(col, mt.inputs['Color1'])
        col = mt.outputs['Color']
    return col


def _proc_out(nt, geo, hexa, hexb, scale):
    """Màu xa không dùng ảnh: nhiễu cỡ tán cây giữa hai màu (đậm / nhạt)."""
    nz = nt.nodes.new('ShaderNodeTexNoise')
    nz.inputs['Scale'].default_value = scale
    nz.inputs['Detail'].default_value = 7.
    nz.inputs['Roughness'].default_value = .62
    nt.links.new(geo.outputs['Position'], nz.inputs['Vector'])
    rp = nt.nodes.new('ShaderNodeValToRGB')
    rp.color_ramp.elements[0].position = .32
    rp.color_ramp.elements[1].position = .68
    rp.color_ramp.elements[0].color = (*_rgb(hexa)[:3], 1)
    rp.color_ramp.elements[1].color = (*_rgb(hexb)[:3], 1)
    nt.links.new(nz.outputs['Fac'], rp.inputs['Fac'])
    return rp.outputs['Color']


def slope_mat(low, high, steep=(.62, .86), snow=None, snow_soft=6., haze=None, amt=0., bump=.5, rough=.93, key=None):
    """Vật liệu sườn đồi: chỗ thoải là đất/cỏ/rừng (low), chỗ dốc là đá (high), trên đường tuyết có tuyết, xa thì nhuốm sương.
    low/high = (tên_ảnh, tile, tint, amt) hoặc ('proc', hexA, hexB, scale)."""
    k = ('slope', str(low), str(high), steep, snow, haze, round(amt, 3), bump)
    if k in _WM:
        return _WM[k]
    m = bpy.data.materials.new('slope')
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes['Principled BSDF']
    geo = nt.nodes.new('ShaderNodeNewGeometry')

    def side(spec):
        if spec[0] == 'proc':
            return _proc_out(nt, geo, spec[1], spec[2], spec[3])
        return _tex_out(nt, geo, spec[0], spec[1], spec[2] if len(spec) > 2 else None, spec[3] if len(spec) > 3 else 1.)

    lo, hi = side(low), side(high)
    nz = nt.nodes.new('ShaderNodeTexNoise')
    nz.inputs['Scale'].default_value = .35
    nz.inputs['Detail'].default_value = 5.
    nt.links.new(geo.outputs['Position'], nz.inputs['Vector'])
    sep = nt.nodes.new('ShaderNodeSeparateXYZ')
    nt.links.new(geo.outputs['Normal'], sep.inputs['Vector'])
    sub = nt.nodes.new('ShaderNodeMath')
    sub.operation = 'SUBTRACT'
    sub.inputs[1].default_value = .5
    nt.links.new(nz.outputs['Fac'], sub.inputs[0])
    mul = nt.nodes.new('ShaderNodeMath')
    mul.operation = 'MULTIPLY'
    mul.inputs[1].default_value = .38
    nt.links.new(sub.outputs[0], mul.inputs[0])
    add = nt.nodes.new('ShaderNodeMath')
    add.operation = 'ADD'
    nt.links.new(sep.outputs['Z'], add.inputs[0])
    nt.links.new(mul.outputs[0], add.inputs[1])
    st = nt.nodes.new('ShaderNodeMapRange')
    st.inputs['From Min'].default_value = steep[0]
    st.inputs['From Max'].default_value = steep[1]
    st.inputs['To Min'].default_value = 1.
    st.inputs['To Max'].default_value = 0.
    nt.links.new(add.outputs[0], st.inputs['Value'])
    mx = nt.nodes.new('ShaderNodeMixRGB')
    nt.links.new(st.outputs['Result'], mx.inputs['Fac'])
    nt.links.new(lo, mx.inputs['Color1'])
    nt.links.new(hi, mx.inputs['Color2'])
    col = mx.outputs['Color']
    if snow is not None:
        sepp = nt.nodes.new('ShaderNodeSeparateXYZ')
        nt.links.new(geo.outputs['Position'], sepp.inputs['Vector'])
        jit = nt.nodes.new('ShaderNodeMath')
        jit.operation = 'MULTIPLY_ADD'
        jit.inputs[1].default_value = snow_soft * 1.6
        jit.inputs[2].default_value = -snow_soft * .8
        nt.links.new(nz.outputs['Fac'], jit.inputs[0])
        zz = nt.nodes.new('ShaderNodeMath')
        zz.operation = 'ADD'
        nt.links.new(sepp.outputs['Z'], zz.inputs[0])
        nt.links.new(jit.outputs[0], zz.inputs[1])
        sm = nt.nodes.new('ShaderNodeMapRange')
        sm.inputs['From Min'].default_value = snow
        sm.inputs['From Max'].default_value = snow + snow_soft
        nt.links.new(zz.outputs[0], sm.inputs['Value'])
        sf = nt.nodes.new('ShaderNodeMath')            # tuyết bám ít trên sườn dốc
        sf.operation = 'MULTIPLY'
        inv = nt.nodes.new('ShaderNodeMath')
        inv.operation = 'MULTIPLY_ADD'
        inv.inputs[1].default_value = -.65
        inv.inputs[2].default_value = 1.
        nt.links.new(st.outputs['Result'], inv.inputs[0])
        nt.links.new(sm.outputs['Result'], sf.inputs[0])
        nt.links.new(inv.outputs[0], sf.inputs[1])
        ms = nt.nodes.new('ShaderNodeMixRGB')
        ms.inputs['Color2'].default_value = (*_rgb('EEF2F8')[:3], 1)
        nt.links.new(sf.outputs[0], ms.inputs['Fac'])
        nt.links.new(col, ms.inputs['Color1'])
        col = ms.outputs['Color']
    if haze and amt > 0:
        mh = nt.nodes.new('ShaderNodeMixRGB')
        mh.inputs['Fac'].default_value = min(1., amt)
        mh.inputs['Color2'].default_value = (*_rgb(haze)[:3], 1)
        nt.links.new(col, mh.inputs['Color1'])
        col = mh.outputs['Color']
    nt.links.new(col, b.inputs['Base Color'])
    b.inputs['Roughness'].default_value = rough
    for kk in ('Specular IOR Level', 'Specular'):
        if kk in b.inputs:
            b.inputs[kk].default_value = .08
    if bump:
        n2 = nt.nodes.new('ShaderNodeTexNoise')
        n2.inputs['Scale'].default_value = 4.5
        n2.inputs['Detail'].default_value = 8.
        nt.links.new(geo.outputs['Position'], n2.inputs['Vector'])
        bp = nt.nodes.new('ShaderNodeBump')
        bp.inputs['Strength'].default_value = bump
        bp.inputs['Distance'].default_value = .3
        nt.links.new(n2.outputs['Fac'], bp.inputs['Height'])
        nt.links.new(bp.outputs['Normal'], b.inputs['Normal'])
    _WM[k] = m
    return m


def hf_terrain(name, xs, ys, hfun, mat):
    bm = bmesh.new()
    grid = []
    for y in ys:
        grid.append([bm.verts.new((x, y, hfun(x, y))) for x in xs])
    for j in range(len(ys) - 1):
        for i in range(len(xs) - 1):
            bm.faces.new((grid[j][i], grid[j][i + 1], grid[j + 1][i + 1], grid[j + 1][i]))
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    o = bpy.data.objects.new(name, me)
    S.collection.objects.link(o)
    smooth(o)
    o.data.materials.append(mat)
    return o


def _axis(a, b, fine, coarse, lo, hi):
    """Lưới không đều: mịn trong [lo,hi], thô ngoài đó."""
    out, v = [], a
    while v < b:
        out.append(round(v, 3))
        v += fine if lo <= v < hi else coarse
    out.append(b)
    return out


def _ridged(x, y, k, seed, ox=0.):
    return 1. - abs(_noise.fractal(Vector((x * k + ox, y * k, seed)), .8, 2.0, 4)) * 1.8


def _canopy(mat, snow_h=None, rocky=False, layer=0):
    """Tán rừng vẽ bằng nút shader (không cần hình khối): ô Voronoi là các tán cây — giữa tán sáng, khe giữa các tán tối, thêm lớp tán nhỏ và gồ ghề pháp tuyến.
    Nhân vào màu hiện có của sườn đồi (đã nhuốm sương), nên xa dần thì mờ dần như thật."""
    if getattr(mat, '_canopy_done', False) or mat.get('canopy'):
        return
    mat['canopy'] = 1
    nt = mat.node_tree
    b = nt.nodes['Principled BSDF']
    ins = b.inputs['Base Color']
    if not ins.links:
        return
    src = ins.links[0].from_socket
    N, L = nt.nodes.new, nt.links.new
    tc = N('ShaderNodeTexCoord')
    v1 = N('ShaderNodeTexVoronoi')
    v1.inputs['Scale'].default_value = .20 / (1. + .35 * layer)
    v1.inputs['Randomness'].default_value = 1.
    L(tc.outputs['Object'], v1.inputs['Vector'])
    v2 = N('ShaderNodeTexVoronoi')
    v2.inputs['Scale'].default_value = .62 / (1. + .35 * layer)
    L(tc.outputs['Object'], v2.inputs['Vector'])
    mix = N('ShaderNodeMath')
    mix.operation = 'MULTIPLY_ADD'
    mix.inputs[1].default_value = .35
    L(v2.outputs['Distance'], mix.inputs[0])
    L(v1.outputs['Distance'], mix.inputs[2])
    # mảng rừng cỡ chục mét: chỗ rừng rậm tối, chỗ thưa/rừng non sáng ngả vàng — sườn đồi xa không còn một màu phẳng
    st = N('ShaderNodeTexNoise')
    st.inputs['Scale'].default_value = .045
    st.inputs['Detail'].default_value = 5.
    st.inputs['Roughness'].default_value = .6
    L(tc.outputs['Object'], st.inputs['Vector'])
    sr = N('ShaderNodeValToRGB')
    sr.color_ramp.elements[0].position = .32
    sr.color_ramp.elements[0].color = (.62, .70, .56, 1.)
    sr.color_ramp.elements[1].position = .68
    sr.color_ramp.elements[1].color = (1.28, 1.22, .92, 1.)
    L(st.outputs['Fac'], sr.inputs['Fac'])
    rp = N('ShaderNodeValToRGB')
    rp.color_ramp.elements[0].position = .0
    rp.color_ramp.elements[0].color = (1.22, 1.22, 1.15, 1.)
    rp.color_ramp.elements[1].position = .95
    rp.color_ramp.elements[1].color = (.30, .34, .28, 1.)
    L(mix.outputs[0], rp.inputs['Fac'])
    mc = N('ShaderNodeMixRGB')
    mc.blend_type = 'MULTIPLY'
    mc.inputs['Fac'].default_value = (.55 if rocky else .92) * (1. - .22 * layer)
    L(src, mc.inputs['Color1'])
    sm2 = N('ShaderNodeMixRGB')
    sm2.blend_type = 'MULTIPLY'
    sm2.inputs['Fac'].default_value = 1.
    L(rp.outputs['Color'], sm2.inputs['Color1'])
    L(sr.outputs['Color'], sm2.inputs['Color2'])
    L(sm2.outputs['Color'], mc.inputs['Color2'])
    # chỉ chỗ thoải mới có rừng: sườn dốc giữ màu đá
    geo = N('ShaderNodeNewGeometry')
    sep = N('ShaderNodeSeparateXYZ')
    L(geo.outputs['Normal'], sep.inputs['Vector'])
    mr = N('ShaderNodeMapRange')
    mr.inputs['From Min'].default_value = .62
    mr.inputs['From Max'].default_value = .84
    mr.inputs['To Min'].default_value = 0.
    mr.inputs['To Max'].default_value = 1.
    mr.clamp = True
    L(sep.outputs['Z'], mr.inputs['Value'])
    mf = N('ShaderNodeMixRGB')
    L(mr.outputs['Result'], mf.inputs['Fac'])
    L(src, mf.inputs['Color1'])
    L(mc.outputs['Color'], mf.inputs['Color2'])
    L(mf.outputs['Color'], ins)
    # gồ ghề: tán cao hơn khe
    bp = N('ShaderNodeBump')
    bp.inputs['Strength'].default_value = .9
    bp.inputs['Distance'].default_value = 1.2
    inv = N('ShaderNodeMath')
    inv.operation = 'SUBTRACT'
    inv.inputs[0].default_value = 1.
    L(mix.outputs[0], inv.inputs[1])
    L(inv.outputs[0], bp.inputs['Height'])
    if b.inputs['Normal'].links:
        L(b.inputs['Normal'].links[0].from_socket, bp.inputs['Normal'])
    L(bp.outputs['Normal'], b.inputs['Normal'])


def far_hills(rng, tod, snow=False, rocky=False, y=60., height=22., col='42623B', n=2):
    """Dãy đồi/núi xa nhiều lớp: lưới độ cao thật (sống núi, khe, sườn dốc lộ đá), rừng chấm theo tán cây, xa thì nhuốm sương, trên cao có tuyết."""
    haze_far = {'morning': 'A6AEB2', 'day': '9AA8B2', 'evening': 'C2977E', 'night': '18203A'}[tod]
    for i in range(n):
        y0 = y + i * 34
        hh = height * (1 + .45 * i)
        seed = rng.uniform(1, 60)
        amt = .10 + .17 * i + (.05 if tod == 'morning' else 0.)
        if rocky and not snow:
            low = ('proc', _hexmul(col, .62), _hexmul(col, 1.1), .15)
        else:
            low = ('proc', _hexmul(col, .52), _hexmul(col, 1.15), .20)
        high = ('proc', '55504A', '8C867A', .45)
        mat = slope_mat(low, high, steep=(.55, .80), snow=(hh * .52 if snow else None), snow_soft=max(3., hh * .12), haze=haze_far, amt=amt, bump=.9)

        def hf(x, yy, y0=y0, hh=hh, seed=seed, rocky=rocky):
            t = (yy - (y0 - 10)) / 70.
            prof = smoothstep(0., .42, t)
            big = .5 + .5 * _noise.fractal(Vector((x * .011, yy * .011, seed)), .9, 2.1, 4)
            rg = max(0., _ridged(x, yy, .017, seed + 3, 5.))
            det = _noise.fractal(Vector((x * .09, yy * .09, seed + 9)), .8, 2., 4)
            gul = max(0., _ridged(x, yy, .052, seed + 5., 3.))          # khe suối và sống núi nhỏ cắt dọc sườn
            h = hh * prof * (.22 + .5 * big + (.6 if rocky else .38) * rg + .16 * gul * gul) + det * hh * .08 * prof
            return max(-2.5, -2.5 + (h + 2.5) * 1.0) if t > 0 else -2.5

        xs = [-190 + 2.5 * k for k in range(0, 153)]
        ys = [y0 - 10 + 2. * j for j in range(0, 39)]
        hf_terrain('FarHills', xs, ys, hf, mat)
        if not rocky or not snow:
            _canopy(mat, snow_h=(hh * .5 if snow else None), rocky=rocky, layer=i)


def _gz_from(fn):
    global GZ
    GZ = fn


def _near_h(x, y, seed, flat, amp):
    f = smoothstep(flat, flat + 3.5, y)
    return (_noise.fractal(Vector((x * .09, y * .09, seed)), .9, 2.1, 4) * amp + _noise.fractal(Vector((x * .5, y * .5, seed + 9.)), .8, 2., 3) * .045) * f


def build_mountain(tod, rng, era, var):
    snowy = era != 'vietnam' and (var % 3 == 2 or (tod == 'night' and rng.random() < .3))
    if snowy:
        TREE_SEASON[0] = 'winter'      # cây trụi lá, cỏ khô vàng nhạt trên nền tuyết
    seed = rng.uniform(0, 30)
    H = rng.uniform(24, 36)
    flat = 3.8

    def hfun(x, y):
        r = smoothstep(9, 80, y)
        big = .5 + .5 * _noise.fractal(Vector((x * .012, y * .012, seed + 7)), .9, 2.1, 4)
        rg = max(0., _ridged(x, y, .02, seed + 3))
        det = _noise.fractal(Vector((x * .11, y * .11, seed + 11)), .8, 2., 4)
        return _near_h(x, y, seed, flat, .8) + H * r * (.18 + .5 * big + .75 * rg) + det * 2.0 * r

    haze = {'morning': 'A6AEB2', 'day': '9AA8B2', 'evening': 'C2977E', 'night': '18203A'}[tod]
    low = ('proc', 'D6DCE6', 'F6F8FB', .35) if snowy else ('leafy_grass', 3.0, '5E8A3A' if era == 'vietnam' else '8FA85E', 1.)
    mat = slope_mat(low, ('rock_boulder_cracked', 3.0, 'A8A6A0', 1.), steep=(.62, .86),
                    snow=(H * .25 if snowy else None), snow_soft=4., haze=haze, amt=.05, bump=.8)
    xs = _axis(-150, 150, .8, 3., -40, 40)
    ys = _axis(-9, 120, .7, 3., -9, 34)
    hf_terrain('Mountain', xs, ys, hfun, mat)
    _gz_from(hfun)
    for i in range(rng.randint(10, 16)):
        x, y = rng.uniform(-26, 26), rng.uniform(6, 34)
        place(rng.choice(('rock_07', 'rock_09')), x, y, hfun(x, y) - .2, rng.uniform(0, 6.28), rng.uniform(1.5, 6))
    for i in range(rng.randint(10, 20)):
        place(rng.choice(('rock_07', 'rock_09')), rng.uniform(-9, 9), rng.uniform(-6, -.8), -.05, rng.uniform(0, 6.28), rng.uniform(.4, 1.2))
    _trees(rng, 34 if not snowy else 16, (-70, 70), (17, 80), (6, 12), 'pine' if era != 'vietnam' else 'mix')
    scatter(rng, 26, (-30, 30), (3, 24), lambda x, y: bush(x, y, rng.uniform(.5, 1.0), fern=rng.random() < .3))
    far_hills(rng, tod, snow=snowy or rng.random() < .5, rocky=True, y=118., height=36., n=2)
    if era in ('ww2', 'vietnam') and rng.random() < .6:
        sandbag_pos = MB()
        sandbags_row(sandbag_pos, -4, 5, 5.6, 0, 3, rng, [wmat('bag', '9B8760', .95), wmat('bag2', '85785A', .95)])
        sandbag_pos.obj('Sangar')
    elif era in ('ancient', 'fiction') and rng.random() < .6:
        mbw = MB()
        for i in range(24):
            mbw.cyl((-9 + i * .8, 6.0, 0), (-9 + i * .8, 6.0, 2.0 + rng.uniform(-.3, .3)), .13, .1, m=wmat('stake', '5A4630', .9), seg=7)
        mbw.obj('Palisade')
    flag_pole(rng.choice((-10, 10)), 7.0, 5.2, 'a', side_col('a', 0), pbr('bark_brown_02', 1.2, antitile=False, bump=.6, vary=.15), .9)
    smoke_col(rng.uniform(-20, 20), rng.uniform(18, 34), rng, 10, 1.4)
    return True


def build_river(tod, rng, era, var):
    seed = rng.uniform(0, 9)
    ry0 = lambda x: 6.4 + 1.8 * math.sin(x * .06 + seed)
    ry1 = lambda x: ry0(x) + 13. + 3. * math.sin(x * .045 + 1.7 + seed)
    wz = -.55

    def hfun(x, y):
        h = _near_h(x, y, seed, 4., .5)
        a, b = ry0(x), ry1(x)
        dip = smoothstep(a - 2.4, a + .6, y) * (1. - smoothstep(b - .6, b + 2.4, y))
        far = smoothstep(b + 3, b + 40, y)
        return h - 1.9 * dip + far * 5. * (.5 + .5 * _noise.fractal(Vector((x * .03, y * .03, seed)), .9, 2., 3))

    haze = {'morning': 'A6AEB2', 'day': '9AA8B2', 'evening': 'C2977E', 'night': '18203A'}[tod]
    mat = slope_mat(('leafy_grass', 3.2, '86B05A', 1.), ('brown_mud_02', 2.2, 'A89878', 1.), steep=(.70, .92), haze=haze, amt=.03, bump=.6)
    xs = _axis(-150, 150, .8, 3., -40, 40)
    ys = _axis(-9, 90, .7, 3., -9, 44)
    hf_terrain('RiverBank', xs, ys, hfun, mat)
    _gz_from(hfun)
    water(rng, z=wz, x0=-150, x1=150, y0=2., y1=44., mat=water_mat('1E3A34', '4F7A66', .05, .45), amp=.04, step=2.0)
    wood = pbr('weathered_planks', 1.4, bump=.7, vary=.20)
    bx = rng.uniform(-9, 9)
    a, b = ry0(bx), ry1(bx)
    bridge = MB()
    if era in ('ww2', 'vietnam') and var % 2 == 0:
        bridge.box((bx, (a + b) / 2, .45), (3.6, b - a + 8, .28), wood)
        for sgn in (-1, 1):
            bridge.box((bx + sgn * 1.7, (a + b) / 2, 1.0), (.14, b - a + 8, .8), wood)
        for yy in range(int(a - 2), int(b + 3), 3):
            for sgn in (-1, 1):
                bridge.cyl((bx + sgn * 1.45, yy, -1.6), (bx + sgn * 1.45, yy, .45), .13, m=wmat('piling', '4A3A2A', .9), seg=6)
    else:
        for k in range(int((b - a + 8) / 3)):
            yy = a - 4 + k * 3
            for sgn in (-1, 1):
                bridge.cyl((bx + sgn * 1.7, yy, -1.6), (bx + sgn * 1.7, yy, .5), .15, m=wmat('piling', '4A3A2A', .9), seg=6)
        bridge.box((bx, (a + b) / 2, .55), (4.2, b - a + 8, .3), wood)
    bridge.obj('Bridge', bevel=.02)
    scatter(rng, 40, (-40, 40), (4, 8.5), lambda x, y: bush(x, y, rng.uniform(.8, 1.5), fern=rng.random() < .6))
    _trees(rng, 26, (-60, 60), (b + 6, b + 50), (7, 12), 'mix')
    mid = (ry0(-8) + ry1(-8)) / 2
    if era in ('ww2', 'vietnam') and rng.random() < .55:
        vehicle('patrol_boat' if era == 'vietnam' else 'landing_craft', rng.uniform(-18, -10), mid, 1.5708, z=wz, rng=rng, nation=_veh_nation(era, 0))
    elif era in ('ancient', 'fiction'):
        vehicle('longship', rng.uniform(-18, -10), mid, 1.5708, z=wz, rng=rng, nation='a')
    smoke_col(rng.uniform(-20, 20), rng.uniform(b + 8, b + 30), rng, 8, 1.2)
    far_hills(rng, tod, y=b + 70, height=18, n=2)
    return True


NEW_PLACES['mountain'] = build_mountain
NEW_PLACES['river'] = build_river


# ================================================================================================ PHÁO ĐÀI / CÔNG SỰ theo thời kỳ
def _stone(tint='C4BEB6', amt=1., tile=2.0):
    return pbr('castle_brick_broken_06', tile, tint=tint, amt=amt, bump=1.1, vary=.30, sat=.22, val=.9)


def _crenel(mb, p0, p1, z, m, step=1.7, w=.9, h=.9, t=.9):
    a, b = Vector(p0), Vector(p1)
    n = int((b - a).length / step)
    d = (b - a).normalized()
    for i in range(n):
        p = a + d * (i * step + w / 2)
        mb.box((p.x, p.y, z + h / 2), (abs(d.x) * w + abs(d.y) * t, abs(d.y) * w + abs(d.x) * t, h), m)


def _arch_poly(w, h_straight, h_total, n=10):
    pts = [(-w / 2, 0), (w / 2, 0), (w / 2, h_straight)]
    for k in range(1, n):
        a = 3.14159265 * k / n
        pts.append((math.cos(a) * w / 2, h_straight + math.sin(a) * (h_total - h_straight)))
    pts.append((-w / 2, h_straight))
    return pts


def build_fortress(tod, rng, era, var):
    modern = era in ('ww2', 'vietnam')
    terrain(rng, pbr('dry_ground_01', 2.6, tint='8C7753', amt=.74, bump=.5, vary=.28), flat=3.6, amp=.5, seed=rng.uniform(0, 9), y1=50)
    bark = pbr('bark_brown_02', 1.2, antitile=False, bump=.6, vary=.15)
    wood = pbr('weathered_planks', 1.4, bump=.7, vary=.20)
    ca, cb = side_col('a', 0), side_col('b', 0)
    cam = CAMO.get(era, CAMO['ww2'])
    if modern and (var % 3 in (0, 1) or era == 'ww2'):
        # bunker bê tông / pháo đài ven biển / căn cứ hỏa lực (kích thước thật: lô cốt 9 × 6 × 3,2 m)
        conc = pbr('concrete_wall_008', 1.6, tint=rng.choice(('A9A79E', '9C9A90', 'B3B0A4')), amt=.7, bump=.8, vary=.34)
        earth = pbr('excavated_soil_wall', 2.2, bump=.9, vary=.20)
        n = 1 if var % 3 == 0 else 2
        for i in range(n):
            cx = (-9 + i * 17) + rng.uniform(-3, 3)
            cy = rng.uniform(11, 15)
            b = MB()
            b.box((cx, cy, 1.6), (9.2, 6.2, 3.2), conc)
            b.box((cx, cy - 3.2, 3.35), (10.0, 1.2, .35), conc)                      # mái hiên chìa
            for k in range(3):                                                         # khe bắn
                b.box((cx - 2.8 + k * 2.8, cy - 3.12, 2.1), (1.3, .12, .42), wmat('slit', '0C0C0A', .95))
            b.box((cx + 4.7, cy - 1.0, 1.0), (.14, 1.2, 2.0), wmat('door', '3A3B34', .7, .6))
            b.obj('Bunker', bevel=.05)
            m = MB()
            m.box((cx, cy + 2.2, .9), (11, 4.5, 1.8), earth)                         # đất đắp phía sau
            m.obj('Mound')
            camo_net(cx, cy - 4.8, 9.0, 5.4, 2.7, rng, rot=rng.uniform(-.1, .1), era=era, sag=.55)
            for t_ in range(8):                                                       # răng rồng chống tăng
                t = MB()
                px = cx - 8 + t_ * 2.3
                t.prism([(-.6, 0), (.6, 0), (.15, 1.0), (-.15, 1.0)], -.6, .6, conc)
                t.xform((px, cy - 8.5, 0), (0, 0, 0))
                t.obj('DragonTooth', bevel=.03)
        place('cannon_01', rng.uniform(-6, 6), rng.uniform(7, 9), 0, 1.6, 1.0)
        barbed_wire(-16, 16, 6.3, rng, pbr('pine_bark', 1.2, antitile=False, bump=.6, vary=.12), None)
        flag_pole(rng.choice((-12, 12)), 8.5, 6.2, 'b', cb, bark, .9)
        if era == 'vietnam':       # tháp canh tre/gỗ
            tw = MB()
            for sx in (-1, 1):
                for sy in (-1, 1):
                    tw.cyl((sx * 1.4 + 14, sy * 1.4 + 14, 0), (sx * .9 + 14, sy * .9 + 14, 7.0), .12, m=wmat('bamboo', 'A8924E', .85), seg=6)
            tw.box((14, 14, 7.2), (2.8, 2.8, .2), wood)
            tw.prism([(-1.7, 8.6), (1.7, 8.6), (0, 9.8)], 12.4, 15.6, canvas('A58C4E', .3, 260.))
            tw.obj('Watchtower')
        smoke_col(rng.uniform(-14, 14), rng.uniform(20, 30), rng, 10, 1.6)
    elif modern:
        # tường pháo đài đá thấp kiểu pháo đài Pháp / đồn ven sông: tường 6 m, tháp góc, cổng vòm
        st = _stone('C9C2B6')
        w = MB()
        w.box((0, 14, 3.0), (46, 2.2, 6.0), st)
        _crenel(w, (-23, 13), (23, 13), 6.0, st, 2.0, 1.0, .9, 1.0)
        w.prism(_arch_poly(4.6, 3.4, 5.4), 12.4, 15.6, wmat('gateinner', '221C16', .95))
        for sx in (-8, 8):
            w.cyl((sx, 12.5, 0), (sx, 12.5, 9.0), 2.2, 2.3, m=st, seg=18)
            w.cyl((sx, 12.5, 9.0), (sx, 12.5, 11.0), 2.8, 2.4, m=st, seg=18)
        w.obj('FortWall', bevel=.04)
        for sx in (-3.4, 3.4):
            flag_pole(sx, 10.0, 5.5, 'a' if sx < 0 else 'b', ca if sx < 0 else cb, bark, .85)
        smoke_col(rng.uniform(-16, 16), rng.uniform(22, 32), rng, 10, 1.6)
    elif var % 3 == 0:
        # lâu đài: tường cao 8 m, lỗ châu mai, hai tháp cổng, cổng vòm có chấn song, hào nước, cầu gỗ
        st = _stone(rng.choice(('C4BEB6', 'B6AFA2', 'CFC6B8')))
        w = MB()
        w.box((0, 17, 4.2), (60, 2.6, 8.4), st)
        _crenel(w, (-30, 16.1), (30, 16.1), 8.4, st, 1.9, 1.0, 1.0, 1.0)
        for sx in (-6.2, 6.2):
            w.cyl((sx, 15.6, 0), (sx, 15.6, 12.5), 3.0, 3.1, m=st, seg=20)
            w.cyl((sx, 15.6, 12.5), (sx, 15.6, 13.4), 3.6, 3.3, m=st, seg=20)
            for a in range(10):
                an = a * .6283
                w.box((sx + math.cos(an) * 3.2, 15.6 + math.sin(an) * 3.2, 14.0), (.9, .9, .9), st, rot=(0, 0, an))
            w.cyl((sx, 15.6, 13.4), (sx, 15.6, 17.8), 2.6, .08, m=wmat('roof', 'A04838' if rng.random() < .5 else '4A5E7A', .8), seg=18)
        w.prism(_arch_poly(4.6, 3.6, 6.0), 15.6, 18.6, wmat('gateinner', '221C16', .95))
        for k in range(7):
            w.box((-2.1 + k * .7, 15.5, 2.6), (.1, .1, 5.0), wmat('grille', '2A2B2C', .6, .8))
        w.obj('Castle', bevel=.05)
        water(rng, z=-.8, x0=-40, x1=40, y0=7.0, y1=12.0, mat=water_mat('21363A', '4F7068', .08, .4), amp=.03, step=2.5)
        bridge = MB()
        bridge.box((0, 9.5, -.1), (4.4, 6.4, .3), wood)
        bridge.obj('Drawbridge')
        for sx, c, sd in ((-8.8, ca, 'a'), (8.8, cb, 'b')):
            flag_pole(sx, 14.2, 15.0, sd, c, bark, 1.2)
        for sx in (-3.4, 3.4):
            trunk((sx, 13.0, 0), (sx, 13.0, 2.6), .06, .06, bark, 6)
            fire(sx, 13.0, 2.6, .8, 26., 240.)
        if rng.random() < .7:
            place('cannon_01', rng.uniform(-6, 6), rng.uniform(5, 6.5), 0, 1.57 + rng.uniform(-.3, .3), 1.0)
    elif var % 3 == 1:
        # pháo đài gỗ (hàng cọc nhọn 6 m), tháp canh, cổng đôi, dốc đất, hầm chông
        mb = MB()
        logm = pbr('pine_bark', 1.0, antitile=False, bump=.6, vary=.12)
        for k in range(70):
            x = -35 + k * 1.0
            if abs(x) < 2.4:
                continue
            mb.cyl((x, 15, 0), (x + rng.uniform(-.05, .05), 15, 6.0 + rng.uniform(-.4, .4)), .27, .22, m=logm, seg=7)
            mb.cyl((x, 15, 6.0), (x, 15, 6.9), .22, .02, m=logm, seg=7)
        for sx in (-3.4, 3.4):
            for dy in (-1.2, 1.2):
                mb.cyl((sx, 15 + dy, 0), (sx, 15 + dy, 9.4), .42, .36, m=logm, seg=8)
            mb.box((sx, 15, 9.7), (3.4, 3.4, .22), wood)
        mb.box((0, 13.4, 5.6), (7.2, .3, 2.2), wood)                       # xà trên cổng
        mb.obj('Palisade', bevel=.02)
        for k in range(rng.randint(3, 5)):
            e = MB()
            e.box((rng.uniform(-18, 18), 9.5, .5), (2.2, 3.0, 1.0), pbr('excavated_soil_wall', 2.2, bump=.9, vary=.20))
            e.obj('Berm')
        for sx, c, sd in ((-6.6, ca, 'a'), (6.6, cb, 'b')):
            flag_pole(sx, 13.0, 10.5, sd, c, bark, 1.1)
        fire(0, 6.5, 0, 1.1, 26., 330.)
    else:
        # thành đồi: hai lớp tường đá + hào + tháp, kiểu pháo đài La Mã / Hy Lạp (thấp hơn, dài hơn)
        st = _stone('D8D0C0', tile=1.6)
        w = MB()
        w.box((0, 16, 3.6), (70, 2.0, 7.2), st)
        _crenel(w, (-35, 15.1), (35, 15.1), 7.2, st, 1.7, .9, .9, .9)
        for sx in (-22, 0, 22):
            w.box((sx, 14.4, 5.4), (5.4, 5.0, 10.8), st)
            _crenel(w, (sx - 2.7, 11.9), (sx + 2.7, 11.9), 10.8, st, 1.4, .8, .9, .8)
        w.prism(_arch_poly(5.0, 3.8, 6.2), 11.6, 14.0, wmat('gateinner', '221C16', .95))
        w.obj('FortWall', bevel=.04)
        for k in range(46):          # hàng chông trước hào
            sk = MB()
            sk.cyl((-22 + k, 9.0, 0), (-22 + k + rng.uniform(-.15, .15), 8.4, 1.5), .06, .01, m=wmat('stake', '5A4630', .9), seg=5)
            sk.obj('Stake')
        for sx, c, sd in ((-11, ca, 'a'), (11, cb, 'b')):
            flag_pole(sx, 11.4, 12.0, sd, c, bark, 1.2)
        fire(rng.choice((-6, 6)), 7.0, 0, 1.0, 26., 260.)
        vehicle('catapult', rng.uniform(-12, 12), rng.uniform(5.5, 7), rng.uniform(-.4, .4) + 1.57, rng=rng, nation='a')
    props_ground(rng, 4.8, 18, 26, bush=False)
    far_hills(rng, tod, y=34, height=10, n=2)
    _trees(rng, 12, (-44, 44), (24, 40), (7, 12), 'mix')
    return True


# ================================================================================================ DOANH TRẠI theo thời kỳ
def build_warcamp(tod, rng, era, var):
    modern = era in ('ww2', 'vietnam')
    terrain(rng, pbr('dry_ground_01', 2.6, tint='8C7753', amt=.74, bump=.5, vary=.28) if var % 2 == 0 else pbr('forest_ground_04', 2.2, bump=.6, vary=.28), flat=3.6, amp=.55, seed=rng.uniform(0, 9), y1=50)
    bark = pbr('bark_brown_02', 1.2, antitile=False, bump=.6, vary=.15)
    bark_dark = pbr('pine_bark', 1.2, antitile=False, bump=.6, vary=.12)
    ca, cb = side_col('a', 0), side_col('b', 0)
    nat_a = _veh_nation(era, 0)
    n_t = rng.randint(4, 7)
    for i in range(n_t):
        x = -24 + i * (48 / max(1, n_t - 1)) + rng.uniform(-2, 2)
        y = rng.uniform(8, 20) + (i % 2) * 3
        if modern:
            kind = rng.choice(('pyramid', 'ridge', 'ridge', 'pup', 'pup', 'poncho') if era == 'vietnam' else ('pyramid', 'ridge', 'ridge', 'pup', 'pup'))
            tent(x, y, kind, rng, rng.uniform(-.5, .5) + (0 if i % 2 else 3.14), era=era)
        else:
            kind = rng.choice(('bell', 'bell', 'ridge', 'pavilion', 'pup'))
            tent(x, y, kind, rng, rng.uniform(-.5, .5), era=era, side_col=ca if x < 0 else cb)
        if modern and rng.random() < .35:
            camo_net(x + rng.uniform(-1, 1), y + 2.5, rng.uniform(5, 7), rng.uniform(4, 6), 2.5, rng, rng.uniform(-.3, .3), era=era)
    # lửa trại + vật dụng
    fx_, fy_ = rng.uniform(-1.5, 1.5), rng.uniform(5.2, 7.0)
    for a in range(10):
        place('rock_09', fx_ + math.cos(a * .628) * .55, fy_ + math.sin(a * .628) * .55, 0, a, 2.0)
    for a in (0, 1, 2):
        trunk((fx_ - .35 + a * .25, fy_ - .1, .06), (fx_ + .3 - a * .1, fy_ + .1 + a * .05, .30), .045, .04, bark_dark, 7)
    fire(fx_, fy_, .12, 1.0, 26., 420 if tod == 'night' else 300)
    ck = MB()
    ck.cyl((fx_ - .55, fy_, .05), (fx_ - .55, fy_, 1.15), .03, m=wmat('iron', '2A2B2C', .5, .8), seg=5)
    ck.cyl((fx_ + .55, fy_, .05), (fx_ + .55, fy_, 1.15), .03, m=wmat('iron', '2A2B2C', .5, .8), seg=5)
    ck.cyl((fx_ - .55, fy_, 1.1), (fx_ + .55, fy_, 1.1), .02, m=wmat('iron', '2A2B2C', .5, .8), seg=5)
    ck.sph((fx_, fy_, .88), .30, m=wmat('pot', '25262A', .5, .7), seg=10, sc=(1, 1, .85))
    ck.obj('Cauldron')
    crate_stack(rng, rng.uniform(-8, -3), rng.uniform(3.8, 5.0), 3, 1.4)
    crate_stack(rng, rng.uniform(3, 8), rng.uniform(3.8, 5.0), 3, 1.4)
    if modern:
        for i in range(rng.randint(1, 3)):
            vehicle(rng.choice(('truck', 'jeep', 'jeep', 'halftrack', 'tank', 'howitzer')), rng.uniform(-22, 22), rng.uniform(20, 30), rng.uniform(-.6, .6) + 1.57 * rng.choice((0, 1)), rng=rng, nation=_veh_nation(era, rng.randint(0, 1)))
        mm = MB()
        sandbags_row(mm, -8, 8, 3.2, 0, 2, rng, [wmat('bag', '9B8760', .95), wmat('bag2', '85785A', .95), wmat('bag3', 'A8996C', .95)])
        mm.obj('SandbagWall')
        mm2 = MB()                                          # cột ăng-ten và dây phơi đồ
        mm2.cyl((10, 9, 0), (10, 9, 7.5), .05, m=wmat('mast', '2A2B2C', .6, .6), seg=6)
        mm2.obj('RadioMast')
    else:
        mw = MB()
        for k in range(rng.randint(2, 3)):                  # giá giáo
            gx = rng.uniform(-9, 9)
            for j in range(7):
                a = j * .9
                mw.cyl((gx + math.cos(a) * .22, 4.6 + math.sin(a) * .22, 0), (gx + math.cos(a) * .05, 4.6 + math.sin(a) * .05, 2.1), .02, m=wmat('shaft', '6A5030', .8), seg=5)
                mw.sph((gx + math.cos(a) * .05, 4.6 + math.sin(a) * .05, 2.2), .05, m=wmat('head', '8A8E92', .4, .8), seg=6, sc=(1, 1, 1.8))
        mw.obj('SpearRack')
        for i in range(rng.randint(1, 2)):
            vehicle(rng.choice(('catapult', 'cart', 'cart', 'ram')), rng.uniform(-20, 20), rng.uniform(22, 30), rng.uniform(-.5, .5) + 1.57, rng=rng, nation='a')
    for x, c, sd in ((-8.6, ca, 'a'), (8.5, cb, 'b')):
        flag_pole(x, 3.2, 4.2, sd, c, bark, .9)
    props_ground(rng, 4.8, 24, 36)
    treeline(rng, 36, 7, 12, 22, -40, 40, bark, None)
    far_hills(rng, tod, y=56, height=10, n=2)
    return True


# ================================================================================================ thêm chi tiết cho các nơi cũ (chiến trường, chiến hào, phế tích, rừng)
# ================================================================================================ RỪNG VÀ CHIẾN TRƯỜNG: nhiều kiểu khác hẳn nhau
def bamboo_clump(x, y, rng, n=None):
    """Bụi tre: nhiều thân thẳng có mắt, ngọn rũ lá."""
    n = n or rng.randint(8, 14)
    bl = bmesh.new()
    uvl = bl.loops.layers.uv.new()
    cul = bmesh.new()
    for i in range(n):
        a = rng.uniform(0, 6.28)
        r = rng.uniform(0, .55)
        bx, by = math.cos(a) * r, math.sin(a) * r
        h = rng.uniform(7, 12)
        lean = Vector((rng.uniform(-.8, .8), rng.uniform(-.8, .8)))
        pts = [Vector((bx + lean.x * (t / h) ** 2, by + lean.y * (t / h) ** 2, t)) for t in [h * k / 8 for k in range(9)]]
        tube(cul, pts, [.045 - .02 * (k / 8) for k in range(9)], seg=6, cap=False)
        for k in range(1, 8):
            tube(cul, [pts[k] - Vector((0, 0, .02)), pts[k] + Vector((0, 0, .02))], [.056 - .02 * (k / 8)] * 2, seg=6, cap=False)
        for k in range(3):
            c = pts[8] + Vector((0, 0, -k * .5))
            for j in range(3):
                an = rng.uniform(0, 6.28)
                d = Vector((math.cos(an), math.sin(an), -.25))
                card(bl, uvl, c + d * .9, Vector((-math.sin(an), math.cos(an), 0)), d.normalized(), .6, 1.8, .06, 0, 0., 2, 3)
    ow = _obj_from(cul, 'Bamboo', [wmat('bamboo', rng.choice(('7C9A4A', '8EA650', '6A8A3E')), .6)], (x, y, GZ(x, y)))
    ol = _obj_from(bl, 'BambooLeaves', [foliage_mat('frond', _tint_of(rng, 'F4FFD8', .1), gain=1.0)], (x, y, GZ(x, y)))
    return ow


def build_jungle_vn(tod, rng, era, var):
    """Rừng nhiệt đới Việt Nam dày nhiều tầng: tán cao tán ô, tầng giữa (xoài, cây ăn quả), cọ/chuối, bụi tre, dương xỉ phủ kín dưới thấp, đá rêu; chừa một lối đi ở giữa."""
    terrain(rng, pbr('forest_ground_04', 2.2, tint='56763A', amt=.88, bump=.6, vary=.4), flat=3.0, amp=.8, seed=rng.uniform(0, 9), y1=60)
    for i in range(rng.randint(16, 20)):                                   # tầng tán cao
        x = rng.choice((-1, 1)) * rng.uniform(9, 46)
        tree(x, rng.uniform(8, 58), rng.uniform(15, 24), rng, 'jungle', None, None)
    for i in range(rng.randint(14, 20)):                                   # tầng giữa
        x = rng.choice((-1, 1)) * rng.uniform(7, 40)
        tree(x, rng.uniform(5, 46), rng.uniform(6.5, 11), rng, rng.choice(('fruit', 'broad', 'jungle', 'broad')), None, None)
    for i in range(rng.randint(7, 10)):                                    # cọ / chuối
        x = rng.choice((-1, 1)) * rng.uniform(6, 34)
        try:
            palm(x, rng.uniform(5, 36), rng.uniform(4.5, 8.5), rng)
        except Exception:
            pass
    for i in range(rng.randint(8, 12)):
        bx = rng.choice((-1, 1)) * rng.uniform(8, 36)
        bamboo_clump(bx, rng.uniform(8, 44), rng)
    scatter(rng, 190, (-34, 34), (1.2, 36), lambda x, y: bush(x, y, rng.uniform(.8, 1.9), fern=rng.random() < .65), avoid=(-1.5, 1.5, -9, 1.2))
    for i in range(rng.randint(5, 9)):
        place(rng.choice(('rock_07', 'rock_09')), rng.choice((-1, 1)) * rng.uniform(5, 26), rng.uniform(4, 30), -.2, rng.uniform(0, 6.28), rng.uniform(.7, 1.8))
    far_hills(rng, tod, y=66, height=24, n=3, col='2F4A2A')
    smoke_col(rng.uniform(-25, 25), rng.uniform(30, 60), rng, 9, 1.4)
    return True


def build_forest(tod, rng, era, var):
    """Rừng kiểu khác (var 1: rừng thông lạnh; var 2: rừng lá rộng / vườn cây; Việt Nam: bụi tre và suối)."""
    kind = var % 3
    if era == 'vietnam' and kind != 0:
        terrain(rng, pbr('red_laterite_soil_stones', 2.4, tint='8C7A60', amt=.6, bump=.6, vary=.3), flat=3.4, amp=.7, seed=rng.uniform(0, 9), y1=50)
        for i in range(rng.randint(9, 14)):
            bx = rng.uniform(-34, 34)
            by = rng.uniform(9, 44)
            if abs(bx) < 9 and by < 14:
                continue
            bamboo_clump(bx, by, rng)
        scatter(rng, 40, (-30, 30), (3, 30), lambda x, y: bush(x, y, rng.uniform(.9, 1.6), fern=rng.random() < .6))
    elif kind == 1:
        terrain(rng, pbr('forest_ground_04', 2.2, tint='9AA080', amt=.8, bump=.6, vary=.3), flat=3.4, amp=.8, seed=rng.uniform(0, 9), y1=50)
        _trees(rng, 54, (-40, 40), (9, 50), (9, 17), 'pine', avoid=(-13, 13, -9, 17))
        scatter(rng, 40, (-28, 28), (3, 32), lambda x, y: bush(x, y, rng.uniform(.6, 1.2), fern=rng.random() < .7))
        for i in range(rng.randint(3, 6)):                               # cây đổ, gốc cây
            x, y = rng.uniform(-18, 18), rng.uniform(5, 22)
            if abs(x) < 4 and y < 3.5:
                continue
            trunk((x, y, .22), (x + rng.uniform(2.5, 5), y + rng.uniform(-1.5, 1.5), .30), .22, .16, pbr('pine_bark', 1.0, antitile=False, bump=.6, vary=.1), 8)
    else:
        terrain(rng, pbr('leafy_grass', 3.0, tint='7C9E4E', amt=1., bump=.55, vary=.40), flat=3.4, amp=.9, seed=rng.uniform(0, 9), y1=50)
        _trees(rng, 36, (-40, 40), (9, 48), (8, 14), 'broad', avoid=(-11, 11, -9, 13))
        scatter(rng, 36, (-28, 28), (3, 30), lambda x, y: bush(x, y, rng.uniform(.7, 1.4), fern=rng.random() < .3))
        for i in range(rng.randint(6, 11)):
            place(rng.choice(('rock_07', 'rock_09')), rng.uniform(-24, 24), rng.uniform(5, 28), -.2, rng.uniform(0, 6.28), rng.uniform(.8, 2.4))
    far_hills(rng, tod, y=58, height=16, n=2)
    smoke_col(rng.uniform(-25, 25), rng.uniform(30, 60), rng, 9, 1.4)
    return True


def build_field(tod, rng, era, var):
    """Chiến trường kiểu khác: đồng bằng có hàng rào cây và nhà xa (var 1), hoặc thảo nguyên khô có gò (var 2)."""
    modern = era in ('ww2', 'vietnam')
    if var % 3 == 1:
        terrain(rng, pbr('leafy_grass', 3.0, tint='A8B060', amt=1., bump=.5, vary=.4), flat=4.0, amp=.5, seed=rng.uniform(0, 9), y1=60)
        for row in range(rng.randint(2, 3)):
            yy = 10 + row * 12 + rng.uniform(-2, 2)
            x = -30.
            while x < 30:
                if rng.random() < .93 and not (abs(x) < 3 and yy < 6):
                    bush(x, yy + rng.uniform(-.6, .6), rng.uniform(1.0, 1.8))
                    if rng.random() < .28:
                        tree(x + rng.uniform(-.5, .5), yy + rng.uniform(-.5, .5), rng.uniform(6, 10), rng, _temperate(rng), None, None)
                x += rng.uniform(1.0, 1.7)
        house(rng.uniform(-22, -10), rng.uniform(34, 44), 7, 5.4, rng.uniform(-.3, .3), rng, 'eu' if modern else rng.choice(('timber', 'thatch')))
        if rng.random() < .6:
            church(rng.uniform(12, 24), rng.uniform(40, 50), 0., rng)
    elif var % 3 == 2:
        terrain(rng, pbr('dry_ground_01', 2.6, tint='967F55', amt=.78, bump=.5, vary=.35), flat=3.6, amp=1.6, seed=rng.uniform(0, 9), y1=60)
        for i in range(rng.randint(12, 20)):
            place(rng.choice(('rock_07', 'rock_09')), rng.uniform(-30, 30), rng.uniform(8, 40), -.3, rng.uniform(0, 6.28), rng.uniform(.8, 3.2))
        scatter(rng, 30, (-30, 30), (3, 40), lambda x, y: bush(x, y, rng.uniform(.5, 1.0)))
        for i in range(rng.randint(2, 4)):
            tree(rng.uniform(-26, 26), rng.uniform(14, 40), rng.uniform(5, 8), rng, _temperate(rng), None, None)
    else:
        return False
    if modern:
        for i in range(rng.randint(1, 3)):
            vehicle(rng.choice(('tank', 'truck', 'halftrack', 'howitzer', 'jeep')), rng.uniform(-24, 24), rng.uniform(12, 30), rng.uniform(-.7, .7) + 1.57 * rng.choice((0, 1)), rng=rng, nation=_veh_nation(era, rng.randint(0, 1)), wreck=rng.random() < .5)
        barbed_wire(-14, 14, 5.5, rng, pbr('pine_bark', 1.2, antitile=False, bump=.6, vary=.12), None)
    else:
        for i in range(rng.randint(2, 3)):
            tent(rng.uniform(-26, 26), rng.uniform(16, 34), rng.choice(('bell', 'pavilion', 'ridge')), rng, rng.uniform(0, 6), era=era, side_col=rng.choice((side_col('a', 0), side_col('b', 0))))
        flag_pole(rng.choice((-14, 14)), rng.uniform(8, 14), 6.0, 'a', side_col('a', 0), pbr('bark_brown_02', 1.2, antitile=False, bump=.6, vary=.15), 1.0)
    smoke_col(rng.uniform(-25, 25), rng.uniform(30, 60), rng, 9, 1.4)
    far_hills(rng, tod, y=66, height=13, n=2)
    return True


def extras(k, tod, rng, era, var):
    modern = era in ('ww2', 'vietnam')
    if k == 'battlefield':
        if modern:
            for i in range(rng.randint(1, 3)):
                vehicle(rng.choice(('tank', 'tank', 'truck', 'halftrack', 'howitzer', 'jeep')), rng.uniform(-24, 24), rng.uniform(10, 26), rng.uniform(-.7, .7) + 1.57 * rng.choice((0, 1)), rng=rng,
                        nation=_veh_nation(era, rng.randint(0, 1)), wreck=rng.random() < .4)
            for i in range(rng.randint(2, 4)):
                m = MB()
                sandbags_row(m, rng.uniform(-14, 10), rng.uniform(10, 16), rng.uniform(6, 9), 0, 2, rng, [wmat('bag', '9B8760', .95), wmat('bag2', '85785A', .95)])
                m.obj('Sandbags')
        else:
            for i in range(rng.randint(2, 3)):
                vehicle(rng.choice(('catapult', 'trebuchet', 'siege_tower', 'ram', 'cart')), rng.uniform(-24, 24), rng.uniform(14, 28), rng.uniform(-.5, .5) + 1.57, rng=rng, nation='a')
            for i in range(rng.randint(2, 4)):
                tent(rng.uniform(-26, 26), rng.uniform(16, 30), rng.choice(('bell', 'pavilion', 'ridge')), rng, rng.uniform(0, 6), era=era, side_col=rng.choice((side_col('a', 0), side_col('b', 0))))
        scatter(rng, 14, (-26, 26), (4, 24), lambda x, y: bush(x, y, rng.uniform(.6, 1.2)))
    elif k == 'trench' and modern:
        camo_net(rng.uniform(-6, 6), 1.8, 7.5, 3.4, 2.6, rng, 0., era=era, sag=.4)
        for i in range(rng.randint(0, 2)):
            vehicle(rng.choice(('tank', 'truck', 'howitzer')), rng.uniform(-20, 20), rng.uniform(22, 32), rng.uniform(-.7, .7) + 1.57, rng=rng, nation=_veh_nation(era, rng.randint(0, 1)), wreck=rng.random() < .5)
    elif k == 'ruins':
        if modern and rng.random() < .8:
            vehicle(rng.choice(('tank', 'truck', 'jeep', 'halftrack')), rng.uniform(-14, 14), rng.uniform(8, 16), rng.uniform(-.7, .7) + 1.57 * rng.choice((0, 1)), rng=rng, nation=_veh_nation(era, rng.randint(0, 1)), wreck=True)
    elif k == 'jungle':
        if era == 'vietnam' and rng.random() < .5:
            vehicle('helicopter', rng.uniform(-10, 10), rng.uniform(18, 26), rng.uniform(0, 6.28), rng=rng, nation=_veh_nation(era, 0))
        if modern and rng.random() < .6:
            tent(rng.uniform(-14, 14), rng.uniform(10, 16), rng.choice(('poncho', 'pup')), rng, rng.uniform(0, 6), era=era)


def war_env(k, tod, rng):
    """Dựng một nơi chiến tranh: địa hình mới và các nơi viết lại hẳn là các hàm build_*, nơi cũ gọi bản gốc rồi thêm chi tiết theo thời kỳ."""
    era = ERA or 'fiction'
    modern = era in ('ww2', 'vietnam')
    var = (ENV_VISIT + rng.randrange(9)) % 3
    if k in ('sky', 'airfield') and not modern:
        k = 'fortress' if k == 'sky' else 'warcamp'                     # không có máy bay trước thế kỷ 20
    wtxt = str(T.get('weather', '') or '').lower()
    tropic = k in ('jungle',) or era == 'vietnam' or any(w in wtxt for w in ('tropic', 'jungle', 'monsoon', 'pacific', 'nhiệt đới', 'gió mùa'))
    if k == 'snow' or any(w in wtxt for w in ('winter', 'snow', 'mùa đông', 'tuyết')) and not tropic:
        TREE_SEASON[0] = 'winter'
    elif tropic:                                   # rừng nhiệt đới không có lá thu vàng đỏ
        TREE_SEASON[0] = rng.choice((None, 'lush', 'lush', 'dry' if 'dry' in wtxt or 'khô' in wtxt else 'lush'))
    elif any(w in wtxt for w in ('autumn', 'fall', 'mùa thu')):
        TREE_SEASON[0] = rng.choice(('autumn_y', 'autumn_o', 'autumn_r', 'autumn_y'))
    elif any(w in wtxt for w in ('spring', 'mùa xuân')):
        TREE_SEASON[0] = rng.choice(('spring', None))
    elif any(w in wtxt for w in ('summer', 'mùa hè', 'heat')):
        TREE_SEASON[0] = rng.choice((None, 'lush', 'dry'))
    else:
        TREE_SEASON[0] = rng.choices((None, 'spring', 'autumn_y', 'autumn_o', 'autumn_r', 'dry'), weights=(5, 2, 2, 2, 1.5, 1))[0]
    if k == 'jungle' and era in ('vietnam', 'ww2'):   # rừng rậm nhiệt đới (Thái Bình Dương, Đông Nam Á): cọ, tre, dây leo, không phải rừng ôn đới
        return build_jungle_vn(tod, rng, era, var)
    if k in NEW_PLACES:
        return NEW_PLACES[k](tod, rng, era, var)
    if k == 'fortress':
        return build_fortress(tod, rng, era, var)
    if k == 'warcamp':
        return build_warcamp(tod, rng, era, var)
    if k == 'jungle' and var % 3 != 0 and build_forest(tod, rng, era, var):
        return True
    if k == 'battlefield' and var % 3 != 0 and build_field(tod, rng, era, var):
        return True
    ok = _war_env_old(k, tod, rng)
    if ok:
        extras(k, tod, rng, era, var)
    return ok


# ------------------------------------------------------------------------------------------------ chi tiết mặt đất: cỏ, lá rụng, sỏi, bùn, vệt bánh xích
GROUND_PLACES = {'battlefield', 'trench', 'ruins', 'jungle', 'warcamp', 'hamlet', 'mountain', 'river', 'fortress', 'landing', 'desert'}


def _flat_leaf(bm, uvl, rng, x, y, size):
    a = rng.uniform(0, 6.28)
    ca, sa = math.cos(a), math.sin(a)
    card(bm, uvl, (x, y, GZ(x, y) + .02), (ca, sa, 0), (-sa, ca, 0), size, size, 0., 0., 0., 1, 1)


def ground_detail(rng, k):
    """Rải thêm cho mặt đất những thứ nhỏ nhưng làm cảnh thật hơn: túm cỏ (ảnh cỏ có kênh trong suốt), lá rụng nằm bẹt, sỏi, vũng bùn bóng nước,
    và vệt bánh xích / bánh xe hằn bùn kéo dài về phía xa. Mỗi loại gộp thành một vật để nhẹ."""
    if k not in GROUND_PLACES:
        return
    season = TREE_SEASON[0]
    arid = k in ('desert', 'mountain') or season == 'dry'
    xr, yr = (-32, 32), (2.2 if k == 'jungle' else 3.5, 42)
    # cỏ
    if k != 'desert':
        n = int((420 if k == 'jungle' else 300 if k in ('battlefield', 'river', 'hamlet', 'fortress', 'landing') else 160) * (.55 if season in ('dry', 'winter') else 1.))
        bm = bmesh.new()
        uvl = bm.loops.layers.uv.new()
        for _ in range(n):
            x, y = rng.uniform(*xr), rng.uniform(*yr)
            if abs(x) < 3.2 and y < 6:
                continue
            w = rng.uniform(.55, 1.15) * (1. + y / 60.)
            h = w * rng.uniform(.55, .85)
            z = GZ(x, y) + h * .46 - .03
            a0 = rng.uniform(0, 3.14)
            for q in range(3):
                a = a0 + q * 1.047
                card(bm, uvl, (x, y, z), (math.cos(a), math.sin(a), 0), (0, 0, 1), w, h, 0., 0., .1, 1, 2)
        tint = {'dry': 'F0D890', 'autumn_y': 'F2E4A0', 'autumn_o': 'EAD088', 'autumn_r': 'E8CC90', 'spring': 'E8FFC0', 'lush': 'B8E8A0', 'winter': 'CDBE8C'}.get(season, rng.choice(('FFFFFF', 'F2FFD8', 'E6F6C0')))
        gm = foliage_mat('grass', tint, rough=.8, season=('straw' if season == 'winter' else None))
        og = _obj_from(bm, 'GrassTufts', [gm], (0, 0, 0))
        og.visible_shadow = False
    # cỏ ngắn và lá rụng ngay quanh chân nhân vật (vùng sát máy quay) để người không đứng trên nền trơ trụi
    if k != 'desert':
        bm = bmesh.new()
        uvl = bm.loops.layers.uv.new()
        for _ in range(130 if k == 'jungle' else 90):
            x, y = rng.uniform(-11, 11), rng.uniform(-4.0, 3.6)
            w = rng.uniform(.38, .75)
            h = w * rng.uniform(.5, .8)
            a0 = rng.uniform(0, 3.14)
            for q in range(3):
                a = a0 + q * 1.047
                card(bm, uvl, (x, y, GZ(x, y) + h * .46 - .03), (math.cos(a), math.sin(a), 0), (0, 0, 1), w, h, 0., 0., .1, 1, 2)
        tint = {'dry': 'F0D890', 'autumn_y': 'F2E4A0', 'autumn_o': 'EAD088', 'autumn_r': 'E8CC90', 'spring': 'E8FFC0', 'lush': 'B8E8A0', 'winter': 'CDBE8C'}.get(season, 'EEFFD0')
        on = _obj_from(bm, 'NearGrass', [foliage_mat('grass', tint, rough=.8, season=('straw' if season == 'winter' else None))], (0, 0, 0))
        on.visible_shadow = False
        if season != 'winter':
            bm = bmesh.new()
            uvl = bm.loops.layers.uv.new()
            for _ in range(110 if k == 'jungle' else 45):
                _flat_leaf(bm, uvl, rng, rng.uniform(-11, 11), rng.uniform(-4.0, 3.6), rng.uniform(.14, .30))
            ol2 = _obj_from(bm, 'NearLitter', [foliage_mat('broad', 'B89A68', rough=.95, season='dry')], (0, 0, 0))
            ol2.visible_shadow = False
    # lá rụng
    if k in ('jungle', 'battlefield', 'river', 'hamlet', 'fortress') and season != 'winter':
        bm = bmesh.new()
        uvl = bm.loops.layers.uv.new()
        for _ in range(360 if k == 'jungle' else 150):
            x, y = rng.uniform(*xr), rng.uniform(*yr)
            if abs(x) < 3.2 and y < 6:
                continue
            _flat_leaf(bm, uvl, rng, x, y, rng.uniform(.16, .36))
        sk = 'dry'
        lm = foliage_mat('broad', rng.choice(('B89A68', 'A8885A', 'C4A874')), rough=.95, season=sk)
        ol = _obj_from(bm, 'LeafLitter', [lm], (0, 0, 0))
        ol.visible_shadow = False
    # sỏi
    bm = bmesh.new()
    for _ in range(int(rng.uniform(220, 380))):
        x, y = rng.uniform(*xr), rng.uniform(*yr)
        if abs(x) < 3.2 and y < 6:
            continue
        r = rng.uniform(.025, .11) * (1. + y / 40.)
        bmesh.ops.create_icosphere(bm, subdivisions=1, radius=r, matrix=Matrix.Translation((x, y, GZ(x, y) + r * .25)) @ Matrix.Diagonal((rng.uniform(1., 1.6), rng.uniform(.8, 1.3), rng.uniform(.5, .8), 1.)))
    op = _obj_from(bm, 'Pebbles', [pbr('rock_boulder_cracked', 2.4, tint='B8B2A6', amt=.35, bump=.9, vary=.3)], (0, 0, 0))
    # vũng bùn
    wet = pbr('brown_mud_02', 1.6, tint='4A3A2A', amt=.55, rough=.28, bump=.5, vary=.3)
    bm = bmesh.new()
    for _ in range(rng.randint(3, 6) if k != 'desert' else 1):
        cx, cy = rng.uniform(-22, 22), rng.uniform(6, 34)
        rx, ry = rng.uniform(1.2, 3.2), rng.uniform(.9, 2.2)
        ring = []
        seg = 18
        ph = rng.uniform(0, 6.28)
        for i in range(seg):
            a = 6.2832 * i / seg
            rr = 1. + .28 * math.sin(a * 3 + ph) + .14 * math.sin(a * 5 + ph * 2.1)
            x, y = cx + math.cos(a) * rx * rr, cy + math.sin(a) * ry * rr
            ring.append(bm.verts.new((x, y, GZ(x, y) + .035)))
        c = bm.verts.new((cx, cy, GZ(cx, cy) + .035))
        for i in range(seg):
            try:
                bm.faces.new((ring[i], ring[(i + 1) % seg], c))
            except ValueError:
                pass
    om = _obj_from(bm, 'MudPools', [wet], (0, 0, 0))
    om.visible_shadow = False
    # vệt bánh xích / bánh xe (xe cơ giới) — hai rãnh song song hằn xuống bùn
    if k in ('battlefield', 'trench', 'ruins', 'jungle', 'river', 'desert', 'landing') and ERA in ('ww2', 'vietnam'):
        rut = pbr('brown_mud_02', 1.4, tint='3A2C20', amt=.65, rough=.55, bump=1.0, vary=.3)
        bm = bmesh.new()
        uvl = bm.loops.layers.uv.new()
        for tr in range(rng.randint(1, 2)):
            x0 = rng.uniform(-18, 18)
            sx = rng.uniform(-.25, .25)
            gap = rng.uniform(1.0, 1.35)
            for side in (-1, 1):
                prev = None
                y = 4.0
                while y < rng.uniform(34, 46):
                    x = x0 + sx * (y - 4) + math.sin(y * .09 + tr * 2.) * 1.2 + side * gap
                    row = (bm.verts.new((x - .24, y, GZ(x - .24, y) + .03)), bm.verts.new((x + .24, y, GZ(x + .24, y) + .03)))
                    if prev:
                        try:
                            f = bm.faces.new((prev[0], prev[1], row[1], row[0]))
                            for lp, uv in zip(f.loops, ((0, 0), (1, 0), (1, 1), (0, 1))):
                                lp[uvl].uv = uv
                        except ValueError:
                            pass
                    prev = row
                    y += .9
        orut = _obj_from(bm, 'TrackRuts', [rut], (0, 0, 0))
        orut.visible_shadow = False


_war_env_core = war_env


def war_env(k, tod, rng):
    ok = _war_env_core(k, tod, rng)
    if ok:
        try:
            ground_detail(rng, k)
        except Exception as _e:
            import traceback
            print('GROUND_FAIL', k, _e, traceback.format_exc().splitlines()[-3:], flush=True)
    return ok


_env_sky_old = env_sky


def env_sky(tod, overcast=False, haze=None, azimuth_deg=None, strength=None):
    """Sương nhẹ hơn bản cũ (bản cũ làm nền xám nhoè): chỉ còn chút sương xa."""
    if haze is None:
        haze = {'morning': .0042, 'day': .0014, 'evening': .0028, 'night': .0030}[tod]
    return _env_sky_old(tod, overcast, haze, azimuth_deg, strength)


_haze_mat_old = haze_mat


def haze_mat(base, haze, amt, rough=1.):
    return _haze_mat_old(base, haze, amt * .55, rough)


_smoke_col_old = smoke_col


def smoke_col(x, y, rng, h=9, w=1.4, *a, **k):
    """Cột khói ở xa và cao (bản cũ đặt sát máy quay nên thành khối cầu xám khổng lồ che hình)."""
    return _smoke_col_old(x * 1.3, max(y, 46.) + (abs(x) * 7 % 11), rng, h * 1.7, w * 1.5, *a, **k)
