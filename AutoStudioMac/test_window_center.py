# -*- coding: utf-8 -*-
"""Cua so chinh mo o GIUA vung lam viec (tru thanh tac vu), khong tran khoi man hinh (loi: Windows xep cua so lech xuong duoi khi chi dat kich thuoc)."""
import os, sys, unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import osx


class Fit(unittest.TestCase):
    def test_centered_on_full_hd_with_taskbar(self):
        area = (0, 0, 1920, 1032)                                    # 1080 - thanh tac vu 48
        w, h, x, y = osx.fit_window(1330, 942, area)
        self.assertEqual((w, h), (1330, 942))
        self.assertEqual(x, (1920 - 1330) // 2)
        self.assertGreaterEqual(y, 0)
        self.assertLessEqual(y + h + osx.TITLE_H, 1032)              # day cua so (ca thanh tieu de) khong tran xuong thanh tac vu
        self.assertAlmostEqual(y, (1032 - h - osx.TITLE_H) // 2, delta=1)

    def test_shrinks_to_fit_small_screens(self):
        w, h, x, y = osx.fit_window(1330, 960, (0, 0, 1280, 680))
        self.assertEqual(w, 1280)
        self.assertEqual(h, 680 - osx.TITLE_H)
        self.assertEqual((x, y), (0, 0))

    def test_work_area_offset_taskbar_on_top_or_left(self):
        w, h, x, y = osx.fit_window(1000, 600, (80, 40, 1840, 1040))     # thanh tac vu doc ben trai + thanh tren
        self.assertEqual(x, 80 + (1840 - 1000) // 2)
        self.assertGreaterEqual(y, 40)
        self.assertLessEqual(y + h + osx.TITLE_H, 40 + 1040)

    def test_second_monitor_origin_is_respected(self):
        w, h, x, y = osx.fit_window(1330, 900, (-1920, 0, 1920, 1032))
        self.assertGreaterEqual(x, -1920)
        self.assertLessEqual(x + w, 0)


class WorkArea(unittest.TestCase):
    def test_uses_the_query_result(self):
        self.assertEqual(osx.work_area(1920, 1080, query=lambda: (0, 0, 1920, 1032)), (0, 0, 1920, 1032))
        self.assertEqual(osx.work_area(1920, 1080, query=lambda: (0, 40, 1920, 1080)), (0, 40, 1920, 1040))

    def test_falls_back_to_the_whole_screen_when_the_system_gives_nonsense(self):
        self.assertEqual(osx.work_area(1920, 1080, query=lambda: (0, 0, 10, 10)), (0, 0, 1920, 1080))

        def boom():
            raise OSError("khong hoi duoc")
        self.assertEqual(osx.work_area(1366, 768, query=boom), (0, 0, 1366, 768))

    def test_app_places_the_window_with_it(self):
        src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "app.py"), encoding="utf8").read()
        self.assertIn("osx.fit_window(_w, _h, osx.work_area(_sw, self.winfo_screenheight()))", src)
        self.assertIn('self.geometry("%dx%d+%d+%d" % (_w, _h, _x, _y))', src)


if __name__ == "__main__":
    unittest.main()
