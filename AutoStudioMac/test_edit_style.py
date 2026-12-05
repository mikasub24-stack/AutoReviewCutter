import unittest
import edit_render, edit_style as S, looks


class EditStyle(unittest.TestCase):
    def test_font_exact_and_loose(self):
        self.assertEqual(S.pick_font("BANGERS"), ("Bangers", True))
        self.assertEqual(S.pick_font("Be Vietnam Pro"), ("Be Vietnam Pro", True))
        self.assertEqual(S.pick_font("Montserrat_Bold"), ("Montserrat Bold", True))
        self.assertEqual(S.pick_font("Montserrat ExtraBold"), ("Montserrat ExtraBold", True))
        self.assertEqual(S.pick_font("", "Anton"), ("Anton", True))      # hien thi khong co thi thu ten thanh vien
        self.assertEqual(S.pick_font("Oswald Light"), ("Oswald", True))

    def test_font_missing_falls_back_and_says_so(self):
        name, ok = S.pick_font("UTM Cafeta")
        self.assertEqual(name, S.DEFAULT_FONT)
        self.assertFalse(ok)
        st, notes = S.from_sub_style(dict(font="UTM_Cafeta", size=5.0, look=looks.default_looks()[0], pos=dict(x=0, y=-.8)), "UTM Cafeta")
        self.assertEqual(st["font"], S.DEFAULT_FONT)
        self.assertTrue(any("UTM Cafeta" in n and "chưa có trong Edit" in n for n in notes))

    def test_default_font_is_not_a_warning(self):
        st, notes = S.from_sub_style(dict(font=None, size=5.0, look=looks.default_looks()[0], pos=dict(x=0, y=-.8)), "Mặc định (phông hệ thống của CapCut)")
        self.assertEqual(st["font"], S.DEFAULT_FONT)
        self.assertFalse(any("chưa có trong Edit" in n for n in notes))

    def test_bundled_font_files_exist_for_the_chosen_font(self):
        st, _ = S.from_sub_style(dict(font="Bangers", size=5.0, look=looks.default_looks()[0], pos=dict(x=0, y=-.8)), "Bangers")
        self.assertEqual(st["font_file"], "@Bangers")
        self.assertTrue(edit_render.resolve_font(st["font_file"]).is_file())

    def test_looks_map_to_expected_edit_looks(self):
        want = {"Trắng viền đen": "Viền đen", "Vàng viền đen": "Vàng nổi", "Trắng nền đen mờ": "Nền tối",
                "Trắng + bóng đổ": "Bóng đổ", "Đỏ viền trắng": "Đỏ · viền trắng"}
        got = {l["name"]: S.nearest_look(l) for l in looks.default_looks()}
        for k, v in want.items():
            self.assertEqual(got[k], v, k)
        for v in got.values():
            self.assertIn(v, edit_render.LOOKS)

    def test_size_and_position(self):
        st, _ = S.from_sub_style(dict(font=None, size=5.0, look=looks.default_looks()[0], pos=dict(x=0., y=-.8)), "")
        self.assertAlmostEqual(st["size"], .048, places=3)
        self.assertAlmostEqual(st["x"], .5)
        self.assertAlmostEqual(st["y"], .9)                              # CapCut y -0.8 = thap (gan day khung)
        st, _ = S.from_sub_style(dict(font=None, size=10.0, look=None, pos=dict(x=-1., y=1.)), "")
        self.assertAlmostEqual(st["size"], .096, places=3)
        self.assertLess(st["x"], .05)
        self.assertLess(st["y"], .05)

    def test_empty_style_gives_old_defaults(self):
        st, _ = S.from_sub_style(None, "")
        self.assertEqual((st["font"], st["look"], st["size"], st["x"], st["y"]), ("Be Vietnam Pro", edit_render.LOOKS[0], .048, .5, .86))

    def test_write_draft_uses_style_and_keeps_default(self):
        import json, tempfile
        import local_align
        info = dict(size=(1080, 1920), dur=10., audio=True, fps=30.)
        cues = [dict(text="xin chao", start=1, end=2, n=1)]
        st, _ = S.from_sub_style(dict(font="Bangers", size=5.0, look=looks.default_looks()[1], pos=dict(x=0, y=-.8)), "Bangers")
        d = tempfile.mkdtemp()
        lay = json.load(open(local_align.write_draft(d, "v.mp4", info, "a.wav", 9., cues, 1., 1., style=st), encoding="utf8"))["layers"][0]
        self.assertEqual((lay["font"], lay["font_file"], lay["look"], lay["y"], lay["cue"]), ("Bangers", "@Bangers", "Vàng nổi", .9, 1))
        lay = json.load(open(local_align.write_draft(d, "v.mp4", info, "a.wav", 9., cues, 1., 1.), encoding="utf8"))["layers"][0]
        self.assertEqual((lay["font"], lay["look"], lay["y"]), ("Be Vietnam Pro", "Viền đen", .86))


if __name__ == "__main__":
    unittest.main()
