# -*- coding: utf-8 -*-
"""Che do 'Cat deu theo thoi luong dich' cua SmartCut: nam trong tab SmartCut cua Auto Studio (khung, khong phai cua so rieng)."""
import os, re, csv, time, queue, threading, subprocess, tempfile
import osx
from concurrent.futures import ThreadPoolExecutor
import tkinter as tk
from tkinter import ttk, filedialog, messagebox

from . import core, textcard
import theme as T
from theme import Btn, Switch, Slider, entry as t_entry, tree as t_tree

BG, PANEL, LINE, FG, MUTED, ACC, OK, BAD = T.BG, T.PANEL, T.BORDER, T.TEXT, T.MUTED, T.ACCENT, T.GREEN, T.RED
WORKERS = max(1, min(3, (os.cpu_count() or 4) // 3))      # so video phan tich cung luc (moi video da giai ma bang GPU / nhieu luong)


def fmt(t):
    t = int(round(t))
    return "%d:%02d:%02d" % (t // 3600, t % 3600 // 60, t % 60) if t >= 3600 else "%d:%02d" % (t // 60, t % 60)


class EvenView(tk.Frame):
    """page = trang SmartCut: cung cap files (danh sach video nguon), v_cc, v_out..., vach tien do + dong trang thai dung chung, need_ffmpeg(), refresh_list()."""

    def __init__(self, parent, page):
        super().__init__(parent, bg=BG)
        self.page = page
        self.pb, self.lbl_st, self.lbl_data = page.pb, page.lbl_st, page.lbl_data
        self.an, self.clips, self.banned, self.quota, self.info = {}, [], set(), {}, {}
        self.q = queue.Queue()
        self.busy = False
        self.cancel = False
        self._thumb = None
        self.build()
        self.after(100, self.pump)

    # ------------------------------------------------------------ giao dien
    def btn(self, parent, text, cmd, accent=False, **kw):
        return Btn(parent, text, cmd, kind="primary" if accent else "soft", **kw)

    def card(self, parent, title):
        f = tk.Frame(parent, bg=PANEL, highlightbackground=LINE, highlightthickness=1)
        tk.Label(f, text=title, bg=PANEL, fg=ACC, font=(osx.UI, 10, "bold"), anchor="w").pack(anchor="w", padx=12, pady=(10, 4))
        return f

    def build(self):
        pg = self.page
        act = tk.Frame(self, bg=BG)                                       # cac nut chinh nam ngay dau khu vuc: khong phai cuon xuong moi thay
        act.pack(fill="x", pady=(0, 8))
        self.b_an = self.btn(act, "▶ Phân tích & chọn cảnh", self.start_plan, True)
        self.b_an.pack(side="left")
        self.b_cc = self.btn(act, "🎬 Tạo project CapCut (khuyên dùng)", self.start_capcut, True)
        self.b_cc.pack(side="left", padx=8)
        self.b_ex = self.btn(act, "⬇ Xuất file mp4 rời (01, 02, 03…)", self.start_export)
        self.b_ex.pack(side="left")
        self.b_op = self.btn(act, "📂 Mở thư mục đã xuất", self.open_out)
        self.b_op.pack(side="left", padx=8)
        self.b_ed = self.btn(act, "🎞 Mở trong Edit", self.open_edit)
        self.b_ed.pack(side="left")
        self.v_subs = tk.BooleanVar(value=True)
        Switch(act, "kèm phụ đề tự động", self.v_subs).pack(side="left", padx=(8, 0))
        body = tk.Frame(self, bg=BG)
        body.pack(fill="x")
        body.columnconfigure(0, weight=3, uniform="c")
        body.columnconfigure(1, weight=2, uniform="c")

        # ---- trai: cac canh da chon
        left = tk.Frame(body, bg=BG)
        left.grid(row=0, column=0, sticky="nsew", padx=(0, 10))
        c2 = self.card(left, "③ CÁC CẢNH ĐÃ CHỌN")
        c2.pack(fill="x")
        wrap = tk.Frame(c2, bg=PANEL)
        wrap.pack(fill="x", padx=10, pady=(0, 6))
        self.rv, sb = t_tree(wrap, [("n", "#", 36, "center", False), ("v", "Video", 240, "w", True), ("a", "Từ", 70, "center", False), ("b", "Đến", 70, "center", False),
                                    ("s", "Điểm đẹp", 70, "center", False)], 10, "browse")
        self.rv.pack(side="left", fill="both", expand=True)
        sb.pack(side="left", fill="y")
        self.rv.bind("<<TreeviewSelect>>", self.show_thumb)
        self.thumb_lbl = tk.Label(wrap, bg="#000", width=34, height=10, fg=MUTED, text="Chọn một cảnh để xem khung")
        self.thumb_lbl.pack(side="left", padx=(8, 0), anchor="n")
        bt = tk.Frame(c2, bg=PANEL)
        bt.pack(fill="x", padx=10, pady=(0, 10))
        self.btn(bt, "Bỏ cảnh này → chọn cảnh khác", self.ban_sel).pack(side="left")
        self.lbl_res = tk.Label(bt, text="", bg=PANEL, fg=MUTED, anchor="w", justify="left", wraplength=560)
        self.lbl_res.pack(side="left", padx=12)

        # ---- phai: cai dat + nut
        right = tk.Frame(body, bg=BG)
        right.grid(row=0, column=1, sticky="nsew")
        c3 = self.card(right, "② CÀI ĐẶT")
        c3.pack(fill="x")
        g = tk.Frame(c3, bg=PANEL)
        g.pack(fill="x", padx=12, pady=(0, 10))
        g.columnconfigure(1, weight=1)

        def row(r, label, w):
            tk.Label(g, text=label, bg=PANEL, fg=FG, anchor="w", wraplength=170, justify="left").grid(row=r, column=0, sticky="w", pady=5)
            w.grid(row=r, column=1, sticky="ew", padx=(10, 0), pady=5)
        self.v_min = tk.StringVar(value="1")
        self.v_sec = tk.StringVar(value="0")
        ft = tk.Frame(g, bg=PANEL)
        ttk.Spinbox(ft, from_=0, to=600, width=5, textvariable=self.v_min).pack(side="left")
        tk.Label(ft, text="phút", bg=PANEL, fg=FG).pack(side="left", padx=(4, 12))
        ttk.Spinbox(ft, from_=0, to=59, width=5, textvariable=self.v_sec).pack(side="left")
        tk.Label(ft, text="giây", bg=PANEL, fg=FG).pack(side="left", padx=4)
        row(0, "Thời lượng đích (tổng)", ft)
        self.v_len = tk.StringVar(value="4")
        fl = tk.Frame(g, bg=PANEL)
        ttk.Spinbox(fl, from_=1, to=30, increment=0.5, width=6, textvariable=self.v_len).pack(side="left")
        tk.Label(fl, text="giây / cảnh (tùy ý: 2, 3.5, 5…)", bg=PANEL, fg=MUTED).pack(side="left", padx=6)
        row(1, "Mỗi cảnh lấy", fl)
        self.v_bal = tk.DoubleVar(value=0.5)
        row(2, "Cân bằng: đều nhau ←→ theo độ dài video", Slider(g, self.v_bal, 0.0, 1.0, step=0.05, width=210, fmt="%.2f"))
        tk.Label(g, text="0 = mỗi video lấy số cảnh bằng nhau · 1 = video dài lấy nhiều theo tỉ lệ · 0.5 = dài hơn một chút", bg=PANEL, fg=MUTED, wraplength=330,
                 justify="left").grid(row=3, column=0, columnspan=2, sticky="w")
        fc = tk.Frame(g, bg=PANEL)
        t_entry(fc, pg.v_cc).pack(side="left", fill="x", expand=True, ipady=3)
        self.btn(fc, "…", self.pick_cc, padx=10, pady=4).pack(side="left", padx=(4, 0))
        row(4, "Thư mục project CapCut", fc)
        self.v_pn = tk.StringVar(value="")
        e = t_entry(g, self.v_pn)
        row(8, "Tên project (trống = tự đặt)", e)
        e.grid_configure(ipady=3)
        self.v_short = tk.BooleanVar(value=False)
        Switch(g, "Cho phép lấy cảnh ngắn hơn một chút nếu thiếu", self.v_short).grid(row=5, column=0, columnspan=2, sticky="w", pady=4)
        self.v_copy = tk.BooleanVar(value=False)
        Switch(g, "Xuất nhanh (không mã hóa lại, cắt lệch vài khung)", self.v_copy).grid(row=6, column=0, columnspan=2, sticky="w", pady=4)
        Switch(g, "Tạo project xong tự đóng/mở lại CapCut (không hỏi)", pg.v_autocc).grid(row=9, column=0, columnspan=2, sticky="w", pady=4)
        self.v_out = tk.StringVar(value=os.path.join(os.path.expanduser("~"), "Videos", "SmartCut"))
        fo = tk.Frame(g, bg=PANEL)
        t_entry(fo, self.v_out).pack(side="left", fill="x", expand=True, ipady=3)
        self.btn(fo, "…", self.pick_out, padx=10, pady=4).pack(side="left", padx=(4, 0))
        row(7, "Thư mục xuất", fo)
        for k, v in (("min", self.v_min), ("sec", self.v_sec), ("len", self.v_len), ("bal", self.v_bal), ("pn", self.v_pn), ("short", self.v_short), ("copy", self.v_copy), ("out", self.v_out)):
            pg.reg("even_" + k, v)

        tk.Label(right, bg=BG, fg=MUTED, justify="left", wraplength=360, anchor="nw",
                 text="Tạo project CapCut: đoạn cắt xếp sẵn trên dòng thời gian theo thứ tự video 1 → n, trỏ thẳng vào video gốc (không mã hóa lại, giữ nguyên tỉ lệ). "
                      "Project được ghi thẳng vào danh sách CapCut: nếu CapCut đang mở thì phải đóng và mở lại CapCut mới thấy — xong project Auto Studio sẽ hỏi để đóng/mở lại CapCut giúp. Không được xóa/di chuyển video gốc.\n\n"
                      "Muốn cắt theo LỜI REVIEW (nghe giọng, khớp cảnh): bấm «Cắt theo lời review» ở thanh chọn phía trên.").pack(fill="x", pady=(10, 0))

    # ------------------------------------------------------------ chung
    def say(self, t, pct=None):
        self.q.put(("st", t, pct))

    def pump(self):
        try:
            while True:
                m = self.q.get_nowait()
                if m[0] == "st":
                    self.lbl_st.config(text=m[1])
                    if m[2] is not None:
                        self.pb["value"] = m[2]
                elif m[0] == "done":
                    self.set_busy(False)
                    if m[1]:
                        m[1]()
                elif m[0] == "call":
                    m[1]()
        except queue.Empty:
            pass
        self.after(100, self.pump)

    def set_busy(self, b):
        self.busy = b
        for w in (self.b_an, self.b_ex, self.b_cc, self.b_ed):
            w.config(state="disabled" if b else "normal")
        self.page.on_busy()

    def model_name(self):
        return "medium"

    def refresh_data(self):
        """Cat deu KHONG can du lieu AI (khong nghe giong): chay duoc ngay, khong hien do 'chua tai'."""
        try:
            self.lbl_data.config(text="Cắt đều: không cần dữ liệu AI, dùng được ngay%s." % (" · giải mã video bằng GPU khi máy hỗ trợ" if core.hw_on() else ""), fg=OK)
        except Exception:
            pass

    def stop(self):
        if not self.busy:
            self.say("Không có gì đang chạy.", None)
            return
        self.cancel = True
        n = core.kill_children()
        self.say("Đang dừng… (đã tắt %d tiến trình ffmpeg)" % n, None)

    def reset_results(self):
        self.clips = []
        self.banned = set()
        self.quota = {}
        try:
            self.rv.delete(*self.rv.get_children())
            self.lbl_res.config(text="")
        except Exception:
            pass

    def pick_out(self):
        d = filedialog.askdirectory(parent=self)
        if d:
            self.v_out.set(d)

    def pick_cc(self):
        d = filedialog.askdirectory(title="Chọn thư mục com.lveditor.draft của CapCut", parent=self)
        if d:
            self.page.v_cc.set(d)

    def open_edit(self):
        if self.busy:
            return
        if not self.clips:
            messagebox.showinfo("SmartCut", "Bấm 'Phân tích & chọn cảnh' trước.", parent=self)
            return
        files = self.page.files
        cuts = [(files[c["v"]], c["start"], c["end"] - c["start"]) for c in self.clips]
        if not self.v_subs.get():
            self.page.app.open_cuts_in_edit(cuts)
            return
        from . import asr
        import edit_autosub
        if not asr.have():
            if messagebox.askyesno("SmartCut", "Chưa có thư viện nghe giọng (faster-whisper) nên chưa tạo được phụ đề tự động.\n\nMở các cảnh trong Edit không kèm phụ đề?", parent=self):
                self.page.app.open_cuts_in_edit(cuts)
            return
        model, ready = edit_autosub.pick_model(asr, self.model_name())
        if not ready and not messagebox.askyesno("SmartCut", "Chưa tải mô hình nghe giọng «%s» (vài trăm MB đến ~1,5 GB, cần internet, chỉ tải lần đầu).\n\nTải rồi tạo phụ đề?" % model, parent=self):
            return
        self.cancel = False
        self.set_busy(True)
        threading.Thread(target=self.work_open_edit, args=(cuts, model), daemon=True).start()

    def work_open_edit(self, cuts, model):
        """Nghe tieng cua cac canh da chon (noi lien tiep dung thu tu) -> dong phu de -> mo trong Edit. Nghe loi thi van mo canh, khong kem phu de."""
        cues = None
        try:
            from . import asr
            import edit_align, edit_autosub
            self.page.need_ffmpeg(self.say, lambda: self.cancel)
            ff = core.ffmpeg()
            clips = edit_align.cuts_to_clips(ff, cuts)
            self.say("Đang nghe lời nói của %d cảnh để tạo phụ đề…" % len(clips), 3)
            tr = edit_autosub.make_transcriber(asr, model, lambda f: self.say("Đang nghe lời nói để tạo phụ đề… %d%%" % int(f * 100), 3 + 95 * f), lambda: self.cancel)
            cues, _ = edit_autosub.auto_cues(ff, clips, tr, lambda: self.cancel)
            self.say("Xong! %d dòng phụ đề — đang mở trong Edit." % len(cues) if cues else "Không nghe thấy lời nói nào trong các cảnh — mở trong Edit không kèm phụ đề.", 100)
        except Exception as e:
            if self.cancel:
                self.say("Đã dừng.", 0)
                self.q.put(("done", None))
                return
            self.say("Không tạo được phụ đề (%s) — vẫn mở các cảnh trong Edit." % str(e).splitlines()[0][:160], 100)
            cues = None
        self.q.put(("call", lambda: self.page.app.open_cuts_in_edit(cuts, None, cues or None)))
        self.q.put(("done", None))

    def open_out(self):
        p = getattr(self, "last_out", None) or self.v_out.get()
        if os.path.isdir(p):
            try:
                os.startfile(p)
            except AttributeError:
                subprocess.Popen(["xdg-open", p])

    # ------------------------------------------------------------ phan tich + chon
    def read_cfg(self):
        try:
            target = int(float(self.v_min.get() or 0)) * 60 + float(self.v_sec.get() or 0)
            L = float(str(self.v_len.get()).replace(",", ".") or 4)
        except Exception:
            raise ValueError("Thời lượng đích và độ dài mỗi cảnh phải là số hợp lệ.")
        if target <= 0 or L <= 0.5:
            raise ValueError("Thời lượng đích phải > 0 và mỗi cảnh ≥ 1 giây.")
        if L > target:
            raise ValueError("Mỗi cảnh dài hơn cả thời lượng đích.")
        return target, L

    def start_plan(self):
        if self.busy:
            return
        if not self.page.files:
            messagebox.showinfo("SmartCut", "Hãy thêm video trước (khung «Video nguồn» ở trên).", parent=self)
            return
        try:
            target, L = self.read_cfg()
        except ValueError as e:
            messagebox.showwarning("SmartCut", str(e), parent=self)
            return
        self.banned = set()
        self.cancel = False
        self.set_busy(True)
        threading.Thread(target=self.work_plan, args=(target, L), daemon=True).start()

    def work_plan(self, target, L):
        files = list(self.page.files)
        try:
            self.page.need_ffmpeg(self.say, lambda: self.cancel)
            todo = []
            for i, p in enumerate(files):
                try:
                    sig = (os.path.getsize(p), int(os.path.getmtime(p)))
                except OSError:
                    sig = None
                if p in self.an and self.an[p].get("_sig") == sig:
                    continue
                todo.append((i, p, sig))
            n = len(todo)
            if n:
                fr, done, lk = {p: 0.0 for _, p, _ in todo}, [0], threading.Lock()
                abort = threading.Event()
                t0 = time.time()

                def report():
                    with lk:
                        pct = 100.0 * sum(fr.values()) / n
                        k = done[0]
                    self.say("Đang phân tích %d video cùng lúc (xong %d/%d, %d%%)%s…" % (min(n, WORKERS), k, n, pct, ", GPU giải mã" if core.hw_on() else ""), pct)

                def one(i, p, sig):
                    def cb(f):
                        fr[p] = f
                        report()
                    stop = lambda: self.cancel or abort.is_set()
                    d = core.analyze(p, lambda f: cb(.7 * f), stop)
                    textcard.attach(p, d, lambda f: cb(.7 + .3 * f), stop)      # loai canh chi co nen va chu
                    d["scenes"] = core.scenes_of(d)
                    d["_sig"] = sig
                    self.an[p] = d
                    with lk:
                        fr[p] = 1.0
                        done[0] += 1
                    report()
                workers = max(1, min(WORKERS, n))
                errs = []
                with ThreadPoolExecutor(max_workers=workers) as ex:
                    futs = [ex.submit(one, *t) for t in todo]
                    for f in futs:
                        try:
                            f.result()
                        except BaseException as e:
                            errs.append(e)
                            abort.set()
                if errs:
                    stop = [e for e in errs if "Đã dừng" in str(e)]
                    raise (stop[0] if self.cancel and stop else next((e for e in errs if "Đã dừng" not in str(e)), errs[0]))
                self.say("Đã phân tích %d video trong %d giây." % (n, int(time.time() - t0)), 100)
            self.q.put(("call", lambda: self.finish_plan(target, L)))
            self.q.put(("done", None))
        except Exception as e:
            self.say("Đã dừng." if self.cancel else "Lỗi: %s" % e, 0)
            self.q.put(("done", None))

    def finish_plan(self, target, L):
        self.replan(target, L)
        self.say("Xong. Xem các cảnh đã chọn, bỏ cảnh nào không ưng rồi bấm Xuất.", 100)

    def replan(self, target=None, L=None):
        files = self.page.files
        if target is None:
            target, L = self.read_cfg()
        an = [self.an[p] for p in files if p in self.an]
        if len(an) != len(files):
            return
        clips, info = core.plan(an, target, L, balance=float(self.v_bal.get()), banned=self.banned, allow_short=self.v_short.get())
        self.clips, self.info = clips, info
        self.quota = {p: info["quota"][i] for i, p in enumerate(files)}
        self.page.refresh_list()
        self.rv.delete(*self.rv.get_children())
        for k, c in enumerate(clips):
            self.rv.insert("", "end", iid=str(k), values=(k + 1, "%d. %s" % (c["v"] + 1, os.path.basename(files[c["v"]])), fmt(c["start"]) if c["start"] >= 60 else "%.1fs" % c["start"],
                                                            fmt(c["end"]) if c["end"] >= 60 else "%.1fs" % c["end"], "%.0f%%" % max(0, c["score"] * 100)))
        msg = "%d cảnh × %.2fs = %s (đích %s)" % (len(clips), info["Le"], fmt(info["total"]), fmt(target))
        if info.get("L_auto"):
            msg += " — không đủ cảnh %.1fs để tới thời lượng đích nên tự đổi mỗi cảnh thành %.1fs" % (info["L_req"], info["Le"])
        if info["missing"]:
            msg += " — THIẾU %d cảnh: không đủ cảnh phù hợp (giảm thời lượng đích, giảm độ dài mỗi cảnh hoặc bật 'cho phép cảnh ngắn')" % info["missing"]
        self.lbl_res.config(text=msg, fg=BAD if info["missing"] else OK)

    def ban_sel(self):
        sel = self.rv.selection()
        if not sel or not self.clips:
            return
        c = self.clips[int(sel[0])]
        self.banned.add((c["v"], round(c["start"], 1)))
        try:
            self.replan()
        except Exception as e:
            messagebox.showwarning("SmartCut", str(e), parent=self)

    def show_thumb(self, _e=None):
        sel = self.rv.selection()
        if not sel:
            return
        c = self.clips[int(sel[0])]
        src = self.page.files[c["v"]]
        mid = (c["start"] + c["end"]) / 2

        def job():
            dst = os.path.join(tempfile.gettempdir(), "smartcut_thumb.png")
            try:
                os.remove(dst)
            except OSError:
                pass
            self.page.need_ffmpeg(lambda *a: None, lambda: False)
            if core.thumb(src, mid, dst, 300):
                def put():
                    try:
                        self._thumb = tk.PhotoImage(file=dst)
                        self.thumb_lbl.config(image=self._thumb, text="", width=self._thumb.width(), height=self._thumb.height())
                    except Exception:
                        pass
                self.q.put(("call", put))
        threading.Thread(target=job, daemon=True).start()

    # ------------------------------------------------------------ capcut
    def start_capcut(self):
        if self.busy:
            return
        if not self.clips:
            messagebox.showinfo("SmartCut", "Bấm 'Phân tích & chọn cảnh' trước.", parent=self)
            return
        self.cancel = False
        self.set_busy(True)
        threading.Thread(target=self.work_capcut, daemon=True).start()

    def work_capcut(self):
        from . import capcut
        try:
            try:
                import pycapcut  # noqa
            except ImportError:
                raise RuntimeError("Thiếu thư viện pycapcut. Cài lại bằng build.bat (cần internet) hoặc dùng nút xuất mp4 rời.")
            name = capcut.clean_name(self.v_pn.get(), capcut.stamp())
            self.say("Đang tạo project CapCut…", 20)
            path, tot, info = capcut.make_draft(self.page.v_cc.get().strip(), name, self.clips, self.page.files)
            name = os.path.basename(path)
            self.last_out = path
            self.say("Xong! Project '%s' (%.0f giây, %d đoạn). %s" % (name, tot, len(self.clips), capcut.done_note(info)), 100)
            self.q.put(("call", lambda: capcut.offer_restart(self, info, path, self.say)))
        except Exception as e:
            self.say("Lỗi: %s" % e, 0)
        self.q.put(("done", None))

    # ------------------------------------------------------------ xuat
    def start_export(self):
        if self.busy:
            return
        if not self.clips:
            messagebox.showinfo("SmartCut", "Bấm 'Phân tích & chọn cảnh' trước.", parent=self)
            return
        out = self.v_out.get().strip()
        if not out:
            return
        out = os.path.join(out, time.strftime("SmartCut_%Y%m%d_%H%M%S"))
        try:
            os.makedirs(out, exist_ok=True)
        except Exception as e:
            messagebox.showerror("SmartCut", "Không tạo được thư mục: %s" % e, parent=self)
            return
        self.cancel = False
        self.set_busy(True)
        threading.Thread(target=self.work_export, args=(out,), daemon=True).start()

    def work_export(self, out):
        asp = "keep"
        rows = []
        files = self.page.files
        try:
            self.page.need_ffmpeg(self.say, lambda: self.cancel)
            n = len(self.clips)
            for k, c in enumerate(self.clips, 1):
                if self.cancel:
                    raise RuntimeError("Đã dừng")
                src = files[c["v"]]
                name = "%02d_v%02d_%s.mp4" % (k, c["v"] + 1, ("%.1f" % c["start"]).replace(".", "s"))
                self.say("Đang cắt %d/%d: %s" % (k, n, name), 100 * (k - 1) / n)
                core.export_clip(src, c["start"], c["end"] - c["start"], os.path.join(out, name), asp, self.v_copy.get())
                rows.append([k, name, os.path.basename(src), "%.2f" % c["start"], "%.2f" % c["end"], "%.0f%%" % max(0, c["score"] * 100)])
            with open(os.path.join(out, "danh_sach.csv"), "w", newline="", encoding="utf-8-sig") as f:
                w = csv.writer(f)
                w.writerow(["STT", "File", "Video nguồn", "Từ (giây)", "Đến (giây)", "Điểm đẹp"])
                w.writerows(rows)
            self.last_out = out
            self.say("Xong! Đã xuất %d đoạn vào: %s" % (n, out), 100)
        except Exception as e:
            self.say("Đã dừng." if self.cancel else "Lỗi: %s" % e, 0)
        self.q.put(("done", None))
