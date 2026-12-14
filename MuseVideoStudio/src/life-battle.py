"""Chuyển động và giao chiến ở nền các cảnh chiến tranh ngoài trời (sóng nước, tàu chạy, máy bay lượn, bắn nhau, nổ, khói, bụi, gió lay cây).

Nạp sau life-vehicles.py, dùng chung không gian tên (MB, wmat, vehicle, water_mat, S, T, ERA, side_col, _rgb...).
- Mọi thứ động đều là vật dựng sẵn lúc dựng cảnh, rồi battle_update(local, gt, dur) đặt lại vị trí / độ trong / độ ẩn theo thời gian (không dùng mô phỏng nặng).
- Khói, bụi, lửa là các khối cầu mờ dùng chung vài vật liệu; độ trong và màu lấy từ màu của vật (Object Info) nên mỗi khối không cần vật liệu riêng.
- Mọi hàm thời gian là hàm giải tích của t (có thể t < 0) nên khói bám vệt đường đi của tàu / xe / máy bay.
"""
import math, random, os
import numpy as np
import bpy, bmesh
from mathutils import Vector, Matrix, Euler

HAVE_BATTLE = True
BAT = {}
_SHOT_LIGHTS = [0]   # số đèn ánh lửa đầu nòng đã đặt trong cảnh này
_BM = {}          # vật liệu / mesh dùng chung trong một cảnh
VEHS = []         # phương tiện dựng trong cảnh này (để biến thành vật chuyển động)


def _bat_init():
    BAT.clear()
    BAT.update(items=[], sway=[], flags=[], waters=[], wmaps=[], booms=[], lamp=None, wind=Vector((1.3, .45, 0.)), gust=1.,
               dur=8., roll=None, tod='day', era='ww2', place='', scen='', region=None, wk='', cam_roll=0., sc=None)
    _BM.clear()
    VEHS.clear()
    _SHOT_LIGHTS[0] = 0


_bat_init()
_env_reset_b = env_reset


def env_reset():
    _env_reset_b()
    _bat_init()
    _CROWD.clear()          # lính nướng sẵn gắn với dữ liệu Blender của cảnh trước


# ------------------------------------------------------------------------------------------------ tiện ích
def _ss(a, b, x):
    if b == a:
        return 1. if x >= b else 0.
    t = min(1., max(0., (x - a) / (b - a)))
    return t * t * (3. - 2. * t)


def _hz(*a):
    """Số giả ngẫu nhiên xác định trong [0,1) từ các số vào (để khói / tia lửa không giật khi dựng lại khung hình)."""
    h = 0.
    for i, v in enumerate(a):
        h += (v + 1.7 * i + 3.1) * (12.9898 + 7.233 * i)
    return (math.sin(h) * 43758.5453) % 1.0


def _lerp(a, b, t):
    return a + (b - a) * t


def _mix3(a, b, t):
    return (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t)


def _cache(key, fn):
    if key not in _BM:
        _BM[key] = fn()
    return _BM[key]


def _heading(d):
    """Góc yaw để mũi (+Y) hướng theo vectơ d."""
    return math.atan2(-d[0], d[1])


def _dirv(yaw):
    return Vector((-math.sin(yaw), math.cos(yaw), 0.))


# ------------------------------------------------------------------------------------------------ vật liệu động
_PK = {            # loại: (tỉ lệ nhiễu, màu tối, màu sáng, hệ số độ trong, phát sáng)
    'smoke': (2.4, '25221F', '8A857F', .46, 0),
    'dust': (2.8, '8A7556', 'C9B592', .42, 0),
    'dirt': (3.2, '3A2B1E', '7C603F', .85, 0),
    'fire': (3.4, 'FF6A12', 'FFD060', .8, 1),
    'blast': (2.0, '4A0E02', 'FF7418', .95, 1),   # quả cầu lửa vụ nổ: lõi cam, rìa đỏ sẫm cuộn khói
    'spray': (3.0, 'A9BCC5', 'F6FAFB', .5, 0),
    'cloud': (1.4, 'AEB8C4', 'FFFFFF', .5, 0),
    'mud': (3.6, '2E2217', '5E4630', .9, 0),
}


def _pmat(kind):
    def mk():
        sc, dk, lt, ag, em = _PK[kind]
        m = bpy.data.materials.new('bp_' + kind)
        m.use_nodes = True
        nt = m.node_tree
        b = nt.nodes['Principled BSDF']
        N, L = nt.nodes.new, nt.links.new
        oi, tc = N('ShaderNodeObjectInfo'), N('ShaderNodeTexCoord')
        nz = N('ShaderNodeTexNoise')
        nz.inputs['Scale'].default_value = sc
        nz.inputs['Detail'].default_value = 7.
        nz.inputs['Roughness'].default_value = .62
        nz.inputs['Distortion'].default_value = .6
        cx = N('ShaderNodeCombineXYZ')           # mỗi khối khói lấy một vùng nhiễu khác nhau
        for ax, mulv in (('X', 37.1), ('Y', 17.3), ('Z', 23.7)):
            mm = N('ShaderNodeMath')
            mm.operation = 'MULTIPLY'
            mm.inputs[1].default_value = mulv
            L(oi.outputs['Random'], mm.inputs[0])
            L(mm.outputs[0], cx.inputs[ax])
        va = N('ShaderNodeVectorMath')
        va.operation = 'ADD'
        L(tc.outputs['Object'], va.inputs[0])
        L(cx.outputs['Vector'], va.inputs[1])
        L(va.outputs['Vector'], nz.inputs['Vector'])
        lw = N('ShaderNodeLayerWeight')
        lw.inputs['Blend'].default_value = .5
        inv = N('ShaderNodeMath')
        inv.operation = 'SUBTRACT'
        inv.inputs[0].default_value = 1.
        L(lw.outputs['Facing'], inv.inputs[1])
        pw = N('ShaderNodeMath')
        pw.operation = 'POWER'
        pw.inputs[1].default_value = 2.4
        L(inv.outputs[0], pw.inputs[0])
        rp = N('ShaderNodeValToRGB')
        rp.color_ramp.elements[0].position = .30
        rp.color_ramp.elements[1].position = .70
        L(nz.outputs['Fac'], rp.inputs['Fac'])
        bw = N('ShaderNodeRGBToBW')
        L(rp.outputs['Color'], bw.inputs['Color'])
        mu = N('ShaderNodeMath')
        mu.operation = 'MULTIPLY'
        L(pw.outputs[0], mu.inputs[0])
        L(bw.outputs[0], mu.inputs[1])
        g2 = N('ShaderNodeMath')
        g2.operation = 'MULTIPLY'
        g2.inputs[1].default_value = ag
        L(mu.outputs[0], g2.inputs[0])
        al = N('ShaderNodeMath')
        al.operation = 'MULTIPLY'
        L(g2.outputs[0], al.inputs[0])
        L(oi.outputs['Alpha'], al.inputs[1])
        L(al.outputs[0], b.inputs['Alpha'])
        cr = N('ShaderNodeValToRGB')
        cr.color_ramp.elements[0].color = _rgb(dk)
        cr.color_ramp.elements[1].color = _rgb(lt)
        if em:
            L(nz.outputs['Fac'], cr.inputs['Fac'])
        else:                                    # khói / bụi: lõi tối, rìa sáng như khối khói cuồn cuộn bị nắng chiếu
            a1 = N('ShaderNodeMath')
            a1.operation = 'MULTIPLY'
            a1.inputs[1].default_value = .95
            L(nz.outputs['Fac'], a1.inputs[0])
            a2 = N('ShaderNodeMath')
            a2.operation = 'MULTIPLY'
            a2.inputs[1].default_value = .08
            L(lw.outputs['Facing'], a2.inputs[0])
            a3 = N('ShaderNodeMath')
            a3.operation = 'ADD'
            L(a1.outputs[0], a3.inputs[0])
            L(a2.outputs[0], a3.inputs[1])
            L(a3.outputs[0], cr.inputs['Fac'])
        mx = N('ShaderNodeMixRGB')
        mx.blend_type = 'MULTIPLY'
        mx.inputs['Fac'].default_value = 1.
        L(cr.outputs['Color'], mx.inputs['Color1'])
        L(oi.outputs['Color'], mx.inputs['Color2'])
        if em:
            b.inputs['Base Color'].default_value = (0, 0, 0, 1)
            L(mx.outputs['Color'], b.inputs['Emission Color'])
            b.inputs['Emission Strength'].default_value = 7.
            try:          # lửa thật cộng sáng lên nền (như phát sáng + trong suốt), các lưỡi chồng nhau thì lõi chói vàng trắng, rìa cam đỏ
                eo = N('ShaderNodeEmission')
                L(mx.outputs['Color'], eo.inputs['Color'])
                ks = N('ShaderNodeMath')
                ks.operation = 'MULTIPLY'
                ks.inputs[1].default_value = 4.6 if kind == 'fire' else 1.15
                L(al.outputs[0], ks.inputs[0])
                L(ks.outputs[0], eo.inputs['Strength'])
                tr = N('ShaderNodeBsdfTransparent')
                ad = N('ShaderNodeAddShader')
                L(eo.outputs[0], ad.inputs[0])
                L(tr.outputs[0], ad.inputs[1])
                L(ad.outputs[0], nt.nodes['Material Output'].inputs['Surface'])
            except Exception as _e:
                print('FIREMAT_FAIL', _e, flush=True)
        else:
            L(mx.outputs['Color'], b.inputs['Base Color'])
        b.inputs['Roughness'].default_value = 1.
        try:
            m.surface_render_method = 'BLENDED'
        except Exception:
            pass
        return m
    return _cache(('pm', kind), mk)


def _blast_mat():
    """Quả cầu lửa vụ nổ: khối đặc, lõi vàng cam rực, rìa cuộn khói đen bồ hóng (không phải sương hồng trong suốt).
    Màu vật (o.color) điều khiển theo thời gian: R,G,B = độ nóng, A = độ đặc."""
    def mk():
        m = bpy.data.materials.new('b_blast')
        m.use_nodes = True
        nt = m.node_tree
        nt.nodes.clear()
        N, L = nt.nodes.new, nt.links.new
        out = N('ShaderNodeOutputMaterial')
        oi, tc = N('ShaderNodeObjectInfo'), N('ShaderNodeTexCoord')
        cx = N('ShaderNodeCombineXYZ')
        for ax, mulv in (('X', 37.1), ('Y', 17.3), ('Z', 23.7)):
            mm = N('ShaderNodeMath')
            mm.operation = 'MULTIPLY'
            mm.inputs[1].default_value = mulv
            L(oi.outputs['Random'], mm.inputs[0])
            L(mm.outputs[0], cx.inputs[ax])
        va = N('ShaderNodeVectorMath')
        va.operation = 'ADD'
        L(tc.outputs['Object'], va.inputs[0])
        L(cx.outputs['Vector'], va.inputs[1])
        nz = N('ShaderNodeTexNoise')
        nz.inputs['Scale'].default_value = 2.3
        nz.inputs['Detail'].default_value = 8.
        nz.inputs['Roughness'].default_value = .66
        nz.inputs['Distortion'].default_value = .9
        L(va.outputs['Vector'], nz.inputs['Vector'])
        lw = N('ShaderNodeLayerWeight')
        lw.inputs['Blend'].default_value = .5
        inv = N('ShaderNodeMath')
        inv.operation = 'SUBTRACT'
        inv.inputs[0].default_value = 1.
        L(lw.outputs['Facing'], inv.inputs[1])
        body = N('ShaderNodeMath')          # đặc ở giữa, mép gồ ghề theo nhiễu
        body.operation = 'MULTIPLY'
        L(nz.outputs['Fac'], body.inputs[0])
        L(inv.outputs[0], body.inputs[1])
        am = N('ShaderNodeMapRange')
        am.inputs['From Min'].default_value = .24
        am.inputs['From Max'].default_value = .40
        L(body.outputs[0], am.inputs['Value'])
        al = N('ShaderNodeMath')
        al.operation = 'MULTIPLY'
        L(am.outputs['Result'], al.inputs[0])
        L(oi.outputs['Alpha'], al.inputs[1])
        heat = N('ShaderNodeSeparateColor')
        L(oi.outputs['Color'], heat.inputs['Color'])
        hb = N('ShaderNodeMath')            # vùng nóng = nhiễu cao ở lõi, co lại khi quả cầu nguội (R của màu vật)
        hb.operation = 'MULTIPLY'
        L(body.outputs[0], hb.inputs[0])
        L(heat.outputs['Red'], hb.inputs[1])
        hr = N('ShaderNodeMapRange')
        hr.inputs['From Min'].default_value = .22
        hr.inputs['From Max'].default_value = .5
        L(hb.outputs[0], hr.inputs['Value'])
        ramp = N('ShaderNodeValToRGB')
        e = ramp.color_ramp.elements
        e[0].position, e[0].color = 0., (.30, .035, .005, 1)
        e[1].position, e[1].color = 1., (1., .50, .08, 1)
        mid = e.new(.55)
        mid.color = (.85, .13, .015, 1)
        L(hr.outputs['Result'], ramp.inputs['Fac'])
        em = N('ShaderNodeEmission')
        L(ramp.outputs['Color'], em.inputs['Color'])
        es = N('ShaderNodeMath')
        es.operation = 'MULTIPLY'
        es.inputs[1].default_value = 9.
        L(hr.outputs['Result'], es.inputs[0])
        L(es.outputs[0], em.inputs['Strength'])
        soot = N('ShaderNodeBsdfDiffuse')   # rìa khói bồ hóng: sẫm, nhận ánh sáng
        soot.inputs['Color'].default_value = (.035, .03, .026, 1)
        ad = N('ShaderNodeAddShader')
        L(soot.outputs[0], ad.inputs[0])
        L(em.outputs[0], ad.inputs[1])
        tr = N('ShaderNodeBsdfTransparent')
        mx = N('ShaderNodeMixShader')
        L(al.outputs[0], mx.inputs['Fac'])
        L(tr.outputs[0], mx.inputs[1])
        L(ad.outputs[0], mx.inputs[2])
        L(mx.outputs[0], out.inputs['Surface'])
        try:
            m.surface_render_method = 'BLENDED'
        except Exception:
            pass
        return m
    return _cache(('mat', 'blast'), mk)


def _emat(name, strength):
    """Vật liệu phát sáng đơn giản; màu lấy từ màu của vật."""
    def mk():
        m = bpy.data.materials.new('be_' + name)
        m.use_nodes = True
        nt = m.node_tree
        b = nt.nodes['Principled BSDF']
        oi = nt.nodes.new('ShaderNodeObjectInfo')
        b.inputs['Base Color'].default_value = (0, 0, 0, 1)
        nt.links.new(oi.outputs['Color'], b.inputs['Emission Color'])
        b.inputs['Emission Strength'].default_value = strength
        lw = nt.nodes.new('ShaderNodeLayerWeight')       # rìa mờ dần: chớp sáng là quầng sáng mềm, không phải khối đặc
        lw.inputs['Blend'].default_value = .5
        inv = nt.nodes.new('ShaderNodeMath')
        inv.operation = 'SUBTRACT'
        inv.inputs[0].default_value = 1.
        nt.links.new(lw.outputs['Facing'], inv.inputs[1])
        pw = nt.nodes.new('ShaderNodeMath')
        pw.operation = 'POWER'
        pw.inputs[1].default_value = 2.6
        nt.links.new(inv.outputs[0], pw.inputs[0])
        nt.links.new(pw.outputs[0], b.inputs['Alpha'])
        try:
            m.surface_render_method = 'BLENDED'
        except Exception:
            pass
        return m
    return _cache(('em', name), mk)


def _ico(kind, sub=2):
    def mk():
        bm = bmesh.new()
        bmesh.ops.create_icosphere(bm, subdivisions=sub, radius=1.)
        me = bpy.data.meshes.new('pf_' + kind)
        bm.to_mesh(me)
        bm.free()
        for p in me.polygons:
            p.use_smooth = True
        me.materials.append(_blast_mat() if kind == 'blast' else _pmat(kind) if kind in _PK else _emat(kind, 4.2 if kind == 'flash' else 12.))
        return me
    return _cache(('mesh', kind), mk)


def _puff(kind, rng=None):
    r = rng or random
    o = bpy.data.objects.new('Puff', _ico(kind))
    S.collection.objects.link(o)
    o.visible_shadow = False
    o.hide_render = True
    o.color = (1, 1, 1, 0)
    if kind == 'fire':          # lưỡi lửa: giữ trục đứng, kéo dài lên trên (không phải sương cam)
        o.rotation_euler = (0., 0., r.uniform(0, 6.28))
        o['sq'] = (r.uniform(.7, .95), r.uniform(.7, .95), r.uniform(1.7, 2.3))
        return o
    o.rotation_euler = (r.uniform(0, 6.28), r.uniform(0, 6.28), r.uniform(0, 6.28))
    o['sq'] = (r.uniform(.85, 1.2), r.uniform(.85, 1.2), r.uniform(.7, 1.0))
    if kind == 'blast':           # khối lửa méo, không tròn đều như quả bóng
        o['sq'] = (r.uniform(.7, 1.3), r.uniform(.7, 1.3), r.uniform(.65, 1.2))
    return o


def _chunk_mesh(i):
    """Mảnh đất / đá văng ra khi nổ: khối méo không đều, đục (không phải khói)."""
    def mk():
        rr = random.Random(77 + i)
        bm = bmesh.new()
        bmesh.ops.create_icosphere(bm, subdivisions=1, radius=1.)
        for v in bm.verts:
            v.co = v.co * rr.uniform(.55, 1.25)
        bmesh.ops.scale(bm, vec=(1., rr.uniform(.6, .9), rr.uniform(.45, .75)), verts=bm.verts)
        me = bpy.data.meshes.new('chunk%d' % i)
        bm.to_mesh(me)
        bm.free()
        def mm():
            m = bpy.data.materials.new('b_chunk')
            m.use_nodes = True
            b = m.node_tree.nodes['Principled BSDF']
            b.inputs['Base Color'].default_value = (.075, .055, .035, 1)
            b.inputs['Roughness'].default_value = 1.
            return m
        me.materials.append(_cache(('mat', 'chunk'), mm))
        return me
    return _cache(('mesh', 'chunk', i), mk)


def _scorch_obj(rng, pos, r):
    """Vết đất cháy xém, bị xới ở chỗ nổ: đĩa sẫm rìa loang (nhiễu), hiện ra lúc nổ rồi ở lại."""
    def mk():
        m = bpy.data.materials.new('b_scorch')
        m.use_nodes = True
        nt = m.node_tree
        b = nt.nodes['Principled BSDF']
        N, L = nt.nodes.new, nt.links.new
        tc, nz, oi = N('ShaderNodeTexCoord'), N('ShaderNodeTexNoise'), N('ShaderNodeObjectInfo')
        nz.inputs['Scale'].default_value = 3.5
        nz.inputs['Detail'].default_value = 6.
        L(tc.outputs['Object'], nz.inputs['Vector'])
        ln = N('ShaderNodeVectorMath')
        ln.operation = 'LENGTH'
        L(tc.outputs['Object'], ln.inputs[0])
        sub = N('ShaderNodeMath')
        sub.operation = 'SUBTRACT'
        L(nz.outputs['Fac'], sub.inputs[0])
        L(ln.outputs['Value'], sub.inputs[1])
        rp = N('ShaderNodeMapRange')
        rp.inputs['From Min'].default_value = -.42
        rp.inputs['From Max'].default_value = -.2
        L(sub.outputs[0], rp.inputs['Value'])
        al = N('ShaderNodeMath')
        al.operation = 'MULTIPLY'
        L(rp.outputs['Result'], al.inputs[0])
        L(oi.outputs['Alpha'], al.inputs[1])
        L(al.outputs[0], b.inputs['Alpha'])
        b.inputs['Base Color'].default_value = (.035, .028, .02, 1)
        b.inputs['Roughness'].default_value = 1.
        try:
            m.surface_render_method = 'BLENDED'
        except Exception:
            pass
        return m
    def mesh():
        bm = bmesh.new()
        bmesh.ops.create_circle(bm, cap_ends=True, segments=24, radius=1.)
        me = bpy.data.meshes.new('scorch')
        bm.to_mesh(me)
        bm.free()
        me.materials.append(_cache(('mat', 'scorch'), mk))
        return me
    o = bpy.data.objects.new('Scorch', _cache(('mesh', 'scorch'), mesh))
    S.collection.objects.link(o)
    o.visible_shadow = False
    o.hide_render = True
    o.location = (pos[0], pos[1], pos[2] + .03)
    o.rotation_euler = (0, 0, rng.uniform(0, 6.28))
    o.scale = (r, r * rng.uniform(.75, 1.), 1.)
    o.color = (1, 1, 1, 0)
    return o


def _put(o, pos, r, a, tint=(1., 1., 1.)):
    if a < .012 or r <= 0.:
        o.hide_render = True
        return
    sq = o['sq']
    o.hide_render = False
    o.location = pos
    o.scale = (r * sq[0], r * sq[1], r * sq[2])
    o.color = (tint[0], tint[1], tint[2], min(1., a))


def _additive(nt, strength_socket_from):
    """Ánh sáng cộng thêm (như lửa thật phát sáng trên nền), không phủ màu đục lên cảnh."""
    out = nt.nodes['Material Output']
    for n in list(nt.nodes):
        if n.type == 'BSDF_PRINCIPLED':
            nt.nodes.remove(n)
    em = nt.nodes.new('ShaderNodeEmission')
    tr = nt.nodes.new('ShaderNodeBsdfTransparent')
    ad = nt.nodes.new('ShaderNodeAddShader')
    nt.links.new(strength_socket_from, em.inputs['Strength'])
    nt.links.new(tr.outputs[0], ad.inputs[0])
    nt.links.new(em.outputs[0], ad.inputs[1])
    nt.links.new(ad.outputs[0], out.inputs['Surface'])
    return em


def _flash_mat(halo=False):
    """Lửa đầu nòng: giữa mỗi tia nóng trắng vàng, ra rìa chuyển cam đậm rồi tan; rìa bị nhiễu xé lởm chởm như khí cháy.
    Ánh sáng cộng lên nền (không phải miếng dán đục). halo=True: quầng sáng mờ toả quanh chớp lửa."""
    def mk():
        m = bpy.data.materials.new('be_muzzle_halo' if halo else 'be_muzzle')
        m.use_nodes = True
        nt = m.node_tree
        oi = nt.nodes.new('ShaderNodeObjectInfo')
        lw = nt.nodes.new('ShaderNodeLayerWeight')
        lw.inputs['Blend'].default_value = .5 if halo else .35
        fac = nt.nodes.new('ShaderNodeMath')
        fac.operation = 'SUBTRACT'
        fac.inputs[0].default_value = 1.
        nt.links.new(lw.outputs['Facing'], fac.inputs[1])        # 1 ở giữa, 0 ở rìa
        if halo:
            pw = nt.nodes.new('ShaderNodeMath')
            pw.operation = 'POWER'
            pw.inputs[1].default_value = 7.
            nt.links.new(fac.outputs[0], pw.inputs[0])
            st = nt.nodes.new('ShaderNodeMath')
            st.operation = 'MULTIPLY'
            st.inputs[1].default_value = .45
            nt.links.new(pw.outputs[0], st.inputs[0])
            em = _additive(nt, st.outputs[0])
            nt.links.new(oi.outputs['Color'], em.inputs['Color'])
        else:
            hot = nt.nodes.new('ShaderNodeMath')
            hot.operation = 'POWER'
            hot.inputs[1].default_value = 3.
            nt.links.new(fac.outputs[0], hot.inputs[0])
            mix = nt.nodes.new('ShaderNodeMix')
            mix.data_type = 'RGBA'
            nt.links.new(hot.outputs[0], mix.inputs['Factor'])
            nt.links.new(oi.outputs['Color'], mix.inputs['A'])
            mix.inputs['B'].default_value = (1., .82, .38, 1.)
            tc = nt.nodes.new('ShaderNodeTexCoord')
            mp = nt.nodes.new('ShaderNodeMapping')                 # mỗi phát dời nhiễu đi -> rìa lửa đổi hình
            nt.links.new(tc.outputs['Object'], mp.inputs['Vector'])
            rs = nt.nodes.new('ShaderNodeVectorMath')
            rs.operation = 'SCALE'
            nt.links.new(oi.outputs['Random'], rs.inputs['Scale'])
            rs.inputs[0].default_value = (37., 11., 23.)
            nt.links.new(rs.outputs['Vector'], mp.inputs['Location'])
            nz = nt.nodes.new('ShaderNodeTexNoise')
            nz.inputs['Scale'].default_value = 5.
            nz.inputs['Detail'].default_value = 4.
            nz.inputs['Roughness'].default_value = .65
            nt.links.new(mp.outputs['Vector'], nz.inputs['Vector'])
            rag = nt.nodes.new('ShaderNodeMapRange')
            rag.inputs['From Min'].default_value = .36
            rag.inputs['From Max'].default_value = .62
            nt.links.new(nz.outputs['Fac'], rag.inputs['Value'])
            ed = nt.nodes.new('ShaderNodeMath')
            ed.operation = 'POWER'
            ed.inputs[1].default_value = 1.4
            nt.links.new(fac.outputs[0], ed.inputs[0])
            al = nt.nodes.new('ShaderNodeMath')
            al.operation = 'MULTIPLY'
            al.use_clamp = True
            nt.links.new(ed.outputs[0], al.inputs[0])
            nt.links.new(rag.outputs['Result'], al.inputs[1])
            st = nt.nodes.new('ShaderNodeMath')
            st.operation = 'MULTIPLY'
            st.inputs[1].default_value = 2.6
            nt.links.new(al.outputs[0], st.inputs[0])
            em = _additive(nt, st.outputs[0])
            nt.links.new(mix.outputs['Result'], em.inputs['Color'])
        try:
            m.surface_render_method = 'BLENDED'
        except Exception:
            pass
        return m
    return _cache(('mat', 'muzzle', halo), mk)


_STAR_VARIANTS = 4


def _star_mesh(var=0):
    """Chớp nòng: lõi khí cháy + một lưỡi lửa dài phía trước (trục +X) + 3–6 cánh xoè lệch nhau. Có vài dáng khác nhau,
    mỗi phát lấy một dáng, xoay và kéo giãn khác nhau -> không phát nào giống phát nào."""
    def mk():
        import random as _r
        rg = _r.Random(91 + var * 17)
        bm = bmesh.new()
        g = bmesh.ops.create_icosphere(bm, subdivisions=2, radius=.26)
        bmesh.ops.scale(bm, vec=(1.5, 1., 1.), verts=g['verts'])
        bmesh.ops.translate(bm, vec=(.18, 0., 0.), verts=g['verts'])
        spikes = [((1., rg.uniform(-.08, .08), rg.uniform(-.08, .08)), rg.uniform(1.0, 1.5), rg.uniform(.30, .42))]
        n = rg.randint(3, 6)
        a0 = rg.uniform(0., 6.28)
        for j in range(n):
            a = a0 + j * 6.28 / n + rg.uniform(-.4, .4)
            spikes.append(((rg.uniform(.25, .8), math.cos(a), math.sin(a)), rg.uniform(.35, .8), rg.uniform(.16, .27)))
        for d, ln, rad in spikes:
            d = Vector(d).normalized()
            g = bmesh.ops.create_cone(bm, cap_ends=True, segments=8, radius1=rad, radius2=.008, depth=ln)
            q = Vector((0, 0, 1)).rotation_difference(d)
            M = Matrix.Translation(d * (ln * .5 + .1)) @ q.to_matrix().to_4x4()
            bmesh.ops.transform(bm, matrix=M, verts=g['verts'])
        me = bpy.data.meshes.new('muzzle_star%d' % var)
        bm.to_mesh(me)
        bm.free()
        for p_ in me.polygons:
            p_.use_smooth = True
        me.materials.append(_flash_mat())
        return me
    return _cache(('mesh', 'star', var), mk)


def _starobj():
    o = bpy.data.objects.new('MuzzleStar', _star_mesh(0))
    S.collection.objects.link(o)
    o.visible_shadow = False
    o.hide_render = True
    o.color = (1., .32, .05, 1.)
    return o


def _haloobj():
    def mk():
        bm = bmesh.new()
        bmesh.ops.create_icosphere(bm, subdivisions=2, radius=1.)
        me = bpy.data.meshes.new('muzzle_halo')
        bm.to_mesh(me)
        bm.free()
        for p_ in me.polygons:
            p_.use_smooth = True
        me.materials.append(_flash_mat(True))
        return me
    o = bpy.data.objects.new('MuzzleHalo', _cache(('mesh', 'halo'), mk))
    S.collection.objects.link(o)
    o.visible_shadow = False
    o.hide_render = True
    return o


def _shotlight():
    """Ánh lửa hắt lên người bắn và mặt đất trong khoảnh khắc nổ súng (chỉ vài khẩu gần máy quay, cho nhẹ)."""
    if _SHOT_LIGHTS[0] >= 8:
        return None
    _SHOT_LIGHTS[0] += 1
    ld = bpy.data.lights.new('muzzle_light', 'POINT')
    ld.color = (1., .55, .2)
    ld.energy = 0.
    try:
        ld.shadow_soft_size = .05
        ld.use_shadow = False
    except Exception:
        pass
    o = bpy.data.objects.new('MuzzleLight', ld)
    S.collection.objects.link(o)
    return o


def _spark_mesh():
    """Tia lửa: vệt sáng mảnh dài 1 m theo trục +X (vệt mờ chuyển động của mạt kim loại cháy)."""
    def mk():
        bm = bmesh.new()
        g = bmesh.ops.create_cone(bm, cap_ends=True, segments=5, radius1=.5, radius2=.12, depth=1.)
        bmesh.ops.transform(bm, matrix=Matrix.Translation((-.5, 0, 0)) @ Matrix.Rotation(math.pi / 2, 4, 'Y'), verts=g['verts'])
        me = bpy.data.meshes.new('spark')
        bm.to_mesh(me)
        bm.free()
        me.materials.append(_emat('spark', 7.))
        return me
    return _cache(('mesh', 'spark'), mk)


def _sparkobj():
    o = bpy.data.objects.new('Spark', _spark_mesh())
    S.collection.objects.link(o)
    o.visible_shadow = False
    o.hide_render = True
    o.color = (1., .4, .08, 1.)
    return o


class _ShotFX:
    """Một phát súng thật: chớp nòng hình sao đổi dáng mỗi phát (chỉ 1–2 khung), tia lửa văng ra rơi theo trọng lực rồi tắt,
    khói thuốc súng xám bốc lên trôi theo gió sau mỗi loạt. Không phải một đốm sáng bật tắt."""
    NS, NK = 5, 3

    def __init__(s, size, tag):
        s.size, s.tag = size, tag
        s.star = _starobj()
        s.halo = _haloobj()
        s.light = _shotlight()
        s.sp = [_sparkobj() for _ in range(s.NS * 2)]
        s.sm = [_puff('smoke') for _ in range(s.NK)]
        s.pos = {}

    def draw(s, t, shots, pf, dirf, dur=.05):
        k = s.size
        live = [(i, t0) for i, t0 in shots if -1e-6 <= t - t0 < 1.6]
        on = [(i, t0) for i, t0 in live if t - t0 < dur]
        for i, t0 in live:                          # nhớ vị trí nòng lúc bắn để tia lửa / khói không chạy theo người
            if i not in s.pos:
                s.pos[i] = (Vector(pf(t0) if t - t0 > .02 else pf(t)), Vector(dirf(t0)))
        if on:
            i, t0 = on[-1]
            p, d = s.pos[i]
            o = s.star
            o.hide_render = False
            o.location = p
            a, b, c = _hz(i, s.tag), _hz(i + 3, s.tag), _hz(i + 7, s.tag)
            kk = k * (.6 + .7 * a) * (1. - .5 * (t - t0) / dur)
            o.scale = (kk * (.7 + .9 * b), kk * (.75 + .5 * c), kk * (.75 + .5 * a))
            o.rotation_euler = (b * 6.28, -math.asin(max(-1., min(1., d.z))), math.atan2(d.y, d.x))
            o.data = _star_mesh(int(_hz(i + 13, s.tag) * _STAR_VARIANTS) % _STAR_VARIANTS)
            o.color = (1., .42 + .12 * c, .04 + .04 * b, 1.)
            h = s.halo
            h.hide_render = False
            h.location = p + d * kk * .5
            h.scale = (kk * 1.5,) * 3
            h.color = (1., .52 + .1 * c, .12, 1.)
            if s.light:
                s.light.location = p + d * .3
                s.light.data.energy = 900. * k * k * (1. - .6 * (t - t0) / dur) * (.7 + .6 * a)
        else:
            s.star.hide_render = True
            s.halo.hide_render = True
            if s.light:
                s.light.data.energy = 0.
        j = 0
        for i, t0 in reversed(live[-2:]):           # tia lửa của hai phát gần nhất
            p, d = s.pos[i]
            u = t - t0
            for m in range(s.NS):
                if j >= len(s.sp):
                    break
                o = s.sp[j]
                j += 1
                life = .07 + .2 * _hz(i, m, s.tag)
                if u > life or _hz(i, m + 11, s.tag) < .25:
                    o.hide_render = True
                    continue
                sp = (7. + 12. * _hz(i, m + 5, s.tag)) * (.6 + .6 * min(2., k))
                v = (d * (.8 + .4 * _hz(m, i)) + Vector(((_hz(i, m, 1) - .5) * .38, (_hz(i, m, 2) - .5) * .38, (_hz(i, m, 3) - .3) * .3))).normalized() * sp
                q = p + v * u
                q.z -= 4.9 * u * u
                v.z -= 9.8 * u
                ln = max(.03, min(.28, v.length * .011)) * (1. - u / life * .5) * (.7 + .5 * min(2., k))
                o.hide_render = False
                o.location = q
                o.rotation_euler = (0., -math.asin(max(-1., min(1., v.normalized().z))), math.atan2(v.y, v.x))
                o.scale = (ln, .012 * (1. + k * .3), .012 * (1. + k * .3))
                f = 1. - u / life
                o.color = (1., .22 + .3 * f, .03 + .1 * f * f, 1.)
        for o in s.sp[j:]:
            o.hide_render = True
        w = BAT.get('wind') or Vector((1., .3, 0.))
        for n, o in enumerate(s.sm):               # khói thuốc súng: mỗi phát thứ ba để lại một làn khói mỏng
            cand = [(i, t0) for i, t0 in live if i % s.NK == n]
            if not cand:
                o.hide_render = True
                continue
            i, t0 = cand[-1]
            p, d = s.pos[i]
            u = t - t0
            if u > 1.5:
                o.hide_render = True
                continue
            pos = p + d * (.25 + .6 * min(1., u * 3.)) * (.5 + k) + Vector((w.x * .35 * u, w.y * .35 * u, .45 * u))
            _put(o, pos, (.09 + .5 * u) * (.5 + k), .32 * (1. - u / 1.5) ** 1.3 * min(1., u * 12.), (.75, .74, .72))


def _flashobj():
    o = bpy.data.objects.new('Flash', _ico('flash', 3))
    S.collection.objects.link(o)
    o.visible_shadow = False
    o.hide_render = True
    o.color = (1., .78, .38, 1.)
    return o


def _tracer_mesh():
    def mk():
        bm = bmesh.new()
        bmesh.ops.create_cone(bm, cap_ends=True, segments=8, radius1=.026, radius2=.026, depth=1.)
        bmesh.ops.rotate(bm, verts=bm.verts, matrix=Matrix.Rotation(math.pi / 2, 3, 'X'))
        me = bpy.data.meshes.new('tracer')
        bm.to_mesh(me)
        bm.free()
        for p_ in me.polygons:
            p_.use_smooth = True
        me.materials.append(_emat('tracer', 16.))
        return me
    return _cache(('mesh', 'tracer'), mk)


def _tracerobj():
    o = bpy.data.objects.new('Tracer', _tracer_mesh())
    S.collection.objects.link(o)
    o.visible_shadow = False
    o.hide_render = True
    o.color = (1., .72, .30, 1.)
    return o


def _add(it):
    BAT['items'].append(it)
    return it


# ------------------------------------------------------------------------------------------------ cột khói / lửa / bụi bám nguồn chuyển động
class Plume:
    """Chuỗi khối mờ sinh ra tại nguồn src(t) rồi trôi theo gió, nở dần và nhạt dần. Nguồn chuyển động thì vệt kéo dài phía sau."""

    def __init__(s, rng, kind, src, n=14, life=5., r0=.5, r1=2.6, rise=1.6, wind=None, density=.8, tint=(1., 1., 1.), t_on=-1e9, t_off=1e9, spread=.4, fire=False, fade_in=.10, dark=.82):
        s.rng, s.kind, s.src = rng, kind, src
        s.dark = dark
        if fire:                # ngọn lửa gọn và nhiều, bốc nhanh, thay vì ít khối to chồng thành sương
            r0, r1, rise, n = r0 * .55, r1 * .5, rise * 1.3, int(n * 1.9)
        s.n, s.life = n, life
        s.r0, s.r1, s.rise, s.density, s.tint = r0, r1, rise, density, tint
        s.t_on, s.t_off, s.spread, s.fire, s.fade_in = t_on, t_off, spread, fire, fade_in
        s.wind = wind if wind is not None else BAT['wind']
        s.p = [_puff(kind, rng) for _ in range(n)]
        s.tag = rng.random() * 50.
        _add(s)

    def update(s, t):
        W = s.wind
        for i, o in enumerate(s.p):
            ph = t / s.life + i / s.n
            cyc = math.floor(ph)
            age = ph - cyc
            tb = t - age * s.life
            if tb < s.t_on or tb > s.t_off:
                o.hide_render = True
                continue
            b = s.src(tb)
            j = (_hz(i, cyc, s.tag) - .5, _hz(i + 9, cyc, s.tag) - .5, _hz(i + 5, cyc, s.tag) - .5)
            a_ = age * s.life
            if s.fire:      # lưỡi lửa: chập chờn nhanh, thu hẹp dần lên ngọn, gió chỉ nghiêng nhẹ
                fl = 1. + 3. * age
                wob = math.sin(t * 7.3 + i * 1.7 + s.tag) * age * s.spread * 1.4 + math.sin(t * 17. + i * 3.1) * age * s.spread * .5
                wob2 = math.cos(t * 6.1 + i * 2.3 + s.tag) * age * s.spread * 1.1
                lean = .25
            else:
                fl = 1 + 6 * age
                wob = math.sin(t * .8 + i * 1.7 + s.tag) * age * s.spread * 2.2          # cột khói uốn lượn, không thẳng như ống
                wob2 = math.cos(t * .65 + i * 2.3 + s.tag) * age * s.spread * 1.6
                lean = 1.
            pos = (b[0] + W[0] * a_ * (.5 + age) * lean + j[0] * s.spread * fl * (1. - .55 * age if s.fire else 1.) + wob, b[1] + W[1] * a_ * (.5 + age) * lean + j[1] * s.spread * fl * (1. - .55 * age if s.fire else 1.) + wob2, b[2] + s.rise * a_ + j[2] * s.spread * .5)
            r = _lerp(s.r0, s.r1, age ** .65)
            if s.kind in ('smoke', 'dust'):          # khối khói to nhỏ khác nhau, mờ đậm khác nhau: mép cột khói gồ ghề, không đều như xếp chồng
                r *= .55 + .95 * _hz(i + 31, cyc, s.tag)
            a = s.density * _ss(0., s.fade_in, age) * (1. - age) ** (1.25 if s.kind not in ('smoke', 'dust') else 1.7)
            if s.kind in ('smoke', 'dust'):
                a *= .45 + .55 * _hz(i + 57, cyc, s.tag)
            if s.fire:
                tint = _mix3((1., .95, .6), (.55, .12, .03), min(1., age * 1.4))
            elif s.kind == 'smoke' and s.dark < .8:          # khói đen: đặc và đen ở gốc, xám dần rồi nhạt hẳn khi lên cao
                k_ = min(1., age * 1.25) ** .85
                c_ = _lerp(s.dark, .52 + .5 * s.dark, k_)      # khói đen chỉ nhạt tới xám đậm, không trắng
                tint = (c_, c_, c_ * 1.03)
            else:
                tint = s.tint
            _put(o, pos, r, a, tint)


def still(p):
    return lambda t: p


# ------------------------------------------------------------------------------------------------ nổ / chớp / tia
class Boom:
    """Một vụ nổ (loại: dirt đất bắn tung, fire quả cầu lửa, air nổ cao (cao xạ), water cột nước, small nhỏ). Tất cả là hàm của t - t0."""

    def __init__(s, rng, kind, pos, t0, size=1.0, smoke=True):
        s.rng, s.kind, s.pos, s.t0, s.size = rng, kind, Vector(pos), t0, size
        s.parts = []
        S_ = size
        rp = lambda a, b: rng.uniform(a, b)
        s.flash = _flashobj()
        s.fr = {'dirt': 2.2, 'fire': 4.0, 'air': 2.6, 'water': 1.2, 'small': 1.1}.get(kind, 2.) * S_
        if kind in ('dirt', 'fire', 'small'):
            nb = {'fire': 14, 'dirt': 9, 'small': 4}[kind]
            for i in range(nb):        # quả cầu lửa: nhiều khối tròn bùng nhanh rồi tắt, cuộn lên thành khói đen
                s.parts.append(('fire', _puff('blast', rng), rp(0, .07), rp(.35, .65) * (1.5 if kind == 'fire' else 1.), (rp(-1, 1) * s.fr * .35, rp(-1, 1) * s.fr * .35, rp(.1, .9) * s.fr * .5), (rp(-1, 1) * 1.6, rp(-1, 1) * 1.6, rp(1.5, 5.) * S_), .2 * S_, s.fr * rp(.4, .8), .95))
                s.parts.append(('ksmoke', _puff('smoke', rng), rp(.04, .22), rp(3.5, 6.), (rp(-1, 1) * s.fr * .3, rp(-1, 1) * s.fr * .3, rp(.3, 1.) * s.fr * .5), (BAT['wind'][0] * .5 + rp(-.4, .4), BAT['wind'][1] * .5 + rp(-.4, .4), rp(1.4, 3.) * S_), .5 * S_, s.fr * rp(1.1, 1.8), .8))
            for i in range({'fire': 8, 'dirt': 16, 'small': 6}[kind]):     # mảnh đất đá văng theo đường đạn đạo, rơi xuống nằm lại
                a_ = rp(0, 6.28)
                sp = rp(3., 11.) * S_ ** .5
                o_ = bpy.data.objects.new('Chunk', _chunk_mesh(i % 6))
                S.collection.objects.link(o_)
                o_.hide_render = True
                o_['sq'] = (1., 1., 1.)
                o_['spin'] = (rp(-14, 14), rp(-14, 14), rp(-14, 14))
                s.parts.append(('chunk', o_, rp(0, .05), 9., (rp(-.3, .3) * S_, rp(-.3, .3) * S_, .2), (math.cos(a_) * sp, math.sin(a_) * sp, rp(5., 15.) * S_ ** .5), rp(.05, .16) * S_ ** .5, 0., 1.))
            for i in range(7 if kind != 'small' else 3):        # cột đất bắn lên
                v = (rp(-4., 4.) * S_, rp(-4., 4.) * S_, rp(7., 17.) * S_)
                s.parts.append(('dirt', _puff('dirt' if kind != 'fire' else 'smoke', rng), rp(0, .15), rp(1.4, 2.4), (rp(-1, 1) * .6 * S_, rp(-1, 1) * .6 * S_, .2), v, .35 * S_, rp(1.3, 2.3) * S_, .9))
            for i in range(3):                                   # bụi sóng xung kích
                a = rp(0, 6.28)
                s.parts.append(('dust', _puff('dust', rng), rp(0, .1), rp(1.2, 1.8), (0, 0, .5), (math.cos(a) * rp(5., 9.) * S_, math.sin(a) * rp(5., 9.) * S_, rp(.4, 1.2)), .6 * S_, rp(1.6, 2.6) * S_, .7))
        elif kind == 'air':
            for i in range(3):
                s.parts.append(('smoke', _puff('smoke', rng), rp(0, .06), rp(5., 8.), (rp(-1, 1), rp(-1, 1), rp(-1, 1)), (rp(-.5, .5), rp(-.5, .5), rp(-.2, .4)), .5 * S_, rp(2.2, 3.6) * S_, .85))
            s.parts.append(('fire', _puff('fire', rng), 0., .35, (0, 0, 0), (0, 0, 0), .4 * S_, 1.8 * S_, .9))
        elif kind == 'water':
            for i in range(9):
                u = i / 8.
                s.parts.append(('spray', _puff('spray', rng), rp(0, .15) + u * .12, rp(1.6, 2.6), (rp(-1, 1) * .5 * S_, rp(-1, 1) * .5 * S_, .3), (rp(-1.5, 1.5) * S_, rp(-1.5, 1.5) * S_, rp(8., 16.) * S_ * (.6 + .4 * u)), .5 * S_, rp(1.1, 2.0) * S_, .85))
        if smoke and kind in ('dirt', 'fire'):
            for i in range(5):
                s.parts.append(('smoke', _puff('smoke', rng), .35 + i * .22, rp(5.5, 8.), (rp(-1, 1), rp(-1, 1), 1. + i * .4), (BAT['wind'][0] * .6, BAT['wind'][1] * .6, rp(1., 2.2)), .9 * S_, rp(2.6, 4.4) * S_, .55))
        s.end = max(p[2] + p[3] for p in s.parts) if s.parts else 1.
        s.scorch = _scorch_obj(rng, s.pos, s.fr * rp(.6, .85)) if kind in ('dirt', 'fire', 'small') and s.pos[2] < 3. else None
        BAT['booms'].append(s)
        _add(s)

    def shake(s, t):
        a = t - s.t0
        if a < 0 or a > 1.:
            return 0.
        return .1 * min(1., s.size) * math.exp(-a / .25) / (1. + s.pos.length / 35.)

    def glow(s, t):
        a = t - s.t0
        return math.exp(-a / .12) / (1. + s.pos.length / 30.) if 0 <= a < .6 else 0.

    def update(s, t):
        a = t - s.t0
        if s.scorch is not None:          # vết xém ở lại sau vụ nổ
            s.scorch.hide_render = a < 0
            if a >= 0:
                s.scorch.color = (1, 1, 1, min(1., a / .35) * .8)
        if a < 0 or a > s.end:
            for _, o, *_r in s.parts:
                o.hide_render = True
            s.flash.hide_render = True
            return
        fs = s.fr * .42 * (.5 + 1.1 * min(a, .06) / .06) * (1. - _ss(.06, .2, a)) if a < .2 and s.kind in ('air', 'water') else 0.   # nổ dưới đất: không quả cầu sáng, chỉ đèn chớp hắt lên đất
        if fs > .05:
            s.flash.hide_render = False
            s.flash.location = s.pos + Vector((0, 0, s.fr * .35))
            s.flash.scale = (fs, fs, fs)
        else:
            s.flash.hide_render = True
        for kind, o, dl, du, p0, v, r0, r1, al in s.parts:
            u = (a - dl) / du
            if u < 0 or u > 1.:
                o.hide_render = True
                continue
            tt = a - dl
            if kind == 'chunk':           # rơi tự do, chạm đất thì nằm lại (không xoay nữa)
                z = s.pos[2] + p0[2] + v[2] * tt - 4.9 * tt * tt
                tl = (v[2] + math.sqrt(max(0., v[2] * v[2] + 2 * 9.8 * (p0[2] + .02)))) / 9.8
                te = min(tt, tl)
                o.hide_render = False
                o.location = (s.pos[0] + p0[0] + v[0] * te, s.pos[1] + p0[1] + v[1] * te, max(s.pos[2] + .02, z))
                sp_ = o['spin']
                o.rotation_euler = (sp_[0] * te, sp_[1] * te, sp_[2] * te)
                o.scale = (r0, r0, r0)
                continue
            g = 9. if kind in ('dirt', 'spray') else .6
            pos = (s.pos[0] + p0[0] + v[0] * tt, s.pos[1] + p0[1] + v[1] * tt, s.pos[2] + p0[2] + v[2] * tt - .5 * g * tt * tt * (.5 if kind == 'dirt' else 1.))
            if pos[2] < s.pos[2] - .2 and kind in ('dirt', 'spray'):
                pos = (pos[0], pos[1], s.pos[2] - .2)
            r = _lerp(r0, r1, u ** .6)
            av = al * _ss(0., .12, u) * (1. - u) ** (1.5 if kind != 'fire' else 1.0)
            if kind == 'fire':            # độ nóng (R) giảm nhanh: lõi vàng -> cam -> chỉ còn khói bồ hóng; độ đặc giữ lâu hơn
                h_ = max(0., 1. - u * 1.25) ** 1.3
                tint = (h_, h_, h_)
                av = al * _ss(0., .05, u) * (1. - u) ** .8
            elif kind == 'ksmoke':        # khói đen bốc lên từ quả cầu lửa, nhạt dần thành xám
                c_ = _lerp(.16, .5, u ** .7)
                tint = (c_, c_ * .97, c_ * .94)
            else:
                tint = (1., 1., 1.)
            _put(o, pos, r, av, tint)


class Tracer:
    """Đạn vạch sáng bay thẳng từ a đến b, mỗi viên bắt đầu ở thời điểm t0 (danh sách)."""

    def __init__(s, shots, speed=95., length=4., color=(1., .66, .25), arc=0.):
        s.shots, s.speed, s.length, s.arc = shots, speed, length, arc
        s.objs = [(_tracerobj(), i) for i in range(len(shots))]
        for o, _ in s.objs:
            o.color = (*color, 1.)
        _add(s)

    def update(s, t):
        for o, i in s.objs:
            t0, a, b = s.shots[i]
            d = Vector(b) - Vector(a)
            L = d.length
            if L < .1:
                o.hide_render = True
                continue
            dur = L / s.speed
            u = (t - t0) / dur
            if u < 0 or u > 1.:
                o.hide_render = True
                continue
            dn = d / L
            p = Vector(a) + d * u
            if s.arc:
                p.z += s.arc * 4 * u * (1 - u) * L / 100.
            o.hide_render = False
            o.location = p
            o.rotation_euler = dn.to_track_quat('Y', 'Z').to_euler()
            o.scale = (1., s.length, 1.)


class Muzzle:
    """Chớp nòng: nhiều nguồn, mỗi nguồn có lịch bắn (danh sách thời điểm), vị trí lấy từ hàm pos(t), hướng nòng tùy chọn."""

    def __init__(s, shooters, size=.55):
        s.sh = [(x[0], sorted(x[1]), x[2], x[3] if len(x) > 3 else None) for x in shooters]   # [(pos_fn, [times], dur[, dir_fn])]
        s.size = size
        s.fx = [_ShotFX(size * .55, n * 7.3 + 1.) for n in range(len(shooters))]
        _add(s)

    def update(s, t):
        for n, (fx, (pf, times, dur, df)) in enumerate(zip(s.fx, s.sh)):
            shots = [(i, t0) for i, t0 in enumerate(times) if t0 <= t + 1e-6 and t - t0 < 1.6]
            dirf = df or (lambda t_, n=n: Vector((_hz(n, 3) - .5, _hz(n, 5) - .5, .35 + _hz(n, 9))).normalized())
            fx.draw(t, shots, pf, dirf, max(.035, dur))


class Mover:
    """Vật chuyển động: fn(t) -> (vị trí, yaw, pitch, roll)."""

    def __init__(s, obj, fn, t_end=None):
        s.o, s.fn, s.t_end = obj, fn, t_end
        _add(s)

    def update(s, t):
        if s.t_end is not None and t > s.t_end:
            s.o.hide_render = True
            return
        p, yaw, pit, rol = s.fn(t)
        s.o.location = p
        s.o.rotation_euler = (Matrix.Rotation(yaw, 3, 'Z') @ Matrix.Rotation(pit, 3, 'X') @ Matrix.Rotation(rol, 3, 'Y')).to_euler()


def straight(p0, yaw, speed, bob=0., rol=0., pit=0., ph=0., z_amp=0., turn=0.):
    """Đường đi thẳng (có thể uốn nhẹ) theo hướng yaw, tốc độ speed; bob = nhấp nhô, rol/pit = lắc."""
    p0 = Vector(p0)

    def fn(t):
        y_ = yaw + turn * t
        d = _dirv(y_)
        z = p0.z + z_amp * math.sin(.8 * t + ph)
        p = Vector((p0.x + d.x * speed * t, p0.y + d.y * speed * t, z))
        return p, y_, pit * math.sin(.9 * t + ph * 1.3) + bob, rol * math.sin(.62 * t + ph)
    return fn


def _veh_muzzle(o):
    """Điểm mũi nòng (đỉnh xa nhất theo +Y) của một phương tiện, tọa độ cục bộ."""
    vs = [v.co for v in o.data.vertices]
    ymax = max(v.y for v in vs)
    tip = [v for v in vs if v.y > ymax - .08]
    return Vector((sum(v.x for v in tip) / len(tip), ymax, sum(v.z for v in tip) / len(tip)))


def _world_of(o_fn, local):
    """Hàm vị trí thế giới của điểm cục bộ gắn với vật chuyển động theo fn."""
    def f(t):
        p, yaw, pit, rol = o_fn(t)
        M = Matrix.Translation(p) @ (Matrix.Rotation(yaw, 4, 'Z') @ Matrix.Rotation(pit, 4, 'X') @ Matrix.Rotation(rol, 4, 'Y'))
        return M @ Vector(local)
    return f


# ------------------------------------------------------------------------------------------------ vải cờ, gió lay cây cỏ
class Sway:
    def __init__(s, objs, amp=.012, f=.35):
        s.items = [(o, o.rotation_euler.x, o.rotation_euler.y, _hz(o.location.x, o.location.y) * 6.28) for o in objs]
        s.amp, s.f = amp, f
        _add(s)

    def update(s, t):
        gu = BAT['gust']
        wx, wy = BAT['wind'][0], BAT['wind'][1]
        for o, rx, ry, ph in s.items:
            g = 1. + .5 * math.sin(t * .4 + ph * .3)
            w = s.amp * gu * g
            a = math.sin(t * s.f * 6.28 + ph) * w + w * .9
            b = math.sin(t * s.f * 6.28 * 1.37 + ph * 1.9) * w * .5
            o.rotation_euler.x = rx + (-wy * a * .35 + b) * 1.0
            o.rotation_euler.y = ry + (wx * a * .35 - b * .5)


class FlagWave:
    def __init__(s, obj):
        s.o = obj
        n = len(obj.data.vertices)
        co = np.empty(n * 3, dtype=np.float32)
        obj.data.vertices.foreach_get('co', co)
        s.co0 = co.reshape(-1, 3).copy()
        x = s.co0[:, 0]
        w = max(1e-3, float(x.max() - x.min()))
        s.u = (x - x.min()) / w
        s.w = w
        s.ph = _hz(obj.location.x, obj.location.y) * 6.28
        _add(s)

    def update(s, t):
        k = BAT['gust'] * (.7 + .3 * math.sin(t * .5 + s.ph))
        amp = s.w * .09 * k
        co = s.co0.copy()
        wv = np.sin(s.u * 6.1 - t * 6.2 + s.ph) * s.u ** .7 * amp + np.sin(s.u * 11.3 - t * 9.1) * s.u * amp * .25
        co[:, 1] += wv.astype(np.float32)
        co[:, 2] += (np.sin(s.u * 5. - t * 5. + s.ph) * s.u * amp * .35).astype(np.float32)
        s.o.data.vertices.foreach_set('co', co.reshape(-1))
        s.o.data.update()


def _collect_sway():
    """Sau khi dựng cảnh: gom cây / bụi / dừa / tre để lay theo gió, cờ để bay."""
    trees, shrubs, flags = [], [], []
    for o in S.collection.objects:
        if o.type != 'MESH':
            continue
        nm = o.name
        if nm.startswith('Flag.cloth'):
            flags.append(o)
        elif nm.startswith(('Trunk', 'Foliage')):
            trees.append(o)
        elif nm.startswith(('Bush', 'Palm', 'Bamboo', 'Fern', 'Shrub', 'Reed')):
            shrubs.append(o)
    if trees:
        Sway(trees, amp=.010, f=.30)
    if shrubs:
        Sway(shrubs, amp=.020, f=.55)
    for f in flags[:24]:
        FlagWave(f)


# ================================================================================================ NƯỚC CHUYỂN ĐỘNG + VÙNG BIỂN
SEA_REGIONS = {
    # tên: màu sâu, màu nông, độ nhám, biên độ sóng (m), bước sóng nền (m), ngưỡng bọt, bầu trời u ám?, sóng ngắn?
    'ocean':    dict(deep='0B3350', shallow='2C7388', rough=.05, amp=.55, wl=46., foam=.60, over=False, chop=.7, label='đại dương'),
    'atlantic': dict(deep='1F3038', shallow='4C6870', rough=.07, amp=.95, wl=70., foam=.48, over=True, chop=1.0, label='Đại Tây Dương xám'),
    'tropical': dict(deep='0A5E7C', shallow='38C2C0', rough=.04, amp=.30, wl=30., foam=.72, over=False, chop=.5, label='biển nhiệt đới'),
    'arctic':   dict(deep='15262F', shallow='3F5A66', rough=.06, amp=.50, wl=52., foam=.62, over=True, chop=.6, label='biển Bắc cực'),
    'storm':    dict(deep='0A1A22', shallow='2E464F', rough=.09, amp=1.5, wl=80., foam=.34, over=True, chop=1.3, label='biển bão'),
    'harbor':   dict(deep='243B40', shallow='4C6A68', rough=.07, amp=.20, wl=24., foam=.80, over=False, chop=.5, label='cảng'),
    'delta':    dict(deep='4A3F2C', shallow='7A6641', rough=.10, amp=.12, wl=14., foam=.9, over=False, chop=.3, label='sông / cửa sông'),
    'med':      dict(deep='0A4A78', shallow='2FA0B8', rough=.04, amp=.40, wl=36., foam=.68, over=False, chop=.6, label='Địa Trung Hải'),
    'fjord':    dict(deep='1A2C33', shallow='486068', rough=.06, amp=.30, wl=26., foam=.74, over=True, chop=.5, label='vịnh Bắc Âu'),
}


def pick_region(rng, era, var, place='sea'):
    if place == 'river':
        return 'delta'
    if era == 'vietnam':
        return ('delta', 'tropical', 'ocean')[var % 3] if place == 'sea' else 'tropical'
    if era == 'ww2':
        return ('atlantic', 'ocean', 'arctic', 'storm', 'harbor', 'tropical')[(var + rng.randrange(6)) % 6]
    if era == 'ancient':
        return ('med', 'fjord', 'ocean', 'storm')[(var + rng.randrange(4)) % 4]
    return ('ocean', 'tropical', 'storm', 'fjord')[(var + rng.randrange(4)) % 4]


def _baxis(a, b, c0, c1, step, grow=.10, maxstep=70.):
    """Tọa độ lưới: đều bước ở [c0,c1], thưa dần ra hai phía đến a và b."""
    pts = []
    v = c0
    st = step
    while v > a:
        v -= st
        pts.append(v)
        st = min(st * (1 + grow), maxstep)
    pts = pts[::-1]
    n = int(math.ceil((c1 - c0) / step))
    pts += [c0 + i * (c1 - c0) / n for i in range(n + 1)]
    v = c1
    st = step
    while v < b:
        v += st
        pts.append(v)
        st = min(st * (1 + grow), maxstep)
    return np.array(pts, dtype=np.float32)


def _water_mat_dyn(R, z0, amp_total):
    """Vật liệu nước: màu sâu/nông theo nhiễu, bọt trắng ở đỉnh sóng (theo độ cao thật của lưới), gợn nhỏ trượt theo thời gian."""
    def mk():
        m = bpy.data.materials.new('water_dyn')
        m.use_nodes = True
        nt = m.node_tree
        N, L = nt.nodes.new, nt.links.new
        b = nt.nodes['Principled BSDF']
        for k in ('Specular IOR Level', 'Specular'):
            if k in b.inputs:
                b.inputs[k].default_value = .75
        g = N('ShaderNodeNewGeometry')
        mp = N('ShaderNodeMapping')
        mp.inputs['Scale'].default_value = (1., 3.0, 1.)
        L(g.outputs['Position'], mp.inputs['Vector'])
        BAT['wmaps'].append(mp)
        n1 = N('ShaderNodeTexNoise')
        n1.inputs['Scale'].default_value = .06
        n1.inputs['Detail'].default_value = 4.
        L(mp.outputs['Vector'], n1.inputs['Vector'])
        ramp = N('ShaderNodeValToRGB')
        ramp.color_ramp.elements[0].color = _rgb(R['deep'])
        ramp.color_ramp.elements[1].color = _rgb(R['shallow'])
        L(n1.outputs['Fac'], ramp.inputs['Fac'])
        # độ cao -> bọt
        sep = N('ShaderNodeSeparateXYZ')
        L(g.outputs['Position'], sep.inputs['Vector'])
        h = N('ShaderNodeMath')
        h.operation = 'SUBTRACT'
        h.inputs[1].default_value = z0
        L(sep.outputs['Z'], h.inputs[0])
        hd = N('ShaderNodeMath')
        hd.operation = 'DIVIDE'
        hd.inputs[1].default_value = max(.05, amp_total)
        L(h.outputs[0], hd.inputs[0])
        n2 = N('ShaderNodeTexNoise')
        n2.inputs['Scale'].default_value = 1.2
        n2.inputs['Detail'].default_value = 6.
        mp2 = N('ShaderNodeMapping')
        mp2.inputs['Scale'].default_value = (1., 1.6, 1.)
        L(g.outputs['Position'], mp2.inputs['Vector'])
        BAT['wmaps'].append(mp2)
        L(mp2.outputs['Vector'], n2.inputs['Vector'])
        ad = N('ShaderNodeMath')
        ad.operation = 'MULTIPLY_ADD'
        ad.inputs[1].default_value = .55
        ad.inputs[2].default_value = -.27
        L(n2.outputs['Fac'], ad.inputs[0])
        sm = N('ShaderNodeMath')
        L(hd.outputs[0], sm.inputs[0])
        L(ad.outputs[0], sm.inputs[1])
        fr = N('ShaderNodeValToRGB')
        fr.color_ramp.elements[0].position = R['foam']
        fr.color_ramp.elements[1].position = min(.98, R['foam'] + .22)
        L(sm.outputs[0], fr.inputs['Fac'])
        mx = N('ShaderNodeMixRGB')
        mx.inputs['Color2'].default_value = (.92, .95, .96, 1)
        L(fr.outputs['Color'], mx.inputs['Fac'])
        L(ramp.outputs['Color'], mx.inputs['Color1'])
        L(mx.outputs['Color'], b.inputs['Base Color'])
        rr = N('ShaderNodeMath')
        rr.operation = 'MULTIPLY_ADD'
        rr.inputs[1].default_value = .55
        rr.inputs[2].default_value = R['rough']
        L(fr.outputs['Color'], rr.inputs[0]) if False else None
        L(fr.outputs['Color'], rr.inputs[0])
        L(rr.outputs[0], b.inputs['Roughness'])
        # gợn nhỏ
        bp = N('ShaderNodeBump')
        bp.inputs['Strength'].default_value = .45
        bp.inputs['Distance'].default_value = .30
        n3 = N('ShaderNodeTexNoise')
        n3.inputs['Scale'].default_value = 3.2
        n3.inputs['Detail'].default_value = 6.
        mp3 = N('ShaderNodeMapping')
        mp3.inputs['Scale'].default_value = (1., 1.8, 1.)
        L(g.outputs['Position'], mp3.inputs['Vector'])
        BAT['wmaps'].append(mp3)
        L(mp3.outputs['Vector'], n3.inputs['Vector'])
        L(n3.outputs['Fac'], bp.inputs['Height'])
        L(bp.outputs['Normal'], b.inputs['Normal'])
        return m
    return mk()


class AnimWater:
    def __init__(s, R, z0, x0, x1, y0, y1, step, amp_scale, rng, near=(-34, 34, -26, 90), flow=0.):
        s.R, s.z0 = R, z0
        xs = _baxis(x0, x1, near[0], near[1], step)
        ys = _baxis(y0, y1, near[2], near[3], step, grow=.12, maxstep=90.)
        s.nx, s.ny = len(xs), len(ys)
        X, Y = np.meshgrid(xs, ys)
        s.X, s.Y = X.astype(np.float32).ravel(), Y.astype(np.float32).ravel()
        sx = np.abs(np.diff(xs, prepend=xs[0] - step))
        sy = np.abs(np.diff(ys, prepend=ys[0] - step))
        s.loc = np.maximum(np.repeat(sy, s.nx), np.tile(sx, s.ny)).astype(np.float32)      # bước lưới tại điểm (để tắt sóng ngắn ở xa)
        amp = R['amp'] * amp_scale
        s.waves = []
        base_wl = R['wl']
        ang0 = rng.uniform(-.5, .5) + 1.5708
        for i, (fa, fw, fp) in enumerate(((1., 1., .0), (.6, .55, .8), (.38, .31, 1.7), (.22, .17, 2.9), (.12, .09, 4.1), (.07, .05, 5.0))):
            a = ang0 + rng.uniform(-.7, .7) * (i > 0)
            wl = base_wl * fw
            k = 2 * math.pi / wl
            s.waves.append((math.cos(a) * k, math.sin(a) * k, amp * fa * .55, math.sqrt(9.81 * k) * (1. if flow == 0 else .5), fp + rng.uniform(0, 6.28), wl))
        s.amp_total = sum(w[2] for w in s.waves)
        bm = bmesh.new()
        nx, ny = s.nx, s.ny
        me = bpy.data.meshes.new('Water')
        verts = np.stack([s.X, s.Y, np.full_like(s.X, z0)], 1)
        idx = np.arange(nx * ny).reshape(ny, nx)
        faces = np.stack([idx[:-1, :-1].ravel(), idx[:-1, 1:].ravel(), idx[1:, 1:].ravel(), idx[1:, :-1].ravel()], 1)
        me.vertices.add(nx * ny)
        me.vertices.foreach_set('co', verts.ravel())
        me.loops.add(len(faces) * 4)
        me.polygons.add(len(faces))
        me.polygons.foreach_set('loop_start', np.arange(0, len(faces) * 4, 4, dtype=np.int32))
        me.polygons.foreach_set('loop_total', np.full(len(faces), 4, dtype=np.int32))
        me.loops.foreach_set('vertex_index', faces.ravel().astype(np.int32))
        me.update()
        me.validate()
        for p in me.polygons:
            p.use_smooth = True
        s.mat = _water_mat_dyn(R, z0, s.amp_total)
        me.materials.append(s.mat)
        o = bpy.data.objects.new('Water', me)
        S.collection.objects.link(o)
        o.visible_shadow = False
        s.o = o
        s.flow = flow
        BAT['waters'].append(s)
        _add(s)
        s.update(0.)

    def height(s, x, y, t):
        z = 0.
        for kx, ky, A, w, ph, wl in s.waves:
            z += A * math.sin(kx * x + ky * y - w * t + ph)
        return s.z0 + z

    def update(s, t):
        z = np.full_like(s.X, s.z0)
        for kx, ky, A, w, ph, wl in s.waves:
            mask = np.clip(wl / (3.2 * s.loc) - .5, 0., 1.)
            z += (A * mask * np.sin(kx * s.X + ky * s.Y - w * t + ph)).astype(np.float32)
        co = np.empty((s.X.size, 3), dtype=np.float32)
        co[:, 0], co[:, 1], co[:, 2] = s.X, s.Y, z
        s.o.data.vertices.foreach_set('co', co.ravel())
        s.o.data.update()
        for i, mp in enumerate(BAT['wmaps']):
            mp.inputs['Location'].default_value = (t * (.35 + .1 * i) * (1 if i % 2 == 0 else -1), t * (.9 + .3 * i) * (1 if s.flow == 0 else s.flow), 0.)


_water_old = water


def water(rng, z=-.05, x0=-120, x1=120, y0=-20, y1=300, mat=None, amp=.0, step=2.5, seed=0., **kw):
    """Nước có sóng chuyển động. Nếu là cảnh biển, dùng vùng biển đã chọn; sông / hồ dùng sóng nhỏ."""
    R = BAT.get('region')
    if R is None:
        R = dict(SEA_REGIONS['delta'], deep='1F4150', shallow='4E7A82', amp=max(.05, amp * .7), wl=9., foam=.93)
    far = max(abs(x0), abs(x1), abs(y1))
    st = 1.0 if R['amp'] > .25 else 1.4
    return AnimWater(R, z, min(x0, -700.) if far > 200 else x0, max(x1, 700.) if far > 200 else x1, y0, max(y1, 1400.) if far > 200 else y1, st, 1., rng, flow=.0).o


# ------------------------------------------------------------------------------------------------ vệt nước sau tàu, sóng mũi
def _wake_mat():
    def mk():
        m = bpy.data.materials.new('wake')
        m.use_nodes = True
        nt = m.node_tree
        N, L = nt.nodes.new, nt.links.new
        b = nt.nodes['Principled BSDF']
        b.inputs['Base Color'].default_value = (.93, .96, .97, 1)
        b.inputs['Roughness'].default_value = .85
        uv = N('ShaderNodeTexCoord')
        sp = N('ShaderNodeSeparateXYZ')
        L(uv.outputs['UV'], sp.inputs['Vector'])
        e = N('ShaderNodeMath')            # mép mềm theo bề ngang: sin(pi u)
        e.operation = 'MULTIPLY'
        e.inputs[1].default_value = math.pi
        L(sp.outputs['X'], e.inputs[0])
        e2 = N('ShaderNodeMath')
        e2.operation = 'SINE'
        L(e.outputs[0], e2.inputs[0])
        e3 = N('ShaderNodeMath')
        e3.operation = 'POWER'
        e3.inputs[1].default_value = .7
        L(e2.outputs[0], e3.inputs[0])
        f = N('ShaderNodeMath')            # nhạt dần theo chiều dài
        f.operation = 'SUBTRACT'
        f.inputs[0].default_value = 1.
        L(sp.outputs['Y'], f.inputs[1])
        f2 = N('ShaderNodeMath')
        f2.operation = 'POWER'
        f2.inputs[1].default_value = 1.4
        L(f.outputs[0], f2.inputs[0])
        nz = N('ShaderNodeTexNoise')
        nz.inputs['Scale'].default_value = 9.
        nz.inputs['Detail'].default_value = 5.
        mpn = N('ShaderNodeMapping')
        L(uv.outputs['UV'], mpn.inputs['Vector'])
        mpn.inputs['Scale'].default_value = (1.6, 4.5, 1.)
        L(mpn.outputs['Vector'], nz.inputs['Vector'])
        r = N('ShaderNodeValToRGB')
        r.color_ramp.elements[0].position = .32
        r.color_ramp.elements[1].position = .70
        L(nz.outputs['Fac'], r.inputs['Fac'])
        bw = N('ShaderNodeRGBToBW')
        L(r.outputs['Color'], bw.inputs['Color'])
        m1 = N('ShaderNodeMath')
        m1.operation = 'MULTIPLY'
        L(e3.outputs[0], m1.inputs[0])
        L(f2.outputs[0], m1.inputs[1])
        m2 = N('ShaderNodeMath')
        m2.operation = 'MULTIPLY'
        L(m1.outputs[0], m2.inputs[0])
        L(bw.outputs[0], m2.inputs[1])
        m3 = N('ShaderNodeMath')
        m3.operation = 'MULTIPLY'
        m3.inputs[1].default_value = 1.25
        L(m2.outputs[0], m3.inputs[0])
        L(m3.outputs[0], b.inputs['Alpha'])
        try:
            m.surface_render_method = 'BLENDED'
        except Exception:
            pass
        return m
    return _cache(('mat', 'wake'), mk)


def _wake_obj(parent, L, B, z=.2, speed=6.):
    """Dải bọt sau lái + hai cánh sóng mũi, gắn vào tàu. UV: u ngang 0..1, v dọc 0..1 (0 sát lái)."""
    bm = bmesh.new()
    uvl = bm.loops.layers.uv.new('UVMap')

    def quad(p, u0, v0, u1, v1):
        vs = [bm.verts.new(q) for q in p]
        f = bm.faces.new(vs)
        for l, uv in zip(f.loops, ((u0, v0), (u1, v0), (u1, v1), (u0, v1))):
            l[uvl].uv = uv
    n = 10
    ln = L * (3.2 + speed * .25)
    for j in range(n):
        y0 = -L / 2 - ln * j / n
        y1 = -L / 2 - ln * (j + 1) / n
        w0 = B * .5 + .22 * (L / 2 + abs(y0))
        w1 = B * .5 + .22 * (L / 2 + abs(y1))
        f = bm.faces.new([bm.verts.new((-w0, y0, z)), bm.verts.new((w0, y0, z)), bm.verts.new((w1, y1, z)), bm.verts.new((-w1, y1, z))])
        for l, uv in zip(f.loops, ((0, j / n), (1, j / n), (1, (j + 1) / n), (0, (j + 1) / n))):
            l[uvl].uv = uv
    bw = L * .3
    for sgn in (-1, 1):                     # cánh sóng mũi
        k = 5
        for j in range(k):
            ya, yb = L / 2 - bw * j / k * 1.6, L / 2 - bw * (j + 1) / k * 1.6
            xa, xb = sgn * (B * .5 + (L / 2 - ya) * .22), sgn * (B * .5 + (L / 2 - yb) * .22)
            wd = .55 + .22 * j
            f = bm.faces.new([bm.verts.new((xa, ya, z)), bm.verts.new((xa + sgn * wd, ya - wd * .2, z)), bm.verts.new((xb + sgn * wd, yb - wd * .2, z)), bm.verts.new((xb, yb, z))])
            for l, uv in zip(f.loops, ((.5, j / k * .2), (1, j / k * .2), (1, (j + 1) / k * .2), (.5, (j + 1) / k * .2))):
                l[uvl].uv = uv
    me = bpy.data.meshes.new('wake')
    bm.to_mesh(me)
    bm.free()
    me.materials.append(_wake_mat())
    o = bpy.data.objects.new('Wake', me)
    S.collection.objects.link(o)
    o.parent = parent
    o.visible_shadow = False
    return o


def _vehicle_dims(o):
    vs = [v.co for v in o.data.vertices]
    xs = [v.x for v in vs]
    ys = [v.y for v in vs]
    return (max(ys) - min(ys)), (max(xs) - min(xs))


GUN_PTS = {'destroyer': [(0, 38.5, 9.4), (0, 18.5, 9.4), (0, -27.5, 9.4)], 'patrol_boat': [(0, 4.4, 1.8)], 'landing_craft': [], 'sampan': [], 'galley': [], 'longship': [], 'cog': []}


def add_ship(rng, kind, x, y, heading, speed, z, nation, side_hex=None, fight=1., t_hit=None, wake=True, bob=1., stormy=1.):
    """Một tàu chạy thẳng (có sóng mũi, vệt nước, nhấp nhô). Có thể bắn (chớp nòng + khói) và bị trúng (cháy)."""
    kw = {'side_hex': side_hex} if (side_hex and kind in ('galley', 'longship', 'cog')) else {}
    o = vehicle(kind, x, y, heading, z=z, rng=rng, nation=nation, **kw)
    L, B = _vehicle_dims(o)
    ph = rng.uniform(0, 6.28)
    fn = straight((x, y, z), heading, speed, bob=0., rol=.035 * bob * stormy, pit=.016 * bob * stormy, ph=ph, z_amp=.28 * bob * stormy)
    Mover(o, fn)
    if wake and speed > .5:
        _wake_obj(o, L, B, .2, speed)
    gp = GUN_PTS.get(kind, [])
    if gp and fight > .35:
        shooters = []
        for gi, g in enumerate(gp):
            tl = []
            t = rng.uniform(.2, 2.4)
            while t < BAT['dur'] + 4:
                tl.append(t)
                t += rng.uniform(2.2, 5.5) / fight
            shooters.append((_world_of(fn, g), tl, .09))
            for t0 in tl:     # khói đầu nòng + nước tung xung quanh mục tiêu
                Plume(rng, 'smoke', _world_of(fn, g), n=4, life=3.2, r0=.8, r1=3.6, rise=.7, density=.5, t_on=t0 - .1, t_off=t0 + .2)
        Muzzle(shooters, size=2.6 if kind == 'destroyer' else .7)
        BAT.setdefault('ships', []).append((o, fn, kind, L))
    if t_hit is not None:
        src = _world_of(fn, (0, L * .12, 5. if kind == 'destroyer' else 1.4))
        Plume(rng, 'smoke', src, n=18, life=7., r0=1.2, r1=7., rise=3.2, density=.9, t_on=t_hit, spread=1.2)
        Plume(rng, 'fire', src, n=8, life=1.0, r0=.7, r1=2.4, rise=2.5, density=.95, t_on=t_hit, fire=True, spread=1.)
        Boom(rng, 'fire', src(t_hit), t_hit, 1.0 if kind == 'destroyer' else .5)
    elif kind == 'destroyer' and speed > 2:
        Plume(rng, 'smoke', _world_of(fn, (0, 6., 24.)), n=10, life=6., r0=.8, r1=4., rise=1.2, density=.35)
    return o, fn


def splash_field(rng, targets, t_from, t_to, n, size=1.0, near=40.):
    """Nước tung do đạn rơi quanh các mục tiêu (danh sách vị trí x,y,z mực nước)."""
    for i in range(n):
        tx, ty, tz = targets[rng.randrange(len(targets))]
        a = rng.uniform(0, 6.28)
        d = rng.uniform(near * .4, near)
        Boom(rng, 'water', (tx + math.cos(a) * d, ty + math.sin(a) * d, tz), rng.uniform(t_from, t_to), size * rng.uniform(.8, 1.5), smoke=False)


# ================================================================================================ LÍNH Ở NỀN (đi, bắn, nằm, đẩy)
def _mini_mb(pose, uni, era, side):
    """Người lính ở xa bằng khối: các tư thế walkA / walkB / aim / kneel / prone. Mũi quay về +Y."""
    skin = wmat('ms_skin', 'B58C6E', .8)
    cloth = wmat('ms_u' + uni, uni, .85)
    dark = wmat('ms_dark', '2B2D27', .8)
    metal = wmat('ms_steel', '555A58', .55, .6)
    wood = wmat('ms_wood', '5A4128', .8)
    mb = MB()
    anc = era in ('ancient', 'fiction')
    sw = .10
    if pose in ('walkA', 'walkB', 'aim'):
        if pose == 'aim':
            for sx, dy in ((-1, .08), (1, -.16)):
                mb.box((sx * .13, dy, .45), (.15, .2, .9), cloth)
        else:
            sg = 1 if pose == 'walkA' else -1
            for sx in (-1, 1):
                mb.box((sx * .12, sx * sg * .26, .44), (.15, .2, .88), cloth, rot=(sx * sg * -.28, 0, 0))
        mb.box((0, 0, 1.12), (.46, .26, .56), cloth)
        mb.box((0, -.16, 1.18), (.34, .1, .38), dark if not anc else wmat('ms_cape', '7A2E24', .9))
        mb.sph((0, .02, 1.56), .115, m=skin, seg=8)
        if anc:
            mb.sph((0, .02, 1.60), .135, m=metal, seg=8, sc=(1, 1, .75))
        else:
            mb.sph((0, .02, 1.62), .145, m=dark if era == 'ww2' else cloth, seg=8, sc=(1, 1.05, .62))
        if pose == 'aim':
            mb.box((.1, .38, 1.28), (.06, 1.0, .09), dark)
            mb.box((.1, .22, 1.28), (.09, .26, .07), wood)
            mb.box((-.2, .24, 1.20), (.1, .5, .12), cloth, rot=(.0, 0, .4))
            mb.box((.2, .22, 1.22), (.1, .5, .12), cloth, rot=(.0, 0, -.2))
        else:
            sg = 1 if pose == 'walkA' else -1
            for sx in (-1, 1):
                mb.box((sx * .27, -sx * sg * .1, 1.08), (.11, .17, .5), cloth, rot=(sx * sg * .35, 0, 0))
            if anc:
                mb.cyl((.30, 0, .3), (.30, 0, 2.2), .022, m=wood, seg=5)
                mb.cyl((-.30, .15, .92), (-.30, .15, 1.0), .26, m=wmat('ms_shield', '8A2E26', .8), seg=10)
            else:
                mb.box((-.22, -.14, 1.1), (.05, .8, .09), dark, rot=(0, 0, .0))
    elif pose == 'kneel':
        mb.box((.12, .18, .22), (.15, .5, .17), cloth)                 # đùi trước
        mb.box((.12, .42, .24), (.15, .14, .5), cloth)
        mb.box((-.12, -.15, .12), (.15, .5, .2), cloth)
        mb.box((0, -.02, .9), (.46, .28, .56), cloth)
        mb.sph((0, .06, 1.34), .115, m=skin, seg=8)
        mb.sph((0, .06, 1.40), .145, m=dark if not anc else metal, seg=8, sc=(1, 1.05, .62))
        mb.box((.1, .46, 1.07), (.06, 1.0, .09), dark)
        mb.box((-.2, .25, 1.0), (.1, .5, .12), cloth)
        mb.box((.2, .25, 1.0), (.1, .5, .12), cloth)
    else:       # prone
        mb.box((0, -.5, .13), (.3, .8, .18), cloth)
        mb.box((0, .1, .2), (.46, .55, .26), cloth)
        mb.sph((0, .5, .24), .115, m=skin, seg=8)
        mb.sph((0, .5, .30), .145, m=dark if not anc else metal, seg=8, sc=(1, 1.05, .62))
        mb.box((.12, .78, .2), (.06, 1.0, .08), dark)
        mb.box((-.2, .6, .17), (.1, .5, .1), cloth)
        mb.box((.2, .6, .17), (.1, .5, .1), cloth)
    return mb


def _mini_mesh(pose, uni, era, side):
    def mk():
        mb = _mini_mb(pose, uni, era, side)
        o = mb.obj('mini_' + pose, smooth_=False, shadow=True)
        me = o.data
        bpy.data.objects.remove(o, do_unlink=True)
        return me
    return _cache(('mini', pose, uni, era, side), mk)


# Hành vi lính ở nền (mô hình người thật nướng thành nhiều khung theo clip CMU):
# mỗi người có nhịp, tốc độ, độ trễ phản xạ, mức giật mình riêng; vừa bắn vừa giật súng, cúi né khi pháo nổ gần,
# lính xông lên chạy / chạy khom / vừa chạy vừa bắn, có lúc nằm rạp, trườn rồi đứng dậy chạy tiếp; lính nằm có lúc lăn sang bên, trườn lên.
TROOP_CLIPS = {   # clip -> số khung nướng (chia đều trên clip)
    'move': {'walk_rifle': 6},
    'advance': {'run': 8, 'run_crouch': 8, 'run_shoot': 8, 'prone_down': 7, 'crawl_low': 6, 'prone_up': 8, 'prone_aim': 3, 'duck': 7, 'fall_back': 6},
    'still': {'aim': 3, 'crouch_aim': 3, 'prone_aim': 3, 'duck': 7, 'throw': 8, 'roll_side': 8, 'crawl_low': 6, 'fall_back': 6, 'reload': 6},   # lính đứng / quỳ / nằm bắn dùng chung một bộ
    'sapper': {'run_crouch': 8, 'run': 8, 'plant': 8, 'prone_down': 7, 'prone_aim': 3},   # lính công binh đặt bộc phá
}
CLIP_SPEED = {'run': 3.4, 'run_crouch': 2.2, 'run_shoot': 2.8, 'crawl_low': .38, 'walk_rifle': .8}   # tốc độ tự nhiên (m/giây) để chân không trượt


class Troop:
    """Một người lính ở nền. Dùng mô hình người thật đã nướng sẵn theo từng khung clip; thiếu thì dùng hình khối thay thế.
    fn(t) -> (vị trí, yaw) với yaw = 0 là nhìn về +Y."""

    def __init__(s, rng, era, side, fn, mode='walk', gait=1.9, fire=None, ph=0., speed=1.4):
        s.era, s.side, s.fn, s.mode, s.ph = era, side, fn, mode, ph
        s.fire = fire or []
        s.rng = random.Random(rng.random())
        s.speed = speed
        s.aiming = mode in ('aim', 'kneel', 'prone')
        s.tempo = s.rng.uniform(.88, 1.12)          # nhịp riêng từng người
        s.react = s.rng.uniform(.08, .35)           # phản xạ khi pháo nổ
        s.nerve = s.rng.uniform(.4, 1.)             # mức giật mình
        s.sway = (s.rng.uniform(.25, .6), s.rng.uniform(0, 6.28), s.rng.uniform(.015, .05))
        s.plan = None
        s.off = Vector((0, 0, 0))
        group = 'move' if mode == 'walk' else 'advance' if mode == 'advance' else 'still'
        s.group = group
        vi = rng.randrange(2)
        bank = _crowd_bank(side, era, vi, group)
        s.bank = bank
        s.ckey = (side, era, vi, group)     # bản Unreal: dựng lại đúng người này có khung xương (life-unreal.py)
        s.ue = None
        if bank:
            if mode == 'prone' and 'prone_aim' not in bank:      # clips.json cũ: chưa có tư thế nằm
                s.mode = 'kneel'
            if s.mode == 'advance' and 'run' not in bank:
                s.mode = 'walk'
            s.cps = max(.35, speed / 1.25)
            s.meshes = bank
            first = next(iter(bank.values()))[0]
        else:
            uni = side_col(side, 0)
            s.gait = gait
            s.meshes = {p: _mini_mesh(p, uni, era, side) for p in ('walkA', 'walkB', 'aim', 'kneel', 'prone')}
            first = s.meshes['walkA']
        s.o = bpy.data.objects.new('Troop', first)
        S.collection.objects.link(s.o)
        s.o.visible_shadow = True
        s.grenade = None
        if s.bank and 'throw' in s.bank and era in ('ww2', 'vietnam') and s.rng.random() < .3:
            s.grenade = s.rng.uniform(1.5, max(2., BAT.get('dur', 8.) - 3.))    # lúc bắt đầu ném lựu đạn
            s._lob()
        _add(s)

    # ----------------------------------------------------------------------------------------- kế hoạch hành động riêng
    def _make_plan(s):
        """Danh sách đoạn (t0, t1, clip, lặp?, tốc độ đi) cho cả cảnh, cùng các lần cúi né theo quả nổ gần."""
        dur = BAT.get('dur', 8.) + 2.
        r = s.rng
        segs = []
        t = 0.
        if s.mode == 'advance':
            while t < dur:
                c = r.choice(('run', 'run_crouch', 'run_crouch', 'run_shoot'))
                d = r.uniform(1.6, 4.)
                segs.append((t, t + d, c, True))
                t += d
                if r.random() < .45:                     # nằm rạp, trườn một đoạn, đứng dậy chạy tiếp
                    for c, d, loop in (('prone_down', 1.5, False), ('crawl_low', r.uniform(1.2, 3.), True), ('prone_aim', r.uniform(.6, 2.), True), ('prone_up', 2.3, False)):
                        segs.append((t, t + d, c, loop))
                        t += d
        elif s.mode == 'prone':
            while t < dur:
                d = r.uniform(2.5, 7.)
                segs.append((t, t + d, 'prone_aim', True))
                t += d
                if r.random() < .5:
                    c = r.choice(('roll_side', 'crawl_low'))
                    d = 1.15 * r.randint(1, 2) if c == 'roll_side' else r.uniform(1.5, 3.)
                    segs.append((t, t + d, c, True))
                    t += d
        else:
            idle = 'crouch_aim' if s.mode == 'kneel' else 'aim'
            segs.append((0., dur, idle, True))
            if s.grenade is not None:
                segs = [(0., s.grenade, idle, True), (s.grenade, s.grenade + 2.7, 'throw', False), (s.grenade + 2.7, dur, idle, True)]
        s.plan = segs
        s.side_dir = r.choice((-1., 1.))
        # cúi né: quả nổ trong tầm (khoảng cách theo cỡ nổ), chậm s.react giây, không khi đang nằm / đang ném
        s.ducks = []
        if 'duck' in s.meshes:
            for b in BAT.get('booms') or ():
                p0, _ = s.fn(b.t0)
                d = math.hypot(b.pos.x - p0.x, b.pos.y - p0.y)
                if d < 30. * b.size and r.random() < s.nerve:
                    t0 = b.t0 + s.react
                    c = s._seg(t0)
                    if c and c[2] in ('aim', 'crouch_aim', 'run', 'run_crouch', 'run_shoot') and not any(abs(t0 - x) < 3. for x in s.ducks):
                        s.ducks.append(t0)

    def _lob(s):
        """Lựu đạn bay khỏi tay ở 60% động tác ném, rơi cách 22-30 m phía trước rồi nổ nhỏ."""
        tr = s.grenade + 2.7 * .60
        p0, yaw = s.fn(tr)
        d = _dirv(yaw)
        a = Vector((p0.x + d.x * .3, p0.y + d.y * .3, p0.z + 1.9))
        L = s.rng.uniform(22., 30.)
        b = Vector((p0.x + d.x * L, p0.y + d.y * L, _gz(p0.x + d.x * L, p0.y + d.y * L)))
        fl = s.rng.uniform(1.4, 1.8)
        Lob(s.rng, tuple(a), tuple(b), tr, fl, apex=6., fire=False, r=.05)
        Boom(s.rng, 'small', tuple(b), tr + fl + .4, .8)

    def _seg(s, t):
        for g in s.plan:
            if g[0] <= t < g[1]:
                return g
        return s.plan[-1]

    def _travel(s, t):
        """Quãng thời gian «đi» đã dùng (hàm vị trí fn tính theo thời gian này): chạy nhanh đi xa hơn, nằm thì đứng yên."""
        if s.mode != 'advance':
            return t
        acc = 0.
        for t0, t1, c, _ in s.plan:
            if t0 >= t:
                break
            k = CLIP_SPEED.get(c, 0.) / max(.3, s.speed)
            acc += (min(t, t1) - t0) * k
        return acc

    def update(s, t):
        if not s.bank:
            return s._update_mini(t)
        if s.plan is None:
            s._make_plan()
        p, yaw = s.fn(s._travel(t))
        g = s._seg(t)
        clip, loop = g[2], g[3]
        local = t - g[0]
        duck = next((x for x in s.ducks if 0 <= t - x < 2.6), None)
        if duck is not None and clip not in ('prone_down', 'crawl_low', 'prone_aim', 'prone_up', 'roll_side', 'throw'):
            clip, loop, local = 'duck', False, t - duck
        frames = s.meshes.get(clip) or next(iter(s.meshes.values()))
        n = clip_len(clip)
        if clip == 'walk_rifle':
            u = ((t * s.cps) + s.ph) % 1.
        elif loop:
            rate = 30. * s.tempo * (.35 if clip in ('aim', 'crouch_aim', 'prone_aim') else 1.)
            if clip in CLIP_SPEED and s.mode == 'advance':
                rate = 30. * s.tempo
            u = ((local * rate) / n + s.ph) % 1.
        else:
            rate = {'prone_down': 38., 'prone_up': 37., 'duck': 35., 'throw': 30.}.get(clip, 30.)
            u = min(.999, local * rate / n)
        if clip == 'roll_side' and s.side_dir < 0:      # clip lăn sang trái nhân vật; lăn sang phải thì chạy ngược
            u = 1. - u
        s.ue = (clip if clip in s.meshes else next(iter(s.meshes)), u, bool(loop) or clip == 'walk_rifle')
        s.o.data = frames[int(u * len(frames)) % len(frames)]
        s.aiming = clip in ('aim', 'crouch_aim', 'prone_aim', 'run_shoot')
        # lăn / trườn sang bên của lính nằm: dời chỗ theo thời gian đã lăn
        if s.mode == 'prone':
            side = Vector((-math.cos(yaw), -math.sin(yaw), 0.)) * s.side_dir     # bên trái nhân vật (mesh quay yaw + pi)
            fwd = _dirv(yaw)
            off = Vector((0, 0, 0))
            for t0, t1, c, _ in s.plan:
                if t0 >= t:
                    break
                dt_ = min(t, t1) - t0
                if c == 'roll_side':
                    off += side * dt_ * .95
                elif c == 'crawl_low':
                    off += fwd * dt_ * .32
            p = p + off
        # giật súng khi bắn, thân lắc nhẹ riêng từng người
        kick = 0.
        if s.aiming and s.fire:
            for a_, b_ in s.fire:
                if a_ <= t < b_:
                    kick = math.exp(-((t - a_) * 9. * s.tempo % 1.) / .12)
                    break
        f, ph, amp = s.sway
        yw = yaw + amp * math.sin(t * f + ph)
        d = _dirv(yw)
        s.o.location = (p[0] - d.x * .045 * kick, p[1] - d.y * .045 * kick, p[2])
        s.o.rotation_euler = (0, 0, yw + math.pi)

    def _update_mini(s, t):
        p, yaw = s.fn(t)
        s.o.location = p
        s.o.rotation_euler = (0, 0, yaw)
        if s.mode in ('walk', 'advance'):
            ph = math.sin((t * s.gait + s.ph) * 3.1416)
            s.o.data = s.meshes['walkA' if ph > 0 else 'walkB']
            s.o.location = (p[0], p[1], p[2] + .035 * abs(ph))
        else:
            s.o.data = s.meshes[s.mode if s.mode in ('kneel', 'prone') else 'aim']


def _gunflash(troop, rng, times, rate=9.):
    """Chớp nòng cho một lính theo các đợt bắn [(t0,t1)]: từng phát riêng (nhịp rate lần/giây, lệch nhẹ), mỗi phát có chớp lửa, tia lửa, khói."""
    tag = rng.random() * 40
    fx = _ShotFX(.15, tag)
    ts = []
    for a, b in times:
        t_ = a + rng.uniform(0., .6 / rate)
        while t_ < b:
            ts.append(t_)
            t_ += (1. / rate) * rng.uniform(.75, 1.35)

    def muzzle(t):
        p = troop.o.location
        d = _dirv(troop.o.rotation_euler.z)
        z = {'prone': .24, 'kneel': .98 if troop.bank else 1.05}.get(troop.mode, 1.32 if troop.bank else 1.28)
        r = 1.0 if troop.bank else 1.05
        return (p[0] + d.x * r, p[1] + d.y * r, p[2] + z)

    def dirf(t):
        d = _dirv(troop.o.rotation_euler.z)
        return Vector((d.x, d.y, .04))

    class _G:
        def update(g, t):
            shots = [(i, t0) for i, t0 in enumerate(ts) if t0 <= t + 1e-6 and t - t0 < 1.6]
            if not getattr(troop, 'aiming', True):
                shots = [(i, t0) for i, t0 in shots if t - t0 > .06]     # không bắn khi chưa ngắm; khói phát cũ vẫn tan dần
            fx.draw(t, shots, muzzle, dirf, .045)
    _add(_G())


# ================================================================================================ phương tiện đặt ở gốc rồi dời bằng vị trí (để di chuyển được)
_vehicle_old = vehicle


def vehicle(kind, x, y, rot=0., z=0., rng=None, nation='us', wreck=False, tilt=(0, 0), scale=1., **kw):
    rng = rng or random.Random(int(abs(x * 31 + y * 17)) + 7)
    o = _vehicle_old(kind, 0., 0., 0., 0., rng, nation, wreck, (0, 0), 1., **kw)
    o.location = (x, y, z)
    o.rotation_euler = (tilt[0], tilt[1], rot)
    o.scale = (scale, scale, scale)
    o['vkind'] = kind
    VEHS.append(o)
    return o


# ------------------------------------------------------------------------------------------------ đạn, tên lửa, rơi
def volley(rng, src, dst, t0, n, gap=.09, speed=110., jit=1.5, lead=True):
    """Danh sách viên đạn [(t, a, b)] bắn từ src(t) tới dst(t) (có đón đầu)."""
    shots = []
    for i in range(n):
        t = t0 + i * gap
        a = Vector(src(t))
        b = Vector(dst(t + (a - Vector(dst(t))).length / speed if lead else t))
        b += Vector((rng.uniform(-jit, jit), rng.uniform(-jit, jit), rng.uniform(-jit, jit)))
        shots.append((t, tuple(a), tuple(b)))
    return shots


class Rocket:
    """Tên lửa / rocket: thân + lửa đuôi + vệt khói trắng, bay theo đường cong p0 -> p1 trong [t0, t0+flight]."""

    def __init__(s, rng, p0, p1, t0, flight, loft=.35, trail=True, body=1.0, boom=None):
        s.p0, s.p1, s.t0, s.fl, s.loft = Vector(p0), Vector(p1), t0, flight, loft
        mb = MB()
        w = wmat('rk_body', 'C9C7BC', .5, .3)
        mb.cyl((0, -1.6 * body, 0), (0, 1.6 * body, 0), .16 * body, m=w, seg=8)
        mb.cyl((0, 1.6 * body, 0), (0, 2.3 * body, 0), .16 * body, .02, m=wmat('rk_nose', '3A3B3E', .5, .5), seg=8)
        s.o = mb.obj('Rocket', shadow=False)
        s.o.hide_render = True
        s.fire = _flashobj()
        s.fire.color = (1., .6, .25, 1.)
        _add(s)
        if trail:
            Plume(rng, 'smoke', s.pos, n=16, life=5., r0=.45 * body, r1=2.0 * body, rise=.5, density=.55, tint=(1.3, 1.3, 1.3), t_on=t0, t_off=t0 + flight, spread=.25)
        if boom:
            Boom(rng, boom[0], p1, t0 + flight, boom[1])

    def pos(s, t):
        u = min(1., max(0., (t - s.t0) / s.fl))
        p = s.p0.lerp(s.p1, u * u * (3 - 2 * u) if s.loft < 0 else u)
        d = (s.p1 - s.p0).length
        p.z += s.loft * d * 4 * u * (1 - u) * .5
        return p

    def update(s, t):
        u = (t - s.t0) / s.fl
        if u < 0 or u > 1.:
            s.o.hide_render = True
            s.fire.hide_render = True
            return
        p = s.pos(t)
        q = s.pos(t + .04)
        d = q - p
        if d.length < 1e-4:
            return
        s.o.hide_render = False
        s.o.location = p
        s.o.rotation_euler = d.to_track_quat('Y', 'Z').to_euler()
        s.fire.hide_render = False
        s.fire.location = p - d.normalized() * 1.7
        k = .55 + .2 * _hz(round(t * 50))
        s.fire.scale = (k, k, k * 1.6)


def crash_path(fn, t_hit, gz, spin=2.4):
    """Sau t_hit vật rơi xoáy xuống mặt đất (z = gz). Trả về (hàm đường đi, thời điểm chạm đất)."""
    p_h, yaw_h, pit_h, rol_h = fn(t_hit)
    v = (fn(t_hit + .05)[0] - p_h) / .05
    g = 7.0
    dz = p_h.z - gz
    d_imp = (v.z + math.sqrt(max(0., v.z * v.z + 2 * g * dz))) / g if dz > 0 else .01

    def f(t):
        if t <= t_hit:
            return fn(t)
        d = min(t - t_hit, d_imp)
        p = Vector((p_h.x + v.x * d * .85, p_h.y + v.y * d * .85, p_h.z + v.z * d - .5 * g * d * d))
        return p, yaw_h + .25 * d, pit_h - min(1.15, .55 * d), rol_h + spin * d
    return f, t_hit + d_imp


def plane_fn(p0, yaw, speed, t0, rol=.35, pit=.02, ph=0., zamp=.8):
    """Đường bay thẳng của máy bay, tới tại p0 vào thời điểm t0."""
    d = _dirv(yaw)
    ps = Vector(p0) - d * speed * t0
    return straight(ps, yaw, speed, rol=rol, pit=pit, ph=ph, z_amp=zamp)


def smoke_trail(rng, fn, local=(0, -2.2, .6), t_on=0., dark=True, fire=True, density=.9, size=1.0):
    src = _world_of(fn, local)
    Plume(rng, 'smoke', src, n=22, life=6.5, r0=.7 * size, r1=4.2 * size, rise=.5, density=density, t_on=t_on, spread=.5 * size, dark=.3 if dark else .8)
    if fire:
        Plume(rng, 'fire', src, n=8, life=.9, r0=.5 * size, r1=1.8 * size, rise=.3, density=.95, t_on=t_on, fire=True, spread=.4 * size)


# ------------------------------------------------------------------------------------------------ chim, mây, súng cao xạ
def _bird_mesh(pose, big, color='1C1C1E'):
    def mk():
        z = {'up': .30, 'mid': .0, 'down': -.26}[pose] * big
        bm = bmesh.new()
        v = [bm.verts.new(p) for p in ((0, .25 * big, 0), (-.5 * big, -.1 * big, z), (0, -.12 * big, 0), (.5 * big, -.1 * big, z), (0, -.28 * big, 0))]
        bm.faces.new((v[0], v[1], v[2]))
        bm.faces.new((v[0], v[2], v[3]))
        bm.faces.new((v[2], v[1], v[4])) if False else None
        me = bpy.data.meshes.new('bird')
        bm.to_mesh(me)
        bm.free()
        me.materials.append(wmat('bird' + color, color, .9))
        return me
    return _cache(('bird', pose, big, color), mk)


class Flock:
    def __init__(s, rng, n, center, vel, big=1.6, color='1C1C1E'):
        s.n, s.c, s.v = n, Vector(center), Vector(vel)
        s.big = big
        s.meshes = [_bird_mesh(p, big, color) for p in ('up', 'mid', 'down', 'mid')]
        s.b = []
        for i in range(n):
            o = bpy.data.objects.new('Bird', s.meshes[1])
            S.collection.objects.link(o)
            o.visible_shadow = False
            s.b.append((o, Vector((rng.uniform(-12, 12), rng.uniform(-8, 8), rng.uniform(-3, 3))), rng.uniform(0, 6.28), rng.uniform(.85, 1.15)))
        s.yaw = _heading(vel)
        _add(s)

    def update(s, t):
        for o, off, ph, k in s.b:
            p = s.c + s.v * t * k + off + Vector((0, 0, 1.2 * math.sin(t * .8 + ph)))
            o.location = p
            o.rotation_euler = (0, 0, s.yaw)
            o.data = s.meshes[int((t * 5.2 + ph) % 4)]


def _cloud_mat():
    """Mây là tấm phẳng nhìn thẳng về máy quay, độ trong lấy từ nhiễu nhiều tầng + vòng tròn mờ dần (không có mép, không có khối)."""
    def mk():
        m = bpy.data.materials.new('cloud_sprite')
        m.use_nodes = True
        nt = m.node_tree
        N, L = nt.nodes.new, nt.links.new
        b = nt.nodes['Principled BSDF']
        tc, oi = N('ShaderNodeTexCoord'), N('ShaderNodeObjectInfo')
        sub = N('ShaderNodeVectorMath')
        sub.operation = 'SUBTRACT'
        sub.inputs[1].default_value = (.5, .5, 0.)
        L(tc.outputs['Generated'], sub.inputs[0])
        ln = N('ShaderNodeVectorMath')
        ln.operation = 'LENGTH'
        L(sub.outputs[0], ln.inputs[0])
        r2 = N('ShaderNodeMath')
        r2.operation = 'MULTIPLY'
        r2.inputs[1].default_value = 2.
        L(ln.outputs['Value'], r2.inputs[0])
        rin = N('ShaderNodeMath')
        rin.operation = 'SUBTRACT'
        rin.inputs[0].default_value = 1.
        L(r2.outputs[0], rin.inputs[1])
        fall = N('ShaderNodeMath')
        fall.operation = 'MULTIPLY'
        fall.inputs[1].default_value = 3.2
        fall.use_clamp = True
        L(rin.outputs[0], fall.inputs[0])
        rnd = N('ShaderNodeMath')
        rnd.operation = 'MULTIPLY'
        rnd.inputs[1].default_value = 40.
        L(oi.outputs['Random'], rnd.inputs[0])
        cmb = N('ShaderNodeCombineXYZ')
        L(rnd.outputs[0], cmb.inputs['X'])
        mp = N('ShaderNodeMapping')
        mp.inputs['Scale'].default_value = (1., 1.7, 1.)
        L(tc.outputs['Generated'], mp.inputs['Vector'])
        L(cmb.outputs['Vector'], mp.inputs['Location'])
        nz = N('ShaderNodeTexNoise')
        nz.inputs['Scale'].default_value = 2.2
        nz.inputs['Detail'].default_value = 12.
        nz.inputs['Roughness'].default_value = .66
        nz.inputs['Distortion'].default_value = .9
        L(mp.outputs['Vector'], nz.inputs['Vector'])
        dn = N('ShaderNodeMath')            # mật độ = nhiễu + độ đậm ở giữa - ngưỡng
        dn.operation = 'MULTIPLY_ADD'
        dn.inputs[1].default_value = 1.35
        L(nz.outputs['Fac'], dn.inputs[0])
        t1 = N('ShaderNodeMath')
        t1.operation = 'MULTIPLY'
        t1.inputs[1].default_value = .95
        L(rin.outputs[0], t1.inputs[0])
        t2 = N('ShaderNodeMath')
        t2.operation = 'SUBTRACT'
        t2.inputs[1].default_value = .78
        L(t1.outputs[0], t2.inputs[0])
        L(t2.outputs[0], dn.inputs[2])
        rp = N('ShaderNodeValToRGB')
        rp.color_ramp.elements[0].position = .02
        rp.color_ramp.elements[1].position = .95
        L(dn.outputs[0], rp.inputs['Fac'])
        bw = N('ShaderNodeRGBToBW')
        L(rp.outputs['Color'], bw.inputs['Color'])
        a1 = N('ShaderNodeMath')
        a1.operation = 'MULTIPLY'
        L(bw.outputs[0], a1.inputs[0])
        L(fall.outputs[0], a1.inputs[1])
        a2 = N('ShaderNodeMath')
        a2.operation = 'MULTIPLY'
        L(a1.outputs[0], a2.inputs[0])
        L(oi.outputs['Alpha'], a2.inputs[1])
        a3 = N('ShaderNodeMath')
        a3.operation = 'MULTIPLY'
        a3.inputs[1].default_value = .62
        L(a2.outputs[0], a3.inputs[0])
        L(a3.outputs[0], b.inputs['Alpha'])
        sp = N('ShaderNodeSeparateXYZ')       # trên trắng, dưới xám xanh; chỗ mỏng sáng hơn
        L(tc.outputs['Generated'], sp.inputs['Vector'])
        cr = N('ShaderNodeValToRGB')
        cr.color_ramp.elements[0].color = (.50, .56, .66, 1)
        cr.color_ramp.elements[1].color = (1., 1., 1., 1)
        cr.color_ramp.elements[0].position = .22
        cr.color_ramp.elements[1].position = .85
        g2 = N('ShaderNodeMath')
        g2.operation = 'ADD'
        L(sp.outputs['Y'], g2.inputs[0])
        sdn = N('ShaderNodeMath')
        sdn.operation = 'MULTIPLY'
        sdn.inputs[1].default_value = .45
        L(nz.outputs['Fac'], sdn.inputs[0])
        L(sdn.outputs[0], g2.inputs[1])
        L(g2.outputs[0], cr.inputs['Fac'])
        L(cr.outputs['Color'], b.inputs['Base Color'])
        b.inputs['Roughness'].default_value = 1.
        for k in ('Specular IOR Level', 'Specular'):
            if k in b.inputs:
                b.inputs[k].default_value = 0.
        try:
            m.surface_render_method = 'BLENDED'
        except Exception:
            pass
        return m
    return _cache(('mat', 'cloudsprite'), mk)


def _cloud_plane():
    def mk():
        bm = bmesh.new()
        vs = [bm.verts.new(p) for p in ((-.5, -.5, 0), (.5, -.5, 0), (.5, .5, 0), (-.5, .5, 0))]
        bm.faces.new(vs)
        me = bpy.data.meshes.new('cloud_plane')
        bm.to_mesh(me)
        bm.free()
        me.materials.append(_cloud_mat())
        return me
    return _cache(('mesh', 'cloudplane'), mk)


class CloudBank:
    """Mây: mỗi đám là vài tấm nhìn về máy quay (nhiễu mềm), trôi ngang chậm; đám gần trôi nhanh hơn (thị sai)."""

    def __init__(s, rng, n, yr, zr, vr, ang=(7., 18.), xspan=.9, alpha=(.55, .9)):
        s.cl = []
        for i in range(n):
            y = rng.uniform(*yr)
            z = rng.uniform(*zr)
            x = rng.uniform(-1, 1) * (xspan * y + 120)
            v = rng.uniform(*vr) * (1. + 60. / max(40., y))
            w = y * math.radians(rng.uniform(*ang))
            sprites = []
            for j in range(rng.randint(2, 3)):
                o = bpy.data.objects.new('CloudSprite', _cloud_plane())
                S.collection.objects.link(o)
                o.visible_shadow = False
                o.rotation_euler = (math.pi / 2, rng.uniform(-.06, .06), 0.)
                ww = w * rng.uniform(.6, 1.1)
                o.scale = (ww, ww * rng.uniform(.36, .55), 1.)
                a = rng.uniform(*alpha)
                o.color = (1., 1., 1., a)
                sprites.append((o, rng.uniform(-.35, .35) * w, rng.uniform(-1, 1) * 8., rng.uniform(-.1, .22) * w))
            s.cl.append([x, y, z, v, xspan * y + 120, sprites])
        _add(s)

    def update(s, t):
        for x, y, z, v, span, sprites in s.cl:
            xx = ((x + v * t + span) % (2 * span)) - span
            for o, ox, oy, oz in sprites:
                o.location = (xx + ox, y + oy, z + oz)


def aa_gun(rng, x, y, yaw=0., z=0., elev=1.12, barrels=2, era='ww2'):
    """Pháo cao xạ: bệ tròn, giá, mộc, hai nòng ngóc lên. Trả về (object, vị trí mũi nòng thế giới)."""
    steel = wmat('aa_steel', '4C5246', .62, .35)
    dark = wmat('aa_dark', '1B1C1B', .6, .5)
    mb = MB()
    mb.cyl((0, 0, 0), (0, 0, .35), 1.6, 1.5, m=steel, seg=14)
    mb.cyl((0, 0, .35), (0, 0, 1.1), .38, m=steel, seg=8)
    mb.box((0, 0, 1.45), (1.5, 1.1, .7), steel)
    mb.box((0, .62, 1.95), (1.7, .08, 1.2), steel, rot=(-.2, 0, 0))
    mb.box((0, -.55, 1.3), (.8, .6, .5), wmat('aa_seat', '3A3B38', .8))
    tips = []
    for i in range(barrels):
        sx = (i - (barrels - 1) / 2.) * .34
        a = Vector((sx, .15, 1.75))
        b = a + Vector((0, math.cos(elev), math.sin(elev))) * 3.1
        mb.cyl(a, b, .075, .06, m=dark, seg=8)
        mb.cyl(a + (b - a) * .78, b, .105, .075, m=dark, seg=8)
        tips.append(b)
    o = mb.obj('AAGun', shadow=True)
    o.location = (x, y, z)
    o.rotation_euler = (0, 0, yaw)
    M = Matrix.Translation((x, y, z)) @ Matrix.Rotation(yaw, 4, 'Z')
    return o, [M @ t for t in tips]


def aa_fire(rng, tips, target_fn, t0s, speed=170., per=7, gap=.085, color=(1., .72, .28)):
    """Súng cao xạ bắn lên theo từng đợt: chớp nòng + đạn vạch đón đầu mục tiêu target_fn(t)."""
    shots, sh = [], []
    for ti, tip in enumerate(tips):
        times = []
        for t0 in t0s:
            for i in range(per):
                t = t0 + i * gap + ti * gap * .5
                times.append(t)
                tgt = Vector(target_fn(t + .8))
                shots.append((t, tuple(tip), tuple(tgt + Vector((rng.uniform(-2.5, 2.5), rng.uniform(-2.5, 2.5), rng.uniform(-2.5, 2.5))))))
        sh.append((lambda t, tp=tip: tp, times, gap * .55))
    Tracer(shots, speed=speed, length=5., color=color)
    Muzzle(sh, size=.55)


# ================================================================================================ KỊCH BẢN: THỦY CHIẾN
_build_sea_old = build_sea


def _drop_new_vehicles(before):
    for o in VEHS[before:]:
        try:
            bpy.data.objects.remove(o, do_unlink=True)
        except Exception:
            pass
    del VEHS[before:]


def _roll_fn(amp, ph, f=.5):
    BAT['cam_roll'] = lambda gt: amp * math.sin(f * gt + ph) + amp * .35 * math.sin(f * 2.7 * gt + ph * 2.1)


def build_sea(tod, rng, era, var):
    """Biển có sóng chuyển động + trận thủy chiến (tàu chạy, đại bác, nước tung, tàu cháy, máy bay bị bắn rơi)."""
    reg = pick_region(rng, era, var, 'sea')
    R = SEA_REGIONS[reg]
    BAT['region'], BAT['region_name'], BAT['overcast'] = R, reg, bool(R['over'])
    n0 = len(VEHS)
    ok = _build_sea_old(tod, rng, era, var)
    _drop_new_vehicles(n0)
    modern = era in ('ww2', 'vietnam')
    dk = globals().get('DECK_KIND')
    if modern and dk == 'patrol':                          # súng máy hạng nặng thật trên thuyền tuần tra, và trên tàu đổ bộ
        vehicle('hmg', 7.5, 3.8, 0., z=0., rng=rng, nation=_veh_nation(era, 0))
    elif modern and dk == 'landing':
        vehicle('hmg', -7.0, 3.4, 0., z=0., rng=rng, nation=_veh_nation(era, 0))
        vehicle('hmg', 7.0, 3.4, 0., z=0., rng=rng, nation=_veh_nation(era, 0))
    zb = -4.2 if modern else -1.6
    dur = BAT['dur']
    fight = BAT.get('fight', .6)
    stormy = {'storm': 1.9, 'atlantic': 1.3, 'arctic': 1.0, 'ocean': 1.0, 'tropical': .7, 'harbor': .35, 'delta': .25, 'med': .8, 'fjord': .5}[reg]
    _roll_fn(.011 * stormy + .004, rng.uniform(0, 6.28), .5 + .2 * stormy)
    dx = rng.choice((-1, 1))
    BAT['dx'] = dx
    targets = []
    ships = []
    if era == 'ww2':
        nF = rng.randint(2, 3)
        for i in range(nF):
            kd = 'landing_craft' if (var % 3 == 1 and i == nF - 1) else 'destroyer'
            y = 125 + i * rng.uniform(40, 60)
            x = -dx * (60 + i * 45) + rng.uniform(-10, 10)
            o, fn = add_ship(rng, kd, x, y, _heading((dx, 0)), rng.uniform(8, 11) if kd == 'destroyer' else 6., zb + .5, _veh_nation(era, 0), fight=fight, stormy=stormy)
            ships.append((o, fn, 0))
            targets.append((x + dx * 8 * 4, y, zb))
        nE = rng.randint(2, 3)
        hit = rng.randrange(nE) if fight >= .5 else -1
        for i in range(nE):
            kd = ('destroyer', 'destroyer', 'patrol_boat')[rng.randrange(3)]
            y = rng.uniform(300, 520)
            x = dx * (90 + i * 60) + rng.uniform(-30, 30)
            hd = _heading((-dx, 0)) if i % 2 == 0 else _heading((dx, 0))
            sp = rng.uniform(6, 9)
            o, fn = add_ship(rng, kd, x, y, hd, sp, zb + .5, _veh_nation(era, 1), fight=fight * .8, t_hit=(rng.uniform(.6, max(.8, dur * .35)) if i == hit else None), stormy=stormy)
            ships.append((o, fn, 1))
            targets.append((x, y, zb))
        for k in range(rng.randint(0, 2)):                        # tàu nhỏ gần, chạy nhanh
            y = rng.uniform(30, 55)
            add_ship(rng, 'patrol_boat', -dx * 55, y, _heading((dx, 0)), rng.uniform(11, 15), zb + .35, _veh_nation(era, 0), fight=fight, stormy=stormy)
    elif era == 'vietnam':
        for i in range(rng.randint(3, 4)):
            y = rng.uniform(30, 90)
            x = -dx * rng.uniform(25, 65)
            add_ship(rng, 'patrol_boat', x, y, _heading((dx, 0)), rng.uniform(5, 9), zb + .4, 'sv', fight=fight, stormy=stormy)
            targets.append((x + dx * 20, y, zb))
        for i in range(rng.randint(2, 4)):
            add_ship(rng, 'sampan', rng.uniform(-70, 70), rng.uniform(55, 120), rng.uniform(-3.1, 3.1), rng.uniform(.8, 1.6), zb + .15, 'vn', wake=False, stormy=stormy)
        if fight > .35:
            for k in range(rng.randint(4, 7)):                    # đạn nổ trên bờ xa
                Boom(rng, 'dirt' if k % 3 else 'fire', (rng.uniform(-110, 110), rng.uniform(205, 235), 2.), rng.uniform(.3, dur), rng.uniform(1.4, 2.4))
            for k in range(rng.randint(2, 3)):
                x = rng.uniform(-90, 90)
                Plume(rng, 'smoke', still((x, rng.uniform(200, 230), 1.)), n=16, life=9., r0=1.8, r1=8., rise=4., density=.85, spread=1.5)
    else:
        kinds = ('galley', 'longship', 'cog') if reg != 'fjord' else ('longship', 'longship', 'cog')
        for i in range(rng.randint(2, 3)):
            kd = kinds[rng.randrange(3)]
            y = 90 + i * rng.uniform(30, 45)
            x = -dx * (50 + i * 35)
            o, fn = add_ship(rng, kd, x, y, _heading((dx, 0)), rng.uniform(3, 4.6), zb, _veh_nation(era, 0), side_hex=rng.choice(('9A3B35', '2F5D8A', 'B9893A')), fight=0, stormy=stormy)
            ships.append((o, fn, 0))
            targets.append((x, y, zb))
        for i in range(rng.randint(2, 3)):
            kd = kinds[rng.randrange(3)]
            y = rng.uniform(190, 300)
            x = dx * (70 + i * 40)
            o, fn = add_ship(rng, kd, x, y, _heading((-dx, 0)), rng.uniform(3, 4.6), zb, _veh_nation(era, 1), side_hex=rng.choice(('4A4A4A', '7A2E24', '2E6A5A')), fight=0, t_hit=(rng.uniform(.8, max(1., dur * .4)) if (i == 0 and fight > .45) else None), stormy=stormy)
            ships.append((o, fn, 1))
            targets.append((x, y, zb))
        # mưa tên lửa giữa hai hạm đội + đá ném từ máy bắn đá
        fa = [s for s in ships if s[2] == 0]
        fb = [s for s in ships if s[2] == 1]
        shots = []
        for k in range(int(10 * fight) + 4 if fight >= .5 else 0):
            s_, d_ = (fa, fb) if k % 2 == 0 else (fb, fa)
            if not s_ or not d_:
                break
            src = rng.choice(s_)[1]
            dst = rng.choice(d_)[1]
            t0 = rng.uniform(.2, dur)
            a = Vector(src(t0)[0]) + Vector((0, 0, 3))
            b = Vector(dst(t0 + .9)[0]) + Vector((rng.uniform(-6, 6), 0, 2))
            shots.append((t0, tuple(a), tuple(b)))
        if shots:
            Tracer(shots, speed=75., length=2.4, color=(1., .55, .15), arc=1.6)
    if targets and fight > .3:
        splash_field(rng, targets, .2, dur, int(4 + 9 * fight), size=(1.5 if modern else .6), near=(46 if modern else 18))
    # nhìn xa: mòng biển / mây
    if tod != 'night' and rng.random() < .8 and reg not in ('storm',):
        Flock(rng, rng.randint(4, 8), (rng.uniform(-30, 30), rng.uniform(35, 70), rng.uniform(8, 18)), (dx * rng.uniform(3, 6), 0, 0), big=1.9, color='EDEDEA')
    # máy bay trên trời
    if era == 'ww2' and fight > .3:
        sky_raid_sea(rng, ships, dx, dur, zb, fight)
    if era == 'vietnam' and fight > .3:
        for i in range(rng.randint(1, 2)):
            y = rng.uniform(90, 150)
            z = y * rng.uniform(.09, .13)
            o = vehicle('helicopter', -dx * 60, y, _heading((dx, 0)), z=z, rng=rng, nation='us')
            fn = straight((-dx * 60, y, z), _heading((dx, 0)), rng.uniform(14, 20), rol=.06, pit=.03, ph=rng.uniform(0, 6.28), z_amp=.7)
            Mover(o, fn)
    CloudBank(rng, 6, (320, 1100), (30, 170), (2., 5.), ang=(8., 20.))
    return ok


def sky_raid_sea(rng, ships, dx, dur, zb, fight):
    """Máy bay lướt qua phía trên hạm đội, bị cao xạ trên tàu bắn; một chiếc cháy và rơi xuống biển."""
    friend = [s for s in ships if s[2] == 0]
    n = rng.randint(2, 3)
    t_hit = None
    for i in range(n):
        y = rng.uniform(140, 260)
        z = y * rng.uniform(.10, .17)
        t0 = rng.uniform(.3, max(.6, dur * .6))
        sp = rng.uniform(70, 110)
        yaw = _heading((-dx if i % 2 else dx, 0))
        base = plane_fn((0, y, z), yaw, sp, t0 + 1.2, rol=.5, pit=.03, ph=rng.uniform(0, 6.28), zamp=1.2)
        o = vehicle('fighter' if i else rng.choice(('fighter', 'bomber')), 0, y, yaw, z=z, rng=rng, nation=_veh_nation('ww2', 1))
        fn, t_end = base, None
        if i == 0 and fight >= .5:
            th = t0 + 1.3
            fn, t_imp = crash_path(base, th, zb + 1.0, spin=2.8)
            t_end = t_imp
            smoke_trail(rng, fn, (0, -2.2, .6), t_on=th, size=1.4)
            Boom(rng, 'fire', fn(th)[0], th, 1.2)
            Boom(rng, 'water', (fn(t_imp)[0].x, fn(t_imp)[0].y, zb), t_imp, 2.8, smoke=False)
        Mover(o, fn, t_end=t_end)
        if friend:
            ship_o, ship_fn, _s = rng.choice(friend)
            src = _world_of(ship_fn, (0, 6., 10.))
            shots = volley(rng, src, lambda t, f=fn: f(t)[0], t0 - .2, 10, gap=.1, speed=150., jit=6.)
            Tracer(shots, speed=150., length=7., color=(1., .78, .3))
            Muzzle([(src, [t for t, a, b in shots], .06)], size=1.6)


# ================================================================================================ KỊCH BẢN: KHÔNG CHIẾN (nhìn qua cửa khoang)
_build_sky_old = build_sky


def build_sky(tod, rng, era, var):
    n0 = len(VEHS)
    ok = _build_sky_old(tod, rng, era, var)
    _drop_new_vehicles(n0)
    dur = BAT['dur']
    fight = BAT.get('fight', .6)
    dx = rng.choice((-1, 1))
    BAT['dx'] = dx
    gx = rng.choice((-3.8, -2.4, 2.4, 3.8))                       # súng máy cửa bên có bệ đỡ, nòng chĩa ra khung cửa sổ
    gm = MB()
    gm.box((gx, 2.25, .17), (1.5, 1.7, .34), wmat('gcrate', '4F5240', .85))
    gm.box((gx + .95, 2.0, .15), (.5, .5, .30), wmat('gammo', '3F4330', .85))
    gm.obj('GunPlatform', bevel=.02)
    vehicle('hmg', gx, 2.25, 0., z=.34, rng=rng, nation=_veh_nation(era, 0))
    DG = (gx, 3.39, 1.08)
    _roll_fn(.012, rng.uniform(0, 6.28), .8)
    BAT['overcast'] = rng.random() < .25
    if era == 'ww2':
        yawF = _heading((dx, 0))
        nB = rng.randint(2, 4)
        friends = []
        for i in range(nB):
            y = rng.uniform(55, 140)
            x = rng.uniform(-70, 70)
            z = rng.uniform(-14, 24)
            kd = 'bomber' if (var % 2 == 0) else 'fighter'
            o = vehicle(kd, x, y, yawF, z=z, rng=rng, nation=_veh_nation(era, 0))
            fn = straight((x, y, z), yawF, dx * 0., rol=.05, pit=.02, ph=rng.uniform(0, 6.28), z_amp=.9)
            fl = lambda t, f=fn, k=rng.uniform(-1.5, 1.5), ph=rng.uniform(0, 6.28): (lambda r: (r[0] + Vector((k * t * .6 + math.sin(t * .7 + ph) * 1.5, 0, 0)), r[1], r[2], r[3]))(f(t))
            Mover(o, fl)
            friends.append((o, fl))
        # máy bay địch lao qua
        enemies = []
        n_e = int(2 + 3 * fight) if fight >= .5 else 0
        crash_i = rng.randrange(n_e) if (n_e and fight >= .5) else -1
        hit_friend = (rng.randrange(len(friends)) if (fight >= .75 and var % 2 == 0 and friends) else -1)
        for i in range(n_e):
            y = rng.uniform(32, 110)
            z = rng.uniform(-16, 24)
            t0 = rng.uniform(.2, max(.5, dur - 1.2))
            ex = rng.choice((-1, 1))
            sp = rng.uniform(95, 140)
            yaw = _heading((ex, 0))
            base = plane_fn((rng.uniform(-30, 30), y, z), yaw, sp, t0, rol=rng.uniform(.6, 1.2), pit=.04, ph=rng.uniform(0, 6.28), zamp=2.)
            o = vehicle('fighter', 0, y, yaw, z=z, rng=rng, nation=_veh_nation(era, 1))
            fn, t_end = base, None
            if i == crash_i:
                th = t0 + 0.35 + rng.uniform(0, .6)
                fn, t_imp = crash_path(base, th, -200., spin=3.2)
                t_end = th + 3.2
                smoke_trail(rng, fn, (0, -2.4, .6), t_on=th, size=1.4)
                Boom(rng, 'fire', fn(th)[0], th, 1.1)
            Mover(o, fn, t_end=t_end)
            enemies.append((o, fn, t0))
            # đạn từ máy bay địch về phía cabin và từ khoang bắn ra
            cab = lambda t, k=rng.uniform(-4, 4): (k, 3.1, rng.uniform(.7, 1.6))
            a = volley(rng, lambda t, f=fn: f(t)[0], lambda t: (rng.uniform(-3, 3), 3.4, 1.0), t0 - .1, 9, gap=.07, speed=170., jit=3.)
            Tracer(a, speed=170., length=6., color=(1., .5, .2))
            b = volley(rng, lambda t: DG, lambda t, f=fn: f(t)[0], t0 - .15, 10, gap=.075, speed=190., jit=3.)
            Tracer(b, speed=190., length=7., color=(1., .85, .35))
            Muzzle([(lambda t: DG, [x[0] for x in b], .05)], size=.26)
        if hit_friend >= 0:
            o, f = friends[hit_friend]
            th = rng.uniform(1., max(1.3, dur * .55))
            f2, t_imp = crash_path(lambda t, ff=f: ff(t), th, -300., spin=1.6)
            for m in BAT['items']:
                if isinstance(m, Mover) and m.o is o:
                    m.fn = f2
                    m.t_end = th + 4.5
            smoke_trail(rng, f2, (0, -4., 2.), t_on=th, size=3.2)
            Boom(rng, 'fire', f(th)[0], th, 3.4)
        # cao xạ nổ quanh đội hình
        for k in range(int(5 + 14 * fight) if fight >= .5 else 0):
            Boom(rng, 'air', (rng.uniform(-80, 80), rng.uniform(35, 130), rng.uniform(-22, 28)), rng.uniform(.1, dur), rng.uniform(.8, 1.7), smoke=False)
    else:
        yawH = _heading((dx, 0))
        hel = []
        for i in range(rng.randint(2, 4)):
            y = rng.uniform(30, 90)
            x = rng.uniform(-45, 45)
            z = rng.uniform(-10, 14)
            o = vehicle('helicopter', x, y, yawH, z=z, rng=rng, nation='us')
            fn = lambda t, x=x, y=y, z=z, ph=rng.uniform(0, 6.28): (Vector((x + math.sin(t * .6 + ph) * 1.2, y + math.sin(t * .5 + ph) * 1.0, z + math.sin(t * .8 + ph * 1.7) * .6)), yawH, .03 * math.sin(t * 1.1 + ph), .05 * math.sin(t * .9 + ph))
            Mover(o, fn)
            hel.append((o, fn))
        # tên lửa / đạn từ mặt đất lên
        if fight > .3 and hel:
            n_s = int(1 + 3 * fight)
            for k in range(n_s):
                o, fn = hel[k % len(hel)]
                t0 = rng.uniform(.2, dur * .8)
                fl = rng.uniform(1.4, 2.4)
                tgt = fn(t0 + fl)[0]
                p0 = Vector((tgt.x + rng.uniform(-40, 40), tgt.y + rng.uniform(80, 160), -300.))
                if k == 0 and fight >= .6:
                    th = t0 + fl
                    base = fn
                    f2, ti = crash_path(base, th, -400., spin=2.0)
                    for m in BAT['items']:
                        if isinstance(m, Mover) and m.o is o:
                            m.fn = f2
                            m.t_end = th + 4.5
                    smoke_trail(rng, f2, (0, -3., 1.5), t_on=th, size=2.0)
                    Rocket(rng, p0, tgt, t0, fl, loft=.10, boom=('fire', 1.8))
                else:
                    Rocket(rng, p0, tgt + Vector((rng.uniform(-30, 30), 60, rng.uniform(-10, 10))), t0, fl, loft=.12)
            for k in range(int(3 * fight) + 1):                         # đạn vạch từ rừng bên dưới
                o, fn = hel[rng.randrange(len(hel))]
                t0 = rng.uniform(.2, dur)
                sx, sy = rng.uniform(-60, 60), rng.uniform(100, 200)
                shots = volley(rng, lambda t, sx=sx, sy=sy: (sx, sy, -300.), lambda t, f=fn: f(t)[0], t0, 10, gap=.1, speed=190., jit=5.)
                Tracer(shots, speed=190., length=9., color=(.55, 1., .45))
        if fight > .25:                                                 # súng máy cửa bắn xuống rừng
            tl = _fire_times(rng, fight, dur, n_per_s=.8)
            ts = [a + q * .08 for (a, b2) in tl for q in range(int(max(1, (b2 - a) / .08)))]
            Muzzle([(lambda t: DG, ts, .045)], size=.26)
            Tracer([(t, DG, (rng.uniform(-60, 60), rng.uniform(90, 180), -300.)) for i, t in enumerate(ts) if i % 3 == 0][:36], speed=190., length=7., color=(.55, 1., .45))
        for k in range(rng.randint(1, 3)):                              # khói bốc lên từ rừng dưới
            Plume(rng, 'smoke', still((rng.uniform(-160, 160), rng.uniform(300, 520), -330.)), n=20, life=14., r0=5., r1=26., rise=14., density=.8, spread=4.)
    CloudBank(rng, 12, (110, 560), (-70, 70), (6., 16.), ang=(5., 13.), xspan=1.0, alpha=(.35, .7))
    return ok


# ================================================================================================ KỊCH BẢN MẶT ĐẤT
class Lob:
    """Vật ném theo đường parabol (đá máy bắn đá, bình lửa, đạn cối): a -> b trong flight giây, có thể cháy."""

    def __init__(s, rng, a, b, t0, flight, apex=14., fire=True, r=.55):
        s.a, s.b, s.t0, s.fl, s.apex = Vector(a), Vector(b), t0, flight, apex
        mb = MB()
        mb.sph((0, 0, 0), r, m=wmat('lob', '3A3631', .9), seg=8)
        s.o = mb.obj('Lob', shadow=False)
        s.o.hide_render = True
        s.glow = _flashobj() if fire else None
        _add(s)
        if fire:
            Plume(rng, 'fire', s.pos, n=7, life=.7, r0=.4, r1=1.0, rise=.2, density=.9, t_on=t0, t_off=t0 + flight, fire=True, spread=.2)
            Plume(rng, 'smoke', s.pos, n=10, life=3.5, r0=.4, r1=1.8, rise=.3, density=.5, t_on=t0, t_off=t0 + flight, spread=.2)

    def pos(s, t):
        u = min(1., max(0., (t - s.t0) / s.fl))
        p = s.a.lerp(s.b, u)
        p.z += s.apex * 4 * u * (1 - u)
        return p

    def update(s, t):
        u = (t - s.t0) / s.fl
        if u < 0 or u > 1:
            s.o.hide_render = True
            if s.glow:
                s.glow.hide_render = True
            return
        p = s.pos(t)
        s.o.hide_render = False
        s.o.location = p
        if s.glow:
            s.glow.hide_render = False
            s.glow.location = p
            k = .5 + .15 * _hz(round(t * 40))
            s.glow.scale = (k, k, k)


def _gz(x, y):
    try:
        return GZ(x, y)
    except Exception:
        return 0.


def cam_floor(x, y):
    """Độ cao mặt trên cao nhất của khối đắp dẫn lên cầu tại (x, y) (kể cả tường kè), None nếu không có khối nào ở đó.
    life-blender dùng để nâng máy quay lên trên, không để máy quay nằm trong lòng khối đất (hình đen kịt)."""
    best = None
    for bx, y0, sgn, zd, W, Lr in BAT.get('mounds', ()):
        u = (y - y0) * sgn / Lr
        if -.12 <= u <= 1.:
            g0 = _gz(bx, y)
            top = zd if u < 0 else max(g0 + .06, zd - (zd - g0) * min(1., u * 1.08) ** 1.15)
            h, ww, d = top - g0, W * .5 + .5 + (.7 if u < 0 else 0.), abs(x - bx) - .7   # .7: mép lồi lõm
            z = top if d <= ww else g0 + h * (1. - (d - ww) / (h * 1.3 + .8))
            if z > g0 and (best is None or z > best):
                best = z
    return best


def _lamp():
    if BAT['lamp'] is None:
        try:
            BAT['lamp'] = point_light('BattleFlash', (0, -2.5, 3.4), 0., (1., .68, .38), .9)
        except Exception:
            BAT['lamp'] = None


def _fire_times(rng, fight, dur, n_per_s=1.0):
    """Lịch bắn: các đợt [(t0,t1)] ngắn xen kẽ nghỉ."""
    tl = []
    t = rng.uniform(.05, 1.2)
    while t < dur + 1:
        d = rng.uniform(.5, 1.5)
        tl.append((t, t + d))
        t += d + rng.uniform(.5, 2.4) / max(.35, fight * n_per_s)
    return tl


def sc_march(rng, era, tod, fight, var):
    """Hành quân: hai hàng lính đi qua màn hình (đổi chân), có xe tải / xe tăng chạy bụi mù, đoàn xe ở xa."""
    dur = BAT['dur']
    dx = BAT.setdefault('dx', rng.choice((-1, 1)))
    modern = era in ('ww2', 'vietnam')
    sp = rng.uniform(1.25, 1.55)
    yaw = _heading((dx, 0))
    for lane, (y0, scale, n) in enumerate(((rng.uniform(14, 20), 1., rng.randint(14, 22)), (rng.uniform(46, 70), 1., rng.randint(10, 16)))):
        for i in range(n):
            f_ = i % 2
            rank = i // 2
            x = -dx * (6 + rank * rng.uniform(2.2, 2.9)) + rng.uniform(-.5, .5)
            y = y0 + f_ * 1.9 + rng.uniform(-.35, .35)
            v = sp * rng.uniform(.93, 1.07)
            Troop(rng, era, 'a' if lane == 0 or var % 2 else 'b', (lambda t, x=x, y=y, v=v: (Vector((x + dx * v * t, y, _gz(x + dx * v * t, y))), yaw)), mode='walk', gait=1.8, ph=rng.uniform(0, 1), speed=v)
    # xe
    kinds = {'ww2': ('truck', 'jeep', 'halftrack', 'tank'), 'vietnam': ('truck', 'jeep', 'tank', 'jeep'), 'ancient': ('cart', 'cart'), 'fiction': ('cart', 'cart')}[era if era in ('ww2', 'vietnam', 'ancient') else 'fiction']
    for i in range(rng.randint(2, 4)):
        kd = kinds[rng.randrange(len(kinds))]
        y = rng.choice((rng.uniform(26, 36), rng.uniform(78, 100)))
        x = -dx * (20 + i * 22 + rng.uniform(0, 10))
        v = rng.uniform(3.5, 6.5) if kd != 'cart' else 1.7
        z = _gz(x, y)
        o = vehicle(kd, x, y, yaw, z=z, rng=rng, nation=_veh_nation(era, 0))
        L, B = _vehicle_dims(o)
        fn = straight((x, y, z), yaw, v, rol=.01, pit=.008, ph=rng.uniform(0, 6.28), z_amp=.035)
        Mover(o, fn)
        if kd != 'cart':
            src = _world_of(fn, (0, -L * .5, .5))
            Plume(rng, 'dust', src, n=14, life=3.6, r0=.7, r1=3.4, rise=.35, density=.55, spread=.8)
            if tod != 'night':
                Plume(rng, 'mud', _world_of(fn, (0, -L * .3, .1)), n=6, life=1.2, r0=.25, r1=.8, rise=1.4, density=.8, spread=.6)
    if fight > .55:
        _distant_blasts(rng, era, tod, fight)


def _distant_blasts(rng, era, tod, fight, ymin=60., ymax=170., n=None):
    dur = BAT['dur']
    _lamp()
    for k in range(n if n is not None else int(2 + 6 * fight)):
        y = rng.uniform(ymin, ymax)
        x = rng.uniform(-.9, .9) * y * .55
        Boom(rng, 'dirt' if rng.random() < .75 else 'fire', (x, y, _gz(x, y)), rng.uniform(.2, dur), rng.uniform(1.0, 1.8) * (1 + y / 160.))
    for k in range(rng.randint(1, 2)):
        x = rng.uniform(-90, 90)
        y = rng.uniform(ymin + 20, ymax + 40)
        Plume(rng, 'smoke', still((x, y, _gz(x, y))), n=18, life=9., r0=1.6, r1=7.5, rise=4., density=.8, spread=1.5)


def crew_weapon(rng, era, si, kind, x, y, fight, tgt):
    """Cối 81 mm hoặc súng máy hạng nặng trên giá ba chân, có tổ lính phục vụ, bắn về phía tgt=(x, y): cối có chớp, khói, quả đạn bay vòng cung rồi nổ;
    súng máy có chớp từng loạt và đạn vạch."""
    dur = BAT['dur']
    side = 'a' if si == 0 else 'b'
    z = _gz(x, y)
    yaw = _heading((tgt[0] - x, tgt[1] - y))
    d = _dirv(yaw)
    rt = Vector((d.y, -d.x, 0.))
    P = Vector((x, y, z))
    vehicle(kind, x, y, yaw, z=z, rng=rng, nation=_veh_nation(era, si))

    def crew(off, mode):
        q = P + d * off[0] + rt * off[1]
        qz = _gz(q.x, q.y)
        Troop(rng, era, side, (lambda t, q=q, qz=qz: (Vector((q.x, q.y, qz)), yaw)), mode=mode)
    if kind == 'hmg':
        crew((-1.05, 0.), 'kneel')
        crew((-.55, .85), 'kneel')
        crew((-1.3, -1.1), 'aim')
        tip = P + d * 1.14 + Vector((0, 0, .72))
        tl = _fire_times(rng, fight, dur, n_per_s=.9)
        ts = [a + k * .075 for (a, b) in tl for k in range(int(max(1, (b - a) / .075)))]
        Muzzle([((lambda t, p=tuple(tip): p), ts, .045)], size=.24)
        shots = []
        for i, t in enumerate(ts):
            if i % 3 == 0 and len(shots) < 40:
                shots.append((t, tuple(tip), (tgt[0] + rng.uniform(-6, 6), tgt[1] + rng.uniform(-6, 6), 1.0)))
        if shots:
            Tracer(shots, speed=135., length=3.4, color=(1., .72, .28) if era == 'ww2' else (.55, 1., .5))
        return
    crew((-.35, .95), 'kneel')
    crew((-.50, -.95), 'kneel')
    crew((-1.6, .2), 'aim')
    L, pc, ps = 1.26, math.cos(math.radians(74.)), math.sin(math.radians(74.))
    tip = P + d * (-.30 + pc * L + .0) + Vector((0, 0, .06 + ps * L + .03))
    ts = []
    t = rng.uniform(.4, 1.8)
    while t < dur + 1:
        ts.append(t)
        t += rng.uniform(2.3, 4.0) / max(.5, fight)
    tz = _gz(tgt[0], tgt[1])
    for tt in ts:
        b = (tgt[0] + rng.uniform(-8, 8), tgt[1] + rng.uniform(-8, 8), tz)
        fl = rng.uniform(2.0, 2.8)
        Lob(rng, tuple(tip), b, tt, fl, apex=rng.uniform(24, 34), fire=False, r=.07)
        Boom(rng, 'dirt', b, tt + fl, rng.uniform(1.1, 1.7))
        Plume(rng, 'smoke', (lambda t_, a=tuple(tip): a), n=6, life=3., r0=.5, r1=2.2, rise=.5, density=.5, t_on=tt, t_off=tt + .2)
        Plume(rng, 'dust', (lambda t_, a=(P.x, P.y, z + .3): a), n=6, life=2.4, r0=.8, r1=2.8, rise=.3, density=.5, t_on=tt, t_off=tt + .15)
    Muzzle([((lambda t, p=tuple(tip): p), ts, .07)], size=.45)


def sc_fight(rng, era, tod, fight, var):
    """Bộ binh hai bên bắn nhau: chớp nòng, đạn vạch, đất tung, cối nổ, khói bay."""
    dur = BAT['dur']
    _lamp()
    modern = era in ('ww2', 'vietnam')
    yF, yE = rng.uniform(15, 22), rng.uniform(52, 90)
    sides = (('a', yF, 0., rng.randint(7, 11)), ('b', yE, math.pi, rng.randint(9, 14)))
    lines = [[], []]
    for si, (side, y0, yw, n) in enumerate(sides):
        for i in range(n):
            x = rng.uniform(-24, 24) * (1. if si == 0 else 1.8)
            y = y0 + rng.uniform(-3, 7)
            mode = rng.choice(('aim', 'kneel', 'prone', 'kneel', 'prone'))
            tl = _fire_times(rng, fight, dur)
            tr = Troop(rng, era, side, (lambda t, x=x, y=y, yw=yw: (Vector((x, y, _gz(x, y))), yw + .1 * math.sin(x))), mode=mode, fire=tl)
            if modern:
                _gunflash(tr, rng, tl, rate=rng.choice((8., 9., 11.)))
            lines[si].append((x, y, tl))
    # lính xông lên
    for k in range(rng.randint(2, 4)):
        x = rng.uniform(-18, 18)
        y = yF + rng.uniform(1, 8)
        v = rng.uniform(1.6, 2.6)
        Troop(rng, era, 'a', (lambda t, x=x, y=y, v=v: (Vector((x + .2 * math.sin(t), y + v * t, _gz(x, y + v * t))), 0.)), mode='advance' if globals().get('HAVE_CMU') else 'walk', ph=rng.uniform(0, 1), speed=v)
    if modern:
        shots = []
        for si in (0, 1):
            for (x, y, tl) in lines[si]:
                if rng.random() < .55:
                    for (a, b) in tl[:2]:
                        for j in range(3):
                            t = a + j * .12
                            ox, oy, _t = lines[1 - si][rng.randrange(len(lines[1 - si]))]
                            shots.append((t, (x + .1, y + 1., 1.2), (ox + rng.uniform(-3, 3), oy + rng.uniform(-3, 3), .8)))
        if shots:
            Tracer(shots[:70], speed=120., length=3.6, color=(1., .72, .28) if era == 'ww2' else (.55, 1., .5))
    if modern:                                # vũ khí tổ lái: súng máy hạng nặng, cối
        cx = rng.uniform(-16, 16)
        crew_weapon(rng, era, 0, 'hmg', cx, yF - 1.5, fight, (rng.uniform(-8, 8), yE))
        crew_weapon(rng, era, 0, 'mortar', cx + rng.choice((-1, 1)) * rng.uniform(9, 15), yF - 6.5, fight, (rng.uniform(-10, 10), yE + 6))
        crew_weapon(rng, era, 1, 'hmg', rng.uniform(-28, 28), yE + 2, fight, (rng.uniform(-8, 8), yF))
    for k in range(int(5 + 10 * fight)):      # đạn rơi: đất bắn tung
        side = lines[k % 2]
        if not side:
            continue
        x, y, _t = side[rng.randrange(len(side))]
        Boom(rng, 'small', (x + rng.uniform(-5, 5), y + rng.uniform(-6, 6), _gz(x, y)), rng.uniform(.1, dur), rng.uniform(.8, 1.4))
    for k in range(int(2 + 5 * fight)):       # pháo cối / pháo lớn
        y = rng.uniform(30, 95)
        x = rng.uniform(-30, 30)
        Boom(rng, 'dirt', (x, y, _gz(x, y)), rng.uniform(.2, dur), rng.uniform(1.1, 1.9))
    for k in range(rng.randint(1, 2)):
        x = rng.uniform(-40, 40)
        Plume(rng, 'smoke', still((x, rng.uniform(70, 140), 0.)), n=16, life=8., r0=1.4, r1=6., rise=3., density=.7, spread=1.2, dark=.4)


def sc_tanks(rng, era, tod, fight, var):
    """Xe tăng đánh nhau: tiến lên có bụi / bùn, nổ súng (chớp + khói + đạn), đạn rơi, một chiếc trúng đạn bốc cháy."""
    dur = BAT['dur']
    _lamp()
    side_tanks = [[], []]
    for si in (0, 1):
        n = rng.randint(2, 3)
        for i in range(n):
            x = rng.uniform(-26, 26) if si == 0 else rng.uniform(-45, 45)
            y = rng.uniform(22, 36) if si == 0 else rng.uniform(75, 125)
            yaw = rng.uniform(-.12, .12) + (0. if si == 0 else math.pi)
            sp = rng.uniform(1.0, 2.4) if si == 0 else rng.uniform(.3, 1.2)
            z = _gz(x, y)
            o = vehicle('tank', x, y, yaw, z=z, rng=rng, nation=_veh_nation(era, si))
            L, B = _vehicle_dims(o)
            tip = _veh_muzzle(o)
            side_tanks[si].append(dict(o=o, x=x, y=y, yaw=yaw, sp=sp, L=L, tip=tip, z=z))
    for si in (0, 1):                                   # đường đi trước (để nhắm bắn theo vị trí thật của đối phương)
        for k, d in enumerate(side_tanks[si]):
            hit_t = None
            if si == 1 and k == 0 and fight >= .45:
                hit_t = rng.uniform(1.0, max(1.2, dur * .55))
            v0 = straight((d['x'], d['y'], d['z']), d['yaw'], d['sp'], rol=.012, pit=.01, ph=rng.uniform(0, 6.28), z_amp=.05)
            d['hit_t'] = hit_t
            d['fn'] = (lambda t, v0=v0, th=hit_t: v0(min(t, th + .6))) if hit_t is not None else v0
            Mover(d['o'], d['fn'])
    for si in (0, 1):
        foes = side_tanks[1 - si]
        for k, d in enumerate(side_tanks[si]):
            base, hit_t = d['fn'], d['hit_t']
            off = hit_t if hit_t is not None else 1e9
            Plume(rng, 'dust', _world_of(base, (0, -d['L'] * .5, .6)), n=14, life=3.8, r0=.9, r1=3.8, rise=.4, density=.5, spread=1., t_off=off)
            Plume(rng, 'mud', _world_of(base, (0, -d['L'] * .3, .15)), n=7, life=1.3, r0=.3, r1=.9, rise=1.5, density=.85, spread=.7, t_off=off)
            Plume(rng, 'smoke', _world_of(base, (0, -d['L'] * .45, 1.9)), n=8, life=3., r0=.35, r1=1.5, rise=.8, density=.3, spread=.3)
            if hit_t is not None:
                sw = _world_of(base, (0, 0, 2.0))
                Plume(rng, 'smoke', sw, n=22, life=8., r0=1.1, r1=6., rise=3.4, density=.92, t_on=hit_t, spread=1.0)
                Plume(rng, 'fire', sw, n=9, life=1.0, r0=.6, r1=2.2, rise=2., density=.95, t_on=hit_t, fire=True, spread=.8)
                Boom(rng, 'fire', sw(hit_t), hit_t, 1.2)
            times = []
            t = rng.uniform(.4, 2.2)
            while t < dur + 1:
                if hit_t is None or t < hit_t - .2:
                    times.append(t)
                t += rng.uniform(2.6, 5.2) / max(.5, fight)
            wm = _world_of(base, d['tip'])
            shots = []
            for tt in times:
                fd = foes[rng.randrange(len(foes))]
                a = wm(tt)
                b = Vector(fd['fn'](tt + .3)[0]) + Vector((rng.uniform(-3, 3), rng.uniform(-3, 3), 1.2))
                shots.append((tt, tuple(a), tuple(b)))
                Boom(rng, 'small', a, tt, .9, smoke=False)
                Plume(rng, 'smoke', lambda t_, a=tuple(a): a, n=5, life=3., r0=.8, r1=3.2, rise=.5, density=.5, t_on=tt, t_off=tt + .15)
                Boom(rng, 'dirt' if rng.random() < .6 else 'fire', b - Vector((0, 0, 1.0)), tt + (b - a).length / 260., rng.uniform(1.0, 1.6))
            if shots:
                Tracer(shots, speed=260., length=6., color=(1., .6, .2))
            if times:
                Muzzle([(wm, times, .09)], size=1.9)
    # bộ binh đi theo xe tăng (phía bạn)
    for i in range(rng.randint(4, 8)):
        x = rng.uniform(-22, 22)
        y = rng.uniform(16, 26)
        Troop(rng, era, 'a', (lambda t, x=x, y=y: (Vector((x + .2 * math.sin(t * .7), y + 1.4 * t, _gz(x, y + 1.4 * t))), 0.)), mode='walk', ph=rng.uniform(0, 1), speed=1.4)
    for k in range(int(3 + 6 * fight)):
        y = rng.uniform(40, 130)
        x = rng.uniform(-60, 60)
        Boom(rng, 'dirt', (x, y, _gz(x, y)), rng.uniform(.2, dur), rng.uniform(1.0, 1.7))


def sc_shell(rng, era, tod, fight, var):
    """Pháo kích: đạn nổ (khớp giờ tiếng pháo nếu có), pháo bắn lùi, cột khói cháy."""
    dur = BAT['dur']
    _lamp()
    ft = (BAT.get('sc') or {}).get('fxTimes') or []
    times = [float(x) for x in ft] if ft else []
    n = int(5 + 10 * fight)
    while len(times) < n:
        times.append(rng.uniform(.1, dur))
    for t in times:
        y = rng.uniform(26, 110)
        x = rng.uniform(-.8, .8) * (y * .5 + 6)
        Boom(rng, 'dirt' if rng.random() < .7 else 'fire', (x, y, _gz(x, y)), t, rng.uniform(1.1, 2.0) * (1 + y / 180.))
    for k in range(rng.randint(2, 4)):
        x = rng.uniform(-70, 70)
        y = rng.uniform(40, 130)
        Plume(rng, 'smoke', still((x, y, _gz(x, y))), n=20, life=10., r0=1.6, r1=8., rise=4.2, density=.85, spread=1.6, dark=.28, fade_in=.05)
        Plume(rng, 'fire', still((x, y, _gz(x, y) + .6)), n=6, life=.8, r0=.9, r1=2.4, rise=1.2, density=.9, fire=True, spread=1.2)
    if era in ('ww2', 'vietnam'):
        for i in range(rng.randint(1, 2)):                      # pháo của ta bắn lùi
            x = rng.uniform(-24, 24)
            y = rng.uniform(22, 38)
            z = _gz(x, y)
            o = vehicle('howitzer', x, y, rng.uniform(-.15, .15), z=z, rng=rng, nation=_veh_nation(era, 0))
            tip = _veh_muzzle(o)
            wm = _world_of(lambda t, p=(x, y, z), yw=o.rotation_euler.z: (Vector(p), yw, 0, 0), tip)
            ts = []
            t = rng.uniform(.5, 2.5)
            while t < dur + 1:
                ts.append(t)
                t += rng.uniform(3., 5.5) / max(.5, fight)
            for tt in ts:
                a = wm(tt)
                Boom(rng, 'small', a, tt, 1.1, smoke=False)
                Plume(rng, 'smoke', lambda t_, a=tuple(a): a, n=6, life=3.5, r0=.9, r1=3.6, rise=.5, density=.55, t_on=tt, t_off=tt + .2)
                Plume(rng, 'dust', lambda t_, a=(a[0], a[1], z + .3): a, n=6, life=2.6, r0=1.2, r1=4., rise=.3, density=.5, t_on=tt, t_off=tt + .15)
            Muzzle([(wm, ts, .08)], size=1.7)


def sc_airraid(rng, era, tod, fight, var):
    """Phòng không: pháo cao xạ bắn đạn vạch lên trời, máy bay lướt qua, một chiếc trúng đạn bốc khói rơi xuống nổ (Việt Nam: tên lửa SAM)."""
    dur = BAT['dur']
    _lamp()
    gz = lambda x, y: _gz(x, y)
    planes = []
    n = rng.randint(2, 3)
    dxp = rng.choice((-1, 1))
    for i in range(n):
        y = rng.uniform(110, 210)
        z = y * rng.uniform(.14, .2)
        t0 = rng.uniform(.4, max(.8, dur * .6))
        yaw = _heading((dxp, 0))
        sp = rng.uniform(55, 85)
        jet = era == 'vietnam'
        base = plane_fn((rng.uniform(-30, 30), y, z), yaw, sp, t0 + 1.0, rol=.15, pit=.02, ph=rng.uniform(0, 6.28), zamp=.8)
        o = vehicle('fighter' if i or jet else rng.choice(('fighter', 'bomber')), 0, y, yaw, z=z, rng=rng, nation=_veh_nation(era, 1), **({'jet': True} if jet else {}))
        fn, t_end = base, None
        if i == 0 and fight >= .45:
            th = t0 + 1.2
            fn, t_imp = crash_path(base, th, 0., spin=2.6)
            t_end = t_imp
            smoke_trail(rng, fn, (0, -2.4, .6), t_on=th, size=1.5)
            pi = fn(th)[0]
            Boom(rng, 'fire', pi, th, 1.3)
            pc = fn(t_imp)[0]
            Boom(rng, 'fire', (pc.x, pc.y, _gz(pc.x, pc.y)), t_imp, 2.8)
            Plume(rng, 'smoke', still((pc.x, pc.y, _gz(pc.x, pc.y) + 1.)), n=22, life=10., r0=2., r1=9., rise=4., density=.9, t_on=t_imp, spread=2.)
            Plume(rng, 'fire', still((pc.x, pc.y, _gz(pc.x, pc.y) + .6)), n=8, life=.9, r0=1.2, r1=3., rise=1.6, density=.95, t_on=t_imp, fire=True, spread=1.5)
        Mover(o, fn, t_end=t_end)
        planes.append((o, fn, t0))
    guns = []
    for i in range(rng.randint(2, 3)):
        x = rng.uniform(-22, 22)
        y = rng.uniform(20, 42)
        o, tips = aa_gun(rng, x, y, rng.uniform(-.4, .4), z=gz(x, y))
        guns.append((o, tips))
    for gi, (o, tips) in enumerate(guns):
        o_, fn, t0 = planes[gi % len(planes)]
        aa_fire(rng, tips, lambda t, f=fn: f(t)[0], [t0 - .9 + rng.uniform(0, .5), t0 + .6, t0 + 1.9], per=7, gap=.085)
    if era == 'ww2':
        for k in range(int(5 + 12 * fight)):
            o, fn, t0 = planes[rng.randrange(len(planes))]
            t = rng.uniform(.1, dur)
            p = fn(t)[0] + Vector((rng.uniform(-12, 12), rng.uniform(-10, 10), rng.uniform(-10, 10)))
            Boom(rng, 'air', p, t, rng.uniform(.9, 1.7), smoke=False)
    else:
        for k in range(int(1 + 2 * fight)):
            o, fn, t0 = planes[rng.randrange(len(planes))]
            lx, ly = rng.uniform(-40, 40), rng.uniform(40, 80)
            tl = rng.uniform(.2, dur * .6)
            Rocket(rng, Vector((lx, ly, gz(lx, ly))), Vector(fn(tl + 2.0)[0]), tl, 2.0, loft=.06, body=1.8, boom=('fire', 1.3))
    _distant_blasts(rng, era, tod, fight * .6, 70., 180., n=int(1 + 3 * fight))


def sc_siege(rng, era, tod, fight, var):
    """Cổ đại / trung cổ: mưa tên, đá và bình lửa bay vòng cung, hai hàng giáo tiến lên, tháp công thành xê dịch."""
    dur = BAT['dur']
    dx = BAT.setdefault('dx', rng.choice((-1, 1)))
    _lamp()
    for si, (side, y0, yw) in enumerate((('a', rng.uniform(15, 22), 0.), ('b', rng.uniform(60, 90), math.pi))):
        n = rng.randint(10, 15)
        for i in range(n):
            x = rng.uniform(-26, 26) * (1 if si == 0 else 1.7)
            y = y0 + rng.uniform(-3, 7)
            v = rng.uniform(.5, 1.1) * (1 if si == 0 else -1)
            Troop(rng, era, side, (lambda t, x=x, y=y, v=v, yw=yw: (Vector((x, y + v * t, _gz(x, y + v * t))), yw)), mode='walk', ph=rng.uniform(0, 1), speed=abs(v) + .4)
    shots = []
    for k in range(int(14 + 24 * fight)):
        t0 = rng.uniform(.1, dur)
        if k % 2:
            a = (rng.uniform(-24, 24), rng.uniform(16, 26), 1.6)
            b = (rng.uniform(-40, 40), rng.uniform(70, 100), .5)
        else:
            a = (rng.uniform(-40, 40), rng.uniform(70, 100), 1.6)
            b = (rng.uniform(-24, 24), rng.uniform(20, 30), .5)
        shots.append((t0, a, b))
    Tracer(shots, speed=48., length=1.8, color=(1., .72, .35), arc=2.4)
    for k in range(int(2 + 3 * fight)):
        t0 = rng.uniform(.2, max(.5, dur - 1.8))
        a = (rng.uniform(-25, 25), rng.uniform(16, 24), 1.5)
        b = (rng.uniform(-30, 30), rng.uniform(60, 90), 0.)
        Lob(rng, a, b, t0, 1.6, apex=16.)
        Boom(rng, 'dirt' if rng.random() < .6 else 'fire', b, t0 + 1.6, rng.uniform(1.0, 1.6))
    for kd in ('siege_tower', 'ram'):
        if rng.random() < .6:
            x = rng.uniform(-40, 40)
            y = rng.uniform(52, 78)
            z = _gz(x, y)
            o = vehicle(kd, x, y, math.pi + rng.uniform(-.1, .1), z=z, rng=rng, nation=_veh_nation(era, 1))
            Mover(o, straight((x, y, z), o.rotation_euler.z, .9, z_amp=.02))
    for k in range(rng.randint(1, 3)):
        x = rng.uniform(-60, 60)
        y = rng.uniform(50, 110)
        Plume(rng, 'smoke', still((x, y, _gz(x, y))), n=16, life=9., r0=1.2, r1=5., rise=3.4, density=.8, spread=1.1)
        Plume(rng, 'fire', still((x, y, _gz(x, y) + .5)), n=6, life=.8, r0=.7, r1=1.8, rise=1., density=.9, fire=True, spread=.9)


# ================================================================================================ SÂN BAY / BỜ BIỂN ĐỔ BỘ / SÔNG
_NP = {}


def build_airfield_b(tod, rng, era, var):
    ok = _NP['airfield'](tod, rng, era, var)
    fight = BAT.get('fight', .5)
    dx = rng.choice((-1, 1))
    BAT['dx'] = dx
    if fight >= .5:
        sc_airraid(rng, era, tod, fight, var)
    else:
        sc_march(rng, era, tod, fight, var)
    # xe chạy trên đường băng + bụi
    kd = 'jeep' if rng.random() < .5 else 'truck'
    x, y = -dx * 40, rng.uniform(26, 38)
    o = vehicle(kd, x, y, _heading((dx, 0)), z=_gz(x, y), rng=rng, nation=_veh_nation(era, 0))
    L, B = _vehicle_dims(o)
    fn = straight((x, y, _gz(x, y)), _heading((dx, 0)), rng.uniform(5, 8), rol=.01, pit=.01, z_amp=.04)
    Mover(o, fn)
    Plume(rng, 'dust', _world_of(fn, (0, -L * .5, .5)), n=14, life=3.6, r0=.8, r1=3.6, rise=.35, density=.55, spread=.8)
    return ok


def build_beach_b(tod, rng, era, var):
    reg = 'ocean' if era != 'vietnam' else 'tropical'
    BAT['region'], BAT['region_name'] = SEA_REGIONS[reg], reg
    n0 = len(VEHS)
    ok = _NP['landing'](tod, rng, era, var)
    fight = BAT.get('fight', .5)
    dur = BAT['dur']
    modern = era in ('ww2', 'vietnam')
    zb = -.6
    _roll_fn(.008, rng.uniform(0, 6.28), .6)
    # tàu đổ bộ lao vào bờ, tàu lớn ở xa bắn yểm trợ
    for i in range(rng.randint(2, 4)):
        kd = 'landing_craft' if modern else rng.choice(('longship', 'galley'))
        x = rng.uniform(-60, 60)
        y = rng.uniform(70, 150)
        o, fn = add_ship(rng, kd, x, y, _heading((rng.uniform(-.25, .25), -1)), rng.uniform(3, 6), zb + .35, _veh_nation(era, 0), side_hex='9A3B35', fight=0, stormy=1.0)
    if modern and fight >= .5:
        for k in range(int(6 + 8 * fight)):
            x = rng.uniform(-70, 70)
            y = rng.uniform(35, 75)
            Boom(rng, 'water', (x, y, zb), rng.uniform(.1, dur), rng.uniform(.9, 1.6), smoke=False)
        sc_fight(rng, era, tod, fight, var)
    else:
        sc_march(rng, era, tod, fight, var)
    return ok


def build_river_b(tod, rng, era, var):
    BAT['region'], BAT['region_name'] = SEA_REGIONS['delta'], 'delta'
    ok = _NP['river'](tod, rng, era, var)
    fight = BAT.get('fight', .5)
    dem = _spec_of().get('demolish')
    if era not in ('ancient', 'fiction') and (dem == 'bridge' or rng.random() < .5):
        old = bpy.data.objects.get('Bridge')    # thay cầu gỗ ván bằng cầu thép / bê tông có trụ thật
        bxs = rng.choice((-1, 1)) * rng.uniform(14, 18)   # đủ xa để khối đắp dẫn lên cầu (cao ~3 m, rộng ~15 m) không đè lên chỗ nhân vật và máy quay
        try:
            if demo_bridge(rng, bxs, era, dem == 'bridge') and old is not None:
                bpy.data.objects.remove(old, do_unlink=True)
        except Exception as _e:
            import traceback
            print('BRIDGE_FAIL', _e, traceback.format_exc().splitlines()[-3:], flush=True)
    if dem == 'road':
        road_cut(rng, era, y=rng.uniform(-2., 1.))
    dur = BAT['dur']
    dx = rng.choice((-1, 1))
    BAT['dx'] = dx
    kd = 'patrol_boat' if era in ('ww2', 'vietnam') else 'longship'
    for i in range(rng.randint(1, 2)):
        add_ship(rng, kd, -dx * (35 + i * 30), rng.uniform(8.5, 11.), _heading((dx, 0)), rng.uniform(3, 5.5), -.55 + .25, _veh_nation(era, 0), side_hex='9A3B35', fight=fight, stormy=.4)
    if era in ('vietnam', 'ww2'):
        add_ship(rng, 'sampan', rng.uniform(-30, 30), rng.uniform(9, 12), rng.uniform(-3.1, 3.1), rng.uniform(.5, 1.1), -.35, 'vn', wake=False, stormy=.3)
    if fight >= .5:
        sc_fight(rng, era, tod, fight, var)
    else:
        sc_march(rng, era, tod, fight, var)
    return ok


# ================================================================================================ NỀN CHUNG: GIÓ, CHIM, MÂY, KHÓI
_smoke_col_prev = smoke_col


def smoke_col(x, y, rng, h=9, w=1.4, *a, **k):
    """Cột khói chuyển động (các khối mờ trôi, nở và nhạt dần, bám gió), thay cho chuỗi cầu tĩnh."""
    X, Y = x * 1.3, max(y, 46.) + (abs(x) * 7 % 11)
    Plume(rng, 'smoke', still((X, Y, _gz(X, Y) + .4)), n=int(22 + h * 2.6), life=max(6., h * 1.1), r0=1.35 * w, r1=4.6 * w, rise=1.9 + h * .08, density=.7, spread=1.0 * w, fade_in=.04, dark=.2)


_fire_toy = fire


# ------------------------------------------------------------------------------------------------ lửa quay thật (assets/env/fx/fire_luma.mp4)
def _fire_clip_mat(variant):
    """Vật liệu lửa từ clip lửa thật (cắt, lấy độ sáng, đổi sang màu lửa): cộng sáng lên nền, nhịp phát theo khung hình của cảnh."""
    def mk():
        path = ENV / 'fx' / 'fire_luma.mp4'
        if not path.is_file():
            return None
        try:
            img = _cache(('fxclip_img',), lambda: bpy.data.images.load(str(path)))
            img.colorspace_settings.name = 'Non-Color'
        except Exception as _e:
            print('FIRECLIP_FAIL', _e, flush=True)
            return None
        m = bpy.data.materials.new('bfireclip%d' % variant)
        m.use_nodes = True
        nt = m.node_tree
        N, L = nt.nodes.new, nt.links.new
        for n_ in list(nt.nodes):
            if n_.type != 'OUTPUT_MATERIAL':
                nt.nodes.remove(n_)
        out = next(n_ for n_ in nt.nodes if n_.type == 'OUTPUT_MATERIAL')
        tc = N('ShaderNodeTexCoord')
        mp = N('ShaderNodeMapping')
        flip = variant % 2 == 1
        mp.inputs['Scale'].default_value = (-1. if flip else 1., 1., 1.)
        mp.inputs['Location'].default_value = (1. if flip else 0., 0., 0.)
        L(tc.outputs['UV'], mp.inputs['Vector'])
        ti = N('ShaderNodeTexImage')
        ti.image = img
        ti.interpolation = 'Linear'
        ti.extension = 'EXTEND'
        iu = ti.image_user
        iu.frame_start = 1
        iu.frame_duration = 300
        iu.frame_offset = (variant * 97) % 300
        iu.use_cyclic = True
        iu.use_auto_refresh = True
        L(mp.outputs['Vector'], ti.inputs['Vector'])
        bw = N('ShaderNodeRGBToBW')
        L(ti.outputs['Color'], bw.inputs['Color'])
        pw = N('ShaderNodeMath')
        pw.operation = 'POWER'
        pw.inputs[1].default_value = 1.25
        L(bw.outputs[0], pw.inputs[0])
        cr = N('ShaderNodeValToRGB')
        el = cr.color_ramp.elements
        el[0].position, el[0].color = .02, (0., 0., 0., 1.)
        el[1].position, el[1].color = 1., (1., .93, .62, 1.)
        e2 = el.new(.28)
        e2.color = (.50, .06, .0, 1.)
        e3 = el.new(.52)
        e3.color = (1., .34, .03, 1.)
        e4 = el.new(.76)
        e4.color = (1., .66, .12, 1.)
        L(pw.outputs[0], cr.inputs['Fac'])
        sp = N('ShaderNodeSeparateXYZ')
        L(tc.outputs['UV'], sp.inputs['Vector'])
        mu = N('ShaderNodeMath')              # mép ảnh mờ dần để không lộ đường cắt
        mu.operation = 'MINIMUM'
        mu.inputs[1].default_value = 1.
        L(sp.outputs['X'], mu.inputs[0])
        ox = N('ShaderNodeMath')
        ox.operation = 'SUBTRACT'
        ox.inputs[0].default_value = 1.
        L(sp.outputs['X'], ox.inputs[1])
        mn = N('ShaderNodeMath')
        mn.operation = 'MINIMUM'
        L(sp.outputs['X'], mn.inputs[0])
        L(ox.outputs[0], mn.inputs[1])
        fx = N('ShaderNodeMapRange')
        fx.inputs['From Max'].default_value = .16
        fx.clamp = True
        L(mn.outputs[0], fx.inputs['Value'])
        oy = N('ShaderNodeMath')
        oy.operation = 'SUBTRACT'
        oy.inputs[0].default_value = 1.
        L(sp.outputs['Y'], oy.inputs[1])
        fy = N('ShaderNodeMapRange')
        fy.inputs['From Max'].default_value = .20
        fy.clamp = True
        L(oy.outputs[0], fy.inputs['Value'])
        em_ = N('ShaderNodeMath')
        em_.operation = 'MULTIPLY'
        L(fx.outputs['Result'], em_.inputs[0])
        L(fy.outputs['Result'], em_.inputs[1])
        st = N('ShaderNodeMath')
        st.operation = 'MULTIPLY'
        L(pw.outputs[0], st.inputs[0])
        L(em_.outputs[0], st.inputs[1])
        ks = N('ShaderNodeMath')
        ks.operation = 'MULTIPLY'
        ks.inputs[1].default_value = 20.
        L(st.outputs[0], ks.inputs[0])
        eo = N('ShaderNodeEmission')
        L(cr.outputs['Color'], eo.inputs['Color'])
        L(ks.outputs[0], eo.inputs['Strength'])
        tr = N('ShaderNodeBsdfTransparent')
        ad = N('ShaderNodeAddShader')
        L(eo.outputs[0], ad.inputs[0])
        L(tr.outputs[0], ad.inputs[1])
        L(ad.outputs[0], out.inputs['Surface'])
        try:
            m.surface_render_method = 'BLENDED'
        except Exception:
            pass
        return m
    return _cache(('fxclip_mat', variant), mk)


def _fire_clip_board(x, y, z, size, variant):
    """Mặt phẳng luôn quay về máy quay, chân đặt ở đống lửa, dán clip lửa thật."""
    m = _fire_clip_mat(variant)
    if m is None:
        return False
    w = 1.30 * size
    h = 1.46 * size
    me = bpy.data.meshes.new('fireclip')
    me.from_pydata([(-.5, 0, 0), (.5, 0, 0), (.5, 1, 0), (-.5, 1, 0)], [], [(0, 1, 2, 3)])
    uv = me.uv_layers.new()
    for k, u in enumerate(((0, 0), (1, 0), (1, 1), (0, 1))):
        uv.data[k].uv = u
    me.materials.append(m)
    o = bpy.data.objects.new('FireClip', me)
    S.collection.objects.link(o)
    o.location = (x, y, z)
    o.scale = (w, h, 1.)
    try:
        o.visible_shadow = False
    except Exception:
        pass
    c = o.constraints.new('TRACK_TO')
    c.target = S.camera
    c.track_axis = 'TRACK_Z'
    c.up_axis = 'UP_Y'
    return True


class Flicker:
    """Ánh lửa chập chờn: độ sáng đèn lửa dao động nhanh, không đứng yên."""

    def __init__(s, lamp, base, tag):
        s.lamp, s.base, s.tag = lamp, base, tag

    def update(s, t):
        k = .80 + .14 * math.sin(t * 11.3 + s.tag) + .08 * math.sin(t * 27.1 + s.tag * 1.7) + .06 * math.sin(t * 5.1 + s.tag * .6)
        s.lamp.data.energy = s.base * k


def fire(x, y, z, size=1., strength=22., lamp=360.):
    """Đống lửa / đuốc: lưỡi lửa bốc lên thật + khói, đặt trên đống củi cháy dở và vòng đá — thay cho mấy hình nón phát sáng của bản cũ."""
    rng = random.Random(int(abs(x * 131 + y * 71 + z * 17) * 100) % 99991)
    zz = z + (_gz(x, y) if z < .5 else 0.)
    p = (x, y, zz + .06)
    real = False
    try:
        real = _fire_clip_board(x, y, zz + .02, size, 0) and _fire_clip_board(x + .05 * size, y - .04 * size, zz + .02, size * .86, 1)
    except Exception as _e:
        print('FIRECLIP_FAIL', _e, flush=True)
    Plume(rng, 'fire', still(p), n=12, life=.8, r0=.40 * size, r1=.16 * size, rise=1.05 * size, density=.7 if real else .95, fire=True, spread=.20 * size)
    Plume(rng, 'fire', still((x, y, zz + .25 * size)), n=5, life=1.7, r0=.10 * size, r1=.04 * size, rise=1.5 * size, density=1., fire=True, spread=.55 * size)   # tàn lửa bay lên
    Plume(rng, 'smoke', still((x, y, zz + .9 * size)), n=10, life=4.5, r0=.4 * size, r1=1.6 * size, rise=1.1, density=.45, spread=.3 * size)
    if z < .5:
        mb = MB()
        wood = wmat('charwood', '2A2018', .92)
        stone = wmat('hearthstone', '6A675F', .9)
        for i in range(5):
            a = rng.uniform(0, 6.28) + i * 1.25
            ca, sa = math.cos(a), math.sin(a)
            mb.cyl((x + ca * .50 * size, y + sa * .50 * size, zz + .06), (x - ca * .12 * size, y - sa * .12 * size, zz + .34 * size), .05 * size, .04 * size, m=wood, seg=7)
        for i in range(9):
            a = 6.2832 * i / 9 + rng.uniform(-.2, .2)
            mb.sph((x + math.cos(a) * .62 * size, y + math.sin(a) * .62 * size, zz + .07), .11 * size, m=stone, seg=7, sc=(1., 1., .65))
        mb.obj('Hearth', smooth_=True, bevel=.0)
    lt_ = point_light('fire ' + str(x), (x, y - .4, zz + .6 * size), lamp, (1, .58, .28), .2)
    _add(Flicker(lt_, lamp, rng.random() * 40.))


def _wind_setup(rng, wk, tod):
    dxw = rng.choice((-1, 1))
    strong = wk in ('rain', 'snow') or rng.random() < .25
    BAT['wind'] = Vector((dxw * rng.uniform(1.0, 2.0) * (1.8 if strong else 1.), rng.uniform(.1, .8), 0.))
    BAT['gust'] = 1.7 if strong else 1.0


def _ambient(rng, k, tod, era, fight):
    dx = BAT.get('dx') or rng.choice((-1, 1))
    if k not in ('sea', 'sky') and tod != 'night':
        if fight < .8 and rng.random() < .7:
            Flock(rng, rng.randint(4, 9), (-dx * rng.uniform(40, 70), rng.uniform(30, 90), rng.uniform(12, 26)), (dx * rng.uniform(4, 8), 0, 0))
        CloudBank(rng, rng.randint(4, 7), (360, 1200), (70, 240), (1.5, 4.5), ang=(8., 20.))


def _intensity(sc):
    if not sc:
        return .5
    fx = sc.get('fx') or ''
    poses = [k.get('pose', '') for a in sc.get('actors', []) for k in a.get('keys', [])]
    f = {'gunfire': .95, 'shelling': 1.0, 'smoke': .6}.get(fx, 0.)
    b = (sc.get('war') or {}).get('battle')
    if b == 'quiet':
        return .2
    if b and b != 'march':
        f = max(f, .85)
    if any(p in FIRES or p in AIMS or p in ('throw_grenade', 'hit_dirt', 'crawl', 'run_fire') for p in poses):
        f = max(f, .85)
    return f if f > 0 else .3


def _pick_pool(k, era, fight, rng, var):
    if era in ('ancient', 'fiction'):
        if k in ('battlefield', 'fortress', 'ruins', 'trench', 'hamlet', 'mountain', 'desert', 'snow', 'jungle') and fight >= .5:
            return sc_siege
        return sc_march
    if fight < .5:
        return sc_march
    pools = {'battlefield': (sc_fight, sc_tanks, sc_shell, sc_airraid), 'trench': (sc_fight, sc_shell), 'ruins': (sc_shell, sc_tanks, sc_fight),
             'fortress': (sc_shell, sc_airraid, sc_fight), 'warcamp': (sc_march, sc_shell, sc_airraid), 'jungle': (sc_fight, sc_march, sc_shell),
             'hamlet': (sc_fight, sc_tanks, sc_shell), 'mountain': (sc_march, sc_airraid, sc_shell), 'desert': (sc_tanks, sc_march, sc_airraid), 'snow': (sc_march, sc_tanks, sc_fight)}
    pool = pools.get(k, (sc_march, sc_shell))
    return pool[(var + rng.randrange(len(pool))) % len(pool)]


_BY_BATTLE = {'infantry': 'sc_fight', 'armor': 'sc_tanks', 'shelling': 'sc_shell', 'air': 'sc_airraid', 'march': 'sc_march', 'siege': 'sc_siege',
              'naval': 'sc_shell'}   # trận biển mà nơi quay ở trên bờ: pháo từ tàu bắn vào


def _spec_of():
    return (BAT.get('sc') or {}).get('war') or {}


def _pick(k, era, fight, rng, var):
    sp = _spec_of()           # kịch bản ghi rõ kiểu trận của cảnh thì làm đúng như thế
    b = sp.get('battle')
    old = era in ('ancient', 'fiction')
    if not b and not old:
        vs = sp.get('vehicles') or ()
        b = 'armor' if 'tank' in vs else 'air' if ('plane' in vs or 'helicopter' in vs) else ''
    if b:
        if old and b in ('armor', 'air', 'shelling', 'infantry'):
            b = 'siege'
        if not old and b == 'siege':
            b = 'shelling'
        fn = globals().get(_BY_BATTLE.get(b, ''))
        if fn:
            return fn
    return _pick_pool(k, era, fight, rng, var)


def battle_populate(k, tod, rng, era, var):
    fight = BAT['fight']
    _f0 = os.environ.get('BAT_FORCE')          # chỉ để thử nghiệm: chạy đúng một kịch bản
    if _f0 and _f0 in ('sc_showcase', 'sc_fire') and _f0 in globals():
        globals()[_f0](rng, era, tod, fight, var)
        return
    if k in ('sea', 'sky', 'airfield', 'landing', 'river'):
        _ambient(rng, k, tod, era, fight)       # các nơi này đã dựng kịch bản riêng trong hàm build_*
        return
    sp = _spec_of()
    if sp.get('battle') == 'quiet' or sp.get('troops') == 'none':
        BAT['scen'] = 'quiet'                   # cảnh yên ắng / chờ đợi: không đánh nhau, chỉ trời, chim, mây, khói xa
        if sp.get('troops') != 'none' and rng.random() < .5:
            sc_march(rng, era, tod, .2, var)
        _ambient(rng, k, tod, era, .2)
        return
    fn = _pick(k, era, fight, rng, var)
    _force = os.environ.get('BAT_FORCE')       # chỉ để thử nghiệm
    if _force and _force in globals():
        fn = globals()[_force]
    BAT['scen'] = fn.__name__
    fn(rng, era, tod, fight, var)
    if sp.get('demolish') in ('road', 'bridge') and era not in ('ancient', 'fiction'):
        road_cut(rng, era)                      # kịch bản ghi phá đường (hoặc phá cầu mà nơi quay không có sông): đánh sập đoạn đường
    if fight >= .5 and fn is not sc_shell and fn is not sc_march:
        _distant_blasts(rng, era, tod, fight, n=int(1 + 3 * fight))
    many = sp.get('troops') == 'many'
    if fn is not sc_march and (many or (sp.get('troops') != 'few' and rng.random() < .35)):
        sc_march(rng, era, tod, .3, var)        # thêm một toán lính hành quân / tiếp viện phía sau
    if many and fight >= .5:
        _distant_blasts(rng, era, tod, fight, n=2)
    _ambient(rng, k, tod, era, fight)


_war_env_b = war_env


def war_env(k, tod, rng):
    sc = globals().get('BAT_SC')
    wk = (scene_weather(sc) if 'scene_weather' in globals() else weather_kind(T.get('weather', ''))) if sc is not None else ''
    BAT.update(sc=sc, tod=tod, era=ERA or 'fiction', place=k, wk=wk, dur=max(2., (sc['t1'] - sc['t0'])) if sc else 8.)
    BAT['fight'] = _intensity(sc)
    _wind_setup(rng, wk, tod)
    ok = _war_env_b(k, tod, rng)
    if ok:
        try:
            var = (ENV_VISIT + rng.randrange(9)) % 3
            battle_populate(k, tod, rng, ERA or 'fiction', var)
        except Exception as _e:
            import traceback
            print('BATTLE_FAIL', k, _e, traceback.format_exc().splitlines()[-4:], flush=True)
        try:
            _collect_sway()
        except Exception as _e:
            print('SWAY_FAIL', _e, flush=True)
        if BAT['booms']:
            _lamp()
    return ok


for _k, _f in (('sea', build_sea), ('sky', build_sky)):
    NEW_PLACES[_k] = _f
for _k, _f in (('airfield', build_airfield_b), ('landing', build_beach_b), ('river', build_river_b)):
    _NP[_k] = NEW_PLACES[_k]
    NEW_PLACES[_k] = _f


# ================================================================================================ GỌI MỖI KHUNG HÌNH
def battle_update(t):
    for it in BAT['items']:
        try:
            it.update(t)
        except Exception as _e:
            if not BAT.get('_err'):
                BAT['_err'] = 1
                print('BATTLE_UPDATE_FAIL', type(it).__name__, _e, flush=True)
    lamp = BAT.get('lamp')
    if lamp is not None and BAT['booms']:
        g, b = max(((b.glow(t), b) for b in BAT['booms']), key=lambda x: x[0])
        lamp.data.energy = 4200. * g * (1. + 3. * min(1.5, b.size))       # đèn chớp đặt ngay tại vụ nổ đang sáng nhất: ánh lửa hắt lên đất, lính
        if g > 0.:
            lamp.location = (b.pos[0], b.pos[1], b.pos[2] + 1.5 * b.size)


def battle_shake(t):
    return sum(b.shake(t) for b in BAT['booms']) if BAT['booms'] else 0.


def battle_roll(gt):
    f = BAT.get('cam_roll')
    return f(gt) if f else 0.


# ================================================================================================ LÍNH THẬT Ở NỀN: nướng (bake) từ mô hình người thật rồi dùng lại
_CROWD = {}


def _bake_actor(actor, keep_ratio=.07):
    """Gộp mọi phần nhìn thấy của người (thân, quần áo, giày, mũ, ba lô, súng) đang ở tư thế hiện tại thành MỘT mesh nhẹ, tọa độ cục bộ của người."""
    base = actor.o
    parts = []

    def walk(o):
        for c in o.children:
            parts.append(c)
            walk(c)
    walk(base)
    for extra in (actor.rifle,):
        if extra is not None and extra not in parts:
            parts.append(extra)
            walk(extra)
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    binv = base.matrix_world.inverted()
    tmp = []
    for o in parts:
        if o.type != 'MESH' or o.hide_render or o.get('muse_part') in ('eyes', 'eyelashes', 'eyebrows'):
            continue
        if o.get('muse_part') == 'hair' and o.hide_render:
            continue
        n0 = len(o.data.polygons)
        part = o.get('muse_part', '')
        goal = {'body': 1500., 'uniform': 1100., 'boots': 350., 'hair': 300.}.get(part, 700. if not part.startswith('helmet') else 600.)
        mod = None
        if n0 > goal * 1.15:
            mod = o.modifiers.new('crowd_dec', 'DECIMATE')
            mod.ratio = max(.01, min(1., goal / n0))
            mod.use_collapse_triangulate = True
        dg = bpy.context.evaluated_depsgraph_get()
        eo = o.evaluated_get(dg)
        me = bpy.data.meshes.new_from_object(eo, preserve_all_data_layers=False, depsgraph=dg)
        me.transform(binv @ o.matrix_world)
        if mod is not None:
            o.modifiers.remove(mod)
        if len(me.polygons):
            t = bpy.data.objects.new('crowd_tmp', me)
            S.collection.objects.link(t)
            tmp.append(t)
        else:
            bpy.data.meshes.remove(me)
    if not tmp:
        return None
    for ob in bpy.context.view_layer.objects:
        ob.select_set(False)
    for t in tmp:
        t.select_set(True)
    bpy.context.view_layer.objects.active = tmp[0]
    with bpy.context.temp_override(active_object=tmp[0], selected_editable_objects=tmp, selected_objects=tmp, object=tmp[0]):
        bpy.ops.object.join()
    out = tmp[0]
    me = out.data
    me.name = 'crowd_mesh'
    bpy.data.objects.remove(out, do_unlink=True)
    return me


def _remove_actor(actor):
    objs = []

    def walk(o):
        for c in o.children:
            objs.append(c)
            walk(c)
    for root in (actor.o, actor.rifle, actor.spear, actor.flag, actor.letter):
        if root is not None:
            objs.append(root)
            walk(root)
    for o in set(objs):
        try:
            bpy.data.objects.remove(o, do_unlink=True)
        except Exception:
            pass


# Tông da của lính nền theo nước của phe (không trộn đủ sáu tông cho mọi phe): Nhật, Trung, Việt, Hàn là da vàng nhạt / ngăm,
# châu Âu sáng, Ý / Hy Lạp ngăm hơn, quân Mỹ và Úc có nhiều tông. Phe không rõ nước (cổ đại, hư cấu) giữ đủ tông.
_NATION_SKINS = {
    'us': ('fair', 'pale', 'tan', 'olive', 'brown', 'deep'), 'gb': ('pale', 'fair', 'fair', 'olive'), 'ca': ('pale', 'fair', 'olive'),
    'au': ('fair', 'pale', 'tan', 'olive'), 'nz': ('fair', 'pale', 'tan', 'brown'), 'fr': ('fair', 'pale', 'olive', 'tan'),
    'de': ('pale', 'fair', 'fair'), 'pl': ('pale', 'fair'), 'nl': ('pale', 'fair'), 'fi': ('pale', 'fair'), 'su': ('pale', 'fair', 'olive', 'tan'),
    'it': ('olive', 'fair', 'tan'), 'gr': ('olive', 'tan', 'fair'),
    'jp': ('olive', 'fair', 'tan'), 'cn': ('olive', 'tan', 'fair'), 'kr': ('fair', 'olive'), 'vn': ('tan', 'olive', 'tan'), 'sv': ('tan', 'olive'),
}


def _crowd_skins(side, era):
    try:
        if era in ('ww2', 'vietnam'):
            return _NATION_SKINS.get(_veh_nation(era, 1 if side == 'b' else 0)) or _NATION_SKINS['us']
    except Exception:
        pass
    return ('pale', 'tan', 'fair', 'olive', 'brown', 'deep')


_CK = {}


def _crowd_stamp():
    """Dấu vân tay của mọi thứ làm lính nền khác đi: mã dựng người và trang bị, clip chuyển động, thiết lập chung của truyện (KHÔNG tính từng cảnh:
    địa hình, thời tiết, chỗ đứng không làm lính khác đi). Đổi mã hoặc đổi truyện thì dấu đổi, bản lưu cũ tự bị bỏ qua."""
    if 'v' not in _CK:
        import hashlib, json as _json
        h = hashlib.sha1()
        for n in ('life-blender.py', 'life-human.py', 'life-gear.py', 'life-battle.py', 'life-env.py'):
            try:
                h.update((HERE / n).read_bytes())
            except Exception:
                h.update(n.encode())
        try:
            h.update((HUM / 'clips.json').read_bytes())
        except Exception:
            pass
        skip = {'scenes', 'only', 'total', 'W', 'H', 'fps', 'samples', 'engine', 'sub', 'crowdCache', 'assets', 'thumbPhase'}
        h.update(_json.dumps({k: v for k, v in T.items() if k not in skip}, sort_keys=True, default=str).encode())
        _CK['v'] = h.hexdigest()[:16]
    return _CK['v']


def _crowd_file(side, vi, group):
    d = T.get('crowdCache')
    if not d:
        return None
    return os.path.join(str(d), 'linh-%s-%s%d-%s.blend' % (_crowd_stamp(), side, vi, group))


def _crowd_name(side, vi, group, clip, k):
    return 'crowd|%s%d|%s|%s|%d' % (side, vi, group, clip, k)


def _crowd_save(path, bank, side, vi, group):
    """Ghi các mesh đã nướng (cùng vật liệu) ra một tệp .blend để cảnh khác, tiến trình khác, lần dựng sau dùng lại. Lỗi thì bỏ qua: chỉ mất phần tăng tốc."""
    tmp = None
    try:
        if os.path.exists(path):      # cửa sổ vẽ khác đã lưu xong bộ này: khỏi ghi đè (trên Windows tệp đang được nạp thì không thay được)
            return
        os.makedirs(os.path.dirname(path), exist_ok=True)
        meshes = set()
        for clip, frames in bank.items():
            for k, m in enumerate(frames):
                m.name = _crowd_name(side, vi, group, clip, k)
                meshes.add(m)
        tmp = '%s.dang-ghi-%d' % (path, os.getpid())
        bpy.data.libraries.write(tmp, meshes, path_remap='ABSOLUTE', compress=True)
        os.replace(tmp, path)
    except Exception as _e:
        print('CROWD_CACHE_SAVE_FAIL', _e, flush=True)
        try:
            if tmp:
                os.remove(tmp)
        except Exception:
            pass


def _crowd_load(path, side, vi, group):
    """Nạp lại bank đã lưu. Thiếu clip / thiếu khung (do TROOP_CLIPS đổi) hoặc tệp hỏng thì trả None để nướng lại."""
    if not path or not os.path.exists(path):
        return None
    try:
        want = TROOP_CLIPS.get(group, TROOP_CLIPS['still'])
        have = hclips()[0]['clips']
        prefix = 'crowd|%s%d|%s|' % (side, vi, group)
        with bpy.data.libraries.load(path, link=False) as (src, dst):
            dst.meshes = [n for n in src.meshes if n.startswith(prefix)]
        found = {}
        for m in dst.meshes:
            if m is None:
                continue
            _, _, _, clip, k = m.name.split('|')[:5]
            found.setdefault(clip, {})[int(k.split('.')[0])] = m
        bank = {}
        for clip, m in want.items():
            if clip not in have:
                continue
            frames = found.get(clip) or {}
            if sorted(frames) != list(range(m)):
                raise ValueError('thiếu khung của %s' % clip)
            bank[clip] = [frames[k] for k in range(m)]
        return bank or None
    except Exception as _e:
        print('CROWD_CACHE_LOAD_FAIL', _e, flush=True)
        return None


def _crowd_verify(bank, side, era, vi, group):
    """Chỉ để thử nghiệm (MUSE_CROWD_VERIFY=1): nướng lại không dùng bản lưu rồi so từng điểm mesh, tên vật liệu với bản nạp từ tệp."""
    import re as _re
    key = (side, era, vi, group)
    saved = T.get('crowdCache')
    T['crowdCache'] = None
    try:
        fresh = _crowd_bank(side, era, vi, group)
    finally:
        T['crowdCache'] = saved
        _CROWD.pop(key, None)
    bad, worst, n = [], 0., 0
    mats = lambda m: [_re.sub(r'\.\d+$', '', x.name) if x else '' for x in m.materials]
    for clip in (fresh or {}):
        for k, (a, b) in enumerate(zip(fresh[clip], bank.get(clip, []))):
            n += 1
            if len(a.vertices) != len(b.vertices) or len(a.polygons) != len(b.polygons) or mats(a) != mats(b):
                bad.append((clip, k, len(a.vertices), len(b.vertices), mats(a), mats(b)))
                continue
            ca, cb = np.empty(len(a.vertices) * 3), np.empty(len(b.vertices) * 3)
            a.vertices.foreach_get('co', ca)
            b.vertices.foreach_get('co', cb)
            worst = max(worst, float(np.abs(ca - cb).max()) if len(ca) else 0.)
    if set(fresh or {}) != set(bank):
        bad.append(('clips', sorted(fresh or {}), sorted(bank)))
    print('CROWD_VERIFY', side, vi, group, 'khung', n, 'lệch tối đa', worst, 'khác biệt', bad[:3] if bad else 'không', flush=True)


def _crowd_bank(side, era, vi, group='still'):
    """Nướng một người lính của phe side theo các clip của nhóm (TROOP_CLIPS): {clip: [mesh khung 1, khung 2, ...]}.
    Trả về None khi thiếu mô hình người thật. Clip không có trong clips.json (bản cũ) thì bỏ qua."""
    key = (side, era, vi, group)
    if key in _CROWD:
        return _CROWD[key]
    bank = None
    cache = _crowd_file(side, vi, group)
    if cache:
        import time as _t1
        t_1 = _t1.time()
        bank = _crowd_load(cache, side, vi, group)
        if bank is not None:
            print('CROWD_CACHE', side, vi, group, sum(len(v) for v in bank.values()), 'khung nạp lại', round(_t1.time() - t_1, 1), 's', flush=True)
            if os.environ.get('MUSE_CROWD_VERIFY'):    # chỉ để thử nghiệm: nướng lại từ đầu rồi so từng điểm với bản đã lưu
                _crowd_verify(bank, side, era, vi, group)
            _CROWD[key] = bank
            return bank
    if globals().get('HUM_OK') and 'HumanActor' in globals():
        try:
            import time as _time
            t_0 = _time.time()
            pool = _crowd_skins(side, era)
            skin = pool[(vi * 3 + (1 if side == 'b' else 0)) % len(pool)]
            data = {'id': 'crowd%s%d' % (side, vi), 'role': 'soldier', 'side': side, 'skin': skin, 'facial': '',
                    'keys': [{'f': 0, 'at': 'p0', 'pose': 'hold_rifle', 'face': 'neutral', 'look': ''}]}
            a = HumanActor(data, stable(T['visualSeed'], 'crowd', side, vi, era))
            have = hclips()[0]['clips']
            bank = {}
            for clip, m in TROOP_CLIPS.get(group, TROOP_CLIPS['still']).items():
                if clip not in have:
                    continue
                c = have[clip]
                n = c['n']
                loop = c.get('loop', True)
                frames = []
                for k in range(m):
                    fr = (k + .5) * n / m if loop else k * (n - 1) / max(1, m - 1)
                    a.pose_frame(clip, fr)
                    frames.append(_bake_actor(a))
                if any(x is None for x in frames):
                    bank = None
                    break
                bank[clip] = frames
            _remove_actor(a)
            if bank is not None and not bank:
                bank = None
            print('CROWD_BAKE', side, vi, group, sum(len(v) for v in (bank or {}).values()), 'khung', round(_time.time() - t_0, 1), 's', flush=True)
            if bank is not None and cache:
                _crowd_save(cache, bank, side, vi, group)
        except Exception as _e:
            import traceback
            print('CROWD_FAIL', _e, traceback.format_exc().splitlines()[-3:], flush=True)
            bank = None
    _CROWD[key] = bank
    return bank


# ================================================================================================ CẦU THẬT, PHÁ CẦU, PHÁ ĐƯỜNG
from mathutils import noise as _noise


def _beam(bm, p, q, w, h=None):
    """Một thanh dầm tiết diện vuông w×h nối hai điểm p, q (gộp vào bm)."""
    p, q = Vector(p), Vector(q)
    d = q - p
    ln = d.length
    if ln < 1e-4:
        return
    g = bmesh.ops.create_cube(bm, size=1.)
    M = Matrix.Translation((p + q) * .5) @ Vector((0, 0, 1)).rotation_difference(d.normalized()).to_matrix().to_4x4() @ Matrix.Diagonal((w, h or w, ln, 1.))
    bmesh.ops.transform(bm, matrix=M, verts=g['verts'])


def _steel_mat():
    return pbr('green_metal_rust', 1.2, tint='4C5044', amt=.55, bump=.7, vary=.45, val=.6)


def _conc_mat():
    return pbr('concrete_wall_008', 1.4, tint='7C776E', amt=.6, bump=.9, vary=.45, val=.55)


def _span_mesh(kind, L, W, th, rng):
    """Một nhịp cầu dài L (theo trục +Y, gốc ở đầu y=0), mặt cầu rộng W dày th, mặt trên ở z=0.
    truss: hai giàn thép hai bên (thanh biên trên/dưới, thanh đứng, thanh chéo, giằng ngang trên đầu);
    girder: dầm chữ I bê tông dưới mặt cầu, cột lan can và tay vịn."""
    deck, steel = bmesh.new(), bmesh.new()
    g = bmesh.ops.create_cube(deck, size=1.)
    bmesh.ops.transform(deck, matrix=Matrix.Translation((0, L / 2, -th / 2)) @ Matrix.Diagonal((W, L - .04, th, 1.)), verts=g['verts'])
    for v in g['verts']:            # mép bê tông sứt mẻ nhẹ, không phẳng tắp
        v.co.z += .02 * _noise.noise(v.co * 3.1)
    if kind == 'truss':
        H, n = 3.3, max(3, int(round(L / 2.6)))
        for sx in (-W / 2 - .1, W / 2 + .1):
            pts_b = [Vector((sx, L * i / n, .05)) for i in range(n + 1)]
            pts_t = [Vector((sx, L * i / n, H)) for i in range(1, n)]
            for i in range(n):
                _beam(steel, pts_b[i], pts_b[i + 1], .28, .34)                  # biên dưới
            _beam(steel, pts_b[0], pts_t[0], .26)                                # thanh xiên đầu giàn
            _beam(steel, pts_b[-1], pts_t[-1], .26)
            for i in range(len(pts_t) - 1):
                _beam(steel, pts_t[i], pts_t[i + 1], .26, .3)                  # biên trên
            so = .2 if sx > 0 else -.2
            for pt in pts_b + pts_t:                                             # bản mã ở mỗi nút giàn (chỗ tán đinh)
                g_ = bmesh.ops.create_cube(steel, size=1.)
                bmesh.ops.transform(steel, matrix=Matrix.Translation((pt.x + so, pt.y, pt.z)) @ Matrix.Diagonal((.05, .75, .7, 1.)), verts=g_['verts'])
                for k in range(6):                                               # đầu đinh tán
                    r_ = bmesh.ops.create_cube(steel, size=1.)
                    bmesh.ops.transform(steel, matrix=Matrix.Translation((pt.x + so * 1.18, pt.y - .25 + (k % 3) * .25, pt.z - .18 + (k // 3) * .36)) @ Matrix.Diagonal((.04, .06, .06, 1.)), verts=r_['verts'])
            for i, pt in enumerate(pts_t):
                _beam(steel, pts_b[i + 1], pt, .16)                              # thanh đứng
                if i < len(pts_t) - 1:
                    a, b = (pts_b[i + 1], pts_t[i + 1]) if i < (n - 1) / 2 else (pts_t[i], pts_b[i + 2])
                    _beam(steel, a, b, .12)                                       # thanh chéo
        for i in range(1, n):
            y = L * i / n
            _beam(steel, (-W / 2 - .1, y, H), (W / 2 + .1, y, H), .14)           # giằng ngang trên đầu
            _beam(steel, (-W / 2 - .1, y, -th - .25), (W / 2 + .1, y, -th - .25), .2, .3)   # dầm ngang dưới mặt cầu
    else:
        for sx in (-W * .33, 0., W * .33):
            _beam(deck, (sx, .1, -th - .45), (sx, L - .1, -th - .45), .32, .9)  # dầm dọc
        for sx in (-W / 2 + .12, W / 2 - .12):
            for i in range(int(L / 1.6) + 1):
                y = min(L - .1, .1 + i * 1.6)
                _beam(steel, (sx, y, 0.), (sx, y, 1.05), .07)                    # cột lan can
            _beam(steel, (sx, .05, 1.0), (sx, L - .05, 1.0), .06, .08)          # tay vịn
            _beam(steel, (sx, .05, .55), (sx, L - .05, .55), .04, .05)
    return deck, steel


def _pier_obj(x, y, z0, z1, kind, mat, broken=False):
    """Trụ cầu: thân thuôn dần, hai đầu nhọn rẽ nước (không phải khối hộp), xà mũ trên đỉnh."""
    bm = bmesh.new()
    seg = 14
    rings = []
    for k, z in enumerate((z0, (z0 + z1) * .5, z1)):
        sc = 1. - .12 * k / 2
        ring = []
        for i in range(seg):
            a = i * 6.2832 / seg
            cx, cy = math.cos(a), math.sin(a)
            r_y = 2.3 if abs(cy) > .2 else 2.0       # dọc dòng chảy dài, mũi nhọn
            px = cx * .85 * sc
            py = cy * r_y * sc * (1. + .25 * max(0., abs(cy) - .7))
            ring.append(bm.verts.new((px + x, py * .5 + y, z)))
        rings.append(ring)
    for r0, r1 in zip(rings, rings[1:]):
        for i in range(seg):
            bm.faces.new((r0[i], r0[(i + 1) % seg], r1[(i + 1) % seg], r1[i]))
    if broken:                                    # gốc trụ còn lại sau nổ: đỉnh vỡ lởm chởm, lòi cốt thép, không có xà mũ
        for k, v in enumerate(rings[-1]):
            v.co.z += _noise.noise(Vector((k * .9, y, 3.))) * .9 - .25 + (.4 if k % 3 == 0 else 0.)
        c = bm.verts.new((x, y, z1 - .5))
        for i in range(seg):
            bm.faces.new((rings[-1][i], rings[-1][(i + 1) % seg], c))
        for k in range(7):
            a = k * .9
            p0 = Vector((x + math.cos(a) * .55, y + math.sin(a) * .7, z1 - .3))
            r = bmesh.ops.create_cone(bm, cap_ends=False, segments=4, radius1=.025, radius2=.02, depth=1.,
                                      matrix=Matrix.Translation(p0 + Vector((math.cos(a) * .15, math.sin(a) * .15, .45))) @ Euler((math.cos(a) * .5, math.sin(a) * .5, 0.)).to_matrix().to_4x4())
    else:
        bm.faces.new(rings[-1])
        g = bmesh.ops.create_cube(bm, size=1.)
        bmesh.ops.transform(bm, matrix=Matrix.Translation((x, y, z1 + .3)) @ Matrix.Diagonal((5.8 if kind == 'truss' else 6.2, 1.6, .6, 1.)), verts=g['verts'])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return _mkobj(bm, 'BridgePier', [mat])


def _approach(bx, y, sgn, zd, W, rng):
    """Nền đường dẫn lên cầu: khối đắp dài ~18 m, đỉnh là mặt đường sỏi đá rộng bằng mặt cầu, dốc dần từ mặt cầu
    xuống mặt đất; hai sườn thoải phủ cỏ lẫn đất, mép lồi lõm. Đầu giáp cầu là tường kè đá đỡ gối nhịp."""
    stone = pbr('stone_wall_03', 1.1, tint='7E786E', amt=.55, bump=.9, vary=.35, val=.62)
    try:                                          # sườn đắp: chỗ thoải cỏ, chỗ dốc lộ đất (cùng kiểu với bờ sông)
        side = slope_mat(('leafy_grass', 3.2, '86B05A', 1.), ('brown_mud_02', 2.2, 'A89878', 1.), steep=(.80, .95), amt=.03, bump=.7)
    except Exception:
        side = pbr('leafy_grass', 3.0, tint='6F8A48', amt=.9, bump=.6, vary=.4)
    road = pbr('dry_ground_01', 1.6, tint='6E6558', amt=.7, bump=.6, vary=.35, val=.7)
    n, Lr = 30, 18.
    bm = bmesh.new()
    rows = []
    for i in range(n + 1):
        u = i / n
        yy = y + sgn * u * Lr
        g0 = _gz(bx, yy)
        top = max(g0 + .06, zd - (zd - g0) * min(1., u * 1.08) ** 1.15)
        h = top - g0
        ww = W * .5 + .5
        row = []
        prof = ((-ww - h * 1.3 - .8, -.35), (-ww - h * .65, h * .5), (-ww - .2, h - .04), (-ww + .3, h), (ww - .3, h), (ww + .2, h - .04), (ww + h * .65, h * .5), (ww + h * 1.3 + .8, -.35))
        for j, (xo, zo) in enumerate(prof):
            jit = 0. if 2 < j < 5 else 1.
            row.append(bm.verts.new((bx + xo + jit * .6 * _noise.noise(Vector((xo, yy * .3, 2.))), yy, g0 + zo + jit * (.22 * _noise.noise(Vector((xo * .7, yy * .5, 5.))) + .08 * _noise.noise(Vector((xo * 3.1, yy * 2.3, 9.)))))))
        rows.append(row)
    for i in range(n):
        for j in range(7):
            f = bm.faces.new((rows[i][j], rows[i][j + 1], rows[i + 1][j + 1], rows[i + 1][j]) if sgn > 0 else (rows[i][j + 1], rows[i][j], rows[i + 1][j], rows[i + 1][j + 1]))
            f.material_index = 1 if 2 <= j <= 4 else 0
    _mkobj(bm, 'Approach', [side, road])
    BAT.setdefault('mounds', []).append((bx, y, sgn, zd, W, Lr))   # máy quay không được chui vào khối đắp này
    wall = bmesh.new()                            # tường kè đá ở đầu cầu, đỡ gối nhịp
    g0 = _gz(bx, y) - 1.2
    gg = bmesh.ops.create_cube(wall, size=1.)
    bmesh.ops.transform(wall, matrix=Matrix.Translation((bx, y + sgn * .6, (zd + g0) / 2 - .2)) @ Matrix.Diagonal((W + 1.4, 1.4, zd - g0, 1.)), verts=gg['verts'])
    for v in wall.verts:
        v.co.x += .06 * _noise.noise(v.co * 2.)
    o = _mkobj(wall, 'Abutment', [stone])
    for p_ in o.data.polygons:
        p_.use_smooth = False


class _Fall:
    """Nhịp cầu mất gối một đầu: quay quanh gối còn lại như thanh rơi (θ'' = 3g/2L·cosθ) tới khi đầu rơi chạm đáy sông,
    nảy nhẹ rồi nằm yên. Bảng góc tính sẵn theo thời gian -> khung nào dựng lại cũng như nhau."""

    def __init__(s, objs, pivot, sign, L, drop, t0, rng, on_hit):
        s.objs, s.pivot, s.sign, s.t0 = objs, Vector(pivot), sign, t0
        s.tab = []
        th, w, t = 0., 0., 0.
        tmax = math.asin(max(.05, min(.95, drop / L)))
        hit = None
        while t < 6.:
            if th < tmax:
                w += 1.5 * 9.8 / L * math.cos(th) / 240.
                th += w / 240.
                if th >= tmax:
                    th, hit = tmax, t
                    w = -w * .12
            else:
                w += -40. * (th - tmax) / 240. - w * .08
                th = min(tmax, th + w / 240.)
            s.tab.append(th)
            t += 1. / 240.
        s.hit = hit
        s.base = [(o.location.copy(), o.rotation_euler.copy()) for o in objs]
        if hit is not None and on_hit:
            on_hit(t0 + hit)

    def update(s, t):
        u = t - s.t0
        th = 0. if u <= 0 else s.tab[min(len(s.tab) - 1, int(u * 240))]
        R = Matrix.Rotation(th * s.sign, 3, 'X')
        for o, (loc, rot) in zip(s.objs, s.base):
            o.location = s.pivot + (R @ (loc - s.pivot))
            o.rotation_euler = (rot.x + th * s.sign, rot.y, rot.z)


class _Shatter:
    """Phần trên trụ cầu vỡ tung thành các tảng bê tông bay theo đường đạn đạo, rơi xuống nước thì chìm."""

    def __init__(s, whole, chunks, t0, wz):
        s.whole, s.chunks, s.t0, s.wz = whole, chunks, t0, wz

    def update(s, t):
        u = t - s.t0
        if s.whole is not None:
            s.whole.hide_render = u > 0
        for o, p0, v, spin in s.chunks:
            if u <= 0:
                o.hide_render = True
                continue
            q = p0 + v * u
            q.z -= 4.9 * u * u
            if q.z < s.wz - .25:                # chạm nước: chìm nhanh rồi biến mất
                o.hide_render = True
                continue
            o.hide_render = False
            o.location = q
            o.rotation_euler = (spin[0] * u, spin[1] * u, spin[2] * u)


def _water_hit_time(z0, vz, wz):
    a, b, c = -4.9, vz, z0 - wz
    disc = b * b - 4 * a * c
    if disc < 0:
        return None
    return (-b - math.sqrt(disc)) / (2 * a)


def demo_bridge(rng, bx, era, demolish, wz=-.55, scan=(0., 44.)):
    """Cây cầu bắc qua sông tại x=bx (dọc trục Y): tìm bờ theo mặt đất, dựng mố + trụ + 3 nhịp (giàn thép hoặc dầm bê tông).
    demolish=True: giữa cảnh bộc phá chớp ở trụ cầu, nổ lớn, trụ vỡ, hai nhịp kề mất gối rơi xuống sông, nước bắn, bụi khói."""
    ys = [scan[0] + i * .25 for i in range(int((scan[1] - scan[0]) / .25))]
    wet = [y for y in ys if _gz(bx, y) < wz + .08]
    if len(wet) < 8:
        return False
    a, b = wet[0], wet[-1]
    y0, y1 = a - 3.5, b + 3.5
    L = y1 - y0
    zd = max(_gz(bx, y0), _gz(bx, y1), wz + 2.9) + .7
    kind = 'truss' if rng.random() < .55 else 'girder'
    W, th = (5.2, .42) if kind == 'truss' else (6.0, .5)
    steel, conc = _steel_mat(), _conc_mat()
    nsp = 3 if L > 16 else 2
    cuts = [y0 + L * i / nsp for i in range(nsp + 1)]
    spans = []
    for i in range(nsp):
        dm, sm = _span_mesh(kind, cuts[i + 1] - cuts[i], W, th, rng)
        od = _mkobj(dm, 'BridgeDeck', [conc], (bx, cuts[i], zd))
        os_ = _mkobj(sm, 'BridgeSteel', [steel if kind == 'truss' else conc], (bx, cuts[i], zd))
        for o in (od, os_):
            for p_ in o.data.polygons:
                p_.use_smooth = False
        spans.append((od, os_))
    piers = []
    bed = min(_gz(bx, y) for y in wet) - .3
    for y in cuts[1:-1]:
        piers.append((y, _pier_obj(bx, y, bed, zd - th - (1.25 if kind == 'girder' else .55), kind, conc)))
    for y, sgn in ((y0, -1), (y1, 1)):          # mố cầu + đường dẫn: nền đắp đất đá dốc dần từ mặt cầu xuống mặt đất, mặt trước kè đá
        _approach(bx, y, sgn, zd, W, rng)
    if not demolish:
        return True
    dur = BAT.get('dur', 8.)
    t0 = dur * rng.uniform(.28, .4)
    pi = rng.randrange(len(piers))
    py, pobj = piers[pi]
    top = zd - th - .6
    for k in range(3):                            # bộc phá: chớp nhỏ liên tiếp quanh xà mũ trụ
        Boom(rng, 'small', (bx + rng.uniform(-2.2, 2.2), py + rng.uniform(-.5, .5), top), t0 - .25 + k * .07, .5, smoke=False)
    Boom(rng, 'fire', (bx, py, top - .4), t0, 2.0)
    Boom(rng, 'water', (bx, py, wz), t0 + .12, 1.5)
    stub = _pier_obj(bx, py, bed, bed + (top - bed) * .45, kind, conc, broken=True)
    stub.hide_render = True
    chunks = []
    dconc = pbr('concrete_wall_008', 1.2, tint='6E6A63', amt=.6, bump=.9, vary=.4, val=.6)
    for k in range(18):
        sz = rng.uniform(.12, .42) if k else .5
        o = rubble(0., 0., 0., sz, dconc, rng)
        p0 = Vector((bx + rng.uniform(-.8, .8), py + rng.uniform(-.8, .8), bed + (top - bed) * rng.uniform(.5, 1.)))
        v = Vector((rng.uniform(-7, 7), rng.uniform(-7, 7), rng.uniform(3, 12)))
        chunks.append((o, p0, v, (rng.uniform(-6, 6), rng.uniform(-6, 6), rng.uniform(-6, 6))))
        if sz > .3:
            ht = _water_hit_time(p0.z, v.z, wz)
            if ht:
                q = p0 + v * ht
                Boom(rng, 'water', (q.x, q.y, wz), t0 + ht, .5, smoke=False)

    class _Swap:
        def update(_s, t):
            stub.hide_render = t < t0
            pobj.hide_render = t >= t0
    _add(_Swap())
    _add(_Shatter(None, chunks, t0, wz))
    for si, sgn in ((pi, 1), (pi + 1, -1)):       # nhịp bên trái trụ quay quanh đầu y nhỏ, nhịp bên phải quanh đầu y lớn
        od, os_ = spans[si]
        piv_y = cuts[si] if sgn > 0 else cuts[si + 1]
        Ls = cuts[si + 1] - cuts[si]
        drop = zd - (bed + .6)

        def hit(th_, yy=(py), _sgn=sgn, _L=Ls):
            Boom(rng, 'water', (bx, yy - _sgn * 1.2, wz), th_, 1.9)
            Boom(rng, 'dirt', (bx, yy, wz + .3), th_ + .05, .8, smoke=False)
        f = _Fall([od, os_], (bx, piv_y, zd), -sgn, Ls, drop, t0 + .05 + rng.uniform(0, .12), rng, hit)
        _add(f)
    return True


def road_cut(rng, era, x=None, y=None):
    """Con đường cắt ngang cảnh (bám theo mặt đất, mép loang sỏi) bị đánh sập giữa cảnh: nổ lớn, mảng nhựa đường hất tung,
    để lại hố sâu có gờ đất vỡ."""
    y = rng.uniform(7.5, 11.) if y is None else y
    W = 5.5 if era in ('ww2', 'vietnam') else 4.
    road = pbr('dry_ground_01', 1.8, tint='5B5852' if era == 'ww2' else '8A7556', amt=.75, bump=.5, vary=.4, val=.7)
    bm = bmesh.new()
    xs = [-60 + i * .8 for i in range(151)]
    rows = []
    for xx in xs:
        row = []
        for j, u in enumerate((-1., -.82, -.5, 0., .5, .82, 1.)):
            yy = y + u * W / 2 + .25 * _noise.noise(Vector((xx * .2, j * 1.3, 4.))) * (1. if abs(u) == 1. else .2)
            row.append(bm.verts.new((xx, yy, _gz(xx, yy) + (.05 if abs(u) < 1. else .0))))
        rows.append(row)
    for i in range(len(rows) - 1):
        for j in range(6):
            bm.faces.new((rows[i][j], rows[i + 1][j], rows[i + 1][j + 1], rows[i][j + 1]))
    _mkobj(bm, 'Road', [road])
    dur = BAT.get('dur', 8.)
    t0 = dur * rng.uniform(.3, .45)
    cx = rng.uniform(-6, 6) if x is None else x
    cz = _gz(cx, y)
    Boom(rng, 'dirt', (cx, y, cz), t0, 2.1)
    Boom(rng, 'fire', (cx, y, cz + .3), t0 + .02, .9)
    cm = bmesh.new()                              # hố bom: lòng hố sẫm, gờ đất nhựa vỡ dựng lên quanh miệng
    n, R = 30, rng.uniform(2.2, 3.)
    ctr = cm.verts.new((0., 0., -1.1))
    inner, rim, outer = [], [], []
    for k in range(n):
        a = k * 6.2832 / n
        rr = R * (1. + .18 * _noise.noise(Vector((math.cos(a) * 2., math.sin(a) * 2., 7.))))
        inner.append(cm.verts.new((math.cos(a) * rr * .55, math.sin(a) * rr * .55, -.75)))
        rim.append(cm.verts.new((math.cos(a) * rr, math.sin(a) * rr, .35 + .2 * _noise.noise(Vector((a * 3., 1., 1.))))))
        outer.append(cm.verts.new((math.cos(a) * rr * 1.6, math.sin(a) * rr * 1.6, .02)))
    for k in range(n):
        k1 = (k + 1) % n
        cm.faces.new((ctr, inner[k], inner[k1]))
        cm.faces.new((inner[k], rim[k], rim[k1], inner[k1]))
        cm.faces.new((rim[k], outer[k], outer[k1], rim[k1]))
    crater = _mkobj(cm, 'RoadCrater', [_mound_mat()], (cx, y, cz))
    crater.hide_render = True
    slabs = []
    for k in range(10):
        o = rubble(0., 0., 0., rng.uniform(.25, .55), road, rng)
        o.scale = (1., 1., .35)
        v = Vector((rng.uniform(-6, 6), rng.uniform(-6, 6), rng.uniform(5, 13)))
        slabs.append((o, Vector((cx + rng.uniform(-1, 1), y + rng.uniform(-1, 1), cz + .2)), v, (rng.uniform(-8, 8), rng.uniform(-8, 8), rng.uniform(-3, 3))))

    class _Road:
        def update(_s, t):
            crater.hide_render = t < t0
            u = t - t0
            for o, p0, v, spin in slabs:
                if u <= 0:
                    o.hide_render = True
                    continue
                q = p0 + v * u
                q.z -= 4.9 * u * u
                gz = _gz(q.x, q.y)
                if q.z < gz:                      # rơi xuống đất thì nằm lại
                    tl = _water_hit_time(p0.z - gz, v.z, 0.) or u
                    q = p0 + v * tl
                    q.z = gz + .05
                    u_ = tl
                else:
                    u_ = u
                o.hide_render = False
                o.location = q
                o.rotation_euler = (spin[0] * u_, spin[1] * u_, spin[2] * u_)
    _add(_Road())
    return True


# ================================================================================================ LÔ CỐT, THÉP GAI, BỘC PHÁ, NHÀ CỬA, NGÃ / THAY ĐẠN, XE BÁM ĐẤT, KHÓI CUỘN
def _wall_grid(bm, P, us, zs, holes, mi, th=None, mi_in=None, cap=True):
    """Một mảng tường có bề dày thật và lỗ thật (cửa, cửa sổ, lỗ châu mai). P(u, z, d) -> điểm thế giới;
    u dọc tường 0..1, z độ cao, d = 0 mặt ngoài, 1 mặt trong. holes = [(u0, u1, z0, z1)]."""
    mi_in = mi if mi_in is None else mi_in
    U = sorted(set([us[0], us[-1]] + [h[0] for h in holes] + [h[1] for h in holes] + list(us)))
    Z = sorted(set([zs[0], zs[-1]] + [h[2] for h in holes] + [h[3] for h in holes] + list(zs)))
    cache = {}

    def V(i, j, d):
        k = (i, j, d)
        if k not in cache:
            cache[k] = bm.verts.new(P(U[i], Z[j], d))
        return cache[k]

    def inside(i, j):
        uc, zc = (U[i] + U[i + 1]) / 2, (Z[j] + Z[j + 1]) / 2
        return any(h[0] < uc < h[1] and h[2] < zc < h[3] for h in holes)

    def face(vs, m):
        try:
            f = bm.faces.new(vs)
            f.material_index = m
        except ValueError:
            pass
    for i in range(len(U) - 1):
        for j in range(len(Z) - 1):
            if inside(i, j):
                continue
            face((V(i, j, 0), V(i + 1, j, 0), V(i + 1, j + 1, 0), V(i, j + 1, 0)), mi)
            face((V(i, j + 1, 1), V(i + 1, j + 1, 1), V(i + 1, j, 1), V(i, j, 1)), mi_in)
    for (u0, u1, z0, z1) in holes:          # má lỗ: bốn mặt nối mặt ngoài với mặt trong
        i0, i1, j0, j1 = U.index(u0), U.index(u1), Z.index(z0), Z.index(z1)
        for j in range(j0, j1):
            face((V(i0, j, 0), V(i0, j + 1, 0), V(i0, j + 1, 1), V(i0, j, 1)), mi)
            face((V(i1, j, 1), V(i1, j + 1, 1), V(i1, j + 1, 0), V(i1, j, 0)), mi)
        for i in range(i0, i1):
            if z0 > Z[0]:
                face((V(i, j0, 1), V(i + 1, j0, 1), V(i + 1, j0, 0), V(i, j0, 0)), mi)
            face((V(i, j1, 0), V(i + 1, j1, 0), V(i + 1, j1, 1), V(i, j1, 1)), mi)
    if cap:                                  # mặt trên tường
        jt = len(Z) - 1
        for i in range(len(U) - 1):
            face((V(i, jt, 0), V(i + 1, jt, 0), V(i + 1, jt, 1), V(i, jt, 1)), mi)
    return cache


def _rough_up(bm, amp, sc=1.6, seed=0., keep_z0=True):
    off = Vector((seed, seed * .7, seed * 1.3))
    for v in bm.verts:
        n = _noise.noise(v.co * sc + off)
        v.co += Vector((n, _noise.noise(v.co * sc + off + Vector((5, 1, 3))), 0. if keep_z0 else n * .5)) * amp


def _pb_conc(rng):
    return pbr('concrete_wall_008', 1.1, tint=rng.choice(('9A9488', '8E887C', 'A29C90')), amt=.35, bump=1.7, vary=.55, val=.62)


def _conc_age(mat, z0, H, name, moss=.5):
    """Bê tông phong hoá: vệt nước chảy dọc, chân tường ẩm sẫm và rêu, mảng loang lớn. Trả về bản sao chất liệu."""
    m = mat.copy()
    m.name = name
    nt = m.node_tree
    b = nt.nodes['Principled BSDF']
    lk = b.inputs['Base Color'].links
    if not lk:
        return m
    col = lk[0].from_socket
    L = nt.links.new
    geo = nt.nodes.new('ShaderNodeNewGeometry')
    sx = nt.nodes.new('ShaderNodeSeparateXYZ')
    L(geo.outputs['Position'], sx.inputs[0])

    def rng_(v, a, b_, c, d):
        r = nt.nodes.new('ShaderNodeMapRange')
        r.inputs['From Min'].default_value, r.inputs['From Max'].default_value = a, b_
        r.inputs['To Min'].default_value, r.inputs['To Max'].default_value = c, d
        L(v, r.inputs['Value'])
        return r.outputs['Result']

    def mul(a, b_):
        k = nt.nodes.new('ShaderNodeMath')
        k.operation = 'MULTIPLY'
        L(a, k.inputs[0])
        L(b_, k.inputs[1])
        return k.outputs['Value']

    mp = nt.nodes.new('ShaderNodeMapping')
    mp.inputs['Scale'].default_value = (7., 7., .35)
    L(geo.outputs['Position'], mp.inputs['Vector'])
    nz = nt.nodes.new('ShaderNodeTexNoise')
    nz.inputs['Scale'].default_value = 1.6
    nz.inputs['Detail'].default_value = 6.
    L(mp.outputs['Vector'], nz.inputs['Vector'])
    dark = mul(rng_(nz.outputs['Fac'], .5, .72, 1., .58), rng_(sx.outputs['Z'], z0 + .25, z0 + .25 + H * .45, .55, 1.))
    gr = nt.nodes.new('ShaderNodeCombineXYZ')
    for i in range(3):
        L(dark, gr.inputs[i])
    mv = nt.nodes.new('ShaderNodeMixRGB')
    mv.blend_type = 'MULTIPLY'
    mv.inputs['Fac'].default_value = 1.
    L(col, mv.inputs['Color1'])
    L(gr.outputs['Vector'], mv.inputs['Color2'])
    n3 = nt.nodes.new('ShaderNodeTexNoise')
    n3.inputs['Scale'].default_value = 2.4
    n3.inputs['Detail'].default_value = 5.
    L(geo.outputs['Position'], n3.inputs['Vector'])
    f = mul(rng_(n3.outputs['Fac'], .52, .66, 0., moss), rng_(sx.outputs['Z'], z0 + .3, z0 + .3 + H * .5, 1., .25))
    ms = nt.nodes.new('ShaderNodeMixRGB')
    L(f, ms.inputs['Fac'])
    L(mv.outputs['Color'], ms.inputs['Color1'])
    ms.inputs['Color2'].default_value = (.06, .075, .04, 1.)
    L(ms.outputs['Color'], b.inputs['Base Color'])
    return m


def _flaked(plaster, z0, H, name, soot=.0):
    """Tường vữa bị bom đạn: vữa bong từng mảng lộ gạch đỏ (nhiều hơn ở phần trên gãy), vệt nước, chân tường ẩm, muội khói đen ở trên."""
    m = _conc_age(plaster, z0, H, name, moss=.25)
    f = ENV / 'textures' / 'broken_brick_wall' / 'broken_brick_wall_diff.jpg'
    if not f.exists():
        return m
    nt = m.node_tree
    L = nt.links.new
    b = nt.nodes['Principled BSDF']
    col = b.inputs['Base Color'].links[0].from_socket
    geo = nt.nodes.new('ShaderNodeNewGeometry')
    mp = nt.nodes.new('ShaderNodeMapping')
    mp.inputs['Scale'].default_value = (1 / 1.3,) * 3
    L(geo.outputs['Position'], mp.inputs['Vector'])
    im = nt.nodes.new('ShaderNodeTexImage')
    im.image = _load(f, 'sRGB')
    im.projection = 'BOX'
    im.projection_blend = .25
    L(mp.outputs['Vector'], im.inputs['Vector'])
    tn = nt.nodes.new('ShaderNodeMixRGB')
    tn.blend_type = 'MULTIPLY'
    tn.inputs['Fac'].default_value = .8
    tn.inputs['Color2'].default_value = (.55, .45, .40, 1.)
    L(im.outputs['Color'], tn.inputs['Color1'])
    nz = nt.nodes.new('ShaderNodeTexNoise')
    nz.inputs['Scale'].default_value = 2.3
    nz.inputs['Detail'].default_value = 9.
    nz.inputs['Roughness'].default_value = .68
    L(geo.outputs['Position'], nz.inputs['Vector'])
    sx = nt.nodes.new('ShaderNodeSeparateXYZ')
    L(geo.outputs['Position'], sx.inputs[0])
    hz = nt.nodes.new('ShaderNodeMapRange')
    hz.inputs['From Min'].default_value, hz.inputs['From Max'].default_value = z0 + .3, z0 + H
    hz.inputs['To Min'].default_value, hz.inputs['To Max'].default_value = .66, .55
    L(sx.outputs['Z'], hz.inputs['Value'])
    sub = nt.nodes.new('ShaderNodeMath')
    sub.operation = 'SUBTRACT'
    L(nz.outputs['Fac'], sub.inputs[0])
    L(hz.outputs['Result'], sub.inputs[1])
    k = nt.nodes.new('ShaderNodeMath')
    k.operation = 'MULTIPLY'
    k.use_clamp = True
    k.inputs[1].default_value = 22.
    L(sub.outputs['Value'], k.inputs[0])
    mx = nt.nodes.new('ShaderNodeMixRGB')
    L(k.outputs['Value'], mx.inputs['Fac'])
    L(col, mx.inputs['Color1'])
    L(tn.outputs['Color'], mx.inputs['Color2'])
    col = mx.outputs['Color']
    if soot > 0:
        sz = nt.nodes.new('ShaderNodeMapRange')
        sz.inputs['From Min'].default_value, sz.inputs['From Max'].default_value = z0 + H * .35, z0 + H
        sz.inputs['To Min'].default_value, sz.inputs['To Max'].default_value = 0., soot
        L(sx.outputs['Z'], sz.inputs['Value'])
        n4 = nt.nodes.new('ShaderNodeTexNoise')
        n4.inputs['Scale'].default_value = .8
        L(geo.outputs['Position'], n4.inputs['Vector'])
        k2 = nt.nodes.new('ShaderNodeMath')
        k2.operation = 'MULTIPLY'
        L(sz.outputs['Result'], k2.inputs[0])
        L(n4.outputs['Fac'], k2.inputs[1])
        ms = nt.nodes.new('ShaderNodeMixRGB')
        L(k2.outputs['Value'], ms.inputs['Fac'])
        L(col, ms.inputs['Color1'])
        ms.inputs['Color2'].default_value = (.02, .018, .016, 1.)
        col = ms.outputs['Color']
    L(col, b.inputs['Base Color'])
    return m


def _chips(objs_bm_mi, P, n, rng, rmin=.03, rmax=.09):
    """Vết đạn: hõm nhỏ sẫm màu trên mặt bê tông (lộ đá dăm)."""
    bm, mi = objs_bm_mi
    for _ in range(n):
        c = Vector(P())
        r = rng.uniform(rmin, rmax)
        res = bmesh.ops.create_icosphere(bm, subdivisions=1, radius=r)
        for v in res['verts']:
            v.co = Vector((v.co.x, v.co.y, v.co.z * rng.uniform(.6, 1.))) + c
            for f in v.link_faces:
                f.material_index = mi


def pillbox(x, y, rng, era='ww2', yaw=0., big=False, berm=True):
    """Lô cốt bê tông thật (không phải khối hộp): lục giác kiểu thế chiến hoặc tròn kiểu Đông Dương; tường dày 0,6 m có lỗ châu mai lõm sâu,
    mái đổ dày chìa ra có vát cạnh, cửa ra vào phía sau, vết đạn, đất đắp quanh chân, cỏ mọc trên nóc. Mặt có lỗ bắn chính hướng -Y (về phía máy quay) khi yaw=0."""
    round_ = era == 'vietnam' and rng.random() < .7
    n = 18 if round_ else 6
    R = (rng.uniform(2.6, 3.1) if not big else rng.uniform(3.6, 4.2))
    th = .6 if not big else .8
    H = rng.uniform(2.0, 2.3) if not big else 2.6
    z0 = _gz(x, y) - .45
    conc = _conc_age(_pb_conc(rng), z0, H + .45, 'pb_conc_a%d' % rng.randrange(10 ** 6), moss=.55 if era == 'vietnam' else .4)
    dark = wmat('pb_void', '0B0A09', .95)
    grit = pbr('concrete_wall_008', .6, tint='5A554E', amt=.8, bump=1.4, vary=.6, val=.4)
    mb = MB()
    mc, md, mg = mb.mi(conc), mb.mi(dark), mb.mi(grit)
    bm = mb.bm
    a0 = -math.pi / 2 - math.pi / n          # mặt 0 đối diện -Y
    door_side = n // 2
    loops = set(range(n)) if not round_ else set(k for k in range(n) if k % 3 == 0)
    loops.discard(door_side)
    for k in range(n):
        a, b = a0 + k * 2 * math.pi / n, a0 + (k + 1) * 2 * math.pi / n
        ca, sa, cb, sb = math.cos(a), math.sin(a), math.cos(b), math.sin(b)

        def P(u, z, d, ca=ca, sa=sa, cb=cb, sb=sb):
            r = R - th * d
            return (r * (ca + (cb - ca) * u), r * (sa + (sb - sa) * u), z)
        holes = []
        if k == door_side:
            holes = [(.32, .68, 0., 1.85 if not big else 2.0)]
        elif k in loops:
            hw = .16 if not round_ else .3
            holes = [(.5 - hw, .5 + hw, H * .52, H * .52 + .26)]
        _wall_grid(bm, P, [0., .5, 1.], [0., H * .5, H], holes, mc, th, cap=False)
    # sàn và trần tối bên trong
    mb.poly([((R - th) * math.cos(a0 + k * 2 * math.pi / n), (R - th) * math.sin(a0 + k * 2 * math.pi / n), .02) for k in range(n)], md)
    # mái đổ: dày, chìa 0,25 m, vát cạnh trên
    def ring(r, z):
        return [bm.verts.new((r * math.cos(a0 + k * 2 * math.pi / n), r * math.sin(a0 + k * 2 * math.pi / n), z)) for k in range(n)]
    ov = .28 if not big else .4
    rings = [ring(R - th, H), ring(R + ov, H), ring(R + ov, H + .32), ring(R + ov - .14, H + .48), ring((R + ov) * .55, H + .56)]
    for ra, rb in zip(rings[:-1], rings[1:]):
        for k in range(n):
            try:
                f = bm.faces.new((ra[k], ra[(k + 1) % n], rb[(k + 1) % n], rb[k]))
                f.material_index = mc
            except ValueError:
                pass
    try:
        f = bm.faces.new(rings[-1])
        f.material_index = mc
    except ValueError:
        pass
    try:
        f = bm.faces.new(rings[0][::-1])
        f.material_index = md
    except ValueError:
        pass
    _rough_up(bm, .025, 1.3, rng.uniform(0, 30))
    # vết đạn trên các mặt trước
    def chip_pt():
        k = rng.choice([kk for kk in range(n) if kk != door_side])
        a = a0 + (k + rng.random()) * 2 * math.pi / n
        return (R * math.cos(a) * 1.005, R * math.sin(a) * 1.005, rng.uniform(.3, H - .1))
    _chips((bm, mg), chip_pt, rng.randint(22, 40), rng)
    mb.xform((x, y, z0), (0, 0, yaw))
    o = mb.obj('Pillbox', bevel=.03)
    for p_ in o.data.polygons:
        p_.use_smooth = False
    objs = [o]
    if berm:                                  # đất đắp quanh chân: vành gò, mép loang, thấp hơn lỗ châu mai
        eb = bmesh.new()
        nr, na = 7, 40
        hb = max(.15, .52 * H - .72)
        rows = []
        for i in range(nr):
            s_ = i / (nr - 1)
            rr = R + .05 + s_ * 3.2
            hh = hb * (1. - s_) ** 1.8 + .02
            row = []
            for j in range(na):
                a = j / na * 2 * math.pi
                if abs(((a - (a0 + (door_side + .5) * 2 * math.pi / n)) + math.pi) % (2 * math.pi) - math.pi) < .5:
                    hh2 = hh * .15             # lối vào phía sau không đắp đất
                else:
                    hh2 = hh
                px, py = rr * math.cos(a), rr * math.sin(a)
                wx, wy = x + px * math.cos(yaw) - py * math.sin(yaw), y + px * math.sin(yaw) + py * math.cos(yaw)
                nz = .12 * _noise.noise(Vector((px * .7, py * .7, 3.)))
                row.append(eb.verts.new((px, py, _gz(wx, wy) - z0 + hh2 + nz - .05)))
            rows.append(row)
        for ra, rb in zip(rows[:-1], rows[1:]):
            for j in range(na):
                eb.faces.new((ra[j], ra[(j + 1) % na], rb[(j + 1) % na], rb[j]))
        try:
            em = slope_mat(('brown_mud_02', 2.2, '8C7A5E', 1.), ('excavated_soil_wall', 2.0, '7A6650', 1.), steep=(.75, .92), amt=.03, bump=.8)
        except Exception:
            em = _mound_mat()
        eo = _mkobj(eb, 'PillboxBerm', [em], (x, y, z0))
        eo.rotation_euler = (0, 0, yaw)
        objs.append(eo)
    if era != 'vietnam' or rng.random() < .5:   # cỏ ngụy trang trên nóc
        for i in range(rng.randint(4, 8)):
            try:
                a, rr = rng.uniform(0, 6.28), rng.uniform(0, R * .7)
                place(['grass_medium_02', 'grass_medium_01', 'shrub_02'][i % 3], x + rr * math.cos(a), y + rr * math.sin(a), z0 + H + .5, rng.uniform(0, 6.28), rng.uniform(.5, .9))
            except Exception:
                pass
    else:                                     # bao cát xếp trên nóc
        bags = [pbr('fabric_pattern_05', 1.2, tint='9A8A66', amt=.9, bump=.8, vary=.3)]
        for i in range(10):
            a = a0 + i * 2 * math.pi / 10
            try:
                sandbag(x + (R - .1) * math.cos(a), y + (R - .1) * math.sin(a), z0 + H + .56, a + math.pi / 2, bags[0])
            except Exception:
                pass
    d = _dirv(yaw + math.pi)                   # hướng mặt trước (về -Y khi yaw = 0)
    front = Vector((x + d.x * (R + .25), y + d.y * (R + .25), _gz(x + d.x * (R + .25), y + d.y * (R + .25))))
    return {'objs': objs, 'c': Vector((x, y, z0)), 'R': R, 'H': H, 'n': n, 'yaw': yaw, 'front': front, 'mat': conc, 'z0': z0, 'big': big}


def _pillbox_ruin(pb, rng):
    """Lô cốt sau khi bị bộc phá: tường còn lại gãy lởm chởm, mảng mái đổ nghiêng sập vào trong, cốt thép cong lòi ra, gạch đá vụn."""
    x, y, z0, R, H, n, yaw = pb['c'].x, pb['c'].y, pb['z0'], pb['R'], pb['H'], pb['n'], pb['yaw']
    conc = pb['mat']
    dark = wmat('pb_burnt', '1A1714', .95)
    mb = MB()
    mc = mb.mi(conc)
    bm = mb.bm
    th = .6
    a0 = -math.pi / 2 - math.pi / n
    ph = rng.uniform(0, 40)
    for k in range(n):
        a, b = a0 + k * 2 * math.pi / n, a0 + (k + 1) * 2 * math.pi / n
        ca, sa, cb, sb = math.cos(a), math.sin(a), math.cos(b), math.sin(b)
        m = 6
        for i in range(m):
            u0, u1 = i / m, (i + 1) / m
            def top(u):
                aa = a + (b - a) * u
                t = H * (.55 + .4 * _noise.noise(Vector((math.cos(aa) * 2., math.sin(aa) * 2., ph))))
                if k == 0 or k == n - 1 or (n > 6 and k in (1, n - 2)):
                    t *= .35                  # mặt trước bị thổi bay gần hết
                return max(.15, t)
            t0_, t1_ = top(u0), top(u1)
            def P(u, z, d):
                r = R - th * d
                return Vector((r * (ca + (cb - ca) * u), r * (sa + (sb - sa) * u), z))
            v = [bm.verts.new(P(u0, 0, 0)), bm.verts.new(P(u1, 0, 0)), bm.verts.new(P(u1, t1_, 0)), bm.verts.new(P(u0, t0_, 0)),
                 bm.verts.new(P(u0, 0, 1)), bm.verts.new(P(u1, 0, 1)), bm.verts.new(P(u1, t1_ - .06, 1)), bm.verts.new(P(u0, t0_ - .06, 1))]
            for q in ((0, 1, 2, 3), (5, 4, 7, 6), (3, 2, 6, 7)):
                f = bm.faces.new([v[j] for j in q])
                f.material_index = mc
            if i == 0:
                f = bm.faces.new([v[j] for j in (4, 0, 3, 7)])
                f.material_index = mc
            if i == m - 1:
                f = bm.faces.new([v[j] for j in (1, 5, 6, 2)])
                f.material_index = mc
    _rough_up(bm, .05, 2.2, ph)
    # mảng mái lớn gãy, một đầu tựa trên tường còn lại, một đầu chúi xuống sàn
    mb.box((0., R * .15, H * .55), (R * 1.5, R * 1.25, .42), conc, rot=(rng.uniform(.35, .5), rng.uniform(-.25, .25), rng.uniform(-.4, .4)))
    mb.box((R * .4, -R * .3, .35), (R * .7, R * .5, .38), conc, rot=(rng.uniform(-.6, -.3), rng.uniform(.2, .5), rng.uniform(0, 1.)))
    mb.poly([((R - th) * math.cos(a0 + k * 2 * math.pi / n), (R - th) * math.sin(a0 + k * 2 * math.pi / n), .05) for k in range(n)], dark)
    mb.xform((x, y, z0), (0, 0, yaw))
    o = mb.obj('PillboxRuin', bevel=.02)
    objs = [o]
    reb = []                                   # cốt thép cong lòi ra ở mép gãy
    steel = wmat('rebar', '3B2E26', .7, .6)
    for i in range(rng.randint(10, 16)):
        a = a0 + rng.uniform(0, 2 * math.pi)
        r = R - th * rng.uniform(.2, .8)
        bx_, by_ = r * math.cos(a), r * math.sin(a)
        zt = H * rng.uniform(.25, .6)
        p0 = Vector((bx_, by_, zt))
        bend = Vector((math.cos(a) * rng.uniform(.1, .5), math.sin(a) * rng.uniform(.1, .5), rng.uniform(.2, .7)))
        pts = [p0, p0 + bend * .5 + Vector((0, 0, .1)), p0 + bend + Vector((rng.uniform(-.2, .2), rng.uniform(-.2, .2), -rng.uniform(0, .3)))]
        reb.append([tuple(Matrix.Rotation(yaw, 3, 'Z') @ p + Vector((x, y, z0))) for p in pts])
    objs.append(_wire_curve('Rebar', reb, .012, steel))
    for i in range(rng.randint(14, 22)):      # tảng bê tông vỡ quanh chân
        a = rng.uniform(0, 6.28)
        rr = R * rng.uniform(.9, 2.4)
        px, py = x + rr * math.cos(a), y + rr * math.sin(a)
        objs.append(rubble(px, py, _gz(px, py), rng.uniform(.12, .5), conc, rng))
    return objs


def _wire_curve(name, polylines, width, mat, res=0):
    """Nhiều đường dây (danh sách điểm) gộp trong một đối tượng đường cong có tiết diện tròn nhỏ."""
    c = bpy.data.curves.new(name, 'CURVE')
    c.dimensions = '3D'
    c.bevel_depth = width
    c.bevel_resolution = res
    c.use_fill_caps = False
    for pts in polylines:
        if len(pts) < 2:
            continue
        sp = c.splines.new('POLY')
        sp.points.add(len(pts) - 1)
        for pt, p in zip(sp.points, pts):
            pt.co = (p[0], p[1], p[2], 1.)
    c.materials.append(mat)
    o = bpy.data.objects.new(name, c)
    S.collection.objects.link(o)
    return o


def _wire_mat():
    return _cache(('mat', 'barbwire'), lambda: wmat('barbwire', '3E352D', .55, .75))


def _barbs(path, step, rng, size=.045):
    """Gai thép: cứ mỗi đoạn step trên dây có một nút gai gồm hai đoạn ngắn bắt chéo nhau."""
    out = []
    acc, nxt = 0., rng.uniform(0, step)
    for a, b in zip(path[:-1], path[1:]):
        a, b = Vector(a), Vector(b)
        L = (b - a).length
        if L < 1e-6:
            continue
        d = (b - a) / L
        while acc + L >= nxt:
            p = a + d * (nxt - acc)
            side = d.cross(Vector((0, 0, 1)))
            if side.length < 1e-3:
                side = Vector((1, 0, 0))
            side.normalize()
            up = side.cross(d).normalized()
            for k in range(2):
                ang = rng.uniform(0, 3.14) + k * 1.57
                v = (side * math.cos(ang) + up * math.sin(ang)) * size
                out.append([tuple(p - v + d * .01 * (k - .5)), tuple(p + v - d * .01 * (k - .5))])
            nxt += step * rng.uniform(.85, 1.15)
        acc += L
    return out


def _sag_path(pa, pb, sag, n=8, jit=0., rng=None):
    pa, pb = Vector(pa), Vector(pb)
    pts = []
    for t in range(n + 1):
        u = t / n
        p = pa.lerp(pb, u)
        p.z -= sag * math.sin(math.pi * u)
        if jit and rng and 0 < t < n:
            p += Vector((rng.uniform(-jit, jit), rng.uniform(-jit, jit), rng.uniform(-jit, jit)))
        pts.append(tuple(p))
    return pts


def barbed_wire(x0, x1, y, rng, mat_post, mat_wire=None, z=(.38, .72, 1.02), step=1.8):
    """Hàng rào thép gai thật: cọc gỗ đóng nghiêng lệch, cứ vài cọc có giá chữ X; bốn tầng dây chùng giữa hai cọc, hai dây chéo,
    gai thật dọc dây (nút hai đoạn bắt chéo); mặt đất theo địa hình."""
    wm = mat_wire if mat_wire is not None else _wire_mat()
    step = max(1.8, step * 1.45)
    xs = [x0 + i * step for i in range(int((x1 - x0) / step) + 1)]
    if len(xs) < 2:
        xs = [x0, x1]
    tops = []
    zz = list(z) + [z[-1] + .26]
    for i, x in enumerate(xs):
        yy = y + rng.uniform(-.12, .12)
        g = _gz(x, yy)
        lean = (rng.uniform(-.06, .06), rng.uniform(-.08, .08))
        h = rng.uniform(1.18, 1.36)
        trunk((x, yy, g - .15), (x + lean[0], yy + lean[1], g + h), .045, .035, mat_post, 6)
        tops.append((x, yy, g, lean, h))
        if i % 3 == 1:                         # giá chữ X chống
            for s_ in (-1, 1):
                trunk((x - .55, yy + s_ * .05, g - .05), (x + .55, yy - s_ * .05, g + 1.05), .035, .03, mat_post, 6)
                trunk((x + .55, yy + s_ * .05, g - .05), (x - .55, yy - s_ * .05, g + 1.05), .035, .03, mat_post, 6)
    lines = []
    for k, hz in enumerate(zz):
        for a, b in zip(tops[:-1], tops[1:]):
            pa = (a[0] + a[3][0] * hz / a[4], a[1] + a[3][1] * hz / a[4], a[2] + hz)
            pb = (b[0] + b[3][0] * hz / b[4], b[1] + b[3][1] * hz / b[4], b[2] + hz)
            lines.append(_sag_path(pa, pb, rng.uniform(.03, .1), 8, .012, rng))
    for a, b in zip(tops[:-1], tops[1:]):     # dây chéo giữa hai cọc
        if rng.random() < .7:
            lines.append(_sag_path((a[0], a[1], a[2] + zz[0]), (b[0], b[1], b[2] + zz[-1]), .05, 8, .01, rng))
    barbs = []
    for ln in lines:
        barbs += _barbs(ln, .14, rng)
    _wire_curve('Wire', lines, .0028, wm)
    _wire_curve('Barbs', barbs, .0022, wm)
    return xs


def concertina(x0, x1, y, rng, r=.42, pitch=.2):
    """Cuộn thép gai (dây lò xo) trải dài trên mặt đất, các vòng hơi méo, xẹp ở chỗ đất trũng, có gai."""
    wm = _wire_mat()
    pts = []
    L = x1 - x0
    nturn = int(L / pitch)
    seg = 12
    ph = rng.uniform(0, 9)
    for i in range(nturn * seg + 1):
        u = i / seg
        x = x0 + u * pitch
        a = u * 2 * math.pi
        rr = r * (1. + .1 * _noise.noise(Vector((x * .8, ph, 1.)))) * (1. + .06 * math.sin(a * 3.1 + ph))
        yy = y + .25 * _noise.noise(Vector((x * .15, ph, 4.)))
        g = _gz(x, yy)
        pts.append((x + .05 * math.sin(a * 1.7), yy + rr * math.cos(a), g + rr * .92 + rr * .9 * math.sin(a)))
    chunks = [pts[i:i + 241] for i in range(0, len(pts) - 1, 240)]
    _wire_curve('Concertina', chunks, .003, wm)
    _wire_curve('ConcBarbs', _barbs(pts, .2, rng, .04), .0022, wm)
    for k in range(int(L / 4.) + 1):           # cọc giữ cuộn dây
        x = x0 + k * 4. + rng.uniform(-.3, .3)
        g = _gz(x, y)
        trunk((x, y + r * 1.05, g - .1), (x, y + r * 1.05, g + 1.0), .03, .025, _cache(('mat', 'picket'), lambda: wmat('picket', '3A3530', .6, .6)), 6)


# ------------------------------------------------------------------------------------------------ nhà thật: tường dày có lỗ cửa, mái ngói từng hàng, nhà bị bắn
_house_old = house


def _plaster(rng, hexcol=None):
    return pbr('concrete_wall_008', 1.8, tint=hexcol or rng.choice(('D2C6AC', 'C8B898', 'BFAE90', 'DCD0B8', 'B4A386')), amt=.78, bump=.55, vary=.4, sat=.5, val=.82)


def house(x, y, w, d, rot, rng, style='eu', wall_hex=None, roof_hex=None, hgt=2.7, dmg=0):
    """Nhà thật (kiểu eu / timber): tường dày 0,3 m có lỗ cửa sổ và cửa đi thật (má cửa, bậu đá, khung gỗ, cánh cửa lõm vào, cửa chớp),
    chân tường đá, mái có độ dày với từng hàng ngói đổ bóng, bờ nóc, diềm mái chìa, ống khói. dmg = 1: tường thủng một mảng, mái sập một khoảng
    lộ kèo gỗ, gạch ngói vụn; dmg = 2: chỉ còn tường gãy lởm chởm, không mái, kèo cháy đen. Nhà sàn, nhà tranh dùng mẫu cũ."""
    if style not in ('eu', 'timber'):
        return _house_old(x, y, w, d, rot, rng, style, wall_hex, roof_hex, hgt)
    if dmg >= 2:
        return _house_ruin(x, y, w, d, rot, rng, wall_hex)
    th = .3
    mb = MB()
    bm = mb.bm
    _z0 = _gz(x, y)
    wallm = (_flaked(_plaster(rng, wall_hex), _z0, hgt + 1., 'house_wall%d' % rng.randrange(10 ** 6), soot=.45) if dmg == 1
             else _conc_age(_plaster(rng, wall_hex), _z0, hgt + 1., 'house_wall%d' % rng.randrange(10 ** 6), moss=.18))
    stone = pbr('stone_wall_03', 1.2, tint='9A9286', amt=.4, bump=1., vary=.35, val=.75)
    roofm = wmat('tiles2', roof_hex or rng.choice(('8A4A32', '7E4630', '964E36', '6E4A3A', '7A5A48')), .82)
    woodm = wmat('frame2', rng.choice(('4A3A2A', '5A4632', '3E4A3E', '4A5260')), .75)
    voidm = wmat('void', '0D0B09', .95)
    beam = wmat('beam', '3A2C1E', .85)
    mw, ms, mr, mwd, mv = mb.mi(wallm), mb.mi(stone), mb.mi(roofm), mb.mi(woodm), mb.mi(voidm)
    corners = [(-w / 2, -d / 2), (w / 2, -d / 2), (w / 2, d / 2), (-w / 2, d / 2)]
    rh = 1.7 + w * .16
    breach = None
    if dmg == 1:
        breach = (rng.choice((1, 3)), rng.uniform(.25, .55))     # cạnh bị thủng và vị trí
    win_list = []
    for k in range(4):
        (ax, ay), (bx_, by_) = corners[k], corners[(k + 1) % 4]
        L = math.hypot(bx_ - ax, by_ - ay)
        nx, ny = (by_ - ay) / L, -(bx_ - ax) / L          # pháp tuyến ra ngoài

        def P(u, z, dd, ax=ax, ay=ay, bx_=bx_, by_=by_, nx=nx, ny=ny):
            return (ax + (bx_ - ax) * u - nx * th * dd, ay + (by_ - ay) * u - ny * th * dd, z)
        holes = []
        nwin = max(1, int(L / 2.4))
        for i in range(nwin):
            uc = (i + .5) / nwin
            hw = .45 / L
            if k == 0 and i == nwin // 2:     # cửa đi ở mặt trước
                holes.append((uc - .5 / L, uc + .5 / L, 0., 2.05))
                win_list.append(('door', k, uc, L))
            else:
                holes.append((uc - hw, uc + hw, 1.0, 2.15))
                win_list.append(('win', k, uc, L))
        if breach and breach[0] == k:
            uc = breach[1]
            holes = [h for h in holes if not (h[0] < uc + 1.1 / L and h[1] > uc - 1.1 / L)]
            win_list = [wv for wv in win_list if not (wv[1] == k and abs(wv[2] - uc) < 1.3 / L)]
            holes.append((uc - .9 / L, uc + .9 / L, .35, 2.2))
        _wall_grid(bm, P, [0., 1.], [0., .55, hgt], holes, mw)
        # chân tường đá (lớp ốp dày hơn)
        mb.poly([P(0, -.2, -.06), P(1, -.2, -.06), P(1, .55, -.06), P(0, .55, -.06)], ms)
    # đầu hồi (tam giác) hai đầu
    for sy in (-1, 1):
        yv = sy * d / 2
        for dd in (0., th):
            yy = yv - sy * dd
            pts = [(-w / 2 + (th if dd else 0), yy, hgt), (w / 2 - (th if dd else 0), yy, hgt), (0., yy, hgt + rh - (.1 if dd else 0))]
            mb.poly(pts if (sy > 0) != bool(dd) else pts[::-1], mw)
    # cửa sổ, cửa đi: khung gỗ lùi vào 0,1 m, kính tối, cửa chớp, bậu đá
    for kind, k, uc, L in win_list:
        (ax, ay), (bx_, by_) = corners[k], corners[(k + 1) % 4]
        nx, ny = (by_ - ay) / L, -(bx_ - ax) / L
        cx, cy = ax + (bx_ - ax) * uc, ay + (by_ - ay) * uc
        ang = math.atan2(by_ - ay, bx_ - ax)
        inset = .1
        px, py = cx - nx * inset, cy - ny * inset
        if kind == 'door':
            mb.box((px, py, 1.02), (.98, .06, 2.03), woodm, rot=(0, 0, ang))
            for j in range(4):                 # ván cửa
                mb.box((px + nx * .035 + math.cos(ang) * (-.36 + j * .24), py + ny * .035 + math.sin(ang) * (-.36 + j * .24), 1.02), (.02, .02, 1.9), voidm, rot=(0, 0, ang))
            mb.box((cx + nx * .12, cy + ny * .12, .06), (1.3, .45, .12), stone, rot=(0, 0, ang))   # bậc thềm
        else:
            mb.box((px - nx * .04, py - ny * .04, 1.575), (.88, .03, 1.13), voidm, rot=(0, 0, ang))
            for zz_, hh_ in ((1.02, .05), (2.13, .05), (1.575, .04)):
                mb.box((px, py, zz_), (.9, .07, hh_), woodm, rot=(0, 0, ang))
            for s_ in (-1, 1):
                mb.box((px + math.cos(ang) * s_ * .43, py + math.sin(ang) * s_ * .43, 1.575), (.05, .07, 1.15), woodm, rot=(0, 0, ang))
            mb.box((px, py, 1.575), (.04, .07, 1.1), woodm, rot=(0, 0, ang))
            mb.box((cx + nx * .06, cy + ny * .06, .97), (1.04, .22, .07), stone, rot=(0, 0, ang))     # bậu cửa đá chìa ra
            if rng.random() < .65:             # cửa chớp mở sát tường hai bên
                for s_ in (-1, 1):
                    mb.box((cx + nx * .04 + math.cos(ang) * s_ * .7, cy + ny * .04 + math.sin(ang) * s_ * .7, 1.575), (.45, .035, 1.12), woodm, rot=(0, 0, ang))
                    for jj in range(5):
                        mb.box((cx + nx * .062 + math.cos(ang) * s_ * .7, cy + ny * .062 + math.sin(ang) * s_ * .7, 1.1 + jj * .22), (.42, .012, .03), voidm, rot=(0, 0, ang))
    # mái: hai mái dốc có độ dày, mỗi hàng ngói là một bậc đổ bóng, diềm chìa 0,35 m
    ov = .38
    slope_len = math.hypot(w / 2 + ov, rh + ov * rh / (w / 2))
    rows = max(6, int(slope_len / .3))
    hole = None
    if dmg == 1:
        hole = (rng.choice((-1, 1)), rng.uniform(-.25, .25) * d, rng.uniform(1.2, 2.2), rng.uniform(.35, .75))   # mái nào, tâm y, rộng, vị trí theo dốc
    for sx in (-1, 1):
        eave = Vector((sx * (w / 2 + ov), 0., hgt - ov * rh / (w / 2)))
        ridge = Vector((0., 0., hgt + rh))
        for i in range(rows):
            u0, u1 = i / rows, (i + 1) / rows
            pa, pb = eave.lerp(ridge, u0), eave.lerp(ridge, u1)
            segs = [(-d / 2 - ov, d / 2 + ov)]
            if hole and hole[0] == sx and abs((u0 + u1) / 2 - hole[3]) < .2:
                c, hw = hole[1], hole[2] / 2
                hw *= 1. - abs((u0 + u1) / 2 - hole[3]) / .2 * .5
                segs = [(-d / 2 - ov, c - hw * (1 + .3 * rng.random())), (c + hw * (1 + .3 * rng.random()), d / 2 + ov)]
            for y0_, y1_ in segs:
                if y1_ - y0_ < .1:
                    continue
                lip = .045
                v = [bm.verts.new((pa.x, y0_, pa.z - lip)), bm.verts.new((pa.x, y1_, pa.z - lip)), bm.verts.new((pb.x, y1_, pb.z)), bm.verts.new((pb.x, y0_, pb.z)),
                     bm.verts.new((pa.x, y0_, pa.z + .02)), bm.verts.new((pa.x, y1_, pa.z + .02))]
                for q in ((4, 5, 2, 3), (0, 1, 5, 4)):
                    f = bm.faces.new([v[j] for j in q] if sx > 0 else [v[j] for j in q][::-1])
                    f.material_index = mr
        # mặt dưới mái (nhìn từ dưới diềm)
        mb.poly([(eave.x, -d / 2 - ov, eave.z - .08), (eave.x, d / 2 + ov, eave.z - .08), (0., d / 2 + ov, ridge.z - .08), (0., -d / 2 - ov, ridge.z - .08)][::(1 if sx < 0 else -1)], beam)
        mb.box((eave.x, 0., eave.z - .06), (.06, d + 2 * ov, .16), woodm)          # diềm mái
    mb.cyl((0., -d / 2 - ov, hgt + rh + .04), (0., d / 2 + ov, hgt + rh + .04), .11, m=roofm, seg=8)  # bờ nóc
    if hole:                                    # kèo gỗ lộ ra ở chỗ mái sập
        sx = hole[0]
        for j in range(4):
            yy = hole[1] - hole[2] / 2 + j * hole[2] / 3
            e = Vector((sx * (w / 2), yy, hgt))
            mb.cyl(tuple(e), (0., yy + rng.uniform(-.1, .1), hgt + rh - rng.uniform(0, .8)), .07, m=beam, seg=6)
    if rng.random() < .8:
        cxh = w * rng.choice((.25, -.25))
        mb.box((cxh, d * .2, hgt + rh * .55), (.6, .6, rh * 1.0 + .6), pbr('broken_brick_wall', 1.3, tint='A08E80', amt=.85, bump=1.1, vary=.45, sat=.42, val=.6))
    if style == 'timber':                       # khung gỗ lộ ngoài tường
        for k in range(int(w / 1.2) + 1):
            mb.box((-w / 2 + k * w / int(w / 1.2), -d / 2 - .02, hgt / 2), (.14, .05, hgt), beam)
        mb.box((0, -d / 2 - .02, hgt - .12), (w, .05, .16), beam)
        mb.box((0, -d / 2 - .02, 1.0), (w, .05, .14), beam)
    _rough_up(bm, .008, 3., rng.uniform(0, 20))
    mb.xform((x, y, _gz(x, y) - .05), (0, 0, rot))
    o = mb.obj('House', bevel=.015)
    for p_ in o.data.polygons:
        p_.use_smooth = False
    if dmg == 1:                                 # gạch ngói vụn dưới chỗ thủng
        brick = pbr('broken_brick_wall', 1.3, tint='A08E80', amt=.85, bump=1.1, vary=.45, sat=.42, val=.6)
        for i in range(rng.randint(8, 14)):
            px, py = x + rng.uniform(-w * .7, w * .7), y + rng.uniform(-d * .7, d * .7)
            rubble(px, py, _gz(px, py), rng.uniform(.1, .32), brick if rng.random() < .6 else wallm, rng)
    return o


def _house_ruin(x, y, w, d, rot, rng, wall_hex=None):
    """Nhà bị bắn sập: bốn mảng tường gãy lởm chởm (không mái), khung cửa sổ trống, kèo cháy đen đổ chéo, đống gạch vữa."""
    z0 = _gz(x, y)
    wallm = _flaked(_plaster(rng, wall_hex), z0, 3.4, 'ruin_wall%d' % rng.randrange(10 ** 6), soot=.85)
    brick = _conc_age(pbr('broken_brick_wall', 1.3, tint='A08E80', amt=.85, bump=1.1, vary=.45, sat=.42, val=.6), z0, 3.4, 'ruin_brick%d' % rng.randrange(10 ** 6), moss=.2)
    ca, sa = math.cos(rot), math.sin(rot)
    def W(px, py):
        return x + px * ca - py * sa, y + px * sa + py * ca
    for k, (cx, cy, ww, yaw) in enumerate(((0., -d / 2, w, 0.), (w / 2, 0., d, math.pi / 2), (0., d / 2, w, math.pi), (-w / 2, 0., d, -math.pi / 2))):
        if rng.random() < .15:
            continue
        wx, wy = W(cx, cy)
        o = broken_wall(wx, wy, _gz(wx, wy), ww, rng.uniform(1.6, 3.4), yaw + rot, wallm if rng.random() < .7 else brick, rng, thick=.3)
    burnt = wmat('burnt', '15110E', .9)
    for i in range(rng.randint(3, 5)):
        px, py = rng.uniform(-w * .4, w * .4), rng.uniform(-d * .4, d * .4)
        a, b = W(px - 1.5, py), W(px + 1.5, py + rng.uniform(-1, 1))
        trunk((a[0], a[1], _gz(*a) + rng.uniform(0, 1.6)), (b[0], b[1], _gz(*b) + rng.uniform(0, .3)), .08, .07, burnt, 6)
    for i in range(rng.randint(14, 22)):
        px, py = rng.uniform(-w * .5, w * .5), rng.uniform(-d * .5, d * .5)
        a = W(px, py)
        rubble(a[0], a[1], _gz(*a), rng.uniform(.15, .5), brick if rng.random() < .5 else wallm, rng)
    return None


def war_houses(rng, n=None, y0=10., y1=22., era='ww2', dmg_bias=.6):
    """Dãy nhà cạnh chiến trường: một số còn nguyên, một số bị thủng mái, một số chỉ còn tường đổ."""
    n = n or rng.randint(2, 4)
    style = 'eu' if era in ('ww2', 'modern') else 'timber' if era == 'medieval' else None
    out = []
    for i in range(n):
        x = -16 + i * (32 / max(1, n - 1)) + rng.uniform(-2, 2) if n > 1 else rng.uniform(-8, 8)
        yy = rng.uniform(y0, y1)
        w, d = rng.uniform(5.5, 8.), rng.uniform(4.5, 6.5)
        r_ = rng.random()
        dmg = 0 if r_ > dmg_bias else 1 if r_ > dmg_bias * .45 else 2
        if style is None:                         # Đông Dương: nhà tranh / nhà sàn (mẫu cũ), có khi cháy
            out.append(_house_old(x, yy, w * .8, d * .8, rng.uniform(-.3, .3) + math.pi, rng, rng.choice(('thatch', 'stilts'))))
            continue
        out.append(house(x, yy, w, d, rng.uniform(-.25, .25) + math.pi * (i % 2) * 0, rng, style, dmg=dmg))
    return out


# ------------------------------------------------------------------------------------------------ bộc phá: lính công binh chạy khom tới, ngồi đặt khối thuốc, chạy ra nằm rạp, nổ
def _yaw_to(a, b):
    d = Vector(b) - Vector(a)
    return math.atan2(-d.x, d.y)


def _satchel_obj():
    mb = MB()
    cv = pbr('fabric_pattern_05', 1.4, tint='6E6648', amt=.9, bump=.8, vary=.3)
    mb.box((0, 0, .13), (.42, .26, .26), cv)
    mb.box((0, -.135, .15), (.3, .02, .14), wmat('flap', '5A543A', .9))
    mb.cyl((-.16, 0, .26), (.16, 0, .26), .015, m=wmat('strap', '4A4232', .9), seg=5)
    return mb.obj('Satchel', bevel=.02)


class Sapper:
    """Một lính công binh theo kịch bản riêng: chạy khom từ a tới sát mục tiêu, ngồi xổm đặt bộc phá (động tác thật CMU 77_08),
    châm ngòi (tia lửa + khói ngòi), quay chạy ra xa rồi nằm rạp chờ nổ. Trả về thời điểm nổ qua .t_boom."""

    def __init__(s, rng, era, side, start, target, t_arrive, away=9.):
        s.rng = random.Random(rng.random())
        s.a, s.b = Vector(start), Vector(target)
        vi = rng.randrange(2)
        s.bank = _crowd_bank(side, era, vi, 'sapper')
        s.ckey = (side, era, vi, 'sapper')
        s.ue = None
        dist = (s.b - s.a).length
        s.t0 = max(0., t_arrive - dist / 2.2)           # chạy khom 2,2 m/giây cho chân không trượt
        s.ta = t_arrive
        s.tp = s.ta + clip_len('plant') / 30. if s.bank else s.ta + 2.3
        d = (s.a - s.b)
        d.z = 0
        d = d.normalized() if d.length > 1e-4 else Vector((0, -1, 0))
        s.c = s.b + d * away
        s.c.z = _gz(s.c.x, s.c.y)
        s.tr = s.tp + .3 + away / 3.4
        s.tdown = s.tr + 1.4
        s.t_boom = s.tr + s.rng.uniform(1.0, 1.5)
        s.place = s.b + (s.b - s.a).normalized() * .45 if (s.b - s.a).length > 1e-3 else s.b
        s.place.z = _gz(s.place.x, s.place.y)
        s.bag = _satchel_obj()
        s.bag.rotation_euler = (0, 0, _yaw_to(s.a, s.b))
        s.spark = _puff('fire', s.rng)
        if s.bank:
            s.o = bpy.data.objects.new('Sapper', s.bank['run_crouch'][0])
            S.collection.objects.link(s.o)
        else:
            s.o = None
        Plume(s.rng, 'smoke', still((s.place.x, s.place.y, s.place.z + .3)), n=8, life=1.6, r0=.04, r1=.32, rise=.9, density=.4, t_on=s.tp - .3, t_off=s.t_boom, spread=.06)
        _add(s)

    def _pos(s, t):
        """(vị trí, yaw, clip, khung 0..1)"""
        if t < s.t0:
            return s.a, _yaw_to(s.a, s.b), 'run_crouch', 0., True
        if t < s.ta:
            u = (t - s.t0) / max(1e-3, s.ta - s.t0)
            p = s.a.lerp(s.b, u)
            return Vector((p.x, p.y, _gz(p.x, p.y))), _yaw_to(s.a, s.b), 'run_crouch', ((t - s.t0) * 30. / clip_len('run_crouch')) % 1., False
        if t < s.tp:
            return s.b, _yaw_to(s.a, s.b), 'plant', min(.999, (t - s.ta) / (s.tp - s.ta)), False
        if t < s.tp + .3:
            return s.b, _yaw_to(s.b, s.c), 'run', 0., False
        if t < s.tr:
            u = (t - s.tp - .3) / max(1e-3, s.tr - s.tp - .3)
            p = s.b.lerp(s.c, u)
            return Vector((p.x, p.y, _gz(p.x, p.y))), _yaw_to(s.b, s.c), 'run', ((t - s.tp) * 30. / clip_len('run')) % 1., False
        if t < s.tdown:
            return s.c, _yaw_to(s.b, s.c), 'prone_down', min(.999, (t - s.tr) / 1.4), False
        return s.c, _yaw_to(s.b, s.c), 'prone_aim', ((t - s.tdown) * 8. / clip_len('prone_aim')) % 1., True

    def update(s, t):
        p, yaw, clip, u, loop = s._pos(t)
        if s.o is not None:
            s.ue = (clip if clip in s.bank else 'run_crouch', u, clip in ('run_crouch', 'run', 'prone_aim'))
            fr = s.bank.get(clip) or s.bank['run_crouch']
            s.o.data = fr[min(len(fr) - 1, int(u * len(fr)))]
            s.o.location = p
            s.o.rotation_euler = (0, 0, yaw + math.pi)
        placed = t >= s.ta + (s.tp - s.ta) * .55
        if t >= s.t_boom:
            s.bag.hide_render = True
        elif placed:
            s.bag.hide_render = False
            s.bag.location = s.place
        else:                                         # đeo bên hông khi chạy tới
            d = _dirv(yaw)
            sd = Vector((d.y, -d.x, 0.))
            s.bag.hide_render = s.o is None
            s.bag.location = p + sd * .22 + Vector((0, 0, .72 if clip == 'run_crouch' else .3))
        if s.tp - .35 <= t < s.t_boom:                # tia lửa ngòi nổ chập chờn
            f = .5 + .5 * math.sin(t * 41.) * math.sin(t * 17.3)
            _put(s.spark, (s.place.x, s.place.y, s.place.z + .3), .035 + .03 * f, .9, (1., .8, .4))
        else:
            s.spark.hide_render = True


class _Swap:
    def __init__(s, before, after, t0):
        s.before, s.after, s.t0 = [o for o in before if o], [o for o in after if o], t0
        _add(s)

    def update(s, t):
        on = t >= s.t0
        for o in s.before:
            o.hide_render = on
        for o in s.after:
            o.hide_render = not on


def demo_pillbox(rng, pb, t0):
    """Lô cốt nổ tung tại t0: chớp, cầu lửa, cột đất, các tảng bê tông bay theo đường đạn đạo rồi nằm lại, lô cốt nguyên thay bằng phế tích, khói đen bốc lâu."""
    c, R, H = pb['c'], pb['R'], pb['H']
    ctr = Vector((c.x, c.y, c.z + H * .6))
    Boom(rng, 'fire', tuple(ctr), t0, 2.0 if not pb['big'] else 2.6)
    Boom(rng, 'dirt', (c.x, c.y, _gz(c.x, c.y)), t0 + .04, 1.7)
    ruin = _pillbox_ruin(pb, rng)
    for o in ruin:
        if o:
            o.hide_render = True
    _Swap(pb['objs'][:1], ruin, t0)
    chunks = []
    for i in range(16):
        a = rng.uniform(0, 6.28)
        sz = rng.uniform(.18, .55)
        o = rubble(0, 0, 0, sz, pb['mat'], rng)
        o.hide_render = True
        p0 = ctr + Vector((math.cos(a) * R * .6, math.sin(a) * R * .6, rng.uniform(-.4, .5)))
        sp = rng.uniform(4., 11.)
        v = Vector((math.cos(a) * sp, math.sin(a) * sp, rng.uniform(4., 12.)))
        chunks.append((o, p0, v, (rng.uniform(-6, 6), rng.uniform(-6, 6), rng.uniform(-6, 6))))

    class _Land:
        def update(_s, t):
            u = t - t0
            for o, p0, v, spin in chunks:
                if u <= 0:
                    o.hide_render = True
                    continue
                gz_ = _gz(p0.x + v.x * u, p0.y + v.y * u)
                tl = (v.z + math.sqrt(max(0., v.z * v.z + 2 * 9.8 * max(0., p0.z - gz_)))) / 9.8
                te = min(u, tl)
                q = p0 + v * te
                q.z = max(gz_ + .05, p0.z + v.z * te - 4.9 * te * te)
                o.hide_render = False
                o.location = q
                o.rotation_euler = (spin[0] * te, spin[1] * te, spin[2] * te)
    _add(_Land())
    Plume(rng, 'smoke', still((c.x, c.y, c.z + H)), n=20, life=9., r0=1.2, r1=6., rise=2.6, density=.85, t_on=t0 + .3, spread=1.4, dark=.35)
    Plume(rng, 'fire', still((c.x, c.y, c.z + H * .4)), n=6, life=.8, r0=.5, r1=1.3, rise=1., density=.8, t_on=t0 + .2, t_off=t0 + 6., fire=True, spread=.6)


def bunker_assault(rng, era, pb=None):
    """Kịch bản «bộc phá lô cốt»: dựng lô cốt (nếu chưa có), lính công binh chạy tới đặt bộc phá, rồi nổ."""
    dur = BAT.get('dur', 8.)
    if pb is None:
        x, y = rng.uniform(-5, 5), rng.uniform(13, 18)
        pb = pillbox(x, y, rng, era, rng.uniform(-.25, .25))
    f = pb['front']
    side = rng.choice((-1, 1))
    tgt = f + Vector((side * pb['R'] * .35, 0, 0))
    t_arr = max(1.6, dur * .22)
    start = tgt + Vector((side * rng.uniform(3., 6.), -2.2 * (t_arr - .1), 0.))
    start.z = _gz(start.x, start.y)
    sp = Sapper(rng, era, 'a', start, tgt, t_arr, away=rng.uniform(8., 11.))
    demo_pillbox(rng, pb, sp.t_boom)
    BAT['bunker_boom'] = sp.t_boom
    return pb, sp


# ------------------------------------------------------------------------------------------------ lính ở nền: thay đạn giữa hai loạt bắn, trúng đạn ngã ngửa (xa máy quay, không máu)
_tp_plan0 = Troop._make_plan
_tp_upd0 = Troop.update


def _tp_plan(s):
    _tp_plan0(s)
    s.fall_yaw = 0.
    if s.era not in ('ww2', 'vietnam') or not s.bank:
        return
    r = s.rng
    dur = BAT.get('dur', 8.) + 2.
    fight = BAT.get('fight', .6)
    if s.mode in ('aim', 'kneel') and 'reload' in s.bank and r.random() < .5:
        t_r = r.uniform(1.0, max(1.2, dur - 4.5))
        g = s._seg(t_r)
        if g[2] in ('aim', 'crouch_aim') and g[1] - t_r > 2.4:
            i = s.plan.index(g)
            s.plan[i:i + 1] = [(g[0], t_r, g[2], True), (t_r, t_r + 2.0, 'reload', False), (t_r + 2.0, g[1], g[2], True)]
    if 'fall_back' not in s.bank or s.mode == 'prone' or fight < .45 or BAT.get('scen') == 'quiet':
        return
    p0, _ = s.fn(0.)
    if Vector((p0[0], p0[1])).length < 15.:          # không cho ngã gần máy quay (lời kể không đồ họa: ngã ở xa)
        return
    if r.random() > (.07 if s.side == 'a' else .16) * min(1.6, fight * 1.5):
        return
    cands = []
    for b in BAT.get('booms') or ():
        q, _ = s.fn(b.t0)
        if (Vector(b.pos) - Vector(q)).length < 9. * b.size:
            cands.append(b.t0 + r.uniform(.05, .25))
    t_h = r.choice(cands) if cands and r.random() < .75 else r.uniform(dur * .25, dur * .75)
    if not (1. < t_h < dur - 2.5):
        return
    keep = [g for g in s.plan if g[0] < t_h]
    if not keep:
        return
    keep[-1] = (keep[-1][0], t_h, keep[-1][2], keep[-1][3])
    s.plan = keep + [(t_h, t_h + 2.0, 'fall_back', False), (t_h + 2.0, dur + 9., 'dead', True)]
    s.ducks = [x for x in s.ducks if x < t_h - 2.6]
    s.fall_yaw = r.uniform(-.6, .6)


def _tp_update(s, t):
    if s.bank and s.plan is None:
        s._make_plan()
    if s.bank and s.plan:
        g = s._seg(t)
        if g[2] in ('fall_back', 'dead'):
            p, yaw = s.fn(s._travel(t))
            fr = s.meshes.get('fall_back')
            u = min(.999, (t - g[0]) * 30. / clip_len('fall_back')) if g[2] == 'fall_back' else .999
            s.o.data = fr[min(len(fr) - 1, int(u * len(fr)))]
            s.aiming = False
            s.o.location = p
            s.o.rotation_euler = (0, 0, yaw + math.pi + s.fall_yaw)
            return
    return _tp_upd0(s, t)


Troop._make_plan = _tp_plan
Troop.update = _tp_update


# ------------------------------------------------------------------------------------------------ xe trên mặt đất: bám theo địa hình (cao độ, chúc ngóc, nghiêng theo dốc), rung máy nhẹ
GROUND_VEH = ('tank', 'truck', 'jeep', 'halftrack', 'apc', 'cart', 'siege_tower', 'ram', 'artillery', 'cannon')
_mv_upd0 = Mover.update


def _mv_update(s, t):
    kind = s.o.get('vkind') if hasattr(s.o, 'get') else None
    if kind not in GROUND_VEH:
        return _mv_upd0(s, t)
    if s.t_end is not None and t > s.t_end:
        s.o.hide_render = True
        return
    p, yaw, pit, rol = s.fn(t)
    if not hasattr(s, '_LB'):
        try:
            L, B = _vehicle_dims(s.o)
        except Exception:
            L, B = 5., 2.6
        sc = s.o.scale[0] if s.o.scale[0] else 1.
        s._LB = (L * sc * .42, B * sc * .42)
    hl, hb = s._LB
    f, sd = _dirv(yaw), Vector((math.cos(yaw), math.sin(yaw), 0.))
    zf = _gz(p[0] + f.x * hl, p[1] + f.y * hl)
    zb = _gz(p[0] - f.x * hl, p[1] - f.y * hl)
    zr = _gz(p[0] + sd.x * hb, p[1] + sd.y * hb)
    zl = _gz(p[0] - sd.x * hb, p[1] - sd.y * hb)
    z = max((zf + zb + zr + zl) / 4., _gz(p[0], p[1]) - .05)
    gp = math.atan2(zf - zb, 2 * hl)
    gr = math.atan2(zl - zr, 2 * hb)
    vib = .006 * math.sin(t * 37. + hl) + .004 * math.sin(t * 23.)
    s.o.location = (p[0], p[1], z + vib)
    s.o.rotation_euler = (Matrix.Rotation(yaw, 3, 'Z') @ Matrix.Rotation(gp + pit * .3, 3, 'X') @ Matrix.Rotation(gr + rol * .3, 3, 'Y')).to_euler()


Mover.update = _mv_update


# ------------------------------------------------------------------------------------------------ khói cuộn: khối khói gồ ghề nhiều múi (súp lơ), không còn là quả cầu tròn
_ico_old = _ico
_ICO_N = [0]


def _ico(kind, sub=2):
    if kind not in ('smoke', 'dust', 'dirt', 'mud', 'spray'):
        return _ico_old(kind, sub)
    _ICO_N[0] += 1
    var = _ICO_N[0] % 5

    def mk():
        bm = bmesh.new()
        bmesh.ops.create_icosphere(bm, subdivisions=3, radius=1.)
        rr = random.Random(911 + var * 17 + len(kind) * 3)
        lobes = [(Vector((rr.uniform(-1, 1), rr.uniform(-1, 1), rr.uniform(-.2, 1.))).normalized(), rr.uniform(.22, .45), rr.uniform(.55, .85)) for _ in range(rr.randint(6, 9))]
        off = Vector((rr.uniform(0, 40), rr.uniform(0, 40), rr.uniform(0, 40)))
        for v in bm.verts:
            dv = v.co.normalized()
            k = 1.
            for cdir, amp, wdt in lobes:
                x_ = max(0., dv.dot(cdir) - wdt) / (1. - wdt)
                k += amp * x_ * x_ * (3 - 2 * x_)
            k += .18 * _noise.noise(dv * 2.1 + off) + .08 * _noise.noise(dv * 4.6 + off)
            v.co = dv * k * .8
        me = bpy.data.meshes.new('pfl_' + kind)
        bm.to_mesh(me)
        bm.free()
        for p in me.polygons:
            p.use_smooth = True
        me.materials.append(_pmat(kind))
        return me
    return _cache(('mesh', kind, 'lumpy', var), mk)


# ------------------------------------------------------------------------------------------------ công sự theo kịch bản: thêm lô cốt, nhà cửa; thép gai có thêm cuộn dây
_compose_cover_old = compose_cover


def compose_cover(k, rng, mats, skip=()):
    _compose_cover_old(k, rng, mats, skip)
    sp = _spec()
    cover = [c for c in sp.get('cover', ()) if c not in skip]
    era = BAT.get('era', 'ww2')
    if 'pillbox' in cover and era in ('ww2', 'vietnam') and not BAT.get('pillbox'):
        try:
            BAT['pillbox'] = pillbox(rng.uniform(-7, 7), rng.uniform(12, 18), rng, era, rng.uniform(-.3, .3))
        except Exception as _e:
            print('PILLBOX_FAIL', _e, flush=True)
    if 'houses' in cover:
        try:
            war_houses(rng, None, 12., 24., era, .75 if sp.get('battle') not in ('quiet', 'march') else .35)
        except Exception as _e:
            print('HOUSES_FAIL', _e, flush=True)
    if 'wire' in cover and era in ('ww2', 'vietnam'):
        try:
            x0 = rng.uniform(-18, -10)
            concertina(x0, x0 + rng.uniform(14, 26), rng.uniform(3.6, 6.5), rng)
        except Exception as _e:
            print('CONC_FAIL', _e, flush=True)
    if 'ruins' in cover and era in ('ww2',) and rng.random() < .7:
        try:
            war_houses(rng, rng.randint(1, 2), 14., 24., era, 1.)
        except Exception as _e:
            print('HOUSES_FAIL', _e, flush=True)


_battle_populate_old = battle_populate


def battle_populate(k, tod, rng, era, var):
    _battle_populate_old(k, tod, rng, era, var)
    sp = _spec_of()
    if sp.get('demolish') == 'bunker' and era in ('ww2', 'vietnam') and k not in ('sea', 'sky', 'airfield'):
        try:
            bunker_assault(rng, era, BAT.get('pillbox'))
        except Exception as _e:
            import traceback
            print('BUNKER_FAIL', _e, traceback.format_exc().splitlines()[-3:], flush=True)


_war_env_pb = war_env


def war_env(k, tod, rng):
    BAT.pop('pillbox', None)                    # lô cốt của cảnh trước không dùng lại
    BAT.pop('bunker_boom', None)
    return _war_env_pb(k, tod, rng)
