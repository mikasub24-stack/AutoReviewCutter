"""Spread the colour at the texture's island edges outward, so seams do not show."""
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from scipy import ndimage
d = np.load('scan_raw.npz')
uv, F = d['uv'], d['F']
im = Image.open('male_tex.png').convert('RGB')
W, H = im.size
mask = Image.new('L', (W, H), 0)
draw = ImageDraw.Draw(mask)
for f in F:
    draw.polygon([(uv[v, 0] * (W - 1), (1 - uv[v, 1]) * (H - 1)) for v in f], fill=255)
m = np.asarray(mask.filter(ImageFilter.MinFilter(3))) > 0
idx = ndimage.distance_transform_edt(~m, return_distances=False, return_indices=True)
a = np.asarray(im)[idx[0], idx[1]]
Image.fromarray(a).save('male_tex_padded.png')
print('covered %.0f%%' % (100 * m.mean()))
