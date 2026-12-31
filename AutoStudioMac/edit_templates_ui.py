# -*- coding: utf-8 -*-
"""Tab «Mẫu» cua Edit: luoi mau (anh dai dien + ten), bam la ap; luu ban dung dang mo thanh mau; chuot phai mau tu luu de xoa.

Trang Edit can cung cap: p (ban dung), checkpoint(), refresh(), _autosave_soon(), _export_lock(), message, ask_name(title, prompt)."""
import tempfile
import tkinter as tk
from pathlib import Path

from PIL import Image, ImageTk

import edit_templates as TP
import edit_tilesamples as TS
import theme as T


class TemplatePanel:
    def __init__(self, page, parent):
        self.page = page
        self.photos = {}
        self.cells = []
        tk.Label(parent, text="Bấm một mẫu để áp cho video của bạn (Ctrl+Z để bỏ).", bg=T.PANEL, fg=T.MUTED, font=T.FONTS, anchor="w",
                 justify="left", wraplength=250).pack(fill="x", padx=12, pady=(10, 6))
        T.Btn(parent, "Lưu bản dựng này thành mẫu", self.save_current, kind="tog", padx=8, pady=6, font=T.FONTS).pack(fill="x", padx=10, pady=(0, 6))
        holder = tk.Frame(parent, bg=T.PANEL)
        holder.pack(fill="both", expand=True, padx=4)
        self.canvas = cv = tk.Canvas(holder, bg=T.PANEL, highlightthickness=0, bd=0, height=300)
        scroll = T.RoundScroll(holder, command=cv.yview)
        cv.configure(yscrollcommand=scroll.set)
        scroll.pack(side="right", fill="y")
        cv.pack(side="left", fill="both", expand=True)
        self.grid = tk.Frame(cv, bg=T.PANEL)
        win = cv.create_window(0, 0, window=self.grid, anchor="nw")
        self.grid.bind("<Configure>", lambda e: cv.configure(scrollregion=cv.bbox("all")))
        cv.bind("<Configure>", lambda e: (cv.itemconfigure(win, width=e.width), self.layout(e.width)))
        for widget in (cv, self.grid):
            self.bind_wheel(widget)
        self.columns = 2
        self.built = False

    def bind_wheel(self, widget):
        def wheel(e):
            self.canvas.yview_scroll(-1 if (getattr(e, "delta", 0) > 0 or getattr(e, "num", 0) == 4) else 1, "units")
            return "break"
        for event in ("<MouseWheel>", "<Button-4>", "<Button-5>"):
            widget.bind(event, wheel)

    def layout(self, width):
        columns = max(1, width // 122)
        if columns != self.columns and self.built:
            self.columns = columns
            self.place()
        self.columns = columns

    def scene(self):
        path = Path(tempfile.gettempdir()) / "autostudio_tpl_scene.png"
        try:
            TS.scene(path)
            return Image.open(path).convert("RGB")
        except OSError:
            return Image.new("RGB", (192, 192), "#34343b")

    def build(self):
        """Ve cac o mau (chi khi mo tab, de khoi dong khong cham)."""
        for w in self.grid.winfo_children():
            w.destroy()
        scene = self.scene()
        self.cells = []
        items = [(t, False) for t in TP.BUILTIN] + [(t, True) for t in TP.load_user()]
        for tpl, mine in items:
            cell = tk.Frame(self.grid, bg=T.PANEL2, highlightthickness=1, highlightbackground=T.BORDER, cursor="hand2")
            try:
                photo = ImageTk.PhotoImage(TP.thumbnail(tpl, scene))
            except Exception:
                photo = None
            picture = tk.Label(cell, image=photo, bg="#000000", width=108, height=132) if photo else tk.Label(cell, bg="#000000", width=14, height=7)
            picture.image = photo
            picture.pack(padx=2, pady=(2, 0))
            name = tk.Label(cell, text=("★ " if mine else "") + tpl["name"], bg=T.PANEL2, fg=T.TEXT, font=T.FONTS, wraplength=108, height=2)
            name.pack(fill="x")
            for widget in (cell, picture, name):
                widget.bind("<Button-1>", lambda e, t=tpl: self.use(t))
                if mine:
                    widget.bind("<Button-3>", lambda e, t=tpl: self.delete_menu(e, t))
                widget.bind("<Enter>", lambda e, c=cell, t=tpl: (c.configure(highlightbackground=T.ACCENT), self.page.message.set(t["name"] + ": " + t.get("about", ""))))
                widget.bind("<Leave>", lambda e, c=cell: c.configure(highlightbackground=T.BORDER))
                self.bind_wheel(widget)
            self.cells.append(cell)
        self.built = True
        self.place()

    def place(self):
        for i, cell in enumerate(self.cells):
            cell.grid(row=i // self.columns, column=i % self.columns, padx=3, pady=3, sticky="n")
        for c in range(6):
            self.grid.columnconfigure(c, weight=1 if c < self.columns else 0)

    def use(self, tpl):
        page = self.page
        if page._export_lock():
            return
        if not any(not c.get("gap") for c in page.p["clips"]):
            page.message.set("Thêm video vào bản dựng trước rồi chọn mẫu.")
            return
        new = TP.apply(page.p, tpl)
        page.checkpoint()
        page.p.clear()
        page.p.update(new)
        page.sel = ("clips", next(i for i, c in enumerate(page.p["clips"]) if not c.get("gap")))
        page.refresh()
        page._autosave_soon()
        page.message.set("Đã áp mẫu «%s»: màu, chuyển cảnh, hiệu ứng và chữ. Ctrl+Z để bỏ." % tpl["name"])

    def save_current(self):
        page = self.page
        try:
            name = page.ask_name("Lưu thành mẫu", "Tên mẫu:")
            if not name or not str(name).strip():
                return
            tpl = TP.from_project(page.p, name)
            mine = [t for t in TP.load_user() if t["name"] != tpl["name"]] + [tpl]
            TP.save_user(mine)
        except (ValueError, OSError) as e:
            page.message.set("Chưa lưu được mẫu: %s" % e)
            return
        self.build()
        page.message.set("Đã lưu mẫu «%s». Chuột phải vào mẫu để xóa." % tpl["name"])

    def delete(self, tpl):
        TP.save_user([t for t in TP.load_user() if t["name"] != tpl["name"]])
        self.build()
        self.page.message.set("Đã xóa mẫu «%s»." % tpl["name"])

    def delete_menu(self, event, tpl):
        menu = tk.Menu(self.grid, tearoff=0, bg=T.PANEL2, fg=T.TEXT, font=T.FONT)
        menu.add_command(label="Xóa mẫu «%s»" % tpl["name"], command=lambda: self.delete(tpl))
        try:
            menu.tk_popup(event.x_root, event.y_root)
        finally:
            menu.grab_release()
