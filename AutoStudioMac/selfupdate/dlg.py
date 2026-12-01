# -*- coding: utf-8 -*-
"""Hop thoai hoi cap nhat CO O CHON «Xoa ban cu» (hien ngay luc nguoi dung dong y tai ban moi).
ask_update(parent, title, text, delete_old=False, ok_text="Tải và cập nhật", with_delete=True, auto=None) -> (dong_y, xoa_ban_cu)
with_delete=False (cap nhat bang Setup.exe: cai de len ban cu, khong co thu muc ban cu rieng) -> khong hien o chon, xoa_ban_cu tra ve delete_old nhu cu.
auto: chi dung de kiem thu — ham nhan (hop thoai, bien tick), goi 1 lan sau khi hien, tra ve True (dong y) / False."""
import tkinter as tk
import osx

from theme import *


def ask_update(parent, title, text, delete_old=False, ok_text="Tải và cập nhật", with_delete=True, auto=None):
    res = {"go": False}
    w = tk.Toplevel(parent)
    w.title(title)
    w.configure(bg=BG)
    w.resizable(False, False)
    try:
        w.transient(parent)
    except tk.TclError:
        pass
    dark_titlebar(w)
    var = tk.BooleanVar(master=w, value=bool(delete_old))

    def done(go):
        res["go"] = bool(go)
        res["del"] = bool(var.get())
        try:
            w.grab_release()
        except Exception:
            pass
        w.destroy()

    tk.Label(w, text=title, bg=BG, fg=TEXT, font=(osx.UI, 14, "bold")).pack(anchor="w", padx=24, pady=(20, 4))
    tk.Label(w, text=text, bg=BG, fg=MUTED, font=FONTS, wraplength=440, justify="left").pack(anchor="w", padx=24)
    if with_delete:
        box = tk.Frame(w, bg=PANEL, highlightthickness=1, highlightbackground=BORDER)
        box.pack(fill="x", padx=24, pady=(14, 0))
        Switch(box, "Xóa bản cũ sau khi chuyển sang bản mới", var).pack(anchor="w", padx=12, pady=(10, 2))
        tk.Label(box, text="Bật: bản đang dùng bị xóa ngay khi bản mới mở lên (chỉ xóa thư mục chương trình; dữ liệu, mô hình đã tải và cài đặt dùng chung nên không mất).\n"
                           "Tắt: giữ bản cũ để quay lại khi cần.",
                 bg=PANEL, fg=MUTED, font=FONTS, wraplength=410, justify="left").pack(anchor="w", padx=12, pady=(0, 10))
    row = tk.Frame(w, bg=BG)
    row.pack(pady=(16, 18))
    Btn(row, ok_text, lambda: done(True), kind="primary", padx=20).pack(side="left", padx=4)
    Btn(row, "Để sau", lambda: done(False), kind="soft", padx=16).pack(side="left", padx=4)
    w.protocol("WM_DELETE_WINDOW", lambda: done(False))
    w.bind("<Escape>", lambda e: done(False))
    w.bind("<Return>", lambda e: done(True))
    w.update_idletasks()
    try:
        import exitdlg
        exitdlg.place(parent, w)                                   # cua so chinh dang thu nho (toa do -32000) -> giua man hinh, khong de hop thoai nam ngoai man hinh
    except Exception:
        pass
    try:
        w.grab_set()
    except tk.TclError:
        pass
    w.focus_force()
    if auto is not None:
        w.after(50, lambda: done(auto(w, var)))
    parent.wait_window(w)
    return res["go"], res.get("del", bool(delete_old))
