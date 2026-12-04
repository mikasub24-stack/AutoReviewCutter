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


def grab(root, path):
    root.update_idletasks()
    root.lift()
    root.update()
    time.sleep(.3)
    root.update()
    x, y = root.winfo_rootx(), root.winfo_rooty()
    ImageGrab.grab(bbox=(x, y, x + root.winfo_width(), y + root.winfo_height())).save(path)


def no_dialogs(log):
    """Hop thoai modal se treo CI: ghi lai noi dung va tra loi mac dinh."""
    import tkinter.messagebox as mb
    for name, ret in (("showinfo", "ok"), ("showwarning", "ok"), ("showerror", "ok"), ("askyesno", False), ("askokcancel", False), ("askyesnocancel", None), ("askretrycancel", False)):
        setattr(mb, name, (lambda n, r: lambda *a, **k: (log.append("DIALOG %s: %s" % (n, " | ".join(str(x)[:160] for x in a))), r)[1])(name, ret))


def main(out):
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    log = []
    no_dialogs(log)
    root = A.App()
    root.geometry("1360x860+8+8")
    root.update()
    with tempfile.TemporaryDirectory() as t:
        d = Path(t)
        img, lp = assets(d)
        import wave
        with wave.open(str(d / "giong.wav"), "wb") as w:
            w.setnchannels(1); w.setsampwidth(2); w.setframerate(16000); w.writeframes(b"\0\0" * 16000)
        for key in sys.argv[2:] or ["edit", "smartcut", "tts"]:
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
            except Exception:
                log.append("%s FAIL\n%s" % (key, traceback.format_exc()))
    (out / "log.txt").write_text("\n".join(log), encoding="utf-8")
    root.destroy()


if __name__ == "__main__":
    main(sys.argv[1])
