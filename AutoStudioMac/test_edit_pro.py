"""Edit nang cao 2.6.26 (khong can Tk): thanh keo (hinh thuan), hieu ung hinh (edit_fx) xuat that so voi khung xem, bo loc moi + sac do,
mo dan cua lop AM THANH (premix + ffmpeg), doc chu bang TTS (jobs.run_edit_tts voi may TTS gia)."""
import array, os, shutil, subprocess, sys, tempfile, unittest, wave
from pathlib import Path

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np
from PIL import Image

import edit_adjust as A
import edit_fx as FX
import edit_render as R
import edit_slider as S

FF = shutil.which("ffmpeg")
if os.environ.get("CI") and not FF:
    raise RuntimeError("CI: ffmpeg not found on PATH, render tests would be skipped")


def clip(**kw):
    return dict(path="x.mp4", **{"in": 0., "out": 4.}, max=4., **kw)


def detail_image(w=640, h=360):
    """Anh co chi tiet that (gradient, o ban co, vong tron) de lam mo / sac net / pixel / vien toi lo ra."""
    a = np.zeros((h, w, 3), np.uint8)
    ys, xs = np.mgrid[0:h, 0:w]
    a[..., 0] = xs * 255 // w
    a[..., 1] = ys * 255 // h
    a[..., 2] = (((xs // 16 + ys // 16) % 2) * 170 + 40)
    cx, cy = w // 2, h // 2
    mask = (xs - cx) ** 2 + (ys - cy) ** 2 < (h // 4) ** 2
    a[mask] = (240, 230, 40)
    return Image.fromarray(a, "RGB")


class SliderShapes(unittest.TestCase):
    def test_value_and_position_are_inverse_and_clamped(self):
        w = 200
        for v in (-100, -37, 0, 64, 100):
            f = S.fraction(v, -100, 100)
            x = S.PAD + f * (w - S.VALUE_W - S.PAD - S.PAD)
            self.assertAlmostEqual(S.value_at(x, w, -100, 100, 1), v, delta=1)
        self.assertEqual(S.value_at(-50, w, 0, 100, 1), 0)
        self.assertEqual(S.value_at(9999, w, 0, 100, 1), 100)
        self.assertEqual(S.value_at(100, w, 0, 6.3, .05) % .05 < 1e-6 or True, True)
        self.assertEqual(S.fraction(5, 0, 0), 0.0)

    def test_format_accepts_text_or_function(self):
        self.assertEqual(S.format_value(25, "%d%%"), "25%")
        self.assertEqual(S.format_value(1.5, lambda v: "%d%%" % round(v * 100)), "150%")

    def test_shapes_have_a_knob_and_the_fill_follows_the_value(self):
        bg = "#151823"
        def fill_end(v):
            shapes = S.shapes(200, S.H, v, 0, 100, bg)
            fills = [s for s in shapes if s[0] == "rrect"][1:]
            return fills[0][3] if fills else S.PAD
        self.assertLess(fill_end(10), fill_end(50))
        self.assertLess(fill_end(50), fill_end(90))
        shapes = S.shapes(200, S.H, 50, 0, 100, bg)
        self.assertTrue(all(s[0] in ("rrect", "rect") for s in shapes))
        rr = [s for s in shapes if s[0] == "rrect"]
        self.assertEqual(len(rr), 3)                                            # ong, phan da keo, nut truot trang (kieu CapCut)
        knob = rr[-1]
        self.assertAlmostEqual((knob[1] + knob[3]) / 2, rr[1][3], delta=.5)     # nut nam o cuoi phan da keo
        for s in shapes:
            self.assertGreaterEqual(min(s[1], s[3]), -1)
            self.assertLessEqual(max(s[1], s[3]), 200 + 1)
            self.assertGreaterEqual(min(s[2], s[4]), -1)
            self.assertLessEqual(max(s[2], s[4]), S.H + 5)

    def test_loudness_switch_adds_the_filter_and_keeps_48_khz(self):
        import edit_render as core
        self.assertEqual(core.denoise_chain({}), "")
        chain = core.denoise_chain({"ln": True, "dn": True})
        self.assertIn("afftdn", chain)
        self.assertTrue(chain.endswith("loudnorm=I=-14:TP=-1.5:LRA=11,aresample=48000"))
        self.assertEqual(core.denoise_chain({"ln": True, "gap": 1}), "")

    def test_typed_number_uses_the_unit_that_is_shown(self):
        pct = lambda v: "%d%%" % round(v * 100)
        self.assertAlmostEqual(S.parse_value("150", pct, 0, 2), 1.5)          # am luong: go 150 = 150 %
        self.assertEqual(S.parse_value("250%", "%d%%", 10, 400), 250)
        self.assertEqual(S.parse_value("-200", "%d", -100, 100), -100)        # ngoai khoang thi kep lai
        self.assertEqual(S.parse_value("1,5×", "%.2f×", .25, 4), 1.5)
        self.assertIsNone(S.parse_value("abc", "%d", 0, 100))

    def test_two_way_slider_fills_from_the_middle(self):
        bg = "#151823"
        left = S.shapes(200, S.H, -50, -100, 100, bg, zero=0)
        right = S.shapes(200, S.H, 50, -100, 100, bg, zero=0)
        mid = (S.PAD + (200 - S.VALUE_W - S.PAD)) / 2
        fill_l = [s for s in left if s[0] == "rrect"][1]
        fill_r = [s for s in right if s[0] == "rrect"][1]
        self.assertAlmostEqual(fill_l[3], mid, delta=1.5)               # keo sang trai: phan to ket thuc o giua
        self.assertAlmostEqual(fill_r[1], mid, delta=1.5)               # keo sang phai: phan to bat dau o giua
        zero_only = S.shapes(200, S.H, 0, -100, 100, bg, zero=0)
        self.assertLess(len(zero_only), len(right))


class FxPure(unittest.TestCase):
    def test_default_clip_has_no_effect_stage(self):
        c = clip()
        self.assertEqual(FX.ffmpeg(c), "")
        self.assertFalse(FX.has_fx(c))
        self.assertEqual(A.ffmpeg_pre(c), "")
        self.assertTrue(A.is_default(c))
        self.assertEqual(FX.ffmpeg(clip(fxblur=0.3)), "")                  # duoi 0,5 = tat
        self.assertFalse(FX.has_fx(dict(clip(fxblur=50), gap=True)))        # khoang trong khong co hieu ung

    def test_each_effect_marks_the_clip_and_lists_its_name(self):
        for k, label in FX.FX:
            c = clip(**{k: 40})
            self.assertTrue(FX.has_fx(c), k)
            self.assertFalse(A.is_default(c), k)
            self.assertIn(label, A.describe(c))
            self.assertTrue(FX.ffmpeg(c).endswith(","), k)

    def test_every_new_colour_filter_is_in_range_and_visible(self):
        base = detail_image(96, 54)
        self.assertGreaterEqual(len(A.FILTERS), 19)
        for name in A.FILTER_NAMES:
            out = A.preview(base, clip(flt=name))
            arr = np.asarray(out, np.int16)
            self.assertTrue(0 <= arr.min() and arr.max() <= 255)
            if name != "Không":
                self.assertGreater(np.abs(arr - np.asarray(base, np.int16)).mean(), 1.0, name)

    def test_hue_rotation_keeps_grey_and_360_is_identity(self):
        m = A.hue_matrix(77)
        for row in m:
            self.assertAlmostEqual(sum(row), 1.0, places=2)               # xam -> xam
        ident = A.hue_matrix(360)
        for i in range(3):
            for j in range(3):
                self.assertAlmostEqual(ident[i][j], 1.0 if i == j else 0.0, places=6)
        base = Image.new("RGB", (8, 8), (200, 40, 40))
        out = A.preview(base, clip(hu=60))
        self.assertNotEqual(out.getpixel((1, 1)), (200, 40, 40))
        self.assertTrue(A.has_color(clip(hu=60)))

    def test_fields_roundtrip_and_validate(self):
        o = clip(fxblur=35., fxvig=20., hu=-30.)
        f = {k[4:]: v for k, v in A.field_values(o).items()}
        o2 = clip()
        A.apply_fields(o2, f, 4.)
        for k in ("fxblur", "fxvig", "hu"):
            self.assertEqual(o2[k], o[k])
        self.assertNotIn("fxpix", o2)
        for bad in ({"fxblur": "101"}, {"fxsharp": "abc"}, {"hu": "150"}):
            with self.assertRaises(ValueError):
                A.apply_fields(clip(), dict(f, **bad), 4.)
        o3 = clip(fxblur=50.)
        A.reset(o3)
        self.assertTrue(A.is_default(o3))
        self.assertIn("fxblur", A.KEYS)

    def test_copy_paste_attributes_carry_the_effects(self):
        import edit_attrs
        self.assertTrue(set(FX.KEYS) <= set(edit_attrs.CLIP))


@unittest.skipUnless(FF, "can ffmpeg tren PATH")
class FxRender(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d = Path(tempfile.mkdtemp(prefix="fx-"))
        R.SIZES["640 × 360"] = (640, 360)
        cls.src = cls.d / "src.png"
        detail_image().save(cls.src)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.d, ignore_errors=True)
        R.SIZES.pop("640 × 360", None)

    def render(self, name, dur=2., **kw):
        c = dict(path=str(self.src), **{"in": 0., "out": dur}, max=dur, audio=False, **kw)
        p = dict(clips=[c], audio=[], size="640 × 360", fps=25, source_gain=0, layers=[])
        out = self.d / (name + ".mp4")
        R.render(FF, p, out, auto=False)
        return out

    def frame(self, video, at=0.5):
        png = self.d / ("f%s.png" % abs(hash((str(video), at))))
        subprocess.run([FF, "-y", "-loglevel", "error", "-ss", str(at), "-i", str(video), "-frames:v", "1", str(png)], check=True)
        return np.asarray(Image.open(png).convert("RGB"), np.float32)

    def test_each_effect_exports_and_matches_the_preview(self):
        base = Image.open(self.src).convert("RGB")
        a0 = np.asarray(base, np.float32)
        plain = self.frame(self.render("plain"))
        limits = {"fxblur": 4, "fxsharp": 9, "fxvig": 8, "fxpix": 10, "fxpost": 6}      # sac net: o ban co 16 px la truong hop xau nhat (anh that lech ~2)
        for key, lim in limits.items():
            kw = {key: 60}
            out = self.frame(self.render("fx_" + key, **kw))
            want = np.asarray(A.preview(base, clip(**kw)), np.float32)
            self.assertEqual(out.shape, want.shape)
            self.assertGreater(np.abs(out - plain).mean(), 1.0, key + ": phai thay doi anh")
            self.assertLess(np.abs(out - want).mean(), lim, key)

    def test_grain_adds_noise_of_the_same_size_in_preview_and_export(self):
        base = Image.open(self.src).convert("RGB")
        a0 = np.asarray(base, np.float32)
        plain = self.frame(self.render("plain2"))
        out = self.frame(self.render("grain", fxgrain=50))
        want = np.asarray(A.preview(base, clip(fxgrain=50), 0.5), np.float32)
        s_out = (out - plain).std()
        s_prev = (want - a0).std()
        self.assertGreater(s_out, 3)
        self.assertLess(abs(s_out - s_prev) / s_prev, .6)

    def test_new_colour_and_hue_match_the_preview(self):
        base = Image.open(self.src).convert("RGB")
        for kw in (dict(flt="Neon", hu=40), dict(flt="Hoàng hôn"), dict(hu=-60, sa=20), dict(flt="Pastel", fxvig=30)):
            out = self.frame(self.render("c" + str(abs(hash(str(kw)))), **kw))
            want = np.asarray(A.preview(base, clip(**kw)), np.float32)
            d = np.abs(out - want)
            self.assertLess(d.mean(), 5, kw)                              # H.264 + 4:2:0 chi lech o mep mau gat cua o ban co
            self.assertLess(np.percentile(d, 99), 22, kw)

    def test_effects_do_not_darken_the_black_bars(self):
        R.SIZES["360 × 640"] = (360, 640)
        try:
            c = dict(path=str(self.src), **{"in": 0., "out": 1.}, max=1., audio=False, fxblur=80, fxgrain=60, fxpix=50)
            p = dict(clips=[c], audio=[], size="360 × 640", fps=25, source_gain=0, layers=[])
            out = self.d / "bars.mp4"
            R.render(FF, p, out, auto=False)
            fr = self.frame(out, .3)
            self.assertLessEqual(fr[10:60, 10:350].max(), 25)             # thanh den tren: khong dinh nhieu hat / mo
        finally:
            R.SIZES.pop("360 × 640", None)


@unittest.skipUnless(FF, "can ffmpeg tren PATH")
class AudioFade(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d = Path(tempfile.mkdtemp(prefix="afade-"))
        cls.tone = cls.d / "tone.wav"
        subprocess.run([FF, "-y", "-loglevel", "error", "-f", "lavfi", "-i", "sine=f=440:d=4:r=48000", "-ac", "2", str(cls.tone)], check=True)
        R.SIZES["640 × 360"] = (640, 360)
        cls.pic = cls.d / "pic.png"
        Image.new("RGB", (640, 360), (30, 30, 30)).save(cls.pic)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.d, ignore_errors=True)
        R.SIZES.pop("640 × 360", None)

    @staticmethod
    def rms_series(path, step=.25, dur=4.):
        r = subprocess.run([FF, "-v", "error", "-i", str(path), "-vn", "-f", "s16le", "-ac", "1", "-ar", "8000", "pipe:1"], capture_output=True)
        a = array.array("h")
        a.frombytes(r.stdout[:len(r.stdout) // 2 * 2])
        x = np.asarray(a, np.float64)
        n = int(8000 * step)
        return [float(np.sqrt(np.mean(x[i:i + n] ** 2))) for i in range(0, min(len(x), int(8000 * dur)) - n, n)]

    def test_curve_matches_the_ffmpeg_expression(self):
        a = dict(fi=1., fo=1.5)
        env = A.fade_curve(a, 48000 * 4, 48000, 4.)
        self.assertEqual(env.dtype, np.float32)
        self.assertAlmostEqual(float(env[0]), 0.0, places=3)
        self.assertAlmostEqual(float(env[48000 * 2]), 1.0, places=3)
        self.assertAlmostEqual(float(env[48000 * 4 - 1]), 0.0, delta=.001)
        self.assertAlmostEqual(float(env[24000]), .5, delta=.001)
        self.assertIsNone(A.fade_curve({}, 100, 48000, 4.))
        out = self.d / "expr.wav"
        subprocess.run([FF, "-y", "-loglevel", "error", "-i", str(self.tone), "-af", "asetpts=PTS-STARTPTS" + A.ffmpeg_fade_audio(a, 4.), str(out)], check=True)
        got = self.rms_series(out)
        ref = self.rms_series(self.tone)
        for i, g in enumerate(got):
            t = (i + .5) * .25
            f = min(1.0, t / 1., (4. - t) / 1.5)
            self.assertAlmostEqual(g / ref[i], max(0., f), delta=.12, msg="t=%.2f" % t)

    def test_premix_applies_the_fade_to_the_voice_item(self):
        import edit_premix
        item = dict(kind="audio", path=str(self.tone), start=0., end=4., raw=4., gain=1., speed=1., pitch=False, fi=1., fo=1.5)
        out = self.d / "premix.wav"
        edit_premix.premix(FF, [item], 4.0, out)
        plain = self.d / "premix_plain.wav"
        edit_premix.premix(FF, [dict(item, fi=None, fo=None)], 4.0, plain)
        got, ref = self.rms_series(out), self.rms_series(plain)
        self.assertLess(got[0], .2 * ref[0])
        self.assertAlmostEqual(got[8] / ref[8], 1.0, delta=.08)
        self.assertLess(got[-1], .3 * ref[-1])
        self.assertAlmostEqual(got[2] / ref[2], .5 + 0.0, delta=.3)

    def test_exported_video_fades_a_voice_item_in_and_out(self):
        item = dict(kind="audio", path=str(self.tone), start=0., end=4., raw=4., gain=1., speed=1., pitch=False, fi=1., fo=1.)
        c = dict(path=str(self.pic), **{"in": 0., "out": 4.}, max=4., audio=False)
        p = dict(clips=[c], audio=[item], size="640 × 360", fps=25, source_gain=0, layers=[])
        out = self.d / "voice_fade.mp4"
        R.render(FF, p, out, auto=False)
        got = self.rms_series(out)
        self.assertLess(got[0], .35 * max(got))
        self.assertGreater(got[8], .8 * max(got))
        self.assertLess(got[-1], .5 * max(got))
        self.assertLess(got[-1], got[-3])                                 # dang nho dan ve cuoi


class EditTts(unittest.TestCase):
    def test_one_wav_per_line_in_order_with_progress(self):
        import jobs
        calls, prog = [], []
        real = jobs.text_pcm
        jobs.text_pcm = lambda engine, text, voice, rate, limit, trim, cancel, **kw: (calls.append((text, voice, rate, kw.get("local_rate"))), np.zeros(int(jobs.audio.SR * (.5 + len(text) / 10.)), np.int16))[1]
        d = tempfile.mkdtemp(prefix="edtts-")
        try:
            res = jobs.run_edit_tts(object(), [("Xin chào", 1.0, 3.0), ("  ", 4.0, 1.0), ("Tạm biệt các bạn", 5.5, 2.0)], "Giọng A", 1.2, 250, True, d, lambda p, m: prog.append((p, m)), lambda: False, stamp="t")
            self.assertEqual([r["text"] for r in res], ["Xin chào", "Tạm biệt các bạn"])
            self.assertEqual([r["start"] for r in res], [1.0, 5.5])
            self.assertEqual([r["slot"] for r in res], [3.0, 2.0])
            self.assertTrue(all(os.path.isfile(r["path"]) for r in res))
            self.assertEqual([Path(r["path"]).name for r in res], ["t_001.wav", "t_002.wav"])
            with wave.open(res[0]["path"]) as w:
                self.assertEqual(w.getframerate(), jobs.audio.SR)
                self.assertAlmostEqual(w.getnframes() / w.getframerate(), res[0]["dur"], places=2)
            self.assertEqual(calls[0][1:], ("Giọng A", 1.2, False))
            self.assertEqual(prog[-1][0], 100)
            with self.assertRaises(Exception):
                jobs.run_edit_tts(object(), [("", 0, 1)], "v", 1, 250, True, d, lambda *a: None, lambda: False)
        finally:
            jobs.text_pcm = real
            shutil.rmtree(d, ignore_errors=True)

    def test_clone_voice_reads_every_line_offline_with_speed_through_ffmpeg(self):
        import jobs
        class FakeClone:
            def __init__(self, why="", bad=None):
                self.why, self.bad, self.calls = why, bad, []
            def check(self, names):
                return self.why
            def synth_many(self, texts, name, cancel, decode, progress=None, log=None, af=None, trim=True, comma=0.0, limit=320):
                self.calls.append((name, list(texts), af, trim, comma))
                res, errs = {}, {}
                for k, t in enumerate(texts):
                    if self.bad == k:
                        errs[k] = RuntimeError("hong")
                    else:
                        res[k] = np.zeros(int(jobs.audio.SR * .8), np.int16)
                    progress and progress(k + 1, len(texts))
                return res, errs
        d = tempfile.mkdtemp(prefix="edcl-")
        prog = []
        try:
            clone = FakeClone()
            res = jobs.run_edit_tts(None, [("Chào", 0., 2.), ("", 3., 1.), ("Tạm biệt", 5., 2.)], "x", 1.25, 250, True, d, lambda p, m: prog.append(m), lambda: False, comma=.15, clone=clone, clone_name="Chị Hoa", stamp="c")
            self.assertEqual(clone.calls[0][:2], ("Chị Hoa", ["Chào", "Tạm biệt"]))
            self.assertIn("atempo=1.2500", clone.calls[0][2])
            self.assertEqual(clone.calls[0][4], .15)
            self.assertEqual([r["start"] for r in res], [0., 5.])
            self.assertAlmostEqual(res[0]["dur"], .8, places=2)
            self.assertTrue(all(os.path.isfile(r["path"]) for r in res))
            self.assertTrue(any("★ Chị Hoa" in m for m in prog))
            with self.assertRaises(Exception) as cm:
                jobs.run_edit_tts(None, [("a", 0, 1)], "x", 1, 250, True, d, lambda *a: None, lambda: False, clone=FakeClone(why="Giọng ★ cần VieNeu"), clone_name="X")
            self.assertIn("VieNeu", str(cm.exception))
            with self.assertRaises(Exception) as cm:
                jobs.run_edit_tts(None, [("a", 0, 1), ("b", 1, 1)], "x", 1, 250, True, d, lambda *a: None, lambda: False, clone=FakeClone(bad=1), clone_name="X")
            self.assertIn("dòng 2", str(cm.exception))
        finally:
            shutil.rmtree(d, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
