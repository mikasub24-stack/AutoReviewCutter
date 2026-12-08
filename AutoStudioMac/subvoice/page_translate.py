# -*- coding: utf-8 -*-
"""Trang 'Dịch phụ đề': dịch SRT bằng AI qua web (Gemini/ChatGPT/Claude/…) hoặc API, bảng xem trước sửa chữ trực tiếp, lưu ra tệp riêng."""
import copy, os, queue, re, threading, time, traceback
import osx
import tkinter as tk
from tkinter import ttk, filedialog, messagebox, simpledialog

from . import apis, browser, drafts, matching, modelcache, srtio, store
from . import sites as sitelib
from . import translate as T
from .store import Cancelled, Fatal
from .ui import *
from .srtio import has_cjk

ICON = {"ok": "✓", "edit": "✎", "warn": "⚠", "miss": "✗", "pend": "…", "blank": "·"}
SHOW = [("all", "Tất cả các dòng"), ("problem", "Chỉ dòng cần xem (⚠ / thiếu)"), ("edited", "Chỉ dòng đã sửa tay"), ("empty", "Chỉ dòng chưa có bản dịch")]


def short_name(s):
    return "Custom URL" if s["key"] == "custom" else s["name"].split(" (")[0]


class TranslatePage(Page):
    key, title = "translate", "Dịch phụ đề"

    def __init__(self, master, shell):
        super().__init__(master, shell)
        self.cfg, self.prompts = shell.cfg, store.load_prompts()
        self.sites, self.sites_mtime = sitelib.all_sites(), self._sites_mtime()
        self.q, self.cancel = queue.Queue(), threading.Event()
        self._busy, self.entries, self.cache, self.loaded, self.label = False, [], None, "", "gemini"
        self.segs, self._rest_job = [], None
        self.dirty, self._edit, self._loading, self._api_cur, self._site_cur, self._tick = False, None, True, None, None, 0
        self.api_models, self.prompt_saved, self.run_info = {}, "", {}
        self._mbusy, self._mcancel, self._mtried, self._after_models, self._mc_mtime = False, threading.Event(), {}, None, self._models_mtime()   # tai danh sach model tu trang
        self.make_vars()
        self.build()
        self.load_vars()
        self._loading = False
        self.provider_changed(force=True)
        if self.cfg.get("srt") and os.path.exists(drafts.available_source(self.cfg["srt"])):
            self.load_srt(self.cfg["srt"], quiet=True)
        self.after(80, self.poll)
        self.say("Sẵn sàng. Chọn file SRT gốc, chọn nguồn dịch rồi bấm 'Bắt đầu dịch'. Bản dịch lưu thành TỆP RIÊNG — tệp gốc không bị sửa.", MUTED)

    @property
    def busy(self):
        return self._busy

    @property
    def mode(self):
        return "api" if self.nb.index(self.nb.select()) == 1 else ("web" if self.nb.index(self.nb.select()) == 0 else self.cfg.get("mode", "web"))

    # ------------------------------------------------------------------ bien
    def make_vars(self):
        S, B = tk.StringVar, tk.BooleanVar
        self.v_site, self.v_custom, self.v_login, self.v_browser, self.v_hide, self.v_smodel = S(), S(), B(), S(), B(), S()
        self.v_apik, self.v_key, self.v_base, self.v_amodel, self.v_savekeys, self.v_showkey = S(), S(), S(), S(), B(), B()
        self.v_batch, self.v_tabs, self.v_retries, self.v_timeout, self.v_delay, self.v_temp, self.v_maxtok, self.v_reload = S(), S(), S(), S(), S(), S(), S(), S()
        self.v_prompt, self.v_srt, self.v_out, self.v_redo, self.v_show = S(), S(), S(), B(), S()
        self.v_sendfmt, self.v_mprompt, self.v_mtime, self.v_automodels = S(), B(), B(), B()
        for v in (self.v_site, self.v_custom, self.v_login, self.v_browser, self.v_hide, self.v_smodel, self.v_apik, self.v_key, self.v_base, self.v_amodel, self.v_savekeys,
                  self.v_batch, self.v_tabs, self.v_retries, self.v_timeout, self.v_delay, self.v_temp, self.v_maxtok, self.v_reload, self.v_prompt, self.v_redo, self.v_out,
                  self.v_sendfmt, self.v_mprompt, self.v_mtime, self.v_automodels):
            v.trace_add("write", self.touch)
        self.v_showkey.trace_add("write", lambda *a: self.key_entry.configure(show="" if self.v_showkey.get() else "•"))

    def num(self, var, default, lo, hi):
        try:
            v = int(float(str(var.get()).replace(",", ".").strip()))
        except Exception:
            v = default
        return max(lo, min(hi, v))

    def fnum(self, var, default, lo, hi):
        try:
            v = float(str(var.get()).replace(",", ".").strip())
        except Exception:
            v = default
        return max(lo, min(hi, v))

    def api_key_of(self, name=None):
        name = name if name is not None else self.v_apik.get()
        return next((p["key"] for p in apis.PROFILES if p["name"] == name), "gemini")

    def load_vars(self):
        c = self.cfg
        site = c["site"] if c["site"] in self.sites else "gemini"
        self.v_site.set(site)
        self.v_custom.set(c.get("custom_url", ""))
        self.v_login.set(c["access"] != "guest")
        self.v_browser.set(browser.BROWSERS[c["browser"]] if 0 <= c["browser"] < len(browser.BROWSERS) else browser.BROWSERS[0])
        self.v_hide.set(c["hide"])
        self.refresh_site_models()
        self.v_smodel.set((c.get("site_models") or {}).get(site) or sitelib.DEFAULT_MODEL)
        self._site_cur = site
        self.v_apik.set(apis.profile(c.get("api_kind", "gemini"))["name"])
        self._api_cur = None
        self.load_api_fields()
        self.v_savekeys.set(c.get("save_keys", True))
        self.v_batch.set(str(c["batch"]))
        self.v_tabs.set(str(c["tabs"]))
        self.v_reload.set(str(c.get("reload_lines", 2000)))
        self.v_retries.set(str(c["retries"]))
        self.v_timeout.set(str(c["timeout"]))
        self.v_delay.set(str(c.get("delay", 0)))
        self.v_temp.set(str(c.get("temperature", "")))
        self.v_maxtok.set(str(c.get("max_tokens", 16000)))
        self.v_sendfmt.set(dict(T.SEND_FORMATS).get(c.get("send_fmt", "lines"), T.SEND_FORMATS[0][1]))
        self.v_mprompt.set(bool(c.get("man_prompt", True)))
        self.v_mtime.set(bool(c.get("man_time", True)))
        self.v_automodels.set(bool(c.get("auto_models", True)))
        names = [p["name"] for p in self.prompts]
        self.cb_prompt.configure(values=names)
        self.v_prompt.set(c["prompt"] if c["prompt"] in names else names[0])
        self.prompt_load()
        self.v_srt.set(c.get("srt", ""))
        self.v_out.set("")                                   # bo cai dat thu muc luu rieng: ban dich luon nam canh tep SRT goc
        self.v_redo.set(c.get("redo", False))
        self.v_show.set(dict(SHOW).get(c.get("show", "all"), SHOW[0][1]))
        self.nb.select(self.tab_api if c.get("mode") == "api" else self.tab_web)
        self.build_site_radios()
        self.on_site()

    def collect(self):
        c = self.cfg
        c["mode"] = self.mode
        c["site"] = self.v_site.get() or "gemini"
        c["custom_url"] = self.v_custom.get().strip()
        c["access"] = "login" if self.v_login.get() else "guest"
        c["browser"] = browser.BROWSERS.index(self.v_browser.get()) if self.v_browser.get() in browser.BROWSERS else 0
        c["hide"] = bool(self.v_hide.get())
        c.setdefault("site_models", {})[c["site"]] = self.v_smodel.get().strip() or sitelib.DEFAULT_MODEL
        c["auto_models"] = bool(self.v_automodels.get())
        self.stash_api()
        c["api_kind"] = self.api_key_of()
        c["save_keys"] = bool(self.v_savekeys.get())
        c["batch"] = self.num(self.v_batch, 250, 1, 2000)
        c["tabs"] = self.num(self.v_tabs, 1, 1, 12)
        c["reload_lines"] = self.num(self.v_reload, 2000, 0, 100000)
        c["retries"] = self.num(self.v_retries, 3, 0, 10)
        c["timeout"] = self.num(self.v_timeout, 420, 30, 3600)
        c["delay"] = self.fnum(self.v_delay, 0, 0, 120)
        c["temperature"] = self.v_temp.get().strip()
        c["max_tokens"] = self.num(self.v_maxtok, 16000, 256, 200000)
        c["send_fmt"] = self.send_fmt()
        c["man_prompt"] = bool(self.v_mprompt.get())
        c["man_time"] = bool(self.v_mtime.get())
        c["prompt"] = self.v_prompt.get()
        c["srt"] = self.v_srt.get().strip()
        c["out"] = ""
        c["redo"] = bool(self.v_redo.get())
        c["show"] = next((k for k, t in SHOW if t == self.v_show.get()), "all")
        self.shell.collect_shell(c)
        return c

    def send_fmt(self):
        return next((k for k, t_ in T.SEND_FORMATS if t_ == self.v_sendfmt.get()), "lines")

    def stash_api(self):
        if self._api_cur:
            self.cfg.setdefault("api", {})[self._api_cur] = {"key": self.v_key.get().strip(), "base_url": self.v_base.get().strip(), "model": self.v_amodel.get().strip()}

    def load_api_fields(self):
        k = self.api_key_of()
        saved = (self.cfg.get("api") or {}).get(k) or {}
        p = apis.profile(k)
        self._api_cur = k
        self.v_key.set(saved.get("key", ""))
        self.v_base.set(saved.get("base_url") or p["base_url"])
        self.v_amodel.set(saved.get("model") or (p["models"][0] if p["models"] else ""))
        self.cb_amodel.configure(values=self.api_models.get(k) or p["models"])
        self.lb_apihelp.configure(text=p["help"] + ("\nĐể trống ô key = dùng biến môi trường %s (nếu có). Có thể nhập nhiều key cách nhau dấu phẩy — dùng xoay vòng." % p["env"][0] if p["env"] else ""))

    # ------------------------------------------------------------------ xay dung giao dien
    def build(self):
        head = tk.Frame(self, bg=BG)
        head.pack(fill="x", padx=18, pady=(14, 6))
        tk.Label(head, text="Dịch phụ đề", bg=BG, fg=TEXT, font=FONTH).pack(side="left")
        self.lb_saved = tk.Label(head, text="", bg=BG, fg=GREEN, font=FONTS)
        self.lb_saved.pack(side="right")
        wrap = tk.Frame(self, bg=BG)
        wrap.pack(fill="both", expand=True, padx=18)

        f = section(wrap, "File phụ đề (.srt) — bản dịch lưu thành tệp riêng, KHÔNG sửa tệp gốc", pady=(0, 6))
        f.columnconfigure(0, weight=1)
        self.en_srt = mkentry(f, self.v_srt)
        self.en_srt.grid(row=0, column=0, sticky="ew", ipady=3)
        self.en_srt.bind("<Return>", lambda e: self.load_srt(self.v_srt.get().strip()))
        self.en_srt.bind("<FocusOut>", lambda e: self.load_srt(self.v_srt.get().strip(), quiet=True) if self.v_srt.get().strip() and self.v_srt.get().strip() != self.loaded else None)
        mkbtn(f, "Chọn File", self.pick_srt, padx=14, pady=4).grid(row=0, column=1, padx=(8, 0))
        self.lb_out = lbl(f, "", GREEN, FONTS, anchor="w", justify="left", wraplength=640)
        self.lb_out.grid(row=1, column=0, sticky="ew", pady=(5, 0))
        of = tk.Frame(f, bg=PANEL)
        of.grid(row=1, column=1, sticky="e", padx=(8, 0), pady=(5, 0))
        mkbtn(of, "Mở thư mục", self.open_out, padx=8, pady=1, font=FONTS).pack(side="left", padx=(4, 0))

        self.nb = ttk.Notebook(wrap)
        self.tab_web, self.tab_api, self.tab_prev = tk.Frame(self.nb, bg=BG), tk.Frame(self.nb, bg=BG), tk.Frame(self.nb, bg=BG)
        self.nb.add(self.tab_web, text="AI Web Translate")
        self.nb.add(self.tab_api, text="Dịch bằng API Key")
        self.nb.add(self.tab_prev, text="Xem trước && sửa".replace("&&", "&"))
        self.build_web(self.tab_web)
        self.build_api(self.tab_api)
        self.build_preview(self.tab_prev)

        # cac muc o phan duoi pack TRUOC (side=bottom) de cua so thap van thay du nut/tien do/log; tab con lai gian ra chiem cho trong
        self.build_log(wrap)
        self.lb_status = tk.Label(wrap, text="", bg=BG, fg=MUTED, font=FONT, anchor="w", justify="left", wraplength=760)
        self.lb_status.pack(side="bottom", fill="x")
        self.pb = ttk.Progressbar(wrap, style="Blue.Horizontal.TProgressbar", maximum=100)
        self.pb.pack(side="bottom", fill="x", pady=(0, 2))
        self.act_frame = tk.Frame(wrap, bg=BG)
        self.act_frame.pack(side="bottom", fill="x", pady=(0, 4))
        self.build_actions(self.act_frame)
        self.build_prompt(wrap)
        self.prompt_card.pack_forget()
        self.prompt_card.pack(side="bottom", fill="x", pady=(0, 6), after=self.act_frame)
        self.nb.pack(side="top", fill="both", expand=True)
        self.nb.bind("<<NotebookTabChanged>>", lambda e: self.on_tab())

    def build_site_radios(self):
        for w in self.fr_sites.winfo_children():
            w.destroy()
        for k, s in self.sites.items():
            radio(self.fr_sites, short_name(s), self.v_site, k, command=self.on_site).pack(side="left", padx=(0, 14))
        self.en_custom = mkentry(self.fr_sites, self.v_custom, width=34)
        self.en_custom.pack(side="left", padx=(4, 0))

    def build_web(self, p):
        pad = tk.Frame(p, bg=BG)
        pad.pack(fill="both", expand=True, pady=(8, 0))
        s1 = section(pad, "Chọn Web AI", pady=(0, 6))
        self.fr_sites = tk.Frame(s1, bg=PANEL)
        self.fr_sites.pack(fill="x")
        self.lb_snote = lbl(s1, "", MUTED, FONTS, wraplength=760, justify="left", anchor="w")
        self.lb_snote.pack(fill="x", pady=(4, 0))

        s2 = section(pad, "Tùy chọn Browser", pady=(0, 6))
        r = tk.Frame(s2, bg=PANEL)
        r.pack(fill="x")
        check(r, "Chạy nền (thu nhỏ cửa sổ)", self.v_hide).pack(side="left", padx=(0, 18))
        check(r, "Sử dụng session đã login (bỏ tick = tab khách, không đăng nhập)", self.v_login).pack(side="left")
        r2 = tk.Frame(s2, bg=PANEL)
        r2.pack(fill="x", pady=(6, 0))
        lbl(r2, "Trình duyệt:", MUTED).pack(side="left")
        combo(r2, self.v_browser, browser.BROWSERS, width=38).pack(side="left", padx=(8, 18))
        check(r2, "Đóng trình duyệt khi dịch xong (nhẹ máy)", self.shell.v_close_browser).pack(side="left")
        r3 = tk.Frame(s2, bg=PANEL)
        r3.pack(fill="x", pady=(8, 0))
        mkbtn(r3, "🔑 Đăng nhập", self.open_login, bg=ACCENT, padx=14, pady=4).pack(side="left")
        mkbtn(r3, "Test Browser", self.test_browser, padx=14, pady=4).pack(side="left", padx=8)
        mkbtn(r3, "Sửa danh sách trang…", self.edit_sites, padx=12, pady=4).pack(side="left")
        lbl(r3, "Lần đầu: bấm 'Đăng nhập' → đăng nhập 1 lần trong cửa sổ hiện ra → quay lại bấm 'Test Browser' để kiểm tra.", MUTED, FONTS, wraplength=420, justify="left").pack(side="left", padx=12)

        s3 = tk.Frame(pad, bg=BG)
        s3.pack(fill="x", pady=(2, 4))
        self.num_row(s3, [("Số câu mỗi lần dịch:", self.v_batch, 1, 2000, 7), ("Số tab mỗi lần dịch:", self.v_tabs, 1, 12, 5),
                          ("Số lần dịch lại khi lỗi:", self.v_retries, 0, 10, 5), ("Delay (s):", self.v_delay, 0, 120, 5),
                          ("Tải lại tab sau (dòng):", self.v_reload, 0, 100000, 6)])
        mr = tk.Frame(pad, bg=BG)
        mr.pack(fill="x", pady=(4, 0))
        self.lb_model = lbl(mr, "Model:", MUTED)
        self.lb_model.pack(side="left")
        self.cb_smodel = combo(mr, self.v_smodel, [], state="normal", width=26)
        self.cb_smodel.pack(side="left", padx=(8, 0))
        self.btn_mrefresh = mkbtn(mr, "⟳ Cập nhật model", lambda: self.models_refresh(), padx=10, pady=3, font=FONTS)
        self.btn_mrefresh.pack(side="left", padx=(8, 0))
        mkbtn(mr, "Cả 5 trang", lambda: self.models_refresh(all_sites=True), padx=8, pady=3, font=FONTS).pack(side="left", padx=(5, 0))
        check(mr, "Tự cập nhật khi mở tab", self.v_automodels).pack(side="left", padx=(12, 0))
        self.lb_mstate = lbl(mr, "", MUTED, FONTS)
        self.lb_mstate.pack(side="left", padx=(12, 8))
        try:                                                  # thanh cho DAY, BO GOC, DOI MAU (splash.Bar); khong co thi dung thanh xanh co san cua ttk
            import splash
            self.pb_model = splash.Bar(mr, width=110, height=14, bg=INPUT, outer=BG)
        except Exception:
            self.pb_model = ttk.Progressbar(mr, style="Blue.Horizontal.TProgressbar", mode="indeterminate", length=110)

    def num_row(self, parent, fields):
        for text, var, lo, hi, w in fields:
            lbl(parent, text, MUTED).pack(side="left", padx=(0, 6))
            spin(parent, var, lo, hi, width=w).pack(side="left", padx=(0, 18))

    def build_api(self, p):
        pad = tk.Frame(p, bg=BG)
        pad.pack(fill="both", expand=True, pady=(8, 0))
        a = section(pad, "Cấu hình AI", pady=(0, 6))
        a.columnconfigure(1, weight=1)
        lbl(a, "AI:", MUTED).grid(row=0, column=0, sticky="w", pady=3)
        self.cb_apik = combo(a, self.v_apik, [x["name"] for x in apis.PROFILES])
        self.cb_apik.grid(row=0, column=1, sticky="ew", pady=3, padx=(8, 0))
        self.cb_apik.bind("<<ComboboxSelected>>", self.on_api_kind)
        lbl(a, "Key:", MUTED).grid(row=1, column=0, sticky="w", pady=3)
        kf = tk.Frame(a, bg=PANEL)
        kf.grid(row=1, column=1, sticky="ew", pady=3, padx=(8, 0))
        kf.columnconfigure(0, weight=1)
        self.key_entry = mkentry(kf, self.v_key, show="•")
        self.key_entry.grid(row=0, column=0, sticky="ew", ipady=2)
        check(kf, "Hiện", self.v_showkey).grid(row=0, column=1, padx=(8, 0))
        lbl(a, "Địa chỉ API:", MUTED).grid(row=2, column=0, sticky="w", pady=3)
        mkentry(a, self.v_base).grid(row=2, column=1, sticky="ew", pady=3, padx=(8, 0), ipady=2)
        lbl(a, "Model:", MUTED).grid(row=3, column=0, sticky="w", pady=3)
        mf = tk.Frame(a, bg=PANEL)
        mf.grid(row=3, column=1, sticky="ew", pady=3, padx=(8, 0))
        mf.columnconfigure(0, weight=1)
        self.cb_amodel = combo(mf, self.v_amodel, [], state="normal")
        self.cb_amodel.grid(row=0, column=0, sticky="ew")
        mkbtn(mf, "⟳ Lấy danh sách", self.fetch_models, padx=10, pady=3, font=FONTS).grid(row=0, column=1, padx=(8, 0))
        mkbtn(mf, "Thử kết nối", self.test_api, padx=10, pady=3, font=FONTS).grid(row=0, column=2, padx=(6, 0))
        self.lb_apihelp = lbl(a, "", MUTED, FONTS, wraplength=760, justify="left")
        self.lb_apihelp.grid(row=4, column=1, sticky="w", pady=(4, 0), padx=(8, 0))
        check(a, "Lưu API key vào máy (tệp config.json, không mã hoá)", self.v_savekeys).grid(row=5, column=1, sticky="w", padx=(4, 0), pady=(4, 0))

        c = section(pad, "Cấu hình dịch", pady=(0, 4))
        r = tk.Frame(c, bg=PANEL)
        r.pack(fill="x")
        self.num_row(r, [("Batch (câu/lần):", self.v_batch, 1, 2000, 6), ("Delay (s):", self.v_delay, 0, 120, 5), ("Số luồng song song:", self.v_tabs, 1, 12, 4),
                         ("Số lần dịch lại khi lỗi:", self.v_retries, 0, 10, 4)])
        r2 = tk.Frame(c, bg=PANEL)
        r2.pack(fill="x", pady=(8, 0))
        lbl(r2, "Nhiệt độ (trống = mặc định):", MUTED).pack(side="left", padx=(0, 6))
        mkentry(r2, self.v_temp, width=6).pack(side="left", padx=(0, 18))
        lbl(r2, "Giới hạn token trả lời:", MUTED).pack(side="left", padx=(0, 6))
        spin(r2, self.v_maxtok, 256, 200000, width=8, inc=1000).pack(side="left", padx=(0, 18))
        lbl(r2, "Chờ tối đa (giây):", MUTED).pack(side="left", padx=(0, 6))
        spin(r2, self.v_timeout, 30, 3600, width=6, inc=30).pack(side="left")

    def build_preview(self, p):
        tb = tk.Frame(p, bg=BG)
        tb.pack(fill="x", pady=(8, 4))
        lbl(tb, "Nhấp đúp ô 'Bản dịch' (hoặc F2 / Enter) để sửa chữ · Tab = sang dòng sau · Esc = huỷ · chuột phải = thêm lựa chọn", MUTED, FONTS).pack(side="left")
        self.cb_show = combo(tb, self.v_show, [t for _, t in SHOW], width=28)
        self.cb_show.pack(side="right")
        self.cb_show.bind("<<ComboboxSelected>>", lambda e: (self.touch(), self.fill_table()))
        mkbtn(tb, "Dòng cần xem ▶", lambda: self.goto_problem(1), padx=8, pady=2, font=FONTS).pack(side="right", padx=6)
        mkbtn(tb, "◀", lambda: self.goto_problem(-1), padx=8, pady=2, font=FONTS).pack(side="right")
        tw = tk.Frame(p, bg=BG)
        tw.pack(fill="both", expand=True)
        cols = ("n", "t", "src", "tr", "st")
        self.tree = ttk.Treeview(tw, columns=cols, show="headings", selectmode="extended")
        for c_, t_, w_, st_ in (("n", "#", 50, False), ("t", "Thời gian", 76, False), ("src", "Bản gốc", 260, True), ("tr", "Bản dịch (nhấp đúp để sửa)", 340, True), ("st", "", 32, False)):
            self.tree.heading(c_, text=t_, anchor="w")
            self.tree.column(c_, width=w_, minwidth=w_ if not st_ else 120, stretch=st_, anchor="w" if c_ in ("src", "tr") else "center")
        ys = ttk.Scrollbar(tw, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=ys.set)
        self.tree.pack(side="left", fill="both", expand=True)
        ys.pack(side="right", fill="y")
        self.tree.tag_configure("ok", foreground=TEXT)
        self.tree.tag_configure("edit", foreground="#9ec1ff", background="#1d2742")
        self.tree.tag_configure("warn", foreground="#ffd479", background="#3a3012")
        self.tree.tag_configure("miss", foreground="#ff9a9a", background="#3a1a1a")
        self.tree.tag_configure("pend", foreground=MUTED)
        self.tree.tag_configure("blank", foreground="#5d5d66")
        self.tree.bind("<Double-1>", self.on_dbl)
        self.tree.bind("<F2>", lambda e: self.edit_sel())
        self.tree.bind("<Return>", lambda e: self.edit_sel())
        for ev_ in ("<MouseWheel>", "<Button-4>", "<Button-5>"):
            self.tree.bind(ev_, lambda e: self.end_edit(True), add="+")
        self.tree.bind("<Button-3>", self.on_menu)
        self.tree.bind("<Button-2>", self.on_menu)
        self.menu = tk.Menu(self, tearoff=0, bg=PANEL, fg=TEXT, activebackground=ACCENT, activeforeground="#ffffff", font=FONT)
        self.menu.add_command(label="Sửa bản dịch (F2)", command=self.edit_sel)
        self.menu.add_command(label="Dịch lại các dòng chọn", command=self.on_retranslate)
        self.menu.add_command(label="Chép bản gốc xuống bản dịch", command=self.copy_src)
        self.menu.add_command(label="Xoá bản dịch của dòng chọn", command=self.clear_sel)
        self.lb_stats = lbl(p, "", MUTED, FONTS, anchor="w")
        self.lb_stats.pack(fill="x", pady=(4, 2))
        self.build_rest(p)

    def build_prompt(self, wrap):
        pc = section(wrap, "Prompt", pady=(0, 6))
        self.prompt_card = pc.master
        r = tk.Frame(pc, bg=PANEL)
        r.pack(fill="x")
        self.cb_prompt = combo(r, self.v_prompt, [p_["name"] for p_ in self.prompts], width=36)
        self.cb_prompt.pack(side="left")
        self.cb_prompt.bind("<<ComboboxSelected>>", lambda e: self.prompt_load())
        for text, cmd, bg in (("Lưu", self.prompt_save, ACCENT), ("Lưu thành prompt mới…", self.prompt_new, GREY), ("Đổi tên…", self.prompt_rename, GREY), ("Xoá", self.prompt_delete, "#5b2a2a")):
            mkbtn(r, text, cmd, bg=bg, padx=10, pady=3, font=FONTS).pack(side="left", padx=(6, 0))
        mkbtn(r, "Xem phần tự thêm", lambda: messagebox.showinfo("Phần tự thêm vào cuối prompt", T.rule_text(self.send_fmt(), "N")), padx=8, pady=3, font=FONTS).pack(side="right")
        combo(r, self.v_sendfmt, [t_ for _, t_ in T.SEND_FORMATS], width=34).pack(side="right", padx=(0, 6))
        lbl(r, "Kiểu gửi:", MUTED, FONTS).pack(side="right", padx=(10, 4))
        tf = tk.Frame(pc, bg=PANEL)
        tf.pack(fill="x", pady=(6, 0))
        self.txt_prompt = tk.Text(tf, height=5, wrap="word", bg=INPUT, fg=TEXT, insertbackground=TEXT, relief="flat", font=FONT, undo=True,
                                  highlightthickness=1, highlightbackground=BORDER, highlightcolor=ACCENT, padx=8, pady=6)
        sb = ttk.Scrollbar(tf, orient="vertical", command=self.txt_prompt.yview)
        self.txt_prompt.configure(yscrollcommand=sb.set)
        self.txt_prompt.pack(side="left", fill="x", expand=True)
        sb.pack(side="right", fill="y")
        self.txt_prompt.bind("<KeyRelease>", lambda e: self.prompt_flag())
        self.lb_pflag = lbl(pc, "", ORANGE, FONTS)
        self.lb_pflag.pack(anchor="w")

    def build_actions(self, f):
        r1 = tk.Frame(f, bg=BG)
        r1.pack(fill="x")
        self.btn_start = mkbtn(r1, "▶  Bắt Đầu Dịch", self.on_start, bg=ACCENT, padx=22, pady=7)
        self.btn_start.pack(side="left")
        self.btn_stop = mkbtn(r1, "Dừng", self.on_stop, padx=16, pady=7)
        self.btn_stop.pack(side="left", padx=6)
        self.btn_left = mkbtn(r1, "Dịch lại câu còn sót", self.on_leftover, padx=12, pady=7)
        self.btn_left.pack(side="left")
        self.btn_redo = mkbtn(r1, "Dịch lại dòng chọn", self.on_retranslate, padx=12, pady=7)
        self.btn_redo.pack(side="left", padx=6)
        check(r1, "Dịch lại từ đầu (giữ dòng đã sửa)", self.v_redo).pack(side="left", padx=6)
        r2 = tk.Frame(f, bg=BG)
        r2.pack(fill="x", pady=(6, 0))
        mkbtn(r2, "Xem trước", lambda: self.nb.select(self.tab_prev), padx=14, pady=5).pack(side="left")
        self.btn_save = mkbtn(r2, "💾 Lưu SRT", self.save_srt, padx=14, pady=5)
        self.btn_save.pack(side="left", padx=6)
        mkbtn(r2, "Lưu thành…", self.save_as, padx=12, pady=5).pack(side="left")
        mkbtn(r2, "Nạp bản dịch dở…", self.on_import_partial, padx=12, pady=5).pack(side="left", padx=(6, 0))
        mkbtn(r2, "Xóa Log", self.clear_log, padx=14, pady=5).pack(side="left", padx=6)
        mkbtn(r2, "Lưu cấu hình", self.save_cfg_now, padx=14, pady=5).pack(side="left")
        self.btn_stop.configure(state="disabled")

    def build_log(self, wrap):
        lg = tk.Frame(wrap, bg=BG)
        lg.pack(side="bottom", fill="x", pady=(4, 8))
        self.log_txt = tk.Text(lg, height=4, wrap="word", bg=INPUT, fg=MUTED, relief="flat", font=(osx.MONO, 9), highlightthickness=1, highlightbackground=BORDER,
                               state="disabled", padx=8, pady=4)
        ls = ttk.Scrollbar(lg, orient="vertical", command=self.log_txt.yview)
        self.log_txt.configure(yscrollcommand=ls.set)
        self.log_txt.pack(side="left", fill="x", expand=True)
        ls.pack(side="right", fill="y")
        self.log_txt.tag_configure("err", foreground=RED)
        self.log_txt.tag_configure("warn", foreground=ORANGE)
        self.log_txt.tag_configure("ok", foreground=GREEN)

    # ------------------------------------------------------------------ chuyen tab / trang
    def on_tab(self):
        i = self.nb.index(self.nb.select())
        if i == 2:
            self.prompt_card.pack_forget()
        elif not self.prompt_card.winfo_ismapped():
            self.prompt_card.pack(side="bottom", fill="x", pady=(0, 6), after=self.act_frame)
        if not self._loading:
            self.touch()
            self.provider_changed()

    def on_show(self):
        self.check_sites_file()
        self.models_auto()

    def on_site(self, *_):
        k = self.v_site.get() or "gemini"
        s = self.sites.get(k) or self.sites["gemini"]
        if not self._loading and self._site_cur and self._site_cur != k:          # nho model cua trang vua roi di
            self.cfg.setdefault("site_models", {})[self._site_cur] = self.v_smodel.get().strip() or sitelib.DEFAULT_MODEL
        self.refresh_site_models()
        if not self._loading and self._site_cur != k:
            self.v_smodel.set((self.cfg.get("site_models") or {}).get(k) or sitelib.DEFAULT_MODEL)
        self._site_cur = k
        if hasattr(self, "en_custom"):
            self.en_custom.configure(state="normal" if (k == "custom" or not s.get("url")) else "disabled")
        self.lb_snote.configure(text=s.get("note", ""))
        self.lb_model.configure(text="%s Model:" % short_name(s))
        self.provider_changed()

    def refresh_site_models(self):
        s = self.sites.get(self.v_site.get() or "gemini") or self.sites["gemini"]
        self.cb_smodel.configure(values=sitelib.model_labels(s))
        self.update_model_state()

    # ------------------------------------------------------------------ danh sach model DOC TU TRANG (tu cap nhat)
    def _models_mtime(self):
        try:
            return os.path.getmtime(modelcache._path())
        except Exception:
            return 0

    def update_model_state(self):
        if self._mbusy:
            return
        k = self.v_site.get() or "gemini"
        t = modelcache.age_text(k) if modelcache.items_of(k) else ""
        has_menu = k != "custom"
        self.lb_mstate.configure(text=("✓ Đọc từ trang, " + t) if t else ("Danh sách có sẵn (chưa đọc từ trang)" if has_menu else ""),
                                 fg=GREEN if t else MUTED)

    def _models_ui(self, on, text=""):
        try:
            self.btn_mrefresh.configure(state="disabled" if on else "normal")
            if on:
                self.lb_mstate.configure(text=text, fg=ACCENT)
                if not self.pb_model.winfo_ismapped():
                    self.pb_model.pack(side="left")
                if hasattr(self.pb_model, "run"):
                    self.pb_model.run()
                else:
                    self.pb_model.start(12)
            else:
                if hasattr(self.pb_model, "stop"):
                    self.pb_model.stop()
                self.pb_model.pack_forget()
        except Exception:
            pass

    def models_auto(self):
        """Mo tab: danh sach model cua trang dang chon cu hon 12 gio thi tu doc lai tu trang (chay ngam, hien thanh cho). Moi trang chi thu lai sau 30 phut neu that bai."""
        try:
            k = self.v_site.get() or "gemini"
            if (self._loading or self._busy or self._mbusy or not self.v_automodels.get() or self.mode != "web" or k == "custom"
                    or not modelcache.stale(k) or time.time() - self._mtried.get(k, 0) < 1800):
                return
            self.after(500, lambda: self.models_refresh(auto=True))
        except Exception:
            pass

    def models_refresh(self, auto=False, all_sites=False):
        """Mo trinh duyet (session da dang nhap), doc menu model that cua trang (hoac ca 5 trang), luu lai va nap vao o Model. auto=True: chay ngam, chua dang nhap thi bo qua."""
        if self._mbusy or self._busy:
            if not auto:
                self.say("Đang bận (đang dịch / đang tải model) — chờ xong rồi thử lại.", ORANGE)
            return
        cfg = copy.deepcopy(self.collect())
        keys = [k for k in sitelib.ORDER if k != "custom"] if all_sites else [cfg["site"]]
        if keys == ["custom"]:
            self.say("Trang tự nhập địa chỉ không có danh sách model tự cập nhật — gõ tên model vào ô Model.", MUTED)
            return
        quiet = bool(auto or all_sites)
        was_open = browser.port_open()                        # trinh duyet SubVoice dang mo san (vd luc dang nhap) thi KHONG dong no sau khi doc
        close = bool(self.shell.v_close_browser.get()) and not was_open
        self._mbusy = True
        self._mcancel.clear()
        for k in keys:
            self._mtried[k] = time.time()
        self._models_ui(True, "Đang tải model từ trang…")
        if not auto:
            self.say("Đang mở trình duyệt để đọc danh sách model%s… (chưa đăng nhập thì hãy đăng nhập trong cửa sổ hiện ra)" % (" của cả 5 trang" if all_sites else ""), ACCENT)

        def work():
            from . import webchat
            res = {}
            for k in keys:
                if self._mcancel.is_set():
                    break
                prof = sitelib.get(k, cfg.get("custom_url", ""))
                self.q.put(("mstate", "Đang tải model của %s…" % short_name(prof)))
                try:
                    items = webchat.fetch_models(prof, browser=cfg["browser"], guest=cfg["access"] == "guest", hide=bool(auto or all_sites or cfg["hide"]),
                                                 log=lambda s: self.q.put(("log", s)), cancel=self._mcancel, quiet=quiet, close_browser=close)
                    res[k] = ("ok", items)
                except Cancelled:
                    break
                except Exception as e:
                    res[k] = ("err", str(e))
            self.q.put(("mrefresh", keys, res, auto))
        threading.Thread(target=work, daemon=True).start()

    def models_done(self, keys, res, auto):
        self._mbusy = False
        self._models_ui(False)
        self._mc_mtime = self._models_mtime()
        self.sites = sitelib.all_sites()
        self.refresh_site_models()
        okk = [k for k in keys if res.get(k, ("",))[0] == "ok"]
        for k in keys:
            if k not in res:
                continue
            prof = self.sites.get(k) or {}
            nm = short_name(prof) if prof else k
            if res[k][0] == "ok":
                self.say("%s: đọc được %d model từ trang — %s" % (nm, len(res[k][1]), ", ".join(i["title"] for i in res[k][1])[:260]), GREEN)
            elif not auto or len(keys) == 1:
                self.say("%s: không tự cập nhật được model (%s). Vẫn dùng danh sách hiện có; có thể gõ tên model vào ô Model." % (nm, res[k][1][:200]), MUTED if auto else ORANGE)
        cur_k = self.v_site.get() or "gemini"
        if cur_k in okk:
            self._warn_missing_model(cur_k)
        cb, self._after_models = self._after_models, None
        if cb is not None:
            self.after(300, cb)

    def _warn_missing_model(self, k):
        cur = self.v_smodel.get().strip()
        if not cur or cur.lower().startswith("mặc định"):
            return
        s = self.sites.get(k) or {}
        spec = sitelib.model_spec(s, cur)
        labels = [m["label"] for m in s.get("models", []) if m.get("match")]
        try:
            hit = any(re.search(spec["match"], l, re.I) for l in labels)
        except re.error:
            hit = True
        if not hit and labels:
            self.say("Model đang chọn «%s» KHÔNG còn trong menu của %s. Hãy chọn lại trong ô Model: %s" % (cur, short_name(s), ", ".join(labels)), ORANGE)

    def on_api_kind(self, *_):
        self.stash_api()
        self.load_api_fields()
        self.provider_changed()

    def provider_changed(self, force=False):
        if (self._loading and not force) or self._busy:
            return
        try:
            cfg = self.collect()
        except Exception:
            return
        label = T.provider_label(cfg)
        if force or label != self.label or (self.entries and self.cache is None):
            self.label = label
            if self.entries:
                self.cache = T.Cache(self.entries, label, share=True)            # chung ban dich giua cac AI: doi AI chi dich phan con thieu
                self.fill_table()
                if not force and not self._loading:
                    left = len(T.pending_lines(self.entries, self.cache))
                    self.say("Đổi sang '%s': giữ %d dòng đã dịch, còn %d dòng chưa dịch — bấm «Bắt đầu dịch» chỉ dịch phần còn thiếu, không dịch lại từ đầu."
                             % (label, len(self.entries) - left, left), MUTED)
        self.update_out_label()

    def _sites_mtime(self):
        try:
            return os.path.getmtime(store.SITES)
        except Exception:
            return 0

    def check_sites_file(self):
        m2 = self._models_mtime()                                     # danh sach model vua duoc doc tu trang (luc dich hoac luc cap nhat) -> nap vao o Model
        if m2 != self._mc_mtime and not self._mbusy:
            self._mc_mtime = m2
            self.sites = sitelib.all_sites()
            self.refresh_site_models()
        m = self._sites_mtime()
        if m != self.sites_mtime and not self._busy:
            self.sites_mtime = m
            cur = self.v_site.get()
            self.sites = sitelib.all_sites()
            self.v_site.set(cur if cur in self.sites else "gemini")
            self.build_site_radios()
            self.on_site()
            self.say("Đã nạp lại danh sách trang web từ sites.json.", GREEN)

    def edit_sites(self):
        open_path(sitelib.ensure_user_file())
        self.say("Đã mở sites.json. Sửa xong lưu lại, quay lại cửa sổ này là tự nạp lại.", MUTED)

    def open_login(self):
        try:
            cfg = self.collect()
            s = sitelib.get(cfg["site"], cfg["custom_url"])
            if not s.get("url"):
                messagebox.showwarning("SubVoice", "Hãy nhập địa chỉ trang web trước (ô bên cạnh 'Custom URL').")
                return
            browser.open_for_login(s, cfg["browser"], log=lambda m: self.say(m, GREEN))
        except Exception as e:
            self.say(str(e), RED)
            messagebox.showerror("SubVoice", str(e))

    def test_browser(self):
        if self._busy or self._mbusy:
            return
        cfg = copy.deepcopy(self.collect())
        cfg["mode"], cfg["close_browser"] = "web", False
        self.cancel.clear()
        self.set_busy(True)
        self.say("Đang thử mở trình duyệt và trang chat… (nếu chưa đăng nhập, hãy đăng nhập trong cửa sổ trình duyệt — bấm Dừng để huỷ)", ACCENT)

        def work():
            try:
                be = T.make_backend(cfg, lambda s: self.q.put(("log", s)), self.cancel)
                self.q.put(("btest", True, be.self_test()))
            except Cancelled:
                self.q.put(("btest", None, "Đã huỷ thử trình duyệt."))
            except Exception as e:
                self.q.put(("btest", False, str(e)))
        threading.Thread(target=work, daemon=True).start()

    # ------------------------------------------------------------------ API
    def make_client(self, cfg):
        k = cfg["api_kind"]
        r = apis.resolve(k, cfg["api"].get(k))
        return apis.Client(k, r["key"], r["base_url"], r["model"], cfg.get("temperature", ""), cfg.get("max_tokens", 16000), min(120, cfg.get("timeout", 120)),
                           log=lambda s: self.q.put(("log", s)), cancel=threading.Event())

    def fetch_models(self):
        cfg = self.collect()
        cl = self.make_client(cfg)
        self.say("Đang lấy danh sách model của %s…" % cl.name, MUTED)

        def go():
            try:
                self.q.put(("models", cfg["api_kind"], cl.list_models(), ""))
            except Exception as e:
                self.q.put(("models", cfg["api_kind"], [], str(e)))
        threading.Thread(target=go, daemon=True).start()

    def test_api(self):
        cfg = self.collect()
        cl = self.make_client(cfg)
        self.say("Đang thử kết nối %s (model %s)…" % (cl.name, cl.model), MUTED)

        def go():
            try:
                self.q.put(("test", True, "Kết nối được! %s trả lời: %s" % (cl.name, cl.test())))
            except Exception as e:
                self.q.put(("test", False, str(e)))
        threading.Thread(target=go, daemon=True).start()

    # ------------------------------------------------------------------ kho prompt
    def prompt_text(self):
        return self.txt_prompt.get("1.0", "end").strip()

    def prompt_load(self):
        name = self.v_prompt.get()
        text = next((p["text"] for p in self.prompts if p["name"] == name), "")
        self.txt_prompt.delete("1.0", "end")
        self.txt_prompt.insert("1.0", text)
        self.prompt_saved = text.strip()
        self.prompt_flag()
        self.touch()

    def prompt_flag(self):
        self.lb_pflag.configure(text="● Prompt đã sửa nhưng chưa lưu vào kho (vẫn dùng bản đang hiện khi dịch) — bấm 'Lưu' để giữ lại" if self.prompt_text() != self.prompt_saved else "")

    def prompt_save(self):
        name = self.v_prompt.get()
        for p in self.prompts:
            if p["name"] == name:
                p["text"] = self.prompt_text()
        store.save_prompts(self.prompts)
        self.prompt_saved = self.prompt_text()
        self.prompt_flag()
        self.say("Đã lưu prompt '%s'." % name, GREEN)

    def _prompt_names(self):
        names = [p["name"] for p in self.prompts]
        self.cb_prompt.configure(values=names)
        return names

    def prompt_new(self):
        name = simpledialog.askstring("Lưu prompt mới", "Đặt tên cho prompt này:", parent=self.winfo_toplevel())
        if not name or not name.strip():
            return
        name = name.strip()
        if name in [p["name"] for p in self.prompts]:
            messagebox.showwarning("SubVoice", "Đã có prompt tên '%s'. Hãy chọn tên khác." % name)
            return
        self.prompts.append({"name": name, "text": self.prompt_text()})
        store.save_prompts(self.prompts)
        self._prompt_names()
        self.v_prompt.set(name)
        self.prompt_saved = self.prompt_text()
        self.prompt_flag()
        self.say("Đã lưu prompt mới '%s'." % name, GREEN)

    def prompt_rename(self):
        old = self.v_prompt.get()
        name = simpledialog.askstring("Đổi tên prompt", "Tên mới:", initialvalue=old, parent=self.winfo_toplevel())
        if not name or not name.strip() or name.strip() == old:
            return
        name = name.strip()
        if name in [p["name"] for p in self.prompts]:
            messagebox.showwarning("SubVoice", "Đã có prompt tên '%s'." % name)
            return
        for p in self.prompts:
            if p["name"] == old:
                p["name"] = name
        store.save_prompts(self.prompts)
        self._prompt_names()
        self.v_prompt.set(name)

    def prompt_delete(self):
        name = self.v_prompt.get()
        if len(self.prompts) <= 1:
            messagebox.showinfo("SubVoice", "Phải giữ lại ít nhất một prompt.")
            return
        if not messagebox.askyesno("Xoá prompt", "Xoá prompt '%s'?" % name):
            return
        self.prompts = [p for p in self.prompts if p["name"] != name]
        store.save_prompts(self.prompts)
        names = self._prompt_names()
        self.v_prompt.set(names[0])
        self.prompt_load()

    # ------------------------------------------------------------------ cau hinh
    def touch(self, *a):
        if self._loading:
            return
        self.shell.save_cfg_soon()

    def save_cfg_now(self):
        self.collect()
        ok = self.shell.save_cfg_now()
        self.lb_saved.configure(text="✓ Đã lưu cấu hình" if ok else "⚠ Không lưu được cấu hình", fg=GREEN if ok else RED)
        self.after(2500, lambda: self.lb_saved.configure(text=""))

    # ------------------------------------------------------------------ tep SRT
    def pick_srt(self):
        init = os.path.dirname(self.v_srt.get()) if self.v_srt.get() else ""
        p = filedialog.askopenfilename(title="Chọn tệp SRT gốc", initialdir=init or None, filetypes=[("Phụ đề SRT", "*.srt"), ("Tất cả", "*.*")])
        if p:
            self.v_srt.set(p)
            self.load_srt(p)

    def open_out(self):
        if not self.loaded:
            return
        p = T.out_path(self.loaded, self.label, True, self.v_out.get().strip())
        d = os.path.dirname(p)
        open_path(d if os.path.isdir(d) else os.path.dirname(self.loaded))

    def update_out_label(self):
        if not self.loaded:
            self.lb_out.configure(text="Bản dịch sẽ lưu cạnh tệp SRT gốc, cùng thư mục: (chọn tệp SRT gốc trước)")
            return
        self.lb_out.configure(text="Bản dịch sẽ lưu cạnh tệp gốc (cùng thư mục): %s" % T.out_path(self.loaded, self.label, True, self.v_out.get().strip()))

    def load_srt(self, path, quiet=False):
        if self._busy or not path:
            return False
        ocr_copy = drafts.working_for_raw(path)
        path = ocr_copy or drafts.available_source(path)
        if path == self.loaded and self.entries:
            return True
        if not os.path.exists(path):
            if not quiet:
                messagebox.showerror("SubVoice", "Không thấy tệp: %s" % path)
            return False
        try:
            ents = srtio.load_srt(path)
        except Exception as e:
            messagebox.showerror("SubVoice", "Không đọc được tệp SRT:\n%s" % e)
            return False
        if not ents:
            if not quiet:
                messagebox.showerror("SubVoice", "Không tìm thấy dòng phụ đề nào trong tệp này (cần đúng định dạng .srt).")
            return False
        if self.dirty and self.entries and not self.ask_save_first():
            return False
        try:
            import speakers
            ntag = speakers.split_tags(ents)                       # the [Nam]/[Nu] khong gui cho AI, luu lai se gan lai dung dong
        except ImportError:
            ntag = 0
        self.entries, self.loaded, self.dirty = ents, path, False
        self.v_srt.set(path)
        self.provider_changed(force=True)
        done = sum(1 for e in ents if self.cache.is_done(e["n"]) and not self.cache.blank(e["n"]))
        self.say("Đã mở %s: %d dòng%s%s." % (os.path.basename(path), len(ents), (" — đã có sẵn %d dòng dịch của nguồn '%s' từ lần trước" % (done, self.label)) if done else "",
                                              (" — %d dòng có thẻ Nam/Nữ: thẻ được giữ riêng, KHÔNG gửi cho AI, lưu bản dịch sẽ gắn lại đúng dòng" % ntag) if ntag else ""), GREEN)
        if ocr_copy:
            self.say("Dùng bản OCR đã bù của SRT vừa chọn để dịch; SRT gốc không bị sửa hay di chuyển.", GREEN)
        return True

    # ------------------------------------------------------------------ bang xem tam
    def row_state(self, n):
        txt = self.cache.text(n)
        st = self.cache.status(n)
        if st == "blank":
            return "", "blank"
        if not txt:
            st = "pend" if self._busy else "miss"
        return txt, st

    def fill_table(self):
        self.end_edit(True)
        self.tree.delete(*self.tree.get_children())
        if not self.cache:
            self.update_stats()
            return
        mode = next((k for k, t in SHOW if t == self.v_show.get()), "all")
        for e in self.entries:
            n = e["n"]
            txt, st = self.row_state(n)
            if mode == "problem" and st not in ("warn", "miss"):
                continue
            if mode == "edited" and st != "edit":
                continue
            if mode == "empty" and (txt or st == "blank"):
                continue
            self.tree.insert("", "end", iid=str(n), values=self.row_values(e, txt, st), tags=(st,))
        self.update_stats()

    def row_values(self, e, txt, st):
        return (e["n"], srtio.fmt_ts(e["start"])[:-4], ((e["tag"] + " ") if e.get("tag") else "") + e["text"].replace("\n", " ⏎ "), txt, ICON.get(st, ""))

    def set_row(self, n):
        iid = str(n)
        if not self.tree.exists(iid):
            return
        e = self.entries[n - 1]
        txt, st = self.row_state(n)
        self.tree.item(iid, values=self.row_values(e, txt, st), tags=(st,))

    def update_stats(self):
        if not self.cache:
            self.lb_stats.configure(text="Chưa mở tệp SRT nào.")
            self.sched_rest()
            return
        c = {"ok": 0, "edit": 0, "warn": 0, "miss": 0, "blank": 0}
        sot = anytr = 0
        for e in self.entries:
            n = e["n"]
            st = self.cache.status(n)
            txt = self.cache.text(n)
            if st != "blank" and not txt:
                st = "miss"
            c[st] = c.get(st, 0) + 1
            if txt:
                anytr += 1
            if st in ("warn", "miss") or (st == "ok" and has_cjk(txt)):
                sot += 1
        self.btn_left.configure(text="Dịch lại câu còn sót (%d)" % sot if anytr and sot else "Dịch lại câu còn sót")
        self.sched_rest()
        self.lb_stats.configure(text="Tổng %d dòng   ✓ đạt %d   ✎ đã sửa %d   ⚠ cần xem %d   ✗ chưa có bản dịch %d%s   —   nguồn dịch: %s" %
                                (len(self.entries), c["ok"], c["edit"], c["warn"], c["miss"], ("   · dòng trống giữ nguyên %d" % c["blank"]) if c["blank"] else "", self.label))

    def goto_problem(self, step):
        ids = list(self.tree.get_children())
        if not ids:
            return
        sel = self.tree.selection()
        start = ids.index(sel[-1] if step > 0 else sel[0]) if sel and sel[0] in ids else (-1 if step > 0 else len(ids))
        for k in range(1, len(ids) + 1):
            iid = ids[(start + step * k) % len(ids)]
            tags = self.tree.item(iid, "tags")
            if tags and tags[0] in ("warn", "miss"):
                self.tree.selection_set(iid)
                self.tree.see(iid)
                return
        self.say("Không còn dòng nào cần xem.", GREEN)


    # ------------------------------------------------------------------ dong chua dich xong -> dich tay
    def build_rest(self, p):
        box = tk.Frame(p, bg=PANEL, highlightbackground=BORDER, highlightthickness=1)
        box.pack(fill="x", pady=(2, 6))
        self.lb_rest = tk.Label(box, text="", bg=PANEL, fg=TITLE, font=FONTB, anchor="w", justify="left", wraplength=820)
        self.lb_rest.pack(fill="x", padx=10, pady=(6, 2))
        mid = tk.Frame(box, bg=PANEL)
        mid.pack(fill="x", padx=10)
        lf = tk.Frame(mid, bg=PANEL)
        lf.pack(side="left", fill="y")
        self.tv_seg = ttk.Treeview(lf, columns=("rng", "cnt", "cjk"), show="headings", selectmode="browse", height=3)
        for c_, t_, w_ in (("rng", "Đoạn chưa dịch (từ dòng → đến dòng)", 230), ("cnt", "Số dòng", 70), ("cjk", "Còn tiếng Trung", 100)):
            self.tv_seg.heading(c_, text=t_, anchor="w")
            self.tv_seg.column(c_, width=w_, minwidth=w_, stretch=False, anchor="w")
        ss = ttk.Scrollbar(lf, orient="vertical", command=self.tv_seg.yview)
        self.tv_seg.configure(yscrollcommand=ss.set)
        self.tv_seg.pack(side="left", fill="y")
        ss.pack(side="left", fill="y")
        self.tv_seg.bind("<<TreeviewSelect>>", lambda e: self.show_seg())
        self.tv_seg.bind("<Double-1>", lambda e: self.goto_seg())
        rf = tk.Frame(mid, bg=PANEL)
        rf.pack(side="left", fill="both", expand=True, padx=(10, 0))
        self.tx_seg = tk.Text(rf, height=3, wrap="none", bg=INPUT, fg=MUTED, relief="flat", font=(osx.MONO, 9), highlightthickness=1, highlightbackground=BORDER,
                              padx=6, pady=3, state="disabled")
        xs = ttk.Scrollbar(rf, orient="vertical", command=self.tx_seg.yview)
        self.tx_seg.configure(yscrollcommand=xs.set)
        self.tx_seg.pack(side="left", fill="both", expand=True)
        xs.pack(side="left", fill="y")
        bt = tk.Frame(box, bg=PANEL)
        bt.pack(fill="x", padx=10, pady=(6, 8))
        self.btn_copy = mkbtn(bt, "📋 Copy đoạn đã chọn", self.copy_seg, bg=ACCENT, padx=12, pady=4)
        self.btn_copy.pack(side="left")
        self.btn_copy_all = mkbtn(bt, "📋 Copy TẤT CẢ chỗ còn sót", self.copy_all, bg=ACCENT, padx=12, pady=4)
        self.btn_copy_all.pack(side="left", padx=(6, 0))
        self.btn_paste = mkbtn(bt, "📥 Dán bản dịch từ clipboard", self.paste_back, padx=12, pady=4)
        self.btn_paste.pack(side="left", padx=6)
        check(bt, "Kèm số thứ tự + mốc giờ", self.v_mtime, command=self.show_seg).pack(side="left", padx=(10, 0))
        check(bt, "Kèm prompt", self.v_mprompt, command=self.show_seg).pack(side="left", padx=(8, 0))
        mkbtn(bt, "Tới đoạn trong bảng", self.goto_seg, padx=8, pady=3, font=FONTS).pack(side="right")

    def sched_rest(self, delay=300):
        if self._rest_job is None:
            self._rest_job = self.after(delay, self.refresh_rest)

    def refresh_rest(self):
        """Tinh lai danh sach cac DOAN chua dich xong (moi doan = cac dong lien nhau, ghi ro tu dong nao den dong nao)."""
        self._rest_job = None
        keep = self.tv_seg.selection()
        old = int(keep[0]) if keep else 0
        self.tv_seg.delete(*self.tv_seg.get_children())
        self.segs = []
        if not self.cache or not self.entries:
            self.lb_rest.configure(text="Dòng chưa dịch xong: chưa mở tệp SRT nào.", fg=MUTED)
        elif self._busy:
            self.lb_rest.configure(text="Đang dịch… danh sách các đoạn chưa dịch xong sẽ hiện ở đây khi dịch xong hoặc khi bạn bấm Dừng.", fg=MUTED)
        else:
            self.segs = T.segments(self.entries, self.cache, self.num(self.v_batch, 250, 1, 2000))
            left = sum(len(g["todo"]) for g in self.segs)
            cjk = sum(g["cjk"] for g in self.segs)
            if not self.segs:
                self.lb_rest.configure(text="✓ Không còn dòng nào chưa dịch — đã dịch hết (bấm 'Lưu SRT' nếu chưa lưu).", fg=GREEN)
            else:
                runs = len({g["lo"] for g in self.segs if g["part"] == 1})
                self.lb_rest.configure(text="⚠ Còn %d dòng chưa dịch xong%s — nằm ở %d đoạn không liền nhau. Chọn một đoạn → 'Copy đoạn đã chọn' (hoặc 'Copy TẤT CẢ chỗ còn sót' để lấy một lần mọi đoạn) → dán lên web dịch tay "
                                            "→ copy kết quả → 'Dán bản dịch từ clipboard'." %
                                       (left, (" (%d dòng còn tiếng Trung)" % cjk) if cjk else "", runs), fg=ORANGE)
                for i, g in enumerate(self.segs):
                    rng = ("Dòng %d → %d" % (g["lo"], g["hi"])) if g["hi"] > g["lo"] else "Dòng %d" % g["lo"]
                    if g["parts"] > 1:
                        rng += "  (phần %d/%d)" % (g["part"], g["parts"])
                    self.tv_seg.insert("", "end", iid=str(i), values=(rng, len(g["todo"]), g["cjk"] or "—"))
                self.tv_seg.selection_set(str(min(old, len(self.segs) - 1)))
        self.btn_copy.configure(state="normal" if self.segs else "disabled")
        self.btn_copy_all.configure(state="normal" if self.segs else "disabled")
        self.show_seg()

    def seg_current(self):
        sel = self.tv_seg.selection()
        return self.segs[int(sel[0])] if sel and int(sel[0]) < len(self.segs) else None

    def show_seg(self):
        g = self.seg_current()
        self.tx_seg.configure(state="normal")
        self.tx_seg.delete("1.0", "end")
        if g:
            self.tx_seg.insert("1.0", T.segment_text(g, "", "srt" if self.v_mtime.get() else "lines", False))
        self.tx_seg.configure(state="disabled")

    def copy_seg(self):
        g = self.seg_current()
        if not g:
            return
        txt = T.segment_text(g, self.prompt_text(), "srt" if self.v_mtime.get() else "lines", bool(self.v_mprompt.get()))
        self.clipboard_clear()
        self.clipboard_append(txt)
        self.update()
        self.say("Đã copy đoạn dòng %d → %d (%d dòng%s). Dán lên web dịch; có kết quả thì copy lại rồi bấm 'Dán bản dịch từ clipboard'." %
                 (g["lo"], g["hi"], len(g["todo"]), ", kèm prompt" if self.v_mprompt.get() and self.prompt_text() else ""), GREEN)

    def copy_all(self):
        """Copy MOT LAN moi dong con sot (cac doan nam xa nhau cung duoc): dong nao cung giu so goc nen dan ket qua ve van khop theo so."""
        g = T.all_segments(self.segs)
        if not g:
            return
        fmt = "srt" if self.v_mtime.get() else "lines"
        txt = T.segment_text(g, self.prompt_text(), fmt, bool(self.v_mprompt.get()))
        self.clipboard_clear()
        self.clipboard_append(txt)
        self.update()
        n, batch = len(g["todo"]), self.num(self.v_batch, 250, 1, 2000)
        msg = "Đã copy TẤT CẢ %d dòng còn sót (rải ở %d đoạn, từ dòng %d đến dòng %d%s). Dán lên web dịch; có kết quả thì copy lại rồi bấm 'Dán bản dịch từ clipboard'." % (
            n, g["runs"], g["lo"], g["hi"], ", kèm prompt" if self.v_mprompt.get() and self.prompt_text() else "")
        if n > batch:
            msg += " Nhiều hơn %d dòng/lần nên nếu web không nhận hết: dán phần đã trả về trước rồi bấm Copy TẤT CẢ lần nữa để lấy phần còn lại." % batch
        self.say(msg, GREEN if n <= batch else ORANGE)

    def goto_seg(self):
        g = self.seg_current()
        if not g:
            return
        if not self.tree.exists(str(g["lo"])):
            self.v_show.set(SHOW[0][1])
            self.fill_table()
        if self.tree.exists(str(g["lo"])):
            ids = [str(n) for n in g["todo"] if self.tree.exists(str(n))]
            self.tree.selection_set(ids)
            self.tree.see(str(g["lo"]))

    def paste_back(self):
        if not self.entries or not self.cache:
            messagebox.showinfo("SubVoice", "Chưa mở tệp SRT nào.")
            return
        try:
            txt = self.clipboard_get()
        except tk.TclError:
            txt = ""
        if not txt.strip():
            messagebox.showinfo("SubVoice", "Clipboard đang trống. Hãy copy bản dịch từ web trước (cả khối code kết quả).")
            return
        got = matching.read_reply(txt, self.entries, final=True)     # ghep theo so thu tu + doi chieu cau goc / moc gio; moc gio trong clipboard KHONG bao gio duoc ghi ra
        if not got:
            messagebox.showwarning("SubVoice", "Không nhận ra bản dịch trong clipboard.\nCần dạng khối SRT (số, dòng giờ, lời dịch) hoặc dạng '[số] lời dịch'.")
            return
        acc = bad = skip = 0
        changed = []
        for n, t_ in got.items():
            e = self.entries[n - 1]
            if self.cache.is_done(n):
                skip += 1
                continue
            if T.good(e["text"], t_):
                if self.cache.put(n, t_):
                    acc += 1
                    changed.append(n)
            else:
                self.cache.put_part(n, t_)
                bad += 1
                changed.append(n)
        self.cache.save()
        for n in changed:
            self.set_row(n)
        if changed:
            self.dirty = True
            self.shell.set_dirty(True)
        self.update_stats()
        self.refresh_rest()
        msg = "Đã nhận %d dòng từ clipboard" % acc
        if bad:
            msg += " · %d dòng vẫn còn chữ gốc/chưa sạch (tô vàng)" % bad
        if skip:
            msg += " · bỏ qua %d dòng đã dịch sẵn" % skip
        if got.altered:
            msg += " · web đã đổi mốc giờ ở %d khối → bỏ qua, dùng mốc giờ gốc" % len(got.altered)
        for ln in matching.describe(got, "Clipboard", want_echo=False):
            self.log_line(ln.strip())
        if got.rejected or got.conflict:
            msg += " · BỎ %d dòng không khớp câu gốc (dán lại hoặc dịch lại riêng)" % (len(got.rejected) + len(got.conflict))
        left = sum(len(g["todo"]) for g in self.segs)
        msg += (". Còn %d dòng chưa dịch." % left) if left else ". Đã dịch hết — bấm 'Lưu SRT' để ghi ra tệp."
        self.say(msg, GREEN if not left and not bad else ORANGE)

    # ----- sua chu truc tiep
    def on_dbl(self, ev):
        iid = self.tree.identify_row(ev.y)
        if iid and self.tree.identify_column(ev.x) == "#4":
            self.start_edit(iid)

    def edit_sel(self):
        s = self.tree.selection()
        if s:
            self.start_edit(s[0])

    def start_edit(self, iid):
        if not self.cache or self.cache.blank(int(iid)):
            return
        self.end_edit(True)
        self.tree.see(iid)
        self.update_idletasks()
        bb = self.tree.bbox(iid, "tr")
        if not bb:
            return
        x, y, w, h = bb
        n = int(iid)
        var = tk.StringVar(value=self.cache.text(n))
        e = tk.Entry(self.tree, textvariable=var, bg="#0b0d12", fg="#ffffff", insertbackground="#ffffff", relief="flat", font=FONT, highlightthickness=2,
                     highlightbackground=ACCENT, highlightcolor=ACCENT)
        e.place(x=x, y=y, width=w, height=h)
        e.focus_set()
        e.select_range(0, "end")
        e.icursor("end")
        e.bind("<Return>", lambda ev: (self.end_edit(True), "break")[1])
        e.bind("<Escape>", lambda ev: (self.end_edit(False), "break")[1])
        e.bind("<Tab>", lambda ev: (self.edit_next(1), "break")[1])
        e.bind("<ISO_Left_Tab>", lambda ev: (self.edit_next(-1), "break")[1])
        e.bind("<Down>", lambda ev: (self.edit_next(1), "break")[1])
        e.bind("<Up>", lambda ev: (self.edit_next(-1), "break")[1])
        e.bind("<FocusOut>", lambda ev: self.end_edit(True))
        self._edit = (iid, e, var)

    def end_edit(self, commit=True):
        if not self._edit:
            return
        iid, e, var = self._edit
        self._edit = None
        new = var.get().strip()
        try:
            e.destroy()
        except Exception:
            pass
        if not commit or not self.cache:
            return
        n = int(iid)
        old = self.cache.text(n)
        if new == old.strip():
            return
        if new:
            self.cache.put(n, new, edited=True)
        else:
            self.cache.drop(n)
        self.cache.save()
        self.dirty = True
        self.set_row(n)
        self.update_stats()
        self.shell.set_dirty(True)

    def edit_next(self, step):
        if not self._edit:
            return
        iid = self._edit[0]
        ids = list(self.tree.get_children())
        self.end_edit(True)
        if iid in ids:
            i = ids.index(iid) + step
            if 0 <= i < len(ids):
                self.tree.selection_set(ids[i])
                self.start_edit(ids[i])

    def on_menu(self, ev):
        iid = self.tree.identify_row(ev.y)
        if iid and iid not in self.tree.selection():
            self.tree.selection_set(iid)
        if self.tree.selection():
            self.menu.tk_popup(ev.x_root, ev.y_root)

    def sel_ns(self):
        return [int(i) for i in self.tree.selection()]

    def copy_src(self):
        for n in self.sel_ns():
            if not self.cache.blank(n):
                self.cache.put(n, self.entries[n - 1]["text"].replace("\n", " "), edited=True)
                self.set_row(n)
        self.cache.save()
        self.dirty = True
        self.update_stats()
        self.shell.set_dirty(True)

    def clear_sel(self):
        for n in self.sel_ns():
            self.cache.drop(n)
            self.set_row(n)
        self.cache.save()
        self.dirty = True
        self.update_stats()
        self.shell.set_dirty(True)

    # ------------------------------------------------------------------ luu SRT
    def save_srt(self, quiet=False):
        if not self.entries or not self.cache:
            messagebox.showinfo("SubVoice", "Chưa mở tệp SRT nào.")
            return None
        self.end_edit(True)
        try:
            p, miss = T.save_output(self.entries, self.cache, self.loaded, self.label, self.v_out.get().strip())
        except Exception as e:
            self.say("Không lưu được: %s" % e, RED)
            messagebox.showerror("SubVoice", "Không lưu được bản dịch:\n%s" % e)
            return None
        self.dirty = False
        self.shell.set_dirty(False)
        self.update_out_label()
        self.say("Đã lưu bản dịch: %s%s" % (p, "" if not miss else "  (còn %d dòng chưa dịch, giữ nguyên chữ gốc → tên tệp 'dịch dở')" % miss), GREEN if not miss else ORANGE)
        return p

    def save_as(self):
        if not self.entries or not self.cache:
            messagebox.showinfo("SubVoice", "Chưa mở tệp SRT nào.")
            return
        self.end_edit(True)
        init = T.out_path(self.loaded, self.label, True, self.v_out.get().strip())
        p = filedialog.asksaveasfilename(title="Lưu bản dịch thành…", initialdir=os.path.dirname(init), initialfile=os.path.basename(init), defaultextension=".srt",
                                         filetypes=[("Phụ đề SRT", "*.srt")])
        if not p:
            return
        if T.same_file(p, self.loaded):
            messagebox.showerror("SubVoice", "Không được lưu đè lên tệp SRT gốc. Hãy đặt tên khác.")
            return
        try:
            p, miss = T.save_output(self.entries, self.cache, self.loaded, self.label, path=p)
        except Exception as e:
            messagebox.showerror("SubVoice", "Không lưu được:\n%s" % e)
            return
        self.dirty = False
        self.shell.set_dirty(False)
        self.say("Đã lưu: %s" % p, GREEN)

    def ask_save_first(self):
        r = messagebox.askyesnocancel("SubVoice", "Bản dịch hiện tại có thay đổi chưa lưu ra tệp SRT.\nLưu trước khi tiếp tục?")
        if r is None:
            return False
        if r:
            return self.save_srt() is not None
        return True

    # ------------------------------------------------------------------ nhat ky / trang thai
    def say(self, msg, color=MUTED):
        self.lb_status.configure(text=msg, fg=color)
        self.log_line(msg, "err" if color == RED else "warn" if color == ORANGE else "ok" if color == GREEN else None)

    def log_line(self, msg, tag=None):
        store.log(msg)
        self.log_txt.configure(state="normal")
        self.log_txt.insert("end", "[%s] %s\n" % (time.strftime("%H:%M:%S"), msg), tag or ())
        try:
            if int(self.log_txt.index("end-1c").split(".")[0]) > 1500:
                self.log_txt.delete("1.0", "300.0")
        except Exception:
            pass
        self.log_txt.see("end")
        self.log_txt.configure(state="disabled")

    def clear_log(self):
        """Xoa log (man hinh + log.txt) VA bo nho ban dich cua tep dang mo: bam Dich sau do se dich lai tu dau (khong con bao 'da co san')."""
        if self.cache and self.entries and not self._busy:
            edited = len(self.cache.edited)
            kept = sum(1 for e in self.entries if self.cache.text(e["n"]))
            if edited and not messagebox.askyesno("SubVoice", "Có %d dòng bạn đã sửa tay. Xoá log sẽ xoá CẢ bản dịch đã nhớ (kể cả %d dòng sửa tay) để dịch lại từ đầu.\n\nVẫn xoá?" % (edited, edited)):
                return
            self.end_edit(False)
            self.cache.clear()
            self.fill_table()
            self.dirty = False
            self.update_stats()
            self.shell.set_dirty(False)
            msg = "Đã xoá log và xoá bản dịch đã nhớ (%d dòng) của tệp này — bấm «Bắt đầu dịch» để dịch lại từ đầu." % kept
        elif self._busy:
            msg = "Đang dịch nên chỉ xoá log (bản dịch đã nhớ được giữ). Dừng dịch rồi bấm «Xóa Log» lần nữa để xoá cả bản dịch đã nhớ."
        else:
            msg = "Đã xoá log (cả trên màn hình lẫn tệp log.txt)."
        self.log_txt.configure(state="normal")
        self.log_txt.delete("1.0", "end")
        self.log_txt.configure(state="disabled")
        store.clear_log()
        self.lb_status.configure(text=msg, fg=GREEN if "bản dịch đã nhớ (" in msg else MUTED)

    def set_busy(self, b):
        self._busy = b
        for w in (self.btn_start, self.btn_left, self.btn_redo):
            w.configure(state="disabled" if b else "normal")
        self.btn_stop.configure(state="normal" if b else "disabled")

    # ------------------------------------------------------------------ chay dich
    def check_ready(self, cfg):
        if not self.entries or not self.cache:
            p = self.v_srt.get().strip()
            if not (p and self.load_srt(p)):
                messagebox.showinfo("SubVoice", "Hãy chọn tệp SRT gốc trước (nút 'Chọn File').")
                return False
        elif self.v_srt.get().strip() and self.v_srt.get().strip() != self.loaded:
            if not self.load_srt(self.v_srt.get().strip()):
                return False
        if not self.prompt_text():
            messagebox.showwarning("SubVoice", "Prompt đang trống. Hãy nhập prompt yêu cầu dịch.")
            return False
        if cfg["mode"] == "api":
            k = cfg["api_kind"]
            prof = apis.profile(k)
            r = apis.resolve(k, cfg["api"].get(k))
            local = k == "ollama" or re.match(r"^https?://(localhost|127\.)", r["base_url"] or "")
            if not r["key"] and not local:
                messagebox.showwarning("SubVoice", "Chưa có API key cho %s.\nNhập key ở ô 'Key' (hoặc đặt biến môi trường %s)." % (prof["name"], prof["env"][0] if prof["env"] else ""))
                return False
            if not r["model"]:
                messagebox.showwarning("SubVoice", "Hãy chọn / nhập tên model cho %s (có thể bấm 'Lấy danh sách')." % prof["name"])
                return False
            if not r["base_url"]:
                messagebox.showwarning("SubVoice", "Hãy nhập địa chỉ API.")
                return False
        else:
            s = sitelib.get(cfg["site"], cfg["custom_url"])
            if not s.get("url"):
                messagebox.showwarning("SubVoice", "Hãy nhập địa chỉ trang web (ô bên cạnh 'Custom URL').")
                return False
        return True

    def start_run(self, targets=None, redo=False, keep=True, full=True, what="Đang dịch…", fix_first=False, select=None, kind=""):
        if self._busy:
            return
        if self._mbusy:                                                   # dang tai danh sach model (dung chung trinh duyet): cho xong roi tu dich
            self.say("Đang tải danh sách model từ trang — xong sẽ TỰ bắt đầu dịch.", ACCENT)
            self._after_models = lambda: self.start_run(targets, redo, keep, full, what, fix_first, select, kind)
            return
        cfg = copy.deepcopy(self.collect())
        if not self.check_ready(cfg):
            return
        self.shell.save_cfg_now()
        self.label = T.provider_label(cfg)
        if not self.cache or self.cache.label != self.label:
            self.cache = T.Cache(self.entries, self.label, share=True)
        prompt = self.prompt_text()
        self.cancel.clear()
        self.set_busy(True)
        self.pb.configure(value=0)
        self.nb.select(self.tab_prev)                             # hien bang xem tam ngay khi bat dau dich
        if select:
            self.v_show.set(SHOW[0][1])                           # hien du cac dong de thay ro cac dong dang duoc tich
        self.fill_table()
        if select:
            self.tick_rows(select)
        self.say(what + "  (nguồn: %s)" % self.label, ACCENT)
        cache, entries, loaded, outdir = self.cache, self.entries, self.loaded, cfg.get("out", "")
        self.run_info = {"full": full, "targets": len(targets) if targets is not None else len(entries), "kind": kind}
        label = self.label

        def logf(s):
            self.q.put(("log", s))

        def work():
            try:
                res = T.translate(entries, prompt, cfg, cache, log=logf, progress=lambda d, t: self.q.put(("progress", d, t)), cancel=self.cancel,
                                  on_update=lambda ch: self.q.put(("rows", ch)), targets=targets, redo=redo, keep_edited=keep, fix_first=fix_first)
                saved = None
                if full or (kind == "leftover" and drafts.managed(loaded) and not T.leftover(entries, cache)["all"]):
                    try:
                        saved = T.save_output(entries, cache, loaded, label, outdir)
                    except Exception as e:
                        logf("⚠ Không tự lưu được bản dịch: %s" % e)
                self.q.put(("done", res, saved))
            except Cancelled:
                self.q.put(("stopped",))
            except Fatal as e:
                self.q.put(("error", str(e)))
            except Exception as e:
                store.log("Loi: " + traceback.format_exc())
                self.q.put(("error", "%s: %s" % (type(e).__name__, e)))
        threading.Thread(target=work, daemon=True).start()

    def on_start(self):
        self.start_run(redo=bool(self.v_redo.get()), keep=True, full=True, what="Đang dịch toàn bộ…")

    def tick_rows(self, ns):
        """Tich chon (to sang) cac dong ns trong bang xem tam va cuon toi dong dau tien."""
        ids = [str(n) for n in ns if self.tree.exists(str(n))]
        if ids:
            self.tree.selection_set(ids)
            self.tree.see(ids[0])
        return len(ids)

    def leftover_info(self):
        if not self.entries or not self.cache:
            return None
        return T.leftover(self.entries, self.cache)

    def on_import_partial(self):
        """Nap SRT da dich mot phan (vd 'dich do' luu truoc do): dong nao da la tieng Viet thi giu, bam Dich chi dich tiep cac dong con tieng Trung."""
        if self._busy:
            return
        if not self.entries or not self.cache:
            messagebox.showinfo("SubVoice", "Hãy mở tệp SRT gốc (tiếng Trung) trước, rồi nạp bản dịch dở vào.", parent=self.winfo_toplevel())
            return
        path = filedialog.askopenfilename(parent=self.winfo_toplevel(), title="Chọn bản dịch dở (SRT đã dịch một phần, cùng mốc giờ với tệp gốc)",
                                          initialdir=os.path.dirname(self.loaded) or None, filetypes=[("Phụ đề SRT", "*.srt"), ("Tất cả", "*.*")])
        if not path:
            return
        try:
            other = srtio.load_srt(path)
            try:
                import speakers
                speakers.split_tags(other)
            except ImportError:
                pass
            taken, skipped = T.merge_partial(self.entries, self.cache, other)
        except Exception as e:
            messagebox.showerror("SubVoice", "Không nạp được bản dịch dở:\n%s" % e, parent=self.winfo_toplevel())
            return
        self.dirty = True
        self.shell.set_dirty(True)
        self.fill_table()
        self.refresh_rest()
        left = len(T.pending_lines(self.entries, self.cache))
        self.say("Đã nạp bản dịch dở: nhận %d dòng đã là tiếng Việt, bỏ qua %d dòng còn chữ Trung / trống. Còn %d dòng chưa dịch — bấm «Bắt Đầu Dịch» chỉ dịch phần này, không dịch lại từ đầu."
                 % (taken, skipped, left), GREEN if left or taken else ORANGE)

    def on_leftover(self):
        """Tu quet cac cau con sot (con chu Trung / chua co ban dich / chua dat), tich chon chung trong bang va chi gui dich lai dung nhung cau do."""
        if not self.entries or not self.cache:
            p = self.v_srt.get().strip()
            if not (p and self.load_srt(p)):
                messagebox.showinfo("SubVoice", "Hãy chọn tệp SRT gốc trước (nút 'Chọn File').")
                return
            self.provider_changed(force=True)
        if self._busy:
            return
        has_any = any(self.cache.text(e["n"]).strip() for e in self.entries)
        if not has_any:
            messagebox.showinfo("SubVoice", "Chưa có bản dịch nào để rà soát.\nHãy bấm 'Bắt Đầu Dịch' trước; xong nếu còn sót tiếng Trung thì bấm nút này.")
            return
        info = self.leftover_info()
        ns = info["all"]
        if not ns:
            self.nb.select(self.tab_prev)
            self.say("✓ Không còn câu nào sót — không có dòng nào còn chữ Trung hay thiếu bản dịch.", GREEN)
            messagebox.showinfo("SubVoice", "Không còn câu nào sót: không có dòng nào còn chữ Trung, thiếu hoặc chưa đạt.")
            return
        parts = []
        if info["cjk"]:
            parts.append("%d câu còn chữ Trung" % len(info["cjk"]))
        if info["missing"]:
            parts.append("%d câu chưa có bản dịch" % len(info["missing"]))
        if info["bad"]:
            parts.append("%d câu chưa đạt" % len(info["bad"]))
        self.start_run(targets=ns, redo=False, keep=True, full=True, fix_first=True, select=ns, kind="leftover",
                       what="Dịch lại %d câu còn sót (%s) — đã tích sẵn trong bảng…" % (len(ns), ", ".join(parts)))

    def on_retranslate(self):
        ns = self.sel_ns()
        if not ns:
            self.nb.select(self.tab_prev)
            messagebox.showinfo("SubVoice", "Hãy chọn (bấm) một hoặc nhiều dòng trong bảng 'Xem trước' trước.\nGiữ Ctrl / Shift để chọn nhiều dòng.")
            return
        if self.cache and any(n in self.cache.edited for n in ns):
            if not messagebox.askyesno("SubVoice", "Trong các dòng đã chọn có dòng bạn đã sửa tay. Dịch lại sẽ ghi đè chữ bạn sửa.\nVẫn dịch lại?"):
                return
        self.start_run(targets=ns, redo=True, keep=False, full=False, what="Dịch lại %d dòng đã chọn…" % len(ns))

    def on_stop(self):
        self.cancel.set()
        self.say("Đang dừng… (phần đã dịch được giữ lại)", ORANGE)

    # ------------------------------------------------------------------ bao ket qua
    def notify(self, title, msg, kind="info"):
        if self.shell.v_notify.get() or kind == "error":
            try:
                if os.name == "nt":
                    import winsound
                    winsound.MessageBeep(winsound.MB_ICONHAND if kind == "error" else winsound.MB_ICONASTERISK)
                else:
                    self.bell()
            except Exception:
                pass
            raise_window(self.winfo_toplevel())
            (messagebox.showerror if kind == "error" else messagebox.showwarning if kind == "warn" else messagebox.showinfo)(title, msg, parent=self.winfo_toplevel())

    def poll(self):
        self._tick += 1
        if self._tick % 25 == 0:
            self.check_sites_file()
        try:
            for _ in range(300):
                m = self.q.get_nowait()
                k = m[0]
                if k == "log":
                    s = m[1]
                    self.log_line(s, "err" if "lỗi" in s.lower() and "⚠" not in s else "warn" if s.lstrip().startswith("⚠") else None)
                    self.lb_status.configure(text=s.strip(), fg=ORANGE if s.lstrip().startswith("⚠") else MUTED)
                elif k == "progress":
                    d, t = m[1], m[2]
                    self.pb.configure(value=(100.0 * d / t) if t else 0)
                    self.lb_status.configure(text="Đã có bản dịch %d/%d dòng" % (d, t), fg=ACCENT)
                    self.update_stats()
                elif k == "rows":
                    for n in m[1]:
                        self.set_row(n)
                    self.dirty = True
                    self.shell.set_dirty(True)
                elif k == "done":
                    self.finish_done(m[1], m[2])
                elif k == "stopped":
                    self.set_busy(False)
                    self.fill_table()
                    self.refresh_rest()
                    self.say("Đã dừng. Còn %d dòng chưa dịch xong — bấm 'Bắt đầu dịch' để chạy tiếp từ chỗ dở (hoặc copy các đoạn dưới bảng để dịch tay)." %
                             sum(len(g["todo"]) for g in self.segs), ORANGE)
                elif k == "error":
                    self.set_busy(False)
                    self.fill_table()
                    self.refresh_rest()
                    self.say("LỖI: " + m[1], RED)
                    self.notify("SubVoice – có lỗi", "%s\n\nPhần đã dịch được giữ lại. Sửa lỗi rồi bấm 'Bắt đầu dịch' để chạy tiếp." % m[1], "error")
                elif k == "btest":
                    self.set_busy(False)
                    self.say(m[2], GREEN if m[1] else (ORANGE if m[1] is None else RED))
                    if m[1] is False:
                        messagebox.showerror("SubVoice – Test Browser", m[2], parent=self.winfo_toplevel())
                    elif m[1]:
                        self.notify("SubVoice – Test Browser", m[2])
                elif k == "mstate":
                    if self._mbusy:
                        self.lb_mstate.configure(text=m[1], fg=ACCENT)
                elif k == "mrefresh":
                    self.models_done(m[1], m[2], m[3])
                elif k == "models":
                    _, pk, lst, err = m
                    if err:
                        self.say("Không lấy được danh sách model: %s" % err, RED)
                    else:
                        self.api_models[pk] = lst
                        if self.api_key_of() == pk:
                            self.cb_amodel.configure(values=lst)
                        self.say("Lấy được %d model — bấm mũi tên ở ô Model để chọn." % len(lst), GREEN)
                elif k == "test":
                    self.say(m[2], GREEN if m[1] else RED)
                    if not m[1]:
                        messagebox.showerror("SubVoice – thử kết nối", m[2], parent=self.winfo_toplevel())
        except queue.Empty:
            pass
        self.after(80, self.poll)

    def finish_done(self, res, saved):
        self.set_busy(False)
        self.fill_table()
        full = self.run_info.get("full")
        done, total, flagged, missing = res["done"], res["total"], res["flagged"], res["missing"]
        self.pb.configure(value=100.0 * done / total if total else 100)
        leftover_run = self.run_info.get("kind") == "leftover"
        lines = [("Dịch lại câu sót: đã sạch %d/%d câu (nguồn: %s)." if leftover_run else "Đã dịch sạch %d/%d dòng (nguồn: %s).") % (done, total, self.label)]
        left, left_cjk = res.get("left", []), res.get("left_cjk", 0)
        if res.get("refused"):
            lines.append("⚠ %d dòng AI '%s' TỪ CHỐI dịch (thường do nội dung bạo lực / nhạy cảm): dòng %s%s. Đổi nguồn sang AI khác (ChatGPT / Claude / DeepSeek…) rồi bấm «Dịch lại câu còn sót» — chỉ gửi đúng các dòng này, phần đã dịch được giữ nguyên."
                         % (len(res["refused"]), self.label, ", ".join(str(n) for n in res["refused"][:12]), "…" if len(res["refused"]) > 12 else ""))
        rem = T.leftover(self.entries, self.cache) if leftover_run else None
        self.refresh_rest()
        if leftover_run:
            if rem["all"]:
                self.tick_rows(rem["all"])
                lines.append("⚠ Vẫn còn %d câu sót (%d còn chữ Trung, %d chưa có bản dịch%s) — đã tích sẵn trong bảng. Bấm lại 'Dịch lại câu còn sót' để thử tiếp, "
                             "hoặc dịch tay các đoạn ở khung 'Đoạn chưa dịch' dưới bảng." % (len(rem["all"]), len(rem["cjk"]), len(rem["missing"]),
                                                                                       (", %d chưa đạt" % len(rem["bad"])) if rem["bad"] else ""))
            else:
                lines.append("✓ Hết sót: không còn câu nào còn chữ Trung hay thiếu bản dịch.")
        elif left:
            lines.append("⚠ CÒN %d DÒNG CHƯA DỊCH XONG%s, nằm ở %d đoạn. Xem khung 'Đoạn chưa dịch' dưới bảng: chọn đoạn → Copy → dán lên web dịch tay → 'Dán bản dịch từ clipboard'." %
                         (len(left), (" (%d dòng còn tiếng Trung)" % left_cjk) if left_cjk else "", len({g["lo"] for g in self.segs if g["part"] == 1})))
        elif flagged and not leftover_run:
            lines.append("⚠ %d dòng cần xem lại (tô vàng/đỏ trong bảng; nút 'Dòng cần xem ▶' để nhảy tới)%s." %
                         (len(flagged), (", trong đó %d dòng hoàn toàn chưa có bản dịch" % len(missing)) if missing else ""))
        if saved:
            self.dirty = False
            self.shell.set_dirty(False)
            lines.append("Đã lưu bản dịch thành tệp riêng:\n%s%s\n(Tệp gốc không bị sửa.)" % (saved[0], "" if not saved[1] else "\n⚠ Còn %d dòng chưa dịch giữ nguyên chữ gốc nên tệp tên 'dịch dở'." % saved[1]))
            if saved[1]:
                rp = T.remaining_path(self.loaded, self.label, self.v_out.get().strip())
                if os.path.exists(rp):
                    lines.append("Phần CÒN LẠI (%d dòng chưa dịch) đã lưu riêng:\n%s\nĐưa tệp này cho AI khác dịch, xong bấm «Nạp bản dịch dở…» để ghép vào." % (saved[1], rp))
        elif not full:
            lines.append("Đây là lần dịch một phần — bấm 'Lưu SRT' để ghi ra tệp khi hài lòng.")
        self.update_stats()
        ok = not rem["all"] if leftover_run else not flagged
        if leftover_run:
            self.say(lines[0] + (" Còn %d câu sót." % len(rem["all"]) if rem["all"] else " Hết sót!"), GREEN if ok else ORANGE)
        else:
            self.say(lines[0] + (" Có %d dòng cần xem." % len(flagged) if flagged else " Hoàn tất!"), GREEN if ok else ORANGE)
        self.notify(("SubVoice – dịch xong" if ok else "SubVoice – dịch xong, có dòng cần xem") if not leftover_run else ("SubVoice – hết câu sót" if ok else "SubVoice – còn câu sót"),
                    "\n".join(lines), "info" if ok else "warn")

    # ------------------------------------------------------------------ thoat
    def can_close(self):
        if self._busy:
            if not messagebox.askyesno("SubVoice", "Đang dịch. Thoát bây giờ? (phần đã dịch được giữ lại để chạy tiếp lần sau)"):
                return False
            self.cancel.set()
        self.end_edit(True)
        if self.dirty and self.entries and self.cache and not self._busy:
            r = messagebox.askyesnocancel("SubVoice", "Bản dịch có thay đổi chưa lưu ra tệp SRT.\nLưu trước khi thoát?")
            if r is None:
                return False
            if r:
                self.save_srt()
        return True

    def shutdown(self):
        self.cancel.set()
        self._mcancel.set()
        try:
            self.collect()
        except Exception:
            pass
