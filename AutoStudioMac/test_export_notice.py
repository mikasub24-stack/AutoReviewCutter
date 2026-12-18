"""Thong bao «Xuat video xong»: tieng chuong tu tao + the noi (Xem video / Mo thu muc / Dong). Khong can Tk that: lop duoc nap tu ma nguon voi Tk gia."""
import ast, io, os, struct, sys, tempfile, unittest, wave
from pathlib import Path
from types import SimpleNamespace as NS
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import notifysound

SRC = Path(HERE) / "autoplay" / "tab.py"
TREE = ast.parse(SRC.read_text(encoding="utf-8"))
CLASS = next(n for n in TREE.body if isinstance(n, ast.ClassDef) and n.name == "ExportNotice")


class Widget:
    """Moi widget gia ghi lai lenh goi; pack / place / ... khong lam gi."""
    log = []

    def __init__(self, *a, **k):
        self.args, self.kw, self.calls, self.dead = a, k, [], False

    def __getattr__(self, name):
        if name.startswith("__"):
            raise AttributeError(name)
        return lambda *a, **k: self.calls.append((name, a, k))

    def destroy(self):
        self.dead = True

    def winfo_reqheight(self):
        return 120

    def winfo_screenwidth(self):
        return 1920

    def winfo_screenheight(self):
        return 1080


class Button(Widget):
    def __init__(self, parent, text, command, **kw):
        super().__init__(parent, text, command, **kw)
        self.text, self.command = text, command


def load(open_error=None, chime=None):
    class Toplevel(Widget):
        pass
    tk = NS(Toplevel=Toplevel, Frame=Widget, Label=Widget, TclError=RuntimeError)
    theme = NS(PANEL="#111", PANEL_BORDER="#222", FONTB=("x", 10), FONTS=("x", 9), ACCENT="#5f74ff", MUTED="#999", Btn=Button)
    sound = NS(chime=chime or mock.Mock())
    env = {"tk": tk, "theme": theme, "notifysound": sound, "Path": Path}
    mod = ast.Module(body=[CLASS], type_ignores=[])
    exec(compile(mod, str(SRC), "exec"), env)
    return env["ExportNotice"], sound


class Chime(unittest.TestCase):
    def test_wav_is_a_short_audible_clip_that_does_not_clip(self):
        w = wave.open(io.BytesIO(notifysound.chime_wav_bytes()))
        self.assertEqual((w.getnchannels(), w.getsampwidth(), w.getframerate()), (1, 2, 44100))
        seconds = w.getnframes() / w.getframerate()
        self.assertTrue(0.5 < seconds < 1.5, seconds)
        data = struct.unpack("<%dh" % w.getnframes(), w.readframes(w.getnframes()))
        peak = max(abs(x) for x in data) / 32767
        self.assertTrue(0.3 < peak < 0.9, peak)
        self.assertTrue(max(abs(x) for x in data[int(.28 * 44100):int(.40 * 44100)]) > 3000)      # not cuoi con vang len
        self.assertLess(abs(data[0]), 200)                                                      # bat dau gan 0: khong «tach»

    def test_windows_plays_the_file_asynchronously_and_never_blocks(self):
        calls = []
        fake = NS(SND_FILENAME=1, SND_ASYNC=2, SND_NODEFAULT=4, MB_ICONASTERISK=64, PlaySound=lambda *a: calls.append(a), MessageBeep=lambda *a: calls.append(("beep",)))
        with mock.patch.object(sys, "platform", "win32"), mock.patch.dict(sys.modules, {"winsound": fake}):
            self.assertTrue(notifysound.chime())
        path, flags = calls[0]
        self.assertTrue(path.endswith(".wav") and os.path.isfile(path))
        self.assertTrue(flags & 2, "SND_ASYNC: khong duoc chan giao dien")

    def test_failures_are_swallowed(self):
        fake = NS(SND_FILENAME=1, SND_ASYNC=2, SND_NODEFAULT=4, MB_ICONASTERISK=64, PlaySound=mock.Mock(side_effect=RuntimeError("no device")))
        with mock.patch.object(sys, "platform", "win32"), mock.patch.dict(sys.modules, {"winsound": fake}):
            self.assertFalse(notifysound.chime())
        with mock.patch.object(sys, "platform", "linux"):
            self.assertFalse(notifysound.chime())
            host = mock.Mock()
            self.assertTrue(notifysound.chime(host))
            host.bell.assert_called_once()


class Notice(unittest.TestCase):
    def build(self, **kw):
        cls, sound = load(**kw)
        opened, errors = [], []
        with tempfile.TemporaryDirectory() as t:
            video = Path(t) / "video xong.mp4"
            video.write_bytes(b"x")
            n = cls(NS(), video, lambda p: opened.append(Path(p)), errors.append)
            return n, sound, opened, errors, video

    def buttons(self, n):
        return {b.text: b for b in (n.dismiss, n.watch_button, n.open_folder_button)}

    def test_it_is_a_floating_always_on_top_card_with_three_buttons_and_a_sound(self):
        n, sound, opened, errors, video = self.build()
        self.assertEqual(sorted(self.buttons(n)), ["Mở thư mục", "Đóng", "▶  Xem video"])
        names = [c[0] for c in n.calls]
        self.assertIn("overrideredirect", names)
        top = [c for c in n.calls if c[0] == "attributes"]
        self.assertEqual(top[0][1], ("-topmost", True))
        self.assertLess(names.index("withdraw"), names.index("deiconify"))
        geo = next(c for c in n.calls if c[0] == "geometry")[1][0]
        self.assertEqual(geo, "360x120+1536+884")                       # goc duoi phai man hinh, chua cho thanh tac vu
        sound.chime.assert_called_once_with(n)

    def test_watch_opens_the_video_folder_opens_its_directory_close_destroys(self):
        n, _, opened, errors, video = self.build()
        b = self.buttons(n)
        b["▶  Xem video"].command()
        b["Mở thư mục"].command()
        self.assertEqual(opened, [video, video.parent])
        b["Đóng"].command()
        self.assertTrue(n.dead)

    def test_open_error_is_reported_not_raised(self):
        cls, _ = load()
        errors = []
        with tempfile.TemporaryDirectory() as t:
            p = Path(t) / "a.mp4"
            p.write_bytes(b"x")
            def boom(path):
                raise OSError("no player")
            n = cls(NS(), p, boom, errors.append)
            n.watch_button.command()
        self.assertEqual(len(errors), 1)


if __name__ == "__main__":
    unittest.main()
