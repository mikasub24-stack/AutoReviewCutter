"""Hoàn thiện texture cho nhân vật: gom mọi ảnh ngoài thư mục assets/humans/tex vào đó (để app không phụ thuộc đường dẫn máy dựng),
thu nhỏ ảnh quá lớn cho đỡ tốn RAM khi render. Chạy: blender -b --python finalize_textures.py -- <assets/humans>"""
import bpy, sys, os, hashlib, shutil
root = os.path.abspath(sys.argv[sys.argv.index('--') + 1])
tex = os.path.join(root, 'tex')
os.makedirs(tex, exist_ok=True)
LIMIT = {'sss': 512, 'm1helmet': 1024, 'casualsuit01_normal': 1024, 'casco': 1024, 'corinthian': 1024}

def target(name):
    n = name.lower()
    for k, v in LIMIT.items():
        if k in n:
            return v
    return 2048

for fn in sorted(os.listdir(root)):
    if not (fn.startswith('h') and fn.endswith('.blend')):
        continue
    bpy.ops.wm.open_mainfile(filepath=os.path.join(root, fn))
    changed = 0
    for im in list(bpy.data.images):
        if im.source != 'FILE' or not im.filepath:
            continue
        ab = os.path.abspath(bpy.path.abspath(im.filepath))
        inside = os.path.dirname(ab) == os.path.abspath(tex)
        w, h = im.size
        cap = target(im.name)
        if inside and max(w, h) <= cap:
            continue
        if not os.path.exists(ab):
            print('MISSING', fn, im.name, ab)
            continue
        keep_alpha = ab.lower().endswith('.png') and im.alpha_mode != 'NONE' and any(k in im.name.lower() for k in ('eyebrow', 'eyelash', 'short', 'hair', 'beard', 'eye'))
        if max(w, h) > cap:
            f = cap / max(w, h)
            im.scale(max(1, int(w * f)), max(1, int(h * f)))
        stem = os.path.splitext(os.path.basename(ab))[0]
        tag = hashlib.md5((ab + str(cap)).encode()).hexdigest()[:10]
        ext = '.png' if keep_alpha else '.jpg'
        dst = os.path.join(tex, '%s_%s%s' % (tag, stem, ext))
        im.file_format = 'PNG' if keep_alpha else 'JPEG'
        im.filepath_raw = dst
        im.save()
        im.filepath = bpy.path.relpath(dst)
        changed += 1
    bpy.ops.wm.save_mainfile(filepath=os.path.join(root, fn), compress=True, relative_remap=True)
    print('DONE', fn, 'changed', changed)
