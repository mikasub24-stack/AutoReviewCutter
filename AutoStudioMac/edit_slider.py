# -*- coding: utf-8 -*-
"""Thanh keo cua bang thuoc tinh tab Edit (kieu CapCut / CatCut): ong manh + nut truot vach trang nho, o so co hai mui ten tang / giam
(bam vao so de go). Co `label=` thi nhan nam ben trai, o so ben phai cung mot dong, thanh keo trai het be ngang o dong duoi.
`shapes()` la ham THUAN (khong can Tk) tra ve danh sach hinh de ve + de kiem tra; `GlossSlider` la o ve bang tk.Canvas.

Cach dung: GlossSlider(parent, var, lo, hi, step=1, fmt="%d", zero=None, default=0, live=f(value), done=f())
  var      tk.StringVar (chinh la o nhap cua bang thuoc tinh nen apply() van doc duoc gia tri) hoac tk.DoubleVar
  zero     gia tri «giua» cua thanh hai chieu (-100..100): phan to mau ve tu giua toi nut. None = to tu dau thanh
  default  gia tri khi bam dup chuot (dat lai)
  live     goi MOI LAN nguoi dung keo doi gia tri (khong goi khi chuong trinh tu dat gia tri)
  done     goi mot lan khi tha chuot / dat lai / go xong so"""
import re
import tkinter as tk

import theme as T

H = 22                         # chieu cao o (px)
H_LABEL = 40                   # chieu cao khi co dong nhan o tren
TRACK = 1.3                    # nua be day ong (mong, phang nhu CatCut)
VALUE_W = 62                   # be rong o so ben phai (so + hai mui ten)
STEP_W = 15                    # phan mui ten tang / giam trong o so
PAD = 8
KNOB_W, KNOB_H = 4, 13         # nut truot: vach trang dung


def fraction(v, lo, hi):
    return 0.0 if hi <= lo else min(1.0, max(0.0, (float(v) - lo) / (hi - lo)))


def value_at(x, w, lo, hi, step, value_w=VALUE_W):
    """Gia tri (lam tron theo `step`) ung voi toa do x tren o rong w."""
    x0, x1 = PAD, max(PAD + 1, w - value_w - PAD)
    f = min(1.0, max(0.0, (x - x0) / (x1 - x0)))
    v = lo + f * (hi - lo)
    if step:
        v = round(round(v / step) * step, 6)
    return min(hi, max(lo, v))


def format_value(v, fmt):
    return fmt(v) if callable(fmt) else fmt % v


def _number(text):
    m = re.search(r"[-+]?\d+(?:[.,]\d+)?", str(text))
    return float(m.group(0).replace(",", ".")) if m else None


def parse_value(text, fmt, lo, hi):
    """So nguoi dung go vao o so -> gia tri that (cung don vi voi `var`), da kep trong lo..hi; None neu khong phai so.
    O so hien theo `fmt` (vd am luong 1.5 hien «150%») nen go theo dung don vi dang hien."""
    num = _number(text)
    if num is None:
        return None
    ref = hi or lo
    shown = _number(format_value(ref, fmt))
    if ref and shown:
        num *= ref / shown
    return min(hi, max(lo, num))


def shapes(w, h, v, lo, hi, bg, zero=None, hover=False, drag=False, colors=(T.EDIT["ACCENT"], T.EDIT["ACCENT"]), off=False, value_w=VALUE_W):
    """Hinh cua thanh keo kieu CapCut, tinh thuan: [('rrect', x1, y1, x2, y2, r, fill) | ('rect', x1, y1, x2, y2, fill)].
    Ong phang mong, phan da keo to mau, nut trang dung o vi tri gia tri. `zero` (hai chieu): to tu `zero` den gia tri."""
    f = fraction(v, lo, hi)
    x0, x1 = float(PAD), float(max(PAD + 1, w - value_w - PAD))
    cy = h / 2.0
    th = TRACK + (.8 if (hover or drag) else 0.)
    kx = x0 + f * (x1 - x0)
    trough = T.mix(bg, "#ffffff", .14)
    out = [("rrect", x0, cy - th, x1, cy + th, th, trough)]
    c1, c2 = colors
    if off:
        c1 = c2 = T.mix(bg, "#ffffff", .30)
    zx = x0 + fraction(zero, lo, hi) * (x1 - x0) if zero is not None else x0
    a, b = (min(zx, kx), max(zx, kx))
    if b - a > .5:
        out.append(("rrect", a, cy - th, b, cy + th, th, T.mix(c1, c2, .35) if not drag else T.mix(T.mix(c1, c2, .35), "#ffffff", .2)))
    if zero is not None:                                                   # vach «0» nho o giua cua thanh hai chieu
        out.append(("rect", zx - .5, cy - th - 2, zx + .5, cy + th + 2, T.mix(bg, "#ffffff", .45)))
    kw, kh = KNOB_W + (2 if (hover or drag) else 0), KNOB_H + (2 if (hover or drag) else 0)
    knob = T.mix(bg, "#ffffff", .45) if off else "#f4f6fb"
    out.append(("rrect", kx - kw / 2.0, cy - kh / 2.0, kx + kw / 2.0, cy + kh / 2.0, kw / 2.0, knob))
    return out


class GlossSlider(tk.Canvas):
    """label="..." : nhan + o so o dong tren, thanh keo o dong duoi. box_only=True : chi o so co mui ten (khong co thanh keo)."""

    def __init__(self, parent, var, lo, hi, step=1, fmt="%d", zero=None, default=0, live=None, done=None, width=150, label="", box_only=False):
        self.label, self.box_only = label, bool(box_only)
        if box_only:
            width = VALUE_W
        super().__init__(parent, width=width, height=H_LABEL if label else H, bg=T._parent_bg(parent), highlightthickness=0, bd=0, cursor="hand2")
        self.var, self.lo, self.hi, self.step, self.fmt, self.zero, self.default = var, float(lo), float(hi), step, fmt, zero, default
        self.live, self.done = live, done
        self._drag = self._hover = self._off = False
        self._fresh = False
        self.entry = None                      # o go so (chi co khi dang go)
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

    def _on_box(self, x, y=0):
        if self.box_only:
            return True
        return x >= self._wid() - VALUE_W and (not self.label or y <= H)

    def nudge(self, direction):
        """Mui ten trong o so: tang / giam mot nac roi ap ngay."""
        step = self.step or (self.hi - self.lo) / 100.0
        before = self.value()
        self._set(round((before + direction * step) / step) * step)
        if abs(self.value() - before) > 1e-9 and self.done:
            self.done()

    def edit_value(self):
        """Mo o go so ngay tren o gia tri; Enter / bam ra cho khac = ap, Esc = bo."""
        if self._off or self.entry is not None:
            return
        shown = _number(format_value(self.value(), self.fmt))
        ent = self.entry = tk.Entry(self, justify="center", bd=0, relief="flat", bg=T.INPUT, fg=T.TEXT, insertbackground=T.TEXT,
                                    highlightthickness=1, highlightbackground=T.ACCENT, highlightcolor=T.ACCENT, font=(T.osx.UI, 9))
        ent.insert(0, "%g" % shown if shown is not None else "")
        ent.select_range(0, "end")
        ent.place(x=self._wid() - VALUE_W + 2, y=1, width=VALUE_W - STEP_W - 3, height=H - 2)
        for ev in ("<Return>", "<KP_Enter>", "<FocusOut>"):
            ent.bind(ev, lambda e: self.close_edit(True) or "break")
        ent.bind("<Escape>", lambda e: self.close_edit(False) or "break")
        ent.focus_set()

    def close_edit(self, commit):
        ent, self.entry = self.entry, None
        if ent is None:
            return
        try:
            text = ent.get()
            ent.destroy()
        except tk.TclError:
            return
        v = parse_value(text, self.fmt, self.lo, self.hi) if commit else None
        if v is None or abs(v - self.value()) < 1e-9:
            return
        self._set(v)
        if self.done:
            self.done()

    def _press(self, e):
        if self._off:
            return
        y = getattr(e, "y", 0)
        if self._on_box(e.x, y):
            if e.x >= self._wid() - STEP_W - 1:
                self.close_edit(True)
                self.nudge(1 if y < H / 2 else -1)
            else:
                self.edit_value()
            return "break"
        self.close_edit(True)
        self._state(drag=True)
        self._fresh = True
        self._set(value_at(e.x, self._wid(), self.lo, self.hi, self.step, self.value_width()))

    def _move(self, e):
        if self._drag and not self._off:
            self._set(value_at(e.x, self._wid(), self.lo, self.hi, self.step, self.value_width()))

    def _release(self, e):
        was = self._drag
        self._state(drag=False)
        if was and self.done:
            self.done()

    def _reset(self, e=None):
        if self._off or self.default is None or (e is not None and self._on_box(e.x, getattr(e, "y", 0))):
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
            ink = T.MUTED if self._off else T.TEXT
            if not self.box_only:
                top = H_LABEL - H if self.label else 0
                wide = 0 if self.label else VALUE_W
                for s in shapes(w, H, v, self.lo, self.hi, bg, self.zero, self._hover, self._drag, off=self._off, value_w=wide):
                    if s[0] == "rrect":
                        T.rrect(self, s[1], s[2] + top, s[3], s[4] + top, s[5], fill=s[6], outline="")
                    elif s[0] == "rect":
                        self.create_rectangle(s[1], s[2] + top, s[3], s[4] + top, fill=s[5], outline="")
                if self.label:
                    self.create_text(1, H / 2, text=self.label, anchor="w", fill=T.MUTED, font=(T.osx.UI, 9))
            x0 = w - VALUE_W + 2
            T.rrect(self, x0, 1, w - 1, H - 1, 5, fill=T.mix(bg, "#ffffff", .07), outline="")
            self.create_text((x0 + w - STEP_W) / 2.0, H / 2, text=format_value(v, self.fmt), anchor="center", fill=ink, font=(T.osx.UI, 9))
            cx, dim = w - STEP_W / 2.0 - 1, T.mix(bg, "#ffffff", .55)
            for cy, d in ((H / 2 - 4, -1), (H / 2 + 4, 1)):
                self.create_line(cx - 3, cy - 1.5 * d, cx, cy + 1.5 * d, cx + 3, cy - 1.5 * d, fill=dim, width=1.3)
        except tk.TclError:
            pass

    def value_width(self):
        """Be rong phan o so chiem ben phai thanh keo (0 khi o so nam o dong nhan)."""
        return 0 if self.label else VALUE_W
