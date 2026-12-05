# -*- coding: utf-8 -*-
import unittest

import edit_render as R


def text(a, b, **k):
    return dict(kind="text", text="x", start=a, end=b, x=R.SUB_X, y=R.SUB_Y, **k)


def blur(a, b, x, y):
    return dict(kind="blur", start=a, end=b, x=x, y=y, w=.6, h=.1, strength=16)


class PlaceOnBlur(unittest.TestCase):
    def test_no_blur_changes_nothing(self):
        t = text(0, 2)
        self.assertEqual(R.place_on_blur([t]), 0)
        self.assertEqual((t["x"], t["y"]), (R.SUB_X, R.SUB_Y))

    def test_text_goes_to_overlapping_blur(self):
        a, b = blur(0, 5, .3, .7), blur(5, 10, .6, .9)
        t1, t2 = text(1, 3), text(6, 8)
        self.assertEqual(R.place_on_blur([a, b, t1, t2]), 2)
        self.assertEqual((t1["x"], t1["y"]), (.3, .7))
        self.assertEqual((t2["x"], t2["y"]), (.6, .9))

    def test_most_overlap_wins_and_nearest_when_none(self):
        a, b = blur(0, 4, .2, .2), blur(4, 20, .8, .8)
        t = text(3, 9)                     # 1 s on a, 5 s on b
        t_far = text(30, 31)               # no overlap: nearest in time is b
        R.place_on_blur([a, b, t, t_far])
        self.assertEqual((t["x"], t["y"]), (.8, .8))
        self.assertEqual((t_far["x"], t_far["y"]), (.8, .8))

    def test_default_targets_prefer_marked_subtitles(self):
        a = blur(0, 10, .4, .8)
        sub, other = text(1, 2, sub=True), text(1, 2)
        other["x"], other["y"] = .1, .1
        self.assertEqual(R.place_on_blur([a, sub, other]), 1)
        self.assertEqual((sub["x"], sub["y"]), (.4, .8))
        self.assertEqual((other["x"], other["y"]), (.1, .1))
        # khong lop nao danh dau -> tat ca lop chu
        o2 = text(1, 2)
        self.assertEqual(R.place_on_blur([a, o2]), 1)
        self.assertEqual((o2["x"], o2["y"]), (.4, .8))

    def test_explicit_targets_only(self):
        a = blur(0, 10, .4, .8)
        t1, t2 = text(1, 2), text(3, 4)
        self.assertEqual(R.place_on_blur([a, t1, t2], [t2]), 1)
        self.assertEqual((t1["x"], t1["y"]), (R.SUB_X, R.SUB_Y))
        self.assertEqual((t2["x"], t2["y"]), (.4, .8))

class ShareSubStyle(unittest.TestCase):
    def layers(self):
        a = text(0, 1, sub=True, font="Be Vietnam Pro", font_file="@Be Vietnam Pro")
        b = text(1, 2, sub=True, font="Be Vietnam Pro", font_file="@Be Vietnam Pro", anim_in="Bật nảy")
        manual = text(2, 3, font="Bangers", font_file="@Bangers")
        return a, b, manual, [a, b, manual, blur(0, 3, .5, .86)]

    def test_font_and_effects_copy_to_other_subtitles_only(self):
        a, b, manual, layers = self.layers()
        a["font"], a["font_file"], a["anim_loop"] = "Anton", "@Anton", "Nhịp đập"
        n = R.share_sub_style(layers, a, ["font", "font_file", "anim_loop"])
        self.assertEqual(n, 1)
        self.assertEqual((b["font"], b["font_file"], b["anim_loop"]), ("Anton", "@Anton", "Nhịp đập"))
        self.assertEqual(b["anim_in"], "Bật nảy")          # khoa khong doi thi giu nguyen
        self.assertEqual((manual["font"], "anim_loop" in manual), ("Bangers", False))

    def test_removing_an_effect_removes_it_everywhere(self):
        a, b, manual, layers = self.layers()
        a["anim_in"] = "Bật nảy"
        a.pop("anim_in")
        R.share_sub_style(layers, a, ["anim_in"])
        self.assertNotIn("anim_in", b)

    def test_manual_text_edits_stay_individual(self):
        a, b, manual, layers = self.layers()
        manual["font"] = "Lato"
        self.assertEqual(R.share_sub_style(layers, manual, ["font"]), 0)
        self.assertEqual(a["font"], "Be Vietnam Pro")

    def test_unrelated_keys_are_not_shared(self):
        a, b, manual, layers = self.layers()
        a["size"] = .09
        self.assertEqual(R.share_sub_style(layers, a, ["size"]), 0)
        self.assertNotIn("size", b)



if __name__ == "__main__":
    unittest.main()
