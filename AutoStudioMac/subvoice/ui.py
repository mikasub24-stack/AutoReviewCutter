# -*- coding: utf-8 -*-
"""Giao dien chung: bang mau, widget dung chung, lop Page (moi tool la 1 trang trong khung chung)."""
import os, subprocess, sys
import osx
import tkinter as tk
from tkinter import ttk, messagebox

BG, SIDE, PANEL, INPUT, BORDER = "#1c1c1e", "#17171a", "#232326", "#2e2e32", "#3a3a40"
TEXT, MUTED, ACCENT, TITLE = "#ececf0", "#8d8d96", "#7c5cff", "#7a86ff"
GREEN, ORANGE, RED, GREY, BLUE = "#34d399", "#fbbf24", "#f87171", "#3a3a3f", "#5b8cff"
FONT, FONTB, FONTS = (osx.UI, 10), (osx.UI, 10, "bold"), (osx.UI, 9)
FONTH = (osx.UI, 15, "bold")

from . import hosttheme as _H
_T = _H.THEME                                  # != None: dang nhung trong chuong trinh chu -> mau/nut/cong tac cua chu
APP = _H.NAME                                  # ten thuong hieu hien trong hop thoai
if _T is not None:
    BG, SIDE, PANEL, INPUT, BORDER = _T.BG, _T.PANEL, _T.PANEL, _T.INPUT, _T.BORDER
    TEXT, MUTED, ACCENT, TITLE = _T.TEXT, _T.MUTED, _T.ACCENT, _T.ACCENT_H
    GREEN, ORANGE, RED, GREY, BLUE = _T.GREEN, _T.ORANGE, _T.RED, _T.SOFT, _T.BTN_BLUE
    FONT, FONTB, FONTS, FONTH = _T.FONT, _T.FONTB, _T.FONTS, (osx.UI, 15, "bold")


def lighten(c, f=0.18):
    r, g, b = (int(c[i:i + 2], 16) for i in (1, 3, 5))
    return "#%02x%02x%02x" % tuple(int(x + (255 - x) * f) for x in (r, g, b))


def _kind_for(bg):
    """Mau nen kieu cu -> loai nut cua chu."""
    if bg == ACCENT:
        return "primary"
    if bg == RED:
        return "stop"
    if isinstance(bg, str) and bg.lower() in ("#a33a3a", "#5b2a2a"):
        return "danger"
    return "soft"


def mkbtn(parent, text, cmd, bg=GREY, fg=TEXT, padx=12, pady=5, font=FONTB, width=None):
    if _T is not None:
        return _T.Btn(parent, text, cmd, kind=_kind_for(bg), padx=padx, pady=max(2, pady - 1), font=font, minwidth=(width or 0) * 7)
    b = tk.Button(parent, text=text, command=cmd, bg=bg, fg=fg, activebackground=lighten(bg), activeforeground=fg, relief="flat", bd=0, cursor="hand2",
                  font=font, padx=padx, pady=pady, highlightthickness=0, disabledforeground="#62626b", width=width)
    b.bind("<Enter>", lambda e: b.configure(bg=lighten(bg)) if str(b["state"]) == "normal" else None)
    b.bind("<Leave>", lambda e: b.configure(bg=bg))
    return b


def mkentry(parent, var, width=None, show=None, **kw):
    if _T is not None:                                # o bo tron noi cua chuong trinh chu
        return ttk.Entry(parent, textvariable=var, width=width, show=show or "", font=FONT, **kw)
    return tk.Entry(parent, textvariable=var, width=width, show=show, bg=INPUT, fg=TEXT, insertbackground=TEXT, relief="flat", font=FONT,
                    highlightthickness=1, highlightbackground=BORDER, highlightcolor=ACCENT, disabledbackground=INPUT, disabledforeground=MUTED, **kw)


def lbl(parent, text, fg=TEXT, font=FONT, **kw):
    return tk.Label(parent, text=text, fg=fg, bg=parent.cget("bg"), font=font, **kw)


def spin(parent, var, lo, hi, width=6, inc=1):
    if _T is not None:
        return ttk.Spinbox(parent, from_=lo, to=hi, increment=inc, textvariable=var, width=width, font=FONT, justify="center")
    return tk.Spinbox(parent, from_=lo, to=hi, increment=inc, textvariable=var, width=width, bg=INPUT, fg=TEXT, insertbackground=TEXT, buttonbackground=GREY,
                      relief="flat", font=FONT, highlightthickness=1, highlightbackground=BORDER, highlightcolor=ACCENT, justify="center")


def check(parent, text, var, **kw):
    if _T is not None:
        cmd = kw.pop("command", None)

        class Sw(_T.Switch):
            def _toggle(self, e=None):
                super()._toggle(e)
                if cmd:
                    cmd()
        return Sw(parent, text, var)
    return tk.Checkbutton(parent, text=text, variable=var, bg=parent.cget("bg"), fg=TEXT, selectcolor=INPUT, activebackground=parent.cget("bg"),
                          activeforeground=TEXT, font=FONT, bd=0, highlightthickness=0, **kw)


def radio(parent, text, var, value, **kw):
    return tk.Radiobutton(parent, text=text, variable=var, value=value, bg=parent.cget("bg"), fg=TEXT, selectcolor=INPUT, activebackground=parent.cget("bg"),
                          activeforeground=TEXT, font=FONT, bd=0, highlightthickness=0, anchor="w", **kw)


def combo(parent, var, values, state="readonly", width=30):
    return ttk.Combobox(parent, textvariable=var, values=values, state=state, width=width, font=FONT)


def section(parent, title, fill="x", expand=False, pady=(0, 8), padx=0):
    """Khung co vien + tieu de mau tim (giong cac muc 'File phu de', 'Chon Web AI'...). Tra ve khung ben trong de dat widget."""
    f = tk.Frame(parent, bg=PANEL, highlightbackground=BORDER, highlightthickness=1)
    f.pack(fill=fill, expand=expand, pady=pady, padx=padx)
    tk.Label(f, text=title, bg=PANEL, fg=TITLE, font=FONTB).pack(anchor="w", padx=14, pady=(8, 0))
    i = tk.Frame(f, bg=PANEL)
    i.pack(fill="both" if expand else "x", expand=expand, padx=14, pady=(4, 10))
    return i


def setup_style(root):
    st = ttk.Style(root)
    st.theme_use("clam")
    st.configure("Blue.Horizontal.TProgressbar", troughcolor=INPUT, background=ACCENT, lightcolor=ACCENT, darkcolor=ACCENT, bordercolor=INPUT, thickness=9)
    if _T is None:                                # nhung trong chuong trinh chu: combobox / thanh cuon da duoc chu dinh kieu
        st.configure("TCombobox", fieldbackground=INPUT, background=GREY, foreground=TEXT, arrowcolor=TEXT, bordercolor=BORDER, lightcolor=INPUT, darkcolor=INPUT, padding=4)
        st.map("TCombobox", fieldbackground=[("readonly", INPUT)], foreground=[("readonly", TEXT)], selectbackground=[("readonly", INPUT)], selectforeground=[("readonly", TEXT)])
        st.configure("Vertical.TScrollbar", background=GREY, troughcolor=BG, bordercolor=BG, arrowcolor=MUTED, lightcolor=GREY, darkcolor=GREY)
        st.configure("Horizontal.TScrollbar", background=GREY, troughcolor=BG, bordercolor=BG, arrowcolor=MUTED, lightcolor=GREY, darkcolor=GREY)
    st.configure("TNotebook", background=BG, borderwidth=0, tabmargins=(0, 0, 0, 0), bordercolor=BORDER, lightcolor=BORDER, darkcolor=BORDER)
    st.configure("TNotebook.Tab", background="#2a2a2e" if _T is None else _T.PANEL2, foreground=MUTED, padding=(14, 6), font=FONT, borderwidth=0)
    st.map("TNotebook.Tab", background=[("selected", "#3a3a40" if _T is None else _T.SOFT_H)], foreground=[("selected", TEXT)])
    st.configure("Treeview", background=INPUT, fieldbackground=INPUT, foreground=TEXT, rowheight=26, borderwidth=0, font=FONT, bordercolor=BORDER, lightcolor=BORDER, darkcolor=BORDER)
    st.configure("Treeview.Heading", background=GREY, foreground=TEXT, relief="flat", font=FONTB, padding=5)
    st.map("Treeview.Heading", background=[("active", lighten(GREY))])

    def fixed(opt):                               # sua loi Tk 8.6.9: tag mau cua Treeview khong hien
        return [e for e in st.map("Treeview", query_opt=opt) if e[:2] != ("!disabled", "!selected")]
    st.map("Treeview", foreground=fixed("foreground") + [("selected", "#ffffff")], background=fixed("background") + [("selected", "#4b3fb0" if _T is None else _T.BTN_P)])
    root.option_add("*TCombobox*Listbox.background", INPUT)
    root.option_add("*TCombobox*Listbox.foreground", TEXT)
    root.option_add("*TCombobox*Listbox.selectBackground", ACCENT)
    root.option_add("*TCombobox*Listbox.font", FONT)


# ---------------------------------------------------------------- cua so noi len TRUOC trang chu
_MAIN = None


def set_main(win):
    global _MAIN
    _MAIN = win


def main_window():
    return _MAIN


def raise_window(win, topmost_ms=450):
    """Dua cua so len truoc moi cua so khac (ke ca khi app dang nam sau trinh duyet): khong bao gio de lan sau trang chu."""
    try:
        win.deiconify()
        win.lift()
        win.attributes("-topmost", True)
        win.after(topmost_ms, lambda: _untop(win))
        win.focus_force()
    except Exception:
        pass


def _untop(win):
    try:
        win.attributes("-topmost", False)
    except Exception:
        pass


def front(win, parent=None, modal=True):
    """Cho cua so con (Toplevel) luon nam TREN cua so cha: gan vao cha (transient), nang len, lay focus, (tuy chon) chan thao tac o cua so cha."""
    parent = parent or _MAIN
    try:
        if parent is not None:
            win.transient(parent.winfo_toplevel())
        win.update_idletasks()
        raise_window(win)
        if modal:
            win.wait_visibility()
            win.grab_set()
    except Exception:
        pass


def _active_parent():
    """Cua so cha mac dinh cho hop thoai: cua so dang chan thao tac (grab) neu co, khong thi cua so chinh."""
    try:
        g = _MAIN.grab_current() if _MAIN is not None else None
        if g is not None:
            return g.winfo_toplevel()
    except Exception:
        pass
    return _MAIN


def install_dialog_parent(main):
    """Moi hop thoai (messagebox / chon tep) tu dong gan voi cua so dang hoat dong -> luon hien TREN app, khong bao gio lan xuong sau trang chu."""
    from tkinter import filedialog
    set_main(main)

    def wrap(mod, name):
        fn = getattr(mod, name, None)
        if fn is None or getattr(fn, "_sv_wrapped", False):
            return

        def w(*a, **kw):
            if APP != "SubVoice":                                  # nhung trong chuong trinh chu: doi ten thuong hieu trong tieu de / noi dung
                a = tuple(x.replace("SubVoice", APP) if isinstance(x, str) else x for x in a)
                for k in ("title", "message"):
                    if isinstance(kw.get(k), str):
                        kw[k] = kw[k].replace("SubVoice", APP)
            if kw.get("parent") is None:
                kw["parent"] = _active_parent()
            try:
                if kw["parent"] is not None and str(kw["parent"].winfo_toplevel().state()) in ("iconic", "withdrawn"):
                    kw["parent"].winfo_toplevel().deiconify()
                raise_window(kw["parent"].winfo_toplevel(), 250)
            except Exception:
                pass
            return fn(*a, **kw)
        w._sv_wrapped = True
        setattr(mod, name, w)
    for n in ("showinfo", "showwarning", "showerror", "askyesno", "askokcancel", "askretrycancel", "askquestion", "askyesnocancel"):
        wrap(messagebox, n)
    for n in ("askopenfilename", "askopenfilenames", "asksaveasfilename", "askdirectory", "askopenfile", "asksaveasfile"):
        wrap(filedialog, n)


def open_path(p):
    try:
        if os.name == "nt":
            os.startfile(p)
        elif sys.platform == "darwin":
            subprocess.Popen(["open", p])
        else:
            subprocess.Popen(["xdg-open", p])
    except Exception as e:
        messagebox.showerror(APP, "Không mở được: %s\n%s" % (p, e))


class Page(tk.Frame):
    """Moi tool la 1 Page. Khung chung (shell) goi: on_show() khi bam vao trang, can_close() khi thoat, busy de biet co dang chay."""
    key = "page"
    title = "Trang"

    def __init__(self, master, shell=None):
        super().__init__(master, bg=BG)
        self.shell = shell

    @property
    def busy(self):
        return False

    def on_show(self):
        pass

    def can_close(self):
        return True

    def shutdown(self):
        pass
