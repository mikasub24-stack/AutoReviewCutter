"""Giu chuot keo de cuon trang Edit (2.6.40): keo thi cuon va khong bam nham, bam thi van chon nhu cu."""
import os, sys, unittest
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
        r = subprocess.run([sys.executable, os.path.abspath(__file__), "DragScroll"], capture_output=True, text=True, timeout=120)
        self.assertEqual(r.returncode, 0, r.stdout[-2000:] + r.stderr[-3000:])


class DragScroll(unittest.TestCase):
    def setUp(self):
        import edit_dragscroll as D
        self.root = r = tk.Tk()
        r.geometry("240x220+0+0")
        self.cv = cv = tk.Canvas(r, width=200, height=150, highlightthickness=0)
        cv.pack()
        inner = tk.Frame(cv)
        cv.create_window(0, 0, window=inner, anchor="nw")
        self.hits = []
        self.rows = []
        for i in range(20):
            lb = tk.Label(inner, text="mau %d" % i, width=20, height=1)
            lb.pack()
            lb.bind("<Button-1>", lambda e, i=i: self.hits.append(i))
            self.rows.append(lb)
        self.slider = tk.Canvas(inner, width=100, height=20)
        self.slider.pack()
        self.slider.bind("<B1-Motion>", lambda e: None)
        r.update()
        cv.configure(scrollregion=cv.bbox("all"))
        D.area(cv)
        r.update()

    def tearDown(self):
        self.root.destroy()

    def gesture(self, w, dy, dx=0):
        x, y = 5, 5
        X, Y = w.winfo_rootx() + x, w.winfo_rooty() + y
        w.event_generate("<Enter>", x=x, y=y)
        w.event_generate("<ButtonPress-1>", x=x, y=y, rootx=X, rooty=Y)
        if dx or dy:
            w.event_generate("<B1-Motion>", x=x + dx, y=y + dy, rootx=X + dx, rooty=Y + dy, state=256)
        w.event_generate("<ButtonRelease-1>", x=x + dx, y=y + dy, rootx=X + dx, rooty=Y + dy)
        self.root.update()

    def test_drag_scrolls_and_does_not_pick(self):
        self.gesture(self.rows[4], -60)
        self.assertEqual(self.hits, [])
        self.assertAlmostEqual(self.cv.canvasy(0), 60, delta=2)
        self.gesture(self.rows[6], 40)
        self.assertEqual(self.hits, [])
        self.assertAlmostEqual(self.cv.canvasy(0), 20, delta=2)

    def test_click_still_picks_once(self):
        self.gesture(self.rows[2], 0)
        self.gesture(self.rows[3], 2)                 # nhich tay mot chut van la bam
        self.assertEqual(self.hits, [2, 3])
        self.assertEqual(self.cv.canvasy(0), 0)

    def test_sideways_swipe_is_not_a_click(self):
        self.gesture(self.rows[2], 0, dx=60)
        self.assertEqual(self.hits, [])

    def test_widgets_that_drag_themselves_are_left_alone(self):
        self.slider.event_generate("<Enter>", x=5, y=5)
        self.assertNotIn("DragScroll", self.slider.bindtags())

    def test_nothing_to_scroll_acts_on_press(self):
        self.cv.configure(scrollregion=(0, 0, 200, 100))
        w = self.rows[1]
        w.event_generate("<Enter>", x=5, y=5)
        w.event_generate("<ButtonPress-1>", x=5, y=5)
        self.assertEqual(self.hits, [1])
        w.event_generate("<ButtonRelease-1>", x=5, y=5)
        self.assertEqual(self.hits, [1])


def load_tests(loader, tests, pattern):
    return loader.loadTestsFromTestCase(Runner)


if __name__ == "__main__":
    unittest.main()
