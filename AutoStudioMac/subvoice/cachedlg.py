# -*- coding: utf-8 -*-
"""Hop thoai 'Quan ly cache': bang tich chon, dung luong, so file, xoa muc da chon."""
import os, queue, threading
import osx
import tkinter as tk
from tkinter import ttk, messagebox, filedialog

from . import cachemgr, store
from .memory import fmt_size
from . import hosttheme
from .ui import *

WARN = {"login": "hồ sơ đăng nhập (sẽ phải đăng nhập lại)", "work": "dữ liệu làm việc (mất bản dịch / chữ đã sửa tay trong bộ nhớ)", "model": "model AI (phải tải lại)"}


class CacheDialog(tk.Toplevel):
    def __init__(self, master, on_change=None):
        super().__init__(master)
        self.title("Quản lý cache")
        self.configure(bg=BG)
        self.geometry("900x640")
        self.minsize(760, 520)
        self.on_change = on_change
        self.q = queue.Queue()
        self.items, self.sizes, self.checked, self.iid_item = [], {}, set(), {}
        self.v_hide = tk.BooleanVar(value=True)
        self.v_hide.trace_add("write", lambda *a: self.render())
        tk.Label(self, text="🧹  Quản lý cache", bg=BG, fg=TEXT, font=(osx.UI, 14, "bold")).pack(anchor="w", padx=16, pady=(14, 0))
        tk.Label(self, text="Cache là tệp app tự tạo lại được — xoá KHÔNG mất tệp SRT đã lưu hay cấu hình. Nên xoá khi không có việc nào đang chạy. Bấm đúp một dòng để mở thư mục của nó.",
                 bg=BG, fg=MUTED, font=FONTS, wraplength=860, justify="left").pack(anchor="w", padx=16, pady=(2, 0))
        tk.Label(self, text="  ".join("%s %s" % (v[0], v[1]) for v in cachemgr.KINDS.values()), bg=BG, fg=MUTED, font=FONTS).pack(anchor="w", padx=16, pady=(4, 6))

        wrap = tk.Frame(self, bg=BG)
        wrap.pack(fill="both", expand=True, padx=16)
        self.tree = ttk.Treeview(wrap, columns=("size", "files"), selectmode="browse")
        self.tree.heading("#0", text="Mục cache", anchor="w")
        self.tree.heading("size", text="Dung lượng", anchor="e")
        self.tree.heading("files", text="Số file", anchor="e")
        self.tree.column("#0", width=520, stretch=True)
        self.tree.column("size", width=120, anchor="e", stretch=False)
        self.tree.column("files", width=100, anchor="e", stretch=False)
        ys = ttk.Scrollbar(wrap, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=ys.set)
        self.tree.pack(side="left", fill="both", expand=True)
        ys.pack(side="right", fill="y")
        self.tree.tag_configure("group", font=FONTB)
        self.tree.tag_configure("red", foreground="#ff8a80")
        self.tree.tag_configure("muted", foreground=MUTED)
        self.tree.bind("<Button-1>", self.on_click)
        self.tree.bind("<Double-1>", self.on_dbl)

        bar = tk.Frame(self, bg=BG)
        bar.pack(fill="x", padx=16, pady=(10, 0))
        mkbtn(bar, "Chọn cache an toàn", self.pick_safe, padx=10, pady=4).pack(side="left")
        mkbtn(bar, "Chọn tất cả", self.pick_all, padx=10, pady=4).pack(side="left", padx=6)
        mkbtn(bar, "Bỏ chọn hết", self.pick_none, padx=10, pady=4).pack(side="left")
        check(bar, "Ẩn mục trống", self.v_hide).pack(side="left", padx=12)
        mkbtn(bar, "Làm mới", self.refresh, padx=10, pady=4).pack(side="right")
        if hosttheme.THEME is None:                     # nhung trong Auto Studio: noi luu do chuong trinh chu quyet dinh (AutoStudioData\subvoice)
            mkbtn(bar, "📁 Đổi thư mục lưu cache…", self.relocate, padx=10, pady=4).pack(side="right", padx=6)
        self.lb_total = tk.Label(self, text="Đang quét…", bg=BG, fg=TEXT, font=FONT, anchor="w")
        self.lb_total.pack(fill="x", padx=16, pady=(8, 0))
        bot = tk.Frame(self, bg=BG)
        bot.pack(fill="x", padx=16, pady=(6, 14))
        self.lb_sel = tk.Label(bot, text="", bg=BG, fg=MUTED, font=FONT)
        self.lb_sel.pack(side="left")
        mkbtn(bot, "Đóng", self.destroy, padx=16, pady=6).pack(side="right")
        self.btn_del = mkbtn(bot, "🗑 Xoá mục đã chọn", self.do_delete, bg="#a33a3a", padx=14, pady=6)
        self.btn_del.pack(side="right", padx=8)
        self.after(100, self.poll)
        self.refresh()
        front(self, master)                         # luon noi len TRUOC trang chu, khong lan xuong sau

    # ---------------------------------------------------------------- quet
    def refresh(self):
        self.items = cachemgr.items()
        self.sizes = {}
        self.lb_total.configure(text="Đang quét dung lượng…")

        def scan(items):
            for it in items:
                self.q.put(("size", id(it), cachemgr.measure(it["paths"])))
            self.q.put(("done",))
        threading.Thread(target=scan, args=(list(self.items),), daemon=True).start()
        self.render()

    def poll(self):
        try:
            while True:
                m = self.q.get_nowait()
                if m[0] == "size":
                    self.sizes[m[1]] = m[2]
                elif m[0] == "done":
                    self.render()
        except queue.Empty:
            pass
        except Exception:
            pass
        try:
            self.after(150, self.poll)
        except Exception:
            pass

    def size_of(self, it):
        return self.sizes.get(id(it))

    def render(self):
        if not self.winfo_exists():
            return
        self.tree.delete(*self.tree.get_children())
        self.iid_item = {}
        groups = {}
        for it in self.items:
            groups.setdefault(it["group"], []).append(it)
        total = 0
        scanned = len(self.sizes) == len(self.items)
        for g, its in groups.items():
            rows = []
            for it in its:
                sz = self.size_of(it)
                if self.v_hide.get() and sz is not None and sz[0] == 0:
                    continue
                rows.append((it, sz))
            if not rows:
                continue
            gsize = sum((sz[0] if sz else 0) for _, sz in rows)
            gid = self.tree.insert("", "end", text="  " + g, values=(fmt_size(gsize) if scanned else "…", ""), open=True, tags=("group",))
            for it, sz in rows:
                ic = cachemgr.KINDS.get(it["kind"], ("", ""))[0]
                key = id(it)
                tags = ("red",) if it["kind"] in ("login", "work") else ()
                iid = self.tree.insert(gid, "end", text="%s %s  %s" % ("☑" if key in self.checked else "☐", ic, it["name"]),
                                       values=(fmt_size(sz[0]) if sz else "…", ("{:,}".format(sz[1]).replace(",", ".")) if sz else ""), tags=tags)
                self.iid_item[iid] = it
                total += sz[0] if sz else 0
        self.lb_total.configure(text=("Tổng cộng %s có thể xoá." % fmt_size(total)) if scanned else "Đang quét dung lượng…")
        self.update_sel()

    def update_sel(self):
        tot = sum(self.sizes.get(id(it), (0, 0))[0] for it in self.items)
        sel = sum(self.sizes.get(k, (0, 0))[0] for k in self.checked)
        self.lb_sel.configure(text="Đã chọn %s / tổng %s" % (fmt_size(sel), fmt_size(tot)))
        self.btn_del.configure(state="normal" if self.checked else "disabled")

    # ---------------------------------------------------------------- thao tac
    def on_click(self, ev):
        iid = self.tree.identify_row(ev.y)
        if not iid or "indicator" in self.tree.identify_element(ev.x, ev.y):
            return
        if iid in self.iid_item:
            k = id(self.iid_item[iid])
            self.checked.symmetric_difference_update({k})
        else:                                                   # dong nhom: chon / bo chon ca nhom
            ks = [id(self.iid_item[c]) for c in self.tree.get_children(iid) if c in self.iid_item]
            if ks and all(k in self.checked for k in ks):
                self.checked.difference_update(ks)
            else:
                self.checked.update(ks)
        sel = self.tree.selection()
        self.render()
        self.update_sel()

    def on_dbl(self, ev):
        iid = self.tree.identify_row(ev.y)
        it = self.iid_item.get(iid)
        if it:
            for p in it["paths"]:
                d = p if os.path.isdir(p) else os.path.dirname(p)
                if os.path.isdir(d):
                    open_path(d)
                    break

    def pick_safe(self):
        self.checked = {id(it) for it in self.items if it["kind"] in ("safe", "log") and (self.size_of(it) or (0, 0))[0] > 0}
        self.render()

    def pick_all(self):
        self.checked = {id(it) for it in self.items if (self.size_of(it) or (0, 0))[0] > 0}
        self.render()

    def pick_none(self):
        self.checked = set()
        self.render()

    def do_delete(self):
        chosen = [it for it in self.items if id(it) in self.checked]
        if not chosen:
            return
        for it in chosen:
            fn = it.get("locked")
            why = fn() if fn else ""
            if why:
                messagebox.showwarning("Quản lý cache", "Không xoá được '%s':\n%s" % (it["name"], why), parent=self)
                return
        tot = sum(self.size_of(it)[0] for it in chosen if self.size_of(it))
        msg = "Xoá %d mục đã chọn (khoảng %s)?" % (len(chosen), fmt_size(tot))
        warns = ["• %s: %s" % (it["name"], WARN[it["kind"]]) for it in chosen if it["kind"] in WARN]
        if warns:
            msg += "\n\nLưu ý:\n" + "\n".join(warns)
        if not messagebox.askyesno("Xoá cache", msg, parent=self):
            return
        files, errs = 0, []
        for it in chosen:
            n, e = cachemgr.delete(it["paths"])
            files += n
            errs += e
        self.checked = set()
        self.refresh()
        if self.on_change:
            self.on_change()
        if errs:
            messagebox.showwarning("Quản lý cache", "Đã xoá %d tệp nhưng còn vài mục không xoá được (đang được dùng?):\n%s" % (files, "\n".join(errs[:8])), parent=self)
        else:
            messagebox.showinfo("Quản lý cache", "Đã xoá %d tệp." % files, parent=self)

    def relocate(self):
        if cachemgr._browser_running():
            messagebox.showwarning("Quản lý cache", "Trình duyệt AI của SubVoice đang chạy. Hãy đóng nó trước (nút 'Đóng trình duyệt' ở mục Bộ nhớ) rồi đổi thư mục.", parent=self)
            return
        d = filedialog.askdirectory(title="Chọn thư mục mới để lưu cache + dữ liệu SubVoice".replace("SubVoice", APP), parent=self)
        if not d:
            return
        r = messagebox.askyesnocancel("Đổi thư mục lưu cache", ("Dữ liệu SubVoice (cấu hình, prompt, bộ nhớ bản dịch, hồ sơ trình duyệt…) sẽ nằm ở:\n%s\n\n"
                                      "Có CHUYỂN dữ liệu hiện có sang đó không?\n(Có = chuyển; Không = chỉ đổi nơi lưu, bắt đầu trống)").replace("SubVoice", APP) % os.path.join(d, "SubVoiceData"), parent=self)
        if r is None:
            return
        errs = cachemgr.relocate(os.path.join(d, "SubVoiceData"), move=bool(r))
        messagebox.showinfo("Đổi thư mục lưu cache", ("Đã đổi. " if not errs else "Đã đổi nhưng có mục không chuyển được:\n" + "\n".join(errs[:6]) + "\n\n") +
                            "Hãy ĐÓNG và mở lại SubVoice để dùng thư mục mới.".replace("SubVoice", APP), parent=self)
