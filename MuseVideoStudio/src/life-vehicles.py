"""Phương tiện dựng bằng khối (không cần tải mô hình): xe tăng, xe tải, jeep, pháo, máy bay, trực thăng, tàu thuyền, và máy công thành cổ đại.

Nạp sau life-world.py (cần MB, wmat, pbr, S). Mọi phương tiện có mũi quay về +Y, đặt trên mặt đất z=0, kích thước theo cỡ thật (mét).
vehicle(kind, x, y, rot=0, z=0, rng=None, nation='us', wreck=False) -> object (danh sách bộ phận được gộp theo vật liệu).
"""
import math, random
import bmesh
from mathutils import Vector, Matrix, Euler

HAVE_VEH = True
V_KINDS = {
    'ww2': ['tank', 'truck', 'jeep', 'howitzer', 'fighter', 'bomber', 'destroyer', 'landing_craft', 'halftrack'],
    'vietnam': ['tank', 'truck', 'jeep', 'helicopter', 'patrol_boat', 'sampan', 'howitzer'],
    'ancient': ['catapult', 'trebuchet', 'siege_tower', 'ram', 'galley', 'cog', 'longship', 'chariot', 'cart'],
    'fiction': ['catapult', 'trebuchet', 'siege_tower', 'galley', 'longship', 'cart']}


def _paint(hexcol, rough=.62):
    return pbr('green_metal_rust', 1.6, tint=hexcol, amt=.88, rough=rough, bump=.30, vary=.22)


def _grp_xform(mb, loc, rot, z=0., s=1.):
    mb.xform((loc[0], loc[1], z), (0, 0, rot), s)


def _prism_x(mb, prof, x0, x1, m):
    """Lăng trụ đùn dọc trục x: prof = [(y, z)]."""
    n = len(prof)
    A = [mb.bm.verts.new((x0, y, z)) for y, z in prof]
    B = [mb.bm.verts.new((x1, y, z)) for y, z in prof]
    mi = mb.mi(m)
    for i in range(n):
        j = (i + 1) % n
        try:
            f = mb.bm.faces.new((A[i], B[i], B[j], A[j]))
            f.material_index = mi
        except ValueError:
            pass
    for ring in (A, B[::-1]):
        try:
            f = mb.bm.faces.new(ring)
            f.material_index = mi
        except ValueError:
            pass


def _loft_x(mb, secs, m):
    """Lofting dọc trục x: secs = [(x, [(y,z),...])]."""
    mi = mb.mi(m)
    rows = [[mb.bm.verts.new((x, y, z)) for y, z in pts] for x, pts in secs]
    n = len(rows[0])
    for a, b in zip(rows[:-1], rows[1:]):
        for i in range(n):
            j = (i + 1) % n
            try:
                f = mb.bm.faces.new((a[i], b[i], b[j], a[j]))
                f.material_index = mi
            except ValueError:
                pass
    for ring in (rows[0], rows[-1][::-1]):
        try:
            f = mb.bm.faces.new(ring)
            f.material_index = mi
        except ValueError:
            pass


def _ring(r, n=12, sx=1., sz=1., cx=0., cz=0.):
    return [(cx + math.cos(6.2831853 * k / n) * r * sx, cz + math.sin(6.2831853 * k / n) * r * sz) for k in range(n)]


def _wheel(mb, c, r, w, m, hub=None, axis='x', seg=14):
    if axis == 'x':
        mb.cyl((c[0] - w / 2, c[1], c[2]), (c[0] + w / 2, c[1], c[2]), r, m=m, seg=seg)
        if hub is not None:
            mb.cyl((c[0] - w / 2 - .02, c[1], c[2]), (c[0] + w / 2 + .02, c[1], c[2]), r * .45, m=hub, seg=8)
    else:
        mb.cyl((c[0], c[1] - w / 2, c[2]), (c[0], c[1] + w / 2, c[2]), r, m=m, seg=seg)


# ------------------------------------------------------------------------------------------------ xe tăng
TANKS = {
    'sherman': dict(L=5.8, W=2.62, hh=1.05, th=.56, tr=.92, tx=.0, gun=3.1, gr=.055, slope=.55, skirt=False, col='6B6E48', boxy=False, wheels=6),
    'panzer4': dict(L=5.9, W=2.88, hh=1.05, th=.60, tr=.86, tx=-.1, gun=3.6, gr=.05, slope=.30, skirt=True, col='7A7452', boxy=True, wheels=8),
    't34': dict(L=6.0, W=2.72, hh=.92, th=.52, tr=.88, tx=.25, gun=3.4, gr=.052, slope=.85, skirt=False, col='55603F', boxy=False, wheels=5),
    'tiger': dict(L=6.3, W=3.55, hh=1.20, th=.72, tr=.98, tx=-.05, gun=4.8, gr=.062, slope=.12, skirt=True, col='7B7550', boxy=True, wheels=8),
    'type97': dict(L=5.5, W=2.33, hh=1.00, th=.48, tr=.78, tx=.0, gun=2.2, gr=.045, slope=.2, skirt=False, col='7A6E44', boxy=True, wheels=6),
    'cromwell': dict(L=6.4, W=2.9, hh=1.0, th=.60, tr=.90, tx=.0, gun=3.2, gr=.05, slope=.25, skirt=False, col='5C623F', boxy=True, wheels=5),
    'm48': dict(L=6.9, W=3.6, hh=1.0, th=.62, tr=1.05, tx=.0, gun=4.3, gr=.06, slope=.5, skirt=False, col='5D6240', boxy=False, wheels=6),
    'chaffee': dict(L=4.6, W=2.9, hh=.95, th=.5, tr=.78, tx=.0, gun=2.8, gr=.045, slope=.45, skirt=False, col='6B6E48', boxy=False, wheels=5),
}
TANK_BY_NATION = {'us': ['sherman', 'chaffee'], 'gb': ['cromwell', 'sherman'], 'fr': ['sherman', 'chaffee'], 'su': ['t34'], 'de': ['panzer4', 'tiger'], 'pl': ['t34'], 'jp': ['type97'],
                  'it': ['panzer4'], 'au': ['sherman'], 'ca': ['sherman'], 'nl': ['sherman'], 'gr': ['cromwell'], 'fi': ['t34'], 'cn': ['type97', 't34'],
                  'vn': ['t34'], 'sv': ['m48', 'chaffee'], 'kr': ['m48'], 'nz': ['m48']}
NATION_PAINT = {'us': '66694A', 'gb': '5E6340', 'fr': '646A4C', 'su': '4F5C3A', 'de': '7E7A5A', 'pl': '5A6048', 'jp': '7A7040', 'it': '7C7650', 'au': '66694A', 'ca': '66694A',
                'nl': '66694A', 'gr': '5E6340', 'fi': '4F5C3A', 'cn': '6A6C4C', 'vn': '4F5C3A', 'sv': '5D6240', 'kr': '5D6240', 'nz': '5D6240'}


def tank(rng, nation='us', style=None, wreck=False):
    st = style or rng.choice(TANK_BY_NATION.get(nation, ['sherman']))
    d = TANKS[st]
    L, W, hh = d['L'], d['W'], d['hh']
    base = NATION_PAINT.get(nation, d['col'])
    if rng.random() < .28 and nation in ('de', 'it'):
        base = rng.choice(('B09A64', '8A8A6E'))       # sơn sa mạc / xám
    paint = _paint(base, .66)
    if wreck:
        paint = wmat('wreck', '2A2622', .95)
    trk = wmat('track', '262522', .85)
    dark = wmat('dark', '1A1B1B', .7, .5)
    wheel = wmat('rubber', '1E1E1D', .8)
    mb = MB()
    tz = .30       # gầm xe
    # thân: mặt cắt bên (y,z) đùn ngang, mũi nghiêng theo slope
    sl = d['slope']
    prof = [(-L / 2, tz + .25), (-L / 2, tz + hh), (-L / 2 + .55, tz + hh + .2), (L / 2 - 1.1 + sl * .6, tz + hh + .2), (L / 2 - .1, tz + hh * (1 - sl * .55)), (L / 2, tz + .5), (L / 2 - .5, tz + .12), (-L / 2 + .5, tz + .12)]
    _prism_x(mb, prof, -W * .5 + .36, W * .5 - .36, paint)
    # dải xích hai bên: mặt cắt hình bầu dục dài
    for sgn in (-1, 1):
        x0, x1 = sgn * (W / 2 - .38), sgn * (W / 2)
        if x0 > x1:
            x0, x1 = x1, x0
        tp = [(-L / 2 + .15, .12), (-L / 2 - .05, .36), (-L / 2 + .05, .85), (-L / 2 + .45, .98), (L / 2 - .5, .98), (L / 2 - .1, .85), (L / 2 + .05, .5), (L / 2 - .15, .16), (L / 2 - .5, .0), (-L / 2 + .5, .0)]
        _prism_x(mb, tp, x0, x1, trk)
        xc = sgn * (W / 2 - .02)
        nW = d['wheels']
        for k in range(nW):
            yy = -L / 2 + .8 + k * (L - 1.6) / (nW - 1)
            _wheel(mb, (xc, yy, .42), .34, .10, wheel, dark)
        _wheel(mb, (xc, -L / 2 + .35, .55), .30, .10, wheel, dark)
        _wheel(mb, (xc, L / 2 - .30, .60), .27, .10, wheel, dark)
        # chắn bùn
        mb.box((sgn * (W / 2 - .22), 0, .98), (.46, L - .5, .05), paint)
        if d['skirt']:     # tấm giáp phụ (Schürzen) che xích
            mb.box((sgn * (W / 2 + .02), -.25, .62), (.035, L * .64, .72), paint)
    # tháp pháo
    tz0 = tz + hh + .2
    tr = d['tr']
    sec = []
    for z_, rad, sx_ in ((0, 1., 1.), (d['th'] * .55, 1.03, 1.), (d['th'], .84, .95)):
        sec.append((z_, rad, sx_))
    if d['boxy']:
        _loft_x(mb, [(-tr * .95 + d['tx'], [(-tr * .9, tz0), (tr * .9, tz0), (tr * .75, tz0 + d['th']), (-tr * .75, tz0 + d['th'])]),
                     (tr * .95 + d['tx'], [(-tr * .9, tz0), (tr * .9, tz0), (tr * .75, tz0 + d['th']), (-tr * .75, tz0 + d['th'])])], paint)
    else:
        mb.cyl((d['tx'], -.05, tz0), (d['tx'], -.05, tz0 + d['th'] * .62), tr, tr * 1.02, m=paint, seg=18)
        mb.cyl((d['tx'], -.05, tz0 + d['th'] * .62), (d['tx'], -.05, tz0 + d['th']), tr * 1.02, tr * .82, m=paint, seg=18)
    # pháo: nòng + mặt nạ + phanh đầu nòng
    gz = tz0 + d['th'] * .52
    gy0 = tr * .85 + d['tx'] * 0
    mb.box((0, gy0 - .15, gz), (.62, .30, .50), paint)
    mb.cyl((0, gy0 - .2, gz), (0, gy0 + d['gun'], gz), d['gr'], d['gr'] * .85, m=dark, seg=10)
    mb.cyl((0, gy0 + d['gun'] - .22, gz), (0, gy0 + d['gun'] + .05, gz), d['gr'] * 1.45, m=dark, seg=10)
    # nắp chỉ huy, nắp xạ thủ, súng máy, ăng-ten
    mb.cyl((d['tx'] + .38, -.2, tz0 + d['th']), (d['tx'] + .38, -.2, tz0 + d['th'] + .20), .26, .22, m=paint, seg=12)
    mb.box((d['tx'] - .38, .1, tz0 + d['th'] + .03), (.46, .46, .06), paint)
    mb.cyl((d['tx'] + .38, -.2, tz0 + d['th'] + .20), (d['tx'] + .38, .1, tz0 + d['th'] + .5), .018, m=dark, seg=6)
    mb.cyl((-W * .38, -L / 2 + .3, tz0), (-W * .38, -L / 2 + .3, tz0 + 2.4), .012, m=dark, seg=5)
    # đồ trang bị: thùng, cuộn bạt, cuốc xẻng, xích dự phòng
    for k in range(rng.randint(2, 4)):
        sgn = rng.choice((-1, 1))
        mb.box((sgn * (W / 2 - .25), rng.uniform(-L / 2 + 1.2, L / 2 - 1.8), 1.08), (.32, rng.uniform(.4, .8), .22), rng.choice((paint, wmat('tarp', '7A744F', .95), dark)))
    mb.box((0, -L / 2 + .45, tz + hh + .28), (W * .6, .55, .22), dark)            # lưới tản nhiệt sau
    mb.cyl((-.5, -L / 2 - .1, tz + hh - .1), (.5, -L / 2 - .1, tz + hh - .1), .09, m=dark, seg=8)  # ống xả
    for k in range(rng.randint(0, 2)):       # thùng phuy buộc sau xe
        mb.cyl((rng.uniform(-.8, .8), -L / 2 + .3 + k * .02, tz + hh + .42), (rng.uniform(-.8, .8), -L / 2 + .3, tz + hh + 1.0), .27, m=wmat('drum', '6E6A44', .8, .3), seg=12)
    if wreck:
        mb.xform((0, 0, 0), (rng.uniform(-.04, .04), 0, 0))
    return mb


def _tank_obj(rng, nation, wreck=False, style=None):
    mb = tank(rng, nation, style, wreck)
    return mb


# ------------------------------------------------------------------------------------------------ xe tải, jeep, xe bọc thép
def truck(rng, nation='us', wreck=False):
    L, W = 6.6, 2.35
    col = NATION_PAINT.get(nation, '66694A') if nation != 'de' else '7A7650'
    paint = wmat('trk', col, .7, 0.) if wreck else _paint(col, .7)
    dark = wmat('dark', '1A1B1B', .7, .5)
    rub = wmat('rubber', '1E1E1D', .8)
    glass = wmat('glass', '10161A', .1, .2)
    can = canvas('7B7752' if nation != 'su' else '5E6446', .2, 70.)
    mb = MB()
    mb.box((0, L / 2 - 1.5, .95), (W * .93, 1.45, .85), paint)            # cabin dưới
    mb.box((0, L / 2 - 1.55, 1.78), (W * .88, 1.35, .90), paint)           # cabin trên
    mb.box((0, L / 2 - 1.1, 1.82), (W * .86, .04, .62), glass)             # kính trước
    mb.box((0, L / 2 + .1, .85), (W * .90, 1.1, .75), paint)               # capô
    mb.box((0, L / 2 + .66, .78), (W * .72, .06, .52), dark)               # mặt nạ
    mb.box((0, -.9, .78), (W, 3.6, .22), paint)                           # thùng
    for sgn in (-1, 1):
        mb.box((sgn * W / 2, -.9, 1.15), (.06, 3.6, .55), paint)
        mb.box((sgn * (W / 2 - .02), L / 2 - 1.5, 1.4), (.05, 1.3, .5), paint)
    mb.box((0, -2.65, 1.15), (W, .06, .55), paint)
    # khung vòm bạt
    for k in range(5):
        yy = -2.4 + k * .86
        mb.prism([(-W / 2 + .04, 1.3), (-W / 2 + .1, 1.8), (-W * .28, 2.35), (0, 2.5), (W * .28, 2.35), (W / 2 - .1, 1.8), (W / 2 - .04, 1.3)], yy - .02, yy + .02, wmat('bow', '4A3E2C', .8))
    mb.prism([(-W / 2 + .02, 1.3), (-W / 2 + .08, 1.8), (-W * .28, 2.38), (0, 2.52), (W * .28, 2.38), (W / 2 - .08, 1.8), (W / 2 - .02, 1.3)], -2.62, 1.0, can)
    for yy in (-L / 2 + .9, -L / 2 + 2.2, L / 2 - .5):
        for sgn in (-1, 1):
            _wheel(mb, (sgn * (W / 2 - .06), yy, .52), .52, .30, rub, wmat('hub', '5C5A48', .6, .6))
    mb.cyl((-W / 2 - .08, L / 2 - 1.6, 1.15), (-W / 2 - .08, L / 2 - 1.6, 1.85), .03, m=dark, seg=6)
    mb.xform((0, 0, 0), (0, 0, 0))
    return mb


def jeep(rng, nation='us', wreck=False):
    col = NATION_PAINT.get(nation, '66694A')
    paint = wmat('jeep', col, .7) if wreck else _paint(col, .65)
    dark = wmat('dark', '1A1B1B', .7, .5)
    rub = wmat('rubber', '1E1E1D', .8)
    mb = MB()
    mb.box((0, .4, .72), (1.45, 2.6, .42), paint)
    mb.box((0, 1.65, .85), (1.4, .95, .40), paint)                       # capô
    mb.box((0, 2.12, .72), (1.2, .06, .38), dark)
    mb.box((0, -.55, .98), (1.35, 1.05, .08), dark)
    for sx in (-.38, .38):
        mb.box((sx, -.12, 1.0), (.52, .5, .14), wmat('seat', '4A4430', .9))
        mb.box((sx, -.42, 1.28), (.52, .12, .42), wmat('seat', '4A4430', .9))
    mb.box((0, 1.15, 1.28), (1.3, .05, .46), wmat('glass', '10161A', .1, .2))   # kính chắn gió
    for sx in (-.65, .65):
        mb.cyl((sx, 1.1, 1.0), (sx, 1.15, 1.5), .015, m=dark, seg=5)
    for yy in (1.38, -.68):
        for sgn in (-1, 1):
            _wheel(mb, (sgn * .72, yy, .36), .36, .22, rub, wmat('hub', '5C5A48', .6, .6))
    _wheel(mb, (0, -1.1, .85), .34, .20, rub, wmat('hub', '5C5A48', .6, .6), axis='y')
    mb.cyl((.5, -.95, .80), (.5, -.95, 1.1), .09, m=wmat('can', '5C6B3E', .8), seg=8)
    return mb


def halftrack(rng, nation='us', wreck=False):
    col = NATION_PAINT.get(nation, '66694A')
    paint = _paint(col, .68)
    dark = wmat('dark', '1A1B1B', .7, .5)
    trk = wmat('track', '262522', .85)
    mb = MB()
    mb.box((0, 1.15, 1.05), (2.1, 1.4, .8), paint)
    mb.box((0, -1.1, 1.38), (2.2, 3.3, .78), paint)
    mb.box((0, -.1, 1.9), (1.9, .08, .5), wmat('glass', '10161A', .1, .2))
    for sgn in (-1, 1):
        _prism_x(mb, [(-3.0, .45), (-2.7, .1), (-.4, .1), (-.15, .5), (-.4, .8), (-2.7, .8)], sgn * 1.0, sgn * 1.25 if sgn > 0 else sgn * 1.25, trk)
        _wheel(mb, (sgn * 1.05, 1.6, .5), .5, .28, wmat('rubber', '1E1E1D', .8), dark)
    mb.cyl((.0, -.9, 1.75), (.0, -.3, 1.75), .035, m=dark, seg=8)
    return mb


def howitzer(rng, nation='us', wreck=False):
    col = NATION_PAINT.get(nation, '66694A')
    paint = _paint(col, .7)
    dark = wmat('dark', '1A1B1B', .6, .6)
    rub = wmat('rubber', '1E1E1D', .8)
    mb = MB()
    for sgn in (-1, 1):
        _wheel(mb, (sgn * 1.05, 0, .55), .55, .22, rub, wmat('hub', '5C5A48', .6, .6))
        mb.cyl((sgn * 1.0, -.2, .55), (sgn * .15, -3.3, .45), .07, m=dark, seg=6)    # càng
    mb.box((0, .4, .95), (1.7, .8, .55), paint)                               # giá
    mb.box((0, .62, 1.52), (1.3, .08, .9), paint)                             # khiên
    mb.cyl((0, -.3, 1.15), (0, 2.4, 1.38), .13, .10, m=dark, seg=10)        # nòng
    mb.cyl((0, 2.38, 1.38), (0, 2.7, 1.40), .17, .15, m=dark, seg=10)
    return mb


# ------------------------------------------------------------------------------------------------ máy bay
INSIGNIA = {
    'us': ('star', ['1E3C7A', 'EEEEEE']), 'gb': ('round', ['1E3C7A', 'EEEEEE', 'B22A2A']), 'fr': ('round', ['B22A2A', 'EEEEEE', '1E3C7A']),
    'su': ('rstar', ['B22A2A']), 'de': ('cross', ['111111', 'EEEEEE']), 'pl': ('chess', ['B22A2A', 'EEEEEE']), 'jp': ('disc', ['B22A2A']),
    'it': ('round', ['2E6B3A', 'EEEEEE', 'B22A2A']), 'au': ('round', ['1E3C7A', 'EEEEEE', 'B22A2A']), 'ca': ('round', ['1E3C7A', 'EEEEEE', 'B22A2A']),
    'nl': ('round', ['E87A1E', 'EEEEEE']), 'gr': ('round', ['1E3C7A', 'EEEEEE']), 'fi': ('cross', ['1E3C7A', 'EEEEEE']), 'cn': ('sun', ['1E3C7A', 'EEEEEE', 'B22A2A']),
    'vn': ('rstar', ['B22A2A']), 'sv': ('disc', ['F0C020']), 'kr': ('disc', ['1E3C7A']), 'nz': ('round', ['1E3C7A', 'EEEEEE', 'B22A2A'])}


def _insignia(mb, nation, c, r):
    """Phù hiệu quốc gia nằm trên mặt phẳng ngang (cánh): vòng tròn đồng tâm, ngôi sao, hoặc thập tự."""
    kind, cols = INSIGNIA.get(nation, ('round', ['1E3C7A', 'EEEEEE']))
    mats = [wmat('ins' + h, h, .7) for h in cols]

    def disc(rad, m, dz):
        mb.cyl((c[0], c[1], c[2] + dz), (c[0], c[1], c[2] + dz + .004), rad, m=m, seg=18)

    if kind in ('round', 'star', 'sun'):
        for k, m in enumerate(mats[:3]):
            disc(r * (1 - .28 * k), m, .003 * (k + 1))
        if kind == 'star':
            mb.box((c[0], c[1], c[2] + .012), (r * 1.7, r * .22, .004), mats[1] if len(mats) > 1 else mats[0])
    elif kind == 'disc':
        disc(r * .72, mats[0], .004)
    elif kind == 'rstar':
        disc(r, mats[0], .004)
        mb.box((c[0], c[1], c[2] + .010), (r * 1.1, r * .3, .004), wmat('insEEE', 'EEEEEE', .7))
    elif kind == 'cross':
        mb.box((c[0], c[1], c[2] + .004), (r * 2, r * .55, .006), mats[1])
        mb.box((c[0], c[1], c[2] + .004), (r * .55, r * 2, .006), mats[1])
        mb.box((c[0], c[1], c[2] + .007), (r * 1.8, r * .38, .006), mats[0])
        mb.box((c[0], c[1], c[2] + .007), (r * .38, r * 1.8, .006), mats[0])
    else:
        disc(r, mats[0], .004)


def fighter(rng, nation='us', wreck=False, jet=False):
    skin = {'us': 'A8AAAD', 'gb': '4C5A3E', 'su': '5A6B4A', 'de': '6E7A82', 'jp': '8C9A70', 'fr': '5E6B4C', 'vn': 'B8BAC0', 'sv': 'A8AAAD'}.get(nation, '7A8470')
    metal = wmat('skin', skin, .38, .55)
    under = wmat('under', 'B8C2C8' if nation not in ('jp',) else 'C8D0C0', .4, .4)
    dark = wmat('dark', '1A1B1B', .6, .5)
    glass = wmat('glassc', '31404A', .08, .1)
    mb = MB()
    L = 9.0
    # thân: mặt cắt thay đổi
    stations = [(L / 2, .08), (L / 2 - .5, .34), (L / 2 - 1.8, .55), (L / 2 - 3.2, .62), (L / 2 - 5.0, .52), (L / 2 - 6.8, .32), (-L / 2, .12)]
    mb.loft([(y, _ring(r, 12, 1., 1.05, 0, 1.5)) for y, r in stations], m=metal)
    # cánh: lofting dọc x
    span = 5.4
    for sgn in (-1, 1):
        secs = []
        for u in (0., .45, 1.):
            x = sgn * (.45 + span * u)
            ch = 2.5 - 1.5 * u
            yc = .25 - .5 * u
            th = .26 - .12 * u
            z0 = 1.3 + .16 * u
            secs.append((x, [(yc + ch * .5, z0), (yc + ch * .25, z0 + th * .5), (yc - ch * .25, z0 + th * .45), (yc - ch * .5, z0 - .02), (yc - ch * .2, z0 - th * .3), (yc + ch * .2, z0 - th * .3)]))
        _loft_x(mb, secs if sgn > 0 else secs, metal)
        _insignia(mb, nation, (sgn * 3.6, -.25, 1.42), .46)
        mb.box((sgn * 5.45, -.2, 1.42), (.1, .6, .08), wmat('tip', 'D8D6C0', .5))
    # đuôi đứng và đuôi ngang
    mb.box((0, -L / 2 + .7, 2.15), (.09, 1.7, 1.2), metal, rot=(-.18, 0, 0))
    for sgn in (-1, 1):
        mb.box((sgn * 1.15, -L / 2 + .5, 1.55), (2.1, .95, .07), metal)
    # kính buồng lái
    mb.sph((0, .55, 2.0), .56, m=glass, seg=14, sc=(.62, 1.6, .55))
    mb.box((0, .55, 1.62), (.62, 1.4, .3), metal)
    # động cơ
    if jet:
        mb.cyl((0, -L / 2 - .3, 1.5), (0, -L / 2 + .3, 1.5), .26, .32, m=dark, seg=12)
        mb.cyl((0, L / 2, 1.5), (0, L / 2 + .1, 1.5), .22, .1, m=dark, seg=12)
    else:
        mb.cyl((0, L / 2 - .1, 1.5), (0, L / 2 + .55, 1.5), .36, .06, m=wmat('spin', '2A2A2A', .5, .3), seg=14)
        for a in (0., 2.094, 4.19):
            ax, az = math.sin(a), math.cos(a)
            mb.box((ax * .85, L / 2 + .35, 1.5 + az * .85), (.15 * abs(az) + .06, .035, 1.75 * abs(az) + .12 * abs(ax)), dark)
    # bánh xe thu vào (hạ cánh) — cho máy bay đậu
    for sgn in (-1, 1):
        mb.cyl((sgn * 1.0, .1, .5), (sgn * 1.0, .1, 1.2), .05, m=dark, seg=6)
        _wheel(mb, (sgn * 1.0, .1, .48), .46, .2, wmat('rubber', '1E1E1D', .8), dark)
    _wheel(mb, (0, -L / 2 + .8, .3), .2, .1, wmat('rubber', '1E1E1D', .8), dark)
    mb.xform((0, 0, 0))
    return mb


def bomber(rng, nation='us', wreck=False):
    skin = {'us': 'A8AAAD', 'gb': '4C5A3E', 'su': '5A6B4A', 'de': '6E7A82', 'jp': '8C9A70'}.get(nation, '7A8470')
    metal = wmat('skin', skin, .4, .5)
    dark = wmat('dark', '1A1B1B', .6, .5)
    glass = wmat('glassc', '31404A', .08, .1)
    mb = MB()
    L = 22.5
    stations = [(L / 2, .25), (L / 2 - 1.0, 1.0), (L / 2 - 3.0, 1.45), (L / 2 - 8.0, 1.5), (L / 2 - 14.0, 1.2), (-L / 2, .25)]
    mb.loft([(y, _ring(r, 12, 1., 1.0, 0, 2.6)) for y, r in stations], m=metal)
    for sgn in (-1, 1):
        secs = []
        for u in (0., .5, 1.):
            x = sgn * (1.2 + 14 * u)
            ch = 4.0 - 2.2 * u
            th = .6 - .3 * u
            secs.append((x, [(ch * .5, 2.5), (ch * .25, 2.5 + th * .5), (-ch * .25, 2.5 + th * .45), (-ch * .5, 2.45), (-ch * .2, 2.5 - th * .3), (ch * .2, 2.5 - th * .3)]))
        _loft_x(mb, secs, metal)
        _insignia(mb, nation, (sgn * 9.0, -.5, 2.8), .85)
        for ex in (4.5, 8.0):
            xx = sgn * ex
            mb.cyl((xx, 1.0, 2.4), (xx, 3.2, 2.4), .48, .42, m=metal, seg=12)
            mb.cyl((xx, 3.2, 2.4), (xx, 3.55, 2.4), .4, .06, m=wmat('spin', '2A2A2A', .5, .3), seg=14)
            for a in (0., 2.094, 4.19):
                ax, az = math.sin(a), math.cos(a)
                mb.box((xx + ax * 1.2, 3.4, 2.4 + az * 1.2), (.2 * abs(az) + .08, .04, 2.4 * abs(az) + .2 * abs(ax)), dark)
        mb.box((sgn * 3.8, -L / 2 + 1.0, 2.6), (3.4, 1.7, .1), metal)
    mb.box((0, -L / 2 + 1.1, 4.5), (.14, 2.6, 3.4), metal)
    mb.sph((0, L / 2 - 1.4, 3.1), 1.1, m=glass, seg=12, sc=(.9, 1.2, .7))
    for sgn in (-1, 1):
        mb.cyl((sgn * 3.0, 1.4, 1.8), (sgn * 3.0, 1.4, 2.4), .12, m=dark, seg=6)
        _wheel(mb, (sgn * 3.0, 1.4, 1.2), 1.0, .5, wmat('rubber', '1E1E1D', .8), dark)
    return mb


def helicopter(rng, nation='sv', wreck=False):
    col = {'us': '5D6240', 'sv': '5D6240', 'vn': '4A5436', 'au': '5D6240'}.get(nation, '5D6240')
    paint = _paint(col, .55)
    dark = wmat('dark', '1A1B1B', .6, .5)
    glass = wmat('glassc', '2A3A44', .08, .1)
    mb = MB()
    mb.loft([(2.3, _ring(.35, 10, 1., 1., 0, 1.7)), (1.3, _ring(.95, 10, 1., 1.05, 0, 1.75)), (-.3, _ring(1.1, 10, 1.05, 1.1, 0, 1.85)), (-1.7, _ring(.75, 10, 1., 1., 0, 1.9)), (-2.2, _ring(.28, 10, 1., 1., 0, 2.05))], m=paint)
    mb.sph((0, 1.55, 1.95), 1.0, m=glass, seg=12, sc=(.9, 1., .75))
    mb.cyl((0, -2.0, 2.05), (0, -7.0, 2.35), .24, .1, m=paint, seg=8)                  # đuôi
    mb.box((0, -7.0, 2.85), (.07, 1.05, 1.25), paint)
    mb.cyl((0, -.3, 2.75), (0, -.3, 3.25), .14, m=dark, seg=8)
    for a in (0., 1.571):
        mb.box((math.sin(a) * 4.25, -.3, 3.25), (8.6 * abs(math.sin(a)) + .3 * abs(math.cos(a)), 8.6 * abs(math.cos(a)) + .3 * abs(math.sin(a)), .035), dark)
    for sgn in (-1, 1):
        mb.cyl((sgn * 1.0, -1.6, .3), (sgn * 1.0, 1.9, .3), .045, m=dark, seg=6)
        for yy in (-1.0, 1.0):
            mb.cyl((sgn * 1.0, yy, .3), (sgn * .8, yy, 1.05), .035, m=dark, seg=6)
    mb.box((.0, .1, 1.3), (1.95, 1.6, .12), dark)
    if rng.random() < .6:
        for sgn in (-1, 1):
            mb.box((sgn * 1.12, .0, 1.55), (.06, 1.5, 1.0), wmat('cabin', '22262A', .8))
    return mb


# ------------------------------------------------------------------------------------------------ tàu thuyền
def destroyer(rng, nation='us'):
    hull = wmat('hullgrey', {'us': '7C8590', 'gb': '6C7782', 'de': '747C84', 'jp': '6E7680'}.get(nation, '767E88'), .55, .35)
    red = wmat('boot', '6E2B24', .8)
    dk = wmat('deck', '5A5E5E', .75)
    dark = wmat('dark', '1A1B1B', .6, .5)
    mb = MB()
    L, B = 112., 11.
    stations = [(L / 2, .2, .1), (L / 2 - 6., 2.8, .45), (L / 2 - 25., 4.6, .95), (0., B / 2, 1.0), (-L / 2 + 30., B / 2 - .3, 1.0), (-L / 2 + 5., B / 2 - 1.8, .95), (-L / 2, B / 2 - 3.6, .8)]
    secs = []
    for y, hw, fr in stations:
        zt = 8.2 if y > L / 2 - 28 else 6.6
        secs.append((y, [(-hw * .4, -1.8), (-hw, 1.0), (-hw, zt), (hw, zt), (hw, 1.0), (hw * .4, -1.8)]))
    mb.loft(secs, m=hull)
    mb.box((0, 0, 6.65 + .02), (B - 1.0, L - 8, .06), dk)
    mb.box((0, 18, 11.5), (7.5, 14, 4.6), hull)
    mb.box((0, 21, 15.5), (5.2, 6.5, 3.4), hull)
    for yy, hh_ in ((-8., 6.), (-20., 5.)):
        mb.cyl((0, yy, 9), (0, yy, 9 + hh_), 2.0, 1.4, m=hull, seg=12)
        mb.cyl((0, yy, 9 + hh_), (0, yy, 9 + hh_ + .6), 1.4, 1.5, m=dark, seg=12)
    for yy in (32., 12., -34.):
        mb.cyl((0, yy, 8.2), (0, yy, 9.6), 2.0, m=hull, seg=14)
        mb.cyl((0, yy + 0.2, 9.1), (0, yy + 6.5, 9.4), .16, m=dark, seg=8)
    mb.cyl((0, 14, 17), (0, 14, 29), .18, m=hull, seg=6)
    mb.box((0, 0, .5), (B * 1.01, L * .95, 1.2), red)
    mb.xform((0, 0, 0))
    return mb


def landing_craft(rng, nation='us'):
    hull = wmat('lc', '6A6E50', .7, .2)
    dark = wmat('dark', '1A1B1B', .6, .5)
    mb = MB()
    L, B = 11.5, 3.2
    mb.loft([(L / 2, [(-B * .25, .15), (-B * .5, 1.0), (-B * .5, 1.9), (B * .5, 1.9), (B * .5, 1.0), (B * .25, .15)]),
             (-L / 2, [(-B * .4, .1), (-B * .5, .9), (-B * .5, 1.9), (B * .5, 1.9), (B * .5, .9), (B * .4, .1)])], m=hull)
    mb.box((0, L / 2 + .3, 1.35), (B * .96, .12, 1.7), hull, rot=(.18, 0, 0))      # cửa dốc
    mb.box((0, -L / 2 + 1.2, 2.6), (1.4, 1.5, 1.4), hull)
    return mb


def patrol_boat(rng, nation='sv'):
    hull = wmat('pbr', '5D6240', .55, .2)
    dark = wmat('dark', '1A1B1B', .6, .5)
    mb = MB()
    L, B = 9.5, 3.2
    mb.loft([(L / 2, [(-.15, .4), (-B * .3, .6), (-B * .3, 1.1), (B * .3, 1.1), (B * .3, .6), (.15, .4)]),
             (L / 2 - 2.4, [(-B * .45, .1), (-B * .5, .7), (-B * .5, 1.1), (B * .5, 1.1), (B * .5, .7), (B * .45, .1)]),
             (-L / 2, [(-B * .45, .1), (-B * .5, .7), (-B * .5, 1.1), (B * .5, 1.1), (B * .5, .7), (B * .45, .1)])], m=hull)
    mb.box((0, -.5, 1.6), (1.8, 3.0, 1.1), hull)
    mb.box((0, 3.4, 1.35), (1.1, 1.2, .55), hull)
    mb.cyl((0, 3.4, 1.7), (0, 4.4, 1.8), .045, m=dark, seg=8)
    mb.cyl((0, -3.4, 1.1), (0, -4.2, 1.8), .06, m=dark, seg=8)
    return mb


def sampan(rng, nation='vn'):
    wood = wmat('sampan', '4E3A26', .85)
    thatch = wmat('thatch', '8C7A48', .95)
    mb = MB()
    L, B = 6.0, 1.3
    mb.loft([(L / 2, [(-.05, .35), (-.2, .5), (.2, .5), (.05, .35)]), (L / 4, [(-B * .4, .0), (-B * .5, .45), (B * .5, .45), (B * .4, .0)]),
             (-L / 4, [(-B * .4, .0), (-B * .5, .45), (B * .5, .45), (B * .4, .0)]), (-L / 2, [(-.05, .35), (-.2, .55), (.2, .55), (.05, .35)])], m=wood)
    mb.prism([(-B * .55, .45), (-B * .5, .95), (0, 1.25), (B * .5, .95), (B * .55, .45)], -1.2, 1.1, thatch)
    mb.cyl((.55, -L / 2 - .6, .5), (.55, -L / 2 + 1.0, 1.3), .03, m=wood, seg=6)
    return mb


def galley(rng, nation='a', side_hex='9A3B35'):
    """Thuyền chiến chèo thời cổ: thân dài thấp, mũi nhọn có mũi nhọn húc, hai hàng mái chèo, cột buồm vuông."""
    wood = wmat('galleywood', '6B5236', .8)
    dwood = wmat('galleydark', '3E2E1E', .85)
    sail = canvas(side_hex, .15, 40.)
    mb = MB()
    L, B = 34., 5.2
    mb.loft([(L / 2, [(-.1, .5), (-.25, 1.4), (.25, 1.4), (.1, .5)]), (L / 2 - 4, [(-B * .3, .1), (-B * .45, 1.0), (B * .45, 1.0), (B * .3, .1)]),
             (0, [(-B * .38, -.2), (-B * .5, 1.1), (B * .5, 1.1), (B * .38, -.2)]), (-L / 2 + 5, [(-B * .35, .0), (-B * .48, 1.2), (B * .48, 1.2), (B * .35, .0)]),
             (-L / 2, [(-.3, .4), (-B * .3, 2.3), (B * .3, 2.3), (.3, .4)])], m=wood)
    mb.cyl((0, L / 2 + .2, .15), (0, L / 2 + 3.0, .05), .22, .04, m=wmat('bronze', '8A6A30', .45, .8), seg=8)
    for sgn in (-1, 1):
        for k in range(15):
            yy = -L / 2 + 5 + k * 1.6
            mb.cyl((sgn * B * .5, yy, 1.1), (sgn * (B * .5 + 3.2), yy + .3, -.1), .035, m=dwood, seg=5)
            mb.box((sgn * (B * .5 + 3.2), yy + .3, -.1), (.35, .8, .02), dwood, rot=(0, 0, 0))
    mb.cyl((0, 2.0, 1.1), (0, 2.0, 11.5), .16, .11, m=dwood, seg=8)
    mb.box((0, 2.0, 9.7), (9.4, .06, 4.0), sail)
    mb.cyl((-4.7, 2.0, 11.7), (4.7, 2.0, 11.7), .09, m=dwood, seg=6)
    mb.box((0, -L / 2 + 2.2, 2.9), (2.4, 3.8, .12), wood)
    mb.xform((0, 0, .0))
    return mb


def longship(rng, nation='a', side_hex='8A2A22'):
    wood = wmat('longwood', '7A5A38', .8)
    dwood = wmat('longdark', '3E2E1E', .85)
    mb = MB()
    L, B = 22., 4.4
    for end in (1, -1):
        pass
    mb.loft([(L / 2, [(-.05, 2.6), (-.15, 3.6), (.15, 3.6), (.05, 2.6)]), (L / 2 - 2.2, [(-B * .15, .5), (-B * .38, 1.4), (B * .38, 1.4), (B * .15, .5)]),
             (0, [(-B * .38, .0), (-B * .5, 1.3), (B * .5, 1.3), (B * .38, .0)]), (-L / 2 + 2.2, [(-B * .15, .5), (-B * .38, 1.4), (B * .38, 1.4), (B * .15, .5)]),
             (-L / 2, [(-.05, 2.6), (-.15, 3.4), (.15, 3.4), (.05, 2.6)])], m=wood)
    mb.sph((0, L / 2 + .1, 3.9), .35, m=dwood, seg=8, sc=(.5, 1.4, 1.1))
    for sgn in (-1, 1):
        for k in range(12):
            yy = -L / 2 + 3.5 + k * 1.35
            mb.cyl((sgn * (B * .5 + .05), yy, 1.35), (sgn * (B * .5 + .06), yy, 1.35), .43, m=wmat('shield' + str(k % 3), ['B22A2A', 'D8C060', '2E4A7A'][k % 3], .7), seg=12)
            mb.cyl((sgn * B * .5, yy, 1.0), (sgn * (B * .5 + 2.6), yy + .2, -.15), .03, m=dwood, seg=5)
    mb.cyl((0, 1.0, 1.2), (0, 1.0, 10.5), .12, .09, m=dwood, seg=8)
    mb.box((0, 1.0, 8.4), (7.4, .05, 4.0), canvas(side_hex, .1, 40.))
    mb.xform((0, 0, 0))
    return mb


def cog(rng, nation='a', side_hex='2F5D8A'):
    wood = wmat('cogwood', '5C4630', .85)
    dwood = wmat('cogdark', '3A2A1C', .9)
    mb = MB()
    L, B = 22., 7.
    mb.loft([(L / 2, [(-.2, .5), (-B * .3, 2.4), (B * .3, 2.4), (.2, .5)]), (L / 4, [(-B * .38, .0), (-B * .5, 2.6), (B * .5, 2.6), (B * .38, .0)]),
             (-L / 4, [(-B * .4, .0), (-B * .5, 2.6), (B * .5, 2.6), (B * .4, .0)]), (-L / 2, [(-B * .3, 1.0), (-B * .42, 3.4), (B * .42, 3.4), (B * .3, 1.0)])], m=wood)
    mb.box((0, L / 2 - 2.0, 3.6), (B * .75, 3.6, 2.0), dwood)
    mb.box((0, -L / 2 + 2.0, 4.4), (B * .8, 4.0, 2.4), dwood)
    mb.cyl((0, 2.0, 2.6), (0, 2.0, 15.0), .22, .15, m=dwood, seg=8)
    mb.box((0, 2.1, 10.2), (10.5, .06, 6.5), canvas(side_hex, .12, 40.))
    mb.cyl((-5.3, 2.0, 13.4), (5.3, 2.0, 13.4), .11, m=dwood, seg=6)
    return mb


def sailboat(rng):
    return sampan(rng)


# ------------------------------------------------------------------------------------------------ máy công thành, xe ngựa thời cổ
def catapult(rng, nation='a'):
    wood = wmat('sw', '7A5A38', .85)
    dwood = wmat('swd', '4A3626', .9)
    rope = wmat('rope', '8B7B58', .9)
    mb = MB()
    mb.box((0, 0, .25), (2.2, 4.4, .35), wood)
    for sgn in (-1, 1):
        mb.box((sgn * 1.2, 0, 1.4), (.28, .35, 2.2), wood)
        _wheel(mb, (sgn * 1.25, -1.5, .5), .5, .18, dwood, wmat('hubw', '2A2A2A', .6, .6))
        _wheel(mb, (sgn * 1.25, 1.5, .5), .5, .18, dwood, wmat('hubw', '2A2A2A', .6, .6))
    mb.cyl((-1.2, 0, 2.3), (1.2, 0, 2.3), .14, m=dwood, seg=8)                   # xà ngang
    mb.cyl((0, -.1, 2.3), (0, 2.8, 4.1), .09, m=wood, seg=6)                      # cánh tay ném
    mb.sph((0, 2.9, 4.2), .34, m=wmat('stone', '6A6860', .9), seg=8)
    mb.cyl((0, -.6, 2.1), (0, -2.0, .5), .015, m=rope, seg=4)
    return mb


def trebuchet(rng, nation='a'):
    wood = wmat('sw', '7A5A38', .85)
    dwood = wmat('swd', '4A3626', .9)
    rope = wmat('rope', '8B7B58', .9)
    mb = MB()
    mb.box((0, 0, .3), (3.4, 6.4, .5), wood)
    for sgn in (-1, 1):
        mb.cyl((sgn * 1.4, -.8, .3), (sgn * .35, 0, 6.8), .17, m=wood, seg=6)
        mb.cyl((sgn * 1.4, .8, .3), (sgn * .35, 0, 6.8), .17, m=wood, seg=6)
    mb.cyl((-.9, 0, 6.8), (.9, 0, 6.8), .15, m=dwood, seg=8)
    mb.cyl((0, -2.6, 8.4), (0, 5.4, 4.9), .14, .08, m=wood, seg=6)               # cần
    mb.box((0, -2.8, 8.1), (1.6, 1.3, 1.5), dwood)                              # đối trọng
    mb.cyl((0, 5.4, 4.9), (0, 7.8, 2.6), .012, m=rope, seg=4)
    mb.sph((0, 7.8, 2.5), .32, m=wmat('stone', '6A6860', .9), seg=8)
    return mb


def siege_tower(rng, nation='a'):
    wood = wmat('sw', '6B4F32', .88)
    dwood = wmat('swd', '3E2E1E', .9)
    hide = wmat('hide', '7C6A4A', .95)
    mb = MB()
    W, D, H = 4.4, 4.4, 12.5
    for sx in (-1, 1):
        for sy in (-1, 1):
            mb.box((sx * W / 2, sy * D / 2, H / 2), (.34, .34, H), dwood)
    for z in (1.0, 4.5, 8.0, 11.5):
        for sgn in (-1, 1):
            mb.box((sgn * W / 2, 0, z), (.2, D, .24), wood)
            mb.box((0, sgn * D / 2, z), (W, .2, .24), wood)
    mb.box((0, D / 2 + .05, H * .45), (W, .1, H * .9), hide)
    mb.box((0, -D / 2 - .05, H * .45), (W, .1, H * .9), hide)
    for sgn in (-1, 1):
        mb.box((sgn * (W / 2 + .05), 0, H * .45), (.1, D, H * .9), hide)
    mb.box((0, D / 2 + .1, 11.8), (W * .9, .06, 1.3), wmat('port', '101010', .9))
    mb.box((0, D / 2 + 1.2, 11.2), (W * .75, 2.2, .1), wood, rot=(.0, 0, 0))     # cầu thả
    for sx in (-1, 1):
        for sy in (-1, 1):
            _wheel(mb, (sx * (W / 2 + .1), sy * D / 2 * .9, .55), .55, .26, dwood, wmat('hubw', '2A2A2A', .6, .6))
    return mb


def ram(rng, nation='a'):
    wood = wmat('sw', '6B4F32', .88)
    dwood = wmat('swd', '3E2E1E', .9)
    hide = wmat('hide', '7C6A4A', .95)
    mb = MB()
    mb.prism([(-1.4, 0), (1.4, 0), (1.4, 2.2), (0, 3.1), (-1.4, 2.2)], -3.2, 3.2, hide)
    mb.cyl((0, -4.8, 1.2), (0, 4.4, 1.2), .24, m=dwood, seg=8)
    mb.sph((0, 4.55, 1.2), .3, m=wmat('iron', '3A3B3E', .5, .8), seg=8)
    for sgn in (-1, 1):
        for yy in (-2.5, 2.5):
            _wheel(mb, (sgn * 1.45, yy, .45), .45, .2, dwood, wmat('hubw', '2A2A2A', .6, .6))
    return mb


def chariot(rng, nation='a'):
    wood = wmat('sw', '7A5A38', .85)
    dwood = wmat('swd', '4A3626', .9)
    mb = MB()
    mb.box((0, 0, 1.0), (1.2, 1.0, .08), wood)
    mb.box((0, -.5, 1.4), (1.2, .06, .8), wood)
    for sgn in (-1, 1):
        mb.box((sgn * .6, .0, 1.4), (.06, 1.0, .8), wood)
        _wheel(mb, (sgn * .72, -.1, .6), .6, .08, dwood, wmat('hubw', '2A2A2A', .6, .6))
    mb.cyl((0, .5, 1.0), (0, 3.0, .9), .06, m=wood, seg=6)
    return mb


def cart(rng, nation='a'):
    wood = wmat('sw', '7A5A38', .85)
    dwood = wmat('swd', '4A3626', .9)
    mb = MB()
    mb.box((0, 0, .95), (1.7, 3.2, .12), wood)
    for sgn in (-1, 1):
        mb.box((sgn * .85, 0, 1.3), (.07, 3.2, .6), wood)
        _wheel(mb, (sgn * .98, .1, .6), .6, .1, dwood, wmat('hubw', '2A2A2A', .6, .6))
    mb.box((0, -1.6, 1.3), (1.7, .07, .6), wood)
    mb.cyl((0, 1.6, 1.0), (0, 4.0, .8), .06, m=wood, seg=6)
    for k in range(3):
        mb.box((rng.uniform(-.4, .4), rng.uniform(-.9, .9), 1.35), (.5, .5, .5), canvas('8A7A58', .2, 60.))
    return mb


VEH = {
    'tank': tank, 'truck': truck, 'jeep': jeep, 'halftrack': halftrack, 'howitzer': howitzer, 'fighter': fighter, 'bomber': bomber, 'helicopter': helicopter,
    'destroyer': destroyer, 'landing_craft': landing_craft, 'patrol_boat': patrol_boat, 'sampan': sampan, 'galley': galley, 'longship': longship, 'cog': cog,
    'catapult': catapult, 'trebuchet': trebuchet, 'siege_tower': siege_tower, 'ram': ram, 'chariot': chariot, 'cart': cart}


def vehicle(kind, x, y, rot=0., z=0., rng=None, nation='us', wreck=False, tilt=(0, 0), scale=1., **kw):
    """Đặt một phương tiện tại (x,y), mũi hướng theo góc rot (rad, 0 = hướng +Y). Trả về object."""
    rng = rng or random.Random(int(abs(x * 31 + y * 17)) + 7)
    fn = VEH[kind]
    if kind in ('tank', 'truck', 'jeep', 'halftrack', 'howitzer', 'bomber', 'fighter', 'helicopter'):
        kw = dict(kw, wreck=wreck)
    mb = fn(rng, nation, **kw)
    mb.xform((x, y, z), (tilt[0], tilt[1], rot), scale)
    return mb.obj(kind.title(), shadow=True, bevel=.035 if kind in ('tank', 'truck', 'jeep', 'halftrack', 'howitzer') else .02)
