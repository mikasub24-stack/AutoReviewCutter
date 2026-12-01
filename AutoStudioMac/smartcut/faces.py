# -*- coding: utf-8 -*-
"""Nhan dien khuon mat de biet AI la NHAN VAT CHINH (xuat hien nhieu nhat qua cac video) va uu tien canh co ho.
Dung YuNet (tim mat) + SFace (nhan dang) cua OpenCV: 2 file ONNX nho (~0.2MB + ~37MB), tai MOT LAN vao SmartCutData/models/faces
(hoac tu tay bo 2 file vao thu muc do). Khong co mo hinh / OpenCV cu -> make_backend() tra ve None; cac phan con lai cua tool van chay."""
import os, threading, hashlib, json, subprocess, shutil, urllib.request
import numpy as np
from . import core

DATA = os.path.join(os.path.expanduser("~"), "SmartCutData")
MDIR = os.path.join(DATA, "models", "faces")
CDIR = os.path.join(DATA, "cache")
STEP = 2.0                  # giay giua 2 khung lay mau
MAXDIM = 768                # canh dai nhat cua khung dua vao bo nhan dien
MIN_FACE_PX = 34            # khuon mat nho hon (tren khung MAXDIM) khong du ro de nhan dang
MIN_SCORE = 0.75
LAST_ERR = [""]

SPECS = {
    "det": dict(file="face_detection_yunet_2023mar.onnx", min=60_000,
                hf=("opencv/face_detection_yunet", "face_detection_yunet_2023mar.onnx"),
                urls=["https://github.com/opencv/opencv_zoo/raw/main/models/face_detection_yunet/face_detection_yunet_2023mar.onnx"]),
    "rec": dict(file="face_recognition_sface_2021dec.onnx", min=10_000_000,
                hf=("opencv/face_recognition_sface", "face_recognition_sface_2021dec.onnx"),
                urls=["https://github.com/opencv/opencv_zoo/raw/main/models/face_recognition_sface/face_recognition_sface_2021dec.onnx"]),
}


def _valid(path, mn):
    try:
        if not os.path.isfile(path) or os.path.getsize(path) < mn:
            return False
        with open(path, "rb") as f:
            return f.read(15) != b"version https:/"            # file con tro Git-LFS (chi vai tram byte) thi khong dung duoc
    except OSError:
        return False


def models_ready():
    return all(_valid(os.path.join(MDIR, s["file"]), s["min"]) for s in SPECS.values())


def _download(kind, log):
    s = SPECS[kind]
    dst = os.path.join(MDIR, s["file"])
    if _valid(dst, s["min"]):
        return dst
    os.makedirs(MDIR, exist_ok=True)
    errs = []
    try:                                                          # cach 1: huggingface_hub (cung noi tai mo hinh nghe giong / hieu y)
        from huggingface_hub import hf_hub_download
        p = hf_hub_download(repo_id=s["hf"][0], filename=s["hf"][1], local_dir=MDIR)
        if _valid(p, s["min"]):
            if os.path.abspath(p) != os.path.abspath(dst):
                shutil.copyfile(p, dst)
            return dst
        errs.append("HF: tep tai ve khong hop le")
    except Exception as e:
        errs.append("HF: %s" % str(e)[:100])
    for u in s["urls"]:                                           # cach 2: GitHub
        try:
            req = urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0 SmartCut"})
            tmp = dst + ".part"
            with urllib.request.urlopen(req, timeout=60) as r, open(tmp, "wb") as f:
                shutil.copyfileobj(r, f, 1 << 20)
            if _valid(tmp, s["min"]):
                os.replace(tmp, dst)
                return dst
            errs.append("GitHub: tep tai ve khong hop le")
        except Exception as e:
            errs.append("GitHub: %s" % str(e)[:100])
        try:
            os.remove(dst + ".part")
        except OSError:
            pass
    raise RuntimeError("Không tải được mô hình khuôn mặt '%s' (%s). Có thể tự tải 2 file %s rồi bỏ vào thư mục %s" % (
        s["file"], "; ".join(errs), " và ".join(x["file"] for x in SPECS.values()), MDIR))


_BE_LOCK = threading.Lock()          # bo nhan dien khuon mat OpenCV dung chung: moi lan chi 1 luong goi


class Backend:
    """YuNet + SFace. faces(bgr) -> [dict(box=(x,y,w,h) pixel, score, feat=None | vector 128 chieu da chuan hoa)]"""
    def __init__(self, det_path, rec_path):
        import cv2
        self.cv2 = cv2
        self.det = cv2.FaceDetectorYN.create(det_path, "", (320, 320), 0.7, 0.3, 3000)
        self.rec = cv2.FaceRecognizerSF.create(rec_path, "")
        self.size = None

    def faces(self, bgr):
        h, w = bgr.shape[:2]
        if self.size != (w, h):
            self.det.setInputSize((w, h))
            self.size = (w, h)
        _, rows = self.det.detect(bgr)
        out = []
        if rows is None:
            return out
        for r in rows:
            x, y, fw, fh = [float(v) for v in r[:4]]
            sc = float(r[14])
            feat = None
            if fw >= MIN_FACE_PX and sc >= MIN_SCORE:
                try:
                    f = np.asarray(self.rec.feature(self.rec.alignCrop(bgr, r))).reshape(-1).astype(np.float32)
                    n = float(np.linalg.norm(f))
                    feat = f / n if n > 0 else None
                except Exception:
                    feat = None
            out.append(dict(box=(x, y, fw, fh), score=sc, feat=feat))
        return out


def make_backend(log=lambda t: None):
    """Tra ve Backend hoac None (ly do o LAST_ERR[0])."""
    LAST_ERR[0] = ""
    try:
        import cv2
        if not (hasattr(cv2, "FaceDetectorYN") and hasattr(cv2, "FaceRecognizerSF")):
            raise RuntimeError("OpenCV quá cũ, không có bộ nhận diện khuôn mặt (cần 4.5.4 trở lên)")
        if not models_ready():
            log("Đang tải mô hình nhận diện khuôn mặt (một lần, khoảng 40MB)…")
        det = _download("det", log)
        rec = _download("rec", log)
        return Backend(det, rec)
    except Exception as e:
        LAST_ERR[0] = str(e)[:400]
        return None


# ------------------------------------------------------------------ quet video
def _key(path):
    return hashlib.md5(("%s|%d|%d|f1" % (path, os.path.getsize(path), int(os.path.getmtime(path)))).encode()).hexdigest()[:16]


def _frame_size(info):
    c = info.get("crop")
    W, H = (c[0], c[1]) if c else (info.get("W") or 1280, info.get("H") or 720)
    sc = float(MAXDIM) / max(W, H)
    return max(32, int(round(W * sc / 2)) * 2), max(32, int(round(H * sc / 2)) * 2)


def spec(info):
    """(bo loc sau crop, dinh dang diem anh) cua buoc nhan dien khuon mat."""
    sw, sh = _frame_size(info)
    return "fps=1/%g,scale=%d:%d" % (STEP, sw, sh), "bgr24"


def analyze_faces(path, dur, info, backend, progress=lambda f: None, cancel=lambda: False):
    """Cu moi STEP giay lay 1 khung, tim khuon mat + dac trung. Tra ve dict(step, nfr, ft[int], box[N,4 chuan hoa], sc[N], feat[N,128] (0 neu khong nhan dang duoc), hasf[bool]).
    Ket qua luu cache canh file phan tich."""
    cf = os.path.join(CDIR, _key(path) + "_faces.npz")
    try:
        z = np.load(cf)
        return dict(step=float(z["step"]), nfr=int(z["nfr"]), ft=z["ft"], box=z["box"], sc=z["sc"], feat=z["feat"].astype(np.float32), hasf=z["hasf"])
    except Exception:
        pass
    ep = core.STOP_EPOCH[0]
    sw, sh = _frame_size(info)
    fsz = sw * sh * 3

    def attempt(hw):
        cmd = [core.ffmpeg(), "-v", "error"] + core.hw_args(hw) + ["-i", path, "-an", "-sn", "-vf", core._crop_vf(info) + spec(info)[0],
                                                                    "-pix_fmt", spec(info)[1], "-f", "rawvideo", "-"]
        pr = core.open_stream(cmd, "face")
        ft, box, sc, feat, hasf = [], [], [], [], []
        k = 0
        while True:
            buf = pr.stdout.read(fsz)
            if len(buf) < fsz:
                break
            img = np.frombuffer(buf, np.uint8).reshape(sh, sw, 3)
            try:
                with _BE_LOCK:
                    fs = backend.faces(img)
            except Exception:
                fs = []
            for f in fs:
                x, y, w, h = f["box"]
                ft.append(k)
                box.append((x / sw, y / sh, w / sw, h / sh))
                sc.append(f["score"])
                hasf.append(f["feat"] is not None)
                feat.append(f["feat"] if f["feat"] is not None else np.zeros(128, np.float32))
            k += 1
            if dur:
                progress(min(0.99, k * STEP / max(dur, 1.0)))
            if cancel():
                pr.kill()
                raise RuntimeError("Đã dừng")
        pr.wait()
        if core.STOP_EPOCH[0] != ep:
            raise RuntimeError("Đã dừng")
        if hw and (pr.returncode != 0 or not k):
            raise core.HwFail("ffmpeg giai ma GPU loi (ma %s, %d khung)" % (pr.returncode, k))
        return ft, box, sc, feat, hasf, k

    ft, box, sc, feat, hasf, k = core.with_hw(attempt)
    out = dict(step=STEP, nfr=k, ft=np.array(ft, np.int32), box=np.array(box, np.float32).reshape(-1, 4), sc=np.array(sc, np.float32),
               feat=np.array(feat, np.float32).reshape(-1, 128 if not feat else len(feat[0])), hasf=np.array(hasf, bool))
    try:
        os.makedirs(CDIR, exist_ok=True)
        np.savez_compressed(cf, step=out["step"], nfr=out["nfr"], ft=out["ft"], box=out["box"], sc=out["sc"], feat=out["feat"].astype(np.float16), hasf=out["hasf"])
    except Exception:
        pass
    progress(1.0)
    return out


# ------------------------------------------------------------------ gom nguoi
def _area(box):
    return box[:, 2] * box[:, 3] if len(box) else np.zeros(0, np.float32)


def cluster(fl, t_new=0.45, t_join=0.36, t_merge=0.52, min_n=3):
    """fl: danh sach ket qua analyze_faces (moi video mot phan tu, None neu khong co). Gom khuon mat theo nguoi.
    Tra ve dict(labels=[mang nhan moi video, -1 = khong nhan dang/qua it], clusters=[dict(id, n_frames, n_faces, area, vids, best=(video, frame, box), weight)])."""
    pool = []                                           # (video, index trong video)
    X = []
    for vi, f in enumerate(fl):
        if not f or not len(f["ft"]):
            continue
        for i in np.nonzero(f["hasf"])[0]:
            pool.append((vi, int(i)))
            X.append(f["feat"][i])
    labels = [(-np.ones(len(f["ft"]), int) if f else np.zeros(0, int)) for f in fl]
    if len(X) < min_n:
        return dict(labels=labels, clusters=[])
    X = np.array(X, np.float32)
    X /= np.maximum(np.linalg.norm(X, axis=1, keepdims=True), 1e-6)
    q = np.array([float(fl[vi]["sc"][i]) * float(np.sqrt(max(fl[vi]["box"][i][2] * fl[vi]["box"][i][3], 1e-6))) for vi, i in pool])
    order = np.argsort(-q)
    cents, cnt = [], []
    for j in order:                                      # luot 1: moi mat lay nguoi gan nhat (>= t_new) hoac lap nguoi moi; mat ro nhat dung truoc
        x = X[j]
        if cents:
            s = np.array(cents) @ x
            b = int(np.argmax(s))
            if s[b] >= t_new:
                c = cents[b] * cnt[b] + x
                cents[b] = c / max(np.linalg.norm(c), 1e-6)
                cnt[b] += 1
                continue
        cents.append(x.copy())
        cnt.append(1)
    for _ in range(2):                                   # luot 2: gan lai tat ca vao tam gan nhat (nguong long hon), tinh lai tam, gop cac tam rat giong
        C = np.array(cents)
        S = X @ C.T
        lab = np.argmax(S, axis=1)
        lab[S[np.arange(len(X)), lab] < t_join] = -1
        newc = []
        for k in range(len(C)):
            m = lab == k
            if m.any():
                c = X[m].sum(axis=0)
                newc.append(c / max(np.linalg.norm(c), 1e-6))
        cents = newc
        merged = True
        while merged and len(cents) > 1:
            merged = False
            C = np.array(cents)
            S = C @ C.T
            np.fill_diagonal(S, -1)
            a, b = np.unravel_index(int(np.argmax(S)), S.shape)
            if S[a, b] >= t_merge:
                c = cents[a] + cents[b]
                cents[a] = c / max(np.linalg.norm(c), 1e-6)
                del cents[b]
                merged = True
    C = np.array(cents)
    S = X @ C.T
    lab = np.argmax(S, axis=1)
    lab[S[np.arange(len(X)), lab] < t_join] = -1
    clusters = []
    for k in range(len(C)):
        idx = np.nonzero(lab == k)[0]
        if len(idx) < min_n:
            continue
        frames = {(pool[j][0], int(fl[pool[j][0]]["ft"][pool[j][1]])) for j in idx}
        ar = np.array([float(fl[pool[j][0]]["box"][pool[j][1]][2] * fl[pool[j][0]]["box"][pool[j][1]][3]) for j in idx])
        jb = int(idx[int(np.argmax(q[idx]))])
        vb, ib = pool[jb]
        prom = min(1.0, float(ar.mean()) / 0.012)
        clusters.append(dict(n_frames=len(frames), n_faces=int(len(idx)), area=float(ar.mean()), vids=sorted({pool[j][0] for j in idx}),
                             best=(vb, int(fl[vb]["ft"][ib]), [float(v) for v in fl[vb]["box"][ib]]), weight=len(frames) * (0.6 + 0.4 * prom), members=idx))
    clusters.sort(key=lambda c: -c["weight"])
    for cid, c in enumerate(clusters):
        c["id"] = cid
        for j in c.pop("members"):
            vi, i = pool[j]
            labels[vi][i] = cid
    return dict(labels=labels, clusters=clusters)


def default_main(clusters, max_n=3):
    """Nhan vat chinh mac dinh: nguoi xuat hien nhieu nhat, them 1-2 nguoi nua neu cung dang ke (>= 45% cua nguoi dau)."""
    if not clusters or clusters[0]["n_frames"] < 4:
        return []
    top = clusters[0]["weight"]
    return [c["id"] for c in clusters if c["weight"] >= 0.45 * top][:max_n]


def main_presence(fl, fc, main_ids):
    """-> moi video mot dict(step, m): m[k] in 0..1 la do ro cua nhan vat chinh o khung lay mau thu k."""
    out = []
    mids = set(main_ids or [])
    for vi, f in enumerate(fl):
        if not f or not mids:
            out.append(None)
            continue
        m = np.zeros(max(f["nfr"], 1), np.float32)
        lab = fc["labels"][vi]
        for i in range(len(f["ft"])):
            if lab[i] in mids:
                a = float(f["box"][i][2] * f["box"][i][3])
                m[f["ft"][i]] = max(m[f["ft"][i]], min(1.0, float(np.sqrt(a / 0.004))))
        out.append(dict(step=float(f["step"]), m=m))
    return out


def face_track(fl):
    """-> moi video mot dict(step, a) (hoac None): a[k] = dien tich khuon mat TO NHAT (bat ky ai, ti le ca khung) o khung lay mau thu k.
    Dung de nhan ra canh mat to / nguoi noi truoc camera (bo nhan dien YuNet manh hon bo co ban cua OpenCV)."""
    out = []
    for f in fl:
        if not f:
            out.append(None)
            continue
        a = np.zeros(max(int(f["nfr"]), 1), np.float32)
        ar = _area(f["box"]) if len(f["ft"]) else np.zeros(0, np.float32)
        for i in range(len(f["ft"])):
            if f["sc"][i] >= MIN_SCORE:
                k = int(f["ft"][i])
                if k < len(a):
                    a[k] = max(a[k], float(ar[i]))
        out.append(dict(step=float(f["step"]), a=a))
    return out


def make_thumbs(clusters, files, infos, dst_dir, size=110):
    """Anh khuon mat dai dien cho tung nguoi -> clusters[i]['thumb'] = duong dan PNG (hoac None)."""
    os.makedirs(dst_dir, exist_ok=True)
    try:
        import cv2
    except Exception:
        for c in clusters:
            c["thumb"] = None
        return
    for c in clusters:
        c["thumb"] = None
        try:
            vi, k, (bx, by, bw, bh) = c["best"]
            info = infos[vi] or {}
            sw, sh = _frame_size(info)
            cmd = [core.ffmpeg(), "-v", "error", "-ss", "%.2f" % (k * STEP), "-i", files[vi], "-frames:v", "1", "-an", "-sn",
                   "-vf", "%sscale=%d:%d" % (core._crop_vf(info), sw, sh), "-pix_fmt", "bgr24", "-f", "rawvideo", "-"]
            r = core.run(cmd)
            buf = r.stdout or b""
            if len(buf) < sw * sh * 3:
                continue
            img = np.frombuffer(buf[:sw * sh * 3], np.uint8).reshape(sh, sw, 3)
            cx, cy = (bx + bw / 2) * sw, (by + bh / 2) * sh
            half = max(bw * sw, bh * sh) * 0.85
            x0, x1 = int(max(0, cx - half)), int(min(sw, cx + half))
            y0, y1 = int(max(0, cy - half)), int(min(sh, cy + half))
            crop = img[y0:y1, x0:x1]
            if crop.size == 0:
                continue
            crop = cv2.resize(np.ascontiguousarray(crop), (size, size), interpolation=cv2.INTER_AREA)
            p = os.path.join(dst_dir, "face_%d.png" % c["id"])
            ok, enc = cv2.imencode(".png", crop)
            if ok:
                with open(p, "wb") as f:
                    f.write(enc.tobytes())
                c["thumb"] = p
        except Exception:
            c["thumb"] = None
