"""Bối cảnh «Chiến tranh» chân thực: địa hình có độ cao thấp, bầu trời thật (HDRI), vật liệu ảnh thật (CC0), cây cối, công sự.

File này được life-blender.py nạp (exec) trong cùng không gian tên, nên dùng được S, box, shape, tone, light, point_light, glow...
Mọi tài nguyên nằm ở MuseVideoStudio/assets/env (xem assets/env/CREDITS.md). Thiếu thư mục này thì life-blender.py tự dùng bối cảnh khối cũ.
"""
import math, random, json
import bmesh
from mathutils import Vector, Matrix, Euler, noise as _noise

ENV = ASSETS / 'env'
HAVE_ENV = (ENV / 'textures').is_dir() and (ENV / 'hdri').is_dir()
_IMG = {}
PBR = {}
PROTO = {}


def env_reset():
    """Sang cảnh mới (setup() xóa sạch dữ liệu Blender) thì mọi bộ nhớ đệm giữ tham chiếu cũ phải bỏ, nếu không sẽ lỗi «StructRNA ... has been removed»."""
    for name in ('_IMG', 'PBR', 'PROTO', '_PINE', '_BAG', '_SMK', 'ENV_SPEC'):
        d = globals().get(name)
        if isinstance(d, dict):
            d.clear()


def _load(path, cs='sRGB'):
    key = (str(path), cs)
    if key not in _IMG:
        im = bpy.data.images.load(str(path), check_existing=True)
        im.colorspace_settings.name = cs
        _IMG[key] = im
    return _IMG[key]


def _rgb3(h):
    return _rgb(h)[:3]


def pbr(name, tile=2.0, tint=None, amt=0.0, rough=1.0, bump=0.35, vary=0.30, antitile=True, color=None, emission=None, sat=None, val=None):
    """Chất liệu ảnh thật chiếu theo toạ độ thế giới (không cần UV, không lệ thuộc kích thước vật), có nhiễu phá lặp ô vuông."""
    key = (name, tile, tint, amt, rough, bump, vary, antitile, color, sat, val)
    if key in PBR:
        return PBR[key]
    d = ENV / 'textures' / name
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes['Principled BSDF']
    geo = nt.nodes.new('ShaderNodeNewGeometry')
    nodes = {}

    def mapping(scale, rot):
        mp = nt.nodes.new('ShaderNodeMapping')
        mp.inputs['Scale'].default_value = (1 / scale,) * 3
        mp.inputs['Rotation'].default_value = (0, 0, rot)
        nt.links.new(geo.outputs['Position'], mp.inputs['Vector'])
        return mp

    def tex(tag, cs, mp):
        f = d / f'{name}_{tag}.jpg'
        if not f.exists():
            f = d / f'{name}_{tag}.png'
        if not f.exists():
            return None
        n = nt.nodes.new('ShaderNodeTexImage')
        n.image = _load(f, cs)
        n.projection = 'BOX'
        n.projection_blend = .25
        nt.links.new(mp.outputs['Vector'], n.inputs['Vector'])
        return n

    mp1 = mapping(tile, 0.)
    mp2 = mapping(tile * 2.63, .64)
    mix_f = None
    if antitile:
        nz = nt.nodes.new('ShaderNodeTexNoise')
        nz.inputs['Scale'].default_value = .18
        nz.inputs['Detail'].default_value = 2.
        nt.links.new(geo.outputs['Position'], nz.inputs['Vector'])
        mix_f = nz.outputs['Fac']

    def blended(tag, cs, kind='RGB'):
        a = tex(tag, cs, mp1)
        if a is None:
            return None
        if not antitile:
            return a.outputs['Color']
        c = tex(tag, cs, mp2)
        mx = nt.nodes.new('ShaderNodeMixRGB')
        nt.links.new(mix_f, mx.inputs['Fac'])
        nt.links.new(a.outputs['Color'], mx.inputs['Color1'])
        nt.links.new(c.outputs['Color'], mx.inputs['Color2'])
        return mx.outputs['Color']

    col = blended('diff', 'sRGB')
    if col is None:
        base = color or '8A7A60'
        c = nt.nodes.new('ShaderNodeRGB')
        c.outputs[0].default_value = _rgb(base)
        col = c.outputs[0]
    # nhiễu màu cỡ lớn: chỗ đậm chỗ nhạt
    if vary:
        n2 = nt.nodes.new('ShaderNodeTexNoise')
        n2.inputs['Scale'].default_value = .9
        n2.inputs['Detail'].default_value = 4.
        nt.links.new(geo.outputs['Position'], n2.inputs['Vector'])
        rp = nt.nodes.new('ShaderNodeMapRange')
        rp.inputs['To Min'].default_value = 1. - vary
        rp.inputs['To Max'].default_value = 1. + vary * .6
        nt.links.new(n2.outputs['Fac'], rp.inputs['Value'])
        mv = nt.nodes.new('ShaderNodeMixRGB')
        mv.blend_type = 'MULTIPLY'
        mv.inputs['Fac'].default_value = 1.
        nt.links.new(col, mv.inputs['Color1'])
        gr = nt.nodes.new('ShaderNodeCombineXYZ')
        for i in range(3):
            nt.links.new(rp.outputs['Result'], gr.inputs[i])
        nt.links.new(gr.outputs['Vector'], mv.inputs['Color2'])
        col = mv.outputs['Color']
    if tint:
        mt = nt.nodes.new('ShaderNodeMixRGB')
        mt.blend_type = 'MULTIPLY'
        mt.inputs['Fac'].default_value = amt or 1.
        mt.inputs['Color2'].default_value = _rgb(tint)
        nt.links.new(col, mt.inputs['Color1'])
        col = mt.outputs['Color']
    if sat is not None or val is not None:
        hs = nt.nodes.new('ShaderNodeHueSaturation')
        hs.inputs['Saturation'].default_value = 1. if sat is None else sat
        hs.inputs['Value'].default_value = 1. if val is None else val
        nt.links.new(col, hs.inputs['Color'])
        col = hs.outputs['Color']
    nt.links.new(col, b.inputs['Base Color'])
    rg = blended('rough', 'Non-Color')
    if rg is not None:
        mr = nt.nodes.new('ShaderNodeMath')
        mr.operation = 'MULTIPLY'
        mr.inputs[1].default_value = rough
        sp = nt.nodes.new('ShaderNodeSeparateColor')
        nt.links.new(rg, sp.inputs['Color'])
        nt.links.new(sp.outputs[0], mr.inputs[0])
        nt.links.new(mr.outputs[0], b.inputs['Roughness'])
    else:
        b.inputs['Roughness'].default_value = .85
    if bump:
        bw = nt.nodes.new('ShaderNodeRGBToBW')
        nt.links.new(col if not tint else blended('diff', 'sRGB') or col, bw.inputs['Color'])
        bm = nt.nodes.new('ShaderNodeBump')
        bm.inputs['Strength'].default_value = bump
        bm.inputs['Distance'].default_value = .02
        nt.links.new(bw.outputs[0], bm.inputs['Height'])
        nt.links.new(bm.outputs['Normal'], b.inputs['Normal'])
    PBR[key] = m
    return m


def paint(o, mat):
    o.data.materials.clear()
    o.data.materials.append(mat)
    return o


def smooth(o):
    for p in o.data.polygons:
        p.use_smooth = True
    return o


# ------------------------------------------------------------------------------------------------ mô hình CC0 dùng chung
def proto(name):
    """Nạp mô hình glTF một lần, gộp thành một vật, rồi nhân bản chung dữ liệu."""
    if name in PROTO:
        return PROTO[name]
    f = ENV / 'models' / name / f'{name}.gltf'
    if not f.exists():
        PROTO[name] = None
        return None
    before = set(bpy.data.objects.keys())
    bpy.ops.import_scene.gltf(filepath=str(f))
    names = set(bpy.data.objects.keys()) - before
    new = [bpy.data.objects[n] for n in names]
    meshes = [o for o in new if o.type == 'MESH']
    if not meshes:
        PROTO[name] = None
        return None
    bpy.ops.object.select_all(action='DESELECT')
    for o in meshes:
        mw = o.matrix_world.copy()
        o.parent = None
        o.matrix_world = mw
        o.select_set(True)
    bpy.context.view_layer.objects.active = meshes[0]
    if len(meshes) > 1:
        bpy.ops.object.join()
    obj = bpy.context.view_layer.objects.active
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
    for n in names:
        o = bpy.data.objects.get(n)
        if o is not None and o is not obj:
            bpy.data.objects.remove(o, do_unlink=True)
    for c in list(obj.users_collection):
        c.objects.unlink(obj)
    PROTO[name] = obj
    return obj


def bush(x, y, s=1., fern=False):
    """Bụi cây dựng bằng khối lá có đục lỗ (các mô hình shrub/fern tải về mất kênh trong suốt nên trông như quả trứng xám)."""
    rng = random.Random(int(abs(x * 977 + y * 131 + s * 17) * 1000) % 99991)
    base = ('3F5A2B', '56602F', '6B6A3A', '4A5E30')[rng.randrange(4)] if not fern else '35542A'
    mat = bpy.data.materials.get('leaf ' + base) or leaf_mat(base, .30)
    k = 0
    for i in range(rng.randint(4, 6) if not fern else 3):
        a = rng.uniform(0, 6.283)
        rr = rng.uniform(.0, .45) * s
        r = s * rng.uniform(.26, .42) * (1. if not fern else .55)
        k = blob((x + math.cos(a) * rr, y + math.sin(a) * rr, r * .62 * (1 + rng.uniform(0, .4))), r, rng, mat, rough=.5)
    return k


def place(name, x, y, z=0., rz=0., s=1., rx=0., ry=0., parent=None):
    if name in ('shrub_02', 'fern_02'):
        return bush(x, y, s, fern=(name == 'fern_02'))
    p = proto(name)
    if p is None:
        return None
    o = p.copy()
    o.location = (x, y, z)
    o.rotation_euler = (rx, ry, rz)
    o.scale = (s, s, s) if not isinstance(s, tuple) else s
    S.collection.objects.link(o)
    if parent:
        o.parent = parent
    return o


# ------------------------------------------------------------------------------------------------ địa hình và đường chân trời
def smoothstep(a, b, x):
    t = max(0., min(1., (x - a) / (b - a)))
    return t * t * (3 - 2 * t)


def terrain(rng, mat, x0=-34, x1=34, y0=-9, y1=44, step=.42, amp=.9, flat=3.4, crater=0, seed=0., raise_=None):
    """Mặt đất lồi lõm. Vùng y < flat để phẳng (chỗ diễn viên đứng); xa hơn thì gập ghềnh và có hố đạn."""
    nx = int((x1 - x0) / step) + 1
    ny = int((y1 - y0) / step) + 1
    bm = bmesh.new()
    grid = []
    # mỗi truyện / mỗi lần ghé một dáng đất khác: lệch hạt giống nhiễu, độ gồ ghề và số hố đạn theo rng của cảnh
    seed = seed + rng.uniform(0., 500.)
    amp = amp * rng.uniform(.7, 1.5)
    if crater:
        crater = max(0, crater + rng.randint(-2, 5))
    sp = _spec()
    tk = sp.get('terrain')        # dáng đất do kịch bản của cảnh đặt
    if tk == 'flat':
        amp *= .3
        crater = min(crater, 2)
    elif tk == 'hills':
        amp *= 2.3
    elif tk == 'craters':
        crater = crater + rng.randint(9, 15)
    elif tk == 'riverbank':
        amp *= .6
    cr = [(rng.uniform(-16, 16), rng.uniform(flat + 3, 24), rng.uniform(.9, 2.6)) for _ in range(crater)]
    tr = None
    if 'trench' in sp.get('cover', ()) and not raise_:      # chiến hào đào thật vào đất: đường zíc zắc, vách dốc, ụ đất phía trước
        ty = rng.uniform(flat + 3.2, flat + 6.)
        tr = (ty, rng.uniform(2.6, 4.), rng.uniform(.8, 1.6), rng.uniform(0, 6.28))
        ENV_SPEC['_trench'] = tr
    rv = None
    if tk == 'riverbank':          # lòng sông cạn chảy ngang phía xa: bờ dốc, đáy bùn
        rv = (rng.uniform(flat + 9., flat + 14.), rng.uniform(3.5, 6.), rng.uniform(0, 6.28))
        ENV_SPEC['_river'] = rv

    def height(x, y):
        f = smoothstep(flat, flat + 3.5, y)
        h = (_noise.fractal(Vector((x * .09, y * .09, seed)), .9, 2.1, 4) * amp
             + _noise.fractal(Vector((x * .5, y * .5, seed + 9.)), .8, 2., 3) * .045) * f
        for cx, cy, r in cr:
            d = math.hypot(x - cx, y - cy)
            if d < r * 1.7:
                h -= (math.exp(-(d / r) ** 2 * 1.6) * r * .30 - math.exp(-((d - r * 1.05) / (r * .38)) ** 2) * r * .09) * f
        if raise_:
            h += raise_[2] * smoothstep(raise_[0], raise_[1], y)
        if tr:
            cy = trench_y(x)
            d = abs(y - cy)
            h -= 1.45 * (1. - smoothstep(.45, .85, d))                       # lòng hào sâu ~1.4 m, rộng ~1 m
            h += .38 * math.exp(-((y - cy + 1.25) / .45) ** 2)               # ụ đất đào lên đắp phía trước (phía địch)
        if rv:
            cy = rv[0] + 1.6 * math.sin(x * .08 + rv[2])
            d = abs(y - cy)
            h -= 1.1 * (1. - smoothstep(rv[1] * .35, rv[1] * .6, d))
        return h

    def trench_y(x):
        ty, per, amp_, ph = tr
        u = (x / per + ph) % 2.
        return ty + amp_ * (abs(u - 1.) - .5) * 2. * .5   # zíc zắc: các đoạn thẳng gãy góc như hào thật
    for j in range(ny):
        row = []
        for i in range(nx):
            x = x0 + i * step
            y = y0 + j * step
            row.append(bm.verts.new((x, y, height(x, y))))
        grid.append(row)
    if tr:
        ENV_SPEC['_trench_y'] = trench_y
    if '_gz_from' in globals():       # lính, xe, cây ở nền đứng đúng trên mặt đất gồ ghề (không lơ lửng / chìm)
        globals()['_gz_from'](lambda x, y: height(x, y) if x0 <= x <= x1 and y0 <= y <= y1 else 0.)
    for j in range(ny - 1):
        for i in range(nx - 1):
            bm.faces.new((grid[j][i], grid[j][i + 1], grid[j + 1][i + 1], grid[j + 1][i]))
    me = bpy.data.meshes.new('Terrain')
    bm.to_mesh(me)
    bm.free()
    o = bpy.data.objects.new('Terrain', me)
    S.collection.objects.link(o)
    smooth(o)
    o.data.materials.append(mat)
    return o


def ridge_h(x, height, seed, rough=1.):
    return max(.2, height * (.55 + .45 * _noise.fractal(Vector((x * .035, seed, 0)), .9, 2.1, 5)) + height * .25 * _noise.fractal(Vector((x * .11, seed + 4, 0)), .8, 2., 3) * rough)


_PINE = {}


def pine_proto():
    if 'p' in _PINE:
        return _PINE['p']
    bm = bmesh.new()
    for k, (z, r, d) in enumerate(((0, 1., 1.6), (1.0, .78, 1.5), (1.9, .52, 1.4))):
        bmesh.ops.create_cone(bm, cap_ends=True, segments=7, radius1=r, radius2=.02, depth=d,
                              matrix=Matrix.Translation((0, 0, z + d / 2 + .6)))
    me = bpy.data.meshes.new('PineFar')
    bm.to_mesh(me)
    bm.free()
    _PINE['p'] = me
    return me


def broad_proto():
    if 'b' in _PINE:
        return _PINE['b']
    bm = bmesh.new()
    for (x, y, z, r) in ((0, 0, 1.6, 1.0), (.6, .1, 1.3, .75), (-.55, -.1, 1.25, .78), (.1, .3, 2.1, .7)):
        bmesh.ops.create_icosphere(bm, subdivisions=1, radius=r, matrix=Matrix.Translation((x, y, z)))
    me = bpy.data.meshes.new('BroadFar')
    bm.to_mesh(me)
    bm.free()
    _PINE['b'] = me
    return me


def forest_on_ridge(y, height, rng, mat, x0, x1, seed, rough, n, size=(1., 1.8), kind='pine', depth=26.):
    me = pine_proto() if kind == 'pine' else broad_proto()
    for i in range(n):
        x = rng.uniform(x0, x1)
        yy = y + rng.uniform(0, depth * .5)
        h = ridge_h(x, height, seed, rough) * (1 - (yy - y) / depth * .9)
        sc = rng.uniform(*size)
        o = bpy.data.objects.new('FarTree', me)
        o.location = (x, yy, h - .4)
        o.scale = (sc * rng.uniform(.85, 1.2), sc * rng.uniform(.85, 1.2), sc * rng.uniform(.9, 1.4))
        o.rotation_euler = (0, 0, rng.uniform(0, 6.28))
        S.collection.objects.link(o)
        if i == 0:
            me.materials.clear()
            me.materials.append(mat)
        o.visible_shadow = False


def ridge(y, height, rng, mat, x0=-70, x1=70, depth=26., step=1.2, seed=0., rough=1., trees=None, kind='pine', tsize=(1., 1.8)):
    """Dãy đồi/núi xa: mặt cắt đỉnh gồ ghề, phủ màu xa; trees = vật liệu cây xa (rặng cây phủ trên đồi)."""
    n = int((x1 - x0) / step) + 1
    bm = bmesh.new()
    top, bot = [], []
    seed = seed + rng.uniform(0., 500.)          # dáng đồi xa khác nhau giữa các truyện / các lần ghé
    height = height * rng.uniform(.7, 1.45)
    y = y + rng.uniform(-3., 6.)
    for i in range(n):
        x = x0 + i * step
        h = ridge_h(x, height, seed, rough)
        top.append(bm.verts.new((x, y, h)))
        bot.append(bm.verts.new((x, y, -.6)))
        top.append(bm.verts.new((x, y + depth * .6, max(.1, h * .55))))
        bot.append(bm.verts.new((x, y + depth, -.6)))
    for i in range(n - 1):
        a, b, c, d = top[i * 2], top[i * 2 + 1], top[i * 2 + 2], top[i * 2 + 3]
        bm.faces.new((a, c, d, b))
        bm.faces.new((top[i * 2], bot[i * 2], bot[i * 2 + 2], top[i * 2 + 2]))
    me = bpy.data.meshes.new('Ridge')
    bm.to_mesh(me)
    bm.free()
    o = bpy.data.objects.new('Ridge', me)
    S.collection.objects.link(o)
    smooth(o)
    o.data.materials.append(mat)
    if trees is not None:
        forest_on_ridge(y, height, rng, trees, x0, x1, seed, rough, int((x1 - x0) * 4.2), tsize, kind, depth)
    return o


def haze_mat(base, haze, amt, rough=1.):
    """Màu phẳng nhuốm sương theo độ xa (amt 0..1)."""
    m = bpy.data.materials.new('haze ' + base)
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes['Principled BSDF']
    c1, c2 = _rgb(base), _rgb(haze)
    col = tuple(c1[i] * (1 - amt) + c2[i] * amt for i in range(3)) + (1,)
    b.inputs['Base Color'].default_value = col
    b.inputs['Roughness'].default_value = rough
    for k in ('Specular IOR Level', 'Specular'):
        if k in b.inputs:
            b.inputs[k].default_value = 0.
    nz = nt.nodes.new('ShaderNodeTexNoise')
    nz.inputs['Scale'].default_value = 2.2
    nz.inputs['Detail'].default_value = 8.
    g = nt.nodes.new('ShaderNodeNewGeometry')
    nt.links.new(g.outputs['Position'], nz.inputs['Vector'])
    ramp = nt.nodes.new('ShaderNodeValToRGB')
    ramp.color_ramp.elements[0].color = tuple(x * .55 for x in col[:3]) + (1,)
    ramp.color_ramp.elements[1].color = tuple(min(1., x * .95) for x in col[:3]) + (1,)
    nt.links.new(nz.outputs['Fac'], ramp.inputs['Fac'])
    nt.links.new(ramp.outputs['Color'], b.inputs['Base Color'])
    return m


# ------------------------------------------------------------------------------------------------ bầu trời, nắng, sương
HD = json.loads((ENV / 'hdri' / 'hdri.json').read_text()) if HAVE_ENV and (ENV / 'hdri' / 'hdri.json').exists() else {}
SKY_FILE = {'morning': 'kloofendal_misty_morning_puresky', 'day': 'kloofendal_48d_partly_cloudy_puresky',
            'evening': 'belfast_sunset_puresky', 'night': 'moonlit_golf'}


SKY_POOL = {'morning': ['kloofendal_misty_morning_puresky', 'kloofendal_28d_misty_puresky'],
            'day': ['kloofendal_48d_partly_cloudy_puresky', 'kloofendal_48d_partly_cloudy_puresky', 'kloofendal_28d_misty_puresky'],
            'evening': ['belfast_sunset_puresky'], 'night': ['moonlit_golf'], 'overcast': ['kloofendal_overcast_puresky']}


def _fcurves(idblock_tree):
    """Các đường hoạt ảnh của cây nút (Blender 4 và 5 cất ở chỗ khác nhau)."""
    ad = idblock_tree.animation_data
    if not ad or not ad.action:
        return []
    act = ad.action
    if hasattr(act, 'fcurves'):
        try:
            return list(act.fcurves)
        except Exception:
            pass
    out = []
    for ly in getattr(act, 'layers', []):
        for stp in ly.strips:
            for cb in getattr(stp, 'channelbags', []):
                out += list(cb.fcurves)
    return out


def env_sky(tod, overcast=False, haze=None, azimuth_deg=None, strength=None):
    """Bầu trời HDRI thật + đèn nắng đặt đúng hướng mặt trời trong ảnh trời."""
    sc = globals().get('BAT_SC') or {}
    wsp = (sc.get('war') or {}).get('weather', '')
    try:        # mỗi cảnh một bầu trời: chọn ảnh trời trong nhóm hợp giờ / thời tiết, xoay khác nhau, mây trôi chậm theo thời gian
        rs = random.Random(stable(T.get('visualSeed', 0), 'sky', sc.get('place', ''), round(float(sc.get('t0', 0)), 2)))
    except Exception:
        rs = random.Random(7)
    pool = SKY_POOL['overcast'] if overcast else SKY_POOL.get(tod, [SKY_FILE[tod]])
    if wsp == 'fog' and tod in ('morning', 'day') and not overcast:
        pool = ['kloofendal_28d_misty_puresky', 'kloofendal_misty_morning_puresky']
    name = rs.choice([n for n in pool if (ENV / 'hdri' / (n + '.hdr')).exists()] or [SKY_FILE[tod]])
    f = ENV / 'hdri' / (name + '.hdr')
    w = S.world
    w.use_nodes = True
    nt = w.node_tree
    try:
        nt.animation_data_clear()      # mây trôi của cảnh trước không được lái bầu trời cảnh này
    except Exception:
        pass
    for n in list(nt.nodes):
        if n.name not in ('World Output', 'Background'):
            nt.nodes.remove(n)
    bg = nt.nodes.get('Background')
    tc = nt.nodes.new('ShaderNodeTexCoord')
    mp = nt.nodes.new('ShaderNodeMapping')
    et = nt.nodes.new('ShaderNodeTexEnvironment')
    et.image = _load(f, 'Linear Rec.709') if False else bpy.data.images.load(str(f), check_existing=True)
    info = HD.get(name, {})
    sdir = Vector(info.get('sun_dir', (0, 1, .5)))
    phi_s = math.atan2(sdir.y, sdir.x)
    # hướng mặt trời trong cảnh: đứng sau-trái máy quay (sáng mặt người), chiều tối thì chếch sau lưng người để có viền sáng
    # ánh nắng xiên từ bên hông (hơi chếch sau) như ảnh phim: có khối, có bóng đổ dài; nắng rọi thẳng từ sau máy quay làm hình phẳng như game
    if azimuth_deg is not None:
        az = azimuth_deg
    elif tod in ('morning', 'day'):
        az = 180. + rs.uniform(10., 42.) * (1 if tod == 'day' else .8)      # từ bên trái, hơi chếch sau máy quay
        if rs.random() < .5:
            az = 180. - az                                                    # hoặc từ bên phải
    else:
        az = {'evening': 58., 'night': -122.}[tod] + rs.uniform(-24., 24.)
    phi_t = math.radians(az)
    mp.inputs['Rotation'].default_value = (0, 0, phi_s - phi_t)
    try:        # mây trôi: bầu trời quay rất chậm quanh trục đứng trong suốt cảnh (vài độ mỗi chục giây)
        fps = float(T.get('fps', 24))
        f0, f1 = int(float(sc.get('t0', 0)) * fps) + 1, int(float(sc.get('t1', 8)) * fps) + 1
        rate = math.radians(rs.uniform(.18, .38) * rs.choice((-1, 1)) * (1.8 if wsp in ('storm', 'rain') else 1.))
        r0 = phi_s - phi_t
        mp.inputs['Rotation'].default_value = (0, 0, r0)
        mp.inputs['Rotation'].keyframe_insert('default_value', frame=f0)
        mp.inputs['Rotation'].default_value = (0, 0, r0 + rate * (f1 - f0) / fps)
        mp.inputs['Rotation'].keyframe_insert('default_value', frame=f1)
        mp.inputs['Rotation'].default_value = (0, 0, r0)
        for fc in _fcurves(nt):
            for kp in fc.keyframe_points:
                kp.interpolation = 'LINEAR'
    except Exception as _e:
        print('SKY_DRIFT_SKIP', _e, flush=True)
    nt.links.new(tc.outputs['Generated'], mp.inputs['Vector'])
    nt.links.new(mp.outputs['Vector'], et.inputs['Vector'])
    if wsp == 'dust':       # bão bụi: trời ngả vàng nâu
        mx = nt.nodes.new('ShaderNodeMix')
        mx.data_type = 'RGBA'
        mx.inputs['Factor'].default_value = .38
        nt.links.new(et.outputs['Color'], mx.inputs['A'])
        mx.inputs['B'].default_value = (.78, .62, .42, 1.)
        nt.links.new(mx.outputs['Result'], bg.inputs['Color'])
    else:
        nt.links.new(et.outputs['Color'], bg.inputs['Color'])
    st = {'morning': .55, 'day': 1.0, 'evening': 1.15, 'night': .30}[tod] if strength is None else strength
    if overcast:
        st = .62 if wsp != 'storm' else .44
    st *= rs.uniform(.88, 1.1)
    bg.inputs['Strength'].default_value = st
    try:        # trời nhìn thẳng (tia từ máy quay) tối hơn một chút so với ánh trời chiếu sáng cảnh: trời giữ màu xanh, mây có khối, không trắng xoá khi ngược nắng
        lp = nt.nodes.new('ShaderNodeLightPath')
        mx2 = nt.nodes.new('ShaderNodeMath')
        mx2.operation = 'MULTIPLY_ADD'
        mx2.inputs[1].default_value = -st * (.42 if not overcast else .25)
        mx2.inputs[2].default_value = st
        nt.links.new(lp.outputs['Is Camera Ray'], mx2.inputs[0])
        nt.links.new(mx2.outputs[0], bg.inputs['Strength'])
    except Exception as _e:
        print('SKY_CAM_SKIP', _e, flush=True)
    # đèn nắng (trời đã có mặt trời nhưng cần bóng đổ sắc nét)
    elev = {'morning': 18., 'day': 34., 'evening': 7., 'night': 38.}[tod]
    dirv = Vector((math.cos(phi_t) * math.cos(math.radians(elev)), math.sin(phi_t) * math.cos(math.radians(elev)), math.sin(math.radians(elev))))
    col = {'morning': (1, .84, .66), 'day': (1, .95, .86), 'evening': (1, .62, .36), 'night': (.55, .66, 1)}[tod]
    pw = {'morning': 2.3, 'day': 4.2, 'evening': 3.4, 'night': .55}[tod]
    if overcast:
        pw *= .25
    d = bpy.data.lights.new('Sun', 'SUN')
    d.energy = pw
    d.color = col
    d.angle = math.radians(1.6 if not overcast else 8.)
    o = bpy.data.objects.new('Sun', d)
    S.collection.objects.link(o)
    o.location = dirv * 30
    o.rotation_euler = (-dirv).to_track_quat('-Z', 'Y').to_euler()
    # sương mù nhẹ (khối khí)
    hz = {'morning': .010, 'day': .0035, 'evening': .0065, 'night': .006}[tod] if haze is None else haze
    if hz > 0:   # sương: khối khí có biên (khối khí vô hạn của thế giới làm bầu trời đen)
        bm = bmesh.new()
        bmesh.ops.create_cube(bm, size=2.0)
        me = bpy.data.meshes.new('Haze')
        bm.to_mesh(me)
        bm.free()
        fb = bpy.data.objects.new('Haze', me)
        fb.location = (0, 14, 5)
        fb.scale = (46, 36, 5)
        S.collection.objects.link(fb)
        fb.display_type = 'WIRE'
        fb.visible_shadow = False
        vm = bpy.data.materials.new('haze volume')
        vm.use_nodes = True
        vt = vm.node_tree
        for n in list(vt.nodes):
            vt.nodes.remove(n)
        vo = vt.nodes.new('ShaderNodeOutputMaterial')
        vs = vt.nodes.new('ShaderNodeVolumeScatter')
        vs.inputs['Density'].default_value = hz
        vs.inputs['Anisotropy'].default_value = .35
        vt.links.new(vs.outputs[0], vo.inputs['Volume'])
        fb.data.materials.append(vm)
    return o, dirv


# ------------------------------------------------------------------------------------------------ cây cối
def leaf_mat(base, var=.28):
    m = bpy.data.materials.new('leaf ' + base)
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes['Principled BSDF']
    g = nt.nodes.new('ShaderNodeNewGeometry')
    n = nt.nodes.new('ShaderNodeTexNoise')
    n.inputs['Scale'].default_value = 2.4
    n.inputs['Detail'].default_value = 8.
    nt.links.new(g.outputs['Position'], n.inputs['Vector'])
    ramp = nt.nodes.new('ShaderNodeValToRGB')
    c = _rgb(base)
    ramp.color_ramp.elements[0].color = tuple(x * (1 - var) for x in c[:3]) + (1,)
    ramp.color_ramp.elements[1].color = tuple(min(1., x * (1 + var)) for x in c[:3]) + (1,)
    nt.links.new(n.outputs['Fac'], ramp.inputs['Fac'])
    nt.links.new(ramp.outputs['Color'], b.inputs['Base Color'])
    n2 = nt.nodes.new('ShaderNodeTexNoise')
    n2.inputs['Scale'].default_value = 40.
    n2.inputs['Detail'].default_value = 6.
    nt.links.new(g.outputs['Position'], n2.inputs['Vector'])
    bm = nt.nodes.new('ShaderNodeBump')
    bm.inputs['Strength'].default_value = .5
    bm.inputs['Distance'].default_value = .03
    nt.links.new(n2.outputs['Fac'], bm.inputs['Height'])
    nt.links.new(bm.outputs['Normal'], b.inputs['Normal'])
    b.inputs['Roughness'].default_value = .62
    # tán lá lởm chởm: nhiễu cắt alpha, rìa khối bị xói nhiều hơn -> thành từng cụm lá
    lw = nt.nodes.new('ShaderNodeLayerWeight')
    lw.inputs['Blend'].default_value = .5
    n3 = nt.nodes.new('ShaderNodeTexNoise')
    n3.inputs['Scale'].default_value = 7.5
    n3.inputs['Detail'].default_value = 10.
    n3.inputs['Roughness'].default_value = .72
    nt.links.new(g.outputs['Position'], n3.inputs['Vector'])
    sub = nt.nodes.new('ShaderNodeMath')
    sub.operation = 'SUBTRACT'
    nt.links.new(n3.outputs['Fac'], sub.inputs[0])
    mulf = nt.nodes.new('ShaderNodeMath')
    mulf.operation = 'MULTIPLY'
    mulf.inputs[1].default_value = .42
    nt.links.new(lw.outputs['Facing'], mulf.inputs[0])
    nt.links.new(mulf.outputs[0], sub.inputs[1])
    mr = nt.nodes.new('ShaderNodeMapRange')
    mr.inputs['From Min'].default_value = .30
    mr.inputs['From Max'].default_value = .40
    nt.links.new(sub.outputs[0], mr.inputs['Value'])
    nt.links.new(mr.outputs['Result'], b.inputs['Alpha'])
    for k in ('Subsurface Weight',):
        try:
            b.inputs[k].default_value = .25
        except Exception:
            pass
    try:
        b.inputs['Subsurface Radius'].default_value = (.6, 1.0, .25)
    except Exception:
        pass
    return m


def blob(c, r, rng, mat, rough=.35, seg=14):
    """Mảng tán lá: cầu bị nhiễu làm biến dạng."""
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=2, radius=1.0)
    sx, sy, sz = rng.uniform(.9, 1.15), rng.uniform(.9, 1.15), rng.uniform(.65, .9)
    off = rng.uniform(0, 100)
    for v in bm.verts:
        p = v.co.copy()
        k = 1. + rough * (_noise.fractal(p * 1.6 + Vector((off, off, off)), .8, 2., 3))
        v.co = Vector((p.x * sx * k * r, p.y * sy * k * r, p.z * sz * k * r))
    me = bpy.data.meshes.new('Blob')
    bm.to_mesh(me)
    bm.free()
    o = bpy.data.objects.new('Foliage', me)
    o.location = c
    S.collection.objects.link(o)
    smooth(o)
    o.data.materials.append(mat)
    return o


def trunk(p0, p1, r0, r1, bark, seg=10):
    p0, p1 = Vector(p0), Vector(p1)
    L = (p1 - p0).length
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=False, segments=seg, radius1=r0, radius2=r1, depth=L)
    me = bpy.data.meshes.new('Trunk')
    bm.to_mesh(me)
    bm.free()
    o = bpy.data.objects.new('Trunk', me)
    o.location = (p0 + p1) / 2
    o.rotation_euler = (p1 - p0).to_track_quat('Z', 'Y').to_euler()
    S.collection.objects.link(o)
    smooth(o)
    o.data.materials.append(bark)
    return o


def tree(x, y, h, rng, kind='broad', bark=None, leaf=None):
    lean = (rng.uniform(-.08, .08), rng.uniform(-.05, .05))
    trunk((x, y, 0), (x + lean[0] * h, y + lean[1] * h, h * (.7 if kind == 'broad' else .96)), h * .026 + .06, h * .012 + .02, bark)
    if kind == 'broad':
        for i in range(13):
            a = rng.uniform(0, 6.283)
            rr = rng.uniform(.10, .46) * h
            blob((x + math.cos(a) * rr * .8, y + math.sin(a) * rr * .8, h * rng.uniform(.58, 1.0)), h * rng.uniform(.14, .22), rng, leaf)
    else:  # thông: các tầng chóp
        for i in range(7):
            z = h * (.22 + i * .115)
            r = h * (.26 - i * .028)
            bm = bmesh.new()
            bmesh.ops.create_cone(bm, cap_ends=False, segments=18, radius1=r, radius2=r * .08, depth=h * .20)
            off = rng.uniform(0, 50)
            for v in bm.verts:
                v.co.x *= 1 + .18 * _noise.noise(v.co * 3 + Vector((off, 0, 0)))
                v.co.y *= 1 + .18 * _noise.noise(v.co * 3 + Vector((0, off, 0)))
            me = bpy.data.meshes.new('Pine')
            bm.to_mesh(me)
            bm.free()
            o = bpy.data.objects.new('Pine tier', me)
            o.location = (x, y, z + h * .1)
            S.collection.objects.link(o)
            smooth(o)
            o.data.materials.append(leaf)


def treeline(rng, y, h0, h1, n, x0, x1, bark, leaf, kind='broad'):
    for i in range(n):
        tree(rng.uniform(x0, x1), y + rng.uniform(-2, 2), rng.uniform(h0, h1), rng, kind, bark, leaf)


# ------------------------------------------------------------------------------------------------ vật liệu nhẹ + chi tiết nhỏ
def cloth_mat(base, var=.22, weave=140., rough=.95):
    m = bpy.data.materials.new('cloth ' + base)
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes['Principled BSDF']
    g = nt.nodes.new('ShaderNodeNewGeometry')
    n = nt.nodes.new('ShaderNodeTexNoise')
    n.inputs['Scale'].default_value = 3.
    n.inputs['Detail'].default_value = 7.
    nt.links.new(g.outputs['Position'], n.inputs['Vector'])
    c = _rgb(base)
    ramp = nt.nodes.new('ShaderNodeValToRGB')
    ramp.color_ramp.elements[0].color = tuple(x * (1 - var) for x in c[:3]) + (1,)
    ramp.color_ramp.elements[1].color = tuple(min(1., x * (1 + var * .8)) for x in c[:3]) + (1,)
    nt.links.new(n.outputs['Fac'], ramp.inputs['Fac'])
    nt.links.new(ramp.outputs['Color'], b.inputs['Base Color'])
    wv = nt.nodes.new('ShaderNodeTexNoise')
    wv.inputs['Scale'].default_value = weave
    wv.inputs['Detail'].default_value = 3.
    nt.links.new(g.outputs['Position'], wv.inputs['Vector'])
    bm = nt.nodes.new('ShaderNodeBump')
    bm.inputs['Strength'].default_value = .5
    bm.inputs['Distance'].default_value = .01
    nt.links.new(wv.outputs['Fac'], bm.inputs['Height'])
    nt.links.new(bm.outputs['Normal'], b.inputs['Normal'])
    b.inputs['Roughness'].default_value = rough
    return m


_BAG = {}


def bag_mesh():
    if 'm' in _BAG:
        return _BAG['m']
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=3, radius=1.0)
    for v in bm.verts:
        p = v.co.copy()
        e = .62
        q = Vector((math.copysign(abs(p.x) ** e, p.x), math.copysign(abs(p.y) ** e, p.y), math.copysign(abs(p.z) ** e, p.z)))
        n = _noise.noise(p * 3.1) * .05
        v.co = Vector((q.x * .27 * (1 + n), q.y * .17 * (1 + n), q.z * .10 * (1 - n * .5)))
    me = bpy.data.meshes.new('Sandbag')
    bm.to_mesh(me)
    bm.free()
    for p in me.polygons:
        p.use_smooth = True
    _BAG['m'] = me
    return me


def sandbag(x, y, z, rz, mat, s=1.):
    o = bpy.data.objects.new('Sandbag', bag_mesh())
    o.location = (x, y, z)
    o.rotation_euler = (0, 0, rz)
    o.scale = (s, s, s)
    S.collection.objects.link(o)
    o.data.materials.clear()
    o.data.materials.append(mat)
    return o


def sandbag_wall(x0, x1, y, rows, rng, mats, z0=0., jitter=.05):
    n = int((x1 - x0) / .50)
    for r in range(rows):
        for i in range(n):
            if r == rows - 1 and rng.random() < .16:
                continue
            sandbag(x0 + i * .50 + (r % 2) * .25 + rng.uniform(-jitter, jitter), y + rng.uniform(-jitter, jitter), z0 + .10 + r * .17, rng.uniform(-.12, .12) + (math.pi if rng.random() < .5 else 0), mats[(i + r) % len(mats)], rng.uniform(.95, 1.06))


def plank(x, y, z, w, d, h, mat, rz=0., rx=0.):
    o = box(x, y, z, w, d, h, '8A7A66')
    o.rotation_euler = (rx, 0, rz)
    paint(o, mat)
    return o


def barbed_wire(x0, x1, y, rng, mat_post, mat_wire, z=(.38, .72, 1.02), step=1.8):
    xs = [x0 + i * step for i in range(int((x1 - x0) / step) + 1)]
    for x in xs:
        trunk((x, y, 0), (x + rng.uniform(-.04, .04), y, 1.15), .03, .025, mat_post, 6)
    for zz in z:
        pts = [(x, y + .06 * math.sin(i * 1.7), zz + .05 * math.sin(i * 2.3) - .06 * (0 if i % 1 == 0 else 1)) for i, x in enumerate(xs)]
        # dây sag giữa hai cột
        pp = []
        for (xa, ya, za), (xb, yb, zb) in zip(pts[:-1], pts[1:]):
            for t in range(6):
                u = t / 6
                pp.append((xa + (xb - xa) * u, ya + (yb - ya) * u, za + (zb - za) * u - .09 * math.sin(math.pi * u)))
        pp.append(pts[-1])
        o = line_detail('Wire', pp, .004, '2A2826', None)
        for k in range(0, len(pp) - 1, 2):   # gai
            a, b = Vector(pp[k]), Vector(pp[k + 1])
            m = (a + b) / 2
            sp = bpy.data.objects.new('Barb', None)
    return xs


def fire(x, y, z, size=1., strength=22., lamp=360.):
    """Ngọn lửa: vài mảnh phát sáng cắt chéo + đèn điểm."""
    for i, (sx, sz, col) in enumerate(((.30, .55, 'FF8A2A'), (.20, .78, 'FFC060'), (.12, .55, 'FFF0B0'))):
        o = shape('cone', (x, y, z + sz * size * .5), (sx * size, sx * size, sz * size * .5), col)
        m = bpy.data.materials.new('fire')
        m.use_nodes = True
        b = m.node_tree.nodes['Principled BSDF']
        c = _rgb(col)
        b.inputs['Base Color'].default_value = c
        b.inputs['Emission Color'].default_value = c
        b.inputs['Emission Strength'].default_value = strength * (1.2 - i * .25)
        o.data.materials.clear()
        o.data.materials.append(m)
        o.rotation_euler.z = i
    point_light('fire ' + str(x), (x, y - .4, z + .6 * size), lamp, (1, .58, .28), .2)


_SMK = {}


def smoke_mat(dark='3E3A36', light='8C8782'):
    """Khói: khối cầu mờ dần ở rìa (không dùng tấm phẳng nên không lộ mép vuông)."""
    key = (dark, light)
    if key in _SMK:
        return _SMK[key]
    m = bpy.data.materials.new('smoke')
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes['Principled BSDF']
    tc = nt.nodes.new('ShaderNodeTexCoord')
    nz = nt.nodes.new('ShaderNodeTexNoise')
    nz.inputs['Scale'].default_value = 1.7
    nz.inputs['Detail'].default_value = 7.
    nz.inputs['Roughness'].default_value = .62
    nz.inputs['Distortion'].default_value = .6
    nt.links.new(tc.outputs['Object'], nz.inputs['Vector'])
    lw = nt.nodes.new('ShaderNodeLayerWeight')
    lw.inputs['Blend'].default_value = .5
    inv = nt.nodes.new('ShaderNodeMath')
    inv.operation = 'SUBTRACT'
    inv.inputs[0].default_value = 1.
    nt.links.new(lw.outputs['Facing'], inv.inputs[1])
    pw = nt.nodes.new('ShaderNodeMath')
    pw.operation = 'POWER'
    pw.inputs[1].default_value = 1.6
    nt.links.new(inv.outputs[0], pw.inputs[0])
    ramp = nt.nodes.new('ShaderNodeValToRGB')
    ramp.color_ramp.elements[0].position = .30
    ramp.color_ramp.elements[1].position = .70
    nt.links.new(nz.outputs['Fac'], ramp.inputs['Fac'])
    bw = nt.nodes.new('ShaderNodeRGBToBW')
    nt.links.new(ramp.outputs['Color'], bw.inputs['Color'])
    mul = nt.nodes.new('ShaderNodeMath')
    mul.operation = 'MULTIPLY'
    nt.links.new(pw.outputs[0], mul.inputs[0])
    nt.links.new(bw.outputs[0], mul.inputs[1])
    amp = nt.nodes.new('ShaderNodeMath')
    amp.operation = 'MULTIPLY'
    amp.inputs[1].default_value = .5
    nt.links.new(mul.outputs[0], amp.inputs[0])
    nt.links.new(amp.outputs[0], b.inputs['Alpha'])
    cr = nt.nodes.new('ShaderNodeValToRGB')
    cr.color_ramp.elements[0].color = _rgb(dark)
    cr.color_ramp.elements[1].color = _rgb(light)
    nt.links.new(nz.outputs['Fac'], cr.inputs['Fac'])
    nt.links.new(cr.outputs['Color'], b.inputs['Base Color'])
    b.inputs['Roughness'].default_value = 1.
    try:
        m.surface_render_method = 'BLENDED'
    except Exception:
        pass
    _SMK[key] = m
    return m


def smoke_col(x, y, rng, h=9, w=1.4, col=None, lift=.55, dark='2A2724', light='7C7771'):
    """Cột khói: chuỗi khối cầu mờ nở dần khi lên cao, ngả theo gió."""
    mat = smoke_mat(dark, light)
    n = int(h * 2)
    for i in range(n):
        t = i / (n - 1)
        r = (.55 + 1.2 * t) * w * rng.uniform(.8, 1.2)
        bm = bmesh.new()
        bmesh.ops.create_icosphere(bm, subdivisions=3, radius=r)
        me = bpy.data.meshes.new('smoke')
        bm.to_mesh(me)
        bm.free()
        o = bpy.data.objects.new('Smoke', me)
        sway = math.sin(t * 4 + x) * .5 * w
        o.location = (x + sway + t * 1.6 * w * rng.uniform(.6, 1.4), y + rng.uniform(-.5, .5), .5 + t * h * .8 * lift * 1.5)
        o.scale = (rng.uniform(.9, 1.2), rng.uniform(.9, 1.2), rng.uniform(.7, .95))
        o.rotation_euler = (rng.uniform(0, 6.28), rng.uniform(0, 6.28), rng.uniform(0, 6.28))
        S.collection.objects.link(o)
        for pl in me.polygons:
            pl.use_smooth = True
        o.data.materials.append(mat)
        o.visible_shadow = False


def props_ground(rng, y0, y1, n, mats=None, xr=(-12, 12), rocks=True, bush=True, grass=True):
    """Rải đá, bụi cây, cỏ thật (mô hình CC0) quanh nền, tránh vùng diễn viên."""
    for i in range(n):
        x = rng.uniform(*xr)
        y = rng.uniform(y0, y1)
        if abs(x) < 5.5 and y < 2.6:
            continue
        k = rng.random()
        if rocks and k < .30:
            place(['rock_07', 'rock_09'][i % 2], x, y, -.02, rng.uniform(0, 6.28), rng.uniform(2.0, 5.5))
        elif bush and k < .55:
            place('shrub_02', x, y, 0, rng.uniform(0, 6.28), rng.uniform(.7, 1.5))
        elif grass:
            place(['grass_medium_02', 'grass_medium_01'][i % 2], x, y, 0, rng.uniform(0, 6.28), rng.uniform(.7, 1.3))


def fg_detail(rng, n=80):
    """Đá cuội, cỏ rải ở tiền cảnh (trước vùng diễn viên) cho đỡ trống."""
    for i in range(n):
        x = rng.uniform(-10, 10)
        y = rng.uniform(-8.0, -.6)
        if rng.random() < .55:
            place(['rock_07', 'rock_09'][i % 2], x, y, -.02, rng.uniform(0, 6.28), rng.uniform(.35, 1.1))
        else:
            place(['grass_medium_02', 'grass_medium_01'][i % 2], x, y, 0, rng.uniform(0, 6.28), rng.uniform(.5, 1.1))


# ------------------------------------------------------------------------------------------------ các địa điểm
def a_tent(x, y, w, l, h, mat, rot=0., eave=.55):
    """Lều vải mái chữ A (khung hộp + mái dốc), không còn hình nón đồ chơi."""
    bm = bmesh.new()
    v = [bm.verts.new(p) for p in (
        (-w / 2, -l / 2, 0), (w / 2, -l / 2, 0), (w / 2, l / 2, 0), (-w / 2, l / 2, 0),
        (-w / 2, -l / 2, eave), (w / 2, -l / 2, eave), (w / 2, l / 2, eave), (-w / 2, l / 2, eave),
        (0, -l / 2 - .12, h), (0, l / 2 + .12, h))]
    for f in ((0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7), (4, 5, 8), (6, 7, 9), (5, 6, 9, 8), (7, 4, 8, 9)):
        bm.faces.new([v[i] for i in f])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    me = bpy.data.meshes.new('Tent')
    bm.to_mesh(me)
    bm.free()
    o = bpy.data.objects.new('Tent', me)
    o.location = (x, y, 0)
    o.rotation_euler = (0, 0, rot)
    S.collection.objects.link(o)
    o.data.materials.append(mat)
    for pl in me.polygons:
        pl.use_smooth = False
    return o


def flag_pole(x, y, h, side, c, bark, w=.85, dy=0.):
    # cột cờ: có cờ thật của nước đó (flag_mat / flag_cloth ở life-blender.py) thì treo cờ 4:3, không thì tấm vải màu phe như cũ
    trunk((x, y, 0), (x + .1, y, h), .05, .035, bark, 8)
    fm = flag_mat(side)
    if fm:
        fw = min(max(w * 1.45, 1.0), 1.4)
        flag_cloth(fm, x + .13, y - .03 + dy, h - .04, fw, fw * .75, phase=(x * 1.7 + y) % 6.28)
        return
    fl = box(x + .45, y, h - .65, w, .03, 1.2, c)
    paint(fl, cloth_mat(c, .18, 60.))


ENV_SPEC = {}


def _spec():
    return ENV_SPEC


def _gz(x, y):
    f = globals().get('GZ')
    try:
        return f(x, y) if f else 0.
    except Exception:
        return 0.


def hedgehog(x, y, yaw, metal):
    """Nhím thép chống tăng: ba thanh thép góc chữ L hàn chéo (mặt cắt L thật, không phải khối hộp)."""
    hz = .5 + _gz(x, y)
    metal = pbr('rusty_metal_02', 1.2, tint='3C3934', amt=.7, bump=.5, vary=.35, val=.6)     # thép sẫm gỉ, không sáng như gỗ
    for a in (0, 60, 120):
        rot = (math.radians(35 if a == 0 else 90 - a // 2), math.radians(a - 60 if a else 35), math.radians(a) + yaw)
        for w_, d_, ox, oy in ((.13, .014, 0., -.06), (.014, .13, -.06, 0.)):
            o = box(x, y, hz, w_, d_, 1.45, '4B4743')
            paint(o, metal)
            o.rotation_euler = rot
            o.location = Vector((x, y, hz)) + Euler(rot).to_matrix() @ Vector((ox, oy, 0))


def _mound_mat():
    return pbr('brown_mud_02', 1.8, bump=.9, vary=.3, val=.7)


def bunker(x, y, rng, bags, logs, earth, yaw=0.):
    """Hầm chiến đấu nửa chìm: tường bao cát, mái gỗ tròn phủ đất cỏ, khe bắn tối phía trước."""
    z = _gz(x, y) - .35
    w, d = rng.uniform(2.6, 3.6), rng.uniform(2.2, 2.8)
    rows = rng.randint(3, 4)
    for side in (-1, 1):                 # vách trước, sau
        for r in range(rows):
            for i in range(int(w / .5)):
                if side < 0 and r == rows - 1 and abs(i - w / 1.0) < 1.5:
                    continue                 # khe bắn
                sandbag(x - w / 2 + i * .5 + (r % 2) * .25, y + side * d / 2, z + .1 + r * .17, rng.uniform(-.1, .1), bags[(i + r) % len(bags)])
    for side in (-1, 1):                 # vách hai bên
        for r in range(rows):
            for i in range(int(d / .5)):
                sandbag(x + side * w / 2, y - d / 2 + i * .5 + (r % 2) * .25, z + .1 + r * .17, math.pi / 2 + rng.uniform(-.1, .1), bags[(i + r) % len(bags)])
    top = z + .1 + rows * .17
    for i in range(int(w / .2) + 1):     # mái: gỗ tròn xếp sát
        xx = x - w / 2 - .1 + i * .2
        trunk((xx, y - d / 2 - .25, top), (xx + rng.uniform(-.03, .03), y + d / 2 + .25, top + rng.uniform(-.02, .02)), .1, .09, logs, 8)
    mb = bmesh.new()                     # lớp đất đắp trên mái, mép loang thấp dần
    bmesh.ops.create_uvsphere(mb, u_segments=20, v_segments=10, radius=1.)
    for v in mb.verts:
        v.co = Vector((v.co.x * (w * .62), v.co.y * (d * .66), max(0., v.co.z) * .5 + _noise.noise(v.co * 2.3) * .06))
    me = bpy.data.meshes.new('BunkerRoof')
    mb.to_mesh(me)
    mb.free()
    o = bpy.data.objects.new('BunkerRoof', me)
    o.location = (x, y, top + .05)
    S.collection.objects.link(o)
    smooth(o)
    o.data.materials.append(earth)
    slit = box(x, y - d / 2 - .02, top - .12, w * .4, .05, .16, '0A0806')
    slit.visible_shadow = False
    for i in range(rng.randint(5, 9)):   # cỏ, bụi mọc trên nóc ngụy trang
        try:
            place(['grass_medium_02', 'grass_medium_01', 'shrub_02'][i % 3], x + rng.uniform(-w * .4, w * .4), y + rng.uniform(-d * .4, d * .4), top + .38, rng.uniform(0, 6.28), rng.uniform(.6, 1.1))
        except Exception:
            pass


def _mkobj(bm, name, mats, loc=(0, 0, 0)):
    bm.normal_update()
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for m in mats:
        me.materials.append(m)
    for p_ in me.polygons:
        p_.use_smooth = True
    o = bpy.data.objects.new(name, me)
    o.location = loc
    S.collection.objects.link(o)
    return o


def earth_bank(x0, x1, y_front, h, mat, rng, back=2.4, step=.32):
    """Vách hào bằng đất thật: mặt trước gần đứng nhưng lồi lõm, đỉnh gồ ghề, sườn sau thoải dần xuống mặt đất
    (thay cho khối hộp phẳng). Lưới đỉnh: dọc theo x, mỗi cột một mặt cắt nhiều điểm."""
    prof = [(0., -.05), (0., .25), (.03, .7), (.06, 1.), (.16, 1.06), (.45, 1.08), (.9, .95), (1.5, .62), (2.1, .25), (2.6, -.05)]
    nx = max(2, int((x1 - x0) / step) + 1)
    bm = bmesh.new()
    cols = []
    for i in range(nx):
        x = x0 + (x1 - x0) * i / (nx - 1)
        col = []
        for j, (dy, dz) in enumerate(prof):
            yy = y_front + dy * back / 2.6
            n1 = _noise.noise(Vector((x * .35, yy * .35, 3.1)))
            n2 = _noise.noise(Vector((x * 1.7, yy * 1.7, dz * 3.)))
            zz = dz * h * (1. + .12 * n1) + .06 * n2 * (1. if 0 < j < len(prof) - 1 else .2)
            if j <= 3:           # mặt vách trước: lồi lõm ngang
                yy += .07 * n2 + .05 * n1
            col.append(bm.verts.new((x, yy, zz)))
        cols.append(col)
    for i in range(nx - 1):
        for j in range(len(prof) - 1):
            bm.faces.new((cols[i][j], cols[i + 1][j], cols[i + 1][j + 1], cols[i][j + 1]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return _mkobj(bm, 'EarthBank', [mat])


def puddle(x, y, r, rng, z=.012):
    """Vũng nước bùn mép loang lổ (không phải đĩa tròn đều)."""
    wm = PBR.get('_puddle')
    if wm is None:
        wm = bpy.data.materials.new('puddle')
        wm.use_nodes = True
        wb = wm.node_tree.nodes['Principled BSDF']
        wb.inputs['Base Color'].default_value = (.07, .06, .045, 1)
        wb.inputs['Roughness'].default_value = .04
        PBR['_puddle'] = wm
    bm = bmesh.new()
    c = bm.verts.new((0., 0., 0.))
    ring = []
    n = 28
    ph = rng.uniform(0, 9)
    for k in range(n):
        a = k * 6.2832 / n
        rr = r * (1. + .32 * _noise.noise(Vector((math.cos(a) * 1.3 + ph, math.sin(a) * 1.3, .5))) + .12 * math.sin(3 * a + ph))
        ring.append(bm.verts.new((math.cos(a) * rr, math.sin(a) * rr * .62, 0.)))
    for k in range(n):
        bm.faces.new((c, ring[k], ring[(k + 1) % n]))
    o = _mkobj(bm, 'Puddle', [wm], (x, y, z))
    o.rotation_euler = (0, 0, rng.uniform(0, 3.14))
    return o


def broken_wall(x, y, z, w, h, yaw, mat, rng, thick=.32):
    """Mảng tường gạch bị đạn pháo: đỉnh gãy lởm chởm liền một khối (không xếp hộp), có chỗ sụt sâu, hai mặt và mép trên dày thật."""
    n = max(4, int(w / .14))
    ph = rng.uniform(0, 50)
    dips = [(rng.uniform(-.5, .5) * w, rng.uniform(.15, .45) * h, rng.uniform(.3, .8)) for _ in range(rng.randint(1, 2))]
    tops = []
    for i in range(n + 1):
        u = -w / 2 + w * i / n
        t = h * (.82 + .18 * _noise.noise(Vector((u * 1.3 + ph, 0., .3))))
        t -= abs(_noise.noise(Vector((u * 6. + ph, 1., .7)))) * .35          # mẻ nhỏ
        for du, dd, ww in dips:                                              # chỗ sụt lớn
            t -= dd * max(0., 1. - abs(u - du) / (ww * w * .5)) ** 1.5
        t = math.floor(t / .15 + _noise.noise(Vector((u * 3.1, ph, 5.))) * .6) * .15     # gãy theo từng lớp gạch -> bậc
        tops.append(max(.15, t))
    for e, d_ in ((0, 1), (n, -1)):     # hai đầu tường gãy bậc thang
        k = rng.randint(2, 4)
        for j in range(k + 1):
            if 0 <= e + d_ * j <= n:
                tops[e + d_ * j] = min(tops[e + d_ * j], tops[e + d_ * k] * (.35 + .65 * j / k))
    bm = bmesh.new()
    F, B = [], []
    for i in range(n + 1):
        u = -w / 2 + w * i / n
        jit = .02 * _noise.noise(Vector((u * 9., ph, 2.)))
        F.append((bm.verts.new((u, -thick / 2 + jit, -.1)), bm.verts.new((u, -thick / 2 + jit, tops[i]))))
        B.append((bm.verts.new((u, thick / 2 + jit, -.1)), bm.verts.new((u, thick / 2 + jit, tops[i] - rng.uniform(0, .08)))))
    for i in range(n):
        bm.faces.new((F[i][0], F[i + 1][0], F[i + 1][1], F[i][1]))
        bm.faces.new((B[i][1], B[i + 1][1], B[i + 1][0], B[i][0]))
        bm.faces.new((F[i][1], F[i + 1][1], B[i + 1][1], B[i][1]))
    for e in (0, n):
        bm.faces.new((F[e][0], F[e][1], B[e][1], B[e][0]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    o = _mkobj(bm, 'BrokenWall', [mat], (x, y, z))
    for p_ in o.data.polygons:
        p_.use_smooth = False
    o.rotation_euler = (0, 0, yaw)
    pm = bmesh.new()                     # đống gạch vụn đổ dưới chân tường
    bmesh.ops.create_uvsphere(pm, u_segments=18, v_segments=8, radius=1.)
    for v in pm.verts:
        v.co = Vector((v.co.x * w * .55, v.co.y * .9 + .25, max(0., v.co.z) * rng.uniform(.35, .6) + .05 * _noise.noise(v.co * 5.)))
    po = _mkobj(pm, 'Debris', [mat], (x, y, z - .05))
    po.rotation_euler = (0, 0, yaw)
    return o


def rubble(x, y, z, size, mat, rng):
    """Một tảng gạch vữa vỡ: khối méo góc cạnh, không phải hộp vuông."""
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=2, radius=1.)
    ph = rng.uniform(0, 40)
    for v in bm.verts:
        k = 1. + .3 * _noise.noise(v.co * 1.1 + Vector((ph, 0, 0))) + .08 * _noise.noise(v.co * 4. + Vector((0, ph, 0)))
        v.co = Vector((v.co.x * rng.uniform(.9, 1.3), v.co.y, v.co.z * .55)) * k * size
    o = _mkobj(bm, 'Rubble', [mat], (x, y, z + size * .2))
    for p_ in o.data.polygons:
        p_.use_smooth = False
    o.rotation_euler = (rng.uniform(-.3, .3), rng.uniform(-.3, .3), rng.uniform(0, 6.28))
    return o


def ruin_walls(rng, brick, n, y0, y1):
    """Tường gạch đổ nát: mảng tường gãy, mép trên lởm chởm, gạch vụn chân tường."""
    for _ in range(n):
        x, y = rng.uniform(-12, 12), rng.uniform(y0, y1)
        w, h, yaw = rng.uniform(1.6, 4.), rng.uniform(1.2, 3.2), rng.uniform(-.6, .6)
        z = _gz(x, y)
        broken_wall(x, y, z, w, h, yaw, brick, rng)
        for i in range(rng.randint(6, 12)):
            s_ = rng.uniform(.12, .4)
            xx, yy = x + rng.uniform(-w * .6, w * .6), y + rng.uniform(-.9, .9)
            rubble(xx, yy, _gz(xx, yy), s_, brick, rng)


def compose_cover(k, rng, mats, skip=()):
    """Thêm công sự / vật cản theo mô tả trận địa của cảnh (kịch bản), đặt ngẫu nhiên theo truyện; skip = thứ nơi này đã có sẵn."""
    sp = _spec()
    cover = [c for c in sp.get('cover', ()) if c not in skip]
    bags, metal, bark_dark, planks, brick = mats['bags'], mats['metal'], mats['bark_dark'], mats['planks'], mats['brick']
    tyf = sp.get('_trench_y')
    if tyf:                              # bao cát, ván chống dọc mép hào đã đào
        for x in [i * .5 for i in range(-26, 27)]:
            if rng.random() < .82:
                yy = tyf(x) - .78
                sandbag(x + rng.uniform(-.05, .05), yy, _gz(x, yy) + .08, rng.uniform(-.15, .15), bags[int(x * 2) % len(bags)])
        for x in [i * 1.6 for i in range(-9, 10)]:   # cột gỗ chống vách hào phía trước
            yy = tyf(x) - .5
            plank(x, yy, _gz(x, yy + .5) + .62, .11, .11, 1.25, planks)
    if 'bunker' in cover:
        for _ in range(rng.randint(1, 2)):
            bunker(rng.uniform(-10, 10), rng.uniform(7, 12), rng, bags, mats['logs'], _mound_mat(), rng.uniform(-.3, .3))
    if 'sandbags' in cover:
        for _ in range(rng.randint(2, 4)):
            x, y = rng.uniform(-11, 11), rng.uniform(4.6, 11)
            ln = rng.uniform(1.5, 3.5)
            sandbag_wall(x - ln / 2, x + ln / 2, y, rng.randint(2, 4), rng, bags, z0=_gz(x, y) - .06)
    if 'wire' in cover:
        for _ in range(rng.randint(1, 2)):
            wy = rng.uniform(4.2, 9.)
            x0 = rng.uniform(-16, -6)
            barbed_wire(x0, x0 + rng.uniform(12, 26), wy, rng, bark_dark, None)
    if 'hedgehogs' in cover:
        for _ in range(rng.randint(3, 7)):
            hedgehog(rng.uniform(-11, 11), rng.uniform(5, 12), rng.uniform(0, 6.28), metal)
    if 'ruins' in cover:
        ruin_walls(rng, brick, rng.randint(2, 4), 6., 13.)
    if 'forest' in cover:
        for i in range(rng.randint(6, 12)):
            x = rng.uniform(-15, 15)
            if abs(x) < 4:
                continue
            try:
                tree(x, rng.uniform(7, 16), rng.uniform(6, 11), rng, 'broad', mats['bark'], mats['leaf'])
            except Exception as _e:
                print('COVER_TREE_FAIL', _e, flush=True)
    if sp.get('_river'):                 # nước đục đọng lòng sông
        ry, rw, ph = sp['_river']
        wm = bpy.data.materials.new('river')
        wm.use_nodes = True
        b = wm.node_tree.nodes['Principled BSDF']
        b.inputs['Base Color'].default_value = (.06, .07, .06, 1)
        b.inputs['Roughness'].default_value = .04
        bm = bmesh.new()
        pts = [(x, ry + 1.6 * math.sin(x * .08 + ph)) for x in range(-40, 41, 2)]
        vs = [(bm.verts.new((x, y - rw * .3, -.72)), bm.verts.new((x, y + rw * .3, -.72))) for x, y in pts]
        for (a, b_), (c, d) in zip(vs[:-1], vs[1:]):
            bm.faces.new((a, c, d, b_))
        me = bpy.data.meshes.new('River')
        bm.to_mesh(me)
        bm.free()
        o = bpy.data.objects.new('River', me)
        S.collection.objects.link(o)
        o.data.materials.append(wm)


def war_env(k, tod, rng):
    era = ERA or 'fiction'
    modern = era in ('ww2', 'vietnam')
    ENV_SPEC.clear()
    _sc = globals().get('BAT_SC') or {}
    ENV_SPEC.update(_sc.get('war') or {})
    ca, cb = side_col('a', 0), side_col('b', 0)
    leafA = leaf_mat('3F6B2E', .30)
    leafB = leaf_mat('55702F', .28)
    bark = pbr('bark_brown_02', 1.2, antitile=False, bump=.6, vary=.15)
    bark_dark = pbr('pine_bark', 1.2, antitile=False, bump=.6, vary=.12)
    mud = pbr('brown_mud_02', 2.4, bump=.8, vary=.34, val=.78)
    grass = pbr('leafy_grass', 3.2, tint='86AA56', amt=.92, bump=.5, vary=.30)
    forest = pbr('forest_ground_04', 2.2, bump=.6, vary=.28)
    dry = pbr('dry_ground_01', 2.6, tint='8C7753', amt=.74, bump=.5, vary=.28)
    planks = pbr('weathered_planks', 1.4, bump=.7, vary=.20)
    earth = pbr('excavated_soil_wall', 2.2, bump=.9, vary=.20)
    bagA = cloth_mat('9B8760', .26)
    bagB = cloth_mat('85785A', .24)
    bagC = cloth_mat('A8996C', .22)
    metal = pbr('rusty_metal_02', 1.5, bump=.4)
    haze_far = {'morning': 'A6AEB2', 'day': '9AA8B2', 'evening': 'C2977E', 'night': '18203A'}[tod]
    if k == 'trench':
        terrain(rng, mud, flat=3.6, amp=.8, crater=4 if modern else 0, seed=3., raise_=(2.7, 3.3, 1.9))
        # bờ đất: vách hào phía sau diễn viên
        earth_bank(-35, 35, 2.38, 1.9, earth, rng)
        for i in range(10):   # cột chống + ván lót vách
            x = -11 + i * 2.2 + rng.uniform(-.1, .1)
            plank(x, 2.34, .98, .17, .17, 1.96, planks)
            plank(x, 2.30, 1.92, 1.0, .20, .12, planks)
            if i < 9:
                for j in range(5):
                    if rng.random() < .85:
                        plank(x + 1.1, 2.37, .18 + j * .37, 2.0, .045, .33 - rng.uniform(0, .04), planks, 0, rng.uniform(-.015, .015))
        # ụ bao cát trên miệng hào
        if era in ('ancient', 'fiction') and not modern:
            for i in range(30):
                x = -11 + i * .76 + rng.uniform(-.04, .04)
                hh = 2.15 + rng.uniform(-.2, .25)
                t = trunk((x, 2.6, 0), (x + rng.uniform(-.04, .04), 2.6, hh), .17, .15, bark, 9)
                trunk((x, 2.6, hh), (x, 2.6, hh + .26), .15, .01, bark, 9)
        else:
            sandbag_wall(-12, 12, 2.72, 3, rng, (bagA, bagB, bagC), z0=1.9)
            sandbag_wall(-12, 12, 2.98, 2, rng, (bagA, bagC), z0=1.9)
        # sàn ván đi bộ + vũng nước
        for i in range(22):
            plank(-5.5 + i * .5, .55, .014, .46, 1.7, .03, planks, 0, 0)
        for x, yy, r in ((-6.2, 1.0, .9), (4.8, .3, 1.2), (7.5, 1.4, .8)):
            puddle(x, yy, r, rng)
        place('old_military_crate', -6.4, 1.55, 0, .25, 1.0)
        place('wooden_military_crate', 5.2, 1.7, 0, -.2, 1.0)
        place('ammo_box', 5.2, 1.7, .46, .3, 1.0)
        place('metal_jerrycan_green', 6.3, 1.6, 0, .9, 1.0)
        place('metal_jerrycan_green', -7.3, 1.4, 0, -.4, 1.0)
        place('barrel_03', 8.2, 1.8, 0, 0, 1.0)
        for x in (-3.2, 2.9):
            trunk((x, 2.18, 1.3), (x, 2.18, 1.95), .012, .012, metal, 6)
            place('vintage_oil_lamp', x, 2.1, 1.38, 0, .9)
            point_light('Lantern ' + str(x), (x, 1.7, 1.55), 160 if tod != 'night' else 260, (1, .72, .40), .15)
        if modern:
            barbed_wire(-12, 12, 8.4, rng, bark_dark, None)
            smoke_col(-6.5, 14, rng, 9, 1.5)
            smoke_col(5.0, 17, rng, 9, 1.7)
            fire(5.0, 15.5, 0, 1.8, 30., 900.)
        props_ground(rng, 4.2, 22, 40)
        for i in range(3):
            place('dead_tree_trunk', rng.uniform(-9, 9), rng.uniform(7, 14), 0, rng.uniform(0, 3), 1.0, 0, 0)
        ridge(26, 6, rng, haze_mat('3C5F30', haze_far, 0.18), seed=1., trees=haze_mat('1D3322', haze_far, .20), kind='pine', tsize=(0.30, 0.62))
        ridge(40, 11, rng, haze_mat('42623B', haze_far, 0.29), seed=7., trees=haze_mat('1D3322', haze_far, .20), kind='pine', tsize=(0.46, 0.95))
    elif k == 'battlefield':
        terrain(rng, grass, flat=3.4, amp=1.1, crater=7 if modern else 2, seed=5.)
        if modern:      # vị trí hàng rào, nhím thép, cột khói, đám cháy đổi theo từng truyện / lần ghé
            wy = rng.uniform(3.2, 5.2)
            barbed_wire(-14, 14, wy, rng, bark_dark, None)
            nh = rng.randint(2, 5)
            hx = sorted(rng.uniform(-9, 9) for _ in range(nh))
            for x in hx:   # nhím chống tăng
                hedgehog(x, wy + rng.uniform(.9, 2.4), rng.uniform(0, 6.28), metal)
            for _ in range(rng.randint(1, 3)):
                smoke_col(rng.uniform(-11, 11), rng.uniform(10, 18), rng, rng.uniform(8, 12), rng.uniform(1.2, 1.8))
            if rng.random() < .8:
                fx_, fy_ = rng.uniform(-10, 10), rng.uniform(9, 15)
                fire(fx_, fy_, 0, rng.uniform(1.2, 1.9), 28., 700.)
        else:
            # chiến trường cổ/trung đại: cờ hiệu cắm đất, khiên rơi, mũi tên cắm, đống lửa tàn
            for x, c, sd in ((-6.8, ca, 'a'), (6.4, cb, 'b')):
                flag_pole(x, 5.6, 4.2, sd, c, bark, 1.0)
            for i in range(6):
                place('kite_shield', rng.uniform(-6, 6), rng.uniform(1.8, 5.5), .02, rng.uniform(0, 6.28), 1.0, rng.uniform(-1.2, -1.45), 0)
            for i in range(14):
                x0, y0 = rng.uniform(-7, 7), rng.uniform(1.5, 6.5)
                trunk((x0, y0, .02), (x0 + rng.uniform(-.3, .3), y0 + rng.uniform(-.3, .3), .7), .012, .012, bark_dark, 5)
            fire(-5.0, 9.0, 0, 1.6, 28., 600.)
            smoke_col(-5.0, 10.0, rng, 8, 1.3, dark='2E2B28', light='7C7873')
        props_ground(rng, 4.4, 20, 34)
        for i in range(3):
            place('dead_tree_trunk', rng.uniform(-9, 9), rng.uniform(7, 14), 0, rng.uniform(0, 3), 1.0, 0, 0)
        treeline(rng, 22, 6, 11, 28, -34, 34, bark, leafA)
        ridge(30, 8, rng, haze_mat('3C5F30', haze_far, 0.18), seed=2., trees=haze_mat('1D3322', haze_far, .20), kind='pine', tsize=(0.35, 0.72))
        ridge(46, 15, rng, haze_mat('42623B', haze_far, 0.30), seed=9., trees=haze_mat('1D3322', haze_far, .20), kind='pine', tsize=(0.53, 1.10))
    elif k == 'jungle':
        terrain(rng, pbr('leafy_grass', 3.0, tint='7FB052', amt=1., bump=.55, vary=.38), flat=3.4, amp=.9, seed=11.)
        # lối mòn đất
        pth = box(0, 7.5, .012, 5.0, 40, .02, '7B6849')
        paint(pth, pbr('brown_mud_02', 2.2, tint='C9B8A0', amt=1., bump=.6))
        for i in range(26):
            tree(rng.uniform(-18, 18) + (4 if i % 2 else -4) * (1 if abs(rng.uniform(-18, 18)) < 3 else 0), rng.uniform(5.5, 22), rng.uniform(6, 11), rng, 'broad', bark, leafA if i % 2 else leafB)
        for i in range(70):
            x = rng.uniform(-14, 14)
            y = rng.uniform(1.3, 12)
            if abs(x) < 3.0 and y < 3.2:
                continue
            if i % 3 == 0:
                place('fern_02', x, y, 0, rng.uniform(0, 6.28), rng.uniform(.9, 1.7))
            elif i % 3 == 1:
                place('shrub_02', x, y, 0, rng.uniform(0, 6.28), rng.uniform(.9, 1.8))
            else:
                place(['grass_medium_02', 'grass_medium_01'][i % 2], x, y, 0, rng.uniform(0, 6.28), rng.uniform(.8, 1.4))
        for i in range(8):
            place('dead_tree_trunk', rng.uniform(-9, 9), rng.uniform(3.5, 9), 0, rng.uniform(0, 3), 1.0)
        ridge(34, 14, rng, haze_mat('305428', haze_far, 0.17), seed=4., trees=haze_mat('1D3322', haze_far, .20), kind='broad', tsize=(0.39, 0.81))
        ridge(50, 20, rng, haze_mat('3A5E33', haze_far, 0.28), seed=13., trees=haze_mat('1D3322', haze_far, .20), kind='broad', tsize=(0.58, 1.19))
    elif k == 'ruins':
        terrain(rng, pbr('burned_ground_01', 2.6, bump=.7, vary=.30), flat=3.2, amp=.5, crater=3, seed=2.)
        brick = pbr('broken_brick_wall', 1.3, tint='A08E80', amt=.85, bump=1.1, vary=.45, sat=.42, val=.6)
        for x, w, h in ((-5.0, 4.2, 3.4), (.2, 2.8, 2.5), (5.0, 4.4, 3.8)):
            broken_wall(x + rng.uniform(-.6, .6), 3.4, 0., w, h + .5, rng.uniform(-.12, .12), brick, rng, .38)
        conc = pbr('concrete_wall_008', 1.2, bump=.8)
        for i in range(42):
            x = rng.uniform(-9, 9)
            y = rng.uniform(.9, 6.5)
            if abs(x) < 3.2 and y < 1.8:
                continue
            rubble(x, y, 0., rng.uniform(.2, .55), brick if i % 2 else conc, rng)
        for x, y, h in ((-7.2, 5.4, 3.9), (7.6, 4.8, 3.2)):
            trunk((x, y, 0), (x + .2, y, h), .17, .09, bark_dark, 8)
            for j in range(3):
                a = rng.uniform(-1, 1)
                trunk((x, y, h * (.5 + .13 * j)), (x + a * 1.2, y, h * (.5 + .13 * j) + .9), .06, .02, bark_dark, 6)
        smoke_col(-3.5, 10, rng, 9, 1.3)
        smoke_col(3.8, 12, rng, 8, 1.4)
        props_ground(rng, 4.5, 20, 24, rocks=True, bush=False)
        ridge(32, 8, rng, haze_mat('526645', haze_far, 0.21), seed=5., trees=haze_mat('1D3322', haze_far, .20), kind='pine', tsize=(0.37, 0.76))
    elif k == 'fortress':
        terrain(rng, dry, flat=3.0, amp=.35, seed=8.)
        stone = pbr('castle_brick_broken_06', 2.0, tint='C4BEB6', amt=1., bump=1.1, vary=.30, sat=.22, val=.9)
        wl = box(0, 3.9, 2.4, 40, 1.2, 4.8, '8C8577')
        paint(wl, stone)
        for i in range(26):
            o = box(-17 + i * 1.36, 3.9, 5.05, .86, 1.1, .6, '948D7E')
            paint(o, stone)
        gate = box(0, 3.25, 1.6, 3.4, 1.8, 3.2, '6E675B')
        paint(gate, stone)
        door = box(0, 2.38, 1.2, 2.2, .14, 2.4, '4E3524')
        paint(door, planks)
        for x in (-6.2, 6.2):
            tw = shape('cylinder', (x, 3.4, 3.4), (1.45, 1.45, 3.4), '8F887A')
            paint(tw, stone)
            ro = shape('cone', (x, 3.4, 7.5), (1.75, 1.75, 1.2), 'A04838')
            paint(ro, cloth_mat('9A4A3A', .2, 20.))
        for x, c, sd in ((-2.9, ca, 'a'), (2.55, cb, 'b')):
            flag_pole(x, 2.2, 4.4, sd, c, bark, .8)
        for x in (-1.95, 1.95):
            trunk((x, 2.3, 1.6), (x, 2.3, 2.3), .035, .035, bark, 6)
            fire(x, 2.3, 2.3, .7, 26., 220.)
        place('cannon_01', -4.4, 1.9, 0, 3.4, 1.0)
        place('kite_shield', 4.6, 2.0, .7, 2.9, 1.0, .0, .22)
        props_ground(rng, 4.8, 18, 26, bush=False)
        ridge(28, 7, rng, haze_mat('486237', haze_far, 0.19), seed=6., trees=haze_mat('1D3322', haze_far, .20), kind='pine', tsize=(0.32, 0.67))
        ridge(44, 14, rng, haze_mat('425E39', haze_far, 0.29), seed=3., trees=haze_mat('1D3322', haze_far, .20), kind='pine', tsize=(0.51, 1.05))
    elif k == 'warcamp':
        terrain(rng, dry, flat=3.4, amp=.5, seed=4.)
        canvas = cloth_mat('B9AD86', .20, 90.)
        for i, x in enumerate((-7.2, -4.5, 4.6, 7.3)):
            a_tent(x, 5.2 + (i % 2) * 1.4, 2.3, 3.6, 2.1, cloth_mat(ca if x < 0 else cb, .20, 90.), rot=.12 * (1 if i % 2 else -1) + (0 if x < 0 else 3.1416))
        for x, y, sc in ((-1.2, 8.4, 1.1), (2.4, 9.2, 1.0)):
            a_tent(x, y, 2.3 * sc, 3.6 * sc, 2.1 * sc, canvas, rot=.25 if x < 0 else -.2)
        for x, c, sd in ((-8.6, ca, 'a'), (8.5, cb, 'b')):
            flag_pole(x, 3.2, 3.8, sd, c, bark, .85)
        fx_, fy_ = .15, 2.0
        for a in range(10):
            place('rock_09', fx_ + math.cos(a * .628) * .5, fy_ + math.sin(a * .628) * .5, 0, a, 2.0)
        for a in (0, 1, 2):
            trunk((fx_ - .35 + a * .25, fy_ - .1, .06), (fx_ + .3 - a * .1, fy_ + .1 + a * .05, .30), .045, .04, bark_dark, 7)
        fire(fx_, fy_, .12, 1.0, 26., 420 if tod == 'night' else 300)
        place('old_military_crate', -3.3, 1.4, 0, .2, 1.0)
        place('wooden_military_crate', 3.5, 1.2, 0, -.3, 1.0)
        place('barrel_03', 4.3, 1.4, 0, 0, 1.0)
        place('cannon_01', -8.6, 6.0, 0, .8, 1.0)
        props_ground(rng, 4.8, 22, 36)
        treeline(rng, 22, 6, 11, 22, -30, 30, bark, leafA)
        ridge(30, 8, rng, haze_mat('3C5F30', haze_far, 0.19), seed=8., trees=haze_mat('1D3322', haze_far, .20), kind='pine', tsize=(0.35, 0.72))
    else:
        return False
    if modern and k in ('battlefield', 'trench', 'ruins') and flag_mat('a') and flag_mat('b'):   # mỗi phe cắm cờ nước mình sau chiến trường
        flag_pole(-6.9, 8.6, 4.2, 'a', ca, bark, 1.0)
        flag_pole(6.6, 9.6, 4.2, 'b', cb, bark, 1.0)
    try:
        compose_cover(k, rng, dict(bags=(bagA, bagB, bagC), metal=metal, bark_dark=bark_dark, bark=bark, leaf=leafA, planks=planks, logs=bark,
                                   brick=pbr('broken_brick_wall', 1.3, tint='A08E80', amt=.85, bump=1.1, vary=.45, sat=.42, val=.6)),
                      skip={'trench': ('trench', 'sandbags'), 'ruins': ('ruins',), 'jungle': ('forest',)}.get(k, ()))
    except Exception as _e:
        import traceback
        print('COVER_FAIL', k, _e, traceback.format_exc().splitlines()[-3:], flush=True)
    fg_detail(rng)
    return True
