# -*- coding: utf-8 -*-
"""Auto Studio - doc van ban / tep SRT bang giong CapCut, chen vao project CapCut, tu can chinh video theo loi doc."""
import os, sys, re, json, time, copy, shutil, queue, threading, tempfile, subprocess, collections
import osx
osx.install()                                   # macOS: PATH Homebrew + os.startfile (Windows giu nguyen)
import hidewin
hidewin.install()                               # Windows: moi tien trinh con (ffmpeg, powershell...) chay an, khong bat cua so console

if __name__ == "__main__" and len(sys.argv) == 3 and sys.argv[1] == "--edit-smoke":
    from edit_smoke import main as edit_smoke_main
    edit_smoke_main(sys.argv[2])
    sys.exit(0)

if sys.stdout is None:
    sys.stdout = open(os.devnull, "w")
if sys.stderr is None:
    sys.stderr = open(os.devnull, "w")
if __name__ == "__main__" and "--tu-dung-task" in sys.argv:     # tien trinh con cua ✨ Tu dung (Edit): phan tinh nang chay rieng, sap thi app van song (xem edit_autoedit_job.py)
    import edit_autoedit_job
    sys.exit(edit_autoedit_job.main(sys.argv))
if __name__ == "__main__" and "--hub-task" in sys.argv:           # tien trinh con cua tab 'Tai du lieu can thiet' (tai mo hinh AI, dung duoc giua chung) - khong mo giao dien
    import datahub.worker
    sys.exit(datahub.worker.main(sys.argv))
if __name__ == "__main__" and "--hub-install-all" in sys.argv:    # Setup.exe goi luc cai: tai het du lieu can thiet, khong mo giao dien, ghi tien do ra tep
    import datahub.installall
    sys.exit(datahub.installall.main(sys.argv))
if __name__ == "__main__" and "--selftest" not in sys.argv and "--startup-smoke" not in sys.argv:  # CHI MO MOT cua so: mo lan nua thi bao 'da mo roi' roi thoat (xem singleinst.py)
    import singleinst
    singleinst.guard(wait=20.0 if "--after-restart" in sys.argv else 1.5)
try:
    import ctypes
    ctypes.windll.shcore.SetProcessDpiAwareness(1)
except Exception:
    pass

import tkinter as tk
from tkinter import ttk, filedialog, messagebox

# THANH LOADING luc mo chuong trinh: hien NGAY (truoc ca luc nap thu vien) de khong con cua so trang tinh; cac buoc nap ben duoi bao tien do cho no.
_BOOT = None
if __name__ == "__main__" and "--selftest" not in sys.argv and not os.environ.get("AUTOSTUDIO_NOSPLASH"):
    try:
        import splash
        import appinfo as _ai
        _BOOT = splash.Splash(None, _ai.NAME, _ai.VERSION, "Đang nạp thư viện…")
        if not _BOOT.ok:
            _BOOT = None
    except Exception:
        _BOOT = None


def _boot(pct, text):
    if _BOOT is not None:
        _BOOT.step(pct, text)


_boot(6, "Đang nạp thư viện…")
import appinfo, suite, tabs, audio, textplan, jobs, projects, conwin, align, gop, tools, voicefx, blurfx, blurui, speakers, engine as eng
import vieneu_voices
import chatterbox_tts
_boot(22, "Đang nạp công cụ…")
import local_align, edit_style, workdir
import looks as L, substyle, donate, licensing, licensepage, themepage      # licensepage: tab Ban quyen (nap qua tabs.py) - import tinh de Nuitka dong goi
import exitdlg, procutil                                          # hop thoai «Thoat han» khi bam X + tat het tien trinh con
import splash                                                     # thanh Loading (man hinh khoi dong, tam che «Dang tai…» khi mo tab, o bao tai model)
_boot(34, "Đang nạp giao diện…")
from engine import Cancelled, DATA
from theme import *
import theme
from ninhdon import rounded as RF                                # o chon / o nhap / o so bo tron (dung chung voi tab Trinh doc van ban)
from ninhdon import cloneproxy as CLONEP                         # doc giong ★ (clone) cho Long tieng SRT
_boot(40, "Đang chuẩn bị cửa sổ…")

APP_DIR = audio.APP_DIR
LocalVoice = collections.namedtuple("LocalVoice", "voice_type display_name lang")      # muc ★ / VieNeu trong o «Giong»
SETTINGS = os.path.join(DATA, "settings.json")
LANG_NAMES = {"vi-VN": "Tiếng Việt", "en-US": "Tiếng Anh (Mỹ)", "ja-JP": "Tiếng Nhật", "zh-CN": "Tiếng Trung", "es-ES": "Tiếng Tây Ban Nha", "th-TH": "Tiếng Thái",
              "id-ID": "Tiếng Indonesia", "pt-BR": "Tiếng Bồ Đào Nha (Brazil)", "fr-FR": "Tiếng Pháp", "de-DE": "Tiếng Đức", "ko-KR": "Tiếng Hàn"}
MODES = [("insert", "Chèn vào project đã chọn"), ("new", "Tạo project mới"), ("none", "Chỉ xuất file audio")]
XL_MODES = [("both", "Chữ + giọng"), ("audio", "Chỉ giọng"), ("text", "Chỉ chữ")]
XL_HINT = {"both": "Đọc giọng và thêm phụ đề (chữ) từ SRT vào project.", "audio": "Chỉ đọc giọng, không thêm chữ.",
           "text": "Chỉ thêm phụ đề (chữ) từ SRT — KHÔNG đọc giọng, không cần mạng / ffmpeg."}
CARD_W, CARD_H, COVER_W, COVER_H = 168, 150, 156, 88
# cac chang cua tung dai tien do: (moc %, ten)
ST_TEXT = [(0, "Tạo giọng"), (100, "Ghi file")]
ST_SRT = [(0, "Tạo giọng"), (80, "Khớp giờ"), (85, "Ghi file"), (99, "Chèn CapCut")]
ST_SUBS = [(0, "Đọc SRT"), (30, "Chèn CapCut")]
ST_ALIGN = [(0, "Phân tích"), (5, "Đọc sóng âm"), (50, "Tìm điểm cắt"), (80, "Cắt & chỉnh tốc độ")]
ST_CLEAR = [(0, "Quét project"), (40, "Dọn track"), (90, "Ghi lại")]
ST_TIDY = [(0, "Quét thư mục"), (60, "Xóa audio")]
ST_GOP = [(0, "Phân tích"), (2, "Gộp giọng"), (35, "Render video"), (96, "Ghi project")]
ST_UNDO = [(0, "Khôi phục")]
# LAN CHAY: moi lan toi da 1 viec, cac lan chay SONG SONG voi nhau. lan -> (ten viec, ten dai tien do duoi muc / None)
LANES = {
    "text": ("Đọc văn bản", "ĐỌC VĂN BẢN"),
    "srt": ("Lồng tiếng SRT", "LỒNG TIẾNG THEO SRT"),
    "proj": ("Project CapCut", "CĂN CHỈNH & DỌN PROJECT"),
    "voice": ("Giọng thử / kết nối", None),
    "tools": ("Tải ffmpeg", None),
}

if os.name == "nt":
    _oi = subprocess.Popen.__init__

    def _pi(self, *a, **k):
        k["creationflags"] = k.get("creationflags", 0) | 0x08000000
        _oi(self, *a, **k)
    subprocess.Popen.__init__ = _pi


DEFAULT_FONT = "Mặc định (phông hệ thống của CapCut)"


def short(name, n=22):
    name = (name or "").strip()
    return name if len(name) <= n else name[:n - 1] + "…"


def fnum(var, default, lo=None, hi=None):
    try:
        v = float(str(var.get()).replace(",", ".").strip())
    except Exception:
        v = default
    if lo is not None:
        v = max(lo, v)
    if hi is not None:
        v = min(hi, v)
    return v


class Job:
    """Mot viec dang chay nen. Moi viec co: co dung RIENG (stop), may TTS RIENG (engine), vach tien do rieng -> dung 1 viec khong anh huong viec khac."""

    def __init__(self, app, lane, title, preview=False, proj=None):
        self.app, self.lane, self.title, self.preview, self.proj = app, lane, title, preview, proj
        self.stop = threading.Event()
        self.cancel = self.stop.is_set
        self.engine = None
        self.pct, self.finished = 0.0, False

    def prog(self, pct, text):
        self.app.q.put(("prog", self, pct, text))

    def log(self, s):
        self.app.q.put(("log", "[%s] %s" % (self.title, s)))

    def call(self, fn):
        self.app.q.put(("call", fn))

    def done(self, result, msg, color=None):
        """Bao viec xong. result truthy = thanh cong (voi 'Nghe thu' la duong dan file de phat). Chi tinh lan goi dau tien."""
        if not self.finished:
            self.finished = True
            self.app.q.put(("done", self, result, msg, color))

    def ask(self, title, text, kind="yesno"):
        """Hoi nguoi dung tu luong nen (hop thoai hien o luong chinh; moi luc chi 1 hop thoai du nhieu viec cung hoi). True/False (yesnocancel: True/False/None)."""
        default = None if kind == "yesnocancel" else False
        while not self.app.ask_lock.acquire(timeout=0.2):
            if self.stop.is_set():
                return default
        try:
            ev, box = threading.Event(), {}

            def show():
                try:
                    self.app.lift()
                    self.app.attributes("-topmost", True)
                    self.app.after(300, lambda: self.app.attributes("-topmost", False))
                    f = messagebox.askyesnocancel if kind == "yesnocancel" else messagebox.askyesno
                    box["r"] = f(title, text, parent=self.app)
                except Exception:
                    box["r"] = default
                ev.set()
            self.app.q.put(("call", show))
            while not ev.wait(0.2):
                if self.stop.is_set():
                    return default
            return box.get("r")
        finally:
            self.app.ask_lock.release()


_MS_FETCHING = False


def _low_first(s):
    """«Giọng VieNeu» -> «giọng VieNeu» (chi ha chu dau, giu ten rieng)."""
    return s[:1].lower() + s[1:]

class App(tk.Tk):
    def __init__(self):
        global _BOOT
        if _BOOT is not None:                                     # chuyen tu splash 'nap thu vien' sang splash tren cua so chinh (gan nhu khong chop)
            _BOOT.close()
            _BOOT = None
        super().__init__()
        osx.tk_scaling(self)                                      # macOS: co chu theo 96 dpi nhu Windows
        self._spl = None
        if "--selftest" not in sys.argv and not os.environ.get("AUTOSTUDIO_NOSPLASH"):
            try:
                self.attributes("-alpha", 0.0)                    # cua so chinh TRONG SUOT cho den khi dung xong (khong con khung trang trong luc dang dung giao dien)
                self._spl = splash.Splash(self, appinfo.NAME, appinfo.VERSION, "Đang đọc cấu hình…")
                self._spl.step(45)
                if not self._spl.ok:
                    self._spl = None
            except Exception:
                self._spl = None
        self.title("%s %s — %s" % (appinfo.NAME, appinfo.VERSION, appinfo.TAGLINE))
        _sw = self.winfo_screenwidth()
        _w = min(1330, _sw - 30) if osx.IS_MAC else 1330
        _h = max(640, min(960, self.winfo_screenheight() - 90))
        if osx.IS_MAC:
            self.geometry("%dx%d" % (_w, _h))
        else:                                                     # Windows: tu dat o GIUA vung lam viec (khong de he dieu hanh xep lech xuong duoi, tran khoi man hinh)
            _w, _h, _x, _y = osx.fit_window(_w, _h, osx.work_area(_sw, self.winfo_screenheight()))
            self.geometry("%dx%d+%d+%d" % (_w, _h, _x, _y))
        self.minsize(min(1200, _w), 620)
        self.configure(bg=BG)
        ico = os.path.join(APP_DIR, appinfo.SLUG.lower() + ".ico")
        if os.name == "nt" and os.path.isfile(ico):
            try:
                self.iconbitmap(ico)
                self.iconbitmap(default=ico)  # same app icon on new dialogs
            except Exception:
                pass
        self.q = queue.Queue()
        self.running, self.waiting, self.pills = {}, {}, {}           # lan -> Job dang chay | lan -> viec dang cho tai ffmpeg | Job -> vien o chan trang
        self.ask_lock, self.lane_btns = threading.Lock(), {}
        self.engine = eng.Engine()                                    # chi doc danh sach giong; moi viec co engine rieng (xem launch)
        self.cfg = {"lang": "vi-VN", "voice": "", "rate": 1.0, "workers": 3, "trim": True, "sgap": "0.35", "gap": "0.8", "comma": "0.15", "fmt": "mp3",
                    "folder": os.path.join(os.path.expanduser("~"), "Documents", appinfo.NAME), "name": "", "auto": True, "srt": "", "drafts": projects.default_drafts_dir(),
                    "project": "", "mode": "insert", "mingap": "0.05", "split": True, "subs": False, "srtfolder": "", "limit": "250",
                    "pitch": 0.0, "pitchlink": True, "vfx_scene": "", "vfx_tone": "", "vol_tts": 100.0, "vol_src": 100.0, "db_tts": None, "db_src": None, "vspeed": 1.0, "subfont": "", "subsize": "5", "minvspeed": "0.1", "alignlate": "0",
                    "ptab": "srt", "xlmode": "", "covertype": "blur", "looks": None, "look": "", "subx": "0.00", "suby": "-0.80", "cover": None,
                    "update_auto": True, "update_url": "", "update_asked": "", "ttsmode": "sami"}
        self.load_cfg()
        self.fix_cfg()
        self._boot_step(52, "Đang dựng giao diện…")
        self._cfg_saved = None
        self.vlist, self.projs, self.cards, self.covers, self.sel_proj, self.cues = [], [], {}, {}, None, []
        self.cjk_hits, self.strips = [], {}
        self._scanning = set()                                    # ngon ngu dang duoc tu thu giong (nen)
        self._closing = False
        eng.BOOK.on_change = self._book_changed                   # CapCut nhan / tu choi them 1 giong -> nap lai danh sach giong
        self.sub, self.tab, self.nav = None, "tts", {}            # sub = Host cua cac tab Dich phu de / Lay sub (chi tao khi bam vao lan dau)
        self._restart = False                                     # True khi dang 'Khoi dong lai' (xem restart())
        self._exit_fn = None                                      # ham chay SAU khi cua so da dong (vd mo script cap nhat) - xem exit_then()
        self.update_ready = False                                 # da biet co ban moi -> thanh ben hien 'co ban moi'
        self.views = {}                                           # khoa tab -> PluginView (cong cu nap tu goi ngoai: xem tabs.py), tao khi bam vao lan dau
        apply_scaling(self)                                       # co chu (tab Giao dien): phai truoc khi dung bat cu widget nao
        setup_style(self)
        RF.setup_styles(self)
        self.build()
        self._boot_step(80, "Đang nạp danh sách giọng…")
        self.apply_tts_cfg(False)
        self.engine = eng.Engine()                                  # theo cach doc da luu (Tu dong / SAMI / Cu)
        self.refresh_voices()
        self._boot_step(94, "Sắp xong…")
        self.after(1200, self.auto_scan)                              # tu thu cac giong CapCut o nen (khong can bam gi)
        self.after(100, self.refresh_projects)
        self.after(150, self.poll)
        self.after(50, lambda: dark_titlebar(self))
        self.protocol("WM_DELETE_WINDOW", self.on_close)
        self.after(400, self.startup_tasks)
        self.after(300, self.license_gate)
        self.after(2500, self.auto_update_check)
        self.after(15000, self.autosave)
        self.after(1500, self.nav_tick)
        self.after(3000, self.clear_voice_samples)                    # xoa file nghe thu con lai tu lan truoc
        self._boot_done()

    def _boot_step(self, pct, text):
        if self._spl is not None:
            self._spl.step(pct, text)

    def _boot_done(self):
        """Dung xong giao dien: bo trong suot cua so chinh + dong thanh Loading."""
        spl, self._spl = self._spl, None
        try:
            if spl is not None:
                spl.step(100, "Xong")
            self.update_idletasks()
            self.attributes("-alpha", 1.0)
        except Exception:
            pass
        if spl is not None:
            spl.close()

    # ------------------------------------------------------------ giao dien
    def check(self, parent, text, var):
        return Switch(parent, text, var)

    # ------------------------------------------------------------ thanh ben: 3 tab rieng
    def build_sidebar(self):
        side = tk.Frame(self, bg=PANEL, width=int(232 * FONT_SCALE))
        side.pack(side="left", fill="y")
        side.pack_propagate(False)
        self.side = side
        tk.Frame(self, bg=BORDER, width=1).pack(side="left", fill="y")
        b = tk.Frame(side, bg=PANEL)
        b.pack(fill="x", padx=16, pady=(18, 6))
        self.side_head = b
        logo(b, 40, PANEL).pack(side="left")
        self.side_toggle = tk.Canvas(b, width=30, height=26, bg=PANEL, highlightthickness=0, bd=0, cursor="hand2")      # nut thu gon / mo rong thanh ben: hai mui ten chay theo huong se di (nho cho lan sau)
        self.side_toggle.pack(side="right")
        self.side_toggle.bind("<Button-1>", lambda e: self.set_side_compact(not self.cfg.get("side_compact")))
        self.side_toggle.bind("<Enter>", lambda e: self._side_arrow(hover=True))
        self.side_toggle.bind("<Leave>", lambda e: self._side_arrow(hover=False))
        self._side_phase = 0
        self._side_hover = False
        self.after(10, self._side_arrow)
        self.after(150, self._side_tick)
        t = tk.Frame(b, bg=PANEL)
        t.pack(side="left", padx=(10, 0))
        self.side_title = t
        tk.Label(t, text=appinfo.NAME, bg=PANEL, fg=TEXT, font=(osx.UI, 15, "bold")).pack(anchor="w")
        tk.Label(t, text="v" + appinfo.VERSION, bg=SOFT, fg=TAG_FG, font=(osx.UI, 8, "bold"), padx=7, pady=0).pack(anchor="w", pady=(2, 0))

        self.side_groups = []

        def group(name):
            g = tk.Label(side, text=name, bg=PANEL, fg=DIM, font=(osx.UI, 8, "bold"))
            g._name = name
            g.pack(anchor="w", padx=18, pady=(18, 5))
            self.side_groups.append(g)
        for gname, items in tabs.groups():
            group(gname)
            for t in items:
                it = NavItem(side, t.label, lambda k=t.key: self.show_tab(k))
                it.pack(fill="x")
                self.nav[t.key] = it
        self.side_extra = [NavItem(side, "✨  Có gì mới", self.show_changes), NavItem(side, donate.MENU_LABEL, lambda: donate.show(self))]
        for it in self.side_extra:
            it.pack(fill="x")
        self.lb_ram = tk.Label(side, text="", bg=PANEL, fg=MUTED, font=FONTS)
        self.lb_ram.pack(side="bottom", anchor="w", padx=18, pady=(0, 12))
        self.lb_lic = tk.Label(side, text="", bg=PANEL, fg=MUTED, font=FONTS, cursor="hand2")
        self.lb_lic.pack(side="bottom", anchor="w", padx=18, pady=(0, 4))
        self.lb_lic.bind("<Button-1>", lambda e: self.show_tab("license"))
        if self.cfg.get("side_compact"):
            self.set_side_compact(True, save=False)
        self.main = tk.Frame(self, bg=BG)
        self.main.pack(side="left", fill="both", expand=True)
        self.tts_area = tk.Frame(self.main, bg=BG)                     # tab Long tieng CapCut
        self.sub_area = tk.Frame(self.main, bg=BG)                     # cac tab Dich phu de / Lay sub / Du lieu (trang SubVoice)
        self.sub_bar = tk.Label(self.sub_area, text="", bg=PANEL, fg=MUTED, font=FONTS, anchor="w", padx=12, pady=4)
        self.sub_bar.pack(side="bottom", fill="x")
        self.sub_content = tk.Frame(self.sub_area, bg=BG)
        self.sub_content.pack(side="top", fill="both", expand=True)
        self.tts_area.pack(fill="both", expand=True)
        self.nav["tts"].set_active(True)

    def _side_arrow(self, hover=None):
        """Ve nut thu gon: nen bo tron + hai mui ten (« khi dang mo, » khi dang thu gon) dich nhe qua lai cho de thay."""
        if hover is not None:
            self._side_hover = hover
        c = getattr(self, "side_toggle", None)
        if c is None:
            return
        try:
            c.delete("all")
            on = bool(self.cfg.get("side_compact"))
            hv = self._side_hover
            rrect(c, 1, 1, 29, 25, 7, fill=ACCENT if hv else SOFT, outline="")
            d = (1, -1)[0 if on else 1]                   # huong chay: phai khi mo rong, trai khi thu gon
            off = (0, 1, 2, 3, 2, 1)[self._side_phase % 6] * d
            col = "#ffffff" if hv else TEXT
            for i in (0, 1):
                x = 10 + i * 7 + off
                if on:
                    c.create_line(x - 3, 8, x + 2, 13, x - 3, 18, fill=col, width=2.2, capstyle="round", joinstyle="round")
                else:
                    c.create_line(x + 2, 8, x - 3, 13, x + 2, 18, fill=col, width=2.2, capstyle="round", joinstyle="round")
        except tk.TclError:
            pass

    def _side_tick(self):
        """Hai mui ten chay qua lai cham (moi 0,16 giay ve lai mot nut nho: rat nhe)."""
        self._side_phase += 1
        self._side_arrow()
        try:
            self.after(160, self._side_tick)
        except tk.TclError:
            pass

    def set_side_compact(self, on, save=True):
        """Thu gon thanh ben trai chi con bieu tuong (de trinh Edit rong hon) / mo rong lai; nho lua chon cho lan mo app sau."""
        on = bool(on)
        self.cfg["side_compact"] = on
        try:
            self.side.configure(width=int((84 if on else 232) * FONT_SCALE))
            if on:
                self.side_title.pack_forget()
                self.side_head.pack_configure(padx=6)
            else:
                self.side_title.pack(side="left", padx=(10, 0))
                self.side_head.pack_configure(padx=16)
            self._side_arrow()
            for g in self.side_groups:
                g.configure(text="" if on else g._name)
            for it in list(self.nav.values()) + list(getattr(self, "side_extra", [])):
                it.set_compact(on)
            for lb in (getattr(self, "lb_ram", None), getattr(self, "lb_lic", None)):
                if lb is not None:
                    if on:
                        lb.pack_forget()
                    elif not lb.winfo_manager():
                        lb.pack(side="bottom", anchor="w", padx=18, pady=(0, 12) if lb is self.lb_ram else (0, 4))
        except tk.TclError:
            pass
        if save:
            try:
                self.save_cfg()
            except Exception:
                pass

    def open_suite(self):
        """Nap phan Dich phu de / Lay sub (lan dau bam vao tab). False neu khong nap duoc."""
        if self.sub is not None:
            return True
        if not suite.prepare():
            eng.log("Khong nap duoc SubVoice:\n" + suite._READY["err"])
            messagebox.showerror(appinfo.NAME, "Không nạp được phần Dịch phụ đề / Lấy sub:\n\n%s" % suite._READY["err"][-1200:], parent=self)
            return False
        from subvoice import ui as svui
        svui.setup_style(self)
        svui.install_dialog_parent(self)
        self.sub = suite.Host(self, self.sub_content)
        self.sub.bar = self.sub_bar
        return True

    def view(self, key):
        """PluginView cua tab nap tu goi ngoai (None neu la tab co san hoac khong biet)."""
        t = tabs.get(key)
        if t is None or t.source in ("builtin", "suite"):
            return None
        if key not in self.views:
            self.views[key] = tabs.PluginView(self, t)
        return self.views[key]

    def leave_tab(self, key):
        """Roi tab hien tai (viec dang chay o do van chay tiep)."""
        if key == "tts":
            self.tts_area.pack_forget()
            return
        v = self.views.get(key)
        if v is not None:
            v.hide()
        else:
            if self.sub is not None:
                self.sub.hide()
            self.sub_area.pack_forget()

    def lic_ok(self, key):
        """Tab nay co duoc mo khong (ban quyen). Loi trong phan ban quyen -> cho phep (khong khoa nham nguoi dung)."""
        try:
            return licensing.allowed(key)
        except Exception as e:
            eng.log("Loi kiem tra ban quyen: %s" % e)
            return True

    def show_tab(self, key):
        """Chuyen tab. Viec dang chay o tab cu van chay tiep. Cong cu het dung thu / het han key -> chuyen sang tab Ban quyen."""
        if tabs.get(key) is None:
            return
        want = key
        if not self.lic_ok(key):
            self._lic_want = key
            key = "license"
        if key == self.tab:
            if key == "license":
                self._license_notice(want)
            return
        v = self.view(key)
        if v is not None:
            if not v.load():
                eng.log("Khong nap duoc tab %s:\n%s" % (key, v.err))
                messagebox.showerror(appinfo.NAME, "Không mở được tab «%s»:\n\n%s" % (tabs.get(key).label.strip(), v.err.strip()[-1200:]), parent=self)
                return
        elif key != "tts" and not self.open_suite():
            return
        self.leave_tab(self.tab)
        if key == "tts":
            self.tts_area.pack(fill="both", expand=True)
        elif v is not None:
            v.show()
        else:
            self.sub_area.pack(fill="both", expand=True)
            self.sub.show(key)
        self.tab = key
        for k, it in self.nav.items():
            it.set_active(k == key)
        if key == "license":
            self._license_notice(want)

    def _license_notice(self, want):
        """Dong canh bao tren tab Ban quyen: cong cu nao vua bi khoa."""
        try:
            pg = self.views["license"].page
            if want != "license" and tabs.get(want) is not None:
                pg.set_notice("Không mở được «%s»: %s" % (tabs.get(want).label.strip(), "cần key bản quyền (đã hết thời gian dùng thử / hết hạn)."))
            else:
                pg.set_notice("")
            pg.refresh()
        except Exception:
            pass

    def refresh_license_label(self, s=None):
        try:
            s = s or licensing.status(persist=False)
            self.lb_lic.configure(text=s["short"], fg={"good": GREEN, "warn": ORANGE, "bad": RED}.get(s["level"], MUTED))
        except Exception:
            pass

    def license_gate(self):
        """Luc mo chuong trinh + moi phut: cap nhat dong trang thai, khoa tab dang mo neu het han."""
        try:
            s = licensing.status()
            self.refresh_license_label(s)
            if not licensing.allowed(self.tab):
                self.show_tab(self.tab)
        except Exception as e:
            eng.log("Loi kiem tra ban quyen: %s" % e)
        self.after(60000, self.license_gate)

    def license_changed(self):
        """Tab Ban quyen vua kich hoat key: cap nhat dong trang thai, tu mo lai cong cu nguoi dung vua bam."""
        self.refresh_license_label()
        want = getattr(self, "_lic_want", None)
        if want and self.tab == "license" and self.lic_ok(want):
            self._lic_want = None
            self.after(1800, lambda: self.show_tab(want) if self.tab == "license" else None)

    def nav_tick(self):
        """Cham 'dang chay' o thanh ben + RAM."""
        try:
            self.nav["tts"].set_busy(bool(self.running or self.waiting))
            if self.sub is not None:
                for k in ("translate", "asr", "asrbili", "extract"):
                    self.nav[k].set_busy(self.sub.busy(k))
            for k, v in self.views.items():
                self.nav[k].set_busy(v.busy())
            if self.update_ready and "update" in self.nav and not (self.views.get("update") is not None and self.views["update"].busy()):
                self.nav["update"].dot.configure(text="●  có bản mới", fg=ORANGE)
            self.lb_ram.configure(text=self.ram_text())
        except Exception:
            pass
        self.after(1500, self.nav_tick)

    def ram_text(self):
        try:
            from subvoice import memory
            p = memory.process_mb()
            return ("RAM đang dùng: %.0f MB" % p) if p is not None else ""
        except Exception:
            return ""

    def build(self):
        self.build_sidebar()
        root = self.tts_area                                          # trang "Long tieng CapCut" (noi dung cu cua chuong trinh) nam trong khung nay
        # ---- chan trang (luon thay): tien do chung + trang thai + nut dung
        ft = tk.Frame(root, bg=BG)
        ft.pack(side="bottom", fill="x", padx=18, pady=(2, 10))
        self.tray = tk.Frame(ft, bg=BG)                               # moi viec dang chay 1 vien (ten, %, nut dung); an khi roi
        self.fr = tk.Frame(ft, bg=BG)
        self.fr.pack(fill="x")
        self.status = tk.Label(self.fr, text="Sẵn sàng", bg=BG, fg=MUTED, font=FONT, anchor="w", justify="left")
        self.status.pack(side="left", fill="x", expand=True)
        Btn(self.fr, "📄  Xem log", self.open_log, kind="soft", pady=5).pack(side="right")
        self.btn_save = Btn(self.fr, "💾  Lưu cấu hình", self.save_now, kind="soft", pady=5)
        self.btn_save.pack(side="right", padx=(0, 8))
        self._save_flash = None
        self.stopall = Btn(self.fr, "■  Dừng tất cả", self.stop_all, kind="stop", pady=5, padx=16)      # chi hien khi co viec dang chay
        self.logbox = tk.Text(root, height=6, wrap="word", state="disabled", bg=INPUT, fg=MUTED, relief="flat", font=(osx.MONO, 9), highlightthickness=1, highlightbackground=BORDER, padx=8, pady=4)
        self.logbox.pack(side="bottom", fill="x", padx=18, pady=(0, 6))

        # ---- vung noi dung cuon doc
        outer = tk.Frame(root, bg=BG)
        outer.pack(fill="both", expand=True)
        self.cv = tk.Canvas(outer, bg=BG, highlightthickness=0)
        sb = RoundScroll(outer, command=self.cv.yview)
        self.cv.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        self.cv.pack(side="left", fill="both", expand=True)
        self.body = tk.Frame(self.cv, bg=BG)
        self._bw = self.cv.create_window((0, 0), window=self.body, anchor="nw")
        self.body.bind("<Configure>", lambda e: self.cv.configure(scrollregion=self.cv.bbox("all")))
        self.cv.bind("<Configure>", lambda e: self.cv.itemconfigure(self._bw, width=e.width))
        self.bind_all("<MouseWheel>", self._wheel)

        # ---- dau trang
        h = tk.Frame(self.body, bg=BG)
        h.pack(fill="x", padx=20, pady=(16, 6))
        t = tk.Frame(h, bg=BG)
        t.pack(side="left")
        tk.Label(t, text="Lồng tiếng CapCut", bg=BG, fg=TEXT, font=(osx.UI, 20, "bold")).pack(anchor="w")
        tk.Label(t, text="giọng CapCut theo SRT · chèn vào project · tự căn chỉnh video", bg=BG, fg=MUTED, font=FONT).pack(anchor="w")
        right = tk.Frame(h, bg=BG)
        right.pack(side="right")
        self.api_pill = tk.Frame(right, bg=PANEL2, highlightthickness=1, highlightbackground=BORDER)
        self.api_pill.pack(anchor="e")
        theme.round_corners(self.api_pill, PANEL2, BG, BORDER, 8)
        self.api_dot = tk.Canvas(self.api_pill, width=10, height=10, bg=PANEL2, highlightthickness=0)
        self.api_dot.pack(side="left", padx=(10, 0))
        self.api_state = tk.Label(self.api_pill, text="API CapCut · chưa kiểm tra", bg=PANEL2, fg=MUTED, font=FONTB, padx=8, pady=5)
        self.api_state.pack(side="left")
        self.set_api("API CapCut · chưa kiểm tra", DIM)
        # ---- cach doc giong (ngay duoi trang thai API): 1. SAMI (websocket, 1 cau / ket noi) | 2. Cu (common_task, gui theo lo 20 cau). Khong con 'Tu dong' (may nao bi chan van bi chan khi lui ve duong kia)
        mr = tk.Frame(right, bg=BG)
        mr.pack(anchor="e", pady=(8, 0))
        label(mr, "Cách đọc", MUTED).pack(side="left")
        self._ttsmode_labels = [("sami", "1. SAMI — 1 câu/kết nối, ít bị chặn"), ("common", "2. Cách cũ — gom lô 20 câu (cần mã máy, hay bị chặn)")]
        cur_m = self.cfg.get("ttsmode") if self.cfg.get("ttsmode") in ("sami", "common") else "sami"      # cài đặt cũ «Tự động» → SAMI
        self.v_ttsmode = tk.StringVar(value=dict(self._ttsmode_labels)[cur_m])
        self.c_ttsmode = self.rcombo(mr, self.v_ttsmode, [t for _, t in self._ttsmode_labels], width=44)
        self.c_ttsmode.pack(side="left", padx=(8, 0))
        self.c_ttsmode.bind("<<ComboboxSelected>>", lambda e: self.apply_tts_cfg(True))

        # ---- giong chung
        p = card(self.body, "♪", "Giọng đọc", "dùng cho cả hai mục bên dưới · chọn một giọng là nghe thử ngay")
        r = tk.Frame(p, bg=PANEL)
        r.pack(fill="x")
        label(r, "Ngôn ngữ", MUTED).pack(side="left")
        self.v_lang = tk.StringVar()
        self.c_lang = self.rcombo(r, self.v_lang, width=22)
        self.c_lang.pack(side="left", padx=(8, 16))
        self.c_lang.bind("<<ComboboxSelected>>", lambda e: self.fill_voices())
        label(r, "Nam/Nữ", MUTED).pack(side="left")
        self.v_sex = tk.StringVar(value=speakers.SEX_CHOICES[0])
        self.c_sex = self.rcombo(r, self.v_sex, list(speakers.SEX_CHOICES), width=7)
        self.c_sex.pack(side="left", padx=(8, 16))
        self.c_sex.bind("<<ComboboxSelected>>", lambda e: self.filter_voices())
        label(r, "Giọng", MUTED).pack(side="left")
        self.v_voice = tk.StringVar()
        self.c_voice = self.rcombo(r, self.v_voice, width=30)
        self.c_voice.pack(side="left", padx=8)
        self.c_voice.bind("<<ComboboxSelected>>", lambda e: self.pick_preview(self.cur_voice()))
        self.btn_prev = Btn(r, "▶  Nghe thử", self.preview_voice, kind="soft", pady=5)
        self.btn_prev.pack(side="left", padx=(6, 6))
        self.btn_api = Btn(r, "🔌  Kiểm tra kết nối", self.check_api, kind="soft", pady=5)
        self.btn_api.pack(side="left")
        self.lane_btns["voice"] = [self.btn_prev, self.btn_api]
        r = tk.Frame(p, bg=PANEL)
        r.pack(fill="x", pady=(8, 0))
        Btn(r, "＋ Thêm giọng clone", self.add_clone_here, kind="soft", pady=4).pack(side="left")
        label(r, "Giọng ★ clone và VieNeu nằm ở đầu danh sách «Giọng»", MUTED, FONTS).pack(side="left", padx=10)
        # ---- bang chinh nhu CapCut: Toc do / Vol (dB) / Doi cao do  -> ap THANG len tung clip audio trong project (CapCut hien dung so nay)
        r = tk.Frame(p, bg=PANEL)
        r.pack(fill="x", pady=(12, 0))
        label(r, "Audio giọng đọc", TEXT, FONTB, width=15, anchor="w").pack(side="left")
        label(r, "Tốc độ", MUTED).pack(side="left")
        self.v_rate = tk.StringVar(value=("%.2f" % float(self.cfg["rate"])))
        self.step_entry(r, self.v_rate, 0.05, 0.5, 2.5, "%.2f").pack(side="left", padx=(6, 14))
        label(r, "Vol (dB)", MUTED).pack(side="left")
        self.v_adb = tk.StringVar(value=self.db_cfg("db_tts"))
        self.step_entry(r, self.v_adb, 0.5, -60, 15.9, "%.1f").pack(side="left", padx=(6, 14))
        self.v_plink = tk.BooleanVar(value=bool(self.cfg.get("pitchlink", True)))
        self.check(r, "Đổi cao độ", self.v_plink).pack(side="left")
        Btn(r, "🔍 Kiểm tra", self.check_pitch, kind="soft", pady=3, padx=10, font=FONTS).pack(side="left", padx=(10, 0))
        r = tk.Frame(p, bg=PANEL)
        r.pack(fill="x", pady=(8, 0))
        label(r, "Video gốc", TEXT, FONTB, width=15, anchor="w").pack(side="left")
        label(r, "Tốc độ", MUTED).pack(side="left")
        self.v_vspd = tk.StringVar(value=("%.2f" % self.vspeed_cfg()))
        self.step_entry(r, self.v_vspd, 0.05, 0.1, 4.0, "%.2f").pack(side="left", padx=(6, 14))
        label(r, "Vol (dB)", MUTED).pack(side="left")
        self.v_sdb = tk.StringVar(value=self.db_cfg("db_src"))
        self.step_entry(r, self.v_sdb, 0.5, -60, 15.9, "%.1f").pack(side="left", padx=(6, 14))
        label(p, "Tốc độ giọng được áp khi chuyển sang Edit. «Đổi cao độ» bật thì cao độ thay theo tốc độ; tắt thì giữ tông giọng. Gõ số hoặc bấm ↑ ↓ trong ô. "
                 "Video gốc: khi gửi sang Edit, tốc độ khác 1.00 áp vào một clip gốc chưa cắt, không dựng lại video. Các đoạn đã cắt được giữ nguyên. "
                 "Chỉ đặt tốc độ này khi SRT lấy theo tốc độ đó mà anh chưa xuất video đã đổi tốc độ. Vol 0 = giữ nguyên, -60 = tắt tiếng gốc.",
              MUTED, FONTS, wraplength=980, justify="left").pack(anchor="w", pady=(6, 0))
        r = tk.Frame(p, bg=PANEL)
        r.pack(fill="x", pady=(12, 0))
        self.v_trim = tk.BooleanVar(value=bool(self.cfg["trim"]))
        self.check(r, "Cắt lặng đầu/cuối mỗi câu", self.v_trim).pack(side="left")
        label(r, "Nghỉ nhẹ ở dấu phẩy (s)", MUTED).pack(side="left", padx=(18, 0))
        self.v_comma = tk.StringVar(value=str(self.cfg["comma"]))
        self.rentry(r, self.v_comma, 5).pack(side="left", padx=(8, 4))
        label(r, "0 = tắt. Vế quá ngắn không bị tách.", MUTED).pack(side="left")
        # ---- hieu ung giong CapCut (bo loc giong + nhan vat giong): quet tu pycapcut, gan vao audio khi chen vao project
        self.vfx_items = voicefx.with_local(projects.list_voice_effects())
        r = tk.Frame(p, bg=PANEL)
        r.pack(fill="x", pady=(12, 0))
        if self.vfx_items:
            self.vfx_labels = {g: [voicefx.NONE_LABEL] + voicefx.labels(self.vfx_items, g) for g in ("scene", "tone")}
            self.v_vfx, self.c_vfx = {}, {}
            label(r, "Hiệu ứng audio sau khi đọc:", MUTED).pack(side="left", padx=(0, 10))
            for g in ("scene", "tone"):
                label(r, voicefx.GROUP_NAME[g], MUTED).pack(side="left", padx=(0 if g == "scene" else 14, 0))
                cur = voicefx.label_of(self.vfx_items, str(self.cfg.get("vfx_" + g) or "")) or voicefx.NONE_LABEL
                self.v_vfx[g] = tk.StringVar(value=cur)
                cb = self.rcombo(r, self.v_vfx[g], self.vfx_labels[g], width=26, state="normal")
                cb.pack(side="left", padx=(8, 0))
                cb.bind("<KeyRelease>", lambda e, g=g: (self.vfx_filter(g, e), self.vfx_conflict()))
                cb.bind("<<ComboboxSelected>>", lambda e, g=g: (self.c_vfx[g].configure(values=self.vfx_labels[g]), self.vfx_conflict()))
                self.c_vfx[g] = cb
            nsc = sum(1 for x in self.vfx_items if x["group"] == "scene")
            label(r, "%d bộ lọc · %d giọng (gõ để lọc, ★ = cần CapCut Pro)" % (nsc, len(self.vfx_items) - nsc), MUTED, FONTS).pack(side="left", padx=14)
            label(p, "Ngọt ngào có bản xử lý cục bộ khi chuyển sang Edit (tương tự, không phải bộ lọc gốc CapCut). Các hiệu ứng CapCut khác chỉ áp khi mở project CapCut. Chọn «Không» để giữ nguyên.",
                  MUTED, FONTS, wraplength=980, justify="left").pack(anchor="w", pady=(2, 0))
            self.l_vfxwarn = label(p, "", ORANGE, FONTS, wraplength=980, justify="left")
            self.l_vfxwarn.pack(anchor="w")
            self.vfx_conflict()
        else:
            self.vfx_labels, self.v_vfx, self.c_vfx = {}, {}, {}
            label(r, "Hiệu ứng giọng CapCut: bản thư viện pycapcut đang cài chưa có danh sách (cần pycapcut mới hơn) nên mục này tạm ẩn.", DIM, FONTS).pack(side="left")

        # ---- hai trang chuyen bang thanh tab: Long tieng theo SRT | Doc van ban
        tb = tk.Frame(self.body, bg=BG)
        tb.pack(fill="x", padx=20, pady=(12, 0))
        self.tabbar = tb
        self.v_ptab = tk.StringVar(value=self.cfg["ptab"])
        Seg(tb, [("srt", "🎬  Lồng tiếng theo SRT"), ("text", "📝  Đọc văn bản")], self.v_ptab).pack(side="left")
        label(tb, "hai chức năng riêng — chuyển qua lại, dùng chung giọng đọc ở trên", MUTED, FONTS).pack(side="left", padx=14)
        self.pg_srt, self.pg_text = tk.Frame(self.body, bg=BG), tk.Frame(self.body, bg=BG)
        self.build_page_text(self.pg_text)
        self.build_page_srt(self.pg_srt)
        tk.Frame(self.body, bg=BG, height=14).pack(side="bottom")
        self.v_ptab.trace_add("write", lambda *a: self.show_page(True))
        self.show_page()

    def show_page(self, reset=False):
        t = self.v_ptab.get()
        self.pg_srt.pack_forget()
        self.pg_text.pack_forget()
        (self.pg_srt if t == "srt" else self.pg_text).pack(fill="x", after=self.tabbar)
        if reset:
            self.update_idletasks()
            self.cv.yview_moveto(0)

    def build_page_text(self, pg):
        # ---- muc 1: van ban
        p = card(pg, 1, "Đọc văn bản", "dán chữ → ra file giọng nói")
        bar = tk.Frame(p, bg=PANEL)
        bar.pack(fill="x")
        label(bar, "Xuống dòng = sang đoạn mới · chèn [nghỉ 1.5s] để ngắt giữa chừng", MUTED, FONTS).pack(side="left")
        self.cnt = label(bar, "0 ký tự", MUTED, FONTS)
        self.cnt.pack(side="right", padx=(8, 0))
        Btn(bar, "Xóa", lambda: self.txt.delete("1.0", "end"), kind="soft", pady=3, padx=10, font=FONTS).pack(side="right", padx=4)
        Btn(bar, "📂 Mở .txt", self.open_txt, kind="soft", pady=3, padx=10, font=FONTS).pack(side="right")
        for s in ("2", "1", "0.5"):
            Btn(bar, "⏸ %ss" % s, lambda s=s: self.txt.insert("insert", " [nghỉ %ss] " % s), kind="soft", pady=3, padx=9, font=FONTS).pack(side="right", padx=2)
        tf = tk.Frame(p, bg=PANEL)
        tf.pack(fill="x", pady=(8, 0))
        sb2 = RoundScroll(tf)
        self.txt = textbox(tf, wrap="word", undo=True, height=7, yscrollcommand=sb2.set)
        sb2.configure(command=self.txt.yview)
        sb2.pack(side="right", fill="y")
        self.txt.pack(side="left", fill="x", expand=True)
        self.txt.bind("<<Modified>>", self.on_mod)
        r = tk.Frame(p, bg=PANEL)
        r.pack(fill="x", pady=(10, 0))
        label(r, "Nghỉ sau mỗi câu (s)", MUTED).pack(side="left")
        self.v_sgap = tk.StringVar(value=str(self.cfg["sgap"]))
        self.rentry(r, self.v_sgap, 5).pack(side="left", padx=(8, 16))
        label(r, "Nghỉ khi xuống dòng (s)", MUTED).pack(side="left")
        self.v_gap = tk.StringVar(value=str(self.cfg["gap"]))
        self.rentry(r, self.v_gap, 5).pack(side="left", padx=(8, 16))
        label(r, "Định dạng", MUTED).pack(side="left")
        self.v_fmt = tk.StringVar(value=self.cfg["fmt"])
        self.rcombo(r, self.v_fmt, ["mp3", "wav", "m4a"], width=6).pack(side="left", padx=8)
        r = tk.Frame(p, bg=PANEL)
        r.pack(fill="x", pady=(10, 0))
        label(r, "Lưu vào", MUTED).pack(side="left")
        self.v_folder = tk.StringVar(value=self.cfg["folder"])
        self.rentry(r, self.v_folder).pack(side="left", fill="x", expand=True, padx=8)
        Btn(r, "📁", lambda: self.v_folder.set(filedialog.askdirectory(initialdir=self.v_folder.get() or None) or self.v_folder.get()), kind="soft", pady=4, padx=10).pack(side="left")
        label(r, "Tiền tố", MUTED).pack(side="left", padx=(14, 0))
        self.v_name = tk.StringVar(value=self.cfg["name"])
        self.rentry(r, self.v_name, 12).pack(side="left", padx=8)
        self.v_auto = tk.BooleanVar(value=bool(self.cfg["auto"]))
        self.check(r, "Lấy câu đầu bài làm tên", self.v_auto).pack(side="left")
        r = tk.Frame(p, bg=PANEL)
        r.pack(fill="x", pady=(14, 0))
        self.go1 = Btn(r, "▶   Chuyển thành giọng nói", lambda: self.start_text(False), kind="primary", padx=24, pady=9)
        self.go1.pack(side="left")
        Btn(r, "📂  Mở thư mục", lambda: self.open_dir(self.v_folder.get()), kind="soft", pady=9).pack(side="left", padx=10)
        editgo = Btn(r, "Tạo giọng → Edit", lambda: self.start_text(False, to_edit=True), kind="soft", pady=9)
        editgo.pack(side="left", padx=5)
        self.lane_btns["text"] = [self.go1, editgo]
        self.strips["text"] = Strip(p, ST_TEXT, LANES["text"][1], lambda: self.stop_lane("text"))
        self.strips["text"].pack(fill="x", pady=(12, 0))


    # ------------------------------------------------------------ long tieng HAI NGUOI ([Nam] / [Nữ]) + giong ★ clone
    DUO_AUTO = "(giọng đã chọn ở mục Giọng đọc)"
    DUO_MAIN = "(giọng chính)"

    def clone_voices(self):
        """Bo doc giong ★ (clone) dung chung du lieu tab «Trinh doc van ban»: thu muc du lieu ninhdon, moi truong VieNeu da cai o do."""
        return CLONEP.CloneVoices(tabs.data_dir("ninhdon"), app_dir=APP_DIR, find_ffmpeg=lambda: tools.find_ffmpeg(APP_DIR), tools_dir=tools.TOOLS)

    def add_clone_voice(self):
        """Them giong ★ clone ngay tu trinh Edit: dung dung hop thoai «＋ Thêm giọng clone» cua tab Trinh doc van ban (chon file mau, dat ten).
        Tra ve ten giong moi them (khong co '★ ') hoac None."""
        v = self.view("ninhdon")
        if v is None or not v.load():
            raise ValueError("Chưa mở được tab «Trình đọc văn bản» để thêm giọng clone.")
        before = set(self.clone_voices().names())
        v.page.add_voice_file()
        new = [n for n in self.clone_voices().names() if n not in before]
        return new[0] if new else None

    def add_clone_here(self):
        try:
            name = self.add_clone_voice()
        except Exception as e:
            messagebox.showwarning("Thêm giọng clone", str(e)[:400], parent=self)
            return
        if not name:
            return
        self.fill_voices(keep=True)
        lab = "★ " + name
        if lab in self._voice_by_label:
            self.v_voice.set(lab)
            self.duo_refresh()

    def build_duo(self, p):
        box = tk.Frame(p, bg=PANEL)
        box.pack(fill="x", pady=(10, 0))
        r = tk.Frame(box, bg=PANEL)
        r.pack(fill="x")
        self.v_duo = tk.BooleanVar(value=bool(self.cfg.get("duo", False)))
        self.check(r, "Lồng tiếng hai người · giọng ★ clone", self.v_duo).pack(side="left")
        self.l_duo_hint = label(r, "", MUTED, FONTS)
        self.l_duo_hint.pack(side="left", padx=12)
        self.duo_body = tk.Frame(box, bg=PANEL)
        self._duo_spec_of = {}
        self.v_dmain, self.v_dnam, self.v_dnu = tk.StringVar(), tk.StringVar(), tk.StringVar()
        r = tk.Frame(self.duo_body, bg=PANEL)
        r.pack(fill="x", pady=(8, 0))
        label(r, "Giọng chính", MUTED, width=11, anchor="w").pack(side="left")
        self.c_dmain = self.rcombo(r, self.v_dmain, width=44)
        self.c_dmain.pack(side="left", padx=(0, 8))
        label(r, "cho dòng không gắn thẻ", MUTED, FONTS).pack(side="left")
        self.c_dmain.bind("<<ComboboxSelected>>", lambda e: self.pick_preview(self.duo_spec("main")))
        Btn(r, "↻", self.duo_refresh, kind="soft", pady=3, padx=10, font=FONTS).pack(side="left", padx=10)
        r = tk.Frame(self.duo_body, bg=PANEL)
        r.pack(fill="x", pady=(6, 0))
        label(r, "Giọng [Nam]", MUTED, width=11, anchor="w").pack(side="left")
        self.c_dnam = self.rcombo(r, self.v_dnam, width=44)
        self.c_dnam.pack(side="left", padx=(0, 8))
        r = tk.Frame(self.duo_body, bg=PANEL)
        r.pack(fill="x", pady=(6, 0))
        label(r, "Giọng [Nữ]", MUTED, width=11, anchor="w").pack(side="left")
        self.c_dnu = self.rcombo(r, self.v_dnu, width=44)
        self.c_dnu.pack(side="left", padx=(0, 8))
        self.c_dnam.bind("<<ComboboxSelected>>", lambda e: self.pick_preview(self.duo_spec("nam")))
        self.c_dnu.bind("<<ComboboxSelected>>", lambda e: self.pick_preview(self.duo_spec("nu")))
        label(self.duo_body, "Gắn thẻ [Nam] hoặc [Nữ] ở ĐẦU dòng SRT (ví dụ «[Nữ] Em về nhà.»; cũng nhận (Nam), Nam:, [F], [M]). Dòng không có thẻ đọc bằng giọng chính; thẻ được bỏ khỏi chữ đọc và phụ đề. "
                                "Giọng ★ là giọng clone bạn đã thêm ở tab «Trình đọc văn bản» — đọc OFFLINE bằng VieNeu (cần đã bấm «Cài đặt» ở tab đó; chậm hơn giọng CapCut, và nạp thêm model vào RAM trong lúc đọc). "
                                "Có thể chọn giọng ★ làm giọng chính hoặc cho riêng Nam / Nữ.",
              MUTED, FONTS, wraplength=980, justify="left").pack(anchor="w", pady=(6, 0))
        self.v_duo.trace_add("write", lambda *a: self.duo_toggle())
        self.duo_refresh()
        self.duo_toggle()

    def duo_toggle(self):
        if self.v_duo.get():
            self.duo_body.pack(fill="x")
            self.duo_refresh()
        else:
            self.duo_body.pack_forget()
        self.duo_hint()

    def duo_refresh(self, *a):
        """Lam moi danh sach giong cho 3 o chon: giong CapCut cua ngon ngu dang chon + cac giong ★ dang co tren may. Giu lua chon dang co (neu con)."""
        if not hasattr(self, "c_dmain"):
            return
        old = {w: self._duo_spec_of.get(v.get()) for w, v in (("main", self.v_dmain), ("nam", self.v_dnam), ("nu", self.v_dnu))}
        saved = {w: self.cfg.get("duo_" + w, "") for w in ("main", "nam", "nu")}
        spec_of, stars = {}, []
        try:
            for n in self.clone_voices().names():
                spec_of["★ " + n] = speakers.spec_of_clone(n)
                stars.append("★ " + n)
        except Exception as e:
            eng.log("duo_refresh: %r" % e)
        try:
            for n in vieneu_voices.voice_ids(self.clone_voices().dir):
                lab = vieneu_voices.PREFIX + n
                spec_of[lab] = speakers.spec_of_clone(lab)
                stars.append(lab)
        except Exception as e:
            eng.log("duo_refresh VieNeu: %r" % e)
        caps = []
        for lab, v in getattr(self, "_voice_by_label", {}).items():
            if speakers.is_clone(v.voice_type):
                continue
            spec_of[lab] = v.voice_type
            caps.append(lab)
        self._duo_spec_of = spec_of
        self.c_dmain.configure(values=[self.DUO_AUTO] + stars)
        self.c_dnam.configure(values=[self.DUO_MAIN] + stars + caps)
        self.c_dnu.configure(values=[self.DUO_MAIN] + stars + caps)
        by_spec = {sp: lab for lab, sp in spec_of.items()}
        for w, var, dflt in (("main", self.v_dmain, self.DUO_AUTO), ("nam", self.v_dnam, self.DUO_MAIN), ("nu", self.v_dnu, self.DUO_MAIN)):
            want = old.get(w) or saved.get(w) or ""
            var.set(by_spec.get(want, dflt))

    def duo_on(self):
        return hasattr(self, "v_duo") and bool(self.v_duo.get())

    def duo_plan(self):
        """-> (giong chinh, {'nam': giong, 'nu': giong}); giong la ma CapCut hoac 'clone:<ten>'; '' = dung giong chinh."""
        so = self._duo_spec_of
        return (so.get(self.v_dmain.get()) or self.cur_voice(),
                {speakers.NAM: so.get(self.v_dnam.get()) or "", speakers.NU: so.get(self.v_dnu.get()) or ""})

    def duo_spec(self, which):
        return self._duo_spec_of.get({"main": self.v_dmain, "nam": self.v_dnam, "nu": self.v_dnu}[which].get(), "") if hasattr(self, "v_dmain") else ""

    def duo_hint(self):
        if not hasattr(self, "l_duo_hint"):
            return
        cues = getattr(self, "cues", None) or []
        if not cues or not speakers.has_tags(cues):
            self.l_duo_hint.configure(text="", fg=MUTED)
            return
        _, st = speakers.prepare(cues)
        txt = "SRT có thẻ: %d dòng [Nam], %d dòng [Nữ]" % (st[speakers.NAM], st[speakers.NU])
        if self.v_duo.get():
            self.l_duo_hint.configure(text=txt, fg=GREEN)
        else:
            self.l_duo_hint.configure(text=txt + " — bật ô này để đọc theo giọng riêng (đang tắt thì chữ [Nam]/[Nữ] bị đọc thành tiếng)", fg=ORANGE)

    def build_page_srt(self, pg):
        # ---- 1: tep SRT + project
        p = card(pg, 1, "Tệp SRT & video", "chọn SRT và video gốc để làm ngay trong AutoStudio")
        r = tk.Frame(p, bg=PANEL)
        r.pack(fill="x")
        label(r, "Tệp SRT", MUTED).pack(side="left")
        self.v_srt = tk.StringVar(value=self.cfg["srt"])
        self.rentry(r, self.v_srt).pack(side="left", fill="x", expand=True, padx=8)
        Btn(r, "📂  Chọn SRT", self.pick_srt, kind="soft", pady=5).pack(side="left")
        self.srt_info = label(p, "", MUTED, FONTS)
        self.srt_info.pack(anchor="w", pady=(4, 0))
        r = tk.Frame(p, bg=PANEL)
        r.pack(fill="x", pady=(8, 0))
        label(r, "Video gốc", MUTED).pack(side="left")
        self.v_local_video = tk.StringVar()
        self.rentry(r, self.v_local_video).pack(side="left", fill="x", expand=True, padx=8)
        Btn(r, "📂  Chọn video", self.pick_local_video, kind="soft", pady=5).pack(side="left")
        label(p, "Không qua CapCut: chọn SRT và Video gốc, rồi bấm nút «Tạo giọng → Tự căn → Edit». Tự căn nằm trên timeline, không tạo video trung gian.",
              MUTED, FONTS).pack(anchor="w", pady=(4, 0))
        self.build_duo(p)

        r = tk.Frame(p, bg=PANEL)
        r.pack(fill="x", pady=(10, 0))
        label(r, "Project CapCut", TEXT, FONTB).pack(side="left")
        label(r, "bấm vào ảnh bìa để chọn", MUTED, FONTS).pack(side="left", padx=8)
        Btn(r, "↻ Làm mới", self.refresh_projects, kind="soft", pady=3, padx=10, font=FONTS).pack(side="right")
        Btn(r, "📁 Đổi thư mục project", self.pick_drafts, kind="soft", pady=3, padx=10, font=FONTS).pack(side="right", padx=6)
        self.v_search = tk.StringVar()
        self.rentry(r, self.v_search, 20).pack(side="right", padx=6)
        label(r, "Tìm", MUTED).pack(side="right")
        self.v_search.trace_add("write", lambda *a: self.layout_cards())
        self.lbl_drafts = label(p, "", MUTED, FONTS)
        self.lbl_drafts.pack(anchor="w", pady=(2, 0))
        pf = tk.Frame(p, bg=INPUT, highlightbackground=BORDER, highlightthickness=1)
        pf.pack(fill="x", pady=(4, 0))
        theme.round_corners(pf, INPUT, PANEL, BORDER, 8)
        self.pcv = tk.Canvas(pf, bg=INPUT, highlightthickness=0, height=int(CARD_H * 1.9))
        psb = RoundScroll(pf, command=self.pcv.yview)
        self.pcv.configure(yscrollcommand=psb.set)
        psb.pack(side="right", fill="y")
        self.pcv.pack(side="left", fill="x", expand=True)
        self.pin = tk.Frame(self.pcv, bg=INPUT)
        self._pw = self.pcv.create_window((0, 0), window=self.pin, anchor="nw")
        self.pin.bind("<Configure>", lambda e: self.pcv.configure(scrollregion=self.pcv.bbox("all")))
        self.pcv.bind("<Configure>", lambda e: (self.pcv.itemconfigure(self._pw, width=e.width), self.layout_cards()))
        self.pcv.bind("<Enter>", lambda e: setattr(self, "_over_pcv", True))
        self.pcv.bind("<Leave>", lambda e: setattr(self, "_over_pcv", False))
        self.pin.bind("<Enter>", lambda e: setattr(self, "_over_pcv", True))
        self.pin.bind("<Leave>", lambda e: setattr(self, "_over_pcv", False))
        self._over_pcv = False
        self.lbl_sel = label(p, "Chưa chọn project.", MUTED, FONTS)
        self.lbl_sel.pack(anchor="w", pady=(6, 0))

        # ---- 2: kieu phu de + vi tri + che sub cu
        p = card(pg, 2, "Kiểu phụ đề · vị trí · che sub cũ", "áp dụng khi thêm chữ (và lớp che) vào project")
        r = tk.Frame(p, bg=PANEL)
        r.pack(fill="x")
        label(r, "Phông", MUTED).pack(side="left")
        self.font_list = projects.list_fonts()
        self.font_member = {d: m for d, m in self.font_list}
        self.font_names = [DEFAULT_FONT] + [d for d, _ in self.font_list]
        cur = next((d for d, m in self.font_list if m == self.cfg.get("subfont")), DEFAULT_FONT)
        self.v_font = tk.StringVar(value=cur)
        self.c_font = self.rcombo(r, self.v_font, self.font_names, width=30, state="normal")
        self.c_font.pack(side="left", padx=(8, 14))
        self.c_font.bind("<KeyRelease>", self.filter_fonts)
        self.c_font.bind("<<ComboboxSelected>>", lambda e: self.c_font.configure(values=self.font_names))
        label(r, "Cỡ chữ", MUTED).pack(side="left")
        self.v_subsize = tk.StringVar(value=str(self.cfg["subsize"]))
        self.rentry(r, self.v_subsize, 5).pack(side="left", padx=(8, 12))
        label(r, ("%d phông của CapCut (gõ để lọc, bấm ▼ để chọn)" % len(self.font_list)) if self.font_list else "chưa có danh sách phông (cần thư viện pycapcut)", MUTED, FONTS).pack(side="left")
        label(p, "Phông do CapCut tự tải khi mở project (cần mạng lần đầu). Nhiều phông trang trí KHÔNG có dấu tiếng Việt — xem lại trong CapCut; để 'Mặc định' nếu thấy lỗi chữ.",
              MUTED, FONTS, wraplength=980, justify="left").pack(anchor="w", pady=(2, 0))

        r = tk.Frame(p, bg=PANEL)
        r.pack(fill="x", pady=(14, 6))
        label(r, "Danh sách kiểu chữ", TEXT, FONTB).pack(side="left")
        label(r, "bấm để chọn · bấm đúp để sửa (màu chữ, viền, nền bo tròn, bóng đổ…)", MUTED, FONTS).pack(side="left", padx=10)
        self.v_look = tk.StringVar(value=str(self.cfg.get("look") or ""))
        self.tiles = substyle.StyleTiles(p, self.cfg["looks"], self.v_look, on_change=lambda: self.save_cfg())
        self.tiles.pack(fill="x")

        theme.separator(p, pady=(4, 0))
        r = tk.Frame(p, bg=PANEL)
        r.pack(fill="x", pady=(12, 0))
        label(r, "Vị trí chữ", TEXT, FONTB, width=12, anchor="w").pack(side="left")
        try:
            px0, py0 = float(str(self.cfg.get("subx", "0")).replace(",", ".")), float(str(self.cfg.get("suby", "-0.8")).replace(",", "."))
        except ValueError:
            px0, py0 = 0.0, -0.8
        self.pos_n = L.norm_pos(dict(x=px0, y=py0))                   # luu -1..1 (nua khung) cho dung moi kich thuoc khung; o nhap hien PIXEL nhu CapCut
        self.ref, self.ref_real, self.ref_cache, self._pos_busy = (1080, 1920), False, {}, False
        label(r, "X", MUTED).pack(side="left")
        self.v_subx = tk.StringVar()
        ex = self.rentry(r, self.v_subx, 7)
        ex.pack(side="left", padx=(6, 12))
        label(r, "Y", MUTED).pack(side="left")
        self.v_suby = tk.StringVar()
        ey = self.rentry(r, self.v_suby, 7)
        ey.pack(side="left", padx=(6, 6))
        label(r, "px", MUTED).pack(side="left", padx=(0, 12))
        Btn(r, "📍  Chọn vị trí…", self.pick_position, kind="soft", pady=4, padx=14).pack(side="left")
        for e in (ex, ey):
            e.entry.bind("<FocusOut>", lambda ev: self.show_pos())
            e.entry.bind("<Return>", lambda ev: self.show_pos())
        self.lbl_pos = label(p, "", MUTED, FONTS, wraplength=980, justify="left")
        self.lbl_pos.pack(anchor="w", pady=(4, 0))
        r = tk.Frame(p, bg=PANEL)
        r.pack(fill="x", pady=(12, 0))
        label(r, "Che sub cũ", TEXT, FONTB, width=12, anchor="w").pack(side="left")
        self.cover = L.norm_cover(self.cfg.get("cover"))
        self.v_con = tk.BooleanVar(value=self.cover["mode"] != "off")
        self.v_ctype = tk.StringVar(value=self.cfg["covertype"])
        self.check(r, "Bật che sub cũ", self.v_con).pack(side="left")
        Btn(r, "▭  Chọn vùng che…", self.pick_position, kind="soft", pady=4, padx=14).pack(side="left", padx=10)
        Btn(r, "✨  Hiệu ứng mờ…", self.open_blur, kind="soft", pady=4, padx=14).pack(side="left")
        self.lbl_cover = label(p, "", MUTED, FONTS, wraplength=980, justify="left")
        self.lbl_cover.pack(anchor="w", pady=(4, 0))
        self.v_con.trace_add("write", lambda *a: self.on_cover_mode())
        self.v_ctype.trace_add("write", lambda *a: self.on_cover_mode())
        self.v_subx.trace_add("write", lambda *a: self.pos_typed())
        self.v_suby.trace_add("write", lambda *a: self.pos_typed())
        self.show_pos()
        label(p, "Che sub cũ = thêm 1 lớp blur (hiệu ứng làm mờ của CapCut) lên video để che chữ cứng cũ. Video gốc không bị sửa; chỉ làm được khi CHÈN vào project đã có video. "
                 "Muốn bỏ lớp che: 🗑 Xóa text & audio TTS ở mục 4.", MUTED, FONTS, wraplength=980, justify="left").pack(anchor="w", pady=(6, 0))

        # ---- 3: tao giong + chen vao project
        p = card(pg, 3, "Tạo giọng và chuẩn bị video", "tự căn trong AutoStudio hoặc dùng project CapCut như cũ")
        r = tk.Frame(p, bg=PANEL)
        r.pack(fill="x")
        label(r, "Cách làm", MUTED, width=10, anchor="w").pack(side="left")
        self.v_mode = tk.StringVar(value=self.cfg["mode"] if self.cfg["mode"] in [m for m, _ in MODES] else "insert")
        Seg(r, MODES, self.v_mode).pack(side="left")
        r = tk.Frame(p, bg=PANEL)
        r.pack(fill="x", pady=(10, 0))
        label(r, "Xử lý", MUTED, width=10, anchor="w").pack(side="left")
        self.v_xl = tk.StringVar(value=self.cfg["xlmode"])
        Seg(r, XL_MODES, self.v_xl).pack(side="left")
        self.lbl_xl = label(r, "", MUTED, FONTS)
        self.lbl_xl.pack(side="left", padx=12)
        self.v_xl.trace_add("write", lambda *a: self.update_xl())
        self.v_mode.trace_add("write", lambda *a: self.update_xl())
        self.update_xl()
        r = tk.Frame(p, bg=PANEL)
        r.pack(fill="x", pady=(12, 0))
        label(r, "Mỗi câu giọng đọc được đặt ĐÚNG mốc bắt đầu trong SRT, giữ NGUYÊN cấu hình ở mục «Giọng đọc» (không tự tăng / giảm tốc, không đẩy lùi). Câu đọc dài hơn khung thoại thì CHỒNG lên câu sau: "
                 "trong CapCut nó nằm ở track phụ (TTS_CapCut_L2, _L3…). Muốn video khớp lời đọc thì bấm 🎯 Tự Căn Chỉnh (mục 4): tool cắt và làm chậm VIDEO, giọng đọc không bị sửa.", MUTED, FONTS, wraplength=980, justify="left").pack(side="left")
        label(p, "Tốc độ / Vol (dB) / Đổi cao độ của giọng đọc và Vol (dB) video gốc đặt ở mục «Giọng đọc» phía trên. Khi chèn / tạo project, giá trị được ĐẶT THẲNG lên từng đoạn audio (CapCut hiện đúng "
         "“Tốc độ 1.20x”, dB…; file giọng giữ tốc độ gốc, sửa lại được ngay trong CapCut). Video gốc: có sao lưu; muốn trả lại thì đặt 0 dB rồi chèn lại. 🎯 Tự Căn Chỉnh (mục 4) không đổi âm lượng / tốc độ nào.",
      MUTED, FONTS, wraplength=980, justify="left").pack(anchor="w", pady=(12, 0))
        r = tk.Frame(p, bg=PANEL)
        r.pack(fill="x", pady=(12, 0))
        self.v_split = tk.BooleanVar(value=bool(self.cfg["split"]))
        self.check(r, "Mỗi câu 1 đoạn riêng trong CapCut (cần cho Tự Căn Chỉnh ở mục 4)", self.v_split).pack(side="left")
        r = tk.Frame(p, bg=PANEL)
        r.pack(fill="x", pady=(12, 0))
        label(r, "Lưu file vào", MUTED).pack(side="left")
        self.v_sfolder = tk.StringVar(value=self.cfg["srtfolder"])
        self.rentry(r, self.v_sfolder).pack(side="left", fill="x", expand=True, padx=8)
        Btn(r, "📁", lambda: self.v_sfolder.set(filedialog.askdirectory(initialdir=self.v_sfolder.get() or None) or self.v_sfolder.get()), kind="soft", pady=4, padx=10).pack(side="left")
        label(r, "trống = cạnh tệp SRT", MUTED, FONTS).pack(side="left", padx=8)
        theme.separator(p, pady=(14, 0))
        r = tk.Frame(p, bg=PANEL)
        r.pack(fill="x", pady=(14, 0))
        self.go2 = Btn(r, "▶   Tạo giọng cho tệp SRT", self.start_srt, kind="primary", padx=22, pady=9)
        self.go2.pack(side="left")
        self.go_local = Btn(r, "🎙  Tạo giọng → Tự căn → Edit", self.start_srt_local, kind="violet", padx=14, pady=9)
        self.go_local.pack(side="left", padx=8)
        Btn(r, "📂  Mở thư mục", self.open_srt_dir, kind="soft", pady=9).pack(side="right")
        Btn(r, "🧹  Xóa cache giọng + log", self.clear_tts_cache, kind="soft", pady=9).pack(side="right", padx=(0, 8))
        Btn(r, "🗑  Xóa thư mục «… (Auto Studio)»", self.clear_work_folders, kind="soft", pady=9).pack(side="right", padx=(0, 8))
        self.lane_btns["srt"] = [self.go2, self.go_local]
        self.strips["srt"] = Strip(p, ST_SRT, LANES["srt"][1], lambda: self.stop_lane("srt"))
        self.strips["srt"].pack(fill="x", pady=(12, 0))

        # ---- 4: tu can chinh video (CHI khi bam nut)
        p = card(pg, 4, "Thiết lập căn chỉnh & thao tác project CapCut", "giới hạn tốc độ và độ trễ cũng dùng khi tự căn trong AutoStudio")
        r = tk.Frame(p, bg=PANEL)
        r.pack(fill="x")
        label(r, "Video chậm nhất (×)", MUTED).pack(side="left")
        self.v_minv = tk.StringVar(value=str(self.cfg["minvspeed"]))
        self.rentry(r, self.v_minv, 5).pack(side="left", padx=(8, 12))
        label(r, "0.1 = sàn của CapCut (chậm gấp 10 lần). Mỗi câu chỉ chậm vừa đủ khớp giọng; câu nào cần chậm hơn mức này thì giọng các câu sau mới bị đẩy lùi (hiếm, có cảnh báo).", MUTED, FONTS).pack(side="left")
        r = tk.Frame(p, bg=PANEL)
        r.pack(fill="x", pady=(8, 0))
        label(r, "Cho giọng trễ tối đa (giây)", MUTED).pack(side="left")
        self.v_late = tk.StringVar(value=str(self.cfg["alignlate"]))
        self.rentry(r, self.v_late, 5).pack(side="left", padx=(8, 12))
        label(r, "0 = giọng khớp ĐÚNG hình (khuyên dùng): câu nào giọng đọc lấn sang câu sau thì cắt từ đầu câu đến đầu câu kế và làm chậm video cho dài bằng đúng giọng; câu không lấn giữ nguyên. Số lớn hơn = gom bớt chỗ cắt nhưng giọng có thể lệch hình tới chừng đó giây.", MUTED, FONTS, wraplength=760, justify="left").pack(side="left")
        r = tk.Frame(p, bg=PANEL)
        r.pack(fill="x", pady=(12, 0))
        self.btn_align = Btn(r, "🎯   Tự Căn Chỉnh Audio", self.start_align, kind="violet", padx=22, pady=9)
        self.btn_align.pack(side="left")
        self.btn_clear = Btn(r, "🗑   Xóa text & audio TTS khỏi project", self.start_clear, kind="danger", padx=16, pady=9)
        self.btn_clear.pack(side="left", padx=10)
        self.btn_tidy = Btn(r, "🧹   Dọn audio TTS (sau khi xuất video xong)", self.start_tidy, kind="soft", padx=16, pady=9)
        self.btn_tidy.pack(side="left")
        r = tk.Frame(p, bg=PANEL)
        r.pack(fill="x", pady=(14, 0))
        label(r, "Gộp clip cho CapCut xuất nhẹ (làm SAU khi căn chỉnh):", MUTED).pack(side="left")
        self.btn_gopa = Btn(r, "🎵   Chỉ gộp audio", lambda: self.start_gop(False), kind="primary", padx=18, pady=8)
        self.btn_gopa.pack(side="left", padx=(12, 0))
        self.btn_gop = Btn(r, "🧩   Gộp video + audio", lambda: self.start_gop(True), kind="violet", padx=18, pady=8)
        self.btn_gop.pack(side="left", padx=8)
        self.btn_gopundo = Btn(r, "↩   Hoàn tác gộp", self.start_gop_undo, kind="soft", padx=14, pady=8)
        self.btn_gopundo.pack(side="left")
        self.lane_btns["proj"] = [self.btn_align, self.btn_clear, self.btn_tidy, self.btn_gopa, self.btn_gop, self.btn_gopundo]
        self.strips["proj"] = Strip(p, ST_ALIGN, LANES["proj"][1], lambda: self.stop_lane("proj"))
        self.strips["proj"].pack(fill="x", pady=(12, 0))
        label(p, "Quy trình: ① Tạo giọng (video không đổi) → ② mở project trong CapCut kiểm tra → đóng CapCut → 🎯 Tự Căn Chỉnh Audio nếu muốn video khớp lời đọc. Nút này KHÔNG sửa giọng đọc (chỉ dời vị trí), chỉ cắt và làm chậm VIDEO. "
                 "Muốn đọc lại: 🗑 Xóa text & audio TTS khỏi project (gỡ cả giọng, chữ và lớp che sub do tool thêm) rồi tạo giọng lại. Xuất video xong trong CapCut: 🧹 Dọn audio TTS để xóa mp3 nguồn cho nhẹ máy (và thư mục rỗng do lần bị hủy). Các việc chạy ĐƯỢC CÙNG LÚC "
                 "(chỉ không ghi cùng lúc vào cùng một project). Tool luôn sao lưu file project (đuôi %s…).\n"
                 "Gộp clip: sau khi căn chỉnh xong và kiểm tra trong CapCut ưng ý — 🎵 Chỉ gộp audio: gộp hàng trăm clip giọng thành 1 clip (nhanh, vài giây–vài phút); 🧩 Gộp video + audio: gộp cả giọng lẫn các đoạn video đã cắt thành 1 clip (render lại cả video — lâu, tốn ổ đĩa) để CapCut xuất nhẹ hơn. "
                 "Gộp xong thì không chỉnh từng câu / không căn chỉnh lại được; hiệu ứng giọng CapCut gắn trên từng clip sẽ mất. ↩ Hoàn tác gộp khôi phục lại project như trước khi gộp (file đã gộp vẫn còn trên đĩa)." % appinfo.BAK_TAG,
              MUTED, FONTS, wraplength=980, justify="left").pack(anchor="w", pady=(10, 0))


    def _wheel(self, e):
        if self.tab != "tts":
            v = self.views.get(self.tab)                                  # tab nap tu goi ngoai: trang tu xu ly lan chuot (neu co on_wheel)
            pg = v.page if v is not None else None
            if pg is None and self.sub is not None:
                pg = self.sub.pages.get(self.tab)  # SubVoice pages live in suite.Host, not PluginView.
            f = getattr(pg, "on_wheel", None)
            if f:
                f(e)
            return
        if theme.owns_wheel(self, e):                                 # dang tren o chon giong / danh sach / o chu: chi no cuon, khong cuon ca trang
            return
        try:
            tgt = self.pcv if self._over_pcv else self.cv
            tgt.yview_scroll(int(-1 * (e.delta / 120)), "units")
        except Exception:
            pass

    # ------------------------------------------------------------ tien ich
    def log(self, m):
        self.logbox.configure(state="normal")
        self.logbox.insert("end", time.strftime("[%H:%M:%S] ") + m + "\n")
        self.logbox.see("end")
        self.logbox.configure(state="disabled")

    def set_status(self, t, color=MUTED):
        self.status.configure(text=t.split("\n")[0][:220], fg=color)

    def set_api(self, text, color):
        self.api_state.configure(text=text, fg=TEXT if color in (GREEN, RED) else MUTED)
        self.api_dot.delete("all")
        self.api_dot.create_oval(1, 1, 9, 9, fill=color, outline="")

    def show_changes(self):
        w = tk.Toplevel(self)
        w.title("Có gì mới — %s" % appinfo.NAME)
        w.configure(bg=BG)
        w.transient(self)
        w.geometry("620x%d+%d+%d" % (min(560, self.winfo_height() - 60), self.winfo_rootx() + 120, self.winfo_rooty() + 60))
        dark_titlebar(w)
        tk.Label(w, text="%s  v%s" % (appinfo.NAME, appinfo.VERSION), bg=BG, fg=TEXT, font=(osx.UI, 16, "bold")).pack(anchor="w", padx=22, pady=(18, 0))
        tk.Label(w, text=appinfo.SUBTITLE, bg=BG, fg=MUTED, font=FONTS, wraplength=570, justify="left").pack(anchor="w", padx=22, pady=(2, 8))
        box = tk.Frame(w, bg=PANEL, highlightthickness=1, highlightbackground=BORDER)
        box.pack(fill="both", expand=True, padx=22, pady=(0, 10))
        theme.round_corners(box, PANEL, BG, BORDER)
        t = tk.Text(box, bg=PANEL, fg=TEXT, relief="flat", font=FONT, wrap="word", padx=14, pady=10, highlightthickness=0, cursor="arrow", spacing3=4)
        t.pack(fill="both", expand=True)
        t.tag_configure("v", font=(osx.UI, 11, "bold"), foreground=ACCENT, spacing1=8)
        for ver, items in appinfo.CHANGELOG:
            t.insert("end", "Phiên bản %s\n" % ver, "v")
            for it in items:
                t.insert("end", "•  %s\n" % it)
        t.configure(state="disabled")
        Btn(w, "Đóng", w.destroy, kind="primary", padx=26).pack(pady=(0, 16))
        w.grab_set()
        w.focus_set()

    def open_log(self):
        if not os.path.exists(eng.LOGF):
            messagebox.showinfo(appinfo.NAME, "Chưa có log.\n" + eng.LOGF)
            return
        try:
            os.startfile(eng.LOGF)
        except AttributeError:
            messagebox.showinfo(appinfo.NAME, eng.LOGF)

    def clear_work_folders(self):
        """Xoa cac thu muc tam «<ten SRT> (Auto Studio)» (giong tung cau, file tron, ban dung) ma «Tao giong, tu can → Edit» de lai o thu muc ket qua. Khong dung toi video goc / SRT / video da xuat."""
        if self.running or self.waiting:
            messagebox.showinfo(appinfo.NAME, "Đang có việc chạy. Đợi xong (hoặc bấm ■ Dừng) rồi xóa.", parent=self)
            return
        srt = self.v_srt.get().strip()
        out_dir = self.v_sfolder.get().strip() or (os.path.dirname(os.path.abspath(srt)) if srt else "")
        if not out_dir or not os.path.isdir(out_dir):
            messagebox.showinfo(appinfo.NAME, "Chưa có thư mục kết quả để quét. Chọn «Thư mục kết quả» (hoặc chọn tệp SRT) trước.", parent=self)
            return
        found = workdir.list_work(out_dir)
        if not found:
            messagebox.showinfo(appinfo.NAME, "Không có thư mục «… (Auto Studio)» nào trong:\n%s" % out_dir, parent=self)
            return
        view = self.views.get("edit")
        page = view.page if view else None
        if page is not None and (page.rendering or page.aligning):
            messagebox.showinfo(appinfo.NAME, "Edit đang xuất / căn video. Đợi xong rồi hãy xóa.", parent=self)
            return
        total = sum(sz for _, sz in found)
        names = "\n".join("• %s  (%s)" % (f.name, workdir.fmt_size(sz)) for f, sz in found[:10]) + ("\n• … và %d thư mục nữa" % (len(found) - 10) if len(found) > 10 else "")
        if not messagebox.askyesno("Xóa thư mục «… (Auto Studio)»", "Xóa vĩnh viễn %d thư mục trong:\n%s\n\n%s\n\nTổng %s (giọng từng câu, file trộn, bản dựng…).\n\n"
                                   "KHÔNG bị xóa: video gốc, tệp SRT, video đã xuất (nếu lỡ lưu trong thư mục này thì được giữ lại).\n"
                                   "Bản dựng đang mở trong Edit (nếu nằm trong đó) sẽ được đóng. Không khôi phục được."
                                   % (len(found), out_dir, names, workdir.fmt_size(total)), icon="warning", default="no", parent=self):
            return
        n_dirs = n_files = freed = 0
        skipped, errors = [], []
        for folder, _ in found:
            project = None
            try:
                dj = folder / workdir.DRAFT
                if dj.is_file():
                    project = json.loads(dj.read_text(encoding="utf-8"))
            except Exception:
                project = None
            held = workdir.originals_inside(folder, project) if project else []
            if held:
                skipped.append("%s (có tệp nguồn %s)" % (folder.name, os.path.basename(held[0])))
                continue
            try:
                if page is not None and workdir.find(page.src_path) == folder.resolve():
                    page._blank()                                    # dong ban dung dang mo de nha cac tep dang dung
                nf, fb, kept = workdir.delete(folder, workdir.keepers(folder))
            except Exception as e:
                errors.append("%s: %s" % (folder.name, e))
                continue
            n_dirs += 0 if kept else 1
            n_files += nf
            freed += fb
        msg = "Đã xóa %d thư mục (%d tệp), giải phóng %s." % (n_dirs, n_files, workdir.fmt_size(freed))
        if skipped:
            msg += "\nBỏ qua (có tệp nguồn nằm trong thư mục, chuyển ra ngoài rồi xóa): " + "; ".join(skipped)
        if errors:
            msg += "\nKhông xóa được:\n" + "\n".join(errors[:5])
        self.log(msg.replace("\n", " · "))
        (messagebox.showwarning if (skipped or errors) else messagebox.showinfo)(appinfo.NAME, msg, parent=self)

    def clear_tts_cache(self):
        """Xoa cache giong (AutoStudioData\\cache: moi cau da doc 1 tep) va log.txt -> lan tao giong sau gui lai TOAN BO cau (de do toc do that / de doc lai bang giong khac phien)."""
        if self.running or self.waiting:
            messagebox.showinfo(appinfo.NAME, "Đang có việc chạy. Đợi xong (hoặc bấm ■ Dừng) rồi xóa cache.", parent=self)
            return
        pat = re.compile(r"^[0-9a-f]{32}\.(mp3|wav|m4a|ogg|flac)(\.\d+\.part)?$|^probe_.*\.tmp$")
        files, size = [], 0
        try:
            for n in os.listdir(eng.CACHE):
                fp = os.path.join(eng.CACHE, n)
                if pat.match(n) and os.path.isfile(fp):
                    files.append(fp)
                    try:
                        size += os.path.getsize(fp)
                    except OSError:
                        pass
        except OSError:
            pass
        try:
            lsz = os.path.getsize(eng.LOGF)
        except OSError:
            lsz = 0
        if not files and not lsz:
            messagebox.showinfo(appinfo.NAME, "Không có gì để xóa (cache giọng trống, chưa có log).", parent=self)
            return
        if not messagebox.askyesno("Xóa cache giọng + log", "Sẽ xóa:\n• %d câu giọng đã đọc trong cache (%.1f MB)\n• nhật ký log.txt (%.1f MB)\n\n"
                                   "Lần «Tạo giọng» sau sẽ gửi lại TOÀN BỘ câu lên CapCut (mất thời gian như lần đầu). Project và file giọng đã chèn vào project KHÔNG bị đụng tới.\n\nTiếp tục?"
                                   % (len(files), size / 1048576.0, lsz / 1048576.0), icon="warning", default="no", parent=self):
            return
        n = 0
        for fp in files:
            try:
                os.remove(fp)
                n += 1
            except OSError:
                pass
        try:
            with eng._LOGL:
                open(eng.LOGF, "w", encoding="utf-8").close()
        except Exception:
            pass
        eng.log("Da xoa cache giong (%d tep) va log theo yeu cau" % n)
        messagebox.showinfo(appinfo.NAME, "Đã xóa %d câu giọng trong cache và nhật ký.\nLần Tạo giọng sau sẽ gửi lại toàn bộ." % n, parent=self)

    def open_dir(self, d):
        d = d or ""
        os.makedirs(d, exist_ok=True) if d else None
        try:
            os.startfile(d)
        except Exception:
            pass

    def open_srt_dir(self):
        d = self.v_sfolder.get().strip() or (os.path.dirname(self.v_srt.get()) if self.v_srt.get() else "")
        self.open_dir(d)

    def on_mod(self, _=None):
        if self.txt.edit_modified():
            n = len(self.txt.get("1.0", "end").strip())
            self.cnt.configure(text="%s ký tự" % format(n, ","))
            self.txt.edit_modified(False)

    def open_txt(self):
        p = filedialog.askopenfilename(filetypes=[("Text", "*.txt"), ("All", "*.*")])
        if not p:
            return
        raw, t = open(p, "rb").read(), ""
        encs = (["utf-16"] if raw[:2] in (b"\xff\xfe", b"\xfe\xff") else []) + ["utf-8-sig", "cp1258", "cp1252"]      # utf-16 chi khi co BOM (khong thi tep cp1258 chan byte bi doc thanh rac)
        for enc in encs:
            try:
                t = raw.decode(enc)
                break
            except Exception:
                continue
        import unicodedata
        t = unicodedata.normalize("NFC", t)                          # cp1258 luu dau roi: ghep lai cho dung chu
        self.txt.delete("1.0", "end")
        self.txt.insert("1.0", t)

    # ------------------------------------------------------------ giong
    def refresh_voices(self):
        langs = self.engine.langs() or ["vi-VN"]
        names = ["%s (%s)" % (LANG_NAMES.get(l, l), l) for l in langs]
        self._lang_by_name = dict(zip(names, langs))
        self.c_lang.configure(values=names)
        want = self.cfg.get("lang", "vi-VN")
        self.v_lang.set(next((n for n, l in self._lang_by_name.items() if l == want), names[0]))
        self.fill_voices(first=True)

    def fill_voices(self, first=False, keep=False):
        """Chi hien giong CapCut NHAN (da thu / da dung duoc). Giong CapCut tu choi (TTSInvalidSpeaker) khong bao gio hien. Chua co giong nao duoc xac nhan:
        dang thu -> bao 'dang kiem tra'; thu xong van chua xac nhan duoc (mang?) -> hien cac giong CHUA BIET de van thu duoc. KHONG tu doi / thay giong."""
        lang = self._lang_by_name.get(self.v_lang.get(), "vi-VN")
        prev = self.cur_voice()
        ok, unk, bad = self.engine.voice_state(lang)
        scanning = lang in self._scanning
        self.vlist = ok if ok else ([] if scanning else unk)
        capcut, sexes = {}, {}
        for v in self.vlist:                                             # «Nữ · Ten giong», khong phoi ma male / female ra cho nguoi dung
            shown = v.display_name.strip() or v.voice_type
            sex = speakers.voice_sex(v.voice_type, shown)
            base = lab = "%s · %s" % (sex, shown) if sex else shown
            k = 2
            while lab in capcut:
                lab, k = "%s %d" % (base, k), k + 1
            capcut[lab] = v
            sexes[lab] = sex
        local = self.local_voices(lang)                                  # giong ★ / VieNeu dung dau danh sach, mac dinh van la CapCut
        for lab in local:
            sexes[lab] = vieneu_voices.gender(lab[len(vieneu_voices.PREFIX):]) if lab.startswith(vieneu_voices.PREFIX) else ""
        self._voice_by_label = dict(local)
        self._voice_by_label.update(capcut)
        self._voice_sex = sexes
        self.c_voice.configure(values=speakers.voices_of_sex(self._voice_by_label, sexes, self.v_sex.get() if hasattr(self, "v_sex") else ""))
        want = self.cfg.get("voice", "") if first else (prev if keep else "")
        if not capcut and not any(v.voice_type == want for v in local.values()):
            self.v_voice.set("⏳ Đang kiểm tra giọng CapCut…" if scanning else ("CapCut từ chối mọi giọng của ngôn ngữ này" if bad else "(không có giọng)"))
            return
        self.v_voice.set(next((l for l, v in self._voice_by_label.items() if v.voice_type == want), next(iter(capcut or local))))
        self.duo_refresh()

    def filter_voices(self):
        """O «Nam/Nữ» chi loc danh sach tha xuong; giong dang chon giu nguyen."""
        want = self.v_sex.get() if hasattr(self, "v_sex") else ""
        self.c_voice.configure(values=speakers.voices_of_sex(self._voice_by_label, getattr(self, "_voice_sex", {}), want))

    def local_voices(self, lang):
        """{nhan: VoiceInfo gia} cua giong ★ clone (tieng Viet / Anh) va giong co san VieNeu (tieng Viet), doc offline."""
        out, head = {}, str(lang or "")[:2].lower()
        if head not in ("vi", "en"):
            return out
        try:
            box = self.clone_voices()
            items = [("★ " + n, n) for n in box.names()]
            if head == "vi":
                items += [(vieneu_voices.PREFIX + n, vieneu_voices.PREFIX + n) for n in vieneu_voices.voice_ids(box.dir)]
            for lab, name in items:
                out[lab] = LocalVoice(speakers.spec_of_clone(name), lab, lang)
        except Exception as e:
            eng.log("local_voices: %r" % e)
        return out

    # ------------------------------------------------------------ bam mot giong trong danh sach = nghe thu
    def pick_preview(self, spec, lang=None, say=None):
        say = say or self.set_status          # tab khac (Tao video tu dong) dua dong trang thai cua no vao
        self.stop_pick_preview()
        if not spec:
            return
        lang = lang or self._lang_by_name.get(self.v_lang.get(), "vi-VN")
        if speakers.is_clone(spec):
            name = speakers.clone_name(spec)
            label = vieneu_voices.label(name[len(vieneu_voices.PREFIX):]) if name.startswith(vieneu_voices.PREFIX) else "★ " + name
            shown = name if name.startswith(vieneu_voices.PREFIX) else label
        else:
            v = next((x for x in getattr(self, "_voice_by_label", {}).values() if x.voice_type == spec), None)
            shown = v.display_name.strip() if v else spec
            label = "CapCut · %s (%s) · %s" % (shown, lang, spec)
        pv = self._pick = dict(stop=None, proc=None, playing=False)
        say("Đang tạo câu nghe thử: %s…" % shown, MUTED)

        def done(path, why):
            if getattr(self, "_pick", None) is not pv:
                return
            if why:
                say("Chưa nghe thử được %s: %s" % (shown, why), ORANGE)
                return
            try:
                self.play_sample(pv, path)
                say("Đang nghe thử: %s" % shown, GREEN)
            except Exception as e:
                say("Chưa phát được câu nghe thử: %s" % e, ORANGE)
        try:
            pv["stop"] = self.voice_preview(label, done)
        except Exception as e:
            say("Chưa nghe thử được %s: %s" % (shown, e), ORANGE)

    def play_sample(self, pv, path):
        if sys.platform == "win32":
            import winsound
            winsound.PlaySound(str(path), winsound.SND_FILENAME | winsound.SND_ASYNC | winsound.SND_NODEFAULT)
        else:
            player = shutil.which("afplay") or shutil.which("ffplay")
            if not player:
                raise RuntimeError("chưa có trình phát âm thanh")
            args = [player, str(path)] if player.endswith("afplay") else [player, "-nodisp", "-autoexit", "-loglevel", "error", str(path)]
            pv["proc"] = subprocess.Popen(args)
        pv["playing"] = True

    def stop_pick_preview(self):
        pv, self._pick = getattr(self, "_pick", None), None
        if not pv:
            return
        if pv.get("stop") is not None:
            pv["stop"].set()
        if pv.get("playing"):
            try:
                if sys.platform == "win32":
                    import winsound
                    winsound.PlaySound(None, 0)
                elif pv.get("proc") is not None and pv["proc"].poll() is None:
                    pv["proc"].terminate()
            except Exception:
                pass

    def clear_voice_samples(self):
        """File nghe thu tu xoa (luc mo va luc dong app). Chi xoa file nghe thu, khong dung toi giong da long tieng."""
        folder = os.path.join(os.path.expanduser("~"), appinfo.DATA_DIR, "voice_preview")
        try:
            files = [os.path.join(folder, n) for n in os.listdir(folder) if n.lower().endswith(".wav")]
        except OSError:
            files = []
        for f in files + [os.path.join(tempfile.gettempdir(), "autostudio_preview.wav")]:
            try:
                os.remove(f)
            except OSError:
                pass

    def cur_voice(self):
        v = getattr(self, "_voice_by_label", {}).get(self.v_voice.get())
        return v.voice_type if v else ""

    def dev_hint(self, eng=None):
        """Cau huong dan ngan khi CapCut tu choi giong, tuy mã thiết bị đang dùng đến từ đâu."""
        src = getattr(eng or self.engine, "device_src", "")
        if (eng or self.engine).sami_usable():
            return "Đang đọc qua đường websocket SAMI (không cần mã máy) nhưng máy chủ từ chối các giọng này; thử giọng khác. Nếu máy có CapCut thật, thử chọn «2. Cách cũ» ở mục Cách đọc."
        if src.startswith("CapCut"):
            return "Đang dùng mã thiết bị của CapCut cài trên máy này; hãy mở CapCut một lần (đăng nhập) để nó ghi mã mới."
        if src == "không có mã máy":
            return (eng or self.engine).NOID_SHORT
        if src.startswith("mã máy đã dùng"):
            return "Đang dùng mã máy đã lưu từ lần trước (CapCut trên máy không còn ghi mã mới); hãy mở CapCut PC, đăng nhập một lần để tool đọc lại mã thật."
        if src == "device.json":
            return "Đang dùng device.json của bạn (máy này chưa có nhật ký CapCut) — hãy cài và mở CapCut một lần (đăng nhập) để tool tự lấy mã thật của máy."
        return "Đang dùng mã thiết bị mặc định của thư viện: hãy cài và mở CapCut trên máy này một lần để tool tự lấy mã thật, hoặc đặt device.json riêng (xem README)."

    def voice_ready(self):
        """Co giong CapCut dung duoc de chay khong? Khong -> noi ro ly do (khong tu chon giong khac)."""
        if speakers.is_clone(self.cur_voice()):
            why = vieneu_voices.DubReader(self.clone_voices()).check([speakers.clone_name(self.cur_voice())])
            if not why:
                return True
            self.set_status(why, ORANGE)
            messagebox.showinfo("Chưa đọc được giọng này", why, parent=self)
            return False
        if self.cur_voice():
            return True
        lang = self._lang_by_name.get(self.v_lang.get(), "vi-VN")
        if lang in self._scanning:
            msg = "Đang kiểm tra giọng CapCut (vài giây) — đợi xong rồi bấm lại."
        else:
            msg = ("CapCut từ chối mọi giọng của ngôn ngữ này (TTSInvalidSpeaker). " + self.dev_hint()
                   if self.engine.voice_state(lang)[2] else "Chưa có giọng CapCut nào để dùng — bấm «Kiểm tra kết nối».")
        self.set_status(msg, ORANGE)
        messagebox.showinfo("Chưa có giọng dùng được", msg, parent=self)
        return False

    # ------------------------------------------------------------ tu thu giong CapCut (nen)
    def _book_changed(self, dev, voice, ok):
        self.q.put(("call", self.voices_changed))               # goi tu luong nen -> nap lai danh sach o luong giao dien

    def voices_changed(self):
        try:
            self.fill_voices(keep=True)
        except Exception:
            pass

    def auto_scan(self, force=False):
        """Ngon ngu dang chon: thu cac giong CHUA BIET bang vai cau ngan o nen (3 luong). Giong CapCut bao TTSInvalidSpeaker bi an."""
        if os.environ.get("AUTOSTUDIO_NO_SCAN") or self._closing:
            return
        lang = self._lang_by_name.get(self.v_lang.get(), "vi-VN")
        if lang in self._scanning or lang in self.running_scan_langs():
            return
        ok, unk, bad = self.engine.voice_state(lang)
        if not unk and not force:
            self._scan_summary(lang)
            return
        self._scanning.add(lang)
        self.fill_voices(keep=True)
        self.set_api("API CapCut · đang kiểm tra giọng…", ORANGE)
        threading.Thread(target=self._scan_worker, args=(lang,), daemon=True).start()

    def running_scan_langs(self):
        j = self.running.get("voice")
        return {getattr(j, "scan_lang", None)} if j is not None else set()

    def _scan_worker(self, lang):
        try:
            e = eng.Engine(cancel=lambda: self._closing)
            def prog(done, total, ok, bad):
                self.q.put(("api", "API CapCut · đang kiểm tra giọng %d/%d…" % (done, total), ORANGE))
            r = e.scan_voices(lang, progress=prog)
        except eng.NoDeviceIdentity as ex:
            r = dict(total=0, ok=0, bad=0, unknown=0, tested=0, err=str(ex), no_identity=True)
        except Exception as ex:
            r = dict(total=0, ok=0, bad=0, unknown=0, tested=0, err=str(ex)[:160] or "lỗi không rõ")
        self.q.put(("call", lambda: self._scan_done(lang, r)))

    def _scan_done(self, lang, r):
        self._scanning.discard(lang)
        self.fill_voices(keep=True)
        self._scan_summary(lang, r)

    def _log_noid(self, force=False):
        """Bao 'chua co ma may' bang 2 dong NGAN trong khung log (cau chi tiet nam trong tep log). Tu dong thi chi bao 1 lan / 5 phut de khong tran khung log."""
        now = time.time()
        if not force and now - getattr(self, "_noid_at", 0) < 300:
            return
        self._noid_at = now
        self.log("⚠ " + eng.Engine.NOID_SHORT)
        if eng.Engine.diag_short:
            self.log("🔎 " + eng.Engine.diag_short)

    def _scan_summary(self, lang, r=None):
        ok, unk, bad = self.engine.voice_state(lang)
        err = (r or {}).get("err", "")
        if (r or {}).get("no_identity") or getattr(self.engine, "no_identity", False):
            self.set_api("API CapCut · chưa có mã máy", RED)
            if r is not None:
                self._log_noid()
            return
        if ok:
            self.set_api("API CapCut · hoạt động%s · %d giọng dùng được" % (" (SAMI)" if self.engine.sami_usable() else "", len(ok)), GREEN)
        elif bad and not unk:
            self.set_api("API CapCut · từ chối mọi giọng", RED)
        elif err:
            self.set_api("API CapCut · chưa kiểm tra được", ORANGE)
        if r is not None and (ok or bad):
            self.log("Kiểm tra giọng CapCut%s (%s): dùng được %d giọng%s." % (" qua đường SAMI" if self.engine.sami_usable() else "", lang, len(ok), (", CapCut từ chối %d giọng (đã ẩn): %s" % (
                len(bad), ", ".join(v.display_name.strip() for v in bad[:8]) + ("…" if len(bad) > 8 else ""))) if bad else ""))
        if r is not None and not ok and bad and not unk:
            self.log("⚠ CapCut báo TTSInvalidSpeaker cho MỌI giọng. " + self.dev_hint())
        if err and not ok:
            self.log("Chưa kiểm tra được giọng CapCut: %s (kiểm tra mạng rồi bấm «Kiểm tra kết nối»)." % err)

    # ------------------------------------------------------------ phong phu de
    def filter_fonts(self, e=None):
        """Go chu vao o phong -> danh sach tha xuong chi con phong khop (bam ▼ de xem)."""
        if e is not None and e.keysym in ("Up", "Down", "Return", "Tab", "Escape", "Left", "Right", "Shift_L", "Shift_R"):
            return
        t = self.v_font.get().strip().lower()
        vals = [n for n in self.font_names if t in n.lower()] if t else self.font_names
        self.c_font.configure(values=vals or self.font_names)

    def vol_cfg(self, key):
        """Am luong da luu theo phan tram (ban cu <= 2.2.1) -> so hop le 0..200 (mac dinh 100). Chi dung de doi sang dB."""
        try:
            return max(0.0, min(200.0, float(self.cfg.get(key, 100.0))))
        except (TypeError, ValueError):
            return 100.0

    def db_cfg(self, key):
        """Am luong da luu (dB, chuoi) -> chuoi hop le. Chua co (cai dat cu luu theo %) thi doi tu vol_tts / vol_src: 120% -> +1.6 dB."""
        v = self.cfg.get(key)
        try:
            if v is None or str(v).strip() == "":
                old = self.vol_cfg("vol_tts" if key == "db_tts" else "vol_src")
                return "%.1f" % projects.vol_to_db(old / 100.0)
            return "%.1f" % max(-60.0, min(15.9, float(str(v).replace(",", "."))))
        except (TypeError, ValueError):
            return "0.0"

    def rcombo(self, parent, var, values=(), width=30, state="readonly"):
        """O chon bo tron (ttk.Combobox that ben trong; configure(values=...), bind('<<ComboboxSelected>>') chuyen thang vao no)."""
        r = RF.field_radius()
        return RF.RCombo(parent, var, values, width=width, radius=r, inset=RF.field_inset(r), state=state)

    def rentry(self, parent, var, width=None):
        """O nhap bo tron (tk.Entry that o .entry)."""
        return RF.REntry(parent, var, width, radius=RF.field_radius())

    def step_entry(self, parent, var, step, lo, hi, fmt):
        """O so kieu CapCut: go so, hoac bam NUT mui ten len / xuong (giu = lap) / phim ↑ ↓ de tang giam `step` (gioi han lo..hi). Chua nhap duoc thi giu so cu."""
        return RF.RStep(parent, var, step, lo, hi, fmt, width=6)

    def vspeed_cfg(self):
        try:
            return max(0.1, min(4.0, float(str(self.cfg.get("vspeed", 1.0)).replace(",", "."))))
        except (TypeError, ValueError):
            return 1.0

    def video_speed(self):
        """Tốc độ video gốc (x) từ ô «Video gốc → Tốc độ»; 1.0 = không đổi."""
        v = fnum(self.v_vspd, 1.0, 0.1, 4.0)
        return 1.0 if abs(v - 1.0) < 0.005 else v

    def audio_params(self):
        """(toc do clip, dB giong, dB video) da lam sach tu 3 o nhap."""
        return fnum(self.v_rate, 1.0, 0.5, 2.5), fnum(self.v_adb, 0.0, -60.0, 15.9), fnum(self.v_sdb, 0.0, -60.0, 15.9)

    def vfx_filter(self, g, e=None):
        """Go chu vao o hieu ung giong -> danh sach tha xuong chi con muc khop (bam ▼ de xem)."""
        if e is not None and e.keysym in ("Up", "Down", "Return", "Tab", "Escape", "Left", "Right", "Shift_L", "Shift_R"):
            return
        t = voicefx.fold(self.v_vfx[g].get())                     # go khong dau van loc duoc
        vals = [n for n in self.vfx_labels[g] if t in voicefx.fold(n)] if t else self.vfx_labels[g]
        self.c_vfx[g].configure(values=vals or self.vfx_labels[g])

    def vfx_conflict(self):
        """Chon ca Bo loc va Giong doc nhung cung 1 loai trong pycapcut -> chi gan duoc 1: bao ngay duoi hang."""
        w = getattr(self, "l_vfxwarn", None)
        if w is None:
            return
        ks = [self.vfx_key("scene"), self.vfx_key("tone")]
        w.configure(text=("⚠ Bộ lọc và Giọng đọc đang chọn cùng một loại hiệu ứng trong CapCut nên chỉ gắn được 1 — sẽ dùng «Giọng đọc»."
                          if all(ks) and voicefx.same_cat(ks) else ""))

    def vfx_key(self, g):
        """Hieu ung dang chon o nhom g -> key ('' = khong chon / khong nhan ra)."""
        v = self.v_vfx.get(g)
        if v is None:
            return ""
        return voicefx.pick(self.vfx_items, g, v.get()) or ""

    def vfx_keys(self):
        """Danh sach key hieu ung giong dang chon (bo loc roi nhan vat); [] = khong co."""
        return [k for k in (self.vfx_key("scene"), self.vfx_key("tone")) if k]

    def font_member_of(self, text):
        """Chu trong o phong -> ten thanh vien FontType; "" = mac dinh; None = khong nhan ra."""
        t = (text or "").strip()
        if not t or t == DEFAULT_FONT:
            return ""
        if t in self.font_member:
            return self.font_member[t]
        low = {d.lower(): m for d, m in self.font_list}
        if t.lower() in low:
            return low[t.lower()]
        hits = [m for d, m in self.font_list if t.lower() in d.lower()]
        return hits[0] if len(hits) == 1 else None

    def sub_style(self):
        """Kieu phu de da chon -> dict(font, size, look, pos, cover), hoac None (da bao loi) neu ten phong khong hop le."""
        m = self.font_member_of(self.v_font.get())
        if m is None:
            messagebox.showinfo("Phông phụ đề", "Không nhận ra phông '%s'.\nGõ một phần tên rồi chọn trong danh sách ▼, hoặc chọn 'Mặc định'." % self.v_font.get(), parent=self)
            return None
        return dict(font=m or None, size=fnum(self.v_subsize, 5.0, 1.0, 60.0), look=copy.deepcopy(self.tiles.selected()), pos=self.pos_dict(), cover=self.cover_dict())

    def pos_dict(self):
        return L.norm_pos(self.pos_n)

    def cover_mode(self):
        """off | bar | blur: o tich "Bat che sub cu" + kieu da chon."""
        t = self.v_ctype.get() if self.v_ctype.get() in ("bar", "blur") else "blur"
        return t if self.v_con.get() else "off"

    def cover_dict(self):
        d = dict(self.cover)
        d["mode"] = self.cover_mode()
        return L.norm_cover(d)

    def show_pos(self):
        """Ve lai o X / Y (pixel theo khung hien tai: khung cua project dang chon, khong co thi 1080x1920)."""
        W, H = self.ref
        self._pos_busy = True
        try:
            self.v_subx.set("%d" % round(self.pos_n["x"] * W / 2.0))
            self.v_suby.set("%d" % round(self.pos_n["y"] * H / 2.0))
        finally:
            self._pos_busy = False
        self.lbl_pos.configure(text="Nhập px như bảng Vị trí của CapCut: (0, 0) là giữa khung, X dương sang phải, Y ÂM là xuống dưới (vd Y -%d ≈ sát đáy). Đang tính theo khung %d×%d%s." %
                               (int(H * 0.47), W, H, " của project đang chọn" if self.ref_real else " (mặc định — chọn project để lấy đúng khung của nó)"))
        self.update_cover_label()

    def pos_typed(self):
        if self._pos_busy:
            return
        W, H = self.ref
        for var, key, half in ((self.v_subx, "x", W / 2.0), (self.v_suby, "y", H / 2.0)):
            try:
                v = float(var.get().strip().replace(",", "."))
            except ValueError:
                continue                                         # dang go do (rong, "-")
            self.pos_n[key] = max(-1.0, min(1.0, v / half))

    def refresh_ref(self):
        """Khung (rong, cao) cua project dang chon -> doi pixel <-> -1..1. Doc nen 1 lan / project (file noi dung co the vai chuc MB)."""
        if not hasattr(self, "lbl_pos"):
            return
        p = self.sel_proj if (self.sel_proj and self.sel_proj.get("state") == "ok") else None
        wh = self.ref_cache.get(p["path"]) if p else None
        if p and p["path"] not in self.ref_cache:
            key = p["path"]

            def work():
                self.ref_cache[key] = projects.canvas_of(p)
                self.q.put(("call", lambda: self.refresh_ref() if (self.sel_proj and self.sel_proj.get("path") == key) else None))
            threading.Thread(target=work, daemon=True).start()
        new = (tuple(wh), True) if wh else ((1080, 1920), False)
        if new != (self.ref, self.ref_real):
            self.ref, self.ref_real = new
            self.show_pos()

    def update_cover_label(self):
        c, (W, H) = self.cover_dict(), self.ref
        if c["mode"] == "off":
            t = "Chưa bật — tick “Bật che sub cũ” để che chữ cứng cũ (video gốc không bị sửa)."
        else:
            fxname = (c["learned"] or {}).get("name") or blurfx.label_of(c["fx"]) + " (thư viện)"
            if c["place"] == "clip":
                t = "Blur (làm mờ) · clip video + mặt nạ · tâm (%d, %d) px · rộng %d px · cao %d px · hiệu ứng: %s · độ mờ %d" % (round(c["x"] * W / 2), round(c["y"] * H / 2), round(c["w"] * W),
                                                                                                                      round(c["h"] * H), fxname, c["level"])
            else:
                t = "Blur (làm mờ) · clip hiệu ứng trên TRACK HIỆU ỨNG (mờ cả khung, chỉnh vùng / độ mờ trong CapCut) · hiệu ứng: %s · độ mờ %d" % (fxname, c["level"])
        self.lbl_cover.configure(text=t)

    def on_cover_mode(self):
        if self.cover_mode() != "off" and abs(float(self.cover.get("y", -0.8)) - L.COVER_DEFAULT["y"]) < 1e-6:        # chua chinh: dat thanh che ngay hang chu phu de
            self.cover["y"] = self.pos_dict()["y"]
        self.update_cover_label()

    def pick_position(self):
        def ok(pos, cover):
            self.pos_n = dict(pos)
            self.cover = dict(cover, **{k: self.cover.get(k) for k in ("fx", "level", "learned", "place") if k in self.cover})       # hop thoai vi tri khong dong den hieu ung / do mo / cach dat
            self.v_con.set(cover["mode"] != "off")
            if cover["mode"] != "off":
                self.v_ctype.set(cover["mode"])
            self.show_pos()
            self.save_cfg()
        substyle.PositionDialog(self, self.pos_dict(), dict(self.cover_dict(), type=self.v_ctype.get()), self.tiles.selected(), fnum(self.v_subsize, 5.0, 1.0, 60.0), self.ref, ok,
                                from_project=self.ref_real)

    def open_blur(self):
        """Hop thoai chon hieu ung lam mo (thu vien / hieu ung hoc tu project that), do mo, nut Tai hieu ung vao CapCut."""
        def ok(fx, level, learned, place="fx"):
            self.cover["level"] = level
            self.cover["learned"] = learned
            self.cover["place"] = place
            if fx:
                self.cover["fx"] = fx
            self.update_cover_label()
            self.save_cfg()
            self.log("Hiệu ứng mờ: %s · độ mờ %d · %s" % ((learned or {}).get("name") or blurfx.label_of(self.cover.get("fx")), level,
                                                                  "track hiệu ứng" if place != "clip" else "clip video + mặt nạ"))
        blurui.BlurDialog(self, self.cover_dict(), self.cfg["drafts"], projects.list_blur_effects(), ok, self.log)

    def check_pitch(self):
        proj = self.sel_proj
        if not proj or proj.get("state") != "ok":
            messagebox.showinfo("Chưa chọn project", "Bấm vào ảnh bìa project CapCut cần kiểm tra (mục 4) rồi bấm lại.", parent=self)
            return
        try:
            rep = projects.pitch_report(proj)
        except Exception as e:
            rep = "Không đọc được: %s: %s" % (type(e).__name__, str(e)[:200])
        self.log("Kiểm tra cao độ '%s': %s" % (proj["name"], rep.replace("\n", " | ")))
        messagebox.showinfo("Kiểm tra «Thay đổi cao độ âm thanh»", "Project «%s»\n\n%s\n\n(Đọc từ file project trên đĩa. Nếu bạn vừa bật tay trong CapCut, hãy đóng/lưu project rồi kiểm tra lại.)" % (proj["name"], rep), parent=self)

    def update_xl(self):
        self.lbl_xl.configure(text=XL_HINT.get(self.v_xl.get(), ""))

    # ------------------------------------------------------------ cau hinh: nho moi cai dat
    def load_cfg(self):
        try:
            with open(SETTINGS, encoding="utf-8") as f:
                self.cfg.update(json.load(f))
        except FileNotFoundError:
            pass
        except Exception as e:                                       # tep hong: giu lai ban hong de xem, dung mac dinh
            try:
                os.replace(SETTINGS, SETTINGS + ".bad")
            except OSError:
                pass
            eng.log("settings.json hong (%s) - dung cai dat mac dinh" % e)

    def fix_cfg(self):
        """Dua cai dat ve dang hop le (kieu chu, vung che, che do xu ly...). Cai dat cu (truoc 2.0.0 co kieu chu) duoc doi sang cach moi."""
        c = self.cfg
        if int(c.get("alignver") or 0) < 3:                         # 2.2.3: mac dinh moi = khop dung (tre 0, cham nhat 0.1 = san CapCut) + che sub mac dinh Blur; chi doi neu dang la mac dinh cu
            if str(c.get("alignlate")).strip() in ("0.8", "0.80"):
                c["alignlate"] = "0"
            if str(c.get("minvspeed")).strip() in ("0.5", "0.50", "0.25"):
                c["minvspeed"] = "0.1"
            if c.get("covertype") == "bar" and (c.get("cover") or {}).get("mode") in (None, "off"):      # kieu che mac dinh = Blur (chi doi khi che sub dang tat)
                c["covertype"] = "blur"
            c["alignver"] = 3
        c["looks"] = L.norm_looks(c.get("looks"))
        c["cover"] = L.norm_cover(c.get("cover"))
        m = c["cover"]["mode"]
        c["covertype"] = "blur"                                                # chi con Blur (da bo thanh nen den)
        if c.get("xlmode") not in [m for m, _ in XL_MODES]:
            c["xlmode"] = "both" if c.get("subs") else "audio"
        if c.get("ptab") not in ("srt", "text"):
            c["ptab"] = "srt"
        if not any(k["id"] == c.get("look") for k in c["looks"]):
            c["look"] = c["looks"][0]["id"]
        self.cover = c["cover"]

    def tts_mode_key(self):
        try:
            lab = self.v_ttsmode.get()
        except Exception:
            return self.cfg.get("ttsmode") if self.cfg.get("ttsmode") in ("sami", "common") else "sami"
        return next((k for k, t in self._ttsmode_labels if t == lab), "sami")

    def apply_tts_cfg(self, recreate=False):
        """Dua lua chon cach doc (SAMI / Cu) ra Engine. Doi cach doc -> tao lai engine dung cho danh sach giong (moi cach co bang giong dung duoc rieng).
        So cau gui cung luc qua SAMI khong con o tren giao dien: mac dinh 2000 (engine.Engine.sami_cap), tu giam khi may chu bao ban / loi."""
        m = self.tts_mode_key()
        changed = (eng.Engine.UI_MODE != m)
        eng.Engine.UI_MODE = m
        if recreate and changed:
            try:
                self.engine = eng.Engine()
                self.refresh_voices()
                self.log("Cách đọc giọng: %s." % dict(self._ttsmode_labels).get(m, m))
            except Exception as ex:
                eng.log("apply_tts_cfg: %r" % ex)

    def collect_cfg(self):
        m = self.font_member_of(self.v_font.get())
        try:
            self.cfg.update(lang=self._lang_by_name.get(self.v_lang.get(), "vi-VN"), voice=self.cur_voice() or self.cfg.get("voice", ""), rate=self.audio_params()[0], pitch=0.0, pitchlink=bool(self.v_plink.get()), vfx_scene=self.vfx_key("scene"), vfx_tone=self.vfx_key("tone"),
                            trim=bool(self.v_trim.get()), sgap=self.v_sgap.get(), gap=self.v_gap.get(), comma=self.v_comma.get(), fmt=self.v_fmt.get(),
                            folder=self.v_folder.get(), name=self.v_name.get(), auto=bool(self.v_auto.get()), srt=self.v_srt.get(), mode=self.v_mode.get(),
                            db_tts="%.1f" % self.audio_params()[1], db_src="%.1f" % self.audio_params()[2], vspeed=self.video_speed(), split=bool(self.v_split.get()), subs=self.v_xl.get() in ("both", "text"), xlmode=self.v_xl.get(), srtfolder=self.v_sfolder.get(),
                            ttsmode=self.tts_mode_key(), duo=self.duo_on(), duo_main=self.duo_spec("main"), duo_nam=self.duo_spec("nam"), duo_nu=self.duo_spec("nu"),
                            subfont=m or "", subsize=self.v_subsize.get(), minvspeed=self.v_minv.get(), alignlate=self.v_late.get(),
                            ptab=self.v_ptab.get(), look=self.v_look.get(), looks=self.tiles.looks, subx="%.4f" % self.pos_n["x"], suby="%.4f" % self.pos_n["y"], cover=self.cover_dict(), covertype=self.v_ctype.get())
        except Exception as e:
            eng.log("collect_cfg: %r" % e)

    def save_cfg(self, force=False):
        """Ghi cai dat (an toan: ghi tep tam roi doi ten). Chi ghi khi co thay doi."""
        self.collect_cfg()
        try:
            blob = json.dumps(self.cfg, ensure_ascii=False, indent=2, default=str)
            if not force and blob == self._cfg_saved:
                return True
            os.makedirs(DATA, exist_ok=True)
            tmp = SETTINGS + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                f.write(blob)
            os.replace(tmp, SETTINGS)
            self._cfg_saved = blob
            return True
        except Exception as e:
            eng.log("Khong luu duoc cai dat: %r" % e)
            return False

    def save_now(self):
        """Nut «Luu cau hinh»: ghi NGAY toan bo cai dat (tab Long tieng + cac tab Dich / Lay sub), hien ro da luu luc nao (nut doi mau + dong trang thai)."""
        ok = self.save_cfg(force=True)
        if self.sub is not None:
            try:
                ok = bool(self.sub.save_cfg_now()) and ok
            except Exception as e:
                eng.log("save_now (tab Dich/Lay sub): %r" % e)
                ok = False
        hm = time.strftime("%H:%M:%S")
        if ok:
            self.btn_save.configure(text="✓  Đã lưu", kind="primary")
            self.set_status("Đã lưu cấu hình lúc %s  (%s)" % (hm, SETTINGS), GREEN)
            self.log("Đã lưu cấu hình (%s)." % SETTINGS)
        else:
            self.btn_save.configure(text="✗  Lưu lỗi", kind="stop")
            self.set_status("KHÔNG lưu được cấu hình — xem log.", RED)
        if self._save_flash is not None:
            self.after_cancel(self._save_flash)
        self._save_flash = self.after(2500, lambda: self.btn_save.configure(text="💾  Lưu cấu hình", kind="soft"))

    def autosave(self):
        self.save_cfg()
        self.after(15000, self.autosave)

    def common(self):
        return dict(voice=self.cur_voice(), rate=self.audio_params()[0], workers=3, limit=250, trim=bool(self.v_trim.get()),
                    pitch=0.0, link=bool(self.v_plink.get()), vfx=self.vfx_keys(), comma=fnum(self.v_comma, 0.15, 0, 1.5))

    # ------------------------------------------------------------ chay nen: NHIEU VIEC CUNG LUC
    # Moi viec thuoc mot "lan" (text / srt / proj / voice / tools). Lan khac nhau chay song song; moi lan 1 viec, nut cua lan do bi khoa trong luc chay.
    # Moi viec co co dung rieng, may TTS rieng, thanh tien do rieng -> dung / loi o viec nay khong anh huong viec khac.
    def lane_busy(self, lane, on):
        for b in self.lane_btns.get(lane, []):
            b.configure(state="disabled" if on else "normal")

    def proj_user(self, proj):
        """Ten viec dang dung project nay (dang chay hoac dang cho) hoac None."""
        key = os.path.abspath(proj["path"])
        for j in list(self.running.values()):
            if j.proj is not None and os.path.abspath(j.proj["path"]) == key:
                return j.title
        for w in list(self.waiting.values()):
            if w.get("proj") is not None and os.path.abspath(w["proj"]["path"]) == key:
                return w["title"]
        return None

    def proj_free(self, proj, what):
        """Project dang bi viec khac ghi? -> bao va tra False."""
        who = self.proj_user(proj)
        if who is None and projects.project_busy(proj):
            who = "một cửa sổ/tác vụ khác"
        if who is not None:
            messagebox.showinfo("Project đang bận", "Project '%s' đang được «%s» dùng.\nĐợi việc đó xong (hoặc bấm ■ Dừng nó) rồi %s." % (proj["name"], who, what), parent=self)
            return False
        return True

    def launch(self, lane, title, fn, stages=None, need_ffmpeg=True, need_engine=False, preview=False, start_text="Đang bắt đầu…", proj=None):
        """Chay fn(job) o luong nen. Chua co ffmpeg -> hoi tai 1 lan (dung chung), tai xong viec nay TU chay."""
        try:
            self.apply_tts_cfg(False)                                  # lay cach doc + so cau cung luc dang hien tren giao dien (ham chay o luong chinh)
        except Exception:
            pass
        if lane in self.running or lane in self.waiting:
            self.set_status("«%s» đang chạy — chờ xong hoặc bấm ■ Dừng trước." % LANES[lane][0], ORANGE)
            return None
        st = self.strips.get(lane)
        if need_ffmpeg and not tools.find_ffmpeg(APP_DIR):
            self.waiting[lane] = dict(title=title, proj=proj, go=lambda: self.launch(lane, title, fn, stages, False, need_engine, preview, start_text, proj))
            self.lane_busy(lane, True)
            if st is not None:
                if stages is not None:
                    st.set_stages(stages)
                st.start("Chờ tải ffmpeg (chỉ tải 1 lần, dùng chung)…")
            self.refresh_tray()
            self.need_tools()
            return None
        self.save_cfg()                                             # cai dat dang dung cho viec nay duoc luu ngay
        job = Job(self, lane, title, preview, proj)
        self.running[lane] = job
        self.lane_busy(lane, True)
        if st is not None:
            if stages is not None:
                st.set_stages(stages)
            st.start(start_text)
        pill = JobPill(self.tray, title, lambda j=job: self.stop_job(j))
        pill.pack(side="left", padx=(0, 8))
        self.pills[job] = pill
        self.refresh_tray()
        self.set_status(("[%s] %s" % (title, start_text)) if len(self.running) > 1 else start_text)
        threading.Thread(target=self._worker, args=(job, fn, need_engine), daemon=True).start()
        return job

    def _worker(self, job, fn, need_engine):
        try:
            if need_engine:
                job.engine = eng.Engine(cancel=job.cancel)
                job.engine.dub_reader = vieneu_voices.DubReader(self.clone_voices())      # giong ★ / VieNeu chon o o «Giong»
            fn(job)
            if not job.finished:
                job.done(None, "Xong.")
        except (Cancelled, tools.Stopped):
            job.done(None, "Đã dừng.", ORANGE)
        except (align.AlignError, gop.GopError) as e:
            job.done(None, "⚠ " + str(e), ORANGE)
        except projects.ProjectBusy as e:
            job.done(None, "⚠ " + str(e), ORANGE)
        except eng.NoDeviceIdentity as e:
            self.q.put(("api", "API CapCut · chưa có mã máy", RED))
            self.q.put(("call", lambda: self._log_noid(True)))
            job.done(None, "⚠ Chưa có mã máy CapCut: tool dừng, không gửi gì lên CapCut.", ORANGE)
        except Exception as e:
            if job.stop.is_set():
                job.done(None, "Đã dừng.", ORANGE)
                return
            eng.log("LOI [%s]: %r" % (job.title, e))
            job.done(None, "Lỗi: %s" % str(e)[:600])
        finally:
            reader = getattr(job.engine, "dub_reader", None) if need_engine else None
            if reader is not None:
                reader.close()                                                  # tha model giong ★ khoi RAM

    def refresh_tray(self):
        want = bool(self.pills)
        if want and not getattr(self, "_tray_on", False):
            self.tray.pack(fill="x", pady=(0, 6), before=self.fr)
            self._tray_on = True
        elif not want and getattr(self, "_tray_on", False):
            self.tray.pack_forget()
            self._tray_on = False
        want = bool(self.running or self.waiting)
        if want and not getattr(self, "_stopall_on", False):
            self.stopall.pack(side="right", padx=8)
            self._stopall_on = True
        elif not want and getattr(self, "_stopall_on", False):
            self.stopall.pack_forget()
            self._stopall_on = False

    # --- dung
    def stop_job(self, job):
        if job.stop.is_set():
            return
        job.stop.set()
        pill = self.pills.get(job)
        if pill is not None:
            pill.stopping()
        st = self.strips.get(job.lane)
        if st is not None:
            st.stopping()
        self.set_status("Đang dừng «%s»…" % job.title, ORANGE)

    def stop_lane(self, lane):
        w = self.waiting.pop(lane, None)
        if w is not None:                                           # dang cho tai ffmpeg, chua chay gi
            self.lane_busy(lane, False)
            st = self.strips.get(lane)
            if st is not None:
                st.finish(False, "Đã hủy — chưa chạy.", ORANGE)
            self.refresh_tray()
            return
        job = self.running.get(lane)
        if job is not None:
            self.stop_job(job)

    def stop_all(self):
        for lane in list(self.waiting):
            self.stop_lane(lane)
        for job in list(self.running.values()):
            self.stop_job(job)

    # --- tai nguyen (ffmpeg): 1 lan, dung chung
    def startup_tasks(self):
        def bg():
            try:
                from selfupdate import core as _upd
                _upd.cleanup()                                              # don rac cua lan cap nhat truoc
                for m in _upd.finish_after_update():                        # vua duoc mo sau cap nhat: tro lai loi tat, xoa ban cu neu nguoi dung tich
                    self.q.put(("log", m))
            except Exception:
                pass
            tools.tidy(lambda s: self.q.put(("log", s)))
            self.q.put(("ffmpeg", tools.verify_or_repair(APP_DIR, lambda s: self.q.put(("log", s)))))
        threading.Thread(target=bg, daemon=True).start()

    UPDATE_EVERY_MS = 3 * 3600 * 1000               # dang mo app: cu 3 gio hoi lai may chu cap nhat mot lan (khong can khoi dong lai moi thay ban moi)

    def auto_update_check(self):
        """Luc mo chuong trinh va sau do cu 3 gio: am tham hoi may chu cap nhat (da dat dia chi + nguoi dung khong tat). Loi mang thi bo qua, khong lam phien."""
        from selfupdate import core
        try:
            self.after(self.UPDATE_EVERY_MS, self.auto_update_check)       # hen lan kiem tra ngam ke tiep
        except Exception:
            pass
        if getattr(self, "update_ready", False):
            return
        if not self.cfg.get("update_auto", True) or not core.url_of(self.cfg):
            return
        cfg = dict(self.cfg)

        def bg():
            try:
                st, m, _ = core.check(cfg, timeout=8)
            except Exception:
                return
            if st == "new":
                self.q.put(("update", m))
        threading.Thread(target=bg, daemon=True).start()

    def on_update_found(self, m):
        self.update_ready = True
        if self.cfg.get("update_asked") == m["version"]:               # moi phien ban chi hoi 1 lan (van thay 'co ban moi' o thanh ben)
            return
        self.cfg["update_asked"] = m["version"]
        notes = "\n".join("•  " + n[:150] for n in m["notes"][:5])
        from selfupdate import core as _upd
        from selfupdate.dlg import ask_update
        setup = _upd.kind_of(m) == "setup"
        go, dele = ask_update(self, "Có bản mới", "Có bản mới v%s (bạn đang dùng v%s).\n\n%s\n\nTải và cập nhật ngay?" % (m["version"], appinfo.VERSION, notes),
                              delete_old=bool(self.cfg.get("update_delete_old", False)), ok_text="Tải và cập nhật", with_delete=not setup)
        if go:
            if not setup:
                self.cfg["update_delete_old"] = bool(dele)
            self.show_tab("update")
            v = self.views.get("update")
            if v is not None and v.page is not None:
                if not setup:
                    v.page.set_delete_old(dele)
                v.page.begin(m)

    def exit_then(self, fn):
        """Dong chuong trinh (co hoi neu dang co viec, khong hien hop thoai «Thoat han») roi chay fn() SAU khi cua so da dong. Huy thoat thi khong chay fn."""
        self._exit_fn = fn
        self.on_close(ask=False)
        try:
            self.winfo_exists()
            self._exit_fn = None
        except tk.TclError:
            pass

    def offer_data_hub(self):
        """Lan dau mo tren may chua co du lieu (ffmpeg...): hoi co mo trang 'Tai du lieu can thiet' khong (chi hoi 1 lan)."""
        if messagebox.askyesno("Cần tải dữ liệu", "Máy này chưa có dữ liệu cần thiết (ffmpeg, mô hình AI...).\n\nMở trang «Tải dữ liệu cần thiết» để tải ngay?\n"
                               "(Tải một lần, dùng chung cho mọi tab. Bạn cũng có thể mở lại trang này bất cứ lúc nào ở thanh bên trái.)", parent=self):
            self.show_tab("data")

    def restart(self):
        """Khoi dong lai chuong trinh (vd sau khi tai du lieu): dong sach roi mo ban moi. Neu nguoi dung huy thoat (dang co viec chay) thi khong mo ban moi."""
        self._restart = True
        self.on_close(ask=False)
        try:
            self.winfo_exists()
            self._restart = False
        except tk.TclError:
            pass

    def _spawn_restart(self):
        cmd = appinfo.self_cmd(["--after-restart"])                  # co nay: ban moi cho ban cu thoat han (nha khoa 1-cua-so) thay vi bao «da mo roi»
        try:
            if os.name == "nt":
                subprocess.Popen("ping -n 3 127.0.0.1 >nul & " + subprocess.list2cmdline(cmd), shell=True, cwd=APP_DIR,
                                 creationflags=0x08000000 | 0x00000008 | 0x00000200)         # cho ban cu thoat han (nha tep khoa) roi moi mo ban moi
            else:
                subprocess.Popen(["sh", "-c", 'sleep 1; exec "$@"', "sh"] + cmd, cwd=APP_DIR, start_new_session=True)
        except Exception as e:
            eng.log("Khong khoi dong lai duoc: %s" % e)

    def need_tools(self):
        """Co viec dang cho ffmpeg: neu chua tai thi hoi 1 lan roi tai."""
        if "tools" in self.running:
            self.set_status("Đang tải ffmpeg — việc của bạn sẽ tự chạy ngay khi tải xong.", ORANGE)
            return
        if not messagebox.askyesno("Cần tải ffmpeg (chỉ 1 lần)", "Chương trình cần ffmpeg để xử lý âm thanh/video.\n\nSẽ tải MỘT LẦN vào:\n%s\n"
                                   "dùng chung cho mọi phiên bản — lần sau không tải lại, không tải đè.\n\nTải ngay? (việc bạn vừa bấm sẽ tự chạy khi tải xong)" % tools.TOOLS, parent=self):
            self.cancel_waiting("Chưa có ffmpeg nên chưa chạy được.", ORANGE)
            return
        self.start_tools()

    def start_tools(self):
        def fn(job):
            p = tools.ensure_ffmpeg(job.prog, cancel=job.cancel, app_dir=APP_DIR)
            job.done(p, "Đã có ffmpeg — dùng chung, sẽ không tải lại:\n%s" % p)
        self.launch("tools", "Tải ffmpeg (1 lần)", fn, need_ffmpeg=False, start_text="Đang tải ffmpeg…")

    def tools_ready(self):
        todo = list(self.waiting.values())
        self.waiting.clear()
        for w in todo:
            w["go"]()

    def cancel_waiting(self, msg, color=ORANGE):
        for lane in list(self.waiting):
            self.waiting.pop(lane)
            self.lane_busy(lane, False)
            st = self.strips.get(lane)
            if st is not None:
                st.finish(False, msg, color)
        self.refresh_tray()

    # --- su kien tu luong nen -> giao dien
    def on_prog(self, job, pct, text):
        if self.running.get(job.lane) is not job:
            return
        job.pct = pct
        st = self.strips.get(job.lane)
        if st is not None:
            st.update_to(pct, text)
        pill = self.pills.get(job)
        if pill is not None and not job.stop.is_set():
            pill.set(pct)
        self.set_status(("[%s] %s" % (job.title, text)) if len(self.running) > 1 else text)

    def on_done(self, job, result, msg, color):
        if self.running.get(job.lane) is not job:
            return
        del self.running[job.lane]
        self.lane_busy(job.lane, False)
        pill = self.pills.pop(job, None)
        if pill is not None:
            pill.destroy()
        ok = bool(result)
        color = color or (GREEN if ok else (ORANGE if "dừng" in msg else RED))
        self.set_status(("[%s] %s" % (job.title, msg)) if len(self.running) > 0 else msg, color)
        st = self.strips.get(job.lane)
        self.log("[%s] %s" % (job.title, msg.split("\n")[0] if st is not None else msg))
        if st is not None:
            st.finish(ok, msg, color)
        self.refresh_tray()
        if ok and job.preview:
            try:
                os.startfile(result)
            except Exception:
                pass
        if job.lane == "tools":
            if ok:
                self.tools_ready()
            else:
                self.cancel_waiting(msg.split("\n")[0], color)

    def poll(self):
        try:
            while True:
                ev = self.q.get_nowait()
                k = ev[0]
                if k == "prog":
                    self.on_prog(ev[1], ev[2], ev[3])
                elif k == "log":
                    self.log(ev[1])
                elif k == "api":
                    self.set_api(ev[1], ev[2])
                elif k == "call":
                    ev[1]()
                elif k == "done":
                    self.on_done(ev[1], ev[2], ev[3], ev[4] if len(ev) > 4 else None)
                elif k == "update":
                    self.on_update_found(ev[1])
                elif k == "ffmpeg":
                    if ev[1]:
                        self.log("ffmpeg: %s" % ev[1])
                    else:
                        self.set_status("ℹ Chưa có ffmpeg — sẽ hỏi tải 1 lần khi bạn bấm tạo giọng.", ORANGE)
                        if not self.cfg.get("hub_asked"):                    # may moi (vd ban nhan tu nguoi khac): moi vao trang tai du lieu dung 1 lan
                            self.cfg["hub_asked"] = True
                            self.after(500, self.offer_data_hub)
        except queue.Empty:
            pass
        self.after(150, self.poll)

    # ------------------------------------------------------------ nghe thu / kiem tra
    def preview_voice(self):
        if not self.voice_ready():
            return
        c = self.common()
        sample = self.txt.get("1.0", "end").strip()[:150] or "Xin chào, đây là giọng đọc thử của CapCut."

        def fn(job):
            job.prog(10, "Đang tạo giọng thử…")
            pcm = jobs.text_pcm(job.engine, sample, c["voice"], c["rate"], c["limit"], c["trim"], job.cancel, pitch=c["pitch"], link=c["link"], local_rate=False, comma=c["comma"])
            out = os.path.join(tempfile.gettempdir(), "autostudio_preview.wav")
            audio.write_wav(out, pcm)
            if not speakers.is_clone(c["voice"]):
                self.q.put(("api", "API CapCut · hoạt động", GREEN))
            job.done(out, "Đang phát giọng thử (%s)." % jobs._spec_name(c["voice"]))
        self.launch("voice", "Nghe thử giọng", fn, need_engine=True, preview=True, start_text="Đang tạo giọng thử…")

    def check_api(self):
        """Kiem tra ket noi = thu LAI tat ca giong cua ngon ngu dang chon (3 luong): giong CapCut nhan thi hien, giong bao TTSInvalidSpeaker thi an."""
        lang = self._lang_by_name.get(self.v_lang.get(), "vi-VN")
        if lang in self._scanning:
            self.set_status("Đang tự kiểm tra giọng CapCut — đợi vài giây rồi bấm lại.", ORANGE)
            return

        def fn(job):
            job.scan_lang = lang
            self._scanning.add(lang)
            try:
                job.prog(5, "Đang thử các giọng CapCut…")
                r = job.engine.scan_voices(lang, force=True, workers=3, progress=lambda d, n, ok, bad: job.prog(5 + 90.0 * d / max(1, n), "Đã thử %d/%d giọng — dùng được %d" % (d, n, ok)))
            finally:
                self._scanning.discard(lang)
            job.call(lambda: (self.fill_voices(keep=True), self._scan_summary(lang, r)))
            # «Ổn» CHỈ khi lần thử này CapCut thật sự trả lời (nhận hoặc từ chối giọng). Nếu mọi yêu cầu đều không tới được CapCut (sai máy chủ, mất mạng, bị chặn) thì số giọng
            # «dùng được» chỉ là kết quả NHỚ từ các lần trước -> không báo ổn.
            reached = (not r.get("tested")) or r.get("probed_ok") or r.get("probed_bad")
            if r["ok"] and reached:
                job.done(True, "✔ Kết nối CapCut ổn: %d/%d giọng dùng được%s." % (r["ok"], r["total"], (" (CapCut từ chối %d giọng — đã ẩn)" % r["bad"]) if r["bad"] else ""))
                return
            self.q.put(("api", "API CapCut · lỗi", RED))
            host = (getattr(job.engine, "host", "") or "").replace("https://", "")
            why = str(r["err"] or "")
            if "getaddrinfo" in why or "NameResolution" in why or "Failed to resolve" in why:
                raise RuntimeError("Không kết nối được CapCut: tên máy chủ «%s» không tồn tại / không phân giải được. Nếu bạn đã tạo tệp capcut_host.txt thì xóa tệp đó (về máy chủ mặc định) rồi bấm lại.\n"
                                   "(%d giọng ghi «dùng được» chỉ là kết quả nhớ từ lần trước, lần này chưa thử được giọng nào.)" % (host, r["ok"]))
            if r["ok"]:
                raise RuntimeError("Lần này không thử được giọng nào với CapCut (máy chủ: %s): %s\n(%d giọng ghi «dùng được» chỉ là kết quả nhớ từ lần trước.)\nChi tiết trong log." % (host, why or "không có phản hồi hợp lệ", r["ok"]))
            if r["bad"] and not r["unknown"]:
                raise RuntimeError("CapCut báo TTSInvalidSpeaker cho MỌI giọng của ngôn ngữ này.\n" + self.dev_hint(job.engine))
            raise RuntimeError("Không kết nối được CapCut: %s\nPhản hồi cuối của CapCut: %s\n(chi tiết trong log)" % (r["err"] or "không có phản hồi hợp lệ", job.engine.last_raw[:400]))
        self.launch("voice", "Kiểm tra kết nối", fn, need_engine=True, start_text="Đang thử các giọng CapCut…")

    # ------------------------------------------------------------ muc 1
    def send_to_edit(self, audio_path, cues=None, source_gain=None, gain=1.0, voice_rate=None):
        self.show_tab("edit")
        view = self.views.get("edit")
        if self.tab != "edit" or not view or not view.page:
            return
        try:
            view.page.import_tts(audio_path, cues, source_gain, gain=gain, **({"voice_rate":voice_rate} if voice_rate is not None else {}))
        except Exception as exc:
            messagebox.showerror("Edit video", "Không thêm được giọng đã tạo vào Edit:\n%s" % exc, parent=self)

    EDIT_VOICE_AUTO = "Giọng đang chọn ở tab Lồng tiếng"

    def tts_voice_choices(self):
        """Danh sach giong cho nut doc chu cua Edit: [giong CapCut dang chon o tab Long tieng] + cac giong ★ clone dang co tren may."""
        names = []
        try:
            names = self.clone_voices().names()
        except Exception as e:
            eng.log("tts_voice_choices: %r" % e)
        try:
            more = list(self.edit_voice_catalog())
        except Exception as e:
            eng.log("edit_voice_catalog: %r" % e)
            more = []
        return [self.EDIT_VOICE_AUTO] + ["★ " + n for n in names] + more

    def edit_voice_catalog(self):
        """2.6.35: moi giong co san trong AutoStudio cho nut doc chu cua Edit (kieu thu vien giong CatCut / CapCut):
        giong CapCut (Voice.json) + giong Microsoft (edge-tts, nhieu ngon ngu). Nhan dang «Nguon · ten · ma»."""
        out = []
        try:                                             # giong Viet co san cua VieNeu: offline, khong goi dich vu nao
            from ninhdon import tab as _ntab
            out += vieneu_voices.catalog(_ntab.data_dir())
        except Exception as e:
            eng.log("edit_voice_catalog VieNeu: %r" % e)
            out += vieneu_voices.catalog()
        try:                                             # Chatterbox Turbo (tren may, tieng Anh): giong goc + giong ★ da co file mau
            try:
                clones = self.clone_voices().wav_names()          # giong dung san khong co tep am thanh de bat chuoc
            except Exception:
                clones = []
            out += chatterbox_tts.catalog(clones)
        except Exception as e:
            eng.log("edit_voice_catalog Chatterbox: %r" % e)
        try:
            import json as _json
            cat = _json.load(open(os.path.join(APP_DIR, "Voice.json"), encoding="utf-8"))
            vi = [v for v in cat if v.get("lan") == "vi"] + [v for v in cat if v.get("lan") != "vi"]
            out += ["CapCut · %s (%s) · %s" % (str(v.get("display_name", "")).strip(), v.get("lang", ""), v["voice_type"]) for v in vi if v.get("voice_type")]
        except Exception as e:
            eng.log("edit_voice_catalog CapCut: %r" % e)
        try:
            from ninhdon import langs as _langs
            try:
                live = App._ms_live_voices(self)
            except Exception:
                live = []
            st = sorted(live or _langs.STATIC, key=lambda x: (not x[0].startswith("vi-"), x[0]))
            out += ["Microsoft · %s · %s" % (_langs.voice_label(n, g), n) for n, g in st]
        except Exception as e:
            eng.log("edit_voice_catalog Microsoft: %r" % e)
        return out

    def _ms_live_voices(self):
        """2.6.37: danh sach giong Microsoft dang chay that (tai tu may chu, luu o ms_voices.json chung voi tab Doc van ban).
        Chua co thi tai ngam mot lan (can mang); lan mo danh sach sau se co du giong. Loi / khong mang: dung danh sach san co."""
        import json as _json
        try:
            from ninhdon import tab as _ntab
            path = os.path.join(_ntab.data_dir(), "ms_voices.json")
        except Exception:
            return []
        try:
            with open(path, "r", encoding="utf-8") as fh:
                rows = [r for r in _json.load(fh) if isinstance(r, list) and len(r) >= 2 and isinstance(r[0], str)]
            if rows:
                return rows
        except Exception:
            pass
        global _MS_FETCHING
        if not _MS_FETCHING:
            _MS_FETCHING = True

            def fetch():
                try:
                    from ninhdon import online as _on
                    rows = _on.fetch_edge_voices()
                    os.makedirs(os.path.dirname(path), exist_ok=True)
                    with open(path, "w", encoding="utf-8") as fh:
                        _json.dump(rows, fh)
                    eng.log("Edit: tai %d giong Microsoft" % len(rows))
                except Exception as e:
                    eng.log("Edit: chua tai duoc giong Microsoft: %r" % e)
            threading.Thread(target=fetch, daemon=True).start()
        return []

    PREVIEW_LINES = {"vi": "Xin chào, đây là giọng đọc thử để bạn nghe.", "en": "Hello, this is a quick preview of my voice.",
                     "zh": "你好，这是我的声音试听。", "ja": "こんにちは、これは声の試し聞きです。", "ko": "안녕하세요, 제 목소리 미리 듣기입니다.",
                     "th": "สวัสดี นี่คือตัวอย่างเสียงของฉัน", "id": "Halo, ini contoh suara saya.", "es": "Hola, esta es una muestra de mi voz.",
                     "fr": "Bonjour, voici un aperçu de ma voix.", "de": "Hallo, das ist eine Hörprobe meiner Stimme.",
                     "pt": "Olá, esta é uma amostra da minha voz.", "ru": "Привет, это пример моего голоса."}

    def voice_preview(self, voice, done):
        """Edit: bấm một giọng trong lưới -> đọc sẵn một câu mẫu ra tệp (giữ lại để lần sau phát ngay). Chạy nền, không chiếm thanh tiến độ.
        Xong gọi done(đường_dẫn, "") hoặc done("", lý_do) ở luồng chính. Trả về cờ để hủy."""
        import edit_catalog, hashlib
        stop = threading.Event()
        voice = str(voice or "")
        if voice == getattr(self, "EDIT_VOICE_AUTO", None):
            voice = ""
        c = self.common()                                              # doc o nhap o luong chinh
        short = voice.rsplit(" · ", 1)[-1] if voice.startswith("Microsoft · ") else None
        preset = vieneu_voices.name_of(voice)
        cbox = chatterbox_tts.name_of(voice)
        cname = (chatterbox_tts.DEFAULT_NAME if cbox == chatterbox_tts.DEFAULT else cbox) or preset or (voice[2:] if voice.startswith("★ ") else None)
        vtype, clone, extra = "", None, ""
        lang = edit_catalog.voice_info(voice)[2] if voice else self._lang_by_name.get(self.v_lang.get(), "vi-VN")
        text = self.PREVIEW_LINES.get(str(lang or "vi")[:2].lower(), self.PREVIEW_LINES["vi"])
        if cname:
            if cbox:
                clone = chatterbox_tts.Reader(lambda n: self.clone_voices().wav_of(n))
                note = getattr(done, "note", None)
                if note is not None:                                     # lan dau: bao dang tai mo hinh
                    clone.note = lambda pct, text: self.q.put(("call", lambda: note(text)))
            else:
                clone = vieneu_voices.PresetReader(self.clone_voices()) if preset else self.clone_voices()
            why = clone.check([cname])
            if why:
                done("", why)
                return stop
            if cbox and cbox != chatterbox_tts.DEFAULT or not preset and not cbox:
                try:
                    extra = str(os.path.getmtime(self.clone_voices().path_of(cname)))   # thu am lai -> nghe thu lai
                except (OSError, TypeError, ValueError):
                    pass
        elif short is None:
            vtype = voice.rsplit(" · ", 1)[-1] if voice.startswith("CapCut · ") else c["voice"]
            if speakers.is_clone(vtype):
                cname = extra = speakers.clone_name(vtype)
                clone = vieneu_voices.DubReader(self.clone_voices())
                why = clone.check([cname])
                if why:
                    done("", why)
                    return stop
            if not vtype:
                done("", "chưa có giọng CapCut dùng được — bấm «Kiểm tra kết nối» ở tab Lồng tiếng.")
                return stop
        key = hashlib.sha1("|".join((voice or vtype, text, extra)).encode("utf-8")).hexdigest()[:20]
        folder = os.path.join(os.path.expanduser("~"), appinfo.DATA_DIR, "voice_preview")
        path = os.path.join(folder, key + "_001.wav")
        if os.path.isfile(path) and os.path.getsize(path) > 1000:
            done(path, "")
            return stop
        lock = self.__dict__.setdefault("_preview_lock", threading.Lock())     # mot luc chi nap mot model

        def work():
            try:
                with lock:
                    if stop.is_set():
                        return
                    os.makedirs(folder, exist_ok=True)
                    if short is not None:
                        from ninhdon import online
                        ff = tools.find_ffmpeg(app_dir=APP_DIR)
                        if not ff:
                            raise RuntimeError("chưa có FFmpeg")
                        online.EdgeSynth(ff).speak(text, short, path + ".tmp.wav")
                        os.replace(path + ".tmp.wav", path)
                    else:
                        try:
                            jobs.run_edit_tts(None if clone is not None else eng.Engine(cancel=stop.is_set), [(text, 0.0, 0.0)], vtype, 1.0,
                                              c["limit"], True, folder, lambda *a: None, stop.is_set, stamp=key, clone=clone, clone_name=cname)
                        finally:
                            if clone is not None and not cbox:          # Chatterbox giu mo hinh de nghe thu giong khac cho nhanh
                                clone.close()
                why, out = "", path
            except Exception as e:
                if stop.is_set():
                    return
                eng.log("Edit: nghe thu giong %r: %r" % (voice or vtype, e))
                why, out = str(e)[:200], ""
            self.q.put(("call", lambda: done(out, why)))
        threading.Thread(target=work, daemon=True).start()
        return stop

    def tts_for_edit(self, items, done, voice=None):
        """Edit -> doc cac dong chu. voice None = giong CapCut dang chon o tab Long tieng; '★ Ten' = giong clone (VieNeu offline, khong can mang).
        items: [(chu, bat_dau_giay, ben_do_giay)]; xong thi goi done([{path, start, slot, dur, text}]) o luong chinh (Edit them clip giong dung cho chu)."""
        if not items:
            return None
        clone = cname = None
        if voice and str(voice).startswith("Microsoft · "):
            return self.edge_tts_for_edit(items, done, str(voice).rsplit(" · ", 1)[-1])
        capcut_type = str(voice).rsplit(" · ", 1)[-1] if voice and str(voice).startswith("CapCut · ") else None
        preset = vieneu_voices.name_of(voice)
        cbox = chatterbox_tts.name_of(voice)
        if cbox:
            cname = chatterbox_tts.DEFAULT_NAME if cbox == chatterbox_tts.DEFAULT else cbox
            clone = chatterbox_tts.Reader(lambda n: self.clone_voices().wav_of(n))
            why = clone.check([cname])
            if why:
                messagebox.showinfo("Giọng Chatterbox", why, parent=self)
                return None
        elif preset or (voice and str(voice).startswith("★ ")):
            cname = preset or str(voice)[2:]
            clone = vieneu_voices.PresetReader(self.clone_voices()) if preset else self.clone_voices()
            why = clone.check([cname])
            if why:
                messagebox.showinfo("Giọng VieNeu" if preset else "Giọng ★", why, parent=self)
                return None
        elif not capcut_type and not self.voice_ready():
            return None
        c = self.common()
        if capcut_type:
            c["voice"] = capcut_type                                     # giong CapCut chon thang trong Edit (khong doi giong o tab Long tieng)
        elif clone is None and speakers.is_clone(c["voice"]):            # giong chung o tab Long tieng la ★ / VieNeu
            cname = speakers.clone_name(c["voice"])
            clone = vieneu_voices.DubReader(self.clone_voices())
        folder = os.path.join(os.path.expanduser("~"), appinfo.DATA_DIR, "edit_tts")

        def fn(job):
            if cbox:
                clone.note = job.prog                                        # lan dau: tien trinh tai mo hinh hien tren thanh
            try:
                res = jobs.run_edit_tts(getattr(job, "engine", None), items, c["voice"], c["rate"], c["limit"], c["trim"], folder, job.prog, job.cancel,
                                        pitch=c["pitch"], link=c["link"], comma=c["comma"], clone=clone, clone_name=cname)
            finally:
                if clone is not None:
                    clone.close()                                            # tha model giong ★ khoi RAM
            if clone is None:
                self.q.put(("api", "API CapCut · hoạt động", GREEN))
            job.done(res, "Đã đọc %d dòng chữ trong Edit%s." % (len(res), (" bằng %s %s" % (_low_first(getattr(clone, "tag", "Giọng ★")), cname)) if cname else ""))
            job.call(lambda: done(res))
        return self.launch("text", "Đọc chữ trong Edit", fn, need_engine=clone is None, start_text="Đang đọc chữ…")

    def edge_tts_for_edit(self, items, done, short):
        """Doc chu trong Edit bang giong Microsoft (edge-tts, can mang): moi dong mot file wav, tra ve nhu run_edit_tts."""
        todo = [(str(t).strip(), float(st), float(sl or 0)) for t, st, sl in items if str(t).strip()]
        if not todo:
            return None
        ff = tools.find_ffmpeg(app_dir=APP_DIR)
        if not ff:
            messagebox.showinfo("Giọng Microsoft", "Chưa có FFmpeg. Vào «Tải dữ liệu cần thiết» để cài.", parent=self)
            return None
        folder = os.path.join(os.path.expanduser("~"), appinfo.DATA_DIR, "edit_tts")
        os.makedirs(folder, exist_ok=True)
        stamp = time.strftime("%Y%m%d_%H%M%S")

        def fn(job):
            from ninhdon import online
            synth = online.EdgeSynth(ff)
            res = []
            for k, (text, start, slot) in enumerate(todo):
                if job.cancel():
                    raise RuntimeError("Đã dừng")
                job.prog(int(100 * k / len(todo)), "Giọng Microsoft: dòng %d/%d…" % (k + 1, len(todo)))
                path = os.path.join(folder, "%s_ms_%03d.wav" % (stamp, k + 1))
                synth.speak(text, short, path)
                res.append(dict(path=path, start=start, slot=slot, dur=online.wav_seconds(path), text=text))
            job.done(res, "Đã đọc %d dòng chữ trong Edit bằng giọng Microsoft %s." % (len(res), short))
            job.call(lambda: done(res))
        return self.launch("text", "Đọc chữ trong Edit", fn, need_engine=False, start_text="Đang đọc chữ (Microsoft)…")

    def open_cuts_in_edit(self, cuts, narration=None, cues=None, bgm=None):
        """SmartCut -> Edit: cac canh [(video, bat dau, do dai)] (+ giong review) mo thang trong Edit, khong can xuat file hay project CapCut."""
        self.show_tab("edit")
        view = self.views.get("edit")
        if self.tab != "edit" or not view or not view.page:
            return
        try:
            view.page.import_cuts(cuts, narration, cues, bgm)
        except Exception as exc:
            messagebox.showerror("Edit video", "Không mở được các cảnh SmartCut trong Edit:\n%s" % exc, parent=self)

    def start_text(self, preview=False, to_edit=False):
        text = self.txt.get("1.0", "end").strip()
        if not text:
            messagebox.showinfo("Trống", "Hãy nhập hoặc dán văn bản.")
            return
        if not self.voice_ready():
            return
        c = self.common()
        local_vfx = voicefx.for_output(self.vfx_items, c["vfx"])[0] if to_edit else ""
        _, db_t, db_s = self.audio_params()
        sgap, gap = fnum(self.v_sgap, 0.35, 0, 30), fnum(self.v_gap, 0.8, 0, 30)
        out_dir = self.v_folder.get().strip()
        if not out_dir:
            messagebox.showinfo("Thiếu thư mục", "Chọn thư mục lưu.")
            return
        os.makedirs(out_dir, exist_ok=True)
        fmt = self.v_fmt.get() or "mp3"
        prefix = textplan.BAD_FN.sub("", self.v_name.get()).strip(" .")
        title = textplan.first_sentence_name(text) if self.v_auto.get() else ""
        base = " - ".join(x for x in (prefix, title) if x) or time.strftime("autostudio_%Y%m%d_%H%M%S")
        base = textplan.unique_base(out_dir, base, (".wav", ".mp3", ".m4a"))

        def fn(job):
            out, msg = jobs.run_text(job.engine, text, c["voice"], c["rate"], sgap, gap, c["limit"], out_dir, base, fmt, c["workers"], c["trim"], job.prog, job.cancel, None, pitch=c["pitch"], link=c["link"], voice_fx=local_vfx, local_rate=to_edit, comma=c["comma"])
            job.done(out, msg)
            if to_edit and out and os.path.isfile(out):
                job.call(lambda: self.send_to_edit(out, source_gain=projects.db_to_vol(db_s), gain=projects.db_to_vol(db_t), voice_rate=c["rate"]))
        self.launch("text", "Đọc văn bản", fn, ST_TEXT, need_engine=True, start_text="Đang chuẩn bị đọc…")

    # ------------------------------------------------------------ muc 2: SRT + project
    def pick_srt(self):
        p = filedialog.askopenfilename(title="Chọn tệp SRT", filetypes=[("SRT", "*.srt"), ("Tất cả", "*.*")])
        if p:
            self.v_srt.set(p)
            self.load_srt_info()

    def load_srt_info(self):
        p = self.v_srt.get().strip()
        try:
            self.cues = jobs.load_cues(p)
        except Exception as e:
            self.cues = []
            self.srt_info.configure(text="Không đọc được SRT: %s" % str(e)[:120], fg=RED)
            self.duo_hint()
            return
        if not self.cues:
            self.srt_info.configure(text="Tệp SRT không có dòng nào đọc được.", fg=RED)
            self.duo_hint()
            return
        chars = sum(len(c["text"]) for c in self.cues)
        info, color = "%d dòng · %d ký tự · mốc cuối %s" % (len(self.cues), chars, textplan.fmt_t(self.cues[-1]["end"])), MUTED
        info, color = self.audit_srt_file(p, info, color)
        self.srt_info.configure(text=info, fg=color)
        hits = self.report_cjk(p)
        if hits:
            self.srt_info.configure(text="⛔ Còn sót chữ Trung ở %d dòng (đoạn: %s) — chưa thể tạo giọng. Dịch hết rồi thêm lại tệp SRT (danh sách ở cửa sổ console)." %
                                    (len(hits), jobs.cjk_ranges([h["n"] for h in hits])), fg=RED)
        self.duo_hint()

    def audit_srt_file(self, path, info, color):
        """Soi SRT ngay khi them tep: bao SO DONG cu the cua dong trong chen giua chu / dong khong co chu hay chi co dau ('...') / gio sai / chong gio.
        -> (chu cho khung thong tin, mau). Chi liet ke chi tiet vao khung log 1 lan cho moi phien ban cua tep."""
        try:
            import srtio
            rep = srtio.audit_srt(srtio.read_text(path))
        except Exception:
            return info, color
        if rep["cues"] != len(self.cues):
            info = "%d dòng đọc được (tệp có %d) · %s" % (len(self.cues), rep["cues"], info.split(" · ", 1)[-1])
        if not rep["problems"]:
            return info, color
        look, loss = srtio.audit_needs_look(rep), srtio.audit_has_loss(rep)
        n = len(rep["problems"])
        info += " · ⚠ %d chỗ %s (số dòng cụ thể ở khung log)" % (n, ("cần xem — có câu bị bỏ vì giờ hỏng" if loss else "bất thường cần xem") if look else "lệch giờ — tự chỉnh khi chèn")
        try:
            st = os.stat(path)
            key = (os.path.abspath(path), st.st_mtime_ns, st.st_size)
        except OSError:
            key = None
        if key is None or key != getattr(self, "_srt_audit_key", None):
            self._srt_audit_key = key
            self.log("⚠ Tệp SRT có %d chỗ cần xem (%d dòng phụ đề trong tệp):" % (n, rep["cues"]))
            for ln in srtio.audit_lines(rep):
                self.log("   • " + ln)
        return info, (RED if loss else ORANGE)

    def report_cjk(self, path):
        """Quet chu Trung con sot trong SRT; neu co thi liet ke '1: …, 2: …' ra cua so console (nhu tool TTS cu) va ghi tom tat vao khung log."""
        try:
            hits = jobs.scan_cjk(path)
        except Exception:
            hits = []
        self.cjk_hits = hits
        if hits:
            ok = conwin.open_console()
            conwin.write(jobs.cjk_console_text(hits, color=bool(ok or (sys.stdout is not None and sys.stdout.isatty()))))
            self.log("⛔ Còn sót chữ Trung ở %d dòng (đoạn: %s) — xem cửa sổ console. Chưa thể tạo giọng." % (len(hits), jobs.cjk_ranges([h["n"] for h in hits])))
        return hits

    def pick_drafts(self):
        d = filedialog.askdirectory(title="Chọn thư mục chứa các project CapCut (…\\CapCut\\User Data\\Projects\\com.lveditor.draft)", initialdir=self.cfg["drafts"] or None)
        if d:
            self.cfg["drafts"] = d
            self.refresh_projects()

    def refresh_projects(self):
        root = self.cfg["drafts"]
        self.lbl_drafts.configure(text="Thư mục project: %s" % root)
        try:
            self.projs = projects.list_projects(root)
        except Exception as e:
            self.projs = []
            self.log("Không đọc được thư mục project: %s" % e)
        self.covers, self.cards = {}, {}
        for w in self.pin.winfo_children():
            w.destroy()
        keep = self.cfg.get("project", "")
        self.sel_proj = next((p for p in self.projs if p["folder"] == keep), None)
        if not self.projs:
            tk.Label(self.pin, text="Không thấy project nào ở thư mục này.\nBấm 'Đổi thư mục project' và chọn …\\CapCut\\User Data\\Projects\\com.lveditor.draft", bg=INPUT, fg=MUTED,
                     font=FONT, justify="left").pack(padx=14, pady=14, anchor="w")
            self.update_sel_label()
            return
        for p in self.projs:
            self.make_card(p)
        self.layout_cards()
        self.update_sel_label()
        self._cover_q = list(self.projs)
        self.after(20, self._load_covers)

    def make_card(self, p):
        f = tk.Frame(self.pin, bg=PANEL2, width=CARD_W, height=CARD_H, highlightthickness=2, highlightbackground=PANEL2, cursor="hand2")
        f.pack_propagate(False)
        im = tk.Label(f, bg="#000", fg=MUTED, text="(không có ảnh bìa)", font=(osx.UI, 8))
        im.pack(padx=6, pady=(6, 2), fill="both", expand=False, ipady=0)
        im.configure(width=COVER_W // 7, height=COVER_H // 15)
        nm = tk.Label(f, text=p["name"], bg=PANEL2, fg=TEXT, font=(osx.UI, 9, "bold"), anchor="w", wraplength=CARD_W - 14, justify="left")
        nm.pack(fill="x", padx=8)
        sub = time.strftime("%d/%m %H:%M", time.localtime(p["mtime"])) if p["mtime"] else ""
        if p["dur"]:
            sub += " · " + textplan.fmt_t(p["dur"])
        if p["state"] != "ok":
            sub += " · 🔒"
        tk.Label(f, text=sub, bg=PANEL2, fg=MUTED if p["state"] == "ok" else ORANGE, font=(osx.UI, 8), anchor="w").pack(fill="x", padx=8)
        for w in (f, im, nm) + tuple(f.winfo_children()):
            w.bind("<Button-1>", lambda e, p=p: self.select_project(p))
            w.bind("<Enter>", lambda e, fo=p["folder"]: (setattr(self, "_over_pcv", True), self._hover_card(fo)))
            w.bind("<Leave>", lambda e, fo=p["folder"]: self.after(40, lambda: self._hover_card(fo)))
        self.cards[p["folder"]] = (f, im)

    def _hover_card(self, fold):
        c = self.cards.get(fold)
        if not c:
            return
        f = c[0]
        try:
            x, y = self.winfo_pointerxy()
            inside = f.winfo_rootx() <= x < f.winfo_rootx() + f.winfo_width() and f.winfo_rooty() <= y < f.winfo_rooty() + f.winfo_height()
            on = bool(self.sel_proj and self.sel_proj["folder"] == fold)
            f.configure(highlightbackground=ACCENT if on else (BORDER_HI if inside else PANEL2))
        except tk.TclError:
            pass

    def _load_covers(self):
        n = 0
        while getattr(self, "_cover_q", None) and n < 6:
            p = self._cover_q.pop(0)
            n += 1
            card_ = self.cards.get(p["folder"])
            if not card_ or not p["cover"]:
                continue
            ph = projects.load_cover(p["cover"], COVER_W, COVER_H, os.path.join(DATA, "covers"), audio.ffmpeg())
            if ph is not None:
                self.covers[p["folder"]] = ph
                try:
                    card_[1].configure(image=ph, text="", width=ph.width(), height=ph.height())
                except Exception:
                    pass
        if getattr(self, "_cover_q", None):
            self.after(15, self._load_covers)

    def layout_cards(self):
        if not self.cards:
            return
        w = max(self.pcv.winfo_width(), CARD_W)
        cols = max(1, w // (CARD_W + 8))
        q = self.v_search.get().strip().lower()
        shown = 0
        for p in self.projs:
            f = self.cards.get(p["folder"])
            if not f:
                continue
            f = f[0]
            if q and q not in p["name"].lower():
                f.grid_forget()
                continue
            f.grid(row=shown // cols, column=shown % cols, padx=4, pady=4, sticky="nw")
            shown += 1
        self.paint_selected()

    def select_project(self, p):
        self.sel_proj = p
        self.cfg["project"] = p["folder"]
        if self.v_mode.get() in ("edit", "edit_align"):                      # chon project CapCut = muon lam vao CapCut, khong phai Tu can
            self.v_mode.set("insert")
        self.paint_selected()
        self.update_sel_label()

    def paint_selected(self):
        for fold, (f, im) in self.cards.items():
            on = bool(self.sel_proj and self.sel_proj["folder"] == fold)
            f.configure(highlightbackground=ACCENT if on else PANEL2)

    def update_sel_label(self):
        self.refresh_ref()
        p = self.sel_proj
        if not p:
            self.lbl_sel.configure(text="Chưa chọn project.", fg=MUTED)
        elif p["state"] != "ok":
            self.lbl_sel.configure(text="Đã chọn: %s — ⚠ không đọc được nội dung (có thể CapCut đã mã hóa). Dùng 'Tạo project mới' hoặc 'Chỉ xuất file audio'." % p["name"], fg=ORANGE)
        else:
            self.lbl_sel.configure(text="✔ Đã chọn: %s   (%s)" % (p["name"], p["folder"]), fg=GREEN)

    def need_project(self, what, ask_running=True):
        """Project dang chon + doc duoc? (dung cho Tu can chinh / Xoa TTS). Tra ve project hoac None (da bao loi)."""
        proj = self.sel_proj
        if not proj:
            messagebox.showinfo("Chưa chọn project", "Bấm vào ảnh bìa của project CapCut cần %s." % what, parent=self)
            return None
        if proj["state"] != "ok":
            messagebox.showinfo("Không đọc được project", "Project này CapCut đã mã hóa/không có file nội dung đọc được nên tool không %s được." % what, parent=self)
            return None
        if ask_running and projects.capcut_running() and not messagebox.askyesno("CapCut đang mở", "CapCut đang chạy. Nếu project này đang mở, CapCut có thể ghi đè thay đổi.\nNên ĐÓNG CapCut trước.\n\nVẫn tiếp tục?", parent=self):
            return None
        return proj

    def pick_local_video(self):
        path = filedialog.askopenfilename(parent=self, title="Chọn video gốc để tự căn",
                                         filetypes=[("Video", "*.mp4 *.mov *.mkv *.m4v *.webm *.avi *.mts *.ts"),
                                                    ("Tất cả tệp", "*.*")])
        if path:
            self.v_local_video.set(path)

    def start_srt_local(self):
        # Tu can vao timeline Edit, khong doi che do dang luu cho nut CapCut.
        self.start_srt(force_mode="edit_align")

    def send_srt_to_edit(self, pieces, cues, source, source_gain, gain, style, voice_name, voice_rate=None, video_rate=1.):
        self.show_tab("edit")
        view = self.views.get("edit")
        if self.tab != "edit" or not view or not view.page:
            return
        try:
            view.page.import_srt_voice(pieces, cues, source, source_gain, gain, style, voice_name, voice_rate, video_rate)
        except Exception as exc:
            messagebox.showerror("Edit video", "Không thêm được giọng đã tạo vào Edit:\n%s" % exc, parent=self)

    def open_local_draft(self, path):
        self.show_tab("edit")
        view = self.views.get("edit")
        if self.tab == "edit" and view and view.page:
            view.page.open_aligned_draft(path)

    def start_srt(self, force_mode=None):
        srt = self.v_srt.get().strip()
        if not srt or not os.path.isfile(srt):
            messagebox.showinfo("Thiếu SRT", "Chọn tệp SRT trước.")
            return
        self.load_srt_info()
        if not self.cues:
            messagebox.showinfo("SRT trống", "Tệp SRT không có dòng nào đọc được.")
            return
        mode, xl = force_mode or self.v_mode.get(), self.v_xl.get()
        to_edit = mode in ("edit", "edit_align")
        source = self.v_local_video.get().strip() if to_edit else ""
        if mode=="edit_align" and not source:
            messagebox.showinfo("Chưa chọn video", "Chọn Video gốc ở mục 1 để tự căn vào Edit.", parent=self)
            return
        if source and not os.path.isfile(source):
            messagebox.showinfo("Không tìm thấy video", "Chọn lại file hoặc để trống để dùng timeline hiện tại.", parent=self)
            return
        want_audio = xl in ("both", "audio")                 # "Chi chu" = khong doc giong
        if not want_audio and mode in ("none", "edit", "edit_align"):
            messagebox.showinfo("“Chỉ chữ” cần project", "“Chỉ chữ” thêm phụ đề vào project CapCut nên cần chọn “Chèn vào project đã chọn” hoặc “Tạo project mới”.\n"
                                "(“Chỉ xuất file audio” không có chữ để thêm.)")
            return
        if want_audio and self.cjk_hits:                     # con chu Trung -> CHAN, khong cho doc TTS
            hits = self.cjk_hits
            try:
                self.attributes("-topmost", True)
                self.after(400, lambda: self.attributes("-topmost", False))
                self.lift()
            except Exception:
                pass
            messagebox.showerror("Còn sót chữ Trung", "Tệp SRT còn sót chữ Trung ở %d dòng:\nđoạn %s\n\nGiọng CapCut sẽ báo lỗi khi gặp chữ Trung nên chương trình KHÔNG tạo giọng.\n"
                                 "Danh sách từng dòng (1:, 2:, …) đã in ở cửa sổ console. Hãy dịch hết rồi thêm lại tệp SRT.\n(Muốn chỉ thêm chữ thì chọn “Xử lý: Chỉ chữ”.)" %
                                 (len(hits), jobs.cjk_ranges([h["n"] for h in hits])[:300]), parent=self)
            return
        cues = list(self.cues)
        vmain, voices, spk, clone = None, None, None, None
        if self.duo_on():                                    # hai nguoi: bo the [Nam]/[Nu] khoi chu doc + phu de, chon giong theo nguoi noi
            cues, spk = speakers.prepare(cues)
            if want_audio:
                vmain, voices = self.duo_plan()
                used = set(speakers.voices_for(cues, vmain, voices))
                odd = speakers.leftover(cues)
                if odd and not messagebox.askyesno("Còn thẻ người nói lạ", "Các dòng %s còn thẻ người nói viết lạ ở đầu dòng (ví dụ [Nam 1], [Nam - Hùng]) mà app không nhận ra,\nnên thẻ đó sẽ bị ĐỌC THÀNH TIẾNG và dòng dùng giọng chính.\n\nChỉ nhận: [Nam] [Nữ] (Nam) {Nữ} Nam: Nữ: [F] [M].\nSửa lại SRT cho đúng rồi chạy lại?  Bấm «Không» = vẫn chạy như hiện tại." % jobs.cjk_ranges(odd)[:200], parent=self):
                    return
                if not spk[speakers.NAM] and not spk[speakers.NU] and not messagebox.askyesno(
                        "SRT chưa có thẻ [Nam] / [Nữ]", "Đang bật «Lồng tiếng hai người» nhưng tệp SRT không có dòng nào gắn thẻ [Nam] hoặc [Nữ] ở đầu dòng,\nnên TẤT CẢ các dòng sẽ đọc bằng giọng chính.\n\nVẫn tiếp tục?", parent=self):
                    return
                if "" in used and not self.voice_ready():
                    return
                names = [speakers.clone_name(x) for x in used if speakers.is_clone(x)]
                if names:
                    clone = vieneu_voices.DubReader(self.clone_voices())
                    why = clone.check(names)
                    if why:
                        messagebox.showwarning("Chưa đọc được giọng ★", why, parent=self)
                        return
        elif want_audio and not self.voice_ready():
            return
        vs = self.video_speed() if mode in ("insert", "edit", "edit_align") else 1.0                        # toc do dat len VIDEO (1.0 = khong doi). Moc SRT giu nguyen: SRT lay sau khi da chinh toc do (tab Lay sub / Dich) da la moc cua video moi
        if vs == 1.0 and self.video_speed() != 1.0:
            self.log("Tốc độ video gốc chỉ áp khi chèn vào project đã chọn hoặc gửi sang Edit; lần này bỏ qua.")
        proj = self.sel_proj
        if mode == "insert":
            if not proj:
                messagebox.showinfo("Chưa chọn project", "Bấm vào ảnh bìa của project CapCut cần chèn (hoặc đổi 'Cách làm').")
                return
            if proj["state"] != "ok":
                messagebox.showinfo("Không đọc được project", "Project này CapCut đã mã hóa/không có file nội dung đọc được.\nHãy chọn 'Tạo project mới' hoặc 'Chỉ xuất file audio'.")
                return
            if not self.proj_free(proj, "chèn giọng"):
                return
            if projects.capcut_running() and not messagebox.askyesno("CapCut đang mở", "CapCut đang chạy. Nếu project này đang mở, CapCut có thể ghi đè thay đổi.\nNên ĐÓNG CapCut trước.\n\nVẫn chèn?"):
                return
        c = self.common()
        o = dict(limit=c["limit"], trim=c["trim"], workers=c["workers"], max_speed=1.0, min_gap=0.0,
                 fmt=(self.v_fmt.get() or "mp3"), pitch=c["pitch"], link=c["link"], comma=c["comma"])
        o["local_rate"] = to_edit
        o["voice_fx"] = voicefx.for_output(self.vfx_items, c["vfx"])[0] if to_edit else ""
        native_vfx = [key for key in c["vfx"] if key != voicefx.LOCAL_SWEET]
        o["clips"] = mode in ("insert", "new") and bool(self.v_split.get())
        if to_edit:
            o.update(fmt="wav", clips=True, separate_only=True)  # mỗi câu là một lớp, không cần ghép audio dài
        if mode in ("insert", "new") and not o["clips"]:      # ca bai la MOT file dai chen vao CapCut: dung WAV (mp3 VBR dai bi CapCut tua lech, thoai chay som hon song am / phu de)
            o["mix_fmt"] = "wav"
        spd, db_t, db_s = self.audio_params()
        native = o["clips"] and mode in ("insert", "new") and abs(spd - 1.0) >= 0.005
        if native:                                           # toc do dat THANG tren tung clip trong CapCut (file giong giu toc do goc)
            o["clip_speed"], o["clip_pitch"] = spd, bool(c["link"])
        if voices is not None:
            o["voices"] = voices
            if clone is not None:
                o["clone"] = clone
        subs = mode in ("insert", "new") and xl in ("both", "text")
        cover_on = mode in ("insert", "new") and self.cover_mode() != "off"
        sub_style = None
        edit_text = None
        voice_label = (self.v_voice.get() or "").strip()
        if to_edit and xl in ("both", "text"):        # chu cua ban dung Edit lay dung phong / kieu / co / vi tri da chon o muc 2
            edit_text, notes = edit_style.from_sub_style(
                dict(size=fnum(self.v_subsize, 5.0, 1.0, 60.0), look=copy.deepcopy(self.tiles.selected()), pos=self.pos_dict(),
                     font=self.font_member_of(self.v_font.get()) or None), self.v_font.get())
            for n in notes:
                self.log(n)
        if subs or cover_on:                                 # kieu chu / vi tri / vung che chi can khi co chu hoac co lop che
            sub_style = self.sub_style()
            if sub_style is None:
                return
        out_dir = self.v_sfolder.get().strip() or os.path.dirname(os.path.abspath(srt))
        os.makedirs(out_dir, exist_ok=True)
        base = textplan.unique_base(out_dir, textplan.BAD_FN.sub("", os.path.splitext(os.path.basename(srt))[0]).strip() + " (%s)" % appinfo.NAME, (".mp3", ".wav", ".m4a"))
        drafts = self.cfg["drafts"]
        srt_name = os.path.splitext(os.path.basename(srt))[0]
        vol_t = projects.db_to_vol(db_t)                                            # am luong giong doc (dB nhu CapCut; 0 dB = giu nguyen)
        vol_s = None if abs(db_s) < 0.05 else projects.db_to_vol(db_s)              # am luong video goc; 0 dB = khong dong vao video

        def write_sub_srt(folder):
            import srtio
            f = os.path.join(folder, "phude.srt")
            srtio.write_srt([dict(start=x["start"], end=x["end"], text=x["text"]) for x in cues], f)
            return f

        issues = []                                          # loi that khi them phu de / che sub (projects.* ghi vao day) -> hien trong thong bao cuoi, khong chi nam trong log

        def cover_note():
            return "\nĐã thêm lớp che sub cũ — xóa bằng nút 🗑 ở mục 4." if (cover_on and mode == "insert" and not any("che sub" in x or "Blur" in x for x in issues)) else ""

        def issue_note():
            return ("\n⚠ " + "\n⚠ ".join(issues)) if issues else ""

        def fn_text_only(job):                               # chi chu: khong goi giong, khong ffmpeg
            tmpd = tempfile.mkdtemp(prefix="autostudio_sub_")
            try:
                job.prog(5, "Đang đọc SRT…")
                srt_norm = write_sub_srt(tmpd)
                job.prog(30, "Đang chèn phụ đề vào project CapCut…")
                if mode == "insert":
                    projects.insert_audio(proj, [], appinfo.TRACK, srt_norm, True, job.log, sub_style, issues=issues, vspeed=vs if vs != 1.0 else None)
                    msg = "Đã thêm %d dòng phụ đề vào project '%s' (không có giọng đọc). Video giữ nguyên.%s" % (len(cues), proj["name"], cover_note())
                else:
                    pth = projects.create_project(drafts, srt_name + " phụ đề", [], srt_norm, True, log=job.log, sub=sub_style, issues=issues)
                    msg = "Đã tạo project mới: %s (chỉ có phụ đề %d dòng)." % (os.path.basename(pth), len(cues))
            finally:
                shutil.rmtree(tmpd, ignore_errors=True)
            job.call(self.refresh_projects)
            for x in issues:
                job.log("⚠ " + x)
            job.done(True, msg + issue_note(), ORANGE if issues else None)

        if mode=="edit_align":
            local_min=fnum(self.v_minv,.1,.1,.95)
            local_late=fnum(self.v_late,0.,0.,5.)

        def fn(job):
            try:
                if mode == "edit_align":
                    job.prog(2, "Đang kiểm tra video gốc và mốc SRT…")
                    media=local_align.probe(source)
                    sdur=media["dur"]/vs
                    local_align.check_cues(cues,sdur)
                    lmin=min(.95,max(local_min,.1/vs)) if vs<1.0 else local_min
                    o["local_layout"]=lambda placements: local_align.plan(placements,sdur,lmin,local_late)
                if spk is not None:
                    job.log("Lồng tiếng hai người: " + speakers.summary(spk))
                r = jobs.run_srt(job.engine, cues, vmain or c["voice"], c["rate"], out_dir, base, o, job.prog, job.cancel, None)
            except BaseException:
                projects.drop_unfinished_dir(os.path.join(out_dir, base))       # huy/loi giua chung -> khong de lai thu muc rong / do dang chiem may
                raise
            finally:
                if clone is not None:
                    clone.close()                                                # tha model giong ★ khoi RAM
            st = r["stats"]
            job.log("Tạo giọng + giải mã %d câu mất %.1f giây (cả tác vụ %.1f giây) • %s" % (st["cues"], st.get("net_sec", 0.0), st.get("sec", 0.0), st.get("mode", "")))
            if st.get("clip_speed", 1.0) != 1.0:
                msg = "Xong! %d/%d câu → %s (tốc độ %.2fx%s được đặt trên từng clip trong CapCut)" % (st["ok"], st["cues"], r["mix"], st["clip_speed"], ", đổi cao độ" if o.get("clip_pitch") else "")
            else:
                msg = "Xong! %d/%d câu → %s" % (st["ok"], st["cues"], r["mix"])
                if mode in ("insert", "new") and abs(spd - 1.0) >= 0.005:
                    job.log("Tốc độ %.2f được nướng vào file giọng (vì không tách từng câu). Muốn CapCut hiện tốc độ trên clip: tick «Mỗi câu 1 đoạn riêng»." % spd)
            if mode in ("insert", "new"):
                pieces = [dict(file=p["file"], pos=p["pos"], dur=p["dur"], speed=p.get("clip_speed", 1.0), pitch=bool(o.get("clip_pitch"))) for p in r["placements"]] if o["clips"] else [dict(file=r["mix"], pos=0.0, dur=st["total"])]
                srt_norm = write_sub_srt(r["dir"]) if subs else None
                job.prog(99, "Đang chèn vào project CapCut…")
                if mode == "insert":
                    rep = {}
                    projects.insert_audio(proj, pieces, appinfo.TRACK, srt_norm, subs, job.log, sub_style, vfx=native_vfx, tvol=vol_t, svol=vol_s, issues=issues, stats=rep, vspeed=vs if vs != 1.0 else None)
                    msg += "\nĐã chèn vào project '%s'. Mở CapCut → project này → thấy track '%s'. KHÔNG xóa thư mục: %s" % (proj["name"], appinfo.TRACK, r["dir"])
                    if rep.get("tracks"):
                        msg += "\nProject đã có giọng/phụ đề chèn lần trước → đã THAY bằng bản mới (%d track cũ được bỏ), không bị ghi 2 lần." % rep["tracks"]
                    msg += cover_note()
                    if o["clips"]:
                        msg += "\nVideo chưa bị đụng tới. Nếu có câu đọc đè lên nhau và muốn video khớp lời đọc: đóng CapCut rồi bấm 🎯 Tự Căn Chỉnh Audio (mục 4)."
                else:
                    pth = projects.create_project(drafts, srt_name + " TTS", pieces, srt_norm, subs, log=job.log, sub=sub_style, vfx=native_vfx, tvol=vol_t, issues=issues)
                    msg += "\nĐã tạo project mới: %s. KHÔNG xóa thư mục: %s" % (os.path.basename(pth), r["dir"])
            if mode == "edit":
                pieces = r["placements"]
                subtitles = cues if xl == "both" else []
                job.prog(99, "Đang thêm giọng vào Edit, giữ nguyên phần hình…")
                job.call(lambda: self.send_srt_to_edit(pieces, subtitles, source, projects.db_to_vol(db_s),
                                                      vol_t, edit_text, voice_label, spd, vs))
                msg += "\nTệp giọng sẵn sàng tại mốc SRT; không tự căn, nối hay mã hóa video."
            elif mode == "edit_align":
                timing=r["local"]
                draft=local_align.write_draft(r["dir"],source,media,r["mix"],timing["voice_end"],
                                              timing["cues"] if xl=="both" else [],projects.db_to_vol(db_s),vol_t,
                                              pieces=r["placements"],style=edit_text,voice_name=voice_label,
                                              speed=vs,stretch=timing["items"] if timing["stretched"] else None,voice_rate=spd)
                job.prog(99,"Đang mở bản dựng đã căn trong Edit…")
                job.call(lambda:self.open_local_draft(draft))
                msg += "\nĐã căn trong bản dựng Edit, không nối hay mã hóa lại video."
                if timing["pushed"]:msg += "\n⚠ %d câu phải lùi thêm do chạm giới hạn làm chậm." % timing["pushed"]
            if o["voice_fx"]:
                msg += "\nĐã áp bộ lọc Ngọt ngào cục bộ lên file giọng."
            if mode not in ("insert", "new") and any(not voicefx.is_sweet(next((it for it in self.vfx_items if it["key"] == key), None)) for key in c["vfx"]):
                msg += "\nHiệu ứng CapCut khác chỉ áp khi mở project CapCut."
            if to_edit:
                msg += "\nTốc độ giọng %.2f× đã áp vào file giọng, không bị áp lần hai trong Edit." % spd
            if st["failed"]:
                msg += "\n⚠ %d câu lỗi (xem bao_cao.txt)." % st["failed"]
            if st["over"]:
                msg += " %d câu đọc dài hơn khung nên chồng lên câu sau (giữ đúng mốc SRT)." % st["over"]
            job.call(self.refresh_projects)
            for x in issues:
                job.log("⚠ " + x)
            job.done(r["mix"], msg + issue_note(), ORANGE if issues else None)
        if want_audio:
            self.launch("srt", "Lồng tiếng SRT", fn, ST_SRT, need_engine=True, start_text="Đang chuẩn bị tạo giọng…", proj=proj if mode == "insert" else None)
        else:
            self.launch("srt", "Thêm phụ đề SRT", fn_text_only, ST_SUBS, need_ffmpeg=False, start_text="Đang chuẩn bị thêm phụ đề…", proj=proj if mode == "insert" else None)

    # ------------------------------------------------------------ tu can chinh audio
    def start_align(self):
        if self.v_mode.get() in ("edit", "edit_align"):
            self.start_srt(force_mode="edit_align")
            return
        """Bam la LAM LUON, khong hoi gi (project luon duoc sao luu; nut 🗑 tra video ve nhu cu)."""
        proj = self.need_project("căn chỉnh", ask_running=False)
        if proj is None or not self.proj_free(proj, "căn chỉnh"):
            return
        was_open = projects.capcut_running()

        minv = fnum(self.v_minv, 0.1, 0.1, 0.95)
        late = fnum(self.v_late, 0.0, 0.0, 5.0)

        def fn(job):
            r = align.run(proj, log=job.log, progress=job.prog, cancel=job.cancel, confirm=None, min_speed=minv, late=late)
            msg = r["msg"]
            if was_open and r.get("changed"):
                msg += "\n⚠ CapCut đang mở: hãy ĐÓNG CapCut rồi mở lại project để thấy kết quả (nếu CapCut tự lưu đè thì bấm căn chỉnh lại)."
            if r.get("cancelled"):
                job.done(None, msg, ORANGE)
            else:
                job.done(True, msg, ORANGE if (was_open and r.get("changed")) else None)
        self.launch("proj", "Căn chỉnh · " + short(proj["name"]), fn, ST_ALIGN, start_text="Đang phân tích project…", proj=proj)

    # ------------------------------------------------------------ gop clip (sau khi can chinh) + hoan tac
    def start_gop(self, with_video=False):
        """with_video=False: CHI gop giong TTS (nhanh). True: gop giong + render lai video chinh thanh 1 clip (cham)."""
        proj = self.need_project("gộp clip", ask_running=False)
        if proj is None or not self.proj_free(proj, "gộp clip"):
            return
        do_a, do_v = True, bool(with_video)
        was_open = projects.capcut_running()
        if was_open and not messagebox.askyesno("CapCut đang mở", "CapCut đang chạy. Nếu project này đang mở, CapCut có thể ghi đè thay đổi.\nNên ĐÓNG CapCut trước.\n\nVẫn gộp?", parent=self):
            return

        def fn(job):
            r = gop.run(proj, do_a, do_v, log=job.log, progress=job.prog, cancel=job.cancel, confirm=lambda t: job.ask("Gộp thành 1 clip", t))
            msg = r["msg"]
            if r.get("cancelled"):
                job.done(None, msg, ORANGE)
                return
            if was_open and r.get("changed"):
                msg += "\n⚠ CapCut đang mở: hãy ĐÓNG CapCut rồi mở lại project để thấy kết quả."
            job.done(True if r.get("changed") else None, msg, ORANGE if (was_open and r.get("changed")) else None)
        self.launch("proj", ("Gộp video + audio · " if do_v else "Gộp audio · ") + short(proj["name"]), fn, ST_GOP, start_text="Đang phân tích project…", proj=proj)

    def start_gop_undo(self):
        proj = self.need_project("hoàn tác gộp")
        if proj is None or not self.proj_free(proj, "hoàn tác gộp"):
            return
        stamp, ents = projects.gop_undo_entries(proj)
        if not ents:
            messagebox.showinfo("Chưa có gì để hoàn tác", "Project '%s' chưa được gộp bằng nút 🧩 (hoặc bản sao lưu trước khi gộp không còn)." % proj["name"], parent=self)
            return
        if not messagebox.askyesno("Hoàn tác lần gộp gần nhất", "Khôi phục project '%s' về trước lần gộp gần nhất (%d file nội dung).\nMọi chỉnh sửa bạn làm trong CapCut SAU lúc gộp sẽ mất. File đã gộp vẫn còn trên đĩa.\n\nTiếp tục?" %
                                   (proj["name"], len(ents)), parent=self):
            return

        def fn(job):
            job.prog(30, "Đang khôi phục project…")
            r = gop.undo(proj, log=job.log)
            job.done(True if r["restored"] else None, r["msg"])
        self.launch("proj", "Hoàn tác gộp · " + short(proj["name"]), fn, ST_UNDO, need_ffmpeg=False, start_text="Đang khôi phục project…", proj=proj)

    # ------------------------------------------------------------ xoa text + audio TTS khoi project
    def start_clear(self):
        proj = self.need_project("xóa")
        if proj is None or not self.proj_free(proj, "xóa"):
            return
        try:
            info = projects.tts_info(proj)
        except Exception as e:
            messagebox.showerror(appinfo.NAME, str(e), parent=self)
            return
        if not info["tracks"]:
            messagebox.showinfo("Không có gì để xóa", "Project '%s' không có track giọng TTS, phụ đề hay lớp che sub do %s chèn vào." % (proj["name"], appinfo.NAME), parent=self)
            return
        parts = []
        if info["audio"]:
            parts.append("%d đoạn audio TTS" % info["audio"])
        if info["text"]:
            parts.append("%d dòng phụ đề (text)" % info["text"])
        if info["cover"]:
            parts.append("%d lớp che sub cũ" % info["cover"])
        what = (", ".join(parts[:-1]) + " và " + parts[-1]) if len(parts) > 1 else (parts[0] if parts else "các track do %s thêm" % appinfo.NAME)
        restore = False
        if info["aligned"] and info["can_restore"]:
            r = messagebox.askyesnocancel(
                "Xóa text & audio TTS", "Sẽ xóa %s khỏi project '%s'.\n\nProject này ĐÃ được tự căn chỉnh (video bị cắt/làm chậm).\n\n"
                "• Có: xóa TTS VÀ trả video về trước khi căn chỉnh (nên chọn để đọc lại cho khớp mốc SRT).\n"
                "• Không: chỉ xóa TTS, giữ video như hiện tại.\n"
                "• Hủy: không làm gì.\n\n(Mọi chỉnh sửa bạn làm trong CapCut SAU lúc căn chỉnh sẽ mất nếu chọn Có. Luôn có bản sao lưu %s*)" % (what, proj["name"], appinfo.BAK_TAG),
                parent=self)
            if r is None:
                return
            restore = bool(r)
        else:
            if not messagebox.askyesno("Xóa text & audio TTS", "Sẽ xóa %s khỏi project '%s'.\nVideo và các track khác giữ nguyên. Luôn có bản sao lưu (%s*).\n\nTiếp tục?" %
                                       (what, proj["name"], appinfo.BAK_TAG), parent=self):
                return
        dirs = info["dirs"]

        def fn(job):
            job.prog(5, "Đang quét project…")
            job.prog(40, "Đang dọn track giọng + phụ đề…")
            r = projects.remove_tts(proj, restore_video=restore, log=job.log)
            job.prog(90, "Đã ghi lại project.")
            msg = r["msg"]
            if dirs:
                size = sum(projects.dir_size(d) for d in dirs)
                if job.ask("Xóa luôn file audio nguồn?", "Thư mục audio đã tạo cho lần đọc này (%d thư mục, %.1f MB):\n%s\n\nXóa luôn để khỏi chiếm chỗ và khỏi lẫn với lần đọc mới?" %
                           (len(dirs), size / 1048576.0, "\n".join(dirs[:4]))):
                    n = projects.delete_output_dirs(dirs, job.log)
                    msg += "\nĐã xóa %d thư mục audio nguồn." % n
                else:
                    msg += "\nGiữ lại thư mục audio nguồn."
            msg += "\nGiờ có thể 'Tạo giọng cho tệp SRT' lại — không bị đè lên audio cũ."
            job.done(True, msg)
        self.launch("proj", "Xóa TTS · " + short(proj["name"]), fn, ST_CLEAR, need_ffmpeg=False, start_text="Đang quét project…", proj=proj)

    # ------------------------------------------------------------ don audio TTS sau khi xuat video xong
    def start_tidy(self):
        """Xoa cac thu muc audio TTS (mp3 tung cau...) cua project dang chon + thu muc '(Auto Studio)' rong. KHONG dong vao project."""
        proj = self.sel_proj
        if not proj:
            messagebox.showinfo("Chưa chọn project", "Bấm vào ảnh bìa của project CapCut vừa xuất video xong.", parent=self)
            return
        if proj["state"] != "ok":
            messagebox.showinfo("Không đọc được project", "Project này CapCut đã mã hóa/không có file nội dung đọc được nên tool không biết audio nằm ở đâu.", parent=self)
            return
        if projects.capcut_running() and not messagebox.askyesno(
                "CapCut đang mở", "CapCut đang chạy. Nếu video CHƯA xuất xong thì đừng dọn — CapCut còn cần đọc các file audio này.\n\nVideo đã xuất xong, vẫn dọn?",
                icon="warning", default="no", parent=self):
            return
        try:
            info = projects.tts_info(proj)
        except Exception as e:
            messagebox.showerror(appinfo.NAME, str(e), parent=self)
            return
        out_dir = self.v_sfolder.get().strip() or os.path.dirname(os.path.abspath(self.v_srt.get().strip() or "."))
        dirs = list(info["dirs"])
        empties = projects.find_empty_output_dirs(out_dir, "(%s" % appinfo.NAME)
        empties = [d for d in empties if d not in dirs]
        if not dirs and not empties:
            messagebox.showinfo("Không có gì để dọn", "Project '%s' không có thư mục audio nào do %s tạo (hoặc đã dọn rồi), và không có thư mục rỗng nào trong:\n%s" % (proj["name"], appinfo.NAME, out_dir), parent=self)
            return
        size = sum(projects.dir_size(d) for d in dirs)
        lines = []
        if dirs:
            lines.append("• %d thư mục audio của project '%s' (%.1f MB):\n    %s" % (len(dirs), proj["name"], size / 1048576.0, "\n    ".join(dirs[:4]) + ("\n    …" if len(dirs) > 4 else "")))
        if empties:
            lines.append("• %d thư mục rỗng do lần tạo giọng bị hủy/lỗi (không có gì bên trong)." % len(empties))
        warn = ("\n\nCHỈ bấm Có khi đã XUẤT VIDEO xong trong CapCut. Project vẫn còn nhưng các đoạn giọng sẽ báo thiếu file — muốn sửa/xuất lại thì phải tạo giọng lại."
                if dirs else "")
        if not messagebox.askyesno("Dọn audio TTS", "Sẽ xóa:\n%s%s\n\nTiếp tục?" % ("\n".join(lines), warn), icon="warning", default="no", parent=self):
            return

        def fn(job):
            job.prog(5, "Đang quét…")
            job.prog(60, "Đang xóa audio…")
            n = projects.delete_output_dirs(dirs, job.log) if dirs else 0
            e = projects.delete_empty_dirs(empties, job.log)
            parts = []
            if n:
                parts.append("%d thư mục audio (%.1f MB)" % (n, size / 1048576.0))
            if e:
                parts.append("%d thư mục rỗng" % e)
            job.call(self.refresh_projects)
            job.done(True, ("Đã dọn " + " + ".join(parts) + ".") if parts else "Không xóa được gì (thư mục đã bị xóa/đang được dùng).")
        self.launch("proj", "Dọn audio TTS · " + short(proj["name"]), fn, ST_TIDY, need_ffmpeg=False, start_text="Đang quét…", proj=proj)

    # ------------------------------------------------------------ dong
    def busy_list(self):
        """Ten cac viec dang chay (de hien trong hop thoai thoat)."""
        out = [j.title for j in self.running.values()] + [w["title"] for w in self.waiting.values()]
        names = {t.key: re.sub(r"^[^\w]+", "", t.label) for t in tabs.TOOLS}
        if self.sub is not None:
            for k in ("translate", "asr", "asrbili", "extract"):
                try:
                    if self.sub.busy(k):
                        out.append(names.get(k, k))
                except Exception:
                    pass
        for k, v in self.views.items():
            try:
                if v.busy():
                    out.append(names.get(k, k))
            except Exception:
                pass
        return out

    def _ask_exit_native(self, busy):
        """Du phong khi hop thoai thoat cua chuong trinh bi loi: hop thoai he thong (Windows MessageBox, luon o tren cung). Co = Thoat han, Khong = Thu nho, Huy = O lai."""
        txt = "Thoát hẳn %s?\n\n«Có» = thoát hẳn   «Không» = thu nhỏ   «Hủy» = ở lại" % appinfo.NAME
        if busy:
            txt = "Đang có %d việc chạy — thoát hẳn sẽ DỪNG hết.\n\n" % len(busy) + txt
        if os.name == "nt":
            try:
                import ctypes
                r = ctypes.windll.user32.MessageBoxW(0, txt, appinfo.NAME, 0x3 | 0x20 | 0x40000)      # MB_YESNOCANCEL | MB_ICONQUESTION | MB_TOPMOST
                return {6: "exit", 7: "min"}.get(r, "stay")
            except Exception:
                pass
        try:
            r = messagebox.askyesnocancel(appinfo.NAME, txt, parent=self)
            return "stay" if r is None else ("exit" if r else "min")
        except Exception:
            return "stay"

    def on_close(self, ask=True):
        """Bam X (ask=True): hoi «Thoat han / Thu nho / O lai». Thoat han = dung viec, tat het tien trinh con, thoat cung (khong de treo hay chay an).
        ask=False: do chuong trinh tu dong (cap nhat / khoi dong lai): khong hien hop thoai, chi hoi khi dang co viec."""
        try:
            busy = self.busy_list()
        except Exception:
            busy = []
        if ask:
            try:
                ch = exitdlg.ask_exit(self, busy)
            except Exception as e:                                       # hop thoai loi (hiem): KHONG de im lang khong dong duoc -> hoi bang hop thoai he thong
                try:
                    eng.log("Hop thoai thoat loi: %r" % (e,))
                except Exception:
                    pass
                ch = self._ask_exit_native(busy)
            if ch == "min":
                try:
                    self.iconify()
                except tk.TclError:
                    pass
                return
            if ch != "exit":
                return
        orig = messagebox.askyesno
        if ask:                                                          # da bam «Thoat han» (hop thoai da canh bao cac viec se bi dung): cac tab khong hoi «Van thoat?» them
            messagebox.askyesno = lambda *a, **k: True
        try:
            if self.sub is not None and not self.sub.can_close():        # cac tab Dich / Lay sub tu hoi (ban dich chua luu...)
                return
            for v in self.views.values():                                # cac tab nap tu goi ngoai (SmartCut, Ninh Don...) tu hoi neu can
                if not v.can_close():
                    return
        finally:
            messagebox.askyesno = orig
        n = len(self.running) + len(self.waiting)
        if not ask and n and not messagebox.askyesno("Đang có việc chạy", "Đang chạy %d việc (%s).\nThoát sẽ DỪNG hết các việc này (phần đã tải được giữ lại để tải tiếp lần sau).\n\nVẫn thoát?" %
                                                     (n, ", ".join([j.title for j in self.running.values()] + [w["title"] for w in self.waiting.values()])), parent=self):
            return
        self.full_exit()

    def full_exit(self):
        """Thoat HAN: luu cau hinh, dung moi viec, tat het tien trinh con, dong cua so roi thoat cung. Moi buoc tu bao ve (1 buoc loi khong chan viec thoat);
        co dong ho chot chan: sau 12 giay ma van chua thoat xong thi thoat cung luon (khong bao gio treo)."""
        wd = threading.Timer(12.0, lambda: os._exit(0))
        wd.daemon = True
        wd.start()
        try:
            self.stop_pick_preview()
            self.clear_voice_samples()                              # file nghe thu khong giu lai sau khi dong app
        except Exception as e:
            eng.log("Thoat: xoa file nghe thu loi: %r" % e)

        def step(fn, *a):
            try:
                fn(*a)
            except Exception as e:
                try:
                    eng.log("Thoat: buoc %s loi: %r" % (getattr(fn, "__name__", "?"), e))
                except Exception:
                    pass
        step(lambda: self.save_cfg(force=True))
        if self.sub is not None:
            step(self.sub.close)
        for v in list(self.views.values()):
            step(v.shutdown)
        for j in list(self.running.values()):
            step(j.stop.set)
        step(audio.kill_all)                                           # tat het ffmpeg con chay
        step(procutil.kill_descendants)                                # moi tien trinh con chau con lai (yt-dlp, trinh duyet rieng, tien trinh tai du lieu...)
        step(self.destroy)
        if getattr(self, "_restart", False):
            step(self._spawn_restart)
        if self._exit_fn is not None:
            step(self._exit_fn)
        try:
            sys.stdout.flush()
            sys.stderr.flush()
        except Exception:
            pass
        os._exit(0)


if __name__ == "__main__":
    if "--selftest" in sys.argv:                       # kiem tra ban dong goi/bien dich (xem selftest.py)
        import selftest
        sys.exit(selftest.run(App))
    if len(sys.argv) == 3 and sys.argv[1] == "--startup-smoke":
        # Verify the real App constructor (including eng.Engine and settings)
        # and the normal sidebar route from Lồng tiếng to Edit on installed Windows.
        root = App()
        try:
            root.update_idletasks()
            assert root.tab == "tts" and "edit" in root.nav
            assert hasattr(root, "v_local_video") and hasattr(root, "go_local")
            assert abs(float(root.cfg["rate"]) - 1.17) < 1e-9
            root.show_tab("edit")
            root.update_idletasks()
            import edit_render as _er
            assert root.tab == "edit" and len(root.views["edit"].page.tiles) == len(_er.LOOKS) + 1          # + o «⊘ Bỏ» dau luoi kieu chu
            fixture = os.environ.get("AUTOSTUDIO_SMOKE_LOCAL_VIDEO")
            if fixture:
                assert os.path.isfile(fixture)
                result_folder = os.path.dirname(sys.argv[2])
                voice = os.path.join(result_folder, "voice-fixture.wav")
                import wave
                with wave.open(voice, "wb") as wf:
                    wf.setparams((1, 2, 24000, 0, "NONE", "not compressed"))
                    wf.writeframes(bytes(48000))
                draft = local_align.write_draft(result_folder, fixture, {"size":(320,180),"dur":4.,"audio":False,"fps":25.},
                                                voice, 1., [{"start":0.,"end":1.,"text":"Câu thử"}], .25, 1.)
                root.open_local_draft(draft)
                root.update_idletasks()
                page = root.views["edit"].page
                assert len(page.p["clips"]) == len(page.p["audio"]) == len(page.p["layers"]) == 1
                assert page.p["layers"][0]["text"] == "Câu thử"
            if os.name == "nt":
                # Open the actual Windows tab through the same sidebar as the user.
                root.show_tab("autoplay")
                root.update_idletasks()
                assert root.tab == "autoplay"
                automatic = root.views["autoplay"].page
                assert not automatic.is_busy() and automatic.progressbar.winfo_exists()
                automatic.add_mask()
                saved = automatic.layout["masks"][0].copy()
                automatic.mask_on.set(False)
                automatic.paint()
                assert automatic.layout["masks"][0] == saved
                if fixture:
                    from PIL import Image
                    from autoplay.presets import remember_logo
                    preview_logo = os.path.join(result_folder, "logo-fixture.png")
                    Image.new("RGBA", (32, 16), (255, 0, 0, 180)).save(preview_logo)
                    stored_logo = remember_logo(automatic.root, preview_logo)
                    automatic.layout["logo"] = {"path": stored_logo, "x": .85, "y": .14, "w": .2}
                    automatic.logo_w.set(20)
                    automatic.paint()
                    assert any(k == "Logo kênh" for k, _ in automatic.boxes)
                root.show_tab("edit")
            from ytdl import hub as download_hub
            downloads = download_hub.Page(root, root)
            try:
                downloads.select("scan_api")
                root.update_idletasks()
                assert downloads.cur == "scan_api" and downloads.scan_api.winfo_manager() == "pack"
                assert downloads.scan_api.direct.cookie_file == downloads.dl.cookie_file
                downloads.select("scan")
                assert downloads.scan.winfo_manager() == "pack"
            finally:
                downloads.shutdown()
                downloads.destroy()
            with open(sys.argv[2], "w", encoding="utf-8") as report:
                json.dump({"version": appinfo.VERSION, "tab": root.tab,
                           "retained_rate": root.cfg["rate"], "local_video": bool(fixture), "douyin_api_tab": True, "window": root.title()}, report)
        finally:
            root.destroy()
        sys.exit(0)
    App().mainloop()


