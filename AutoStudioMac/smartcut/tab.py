# -*- coding: utf-8 -*-
"""Tab SmartCut cua Auto Studio: cat video thong minh (nhan dien canh + chon khung dep) -> xuat project CapCut / file mp4 roi.
Hai che do trong cung 1 tab:  'Cat deu theo thoi luong'  va  'Cat theo loi review' (nghe giong, khop canh).
 - Khung 'Video nguon' dung chung cho ca hai che do.
 - ffmpeg: dung chung MOT ban cua Auto Studio. Du lieu AI (mo hinh nghe giong, hieu hinh anh, khuon mat) van o ~/SmartCutData nhu ban SmartCut rieng: tai 1 lan, dung chung.
 - Cau hinh nho cua tab nay luu o ~/AutoStudioData/smartcut/settings.json."""
import os, re, json, time, threading, subprocess
import osx
import tkinter as tk
from tkinter import filedialog, messagebox

import appinfo, tools, tabs
import theme as T
from theme import Btn, Seg, Bar, VScroll, tree as t_tree

KEY = "smartcut"
VEXT = (".mp4", ".mov", ".mkv", ".avi", ".webm", ".m4v", ".flv", ".wmv", ".ts", ".mts")
BG, PANEL, LINE, FG, MUTED, ACC = T.BG, T.PANEL, T.BORDER, T.TEXT, T.MUTED, T.ACCENT


def prepare(app):
    """Goi 1 lan truoc khi tao trang: kiem tra thu vien bat buoc + noi ffmpeg dung chung."""
    try:
        import numpy  # noqa
    except ImportError:
        raise RuntimeError("Thiếu thư viện numpy (SmartCut cần).\nBản chạy từ mã nguồn: pip install numpy   ·   Bản đóng gói: build lại bằng build.bat.")
    from . import core
    core.FFMPEG_FINDER[0] = lambda: tools.find_ffmpeg(appinfo.APP_DIR)


def fmt(t):
    t = int(round(t))
    return "%d:%02d:%02d" % (t // 3600, t % 3600 // 60, t % 60) if t >= 3600 else "%d:%02d" % (t // 60, t % 60)


class Page(tk.Frame):
    def __init__(self, parent, app):
        super().__init__(parent, bg=BG)
        self.app = app
        self.files, self._dur = [], {}
        self.vars, self.saved = {}, self._load()
        self.story = None
        self._tick_job = None
        try:
            import projects
            drafts = app.cfg.get("drafts") or projects.default_drafts_dir()
        except Exception:
            drafts = ""
        self.v_cc = tk.StringVar(value=self.saved.get("cc") or drafts)
        self.v_autocc = tk.BooleanVar(value=False)                       # tao project xong tu dong/mo lai CapCut (khong hoi)
        self.reg("auto_cc", self.v_autocc)
        self.mode = tk.StringVar(value="even")
        self._cur_mode = "even"

        # ---- chan trang (luon thay): tien do + trang thai + nut dung
        foot = tk.Frame(self, bg=BG)
        foot.pack(side="bottom", fill="x", padx=18, pady=(4, 10))
        pr = tk.Frame(foot, bg=BG)
        pr.pack(fill="x")
        self.pb = Bar(pr, height=8)
        self.pb.pack(side="left", fill="x", expand=True, pady=6)
        self.btn_stop = Btn(pr, "■  Dừng", self.stop, kind="stop", pady=4, padx=14)           # chi hien khi dang chay
        # GPU / CPU o CHAN TRANG (luon thay du cuon trang xuong): moi phan cua SmartCut mot o rieng - xanh = GPU, cam = CPU; cap nhat moi 3 giay, ke ca luc dang chay
        hwr = tk.Frame(foot, bg=BG)
        hwr.pack(fill="x", pady=(2, 0))
        tk.Label(hwr, text="Đang dùng:", bg=BG, fg=MUTED, font=T.FONTB, anchor="w").pack(side="left", padx=(0, 8))
        self.hw_box = tk.Frame(hwr, bg=BG)
        self.hw_box.pack(side="left")
        self.hw_lbls = []
        self.lbl_hw2 = tk.Label(foot, text="", bg=BG, fg=MUTED, font=T.FONTS, anchor="w", justify="left", wraplength=1000)
        self.lbl_hw2.pack(fill="x")
        self.lbl_st = tk.Label(foot, text="Thêm video để bắt đầu.", bg=BG, fg=MUTED, font=T.FONT, anchor="w", justify="left", wraplength=1000)
        self.lbl_st.pack(fill="x", pady=(2, 0))
        self.lbl_data = tk.Label(foot, text="", bg=BG, fg=MUTED, font=T.FONTB, anchor="w")
        self.lbl_data.pack(fill="x", pady=(2, 0))

        # ---- noi dung cuon
        self.vs = VScroll(self)
        self.vs.pack(fill="both", expand=True)
        body = self.vs.body
        h = tk.Frame(body, bg=BG)
        h.pack(fill="x", padx=20, pady=(16, 6))
        t = tk.Frame(h, bg=BG)
        t.pack(side="left")
        tk.Label(t, text="SmartCut", bg=BG, fg=T.TEXT, font=(osx.UI, 20, "bold")).pack(anchor="w")
        tk.Label(t, text="cắt video thông minh: nhận diện cảnh, chọn khung đẹp, lấy đều video dài/ngắn → xuất project CapCut", bg=BG, fg=MUTED, font=T.FONT).pack(anchor="w")
        Seg(h, [("even", "Cắt đều theo thời lượng"), ("story", "Cắt theo lời review")], self.mode).pack(side="right")

        # ---- video nguon (dung chung 2 che do)
        c1 = tk.Frame(body, bg=PANEL, highlightbackground=LINE, highlightthickness=1)
        c1.pack(fill="x", padx=18, pady=(6, 8))
        tk.Label(c1, text="① VIDEO NGUỒN (theo thứ tự 1 → n)", bg=PANEL, fg=ACC, font=(osx.UI, 10, "bold")).pack(anchor="w", padx=12, pady=(10, 4))
        tb = tk.Frame(c1, bg=PANEL)
        tb.pack(fill="x", padx=10)
        self.src_btns = []
        for text, cmd in (("＋ Thêm video", self.add_files), ("📁 Thêm thư mục", self.add_dir), ("▲", lambda: self.move(-1)), ("▼", lambda: self.move(1)),
                          ("✕ Xóa", self.remove), ("🗑 Xóa hết", self.clear_all)):
            b = Btn(tb, text, cmd, kind="soft", pady=5)
            b.pack(side="left", padx=(0, 6), pady=4)
            self.src_btns.append(b)
        tw = tk.Frame(c1, bg=PANEL)
        tw.pack(fill="x", padx=10, pady=(0, 6))
        self.tv, sb = t_tree(tw, [("n", "#", 36, "center", False), ("name", "Tên video", 330, "w", True), ("dur", "Thời lượng", 80, "center", False), ("sc", "Cảnh", 55, "center", False),
                                  ("q", "Lấy", 55, "center", False)], 5)
        self.tv.pack(side="left", fill="both", expand=True)
        sb.pack(side="left", fill="y")
        self.lbl_total = tk.Label(c1, text="Chưa có video", bg=PANEL, fg=MUTED, anchor="w")
        self.lbl_total.pack(fill="x", padx=12, pady=(0, 8))

        # ---- khu vuc che do
        self.area = tk.Frame(body, bg=BG)
        self.area.pack(fill="x", padx=18, pady=(0, 12))
        from . import evenui
        self.even = evenui.EvenView(self.area, self)
        self.even.pack(fill="x")
        self.cur = self.even
        saved_mode = self.saved.get("mode")
        self.mode.trace_add("write", self._on_mode)
        if saved_mode == "story":
            self.after(50, lambda: self.mode.set("story"))
        self.even.refresh_data()

    # ------------------------------------------------------------ giao dien chung ↔ cac che do
    @property
    def is_busy(self):
        return bool(self.even.busy or (self.story is not None and self.story.busy))

    def on_busy(self):
        b = self.is_busy
        for w in self.src_btns:
            w.config(state="disabled" if b else "normal")
        if b:
            if not self.btn_stop.winfo_ismapped():
                self.btn_stop.pack(side="right", padx=(10, 0))
        else:
            self.btn_stop.pack_forget()

    def stop(self):
        self.cur.stop()

    def reg(self, key, var):
        """Dang ky bien de luu / khoi phuc cau hinh (tu dong)."""
        self.vars[key] = var
        if key in self.saved:
            try:
                var.set(self.saved[key])
            except Exception:
                pass

    def need_ffmpeg(self, say, cancel):
        """Goi trong LUONG NEN truoc khi dung ffmpeg: co san thi xong ngay, chua co thi tai 1 lan (dung chung voi cac tab khac)."""
        if tools.find_ffmpeg(appinfo.APP_DIR):
            return
        say("Chưa có ffmpeg — đang tải 1 lần (dùng chung cho cả chương trình)…", 0)
        tools.ensure_ffmpeg(lambda pct, text: say(text, pct), cancel=cancel, app_dir=appinfo.APP_DIR)

    def _on_mode(self, *a):
        m = self.mode.get()
        if m == self._cur_mode:
            return
        if self.is_busy:
            self.mode.set(self._cur_mode)
            self.lbl_st.config(text="Đang chạy — đợi xong hoặc bấm Dừng rồi hãy đổi chế độ.", fg=T.ORANGE)
            return
        if m == "story" and self.story is None:
            try:
                from . import storyui
                self.app.config(cursor="watch")
                self.app.update_idletasks()
                self.story = storyui.StoryView(self.area, self)
            except Exception as e:
                import traceback
                try:
                    import engine
                    engine.log("SmartCut: khong mo duoc che do cat theo loi review:\n" + traceback.format_exc())
                except Exception:
                    pass
                self.mode.set(self._cur_mode)
                messagebox.showerror("SmartCut", "Không mở được chế độ «Cắt theo lời review»:\n\n%s" % str(e)[-600:], parent=self)
                return
            finally:
                self.app.config(cursor="")
        self.cur.pack_forget()
        self.cur = self.story if m == "story" else self.even
        self.cur.pack(fill="x")
        self._cur_mode = m
        self.vs.to_top()
        self.cur.refresh_data()
        self._hw_update()
        self.lbl_st.config(text="Thêm video rồi bấm ①." if m == "story" else "Thêm video để bắt đầu.", fg=MUTED)
        self.pb.set(0)
        self._save()

    # ------------------------------------------------------------ vong doi tab
    def on_show(self):
        self.cur.refresh_data()
        self._hw_update()
        self._tick()
        if not tools.find_ffmpeg(appinfo.APP_DIR):
            self.lbl_st.config(text="Lưu ý: chưa có ffmpeg — sẽ tự tải 1 lần (dùng chung) khi bắt đầu chạy.", fg=T.ORANGE)

    def on_hide(self):
        if self._tick_job is not None:
            try:
                self.after_cancel(self._tick_job)
            except Exception:
                pass
            self._tick_job = None
        self._save()

    def hw_state(self):
        """([(chu, la_GPU)], ghi chu): moi phan SmartCut dung GPU hay CPU - de nhan biet. Phan nghe giong (Whisper) doc thiet bi cua mo hinh DA NAP; giai ma video theo
        core.hw_on() (tool chi YEU CAU ffmpeg dung GPU, khong do duoc); do net / nguoi / khuon mat / hieu hinh anh trong ban nay chay bang CPU (OpenCV / numpy / ONNX ban CPU)."""
        from . import asr, core
        story = self.mode.get() == "story"
        chips, notes = [], []
        if story:
            kind, why = asr.hw_badge(self.story.model_name() if self.story is not None else None)
            chips.append(("Nghe giọng: %s" % kind, kind == "GPU"))
            if why:
                notes.append("nghe giọng: " + why)
        if story:
            try:
                from . import vision
                if vision.lib_ok():
                    dev = vision.device_now()
                    chips.append(("Hiểu hình ảnh: %s" % dev, dev.startswith("GPU")))
                    if not dev.startswith("GPU") and vision.GPU_WHY[0]:
                        notes.append("hiểu hình ảnh: " + vision.GPU_WHY[0])
            except Exception:
                pass
        vid = core.hw_on()
        chips.append(("Giải mã video: %s" % ("GPU" if vid else "CPU"), vid))
        if not vid:
            notes.append("giải mã video: " + ("GPU lỗi → chạy CPU" if core.HW.get("bad") else ("đã tắt (AS_HWACCEL=0)" if os.environ.get("AS_HWACCEL") == "0" else "chỉ bật trên Windows")))
        chips.append(("Phân tích %s: CPU" % ("độ nét/cảnh/người/mặt" if story else "độ nét/cảnh/người"), False))
        notes.append("độ nét/cảnh, nhận diện người và khuôn mặt (OpenCV) chỉ chạy CPU")
        return chips, notes

    def _hw_update(self):
        try:
            chips, notes = self.hw_state()
            while len(self.hw_lbls) < len(chips):
                lb = tk.Label(self.hw_box, text="", bg=BG, fg=MUTED, font=(osx.UI, 11, "bold"), anchor="w")
                lb.pack(side="left", padx=(0, 16))
                self.hw_lbls.append(lb)
            for i, lb in enumerate(self.hw_lbls):
                if i < len(chips):
                    txt, gpu = chips[i]
                    lb.config(text="● " + txt, fg=T.GREEN if gpu else T.ORANGE)
                    if not lb.winfo_ismapped():
                        lb.pack(side="left", padx=(0, 16))
                else:
                    lb.pack_forget()
            self.lbl_hw2.config(text="  ·  ".join(notes))
        except Exception:
            pass

    def _tick(self):
        try:
            self.cur.refresh_data()
        except Exception:
            pass
        self._hw_update()
        self._tick_job = self.after(3000, self._tick)

    def on_wheel(self, e):
        self.vs.on_wheel(e)

    def can_close(self):
        if not self.is_busy:
            return True
        return messagebox.askyesno("SmartCut đang chạy", "SmartCut đang chạy một việc.\nThoát sẽ DỪNG việc này.\n\nVẫn thoát?", parent=self)

    def shutdown(self):
        try:
            from . import core
            self.even.cancel = True
            if self.story is not None:
                self.story.cancel = True
            core.kill_children()
        except Exception:
            pass
        self._save()

    # ------------------------------------------------------------ cau hinh
    def _path(self):
        return os.path.join(tabs.data_dir(KEY), "settings.json")

    def _load(self):
        try:
            with open(self._path(), "r", encoding="utf-8") as f:
                d = json.load(f)
            return d if isinstance(d, dict) else {}
        except Exception:
            return {}

    def _save(self):
        d = {"mode": self._cur_mode, "cc": self.v_cc.get()}
        for k, v in self.vars.items():
            try:
                d[k] = v.get()
            except Exception:
                pass
        try:
            with open(self._path(), "w", encoding="utf-8") as f:
                json.dump(d, f, ensure_ascii=False, indent=1)
        except Exception:
            pass

    # ------------------------------------------------------------ danh sach video
    def add_paths(self, ps):
        for p in ps:
            if p not in self.files and os.path.splitext(p)[1].lower() in VEXT:
                self.files.append(p)
        self.refresh_list()
        threading.Thread(target=self.load_durs, daemon=True).start()

    def add_files(self):
        ps = filedialog.askopenfilenames(title="Chọn video", filetypes=[("Video", " ".join("*" + e for e in VEXT)), ("Tất cả", "*.*")], parent=self)
        if ps:
            self.add_paths(list(ps))

    def add_dir(self):
        d = filedialog.askdirectory(title="Chọn thư mục chứa video", parent=self)
        if d:
            fs = sorted(os.listdir(d), key=lambda s: [int(x) if x.isdigit() else x.lower() for x in re.split(r"(\d+)", s)])
            self.add_paths([os.path.join(d, f) for f in fs])

    def load_durs(self):
        from . import core
        try:
            self.need_ffmpeg(lambda t, p=None: self.app.q.put(("call", lambda: self.lbl_st.config(text=t))), lambda: False)
        except Exception:
            pass
        for p in list(self.files):
            if p not in self._dur:
                self._dur[p] = core.duration(p)
        self.app.q.put(("call", self.refresh_list))

    def refresh_list(self):
        self.tv.delete(*self.tv.get_children())
        tot = 0
        an, quota = self.even.an, self.even.quota
        for i, p in enumerate(self.files):
            d = self._dur.get(p) or (an.get(p) or {}).get("dur") or 0
            tot += d
            sc = len(an[p]["scenes"]) if p in an and "scenes" in an[p] else ""
            self.tv.insert("", "end", iid=str(i), values=(i + 1, os.path.basename(p), fmt(d) if d else "…", sc, quota.get(p, "")))
        self.lbl_total.config(text=("%d video · tổng %s" % (len(self.files), fmt(tot))) if self.files else "Chưa có video")
        if self.story is not None:
            self.story.refresh_data()

    def selected(self):
        return sorted(int(i) for i in self.tv.selection())

    def move(self, dx):
        sel = self.selected()
        if not sel:
            return
        f = self.files
        for i in (sel if dx < 0 else reversed(sel)):
            j = i + dx
            if 0 <= j < len(f) and j not in sel:
                f[i], f[j] = f[j], f[i]
        self.refresh_list()
        self.tv.selection_set([str(i + dx) for i in sel if 0 <= i + dx < len(f)])

    def remove(self):
        for i in reversed(self.selected()):
            del self.files[i]
        self.even.reset_results()
        self.refresh_list()

    def clear_all(self):
        if self.files and not messagebox.askyesno("SmartCut", "Xóa hết video và kết quả đã chọn để làm lại từ đầu?", parent=self):
            return
        self.files.clear()
        self.even.reset_results()
        self.refresh_list()
