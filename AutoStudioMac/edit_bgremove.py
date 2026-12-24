# -*- coding: utf-8 -*-
"""Xoa nen nguoi (kieu CapCut «Xóa nền»): mo hinh U^2-Net human segmentation (Apache-2.0, ban ONNX fp16) chay bang onnxruntime:
may co card (CUDA / DirectML) thi chay card, khong co thi CPU. Anh: ra PNG trong suot. Video chong: ra mot video MAT NA (xam, nho)
de luc xuat ghep lam do trong suot (alphamerge) va khung xem lay lam kenh alpha; doc / ghi tung khung qua ong nen nhe RAM."""
import os, subprocess, sys
from pathlib import Path

SIZE = 320
MEAN = (0.485, 0.456, 0.406)
STD = (0.229, 0.224, 0.225)
MASK_H = 360            # chieu cao video mat na (nho: du net vien, nhe)


def model_path():
    base = getattr(sys, "_MEIPASS", None) or os.path.dirname(os.path.abspath(__file__))
    return Path(base) / "edit_assets" / "seg" / "u2net_human_seg.fp16.onnx"


def available():
    return model_path().is_file()


_S = {}


def session(prefer_gpu=True):
    import onnxruntime as ort
    if prefer_gpu not in _S:
        have = set(ort.get_available_providers())
        prov = ([p for p in ("CUDAExecutionProvider", "DmlExecutionProvider") if p in have] if prefer_gpu else []) + ["CPUExecutionProvider"]
        opts = ort.SessionOptions()
        opts.enable_mem_pattern = False
        opts.intra_op_num_threads = max(1, min(4, (os.cpu_count() or 2) - 1))
        try:
            _S[prefer_gpu] = ort.InferenceSession(str(model_path()), sess_options=opts, providers=prov)
        except Exception:
            _S[prefer_gpu] = ort.InferenceSession(str(model_path()), sess_options=opts, providers=["CPUExecutionProvider"])
    return _S[prefer_gpu]


def device_name():
    try:
        p = session().get_providers()[0]
    except Exception:
        return "CPU"
    return {"CUDAExecutionProvider": "card NVIDIA", "DmlExecutionProvider": "card màn hình"}.get(p, "CPU")


def _prep(rgb):
    """mang uint8 HxWx3 -> tensor 1x3x320x320 (chuan hoa nhu rembg)."""
    import numpy as np
    from PIL import Image
    im = Image.fromarray(rgb).convert("RGB").resize((SIZE, SIZE), Image.BILINEAR)
    a = np.asarray(im, dtype=np.float32)
    a = a / max(1.0, float(a.max()))
    a = (a - np.array(MEAN, dtype=np.float32)) / np.array(STD, dtype=np.float32)
    return a.transpose(2, 0, 1)[None].astype(np.float32)


def mask_array(rgb, sess=None):
    """Mat na nguoi 0..1 (float32, 320x320) cua mot khung RGB."""
    import numpy as np
    sess = sess or session()
    out = sess.run(None, {sess.get_inputs()[0].name: _prep(rgb)})[0][0, 0]
    lo, hi = float(out.min()), float(out.max())
    return ((out - lo) / max(1e-6, hi - lo)).astype(np.float32)


def remove_image(src, dest):
    """Anh -> PNG trong suot chi con nguoi."""
    import numpy as np
    from PIL import Image
    with Image.open(src) as im:
        im = im.convert("RGBA")
    m = mask_array(np.asarray(im.convert("RGB")))
    a = Image.fromarray((m * 255).astype("uint8"), "L").resize(im.size, Image.BILINEAR)
    base = np.asarray(im).copy()
    base[:, :, 3] = (base[:, :, 3].astype(np.float32) * (np.asarray(a, dtype=np.float32) / 255.)).astype("uint8")
    out = Image.fromarray(base, "RGBA")
    part = str(dest) + ".part.png"
    out.save(part)
    os.replace(part, dest)
    return dest


def mask_video(ff, src, dest, start=0.0, dur=None, fps=25.0, progress=lambda f: None, cancel=lambda: False):
    """Video -> video mat na (xam, cao MASK_H) cung do dai / fps; khung lien tiep tron nhe cho do nhap nhay."""
    import numpy as np
    from PIL import Image
    NOWIN = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    probe = subprocess.run([str(ff), "-hide_banner", "-i", str(src)], capture_output=True, creationflags=NOWIN).stderr.decode("utf-8", "replace")
    import re
    m = re.search(r"Video: [^\n]*?(\d{2,5})x(\d{2,5})", probe)
    sw, sh = (int(m.group(1)), int(m.group(2))) if m else (640, 360)
    ih = 320
    iw = max(2, int(round(sw * ih / max(1, sh) / 2)) * 2)
    mh = MASK_H
    mw = max(2, int(round(sw * mh / max(1, sh) / 2)) * 2)
    dec = [str(ff), "-hide_banner", "-nostdin", "-loglevel", "error"]
    if start:
        dec += ["-ss", "%.3f" % start]
    if dur:
        dec += ["-t", "%.3f" % dur]
    dec += ["-i", str(src), "-an", "-vf", "fps=%g,scale=%d:%d" % (fps, iw, ih), "-f", "rawvideo", "-pix_fmt", "rgb24", "-"]
    enc = [str(ff), "-hide_banner", "-nostdin", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "gray", "-s", "%dx%d" % (mw, mh),
           "-r", "%g" % fps, "-i", "-", "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p", str(dest) + ".part.mp4"]
    pd = subprocess.Popen(dec, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL, creationflags=NOWIN)
    pe = subprocess.Popen(enc, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, creationflags=NOWIN)
    sess = session()
    stride = 1 if device_name() != "CPU" else 3          # may khong card: tinh mat na moi 3 khung, khung giua dung mat na gan nhat (nhanh gap 3)
    frame = iw * ih * 3
    total = int(round((dur or 0) * fps)) or None
    n = 0
    prev = None
    try:
        while True:
            if cancel():
                raise InterruptedError("Đã dừng.")
            raw = pd.stdout.read(frame)
            if len(raw) < frame:
                break
            rgb = np.frombuffer(raw, dtype=np.uint8).reshape(ih, iw, 3)
            if prev is None or n % stride == 0:
                mk = mask_array(rgb, sess)
                prev = mk if prev is None else (.65 * mk + .35 * prev)
            img = Image.fromarray((np.clip(prev, 0, 1) * 255).astype("uint8"), "L").resize((mw, mh), Image.BILINEAR)
            pe.stdin.write(img.tobytes())
            n += 1
            if total and n % 5 == 0:
                progress(min(.99, n / total))
        pe.stdin.close()
        pe.wait(timeout=300)
    finally:
        for p in (pd, pe):
            try:
                p.kill()
            except Exception:
                pass
    if not n or pe.returncode not in (0, None):
        Path(str(dest) + ".part.mp4").unlink(missing_ok=True)
        raise ValueError("Không tách được nền video.")
    os.replace(str(dest) + ".part.mp4", dest)
    progress(1.0)
    return n
