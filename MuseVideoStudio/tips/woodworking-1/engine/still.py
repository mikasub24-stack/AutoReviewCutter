"""Muse: ảnh mẫu cho lệnh vẽ ảnh bìa, một khung kết quả của mỗi mẹo.
python still.py <thư mục> 16x9|9x16  ->  01.jpg, 02.jpg … (VERTICAL=1 cho 9x16 phải đặt trước khi chạy)
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
if __name__ == "__main__":
    out, kind = sys.argv[1], sys.argv[2]
    from PIL import Image
    import script
    import overlay
    from common import tip_scene
    from scene import render
    os.makedirs(out, exist_ok=True)
    names = ["tip%02d" % t["n"] for t in script.TIPS]
    if kind == "16x9":
        names = names[:3]
    for k, name in enumerate(names):
        path = os.path.join(out, "%02d.jpg" % (k + 1))
        if os.path.exists(path):
            continue
        sc = tip_scene(name)
        b = sc.S["result"] if "result" in sc.S.beats else list(sc.S.beats.values())[-1]
        objs, cam, ov = sc.frame(b.t0 + 2.2)
        img = render(objs, cam, sc.light)
        Image.fromarray(img).save(path + ".part.jpg", quality=92)
        os.replace(path + ".part.jpg", path)
        print("still", name, flush=True)
