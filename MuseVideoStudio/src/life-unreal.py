# Xuất một cảnh Muse cho Unreal Engine (bản thử). Chạy trong cùng tiến trình Blender với life-blender.py (exec vào globals),
# thay cho bước vẽ khi T['unrealExport'] là một thư mục. Mỗi cảnh ra một thư mục s000, s001...:
#   env.fbx      : toàn bộ cảnh tĩnh (đất, nhà, cây, xe...) đứng yên ở khung đầu cảnh, gộp làm một
#   <id>.fbx     : mỗi người thật (khung xương Mixamo + quần áo, mũ, súng) với chuyển động khung xương đã nướng từng khung
#   shot.json    : máy quay, vị trí từng người theo từng khung, nắng, trời, sương, mưa (đơn vị Blender: mét, trục Z lên)
# Unreal đọc các file này bằng life-unreal-ue.py. Đồ vật cầm tay (súng, giáo, cờ, thư) được gắn vào một xương riêng, ẩn bằng cách thu nhỏ xương.
import json, math
from pathlib import Path
import bpy
from mathutils import Matrix, Vector

UE_SKIP_NAMES = ('Haze',)
# hiệu ứng chỉ hiện từng lúc (khói, mảnh vỡ, tia lửa, vệt đạn) và mây vẽ bằng nút: không đưa vào cảnh tĩnh (Unreal có trời, mây, sương riêng)
UE_SKIP_PREFIX = ('Sphere', 'NearGrass', 'NearLitter', 'Puff', 'Chunk', 'Spark', 'Tracer', 'CloudSprite', 'BattleFlash', 'Muzzle', 'Smoke', 'Flash', 'Glow', 'Fire', 'Ember', 'Dust')


def _m(mw):
    loc, rot, sc = mw.decompose()
    return {'loc': [round(v, 5) for v in loc], 'quat': [round(v, 6) for v in rot], 'scale': [round(v, 5) for v in sc]}


def _desc(o):
    out = [o]
    for c in o.children:
        out.extend(_desc(c))
    return out


# ---------- chất liệu cho Unreal ----------
# FBX chỉ mang được màu phẳng hoặc MỘT ảnh nối thẳng vào Base Color (theo UV). Chất liệu Muse dựng bằng nút (nhuộm màu áo, da, lá,
# ảnh đất đá chiếu theo toạ độ thế giới...) qua FBX thành trắng 0.8 (video Tâm 14/12: đất bùn thành như tuyết, áo trắng).
# Nên trước khi xuất: lưới có UV thì nướng màu ra ảnh (Cycles, chỉ màu, 1 mẫu); ảnh chiếu theo thế giới thì làm ảnh đã nhân màu
# và tạo UV hộp cho mặt dùng nó; còn lại đặt màu trung bình. Ảnh lưu trong <thư mục xuất>/_tex, dùng lại giữa các cảnh.
_IMG_MEAN = {}
_DONE = {}


def _tex_dir():
    d = Path(T['unrealExport']) / '_tex'
    d.mkdir(parents=True, exist_ok=True)
    return d


def _bsdf(m):
    if not m or not m.use_nodes or not m.node_tree:
        return None
    return next((n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED'), None)


def _srgb(im):
    try:
        return im.colorspace_settings.name.lower().startswith('srgb')
    except Exception:
        return True


def _pixels(im):
    import numpy as np
    w, h = im.size
    if not w or not h:
        return None
    px = np.empty(w * h * 4, dtype=np.float32)
    im.pixels.foreach_get(px)
    return px.reshape(h, w, 4)


def _img_mean(im):
    """Màu trung bình (tuyến tính) và độ đục trung bình của ảnh; bỏ phần trong suốt khi tính màu."""
    if im.name in _IMG_MEAN:
        return _IMG_MEAN[im.name]
    out = ((.5, .5, .5), 1.)
    try:
        px = _pixels(im)
        if px is not None:
            st = max(1, int(max(px.shape[0], px.shape[1]) // 256))
            p = px[::st, ::st].reshape(-1, 4)
            a = p[:, 3]
            keep = p[a > .5] if (a > .5).sum() > 16 else p
            c = keep[:, :3]
            if _srgb(im):
                c = c.clip(0, 1) ** 2.2
            out = (tuple(float(v) for v in c.mean(0)), float(a.mean()))
    except Exception as e:
        print('UE_IMG_MEAN_FAIL', im.name, e, flush=True)
    _IMG_MEAN[im.name] = out
    return out


def _lum(c):
    return .2126 * c[0] + .7152 * c[1] + .0722 * c[2]


def _avg(sock, depth=0):
    """Màu trung bình (tuyến tính, 3 số) mà một ổ cắm nút cho ra trên bề mặt: đủ để đặt màu phẳng hoặc chỉnh tông ảnh."""
    if depth > 40:
        return (.5, .5, .5)
    if not sock.is_linked:
        v = getattr(sock, 'default_value', .5)
        try:
            v = tuple(v)
        except TypeError:
            return (float(v),) * 3
        return tuple(float(x) for x in (v + (0., 0., 0.))[:3]) if len(v) >= 3 else (float(v[0]),) * 3
    lk = sock.links[0]
    n, out = lk.from_node, lk.from_socket.name
    t = n.type

    def inp(name, k=0):
        s = [x for x in n.inputs if x.name == name and x.enabled]
        return _avg(s[k] if k < len(s) else s[0], depth + 1) if s else (.5, .5, .5)

    def sc(name):
        return _lum(inp(name)) if name else .5
    if t == 'TEX_IMAGE' and n.image:
        c, a = _img_mean(n.image)
        return (a, a, a) if out == 'Alpha' else c
    if t == 'RGB':
        return tuple(n.outputs[0].default_value[:3])
    if t == 'VALUE':
        return (n.outputs[0].default_value,) * 3
    if t == 'VALTORGB':
        el = n.color_ramp.elements
        c = [sum(e.color[k] for e in el) / len(el) for k in range(3)]
        return (sum(e.color[3] for e in el) / len(el),) * 3 if out == 'Alpha' else tuple(c)
    if t in ('MIX_RGB', 'MIX'):
        if t == 'MIX':
            f = _lum(_avg(n.inputs[0], depth + 1)) if n.inputs[0].is_linked else float(n.inputs[0].default_value)
            ins = [x for x in n.inputs if x.enabled and x.name in ('A', 'B')]
            a, b = (_avg(ins[0], depth + 1), _avg(ins[1], depth + 1)) if len(ins) >= 2 else ((.5,) * 3, (.5,) * 3)
        else:
            f = _lum(inp('Fac')) if n.inputs['Fac'].is_linked else float(n.inputs['Fac'].default_value)
            a, b = inp('Color1'), inp('Color2')
        bt = n.blend_type
        if bt == 'MULTIPLY':
            return tuple(a[k] * (1 - f + f * b[k]) for k in range(3))
        if bt == 'ADD':
            return tuple(a[k] + f * b[k] for k in range(3))
        if bt == 'SUBTRACT':
            return tuple(max(0., a[k] - f * b[k]) for k in range(3))
        if bt == 'SCREEN':
            return tuple(1 - (1 - a[k]) * (1 - f * b[k]) for k in range(3))
        if bt in ('OVERLAY', 'SOFT_LIGHT', 'LINEAR_LIGHT'):
            return tuple(a[k] * (1 - f) + f * a[k] * (2 * b[k] if b[k] < .5 else 1) for k in range(3))
        if bt == 'DARKEN':
            return tuple(a[k] * (1 - f) + f * min(a[k], b[k]) for k in range(3))
        if bt == 'LIGHTEN':
            return tuple(a[k] * (1 - f) + f * max(a[k], b[k]) for k in range(3))
        return tuple(a[k] * (1 - f) + b[k] * f for k in range(3))
    if t == 'HUE_SAT':
        c = inp('Color')
        s_ = float(n.inputs['Saturation'].default_value)
        v_ = float(n.inputs['Value'].default_value)
        f = float(n.inputs['Fac'].default_value)
        l_ = _lum(c)
        d = tuple((l_ + (c[k] - l_) * s_) * v_ for k in range(3))
        return tuple(c[k] * (1 - f) + d[k] * f for k in range(3))
    if t in ('TEX_NOISE', 'TEX_VORONOI', 'TEX_WAVE', 'TEX_MUSGRAVE', 'TEX_GRADIENT'):
        return (.5, .5, .5)
    if t == 'MAP_RANGE':
        v = sc('Value')
        a0, a1 = float(n.inputs['From Min'].default_value), float(n.inputs['From Max'].default_value)
        b0, b1 = float(n.inputs['To Min'].default_value), float(n.inputs['To Max'].default_value)
        u = (v - a0) / (a1 - a0) if a1 != a0 else 0.
        if getattr(n, 'clamp', True):
            u = max(0., min(1., u))
        return (b0 + (b1 - b0) * u,) * 3
    if t == 'MATH':
        a = _lum(_avg(n.inputs[0], depth + 1))
        b = _lum(_avg(n.inputs[1], depth + 1))
        op = n.operation
        v = {'MULTIPLY': a * b, 'ADD': a + b, 'SUBTRACT': a - b, 'DIVIDE': a / b if b else a, 'MINIMUM': min(a, b), 'MAXIMUM': max(a, b),
             'POWER': a ** b if a > 0 else 0.}.get(op, a)
        if getattr(n, 'use_clamp', False):
            v = max(0., min(1., v))
        return (v,) * 3
    if t in ('COMBXYZ', 'COMBINE_XYZ', 'COMBRGB', 'COMBINE_COLOR'):
        return tuple(_lum(_avg(n.inputs[k], depth + 1)) for k in range(3))
    if t in ('SEPXYZ', 'SEPARATE_XYZ', 'SEPRGB', 'SEPARATE_COLOR'):
        c = _avg(n.inputs[0], depth + 1)
        out = {'Red': 'X', 'Green': 'Y', 'Blue': 'Z', 'R': 'X', 'G': 'Y', 'B': 'Z'}.get(out, out)
        return (c[{'X': 0, 'Y': 1, 'Z': 2}.get(out, 0)],) * 3
    if t == 'RGBTOBW':
        return (_lum(inp('Color')),) * 3
    if t in ('BRIGHTCONTRAST',):
        c = inp('Color')
        br = float(n.inputs['Bright'].default_value)
        return tuple(max(0., x + br) for x in c)
    if t == 'GAMMA':
        c = inp('Color')
        g = float(n.inputs['Gamma'].default_value)
        return tuple(max(0., x) ** g for x in c)
    if t == 'INVERT':
        c = inp('Color')
        f = float(n.inputs['Fac'].default_value)
        return tuple(x * (1 - f) + (1 - x) * f for x in c)
    if t == 'NEW_GEOMETRY':   # phần lớn mặt đất nằm ngang: pháp tuyến hướng lên (vật liệu sườn dốc chọn đất, không chọn đá)
        return (0., 0., 1.) if out in ('Normal', 'True Normal') else (.5, .5, .5)
    if t == 'REROUTE':
        return _avg(n.inputs[0], depth + 1)
    if t == 'GROUP' and n.node_tree:
        go = next((x for x in n.node_tree.nodes if x.type == 'GROUP_OUTPUT' and x.is_active_output), None) or \
            next((x for x in n.node_tree.nodes if x.type == 'GROUP_OUTPUT'), None)
        s = next((x for x in (go.inputs if go else []) if x.name == out), None)
        if s is not None and s.is_linked:
            return _avg(s, depth + 1)
        return (.5, .5, .5)
    for s in n.inputs:     # nút lạ: theo ổ màu đầu tiên có nối
        if s.is_linked and s.type in ('RGBA', 'VECTOR', 'VALUE') and s.name not in ('Vector', 'Normal'):
            return _avg(s, depth + 1)
    return (.5, .5, .5)


def _surface_color(m):
    """Màu nền trung bình của chất liệu (kể cả chất liệu chỉ có nhóm nút, như da người MakeHuman)."""
    b = _bsdf(m)
    if b is not None:
        return _avg(b.inputs['Base Color'])
    try:
        return tuple(m.diffuse_color[:3])
    except Exception:
        return (.6, .6, .6)


def _direct_image(m):
    """Base Color nối thẳng từ ảnh theo UV (FBX mang được): trả về nút ảnh, không thì None."""
    b = _bsdf(m)
    if b is None or not b.inputs['Base Color'].is_linked:
        return None
    lk = b.inputs['Base Color'].links[0]
    n = lk.from_node
    if n.type != 'TEX_IMAGE' or not n.image or lk.from_socket.name != 'Color':
        return None
    v = n.inputs['Vector']
    if v.is_linked and v.links[0].from_node.type not in ('UVMAP',):
        return None
    return n


def _trivial(m):
    """Chất liệu FBX đã mang đúng: màu phẳng, hoặc ảnh nối thẳng."""
    b = _bsdf(m)
    if b is None:
        return False
    s = b.inputs['Base Color']
    return (not s.is_linked) or _direct_image(m) is not None


def _imgs(nt, depth=0):
    out = []
    for n in nt.nodes:
        if n.type == 'TEX_IMAGE' and n.image:
            out.append(n)
        elif n.type == 'GROUP' and n.node_tree and depth < 3:
            out.extend(_imgs(n.node_tree, depth + 1))
    return out


def _world_img(m):
    """Ảnh chiếu theo toạ độ thế giới (Position -> Mapping -> ảnh hộp): trả về (nút ảnh màu, cỡ ô mét), không thì None."""
    if not m or not m.use_nodes:
        return None
    for n in _imgs(m.node_tree):
        if n.image.colorspace_settings.name.lower().startswith('non') or not n.inputs['Vector'].is_linked:
            continue
        mp = n.inputs['Vector'].links[0].from_node
        if mp.type != 'MAPPING' or not mp.inputs['Vector'].is_linked:
            continue
        src = mp.inputs['Vector'].links[0]
        if src.from_node.type == 'NEW_GEOMETRY' and src.from_socket.name == 'Position' or (src.from_node.type == 'TEX_COORD' and src.from_socket.name == 'Object'):
            s = mp.inputs['Scale'].default_value[0]
            return n, (1. / s if s else 2.)
    return None


def _fp(m, extra=''):
    """Dấu vân tay của chất liệu (tên gốc, ảnh, mọi giá trị nút): cùng dấu thì dùng lại ảnh đã nướng ở cảnh trước."""
    import hashlib, re
    h = hashlib.sha1()
    h.update((re.sub(r'\.\d{3}$', '', m.name) + '|' + extra).encode())

    def walk(nt, depth=0):
        for n in sorted(nt.nodes, key=lambda x: x.name):
            h.update(n.bl_idname.encode())
            for a in ('blend_type', 'operation', 'data_type', 'projection', 'interpolation', 'extension'):
                if hasattr(n, a):
                    h.update(str(getattr(n, a)).encode())
            if n.type == 'TEX_IMAGE' and n.image:
                h.update((n.image.filepath or n.image.name).encode())
            if n.type == 'VALTORGB':
                for e in n.color_ramp.elements:
                    h.update(repr((round(e.position, 4), tuple(round(c, 4) for c in e.color))).encode())
            if n.type == 'GROUP' and n.node_tree and depth < 3:
                walk(n.node_tree, depth + 1)
            for i in n.inputs:
                if i.is_linked or not hasattr(i, 'default_value'):
                    continue
                v = i.default_value
                try:
                    v = tuple(round(float(x), 4) for x in v)
                except TypeError:
                    v = round(float(v), 4) if isinstance(v, (int, float)) else str(v)
                h.update(repr(v).encode())
        for l in nt.links:
            h.update((l.from_node.name + l.from_socket.identifier + '>' + l.to_node.name + l.to_socket.identifier).encode())
    walk(m.node_tree)
    return h.hexdigest()[:16]


def _simple(m, img=None, col=None, alpha=False, rough=None):
    """Thay cây nút bằng dạng FBX mang được: Principled + (ảnh -> Base Color [, Alpha]) hoặc màu phẳng."""
    b = _bsdf(m)
    r = rough if rough is not None else (float(b.inputs['Roughness'].default_value) if b is not None and not b.inputs['Roughness'].is_linked else .7)
    mt = float(b.inputs['Metallic'].default_value) if b is not None and not b.inputs['Metallic'].is_linked else 0.
    nt = m.node_tree
    nt.nodes.clear()
    o = nt.nodes.new('ShaderNodeOutputMaterial')
    nb = nt.nodes.new('ShaderNodeBsdfPrincipled')
    nt.links.new(nb.outputs[0], o.inputs['Surface'])
    nb.inputs['Roughness'].default_value = r
    nb.inputs['Metallic'].default_value = mt
    if img is not None:
        ti = nt.nodes.new('ShaderNodeTexImage')
        ti.image = img
        nt.links.new(ti.outputs['Color'], nb.inputs['Base Color'])
        if alpha:
            nt.links.new(ti.outputs['Alpha'], nb.inputs['Alpha'])
    else:
        nb.inputs['Base Color'].default_value = (*[max(0., min(1., c)) for c in col], 1.)
    m['muse_ue'] = 1


def _alpha_src(m):
    b = _bsdf(m)
    if b is None or not b.inputs['Alpha'].is_linked:
        return None
    lk = b.inputs['Alpha'].links[0]
    n = lk.from_node
    if n.type == 'TEX_IMAGE' and n.image and lk.from_socket.name == 'Alpha':
        return n.image
    return None


def _save(im, f):
    im.filepath_raw = str(f)
    im.file_format = 'PNG' if str(f).endswith('.png') else 'JPEG'
    im.save()


def _load_img(f, name):
    im = bpy.data.images.load(str(f), check_existing=True)
    im.name = name
    return im


def _bake(objs):
    """Nướng màu nền của mọi chất liệu phức tạp trên các lưới có UV; trả về {tên chất liệu: (ảnh, có alpha)}."""
    import numpy as np
    td = _tex_dir()
    need = {}
    for o in objs:
        if o.type != 'MESH' or not o.data.uv_layers or not o.data.polygons:
            continue
        for sl in o.material_slots:
            m = sl.material
            if m and m.use_nodes and m.name not in need and not m.get('muse_ue') and not _trivial(m) and _world_img(m) is None:
                a = _alpha_src(m)
                need[m.name] = (m, _fp(m), a)
    res = {}
    todo = {k: v for k, v in need.items() if not (td / (v[1] + ('.png' if v[2] else '.jpg'))).exists()}
    if todo:
        per = {}
        sel = []
        for o in objs:
            if o.type != 'MESH' or not o.data.uv_layers or not o.data.polygons or any(sl.material is None for sl in o.material_slots):
                continue
            ms = [sl.material.name for sl in o.material_slots if sl.material and sl.material.name in todo]
            if not ms or any(per.get(x, 0) >= 4 for x in ms) or o.data.name in {s.data.name for s in sel}:
                continue
            try:
                o.hide_set(False)
                o.hide_viewport = False
                o.hide_select = False
            except Exception:
                pass
            if not o.visible_get():
                continue
            for x in ms:
                per[x] = per.get(x, 0) + 1
            sel.append(o)
        tmp = []   # (chất liệu, nút ảnh, ảnh, cần giữ)
        seen = set()
        for o in sel:
            for sl in o.material_slots:
                m = sl.material
                if m.name in seen:
                    continue
                seen.add(m.name)
                nt = m.node_tree if m.use_nodes else None
                if nt is None:
                    m.use_nodes = True
                    nt = m.node_tree
                if m.name in todo:
                    a = todo[m.name][2]
                    sz = a.size[0] if a is not None and a.size[0] else max([n.image.size[0] for n in _imgs(nt)] + [256])
                    sz = max(64, min(1024, int(sz)))
                else:
                    sz = 8
                im = bpy.data.images.new('ue_bake_' + m.name, sz, sz, alpha=True)
                nd = nt.nodes.new('ShaderNodeTexImage')
                nd.image = im
                for n in nt.nodes:
                    n.select = False
                nd.select = True
                nt.nodes.active = nd
                tmp.append((m, nd, im, m.name in todo))
        if sel:
            prev = S.render.engine
            t0 = __import__('time').time()
            try:
                S.render.engine = 'CYCLES'
                S.cycles.samples = 1
                try:
                    S.cycles.device = 'CPU'
                except Exception:
                    pass
                for x in bpy.context.view_layer.objects:
                    x.select_set(False)
                for o in sel:
                    o.select_set(True)
                bpy.context.view_layer.objects.active = sel[0]
                bpy.ops.object.bake(type='DIFFUSE', pass_filter={'COLOR'}, margin=8, use_clear=True, target='IMAGE_TEXTURES')
                for m, nd, im, keep in tmp:
                    if not keep:
                        continue
                    _, f, a = todo[m.name]
                    if a is not None:   # độ đục lấy từ ảnh gốc (lông mày, mi, tóc, lá)
                        src = a.copy() if tuple(a.size) != tuple(im.size) else a
                        if src is not a:
                            src.scale(im.size[0], im.size[1])
                        pa = _pixels(src)
                        pb = _pixels(im)
                        if pa is not None and pb is not None and pa.shape == pb.shape:
                            pb[:, :, 3] = pa[:, :, 3]
                            im.pixels.foreach_set(pb.ravel())
                        if src is not a:
                            bpy.data.images.remove(src)
                    _save(im, td / (f + ('.png' if a is not None else '.jpg')))
                print('UE_BAKE_MAT', len([t for t in tmp if t[3]]), 'chat lieu', len(sel), 'luoi', round(__import__('time').time() - t0, 1), 's', flush=True)
            except Exception as e:
                print('UE_BAKE_FAIL', e, flush=True)
            finally:
                S.render.engine = prev
                for m, nd, im, keep in tmp:
                    try:
                        m.node_tree.nodes.remove(nd)
                        bpy.data.images.remove(im)
                    except Exception:
                        pass
    for k, (m, f, a) in need.items():
        p = td / (f + ('.png' if a is not None else '.jpg'))
        if p.exists():
            res[k] = (_load_img(p, 'ue_' + f), a is not None)
    return res


def _world_tex(m):
    """Ảnh chiếu theo thế giới -> ảnh đã chỉnh tông theo màu trung bình của cả chất liệu (nhuộm, đậm nhạt, độ bão hoà); trả về (ảnh, cỡ ô)."""
    import numpy as np
    w = _world_img(m)
    if w is None:
        return None
    n, tile = w
    f = _tex_dir() / ('w' + _fp(m) + '.jpg')
    if not f.exists():
        try:
            im = bpy.data.images.load(bpy.path.abspath(n.image.filepath), check_existing=False)
        except Exception:
            n.image.pixels[0]   # ảnh chưa nạp dữ liệu thì copy() ra ảnh rỗng
            im = n.image.copy()
        if max(im.size) > 1024:
            k = 1024 / max(im.size)
            im.scale(max(1, int(im.size[0] * k)), max(1, int(im.size[1] * k)))
        px = _pixels(im)
        c = px[:, :, :3].clip(0, 1)
        lin = c ** 2.2 if _srgb(n.image) else c
        want = _surface_color(m)
        have = lin.reshape(-1, 3).mean(0)
        ratio = [max(0., min(4., want[k] / max(1e-4, have[k]))) for k in range(3)]
        for k in range(3):
            lin[:, :, k] *= ratio[k]
        px[:, :, :3] = lin.clip(0, 1) ** (1 / 2.2)
        px[:, :, 3] = 1.
        out = bpy.data.images.new('ue_w_tmp', im.size[0], im.size[1], alpha=False)   # ảnh mới (ảnh nạp từ file không lưu sang đường dẫn khác được)
        out.pixels.foreach_set(px.ravel())
        _save(out, f)
        bpy.data.images.remove(out)
        bpy.data.images.remove(im)
    return _load_img(f, 'ue_w_' + f.stem), tile


def prep_materials(objs):
    """Đưa mọi chất liệu của các vật sắp xuất về dạng FBX mang được. Chất liệu ảnh chiếu thế giới được đánh dấu muse_box (cỡ ô) để tạo UV hộp."""
    t0 = __import__('time').time()
    mats = {}
    for o in objs:
        for sl in getattr(o, 'material_slots', []):
            if sl.material and sl.material.name not in mats:
                mats[sl.material.name] = sl.material
    baked = {}
    try:
        baked = _bake(objs)
    except Exception as e:
        print('UE_BAKE_FAIL', e, flush=True)
    nb = nw = nf = 0
    for name, m in mats.items():
        if m.get('muse_ue'):
            continue
        try:
            if name in baked:
                _simple(m, baked[name][0], alpha=baked[name][1])
                nb += 1
                continue
            if _trivial(m):
                continue
            w = _world_tex(m)
            if w is not None:
                _simple(m, w[0])
                m['muse_box'] = float(w[1])
                nw += 1
                continue
            _simple(m, col=_surface_color(m))
            nf += 1
        except Exception as e:
            import traceback
            print('UE_MAT_FAIL', name, e, traceback.format_exc().splitlines()[-4:], flush=True)
    print('UE_MATS nuong', nb, 'anh_the_gioi', nw, 'mau_phang', nf, 'giu', len(mats) - nb - nw - nf, round(__import__('time').time() - t0, 1), 's', flush=True)


def box_uv(me):
    """UV hộp (toạ độ thế giới / cỡ ô) cho mặt dùng chất liệu đánh dấu muse_box; các mặt khác giữ UV cũ. Lưới đã ở toạ độ thế giới."""
    import numpy as np
    tiles = [float(m.get('muse_box', 0.)) if m else 0. for m in me.materials]
    if not any(tiles):
        if not me.uv_layers:
            me.uv_layers.new(name='UVMap')
        return
    if not me.uv_layers:
        me.uv_layers.new(name='UVMap')
    uv = me.uv_layers[0]
    np_ = len(me.polygons)
    mi = np.empty(np_, dtype=np.int32)
    me.polygons.foreach_get('material_index', mi)
    nrm = np.empty(np_ * 3, dtype=np.float32)
    me.polygons.foreach_get('normal', nrm)
    nrm = np.abs(nrm.reshape(-1, 3))
    ls = np.empty(np_, dtype=np.int32)
    lt = np.empty(np_, dtype=np.int32)
    me.polygons.foreach_get('loop_start', ls)
    me.polygons.foreach_get('loop_total', lt)
    nl = len(me.loops)
    vi = np.empty(nl, dtype=np.int32)
    me.loops.foreach_get('vertex_index', vi)
    co = np.empty(len(me.vertices) * 3, dtype=np.float32)
    me.vertices.foreach_get('co', co)
    co = co.reshape(-1, 3)
    poly_of = np.repeat(np.arange(np_), lt)   # góc của mỗi mặt nằm liền nhau theo thứ tự mặt
    tl = np.array(tiles + [0.], dtype=np.float32)[np.clip(mi, 0, len(tiles))]
    use = tl[poly_of] > 0
    ax = nrm.argmax(1)[poly_of]
    p = co[vi]
    u = np.where(ax == 0, p[:, 1], p[:, 0])
    v = np.where(ax == 2, p[:, 1], p[:, 2])
    t = np.maximum(tl[poly_of], 1e-3)
    cur = np.empty(nl * 2, dtype=np.float32)
    uv.data.foreach_get('uv', cur)
    cur = cur.reshape(-1, 2)
    cur[use, 0] = (u / t)[use]
    cur[use, 1] = (v / t)[use]
    uv.data.foreach_set('uv', cur.ravel())


def _sky_info():
    info = {'sky': [.5, .55, .6], 'strength': 1., 'sun': None, 'haze': 0.}
    try:
        info['sky'] = [float(v) for v in FAST_HAZE_CACHE.get('_sky', info['sky'])]
    except Exception:
        pass
    w = S.world
    if w and w.use_nodes:
        et = next((n for n in w.node_tree.nodes if n.type == 'TEX_ENVIRONMENT' and n.image), None)
        if et is not None:
            try:
                import numpy as np
                im = et.image
                px = np.empty(len(im.pixels), dtype=np.float32)
                im.pixels.foreach_get(px)
                info['sky'] = [float(v) for v in px.reshape(-1, 4)[:, :3].mean(0)]
                info['hdri'] = bpy.path.abspath(im.filepath)
            except Exception as e:
                print('UE_SKY_FAIL', e, flush=True)
        ma = next((n for n in w.node_tree.nodes if n.type == 'MATH' and n.operation == 'MULTIPLY_ADD'), None)
        bg = w.node_tree.nodes.get('Background')
        info['strength'] = float(ma.inputs[2].default_value if ma is not None else (bg.inputs['Strength'].default_value if bg else 1.))
    for o in bpy.data.objects:
        if o.type == 'LIGHT' and o.data.type == 'SUN' and not o.hide_render:
            d = o.matrix_world.to_3x3() @ Vector((0, 0, -1))
            info['sun'] = {'dir': [round(v, 5) for v in d.normalized()], 'color': list(o.data.color), 'energy': float(o.data.energy)}
            break
    hz = bpy.data.objects.get('Haze')
    if hz and hz.data.materials:
        for n in hz.data.materials[0].node_tree.nodes:
            if n.type in ('VOLUME_SCATTER', 'PRINCIPLED_VOLUME') and not n.inputs['Density'].is_linked:
                info['haze'] = float(n.inputs['Density'].default_value)
    return info


def _prop_bones(actor):
    """Đồ cầm tay gắn vào base của người (con trỏ đối tượng, không phải xương): thêm cho mỗi món một xương riêng để Unreal nhận cùng chuyển động."""
    rig, base = actor.rig, actor.o
    props = [o for o in base.children if o is not rig and o.type in ('MESH', 'EMPTY') and o.name not in ('Haze',)]
    keep = []
    for p in props:
        meshes = [x for x in _desc(p) if x.type == 'MESH' and x.data.polygons]
        name = p.name.lower()
        if not meshes or any(k in name for k in ('glow', 'puff', 'muzzle', 'flash')):
            continue
        keep.append(p)
    if not keep:
        return []
    bpy.context.view_layer.objects.active = rig
    for o in bpy.context.view_layer.objects:
        o.select_set(False)
    rig.select_set(True)
    bpy.ops.object.mode_set(mode='EDIT')
    names = []
    for k, p in enumerate(keep):
        bn = 'muse_prop_%d' % k
        eb = rig.data.edit_bones.new(bn)
        eb.head = (0, 0, 0)
        eb.tail = (0, 0, .1)
        names.append(bn)
    bpy.ops.object.mode_set(mode='OBJECT')
    return list(zip(keep, names))


def _key_frame(rig, props, kf, seen):
    """Ghi tư thế hiện tại của khung xương vào khung kf; đồ cầm tay theo xương riêng, ẩn thì thu nhỏ."""
    for pb in rig.pose.bones:
        if pb.name.startswith('muse_prop_'):
            continue
        pb.keyframe_insert('rotation_quaternion', frame=kf)
        if pb.name == 'mixamorig:Hips':
            pb.keyframe_insert('location', frame=kf)
    inv = rig.matrix_world.inverted()
    for p, bn in props:
        pb = rig.pose.bones[bn]
        vis = not p.hide_render and any(not x.hide_render for x in _desc(p) if x.type == 'MESH') and min(p.matrix_world.to_scale()) > 1e-3
        if vis:
            seen.add(p.name)
        ml = inv @ p.matrix_world
        if not vis:
            ml = ml @ Matrix.Scale(.0001, 4)
        pb.matrix = ml
        bpy.context.view_layer.update()
        for path in ('location', 'rotation_quaternion', 'scale'):
            pb.keyframe_insert(path, frame=kf)


CROWD_STEP = 2     # mẫu động tác lính nền: một khoá mỗi 2 khung clip (15 khoá/giây), Unreal nội suy giữa các khoá


def _export_rig(a, props, seen, out):
    """Xuất một người có khung xương (khung xương đặt về gốc) ra FBX; đồ cầm tay chưa từng hiện bị bỏ."""
    rig = a.rig
    fx = set()
    if getattr(a, 'flash', None):
        f1, f2, _lamp, puffs = a.flash
        fx.update(x.name for x in (f1, f2, *puffs))
    for p, bn in props:
        if p.name not in seen:
            fx.update(x.name for x in _desc(p))
            continue
        for x in _desc(p):
            if x.name in fx:
                continue
            mw = x.matrix_world.copy()
            if x is p:
                x.parent = rig
                x.parent_type = 'BONE'
                x.parent_bone = bn
                x.matrix_world = mw
            x.hide_render = False
    keep_mw = rig.matrix_world.copy()
    rig.parent = None
    rig.matrix_world = Matrix.Identity(4)
    objs = [x for x in _desc(rig) if x.type in ('ARMATURE', 'MESH') and (x.type == 'ARMATURE' or (not x.hide_render and x.name not in fx))]
    for x in bpy.context.view_layer.objects:
        x.select_set(False)
    for x in objs:
        x.select_set(True)
    bpy.context.view_layer.objects.active = rig
    prep_materials(objs)
    bpy.ops.export_scene.fbx(filepath=str(out), use_selection=True, object_types={'ARMATURE', 'MESH'}, add_leaf_bones=False,
                             bake_anim=True, bake_anim_use_all_actions=False, bake_anim_use_nla_strips=False, bake_anim_force_startend_keying=True,
                             bake_anim_simplify_factor=0., use_armature_deform_only=False, armature_nodetype='NULL', path_mode='COPY', embed_textures=True)
    body = next((x for x in _desc(rig) if x.get('muse_part') == 'body'), None)
    tall = float(max((rig.matrix_world @ Vector(v)).z for v in body.bound_box)) if body is not None else 1.75
    rig.matrix_world = keep_mw
    return tall


def _crowd_template(key, clips):
    """Một người lính nền có khung xương cho mỗi kiểu (phe, mẫu, nhóm động tác), mọi clip của nhóm nối tiếp trong một đoạn hoạt ảnh.
    Giữ trong unrealExport/_crowd, dùng chung cho mọi cảnh. Trả về (đường dẫn fbx, {clip: [khung bắt đầu, số khung]}, ma trận gốc R0)."""
    import hashlib
    side, era, vi, group = key
    h = hashlib.sha1()
    h.update(repr((key, sorted(clips), FPS, CROWD_STEP, T.get('visualSeed'))).encode())
    try:
        h.update(_crowd_stamp().encode())
        h.update((HERE / 'life-unreal.py').read_bytes())
    except Exception:
        pass
    d = Path(T['unrealExport']) / '_crowd'
    d.mkdir(parents=True, exist_ok=True)
    out, meta = d / (h.hexdigest()[:16] + '.fbx'), d / (h.hexdigest()[:16] + '.json')
    if out.exists() and meta.exists():
        m = json.loads(meta.read_text())
        return out, m['offs'], Matrix([tuple(r) for r in m['R0']])
    pool = _crowd_skins(side, era)
    skin = pool[(vi * 3 + (1 if side == 'b' else 0)) % len(pool)]
    data = {'id': 'crowd%s%d' % (side, vi), 'role': 'soldier', 'side': side, 'skin': skin, 'facial': '',
            'keys': [{'f': 0, 'at': 'p0', 'pose': 'hold_rifle', 'face': 'neutral', 'look': ''}]}
    a = HumanActor(data, stable(T['visualSeed'], 'crowd', side, vi, era))
    props = _prop_bones(a)
    seen = set()
    offs, kf, R0 = {}, 1, None
    for clip in clips:
        n = clip_len(clip)
        m = max(2, int(math.ceil(n / CROWD_STEP)))
        offs[clip] = [kf - 1, m]
        for j in range(m):
            a.pose_frame(clip, min(n - 1, j * CROWD_STEP))
            bpy.context.view_layer.update()
            if R0 is None:
                R0 = a.o.matrix_world.inverted() @ a.rig.matrix_world
            _key_frame(a.rig, props, kf, seen)
            kf += 1
    fs, fe = S.frame_start, S.frame_end
    S.frame_start, S.frame_end = 1, kf - 1
    S.frame_set(1)
    try:
        _export_rig(a, props, seen, out)
    finally:
        S.frame_start, S.frame_end = fs, fe
        rest = _desc(a.rig)     # khung xương đã tách khỏi gốc khi xuất: xoá riêng, không thì người mẫu lẫn vào cảnh tĩnh
        _remove_actor(a)
        for o in rest:
            try:
                bpy.data.objects.remove(o, do_unlink=True)
            except Exception:
                pass
    meta.write_text(json.dumps({'offs': offs, 'R0': [list(r) for r in R0]}))
    print('UE_CROWD_TEMPLATE', key, kf - 1, 'khoa', out.stat().st_size // 1024, 'KB', flush=True)
    return out, offs, R0


def _crowd_segs(samples, offs):
    """Từ (clip, u, lặp?) từng khung: các đoạn [khung đầu, khung cuối, giây trong hoạt ảnh mẫu, tốc độ phát] để Unreal phát đúng động tác."""
    tt = []
    for clip, u, loop in samples:
        o, m = offs.get(clip) or next(iter(offs.values()))
        x = (u % 1.) * m if loop else min(m - 1., max(0., u) * (m - 1))
        tt.append((o + x) / FPS)
    segs = []
    s0 = 0
    for k in range(1, len(tt) + 1):
        if k < len(tt):
            if k - s0 == 1:
                continue
            step0 = tt[s0 + 1] - tt[s0]
            step = tt[k] - tt[k - 1]
            if abs(step - step0) < .35 / FPS and step >= -1e-6 and samples[k][0] == samples[k - 1][0]:
                continue
        step0 = (tt[s0 + 1] - tt[s0]) if k - s0 > 1 else 0.
        segs.append([s0, k, round(tt[s0], 5), round(max(.001, step0 * FPS), 5)])
        s0 = k
    return segs


FX_MAX, MOVER_MAX = 700, 120


def _fx_kind(x):
    n = x.name.split('.')[0]
    if n == 'Chunk':
        return 'chunk'
    if n.startswith('Muzzle'):
        return 'muzzle'
    if n == 'Puff' and x.data.name.startswith('pf_'):
        return x.data.name[3:].split('.')[0]
    return None


def _moving(root, track, tpos, frames, skip, shown):
    """Tách khỏi cảnh tĩnh: (1) hiệu ứng (khối lửa, khói, đất, bụi, nước bắn, mảnh vỡ, chớp nòng) thành khối cầu có vật liệu mờ của Unreal,
    to nhỏ theo độ đậm; (2) vật cứng chuyển động hoặc lúc hiện lúc ẩn (xe, tàu, chim, túi bộc phá) thành tài sản riêng có vị trí từng khung."""
    n = len(frames)
    fx, movers = [], []
    for x in track:
        rec = tpos.get(x.name) or []
        if len(rec) != n or all(h for _, h, _ in rec):
            continue
        kind = _fx_kind(x)
        if kind:
            keys, big = [], 0.
            vis = [not h for _, h, _ in rec]
            for k, (mw, h, al) in enumerate(rec):
                near = vis[k] or (k > 0 and vis[k - 1]) or (k + 1 < n and vis[k + 1])
                if not near and k not in (0, n - 1):
                    continue
                loc, q, sc = mw.decompose()
                if vis[k]:
                    f = 1. if kind in ('chunk', 'muzzle') else max(0., min(1., al)) ** (.35 if kind in ('fire', 'blast', 'flash') else .5)
                    sc = sc * f
                else:
                    sc = sc * 0.
                big = max(big, max(sc))
                keys.append([k, [round(v, 3) for v in loc], [round(v, 4) for v in q], [round(max(v, 1e-4), 4) for v in sc]])
            if big > .02:
                fx.append({'kind': kind, 'keys': keys, 'big': big})
            continue
        if x.name.startswith(UE_SKIP_PREFIX) or x.name in skip:
            continue
        m0 = rec[0][0]
        moves = any(max(abs(a - b) for ra, rb in zip(mw, m0) for a, b in zip(ra, rb)) > 2e-3 for mw, _, _ in rec)
        toggles = len({h for _, h, _ in rec}) > 1
        if not (moves or toggles) or not x.data.polygons:
            continue
        movers.append(x)
    if len(fx) > FX_MAX:
        fx.sort(key=lambda e: -e['big'])
        fx = fx[:FX_MAX]
    for k, e in enumerate(fx):
        e['id'] = 'fx%04d' % k
        e.pop('big')
    if len(movers) > MOVER_MAX:
        movers.sort(key=lambda x: -max(x.dimensions))
        movers = movers[:MOVER_MAX]
    out = []
    dg = bpy.context.evaluated_depsgraph_get()
    mvdir = root / 'movers'
    for k, x in enumerate(movers):
        try:
            me = bpy.data.meshes.new_from_object(x.evaluated_get(dg), depsgraph=dg)
        except Exception:
            continue
        while len(me.uv_layers) > 1:
            me.uv_layers.remove(me.uv_layers[-1])
        if me.uv_layers:
            me.uv_layers[0].name = 'UVMap'
        prep_materials([x])
        me.materials.clear()
        for sl in x.material_slots:
            me.materials.append(sl.material)
        box_uv(me)
        ob = bpy.data.objects.new('ue_mover', me)
        S.collection.objects.link(ob)
        for y in bpy.context.view_layer.objects:
            y.select_set(False)
        ob.select_set(True)
        bpy.context.view_layer.objects.active = ob
        mid = 'vat%03d' % k
        mvdir.mkdir(parents=True, exist_ok=True)
        f = mvdir / (mid + '.fbx')
        bpy.ops.export_scene.fbx(filepath=str(f), use_selection=True, object_types={'MESH'}, use_mesh_modifiers=False, bake_anim=False,
                                 path_mode='COPY', embed_textures=True, mesh_smooth_type='FACE')
        bpy.data.objects.remove(ob, do_unlink=True)
        for kk, (mw, h, _) in enumerate(tpos[x.name]):
            frames[kk]['act'][mid] = _m(mw if not h else mw @ Matrix.Scale(.0001, 4))
        skip.add(x.name)
        out.append({'id': mid, 'fbx': 'movers/' + f.name, 'name': x.name})
    print('UE_MOVING', len(out), 'vat chuyen dong,', len(fx), 'khoi hieu ung', flush=True)
    return fx, out


def _nudge(me, eps):
    import numpy as np
    nv = len(me.vertices)
    if not nv:
        return
    co = np.empty(nv * 3, dtype=np.float32)
    nr = np.empty(nv * 3, dtype=np.float32)
    me.vertices.foreach_get('co', co)
    me.vertices.foreach_get('normal', nr)
    me.vertices.foreach_set('co', co + nr * eps)
    me.update()


def unreal_export(i, sc, actors, cam, start, end, update):
    root = Path(T['unrealExport']) / ('s%03d' % i)
    root.mkdir(parents=True, exist_ok=True)
    hum = [o for o in actors if hasattr(o, 'hr') and hasattr(o, 'rig')]
    # mọi người trong cảnh phải có khung xương: người khối (không xương) sang Unreal chỉ còn là tượng đứng im
    bare = [getattr(o, 'id', '?') for o in actors if o not in hum]
    if bare:
        raise RuntimeError('UE_NO_SKELETON cảnh %d: nhân vật %s không có khung xương (người khối). '
                           'Unreal chỉ dựng người có xương, hãy kiểm tra bộ người MakeHuman đã cài đủ chưa.' % (i, ', '.join(bare)))
    props = {o.id: _prop_bones(o) for o in hum}
    n = end - start + 1
    frames = []
    # đồ cầm tay chưa từng hiện trong cảnh (cờ, thư, giáo cất đi...) thì không đưa sang Unreal: thu nhỏ bằng xương không chắc giấu được hẳn
    seen = set()
    # lính nền (đám đông): Blender thay lưới nướng sẵn từng khung, sang Unreal thành tượng đứng im. Ghi lại vị trí và động tác từng khung,
    # rồi dựng mỗi kiểu lính một người có khung xương (life-unreal: _crowd_template) để Unreal cho cả nhóm cử động
    crowd = [t for t in (globals().get('BAT') or {}).get('items', ()) if getattr(t, 'bank', None) and getattr(t, 'o', None) is not None and getattr(t, 'ckey', None)]
    cpos = {}
    for k, t in enumerate(crowd):
        t.ue_id = 'linh%03d' % k
        cpos[t.ue_id] = []
    # vật chuyển động (xe, tàu, chim...) và hiệu ứng trận đánh (lửa, khói, đất bắn, mảnh vỡ): ghi vị trí từng khung để Unreal cho chúng chạy,
    # không đóng băng ở khung đầu trong cảnh tĩnh như bản trước (video Tâm 14/12: cảnh trận đánh đứng im)
    mine = set()
    for o in hum:
        mine.update(x.name for x in _desc(o.o))
    mine.update(x.name for x in _desc(cam))
    mine.update(t.o.name for t in crowd)
    for it in (globals().get('BAT') or {}).get('items', ()):
        if type(it).__name__ == 'Sway':      # cây, bụi lay nhẹ theo gió: giữ trong cảnh tĩnh (hàng trăm cây thành vật riêng thì quá nặng)
            mine.update(o.name for o, *_r in it.items)
    track = [x for x in bpy.context.view_layer.objects if x is not None and x.type == 'MESH' and x.name not in mine and x.name not in UE_SKIP_NAMES]
    tpos = {x.name: [] for x in track}
    lamp = (globals().get('BAT') or {}).get('lamp')
    lamp_rec = []
    for k, f in enumerate(range(start, end + 1)):
        S.frame_set(f)
        update(S)
        bpy.context.view_layer.update()
        rec = {'cam': _m(cam.matrix_world), 'lens': round(cam.data.lens, 3),
               'focus': round(cam.data.dof.focus_distance, 3) if cam.data.dof.use_dof else 0., 'fstop': round(cam.data.dof.aperture_fstop, 2), 'act': {}}
        for o in hum:
            rec['act'][o.id] = _m(o.rig.matrix_world)
            _key_frame(o.rig, props[o.id], k + 1, seen)
        for t in crowd:
            cpos[t.ue_id].append((t.o.matrix_world.copy(), t.ue, not t.o.hide_render))
        for x in track:
            tpos[x.name].append((x.matrix_world.copy(), x.hide_render, float(x.color[3])))
        if lamp is not None:
            lamp_rec.append((tuple(lamp.matrix_world.translation), float(lamp.data.energy)))
        frames.append(rec)
        if k % 30 == 0:
            print('UE_BAKE', i, k, n, flush=True)
    # sau khi nướng: bỏ hàm cập nhật để FBX đọc đúng chuyển động đã ghi, không bị đặt lại tư thế
    for h in (bpy.app.handlers.frame_change_pre, bpy.app.handlers.render_write):
        for fn in list(h):
            if getattr(fn, '__name__', '') in ('update', 'wrote'):
                h.remove(fn)
    sky = _sky_info()
    S.frame_start, S.frame_end = 1, n
    S.frame_set(1)
    # tên mọi phần của người (trước khi đổi cha của đồ cầm tay) để không lẫn vào cảnh tĩnh
    skip = set()
    for o in hum:
        skip.update(x.name for x in _desc(o.o))
    skip.update(x.name for x in _desc(cam))
    shown = {x.name: x.hide_render for x in bpy.context.view_layer.objects}
    # người: mỗi người một file FBX, khung xương đặt về gốc (vị trí và hướng theo shot.json)
    actors_out = []
    for o in hum:
        out = root / (o.id + '.fbx')
        tall = _export_rig(o, props[o.id], seen, out)
        actors_out.append({'id': o.id, 'fbx': out.name, 'height': round(tall, 3)})
        print('UE_ACTOR', i, o.id, out.stat().st_size // 1024, 'KB', flush=True)
    # lính nền: mỗi người một bản sao của người mẫu có khung xương, vị trí từng khung, động tác theo đoạn (lỗi thì để lại làm cảnh tĩnh như cũ)
    crowd_out, tmpl = [], {}
    for t in crowd:
        key = t.ckey
        if key not in tmpl:
            try:
                tmpl[key] = _crowd_template(key, list(t.bank.keys()))
            except Exception as e:
                import traceback
                print('UE_CROWD_FAIL', key, e, traceback.format_exc().splitlines()[-3:], flush=True)
                tmpl[key] = None
        if tmpl[key] is None:
            continue
        out, offs, R0 = tmpl[key]
        first = next(iter(offs))
        samples = cpos[t.ue_id]
        segs = _crowd_segs([u if u and u[0] in offs else (first, 0., True) for _, u, _ in samples], offs)
        for k, (mw, _, vis) in enumerate(samples):
            M = mw @ R0
            if not vis:
                M = M @ Matrix.Scale(.0001, 4)
            frames[k]['act'][t.ue_id] = _m(M)
        skip.add(t.o.name)
        crowd_out.append({'id': t.ue_id, 'fbx': '../_crowd/' + out.name, 'segs': segs})
    if crowd:
        print('UE_CROWD', i, len(crowd_out), '/', len(crowd), 'linh nen co khung xuong', flush=True)
        bpy.context.view_layer.update()
    fx_out, movers_out = _moving(root, track, tpos, frames, skip, shown)
    flash = []
    if lamp_rec and max(e for _, e in lamp_rec) > 1.:
        flash = [[round(v, 4) for v in p] + [round(e, 1)] for p, e in lamp_rec]
    # cảnh tĩnh: mọi lưới đang hiện, trừ người, máy quay (và chữ, mưa gắn vào máy quay), sương thể tích
    env = [x for x in bpy.context.view_layer.objects if x is not None and x.name not in skip and x.name not in UE_SKIP_NAMES and not shown.get(x.name, x.hide_render) and x.visible_camera
           and not x.name.startswith(UE_SKIP_PREFIX) and min(x.matrix_world.to_scale()) > 1e-3 and x.type in ('MESH', 'CURVE', 'SURFACE', 'META')]
    prep_materials(env)
    # gộp thành MỘT lưới (đã áp biến đổi, modifier) để Unreal nhập thành một tài sản, đặt ở gốc tọa độ
    dg = bpy.context.evaluated_depsgraph_get()
    parts = []
    for x in env:
        try:
            me = bpy.data.meshes.new_from_object(x.evaluated_get(dg), depsgraph=dg)
        except Exception:
            continue
        if not me.polygons:
            bpy.data.meshes.remove(me)
            continue
        me.transform(x.matrix_world)
        # các khối chồng lên nhau có mặt trùng đúng một mặt phẳng (tường đất, bao cát nối nhau): Unreal vẽ chớp nháy, đổ bóng thành mảng đen.
        # mỗi phần phình ra theo pháp tuyến một khoảng rất nhỏ khác nhau (1–9 mm) để hai mặt không còn trùng
        _nudge(me, (len(parts) * 37 % 11 + 1) * .0008)
        while len(me.uv_layers) > 1:   # gộp lưới theo tên lớp UV: mỗi phần chỉ giữ một lớp, cùng tên
            me.uv_layers.remove(me.uv_layers[-1])
        if me.uv_layers:
            me.uv_layers[0].name = 'UVMap'
        box_uv(me)
        ob = bpy.data.objects.new('ue_part', me)
        S.collection.objects.link(ob)
        parts.append(ob)
    for x in bpy.context.view_layer.objects:
        x.select_set(False)
    for x in parts:
        x.select_set(True)
    bpy.context.view_layer.objects.active = parts[0]
    bpy.ops.object.join()
    envo = bpy.context.view_layer.objects.active
    envo.name = 'MuseEnv'
    bb = [Vector(v) for v in envo.bound_box]
    lo = Vector((min(v.x for v in bb), min(v.y for v in bb), min(v.z for v in bb)))
    hi = Vector((max(v.x for v in bb), max(v.y for v in bb), max(v.z for v in bb)))
    out = root / 'env.fbx'
    bpy.ops.export_scene.fbx(filepath=str(out), use_selection=True, object_types={'MESH'}, use_mesh_modifiers=False, bake_anim=False,
                             path_mode='COPY', embed_textures=True, mesh_smooth_type='FACE')
    env_box = {'lo': [round(v, 3) for v in lo], 'hi': [round(v, 3) for v in hi]}
    print('UE_ENV', i, len(env), len(envo.data.polygons), out.stat().st_size // 1024, 'KB', flush=True)
    shot = {'scene': i, 'start': start, 'end': end, 'frames': n, 'fps': FPS, 'W': T['W'], 'H': T['H'], 'tod': sc.get('tod'), 'weather': sc.get('fx') or (T.get('weather') or ''),
            'place': sc.get('place'), 'sky': sky, 'env_box': env_box, 'sensor': round(cam.data.sensor_width, 3), 'sensor_fit': cam.data.sensor_fit, 'actors': actors_out, 'crowd': crowd_out, 'movers': movers_out, 'fx': fx_out, 'flash': flash, 'cam': frames}
    (root / 'shot.json').write_text(json.dumps(shot))
    print('UE_SCENE', i, n, flush=True)
