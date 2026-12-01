# -*- coding: utf-8 -*-
"""Tab «Ban quyen» cua Auto Studio: xem trang thai (dung thu / con han / het han), ma may, nhap key de kich hoat / gia han, cach mua.
Logic nam o licensing.py (khong dung tkinter). Tab nay nap qua khung tabs.py (Tool "license"); khi nguoi dung bam vao cong cu da het dung thu,
App.show_tab chuyen sang day va hien dong thong bao (set_notice)."""
import tkinter as tk
import osx

import appinfo, licensing
import theme as T
from theme import Btn, VScroll, card

BG, PANEL, INPUT, BORDER = T.BG, T.PANEL, T.INPUT, T.BORDER
TEXT, MUTED, DIM = T.TEXT, T.MUTED, T.DIM
ACCENT, GREEN, ORANGE, RED = T.ACCENT, T.GREEN, T.ORANGE, T.RED
FONT, FONTB, FONTS = T.FONT, T.FONTB, T.FONTS

LEVEL_COLOR = {"good": GREEN, "warn": ORANGE, "bad": RED}
MONO = (osx.MONO, 14, "bold")


class Page(tk.Frame):
    def __init__(self, parent, app):
        super().__init__(parent, bg=BG)
        self.app = app
        self.build()
        self.refresh()

    # ------------------------------------------------------------ giao dien
    def build(self):
        self.vs = VScroll(self)
        self.vs.pack(fill="both", expand=True)
        body = self.vs.body
        head = tk.Frame(body, bg=BG)
        head.pack(fill="x", padx=22, pady=(18, 4))
        tk.Label(head, text="🔑  Bản quyền", bg=BG, fg=TEXT, font=(osx.UI, 16, "bold")).pack(anchor="w")
        tk.Label(head, text="%s dùng thử %d ngày kể từ lần mở đầu tiên. Sau đó nhập key để tiếp tục dùng các công cụ (key gắn với 1 máy)." % (appinfo.NAME, licensing.TRIAL_DAYS),
                 bg=BG, fg=MUTED, font=FONTS, wraplength=900, justify="left").pack(anchor="w", pady=(2, 0))

        # ---- 1. trang thai
        c = card(body, "", "Trạng thái")
        self.lb_status = tk.Label(c, text="", bg=PANEL, fg=GREEN, font=(osx.UI, 15, "bold"), anchor="w")
        self.lb_status.pack(fill="x")
        self.lb_msg = tk.Label(c, text="", bg=PANEL, fg=TEXT, font=FONT, anchor="w", justify="left", wraplength=880)
        self.lb_msg.pack(fill="x", pady=(4, 0))
        self.lb_notice = tk.Label(c, text="", bg=PANEL, fg=ORANGE, font=FONTB, anchor="w", justify="left", wraplength=880)

        # ---- 2. ma may
        c = card(body, 1, "Mã máy của bạn", "gửi mã này cho tác giả để nhận key")
        row = tk.Frame(c, bg=PANEL)
        row.pack(fill="x")
        self.lb_mc = tk.Label(row, text=licensing.machine_code(), bg=INPUT, fg=ACCENT, font=MONO, padx=14, pady=7, highlightthickness=1, highlightbackground=BORDER)
        self.lb_mc.pack(side="left")
        Btn(row, "Sao chép mã máy", self.copy_machine, kind="soft", padx=16).pack(side="left", padx=10)
        self.lb_copied = tk.Label(row, text="", bg=PANEL, fg=GREEN, font=FONTS)
        self.lb_copied.pack(side="left")
        tk.Label(c, text="Key chỉ dùng được trên máy có mã này. Đổi máy / cài lại Windows có thể đổi mã máy — khi đó hãy báo tác giả để được cấp lại.",
                 bg=PANEL, fg=MUTED, font=FONTS, anchor="w", justify="left", wraplength=880).pack(fill="x", pady=(8, 0))

        # ---- 3. nhap key
        c = card(body, 2, "Nhập key để kích hoạt / gia hạn")
        self.tx = T.textbox(c, height=4, wrap="char", font=(osx.MONO, 10))
        self.tx.pack(fill="x")
        row = tk.Frame(c, bg=PANEL)
        row.pack(fill="x", pady=(10, 0))
        Btn(row, "Kích hoạt", self.do_activate, kind="primary", padx=26).pack(side="left")
        Btn(row, "Dán từ clipboard", self.paste, kind="soft", padx=16).pack(side="left", padx=10)
        self.lb_result = tk.Label(c, text="", bg=PANEL, fg=GREEN, font=FONTB, anchor="w", justify="left", wraplength=880)
        self.lb_result.pack(fill="x", pady=(8, 0))

        # ---- 4. mua / gia han
        c = card(body, 3, "Mua key / gia hạn")
        steps = ["Bấm «Sao chép mã máy» ở trên.",
                 "Thanh toán theo gói bạn chọn (chuyển khoản qua mã QR bên dưới), ghi mã máy vào nội dung chuyển khoản.",
                 "Gửi mã máy + ảnh chuyển khoản cho tác giả. Bạn nhận lại 1 key, dán vào ô ở trên rồi bấm «Kích hoạt».",
                 "Gia hạn: làm lại đúng các bước trên rồi nhập key mới. Ngày hết hạn nằm sẵn trong từng key; key mới chỉ thay key cũ khi hạn xa hơn."]
        for i, t in enumerate(steps, 1):
            tk.Label(c, text="%d.  %s" % (i, t), bg=PANEL, fg=TEXT, font=FONT, anchor="w", justify="left", wraplength=880).pack(fill="x", pady=1)
        price = getattr(appinfo, "PRICE_TEXT", "") or ""
        contact = getattr(appinfo, "CONTACT", "") or ""
        if price:
            tk.Label(c, text="Bảng giá:  " + price, bg=PANEL, fg=ACCENT, font=FONTB, anchor="w", justify="left", wraplength=880).pack(fill="x", pady=(8, 0))
        if contact:
            tk.Label(c, text="Liên hệ:  " + contact, bg=PANEL, fg=ACCENT, font=FONTB, anchor="w", justify="left", wraplength=880).pack(fill="x", pady=(2, 0))
        row = tk.Frame(c, bg=PANEL)
        row.pack(fill="x", pady=(10, 0))
        Btn(row, "☕  Mã QR chuyển khoản", self.show_qr, kind="soft", padx=16).pack(side="left")
        tk.Frame(body, bg=BG, height=16).pack()

    # ------------------------------------------------------------ hanh dong
    def copy_machine(self):
        try:
            self.clipboard_clear()
            self.clipboard_append(licensing.machine_code())
            self.update()
            self.lb_copied.config(text="Đã sao chép ✓")
            self.after(2000, lambda: self.lb_copied.config(text=""))
        except Exception:
            pass

    def paste(self):
        try:
            t = self.clipboard_get()
        except Exception:
            t = ""
        if t.strip():
            self.tx.delete("1.0", "end")
            self.tx.insert("1.0", t.strip())

    def do_activate(self):
        ok, msg = licensing.activate(self.tx.get("1.0", "end"))
        self.lb_result.config(text=msg, fg=GREEN if ok else RED)
        if ok:
            self.tx.delete("1.0", "end")
            self.set_notice("")
            self.refresh()
            cb = getattr(self.app, "license_changed", None)
            if cb:
                cb()

    def show_qr(self):
        try:
            import donate
            donate.show(self.app)
        except Exception:
            pass

    def set_notice(self, text):
        """Dong canh bao mau cam (vd 'Het dung thu - nhap key de dung «Long tieng CapCut»')."""
        if text:
            self.lb_notice.config(text=text)
            self.lb_notice.pack(fill="x", pady=(8, 0))
        else:
            self.lb_notice.pack_forget()

    # ------------------------------------------------------------ cap nhat
    def refresh(self):
        s = licensing.status(persist=False)
        titles = {"key": "ĐÃ KÍCH HOẠT", "trial": "ĐANG DÙNG THỬ", "expired": "CHƯA KÍCH HOẠT / HẾT HẠN", "clock": "SAI NGÀY GIỜ MÁY"}
        self.lb_status.config(text=titles.get(s["mode"], ""), fg=LEVEL_COLOR.get(s["level"], MUTED))
        self.lb_msg.config(text=s["msg"])

    def on_show(self):
        self.refresh()

    def on_wheel(self, e):
        self.vs.on_wheel(e)

    is_busy = False
