# -*- coding: utf-8 -*-
"""Che do 'Cat theo loi review': mot khung (Frame) nam trong tab SmartCut cua Auto Studio."""
import os, re, queue, threading, tempfile
import osx
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from . import core, asr, pipeline, capcut, story, bgm
import theme as T
from theme import Btn, Switch, entry as t_entry, tree as t_tree

BG, PANEL, LINE, FG, MUTED, ACC, OK, BAD = T.BG, T.PANEL, T.BORDER, T.TEXT, T.MUTED, T.ACCENT, T.GREEN, T.RED
AEXT = (".mp3", ".wav", ".m4a", ".aac", ".flac", ".ogg", ".wma", ".opus", ".mp4")
ROLE = dict(hook="Mở đầu", emotion="Cảm xúc", transition="Dẫn/chuyển", person="Nhân vật", outro="Kết/kêu gọi", info="Thông tin")
RHYTHMS = {"Theo nhịp lời (cắt đúng chỗ ngắt, cảnh dài ngắn khác nhau)": "phrase", "Đều theo thời lượng (kiểu cũ: mỗi cảnh bằng nhau)": "grid"}
PACES_UI = {"Nhanh (cảnh ~2,3 giây)": "fast", "Vừa (cảnh ~2,9 giây)": "mid", "Chậm (cảnh ~3,6 giây)": "slow"}      # đúng với story.PACES (đích 2,3 / 2,9 / 3,6 giây, mỗi cảnh luôn 2–4 giây)
PACES_OLD = {"Nhanh (cảnh 2–4 giây, hay ~2,4)": "fast", "Vừa (cảnh 2–4 giây, hay ~3)": "mid", "Chậm (cảnh 2–4 giây, hay ~3,6)": "slow",      # nhãn đã lưu của bản 2.5.65–2.5.79
             "Nhanh (kiểu vlog, cảnh ~2 giây)": "fast", "Vừa (cảnh ~2,5 giây)": "mid", "Chậm (cảnh ~3,5 giây)": "slow"}              # nhãn của bản 2.5.80–2.5.81 (ghi sai số giây): đổi sang nhãn mới
BGMS_UI = dict([("Không có nhạc nền", ""), ("Tự chọn (hợp tin tức)", "auto")] + [(v, k) for k, v in bgm.LABELS.items()])
MODELS = {"Nhanh (small)": "small", "Cân bằng (medium)": "medium", "Chính xác (large-v3)": "large-v3"}
LANGS = {"Tiếng Việt": "vi", "Tiếng Anh": "en", "Tự nhận": ""}


def fmt(t):
    t = int(round(t))
    return "%d:%02d:%02d" % (t // 3600, t % 3600 // 60, t % 60) if t >= 3600 else "%d:%02d" % (t // 60, t % 60)


class StoryView(tk.Frame):
    """page = trang SmartCut: cung cap  files (danh sach video nguon), v_cc (thu muc project CapCut), vach tien do + dong trang thai dung chung,
    need_ffmpeg(). Che do nay chi tao ra khi bam sang 'Cat theo loi review'."""

    def __init__(self, parent, page):
        super().__init__(parent, bg=BG)
        self.page = self.app = page
        self.pb, self.lbl_st, self.lbl_data = page.pb, page.lbl_st, page.lbl_data     # thanh tien do / trang thai / du lieu AI: dung chung o chan trang
        self.S = pipeline.Session()
        self.q = queue.Queue()
        self.busy = False
        self.cancel = False
        self.gen = 0                                  # moi lan chay nen tang 1: ket qua cua tac vu cu (sau khi bam Dung) bi bo qua
        self._tl = threading.local()
        self.skip = {}
        self._thumb = None
        self._prev_n = 0
        self.build()
        self.after(100, self.pump)

    # ------------------------------------------------------------ ui
    def btn(self, parent, text, cmd, accent=False, small=False):
        return Btn(parent, text, cmd, kind="primary" if accent else "soft", padx=10 if small else 12, pady=4 if small else 6, font=T.FONTS if small else T.FONTB)

    def card(self, parent, title):
        f = tk.Frame(parent, bg=PANEL, highlightbackground=LINE, highlightthickness=1)
        tk.Label(f, text=title, bg=PANEL, fg=ACC, font=(osx.UI, 10, "bold"), anchor="w", justify="left").pack(anchor="w", padx=12, pady=(8, 4))
        return f

    def tree(self, parent, cols, height):
        return t_tree(parent, cols, height)

    def sw(self, parent, text, var):
        return Switch(parent, text, var)

    def build(self):
        top = tk.Frame(self, bg=BG)
        top.pack(fill="x", pady=(0, 6))
        top.columnconfigure(0, weight=3)
        top.columnconfigure(1, weight=2)

        c1 = self.card(top, "① AUDIO REVIEW — thêm nhiều file, tự nối liền mạch theo thứ tự (không có khoảng dừng)")
        c1.grid(row=0, column=0, sticky="nsew", padx=(0, 8))
        tb = tk.Frame(c1, bg=PANEL)
        tb.pack(fill="x", padx=10)
        for t, c in (("＋ Thêm audio", self.add_audio), ("▲", lambda: self.move_a(-1)), ("▼", lambda: self.move_a(1)), ("✕ Xóa", self.del_a)):
            self.btn(tb, t, c).pack(side="left", padx=(0, 6), pady=3)
        fa = tk.Frame(c1, bg=PANEL)
        fa.pack(fill="both", expand=True, padx=10, pady=(0, 4))
        self.tva, sba = self.tree(fa, [("n", "#", 34, "center", False), ("name", "File audio", 420, "w", True), ("dur", "Dài", 70, "center", False)], 4)
        self.tva.pack(side="left", fill="both", expand=True)
        sba.pack(side="left", fill="y")
        self.lbl_a = tk.Label(c1, text="Chưa có audio. Video nguồn lấy từ danh sách «Video nguồn» ở trên (đúng thứ tự 1 → n).", bg=PANEL, fg=MUTED, anchor="w")
        self.lbl_a.pack(fill="x", padx=12, pady=(0, 8))

        c2 = self.card(top, "② CÀI ĐẶT")
        c2.grid(row=0, column=1, sticky="nsew")
        g = tk.Frame(c2, bg=PANEL)
        g.pack(fill="x", padx=12, pady=(0, 8))
        g.columnconfigure(1, weight=1)

        def row(r, label, w):
            tk.Label(g, text=label, bg=PANEL, fg=FG, anchor="w", wraplength=210, justify="left").grid(row=r, column=0, sticky="w", pady=3)
            w.grid(row=r, column=1, sticky="ew", padx=(8, 0), pady=3)
        self.v_rhythm = tk.StringVar(value=list(RHYTHMS)[0])
        self.cb_rhythm = ttk.Combobox(g, textvariable=self.v_rhythm, state="readonly", values=list(RHYTHMS))
        row(8, "Kiểu cắt", self.cb_rhythm)
        self.v_pace = tk.StringVar(value=list(PACES_UI)[0])
        self.cb_pace = ttk.Combobox(g, textvariable=self.v_pace, state="readonly", values=list(PACES_UI))
        row(9, "Nhịp cắt (khi cắt theo nhịp lời)", self.cb_pace)
        self.v_order = tk.BooleanVar(value=True)               # chi hien khi chon nhip Cham: nhip nay can canh dai nen hay phai muon canh video khac
        self.sw_order = self.sw(g, "Xếp đúng thứ tự video đầu vào (x1 → xn)", self.v_order)
        self.sw_order.grid(row=10, column=0, columnspan=2, sticky="w", pady=2)
        self.v_bgm = tk.StringVar(value=list(BGMS_UI)[1])
        self.cb_bgm = ttk.Combobox(g, textvariable=self.v_bgm, state="readonly", values=list(BGMS_UI))
        row(11, "Nhạc nền (tự tạo, miễn bản quyền)", self.cb_bgm)
        self.v_bgmv = tk.StringVar(value="12")
        row(12, "Âm lượng nhạc nền (% — nên 10–15)", ttk.Spinbox(g, from_=3, to=30, increment=1, width=6, textvariable=self.v_bgmv))
        self.v_L = tk.StringVar(value="4")
        self.sp_L = ttk.Spinbox(g, from_=2, to=4, increment=0.5, width=6, textvariable=self.v_L)
        row(0, "Mỗi cảnh tối đa (giây; chỉ dùng khi cắt đều)", self.sp_L)
        self.v_gap = tk.StringVar(value="15")
        row(1, "Hai đoạn cùng video cách nhau (giây, mong muốn)", ttk.Spinbox(g, from_=10, to=60, increment=1, width=6, textvariable=self.v_gap))
        self.v_model = tk.StringVar(value="Cân bằng (medium)")
        row(2, "Độ chính xác khi nghe", ttk.Combobox(g, textvariable=self.v_model, state="readonly", values=list(MODELS)))
        self.v_lang = tk.StringVar(value="Tiếng Việt")
        row(3, "Ngôn ngữ giọng review", ttk.Combobox(g, textvariable=self.v_lang, state="readonly", values=list(LANGS)))
        self.v_src = tk.BooleanVar(value=True)
        self.sw(g, "Nghe cả tiếng gốc của video để hiểu từng đoạn", self.v_src).grid(row=4, column=0, columnspan=2, sticky="w", pady=2)
        self.v_neu = tk.BooleanVar(value=True)
        self.sw(g, "Hiểu ý đa ngôn ngữ (Anh/Thái/Hàn/Trung → Việt)", self.v_neu).grid(row=5, column=0, columnspan=2, sticky="w", pady=2)
        self.v_trim = tk.BooleanVar(value=True)
        self.sw(g, "Cắt khoảng lặng đầu/cuối mỗi file audio khi nối", self.v_trim).grid(row=6, column=0, columnspan=2, sticky="w", pady=2)
        # Cac lua chon con lai co dinh (khong co o tich cho do roi): phu kin giong (tu BU khi thieu video), hieu hinh anh, tranh canh mat to / selfie
        self.v_fill, self.v_main, self.v_ppl = tk.BooleanVar(value=True), tk.BooleanVar(value=False), tk.BooleanVar(value=False)
        self.v_head, self.v_vis, self.v_cameo = tk.BooleanVar(value=True), tk.BooleanVar(value=True), tk.BooleanVar(value=True)
        self.v_cameo_s = tk.StringVar(value="60")
        row(7, "Chèn cảnh nhân vật chính mỗi … giây (0 = không chèn)", ttk.Spinbox(g, from_=0, to=600, increment=10, width=6, textvariable=self.v_cameo_s))

        act = tk.Frame(self, bg=BG)
        act.pack(fill="x", pady=(4, 0))
        self.b1 = self.btn(act, "▶ ① Nghe & ghép câu với video", self.start_analyze, True)
        self.b1.pack(side="left")
        self.b2 = self.btn(act, "▶ ② Chọn cảnh", self.start_select, True)
        self.b2.pack(side="left", padx=8)
        self.b6 = self.btn(act, "🔄 Tạo lại cảnh", self.start_regen, True)
        self.b6.pack(side="left")
        self.b3 = self.btn(act, "🎬 ③ Tạo project CapCut", self.start_export, True)
        self.b3.pack(side="left", padx=8)
        self.b7 = self.btn(act, "🎞 Mở trong Edit", self.open_edit)
        self.b7.pack(side="left")
        self.v_subs = tk.BooleanVar(value=True)
        Switch(act, "kèm phụ đề theo lời review", self.v_subs).pack(side="left", padx=(8, 0))
        act2 = tk.Frame(self, bg=BG)
        act2.pack(fill="x", pady=(8, 4))
        self.b5 = self.btn(act2, "🗑 Làm lại từ đầu", self.reset_all)
        self.b5.pack(side="left")
        self.b4 = self.btn(act2, "⬇ Tải sẵn dữ liệu AI", self.start_prefetch)
        self.b4.pack(side="left", padx=(8, 0))
        self.btn(act2, "📄 Xem log", self.open_log).pack(side="left", padx=(8, 0))
        tk.Label(act2, text="Tên project:", bg=BG, fg=FG).pack(side="left", padx=(14, 4))
        self.v_pn = tk.StringVar(value="")
        t_entry(act2, self.v_pn, width=26).pack(side="left", ipady=3)
        tk.Label(act2, text="(trống = tự đặt)", bg=BG, fg=MUTED).pack(side="left", padx=4)

        self.cb_rhythm.bind("<<ComboboxSelected>>", lambda e: self.sync_rhythm())
        self.cb_pace.bind("<<ComboboxSelected>>", lambda e: self.sync_rhythm())
        for k, v in (("L", self.v_L), ("rhythm", self.v_rhythm), ("pace", self.v_pace), ("bgm", self.v_bgm), ("bgmv", self.v_bgmv), ("gap", self.v_gap), ("model", self.v_model), ("lang", self.v_lang), ("src", self.v_src), ("neu", self.v_neu), ("trim", self.v_trim),
                     ("cameo", self.v_cameo_s), ("order", self.v_order), ("pn", self.v_pn)):
            self.page.reg("story_" + k, v)
        old_pace = PACES_OLD.get(self.v_pace.get())
        if old_pace:
            self.v_pace.set(next(k for k, v in PACES_UI.items() if v == old_pace))
        self.sync_rhythm()                                  # sau khi nap lai cai dat da luu
        self.lbl_files = tk.Label(self, text="", bg=BG, fg=MUTED, anchor="w", justify="left", wraplength=900)
        self.lbl_files.pack(fill="x", pady=(2, 0))
        self.refresh_data()

        pan = tk.Frame(self, bg=BG)
        pan.pack(fill="x", pady=4)

        cs = self.card(pan, "CÂU REVIEW → VIDEO / NƠI (chọn câu, đổi video nếu ghép sai)")
        cs.pack(fill="x", pady=(0, 8))
        fb = tk.Frame(cs, bg=PANEL)
        fb.pack(side="bottom", fill="x", padx=10, pady=(4, 8))
        ft = tk.Frame(cs, bg=PANEL)
        ft.pack(side="top", fill="x", padx=10)
        self.tvs, sbs = self.tree(ft, [("n", "#", 34, "center", False), ("t", "Thời gian", 90, "center", False), ("s", "Câu", 420, "w", True), ("e", "Hiểu là (tiếng Anh, để so với hình)", 260, "w", False), ("v", "Video", 190, "w", False),
                                       ("r", "Loại câu", 90, "center", False), ("k", "Khớp", 110, "center", False)], 6)
        self.tvs.pack(side="left", fill="both", expand=True)
        sbs.pack(side="left", fill="y")
        tk.Label(fb, text="Gán các câu đã chọn sang video:", bg=PANEL, fg=FG).pack(side="left")
        self.v_assign = tk.StringVar()
        self.cb_assign = ttk.Combobox(fb, textvariable=self.v_assign, state="readonly", width=34)
        self.cb_assign.pack(side="left", padx=6)
        self.btn(fb, "Áp dụng", self.apply_assign).pack(side="left")

        cc = self.card(pan, "CÁC CẢNH ĐÃ CHỌN (theo dòng thời gian) — chọn dòng rồi bấm nút bên dưới; bấm đúp = xem cảnh; chuột phải = menu")
        cc.pack(fill="x")
        fb2 = tk.Frame(cc, bg=PANEL)                       # thanh nut dat TRUOC (side=bottom) de khong bao gio bi cat khi cua so thap
        fb2.pack(side="bottom", fill="x", padx=10, pady=(4, 8))
        fc = tk.Frame(cc, bg=PANEL)
        fc.pack(side="top", fill="x", padx=10)
        self.tvc, sbc = self.tree(fc, [("n", "#", 40, "center", False), ("t", "Vị trí", 60, "center", False), ("l", "Dài", 50, "center", False), ("s", "Lời đang đọc", 380, "w", True),
                                       ("v", "Video", 170, "w", False), ("r", "Lấy từ", 110, "center", False), ("k", "Cách chọn", 210, "w", False)], 8)
        self.tvc.pack(side="left", fill="both", expand=True)
        sbc.pack(side="left", fill="y")
        self.tvc.bind("<<TreeviewSelect>>", self.show_thumb)
        self.tvc.bind("<Double-1>", lambda e: self.preview_sel())
        self.thumb = tk.Label(fc, bg="#000", fg=MUTED, text="Chọn cảnh\nđể xem khung", width=30, height=9)
        self.thumb.pack(side="left", padx=(8, 0), anchor="n")

        def sb_(text, cmd):
            b_ = self.btn(fb2, text, cmd, small=True)
            b_.pack(side="left", padx=(0, 5))
            return b_
        self.scene_btns = [sb_("🔁 Đổi cảnh khác", lambda: self.swap_sel("best")), sb_("👤 Đổi sang cảnh có nhân vật chính", lambda: self.swap_sel("main")),
                           sb_("⏪ −1s", lambda: self.nudge_sel(-1.0)), sb_("+1s ⏩", lambda: self.nudge_sel(1.0)), sb_("▶ Xem cảnh", self.preview_sel),
                           sb_("🔒 Giữ / bỏ giữ", self.lock_sel), sb_("👤 Nhân vật chính…", self.open_main)]
        self.lbl_res = tk.Label(fb2, text="", bg=PANEL, fg=MUTED)
        self.lbl_res.pack(side="left", padx=8)
        self.menu = tk.Menu(self, tearoff=0, bg=T.PANEL2, fg=T.TEXT, activebackground=T.BTN_BLUE, activeforeground="#ffffff", relief="flat", bd=0, font=T.FONT)
        for t_, c_ in (("🔁 Đổi cảnh khác", lambda: self.swap_sel("best")), ("👤 Đổi sang cảnh có nhân vật chính", lambda: self.swap_sel("main")), ("⏪ Dịch −1s", lambda: self.nudge_sel(-1.0)),
                       ("⏩ Dịch +1s", lambda: self.nudge_sel(1.0)), ("▶ Xem cảnh", self.preview_sel), ("🔒 Giữ / bỏ giữ", self.lock_sel)):
            self.menu.add_command(label=t_, command=c_)
        self.tvc.bind("<Button-3>", self.popup_menu)


    # ------------------------------------------------------------ chung
    def say(self, t, pct=None):
        g = getattr(self._tl, "gen", None)
        self.q.put(("st", t, pct, self.gen if g is None else g))

    def pump(self):
        try:
            while True:
                m = self.q.get_nowait()
                if m[0] == "st":
                    if len(m) > 3 and m[3] != self.gen:
                        continue                                      # tin cua tac vu cu (da bam Dung)
                    if m[1] is not None:
                        self.lbl_st.config(text=m[1])
                    if m[2] is not None:
                        self.pb["value"] = m[2]
                elif m[0] == "call":
                    if len(m) > 2 and m[2] != self.gen:
                        continue
                    m[1]()
        except queue.Empty:
            pass
        self.after(100, self.pump)

    def busy_(self, b):
        self.busy = b
        self.page.on_busy()
        for w in (self.b1, self.b2, self.b3, self.b4, self.b5, self.b6, self.b7):
            w.config(state="disabled" if b else "normal")
        for w in getattr(self, "scene_btns", []):
            w.config(state="disabled" if b else "normal")

    def stop(self):
        """Dung ngay: tat het ffmpeg dang chay + bao cac buoc dang chay dung lai. Neu 6 giay sau van chua thoat (vd dang nghe giong) thi nha giao dien."""
        if not self.busy:
            self.say("Không có gì đang chạy.", None)
            return
        self.cancel = True
        n = core.kill_children()
        self.say("Đang dừng… (đã tắt %d tiến trình ffmpeg)" % n, None)
        gen = self.gen
        self.after(6000, lambda: self.force_release(gen))

    def force_release(self, gen):
        if self.busy and self.gen == gen:
            self.gen += 1                                                # bo qua moi ket qua con lai cua tac vu cu
            self.busy_(False)
            self.say("Đã dừng. (Một tác vụ nền có thể còn đang kết thúc, kết quả của nó sẽ bị bỏ.)", 0)

    def run_bg(self, fn, after=None, on_stop=None):
        if self.busy:
            return
        self.cancel = False
        self.gen += 1
        gen = self.gen
        self.busy_(True)

        def job():
            self._tl.gen = gen
            ok = True
            stopped = False
            try:
                self.page.need_ffmpeg(self.say, lambda: self.cancel)
                fn()
            except Exception as e:
                ok = False
                stopped = self.cancel or "Đã dừng" in str(e)
                if stopped:
                    self.say("Đã dừng.", 0)
                    if on_stop:
                        self.q.put(("call", on_stop, gen))
                else:
                    import traceback
                    asr._log("LOI: %s\n%s" % (e, traceback.format_exc()))
                    self.say("Lỗi: %s" % str(e).split("\n")[0][:200], 0)
                    self.q.put(("call", lambda e=e: self.show_error(str(e)), gen))
            self.q.put(("call", lambda: (self.busy_(False), after() if (after and ok) else None), gen))
        threading.Thread(target=job, daemon=True).start()

    def reset_all(self):
        if self.busy:
            return
        if self.S.vids or self.S.clips:
            if not messagebox.askyesno("SmartCut", "Xóa kết quả phân tích, ghép câu và các cảnh đã chọn để làm lại từ đầu?\n(Audio và video nguồn vẫn giữ; kết quả nghe giọng đã lưu nên chạy lại nhanh.)", parent=self):
                return
        self.S.vids, self.S.sents, self.S.assign, self.S.clips, self.S.fixed = [], [], [], [], {}
        self.S.locked, self.S.variant, self.S.faces, self.S.fc, self.S.main_ids = {}, 0, None, None, None
        self.S.vis_note, self.S.vis_ready = "", False
        self.skip = {}
        self.fill_sents()
        self.fill_clips()
        self.pb["value"] = 0
        self.say("Đã làm mới. Chỉnh lại video/audio rồi bấm ①.", 0)
        self.refresh_data()

    def show_error(self, msg):
        messagebox.showerror("SmartCut - Lỗi", msg + "\n\nBấm nút '📄 Xem log' để xem chi tiết.", parent=self)

    def open_log(self):
        p = os.path.join(asr.DATA, "log.txt")
        if not os.path.exists(p):
            messagebox.showinfo("SmartCut", "Chưa có lỗi nào được ghi.\n" + p, parent=self)
            return
        try:
            os.startfile(p)
        except AttributeError:
            import subprocess
            subprocess.Popen(["xdg-open", p])

    def files_changed(self):
        return bool(self.S.vids) and list(self.app.files) != list(self.S.files)

    def model_name(self):
        return MODELS.get(self.v_model.get(), "medium")

    def refresh_data(self):
        try:
            if self.files_changed():
                self.lbl_files.config(text="⚠ Danh sách «Video nguồn» đã thay đổi so với lần phân tích. Bấm ① (hoặc ②, tool sẽ hỏi phân tích lại) để dùng video mới.", fg=T.ORANGE)
            else:
                self.lbl_files.config(text="Video nguồn: %d video (lấy từ danh sách «Video nguồn» ở trên)." % len(self.app.files), fg=MUTED)
        except Exception:
            pass
        try:
            ok, t = pipeline.data_status(MODELS.get(self.v_model.get(), "medium"))
            self.lbl_data.config(text=t, fg=OK if ok else BAD)
        except Exception:
            pass

    def start_prefetch(self):
        m = MODELS.get(self.v_model.get(), "medium")
        if not asr.have():
            messagebox.showerror("SmartCut", "Bản này chưa có thư viện nghe giọng (faster-whisper). Cài lại bằng build.bat (cần internet).", parent=self)
            return
        self.run_bg(lambda: pipeline.prefetch(m, lambda t: self.say(t, None)), lambda: (self.refresh_data(), self.say("Đã tải xong dữ liệu AI. Dùng được rồi.", 100)))

    def bgm_volume(self):
        """0.03-0.30 (mac dinh 0.12): nhac nen chi nho nho duoi giong doc."""
        try:
            v = float(str(self.v_bgmv.get()).replace(",", ".") or 12)
        except ValueError:
            v = 12.0
        return max(0.03, min(0.30, v / 100.0))

    def sync_rhythm(self):
        """Cat theo nhip loi: do dai canh do nhip quyet dinh, o 'Moi canh toi da' khong con tac dung."""
        phrase = RHYTHMS.get(self.v_rhythm.get(), "phrase") == "phrase"
        try:
            self.cb_pace.config(state="readonly" if phrase else "disabled")
            self.sp_L.config(state="disabled" if phrase else "normal")
        except Exception:
            pass
        try:                                                     # o «xep dung thu tu video dau vao» chi hien o nhip Cham (cac nhip khac giu nhu cu)
            if phrase and PACES_UI.get(self.v_pace.get()) == "slow":
                self.sw_order.grid()
            else:
                self.sw_order.grid_remove()
        except Exception:
            pass

    def cfg(self):
        c = self.S.cfg
        c["rhythm"] = RHYTHMS.get(self.v_rhythm.get(), "phrase")
        c["pace"] = PACES_UI.get(self.v_pace.get(), "fast")
        c["Lmax"] = max(2.0, min(4.0, float(str(self.v_L.get()).replace(",", ".") or 4)))      # tối đa 4 giây một cảnh (dài hơn dễ bị quét bản quyền)
        c["gap"] = max(10.0, float(str(self.v_gap.get()).replace(",", ".") or 15))
        c["model"] = MODELS.get(self.v_model.get(), "medium")
        c["lang"] = LANGS.get(self.v_lang.get(), "vi")
        c["use_src"] = bool(self.v_src.get())
        c["neural"] = bool(self.v_neu.get())
        c["trim"] = bool(self.v_trim.get())
        c["fill"] = bool(self.v_fill.get())
        c["ppl_strict"] = bool(self.v_ppl.get())
        c["main_on"] = bool(self.v_main.get())
        c["vis_on"] = bool(self.v_vis.get())
        c["avoid_head"] = bool(self.v_head.get())
        c["keep_order"] = bool(self.v_order.get()) and c["rhythm"] == "phrase" and c["pace"] == "slow"      # bo tich / nhip khac = nhu ban 2.5.85
        try:
            ev = float(str(self.v_cameo_s.get()).replace(",", ".") or 0)
        except ValueError:
            ev = 60.0
        c["cameo"] = ev >= 15
        c["cameo_every"] = max(15.0, ev) if ev >= 15 else 0.0
        c["ppl_on"] = True
        c["floor"] = 3.0

    # ------------------------------------------------------------ audio
    def add_audio(self):
        ps = filedialog.askopenfilenames(title="Chọn audio review (theo thứ tự đọc)", filetypes=[("Audio", " ".join("*" + e for e in AEXT)), ("Tất cả", "*.*")])
        for p in ps:
            if p not in self.S.audios:
                self.S.audios.append(p)
        self.refresh_a()

    def refresh_a(self):
        self.tva.delete(*self.tva.get_children())
        for i, p in enumerate(self.S.audios):
            self.tva.insert("", "end", iid=str(i), values=(i + 1, os.path.basename(p), "…"))

        def job():
            tot = 0
            ds = []
            try:
                self.page.need_ffmpeg(self.say, lambda: False)
            except Exception:
                pass
            for p in list(self.S.audios):
                d = core.duration(p)
                ds.append(d)
                tot += d

            def put():
                for i, d in enumerate(ds):
                    if self.tva.exists(str(i)):
                        self.tva.set(str(i), "dur", fmt(d))
                self.lbl_a.config(text=("%d file · tổng khoảng %s (sau khi nối liền mạch có thể ngắn hơn một chút)" % (len(ds), fmt(tot))) if ds else "Chưa có audio.")
            self.q.put(("call", put))
        threading.Thread(target=job, daemon=True).start()

    def move_a(self, dx):
        sel = sorted(int(i) for i in self.tva.selection())
        a = self.S.audios
        for i in (sel if dx < 0 else reversed(sel)):
            j = i + dx
            if 0 <= j < len(a) and j not in sel:
                a[i], a[j] = a[j], a[i]
        self.refresh_a()
        self.tva.selection_set([str(i + dx) for i in sel if 0 <= i + dx < len(a)])

    def del_a(self):
        for i in sorted((int(i) for i in self.tva.selection()), reverse=True):
            del self.S.audios[i]
        self.refresh_a()

    # ------------------------------------------------------------ buoc 1
    def start_analyze(self, then_select=False):
        if not self.S.audios:
            messagebox.showinfo("SmartCut", "Thêm audio review trước.")
            return
        if not self.app.files:
            messagebox.showinfo("SmartCut", "Thêm video vào «Video nguồn» ở trên (đúng thứ tự 1 → n) trước.", parent=self)
            return
        if not asr.have():
            messagebox.showerror("SmartCut", "Bản này chưa có thư viện nghe giọng (faster-whisper). Cài lại bằng build.bat (cần internet).", parent=self)
            return
        try:
            self.cfg()
        except Exception:
            messagebox.showerror("SmartCut", "Số giây không hợp lệ.")
            return
        if self.ensure_gpu(lambda: self.start_analyze(then_select)):
            return
        self.S.files = list(self.app.files)
        self.S.fixed = {}
        self.S.clips = []
        def cleanup():                                   # dung giua chung: bo ket qua do dang de khong lech voi danh sach cau/video
            self.S.vids, self.S.sents, self.S.assign, self.S.clips, self.S.faces, self.S.fc = [], [], [], [], None, None
            self.fill_sents()
            self.fill_clips()
        self.run_bg(lambda: self.S.analyze(lambda t: self.say(t), lambda f: self.say(None, f * 100), lambda: self.cancel),
                    (lambda: (self.after_analyze(), self.start_select() if then_select else None)), on_stop=cleanup)

    def ensure_gpu(self, then):
        """May co card NVIDIA nhung chua co thu vien CUDA: hoi tai NGAY TRONG APP (~1 GB, mot lan) roi chay tiep bang GPU; khong tai thi chay CPU.
        Tra ve True neu da chuyen sang tai (then se chay lai sau khi tai xong) hoac nguoi dung huy; False neu cu chay tiep luon."""
        if getattr(self, "_cuda_declined", False) or asr.gpu_info()[0] != "need_cuda":
            return False
        r = messagebox.askyesnocancel(
            "SmartCut — dùng GPU",
            "Máy bạn có card NVIDIA nhưng chưa có thư viện GPU (CUDA), nên nghe giọng đang chạy bằng CPU — chậm hơn nhiều lần.\n\n"
            "• Có: tải ngay thư viện GPU (~1 GB, chỉ một lần, tải ngay trong chương trình), xong tự chạy tiếp bằng GPU.\n"
            "• Không: chạy bằng CPU lần này (chậm).\n• Hủy: quay lại.", parent=self)
        if r is None:
            return True
        if r is False:
            self._cuda_declined = True
            return False
        me = self

        class _Ev:
            def is_set(self):
                return me.cancel

        def dl():
            from datahub import packs
            ctx = packs.Ctx(progress=lambda pct, text="": self.say(text or "Đang tải thư viện GPU…", pct), log=lambda t: self.say(t, None), stop_event=_Ev())
            self.say("Đang tải thư viện GPU (NVIDIA CUDA) — một lần, khoảng 1 GB…", 0)
            packs.Cuda().install(ctx)
            asr.reset_gpu()
        self.run_bg(dl, lambda: (self.refresh_data(), self.say("Đã có thư viện GPU. Bắt đầu phân tích bằng GPU…", 0), then()))
        return True

    def vname(self, j):
        return "%d. %s" % (j + 1, os.path.basename(self.S.files[j]))

    def after_analyze(self):
        self.cb_assign.config(values=[self.vname(j) for j in range(len(self.S.files))])
        self.fill_sents()
        self.fill_clips()
        vis = ""
        if self.S.cfg.get("vis_on", True):
            vis = " Đã xem hình ảnh các video (hiểu nội dung)." if self.S.vis_ready else " (Chưa dùng được hiểu hình ảnh: %s)" % (self.S.vis_note or "không rõ lý do")
            if self.S.vis_ready and self.S.vis_note:
                vis += " " + self.S.vis_note
        self.say("Xong bước ①: %d câu, tổng %s.%s Kiểm tra cột Video của từng câu rồi bấm ②." % (len(self.S.sents), fmt(self.S.total), vis), 100)

    def fill_sents(self):
        self.tvs.delete(*self.tvs.get_children())
        for i, s in enumerate(self.S.sents):
            kh = " + ".join(x for x, f in (("nội dung", s.get("tanchor")), ("hình ảnh", s.get("vanchor"))) if f)
            self.tvs.insert("", "end", iid=str(i), values=(i + 1, "%s–%s" % (fmt(s["t0"]), fmt(s["t1"])), s["text"], s.get("en", ""), self.vname(self.S.assign[i]),
                                                          ROLE.get(s.get("role"), ""), ("✔ " + kh) if kh else ""))

    def apply_assign(self):
        v = self.v_assign.get()
        sel = [int(i) for i in self.tvs.selection()]
        if not v or not sel:
            messagebox.showinfo("SmartCut", "Chọn các câu rồi chọn video muốn gán.")
            return
        j = int(v.split(".")[0]) - 1
        for i in sel:
            self.S.fixed[i] = j
        self.run_bg(self.S.reassign, lambda: (self.fill_sents(), self.say("Đã gán lại. Bấm ② để chọn cảnh lại.", 100)))

    # ------------------------------------------------------------ buoc 2
    def start_select(self):
        if self.busy:
            return
        if self.files_changed():
            if messagebox.askyesno("SmartCut", "Danh sách video đã thay đổi so với lần phân tích.\nPhân tích lại với video mới rồi chọn cảnh luôn?", parent=self):
                self.start_analyze(then_select=True)
            return
        if not self.S.vids:
            messagebox.showinfo("SmartCut", "Bấm ① trước.")
            return
        try:
            self.cfg()
        except Exception:
            return
        if self.S.needs_reanalysis():
            if messagebox.askyesno("SmartCut", "Bạn đã đổi kiểu cắt / nhịp cắt so với lúc phân tích nên các đoạn video ứng viên phải tính lại.\nPhân tích lại video rồi chọn cảnh luôn?", parent=self):
                self.start_analyze(then_select=True)
            return
        self.skip = {}
        info = {}

        def fn():
            self.say("Đang chọn cảnh…", 5)
            info.update(self.S.select(lambda f: self.say("Đang chọn cảnh…", f * 100), lambda: self.cancel, variant=0, keep_locked=False))
        self.run_bg(fn, lambda: self.after_select(info))

    def start_regen(self):
        """Tao lai: van uu tien khop loi, nhung lay cac canh KHAC o nhung dong chua khoa (🔒)."""
        if self.busy:
            return
        if not self.S.vids or not self.S.clips:
            messagebox.showinfo("SmartCut", "Bấm ② chọn cảnh trước, rồi mới tạo lại được.", parent=self)
            return
        if self.files_changed():
            messagebox.showinfo("SmartCut", "Danh sách video đã thay đổi. Bấm ② để phân tích lại trước.", parent=self)
            return
        try:
            self.cfg()
        except Exception:
            return
        self.skip = {}
        info = {}
        v = self.S.variant + 1

        def fn():
            self.say("Đang tạo lại cảnh (bản %d)…" % (v + 1), 5)
            info.update(self.S.select(lambda f: self.say("Đang tạo lại cảnh (bản %d)…" % (v + 1), f * 100), lambda: self.cancel, variant=v, keep_locked=True))
        self.run_bg(fn, lambda: self.after_select(info))

    def select_report(self, info):
        """-> (cau thong bao, canh bao co can hop thoai khong). Noi ro: da phu kin chua, da phai ha khoang cach / dung lai hay chua."""
        n, S = len(self.S.clips), int(info.get("slots", 0))
        L, req = float(self.S.cfg.get("Lmax", 4.0)), float(info.get("gap_req", 15.0))
        have_m, voice_m = info.get("have_s", 0.0) / 60.0, self.S.total / 60.0
        miss = int(info.get("missing", 0))
        vr = int(info.get("variant", 0))
        nm = sum(1 for c in self.S.clips if c["kind"] == "noidung")
        nv = sum(1 for c in self.S.clips if c["kind"] == "hinh")
        title = ("Xong bước ② (bản tạo lại #%d, giữ %d cảnh đã khóa)" % (vr, info.get("locked", 0))) if vr else "Xong bước ②"
        if miss:
            base = "%s: chỉ chọn được %d/%d cảnh (%d câu khớp nội dung)." % (title, n, S, info.get("anchors", 0))
        else:
            base = "%s: %d cảnh phủ kín giọng review %s." % (title, n, fmt(self.S.total))
            if info.get("rhythm") == "phrase":
                base += " Cắt theo nhịp lời: mỗi cảnh trung bình %.1f giây, điểm cắt đặt ở chỗ ngắt hơi / hết cụm." % info.get("avg_len", 0.0)
                if info.get("keep_order"):
                    off = int(info.get("off_order", 0))
                    base += (" Bám thứ tự video nguồn: %d/%d cảnh nằm đúng video đã xếp cho câu đó." % (n - off, n)) if off else " Bám thứ tự video nguồn: mọi cảnh đều nằm đúng video đã xếp cho câu đó (x1 → xn)."
                    if off:
                        base += " %d cảnh phải mượn video kề bên vì video đó không còn đoạn đủ dài." % off
        if info.get("vis_on"):
            base += " %d cảnh khớp lời (tiếng gốc video), %d cảnh khớp hình ảnh với câu review, %d cảnh chọn theo vai trò câu." % (nm, nv, n - nm - nv)
        else:
            base += " %d cảnh lấy đúng theo nội dung lời (khớp tiếng gốc video), %d cảnh chọn theo vai trò câu." % (nm, n - nm)
            if self.S.cfg.get("vis_on", True):
                base += " (Chưa dùng hiểu hình ảnh: %s)" % (self.S.vis_note or "bấm ① lại để tool xem hình các video")
        base += " Không dùng cảnh màn hình, nền đen/chữ hoặc ảnh tĩnh để bù."
        if info.get("screen_seconds"):
            base += " Phát hiện khoảng %.1f giây màn hình/thẻ chữ trong nguồn." % info["screen_seconds"]
        if info.get("avoid_head"):
            if info.get("have_head"):
                base += " Đã tránh %d đoạn mặt to/người nói trước camera%s." % (info.get("head_wins", 0), (" (vẫn còn %d cảnh mặt to vì hết cảnh khác — thêm video)" % info["head_clips"]) if info.get("head_clips") else "")
            else:
                base += " (Chưa lọc được cảnh mặt to vì chưa nhận diện được người — cần OpenCV 4.)"
        if info.get("cameo_every"):
            if info.get("cameo"):
                base += " Đã chèn %d cảnh giới thiệu nhân vật chính (khoảng %d giây một cảnh)." % (info["cameo"], int(info["cameo_every"]))
            elif not info.get("cameo_pool"):
                base += " (Chưa chèn được cảnh nhân vật chính: chưa nhận ra ai — cần mô hình khuôn mặt, bấm ① lại; hoặc chọn người ở nút 'Nhân vật chính…'.)"
        if info.get("have_main") and self.S.cfg.get("main_on", False):
            base += " %d/%d cảnh có nhân vật chính." % (info.get("main_clips", 0), n)
        elif (self.S.cfg.get("main_on", False) or self.S.cfg.get("avoid_head", True)) and getattr(self.S, "face_note", ""):
            base += " (%s)" % self.S.face_note[:160]
        if info.get("ppl_strict") and info.get("have_ppl"):
            base += " %d/%d cảnh có người cử động%s." % (info.get("tier0", 0), n, "" if info.get("tier_used", 2) <= 1 else " (không đủ cảnh có người nên phải dùng thêm cảnh khác)")
        elif getattr(self.S, "people_note", "") and info.get("ppl_strict"):
            base += " " + self.S.people_note
        gu = float(info.get("gap_used", req))
        if miss:
            tail = " ⚠ CÒN THIẾU %d cảnh (%.0f giây để trống hình): video nguồn không còn đoạn dùng được nào để bù (đã bỏ nền đen/chữ/cảnh tĩnh). Hãy thêm video: giọng %.0f phút." % (miss, miss * L, voice_m)
            if not info.get("fill", True):
                tail += " (Bạn đang tắt ô 'Thiếu video thì tự bù' — bật lên để tool tự bù cho đủ giọng.)"
            return base + tail, True
        fs, fr = int(info.get("forced_scene", 0)), int(info.get("forced_reuse", 0))
        if fs or fr:
            need = info.get("slots", 0) * (L + 10.0) / 0.75 / 60.0
            parts = []
            if fs:
                parts.append("%d cảnh lấy thêm từ CÙNG cảnh gốc với một cảnh khác (cách nhau ≥3s, không bao giờ liền nhau)" % fs)
            if fr:
                parts.append("%d cảnh phải DÙNG LẠI đoạn đã lấy (xếp cách xa nhau trên dòng thời gian, không liền nhau)" % fr)
            return (base + " Video nguồn (%.0f phút) không đủ cho giọng %.0f phút nên tool đã BÙ cho kín giọng: %s. Muốn hết lặp: nên có khoảng %.0f phút video trở lên." % (have_m, voice_m, "; ".join(parts), need), True)
        if gu < min(req, 10.0) - 1e-9:
            need = info.get("slots", 0) * (L + 10.0) / 0.75 / 60.0
            return (base + " Video nguồn (%.0f phút) không đủ chỗ để các đoạn cùng video cách ≥10s nên tool đã hạ xuống %.0fs (vẫn KHÔNG cùng cảnh gốc, không lặp). Muốn cách ≥10s: nên có khoảng %.0f phút video trở lên." % (have_m, gu, need)), False
        return base + " Chưa ưng thì chọn dòng bấm '🔁 Đổi cảnh khác', hoặc bấm '🔄 Tạo lại cảnh' (🔒 giữ lại các dòng đã ưng); xong bấm ③.", False

    def after_select(self, info):
        self.fill_sents()
        self.fill_clips()
        msg, warn = self.select_report(info)
        self.say(msg, 100)
        if warn:
            messagebox.showwarning("SmartCut", msg, parent=self)

    def fill_clips(self):
        self.tvc.delete(*self.tvc.get_children())
        for i, c in enumerate(self.S.clips):
            vs_ = c.get("vsim", 0.0) if self.S.sents[c["si"]].get("en") else 0.0
            if c["kind"] == "nhanvat":
                how = "giới thiệu nhân vật chính"
            elif c["kind"] == "noidung":
                how = "khớp nội dung" + (" + hình ảnh" if vs_ >= story.VIS_OK else "")
            elif c["kind"] == "hinh":
                how = "khớp hình ảnh %d%%" % int(round(100 * vs_))
            else:
                how = "theo vai trò · " + ROLE.get(c["role"], "")
            if c.get("main", 0.0) >= 0.5 and c["kind"] != "nhanvat":
                how += " · nhân vật chính"
            elif c.get("tier", 2) <= 1:
                how += " · có người"
            if c.get("forced"):
                how += " · BÙ (cùng cảnh gốc)" if c["forced"] == "same_scene" else (" · mượn video kề bên" if c["forced"] == "borrow" else " · BÙ (dùng lại đoạn)")
            if c.get("nudged"):
                how += " · đã dịch"
            lk = c.get("k") in self.S.locked
            self.tvc.insert("", "end", iid=str(i), values=(("🔒%d" if lk else "%d") % (i + 1), fmt(c["t"]), "%.1f" % c["l"], self.S.sents[c["si"]]["text"][:80], self.vname(c["v"])[:28],
                                                          "%s–%s" % (fmt(c["start"]), fmt(c["end"])), how))
        self.lbl_res.config(text=("%d cảnh · 🔒 %d" % (len(self.S.clips), len(self.S.locked))) if self.S.clips else "")

    def _sel(self):
        return sorted(int(i) for i in self.tvc.selection())

    def _reselect(self, sel):
        self.tvc.selection_set([str(i) for i in sel if self.tvc.exists(str(i))])

    def swap_sel(self, mode="best"):
        if self.busy:
            return
        sel = self._sel()
        if not sel:
            messagebox.showinfo("SmartCut", "Chọn một hoặc nhiều dòng ở bảng 'Các cảnh đã chọn' trước.", parent=self)
            return
        fail = []
        for i in sel:
            c = self.S.clips[i]
            sk = self.skip.setdefault(i, set())
            sk.add((c["v"], round(c["start"], 1)))
            n = self.S.swap(i, sk, mode)
            if not n:
                fail.append(i + 1)
        self.fill_clips()
        self._reselect(sel)
        self.show_thumb()
        if fail:
            self.say(("Không còn cảnh có nhân vật chính phù hợp ở dòng %s." if mode == "main" else "Không còn cảnh nào khác phù hợp ở dòng %s.") % ", ".join(map(str, fail)), None)
        else:
            self.say("Đã đổi %d cảnh. Bấm 'Xem cảnh' (hoặc bấm đúp) để xem; chưa ưng bấm đổi tiếp." % len(sel), None)

    def nudge_sel(self, dt):
        if self.busy:
            return
        sel = self._sel()
        if not sel:
            messagebox.showinfo("SmartCut", "Chọn dòng cần dịch điểm cắt trước.", parent=self)
            return
        moved = sum(1 for i in sel if self.S.nudge(i, dt))
        self.fill_clips()
        self._reselect(sel)
        self.show_thumb()
        self.say("Đã dịch điểm cắt %+.0fs ở %d cảnh." % (dt, moved) if moved else "Không dịch được thêm (đã sát đầu/cuối video).", None)

    def lock_sel(self):
        sel = self._sel()
        if not sel:
            messagebox.showinfo("SmartCut", "Chọn dòng cần giữ rồi bấm lại. 🔒 = 'Tạo lại cảnh' sẽ KHÔNG đổi dòng đó.", parent=self)
            return
        for i in sel:
            self.S.toggle_lock(i)
        self.fill_clips()
        self._reselect(sel)

    def popup_menu(self, e):
        iid = self.tvc.identify_row(e.y)
        if iid and iid not in self.tvc.selection():
            self.tvc.selection_set(iid)
        try:
            self.menu.tk_popup(e.x_root, e.y_root)
        finally:
            self.menu.grab_release()

    def preview_sel(self):
        """Xuat nhanh 1 canh ra file tam roi mo bang trinh phat mac dinh de xem dung doan se cat."""
        sel = self._sel()
        if not sel:
            return
        c = self.S.clips[sel[0]]
        src = self.S.files[c["v"]]
        self._prev_n += 1
        dst = os.path.join(tempfile.gettempdir(), "smartcut_prev_%d.mp4" % self._prev_n)
        self.say("Đang chuẩn bị xem cảnh %d…" % (sel[0] + 1), None)

        def job():
            try:
                self.page.need_ffmpeg(self.say, lambda: False)
                core.export_clip(src, c["start"], c["l"], dst, copy=False)
            except Exception as e:
                self.say("Không xem được cảnh: %s" % str(e)[:120], None)
                return

            def play():
                try:
                    os.startfile(dst)
                except AttributeError:
                    import subprocess
                    subprocess.Popen(["xdg-open", dst])
                self.say("Đang mở cảnh %d (%s–%s của %s)." % (sel[0] + 1, fmt(c["start"]), fmt(c["end"]), self.vname(c["v"])), None)
            self.q.put(("call", play))
        threading.Thread(target=job, daemon=True).start()

    # ------------------------------------------------------------ nhan vat chinh
    def open_main(self):
        S = self.S
        if S.fc is None and S.faces is not None:
            try:
                S.cluster_faces()
            except Exception:
                pass
        cl = (S.fc or {}).get("clusters") or []
        if not cl:
            messagebox.showinfo("SmartCut", (getattr(S, "face_note", "") or "Chưa có dữ liệu khuôn mặt.") + "\n\nBật ô 'Cộng nhẹ điểm cho cảnh có NHÂN VẬT CHÍNH' rồi bấm ① "
                                "(lần đầu tải mô hình nhận diện khuôn mặt khoảng 40MB).", parent=self)
            return
        top = tk.Toplevel(self)
        top.title("Chọn nhân vật chính")
        top.configure(bg=BG)
        top.transient(self.winfo_toplevel())
        T.dark_titlebar(top)
        tk.Label(top, text="Tick những người là NHÂN VẬT CHÍNH. Cảnh có họ được cộng điểm (khớp lời vẫn ưu tiên hơn).\nThường là người xuất hiện nhiều nhất — các ô xếp theo mức xuất hiện.",
                 bg=BG, fg=FG, justify="left").pack(anchor="w", padx=14, pady=(12, 6))
        row = tk.Frame(top, bg=BG)
        row.pack(fill="x", padx=14, pady=4)
        top._imgs, vars_ = [], {}
        for c in cl[:8]:
            f = tk.Frame(row, bg=PANEL, highlightbackground=LINE, highlightthickness=1)
            f.pack(side="left", padx=5, pady=4)
            im = None
            if c.get("thumb") and os.path.exists(c["thumb"]):
                try:
                    im = tk.PhotoImage(file=c["thumb"])
                except Exception:
                    im = None
            top._imgs.append(im)
            tk.Label(f, image=im, text="" if im else "(không có ảnh)", bg="#000", fg=MUTED, width=110 if im is None else 0).pack(padx=6, pady=(6, 2))
            tk.Label(f, text="Người %d\n%d khung · %d video" % (c["id"] + 1, c["n_frames"], len(c["vids"])), bg=PANEL, fg=FG).pack()
            v = tk.BooleanVar(value=c["id"] in (S.main_ids or []))
            vars_[c["id"]] = v
            self.sw(f, "Nhân vật chính", v).pack(padx=8, pady=(2, 8))
        bt = tk.Frame(top, bg=BG)
        bt.pack(fill="x", padx=14, pady=(6, 12))

        def apply():
            ids = [i for i, v in vars_.items() if v.get()]
            S.set_main(ids)
            top.destroy()
            self.say("Đã chọn %d nhân vật chính. Bấm ② (chọn lại) hoặc 🔄 Tạo lại cảnh để áp dụng." % len(ids), None)
        self.btn(bt, "Áp dụng", apply, True).pack(side="left")
        self.btn(bt, "Đóng", top.destroy).pack(side="left", padx=8)

    def show_thumb(self, _e=None):
        sel = self.tvc.selection()
        if not sel:
            return
        c = self.S.clips[int(sel[0])]
        src = self.S.files[c["v"]]
        mid = (c["start"] + c["end"]) / 2

        def job():
            dst = os.path.join(tempfile.gettempdir(), "smartcut_story_thumb.png")
            try:
                os.remove(dst)
            except OSError:
                pass
            if core.thumb(src, mid, dst, 260):
                def put():
                    try:
                        self._thumb = tk.PhotoImage(file=dst)
                        self.thumb.config(image=self._thumb, text="", width=self._thumb.width(), height=self._thumb.height())
                    except Exception:
                        pass
                self.q.put(("call", put))
        threading.Thread(target=job, daemon=True).start()

    # ------------------------------------------------------------ buoc 3
    def open_edit(self):
        if getattr(self.S,"info",{}).get("missing"):
            messagebox.showinfo("SmartCut", "Chưa đủ cảnh hợp lệ để phủ lời review. Thêm video nguồn rồi phân tích/chọn lại; tool không lấy cảnh màn hình hoặc ảnh tĩnh để bù.", parent=self)
            return
        if self.files_changed():
            messagebox.showinfo("SmartCut", "Danh sách video đã thay đổi. Bấm ② để phân tích lại và chọn cảnh mới trước khi mở trong Edit.", parent=self)
            return
        if not self.S.clips or not self.S.audio_path:
            messagebox.showinfo("SmartCut", "Bấm ② chọn cảnh trước.", parent=self)
            return
        cuts = [(self.S.files[c["v"]], c["start"], c["l"]) for c in sorted(self.S.clips, key=lambda c: c["t"])]
        cues = None
        if self.v_subs.get():
            import edit_autosub
            cues = edit_autosub.story_cues(self.S.sents, self.S.total) or None      # lay thang cac cau da nghe tu audio review cua ban: khong nghe lai
        bg = None
        kind = BGMS_UI.get(self.v_bgm.get(), "auto")
        if kind:                                               # nhac nen da chon cung duoc mang sang Edit (lap lien mach, am luong theo o «Am luong nhac nen»)
            try:
                if kind == "auto":
                    kind = bgm.pick(os.path.basename(str(self.S.audio_path)))
                bg = dict(path=bgm.make_file(kind, os.path.join(os.path.expanduser("~"), "SmartCutData", "bgm")), vol=self.bgm_volume())
            except Exception as e:
                messagebox.showwarning("SmartCut", "Không tạo được nhạc nền nên mở Edit không kèm nhạc: %s" % e, parent=self)
        self.app.app.open_cuts_in_edit(cuts, self.S.audio_path, cues, bg)

    def start_export(self):
        if getattr(self.S,"info",{}).get("missing"):
            messagebox.showinfo("SmartCut", "Chưa đủ cảnh hợp lệ để phủ lời review. Thêm video nguồn rồi phân tích/chọn lại; tool không lấy cảnh màn hình hoặc ảnh tĩnh để bù.", parent=self)
            return
        if self.files_changed():
            messagebox.showinfo("SmartCut", "Danh sách video đã thay đổi. Bấm ② để phân tích lại và chọn cảnh mới trước khi tạo project.", parent=self)
            return
        if not self.S.clips:
            messagebox.showinfo("SmartCut", "Bấm ② chọn cảnh trước.")
            return
        short = self.S.total - sum(c["l"] for c in self.S.clips)
        if short > 1.0 and not messagebox.askyesno(
                "SmartCut", "Các cảnh mới phủ được %s trên %s giọng review (thiếu %.0f giây) nên cuối project sẽ trống hình.\n\nVẫn tạo project?" % (
                    fmt(self.S.total - short), fmt(self.S.total), short), parent=self):
            return
        out = {}

        def fn():
            try:
                import pycapcut  # noqa
            except ImportError:
                raise RuntimeError("Thiếu thư viện pycapcut. Chạy lại build.bat (cần internet).")
            name = capcut.clean_name(self.v_pn.get(), capcut.stamp().replace("SmartCut_", "SmartCutReview_"))
            bpath, bvol = None, self.bgm_volume()
            kind = BGMS_UI.get(self.v_bgm.get(), "auto")
            if kind:
                if kind == "auto":
                    kind = bgm.pick(name)
                self.say("Đang tạo nhạc nền (%s)…" % bgm.LABELS[kind].split(" — ")[0], 25)
                try:
                    bpath = bgm.make_file(kind, os.path.join(os.path.expanduser("~"), "SmartCutData", "bgm"))
                except Exception as e:                       # nhac loi thi van tao project (khong nhac), bao ro
                    out["bgm_err"] = "%s: %s" % (type(e).__name__, e)
                    bpath = None
            out["bgm"] = kind if bpath else ""
            self.say("Đang tạo project CapCut…", 30)
            out["p"], out["t"], out["i"] = capcut.make_story_draft(self.app.v_cc.get().strip(), name, self.S.clips, self.S.files, self.S.audio_path,
                                                                  bgm_path=bpath, bgm_vol=bvol)
            out["n"] = os.path.basename(out["p"])
        def after():
            mus = (" Nhạc nền «%s» %d%% ở track riêng." % (bgm.LABELS[out["bgm"]].split(" — ")[0], round(self.bgm_volume() * 100))) if out.get("bgm") else (
                (" (Không thêm được nhạc nền: %s.)" % out["bgm_err"]) if out.get("bgm_err") else "")
            self.say("Xong! Project '%s' (%s, %d cảnh, audio review liền mạch, tiếng video gốc đã tắt).%s %s" % (
                out["n"], fmt(out["t"]), len(self.S.clips), mus, capcut.done_note(out.get("i"))), 100)
            capcut.offer_restart(self, out.get("i"), out.get("p"), self.say)
        self.run_bg(fn, after)
