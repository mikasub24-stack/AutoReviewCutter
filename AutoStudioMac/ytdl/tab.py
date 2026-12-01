# -*- coding: utf-8 -*-
"""Tab «Tai video» cua Auto Studio: dan link YouTube / Douyin / TikTok / Bilibili... (nhieu link, playlist, 'Hang loat' co danh so tap) -> tai bang yt-dlp.
 - Danh sach tai dang CHU (moi video mot dong: ☐ · # · ten · % · trang thai; xong co ✔ va van nam trong danh sach; ytdl/listview.py): tien do, toc do, thoi gian con lai; tam dung / tiep tuc (chuot phai / Space); tu thu lai toi da 5 lan; tai song song 1..50 hoac khong gioi han.
 - Tang toc: 'Nhanh' / 'Toi da' (nhieu manh dong thoi) hoac 'Sieu toc' (aria2c 16 ket noi, can tai aria2c o tab «Tai du lieu can thiet»).
 - YouTube can deno (cung tai o tab «Tai du lieu can thiet»); ghep video + am thanh dung CHUNG ffmpeg cua Auto Studio.
 - Cookie: quet tu trinh duyet / dan tay / nap file cookies.txt. Douyin: tai thang tu trang share, hoac dung link truc tiep tu extension.
 - Du lieu: ~/AutoStudioData/ytdl (settings.json, cookies.txt). Phan xu ly nam o core.py (khong dung tkinter)."""
import os, re, sys, time, queue, shutil, subprocess, threading
import osx

import tkinter as tk
from tkinter import ttk, filedialog, messagebox

import appinfo, tools, tabs
import theme as T
from theme import Btn, Switch, Bar, VScroll, card, entry as t_entry

from . import core, bridge
from . import listview as LV

KEY = "ytdl"
BG, PANEL, PANEL2, INPUT, BORDER = T.BG, T.PANEL, T.PANEL2, T.INPUT, T.BORDER
TEXT, MUTED, DIM = T.TEXT, T.MUTED, T.DIM
ACCENT, GREEN, ORANGE, RED, PURPLE = T.ACCENT, T.GREEN, T.ORANGE, T.RED, T.PURPLE
FONT, FONTB, FONTS = T.FONT, T.FONTB, T.FONTS
DARKTXT = "#10131a"
SYM = (osx.SYM, 11)
GREY_CHIP, GREY_BAR = "#2b3145", "#566078"

# trang thai -> (nen chip, chu chip, mau thanh tien do)
STATUS_STYLE = {
    "Chờ": (GREY_CHIP, TEXT, GREY_BAR), "Hàng đợi": (GREY_CHIP, TEXT, GREY_BAR),
    "Đang tải": (T.BTN_BLUE, "#ffffff", ACCENT), "Đang xử lý...": (PURPLE, DARKTXT, PURPLE),
    "Đang dừng...": (ORANGE, DARKTXT, ORANGE), "Tạm dừng": (ORANGE, DARKTXT, ORANGE),
    "Hoàn tất": (GREEN, DARKTXT, GREEN), "Lỗi": (RED, DARKTXT, RED), "Thử lại": (ORANGE, DARKTXT, ORANGE),
}


def default_folder():
    return os.path.join(os.path.expanduser("~"), "Documents", appinfo.NAME, "TaiVideo")


def prepare(app):
    """Goi 1 lan truoc khi tao trang: kiem tra thu vien + dua cong cu tai them (deno, aria2c) vao PATH."""
    if not core.have_ytdlp():
        raise RuntimeError("Bản này không kèm thư viện yt-dlp.\nChạy từ mã nguồn: pip install \"yt-dlp[default]\"  — hoặc build lại bằng build.bat (tự cài yt-dlp).")
    try:
        os.makedirs(tools.TOOLS, exist_ok=True)
    except OSError:
        pass
    tools.add_to_path(tools.TOOLS)
    for n in ("deno", "aria2c"):                                              # nguoi dung de san deno.exe / aria2c.exe canh chuong trinh
        if os.path.isfile(os.path.join(appinfo.APP_DIR, tools.exe_name(n))):
            tools.add_to_path(appinfo.APP_DIR)
            break


# ------------------------------------------------------------------ hop thoai
def _toplevel(parent, title):
    win = tk.Toplevel(parent, bg=PANEL)
    win.title(title)
    win.transient(parent.winfo_toplevel())
    win.resizable(False, False)
    T.dark_titlebar(win)
    return win


def _place(win, parent, dx=80, dy=120):
    win.update_idletasks()
    win.geometry("+%d+%d" % (parent.winfo_rootx() + dx, parent.winfo_rooty() + dy))


def ask_text(parent, title, prompt, initial="", height=1):
    win = _toplevel(parent, title)
    tk.Label(win, text=prompt, bg=PANEL, fg=TEXT, font=FONT, justify="left", wraplength=620).pack(anchor="w", padx=16, pady=(16, 6))
    if height == 1:
        w = t_entry(win, None, width=80)
        w.insert(0, initial)
        w.pack(padx=16, fill="x", ipady=5)
        getter = lambda: w.get()
    else:
        w = T.textbox(win, width=80, height=height, wrap="word", font=FONT)
        w.insert("1.0", initial)
        w.pack(padx=16)
        getter = lambda: w.get("1.0", "end")
    w.focus_set()
    res = {"v": None}

    def ok(_=None):
        res["v"] = getter()
        win.destroy()

    bf = tk.Frame(win, bg=PANEL)
    bf.pack(pady=14)
    Btn(bf, "OK", ok, kind="primary", padx=24).pack(side="left", padx=6)
    Btn(bf, "Hủy", win.destroy, kind="soft", padx=20).pack(side="left", padx=6)
    if height == 1:
        win.bind("<Return>", ok)
    win.bind("<Escape>", lambda e: win.destroy())
    _place(win, parent)
    win.grab_set()
    parent.wait_window(win)
    return res["v"]


def _inside(w, anc):
    while w is not None:
        if w is anc:
            return True
        w = getattr(w, "master", None)
    return False


class Page(tk.Frame):
    def __init__(self, parent, app):
        super().__init__(parent, bg=BG)
        self.app = app
        self.dir = tabs.data_dir(KEY)
        self.cookie_file = os.path.join(self.dir, "cookies.txt")
        self.settings_file = os.path.join(self.dir, "settings.json")
        self.cfg = core.load_settings(self.settings_file, default_folder())
        self.eng = core.Engine(self.cookie_file, lambda: tools.find_ffmpeg(appinfo.APP_DIR))
        self.eng.cookie_on = bool(self.cfg.get("use_cookie"))
        self.cookie_src = ""
        self.scanning = False
        self._checked = set()                              # iid cac dong dang chon (hien ☑ o cot dau)
        self._row_cache = {}                               # iid -> (gia tri, the mau) da ve - chi cap nhat dong nao doi
        self._tick = 0
        self._list_rows = 8                                                     # chiều cao TỐI THIỂU (dòng); phần còn lại của cửa sổ do danh sách tự lấp
        self._opts_open = bool(self.cfg.get("opts_open", False))               # khung «Thiết lập tải» (Lưu & chất lượng + Cookie): gập lại mặc định để danh sách tải cao hơn
        self._opts_cards = []
        self.build()
        self.refresh_cookie_label()
        self.refresh_tools()
        self._poll_id = self.after(150, self.poll)

    # ------------------------------------------------------------ giao dien
    def build(self):
        foot = tk.Frame(self, bg=BG)
        foot.pack(side="bottom", fill="x", padx=18, pady=(4, 10))
        self.total_pb = Bar(foot, 8)
        self.total_pb.pack(fill="x", pady=(2, 8))
        fr = tk.Frame(foot, bg=BG)
        fr.pack(fill="x")
        self.sum_lbl = tk.Label(fr, text="Sẵn sàng", bg=BG, fg=MUTED, font=FONT, anchor="w")
        self.sum_lbl.pack(side="left")
        Btn(fr, "▶  Tải / Tiếp tục tất cả", self.start_all, kind="primary", padx=20, pady=7).pack(side="right")
        Btn(fr, "❚❚  Tạm dừng tất cả", self.pause_all, kind="warn", padx=16, pady=7).pack(side="right", padx=8)

        self.vs = VScroll(self, fill_height=True)       # danh sách tải tự giãn lấp đầy phần còn lại của cửa sổ và tự cuộn bên trong (không phải cuộn cả trang)
        self.vs.pack(fill="both", expand=True)
        body = self.vs.body

        hd = tk.Frame(body, bg=BG)
        hd.pack(fill="x", padx=20, pady=(16, 4))
        t = tk.Frame(hd, bg=BG)
        t.pack(side="left")
        tk.Label(t, text="Tải video", bg=BG, fg=TEXT, font=(osx.UI, 20, "bold")).pack(anchor="w")
        tk.Label(t, text="YouTube · Douyin · TikTok · Bilibili… — nhiều link / playlist, tải song song, tạm dừng – tiếp tục, tăng tốc", bg=BG, fg=MUTED, font=FONT).pack(anchor="w")
        r = tk.Frame(hd, bg=BG)
        r.pack(side="right")
        self.speed_lbl = tk.Label(r, text="0 KB/s", bg=BG, fg=ACCENT, font=(osx.UI, 18, "bold"))
        self.speed_lbl.pack(side="right")
        tk.Label(r, text="⚡ Tổng tốc độ  ", bg=BG, fg=MUTED, font=FONT).pack(side="right")

        tl = tk.Frame(body, bg=BG)
        tl.pack(fill="x", padx=20, pady=(0, 2))
        self.tools_lbl = tk.Label(tl, text="", bg=BG, fg=MUTED, font=FONTS, anchor="w", justify="left", wraplength=900)
        self.tools_lbl.pack(side="left")
        self.btn_tools = Btn(tl, "⬇ Tải công cụ còn thiếu", lambda: self.app.show_tab("data"), kind="soft", pady=2, padx=10, font=FONTS)

        # ---- 1. them link
        c = card(body, 1, "Thêm link", "dán 1 hoặc nhiều link; link playlist tự tách từng video")
        c.columnconfigure(0, weight=1)
        tk.Label(c, text="Link (YouTube, Douyin…)", bg=PANEL, fg=MUTED, font=FONTS).grid(row=0, column=0, sticky="w")
        tk.Label(c, text="Tên file (tùy chọn)", bg=PANEL, fg=MUTED, font=FONTS).grid(row=0, column=1, sticky="w", padx=(8, 0))
        self.url_var, self.name_var = tk.StringVar(), tk.StringVar()
        self.url_entry = t_entry(c, self.url_var)
        self.url_entry.grid(row=1, column=0, sticky="ew", ipady=6, pady=(4, 0))
        self.url_entry.bind("<<Paste>>", self.paste)
        self.url_entry.bind("<Control-v>", self.paste)
        self.name_entry = t_entry(c, self.name_var, width=26)
        self.name_entry.grid(row=1, column=1, sticky="ew", ipady=6, padx=(8, 0), pady=(4, 0))
        for en in (self.url_entry, self.name_entry):
            en.bind("<Return>", lambda _: self.add_links())
        bt = tk.Frame(c, bg=PANEL)
        bt.grid(row=1, column=2, padx=(8, 0), pady=(4, 0))
        Btn(bt, "📋 Dán", self.paste, kind="soft", padx=12, pady=6).pack(side="left")
        Btn(bt, "📥 Hàng loạt", self.bulk_add, kind="soft", padx=12, pady=6).pack(side="left", padx=(8, 0))
        Btn(bt, "📄 Nhập tệp .txt", self.import_txt, kind="soft", padx=12, pady=6).pack(side="left", padx=(8, 0))
        Btn(bt, "＋ Thêm vào danh sách", self.add_links, kind="primary", padx=16, pady=6).pack(side="left", padx=(8, 0))
        # ---- thiết lập tải (thẻ 2 + 3): gập / mở một chạm; gập thì còn một dòng tóm tắt và danh sách tải được cao thêm ~330 px
        ob = tk.Frame(body, bg=BG)
        ob.pack(fill="x", padx=20, pady=(6, 0))
        self.opts_btn = Btn(ob, "▸ Thiết lập tải", self.toggle_opts, kind="soft", pady=4, font=FONTS)
        self.opts_btn.pack(side="left")
        self.opts_sum = tk.Label(ob, text="", bg=BG, fg=MUTED, font=FONTS, anchor="w")
        self.opts_sum.pack(side="left", padx=10, fill="x", expand=True)
        # ---- 2. luu + chat luong
        c = card(body, 2, "Lưu & chất lượng")
        self._opts_cards.append(c.master.master)
        r1 = tk.Frame(c, bg=PANEL)
        r1.pack(fill="x")
        tk.Label(r1, text="Lưu vào", bg=PANEL, fg=TEXT, font=FONT).pack(side="left")
        self.folder_var = tk.StringVar(value=self.cfg["folder"])
        t_entry(r1, self.folder_var).pack(side="left", fill="x", expand=True, padx=8, ipady=4)
        Btn(r1, "📁 Chọn…", self.pick_folder, kind="soft", pady=4).pack(side="left")
        Btn(r1, "📂 Mở thư mục", self.open_folder, kind="soft", pady=4).pack(side="left", padx=(6, 0))
        r2 = tk.Frame(c, bg=PANEL)
        r2.pack(fill="x", pady=(10, 0))
        tk.Label(r2, text="Chất lượng", bg=PANEL, fg=TEXT, font=FONT).pack(side="left")
        self.q_var = tk.StringVar(value=self.cfg["quality"] if self.cfg["quality"] in core.QUALITIES else list(core.QUALITIES)[0])
        ttk.Combobox(r2, textvariable=self.q_var, values=list(core.QUALITIES), state="readonly", width=24).pack(side="left", padx=(8, 14))
        tk.Label(r2, text="⚡ Tăng tốc", bg=PANEL, fg=TEXT, font=FONT).pack(side="left")
        self.speed_var = tk.StringVar(value=self.cfg["speed"] if self.cfg["speed"] in core.SPEED_MODES else core.DEFAULT_SPEED)
        ttk.Combobox(r2, textvariable=self.speed_var, values=list(core.SPEED_MODES), state="readonly", width=26).pack(side="left", padx=(8, 18))
        tk.Label(r2, text="Tải cùng lúc", bg=PANEL, fg=TEXT, font=FONT).pack(side="left")
        pv = str(self.cfg["parallel"])
        self.par_var = tk.StringVar(value=pv if pv in core.PARALLEL_VALUES else core.UNLIMITED)
        ttk.Combobox(r2, textvariable=self.par_var, values=core.PARALLEL_VALUES, state="readonly", width=13).pack(side="left", padx=8)
        tk.Label(r2, text="video", bg=PANEL, fg=MUTED, font=FONT).pack(side="left")
        r3 = tk.Frame(c, bg=PANEL)
        r3.pack(fill="x", pady=(10, 0))
        self.overwrite_var = tk.BooleanVar(value=bool(self.cfg.get("overwrite", True)))
        Switch(r3, "Ghi đè file trùng tên", self.overwrite_var).pack(side="left")
        tk.Label(r3, text="BẬT: tải lại tập đã có → tải mới rồi THAY file cũ.  TẮT: thấy file cùng tên thì bỏ qua.", bg=PANEL, fg=MUTED, font=FONTS).pack(side="left", padx=(12, 0))

        # ---- 3. cookie
        c = card(body, 3, "Cookie", "chỉ cần khi YouTube đòi đăng nhập, hoặc với Douyin / Bilibili")
        self._opts_cards.append(c.master.master)
        r = tk.Frame(c, bg=PANEL)
        r.pack(fill="x")
        self.br_var = tk.StringVar(value=self.cfg["browser"])
        ttk.Combobox(r, textvariable=self.br_var, values=["Tất cả"] + core.BROWSERS, state="readonly", width=9).pack(side="left")
        self.scan_btn = Btn(r, "🔍 Quét cookie", self.scan_cookies, kind="primary", pady=4)
        self.scan_btn.pack(side="left", padx=6)
        Btn(r, "Dán cookie", self.paste_cookie, kind="soft", pady=4).pack(side="left")
        Btn(r, "Chọn file…", self.pick_cookie_file, kind="soft", pady=4).pack(side="left", padx=6)
        Btn(r, "Xóa", self.clear_cookie, kind="soft", pady=4).pack(side="left")
        self.use_cookie = tk.BooleanVar(value=self.eng.cookie_on)
        self.use_cookie.trace_add("write", lambda *a: setattr(self.eng, "cookie_on", bool(self.use_cookie.get())))
        Switch(r, "Dùng cookie khi tải", self.use_cookie).pack(side="right")
        self.cookie_lbl = tk.Label(c, text="", bg=PANEL, fg=MUTED, font=FONTS, anchor="w", justify="left", wraplength=980)
        self.cookie_lbl.pack(anchor="w", pady=(8, 0), fill="x")

        # ---- danh sach the
        lh = tk.Frame(body, bg=BG)
        lh.pack(fill="x", padx=20, pady=(10, 2))
        self._lh = lh
        tk.Label(lh, text="Danh sách tải", bg=BG, fg=TEXT, font=(osx.UI, 12, "bold")).pack(side="left")
        self.count_lbl = tk.Label(lh, text="", bg=BG, fg=MUTED, font=FONT)
        self.count_lbl.pack(side="left", padx=10)
        Btn(lh, "🧹 Xóa mục đã xong", self.clear_done, kind="soft", pady=3, font=FONTS).pack(side="right")
        self.del_btn = Btn(lh, "🗑 Xóa đã chọn", self.delete_selected, kind="danger", pady=3, font=FONTS)
        self.del_btn.pack(side="right", padx=6)
        Btn(lh, "☑ Chọn tất cả", self.select_all, kind="soft", pady=3, font=FONTS).pack(side="right")

        # dong tong ket + bo loc + thu lai loi (truoc day nam o bang «Tong quan» rieng; nay danh sach nay la bang duy nhat)
        oh = tk.Frame(body, bg=BG)
        oh.pack(fill="x", padx=20, pady=(0, 4))
        self.ov_lbl = tk.Label(oh, text="", bg=BG, fg=MUTED, font=FONTS)
        self.ov_lbl.pack(side="left")
        Btn(oh, "↻ Thử lại các mục lỗi", self.retry_errors, kind="warn", pady=2, font=FONTS).pack(side="right")
        self.flt_var = tk.StringVar(value=core.FILTERS[0])
        fc = ttk.Combobox(oh, textvariable=self.flt_var, values=core.FILTERS, state="readonly", width=16)
        fc.pack(side="right", padx=8)
        fc.bind("<<ComboboxSelected>>", lambda e: self.rebuild_tree())
        tk.Label(oh, text="Hiện:", bg=BG, fg=MUTED, font=FONTS).pack(side="right")

        # ---- danh sach tai: moi video MOT DONG chu (o chon · # · ten · % · trang thai); xong co ✔ va van nam trong danh sach
        wrap = tk.Frame(body, bg=PANEL, highlightbackground=BORDER, highlightthickness=1)
        wrap.pack(fill="both", expand=True, padx=20, pady=2)
        self.tree, tsb = T.tree(wrap, [("sel", "", 34, "center", False), ("n", "#", 46, "e", False), ("name", "Tên", 480, "w", True),
                                       ("pct", "%", 84, "e", False), ("st", "Trạng thái", 300, "w", False)], self._list_rows, selectmode="extended")
        self.tree.pack(side="left", fill="both", expand=True)
        tsb.pack(side="left", fill="y")
        self.tree.tag_configure("ok", foreground=GREEN)
        self.tree.tag_configure("err", foreground=RED)
        self.tree.tag_configure("run", foreground=ACCENT)
        self.tree.tag_configure("pause", foreground=ORANGE)
        self.tree.tag_configure("wait", foreground=MUTED)
        self.empty_lbl = tk.Label(wrap, text="", bg=INPUT, fg=MUTED, font=(osx.UI, 11), justify="center")
        self.tree.bind("<Button-1>", self.on_tree_click)
        self.tree.bind("<Double-1>", self.on_tree_double)
        self.tree.bind("<Button-3>", self.on_tree_menu)
        self.tree.bind("<<TreeviewSelect>>", self.on_tree_select)
        self.tree.bind("<Control-a>", lambda e: (self.select_all(), "break")[1])
        self.tree.bind("<Delete>", lambda e: (self.delete_selected(), "break")[1])
        self.tree.bind("<space>", lambda e: (self.toggle_selected(), "break")[1])
        self.menu = tk.Menu(self, tearoff=0, bg=PANEL2, fg=TEXT, activebackground=T.BTN_P, activeforeground="#ffffff", bd=0, relief="flat")
        self.menu.add_command(label="▶  Tải / tiếp tục", command=lambda: self.menu_act("start"))
        self.menu.add_command(label="❚❚  Tạm dừng", command=lambda: self.menu_act("pause"))
        self.menu.add_command(label="✎  Sửa tên", command=lambda: self.menu_act("rename"))
        self.menu.add_separator()
        self.menu.add_command(label="✕  Xóa khỏi danh sách", command=lambda: self.menu_act("delete"))
        tk.Label(body, text="Bấm ô ☐ hoặc Ctrl / Shift + bấm để chọn nhiều dòng   •   bấm đúp: sửa tên   •   chuột phải: tải / tạm dừng / xóa   •   phím Space: tải hoặc dừng mục đã chọn",
                 bg=BG, fg=MUTED, font=FONTS, anchor="w").pack(fill="x", padx=22, pady=(2, 0))
        self._sync_empty()

        # nhật ký: thu gọn mặc định (nhường chỗ cho danh sách); bấm «Nhật ký» để mở / đóng
        lg = tk.Frame(body, bg=BG)
        lg.pack(fill="x", padx=20, pady=(2, 8))
        self._log_open = False
        self.log_btn = Btn(lg, "▸ Nhật ký", self.toggle_log, kind="soft", pady=2, font=FONTS)
        self.log_btn.pack(side="left")
        self.logbox = tk.Text(lg, height=6, state="disabled", bg=INPUT, fg=MUTED, relief="flat", font=(osx.MONO, 9), highlightthickness=1, highlightbackground=BORDER, padx=8, pady=4)
        self.logbox.tag_configure("ok", foreground=GREEN)
        self.logbox.tag_configure("err", foreground=RED)
        self.logbox.tag_configure("retry", foreground=ORANGE)
        self._log_frame = lg
        for v in (self.folder_var, self.q_var, self.par_var, self.use_cookie):
            v.trace_add("write", lambda *x: self._opts_summary())
        self._apply_opts()

    def _opts_summary(self):
        """Dòng tóm tắt thiết lập khi khung đang gập: thư mục · chất lượng · số video tải cùng lúc · cookie."""
        if self._opts_open:
            self.opts_sum.configure(text="")
            return
        folder = str(self.folder_var.get() or "")
        if len(folder) > 46:
            folder = "…" + folder[-45:]
        self.opts_sum.configure(text="Lưu vào %s  ·  %s  ·  tải cùng lúc %s  ·  cookie: %s" % (
            folder, self.q_var.get(), self.par_var.get(), "bật" if self.use_cookie.get() else "tắt"))

    def _apply_opts(self):
        for fr in self._opts_cards:
            if self._opts_open:
                if not fr.winfo_manager():
                    fr.pack(fill="x", padx=18, pady=7, before=self._lh)
            else:
                fr.pack_forget()
        self.opts_btn.configure(text=("▾ Thiết lập tải" if self._opts_open else "▸ Thiết lập tải"))
        self._opts_summary()

    def toggle_opts(self):
        self._opts_open = not self._opts_open
        self._apply_opts()
        self.cfg["opts_open"] = self._opts_open
        core.save_settings(self.settings_file, self.cfg)

    def toggle_log(self):
        self._log_open = not self._log_open
        if self._log_open:
            self.logbox.pack(fill="x", pady=(6, 0))
            self.log_btn.configure(text="▾ Nhật ký")
        else:
            self.logbox.pack_forget()
            self.log_btn.configure(text="▸ Nhật ký")

    def log(self, msg):
        self.logbox.configure(state="normal")
        tag = "ok" if msg.startswith("✔") else "err" if msg.startswith("✘") else "retry" if msg.startswith("↻") else None
        self.logbox.insert("end", time.strftime("[%H:%M:%S] ") + msg + "\n", tag)
        self.logbox.see("end")
        self.logbox.configure(state="disabled")

    # ------------------------------------------------------------ cong cu di kem
    def refresh_tools(self):
        ff = tools.find_ffmpeg(appinfo.APP_DIR)
        dn = tools.find_tool("deno", appinfo.APP_DIR)
        ar = tools.find_tool("aria2c", appinfo.APP_DIR)
        parts = ["yt-dlp %s" % (core.ytdlp_version() or "?"),
                 "ffmpeg ✔" if ff else "ffmpeg ✘ (cần để ghép hình + tiếng)",
                 "deno ✔" if dn else "deno ✘ (cần cho YouTube)",
                 "aria2c ✔" if ar else "aria2c ✘ (chế độ Siêu tốc)"]
        miss = not (ff and dn and ar)
        self.tools_lbl.configure(text="   ·   ".join(parts), fg=ORANGE if miss else MUTED)
        if miss and not self.btn_tools.winfo_ismapped():
            self.btn_tools.pack(side="left", padx=10)
        elif not miss and self.btn_tools.winfo_ismapped():
            self.btn_tools.pack_forget()

    # ------------------------------------------------------------ danh sach dang chu
    def refresh(self, iid):
        """Trang thai / ten doi -> ve lai dong (chi dong nay)."""
        it = self.eng.items.get(iid)
        if it:
            self.tree_update(iid)

    def refresh_prog(self, iid):
        """Tien do (%, toc do, con lai) doi -> cap nhat dong; tree_update bo qua neu chu khong doi."""
        self.refresh(iid)

    def match_filter(self, it):
        f = self.flt_var.get()
        st = it["status"]
        if f == core.FILTERS[0]:
            return True
        if f == core.FILTERS[1]:
            return st == "Hoàn tất"
        if f == core.FILTERS[2]:
            return st == "Lỗi"
        if f == core.FILTERS[3]:
            return st in ("Chờ", "Hàng đợi", "Đang tải", "Đang xử lý...", "Thử lại")
        return st in ("Tạm dừng", "Đang dừng...")

    def tree_update(self, iid):
        it = self.eng.items.get(iid)
        if not it:
            return
        exists = self.tree.exists(iid)
        if not self.match_filter(it):
            if exists:
                self.tree.delete(iid)
                self._row_cache.pop(iid, None)
            self.update_ov()
            self._sync_empty()
            return
        vals, tag = LV.row_values(it, iid in self._checked)
        if exists:
            if self._row_cache.get(iid) != (vals, tag):                 # tien do bao lien tuc: chi ve lai khi chu thay doi
                self.tree.item(iid, values=vals, tags=(tag,))
        else:
            pos = None if self.eng.order[-1] == iid else LV.insert_index(self.eng.order, iid, set(self.tree.get_children("")))
            self.tree.insert("", "end" if pos is None else pos, iid=iid, values=vals, tags=(tag,))
        self._row_cache[iid] = (vals, tag)
        self.update_ov()
        self._sync_empty()

    def rebuild_tree(self):
        self.tree.delete(*self.tree.get_children())
        self._row_cache.clear()
        for iid in self.eng.order:
            it = self.eng.items[iid]
            if self.match_filter(it):
                vals, tag = LV.row_values(it, iid in self._checked)
                self.tree.insert("", "end", iid=iid, values=vals, tags=(tag,))
                self._row_cache[iid] = (vals, tag)
        self.update_ov()
        self._sync_empty()

    def _sync_empty(self):
        """Danh sach trong -> hien loi nhac len giua bang."""
        if self.tree.get_children(""):
            self.empty_lbl.place_forget()
            return
        if not self.eng.items:
            self.empty_lbl.configure(text="Chưa có video nào.\nDán link ở trên rồi bấm “Thêm vào danh sách”.")
        else:
            self.empty_lbl.configure(text="Không có mục nào thuộc bộ lọc «%s».\nĐổi ô «Hiện» phía trên để xem mục khác." % self.flt_var.get())
        self.empty_lbl.place(relx=0.5, rely=0.5, anchor="center")

    def selected_ids(self):
        return [i for i in self.tree.selection() if i in self.eng.items]

    def on_tree_select(self, _e=None):
        """Chon dong -> o ☐ doi thanh ☑ (chi cap nhat dong nao doi)."""
        now = set(self.selected_ids())
        for iid in now ^ self._checked:
            self._checked = (self._checked | {iid}) if iid in now else (self._checked - {iid})
            self.tree_update(iid)
        self.update_summary()

    def on_tree_click(self, e):
        """Bam vao o ☐ o cot dau: chon / bo chon dong do ma khong dong toi cac dong khac."""
        if self.tree.identify_region(e.x, e.y) == "cell" and self.tree.identify_column(e.x) == "#1":
            iid = self.tree.identify_row(e.y)
            if iid:
                self.tree.selection_toggle(iid)
                return "break"
        return None

    def on_tree_double(self, e):
        if self.tree.identify_region(e.x, e.y) != "cell" or self.tree.identify_column(e.x) == "#1":
            return None
        iid = self.tree.identify_row(e.y)
        if iid:
            self.rename(iid)
        return "break"

    def on_tree_menu(self, e):
        iid = self.tree.identify_row(e.y)
        if not iid:
            return
        if iid not in self.tree.selection():
            self.tree.selection_set(iid)
        self._menu_ids = LV.targets(iid, self.selected_ids())
        try:
            self.menu.tk_popup(e.x_root, e.y_root)
        finally:
            self.menu.grab_release()

    def menu_act(self, what):
        ids = [i for i in getattr(self, "_menu_ids", []) if i in self.eng.items]
        if what == "start":
            self.start_ids(ids)
        elif what == "pause":
            for i in ids:
                if self.eng.items[i]["status"] in core.BUSY_STATES:
                    self.eng.pause_item(i)
        elif what == "rename":
            if ids:
                self.rename(ids[0])
        elif what == "delete":
            for i in ids:
                self.remove_when_idle(i)

    def start_ids(self, ids):
        """Tai / tiep tuc / thu lai cac dong (bo qua dong dang tai, da xong)."""
        ids = [i for i in ids if self.eng.items[i]["status"] in ("Chờ", "Tạm dừng", "Lỗi")]
        if not ids or not self.prepare_run():
            return
        for i in ids:
            self.eng.items[i]["tries"] = 0
            self.eng.enqueue(i, self.conf)
        self.eng.ensure_workers(self.par_count())

    def toggle_selected(self):
        """Space: co muc dang tai / cho -> tam dung cac muc do; khong thi tai / tiep tuc cac muc da chon."""
        ids = self.selected_ids()
        busy = [i for i in ids if self.eng.items[i]["status"] in core.BUSY_STATES]
        if busy:
            for i in busy:
                self.eng.pause_item(i)
        else:
            self.start_ids(ids)

    def update_ov(self):
        ok, er, pa, run = LV.counts(self.eng.items.values())
        self.ov_lbl.configure(text=f"✔ {ok} đã lưu   ✘ {er} lỗi   ⏳ {run} đang tải/chờ   ❚❚ {pa} tạm dừng   (tổng {len(self.eng.items)})")

    def retry_errors(self):
        ids = [i for i in self.eng.order if self.eng.items[i]["status"] == "Lỗi"]
        if not ids:
            messagebox.showinfo("Thử lại", "Không có mục lỗi.")
            return
        if not self.prepare_run():
            return
        for i in ids:
            it = self.eng.items[i]
            it["tries"] = 0
            self.eng.enqueue(i, self.conf)
        self.eng.ensure_workers(self.par_count())

    # ------------------------------------------------------------ them / xoa
    def add_row(self, url, title=None, edited=False, direct=None):
        iid = self.eng.add_item(url, title, edited, direct)
        self.show_if_hidden(iid)
        self.refresh(iid)
        return iid

    def show_if_hidden(self, iid):
        """Muc vua them ma bo loc «Hiện» dang an (vd dang de «✔ Đã lưu» / «✘ Lỗi» / «❚❚ Tạm dừng», muc moi o trang thai Chờ) -> chuyen ve «Tất cả»,
        neu khong bam «Thêm vào danh sách» xong khong thay gi trong bang (chi con so «tổng» tang len) va tuong la app khong nhan link."""
        it = self.eng.items.get(iid)
        if it and not self.match_filter(it):
            self.flt_var.set(core.FILTERS[0])
            self.rebuild_tree()

    def paste(self, _e=None):
        try:
            clip = self.clipboard_get().strip()
        except tk.TclError:
            return "break" if _e else None
        # nhieu dong / co TAB (copy tu extension: link<TAB>ten tap) -> mo 'Hang loat' de giu dung ten + thu tu
        if len(re.findall(r"https?://", clip)) > 1 or "\t" in clip or "\n" in clip:
            self.bulk_add()
            return "break" if _e else None
        self.url_var.set(clip)
        return "break" if _e else None

    def pick_folder(self):
        d = filedialog.askdirectory(initialdir=self.folder_var.get() if os.path.isdir(self.folder_var.get()) else os.path.expanduser("~"))
        if d:
            self.folder_var.set(os.path.normpath(d))

    def add_links(self):
        urls = re.findall(r"https?://.+?(?=https?://|\s|$)", self.url_var.get())
        if not urls:
            messagebox.showwarning("Thiếu link", "Hãy nhập hoặc dán link (có thể nhiều link).")
            return
        existing = {i["url"] for i in self.eng.items.values()}
        new = [u for u in dict.fromkeys(urls) if u not in existing]
        name = self.name_var.get().strip()
        for k, u in enumerate(new, 1):
            t = (name if len(new) == 1 else f"{name} {k}") if name else None
            self.add_row(u, t, edited=bool(t))
        if name and len(new) > 1:
            self.log(f"Thêm {len(new)} link: tên được đánh số '{name} 1', '{name} 2'...")
        if urls and not new:
            self.log("Link đã có trong danh sách.")
        self.url_var.set("")
        self.name_var.set("")
        self.url_entry.focus_set()
        if new and self.tree.exists(self.eng.order[-1]):
            self.tree.see(self.eng.order[-1])                          # cuon xuong dong vua them

    # ------------------------------------------------------------ nhan danh sach tu the «Quét bộ Douyin» (cung trang, ytdl/hub.py)
    def add_scanned(self, job, save_txt=True, quiet=False):
        """The «Quét bộ Douyin» chuyển ket qua quet sang day (quiet=True: khong hien hop thoai, dung khi chuyen nhieu bo mot luc): job co .url, .lines ('link<TAB>ten[<TAB>link truc tiep]'), .skipped, .direct_count().
        Them vao danh sach tai (ten + thu tu giu nguyen), tu luu .txt. Tra ve so video moi them."""
        if save_txt:
            try:
                txt_path = bridge.save_scan_txt(self.folder_var.get().strip() or default_folder(), job.url, job.lines, job.direct_count(), getattr(job, "title", ""))
                self.log("Đã lưu danh sách quét: " + txt_path)
            except OSError as e:
                self.log("Không lưu được tệp .txt danh sách quét: %s" % e)
        p = core.BulkPlan("\n".join(job.lines), {i["url"] for i in self.eng.items.values()}, False)
        total = len(job.lines)
        if not p.urls:
            if not quiet:
                messagebox.showinfo("Quét danh sách", "Quét được %d video nhưng tất cả đã có trong danh sách tải." % total)
            return 0
        for k, u in enumerate(p.urls):
            nm = p.name(k, "Tập {n}", "1")
            self.add_row(u, nm, edited=bool(nm), direct=p.directs.get(u))
        nd = sum(1 for u in p.urls if u in p.directs)
        nx = len(p.urls) - nd
        self.log("Quét danh sách: thêm %d video (%d có link tải trực tiếp%s)." % (len(p.urls), nd, ", %d sẽ dò qua trang — chậm hơn" % nx if nx else ""))
        sk = getattr(job, "skipped", None) or {}
        skip_txt = ""
        if sk.get("merged") or sk.get("ads"):
            skip_txt = "Đã bỏ qua: %s%s (muốn lấy: bật ⚙ ở thẻ «Quét bộ Douyin» rồi lấy link lại)." % ("%d tập gộp" % sk.get("merged", 0) if sk.get("merged") else "", ((", " if sk.get("merged") else "") + "%d trailer / quảng cáo" % sk.get("ads", 0)) if sk.get("ads") else "")
            self.log("Quét danh sách: " + skip_txt)
        if (nx or skip_txt) and not quiet:
            parts = ["Đã thêm %d video." % len(p.urls)]
            if nd:
                parts.append("%d video có link tải trực tiếp (tải nhanh, song song)." % nd)
            if nx:
                parts.append("%d video chưa lấy được link trực tiếp (thường do Douyin hỏi captcha) — tool sẽ thử dò qua trang, có thể chậm hoặc lỗi. Quét lại sau cho các tập đó cũng được." % nx)
            if skip_txt:
                parts.append(skip_txt)
            messagebox.showinfo("Quét xong", "\n\n".join(parts))
        return len(p.urls)

    def read_txt_dialog(self, parent):
        """Hop thoai chon tep .txt (ten + link theo thu tu) -> noi dung (str) hoac None."""
        path = filedialog.askopenfilename(parent=parent, title="Chọn tệp .txt có sẵn tên và link theo thứ tự", filetypes=[("Tệp văn bản", "*.txt"), ("Tất cả", "*.*")],
                                          initialdir=getattr(self, "_txt_dir", None) or os.path.expanduser("~"))
        if not path:
            return None
        self._txt_dir = os.path.dirname(path)
        try:
            text = core.read_text_file(path)
        except OSError as e:
            messagebox.showerror("Không đọc được tệp", f"{path}\n\n{e}", parent=parent)
            return None
        if not re.search(r"https?://", text):
            messagebox.showinfo("Tệp không có link", "Không thấy link (http:// hoặc https://) nào trong tệp này.", parent=parent)
            return None
        return text

    def import_txt(self):
        text = self.read_txt_dialog(self)
        if text is not None:
            self.bulk_add(initial=text)

    def bulk_add(self, initial=None):
        win = _toplevel(self, "Thêm hàng loạt")
        tk.Label(win, text="Dán nhiều link hoặc mở tệp .txt (mỗi dòng một link / tên + link, theo đúng thứ tự muốn đánh số):", bg=PANEL, fg=TEXT, font=FONT).pack(anchor="w", padx=16, pady=(14, 4))
        txt = T.textbox(win, width=92, height=12, wrap="none", font=(osx.MONO, 9))
        txt.pack(padx=16)
        if initial is not None:
            txt.insert("1.0", initial.strip())
        else:
            try:
                clip = self.clipboard_get()
                if "http" in clip:
                    txt.insert("1.0", clip.strip())
            except tk.TclError:
                pass
        opt = tk.Frame(win, bg=PANEL)
        opt.pack(fill="x", padx=16, pady=(10, 0))
        rev = tk.BooleanVar(value=False)
        Switch(opt, "Đảo ngược thứ tự (dòng cuối thành tập 1)", rev).pack(anchor="w")
        r = tk.Frame(opt, bg=PANEL)
        r.pack(fill="x", pady=(8, 0))
        tk.Label(r, text="Mẫu tên", bg=PANEL, fg=TEXT, font=FONT).pack(side="left")
        tpl = tk.StringVar(value="Tập {n}")
        t_entry(r, tpl, width=34).pack(side="left", padx=8, ipady=4)
        tk.Label(r, text="Bắt đầu từ", bg=PANEL, fg=TEXT, font=FONT).pack(side="left")
        st = tk.StringVar(value="1")
        t_entry(r, st, width=6).pack(side="left", padx=8, ipady=4)
        pv = tk.Label(win, text="", bg=PANEL, fg=MUTED, font=FONTS)
        pv.pack(anchor="w", padx=16, pady=(6, 0))
        tk.Label(win, text="Tên có sẵn trong dữ liệu dán / tệp .txt được dùng ĐÚNG THỨ TỰ: dòng 'link<TAB>Tên tập' (extension v1.4), 'Tên | link', 'link | Tên', 'Tên: link', hoặc dòng tên rồi dòng link ngay dưới "
                 "(tệp bắt đầu bằng link thì tên nằm ở dòng dưới link). Dòng chỉ có link: {n} = số tập, ví dụ 'Tên phim - Tập {n}'; để trống = tên gốc. Dòng bắt đầu bằng # bị bỏ qua.",
                 bg=PANEL, fg=MUTED, font=FONTS, justify="left", wraplength=700).pack(anchor="w", padx=16)

        def plan():
            return core.BulkPlan(txt.get("1.0", "end"), {i["url"] for i in self.eng.items.values()}, rev.get())

        def update_pv(*_):
            try:
                p = plan()
                n = len(p.urls)
                k = sum(1 for u in p.urls if u in p.named)
                pv.configure(text=f"{n} link mới" + (f" ({k} có tên sẵn trong dữ liệu)" if k else "") + ("  •  đã xếp theo STT tăng dần" if getattr(p, "by_stt", False) else "") + f"  •  tập đầu: '{p.name(0, tpl.get(), st.get())}'  •  tập cuối: '{p.name(n - 1, tpl.get(), st.get())}'" if n else "Chưa có link mới.")
            except Exception:
                pv.configure(text="Mẫu tên không hợp lệ.")

        for v in (rev, tpl, st):
            v.trace_add("write", update_pv)
        txt.bind("<KeyRelease>", update_pv)
        update_pv()

        def ok():
            p = plan()
            if not p.urls:
                messagebox.showinfo("Hàng loạt", "Không có link mới để thêm.", parent=win)
                return
            try:
                names = [p.name(k, tpl.get(), st.get()) for k in range(len(p.urls))]
            except Exception:
                messagebox.showerror("Mẫu tên", "Mẫu tên không hợp lệ.", parent=win)
                return
            win.destroy()
            for u, nm in zip(p.urls, names):
                self.add_row(u, nm, edited=bool(nm), direct=p.directs.get(u))
            self.log(f"Đã thêm {len(p.urls)} link" + (f" (đánh số: '{names[0]}' → '{names[-1]}')." if names[0] else "."))

        bf = tk.Frame(win, bg=PANEL)
        bf.pack(pady=14)
        def load_file():
            text = self.read_txt_dialog(win)
            if text is not None:
                txt.delete("1.0", "end")
                txt.insert("1.0", text.strip())
                update_pv()
        Btn(bf, "＋ Thêm vào danh sách", ok, kind="primary", padx=22).pack(side="left", padx=6)
        Btn(bf, "📄 Mở tệp .txt…", load_file, kind="soft", padx=16).pack(side="left", padx=6)
        Btn(bf, "Hủy", win.destroy, kind="soft", padx=20).pack(side="left", padx=6)
        _place(win, self, 60, 80)
        win.grab_set()
        txt.focus_set()

    def rename(self, iid):
        it = self.eng.items.get(iid)
        if not it or it["status"] in ("Đang tải", "Đang xử lý...", "Đang dừng..."):
            return
        new = ask_text(self, "Sửa tên file", "Tên file (không cần đuôi .mp4):", it["title"] or "")
        if new and new.strip():
            it["title"], it["edited"] = new.strip(), True
            self.refresh(iid)

    def remove(self, iid):
        it = self.eng.items.get(iid)
        if not it:
            return
        if it["status"] in core.ACTIVE_STATES:
            self.log("Hãy bấm ❚❚ tạm dừng trước khi xóa mục này.")
            return
        self._checked.discard(iid)
        self._row_cache.pop(iid, None)
        self.eng.drop_item(iid)
        if self.tree.exists(iid):
            self.tree.delete(iid)
        self.update_ov()
        self._sync_empty()

    def remove_when_idle(self, iid, tries=30):
        """Xoa muc; neu dang tai thi tam dung truoc roi xoa."""
        it = self.eng.items.get(iid)
        if not it:
            return
        if it["status"] in core.BUSY_STATES:
            self.eng.pause_item(iid)
        if it["status"] in core.ACTIVE_STATES:
            if tries > 0:
                self.after(400, lambda: self.remove_when_idle(iid, tries - 1))
            else:
                self.log("Không xóa được mục đang xử lý, thử lại sau.")
            return
        self.remove(iid)

    def select_all(self):
        ids = list(self.tree.get_children(""))                       # chi cac dong dang hien (theo bo loc)
        if ids and set(ids) <= set(self.tree.selection()):
            self.tree.selection_set(())                              # da chon het -> bam lan nua de bo chon
        else:
            self.tree.selection_set(ids)

    def delete_selected(self):
        ids = self.selected_ids()
        if not ids:
            messagebox.showinfo("Xóa mục", "Hãy chọn các dòng muốn xóa: bấm ô ☐ ở đầu dòng (hoặc Ctrl / Shift + bấm), rồi bấm lại nút này.")
            return
        for i in ids:
            self.remove_when_idle(i)

    def clear_done(self):
        for iid in [i for i in self.eng.order if self.eng.items[i]["status"] == "Hoàn tất"]:
            self.remove(iid)

    def open_folder(self):
        d = self.folder_var.get().strip()
        if not d:
            return
        try:
            os.makedirs(d, exist_ok=True)
            if hasattr(os, "startfile"):
                os.startfile(d)
            elif shutil.which("xdg-open"):
                subprocess.Popen(["xdg-open", d])
        except Exception as e:
            self.log("✘ Không mở được thư mục: %s" % e)

    # ------------------------------------------------------------ hang doi / tam dung
    def par_count(self):
        v = self.par_var.get()
        try:
            return 10 ** 6 if v == core.UNLIMITED else max(1, int(v))
        except ValueError:
            return 2

    def prepare_run(self):
        """Kiem tra thu muc luu + che do aria2c truoc khi dua muc vao hang doi. False = khong chay."""
        folder = self.folder_var.get().strip()
        if not folder:
            messagebox.showerror("Thư mục lưu", "Hãy chọn thư mục lưu.")
            return False
        try:
            os.makedirs(folder, exist_ok=True)
        except OSError as e:
            messagebox.showerror("Thư mục lưu", str(e))
            return False
        if self.speed_var.get() == core.ARIA_NAME and not shutil.which("aria2c"):
            self.log("⚠ Chưa có aria2c — tự chuyển sang 'Tối đa (không giới hạn luồng)'. Muốn dùng «Siêu tốc»: tab «Tải dữ liệu cần thiết» → aria2c.")
            self.speed_var.set(core.DEFAULT_SPEED)
        if not tools.find_ffmpeg(appinfo.APP_DIR):
            self.log("⚠ Chưa có ffmpeg: video tải ở dạng hình + tiếng riêng sẽ KHÔNG ghép được. Vào tab «Tải dữ liệu cần thiết» tải ffmpeg.")
        self.conf = {"folder": folder, "q": core.QUALITIES[self.q_var.get()], "cookie": bool(self.eng.cookie_on and os.path.exists(self.cookie_file)),
                     "speed": core.SPEED_MODES[self.speed_var.get()], "overwrite": bool(self.overwrite_var.get())}
        return True

    def start_all(self):
        ids = [i for i in self.eng.order if self.eng.items[i]["status"] in ("Chờ", "Tạm dừng", "Lỗi")]
        if not ids:
            messagebox.showinfo("Danh sách trống", "Không có mục nào cần tải.")
            return
        if not self.prepare_run():
            return
        for i in ids:
            self.eng.enqueue(i, self.conf)
        self.eng.ensure_workers(self.par_count())

    def pause_all(self):
        self.eng.pause_all()

    # ------------------------------------------------------------ dung cho the «Quét bộ Douyin» (cung trang): tai ngay tai do, dung CHUNG cau hinh (thu muc luu, chat luong, cookie, toc do...)
    def config_summary(self):
        ck = bool(self.eng.cookie_on and os.path.exists(self.cookie_file))
        return "Lưu vào: %s   •   %s   •   %s   •   tải cùng lúc: %s   •   cookie: %s" % (self.folder_var.get().strip() or "(chưa chọn)", self.q_var.get(), self.speed_var.get(), self.par_var.get(), "bật" if ck else "tắt")

    def _ids_of(self, urls):
        urls = set(urls)
        return [i for i in self.eng.order if i in self.eng.items and self.eng.items[i]["url"] in urls]

    def urls_status(self, urls):
        """Tien trinh tai cua cac link: dict(total, done, run, wait, err, pause, pct)."""
        its = [self.eng.items[i] for i in self._ids_of(urls)]
        st = dict(total=len(its), done=0, run=0, wait=0, err=0, pause=0, pct=0.0)
        for it in its:
            s_ = it["status"]
            if s_ == "Hoàn tất":
                st["done"] += 1
            elif s_ in ("Đang tải", "Đang xử lý...", "Thử lại", "Đang dừng..."):
                st["run"] += 1
            elif s_ in ("Hàng đợi",):
                st["wait"] += 1
            elif s_ == "Lỗi":
                st["err"] += 1
            else:
                st["pause"] += 1                                  # Chờ / Tạm dừng
            st["pct"] += 100.0 if s_ == "Hoàn tất" else float(it.get("pct") or 0)
        if its:
            st["pct"] /= len(its)
        return st

    def start_urls(self, urls):
        """Bat dau tai (hoac tai tiep / thu lai) cac link da co trong danh sach. Tra ve so muc da dua vao hang doi; -1 neu cau hinh chua hop le."""
        ids = [i for i in self._ids_of(urls) if self.eng.items[i]["status"] in ("Chờ", "Tạm dừng", "Lỗi")]
        if not ids:
            return 0
        if not self.prepare_run():
            return -1
        for i in ids:
            self.eng.items[i]["tries"] = 0
            self.eng.enqueue(i, self.conf)
        self.eng.ensure_workers(self.par_count())
        return len(ids)

    def pause_urls(self, urls):
        for i in self._ids_of(urls):
            if self.eng.items[i]["status"] in core.ACTIVE_STATES:
                self.eng.pause_item(i)

    def toggle(self, iid):
        it = self.eng.items.get(iid)
        if not it:
            return
        if it["status"] in core.BUSY_STATES:
            self.eng.pause_item(iid)
        else:
            if not self.prepare_run():
                return
            it["tries"] = 0
            self.eng.enqueue(iid, self.conf)
            self.eng.ensure_workers(self.par_count())

    # ------------------------------------------------------------ cookie
    def refresh_cookie_label(self):
        text, good = core.cookie_summary(self.cookie_file)
        self.cookie_lbl.configure(text=(text + ("   " + self.cookie_src if (self.cookie_src and good is not None) else "")),
                                  fg=MUTED if good is None else (GREEN if good else RED))

    def paste_cookie(self):
        t = ask_text(self, "Dán cookie", "Dán nội dung cookies.txt (Netscape) HOẶC chuỗi 'name=value; name2=value2' của youtube.com:", "", height=12)
        if t and t.strip():
            core.write_cookie_text(self.cookie_file, t)
            self.cookie_src = "(nguồn: dán tay)"
            self.use_cookie.set(True)
            self.refresh_cookie_label()
            self.log("Đã lưu cookie dán tay.")

    def pick_cookie_file(self):
        p = filedialog.askopenfilename(title="Chọn cookies.txt", filetypes=[("Text", "*.txt"), ("All", "*.*")])
        if p:
            with open(p, encoding="utf-8", errors="ignore") as f:
                core.write_cookie_text(self.cookie_file, f.read())
            self.cookie_src = "(nguồn: %s)" % os.path.basename(p)
            self.use_cookie.set(True)
            self.refresh_cookie_label()
            self.log("Đã nạp file cookie.")

    def clear_cookie(self):
        try:
            os.remove(self.cookie_file)
        except OSError:
            pass
        self.cookie_src = ""
        self.use_cookie.set(False)
        self.refresh_cookie_label()

    def scan_cookies(self):
        if self.scanning:
            return
        sel = self.br_var.get()
        self.scanning = True
        self.scan_btn.configure(state="disabled")
        self.log("Bắt đầu quét cookie (nên tắt hẳn trình duyệt trước khi quét)...")
        names = core.BROWSERS if sel == "Tất cả" else [sel]

        def work():
            try:
                res, best = core.scan_browser_cookies(names, self.cookie_file, core.QLogger(self.eng.q, False))
            except Exception as e:
                res, best = [(n, 0, False, str(e)[:160]) for n in names], None
            self.eng.q.put(("scan_done", res, best))
        threading.Thread(target=work, daemon=True).start()

    def on_scan_done(self, results, best):
        self.scanning = False
        self.scan_btn.configure(state="normal")
        for n, cnt, login, err in results:
            if err:
                self.log(f"✘ {n}: {err}")
            elif cnt:
                self.log(f"✔ {n}: {cnt} cookie Google/YouTube" + (" (đã đăng nhập)" if login else " (chưa thấy đăng nhập)"))
            else:
                self.log(f"– {n}: không có cookie YouTube")
        if best:
            self.cookie_src = f"(nguồn: {best[0]})"
            self.use_cookie.set(True)
            self.refresh_cookie_label()
            self.log(f"→ Đã chọn cookie từ {best[0]} và lưu vào cookies.txt.")
            if not best[2]:
                messagebox.showwarning("Cookie", "Tìm thấy cookie nhưng có vẻ chưa đăng nhập YouTube trong trình duyệt đó.")
        else:
            if sys.platform == "darwin":
                messagebox.showwarning(
                    "Không quét được cookie",
                    "Không lấy được cookie.\n\n- Tắt hẳn trình duyệt (Cmd+Q, kể cả chạy nền) rồi quét lại.\n"
                    "- Chrome / Edge / Brave / Cốc Cốc: macOS sẽ hỏi quyền dùng chuỗi khóa (Keychain, mục «... Safe Storage»). "
                    "Nhập mật khẩu máy và bấm «Luôn cho phép» (hoặc «Cho phép»); bấm «Từ chối» là không đọc được cookie.\n"
                    "- Safari: vào Cài đặt hệ thống → Quyền riêng tư & Bảo mật → Truy cập toàn bộ ổ đĩa, bật cho AutoStudio.\n"
                    "- Hoặc dùng extension YT Cookie Exporter rồi bấm 'Chọn file...' / 'Dán cookie'.")
            else:
                messagebox.showwarning(
                    "Không quét được cookie",
                    "Không lấy được cookie.\n\n- Tắt hẳn trình duyệt (kể cả chạy nền) rồi quét lại.\n"
                    "- Chrome/Edge bản mới (từ v127) mã hóa cookie kiểu App-Bound nên có thể không đọc được: "
                    "hãy thử Firefox, hoặc dùng extension YT Cookie Exporter rồi bấm 'Chọn file...' / 'Dán cookie'.")

    # ------------------------------------------------------------ su kien tu luong tai
    def poll(self):
        try:
            self._poll_events()
            self._tick += 1
            if self._tick % 7 == 0:                                       # ~1 giay: muc dang tai ma khong co du lieu -> cap nhat dong chu «Chờ dữ liệu N giây…»
                now = time.time()
                for iid, it in list(self.eng.items.items()):
                    if it["status"] == "Đang tải" and it.get("last_prog") and now - float(it["last_prog"]) > 3:
                        self.refresh(iid)
            self.update_summary()
        except Exception:
            try:
                import engine
                import traceback
                engine.log("ytdl.poll loi:\n%s" % traceback.format_exc())
            except Exception:
                pass
        try:
            self._poll_id = self.after(150, self.poll)
        except tk.TclError:
            pass

    def _poll_events(self):
        prog, other = {}, []
        for _ in range(4000):                                           # nhieu luong cung bao tien do: chi lay su kien moi nhat cua tung muc
            try:
                ev = self.eng.q.get_nowait()
            except queue.Empty:
                break
            if ev[0] == "prog":
                prog[ev[1]] = ev
            else:
                other.append(ev)
        for ev in other:
            k = ev[0]
            if k == "refresh":
                self.refresh(ev[1])
            elif k == "log":
                self.log(ev[1])
            elif k == "title":
                if self.eng.on_title(ev[1], ev[2]):
                    self.refresh(ev[1])
            elif k == "expand":
                iid, ents = ev[1], ev[2]
                if iid in self.eng.items:
                    self.eng.items[iid]["status"] = "Tạm dừng"            # cho phep xoa
                    self.remove(iid)
                existing = {i["url"] for i in self.eng.items.values()}
                for u, t in ents:
                    if u not in existing:
                        self.add_row(u, t or None)
                        existing.add(u)
                self.log(f"Đã thêm {len(ents)} video từ playlist.")
            elif k == "scan_done":
                self.on_scan_done(ev[1], ev[2])
        for iid in prog:
            self.refresh_prog(iid)

    def update_summary(self):
        its = list(self.eng.items.values())
        total = len(its)
        done = sum(1 for i in its if i["status"] == "Hoàn tất")
        run = [i for i in its if i["status"] == "Đang tải"]
        now = time.time()
        for iid, i in list(self.eng.items.items()):                    # aria2c khong bao % luc dau -> dong hien thong bao thay the (doi theo thoi gian)
            if i["status"] == "Đang tải" and i["aria"]:
                self.tree_update(iid)
        now_ = time.time()
        bps = sum(i["bps"] for i in run if not i.get("last_prog") or now_ - float(i["last_prog"]) <= 3)      # muc dang im (khong co du lieu) khong tinh vao «Tổng tốc độ» (truoc day hien mai toc do cu)
        self.speed_lbl.configure(text=core.fmt_speed(bps) if run else "0 KB/s")
        self.total_pb.set((sum(i["pct"] for i in its) / total) if total else 0, ACCENT)
        nsel = len(self.tree.selection())
        self.count_lbl.configure(text=(f"{total} video" + (f"  •  đã chọn {nsel}" if nsel else "")) if total else "")
        btn_txt = f"🗑 Xóa đã chọn ({nsel})" if nsel else "🗑 Xóa đã chọn"
        if self.del_btn.cget("text") != btn_txt:
            self.del_btn.configure(text=btn_txt)
        if total:
            self.sum_lbl.configure(text=f"Hoàn tất {done}/{total}   •   Đang tải {len(run)}   •   Tạm dừng {sum(1 for i in its if i['status'] == 'Tạm dừng')}")
        else:
            self.sum_lbl.configure(text="Sẵn sàng")

    # ------------------------------------------------------------ khung Auto Studio
    @property
    def is_busy(self):
        return self.scanning or self.eng.any_active()

    def on_show(self):
        self.refresh_tools()

    def on_wheel(self, e):
        self.vs.on_wheel(e)                                            # con tro tren danh sach (Treeview): chi danh sach cuon, trang khong cuon (theme.owns_wheel)

    def can_close(self):
        n = sum(1 for i in self.eng.items.values() if i["status"] in core.ACTIVE_STATES)
        if not n:
            return True
        return messagebox.askyesno("Tải video", "Còn %d video đang tải / chờ tải.\nThoát sẽ tạm dừng chúng (phần đã tải được giữ lại, lần sau tải tiếp). Thoát?" % n, parent=self)

    def shutdown(self):
        self.cfg.update(folder=self.folder_var.get(), quality=self.q_var.get(), speed=self.speed_var.get(), parallel=self.par_var.get(),
                        ver=2, use_cookie=bool(self.eng.cookie_on), browser=self.br_var.get(), overwrite=bool(self.overwrite_var.get()), opts_open=self._opts_open)
        core.save_settings(self.settings_file, self.cfg)
        self.eng.shutdown()
