# -*- coding: utf-8 -*-
"""Thanh keo nho, bo tron, bong cho bang thuoc tinh tab Edit (thay o go so): ong thuy tinh manh + nut truot nho bong, so hien ben phai.
`shapes()` la ham THUAN (khong can Tk) tra ve danh sach hinh de ve + de kiem tra; `GlossSlider` la o ve bang tk.Canvas.

Cach dung: GlossSlider(parent, var, lo, hi, step=1, fmt="%d", zero=None, default=0, live=f(value), done=f())
  var      tk.StringVar (chinh la o nhap cua bang thuoc tinh nen apply() van doc duoc gia tri) hoac tk.DoubleVar
  zero     gia tri «giua» cua thanh hai chieu (-100..100): phan to mau ve tu giua toi nut. None = to tu dau thanh
  default  gia tri khi bam dup chuot (dat lai)
  live     goi MOI LAN nguoi dung keo doi gia tri (khong goi khi chuong trinh tu dat gia tri)
  done     goi mot lan khi tha chuot / dat lai"""
import tkinter as tk

import theme as T

H = 22                         # chieu cao o (px)
TRACK = 3.5                    # nua be day ong
KNOB_W, KNOB_H = 5.0, 8.5      # nua rong / nua cao nut truot
VALUE_W = 40                   # be rong cot so ben phai
PAD = 8


def fraction(v, lo, hi):
    return 0.0 if hi <= lo else min(1.0, max(0.0, (float(v) - lo) / (hi - lo)))


def value_at(x, w, lo, hi, step):
    """Gia tri (lam tron theo `step`) ung voi toa do x tren o rong w."""
    x0, x1 = PAD, max(PAD + 1, w - VALUE_W - PAD)
    f = min(1.0, max(0.0, (x - x0) / (x1 - x0)))
    v = lo + f * (hi - lo)
    if step:
        v = round(round(v / step) * step, 6)
    return min(hi, max(lo, v))


def format_value(v, fmt):
    return fmt(v) if callable(fmt) else fmt % v


def shapes(w, h, v, lo, hi, bg, zero=None, hover=False, drag=False, colors=T.SEEK_COLORS, off=False):
    """Hinh cua thanh keo, tinh thuan: [('rrect', x1, y1, x2, y2, r, fill) | ('oval', x1, y1, x2, y2, fill) | ('rect', x1, y1, x2, y2, fill)].
    Ong tron nho (long toi, bong sang tren), phan da keo chuyen mau, nut truot bo tron co vet sang. `zero` (hai chieu): to tu `zero` den nut."""
    f = fraction(v, lo, hi)
    x0, x1 = float(PAD), float(max(PAD + 1, w - VALUE_W - PAD))
    cy = h / 2.0
    kx = x0 + f * (x1 - x0)
    trough = T.mix(bg, "#000000", .38)
    edge = T.mix(bg, "#ffffff", .10)
    out = [("rrect", x0 - 1, cy - TRACK - 1, x1 + 1, cy + TRACK + 1, TRACK + 1, edge),
           ("rrect", x0, cy - TRACK, x1, cy + TRACK, TRACK, trough),
           ("rrect", x0 + 1, cy - TRACK + 1, x1 - 1, cy - .5, TRACK - 1, T.mix(trough, "#000000", .35))]
    c1, c2 = colors
    if off:
        c1 = c2 = T.mix(bg, "#ffffff", .25)
    g = lambda x: T.mix(c1, c2, min(1.0, max(0.0, (x - x0) / max(1.0, x1 - x0))))
    zx = x0 + fraction(zero, lo, hi) * (x1 - x0) if zero is not None else x0
    a, b = (min(zx, kx), max(zx, kx))
    if b - a > 1.5:
        r = TRACK
        out.append(("rrect", a, cy - TRACK, b, cy + TRACK, r, g((a + b) / 2)))
        step = max(2.0, (b - a) / 40.0)
        x = a
        while x < b:                                                       # day ong: bong toi duoi, vet sang tren (qua tung lat mau)
            x2 = min(b, x + step + 1)
            col = g(x)
            out.append(("rect", x, cy + TRACK - 1.3, x2, cy + TRACK - .3, T.mix(col, "#000000", .28)))
            out.append(("rect", x, cy - TRACK + 1.1, x2, cy - .6, T.mix(col, "#ffffff", .36)))
            x += step
    if zero is not None:                                                   # vach «0» nho o giua cua thanh hai chieu
        out.append(("rect", zx - .5, cy - TRACK - 1.5, zx + .5, cy + TRACK + 1.5, T.mix(bg, "#ffffff", .35)))
    accent = g(kx)
    kh = KNOB_H + (1 if (hover or drag) else 0)
    kw = KNOB_W + (.5 if (hover or drag) else 0)
    out.append(("rrect", kx - kw - 1.5, cy - kh + 1.5, kx + kw + 1.5, cy + kh + 3.0, kw + 1, T.mix(bg, "#000000", .30)))        # bong do
    out.append(("rrect", kx - kw - .8, cy - kh + .8, kx + kw + .8, cy + kh + 1.8, kw + .5, T.mix(bg, "#000000", .50)))
    body = T.mix(accent, "#ffffff", .52 if drag else .38)
    out.append(("rrect", kx - kw, cy - kh, kx + kw, cy + kh, kw, body))
    out.append(("rrect", kx - kw + 1, cy - kh + 1, kx + kw - 1, cy + kh - 1, max(1.0, kw - 1), T.mix(body, accent, .30)))
    out.append(("rrect", kx - kw + 1.6, cy - kh + 1.4, kx + kw - 1.6, cy - 1.0, max(1.0, kw - 1.6), T.mix(body, "#ffffff", .70)))    # vet bong tren nut
    return out


class GlossSlider(tk.Canvas):
    def __init__(self, parent, var, lo, hi, step=1, fmt="%d", zero=None, default=0, live=None, done=None, width=150):
        super().__init__(parent, width=width, height=H, bg=T._parent_bg(parent), highlightthickness=0, bd=0, cursor="hand2")
        self.var, self.lo, self.hi, self.step, self.fmt, self.zero, self.default = var, float(lo), float(hi), step, fmt, zero, default
        self.live, self.done = live, done
        self._drag = self._hover = self._off = False
        self._fresh = False
        self.bind("<Button-1>", self._press)
        self.bind("<B1-Motion>", self._move)
        self.bind("<ButtonRelease-1>", self._release)
        self.bind("<Double-Button-1>", self._reset)
        self.bind("<Enter>", lambda e: self._state(hover=True))
        self.bind("<Leave>", lambda e: self._state(hover=False))
        self.bind("<Configure>", lambda e: self._draw())
        var.trace_add("write", lambda *a: self._draw())
        self._draw()

    def value(self):
        try:
            v = float(str(self.var.get()).replace(",", "."))
        except (TypeError, ValueError, tk.TclError):
            v = self.default_value() if self.default is not None else self.lo
        return min(self.hi, max(self.lo, v))

    def default_value(self):
        d = self.default() if callable(self.default) else self.default
        return self.lo if d is None else float(d)

    def disable(self, off=True):
        self._off = bool(off)
        self.configure(cursor="arrow" if off else "hand2")
        self._draw()

    def _state(self, hover=None, drag=None):
        if hover is not None:
            self._hover = hover
        if drag is not None:
            self._drag = drag
        self._draw()

    def _set(self, v):
        """Nguoi dung doi gia tri: ghi vao bien (chuoi gon: «25», «1.5») roi bao `live`."""
        v = min(self.hi, max(self.lo, v))
        if abs(v - self.value()) < 1e-9 and not self._fresh:
            return
        self._fresh = False
        self.var.set(("%g" % round(v, 4)) if isinstance(self.var, tk.StringVar) else v)
        if self.live:
            self.live(v)

    def _wid(self):
        return max(self.winfo_width(), int(self["width"]))

    def _press(self, e):
        if self._off:
            return
        self._state(drag=True)
        self._fresh = True
        self._set(value_at(e.x, self._wid(), self.lo, self.hi, self.step))

    def _move(self, e):
        if self._drag and not self._off:
            self._set(value_at(e.x, self._wid(), self.lo, self.hi, self.step))

    def _release(self, e):
        was = self._drag
        self._state(drag=False)
        if was and self.done:
            self.done()

    def _reset(self, e=None):
        if self._off or self.default is None:
            return
        self._fresh = True
        self._set(self.default_value())
        if self.done:
            self.done()

    def _draw(self):
        try:
            self.delete("all")
            w = self._wid()
            v = self.value()
            bg = T._parent_bg(self.master)
            for s in shapes(w, H, v, self.lo, self.hi, bg, self.zero, self._hover, self._drag, off=self._off):
                if s[0] == "rrect":
                    T.rrect(self, s[1], s[2], s[3], s[4], s[5], fill=s[6], outline="")
                elif s[0] == "rect":
                    self.create_rectangle(s[1], s[2], s[3], s[4], fill=s[5], outline="")
                else:
                    self.create_oval(s[1], s[2], s[3], s[4], fill=s[5], outline="")
            self.create_text(w - 2, H / 2, text=format_value(v, self.fmt), anchor="e", fill=T.MUTED if self._off else T.TEXT, font=(T.osx.UI, 9, "bold"))
        except tk.TclError:
            pass
