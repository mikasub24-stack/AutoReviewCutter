# -*- coding: utf-8 -*-
"""Giao dien: bang mau, nut bo goc (Btn), cong tac bat/tat (Switch), thanh chon (Seg), the muc (card), thanh tien do bo tron (Bar), dai tien do (Strip).
Moi nut tu ve bang Canvas nen mau chu / mau nen KHONG phu thuoc he dieu hanh (khong con nen trang khi re chuot)."""
import json, os, sys
import osx
import tkinter as tk
from tkinter import ttk
import tkinter.font as tkfont

# ====================================================================== TUY CHINH GIAO DIEN (tab «Giao dien»)
# Cai dat luu o ~/AutoStudioData/theme.json: {"accent": "#5f74ff", "bg": "#0c0e13", "radius": 9, "font": 1.0}.
# Doc 1 lan LUC NAP MODULE nay (moi tab chep hang so mau bang `from theme import *`), nen doi cai dat xong phai khoi dong lai chuong trinh.
# Khong co tep / tep hong / gia tri la -> dung mau mac dinh y het ban cu.
try:
    import appinfo as _appinfo
    _DATA_DIR = _appinfo.DATA_DIR
except Exception:                                  # noqa
    _DATA_DIR = "AutoStudioData"

DEFAULT_SETTINGS = {"accent": "#5f74ff", "bg": "#0c0e13", "radius": 9, "font": 1.0}
RADIUS_RANGE, FONT_RANGE = (0, 22), (0.85, 1.20)
BASE_RADIUS = 9                                    # ban kinh bo goc cua nut mac dinh (cac nut nho hon duoc nhan theo ty le)

ACCENT_PRESETS = [("Xanh chàm (mặc định)", "#5f74ff"), ("Xanh dương", "#3b9dff"), ("Tím", "#9b6bff"), ("Hồng", "#f0589c"),
                  ("Xanh ngọc", "#14b8a6"), ("Xanh lá", "#3ec96f"), ("Cam", "#f59e0b"), ("Đỏ", "#ef5350")]
BG_PRESETS = [("Đêm xanh (mặc định)", "#0c0e13"), ("Đen tuyền", "#050506"), ("Than chì", "#15171c"), ("Tím đêm", "#110d1c"),
              ("Xanh rêu", "#0a1410"), ("Nâu đêm", "#17110f")]


def settings_path():
    return os.environ.get("AUTOSTUDIO_THEME_FILE") or os.path.join(os.path.expanduser("~"), _DATA_DIR, "theme.json")


def norm_hex(c):
    """'#abc' / 'ABCDEF' / '#AABBCC' -> '#aabbcc'; khong hop le -> None."""
    if not isinstance(c, str):
        return None
    c = c.strip().lstrip("#")
    if len(c) == 3:
        c = "".join(ch * 2 for ch in c)
    if len(c) != 6:
        return None
    try:
        int(c, 16)
    except ValueError:
        return None
    return "#" + c.lower()


def mix(c1, c2, f):
    a = [int(c1[i:i + 2], 16) for i in (1, 3, 5)]
    b = [int(c2[i:i + 2], 16) for i in (1, 3, 5)]
    return "#%02x%02x%02x" % tuple(int(x + (y - x) * f) for x, y in zip(a, b))


def lum(c):
    """Do sang tuong doi (WCAG) 0..1."""
    def ch(i):
        v = int(c[i:i + 2], 16) / 255.0
        return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4
    return 0.2126 * ch(1) + 0.7152 * ch(3) + 0.0722 * ch(5)


def contrast(c1, c2):
    a, b = sorted((lum(c1), lum(c2)), reverse=True)
    return (a + 0.05) / (b + 0.05)


def sanitize(d=None):
    """Cai dat nguoi dung -> cai dat DUNG DUOC: mau hop le, nen luon toi (chu sang doc duoc), mau nhan du noi tren nen, bo goc / co chu trong khoang cho phep."""
    out = dict(DEFAULT_SETTINGS)
    if isinstance(d, dict):
        for k in ("accent", "bg"):
            c = norm_hex(d.get(k))
            if c:
                out[k] = c
        try:
            out["radius"] = int(round(float(d.get("radius", out["radius"]))))
        except (TypeError, ValueError):
            pass
        try:
            out["font"] = float(d.get("font", out["font"]))
        except (TypeError, ValueError):
            pass
    out["radius"] = max(RADIUS_RANGE[0], min(RADIUS_RANGE[1], out["radius"]))
    out["font"] = round(max(FONT_RANGE[0], min(FONT_RANGE[1], out["font"])) / 0.05) * 0.05
    out["font"] = round(out["font"], 2)
    bg = out["bg"]
    k = 0.0
    while lum(bg) > 0.08 and k < 1.0:                                   # giao dien thiet ke cho NEN TOI: nen sang thi tu toi lai
        k += 0.05
        bg = mix(out["bg"], "#000000", k)
    out["bg"] = bg
    ac = out["accent"]
    k = 0.0
    while contrast(ac, bg) < 3.2 and k < 1.0:                           # mau nhan (chu 'DANG CHAY', vach chon...) phai doc duoc tren nen
        k += 0.05
        ac = mix(out["accent"], "#ffffff", k)
    out["accent"] = ac
    return out


_ORIG = dict(BG="#0c0e13", PANEL="#151822", PANEL2="#1c2030", INPUT="#0a0c11", BORDER="#262b3c", BORDER_HI="#3b4465",
             ACCENT="#5f74ff", ACCENT_H="#7586ff", ACCENT_P="#4a5ce6", BTN_BLUE="#4558e4", BTN_H="#5568f2", BTN_P="#3a4bd0",
             SOFT="#232842", SOFT_H="#2f3658", SOFT_P="#1c2038", SOFT_B="#303759", NAV_ACTIVE="#1c2038", NAV_HOVER="#171b2a",
             BAR_TRACK="#1b2030", TRACK_OFF="#2b3145", TRACK_OFF_H="#3a4260", OFF_BG="#171b27", OFF_BORDER="#1f2433",
             SCROLL="#2a3047", SCROLL_H="#46507a", TAG_FG="#aab4ff")


def palette(settings=None):
    """Cai dat -> bang mau day du (dict ten -> '#rrggbb'). Cai dat mac dinh cho ra DUNG cac mau goc cua ban cu."""
    s = sanitize(settings)
    bg, acc = s["bg"], s["accent"]
    P = dict(_ORIG)
    if bg != DEFAULT_SETTINGS["bg"]:
        lift = mix("#ffffff", acc, 0.12)
        P.update(BG=bg, PANEL=mix(bg, lift, 0.06), PANEL2=mix(bg, lift, 0.10), INPUT=mix(bg, "#000000", 0.18), BORDER=mix(bg, lift, 0.16), BORDER_HI=mix(bg, lift, 0.29),
                 NAV_ACTIVE=mix(bg, lift, 0.11), NAV_HOVER=mix(bg, lift, 0.075), BAR_TRACK=mix(bg, lift, 0.10), TRACK_OFF=mix(bg, lift, 0.20), TRACK_OFF_H=mix(bg, lift, 0.30),
                 OFF_BG=mix(bg, lift, 0.07), OFF_BORDER=mix(bg, lift, 0.12), SCROLL=mix(bg, lift, 0.19), SCROLL_H=mix(bg, lift, 0.32))
    if acc != DEFAULT_SETTINGS["accent"] or bg != DEFAULT_SETTINGS["bg"]:
        btn, k = acc, 0.0
        while contrast(btn, "#ffffff") < 4.6 and k < 1.0:               # nen nut co chu trang: do tuong phan >= 4.5
            k += 0.02
            btn = mix(acc, "#000000", k)
        P.update(SOFT=mix(bg, acc, 0.20), SOFT_H=mix(bg, acc, 0.29), SOFT_P=mix(bg, acc, 0.15), SOFT_B=mix(bg, acc, 0.26), TAG_FG=mix(acc, "#ffffff", 0.45))
        if acc != DEFAULT_SETTINGS["accent"]:
            P.update(ACCENT=acc, ACCENT_H=mix(acc, "#ffffff", 0.12), ACCENT_P=mix(acc, "#000000", 0.22), BTN_BLUE=btn, BTN_H=mix(btn, "#ffffff", 0.08), BTN_P=mix(btn, "#000000", 0.15))
    return P


def load_settings():
    """Cai dat da luu (tho, chua kiem) hoac {} neu khong co / hong."""
    try:
        with open(settings_path(), "r", encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except Exception:
        return {}


def save_settings(d):
    """Ghi cai dat (da sanitize) -> dict da ghi. Ghi qua tep tam roi doi ten de mat dien giua chung khong lam hong tep."""
    s = sanitize(d)
    path = settings_path()
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(s, f, ensure_ascii=False, indent=1)
    os.replace(tmp, path)
    return s


def reset_settings():
    try:
        os.remove(settings_path())
    except FileNotFoundError:
        pass
    except OSError:
        save_settings(DEFAULT_SETTINGS)


THEME_SETTINGS = sanitize(load_settings())
_P = palette(THEME_SETTINGS)
RADIUS, FONT_SCALE = THEME_SETTINGS["radius"], THEME_SETTINGS["font"]
CUSTOMIZED = THEME_SETTINGS != DEFAULT_SETTINGS

BG, PANEL, PANEL2, INPUT = _P["BG"], _P["PANEL"], _P["PANEL2"], _P["INPUT"]
BORDER, BORDER_HI = _P["BORDER"], _P["BORDER_HI"]
PANEL_BORDER = "#d369a0"  # Viền cho khung lớn; không dùng cho nút và ô nhập.
TEXT, MUTED, DIM = "#e9ecf5", "#8b93a8", "#5b6378"
ACCENT, ACCENT_H, ACCENT_P = _P["ACCENT"], _P["ACCENT_H"], _P["ACCENT_P"]
BTN_BLUE, BTN_VIOLET = _P["BTN_BLUE"], "#7646e4"          # nen nut co chu trang: do tuong phan >= 4.5
VIOLET, VIOLET_H, VIOLET_P = "#8b5cf6", "#9b73f8", "#7647e4"
GREEN, ORANGE, RED, PURPLE = "#34d399", "#fbbf24", "#f87171", "#a78bfa"
GUIDE = "#2fe0d0"                         # vach can giua khi keo trong khung xem (ngoc lam, giong CapCut)
SOFT, SOFT_H, SOFT_P, SOFT_B = _P["SOFT"], _P["SOFT_H"], _P["SOFT_P"], _P["SOFT_B"]
BTN_H, BTN_P = _P["BTN_H"], _P["BTN_P"]
NAV_ACTIVE, NAV_HOVER, BAR_TRACK = _P["NAV_ACTIVE"], _P["NAV_HOVER"], _P["BAR_TRACK"]
TRACK_OFF, TRACK_OFF_H, SCROLL, SCROLL_H = _P["TRACK_OFF"], _P["TRACK_OFF_H"], _P["SCROLL"], _P["SCROLL_H"]
TAG_FG = _P["TAG_FG"]
FONT, FONTB, FONTS = (osx.UI, 10), (osx.UI, 10, "bold"), (osx.UI, 9)
FONTH = (osx.UI, 18, "bold")


def kinds(P):
    """Kieu nut: (nen, nen khi re chuot, nen khi nhan, chu, vien)."""
    return {
        "primary": (P["BTN_BLUE"], P["BTN_H"], P["BTN_P"], "#ffffff", P["BTN_BLUE"]),
        "violet": ("#7646e4", "#8153ee", "#6538d0", "#ffffff", "#7646e4"),
        "soft": (mix(P["SOFT"], "#2b2b30", .8), mix(P["SOFT_H"], "#37373d", .8), mix(P["SOFT_P"], "#222226", .8), TEXT, mix(P["SOFT_B"], "#3a3a40", .8)),      # nut thuong: xam toi trung tinh kieu CapCut
        "ghost": (P["PANEL"], P["SOFT"], P["SOFT_P"], TEXT, P["SOFT_B"]),
        "flat": (P["PANEL"], P["PANEL2"], P["SOFT_P"], TEXT, P["PANEL"]),                      # bieu tuong phang tren thanh timeline (kieu CapCut)
        "flat_on": (P["PANEL2"], P["SOFT"], P["SOFT_P"], "#8fa2ff", P["PANEL2"]),             # cong tac dang bat
        "danger": ("#3a1d25", "#53262f", "#2e171d", "#ff9d9d", "#5a2b35"),
        "warn": ("#3d2f12", "#54411a", "#30250e", "#fcd34d", "#5e4a1c"),
        "stop": ("#bf3338", "#cf3d43", "#a82b30", "#ffffff", "#bf3338"),
        "good": ("#123b2e", "#18503e", "#0e2f25", "#6ee7b7", "#1d5a46"),
        "seg_off": (P["INPUT"], P["PANEL2"], "#161a26", MUTED, P["INPUT"]),
        "seg_on": (P["BTN_BLUE"], P["BTN_H"], P["BTN_P"], "#ffffff", P["BTN_BLUE"]),
    }


KINDS = kinds(_P)
OFF_BG, OFF_FG, OFF_BORDER = _P["OFF_BG"], "#566079", _P["OFF_BORDER"]


def scaled_radius(r):
    """Ban kinh bo goc nut theo cai dat (nut mac dinh 9 -> RADIUS; nut nho hon theo ty le)."""
    return max(0, int(round(r * RADIUS / float(BASE_RADIUS))))


def apply_scaling(root):
    """Co chu: nhan ty le 'tk scaling' (phong chu tinh bang point nen moi chu theo) — goi 1 lan ngay sau khi tao cua so chinh, TRUOC khi dung giao dien."""
    if abs(FONT_SCALE - 1.0) < 0.01:
        return
    try:
        root.tk.call("tk", "scaling", float(root.tk.call("tk", "scaling")) * FONT_SCALE)
    except Exception:
        pass


def rrect(cv, x1, y1, x2, y2, r, **kw):
    r = max(0, min(r, (x2 - x1) / 2, (y2 - y1) / 2))
    pts = [x1 + r, y1, x2 - r, y1, x2, y1, x2, y1 + r, x2, y2 - r, x2, y2, x2 - r, y2, x1 + r, y2, x1, y2, x1, y2 - r, x1, y1 + r, x1, y1]
    return cv.create_polygon(pts, smooth=True, **kw)


def _parent_bg(w):
    try:
        return w.cget("bg")
    except Exception:
        return BG


def raised(cv, w, h, r, bg, bd, down=False, glow=False):
    """Than nut phang bo tron kieu CapCut: vien mong + nen mot mau (khong bong, khong noi). Tra ve tam doc cua chu."""
    r = max(r, min(h * .36, r * 1.4))
    rrect(cv, 1, 1, w - 1, h - 1, r, fill=bd, outline="")
    rrect(cv, 2, 2, w - 2, h - 2, max(1, r - 1), fill=bg, outline="")
    return h / 2 - 1 + (1 if down else 0)


# ------------------------------------------------------------------ nut
class Btn(tk.Canvas):
    """Nut bo goc tu ve. configure(text=, state=, kind=, command=). state: normal | disabled."""

    def __init__(self, parent, text, command=None, kind="soft", padx=14, pady=7, font=FONTB, radius=9, minwidth=0, scale=True):
        self._text, self._cmd, self._kind, self._font = text, command, kind, font
        self._padx, self._pady, self._r, self._minw = padx, pady, (scaled_radius(radius) if scale else radius), minwidth
        self._state, self._hover, self._down = "normal", False, False
        self._f = tkfont.Font(font=font)
        super().__init__(parent, bg=_parent_bg(parent), highlightthickness=0, bd=0, cursor="hand2")
        self._fit()
        self.bind("<Enter>", self._on_enter)
        self.bind("<Leave>", self._on_leave)
        self.bind("<ButtonPress-1>", self._on_down)
        self.bind("<ButtonRelease-1>", self._on_up)
        self.bind("<Configure>", lambda e: self._draw())

    # --- giao dien chuan cua tk.Button de code goi nhu cu
    def configure(self, cnf=None, **kw):
        if cnf:
            kw = dict(cnf, **kw)
        own = {}
        for k in ("text", "state", "kind", "command"):
            if k in kw:
                own[k] = kw.pop(k)
        if "bg" in kw and kw.get("bg") is not None:
            super().configure(bg=kw.pop("bg"))
        kw.pop("fg", None)
        if kw:
            super().configure(**kw)
        if "command" in own:
            self._cmd = own["command"]
        if "kind" in own:
            self._kind = own["kind"]
        if "text" in own:
            self._text = own["text"]
            self._fit()
        if "state" in own:
            self._state = "disabled" if str(own["state"]) == "disabled" else "normal"
            self._hover = self._down = False
            super().configure(cursor="arrow" if self._state == "disabled" else "hand2")
        self._draw()

    config = configure

    def cget(self, key):
        return {"text": self._text, "state": self._state, "kind": self._kind, "command": self._cmd}.get(key) or super().cget(key)

    __getitem__ = cget

    def __setitem__(self, key, value):
        self.configure(**{key: value})

    def invoke(self):
        if self._state == "normal" and self._cmd:
            return self._cmd()

    # --- noi bo
    def _fit(self):
        w = max(self._minw, self._f.measure(self._text) + 2 * self._padx)
        h = self._f.metrics("linespace") + 2 * self._pady
        super().configure(width=w, height=h)

    def _colors(self):
        bg, hv, pr, fg, bd = KINDS.get(self._kind, KINDS["soft"])
        if self._state == "disabled":
            return OFF_BG, OFF_FG, OFF_BORDER
        if self._down:
            return pr, fg, pr
        if self._hover:
            return hv, fg, mix(hv, "#ffffff", 0.12)
        return bg, fg, bd

    def _draw(self):
        self.delete("all")
        w, h = max(self.winfo_width(), int(self["width"])), max(self.winfo_height(), int(self["height"]))
        bg, fg, bd = self._colors()
        cy = raised(self, w, h, self._r, bg, bd, down=self._down or self._state == "disabled", glow=True)
        self.create_text(w / 2, cy, text=self._text, fill=fg, font=self._font)

    def _on_enter(self, e):
        self._hover = True
        self._draw()

    def _on_leave(self, e):
        self._hover = self._down = False
        self._draw()

    def _on_down(self, e):
        if self._state == "normal":
            self._down = True
            self._draw()

    def _on_up(self, e):
        was = self._down
        self._down = False
        self._draw()
        if was and self._state == "normal" and 0 <= e.x <= self.winfo_width() and 0 <= e.y <= self.winfo_height() and self._cmd:
            self.after(10, self._cmd)


# ------------------------------------------------------------------ cong tac bat/tat
class IconBtn(Btn):
    """Nut icon ve bang net (xem / dung / cat dau / tach / cat cuoi) kieu CapCut, co chu goi y khi re chuot vao.
    icon: play | stop | head | split | tail | flip."""

    def __init__(self, parent, icon, command=None, tip="", kind="soft", size=34, radius=8):
        self._icon, self._tip, self._tipwin, self._tipjob, self._size = icon, tip, None, None, size
        super().__init__(parent, "", command, kind=kind, padx=0, pady=0, radius=radius, minwidth=size)
        self.bind("<Enter>", self._tip_later, add="+")
        self.bind("<Leave>", self._tip_hide, add="+")
        self.bind("<ButtonPress-1>", self._tip_hide, add="+")

    def _fit(self):
        tk.Canvas.configure(self, width=self._size, height=self._size)

    def set_icon(self, icon, tip=None):
        self._icon = icon
        if tip is not None:
            self._tip = tip
        self._draw()

    def _draw(self):
        self.delete("all")
        w, h = max(self.winfo_width(), self._size), max(self.winfo_height(), self._size)
        bg, fg, bd = self._colors()
        cx, cy = w / 2, raised(self, w, h, self._r, bg, bd, down=self._down or self._state == "disabled")
        dim = mix(bg, fg, .45)
        k = self._icon
        if self._draw_tool(k, cx, cy, fg):
            pass
        elif k == "play":
            self.create_polygon(cx - 4, cy - 8, cx - 4, cy + 8, cx + 8, cy, fill=fg, outline=fg, joinstyle="round")
        elif k == "stop":
            self.create_rectangle(cx - 6, cy - 6, cx + 6, cy + 6, fill=fg, outline=fg)
        elif k == "split":
            self.create_rectangle(cx - 11, cy - 6, cx - 2, cy + 6, outline=fg, width=2)
            self.create_rectangle(cx + 2, cy - 6, cx + 11, cy + 6, outline=fg, width=2)
            self.create_line(cx, cy - 10, cx, cy + 10, fill=fg, width=2)
        elif k in ("undo", "redo"):
            self.create_arc(cx - 8, cy - 6, cx + 8, cy + 10, start=0, extent=180, style="arc", outline=fg, width=2)   # nua vong tron phia tren
            sx = -1 if k == "undo" else 1                                                                         # mui ten o dau trai (hoan tac) / phai (lam lai)
            self.create_polygon(cx + sx * 12, cy + 1, cx + sx * 4, cy + 1, cx + sx * 8, cy + 8, fill=fg, outline=fg)
        elif k == "delete":
            self.create_rectangle(cx - 6, cy - 3, cx + 6, cy + 9, outline=fg, width=2)
            self.create_line(cx - 9, cy - 5, cx + 9, cy - 5, fill=fg, width=2)
            self.create_line(cx - 3, cy - 8, cx + 3, cy - 8, fill=fg, width=2)
            self.create_line(cx - 2, cy, cx - 2, cy + 6, fill=fg)
            self.create_line(cx + 2, cy, cx + 2, cy + 6, fill=fg)
        elif k == "flip":                                                       # lat ngang (soi guong): hai tam giac doi xung qua vach giua
            self.create_polygon(cx - 3, cy - 8, cx - 3, cy + 8, cx - 11, cy + 8, fill=dim, outline=fg, width=2, joinstyle="round")
            self.create_polygon(cx + 3, cy - 8, cx + 3, cy + 8, cx + 11, cy + 8, fill="", outline=fg, width=2, joinstyle="round")
            for yy in range(-10, 11, 5):
                self.create_line(cx, cy + yy, cx, cy + yy + 2, fill=fg, width=2)
        elif k in ("head", "tail"):
            sign = -1 if k == "head" else 1
            a, b = (cx - 11, cx) if k == "head" else (cx, cx + 11)
            self.create_rectangle(a, cy - 6, b, cy + 6, fill=dim, outline=dim)         # phan bi cat bo
            self.create_rectangle(cx - 11, cy - 6, cx + 11, cy + 6, outline=fg, width=2)
            self.create_line(cx, cy - 10, cx, cy + 10, fill=fg, width=2)
            self.create_line(cx + sign * 4, cy - 2, cx + sign * 8, cy + 2, fill=fg, width=2)
            self.create_line(cx + sign * 4, cy + 2, cx + sign * 8, cy - 2, fill=fg, width=2)

    def _draw_tool(self, k, cx, cy, fg):
        """Bieu tuong net manh cua thanh cong cu timeline (kieu CapCut / CatCut). False = khong phai bieu tuong nay."""
        L = lambda *p, **kw: self.create_line(*[v + (cx if i % 2 == 0 else cy) for i, v in enumerate(p)], fill=fg, width=kw.pop("w", 1.6), capstyle="round", joinstyle="round", **kw)
        R = lambda a, b, c, d, **kw: self.create_rectangle(cx + a, cy + b, cx + c, cy + d, outline=fg, width=kw.pop("w", 1.5), **kw)
        O = lambda a, b, c, d, **kw: self.create_oval(cx + a, cy + b, cx + c, cy + d, outline=fg, width=kw.pop("w", 1.6), **kw)
        if k == "select":
            self.create_polygon(cx - 5, cy - 8, cx + 6, cy + 2, cx + 1, cy + 2.5, cx + 4, cy + 8, cx + 1, cy + 9, cx - 2, cy + 3.5, cx - 5, cy + 7, fill="", outline=fg, width=1.5)
        elif k == "blade":
            O(-9, 2, -3, 8); O(3, 2, 9, 8); L(-4, 3, 6, -9); L(4, 3, -6, -9)
        elif k == "cut":                                    # ][ : tach tai vach
            L(0, -9, 0, 9); L(-8, -7, -4, -7, -4, 7, -8, 7); L(8, -7, 4, -7, 4, 7, 8, 7)
        elif k == "cutl":                                   # xoa ben trai vach
            L(2, -9, 2, 9); L(6, -7, 9, -7, 9, 7, 6, 7)
            for yy in (-7, 7): L(-8, yy, -5, yy); L(-3, yy, -1, yy)
            L(-8, -7, -8, -3); L(-8, 3, -8, 7); L(-8, -1, -8, 1)
        elif k == "cutr":
            L(-2, -9, -2, 9); L(-6, -7, -9, -7, -9, 7, -6, 7)
            for yy in (-7, 7): L(5, yy, 8, yy); L(1, yy, 3, yy)
            L(8, -7, 8, -3); L(8, 3, 8, 7); L(8, -1, 8, 1)
        elif k == "marker":
            L(-5, -8, 5, -8, 5, 8, 0, 4, -5, 8, -5, -8)
        elif k == "crop":
            L(-5, -10, -5, 5, 10, 5); L(-10, -5, 5, -5, 5, 10)
        elif k == "freeze":                                 # khung hinh dung (khung + dau cong)
            L(2, -8, -8, -8, -8, 8, 8, 8, 8, -1); L(-2, -1, -2, 4, 3, 1.5, -2, -1); L(7, -9, 7, -3); L(4, -6, 10, -6)
        elif k == "cc":
            R(-10, -7, 10, 7)
            self.create_text(cx, cy, text="CC", fill=fg, font=("Arial", 7, "bold"))
        elif k == "more":
            for xx in (-6, 0, 6): self.create_oval(cx + xx - 1.6, cy - 1.6, cx + xx + 1.6, cy + 1.6, fill=fg, outline=fg)
        elif k == "ruler":
            L(-10, -6, 8, -6, 8, 0); L(-10, -6, -10, 4, -2, 4)
            for xx in (-6, -2, 2): L(xx, -6, xx, -3, w=1.2)
            O(0, -1, 8, 7); L(7, 6, 10, 9)
        elif k in ("zoomin", "zoomout"):
            O(-8, -8, 5, 5); L(3.5, 3.5, 9, 9, w=2); L(-4.5, -1.5, 1.5, -1.5)
            if k == "zoomin": L(-1.5, -4.5, -1.5, 1.5)
        elif k == "snap":                                   # nam cham: tu dong gan
            L(-7, -8, -7, 1); L(7, -8, 7, 1); L(-3, -8, -3, 1); L(3, -8, 3, 1)
            self.create_arc(cx - 7, cy - 6, cx + 7, cy + 8, start=180, extent=180, style="arc", outline=fg, width=1.6)
            self.create_arc(cx - 3, cy - 2, cx + 3, cy + 4, start=180, extent=180, style="arc", outline=fg, width=1.6)
            L(-7, -5, -3, -5); L(3, -5, 7, -5)
        elif k == "main":                                   # hut doan chinh: hai khoi ap sat nhau
            R(-10, -5, -2, 5); R(2, -5, 10, 5); L(0, -9, 0, 9); L(-6, -9, -3, -9); L(6, -9, 3, -9)
        elif k == "link":                                   # lien ket: hai mat xich
            L(-2, -3, -6, -3, -9, 0, -6, 3, -2, 3); L(2, -3, 6, -3, 9, 0, 6, 3, 2, 3); L(-4, 0, 4, 0)
        elif k == "mic":
            L(-3, -5, -3, 1); L(3, -5, 3, 1); self.create_arc(cx - 3, cy - 8, cx + 3, cy - 2, start=0, extent=180, style="arc", outline=fg, width=1.6)
            self.create_arc(cx - 3, cy - 2, cx + 3, cy + 4, start=180, extent=180, style="arc", outline=fg, width=1.6)
            self.create_arc(cx - 7, cy - 7, cx + 7, cy + 7, start=200, extent=140, style="arc", outline=fg, width=1.6); L(0, 7, 0, 10)
        else:
            return False
        return True

    def _tip_later(self, e=None):
        self._tip_hide()
        if self._tip:
            self._tipjob = self.after(450, self._tip_show)

    def _tip_show(self):
        self._tipjob = None
        if not self._tip or self._tipwin is not None:
            return
        try:
            tw = tk.Toplevel(self)
            tw.wm_overrideredirect(True)
            tw.wm_geometry("+%d+%d" % (self.winfo_rootx(), self.winfo_rooty() + self.winfo_height() + 4))
            tk.Label(tw, text=self._tip, bg=PANEL2, fg=TEXT, font=FONTS, padx=8, pady=3, highlightthickness=1, highlightbackground=BORDER_HI).pack()
            self._tipwin = tw
        except tk.TclError:
            self._tipwin = None

    def _tip_hide(self, e=None):
        if self._tipjob is not None:
            try:
                self.after_cancel(self._tipjob)
            except tk.TclError:
                pass
            self._tipjob = None
        if self._tipwin is not None:
            try:
                self._tipwin.destroy()
            except tk.TclError:
                pass
            self._tipwin = None


def lane_icon(cv, kind, cx, cy, size, on, fg, hot):
    """Ve tay icon dau hang timeline (khong dung emoji de Windows / Mac / Linux deu dep nhu nhau): kind = hide (mat) | lock (khoa) | mute (loa).
    on = nut dang BAT (dang an / dang khoa / dang tat tieng) -> ve mau `hot` va co dau gach / khoa dong / loa co dau x; tat -> mau `fg` nhat."""
    s = float(size)
    col = hot if on else fg
    w = 1.4 if s < 13 else 1.8
    if kind == "hide":
        cv.create_oval(cx - s * .5, cy - s * .32, cx + s * .5, cy + s * .32, outline=col, width=w)
        if on:
            cv.create_line(cx - s * .5, cy + s * .5, cx + s * .5, cy - s * .5, fill=col, width=w + .4)
        else:
            cv.create_oval(cx - s * .14, cy - s * .14, cx + s * .14, cy + s * .14, fill=col, outline=col)
    elif kind == "lock":
        top = cy - s * .02
        cv.create_rectangle(cx - s * .36, top, cx + s * .36, cy + s * .46, outline=col, width=w, fill=col if on else "")
        if on:
            cv.create_arc(cx - s * .24, cy - s * .5, cx + s * .24, cy + s * .22, start=0, extent=180, style="arc", outline=col, width=w)
        else:
            cv.create_arc(cx - s * .24 + s * .26, cy - s * .5, cx + s * .24 + s * .26, cy + s * .22, start=0, extent=180, style="arc", outline=col, width=w)
    elif kind == "mute":
        cv.create_polygon(cx - s * .5, cy - s * .16, cx - s * .24, cy - s * .16, cx + s * .06, cy - s * .42, cx + s * .06, cy + s * .42, cx - s * .24, cy + s * .16, cx - s * .5, cy + s * .16,
                          fill=col, outline=col)
        if on:
            cv.create_line(cx + s * .18, cy - s * .22, cx + s * .5, cy + s * .22, fill=col, width=w)
            cv.create_line(cx + s * .18, cy + s * .22, cx + s * .5, cy - s * .22, fill=col, width=w)
        else:
            cv.create_arc(cx - s * .12, cy - s * .26, cx + s * .26, cy + s * .26, start=-50, extent=100, style="arc", outline=col, width=w)
            cv.create_arc(cx - s * .12, cy - s * .46, cx + s * .5, cy + s * .46, start=-50, extent=100, style="arc", outline=col, width=w)


class Switch(tk.Frame):
    def __init__(self, parent, text, var, font=FONT, fg=TEXT):
        bg = _parent_bg(parent)
        super().__init__(parent, bg=bg)
        self.var, self._bg, self._hover = var, bg, False
        self.cv = tk.Canvas(self, width=38, height=20, bg=bg, highlightthickness=0, bd=0, cursor="hand2")
        self.cv.pack(side="left")
        self.lb = tk.Label(self, text=text, bg=bg, fg=fg, font=font, cursor="hand2")
        self.lb.pack(side="left", padx=(8, 0))
        for w in (self.cv, self.lb):
            w.bind("<Button-1>", self._toggle)
            w.bind("<Enter>", lambda e: self._set_hover(True))
            w.bind("<Leave>", lambda e: self._set_hover(False))
        self._tr = var.trace_add("write", lambda *a: self._draw())
        self._draw()

    def _set_hover(self, b):
        self._hover = b
        self._draw()

    def _toggle(self, e=None):
        self.var.set(not bool(self.var.get()))

    def _draw(self):
        try:
            self.cv.delete("all")
            on = bool(self.var.get())
            track = (ACCENT_H if self._hover else ACCENT) if on else (TRACK_OFF_H if self._hover else TRACK_OFF)
            rrect(self.cv, 1, 2, 37, 18, 8, fill=track, outline="")
            x = 28 if on else 10
            self.cv.create_oval(x - 6, 4, x + 6, 16, fill="#ffffff", outline="")
        except tk.TclError:
            pass


class Seg(tk.Frame):
    """Thanh chon 1 trong nhieu (thay cho nut radio)."""

    def __init__(self, parent, options, var):
        super().__init__(parent, bg=INPUT, highlightthickness=1, highlightbackground=BORDER)
        self.var, self.btns = var, {}
        inner = tk.Frame(self, bg=INPUT)
        inner.pack(padx=3, pady=3)
        for val, text in options:
            b = Btn(inner, text, lambda v=val: var.set(v), kind="seg_off", padx=14, pady=5, font=FONT, radius=7)
            b.pack(side="left", padx=1)
            self.btns[val] = b
        self._tr = var.trace_add("write", lambda *a: self._paint())
        self._paint()

    def _paint(self):
        try:
            for v, b in self.btns.items():
                b.configure(kind="seg_on" if self.var.get() == v else "seg_off")
        except tk.TclError:
            pass


# ------------------------------------------------------------------ thanh keo
class Slider(tk.Canvas):
    """Thanh keo so (thay tk.Scale): keo hoac bam vao thanh; var la tk.DoubleVar; hien gia tri ben phai."""

    def __init__(self, parent, var, lo, hi, step=0.05, width=190, fmt="%.2f×"):
        bg = _parent_bg(parent)
        super().__init__(parent, width=width, height=24, bg=bg, highlightthickness=0, bd=0, cursor="hand2")
        self.var, self.lo, self.hi, self.step, self.fmt, self._drag, self._hover = var, lo, hi, step, fmt, False, False
        self.bind("<Button-1>", self._press)
        self.bind("<B1-Motion>", self._move)
        self.bind("<ButtonRelease-1>", lambda e: self._set_drag(False))
        self.bind("<Enter>", lambda e: self._set_hover(True))
        self.bind("<Leave>", lambda e: self._set_hover(False))
        self.bind("<Configure>", lambda e: self._draw())
        var.trace_add("write", lambda *a: self._draw())
        self._draw()

    def _set_drag(self, b):
        self._drag = b
        self._draw()

    def _set_hover(self, b):
        self._hover = b
        self._draw()

    def _val_at(self, x):
        w = max(self.winfo_width(), int(self["width"]))
        f = min(1.0, max(0.0, (x - 40 - 8) / max(1, w - 48 - 8 - 8)))
        v = self.lo + f * (self.hi - self.lo)
        return round(round(v / self.step) * self.step, 4)

    def _press(self, e):
        self._drag = True
        self.var.set(self._val_at(e.x))

    def _move(self, e):
        if self._drag:
            self.var.set(self._val_at(e.x))

    def _draw(self):
        try:
            self.delete("all")
            w, h = max(self.winfo_width(), int(self["width"])), 24
            try:
                v = float(self.var.get())
            except Exception:
                v = self.lo
            v = min(self.hi, max(self.lo, v))
            f = (v - self.lo) / (self.hi - self.lo)
            x0, x1 = 48, w - 8
            self.create_text(0, h / 2, text=self.fmt % v, anchor="w", fill=TEXT, font=(osx.UI, 10, "bold"))
            t = 2.8 if (self._hover or self._drag) else 2       # ong phang mong, khong nut (kieu CapCut)
            rrect(self, x0, h / 2 - t, x1, h / 2 + t, t, fill=BAR_TRACK, outline="")
            kx = x0 + f * (x1 - x0)
            if kx > x0 + 1:
                rrect(self, x0, h / 2 - t, kx, h / 2 + t, t, fill=ACCENT, outline="")

        except tk.TclError:
            pass


# ------------------------------------------------------------------ thanh tua (phat / thu phong)
SEEK_COLORS = ("#2f8cff", "#ff5fb0")          # mau thanh tua: xanh nuoc bien -> hong


def seek_shapes(w, h, frac, bg, colors=SEEK_COLORS, hover=False, drag=False, trough=None, edge=None):
    """Hinh cua thanh tua, tinh thuan (khong can Tk): [('rrect', x1, y1, x2, y2, r, fill, outline, width) | ('oval', x1, y1, x2, y2, fill, outline, width)].
    Ong tron nho (nhu ong thuy tinh), phan da chay chuyen mau tu colors[0] -> colors[1] doc theo ca thanh, nut tron bong (qua cau co diem sang) lay mau tai cho no dung. frac 0..1.
    Them ('rect', x1, y1, x2, y2, fill) cho cac lat cat chuyen mau."""
    frac = min(1.0, max(0.0, float(frac)))
    R = 10 if (hover or drag) else 9                      # ban kinh nut
    pad = 13
    x0, x1 = float(pad), max(float(pad) + 1.0, w - pad)
    cy, th = h / 2.0, 4.0                                # nua be day ong
    kx = x0 + frac * (x1 - x0)
    trough = trough or mix(bg, "#000000", .35)
    edge = edge or mix(bg, "#ffffff", .10)
    out = [("rrect", x0 - 1, cy - th - 1, x1 + 1, cy + th + 1, th + 1, edge, "", 0),            # vien ngoai ong
           ("rrect", x0, cy - th, x1, cy + th, th, trough, "", 0),                                # long ong (toi)
           ("rrect", x0 + 1, cy - th + 1, x1 - 1, cy - 0.5, th - 1, mix(trough, "#000000", .35), "", 0)]   # bong toi trong long ong
    c1, c2 = colors
    g = lambda x: mix(c1, c2, min(1.0, max(0.0, (x - x0) / max(1.0, x1 - x0))))
    accent = g(kx)
    if kx - x0 > 2:
        if kx - x0 < 2 * th + 1:                                                                     # moi chay duoc it: chi mot hat tron
            out.append(("oval", x0, cy - th, x0 + 2 * th, cy + th, g(x0), "", 0))
        else:
            out.append(("oval", x0, cy - th, x0 + 2 * th, cy + th, mix(g(x0), "#000000", .0), "", 0))      # dau trai tron
            out.append(("oval", kx - 2 * th, cy - th, kx, cy + th, g(kx), "", 0))                         # dau phai tron
            step = max(2.0, (kx - x0) / 90.0)
            x = x0 + th
            while x < kx - th:
                x2 = min(kx - th + 1, x + step + 1)
                col = g(x)
                out.append(("rect", x, cy - th, x2, cy + th, col))
                out.append(("rect", x, cy + th - 1.6, x2, cy + th, mix(col, "#000000", .28)))             # bong toi day ong
                out.append(("rect", x, cy - th + 1.2, x2, cy - .8, mix(col, "#ffffff", .38)))             # vet bong tren
                x += step
    return out


class SeekBar(tk.Canvas):
    """Thanh tua phat video / thu phong: ong tron + nut tron bong, thay ttk.Scale (nut vuong xau). Cung cach dung:
    SeekBar(parent, from_=0, to=1, variable=DoubleVar, command=f(str)); configure(to=...), cget('to'). Bam / keo la tua toi cho do; command chi goi khi nguoi dung keo."""

    def __init__(self, parent, from_=0.0, to=1.0, variable=None, command=None, length=None, height=28, colors=SEEK_COLORS):
        super().__init__(parent, height=height, width=length or 10, bg=_parent_bg(parent), highlightthickness=0, bd=0, cursor="hand2")
        self._lo, self._hi, self._cmd, self._colors = float(from_), float(to), command, colors
        self._var = variable if variable is not None else tk.DoubleVar(self, value=self._lo)
        self._hover = self._drag = self._off = False
        self._h = height
        self.bind("<Button-1>", self._press)
        self.bind("<B1-Motion>", self._move)
        self.bind("<ButtonRelease-1>", lambda e: self._set_state(drag=False))
        self.bind("<Enter>", lambda e: self._set_state(hover=True))
        self.bind("<Leave>", lambda e: self._set_state(hover=False))
        self.bind("<Configure>", lambda e: self._draw())
        self._var.trace_add("write", lambda *a: self._draw())
        self._draw()

    def _set_state(self, hover=None, drag=None):
        if hover is not None:
            self._hover = hover
        if drag is not None:
            self._drag = drag
        self._draw()

    def configure(self, cnf=None, **kw):
        if cnf:
            kw = dict(cnf, **kw)
        redraw = False
        for k in ("to", "from_"):
            if k in kw:
                v = float(kw.pop(k))
                if k == "to":
                    self._hi = v
                else:
                    self._lo = v
                redraw = True
        if "command" in kw:
            self._cmd = kw.pop("command")
        if "variable" in kw:
            self._var = kw.pop("variable")
            self._var.trace_add("write", lambda *a: self._draw())
            redraw = True
        if kw:
            super().configure(**kw)
        if redraw:
            self._draw()
    config = configure

    def cget(self, key):
        if key == "to":
            return self._hi
        if key == "from_":
            return self._lo
        return super().cget(key)

    def state(self, spec=None):
        """Giong ttk: state(['disabled']) khoa (mo di, khong keo duoc), state(['!disabled']) mo lai; khong doi so thi tra ve trang thai."""
        if spec is None:
            return ("disabled",) if self._off else ()
        for item in ([spec] if isinstance(spec, str) else spec):
            if item == "disabled":
                self._off = True
            elif item == "!disabled":
                self._off = False
        self._draw()
        return ("disabled",) if self._off else ()

    def _frac(self):
        try:
            v = float(self._var.get())
        except Exception:
            v = self._lo
        span = self._hi - self._lo
        return 0.0 if span <= 0 else min(1.0, max(0.0, (v - self._lo) / span))

    def _val_at(self, x):
        w = max(self.winfo_width(), 24)
        f = min(1.0, max(0.0, (x - 13) / max(1.0, w - 26)))
        return self._lo + f * (self._hi - self._lo)

    def _apply(self, x):
        v = self._val_at(x)
        self._var.set(v)
        if self._cmd:
            self._cmd(str(v))

    def _press(self, e):
        if self._off:
            return
        self._drag = True
        self._apply(e.x)

    def _move(self, e):
        if self._drag and not self._off:
            self._apply(e.x)

    def _draw(self):
        try:
            self.delete("all")
            w, h = max(self.winfo_width(), 24), max(self.winfo_height(), self._h)
            bg = _parent_bg(self.master)
            if not (isinstance(bg, str) and len(bg) == 7 and bg.startswith("#")):          # ten mau he thong (khong phai #rrggbb): dung mau nen panel
                bg = PANEL
            colors = tuple(mix(c, bg, .7) for c in self._colors) if self._off else self._colors      # bi khoa: mo di
            for sh in seek_shapes(w, h, self._frac(), bg, colors, self._hover and not self._off, self._drag):
                if sh[0] == "rect":
                    self.create_rectangle(sh[1], sh[2], sh[3], sh[4], fill=sh[5], outline="")
                elif sh[0] == "rrect":
                    _, x1, y1, x2, y2, r, fill, out, wd = sh
                    rrect(self, x1, y1, x2, y2, r, fill=fill, outline=out, width=wd)
                else:
                    _, x1, y1, x2, y2, fill, out, wd = sh
                    self.create_oval(x1, y1, x2, y2, fill=fill, outline=out, width=wd)
        except tk.TclError:
            pass


# ------------------------------------------------------------------ thanh cuon bo tron
SCROLL_PAD, SCROLL_MIN = 2.0, 30.0


def scroll_thumb(h, lo, hi, pad=SCROLL_PAD, min_len=SCROLL_MIN):
    """(y_tren, y_duoi) cua nut keo trong thanh cuon cao h, khi nhin thay doan [lo, hi] (0..1) cua noi dung. Nut khong be hon min_len; None neu thay het (khong can cuon)."""
    lo, hi = max(0.0, min(1.0, float(lo))), max(0.0, min(1.0, float(hi)))
    span = hi - lo
    if span >= 0.9999 or h <= 2 * pad + 4:
        return None
    track = h - 2 * pad
    length = max(min(min_len, track), span * track)
    y0 = pad + (lo / max(1e-9, 1.0 - span)) * (track - length)
    return y0, y0 + length


def scroll_fraction(h, y, grab, lo, hi, pad=SCROLL_PAD, min_len=SCROLL_MIN):
    """Keo nut: con tro o y (nut dang duoc cam tai grab px ke tu dinh nut) -> vi tri dau (moveto 0..1) cua noi dung."""
    span = max(0.0, min(1.0, float(hi) - float(lo)))
    track = h - 2 * pad
    length = max(min(min_len, track), span * track)
    room = max(1e-9, track - length)
    f = (y - grab - pad) / room
    return max(0.0, min(1.0, f)) * (1.0 - span)


class RoundScroll(tk.Canvas):
    """Thanh cuon doc BO TRON thay ttk.Scrollbar (nut vuong, xam xit). Dung y het: RoundScroll(parent, command=view.yview); view.configure(yscrollcommand=sb.set);
    sb.pack(side='right', fill='y'). Keo nut hoac bam vao rang de cuon tung trang; thay het noi dung thi chi con ranh mo."""

    def __init__(self, parent, orient="vertical", command=None, width=12):
        super().__init__(parent, width=width, bg=_parent_bg(parent), highlightthickness=0, bd=0)
        self._cmd, self._lo, self._hi = command, 0.0, 1.0
        self._hover = self._drag = False
        self._grab = 0.0
        self.bind("<Button-1>", self._press)
        self.bind("<B1-Motion>", self._move)
        self.bind("<ButtonRelease-1>", lambda e: self._state(drag=False))
        self.bind("<Enter>", lambda e: self._state(hover=True))
        self.bind("<Leave>", lambda e: self._state(hover=False))
        self.bind("<Configure>", lambda e: self._draw())

    def set(self, first, last):
        self._lo, self._hi = float(first), float(last)
        self._draw()

    def get(self):
        return self._lo, self._hi

    def configure(self, cnf=None, **kw):
        if cnf:
            kw = dict(cnf, **kw)
        if "command" in kw:
            self._cmd = kw.pop("command")
        if kw:
            return super().configure(**kw)

    config = configure

    def _state(self, hover=None, drag=None):
        if hover is not None:
            self._hover = hover
        if drag is not None:
            self._drag = drag
        self._draw()

    def _press(self, e):
        h = max(1, self.winfo_height())
        th = scroll_thumb(h, self._lo, self._hi)
        if th is None or not self._cmd:
            return
        if th[0] <= e.y <= th[1]:
            self._drag, self._grab = True, e.y - th[0]
            self._draw()
        else:
            self._cmd("scroll", -1 if e.y < th[0] else 1, "pages")

    def _move(self, e):
        if self._drag and self._cmd:
            self._cmd("moveto", scroll_fraction(max(1, self.winfo_height()), e.y, self._grab, self._lo, self._hi))

    def _draw(self):
        try:
            self.delete("all")
            w, h = max(self.winfo_width(), 6), self.winfo_height()
            bg = _parent_bg(self.master)
            if not (isinstance(bg, str) and len(bg) == 7 and bg.startswith("#")):
                bg = PANEL
            x0, x1 = 2.0, w - 2.0
            rrect(self, x0, 1, x1, h - 1, (x1 - x0) / 2.0, fill=mix(bg, "#000000", .28), outline="")             # ranh
            th = scroll_thumb(h, self._lo, self._hi)
            if th is None:
                return
            col = mix(bg, ACCENT, .85 if self._drag else .55 if self._hover else .30)
            rrect(self, x0, th[0], x1, th[1], (x1 - x0) / 2.0, fill=col, outline="")
            if x1 - x0 > 5 and th[1] - th[0] > 12:                                                                # vet sang nhe o canh tren: nut bong
                rrect(self, x0 + 1.5, th[0] + 1.5, x0 + 1.5 + max(2.0, (x1 - x0) / 3.0), th[1] - 1.5, max(1.0, (x1 - x0) / 6.0), fill=mix(col, "#ffffff", .30), outline="")
        except tk.TclError:
            pass


# ------------------------------------------------------------------ tien do
class Bar(tk.Canvas):
    """Thanh tien do bo tron. set(pct, color=None)."""

    def __init__(self, parent, height=8, color=ACCENT, track=BAR_TRACK):
        super().__init__(parent, height=height, bg=_parent_bg(parent), highlightthickness=0, bd=0)
        self._v, self._color, self._h, self._track = 0.0, color, height, track
        self.bind("<Configure>", lambda e: self._draw())

    def set(self, pct, color=None):
        self._v = max(0.0, min(100.0, float(pct or 0)))
        if color:
            self._color = color
        self._draw()

    def __setitem__(self, key, value):                 # bar["value"] = 40  (nhu ttk.Progressbar, de code cu dung lai)
        if key == "value":
            self.set(value)
        else:
            super().__setitem__(key, value)

    def _draw(self):
        self.delete("all")
        w, h = self.winfo_width(), self._h
        if w < 4:
            return
        rrect(self, 0, 0, w, h, h / 2, fill=self._track, outline="")
        if self._v > 0:
            fw = max(h, w * self._v / 100.0)
            rrect(self, 0, 0, fw, h, h / 2, fill=self._color, outline="")
            if fw > h * 2:
                rrect(self, 2, 1, fw - 2, h / 2, h / 4, fill=mix(self._color, "#ffffff", 0.22), outline="")


def grad_image(w, h, stops=("#2dd4bf", "#38bdf8", "#8b5cf6"), gloss=True):
    """Anh RGBA w x h: thanh bo tron (nua vong 2 dau), to mau chuyen dan qua `stops` tu trai sang phai, co vet sang nhe o nua tren. Vien khu rang cua (lay mau 4x)."""
    from PIL import Image, ImageDraw
    w, h = max(2, int(w)), max(2, int(h))
    cols = []
    for x in range(w):
        t = x / max(1, w - 1) * (len(stops) - 1)
        i = min(len(stops) - 2, int(t)) if len(stops) > 1 else 0
        f = t - i if len(stops) > 1 else 0.0
        c1, c2 = stops[i], stops[min(len(stops) - 1, i + 1)]
        a, b = [int(c1[k:k + 2], 16) for k in (1, 3, 5)], [int(c2[k:k + 2], 16) for k in (1, 3, 5)]
        cols.append(tuple(int(round(a[k] + (b[k] - a[k]) * f)) for k in range(3)))
    row = Image.new("RGB", (w, 1))
    row.putdata(cols)
    img = row.resize((w, h))
    if gloss:
        ramp = Image.linear_gradient("L").resize((w, h))                       # tren 0 -> duoi 255
        img = Image.composite(Image.new("RGB", (w, h), "#ffffff"), img, ramp.point(lambda v: max(0, 74 - v // 2)))
    S = 4
    mask = Image.new("L", (w * S, h * S), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, w * S - 1, h * S - 1], radius=min(w, h) * S / 2, fill=255)
    out = img.convert("RGBA")
    out.putalpha(mask.resize((w, h), Image.LANCZOS))
    return out


def shine_image(base, phase, alpha=120):
    """Anh `base` (RGBA, tu grad_image) co them MOT VET SANG mo chay ngang: phase 0 -> 1 la vet di tu ngoai mep trai qua het thanh toi ngoai mep phai.
    Vet chi tren phan thanh dac (cat theo kenh alpha cua `base` nen khong tran ra goc bo tron). Mau cua thanh giu nguyen ngoai vet."""
    from PIL import Image, ImageChops
    fw, h = base.size
    bw = max(h * 4, int(fw * 0.12))
    prof = Image.new("L", (bw, 1))
    prof.putdata([int(alpha * max(0.0, 1.0 - abs(i - (bw - 1) / 2.0) / (bw / 2.0)) ** 1.5) for i in range(bw)])
    band = prof.resize((bw, h))
    mask = Image.new("L", (fw, h), 0)
    x = int(round(-bw + max(0.0, min(1.0, phase)) * (fw + bw)))
    mask.paste(band, (x, 0))
    a = base.getchannel("A")
    mask = ImageChops.multiply(mask, a)
    rgb = Image.composite(Image.new("RGB", (fw, h), "#ffffff"), base.convert("RGB"), mask)
    out = rgb.convert("RGBA")
    out.putalpha(a)
    return out


class GradBar(tk.Canvas):
    """Thanh tien do BO TRON, to mau chuyen sac (ngoc -> xanh troi -> tim) co vet sang. Dung thay ttk.Progressbar:
    bar["value"] = 40, configure(mode="determinate" / "indeterminate"), cget("mode"), start(ms), stop(). Chua biet % thi vet mau chay qua lai."""
    STOPS = ("#2dd4bf", "#38bdf8", "#8b5cf6")

    SHINE_MS, SHINE_STEP = 1600, 40                                             # vet sang: chay het thanh mat 1,6 giay, ve lai moi 40 ms

    def __init__(self, parent, height=14, stops=None, track=None, shine=False):
        super().__init__(parent, height=height, bg=_parent_bg(parent), highlightthickness=0, bd=0)
        self._v, self._h, self._mode = 0.0, int(height), "determinate"
        self._stops, self._track = tuple(stops or self.STOPS), track or BAR_TRACK
        self._job, self._pos, self._dir, self._img = None, 0.0, 1, None
        self._shine, self._phase, self._sjob, self._base = bool(shine), 0.0, None, None
        self.bind("<Configure>", lambda e: self._draw())

    def __setitem__(self, key, value):
        if key == "value":
            self._v = max(0.0, min(100.0, float(value or 0)))
            self._draw()
        else:
            super().__setitem__(key, value)

    def configure(self, cnf=None, **kw):
        if "mode" in kw:
            self._mode = "indeterminate" if str(kw.pop("mode")) == "indeterminate" else "determinate"
            if self._mode == "determinate":
                self.stop()
            self._draw()
        kw.pop("maximum", None)
        if cnf or kw:
            return super().configure(cnf, **kw)

    config = configure

    def cget(self, key):
        return self._mode if key == "mode" else super().cget(key)

    def start(self, interval=None):
        self.stop()
        self._mode = "indeterminate"
        self._tick()

    def stop(self):
        job, self._job = self._job, None
        if job is not None:
            try:
                self.after_cancel(job)
            except Exception:
                pass
        self._stop_shine()

    def _shining(self):
        """Co can vet sang luc nay khong: bat shine, che do co %, da co %, chua day (day roi thi dung im)."""
        return self._shine and self._mode == "determinate" and 0 < self._v < 100

    def _stop_shine(self):
        job, self._sjob = self._sjob, None
        if job is not None:
            try:
                self.after_cancel(job)
            except Exception:
                pass

    def _shine_tick(self):
        self._sjob = None
        try:
            if not self.winfo_exists() or not self._shining():
                return
            self._phase = (self._phase + self.SHINE_STEP / float(self.SHINE_MS)) % 1.0
            self._draw()
        except tk.TclError:
            self._sjob = None

    def _tick(self):
        try:
            if not self.winfo_exists():
                self._job = None
                return
            self._pos += 0.018 * self._dir
            if self._pos >= 1.0 or self._pos <= 0.0:
                self._pos, self._dir = max(0.0, min(1.0, self._pos)), -self._dir
            self._draw()
            self._job = self.after(30, self._tick)
        except tk.TclError:
            self._job = None

    def _draw(self):
        try:
            w, h = int(self.winfo_width()), self._h
        except (TypeError, ValueError, tk.TclError):
            return
        if w < 4:
            return
        self.delete("all")
        rrect(self, 0, 0, w, h, h / 2, fill=self._track, outline="")
        if self._mode == "indeterminate":
            seg = max(h * 3, int(w * 0.28))
            e = self._pos * self._pos * (3 - 2 * self._pos)                       # chay cham o hai dau
            x, fw = int(e * (w - seg)), seg
        else:
            if self._v <= 0:
                return
            x, fw = 0, int(max(h, w * self._v / 100.0))
        try:
            from PIL import ImageTk
            shining = self._shining()
            key = (fw, h, self._stops)
            if self._mode == "determinate" and (self._base is None or self._base[0] != key):
                self._base = (key, grad_image(fw, h, self._stops))                  # thanh chi doi khi % doi: giu anh nen, moi nhip chi them vet sang
            im = self._base[1] if self._mode == "determinate" else grad_image(fw, h, self._stops)
            if shining:
                im = shine_image(im, self._phase)
            self._img = ImageTk.PhotoImage(im)
            self.create_image(x, 0, anchor="nw", image=self._img)
            if shining and self._sjob is None:
                self._sjob = self.after(self.SHINE_STEP, self._shine_tick)
            elif not shining:
                self._stop_shine()
        except Exception:                                                         # khong co PIL / loi anh: ve to phang
            rrect(self, x, 0, x + fw, h, h / 2, fill=self._stops[1], outline="")


class Strip(tk.Frame):
    """Dai tien do rieng cua MOT tac vu (de nhieu tac vu chay cung luc): ten tac vu, cac chang (chip), thanh %, dong trang thai, nut Dung.
    Gom ca ket qua cuoi (xanh / cam / do)."""

    def __init__(self, parent, stages=(), name="TIẾN ĐỘ", on_stop=None):
        super().__init__(parent, bg=PANEL2, highlightthickness=1, highlightbackground=BORDER)
        self.stages, self.name, self.on_stop = list(stages), name.upper(), on_stop
        top = tk.Frame(self, bg=PANEL2)
        top.pack(fill="x", padx=12, pady=(8, 4))
        self.dot = tk.Canvas(top, width=10, height=10, bg=PANEL2, highlightthickness=0)
        self.dot.pack(side="left", pady=2)
        self.title = tk.Label(top, text=self.name, bg=PANEL2, fg=MUTED, font=(osx.UI, 8, "bold"))
        self.title.pack(side="left", padx=(6, 10))
        self.chips = tk.Frame(top, bg=PANEL2)
        self.chips.pack(side="left")
        self.stopb = Btn(top, "■ Dừng", self._stop, kind="danger", padx=10, pady=1, font=(osx.UI, 8, "bold"), radius=7)
        self.pct = tk.Label(top, text="", bg=PANEL2, fg=TEXT, font=(osx.UI, 10, "bold"))
        self.pct.pack(side="right", padx=(8, 0))
        self.bar = Bar(self, 8)
        self.bar.pack(fill="x", padx=12)
        self.msg = tk.Label(self, text="", bg=PANEL2, fg=MUTED, font=FONTS, anchor="w", justify="left", wraplength=900)
        self.msg.pack(fill="x", padx=12, pady=(5, 8))
        self.bind("<Configure>", lambda e: self.msg.configure(wraplength=max(200, e.width - 30)))
        self._chip = []
        self._build_chips()
        self.reset()

    def _stop(self):
        if self.on_stop:
            self.on_stop()

    def _show_stop(self, on):
        if on and not self.stopb.winfo_ismapped():
            self.stopb.pack(side="right")
        elif not on and self.stopb.winfo_ismapped():
            self.stopb.pack_forget()

    def _build_chips(self):
        for w in self.chips.winfo_children():
            w.destroy()
        self._chip = []
        for _, name in self.stages:
            l = tk.Label(self.chips, text=name, bg=PANEL2, fg=DIM, font=(osx.UI, 8, "bold"), padx=8, pady=1)
            l.pack(side="left", padx=2)
            self._chip.append(l)

    def set_stages(self, stages):
        self.stages = list(stages)
        self._build_chips()

    def _paint_chips(self, pct, done=False):
        cur = -1
        for i, (th, _) in enumerate(self.stages):
            if pct >= th:
                cur = i
        for i, l in enumerate(self._chip):
            if done or i < cur:
                l.configure(bg="#143a2d", fg="#6ee7b7")
            elif i == cur:
                l.configure(bg=BTN_BLUE, fg="#ffffff")
            else:
                l.configure(bg=PANEL2, fg=DIM)

    def _led(self, color):
        self.dot.delete("all")
        self.dot.create_oval(1, 1, 9, 9, fill=color, outline="")

    def reset(self, text="Sẵn sàng."):
        self.bar.set(0, ACCENT)
        self.pct.configure(text="")
        self.title.configure(text="%s · sẵn sàng" % self.name, fg=MUTED)
        self.msg.configure(text=text, fg=MUTED)
        self._led(TRACK_OFF_H)
        self._paint_chips(-1)
        self._show_stop(False)

    def start(self, text="Đang bắt đầu…"):
        self.bar.set(0, ACCENT)
        self.pct.configure(text="0%")
        self.title.configure(text="%s · ĐANG CHẠY" % self.name, fg=ACCENT)
        self.msg.configure(text=text, fg=TEXT)
        self._led(ACCENT)
        self._paint_chips(0)
        self._show_stop(True)
        try:
            self.stopb.configure(state="normal", text="■ Dừng")
        except tk.TclError:
            pass

    def update_to(self, pct, text):
        self.bar.set(pct, ACCENT)
        self.pct.configure(text="%d%%" % int(pct))
        self.title.configure(text="%s · ĐANG CHẠY" % self.name, fg=ACCENT)
        self.msg.configure(text=text, fg=TEXT)
        self._led(ACCENT)
        self._paint_chips(pct)

    def stopping(self):
        self.title.configure(text="%s · ĐANG DỪNG…" % self.name, fg=ORANGE)
        self._led(ORANGE)
        self.stopb.configure(state="disabled")

    def finish(self, ok, text, color):
        self._show_stop(False)
        if ok:
            self.bar.set(100, GREEN)
            self.pct.configure(text="100%")
            self.title.configure(text="%s · HOÀN TẤT ✓" % self.name, fg=GREEN)
            self._paint_chips(101, done=True)
        else:
            self.title.configure(text="%s · DỪNG" % self.name, fg=color)
            self.bar.set(self.bar._v, color)
        self.msg.configure(text=text, fg=color if not ok else TEXT)
        self._led(color)


class JobPill(tk.Frame):
    """Vien thuoc nho o chan trang cho MOT tac vu dang chay: ten, %, thanh mong, nut dung. Nhieu tac vu = nhieu vien."""

    def __init__(self, parent, title, on_stop=None, width=230):
        super().__init__(parent, bg=PANEL2, highlightthickness=1, highlightbackground=BORDER, width=width)
        self.title, self.on_stop = title, on_stop
        top = tk.Frame(self, bg=PANEL2)
        top.pack(fill="x", padx=(10, 4), pady=(5, 3))
        self.dot = tk.Canvas(top, width=8, height=8, bg=PANEL2, highlightthickness=0)
        self.dot.pack(side="left")
        self.lbl = tk.Label(top, text=title, bg=PANEL2, fg=TEXT, font=(osx.UI, 9, "bold"), anchor="w")
        self.lbl.pack(side="left", padx=(6, 6))
        self.xb = Btn(top, "■", self._stop, kind="danger", padx=7, pady=0, font=(osx.UI, 8, "bold"), radius=6)
        self.xb.pack(side="right")
        self.pct = tk.Label(top, text="0%", bg=PANEL2, fg=MUTED, font=(osx.UI, 9, "bold"))
        self.pct.pack(side="right", padx=(6, 6))
        self.bar = Bar(self, 4)
        self.bar.pack(fill="x", padx=10, pady=(0, 7))
        self._led(ACCENT)

    def _led(self, color):
        self.dot.delete("all")
        self.dot.create_oval(0, 0, 8, 8, fill=color, outline="")

    def _stop(self):
        if self.on_stop:
            self.on_stop()

    def set(self, pct, color=ACCENT):
        self.bar.set(pct, color)
        self.pct.configure(text="%d%%" % int(pct))

    def waiting(self, text="chờ…"):
        self.pct.configure(text=text)
        self._led(ORANGE)

    def stopping(self):
        self.pct.configure(text="đang dừng…", fg=ORANGE)
        self._led(ORANGE)
        self.xb.configure(state="disabled")


# ------------------------------------------------------------------ the muc
def owns_wheel(root, e):
    """Con tro dang tren danh sach dang mo / bang / o chu co thanh cuon rieng -> lan cuon chuot chi danh cho no (chon giong, cuon danh sach...), KHONG cuon ca trang.
    Chi rieng o chu / danh sach da het cho cuon (dang o dau / cuoi) thi nhuong cho trang cuon."""
    try:
        w = root.winfo_containing(e.x_root, e.y_root)
    except KeyError:                                   # tk: con tro dang tren danh sach tha xuong (popdown) cua Combobox
        return True
    except Exception:
        return False
    if w is None:
        return False
    if isinstance(w, (tk.Text, tk.Listbox)):
        try:
            a, b = w.yview()
        except Exception:
            return True
        return not ((e.delta > 0 and a <= 0.0) or (e.delta < 0 and b >= 1.0))
    return isinstance(w, (ttk.Treeview, tk.Scale))


def card(parent, number, title, hint=""):
    """The co vien + tieu de co huy hieu so. Tra ve khung noi dung ben trong."""
    outer = tk.Frame(parent, bg=BG)
    outer.pack(fill="x", padx=18, pady=7)
    f = tk.Frame(outer, bg=PANEL, highlightbackground=PANEL_BORDER, highlightthickness=1)
    f.pack(fill="x")
    head = tk.Frame(f, bg=PANEL)
    head.pack(fill="x", padx=16, pady=(12, 0))
    if number:
        b = tk.Canvas(head, width=26, height=26, bg=PANEL, highlightthickness=0)
        b.create_oval(1, 1, 25, 25, fill=BTN_BLUE, outline="")
        b.create_text(13, 13, text=str(number), fill="#ffffff", font=(osx.UI, 10, "bold"))
        b.pack(side="left")
    tk.Label(head, text=title, bg=PANEL, fg=TEXT, font=(osx.UI, 11, "bold")).pack(side="left", padx=(10 if number else 0, 0))
    if hint:
        tk.Label(head, text=hint, bg=PANEL, fg=MUTED, font=FONTS).pack(side="left", padx=12)
    body = tk.Frame(f, bg=PANEL)
    body.pack(fill="x", padx=16, pady=(8, 14))
    return body


def label(parent, text, fg=TEXT, font=FONT, **kw):
    return tk.Label(parent, text=text, fg=fg, bg=_parent_bg(parent), font=font, **kw)


def entry(parent, var, width=None, font=FONT):
    e = tk.Entry(parent, textvariable=var, width=width, bg=INPUT, fg=TEXT, insertbackground=TEXT, relief="flat", font=font, insertwidth=2,
                 highlightthickness=1, highlightbackground=BORDER, highlightcolor=ACCENT, selectbackground=ACCENT, selectforeground="#ffffff",
                 disabledbackground=INPUT, disabledforeground=DIM)
    e.bind("<Enter>", lambda ev: e.configure(highlightbackground=BORDER_HI) if e is not e.focus_get() else None)
    e.bind("<Leave>", lambda ev: e.configure(highlightbackground=BORDER))
    return e


def textbox(parent, **kw):
    kw.setdefault("font", (osx.UI, 11))
    return tk.Text(parent, bg=INPUT, fg=TEXT, insertbackground=TEXT, relief="flat", highlightthickness=1, highlightbackground=BORDER, highlightcolor=ACCENT,
                   selectbackground=ACCENT, selectforeground="#ffffff", padx=10, pady=8, **kw)


def separator(parent, pady=(10, 0)):
    tk.Frame(parent, bg=BORDER, height=1).pack(fill="x", pady=pady)


# ------------------------------------------------------------------ trang cuon doc cho cong cu nhung
class VScroll(tk.Frame):
    """Khung cuon doc cho trang cua mot cong cu: dat noi dung vao .body. Con lan chuot cuon trang khi con tro nam trong trang
    (tru khi con tro dang tren o chon / danh sach / bang tu cuon). Chuong trinh chu goi on_wheel(e) cho tab dang mo (xem App._wheel)."""

    def __init__(self, parent, bg=BG, fill_height=False):
        super().__init__(parent, bg=bg)
        self.fill_height = fill_height                     # True: noi dung KHONG thap hon khung nhin -> mot o con (pack expand) tu gian ra lap day cho trong; chi khi cua so qua thap moi hien thanh cuon trang
        self.cv = tk.Canvas(self, bg=bg, highlightthickness=0, bd=0)
        self.sb = RoundScroll(self, command=self.cv.yview)
        self.cv.configure(yscrollcommand=self._on_scroll)
        self.sb.pack(side="right", fill="y")
        self.cv.pack(side="left", fill="both", expand=True)
        self.body = tk.Frame(self.cv, bg=bg)
        self._win = self.cv.create_window((0, 0), window=self.body, anchor="nw")
        self.body.bind("<Configure>", lambda e: (self._fit_h(), self.cv.configure(scrollregion=self.cv.bbox("all"))))
        self.cv.bind("<Configure>", lambda e: (self.cv.itemconfigure(self._win, width=e.width), self._fit_h()))

    def _fit_h(self):
        """fill_height: chieu cao khung noi dung = max(khung nhin, chieu cao can thiet cua noi dung)."""
        if not self.fill_height:
            return
        try:
            h = max(self.cv.winfo_height(), self.body.winfo_reqheight())
            if int(float(self.cv.itemcget(self._win, "height") or 0)) != h:
                self.cv.itemconfigure(self._win, height=h)
        except Exception:
            pass

    def _on_scroll(self, a, b):
        self.sb.set(a, b)
        if float(a) <= 0.0 and float(b) >= 1.0:          # noi dung vua khung: giau thanh cuon cho gon
            self.sb.pack_forget()
        elif not self.sb.winfo_ismapped():
            self.sb.pack(side="right", fill="y", before=self.cv)

    def on_wheel(self, e):
        try:
            if owns_wheel(self, e):
                return
            a, b = self.cv.yview()
            if a <= 0.0 and b >= 1.0:
                return
            self.cv.yview_scroll(int(-1 * (e.delta / 120)), "units")
        except Exception:
            pass

    def to_top(self):
        self.cv.yview_moveto(0)


def tree(parent, cols, height, selectmode="extended"):
    """Bang (ttk.Treeview) dung kieu chung + thanh cuon. cols = [(khoa, tieu de, rong, can le, co gian)]. Tra ve (treeview, thanh cuon) - tu pack."""
    tv = ttk.Treeview(parent, columns=[c[0] for c in cols], show="headings", height=height, selectmode=selectmode, style="Tool.Treeview")
    for k, t, w, a, st in cols:
        tv.heading(k, text=t)
        tv.column(k, width=w, anchor=a, stretch=st)
    sb = RoundScroll(parent, command=tv.yview)
    tv.configure(yscrollcommand=sb.set)
    return tv, sb


# ------------------------------------------------------------------ ttk + cua so
def protect_selector_wheel(root):
    """Closed selectors never consume wheel gestures; their open Listbox still scrolls."""
    for klass in ("TCombobox","TSpinbox","Spinbox"):
        patterns=root.tk.splitlist(root.tk.call("bind",klass))
        for pattern in patterns:
            p=str(pattern).lower()
            if "mousewheel" in p or "touchpadscroll" in p or p.endswith(("-4>","-5>")) and "button" in p:
                root.tk.call("bind",klass,pattern,"")


def setup_style(root):
    st = ttk.Style(root)
    protect_selector_wheel(root)
    try:
        st.theme_use("clam")
    except tk.TclError:
        pass
    # o chon / o so ttk dung chung cho cac tab: nen mui ten trung mau o (khong con o xam vuong), mui ten sang len khi re chuot, vien doi mau khi chon
    st.configure("TCombobox", fieldbackground=INPUT, background=INPUT, foreground=TEXT, arrowcolor=MUTED, bordercolor=BORDER, lightcolor=INPUT, darkcolor=INPUT,
                 padding=(8, 5, 4, 5), arrowsize=14, relief="flat", focuscolor=INPUT)
    st.map("TCombobox", fieldbackground=[("readonly", INPUT), ("disabled", INPUT)], foreground=[("readonly", TEXT), ("disabled", DIM)],
           selectbackground=[("readonly", INPUT)], selectforeground=[("readonly", TEXT)], background=[("active", INPUT), ("pressed", INPUT), ("readonly", INPUT)],
           bordercolor=[("focus", ACCENT), ("active", BORDER_HI)], lightcolor=[("focus", INPUT), ("active", INPUT)], darkcolor=[("focus", INPUT), ("active", INPUT)],
           arrowcolor=[("active", TEXT), ("pressed", TEXT), ("disabled", DIM)])
    st.configure("TSpinbox", fieldbackground=INPUT, background=INPUT, foreground=TEXT, arrowcolor=MUTED, bordercolor=BORDER, lightcolor=INPUT, darkcolor=INPUT,
                 padding=(8, 5, 2, 5), arrowsize=12, relief="flat")
    st.map("TSpinbox", fieldbackground=[("readonly", INPUT), ("disabled", INPUT)], foreground=[("disabled", DIM)], background=[("active", INPUT), ("pressed", INPUT)],
           bordercolor=[("focus", ACCENT), ("active", BORDER_HI)], arrowcolor=[("active", TEXT), ("pressed", TEXT), ("disabled", DIM)])
    for o in ("Vertical", "Horizontal"):
        n = o + ".TScrollbar"
        st.configure(n, background=SCROLL, troughcolor=BG, bordercolor=BG, lightcolor=SCROLL, darkcolor=SCROLL, arrowcolor=MUTED, gripcount=0, arrowsize=11, relief="flat")
        st.map(n, background=[("active", SCROLL_H), ("pressed", ACCENT)], lightcolor=[("active", SCROLL_H)], darkcolor=[("active", SCROLL_H)])
    # bang / danh sach dung chung cho cac cong cu nhung (ten rieng "Tool.Treeview": khong dong vao Treeview cua tab Dich / Lay sub)
    st.configure("Tool.Treeview", background=INPUT, fieldbackground=INPUT, foreground=TEXT, rowheight=26, borderwidth=0, relief="flat", font=FONT)
    st.configure("Tool.Treeview.Heading", background=SOFT, foreground=TEXT, relief="flat", font=FONTB, padding=5)
    st.map("Tool.Treeview.Heading", background=[("active", SOFT_H)])
    st.map("Tool.Treeview", background=[("selected", BTN_P)], foreground=[("selected", "#ffffff")])
    st.layout("Tool.Treeview", [("Treeview.treearea", {"sticky": "nswe"})])
    root.option_add("*TCombobox*Listbox.background", PANEL2)
    root.option_add("*TCombobox*Listbox.foreground", TEXT)
    root.option_add("*TCombobox*Listbox.selectBackground", ACCENT)
    root.option_add("*TCombobox*Listbox.selectForeground", "#ffffff")
    root.option_add("*TCombobox*Listbox.font", FONT)
    root.option_add("*TCombobox*Listbox.borderWidth", 0)             # danh sach tha xuong: khong vien 3D, khong net dut quanh dong chon
    root.option_add("*TCombobox*Listbox.relief", "flat")
    root.option_add("*TCombobox*Listbox.highlightThickness", 0)
    root.option_add("*TCombobox*Listbox.activeStyle", "none")
    st.configure("ComboboxPopdownFrame", background=BORDER_HI, bordercolor=BORDER_HI, lightcolor=BORDER_HI, darkcolor=BORDER_HI, borderwidth=1, relief="solid")
    root.option_add("*Font", FONT)
    return st


def dark_titlebar(win):
    """Thanh tieu de toi mau tren Windows 10/11 (khong co tac dung o he khac)."""
    if not sys.platform.startswith("win"):
        return
    try:
        import ctypes
        win.update_idletasks()
        hwnd = ctypes.windll.user32.GetParent(win.winfo_id())
        v = ctypes.c_int(1)
        for attr in (20, 19):
            if ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, attr, ctypes.byref(v), ctypes.sizeof(v)) == 0:
                break
    except Exception:
        pass


def logo(parent, size=44, bg=BG):
    """Bieu tuong: o vuong bo goc chuyen mau xanh -> tim, cac vach song am trang."""
    cv = tk.Canvas(parent, width=size, height=size, bg=bg, highlightthickness=0)
    r = size * 0.26
    for i in range(size):                                        # moi dong ngang 1 mau; thu hep hai dau o 4 goc de bo tron
        d = min(i + 0.5, size - i - 0.5)
        inset = (r - (r * r - (r - d) ** 2) ** 0.5) if d < r else 0.0
        cv.create_line(inset, i, size - inset, i, fill=mix(ACCENT, VIOLET, i / max(1, size - 1)))
    hs = (0.22, 0.45, 0.70, 0.45, 0.30, 0.55, 0.22)
    n = len(hs)
    bw = size * 0.065
    gap = (size * 0.64 - n * bw) / (n - 1)
    x = size * 0.18
    for h in hs:
        hh = size * h * 0.9
        rrect(cv, x, size / 2 - hh / 2, x + bw, size / 2 + hh / 2, bw / 2, fill="#ffffff", outline="")
        x += bw + gap
    return cv


# ------------------------------------------------------------------ thanh ben (menu chuc nang)
class NavItem(tk.Frame):
    """Muc o thanh ben trai: vach mau ben trai khi dang chon, doi mau khi re chuot, cham xanh khi chuc nang do dang chay."""
    BG_ACTIVE, BG_HOVER = NAV_ACTIVE, NAV_HOVER

    def __init__(self, parent, text, command, base=PANEL):
        super().__init__(parent, bg=base, cursor="hand2")
        self.base, self.command, self.active, self._hover = base, command, False, False
        self.bar = tk.Frame(self, width=3, bg=base)
        self.bar.pack(side="left", fill="y")
        self.lb = tk.Label(self, text=text, bg=base, fg=TEXT, font=FONT, anchor="w", padx=14, pady=9, cursor="hand2")
        self.lb.pack(side="left", fill="x", expand=True)
        self.dot = tk.Label(self, text="", bg=base, fg=GREEN, font=FONTS, padx=10, cursor="hand2")
        self.dot.pack(side="right")
        for w in (self, self.lb, self.dot):
            w.bind("<Enter>", lambda e: self._set_hover(True))
            w.bind("<Leave>", lambda e: self._set_hover(False))
            w.bind("<Button-1>", lambda e: self.command())

    def _set_hover(self, b):
        self._hover = b
        self._paint()

    def set_active(self, b):
        self.active = bool(b)
        self._paint()

    def set_compact(self, on):
        """Thanh ben thu gon: chi con bieu tuong (chu dau cua nhan), giua o."""
        full = getattr(self, "_full", None) or self.lb.cget("text")
        self._full, self._compact = full, bool(on)
        icon = full.split()[0] if full.split() else full
        self.lb.configure(text=icon if on else full, anchor="center" if on else "w", padx=0 if on else 14)
        self._paint()
        if on:
            self.dot.pack_forget()
        elif not self.dot.winfo_manager():
            self.dot.pack(side="right")

    def set_busy(self, b):
        self.dot.configure(text="●  đang chạy" if b else "", fg=GREEN)

    def _paint(self):
        bg = self.BG_ACTIVE if self.active else (self.BG_HOVER if self._hover else self.base)
        for w in (self, self.lb, self.dot):
            w.configure(bg=bg)
        self.bar.configure(bg=ACCENT if self.active else bg)
        big = (osx.UI, 15) if getattr(self, "_compact", False) else None              # thanh ben thu gon: bieu tuong to hon
        self.lb.configure(fg="#ffffff" if self.active else TEXT, font=big or (FONTB if self.active else FONT))
