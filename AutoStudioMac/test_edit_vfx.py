"""Hieu ung dong, chuyen canh vao, bo loc mau moi va hieu ung giong (tab Edit): ban xuat ffmpeg giong khung xem, o nhap doc / ghi dung."""
import os, shutil, subprocess, sys, tempfile, unittest
from pathlib import Path

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from PIL import Image
import numpy as np
import edit_vfx as V
import edit_adjust as A
import edit_render as R

FF = shutil.which("ffmpeg")


class Data(unittest.TestCase):
    def test_counts_and_names(self):
        self.assertGreaterEqual(len(V.EFFECTS), 45)
        self.assertGreaterEqual(len(V.TRANS_LEN), 20)
        self.assertGreaterEqual(len(A.FILTERS) - 1, 100)
        self.assertEqual(len(set(V.NAMES)), len(V.NAMES))
        self.assertEqual(len(set(V.TRANS_NAMES)), len(V.TRANS_NAMES))
        self.assertGreaterEqual(len(R.VOICE_CHOICES), 12)
        self.assertGreaterEqual(len(R.VOICE_EFFECT_CHOICES), 20)

    def test_every_effect_and_transition_builds_and_previews(self):
        im = Image.new("RGB", (160, 90), (90, 120, 160))
        d = tempfile.mkdtemp()
        try:
            for k in V.EFFECTS:
                c = dict(vfx=k, vfxa=70)
                self.assertTrue(V.ffmpeg(c, 320, 180, .5, "3", d).startswith(","), k)
                self.assertEqual(V.preview(im, c, .4).size, im.size, k)
            for k in V.TRANS_LEN:
                c = dict(tr=k)
                if k not in V.OLD_TRANS:
                    self.assertTrue(V.trans_ffmpeg(c, 320, 180, 0, "3").startswith(","), k)
                self.assertEqual(V.trans_preview(im, c, .1).size, im.size, k)
        finally:
            shutil.rmtree(d, ignore_errors=True)

    def test_off_and_gap_add_nothing(self):
        self.assertEqual(V.ffmpeg({}, 320, 180), "")
        self.assertEqual(V.ffmpeg(dict(vfx="shake", vfxa=0), 320, 180), "")
        self.assertEqual(V.ffmpeg(dict(vfx="shake", gap=True), 320, 180), "")
        self.assertTrue(A.is_default({}))
        self.assertFalse(A.is_default(dict(vfx="snow")))
        self.assertFalse(A.is_default(dict(tr="zin")))

    def test_fields_round_trip(self):
        c = dict(vfx="rain", vfxa=40, tr="sl", trd=.8)
        f = {k[4:]: v for k, v in A.field_values(c).items()}
        self.assertEqual(f["vfx"], "Mưa")
        self.assertEqual(f["tr"], "Trượt từ trái")
        o = {}
        A.apply_fields(o, f, 5.)
        self.assertEqual((o["vfx"], o["vfxa"], o["tr"], o["trd"]), ("rain", 40., "sl", .8))
        f.update(vfx="Không", tr="Không")
        A.apply_fields(o, f, 5.)
        self.assertFalse(any(k in o for k in ("vfx", "vfxa", "tr", "trd")))
        with self.assertRaises(ValueError):
            A.apply_fields({}, dict(f, trd="9"), 5.)
        old = dict(tr="flash")                                     # chop trang cua Tu dung giu nguyen khi luu lai o nhap
        A.apply_fields(old, {k[4:]: v for k, v in A.field_values(old).items()}, 5.)
        self.assertEqual(old.get("tr"), "flash")
        self.assertNotIn("trd", old)
        A.reset(old)
        self.assertNotIn("tr", old)

    def test_voice_effect_goes_into_the_chain(self):
        self.assertIn("aecho", R.voice_filters(dict(voice_eff="Tiếng vang")))
        self.assertNotIn("aecho", R.voice_filters(dict(voice_eff="lạ")))


class CharAnims(unittest.TestCase):
    def test_letter_and_word_animations_build_per_unit_tags(self):
        o = dict(text="Xin chào", start=0., end=3., look=R.LOOKS[0], anim_in="Đánh máy")
        body = R.char_ass(o, "Xin chào")
        self.assertEqual(body.count(r"\t("), 7)                             # 7 chu cai, khong tinh dau cach
        self.assertIn(" ", body)
        o2 = dict(o, anim_in="Hiện từng từ")
        self.assertEqual(R.char_ass(o2, "Xin chào").count(r"\t("), 2)
        self.assertIsNone(R.char_ass(dict(o, anim_in="Mờ dần"), "Xin chào"))
        a0, _, _ = R.char_state(o, 0.0, 6, 7, "Đánh máy", None, None)
        a1, _, _ = R.char_state(o, 2.5, 6, 7, "Đánh máy", None, None)
        self.assertEqual((a0, a1), (0., 1.))
        for name in R.CHAR_ENTER + R.CHAR_LOOP + R.CHAR_EXIT:
            self.assertIn(name, R.TEXT_ENTER + R.TEXT_LOOP + R.TEXT_EXIT)
        x0, x1 = R.marquee_x(dict(text="Chạy"), 1920, 80, "Chạy ngang sang trái")
        self.assertGreater(x0, 1920)
        self.assertLess(x1, 0)
        ass = R.make_ass([dict(kind="text", text="Chạy ngang", start=0., end=4., x=.5, y=.5, size=.05, font="Arial", look=R.LOOKS[0], anim_loop="Chạy ngang sang trái")], 1920, 1080)
        self.assertIn(r"\move(", ass)


class RomanWords(unittest.TestCase):
    def test_capcut_text_avoids_roman_numerals(self):
        import engine
        self.assertEqual(engine.speakable("Vi khuẩn và xi măng"), "Vy khuẩn và si măng")
        self.assertEqual(engine.speakable("li ti, di chuyển"), "ly ti, dy chuyển")
        self.assertEqual(engine.speakable("Thế chiến II, chương VI và XI"), "Thế chiến II, chương VI và XI")
        self.assertEqual(engine.speakable("vision vix vì"), "vision vix vì")


@unittest.skipUnless(FF, "can ffmpeg tren PATH")
class Render(unittest.TestCase):
    """Xuat that qua edit_render: tung hieu ung / chuyen canh ra file giong khung xem."""

    @classmethod
    def setUpClass(cls):
        cls.d = Path(tempfile.mkdtemp(prefix="vfx-"))
        R.SIZES["320 × 180"] = (320, 180)
        im = Image.new("RGB", (320, 180))
        px = im.load()
        for x in range(320):
            for y in range(180):
                px[x, y] = (x * 255 // 319, y * 255 // 179, 140)
        cls.src = cls.d / "src.png"
        im.save(cls.src)
        cls.base = {}

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.d, ignore_errors=True)
        R.SIZES.pop("320 × 180", None)

    def render(self, name, **kw):
        c = dict(path=str(self.src), **{"in": 0., "out": 2.}, max=2., audio=False, **kw)
        p = dict(clips=[c], audio=[], size="320 × 180", fps=25, source_gain=0, layers=[])
        out = self.d / (name + ".mp4")
        R.render(FF, p, out, auto=False)
        return out

    def frame(self, video, at):
        png = self.d / ("f%d.png" % abs(hash((str(video), at))))
        subprocess.run([FF, "-y", "-loglevel", "error", "-ss", "%.3f" % at, "-i", str(video), "-frames:v", "1", str(png)], check=True)
        return Image.open(png).convert("RGB")

    def plain(self, at):
        if at not in self.base:
            self.base[at] = self.frame(self.render("plain"), at)
        return self.base[at]

    def close(self, got, want, what):
        diff = np.abs(np.asarray(got, np.float32) - np.asarray(want, np.float32)).mean()
        self.assertLess(diff, 9, (what, diff))

    def test_effects_match_the_preview(self):
        at = .64
        for k in ("mirl", "sp4", "duo2", "rgb", "lbox", "shake", "pulse", "strobe", "huec", "snow", "rain", "hearts", "glitch", "sway"):
            out = self.frame(self.render("e_" + k, vfx=k, vfxa=70), at)
            self.close(out, V.preview(self.plain(at), dict(vfx=k, vfxa=70), at), k)

    def test_transitions_match_the_preview(self):
        at = .16
        for k in ("zin", "zout", "sl", "wu", "spin", "blr", "fade", "strb"):
            out = self.frame(self.render("t_" + k, tr=k), at)
            self.close(out, V.trans_preview(self.plain(at), dict(tr=k), at), k)

    def test_new_filters_match_the_preview(self):
        for name in ("Xanh cam", "Cyberpunk", "Noir", "Polaroid"):
            out = self.frame(self.render("flt%d" % abs(hash(name)), flt=name), .5)
            self.close(out, A.preview(Image.open(self.src).convert("RGB"), dict(flt=name)), name)


if __name__ == "__main__":
    unittest.main()
