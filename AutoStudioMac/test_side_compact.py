"""Thanh ben trai thu gon (2.6.38): chi con bieu tuong, nho lua chon; mo rong lai du chu."""
import os, sys, types, unittest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
try:
    import tkinter as tk
    _r = tk.Tk(); _r.destroy()
    HAVE_TK = True
except Exception:
    HAVE_TK = False


@unittest.skipUnless(HAVE_TK, "can Tk")
class Runner(unittest.TestCase):
    def test_in_child(self):
        """Chay trong tien trinh rieng: cua so Tk rieng khong lam lech tieu diem phim cua cac bai thu khac."""
        import subprocess
        r = subprocess.run([sys.executable, os.path.abspath(__file__), "SideCompact"], capture_output=True, text=True, timeout=120)
        self.assertEqual(r.returncode, 0, r.stdout[-2000:] + r.stderr[-3000:])


class SideCompact(unittest.TestCase):
    def test_collapse_keeps_icons_and_remembers(self):
        import app as A
        r = tk.Tk()
        try:
            saved = []
            r.cfg = {"side_compact": False}; r.nav = {}; r.show_tab = lambda k: None; r.show_changes = lambda: None
            r.save_cfg = lambda: saved.append(dict(r.cfg))
            for n in ("build_sidebar", "set_side_compact", "_side_arrow", "_side_tick"):
                setattr(r, n, types.MethodType(getattr(A.App, n), r))
            r.build_sidebar(); r.update()
            full = {k: it.lb.cget("text") for k, it in r.nav.items()}
            wide = int(r.side.cget("width"))
            r.set_side_compact(True); r.update()
            self.assertLess(int(r.side.cget("width")), wide / 2)
            for k, it in r.nav.items():
                self.assertEqual(it.lb.cget("text"), full[k].split()[0])
            self.assertTrue(saved and saved[-1]["side_compact"])
            r.set_side_compact(False); r.update()
            self.assertEqual(int(r.side.cget("width")), wide)
            self.assertEqual({k: it.lb.cget("text") for k, it in r.nav.items()}, full)
            self.assertFalse(saved[-1]["side_compact"])
        finally:
            r.destroy()


def load_tests(loader, tests, pattern):
    if __name__ == "__main__":
        return tests
    return loader.loadTestsFromTestCase(Runner)


if __name__ == "__main__":
    unittest.main()
