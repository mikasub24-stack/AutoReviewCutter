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


def clean_mask(mk):
    """Don sach nen con sot: chi giu vung quanh phan CHAC CHAN la nguoi (+ vien toc), lam mat hoan toan cac manh mo mo o xa
    (co, ke sach, do vat sau lung hay dinh nua trong suot)."""
    import numpy as np
    soft = np.clip((mk - .25) / .65, 0, 1).astype(np.float32)
    try:
        import cv2
    except ImportError:
        return soft
    core = (mk > .93).astype(np.uint8)
    n, lab, stats, _ = cv2.connectedComponentsWithStats(core, connectivity=8)
    big = [i for i in range(1, n) if stats[i, cv2.CC_STAT_AREA] > mk.size * .004]
    if not big:                     # mo hinh khong chac cho nao (nguoi qua nho / mo): giu mat na mem, khong xoa trang ca nguoi
        return soft
    r = max(3, mk.shape[0] // 48) | 1
    zone = cv2.dilate(np.isin(lab, big).astype(np.uint8), cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (r, r)))
    return soft * cv2.GaussianBlur(zone.astype(np.float32), (0, 0), max(1.0, r / 5.0))


def remove_image(src, dest):
    """Anh -> PNG trong suot chi con nguoi."""
    import numpy as np
    from PIL import Image
    with Image.open(src) as im:
        im = im.convert("RGBA")
    m = mask_array(np.asarray(im.convert("RGB")))
    small = (max(2, round(im.width * 360 / max(1, im.height))), 360)
    m = clean_mask(np.asarray(Image.fromarray((m * 255).astype("uint8"), "L").resize(small, Image.BILINEAR), dtype=np.float32) / 255.)
    a = Image.fromarray((m * 255).astype("uint8"), "L").resize(im.size, Image.BILINEAR)
    base = np.asarray(im).copy()
    base[:, :, 3] = (base[:, :, 3].astype(np.float32) * (np.asarray(a, dtype=np.float32) / 255.)).astype("uint8")
    out = Image.fromarray(base, "RGBA")
    part = str(dest) + ".part.png"
    out.save(part)
    os.replace(part, dest)
    return dest


def frame_size(ff, src, start=0.0):
    """(rong, cao) cua khung hinh ffmpeg giai ma ra (da tu xoay theo video dien thoai)."""
    import io
    from PIL import Image
    out = subprocess.run([str(ff), "-v", "error", "-nostdin"] + (["-ss", "%.3f" % start] if start else []) + ["-i", str(src), "-an", "-frames:v", "1", "-f", "image2pipe", "-c:v", "png", "-"],
                         capture_output=True, stdin=subprocess.DEVNULL, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)).stdout
    if not out:
        raise ValueError("Không đọc được hình của video này.")
    with Image.open(io.BytesIO(out)) as im:
        return im.size


def mask_video(ff, src, dest, start=0.0, dur=None, fps=25.0, progress=lambda f: None, cancel=lambda: False):
    """Video -> video mat na (xam, cao MASK_H) cung do dai / fps. May khong card: chi chay mo hinh ~5 lan moi giay video,
    cac khung giua doi mat na theo chuyen dong (luong quang) - nhanh gap nhieu lan ma vien van bam nguoi."""
    import numpy as np
    from PIL import Image
    NOWIN = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    sw, sh = frame_size(ff, src, start)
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
    sess = session()
    stride = 1 if device_name() != "CPU" else max(1, int(round(fps / 5.0)))
    pd = subprocess.Popen(dec, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL, creationflags=NOWIN)
    pe = subprocess.Popen(enc, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, creationflags=NOWIN)
    frame = iw * ih * 3
    total = int(round((dur or 0) * fps)) or None
    n = 0
    prev = None                     # (hinh xam, mat na) cua khung da chay mo hinh gan nhat
    waiting = []                    # hinh xam cac khung sau no, chua ghi
    rgb = None
    try:
        import cv2
        dis = cv2.DISOpticalFlow_create(cv2.DISOPTICAL_FLOW_PRESET_FAST)
        gx, gy = np.meshgrid(np.arange(iw, dtype=np.float32), np.arange(ih, dtype=np.float32))
    except (ImportError, AttributeError):
        cv2 = dis = None

    def move(key, at):              # doi mat na cua khung `key` sang dung cho cua hinh `at` (nguoi di chuyen: vien di theo, khong de bong mo)
        gray, mk = key
        if dis is None:
            return mk
        flow = dis.calc(at, gray, None)
        return cv2.remap(mk, gx + flow[..., 0], gy + flow[..., 1], cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)

    def write(mk):
        img = Image.fromarray((clean_mask(mk) * 255).astype("uint8"), "L").resize((mw, mh), Image.BILINEAR)
        pe.stdin.write(img.tobytes())

    def flush():                    # chay mo hinh cho khung cuoi dang cho, cac khung truoc no lay theo hai mat na hai dau
        nonlocal prev
        gray = waiting[-1]
        mk = np.asarray(Image.fromarray((mask_array(rgb, sess) * 255).astype("uint8"), "L").resize((iw, ih), Image.BILINEAR), dtype=np.float32) / 255.
        if prev is not None:
            mk = .8 * mk + .2 * move(prev, gray)                  # tron nhe (da doi cho) cho do nhap nhay
        key = (gray, mk.astype(np.float32))
        for k, frame_gray in enumerate(waiting[:-1], 1):
            u = k / len(waiting)
            write(move(prev, frame_gray) * (1 - u) + move(key, frame_gray) * u)
        write(key[1])
        prev = key
        waiting.clear()

    try:
        while True:
            if cancel():
                raise InterruptedError("Đã dừng.")
            raw = pd.stdout.read(frame)
            if len(raw) < frame:
                break
            rgb = np.frombuffer(raw, dtype=np.uint8).reshape(ih, iw, 3)
            n += 1
            waiting.append((rgb @ np.array([.299, .587, .114], dtype=np.float32)).astype("uint8"))
            if prev is None or len(waiting) >= stride:
                flush()
            if total and n % 5 == 0:
                progress(min(.99, n / total))
        if waiting:
            flush()
        pe.stdin.close()
        pe.wait(timeout=300)
    except BaseException:
        for p in (pd, pe):
            try:
                p.kill()
                p.wait(timeout=10)
            except Exception:
                pass
        Path(str(dest) + ".part.mp4").unlink(missing_ok=True)
        raise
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


def compose(ff, src, mask, dest, start, dur, fill="black", mask_at=0.0, progress=lambda f: None, cancel=lambda: False):
    """Video moi = nguoi (theo mat na) dat tren nen `fill`: "black" | "blur" | "#rrggbb" | duong dan anh. Giu tieng goc.
    mask_at = giay trong video mat na ung voi giay `start` cua nguon."""
    NOWIN = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    w, h = frame_size(ff, src, start)
    w, h = w - w % 2, h - h % 2
    cmd = [str(ff), "-hide_banner", "-nostdin", "-y", "-loglevel", "error", "-ss", "%.3f" % start, "-t", "%.3f" % dur, "-i", str(src),
           "-ss", "%.3f" % mask_at, "-t", "%.3f" % dur, "-i", str(mask)]
    head = "[0:v]setpts=PTS-STARTPTS,crop=%d:%d:0:0,setsar=1,split[a][b];[1:v]setpts=PTS-STARTPTS,format=gray,scale=%d:%d[m];" % (w, h, w, h)
    if fill == "blur":
        r = max(4, min(w, h) // 24)
        back = "[b]boxblur=%d:2,eq=brightness=-0.06[bg];" % r
    elif fill == "black" or fill.startswith("#"):
        col = "black" if fill == "black" else "0x" + fill[1:7]
        back = "[b]drawbox=x=0:y=0:w=iw:h=ih:color=%s:t=fill[bg];" % col
    else:
        if not os.path.isfile(fill):
            raise ValueError("Không thấy ảnh nền.")
        cmd += ["-loop", "1", "-i", str(fill)]
        back = "[b]nullsink;[2:v]scale=%d:%d:force_original_aspect_ratio=increase,crop=%d:%d,setsar=1,format=yuv420p[bg];" % (w, h, w, h)
    graph = head + back + "[a]format=rgba[ar];[ar][m]alphamerge[fg];[bg][fg]overlay=format=auto:shortest=1,format=yuv420p[v]"
    part = str(dest) + ".part.mp4"
    cmd += ["-filter_complex", graph, "-map", "[v]", "-map", "0:a?", "-t", "%.3f" % dur, "-c:v", "libx264", "-preset", "veryfast", "-crf", "17",
            "-c:a", "aac", "-b:a", "256k", "-progress", "pipe:1", part]
    proc = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE, creationflags=NOWIN)
    try:
        for line in proc.stdout:
            if cancel():
                raise InterruptedError("Đã dừng.")
            if line.startswith(b"out_time_us="):
                try:
                    progress(min(.99, int(line.split(b"=")[1]) / 1e6 / max(.1, dur)))
                except ValueError:
                    pass
        proc.wait(timeout=60)
        if proc.returncode:
            err = proc.stderr.read().decode("utf-8", "replace").strip().splitlines()
            raise ValueError((err or ["Không ghép được nền."])[-1][:200])
    except BaseException:
        proc.kill()
        proc.wait()
        Path(part).unlink(missing_ok=True)
        raise
    os.replace(part, dest)
    progress(1.0)
    return dest
