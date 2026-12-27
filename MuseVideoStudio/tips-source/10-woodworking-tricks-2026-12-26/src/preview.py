"""Contact sheet of a tip at chosen times: python preview.py tip01 out.png t1 t2 ..."""
import sys, os, time, importlib
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from PIL import Image, ImageDraw
from scene import render
import overlay

mod = importlib.import_module(sys.argv[1])
sc = mod.build()
times = []
for a in sys.argv[3:]:
    if ":" in a:
        k, off = a.split(":")
        times.append(sc.S[k].t0 + float(off))
    else:
        times.append(float(a))
if not times:
    times = list(np.linspace(0.5, sc.total - 0.5, 12))
print("total", round(sc.total, 1), {k: (round(b.t0, 1), round(b.t1, 1)) for k, b in sc.S.beats.items()})
full = os.environ.get("FULL")
cols = 1 if full else 3
W, H = (1920, 1080) if full else (640, 360)
sheet = Image.new("RGB", (W * cols, H * ((len(times) + cols - 1) // cols)))
tt = time.time()
for i, t in enumerate(times):
    objs, cam, ov = sc.frame(t)
    img = render(objs, cam, sc.light)
    img = overlay.draw(img, ov, cam)
    im = Image.fromarray(img)
    if not full:
        im = im.resize((W, H), Image.LANCZOS)
        ImageDraw.Draw(im).text((8, H - 16), "t=%.1f" % t, fill=(255, 0, 0))
    sheet.paste(im, ((i % cols) * W, (i // cols) * H))
sheet.save(sys.argv[2])
print("%.2fs per frame" % ((time.time() - tt) / len(times)))
