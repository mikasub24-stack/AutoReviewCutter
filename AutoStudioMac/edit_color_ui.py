# -*- coding: utf-8 -*-
"""Hop «HSL / Đường cong» cua tab Edit: keo la khung xem doi ngay; ca phien mo hop la MOT buoc Hoan tac.

Hop giao tiep voi trang Edit qua dung bon ham: current() (clip dang chon), checkpoint(), draw(), refresh()."""
import tkinter as tk

import edit_ask
import edit_color as C
import edit_slider
import theme as T

PAD = 14
SIDE = 256                  # canh o ve duong cong (diem anh)


class ColorDialog(tk.Toplevel):
    def __init__(self, page, tab="hsl"):
        app = page.winfo_toplevel()
        super().__init__(app)
        self.withdraw()
        self.page = page
        self.title("HSL và đường cong màu")
        self.configure(bg=T.BG)
        self.transient(app)
        self.resizable(False, False)
        self.changed = False
        self.band = "r"
        self.channel = "m"
        self.points = C.IDENTITY
        self.drag_point = None
        self._job = None
        self._loading = False
        self.vars = [tk.StringVar(self, value="0") for _ in range(3)]

        head = tk.Frame(self, bg=T.BG)
        head.pack(fill="x", padx=PAD, pady=(PAD, 8))
        self.tab_buttons = {}
        for key, text in (("hsl", "HSL"), ("curve", "Đường cong")):
            b = T.Btn(head, text, lambda k=key: self.show(k), kind="soft", padx=18, pady=5, font=T.FONTB)
            b.pack(side="left", padx=(0, 6))
            self.tab_buttons[key] = b

        self.body = tk.Frame(self, bg=T.BG, width=SIDE + 40, height=SIDE + 110)
        self.body.pack(padx=PAD)
        self.body.pack_propagate(False)
        self._build_hsl()
        self._build_curve()

        foot = tk.Frame(self, bg=T.BG)
        foot.pack(fill="x", padx=PAD, pady=(8, PAD))
        T.Btn(foot, "Đặt lại tất cả", self.reset_all, kind="soft", padx=12, pady=6, font=T.FONT).pack(side="left")
        T.Btn(foot, "Xong", self.close, kind="primary", padx=24, pady=6, font=T.FONTB).pack(side="right")
        self.bind("<Escape>", lambda e: self.close())
        self.protocol("WM_DELETE_WINDOW", self.close)
        self.show(tab)
        edit_ask.place_over_app(self, page)
        self._to_side(app)
        self.deiconify()
        try:
            self.grab_set()
        except tk.TclError:
            pass

    def _to_side(self, app):
        """Dat hop sat mep phai cua so ung dung de khong che khung xem."""
        try:
            self.update_idletasks()
            w, h = self.winfo_reqwidth(), self.winfo_reqheight()
            x = app.winfo_rootx() + max(0, app.winfo_width() - w - 16)
            y = app.winfo_rooty() + max(0, (app.winfo_height() - h) // 2)
            self.geometry("+%d+%d" % (max(0, x), max(0, y)))
        except tk.TclError:
            pass

    def close(self):
        if self._job:
            self.after_cancel(self._job)
            self._job = None
        try:
            self.grab_release()
        except tk.TclError:
            pass
        self.destroy()
        if self.changed:
            self.page.refresh()

    # ------------------------------------------------------------ chung
    def clip(self):
        c = self.page.current()
        return c if c is not None and not c.get("gap") else None

    def show(self, key):
        self.tab = key
        for k, b in self.tab_buttons.items():
            b.configure(kind="primary" if k == key else "soft")
        for k, frame in (("hsl", self.hsl_frame), ("curve", self.curve_frame)):
            if k == key:
                frame.pack(fill="both", expand=True)
            else:
                frame.pack_forget()
        self.load()

    def load(self):
        self.load_band()
        self.load_channel()

    def _write(self, hsl=None, curve=None):
        """Ghi vao clip (lan dau thi luu moc Hoan tac) roi ve lai khung xem."""
        c = self.clip()
        if c is None:
            return
        new = dict(c)
        C.store(new, hsl=hsl, curve=curve)
        if new == c:
            return
        if not self.changed:
            self.page.checkpoint()
            self.changed = True
            c = self.clip()
            if c is None:
                return
        for key in C.KEYS:
            if key in new:
                c[key] = new[key]
            else:
                c.pop(key, None)
        if not self._job:
            self._job = self.after(30, self._redraw)

    def _redraw(self):
        self._job = None
        self.page.draw()

    def commit(self):
        """Tha chuot: cap nhat bang thuoc tinh, timeline va tu luu."""
        if self.changed:
            self.page.refresh()

    def reset_all(self):
        self._write(hsl={}, curve={})
        self.load()
        self.commit()

    # ------------------------------------------------------------ HSL
    def _build_hsl(self):
        f = self.hsl_frame = tk.Frame(self.body, bg=T.BG)
        row = tk.Frame(f, bg=T.BG)
        row.pack(pady=(6, 10))
        self.swatches = {}
        for key, name, _hue, color in C.BANDS:
            cv = tk.Canvas(row, width=30, height=30, bg=T.BG, highlightthickness=0, cursor="hand2")
            cv.pack(side="left", padx=2)
            cv.create_oval(5, 5, 25, 25, fill=color, outline="")
            cv.bind("<Button-1>", lambda e, k=key: self.pick_band(k))
            self.swatches[key] = cv
        self.band_name = tk.Label(f, text="", bg=T.BG, fg=T.TEXT, font=T.FONTB, anchor="w")
        self.band_name.pack(fill="x", padx=4, pady=(0, 6))
        for var, label in zip(self.vars, ("Sắc độ", "Bão hòa", "Độ sáng")):
            edit_slider.GlossSlider(f, var, -100, 100, step=1, fmt="%d", zero=0, default=0, live=lambda v: self.band_changed(),
                                    done=self.band_done, width=SIDE + 20, label=label).pack(fill="x", padx=4, pady=4)
        T.Btn(f, "Đặt lại màu này", self.reset_band, kind="soft", padx=12, pady=5, font=T.FONTS).pack(anchor="w", padx=4, pady=(10, 0))

    def pick_band(self, key):
        self.band = key
        self.load_band()

    def load_band(self):
        c = self.clip()
        values = (C.clean_hsl(c.get("hsl")) or {}) if c is not None else {}
        now = values.get(self.band, [0, 0, 0])
        self._loading = True
        for var, v in zip(self.vars, now):
            var.set("%g" % v)
        self._loading = False
        for key, cv in self.swatches.items():
            cv.delete("ring")
            if key == self.band:
                cv.create_oval(1, 1, 29, 29, outline=T.TEXT, width=2, tags="ring")
            elif key in values:
                cv.create_oval(2, 2, 28, 28, outline=T.MUTED, dash=(2, 2), tags="ring")
        self.band_name.configure(text=dict((b[0], b[1]) for b in C.BANDS)[self.band])

    def band_changed(self):
        c = self.clip()
        if c is None or self._loading:
            return
        values = dict(C.clean_hsl(c.get("hsl")) or {})
        try:
            values[self.band] = [float(v.get() or 0) for v in self.vars]
        except ValueError:
            return
        self._write(hsl=values)

    def band_done(self):
        self.band_changed()
        self.load_band()
        self.commit()

    def reset_band(self):
        for var in self.vars:
            var.set("0")
        self.band_done()

    # ------------------------------------------------------------ duong cong
    def _build_curve(self):
        f = self.curve_frame = tk.Frame(self.body, bg=T.BG)
        row = tk.Frame(f, bg=T.BG)
        row.pack(pady=(4, 6))
        self.channel_labels = {}
        for key, name, color in C.CHANNELS:
            lb = tk.Label(row, text=name, bg=T.PANEL2, fg=color, font=T.FONTB, padx=12, pady=3, cursor="hand2", highlightthickness=2,
                          highlightbackground=T.BG)
            lb.pack(side="left", padx=3)
            lb.bind("<Button-1>", lambda e, k=key: self.pick_channel(k))
            self.channel_labels[key] = lb
        self.canvas = tk.Canvas(f, width=SIDE + 16, height=SIDE + 16, bg=T.INPUT, highlightthickness=0, cursor="crosshair")
        self.canvas.pack()
        self.canvas.bind("<Button-1>", self.press)
        self.canvas.bind("<B1-Motion>", self.move)
        self.canvas.bind("<ButtonRelease-1>", self.release)
        self.canvas.bind("<Double-Button-1>", self.delete_point)
        self.canvas.bind("<Button-3>", self.delete_point)
        tk.Label(f, text="Bấm để thêm điểm, kéo để uốn, bấm đúp hoặc chuột phải để xóa điểm.", bg=T.BG, fg=T.MUTED, font=T.FONTS,
                 wraplength=SIDE + 20, justify="left").pack(pady=(6, 0))

    def pick_channel(self, key):
        self.channel = key
        self.load_channel()

    def load_channel(self):
        c = self.clip()
        curves = (C.clean_curve(c.get("curve")) or {}) if c is not None else {}
        self.points = [list(p) for p in curves.get(self.channel, C.IDENTITY)]
        for key, lb in self.channel_labels.items():
            lb.configure(highlightbackground=T.ACCENT if key == self.channel else T.BG)
        self.paint()

    @staticmethod
    def to_screen(x, y):
        return 8 + x * SIDE, 8 + (1 - y) * SIDE

    @staticmethod
    def to_value(sx, sy):
        return min(1.0, max(0.0, (sx - 8) / SIDE)), min(1.0, max(0.0, 1 - (sy - 8) / SIDE))

    def paint(self):
        import numpy as np
        cv = self.canvas
        cv.delete("all")
        for i in range(5):
            a = 8 + i * SIDE / 4
            cv.create_line(a, 8, a, 8 + SIDE, fill=T.BORDER)
            cv.create_line(8, a, 8 + SIDE, a, fill=T.BORDER)
        cv.create_line(8, 8 + SIDE, 8 + SIDE, 8, fill=T.DIM, dash=(3, 3))
        color = dict((k, col) for k, _n, col in C.CHANNELS)[self.channel]
        xs = np.linspace(0, 1, 129)
        ys = C.curve_values(self.points, xs)
        flat = []
        for x, y in zip(xs.tolist(), ys.tolist()):
            flat.extend(self.to_screen(x, y))
        cv.create_line(*flat, fill=color, width=2)
        for x, y in self.points:
            sx, sy = self.to_screen(x, y)
            cv.create_oval(sx - 6, sy - 6, sx + 6, sy + 6, fill=color, outline=T.BG, width=2)

    def nearest(self, e):
        best, found = 12.0, None
        for i, (x, y) in enumerate(self.points):
            sx, sy = self.to_screen(x, y)
            d = ((sx - e.x) ** 2 + (sy - e.y) ** 2) ** .5
            if d < best:
                best, found = d, i
        return found

    def press(self, e):
        i = self.nearest(e)
        if i is None and len(self.points) < C.MAX_POINTS:
            x, y = self.to_value(e.x, e.y)
            if all(abs(x - p[0]) > 0.02 for p in self.points):
                self.points.append([x, y])
                self.points.sort()
                i = self.points.index([x, y])
        self.drag_point = i
        if i is not None:
            self.move(e)

    def move(self, e):
        i = self.drag_point
        if i is None:
            return
        x, y = self.to_value(e.x, e.y)
        if i == 0:
            x = 0.0
        elif i == len(self.points) - 1:
            x = 1.0
        else:
            x = min(self.points[i + 1][0] - 0.01, max(self.points[i - 1][0] + 0.01, x))
        self.points[i] = [x, y]
        self.paint()
        self.save_points()

    def release(self, e):
        if self.drag_point is not None:
            self.drag_point = None
            self.commit()

    def delete_point(self, e):
        i = self.nearest(e)
        if i is None or i == 0 or i == len(self.points) - 1:
            return
        del self.points[i]
        self.drag_point = None
        self.paint()
        self.save_points()
        self.commit()

    def save_points(self):
        c = self.clip()
        if c is None:
            return
        curves = dict(C.clean_curve(c.get("curve")) or {})
        curves[self.channel] = self.points
        self._write(curve=curves)
