# -*- coding: utf-8 -*-
"""Che do hoa tron cua anh / video chong (kieu CapCut «Hoa tron»).
Khung xem tinh bang numpy theo DUNG cong thuc cua bo loc `blend` trong ffmpeg, nen giong video xuat."""
import numpy as np
from PIL import Image

MODES = (("", "Thường"), ("darken", "Làm tối"), ("multiply", "Nhân"), ("burn", "Cháy màu"), ("lighten", "Làm sáng"), ("screen", "Màn hình"),
         ("dodge", "Né sáng"), ("overlay", "Phủ"), ("softlight", "Ánh sáng mềm"), ("hardlight", "Ánh sáng gắt"), ("difference", "Khác biệt"))
NAMES = dict(MODES)
LAYER_FIRST = ("burn", "dodge")          # hai che do nay ffmpeg lay LOP lam dau vao thu nhat


def get(o):
    m = str((o or {}).get("blend") or "")
    return m if m in NAMES else ""


def mix(base, layer, mode):
    """base / layer: mang uint8 HxWx3 -> mang uint8 da hoa tron (chua tinh do trong suot cua lop)."""
    a, b = base.astype(np.int32), layer.astype(np.int32)
    if mode == "multiply":
        r = a * b // 255
    elif mode == "screen":
        r = 255 - (255 - a) * (255 - b) // 255
    elif mode == "darken":
        r = np.minimum(a, b)
    elif mode == "lighten":
        r = np.maximum(a, b)
    elif mode == "difference":
        r = np.abs(a - b)
    elif mode == "overlay":
        r = np.where(a < 128, 2 * (a * b // 255), 255 - 2 * ((255 - a) * (255 - b) // 255))
    elif mode == "hardlight":
        r = np.where(b < 128, 2 * (b * a // 255), 255 - 2 * ((255 - b) * (255 - a) // 255))
    elif mode == "softlight":
        r = a * a // 255 + 2 * (b * (a * (255 - a) // 255)) // 255
    elif mode == "dodge":
        r = np.where(b == 255, b, np.minimum(255, (a << 8) // np.maximum(255 - b, 1)))
    elif mode == "burn":
        r = np.where(b == 0, b, np.maximum(0, 255 - (((255 - a) << 8) // np.maximum(b, 1))))
    else:
        r = b
    return np.clip(r, 0, 255).astype(np.uint8)


def paste(dst, pic, pos, mode, base=None):
    """Dat lop `pic` (RGBA) len `dst` tai `pos` theo che do hoa tron; phan lo ra ngoai khung bi cat.
    base = hinh nam duoi de tron (mac dinh chinh la dst; lop «tren phu de» ve len tam trong suot nen phai dua hinh video vao)."""
    base = dst if base is None else base
    x, y = int(pos[0]), int(pos[1])
    x0, y0 = max(0, x), max(0, y)
    x1, y1 = min(dst.width, x + pic.width), min(dst.height, y + pic.height)
    if x1 <= x0 or y1 <= y0:
        return
    top = np.asarray(pic.crop((x0 - x, y0 - y, x1 - x, y1 - y)).convert("RGBA"))
    under = np.asarray(base.crop((x0, y0, x1, y1)).convert("RGB"))
    alpha = top[..., 3:].astype(np.int32)
    out = (under.astype(np.int32) * (255 - alpha) + mix(under, top[..., :3], mode).astype(np.int32) * alpha + 127) // 255
    patch = Image.fromarray(out.astype(np.uint8), "RGB")
    if dst.mode == "RGBA":
        patch.putalpha(Image.fromarray(top[..., 3], "L"))
    dst.paste(patch, (x0, y0))


def chain(j, last, mode, xy, enable, size, fps, start, length):
    """Chuoi loc ffmpeg thay cho `[last][asset{j}]overlay=...`: ra nhan [over{j}].
    xy = tham so vi tri cua overlay (khong co enable); enable = "enable='...'"; start / length = moc va do dai (giay) cua doan dang xuat."""
    w, h = size
    canvas = f"color=c=black@0:s={w}x{h}:r={fps}:d={length + 1.0:.3f},format=rgba,setpts=PTS+{start:.6f}/TB"
    pair = f"[col{j}][u{j}]" if mode in LAYER_FIRST else f"[u{j}][col{j}]"
    return [
        f"{canvas}[cv{j}]",
        f"[cv{j}][asset{j}]overlay={xy}:format=rgb[pl{j}]",
        f"[pl{j}]split[pc{j}][pa{j}]",
        f"[pc{j}]format=gbrp[col{j}]",
        f"[pa{j}]alphaextract,format=gbrp[mk{j}]",
        f"[{last}]format=gbrp,split[u{j}][v{j}]",
        f"{pair}blend=all_mode={mode}:shortest=1[bl{j}]",
        f"[v{j}][bl{j}][mk{j}]maskedmerge={enable}[mm{j}]",
        f"[mm{j}]format=yuv420p[over{j}]",
    ]
