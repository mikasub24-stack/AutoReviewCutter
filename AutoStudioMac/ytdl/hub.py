# -*- coding: utf-8 -*-
"""Trang của mục «Tải video»: một dải thẻ nhỏ ở trên cùng — «📥 Tải video» | «🔎 Quét bộ Douyin» | «Quét bộ Douyin qua API».
 - Thẻ «Tải video»  : ytdl/tab.py (danh sách tải, tiến trình...).
 - Thẻ «Quét bộ Douyin»: ytdl/scantab.py (dán link kênh / bộ sưu tập → danh sách bộ → lấy link → chuyển sang thẻ Tải).
 - Thẻ API: ytdl/scantab_api.py (dùng phiên cookie Douyin, không mở tiện ích).
Auto Studio chỉ thấy 1 trang này (key "ytdl"); mọi lời gọi (is_busy, can_close, shutdown, on_wheel...) được chuyển cho thẻ tương ứng."""
import tkinter as tk
import osx

import theme as T

from . import tab as dltab
from . import scantab, scantab_api

BG, PANEL, BORDER = T.BG, T.PANEL, T.BORDER
TEXT, MUTED, ACCENT = T.TEXT, T.MUTED, T.ACCENT

prepare = dltab.prepare                                   # kiểm tra yt-dlp + đưa deno / aria2c vào PATH (PluginView gọi trước khi tạo trang)

TABS = (("dl", "📥  Tải video"), ("scan", "🔎  Quét bộ Douyin"), ("scan_api", "Quét bộ Douyin qua API"))


class Page(tk.Frame):
    def __init__(self, parent, app):
        super().__init__(parent, bg=BG)
        self.app = app
        self.cur = "dl"
        strip = tk.Frame(self, bg=BG)
        strip.pack(side="top", fill="x", padx=18, pady=(8, 0))
        self.btns = {}
        for key, label in TABS:
            self.btns[key] = self._make_tab(strip, key, label)
        tk.Frame(self, bg=BORDER, height=1).pack(side="top", fill="x", padx=18)          # đường kẻ dưới dải thẻ
        self.body = tk.Frame(self, bg=BG)
        self.body.pack(side="top", fill="both", expand=True)
        self.dl = dltab.Page(self.body, app)
        self.scan = scantab.Page(self.body, app, self)
        self.scan_api = scantab_api.Page(self.body, app, self)
        self.pages = {"dl": self.dl, "scan": self.scan, "scan_api": self.scan_api}
        self.select("dl")

    # ------------------------------------------------------------ dải thẻ
    def _make_tab(self, strip, key, label):
        f = tk.Frame(strip, bg=BG, cursor="hand2")
        f.pack(side="left", padx=(0, 4))
        lb = tk.Label(f, text=label, bg=BG, fg=MUTED, font=(osx.UI, 10, "bold"), padx=14, pady=7, cursor="hand2")
        lb.pack()
        bar = tk.Frame(f, bg=BG, height=3)
        bar.pack(fill="x")
        for w in (f, lb, bar):
            w.bind("<Button-1>", lambda e, k=key: self.select(k))
        lb.bind("<Enter>", lambda e, k=key: self._paint(k, hover=True))
        lb.bind("<Leave>", lambda e, k=key: self._paint(k))
        return {"frame": f, "label": lb, "bar": bar}

    def _paint(self, key, hover=False):
        b, on = self.btns[key], (key == self.cur)
        b["label"].configure(fg=TEXT if (on or hover) else MUTED)
        b["bar"].configure(bg=ACCENT if on else BG)

    def select(self, key):
        if key not in self.pages:
            return
        old = self.cur
        if old != key:
            self._call(self.pages[old], "on_hide")
        self.cur = key
        for k, p in self.pages.items():
            if k == key:
                p.pack(fill="both", expand=True)
            else:
                p.pack_forget()
            self._paint(k)
        if old != key or not getattr(self, "_shown_once", False):
            self._call(self.pages[key], "on_show")
        self._shown_once = True

    @staticmethod
    def _call(page, name):
        f = getattr(page, name, None)
        if f:
            try:
                f()
            except Exception:
                pass

    # ------------------------------------------------------------ cầu nối giữa hai thẻ (thẻ quét gọi sang thẻ tải)
    def add_scanned(self, job, save_txt=True, quiet=False):
        return self.dl.add_scanned(job, save_txt=save_txt, quiet=quiet)

    def show_dl(self):
        self.select("dl")

    # ------------------------------------------------------------ khung Auto Studio
    @property
    def is_busy(self):
        return any(page.is_busy for page in self.pages.values())

    def on_show(self):
        self._call(self.pages[self.cur], "on_show")

    def on_hide(self):
        self._call(self.pages[self.cur], "on_hide")

    def on_wheel(self, e):
        f = getattr(self.pages[self.cur], "on_wheel", None)
        if f:
            f(e)

    def can_close(self):
        return all(page.can_close() for page in self.pages.values())

    def shutdown(self):
        for p in reversed(tuple(self.pages.values())):
            self._call(p, "shutdown")
