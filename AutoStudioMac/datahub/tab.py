# -*- coding: utf-8 -*-
"""Tab 'Tai du lieu can thiet': liet ke cac goi du lieu (packs.py) kem trang thai Da co / Chua co; bam Tai (tung muc) hoac 'Tai tat ca muc con thieu'.
Tai xong bam 'Khoi dong lai' de moi tab nhan du lieu moi. Dung cho ban gui nguoi khac: mo exe -> vao tab nay -> tai -> khoi dong lai.
 - Goi co the dung giua chung (mo hinh AI lon) chay o TIEN TRINH CON  `<chuong trinh> --hub-task <khoa> <tep tien do>`  (xem worker.py) de bam Dung la dung that.
 - Cac goi con lai chay trong luong nen cua chuong trinh va tu kiem tra co bam Dung."""
import os, json, time, queue, shutil, threading, subprocess, tempfile, traceback
import osx
import tkinter as tk
from tkinter import messagebox

import appinfo, tools
import theme as T
from theme import Btn, Bar, VScroll
from . import packs

BG, PANEL, BORDER, TEXT, MUTED, DIM = T.BG, T.PANEL, T.BORDER, T.TEXT, T.MUTED, T.DIM
GREEN, ORANGE, RED = T.GREEN, T.ORANGE, T.RED
NOWIN = 0x08000000 if os.name == "nt" else 0
STATE_MARK = {"ok": ("✔", GREEN), "missing": ("●", ORANGE), "na": ("ⓘ", MUTED)}


def child_cmd(key, path):
    """Lenh tien trinh con tai goi `key` (de thu: thay ham nay)."""
    return appinfo.self_cmd(["--hub-task", key, path])


def gb(mb):
    return ("%.1f GB" % (mb / 1024.0)).replace(".", ",") if mb >= 1024 else "%d MB" % mb


class Page(tk.Frame):
    def __init__(self, parent, app):
        super().__init__(parent, bg=BG)
        self.app = app
        self.packs = packs.make_packs()
        self.by = {p.key: p for p in self.packs}
        self.q = queue.Queue()
        self.st = {p.key: ("missing", "Đang kiểm tra…") for p in self.packs}
        self.rows = {}
        self.stop_ev = threading.Event()
        self.running, self.checking, self.dirty = False, False, False
        self.cur_ctx, self.cur_proc = None, None
        self.queued = []
        self.last_check = 0.0
        self.fails = []
        self.notes = {}                                              # khoa goi -> (chu, mau): ket qua lan tai gan nhat (loi / da dung), giu cho den lan tai ke tiep
        self.build()
        self._poll_id = self.after(120, self.poll)

    # ------------------------------------------------------------ giao dien
    def build(self):
        head = tk.Frame(self, bg=BG)
        head.pack(fill="x", padx=18, pady=(16, 4))
        tk.Label(head, text="⬇  Tải dữ liệu cần thiết", bg=BG, fg=TEXT, font=(osx.UI, 16, "bold")).pack(anchor="w")
        tk.Label(head, text="Chương trình gửi người khác chỉ chứa phần mềm; dữ liệu nặng (ffmpeg, mô hình AI, thư viện GPU, môi trường giọng nói) tải ở đây MỘT lần, "
                            "dùng chung cho mọi tab. Cần có mạng. Tải xong bấm «Khởi động lại» để mọi tab nhận dữ liệu mới.",
                 bg=BG, fg=MUTED, font=T.FONTS, justify="left", wraplength=980, anchor="w").pack(anchor="w", pady=(2, 0))

        bar = tk.Frame(self, bg=BG)
        bar.pack(fill="x", padx=18, pady=(8, 2))
        self.btn_all = Btn(bar, "⬇  Tải tất cả mục còn thiếu (khuyên dùng)", self.start_recommended, kind="primary", padx=18, pady=8)
        self.btn_all.pack(side="left")
        self.btn_stop = Btn(bar, "■  Dừng", self.stop, kind="stop", padx=14, pady=8)
        self.btn_check = Btn(bar, "↻  Kiểm tra lại", lambda: self.refresh(force=True), kind="soft", padx=14, pady=8)
        self.btn_check.pack(side="left", padx=(10, 0))
        self.lb_sum = tk.Label(self, text="", bg=BG, fg=MUTED, font=T.FONTS, anchor="w", justify="left", wraplength=980)
        self.lb_sum.pack(fill="x", padx=18, pady=(2, 4))

        foot = tk.Frame(self, bg=BG)
        foot.pack(side="bottom", fill="x", padx=18, pady=(4, 10))
        rb = tk.Frame(foot, bg=PANEL, highlightbackground=BORDER, highlightthickness=1)
        rb.pack(fill="x")
        ri = tk.Frame(rb, bg=PANEL)
        ri.pack(fill="x", padx=14, pady=10)
        self.btn_restart = Btn(ri, "↻  Khởi động lại Auto Studio", self.restart, kind="soft", padx=16, pady=8)
        self.btn_restart.pack(side="right")
        Btn(ri, "📂  Mở thư mục dữ liệu", self.open_dir, kind="ghost", padx=12, pady=8).pack(side="right", padx=(0, 10))
        self.lb_restart = tk.Label(ri, text="Chưa có gì mới để áp dụng. Sau khi tải xong, bấm khởi động lại để dùng ngay.", bg=PANEL, fg=MUTED, font=T.FONTS,
                                   anchor="w", justify="left", wraplength=640)
        self.lb_restart.pack(side="left", fill="x", expand=True)
        self.log_box = T.textbox(foot, height=6, wrap="word", font=(osx.MONO, 9))
        self.log_box.pack(fill="x", pady=(8, 0))
        self.log_box.configure(state="disabled")

        self.vs = VScroll(self)
        self.vs.pack(fill="both", expand=True)
        body = self.vs.body
        group = None
        for p in self.packs:
            if p.group != group:
                group = p.group
                tk.Label(body, text=group.upper(), bg=BG, fg=DIM, font=(osx.UI, 8, "bold")).pack(anchor="w", padx=20, pady=(14, 3))
            self.add_row(body, p)

    def add_row(self, body, p):
        f = tk.Frame(body, bg=PANEL, highlightbackground=BORDER, highlightthickness=1)
        f.pack(fill="x", padx=18, pady=3)
        inner = tk.Frame(f, bg=PANEL)
        inner.pack(fill="x", padx=14, pady=10)
        right = tk.Frame(inner, bg=PANEL)
        right.pack(side="right", padx=(12, 0))
        left = tk.Frame(inner, bg=PANEL)
        left.pack(side="left", fill="x", expand=True)
        top = tk.Frame(left, bg=PANEL)
        top.pack(fill="x")
        tk.Label(top, text=p.title, bg=PANEL, fg=TEXT, font=(osx.UI, 10, "bold")).pack(side="left")
        tag = tk.Label(top, text="", bg=PANEL, font=(osx.UI, 8, "bold"))
        tag.pack(side="left", padx=(10, 0))
        tk.Label(top, text=p.size, bg=PANEL, fg=MUTED, font=T.FONTS).pack(side="left", padx=(10, 0))
        desc = tk.Label(left, text=p.desc, bg=PANEL, fg=MUTED, font=T.FONTS, justify="left", anchor="w", wraplength=700)
        desc.pack(fill="x", pady=(2, 0))
        st = tk.Label(left, text="", bg=PANEL, fg=MUTED, font=T.FONT, anchor="w", justify="left", wraplength=700)
        st.pack(fill="x", pady=(4, 0))
        left.bind("<Configure>", lambda e, d=desc, s=st: (d.configure(wraplength=max(260, e.width - 8)), s.configure(wraplength=max(260, e.width - 8))))
        bar = Bar(left, height=6)
        btn = Btn(right, "⬇  Tải", lambda k=p.key: self.start([k]), kind="primary", padx=18, pady=7)
        btn.pack()
        self.rows[p.key] = dict(frame=f, tag=tag, st=st, bar=bar, btn=btn)
        self.paint(p.key)

    def paint(self, k):
        """Ve lai 1 dong theo trang thai hien tai (khong dang tai)."""
        r, p = self.rows[k], self.by[k]
        state, text = self.st[k]
        mark, col = STATE_MARK.get(state, ("●", MUTED))
        if state != "ok" and k in self.notes:
            r["st"].configure(text=self.notes[k][0], fg=self.notes[k][1])
        else:
            r["st"].configure(text="%s  %s" % (mark, text), fg=col)
        r["tag"].configure(text="KHUYÊN DÙNG" if p.recommended else "TÙY CHỌN", fg=GREEN if p.recommended else DIM)
        r["bar"].pack_forget()
        if state == "missing" and not self.running:
            r["btn"].pack()
        else:
            r["btn"].pack_forget()

    def log(self, m):
        self.log_box.configure(state="normal")
        self.log_box.insert("end", time.strftime("[%H:%M:%S] ") + m + "\n")
        if int(self.log_box.index("end-1c").split(".")[0]) > 300:
            self.log_box.delete("1.0", "60.0")
        self.log_box.see("end")
        self.log_box.configure(state="disabled")

    def destroy(self):
        try:
            self.after_cancel(self._poll_id)
        except Exception:
            pass
        super().destroy()

    # ------------------------------------------------------------ giao dien chung cua tab (xem tabs.py)
    @property
    def is_busy(self):
        return self.running

    def on_show(self):
        if not self.running and time.time() - self.last_check > 90:
            self.refresh()

    def on_wheel(self, e):
        self.vs.on_wheel(e)

    def can_close(self):
        if not self.running:
            return True
        return messagebox.askyesno("Đang tải dữ liệu", "Đang tải dữ liệu.\nThoát sẽ DỪNG việc tải (phần đã tải được giữ lại, lần sau tải tiếp).\n\nVẫn thoát?", parent=self)

    def shutdown(self):
        if self.running:
            self.stop()

    # ------------------------------------------------------------ kiem tra trang thai
    def refresh(self, force=False):
        if self.checking or self.running:
            return
        self.checking = True
        self.last_check = time.time()
        self.lb_sum.configure(text="Đang kiểm tra những gì đã có trên máy…", fg=MUTED)
        self.btn_check.configure(state="disabled")

        def work():
            for p in self.packs:
                try:
                    state, text = p.status()
                except Exception as e:
                    state, text = "na", "Không kiểm tra được: %s" % str(e)[:120]
                self.q.put(("status", p.key, state, text))
            self.q.put(("checked",))
        threading.Thread(target=work, daemon=True).start()

    def need_keys(self):
        """Cac muc KHUYEN DUNG con thieu (kem muc phu thuoc: mo hinh giong can moi truong giong tai truoc)."""
        keys = [p.key for p in self.packs if p.recommended and self.st[p.key][0] == "missing"]
        if "nd_env" in keys and self.st["nd_model"][0] == "na":
            keys.append("nd_model")
        return keys

    def summary(self):
        keys = self.need_keys()
        try:
            free = shutil.disk_usage(os.path.expanduser("~")).free / 1048576.0
        except Exception:
            free = 0
        if not keys:
            self.lb_sum.configure(text="Đã đủ các mục khuyên dùng. Các mục «Tùy chọn» chỉ cần khi bạn dùng đến.", fg=GREEN)
            self.btn_all.configure(state="disabled")
            return
        total = sum(self.by[k].mb for k in keys)
        txt = "Còn thiếu %d mục khuyên dùng — tải khoảng %s. Ổ đĩa còn trống %s." % (len(keys), gb(total), gb(free) if free else "?")
        low = bool(free) and total * 1.3 > free
        if low:
            txt += "  ⚠ Dung lượng trống có thể không đủ."
        self.lb_sum.configure(text=txt, fg=RED if low else ORANGE)
        self.btn_all.configure(state="normal")

    # ------------------------------------------------------------ tai
    def start_recommended(self):
        keys = self.need_keys()
        if keys:
            self.start(keys)

    def start(self, keys):
        if self.running:
            return
        if self.checking:
            self.lb_sum.configure(text="Đang kiểm tra — chờ vài giây rồi bấm lại.", fg=ORANGE)
            return
        keys = [k for k in keys if self.st[k][0] in ("missing", "na")]
        if not keys:
            return
        if not messagebox.askyesno("Tải dữ liệu", "Sẽ tải:\n\n• " + "\n• ".join(self.by[k].title for k in keys) +
                                   "\n\nTổng cộng khoảng %s (cần Internet). Phần đã tải dở được giữ lại nếu bị dừng.\n\nBắt đầu?" % gb(sum(self.by[k].mb for k in keys)), parent=self):
            return
        self.running = True
        self.fails = []
        self.stop_ev.clear()
        self.queued = list(keys)
        self.btn_all.configure(state="disabled")
        self.btn_check.configure(state="disabled")
        self.btn_stop.pack(side="left", padx=(10, 0))
        for k in self.packs:
            self.paint(k.key)
        for k in keys:
            self.notes.pop(k, None)
            self.rows[k]["st"].configure(text="⏳  Đang chờ…", fg=MUTED)
        threading.Thread(target=self.run, args=(keys,), daemon=True).start()

    def stop(self):
        self.stop_ev.set()
        ctx, proc = self.cur_ctx, self.cur_proc
        if ctx is not None:
            ctx.stop()
        if proc is not None:
            try:
                if proc.poll() is None:
                    proc.kill()
            except Exception:
                pass
        self.lb_sum.configure(text="Đang dừng…", fg=ORANGE)

    def run(self, keys):
        ok = fail = 0
        stopped = False
        try:
            for k in keys:
                if self.stop_ev.is_set():
                    stopped = True
                    break
                pk = self.by[k]
                self.q.put(("start", k))
                try:
                    if pk.hard_cancel:
                        self.run_child(pk)
                    else:
                        self.run_inline(pk)
                    ok += 1
                    self.q.put(("done", k, True, ""))
                except packs.Stopped:
                    stopped = True
                    self.q.put(("done", k, None, "Đã dừng — phần đã tải được giữ lại để tải tiếp."))
                    break
                except packs.PackError as e:
                    fail += 1
                    self.q.put(("done", k, False, str(e)))
                except Exception:
                    fail += 1
                    self.q.put(("done", k, False, traceback.format_exc()[-900:]))
        except BaseException:
            self.q.put(("log", "Lỗi không mong đợi:\n" + traceback.format_exc()[-900:]))
        finally:
            self.cur_ctx = self.cur_proc = None
            self.q.put(("finished", ok, fail, stopped))

    def run_inline(self, pk):
        k = pk.key
        ctx = packs.Ctx(progress=lambda pct, text="": self.q.put(("prog", k, pct, text)), log=lambda t: self.q.put(("log", t)), stop_event=self.stop_ev)
        self.cur_ctx = ctx
        pk.install(ctx)

    def run_child(self, pk):
        """Tai trong tien trinh con; doc tep tien do; bam Dung -> kill."""
        k = pk.key
        d = os.path.join(tools.DATA, "hub")
        os.makedirs(d, exist_ok=True)
        path = os.path.join(d, "%s.jsonl" % k)
        open(path, "w").close()
        errf = open(path + ".err", "wb")
        try:
            proc = subprocess.Popen(child_cmd(k, path), stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=errf, creationflags=NOWIN)
        except OSError as e:
            errf.close()
            raise packs.PackError("Không chạy được tiến trình tải: %s" % e)
        self.cur_proc = proc
        off, buf, err, done = 0, b"", None, False

        def pump():
            nonlocal off, buf, err, done
            try:
                with open(path, "rb") as f:
                    f.seek(off)
                    data = f.read()
            except OSError:
                return
            off += len(data)
            buf += data
            parts = buf.split(b"\n")
            buf = parts.pop()
            for ln in parts:
                try:
                    o = json.loads(ln.decode("utf-8"))
                except Exception:
                    continue
                if "p" in o:
                    self.q.put(("prog", k, o["p"], o.get("t", "")))
                elif "l" in o:
                    self.q.put(("log", o["l"]))
                elif "err" in o:
                    err = o["err"]
                elif "ok" in o:
                    done = True
        try:
            while proc.poll() is None:
                if self.stop_ev.is_set():
                    proc.kill()
                    break
                pump()
                time.sleep(0.3)
            proc.wait()
            pump()
        finally:
            errf.close()
        if self.stop_ev.is_set() and not done:
            raise packs.Stopped("Đã dừng.")
        if done and proc.returncode == 0:
            return
        if proc.returncode == 3:
            raise packs.Stopped("Đã dừng.")
        if err:
            raise packs.PackError(err)
        tail = ""
        try:
            tail = open(path + ".err", "rb").read()[-600:].decode("utf-8", "replace").strip()
        except OSError:
            pass
        raise packs.PackError("Tiến trình tải thoát bất thường (mã %s).%s" % (proc.returncode, ("\n" + tail) if tail else ""))

    # ------------------------------------------------------------ nhan su kien tu luong nen
    def poll(self):
        try:
            while True:
                ev = self.q.get_nowait()
                self.handle(ev)
        except queue.Empty:
            pass
        except Exception:
            try:
                self.log("Lỗi giao diện: " + traceback.format_exc()[-400:])
            except Exception:
                pass
        self._poll_id = self.after(120, self.poll)

    def handle(self, ev):
        kind = ev[0]
        if kind == "status":
            _, k, state, text = ev
            self.st[k] = (state, text)
            if not self.running:                                     # dang tai thi khong ve de len thanh tien do
                self.paint(k)
        elif kind == "checked":
            self.checking = False
            if not self.running:
                self.btn_check.configure(state="normal")
                self.summary()
        elif kind == "start":
            k = ev[1]
            r = self.rows[k]
            r["st"].configure(text="⏳  Đang tải…", fg=ORANGE)
            r["bar"].set(0)
            r["bar"].pack(fill="x", pady=(5, 0))
            self.lb_sum.configure(text="Đang tải: %s" % self.by[k].title, fg=ORANGE)
        elif kind == "prog":
            _, k, pct, text = ev
            r = self.rows[k]
            r["bar"].set(pct)
            if text:
                r["st"].configure(text="⏳  " + text, fg=ORANGE)
        elif kind == "log":
            self.log(ev[1])
        elif kind == "done":
            _, k, ok, msg = ev
            r = self.rows[k]
            r["bar"].pack_forget()
            if ok:
                r["st"].configure(text="✔  Đã tải xong — đang kiểm tra…", fg=GREEN)
                self.dirty = True
                self.log("Xong: %s" % self.by[k].title)
            elif ok is None:
                self.notes[k] = ("■  " + msg, ORANGE)
                r["st"].configure(text=self.notes[k][0], fg=ORANGE)
                self.log("Đã dừng: %s" % self.by[k].title)
            else:
                first = msg.strip().splitlines()[0] if msg.strip() else "Lỗi"
                self.notes[k] = ("✖  Lỗi: %s" % first[:200], RED)
                r["st"].configure(text=self.notes[k][0], fg=RED)
                self.fails.append((self.by[k].title, msg.strip()))
                self.log("LỖI %s:\n%s" % (self.by[k].title, msg.strip()))
        elif kind == "finished":
            _, ok, fail, stopped = ev
            self.running = False
            self.btn_stop.pack_forget()
            self.btn_check.configure(state="normal")
            self.btn_all.configure(state="normal")
            self.checking = False
            self.last_check = 0
            self.refresh()
            if self.dirty:
                self.btn_restart.configure(kind="primary")
                self.lb_restart.configure(text="Đã tải thêm dữ liệu — bấm «Khởi động lại Auto Studio» để mọi tab nhận dữ liệu mới.", fg=GREEN)
            if fail:
                body = "\n\n".join("• %s:\n%s" % (t, m[:500]) for t, m in self.fails[:4])
                messagebox.showwarning("Có mục tải chưa được", body + "\n\nKiểm tra mạng rồi bấm Tải lại (phần đã tải được giữ lại).", parent=self)
            elif ok and not stopped:
                if messagebox.askyesno("Tải xong", "Đã tải xong %d mục.\n\nKhởi động lại Auto Studio ngay để dùng?" % ok, parent=self):
                    self.restart()

    # ------------------------------------------------------------ khoi dong lai / mo thu muc
    def restart(self):
        if self.running:
            if not messagebox.askyesno("Đang tải", "Đang tải dữ liệu — khởi động lại sẽ dừng việc tải.\n\nVẫn khởi động lại?", parent=self):
                return
        self.app.restart()

    def open_dir(self):
        try:
            os.makedirs(tools.DATA, exist_ok=True)
            if hasattr(os, "startfile"):
                os.startfile(tools.DATA)
            else:
                subprocess.Popen(["xdg-open", tools.DATA])
        except Exception:
            messagebox.showinfo("Thư mục dữ liệu", tools.DATA, parent=self)
