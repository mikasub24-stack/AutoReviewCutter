"""Kiểu chữ kiểu CapCut: đậm / nghiêng / gạch chân, IN HOA, giãn chữ, giãn dòng, chữ cong; khung xem phải bằng video xuất."""
import os, shutil, subprocess, tempfile, unittest

from PIL import Image, ImageChops

import edit_render as core
import edit_textdraw

BASE = dict(kind="text", text="Xin chào các bạn", start=0, end=2, x=.5, y=.5, font="Be Vietnam Pro",
            font_file="@Be Vietnam Pro", look=core.LOOKS[0], size=.1)


def events(o):
    return [line for line in core.make_ass([o], 960, 540).splitlines() if line.startswith("Dialogue:")]


class TextStyle(unittest.TestCase):
    def test_case_changes_what_is_drawn_and_exported_but_not_the_stored_text(self):
        o = dict(BASE, text="xin CHÀO bạn", txs=dict(case="upper"))
        self.assertEqual(core.wrapped_text(o, 960, 540), "XIN CHÀO BẠN")
        self.assertEqual(o["text"], "xin CHÀO bạn")
        self.assertEqual(core.wrapped_text(dict(o, txs=dict(case="title")), 960, 540), "Xin Chào Bạn")
        self.assertEqual(core.wrapped_text(dict(o, txs=dict(case="lower")), 960, 540), "xin chào bạn")

    def test_bold_italic_underline_and_spacing_reach_the_export(self):
        line = events(dict(BASE, txs=dict(i=1, u=1, ls=20)))[0]
        for tag in (r"\i1", r"\u1", r"\fsp10.00"):
            self.assertIn(tag, line)
        bold = events(dict(BASE, txs=dict(b=1)))
        self.assertEqual(len(bold), 2)                                   # vien ngoai + than chu to day
        self.assertIn(r"\3c&Hffffff&".lower(), bold[1].lower())
        self.assertEqual(len(events(BASE)), 1)

    def test_line_spacing_adds_a_gap_line_only_between_lines(self):
        two = dict(BASE, text="Một\nHai", txs=dict(lh=60))
        self.assertIn(r"\N{\fs30}\h{\fs54}\N", events(two)[0])
        self.assertNotIn(r"\h", events(dict(BASE, txs=dict(lh=60)))[0])

    def test_curved_text_places_every_letter_on_an_arc(self):
        o = dict(BASE, text="ABC DE", txs=dict(curve=120))
        rows = events(o)
        self.assertEqual(len(rows), 5)                                   # khoang trang khong ve
        layout = core.curve_layout([10.] * 5, 120)
        self.assertAlmostEqual(layout[0][0], -layout[-1][0])
        self.assertGreater(layout[0][1], layout[2][1])                   # cong len: hai dau thap hon giua
        self.assertGreater(layout[0][2], 0)
        self.assertLess(layout[-1][2], 0)
        self.assertLess(core.curve_layout([10.] * 5, -120)[0][1], 0)

    def test_text_without_new_options_is_exported_as_before(self):
        line = events(BASE)[0]
        for tag in (r"\b1", r"\i1", r"\u1", r"\fsp", r"\bord"):
            self.assertNotIn(tag, line)

    @unittest.skipUnless(shutil.which("ffmpeg"), "can ffmpeg")
    def test_preview_text_is_the_same_size_as_the_exported_video(self):
        W, H = 960, 540
        with tempfile.TemporaryDirectory() as d:
            os.makedirs(os.path.join(d, "fonts"))
            shutil.copy(core.resolve_font("@Be Vietnam Pro"), os.path.join(d, "fonts"))
            for extra in (dict(), dict(txs=dict(b=1, i=1, u=1)), dict(text="Một dòng\nHai dòng", txs=dict(lh=60, ls=10)),
                          dict(txs=dict(curve=100, case="upper"))):
                o = dict(BASE, **extra)
                with open(os.path.join(d, "a.ass"), "w", encoding="utf-8") as fh:
                    fh.write(core.make_ass([o], W, H))
                run = subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", "color=black:s=%dx%d:d=1" % (W, H),
                                      "-vf", "ass=a.ass:fontsdir=fonts", "-frames:v", "1", "a.png"], cwd=d, capture_output=True)
                if run.returncode:
                    self.skipTest("ffmpeg khong co bo loc ass")
                out = Image.open(os.path.join(d, "a.png")).convert("L")
                tile = edit_textdraw.render(o, core.wrapped_text(o, W, H), W, H, .5)
                shown = Image.new("RGBA", (W, H), (0, 0, 0, 255))
                shown.alpha_composite(tile, (int(W * .5 - tile.width / 2), int(H * .5 - tile.height / 2)))
                box = lambda im: ImageChops.difference(im, Image.new("L", im.size)).point(lambda v: 255 if v > 90 else 0).getbbox()
                a, b = box(shown.convert("L")), box(out)
                for i in range(4):                                       # mep trai / tren / phai / duoi
                    self.assertLessEqual(abs(a[i] - b[i]), 9, (extra, a, b))


if __name__ == "__main__":
    unittest.main()
