# -*- coding: utf-8 -*-
"""Nghe loi noi -> chu co moc thoi gian (faster-whisper, uu tien GPU), co cache."""
import os, re, sys, json, hashlib, shutil, threading
from . import core

DATA = os.path.join(os.path.expanduser("~"), "SmartCutData")
MODELS = os.path.join(DATA, "models")
_models = {}
_lock = threading.RLock()            # nap mo hinh / do GPU tu nhieu luong cung luc
STATE = {}                           # STATE["gpu_err"] = ly do GPU loi (da roi ve CPU); xoa bang reset_gpu() sau khi tai CUDA
NOTIFY = lambda t: None
CHUNK = 900.0           # giay: audio dai duoc nghe tung doan 15 phut (do ton RAM + luu tung doan: bam Dung roi chay lai khong mat phan da nghe)
_dll_done = set()
CUDA_NEED = ("cublas64_12.dll", "cudnn64_9.dll")


def _cands():
    """Cac thu muc co the chua DLL CUDA (cublas / cudnn)."""
    cands = [core.APP_DIR, os.path.join(core.APP_DIR, "_internal")]
    try:
        import appinfo
        cands.append(os.path.join(os.path.expanduser("~"), appinfo.DATA_DIR, "cuda"))      # tab 'Tai du lieu can thiet' dat DLL CUDA o day
    except Exception:
        pass
    for p in sys.path:
        if isinstance(p, str) and p:
            for sub in ("cublas", "cudnn", "cuda_runtime"):
                cands.append(os.path.join(p, "nvidia", sub, "bin"))
    return cands


def _dll_dirs():
    """Them thu muc chua DLL CUDA (cublas/cudnn) de GPU chay duoc."""
    if os.name != "nt":
        return
    for c in _cands():
        if c in _dll_done:
            continue
        if os.path.isdir(c):
            _dll_done.add(c)
            try:
                os.add_dll_directory(c)
            except Exception:
                pass
            os.environ["PATH"] = c + os.pathsep + os.environ.get("PATH", "")


def cuda_libs_ok():
    """Da co thu vien CUDA (cublas + cudnn) de nghe giong bang GPU. Linux / Mac: de ctranslate2 tu bao loi."""
    if os.name != "nt":
        return True
    return all(any(os.path.isfile(os.path.join(d, n)) for d in _cands()) for n in CUDA_NEED)


def has_nvidia():
    try:
        from datahub import packs
        if packs.has_nvidia():
            return True
    except Exception:
        pass
    return bool(shutil.which("nvidia-smi"))


_gc = [0.0, 0]


def gpu_count():
    """So card CUDA ctranslate2 thay (nho 20 giay: giao dien hoi moi 3 giay)."""
    import time as _t
    if _t.time() - _gc[0] < 20:
        return _gc[1]
    n = 0
    try:
        _dll_dirs()
        import ctranslate2
        n = int(ctranslate2.get_cuda_device_count())
    except Exception:
        n = 0
    _gc[0], _gc[1] = _t.time(), n
    return n


def gpu_short():
    """Cau ngan cho dong trang thai: ('gpu'|'need_cuda'|'gpu_err'|'cpu', chu)."""
    st, _ = gpu_info()
    if st == "gpu":
        return st, "nghe giọng bằng GPU ✔"
    if st == "need_cuda":
        return st, "⚠ chưa có thư viện GPU → đang chạy CPU (chậm), bấm ① sẽ hỏi tải"
    if st == "gpu_err":
        return st, "⚠ GPU lỗi (%s) → chạy CPU" % STATE.get("gpu_err", "")
    return st, "chạy CPU (không thấy card NVIDIA)"


def gpu_info():
    """(trang_thai, chu): 'gpu' = nghe giong bang GPU · 'need_cuda' = co card NVIDIA nhung chua co thu vien CUDA (tool tu hoi tai) ·
    'gpu_err' = co thu vien nhung GPU van loi (da chuyen CPU) · 'cpu' = may khong co card NVIDIA (CPU)."""
    if not have():
        return "cpu", "Nghe giọng: chưa có thư viện."
    if STATE.get("gpu_err"):
        return "gpu_err", "Nghe giọng: GPU lỗi (%s) → đang chạy CPU, chậm." % STATE["gpu_err"]
    n = gpu_count()
    if n > 0 and cuda_libs_ok():
        return "gpu", "Nghe giọng: GPU ✔ (nhanh)"
    if has_nvidia() and not cuda_libs_ok():
        return "need_cuda", "Nghe giọng: máy có card NVIDIA nhưng chưa tải thư viện GPU → đang chạy CPU, chậm."
    return "cpu", "Nghe giọng: CPU (máy không có card NVIDIA, chạy chậm hơn GPU)."


def _time():
    import time as _t
    return _t.time()


def device_now(model=None):
    """Thiet bi nghe giong DANG dung that (doc tu mo hinh da nap, khong doan): 'GPU' | 'CPU' | '' (chua nap mo hinh nao).
    GPU da loi giua chung (STATE['gpu_err']) -> 'CPU'."""
    if STATE.get("gpu_err"):
        return "CPU"
    with _lock:
        devs = [v[1] for k, v in _models.items() if model is None or k[0] == model]
    if not devs:
        return ""
    return "GPU" if "cuda" in devs else "CPU"


def hw_badge(model=None):
    """Nhan de nhan biet NGHE GIONG dang dung GPU hay CPU: ('GPU'|'CPU', ly do ngan neu la CPU, '' neu la GPU).
    Uu tien thiet bi cua mo hinh DA NAP (doc that); chua nap mo hinh nao thi theo may (card NVIDIA + thu vien CUDA)."""
    st, _ = gpu_info()
    dev = device_now(model) or device_now() or ("GPU" if st == "gpu" else "CPU")
    if dev == "GPU":
        return "GPU", ""
    if st == "gpu_err":
        return "CPU", "GPU lỗi (%s) → chạy CPU" % (STATE.get("gpu_err") or "không rõ")
    if st == "need_cuda":
        return "CPU", "máy có card NVIDIA nhưng chưa tải thư viện GPU (bấm ① sẽ hỏi tải)"
    if not have():
        return "CPU", "chưa có thư viện nghe giọng"
    return "CPU", "máy không có card NVIDIA" if st == "cpu" else "mô hình đang nạp bằng CPU"


def reset_gpu():
    """Goi sau khi tai xong thu vien CUDA: lan nghe sau thu lai GPU."""
    _gc[0] = 0.0
    with _lock:
        STATE.pop("gpu_err", None)
        for k in [k for k in _models if not k[1]]:
            _models.pop(k, None)
    _dll_dirs()


def on_gpu():
    return gpu_info()[0] == "gpu"


def model_ready(name):
    """Mo hinh Whisper da tai ve may chua (khong nap model, chi kiem tra thu muc)."""
    try:
        if os.path.exists(os.path.join(MODELS, ".ok_%s" % name)):
            return True
        for d in os.listdir(MODELS):
            if d.startswith("models--") and d.lower().endswith("faster-whisper-" + name.lower()):
                for r, _, fs in os.walk(os.path.join(MODELS, d, "snapshots")):
                    if "model.bin" in fs:
                        return True
    except Exception:
        pass
    return False


def have():
    try:
        import faster_whisper  # noqa
        return True
    except Exception:
        return False


def _threads():
    """So luong CPU cho Whisper: mac dinh cua thu vien chi 4 nen rat cham tren may nhieu nhan."""
    n = os.cpu_count() or 4
    return max(4, min(16, int(n * 0.75)))


def _gpu_ct():
    try:
        import ctranslate2
        sup = set(ctranslate2.get_supported_compute_types("cuda"))
        for ct in ("float16", "int8_float16", "int8", "float32"):      # card cu (GTX 10xx...) khong co float16 hieu qua
            if ct in sup:
                return ct
    except Exception:
        pass
    return "float16"


def _load(name, cpu=False):
    key = (name, cpu)
    with _lock:
        if key in _models:
            return _models[key]
        _dll_dirs()
        try:
            import ortfix                               # ORT co GPU: bo loc im lang (silero) khong tu truyen providers
            ortfix.install()
        except Exception:
            pass
        from faster_whisper import WhisperModel
        os.makedirs(MODELS, exist_ok=True)
        dev, ct = "cpu", "int8"
        if not cpu:
            try:
                import ctranslate2
                if ctranslate2.get_cuda_device_count() > 0:
                    dev, ct = "cuda", _gpu_ct()
            except Exception:
                pass
        NOTIFY("Đang chuẩn bị mô hình nghe giọng '%s' (lần đầu sẽ tải về vài trăm MB đến vài GB, các lần sau dùng lại, không tải nữa)…" % name)
        kw = dict(device=dev, compute_type=ct, download_root=MODELS)
        if dev == "cpu":
            kw["cpu_threads"] = _threads()
        m = WhisperModel(name, **kw)
        try:
            open(os.path.join(MODELS, ".ok_%s" % name), "w").write("1")
        except Exception:
            pass
        NOTIFY("Mô hình nghe giọng đã sẵn sàng (%s)." % (("GPU · " + ct) if dev == "cuda" else ("CPU · %d luồng — chậm hơn GPU nhiều" % _threads())))
        _models[key] = (m, dev)
        return _models[key]


def _gpu_reason(err):
    t = str(err)
    low = t.lower()
    if "cublas" in low or "cudnn" in low or "cannot be loaded" in low or "not found" in low:
        return "thiếu thư viện CUDA"
    if "out of memory" in low:
        return "hết bộ nhớ card đồ họa"
    return t.strip().split("\n")[0][:100]


def _key(path, model, lang, words, task=None):
    ver = "v2" if words else "v1"          # v2: ket qua kem moc tung tu (cat theo nhip loi); cache cu cua loi review se nghe lai 1 lan, cache nghe tieng goc cua video (khong tung tu) giu nguyen
    return hashlib.md5(("%s|%d|%d|%s|%s|%s|%s%s" % (path, os.path.getsize(path), int(os.path.getmtime(path)), model, lang or "", words, ver, ("|" + task) if task else "")).encode()).hexdigest()[:16]


_END = re.compile(r"[.?!…]+[\"”')\]]*$")


def _sentences(words, maxlen=14.0, pause=0.9):
    out, cur = [], []
    for i, w in enumerate(words):
        cur.append(w)
        nxt = words[i + 1] if i + 1 < len(words) else None
        txt = w["w"].strip()
        stop = bool(_END.search(txt)) or nxt is None or (nxt["s"] - w["e"] > pause)
        if not stop and cur[-1]["e"] - cur[0]["s"] > maxlen and txt.endswith((",", ";", ":")):
            stop = True
        if stop and cur:
            out.append((cur[0]["s"], cur[-1]["e"], " ".join(x["w"].strip() for x in cur).strip()))
            cur = []
    return out


def _pcm(path, start, length):
    """Doc audio 16kHz mono float32 bang ffmpeg (khong phu thuoc PyAV)."""
    import numpy as np
    cmd = [core.ffmpeg(), "-v", "error", "-ss", "%.3f" % start, "-t", "%.3f" % length, "-i", path, "-vn", "-sn", "-ac", "1", "-ar", "16000", "-f", "f32le", "-"]
    r = core.run(cmd)
    return np.frombuffer(r.stdout or b"", dtype=np.float32)


def _chunk_path(key, ci):
    return os.path.join(DATA, "asr", "%s_c%d_%d.json" % (key, ci, int(CHUNK)))


def _chunk_load(key, ci):
    try:
        d = json.load(open(_chunk_path(key, ci), encoding="utf-8"))
        if d.get("done"):
            return d
    except Exception:
        pass
    return None


def _chunk_save(key, ci, segs, wl, language):
    try:
        json.dump(dict(done=1, segs=segs, wl=wl, language=language), open(_chunk_path(key, ci), "w", encoding="utf-8"), ensure_ascii=False)
    except Exception:
        pass


BATCH = [16]               # so doan 30 giay nghe CUNG LUC tren GPU (faster-whisper BatchedInferencePipeline): tieng goc video dai nhanh gap nhieu lan
_batched_models = {}


def _batched(m):
    from faster_whisper import BatchedInferencePipeline
    k = id(m)
    if k not in _batched_models:
        _batched_models[k] = BatchedInferencePipeline(model=m)
    return _batched_models[k]


def _decode(m, dev, audio, lang, task, words, bs, use_vad):
    """Nghe mot doan audio. Tieng goc / ban dich (khong can moc tung tu) tren GPU: nghe theo LO (batch) — nhanh gap nhieu lan voi audio dai.
    Loi lo (ban faster-whisper cu, het bo nho card...) -> lo nho hon -> nghe tuan tu nhu truoc. Loi review (moc tung tu) van nghe tuan tu nhu cu."""
    if dev == "cuda" and not words and use_vad and not STATE.get("no_batch"):
        while True:
            try:
                bp = _batched(m)
                it, info = bp.transcribe(audio, language=lang, task=task or "transcribe", beam_size=bs, batch_size=BATCH[0],
                                         condition_on_previous_text=False, without_timestamps=True)
                return list(it), info                              # chay het o day: loi bat duoc ngay, khong o giua vong doc
            except Exception as e:
                low = str(e).lower()
                if "out of memory" in low and BATCH[0] > 2:
                    BATCH[0] //= 2
                    _log("nghe theo lo: het bo nho card -> lo %d" % BATCH[0])
                    continue
                if vad_missing(e):
                    raise
                STATE["no_batch"] = True
                _log("nghe theo lo khong duoc (%s) -> nghe tuan tu" % str(e)[:200])
                break
    return m.transcribe(audio, language=lang, task=task or "transcribe", vad_filter=use_vad, word_timestamps=words,
                        beam_size=bs, condition_on_previous_text=False)


def vad_missing(e):
    """Loi do thieu file mo hinh loc im lang (faster_whisper/assets/silero_vad*.onnx) - Nuitka co the khong dong goi file du lieu cua goi."""
    t = str(e).lower()
    return "silero" in t and ("no_suchfile" in t or "nosuchfile" in t or "doesn't exist" in t or "does not exist" in t or "no such file" in t)


def transcribe(path, model="medium", lang=None, words=False, progress=lambda f: None, cancel=lambda: False, task=None):
    """Tra ve dict(lang, segs=[(t0,t1,text)], dur). words=True: tach theo cau bang moc tung tu.
    task="translate": Whisper dich thang sang tieng Anh (moc thoi gian theo doan, khong theo tung tu).
    Uu tien GPU; khong chay duoc (thieu CUDA / het bo nho...) thi bao ro tren giao dien roi chuyen CPU. Moi doan 15 phut nghe xong duoc luu: dung roi chay lai khong nghe lai phan da xong."""
    os.makedirs(os.path.join(DATA, "asr"), exist_ok=True)
    if task == "translate":
        words = False
    key = _key(path, model, lang, words, task)
    cf = os.path.join(DATA, "asr", key + ".json")
    try:
        d = json.load(open(cf, encoding="utf-8"))
        d["segs"] = [tuple(x) for x in d["segs"]]
        if d.get("ok"):                      # bo qua cache cu (ban truoc luu ca ket qua loi rong)
            return d
    except Exception:
        pass
    dur = core.duration(path) or 1.0
    res, err = None, ""
    nchunk = max(1, int(dur // CHUNK) + (1 if dur % CHUNK > 1 else 0))
    if STATE.get("gpu_err") and _time() - STATE.get("gpu_err_t", 0.0) > 60.0:      # GPU loi tu truoc (co the chi nhat thoi / da cai CUDA xong): moi lan nghe moi thu lai GPU, cac doan da nghe xong khong phai nghe lai
        NOTIFY("Thử lại GPU cho phần nghe này (lần trước GPU báo lỗi: %s)…" % STATE["gpu_err"])
        reset_gpu()
    for cpu in ((True,) if STATE.get("gpu_err") else (False, True)):
        try:
            m, dev = _load(model, cpu)
            segs, wl, language = [], [], lang or ""
            for ci in range(nchunk):
                off = ci * CHUNK
                if cancel():
                    raise RuntimeError("Đã dừng")
                cd = _chunk_load(key, ci)
                if cd is not None:                                           # doan nay da nghe xong o lan chay truoc
                    segs += [tuple(x) for x in cd["segs"]]
                    wl += cd["wl"]
                    language = language or cd.get("language") or ""
                    progress(min(0.99, (off + CHUNK) / dur))
                    continue
                audio = _pcm(path, off, CHUNK)
                if len(audio) < 16000 * 0.5:
                    _chunk_save(key, ci, [], [], language)
                    continue
                bs = 1 if dev == "cpu" else (5 if task == "translate" else (1 if not words else 3))
                use_vad = not STATE.get("no_vad")
                while True:
                    try:
                        it, info = _decode(m, dev, audio, lang, task, words, bs, use_vad)
                        language = language or info.language
                        csegs, cwl = [], []
                        for sg in it:
                            if cancel():
                                raise RuntimeError("Đã dừng")
                            if words and sg.words:
                                cwl += [dict(w=w.word, s=float(w.start) + off, e=float(w.end) + off) for w in sg.words]
                            elif sg.text.strip():
                                csegs.append((float(sg.start) + off, float(sg.end) + off, sg.text.strip()))
                            progress(min(0.99, (float(sg.end) + off) / dur))
                        break
                    except Exception as e:
                        if use_vad and vad_missing(e):          # ban cai thieu file loc im lang (silero_vad*.onnx) -> nghe KHONG loc im lang thay vi chet (khong phai loi GPU)
                            use_vad = False
                            STATE["no_vad"] = True
                            _log("Thiếu file lọc im lặng (VAD) của faster-whisper: %s — nghe không lọc im lặng." % str(e)[:200])
                            NOTIFY("⚠ Bản cài thiếu file lọc im lặng (silero_vad) của faster-whisper → vẫn nghe được nhưng không lọc đoạn im; cài lại bản mới để đủ file.")
                            continue
                        raise
                _chunk_save(key, ci, csegs, cwl, language)
                segs += csegs
                wl += cwl
            if words:
                segs = _sentences(wl) if wl else segs
            res = dict(lang=language, segs=segs, dur=dur, dev=dev, ok=True, words=(wl if words else []))
            break
        except Exception as e:
            if "Đã dừng" in str(e):
                raise
            err = "%s: %s" % (type(e).__name__, e)
            _log("transcribe %s (cpu=%s) loi: %s" % (path, cpu, err))
            if not cpu:
                STATE["gpu_err"] = _gpu_reason(e)
                STATE["gpu_err_t"] = _time()
                NOTIFY("⚠ GPU không chạy được (%s) → chuyển sang CPU, sẽ chậm hơn nhiều.%s" % (
                    STATE["gpu_err"], " Bấm «Tải thư viện GPU» / tải gói CUDA ở tab «Tải dữ liệu cần thiết» để dùng GPU." if STATE["gpu_err"].startswith("thiếu") else ""))
    if res is None:
        res = dict(lang=lang or "", segs=[], dur=dur, dev="none", err=err)
        if words:
            raise RuntimeError("Không chạy được phần nghe giọng. Lỗi: %s\n(Chi tiết trong %s). Thường do không tải được mô hình (cần internet lần đầu) hoặc thiếu thư viện GPU." % (err[:300], os.path.join(DATA, "log.txt")))
        return res                                  # video nguon khong nghe duoc (vd khong co tieng): bo qua, dung hinh
    if words and not res["segs"]:
        raise RuntimeError("Nghe được file audio nhưng không có lời nào (audio im lặng, quá nhỏ hoặc sai ngôn ngữ). Thử đổi 'Ngôn ngữ giọng review' sang 'Tự nhận', hoặc chọn độ chính xác cao hơn.")
    try:
        json.dump(res, open(cf, "w", encoding="utf-8"), ensure_ascii=False)
    except Exception:
        pass
    for ci in range(nchunk):                        # da co ket qua day du -> bo cac tep luu tung doan
        try:
            os.remove(_chunk_path(key, ci))
        except OSError:
            pass
    progress(1.0)
    return res


def translate(path, model="medium", lang=None, progress=lambda f: None, cancel=lambda: False, transcribe_fn=None):
    """Dich loi review sang tieng Anh. KHONG bao gio raise (tru khi bi dung): loi -> tra ve segs rong + err."""
    fn = transcribe_fn or transcribe
    try:
        r = fn(path, model=model, lang=lang, words=False, progress=progress, cancel=cancel, task="translate")
        return r if isinstance(r, dict) else dict(segs=[], err="khong co ket qua")
    except Exception as e:
        if "Đã dừng" in str(e):
            raise
        _log("translate %s loi: %s" % (path, e))
        return dict(lang=lang or "", segs=[], err=str(e)[:300])


def _log(msg):
    try:
        os.makedirs(DATA, exist_ok=True)
        import time as _t
        with open(os.path.join(DATA, "log.txt"), "a", encoding="utf-8") as f:
            f.write("[%s] %s\n" % (_t.strftime("%Y-%m-%d %H:%M:%S"), msg))
    except Exception:
        pass
