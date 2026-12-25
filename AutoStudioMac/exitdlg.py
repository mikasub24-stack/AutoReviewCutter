# -*- coding: utf-8 -*-
"""Hop thoai khi bam X: «Thoat han» (dung viec, tat het tien trinh con, thoat cung) / «Thu nho» / «O lai».
ask_exit(parent, busy) -> "exit" | "min" | "stay".   busy = danh sach ten viec dang chay (hien trong hop thoai).

LUON phai hien len duoc, ke ca khi cua so chinh dang THU NHO / AN va nguoi dung bam «Dong cua so» tu taskbar:
  - Windows bao toa do cua so thu nho la (-32000, -32000) -> hop thoai dat theo cua so chinh se nam NGOAI man hinh, nguoi dung khong thay, ma hop thoai lai khoa (grab)
    cua so chinh => chuong trinh «treo», khong dong duoc, khong mo lai duoc. Vi vay: (1) khoi phuc cua so chinh truoc; (2) chi canh theo cua so chinh khi no that su dang hien tren man hinh,
    con khong thi can giua MAN HINH va luon kep trong man hinh; (3) hop thoai luon o tren cung; (4) dong ho canh chung: neu hop thoai chua hien that thi keo no len/cau hinh lai.
  - Bam «Dong cua so» them lan nua khi hop thoai dang mo: chi keo hop thoai len truoc, khong mo them hop thoai thu hai."""
import tkinter as tk
import osx

import appinfo
import theme
from theme import *

_cur = {"w": None, "busy": False}                  # hop thoai dang mo / dang dung (chong mo chong len nhau)


def restore(parent):
    """Cua so chinh dang thu nho hoac an (vd bam «Dong cua so» tren taskbar) -> hien lai binh thuong, dua len truoc."""
    try:
        if parent.state() in ("iconic", "withdrawn"):
            parent.deiconify()
        parent.update_idletasks()
        parent.lift()
    except tk.TclError:
        pass
    try:
        parent.focus_force()
    except tk.TclError:
        pass


def _parent_visible(parent):
    """True neu cua so chinh dang nam tren man hinh (khong thu nho, khong an, toa do hop le)."""
    try:
        if parent.state() in ("iconic", "withdrawn") or not parent.winfo_viewable():
            return False
        x, y = parent.winfo_rootx(), parent.winfo_rooty()
        return -2000 < x < parent.winfo_screenwidth() and -2000 < y < parent.winfo_screenheight() and parent.winfo_width() > 50
    except tk.TclError:
        return False


def place(parent, w, third=True):
    """Dat hop thoai w giua cua so chinh (neu cua so chinh dang hien tren man hinh) hoac giua MAN HINH; luon kep de nam tron trong man hinh."""
    try:
        w.update_idletasks()
        ww, wh = max(w.winfo_reqwidth(), w.winfo_width() if w.winfo_viewable() else 0), max(w.winfo_reqheight(), w.winfo_height() if w.winfo_viewable() else 0)
        sw, sh = w.winfo_screenwidth(), w.winfo_screenheight()
        if _parent_visible(parent):
            x = parent.winfo_rootx() + (parent.winfo_width() - ww) // 2
            y = parent.winfo_rooty() + (parent.winfo_height() - wh) // (3 if third else 2)
        else:
            x, y = (sw - ww) // 2, (sh - wh) // (3 if third else 2)
        x = max(0, min(x, sw - ww - 8))
        y = max(0, min(y, sh - wh - 48))
        w.geometry("+%d+%d" % (x, y))
    except Exception:
        pass


def _on_screen(w):
    try:
        x, y = w.winfo_rootx(), w.winfo_rooty()
        return w.winfo_viewable() and -50 < x < w.winfo_screenwidth() - 40 and -50 < y < w.winfo_screenheight() - 40
    except tk.TclError:
        return False


def ask_exit(parent, busy=(), auto=None):
    """Hien hop thoai (modal). auto: chi dung de kiem thu — ham nhan hop thoai, goi 1 lan sau khi hien, de tra loi tu dong ("exit" | "min" | "stay")."""
    cur = _cur["w"]
    if _cur["busy"] or cur is not None:                                  # da co hop thoai (bam «Dong cua so» them lan nua): keo hop thoai cu len truoc
        try:
            if cur is not None and cur.winfo_exists():
                cur.deiconify()
                cur.lift()
                cur.focus_force()
        except tk.TclError:
            pass
        return "stay"
    _cur["busy"] = True
    try:
        return _ask(parent, busy, auto)
    finally:
        _cur["w"], _cur["busy"] = None, False


def _ask(parent, busy, auto):
    res = {"v": "stay"}
    restore(parent)                                                       # cua so chinh dang thu nho / an -> hien lai truoc khi hien hop thoai
    w = tk.Toplevel(parent)
    _cur["w"] = w
    w.withdraw()
    w.title("Thoát %s" % appinfo.NAME)
    w.configure(bg=BG)
    w.resizable(False, False)
    try:
        w.transient(parent)
    except tk.TclError:
        pass
    dark_titlebar(w)

    def done(v):
        res["v"] = v
        _cur["w"] = None
        try:
            w.grab_release()
        except Exception:
            pass
        try:
            w.destroy()
        except tk.TclError:
            pass

    tk.Label(w, text="Thoát hẳn %s?" % appinfo.NAME, bg=BG, fg=TEXT, font=(osx.UI, 14, "bold")).pack(anchor="w", padx=24, pady=(20, 4))
    tk.Label(w, text="«Thoát hẳn» tắt sạch chương trình cùng mọi tiến trình do nó mở (ffmpeg, trình duyệt riêng, tải xuống…) — không để treo hay chạy ẩn trong máy.",
             bg=BG, fg=MUTED, font=FONTS, wraplength=400, justify="left").pack(anchor="w", padx=24)
    busy = [str(b) for b in busy if b]
    if busy:
        box = tk.Frame(w, bg=PANEL, highlightthickness=1, highlightbackground=BORDER)
        box.pack(fill="x", padx=24, pady=(12, 0))
        theme.round_corners(box, PANEL, BG, BORDER)
        tk.Label(box, text="Đang có %d việc chạy — thoát hẳn sẽ DỪNG hết:" % len(busy), bg=PANEL, fg=ORANGE, font=FONTB, anchor="w").pack(fill="x", padx=12, pady=(8, 2))
        for b in busy[:6]:
            tk.Label(box, text="•  " + b, bg=PANEL, fg=TEXT, font=FONTS, anchor="w", justify="left", wraplength=380).pack(fill="x", padx=12)
        if len(busy) > 6:
            tk.Label(box, text="…và %d việc khác" % (len(busy) - 6), bg=PANEL, fg=MUTED, font=FONTS, anchor="w").pack(fill="x", padx=12)
        tk.Frame(box, bg=PANEL, height=8).pack()
    row = tk.Frame(w, bg=BG)
    row.pack(pady=(16, 18))
    b_exit = Btn(row, "Thoát hẳn", lambda: done("exit"), kind="danger" if busy else "primary", padx=20)
    b_exit.pack(side="left", padx=4)
    Btn(row, "Thu nhỏ", lambda: done("min"), kind="soft", padx=16).pack(side="left", padx=4)
    Btn(row, "Ở lại", lambda: done("stay"), kind="soft", padx=16).pack(side="left", padx=4)
    w.protocol("WM_DELETE_WINDOW", lambda: done("stay"))
    w.bind("<Escape>", lambda e: done("stay"))
    w.bind("<Return>", lambda e: done("exit"))
    place(parent, w)
    w.deiconify()
    try:
        w.attributes("-topmost", True)                                    # luon o tren cung, khong bi cua so khac che
    except tk.TclError:
        pass
    w.lift()
    try:
        w.update()                                                        # cho hop thoai hien that roi moi grab (grab luc chua hien se loi)
    except tk.TclError:
        return res["v"]
    try:
        w.grab_set()
    except tk.TclError:
        pass
    w.focus_force()

    def watch():
        """Canh chung: hop thoai chua hien that / nam ngoai man hinh -> dua vao giua man hinh; chua grab duoc thi grab lai. Chay cho den khi hop thoai dong."""
        try:
            if not w.winfo_exists():
                return
            if not _on_screen(w):
                try:
                    if w.state() in ("iconic", "withdrawn"):
                        w.deiconify()
                    if not w.winfo_viewable():
                        w.wm_transient("")                                # cua so chinh khong chiu hien -> tach hop thoai ra rieng de no van hien
                except tk.TclError:
                    pass
                place(parent, w)
                w.lift()
            if w.grab_current() is None:
                try:
                    w.grab_set()
                except tk.TclError:
                    pass
            w.after(400, watch)
        except tk.TclError:
            pass
    w.after(250, watch)
    if auto is not None:
        w.after(50, lambda: done(auto(w)))
    try:
        parent.wait_window(w)
    except tk.TclError:
        pass
    return res["v"]
