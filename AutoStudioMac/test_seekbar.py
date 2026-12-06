# -*- coding: utf-8 -*-
"""Thanh tua tron bong (theme.SeekBar): hinh hoc, tua bang chuot, cach dung tuong thich ttk.Scale. Chay trong tien trinh con voi Tk gia (khong can man hinh)."""
import os, subprocess, sys, unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
CHILD = os.environ.get("AUTOSTUDIO_FAKE_TK") == "1"
if CHILD:
    import fake_tk  # noqa: F401
    import theme as T


class Runner(unittest.TestCase):
    @unittest.skipIf(CHILD, "dang chay trong tien trinh con")
    def test_in_child(self):
        r = subprocess.run([sys.executable, "-W", "ignore", "-m", "unittest", "test_seekbar.Shapes", "test_seekbar.Widget", "test_seekbar.Scrolls"], cwd=HERE,
                           env=dict(os.environ, AUTOSTUDIO_FAKE_TK="1"), capture_output=True, text=True, timeout=120)
        self.assertEqual(r.returncode, 0, r.stdout[-2500:] + r.stderr[-2500:])


if CHILD:
    BG = "#151822"

    def thumb_center(shapes):
        """Qua cau chinh: hinh tron co vien 2 px (oval) co dai nhat voi width 2."""
        big = [s for s in shapes if s[0] == "oval" and s[-1] == 2][0]
        return (big[1] + big[3]) / 2., (big[2] + big[4]) / 2., (big[3] - big[1]) / 2.

    class Shapes(unittest.TestCase):
        def test_thumb_follows_fraction_and_stays_inside_canvas(self):
            w, h = 400, 28
            xs = []
            for f in (0., .25, .5, 1.):
                for hover, drag in ((False, False), (True, False), (True, True)):
                    sh = T.seek_shapes(w, h, f, BG, T.SEEK_COLORS, hover, drag)
                    cx, cy, r = thumb_center(sh)
                    if not hover:
                        xs.append(cx)
                    self.assertAlmostEqual(cy, h / 2., places=3)
                    self.assertGreaterEqual(r, 9)
                    for s in sh:
                        x1, y1, x2, y2 = (s[1], s[2], s[3], s[4])
                        self.assertGreaterEqual(min(x1, x2), 0, (f, s))
                        self.assertLessEqual(max(x1, x2), w, (f, s))
                        self.assertGreaterEqual(min(y1, y2), 0, (f, s))
                        self.assertLessEqual(max(y1, y2), h, (f, s))
            self.assertEqual(xs, sorted(xs))
            self.assertAlmostEqual(xs[0], 13., places=3)
            self.assertAlmostEqual(xs[-1], w - 13., places=3)

        def test_fill_gradient_goes_from_first_to_second_color(self):
            sh = T.seek_shapes(400, 28, 1., BG, ("#2f8cff", "#ff5fb0"))
            rects = [s for s in sh if s[0] == "rect" and abs(s[2] - (14 - 4)) < 1e-6]
            self.assertGreater(len(rects), 20)
            first, last = rects[0][5], rects[-1][5]
            self.assertTrue(first.startswith("#2") or first.startswith("#3"), first)       # xanh nuoc bien
            self.assertTrue(last.startswith("#f"), last)                                    # hong
            self.assertLess(len(sh), 400)                                                   # nhe: khong ve hang nghin hinh moi lan keo
            empty = T.seek_shapes(400, 28, 0., BG, ("#2f8cff", "#ff5fb0"))
            self.assertEqual([s for s in empty if s[0] == "rect"], [])                      # chua chay: khong co phan mau

        def test_tiny_progress_is_a_single_dot_and_values_are_clamped(self):
            a = T.seek_shapes(400, 28, .01, BG, T.SEEK_COLORS)
            self.assertTrue(any(s[0] == "oval" and abs((s[3] - s[1]) - 8) < 1e-6 for s in a))
            T.seek_shapes(400, 28, -5, BG, T.SEEK_COLORS)
            T.seek_shapes(400, 28, 9, BG, T.SEEK_COLORS)
            T.seek_shapes(5, 28, .5, BG, T.SEEK_COLORS)                                     # be rong qua nho khong gay loi

    class Widget(unittest.TestCase):
        def make(self, **kw):
            class Sized(T.SeekBar):                                        # kich thuoc co dinh (Tk that moi biet be rong that)
                def winfo_width(self):
                    return 413

                def winfo_height(self):
                    return 28
            var = fake_tk.tk.DoubleVar(value=0)
            got = []
            bar = Sized(fake_tk.tk.Frame(), from_=0, to=100, variable=var, command=lambda v: got.append(v), **kw)
            return bar, var, got

        def test_click_and_drag_set_value_and_call_command_only_for_user(self):
            bar, var, got = self.make()
            var.set(40)
            self.assertEqual(got, [])                                      # dat bien bang code: khong goi command (nhu ttk.Scale)
            bar._press(type("E", (), {"x": 13})())
            self.assertAlmostEqual(var.get(), 0., places=6)
            bar._move(type("E", (), {"x": 206.5})())
            self.assertAlmostEqual(var.get(), 50., places=6)
            self.assertEqual([round(float(g)) for g in got], [0, 50])
            bar._move(type("E", (), {"x": 9999})())                        # keo ra ngoai: ket o dau mut
            self.assertAlmostEqual(var.get(), 100., places=6)
            bar._set_state(drag=False)
            n = len(got)
            bar._move(type("E", (), {"x": 100})())                         # tha chuot roi: di chuyen khong con tua
            self.assertEqual(len(got), n)

        def test_configure_and_cget_like_ttk_scale(self):
            bar, var, got = self.make()
            self.assertEqual(float(bar.cget("to")), 100.)
            bar.configure(to=40000.5)
            self.assertEqual(float(bar.cget("to")), 40000.5)
            var.set(20000.25)
            self.assertAlmostEqual(bar._frac(), .5, places=3)
            bar.configure(to=0)                                            # do dai 0: khong chia cho 0
            self.assertEqual(bar._frac(), 0.)
            bar.configure(command=lambda v: got.append("x"))
            bar._press(type("E", (), {"x": 100})())
            self.assertEqual(got[-1], "x")

        def test_default_height_leaves_room_for_the_shadow(self):
            bar, _, _ = self.make()
            self.assertGreaterEqual(bar._h, 28)

        def test_disabled_like_ttk_state(self):
            bar, var, got = self.make()
            self.assertEqual(bar.state(), ())
            self.assertEqual(bar.state(["disabled"]), ("disabled",))
            bar._press(type("E", (), {"x": 100})())
            bar._move(type("E", (), {"x": 200})())
            self.assertEqual((got, var.get()), ([], 0))                    # bi khoa: bam / keo khong lam gi
            bar.state(["!disabled"])
            bar._press(type("E", (), {"x": 100})())
            self.assertEqual(len(got), 1)

    class Scrolls(unittest.TestCase):
        def test_thumb_geometry(self):
            h = 300
            self.assertIsNone(T.scroll_thumb(h, 0, 1))                    # thay het noi dung: khong co nut
            a = T.scroll_thumb(h, 0, .25)
            self.assertAlmostEqual(a[0], T.SCROLL_PAD)                    # o dau: sat mep tren
            self.assertAlmostEqual(a[1] - a[0], .25 * (h - 2 * T.SCROLL_PAD))
            z = T.scroll_thumb(h, .75, 1)
            self.assertAlmostEqual(z[1], h - T.SCROLL_PAD)                # o cuoi: sat mep duoi
            tiny = T.scroll_thumb(h, .5, .5005)                           # noi dung rat dai: nut khong be hon muc toi thieu
            self.assertAlmostEqual(tiny[1] - tiny[0], T.SCROLL_MIN)
            ys = [T.scroll_thumb(h, f * .8, f * .8 + .2)[0] for f in (0, .25, .5, .75, 1)]
            self.assertEqual(ys, sorted(ys))                              # cuon xuong thi nut di xuong
            for f in (0, .3, 1):
                y0, y1 = T.scroll_thumb(h, f * .9, f * .9 + .1)
                self.assertGreaterEqual(y0, T.SCROLL_PAD - 1e-9)
                self.assertLessEqual(y1, h - T.SCROLL_PAD + 1e-9)
            self.assertIsNone(T.scroll_thumb(3, 0, .5))                   # thanh qua thap: khong ve

        def test_dragging_is_the_inverse_of_the_thumb_position(self):
            h = 400
            for lo, hi in ((0, .2), (.3, .5), (.8, 1.0), (.45, .4501)):
                y0, y1 = T.scroll_thumb(h, lo, hi)
                grab = (y1 - y0) / 3
                self.assertAlmostEqual(T.scroll_fraction(h, y0 + grab, grab, lo, hi), lo, places=6)
            self.assertAlmostEqual(T.scroll_fraction(h, -50, 0, 0, .2), 0.)           # keo qua mep: ket o dau / cuoi
            self.assertAlmostEqual(T.scroll_fraction(h, 9999, 0, 0, .2), .8)

        def make(self):
            class Sized(T.RoundScroll):
                def winfo_height(self):
                    return 300

                def winfo_width(self):
                    return 12
            calls = []
            bar = Sized(fake_tk.tk.Frame(), command=lambda *a: calls.append(a))
            return bar, calls

        def ev(self, y):
            return type("E", (), {"x": 5, "y": y})()

        def test_click_trough_pages_and_drag_moves(self):
            bar, calls = self.make()
            bar.set(.2, .4)
            y0, y1 = T.scroll_thumb(300, .2, .4)
            bar._press(self.ev(y0 - 10))
            bar._press(self.ev(y1 + 10))
            self.assertEqual(calls, [("scroll", -1, "pages"), ("scroll", 1, "pages")])
            calls.clear()
            bar._press(self.ev(y0 + 5))                                   # bam vao nut: bat dau keo (chua cuon)
            self.assertEqual(calls, [])
            bar._move(self.ev(y0 + 5 + 29.4))
            self.assertEqual(calls[0][0], "moveto")
            self.assertGreater(calls[0][1], .2)
            bar._state(drag=False)
            n = len(calls)
            bar._move(self.ev(200))
            self.assertEqual(len(calls), n)                               # tha chuot: khong con keo

        def test_nothing_to_scroll_means_clicks_do_nothing(self):
            bar, calls = self.make()
            bar.set(0, 1)
            bar._press(self.ev(100))
            bar._move(self.ev(150))
            self.assertEqual(calls, [])
            self.assertEqual(bar.get(), (0.0, 1.0))

        def test_works_as_yscrollcommand_target_and_configure_command(self):
            bar, calls = self.make()
            bar.set("0.1", "0.3")                                         # Tk gui chuoi
            self.assertEqual(bar.get(), (.1, .3))
            bar.configure(command=lambda *a: calls.append(("new",) + a))
            bar._press(self.ev(290))
            self.assertEqual(calls[-1], ("new", "scroll", 1, "pages"))
            bar._draw()                                                   # ve duoc khi co nut va khi het nut
            bar.set(0, 1)
            bar._draw()


if __name__ == "__main__":
    unittest.main()
