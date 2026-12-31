# -*- coding: utf-8 -*-
"""Quy trinh 'cat theo loi review' (khong phu thuoc giao dien)."""
import os, time, hashlib, threading
from concurrent.futures import ThreadPoolExecutor
import numpy as np
from . import core, asr, story, faces, vision, textcard
from .embed import Embedder

DATA = os.path.join(os.path.expanduser("~"), "SmartCutData")


def merge_audio(paths, dst, trim=True, cancel=lambda: False):
    """Noi cac file audio theo thu tu thanh MOT file lien mach, khong khoang dung (cat im lang dau/cuoi tung doan neu trim)."""
    if len(paths) == 1 and not trim:
        return paths[0]
    cmd = [core.ffmpeg(), "-y", "-v", "error"]
    for p in paths:
        cmd += ["-i", p]
    parts, labs = [], []
    sr = "silenceremove=start_periods=1:start_threshold=-48dB:start_silence=0.08"
    cap = "silenceremove=stop_periods=-1:stop_duration=1.0:stop_threshold=-48dB:stop_silence=0.5"     # khoang lang > 1s bi rut: con toi da 1.5s (< 2s)
    for i in range(len(paths)):
        f = "[%d:a]aresample=44100,aformat=channel_layouts=stereo" % i
        if trim:
            f += ",%s,areverse,%s,areverse,%s" % (sr, sr, cap)
        parts.append(f + "[a%d]" % i)
        labs.append("[a%d]" % i)
    parts.append("%sconcat=n=%d:v=0:a=1[out]" % ("".join(labs), len(paths)))
    cmd += ["-filter_complex", ";".join(parts), "-map", "[out]", "-c:a", "aac", "-b:a", "192k", dst]
    r = core.run(cmd)
    if r.returncode != 0 or not os.path.exists(dst):
        raise RuntimeError("Nối audio lỗi: " + (r.stderr or b"").decode("utf-8", "ignore")[-300:])
    return dst


def data_status(model="medium"):
    """(ok, text) cho dong trang thai cuoi cua so: du lieu AI da tai chua, dung duoc chua."""
    from .embed import lib_ok, model_ready as emb_ready
    if not asr.have():
        return False, "Dữ liệu AI: ✖ thiếu thư viện nghe giọng — chạy lại build.bat (cần internet)"
    miss = []
    if not asr.model_ready(model):
        miss.append("mô hình nghe giọng '%s'" % model)
    if lib_ok() and not emb_ready():
        miss.append("mô hình hiểu ý đa ngôn ngữ")
    if miss:
        return False, "Dữ liệu AI: ✖ chưa tải %s — bấm '⬇ Tải sẵn dữ liệu AI' (chỉ tải một lần)" % " + ".join(miss)
    extra = ""
    if vision.lib_ok():
        extra = " · hiểu hình ảnh" if vision.model_ready() else " · hiểu hình ảnh: chưa tải (~600MB, tự tải ở lần ① đầu hoặc bấm tải sẵn)"
    return True, "Dữ liệu AI: ✔ đã tải xong, dùng được (nghe giọng '%s'%s%s) — không cần tải lại · %s" % (model, " · hiểu ý đa ngôn ngữ" if lib_ok() else " · hiểu ý theo từ khóa", extra, asr.gpu_short()[1])


def prefetch(model, log):
    """Tai san mo hinh (chi lan dau)."""
    asr.NOTIFY = log
    try:
        asr._load(model, False)
    except Exception as e:                                   # GPU khong nap duoc (thieu CUDA...): mo hinh da tai ve dia, nap bang CPU de chac chan
        asr._log("prefetch GPU loi: %s" % e)
        asr._load(model, True)
    from .embed import lib_ok
    if lib_ok():
        log("Đang tải mô hình hiểu ý đa ngôn ngữ…")
        e = Embedder(True)
        if e.model is None:
            raise RuntimeError("Không tải được mô hình hiểu ý (kiểm tra internet).")
    if vision.lib_ok() and not vision.model_ready():
        if vision.make_clip(log) is None:
            log("Chưa tải được mô hình hiểu hình ảnh (%s). Tool vẫn chạy, chỉ thiếu tính năng khớp hình ảnh." % (vision.LAST_ERR[0] or "không rõ lý do"))
    log("Đã tải xong toàn bộ dữ liệu AI. Dùng được rồi.")


def _mmss(sec):
    sec = int(round(sec))
    return "%d:%02d" % (sec // 60, sec % 60)


def _with_tap(fn, grp, key):
    """Bao mot buoc phan tich de no doc khung hinh tu dau ra cua ffmpeg dung chung (xem core.SharedDecode)."""
    def run(can, cb):
        core.use_taps(grp, [key])
        try:
            return fn(can, cb)
        finally:
            core.drop_taps()
    return run


def run_parallel(tasks, cbs, cancel, beat=None, every=90.0):
    """Chay cac viec (dict ten -> ham(can, cb)) CUNG LUC trong cac luong. Tra ve (ket qua, loi, thoi_gian) theo ten.
    Viec 'stats' loi hoac co nguoi bam Dung -> bao cac viec con lai dung som.
    beat(giay_da_chay, {viec_da_xong: giay}) duoc goi moi `every` giay trong luc dang chay (de ghi nhat ky 'dang lam gi, cham o dau')."""
    abort = threading.Event()

    def can():
        return abort.is_set() or cancel()
    res, errs, secs = {}, {}, {}

    def run(name, fn):
        t0 = time.time()
        try:
            res[name] = fn(can, cbs[name])
        except BaseException as e:
            errs[name] = e
            if name == "stats" or "Đã dừng" in str(e):
                abort.set()
        secs[name] = time.time() - t0
    stop, t_start = threading.Event(), time.time()

    def pulse():
        while not stop.wait(every):
            try:
                beat(time.time() - t_start, dict(secs))
            except Exception:
                pass
    th = None
    if beat and tasks:
        th = threading.Thread(target=pulse, daemon=True)
        th.start()
    try:
        if tasks:
            with ThreadPoolExecutor(max_workers=len(tasks)) as ex:
                for name, fn in tasks.items():
                    ex.submit(run, name, fn)
    finally:
        stop.set()
    if "stats" in errs and "Đã dừng" not in str(errs["stats"]):
        raise errs["stats"]
    if cancel() or any("Đã dừng" in str(e) for e in errs.values()):
        raise RuntimeError("Đã dừng")
    return res, errs, secs


def pick_fast_model(c, log, announce=True):
    """Mo hinh nghe TIENG GOC cua video + ban dich tieng Anh (chi de so voi hinh): GPU -> dung dung mo hinh da chon;
    CPU (khong co CUDA hoac GPU da loi giua chung) -> 'small' cho nhanh, tu tai neu may chua co (~460MB, mot lan)."""
    model = c["model"]
    st = asr.gpu_info()[0]
    if st == "gpu":
        if model == "large-v3" and asr.model_ready("medium"):      # tieng goc chi de so nghia: medium nhanh ~2 lan large-v3; loi review van nghe bang large-v3 (moc cat khong doi)
            if announce:
                log("Tiếng gốc của video và bản dịch tiếng Anh nghe bằng 'medium' trên GPU cho nhanh (lời review vẫn nghe bằng 'large-v3').")
            return "medium"
        return model
    if model not in ("medium", "large-v3"):
        return model
    if not asr.model_ready("small"):
        log("Máy đang nghe giọng bằng CPU: tải mô hình 'small' (~460MB, một lần) để nghe tiếng gốc của video nhanh hơn…")
        try:
            asr._load("small", True)
        except Exception as e:
            asr._log("tai 'small' loi: %s" % e)
            log("Không tải được mô hình 'small' (%s) → vẫn dùng '%s' trên CPU, sẽ rất chậm. Kiểm tra internet hoặc bấm «Tải sẵn dữ liệu AI»." % (str(e)[:100], model))
            return model
    if announce:
        log("Máy đang chạy CPU: phần nghe tiếng gốc của video và bản dịch tiếng Anh dùng mô hình 'small' cho nhanh hơn (lời review vẫn nghe bằng '%s')." % model)
    return "small"


class Session:
    def __init__(self):
        self.files, self.audios = [], []
        self.cfg = dict(Lmax=4.0, rhythm="grid", pace="fast", gap=15.0, fill=True, floor=3.0, ppl_strict=False, ppl_on=True, main_on=False, main_strict=False, vis_on=True, avoid_head=True, keep_order=False, cameo=True, cameo_every=60.0, model="medium", lang="vi", use_src=True, neural=True, trim=True)
        self.emb = None
        self.vids, self.sents, self.assign, self.clips = [], [], [], []
        self.fixed = {}
        self.audio_path = None
        self.total = 0.0
        self.words = []                  # moc tung tu cua giong review [{w, s, e}] (cat theo nhip loi)
        self.phrase_ready = False
        self.prep_key = None             # (kieu cat, nhip, do dai cua so) luc phan tich; doi thi phai phan tich lai
        self.gap_used = None
        self.tier = 1
        self.info = {}
        self.people_note = ""
        self.variant = 0                 # so lan "tao lai" (0 = ket qua chuan)
        self.locked = {}                 # {so thu tu canh (k): True} cac canh da khoa, "tao lai" se giu nguyen
        self.faces = None                # ket qua quet khuon mat tung video (hoac None)
        self.fc = None                   # ket qua gom nguoi
        self.main_ids = None             # None = chua chon (dung mac dinh); list = nguoi dung da chon
        self.vinfo = []                  # thong tin crop tung video (de lam anh khuon mat)
        self.face_note = ""
        self.vis_note = ""               # ly do khong bat duoc "hieu hinh anh" (hoac canh bao)
        self.vis_ready = False           # da co du lieu hinh anh (CLIP) cua cac video

    def rhythm_key(self):
        """(kieu cat, nhip). 'phrase' = cat theo cum tu cua loi; 'grid' = luoi deu Lmax giay (cach cu)."""
        c = self.cfg
        return ("phrase", c.get("pace", "fast")) if c.get("rhythm") == "phrase" else ("grid", None)

    def window_params(self):
        """(do dai cua so toi da, do dai cua so ngan nhat) khi phan tich video."""
        c = self.cfg
        if c.get("rhythm") == "phrase":
            lo, _, hi = story.PACES.get(c.get("pace"), story.PACES["fast"])
            return hi, lo
        return c["Lmax"], None

    def needs_reanalysis(self):
        """Da phan tich video nhung kieu cat / nhip hien tai khac luc phan tich -> cua so canh khong con hop."""
        return bool(self.vids) and self.prep_key is not None and self.prep_key != (self.rhythm_key(), self.window_params())

    # buoc 1: nghe + ghep cau
    def analyze(self, log, progress, cancel, transcribe=asr.transcribe):
        c = self.cfg
        asr.NOTIFY = log
        log("Chuẩn bị mô hình hiểu ý (lần đầu có thể tải về, các lần sau dùng lại)…")
        self.emb = Embedder(c["neural"])
        log("Mô hình hiểu ý: %s" % self.emb.name)
        os.makedirs(DATA, exist_ok=True)
        key = hashlib.md5(("|".join(self.audios) + str(c["trim"])).encode()).hexdigest()[:10]
        self.audio_path = os.path.join(DATA, "review_%s.m4a" % key)
        log("Nối %d file audio review thành một file liền mạch…" % len(self.audios))
        self.audio_path = merge_audio(self.audios, self.audio_path, c["trim"], cancel)          # 1 file + khong cat lang: dung thang file goc
        self.total = core.duration(self.audio_path)
        if asr.STATE.get("gpu_err"):                    # bam Dung roi chay lai = thu lai GPU (cac doan / video da xong nam trong bo nho dem, khong lam lai)
            log("Thử lại GPU cho lần phân tích này (lần trước GPU báo lỗi: %s)…" % asr.STATE["gpu_err"])
            asr.reset_gpu()
        gpu_state, gpu_txt = asr.gpu_info()
        log(gpu_txt)
        if gpu_state != "gpu":
            log("Máy đang chạy CPU nên bước nghe lâu hơn GPU nhiều (audio 1 giờ có thể mất 20-40 phút).")
        log("Nghe giọng review (%.0f giây)…" % self.total)
        r = transcribe(self.audio_path, c["model"], c["lang"] or None, True, lambda f: progress(0.04 * f), cancel)
        # sau khi nghe review: GPU co the da loi giua chung -> chon lai mo hinh theo trang thai that (chi can khi con nghe tieng goc / dich de so voi hinh)
        fast_model = pick_fast_model(c, log) if (c["use_src"] or c.get("vis_on", True)) else c["model"]
        previous = self.sents
        was_phrase = self.phrase_ready
        self.phrase_ready = c.get("rhythm") == "phrase"
        self.sents = story.build_sentences(r["segs"], self.total)
        self.words = list(r.get("words") or [])
        if not self.sents:
            raise RuntimeError("Không nghe ra lời nào trong audio review.")
        if self.phrase_ready:
            self.sents = story.build_phrases(self.sents, self.words, self.total, c.get("pace", "fast"))
            log("Cắt theo nhịp lời: %d cảnh, mỗi cảnh 2–4 giây; tìm hình theo từng cụm lời%s." %
                (len(self.sents), "" if self.words else " (ước lượng nhịp vì chưa có mốc từng từ)"))
        if (was_phrase or self.phrase_ready) and [(s["t0"], s["t1"]) for s in previous] != [(s["t0"], s["t1"]) for s in self.sents]:
            self.fixed.clear()  # so thu tu cu khong con tro dung cum loi
        # hieu hinh anh: dich loi review sang tieng Anh (CLIP hieu tieng Anh) + nap mo hinh CLIP
        clip, T = None, None
        self.vis_note, self.vis_ready = "", False
        for s_ in self.sents:
            s_["en"] = ""
        if c.get("vis_on", True):
            clip = vision.make_clip(log)
            if clip is None:
                self.vis_note = "Không bật được hiểu hình ảnh: " + (vision.LAST_ERR[0] or "không rõ lý do")
                log(self.vis_note)
            else:
                if str(r.get("lang") or c["lang"] or "").lower().startswith("en"):
                    for s_ in self.sents:
                        s_["en"] = s_["text"]
                    n_en = len(self.sents)
                else:
                    log("Dịch lời review sang tiếng Anh để so với hình ảnh…")
                    tr = asr.translate(self.audio_path, fast_model, c["lang"] or None, lambda f: progress(0.04 + 0.03 * f), cancel, transcribe_fn=transcribe)
                    n_en = vision.attach_english(self.sents, tr.get("segs") or [])
                    if not n_en:
                        self.vis_note = "Không dịch được lời review sang tiếng Anh nên bỏ qua hiểu hình ảnh" + (": " + tr["err"] if tr.get("err") else "")
                if n_en:
                    if n_en < 0.5 * len(self.sents):
                        self.vis_note = "Chỉ dịch được %d/%d câu sang tiếng Anh nên hiểu hình ảnh chỉ áp dụng cho các câu đó." % (n_en, len(self.sents))
                    try:
                        T = clip.texts([s_.get("en", "") for s_ in self.sents])
                        T[np.array([not s_.get("en") for s_ in self.sents])] = 0.0
                        log("Đã hiểu %d/%d câu review (bản dịch tiếng Anh) để so với hình ảnh." % (n_en, len(self.sents)))
                    except Exception as e:
                        T = None
                        self.vis_note = "Không bật được hiểu hình ảnh: " + str(e)[:200]
                if T is None:
                    log(self.vis_note)
        bad_vis = 0
        n = len(self.files)
        self.vids = []
        self.faces, self.fc, self.vinfo, self.face_note = None, None, [], ""
        self.variant, self.locked = 0, {}
        be = None
        if c.get("main_on", False) or c.get("avoid_head", True) or c.get("cameo", True):
            log("Chuẩn bị nhận diện khuôn mặt (tránh cảnh mặt to / selfie; tìm nhân vật chính để chèn cảnh giới thiệu)…")
            be = faces.make_backend(log)
            if be is None:
                self.face_note = "Không bật được nhận diện khuôn mặt: " + (faces.LAST_ERR[0] or "không rõ lý do") + (" — vẫn lọc mặt to bằng bộ nhận diện cơ bản." if c.get("avoid_head", True) else "")
                log(self.face_note)
        fl = []
        use_ppl = bool(c.get("ppl_on", True)) and core.have_people_detector()
        self.people_note = "" if use_ppl else ("Không nhận diện được người (thiếu OpenCV 4 — chạy lại build.bat)." if c.get("ppl_on", True) else "")
        if core.hw_on():
            log("Giải mã video bằng GPU khi máy hỗ trợ (tự chuyển sang CPU nếu lỗi).")
        hw_logged = False
        for i, p in enumerate(self.files):
            if cancel():
                raise RuntimeError("Đã dừng")
            base = 0.07 + 0.86 * i / n
            sh = 0.86 / n
            t_video = time.time()
            nm = os.path.basename(p)
            d = core.cached_analysis(p)
            info0 = None
            if d is not None:
                dur0 = d["dur"]
                info_i = dict(W=(d.get("src_wh") or [0, 0])[0], H=(d.get("src_wh") or [0, 0])[1], crop=tuple(d["crop"]) if d.get("crop") else None)
            else:
                log("Video %d/%d (%s): đo viền đen…" % (i + 1, n, nm))
                dur0 = core.duration(p)
                info0 = core.detect_crop(p, dur0)
                info_i = dict(W=info0.get("W", 0), H=info0.get("H", 0), crop=tuple(info0["crop"]) if info0.get("crop") else None)
            tasks, wts = {}, {}
            if d is None:
                tasks["stats"] = (lambda can, cb: core.analyze(p, cb, can, info=info0)); wts["stats"] = 0.25
            crop_i = info_i.get("crop") if info_i else None
            tasks["text"] = (lambda can, cb: textcard.hits_for(p, d["dur"] if d is not None else dur0, crop_i, cb, can)); wts["text"] = 0.15
            if use_ppl:
                tasks["ppl"] = (lambda can, cb: core.detect_people(p, dur0, info_i, cb, can)); wts["ppl"] = 0.15
            if be is not None:
                tasks["face"] = (lambda can, cb: faces.analyze_faces(p, dur0, info_i, be, cb, can)); wts["face"] = 0.1
            if c["use_src"]:
                tasks["src"] = (lambda can, cb: transcribe(p, fast_model, None, False, cb, can)["segs"]); wts["src"] = 0.3
            if T is not None:
                tasks["vis"] = (lambda can, cb: vision.sample_video(p, dur0, info_i, clip, cb, can)); wts["vis"] = 0.2
            names = {"stats": "độ nét/cảnh", "ppl": "người", "face": "khuôn mặt", "src": "tiếng gốc", "vis": "hình ảnh", "text": "chữ trên nền"}
            log("Video %d/%d (%s): %s — chạy song song…" % (i + 1, n, nm, ", ".join(names[k] for k in tasks) or "đã có sẵn trong bộ nhớ đệm"))
            if "src" in tasks:
                fast_model = pick_fast_model(c, log, announce=False)         # GPU co the vua loi (hoac vua thu lai duoc) o video truoc
                log("  nghe tiếng gốc bằng mô hình '%s' trên %s" % (fast_model, "GPU" if asr.gpu_info()[0] == "gpu" else "CPU (chậm — nên tải thư viện GPU ở tab «Tải dữ liệu cần thiết»)"))
            # GIAI MA MOT LAN: do net/canh, nguoi, khuon mat, hieu hinh anh dung chung 1 tien trinh ffmpeg (truoc day moi buoc giai ma lai ca video). AS_SHARED_DECODE=0 de tat.
            grp = None
            share = [k for k in ("stats", "ppl", "face", "vis") if k in tasks]
            if len(share) >= 2 and os.environ.get("AS_SHARED_DECODE") != "0":
                try:
                    sp = {"stats": core.stats_spec(info_i), "ppl": core.ppl_spec(info_i)[:2], "face": faces.spec(info_i), "vis": vision.spec(info_i)}
                    grp = core.SharedDecode(p, info_i, {k: sp[k] for k in share}).start()
                    for k in share:
                        tasks[k] = _with_tap(tasks[k], grp, k)
                    log("  Giải mã video MỘT lần cho %d bước (%s) thay vì %d lần riêng." % (len(share), ", ".join(names[k] for k in share), len(share)))
                except Exception as e:
                    grp = None
                    log("  (không giải mã chung được: %s → mỗi bước giải mã riêng)" % str(e)[:100])
            fr, lk = {k: 0.0 for k in tasks}, threading.Lock()
            tw = sum(wts.values()) or 1.0

            def mkcb(k):
                def cb(f):
                    with lk:
                        fr[k] = max(fr[k], min(1.0, float(f)))
                        done = sum(wts[x] * fr[x] for x in tasks) / tw
                    progress(base + sh * 0.97 * done)
                return cb
            def beat(el, sc, i=i, tasks=tasks):
                """Moi ~90 giay: viec nao xong (mat bao lau), viec nao dang o bao nhieu %, thiet bi nghe giong / giai ma that su dang dung."""
                with lk:
                    cur = dict(fr)
                parts = [("%s xong (%s)" % (names[k], _mmss(sc[k]))) if k in sc else ("%s %d%%" % (names[k], int(cur.get(k, 0.0) * 100))) for k in tasks]
                extra = ""
                if "src" in tasks and "src" not in sc:
                    extra += " · nghe giọng: %s '%s'" % (asr.device_now(fast_model) or ("GPU" if asr.gpu_info()[0] == "gpu" else "CPU"), fast_model)
                if core.HW.get("bad"):
                    extra += " · giải mã video: CPU (GPU lỗi: %s)" % str(core.HW.get("why") or "")[:60]
                log("  … Video %d/%d, đã chạy %s: %s%s" % (i + 1, n, _mmss(el), " · ".join(parts), extra))
            try:
                res, errs, secs = run_parallel(tasks, {k: mkcb(k) for k in tasks}, cancel, beat=beat)
            finally:
                if grp is not None:
                    grp.close()
            if core.HW.get("bad") and not hw_logged:
                hw_logged = True
                log("  → Giải mã video bằng GPU không được (%s) nên chuyển sang CPU — chậm hơn nhiều với video dài." % str(core.HW.get("why") or "không rõ lý do")[:120])
            if d is None:
                d = res["stats"]
            card_s = textcard.apply(d, res.get("text"))
            if res.get("text") is None:
                log("  → không đọc được chữ nên chưa lọc được cảnh nền màu + chữ (%s)" % str(errs.get("text") or textcard.NOTE[0] or "không rõ lý do")[:160])
            elif card_s:
                log("  → loại %d giây cảnh chỉ có nền và chữ." % int(round(card_s)))
            self.vinfo.append(info_i)
            pp = res.get("ppl")
            if "ppl" in errs:
                log("  → bỏ qua tìm người của video này: %s" % str(errs["ppl"])[:120])
            fv = res.get("face")
            if "face" in errs:
                log("  → bỏ qua nhận diện khuôn mặt của video này: %s" % str(errs["face"])[:120])
            fl.append(fv)
            segs = res.get("src") or []
            vis = res.get("vis")
            if "vis" in errs:
                bad_vis += 1
                log("  → không xem được hình của video này: %s" % str(errs["vis"])[:120])
            wl_max, wl_min = self.window_params()
            v = story.prep_video(p, d, segs, self.emb, wl_max, pp=pp, min_len=wl_min)
            if T is not None:
                v["VM"] = vision.window_vectors(v["wins"], vis, T.shape[1]) if vis is not None else np.zeros((len(v["wins"]), T.shape[1]), np.float32)
            st = v["stats"]
            log("  → %d đoạn dùng được (bỏ %d đoạn nền đen/chữ/đồ họa, %d đoạn tĩnh%s) · mất %s%s" % (
                st["kept"], st["gfx"], st["still"], ", %d đoạn có người cử động" % st["tier0"] if pp is not None else "", _mmss(time.time() - t_video),
                (" (" + ", ".join("%s %s" % (names[k], _mmss(secs[k])) for k in tasks) + ")") if tasks else ""))
            self.vids.append(v)
        if be is not None and any(f is not None for f in fl):
            self.faces = fl
            nh = story.apply_faces(self.vids, faces.face_track(fl))            # canh mat to theo khuon mat YuNet (manh hon bo co ban)
            if c.get("avoid_head", True):
                log("Có %d đoạn mặt to / người nói trước camera — sẽ tránh các đoạn này." % nh)
            if self.need_main():
                self.cluster_faces()
                cl = self.fc["clusters"]
                log("Nhận ra %d người xuất hiện nhiều; đang ưu tiên %d nhân vật chính (đổi ở nút 'Nhân vật chính…')." % (len(cl), len(self.main_ids or [])))
        if T is not None:
            story.attach_visual(self.vids, T)
            self.vis_ready = any(v.get("VS") is not None for v in self.vids)
            if bad_vis:
                self.vis_note = "%d video không xem được hình ảnh (các video đó chỉ chọn theo lời thoại/vai trò)." % bad_vis
        self.reassign()
        self.prep_key = (self.rhythm_key(), self.window_params())
        progress(1.0)

    # nhan vat chinh (khuon mat)
    def cluster_faces(self):
        self.fc = faces.cluster(self.faces)
        cl = self.fc["clusters"]
        if self.main_ids is None or any(i >= len(cl) for i in self.main_ids):
            self.main_ids = faces.default_main(cl)
        try:
            faces.make_thumbs(cl, self.files, self.vinfo, os.path.join(DATA, "cache", "faces_ui"))
        except Exception:
            pass
        self.apply_main()

    def need_main(self):
        """Can biet ai la nhan vat chinh khi: cong diem nhan vat chinh, hoac chen canh gioi thieu nhan vat (cameo)."""
        return bool(self.cfg.get("main_on", False)) or bool(self.cfg.get("cameo", True))

    def apply_main(self):
        on = self.need_main()
        pres = faces.main_presence(self.faces, self.fc, self.main_ids if on else []) if (self.faces is not None and self.fc is not None) else [None] * len(self.vids)
        return story.apply_main(self.vids, pres)

    def set_main(self, ids):
        self.main_ids = sorted(set(int(i) for i in ids))
        return self.apply_main()

    def reassign(self):
        self.assign = [int(x) for x in story.assign_videos(self.sents, self.vids, self.emb, self.fixed, use_vis=bool(self.cfg.get("vis_on", True)))]

    # buoc 2: chon canh
    def select(self, progress=lambda f: None, cancel=lambda: False, variant=0, keep_locked=False):
        """variant 0 = ket qua chuan. variant > 0 = "tao lai": van uu tien khop loi nhung lay cac canh khac; cac canh da khoa (self.locked) duoc giu nguyen."""
        c = self.cfg
        if self.prep_key is not None and (self.phrase_ready or c.get("rhythm") == "phrase") and self.needs_reanalysis():
            raise RuntimeError("Hãy phân tích lại sau khi đổi kiểu cắt hoặc nhịp cắt.")
        if self.faces is not None and self.fc is None and self.need_main():
            self.cluster_faces()                                      # bat 'nhan vat chinh' sau khi da quet: gom nguoi bay gio
        elif self.faces is not None and self.fc is not None:
            self.apply_main()
        self.variant = variant
        locked = {}
        if keep_locked:
            locked = {cl["k"]: cl for cl in self.clips if cl.get("k") in self.locked
                      and self.vids[cl["v"]].get("allowed",lambda *_: True)(cl["start"],cl["end"])}
        else:
            self.locked = {}
        clips, info = story.select(self.sents, self.assign, self.vids, dict(Lmax=c["Lmax"], rhythm=c.get("rhythm", "grid"), pace=c.get("pace", "fast"), words=self.words, phrase_ready=self.phrase_ready, fixed=self.fixed, gap=c["gap"], fill=c.get("fill", True), floor=c.get("floor", 3.0),
                                                                 ppl_strict=c.get("ppl_strict", False), main_strict=c.get("main_strict", False),
                                                                 vis_on=bool(c.get("vis_on", True)), avoid_head=bool(c.get("avoid_head", True)), main_on=bool(c.get("main_on", False)), keep_order=bool(c.get("keep_order", False)),
                                                                 cameo_every=(float(c.get("cameo_every", 60.0)) if c.get("cameo", True) else 0.0), cameo_any=bool(c.get("cameo_any", False)), variant=variant, locked=locked),
                                   self.emb, progress=progress, cancel=cancel)
        self.clips = clips
        self.clips.sort(key=lambda c: c["t"])
        self.gap_used = info.get("gap_used")
        self.tier = info.get("tier_used", 2)
        info["screen_seconds"] = sum(float(v.get("stats",{}).get("screen_seconds",0.)) for v in self.vids)
        info["variant"] = variant
        info["locked"] = len(locked)
        self.info = info
        return info

    def regenerate(self, progress=lambda f: None, cancel=lambda: False):
        """Tao lai cac canh chua khoa (ban khac, van uu tien khop loi)."""
        return self.select(progress, cancel, variant=self.variant + 1, keep_locked=True)

    def toggle_lock(self, idx):
        k = self.clips[idx].get("k")
        if k is None:
            return False
        if k in self.locked:
            del self.locked[k]
            return False
        self.locked[k] = True
        return True

    def swap(self, idx, skip, mode="best"):
        n = story.alternatives(self.sents, self.assign, self.vids, dict(Lmax=self.cfg["Lmax"], rhythm="phrase" if self.phrase_ready else "grid", gap=self.cfg["gap"], gap_used=getattr(self, "gap_used", None), vis_on=bool(self.cfg.get("vis_on", True)), avoid_head=bool(self.cfg.get("avoid_head", True)), main_on=bool(self.cfg.get("main_on", False)), keep_order=bool(self.cfg.get("keep_order", False))),
                               self.emb, self.clips, idx, skip, mode)
        if n:
            self.clips[idx] = n
        return n

    def nudge(self, idx, dt):
        """Dich diem cat cua canh dt giay (trong gioi han video). Tra ve True neu da dich."""
        c = self.clips[idx]
        dur = float(self.vids[c["v"]].get("dur") or 0.0)
        a = max(0.0, min(c["start"] + dt, max(0.0, dur - c["l"] - 0.05)))
        if abs(a - c["start"]) < 1e-6:
            return False
        allowed=self.vids[c["v"]].get("allowed")
        if allowed is not None and not allowed(a,a+c["l"]):return False
        c["start"], c["end"], c["nudged"] = a, a + c["l"], True
        return True
