# -*- coding: utf-8 -*-
"""Tab 'Cap nhat phan mem': kiem tra ban moi (core.check), xem ghi chu, tai + cai (dong chuong trinh, chay Setup.exe /SILENT hoac thay tep tu zip, mo lai). Xem core.py de biet co che."""
import os, time, queue, threading, traceback
import osx
import tkinter as tk
from tkinter import messagebox, simpledialog

import appinfo
import theme as T
from theme import Btn, Bar, Switch, VScroll
from . import core
from .dlg import ask_update

BG, PANEL, BORDER, TEXT, MUTED, DIM = T.BG, T.PANEL, T.BORDER, T.TEXT, T.MUTED, T.DIM
GREEN, ORANGE, RED = T.GREEN, T.ORANGE, T.RED


def mb(n):
    return "%.0f MB" % (n / 1048576.0)


class Page(tk.Frame):
    def __init__(self, parent, app):
        super().__init__(parent, bg=BG)
        self.app = app
        self.q = queue.Queue()
        self.m = None                 # manifest cua ban moi nhat tim thay
        self.busy = False             # dang tai
        self.checking = False
        self.stop_ev = threading.Event()
        self.ready_root = None        # thu muc ban moi da tai + giai nen, san sang cai
        self.v_auto = tk.BooleanVar(value=bool(app.cfg.get("update_auto", True)))
        self.v_del = tk.BooleanVar(value=bool(app.cfg.get("update_delete_old", False)))      # xoa thu muc ban cu sau khi chuyen sang ban moi
        self.build()
        self._poll_id = self.after(120, self.poll)
        err = core.last_error()
        if err:
            self.set_status("Lần cập nhật trước chưa thành công: %s" % err, RED)

    # ------------------------------------------------------------ giao dien
    def build(self):
        head = tk.Frame(self, bg=BG)
        head.pack(fill="x", padx=18, pady=(16, 4))
        tk.Label(head, text="🔄  Cập nhật phần mềm", bg=BG, fg=TEXT, font=(osx.UI, 16, "bold")).pack(anchor="w")
        tk.Label(head, text="Khi có bản mới, chương trình tải zip về, kiểm tra, giải nén vào thư mục RIÊNG cạnh bản đang dùng (không cài đè), rồi mở bản mới. Cài đặt, mô hình AI và ffmpeg đã tải dùng chung nên KHÔNG bị mất.",
                 bg=BG, fg=MUTED, font=T.FONTS, justify="left", wraplength=980, anchor="w").pack(anchor="w", pady=(2, 0))

        c = tk.Frame(self, bg=PANEL, highlightbackground=BORDER, highlightthickness=1)
        c.pack(fill="x", padx=18, pady=(10, 4))
        ci = tk.Frame(c, bg=PANEL)
        ci.pack(fill="x", padx=16, pady=12)
        self.lb_cur = tk.Label(ci, text="", bg=PANEL, fg=TEXT, font=(osx.UI, 11, "bold"), anchor="w")
        self.lb_cur.pack(fill="x")
        self.lb_url = tk.Label(ci, text="", bg=PANEL, fg=MUTED, font=T.FONTS, anchor="w", justify="left", wraplength=900)
        self.lb_url.pack(fill="x", pady=(3, 0))
        row = tk.Frame(ci, bg=PANEL)
        row.pack(fill="x", pady=(10, 0))
        self.btn_check = Btn(row, "↻  Kiểm tra cập nhật", self.check, kind="primary", padx=16, pady=7)
        self.btn_check.pack(side="left")
        Btn(row, "Đổi địa chỉ cập nhật…", self.change_url, kind="ghost", padx=12, pady=7).pack(side="left", padx=(10, 0))
        Switch(row, "Tự kiểm tra khi mở chương trình", self.v_auto).pack(side="right")
        self.v_auto.trace_add("write", lambda *a: self.app.cfg.__setitem__("update_auto", bool(self.v_auto.get())))

        self.lb_status = tk.Label(self, text="", bg=BG, fg=MUTED, font=T.FONT, anchor="w", justify="left", wraplength=980)
        self.lb_status.pack(fill="x", padx=18, pady=(8, 2))

        self.new_box = tk.Frame(self, bg=PANEL, highlightbackground=BORDER, highlightthickness=1)
        nb = tk.Frame(self.new_box, bg=PANEL)
        nb.pack(fill="both", expand=True, padx=16, pady=12)
        self.lb_new = tk.Label(nb, text="", bg=PANEL, fg=GREEN, font=(osx.UI, 12, "bold"), anchor="w")
        self.lb_new.pack(fill="x")
        tk.Label(nb, text="Có gì mới:", bg=PANEL, fg=MUTED, font=T.FONTS, anchor="w").pack(fill="x", pady=(8, 2))
        self.notes = T.textbox(nb, height=9, wrap="word", font=(osx.UI, 10))
        self.notes.pack(fill="both", expand=True)
        self.notes.configure(state="disabled")
        arow = tk.Frame(nb, bg=PANEL)
        arow.pack(fill="x", pady=(10, 0))
        self.btn_go = Btn(arow, "⬇  Tải và cài bản mới", self.start, kind="primary", padx=18, pady=8)
        self.btn_go.pack(side="left")
        self.btn_stop = Btn(arow, "■  Dừng", self.stop, kind="stop", padx=14, pady=8)
        Switch(arow, "Xóa bản cũ sau khi chuyển sang bản mới", self.v_del).pack(side="right")
        self.v_del.trace_add("write", lambda *a: self.app.cfg.__setitem__("update_delete_old", bool(self.v_del.get())))
        self.pb = Bar(nb, height=8)
        self.lb_prog = tk.Label(nb, text="", bg=PANEL, fg=MUTED, font=T.FONTS, anchor="w")
        self.refresh_info()

    def refresh_info(self):
        self.lb_cur.configure(text="Đang dùng: %s v%s%s" % (appinfo.NAME, appinfo.VERSION, "" if appinfo.FROZEN else "   (chạy từ mã nguồn)"))
        u = core.url_of(self.app.cfg)
        self.lb_url.configure(text=("Kiểm tra tại: %s" % u) if u else "Chưa đặt địa chỉ cập nhật — bấm «Đổi địa chỉ cập nhật…» hoặc ghi UPDATE_URL trong appinfo.py rồi build lại.")

    def set_status(self, t, color=MUTED):
        self.lb_status.configure(text=t, fg=color)

    def destroy(self):
        try:
            self.after_cancel(self._poll_id)
        except Exception:
            pass
        super().destroy()

    # ------------------------------------------------------------ giao dien chung cua tab (xem tabs.py)
    @property
    def is_busy(self):
        return self.busy

    def on_show(self):
        self.refresh_info()
        if self.m is None and not self.checking and core.url_of(self.app.cfg):
            self.check()

    def can_close(self):
        if not self.busy:
            return True
        return messagebox.askyesno("Đang tải bản cập nhật", "Đang tải bản cập nhật.\nThoát sẽ DỪNG việc tải (phần đã tải được giữ lại).\n\nVẫn thoát?", parent=self)

    def shutdown(self):
        if self.busy:
            self.stop_ev.set()

    def set_delete_old(self, flag):
        """Dat lai o «Xoa ban cu» (vd. nguoi dung vua chon trong hop thoai hoi tai o app.py); tu luu vao cai dat."""
        self.v_del.set(bool(flag))

    # ------------------------------------------------------------ kiem tra
    def show_new(self, m):
        """Hien khung 'co ban moi' (goi khi app tu kiem tra luc khoi dong hoac khi bam Kiem tra)."""
        self.m = m
        self.lb_new.configure(text="Có bản mới: v%s%s%s" % (m["version"], ("  ·  " + m["date"]) if m["date"] else "", ("  ·  " + mb(m["size"])) if m["size"] else ""))
        self.notes.configure(state="normal")
        self.notes.delete("1.0", "end")
        self.notes.insert("end", "\n\n".join("•  " + n for n in m["notes"]) or "(Không có ghi chú.)")
        self.notes.configure(state="disabled")
        self.new_box.pack(fill="both", expand=True, padx=18, pady=(4, 12))
        self.btn_go.configure(text="⬇  Tải và cài bản mới", state="normal")
        self.set_status("Có bản mới hơn bản bạn đang dùng (v%s)." % appinfo.VERSION, ORANGE)

    def check(self):
        if self.checking or self.busy:
            return
        self.refresh_info()
        if not core.url_of(self.app.cfg):
            self.set_status("Chưa đặt địa chỉ cập nhật.", ORANGE)
            return
        self.checking = True
        self.btn_check.configure(state="disabled")
        self.set_status("Đang kiểm tra bản mới…", MUTED)
        cfg = dict(self.app.cfg)

        def work():
            self.q.put(("checked",) + core.check(cfg))
        threading.Thread(target=work, daemon=True).start()

    def change_url(self):
        cur = core.url_of(self.app.cfg)
        v = simpledialog.askstring("Địa chỉ cập nhật", "Dán địa chỉ tệp update.json (bắt đầu bằng https://).\nĐể trống = dùng địa chỉ có sẵn trong chương trình.", initialvalue=self.app.cfg.get("update_url") or cur, parent=self)
        if v is None:
            return
        self.app.cfg["update_url"] = v.strip()
        self.m = None
        self.new_box.pack_forget()
        self.refresh_info()
        self.check()

    # ------------------------------------------------------------ tai + cai
    def begin(self, m):
        """App goi sau khi nguoi dung dong y ngay tu hop thoai luc khoi dong."""
        self.show_new(m)
        self.start(confirm=False)

    def start(self, confirm=True):
        if self.busy or self.m is None:
            return
        if self.ready_root:
            self.apply()
            return
        if not appinfo.FROZEN:
            messagebox.showinfo("Cập nhật", "Đang chạy từ mã nguồn (python app.py) nên không tự thay tệp được.\nTự cập nhật chỉ dùng cho bản đã build (AutoStudio.exe).", parent=self)
            return
        m = self.m
        if confirm:
            setup = core.kind_of(m) == "setup"
            go, dele = ask_update(self, "Cập nhật", "Tải bản v%s%s?\n\n%s Việc đang chạy sẽ bị dừng." % (
                m["version"], (" (%s)" % mb(m["size"])) if m["size"] else "",
                "Sau khi tải xong, chương trình sẽ đóng, cài bản mới đè lên và mở lại." if setup else
                "Sau khi tải xong, bản mới được giải nén vào thư mục riêng cạnh bản đang dùng; chương trình sẽ đóng và mở bản mới."),
                delete_old=bool(self.v_del.get()), ok_text="Tải và cập nhật", with_delete=not setup)
            if not go:
                return
            if not setup:
                self.v_del.set(dele)
        self.busy = True
        self.stop_ev.clear()
        self.btn_go.configure(state="disabled")
        self.btn_check.configure(state="disabled")
        self.btn_stop.pack(side="left", padx=(10, 0))
        self.pb.set(0)
        self.pb.pack(fill="x", pady=(10, 0))
        self.lb_prog.pack(fill="x", pady=(4, 0))
        self.set_status("Đang tải bản cập nhật…", ORANGE)

        def work():
            try:
                def prog(done, total):
                    t = total or m["size"] or 0
                    self.q.put(("prog", (done * 100.0 / t) if t else 0, "Đã tải %s%s" % (mb(done), (" / %s" % mb(t)) if t else "")))
                z = core.download(m, prog, self.stop_ev.is_set)
                if core.kind_of(m) == "setup":                 # Setup.exe: khong can giai nen, chay thang luc dong chuong trinh
                    self.q.put(("ready", z))
                    return
                self.q.put(("prog", 100, "Đang giải nén vào thư mục riêng…"))
                root = core.stage(z, m["version"])
                self.q.put(("prog", 100, "Đang kiểm tra tương thích hệ thống…"))
                try:
                    core.check_compat(root)                      # giai nen xong: kiem tra du tep / Windows 64-bit / Windows 10+ truoc khi chuyen
                except core.UpdateError:
                    import shutil as _sh
                    _sh.rmtree(root, ignore_errors=True)
                    raise
                self.q.put(("ready", root))
            except core.Stopped as e:
                self.q.put(("fail", str(e), True))
            except core.UpdateError as e:
                self.q.put(("fail", str(e), False))
            except Exception:
                self.q.put(("fail", traceback.format_exc()[-600:], False))
        threading.Thread(target=work, daemon=True).start()

    def stop(self):
        self.stop_ev.set()
        self.set_status("Đang dừng…", ORANGE)

    def apply(self):
        try:
            if self.m and core.kind_of(self.m) == "setup":
                fn = core.prepare_install(self.ready_root)
            else:
                fn = core.prepare_switch(self.ready_root, delete_old=bool(self.v_del.get()))
        except core.UpdateError as e:
            messagebox.showerror("Cập nhật", str(e), parent=self)
            return
        self.set_status("Đang đóng chương trình để cài bản mới…", ORANGE)
        self.app.exit_then(fn)

    # ------------------------------------------------------------ su kien tu luong nen
    def poll(self):
        try:
            while True:
                self.handle(self.q.get_nowait())
        except queue.Empty:
            pass
        except Exception:
            pass
        self._poll_id = self.after(150, self.poll)

    def handle(self, ev):
        k = ev[0]
        if k == "checked":
            _, status, m, msg = ev
            self.checking = False
            self.btn_check.configure(state="normal")
            if status == "new":
                self.show_new(m)
                self.app.update_ready = True
            elif status == "uptodate":
                self.m = None
                self.new_box.pack_forget()
                self.app.update_ready = False
                self.set_status("✔  " + msg, GREEN)
            else:
                self.set_status("✖  " + msg, RED if status == "error" else ORANGE)
        elif k == "prog":
            self.pb.set(ev[1])
            self.lb_prog.configure(text=ev[2])
        elif k == "ready":
            self.busy = False
            self.ready_root = ev[1]
            self.btn_stop.pack_forget()
            self.btn_check.configure(state="normal")
            setup = core.kind_of(self.m) == "setup"
            self.btn_go.configure(text="↻  Cài bản đã tải và khởi động lại" if setup else "↻  Mở bản mới (đóng bản này)", state="normal")
            self.lb_prog.configure(text="Đã tải xong và kiểm tra đúng mã." if setup else "Đã tải, kiểm tra đúng mã và giải nén xong.")
            self.set_status("✔  Đã tải xong v%s." % self.m["version"], GREEN)
            if setup:
                ask = "Đã tải xong và kiểm tra bản v%s.\n\nĐóng Auto Studio để cài và mở lại ngay?" % self.m["version"]
            else:
                ask = "Bản v%s đã sẵn sàng trong thư mục:\n%s\n\nĐóng Auto Studio và mở bản mới ngay?" % (self.m["version"], ev[1])
            if setup:
                if messagebox.askyesno("Sẵn sàng cập nhật", ask, parent=self):
                    self.apply()
            else:
                go, dele = ask_update(self, "Sẵn sàng cập nhật", ask, delete_old=bool(self.v_del.get()), ok_text="Mở bản mới ngay", with_delete=True)
                if go:
                    self.v_del.set(dele)
                    self.apply()
        elif k == "fail":
            _, msg, stopped = ev
            self.busy = False
            self.btn_stop.pack_forget()
            self.btn_check.configure(state="normal")
            self.btn_go.configure(state="normal")
            self.pb.pack_forget()
            self.lb_prog.pack_forget()
            self.set_status(("■  " if stopped else "✖  ") + msg, ORANGE if stopped else RED)
            if not stopped:
                messagebox.showerror("Cập nhật chưa được", msg, parent=self)
