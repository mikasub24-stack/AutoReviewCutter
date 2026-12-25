"""Bang chon nhan dan cho trang Edit: nhom, tim kiem, nhan dan cua toi, hieu ung mac dinh khi them."""
import os
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from PIL import ImageTk

import edit_render as core
import edit_stickers as E
import edit_dragscroll
import theme as T

COLS = 6
PAGE = 90                                              # so nhan dan hien moi lan (thu muc cua toi co the co hang tram anh)
ALL = "Tất cả"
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
        self.minsize(860, 520)
        top = page.winfo_toplevel()
        self.geometry("%dx%d+%d+%d" % (COLS * CELL_W + 190, min(640, max(520, top.winfo_height() - 120)), top.winfo_rootx() + 80, top.winfo_rooty() + 60))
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
        self.limit = PAGE
        self.v_group = tk.StringVar(value=ALL)
        self._thumbs = {}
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
        self.groupbar = tk.Frame(self, bg=T.BG)
        tk.Label(self.groupbar, text="Nhóm", bg=T.BG, fg=T.MUTED, font=T.FONTS).pack(side="left", padx=(0, 4))
        self.groupbox = ttk.Combobox(self.groupbar, textvariable=self.v_group, values=(ALL,), state="readonly", width=34)
        self.groupbox.pack(side="left", padx=(0, 10))
        self.groupbox.bind("<<ComboboxSelected>>", lambda e: self.show())
        T.Btn(self.groupbar, "Bỏ liên kết thư mục ▾", self.unlink_menu, kind="soft", padx=10, pady=3, font=T.FONTS).pack(side="left")
        self.groupnote = tk.Label(self.groupbar, text="", bg=T.BG, fg=T.MUTED, font=T.FONTS)
        self.groupnote.pack(side="left", padx=10)
        mid = tk.Frame(self, bg=T.PANEL, highlightbackground=T.BORDER, highlightthickness=1)
        mid.pack(fill="both", expand=True, padx=14, pady=4)
        self.cv = tk.Canvas(mid, bg=T.PANEL, highlightthickness=0)
        sb = T.RoundScroll(mid, command=self.cv.yview)
        self.cv.configure(yscrollcommand=sb.set)
        edit_dragscroll.area(self.cv)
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
        tk.Label(self, textvariable=self.status, bg=T.BG, fg=T.MUTED, font=T.FONTS, anchor="w", justify="left", wraplength=COLS * CELL_W + 140).pack(fill="x", padx=14, pady=(4, 2))
        foot = tk.Frame(self, bg=T.BG)
        foot.pack(fill="x", padx=14, pady=(2, 12))
        T.Btn(foot, "Đóng", self.destroy, kind="soft", padx=18, pady=6, font=T.FONTB).pack(side="right")
        T.Btn(foot, "＋ Cụm Like · Đăng ký · Chuông", self.combo_subscribe, kind="primary", padx=14, pady=6, font=T.FONTB).pack(side="left")
        T.Btn(foot, "＋ Ảnh / GIF của tôi…", self.import_mine, kind="soft", padx=14, pady=6, font=T.FONTB).pack(side="left", padx=8)
        T.Btn(foot, "📁 Thư mục của tôi…", self.link_folder, kind="soft", padx=14, pady=6, font=T.FONTB).pack(side="left")
        self.vbtn = T.Btn(foot, "🎞 Tách từ video…", self.from_video, kind="violet", padx=14, pady=6, font=T.FONTB)
        self.vbtn.pack(side="left", padx=8)

    def _wheel(self, e):
        self.cv.yview_scroll(-1 * (e.delta // 120) * 3, "units")

    def pick_cat(self, c):
        self.cat.set(c)
        self.search.set("")
        self.limit = PAGE
        self.v_group.set(ALL)
        self.show()

    # ------------------------------------------------------------ luoi nhan dan
    def items(self):
        q = self.search.get().strip().lower()
        out = []
        if q:
            for cat, rows in E.catalog():
                out += [(sid, name) for sid, name in rows if q in name.lower() or q in sid.lower()]
            out += [(str(p), p.stem) for p, g in self.mine if q in p.stem.lower() or q in g.lower()]
            return out
        c = self.cat.get()
        if c == "Của tôi":
            g = self.v_group.get()
            return [(str(p), p.stem) for p, grp in self.mine if g == ALL or grp == g]
        return dict(E.catalog()).get(c, [])

    def show(self, keep=None):
        self.mine = E.user_entries() if (self.cat.get() == "Của tôi" or self.search.get().strip()) else []
        if self.cat.get() == "Của tôi" and not self.search.get().strip():
            groups = sorted({g for _, g in self.mine}, key=str.lower)
            self.groupbox.configure(values=(ALL,) + tuple(groups))
            if self.v_group.get() not in groups:
                self.v_group.set(ALL)
            self.groupnote.configure(text="%d ảnh · %d thư mục liên kết" % (len(self.mine), len(E.user_roots())))
            if not self.groupbar.winfo_ismapped():
                self.groupbar.pack(fill="x", padx=14, pady=(0, 4), before=self.cv.master)
        else:
            self.groupbar.pack_forget()
        for b in self.catbtn.values():
            b.configure(kind="soft")
        if not self.search.get().strip() and self.cat.get() in self.catbtn:
            self.catbtn[self.cat.get()].configure(kind="primary")
        for w in self.inner.winfo_children():
            w.destroy()
        self.photos = []
        items = self.items()
        total = len(items)
        items = items[:self.limit]
        if not items:
            tk.Label(self.inner, text="Chưa có gì ở đây." + ("  Bấm «📁 Thư mục của tôi…» để liên kết thư mục, «🎞 Tách từ video…» để tách nhãn dán động, hoặc «＋ Ảnh / GIF của tôi…»." if self.cat.get() == "Của tôi" else ""), bg=T.PANEL, fg=T.MUTED, font=T.FONT).grid(padx=20, pady=30)
        for i, (sid, name) in enumerate(items):
            try:
                im = self._thumbs.get(sid)
                if im is None:
                    im = self._thumbs[sid] = E.thumb(sid, THUMB)
                ph = ImageTk.PhotoImage(im)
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
        if total > len(items):
            more = tk.Frame(self.inner, bg=T.PANEL)
            more.grid(row=(len(items) + COLS - 1) // COLS, column=0, columnspan=COLS, pady=8)
            T.Btn(more, "Xem thêm (%d ảnh nữa)" % (total - len(items)), self.more, kind="soft", padx=16, pady=5, font=T.FONTS).pack()
        if keep is None:
            self.cv.yview_moveto(0)
        else:
            self.update_idletasks()
            self.cv.yview_moveto(keep)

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
            before = len(self.page.p["layers"])
            self.page.add_sticker(sid, self.mult(), self.anim(sid), self.dur())
            if len(self.page.p["layers"]) == before + 1:
                self.destroy()
        except Exception as e:
            messagebox.showerror("Nhãn dán", str(e)[:1500], parent=self)

    def combo_subscribe(self):
        try:
            before = len(self.page.p["layers"])
            self.page.add_subscribe_combo(self.dur() if self.dur() > 2 else 4.0)
            if len(self.page.p["layers"]) == before + 3:
                self.destroy()
        except Exception as e:
            messagebox.showerror("Nhãn dán", str(e)[:1500], parent=self)

    def from_video(self):
        if getattr(self, "_job", None):
            return
        paths = filedialog.askopenfilenames(parent=self, title="Chọn video nhãn dán nền đen (hoặc nền trong suốt)",
                                            filetypes=[("Video", "*.mp4 *.mov *.mkv *.m4v *.webm *.avi"), ("Tất cả", "*.*")])
        if not paths:
            return
        try:
            ff = self.page.ff()
        except Exception as e:
            messagebox.showerror("Nhãn dán", str(e)[:1500], parent=self)
            return
        import queue
        import threading
        import video_stickers as V
        q = queue.Queue()
        self._job = q
        self.vbtn.configure(state="disabled")

        def work():
            made, errs = 0, []
            for i, v in enumerate(paths):
                stem = os.path.splitext(os.path.basename(v))[0]
                out = E.video_folder() / (stem or "video")
                k = 2
                while out.exists():
                    out = E.video_folder() / ("%s (%d)" % (stem, k))
                    k += 1
                try:
                    r = V.extract(v, out, ff, progress=lambda p, m, i=i: q.put(("p", "[%d/%d] %s" % (i + 1, len(paths), m))))
                    made += len(r)
                except Exception as e:
                    errs.append("%s: %s" % (os.path.basename(v), e))
                    if out.exists() and not any(out.iterdir()):
                        out.rmdir()
            q.put(("done", (made, errs)))
        threading.Thread(target=work, daemon=True).start()
        self.status.set("Đang tách nhãn dán… (có thể mất vài chục giây mỗi video)")

        def poll():
            try:
                while True:
                    kind, val = q.get_nowait()
                    if kind == "p":
                        self.status.set(val)
                    else:
                        self._job = None
                        self.vbtn.configure(state="normal")
                        made, errs = val
                        if made:
                            self.pick_cat("Của tôi")
                        msg = "Đã tách %d nhãn dán động vào «Của tôi» (lưu ở %s)." % (made, E.video_folder())
                        if errs:
                            msg += "\n⚠ " + "\n⚠ ".join(errs)
                        self.status.set(msg)
                        if errs and not made:
                            messagebox.showerror("Nhãn dán", "\n".join(errs)[:1500], parent=self)
                        return
            except queue.Empty:
                pass
            except tk.TclError:
                return
            self.after(150, poll)
        poll()

    def more(self):
        top = self.cv.yview()[0]
        self.limit += PAGE
        self.show(keep=top)

    def link_folder(self):
        d = filedialog.askdirectory(parent=self, title="Chọn thư mục nhãn dán (gồm cả thư mục con)")
        if not d:
            return
        try:
            n = E.add_user_root(d)
        except Exception as e:
            messagebox.showerror("Nhãn dán", str(e)[:1500], parent=self)
            return
        self.pick_cat("Của tôi")
        self.status.set(("Đã liên kết «%s»: %d ảnh/GIF/WebP. File vẫn nằm ở thư mục đó (không chép), thêm file mới vào đó thì mở lại bảng này là thấy." % (d, n))
                        if n else ("Thư mục «%s» chưa có ảnh PNG/GIF/WebP/JPG nào. Vẫn đã liên kết; thêm ảnh vào rồi mở lại bảng." % d))

    def unlink_menu(self):
        roots = E.user_roots()
        m = tk.Menu(self, tearoff=0)
        if not roots:
            m.add_command(label="(chưa liên kết thư mục nào)", state="disabled")
        for r in roots:
            m.add_command(label="Bỏ: " + r, command=lambda r=r: self.unlink(r))
        m.tk_popup(self.winfo_pointerx(), self.winfo_pointery())

    def unlink(self, root):
        E.remove_user_root(root)
        self.pick_cat("Của tôi")
        self.status.set("Đã bỏ liên kết «%s». File trong thư mục đó không bị xóa." % root)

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
