"""Trang bị của lính trong «Chiến tranh»: mũ, thắt lưng và bao đạn, ba lô, vũ khí các loại. Dựng bằng bmesh, không cần tệp ngoài.

File này được life-blender.py nạp (exec) sau life-human.py, cùng không gian tên (dùng S, ERA, SIDES, T, _hmat, _hbox, _hlimb, _hextrude,
build_rifle, GRIP_R, GRIP_L...). Thiếu / lỗi thì life-human.py tự dùng cách cũ (một kiểu súng, không phụ kiện).

Toạ độ của phụ kiện gắn vào xương là toạ độ khung xương ở tư thế nghỉ: mặt nhìn về -Y, bên phải của người là -X, Z hướng lên.
Vũ khí: gốc ở cổ cầm, +Y là nòng, tay phải ở GRIP_R, tay trái ở GRIP_L (giống build_rifle, nên dùng chung rifle_matrix).
"""
import math
import random as _random
import bmesh
import bpy
from mathutils import Vector, Matrix

_GM = {}


def _lin(h):
    return tuple((int(h[i:i + 2], 16) / 255) ** 2.2 for i in (0, 2, 4))


def gmat(key, hexcol, rough=.7, metal=0., bump=None):
    k = (key, hexcol, rough, metal, bump)
    if k not in _GM:
        _GM[k] = _hmat('g_' + key, _lin(hexcol), rough, metal, bump)
    return _GM[k]


def gear_reset():
    _GM.clear()


def jitter(hexcol, rng, amt=.07):
    """Lệch màu nhẹ theo từng người (độ sáng và hơi ngả màu) để cùng một quân phục không giống hệt nhau."""
    c = [int(hexcol[i:i + 2], 16) for i in (0, 2, 4)]
    k = 1. + rng.uniform(-amt, amt)
    t = rng.uniform(-amt, amt) * 40
    return '%02X%02X%02X' % tuple(max(0, min(255, int(v * k + d))) for v, d in zip(c, (t, t * .4, -t * .5)))


# ------------------------------------------------------------------------------------------------ hình khối
def _lathe(bm, prof, seg=28, c=(0., -.06), z0=0., sx=1., sy=1.23, a0=0., a1=2 * math.pi, mat=0, up=False):
    """Khối tròn xoay quanh trục đứng. prof = [(bán kính, độ cao)] từ dưới lên; θ=0 ở phía trước (-Y), tăng dần về bên trái (+X)."""
    full = abs((a1 - a0) - 2 * math.pi) < 1e-6
    n = seg if full else seg + 1
    rings = []
    apex = None
    for r, dz in prof:
        if r <= 1e-6:
            apex = apex or bm.verts.new((c[0], c[1], z0 + dz))
            rings.append([apex] * n)
            continue
        ring = []
        for i in range(n):
            th = a0 + (a1 - a0) * i / seg
            ring.append(bm.verts.new((c[0] + math.sin(th) * r * sx, c[1] - math.cos(th) * r * sy, z0 + dz)))
        rings.append(ring)
    made = []
    for a, b in zip(rings, rings[1:]):
        for i in range(seg if not full else seg):
            j = (i + 1) % n
            quad = [a[i], a[j], b[j], b[i]]
            uniq = []
            for v in quad:
                if v not in uniq:
                    uniq.append(v)
            if len(uniq) >= 3:
                try:
                    f = bm.faces.new(uniq)
                    f.material_index = mat
                    made.append(f)
                except ValueError:
                    pass
    return made


def _obox(bm, p0, p1, w, t, mat=0, up=(0., 1., 0.)):
    """Hộp dẹt có hướng đi từ p0 tới p1, rộng w, dày t (dây đeo, thanh, tấm)."""
    p0, p1 = Vector(p0), Vector(p1)
    d = p1 - p0
    if d.length < 1e-6:
        return
    d.normalize()
    u = Vector(up)
    s = d.cross(u)
    if s.length < 1e-4:
        s = d.cross(Vector((1., 0., 0.)))
    s.normalize()
    n = s.cross(d)
    n.normalize()
    vs = [bm.verts.new(p + s * (sx * w / 2) + n * (sn * t / 2)) for p in (p0, p1) for sx in (-1, 1) for sn in (-1, 1)]
    for f in ((0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)):
        bm.faces.new([vs[i] for i in f]).material_index = mat


def _cyl(bm, p0, p1, r, seg=12, mat=0, r2=None):
    d = Vector(p1) - Vector(p0)
    rot = d.to_track_quat('Z', 'Y').to_matrix().to_4x4()
    before = {f for f in bm.faces}
    bmesh.ops.create_cone(bm, cap_ends=True, segments=seg, radius1=r, radius2=r if r2 is None else r2, depth=d.length, matrix=Matrix.Translation((Vector(p0) + Vector(p1)) / 2) @ rot)
    for f in bm.faces:
        if f not in before:
            f.material_index = mat


def _blob(bm, c, rx, ry, rz, mat=0, seg=12, rings=8):
    before = {f for f in bm.faces}
    bmesh.ops.create_uvsphere(bm, u_segments=seg, v_segments=rings, radius=1., matrix=Matrix.Translation(c) @ Matrix.Diagonal((rx, ry, rz, 1.)))
    for f in bm.faces:
        if f not in before:
            f.material_index = mat


def _rbox(bm, c, hx, hy, hz, mat=0, bevel=.006):
    """Hộp bo góc."""
    before = {f for f in bm.faces}
    cx, cy, cz = c
    _hbox(bm, cx, cy, cz, hx, hy, hz)
    new = [f for f in bm.faces if f not in before]
    for f in new:
        f.material_index = mat
    if bevel:
        edges = list({e for f in new for e in f.edges})
        bmesh.ops.bevel(bm, geom=edges, offset=min(bevel, hx * .6, hy * .6, hz * .6), segments=2, affect='EDGES')


def _finish(bm, name, mats, smooth=True):
    """bmesh → object (chưa gắn xương). mats = danh sách vật liệu theo material_index."""
    bm.normal_update()
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for m in mats:
        me.materials.append(m)
    if smooth:
        for p in me.polygons:
            p.use_smooth = True
    o = bpy.data.objects.new(name, me)
    S.collection.objects.link(o)
    return o


def _bone_attach(o, rig, bone):
    """Gắn o vào xương; hình học của o được viết sẵn ở toạ độ khung xương lúc nghỉ nên giữ nguyên chỗ rồi đi theo xương."""
    b = rig.data.bones[bone]
    o.parent = rig
    o.parent_type = 'BONE'
    o.parent_bone = bone
    o.matrix_parent_inverse = (b.matrix_local @ Matrix.Translation((0, b.length, 0))).inverted()
    return o


# ------------------------------------------------------------------------------------------------ mũ
HEAD_C = (0., -.06)      # tâm đầu (x, y) ở tư thế nghỉ
HEAD_Z = 1.60            # độ cao đường lông mày: vành mũ nằm quanh đây


def _chin_strap(bm, mat, z=HEAD_Z):
    for sx in (-1, 1):
        _obox(bm, (sx * .084, HEAD_C[1] - .005, z + .004), (sx * .062, HEAD_C[1] - .036, 1.532), .011, .003, mat, up=(0., 0., 1.))


def hat_mesh(style, rng, main, accent, seam=None):
    """Trả về (bmesh, [vật liệu index 0 = thân, 1 = phụ]) của một kiểu mũ. Toạ độ khung xương lúc nghỉ."""
    bm = bmesh.new()
    z0, c = HEAD_Z, HEAD_C
    L = lambda prof, **k: _lathe(bm, prof, c=k.pop('c', c), z0=k.pop('z0', z0), **k)
    if style == 'stahl':           # Đức: mũ «xô than», vành loe ra sau và hai bên
        L([(.098, -.024), (.100, -.006), (.103, .010), (.100, .042), (.090, .076), (.070, .104), (.040, .121), (0, .128)], seg=30)
        L([(.099, -.020), (.116, -.040), (.124, -.058)], seg=22, a0=math.radians(34), a1=math.radians(326), c=(c[0], c[1] + .012), sy=1.32)
        _chin_strap(bm, 1)
    elif style == 'brodie':        # Anh, Canada, Úc: mũ bát có vành rộng
        L([(.150, -.012), (.152, -.004), (.122, .004), (.101, .018), (.096, .052), (.076, .090), (.042, .112), (0, .118)], seg=32, sy=1.20)
        _chin_strap(bm, 1)
    elif style == 'ssh40':         # Liên Xô: mũ tròn thấp, vành hẹp
        L([(.101, -.020), (.106, -.004), (.103, .012), (.096, .050), (.076, .088), (.042, .110), (0, .119)], seg=30)
        L([(.108, -.014), (.116, -.020)], seg=30)
        _chin_strap(bm, 1)
    elif style == 'm1':            # M1: mũ thép tròn, vành đều
        L([(.104, -.024), (.112, -.012), (.106, .002), (.099, .040), (.080, .082), (.044, .110), (0, .121)], seg=30)
        L([(.110, -.016), (.128, -.022)], seg=30)
        _chin_strap(bm, 1)
    elif style == 'adrian':        # Pháp, Ba Lan: mũ có gờ dọc đỉnh và hai lưỡi trai
        L([(.099, -.012), (.101, .010), (.094, .052), (.074, .090), (.040, .114), (0, .121)], seg=28)
        L([(.100, -.012), (.130, -.026)], seg=14, a0=math.radians(-48), a1=math.radians(48))
        L([(.100, -.012), (.118, -.026)], seg=14, a0=math.radians(132), a1=math.radians(228))
        _obox(bm, (0, c[1] - .105, z0 + .099), (0, c[1] + .105, z0 + .099), .016, .012, 1, up=(1., 0., 0.))
        _chin_strap(bm, 1)
    elif style == 'pith':          # mũ cối: Việt Nam, vải bọc, vành rộng
        L([(.168, -.010), (.170, -.002), (.132, .008), (.118, .024), (.112, .062), (.096, .098), (.060, .118), (0, .124)], seg=32, sy=1.10)
        L([(.115, .010), (.120, .022), (.112, .028)], seg=32, sy=1.10, mat=1)
        _chin_strap(bm, 1)
    elif style == 'nonla':         # nón lá
        L([(.235, -.030), (.192, .012), (.122, .066), (.052, .120), (0, .152)], seg=36, sy=1., z0=z0 + .012)
        for sx in (-1, 1):
            _obox(bm, (sx * .09, c[1] - .02, z0 + .010), (sx * .062, c[1] - .036, 1.535), .010, .003, 1, up=(0., 0., 1.))
    elif style == 'slouch':        # mũ rộng vành mềm (Úc, New Zealand)
        L([(.175, -.026), (.178, -.016), (.128, -.002), (.112, .012), (.108, .062), (.098, .084), (.060, .088), (.020, .078), (0, .074)], seg=34, sy=1.12)
        L([(.109, .004), (.110, .022)], seg=34, mat=1)
    elif style == 'boonie':        # mũ tai bèo
        L([(.150, -.034), (.148, -.020), (.110, -.002), (.100, .014), (.098, .050), (.086, .076), (.050, .088), (0, .090)], seg=32, sy=1.14)
    elif style == 'sidecap':       # mũ lưỡi trai mềm gập (pilotka, mũ vải)
        L([(.084, -.012), (.092, .010), (.090, .036), (.068, .062), (.030, .074), (0, .076)], seg=26, sx=.86, sy=1.46, z0=z0 + .012)
        _obox(bm, (0, c[1] - .122, z0 + .020), (0, c[1] - .152, z0 + .008), .052, .004, 1, up=(1., 0., 0.))
    elif style == 'peaked':        # mũ sĩ quan có lưỡi trai
        L([(.101, -.002), (.107, .016), (.122, .052), (.108, .074), (.060, .084), (0, .085)], seg=30, z0=z0 + .004)
        L([(.103, -.002), (.108, .018)], seg=30, z0=z0 + .004, mat=1)
        L([(.102, .000), (.128, -.014), (.132, -.022)], seg=14, a0=math.radians(-52), a1=math.radians(52), mat=1, z0=z0 + .004)
    elif style == 'type98':        # Nhật: mũ vải có lưỡi trai và tấm che gáy
        L([(.097, -.004), (.101, .016), (.097, .046), (.076, .072), (.040, .087), (0, .090)], seg=28, sy=1.28, z0=z0 + .004)
        L([(.099, .000), (.122, -.012)], seg=12, a0=math.radians(-44), a1=math.radians(44), mat=1, z0=z0 + .004)
        for p0, p1 in (((.10, .06), (.11, .12)), ((-.10, .06), (-.11, .12)), ((.0, .115), (.0, .165))):
            x0, y0 = p0
            x1, y1 = p1
            _obox(bm, (x0, c[1] + y0 * .95 - .02, z0 + .000), (x1, c[1] + y1 * .95 - .02, z0 - .090), .075, .004, 0, up=(0., 0., 1.) if x0 else (1., 0., 0.))
    elif style == 'ushanka':       # mũ lông, có hai tai gập lên
        L([(.108, -.020), (.116, .004), (.112, .042), (.088, .078), (.046, .098), (0, .104)], seg=26, sy=1.26)
        for sx in (-1, 1):
            _blob(bm, (sx * .098, c[1] - .004, z0 - .010), .026, .052, .052, 1, seg=8, rings=6)
    else:                          # 'plain': mũ trần có băng (không dùng)
        L([(.098, 0), (.098, .06), (.06, .10), (0, .108)], seg=24)
    return bm


# ------------------------------------------------------------------------------------------------ thắt lưng, bao đạn, ba lô
def _zscale(bm, k):
    """Giãn theo chiều cao người (thân người cao thấp khác nhau): giữ nguyên x, y; z nhân k."""
    if abs(k - 1.) > 1e-3:
        for v in bm.verts:
            v.co.z *= k


def belt_kit(rng, web, leather, metal, role, nation, era):
    """Thắt lưng + bao đạn + bi đông + dụng cụ đeo hông. Trả về (bmesh, các vật liệu theo index: 0 dây da / vải, 1 bao vải, 2 kim loại, 3 bi đông)."""
    bm = bmesh.new()
    _lathe(bm, [(1., -.024), (1., .024)], seg=26, c=(.004, -.02), z0=1.03, sx=.172, sy=.128, mat=0)
    _rbox(bm, (.004, -.152, 1.03), .021, .006, .019, 2, .003)
    pouches = rng.choice((0, 2, 2, 4)) if role != 'medic' else 2
    for i in range(pouches):
        sx = -1 if i % 2 == 0 else 1
        off = .052 + .046 * (i // 2)
        _rbox(bm, (sx * off, -.150, 1.02), .020, .021, .040, 1, .004)
        _rbox(bm, (sx * off, -.158, 1.050), .021, .006, .019, 1, .003)
    if role != 'medic' and rng.random() < .75:     # bi đông bên hông phải, có bao
        _blob(bm, (-.150, .060, .975), .034, .026, .070, 3, seg=10, rings=7)
        _cyl(bm, (-.150, .060, 1.043), (-.150, .060, 1.060), .012, 8, 2)
    if rng.random() < .55:                          # xẻng nhỏ / lưỡi lê đeo sau hông trái
        _obox(bm, (.120, .104, .94), (.140, .112, .74), .034, .008, 0)
    if role == 'officer':                           # bao súng ngắn + ống nhòm
        _rbox(bm, (-.185, -.010, .940), .022, .048, .078, 0, .005)
        _rbox(bm, (-.185, -.010, 1.010), .023, .049, .016, 0, .003)
    return bm


def straps(rng, style, bm_mat=0):
    """Dây đeo trên ngực (đi qua vai). style: 'y' (chữ Y), 'h' (hai quai), 'cross' (đeo chéo)."""
    bm = bmesh.new()
    if style == 'y':
        for sx in (-1, 1):
            _obox(bm, (sx * .055, -.150, 1.050), (sx * .088, -.128, 1.395), .032, .007, 0, up=(0., 1., 0.))
            _obox(bm, (sx * .088, -.126, 1.398), (sx * .090, .092, 1.402), .032, .007, 0, up=(0., 0., 1.))
    elif style == 'h':
        for sx in (-1, 1):
            _obox(bm, (sx * .075, -.150, 1.050), (sx * .090, -.128, 1.395), .040, .007, 0)
            _obox(bm, (sx * .090, -.126, 1.398), (sx * .092, .092, 1.402), .040, .007, 0, up=(0., 0., 1.))
    elif style == 'cross':
        _obox(bm, (-.095, -.128, 1.395), (.130, -.152, 1.060), .050, .012, 0)
        _obox(bm, (-.095, .090, 1.400), (-.093, -.128, 1.400), .050, .012, 0, up=(0., 0., 1.))
        for i in range(6):                           # túi đạn nhỏ dọc dây
            u = (i + .6) / 6.4
            _rbox(bm, (-.095 + .225 * u, -.131 - .021 * u, 1.395 - .335 * u), .016, .008, .026, 1, .003)
    return bm


def officer_chest(rng):
    """Chỉ huy: dây đeo chéo kiểu sĩ quan, ống nhòm treo ngực, túi bản đồ. Chỉ số vật liệu: 0 da / vải, 1 vỏ ống nhòm, 2 kim loại."""
    bm = bmesh.new()
    _obox(bm, (-.100, -.128, 1.395), (.135, -.152, 1.060), .028, .008, 0)      # dây Sam Browne chéo ngực
    _obox(bm, (-.098, .090, 1.400), (-.096, -.128, 1.400), .028, .008, 0, up=(0., 0., 1.))
    for sx in (-1, 1):                                                         # dây cổ ống nhòm
        _obox(bm, (sx * .055, -.118, 1.440), (sx * .036, -.176, 1.232), .011, .004, 0)
    for sx in (-1, 1):
        _cyl(bm, (sx * .034, -.150, 1.180), (sx * .034, -.250, 1.180), .029, 12, 1)
        _cyl(bm, (sx * .034, -.250, 1.180), (sx * .034, -.268, 1.180), .033, 12, 2)
    _rbox(bm, (0, -.200, 1.215), .020, .028, .018, 1, .004)
    _rbox(bm, (.205, -.020, .930), .018, .095, .068, 1, .005)                  # túi bản đồ bên hông trái
    return bm


def pack_mesh(style, rng, fit_k=1.):
    """Ba lô / túi. Trả về bmesh với index 0 vải chính, 1 dây, 2 chi tiết (cuộn chăn, nắp), 3 kim loại."""
    bm = bmesh.new()
    if style == 'field':           # ba lô dã chiến vuông có nắp và cuộn chăn
        _rbox(bm, (0, .165, 1.285), .125, .060, .140, 0, .012)
        _rbox(bm, (0, .172, 1.395), .128, .066, .028, 0, .008)
        _cyl(bm, (-.125, .185, 1.438), (.125, .185, 1.438), .042, 14, 2)
        for sx in (-.075, .075):
            _obox(bm, (sx, .226, 1.240), (sx, .226, 1.425), .026, .006, 1, up=(1., 0., 0.))
        _rbox(bm, (-.095, .210, 1.205), .028, .020, .045, 2, .006)
        _rbox(bm, (.095, .210, 1.205), .028, .020, .045, 2, .006)
    elif style == 'rucksack':      # ba lô lớn, cao, có túi bên
        _rbox(bm, (0, .180, 1.290), .145, .085, .195, 0, .018)
        _rbox(bm, (0, .190, 1.470), .150, .090, .045, 0, .014)
        _rbox(bm, (-.162, .170, 1.235), .028, .055, .085, 2, .010)
        _rbox(bm, (.162, .170, 1.235), .028, .055, .085, 2, .010)
        _cyl(bm, (-.130, .245, 1.275), (.130, .245, 1.275), .050, 14, 2)
        for sx in (-.075, .075):
            _obox(bm, (sx, .268, 1.150), (sx, .270, 1.470), .030, .007, 1, up=(1., 0., 0.))
    elif style == 'sack':          # bao mềm khoác lưng (túi lính Liên Xô)
        _blob(bm, (0, .165, 1.275), .125, .075, .165, 0, seg=14, rings=10)
        _cyl(bm, (-.04, .165, 1.405), (.04, .165, 1.405), .028, 10, 1)
        for sx in (-1, 1):
            _obox(bm, (sx * .075, .105, 1.400), (sx * .085, .235, 1.250), .028, .006, 1)
    elif style == 'roll':          # cuộn áo choàng / chăn quàng chéo từ vai trái xuống hông phải
        p = [(.105, .018, 1.425), (.150, -.060, 1.385), (.070, -.140, 1.230), (-.060, -.152, 1.115), (-.150, -.080, 1.060), (-.140, .060, 1.075)]
        for a, b in zip(p, p[1:]):
            _cyl(bm, a, b, .042, 12, 2)
        _cyl(bm, (-.140, .060, 1.075), (.060, .120, 1.350), .040, 12, 2)
        _obox(bm, (-.060, -.158, 1.120), (-.075, -.158, 1.178), .030, .010, 1)
    elif style == 'radio':         # điện đài đeo lưng + cần ăng-ten
        _rbox(bm, (0, .175, 1.280), .115, .065, .170, 0, .010)
        _rbox(bm, (0, .242, 1.320), .095, .006, .105, 2, .003)
        _cyl(bm, (.085, .190, 1.440), (.085, .200, 2.080), .004, 6, 3)
        _cyl(bm, (.085, .190, 1.440), (.085, .190, 1.455), .012, 8, 3)
        for sx in (-.075, .075):
            _obox(bm, (sx, .242, 1.150), (sx, .244, 1.430), .030, .007, 1, up=(1., 0., 0.))
    elif style == 'medic':         # túi quân y đeo chéo bên hông, có dấu chữ thập
        _rbox(bm, (.170, .020, 1.010), .035, .095, .085, 0, .012)
        _rbox(bm, (.170, .020, 1.075), .037, .097, .020, 0, .008)
        _rbox(bm, (.2065, .020, 1.015), .002, .045, .014, 2, .0)
        _rbox(bm, (.2065, .020, 1.015), .002, .014, .045, 2, .0)
        _obox(bm, (.150, -.020, 1.400), (.170, .010, 1.065), .036, .007, 1)
    elif style == 'bread':         # túi vải đeo bên hông (túi bánh mì)
        _rbox(bm, (.150, .060, 1.000), .030, .090, .070, 0, .010)
        _rbox(bm, (.150, .060, 1.060), .032, .092, .018, 0, .006)
        _obox(bm, (.120, .000, 1.395), (.150, .020, 1.075), .030, .007, 1)
    return bm


def wear_mesh(style, rng, col):
    """Khăn quàng cổ / áo khoác ngoài nhỏ."""
    bm = bmesh.new()
    if style == 'scarf':
        _lathe(bm, [(.060, -.020), (.072, 0.), (.062, .022)], seg=20, c=(0., -.018), z0=1.465, sx=1., sy=1.10, mat=0)
        _obox(bm, (-.01, -.092, 1.468), (0., -.098, 1.395), .056, .008, 0)
        _obox(bm, (.01, -.092, 1.468), (.03, -.090, 1.418), .036, .006, 0)
    return bm


# ------------------------------------------------------------------------------------------------ vũ khí
GUN_KINDS = ('bolt', 'bolt_bayonet', 'semi', 'carbine', 'smg_stick', 'smg_drum', 'smg_fold', 'smg_side', 'ak', 'm16', 'lmg_top', 'lmg_pan', 'lmg_belt', 'bazooka', 'panzerschreck', 'rpg')
GUN_LABEL = {'bolt': 'súng trường bolt-action', 'bolt_bayonet': 'súng trường lắp lê', 'semi': 'súng trường tự động', 'carbine': 'súng cạc-bin', 'smg_stick': 'tiểu liên băng thẳng',
             'smg_drum': 'tiểu liên đạn tròn', 'smg_fold': 'tiểu liên báng gập', 'smg_side': 'tiểu liên băng ngang', 'ak': 'súng trường tấn công gỗ', 'm16': 'súng trường tấn công nhựa',
             'lmg_top': 'súng máy hộp tiếp đạn trên', 'lmg_pan': 'súng máy băng tròn', 'lmg_belt': 'súng máy băng đạn', 'bazooka': 'súng chống tăng bazooka', 'panzerschreck': 'súng chống tăng có tấm chắn', 'rpg': 'súng phóng lựu chống tăng RPG'}


def _stock(fe, bu=-.30, drop=True):
    f = -bu / .30
    top = [(bu, -.014 if drop else -.024), (-.200 * f, -.012), (-.100 * f, -.008), (-.040, -.004), (0., -.004), (.14, -.004)]
    fe = max(fe, .14)
    if fe > .14:
        top += [(fe, -.004), (fe, -.034)]
    mid = [(.14, -.034), (.04, -.036), (.012, -.045), (.008, -.085), (0., -.115), (-.030, -.130), (-.056, -.118), (-.054, -.080), (-.075, -.076)]
    low = [(-.120 * f, -.083), (-.200 * f, -.098), (-.285 * f, -.130), (bu, -.130)] if drop else [(-.120 * f, -.078), (-.200 * f, -.084), (bu, -.100)]
    return top + mid + low


def _tube(bm, y0, y1, z, r, mat=0, seg=12):
    _cyl(bm, (0, y0, z), (0, y1, z), r, seg, mat)


def _bipod(bm, y, z=.0, spread=.075, drop=.15, fwd=.22):
    for sx in (-1, 1):
        _cyl(bm, (sx * .012, y, z), (sx * spread, y + fwd, z - drop), .0055, 6, 0)


def build_gun(kind, rng):
    """Dựng một khẩu súng. Trả về object gỗ / nhựa (cha) có con là phần kim loại; thuộc tính 'muzzle' là toạ độ y của đầu nòng."""
    wood_key = rng.choice(('light', 'dark'))
    wood_hex = {'light': '7A4E26', 'dark': '45281A'}[wood_key]
    mwood = gmat('gunwood' + wood_key, wood_hex, .5, 0., (60, .04))
    mak = gmat('akwood', '8A4A22', .45, 0., (50, .04))
    mpoly = gmat('poly', '1B1C1E', .5, 0., (90, .03))
    mmetal = gmat('gunmetal', '15171A', .36, .9, (120, .05))
    mmetal2 = gmat('gunsteel', '3A3D42', .4, .85, (100, .04))
    bw, bm = bmesh.new(), bmesh.new()      # bw: gỗ / nhựa (báng, ốp), bm: kim loại
    hw = .0185
    wood_mat = mwood
    metal_mat = mmetal
    muzzle = .86
    if kind in ('bolt', 'bolt_bayonet', 'semi'):
        _hextrude(bw, _stock(.54), hw)
        _hlimb(bm, (0, .02, .004), (0, .86, .004), .0072, 12)
        _hlimb(bm, (0, .50, .004), (0, .53, .004), .0105, 12)
        _hbox(bm, 0, .090, .014, .0165, .095, .017)
        _hbox(bm, 0, .165, -.044, .0105, .040, .010)
        _hlimb(bm, (0, .010, -.046), (0, .050, -.046), .0030, 8)
        _hbox(bm, 0, .86, .016, .0028, .005, .010)
        _hbox(bm, 0, .175, .032, .003, .012, .007)
        if kind != 'semi':
            _hlimb(bm, (.012, .030, .024), (.058, .046, .016), .0042, 8)
            bmesh.ops.create_uvsphere(bm, u_segments=10, v_segments=8, radius=.0085, matrix=Matrix.Translation((.060, .047, .016)))
        else:
            _hbox(bm, 0, .12, .036, .004, .060, .005)
        if kind == 'bolt_bayonet':
            _hlimb(bm, (0, .80, .004), (0, .88, .004), .0105, 8)
            _hbox(bm, 0, 1.040, -.004, .0022, .165, .0095)
    elif kind == 'carbine':
        _hextrude(bw, _stock(.40, -.27), hw)
        _hlimb(bm, (0, .02, .004), (0, .66, .004), .0068, 12)
        _hbox(bm, 0, .085, .014, .0160, .085, .016)
        _hbox(bm, 0, .165, -.050, .0100, .030, .028)
        _hbox(bm, 0, .66, .016, .0026, .005, .009)
        muzzle = .66
    elif kind in ('smg_stick', 'smg_drum'):
        _hextrude(bw, _stock(.30, -.25), hw)
        _tube(bm, -.040, .300, .014, .0235)
        _tube(bm, .300, .470, .014, .0165)
        _tube(bm, .470, .492, .014, .0095)
        _hbox(bm, 0, .328, -.020, .0125, .016, .048)          # tay cầm phía trước
        _hbox(bm, 0, .040, .042, .003, .008, .012)
        _hbox(bm, 0, .430, .036, .0026, .005, .009)
        if kind == 'smg_stick':
            _hbox(bm, 0, .185, -.125, .0105, .028, .090)
        else:
            _cyl(bm, (-.026, .185, -.090), (.026, .185, -.090), .082, 20, 0)
            _cyl(bm, (-.030, .185, -.090), (.030, .185, -.090), .018, 10, 0)
        muzzle = .49
    elif kind == 'smg_fold':
        _hextrude(bw, [(.014, -.040), (.014, -.060), (.010, -.090), (.0, -.115), (-.030, -.124), (-.054, -.112), (-.050, -.060), (-.050, -.040)], .0125)
        _tube(bm, -.050, .290, .016, .0205)
        _tube(bm, .290, .440, .016, .0140)
        _tube(bm, .440, .460, .016, .0090)
        for i in range(5):
            _hbox(bm, 0, .310 + i * .022, .016, .0150, .006, .0145)
        _hbox(bm, 0, .190, -.115, .0100, .024, .085)
        _hbox(bm, 0, -.012, -.022, .0150, .042, .022)
        for dz in (.0, -.034):
            _hlimb(bm, (0, -.050, .010 + dz), (0, -.255, .000 + dz * 1.2), .0036, 6)
        _hbox(bm, 0, -.262, -.016, .0110, .004, .036)
        _hbox(bm, 0, .430, .040, .0026, .005, .008)
        muzzle = .46
    elif kind == 'smg_side':
        _hextrude(bw, [(.012, -.036), (.012, -.060), (.008, -.085), (-.030, -.115), (-.054, -.100), (-.050, -.036)], .0125)
        _tube(bm, -.050, .300, .014, .0190)
        _tube(bm, .300, .440, .014, .0125)
        for i in range(6):
            _hbox(bm, 0, .320 + i * .018, .014, .0135, .005, .0135)
        _hbox(bm, .092, .140, .006, .075, .012, .022)         # hộp băng đạn nằm ngang
        _hlimb(bm, (0, -.050, .004), (0, -.270, -.020), .0036, 6)
        _hbox(bm, 0, -.275, -.020, .0030, .004, .030)
        _hbox(bm, 0, .428, .034, .0026, .005, .008)
        _hbox(bm, 0, .328, -.022, .0110, .014, .040)
        _hbox(bm, 0, -.010, -.022, .0150, .040, .022)
        muzzle = .44
    elif kind == 'ak':
        wood_mat = mak
        _hextrude(bw, _stock(.40, -.30), hw)
        _hbox(bm, 0, .070, .014, .0165, .100, .017)
        _hbox(bm, 0, .020, .036, .0030, .020, .006)
        _tube(bm, .40, .600, .004, .0072)
        _tube(bm, .13, .50, .030, .0095)
        _tube(bm, .600, .640, .004, .0100)
        _hbox(bm, 0, .560, .020, .0026, .005, .014)
        _obox(bm, (0, .165, -.030), (0, .185, -.112), .044, .022, 0, up=(1., 0., 0.))
        _obox(bm, (0, .185, -.112), (0, .238, -.190), .044, .022, 0, up=(1., 0., 0.))
        muzzle = .64
    elif kind == 'm16':
        wood_mat = mpoly
        _hextrude(bw, _stock(.14, -.30, drop=False), hw)
        _hbox(bm, 0, .095, .016, .0170, .130, .020)
        _hbox(bm, 0, .045, .052, .0090, .075, .020)                 # tay xách + ống ngắm
        _hbox(bm, 0, .160, .040, .0030, .010, .014)
        _tube(bw, .14, .46, .004, .0245)                             # ốp lót tay tròn
        _tube(bm, .46, .690, .004, .0072)
        _tube(bm, .690, .760, .004, .0100)
        _hbox(bm, 0, .640, .020, .0026, .005, .014)
        _hbox(bm, 0, .215, -.100, .0105, .026, .066)
        muzzle = .76
    elif kind in ('lmg_top', 'lmg_pan', 'lmg_belt'):
        wood_mat = mwood
        _hextrude(bw, _stock(.14, -.30), hw)
        _hbox(bm, 0, .130, .018, .026, .300, .030)
        _tube(bm, .430, .700, .016, .0215)
        _tube(bm, .700, .800, .016, .0110)
        _hbox(bm, 0, .055, -.060, .0105, .040, .014)
        _bipod(bm, .600, .004)
        _tube(bm, .430, .700, .052, .0045, seg=6)
        _hbox(bm, 0, .560, .060, .0030, .012, .012)
        muzzle = .80
        if kind == 'lmg_top':
            _hbox(bm, 0, .110, .108, .022, .040, .070)
            _hbox(bm, 0, .110, .176, .018, .028, .016)
        elif kind == 'lmg_pan':
            _cyl(bm, (0, .120, .050), (0, .120, .104), .105, 24, 0)
            _cyl(bm, (0, .120, .104), (0, .120, .118), .030, 12, 0)
        else:
            _hbox(bm, .062, .130, -.030, .054, .062, .056)
            for i in range(5):
                _hbox(bm, .018 + i * .001, .130, .006 - i * .0, .004, .012, .005)
            _tube(bm, .430, .660, .016, .0310)
            muzzle = .70
    elif kind == 'bazooka':
        wood_mat = mwood
        _tube(bm, -.34, .96, .030, .0455)
        _cyl(bm, (0, -.40, .030), (0, -.34, .030), .0585, 16, 0)                         # miệng loe phía sau
        _cyl(bm, (0, .96, .030), (0, 1.0, .030), .0520, 16, 0)                           # miệng loe phía trước
        _hbox(bw, 0, .02, -.040, .0110, .090, .060)                                      # hộp cò + pin
        _hbox(bw, 0, .30, -.070, .0100, .026, .070)                                      # tay cầm trước
        _hbox(bm, 0, .55, .075, .0060, .060, .030)                                       # thước ngắm
        _hbox(bm, 0, .22, .090, .0030, .020, .030)
        _hlimb(bm, (0, -.34, .002), (0, -.10, -.060), .0040, 6)                          # khung vai dây thép
        _hbox(bm, 0, -.100, -.075, .0300, .004, .0040)
        _hbox(bm, 0, .62, -.060, .0130, .120, .040)                                      # đạn nạp sẵn
        muzzle = 1.0
    elif kind == 'panzerschreck':
        wood_mat = mwood
        _tube(bm, -.30, 1.40, .030, .0560)
        _cyl(bm, (0, -.36, .030), (0, -.30, .030), .0650, 16, 0)
        _hbox(bm, 0, .100, .028, .1700, .006, .1700)                                     # tấm chắn lửa phun
        _hbox(bw, 0, .02, -.052, .0120, .110, .064)
        _hbox(bw, 0, .45, -.082, .0100, .028, .076)
        _hbox(bm, 0, .80, .090, .0060, .070, .030)
        _hbox(bm, 0, .30, .095, .0030, .024, .036)
        _hlimb(bm, (0, -.28, -.020), (0, -.08, -.090), .0042, 6)
        muzzle = 1.42
    elif kind == 'rpg':
        wood_mat = mwood
        _tube(bm, -.28, .62, .026, .0245)
        _cyl(bm, (0, -.34, .026), (0, -.28, .026), .0430, 16, 0)
        _tube(bw, .12, .46, .026, .0310)                                                 # ốp gỗ cách nhiệt
        _hbox(bw, 0, .15, -.040, .0100, .024, .070)                                      # tay cầm / cò
        _hbox(bw, 0, .26, -.062, .0090, .024, .060)
        _hbox(bm, 0, .18, .060, .0200, .110, .036)                                       # kính ngắm quang học
        _cyl(bm, (0, .62, .026), (0, .74, .026), .0420, 14, 0)                           # đầu đạn phình
        _cyl(bm, (0, .74, .026), (0, .90, .026), .0420, 14, 0)
        _cyl(bm, (0, .90, .026), (0, .98, .026), .0100, 10, 0)
        muzzle = .98
    bw.to_mesh(me_w := bpy.data.meshes.new('gun_wood'))
    bm.to_mesh(me_m := bpy.data.meshes.new('gun_metal'))
    bw.free()
    bm.free()
    ow = bpy.data.objects.new('Gun.' + kind, me_w)
    om = bpy.data.objects.new('Gun.metal', me_m)
    ow.data.materials.append(wood_mat)
    om.data.materials.append(metal_mat)
    om.parent = ow
    for o in (ow, om):
        S.collection.objects.link(o)
        for p in o.data.polygons:
            p.use_smooth = True
    ow['muzzle'] = muzzle
    ow['kind'] = kind
    return ow


# ------------------------------------------------------------------------------------------------ bộ trang bị theo nước, thời kỳ, vai
# nước → thời kỳ → {mũ: [(kiểu, màu, trọng số)], súng, ba lô, dây đeo, màu dây, màu ba lô, ghệt}
def _k(heads, guns, packs, straps, web, pack, legs=''):
    return {'heads': heads, 'guns': guns, 'packs': packs, 'straps': straps, 'web': web, 'pack': pack, 'legs': legs}


KITS = {
    'us': {'ww2': _k([('m1', '', 1)], [('semi', 4), ('carbine', 2), ('smg_stick', 2), ('lmg_top', 1), ('bazooka', 1)], [('field', 4), ('roll', 2), ('none', 1)], 'h', 'A39A74', '6B6747', 'gaiter'),
           'vietnam': _k([('m1', '', 3), ('boonie', '5E6B3C', 2)], [('m16', 6), ('lmg_belt', 1), ('bazooka', 1)], [('rucksack', 4), ('field', 2), ('radio', 1)], 'h', '5D6240', '5B6240', '')},
    'gb': {'ww2': _k([('brodie', '5A5B3E', 5), ('sidecap', '7A7650', 1)], [('bolt', 5), ('smg_side', 2), ('lmg_top', 1)], [('field', 4), ('bread', 2), ('roll', 1)], 'h', '8A8460', '7A7650', 'gaiter')},
    'fr': {'ww2': _k([('adrian', '6E7480', 1)], [('bolt', 5), ('smg_stick', 1), ('lmg_top', 1)], [('field', 3), ('roll', 3)], 'cross', '5A4A38', '6A6249', 'puttee')},
    'su': {'ww2': _k([('ssh40', '5C5F3E', 4), ('sidecap', '5E6143', 2)], [('bolt_bayonet', 5), ('smg_drum', 3), ('lmg_pan', 1)], [('sack', 4), ('roll', 3)], 'cross', '4B3F2E', '7B6F4F', '')},
    'de': {'ww2': _k([('stahl', '4A5155', 1)], [('bolt', 5), ('smg_fold', 2), ('lmg_belt', 1), ('panzerschreck', 1)], [('field', 3), ('bread', 3), ('none', 1)], 'y', '2E2B28', '55574A', '')},
    'pl': {'ww2': _k([('adrian', '6E6B50', 2), ('sidecap', '6A6D55', 1)], [('bolt', 5), ('smg_stick', 1)], [('field', 3), ('roll', 2)], 'cross', '5A4A38', '6A6D55', 'puttee')},
    'jp': {'ww2': _k([('type98', '8A7C48', 4), ('ssh40', '6B6B45', 1)], [('bolt_bayonet', 6), ('lmg_top', 1)], [('field', 4), ('roll', 2)], 'y', '4A3B2A', '8C7E50', 'puttee')},
    'it': {'ww2': _k([('stahl', '6A6F57', 2), ('sidecap', '7C8268', 1)], [('bolt', 5), ('smg_stick', 1), ('lmg_top', 1)], [('field', 3), ('roll', 2)], 'y', '5A4A38', '7C8268', 'puttee')},
    'au': {'ww2': _k([('slouch', '78744A', 3), ('brodie', '78744A', 2)], [('bolt', 5), ('smg_side', 2), ('lmg_top', 1)], [('field', 4), ('bread', 2)], 'h', '8A8460', '78744A', 'gaiter'),
           'vietnam': _k([('slouch', '6E6A3A', 3), ('boonie', '6E6A3A', 1)], [('m16', 3), ('semi', 2), ('lmg_belt', 1)], [('rucksack', 4), ('field', 2)], 'h', '5D6240', '626036', '')},
    'ca': {'ww2': _k([('brodie', '746B48', 1)], [('bolt', 5), ('smg_side', 2), ('lmg_top', 1)], [('field', 4), ('bread', 2)], 'h', '8A8460', '746B48', 'gaiter')},
    'nl': {'ww2': _k([('m1', '', 1)], [('bolt', 5), ('smg_stick', 1)], [('field', 3), ('roll', 2)], 'h', '8A8460', '66684E', 'puttee')},
    'gr': {'ww2': _k([('brodie', '8A7552', 1)], [('bolt', 5), ('smg_side', 1)], [('field', 3), ('roll', 3)], 'cross', '5A4A38', '7A6C4B', 'puttee')},
    'fi': {'ww2': _k([('stahl', '767B6A', 2), ('sidecap', '6A7060', 1)], [('bolt', 5), ('smg_drum', 2), ('lmg_top', 1)], [('field', 3), ('sack', 2)], 'y', '4B3F2E', '6A7060', '')},
    'cn': {'ww2': _k([('stahl', '6B7679', 2), ('sidecap', '76828A', 2)], [('bolt', 6), ('lmg_top', 1)], [('sack', 3), ('roll', 3)], 'cross', '5A4A38', '6B7679', 'puttee')},
    'vn': {'vietnam': _k([('pith', '6F7A4A', 4), ('nonla', 'C9B27A', 2)], [('ak', 6), ('lmg_pan', 1), ('rpg', 1)], [('rucksack', 3), ('sack', 3), ('none', 1)], 'cross', '4E5A36', '5E6B40', '')},
    'sv': {'vietnam': _k([('m1', '', 2), ('boonie', '5C6C46', 2)], [('m16', 4), ('semi', 2), ('carbine', 1)], [('rucksack', 3), ('field', 2)], 'h', '5D6240', '54633F', '')},
    'kr': {'vietnam': _k([('m1', '', 1)], [('m16', 4), ('semi', 2)], [('rucksack', 3), ('field', 2)], 'h', '5D6240', '55603C', '')},
    'nz': {'vietnam': _k([('slouch', '677040', 2), ('m1', '', 1)], [('m16', 3), ('semi', 3)], [('rucksack', 3), ('field', 2)], 'h', '5D6240', '5C6640', '')},
}
DEFAULT_KIT = _k([('m1', '', 1)], [('bolt', 5), ('smg_stick', 1)], [('field', 3), ('roll', 2), ('none', 1)], 'h', '8A8460', '6B6747')

SKIN_TONE = {   # trường «skin» của truyện → (màu pha, độ pha). Da gốc của mười người khác nhau nên pha khá mạnh để ra đúng tông.
    'pale': ('E2B49C', .42), 'fair': ('D8A383', .48), 'olive': ('C4966A', .52), 'tan': ('A8744C', .58), 'brown': ('6E4429', .72), 'deep': ('3A2318', .84),
}


def _wchoice(rng, rows):
    tot = sum(r[-1] for r in rows)
    x = rng.uniform(0, tot)
    for r in rows:
        x -= r[-1]
        if x <= 0:
            return r
    return rows[-1]


def make_kit(nation, era, role, rng, weather=''):
    """Chọn trang bị của một người: mũ, súng, ba lô, dây đeo, ghệt. Cùng id luôn cho cùng kết quả (rng theo hạt giống)."""
    base = (KITS.get(nation) or {}).get(era) or DEFAULT_KIT
    head = _wchoice(rng, base['heads'])
    style, hexc = head[0], head[1]
    kit = {'nation': nation, 'role': role, 'head': style, 'head_col': hexc, 'web': base['web'], 'pack_col': base['pack'], 'straps': base['straps'], 'legs': base['legs']}
    gun = _wchoice(rng, base['guns'])[0]
    import os as _os
    if _os.environ.get('GUN_FORCE') in GUN_KINDS:      # chỉ để thử nghiệm: ép một loại súng
        gun = _os.environ['GUN_FORCE']
    pack = _wchoice(rng, base['packs'])[0]
    if role == 'officer':
        style = 'peaked' if era != 'vietnam' or nation not in ('vn',) else 'pith'
        kit.update(head=style, head_col=hexc or base['pack'], pack='none')
        gun = rng.choice(('carbine', 'smg_stick', 'smg_side')) if era == 'ww2' else 'm16' if nation != 'vn' else 'ak'
        if nation == 'de':
            gun = 'smg_fold'
        elif nation == 'su':
            gun = 'smg_drum'
        pack = 'none'
    elif role == 'medic':
        pack = 'medic'
        gun = 'carbine' if era == 'ww2' else 'm16' if nation != 'vn' else 'ak'
        kit['straps'] = 'h'
    kit.update(gun=gun, pack=pack)
    if style in ('ushanka',) or ((weather or '').lower().find('snow') >= 0 or (weather or '').lower().find('winter') >= 0) and nation in ('su', 'fi') and style in ('ssh40', 'sidecap', 'stahl'):
        kit['head'] = 'ushanka'
        kit['head_col'] = '6B5B4A'
    return kit


def skin_detail(objs):
    """Bớt da nhựa / búp bê khi quay cận mặt: lỗ chân lông đủ lớn để thấy ở 720p (gốc 2500 → quá mịn, nhỏ hơn một điểm ảnh), tán xạ dưới da mạnh hơn (da hồng ở rìa bóng, không xám),
    bỏ lớp bóng nhựa (clearcoat) và nhám hơn. Mọi giá trị chỉ là cổng của nhóm shader da MakeHuman có sẵn, không đổi hình học. Dùng chung cho mọi thân người."""
    done = 0
    for o in objs:
        if o is None or o.type != 'MESH':
            continue
        for sl in o.material_slots:
            m = sl.material
            if not m or not m.use_nodes or '.'.join(m.name.split('.')[:2]) not in ('Human.body', 'Human.ears'):
                continue
            for n in m.node_tree.nodes:
                if n.type == 'GROUP' and 'Pore scale' in n.inputs:
                    for k, v in (('Pore scale', 320.), ('Pore strength', .85), ('Pore detail', 4.), ('Clearcoat', .0), ('Roughness', .62),
                                 ('SSS strength', .55), ('SSS radius scale', .24)):
                        if k in n.inputs:
                            n.inputs[k].default_value = v
                    done += 1
    return done


def skin_tint(objs, skin):
    """Pha màu da theo trường «skin»: nhóm shader của thân người có cổng colorMixIn / colorMixInStrength (áp cho da và tai, không đổi môi, móng)."""
    spec = SKIN_TONE.get(skin)
    if not spec:
        return
    col, k = spec
    lin = _lin(col)
    done = 0
    for o in objs:
        if o is None or o.type != 'MESH':
            continue
        for sl in o.material_slots:
            m = sl.material
            if not m or not m.use_nodes or '.'.join(m.name.split('.')[:2]) not in ('Human.body', 'Human.ears'):
                continue
            for n in m.node_tree.nodes:
                if n.type == 'GROUP' and 'colorMixIn' in n.inputs:
                    n.inputs['colorMixIn'].default_value = (*lin, 1.)
                    n.inputs['colorMixInStrength'].default_value = k
                    done += 1
    return done


def head_fit(body):
    """Độ lệch mũ cho từng thân người: người cao thấp, đầu lệch tâm khác nhau (mũ chuẩn dựng theo h01: đỉnh đầu 1.698, tâm y -0.058)."""
    vs = [v.co for v in body.data.vertices if v.co.z > 1.35]
    top = max(v.z for v in vs if True)
    ys = [v.y for v in vs if v.z > top - .09 and abs(v.x) < .09]
    return top - 1.698, (min(ys) + max(ys)) / 2 + .058 if ys else 0.


def gear_attach(rig, kit, rng, k, fit, hat_col_default=''):
    """Dựng và gắn mũ (trừ mũ M1 dùng mẫu có sẵn), thắt lưng, dây đeo, ba lô lên xương. k = tỉ lệ chiều cao thân, fit = (dz, dy) của đầu. Trả về danh sách object."""
    out = []
    web = jitter(kit['web'], rng, .05)
    leather = jitter(kit['web'], rng, .05)
    pack_col = jitter(kit['pack_col'], rng, .08)
    m_web = gmat('web', web, .8, 0., (90, .06))
    m_pouch = gmat('pouch', jitter(kit['pack_col'], rng, .06), .85, 0., (90, .06))
    m_metal = gmat('fitting', '5A5648', .45, .8)
    m_cover = gmat('canteen', jitter(kit['pack_col'], rng, .08), .85, 0., (80, .05))
    if kit['head'] != 'm1_asset':
        hc = kit['head_col'] or kit['pack_col']
        bm = hat_mesh(kit['head'], rng, hc, '3A2E22')
        bmesh.ops.translate(bm, vec=(0., fit[1], fit[0]), verts=list(bm.verts))
        o = _finish(bm, 'hat', [gmat('hat', jitter(hc, rng, .06), .72, 0., (70, .06)), gmat('hatband', '3A2E22', .7)])
        md = o.modifiers.new('sub', 'SUBSURF')
        md.levels = 1
        md.render_levels = 2
        _bone_attach(o, rig, 'mixamorig:Head')
        out.append(o)
    bm = belt_kit(rng, web, leather, '5A5648', kit['role'], kit['nation'], '')
    _zscale(bm, k)
    o = _finish(bm, 'belt', [m_web, m_pouch, m_metal, m_cover])
    _bone_attach(o, rig, 'mixamorig:Hips')
    out.append(o)
    if kit['role'] == 'officer':
        bm = officer_chest(rng)
        _zscale(bm, k)
        o = _finish(bm, 'officer_kit', [m_web, gmat('binocular', '1E1F20', .5, .1, (80, .03)), m_metal])
        _bone_attach(o, rig, 'mixamorig:Spine2')
        out.append(o)
    elif kit['straps'] and kit['role'] != 'medic':
        bm = straps(rng, kit['straps'])
        _zscale(bm, k)
        o = _finish(bm, 'straps', [m_web, m_pouch])
        _bone_attach(o, rig, 'mixamorig:Spine2')
        out.append(o)
    if kit['pack'] and kit['pack'] != 'none':
        bm = pack_mesh(kit['pack'], rng, k)
        _zscale(bm, k)
        red = kit['pack'] == 'medic'
        mats = [gmat('pack', pack_col if not red else 'D8D4C4', .85, 0., (90, .07)), m_web, gmat('packroll' + ('r' if red else ''), jitter('C0301F' if red else kit['pack_col'], rng, .1), .9, 0., (70, .06)), m_metal]
        o = _finish(bm, 'pack_' + kit['pack'], mats)
        _bone_attach(o, rig, 'mixamorig:Spine2' if kit['pack'] != 'bread' else 'mixamorig:Hips')
        out.append(o)
    if kit['legs']:
        for side in ('Right', 'Left'):
            b = rig.data.bones.get('mixamorig:%sLeg' % side)
            if b is None:
                continue
            bm = bmesh.new()
            h, t = b.head_local.copy(), b.tail_local.copy()
            d = t - h
            if kit['legs'] == 'gaiter':
                _cyl(bm, h + d * .50, t + d * .02, .062, 14, 0, r2=.056)
            else:
                for i in range(7):
                    u = .36 + i * .095
                    _cyl(bm, h + d * u, h + d * (u + .075), .060 - .0016 * i, 12, 0)
            o = _finish(bm, 'legwear' + side, [gmat('legs', jitter(kit['pack_col'], rng, .07), .9, 0., (90, .08))])
            _bone_attach(o, rig, 'mixamorig:%sLeg' % side)
            out.append(o)
    return out


def helmet_tint(o, hexcol):
    """Mũ M1 có sẵn dùng ảnh xám nhạt: nhân thêm màu quân phục (ô-liu cho Mỹ và các nước dùng M1) và chút lệch riêng từng mũ."""
    c = [min(1., v * 1.9) for v in _lin(hexcol)]
    for sl in o.material_slots:
        m = sl.material
        if not m or not m.use_nodes:
            continue
        nt = m.node_tree
        pb = next((n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED'), None)
        if pb is None or not pb.inputs['Base Color'].links:
            continue
        lk = pb.inputs['Base Color'].links[0]
        mx = nt.nodes.new('ShaderNodeMixRGB')
        mx.blend_type = 'MULTIPLY'
        mx.inputs['Fac'].default_value = 1.
        mx.inputs['Color2'].default_value = (*c, 1.)
        nt.links.new(lk.from_socket, mx.inputs['Color1'])
        nt.links.new(mx.outputs['Color'], pb.inputs['Base Color'])


# ================================================================================================ THỜI CỔ ĐẠI / TRUNG ĐẠI / HƯ CẤU
# Mỗi phe có «phong cách» riêng (La Mã, Hy Lạp, Bắc Âu, hiệp sĩ, sa mạc, phương Đông): mũ, giáp, khiên, vũ khí, áo choàng khác nhau, không còn súng và mũ thép hiện đại.
_hat_mesh_modern = hat_mesh


def hat_mesh(style, rng, main, accent, seam=None):
    if style not in ('corinthian', 'galea', 'nasal', 'kettle', 'greathelm', 'coif', 'turban', 'conical', 'hood', 'phrygian'):
        return _hat_mesh_modern(style, rng, main, accent, seam)
    bm = bmesh.new()
    z0, c = HEAD_Z, HEAD_C
    L = lambda prof, **k: _lathe(bm, prof, c=k.pop('c', c), z0=k.pop('z0', z0), **k)
    if style == 'corinthian':       # Hy Lạp: mũ đồng che má, mở phía mặt, mào lông ngựa
        L([(.103, -.006), (.106, .012), (.100, .050), (.082, .088), (.045, .114), (0, .124)], seg=30)
        L([(.104, -.082), (.108, -.046), (.106, -.006)], seg=22, a0=math.radians(62), a1=math.radians(298))
        _obox(bm, (0, c[1] - .108, z0 + .012), (0, c[1] - .113, z0 - .072), .015, .004, 0, up=(1., 0., 0.))
        _rbox(bm, (0, c[1], z0 + .146), .013, .125, .042, 1, .006)
    elif style == 'galea':          # La Mã: mũ có tấm che gáy, che má, gờ trán
        L([(.100, -.008), (.103, .010), (.097, .048), (.078, .086), (.042, .110), (0, .118)], seg=30)
        L([(.100, -.014), (.122, -.048), (.150, -.078)], seg=18, a0=math.radians(95), a1=math.radians(265), c=(c[0], c[1] + .010))
        L([(.103, .008), (.108, .022)], seg=14, a0=math.radians(-55), a1=math.radians(55), mat=1)
        for sx in (-1, 1):
            _obox(bm, (sx * .096, c[1] - .010, z0 - .004), (sx * .101, c[1] - .060, z0 - .068), .030, .004, 0, up=(1., 0., 0.))
        if rng.random() < .35:
            _rbox(bm, (0, c[1], z0 + .150), .108, .014, .046, 1, .006)
    elif style == 'nasal':          # Norman / Bắc Âu: mũ nón có thanh che mũi
        L([(.103, -.012), (.100, .026), (.082, .072), (.052, .108), (.020, .134), (0, .146)], seg=28)
        L([(.105, -.010), (.108, .004)], seg=28, mat=1)
        _obox(bm, (0, c[1] - .104, z0 + .036), (0, c[1] - .112, z0 - .060), .013, .004, 0, up=(1., 0., 0.))
    elif style == 'kettle':         # mũ sắt vành rộng
        L([(.205, -.020), (.206, -.012), (.142, .010), (.106, .030), (.098, .066), (.062, .104), (.026, .120), (0, .123)], seg=34, sy=1.10)
    elif style == 'greathelm':      # mũ trụ (bucket helm) có khe mắt
        L([(.114, -.100), (.118, -.060), (.117, .030), (.110, .092), (.090, .121), (.050, .134), (0, .137)], seg=26)
        _obox(bm, (-.072, c[1] - .122, z0 + .000), (.072, c[1] - .122, z0 + .000), .011, .004, 1, up=(0., 1., 0.))
        _obox(bm, (0, c[1] - .121, z0 + .010), (0, c[1] - .121, z0 - .070), .011, .004, 1, up=(1., 0., 0.))
        for i in range(5):
            _blob(bm, (.020 + i * .012, c[1] - .119, z0 - .040 - (i % 2) * .012), .004, .004, .004, 1, seg=5, rings=4)
    elif style == 'coif':           # mũ lưới sắt trùm đầu và cổ + mũ vải
        L([(.101, -.020), (.113, -.070), (.145, -.130), (.170, -.160)], seg=28, sy=1.16)
        L([(.103, -.004), (.102, .030), (.086, .074), (.050, .104), (0, .112)], seg=26, mat=1)
    elif style == 'turban':         # khăn quấn đầu
        L([(.104, -.016), (.120, .008), (.122, .040), (.108, .076), (.070, .102), (.026, .114), (0, .118)], seg=30, sy=1.12)
        for k in range(3):
            L([(.116 + k * .002, .002 + k * .028), (.126, .014 + k * .028), (.118, .028 + k * .028)], seg=30, sy=1.12, mat=1)
    elif style == 'conical':        # mũ chóp nhọn viền lông (phương Đông / thảo nguyên)
        L([(.100, -.010), (.104, .020), (.084, .070), (.044, .118), (.014, .158), (0, .182)], seg=28)
        L([(.107, -.022), (.115, -.002), (.108, .020)], seg=28, mat=1)
        _cyl(bm, (c[0], c[1], z0 + .176), (c[0], c[1], z0 + .214), .005, 6, 1)
    elif style == 'hood':           # mũ trùm vải
        L([(.108, -.075), (.112, -.020), (.108, .030), (.082, .076), (.044, .104), (.016, .118), (0, .136)], seg=26, sy=1.18)
    elif style == 'phrygian':       # mũ mềm đuôi cong
        L([(.100, -.006), (.102, .030), (.086, .066), (.060, .092), (.044, .118), (.052, .144), (.062, .160)], seg=24, sy=1.1)
    return bm


def armor_mesh(style, rng, k=1.):
    """Giáp / áo ngoài quanh thân. Trả về bmesh: index 0 chính, 1 phụ (viền / đinh tán), 2 da. Toạ độ khung xương lúc nghỉ."""
    bm = bmesh.new()
    c = (0., -.02)
    LT = lambda prof, **kw: _lathe(bm, prof, seg=kw.pop('seg', 26), c=kw.pop('c', c), z0=0., sx=1., sy=kw.pop('sy', .76), **kw)
    if style in ('surcoat', 'gambeson'):
        LT([(.236, .70), (.222, .78), (.190, .96), (.178, 1.04), (.192, 1.18), (.205, 1.30), (.200, 1.40), (.150, 1.450)], seg=28)
        LT([(.180, 1.032), (.184, 1.060)], mat=2)
        if style == 'gambeson':
            for i in range(5):
                z = 1.10 + i * .07
                LT([(.196 + .004 * (i % 2), z), (.204, z + .012)], seg=28, mat=1)
    elif style == 'mail':
        LT([(.228, .76), (.214, .84), (.188, .98), (.176, 1.04), (.190, 1.18), (.203, 1.30), (.198, 1.41), (.150, 1.452)], seg=28)
        LT([(.226, .742), (.230, .766)], seg=28, mat=1)
        for sx in (-1, 1):                                          # ống tay lưới ngắn
            _blob(bm, (sx * .218, -.01, 1.37), .066, .074, .078, 0, seg=10, rings=7)
    elif style == 'lorica':         # La Mã: các dải giáp chồng nhau + giáp vai + dải da quanh hông
        for i in range(7):
            z = 1.40 - i * .052
            LT([(.186 + i * .0016, z - .014), (.192 + i * .0016, z + .004), (.186 + i * .0016, z + .026)], seg=28)
        for sx in (-1, 1):
            _blob(bm, (sx * .180, -.01, 1.455), .085, .075, .030, 0, seg=12, rings=7)
            _blob(bm, (sx * .205, -.01, 1.425), .075, .068, .026, 0, seg=12, rings=7)
        LT([(.178, 1.03), (.182, 1.06)], mat=2)
        for i in range(16):
            a = 2 * math.pi * (i + .5) / 16
            _obox(bm, (c[0] + math.sin(a) * .188, c[1] - math.cos(a) * .188 * .76, 1.02), (c[0] + math.sin(a) * .205, c[1] - math.cos(a) * .205 * .76, .84), .020, .004, 2, up=(0., 0., 1.))
    elif style == 'linothorax':     # Hy Lạp: áo giáp vải dày + dải pteruges quanh hông và vai
        LT([(.196, 1.00), (.178, 1.06), (.194, 1.20), (.205, 1.32), (.198, 1.40), (.150, 1.450)], seg=28)
        LT([(.180, 1.06), (.184, 1.085)], mat=1)
        for i in range(16):
            a = 2 * math.pi * (i + .5) / 16
            _obox(bm, (c[0] + math.sin(a) * .190, c[1] - math.cos(a) * .190 * .76, 1.02), (c[0] + math.sin(a) * .212, c[1] - math.cos(a) * .212 * .76, .80), .021, .004, 2, up=(0., 0., 1.))
        for sx in (-1, 1):
            for i in range(4):
                _obox(bm, (sx * (.150 + i * .022), -.01, 1.440), (sx * (.176 + i * .030), -.01, 1.352), .018, .004, 2, up=(0., 1., 0.))
    elif style == 'lamellar':       # phương Đông: giáp vảy
        LT([(.226, .78), (.188, .98), (.178, 1.04), (.193, 1.18), (.205, 1.30), (.200, 1.40), (.150, 1.450)], seg=28)
        for i in range(8):
            z = 1.38 - i * .066
            LT([(.196 + .002 * i, z), (.204 + .002 * i, z + .012)], seg=30, mat=1)
        for sx in (-1, 1):
            _blob(bm, (sx * .214, -.01, 1.40), .080, .080, .046, 1, seg=10, rings=6)
    else:                           # 'tunic': chỉ có áo dài thắt lưng
        LT([(.215, .78), (.185, .98), (.176, 1.04), (.186, 1.16), (.150, 1.450)], seg=26)
    if abs(k - 1.) > 1e-3:
        for v in bm.verts:
            v.co.z *= k
    return bm


def cloak_mesh(rng, k=1.):
    bm = bmesh.new()
    _lathe(bm, [(.118, 1.448), (.176, 1.40), (.230, 1.20), (.272, .96), (.300, .78)], seg=22, c=(0., .010), z0=0., sx=1., sy=.95, a0=math.radians(80), a1=math.radians(280))
    _lathe(bm, [(.118, 1.448), (.130, 1.458)], seg=22, c=(0., .010), z0=0., sx=1., sy=.95, mat=1)
    for v in bm.verts:
        v.co.z *= k
    return bm


def shield_mesh(style, rng, R=.36):
    """Khiên dựng trong toạ độ cục bộ: mặt khiên nằm trên mặt phẳng XY, hướng ra ngoài là +Z, tâm ở gốc."""
    bm = bmesh.new()
    if style in ('round', 'buckler', 'hoplon'):
        _lathe(bm, [(R, -.012), (R, .010), (R * .70, .014), (R * .22, .020), (0, .020)], seg=30, c=(0., 0.), z0=0., sx=1., sy=1., mat=0)
        _lathe(bm, [(R * 1.012, -.014), (R * 1.012, .014)], seg=30, c=(0., 0.), z0=0., sx=1., sy=1., mat=1)
        _lathe(bm, [(R * .20, .016), (R * .17, .052), (R * .07, .066), (0, .068)], seg=14, c=(0., 0.), z0=0., sx=1., sy=1., mat=1)
        if style != 'buckler':
            for i in range(8):
                a = 2 * math.pi * i / 8
                _blob(bm, (math.cos(a) * R * .88, math.sin(a) * R * .88, .016), .012, .012, .008, 1, seg=6, rings=4)
    elif style in ('kite', 'heater'):
        n = 14
        pts = []
        for i in range(n + 1):
            u = i / n
            if style == 'kite':
                x = R * .62 * math.sin(math.pi * u) ** .85
                y = R * (1.25 - 2.55 * u)
            else:
                x = R * .90 * (1 - u ** 2.2) if u > .3 else R * .90
                y = R * (.78 - 1.8 * u)
            pts.append((x, y))
        top = [(R * (.62 if style == 'kite' else .90), R * (1.25 if style == 'kite' else .78))]
        verts_f, verts_b = [], []
        outline = [(-x, y) for x, y in pts] + [(x, y) for x, y in reversed(pts)]
        outline = [(x, y) for i, (x, y) in enumerate(outline) if i == 0 or (abs(x - outline[i - 1][0]) + abs(y - outline[i - 1][1]) > 1e-4)]
        cz = lambda x, y: .028 * (1 - (x / (R * .9)) ** 2)
        vf = [bm.verts.new((x, y, cz(x, y) + .008)) for x, y in outline]
        vb = [bm.verts.new((x, y, cz(x, y) - .008)) for x, y in outline]
        ctr = bm.verts.new((0, 0, .034))
        ctrb = bm.verts.new((0, 0, -.004))
        m = len(outline)
        for i in range(m):
            j = (i + 1) % m
            f = bm.faces.new((vf[i], vf[j], ctr))
            f.material_index = 0
            f = bm.faces.new((vb[j], vb[i], ctrb))
            f.material_index = 0
            f = bm.faces.new((vf[j], vf[i], vb[i], vb[j]))
            f.material_index = 1
        _blob(bm, (0, R * .1, .040), R * .09, R * .09, .022, 1, seg=10, rings=6)
        _obox(bm, (0, R * .9, .040), (0, -R * .9, .040), .030, .006, 1, up=(1., 0., 0.))
    elif style == 'scutum':         # La Mã: khiên chữ nhật cong
        w, h = R * .86, R * 1.30
        nx, ny = 8, 6
        g = []
        for j in range(ny + 1):
            row = []
            for i in range(nx + 1):
                x = -w + 2 * w * i / nx
                y = -h + 2 * h * j / ny
                row.append(bm.verts.new((x, y, .075 * (1 - (x / w) ** 2) - .075)))
            g.append(row)
        for j in range(ny):
            for i in range(nx):
                f = bm.faces.new((g[j][i], g[j][i + 1], g[j + 1][i + 1], g[j + 1][i]))
                f.material_index = 0
        _blob(bm, (0, 0, .004), R * .13, R * .13, .026, 1, seg=10, rings=6)
        for sy_ in (-1, 1):
            _obox(bm, (-w, sy_ * h, -.002), (w, sy_ * h, -.002), .012, .008, 1, up=(0., 0., 1.))
        _obox(bm, (0, h, .0), (0, -h, .0), .014, .008, 1, up=(1., 0., 0.))
    return bm


def sword_mesh(rng, long=False):
    """Kiếm đeo hông trái: vỏ bằng da, chuôi và cán kim loại. Chỉ số vật liệu: 0 vỏ da, 1 kim loại."""
    bm = bmesh.new()
    L_ = .92 if long else .72
    hip = Vector((.205, .005, 1.000))
    tip = Vector((.240, .150, 1.000 - L_ * .93))
    _cyl(bm, hip - (tip - hip).normalized() * .0, tip, .021, 8, 0, r2=.012)
    d = (tip - hip).normalized()
    _cyl(bm, hip - d * .10, hip, .014, 8, 1)
    _rbox(bm, tuple(hip + d * .005), .075, .012, .012, 1, .003)
    _blob(bm, tuple(hip - d * .105), .021, .021, .021, 1, seg=8, rings=6)
    return bm


def _arm_mesh(kind, rng, col):
    """Vũ khí cầm tay thay cho súng: gốc tại tay phải, +Y là hướng mũi. Chỉ số vật liệu: 0 cán gỗ, 1 kim loại, 2 vải / da. Trả về (bmesh, chiều dài đến mũi)."""
    bm = bmesh.new()
    if kind in ('spear', 'pike'):
        t0, t1 = (-.55, 1.55) if kind == 'spear' else (-.9, 2.35)
        _cyl(bm, (0, t0, 0), (0, t1, 0), .0135, 8, 0)
        _blob(bm, (0, t1 + .10, 0), .030, .115, .0075, 1, seg=10, rings=7)
        _cyl(bm, (0, t1 - .03, 0), (0, t1 + .035, 0), .020, 8, 1)
        _rbox(bm, (0, t1 - .18, 0), .006, .13, .032, 2, .002) if kind == 'spear' and rng.random() < .55 else None
        _cyl(bm, (0, t0, 0), (0, t0 + .08, 0), .016, 8, 1)
        tip = t1 + .22
    elif kind == 'halberd':
        _cyl(bm, (0, -.55, 0), (0, 1.52, 0), .016, 8, 0)
        _rbox(bm, (.060, 1.36, 0), .060, .010, .095, 1, .004)
        _cyl(bm, (0, 1.50, 0), (0, 1.74, 0), .011, 6, 1, r2=.002)
        _cyl(bm, (0, 1.30, 0), (-.09, 1.38, 0), .010, 6, 1, r2=.004)
        tip = 1.74
    elif kind == 'axe':
        _cyl(bm, (0, -.40, 0), (0, 1.00, 0), .017, 8, 0)
        _blob(bm, (.090, .94, 0), .095, .016, .115, 1, seg=12, rings=8)
        _cyl(bm, (0, .90, 0), (0, 1.04, 0), .026, 8, 1)
        tip = 1.06
    elif kind == 'crossbow':
        _rbox(bm, (0, .12, 0), .020, .30, .030, 0, .008)
        _rbox(bm, (0, .22, .040), .008, .20, .014, 1, .003)
        for sx in (-1, 1):
            _cyl(bm, (sx * .01, .40, .018), (sx * .22, .34, .018), .010, 7, 0, r2=.006)
            _cyl(bm, (sx * .22, .34, .018), (sx * .30, .26, .018), .006, 6, 0, r2=.004)
            _cyl(bm, (sx * .30, .26, .018), (sx * .0, -.04, .018), .0022, 4, 2)
        _cyl(bm, (0, .0, .045), (0, .50, .045), .007, 6, 1, r2=.003)
        tip = .50
    elif kind == 'staff':
        _cyl(bm, (0, -.5, 0), (0, 1.15, 0), .016, 8, 0)
        _blob(bm, (0, 1.17, 0), .026, .026, .026, 1, seg=8, rings=6)
        tip = 1.2
    else:
        _cyl(bm, (0, -.5, 0), (0, 1.3, 0), .014, 8, 0)
        tip = 1.3
    return bm, tip


_ARM_MAT = {'spear': ('6A4A2A', '9AA0A4'), 'pike': ('6A4A2A', '9AA0A4'), 'halberd': ('5A3E22', '9AA0A4'), 'axe': ('5A3E22', '8A8E92'), 'crossbow': ('5A3E22', '8A8E92'), 'staff': ('6A4A2A', 'B09A58')}


def build_arm(kind, rng, col='8A2F2F', pole=False):
    """Vũ khí cho tay cầm súng (pole=False) hoặc cột cắm thẳng đứng khi đứng nghiêm (pole=True, gốc ở tay, trục +Z)."""
    bm, tip = _arm_mesh(kind, rng, col)
    if pole:
        bmesh.ops.rotate(bm, verts=list(bm.verts), cent=(0, 0, 0), matrix=Matrix.Rotation(math.radians(90), 3, 'X'))
    wd, mt = _ARM_MAT.get(kind, _ARM_MAT['spear'])
    o = _finish(bm, 'arm_' + kind, [gmat('arm_wood', jitter(wd, rng, .1), .65, 0., (50, .07)), gmat('arm_metal', mt, .38, .9), gmat('arm_cloth', col, .8)])
    o['muzzle'] = tip
    return o


# phong cách từng phe
_ANC_STYLES = ('roman', 'greek', 'norse', 'knight', 'desert', 'eastern')
_ANC_KEYS = (
    ('roman', ('roman', 'rome', 'legion', 'latin', 'carthag', 'punic', 'etrusc', 'empire', 'imperial', 'caesar', 'byzant')),
    ('greek', ('greek', 'hellen', 'spart', 'athen', 'mycen', 'troy', 'trojan', 'macedon', 'thebes', 'corinth', 'argos', 'ithaca')),
    ('desert', ('persia', 'parth', 'sassan', 'achaemen', 'arab', 'saracen', 'ottoman', 'turk', 'egypt', 'mamluk', 'moor', 'saladin', 'caliph', 'sultan', 'babylon', 'assyria', 'hittite', 'nubia')),
    ('norse', ('norse', 'viking', 'dane', 'danish', 'saxon', 'anglo', 'nord', 'norway', 'swed', 'goth', 'germani', 'barbar', 'celt', 'gaul', 'pict', 'rus', 'frisian')),
    ('eastern', ('han', 'qin', 'tang', 'ming', 'song', 'mongol', 'khan', 'horde', 'jurchen', 'samurai', 'shogun', 'japan', 'korea', 'china', 'chinese', 'dynasty', 'viet', 'khmer', 'steppe', 'tartar')),
    ('knight', ('knight', 'crusad', 'norman', 'english', 'france', 'french', 'templar', 'kingdom', 'king', 'duke', 'castle', 'holy', 'order', 'teuton', 'polish', 'lithuan', 'burgund', 'scot', 'welsh', 'saint', 'lion', 'rose', 'house of', 'realm')),
)


def ancient_style(name, idx, seed):
    nm = (name or '').lower()
    for st, keys in _ANC_KEYS:
        if any(k in nm for k in keys):
            return st
    base = seed % len(_ANC_STYLES)
    return _ANC_STYLES[(base + idx * 3) % len(_ANC_STYLES)]


_ANC_KIT = {
    'roman': {'heads': [('galea', '9AA0A4', 4), ('galea', 'A88B4A', 3)], 'armor': [('lorica', 5), ('mail', 3), ('surcoat', 1)], 'shield': [('scutum', 6), ('round', 1)], 'arms': [('spear', 6), ('pike', 1), ('crossbow', 1)], 'sword': 1., 'cloak': .3, 'leg': 'bare'},
    'greek': {'heads': [('corinthian', 'B08A44', 5), ('corinthian', 'A07A3A', 2)], 'armor': [('linothorax', 6), ('surcoat', 2)], 'shield': [('hoplon', 7)], 'arms': [('spear', 4), ('pike', 3)], 'sword': .8, 'cloak': .5, 'leg': 'bare'},
    'norse': {'heads': [('nasal', '8C9094', 4), ('hood', '6B5A3E', 1), ('coif', '8A8E92', 2), ('nasal', '70767A', 2)], 'armor': [('mail', 4), ('gambeson', 4), ('surcoat', 1)], 'shield': [('round', 7)], 'arms': [('axe', 3), ('spear', 4)], 'sword': .9, 'cloak': .6, 'leg': 'wrap'},
    'knight': {'heads': [('nasal', '8C9094', 2), ('kettle', '7C8084', 3), ('greathelm', '8A8E92', 1), ('coif', '8A8E92', 3)], 'armor': [('mail', 4), ('surcoat', 5), ('gambeson', 1)], 'shield': [('kite', 4), ('heater', 3)], 'arms': [('spear', 3), ('halberd', 2), ('crossbow', 2), ('pike', 1)], 'sword': 1., 'cloak': .35, 'leg': 'hose'},
    'desert': {'heads': [('turban', 'D8D0B8', 4), ('conical', '9AA0A4', 3), ('turban', 'B04A3A', 1)], 'armor': [('mail', 3), ('surcoat', 3), ('lamellar', 2)], 'shield': [('buckler', 4), ('round', 2), ('', 2)], 'arms': [('spear', 4), ('crossbow', 1), ('pike', 1)], 'sword': 1., 'cloak': .3, 'leg': 'wrap'},
    'eastern': {'heads': [('conical', '3A3A3C', 3), ('kettle', '2E2E30', 2), ('conical', '8C5A32', 2)], 'armor': [('lamellar', 6), ('surcoat', 2)], 'shield': [('buckler', 2), ('', 5)], 'arms': [('spear', 3), ('halberd', 2), ('crossbow', 3)], 'sword': 1., 'cloak': .2, 'leg': 'hose'},
}


def make_kit_ancient(name, idx, role, rng, seed):
    style = ancient_style(name, idx, seed)
    base = _ANC_KIT[style]
    head = _wchoice(rng, base['heads'])
    armor = _wchoice(rng, base['armor'])[0]
    shield = _wchoice(rng, base['shield'])[0]
    arm = _wchoice(rng, base['arms'])[0]
    kit = {'ancient': True, 'style': style, 'role': role, 'nation': None, 'head': head[0], 'head_col': head[1], 'armor': armor, 'shield': shield, 'arm': arm,
           'sword': rng.random() < base['sword'], 'cloak': rng.random() < base['cloak'], 'leg': base['leg'], 'pack': 'none', 'gun': 'none', 'web': '5A4A38', 'pack_col': '6A5A40', 'straps': '', 'legs': ''}
    if arm == 'crossbow':
        kit['shield'] = ''
    if role == 'officer':
        kit.update(arm='staff' if rng.random() < .0 else 'spear', cloak=True, sword=True, armor=armor if armor != 'gambeson' else 'surcoat')
        if kit['head'] in ('hood', 'turban', 'coif'):
            kit['head'], kit['head_col'] = {'knight': ('greathelm', '8A8E92'), 'norse': ('nasal', '9AA0A4'), 'desert': ('conical', 'B8A058'), 'eastern': ('conical', 'A03A2A')}.get(style, ('galea', 'A88B4A'))
        kit['shield'] = '' if rng.random() < .5 else kit['shield']
    elif role == 'medic':
        kit.update(arm='staff', shield='', pack='medic', sword=False, head='hood' if style != 'desert' else 'turban', head_col='7A6A4C' if style != 'desert' else 'D8D0B8', armor='tunic')
    return kit


def ancient_attach(rig, kit, rng, k, fit, tunic='8A4A3A', trim='D8C890'):
    """Dựng và gắn giáp, mũ, khiên, kiếm, áo choàng lên xương cho một người thời cổ đại / trung đại."""
    out = []
    steel = kit['armor'] in ('lorica', 'mail', 'lamellar')
    m_main = {'lorica': gmat('lorica', 'A8AEB2', .38, .9, (120, .08)), 'mail': gmat('mail', '8E959A', .42, .85, (320, .35)), 'lamellar': gmat('lamellar', jitter('4A4038', rng, .08), .5, .4, (140, .12)),
              'linothorax': gmat('lino', jitter('D2C096', rng, .06), .85, 0., (110, .12))}.get(kit['armor'], gmat('tabard', jitter(tunic, rng, .06), .82, 0., (110, .08)))
    m_trim = gmat('trim', jitter(trim, rng, .06), .6, .15)
    m_leather = gmat('leather', jitter('5A4030', rng, .08), .75, 0., (90, .08))
    if kit['head'] != 'bare':
        hc = kit['head_col'] or '8C9094'
        main_col = jitter(hc, rng, .05)
        bm = hat_mesh(kit['head'], rng, main_col, '8A2F2F')
        bmesh.ops.translate(bm, vec=(0., fit[1], fit[0]), verts=list(bm.verts))
        cloth_like = kit['head'] in ('hood', 'turban', 'phrygian')
        mats = [gmat('hat', main_col, .75 if cloth_like else .38, 0. if cloth_like else .85, (110, .06) if cloth_like else None), gmat('hat2', jitter('8A2F2F' if kit['head'] in ('galea', 'corinthian') else (trim if kit['head'] != 'coif' else '6A5A44'), rng, .08), .7, .2)]
        o = _finish(bm, 'hat', mats)
        md = o.modifiers.new('sub', 'SUBSURF')
        md.levels = 1
        md.render_levels = 2
        _bone_attach(o, rig, 'mixamorig:Head')
        out.append(o)
    if kit['armor'] != 'none':
        bm = armor_mesh(kit['armor'], rng, k)
        o = _finish(bm, 'armor', [m_main, m_trim, m_leather])
        _bone_attach(o, rig, 'mixamorig:Spine2')
        out.append(o)
    bm = belt_kit(rng, '5A4030', '5A4030', '8A8E92', 'medic' if kit['role'] == 'medic' else 'soldier', None, '')
    _zscale(bm, k)
    # thắt lưng thời xưa: bỏ bao đạn hiện đại, chỉ giữ dây lưng
    bm.free()
    bm = bmesh.new()
    _lathe(bm, [(1., -.024), (1., .024)], seg=26, c=(.004, -.02), z0=1.03 * k, sx=.206, sy=.152, mat=0)
    _rbox(bm, (.004, -.176, 1.03 * k), .024, .006, .020, 1, .003)
    if rng.random() < .7:
        _rbox(bm, (-.12, -.06, .94 * k), .035, .030, .045, 0, .006)
    o = _finish(bm, 'belt', [m_leather, m_trim])
    _bone_attach(o, rig, 'mixamorig:Hips')
    out.append(o)
    if kit['sword']:
        bm = sword_mesh(rng, long=kit['style'] in ('knight', 'norse') and rng.random() < .4)
        _zscale(bm, k)
        o = _finish(bm, 'sword', [m_leather, gmat('swordmetal', '9AA0A4', .35, .9)])
        _bone_attach(o, rig, 'mixamorig:Hips')
        out.append(o)
    if kit['cloak']:
        bm = cloak_mesh(rng, k)
        o = _finish(bm, 'cloak', [gmat('cloak', jitter(rng.choice((tunic, '6A2A2A', '2A3A5A', '4A5A3A', '5A4A38')), rng, .08), .85, 0., (80, .1)), m_trim])
        _bone_attach(o, rig, 'mixamorig:Spine2')
        out.append(o)
    if kit['pack'] and kit['pack'] != 'none':
        bm = pack_mesh(kit['pack'], rng, k)
        _zscale(bm, k)
        o = _finish(bm, 'pack', [gmat('pack', 'D8D4C4', .85, 0., (90, .07)), m_leather, gmat('packroll', 'C0301F', .9), m_trim])
        _bone_attach(o, rig, 'mixamorig:Spine2')
        out.append(o)
    if kit['shield']:
        # khiên đeo bên hông trái (mặt khiên hướng ra ngoài) hoặc đeo sau lưng: gắn vào thân nên không phụ thuộc tư thế tay
        R = {'hoplon': .40, 'round': .33, 'buckler': .20, 'kite': .30, 'heater': .27, 'scutum': .32}.get(kit['shield'], .3)
        bm = shield_mesh(kit['shield'], rng, R)
        on_back = rng.random() < (.35 if kit['shield'] not in ('buckler',) else .0)
        if on_back:
            u, v, n = Vector((-1, 0, 0)), Vector((0, 0, 1)), Vector((0, 1, 0))
            ctr = Vector((0., .245 if kit['pack'] == 'none' else .30, 1.18 * k))
        else:
            u, v, n = Vector((0, 1, 0)), Vector((0, 0, 1)), Vector((1, 0, 0))
            if kit['shield'] == 'buckler':
                ctr = Vector((.295, -.20, 1.05 * k))
            else:
                ctr = Vector((.300 + R * .10, -.04, (1.16 if kit['shield'] in ('kite', 'heater', 'scutum') else 1.08) * k))
        mat = Matrix(((u.x, v.x, n.x, 0), (u.y, v.y, n.y, 0), (u.z, v.z, n.z, 0), (0, 0, 0, 1)))
        rot = Matrix.Rotation(math.radians(rng.uniform(-12, 12)), 4, 'Y' if not on_back else 'X')
        bmesh.ops.transform(bm, verts=list(bm.verts), matrix=Matrix.Translation(ctr) @ rot @ mat)
        face = jitter(tunic if kit['role'] != 'soldier' or rng.random() < .6 else rng.choice(('6A2A2A', '2A3A5A', '3A5A3A')), rng, .06)
        o = _finish(bm, 'shield', [gmat('shield', face, .7, 0., (70, .08)), gmat('shieldrim', '9A8A58' if kit['shield'] in ('round', 'hoplon') else '7A7E82', .4, .8)])
        _bone_attach(o, rig, 'mixamorig:Spine2')
        out.append(o)
    if kit['leg'] in ('wrap', 'hose'):
        for side in ('Right', 'Left'):
            b = rig.data.bones.get('mixamorig:%sLeg' % side)
            if b is None:
                continue
            bm = bmesh.new()
            h, t = b.head_local.copy(), b.tail_local.copy()
            dd = t - h
            for i in range(8 if kit['leg'] == 'wrap' else 2):
                u = .30 + i * .085
                _cyl(bm, h + dd * u, h + dd * (u + .075), .058 - .0015 * i, 10, 0)
            o = _finish(bm, 'legwrap' + side, [gmat('wrap', jitter('6A5A40' if kit['leg'] == 'wrap' else '4A3A2E', rng, .1), .9, 0., (90, .08))])
            _bone_attach(o, rig, 'mixamorig:%sLeg' % side)
            out.append(o)
    return out
