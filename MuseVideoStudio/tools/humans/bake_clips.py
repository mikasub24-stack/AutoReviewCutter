"""Chuyển các clip Mixamo (.fbx) thành dữ liệu chuyển động độc lập với nhân vật (assets/humans/clips.json).

Chạy một lần bằng Blender/bpy:  python bake_clips.py <thư mục chứa fbx> <clips.json> tên1,tên2,...
Mỗi khung hình lưu độ xoay thế giới (quaternion) của từng xương so với tư thế T gốc, cộng độ dịch chiều cao hông
theo tỉ lệ chiều cao hông. Không lưu mesh, không lưu khung xương, không lưu đường dẫn nào của Mixamo.
"""
import bpy, sys, os, json
from mathutils import Matrix

def nrm(m):
    m = m.to_3x3().copy()
    for i in range(3):
        m.col[i].normalize()
    return m

def load(path):
    before = set(bpy.data.objects.keys()); ab = set(bpy.data.actions.keys())
    bpy.ops.import_scene.fbx(filepath=path)
    new = [bpy.data.objects[n] for n in set(bpy.data.objects.keys()) - before]
    arm = next(o for o in new if o.type == 'ARMATURE')
    for o in new:
        if o is not arm and o.type != 'ARMATURE':
            bpy.data.objects.remove(o, do_unlink=True)
    act = [a for a in bpy.data.actions if a.name not in ab][0]
    arm.animation_data.action = act
    if hasattr(arm.animation_data, 'action_slot') and act.slots:
        arm.animation_data.action_slot = act.slots[0]
    return arm, act

def bake(path, loop):
    arm, act = load(path)
    sc = bpy.context.scene
    sw = nrm(arm.matrix_world)
    bones = [b.name for b in arm.data.bones]
    rest = {b.name: sw @ nrm(b.matrix_local) for b in arm.data.bones}
    hip0 = (arm.matrix_world @ arm.data.bones['mixamorig:Hips'].head_local).z
    f0, f1 = int(act.frame_range[0]), int(act.frame_range[1])
    q, dz = [], []
    for f in range(f0, f1 + 1):
        sc.frame_set(f)
        row = []
        for n in bones:
            d = (sw @ nrm(arm.pose.bones[n].matrix)) @ rest[n].inverted()
            qq = d.to_quaternion()
            row += [round(qq.w, 4), round(qq.x, 4), round(qq.y, 4), round(qq.z, 4)]
        q.append(row)
        dz.append(round(((arm.matrix_world @ arm.pose.bones['mixamorig:Hips'].head).z - hip0) / hip0, 4))
    out = {'n': len(q), 'loop': loop, 'dz': dz, 'q': q}
    bpy.data.objects.remove(arm, do_unlink=True)
    return bones, out

if __name__ == '__main__':
    src, dst, names = sys.argv[-3], sys.argv[-2], sys.argv[-1]
    LOOP = {'walk': True, 'walk_crouch': True, 'run': True}
    clips, bones = {}, None
    cfg = json.loads(names) if names.startswith('{') else {n: n for n in names.split(',')}
    for key, fn in cfg.items():
        bones, clips[key] = bake(os.path.join(src, fn + '.fbx'), LOOP.get(key, True))
        print('CLIP', key, clips[key]['n'], 'frames')
    old = json.load(open(dst)) if os.path.exists(dst) else {'fps': 30, 'bones': bones, 'clips': {}}
    if old.get('bones') != bones:
        old = {'fps': 30, 'bones': bones, 'clips': {}}
    old['clips'].update(clips)
    json.dump(old, open(dst, 'w'), separators=(',', ':'))
    print('SAVED', os.path.getsize(dst) // 1024, 'KB', len(old['bones']), 'bones')
