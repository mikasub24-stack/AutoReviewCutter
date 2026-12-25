# -*- coding: utf-8 -*-
"""Nhieu dong thoi gian (Multi-Timeline) trong mot ban dung Edit: tao, chuyen, doi ten, keo tha sap xep, ghim, dong nhanh cac tab chua ghim.
Moi tab giu rieng ban dung (clip / tieng / lop), vach phat, muc phong timeline va lich su Hoan tac. Tab an chi la du lieu (khong ve, khong
giai ma khung hinh, khong mo luong phat) nen khong ton RAM / GPU cho hinh anh.
Phan thuan (khong Tk) o tren de kiem thu; thanh tab (Tk) o duoi."""
import copy

BASE = "Dòng thời gian"
TAB_KEYS = ("name", "pinned")


def new_tab(name, p=None, pinned=False):
    """Tab an: p = ban dung (dict). Tab dang mo giu p=None vi ban dung song nam o page.p."""
    return {"name": str(name), "pinned": bool(pinned), "p": p, "undo": [], "redo": [], "t": 0., "tzoom": 1., "tleft": 0.}


def unique_name(tabs, base=BASE):
    names = {t["name"] for t in tabs}
    n = 1
    while "%s %d" % (base, n) in names:
        n += 1
    return "%s %d" % (base, n)


def blank_project(like=None):
    like = like or {}
    return {"clips": [], "audio": [], "layers": [], "size": like.get("size"), "fps": like.get("fps", 30), "source_gain": .25}


def has_content(p):
    return bool(p and (p.get("clips") or p.get("audio") or p.get("layers")))


def pack_doc(active_p, tabs, i):
    """Tep ban dung: ban dung cua tab dang mo o goc (giu dinh dang cu, ban cu van mo duoc) + "timelines" = moi tab (tab dang mo chi ghi ten / ghim)."""
    d = dict(active_p)
    d["version"] = 1
    if len(tabs) > 1 or (tabs and (tabs[0]["name"] != BASE + " 1" or tabs[0]["pinned"])):
        rows = []
        for k, t in enumerate(tabs):
            row = {"name": t["name"], "pinned": bool(t["pinned"])}
            if k == i:
                row["active"] = True
            else:
                row["p"] = t["p"]
            rows.append(row)
        d["timelines"] = rows
    return d


def unpack_doc(d):
    """Tep ban dung -> (ban dung tab dang mo, danh sach tab, chi so tab dang mo). Tep cu (khong co "timelines") = mot tab."""
    d = dict(d)
    rows = d.pop("timelines", None)
    for k in ("version", "src"):
        d.pop(k, None)
    if not isinstance(rows, list) or not rows:
        return d, [new_tab(BASE + " 1")], 0
    tabs, active = [], None
    for row in rows:
        if not isinstance(row, dict):
            continue
        if row.get("active") and active is None:
            active = len(tabs)
            tabs.append(new_tab(row.get("name") or BASE, None, row.get("pinned")))
        elif isinstance(row.get("p"), dict):
            tabs.append(new_tab(row.get("name") or BASE, row["p"], row.get("pinned")))
    if active is None:
        active = 0
        tabs.insert(0, new_tab(BASE + " 1"))
    return d, tabs, active


def check_rows(d, check):
    """Kiem tra ban dung cua tung tab an bang ham `check` (nem ValueError neu sai)."""
    for row in d.get("timelines") or ():
        if isinstance(row, dict) and "p" in row:
            q = dict(row["p"])
            q["version"] = 1
            check(q)


def move(tabs, src, dst, active):
    """Keo tab src toi vi tri dst -> (tabs moi, chi so moi cua tab dang mo)."""
    n = len(tabs)
    if not (0 <= src < n):
        return tabs, active
    dst = max(0, min(n - 1, dst))
    if src == dst:
        return tabs, active
    out = list(tabs)
    t = out.pop(src)
    out.insert(dst, t)
    keep = tabs[active]
    return out, next(k for k, x in enumerate(out) if x is keep)


def close_one(tabs, i, active):
    """Dong tab i (tab ghim / tab cuoi cung khong dong) -> (tabs, active moi) hoac None neu khong dong duoc."""
    if len(tabs) <= 1 or not (0 <= i < len(tabs)) or tabs[i]["pinned"]:
        return None
    out = tabs[:i] + tabs[i + 1:]
    if i < active:
        active -= 1
    elif i == active:
        active = min(i, len(out) - 1)
    return out, active


def close_unpinned(tabs, active):
    """Dong nhanh moi tab chua ghim, tru tab dang mo -> (tabs, active, so tab da dong)."""
    keep = [t for k, t in enumerate(tabs) if t["pinned"] or k == active]
    cur = tabs[active]
    return keep, next(k for k, x in enumerate(keep) if x is cur), len(tabs) - len(keep)


def drop_index(xs, x):
    """Toa do giua cac tab [(x0, x1), ...] + vi tri chuot x -> chi so dat tab khi tha."""
    for k, (a, b) in enumerate(xs):
        if x < (a + b) / 2:
            return k
    return max(0, len(xs) - 1)


def clone_project(p):
    return copy.deepcopy(p)


# ---------------- thanh tab (Tk) ----------------
class Strip:
    """Thanh tab phia tren timeline. page phai co: tl_tabs, tl_i, tl_switch(i), tl_new(), tl_rename(i), tl_pin(i), tl_close(i), tl_close_unpinned(), tl_move(a, b), tl_duplicate(i)."""

    def __init__(self, parent, page):
        import tkinter as tk
        import theme as T
        self.tk, self.T, self.page = tk, T, page
        c = dict(BG=T.BG, PANEL=T.PANEL, PANEL2=T.PANEL2, TEXT=T.TEXT, MUTED=T.MUTED, ACCENT=T.ACCENT)
        c.update(getattr(page, "UI_COLORS", None) or {})
        self.c = c
        self.frame = tk.Frame(parent, bg=c["PANEL"])
        self.row = tk.Frame(self.frame, bg=c["PANEL"])
        self.row.pack(side="left", fill="x")
        self.add = tk.Label(self.frame, text=" ＋ ", bg=c["PANEL2"], fg=c["TEXT"], font=T.FONTB, cursor="hand2", padx=4, pady=2)
        self.add.pack(side="left", padx=(4, 0))
        self.add.bind("<Button-1>", lambda e: page.tl_new())
        self.more = tk.Label(self.frame, text=" ⋯ ", bg=c["PANEL"], fg=c["MUTED"], font=T.FONTB, cursor="hand2", padx=4, pady=2)
        self.more.pack(side="left", padx=(2, 0))
        self.more.bind("<Button-1>", lambda e: self._menu(e, page.tl_i))
        self.cells = []
        self._drag = None

    anchor = None                              # thanh ngay duoi (de hien lai dung cho)
    _kw = None

    def pack(self, **kw):
        self._kw = kw
        self.frame.pack(**kw)

    def _show(self, on):
        """Chi co mot dong thoi gian (chua ghim) thi an ca hang cho gon, nhu CapCut; tu hai tro len moi hien."""
        if self._kw is None:
            return
        if not on:
            self.frame.pack_forget()
        elif not self.frame.winfo_manager():
            kw = dict(self._kw)
            if self.anchor is not None:
                kw["before"] = self.anchor
            self.frame.pack(**kw)

    def draw(self):
        tk, T, page, c = self.tk, self.T, self.page, self.c
        self._show(len(page.tl_tabs) > 1 or any(t["pinned"] for t in page.tl_tabs))
        for w in self.row.winfo_children():
            w.destroy()
        self.cells = []
        for k, t in enumerate(page.tl_tabs):
            on = k == page.tl_i
            cell = tk.Frame(self.row, bg=c["ACCENT"] if on else c["PANEL2"], padx=0, pady=0)
            cell.pack(side="left", padx=(0, 3))
            inner = tk.Frame(cell, bg=c["PANEL2"] if on else c["PANEL"])
            inner.pack(pady=(0, 2))                                   # vach mau duoi tab dang mo (kieu CapCut)
            lab = tk.Label(inner, text=("📌 " if t["pinned"] else "") + t["name"], bg=inner["bg"], fg=c["TEXT"] if on else c["MUTED"],
                           font=T.FONTB if on else T.FONTS, padx=8, pady=2, cursor="hand2")
            lab.pack(side="left")
            widgets = [cell, inner, lab]
            if not t["pinned"] and len(page.tl_tabs) > 1:
                x = tk.Label(inner, text="✕", bg=inner["bg"], fg=c["MUTED"], font=T.FONTS, padx=4, cursor="hand2")
                x.pack(side="left")
                x.bind("<Button-1>", lambda e, i=k: (page.tl_close(i), "break")[1])
            for w in widgets:
                w.bind("<ButtonPress-1>", lambda e, i=k: self._press(e, i))
                w.bind("<B1-Motion>", self._motion)
                w.bind("<ButtonRelease-1>", self._release)
                w.bind("<Double-1>", lambda e, i=k: page.tl_rename(i))
                w.bind("<Button-3>", lambda e, i=k: self._menu(e, i))
                w.bind("<Button-2>", lambda e, i=k: page.tl_close(i))         # nut giua chuot: dong nhanh (tab chua ghim)
            self.cells.append(cell)

    def _press(self, e, i):
        self._drag = (i, e.x_root, False)

    def _motion(self, e):
        if self._drag and abs(e.x_root - self._drag[1]) > 8:
            self._drag = (self._drag[0], self._drag[1], True)

    def _release(self, e):
        d, self._drag = self._drag, None
        if not d:
            return
        i, _, moved = d
        if not moved:
            if i != self.page.tl_i:
                self.page.tl_switch(i)
            return
        xs = []
        for c in self.cells:
            try:
                a = c.winfo_rootx()
                xs.append((a, a + c.winfo_width()))
            except self.tk.TclError:
                return
        self.page.tl_move(i, drop_index(xs, e.x_root))

    def _menu(self, e, i):
        tk, page = self.tk, self.page
        if not (0 <= i < len(page.tl_tabs)):
            return
        t = page.tl_tabs[i]
        m = page._new_menu()
        m.add_command(label="Mở", command=lambda: page.tl_switch(i))
        m.add_command(label="Đổi tên…", command=lambda: page.tl_rename(i))
        m.add_command(label="Bỏ ghim" if t["pinned"] else "Ghim", command=lambda: page.tl_pin(i))
        m.add_command(label="Nhân bản", command=lambda: page.tl_duplicate(i))
        m.add_separator()
        m.add_command(label="Đóng", command=lambda: page.tl_close(i), state="disabled" if t["pinned"] or len(page.tl_tabs) <= 1 else "normal")
        m.add_command(label="Đóng nhanh các tab chưa ghim", command=page.tl_close_unpinned)
        m.add_separator()
        m.add_command(label="Dòng thời gian mới", command=page.tl_new)
        try:
            m.tk_popup(e.x_root, e.y_root)
        finally:
            m.grab_release()
