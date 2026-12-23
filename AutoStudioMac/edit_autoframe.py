# -*- coding: utf-8 -*-
"""✨ Tự dựng: xem kỹ từng cảnh đã chọn (không giao diện, kiểm thử được).
- subject_x: chủ thể nằm ở đâu theo chiều ngang (khuôn mặt SmartCut đã tìm > người (HOG) > vùng chuyển động + chi tiết) để cắt dọc không mất người.
- shake: cảnh rung lắc (máy quay giật) đo bằng lệch khung liên tiếp (phase correlation).
- look_score: điểm «đẹp» bằng mô hình hiểu hình ảnh của SmartCut (CLIP) nếu máy đã tải; không có thì None.
Mỗi cảnh giải mã MỘT lần (8 khung/giây, rộng 480) rồi dùng chung cho cả ba."""
import os, subprocess
import numpy as np

try:
    import cv2
except Exception:                                   # bản cài thiếu OpenCV: vẫn chạy, chỉ dùng chuyển động + chi tiết
    cv2 = None

FPS, WIDTH = 8, 480
NOWIN = {"creationflags": getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)} if os.name == "nt" else {}      # ffmpeg không bật cửa sổ đen (tiến trình tính không có console)
SHAKY_PX = 2.6                                      # rung trung bình (điểm ảnh ở bề ngang 480) từ mức này trở lên coi là rung lắc


def decode(ff, path, a, b, fps=FPS, width=WIDTH, run=subprocess.run):
    """Khung xám (n, h, w) của đoạn [a, b] giây; lỗi / không có hình -> mảng rỗng."""
    span = max(.2, float(b) - float(a))
    cmd = [ff, "-v", "error", "-ss", "%.3f" % max(0., float(a)), "-t", "%.3f" % span, "-i", str(path), "-an", "-sn",
           "-vf", "fps=%d,scale=%d:-2,format=gray" % (fps, width), "-f", "rawvideo", "-"]
    try:
        r = run(cmd, capture_output=True, stdin=subprocess.DEVNULL, timeout=60, **NOWIN)
    except Exception:
        return np.zeros((0, 2, 2), np.uint8)
    raw = r.stdout or b""
    if not raw:
        return np.zeros((0, 2, 2), np.uint8)
    h = _height(ff, path, width, run)
    if not h or len(raw) < width * h:
        return np.zeros((0, 2, 2), np.uint8)
    n = len(raw) // (width * h)
    return np.frombuffer(raw[:n * width * h], np.uint8).reshape(n, h, width)


_H = {}


def _height(ff, path, width, run):
    """Chiều cao khi thu về bề ngang `width` (giữ tỉ lệ, chẵn) — đọc kích thước gốc một lần."""
    key = (str(path), width)
    if key in _H:
        return _H[key]
    try:
        r = run([ff, "-hide_banner", "-i", str(path)], capture_output=True, stdin=subprocess.DEVNULL, timeout=20, **NOWIN)
        import re
        m = re.search(rb"Video:.*?(\d{2,5})x(\d{2,5})", r.stderr or b"")
        w0, h0 = int(m.group(1)), int(m.group(2))
        sar = re.search(rb"SAR (\d+):(\d+)", r.stderr or b"")
        if sar and int(sar.group(2)):
            w0 = w0 * int(sar.group(1)) / int(sar.group(2))
        h = int(round(h0 * width / w0 / 2) * 2)
    except Exception:
        h = 0
    _H[key] = h
    return h


def _people_x(frames):
    """Tâm ngang (0..1) của người tìm được bằng HOG của OpenCV, kèm tổng diện tích; không có thì (None, 0)."""
    if cv2 is None or not len(frames):
        return None, 0.
    try:
        hog = cv2.HOGDescriptor()
        hog.setSVMDetector(cv2.HOGDescriptor_getDefaultPeopleDetector())
    except Exception:                               # ban OpenCV khong co HOG: bo qua, dung chuyen dong + chi tiet
        return None, 0.
    xs, ws = [], []
    W = frames.shape[2]
    for f in frames[::max(1, len(frames) // 4)][:4]:
        try:
            rects, weights = hog.detectMultiScale(f, winStride=(8, 8), padding=(8, 8), scale=1.06)
        except Exception:
            continue
        for (x, y, w, h), sc in zip(rects, np.ravel(weights) if len(weights) else []):
            if sc < .5:
                continue
            xs.append((x + w / 2) / W)
            ws.append(float(w * h) * float(sc))
    if not ws:
        return None, 0.
    return float(np.average(xs, weights=ws)), float(sum(ws))


def interest_map(frames):
    """Bản đồ «đáng nhìn» theo cột: chỗ có chuyển động (người đi, nổ, xe) + chỗ nhiều chi tiết; trời / nền phẳng gần 0."""
    f = frames.astype(np.float32)
    if len(f) >= 2:
        mot = np.abs(np.diff(f, axis=0)).mean(axis=0)
    else:
        mot = np.zeros(f.shape[1:], np.float32)
    g = f[len(f) // 2]
    gx = np.abs(np.diff(g, axis=1, prepend=g[:, :1]))
    gy = np.abs(np.diff(g, axis=0, prepend=g[:1, :]))
    edge = gx + gy
    norm = lambda m: m / (np.percentile(m, 99) + 1e-3)
    return .8 * np.clip(norm(mot), 0, 1.5) + .2 * np.clip(norm(edge), 0, 1.5)


def best_window(profile, frac):
    """Cửa sổ rộng frac (0..1) có tổng lớn nhất trên profile theo cột -> tâm cửa sổ (0..1)."""
    n = len(profile)
    k = max(1, min(n, int(round(n * frac))))
    if k >= n:
        return .5
    cs = np.r_[0., np.cumsum(profile)]
    sums = cs[k:] - cs[:-k]
    centre = (np.arange(len(sums)) + k / 2) / n
    sums = sums - .08 * sums.max() * np.abs(centre - .5) * 2              # hòa nhau thì ưu tiên giữa khung
    return float(centre[int(np.argmax(sums))])


def subject_x(frames, frac, faces_x=None):
    """Tâm ngang (0..1) nên giữ ở giữa khung khi chỉ thấy được bề ngang `frac` của hình gốc. Trả về (tâm, nguồn)."""
    if faces_x is not None:
        return float(faces_x), "mặt"
    if not len(frames):
        return .5, "giữa"
    px, area = _people_x(frames)
    m = interest_map(frames)
    prof = m.sum(axis=0)
    prof = np.convolve(prof, np.ones(9) / 9, mode="same")
    cx = best_window(prof, frac)
    if px is not None:
        half = frac / 2
        if abs(px - cx) > half * .8:                                         # người tìm được nằm ngoài cửa sổ chuyển động: theo người
            cx = px
        else:
            cx = .6 * px + .4 * cx
        return float(cx), "người"
    return float(cx), "chuyển động"


def shake(frames):
    """Độ rung (điểm ảnh ở bề ngang 480): lệch giật giữa các khung liên tiếp sau khi bỏ phần lia máy đều. 0 nếu không đo được."""
    if cv2 is None or len(frames) < 4:
        return 0.
    try:
        win = cv2.createHanningWindow(frames.shape[1:][::-1], cv2.CV_32F)
    except Exception:
        return 0.
    path = []
    prev = frames[0].astype(np.float32)
    for f in frames[1:]:
        cur = f.astype(np.float32)
        try:
            (dx, dy), resp = cv2.phaseCorrelate(prev, cur, win)
        except Exception:
            dx, dy, resp = 0., 0., 0.
        path.append((dx, dy) if resp > .05 else (0., 0.))
        prev = cur
    p = np.array(path, np.float32)
    if len(p) < 3:
        return 0.
    smooth = np.stack([np.convolve(p[:, i], np.ones(3) / 3, mode="same") for i in (0, 1)], axis=1)
    jit = np.linalg.norm(p - smooth, axis=1)
    return float(np.mean(jit[1:-1])) if len(jit) > 2 else float(np.mean(jit))


def faces_x(face_data, info, a, b):
    """Tâm ngang (0..1, theo hình gốc) của các khuôn mặt SmartCut tìm thấy trong [a, b]; None nếu không có.
    face_data: kết quả faces.analyze_faces (hộp chuẩn hóa theo hình đã cắt viền đen); info: dict(W, H, crop)."""
    if not face_data or not len(face_data.get("ft", [])):
        return None
    t = np.asarray(face_data["ft"], np.float32) * float(face_data.get("step", 2.))
    box = np.asarray(face_data["box"], np.float32)
    sel = (t >= a - .5) & (t <= b + .5)
    if not sel.any():
        return None
    bx = box[sel]
    cx = bx[:, 0] + bx[:, 2] / 2
    area = bx[:, 2] * bx[:, 3]
    x = float(np.average(cx, weights=area + 1e-6))
    crop = (info or {}).get("crop")
    W = float((info or {}).get("W") or 0)
    if crop and W:
        cw, _, cx0, _ = crop if len(crop) == 4 else (W, 0, 0, 0)
        x = (cx0 + x * cw) / W
    return x


def look_score(frames, clip_model=None):
    """Điểm «đẹp» 0..1 bằng CLIP (so với mô tả cảnh đẹp / cảnh xấu); None nếu chưa có mô hình."""
    if clip_model is None or not len(frames):
        return None
    try:
        f = frames[len(frames) // 2]
        rgb = np.repeat(f[:, :, None], 3, axis=2)
        return float(clip_model(rgb))
    except Exception:
        return None
