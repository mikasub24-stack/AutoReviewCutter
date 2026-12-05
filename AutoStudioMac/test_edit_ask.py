"""Hop thoai nhap chu / so (edit_ask) va o chon font kieu CapCut (edit_fontpick): phan logic thuan (vi tri, doc so, loc / tim font) — khong can man hinh.
Neu may khong co tkinter (sandbox) thi nap Tk gia de import duoc; tren Windows CI dung tkinter that."""
import os, sys, unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
try:
    import tkinter  # noqa: F401
except ImportError:
    import fake_tk  # noqa: F401
import edit_ask as A
import edit_fontpick as F


class Where(unittest.TestCase):
    def test_dialog_sits_in_the_middle_of_the_app_window(self):
        x, y = A.center_in(600, 200, 100, 50, 1800, 900, 1920, 1080)
        self.assertEqual((x, y), (100 + (1800 - 600) // 2, 50 + (900 - 200) // 2))

    def test_never_leaves_the_app_window_or_the_screen(self):
        for bx, by, bw, bh in ((0, 0, 1920, 1080), (-5, -5, 700, 500), (1200, 600, 720, 480), (300, 300, 640, 300)):
            for dw, dh in ((560, 180), (640, 300), (900, 700)):
                x, y = A.center_in(dw, dh, bx, by, bw, bh, 1920, 1080)
                self.assertGreaterEqual(x, 0)
                self.assertGreaterEqual(y, 0)
                self.assertLessEqual(x + dw, max(1920, dw))
                self.assertLessEqual(y + dh, max(1080, dh))
                if bw >= dw + 16 and bh >= dh + 16 and bx >= 0 and by >= 0:
                    self.assertGreaterEqual(x, bx)
                    self.assertGreaterEqual(y, by)
                    self.assertLessEqual(x + dw, bx + bw)
                    self.assertLessEqual(y + dh, by + bh)

    def test_dialog_bigger_than_the_window_pins_to_its_corner(self):
        self.assertEqual(A.center_in(900, 700, 200, 100, 700, 500, 1920, 1080), (200, 100))


class Numbers(unittest.TestCase):
    def test_comma_and_dot_and_spaces(self):
        self.assertEqual(A.parse_number("0,5"), .5)
        self.assertEqual(A.parse_number(" 1.25 "), 1.25)
        self.assertEqual(A.parse_number("2", 0, 2), 2.)

    def test_rejects_text_and_out_of_range_with_a_message(self):
        for bad, lo, hi in (("abc", None, None), ("", None, None), ("nan", None, None), ("inf", None, None), ("3", 0, 2), ("-1", 0, 2), ("0.05", .1, .95)):
            with self.assertRaises(ValueError) as cm:
                A.parse_number(bad, lo, hi)
            self.assertTrue(str(cm.exception))


class Fonts(unittest.TestCase):
    NAMES = ["Be Vietnam Pro", "Anton", "Oswald", "Oswald Bold", "Montserrat ExtraBold", "Arial", "Segoe UI", "@Yu Gothic", "Việt Hoa"]

    def test_fold_drops_accents_and_case(self):
        self.assertEqual(F.fold("Việt ĐẸP"), "viet dep")

    def test_clean_names_dedup_hide_vertical_fonts_keep_current(self):
        out = F.clean_names(self.NAMES + ["Arial", "Anton"], "Font Rieng")
        self.assertNotIn("@Yu Gothic", out)
        self.assertEqual(out.count("Arial"), 1)
        self.assertEqual(out[-1], "Font Rieng")                          # font dang dung nhung khong co trong may van duoc liet ke
        self.assertEqual(F.clean_names(["A", "A"], "A"), ["A"])

    def test_search_every_word_no_accents_needed(self):
        names = F.clean_names(self.NAMES)
        self.assertEqual(F.filter_names(names, "viet"), ["Be Vietnam Pro", "Việt Hoa"])
        self.assertEqual(F.filter_names(names, "oswald bold"), ["Oswald Bold"])
        self.assertEqual(F.filter_names(names, "  "), names)
        self.assertEqual(F.filter_names(names, "khongco"), [])

    def test_chips_split_bundled_from_system(self):
        names = F.clean_names(self.NAMES)
        bundled = {"Anton": "x", "Oswald": "y"}
        self.assertEqual(F.filter_names(names, "", "bundled", bundled), ["Anton", "Oswald"])
        sys_only = F.filter_names(names, "", "system", bundled)
        self.assertNotIn("Anton", sys_only)
        self.assertIn("Arial", sys_only)
        self.assertEqual(len(F.filter_names(names, "", "all", bundled)), len(names))

    def test_dropdown_opens_under_the_box_or_above_when_no_room(self):
        self.assertEqual(F.drop_position(1700, 200, 180, 26, 300, 360, 1920, 1080), (1620, 228))        # lech phai: lui vao trong man hinh
        x, y = F.drop_position(1700, 900, 180, 26, 300, 360, 1920, 1080)                                  # gan day man hinh: mo len tren
        self.assertEqual((x, y), (1620, 900 - 360 - 2))
        self.assertEqual(F.drop_position(100, 50, 180, 26, 300, 360, 1920, 1080), (100, 78))

    def test_list_scrolls_so_the_current_font_is_visible(self):
        self.assertEqual(F.first_row(5, 3), 0)
        self.assertEqual(F.first_row(100, 0), 0)
        self.assertEqual(F.first_row(100, 50), 50 - F.VISIBLE // 2)
        self.assertEqual(F.first_row(100, 99), 100 - F.VISIBLE)
        self.assertEqual(F.first_row(100, -1), 0)


if __name__ == "__main__":
    unittest.main()
