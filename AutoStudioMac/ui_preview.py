"""Chup cua so Auto Studio THAT (khong phai trang roi): tab Edit co du lieu mau + vai tab khac de so giao dien. Chi dung cho CI xem truoc giao dien."""
import json, os, sys, time, tempfile, traceback
from pathlib import Path
from PIL import Image, ImageDraw, ImageGrab

os.environ.setdefault("AUTOSTUDIO_NOSPLASH", "1")
import app as A
import edit_render as ec


def assets(d):
    base = Image.new("RGB", (1280, 720), "#142442")
    pen = ImageDraw.Draw(base)
    for i in range(0, 1280, 60):
        pen.line((i, 0, i, 720), fill="#213756", width=1)
    for i in range(0, 720, 60):
        pen.line((0, i, 1280, i), fill="#213756", width=1)
    pen.rounded_rectangle((105, 104, 1175, 604), radius=48, fill="#233b61", outline="#406286", width=3)
    img = d / "nen.png"
    base.save(img)
    logo = Image.new("RGBA", (128, 128))
    g = ImageDraw.Draw(logo)
    g.rounded_rectangle((1, 1, 126, 126), radius=31, fill="#49dbc0")
    g.polygon([(48, 34), (93, 64), (48, 94)], fill="#163349")
    lp = d / "logo.png"
    logo.save(lp)
    return img, lp


def fill(page, img, lp):
    page.p["clips"] = [dict(path=str(img), **{"in": 0., "out": 11.}, max=3600., audio=False), dict(path=str(img), **{"in": 0., "out": 7.}, max=3600., audio=False)]
    page.p["audio"] = [dict(kind="audio", path=str(img.parent / "giong.wav"), start=.2, end=17.6, raw=17.4, gain=1, speed=1, pitch=False)]
    page.p["layers"] = [
        dict(kind="image", path=str(lp), start=0, end=18, x=.89, y=.18, w=.15, h=.17),
        dict(kind="blur", start=0, end=12, x=.5, y=.78, w=.39, h=.12, strength=21),
        dict(kind="text", text="Một timeline, một lần xuất", font="Be Vietnam Pro", font_file="@Be Vietnam Pro", look="Trắng · nền tím", start=1, end=8, x=.5, y=.88, size=.042),
        dict(kind="text", text="Kéo thả ảnh, chữ và vùng mờ", font="Bangers", font_file="@Bangers", look="Vàng nổi", start=8, end=17, x=.5, y=.87, size=.055)]
    page.sel = ("layers", 2)
    page.t = 3.8
    page.refresh()


def grab_full(root, path):
    """Chup TOAN BO cua so ke ca phan nam ngoai man hinh (PrintWindow); loi thi bo qua."""
    try:
        import ctypes
        from ctypes import wintypes
        u, g = ctypes.windll.user32, ctypes.windll.gdi32
        hwnd = u.GetParent(root.winfo_id())
        rc = wintypes.RECT()
        u.GetWindowRect(hwnd, ctypes.byref(rc))
        w, h = rc.right - rc.left, rc.bottom - rc.top
        dc = u.GetWindowDC(hwnd)
        mem = g.CreateCompatibleDC(dc)
        bmp = g.CreateCompatibleBitmap(dc, w, h)
        g.SelectObject(mem, bmp)
        u.PrintWindow(hwnd, mem, 2)

        class BI(ctypes.Structure):
            _fields_ = [("biSize", wintypes.DWORD), ("biWidth", wintypes.LONG), ("biHeight", wintypes.LONG), ("biPlanes", wintypes.WORD), ("biBitCount", wintypes.WORD),
                        ("biCompression", wintypes.DWORD), ("biSizeImage", wintypes.DWORD), ("x", wintypes.LONG), ("y", wintypes.LONG), ("c", wintypes.DWORD), ("i", wintypes.DWORD)]
        bi = BI(ctypes.sizeof(BI), w, -h, 1, 32, 0, 0, 0, 0, 0, 0)
        buf = ctypes.create_string_buffer(w * h * 4)
        g.GetDIBits(mem, bmp, 0, h, buf, ctypes.byref(bi), 0)
        Image.frombuffer("RGBA", (w, h), buf, "raw", "BGRA", 0, 1).convert("RGB").save(path)
        g.DeleteObject(bmp); g.DeleteDC(mem); u.ReleaseDC(hwnd, dc)
    except Exception:
        Path(str(path) + ".err").write_text(traceback.format_exc(), encoding="utf-8")


def grab(root, path):
    root.update_idletasks()
    root.lift()
    root.update()
    time.sleep(.3)
    root.update()
    x, y = root.winfo_rootx(), root.winfo_rooty()
    ImageGrab.grab(bbox=(x, y, x + root.winfo_width(), y + root.winfo_height())).save(path)


def grab_win(win, path):
    """Chup mot cua so con (bang nhan dan, hop thoai xuat)."""
    win.update_idletasks()
    win.lift()
    win.update()
    time.sleep(.3)
    win.update()
    x, y = win.winfo_rootx(), win.winfo_rooty()
    ImageGrab.grab(bbox=(x, y, x + win.winfo_width(), y + win.winfo_height())).save(path)


def popups(root, page, out, tag, log):
    """Mo bang nhan dan va hop thoai Xuat video that tren trang Edit, chup roi dong."""
    try:
        page.add_sticker("sub_dangky", 1., {"anim_in": "Bật nảy", "anim_loop": "Nhịp đập", "anim_out": "Mờ dần"}, 3.)
        page.open_stickers()
        root.update()
        grab_win(page._sticker_panel, out / ("stickers%s.png" % tag))
        log.append("stickers%s ok (panel %dx%d)" % (tag, page._sticker_panel.winfo_width(), page._sticker_panel.winfo_height()))
        page._sticker_panel.destroy()
    except Exception:
        log.append("stickers%s FAIL\n%s" % (tag, traceback.format_exc()))
    try:                                                     # muc «Cua toi»: thu muc lien ket + nhom + nut Tach tu video (anh gia, khong co file that cua ai)
        import tempfile
        from pathlib import Path
        from PIL import Image, ImageDraw
        import edit_stickers as E
        d = Path(tempfile.mkdtemp(prefix="ui-mine-"))
        (d / "mine").mkdir()
        pack = d / "Goi nhan dan thu" / "Like"
        pack.mkdir(parents=True)
        for i, c in enumerate(((255, 60, 60), (60, 140, 255), (60, 200, 110), (255, 190, 40))):
            im = Image.new("RGBA", (260, 120), (0, 0, 0, 0))
            ImageDraw.Draw(im).rounded_rectangle((6, 6, 254, 114), 24, fill=c + (255,))
            im.save(pack.parent / ("mau%d.png" % i))
            im.save(pack / ("like%d.gif" % i), save_all=True, append_images=[im.rotate(4, expand=False)], duration=120, loop=0)
        old = E.user_folder
        E.user_folder = lambda: d / "mine"
        try:
            E.add_user_root(str(pack.parent))
            page.open_stickers()
            panel = page._sticker_panel
            panel.pick_cat("Của tôi")
            root.update()
            grab_win(panel, out / ("mine%s.png" % tag))
            log.append("mine%s ok (%d anh, panel %dx%d)" % (tag, len(panel.mine), panel.winfo_width(), panel.winfo_height()))
            panel.destroy()
        finally:
            E.user_folder = old
    except Exception:
        log.append("mine%s FAIL\n%s" % (tag, traceback.format_exc()))
    try:
        import copy
        import edit_export_ui
        dlg = edit_export_ui.ExportDialog(page, copy.deepcopy(page.p), page.frame, page.t, lambda *a: None, default_name="Video-mau")
        root.update()
        grab_win(dlg, out / ("export%s.png" % tag))
        log.append("export%s ok (dialog %dx%d)" % (tag, dlg.winfo_width(), dlg.winfo_height()))
        dlg.destroy()
    except Exception:
        log.append("export%s FAIL\n%s" % (tag, traceback.format_exc()))


def no_dialogs(log):
    """Hop thoai modal se treo CI: ghi lai noi dung va tra loi mac dinh."""
    import tkinter.messagebox as mb
    for name, ret in (("showinfo", "ok"), ("showwarning", "ok"), ("showerror", "ok"), ("askyesno", False), ("askokcancel", False), ("askyesnocancel", None), ("askretrycancel", False)):
        setattr(mb, name, (lambda n, r: lambda *a, **k: (log.append("DIALOG %s: %s" % (n, " | ".join(str(x)[:160] for x in a))), r)[1])(name, ret))


def set_resolution(log, max_w=1920, max_h=1080):
    """May chu CI mac dinh 1024x768: doi sang do phan giai lon nhat <= 1920x1080 ma man hinh ao cho phep (de thay du bo cuc)."""
    try:
        import ctypes
        from ctypes import wintypes as W

        class DM(ctypes.Structure):
            _fields_ = [("n", ctypes.c_wchar * 32), ("sv", W.WORD), ("dv", W.WORD), ("size", W.WORD), ("extra", W.WORD), ("fields", W.DWORD), ("px", W.LONG), ("py", W.LONG), ("ori", W.DWORD), ("fo", W.DWORD),
                        ("color", ctypes.c_short), ("duplex", ctypes.c_short), ("yres", ctypes.c_short), ("tt", ctypes.c_short), ("collate", ctypes.c_short), ("form", ctypes.c_wchar * 32), ("logpix", W.WORD),
                        ("bpp", W.DWORD), ("w", W.DWORD), ("h", W.DWORD), ("flags", W.DWORD), ("freq", W.DWORD), ("a", W.DWORD), ("b", W.DWORD), ("c", W.DWORD), ("d", W.DWORD), ("e", W.DWORD), ("f", W.DWORD),
                        ("g", W.DWORD), ("hh", W.DWORD)]
        u = ctypes.windll.user32
        dm = DM()
        dm.size = ctypes.sizeof(DM)
        modes, i = set(), 0
        while u.EnumDisplaySettingsW(None, i, ctypes.byref(dm)):
            modes.add((dm.w, dm.h))
            i += 1
        log.append("modes: %s" % sorted(modes)[-8:])
        ok = [m for m in modes if m[0] <= max_w and m[1] <= max_h]
        if not ok:
            return
        w, h = max(ok, key=lambda m: m[0] * m[1])
        u.EnumDisplaySettingsW(None, -1, ctypes.byref(dm))
        dm.w, dm.h, dm.fields = w, h, 0x80000 | 0x100000
        r = u.ChangeDisplaySettingsW(ctypes.byref(dm), 0)
        log.append("set resolution %dx%d -> %s" % (w, h, r))
        time.sleep(2)
    except Exception:
        log.append("set_resolution failed\n" + traceback.format_exc())


def main(out):
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    log = []
    no_dialogs(log)
    set_resolution(log)
    root = A.App()
    sw, sh = root.winfo_screenwidth(), root.winfo_screenheight()
    log.append("screen %dx%d" % (sw, sh))
    root.geometry("%dx%d+0+0" % (sw - 4, sh - 100))                        # vua man hinh may chu CI (thanh tac vu chiem ~48 px)
    root.update()
    with tempfile.TemporaryDirectory() as t:
        d = Path(t)
        img, lp = assets(d)
        import wave
        with wave.open(str(d / "giong.wav"), "wb") as w:
            w.setnchannels(1); w.setsampwidth(2); w.setframerate(16000); w.writeframes(b"\0\0" * 16000)
        for key in sys.argv[2:] or ["edit", "smartcut", "tts", "asr", "asrbili"]:
            try:
                root.show_tab(key)
                root.update()
                if key == "edit":
                    page = root.views["edit"].page
                    fill(page, img, lp)
                    t0 = time.monotonic()
                    while page.frame is None and time.monotonic() < t0 + 10:
                        root.update(); time.sleep(.05)
                    page.sel = ("layers", 2)
                    page.refresh()
                grab(root, out / ("%s.png" % key))
                log.append("%s ok" % key)
                if key == "edit":
                    popups(root, page, out, "", log)
            except Exception:
                log.append("%s FAIL\n%s" % (key, traceback.format_exc()))
        try:                                                                 # may tinh xach 1366x768: kiem tra trang Edit con vua khong
            set_resolution(log, 1366, 768)
            root.update()
            sw, sh = root.winfo_screenwidth(), root.winfo_screenheight()
            log.append("screen now %dx%d" % (sw, sh))
            root.geometry("%dx%d+0+0" % (sw - 4, sh - 100))
            root.show_tab("edit")
            for _ in range(12):
                root.update(); time.sleep(.1)
            root.views["edit"].page.refresh()
            root.update()
            grab(root, out / "edit_1366.png")
            log.append("edit_1366 ok")
            popups(root, root.views["edit"].page, out, "_1366", log)
        except Exception:
            log.append("edit_1366 FAIL\n" + traceback.format_exc())
    (out / "log.txt").write_text("\n".join(log), encoding="utf-8")
    root.destroy()


if __name__ == "__main__":
    main(sys.argv[1])
