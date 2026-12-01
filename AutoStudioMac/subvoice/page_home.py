# -*- coding: utf-8 -*-
"""Trang chu: thong tin, bo nho RAM, quan ly cache, cai dat chung, sao luu cau hinh."""
import json, os, threading, time, zipfile
import tkinter as tk
from tkinter import filedialog, messagebox

from . import browser, cachemgr, hosttheme, memory, store
from .cachedlg import CacheDialog
from .ui import *


class HomePage(Page):
    key, title = "home", "Trang chủ"

    def __init__(self, master, shell):
        super().__init__(master, shell)
        self._cache_job = None
        self._tick_job = None
        tk.Label(self, text="Trang chủ" if hosttheme.THEME is None else "Dữ liệu, bộ nhớ & sao lưu", bg=BG, fg=TEXT, font=FONTH).pack(anchor="w", padx=22, pady=(16, 6))
        body = tk.Frame(self, bg=BG)
        body.pack(fill="both", expand=True, padx=22)

        s = section(body, "Thông tin")
        self.lb_ver = lbl(s, "", MUTED)
        self.lb_ver.pack(anchor="w")
        r = tk.Frame(s, bg=PANEL)
        r.pack(fill="x", pady=(4, 0))
        self.lb_dir = lbl(r, "", MUTED, FONTS)
        self.lb_dir.pack(side="left")
        mkbtn(r, "Mở thư mục dữ liệu", lambda: open_path(store.DATA if os.path.isdir(store.DATA) else os.path.expanduser("~")), padx=10, pady=3, font=FONTS).pack(side="right")

        m = section(body, "Bộ nhớ (RAM)")
        self.lb_ram = lbl(m, "", TEXT)
        self.lb_ram.pack(anchor="w")
        self.lb_sys = lbl(m, "", MUTED, FONTS)
        self.lb_sys.pack(anchor="w", pady=(2, 0))
        self.lb_br = lbl(m, "", MUTED, FONTS)
        self.lb_br.pack(anchor="w", pady=(2, 0))
        b = tk.Frame(m, bg=PANEL)
        b.pack(fill="x", pady=(8, 0))
        mkbtn(b, "⟲ Giải phóng RAM", self.free_ram, bg=ACCENT, padx=12, pady=5).pack(side="left")
        self.btn_close_br = mkbtn(b, "Đóng trình duyệt AI của SubVoice".replace("SubVoice", APP), self.close_browser, padx=12, pady=5)
        self.btn_close_br.pack(side="left", padx=8)
        lbl(m, "Trình duyệt AI (Chrome/Edge…) là phần ngốn RAM nhất khi dịch qua web. Dịch qua API gần như không tốn RAM.", MUTED, FONTS, wraplength=760, justify="left").pack(anchor="w", pady=(8, 0))

        c = section(body, "Cache & dung lượng")
        r2 = tk.Frame(c, bg=PANEL)
        r2.pack(fill="x")
        mkbtn(r2, "🧹 Quản lý cache…", self.open_cache, padx=12, pady=5).pack(side="left")
        self.lb_cache = lbl(r2, "Đang tính…", MUTED)
        self.lb_cache.pack(side="left", padx=12)

        g = section(body, "Cài đặt chung")
        check(g, "Tự đóng trình duyệt AI khi dịch xong (nhẹ máy; đăng nhập vẫn được nhớ cho lần sau)", shell.v_close_browser).pack(anchor="w")
        check(g, "Báo bằng hộp thoại + âm thanh khi dịch xong / có lỗi", shell.v_notify).pack(anchor="w", pady=(4, 0))

        k = section(body, "Sao lưu cấu hình")
        lbl(k, "Sao lưu cấu hình, kho prompt và danh sách trang web ra một tệp .zip (không kèm bản dịch). API key chỉ kèm khi bạn đồng ý.", MUTED, FONTS, wraplength=760, justify="left").pack(anchor="w")
        kb = tk.Frame(k, bg=PANEL)
        kb.pack(fill="x", pady=(6, 0))
        mkbtn(kb, "Sao lưu cấu hình…", self.backup, padx=12, pady=5).pack(side="left")
        mkbtn(kb, "Khôi phục cấu hình…", self.restore, padx=12, pady=5).pack(side="left", padx=8)

    # ---------------------------------------------------------------- hien thi
    def on_show(self):
        from . import __version__
        if hosttheme.THEME is not None:
            self.lb_ver.configure(text="%s %s — lồng tiếng CapCut, dịch phụ đề SRT bằng AI, lấy phụ đề từ video. Dữ liệu của phần Dịch / Lấy sub nằm ở thư mục dưới đây." % (APP, hosttheme.VERSION or ""))
        else:
            self.lb_ver.configure(text="SubVoice %s — dịch phụ đề SRT bằng AI (web / API). Bản dịch luôn lưu thành tệp riêng, không đụng tệp gốc." % __version__)
        self.lb_dir.configure(text="Thư mục dữ liệu: %s" % store.DATA)
        self.tick()
        self.calc_cache()

    def tick(self):
        if self._tick_job is not None:
            try:
                self.after_cancel(self._tick_job)
            except Exception:
                pass
            self._tick_job = None
        if self.shell.current != self.key:                # da chuyen sang trang khac: dung do, khi quay lai on_show se chay lai
            return
        p = memory.process_mb()
        self.lb_ram.configure(text="SubVoice đang dùng: %s".replace("SubVoice", APP) % (("%.0f MB RAM" % p) if p is not None else "không đo được"))
        sy = memory.system_mb()
        if sy:
            self.lb_sys.configure(text="RAM trống của máy: %.1f GB / %.1f GB" % (sy[0] / 1024, sy[1] / 1024))
        up = browser.port_open()
        self.lb_br.configure(text="Trình duyệt AI của SubVoice: %s".replace("SubVoice", APP) % ("ĐANG CHẠY (cổng %d) — đang chiếm RAM" % browser.PORT if up else "đã đóng"), fg=ORANGE if up else MUTED)
        self.btn_close_br.configure(state="normal" if up else "disabled")
        self._tick_job = self.after(2500, self.tick)

    def free_ram(self):
        a, b = memory.release()
        if a is not None and b is not None:
            self.shell.status("Đã giải phóng RAM: %.0f MB → %.0f MB" % (a, b))
        self.tick()

    def close_browser(self):
        if self.shell.any_busy():
            messagebox.showwarning("SubVoice", "Đang dịch. Hãy bấm Dừng hoặc đợi dịch xong rồi mới đóng trình duyệt.")
            return
        ok = False
        try:
            from playwright.sync_api import sync_playwright
            pw = sync_playwright().start()
            try:
                b = pw.chromium.connect_over_cdp("http://127.0.0.1:%d" % browser.PORT)
                b.new_browser_cdp_session().send("Browser.close")
                ok = True
            finally:
                pw.stop()
        except Exception as e:
            store.log("Dong trinh duyet loi: %s" % e)
        self.shell.status("Đã gửi lệnh đóng trình duyệt AI." if ok else "Không đóng được trình duyệt (hãy tự đóng cửa sổ đó).")
        self.after(1200, self.tick)

    def calc_cache(self):
        def go():
            total = 0
            for it in cachemgr.items():
                if it["kind"] in ("safe", "log", "work"):
                    total += cachemgr.measure(it["paths"])[0]
            try:
                self.after(0, lambda: self.lb_cache.configure(text="Cache & dữ liệu tạm đang chiếm %s (chưa tính hồ sơ đăng nhập)." % memory.fmt_size(total)))
            except Exception:
                pass
        threading.Thread(target=go, daemon=True).start()

    def open_cache(self):
        CacheDialog(self.winfo_toplevel(), on_change=self.calc_cache)

    # ---------------------------------------------------------------- sao luu
    def backup(self):
        keys = messagebox.askyesnocancel("Sao lưu cấu hình", "Có kèm API key trong bản sao lưu không?\n(Chọn 'Không' để an toàn hơn nếu bạn định gửi tệp cho người khác.)")
        if keys is None:
            return
        p = filedialog.asksaveasfilename(title="Lưu bản sao lưu", defaultextension=".zip", initialfile="SubVoice_backup_%s.zip".replace("SubVoice", APP) % time.strftime("%Y%m%d_%H%M"),
                                         filetypes=[("Tệp zip", "*.zip")])
        if not p:
            return
        self.shell.save_cfg_now()
        try:
            with zipfile.ZipFile(p, "w", zipfile.ZIP_DEFLATED) as z:
                cfg = json.load(open(store.CONFIG, encoding="utf-8")) if os.path.exists(store.CONFIG) else {}
                if not keys:
                    for v in (cfg.get("api") or {}).values():
                        if isinstance(v, dict):
                            v["key"] = ""
                z.writestr("config.json", json.dumps(cfg, ensure_ascii=False, indent=2))
                for f in (store.PROMPTS, store.SITES):
                    if os.path.exists(f):
                        z.write(f, os.path.basename(f))
            messagebox.showinfo("Sao lưu cấu hình", "Đã lưu: %s" % p)
        except Exception as e:
            messagebox.showerror("Sao lưu cấu hình", "Không sao lưu được:\n%s" % e)

    def restore(self):
        p = filedialog.askopenfilename(title="Chọn bản sao lưu", filetypes=[("Tệp zip", "*.zip")])
        if not p:
            return
        if not messagebox.askyesno("Khôi phục cấu hình", "Cấu hình, prompt và danh sách trang web hiện tại sẽ bị thay bằng bản sao lưu.\nTiếp tục?"):
            return
        try:
            with zipfile.ZipFile(p) as z:
                names = set(z.namelist())
                os.makedirs(store.DATA, exist_ok=True)
                for n in ("config.json", "prompts.json", "sites.json"):
                    if n in names:
                        json.loads(z.read(n).decode("utf-8"))                 # kiem tra hop le truoc khi ghi
                for n in ("config.json", "prompts.json", "sites.json"):
                    if n in names:
                        with open(os.path.join(store.DATA, n), "wb") as f:
                            f.write(z.read(n))
            self.shell.freeze_cfg()
            messagebox.showinfo("Khôi phục cấu hình", "Đã khôi phục. Hãy đóng và mở lại SubVoice để áp dụng.")
        except Exception as e:
            messagebox.showerror("Khôi phục cấu hình", "Không khôi phục được:\n%s" % e)
