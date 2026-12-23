# -*- coding: utf-8 -*-
"""✨ Tự dựng trong Edit (2.6.30): hộp chọn, chạy SmartCut ở nền, rồi «trình diễn» dựng như clip mẫu:
con trỏ kéo từng cảnh từ góc timeline thả vào đúng chỗ, khung xem đổi theo cảnh vừa đặt, phụ đề hiện dần.
Kết quả là bản dựng thường của Edit: sửa tay, Ctrl+Z (về bản trước khi tự dựng), Xuất MP4 như mọi khi."""
import os, copy, json, time, threading
from pathlib import Path
import tkinter as tk
from tkinter import ttk, messagebox, filedialog

import edit_render as core
import edit_autoedit as AE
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

    tk.Label(top, text="Tự cắt video gốc theo lời giọng đọc và dựng thành bản hoàn chỉnh: cảnh khớp lời, phụ đề, nhạc nền, zoom chuyển động.\n"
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

    v_frame = tk.StringVar(value=_label(AE.FRAMES, pr.get("frame", "1080 × 1920")))
    v_pace = tk.StringVar(value=_label(AE.PACES, pr.get("pace", "fast")))
    v_motion = tk.StringVar(value=_label(AE.MOTIONS, pr.get("motion", "mid"), 1))
    v_subs = tk.BooleanVar(value=pr.get("subs", True))
    v_bgm = tk.BooleanVar(value=pr.get("bgm", True))
    v_bgmv = tk.StringVar(value=str(pr.get("bgmv", 10)))
    v_show = tk.BooleanVar(value=pr.get("show", True))
    rows = (("Khung hình", ttk.Combobox(top, textvariable=v_frame, values=[k for k, _ in AE.FRAMES], state="readonly", width=34)),
            ("Nhịp cắt", ttk.Combobox(top, textvariable=v_pace, values=[k for k, _ in AE.PACES], state="readonly", width=34)),
            ("Zoom chuyển động", ttk.Combobox(top, textvariable=v_motion, values=[k for k, _ in AE.MOTIONS], state="readonly", width=34)),
            ("Âm lượng nhạc nền (%)", ttk.Spinbox(top, from_=3, to=30, width=6, textvariable=v_bgmv)))
    for r, (name, w) in enumerate(rows, 2):
        tk.Label(top, text=name, bg=BG, fg=WHITE, font=T.FONT).grid(row=r, column=0, padx=14, pady=3, sticky="w")
        w.grid(row=r, column=1, columnspan=2, padx=(0, 14), pady=3, sticky="w")
    sw = tk.Frame(top, bg=BG)
    sw.grid(row=6, column=0, columnspan=3, padx=14, pady=(6, 2), sticky="w")
    for text, var in (("Phụ đề ngắn kiểu Shorts", v_subs), ("Nhạc nền tự tạo (miễn bản quyền)", v_bgm), ("Xem con trỏ dựng từng cảnh", v_show)):
        T.Switch(sw, text, var).pack(anchor="w", pady=1)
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
                   pace=dict(AE.PACES).get(v_pace.get(), "fast"), motion=dict(AE.MOTIONS).get(v_motion.get(), "mid"),
                   subs=bool(v_subs.get()), bgm=bool(v_bgm.get()), bgm_vol=bv / 100., show=bool(v_show.get()))
        _save_prefs(page, dict(frame=res["frame_key"], pace=res["pace"], motion=res["motion"], subs=res["subs"], bgm=res["bgm"], bgmv=bv, show=res["show"]))
        top.destroy()

    bar = tk.Frame(top, bg=BG)
    bar.grid(row=7, column=0, columnspan=3, pady=(8, 12))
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


def start(page, opts=None, transcribe=None):
    """Nút ✨ Tự dựng. opts / transcribe chỉ dùng cho kiểm thử (bỏ qua hộp chọn / thay bộ nghe giọng)."""
    if page.rendering or page.aligning or page.scan_token is not None:
        return page.err("Chờ việc đang chạy xong rồi bấm ✨ Tự dựng.")
    try:
        from smartcut import asr
    except Exception as e:
        return page.err("Không nạp được SmartCut: %s" % e)
    if transcribe is None and not asr.have():
        return page.err("Bản cài này chưa có thư viện nghe giọng (faster-whisper) nên chưa tự dựng được. Cài lại bằng build.bat (cần internet).")
    voices, vids = AE.find_inputs(page.p)
    if opts is None:
        opts = ask(page, voices, vids)
        if not opts:
            return
    model = "medium"
    if transcribe is None:
        import edit_autosub
        model, _ = edit_autosub.pick_model(asr, "medium")
    page.on_hide()
    ff = page.ff()
    page.aligning = True
    page.cancel = threading.Event()
    token = page.cancel
    page.stop_btn.configure(state="normal", text="Dừng tự dựng")
    page.stop_btn.pack(side="right", padx=2)
    page.align_button.configure(state="disabled")
    page.message.set("✨ Tự dựng: đang chuẩn bị…")
    page._bar_show("✨ Tự dựng")
    say = lambda t, pct=None: page.q.put(("status", f"✨ Tự dựng: {t.rstrip('… .')}" + (f" {int(pct)}%" if pct is not None else "")))
    last = {"t": "Đang nghe giọng"}

    def log(t):
        if t:
            last["t"] = str(t)
            say(str(t))

    def work():
        try:
            voice = AE.voice_file(ff, opts["voices"])
            S = AE.session_for(voice, opts["vids"], opts["pace"], model)
            AE.analyze(S, log, lambda f: say(last["t"], 100 * f), token.is_set, transcribe)
            if token.is_set():
                raise InterruptedError
            bp = bd = None
            if opts.get("bgm"):
                try:
                    from smartcut import bgm
                    kind = bgm.pick(os.path.basename(str(voice)))
                    bp = bgm.make_file(kind, os.path.join(AE.DATA, "bgm"))
                    bd = core.probe(ff, bp)["dur"]
                except Exception:
                    bp = bd = None
            cache = {}

            def probe(p):
                if p not in cache:
                    cache[p] = core.probe(ff, p)
                return cache[p]
            plan, rep = AE.build(S, opts["frame"], probe, opts["voices"], opts, bp, bd)
            res = (plan, rep)
        except InterruptedError:
            res = InterruptedError()
        except Exception as e:
            res = e
        page.q.put(("call", lambda: _done(page, token, res, opts)))
    threading.Thread(target=work, daemon=True).start()


def _release(page):
    page._bar_hide()
    page.aligning = False
    page.stop_btn.pack_forget()
    page.stop_btn.configure(text="Dừng xuất", command=page.stop)
    page.align_button.configure(state="normal")


def _done(page, token, res, opts):
    if token.is_set() or isinstance(res, InterruptedError):
        _release(page)
        return page.message.set("Đã dừng tự dựng; bản dựng không đổi.")
    if isinstance(res, Exception):
        _release(page)
        page.message.set("Chưa tự dựng được: " + str(res).splitlines()[0][:200])
        return page.err(res)
    plan, rep = res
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
    _release(page)
    page.sel = None
    page.t = 0.
    page.refresh()
    page._auto_zoom()
    mins = rep["total"] / 60
    msg = (f"✨ Đã tự dựng: {rep['clips']} cảnh từ {rep['videos']} video, dài {int(rep['total'] // 60)}:{int(rep['total'] % 60):02d}"
           + (f", {rep['captions']} dòng phụ đề" if rep["captions"] else "") + (", nhạc nền" if rep["bgm"] else "")
           + ". Tiếng video gốc đã tắt. Cảnh chọn sai: chọn clip rồi sửa / thay; Ctrl+Z để về bản trước.")
    if rep.get("missing"):
        msg += f" ⚠ Thiếu cảnh hợp lệ cho {rep['missing']} đoạn lời: đã kéo dài cảnh bên cạnh, nên thêm video gốc."
    page.message.set(msg)
    try:
        import notifysound
        notifysound.chime(page)
    except Exception:
        pass
    return mins


class Director:
    """Trình diễn dựng như clip mẫu: giọng + nhạc thả vào trước (timeline có ngay độ dài cuối), rồi con trỏ kéo từng cảnh vào hàng Video,
    khung xem nhảy tới cảnh vừa đặt, cuối cùng phụ đề hiện dần. Tối đa ~8 giây dù có hàng trăm cảnh; bấm «Bỏ qua» là xong ngay."""
    TOTAL = 7.5
    TICK = 16

    def __init__(self, page, final, rep):
        self.page, self.final, self.rep = page, final, rep
        self.steps = []
        voices = [a for a in final["audio"] if a.get("role") != "bgm"]
        bgms = [a for a in final["audio"] if a.get("role") == "bgm"]
        self.steps += [("audio", a, 4, .32) for a in voices]
        if bgms:
            self.steps.append(("audio_all", bgms, 4, .28))
        imgs = [o for o in final["layers"] if o["kind"] != "text"]
        if imgs:
            self.steps.append(("layers_all", imgs, 1, .2))
        n = len(final["clips"])
        k = max(1, -(-n // 70))                                    # bản dựng dài (hàng trăm cảnh): thả theo nhóm, tối đa ~70 lần kéo
        groups = [final["clips"][i:i + k] for i in range(0, n, k)]
        per = max(.07, min(.42, (self.TOTAL - 1.8) / max(1, len(groups))))
        self.steps += [("clip", g, 0, per) for g in groups]
        texts = [o for o in final["layers"] if o["kind"] == "text"]
        if texts:
            k = max(1, len(texts) // 10)
            for i in range(0, len(texts), k):
                self.steps.append(("layers_all", texts[i:i + k], 3, .07))
        self.i = 0
        self.t0 = None
        self.cur = (0, 0)
        self.skip = False

    def run(self):
        p = self.page
        p.stop_btn.configure(state="normal", text="Bỏ qua ▶▶", command=self.finish_now)
        p._bar_hide()
        p.bar_title.configure(text="✨ Đang dựng")
        p.refresh(inspect=False)
        self.cur = self._home()
        self.page.after(60, self.tick)

    def finish_now(self):
        self.skip = True

    def _home(self):
        q = self.page.timeline
        return (150 + 24, 8)

    def _target(self, kind, item, lane):
        import edit_tab
        p = self.page
        lanes = getattr(p, "_lanes", None)
        if not lanes:
            return self._home()
        yy, hh = lanes[min(lane, len(lanes) - 1)]
        start = sum(core.amount(c) for c in p.p["clips"]) if kind == "clip" else float(item.get("start", 0) if isinstance(item, dict) else item[0].get("start", 0))
        scale = getattr(p, "tscale", 1.) or 1.
        x = edit_tab.TL_X + (start - p.tleft) * scale + 6
        return (max(edit_tab.TL_X + 4, min(p.timeline.winfo_width() - 20, x)), yy + hh / 2)

    def _follow(self, start):
        """Timeline đang phóng to: dịch cửa sổ nhìn để chỗ sắp thả luôn trong tầm."""
        p = self.page
        total, span = p._t_window()
        if start < p.tleft or start > p.tleft + span * .85:
            p.tleft = max(0., min(total - span, start - span * .25))

    def _commit(self, kind, item):
        p = self.page
        if kind == "clip":
            start = sum(core.amount(c) for c in p.p["clips"])
            p.p["clips"].extend(copy.deepcopy(item))
            last = item[-1]
            p.t = sum(core.amount(c) for c in p.p["clips"]) - core.amount(last) * .6      # khung xem đổi sang cảnh vừa thả
            self._follow(start)
            p.message.set(f"✨ Đặt cảnh {len(p.p['clips'])}/{len(self.final['clips'])}: {Path(last['path']).name} · {last['in']:.1f}s → {last['out']:.1f}s")
        elif kind == "audio":
            p.p["audio"].append(copy.deepcopy(item))
            p.message.set("✨ Thả giọng đọc vào hàng Âm thanh…")
        elif kind == "audio_all":
            p.p["audio"].extend(copy.deepcopy(item))
            p.message.set("✨ Thêm nhạc nền…")
        elif kind == "layers_all":
            p.p["layers"].extend(copy.deepcopy(item))
            if item and item[0]["kind"] == "text":
                p.t = float(item[-1]["start"]) + .05
                p.message.set(f"✨ Thêm phụ đề… {sum(1 for o in p.p['layers'] if o['kind'] == 'text')}/{sum(1 for o in self.final['layers'] if o['kind'] == 'text')}")
        p.refresh(inspect=False)

    def _draw_cursor(self, x, y, ghost=None):
        q = self.page.timeline
        q.delete("autocur")
        if ghost:
            gx, gy, gw, gh, colour, text = ghost
            q.create_rectangle(gx, gy, gx + gw, gy + gh, fill=colour, outline="#ffffff", width=2, stipple="gray50", tags="autocur")
            q.create_text(gx + 6, gy + gh / 2, text=text, anchor="w", fill="#ffffff", font=T.FONTS, tags="autocur")
        pts = (x, y, x, y + 20, x + 5, y + 15, x + 9, y + 24, x + 13, y + 22, x + 9, y + 14, x + 15, y + 14)
        q.create_polygon(*[v + 1.5 for v in pts], fill="#000000", outline="", tags="autocur")       # bóng
        q.create_polygon(*pts, fill="#ffffff", outline="#111111", width=1, tags="autocur")

    def tick(self):
        p = self.page
        if self.skip:
            return self.finish_now_apply()
        if self.i >= len(self.steps):
            p.timeline.delete("autocur")
            return _finish(p, self.rep)
        kind, item, lane, dur = self.steps[self.i]
        now = time.monotonic()
        if self.t0 is None:
            self.t0 = now
            self.src = self._home() if kind != "clip" or self.i % 2 == 0 else (self._home()[0] + 60, 8)
            self.dst = self._target(kind, item, lane)
        u = min(1., (now - self.t0) / dur)
        e = u * u * (3 - 2 * u)                                     # đi nhanh dần rồi chậm lại khi thả
        x = self.src[0] + (self.dst[0] - self.src[0]) * e
        y = self.src[1] + (self.dst[1] - self.src[1]) * e - 18 * (4 * e * (1 - e))
        colour = {"clip": "#2fb8a9", "audio": "#258fd8", "audio_all": "#3b82f6", "layers_all": "#c4543e"}.get(kind, "#f08a3c")
        one = item[0] if kind == "clip" else item
        name = Path(one["path"]).name if isinstance(one, dict) and one.get("path") else ("Phụ đề" if kind == "layers_all" else "Nhạc nền")
        w = 70 if kind != "clip" else max(36, min(120, sum(core.amount(c) for c in item) * (getattr(p, "tscale", 30) or 30)))
        self._draw_cursor(x, y, (x - 10, y - 9, w, 18, colour, name[:16]))
        if u >= 1.:
            self._commit(kind, item)
            self.i += 1
            self.t0 = None
            self._draw_cursor(self.dst[0], self.dst[1])
        p.after(self.TICK, self.tick)

    def finish_now_apply(self):
        p = self.page
        p.timeline.delete("autocur")
        p.p["clips"] = copy.deepcopy(self.final["clips"])
        p.p["audio"] = copy.deepcopy(self.final["audio"])
        p.p["layers"] = copy.deepcopy(self.final["layers"])
        _finish(p, self.rep)
