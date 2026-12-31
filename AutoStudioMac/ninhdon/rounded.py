# -*- coding: utf-8 -*-
"""Giao dien bo goc cho tab «Trinh doc van ban»: the, o nhap, o chon, khung van bam, thanh cuon, nut (vien thuoc), thanh chon nguon.
Chi dung trong tab nay (cac tab khac giu nguyen theme.py). Mau lay tu theme nen van theo mau / do bo goc nguoi dung chon o tab Giao dien.
Moi widget boc mot widget Tk that (Entry / Combobox / Text) trong mot Canvas ve hinh chu nhat bo tron, nen phim tat, chon chu, cuon chuot... van la cua Tk."""
import math
import osx
import tkinter as tk
from tkinter import ttk
import theme as T


def corner(r=None, lo=10):
    """Do bo goc co ban: nhin theo cai dat Giao dien nhung khong de vuong het (nguoi dung dat 0 van thay hop ly)."""
    return max(lo, (T.RADIUS if r is None else r))


def pts(x1, y1, x2, y2, r):
    """Cac diem cua hinh chu nhat bo goc that (cung tron), khac smooth-polygon cua theme.rrect (bo yeu o nut nho)."""
    r = max(0.0, min(float(r), (x2 - x1) / 2.0, (y2 - y1) / 2.0))
    if r < 1:
        return [x1, y1, x2, y1, x2, y2, x1, y2]
    n = max(5, int(r // 2) + 2)
    out = []
    for cx, cy, a0 in ((x2 - r, y1 + r, -90), (x2 - r, y2 - r, 0), (x1 + r, y2 - r, 90), (x1 + r, y1 + r, 180)):
        for i in range(n + 1):
            a = math.radians(a0 + 90.0 * i / n)
            out += [cx + r * math.cos(a), cy + r * math.sin(a)]
    return out


def rr(cv, x1, y1, x2, y2, r, **kw):
    kw.setdefault("outline", "")
    return cv.create_polygon(pts(x1, y1, x2, y2, r), **kw)


def framed(cv, w, h, r, fill, border, tag="bg"):
    """Hinh bo goc co vien 1 px: ve hinh vien roi hinh nen nho hon 1 px de ra net vien dep."""
    cv.delete(tag)
    rr(cv, 0, 0, w, h, r, fill=border, tags=tag)
    rr(cv, 1, 1, w - 1, h - 1, max(1, r - 1), fill=fill, tags=tag)
    cv.tag_lower(tag)


def setup_styles(widget):
    """Kieu ttk cho o chon bo goc: o chon khong vien, nen trung mau o, mui ten nho (vien + hieu ung focus do khung ngoai ve)."""
    st = ttk.Style(widget)
    T.flat_combo_layout(st)
    ink, mut, dim = T.FIELD, T.MUTED, T.DIM
    st.configure("R.TCombobox", fieldbackground=ink, background=ink, foreground=T.TEXT, arrowcolor=mut, bordercolor=ink, lightcolor=ink, darkcolor=ink,
                 padding=(10, 6, 4, 6), arrowsize=13, relief="flat", selectbackground=ink, selectforeground=T.TEXT, focuscolor=ink)
    st.map("R.TCombobox", fieldbackground=[("readonly", ink), ("disabled", ink)], foreground=[("readonly", T.TEXT), ("disabled", dim)],
           selectbackground=[("readonly", ink)], selectforeground=[("readonly", T.TEXT)], background=[("active", ink), ("pressed", ink), ("readonly", ink)],
           bordercolor=[("focus", ink), ("active", ink)], lightcolor=[("focus", ink), ("active", ink)], darkcolor=[("focus", ink), ("active", ink)],
           arrowcolor=[("active", T.TEXT), ("pressed", T.TEXT), ("disabled", dim)])


# ------------------------------------------------------------------ nut
class RBtn(T.Btn):
    """Nut bo tron hinh vien thuoc (pill). Giong theme.Btn (cung kind / configure) nhung bo goc that, khong yeu o nut nho."""

    def __init__(self, parent, text, command=None, kind="soft", padx=16, pady=6, font=T.FONTB, minwidth=0, pill=True, radius=12):
        self._pill, self._rad = pill, radius
        super().__init__(parent, text, command, kind, padx, pady, font, radius, minwidth, scale=False)

    def _draw(self):
        self.delete("all")
        w, h = max(self.winfo_width(), int(self["width"])), max(self.winfo_height(), int(self["height"]))
        bg, fg, bd = self._colors()
        r = h / 2.0 if self._pill else self._rad
        rr(self, 0, 0, w, h, r, fill=bd)
        rr(self, 1, 1, w - 1, h - 1, max(1, r - 1), fill=bg)
        self.create_text(w / 2, h / 2 - 1 + (1 if self._down else 0), text=self._text, fill=fg, font=self._font)


class RSeg(tk.Canvas):
    """Thanh chon 1 trong nhieu, dang vien thuoc: nen toi bo tron, nut dang chon sang mau nhan."""

    def __init__(self, parent, options, var, font=T.FONT, padx=18, pady=6):
        super().__init__(parent, bg=T._parent_bg(parent), highlightthickness=0, bd=0)
        self.var, self.btns = var, {}
        items = []
        for val, text in options:
            b = RBtn(self, text, lambda v=val: var.set(v), kind="seg_off", padx=padx, pady=pady, font=font)
            b.configure(bg=T.INPUT)                                 # goc cua nut hoa vao nen thanh, khong lo o vuong
            self.btns[val] = b
            items.append(b)
        gap = 3
        total = 2 * gap + sum(int(b["width"]) for b in items) + gap * (len(items) - 1)
        h = int(items[0]["height"]) + 2 * gap
        self.configure(width=total, height=h)
        framed(self, total, h, h / 2.0, T.INPUT, T.BORDER, "track")
        x = gap
        for b in items:
            self.create_window(x, gap, window=b, anchor="nw")
            x += int(b["width"]) + gap
        var.trace_add("write", lambda *a: self._paint())
        self._paint()

    def _paint(self):
        try:
            for v, b in self.btns.items():
                b.configure(kind="seg_on" if self.var.get() == v else "seg_off")
        except tk.TclError:
            pass


# ------------------------------------------------------------------ the
class RCard(tk.Frame):
    """The bo goc: tieu de co huy hieu so + khung noi dung .body. Tu gian chieu cao theo noi dung (khi an / hien cac phan ben trong)."""

    def __init__(self, parent, number=0, title="", hint="", radius=None, pad=20):
        super().__init__(parent, bg=T.BG)
        self._r, self._pad, self._cw, self._h = corner(radius, 16), pad, 0, 40
        self.cv = tk.Canvas(self, bg=T.BG, highlightthickness=0, bd=0, height=self._h)
        self.cv.pack(fill="x")
        self.inner = tk.Frame(self.cv, bg=T.PANEL)
        self._win = self.cv.create_window(pad, pad - 2, window=self.inner, anchor="nw")
        head = tk.Frame(self.inner, bg=T.PANEL)
        head.pack(fill="x")
        if number:
            chip = tk.Canvas(head, width=26, height=26, bg=T.PANEL, highlightthickness=0, bd=0)
            rr(chip, 0, 0, 26, 26, 9, fill=T.mix(T.PANEL, T.ACCENT, 0.28))
            chip.create_text(13, 13, text=str(number), fill=T.mix(T.ACCENT, "#ffffff", 0.55), font=(osx.UI, 10, "bold"))
            chip.pack(side="left")
        tk.Label(head, text=title, bg=T.PANEL, fg=T.TEXT, font=(osx.UI, 12, "bold")).pack(side="left", padx=(10 if number else 0, 0))
        if hint:
            tk.Label(head, text=hint, bg=T.PANEL, fg=T.MUTED, font=T.FONTS).pack(side="left", padx=12)
        self.body = tk.Frame(self.inner, bg=T.PANEL)
        self.body.pack(fill="x", pady=(12, 0))
        self.cv.bind("<Configure>", self._on_cv)
        self.inner.bind("<Configure>", lambda e: self._fit())

    def _on_cv(self, e):
        self._cw = e.width
        self.cv.itemconfigure(self._win, width=max(40, e.width - 2 * self._pad))
        self._draw()

    def _fit(self):
        h = self.inner.winfo_reqheight() + 2 * self._pad - 4
        if h != self._h:
            self._h = h
            self.cv.configure(height=h)
        self._draw()

    def _draw(self):
        if self._cw > 4:
            framed(self.cv, self._cw, self._h, self._r, T.PANEL, T.BORDER)


def rcard(parent, number, title, hint=""):
    """Thay cho theme.card(): tao the bo goc, xep vao trang, tra ve khung noi dung ben trong."""
    f = RCard(parent, number, title, hint)
    f.pack(fill="x", padx=20, pady=7)
    return f.body


# ------------------------------------------------------------------ o nhap / o chon
class _Field(tk.Canvas):
    """Khung bo tron chua mot widget Tk that; vien doi mau khi re chuot / dang go."""

    def __init__(self, parent, radius=11, padx=3, pady=3):
        super().__init__(parent, bg=T._parent_bg(parent), highlightthickness=0, bd=0)
        self._r, self._px, self._py, self._cw, self._h = radius, padx, pady, 0, 0
        self._focus = self._hover = False
        self._inner = None
        self._win = None
        self._raised, self._fill, self._edge = True, T.FIELD, T.FIELD_BORDER
        tk.Canvas.bind(self, "<Configure>", self._on_cfg)

    def _place(self, widget, fixed_w=None):
        self._inner = widget
        widget.update_idletasks()
        self._h = widget.winfo_reqheight() + 2 * self._py
        self._win = self.create_window(self._px, self._py, window=widget, anchor="nw")
        self.configure(height=self._h)
        if fixed_w:
            self.configure(width=fixed_w + 2 * self._px)
        for w in (self, widget):
            tk.Misc.bind(w, "<Enter>", lambda e: self._set(hover=True), add="+")
            tk.Misc.bind(w, "<Leave>", lambda e: self.after_idle(self._recheck_hover), add="+")
        tk.Misc.bind(widget, "<FocusIn>", lambda e: self._set(focus=True), add="+")
        tk.Misc.bind(widget, "<FocusOut>", lambda e: self._set(focus=False), add="+")

    def _recheck_hover(self):
        """Roi khung ngoai / vao widget con deu gay <Leave>: chi tat vien sang khi con tro THAT SU ra khoi ca khung."""
        try:
            x, y = self.winfo_pointerxy()
            inside = self.winfo_rootx() <= x < self.winfo_rootx() + self.winfo_width() and self.winfo_rooty() <= y < self.winfo_rooty() + self.winfo_height()
        except tk.TclError:
            inside = False
        self._set(hover=inside)

    def _set(self, focus=None, hover=None):
        if focus is not None:
            self._focus = focus
        if hover is not None:
            self._hover = hover
        self._draw()

    def _on_cfg(self, e):
        self._cw = e.width
        if self._win is not None:
            self.itemconfigure(self._win, width=max(10, e.width - 2 * self._px), height=max(10, self._h - 2 * self._py))
        self._draw()

    def _draw(self):
        if self._cw > 4 and self._h > 4:
            border = T.ACCENT if self._focus else (T.mix(self._edge, "#ffffff", .25) if self._hover else self._edge)
            if not self._raised:
                framed(self, self._cw, self._h, self._r, self._fill, border)
                return
            w, h, r = self._cw, self._h, self._r
            self.delete("bg")                                       # o noi: bong toi ben duoi, vien, vach sang mep tren
            rr(self, 0, 2, w, h, r, fill=T.FIELD_SHADOW, tags="bg")
            rr(self, 0, 0, w, h - 2, r, fill=border, tags="bg")
            rr(self, 1, 1, w - 1, h - 3, max(1, r - 1), fill=self._fill, tags="bg")
            self.create_line(r, 1, w - r, 1, fill=T.FIELD_TOP, tags="bg")
            self.tag_lower("bg")


class REntry(_Field):
    """O nhap bo tron. .entry la tk.Entry that (dung .entry.get() / textvariable nhu cu)."""

    def __init__(self, parent, var, width=None, font=T.FONT, show=None, radius=11):
        super().__init__(parent, radius, padx=12, pady=6)
        self.entry = tk.Entry(self, textvariable=var, width=width, bg=T.FIELD, fg=T.TEXT, insertbackground=T.TEXT, relief="flat", bd=0, font=font, insertwidth=2,
                              highlightthickness=0, selectbackground=T.BTN_BLUE, selectforeground="#ffffff", disabledbackground=T.FIELD, disabledforeground=T.DIM)
        if show:
            self.entry.configure(show=show)
        self._place(self.entry, self.entry.winfo_reqwidth() if width else None)
        tk.Canvas.bind(self, "<Button-1>", lambda e: self.entry.focus_set())


class RCombo(_Field):
    """O chon (readonly) bo tron. .combo la ttk.Combobox that; configure(values=...), bind('<<ComboboxSelected>>', ...) duoc chuyen thang vao no."""

    def __init__(self, parent, var, values=(), width=30, radius=11, state="readonly", inset=2):
        super().__init__(parent, radius, padx=inset, pady=inset)
        self.combo = ttk.Combobox(self, textvariable=var, values=list(values), state=state, width=width, style="R.TCombobox")
        self._place(self.combo, self.combo.winfo_reqwidth())
        tk.Canvas.bind(self, "<Button-1>", lambda e: self.combo.focus_set())

    def configure(self, cnf=None, **kw):
        own = {k: kw.pop(k) for k in list(kw) if k in ("bg", "width", "height", "cursor")}
        if cnf:
            kw = dict(cnf, **kw)
        if kw:
            self.combo.configure(**kw)
        if own:
            tk.Canvas.configure(self, **own)

    config = configure

    def bind(self, seq=None, func=None, add=None):
        return self.combo.bind(seq, func, add)

    def get(self):
        return self.combo.get()

    def set(self, v):
        self.combo.set(v)

    def current(self, i=None):
        return self.combo.current(i) if i is not None else self.combo.current()


# ------------------------------------------------------------------ khung van ban + thanh cuon
class RScroll(tk.Canvas):
    """Thanh cuon doc mong: chi hien nut keo bo tron khi noi dung dai hon khung."""

    def __init__(self, parent, command, bg=None, width=10):
        super().__init__(parent, width=width, bg=bg or T.FIELD, highlightthickness=0, bd=0)
        self.cmd, self.lo, self.hi, self._drag, self._hover = command, 0.0, 1.0, None, False
        self.bind("<Configure>", lambda e: self._draw())
        self.bind("<ButtonPress-1>", self._press)
        self.bind("<B1-Motion>", self._move)
        self.bind("<ButtonRelease-1>", lambda e: setattr(self, "_drag", None))
        self.bind("<Enter>", lambda e: self._hov(True))
        self.bind("<Leave>", lambda e: self._hov(False))

    def _hov(self, b):
        self._hover = b
        self._draw()

    def set(self, lo, hi):
        self.lo, self.hi = float(lo), float(hi)
        self._draw()

    def _geom(self):
        h = max(1, self.winfo_height() - 4)
        y0 = 2 + self.lo * h
        y1 = max(y0 + 26, 2 + self.hi * h)
        return y0, min(y1, 2 + h)

    def _draw(self):
        self.delete("all")
        if self.hi - self.lo >= 0.999:
            return
        w = self.winfo_width()
        y0, y1 = self._geom()
        rr(self, 2, y0, w - 2, y1, (w - 4) / 2.0, fill=T.SCROLL_H if (self._hover or self._drag is not None) else T.SCROLL)

    def _press(self, e):
        y0, y1 = self._geom()
        if y0 <= e.y <= y1:
            self._drag = e.y - y0
        else:
            self._drag = None
            self.cmd("scroll", -1 if e.y < y0 else 1, "pages")

    def _move(self, e):
        if self._drag is None:
            return
        h = max(1, self.winfo_height() - 4)
        frac = (e.y - self._drag - 2) / float(h)
        self.cmd("moveto", max(0.0, min(1.0 - (self.hi - self.lo), frac)))


class RText(_Field):
    """Khung van ban nhieu dong bo tron voi thanh cuon mong. .text la tk.Text that."""

    def __init__(self, parent, height=12, font=(osx.UI, 11), radius=14, **kw):
        super().__init__(parent, radius, padx=6, pady=6)
        self._raised, self._fill, self._edge = False, T.INPUT, T.BORDER          # khung van ban lon: nen toi, khong noi
        kw.setdefault("fg", T.TEXT)
        kw.setdefault("wrap", "word")
        self.text = tk.Text(self, height=height, font=font, bg=T.INPUT, insertbackground=T.TEXT, relief="flat", bd=0, highlightthickness=0,
                            selectbackground=T.BTN_BLUE, selectforeground="#ffffff", padx=10, pady=8, **kw)
        self.sb = RScroll(self, self.text.yview)
        self.text.configure(yscrollcommand=self.sb.set)
        self._sbw = 12
        self._place(self.text)
        self._sbwin = self.create_window(0, self._py, window=self.sb, anchor="ne")

    def _on_cfg(self, e):
        self._cw = e.width
        self.itemconfigure(self._win, width=max(10, e.width - 2 * self._px - self._sbw), height=max(10, self._h - 2 * self._py))
        self.coords(self._sbwin, e.width - self._px - 1, self._py + 2)
        self.itemconfigure(self._sbwin, width=self._sbw - 2, height=max(10, self._h - 2 * self._py - 4))
        self._draw()


# ------------------------------------------------------------------ o so co nut tang / giam
def field_radius():
    """Do bo goc cua o nhap / o chon: theo cai dat Giao dien nhung trong khoang 6..12 (o thap, bo qua lon trong khong dep)."""
    return max(6, min(12, T.scaled_radius(8)))


def field_inset(radius):
    """Khoang chua giua khung bo tron va widget ben trong de goc vuong cua widget khong lo ra ngoai duong vien bo goc."""
    return max(2, int(radius * 0.3) + 1)


class _Arrows(tk.Canvas):
    """Hai mui ten nho chong len nhau (▲ ▼). Bam = tang / giam 1 buoc; giu chuot = lap lai."""

    def __init__(self, parent, bump, width=20):
        super().__init__(parent, width=width, height=10, bg=T.FIELD, highlightthickness=0, bd=0, cursor="arrow")
        self._bump, self._hot, self._job, self._aw = bump, 0, None, width
        self.bind("<Configure>", lambda e: self._draw())
        self.bind("<Motion>", lambda e: self._hover(-1 if e.y < self.winfo_height() / 2.0 else 1))
        self.bind("<Leave>", lambda e: self._hover(0))
        self.bind("<ButtonPress-1>", self._press)
        self.bind("<ButtonRelease-1>", self._release)

    def _hover(self, d):
        if d != self._hot:
            self._hot = d
            self._draw()

    def _press(self, e):
        d = -1 if e.y < self.winfo_height() / 2.0 else 1
        self._bump(-d)                                              # mui ten LEN (d=-1) -> tang
        self._cancel()
        self._job = self.after(420, lambda: self._repeat(-d))

    def _repeat(self, s):
        self._bump(s)
        self._job = self.after(70, lambda: self._repeat(s))

    def _cancel(self):
        if self._job is not None:
            try:
                self.after_cancel(self._job)
            except Exception:
                pass
            self._job = None

    def _release(self, e):
        self._cancel()

    def _draw(self):
        self.delete("all")
        w, h = max(self.winfo_width(), self._aw), max(self.winfo_height(), 20)
        cx, my = w / 2.0, h / 2.0
        for d, y0 in ((-1, my - 3.5), (1, my + 3.5)):                 # d=-1: mui ten len, d=1: mui ten xuong
            col = T.TEXT if self._hot == d else T.MUTED
            s = 3.6
            if d < 0:
                self.create_polygon(cx - s, y0 + 1.6, cx + s, y0 + 1.6, cx, y0 - 2.4, fill=col, outline="")
            else:
                self.create_polygon(cx - s, y0 - 1.6, cx + s, y0 - 1.6, cx, y0 + 2.4, fill=col, outline="")
        self.create_line(0, 5, 0, h - 5, fill=T.BORDER)               # vach ngan cach voi o go so


class RStep(_Field):
    """O so bo tron kieu CapCut: go so, hoac bam mui ten ▲▼ (giu = lap) / phim ↑ ↓ de tang giam `step` (gioi han lo..hi).
    .entry la tk.Entry that. Roi o ma go sai thi tra ve so hop le gan nhat."""

    def __init__(self, parent, var, step, lo, hi, fmt="%.1f", width=6, font=T.FONT, radius=None):
        r = field_radius() if radius is None else radius
        ins = field_inset(r)
        super().__init__(parent, r, padx=ins, pady=ins)
        self.var, self.step, self.lo, self.hi, self.fmt = var, step, lo, hi, fmt
        box = tk.Frame(self, bg=T.FIELD)
        self.entry = tk.Entry(box, textvariable=var, width=width, justify="center", bg=T.FIELD, fg=T.TEXT, insertbackground=T.TEXT, relief="flat", bd=0, font=font,
                              insertwidth=2, highlightthickness=0, selectbackground=T.BTN_BLUE, selectforeground="#ffffff", disabledbackground=T.FIELD, disabledforeground=T.DIM)
        self.arrows = _Arrows(box, self.bump)
        self.arrows.pack(side="right", fill="y", padx=(0, 2), pady=1)
        self.entry.pack(side="left", fill="both", expand=True, ipady=3, padx=(6, 0))
        box.update_idletasks()
        self._place(box, box.winfo_reqwidth())
        for w in (self.entry, self.arrows):
            tk.Misc.bind(w, "<Enter>", lambda e: self._set(hover=True), add="+")
            tk.Misc.bind(w, "<Leave>", lambda e: self.after_idle(self._recheck_hover), add="+")
        tk.Misc.bind(self.entry, "<FocusIn>", lambda e: self._set(focus=True), add="+")
        tk.Misc.bind(self.entry, "<FocusOut>", lambda e: (self._set(focus=False), self.normalize()), add="+")
        self.entry.bind("<Return>", lambda e: self.normalize(), add="+")
        self.entry.bind("<Up>", lambda e: (self.bump(1), "break")[1])
        self.entry.bind("<Down>", lambda e: (self.bump(-1), "break")[1])
        tk.Canvas.bind(self, "<Button-1>", lambda e: self.entry.focus_set())
        self.normalize()

    def _num(self):
        try:
            return float(str(self.var.get()).replace(",", ".").strip())
        except ValueError:
            return None

    def normalize(self):
        """So dang go -> so hop le trong khoang, dung dinh dang. Khong doc duoc thi giu so hop le truoc do."""
        v = self._num()
        if v is None:
            v = getattr(self, "_last", self.lo if self.lo <= 0 <= self.hi else self.lo)
        v = max(self.lo, min(self.hi, v))
        self._last = v
        self.var.set(self.fmt % v)

    def bump(self, sign):
        v = self._num()
        if v is None:
            v = getattr(self, "_last", 0.0)
        v = round(max(self.lo, min(self.hi, v + sign * self.step)) / self.step) * self.step
        v = max(self.lo, min(self.hi, v))
        self._last = v
        self.var.set(self.fmt % v)
