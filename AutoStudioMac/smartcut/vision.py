# -*- coding: utf-8 -*-
"""Hieu NOI DUNG HINH ANH: so cau review voi tung doan video bang CLIP (fastembed, ONNX; khong can PyTorch).
- Lan dau tai 2 mo hinh CLIP ViT-B/32 (anh + chu, tong khoang 600MB) vao SmartCutData/models.
- Loi review duoc dich sang tieng Anh bang Whisper (task=translate) vi ban CLIP nay hieu tieng Anh.
- Cu moi STEP giay lay 1 khung hinh cua moi video -> vec dac trung; moi doan video = trung binh cac khung cua no.
Khong co thu vien / mo hinh / khong tai duoc -> make_clip() tra ve None, tool van chay (chi mat tinh nang nay)."""
import os, re, math, hashlib, subprocess
import numpy as np
from . import core

DATA = os.path.join(os.path.expanduser("~"), "SmartCutData")
CDIR = os.path.join(DATA, "cache")
STEP = 2.0                  # giay giua 2 khung lay mau
SIZE = 224                  # canh ngan cua khung dua vao CLIP
IMG_MODEL = "Qdrant/clip-ViT-B-32-vision"
TXT_MODEL = "Qdrant/clip-ViT-B-32-text"
LAST_ERR = [""]


def lib_ok():
    try:
        import fastembed  # noqa
        from PIL import Image  # noqa
        return True
    except Exception:
        return False


DEVICE = [""]               # thiet bi CLIP DANG dung that: 'GPU (CUDA)' | 'GPU (DirectML)' | 'CPU' ('' = chua nap)
GPU_WHY = [""]              # vi sao CLIP chay CPU (de hien tren giao dien)


def gpu_providers():
    """(providers cho onnxruntime, ten thiet bi). CUDA neu co ban onnxruntime-gpu + thu vien CUDA, roi DirectML (onnxruntime-directml: moi card DX12 NVIDIA / AMD / Intel,
    khong can CUDA), khong thi (None, 'CPU'). Dat AS_ONNX_GPU=0 de ep CPU."""
    if os.environ.get("AS_ONNX_GPU", "") == "0":
        GPU_WHY[0] = "đã tắt (AS_ONNX_GPU=0)"
        return None, "CPU"
    try:
        import onnxruntime as ort
        av = set(ort.get_available_providers())
    except Exception:
        GPU_WHY[0] = "thiếu onnxruntime"
        return None, "CPU"
    try:
        from . import asr
        cuda_ok = bool(asr.cuda_libs_ok())
    except Exception:
        cuda_ok = False
    if "CUDAExecutionProvider" in av and cuda_ok:
        return ["CUDAExecutionProvider", "CPUExecutionProvider"], "GPU (CUDA)"
    if "DmlExecutionProvider" in av:
        return ["DmlExecutionProvider", "CPUExecutionProvider"], "GPU (DirectML)"
    GPU_WHY[0] = "bản onnxruntime đang cài chỉ có CPU — chạy lại build.bat (nó sẽ cài onnxruntime-directml)"
    return None, "CPU"


def device_now():
    """'GPU (…)' / 'CPU' cua mo hinh CLIP da nap; chua nap thi doan theo thu vien dang cai."""
    return DEVICE[0] or gpu_providers()[1]


class Clip:
    """Hai thap CLIP: texts() va images() deu tra ve vec 512 chieu da chuan hoa (do giong = tich vo huong)."""
    def __init__(self, log=lambda t: None, gpu=True):
        try:
            import ortfix                               # ORT co GPU: cho nao khong truyen providers thi mac dinh CPU (CLIP ben duoi tu truyen)
            ortfix.install()
        except Exception:
            pass
        from fastembed import ImageEmbedding, TextEmbedding
        cache = os.path.join(DATA, "models")
        os.makedirs(cache, exist_ok=True)
        prov, name = gpu_providers() if gpu else (None, "CPU")
        log("Đang chuẩn bị mô hình hiểu hình ảnh (CLIP; lần đầu tải khoảng 600MB, các lần sau dùng lại)…")
        kw = {"providers": prov} if prov else {}
        self.txt = TextEmbedding(TXT_MODEL, cache_dir=cache, **kw)
        self.img = ImageEmbedding(IMG_MODEL, cache_dir=cache, **kw)
        self.device = name

    @staticmethod
    def _norm(a):
        a = np.asarray(a, np.float32).reshape(len(a), -1)
        return a / np.maximum(np.linalg.norm(a, axis=1, keepdims=True), 1e-6)

    def texts(self, texts):
        if not len(texts):
            return np.zeros((0, 512), np.float32)
        return self._norm(list(self.txt.embed([t if t.strip() else "." for t in texts])))

    def images(self, arrays):
        """arrays: danh sach anh RGB uint8 (H,W,3)."""
        if not len(arrays):
            return np.zeros((0, 512), np.float32)
        from PIL import Image
        return self._norm(list(self.img.embed([Image.fromarray(a) for a in arrays], batch_size=32)))


def model_ready():
    """Da tai mo hinh CLIP chua (dau hieu: file danh dau ghi sau lan chay thu thanh cong)."""
    return os.path.exists(os.path.join(DATA, "models", ".ok_clip"))


def make_clip(log=lambda t: None):
    """Tra ve Clip hoac None (ly do o LAST_ERR[0])."""
    LAST_ERR[0] = ""
    try:
        if not lib_ok():
            raise RuntimeError("thiếu thư viện fastembed/Pillow (chạy lại build.bat, cần internet)")
        def warm(gpu):
            c = Clip(log, gpu)
            c.images([np.zeros((SIZE, SIZE, 3), np.uint8)])         # chay thu 1 lan de loi (neu co) lo ra ngay tu dau, khong phai doi den luc quet video
            c.texts(["a photo"])
            return c
        try:
            try:
                c = warm(True)
            except Exception as e:
                if gpu_providers()[0] is None:
                    raise
                GPU_WHY[0] = "GPU báo lỗi (%s) → chạy CPU" % str(e)[:120]
                log("⚠ Hiểu hình ảnh: GPU không chạy được (%s) → chuyển CPU, sẽ chậm hơn." % str(e)[:160])
                c = warm(False)
            DEVICE[0] = c.device
            log("Hiểu hình ảnh chạy bằng %s." % c.device)
        except Exception as e:
            raise RuntimeError("mô hình không chạy được: %s" % str(e)[:200])
        try:
            open(os.path.join(DATA, "models", ".ok_clip"), "w").write("1")
        except Exception:
            pass
        return c
    except Exception as e:
        LAST_ERR[0] = str(e)[:400]
        return None


# ------------------------------------------------------------------ quet video
def _key(path):
    return hashlib.md5(("%s|%d|%d|c1" % (path, os.path.getsize(path), int(os.path.getmtime(path)))).encode()).hexdigest()[:16]


def _frame_size(info):
    c = info.get("crop")
    W, H = (c[0], c[1]) if c else (info.get("W") or 1280, info.get("H") or 720)
    W, H = max(W, 2), max(H, 2)
    if W >= H:
        return max(32, int(round(W * SIZE / H / 2)) * 2), SIZE
    return SIZE, max(32, int(round(H * SIZE / W / 2)) * 2)


def spec(info):
    """(bo loc sau crop, dinh dang diem anh) cua buoc hieu hinh anh (CLIP)."""
    sw, sh = _frame_size(info or {})
    return "fps=1/%g,scale=%d:%d:flags=bicubic" % (STEP, sw, sh), "rgb24"


def sample_video(path, dur, info, clip, progress=lambda f: None, cancel=lambda: False):
    """Cu moi STEP giay 1 khung -> dict(step, E[n,512] float16). Luu cache canh file phan tich."""
    cf = os.path.join(CDIR, _key(path) + "_clip.npz")
    try:
        z = np.load(cf)
        return dict(step=float(z["step"]), E=z["E"])
    except Exception:
        pass
    ep = core.STOP_EPOCH[0]
    sw, sh = _frame_size(info or {})
    fsz = sw * sh * 3

    def attempt(hw):
        cmd = [core.ffmpeg(), "-v", "error"] + core.hw_args(hw) + ["-i", path, "-an", "-sn", "-vf", core._crop_vf(info or {}) + spec(info)[0],
                                                                    "-pix_fmt", spec(info)[1], "-f", "rawvideo", "-"]
        pr = core.open_stream(cmd, "vis")
        out, batch, k = [], [], 0
        while True:
            buf = pr.stdout.read(fsz)
            if len(buf) < fsz:
                break
            batch.append(np.frombuffer(buf, np.uint8).reshape(sh, sw, 3).copy())
            k += 1
            if len(batch) >= 32:
                out.append(clip.images(batch))
                batch = []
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
        if batch:
            out.append(clip.images(batch))
        return out

    out = core.with_hw(attempt)
    E = np.concatenate(out, axis=0) if out else np.zeros((0, 512), np.float32)
    res = dict(step=STEP, E=E.astype(np.float16))
    try:
        os.makedirs(CDIR, exist_ok=True)
        np.savez_compressed(cf, step=res["step"], E=res["E"])
    except Exception:
        pass
    progress(1.0)
    return res


def window_vectors(wins, vis, dim=512):
    """Vec dac trung cua tung cua so = trung binh cac khung lay mau nam trong cua so (chuan hoa). Khong co khung -> vec 0."""
    E = vis["E"].astype(np.float32)
    step = float(vis["step"]) or STEP
    n = len(E)
    out = np.zeros((len(wins), E.shape[1] if n else dim), np.float32)
    if not n:
        return out
    for i, w in enumerate(wins):
        a = min(n - 1, max(0, int(math.floor(w["start"] / step))))
        b = min(n - 1, max(a, int(math.floor(w["end"] / step))))
        v = E[a:b + 1].mean(axis=0)
        nr = float(np.linalg.norm(v))
        if nr > 0:
            out[i] = v / nr
    return out


def english_units(segs):
    """Chia moi doan dich (thuong dai 20-30 giay) thanh tung ve cau, uoc luong moc thoi gian theo so ky tu."""
    units = []
    for a, b, t in segs:
        parts = [p.strip() for p in re.split(r"(?<=[.!?;,])\s+", str(t).strip()) if p.strip()]
        total = float(sum(len(p) for p in parts))
        x = float(a)
        for p in parts:
            d = (float(b) - float(a)) * len(p) / total
            units.append((x, x + d, p))
            x += d
    return units


def attach_english(sents, segs):
    """Gan loi tieng Anh (s['en']) cho TUNG cau / cum loi: lay cac ve dich trung thoi gian voi cau do.
    (Truoc 2.6.45 moi doan dich chi gan cho 1 cau nen cat theo nhip loi chi ~12% cau duoc so voi hinh.)"""
    units = english_units(segs)
    end = max([u[1] for u in units] or [0.0])
    for i, s in enumerate(sents):
        t0 = float(s["t0"])
        t1 = max(float(s["t1"]), end) if i == len(sents) - 1 else float(s["t1"])
        over = [(min(t1, u1) - max(t0, u0), u1 - u0, k) for k, (u0, u1, _) in enumerate(units) if min(t1, u1) - max(t0, u0) > 0.05]
        keep = [k for ov, ul, k in over if ov >= 0.35 * min(ul, t1 - t0)]
        if not keep and over:
            keep = [max(over)[2]]
        s["en"] = " ".join(units[k][2] for k in sorted(keep))
    return sum(1 for s in sents if s["en"])
