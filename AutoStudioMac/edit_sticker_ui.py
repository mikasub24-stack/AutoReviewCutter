"""Bang chon nhan dan cho trang Edit: nhom, tim kiem, nhan dan cua toi, hieu ung mac dinh khi them."""
import os
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from PIL import ImageTk

import edit_render as core
import edit_stickers as E
import theme as T

COLS = 6
CELL_W, CELL_H = 118, 100
THUMB = (100, 66)
AUTO = "Tự động"
# vong lap gan san theo tung nhan dan khi chon «Tu dong»
AUTO_LOOP = {"sub_bell": "Lắc lư", "sub_bell1": "Lắc lư", "sub_dangky_bell": "Nhịp đập", "heart": "Nhịp đập", "heart_pink": "Nhịp đập", "hearts": "Nhịp đập", "flame": "Nhịp đập",
             "sparkle": "Nhấp nháy", "sparkles": "Nhấp nháy", "star": "Xoay chậm", "sub_pointer": "Nảy lên xuống", "arr_r": "Nảy lên xuống", "arr_d": "Nảy lên xuống", "arr_u": "Nảy lên xuống",
             "arr_l": "Nảy lên xuống", "chevrons": "Nảy lên xuống", "sub_like": "Nhịp đập", "sub_thumb": "Nhịp đập", "sub_thumb_gold": "Nhịp đập", "tap": "Nhịp đập", "o_balloon": "Bồng bềnh",
             "o_cloud": "Bồng bềnh", "o_rocket": "Nảy lên xuống", "bolt": "Nhấp nháy", "crown": "Nhịp đập", "o_gift": "Lắc lư", "o_trophy": "Nhịp đập"}


class StickerPanel(tk.Toplevel):
    def __init__(self, page):
        super().__init__(page)
        self.page = page
        self.title("Nhãn dán và hiệu ứng")
        self.configure(bg=T.BG)
        self.transient(page.winfo_toplevel())
        self.minsize(760, 520)
        top = page.winfo_toplevel()
        self.geometry("%dx%d+%d+%d" % (COLS * CELL_W + 60, min(640, max(520, top.winfo_height() - 120)), top.winfo_rootx() + 80, top.winfo_rooty() + 60))
        self.cats = [c for c, _ in E.catalog()] + ["Của tôi"]
        self.cat = tk.StringVar(value=self.cats[0])
        self.search = tk.StringVar()
        self.v_in = tk.StringVar(value="Bật nảy")
        self.v_loop = tk.StringVar(value=AUTO)
        self.v_out = tk.StringVar(value="Mờ dần")
        self.v_size = tk.StringVar(value="Vừa")
        self.v_dur = tk.StringVar(value="3.5")
        self.status = tk.StringVar(value="Bấm vào nhãn dán để thêm vào vạch phát hiện tại. Kéo trong khung xem để đổi chỗ và cỡ.")
        self.photos = []
        self._build()
        self.show()
        self.bind("<Escape>", lambda e: self.destroy())

    # ------------------------------------------------------------ giao dien
    def _build(self):
        head = tk.Frame(self, bg=T.BG)
        head.pack(fill="x", padx=14, pady=(12, 4))
        tk.Label(head, text="Nhãn dán", font=T.FONTH, bg=T.BG, fg=T.TEXT).pack(side="left")
        tk.Label(head, text="%d mẫu dựng sẵn · thêm ảnh/GIF của bạn ở mục «Của tôi»" % len(E.ids()), font=T.FONTS, bg=T.BG, fg=T.MUTED).pack(side="left", padx=12, pady=(8, 0))
        T.entry(head, self.search, width=22).pack(side="right", ipady=3)
        tk.Label(head, text="Tìm", bg=T.BG, fg=T.MUTED, font=T.FONT).pack(side="right", padx=6)
        self.search.trace_add("write", lambda *a: self.show())
        bar = tk.Frame(self, bg=T.BG)
        bar.pack(fill="x", padx=14, pady=(2, 6))
        self.catbtn = {}
        for i, c in enumerate(self.cats):
            b = T.Btn(bar, c, lambda c=c: self.pick_cat(c), kind="soft", padx=10, pady=4, font=T.FONTS)
            b.grid(row=i // 5, column=i % 5, padx=2, pady=2, sticky="w")
            self.catbtn[c] = b
        mid = tk.Frame(self, bg=T.PANEL, highlightbackground=T.BORDER, highlightthickness=1)
        mid.pack(fill="both", expand=True, padx=14, pady=4)
        self.cv = tk.Canvas(mid, bg=T.PANEL, highlightthickness=0)
        sb = ttk.Scrollbar(mid, orient="vertical", command=self.cv.yview)
        self.cv.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        self.cv.pack(side="left", fill="both", expand=True)
        self.inner = tk.Frame(self.cv, bg=T.PANEL)
        self.cv.create_window(0, 0, window=self.inner, anchor="nw")
        self.inner.bind("<Configure>", lambda e: self.cv.configure(scrollregion=self.cv.bbox("all")))
        for w in (self.cv, self.inner):
            w.bind("<MouseWheel>", self._wheel)
            w.bind("<Button-4>", lambda e: self.cv.yview_scroll(-3, "units"))
            w.bind("<Button-5>", lambda e: self.cv.yview_scroll(3, "units"))
        opt = tk.Frame(self, bg=T.BG)
        opt.pack(fill="x", padx=14, pady=(6, 2))

        def combo(label, var, values, width):
            tk.Label(opt, text=label, bg=T.BG, fg=T.MUTED, font=T.FONTS).pack(side="left", padx=(0, 4))
            ttk.Combobox(opt, textvariable=var, values=values, state="readonly", width=width).pack(side="left", padx=(0, 10))

        combo("Vào", self.v_in, core.ENTER, 12)
        combo("Lặp", self.v_loop, (AUTO,) + core.LOOP, 12)
        combo("Ra", self.v_out, core.EXIT, 10)
        combo("Cỡ", self.v_size, ("Nhỏ", "Vừa", "Lớn", "Rất lớn"), 7)
        tk.Label(opt, text="Hiện (giây)", bg=T.BG, fg=T.MUTED, font=T.FONTS).pack(side="left", padx=(0, 4))
        T.entry(opt, self.v_dur, width=5).pack(side="left", ipady=2)
        tk.Label(self, textvariable=self.status, bg=T.BG, fg=T.MUTED, font=T.FONTS, anchor="w", justify="left", wraplength=COLS * CELL_W + 20).pack(fill="x", padx=14, pady=(4, 2))
        foot = tk.Frame(self, bg=T.BG)
        foot.pack(fill="x", padx=14, pady=(2, 12))
        T.Btn(foot, "Đóng", self.destroy, kind="soft", padx=18, pady=6, font=T.FONTB).pack(side="right")
        T.Btn(foot, "＋ Cụm Like · Đăng ký · Chuông", self.combo_subscribe, kind="primary", padx=14, pady=6, font=T.FONTB).pack(side="left")
        T.Btn(foot, "＋ Ảnh / GIF của tôi…", self.import_mine, kind="soft", padx=14, pady=6, font=T.FONTB).pack(side="left", padx=8)

    def _wheel(self, e):
        self.cv.yview_scroll(-1 * (e.delta // 120) * 3, "units")

    def pick_cat(self, c):
        self.cat.set(c)
        self.search.set("")
        self.show()

    # ------------------------------------------------------------ luoi nhan dan
    def items(self):
        q = self.search.get().strip().lower()
        out = []
        if q:
            for cat, rows in E.catalog():
                out += [(sid, name) for sid, name in rows if q in name.lower() or q in sid.lower()]
            out += [(str(p), p.stem) for p in E.user_stickers() if q in p.stem.lower()]
            return out
        c = self.cat.get()
        if c == "Của tôi":
            return [(str(p), p.stem) for p in E.user_stickers()]
        return dict(E.catalog()).get(c, [])

    def show(self):
        for b in self.catbtn.values():
            b.configure(kind="soft")
        if not self.search.get().strip() and self.cat.get() in self.catbtn:
            self.catbtn[self.cat.get()].configure(kind="primary")
        for w in self.inner.winfo_children():
            w.destroy()
        self.photos = []
        items = self.items()
        if not items:
            tk.Label(self.inner, text="Chưa có gì ở đây." + ("  Bấm «＋ Ảnh / GIF của tôi…» để thêm." if self.cat.get() == "Của tôi" else ""), bg=T.PANEL, fg=T.MUTED, font=T.FONT).grid(padx=20, pady=30)
        for i, (sid, name) in enumerate(items):
            try:
                ph = ImageTk.PhotoImage(E.thumb(sid, THUMB))
            except Exception:
                continue
            self.photos.append(ph)
            cell = tk.Frame(self.inner, bg=T.PANEL, width=CELL_W, height=CELL_H, cursor="hand2")
            cell.grid(row=i // COLS, column=i % COLS, padx=3, pady=3)
            cell.grid_propagate(False)
            pic = tk.Label(cell, image=ph, bg=T.PANEL2, width=THUMB[0] + 8, height=THUMB[1] + 6)
            pic.pack(pady=(4, 2))
            cap = tk.Label(cell, text=name[:18], bg=T.PANEL, fg=T.MUTED, font=T.FONTS)
            cap.pack()
            for w in (cell, pic, cap):
                w.bind("<Button-1>", lambda e, s=sid: self.add(s))
                w.bind("<Enter>", lambda e, p=pic: p.configure(bg=T.SOFT_H))
                w.bind("<Leave>", lambda e, p=pic: p.configure(bg=T.PANEL2))
                w.bind("<MouseWheel>", self._wheel)
        self.cv.yview_moveto(0)

    # ------------------------------------------------------------ them vao timeline
    def anim(self, sid):
        loop = self.v_loop.get()
        if loop == AUTO:
            loop = AUTO_LOOP.get(sid, "Không")
        return {"anim_in": self.v_in.get(), "anim_loop": loop, "anim_out": self.v_out.get()}

    def mult(self):
        return {"Nhỏ": .7, "Vừa": 1.0, "Lớn": 1.45, "Rất lớn": 2.0}.get(self.v_size.get(), 1.0)

    def dur(self):
        try:
            return min(120., max(.6, float(self.v_dur.get().replace(",", "."))))
        except ValueError:
            return 3.5

    def add(self, sid):
        try:
            self.page.add_sticker(sid, self.mult(), self.anim(sid), self.dur())
            self.status.set("Đã thêm vào %.1f giây. Chọn lớp trên timeline để đổi hiệu ứng, kéo trong khung xem để đổi chỗ." % self.page.t)
        except Exception as e:
            messagebox.showerror("Nhãn dán", str(e)[:1500], parent=self)

    def combo_subscribe(self):
        try:
            self.page.add_subscribe_combo(self.dur() if self.dur() > 2 else 4.0)
            self.status.set("Đã thêm cụm Like → Đăng ký → Chuông (3 lớp, mỗi cái vào cách nhau chút).")
        except Exception as e:
            messagebox.showerror("Nhãn dán", str(e)[:1500], parent=self)

    def import_mine(self):
        paths = filedialog.askopenfilenames(parent=self, title="Chọn ảnh hoặc GIF làm nhãn dán",
                                            filetypes=[("Ảnh / GIF / APNG", "*.png *.apng *.gif *.webp *.jpg *.jpeg *.bmp"), ("Tất cả", "*.*")])
        n = 0
        for p in paths:
            try:
                E.import_user(p)
                n += 1
            except Exception as e:
                messagebox.showerror("Nhãn dán", "Không chép được %s:\n%s" % (os.path.basename(p), e), parent=self)
        if n:
            self.pick_cat("Của tôi")
            self.status.set("Đã thêm %d ảnh vào «Của tôi» (lưu ở %s)." % (n, E.user_folder()))
