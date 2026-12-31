# -*- coding: utf-8 -*-
"""Tab «Giao dien» cua Auto Studio: chon mau nhan, mau nen, bo goc nut, co chu — xem truoc NGAY, bam «Ap dung» thi luu + khoi dong lai chuong trinh.
Cai dat luu o ~/AutoStudioData/theme.json (logic + bang mau nam o theme.py: palette / sanitize / save_settings). Nap qua khung tabs.py (Tool "theme")."""
import tkinter as tk
import osx
import tkinter.font as tkfont
from tkinter import colorchooser, messagebox

import theme as T
from theme import Btn, Slider, VScroll, card, rrect

BG, PANEL, INPUT, BORDER = T.BG, T.PANEL, T.INPUT, T.BORDER
TEXT, MUTED, DIM, GREEN, ORANGE = T.TEXT, T.MUTED, T.DIM, T.GREEN, T.ORANGE
FONT, FONTB, FONTS = T.FONT, T.FONTB, T.FONTS

PREVIEW_W, PREVIEW_H = 620, 250


class Swatches(tk.Canvas):
    """Hang o mau chon nhanh. var (StringVar) giu ma '#rrggbb' dang chon; on_hover(ten) khi re chuot."""

    def __init__(self, parent, options, var, on_hover=None, size=30, gap=10):
        self.options, self.var, self.size, self.gap, self.on_hover = list(options), var, size, gap, on_hover
        super().__init__(parent, width=len(self.options) * (size + gap) + 2, height=size + 10, bg=parent.cget("bg"), highlightthickness=0, bd=0, cursor="hand2")
        self.bind("<Button-1>", self._click)
        self.bind("<Motion>", self._motion)
        self.bind("<Leave>", lambda e: self.on_hover and self.on_hover(""))
        var.trace_add("write", lambda *a: self._draw())
        self._draw()

    def _index(self, x):
        i = int((x - 4 + self.gap / 2.0) // (self.size + self.gap))
        return i if 0 <= i < len(self.options) else None

    def _click(self, e):
        i = self._index(e.x)
        if i is not None:
            self.var.set(self.options[i][1])

    def _motion(self, e):
        i = self._index(e.x)
        if self.on_hover:
            self.on_hover(self.options[i][0] if i is not None else "")

    def _draw(self):
        try:
            self.delete("all")
        except tk.TclError:
            return
        cur = T.norm_hex(self.var.get())
        for i, (name, c) in enumerate(self.options):
            x, y = 4 + i * (self.size + self.gap), 5
            if cur == c:
                rrect(self, x - 3, y - 3, x + self.size + 3, y + self.size + 3, 11, fill=TEXT, outline="")
                rrect(self, x - 1, y - 1, x + self.size + 1, y + self.size + 1, 9, fill=PANEL, outline="")
            rrect(self, x + 1, y + 1, x + self.size - 1, y + self.size - 1, 8, fill=c, outline="")


class Page(tk.Frame):
    def __init__(self, parent, app):
        super().__init__(parent, bg=BG)
        self.app = app
        cur = T.THEME_SETTINGS
        self.v_accent = tk.StringVar(value=cur["accent"])
        self.v_bg = tk.StringVar(value=cur["bg"])
        self.v_radius = tk.DoubleVar(value=cur["radius"])
        self.v_font = tk.DoubleVar(value=round(cur["font"] * 100))
        self.t_accent, self.t_bg = tk.StringVar(value=cur["accent"]), tk.StringVar(value=cur["bg"])      # o go ma mau (chi nhan khi bam Enter / roi o)
        self._building = True
        self.build()
        self._building = False
        for v in (self.v_accent, self.v_bg, self.v_radius, self.v_font):
            v.trace_add("write", lambda *a: self._changed())
        self._changed()

    # ------------------------------------------------------------ giao dien
    def build(self):
        self.vs = VScroll(self)
        self.vs.pack(fill="both", expand=True)
        body = self.vs.body
        head = tk.Frame(body, bg=BG)
        head.pack(fill="x", padx=22, pady=(18, 4))
        tk.Label(head, text="🎨  Giao diện", bg=BG, fg=TEXT, font=(osx.UI, 16, "bold")).pack(anchor="w")
        tk.Label(head, text="Đổi màu nhấn, màu nền, độ bo góc nút và cỡ chữ. Hình xem trước bên dưới đổi ngay khi bạn chọn; bấm «Áp dụng» để lưu "
                            "và khởi động lại Auto Studio với giao diện mới.", bg=BG, fg=MUTED, font=FONTS, wraplength=900, justify="left").pack(anchor="w", pady=(2, 0))

        # ---- xem truoc
        c = card(body, "", "Xem trước")
        self.pv = tk.Canvas(c, width=PREVIEW_W, height=PREVIEW_H, bg=BG, highlightthickness=1, highlightbackground=BORDER)
        self.pv.pack(anchor="w")
        self.lb_note = tk.Label(c, text="", bg=PANEL, fg=ORANGE, font=FONTS, anchor="w", justify="left", wraplength=880)

        # ---- 1. mau nhan
        c = card(body, 1, "Màu nhấn", "nút chính, thanh tiến độ, mục đang chọn")
        self.lb_hint_a = tk.Label(c, text="", bg=PANEL, fg=MUTED, font=FONTS, anchor="w")
        Swatches(c, T.ACCENT_PRESETS, self.v_accent, on_hover=lambda n: self.lb_hint_a.configure(text=n or "")).pack(anchor="w")
        self.lb_hint_a.pack(anchor="w", pady=(2, 6))
        r = tk.Frame(c, bg=PANEL)
        r.pack(fill="x")
        Btn(r, "Chọn màu khác…", lambda: self.pick(self.v_accent, "Chọn màu nhấn"), kind="soft", padx=14).pack(side="left")
        tk.Label(r, text="hoặc gõ mã màu:", bg=PANEL, fg=MUTED, font=FONTS).pack(side="left", padx=(14, 6))
        self.e_accent = T.entry(r, self.t_accent, width=10, font=(osx.MONO, 10))
        self.e_accent.pack(side="left", ipady=3)
        self._hex_entry(self.e_accent, self.t_accent, self.v_accent)

        # ---- 2. mau nen
        c = card(body, 2, "Màu nền", "chỉ nhận nền TỐI (nền sáng sẽ tự làm tối lại cho đọc được chữ)")
        self.lb_hint_b = tk.Label(c, text="", bg=PANEL, fg=MUTED, font=FONTS, anchor="w")
        Swatches(c, T.BG_PRESETS, self.v_bg, on_hover=lambda n: self.lb_hint_b.configure(text=n or "")).pack(anchor="w")
        self.lb_hint_b.pack(anchor="w", pady=(2, 6))
        r = tk.Frame(c, bg=PANEL)
        r.pack(fill="x")
        Btn(r, "Chọn màu khác…", lambda: self.pick(self.v_bg, "Chọn màu nền"), kind="soft", padx=14).pack(side="left")
        tk.Label(r, text="hoặc gõ mã màu:", bg=PANEL, fg=MUTED, font=FONTS).pack(side="left", padx=(14, 6))
        self.e_bg = T.entry(r, self.t_bg, width=10, font=(osx.MONO, 10))
        self.e_bg.pack(side="left", ipady=3)
        self._hex_entry(self.e_bg, self.t_bg, self.v_bg)
        tk.Label(c, text="Các màu khung, viền, nút phụ… tự tính theo màu nền và màu nhấn bạn chọn.", bg=PANEL, fg=MUTED, font=FONTS, anchor="w").pack(fill="x", pady=(8, 0))

        # ---- 3. bo goc + co chu
        c = card(body, 3, "Bo góc & cỡ chữ")
        r = tk.Frame(c, bg=PANEL)
        r.pack(fill="x", pady=(0, 6))
        tk.Label(r, text="Bo góc nút:", bg=PANEL, fg=TEXT, font=FONT, width=14, anchor="w").pack(side="left")
        Slider(r, self.v_radius, T.RADIUS_RANGE[0], T.RADIUS_RANGE[1], 1, width=300, fmt="%.0f px").pack(side="left")
        tk.Label(r, text="0 = vuông góc · 9 = mặc định · 22 = tròn như viên thuốc. Áp dụng cho nút bấm và thanh chọn.", bg=PANEL, fg=MUTED, font=FONTS).pack(side="left", padx=12)
        r = tk.Frame(c, bg=PANEL)
        r.pack(fill="x")
        tk.Label(r, text="Cỡ chữ:", bg=PANEL, fg=TEXT, font=FONT, width=14, anchor="w").pack(side="left")
        Slider(r, self.v_font, T.FONT_RANGE[0] * 100, T.FONT_RANGE[1] * 100, 5, width=300, fmt="%.0f%%").pack(side="left")
        tk.Label(r, text="100% = mặc định. Chữ lớn quá 110% có thể làm vài khung bị chật.", bg=PANEL, fg=MUTED, font=FONTS).pack(side="left", padx=12)

        # ---- hanh dong
        bar = tk.Frame(body, bg=BG)
        bar.pack(fill="x", padx=22, pady=(8, 4))
        self.btn_apply = Btn(bar, "✔  Áp dụng và khởi động lại", self.apply, kind="primary", padx=20, pady=9)
        self.btn_apply.pack(side="left")
        self.btn_reset = Btn(bar, "↺  Về mặc định", self.reset, kind="soft", padx=16, pady=9)
        self.btn_reset.pack(side="left", padx=10)
        self.lb_state = tk.Label(body, text="", bg=BG, fg=MUTED, font=FONTS, anchor="w", justify="left", wraplength=900)
        self.lb_state.pack(fill="x", padx=22, pady=(2, 18))

    def _hex_entry(self, ent, text_var, color_var):
        def commit(e=None):
            c = T.norm_hex(text_var.get())
            if c:
                color_var.set(c)
            else:
                self._note("Mã màu «%s» không hợp lệ — gõ dạng #5f74ff." % text_var.get().strip())
                text_var.set(color_var.get())
        ent.bind("<Return>", commit)
        ent.bind("<FocusOut>", commit)
        color_var.trace_add("write", lambda *a: text_var.set(T.norm_hex(color_var.get()) or text_var.get()))

    # ------------------------------------------------------------ gia tri
    def requested(self):
        """Cai dat nguoi dung dang chon (CHUA kiem — T.sanitize se chinh neu can)."""
        try:
            rad = float(self.v_radius.get())
        except (tk.TclError, ValueError):
            rad = T.DEFAULT_SETTINGS["radius"]
        try:
            fnt = float(self.v_font.get()) / 100.0
        except (tk.TclError, ValueError):
            fnt = 1.0
        return {"accent": T.norm_hex(self.v_accent.get()) or T.DEFAULT_SETTINGS["accent"], "bg": T.norm_hex(self.v_bg.get()) or T.DEFAULT_SETTINGS["bg"], "radius": rad, "font": fnt}

    def pick(self, var, title):
        try:
            _, hx = colorchooser.askcolor(color=T.norm_hex(var.get()) or T.DEFAULT_SETTINGS["accent"], title=title, parent=self.winfo_toplevel())
        except tk.TclError:
            hx = None
        c = T.norm_hex(hx) if hx else None
        if c:
            var.set(c)

    # ------------------------------------------------------------ cap nhat
    def _note(self, text):
        self.lb_note.configure(text=text)
        if text and not self.lb_note.winfo_manager():
            self.lb_note.pack(fill="x", pady=(8, 0))
        elif not text and self.lb_note.winfo_manager():
            self.lb_note.pack_forget()                               # khong co canh bao thi khong chiem cho

    def _changed(self):
        if self._building:
            return
        req = self.requested()
        s = T.sanitize(req)
        notes = []
        if s["bg"] != req["bg"]:
            notes.append("Màu nền bạn chọn quá sáng — sẽ tự làm tối lại (%s) để chữ sáng đọc được." % s["bg"])
        if s["accent"] != req["accent"]:
            notes.append("Màu nhấn quá tối so với nền — sẽ tự làm sáng lên (%s) để vẫn nhìn rõ." % s["accent"])
        self._note("  ".join(notes))
        self.draw_preview(s)
        self._state_text(s)

    def _state_text(self, s):
        cur = T.THEME_SETTINGS
        txt = "Đang dùng: %s." % ("giao diện mặc định" if not T.CUSTOMIZED else "giao diện tùy chỉnh (nhấn %s, nền %s, bo góc %d px, chữ %d%%)" % (cur["accent"], cur["bg"], cur["radius"], round(cur["font"] * 100)))
        if s != cur:
            txt += "  Bạn đã đổi — bấm «Áp dụng và khởi động lại» để dùng."
        self.lb_state.configure(text=txt)

    def draw_preview(self, s=None):
        s = s or T.sanitize(self.requested())
        P = T.palette(s)
        K = T.kinds(P)
        cv = self.pv
        cv.delete("all")
        W, H = PREVIEW_W, PREVIEW_H
        fs = max(7, int(round(10 * s["font"])))
        f_n, f_b = tkfont.Font(family=osx.UI, size=fs), tkfont.Font(family=osx.UI, size=fs, weight="bold")
        rad = s["radius"]
        cv.configure(bg=P["BG"], highlightbackground=P["BORDER"])
        cv.create_rectangle(0, 0, 150, H, fill=P["PANEL"], outline="")
        cv.create_line(150, 0, 150, H, fill=P["BORDER"])
        cv.create_text(16, 24, text="Auto Studio", anchor="w", fill=TEXT, font=(osx.UI, max(8, int(round(12 * s["font"]))), "bold"))
        for i, (txt, act) in enumerate((("Lồng tiếng", False), ("Quét hardsub", False), ("Giao diện", True), ("Bản quyền", False))):
            y = 56 + i * 34
            if act:
                cv.create_rectangle(0, y, 150, y + 30, fill=P["NAV_ACTIVE"], outline="")
                cv.create_rectangle(0, y, 3, y + 30, fill=P["ACCENT"], outline="")
            cv.create_text(16, y + 15, text=txt, anchor="w", fill="#ffffff" if act else TEXT, font=f_b if act else f_n)
        cv.create_rectangle(172, 18, W - 18, H - 18, fill=P["PANEL"], outline=P["BORDER"])
        cv.create_text(190, 40, text="Thẻ chức năng", anchor="w", fill=TEXT, font=f_b)
        cv.create_text(190, 62, text="Chữ phụ mờ hơn một chút để dễ phân biệt.", anchor="w", fill=MUTED, font=f_n)
        # thanh tien do
        rrect(cv, 190, 82, W - 38, 90, 4, fill=P["BAR_TRACK"], outline="")
        rrect(cv, 190, 82, 190 + (W - 38 - 190) * 0.6, 90, 4, fill=P["ACCENT"], outline="")
        # nut
        x = 190
        for text, kind in (("Bắt đầu", "primary"), ("Mở thư mục", "soft"), ("Dừng", "stop")):
            bg, _, _, fg, bd = K[kind]
            w, h = f_b.measure(text) + 32, f_b.metrics("linespace") + 14
            rrect(cv, x, 108, x + w, 108 + h, rad, fill=bd, outline="")
            rrect(cv, x + 1, 109, x + w - 1, 107 + h, max(1, rad - 1), fill=bg, outline="")
            cv.create_text(x + w / 2, 108 + h / 2 - 1, text=text, fill=fg, font=f_b)
            x += w + 12
        # thanh chon (Seg)
        sy = 108 + f_b.metrics("linespace") + 14 + 16
        rrect(cv, 190, sy, 190 + 230, sy + 34, max(2, rad), fill=P["INPUT"], outline="")
        for i, (text, on) in enumerate((("Một", True), ("Hai", False), ("Ba", False))):
            x0 = 194 + i * 74
            if on:
                rrect(cv, x0, sy + 4, x0 + 70, sy + 30, max(1, int(round(rad * 7 / 9.0))), fill=K["seg_on"][0], outline="")
            cv.create_text(x0 + 35, sy + 17, text=text, fill=K["seg_on"][3] if on else MUTED, font=f_n)
        # cong tac + o nhap
        by = sy + 50
        rrect(cv, 190, by, 228, by + 20, 8, fill=P["ACCENT"], outline="")
        cv.create_oval(210, by + 3, 222, by + 15, fill="#ffffff", outline="")
        cv.create_text(238, by + 10, text="Tùy chọn đang bật", anchor="w", fill=TEXT, font=f_n)
        rrect(cv, 400, by - 3, W - 38, by + 23, 8, fill=P["PANEL2"], outline=P["BORDER_HI"])
        cv.create_text(410, by + 10, text="Ô nhập chữ…", anchor="w", fill=MUTED, font=f_n)

    # ------------------------------------------------------------ hanh dong
    def apply(self):
        try:
            s = T.save_settings(self.requested())
        except OSError as e:
            messagebox.showerror("Giao diện", "Không lưu được cài đặt giao diện:\n%s" % e, parent=self.winfo_toplevel())
            return
        self.lb_state.configure(text="Đã lưu (nhấn %s, nền %s, bo góc %d px, chữ %d%%). Đang khởi động lại…" % (s["accent"], s["bg"], s["radius"], round(s["font"] * 100)), fg=GREEN)
        self.after(200, self._restart)

    def reset(self):
        d = T.DEFAULT_SETTINGS
        self.v_accent.set(d["accent"])
        self.v_bg.set(d["bg"])
        self.v_radius.set(d["radius"])
        self.v_font.set(round(d["font"] * 100))
        try:
            T.reset_settings()
        except Exception as e:                                       # noqa
            messagebox.showerror("Giao diện", "Không xóa được cài đặt giao diện:\n%s" % e, parent=self.winfo_toplevel())
            return
        if T.CUSTOMIZED:                                             # chuong trinh dang chay bang giao dien tuy chinh -> khoi dong lai de ve mac dinh
            self.lb_state.configure(text="Đã về mặc định. Đang khởi động lại…", fg=GREEN)
            self.after(200, self._restart)
        else:
            self.lb_state.configure(text="Đã về mặc định.", fg=GREEN)

    def _restart(self):
        try:
            self.app.restart()
        except Exception as e:                                       # noqa
            self.lb_state.configure(text="Đã lưu. Hãy tắt và mở lại Auto Studio để áp dụng (%s)." % e, fg=ORANGE)
