"""Phương tiện chi tiết cao: thay các mô hình khối của life-vehicles.py bằng bản dựng đúng cấu tạo thật (xe tăng có xích từng mắt, bánh xe,
tháp pháo đúc, nắp, lưới tản nhiệt, đồ trang bị; xe tải/jeep; máy bay; trực thăng; tàu có lan can, tháp pháo, ra-đa...).

Nạp ngay sau life-vehicles.py (dùng lại MB, wmat, TANKS, vehicle... của file đó) và trước life-battle.py. Mũi hướng +Y, đặt trên z=0, đơn vị mét.
Sơn có bụi bẩn / trầy xước sinh bằng nút shader theo toạ độ vật (không trượt khi xe chạy), bề mặt bo cạnh + làm mịn pháp tuyến có trọng số.
"""
import math, random
import bmesh
from mathutils import Vector, Matrix, Euler

HAVE_HD = True
_HDM = {}
_env_reset_hd = env_reset


def env_reset():
    """Sang cảnh mới thì Blender xoá sạch dữ liệu: vật liệu đã nhớ phải bỏ, nếu không báo «StructRNA ... has been removed» ở cảnh thứ hai."""
    _env_reset_hd()
    _HDM.clear()


def _hdc(hexcol):
    c = tuple(int(hexcol[i:i + 2], 16) / 255. for i in (0, 2, 4))
    return tuple((x / 12.92 if x < .04045 else ((x + .055) / 1.055) ** 2.4) for x in c) + (1.,)


def hd_paint(hexcol, rough=.6, dirt=.55, wear=.4, metal=0., dust=(.36, .29, .20), height=1.0, plates=None):
    """Sơn quân sự: màu gốc nhấp nháy nhẹ, bùn / bụi bám từ dưới lên (theo độ cao trong vật), bụi trên mặt nằm ngang, trầy lộ kim loại ở chỗ nhiễu cao tần."""
    key = ('paint', hexcol, rough, dirt, wear, metal, dust, height, plates)
    if key in _HDM:
        return _HDM[key]
    m = bpy.data.materials.new('hd_' + hexcol)
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes['Principled BSDF']
    N, L = nt.nodes.new, nt.links.new
    tc = N('ShaderNodeTexCoord')
    geo = N('ShaderNodeNewGeometry')
    sp = N('ShaderNodeSeparateXYZ')
    L(tc.outputs['Object'], sp.inputs['Vector'])
    nA = N('ShaderNodeTexNoise')
    nA.inputs['Scale'].default_value = 9.
    nA.inputs['Detail'].default_value = 7.
    L(tc.outputs['Object'], nA.inputs['Vector'])
    nB = N('ShaderNodeTexNoise')
    nB.inputs['Scale'].default_value = 1.3
    nB.inputs['Detail'].default_value = 4.
    L(tc.outputs['Object'], nB.inputs['Vector'])
    nW = N('ShaderNodeTexNoise')
    nW.inputs['Scale'].default_value = 38.
    nW.inputs['Detail'].default_value = 3.
    L(tc.outputs['Object'], nW.inputs['Vector'])
    # bùn từ dưới lên
    low = N('ShaderNodeMapRange')
    low.inputs['From Min'].default_value = .0
    low.inputs['From Max'].default_value = height
    low.inputs['To Min'].default_value = 1.
    low.inputs['To Max'].default_value = 0.
    low.clamp = True
    L(sp.outputs['Z'], low.inputs['Value'])
    dm = N('ShaderNodeMath')
    dm.operation = 'MULTIPLY'
    L(low.outputs['Result'], dm.inputs[0])
    bm_ = N('ShaderNodeMapRange')
    bm_.inputs['To Min'].default_value = .35
    bm_.inputs['To Max'].default_value = 1.35
    L(nB.outputs['Fac'], bm_.inputs['Value'])
    L(bm_.outputs['Result'], dm.inputs[1])
    dd = N('ShaderNodeMath')
    dd.operation = 'MULTIPLY'
    dd.inputs[1].default_value = dirt
    dd.use_clamp = True
    L(dm.outputs[0], dd.inputs[0])
    # bụi trên mặt hướng lên
    up = N('ShaderNodeSeparateXYZ')
    L(geo.outputs['Normal'], up.inputs['Vector'])
    upm = N('ShaderNodeMapRange')
    upm.inputs['From Min'].default_value = .55
    upm.inputs['From Max'].default_value = 1.
    upm.inputs['To Min'].default_value = 0.
    upm.inputs['To Max'].default_value = .38 * max(.2, dirt)
    upm.clamp = True
    L(up.outputs['Z'], upm.inputs['Value'])
    dsum = N('ShaderNodeMath')
    dsum.operation = 'ADD'
    dsum.use_clamp = True
    L(dd.outputs[0], dsum.inputs[0])
    L(upm.outputs['Result'], dsum.inputs[1])
    # màu
    base = N('ShaderNodeRGB')
    base.outputs[0].default_value = _hdc(hexcol)
    mott = N('ShaderNodeMapRange')
    mott.inputs['To Min'].default_value = .84
    mott.inputs['To Max'].default_value = 1.14
    L(nA.outputs['Fac'], mott.inputs['Value'])
    mc = N('ShaderNodeMixRGB')
    mc.blend_type = 'MULTIPLY'
    mc.inputs['Fac'].default_value = 1.
    L(base.outputs[0], mc.inputs['Color1'])
    cv = N('ShaderNodeCombineXYZ')
    for i in range(3):
        L(mott.outputs['Result'], cv.inputs[i])
    L(cv.outputs['Vector'], mc.inputs['Color2'])
    dc = N('ShaderNodeRGB')
    dc.outputs[0].default_value = _hdc('%02x%02x%02x' % tuple(int(v * 255) for v in dust))
    md = N('ShaderNodeMixRGB')
    L(dsum.outputs[0], md.inputs['Fac'])
    if plates:                      # tôn vỏ ghép từng tấm: đường nối, sắc độ từng tấm khác nhau, vệt bẩn chạy dọc
        yz = N('ShaderNodeCombineXYZ')
        L(sp.outputs['Y'], yz.inputs['X'])
        L(sp.outputs['Z'], yz.inputs['Y'])
        br = N('ShaderNodeTexBrick')
        br.inputs['Scale'].default_value = 1.
        br.inputs['Mortar Size'].default_value = .035
        br.inputs['Mortar Smooth'].default_value = .15
        br.inputs['Bias'].default_value = 0.
        br.inputs['Brick Width'].default_value = plates[0]
        br.inputs['Row Height'].default_value = plates[1]
        br.inputs['Color1'].default_value = (1., 1., 1., 1.)
        br.inputs['Color2'].default_value = (.76, .79, .84, 1.)
        br.inputs['Mortar'].default_value = (.20, .20, .22, 1.)
        L(yz.outputs['Vector'], br.inputs['Vector'])
        mp = N('ShaderNodeMapping')
        mp.inputs['Scale'].default_value = (1.4, 1.4, .09)
        L(tc.outputs['Object'], mp.inputs['Vector'])
        ns = N('ShaderNodeTexNoise')
        ns.inputs['Scale'].default_value = 3.2
        ns.inputs['Detail'].default_value = 4.
        L(mp.outputs['Vector'], ns.inputs['Vector'])
        sr = N('ShaderNodeMapRange')
        sr.inputs['From Min'].default_value = .40
        sr.inputs['From Max'].default_value = .72
        sr.inputs['To Min'].default_value = 1.
        sr.inputs['To Max'].default_value = .62
        sr.clamp = True
        L(ns.outputs['Fac'], sr.inputs['Value'])
        pm = N('ShaderNodeMixRGB')
        pm.blend_type = 'MULTIPLY'
        pm.inputs['Fac'].default_value = 1.
        L(mc.outputs['Color'], pm.inputs['Color1'])
        L(br.outputs['Color'], pm.inputs['Color2'])
        sm = N('ShaderNodeMixRGB')
        sm.blend_type = 'MULTIPLY'
        sm.inputs['Fac'].default_value = 1.
        L(pm.outputs['Color'], sm.inputs['Color1'])
        sc3 = N('ShaderNodeCombineXYZ')
        for i in range(3):
            L(sr.outputs['Result'], sc3.inputs[i])
        L(sc3.outputs['Vector'], sm.inputs['Color2'])
        L(sm.outputs['Color'], md.inputs['Color1'])
    else:
        L(mc.outputs['Color'], md.inputs['Color1'])
    L(dc.outputs[0], md.inputs['Color2'])
    # trầy
    wr = N('ShaderNodeMapRange')
    wr.inputs['From Min'].default_value = .60
    wr.inputs['From Max'].default_value = .72
    wr.clamp = True
    wm = N('ShaderNodeMath')
    wm.operation = 'MULTIPLY'
    L(nW.outputs['Fac'], wr.inputs['Value'])
    L(wr.outputs['Result'], wm.inputs[0])
    wm.inputs[1].default_value = wear
    mw = N('ShaderNodeMixRGB')
    mw.inputs['Color2'].default_value = (.20, .17, .15, 1.)
    L(wm.outputs[0], mw.inputs['Fac'])
    L(md.outputs['Color'], mw.inputs['Color1'])
    L(mw.outputs['Color'], b.inputs['Base Color'])
    # độ nhám + gồ ghề
    rr = N('ShaderNodeMath')
    rr.operation = 'MULTIPLY_ADD'
    rr.inputs[1].default_value = .25
    rr.inputs[2].default_value = rough
    L(dsum.outputs[0], rr.inputs[0])
    L(rr.outputs[0], b.inputs['Roughness'])
    b.inputs['Metallic'].default_value = metal
    bp = N('ShaderNodeBump')
    bp.inputs['Strength'].default_value = .18
    bp.inputs['Distance'].default_value = .01
    L(nA.outputs['Fac'], bp.inputs['Height'])
    L(bp.outputs['Normal'], b.inputs['Normal'])
    for k in ('Specular IOR Level', 'Specular'):
        if k in b.inputs:
            b.inputs[k].default_value = .3
    _HDM[key] = m
    return m


def hd_glass():
    key = ('glass',)
    if key not in _HDM:
        m = bpy.data.materials.new('hd_glass')
        m.use_nodes = True
        b = m.node_tree.nodes['Principled BSDF']
        b.inputs['Base Color'].default_value = (.03, .05, .06, 1.)
        b.inputs['Roughness'].default_value = .05
        for k in ('Specular IOR Level', 'Specular'):
            if k in b.inputs:
                b.inputs[k].default_value = 1.
        _HDM[key] = m
    return _HDM[key]


def hd_dark(hexcol='1B1B1A', rough=.55, metal=.6):
    return wmat('hd_dark' + hexcol, hexcol, rough, metal)


# ------------------------------------------------------------------------------------------------ dựng hình
def _sring(a, b, zc, n=16, p=2.4, xc=0.):
    """Mặt cắt siêu elip (x,z) — tròn hơn hình chữ nhật khi p nhỏ."""
    pts = []
    for k in range(n):
        t = 6.2831853 * k / n
        c, s = math.cos(t), math.sin(t)
        pts.append((xc + a * math.copysign(abs(c) ** (2. / p), c), zc + b * math.copysign(abs(s) ** (2. / p), s)))
    return pts


def _cylx(mb, c, r, w, m, seg=18, r1=None):
    mb.cyl((c[0] - w / 2, c[1], c[2]), (c[0] + w / 2, c[1], c[2]), r, r1, m=m, seg=seg)


def _bolts(mb, c, r, n, m, x_dir=1., rr=.014, out=.012):
    for k in range(n):
        a = 6.2831853 * k / n
        yy, zz = c[1] + math.cos(a) * r, c[2] + math.sin(a) * r
        mb.cyl((c[0], yy, zz), (c[0] + x_dir * out, yy, zz), rr, m=m, seg=6)


def _track_loop(cr, cf, pitch):
    """Đường xích khép kín quanh bánh sau cr=(y,z,r) và bánh trước cf=(y,z,r). Trả về [(y,z,góc tiếp tuyến)] cách đều theo cung."""
    (ya, za, ra), (yb, zb, rb) = cr, cf
    dy, dz = yb - ya, zb - za
    d = math.hypot(dy, dz)
    phi = math.atan2(dz, dy)
    al = math.acos(max(-1., min(1., (ra - rb) / d)))
    th_t, th_b = phi + al, phi - al
    segs = []        # polyline
    pts = []
    pts.append((ya + ra * math.cos(th_b), za + ra * math.sin(th_b)))
    pts.append((yb + rb * math.cos(th_b), zb + rb * math.sin(th_b)))
    n1 = 14
    for k in range(1, n1):                   # vòng cung trước, từ đáy lên đỉnh
        a = th_b + (th_t - th_b) * k / n1 if th_t > th_b else th_b + (th_t + 6.2831853 - th_b) * k / n1
        pts.append((yb + rb * math.cos(a), zb + rb * math.sin(a)))
    pts.append((yb + rb * math.cos(th_t), zb + rb * math.sin(th_t)))
    pts.append((ya + ra * math.cos(th_t), za + ra * math.sin(th_t)))
    t2 = th_t if th_t > th_b else th_t + 6.2831853
    tb = th_b + 6.2831853
    for k in range(1, n1):                   # cung sau, từ đỉnh vòng qua phía sau xuống đáy
        a = t2 + (tb - t2) * k / n1
        pts.append((ya + ra * math.cos(a), za + ra * math.sin(a)))
    cum = [0.]
    for i in range(1, len(pts) + 1):
        p, q = pts[i - 1], pts[i % len(pts)]
        cum.append(cum[-1] + math.hypot(q[0] - p[0], q[1] - p[1]))
    total = cum[-1]
    n = max(12, int(round(total / pitch)))
    out = []
    j = 0
    for i in range(n):
        s = total * i / n
        while cum[j + 1] < s:
            j += 1
        p, q = pts[j], pts[(j + 1) % len(pts)]
        u = (s - cum[j]) / max(1e-6, cum[j + 1] - cum[j])
        y, z = p[0] + (q[0] - p[0]) * u, p[1] + (q[1] - p[1]) * u
        out.append((y, z, math.atan2(q[1] - p[1], q[0] - p[0])))
    return out, total / n


def _tracks(mb, x0, wid, cr, cf, mtrk, mcl, pitch=.145, sag=.035):
    loop, pit = _track_loop(cr, cf, pitch)
    n = len(loop)
    for i, (y, z, ang) in enumerate(loop):
        zz = z
        if z > (cr[1] + cf[1]) / 2 + .3:                      # đoạn trên võng xuống một chút
            u = (y - cr[0]) / max(.1, cf[0] - cr[0])
            zz = z - sag * math.sin(math.pi * max(0., min(1., u)))
        mb.box((x0, y, zz), (wid, pit * .90, .030), mtrk, rot=(ang, 0, 0))
        if i % 2 == 0:
            ox, oy = 0., 0.
            nz, ny = -math.sin(ang), math.cos(ang)         # pháp tuyến hướng ra ngoài (xấp xỉ)
            mb.box((x0, y + ny * .0, zz), (wid * .86, .022, .02), mcl, rot=(ang, 0, 0))


def _road_wheel(mb, xc, y, z, r, rub, steel, bolt, side):
    """Bánh đường kính r: hai vành cao su, lõi thép, moay-ơ có bu-lông."""
    for dx in (-.055, .055):
        _cylx(mb, (xc + dx * side, y, z), r, .085, rub, seg=22)
    _cylx(mb, (xc, y, z), r * .70, .2, steel, seg=18)
    _cylx(mb, (xc + side * .105, y, z), r * .34, .05, steel, seg=12)
    _bolts(mb, (xc + side * .13, y, z), r * .5, 8, bolt, x_dir=side)


def _tank_hd(rng, nation='us', style=None, wreck=False):
    st = style or rng.choice(TANK_BY_NATION.get(nation, ['sherman']))
    d = TANKS[st]
    L, W, hh = d['L'], d['W'], d['hh']
    base = NATION_PAINT.get(nation, d['col'])
    if rng.random() < .28 and nation in ('de', 'it'):
        base = rng.choice(('B09A64', '8A8A6E'))
    paint = hd_paint(base, .62, dirt=.6, wear=.45)
    trk = hd_paint('3B352D', .55, dirt=.9, wear=.0, metal=.5, height=.9)
    cleat = hd_paint('4A3F32', .5, dirt=.8, wear=.0, metal=.6, height=.9)
    rub = hd_paint('242322', .8, dirt=.85, wear=0., height=.6)
    steel = hd_paint('5B574E', .5, dirt=.75, wear=.0, metal=.5, height=.8)
    dark = hd_dark()
    bolt = hd_dark('4A4640', .5, .7)
    tarp = hd_paint('6A6544', .95, dirt=.5, wear=0.)
    wood = hd_paint('6B5337', .8, dirt=.5, wear=0.)
    can = hd_paint('5F6340', .6, dirt=.5, wear=.5, metal=.2)
    glass = hd_glass()
    if wreck:
        paint = hd_paint('2A2622', .95, dirt=.2, wear=.2)
        steel = rub = trk = hd_paint('241F1B', .9, dirt=.2, wear=0.)
    mb = MB()
    tz = .30
    zf = tz + hh                                   # nóc khoang chiến đấu
    ze = tz + hh * .80                             # nóc khoang động cơ
    hw = W / 2 - .38                               # nửa bề rộng thân trên (sát xích)
    sl = d['slope']
    # ---- thân xe: lofting dọc trục y
    zn = tz + hh * (1. - sl * .8)
    yg = L / 2 - 1.05 - sl * .5
    def sec(y, top, wt=hw, wb=hw - .22, zb=tz + .22):
        return (y, [(-wb, zb), (wb, zb), (wt + .02, zb + .30), (wt, top - .12), (wt - .12, top), (-wt + .12, top), (-wt, top - .12), (-wt - .02, zb + .30)])
    hull = [sec(-L / 2, ze), sec(-L / 2 + .5, ze + .02), sec(-L / 2 + 1.75, ze + .04), sec(-L / 2 + 1.88, zf), sec(yg, zf), sec(L / 2 - .25, zn, hw * .97, hw * .85, tz + .30), sec(L / 2 - .02, tz + hh * .42, hw * .86, hw * .66, tz + .36)]
    mb.loft(hull, m=paint)
    # ---- xích, bánh, con lăn
    yr, yf = -L / 2 + .45, L / 2 - .38
    rr_, rf_ = .30, .27
    for sgn in (-1, 1):
        xo = sgn * (W / 2 - .19)
        _tracks(mb, xo, .38, (yr, .15 + rr_ + .06, rr_), (yf, .15 + rf_ + .06, rf_), trk, cleat)
        xw = sgn * (W / 2 - .34)
        nW = d['wheels']
        y0, y1 = -L / 2 + .95, L / 2 - 1.05
        for k in range(nW):
            _road_wheel(mb, xw, y0 + k * (y1 - y0) / max(1, nW - 1), .15 + .31, .31, rub, steel, bolt, sgn)
        # bánh dẫn hướng (sau) + bánh răng chủ động (trước)
        _cylx(mb, (xw, yr, .15 + rr_ + .06), rr_, .16, steel, seg=20)
        _cylx(mb, (xw + sgn * .09, yr, .15 + rr_ + .06), rr_ * .45, .06, steel, seg=10)
        _cylx(mb, (xw, yf, .15 + rf_ + .06), rf_ * .86, .16, steel, seg=16)
        for k in range(13):
            a = 6.2831853 * k / 13
            mb.box((xw, yf + math.cos(a) * rf_, .15 + rf_ + .06 + math.sin(a) * rf_), (.15, .055, .06), steel, rot=(a, 0, 0))
        _bolts(mb, (xw + sgn * .09, yf, .15 + rf_ + .06), rf_ * .5, 10, bolt, x_dir=sgn)
        for k in range(3):                                     # con lăn đỡ xích
            _cylx(mb, (xw, -L * .18 + k * L * .2, .98), .085, .1, rub, seg=12)
        # chắn bùn có gân, hộp đồ, dây kéo
        mb.box((sgn * (W / 2 - .22), 0, 1.0), (.52, L - .55, .04), paint)
        mb.box((sgn * (W / 2 - .22), L / 2 - .12, .97), (.52, .38, .04), paint, rot=(-.38, 0, 0))
        mb.box((sgn * (W / 2 - .22), -L / 2 + .15, .97), (.52, .3, .04), paint, rot=(.3, 0, 0))
        mb.box((sgn * (W / 2 - .02), 0, .94), (.04, L - .6, .10), paint)
        if d['skirt']:
            for k in range(6):
                mb.box((sgn * (W / 2 + .03), -L * .32 + k * L * .122, .70), (.03, L * .118, .66), paint)
    # ---- khoang động cơ: lưới tản nhiệt, cửa, ống xả
    for k in range(7):
        mb.box((.0, -L / 2 + .55 + k * .12, ze + .05), (hw * 1.3, .05, .025), dark)
    mb.box((0, -L / 2 + 1.45, ze + .05), (hw * 1.15, .62, .03), paint)
    for sgn in (-1, 1):
        mb.box((sgn * hw * .46, -L / 2 + 1.1, ze + .06), (.55, .55, .035), paint)
        _bolts(mb, (sgn * hw * .46, -L / 2 + 1.1, ze + .08), .27, 8, bolt, rr=.016)
        mb.cyl((sgn * .55, -L / 2 - .16, tz + hh * .48), (sgn * .55, -L / 2 + .15, tz + hh * .48), .075, m=dark, seg=10)
    mb.box((0, -L / 2 - .015, ze - .22), (hw * 1.6, .03, .38), paint)
    # ---- mũi xe: cửa lái, súng máy thân, đèn, móc kéo, xích dự phòng
    for sgn in (-1, 1):
        zz = zf - sl * .12
        mb.cyl((sgn * .42, yg + .32, zz), (sgn * .42, yg + .32, zz + .1), .22, .22, m=paint, seg=14)
        mb.box((sgn * .42, yg + .32, zz + .13), (.30, .24, .04), dark, rot=(.0, 0, 0))
        mb.box((sgn * .42, yg + .52, zz + .06), (.34, .06, .05), glass)
        mb.cyl((sgn * (hw - .02), L / 2 - .14, zn + .05), (sgn * (hw - .02), L / 2 - .1, zn + .05), .07, m=glass, seg=10)
        mb.cyl((sgn * (hw - .02), L / 2 - .1, tz + .32), (sgn * (hw - .02), L / 2 + .06, tz + .32), .03, m=steel, seg=6)
    mb.sph((0, yg + .6, zf - .12 - sl * .25), .10, m=paint, seg=10)
    mb.cyl((0, yg + .6, zf - .12 - sl * .25), (0, yg + .95, zf - .12 - sl * .25), .018, m=dark, seg=6)
    for k in range(rng.randint(5, 9)):
        mb.box((-.6 + k * .14, yg + .78, zn + .06), (.11, .06, .018), steel, rot=(-.25, 0, 0))
    # ---- tháp pháo đúc (lofting dọc trục y)
    tr, th = d['tr'], d['th']
    ty = d['tx'] * .4
    tz0 = zf
    p_ = 3.6 if d['boxy'] else 2.3
    secs = []
    for i in range(13):
        t = -1. + 2. * i / 12
        s_ = (1. - abs(t) ** 2.8) ** .5
        s_ = max(.12, s_) if abs(t) < 1. else .12
        a = tr * .92 * s_
        b = th * .56 * (.78 + .22 * s_)
        secs.append((ty + t * tr * 1.04 + (tr * .08 if t < 0 else 0.), _sring(a * (1.02 if t < 0 else 1.), b, tz0 + b * .72, 16, p_)))
    mb.loft(secs, m=paint)
    gy0 = ty + tr * .96
    gz = tz0 + th * .50
    mb.box((0, gy0 - .08, gz), (.58, .26, .52), paint)                         # mặt nạ pháo
    gl = d['gun']
    mb.cyl((0, gy0, gz), (0, gy0 + gl, gz), d['gr'] * 1.12, d['gr'] * .88, m=dark, seg=14)
    if st in ('sherman', 'm48', 'chaffee', 'cromwell', 't34'):
        mb.cyl((0, gy0 + gl * .64, gz), (0, gy0 + gl * .64 + .34, gz), d['gr'] * 1.5, m=dark, seg=12)      # bộ hút khói
    mb.cyl((0, gy0 + gl - .26, gz), (0, gy0 + gl, gz), d['gr'] * 1.7, m=dark, seg=12)
    if st in ('tiger', 'panzer4'):
        mb.cyl((0, gy0 + gl - .46, gz), (0, gy0 + gl - .30, gz), d['gr'] * 1.55, m=dark, seg=12)
    mb.cyl((.17, gy0 - .05, gz - .04), (.17, gy0 + .42, gz - .04), .022, m=dark, seg=8)                # súng máy đồng trục
    # ---- nắp, tiềm vọng, ăng-ten, đồ đạc
    cx = ty + tr * .02
    mb.cyl((.38, cx - .22, tz0 + th * .72), (.38, cx - .22, tz0 + th * .72 + .2), .27, .25, m=paint, seg=16)         # tháp chỉ huy
    for k in range(6):
        a = 6.2831853 * k / 6
        mb.box((.38 + math.cos(a) * .25, cx - .22 + math.sin(a) * .25, tz0 + th * .72 + .13), (.07, .05, .05), glass, rot=(0, 0, a))
    mb.cyl((.38, cx - .22, tz0 + th * .72 + .2), (.38, cx - .22, tz0 + th * .72 + .24), .22, m=dark, seg=14)
    mb.cyl((-.40, cx + .12, tz0 + th * .70), (-.40, cx + .12, tz0 + th * .70 + .07), .27, m=paint, seg=14)        # nắp nạp đạn
    mb.box((-.40, cx + .12, tz0 + th * .70 + .09), (.40, .40, .03), paint, rot=(0, 0, .0))
    if st in ('sherman', 'chaffee', 'm48'):                                                                          # súng máy phòng không .50
        mb.cyl((.38, cx - .45, tz0 + th * .72 + .22), (.38, cx + .15, tz0 + th * .72 + .42), .016, m=dark, seg=6)
        mb.box((.38, cx - .5, tz0 + th * .72 + .22), (.08, .12, .1), dark)
    mb.cyl((-W * .30, -L / 2 + .55, ze + .05), (-W * .30, -L / 2 + .55, ze + 2.0), .011, m=dark, seg=5)                 # ăng-ten
    mb.cyl((-W * .30, -L / 2 + .55, ze + .05), (-W * .30, -L / 2 + .55, ze + .20), .045, m=paint, seg=8)
    mb.box((0, ty - tr * .94, tz0 + th * .46), (tr * 1.05, .34, th * .66), paint)                                 # hộp đồ phía sau tháp
    mb.cyl((-tr * .52, ty - tr * 1.08, tz0 + th * .22), (tr * .52, ty - tr * 1.08, tz0 + th * .22), .10, m=tarp, seg=10)     # cuộn bạt
    for sgn in (-1, 1):
        mb.box((sgn * (tr * .42), ty + tr * .40, tz0 + th * .96), (.05, .05, .08), dark)
    # đồ trang bị trên chắn bùn: thùng, can xăng, xẻng, cáp kéo
    for sgn in (-1, 1):
        y0 = rng.uniform(-L / 2 + 1.5, -.2)
        mb.box((sgn * (W / 2 - .24), y0, 1.14), (.34, rng.uniform(.5, .9), .24), rng.choice((paint, tarp, can)))
        for k in range(rng.randint(1, 3)):
            yy = L / 2 - 1.6 - k * .27
            mb.box((sgn * (W / 2 - .22), yy, 1.10), (.30, .2, .30), can)
            mb.box((sgn * (W / 2 - .22), yy, 1.10), (.20, .2, .03), dark, rot=(0, .0, .0))
        mb.cyl((sgn * (W / 2 - .12), -L * .1, 1.045), (sgn * (W / 2 - .12), L * .28, 1.045), .022, m=dark, seg=6)            # cáp kéo
        mb.box((sgn * (W / 2 - .30), L * .33, 1.06), (.08, .55, .018), wood)                                                  # xẻng
    if rng.random() < .6:
        for k in range(rng.randint(1, 2)):                                                                         # thùng phuy sau xe
            mb.cyl((rng.uniform(-.7, .7), -L / 2 + .3, ze + .02), (rng.uniform(-.7, .7), -L / 2 + .3, ze + .62), .25, m=can, seg=14)
    # dấu nhận diện từ trên không trên nóc động cơ
    if 'INSIGNIA' in globals() and nation in INSIGNIA and not wreck:
        _insignia(mb, nation, (0, -L / 2 + 1.0, ze + .075), .34)
    if wreck:
        mb.xform((0, 0, 0), (rng.uniform(-.04, .04), 0, 0))
    return mb


tank = _tank_hd
VEH['tank'] = tank



# ================================================================================================ xe tải, jeep, bán xích, pháo
def _tire(mb, c, r, w, rub, steel, bolt, side=1, treads=18, hubr=.56):
    """Lốp có gai + vành thép + bu-lông. Trục dọc x."""
    _cylx(mb, c, r, w, rub, seg=24)
    for k in range(treads):
        a = 6.2831853 * k / treads
        mb.box((c[0], c[1] + math.cos(a) * r, c[2] + math.sin(a) * r), (w * .94, r * .2, .035), rub, rot=(a - 1.5708, 0, 0))
    _cylx(mb, (c[0] + side * w * .08, c[1], c[2]), r * hubr, w * .86, steel, seg=18)
    _cylx(mb, (c[0] + side * (w * .5 + .005), c[1], c[2]), r * .22, .04, bolt, seg=10)
    _bolts(mb, (c[0] + side * w * .52, c[1], c[2]), r * .38, 8, bolt, x_dir=side, rr=r * .03)


def _arch_fender(mb, x, y, z, r, w, m, side=1):
    """Chắn bùn bánh xe: vòng cung ghép từ các tấm nhỏ."""
    for k in range(9):
        a = math.radians(15 + k * 18)
        mb.box((x, y + math.cos(a) * (r + .045), z + math.sin(a) * (r + .045)), (w, .15, .035), m, rot=(a - 1.5708, 0, 0))


def _truck_hd(rng, nation='us', wreck=False):
    L, W = 6.6, 2.35
    col = NATION_PAINT.get(nation, '66694A') if nation != 'de' else '7A7650'
    paint = hd_paint(col, .66, dirt=.65, wear=.45)
    if wreck:
        paint = hd_paint('2A2622', .95, dirt=.2, wear=.2)
    dark = hd_dark()
    rub = hd_paint('242322', .8, dirt=.85, wear=0., height=.6)
    steel = hd_paint('5B574E', .5, dirt=.75, wear=0., metal=.5, height=.8)
    bolt = hd_dark('4A4640', .5, .7)
    glass = hd_glass()
    can = hd_paint('7B7752' if nation != 'su' else '5E6446', .95, dirt=.55, wear=0.)
    wood = hd_paint('6B5337', .8, dirt=.5, wear=0.)
    mb = MB()
    yc = L / 2 - 1.55
    # khung gầm, bàn đạp
    for sx in (-.5, .5):
        mb.box((sx, -.1, .70), (.14, L - .4, .2), dark)
    mb.cyl((0, L / 2 - .4, .58), (0, -L / 2 + .6, .58), .08, m=dark, seg=8)
    # cabin (lofting hình thang) + capô
    mb.loft([(yc + .62, [(-W * .45, .75), (W * .45, .75), (W * .45, 1.95), (-W * .45, 1.95)]),
             (yc - .62, [(-W * .45, .75), (W * .45, .75), (W * .44, 2.25), (-W * .44, 2.25)])], m=paint)
    mb.box((0, yc + .66, 1.55), (W * .76, .06, .62), glass)                                    # kính trước
    for sgn in (-1, 1):
        mb.box((sgn * (W * .452), yc, 1.62), (.05, .85, .52), glass)                           # kính cửa
        mb.box((sgn * (W * .456), yc, 1.2), (.04, .95, .60), paint)
        mb.cyl((sgn * (W * .5), yc + .55, 1.75), (sgn * (W * .5 + .05), yc + .55, 1.75), .02, m=dark, seg=6)
        mb.box((sgn * (W * .5 + .12), yc + .7, 1.75), (.06, .14, .24), dark)                  # gương
    mb.box((0, L / 2 + .02, .98), (W * .74, 1.18, .66), paint)                                 # capô
    mb.box((0, L / 2 + .02, 1.33), (W * .72, 1.1, .05), paint, rot=(-.04, 0, 0))
    for k in range(7):
        mb.box((-W * .3 + k * W * .1, L / 2 + .64, .98), (.04, .04, .50), dark)               # lưới tản nhiệt
    mb.box((0, L / 2 + .65, .98), (W * .72, .035, .56), steel)
    for sgn in (-1, 1):
        mb.cyl((sgn * W * .34, L / 2 + .66, 1.25), (sgn * W * .34, L / 2 + .72, 1.25), .09, m=glass, seg=12)   # đèn pha
        mb.box((sgn * W * .46, L / 2 + .5, .5), (.3, .3, .14), dark)
    mb.box((0, L / 2 + .72, .45), (W * .95, .16, .15), steel)                                  # cản trước
    # thùng xe + bạt trùm
    mb.box((0, -.9, .85), (W, 3.7, .12), wood)
    for sgn in (-1, 1):
        mb.box((sgn * W / 2, -.9, 1.18), (.06, 3.7, .55), paint)
        for k in range(7):
            mb.box((sgn * (W / 2 + .035), -2.55 + k * .55, 1.18), (.02, .06, .50), dark)
    mb.box((0, -2.75, 1.18), (W, .06, .55), paint)
    bow = [(-W / 2 + .05, 1.35), (-W / 2 + .12, 1.85), (-W * .28, 2.38), (0, 2.55), (W * .28, 2.38), (W / 2 - .12, 1.85), (W / 2 - .05, 1.35)]
    mb.prism(bow, -2.7, .95, can)
    for k in range(5):
        yy = -2.5 + k * .85
        mb.prism([(x * 1.02, z + .02) for x, z in bow], yy - .015, yy + .015, hd_dark('4A3E2C', .8, 0.))
    mb.box((0, .96, 2.0), (W * .9, .03, 1.2), can)
    # bánh xe, chắn bùn, dây, thùng
    for yy in (-L / 2 + .75, -L / 2 + 2.0, L / 2 - .15):
        for sgn in (-1, 1):
            xs = sgn * (W / 2 - .02)
            _tire(mb, (xs, yy, .52), .52, .32, rub, steel, bolt, sgn)
            if yy > 0:
                _arch_fender(mb, xs - sgn * .04, yy, .52, .52, .4, paint, sgn)
    mb.cyl((-W / 2 - .1, L / 2 - 1.5, 1.3), (-W / 2 - .1, L / 2 - 1.5, 2.0), .028, m=dark, seg=6)
    mb.cyl((.0, L / 2 - 1.5, 2.32), (.0, L / 2 - 1.5, 2.37), .12, m=paint, seg=10)
    mb.box((W / 2 + .1, -.4, .62), (.25, .55, .25), paint)
    mb.cyl((W / 2 + .15, -2.0, .65), (W / 2 + .15, -2.0, 1.05), .11, m=can, seg=8)
    _cylx(mb, (0, -3.15, 1.0), .46, .3, rub, seg=18)
    return mb


def _jeep_hd(rng, nation='us', wreck=False):
    col = NATION_PAINT.get(nation, '66694A')
    paint = hd_paint(col, .62, dirt=.7, wear=.5)
    if wreck:
        paint = hd_paint('2A2622', .95, dirt=.2, wear=.2)
    dark = hd_dark()
    rub = hd_paint('242322', .8, dirt=.85, wear=0., height=.6)
    steel = hd_paint('5B574E', .5, dirt=.75, wear=0., metal=.5, height=.8)
    bolt = hd_dark('4A4640', .5, .7)
    glass = hd_glass()
    seat = hd_paint('4A4430', .9, dirt=.4, wear=0.)
    mb = MB()
    mb.loft([(-1.45, [(-.72, .52), (.72, .52), (.72, 1.02), (-.72, 1.02)]), (-.35, [(-.72, .52), (.72, .52), (.74, 1.02), (-.74, 1.02)]),
             (.65, [(-.72, .52), (.72, .52), (.74, 1.0), (-.74, 1.0)]), (.7, [(-.68, .52), (.68, .52), (.66, 1.0), (-.66, 1.0)])], m=paint)           # thân
    mb.loft([(.7, [(-.66, .6), (.66, .6), (.62, 1.08), (-.62, 1.08)]), (1.75, [(-.58, .6), (.58, .6), (.55, 1.0), (-.55, 1.0)])], m=paint)           # nắp capô
    mb.box((0, 1.78, .86), (1.1, .05, .56), paint)
    for k in range(7):
        mb.box((-.3 + k * .1, 1.815, .86), (.045, .02, .38), dark)                  # lưới 7 khe
    mb.box((0, 1.82, .86), (1.14, .02, .58), steel)
    for sgn in (-1, 1):
        mb.cyl((sgn * .6, 1.82, .98), (sgn * .6, 1.88, .98), .075, m=glass, seg=10)
        mb.box((sgn * .72, 1.6, .98), (.28, .78, .05), paint, rot=(0, 0, 0))
        mb.box((sgn * .38, -.05, .78), (.52, .55, .14), seat)
        mb.box((sgn * .38, -.38, 1.08), (.5, .1, .42), seat)
        mb.cyl((sgn * .72 + sgn * .06, .75, 1.05), (sgn * .72 + sgn * .06, .75, 1.45), .014, m=dark, seg=5)
    mb.box((0, -.62, .8), (1.4, .8, .12), paint)
    mb.box((0, .8, 1.34), (1.38, .035, .46), glass)                                   # kính chắn gió
    mb.box((0, .8, 1.58), (1.42, .035, .035), dark)
    mb.cyl((.0, .5, 1.02), (.0, .55, 1.22), .012, m=dark, seg=5)
    mb.cyl((-.2, .48, 1.0), (-.2, .56, 1.2), .15, m=dark, seg=12)
    for yy in (1.2, -.7):
        for sgn in (-1, 1):
            _tire(mb, (sgn * .72, yy, .36), .36, .22, rub, steel, bolt, sgn, treads=14)
            if yy > 0:
                _arch_fender(mb, sgn * .72, yy, .36, .36, .26, paint, sgn)
    _cylx(mb, (0, -1.5, .72), .34, .22, rub, seg=20)
    mb.cyl((.52, -1.1, .86), (.52, -1.1, 1.14), .1, m=hd_paint('5C6B3E', .8, dirt=.4, wear=0.), seg=10)
    mb.cyl((-.5, -1.3, .75), (-.5, -1.45, 1.4), .018, m=dark, seg=5)
    return mb


def _halftrack_hd(rng, nation='us', wreck=False):
    col = NATION_PAINT.get(nation, '66694A')
    paint = hd_paint(col, .62, dirt=.65, wear=.5)
    if wreck:
        paint = hd_paint('2A2622', .95, dirt=.2, wear=.2)
    dark = hd_dark()
    trk = hd_paint('3B352D', .55, dirt=.9, wear=0., metal=.5, height=.9)
    rub = hd_paint('242322', .8, dirt=.85, wear=0., height=.6)
    steel = hd_paint('5B574E', .5, dirt=.75, wear=0., metal=.5, height=.8)
    bolt = hd_dark('4A4640', .5, .7)
    glass = hd_glass()
    mb = MB()
    mb.loft([(-2.9, [(-1.05, .55), (1.05, .55), (1.05, 1.75), (-1.05, 1.75)]), (.1, [(-1.05, .55), (1.05, .55), (1.05, 1.78), (-1.05, 1.78)]),
             (.2, [(-1.0, .62), (1.0, .62), (.95, 1.45), (-.95, 1.45)]), (2.1, [(-.88, .62), (.88, .62), (.85, 1.42), (-.85, 1.42)])], m=paint)
    mb.box((0, 2.12, 1.02), (1.74, .05, .66), paint)
    for k in range(6):
        mb.box((-.42 + k * .17, 2.15, 1.02), (.06, .02, .5), dark)
    mb.box((0, 2.2, .62), (1.9, .22, .22), steel)                                               # cản trước
    mb.box((0, .3, 1.98), (1.7, .04, .4), glass)
    for sgn in (-1, 1):
        mb.cyl((sgn * .62, 2.17, 1.2), (sgn * .62, 2.24, 1.2), .085, m=glass, seg=10)
        # bánh xích sau
        x0 = sgn * 1.02
        loop, pit = _track_loop((-2.5, .52, .3), (-.55, .52, .3), .15)
        for y, z, ang in loop:
            mb.box((x0, y, z - .02), (.22, pit * .9, .035), trk, rot=(ang, 0, 0))
        for yy in (-2.15, -1.6, -1.05):
            _cylx(mb, (x0 - sgn * .04, yy, .30), .2, .2, rub, seg=14)
        _cylx(mb, (x0, -2.5, .52), .3, .2, steel, seg=16)
        _cylx(mb, (x0, -.55, .52), .3, .2, steel, seg=16)
        _tire(mb, (sgn * 1.0, 1.55, .52), .52, .3, rub, steel, bolt, sgn)
        _arch_fender(mb, sgn * .98, 1.55, .52, .52, .36, paint, sgn)
        mb.box((sgn * .98, 0, 1.82), (.04, 3.0, .08), steel)
    mb.cyl((0, -.7, 1.8), (0, -.7, 2.1), .04, m=dark, seg=8)
    mb.cyl((-.55, -.7, 2.1), (.55, -.7, 2.1), .025, m=dark, seg=6)
    mb.cyl((0, -.7, 2.1), (0, -.1, 2.22), .03, m=dark, seg=6)
    return mb


def _howitzer_hd(rng, nation='us', wreck=False):
    col = NATION_PAINT.get(nation, '66694A')
    paint = hd_paint(col, .62, dirt=.65, wear=.5)
    if wreck:
        paint = hd_paint('2A2622', .95, dirt=.2, wear=.2)
    dark = hd_dark('1B1B1A', .5, .7)
    rub = hd_paint('242322', .8, dirt=.85, wear=0., height=.6)
    steel = hd_paint('5B574E', .5, dirt=.75, wear=0., metal=.5, height=.8)
    bolt = hd_dark('4A4640', .5, .7)
    mb = MB()
    for sgn in (-1, 1):
        _tire(mb, (sgn * 1.12, 0, .55), .55, .26, rub, steel, bolt, sgn, treads=20)
        mb.cyl((sgn * .45, .1, .72), (sgn * 1.05, 0, .55), .045, m=dark, seg=6)
        mb.cyl((sgn * .35, -.2, .68), (sgn * 1.0, -3.5, .12), .06, m=paint, seg=8)           # càng sau
        mb.box((sgn * 1.0, -3.55, .08), (.34, .5, .08), steel)                                # cọc
    mb.cyl((-1.1, 0, .55), (1.1, 0, .55), .06, m=dark, seg=8)
    mb.box((0, .35, 1.0), (1.2, 1.0, .5), paint)                                              # bệ pháo
    mb.loft([(.7, [(-.78, 1.0), (.78, 1.0), (.7, 1.95), (-.7, 1.95)]), (.76, [(-.78, 1.0), (.78, 1.0), (.7, 1.95), (-.7, 1.95)])], m=paint)    # khiên
    mb.cyl((0, -.5, 1.42), (0, 2.5, 1.55), .15, .12, m=dark, seg=12)                           # nòng
    mb.cyl((0, 1.1, 1.18), (0, 1.9, 1.24), .08, m=steel, seg=10)                              # xi-lanh giật
    mb.cyl((0, 2.6, 1.56), (0, 3.0, 1.58), .19, .17, m=dark, seg=12)                           # phanh đầu nòng
    mb.box((0, -.4, 1.38), (.4, .55, .4), dark)
    mb.cyl((.55, 0, 1.1), (.9, 0, 1.28), .04, m=dark, seg=6)
    return mb


for _k, _f in (('truck', _truck_hd), ('jeep', _jeep_hd), ('halftrack', _halftrack_hd), ('howitzer', _howitzer_hd)):
    globals()[_k] = _f
    VEH[_k] = _f


# ================================================================================================ máy bay, trực thăng
def hd_blur(a=.16, rgb=(.07, .07, .07)):
    key = ('blur', a, rgb)
    if key not in _HDM:
        m = bpy.data.materials.new('hd_blur')
        m.use_nodes = True
        b = m.node_tree.nodes['Principled BSDF']
        b.inputs['Base Color'].default_value = (*rgb, 1.)
        b.inputs['Alpha'].default_value = a
        b.inputs['Roughness'].default_value = 1.
        try:
            m.surface_render_method = 'BLENDED'
        except Exception:
            pass
        _HDM[key] = m
    return _HDM[key]


def _foil(ch, th, y0, z0, n=7):
    """Mặt cắt cánh (y,z): mép trước ở +y. Trên rồi dưới."""
    top = [(y0 + ch * (.5 - u), z0 + th * (math.sin(math.pi * (u ** .6)) * .5)) for u in [i / (n - 1) for i in range(n)]]
    bot = [(y0 + ch * (.5 - u), z0 - th * (math.sin(math.pi * (u ** .7)) * .22)) for u in [i / (n - 1) for i in range(n - 1, 0, -1)]]
    return top + bot[:-1]


def _prop(mb, c, R, nb, blade, hub, blur, ax='y'):
    """Cánh quạt: ống bao + lá (hình thoi) + đĩa mờ chuyển động."""
    for k in range(nb):
        a = 6.2831853 * k / nb + .3
        mb.box((c[0] + math.sin(a) * R * .5, c[1], c[2] + math.cos(a) * R * .5), (R * .095 + .02, .028, R), blade, rot=(0, a, 0))
        mb.box((c[0] + math.sin(a) * R * .93, c[1] - .003, c[2] + math.cos(a) * R * .93), (R * .06, .03, R * .16), hub, rot=(0, a, 0))
    mb.cyl((c[0], c[1] - .12, c[2]), (c[0], c[1] + .12, c[2]), R * .13, R * .13, m=hub, seg=12)
    mb.cyl((c[0], c[1] + .12, c[2]), (c[0], c[1] + .5 * R * .45, c[2]), R * .13, .02, m=hub, seg=12)
    mb.cyl((c[0], c[1] - .006, c[2]), (c[0], c[1] + .006, c[2]), R * .98, R * .98, m=blur, seg=36)


def _skin_for(nation):
    return {'us': 'A8AAAD', 'gb': '4C5A3E', 'su': '5A6B4A', 'de': '6E7A82', 'jp': '8C9A70', 'fr': '5E6B4C', 'vn': 'B8BAC0', 'sv': 'A8AAAD'}.get(nation, '7A8470')


def _fighter_hd(rng, nation='us', wreck=False, jet=False):
    skin = hd_paint(_skin_for(nation), .34, dirt=.12, wear=.25, metal=.55, dust=(.30, .28, .24), height=2.4)
    under = hd_paint('B8C2C8' if nation != 'jp' else 'C8D0C0', .38, dirt=.2, wear=.1, metal=.4, height=1.6)
    if wreck:
        skin = under = hd_paint('2A2622', .95, dirt=.2, wear=.2)
    dark = hd_dark()
    glass = hd_glass()
    rub = hd_paint('242322', .8, dirt=.6, wear=0., height=.5)
    steel = hd_paint('5B574E', .5, dirt=.5, wear=0., metal=.6, height=.8)
    bolt = hd_dark('4A4640', .5, .7)
    blade = hd_paint('1E1D1B', .5, dirt=.1, wear=.4, metal=.4)
    blur = hd_blur(.15)
    mb = MB()
    L = 9.0
    zc = 1.5
    st = [(L / 2 - .02, .10, 0.), (L / 2 - .30, .47, 0.), (L / 2 - .9, .58, 0.), (L / 2 - 2.2, .58, .04), (L / 2 - 3.4, .60, .08), (L / 2 - 5.0, .53, .05), (L / 2 - 6.6, .38, .0), (L / 2 - 7.9, .22, -.05), (-L / 2 + .15, .11, -.1)]
    mb.loft([(y, _sring(r * .90, r, zc + dz, 16, 2.2)) for y, r, dz in st], m=skin)
    mb.loft([(y, _sring(r * .88, r * .5, zc - r * .38 + dz, 16, 2.0)) for y, r, dz in st[2:7]], m=under)          # bụng sáng màu
    # buồng lái
    mb.loft([(1.55, _sring(.12, .10, zc + .52, 12, 2.4)), (1.0, _sring(.34, .40, zc + .56, 12, 2.3)), (-.3, _sring(.33, .42, zc + .58, 12, 2.3)), (-1.2, _sring(.20, .32, zc + .50, 12, 2.4)), (-1.7, _sring(.06, .12, zc + .46, 12, 2.4))], m=glass)
    for yy in (1.0, .2, -.6):
        mb.box((0, yy, zc + .92), (.05, .04, .06), dark)
        for sgn in (-1, 1):
            mb.box((sgn * .22, yy, zc + .83), (.025, .03, .5), skin, rot=(0, sgn * .45, 0))
    # cánh: 5 mặt cắt, thon dần, đầu cánh cong
    span = 5.6
    for sgn in (-1, 1):
        secs = []
        for u, chs, ths, sw in ((0., 2.6, .42, .0), (.16, 2.45, .34, -.05), (.5, 1.9, .24, -.2), (.88, 1.25, .14, -.42), (1., .85, .08, -.5)):
            x = sgn * (.4 + span * u)
            pts = _foil(chs, ths, sw, zc - .1 + .24 * u, 7)
            secs.append((x, pts))
        _loft_x(mb, secs if sgn > 0 else secs[::-1], skin)
        for k in range(3):                                                           # nòng súng cánh
            mb.cyl((sgn * (1.9 + k * .38), -.2, zc + .02), (sgn * (1.9 + k * .38), 1.15, zc + .04), .018, m=dark, seg=6)
        mb.box((sgn * 3.2, -.95, zc + .17), (2.5, .5, .012), dark)                    # cánh liệng
        mb.box((sgn * 1.4, -.78, zc + .2), (1.7, .5, .012), dark)                     # cánh tà
        _insignia(mb, nation, (sgn * 3.9, -.35, zc + .22), .42)
    # đuôi
    zt = zc + .1
    for sgn in (-1, 1):
        secs = []
        for u, chs, ths in ((0., 1.2, .07), (.55, .95, .05), (1., .5, .03)):
            secs.append((sgn * (.15 + 1.9 * u), _foil(chs, ths, -L / 2 + .55 - .12 * u, zt, 6)))
        _loft_x(mb, secs if sgn > 0 else secs[::-1], skin)
    mb.loft([(-L / 2 + .15, [(-.04, zt + .2), (.04, zt + .2), (.03, zt + 1.7), (-.03, zt + 1.7)]),
             (-L / 2 + 1.3, [(-.05, zt), (.05, zt), (.04, zt + 1.5), (-.04, zt + 1.5)]), (-L / 2 + 2.0, [(-.05, zt - .05), (.05, zt - .05), (.045, zt + 1.0), (-.045, zt + 1.0)])], m=skin)
    mb.box((0, -L / 2 + .2, zt + 1.0), (.03, .5, 1.2), dark)
    # động cơ
    if jet:
        mb.cyl((0, -L / 2 - .1, zc), (0, -L / 2 + .6, zc), .22, .30, m=steel, seg=14)
        mb.cyl((0, L / 2 - .5, zc), (0, L / 2 + .05, zc), .27, .2, m=dark, seg=14)
    else:
        mb.cyl((0, L / 2 - .5, zc), (0, L / 2 - .02, zc), .60, .50, m=dark, seg=24)
        _prop(mb, (0, L / 2 + .03, zc), 1.75, 3, blade, blade, blur)
        for sgn in (-1, 1):
            for k in range(5):
                mb.cyl((sgn * .58, 2.6 - k * .14, zc - .1 + k * .02), (sgn * .66, 2.56 - k * .14, zc - .08 + k * .02), .03, m=steel, seg=6)
    # càng đáp
    for sgn in (-1, 1):
        mb.cyl((sgn * .95, .1, zc - .3), (sgn * 1.0, .1, .5), .055, m=steel, seg=8)
        _tire(mb, (sgn * 1.0, .1, .46), .46, .2, rub, steel, bolt, sgn, treads=16)
        mb.box((sgn * .62, .1, zc - .55), (.04, .9, .5), under, rot=(0, sgn * .3, 0))
    mb.cyl((0, -L / 2 + 1.0, zc - .2), (0, -L / 2 + .9, .25), .04, m=steel, seg=6)
    _tire(mb, (0, -L / 2 + .9, .2), .2, .1, rub, steel, bolt, 1, treads=10)
    mb.cyl((.12, 1.0, zc + .62), (.12, 1.0, zc + 1.0), .01, m=dark, seg=5)             # ăng-ten
    return mb


def _bomber_hd(rng, nation='us', wreck=False):
    skin = hd_paint(_skin_for(nation), .38, dirt=.14, wear=.28, metal=.5, dust=(.30, .28, .24), height=3.2)
    if wreck:
        skin = hd_paint('2A2622', .95, dirt=.2, wear=.2)
    dark = hd_dark()
    glass = hd_glass()
    rub = hd_paint('242322', .8, dirt=.6, wear=0., height=.5)
    steel = hd_paint('5B574E', .5, dirt=.5, wear=0., metal=.6, height=.8)
    bolt = hd_dark('4A4640', .5, .7)
    blade = hd_paint('1E1D1B', .5, dirt=.1, wear=.4, metal=.4)
    blur = hd_blur(.15)
    mb = MB()
    L = 22.5
    zc = 2.6
    st = [(L / 2 - .1, .30, -.1), (L / 2 - 1.2, 1.0, -.1), (L / 2 - 3.2, 1.40, 0.), (L / 2 - 6., 1.50, .05), (L / 2 - 10., 1.45, .08), (L / 2 - 14., 1.1, .15), (L / 2 - 17.5, .65, .3), (-L / 2 + .6, .30, .45), (-L / 2, .18, .5)]
    mb.loft([(y, _sring(r * .94, r, zc + dz, 18, 2.3)) for y, r, dz in st], m=skin)
    mb.loft([(L / 2 - .15, _sring(.14, .12, zc + .05, 14, 2.4)), (L / 2 - 1.2, _sring(.72, .72, zc + .1, 14, 2.4)), (L / 2 - 3.2, _sring(1.0, .96, zc + .24, 14, 2.4)), (L / 2 - 4.2, _sring(1.2, 1.05, zc + .35, 14, 2.4))], m=glass)      # mũi kính
    for yy in (L / 2 - 1.5, L / 2 - 2.5, L / 2 - 3.5):
        mb.box((0, yy, zc + .98), (.07, .06, .12), skin)
    # cánh
    span = 14.5
    for sgn in (-1, 1):
        secs = []
        for u, chs, ths, sw in ((0., 4.4, .8, .0), (.12, 4.2, .72, .0), (.5, 3.2, .46, -.2), (.9, 1.9, .26, -.5), (1., 1.2, .16, -.6)):
            secs.append((sgn * (1.1 + span * u), _foil(chs, ths, sw, zc - .15, 8)))
        _loft_x(mb, secs if sgn > 0 else secs[::-1], skin)
        _insignia(mb, nation, (sgn * 9.4, -.5, zc + .17), .85)
        mb.box((sgn * 9.0, -1.9, zc + .12), (4.6, .9, .02), dark)
        mb.box((sgn * 3.6, -1.9, zc + .22), (3.2, .9, .02), dark)
        for ex in (4.3, 8.3):
            xx = sgn * ex
            mb.loft([(yy_, [(x_ + xx, z_) for x_, z_ in _sring(ra, rb, zc - .3 + dz_, 14, 2.3)]) for yy_, ra, rb, dz_ in ((3.45, .30, .30, 0.), (3.1, .52, .54, 0.), (1.5, .56, .58, 0.), (-.6, .48, .50, .1), (-3.0, .34, .30, .2), (-3.9, .10, .10, .2))], m=skin)
            mb.cyl((xx, 3.1, zc - .3), (xx, 3.5, zc - .3), .46, .4, m=dark, seg=20)
            _prop(mb, (xx, 3.55, zc - .3), 1.8, 3, blade, blade, blur)
    # đuôi
    for sgn in (-1, 1):
        secs = []
        for u, chs, ths in ((0., 2.2, .2), (.5, 1.6, .14), (1., .9, .08)):
            secs.append((sgn * (.3 + 3.8 * u), _foil(chs, ths, -L / 2 + 1.35 - .1 * u, zc + .72, 6)))
        _loft_x(mb, secs if sgn > 0 else secs[::-1], skin)
    mb.loft([(-L / 2 + .2, [(-.09, zc + .7), (.09, zc + .7), (.07, zc + 4.7), (-.07, zc + 4.7)]), (-L / 2 + 1.6, [(-.12, zc + .5), (.12, zc + .5), (.09, zc + 4.5), (-.09, zc + 4.5)]), (-L / 2 + 3.4, [(-.12, zc + .3), (.12, zc + .3), (.1, zc + 1.4), (-.1, zc + 1.4)])], m=skin)
    # tháp súng, cửa sổ, cửa bom, đuôi
    mb.sph((0, 2.2, zc + 1.45), .62, m=glass, seg=14, sc=(1., 1., 1.))
    mb.cyl((0, 2.2, zc + 1.3), (0, 2.2, zc + 1.5), .62, m=skin, seg=14)
    mb.sph((0, 0, zc - 1.45), .55, m=steel, seg=12)
    mb.sph((0, -L / 2 + .15, zc + .5), .34, m=glass, seg=10)
    for sgn in (-1, 1):
        mb.box((sgn * 1.42, -4.8, zc + .35), (.04, .8, .55), dark)
        mb.box((sgn * 1.42, -6.0, zc + .35), (.04, .8, .55), dark)
        mb.cyl((sgn * 1.4, -4.9, zc + .3), (sgn * 1.8, -5.3, zc + .3), .03, m=dark, seg=6)
    mb.box((0, -.2, zc - 1.42), (1.4, 3.6, .02), dark)
    for sgn in (-1, 1):
        mb.cyl((sgn * 3.2, .2, zc - .5), (sgn * 3.2, .2, 1.4), .13, m=steel, seg=8)
        _tire(mb, (sgn * 3.2, .2, 1.1), 1.1, .52, rub, steel, bolt, sgn, treads=24)
    mb.cyl((0, -L / 2 + 2.2, zc - .1), (0, -L / 2 + 2.0, .45), .08, m=steel, seg=8)
    _tire(mb, (0, -L / 2 + 2.0, .42), .42, .2, rub, steel, bolt, 1, treads=12)
    return mb


def _heli_hd(rng, nation='sv', wreck=False):
    col = {'us': '5D6240', 'sv': '5D6240', 'vn': '4A5436', 'au': '5D6240'}.get(nation, '5D6240')
    paint = hd_paint(col, .5, dirt=.3, wear=.4, metal=.3, height=2.4)
    if wreck:
        paint = hd_paint('2A2622', .95, dirt=.2, wear=.2)
    dark = hd_dark()
    glass = hd_glass()
    steel = hd_paint('5B574E', .5, dirt=.5, wear=0., metal=.6, height=.8)
    blade = hd_paint('1E1D1B', .5, dirt=.1, wear=.4, metal=.4)
    blur = hd_blur(.12)
    mb = MB()
    zc = 1.85
    # thân cabin + mũi kính
    mb.loft([(2.55, _sring(.24, .30, zc - .15, 14, 2.3)), (1.9, _sring(.66, .72, zc - .05, 14, 2.3)), (.8, _sring(.98, 1.0, zc, 14, 2.2)), (-.6, _sring(1.02, 1.0, zc + .02, 14, 2.2)), (-1.8, _sring(.78, .82, zc + .12, 14, 2.3)), (-2.4, _sring(.3, .34, zc + .3, 14, 2.3))], m=paint)
    mb.loft([(2.56, _sring(.2, .26, zc - .05, 12, 2.4)), (1.9, _sring(.6, .46, zc + .22, 12, 2.4)), (1.0, _sring(.9, .44, zc + .50, 12, 2.4))], m=glass)
    for sgn in (-1, 1):
        mb.box((sgn * 1.0, -.2, zc + .05), (.05, 1.6, .8), dark)                      # cửa trượt (khe)
        mb.box((sgn * 1.02, -.2, zc + .35), (.03, 1.5, .4), glass)
        mb.box((sgn * 1.0, 1.55, zc + .15), (.04, .9, .62), glass)
    mb.loft([(-.3, _sring(.65, .22, zc + .98, 12, 2.4)), (-1.2, _sring(.55, .30, zc + 1.05, 12, 2.4)), (-1.9, _sring(.3, .2, zc + 1.0, 12, 2.4))], m=paint)               # bướu động cơ
    mb.cyl((0, -1.9, zc + .95), (0, -2.5, zc + .98), .14, m=dark, seg=10)
    # đuôi, cánh quạt đuôi, vây
    mb.loft([(-2.3, _sring(.36, .38, zc + .3, 10, 2.3)), (-4.5, _sring(.22, .24, zc + .45, 10, 2.3)), (-7.2, _sring(.10, .13, zc + .65, 10, 2.3))], m=paint)
    mb.loft([(-6.0, [(-.04, zc + .6), (.04, zc + .6), (.03, zc + 1.9), (-.03, zc + 1.9)]), (-7.5, [(-.04, zc + .6), (.04, zc + .6), (.03, zc + 1.35), (-.03, zc + 1.35)])], m=paint)
    mb.box((.0, -6.4, zc + .55), (1.6, .5, .035), paint)
    mb.cyl((.1, -7.05, zc + 1.45), (.1, -7.05, zc + 1.45), .03, m=dark, seg=4)
    for a in (0., 1.5708):
        mb.box((.12, -7.0, zc + 1.45 + math.cos(a) * .6), (.03, .06 * abs(math.cos(a)) + .03, 1.2 * abs(math.cos(a)) + .03), blade, rot=(0, 0, 0))
    mb.cyl((.11, -7.0, zc + 1.45), (.14, -7.0, zc + 1.45), .62, m=blur, seg=24)
    # rô-to chính
    mb.cyl((0, -.3, zc + 1.0), (0, -.3, 3.15), .17, .13, m=steel, seg=10)
    mb.cyl((0, -.3, 3.15), (0, -.3, 3.3), .32, m=steel, seg=12)
    mb.box((0, -.3, 3.3), (8.6, .30, .035), blade)
    mb.cyl((0, -.3, 3.285), (0, -.3, 3.295), 4.3, m=blur, seg=40)
    for sgn in (-1, 1):                                                          # thanh cân bằng
        mb.box((sgn * .55, -.3, 3.4), (.55, .05, .03), steel)
    # càng đáp
    for sgn in (-1, 1):
        mb.cyl((sgn * 1.05, -1.7, .28), (sgn * 1.05, 2.0, .28), .04, m=steel, seg=8)
        for yy in (-.9, 1.0):
            mb.cyl((sgn * 1.05, yy, .28), (sgn * .72, yy, zc - .45), .035, m=steel, seg=6)
        mb.cyl((sgn * 1.05, 2.0, .28), (sgn * 1.05, 2.25, .45), .04, m=steel, seg=6)
    # súng cửa, rocket
    if rng.random() < .65:
        for sgn in (-1, 1):
            mb.cyl((sgn * .98, .4, zc - .05), (sgn * 1.45, .8, zc - .15), .022, m=dark, seg=6)
    if rng.random() < .5:
        for sgn in (-1, 1):
            mb.cyl((sgn * 1.25, .2, zc - .35), (sgn * 1.25, 1.3, zc - .35), .17, m=paint, seg=10)
    return mb


for _k, _f in (('fighter', _fighter_hd), ('bomber', _bomber_hd), ('helicopter', _heli_hd)):
    globals()[_k] = _f
    VEH[_k] = _f


# ================================================================================================ tàu chiến, xuồng
def _vloft(mb, rings, m):
    """Lofting theo trục z (ống đứng như ống khói): rings = [(z, [(x,y),...])]."""
    mi = mb.mi(m)
    rows = [[mb.bm.verts.new((x, y, z)) for x, y in pts] for z, pts in rings]
    n = len(rows[0])
    for a, b in zip(rows[:-1], rows[1:]):
        for i in range(n):
            j = (i + 1) % n
            try:
                f = mb.bm.faces.new((a[i], a[j], b[j], b[i]))
                f.material_index = mi
            except ValueError:
                pass
    for ring in (rows[0][::-1], rows[-1]):
        try:
            f = mb.bm.faces.new(ring)
            f.material_index = mi
        except ValueError:
            pass


def _oval(a, b, cx=0., cy=0., n=18):
    return [(cx + math.cos(6.2831853 * k / n) * a, cy + math.sin(6.2831853 * k / n) * b) for k in range(n)]


def _rail(mb, pts, m, r=.022):
    for p, q in zip(pts[:-1], pts[1:]):
        mb.cyl(p, q, r, m=m, seg=4)


def _gun_mount(mb, y, z0, hull, dark, steel, bar=6.3, big=True):
    mb.cyl((0, y, z0), (0, y, z0 + .9), 2.0 if big else 1.2, 1.9 if big else 1.15, m=hull, seg=20)
    sh = [(y - 1.5, _sring(1.25, .62, z0 + 1.3, 14, 2.6)), (y - .2, _sring(1.38, .78, z0 + 1.35, 14, 2.6)), (y + 1.4, _sring(1.05, .66, z0 + 1.3, 14, 2.6)), (y + 1.75, _sring(.62, .40, z0 + 1.2, 14, 2.6))]
    mb.loft(sh, m=hull)
    mb.cyl((0, y + 1.5, z0 + 1.2), (0, y + bar, z0 + 1.5), .17, .13, m=dark, seg=10)
    mb.cyl((0, y + 1.5, z0 + 1.2), (0, y + 2.7, z0 + 1.3), .30, .28, m=steel, seg=10)
    mb.box((0, y - .6, z0 + 2.05), (.5, .9, .26), dark)


def _destroyer_hd(rng, nation='us'):
    hcol = {'us': '6A747E', 'gb': '5F6B76', 'de': '646C74', 'jp': '5E6670'}.get(nation, '656D76')
    hull = hd_paint(hcol, .55, dirt=.3, wear=.45, metal=.25, dust=(.32, .24, .17), height=9.0, plates=(9., 1.7))
    red = hd_paint('6E2B24', .8, dirt=.5, wear=.3, height=3.0)
    deck = hd_paint('4F5558', .72, dirt=.55, wear=.4, height=9.0)
    dark = hd_dark()
    steel = hd_paint('5B5F63', .5, dirt=.4, wear=.3, metal=.5, height=9.)
    glass = hd_glass()
    wood = hd_paint('7A6A4E', .8, dirt=.4, wear=0.)
    stack = hd_paint('2A2B2D', .7, dirt=.5, wear=.2)
    mb = MB()
    L = 112.
    tab = [(56., .15, .25, 8.4), (52., 1.2, 2.0, 8.2), (44., 2.8, 3.8, 8.0), (30., 4.6, 5.2, 7.2), (15., 5.2, 5.5, 6.7), (0., 5.5, 5.5, 6.6), (-20., 5.4, 5.4, 6.5), (-40., 5.0, 5.2, 6.3), (-52., 3.8, 4.3, 6.2), (-56., 2.6, 3.2, 6.2)]
    tab = tab[::-1]
    mb.loft([(y, [(-w * .45, -2.0), (w * .45, -2.0), (w, .9), (-w, .9)]) for y, w, d_, zt in tab], m=red)
    mb.loft([(y, [(-w, .9), (w, .9), (d_, zt - .05), (d_ - .12, zt), (-d_ + .12, zt), (-d_, zt - .05)]) for y, w, d_, zt in tab], m=hull)
    mb.loft([(y, [(-d_ + .22, zt + .02), (d_ - .22, zt + .02), (d_ - .22, zt + .07), (-d_ + .22, zt + .07)]) for y, w, d_, zt in tab if abs(y) < 54], m=deck)
    zd = 6.7
    # hầm hàng, neo, tời, cọc buộc dây
    for y, wd in ((40., 1.4), (25., 1.1), (-30., 1.3), (-42., 1.5)):
        mb.box((0, y, zd + .12), (wd * 2, wd * 1.6, .22), hull)
    for sgn in (-1, 1):
        for y in (48., 36., -34., -46.):
            mb.cyl((sgn * 4.8, y, zd + .08), (sgn * 4.8, y, zd + .5), .16, .12, m=steel, seg=8)
        mb.cyl((sgn * 1.6, 47., 7.7), (sgn * 1.6, 46.4, 7.3), .5, .5, m=dark, seg=10)
    mb.cyl((0, 50., 8.0), (0, 44., 7.9), .55, m=steel, seg=10)                              # tời neo
    # lầu chỉ huy
    mb.loft([(25.5, [(-3.6, 6.65), (3.6, 6.65), (3.5, 11.3), (-3.5, 11.3)]), (12.5, [(-3.9, 6.65), (3.9, 6.65), (3.8, 11.3), (-3.8, 11.3)])], m=hull)
    mb.loft([(24.5, [(-3.1, 11.3), (3.1, 11.3), (2.9, 14.4), (-2.9, 14.4)]), (17.5, [(-3.4, 11.3), (3.4, 11.3), (3.2, 14.4), (-3.2, 14.4)])], m=hull)
    mb.box((0, 24.55, 12.9), (5.9, .1, .75), glass)
    for sgn in (-1, 1):
        mb.box((sgn * 3.05, 21.0, 12.9), (.1, 6.4, .75), glass)
        mb.box((sgn * 3.55, 18.5, 9.0), (.1, 10., 1.0), glass)
        mb.box((sgn * 3.62, 21.5, 8.2), (.05, .9, 1.4), dark)
        mb.cyl((sgn * 3.9, 16., 11.8), (sgn * 5.2, 16., 11.8), .05, m=steel, seg=6)
    mb.box((0, 22.5, 14.45), (6.6, 4.2, .12), hull)
    mb.box((0, 20.5, 15.4), (3.4, 3.4, 1.8), hull)
    mb.box((0, 22.25, 15.5), (3.0, .08, .5), glass)
    mb.cyl((0, 20.5, 16.3), (0, 20.5, 16.8), 1.1, m=steel, seg=14)                           # bộ chỉ huy hỏa lực
    mb.box((0, 20.5, 17.3), (2.2, 1.4, 1.0), hull)
    mb.cyl((-.8, 21.3, 17.3), (.8, 21.3, 17.3), .13, m=dark, seg=8)
    # cột buồm, ra-đa, dây
    for sgn in (-1, 1):
        mb.cyl((sgn * 1.4, 19., 14.4), (sgn * .2, 17., 26.), .16, .1, m=steel, seg=6)
    mb.cyl((0, 17., 18.), (0, 17., 30.), .13, .08, m=steel, seg=8)
    mb.box((0, 17., 26.4), (8.5, .18, .18), steel)
    mb.box((0, 17.3, 28.3), (3.4, .22, 1.9), steel)                                          # ăng-ten ra-đa tìm kiếm
    mb.cyl((0, 17.3, 27.3), (0, 17.3, 28.3), .14, m=dark, seg=6)
    for sgn in (-1, 1):
        mb.cyl((sgn * 4.2, 17., 26.4), (sgn * 5.2, 28., 8.2), .012, m=dark, seg=4)
        mb.cyl((sgn * 4.2, 17., 26.4), (sgn * 5.2, 6., 8.2), .012, m=dark, seg=4)
    # ống khói
    for y, zt_, ra, rb in ((4., 14.2, 1.9, 2.7), (-11., 13.4, 1.8, 2.6)):
        _vloft(mb, [(zd, _oval(ra * 1.05, rb * 1.05, 0, y)), (zt_ - .6, _oval(ra * .86, rb * .86, 0, y - .35)), (zt_, _oval(ra * .82, rb * .82, 0, y - .4))], hull)
        _vloft(mb, [(zt_, _oval(ra * .82, rb * .82, 0, y - .4)), (zt_ + .7, _oval(ra * .8, rb * .8, 0, y - .45))], stack)
        mb.cyl((1., y - .2, zt_ + .3), (1., y - .2, zt_ + 1.9), .13, m=steel, seg=8)
        mb.cyl((-.8, y + .6, zd + 1.), (-.8, y + .6, zt_ - 1.), .22, m=steel, seg=8)
    mb.box((0, -3.5, 9.0), (6.4, 5.0, 3.6), hull)                                            # đài giữa tàu
    # pháo chính
    for yy, zz in ((32., 8.2), (12., 11.0), (-34., 8.2)):
        if yy == 12.:
            mb.cyl((0, yy, 8.2), (0, yy, 9.6), 3.0, 2.9, m=hull, seg=24)
        _gun_mount(mb, yy, zz, hull, dark, steel)
    # ống phóng ngư lôi
    for y in (-17.5, -23.):
        mb.cyl((0, y, 6.7), (0, y, 7.5), 2.3, 2.2, m=hull, seg=16)
        for k in range(5):
            ang = -math.radians(60) + k * math.radians(30)
            xx, zz = math.sin(ang) * 1.45, 8.6 + math.cos(ang) * .35
            mb.cyl((xx, y - 2.5, zz), (xx, y + 2.9, zz), .32, m=steel, seg=10)
            mb.cyl((xx, y + 2.9, zz), (xx, y + 3.1, zz), .22, .05, m=dark, seg=8)
    # pháo phòng không, bệ súng
    for y, x in ((26.5, 0.), (-1., 0.), (-40., 0.)):
        mb.cyl((x, y, 6.65), (x, y, 7.3), 1.2, m=hull, seg=14)
        mb.box((x, y - .2, 8.2), (1.6, 1.4, 1.0), hull)
        for sx in (-.28, .28):
            mb.cyl((x + sx, y + .5, 8.4), (x + sx, y + 2.9, 8.9), .09, m=dark, seg=8)
    for sgn in (-1, 1):
        for y in (8., 18., -12.):
            mb.cyl((sgn * 4.2, y, 6.7), (sgn * 4.2, y, 7.4), .45, m=hull, seg=10)
            mb.cyl((sgn * 4.2, y, 8.0), (sgn * 4.2, y + 1.8, 8.3), .05, m=dark, seg=6)
    # xuồng cứu sinh, bè, thùng
    for sgn in (-1, 1):
        for y in (-6., 6.):
            mb.loft([(yy_, [(sgn * 3.6 + x_, z_) for x_, z_ in _sring(ra, rb, 8.7, 10, 2.4)]) for yy_, ra, rb in ((y + 3.6, .1, .1), (y + 1.5, .9, .6), (y - 1.5, .9, .6), (y - 3.6, .1, .1))], m=wood)
            mb.box((sgn * 3.6, y + 2., 8.2), (.1, .1, 1.2), steel)
            mb.box((sgn * 3.6, y - 2., 8.2), (.1, .1, 1.2), steel)
        for y in (-32., -26.):
            mb.box((sgn * 4.4, y, 6.95), (.7, 2., .5), wood)
    # giá mìn sâu ở đuôi
    for k in range(2):
        for sgn in (-1, 1):
            mb.box((sgn * 1.2, -51., 7.0), (.12, 5., .12), steel)
        for j in range(5):
            mb.cyl((-.7 + k * 1.4, -53.5 + j * 1.1, 7.45), (-.7 + k * 1.4, -53.5 + j * 1.1, 8.3), .3, m=hull, seg=10)
    # lan can
    for sgn in (-1, 1):
        prev = None
        for y in range(50, -52, -2):
            d_ = next((d0 for yy, w0, d0, z0 in tab if yy <= y), 4.)
            zt = 6.5
            for (y1, w1, d1, z1), (y2, w2, d2, z2) in zip(tab[:-1], tab[1:]):
                if y1 <= y <= y2:
                    u = (y - y1) / (y2 - y1)
                    d_ = d1 + (d2 - d1) * u
                    zt = z1 + (z2 - z1) * u
            x = sgn * (d_ - .35)
            top = (x, y, zt + 1.0)
            mb.cyl((x, y, zt + .07), top, .022, m=steel, seg=4)
            if prev is not None:
                mb.cyl(prev, top, .02, m=steel, seg=4)
                mb.cyl((prev[0], prev[1], prev[2] - .45), (top[0], top[1], top[2] - .45), .016, m=steel, seg=4)
            prev = top
    mb.xform((0, 0, 0))
    return mb


def _lc_hd(rng, nation='us'):
    hull = hd_paint('6A6E50', .62, dirt=.45, wear=.55, metal=.3, height=2.4)
    red = hd_paint('5A2A22', .8, dirt=.5, wear=.3, height=1.5)
    dark = hd_dark()
    steel = hd_paint('5B574E', .5, dirt=.5, wear=0., metal=.6, height=2.)
    wood = hd_paint('6B5337', .8, dirt=.5, wear=0.)
    glass = hd_glass()
    mb = MB()
    L, B = 11.5, 3.2
    def sec(y, hb, hbow=1.0):
        return (y, [(-hb * .55, .10), (hb * .55, .10), (hb, .55), (hb + .0, 1.5), (hb - .05, 1.62), (-hb + .05, 1.62), (-hb, 1.5), (-hb, .55)])
    mb.loft([sec(L / 2, B * .24), sec(L / 2 - 1.8, B * .46), sec(1.0, B * .50), sec(-L / 2 + .4, B * .50), sec(-L / 2, B * .48)], m=hull)
    mb.loft([(L / 2, [(-B * .13, .10), (B * .13, .10), (B * .26, .5), (-B * .26, .5)]), (-L / 2, [(-B * .27, .10), (B * .27, .10), (B * .5, .55), (-B * .5, .55)])], m=red)
    mb.box((0, -.3, .55), (B * .88, L * .72, .06), wood)                                    # sàn
    mb.box((0, L / 2 + .45, 1.25), (B * .46, .1, 1.7), hull, rot=(.42, 0, 0))              # cửa dốc nâng
    for sgn in (-1, 1):
        mb.cyl((sgn * B * .42, L / 2 - .5, 1.6), (sgn * B * .3, L / 2 + .3, 2.4), .03, m=steel, seg=6)
    mb.box((0, -L / 2 + 1.5, 2.25), (1.55, 1.8, 1.3), hull)                                  # buồng lái
    mb.box((0, -L / 2 + 2.42, 2.45), (1.4, .06, .5), glass)
    for sgn in (-1, 1):
        mb.box((sgn * .78, -L / 2 + 1.5, 2.45), (.05, 1.1, .5), glass)
        mb.cyl((sgn * 1.0, -L / 2 + .3, 1.62), (sgn * 1.0, -L / 2 + .3, 2.2), .1, m=dark, seg=6)
        mb.box((sgn * (B / 2 - .02), 0, 1.0), (.03, L * .9, .06), steel)
    mb.cyl((.0, -L / 2 + .8, 3.0), (.0, -L / 2 + .8, 3.15), .3, m=steel, seg=10)
    mb.cyl((.6, -L / 2 + 1.1, 3.1), (.6, -L / 2 + 1.9, 3.15), .03, m=dark, seg=6)
    return mb


def _patrol_hd(rng, nation='sv'):
    hull = hd_paint('5D6240', .5, dirt=.35, wear=.45, metal=.2, height=1.8)
    dark = hd_dark()
    steel = hd_paint('5B574E', .5, dirt=.5, wear=0., metal=.6, height=2.)
    glass = hd_glass()
    canvas_ = hd_paint('6A6544', .95, dirt=.5, wear=0.)
    mb = MB()
    L, B = 9.5, 3.2
    def sec(y, hb):
        return (y, [(-hb * .45, .08), (hb * .45, .08), (hb, .65), (hb * .96, 1.05), (hb * .90, 1.12), (-hb * .90, 1.12), (-hb * .96, 1.05), (-hb, .65)])
    mb.loft([sec(L / 2, .12), sec(L / 2 - .8, B * .26), sec(L / 2 - 2.4, B * .44), sec(1., B * .50), sec(-L / 2 + .3, B * .50), sec(-L / 2, B * .46)], m=hull)
    mb.box((0, -.6, 1.15), (B * .78, 3.2, .05), steel)                                        # sàn
    mb.loft([(1.2, [(-.85, 1.12), (.85, 1.12), (.78, 1.9), (-.78, 1.9)]), (-2.2, [(-.95, 1.12), (.95, 1.12), (.85, 1.85), (-.85, 1.85)])], m=hull)   # buồng lái
    mb.box((0, 1.25, 1.55), (1.5, .05, .55), glass)
    for sgn in (-1, 1):
        mb.box((sgn * .9, -.5, 1.55), (.05, 2.4, .45), glass)
        mb.cyl((sgn * 1.45, 1.0, 1.1), (sgn * 1.45, -3.6, 1.1), .045, m=steel, seg=6)         # lan can
        mb.cyl((sgn * 1.45, 1.0, 1.1), (sgn * 1.45, 1.0, 1.45), .03, m=steel, seg=4)
        mb.cyl((sgn * 1.45, -3.6, 1.1), (sgn * 1.45, -3.6, 1.45), .03, m=steel, seg=4)
    mb.box((0, -.5, 2.0), (2.2, 3.4, .07), canvas_)                                           # mái bạt
    mb.sph((0, 3.3, 1.35), .45, m=hull, seg=14, sc=(1., 1., .8))                              # tháp súng đôi phía trước
    for sx in (-.1, .1):
        mb.cyl((sx, 3.3, 1.5), (sx, 4.55, 1.6), .035, m=dark, seg=8)
    mb.cyl((0, 3.0, 1.1), (0, 3.3, 1.3), .3, m=steel, seg=10)
    mb.cyl((0, -3.5, 1.12), (0, -3.5, 1.5), .14, m=steel, seg=8)                              # súng sau
    mb.cyl((0, -3.5, 1.55), (0, -4.35, 1.65), .03, m=dark, seg=6)
    mb.sph((0, -1.9, 2.25), .22, m=hull, seg=10, sc=(1., 1., .6))                              # ra-đa
    mb.cyl((.5, -2.2, 2.03), (.5, -2.2, 3.0), .02, m=dark, seg=5)
    mb.box((0, -L / 2 - .02, .5), (1.8, .04, .4), dark)                                       # lưới phun nước
    return mb


for _k, _f in (('destroyer', _destroyer_hd), ('landing_craft', _lc_hd), ('patrol_boat', _patrol_hd)):
    globals()[_k] = _f
    VEH[_k] = _f


# ================================================================================================ vũ khí tổ lái: cối, súng máy hạng nặng (đặt dưới đất, có tổ lính phục vụ)
MORTAR_TUBE = 1.26            # chiều dài thân cối (m) — dùng để tính điểm đầu nòng trong cảnh
MORTAR_PITCH = math.radians(74.)


def _mortar_hd(rng, nation='us', wreck=False):
    """Cối 81 mm: đế tròn, nòng trơn nghiêng ~74°, chân đỡ hai càng, ống ngắm, tay xoay chỉnh góc."""
    col = {'us': '5F6244', 'gb': '5E6044', 'su': '5C6048', 'de': '6A6A58', 'jp': '6A6747', 'vn': '4F5A3A', 'sv': '5F6244', 'cn': '5C6048'}.get(nation, '5F6244')
    tube = hd_paint('3B3D36', .45, dirt=.55, wear=.5, metal=.6, height=.8)
    paint = hd_paint(col, .65, dirt=.7, wear=.5)
    dark = hd_dark('1B1B1A', .5, .7)
    steel = hd_paint('5B574E', .5, dirt=.75, wear=0., metal=.5, height=.8)
    mb = MB()
    pc, ps = math.cos(MORTAR_PITCH), math.sin(MORTAR_PITCH)
    base = Vector((0., -.30, .06))
    top = base + Vector((0., pc, ps)) * MORTAR_TUBE
    mb.cyl((0, -.30, .015), (0, -.30, .075), .36, m=steel, seg=24)                          # đế tròn
    mb.cyl((0, -.30, .075), (0, -.30, .105), .27, .12, m=steel, seg=24)
    mb.sph(tuple(base + Vector((0, 0, .02))), .085, m=dark, seg=12)                         # khớp cầu
    mb.cyl(tuple(base), tuple(top), .046, m=tube, seg=16)                                   # thân nòng
    mb.cyl(tuple(top - Vector((0, pc, ps)) * .02), tuple(top + Vector((0, pc, ps)) * .03), .052, .046, m=tube, seg=16)
    for f in (.30, .46):
        mb.cyl(tuple(base + Vector((0, pc, ps)) * (MORTAR_TUBE * f - .04)), tuple(base + Vector((0, pc, ps)) * (MORTAR_TUBE * f + .04)), .052, m=steel, seg=14)
    for k in range(5):                                                                      # gân tản nhiệt gần đáy
        q = base + Vector((0, pc, ps)) * (.14 + k * .05)
        mb.cyl(tuple(q), tuple(q + Vector((0, pc, ps)) * .02), .058, m=tube, seg=14)
    # chân đỡ: hai càng chữ A + trụ chỉnh góc
    c0 = base + Vector((0, pc, ps)) * (MORTAR_TUBE * .62)
    for sx in (-1, 1):
        mb.cyl(tuple(c0 + Vector((sx * .02, 0, 0))), (sx * .46, c0.y + .32, .04), .017, m=paint, seg=6)
        mb.box((sx * .46, c0.y + .34, .02), (.08, .12, .03), steel)
    mb.box(tuple(c0), (.10, .07, .07), dark)
    mb.cyl((0, c0.y, c0.z - .03), (0, c0.y + .30, .30), .016, m=steel, seg=6)               # trụ chỉnh độ cao
    mb.cyl((-.06, c0.y + .30, .30), (.06, c0.y + .30, .30), .035, m=dark, seg=10)           # tay xoay
    # ống ngắm
    mb.box((.075, c0.y - .06, c0.z + .12), (.03, .12, .05), dark)
    mb.cyl((.075, c0.y - .12, c0.z + .17), (.075, c0.y, c0.z + .17), .016, m=steel, seg=8)
    return mb


def _hmg_hd(rng, nation='us', wreck=False):
    """Súng máy hạng nặng trên giá ba chân: thân hộp, nòng bọc tản nhiệt, báng tay hai bên, hộp đạn, băng đạn, ống ngắm."""
    col = {'us': '6A6D4D', 'gb': '6A6D4D', 'su': '4F5236', 'de': '5A5C4B', 'jp': '5E5A3C', 'vn': '4F5A3A', 'sv': '6A6D4D', 'cn': '5C6048'}.get(nation, '5F6244')
    body = hd_paint('2B2D2B', .4, dirt=.5, wear=.5, metal=.8, height=.8)
    jack = hd_paint('37393A', .45, dirt=.45, wear=.5, metal=.7, height=.7)
    paint = hd_paint(col, .65, dirt=.7, wear=.5)
    dark = hd_dark('141414', .45, .8)
    brass = hd_paint('B5903D', .35, dirt=.2, wear=0., metal=.9, height=.4)
    mb = MB()
    zg = .70                                                                                # độ cao trục nòng
    # giá ba chân
    for (sx, ey, ez) in ((-1, -.62, .0), (1, -.62, .0), (0, .70, .0)):
        mb.cyl((0, .0, zg - .09), (sx * .52 if sx else 0., ey, .02), .022, m=paint, seg=8)
        mb.box((sx * .52 if sx else 0., ey, .012), (.10, .12, .024), dark)
    mb.cyl((0, 0, zg - .12), (0, 0, zg - .02), .05, m=dark, seg=12)                          # trục xoay
    mb.box((0, 0, zg - .035), (.16, .22, .05), dark)
    # thân súng
    mb.box((0, -.05, zg + .03), (.13, .62, .15), body)
    mb.box((0, -.05, zg + .115), (.11, .50, .03), jack)                                      # nắp hộp tiếp đạn
    mb.box((0, .02, zg + .15), (.05, .04, .03), dark)                                        # ống ngắm lệch / khung ngắm
    mb.box((0, -.28, zg + .17), (.012, .012, .06), dark)
    # nòng + áo tản nhiệt có lỗ
    mb.cyl((0, .24, zg + .02), (0, 1.02, zg + .02), .034, m=jack, seg=14)
    mb.cyl((0, .98, zg + .02), (0, 1.12, zg + .02), .022, m=dark, seg=10)                    # đầu nòng giảm giật
    mb.cyl((0, 1.10, zg + .02), (0, 1.14, zg + .02), .030, m=dark, seg=10)
    for k in range(6):
        mb.cyl((0, .30 + k * .12, zg + .02), (0, .31 + k * .12, zg + .02), .042, m=dark, seg=12)
    mb.box((0, 1.0, zg + .075), (.012, .02, .035), dark)                                     # đầu ruồi
    # tay cầm sau + cò
    mb.box((-.09, -.40, zg + .03), (.03, .14, .03), dark)
    mb.box((.09, -.40, zg + .03), (.03, .14, .03), dark)
    mb.cyl((-.09, -.46, zg + .03), (-.09, -.46, zg - .07), .014, m=dark, seg=6)
    mb.cyl((.09, -.46, zg + .03), (.09, -.46, zg - .07), .014, m=dark, seg=6)
    mb.box((0, -.40, zg - .05), (.04, .05, .05), dark)
    # hộp đạn bên trái + băng đạn
    mb.box((-.19, -.02, zg - .01), (.15, .26, .20), paint)
    mb.box((-.19, -.02, zg + .092), (.152, .262, .015), dark)
    mb.cyl((-.19, -.02, zg - .09), (-.19, .16, zg - .05), .008, m=dark, seg=6)
    for k in range(9):                                                                       # đoạn băng đạn
        a = k / 8.
        x = -.12 + a * .06
        z = zg + .05 - a * .005
        mb.box((x, -.02 + .003 * k, z), (.030, .018, .020), brass)
    # vỏ đạn rơi / hộp đạn phụ dưới đất
    mb.box((-.55, .30, .12), (.18, .34, .24), paint)
    mb.box((-.55, .30, .245), (.19, .35, .014), dark)
    mb.cyl((-.55, .13, .24), (-.55, .47, .24), .011, m=dark, seg=6)
    return mb


for _k, _f in (('mortar', _mortar_hd), ('hmg', _hmg_hd)):
    globals()[_k] = _f
    VEH[_k] = _f


def deck_gun(mb, x, y, z=0., hull=None):
    """Tháp pháo đôi 127 mm trên boong tàu (cảnh tàu gần máy quay): bệ xoay, vỏ tháp nhiều mặt nghiêng, hai nòng có ống giật và đầu nòng, nắp, thước ngắm, giá đạn."""
    steel = hull or hd_paint('4E555B', .6, dirt=.45, wear=.5, metal=.3, height=3.0)
    dark = hd_dark('1B1D1F', .5, .7)
    barrel = hd_paint('2A2C2E', .42, dirt=.3, wear=.4, metal=.7, height=2.0)
    brass = hd_paint('B5903D', .35, dirt=.2, wear=0., metal=.9, height=.4)
    mb.cyl((x, y, z), (x, y, z + .8), 1.9, m=steel, seg=24)                                   # bệ
    mb.cyl((x, y, z + .8), (x, y, z + .9), 1.95, m=dark, seg=24)                              # vòng xoay
    secs = [(-1.8, 1.20, 2.15), (-1.1, 1.55, 2.45), (.4, 1.55, 2.45), (1.2, 1.40, 2.30), (1.7, 1.12, 2.02)]
    mb.loft([(y + dy, [(x - w, z + .9), (x + w, z + .9), (x + w * .84, z + zt), (x - w * .84, z + zt)]) for dy, w, zt in secs], m=steel)
    mb.box((x, y + 1.55, z + 1.70), (1.5, .22, .70), steel, rot=(.18, 0, 0))                  # mặt trước nghiêng
    for sg in (-1, 1):
        mb.box((x + sg * .40, y + 1.78, z + 1.55), (.42, .12, .42), dark)                     # lỗ nòng
        mb.cyl((x + sg * .40, y + 1.55, z + 1.55), (x + sg * .40, y + 3.0, z + 1.65), .165, .15, m=steel, seg=12)       # ống giật
        mb.cyl((x + sg * .40, y + 2.9, z + 1.64), (x + sg * .40, y + 7.0, z + 2.1), .085, .07, m=barrel, seg=12)       # nòng
        mb.cyl((x + sg * .40, y + 6.7, z + 2.08), (x + sg * .40, y + 7.05, z + 2.12), .105, m=dark, seg=10)            # đầu nòng
        mb.cyl((x + sg * .85, y - .3, z + 2.45), (x + sg * .85, y - .3, z + 2.62), .27, .23, m=dark, seg=10)           # nắp quan sát
        mb.box((x + sg * 1.58, y - .2, z + 1.55), (.06, 1.8, 1.2), steel)                                              # tấm ốp sườn
        for q in range(4):
            mb.cyl((x + sg * 1.64, y - .9 + q * .55, z + 1.0), (x + sg * 1.64, y - .9 + q * .55, z + 1.03), .03, m=dark, seg=5)
    mb.box((x, y - 1.3, z + 2.62), (.9, .35, .16), dark)                                      # thước ngắm
    mb.cyl((x - .1, y - .3, z + 2.45), (x - .1, y - .3, z + 2.9), .05, m=dark, seg=6)
    mb.box((x + 2.6, y - .6, z + .22), (.9, .7, .44), steel)                                  # giá đạn cạnh bệ
    for q in range(6):
        a = q % 3
        b = q // 3
        mb.cyl((x + 2.33 + a * .27, y - .8 + b * .35, z + .44), (x + 2.33 + a * .27, y - .8 + b * .35, z + .95), .06, m=brass, seg=8)
        mb.cyl((x + 2.33 + a * .27, y - .8 + b * .35, z + .95), (x + 2.33 + a * .27, y - .8 + b * .35, z + 1.05), .05, .02, m=barrel, seg=8)


_HD_KINDS = {'tank', 'truck', 'jeep', 'halftrack', 'howitzer', 'fighter', 'bomber', 'helicopter', 'destroyer', 'landing_craft', 'patrol_boat', 'mortar', 'hmg'}


def vehicle(kind, x, y, rot=0., z=0., rng=None, nation='us', wreck=False, tilt=(0, 0), scale=1., **kw):
    """Như bản cũ, nhưng xe chi tiết cao được làm mịn pháp tuyến có trọng số (mặt cong mịn, cạnh bo vẫn sắc nét)."""
    rng = rng or random.Random(int(abs(x * 31 + y * 17)) + 7)
    fn = VEH[kind]
    if kind in ('tank', 'truck', 'jeep', 'halftrack', 'howitzer', 'bomber', 'fighter', 'helicopter'):
        kw = dict(kw, wreck=wreck)
    mb = fn(rng, nation, **kw)
    mb.xform((x, y, z), (tilt[0], tilt[1], rot), scale)
    hd = kind in _HD_KINDS
    o = mb.obj(kind.title(), smooth_=hd, shadow=True, bevel=(.016 if hd else (.035 if kind in ('tank', 'truck', 'jeep', 'halftrack', 'howitzer') else .02)))
    if hd:
        wn = o.modifiers.new('WN', 'WEIGHTED_NORMAL')
        wn.keep_sharp = True
        wn.weight = 60
    return o
