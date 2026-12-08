# -*- coding: utf-8 -*-
"""HAI TRANG RIENG (cung 1 khung giao dien, khac che do):
  - HardsubPage  (tab «Quét hardsub (OCR)»)            : quet chu CUNG (in tren hinh) bang OCR (hardsub.py), chay hoan toan tren may; hoac tach phu de MEM co san.
  - AsrPage      (tab «Lấy sub Jianying / CapCut»)      : NGHE GIONG NOI bang may chu nhan dang cua Jianying hoac CapCut (asr_cloud.py, chon o o «Máy chủ»), gui AM THANH len ByteDance.
  - AsrBilibiliPage (tab «Lấy sub Bilibili») : cung khung, may chu Bijian cua Bilibili.
Ca hai luu .srt CANH video, ten = ten video goc; deu co o ĐỔI TỐC ĐỘ video (giam/tang): moc gio SRT khop video da doi, tuy chon xuat luon video do (slowvideo.py).
Phan thuat toan nam o hardsub.py / asr_cloud.py (nap muon: chi khi bam chay, nen trang mo nhanh)."""
import base64, os, queue, re, subprocess, threading, time, traceback
import tkinter as tk
from tkinter import ttk, filedialog, messagebox

import gender as GD
from theme import VScroll, owns_wheel
from . import ffmpeg_dl as fd
from . import asr_cloud as A, slowvideo as SV, srtio, store, videoinfo as VI
from .ui import *

VIDEO_TYPES = [("Video", "*.mp4 *.mkv *.avi *.mov *.flv *.webm *.ts *.m4v *.wmv *.mpg *.mpeg *.rmvb *.m2ts"), ("Tất cả", "*.*")]
QUALITY = [("Kỹ — 10 khung/giây (khuyên dùng)", 10.0), ("Rất kỹ — 15 khung/giây (chậm hơn, bắt cả chữ hiện rất ngắn)", 15.0), ("Nhanh — 5 khung/giây", 5.0)]
FPS_MIN, FPS_MAX = 3.0, 30.0                       # o «Do ky» nhap tu do trong khoang nay (khung/giay)
DEFAULT_REGION = (0.0, 0.68, 1.0, 1.0)
PREVIEW_W = 600


def parse_fps(text):
    """'Kỹ — 10 khung/giây (khuyên dùng)' / '20' / '7,5' -> số khung/giây; None nếu không có số."""
    m = re.search(r"\d+(?:[.,]\d+)?", str(text or ""))
    return float(m.group(0).replace(",", ".")) if m else None


def clamp_fps(v):
    try:
        return min(FPS_MAX, max(FPS_MIN, float(v)))
    except Exception:
        return 10.0


def parse_lang(text):
    """'Tiếng Trung (zh-CN)' / 'zh-CN' -> 'zh-CN'; mac dinh zh-CN."""
    m = re.search(r"\b([a-z]{2}-[A-Z]{2})\b", str(text or ""))
    return m.group(1) if m else "zh-CN"


def fps_label(v):
    for lab, f in QUALITY:
        if abs(f - v) < 1e-9:
            return lab
    return "%g khung/giây" % v


SRV_SHORT = {"jianying": "Jianying", "capcut": "CapCut", "bilibili": "Bijian"}          # ten may chu dung trong loi nhac / hop thoai


class ExtractPage(Page):
    """Khung chung. Lop con dat MODE ('ocr' | 'voice'), CFG (khoa cau hinh), key, title."""
    key, title = "extract", "Quét hardsub (OCR)"
    MODE, CFG = "ocr", "extract"
    SERVER = ""                                       # tab giong noi: may chu dang dung ('jianying' | 'capcut' | 'bilibili'); khong tu chuyen sang may chu khac
    SERVER_NAME = ""
    CHOOSE = ()                                       # khac rong: tab co O CHON may chu giua cac may chu nay (SERVER doi theo o chon)
    COMPANY = "ByteDance"                             # cong ty so huu may chu nhan dang (hien trong thong bao rieng tu)

    def __init__(self, master, shell):
        super().__init__(master, shell)
        c = dict(shell.cfg.get(self.CFG) or {})
        if self.MODE == "voice" and not c:                          # nang tu 2.1.6 (mot tab chung): ke thua cai dat giong noi da luu o khoa 'extract'
            old = shell.cfg.get("extract") or {}
            c = {k: old[k] for k in ("server", "language", "clean", "fallback", "gap", "deep", "deep_long", "asr_ok", "speed", "slow_export", "slow_fps", "speed_pitch", "last_dir") if k in old}
        own = shell.cfg.get(self.CFG) or {}
        cc = shell.cfg.get("asrcc") or {}
        if self.MODE == "voice" and self.CHOOSE and cc and not own.get("merged"):
            # nang tu 2.5.70-2.5.90 (2 tab rieng Jianying / CapCut): gop cai dat tab CapCut cu vao tab chung
            if not own:
                c = dict(cc)                                          # chi tung dung tab CapCut: giu nguyen cai dat do, chon san may chu CapCut
                c["server"] = "capcut"
            else:
                c = dict(own)
                if cc.get("language"):
                    c["language"] = cc["language"]                    # ngon ngu chi co nghia voi CapCut
                if cc.get("asr_ok"):
                    c["asr_ok"] = True                                # cung 1 cong ty (ByteDance): da dong y o tab nao thi thoi
        if self.MODE == "voice" and self.SERVER == "bilibili" and not shell.cfg.get(self.CFG):
            old = shell.cfg.get("asr") or {}                          # tab Bilibili moi: giu cung tuy chon TOC DO (giam toc do, xuat video theo toc do lay sub) + lam sach tu tab Jianying.
            c = {k: old[k] for k in ("clean", "gap", "speed", "slow_export", "slow_fps", "speed_pitch", "last_dir", "gender") if k in old}     # KHONG ke thua dong y gui am thanh (hang khac) va luot 2 (gui gap doi len may chu khong chinh thuc)
            c["deep"] = False
        if self.CHOOSE:                                                # tab chung Jianying / CapCut: may chu theo o chon (luu o cau hinh)
            self.SERVER = c.get("server") if c.get("server") in self.CHOOSE else self.CHOOSE[0]
            self.SERVER_NAME = SRV_SHORT.get(self.SERVER, self.SERVER)
        self.q = queue.Queue()
        self.cancel = threading.Event()
        self._busy = False
        self.items = []                                   # {path, iid, info, status}
        self.region = tuple(c.get("region") or DEFAULT_REGION)
        if len(self.region) != 4 or not (0 <= self.region[1] < self.region[3] <= 1):
            self.region = DEFAULT_REGION
        self._img, self._rect, self._drag, self._pv_job, self._pv_token = None, None, None, None, 0
        self._last_dir = c.get("last_dir") or ""
        self._poll_job = None
        self.results = []
        self._asr_ok = bool(c.get("asr_ok", False))                # da dong y gui am thanh len may chu ByteDance

        voice = self.MODE == "voice"
        if voice and self.CHOOSE:
            head = "Lấy phụ đề từ video bằng Jianying / CapCut"
            intro = ("NGHE GIỌNG NÓI của video bằng máy chủ nhận dạng của Jianying hoặc CapCut — chọn ở ô «Máy chủ» bên dưới — rồi lưu thành .srt NGAY CẠNH video, tên trùng tên video gốc. "
                     "Mỗi lần chỉ dùng ĐÚNG máy chủ đã chọn (không tự chuyển sang máy chủ kia). Muốn thử Bilibili thì mở tab «Lấy sub Bilibili». "
                     "Muốn lấy chữ in trên hình thì dùng tab «Quét hardsub (OCR)». Dịch thì sang tab «Dịch phụ đề SRT».")
        elif voice:
            head = "Lấy phụ đề từ video bằng %s" % self.SERVER_NAME
            intro = ("NGHE GIỌNG NÓI của video bằng máy chủ nhận dạng của %s, rồi lưu thành .srt NGAY CẠNH video, tên trùng tên video gốc. "
                     "Tab này CHỈ dùng máy chủ %s (không tự chuyển sang máy chủ kia — muốn thử Jianying hoặc CapCut thì mở tab «Lấy sub Jianying / CapCut»). "
                     "Muốn lấy chữ in trên hình thì dùng tab «Quét hardsub (OCR)». Dịch thì sang tab «Dịch phụ đề SRT».") % (self.SERVER_NAME, self.SERVER_NAME)
        else:
            head = "Quét hardsub — lấy chữ in sẵn trên hình"
            intro = ("Quét chữ CỨNG (in sẵn trên hình) bằng OCR chạy ngay trên máy — không gửi gì đi đâu — rồi lưu thành .srt NGAY CẠNH video, tên trùng tên video gốc. "
                     "Muốn lấy theo giọng nói thì dùng tab «Lấy sub Jianying / CapCut» hoặc «Lấy sub Bilibili». Dịch thì sang tab «Dịch phụ đề SRT».")
        # ---- 3) chay
        g = section(self, "3. Lấy phụ đề", padx=22)
        self.run_footer = g.master
        self.run_footer.pack_configure(side="bottom")
        r = tk.Frame(g, bg=PANEL)
        r.pack(fill="x")
        self.btn_go = mkbtn(r, "▶  Lấy phụ đề", self.start, bg=ACCENT, padx=18, pady=6)
        self.btn_go.pack(side="left")
        self.btn_stop = mkbtn(r, "■ Dừng", self.stop, bg=RED, padx=12, pady=6)
        self.btn_stop.pack(side="left", padx=6)
        self.btn_stop.configure(state="disabled")
        mkbtn(r, "Mở thư mục video", self.open_dir, padx=10, pady=5, font=FONTS).pack(side="left", padx=(12, 0))
        mkbtn(r, "Mở báo cáo kiểm tra", self.open_report, padx=10, pady=5, font=FONTS).pack(side="left", padx=6)
        self.pb = ttk.Progressbar(g, style="Blue.Horizontal.TProgressbar", maximum=100)
        self.pb.pack(fill="x", pady=(8, 2))
        self.lb_status = lbl(g, "Sẵn sàng.", MUTED, FONT, anchor="w", justify="left", wraplength=520)
        self.lb_status.pack(fill="x")
        self._fit_wrap(g, self.lb_status)
        self.logbox = tk.Text(g, height=4, width=1, bg=INPUT, fg=MUTED, font=FONTS, relief="flat", wrap="word", highlightthickness=1, highlightbackground=BORDER, state="disabled")
        self.logbox.pack(fill="x", pady=(6, 0))

        self.options_scroll = VScroll(self, bg=BG)
        self.options_scroll.pack(fill="both", expand=True)
        top = self.options_scroll.body
        tk.Label(top, text=head, bg=BG, fg=TEXT, font=FONTH, anchor="w").pack(fill="x", padx=22, pady=(16, 2))
        self._hint(top, intro, indent=22, pady=(0, 6))
        body = tk.Frame(top, bg=BG)
        body.pack(fill="x", padx=22)
        left = tk.Frame(body, bg=BG)
        right = tk.Frame(body, bg=BG)
        left.pack(fill="x")
        right.pack(fill="x")
        self._wide = False

        def reflow(e):
            # At narrow widths stack the same widgets, so focus and current values are preserved.
            wide = e.width >= (1250 if not voice else 950)
            if self._wide == wide:
                return
            self._wide = wide
            left.pack_forget()
            right.pack_forget()
            if wide:
                left.pack(side="left", fill="both", expand=True, anchor="n")
                right.pack(side="left", fill="y", anchor="n", padx=(12, 0))
            else:
                left.pack(fill="x")
                right.pack(fill="x")

        body.bind("<Configure>", reflow, add="+")

        # ---- 1) video
        s = section(left, "1. Chọn video", fill="both", expand=True)
        r = tk.Frame(s, bg=PANEL)
        r.pack(fill="x")
        mkbtn(r, "＋ Thêm video…", self.add_videos, bg=ACCENT, padx=12, pady=4).pack(side="left")
        mkbtn(r, "Bỏ video đã chọn", self.remove_sel, padx=10, pady=4, font=FONTS).pack(side="left", padx=6)
        mkbtn(r, "Xóa hết", self.clear_all, padx=10, pady=4, font=FONTS).pack(side="left")
        tf = tk.Frame(s, bg=PANEL)
        tf.pack(fill="both", expand=True, pady=(6, 0))
        self.tree = ttk.Treeview(tf, columns=("status",), height=4, selectmode="extended")
        self.tree.heading("#0", text="Video")
        self.tree.heading("status", text="Trạng thái")
        self.tree.column("#0", width=200, minwidth=80, stretch=True)
        self.tree.column("status", width=160, minwidth=90, stretch=False)
        sb = ttk.Scrollbar(tf, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=sb.set)
        self.tree.pack(side="left", fill="both", expand=True)
        sb.pack(side="left", fill="y")
        self.tree.bind("<<TreeviewSelect>>", lambda e: self.on_select())
        self.lb_where = lbl(s, "SRT sẽ lưu tại: (chưa chọn video)", GREEN, FONTS, anchor="w", justify="left", wraplength=520)
        self.lb_where.pack(fill="x", pady=(6, 0))
        self._fit_wrap(s, self.lb_where)
        self.lb_soft = lbl(s, "", MUTED, FONTS, anchor="w", justify="left", wraplength=520)
        self.lb_soft.pack(fill="x", pady=(4, 0))
        self._fit_wrap(s, self.lb_soft)
        self.btn_soft = mkbtn(s, "Tách phụ đề có sẵn trong file (nhanh, chính xác 100%)", self.extract_soft, padx=10, pady=3, font=FONTS)

        # ---- 2) cach lay
        o = section(left, "2. Tùy chọn nhận dạng giọng nói" if voice else "2. Tùy chọn quét hardsub")
        self.v_mode = tk.StringVar(value=self.MODE)                    # co dinh theo trang (2 tab rieng)

        # -- tuy chon che do GIONG NOI
        fv = self.f_voice = tk.Frame(o, bg=PANEL)
        r = tk.Frame(fv, bg=PANEL)
        r.pack(fill="x", pady=(8, 0))
        rs = tk.Frame(r, bg=PANEL)
        rs.pack(fill="x")
        lbl(rs, "Máy chủ:", MUTED).pack(side="left")
        self.v_srv = tk.StringVar(value=dict(A.SERVERS).get(self.SERVER, A.SERVERS[0][1]))
        if self.CHOOSE:
            combo(rs, self.v_srv, [dict(A.SERVERS)[k] for k in self.CHOOSE], width=22).pack(side="left", padx=(6, 12))
        else:
            lbl(rs, dict(A.SERVERS).get(self.SERVER, ""), GREEN, FONTB).pack(side="left", padx=(6, 12))
        self.v_lang = tk.StringVar(value=dict(A.LANGS).get(c.get("language"), A.LANGS[0][1]))
        self.f_lang = tk.Frame(r, bg=PANEL)                           # phan ngon ngu doi theo may chu (CapCut: o chon; Jianying / Bijian: tu nhan)
        self.f_lang.pack(fill="x", pady=(4, 0))
        self.w_lang_lbl = lbl(self.f_lang, "Ngôn ngữ trong video:", MUTED)
        self.w_lang_cb = combo(self.f_lang, self.v_lang, [v for _, v in A.LANGS], width=20)
        self.w_lang_auto = lbl(self.f_lang, "", MUTED, FONTS)
        self._lang_row()
        if self.CHOOSE:
            self.v_srv.trace_add("write", lambda *a: self._on_server())
        self.v_clean = tk.BooleanVar(value=bool(c.get("clean", True)))
        self.v_fb = tk.BooleanVar(value=False)                        # moi tab 1 may chu: khong tu chuyen sang may chu kia
        self.v_gap = tk.BooleanVar(value=bool(c.get("gap", True)))
        self.v_deep = tk.BooleanVar(value=bool(c.get("deep", True)))
        self.v_deepl = tk.BooleanVar(value=bool(c.get("deep_long", False)))
        self.v_ocr = tk.BooleanVar(value=bool(c.get("ocr_check", True)))          # sau khi lay sub: OCR chu tren hinh o cac cho nghi sot (bo qua tieng dong, bu cho thieu)
        check(fv, "Làm sạch âm thanh trước khi gửi", self.v_clean).pack(anchor="w", pady=(6, 0))
        check(fv, "Quét cả video thêm lượt 2", self.v_deep).pack(anchor="w")
        check(fv, "Cho phép lượt 2 với video trên 1 giờ", self.v_deepl).pack(anchor="w", padx=(22, 0))
        check(fv, "Nghe lại chỗ có tiếng mà chưa có sub", self.v_gap).pack(anchor="w")
        check(fv, "Dùng OCR bù câu thiếu từ sub cứng", self.v_ocr).pack(anchor="w")
        self._hint(fv, "Lượt 2 chậm hơn. OCR chỉ hữu ích khi video có chữ phụ đề in sẵn.", indent=22)
        self.v_cookie = tk.BooleanVar(value=bool(c.get("bili_cookie_on", False)))      # mac dinh TAT (khoa moi «bili_cookie_on»: ban 2.5.95 mac dinh bat va hay gap loi het luot 1500809)
        self.v_bw = tk.StringVar(value=str(self._clamp_workers(c.get("bili_workers", 2))))
        self.lb_cookie = None
        if self.SERVER == "bilibili":                                 # cookie dang nhap Bilibili: dung chung tep cookie cua tab «Tai» (khong dan 2 noi)
            rw = tk.Frame(fv, bg=PANEL)
            rw.pack(fill="x", pady=(6, 0))
            lbl(rw, "Số đoạn gửi cùng lúc:", MUTED).pack(side="left")
            combo(rw, self.v_bw, [str(i) for i in range(1, A.BC_MAX_WORKERS + 1)], width=4).pack(side="left", padx=(6, 8))
            self._hint(fv, "Mặc định: 2 đoạn cùng lúc.")
            self._hint(fv, "Đoạn đã nhận dạng được lưu trên máy để chạy tiếp khi gián đoạn.")
            check(fv, "Dùng phiên Bilibili từ tab «Tải video»", self.v_cookie, command=self._cookie_hint).pack(anchor="w", pady=(2, 0))
            self.lb_cookie = lbl(fv, "", MUTED, FONTS, anchor="w", justify="left", wraplength=520)
            self.lb_cookie.pack(fill="x", padx=(22, 0))
            self._fit_wrap(fv, self.lb_cookie, 22)
            self._cookie_hint()
        self.lb_priv = lbl(fv, self._priv_text(), MUTED, FONTS, anchor="w", justify="left", wraplength=520)
        self.lb_priv.pack(fill="x", pady=(4, 0))
        self._fit_wrap(fv, self.lb_priv)

        # -- tuy chon che do OCR
        fo = self.f_ocr = tk.Frame(o, bg=PANEL)
        self.v_q = tk.StringVar(value=fps_label(clamp_fps(c.get("fps", 10.0))))
        r = tk.Frame(fo, bg=PANEL)
        r.pack(fill="x", pady=(8, 0))
        lbl(r, "Độ kỹ (khung/giây):", MUTED).pack(side="left")
        combo(r, self.v_q, [q[0] for q in QUALITY], state="normal", width=28).pack(side="left", padx=8, fill="x", expand=True)   # gõ số tùy ý hoặc chọn mức có sẵn
        self.lb_fps = lbl(fo, "", MUTED, FONTS, anchor="w", justify="left", wraplength=520)
        self.lb_fps.pack(fill="x", pady=(2, 0))
        self._fit_wrap(fo, self.lb_fps)
        self.v_q.trace_add("write", lambda *a: self._fps_hint())
        self._fps_hint()
        self.v_cov = tk.BooleanVar(value=bool(c.get("cov", True)))
        self.v_cjk = tk.BooleanVar(value=bool(c.get("only_cjk", False)))
        self.v_nooutline = tk.BooleanVar(value=bool(c.get("nooutline", False)))
        self.v_thorough = tk.BooleanVar(value=bool(c.get("thorough", False)))
        self.v_hw = tk.BooleanVar(value=bool(c.get("hw", False)))
        self.v_fill = tk.BooleanVar(value=bool(c.get("fill", False)))
        check(fo, "Đối chiếu tiếng thoại và quét lại", self.v_cov).pack(anchor="w", pady=(6, 0))
        check(fo, "Chỉ giữ dòng có chữ Hán", self.v_cjk).pack(anchor="w")
        check(fo, "Phụ đề không có viền đen", self.v_nooutline).pack(anchor="w")
        check(fo, "Đọc kỹ: OCR 3 khung mỗi dòng", self.v_thorough).pack(anchor="w")
        check(fo, "Thử giải mã bằng GPU", self.v_hw).pack(anchor="w")
        check(fo, "Bù câu thiếu vào bản sao SRT có sẵn", self.v_fill).pack(anchor="w", pady=(6, 0))
        self._hint(fo, "Cần SRT cạnh video; chỉ rà chỗ nghi sót. Bản OCR và báo cáo ở thư mục Nháp phụ đề AutoStudio; SRT gốc giữ nguyên.", indent=22)
        r = tk.Frame(fo, bg=PANEL)
        r.pack(fill="x", pady=(6, 0))
        self.btn_ocr = mkbtn(r, "🧪 Kiểm tra OCR trên máy này", self.test_ocr, padx=10, pady=3, font=FONTS)
        self.btn_ocr.pack(side="left")
        self._hint(fo, "Vẽ và đọc thử chữ Hán và Latin để kiểm tra bộ OCR.")
        self._mode_ui()

        self.v_gender = tk.BooleanVar(value=bool(c.get("gender", False)))
        check(o, "Gắn thẻ [Nam] / [Nữ] theo giọng gốc", self.v_gender).pack(anchor="w", pady=(8, 0))
        self._hint(o, "Dòng không chắc được ghi vào tệp «…nam-nu.txt» để kiểm tra.", indent=22)

        # ---- vung chu (ben phai)
        v = section(right, "Vùng chữ cần quét  (kéo chuột trên ảnh để chọn)", fill="y")
        self.cv = tk.Canvas(v, width=PREVIEW_W, height=int(PREVIEW_W * 9 / 16), bg="#0e0e10", highlightthickness=1, highlightbackground=BORDER, cursor="crosshair")
        self.cv.pack()
        self.cv.create_text(PREVIEW_W // 2, int(PREVIEW_W * 9 / 32), text="Chọn video để xem khung hình", fill=MUTED, font=FONT, tags="hint")
        self.cv.bind("<ButtonPress-1>", self.on_press)
        self.cv.bind("<B1-Motion>", self.on_drag)
        self.cv.bind("<ButtonRelease-1>", self.on_release)
        r = tk.Frame(v, bg=PANEL)
        r.pack(fill="x", pady=(6, 0))
        lbl(r, "Xem tại", MUTED, FONTS).pack(side="left")
        self.v_pos = tk.IntVar(value=int(c.get("pos", 40)))
        sc = tk.Scale(r, from_=3, to=97, orient="horizontal", variable=self.v_pos, showvalue=False, bg=PANEL, fg=TEXT, troughcolor=INPUT, highlightthickness=0, bd=0,
                      length=210, sliderrelief="flat", activebackground=ACCENT, command=lambda x: self.schedule_preview())
        sc.pack(side="left", padx=6)
        self.lb_pos = lbl(r, "40%", MUTED, FONTS)
        self.lb_pos.pack(side="left")
        r2 = tk.Frame(v, bg=PANEL)
        r2.pack(fill="x", pady=(6, 0))
        self.btn_auto = mkbtn(r2, "🔎 Tự dò vùng sub", self.auto_region, padx=10, pady=3, font=FONTS)
        self.btn_auto.pack(side="left")
        mkbtn(r2, "Về mặc định (đáy khung)", self.reset_region, padx=10, pady=3, font=FONTS).pack(side="left", padx=6)
        self.lb_region = lbl(v, "", MUTED, FONTS, anchor="w", justify="left", wraplength=PREVIEW_W)
        self.lb_region.pack(anchor="w", pady=(6, 0))
        lbl(v, "Quét vùng HẸP thì nhanh và ít chữ rác hơn; nhưng vùng phải trùm kín chỗ sub chạy (kể cả dòng 2).", MUTED, FONTS, wraplength=PREVIEW_W, justify="left").pack(anchor="w", pady=(4, 0))
        self.draw_region()
        self.box_region = v.master                                  # an khi o che do giong noi (chi OCR moi can vung chu)

        # ---- toc do video (cot phai, duoi vung chu)
        sp = section(right, "Tốc độ video  (tùy chọn — giảm hoặc tăng)", fill="x")
        self.box_speed = sp.master
        self.v_speed = tk.StringVar()
        self.v_spitch = tk.BooleanVar(value=bool(c.get("speed_pitch", False)))
        r = tk.Frame(sp, bg=PANEL)
        r.pack(fill="x")
        lbl(r, "Tốc độ", MUTED).pack(side="left")
        self.sp_speed = spin(r, self.v_speed, SV.SPEED_MIN, SV.SPEED_MAX, width=8, inc=0.1)          # o so co mui ten ↑↓ nhu bang CapCut
        self.sp_speed.configure(format="%.2f")
        self.v_speed.set(SV.plain(SV.clamp_speed(c.get("speed", 1.0))))            # dat gia tri SAU khi tao o (Tk lam tron gia tri ban dau theo buoc nhich: 1.25 -> 1.20)
        self.sp_speed.pack(side="left", padx=(8, 4), ipady=3)
        lbl(r, "×", MUTED).pack(side="left", padx=(0, 14))
        check(r, "Đổi cao độ", self.v_spitch).pack(side="left")
        self._hint(sp, "Tắt để giữ cao độ; bật để cao độ đổi theo tốc độ.")
        self.lb_speed = lbl(sp, "", MUTED, FONTS, anchor="w", justify="left", wraplength=PREVIEW_W)
        self.lb_speed.pack(fill="x", pady=(2, 0))
        self._fit_wrap(sp, self.lb_speed)
        self.v_slowexp = tk.BooleanVar(value=bool(c.get("slow_export", True)))
        check(sp, "Xuất video đã đổi tốc độ", self.v_slowexp).pack(anchor="w", pady=(6, 0))
        r = tk.Frame(sp, bg=PANEL)
        r.pack(fill="x", pady=(6, 0))
        lbl(r, "Khung/giây video xuất ra", MUTED).pack(anchor="w")
        self.v_sfps = tk.StringVar(value=SV.fps_choice(c.get("slow_fps", "orig")))
        combo(r, self.v_sfps, SV.FPS_CHOICES, width=30).pack(fill="x", pady=(3, 0))
        r = tk.Frame(sp, bg=PANEL)
        r.pack(fill="x", pady=(8, 0))
        self.btn_trial = mkbtn(r, "▶ Chạy thử tốc độ này", self.trial_speed, padx=14, pady=4, font=FONTS)
        self.btn_trial.pack(side="left")
        self.lb_trial = lbl(sp, "Cắt khoảng 15 giây ở giữa video, đổi đúng tốc độ / cao độ / fps đang chọn rồi mở bằng trình phát để nghe thử — chưa lấy sub, chưa xuất cả video.", MUTED, FONTS,
                            anchor="w", justify="left", wraplength=PREVIEW_W - 170)
        self.lb_trial.pack(fill="x", pady=(2, 0))
        self._fit_wrap(sp, self.lb_trial)
        self._hint(sp, "Giữ nguyên fps cần nén lại hình. Chế độ «Nhanh» không nén lại, fps đổi theo tốc độ.")
        self.v_speed.trace_add("write", lambda *a: self._speed_hint())
        self._speed_hint()

        self._mode_ui()
        self.poll()

    @staticmethod
    def _fit_wrap(parent, label, padding=0):
        def resize(event):
            label.configure(wraplength=max(1, event.width - padding - 4))
        parent.bind("<Configure>", resize, add="+")

    def _hint(self, parent, text, indent=0, pady=(2, 0)):
        label = lbl(parent, text, MUTED, FONTS, anchor="w", justify="left", wraplength=360)
        label.pack(fill="x", padx=(indent, 0), pady=pady)
        self._fit_wrap(parent, label, indent)

    def on_wheel(self, event):
        # Do not scroll the options when the wheel is over the pinned log.
        widget = getattr(event, "widget", None)
        while widget is not None and widget is not self.options_scroll:
            widget = getattr(widget, "master", None)
        if widget is self.options_scroll and not owns_wheel(self.options_scroll, event):
            self.options_scroll.on_wheel(event)

    # ------------------------------------------------------------------ trang thai chung
    @property
    def busy(self):
        return self._busy

    def _fps(self):
        """Số khung/giây trong ô «Độ kỹ» (đã kẹp vào khoảng cho phép); None nếu ô không có số."""
        v = parse_fps(self.v_q.get())
        return None if v is None else clamp_fps(v)

    def _fps_hint(self):
        raw = parse_fps(self.v_q.get())
        head = "Gõ số bất kỳ từ %g đến %g khung/giây, hoặc chọn mức có sẵn. " % (FPS_MIN, FPS_MAX)
        if raw is None:
            t = head + "Ô đang trống / chưa có số."
        else:
            v = clamp_fps(raw)
            t = head + ("(Số %g ngoài khoảng, sẽ dùng %g.) " % (raw, v) if abs(v - raw) > 1e-9 else "")
            if v > 10.5:
                t += "Quét %g khung/giây: kỹ hơn, chậm khoảng %.1f lần mức 10, bắt được cả chữ hiện rất ngắn." % (v, v / 10.0)
            elif v < 9.5:
                t += "Quét %g khung/giây: nhanh khoảng %.1f lần mức 10, dễ sót chữ hiện rất ngắn." % (v, 10.0 / v)
            else:
                t += "Quét %g khung/giây: mức khuyên dùng." % v
        try:
            self.lb_fps.config(text=t)
        except Exception:
            pass

    # ------------------------------------------------------------------ che do / toc do
    def _mode_ui(self):
        voice = self.MODE == "voice"
        show, hide = (self.f_voice, self.f_ocr) if voice else (self.f_ocr, self.f_voice)
        hide.pack_forget()
        show.pack(fill="x")
        br, bs = getattr(self, "box_region", None), getattr(self, "box_speed", None)
        if br is not None and bs is not None:
            br.pack_forget()
            if not voice:
                br.pack(fill="y", pady=(0, 8), before=bs)

    def _server_key(self):
        if self.CHOOSE:
            v = self.v_srv.get()
            return next((k for k in self.CHOOSE if dict(A.SERVERS).get(k) == v), self.CHOOSE[0])
        return self.SERVER or A.SERVERS[0][0]

    def _lang_row(self):
        """Phan ngon ngu cua hang «Máy chủ»: CapCut chon ngon ngu; Jianying / Bijian tu nhan."""
        for w in (self.w_lang_lbl, self.w_lang_cb, self.w_lang_auto):
            w.pack_forget()
        if self.SERVER == "capcut":
            self.w_lang_lbl.pack(side="left")
            self.w_lang_cb.pack(side="left", padx=6)
        else:
            self.w_lang_auto.configure(text="Bijian tự nhận ngôn ngữ (tiếng Trung / tiếng Anh)" if self.SERVER == "bilibili" else "Jianying tự nhận ngôn ngữ")
            self.w_lang_auto.pack(side="left")

    @staticmethod
    def _cookie_path():
        """Tep cookie cua tab «Tai video» (ytdl): cung mot tep, nen quet / nap cookie o tab do la tab nay dung duoc luon."""
        import tools
        return os.path.join(tools.DATA, "ytdl", "cookies.txt")

    def _fill_opts(self):
        """Che do «bu cau thieu» (chi tab quet OCR): doc SRT co san, chi quet quanh cac cho thieu (bao cao «kiem tra sub» + khoang trong SRT) thay vi quet het video. Tat doi toc do / the Nam-Nu / xuat video doi toc (khong lien quan)."""
        if self.MODE == "ocr" and self.v_fill.get():
            return {"fill_srt": True, "fill_win": True, "slow_export": False, "gender": False}
        return {}

    @staticmethod
    def _cache_dir():
        """Thu muc luu ket qua tung doan nhan dang giong noi (de chay lai thi lam tiep, xem asr_cloud.ChunkCache)."""
        return os.path.join(store.DATA, "asr_cache")

    @staticmethod
    def _clamp_workers(v):
        """So doan gui cung luc cho Bilibili: ep ve 1..BC_MAX_WORKERS; khong phai so -> 2."""
        try:
            return min(max(int(str(v).strip()), 1), A.BC_MAX_WORKERS)
        except (ValueError, TypeError):
            return 2

    def _bili_workers(self):
        try:
            return self._clamp_workers(self.v_bw.get())
        except tk.TclError:
            return 2

    def _cookie_opts(self):
        """Tuy chon gui cho engine: cookie Bilibili (chi tab Bilibili va khi o tick bat). Danh sach rong = chua co cookie -> chay khong dang nhap (nhat ky noi ro)."""
        if self.SERVER == "bilibili" and self.v_cookie.get():
            return {"bili_cookies": A.bili_cookie_pairs(self._cookie_path())[0]}
        return {}

    def _cookie_status(self):
        """-> (chu, mau) cho dong trang thai cookie Bilibili."""
        try:
            pairs, login = A.bili_cookie_pairs(self._cookie_path())
        except Exception:                                              # noqa
            pairs, login = [], False
        if not self.v_cookie.get():
            return "Đang tắt: lấy sub không đăng nhập.", MUTED
        if login:
            return ("✔ Có cookie đăng nhập Bilibili (%d cookie) — chỉ gửi tới máy chủ Bijian của Bilibili, không gửi đi đâu khác. Nên dùng tài khoản phụ." % len(pairs)), GREEN
        if pairs:
            return ("Có %d cookie Bilibili nhưng chưa đăng nhập (thiếu SESSDATA). Đăng nhập Bilibili trên trình duyệt rồi bấm «Quét cookie» ở tab Tải video." % len(pairs)), MUTED
        return "Chưa có cookie Bilibili: vào tab Tải video, đăng nhập Bilibili trên trình duyệt rồi bấm «Quét cookie» (hoặc dán cookie). Không có thì vẫn chạy, không đăng nhập.", MUTED

    def _cookie_hint(self):
        if self.lb_cookie is None:
            return
        txt, col = self._cookie_status()
        self.lb_cookie.configure(text=txt, fg=col)

    def _priv_text(self):
        return ("Âm thanh của video được gửi lên máy chủ của %s (%s): đừng dùng cho video bí mật. " % (self.COMPANY, self.SERVER_NAME) +
                ("CapCut dùng ngôn ngữ chọn ở trên. " if self.SERVER == "capcut" else ("Bijian tự nhận ngôn ngữ (tiếng Trung / Anh). " if self.SERVER == "bilibili" else "Jianying tự nhận ngôn ngữ. ")) +
                "Video dài được chia đoạn ~15 phút tự động; lượt 2 chia lại thành đoạn ~4 phút.")

    def _on_server(self):
        """Doi may chu o tab chung Jianying / CapCut: cap nhat ten may chu, o ngon ngu va loi nhac rieng tu."""
        k = self._server_key()
        if k == self.SERVER:
            return
        self.SERVER, self.SERVER_NAME = k, SRV_SHORT.get(k, k)
        self._lang_row()
        self.lb_priv.configure(text=self._priv_text())

    def _lang_key(self):
        v = self.v_lang.get()
        return next((k for k, lab in A.LANGS if lab == v), parse_lang(v))

    def _speed(self):
        """Tốc độ trong ô «Tốc độ» (đã kẹp 0.1–100); None nếu ô không có số."""
        return SV.parse_speed(self.v_speed.get(), None)

    def _speed_hint(self):
        raw = None
        m = re.search(r"\d+(?:[.,]\d+)?", str(self.v_speed.get() or ""))
        if m:
            raw = float(m.group(0).replace(",", "."))
        head = "Gõ số bất kỳ từ %g đến %g (nhỏ hơn 1 = CHẬM lại, lớn hơn 1 = NHANH lên), hoặc bấm ↑ ↓ trong ô. " % (SV.SPEED_MIN, SV.SPEED_MAX)
        if raw is None:
            t = head + "Ô đang trống / chưa có số."
        else:
            v = SV.clamp_speed(raw)
            t = head + ("(Số %g ngoài khoảng, sẽ dùng %g.) " % (raw, v) if abs(v - raw) > 1e-9 else "")
            if not SV.active(v):
                t += "Giữ nguyên tốc độ — SRT lấy theo video gốc."
            elif v < 1:
                t += "Video gốc nói nhanh? Giảm còn %s để giọng TTS đọc kịp. SRT được lưu theo tốc độ mới (mốc giờ khớp video đã đổi)." % SV.tag(v)
            else:
                t += "Tăng lên %s. SRT được lưu theo tốc độ mới (mốc giờ khớp video đã đổi)." % SV.tag(v)
        try:
            self.lb_speed.config(text=t)
        except Exception:
            pass
        self._refresh_where()

    def _where_text(self, it):
        t = "SRT sẽ lưu tại (cạnh video, tên trùng tên video gốc): %s" % VI.out_srt_path(it["path"])
        sp = self._speed()
        if sp is not None and SV.active(sp):
            t += "\nMốc giờ khớp video đã đổi tốc độ %s" % SV.tag(sp)
            if self.v_slowexp.get():
                t += "; video đó lưu thành: %s" % SV.out_paths(it["path"], sp)[0]
        return t

    def _refresh_where(self):
        try:
            it = self.cur_item()
            if it is not None:
                self.lb_where.configure(text=self._where_text(it))
        except Exception:
            pass

    def collect(self):
        fps = self._fps() or 10.0
        self.shell.cfg[self.CFG] = dict(region=list(self.region), fps=fps, cov=bool(self.v_cov.get()), only_cjk=bool(self.v_cjk.get()), nooutline=bool(self.v_nooutline.get()),
                                         thorough=bool(self.v_thorough.get()), hw=bool(self.v_hw.get()),
                                         pos=int(self.v_pos.get()), last_dir=self._last_dir, mode=self.MODE, server=self._server_key(), language=self._lang_key(), merged=True,
                                         clean=bool(self.v_clean.get()), fallback=False, gap=bool(self.v_gap.get()), deep=bool(self.v_deep.get()), deep_long=bool(self.v_deepl.get()), speed=self._speed() or 1.0,
                                         slow_export=bool(self.v_slowexp.get()), slow_fps=SV.parse_fps(self.v_sfps.get()), speed_pitch=bool(self.v_spitch.get()), asr_ok=bool(self._asr_ok),
                                         gender=bool(self.v_gender.get()), bili_cookie_on=bool(self.v_cookie.get()), bili_workers=self._bili_workers(), fill=bool(self.v_fill.get()), ocr_check=bool(self.v_ocr.get()))

    def can_close(self):
        if self._busy:
            if not messagebox.askyesno("SubVoice", "Đang lấy phụ đề. Thoát bây giờ? (video đang quét dở sẽ chưa có SRT)"):
                return False
            self.cancel.set()
        return True

    def shutdown(self):
        self.cancel.set()

    def on_show(self):
        self._cookie_hint()                                            # vua quet / nap cookie o tab Tai xong quay lai day: cap nhat dong trang thai
        if self.items and self._img is None:
            self.schedule_preview(0)

    # ------------------------------------------------------------------ danh sach video
    def add_videos(self):
        ps = filedialog.askopenfilenames(title="Chọn video cần lấy phụ đề", initialdir=self._last_dir or None, filetypes=VIDEO_TYPES)
        if not ps:
            return
        self._last_dir = os.path.dirname(ps[0])
        have = {os.path.abspath(i["path"]).lower() for i in self.items}
        first = None
        for p in ps:
            if os.path.abspath(p).lower() in have:
                continue
            iid = self.tree.insert("", "end", text=os.path.basename(p), values=("Chờ",))
            self.items.append(dict(path=p, iid=iid, info=None, status="Chờ"))
            first = first or iid
        if first and not self.tree.selection():
            self.tree.selection_set(first)
        self.on_select()

    def remove_sel(self):
        if self._busy:
            return
        sel = set(self.tree.selection())
        for it in list(self.items):
            if it["iid"] in sel:
                self.tree.delete(it["iid"])
                self.items.remove(it)
        self.on_select()

    def clear_all(self):
        if self._busy:
            return
        for it in self.items:
            self.tree.delete(it["iid"])
        self.items.clear()
        self.on_select()

    def cur_item(self):
        sel = self.tree.selection()
        for it in self.items:
            if sel and it["iid"] == sel[0]:
                return it
        return self.items[0] if self.items else None

    def on_select(self):
        it = self.cur_item()
        if it is None:
            self.lb_where.configure(text="SRT sẽ lưu tại: (chưa chọn video)")
            self.lb_soft.configure(text="")
            self.btn_soft.pack_forget()
            self.cv.delete("all")
            self._img = None
            self.cv.create_text(PREVIEW_W // 2, int(PREVIEW_W * 9 / 32), text="Chọn video để xem khung hình", fill=MUTED, font=FONT)
            return
        self.lb_where.configure(text=self._where_text(it))
        self.schedule_preview(150)

    def set_row(self, iid, text):
        try:
            self.tree.set(iid, "status", text)
        except tk.TclError:
            pass
        for it in self.items:
            if it["iid"] == iid:
                it["status"] = text

    # ------------------------------------------------------------------ xem khung hinh + chon vung
    def schedule_preview(self, delay=350):
        self.lb_pos.configure(text="%d%%" % self.v_pos.get())
        if self._pv_job is not None:
            try:
                self.after_cancel(self._pv_job)
            except Exception:
                pass
        self._pv_job = self.after(delay, self.load_preview)

    def load_preview(self):
        self._pv_job = None
        it = self.cur_item()
        if it is None:
            return
        self._pv_token += 1
        tok, pos, path = self._pv_token, self.v_pos.get() / 100.0, it["path"]

        def work():
            try:
                ff = fd.find_ffmpeg()
                if not ff:
                    self.q.put(("pv_err", tok, "Chưa có ffmpeg — bấm «Lấy phụ đề» để tải (chỉ 1 lần) hoặc đặt ffmpeg.exe cạnh chương trình."))
                    return
                info = it.get("info")
                if info is None:
                    info = VI.probe(path)
                    it["info"] = info
                t = max(0.0, info["duration"] * pos)
                r = subprocess.run([ff, "-v", "error", "-nostdin", "-ss", "%.2f" % t, "-i", path, "-frames:v", "1", "-vf", "scale=%d:-2" % PREVIEW_W, "-f", "image2pipe",
                                    "-vcodec", "png", "-"], capture_output=True, creationflags=fd.NOWIN, timeout=60)
                if r.returncode != 0 or not r.stdout:
                    raise RuntimeError(r.stderr.decode("utf-8", "ignore")[-200:] or "không đọc được khung hình")
                self.q.put(("pv", tok, r.stdout, info, path))
            except Exception as e:
                self.q.put(("pv_err", tok, "Không xem được khung hình: %s" % str(e)[:160]))
        threading.Thread(target=work, daemon=True).start()

    def show_preview(self, png, info):
        try:
            self._img = tk.PhotoImage(data=base64.b64encode(png))
        except tk.TclError:
            self._img = None
            return
        self.cv.configure(width=self._img.width(), height=self._img.height())
        self.cv.delete("all")
        self.cv.create_image(0, 0, anchor="nw", image=self._img, tags="img")
        self.draw_region()
        subs = [s for s in (info or {}).get("subs", [])]
        txt = [s for s in subs if not s["bitmap"]]
        if txt:
            self.lb_soft.configure(text="✔ File này có sẵn %d luồng phụ đề dạng chữ (%s) — tách ra là có SRT ngay, không cần quét." % (len(txt), ", ".join((s["lang"] or "?") + "/" + s["codec"] for s in txt)), fg=GREEN)
            self.btn_soft.pack(anchor="w", pady=(4, 0))
        else:
            extra = (" (có %d luồng phụ đề dạng ẢNH, không tách thành chữ được)" % len(subs)) if subs else ""
            self.lb_soft.configure(text="File này không có phụ đề mềm dạng chữ → bấm «Lấy phụ đề» bên dưới.%s" % extra, fg=MUTED)
            self.btn_soft.pack_forget()

    def draw_region(self):
        self.cv.delete("region")
        w, h = int(self.cv["width"]), int(self.cv["height"])
        x0, y0, x1, y1 = self.region
        X0, Y0, X1, Y1 = x0 * w, y0 * h, x1 * w, y1 * h
        for (a, b, c, d) in ((0, 0, w, Y0), (0, Y1, w, h), (0, Y0, X0, Y1), (X1, Y0, w, Y1)):         # lam toi phan ngoai vung
            if c - a > 0 and d - b > 0:
                self.cv.create_rectangle(a, b, c, d, fill="#000000", stipple="gray50", outline="", tags="region")
        self.cv.create_rectangle(X0 + 1, Y0 + 1, X1 - 1, Y1 - 1, outline=ACCENT, width=2, tags="region")
        self.lb_region.configure(text="Vùng quét: từ %d%% đến %d%% chiều cao, từ %d%% đến %d%% chiều ngang." % (round(y0 * 100), round(y1 * 100), round(x0 * 100), round(x1 * 100)))

    def on_press(self, e):
        self._drag = (e.x, e.y)

    def on_drag(self, e):
        if not self._drag:
            return
        self._apply(self._drag, (e.x, e.y))

    def on_release(self, e):
        if not self._drag:
            return
        if abs(e.x - self._drag[0]) > 8 and abs(e.y - self._drag[1]) > 6:
            self._apply(self._drag, (e.x, e.y))
        self._drag = None

    def _apply(self, a, b):
        w, h = max(1, int(self.cv["width"])), max(1, int(self.cv["height"]))
        x0, x1 = sorted((max(0, min(w, a[0])), max(0, min(w, b[0]))))
        y0, y1 = sorted((max(0, min(h, a[1])), max(0, min(h, b[1]))))
        if x1 - x0 < 20 or y1 - y0 < 12:
            return
        self.region = (round(x0 / w, 3), round(y0 / h, 3), round(x1 / w, 3), round(y1 / h, 3))
        self.draw_region()

    def reset_region(self):
        self.region = DEFAULT_REGION
        self.draw_region()

    def auto_region(self):
        it = self.cur_item()
        if it is None:
            messagebox.showinfo("SubVoice", "Hãy thêm video trước.")
            return
        if self._busy:
            return
        if not self.need_ffmpeg(lambda: self.auto_region()):
            return
        self._busy = True
        self.cancel.clear()
        self.btn_auto.configure(state="disabled")
        self.btn_go.configure(state="disabled")
        self.btn_stop.configure(state="normal")

        def work():
            try:
                from . import hardsub as H
                self.q.put(("status", "Đang dò vùng sub trên 24 khung hình…"))
                info = it.get("info") or H.probe(it["path"])
                it["info"] = info
                H.get_backend()
                reg, hits = H.autodetect_region(it["path"], info, 24, self.cancel.is_set, lambda p, t: self.q.put(("prog", p, t)))
                self.q.put(("region", reg, hits))
            except Exception as e:
                self.q.put(("region_err", e))
        threading.Thread(target=work, daemon=True).start()

    def test_ocr(self):
        if self._busy:
            return
        self.btn_ocr.configure(state="disabled")
        self.lb_status.configure(text="Đang thử nhận dạng chữ…", fg=TEXT)

        def work():
            try:
                from . import hardsub as H
                self.q.put(("ocr_test", H.ocr_selftest(), None))
            except Exception as e:
                self.q.put(("ocr_test", None, e))
        threading.Thread(target=work, daemon=True).start()

    # ------------------------------------------------------------------ ffmpeg (tai 1 lan)
    def need_ffmpeg(self, then):
        if fd.find_ffmpeg():
            return True
        if not messagebox.askyesno("Cần ffmpeg", "Để đọc video, SubVoice cần ffmpeg (~80 MB).\nChỉ tải 1 LẦN, lưu trong:\n%s\n(dùng chung với Auto Studio nếu đã có).\n\nTải bây giờ?" % fd.TOOLS):
            return False
        self._busy = True
        self.cancel.clear()
        self.btn_go.configure(state="disabled")
        self.btn_auto.configure(state="disabled")
        self.btn_stop.configure(state="normal")

        def work():
            try:
                fd.ensure_ffmpeg(lambda p, t: self.q.put(("prog", p, t)), self.cancel.is_set)
                self.q.put(("ffmpeg_ok", then))
            except Exception as e:
                self.q.put(("ffmpeg_err", e))
        threading.Thread(target=work, daemon=True).start()
        return False

    # ------------------------------------------------------------------ tach sub mem
    def extract_soft(self):
        it = self.cur_item()
        if it is None or not it.get("info"):
            return
        subs = [s for s in it["info"]["subs"] if not s["bitmap"]]
        if not subs:
            return
        if not fd.find_ffmpeg():
            messagebox.showinfo("SubVoice", "Chưa có ffmpeg — bấm «Lấy phụ đề» để tải 1 lần rồi thử lại.")
            return
        done, err = [], []
        sp = self._speed()
        for k, s in enumerate(subs):
            try:
                suffix = "" if len(subs) == 1 else (("." + s["lang"]) if s["lang"] and s["lang"] != "und" else ".%d" % (k + 1))
                dst = VI.extract_soft(it["path"], s, suffix=suffix)
                if sp is not None and SV.active(sp):                      # quy moc gio ve video da doi toc do
                    ents = srtio.load_srt(dst)
                    for e in ents:
                        e.pop("ts", None)
                        e["keep_lines"] = True
                    srtio.write_srt(SV.scale_entries(ents, sp), dst)
                done.append(dst)
            except Exception as e:
                err.append(str(e)[:200])
        if done and sp is not None and SV.active(sp):
            done.append("(mốc giờ đã quy về video tốc độ %s)" % SV.tag(sp))
            if self.v_slowexp.get():
                self._slow_async(it["path"], sp, bool(self.v_spitch.get()), SV.parse_fps(self.v_sfps.get()))
                done.append("(đang xuất video tốc độ %s ở nền — xem khung nhật ký bên dưới)" % SV.tag(sp))
        if done:
            self.set_row(it["iid"], "✓ Đã tách %d phụ đề có sẵn · đã lưu" % len(done))
            messagebox.showinfo("SubVoice", "Đã tách phụ đề có sẵn và lưu cạnh video:\n\n" + "\n".join(done) + ("\n\nLỗi: " + "; ".join(err) if err else ""))
        else:
            messagebox.showerror("SubVoice", "Không tách được:\n" + "\n".join(err))

    # ------------------------------------------------------------------ chay quet
    def start(self):
        if self._busy:
            return
        if not self.items:
            messagebox.showinfo("SubVoice", "Hãy thêm ít nhất 1 video.")
            return
        mode = self.MODE
        speed = self._speed()
        if speed is None:
            messagebox.showinfo("SubVoice", "Ô «Tốc độ» cần một con số, ví dụ 0.8 (chậm lại) hoặc 1.25 (nhanh lên). Để 1 là giữ nguyên.")
            return
        self.v_speed.set(SV.plain(speed))
        fps = 10.0
        if mode == "ocr":
            fps = self._fps()
            if fps is None:
                messagebox.showinfo("SubVoice", "Ô «Độ kỹ» cần một con số, ví dụ 10 hoặc 20 (khung/giây).")
                return
            self.v_q.set(fps_label(fps))
        elif not self._asr_ok:
            if not messagebox.askyesno("Gửi âm thanh lên máy chủ?", ("Tab này gửi ÂM THANH của video lên máy chủ của " + self.COMPANY + " (%s) để nhận dạng.\n\n"
                                       "• Đừng dùng cho video bí mật hoặc có thông tin riêng tư.\n• Đây là cách KHÔNG chính thức, có thể bị đổi hoặc chặn bất cứ lúc nào "
                                       "(khi đó dùng tab «Quét hardsub (OCR)»).\n\nĐồng ý gửi âm thanh?") % self.SERVER_NAME, parent=self.winfo_toplevel()):
                return
            self._asr_ok = True
        if not self.need_ffmpeg(self.start):
            return
        opts = dict(mode=mode, speed=speed, slow_export=bool(self.v_slowexp.get()), speed_pitch=bool(self.v_spitch.get()), speed_fps=SV.parse_fps(self.v_sfps.get()), gender=bool(self.v_gender.get()))
        if mode == "ocr":
            opts.update(region=self.region, fps=fps, coverage=bool(self.v_cov.get()), rescan=bool(self.v_cov.get()), only_cjk=bool(self.v_cjk.get()), outline=not self.v_nooutline.get(),
                        thorough=bool(self.v_thorough.get()), hw=bool(self.v_hw.get()))
            opts.update(self._fill_opts())
        else:
            opts.update(server=self._server_key(), language=self._lang_key(), clean=bool(self.v_clean.get()), fallback=False, gap_check=bool(self.v_gap.get()),
                        gap_retry=bool(self.v_gap.get()), deep=bool(self.v_deep.get()), deep_long=bool(self.v_deepl.get()))
            opts.update(self._cookie_opts())
            opts["ocr_check"] = bool(self.v_ocr.get())
            saved = (self.shell.cfg.get("extract") or {}).get("region")                 # vung chu da luu o tab Quet hardsub (chi dung khi tu do khong ra)
            if saved:
                opts["ocr_region"] = tuple(saved)
            opts["cache_dir"] = self._cache_dir()
            if self.SERVER == "bilibili":
                opts["workers"] = self._bili_workers()
        self._busy = True
        self.cancel.clear()
        self.results = []
        self.btn_go.configure(state="disabled")
        self.btn_auto.configure(state="disabled")
        self.btn_stop.configure(state="normal")
        self.pb.configure(value=0)
        self.logbox.configure(state="normal")
        self.logbox.delete("1.0", "end")
        self.logbox.configure(state="disabled")
        self.shell.set_dirty(False)
        try:
            self.collect()
            self.shell.save_cfg_now()
        except Exception:
            pass
        items = [dict(i) for i in self.items]
        threading.Thread(target=self.work, args=(items, opts), daemon=True).start()

    def stop(self):
        self.cancel.set()
        self.lb_status.configure(text="Đang dừng…", fg=ORANGE)

    def trial_speed(self):
        """Nut 'Chay thu': tao clip ngan o toc do dang chon va mo bang trinh phat mac dinh de nghe / xem truoc khi lay sub + xuat that."""
        it = self.cur_item()
        if it is None:
            messagebox.showinfo("SubVoice", "Thêm video vào danh sách trước (bấm vào video muốn chạy thử).")
            return
        sp = self._speed()
        if sp is None or not SV.active(sp):
            messagebox.showinfo("SubVoice", "Tốc độ đang là 1.0× (giữ nguyên). Gõ hoặc bấm ↑ ↓ chọn tốc độ khác 1.0 rồi chạy thử.")
            return
        sp = SV.clamp_speed(sp)
        pitch, fps = bool(self.v_spitch.get()), SV.parse_fps(self.v_sfps.get())
        self.btn_trial.configure(state="disabled")
        self.lb_trial.configure(text="Đang tạo bản chạy thử %s…" % SV.tag(sp), fg=TEXT)

        def run():
            try:
                path, st, ln = SV.sample_video(it["path"], sp, pitch=pitch, fps=fps)
                self.q.put(("trial", path, "Bản chạy thử %s: %d giây của video (từ %s) → %.0f giây. Đã mở bằng trình phát; ưng thì bấm Lấy phụ đề, chưa ưng thì đổi tốc độ rồi chạy thử lại." % (
                    SV.tag(sp), ln, A.fmt_t(st)[:8], ln / sp)))
            except Exception as e:                                  # noqa
                store.log("Chay thu toc do loi: " + traceback.format_exc())
                self.q.put(("trial_err", str(e)[:300]))
        threading.Thread(target=run, daemon=True).start()

    def _slow_async(self, path, speed, pitch=False, fps="orig"):
        """Xuat video doi toc do o luong rieng (cach nhanh: khong nen lai hinh khi GIAM toc). -> (thread, hop ket qua)."""
        box = {"path": "", "err": ""}

        def run():
            try:
                box["path"] = SV.slow_video(path, speed, log=lambda s: self.q.put(("log", s)), cancel=self.cancel.is_set, pitch=pitch, fps=fps)
            except store.Cancelled:
                box["err"] = "Đã dừng"
            except Exception as e:                                  # noqa
                store.log("Doi toc do loi: " + traceback.format_exc())
                box["err"] = str(e)[:200]
                self.q.put(("log", "LỖI đổi tốc độ video: %s" % e))
        th = threading.Thread(target=run, daemon=True)
        th.start()
        return th, box

    def work(self, items, opts):
        n = len(items)
        mode, speed = opts.get("mode", "ocr"), opts.get("speed", 1.0)
        try:
            if mode == "ocr":
                from . import hardsub as H
                H.get_backend()                                        # bao thieu OCR ngay tu dau
        except Exception as e:
            self.q.put(("fatal", e))
            return
        for k, it in enumerate(items):
            if self.cancel.is_set():
                break
            iid = it["iid"]
            self.q.put(("row", iid, "Đang nghe giọng nói…" if mode == "voice" else "Đang quét…"))
            base = 100.0 * k / n

            def prog(p, t, base=base):
                self.q.put(("prog", base + p / n, ("[%d/%d] " % (k + 1, n) if n > 1 else "") + t))
            sv = self._slow_async(it["path"], speed, bool(opts.get("speed_pitch")), opts.get("speed_fps", "orig")) if (SV.active(speed) and opts.get("slow_export")) else None      # xuat video doi toc do SONG SONG voi viec lay sub
            if mode == "ocr" and opts.get("fill_srt"):                      # bu cau thieu vao SRT co san: khong quet het video
                from . import hardfill as HF
                srt0 = VI.out_srt_path(it["path"])
                if not os.path.isfile(srt0):
                    self.q.put(("row", iid, "⚠ Chưa có SRT cạnh video: %s" % os.path.basename(srt0)))
                    self.q.put(("log", "Bỏ qua %s: chưa có %s (lấy sub bằng giọng nói trước, rồi bù)." % (os.path.basename(it["path"]), os.path.basename(srt0))))
                    self.results.append(dict(path=it["path"], error="chưa có SRT"))
                    continue
                try:
                    r = HF.fill_missing(it["path"], srt0, opts, log=lambda s: self.q.put(("log", s)), progress=prog, cancel=self.cancel.is_set)
                except store.Cancelled:
                    self.q.put(("row", iid, "Đã dừng"))
                    break
                except Exception as e:
                    store.log("Bu cau thieu loi: " + traceback.format_exc())
                    self.q.put(("row", iid, "Lỗi: %s" % str(e)[:80]))
                    self.q.put(("log", "LỖI %s: %s" % (os.path.basename(it["path"]), e)))
                    self.results.append(dict(path=it["path"], error=str(e)))
                    continue
                self.results.append(dict(path=it["path"], **r))
                self.q.put(("log", r["summary"]))
                self.q.put(("row", iid, "✓ Đã bù %d câu · %d chỗ cần kiểm tra · đã lưu «%s»" % (r["filled"], r["review"], os.path.basename(r["srt"]))))
                continue
            try:
                if mode == "voice":
                    r = A.transcribe_video(it["path"], opts, log=lambda s: self.q.put(("log", s)), progress=prog, cancel=self.cancel.is_set)
                else:
                    from . import hardsub as H
                    r = H.extract(it["path"], opts, log=lambda s: self.q.put(("log", s)), progress=prog, cancel=self.cancel.is_set)
            except store.Cancelled:
                self.q.put(("row", iid, "Đã dừng"))
                break
            except Exception as e:
                store.log("Lay sub loi: " + traceback.format_exc())
                self.q.put(("row", iid, "Lỗi: %s" % str(e)[:80]))
                self.q.put(("log", "LỖI %s: %s" % (os.path.basename(it["path"]), e)))
                self.results.append(dict(path=it["path"], error=str(e)))
                if isinstance(e, store.Fatal) and "ffmpeg" in str(e).lower():
                    break
                continue
            if opts.get("gender") and r.get("srt") and r.get("entries"):
                self.q.put(("status", "Đang đo giọng Nam/Nữ từng dòng…"))
                try:
                    r["gender"] = GD.tag_srt_file(r["srt"], it["path"], speed, fd.find_ffmpeg() or "", self.cancel.is_set, lambda s: self.q.put(("log", s)))
                except Exception as e:                             # SRT da luu xong tu truoc -> chi bao, khong lam hong ket qua
                    store.log("Gan the Nam/Nu loi: " + traceback.format_exc())
                    self.q.put(("log", "⚠ Không gắn được thẻ Nam/Nữ (%s). SRT vẫn đã lưu, chưa có thẻ." % str(e)[:100]))
            if sv is not None:
                self.q.put(("status", "Đang xuất video tốc độ %s…" % SV.tag(speed)))
                while sv[0].is_alive():
                    sv[0].join(0.3)
                    if self.cancel.is_set():
                        break
                r["slow_video"], r["slow_err"] = sv[1]["path"], sv[1]["err"]
            self.results.append(dict(path=it["path"], **r))
            extra = " · đã xuất video %s" % SV.tag(speed) if r.get("slow_video") else (" · ⚠ chưa xuất được video đổi tốc độ" if sv is not None else "")
            if r.get("gender"):
                g = r["gender"]
                extra += " · thẻ Nam/Nữ: %d/%d%s" % (g["nam"], g["nu"], (" (⚠ %d dòng cần nghe lại)" % (g["unsure"] + g["none"])) if (g["unsure"] + g["none"]) else "")
            if r["complete"]:
                self.q.put(("row", iid, "✓ Đã lấy đủ · %d dòng · đã lưu%s" % (r["entries"], extra)))
            elif r["entries"] == 0:
                self.q.put(("row", iid, "⚠ Không nhận ra câu nào — thử cách khác" if mode == "voice" else "⚠ Không thấy chữ nào — kiểm tra vùng quét"))
            elif not r.get("speech"):
                self.q.put(("row", iid, "✓ Đã lưu %d dòng · chưa đối chiếu tiếng thoại%s" % (r["entries"], extra)))
            else:
                self.q.put(("row", iid, "⚠ Đã lưu %d dòng · %d đoạn nghi sót%s" % (r["entries"], len(r["gaps_left"]), extra)))
        self.q.put(("done",))

    # ------------------------------------------------------------------ nhan tin tu luong nen
    def poll(self):
        try:
            for _ in range(200):
                m = self.q.get_nowait()
                k = m[0]
                if k == "log":
                    self.logbox.configure(state="normal")
                    self.logbox.insert("end", m[1] + "\n")
                    self.logbox.see("end")
                    self.logbox.configure(state="disabled")
                elif k == "prog":
                    self.pb.configure(value=max(0, min(100, m[1])))
                    self.lb_status.configure(text=m[2], fg=TEXT)
                elif k == "status":
                    self.lb_status.configure(text=m[1], fg=TEXT)
                elif k == "row":
                    self.set_row(m[1], m[2])
                elif k == "pv":
                    if m[1] == self._pv_token:
                        self.show_preview(m[2], m[3])
                elif k == "trial":
                    self.btn_trial.configure(state="normal")
                    self.lb_trial.configure(text=m[2], fg=GREEN)
                    open_path(m[1])
                elif k == "trial_err":
                    self.btn_trial.configure(state="normal")
                    self.lb_trial.configure(text="Không chạy thử được: %s" % m[1], fg=ORANGE)
                elif k == "pv_err":
                    if m[1] == self._pv_token:
                        self.lb_soft.configure(text=m[2], fg=ORANGE)
                elif k == "ffmpeg_ok":
                    self.finish_idle("Đã có ffmpeg.")
                    self.after(100, m[1])
                elif k == "ffmpeg_err":
                    self.finish_idle("")
                    if isinstance(m[1], Exception) and "dừng" in str(m[1]).lower():
                        self.lb_status.configure(text="Đã dừng tải ffmpeg (phần đã tải được giữ lại).", fg=ORANGE)
                    else:
                        messagebox.showerror("SubVoice", "Không tải được ffmpeg:\n%s" % m[1])
                elif k == "region":
                    self.finish_idle("")
                    if m[1]:
                        self.region = tuple(m[1])
                        self.draw_region()
                        self.lb_status.configure(text="Đã dò được vùng sub (thấy chữ lặp lại %d lần). Bạn có thể kéo chỉnh lại rồi bấm Lấy phụ đề." % m[2], fg=GREEN)
                    else:
                        self.lb_status.configure(text="Không dò được vùng sub (ít chữ trong video?). Hãy kéo chuột chọn vùng bằng tay.", fg=ORANGE)
                elif k == "region_err":
                    self.finish_idle("")
                    if "dừng" in str(m[1]).lower():
                        self.lb_status.configure(text="Đã dừng.", fg=ORANGE)
                    else:
                        messagebox.showerror("SubVoice", "Không dò được vùng sub:\n%s" % m[1])
                elif k == "ocr_test":
                    self.btn_ocr.configure(state="normal")
                    if m[2] is not None:
                        self.lb_status.configure(text="OCR không chạy được.", fg=RED)
                        messagebox.showerror("Kiểm tra OCR", str(m[2]))
                    else:
                        ok = all(r[1] for r in m[1])
                        self.lb_status.configure(text="OCR chạy tốt." if ok else "OCR đọc chưa đúng — xem chi tiết.", fg=GREEN if ok else ORANGE)
                        (messagebox.showinfo if ok else messagebox.showwarning)("Kiểm tra OCR", "\n".join("%s %s: %s" % ("✓" if r[1] else "✗", r[0], r[2]) for r in m[1]))
                elif k == "fatal":
                    self.finish_idle("")
                    messagebox.showerror("SubVoice", str(m[1]))
                elif k == "done":
                    self.on_done()
        except queue.Empty:
            pass
        except Exception:
            store.log("extract.poll loi: " + traceback.format_exc())
        self._poll_job = self.after(150, self.poll)

    def finish_idle(self, status):
        self._busy = False
        self.btn_go.configure(state="normal")
        self.btn_auto.configure(state="normal")
        self.btn_stop.configure(state="disabled")
        if status:
            self.lb_status.configure(text=status, fg=MUTED)

    def on_done(self):
        was_cancel = self.cancel.is_set()
        self.finish_idle("")
        self.pb.configure(value=100 if not was_cancel else self.pb["value"])
        ok = [r for r in self.results if not r.get("error")]
        full = [r for r in ok if r.get("complete")]
        part = [r for r in ok if not r.get("complete")]
        bad = [r for r in self.results if r.get("error")]
        if was_cancel:
            self.lb_status.configure(text="Đã dừng. Video quét dở chưa có SRT mới.", fg=ORANGE)
            return
        lines = []
        for r in full:
            lines.append("✓ Đã lấy đủ sub — %s  (%d dòng)\n   đã lưu: %s%s" % (os.path.basename(r["path"]), r["entries"], r["srt"], self._slow_line(r)))
        for r in part:
            lines.append("⚠ %s: %s%s" % (os.path.basename(r["path"]), r["summary"], self._slow_line(r)))
        for r in bad:
            lines.append("✗ %s: %s" % (os.path.basename(r["path"]), r["error"]))
        if not lines:
            return
        if full and not part and not bad:
            head = "Đã lấy đủ sub, đã lưu" + (" (%d video)" % len(full) if len(full) > 1 else "")
            self.lb_status.configure(text=head + ". SRT nằm cạnh video, tên trùng tên video.", fg=GREEN)
            kind = "info"
        else:
            self.lb_status.configure(text="Xong: %d đủ, %d còn nghi sót, %d lỗi. Xem báo cáo kiểm tra cạnh SRT." % (len(full), len(part), len(bad)), fg=ORANGE)
            kind = "warn" if (part or bad) else "info"
        txt = "\n\n".join(lines)
        if full and not part and not bad:
            txt = head + ".\n\n" + txt
        if part:
            txt += "\n\nBấm Mở báo cáo kiểm tra để xem các mốc giờ cần rà lại."
        try:
            if os.name == "nt":
                import winsound
                winsound.MessageBeep(winsound.MB_ICONASTERISK)
            else:
                self.bell()
        except Exception:
            pass
        raise_window(self.winfo_toplevel())
        (messagebox.showinfo if kind == "info" else messagebox.showwarning)("SubVoice — Lấy phụ đề", txt, parent=self.winfo_toplevel())

    @staticmethod
    def _slow_line(r):
        t = ""
        if SV.active(r.get("speed") or 1.0):
            t += "\n   mốc giờ SRT khớp video tốc độ %s" % SV.tag(r["speed"])
        if r.get("slow_video"):
            t += "\n   video đã đổi tốc độ: %s" % r["slow_video"]
        elif r.get("slow_err"):
            t += "\n   ⚠ chưa xuất được video đổi tốc độ: %s" % r["slow_err"]
        return t

    # ------------------------------------------------------------------ mo thu muc / bao cao
    def open_dir(self):
        it = self.cur_item()
        if it:
            open_path(os.path.dirname(os.path.abspath(it["path"])))

    def open_report(self):
        it = self.cur_item()
        if not it:
            return
        from . import drafts
        p = os.path.splitext(it["path"])[0] + ".kiểm tra sub.txt"
        p = next((r["report"] for r in reversed(self.results)
                  if r.get("path") == it["path"] and r.get("report") and os.path.isfile(r["report"])),
                 drafts.report_for_raw(os.path.splitext(it["path"])[0] + ".srt", p))
        if os.path.exists(p):
            open_path(p)
        else:
            messagebox.showinfo("SubVoice", "Chưa có báo cáo cho video này (chưa quét).")


class HardsubPage(ExtractPage):
    """Tab «Quét hardsub (OCR)»: chu in tren hinh, chay tren may."""
    key, title = "extract", "Quét hardsub (OCR)"
    MODE, CFG = "ocr", "extract"


class AsrPage(ExtractPage):
    """Tab «Lấy sub Jianying / CapCut»: MOT tab, o «Máy chủ» chon Jianying hay CapCut (khong tu chuyen sang may chu kia)."""
    key, title = "asr", "Lấy sub Jianying / CapCut"
    MODE, CFG = "voice", "asr"
    CHOOSE = ("jianying", "capcut")
    SERVER, SERVER_NAME = "jianying", "Jianying"


class AsrBilibiliPage(ExtractPage):
    """Tab «Lấy sub Bilibili»: nghe giong noi qua may chu Bijian (必剪) cua Bilibili. Giu cung tuy chon TOC DO nhu hai tab kia."""
    key, title = "asrbili", "Lấy sub Bilibili"
    MODE, CFG = "voice", "asrbili"
    SERVER, SERVER_NAME, COMPANY = "bilibili", "Bijian", "Bilibili"
