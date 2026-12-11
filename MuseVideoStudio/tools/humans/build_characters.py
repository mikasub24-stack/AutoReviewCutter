"""Dựng bộ nhân vật thật cho Muse bằng MPFB (MakeHuman) — công cụ chạy một lần, KHÔNG chạy trong ứng dụng.

Chạy bằng Blender 4.2+ (hoặc module bpy):
    blender -b --python build_characters.py -- --mpfb <thư mục MPFB đã giải nén> --data <thư mục data của MPFB> --out ../../assets/humans [--only id1,id2]

Chỉ dùng tài nguyên CC0 (xem CREDITS.md). Mỗi nhân vật là một file .blend gồm: thân, mắt, lông mày, lông mi, tóc,
râu, quân phục, giày, ba loại mũ sắt (ẩn), bộ xương Mixamo (mixamorig:*) đã đặt tư thế chữ T để khớp chuyển động.
"""
import sys, os, json, types, importlib.util, math, hashlib, shutil
import bpy
from pathlib import Path

argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else sys.argv[1:]
def arg(name, default=None):
    return argv[argv.index(name) + 1] if name in argv else default
MPFB = Path(arg('--mpfb')); DATA = Path(arg('--data')); OUT = Path(arg('--out'))
ONLY = [x for x in (arg('--only') or '').split(',') if x]
HERE = Path(__file__).resolve().parent
TEX = OUT / 'tex'
TEX.mkdir(parents=True, exist_ok=True)

# ---- nạp MPFB như một extension ---------------------------------------------------------------------------------
bpy.ops.wm.read_factory_settings(use_empty=True)
for name in ('bl_ext', 'bl_ext.user_default'):
    if name not in sys.modules:
        mod = types.ModuleType(name); mod.__path__ = []; sys.modules[name] = mod
spec = importlib.util.spec_from_file_location('bl_ext.user_default.mpfb', str(MPFB / '__init__.py'), submodule_search_locations=[str(MPFB)])
mpfb = importlib.util.module_from_spec(spec); sys.modules[spec.name] = mpfb; spec.loader.exec_module(mpfb)
bpy.context.preferences.addons.new().module = 'bl_ext.user_default.mpfb'
mpfb.register()
from bl_ext.user_default.mpfb.services.humanservice import HumanService
from bl_ext.user_default.mpfb.services.targetservice import TargetService
from bl_ext.user_default.mpfb.services.rigservice import RigService

D = str(DATA) + '/'
TPOSE = json.loads((HERE / 'tpose_dirs.json').read_text())
PAIRS = [('Shoulder', 'Arm'), ('Arm', 'ForeArm'), ('ForeArm', 'Hand'), ('Hand', 'HandIndex1'), ('UpLeg', 'Leg'), ('Leg', 'Foot'), ('Foot', 'ToeBase')]

# ---- danh sách nhân vật -------------------------------------------------------------------------------------------
# macro: age, muscle, weight, height, proportions; race: asian/caucasian/african
CHARACTERS = [
    dict(id='h01', cm=176, age=.50, muscle=.55, weight=.42, height=.62, race=(.04, .92, .04), skin='young_caucasian_male', eyes='brown', brow='eyebrow001', hair='short02', beard=''),
    dict(id='h02', cm=172, age=.58, muscle=.62, weight=.52, height=.55, race=(.05, .9, .05), skin='middleage_caucasian_male', eyes='bluegreen', brow='eyebrow003', hair='short04', beard='wdg_scruffy_beard'),
    dict(id='h03', cm=168, age=.50, muscle=.45, weight=.38, height=.66, race=(.88, .10, .02), skin='young_asian_male', eyes='brown', brow='eyebrow005', hair='short01', beard=''),
    dict(id='h04', cm=165, age=.70, muscle=.5, weight=.46, height=.55, race=(.9, .08, .02), skin='old_asian_male', eyes='brown', brow='eyebrow007', hair='short03', beard=''),
    dict(id='h05', cm=183, age=.55, muscle=.7, weight=.55, height=.72, race=(.02, .06, .92), skin='middleage_african_male', eyes='brown', brow='eyebrow002', hair='short01', beard=''),
    dict(id='h06', cm=170, age=.78, muscle=.4, weight=.5, height=.52, race=(.05, .9, .05), skin='old_caucasian_male', eyes='blue', brow='eyebrow009', hair='short03', beard='wdg_scruffy_beard'),
    dict(id='h07', cm=180, age=.50, muscle=.5, weight=.40, height=.70, race=(.1, .8, .1), skin='young_caucasian_male', eyes='green', brow='eyebrow004', hair='short02', beard=''),
    dict(id='h08', cm=175, age=.58, muscle=.6, weight=.60, height=.58, race=(.1, .85, .05), skin='toigo_light_skin_male_bronze', eyes='brownlight', brow='eyebrow006', hair='short04', beard=''),
    dict(id='h09', cm=170, age=.52, muscle=.52, weight=.38, height=.62, race=(.8, .15, .05), skin='young_asian_male', eyes='brown', brow='eyebrow010', hair='short04', beard=''),
    dict(id='h10', cm=178, age=.60, muscle=.58, weight=.48, height=.64, race=(.05, .12, .83), skin='old_african_male', eyes='brown', brow='eyebrow008', hair='afro01', beard=''),
]
HELMETS = {  # tên bộ phận -> mhclo
    'helmet_ww2': 'clothes/mrgreaterthan_m1_helmet/mrgreaterthan_m1_helmet.mhclo',
    'helmet_ancient': 'clothes/grinsegold_corinthian_helmet/grinsegold_corinthian_helmet.mhclo',
    'helmet_medieval': 'clothes/javherre_casco_caballero_templario_templar_knight_helmet/javherre_casco_caballero_templario_templar_knight_helmet.mhclo',
}


def part(obj, name):
    obj['muse_part'] = name
    return obj


def add(path, kind, h, **kw):
    full = D + path
    if not os.path.exists(full):
        print('THIEU', path); return None
    return HumanService.add_mhclo_asset(full, h, asset_type=kind, material_type='MAKESKIN', **kw)


def align_tpose(rig):
    """Xoay tay và chân về đúng hướng chữ T của khung xương Mixamo (chỉ đổi hướng, giữ nguyên độ xoắn)."""
    from mathutils import Vector
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode='POSE')
    for side in ('Left', 'Right'):
        for a, b in PAIRS:
            na, nb = f'mixamorig:{side}{a}', f'mixamorig:{side}{b}'
            if na not in TPOSE:
                continue
            pa, pb = rig.pose.bones[na], rig.pose.bones[nb]
            cur = (pb.head - pa.head).normalized(); want = Vector(TPOSE[na])
            Wn = cur.rotation_difference(want).to_matrix() @ pa.matrix.to_3x3()
            if pa.parent:
                Rrel = pa.parent.bone.matrix_local.to_3x3().inverted() @ pa.bone.matrix_local.to_3x3()
                B = (pa.parent.matrix.to_3x3() @ Rrel).inverted() @ Wn
            else:
                B = pa.bone.matrix_local.to_3x3().inverted() @ Wn
            pa.rotation_mode = 'QUATERNION'; pa.rotation_quaternion = B.to_quaternion()
            bpy.context.view_layer.update()
    bpy.ops.object.mode_set(mode='OBJECT')
    RigService.apply_pose_as_rest_pose(rig)


def add_tint(obj, label, gain=2.6):
    """Chèn bộ nhuộm màu: lấy độ sáng của texture gốc, nhân hệ số, rồi nhân với màu (đổi giá trị Color2 của nút tên `label`)."""
    for slot in obj.material_slots:
        mat = slot.material
        if not mat or not mat.use_nodes:
            continue
        nt = mat.node_tree
        for bsdf in [n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED']:
            sock = bsdf.inputs['Base Color']
            if not sock.links:
                continue
            src = sock.links[0].from_socket
            bw = nt.nodes.new('ShaderNodeRGBToBW')
            mul = nt.nodes.new('ShaderNodeMath'); mul.operation = 'MULTIPLY'; mul.inputs[1].default_value = gain; mul.name = label + '_GAIN'
            mix = nt.nodes.new('ShaderNodeMixRGB'); mix.blend_type = 'MULTIPLY'; mix.name = label; mix.label = label
            mix.inputs['Fac'].default_value = 1.0; mix.inputs['Color2'].default_value = (.42, .44, .28, 1)
            nt.links.new(src, bw.inputs['Color'])
            nt.links.new(bw.outputs['Val'], mul.inputs[0])
            nt.links.new(mul.outputs['Value'], mix.inputs['Color1'])
            nt.links.new(mix.outputs['Color'], sock)


def compact_textures(objs, tag):
    """Đổi texture sang JPEG/PNG nhỏ, dùng chung giữa các nhân vật."""
    seen = {}
    for o in objs:
        for slot in o.material_slots:
            mat = slot.material
            if not mat or not mat.use_nodes:
                continue
            for n in mat.node_tree.nodes:
                img = getattr(n, 'image', None)
                if not img or img.source != 'FILE':
                    continue
                src = Path(bpy.path.abspath(img.filepath))
                if not src.exists() or TEX in src.parents:
                    continue
                key = str(src)
                if key not in seen:
                    alpha = img.depth == 32
                    ext = '.png' if alpha else '.jpg'
                    limit = 1024 if alpha else 2048
                    stem = hashlib.sha1(key.encode()).hexdigest()[:10] + '_' + src.stem[:30]
                    dst = TEX / (stem + ext)
                    if not dst.exists():
                        w, h = img.size
                        if max(w, h) > limit:
                            img.scale(max(1, int(w * limit / max(w, h))), max(1, int(h * limit / max(w, h))))
                        scn = bpy.context.scene
                        scn.render.image_settings.file_format = 'PNG' if alpha else 'JPEG'
                        scn.render.image_settings.quality = 88
                        scn.render.image_settings.color_mode = 'RGBA' if alpha else 'RGB'
                        img.save_render(str(dst), scene=scn)
                    seen[key] = dst
                img.filepath = str(seen[key]); img.reload()


def _macro(spec, height):
    d = TargetService.get_default_macro_info_dict()
    d.update({'gender': 1.0, 'age': spec['age'], 'muscle': spec['muscle'], 'weight': spec['weight'], 'height': height, 'proportions': .55})
    a, c, f = spec['race']; d['race'] = {'asian': a, 'caucasian': c, 'african': f}
    return d


def _top(spec, height):
    """Chiều cao thật (m) của thân người với macro `height` — đọc từ mesh đã tính shape key."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.addons.new().module = 'bl_ext.user_default.mpfb'
    h = HumanService.create_human(mask_helpers=True, detailed_helpers=False, extra_vertex_groups=False, feet_on_ground=True, scale=.1, macro_detail_dict=_macro(spec, height))
    bpy.context.view_layer.update()
    return h.dimensions.z


def fit_height(spec):
    cache = HERE / 'heights.json'
    data = json.loads(cache.read_text()) if cache.exists() else {}
    key = f"{spec['id']}:{spec['cm']}:{spec['age']}:{spec['muscle']}:{spec['weight']}:{spec['race']}"
    if key not in data:
        data[key] = _fit_height(spec)
        cache.write_text(json.dumps(data, indent=1))
    return data[key]


def _fit_height(spec):
    """Tìm macro `height` để người cao đúng `cm` (trừ ~7 cm đế giày). Nội suy từng đoạn qua 4 điểm đo."""
    target = spec['cm'] / 100.0 - 0.07
    xs = [.2, .4, .6, .8]
    zs = [_top(spec, x) for x in xs]
    if target <= zs[0]:
        return xs[0]
    for i in range(3):
        if target <= zs[i + 1]:
            return xs[i] + (target - zs[i]) / (zs[i + 1] - zs[i]) * (xs[i + 1] - xs[i])
    return xs[-1]


def build(spec):
    spec = dict(spec, height=fit_height(spec))
    print('HEIGHT', spec['id'], round(spec['height'], 3))
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.addons.new().module = 'bl_ext.user_default.mpfb'
    d = _macro(spec, spec['height'])
    h = HumanService.create_human(mask_helpers=True, detailed_helpers=True, extra_vertex_groups=True, feet_on_ground=True, scale=.1, macro_detail_dict=d)
    h.name = 'Human'
    rig = HumanService.add_builtin_rig(h, 'mixamo', import_weights=True)
    rig.name = 'Human.rig'
    HumanService.set_character_skin(D + f"skins/{spec['skin']}/{spec['skin']}.mhmat", h, skin_type='ENHANCED_SSS')
    part(h, 'body')
    plan = [('eyes/high-poly/high-poly.mhclo', 'Eyes', 'eyes'),
            (f"eyebrows/{spec['brow']}/{spec['brow']}.mhclo", 'Eyebrows', 'eyebrows'),
            ('eyelashes/eyelashes01/eyelashes01.mhclo', 'Eyelashes', 'eyelashes'),
            (f"hair/{spec['hair']}/{spec['hair']}.mhclo", 'Hair', 'hair'),
            ('clothes/male_casualsuit01/male_casualsuit01.mhclo', 'Clothes', 'uniform'),
            ('clothes/shoes03/shoes03.mhclo', 'Clothes', 'boots')]
    if spec.get('beard'):
        plan.append((f"clothes/{spec['beard']}/{spec['beard']}.mhclo", 'Clothes', 'beard'))
    for name, mesh in HELMETS.items():
        plan.append((mesh, 'Clothes', name))
    made = []
    for path, kind, label in plan:
        o = add(path, kind, h)
        if o:
            part(o, label); made.append(o)
            if label.startswith('helmet'):
                o.hide_render = True; o.hide_viewport = True
    # màu mắt
    eyes = next((o for o in made if o['muse_part'] == 'eyes'), None)
    if eyes:
        for slot in eyes.material_slots:
            for n in slot.material.node_tree.nodes:
                img = getattr(n, 'image', None)
                if img and '_eye' in img.name:
                    p = D + f"eyes/materials/{spec['eyes']}_eye.png"
                    if os.path.exists(p):
                        img.filepath = p; img.reload()
    uniform = next((o for o in made if o['muse_part'] == 'uniform'), None)
    if uniform:
        add_tint(uniform, 'MUSE_TINT')
    boots = next((o for o in made if o['muse_part'] == 'boots'), None)
    if boots:
        add_tint(boots, 'MUSE_TINT')
    align_tpose(rig)
    h['muse_id'] = spec['id']
    bpy.context.view_layer.update()
    low = min((o.matrix_world @ v.co).z for o in ([boots] if boots else [h]) for v in o.data.vertices)
    rig.location.z -= low
    bpy.context.view_layer.update()
    # thông tin khung xương để chạy chuyển động mà không cần MPFB
    bones = {}
    for b in rig.data.bones:
        m = b.matrix_local.to_3x3()
        bones[b.name] = {'parent': b.parent.name if b.parent else '', 'rot': [list(r) for r in m], 'head': list(b.head_local)}
    rig['muse_bones'] = json.dumps(bones)
    objs = [h] + made
    compact_textures(objs, spec['id'])
    # đóng gói: chỉ giữ bộ xương + các mesh con
    out = OUT / (spec['id'] + '.blend')
    bpy.ops.wm.save_as_mainfile(filepath=str(out), compress=True, relative_remap=True)
    print('XONG', spec['id'], out.stat().st_size // 1024, 'KB')


if __name__ == '__main__':
    for spec in CHARACTERS:
        if ONLY and spec['id'] not in ONLY:
            continue
        build(spec)
