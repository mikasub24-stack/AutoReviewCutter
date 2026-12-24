# -*- coding: utf-8 -*-
"""Nhieu du an Edit (kieu tab du an): «＋ Dự án mới» mo du an moi ngay canh, moi du an co nut ✕ xoa (hoi lai truoc khi xoa).
Moi du an la mot tep ban dung (~/AutoStudioData/edit_projects/<ma>.autoedit.json, gom ca cac dong thoi gian); danh sach + du an dang mo o index.json.
Xoa du an: tep duoc chuyen sang edit_backups (lay lai duoc), khong xoa video / giong / anh goc."""
import json
import os
import shutil
import time
import uuid
from pathlib import Path

BASE = "Dự án"


def folder(root=None):
    if root:
        return Path(root)
    import appinfo
    return Path(os.path.expanduser("~")) / appinfo.DATA_DIR / "edit_projects"


class Projects:
    def __init__(self, root=None):
        self.dir = folder(root)
        self.items, self.cur = [], None
        self.load()

    # ---- danh sach
    def load(self):
        try:
            d = json.loads((self.dir / "index.json").read_text(encoding="utf-8"))
            self.items = [dict(id=str(x["id"]), name=str(x.get("name") or BASE)) for x in d.get("items", []) if isinstance(x, dict) and x.get("id")]
            self.cur = d.get("current")
        except Exception:
            self.items, self.cur = [], None
        if self.cur not in [x["id"] for x in self.items]:
            self.cur = self.items[0]["id"] if self.items else None

    def save(self):
        try:
            self.dir.mkdir(parents=True, exist_ok=True)
            tmp = self.dir / "index.tmp"
            tmp.write_text(json.dumps(dict(items=self.items, current=self.cur), ensure_ascii=False), encoding="utf-8")
            os.replace(tmp, self.dir / "index.json")
            return True
        except OSError:
            return False

    def path(self, pid):
        return self.dir / ("%s.autoedit.json" % pid)

    def name_of(self, pid):
        return next((x["name"] for x in self.items if x["id"] == pid), BASE)

    def unique_name(self):
        names = {x["name"] for x in self.items}
        n = 1
        while "%s %d" % (BASE, n) in names:
            n += 1
        return "%s %d" % (BASE, n)

    def ensure(self):
        """Lan dau: tao «Dự án 1» cho ban dung dang mo."""
        if not self.items:
            self.add()
        return self.cur

    def add(self, name=None, after=None):
        pid = uuid.uuid4().hex[:12]
        row = dict(id=pid, name=name or self.unique_name())
        at = next((k + 1 for k, x in enumerate(self.items) if x["id"] == after), len(self.items))
        self.items.insert(at, row)
        self.cur = pid
        self.save()
        return pid

    def rename(self, pid, name):
        for x in self.items:
            if x["id"] == pid and name.strip():
                x["name"] = name.strip()[:60]
        self.save()

    # ---- noi dung
    def write(self, pid, doc):
        try:
            self.dir.mkdir(parents=True, exist_ok=True)
            p = self.path(pid)
            tmp = p.with_suffix(".tmp")
            tmp.write_text(json.dumps(doc, ensure_ascii=False), encoding="utf-8")
            os.replace(tmp, p)
            return True
        except OSError:
            return False

    def read(self, pid):
        try:
            return json.loads(self.path(pid).read_text(encoding="utf-8"))
        except Exception:
            return None

    def remove(self, pid, backups=None):
        """Bo du an khoi danh sach; tep chuyen sang edit_backups. Tra ve du an mo tiep theo (None neu het)."""
        k = next((i for i, x in enumerate(self.items) if x["id"] == pid), None)
        if k is None:
            return self.cur
        src = self.path(pid)
        if src.is_file():
            try:
                dst = Path(backups) if backups else self.dir.parent / "edit_backups"
                dst.mkdir(parents=True, exist_ok=True)
                shutil.move(str(src), str(dst / time.strftime("Du-an-da-xoa-%Y%m%d-%H%M%S.autoedit.json")))
            except OSError:
                try:
                    src.unlink()
                except OSError:
                    pass
        self.items.pop(k)
        if self.cur == pid:
            self.cur = self.items[min(k, len(self.items) - 1)]["id"] if self.items else None
        self.save()
        return self.cur


class Bar:
    """Thanh tab du an tren cung (giua thanh tren): [Dự án 1 ✕] [Dự án 2 ✕] [＋ Dự án mới]."""

    def __init__(self, parent, page, colors):
        import tkinter as tk
        self.tk, self.page, self.c = tk, page, colors
        self.frame = tk.Frame(parent, bg=colors["PANEL"])
        self.row = tk.Frame(self.frame, bg=colors["PANEL"])
        self.row.pack(side="left")
        self.add = tk.Label(self.frame, text="＋ Dự án mới", bg=colors["PANEL2"], fg=colors["TEXT"], font=colors["FONTB"], padx=8, pady=3, cursor="hand2")
        self.add.pack(side="left", padx=(6, 0))
        self.add.bind("<Button-1>", lambda e: page.project_new())

    def pack(self, **kw):
        self.frame.pack(**kw)

    def draw(self):
        tk, c, page = self.tk, self.c, self.page
        for w in self.row.winfo_children():
            w.destroy()
        prj = page.projects
        for x in prj.items:
            on = x["id"] == prj.cur
            cell = tk.Frame(self.row, bg=c["ACCENT"] if on else c["PANEL"])
            cell.pack(side="left", padx=(0, 3))
            inner = tk.Frame(cell, bg=c["PANEL2"] if on else c["PANEL"])
            inner.pack(pady=(0, 2))
            lab = tk.Label(inner, text=x["name"], bg=inner["bg"], fg=c["TEXT"] if on else c["MUTED"], font=c["FONTB"] if on else c["FONTS"], padx=8, pady=3, cursor="hand2")
            lab.pack(side="left")
            xb = tk.Label(inner, text="✕", bg=inner["bg"], fg=c["MUTED"], font=c["FONTS"], padx=5, cursor="hand2")
            xb.pack(side="left")
            xb.bind("<Button-1>", lambda e, pid=x["id"]: (page.project_delete(pid), "break")[1])
            for w in (cell, inner, lab):
                w.bind("<Button-1>", lambda e, pid=x["id"]: page.project_open(pid))
                w.bind("<Double-1>", lambda e, pid=x["id"]: page.project_rename(pid))
