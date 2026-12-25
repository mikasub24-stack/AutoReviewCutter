# -*- coding: utf-8 -*-
"""«Bám theo vật» (kieu CapCut «Theo dõi»): chu / nhan dan / che mo chay theo mot vat trong video.

Khung hinh lay tu CHINH chuoi loc cua ban xuat (nen cat khung, thu phong, lat, toc do... deu dung cho), thu nho, den trang.
Vat duoc bam bang luong quang Lucas-Kanade (lay trung vi, kiem tra chieu nguoc) va so khop mau voi khung goc de sua troi / tim lai.
Ket qua la cac diem khung hinh chinh x, y cua lop nen xem truoc va xuat video khong can xu ly gi them."""
import subprocess
import tempfile
from pathlib import Path

import edit_keyframes as KF
import edit_render as core

WIDTH = 480
FPS = 15
REACH = 60.0            # moi lan bam toi da bay nhieu giay ve moi phia cua vach phat


def read_frames(ff, p, a, b, cancel=None, progress=None):
    """Khung xam (numpy uint8) cua hang Video trong [a, b) giay, khoang FPS khung / giay, rong WIDTH -> (cac khung, giay tinh tu a).
    Doc du nhip khung cua du an roi bo bot o day: de ffmpeg tu ha nhip (-r) thi may khung dau bi lech thoi gian."""
    import numpy as np
    w, h = core.SIZES[p["size"]]
    tw, th = WIDTH, max(2, int(round(WIDTH * h / w / 2)) * 2)
    q = dict(p, audio=[], layers=[], dec_threads=1)
    fps = float(p.get("fps") or 30)
    out, times = [], []
    with tempfile.TemporaryDirectory(prefix="autostudio_bam_") as folder:
        cmd = core.build(ff, q, Path(folder), "cpu", Path(folder) / "x.mp4", None, part="video", window=(a, b))
        total = max(1, int(round((b - a) * fps)))
        cmd = cmd[:cmd.index("-an")] + ["-an", "-r", "%g" % fps, "-s", "%dx%d" % (tw, th), "-frames:v", str(total), "-pix_fmt", "gray", "-f", "rawvideo", "-"]
        with open(Path(folder) / "log.txt", "w+b") as log:
            proc = subprocess.Popen([str(x) for x in cmd], cwd=folder, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=log, creationflags=core.NOWIN)
            try:
                k = 0
                while True:
                    if cancel is not None and cancel.is_set():
                        raise InterruptedError("Đã dừng bám theo vật.")
                    buf = proc.stdout.read(tw * th)
                    if len(buf) < tw * th:
                        break
                    if k >= round(len(out) * fps / FPS):
                        out.append(np.frombuffer(buf, np.uint8).reshape(th, tw))
                        times.append(k / fps)
                    k += 1
                    if progress and k % 30 == 0:
                        progress(min(.6, .6 * k / total))
                proc.wait()
            finally:
                if proc.poll() is None:
                    proc.kill()
                    proc.wait()
                proc.stdout.close()
            if not out:
                log.seek(0)
                raise ValueError((log.read().decode("utf-8", "replace").strip().splitlines() or ["Không đọc được hình để bám."])[-1][:200])
    return out, times


def _features(frame, cx, cy, bw, bh):
    """Diem de bam ben trong khung: goc noi bat, thieu thi rai luoi."""
    import cv2
    import numpy as np
    h, w = frame.shape
    x0, y0 = max(0, int(cx - bw / 2)), max(0, int(cy - bh / 2))
    x1, y1 = min(w, int(cx + bw / 2) + 1), min(h, int(cy + bh / 2) + 1)
    if x1 - x0 < 4 or y1 - y0 < 4:
        return None
    mask = np.zeros_like(frame)
    mask[y0:y1, x0:x1] = 255
    pts = cv2.goodFeaturesToTrack(frame, 60, .01, 3, mask=mask)
    gx, gy = np.meshgrid(np.linspace(x0 + 1, x1 - 2, 6), np.linspace(y0 + 1, y1 - 2, 6))
    grid = np.stack([gx.ravel(), gy.ravel()], 1).astype(np.float32).reshape(-1, 1, 2)
    return grid if pts is None else np.concatenate([pts.astype(np.float32), grid]) if len(pts) < 12 else pts.astype(np.float32)


def _match(frame, template, cx, cy, scale, reach):
    """So khop mau quanh (cx, cy) trong pham vi `reach` diem anh -> (diem so, x, y) hoac None."""
    import cv2
    th, tw = template.shape
    nw, nh = max(8, int(round(tw * scale))), max(8, int(round(th * scale)))
    h, w = frame.shape
    x0, y0 = max(0, int(cx - nw / 2 - reach)), max(0, int(cy - nh / 2 - reach))
    x1, y1 = min(w, int(cx + nw / 2 + reach) + 1), min(h, int(cy + nh / 2 + reach) + 1)
    if x1 - x0 <= nw or y1 - y0 <= nh:
        return None
    t = template if (nw, nh) == (tw, th) else cv2.resize(template, (nw, nh), interpolation=cv2.INTER_AREA if scale < 1 else cv2.INTER_LINEAR)
    res = cv2.matchTemplate(frame[y0:y1, x0:x1], t, cv2.TM_CCOEFF_NORMED)
    _, score, _, loc = cv2.minMaxLoc(res)
    if not (score == score and score <= 1.001):          # vung phang (mot mau) cho NaN / inf
        return None
    return score, x0 + loc[0] + nw / 2.0, y0 + loc[1] + nh / 2.0


class _Look:
    """Mot «mau nhin» cua vat: anh cat ra, do lech tam (khi mep khung cat mat) va ti le co luc cat."""

    def __init__(self, frame, cx, cy, bw, bh, scale):
        w, h = bw * scale, bh * scale
        x0, y0 = max(0, int(round(cx - w / 2))), max(0, int(round(cy - h / 2)))
        self.image = frame[y0:y0 + max(8, int(round(h))), x0:x0 + max(8, int(round(w)))].copy()
        self.dx, self.dy = x0 + self.image.shape[1] / 2.0 - cx, y0 + self.image.shape[0] / 2.0 - cy
        self.scale = scale

    def find(self, frame, cx, cy, scale, reach):
        """-> (diem so, tam x, tam y) cua vat quanh (cx, cy), hoac None."""
        if min(self.image.shape) < 8:
            return None
        r = scale / self.scale
        found = _match(frame, self.image, cx + self.dx * r, cy + self.dy * r, r, reach)
        return None if found is None else (found[0], found[1] - self.dx * r, found[2] - self.dy * r)


def follow(frames, box, cancel=None):
    """box = (cx, cy, rong, cao) theo diem anh tren khung dau. Tra ve [(cx, cy, ti le co, con thay vat)] cho moi khung."""
    import cv2
    import numpy as np
    cx, cy, bw, bh = (float(v) for v in box)
    scale = 1.0
    origin = _Look(frames[0], cx, cy, bw, bh, 1.0)        # vat luc nguoi dung khoanh
    recent, age = origin, 0                               # vat gan day (xoay, doi sang... thi mau goc khong con giong)
    vx = vy = 0.0
    lost = 0
    out = [(cx, cy, 1.0, True)]
    lk = dict(winSize=(21, 21), maxLevel=3)
    prev = frames[0]
    for frame in frames[1:]:
        if cancel is not None and cancel.is_set():
            raise InterruptedError("Đã dừng bám theo vật.")
        h, w = frame.shape
        nx, ny, ns, ok = cx, cy, scale, False
        pts = _features(prev, cx, cy, bw * scale, bh * scale) if not lost else None
        if pts is not None:
            nxt, st, _ = cv2.calcOpticalFlowPyrLK(prev, frame, pts, None, **lk)
            back, st2, _ = cv2.calcOpticalFlowPyrLK(frame, prev, nxt, None, **lk)
            err = np.linalg.norm((pts - back).reshape(-1, 2), axis=1)
            good = (st.ravel() == 1) & (st2.ravel() == 1) & (err < 1.5) & (err <= np.median(err) + .3)
            if good.sum() >= 4:
                a, b = pts.reshape(-1, 2)[good], nxt.reshape(-1, 2)[good]
                dx, dy = np.median(b - a, axis=0)
                i, j = np.triu_indices(len(a), 1)
                da, db = np.linalg.norm(a[i] - a[j], axis=1), np.linalg.norm(b[i] - b[j], axis=1)
                far = da > 4
                grow = float(np.median(db[far] / da[far])) if far.any() else 1.0
                nx, ny, ns, ok = cx + float(dx), cy + float(dy), min(3.0, max(.35, scale * min(1.08, max(.93, grow)))), True
        if ok:                                            # cho do con giong vat khong? (bi che thi diem anh dinh vao vat chan)
            seen = [f for f in (origin.find(frame, nx, ny, ns, 6), recent.find(frame, nx, ny, ns, 6)) if f]
            best = max(seen, default=None)
            if best is None or best[0] < .55:
                ok = False
            elif best[0] > .75:
                nx, ny = nx * .6 + best[1] * .4, ny * .6 + best[2] * .4          # keo ve dung vat: luong quang troi dan
        if not ok:                                        # mat dau: troi theo da cu, tim quanh do (cang lau tim cang rong)
            px, py, ns = cx + vx, cy + vy, scale
            reach = min(.5 * w, max(bw, bh) * scale * .8 + 5 * lost)
            seen = [f for f in (origin.find(frame, px, py, ns, reach), recent.find(frame, px, py, ns, reach)) if f]
            best = max(seen, default=None)
            if best is not None and best[0] > .66:
                nx, ny, ok = best[1], best[2], True
            else:
                nx, ny = px, py
                if lost % 8 == 7:                         # mat lau: thinh thoang quet ca khung, phai that giong moi nhan
                    for size in (scale, 1.0):             # co luc mat dau, va co luc khoanh (vat quay lai tu dau canh)
                        far = origin.find(frame, w / 2.0, h / 2.0, size, max(w, h))
                        if far is not None and far[0] > .8:
                            nx, ny, ns, ok = far[1], far[2], size, True
                            vx = vy = 0.0
                            break
        if ok:
            if not lost:                                  # vua tim lai duoc (co the nhay xa) thi khong tinh da
                vx, vy = vx * .7 + (nx - cx) * .3, vy * .7 + (ny - cy) * .3
            lost = 0
        else:
            lost += 1
            vx, vy = vx * .93, vy * .93
        if not (0 <= nx < w and 0 <= ny < h):             # vat ra khoi hinh: dung o mep, cho vat quay lai
            nx, ny = min(w - 1.0, max(0.0, nx)), min(h - 1.0, max(0.0, ny))
            vx = vy = 0.0
            if ok:
                lost, ok = lost + 1, False
        cx, cy, scale = nx, ny, ns
        age += 1
        if ok and age >= 3:                               # chi chup lai khi con giong: bi che dan thi diem tut nhanh nen khong chup vat chan
            score = origin.find(frame, cx, cy, scale, 3)
            near = recent.find(frame, cx, cy, scale, 3)
            if (score and score[0] > .8) or (near and near[0] > .8):
                recent, age = _Look(frame, cx, cy, bw, bh, scale), 0
        out.append((cx, cy, scale, ok))
        prev = frame
    return out


def track(ff, p, t_ref, a, b, box, cancel=None, progress=None):
    """box = (tam x, tam y, rong, cao) theo ti le khung, tai giay t_ref (a <= t_ref < b). -> [(giay, x, y, con thay)] khoang moi 1/FPS giay."""
    a = max(a, t_ref - REACH)
    b = min(b, t_ref + REACH)
    fps = float(p.get("fps") or 30)
    a = t_ref - int(round(max(0.0, t_ref - a) * fps)) / fps                      # t_ref nam dung tren mot khung cua du an
    frames, times = read_frames(ff, p, a, b, cancel, progress)
    k = min(range(len(frames)), key=lambda i: abs(a + times[i] - t_ref))
    th, tw = frames[0].shape
    px = (box[0] * tw, box[1] * th, max(10.0, box[2] * tw), max(10.0, box[3] * th))
    ahead = follow(frames[k:], px, cancel)
    if progress:
        progress(.85)
    behind = follow(frames[k::-1], px, cancel)
    path = behind[::-1][:-1] + ahead
    return [(a + t, x / tw, y / th, ok) for t, (x, y, _s, ok) in zip(times, path)]


def _smooth(values, half=2):
    n = len(values)
    out = []
    for i in range(n):
        r = min(half, i, n - 1 - i)                       # o hai dau thu hep cua so: khong keo diem dau / cuoi vao trong
        out.append(sum(values[i - r:i + r + 1]) / (2 * r + 1))
    return out


def simplify(points, eps):
    """Ramer-Douglas-Peucker theo thoi gian: bo diem nam (gan) tren duong thang noi hai diem giu lai. points = [(t, x, y)]."""
    keep = {0, len(points) - 1}
    stack = [(0, len(points) - 1)]
    while stack:
        i, j = stack.pop()
        ti, xi, yi = points[i]
        tj, xj, yj = points[j]
        worst, at = 0.0, None
        for k in range(i + 1, j):
            t, x, y = points[k]
            u = (t - ti) / max(1e-6, tj - ti)
            d = max(abs(x - (xi + (xj - xi) * u)), abs(y - (yi + (yj - yi) * u)))
            if d > worst:
                worst, at = d, k
        if at is not None and worst > eps:
            keep.add(at)
            stack.extend(((i, at), (at, j)))
    return [points[i] for i in sorted(keep)]


def layer_points(path, t_ref, start, end, x, y, limit=60):
    """Duong di cua vat -> diem (giay tinh tu dau lop, x, y) cua lop: lop giu nguyen do lech so voi vat nhu luc dat o t_ref."""
    part = [v for v in path if start - .5 / FPS <= v[0] <= end + .5 / FPS]
    if not part:
        raise ValueError("Lớp không nằm trên đoạn đã bám.")
    xs, ys = _smooth([v[1] for v in part]), _smooth([v[2] for v in part])
    k = min(range(len(part)), key=lambda i: abs(part[i][0] - t_ref))
    ox, oy = x - xs[k], y - ys[k]
    pts = [(min(max(0.0, part[i][0] - start), max(0.0, end - start)), min(1.3, max(-.3, xs[i] + ox)), min(1.3, max(-.3, ys[i] + oy))) for i in range(len(part))]
    eps = .004
    out = simplify(pts, eps)
    while len(out) > limit:
        eps *= 1.4
        out = simplify(pts, eps)
    return out


def apply(o, pts, offset=(0.0, 0.0)):
    """Ghi duong di vao khung hinh chinh x, y cua lop (giu cac diem do mo / xoay / am luong da co).
    offset = lop lech vat bao nhieu (nho lai de lan bam lai sau giu dung cho)."""
    lo, hi = pts[0][0] - KF.NEAR, pts[-1][0] + KF.NEAR
    keep = []
    for q in KF.points(o):
        if lo <= q["t"] <= hi:
            q = {k: v for k, v in q.items() if k not in ("x", "y")}
        if len(q) > 1:
            keep.append(q)
    o["kf"] = keep
    for t, x, y in pts:
        KF.set_key(o, t, {"x": x, "y": y})
    o["track"] = {"dx": float(offset[0]), "dy": float(offset[1])}
    return len(pts)


def move(o, dx, dy):
    """Keo lop dang bam: doi khoang cach toi vat, ca duong di doi theo (kieu CapCut)."""
    for q in o.get("kf") or []:
        if "x" in q:
            q["x"] = float(q["x"]) + dx
        if "y" in q:
            q["y"] = float(q["y"]) + dy
    tr = o.get("track") or {}
    o["track"] = {"dx": float(tr.get("dx", 0)) + dx, "dy": float(tr.get("dy", 0)) + dy}


def clear(o):
    """«Bỏ bám»: bo moi diem vi tri, giu cac diem khac."""
    o.pop("track", None)
    keep = [{k: v for k, v in q.items() if k not in ("x", "y")} for q in KF.points(o)]
    keep = [q for q in keep if len(q) > 1]
    if keep:
        o["kf"] = keep
    else:
        o.pop("kf", None)
