# -*- coding: utf-8 -*-
"""DANH SACH TAB (cong cu) cua Auto Studio - moi cong cu la 1 muc o thanh ben trai.

THEM CONG CU MOI (vd tool tao video AI):
  1) Dat ma cua no thanh 1 goi nam canh app.py, vd  animstudio/  co tep  animstudio/tab.py
  2) Them 1 dong vao TOOLS ben duoi:
        Tool("anim", "🎬  Tạo video AI", "CÔNG CỤ", "animstudio.tab"),
  3) Them goi vao build.bat (--include-package=animstudio) va preflight.py.
  Het. Thanh ben, chuyen tab, cham 'dang chay', hoi truoc khi thoat, don dep khi thoat deu do khung nay lo.

TEP  <goi>/tab.py  PHAI CO lop  Page(parent, app)  la tk.Frame:
    Page.is_busy     -> True/False (thuoc tinh hoac ham tra ve True/False): dang chay viec nen -> thanh ben hien cham xanh
    Page.on_show()   (tuy chon) goi moi lan bam vao tab
    Page.on_hide()   (tuy chon) goi khi roi tab (viec nen van chay tiep)
    Page.can_close() (tuy chon) goi khi thoat chuong trinh; tra False = huy thoat (tu hien hop thoai neu can)
    Page.shutdown()  (tuy chon) goi khi thoat: dung viec nen, ghi cau hinh
  va (tuy chon) ham cap module  prepare(app)  goi 1 lan truoc khi tao Page; nem ngoai le neu thieu thu vien -> hien thong bao, tab khong mo.
  Trang chi duoc tao khi bam vao tab lan dau (khoi dong nhanh, nhe RAM).
  Dung giao dien chung: `import theme` (Btn, card, label, entry, textbox, Switch, Seg, Bar, mau BG/PANEL/INPUT/BORDER/TEXT/MUTED/ACCENT...),
  `import tools` (tools.find_ffmpeg / tools.ensure_ffmpeg: DUNG CHUNG 1 ban ffmpeg), `import appinfo`.
  Du lieu rieng cua tab: thu muc  tabs.data_dir("<key>")  = ~/AutoStudioData/<key>.
"""
import importlib, os, re, traceback
from collections import namedtuple

import osx
import tools
import edit_tab  # Includes the lazy Editor page in Windows builds.

Tool = namedtuple("Tool", "key label group source")      # source: "builtin" | "suite" (trang SubVoice) | ten module cua tab (vd "smartcut.tab")

TOOLS = [
    Tool("tts", "🎙  Lồng tiếng CapCut", "CÔNG CỤ", "builtin"),
    Tool("translate", "🌐  Dịch phụ đề SRT", "CÔNG CỤ", "suite"),
    Tool("asr", "🎧  Lấy sub Jianying / CapCut", "CÔNG CỤ", "suite"),
    Tool("asrbili", "🎧  Lấy sub Bilibili", "CÔNG CỤ", "suite"),
    Tool("extract", "🎞  Quét hardsub (OCR)", "CÔNG CỤ", "suite"),
    Tool("ninhdon", "🗣  Trình đọc văn bản", "CÔNG CỤ", "ninhdon.tab"),
    Tool("smartcut", "✂  SmartCut", "CÔNG CỤ", "smartcut.tab"),
    Tool("edit", "🎞  Edit video", "CÔNG CỤ", "edit_tab"),
    Tool("ytdl", "📥  Tải video", "CÔNG CỤ", "ytdl.hub"),
    Tool("data", "⬇  Tải dữ liệu cần thiết", "HỆ THỐNG", "datahub.tab"),
    Tool("update", "🔄  Cập nhật phần mềm", "HỆ THỐNG", "selfupdate.tab"),
    Tool("home", "🗂  Dữ liệu & sao lưu", "HỆ THỐNG", "suite"),
    Tool("theme", "🎨  Giao diện", "HỆ THỐNG", "themepage"),
    Tool("license", "🔑  Bản quyền", "HỆ THỐNG", "licensepage"),
]
if not osx.EDIT_ON:                                      # ban Mac: khong co tab Edit
    TOOLS = [t for t in TOOLS if t.key != "edit"]
KEYS = [t.key for t in TOOLS]
DEFAULT = "tts"


def get(key):
    for t in TOOLS:
        if t.key == key:
            return t
    return None


def groups():
    """[(ten nhom, [Tool...])] theo thu tu xuat hien."""
    out = []
    for t in TOOLS:
        if not out or out[-1][0] != t.group:
            out.append((t.group, []))
        out[-1][1].append(t)
    return out


def data_dir(key):
    p = os.path.join(tools.DATA, key)
    try:
        os.makedirs(p, exist_ok=True)
    except OSError:
        pass
    return p


class PluginView:
    """Boc 1 tab nap tu goi ngoai (tep <goi>/tab.py): nap + tao trang lan dau bam vao, an / hien, hoi busy / can_close / shutdown."""

    def __init__(self, app, tool):
        self.app, self.tool, self.page, self.err = app, tool, None, ""

    def load(self):
        """True neu trang da san sang. That bai: self.err la ly do (de hien thong bao)."""
        if self.page is not None:
            return True
        app = self.app
        ov = None
        try:
            app.config(cursor="watch")
            app.update_idletasks()
            try:
                import splash
                ov = splash.Overlay(app.main, "Đang tải %s…" % re.sub(r"^\W+", "", self.tool.label))
            except Exception:
                ov = None
            mod = importlib.import_module(self.tool.source)
            prep = getattr(mod, "prepare", None)
            if prep:
                prep(app)
            self.page = mod.Page(app.main, app)
            return True
        except Exception:
            self.err = traceback.format_exc()
            self.page = None
            return False
        finally:
            if ov is not None:
                ov.close()
            try:
                app.config(cursor="")
            except Exception:
                pass

    def show(self):
        self.page.pack(fill="both", expand=True)
        self._call("on_show")

    def hide(self):
        if self.page is not None:
            self.page.pack_forget()
            self._call("on_hide")

    def busy(self):
        if self.page is None:
            return False
        b = getattr(self.page, "is_busy", False)
        try:
            return bool(b() if callable(b) else b)
        except Exception:
            return False

    def can_close(self):
        if self.page is None:
            return True
        f = getattr(self.page, "can_close", None)
        try:
            return True if f is None else bool(f())
        except Exception:
            return True

    def shutdown(self):
        self._call("shutdown")

    def _call(self, name):
        f = getattr(self.page, name, None) if self.page is not None else None
        if f:
            try:
                f()
            except Exception:
                try:
                    import engine
                    engine.log("%s.%s loi:\n%s" % (self.tool.key, name, traceback.format_exc()))
                except Exception:
                    pass

