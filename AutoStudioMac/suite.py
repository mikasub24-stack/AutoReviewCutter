# -*- coding: utf-8 -*-
"""Gop SubVoice (Dich phu de SRT + Lay sub Jianying/CapCut + Quet hardsub) vao Auto Studio: moi chuc nang la 1 TAB rieng o thanh ben trai.
 - Cung cua so, cung bang mau / nut bo goc cua Auto Studio.
 - Du lieu cua 2 tab nay nam o  ~/AutoStudioData/subvoice  (lan dau chep cau hinh + kho prompt + danh sach trang + bo nho dich tu ~/SubVoiceData neu co).
 - ffmpeg: dung chung MOT ban cua Auto Studio (~/AutoStudioData/tools), khong tai them.
 - Moi tab chi nap vao bo nho khi bam vao lan dau (may nhe); dang chay o tab nay van sang tab khac duoc.
 - Lay sub xong chi luu .srt canh video; muon dich thi sang tab Dich phu de (hai tab doc lap)."""
import os, shutil, sys, traceback
import tkinter as tk

import appinfo, theme, tools

DATA_SUB = os.path.join(tools.DATA, "subvoice")
OLD_DATA = os.path.join(os.path.expanduser("~"), "SubVoiceData")
PAGES = {"translate": ("page_translate", "TranslatePage"), "extract": ("page_extract", "HardsubPage"), "asr": ("page_extract", "AsrPage"), "asrcc": ("page_extract", "AsrCapCutPage"), "asrbili": ("page_extract", "AsrBilibiliPage"), "home": ("page_home", "HomePage")}
_READY = {"ok": False, "err": ""}
os.environ["SUBVOICE_DATA"] = DATA_SUB            # dat ngay khi nap module: goi subvoice (neu co) luon doc/ghi dung thu muc cua Auto Studio


def migrate():
    """Lan dau: chep cau hinh cu cua SubVoice ban rieng (neu co) sang thu muc moi. Khong ghi de, khong chep ffmpeg (da dung chung) va ho so trinh duyet (dang nhap lai 1 lan)."""
    try:
        os.makedirs(DATA_SUB, exist_ok=True)
        if os.path.exists(os.path.join(DATA_SUB, ".migrated")) or not os.path.isdir(OLD_DATA):
            return
        for n in ("config.json", "prompts.json", "sites.json"):
            s, d = os.path.join(OLD_DATA, n), os.path.join(DATA_SUB, n)
            if os.path.isfile(s) and not os.path.exists(d):
                shutil.copy2(s, d)
        s, d = os.path.join(OLD_DATA, "translate_cache"), os.path.join(DATA_SUB, "translate_cache")
        if os.path.isdir(s) and not os.path.exists(d):
            shutil.copytree(s, d)
        with open(os.path.join(DATA_SUB, ".migrated"), "w", encoding="utf-8") as f:
            f.write("1")
    except Exception:
        pass


def bridge_ffmpeg():
    """ffmpeg cua SubVoice = ffmpeg cua Auto Studio: cung noi cat, cung 1 lan tai, cung khoa chong tai trung."""
    from subvoice import ffmpeg_dl as fd
    fd.TOOLS, fd.SHARED = tools.TOOLS, []
    fd.Stopped, fd.ToolError = tools.Stopped, tools.ToolError
    fd.find_ffmpeg = lambda app_dir=None, verify=False: tools.find_ffmpeg(app_dir or appinfo.APP_DIR, verify)
    fd.verify_or_repair = lambda app_dir=None, log=lambda s: None: tools.verify_or_repair(app_dir or appinfo.APP_DIR, log)
    fd.ensure_ffmpeg = lambda progress=None, cancel=None, urls=None, app_dir=None, min_size=tools.MIN_ZIP: tools.ensure_ffmpeg(progress, cancel, urls, app_dir or appinfo.APP_DIR, min_size)


def prepare():
    """Goi 1 lan truoc khi nap bat ky trang SubVoice nao. Tra ve True neu san sang; that bai thi _READY['err'] la ly do."""
    if _READY["ok"]:
        return True
    try:
        migrate()
        from subvoice import hosttheme
        hosttheme.use(theme, appinfo.NAME, appinfo.VERSION)
        bridge_ffmpeg()
        _READY["ok"] = True
    except Exception:
        _READY["err"] = traceback.format_exc()
    return _READY["ok"]


class Host:
    """Doi tuong 'shell' ma cac trang SubVoice mong doi (cau hinh, trang thai, luu cau hinh...). Phan con lai chuyen cho cua so chinh."""

    def __init__(self, app, area):
        from subvoice import store
        self.store = store
        store.trim_log()
        self.app, self.area = app, area
        self.cfg = store.load_config()
        self.v_close_browser = tk.BooleanVar(app, value=bool(self.cfg.get("close_browser", True)))
        self.v_notify = tk.BooleanVar(app, value=bool(self.cfg.get("notify", True)))
        self.pages, self.current = {}, None
        self._save_job, self._frozen, self._closing = None, False, False
        self.bar = None
        for v in (self.v_close_browser, self.v_notify):
            v.trace_add("write", lambda *a: self.save_cfg_soon())

    def __getattr__(self, name):                       # after, update, winfo_*, clipboard_*... lay tu cua so chinh
        if name in ("app", "pages", "store"):
            raise AttributeError(name)
        return getattr(self.app, name)

    # ------------------------------------------------------------------ trang
    def factory(self, key):
        import importlib
        mod, cls = PAGES[key]
        return getattr(importlib.import_module("subvoice." + mod), cls)

    def page(self, key):
        """Tao trang (lan dau) va tra ve."""
        if key not in self.pages:
            self.app.config(cursor="watch")
            self.app.update_idletasks()
            ov = None
            try:
                import splash
                ov = splash.Overlay(self.area, "Đang tải tab…")           # thanh Loading trong luc dung trang lan dau
            except Exception:
                ov = None
            try:
                self.pages[key] = self.factory(key)(self.area, self)
            finally:
                if ov is not None:
                    ov.close()
                self.app.config(cursor="")
        return self.pages[key]

    def show(self, key):
        pg = self.page(key)
        if self.current in self.pages and self.current != key:
            self.pages[self.current].pack_forget()
        self.current = key
        pg.pack(fill="both", expand=True)
        try:
            pg.on_show()
        except Exception:
            self.store.log("on_show loi: " + traceback.format_exc())

    def hide(self):
        """Roi khoi cac tab SubVoice (sang tab long tieng): trang van giu nguyen, viec dang chay van chay."""
        if self.current in self.pages:
            self.pages[self.current].pack_forget()
        self.current = None

    def busy(self, key=None):
        if key:
            p = self.pages.get(key)
            return bool(p is not None and p.busy)
        return any(p.busy for p in self.pages.values())

    any_busy = busy

    # ------------------------------------------------------------------ cau hinh
    def collect_shell(self, c):
        c["close_browser"] = bool(self.v_close_browser.get())
        c["notify"] = bool(self.v_notify.get())

    def save_cfg_soon(self, delay=900):
        if self._frozen:
            return
        if self._save_job is not None:
            self.app.after_cancel(self._save_job)
        self._save_job = self.app.after(delay, self.save_cfg_now)

    def save_cfg_now(self):
        if self._save_job is not None:
            try:
                self.app.after_cancel(self._save_job)
            except Exception:
                pass
            self._save_job = None
        if self._frozen:
            return True
        try:
            tp = self.pages.get("translate")
            if tp is not None:
                tp.collect()
            else:
                self.collect_shell(self.cfg)
            for k in ("extract", "asr", "asrcc", "asrbili"):
                ep = self.pages.get(k)
                if ep is not None:
                    ep.collect()
        except Exception:
            self.store.log("collect loi: " + traceback.format_exc())
        return self.store.save_config(self.cfg)

    def freeze_cfg(self):
        """Sau khi khoi phuc cau hinh tu ban sao luu: khong ghi de len cau hinh vua khoi phuc khi thoat."""
        self._frozen = True
        if self._save_job is not None:
            try:
                self.app.after_cancel(self._save_job)
            except Exception:
                pass
            self._save_job = None

    def set_dirty(self, b):
        pass

    def status(self, msg):
        if self.bar is not None:
            self.bar.configure(text=msg)

    # ------------------------------------------------------------------ thoat
    def can_close(self):
        for p in self.pages.values():
            try:
                if not p.can_close():
                    return False
            except Exception:
                self.store.log("can_close loi: " + traceback.format_exc())
        return True

    def close(self):
        self._closing = True
        self.save_cfg_now()
        for p in self.pages.values():
            try:
                p.shutdown()
            except Exception:
                pass
