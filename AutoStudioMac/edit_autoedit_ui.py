# -*- coding: utf-8 -*-
"""✨ Tự dựng trong Edit (2.6.30): hộp chọn, chạy SmartCut ở nền, rồi «trình diễn» dựng như clip mẫu:
con trỏ kéo từng cảnh từ góc timeline thả vào đúng chỗ, khung xem đổi theo cảnh vừa đặt, phụ đề hiện dần.
Kết quả là bản dựng thường của Edit: sửa tay, Ctrl+Z (về bản trước khi tự dựng), Xuất MP4 như mọi khi."""
import os, copy, json, math, time, threading
from pathlib import Path
import tkinter as tk
from tkinter import ttk, messagebox, filedialog

import edit_render as core
import edit_autoedit as AE
import edit_timeline as TLm
import theme as T

BG, PANEL, WHITE, MUTED, MINT = T.BG, T.PANEL, T.TEXT, T.MUTED, T.ACCENT
PREF_KEY = "autoedit"
AUDIO_EXT = (".mp3", ".wav", ".m4a", ".aac", ".flac", ".ogg", ".opus", ".wma")
VIDEO_EXT = (".mp4", ".mov", ".mkv", ".webm", ".avi", ".m4v", ".flv", ".ts")


def _prefs(page):
    try:
        return json.loads(page._prefs_file().read_text(encoding="utf-8")).get(PREF_KEY, {}) or {}
    except Exception:
        return {}


def _save_prefs(page, d):
    try:
        f = page._prefs_file()
        f.parent.mkdir(parents=True, exist_ok=True)
        try:
            all_ = json.loads(f.read_text(encoding="utf-8"))
        except Exception:
            all_ = {}
        all_[PREF_KEY] = d
        tmp = f.with_suffix(".tmp")
        tmp.write_text(json.dumps(all_, ensure_ascii=False), encoding="utf-8")
        os.replace(tmp, f)
    except OSError:
        pass


def _label(pairs, value, default=0):
    for k, v in pairs:
        if v == value:
            return k
    return pairs[default][0]


def ask(page, voices, vids):
    """Hộp chọn của ✨ Tự dựng. Trả về dict lựa chọn, hoặc None nếu bấm Hủy."""
    pr = _prefs(page)
    top = tk.Toplevel(page)
    top.title("✨ Tự dựng")
    top.configure(bg=BG)
    top.transient(page.winfo_toplevel())
    top.resizable(False, False)
    state = dict(voices=list(voices), vids=list(vids))
    info = tk.StringVar()

    def show():
        v = state["voices"]
        names = ", ".join(Path(a["path"]).name for a in v[:2]) + (f" (+{len(v) - 2})" if len(v) > 2 else "")
        info.set(("Giọng: " + (names or "chưa có") + "\n" +
                  "Video gốc: " + (f"{len(state['vids'])} tệp — " + ", ".join(Path(p).name for p in state["vids"][:2]) + ("…" if len(state["vids"]) > 2 else "") if state["vids"] else "chưa có")))

    tk.Label(top, text="Tự cắt video gốc theo lời giọng đọc và dựng thành bản hoàn chỉnh: cảnh khớp lời, phụ đề, nhạc nền (zoom chuyển động: tùy chọn, mặc định tắt).\n"
                       "Kết quả vẫn là bản dựng thường của Edit: chọn sai cảnh thì sửa tay, Ctrl+Z về bản cũ.",
             bg=BG, fg=MUTED, font=T.FONTS, justify="left", wraplength=470).grid(row=0, column=0, columnspan=3, padx=14, pady=(12, 6), sticky="w")
    tk.Label(top, textvariable=info, bg=PANEL, fg=WHITE, font=T.FONT, justify="left", anchor="w", padx=10, pady=6, wraplength=330).grid(row=1, column=0, columnspan=2, padx=(14, 6), pady=4, sticky="we")
    side = tk.Frame(top, bg=BG)
    side.grid(row=1, column=2, padx=(0, 14), sticky="n")

    def pick_voice():
        ps = filedialog.askopenfilenames(parent=top, title="Chọn file giọng TTS", filetypes=[("Âm thanh", " ".join("*" + e for e in AUDIO_EXT)), ("Tất cả", "*.*")])
        if not ps:
            return
        ff = page.ff()
        out, t = [], 0.
        for p in ps:
            d = core.probe(ff, p)
            if not d.get("audio") or not d.get("dur"):
                messagebox.showwarning("✨ Tự dựng", "Không đọc được âm thanh: " + Path(p).name, parent=top)
                continue
            out.append(dict(kind="audio", path=str(p), start=round(t, 3), end=round(t + d["dur"], 3), raw=d["dur"], gain=1., speed=1., pitch=False, role="voice", label=Path(p).name))
            t += d["dur"]
        if out:
            state["voices"] = out
            show()

    def pick_videos():
        ps = filedialog.askopenfilenames(parent=top, title="Chọn video gốc (chọn nhiều tệp được)", filetypes=[("Video", " ".join("*" + e for e in VIDEO_EXT)), ("Tất cả", "*.*")])
        if ps:
            state["vids"] = [str(p) for p in ps]
            show()

    page._button(side, "♪ Đổi giọng…", pick_voice).pack(fill="x", pady=2)
    page._button(side, "▶ Đổi video…", pick_videos).pack(fill="x", pady=2)
    show()

    v_frame = tk.StringVar(value=_label(AE.FRAMES, pr.get("khung", "1920 × 1080")))      # 2.6.33: khóa mới -> mặc định Ngang 16:9 (bạn làm video ngang)
    v_pace = tk.StringVar(value=_label(AE.PACES, pr.get("pace", "fast")))
    v_motion = tk.StringVar(value=_label(AE.MOTIONS, pr.get("zoom", "off")))              # 2.6.33: khóa mới -> mặc định Không zoom
    v_subs = tk.BooleanVar(value=pr.get("subs", True))
    v_bgm = tk.BooleanVar(value=pr.get("bgm", True))
    v_bgmv = tk.StringVar(value=str(pr.get("bgmv", 10)))
    v_show = tk.BooleanVar(value=pr.get("show", True))
    v_fit = tk.StringVar(value=_label(AE.FITS, pr.get("fit", "fill")))
    v_trans = tk.BooleanVar(value=pr.get("trans", True))
    v_speed = tk.BooleanVar(value=pr.get("speed", True))
    v_kara = tk.BooleanVar(value=pr.get("karaoke", True))
    v_duck = tk.BooleanVar(value=pr.get("duck", True))
    v_judge = tk.BooleanVar(value=pr.get("judge", True))
    v_color = tk.BooleanVar(value=pr.get("color", True))
    rows = (("Khung hình", ttk.Combobox(top, textvariable=v_frame, values=[k for k, _ in AE.FRAMES], state="readonly", width=40)),
            ("Video khác tỉ lệ khung", ttk.Combobox(top, textvariable=v_fit, values=[k for k, _ in AE.FITS], state="readonly", width=40)),
            ("Nhịp cắt", ttk.Combobox(top, textvariable=v_pace, values=[k for k, _ in AE.PACES], state="readonly", width=40)),
            ("Zoom chuyển động", ttk.Combobox(top, textvariable=v_motion, values=[k for k, _ in AE.MOTIONS], state="readonly", width=40)),
            ("Âm lượng nhạc nền (%)", ttk.Spinbox(top, from_=3, to=30, width=6, textvariable=v_bgmv)))
    for r, (name, w) in enumerate(rows, 2):
        tk.Label(top, text=name, bg=BG, fg=WHITE, font=T.FONT).grid(row=r, column=0, padx=14, pady=3, sticky="w")
        w.grid(row=r, column=1, columnspan=2, padx=(0, 14), pady=3, sticky="w")
    sw = tk.Frame(top, bg=BG)
    sw.grid(row=7, column=0, columnspan=3, padx=14, pady=(6, 2), sticky="w")
    sw2 = tk.Frame(sw, bg=BG)
    sw2.pack(side="right", anchor="n", padx=(18, 0))
    for box, text, var in ((sw, "Phụ đề ngắn kiểu Shorts", v_subs), (sw, "Tô sáng chữ đang đọc", v_kara), (sw, "Nhạc nền tự tạo (miễn bản quyền)", v_bgm),
                           (sw, "Nhạc nhỏ đi khi có giọng", v_duck), (sw2, "Chuyển cảnh bằng hình (chớp)", v_trans), (sw2, "Tự tăng / giảm tốc cảnh", v_speed),
                           (sw2, "Đổi cảnh rung / xấu (chấm bằng AI nếu đã tải)", v_judge), (sw, "Màu đồng bộ kiểu điện ảnh", v_color), (sw2, "Xem các con trỏ dựng", v_show)):
        T.Switch(box, text, var).pack(anchor="w", pady=1)
    res = {}

    def ok():
        if not state["voices"]:
            return messagebox.showinfo("✨ Tự dựng", "Chưa có giọng: bấm «♪ Đổi giọng…» để chọn file giọng TTS.", parent=top)
        if not state["vids"]:
            return messagebox.showinfo("✨ Tự dựng", "Chưa có video gốc: bấm «▶ Đổi video…».", parent=top)
        try:
            bv = max(3., min(30., float(str(v_bgmv.get()).replace(",", "."))))
        except ValueError:
            bv = 10.
        res.update(voices=state["voices"], vids=state["vids"],
                   frame=dict(AE.FRAMES).get(v_frame.get()) or page.p["size"], frame_key=dict(AE.FRAMES).get(v_frame.get()),
                   pace=dict(AE.PACES).get(v_pace.get(), "fast"), motion=dict(AE.MOTIONS).get(v_motion.get(), "off"),
                   subs=bool(v_subs.get()), bgm=bool(v_bgm.get()), bgm_vol=bv / 100., show=bool(v_show.get()),
                   fit=dict(AE.FITS).get(v_fit.get(), "fill"), trans="on" if v_trans.get() else "off", speed="on" if v_speed.get() else "off",
                   karaoke=bool(v_kara.get()), duck=bool(v_duck.get()), judge=bool(v_judge.get()), color="on" if v_color.get() else "off")
        _save_prefs(page, dict(khung=res["frame_key"], pace=res["pace"], zoom=res["motion"], subs=res["subs"], bgm=res["bgm"], bgmv=bv, show=res["show"],
                               fit=res["fit"], trans=res["trans"] == "on", speed=res["speed"] == "on", karaoke=res["karaoke"], duck=res["duck"], judge=res["judge"], color=res["color"] == "on"))
        top.destroy()

    bar = tk.Frame(top, bg=BG)
    bar.grid(row=8, column=0, columnspan=3, pady=(8, 12))
    page._button(bar, "✨ Dựng", ok, accent=True).pack(side="left", padx=4)
    page._button(bar, "Hủy", top.destroy).pack(side="left", padx=4)
    try:
        import edit_ask
        edit_ask.place_over_app(top, page)
    except Exception:
        pass
    top.grab_set()
    page.wait_window(top)
    return res or None


log_path, trace, _crash_guard = AE.log_path, AE.trace, AE.crash_guard


def child_cmd(src, out):
    import appinfo
    return appinfo.self_cmd(["--tu-dung-task", src, out])


def kill_tree(p):
    """Dừng hẳn tiến trình tính và mọi tiến trình con của nó (ffmpeg giải mã cảnh), không để chạy ngầm ăn CPU."""
    import subprocess
    try:
        if os.name == "nt":
            subprocess.run(["taskkill", "/T", "/F", "/PID", str(p.pid)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000), timeout=15)
        else:
            import signal
            os.killpg(p.pid, signal.SIGKILL)
    except Exception:
        pass
    try:
        p.kill()
    except Exception:
        pass
    try:
        p.wait(timeout=15)
    except Exception:
        pass


def stop_controls(page, cmd=None):
    """Nút dừng dễ thấy khi Tự dựng đang chạy: nút ✨ Tự dựng thành «■ Dừng tự dựng» và thêm «■ Dừng» trên thanh tiến trình.
    cmd=None: trả nút về như cũ."""
    b = getattr(page, "auto_button", None)
    try:
        if b is not None:
            if cmd:
                b.configure(text="■ Dừng tự dựng", kind="danger", command=cmd, state="normal")
            else:
                b.configure(text="✨ Tự dựng", kind="primary", command=page.auto_build, state="normal")
        sb = getattr(page, "_auto_stopb", None)
        if cmd:
            if sb is None:
                sb = page._auto_stopb = T.Btn(page.bar, "■ Dừng", cmd, kind="danger", padx=10, pady=3, font=T.FONTB)
            sb.configure(command=cmd, state="normal", text="■ Dừng")
            if not sb.winfo_ismapped():
                sb.pack(side="right", padx=(4, 8), before=page.bar_info)
        elif sb is not None:
            sb.pack_forget()
    except Exception:
        pass


def request_stop(page, token):
    """Bấm Dừng lúc đang phân tích: dừng tiến trình tính (cả ffmpeg con), bản dựng giữ nguyên."""
    if token.is_set():
        return
    token.set()
    trace("Người dùng bấm Dừng")
    page.message.set("✨ Tự dựng: đang dừng…")
    for b in (getattr(page, "auto_button", None), getattr(page, "_auto_stopb", None)):
        try:
            b.configure(text="Đang dừng…", state="disabled")
        except Exception:
            pass


LAST = {"pct": 0}


def run_child(cmd, out, say, cancel, env=None, poll=.3, run=None, on_part=None):
    """Chạy phần tính trong tiến trình riêng, báo tiến độ từ <out>.prog. Trả về (kết quả dict hoặc None, mã thoát, chữ tiến độ cuối)."""
    import subprocess
    prog = out + ".prog"
    kw = dict(stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, env=env)
    if os.name == "nt":
        kw["creationflags"] = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)
    else:
        kw["start_new_session"] = True                              # dừng: giết cả nhóm (cả ffmpeg con của nó)
    LAST["pct"] = 0
    p = (run or subprocess.Popen)(cmd, **kw)
    last, seen, part_seen = "Đang chuẩn bị", None, False
    while True:
        rc = p.poll()
        if on_part and not part_seen and os.path.exists(out + ".part"):
            try:
                data = json.load(open(out + ".part", encoding="utf-8"))
                part_seen = True
                on_part(data)
            except Exception:
                pass
        try:
            txt = open(prog, encoding="utf-8").read().strip()
        except Exception:
            txt = ""
        if txt and txt != seen:
            seen = txt
            pct, _, t = txt.partition(" ")
            last = t or last
            try:
                LAST["pct"] = int(pct)
                say(last, int(pct))
            except ValueError:
                say(txt)
        if rc is not None:
            break
        if cancel():
            kill_tree(p)
            return None, -1, last
        time.sleep(poll)
    res = None
    try:
        res = json.load(open(out, encoding="utf-8"))
    except Exception:
        res = None
    return res, rc, last


def ensure_cuda(say, token):
    """Máy có card NVIDIA nhưng chưa có thư viện GPU (CUDA) thì nghe giọng chạy CPU (chậm cả giờ): tự tải thư viện GPU (~1 GB, một lần)
    trước khi phân tích. Tải lỗi / bấm Dừng thì chạy tiếp và ghi rõ lý do chạy CPU."""
    try:
        from smartcut import asr
        if not asr.have() or not asr.has_nvidia() or asr.cuda_libs_ok():
            trace("GPU: %s" % ("có card NVIDIA, đủ thư viện CUDA" if asr.have() and asr.has_nvidia() else "không thấy card NVIDIA"))
            return
        from datahub import packs
        trace("GPU: có card NVIDIA nhưng chưa có thư viện CUDA -> tự tải")
        say("Máy có card NVIDIA: tải thư viện GPU (CUDA, ~1 GB, chỉ một lần) để nghe giọng bằng GPU…", 0)

        class _Ev:
            def is_set(self):
                return token.is_set()
        ctx = packs.Ctx(progress=lambda pct, text="": say(text or "Đang tải thư viện GPU…", pct), log=lambda t: trace("CUDA: " + str(t)), stop_event=_Ev())
        packs.Cuda().install(ctx)
        asr.reset_gpu()
        trace("Đã tải xong thư viện CUDA")
    except Exception as e:
        trace("Không tải được thư viện GPU: %s -> nghe giọng bằng CPU" % e)
        say("Không tải được thư viện GPU (%s): nghe giọng bằng CPU, chậm hơn" % str(e)[:80])
    ensure_large(say, token)


def ensure_large(say, token):
    """Máy có card NVIDIA: tải mô hình large-v3 (~3 GB, một lần) ngay trong app, có thanh tiến trình, trước khi nghe giọng
    (không để tiến trình tính tải ngầm trông như đứng im)."""
    try:
        from smartcut import asr
        if not asr.have() or not asr.has_nvidia() or token.is_set():
            return
        from datahub import packs
        pk = [x for x in packs.make_packs() if getattr(x, "key", "") == "whisper_large-v3"]
        if not pk or pk[0].complete():
            return
        trace("Tải mô hình large-v3 trong app")
        say("Tải mô hình nghe giọng large-v3 (~3 GB, chỉ một lần)…", 0)

        class _Ev:
            def is_set(self):
                return token.is_set()
        ctx = packs.Ctx(progress=lambda pct, text="": say(text or "Đang tải large-v3…", pct), log=lambda t: trace("large-v3: " + str(t)), stop_event=_Ev())
        pk[0].install(ctx)
        trace("Đã tải xong large-v3")
    except Exception as e:
        trace("Không tải được large-v3: %s" % e)
        say("Không tải được large-v3 (%s): tiến trình nghe giọng sẽ thử tải lại hoặc dùng mô hình đã có" % str(e)[:80])


def stage_inputs(page, ff, opts):
    """Giọng và video gốc chọn trong hộp (chưa có trên Edit) hiện ngay lên timeline lúc đang phân tích: xem / nghe được, không để Edit trống.
    Một bước Ctrl+Z về bản trước. Bản dựng xong sẽ thay hàng Video / Âm thanh này."""
    have_v, have_vid = AE.find_inputs(page.p)
    want_v, want_vid = opts.get("voices") or [], opts.get("vids") or []
    same_voice = [a.get("path") for a in have_v] == [a.get("path") for a in want_v]
    if same_voice and have_vid == list(want_vid):
        return False
    page.checkpoint()
    if not same_voice:
        page.p["audio"] = [a for a in page.p["audio"] if TLm.audio_role(a) == "bgm"] + [copy.deepcopy(a) for a in want_v]
    if have_vid != list(want_vid):
        clips = []
        for v in want_vid:
            d = core.probe(ff, v)
            clips.append(dict(path=v, **{"in": 0., "out": d.get("dur") or 5.}, max=d.get("dur") or 3600., audio=d.get("audio", False)))
        page.p["clips"] = clips
    if opts.get("frame") and opts["frame"] in core.SIZES:
        page.p["size"] = opts["frame"]
        page.res.set(opts["frame"])
    page.sel = None
    page.refresh()
    try:
        page._auto_zoom()
    except Exception:
        pass
    trace("Đặt sẵn %d giọng, %d video lên Edit để xem trong lúc phân tích" % (len(want_v), len(want_vid)))
    return True


def start(page, opts=None, transcribe_spec=None):
    """Nút ✨ Tự dựng. opts / transcribe_spec chỉ dùng cho kiểm thử (bỏ qua hộp chọn / bộ nghe giọng giả «thư_mục:module:hàm»).
    Phần tính nặng chạy trong tiến trình riêng (edit_autoedit_job): thư viện tầng dưới có sập thì AutoStudio vẫn mở,
    báo đang ở bước nào và tự chạy lại một lần ở chế độ an toàn (nghe giọng bằng CPU, tắt hiểu hình ảnh, một luồng)."""
    if page.rendering or page.aligning or page.scan_token is not None:
        return page.err("Chờ việc đang chạy xong rồi bấm ✨ Tự dựng.")
    try:
        from smartcut import asr
    except Exception as e:
        return page.err("Không nạp được SmartCut: %s" % e)
    if transcribe_spec is None and not asr.have():
        return page.err("Bản cài này chưa có thư viện nghe giọng (faster-whisper) nên chưa tự dựng được. Cài lại bằng build.bat (cần internet).")
    voices, vids = AE.find_inputs(page.p)
    if opts is None:
        opts = ask(page, voices, vids)
        if not opts:
            return
    model = "auto"                          # tiến trình tính tự chọn: large-v3 (GPU hoặc đã tải), không thì medium (xem AE.pick_voice_model)
    page.on_hide()
    ff = page.ff()
    try:
        stage_inputs(page, ff, opts)
    except Exception as e:
        trace("Không đặt được giọng / video lên Edit trước: %s" % e)
    _crash_guard()
    trace("=== Tự dựng bắt đầu · %s · khung %s · %d giọng · %d video · %s" % (
        getattr(__import__("appinfo"), "VERSION", "?"), opts.get("frame"), len(opts.get("voices") or []), len(opts.get("vids") or []),
        {k: v for k, v in opts.items() if k not in ("voices", "vids", "_judge")}))
    page.aligning = True
    page.cancel = threading.Event()
    token = page.cancel
    page.stop_btn.configure(state="normal", text="Dừng tự dựng", command=lambda: request_stop(page, token))
    page.stop_btn.pack(side="right", padx=2)
    stop_controls(page, lambda: request_stop(page, token))
    page.align_button.configure(state="disabled")
    page.message.set("✨ Tự dựng: đang chuẩn bị…")
    page._bar_show("✨ Tự dựng")
    say = lambda t, pct=None: page.q.put(("status", f"✨ Tự dựng: {str(t).rstrip('… .')}" + (f" {int(pct)}%" if pct is not None else "")))
    import tempfile
    folder = tempfile.mkdtemp(prefix="tudung_")
    job = dict(ff=ff, model=model, voices=opts["voices"], vids=opts["vids"],
               opts={k: v for k, v in opts.items() if k not in ("voices", "vids", "_judge")})
    env = dict(os.environ)
    if transcribe_spec:
        env["AUTOSTUDIO_TUDUNG_FAKE_ASR"] = transcribe_spec

    def work():
        res, steps = None, []
        try:
            ensure_cuda(say, token)
            for safe in (False, True):
                if safe and LAST["pct"] >= 76:                      # sập SAU khi đã nghe + phân tích xong (6/6): chạy lại nhẹ, giữ GPU, dùng lại mọi kết quả đã lưu
                    safe = "light"
                job["safe"] = safe
                src, out = os.path.join(folder, "vao_%s.json" % safe), os.path.join(folder, "ra_%s.json" % safe)
                with open(src, "w", encoding="utf-8") as f:
                    json.dump(job, f, ensure_ascii=False, default=str)
                if safe == "light":
                    say("Lần trước bị sập ở bước «%s» (đã phân tích xong): chạy lại phần cuối, dùng lại kết quả đã lưu, bỏ bước AI chấm cảnh" % steps[-1])
                elif safe:
                    say("Lần trước bị sập ở bước «%s»: chạy lại bằng CPU, dùng lại phần đã nghe xong" % steps[-1])
                e2 = dict(env, CUDA_VISIBLE_DEVICES="-1") if safe is True else env     # chế độ an toàn: không cho thư viện nào dùng card đồ họa
                got, rc, last = run_child(child_cmd(src, out), out, say, token.is_set, e2,
                                          on_part=lambda d: page.q.put(("call", lambda: show_part(page, token, d))))
                steps.append(last)
                if token.is_set():
                    res = InterruptedError()
                    break
                if got and got.get("plan"):
                    res = (got["plan"], got["rep"])
                    break
                if got and got.get("error"):                           # lỗi Python bình thường: báo luôn, chạy lại cũng thế
                    trace("Tiến trình tính báo lỗi: " + got.get("trace", got["error"]))
                    res = RuntimeError(got["error"])
                    break
                trace("Tiến trình tính bị sập (mã %s) ở bước: %s" % (rc, last))
            if res is None:
                res = RuntimeError("Phần tính của Tự dựng bị sập ở bước «%s» (cả lần chạy lại an toàn). "
                                   "AutoStudio vẫn mở; bản dựng không đổi. Gửi file %s để sửa." % (steps[-1] if steps else "?", log_path()))
        except Exception as e:
            import traceback
            trace("LỖI: " + traceback.format_exc())
            res = e
        finally:
            try:
                import shutil
                shutil.rmtree(folder, ignore_errors=True)
            except Exception:
                pass
        page.q.put(("call", lambda: _done(page, token, res, opts)))
    threading.Thread(target=work, daemon=True).start()


def show_part(page, token, data):
    """Phụ đề nghe được từ giọng lên hàng Chữ ngay (trước khi chọn xong cảnh). Bản dựng xong sẽ đặt lại."""
    if token.is_set() or not page.aligning or page.rendering:
        return
    page.p["layers"] = [o for o in page.p["layers"] if not o.get("_early")] + [dict(o, _early=True) for o in data.get("layers") or []]
    page.refresh()
    trace("Đặt sớm %d dòng phụ đề lên timeline" % len(data.get("layers") or []))


def _release(page):
    page._bar_hide()
    page.aligning = False
    page.stop_btn.pack_forget()
    page.stop_btn.configure(state="normal", text="Dừng xuất", command=page.stop)
    page.align_button.configure(state="normal")
    stop_controls(page, None)


def _done(page, token, res, opts):
    if token.is_set() or isinstance(res, InterruptedError):
        _release(page)
        return page.message.set("Đã dừng tự dựng; bản dựng không đổi.")
    if isinstance(res, Exception):
        _release(page)
        page.message.set("Chưa tự dựng được: " + str(res).splitlines()[0][:200])
        return page.err(res)
    plan, rep = res
    page.p["layers"] = [o for o in page.p["layers"] if not o.get("_early")]       # phụ đề đặt sớm: bản dựng đặt lại (không nằm trong bước Ctrl+Z)
    bak = page._backup_project() if page.has_content() else None
    page.checkpoint()                                       # một bước Ctrl+Z: về đúng bản trước khi bấm ✨ Tự dựng
    keep = [copy.deepcopy(o) for o in page.p["layers"] if o["kind"] in ("image", "video") and not o.get("auto")]     # logo / nhãn dán / video chồng của bạn giữ lại
    page._reset_data()
    page.p["size"] = plan["size"]
    page.p["source_gain"] = plan["source_gain"]
    page.res.set(page.p["size"])
    final = dict(clips=plan["clips"], audio=plan["audio"], layers=keep + plan["layers"])
    rep["bak"] = str(bak) if bak else ""
    if opts.get("show", True):
        Director(page, final, rep).run()
    else:
        page.p.update(copy.deepcopy(final))
        _finish(page, rep)


def _finish(page, rep):
    trace("Đã đặt bản dựng vào Edit")
    _release(page)
    page.sel = None
    page.t = 0.
    page.refresh()
    page._auto_zoom()
    mins = rep["total"] / 60
    extra = [x for x in (
        f"{rep.get('framed')} cảnh canh theo người" if rep.get("framed") else "",
        f"{rep.get('blurbg')} cảnh trên nền mờ" if rep.get("blurbg") else "",
        f"{rep.get('trans')} chỗ chớp chuyển cảnh" if rep.get("trans") else "",
        f"{rep.get('slow')} cảnh chậm, {rep.get('fast')} cảnh nhanh" if rep.get("slow") or rep.get("fast") else "",
        f"{rep.get('pans')} cảnh lia ngang" if rep.get("pans") else "",
        f"đổi {rep.get('repeats')} cảnh lặp" if rep.get("repeats") else "",
        f"đổi {rep.get('shaky', 0) + rep.get('ugly', 0)} cảnh rung / xấu" if rep.get("shaky") or rep.get("ugly") else "",
        "màu đồng bộ" if rep.get("graded") else "",
        f"{rep.get('faces')} cảnh rõ mặt nhân vật chính" if rep.get("faces") else "") if x]
    msg = (f"✨ Đã tự dựng: {rep['clips']} cảnh từ {rep['videos']} video, dài {int(rep['total'] // 60)}:{int(rep['total'] % 60):02d}"
           + (f", {rep['captions']} dòng phụ đề tô sáng chữ" if rep["captions"] else "") + (", nhạc nền nhỏ đi khi có giọng" if rep["bgm"] else "")
           + (" · " + ", ".join(extra) if extra else "")
           + ". Tiếng video gốc đã tắt. Cảnh chọn sai: chọn clip rồi sửa / thay; Ctrl+Z để về bản trước.")
    if rep.get("missing"):
        msg += f" ⚠ Thiếu cảnh hợp lệ cho {rep['missing']} đoạn lời: đã kéo dài cảnh bên cạnh, nên thêm video gốc."
    if rep.get("face_note"):
        msg += " ⚠ Chưa chèn được cảnh mặt nhân vật chính: " + rep["face_note"]
    page.message.set(msg)
    try:
        import notifysound
        notifysound.chime(page)
    except Exception:
        pass
    return mins


class Worker:
    """Một «người dựng» có con trỏ màu riêng: lần lượt kéo các món của mình vào hàng timeline của mình."""

    def __init__(self, name, colour, lane, jobs, start_delay, per):
        self.name, self.colour, self.lane, self.jobs = name, colour, lane, list(jobs)
        self.delay, self.per = start_delay, per
        self.i, self.t0, self.src, self.dst = 0, None, None, None
        self.pos = None
        self.trail = []

    def done(self):
        return self.i >= len(self.jobs)


class Director:
    """Trình diễn dựng như clip mẫu: NHIỀU con trỏ màu chạy CÙNG LÚC (Cảnh, Phụ đề, Âm thanh, Hiệu ứng), mỗi con một hàng timeline,
    con trỏ «Màu» trên khung xem, dòng thư viện sáng lên khi được lấy, ô nhật ký dựng chạy trên khung xem, chớp sáng chỗ vừa thả.
    Khoảng 5 giây dù có hàng trăm cảnh; «Bỏ qua ▶▶» là xong ngay."""
    TOTAL = 5.0
    TICK = 16
    COLOURS = dict(clip="#22e3c4", clip2="#5dff7a", text="#ff4fc3", voice="#4aa8ff", music="#38d6ff", fx="#ffd23a", speed="#ff8a2b", look="#b072ff")
    NAMES = ("Cảnh 1", "Cảnh 2", "Phụ đề", "Giọng", "Nhạc", "Hiệu ứng", "Tốc độ")

    def __init__(self, page, final, rep):
        self.page, self.final, self.rep = page, final, rep
        self.skip = False
        self.abort = False
        self.log = []
        self.sparks = []
        self.dirty = 0.
        self.t_start = None
        voices = [a for a in final["audio"] if a.get("role") != "bgm"]
        bgms = [a for a in final["audio"] if a.get("role") == "bgm"]
        texts = [o for o in final["layers"] if o["kind"] == "text"]
        imgs = [o for o in final["layers"] if o["kind"] != "text"]
        clips = final["clips"]
        self.starts, t = [], 0.
        for c in clips:
            self.starts.append(t)
            t += core.amount(c)
        idx = list(range(len(clips)))
        k = max(1, -(-len(idx) // 40))                                  # nhóm cảnh: tối đa ~40 lần thả cho cả hai con trỏ Cảnh
        cg = [idx[i:i + k] for i in range(0, len(idx), k)]
        tk_ = max(1, -(-len(texts) // 20))
        tg = [texts[i:i + tk_] for i in range(0, len(texts), tk_)]
        bk = max(1, -(-len(bgms) // 6))
        bg_ = [bgms[i:i + bk] for i in range(0, len(bgms), bk)]
        span = self.TOTAL - .9
        per = lambda n, d=0.: max(.12, (span - d) / max(1, n))
        fx = [i for i, c in enumerate(clips) if c.get("tr") or c.get("pan") or c.get("beats") or c.get("punch")]
        fx = fx[::max(1, -(-len(fx) // 16))]
        sp = [i for i, c in enumerate(clips) if c.get("speed")][:12]
        A, B = cg[0::2], cg[1::2]
        self.workers = [                                                # 7 con trỏ trên timeline + 1 con trỏ «Màu» trên khung xem, cùng chạy
            Worker("Cảnh 1", self.COLOURS["clip"], 0, [("clip", g) for g in A], 0., per(len(A))),
            Worker("Cảnh 2", self.COLOURS["clip2"], 0, [("clip", g) for g in B[::-1]], .15, per(len(B), .15)),
            Worker("Phụ đề", self.COLOURS["text"], 3, [("text", g) for g in tg], .35, per(len(tg), .35)),
            Worker("Giọng", self.COLOURS["voice"], 4, [("audio", [a]) for a in voices] + ([("layer", imgs)] if imgs else []), 0., .6),
            Worker("Nhạc", self.COLOURS["music"], 4, [("audio", g) for g in bg_], .5, per(len(bg_), .5)),
            Worker("Hiệu ứng", self.COLOURS["fx"], 0, [("fx", i) for i in fx], .9, per(len(fx), .9)),
            Worker("Tốc độ", self.COLOURS["speed"], 0, [("speed", i) for i in sp], 1.1, per(len(sp), 1.1)),
        ]
        self.workers = [w for w in self.workers if w.jobs]

    # ---------------------------------------------------------------- vòng chạy
    def run(self):
        p = self.page
        p.stop_btn.configure(state="normal", text="Bỏ qua ▶▶", command=self.finish_now)
        stop_controls(p, self.abort_now)
        p._bar_hide()
        import edit_timeline as TLm
        p.p["clips"] = [TLm.gap_clip(core.amount(c)) for c in self.final["clips"]]     # hàng Video đủ độ dài ngay từ đầu, các con trỏ lấp dần từng chỗ
        p.refresh(inspect=False)
        self.t_start = time.monotonic()
        p.message.set("✨ Đang dựng: các con trỏ đặt cảnh, phụ đề, giọng, nhạc, hiệu ứng cùng lúc… (Bỏ qua ▶▶ để xong ngay)")
        self.say("Tự dựng", "#ffffff", f"{len(self.final['clips'])} cảnh · {sum(1 for o in self.final['layers'] if o['kind'] == 'text')} dòng chữ · {len(self.workers) + 1} con trỏ cùng chạy")
        p.after(30, self.tick)

    def finish_now(self):
        self.skip = True

    def abort_now(self):
        self.abort = True

    def say(self, who, colour, text):
        self.log.append((who, colour, text))
        self.log = self.log[-7:]

    def _home(self, w):
        k = self.NAMES.index(w.name) if w.name in self.NAMES else 0
        return (150 + 24 + 34 * k, 4)

    def _x(self, t):
        import edit_tab
        p = self.page
        return edit_tab.TL_X + (t - p.tleft) * (getattr(p, "tscale", 1.) or 1.)

    def _lane_y(self, lane):
        lanes = getattr(self.page, "_lanes", None)
        if not lanes:
            return 40
        yy, hh = lanes[min(lane, len(lanes) - 1)]
        return yy + hh / 2

    def _target(self, w, kind, item):
        p = self.page
        if kind == "clip":
            t = self.starts[item[0]]
        elif kind in ("fx", "speed"):
            t = self.starts[item] + .2
        else:
            t = float(item[0].get("start", 0))
        x = max(150 + 6, min(p.timeline.winfo_width() - 24, self._x(t) + 8))
        return (x, self._lane_y(w.lane))

    def _commit(self, w, kind, item):
        p = self.page
        if kind == "clip":
            for i in item:
                p.p["clips"][i] = copy.deepcopy(self.final["clips"][i])
            last = self.final["clips"][item[-1]]
            self.placed = getattr(self, "placed", 0) + len(item)
            self.say(w.name, w.colour, f"cảnh {item[-1] + 1} ({self.placed}/{len(self.final['clips'])}) · {Path(last['path']).name[:20]}")
            p.t = self.starts[item[-1]] + core.amount(last) * .45
            try:
                iid = f"clips:{item[-1]}"
                p.media_list.selection_set(iid)
                p.media_list.see(iid)
            except Exception:
                pass
        elif kind == "text":
            p.p["layers"].extend(copy.deepcopy(item))
            self.say(w.name, w.colour, f"«{item[0]['text'][:24]}»" + (" · tô sáng chữ" if item[0].get("kara") else ""))
        elif kind == "audio":
            p.p["audio"].extend(copy.deepcopy(item))
            self.say(w.name, w.colour, "giọng đọc vào hàng Âm thanh" if item[0].get("role") != "bgm" else f"nhạc nền {len(item)} đoạn · nhỏ đi khi có giọng")
        elif kind == "layer":
            p.p["layers"].extend(copy.deepcopy(item))
            self.say(w.name, w.colour, "giữ logo / nhãn dán của bạn")
        elif kind == "fx":
            c = self.final["clips"][item]
            what = "chớp trắng" if c.get("tr") == "flash" else "chớp đen" if c.get("tr") == "black" else "lia ngang" if c.get("pan") else "giật zoom theo chữ" if c.get("beats") else "giật zoom"
            self.say(w.name, w.colour, f"cảnh {item + 1}: {what}")
        elif kind == "speed":
            c = self.final["clips"][item]
            self.say(w.name, w.colour, f"cảnh {item + 1}: {c['speed']:g}× " + ("chậm lại" if c["speed"] < 1 else "nhanh lên"))
        x, y = w.dst
        self.sparks.append([x, y, time.monotonic(), w.colour])
        self.dirty = time.monotonic()

    # ---------------------------------------------------------------- vẽ
    def _cursor(self, q, x, y, colour, label, tag):
        pts = (x, y, x, y + 21, x + 5.5, y + 16, x + 9.5, y + 25, x + 13.5, y + 23, x + 9.5, y + 14.5, x + 16, y + 14.5)
        q.create_polygon(*[v + 2 for v in pts], fill="#000000", outline="", tags=tag)
        q.create_polygon(*pts, fill=colour, outline="#ffffff", width=1.5, tags=tag)
        tw = 8 + 7 * len(label)
        q.create_rectangle(x + 16, y + 16, x + 16 + tw, y + 31, fill=colour, outline="", tags=tag)
        q.create_text(x + 20, y + 23.5, text=label, anchor="w", fill="#0b0d14", font=(T.FONTB[0], 8, "bold"), tags=tag)

    def _paint(self, now):
        p = self.page
        q = p.timeline
        q.delete("autocur")
        for s in list(self.sparks):                                    # chớp sáng chỗ vừa thả: vòng màu nở ra rồi tắt
            x, y, t0, col = s
            age = now - t0
            if age > .45:
                self.sparks.remove(s)
                continue
            r = 6 + 40 * age
            q.create_oval(x - r, y - r * .55, x + r, y + r * .55, outline=col, width=max(1, 3 - 5 * age), tags="autocur")
            for k in range(6):
                import math
                a = k * math.pi / 3 + age * 3
                q.create_line(x + math.cos(a) * r * .6, y + math.sin(a) * r * .4, x + math.cos(a) * r, y + math.sin(a) * r * .6, fill=col, width=2, tags="autocur")
        for w in self.workers:
            for k, (tx, ty) in enumerate(w.trail[-8:]):                 # vệt sáng phía sau con trỏ
                rr = 1 + k * .45
                q.create_oval(tx - rr, ty - rr, tx + rr, ty + rr, fill=w.colour, outline="", tags="autocur")
            if w.pos is None:
                continue
            x, y = w.pos
            if w.t0 is not None and not w.done():
                kind, item = w.jobs[w.i]
                if kind in ("fx", "speed"):
                    c0 = self.final["clips"][item]
                    badge = (f"{c0['speed']:g}×" if kind == "speed" else ("⚡" if c0.get("tr") else "⤢" if c0.get("pan") else "✦ zoom"))
                    q.create_text(x + 2, y - 16, text=badge, fill=w.colour, font=(T.FONTB[0], 11, "bold"), tags="autocur")
                elif kind in ("clip", "text", "audio", "layer"):
                    first = self.final["clips"][item[0]] if kind == "clip" else item[0]
                    n = len(item)
                    name = Path(first.get("path", "")).name if kind in ("clip", "audio") and first.get("path") else (first.get("text", "") if kind == "text" else "")
                    gw = 58 + min(80, 10 * n)
                    q.create_rectangle(x - 12, y - 11, x - 12 + gw, y + 9, fill=w.colour, outline="#ffffff", width=2, tags="autocur")
                    q.create_text(x - 6, y - 1, text=(name[:12] + (f" +{n - 1}" if n > 1 else "")), anchor="w", fill="#0b0d14", font=(T.FONTS[0], 8, "bold"), tags="autocur")
            self._cursor(q, x, y, w.colour, w.name, "autocur")
        self._paint_preview(now)

    def _paint_preview(self, now):
        """Ô nhật ký dựng + con trỏ «Màu» chỉnh zoom / màu trên khung xem."""
        import math
        p = self.page
        c = p.preview
        c.delete("autolog")
        try:
            x, y, w, h = p.geom()
        except Exception:
            return
        bw = min(300, max(190, w * .9))
        lines = self.log[-7:]
        bh = 26 + 17 * len(lines)
        bx, by = 10, 10
        c.create_rectangle(bx, by, bx + bw, by + bh, fill="#0b0d14", outline="#3a3f58", width=1, tags="autolog")
        c.create_rectangle(bx, by, bx + bw, by + 20, fill="#171b2b", outline="", tags="autolog")
        dot = "#22e3c4" if int(now * 4) % 2 else "#0f6f62"
        c.create_oval(bx + 8, by + 6, bx + 16, by + 14, fill=dot, outline="", tags="autolog")
        c.create_text(bx + 22, by + 10, text="NHẬT KÝ DỰNG", anchor="w", fill="#e9ecf5", font=(T.FONTB[0], 8, "bold"), tags="autolog")
        done = sum(len(w.jobs) if w.done() else w.i for w in self.workers)
        alljobs = max(1, sum(len(w.jobs) for w in self.workers))
        c.create_text(bx + bw - 8, by + 10, text=f"{round(100 * done / alljobs)}%", anchor="e", fill="#22e3c4", font=(T.FONTB[0], 8, "bold"), tags="autolog")
        for k, (who, col, text) in enumerate(lines):
            yy = by + 30 + 17 * k
            c.create_text(bx + 8, yy, text="▸ " + who, anchor="w", fill=col, font=(T.FONTB[0], 8, "bold"), tags="autolog")
            c.create_text(bx + 82, yy, text=text, anchor="w", fill="#c9cfe2", font=(T.FONTS[0], 8), tags="autolog")
        a = (now - (self.t_start or now)) * 1.7                       # con trỏ «Màu» đi vòng trên hình như đang chỉnh zoom / màu
        px, py = x + w / 2 + math.cos(a) * w * .28, y + h * .55 + math.sin(a * 1.3) * h * .18
        c.create_rectangle(x + w * .2, y + h * .2, x + w * .8, y + h * .8, outline=self.COLOURS["look"], dash=(5, 4), width=2, tags="autolog")
        self._cursor(c, px, py, self.COLOURS["look"], "Màu", "autolog")

    def tick(self):
        try:
            return self._tick()
        except Exception:
            import traceback
            trace("LỖI hiệu ứng con trỏ: " + traceback.format_exc())
            try:
                self.finish_now_apply()                              # lỗi vẽ con trỏ không được làm mất bản dựng
            except Exception:
                trace("LỖI áp bản dựng: " + traceback.format_exc())
                _release(self.page)

    def _tick(self):
        p = self.page
        if self.abort:
            return self.abort_apply()
        if self.skip:
            return self.finish_now_apply()
        now = time.monotonic()
        el = now - self.t_start
        busy = False
        for w in self.workers:
            if w.done():
                if w.pos is not None:                                    # xong việc: con trỏ về góc
                    hx, hy = self._home(w)
                    w.pos = (w.pos[0] + (hx - w.pos[0]) * .2, w.pos[1] + (hy - w.pos[1]) * .2)
                continue
            busy = True
            if el < w.delay:
                continue
            kind, item = w.jobs[w.i]
            if w.t0 is None:
                w.t0 = now
                w.src = w.pos or self._home(w)
                w.dst = self._target(w, kind, item)
            dur = max(.08, w.per)
            u = min(1., (now - w.t0) / dur)
            e = 1 - (1 - u) ** 3                                       # ra nhanh, thả nhẹ
            arc = 22 * math.sin(math.pi * u) if dur > .12 else 0
            w.pos = (w.src[0] + (w.dst[0] - w.src[0]) * e, w.src[1] + (w.dst[1] - w.src[1]) * e - arc)
            w.trail.append(w.pos)
            w.trail = w.trail[-10:]
            if u >= 1.:
                self._commit(w, kind, item)
                w.i += 1
                w.t0 = None
        if self.dirty and (now - getattr(self, "_last_refresh", 0) > .07 or not busy):
            self._last_refresh = now
            self.dirty = 0.
            p.refresh(inspect=False)
        self._paint(now)
        if not busy and not self.sparks:
            p.timeline.delete("autocur")
            p.preview.delete("autolog")
            return _finish(p, self.rep)
        p.after(self.TICK, self.tick)

    def abort_apply(self):
        """Dừng giữa lúc các con trỏ đang đặt: bỏ bản dựng mới, trả Edit về đúng bản trước khi bấm ✨ Tự dựng."""
        p = self.page
        trace("Người dùng bấm Dừng lúc đang đặt bản dựng: trả về bản trước")
        p.timeline.delete("autocur")
        p.preview.delete("autolog")
        if p.undo:
            p.do_undo()
            if p.redo:
                p.redo.pop()                                            # không để Ctrl+Shift+Z ra bản dựng dở
        _release(p)
        p.sel = None
        p.refresh()
        p.message.set("Đã dừng tự dựng; bản dựng trở về như trước khi bấm.")

    def finish_now_apply(self):
        p = self.page
        p.timeline.delete("autocur")
        p.preview.delete("autolog")
        p.p["clips"] = copy.deepcopy(self.final["clips"])
        p.p["audio"] = copy.deepcopy(self.final["audio"])
        p.p["layers"] = copy.deepcopy(self.final["layers"])
        _finish(p, self.rep)
