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


def _est_color(mat):
    """Ước màu nền cho chất liệu dựng bằng nút (Unreal chỉ nhận màu phẳng hoặc ảnh qua FBX)."""
    if not mat or not mat.use_nodes:
        return None
    nt = mat.node_tree
    bsdf = next((n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED'), None)
    if bsdf is None:
        return None
    sock = bsdf.inputs['Base Color']
    if not sock.is_linked:
        return None
    seen, stack, cols = set(), [sock.links[0].from_node], []
    while stack:
        n = stack.pop()
        if n.name in seen:
            continue
        seen.add(n.name)
        if n.type == 'TEX_IMAGE' and n.image:
            return 'image'
        if n.type == 'VALTORGB':
            cols.extend(tuple(e.color[:3]) for e in n.color_ramp.elements)
        elif n.type == 'RGB':
            cols.append(tuple(n.outputs[0].default_value[:3]))
        for inp in n.inputs:
            if inp.is_linked:
                stack.extend(l.from_node for l in inp.links)
            elif inp.type == 'RGBA' and inp.name in ('Color1', 'Color2', 'A', 'B', 'Color'):
                cols.append(tuple(inp.default_value[:3]))
    if not cols:
        return None
    return tuple(sum(c[k] for c in cols) / len(cols) for k in range(3))


def _flatten_materials(objs):
    done = set()
    for o in objs:
        for sl in getattr(o, 'material_slots', []):
            m = sl.material
            if not m or m.name in done:
                continue
            done.add(m.name)
            c = _est_color(m)
            if c and c != 'image':
                bsdf = next(n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
                for l in list(bsdf.inputs['Base Color'].links):
                    m.node_tree.links.remove(l)
                bsdf.inputs['Base Color'].default_value = (*c, 1.)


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


def unreal_export(i, sc, actors, cam, start, end, update):
    root = Path(T['unrealExport']) / ('s%03d' % i)
    root.mkdir(parents=True, exist_ok=True)
    hum = [o for o in actors if hasattr(o, 'hr') and hasattr(o, 'rig')]
    props = {o.id: _prop_bones(o) for o in hum}
    n = end - start + 1
    frames = []
    for k, f in enumerate(range(start, end + 1)):
        S.frame_set(f)
        update(S)
        bpy.context.view_layer.update()
        rec = {'cam': _m(cam.matrix_world), 'lens': round(cam.data.lens, 3),
               'focus': round(cam.data.dof.focus_distance, 3) if cam.data.dof.use_dof else 0., 'fstop': round(cam.data.dof.aperture_fstop, 2), 'act': {}}
        for o in hum:
            rig = o.rig
            rec['act'][o.id] = _m(rig.matrix_world)
            kf = k + 1
            for pb in rig.pose.bones:
                if pb.name.startswith('muse_prop_'):
                    continue
                pb.keyframe_insert('rotation_quaternion', frame=kf)
                if pb.name == 'mixamorig:Hips':
                    pb.keyframe_insert('location', frame=kf)
            inv = rig.matrix_world.inverted()
            for p, bn in props[o.id]:
                pb = rig.pose.bones[bn]
                vis = not p.hide_render
                ml = inv @ p.matrix_world
                if not vis:
                    ml = ml @ Matrix.Scale(.0001, 4)
                pb.matrix = ml
                bpy.context.view_layer.update()
                for path in ('location', 'rotation_quaternion', 'scale'):
                    pb.keyframe_insert(path, frame=kf)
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
        rig = o.rig
        # lửa đầu nòng và khói súng (bật tắt từng khung) chưa đưa sang: bản thử chỉ dựng người và súng
        fx = set()
        if getattr(o, 'flash', None):
            f1, f2, _lamp, puffs = o.flash
            fx.update(x.name for x in (f1, f2, *puffs))
        for p, bn in props[o.id]:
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
        out = root / (o.id + '.fbx')
        bpy.ops.export_scene.fbx(filepath=str(out), use_selection=True, object_types={'ARMATURE', 'MESH'}, add_leaf_bones=False,
                                 bake_anim=True, bake_anim_use_all_actions=False, bake_anim_use_nla_strips=False, bake_anim_force_startend_keying=True,
                                 bake_anim_simplify_factor=0., use_armature_deform_only=False, armature_nodetype='NULL', path_mode='COPY', embed_textures=True)
        body = next((x for x in _desc(rig) if x.get('muse_part') == 'body'), None)
        tall = float(max((rig.matrix_world @ Vector(v)).z for v in body.bound_box)) if body is not None else 1.75
        actors_out.append({'id': o.id, 'fbx': out.name, 'height': round(tall, 3)})
        rig.matrix_world = keep_mw
        print('UE_ACTOR', i, o.id, out.stat().st_size // 1024, 'KB', flush=True)
    # cảnh tĩnh: mọi lưới đang hiện, trừ người, máy quay (và chữ, mưa gắn vào máy quay), sương thể tích
    env = [x for x in bpy.context.view_layer.objects if x.name not in skip and x.name not in UE_SKIP_NAMES and not shown.get(x.name, x.hide_render) and x.visible_camera
           and not x.name.startswith(UE_SKIP_PREFIX) and min(x.matrix_world.to_scale()) > 1e-3 and x.type in ('MESH', 'CURVE', 'SURFACE', 'META')]
    _flatten_materials(env)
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
            'place': sc.get('place'), 'sky': sky, 'env_box': env_box, 'sensor': round(cam.data.sensor_width, 3), 'sensor_fit': cam.data.sensor_fit, 'actors': actors_out, 'cam': frames}
    (root / 'shot.json').write_text(json.dumps(shot))
    print('UE_SCENE', i, n, flush=True)
