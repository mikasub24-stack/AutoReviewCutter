# -*- coding: utf-8 -*-
"""Hop thoai «Hieu ung lam mo» (che sub cu): chon hieu ung + do mo; nut ⬇ Tai de CapCut tai hieu ung; nut 🔎 Tim hieu ung «Mo» ban da tu gan trong project CapCut cua minh."""
import queue, threading
import tkinter as tk
from tkinter import messagebox

import blurfx, projects
import theme
from theme import BG, PANEL, INPUT, BORDER, TEXT, MUTED, DIM, GREEN, ORANGE, RED, FONT, FONTB, FONTS, Btn, Slider, label, dark_titlebar


class BlurDialog(tk.Toplevel):
    """cover = dict da chuan hoa (looks.norm_cover); root = thu muc project CapCut; avail = [(khoa, nhan, ghi chu)] hieu ung co trong pycapcut; on_ok(fx, level, learned, place)."""

    def __init__(self, parent, cover, root, avail, on_ok, log=lambda s: None):
        super().__init__(parent)
        self.withdraw()
        self.title("Hiệu ứng làm mờ — che sub cũ")
        self.configure(bg=BG)
        self.transient(parent.winfo_toplevel())
        self.resizable(False, False)
        self.root_dir, self.avail, self.on_ok, self.log = root, list(avail), on_ok, log
        self.q = queue.Queue()
        self.found = []                                           # ket qua quet project (dict cua blurfx.scan)
        self.learned = cover.get("learned")                       # {name, entry} dang dung (hoac None)
        self.level = tk.DoubleVar(value=float(cover.get("level", blurfx.DEFAULT_LEVEL)))
        self.place = tk.StringVar(value="clip" if cover.get("place") == "clip" else "fx")
        keys = [k for k, _, _ in self.avail]
        cur = cover.get("fx") if cover.get("fx") in keys else (keys[0] if keys else "")
        self.sel = tk.StringVar(value="L:cur" if self.learned else ("K:" + cur if cur else ""))

        body = tk.Frame(self, bg=BG)
        body.pack(padx=18, pady=(14, 0), fill="both")
        label(body, "Thanh che sub là MỘT thanh liền (không cắt theo video): căn chỉnh xong chỉ kéo dài ra theo video. "
                   "CapCut chỉ hiện hiệu ứng khi nó đã được TẢI về máy.", MUTED, FONTS, wraplength=620, justify="left").pack(anchor="w", pady=(0, 8))

        box = self.group(body, "0. Đặt hiệu ứng ở đâu trong CapCut")
        for val, text, note in (("fx", "Trên TRACK HIỆU ỨNG  (khuyên dùng)", "clip hiệu ứng thật: kéo dài / ngắn, đổi độ mờ, đổi hiệu ứng ngay trong CapCut. Mờ cả khung hình trong đoạn đó; muốn giới hạn vùng thì chỉnh trong CapCut."),
                                ("clip", "Clip video + mặt nạ  (kiểu cũ)", "chỉ mờ dải sub nhưng nằm ở track video (CapCut thấy như 1 clip hình, không chỉnh như hiệu ứng).")):
            r = tk.Frame(box, bg=PANEL)
            r.pack(fill="x", pady=1)
            tk.Radiobutton(r, text=text, value=val, variable=self.place, bg=PANEL, fg=TEXT, selectcolor=INPUT, activebackground=PANEL, activeforeground=TEXT, font=FONT, anchor="w",
                           highlightthickness=0, bd=0, relief="flat", cursor="hand2").pack(anchor="w")
            label(r, note, DIM, FONTS, wraplength=580, justify="left").pack(anchor="w", padx=(24, 0))

        box = self.group(body, "1. Hiệu ứng «Mờ» bạn đã dùng thủ công trong CapCut  (chắc đúng nhất)")
        label(box, "Trong CapCut: kéo hiệu ứng «Mờ» bạn hay dùng vào 1 clip bất kỳ của MỘT project (không phải project «%s»), đóng project, rồi bấm nút dưới. "
                   "Tool lấy đúng hiệu ứng đó để dùng." % projects.PROBE_NAME, DIM, FONTS, wraplength=600, justify="left").pack(anchor="w")
        r = tk.Frame(box, bg=PANEL)
        r.pack(fill="x", pady=(6, 0))
        self.btn_scan = Btn(r, "🔎  Tìm trong project CapCut của tôi", self.scan, kind="primary", pady=5, padx=14, font=FONTS)
        self.btn_scan.pack(side="left")
        self.lbl_scan = label(r, "", MUTED, FONTS, wraplength=330, justify="left")
        self.lbl_scan.pack(side="left", padx=10)
        self.learn_box = tk.Frame(box, bg=PANEL)
        self.learn_box.pack(fill="x", pady=(4, 0))

        box = self.group(body, "2. Hiệu ứng có sẵn trong thư viện  (bấm ⬇ Tải để CapCut tải về máy)")
        self.lib_box = tk.Frame(box, bg=PANEL)
        self.lib_box.pack(fill="x")
        if self.avail:
            for k, lab, note in self.avail:
                r = tk.Frame(self.lib_box, bg=PANEL)
                r.pack(fill="x", pady=1)
                tk.Radiobutton(r, text=lab, value="K:" + k, variable=self.sel, bg=PANEL, fg=TEXT, selectcolor=INPUT, activebackground=PANEL, activeforeground=TEXT,
                               font=FONT, anchor="w", command=self.refresh_note, highlightthickness=0, bd=0, relief="flat", cursor="hand2").pack(side="left")
                label(r, "  " + note, DIM, FONTS).pack(side="left")
                Btn(r, "⬇ Tải", lambda k=k: self.download([k]), kind="soft", pady=2, padx=10, font=FONTS).pack(side="right")
            r = tk.Frame(box, bg=PANEL)
            r.pack(fill="x", pady=(8, 0))
            Btn(r, "⬇  Tải tất cả %d hiệu ứng vào CapCut" % len(self.avail), lambda: self.download([k for k, _, _ in self.avail]), kind="soft", pady=4, padx=14, font=FONTS).pack(side="left")
            self.lbl_dl = label(r, "", MUTED, FONTS, wraplength=330, justify="left")
            self.lbl_dl.pack(side="left", padx=10)
        else:
            label(self.lib_box, "Bản thư viện pycapcut đang cài không có hiệu ứng làm mờ nào.", ORANGE, FONTS).pack(anchor="w")
            self.lbl_dl = label(box, "", MUTED, FONTS)

        box = self.group(body, "3. Độ mờ")
        r = tk.Frame(box, bg=PANEL)
        r.pack(fill="x")
        Slider(r, self.level, 0, 100, 1, width=260, fmt="%.0f").pack(side="left")
        label(r, "  0 = không mờ · 100 = mờ nhất (80 là đủ che chữ)", DIM, FONTS).pack(side="left")
        self.lbl_now = label(body, "", TEXT, FONTS, wraplength=620, justify="left")
        self.lbl_now.pack(anchor="w", pady=(2, 0))

        bar = tk.Frame(self, bg=BG)
        bar.pack(fill="x", padx=18, pady=14)
        Btn(bar, "Xong", self.save, kind="primary", padx=26).pack(side="right")
        Btn(bar, "Hủy", self.destroy, kind="soft", padx=20).pack(side="right", padx=8)
        self.fill_learned()
        self.refresh_note()
        self.bind("<Escape>", lambda e: self.destroy())
        self.after(150, self.poll)
        self.update_idletasks()
        try:
            px, py = parent.winfo_toplevel().winfo_rootx(), parent.winfo_toplevel().winfo_rooty()
            self.geometry("+%d+%d" % (px + 60, py + 30))
        except tk.TclError:
            pass
        dark_titlebar(self)
        self.deiconify()
        self.grab_set()

    def group(self, parent, title):
        f = tk.Frame(parent, bg=PANEL, highlightbackground=BORDER, highlightthickness=1)
        f.pack(fill="x", pady=(0, 8))
        tk.Label(f, text=title, bg=PANEL, fg=TEXT, font=FONTB).pack(anchor="w", padx=12, pady=(8, 0))
        inner = tk.Frame(f, bg=PANEL)
        inner.pack(fill="x", padx=12, pady=(4, 10))
        theme.round_corners(f, PANEL, None, BORDER)
        return inner

    # ------------------------------------------------------------ hieu ung da hoc
    def fill_learned(self):
        for w in self.learn_box.winfo_children():
            w.destroy()
        rows = []
        if self.learned:
            rows.append(("L:cur", "Đang dùng: %s" % blurfx.describe_learned(self.learned), "đã học trước đó"))
        for i, e in enumerate(self.found):
            cur = self.learned and self.learned["entry"].get("effect_id") == e["entry"].get("effect_id") and self.learned["entry"].get("resource_id") == e["entry"].get("resource_id")
            if cur:
                continue
            where = {"clip": "gắn lên clip", "bar": "thanh hiệu ứng"}.get(e["kind"], e["kind"] or "")
            rows.append(("L:%d" % i, "%s  ·  project «%s»%s" % (blurfx.describe_learned(e), e["project"], (" · " + where) if where else ""), ""))
        for val, text, note in rows:
            r = tk.Frame(self.learn_box, bg=PANEL)
            r.pack(fill="x", pady=1)
            tk.Radiobutton(r, text=text, value=val, variable=self.sel, bg=PANEL, fg=TEXT, selectcolor=INPUT, activebackground=PANEL, activeforeground=TEXT, font=FONT,
                           anchor="w", command=self.refresh_note, highlightthickness=0, bd=0, relief="flat", cursor="hand2").pack(side="left")
            if note:
                label(r, "  " + note, DIM, FONTS).pack(side="left")
        if not rows:
            label(self.learn_box, "Chưa có hiệu ứng nào được học.", DIM, FONTS).pack(anchor="w")

    def scan(self):
        self.btn_scan.configure(state="disabled")
        self.lbl_scan.configure(text="Đang quét các project CapCut mới nhất…", fg=MUTED)

        def work():
            try:
                res, seen, locked = blurfx.scan(self.root_dir, 40, 45.0)
                res = [e for e in res if not str(e.get("project", "")).startswith(projects.PROBE_NAME)]
                self.q.put(("scan", res, seen, locked, ""))
            except Exception as e:                                # noqa
                self.q.put(("scan", [], 0, 0, "%s: %s" % (type(e).__name__, str(e)[:120])))
        threading.Thread(target=work, daemon=True).start()

    def download(self, keys):
        self.lbl_dl.configure(text="Đang tạo project tải hiệu ứng…", fg=MUTED)

        def work():
            try:
                path, got, missing = projects.create_blur_probe(self.root_dir, keys, self.log)
                self.q.put(("dl", path, got, missing, ""))
            except Exception as e:                                # noqa
                self.q.put(("dl", "", [], [], "%s: %s" % (type(e).__name__, str(e)[:300])))
        threading.Thread(target=work, daemon=True).start()

    def poll(self):
        try:
            while True:
                m = self.q.get_nowait()
                if m[0] == "scan":
                    _, res, seen, locked, err = m
                    self.btn_scan.configure(state="normal")
                    self.found = res
                    if err:
                        self.lbl_scan.configure(text="Lỗi khi quét: " + err, fg=RED)
                    elif res:
                        self.lbl_scan.configure(text="Thấy %d hiệu ứng làm mờ trong %d project — chọn cái bạn dùng rồi bấm Xong." % (len(res), seen) +
                                                (" (%d project mã hóa, không đọc được)" % locked if locked else ""), fg=GREEN)
                        if not self.learned or self.sel.get() not in ("L:cur",):
                            self.sel.set("L:0")
                    else:
                        self.lbl_scan.configure(text="Không thấy hiệu ứng «Mờ» nào trong %d project%s. Hãy áp hiệu ứng «Mờ» vào 1 clip trong CapCut, đóng project rồi quét lại." %
                                                (seen, (" (+%d project mã hóa)" % locked) if locked else ""), fg=ORANGE)
                    self.fill_learned()
                    self.refresh_note()
                elif m[0] == "dl":
                    _, path, got, missing, err = m
                    if err:
                        self.lbl_dl.configure(text="Không tạo được: " + err[:200], fg=RED)
                        messagebox.showerror("Không tạo được project tải hiệu ứng", err, parent=self)
                    else:
                        self.lbl_dl.configure(text="Đã tạo project «%s» (%d hiệu ứng)." % (path.replace("\\", "/").rsplit("/", 1)[-1], len(got)), fg=GREEN)
                        lst = "\n".join("  %d. %s" % (i + 1, lab) for i, (_, lab) in enumerate(got))
                        messagebox.showinfo("Đã tạo project tải hiệu ứng",
                                            "Đã tạo project «%s» trong thư mục project CapCut, mỗi hiệu ứng 1 thanh (3 giây), theo thứ tự:\n%s\n\n"
                                            "Làm tiếp:\n1) Nếu CapCut đang mở: đóng rồi mở lại để thấy project mới.\n2) Mở project đó, đợi vài giây để CapCut tự tải hiệu ứng (cần mạng).\n"
                                            "3) Đóng project. Hiệu ứng đã tải thì dùng được ở mọi project.\n\n"
                                            "Nếu thanh hiệu ứng báo lỗi / không tải được: hiệu ứng trong thư viện không trùng với CapCut của bạn. Khi đó tự kéo hiệu ứng «Mờ» của bạn vào 1 clip "
                                            "ở project khác rồi dùng nút «Tìm trong project CapCut của tôi»." % (path.replace("\\", "/").rsplit("/", 1)[-1], lst), parent=self)
        except queue.Empty:
            pass
        if self.winfo_exists():
            self.after(150, self.poll)

    def refresh_note(self):
        s = self.sel.get()
        if s.startswith("L:"):
            e = self.learned if s == "L:cur" else (self.found[int(s[2:])] if s[2:].isdigit() and int(s[2:]) < len(self.found) else None)
            t = "Sẽ dùng hiệu ứng đã học từ project của bạn: %s." % blurfx.describe_learned(e) if e else ""
        elif s.startswith("K:"):
            t = "Sẽ dùng hiệu ứng thư viện: %s." % blurfx.label_of(s[2:])
        else:
            t = ""
        self.lbl_now.configure(text=t)

    def save(self):
        s = self.sel.get()
        fx, learned = None, None
        if s == "L:cur":
            learned = self.learned
        elif s.startswith("L:") and s[2:].isdigit() and int(s[2:]) < len(self.found):
            learned = blurfx.slim_learned(self.found[int(s[2:])])
        elif s.startswith("K:"):
            fx = s[2:]
        level = int(round(float(self.level.get())))
        place = "clip" if self.place.get() == "clip" else "fx"
        self.destroy()
        self.on_ok(fx, level, learned, place)
