# -*- coding: utf-8 -*-
"""✨ Tự dựng: phần tính nặng (nghe giọng, hiểu video, chọn cảnh, xem kỹ cảnh, dựng) chạy trong TIẾN TRÌNH RIÊNG.
Thư viện tầng dưới (CUDA / onnxruntime / OpenCV / ffmpeg) có làm sập thì chỉ tiến trình này chết: AutoStudio vẫn mở,
báo bước đang chạy, và tự chạy lại một lần ở chế độ an toàn (nghe giọng bằng CPU, tắt hiểu hình ảnh, một luồng).

Gọi: AutoStudio.exe --tu-dung-task <vào.json> <ra.json>   (bản chạy mã nguồn: python app.py --tu-dung-task …)
Tiến độ ghi đè vào <ra.json>.prog: «<0..100> <chữ>» (bản đóng gói không có cửa sổ dòng lệnh nên không dùng stdout).
Kết quả ghi vào <ra.json>: {"plan":…, "rep":…} hoặc {"error": "…"}."""
import os, sys, json, time, traceback


PROG = {"path": None, "dev": ""}


def _say(pct, text):
    if not PROG["path"]:
        return
    try:
        tmp = PROG["path"] + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            f.write("%d %s%s" % (int(max(0, min(100, pct))), PROG["dev"], str(text).replace("\n", " ")[:300]))
        os.replace(tmp, PROG["path"])
    except Exception:
        pass


def _fake_transcriber(spec):
    """Kiểm thử: AUTOSTUDIO_TUDUNG_FAKE_ASR=đường_dẫn_thư_mục:module:hàm (không có mạng để tải mô hình)."""
    folder, mod, fn = spec.rsplit(":", 2)
    sys.path.insert(0, folder)
    import importlib
    return getattr(importlib.import_module(mod), fn)


def run(job, out_path):
    import edit_render as core
    import edit_autoedit as AE
    UI = AE
    mode = job.get("safe") or False                                 # False | "light" (sập SAU khi đã phân tích xong: giữ GPU + kết quả đã lưu) | True (sập lúc nghe / phân tích: CPU)
    safe = mode is True
    ff = job["ff"]
    opts = dict(job["opts"])
    UI.trace("--- tiến trình tính %s(%s)" % ({True: "CHẾ ĐỘ AN TOÀN (CPU) ", "light": "CHẠY LẠI NHẸ (dùng lại kết quả đã phân tích) "}.get(mode, ""), os.getpid()))
    last = {"t": "Đang chuẩn bị", "p": 0.}

    def log(t):
        if t:
            last["t"] = str(t)
            UI.trace(t)
            _say(last["p"], t)

    def prog(f):
        last["p"] = 100 * f
        _say(last["p"], last["t"])
    transcribe = None
    spec = os.environ.get("AUTOSTUDIO_TUDUNG_FAKE_ASR")
    if spec:
        transcribe = _fake_transcriber(spec)
    if safe:
        os.environ["CUDA_VISIBLE_DEVICES"] = "-1"                    # nghe giọng / hình ảnh bằng CPU (không nạp CUDA / cuDNN); cha cũng đặt sẵn trước khi chạy
    cache = {}

    def probe(p):
        if p not in cache:
            cache[p] = core.probe(ff, p)
        return cache[p]
    set_device(safe, log)
    log("Ghép giọng…")
    voice = AE.voice_file(ff, job["voices"])
    model = job.get("model", "auto")
    if model == "auto" and transcribe is None:
        model = AE.pick_voice_model(safe, log)
    S = AE.session_for(voice, job["vids"], opts.get("pace", "fast"), "medium" if model == "auto" else model)
    if safe:
        S.cfg["vis_on"] = False                                     # không nạp mô hình hình ảnh (onnxruntime GPU)
    AE.analyze(S, log, lambda f: prog(.9 * f), lambda: False, _first_result(transcribe, out_path, ff, voice, opts, log))
    if os.environ.get("AUTOSTUDIO_TUDUNG_TEST_CRASH") and not mode:      # kiểm thử: giả lập thư viện tầng dưới làm sập tiến trình
        log("Xem kỹ cảnh…")
        os.abort()
    W, H = core.SIZES[opts["frame"]]
    judge = None
    if opts.get("judge", True) and not mode and transcribe is None:
        judge = AE.make_judge(log)
    wh = {p: (probe(p).get("size") or (0, 0)) for p in S.files}
    S.refine_rep = AE.refine(S, ff, W, H, log, lambda: False, judge, src_wh=wh, threads=1 if mode else 2)
    prog(.96)
    bp = bd = None
    if opts.get("bgm"):
        try:
            from smartcut import bgm
            bp = bgm.make_file(bgm.pick(os.path.basename(str(voice))), os.path.join(AE.DATA, "bgm"))
            bd = probe(bp)["dur"]
        except Exception:
            bp = bd = None
    log("Dựng bản dựng…")
    plan, rep = AE.build(S, opts["frame"], probe, job["voices"], opts, bp, bd)
    rep["safe"] = mode
    UI.trace("Xong phần tính: %s" % rep)
    _write(out_path, dict(plan=plan, rep=rep))
    prog(1.)


def gpu_name():
    try:
        import subprocess
        kw = {"creationflags": 0x08000000} if os.name == "nt" else {}
        r = subprocess.run(["nvidia-smi", "--query-gpu=name,driver_version,memory.total", "--format=csv,noheader"], capture_output=True, text=True, timeout=10, **kw)
        return r.stdout.strip().replace("\n", " | ") or ""
    except Exception:
        return ""


def set_device(safe, log, model=None):
    """Thanh tiến trình luôn ghi đang nghe giọng bằng GPU hay CPU (và vì sao CPU); nhật ký ghi tên card."""
    import edit_autoedit as AE
    try:
        from smartcut import asr
        if model is None:
            AE.trace("Card đồ họa: %s" % (gpu_name() or "không thấy card NVIDIA (nvidia-smi)"))
        if safe:
            PROG["dev"] = "[CPU: chế độ an toàn sau khi phần GPU bị sập] "
        else:
            dev, why = asr.hw_badge(model)
            PROG["dev"] = "[GPU] " if dev == "GPU" else "[CPU: %s] " % (why or "không rõ")
        AE.trace("Thiết bị nghe giọng: %s" % PROG["dev"].strip())
    except Exception as e:
        AE.trace("Không xác định được GPU / CPU: %s" % e)


def _cached_model(a, k):
    """Mô hình nào đã có kết quả nghe ĐẦY ĐỦ trong bộ nhớ đệm cho tệp này (cùng ngôn ngữ / mốc từng từ / kiểu việc)."""
    try:
        from smartcut import asr
        path = a[0]
        lang = a[2] if len(a) > 2 else k.get("lang")
        words = a[3] if len(a) > 3 else k.get("words", False)
        task = k.get("task")
        for m in (a[1], "large-v3", "medium", "small", "base", "tiny"):
            cf = os.path.join(asr.DATA, "asr", asr._key(path, m, lang, words, task) + ".json")
            try:
                if json.load(open(cf, encoding="utf-8")).get("ok"):
                    return m
            except Exception:
                pass
    except Exception:
        pass
    return None


def _first_result(transcribe, out_path, ff, voice, opts, log):
    """Bọc bộ nghe giọng: nghe xong giọng TTS (lần gọi đầu) là ghi ngay phụ đề ra <ra.json>.part để Edit đặt lên timeline
    trong lúc còn phân tích video (làm đến đâu hiện đến đó)."""
    if transcribe is None:
        from smartcut import asr
        transcribe = asr.transcribe
    first = [True]

    def tr(*a, **k):
        m0 = _cached_model(a, k) if len(a) >= 2 else None             # đã nghe xong tệp này ở lần chạy trước (kể cả bằng mô hình khác): dùng lại, không nghe lại
        if m0:
            if m0 != a[1]:
                log("Dùng lại kết quả nghe đã lưu ('%s') của %s." % (m0, os.path.basename(str(a[0]))))
            a = (a[0], m0) + tuple(a[2:])
        elif not first[0] and len(a) >= 2 and a[1] == "large-v3":
            try:                                                   # tiếng gốc video dài: medium (nhanh hơn ~2 lần); large-v3 chỉ để cắt khớp giọng TTS
                from smartcut import asr
                if asr.model_ready("medium"):
                    a = (a[0], "medium") + tuple(a[2:])
                    log("Nghe tiếng gốc bằng 'medium' (giọng TTS đã nghe bằng large-v3).")
            except Exception:
                pass
        t0 = time.time()
        r = transcribe(*a, **k)
        try:
            AE_ = __import__("edit_autoedit")
            AE_.trace("Nghe %s bằng '%s': %.1f giây" % (os.path.basename(str(a[0])), a[1] if len(a) > 1 else "?", time.time() - t0))
        except Exception:
            pass
        if first[0]:
            first[0] = False
            set_device(bool(os.environ.get("CUDA_VISIBLE_DEVICES") == "-1"), log, a[1] if len(a) > 1 else None)
            try:
                import edit_render as core
                import edit_autoedit as AE
                ws = sorted([x for x in (r.get("words") or []) if str(x.get("w", "")).strip()], key=lambda x: x["s"])
                if ws and opts.get("subs", True):
                    W, H = core.SIZES[opts["frame"]]
                    total = core.probe(ff, voice).get("dur") or None
                    cues = AE.caption_chunks(ws, AE.caption_style(W, H)["words"], total=total)
                    _write(out_path + ".part", dict(layers=AE.caption_layers(cues, W, H, opts.get("karaoke", True)), words=len(ws)))
                    log("Đã nghe xong giọng: %d dòng phụ đề lên timeline; đang tìm cảnh khớp lời…" % len(cues))
            except Exception as e:
                AE.trace("Không ghi được phụ đề sớm: %s" % e)
        return r
    return tr


def _write(path, data):
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, default=str)
    os.replace(tmp, path)


def main(argv):
    i = argv.index("--tu-dung-task")
    src, out = argv[i + 1], argv[i + 2]
    PROG["path"] = out + ".prog"
    try:
        import edit_autoedit as AE
        AE.crash_guard()                                           # lỗi tầng dưới cũng ghi vết vào tu_dung_log.txt
    except Exception:
        pass
    try:
        job = json.load(open(src, encoding="utf-8"))
        run(job, out)
        return 0
    except Exception:
        tb = traceback.format_exc()
        try:
            import edit_autoedit as AE
            AE.trace("LỖI: " + tb)
        except Exception:
            pass
        try:
            _write(out, dict(error=tb.strip().splitlines()[-1][:500], trace=tb[-4000:]))
        except Exception:
            pass
        return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
