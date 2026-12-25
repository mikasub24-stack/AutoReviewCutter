"""Trinh phat la cua so rieng nhung van nam dung cho (Bo cuc -> Chup rieng duoc trinh phat)."""
import json, os, sys, tempfile, time, unittest
from types import SimpleNamespace
from unittest import mock

try:
    import tkinter as tk
    _probe = tk.Tk(); _probe.destroy()
    HAVE_TK = True
except Exception:
    HAVE_TK = False


@unittest.skipUnless(HAVE_TK, "can man hinh Tk")
class OwnPlayerTest(unittest.TestCase):
    def setUp(self):
        import edit_tab, app as APPMOD
        self.tmp = tempfile.TemporaryDirectory()
        patch = mock.patch.object(edit_tab.Page, "_prefs_file", staticmethod(lambda: __import__("pathlib").Path(self.tmp.name) / "edit_prefs.json"))
        patch.start(); self.addCleanup(patch.stop); self.addCleanup(self.tmp.cleanup)
        self.root = tk.Tk(); self.root.geometry("1100x720+0+0"); self.addCleanup(self.root.destroy)
        fake = SimpleNamespace(EDIT_VOICE_AUTO=APPMOD.App.EDIT_VOICE_AUTO, clone_voices=lambda: SimpleNamespace(names=lambda: []), _ms_live_voices=lambda: [])
        fake.tts_voice_choices = lambda: APPMOD.App.tts_voice_choices(fake)
        fake.edit_voice_catalog = lambda: APPMOD.App.edit_voice_catalog(fake)
        self.page = edit_tab.Page(self.root, fake); self.page.pack(fill="both", expand=True)
        self.addCleanup(lambda: self.page.set_own_player(False, save=False))
        self.pump(.6)

    def pump(self, seconds):
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            self.root.update(); time.sleep(.02)

    def rect(self, w):
        return (w.winfo_rootx(), w.winfo_rooty(), w.winfo_width(), w.winfo_height())

    def test_sits_on_the_player_panel_and_follows_it(self):
        home = self.page.preview
        self.page.toggle_own_player(); self.pump(1.0)
        self.assertIsNotNone(self.page.own_win)
        self.assertEqual(self.rect(self.page.own_win), self.rect(self.page.writer))
        self.assertIs(self.page.preview.winfo_toplevel(), self.page.own_win)
        self.root.geometry("1000x680+60+40"); self.pump(1.0)
        self.assertEqual(self.rect(self.page.own_win), self.rect(self.page.writer))
        self.assertTrue(json.loads(self.page._prefs_file().read_text(encoding="utf-8"))["player_own_window"])
        self.page.toggle_own_player(); self.pump(.6)
        self.assertIsNone(self.page.own_win); self.assertIs(self.page.preview, home)

    def test_hides_with_the_page_and_comes_back(self):
        self.page.set_own_player(True); self.pump(1.0)
        self.page.pack_forget(); self.pump(.8)
        self.assertIsNone(self.page.own_win)
        self.page.pack(fill="both", expand=True); self.pump(1.0)
        self.assertIsNotNone(self.page.own_win)

    def test_ordinary_detached_window_still_works(self):
        self.page.set_own_player(True); self.pump(1.0)
        self.page.float_player(); self.pump(.6)
        self.assertIsNone(self.page.own_win); self.assertIsNotNone(self.page.player_window)
        self.assertFalse(self.page.player_window.overrideredirect())
        self.page.dock_player(); self.pump(1.0)
        self.assertIsNotNone(self.page.own_win)

    def test_shortcut_keys_work_from_the_separate_player(self):
        self.page.p["clips"] = [dict(path="khong-co.mp4", **{"in": 0., "out": 4.}, max=20., audio=False)]
        self.page.refresh(); self.page.set_own_player(True); self.pump(1.0)
        self.page.preview.focus_force(); self.pump(.3)
        self.page.preview.event_generate("<KeyPress>", keysym="Right"); self.pump(.3)
        self.assertGreater(self.page.t, 0)

    @unittest.skipUnless(sys.platform == "win32", "chi Windows")
    def test_windows_sees_a_separate_owned_window(self):
        """Dieu kien de cong cu chup cua so chon duoc rieng trinh phat."""
        import ctypes
        from ctypes import wintypes as W
        self.page.set_own_player(True); self.pump(1.2)
        u = ctypes.WinDLL("user32")
        u.GetWindow.argtypes = [W.HWND, W.UINT]; u.GetWindow.restype = W.HWND
        u.GetAncestor.argtypes = [W.HWND, W.UINT]; u.GetAncestor.restype = W.HWND
        u.GetWindowLongW.argtypes = [W.HWND, ctypes.c_int]; u.IsWindowVisible.argtypes = [W.HWND]
        hwnd = int(self.page.own_win.wm_frame(), 16); main = int(self.root.wm_frame(), 16)
        self.assertEqual(u.GetWindow(hwnd, 4), main)                      # GW_OWNER
        self.assertFalse(u.GetWindowLongW(hwnd, -16) & 0x40000000)        # khong phai WS_CHILD
        self.assertFalse(u.GetWindowLongW(hwnd, -20) & 0x80)              # khong phai cua so cong cu
        self.assertTrue(u.IsWindowVisible(hwnd))
        found = []
        Proc = ctypes.WINFUNCTYPE(W.BOOL, W.HWND, W.LPARAM)
        u.EnumWindows.argtypes = [Proc, W.LPARAM]
        u.EnumWindows(Proc(lambda h, _: found.append(h) or True), 0)
        self.assertIn(hwnd, found)                                        # la cua so cap cao nhat
        self.assertLess(found.index(hwnd), found.index(main))             # nam TREN cua so app


if __name__ == "__main__":
    unittest.main()
