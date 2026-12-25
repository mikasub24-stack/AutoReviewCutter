"""Tab Edit: chinh mau, bo loc, mo dan vao / ra va xoay clip hang Video (edit_adjust.py).
Phan 1: cong thuc thuan. Phan 2: xuat THAT bang ffmpeg, so voi khung xem (cung cong thuc). Phan 3: giao dien chay voi Tk gia (fake_tk) trong tien trinh con."""
import os, re, shutil, subprocess, sys, tempfile, unittest
from pathlib import Path

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
CHILD = os.environ.get("AUTOSTUDIO_FAKE_TK") == "1"
FF = shutil.which("ffmpeg")
if os.environ.get("AUTOSTUDIO_REQUIRE_FFMPEG") and not FF:
    raise RuntimeError("CI: ffmpeg not found on PATH, render tests would be skipped")

if CHILD:
    import fake_tk  # noqa: F401  (phai nap truoc edit_tab)
    from unittest import mock
    import edit_tab
    edit_tab.ImageTk = mock.MagicMock()
import edit_adjust as A
import edit_render as R
from PIL import Image


def clip(**kw):
    return dict(path="/x/a.mp4", **{"in": 0., "out": 4.}, max=10., audio=False, **kw)


class Pure(unittest.TestCase):
    def test_default_clip_changes_nothing(self):
        c = clip()
        self.assertTrue(A.is_default(c))
        self.assertEqual((A.ffmpeg_pre(c), A.ffmpeg_fade_video(c, 4.), A.ffmpeg_fade_audio(c, 4.), A.describe(c)), ("", "", "", ""))
        im = Image.new("RGB", (8, 8), (10, 20, 30))
        self.assertIs(A.preview(im, c, 1., 4.), im)
        self.assertTrue(A.is_default(clip(br=0.2, ct=-0.4, fi=0.01, turn=45, flt="khong co")))   # tre qua nho / gia tri la: coi nhu khong co
        self.assertTrue(A.is_default(dict(clip(br=50, fi=1, turn=90), gap=True)))                  # khoang trong khong chinh

    def test_every_filter_and_extreme_slider_stays_inside_what_ffmpeg_accepts(self):
        for name in A.FILTER_NAMES:
            for sa in (-100, 0, 100):
                for ct in (-100, 100):
                    m, c, k = A.color_params(clip(flt=name, sa=sa, ct=ct, br=100, wm=100))
                    self.assertTrue(all(-2 <= v <= 2 for row in m for v in row), (name, sa, ct, m))
                    self.assertTrue(0.2 < c < 2.5, (name, c))
        self.assertIn("format=rgb24,colorchannelmixer=", A.ffmpeg_color(clip(br=10)))

    def test_black_and_white_removes_colour_and_sepia_tints(self):
        gray = A.preview(Image.new("RGB", (4, 4), (200, 40, 40)), clip(flt="Đen trắng"))
        r, g, b = gray.getpixel((1, 1))
        self.assertLessEqual(max(r, g, b) - min(r, g, b), 3)
        sep = A.preview(Image.new("RGB", (4, 4), (120, 120, 120)), clip(flt="Cổ điển")).getpixel((1, 1))
        self.assertTrue(sep[0] > sep[1] > sep[2], sep)
        warm = A.preview(Image.new("RGB", (4, 4), (120, 120, 120)), clip(wm=100)).getpixel((1, 1))
        self.assertTrue(warm[0] > 120 > warm[2], warm)
        bright = A.preview(Image.new("RGB", (4, 4), (100, 100, 100)), clip(br=50)).getpixel((1, 1))
        self.assertGreater(bright[0], 100)

    def test_filter_strength_blends_from_the_original_to_the_full_filter(self):
        base = Image.new("RGB", (4, 4), (200, 40, 40))
        px = lambda **kw: A.preview(base, clip(flt="Đen trắng", **kw)).getpixel((1, 1))
        full, half = px(), px(flta=50)
        self.assertEqual(px(flta=100), full)
        self.assertEqual(px(flta=0), (200, 40, 40))
        self.assertTrue(full[0] < half[0] < 200 and 40 < half[1] < full[1] + 1, (full, half))
        c = clip(flt="Đen trắng")
        A.apply_fields(c, {"flt": "Đen trắng", "flta": "40"}, 4.)
        self.assertEqual((c["flt"], c["flta"]), ("Đen trắng", 40.0))
        A.apply_fields(c, {"flt": "Đen trắng", "flta": "100"}, 4.)
        self.assertNotIn("flta", c)
        A.apply_fields(c, {"flt": "Không", "flta": "40"}, 4.)
        self.assertNotIn("flta", c)

    def test_turn_rotates_clockwise_and_swaps_the_aspect(self):
        im = Image.new("RGB", (40, 20), (0, 0, 255))
        im.paste((255, 0, 0), (0, 0, 20, 20))                                  # nua trai do
        for turn, size, red_at in ((90, (20, 40), (10, 5)), (180, (40, 20), (30, 10)), (270, (20, 40), (10, 35))):
            out = A.preview(im, clip(turn=turn))
            self.assertEqual(out.size, size)
            self.assertEqual(out.getpixel(red_at), (255, 0, 0), turn)
        self.assertAlmostEqual(A.turn_aspect(2., clip(turn=90)), .5)
        self.assertEqual(A.turn_aspect(2., clip(turn=180)), 2.)

    def test_fade_factor_and_piece_offsets(self):
        c = clip(fi=1, fo=2)
        self.assertEqual([round(A.fade_factor(c, t, 6.), 3) for t in (0, .5, 1, 3, 4, 5, 6)], [0, .5, 1, 1, 1, .5, 0])
        # doan xuat song song bat dau o giay 2,5 cua clip dai 6 giay: khong bi mo lai tu dau
        self.assertEqual(A.fade_factor(c, 0., 6., lo=2.5), 1.0)
        self.assertAlmostEqual(A.fade_factor(c, 2.0, 6., lo=2.5), .75)
        self.assertEqual(A.fade_factor(clip(), 0., 6.), 1.0)

    def test_field_validation_and_reset(self):
        o = clip()
        A.apply_fields(o, dict(flt="Cổ điển", br="10", ct="", sa="-20,5", wm="0", fi="0,5", fo="1", turn="90"), 4.)
        self.assertEqual((o["flt"], o["br"], o["sa"], o["fi"], o["fo"], o["turn"]), ("Cổ điển", 10., -20.5, .5, 1., 90))
        self.assertTrue(all(k not in o for k in ("ct", "wm")))
        self.assertEqual(A.field_values(o)["adj_turn"], "90")
        for bad in (dict(br="150"), dict(sa="abc"), dict(fi="31"), dict(fi="3", fo="2"), dict(turn="45"), dict(flt="xxx")):
            before = dict(o)
            with self.assertRaises(ValueError):
                A.apply_fields(o, dict(dict(flt="Không"), **bad), 4.)
            self.assertEqual(o, before)                                          # sai thi clip khong bi doi mot phan
        A.apply_fields(o, dict(flt="Không", br="0", ct="0", sa="0", wm="0", fi="0", fo="0", turn="0"), 4.)
        self.assertTrue(A.is_default(o) and all(k not in o for k in A.KEYS))
        A.reset(dict(o, br=5))

    def test_cutting_a_clip_keeps_fade_in_on_the_first_half_and_fade_out_on_the_second(self):
        c = clip(fi=1, fo=1, flt="Ấm")
        out, sel, head = R.cut_clip([c], 0, 2., "split")
        self.assertEqual((out[0].get("fi"), out[0].get("fo")), (1, None))
        self.assertEqual((out[1].get("fi"), out[1].get("fo")), (None, 1))
        self.assertTrue(all(x["flt"] == "Ấm" for x in out))
        self.assertEqual(c["fo"], 1)                                             # clip goc khong bi sua

    def test_slicing_marks_pieces_so_the_fade_still_follows_the_whole_clip(self):
        c = clip(fi=2)
        piece = R.slice_clips([c], 1., 3.)[0]
        self.assertEqual((piece["_t0"], piece["_dur"]), (1., 4.))
        plain = R.slice_clips([clip()], 1., 3.)[0]                               # cat giua clip: diem khung hinh, chuyen dong, chuyen canh cung can biet cho cat
        self.assertEqual((plain["_t0"], plain["_dur"]), (1., 4.))
        self.assertNotIn("_t0", R.slice_clips([clip()], 0., 4.)[0])              # clip nam tron trong khoang: khong them khoa


@unittest.skipUnless(FF, "can ffmpeg tren PATH")
class Render(unittest.TestCase):
    """Xuat that: mau / xoay / mo dan ra file giong khung xem; thanh den khong bi doi mau."""

    @classmethod
    def setUpClass(cls):
        cls.d = Path(tempfile.mkdtemp(prefix="adj-"))
        R.SIZES["640 × 360"] = (640, 360)
        R.SIZES["360 × 640"] = (360, 640)
        cls.src = cls.d / "src.png"
        im = Image.new("RGB", (640, 360), (60, 120, 200))                      # nua tren xanh, nua duoi gradient: de thu mau that
        for x in range(640):
            for y in range(180, 360):
                im.putpixel((x, y), (x * 255 // 639, 90, 255 - x * 255 // 639))
        im.save(cls.src)
        cls.half = cls.d / "half.png"
        h = Image.new("RGB", (800, 400), (0, 0, 255))
        h.paste((255, 0, 0), (0, 0, 400, 400))
        h.save(cls.half)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.d, ignore_errors=True)
        R.SIZES.pop("640 × 360", None)
        R.SIZES.pop("360 × 640", None)

    def render(self, name, size="640 × 360", src=None, dur=2., **kw):
        c = dict(path=str(src or self.src), **{"in": 0., "out": dur}, max=dur, audio=False, **kw)
        p = dict(clips=[c], audio=[], size=size, fps=25, source_gain=0, layers=[])
        out = self.d / (name + ".mp4")
        R.render(FF, p, out, auto=False)
        return out

    def frame(self, video, at):
        png = self.d / ("f%s.png" % abs(hash((str(video), at))))
        subprocess.run([FF, "-y", "-loglevel", "error", "-ss", str(at), "-i", str(video), "-frames:v", "1", str(png)], check=True)
        return Image.open(png).convert("RGB")

    def test_colour_matches_the_preview_math(self):
        base = Image.open(self.src).convert("RGB")
        for kw in (dict(br=40, ct=30), dict(flt="Cổ điển"), dict(flt="Điện ảnh", sa=30, wm=-30), dict(flt="Đen trắng", br=-20), dict(flt="Cổ điển", flta=45)):
            out = self.frame(self.render("col" + str(abs(hash(str(kw)))), **kw), 0.5)
            want = A.preview(base, clip(**kw))
            self.assertEqual(out.size, want.size)
            worst = 0
            for x in range(10, 640, 47):
                for y in range(10, 360, 43):
                    o, w = out.getpixel((x, y)), want.getpixel((x, y))
                    worst = max(worst, max(abs(a - b) for a, b in zip(o, w)))
            self.assertLessEqual(worst, 14, (kw, worst))             # H.264 + doi he mau YUV: lech nho; khung xem chi de xem gan dung

    def test_plain_clip_has_no_colour_stage_and_black_bars_stay_black(self):
        self.assertEqual(R.edit_adjust.ffmpeg_pre(clip()), "")
        out = self.frame(self.render("bars", size="360 × 640", br=100, ct=100, fi=0), 0.5)     # hinh 16:9 trong khung doc: co thanh den tren / duoi
        self.assertLessEqual(max(out.getpixel((180, 20))), 20)
        self.assertLessEqual(max(out.getpixel((180, 620))), 20)

    def test_turn_matches_the_preview_orientation(self):
        out = self.frame(self.render("turn", src=self.half, turn=90), 0.5)    # 800x400, nua trai do: xoay 90 do thuan chieu -> nua tren do, nua duoi xanh
        top, bottom, side = out.getpixel((320, 90)), out.getpixel((320, 270)), out.getpixel((40, 180))
        self.assertTrue(top[0] > 200 and top[2] < 60, top)
        self.assertTrue(bottom[2] > 200 and bottom[0] < 60, bottom)
        self.assertLessEqual(max(side), 20)                                     # hinh dung hep, hai ben la thanh den

    def test_fade_in_and_out_reach_black_and_the_middle_is_untouched(self):
        v = self.render("fade", dur=3., fi=1, fo=1)
        lum = lambda im: sum(im.convert("L").resize((1, 1)).getpixel((0, 0)) for _ in (0,))
        start, mid, end = lum(self.frame(v, 0.0)), lum(self.frame(v, 1.5)), lum(self.frame(v, 2.92))
        self.assertLess(start, 8)
        self.assertLess(end, 0.2 * mid)
        plain = lum(self.frame(self.render("nofade", dur=3.), 1.5))
        self.assertLessEqual(abs(mid - plain), 4)

    def test_parallel_piece_in_the_middle_of_a_fade_keeps_the_ramp(self):
        c = clip(fi=2)
        c.update(path=str(self.src), max=4.)
        c["out"] = 4.
        p = dict(clips=[c], audio=[], size="640 × 360", fps=25, source_gain=0, layers=[])
        out = self.d / "piece.mp4"
        cmd = R.build(FF, p, self.d, "x264", out, part="video", window=(1.0, 2.0))
        graph = (self.d / "graph.txt").read_text()
        self.assertIn("(t+1.0000)/2.0000", graph)
        subprocess.run(cmd, cwd=self.d, check=True, capture_output=True)
        lum = lambda im: im.convert("L").resize((1, 1)).getpixel((0, 0))
        first, last = lum(self.frame(out, 0.0)), lum(self.frame(out, 0.96))
        full = lum(self.frame(self.render("full", dur=2.), 0.5))
        self.assertTrue(abs(first - 0.5 * full) < 0.12 * full, (first, full))       # doan bat dau giua duong mo (he so 0,5), khong tu 0
        self.assertTrue(abs(last - 1.0 * full) < 0.12 * full, (last, full))

    def test_audio_fades_with_the_picture(self):
        tone = self.d / "tone.mp4"
        subprocess.run([FF, "-y", "-loglevel", "error", "-f", "lavfi", "-i", "color=c=gray:s=160x90:r=25:d=4", "-f", "lavfi", "-i", "sine=f=440:d=4:r=48000",
                        "-shortest", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", str(tone)], check=True)
        c = dict(path=str(tone), **{"in": 0., "out": 4.}, max=4., audio=True, fo=1.5)
        p = dict(clips=[c], audio=[], size="640 × 360", fps=25, source_gain=1, layers=[])
        out = self.d / "afade.mp4"
        R.render(FF, p, out, auto=False)

        def rms(at):
            r = subprocess.run([FF, "-v", "error", "-ss", str(at), "-t", "0.2", "-i", str(out), "-vn", "-f", "s16le", "-ac", "1", "-ar", "8000", "pipe:1"], capture_output=True)
            data = r.stdout
            n = len(data) // 2
            import array
            a = array.array("h", data[:2 * n])
            return (sum(x * x for x in a) / max(1, n)) ** .5
        self.assertGreater(rms(1.0), 500)
        self.assertLess(rms(3.8), 0.35 * rms(1.0))


@unittest.skipUnless(FF, "can ffmpeg tren PATH")
class ClipVolume(unittest.TestCase):
    """Am luong rieng cua tung clip video (khoa `gain` cua clip; khong co thi theo am luong goc chung)."""

    @classmethod
    def setUpClass(cls):
        import array
        cls.array = array
        cls.d = Path(tempfile.mkdtemp(prefix="vol-"))
        cls.tone = cls.d / "tone.mp4"
        subprocess.run([FF, "-y", "-loglevel", "error", "-f", "lavfi", "-i", "color=c=gray:s=160x90:r=25:d=8", "-f", "lavfi", "-i", "sine=f=440:d=8:r=48000",
                        "-shortest", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", str(cls.tone)], check=True)
        R.SIZES["640 × 360"] = (640, 360)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.d, ignore_errors=True)
        R.SIZES.pop("640 × 360", None)

    def render(self, name, gains, base=.5, lanes=None):
        clips = [dict(path=str(self.tone), **{"in": i * 2., "out": i * 2. + 2.}, max=8., audio=True, **({"gain": g} if g is not None else {})) for i, g in enumerate(gains)]
        p = dict(clips=clips, audio=[], size="640 × 360", fps=25, source_gain=base, layers=[])
        if lanes:
            p["lanes"] = lanes
            p = R.visible_project(p)                                             # nut tat tieng hang duoc ap truoc khi xuat (nhu app lam)
        out = self.d / (name + ".mp4")
        R.render(FF, p, out, auto=False)
        return out

    def rms(self, video, at):
        r = subprocess.run([FF, "-v", "error", "-ss", str(at), "-t", "0.5", "-i", str(video), "-vn", "-f", "s16le", "-ac", "1", "-ar", "8000", "pipe:1"], capture_output=True)
        a = self.array.array("h", r.stdout[:len(r.stdout) // 2 * 2])
        return (sum(x * x for x in a) / max(1, len(a))) ** .5

    def test_helper(self):
        self.assertEqual(R.clip_gain({}, .25), .25)
        self.assertEqual(R.clip_gain({"gain": 2}, .25), 2)
        self.assertEqual(R.clip_gain({"gain": 99}, .25), R.VOICE_GAIN_MAX)
        self.assertEqual(R.clip_gain({"gain": -3}, .25), 0)

    def test_each_clip_has_its_own_volume_and_the_rest_follow_the_base(self):
        v = self.render("own", [None, .1, 0., 1.0], base=.5)                     # clip 1 nho di, clip 2 tat tieng, clip 3 to hon
        loud, quiet, mute = self.rms(v, .6), self.rms(v, 2.6), self.rms(v, 4.6)
        self.assertGreater(loud, 1000)
        self.assertAlmostEqual(quiet / loud, .2, delta=.04)
        self.assertLess(mute, 5)
        self.assertAlmostEqual(self.rms(v, 6.6) / loud, 2.0, delta=.3)

    def test_changing_the_base_moves_only_clips_without_their_own_volume(self):
        a = self.render("base_a", [None, .25], base=.25)
        b = self.render("base_b", [None, .25], base=1.0)
        self.assertAlmostEqual(self.rms(b, .6) / self.rms(a, .6), 4.0, delta=.6)           # clip theo goc: x4
        self.assertAlmostEqual(self.rms(b, 2.6) / self.rms(a, 2.6), 1.0, delta=.12)         # clip co am luong rieng: giu nguyen

    def test_muting_the_video_lane_silences_clips_with_their_own_volume_too(self):
        v = self.render("mute", [None, 2.0], base=.5, lanes={"0": {"mute": True}})
        self.assertLess(self.rms(v, .6), 5)
        self.assertLess(self.rms(v, 2.6), 5)

    def test_expected_audible_follows_clip_volumes(self):
        clip = lambda **k: dict(path=str(self.tone), **{"in": 0., "out": 2.}, max=6., audio=True, **k)
        self.assertFalse(R.expected_audible(dict(clips=[clip()], audio=[], layers=[], source_gain=0)))
        self.assertTrue(R.expected_audible(dict(clips=[clip(gain=1.)], audio=[], layers=[], source_gain=0)))
        self.assertFalse(R.expected_audible(dict(clips=[clip(gain=0.)], audio=[], layers=[], source_gain=1)))

    def test_cutting_keeps_the_volume_on_both_pieces(self):
        out, _, _ = R.cut_clip([clip(gain=1.5)], 0, 2., "split")
        self.assertEqual([c.get("gain") for c in out], [1.5, 1.5])


if CHILD:
    class Var:
        def __init__(self, v=None):
            self.v = v

        def get(self):
            return self.v

        def set(self, v):
            self.v = v

    def make(size="1920 × 1080"):
        pg = edit_tab.Page.__new__(edit_tab.Page)
        pg.p = {"clips": [dict(path="/x/a.png", **{"in": 0., "out": 6.}, max=6., audio=False), dict(path="/x/b.mp4", **{"in": 0., "out": 4.}, max=4., audio=False)],
                "audio": [], "layers": [], "size": size, "fps": 30, "source_gain": .25}
        pg.sel, pg.t, pg.undo, pg.redo, pg.dirty = ("clips", 0), 1., [], [], False
        pg.rendering = False
        pg.message = Var("")
        pg.fields = {n: Var("") for n in ("start", "end", "speed", "zoom", "ox", "oy") + edit_tab.ADJ_FIELDS}
        pg.fields.update(start=Var("0"), end=Var("6"), speed=Var("1"), zoom=Var("100"), ox=Var("0"), oy=Var("0"))
        pg.current = lambda: pg.p[pg.sel[0]][pg.sel[1]]
        pg.refresh = lambda inspect=True: None
        pg._export_lock = lambda say=True: False
        pg.err = lambda e: (_ for _ in ()).throw(e)
        return pg

    class Ui(unittest.TestCase):
        def setUp(self):
            self.pg = make()
            for k, v in A.field_values({}).items():
                self.pg.fields[k].set(v)

        def test_defaults_add_no_keys(self):
            self.assertTrue(self.pg.apply())                                    # thanh cong nhung khong co gi thay doi
            self.assertTrue(A.is_default(self.pg.p["clips"][0]))
            self.assertTrue(all(k not in self.pg.p["clips"][0] for k in A.KEYS))
            self.assertEqual(len(self.pg.undo), 0)

        def test_typed_values_are_written_checked_and_one_undo_step_is_made(self):
            pg = self.pg
            pg.fields["adj_flt"].set("Cổ điển");pg.fields["adj_br"].set("15");pg.fields["adj_fi"].set("1");pg.fields["adj_turn"].set("90")
            self.assertTrue(pg.apply())
            c = pg.p["clips"][0]
            self.assertEqual((c["flt"], c["br"], c["fi"], c["turn"]), ("Cổ điển", 15., 1., 90))
            self.assertEqual(len(pg.undo), 1)
            pg.fields["adj_fi"].set("9")                                         # dai hon clip 6 giay khi cong voi mo dan ra: van duoc
            pg.fields["adj_fo"].set("9")
            with self.assertRaises(ValueError):
                pg.apply()
            self.assertEqual(pg.p["clips"][0]["fi"], 1.)                         # loi thi khong ghi gi

        def test_reset_button_clears_everything_with_one_undo_step(self):
            pg = self.pg
            pg.p["clips"][0].update(flt="Ấm", br=20., fi=1., turn=180, zoom=1.2)
            pg.reset_adjust()
            c = pg.p["clips"][0]
            self.assertTrue(A.is_default(c))
            self.assertEqual(c["zoom"], 1.2)                                     # chi xoa mau / mo dan / xoay, khong dung toi thu phong
            self.assertEqual(len(pg.undo), 1)
            pg.reset_adjust()
            self.assertEqual(len(pg.undo), 1)                                    # da mac dinh: khong them buoc

        def test_picture_clips_and_gap_get_the_right_rows(self):
            self.assertEqual(len(edit_tab.ADJ_FIELDS), 15 + len(edit_tab.edit_fx.KEYS))
            self.assertTrue(set(edit_tab.ADJ_FIELDS) <= set(self.pg.fields))


class Runner(unittest.TestCase):
    @unittest.skipIf(CHILD, "dang chay trong tien trinh con")
    def test_ui_logic_with_fake_tk(self):
        env = dict(os.environ, AUTOSTUDIO_FAKE_TK="1")
        r = subprocess.run([sys.executable, "-m", "unittest", "test_edit_adjust.Ui"], cwd=HERE, env=env, capture_output=True, text=True, timeout=300)
        self.assertEqual(r.returncode, 0, r.stdout[-3000:] + r.stderr[-4000:])


if __name__ == "__main__":
    unittest.main()
