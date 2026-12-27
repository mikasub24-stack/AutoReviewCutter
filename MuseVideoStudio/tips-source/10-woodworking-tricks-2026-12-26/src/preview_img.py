"""Contact sheet for scenes that draw whole frames: python preview_img.py hook out.png t1 t2 ..."""
import importlib, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from PIL import Image, ImageDraw
sc = importlib.import_module(sys.argv[1]).build()
times = [float(a) for a in sys.argv[3:]]
print("total", round(sc.total, 2))
sheet = Image.new("RGB", (640 * 3, 360 * ((len(times) + 2) // 3)))
for i, t in enumerate(times):
    im = Image.fromarray(sc.image(t)).resize((640, 360), Image.LANCZOS)
    ImageDraw.Draw(im).text((8, 344), "t=%.1f" % t, fill=(255, 0, 0))
    sheet.paste(im, ((i % 3) * 640, (i // 3) * 360))
sheet.save(sys.argv[2])
