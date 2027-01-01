# -*- coding: utf-8 -*-
"""Tab «Trinh doc van ban» (truoc la «Ninh Don TTS») cua Auto Studio: doc van ban DAI (khong gioi han ky tu) bang 1 trong 3 NGUON GIONG:
     * Ninh Don · VieNeu (offline): giong nhan ban tu file mau (VieNeu-TTS), chay tren may, khong goi dich vu nao;
     * Microsoft online: giong Microsoft Edge (thu vien edge-tts, mien phi, can Internet - van ban di qua may chu Microsoft);
     * Azure TTS V1: Azure Speech (can key Azure, van ban di qua Azure).   -> ninhdon/online.py
 - Thu vien AI (VieNeu-TTS, torch...) qua nang de dong goi vao exe -> chay o TIEN TRINH RIENG bang Python cua moi truong .venv; cai dat 1 lan ngay trong tab (nut 'Cai dat').
   Da co san moi truong cua Local TTS ban rieng (thu muc NinhDon_LocalTTS\\.venv)? Bam 'Dung moi truong co san...' de dung lai, khong cai them.
 - Model chi duoc tai khi can (bam doc / bam 'Tai model'); 'Giai phong RAM' de nha model khi khong dung nua.
 - ffmpeg (MP3, chinh toc do): dung chung 1 ban cua Auto Studio.
 - Du lieu: ~/AutoStudioData/ninhdon  (settings.json, voices.json, ref/ = giong mau, .venv/ = moi truong)."""
import json, os, queue, re, shutil, subprocess, tempfile, threading, time, wave
import osx
import tkinter as tk
from tkinter import ttk, filedialog, messagebox, simpledialog

import appinfo, tools, tabs
import theme as T
from theme import Btn, Switch, Seg, Slider, Bar, VScroll, card, entry as t_entry, textbox

from . import clonevoice as CV, dlprogress as DL, engine as E, fastread as F, online as O, langs as L, rounded as R
from .plan import ENGINES, SOURCES, SRC_VIENEU, SRC_MS, SRC_AZ, DEFAULT_VOICES, BAD_FN, build_plan, first_sentence_name, unique_base, fmt_t

KEY = "ninhdon"                                       # khoa tab / thu muc du lieu / giay phep: GIU NGUYEN du da doi ten hien thi
TITLE = "Trình đọc văn bản"
STALE_REF = ("adam.wav", "tung_dang.wav")            # giong mau cu da bo o 2.5.1
BG, PANEL, INPUT, BORDER = T.BG, T.PANEL, T.INPUT, T.BORDER
TEXT, MUTED, GREEN, ORANGE, RED = T.TEXT, T.MUTED, T.GREEN, T.ORANGE, T.RED
HERE = os.path.dirname(os.path.abspath(__file__))


def data_dir():
    return tabs.data_dir(KEY)


def prepare(app):
    """Chep giong mau co san (ninhdon/ref/*.wav) sang thu muc du lieu o lan dau (tien trinh dong co doc tep o do)."""
    dst = os.path.join(data_dir(), "ref")
    os.makedirs(dst, exist_ok=True)
    src = os.path.join(HERE, "ref")
    if os.path.isdir(src):
        for n in os.listdir(src):
            d = os.path.join(dst, n)
            if n.lower().endswith(".wav") and not os.path.exists(d):
                try:
                    shutil.copyfile(os.path.join(src, n), d)
                except OSError:
                    pass
    # Adam / Tung Dang khong con la giong co san: don ban sao cu trong thu muc du lieu, TRU khi nguoi dung tu them giong dung ten tep do (nam trong voices.json)
    try:
        with open(os.path.join(data_dir(), "voices.json"), "r", encoding="utf-8") as fh:
            mine = {os.path.basename(str(v)).lower() for v in (json.load(fh) or {}).values()}
    except Exception:
        mine = set()
    for n in STALE_REF:
        f = os.path.join(dst, n)
        if n not in mine and os.path.isfile(f):
            try:
                os.remove(f)
            except OSError:
                pass


class Page(tk.Frame):
    def __init__(self, parent, app):
        super().__init__(parent, bg=BG)
        self.app = app
        self.dir = data_dir()
        self.q, self.errq, self.stop_ev = queue.Queue(), queue.Queue(), threading.Event()
        self.busy = self.loading = self.installing = self.netbusy = False
        self.py, self.installed, self.checked, self.preview_mode = "", False, False, False
        self.card = ("", "")                               # card do hoa cua may: ("cuda" | "dml" | "", ten)
        self.vmap, self._last_progress = {}, ""
        self.dl, self.phase, self.phase_t, self.dl_t, self.dl_wait, self.tick = DL.Reader(), "", 0.0, 0.0, 2.5, 0      # tien do tai / cai
        self.cfg = {"source": SRC_VIENEU, "engine": ENGINES[0], "int8": False, "voice": "★ Ninh Đôn", "ms_voice": O.ms_label(O.MS_DEFAULT), "az_voice": "", "ms_lang": "", "az_lang": "",
                    "az_key": "", "az_region": "southeastasia", "sgap": "0.35", "gap": "0.8", "comma": "0.15", "speed": 100, "mp3": True, "auto": True, "name": "", "py": "",
                    "folder": os.path.join(os.path.expanduser("~"), "Documents", appinfo.NAME, "NinhDonTTS")}
        self.voices = {}                                   # giong nguoi dung them: ten -> ten tep trong ref/ (hoac duong dan tuyet doi)
        self.az_voices = []                                # giong cua tai khoan Azure da kiem tra: [[ShortName, nhan, m/f, locale]]
        for f, tgt in ((self.p("settings.json"), self.cfg), (self.p("voices.json"), self.voices)):
            try:
                with open(f, "r", encoding="utf-8") as fh:
                    d = json.load(fh)
                if isinstance(d, dict):
                    tgt.update(d)
            except Exception:
                pass
        try:
            with open(self.p("azure_voices.json"), "r", encoding="utf-8") as fh:
                d = json.load(fh)
            if isinstance(d, list):
                self.az_voices = [r for r in d if isinstance(r, list) and len(r) >= 2]
        except Exception:
            pass
        self.ms_live = []                                  # giong Microsoft tai tu may chu ([[ShortName, m/f]]) bang nut «Lam moi danh sach giong»; rong = dung danh sach san co
        try:
            with open(self.p("ms_voices.json"), "r", encoding="utf-8") as fh:
                d = json.load(fh)
            if isinstance(d, list):
                self.ms_live = [r for r in d if isinstance(r, list) and len(r) >= 2 and isinstance(r[0], str)]
        except Exception:
            pass
        self.presets_cache = []                            # giong co san cua VieNeu [[nhan, ID]] lan tai model gan nhat: hien ngay khi mo ung dung, khong can tai model truoc
        self._auto_fetch_tried = False
        try:
            with open(self.p("vieneu_presets.json"), "r", encoding="utf-8") as fh:
                d = json.load(fh)
            if isinstance(d, list):
                self.presets_cache = [list(r[:2]) for r in d if isinstance(r, list) and len(r) >= 2 and r[0] and r[1]]
        except Exception:
            pass
        if self.cfg.get("source") not in dict(SOURCES):
            self.cfg["source"] = SRC_VIENEU
        self.cur_src = self.cfg["source"]
        self.sel = {SRC_VIENEU: self.cfg.get("voice", ""), SRC_MS: self.cfg.get("ms_voice", ""), SRC_AZ: self.cfg.get("az_voice", "")}   # nhan giong da chon cua tung nguon
        self.sel_lang = {SRC_MS: self.cfg.get("ms_lang", ""), SRC_AZ: self.cfg.get("az_lang", "")}                                    # nhom ngon ngu dang chon (khoa trong langs)
        self.lang_voice = {}                               # (nguon, ngon ngu) -> nhan giong da chon lan gan nhat trong ngon ngu do
        self.lang_map = {}                                 # ten ngon ngu hien thi -> khoa nhom
        self.lang_ok = set()                               # (nguon, giong, chu viet) nguoi dung da chon «van doc» khi tool nhac sai ngon ngu: khong hoi lai
        self.eng = E.Engine(on_stderr=self.errq.put)
        self.build()
        self.apply_source()
        self.update_engine_ui()
        self.after(150, self.pump)

    def p(self, *a):
        return os.path.join(self.dir, *a)

    @property
    def source(self):
        return self.src.get() if hasattr(self, "src") else self.cfg.get("source", SRC_VIENEU)

    # ------------------------------------------------------------ giao dien
    def build(self):
        R.setup_styles(self)
        foot = tk.Frame(self, bg=BG)
        foot.pack(side="bottom", fill="x", padx=22, pady=(4, 12))
        pr = tk.Frame(foot, bg=BG)
        pr.pack(fill="x")
        self.pb = Bar(pr, height=8)
        self.pb.pack(side="left", fill="x", expand=True, pady=6)
        self.btn_stop = R.RBtn(pr, "■  Dừng", self.stop, kind="stop", pady=4, padx=16)               # chi hien khi dang chay
        self.status = tk.Label(foot, text="Sẵn sàng", bg=BG, fg=MUTED, font=T.FONT, anchor="w", justify="left", wraplength=1000)
        self.status.pack(fill="x", pady=(2, 6))
        lw = R.RText(foot, height=4, font=(osx.MONO, 9), fg=MUTED, state="disabled", radius=12)
        lw.pack(fill="x")
        self.logbox = lw.text

        self.vs = VScroll(self)
        self.vs.pack(fill="both", expand=True)
        body = self.vs.body
        h = tk.Frame(body, bg=BG)
        h.pack(fill="x", padx=26, pady=(20, 8))
        tk.Label(h, text=TITLE, bg=BG, fg=TEXT, font=(osx.UI, 22, "bold")).pack(anchor="w")
        tk.Label(h, text="Đọc văn bản dài thành giọng nói: giọng Ninh Đôn chạy ngay trên máy, hoặc giọng Microsoft / Azure với hàng chục ngôn ngữ (Việt, Anh, Trung, Nhật, Hàn…).",
                 bg=BG, fg=MUTED, font=T.FONT, wraplength=980, justify="left").pack(anchor="w", pady=(2, 0))

        # ---- 1. nguon giong
        c = R.rcard(body, 1, "Nguồn giọng", "chọn một cách đọc")
        self.src = tk.StringVar(value=self.cfg["source"])
        R.RSeg(c, SOURCES, self.src).pack(anchor="w")
        self.src_hint = tk.Label(c, text="", bg=PANEL, fg=MUTED, font=T.FONTS, anchor="w", justify="left", wraplength=900)
        self.src_hint.pack(fill="x", pady=(10, 0))

        # -- Ninh Don · VieNeu (offline): dong co giong
        self.pn_vie = tk.Frame(c, bg=PANEL)
        r = tk.Frame(self.pn_vie, bg=PANEL)
        r.pack(fill="x")
        self.eng_state = tk.Label(r, text="", bg=PANEL, fg=ORANGE, font=T.FONTB, anchor="w", justify="left", wraplength=560)
        self.eng_state.pack(side="left", fill="x", expand=True)
        self.b_unload = R.RBtn(r, "⏏ Giải phóng RAM", self.unload, kind="soft")
        self.b_unload.pack(side="right")
        self.b_load = R.RBtn(r, "⚡ Tải model", self.load_clicked, kind="soft")
        self.b_load.pack(side="right", padx=8)
        self.b_setup = R.RBtn(r, "⬇ Cài đặt (1 lần)", self.start_setup, kind="primary")
        self.b_setup.pack(side="right")
        r2 = tk.Frame(self.pn_vie, bg=PANEL)
        r2.pack(fill="x", pady=(10, 0))
        self.b_env = R.RBtn(r2, "📁 Dùng môi trường có sẵn…", self.pick_env, kind="soft", pady=4, font=T.FONT)
        self.b_env.pack(side="left")
        self.lbl_env = tk.Label(r2, text="", bg=PANEL, fg=MUTED, font=T.FONTS, anchor="w", justify="left", wraplength=640)
        self.lbl_env.pack(side="left", padx=12)

        # -- Microsoft online
        self.pn_ms = tk.Frame(c, bg=PANEL)
        r = tk.Frame(self.pn_ms, bg=PANEL)
        r.pack(fill="x")
        self.ms_state = tk.Label(r, text="", bg=PANEL, fg=MUTED, font=T.FONTB, anchor="w", justify="left", wraplength=560)
        self.ms_state.pack(side="left", fill="x", expand=True)
        self.b_msupd = R.RBtn(r, "⟳ Cập nhật edge-tts", self.ms_update, kind="soft")
        self.b_msupd.pack(side="right")
        self.b_mstest = R.RBtn(r, "🔬 Thử nhanh Microsoft", self.ms_test, kind="soft")
        self.b_mstest.pack(side="right", padx=8)
        r = tk.Frame(self.pn_ms, bg=PANEL)
        r.pack(fill="x", pady=(10, 0))
        self.b_msvoices = R.RBtn(r, "🌐 Làm mới danh sách giọng", self.ms_voices_refresh, kind="soft")
        self.b_msvoices.pack(side="left")
        self.ms_cat = tk.Label(r, text="", bg=PANEL, fg=MUTED, font=T.FONTS, anchor="w", justify="left", wraplength=640)
        self.ms_cat.pack(side="left", padx=12)

        # -- Azure TTS V1
        self.pn_az = tk.Frame(c, bg=PANEL)
        r = tk.Frame(self.pn_az, bg=PANEL)
        r.pack(fill="x")
        tk.Label(r, text="Key Azure Speech", bg=PANEL, fg=TEXT, font=T.FONT).pack(side="left")
        self.az_key_v = tk.StringVar()
        self.ent_azkey = R.REntry(r, self.az_key_v, 34, show="•")
        self.ent_azkey.pack(side="left", padx=(8, 16))
        tk.Label(r, text="Vùng", bg=PANEL, fg=TEXT, font=T.FONT).pack(side="left")
        self.az_region_v = tk.StringVar(value=str(self.cfg.get("az_region") or "southeastasia"))
        R.REntry(r, self.az_region_v, 16).pack(side="left", padx=8)
        r = tk.Frame(self.pn_az, bg=PANEL)
        r.pack(fill="x", pady=(10, 0))
        self.b_aztest = R.RBtn(r, "✔ Kiểm tra & lưu", self.az_test, kind="primary")
        self.b_aztest.pack(side="left")
        self.b_azclear = R.RBtn(r, "✖ Xóa key", self.az_clear, kind="soft")
        self.b_azclear.pack(side="left", padx=8)
        self.az_state = tk.Label(r, text="", bg=PANEL, fg=MUTED, font=T.FONTS, anchor="w", justify="left", wraplength=560)
        self.az_state.pack(side="left", padx=8)
        tk.Label(self.pn_az, text="Cần tài nguyên «Speech» trên Azure (gói F0 miễn phí khoảng 0,5 triệu ký tự/tháng). Để trống ô key = giữ key đã lưu. Key chỉ lưu trên máy này (settings.json của tab), "
                                  "không gửi đi đâu ngoài Azure.", bg=PANEL, fg=MUTED, font=T.FONTS, anchor="w", justify="left", wraplength=900).pack(fill="x", pady=(8, 0))

        # ---- 2. van ban
        c = R.rcard(body, 2, "Văn bản", "xuống dòng = sang đoạn mới")
        bar = tk.Frame(c, bg=PANEL)
        bar.pack(fill="x")
        tk.Label(bar, text="Dán hoặc mở tệp .txt (không giới hạn độ dài)", bg=PANEL, fg=MUTED, font=T.FONTS).pack(side="left")
        self.cnt = tk.Label(bar, text="0 ký tự", bg=PANEL, fg=MUTED, font=T.FONTS)
        self.cnt.pack(side="right", padx=(10, 0))
        R.RBtn(bar, "Xóa", lambda: self.txt.delete("1.0", "end"), kind="soft", pady=2, padx=14, font=T.FONTS).pack(side="right", padx=6)
        R.RBtn(bar, "📂 Mở .txt", self.open_txt, kind="soft", pady=2, padx=14, font=T.FONTS).pack(side="right")
        tb = tk.Frame(c, bg=PANEL)
        tb.pack(fill="x", pady=(10, 0))
        self.tb = tb
        tk.Label(tb, text="Chèn:", bg=PANEL, fg=MUTED, font=T.FONTS).pack(side="left", padx=(0, 6))
        for s in ("0.5", "1", "2"):
            R.RBtn(tb, "⏸ nghỉ %ss" % s, lambda s=s: self.txt.insert("insert", " [nghỉ %ss] " % s), kind="soft", pady=2, padx=12, font=(osx.UI, 9, "bold")).pack(side="left", padx=3)
        self.emo_btns = []                                  # the cam xuc chi VieNeu hieu; Microsoft / Azure se doc thanh tieng -> an di
        for t in ("[cười]", "[thở dài]", "[hắng giọng]"):
            b = R.RBtn(tb, t, lambda t=t: self.txt.insert("insert", t + " "), kind="violet", pady=2, padx=12, font=(osx.UI, 9, "bold"))
            b.pack(side="left", padx=3)
            self.emo_btns.append(b)
        tw = R.RText(c, height=12, wrap="word", undo=True, font=(osx.UI, 11))
        tw.pack(fill="x", pady=(10, 0))
        self.txt = tw.text
        self.txt.bind("<<Modified>>", self.on_mod)

        # ---- 3. giong + model
        c = R.rcard(body, 3, "Giọng & model")
        r = tk.Frame(c, bg=PANEL)
        r.pack(fill="x")
        self.lang_box = tk.Frame(r, bg=PANEL)             # chi Microsoft / Azure: loc giong theo ngon ngu (Viet, Anh, Trung, Nhat, Han, Thai...)
        tk.Label(self.lang_box, text="Ngôn ngữ", bg=PANEL, fg=MUTED, font=T.FONTS).pack(anchor="w", pady=(0, 4))
        self.lang = tk.StringVar()
        self.lcombo = R.RCombo(self.lang_box, self.lang, width=36)
        self.lcombo.pack(anchor="w")
        self.lcombo.bind("<<ComboboxSelected>>", lambda e: self.lang_changed())
        self.voice_box = tk.Frame(r, bg=PANEL)
        self.voice_box.pack(side="left")
        tk.Label(self.voice_box, text="Giọng", bg=PANEL, fg=MUTED, font=T.FONTS).pack(anchor="w", pady=(0, 4))
        self.voice = tk.StringVar()
        self.vcombo = R.RCombo(self.voice_box, self.voice, width=34)
        self.vcombo.pack(anchor="w")
        self.b_addwav = R.RBtn(r, "＋ Thêm giọng clone", self.add_voice_file, kind="soft")
        self.b_addwav.pack(side="left", padx=(12, 0), anchor="s")
        self.b_renvoice = R.RBtn(r, "✎ Đổi tên", self.rename_voice, kind="soft")          # chi hien khi chon giong clone cua ban (★)
        self.b_delvoice = R.RBtn(r, "🗑 Xóa giọng", self.delete_voice, kind="soft")
        self.b_preview = R.RBtn(r, "▶ Nghe thử", lambda: self.start(True), kind="soft")
        self.b_preview.pack(side="left", padx=(10, 0), anchor="s")
        self.voice.trace_add("write", lambda *a: self.voice_changed())
        self.pn_model = tk.Frame(c, bg=PANEL)             # model + int8: chi VieNeu
        r = tk.Frame(self.pn_model, bg=PANEL)
        r.pack(fill="x")
        tk.Label(r, text="Model", bg=PANEL, fg=TEXT, font=T.FONT).pack(side="left")
        self.eng_v = tk.StringVar(value=self.cfg["engine"] if self.cfg["engine"] in ENGINES else ENGINES[0])
        R.RCombo(r, self.eng_v, values=ENGINES, width=44).pack(side="left", padx=10)
        self.int8 = tk.BooleanVar(value=bool(self.cfg["int8"]))
        Switch(r, "int8 (nhanh ~1.6×, cần CPU có VNNI)", self.int8).pack(side="left", padx=6)
        tk.Label(self.pn_model, text="Đổi model / int8 sẽ có tác dụng ở lần đọc kế tiếp (tool tự tải lại model).", bg=PANEL, fg=MUTED, font=T.FONTS).pack(anchor="w", pady=(8, 0))
        r = tk.Frame(self.pn_model, bg=PANEL)
        r.pack(fill="x", pady=(8, 0))
        self.b_gpu = R.RBtn(r, "⚡ Dùng card đồ họa", self.gpu_clicked, kind="soft", pady=4, font=T.FONT)
        self.b_gpu.pack(side="left")
        self.lbl_gpu = tk.Label(r, text="", bg=PANEL, fg=MUTED, font=T.FONTS, anchor="w", justify="left", wraplength=640)
        self.lbl_gpu.pack(side="left", padx=12)

        # ---- 4. doc + luu
        c = R.rcard(body, 4, "Đọc & lưu")
        r = tk.Frame(c, bg=PANEL)
        r.pack(fill="x")
        tk.Label(r, text="Nghỉ sau mỗi câu (s)", bg=PANEL, fg=TEXT, font=T.FONT).pack(side="left")
        self.sgap = tk.StringVar(value=str(self.cfg["sgap"]))
        R.REntry(r, self.sgap, 5).pack(side="left", padx=(8, 18))
        tk.Label(r, text="Nghỉ khi xuống dòng (s)", bg=PANEL, fg=TEXT, font=T.FONT).pack(side="left")
        self.gap = tk.StringVar(value=str(self.cfg["gap"]))
        R.REntry(r, self.gap, 5).pack(side="left", padx=(8, 18))
        tk.Label(r, text="Nghỉ nhẹ ở dấu phẩy (s)", bg=PANEL, fg=TEXT, font=T.FONT).pack(side="left")
        self.comma = tk.StringVar(value=str(self.cfg["comma"]))
        R.REntry(r, self.comma, 5).pack(side="left", padx=8)
        self.mp3 = tk.BooleanVar(value=bool(self.cfg["mp3"]))
        Switch(r, "Xuất MP3", self.mp3).pack(side="right")
        r = tk.Frame(c, bg=PANEL)
        r.pack(fill="x", pady=(14, 0))
        tk.Label(r, text="Tốc độ", bg=PANEL, fg=TEXT, font=T.FONT, width=9, anchor="w").pack(side="left")
        self.speed = tk.DoubleVar(value=float(self.cfg["speed"]))
        Slider(r, self.speed, 70, 140, step=1, width=320, fmt="%d%%").pack(side="left", padx=(0, 12))
        tk.Label(r, text="đổi bằng ffmpeg sau khi đọc; 100% = nguyên bản", bg=PANEL, fg=MUTED, font=T.FONTS).pack(side="left")
        r = tk.Frame(c, bg=PANEL)
        r.pack(fill="x", pady=(8, 0))
        tk.Label(r, text="Âm lượng", bg=PANEL, fg=TEXT, font=T.FONT, width=9, anchor="w").pack(side="left")
        try:
            vol0 = max(20.0, min(200.0, float(self.cfg.get("volume", 100))))
        except (TypeError, ValueError):
            vol0 = 100.0
        self.vol = tk.DoubleVar(value=vol0)
        Slider(r, self.vol, 20, 200, step=5, width=320, fmt="%d%%").pack(side="left", padx=(0, 12))
        tk.Label(r, text="100% = nguyên bản; trên 100% to hơn (tự chống vỡ tiếng), dưới 100% nhỏ đi", bg=PANEL, fg=MUTED, font=T.FONTS).pack(side="left")
        r = tk.Frame(c, bg=PANEL)
        r.pack(fill="x", pady=(14, 0))
        tk.Label(r, text="Lưu vào", bg=PANEL, fg=TEXT, font=T.FONT).pack(side="left")
        self.folder = tk.StringVar(value=self.cfg["folder"])
        R.REntry(r, self.folder).pack(side="left", fill="x", expand=True, padx=8)
        R.RBtn(r, "📁", self.pick_folder, kind="soft", padx=12).pack(side="left")
        tk.Label(r, text="Tiền tố", bg=PANEL, fg=TEXT, font=T.FONT).pack(side="left", padx=(14, 0))
        self.name = tk.StringVar(value=self.cfg["name"])
        R.REntry(r, self.name, 12).pack(side="left", padx=8)
        self.autoname = tk.BooleanVar(value=bool(self.cfg["auto"]))
        Switch(r, "Lấy câu đầu bài làm tên", self.autoname).pack(side="left")

        act = tk.Frame(body, bg=BG)
        act.pack(fill="x", padx=22, pady=(6, 18))
        self.go = R.RBtn(act, "▶  Chuyển thành giọng nói", lambda: self.start(False), kind="primary", padx=30, pady=11)
        self.go.pack(side="left")
        R.RBtn(act, "📂 Mở thư mục", self.open_folder, kind="soft", padx=20, pady=11).pack(side="left", padx=12)
        self.src.trace_add("write", lambda *a: self.apply_source())

    # ------------------------------------------------------------ nguon giong
    SRC_HINTS = {
        SRC_VIENEU: "Giọng Ninh Đôn của bạn (và các giọng clone bạn thêm từ file mẫu, đặt tên theo ý) chạy NGAY TRÊN MÁY, không gửi văn bản đi đâu. Cài một lần, sau đó đọc offline.",
        SRC_MS: "Giọng Microsoft Edge (Hoài My, Nam Minh, giọng tiếng Anh…): miễn phí, không cần key, nhưng CẦN Internet và văn bản được gửi tới máy chủ Microsoft để đọc.",
        SRC_AZ: "Giọng Azure Speech (chất lượng cao, nhiều giọng): cần key Azure của bạn và Internet; văn bản được gửi tới Azure để đọc.",
    }

    def apply_source(self):
        """Doi nguon giong: hien dung bang cai dat cua nguon do, an nhung phan chi dung cho nguon khac, nap lai danh sach giong."""
        src = self.src.get()
        self.cur_src = src
        self.src_hint.config(text=self.SRC_HINTS.get(src, ""))
        for pn in (self.pn_vie, self.pn_ms, self.pn_az):
            pn.pack_forget()
        {SRC_VIENEU: self.pn_vie, SRC_MS: self.pn_ms, SRC_AZ: self.pn_az}[src].pack(fill="x", pady=(10, 0))
        vie = src == SRC_VIENEU
        for b in self.emo_btns:                                             # the cam xuc [cuoi] [tho dai] [hang giong]: chi VieNeu
            if vie:
                if not b.winfo_ismapped():
                    b.pack(side="left", padx=2)
            else:
                b.pack_forget()
        self.b_addwav.pack_forget()
        self.b_renvoice.pack_forget()
        self.b_delvoice.pack_forget()
        self.pn_model.pack_forget()
        self.lang_box.pack_forget()
        if not vie:
            self.lang_box.pack(side="left", padx=(0, 14), before=self.voice_box)
        self.b_addwav.pack(side="left", before=self.b_preview, padx=(12, 0), anchor="s")           # them giong clone: o MOI nguon (giong clone chay bang nguon Ninh Don · VieNeu)
        if vie:
            self.b_renvoice.pack(side="left", before=self.b_preview, padx=(8, 0), anchor="s")
            self.b_delvoice.pack(side="left", before=self.b_preview, padx=(8, 0), anchor="s")
            self.pn_model.pack(fill="x", pady=(10, 0))
        self.refresh_voice_list()
        self.update_engine_ui()
        self.update_ms_ui()
        self.update_az_ui()
        self.on_mod()
        if vie and not self.is_busy:
            self.check_env()

    def voice_changed(self):
        """Nho giong dang chon cua nguon hien tai (chi khi nhan nam trong danh sach cua nguon do)."""
        v = self.voice.get()
        mine = bool(v.startswith("★ ") and v[2:] in self.voices and v[2:] not in self.builtins())
        for b in (self.b_renvoice, self.b_delvoice):
            b.config(state="normal" if mine else "disabled")
        if v and v in self.vmap:
            self.sel[self.cur_src] = v
            if self.cur_src != SRC_VIENEU:
                self.lang_voice[(self.cur_src, self.sel_lang.get(self.cur_src, ""))] = v

    def catalog(self, src):
        """[(khoa ngon ngu, ten ngon ngu, [(nhan giong, ShortName)])] cua nguon Microsoft / Azure."""
        if src == SRC_MS:
            return L.build_catalog(O.ms_entries(self.ms_live))
        return L.build_catalog([(str(r[0]), str(r[1])) for r in self.az_voices])

    def lang_changed(self):
        """Nguoi dung doi ngon ngu: hien giong cua ngon ngu do (uu tien giong da dung gan nhat trong ngon ngu do)."""
        src = self.cur_src
        key = self.lang_map.get(self.lang.get())
        if src == SRC_VIENEU or not key or key == self.sel_lang.get(src):
            return
        self.sel_lang[src] = key
        self.sel[src] = self.lang_voice.get((src, key), "")
        self.voice.set("")
        self.refresh_voice_list()

    def update_ms_ui(self):
        v = O.edge_version()
        try:
            O.edge_module()
            t, col = ("✔ Sẵn sàng — thư viện edge-tts " + v if v else "✔ Sẵn sàng — thư viện edge-tts"), GREEN
        except RuntimeError:
            t, col = "✘ Bản này chưa có thư viện edge-tts. Bấm «Cập nhật edge-tts» (cần mạng) hoặc build lại bằng build.bat.", RED
        self.ms_state.config(text=t, fg=col)
        free = not (self.busy or self.netbusy)
        self.b_msupd.config(state="normal" if free else "disabled")
        self.b_mstest.config(state="normal" if free else "disabled")
        self.b_msvoices.config(state="normal" if free else "disabled")
        cat = self.catalog(SRC_MS)
        n = sum(len(vs) for _, _, vs in cat)
        self.ms_cat.config(text="%d giọng · %d ngôn ngữ — %s" % (n, len(cat), "danh sách tải từ Microsoft" if self.ms_live else "danh sách có sẵn trong ứng dụng; bấm «Làm mới» (cần mạng) để lấy danh sách đang chạy thật"))

    def update_az_ui(self):
        key, reg = (self.cfg.get("az_key") or "").strip(), self.cfg.get("az_region") or "southeastasia"
        if key:
            nl = len({L.lang_key(str(r[0])) for r in self.az_voices})
            t, col = "Đã lưu key (…%s) · vùng %s · %d giọng · %d ngôn ngữ" % (key[-4:], reg, len(self.az_voices), nl), GREEN
            if self.az_voices and nl <= 2:
                t += " — danh sách cũ chỉ có tiếng Việt/Anh: bấm «Kiểm tra & lưu» để tải thêm Trung, Nhật, Hàn…"
        else:
            t, col = "Chưa có key Azure.", MUTED
        self.az_state.config(text=t, fg=col)
        free = not (self.busy or self.netbusy)
        self.b_aztest.config(state="normal" if free else "disabled")
        self.b_azclear.config(state="normal" if (free and key) else "disabled")

    # -- Microsoft
    def ms_ffmpeg(self):
        return tools.ensure_ffmpeg(lambda pct, t: self.q.put(("prog", pct, t)), cancel=self.stop_ev.is_set, app_dir=appinfo.APP_DIR)

    def ms_test(self):
        if self.busy or self.netbusy:
            return
        self.netbusy = True
        self.update_ms_ui()
        self.set_status("Đang thử nhanh giọng Microsoft…")
        kind, sel_voice = self.vmap.get(self.voice.get(), ("", "")) if self.cur_src == SRC_MS else ("", "")           # thu ca giong dang chon (vd giong tieng Trung)

        def work():
            try:
                ff = self.ms_ffmpeg()
                names = [sel_voice] if sel_voice else []
                names += [n for n in ("vi-VN-HoaiMyNeural", "vi-VN-NamMinhNeural", "en-US-AriaNeural") if n not in names]
                rep = O.edge_report(O.EdgeSynth(ff).diagnose(tuple(names[:4])))
                self.q.put(("net", rep, GREEN if "KHÔNG" not in rep and "không trả" not in rep else ORANGE))
            except Exception as e:
                self.q.put(("net", "Không thử được Microsoft: %s" % str(e)[:300], RED))
        threading.Thread(target=work, daemon=True).start()

    def ms_voices_refresh(self):
        """Tai danh sach giong dang chay that tu Microsoft (them ngon ngu / giong moi, bo giong da ngung) va luu lai."""
        if self.busy or self.netbusy:
            return
        self.netbusy = True
        self.update_ms_ui()
        self.set_status("Đang tải danh sách giọng từ Microsoft…")

        def work():
            try:
                self.q.put(("ms_voices", O.fetch_edge_voices()))
            except Exception as e:
                self.q.put(("net", str(e)[:300], RED))
        threading.Thread(target=work, daemon=True).start()

    def ms_update(self):
        if self.busy or self.netbusy:
            return
        self.netbusy = True
        self.update_ms_ui()
        self.set_status("Đang kiểm tra bản edge-tts mới nhất…")

        def work():
            try:
                from . import edgeupdate
                changed, msg = edgeupdate.update(force=True, log=lambda m: self.q.put(("log", m)))
                nice = {"da kiem tra gan day": "Vừa kiểm tra gần đây.", "dang kiem tra": "Đang có một lần kiểm tra khác chạy."}.get(msg, msg)
                self.q.put(("net", nice, GREEN if (changed or "moi nhat" in msg) else ORANGE))
            except Exception as e:
                self.q.put(("net", "Không cập nhật được edge-tts: %s" % str(e)[:200], RED))
        threading.Thread(target=work, daemon=True).start()

    # -- Azure
    def az_test(self):
        if self.busy or self.netbusy:
            return
        key = self.az_key_v.get().strip() or (self.cfg.get("az_key") or "").strip()
        region = self.az_region_v.get().strip().lower() or "southeastasia"
        self.netbusy = True
        self.update_az_ui()
        self.set_status("Đang kiểm tra key Azure…")

        def work():
            try:
                voices = O.azure_voices(key, region)
                if not voices:
                    raise RuntimeError("Kết nối được nhưng Azure không trả giọng nào (kiểm tra vùng / gói dịch vụ).")
                self.q.put(("az_ok", key, region, voices))
            except Exception as e:
                self.q.put(("az_err", str(e)))
        threading.Thread(target=work, daemon=True).start()

    def az_clear(self):
        self.cfg["az_key"] = ""
        self.az_voices = []
        self.sel[SRC_AZ] = ""
        self.az_key_v.set("")
        try:
            os.remove(self.p("azure_voices.json"))
        except OSError:
            pass
        self.save()
        self.update_az_ui()
        if self.cur_src == SRC_AZ:
            self.refresh_voice_list()
        self.set_status("Đã xóa key Azure.")

    # ------------------------------------------------------------ trang thai dong co
    def update_engine_ui(self):
        loaded = self.eng.alive and self.eng.key is not None
        if self.installing:
            t, col = "⏳ Đang cài đặt… (xem khung log bên dưới; có thể mất vài phút)", ORANGE
        elif not self.checked:
            t, col = "Đang kiểm tra môi trường…", MUTED
        elif not self.py:
            t, col = "✘ Chưa cài đặt môi trường giọng nói. Bấm «Cài đặt» (cần Internet, chỉ 1 lần) hoặc «Dùng môi trường có sẵn…».", RED
        elif not self.installed:
            t, col = "✘ Môi trường có nhưng thiếu VieNeu-TTS. Bấm «Cài đặt» để cài thêm.", RED
        elif self.loading:
            t, col = "⏳ Đang tải model… (lần đầu cần mạng, vài trăm MB)", ORANGE
        elif loaded:
            t, col = "✔ Model sẵn sàng (%d kHz) — %s" % (self.eng.sr // 1000, "Nano" if self.eng.key[0] else "Turbo"), GREEN
        else:
            t, col = "● Đã cài đặt. Model chưa tải — sẽ tự tải khi bấm «Chuyển thành giọng nói» (hoặc bấm «Tải model»).", MUTED
        self.eng_state.config(text=t, fg=col)
        free = not (self.busy or self.loading or self.installing)
        st = lambda ok: "normal" if (ok and free) else "disabled"
        self.b_setup.config(state=st(self.checked and not (self.py and self.installed)))
        self.b_load.config(state=st(self.py and self.installed and not loaded))
        self.b_unload.config(state=st(loaded))
        self.b_env.config(state=st(True))
        on = self.cfg.get("gpu") in F.CARD
        self.b_gpu.config(text="Tắt card, đọc bằng CPU" if on else "⚡ Dùng card đồ họa", state=st(on or (self.py and self.installed and self.card[0])))
        self.lbl_gpu.config(text=("✔ Đang đọc bằng card %s" % self.card[1]) if on else
                            (("Card: %s (chưa dùng)" % self.card[1]) if self.card[0] else "Không thấy card đồ họa: đọc bằng CPU."), fg=GREEN if on else MUTED)
        self.go.config(state="normal" if not self.busy else "disabled")
        self.lbl_env.config(text=("Python đang dùng: %s" % self.py) if self.py else "")
        if self.busy or self.installing or self.loading:
            if not self.btn_stop.winfo_ismapped():
                self.btn_stop.pack(side="right", padx=(10, 0))
        else:
            self.btn_stop.pack_forget()

    def env_python(self):
        p = E.resolve_python(self.cfg.get("py") or "")
        if p:
            return p
        d = E.venv_python(self.p(".venv"))
        return d if os.path.isfile(d) else ""

    def check_env(self):
        def work():
            py = self.env_python()
            self.q.put(("env", py, bool(py) and E.has_vieneu(py)))
            self.q.put(("card",) + F.pick_card(F.gpu_names()))
        threading.Thread(target=work, daemon=True).start()

    def pick_env(self):
        d = filedialog.askdirectory(title="Chọn thư mục môi trường có sẵn (vd NinhDon_LocalTTS — thư mục chứa .venv)", parent=self)
        if not d:
            return
        py = E.resolve_python(d)
        if not py:
            messagebox.showerror(TITLE, "Không thấy Python trong thư mục này (cần có .venv\\Scripts\\python.exe hoặc Scripts\\python.exe).", parent=self)
            return
        self.cfg["py"] = d
        self.checked = False
        self.update_engine_ui()
        self.check_env()
        self.log("Dùng môi trường: %s" % py)
        self.import_old_voices(d)

    def import_old_voices(self, folder):
        """Local TTS ban rieng luu giong da them trong my_voices.json + ref\\ canh moi truong: chep sang day (khong ghi de giong da co)."""
        f = os.path.join(folder, "my_voices.json")
        if not os.path.isfile(f):
            f = os.path.join(os.path.dirname(folder.rstrip("\\/")), "my_voices.json") if os.path.basename(folder.rstrip("\\/")).lower() in (".venv", "venv") else f
        if not os.path.isfile(f):
            return
        base, n = os.path.dirname(f), 0
        try:
            with open(f, "r", encoding="utf-8") as fh:
                old = json.load(fh)
            os.makedirs(self.p("ref"), exist_ok=True)
            for name, rel in old.items():
                if name in DEFAULT_VOICES or name in self.voices or name in self.builtins():
                    continue
                src = rel if os.path.isabs(rel) else os.path.join(base, rel)
                if not os.path.isfile(src):
                    continue
                dst = os.path.join(self.p("ref"), os.path.basename(src))
                if not os.path.exists(dst):
                    shutil.copyfile(src, dst)
                self.voices[name] = os.path.basename(src)
                n += 1
        except Exception as e:
            self.log("Không nhập được giọng cũ: %s" % str(e)[:120])
            return
        if n:
            self.save_voices()
            self.refresh_voice_list()
            self.log("Đã nhập %d giọng bạn từng thêm ở Local TTS bản riêng." % n)

    def start_setup(self):
        if self.installing or self.busy:
            return
        if not messagebox.askyesno("Cài đặt giọng nói (1 lần)", "Sẽ tạo môi trường Python riêng và cài VieNeu-TTS (vài trăm MB, cần Internet) vào:\n%s\n\n"
                                   "Lần đầu đọc sẽ tải thêm model từ Hugging Face; sau đó chạy OFFLINE.\nCần có Python 3.10–3.13 trên máy (khuyên dùng 3.12).\n\nCài ngay?" % self.p(".venv"), parent=self):
            return
        self.installing = True
        self.stop_ev.clear()
        self.update_engine_ui()
        self.set_status("Đang cài đặt…")
        self.watch_setup("Đang cài đặt")

        def work():
            try:
                E.setup_env(self.p(".venv"), lambda s: self.q.put(("log", s)), self.stop_ev.is_set)
                self.cfg["py"] = ""
                self.q.put(("setup", True, "Đã cài xong. Bấm «Chuyển thành giọng nói» (lần đầu sẽ tải model)."))
            except Exception as e:
                self.q.put(("setup", False, str(e)))
        threading.Thread(target=work, daemon=True).start()

    def gpu_clicked(self):
        """Bat: cai thu vien cho card roi do thu, nhanh hon CPU moi dung. Tat: ve CPU."""
        if self.installing or self.busy or self.loading:
            return
        if self.cfg.get("gpu") in F.CARD:
            self.cfg["gpu"] = "cpu"
            self.save()
            self.eng.stop()
            self.set_status("Đã tắt card, đọc bằng CPU.")
            self.update_engine_ui()
            return
        kind, name = self.card
        if not (kind and self.py and self.installed):
            return
        size = "khoảng 3,5 GB" if kind == "cuda" else "vài chục MB"
        if not messagebox.askyesno("Dùng card đồ họa", "Card: %s\n\nTool tải thêm %s (chỉ 1 lần), rồi đọc thử trên máy này. Card nhanh hơn CPU thì dùng, không thì giữ CPU.\n"
                                   "Đừng đọc giọng ở tab khác trong lúc này.\n\nLàm ngay?" % (name, size), parent=self):
            return
        nano, int8 = "Nano" in self.eng_v.get(), bool(self.int8.get())
        py = self.py
        ff = tools.find_ffmpeg(appinfo.APP_DIR)
        extra = os.path.dirname(ff) if ff else tools.TOOLS
        self.eng.stop()                                    # pip khong thay duoc thu vien dang duoc nap
        self.installing = True
        self.stop_ev.clear()
        self.update_engine_ui()
        self.set_status("Đang chuẩn bị card đồ họa…")
        self.watch_setup("Đang chuẩn bị card đồ họa")

        def work():
            log = lambda s: self.q.put(("log", s))
            added = False                                   # da doi thu vien CPU sang DirectML, phai tra lai neu khong dung
            try:
                F.setup_card(py, kind, log, self.stop_ev.is_set)
                added = kind == "dml"
                cpu, card, n = F.benchmark(py, self.p("engine"), nano, int8, kind, self.stop_ev.is_set, log, extra_path=extra)
                if card is not None and card < cpu * 0.9:
                    self.q.put(("gpu", kind))
                    msg = "Đã bật card: đọc thử 12 câu hết %.0f giây, CPU (%d luồng) hết %.0f giây." % (card, n, cpu)
                else:
                    if added:
                        F.restore_cpu(py, log)
                    self.q.put(("gpu", "cpu"))
                    msg = ("Giữ CPU: card hết %.0f giây, CPU (%d luồng) hết %.0f giây." % (card, n, cpu)) if card is not None else "Card này chưa chạy được, máy vẫn đọc bằng CPU."
                self.q.put(("setup", True, msg))
            except Exception as e:
                if added:
                    F.restore_cpu(py, log)
                self.q.put(("setup", False, str(e)))
        threading.Thread(target=work, daemon=True).start()

    def load_clicked(self):
        if self.busy or self.loading or self.installing:
            return
        nano, int8 = "Nano" in self.eng_v.get(), bool(self.int8.get())
        self.loading = True
        self.stop_ev.clear()
        self.update_engine_ui()
        self.set_status("Đang tải model…")
        self.watch_setup("Đang tải model")

        def work():
            try:
                self.load_blocking(nano, int8)
                self.q.put(("loaded",))
            except Exception as e:
                self.q.put(("loaderr", str(e)))
        threading.Thread(target=work, daemon=True).start()

    def load_blocking(self, nano, int8):
        """Chay trong luong nen: khoi dong tien trinh dong co (neu chua) + tai model."""
        if not (self.py and self.installed):
            raise RuntimeError("Chưa cài đặt môi trường giọng nói.")
        device = str(self.cfg.get("gpu") or "")
        if self.eng.alive and self.eng.key == (nano, int8) and getattr(self.eng, "device", "") == device:
            return
        ff = tools.find_ffmpeg(appinfo.APP_DIR)
        self.eng.start(self.py, self.p("engine"), extra_path=os.path.dirname(ff) if ff else tools.TOOLS)
        self.eng.load(nano, int8, device)

    def unload(self):
        if self.busy or self.loading:
            return
        self.eng.stop()
        self.set_status("Đã giải phóng model khỏi RAM.")
        self.update_engine_ui()

    # ------------------------------------------------------------ tien do tai / cai
    def watch_setup(self, phase):
        """Bat dau mot lan tai / cai: thanh tien trinh theo phan tram; luc khong do duoc thi chay qua lai kem thoi gian da troi."""
        self.dl = DL.Reader()
        self.phase, self.phase_t, self.dl_t, self.dl_wait, self.tick = phase, time.time(), 0.0, 2.5, 0
        self.pb.set(0)

    def take_line(self, s):
        """Mot dong pip / thu vien tai model in ra: tien do -> thanh tien trinh, con lai -> khung log."""
        keep, bar = self.dl.feed(s)
        if keep:
            self.log(s)
        if bar is None or not (self.installing or self.loading or self.busy) or self.stop_ev.is_set():
            return
        pct, text = bar
        if pct is None:
            self.phase, self.phase_t, self.dl_t = text, time.time(), 0.0
        else:
            self.dl_t, self.dl_wait = time.time(), 20.0 if pct < 100 else 2.5      # đang tải dở: số mới có thể cách nhau vài giây
            self.pb.set(pct)
        self.set_status(text)

    def animate_setup(self):
        """Dang cai ma khong co so moi (giai nen thu vien, doc thu...): van cho thay app dang chay."""
        if not self.installing or self.stop_ev.is_set() or time.time() - self.dl_t < self.dl_wait:
            return
        self.tick += 1
        self.pb.sweep(self.tick)
        el = int(time.time() - self.phase_t)
        self.set_status("%s… %d:%02d" % (self.phase, el // 60, el % 60))

    # ------------------------------------------------------------ chung
    def log(self, m):
        self.logbox.configure(state="normal")
        self.logbox.insert("end", time.strftime("[%H:%M:%S] ") + m + "\n")
        n = int(self.logbox.index("end-1c").split(".")[0])
        if n > 400:
            self.logbox.delete("1.0", "%d.0" % (n - 300))
        self.logbox.see("end")
        self.logbox.configure(state="disabled")

    def set_status(self, t, color=MUTED):
        self.status.config(text=t.split("\n")[0][:240], fg=color)

    def on_mod(self, _=None):
        if self.txt.edit_modified():
            n = len(self.txt.get("1.0", "end").strip())
            est = "  •  ước tính ~%s để đọc trên CPU" % fmt_t(n / 15 * 0.6) if self.source == SRC_VIENEU else ""
            self.cnt.config(text="%s ký tự%s" % (format(n, ","), est))
            self.txt.edit_modified(False)

    def open_txt(self):
        p = filedialog.askopenfilename(filetypes=[("Text", "*.txt"), ("All", "*.*")], parent=self)
        if not p:
            return
        with open(p, "rb") as f:
            raw = f.read()
        t = ""
        for enc in ("utf-8-sig", "utf-16", "cp1258", "cp1252"):
            try:
                t = raw.decode(enc)
                break
            except Exception:
                continue
        self.txt.delete("1.0", "end")
        self.txt.insert("1.0", t)

    def pick_folder(self):
        d = filedialog.askdirectory(initialdir=self.folder.get(), parent=self)
        if d:
            self.folder.set(d)

    def open_folder(self):
        d = self.folder.get().strip()
        try:
            os.makedirs(d, exist_ok=True)
            os.startfile(d)
        except AttributeError:
            subprocess.Popen(["xdg-open", d])
        except OSError:
            pass

    # ------------------------------------------------------------ giong
    def vpath(self, name):
        p = self.voice_files().get(name, "")
        return p if os.path.isabs(p) else os.path.join(self.p("ref"), p)

    def builtins(self):
        return CV.builtin_voices(appinfo.APP_DIR)

    def voice_files(self):
        return CV.merge_voices(DEFAULT_VOICES, self.voices, self.p("ref"), self.builtins())

    def refresh_voice_list(self):
        src = self.source
        vm = {}
        if src == SRC_VIENEU:
            for n in self.voice_files():
                if os.path.isfile(self.vpath(n)):
                    vm["★ " + n] = ("custom", n)
            pres = self.eng.presets if (self.eng.alive and self.eng.presets) else self.presets_cache
            if pres:
                for it in pres:                                       # [nhan hien thi, ID that]; ban engine cu chi tra nhan (chuoi)
                    label, vid = (it[0], it[1]) if isinstance(it, (list, tuple)) and len(it) >= 2 else (str(it), str(it))
                    vm[label] = ("preset", vid)
        else:
            cat = self.catalog(src)
            self.lang_map = {name: key for key, name, _ in cat}
            self.lcombo.configure(values=list(self.lang_map))
            keys = [k for k, _, _ in cat]
            key = next((k for k, _, vs in cat if any(lab == self.sel.get(src) for lab, _ in vs)), "")        # ngon ngu cua giong da chon truoc
            if not key:
                key = self.sel_lang.get(src) if self.sel_lang.get(src) in keys else (keys[0] if keys else "")
            self.sel_lang[src] = key
            grp = next((g for g in cat if g[0] == key), None)
            self.lang.set(grp[1] if grp else "")
            for label, name in (grp[2] if grp else []):
                vm[label] = ("ms" if src == SRC_MS else "az", name)
        self.vmap = vm
        self.vcombo.configure(values=list(vm))
        cur = self.voice.get()
        want = cur if cur in vm else self.sel.get(src, "")
        self.voice.set(want if want in vm else (next(iter(vm)) if vm else ""))

    def save_presets(self):
        """Luu danh sach giong co san cua VieNeu (lay tu model vua tai) de lan sau hien du ngay, ke ca khi chua tai model."""
        pres = [list(r[:2]) for r in (self.eng.presets or []) if isinstance(r, (list, tuple)) and len(r) >= 2 and r[0] and r[1]]
        if not pres:
            return
        self.presets_cache = pres
        try:
            os.makedirs(self.dir, exist_ok=True)
            with open(self.p("vieneu_presets.json"), "w", encoding="utf-8") as fh:
                json.dump(pres, fh, ensure_ascii=False)
        except OSError:
            pass

    def add_voice_file(self):
        """Them giong clone: chon file mau (3-8 giay) -> DAT TEN THEO Y MINH -> luu vao danh sach (nho lan sau). Dung duoc o moi nguon; giong clone chay bang nguon Ninh Don · VieNeu."""
        p = filedialog.askopenfilename(title="Chọn file giọng mẫu 3–8 giây (của chính bạn hoặc người đã cho phép)",
                                       filetypes=[("Âm thanh / video", "*.wav *.mp3 *.m4a *.flac *.ogg *.opus *.aac *.wma *.mp4 *.mov *.mkv *.webm"), ("Tất cả", "*.*")], parent=self)
        if not p:
            return
        is_hn = CV.hn_reference(p) is not None
        if is_hn and self.builtins():                                      # ban ghi nay da thanh hai giong dung san, khong them clone nua
            if self.cur_src != SRC_VIENEU:
                self.src.set(SRC_VIENEU)
            self.refresh_voice_list()
            self.voice.set("★ " + CV.HN_NAME)
            messagebox.showinfo("Giọng có sẵn", "Bản ghi này đã có sẵn thành hai giọng «%s» và «%s» trong ô «Giọng», không cần thêm." % (CV.HN_NAME, CV.TM_NAME), parent=self)
            return
        name = CV.HN_NAME if is_hn else CV.clean_name(os.path.splitext(os.path.basename(p))[0])
        while True:
            name = simpledialog.askstring("Đặt tên giọng clone",
                                          "Đặt tên cho giọng này (tên hiện trong danh sách giọng, đổi lại được sau):\n\nChỉ dùng giọng của chính bạn hoặc người đã cho phép.",
                                          initialvalue=name, parent=self)
            if name is None:
                return                                                     # Huy
            name = CV.clean_name(name)
            if not name:
                messagebox.showwarning("Tên giọng", "Tên giọng đang trống. Hãy gõ một cái tên.", parent=self)
                name = CV.clean_name(os.path.splitext(os.path.basename(p))[0])
                continue
            if (name in DEFAULT_VOICES and name not in self.voices) or name in self.builtins():
                messagebox.showwarning("Tên giọng", "«%s» là tên giọng có sẵn của Auto Studio. Hãy đặt tên khác." % name, parent=self)
                continue
            if name in self.voices and not messagebox.askyesno("Trùng tên", "Đã có giọng tên «%s».\nGhi đè bằng file mẫu mới?" % name, parent=self):
                continue
            break
        ff = tools.find_ffmpeg(appinfo.APP_DIR)
        try:
            saved, sec = CV.add(self.voices, self.p("ref"), p, name, ffmpeg=ff, overwrite=True)
        except ValueError as e:
            messagebox.showwarning("Không thêm được giọng", str(e), parent=self)
            return
        except OSError as e:
            messagebox.showerror("Không lưu được giọng", str(e)[:200], parent=self)
            return
        self.save_voices()
        notes = []
        if is_hn and saved != CV.TM_NAME and CV.TM_NAME in self.voices:
            notes.append("thêm cả giọng «%s»" % CV.TM_NAME)
        if self.cur_src != SRC_VIENEU:                                     # giong clone chi chay bang VieNeu -> TU chuyen sang, khong hoi
            self.src.set(SRC_VIENEU)                                       # trace «write» tu goi apply_source()
            notes.append("đã tự chuyển sang nguồn Ninh Đôn · VieNeu")
        if "Nano" in self.eng_v.get():                                     # Nano khong ho tro clone (theo trang thu vien VieNeu) -> dung Turbo
            self.eng_v.set(ENGINES[0])
            notes.append("đã tự chọn model Turbo (Nano không clone được)")
        self.refresh_voice_list()
        if ("★ " + saved) in self.vmap:
            self.voice.set("★ " + saved)
        self.log("Đã lưu giọng clone «%s»%s (từ %s)%s." % (saved, (" — mẫu %.1f giây%s" % (sec, (", mẫu Nữ Bắc Ấm · giữ cao độ" if is_hn else (", đã lọc ồn" if ff else "")))) if sec else "", os.path.basename(p), (" — " + "; ".join(notes)) if notes else ""))

    def _mine(self):
        v = self.voice.get()
        return v[2:] if v.startswith("★ ") and v[2:] in self.voices and v[2:] not in self.builtins() else ""

    def rename_voice(self):
        old = self._mine()
        if not old:
            return messagebox.showinfo("Đổi tên giọng", "Chọn một giọng clone của bạn (có dấu ★) trong ô «Giọng» trước.", parent=self)
        new = simpledialog.askstring("Đổi tên giọng", "Tên mới cho giọng «%s»:" % old, initialvalue=old, parent=self)
        if new is None:
            return
        if CV.clean_name(new) in DEFAULT_VOICES or CV.clean_name(new) in self.builtins():
            return messagebox.showwarning("Đổi tên giọng", "«%s» là tên giọng có sẵn của Auto Studio. Hãy đặt tên khác." % CV.clean_name(new), parent=self)
        try:
            nm = CV.rename(self.voices, self.p("ref"), old, new)
        except ValueError as e:
            return messagebox.showwarning("Đổi tên giọng", str(e), parent=self)
        self.save_voices()
        for d in (self.sel,):
            for k, v in list(d.items()):
                if v == "★ " + old:
                    d[k] = "★ " + nm
        self.refresh_voice_list()
        self.voice.set("★ " + nm)
        self.log("Đã đổi tên giọng «%s» thành «%s»." % (old, nm))

    def delete_voice(self):
        old = self._mine()
        if not old:
            return messagebox.showinfo("Xóa giọng", "Chọn một giọng clone của bạn (có dấu ★) trong ô «Giọng» trước.", parent=self)
        if not messagebox.askyesno("Xóa giọng", "Xóa giọng clone «%s» và file mẫu của nó?\n(Không hoàn tác được.)" % old, parent=self):
            return
        CV.remove(self.voices, self.p("ref"), old)
        self.save_voices()
        for k, v in list(self.sel.items()):
            if v == "★ " + old:
                self.sel[k] = ""
        self.refresh_voice_list()
        self.log("Đã xóa giọng «%s»." % old)

    def save_voices(self):
        try:
            with open(self.p("voices.json"), "w", encoding="utf-8") as f:
                json.dump(self.voices, f, ensure_ascii=False, indent=2)
        except OSError:
            pass
        changed = getattr(self.app, "voices_changed", None)     # o «Giong» cua tab Long tieng nap lai ngay
        if changed:
            self.after_idle(changed)

    # ------------------------------------------------------------ chay
    def start(self, preview=False):
        if self.busy or self.installing or self.loading or self.netbusy:
            return
        src = self.source
        text = self.txt.get("1.0", "end").strip()
        kind, val = self.vmap.get(self.voice.get(), ("", ""))
        sample = False
        if not text and preview and src != SRC_VIENEU:                       # o van ban trong + Nghe thu: doc cau mau dung ngon ngu cua giong de nghe thu giong
            text = L.sample_text(val)
            sample = bool(text)
        if not text:
            messagebox.showinfo("Trống", "Hãy nhập hoặc dán văn bản.", parent=self)
            return
        if not sample and not self.check_language(text, src, val):                # van ban Trung / Nhat / Han... ma chon giong tieng Viet (hoac nguoc lai): nhac + goi y doi giong
            return
        src = self.source                                                         # co the vua doi nguon (VieNeu -> Microsoft) -> kiem tra nguon / giong theo lua chon moi
        kind, val = self.vmap.get(self.voice.get(), ("", ""))
        az = (str(self.cfg.get("az_key") or "").strip(), str(self.cfg.get("az_region") or "southeastasia"))
        if src == SRC_VIENEU:
            if not (self.py and self.installed):
                if self.checked and messagebox.askyesno("Chưa cài đặt", "Chưa có môi trường giọng nói. Cài đặt ngay (1 lần)?", parent=self):
                    self.start_setup()
                return
            if not kind:
                messagebox.showinfo("Chọn giọng", "Chưa có giọng nào. Bấm «Thêm giọng từ file WAV».", parent=self)
                return
        elif src == SRC_MS:
            try:
                O.edge_module()
            except RuntimeError as e:
                messagebox.showerror(TITLE, str(e), parent=self)
                return
        else:
            if not az[0]:
                messagebox.showinfo("Azure TTS V1", "Chưa có key Azure Speech. Nhập key + vùng ở khung «Nguồn giọng» rồi bấm «Kiểm tra & lưu».", parent=self)
                return
            if not kind:
                messagebox.showinfo("Azure TTS V1", "Chưa có danh sách giọng Azure. Bấm «Kiểm tra & lưu» (cần mạng) để tải danh sách giọng của tài khoản.", parent=self)
                return
        vpath = self.vpath(val) if kind == "custom" else ""

        def num(v, d):
            try:
                return max(0.0, float(v.get().replace(",", ".") or 0))
            except ValueError:
                return d
        sgap, gap, comma = num(self.sgap, 0.35), num(self.gap, 0.8), min(1.5, num(self.comma, 0.15))
        if preview:
            text, out_dir, name = text[:200], tempfile.gettempdir(), "docvanban_preview"
        else:
            out_dir = self.folder.get().strip()
            try:
                os.makedirs(out_dir, exist_ok=True)
            except OSError as e:
                messagebox.showerror(TITLE, "Không tạo được thư mục lưu: %s" % e, parent=self)
                return
            prefix = BAD_FN.sub("", self.name.get()).strip(" .")
            title = first_sentence_name(text) if self.autoname.get() else ""
            base = " - ".join(x for x in (prefix, title) if x) or time.strftime("doc_van_ban_%Y%m%d_%H%M%S")
            name = unique_base(out_dir, base)
        nano, int8, speed, mp3 = "Nano" in self.eng_v.get(), bool(self.int8.get()), int(round(float(self.speed.get()))), bool(self.mp3.get())
        try:
            gain = max(0.2, min(2.0, float(self.vol.get()) / 100.0))
        except (TypeError, ValueError, tk.TclError):
            gain = 1.0
        self.preview_mode, self.busy = preview, True
        self.stop_ev.clear()
        self.pb.set(0)
        self.update_engine_ui()
        self.update_ms_ui()
        self.update_az_ui()
        threading.Thread(target=self.job, args=(src, text, kind, val, vpath, sgap, gap, out_dir, name, preview, speed, mp3, nano, int8, az, gain, comma), daemon=True).start()

    def check_language(self, text, src, val):
        """Chu viet cua van ban co hop voi giong dang chon khong? Khong hop (vd van ban tieng Trung ma giong tieng Viet) thi hoi: doi sang giong goi y / van doc / huy.
        Tra ve False neu nguoi dung huy. Chi nhac mot lan cho moi cap (giong, chu viet) trong mot phien."""
        fam, _ = L.text_family(text)
        if not fam or (src != SRC_VIENEU and not val):                    # van ban lan / qua ngan, hoac chua co giong nao de so sanh
            return True
        if src == SRC_VIENEU:
            ok, vname = fam == "latin", "nguồn «Ninh Đôn · VieNeu» chỉ đọc tiếng Việt / Anh"
        else:
            vl = L.voice_lang(val)
            ok, vname = L.family_ok(fam, vl), "giọng đang chọn là %s" % L.lang_name(L.lang_key(val)).split(" (")[0].replace("Tiếng ", "tiếng ")
        if ok or (src, val, fam) in self.lang_ok:
            return True
        tgt = SRC_AZ if src == SRC_AZ else SRC_MS
        want = L.suggest_lang(fam, text)
        grp = next((g for g in self.catalog(tgt) if g[0] == want), None)
        said = "Văn bản có vẻ là %s, nhưng %s." % (L.FAMILY_NAME.get(fam, fam), vname)
        if not grp or not grp[2]:
            if messagebox.askyesno("Giọng có thể không hợp", said + "\n\nVẫn đọc bằng giọng hiện tại?", parent=self):
                self.lang_ok.add((src, val, fam))
                return True
            return False
        label = next((v for v in grp[2] if v[0] == self.lang_voice.get((tgt, want))), grp[2][0])[0]      # giong da dung gan nhat trong ngon ngu do, khong co thi giong dau tien
        where = " (chuyển sang nguồn Microsoft online)" if src == SRC_VIENEU else ""
        ans = messagebox.askyesnocancel("Giọng có thể không hợp", said + "\n\nĐổi sang giọng «%s»%s rồi đọc?\n\nCó = đổi giọng · Không = vẫn đọc như hiện tại · Hủy = quay lại" % (label, where), parent=self)
        if ans is None:
            return False
        if not ans:
            self.lang_ok.add((src, val, fam))
            return True
        if src == SRC_VIENEU:
            self.src.set(SRC_MS)                                         # trace goi apply_source -> hien danh sach giong Microsoft
        self.sel_lang[tgt], self.sel[tgt] = want, label
        self.voice.set("")
        self.refresh_voice_list()
        self.voice.set(label)
        return True

    def stop(self):
        self.stop_ev.set()
        if self.installing:
            self.set_status("Đang dừng cài đặt…")
        elif self.loading:
            self.eng.stop()                                    # dang tai model: ngat tien trinh dong co
            self.set_status("Đang dừng tải model…")
        else:
            self.set_status("Đang dừng sau đoạn hiện tại…")

    def make_speaker(self, src, kind, val, vpath, chunk, az, cur):
        """-> (tan so mau, ham speak(text, tep_wav)). Nguon online: Microsoft / Azure; VieNeu: tien trinh dong co rieng (tai model neu chua co)."""
        if src == SRC_VIENEU:
            return self.eng.sr, lambda t, out: self.eng.speak(t, kind, val, vpath, out)

        def notify(msg, detail=""):
            self.q.put(("prog", cur[0], msg))
            if detail and cur[1] != detail:
                cur[1] = detail
                self.q.put(("log", "Dịch vụ giọng báo: " + detail[:240]))
        if src == SRC_AZ:
            synth = O.AzureSynth(*az)
            return O.SR, lambda t, out: O.speak_with_waits(synth, t, val, out, self.stop_ev.is_set, notify)
        ff = self.ms_ffmpeg()
        holder = {"synth": O.EdgeSynth(ff), "upd": False}

        def speak(t, out):
            try:
                return O.speak_with_waits(holder["synth"], t, val, out, self.stop_ev.is_set, notify)
            except RuntimeError as e:
                if isinstance(e, O.Stopped) or holder["upd"] or "403" not in str(e):
                    raise
                holder["upd"] = True                                    # Microsoft doi co che ky: thu tai edge-tts moi nhat 1 lan roi doc lai doan nay
                self.q.put(("prog", cur[0], "Microsoft từ chối (403) — đang thử tải edge-tts mới nhất…"))
                from . import edgeupdate
                changed, msg = edgeupdate.update(force=True, log=lambda m: self.q.put(("log", m)))
                self.q.put(("log", msg))
                if not changed:
                    raise
                holder["synth"] = O.EdgeSynth(ff)
                return O.speak_with_waits(holder["synth"], t, val, out, self.stop_ev.is_set, notify)
        return O.SR, speak

    def job(self, src, text, kind, val, vpath, sgap, gap, out_dir, name, preview, speed, want_mp3, nano, int8, az=("", ""), gain=1.0, comma=0.0):
        wav_path = os.path.join(out_dir, name + ".wav")
        plan = build_plan(text, sgap, gap, 320, keep_tags=(src == SRC_VIENEU), en_numbers=(src == SRC_VIENEU), comma_pause=comma)
        n = sum(1 for x in plan if x[0] == "text")
        w, chunk = None, self.p("tmp", "chunk.wav")
        done = 0
        cur = [0.0, ""]                                                  # tien do hien tai (%) + loi dich vu da bao (de khong lap log)
        try:
            if not n:
                raise RuntimeError("không có chữ để đọc")
            os.makedirs(os.path.dirname(chunk), exist_ok=True)
            if src == SRC_VIENEU and not (self.eng.alive and self.eng.key == (nano, int8)):
                self.q.put(("loading", True))
                self.q.put(("prog", 0, "Đang tải model… (lần đầu cần mạng, vài trăm MB)"))
                self.load_blocking(nano, int8)
                self.q.put(("loaded",))
            sr, speak = self.make_speaker(src, kind, val, vpath, chunk, az, cur)
            w = wave.open(wav_path, "wb")
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(sr)
            t0 = time.time()
            for typ, v in plan:
                if self.stop_ev.is_set():
                    break
                if typ == "pause":
                    w.writeframes(b"\x00\x00" * int(v * sr))
                    continue
                speak(v, chunk)
                with wave.open(chunk, "rb") as c:
                    if c.getframerate() != sr:
                        raise RuntimeError("Tần số mẫu của giọng đổi giữa chừng (%d → %d Hz)." % (sr, c.getframerate()))
                    fr = c.readframes(c.getnframes())
                    w.writeframes(O.gain_pcm(fr, gain) if (c.getsampwidth() == 2 and abs(gain - 1.0) >= 0.005) else fr)      # am luong: ap thang vao PCM, ca khi nghe thu
                done += 1
                el = time.time() - t0
                cur[0] = done / n * 100
                self.q.put(("prog", cur[0], "Đoạn %d/%d • đã %s • còn ~%s" % (done, n, fmt_t(el), fmt_t(el / done * (n - done)))))
            w.close()
            w = None
            final = wav_path
            if not preview and not self.stop_ev.is_set() and (want_mp3 or speed != 100):
                self.q.put(("prog", 100, "Đang xử lý ffmpeg…"))
                ff = tools.ensure_ffmpeg(lambda pct, t: self.q.put(("prog", pct, t)), cancel=self.stop_ev.is_set, app_dir=appinfo.APP_DIR)
                af = ["-filter:a", "atempo=%.3f" % (speed / 100.0)] if speed != 100 else []
                if want_mp3:
                    final = wav_path[:-4] + ".mp3"
                    cmd = [ff, "-n", "-i", wav_path, *af, "-codec:a", "libmp3lame", "-q:a", "2", final]
                else:
                    final = wav_path[:-4] + "_speed.wav"
                    cmd = [ff, "-n", "-i", wav_path, *af, final]
                if subprocess.run(cmd, capture_output=True, creationflags=E.NOWIN).returncode == 0:
                    os.remove(wav_path)
                else:
                    final = wav_path
            if self.stop_ev.is_set():
                self.q.put(("done", None, "Đã dừng (phần đã đọc được lưu vào %s)." % wav_path))
            else:
                self.q.put(("done", final, "Xong! → %s" % final))
        except Exception as e:
            if w:
                try:
                    w.close()
                except Exception:
                    pass
            if self.stop_ev.is_set():
                self.q.put(("done", None, "Đã dừng."))
            else:
                part = (" — %d/%d đoạn đã đọc xong, phần này lưu ở %s" % (done, n, wav_path)) if (done and not preview) else ""
                self.q.put(("done", None, ("Lỗi: %s" % str(e)[:600]) + part))
        finally:
            try:
                os.remove(chunk)
            except OSError:
                pass

    # ------------------------------------------------------------ nhan tin tu luong nen
    def pump(self):
        try:
            while True:
                try:
                    s = self.errq.get_nowait()
                except queue.Empty:
                    break
                self.take_line(s)
            while True:
                ev = self.q.get_nowait()
                k = ev[0]
                if k == "log":
                    self.take_line(ev[1])
                elif k == "prog":
                    self.pb.set(ev[1])
                    self.set_status(ev[2])
                elif k == "env":
                    self.py, self.installed, self.checked = ev[1], ev[2], True
                    self.update_engine_ui()
                    if not self._auto_fetch_tried:                    # mo ung dung ma chua co danh sach giong luu san: tu tai model 1 lan de lay du giong
                        self._auto_fetch_tried = True
                        if self.installed and not self.presets_cache and self.cur_src == SRC_VIENEU and not (self.busy or self.loading or self.installing):
                            self.log("Chưa có danh sách giọng có sẵn — tự tải model một lần để lấy đủ giọng.")
                            self.load_clicked()
                elif k == "card":
                    self.card = (ev[1], ev[2])
                    self.update_engine_ui()
                elif k == "gpu":
                    self.cfg["gpu"] = ev[1]
                    self.save()
                elif k == "loading":
                    self.loading = bool(ev[1])
                    self.update_engine_ui()
                elif k == "loaded":
                    self.loading = False
                    self.save_presets()
                    self.refresh_voice_list()
                    self.update_engine_ui()
                    if not self.busy:
                        self.set_status("Model sẵn sàng.")
                elif k == "loaderr":
                    self.loading = False
                    self.update_engine_ui()
                    self.set_status("Không tải được model: %s" % ev[1], RED)
                    self.log("Không tải được model: %s" % ev[1])
                elif k == "net":                                  # ket qua thu nhanh Microsoft / cap nhat edge-tts
                    self.netbusy = False
                    self.update_ms_ui()
                    self.update_az_ui()
                    self.set_status(ev[1], ev[2])
                    self.log(ev[1])
                elif k == "ms_voices":                            # danh sach giong Microsoft tai ve
                    self.netbusy = False
                    self.ms_live = ev[1]
                    try:
                        with open(self.p("ms_voices.json"), "w", encoding="utf-8") as f:
                            json.dump(ev[1], f, ensure_ascii=False)
                    except OSError:
                        pass
                    if self.cur_src == SRC_MS:
                        self.refresh_voice_list()
                    self.update_ms_ui()
                    self.update_az_ui()
                    cat = self.catalog(SRC_MS)
                    msg = "Đã tải danh sách giọng Microsoft: %d giọng, %d ngôn ngữ." % (len(ev[1]), len(cat))
                    self.set_status(msg, GREEN)
                    self.log(msg)
                elif k == "az_ok":                                # key Azure dung: luu key + vung + danh sach giong
                    self.netbusy = False
                    key, region, voices = ev[1], ev[2], ev[3]
                    self.cfg["az_key"], self.cfg["az_region"] = key, region
                    self.az_voices = voices
                    self.az_key_v.set("")
                    self.az_region_v.set(region)
                    try:
                        with open(self.p("azure_voices.json"), "w", encoding="utf-8") as f:
                            json.dump(voices, f, ensure_ascii=False)
                    except OSError:
                        pass
                    self.save()
                    self.update_az_ui()
                    if self.cur_src == SRC_AZ:
                        self.refresh_voice_list()
                    self.set_status("Azure dùng được: %d giọng (vùng %s). Đã lưu key." % (len(voices), region), GREEN)
                    self.log("Azure dùng được: %d giọng, vùng %s." % (len(voices), region))
                elif k == "az_err":
                    self.netbusy = False
                    self.update_az_ui()
                    self.set_status("Azure: " + ev[1], RED)
                    self.log("Azure: " + ev[1])
                    messagebox.showerror("Azure TTS V1", ev[1], parent=self)
                elif k == "setup":
                    self.installing = False
                    self.pb.set(100 if ev[1] else 0)
                    self.checked = False
                    self.update_engine_ui()
                    self.check_env()
                    self.set_status(ev[2], GREEN if ev[1] else RED)
                    self.log(ev[2])
                    if not ev[1]:
                        messagebox.showerror("Cài đặt chưa xong", ev[2], parent=self)
                elif k == "done":
                    self.busy = False
                    self.loading = False
                    self.update_engine_ui()
                    self.update_ms_ui()
                    self.update_az_ui()
                    self.set_status(ev[2], GREEN if ev[1] else (RED if ev[2].startswith("Lỗi") else ORANGE))
                    self.log(ev[2])
                    if ev[1]:
                        self.pb.set(100)
                        if self.preview_mode:
                            try:
                                os.startfile(ev[1])
                            except AttributeError:
                                subprocess.Popen(["xdg-open", ev[1]])
        except queue.Empty:
            pass
        self.animate_setup()
        self.after(150, self.pump)

    # ------------------------------------------------------------ vong doi tab
    @property
    def is_busy(self):
        return bool(self.busy or self.loading or self.installing)

    def on_show(self):
        if self.source == SRC_VIENEU and not self.is_busy:
            self.check_env()
        elif self.source == SRC_MS:
            self.update_ms_ui()
            try:
                from . import edgeupdate
                edgeupdate.check_async(lambda m: self.q.put(("log", m)))      # kiem tra ngam bản edge-tts moi (toi da 1 lan / 6 gio)
            except Exception:
                pass

    def on_wheel(self, e):
        self.vs.on_wheel(e)

    def can_close(self):
        if not (self.busy or self.installing):
            return True
        return messagebox.askyesno("Trình đọc văn bản đang chạy", "Trình đọc văn bản đang %s.\nThoát sẽ DỪNG việc này.\n\nVẫn thoát?" % ("cài đặt" if self.installing else "đọc"), parent=self)

    def shutdown(self):
        self.stop_ev.set()
        self.eng.stop()
        self.save()

    def save(self):
        self.cfg.update(source=self.source, engine=self.eng_v.get(), int8=bool(self.int8.get()), voice=self.sel.get(SRC_VIENEU, ""), ms_voice=self.sel.get(SRC_MS, ""),
                        az_voice=self.sel.get(SRC_AZ, ""), ms_lang=self.sel_lang.get(SRC_MS, ""), az_lang=self.sel_lang.get(SRC_AZ, ""), volume=int(round(float(self.vol.get()))), sgap=self.sgap.get(), gap=self.gap.get(), comma=self.comma.get(), folder=self.folder.get(),
                        name=self.name.get(), mp3=bool(self.mp3.get()), speed=int(round(float(self.speed.get()))), auto=bool(self.autoname.get()))
        try:
            with open(self.p("settings.json"), "w", encoding="utf-8") as f:
                json.dump(self.cfg, f, ensure_ascii=False, indent=2)
        except OSError:
            pass

    def on_hide(self):
        self.save()
