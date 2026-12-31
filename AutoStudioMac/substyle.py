# -*- coding: utf-8 -*-
"""Giao dien KIEU CHU PHU DE: danh sach kieu ("Aa"), cua so sua kieu (mau chu / vien / nen bo goc / bong, co xem truoc), cua so chon VI TRI phu de + VUNG CHE SUB CU.
Chi la giao dien: du lieu la dict thuan (xem looks.py), ghi vao project o textfx.py. Ban xem truoc chi gan dung (phong that do CapCut ve)."""
import copy, math
import osx
import tkinter as tk
from tkinter import ttk, colorchooser, messagebox
import tkinter.font as tkfont

import looks as L
from theme import (BG, PANEL, PANEL2, INPUT, BORDER, BORDER_HI, TEXT, MUTED, DIM, ACCENT, GREEN, ORANGE, RED, FONT, FONTB, FONTS,
                   Btn, Switch, Seg, Slider, mix, rrect, label, entry, dark_titlebar)

SAMPLE = "Phụ đề mẫu của bạn"
TILE_W, TILE_H, TILE_BACK = 112, 78, "#586079"
BACKDROPS = {"dark": "#1a1e2b", "scene": "#66655f", "light": "#dfe3ee"}
QUICK = ["#FFFFFF", "#000000", "#FFD400", "#FF3B3B", "#2D7BFF", "#2ECC71"]


# ------------------------------------------------------------------ ve 1 dong chu theo kieu (dung chung: o "Aa", xem truoc, chon vi tri)
def draw_look(cv, look, text, cx, cy, px, backdrop, tag="lk"):
    """Ve `text` tam (cx, cy), cao chu ~px pixel, theo kieu `look` len canvas `cv` (nen `backdrop` de tron do trong suot). -> (x1, y1, x2, y2) vung chiem."""
    k = L.norm_look(look)
    px = max(6, int(px))
    style = [n for n, on in (("bold", k["bold"]), ("italic", k["italic"]), ("underline", k["underline"])) if on]
    spec = (osx.UI, -px) + ((" ".join(style),) if style else ())
    f = tkfont.Font(root=cv, family=osx.UI, size=-px, weight="bold" if k["bold"] else "normal", slant="italic" if k["italic"] else "roman", underline=k["underline"])
    tw, th = f.measure(text), f.metrics("linespace")
    box = (cx - tw / 2.0, cy - th / 2.0, cx + tw / 2.0, cy + th / 2.0)

    def col(c, a):
        return mix(backdrop, c, max(0.0, min(1.0, a / 100.0)))

    def put(dx, dy, color):
        cv.create_text(cx + dx, cy + dy, text=text, font=spec, fill=color, tags=tag)

    g = k["bg"]
    if g["on"]:
        ax, ay = px * (0.15 + g["padx"] / 40.0), px * (0.05 + g["pady"] / 60.0)
        x1, y1, x2, y2 = cx - tw / 2.0 - ax, cy - th / 2.0 - ay, cx + tw / 2.0 + ax, cy + th / 2.0 + ay
        rrect(cv, x1, y1, x2, y2, (g["radius"] / 100.0) * (y2 - y1) / 2.0, fill=col(g["color"], g["alpha"]), outline="", tags=tag)
        box = (x1, y1, x2, y2)
    s = k["shadow"]
    if s["on"]:
        dist, a = px * s["distance"] / 40.0, math.radians(s["angle"])
        sx, sy = math.cos(a) * dist, -math.sin(a) * dist
        bl = px * s["blur"] / 100.0 * 0.25
        if bl >= 0.8:
            for i in range(10):
                t = 2 * math.pi * i / 10
                put(sx + math.cos(t) * bl, sy + math.sin(t) * bl, col(s["color"], s["alpha"] * 0.30))
        put(sx, sy, col(s["color"], s["alpha"]))
    b = k["border"]
    if b["on"] and b["width"] > 0:
        w = max(0.8, px * b["width"] / 100.0 * 0.12)
        for r in ((w * 0.5, w) if w > 2 else (w,)):
            for i in range(16):
                t = 2 * math.pi * i / 16
                put(math.cos(t) * r, math.sin(t) * r, col(b["color"], b["alpha"]))
    put(0, 0, col(k["color"], k["alpha"]))
    return box


def _bg(w):
    try:
        return w.cget("bg")
    except Exception:
        return BG


def _grab(win):
    """Hop thoai chan cua so chinh (neu he thong chua hien kip thi thu lai)."""
    try:
        win.grab_set()
    except tk.TclError:
        win.after(80, lambda: _grab(win) if win.winfo_exists() else None)


def _dialog(parent, title, w, h):
    win = tk.Toplevel(parent)
    win.withdraw()
    win.title(title)
    win.configure(bg=BG)
    win.transient(parent.winfo_toplevel())
    top = parent.winfo_toplevel()
    sw, sh = win.winfo_screenwidth(), win.winfo_screenheight()
    w, h = min(w, sw - 40), min(h, sh - 80)
    x = max(0, min(sw - w, top.winfo_rootx() + max(0, (top.winfo_width() - w) // 2)))
    y = max(0, min(sh - h - 40, top.winfo_rooty() + 40))
    win.geometry("%dx%d+%d+%d" % (w, h, x, y))
    win.resizable(False, False)
    win.bind("<Escape>", lambda e: win.destroy())
    return win


def _show(win):
    win.deiconify()
    dark_titlebar(win)
    win.focus_set()
    win.after(30, lambda: _grab(win))


def fnum(s, default, lo, hi):
    try:
        v = float(str(s).replace(",", ".").strip())
    except (TypeError, ValueError):
        v = default
    return max(lo, min(hi, v))


# ------------------------------------------------------------------ o chon mau: o mau (bam de mo bang mau) + o go ma # + vai mau nhanh
class ColorPick(tk.Frame):
    def __init__(self, parent, var, title="Chọn màu"):
        bg = _bg(parent)
        super().__init__(parent, bg=bg)
        self.var, self.title, self._last = var, title, "#000000"
        self.sw = tk.Canvas(self, width=34, height=24, bg=bg, highlightthickness=0, cursor="hand2")
        self.sw.pack(side="left")
        self.sw.bind("<Button-1>", lambda e: self.choose())
        self.ent = entry(self, var, 8)
        self.ent.pack(side="left", padx=6, ipady=2)
        self.ent.bind("<FocusOut>", lambda e: self.normalize())
        self.ent.bind("<Return>", lambda e: self.normalize())
        self.pal = tk.Canvas(self, width=len(QUICK) * 17 + 2, height=24, bg=bg, highlightthickness=0, cursor="hand2")
        self.pal.pack(side="left")
        for i, c in enumerate(QUICK):
            self.pal.create_rectangle(2 + i * 17, 4, 2 + i * 17 + 14, 20, fill=c, outline=BORDER_HI, tags=("q%d" % i,))
            self.pal.tag_bind("q%d" % i, "<Button-1>", lambda e, c=c: self.var.set(c))
        var.trace_add("write", lambda *a: self.paint())
        self.paint()

    def _valid(self, v):
        return isinstance(v, str) and len(v) == 7 and v[0] == "#" and all(ch in "0123456789abcdefABCDEF" for ch in v[1:])

    def paint(self):
        try:
            v = self.var.get().strip()
            ok = self._valid(v)
            if ok:
                self._last = v.upper()
            self.sw.delete("all")
            rrect(self.sw, 1, 1, 33, 23, 6, fill=self._last, outline=BORDER_HI)
            self.ent.configure(foreground=TEXT if ok else RED)
        except tk.TclError:
            pass

    def normalize(self):
        v = self.var.get().strip()
        if v and not v.startswith("#"):
            v = "#" + v
        if len(v) == 4 and self._valid("#" + v[1] * 2 + v[2] * 2 + v[3] * 2):
            v = "#" + v[1] * 2 + v[2] * 2 + v[3] * 2
        self.var.set(v.upper() if self._valid(v) else self._last)

    def choose(self):
        try:
            c = colorchooser.askcolor(color=self._last, parent=self.winfo_toplevel(), title=self.title)
        except tk.TclError:
            return
        if c and c[1]:
            self.var.set(c[1].upper())


# ------------------------------------------------------------------ cua so SUA KIEU
class LookEditor(tk.Toplevel):
    """Sua 1 kieu: mau chu, dam/nghieng/gach chan, vien, nen bo goc, bong. Xem truoc ngay tren 3 nen. on_ok(look_dict) khi bam Luu."""

    def __init__(self, parent, look, on_ok, title="Sửa kiểu chữ"):
        super().__init__(parent)
        self.withdraw()
        self.title(title)
        self.configure(bg=BG)
        self.transient(parent.winfo_toplevel())
        self.resizable(False, False)
        self.on_ok = on_ok
        k = self.k0 = L.norm_look(look)
        S, D, B = tk.StringVar, tk.DoubleVar, tk.BooleanVar
        self.name = S(value=k["name"])
        self.color, self.alpha = S(value=k["color"]), D(value=k["alpha"])
        self.bold, self.italic, self.underline = B(value=k["bold"]), B(value=k["italic"]), B(value=k["underline"])
        b, g, s = k["border"], k["bg"], k["shadow"]
        self.b_on, self.b_color, self.b_width, self.b_alpha = B(value=b["on"]), S(value=b["color"]), D(value=b["width"]), D(value=b["alpha"])
        self.g_on, self.g_color, self.g_alpha = B(value=g["on"]), S(value=g["color"]), D(value=g["alpha"])
        self.g_radius, self.g_padx, self.g_pady = D(value=g["radius"]), D(value=g["padx"]), D(value=g["pady"])
        self.s_on, self.s_color, self.s_alpha = B(value=s["on"]), S(value=s["color"]), D(value=s["alpha"])
        self.s_dist, self.s_angle, self.s_blur = D(value=s["distance"]), D(value=s["angle"]), D(value=s["blur"])
        self.back = S(value="scene")
        self._pend = None

        top = tk.Frame(self, bg=BG)
        top.pack(fill="x", padx=18, pady=(14, 6))
        label(top, "Tên kiểu", MUTED).pack(side="left")
        entry(top, self.name, 26).pack(side="left", padx=8, ipady=3)
        Seg(top, [("dark", "Nền tối"), ("scene", "Cảnh phim"), ("light", "Nền sáng")], self.back).pack(side="right")
        label(top, "Xem trước trên", MUTED).pack(side="right", padx=(0, 8))
        self.pv = tk.Canvas(self, width=900, height=118, bg=BG, highlightthickness=1, highlightbackground=BORDER)
        self.pv.pack(padx=18, fill="x")
        self.pv.bind("<Configure>", lambda e: self._sched())

        cols = tk.Frame(self, bg=BG)
        cols.pack(fill="x", padx=18, pady=(10, 0))
        c1, c2, c3 = (tk.Frame(cols, bg=BG) for _ in range(3))
        c1.pack(side="left", fill="y", anchor="n")
        c2.pack(side="left", fill="y", anchor="n", padx=10)
        c3.pack(side="left", fill="y", anchor="n")

        p = self.panel(c1, "Chữ")
        ColorPick(self.row(p, "Màu chữ"), self.color, "Màu chữ").pack(side="left")
        self.slide(p, "Độ đặc", self.alpha, 0, 100, 5, "%.0f%%")
        r = tk.Frame(p, bg=PANEL)
        r.pack(fill="x", pady=(8, 0))
        Switch(r, "Đậm", self.bold).pack(side="left")
        Switch(r, "Nghiêng", self.italic).pack(side="left", padx=14)
        Switch(r, "Gạch chân", self.underline).pack(side="left")
        p = self.panel(c1, "Viền chữ", top=8)
        Switch(p, "Bật viền", self.b_on).pack(anchor="w")
        ColorPick(self.row(p, "Màu viền"), self.b_color, "Màu viền").pack(side="left")
        self.slide(p, "Độ dày", self.b_width, 0, 100, 1, "%.0f")
        self.slide(p, "Độ đặc", self.b_alpha, 0, 100, 5, "%.0f%%")

        p = self.panel(c2, "Nền chữ (khung bo tròn)")
        Switch(p, "Bật nền", self.g_on).pack(anchor="w")
        ColorPick(self.row(p, "Màu nền"), self.g_color, "Màu nền").pack(side="left")
        self.slide(p, "Độ đặc", self.g_alpha, 0, 100, 5, "%.0f%%")
        self.slide(p, "Bo góc", self.g_radius, 0, 100, 5, "%.0f%%")
        self.slide(p, "Rộng thêm", self.g_padx, 0, 100, 1, "%.0f")
        self.slide(p, "Cao thêm", self.g_pady, 0, 100, 1, "%.0f")
        label(p, "Bo góc 100% = hình viên thuốc.", DIM, FONTS).pack(anchor="w", pady=(6, 0))

        p = self.panel(c3, "Bóng đổ")
        Switch(p, "Bật bóng", self.s_on).pack(anchor="w")
        ColorPick(self.row(p, "Màu bóng"), self.s_color, "Màu bóng").pack(side="left")
        self.slide(p, "Độ đặc", self.s_alpha, 0, 100, 5, "%.0f%%")
        self.slide(p, "Khoảng cách", self.s_dist, 0, 100, 1, "%.0f")
        self.slide(p, "Góc", self.s_angle, -180, 180, 5, "%.0f°")
        self.slide(p, "Độ nhòe", self.s_blur, 0, 100, 1, "%.0f")

        bt = tk.Frame(self, bg=BG)
        bt.pack(fill="x", padx=18, pady=(14, 14))
        label(bt, "Xem trước chỉ gần đúng — phông và nét cuối cùng do CapCut vẽ. Sau khi chèn vẫn chỉnh tiếp được trong CapCut.", DIM, FONTS).pack(side="left")
        Btn(bt, "Lưu kiểu", self.save, kind="primary", padx=24, pady=7).pack(side="right")
        Btn(bt, "Hủy", self.destroy, kind="soft", padx=18, pady=7).pack(side="right", padx=8)

        for v in (self.name, self.color, self.alpha, self.bold, self.italic, self.underline, self.b_on, self.b_color, self.b_width, self.b_alpha, self.g_on, self.g_color, self.g_alpha,
                  self.g_radius, self.g_padx, self.g_pady, self.s_on, self.s_color, self.s_alpha, self.s_dist, self.s_angle, self.s_blur, self.back):
            v.trace_add("write", self._sched)
        self.update_idletasks()
        w, h = self.winfo_reqwidth(), self.winfo_reqheight()
        top = parent.winfo_toplevel()
        sw, sh = self.winfo_screenwidth(), self.winfo_screenheight()
        self.geometry("+%d+%d" % (max(0, min(sw - w, top.winfo_rootx() + max(0, (top.winfo_width() - w) // 2))), max(0, min(sh - h - 50, top.winfo_rooty() + 30))))
        self.bind("<Escape>", lambda e: self.destroy())
        self.redraw()
        _show(self)

    # --- khung dung
    def panel(self, parent, title, top=0):
        f = tk.Frame(parent, bg=PANEL, highlightbackground=BORDER, highlightthickness=1)
        f.pack(fill="x", pady=(top, 0))
        tk.Label(f, text=title, bg=PANEL, fg=TEXT, font=FONTB).pack(anchor="w", padx=12, pady=(8, 0))
        inner = tk.Frame(f, bg=PANEL)
        inner.pack(fill="x", padx=12, pady=(4, 10))
        return inner

    def row(self, parent, text):
        r = tk.Frame(parent, bg=PANEL)
        r.pack(fill="x", pady=(6, 0))
        label(r, text, MUTED, FONTS, width=11, anchor="w").pack(side="left")
        return r

    def slide(self, parent, text, var, lo, hi, step, fmt):
        r = self.row(parent, text)
        Slider(r, var, lo, hi, step, width=190, fmt=fmt).pack(side="left")

    # --- ve / lay ket qua
    def _sched(self, *a):
        if self._pend is None:
            self._pend = self.after_idle(self.redraw)

    def get_look(self):
        def d(v):
            try:
                return float(v.get())
            except (tk.TclError, ValueError):
                return 0.0
        return L.norm_look(dict(
            id=self.k0["id"], name=(self.name.get().strip() or "Kiểu mới"), color=self.color.get().strip(), alpha=d(self.alpha),
            bold=bool(self.bold.get()), italic=bool(self.italic.get()), underline=bool(self.underline.get()),
            border=dict(on=bool(self.b_on.get()), color=self.b_color.get().strip(), width=d(self.b_width), alpha=d(self.b_alpha)),
            bg=dict(on=bool(self.g_on.get()), color=self.g_color.get().strip(), alpha=d(self.g_alpha), radius=d(self.g_radius), padx=d(self.g_padx), pady=d(self.g_pady)),
            shadow=dict(on=bool(self.s_on.get()), color=self.s_color.get().strip(), alpha=d(self.s_alpha), distance=d(self.s_dist), angle=d(self.s_angle), blur=d(self.s_blur))))

    def redraw(self):
        self._pend = None
        try:
            if not self.winfo_exists():
                return
            cv, kind = self.pv, self.back.get()
            cv.delete("all")
            W, H = max(200, cv.winfo_width()), int(cv["height"])
            if kind == "scene":                                     # nen cho giong canh phim: dai mau chuyen dan
                for i in range(30):
                    cv.create_rectangle(i * W / 30.0, 0, (i + 1) * W / 30.0 + 1, H, fill=mix("#3d5a73", "#8c6a52", i / 29.0), outline="")
            else:
                cv.create_rectangle(0, 0, W, H, fill=BACKDROPS[kind], outline="")
            draw_look(cv, self.get_look(), SAMPLE, W / 2.0, H / 2.0, 40, BACKDROPS[kind])
        except tk.TclError:
            self._pend = None

    def save(self):
        look = self.get_look()
        self.destroy()
        self.on_ok(look)


# ------------------------------------------------------------------ DANH SACH KIEU ("Aa")
class StyleTiles(tk.Frame):
    """Luoi cac o "Aa" (moi o ve dung kieu). Bam chon, bam doi de sua. `looks` la list dung chung voi cai dat (sua tai cho); `var` giu id kieu dang chon."""

    def __init__(self, parent, looks, var, on_change=None):
        bg = _bg(parent)
        super().__init__(parent, bg=bg)
        self.looks, self.var, self.on_change, self.bg = looks, var, on_change, bg
        self.tiles, self._cols = {}, 0
        self.grid_f = tk.Frame(self, bg=bg)
        self.grid_f.pack(fill="x")
        bar = tk.Frame(self, bg=bg)
        bar.pack(fill="x", pady=(2, 0))
        Btn(bar, "＋ Thêm kiểu", self.add, kind="primary", pady=4, padx=12, font=FONTS).pack(side="left")
        Btn(bar, "✎ Sửa", self.edit, kind="soft", pady=4, padx=12, font=FONTS).pack(side="left", padx=6)
        Btn(bar, "⧉ Nhân đôi", self.duplicate, kind="soft", pady=4, padx=12, font=FONTS).pack(side="left")
        Btn(bar, "🗑 Xóa", self.delete, kind="danger", pady=4, padx=12, font=FONTS).pack(side="left", padx=6)
        Btn(bar, "↺ Về kiểu có sẵn", self.reset, kind="ghost", pady=4, padx=12, font=FONTS).pack(side="right")
        self.hint = label(bar, "", MUTED, FONTS)
        self.hint.pack(side="left", padx=12)
        self.grid_f.bind("<Configure>", self._reflow)
        self._tr = var.trace_add("write", lambda *a: self.repaint())
        self.rebuild()

    # --- du lieu
    def index_of(self, kid):
        return next((i for i, k in enumerate(self.looks) if k["id"] == kid), -1)

    def selected(self):
        i = self.index_of(self.var.get())
        return self.looks[i] if i >= 0 else self.looks[0]

    def _changed(self):
        if self.on_change:
            try:
                self.on_change()
            except Exception:
                pass

    # --- ve
    def rebuild(self):
        for t in self.tiles.values():
            t.destroy()
        self.tiles = {}
        if self.index_of(self.var.get()) < 0 and self.looks:
            self.var.set(self.looks[0]["id"])
        for k in self.looks:
            cv = tk.Canvas(self.grid_f, width=TILE_W, height=TILE_H, bg=self.bg, highlightthickness=0, cursor="hand2")
            cv.bind("<Button-1>", lambda e, i=k["id"]: self.var.set(i))
            cv.bind("<Double-Button-1>", lambda e, i=k["id"]: (self.var.set(i), self.edit()))
            self.tiles[k["id"]] = cv
        self._cols = 0
        self._place()
        self.repaint()

    def repaint(self):
        sel = self.var.get()
        for k in self.looks:
            cv = self.tiles.get(k["id"])
            if cv is None:
                continue
            try:
                cv.delete("all")
                on = k["id"] == sel
                rrect(cv, 1, 1, TILE_W - 1, TILE_H - 1, 10, fill=ACCENT if on else BORDER, outline="")
                rrect(cv, 3, 3, TILE_W - 3, TILE_H - 3, 8, fill=PANEL2, outline="")
                rrect(cv, 6, 6, TILE_W - 6, 52, 6, fill=TILE_BACK, outline="")
                draw_look(cv, k, "Aa", TILE_W / 2.0, 29, 27, TILE_BACK)
                nm = k["name"] if len(k["name"]) <= 17 else k["name"][:16] + "…"
                cv.create_text(TILE_W / 2.0, 65, text=nm, fill=TEXT if on else MUTED, font=(osx.UI, 8, "bold") if on else (osx.UI, 8))
            except tk.TclError:
                pass
        try:
            self.hint.configure(text="Đang dùng: %s" % self.selected()["name"])
        except tk.TclError:
            pass

    def _place(self, width=None):
        w = width or self.grid_f.winfo_width()
        cols = max(1, (w if w > 1 else 760) // (TILE_W + 10))
        if cols == self._cols:
            return
        self._cols = cols
        for i, k in enumerate(self.looks):
            cv = self.tiles.get(k["id"])
            if cv is not None:
                cv.grid(row=i // cols, column=i % cols, padx=(0, 10), pady=(0, 10), sticky="w")

    def _reflow(self, e):
        self._place(e.width)

    # --- thao tac
    def add(self):
        base = copy.deepcopy(self.selected())
        base["name"], base["id"] = "Kiểu mới", ""

        def ok(k):
            k["id"] = L.new_id()
            self.looks.append(k)
            self.rebuild()
            self.var.set(k["id"])
            self._changed()
        LookEditor(self, base, ok, "Thêm kiểu chữ")

    def edit(self):
        cur = self.selected()

        def ok(k):
            i = self.index_of(cur["id"])
            if i >= 0:
                k["id"] = cur["id"]
                self.looks[i] = k
                self.rebuild()
                self._changed()
        LookEditor(self, copy.deepcopy(cur), ok, "Sửa kiểu chữ")

    def duplicate(self):
        cur = self.selected()
        k = copy.deepcopy(cur)
        k["id"], k["name"] = L.new_id(), (cur["name"] + " (bản sao)")[:40]
        self.looks.insert(self.index_of(cur["id"]) + 1, k)
        self.rebuild()
        self.var.set(k["id"])
        self._changed()

    def delete(self):
        if len(self.looks) <= 1:
            messagebox.showinfo("Kiểu chữ", "Cần giữ lại ít nhất 1 kiểu.", parent=self.winfo_toplevel())
            return
        cur = self.selected()
        if not messagebox.askyesno("Xóa kiểu", "Xóa kiểu “%s”?" % cur["name"], parent=self.winfo_toplevel()):
            return
        i = self.index_of(cur["id"])
        del self.looks[i]
        self.rebuild()
        self.var.set(self.looks[min(i, len(self.looks) - 1)]["id"])
        self._changed()

    def reset(self):
        if not messagebox.askyesno("Về kiểu có sẵn", "Đặt lại danh sách về %d kiểu có sẵn?\nCác kiểu bạn đã sửa / thêm sẽ mất." % len(L.PRESETS), parent=self.winfo_toplevel()):
            return
        self.looks[:] = L.default_looks()
        self.var.set(self.looks[0]["id"])
        self.rebuild()
        self._changed()


# ------------------------------------------------------------------ cua so CHON VI TRI phu de + vung che sub cu
ASPECTS = [("9:16 dọc (1080×1920)", (1080, 1920)), ("16:9 ngang (1920×1080)", (1920, 1080)), ("1:1 vuông (1080×1080)", (1080, 1080)), ("4:5 (1080×1350)", (1080, 1350))]


class PositionDialog(tk.Toplevel):
    """Keo chu phu de (va khung che sub cu) tren khung hinh mau. Nhap theo PIXEL nhu bang "Vi tri" cua CapCut: (0, 0) la giua khung, X sang phai duong, Y xuong duoi AM.
    Ben trong luu -1..1 (nua khung) nen dung cho moi kich thuoc khung. on_ok(pos, cover) khi bam Xong.
    wh = (rong, cao) khung dung de doi ra pixel (canvas project dang chon, hoac mac dinh); from_project = wh lay tu project that."""

    PW, PH = 520, 470

    def __init__(self, parent, pos, cover, look, font_size, wh, on_ok, sample=SAMPLE, from_project=False):
        super().__init__(parent)
        self.withdraw()
        self.title("Chọn vị trí phụ đề & vùng che sub cũ")
        self.configure(bg=BG)
        self.transient(parent.winfo_toplevel())
        self.resizable(False, False)
        self.on_ok, self.look, self.fsize, self.sample = on_ok, L.norm_look(look), float(font_size or 5), sample
        p, c = L.norm_pos(pos), L.norm_cover(cover)
        self.tx, self.ty = p["x"], p["y"]
        self.cx, self.cy, self.cw, self.ch = c["x"], c["y"], c["w"], c["h"]
        self.con = tk.BooleanVar(value=c["mode"] != "off")                      # tick "Che sub cu"
        t = c["mode"] if c["mode"] != "off" else (cover.get("type") if isinstance(cover, dict) else None)       # cover["type"] = kieu nho khi dang tat
        self.ctype = tk.StringVar(value="blur")                                 # chi con Blur (da bo thanh nen den)
        self.ccolor, self.calpha = tk.StringVar(value=c["color"]), tk.DoubleVar(value=c["alpha"])
        wh = wh if (wh and wh[0] > 0 and wh[1] > 0) else (1080, 1920)
        self.opts = [(("Khung của project (%d×%d)" if from_project else "Khung mặc định (%d×%d)") % tuple(wh), tuple(wh))] + ASPECTS
        self.aspect = tk.StringVar(value=self.opts[0][0])
        self.ent = {k: tk.StringVar() for k in ("tx", "ty", "cx", "cy", "cw", "ch")}
        self._busy, self._drag, self._frame = False, None, (0, 0, 1, 1)

        body = tk.Frame(self, bg=BG)
        body.pack(padx=18, pady=(14, 0))
        left = tk.Frame(body, bg=BG)
        left.pack(side="left", anchor="n")
        self.cv = tk.Canvas(left, width=self.PW, height=self.PH, bg=INPUT, highlightthickness=1, highlightbackground=BORDER, cursor="fleur")
        self.cv.pack()
        label(left, "Kéo chữ để đặt vị trí · kéo khung che (nếu bật) và 4 góc để chỉnh vùng · bấm vào chỗ trống để đưa chữ về đó.", DIM, FONTS, wraplength=self.PW, justify="left").pack(anchor="w", pady=(6, 0))
        right = tk.Frame(body, bg=BG)
        right.pack(side="left", anchor="n", padx=(16, 0))
        w = 320

        box = self.group(right, "Khung hình xem trước")
        cb = ttk.Combobox(box, textvariable=self.aspect, values=[n for n, _ in self.opts], state="readonly", width=30)
        cb.pack(anchor="w")
        cb.bind("<<ComboboxSelected>>", lambda e: (self.to_entries(), self.redraw()))

        box = self.group(right, "Chữ phụ đề — vị trí (px, như CapCut)")
        r = tk.Frame(box, bg=PANEL)
        r.pack(fill="x")
        self.num(r, "X", "tx")
        self.num(r, "Y", "ty")
        label(r, "px", MUTED, FONTS).pack(side="left")
        r = tk.Frame(box, bg=PANEL)
        r.pack(fill="x", pady=(8, 0))
        for t, y in (("Trên", 0.8), ("Giữa", 0.0), ("Dưới", -0.8)):
            Btn(r, t, lambda y=y: self.set_text(self.tx, y), kind="soft", pady=3, padx=12, font=FONTS).pack(side="left", padx=(0, 6))
        Btn(r, "Giữa ngang", lambda: self.set_text(0.0, self.ty), kind="soft", pady=3, padx=12, font=FONTS).pack(side="left")
        self.lbl_dim = label(box, "", DIM, FONTS, wraplength=w - 20, justify="left")
        self.lbl_dim.pack(anchor="w", pady=(6, 0))

        box = self.group(right, "Che sub cũ (chữ cứng trong video)")
        r = tk.Frame(box, bg=PANEL)
        r.pack(fill="x")
        Switch(r, "Bật che sub cũ", self.con).pack(side="left")
        r = tk.Frame(box, bg=PANEL)
        r.pack(fill="x", pady=(8, 0))
        self.num(r, "X", "cx")
        self.num(r, "Y", "cy")
        label(r, "px (tâm vùng)", MUTED, FONTS).pack(side="left")
        r = tk.Frame(box, bg=PANEL)
        r.pack(fill="x", pady=(6, 0))
        self.num(r, "Rộng", "cw")
        self.num(r, "Cao", "ch")
        label(r, "px", MUTED, FONTS).pack(side="left")
        Btn(box, "Che cả hàng chữ phụ đề", self.fit_cover, kind="soft", pady=4, padx=12, font=FONTS).pack(anchor="w", pady=(8, 0))
        label(box, "Blur mặc định là clip hiệu ứng trên TRACK HIỆU ỨNG của CapCut (nút «✨ Hiệu ứng mờ…» ngoài màn hình chính): mờ cả khung hình, chỉnh vùng / độ mờ ngay trong CapCut — khi đó vị trí và kích thước ở trên KHÔNG dùng. Chọn kiểu «clip video + mặt nạ» thì vùng này mới có tác dụng.", DIM, FONTS, wraplength=w - 20, justify="left").pack(anchor="w", pady=(6, 0))

        bt = tk.Frame(self, bg=BG)
        bt.pack(fill="x", padx=18, pady=(12, 14))
        Btn(bt, "Xong", self.save, kind="primary", padx=26, pady=7).pack(side="right")
        Btn(bt, "Hủy", self.destroy, kind="soft", padx=18, pady=7).pack(side="right", padx=8)

        self.cv.bind("<ButtonPress-1>", self.press)
        self.cv.bind("<B1-Motion>", self.move)
        self.cv.bind("<ButtonRelease-1>", lambda e: setattr(self, "_drag", None))
        for k, v in self.ent.items():
            v.trace_add("write", lambda *a, k=k: self.from_entry(k))
        for v in (self.con, self.ctype, self.ccolor, self.calpha):
            v.trace_add("write", lambda *a: self.redraw())
        self.to_entries()
        self.update_idletasks()
        W, H = self.winfo_reqwidth(), self.winfo_reqheight()
        top = parent.winfo_toplevel()
        sw, sh = self.winfo_screenwidth(), self.winfo_screenheight()
        self.geometry("+%d+%d" % (max(0, min(sw - W, top.winfo_rootx() + max(0, (top.winfo_width() - W) // 2))), max(0, min(sh - H - 50, top.winfo_rooty() + 20))))
        self.bind("<Escape>", lambda e: self.destroy())
        self.redraw()
        _show(self)

    # --- khung dung
    def group(self, parent, title):
        f = tk.Frame(parent, bg=PANEL, highlightbackground=BORDER, highlightthickness=1)
        f.pack(fill="x", pady=(0, 8))
        tk.Label(f, text=title, bg=PANEL, fg=TEXT, font=FONTB).pack(anchor="w", padx=12, pady=(8, 0))
        inner = tk.Frame(f, bg=PANEL)
        inner.pack(fill="x", padx=12, pady=(4, 10))
        return inner

    def num(self, parent, text, key):
        label(parent, text, MUTED, FONTS).pack(side="left", padx=(0, 4))
        entry(parent, self.ent[key], 7).pack(side="left", padx=(0, 12), ipady=2)

    # --- toa do <-> khung hinh
    def mode(self):
        return "blur" if self.con.get() else "off"

    def dims(self):
        """(rong, cao) pixel cua khung dang chon de doi qua lai pixel <-> -1..1."""
        d = dict(self.opts)
        return d.get(self.aspect.get(), self.opts[0][1])

    def frame_rect(self):
        dw, dh = self.dims()
        asp = dw / float(dh)
        mw, mh = self.PW - 40, self.PH - 40
        fw, fh = (mw, mw / asp) if mw / asp <= mh else (mh * asp, mh)
        x1, y1 = (self.PW - fw) / 2.0, (self.PH - fh) / 2.0
        return x1, y1, x1 + fw, y1 + fh

    def to_px(self, x, y):
        x1, y1, x2, y2 = self._frame
        return x1 + (x + 1) / 2.0 * (x2 - x1), y1 + (1 - y) / 2.0 * (y2 - y1)

    def from_px(self, px, py):
        x1, y1, x2, y2 = self._frame
        return max(-1.0, min(1.0, (px - x1) / (x2 - x1) * 2 - 1)), max(-1.0, min(1.0, 1 - (py - y1) / (y2 - y1) * 2))

    def cover_px(self):
        x1, y1, x2, y2 = self._frame
        fw, fh = x2 - x1, y2 - y1
        mx, my = self.to_px(self.cx, self.cy)
        return mx - self.cw * fw / 2.0, my - self.ch * fh / 2.0, mx + self.cw * fw / 2.0, my + self.ch * fh / 2.0

    # --- o so <-> trang thai
    def to_entries(self):
        W, H = self.dims()
        self._busy = True
        try:
            for k, v, half in (("tx", self.tx, W / 2.0), ("ty", self.ty, H / 2.0), ("cx", self.cx, W / 2.0), ("cy", self.cy, H / 2.0)):
                self.ent[k].set("%d" % round(v * half))
            self.ent["cw"].set("%d" % round(self.cw * W))
            self.ent["ch"].set("%d" % round(self.ch * H))
            self.lbl_dim.configure(text="Khung %d×%d px. (0, 0) = giữa khung · X dương sang phải · Y ÂM là xuống dưới (vd Y -%d ≈ sát đáy)." % (W, H, int(H * 0.47)))
        finally:
            self._busy = False

    def from_entry(self, key):
        if self._busy:
            return
        s = self.ent[key].get().strip()
        if s in ("", "-", ".", "-."):
            return
        W, H = self.dims()
        if key in ("tx", "cx"):
            v = fnum(s, getattr(self, key) * W / 2.0, -W / 2.0, W / 2.0) / (W / 2.0)
        elif key in ("ty", "cy"):
            v = fnum(s, getattr(self, key) * H / 2.0, -H / 2.0, H / 2.0) / (H / 2.0)
        elif key == "cw":
            v = fnum(s, self.cw * W, W * 0.05, W) / W
        else:
            v = fnum(s, self.ch * H, H * 0.02, H) / H
        setattr(self, key, v)
        self.redraw()

    def set_text(self, x, y):
        self.tx, self.ty = x, y
        self.to_entries()
        self.redraw()

    def fit_cover(self):
        self.cx, self.cy, self.cw, self.ch = 0.0, self.ty, 1.0, 0.14
        if not self.con.get():
            self.con.set(True)
        self.to_entries()
        self.redraw()

    # --- ve
    def redraw(self):
        try:
            cv = self.cv
            cv.delete("all")
            self._frame = self.frame_rect()
            x1, y1, x2, y2 = self._frame
            for i in range(24):                                    # khung hinh gia lap: dai mau
                cv.create_rectangle(x1, y1 + i * (y2 - y1) / 24.0, x2, y1 + (i + 1) * (y2 - y1) / 24.0 + 1, fill=mix("#3d5a73", "#8c6a52", i / 23.0), outline="")
            cv.create_line((x1 + x2) / 2, y1, (x1 + x2) / 2, y2, fill=mix("#66655f", "#ffffff", 0.25), dash=(2, 4))
            cv.create_line(x1, (y1 + y2) / 2, x2, (y1 + y2) / 2, fill=mix("#66655f", "#ffffff", 0.25), dash=(2, 4))
            cv.create_rectangle(x1, y1, x2, y2, outline=BORDER_HI)
            mode = self.mode()
            if mode != "off":
                a, b, c, d = self.cover_px()
                a, b, c, d = max(x1, a), max(y1, b), min(x2, c), min(y2, d)
                cv.create_rectangle(a, b, c, d, fill="#aab4cc", stipple="gray50", outline="")
                cv.create_text((a + c) / 2, (b + d) / 2, text="BLUR", fill="#ffffff", font=(osx.UI, 9, "bold"))
                cv.create_rectangle(a, b, c, d, outline=ORANGE, dash=(4, 3), width=2)
                for hx, hy in ((a, b), (c, b), (a, d), (c, d)):
                    cv.create_rectangle(hx - 5, hy - 5, hx + 5, hy + 5, fill=ORANGE, outline=BG)
            fw = x2 - x1
            px = max(8, self.fsize * fw / 90.0)                     # co chu CapCut ~ rong khung / 90 moi don vi (gan dung)
            mx, my = self.to_px(self.tx, self.ty)
            bb = draw_look(cv, self.look, self.sample, mx, my, px, "#66655f")
            self._tbox = bb
            cv.create_rectangle(bb[0] - 4, bb[1] - 3, bb[2] + 4, bb[3] + 3, outline=ACCENT, dash=(3, 3))
            cv.create_oval(mx - 3, my - 3, mx + 3, my + 3, fill=ACCENT, outline="")
        except tk.TclError:
            pass

    # --- chuot
    def press(self, e):
        mode = self.mode()
        if mode != "off":
            a, b, c, d = self.cover_px()
            for name, hx, hy in (("nw", a, b), ("ne", c, b), ("sw", a, d), ("se", c, d)):
                if abs(e.x - hx) <= 8 and abs(e.y - hy) <= 8:
                    self._drag = ("size", name)
                    return
        bb = getattr(self, "_tbox", None)
        if bb and bb[0] - 6 <= e.x <= bb[2] + 6 and bb[1] - 5 <= e.y <= bb[3] + 5:
            self._drag = ("text", e.x - self.to_px(self.tx, self.ty)[0], e.y - self.to_px(self.tx, self.ty)[1])
            return
        if mode != "off":
            a, b, c, d = self.cover_px()
            if a <= e.x <= c and b <= e.y <= d:
                mx, my = self.to_px(self.cx, self.cy)
                self._drag = ("cover", e.x - mx, e.y - my)
                return
        x, y = self.from_px(e.x, e.y)                                # bam cho trong: dua chu ve do
        self._drag = ("text", 0, 0)
        self.set_text(self._snap(x), y)

    @staticmethod
    def _snap(x):
        return 0.0 if abs(x) < 0.04 else x

    def move(self, e):
        d = self._drag
        if not d:
            return
        if d[0] == "text":
            x, y = self.from_px(e.x - d[1], e.y - d[2])
            self.tx, self.ty = self._snap(x), y
        elif d[0] == "cover":
            x, y = self.from_px(e.x - d[1], e.y - d[2])
            self.cx, self.cy = self._snap(x), y
        else:
            a, b, c, dd = self.cover_px()
            fx, fy = {"nw": (c, dd), "ne": (a, dd), "sw": (c, b), "se": (a, b)}[d[1]]          # goc doi dien dung yen
            f1, g1, f2, g2 = self._frame
            ex, ey = max(f1, min(f2, e.x)), max(g1, min(g2, e.y))
            fw, fh = f2 - f1, g2 - g1
            self.cw, self.ch = max(0.05, min(1.0, abs(ex - fx) / fw)), max(0.02, min(1.0, abs(ey - fy) / fh))
            mx, my = (ex + fx) / 2.0, (ey + fy) / 2.0
            self.cx, self.cy = self.from_px(mx, my)
        self.to_entries()
        self.redraw()

    def save(self):
        pos = L.norm_pos(dict(x=self.tx, y=self.ty))
        cover = L.norm_cover(dict(mode=self.mode(), x=self.cx, y=self.cy, w=self.cw, h=self.ch, color=self.ccolor.get().strip(), alpha=self.calpha.get()))
        self.destroy()
        self.on_ok(pos, cover)
