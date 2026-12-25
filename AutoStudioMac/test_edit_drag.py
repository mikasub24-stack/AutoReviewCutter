"""Keo thanh tren timeline Edit giong CapCut: mep trai / phai / di chuyen, bam diem, thanh nho van keo duoc (khong can Tk)."""
import os, sys, unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import edit_timeline as TL


class Zones(unittest.TestCase):
    def test_wide_bar_has_edge_and_middle(self):
        self.assertEqual(TL.hit_zone(100, 100, 400), "left")
        self.assertEqual(TL.hit_zone(399, 100, 400), "right")
        self.assertEqual(TL.hit_zone(250, 100, 400), "move")
        self.assertEqual(TL.hit_zone(100 + TL.EDGE_PX, 100, 400), "left")
        self.assertEqual(TL.hit_zone(100 + TL.EDGE_PX + 1, 100, 400), "move")

    def test_narrow_bar_keeps_a_middle_to_move(self):
        zones = [TL.hit_zone(x, 100, 112) for x in range(100, 113)]      # thanh 12 px (muc toi thieu khi ve)
        self.assertEqual(zones[0], "left")
        self.assertEqual(zones[-1], "right")
        self.assertIn("move", zones)

    def test_min_box_is_grabbable(self):
        self.assertGreaterEqual(TL.MIN_BOX_PX, 10)


class Drag(unittest.TestCase):
    def test_move_keeps_length_and_never_negative(self):
        self.assertEqual(TL.drag_times("move", 10, 15, 3)[:2], (13, 18))
        s, e, _ = TL.drag_times("move", 2, 7, -10)
        self.assertEqual((s, e), (0, 5))

    def test_right_edge_extends_and_has_minimum(self):
        self.assertEqual(TL.drag_times("right", 0, 5, 8000)[:2], (0, 8005))      # keo toi cuoi video 2h22m
        s, e, _ = TL.drag_times("right", 10, 15, -50)
        self.assertEqual((s, e), (10, 10.1))

    def test_left_edge_trims_and_cannot_pass_end(self):
        self.assertEqual(TL.drag_times("left", 10, 20, 4)[:2], (14, 20))
        s, e, _ = TL.drag_times("left", 10, 20, 99)
        self.assertAlmostEqual(s, 19.9)
        self.assertEqual(TL.drag_times("left", 1, 20, -9)[:2], (0, 20))

    def test_snap_to_playhead_and_end(self):
        pts = TL.snap_points(dict(clips=[dict(path="a", out=100., **{"in": 0.})], layers=[], audio=[]), playhead=40.)
        self.assertEqual(pts, [0.0, 40.0, 100.0])
        s, e, hit = TL.drag_times("right", 0, 90, 9.8, pts, .5)                 # gan het video -> bam dung 100
        self.assertEqual((e, hit), (100.0, 100.0))
        s, e, hit = TL.drag_times("move", 30, 35, 9.8, pts, .5)                 # dau thanh bam vao vach phat
        self.assertEqual((s, e, hit), (40.0, 45.0, 40.0))
        s, e, hit = TL.drag_times("move", 30, 35, 4.8, pts, .5)                 # cuoi thanh bam vao vach phat
        self.assertEqual((s, e, hit), (35.0, 40.0, 40.0))
        s, e, hit = TL.drag_times("move", 50, 60, 39.8, pts, .5)                # cuoi thanh bam vao het video
        self.assertEqual((s, e, hit), (90.0, 100.0, 100.0))
        s, e, hit = TL.drag_times("right", 0, 20, 5, pts, .5)                   # xa moc -> khong bam
        self.assertEqual((e, hit), (25, None))

    def test_snap_points_skip_dragged_bar_and_use_other_layers(self):
        p = dict(clips=[dict(path="a", out=10., **{"in": 0.})],
                 layers=[dict(start=2., end=4.), dict(start=6., end=8.)], audio=[dict(start=1., end=3.)])
        pts = TL.snap_points(p, 5., exclude=("layers", 0))
        self.assertNotIn(2.0, pts)
        self.assertNotIn(4.0, pts)
        for t in (0.0, 1.0, 3.0, 5.0, 6.0, 8.0, 10.0):
            self.assertIn(t, pts)

    def test_snap_is_fast_on_thousands_of_marks(self):
        pts = [i * .7 for i in range(20000)]
        import time
        t = time.time()
        for k in range(2000):
            TL.snap(k * .31, pts, .2)
        self.assertLess(time.time() - t, .5)


class Mixer(unittest.TestCase):
    def proj(self):
        return dict(audio=[dict(path="a", gain=1., cue=1), dict(path="b", gain=.5, cue=2), dict(path="m", gain=.12, role="bgm"),
                           dict(path="n", gain=1., role="voice"), dict(path="x", gain=.8)])

    def test_roles(self):
        p = self.proj()
        self.assertEqual([TL.audio_role(o) for o in p["audio"]], ["voice", "voice", "bgm", "voice", "other"])
        self.assertEqual(TL.group_indices(p, "voice"), [0, 1, 3])

    def test_group_gain_and_set(self):
        p = self.proj()
        self.assertAlmostEqual(TL.group_gain(p, "voice"), (1 + .5 + 1) / 3)
        self.assertEqual(TL.set_group_gain(p, "voice", 1.4), 3)
        self.assertEqual([o["gain"] for o in p["audio"]], [1.4, 1.4, .12, 1.4, .8])
        TL.set_group_gain(p, "bgm", 9)
        self.assertEqual(p["audio"][2]["gain"], 2.0)
        self.assertIsNone(TL.group_gain(dict(audio=[]), "bgm"))

    def test_bgm_tiles_cover_total_without_gap(self):
        lay = TL.bgm_layers("/x/AS_nhacnen_warm_v1.wav", 25., 70., .12)
        self.assertEqual([(l["start"], l["end"]) for l in lay], [(0.0, 25.0), (25.0, 50.0), (50.0, 70.0)])
        self.assertTrue(all(l["role"] == "bgm" and l["gain"] == .12 and l["label"] == "AS_nhacnen_warm_v1.wav" for l in lay))
        self.assertEqual(TL.bgm_layers("m", 25., 25.1, .1)[-1]["end"], 25.0)      # doan duoi qua ngan thi bo (giong CapCut)
        self.assertEqual(TL.bgm_layers("m", 0., 10., .1), [])
        self.assertEqual(len(TL.bgm_layers("m", 25., 8000., .1)), 320)

    def test_audio_caption(self):
        self.assertEqual(TL.audio_caption(dict(path="/a/0001.wav")), "0001.wav")
        self.assertEqual(TL.audio_caption(dict(path="x", label="Xin  chào\nbạn")), "Xin chào bạn")
        self.assertEqual(TL.audio_caption(dict(path="x", label="Xin chào", voice="Hoài My")), "Xin chào   ·   Hoài My")


class OverlayEdge(unittest.TestCase):
    def test_rect_blur_stays_inside_but_logo_can_leave(self):
        import edit_render as R
        o = dict(kind="image", x=1.2, y=-.1, w=.2, h=.2)
        bx, by, bw, bh = R.rect(o, 1000, 500)                          # che mo: o trong khung
        self.assertEqual((bx, by), (800, 0))
        x, y, ww, hh = R.rect(o, 1000, 500, False)                     # logo: ra ngoai mep
        self.assertGreater(x + ww, 1000)
        self.assertLess(y, 0)
        self.assertGreaterEqual(x + ww, 1000 + 0)                      # van con >= 20 % trong khung
        self.assertLessEqual(x, 1000 - ww * R.OUT_VISIBLE + 2)
        far = R.rect(dict(x=9, y=9, w=.2, h=.2), 1000, 500, False)
        self.assertLessEqual(far[0], 1000 - 200 * R.OUT_VISIBLE + 2)    # keo qua xa thi van giu lai mot phan trong khung

    def test_export_logo_at_right_edge(self):
        import shutil, subprocess, tempfile
        from pathlib import Path
        import edit_render as R
        ff = shutil.which("ffmpeg")
        if not ff:
            self.skipTest("can ffmpeg")
        d = Path(tempfile.mkdtemp())
        subprocess.run([ff, "-v", "error", "-y", "-f", "lavfi", "-i", "color=c=0x101010:s=320x180:r=25:d=2", "-c:v", "libx264", "-pix_fmt", "yuv420p", str(d / "v.mp4")], check=True)
        subprocess.run([ff, "-v", "error", "-y", "-f", "lavfi", "-i", "color=c=red:s=64x64", "-frames:v", "1", str(d / "logo.png")], check=True)
        p = dict(size="1920 × 1080", fps=25, source_gain=0., clips=[dict(path=str(d / "v.mp4"), **{"in": 0., "out": 2.})], audio=[],
                 layers=[dict(kind="image", path=str(d / "logo.png"), start=0., end=2., x=.97, y=.5, w=.2, h=.2)])
        out = d / "o.mp4"
        R.render(ff, p, out, auto=False, opts=dict(res="720P", fps=30, codec="H.264", quality="Được đề xuất", audio="Không âm thanh", encoder="Chỉ CPU"))
        subprocess.run([ff, "-v", "error", "-y", "-ss", "0.5", "-i", str(out), "-frames:v", "1", str(d / "f.png")], check=True)
        from PIL import Image
        im = Image.open(d / "f.png").convert("RGB")
        w, h = im.size
        r, g, b = im.getpixel((w - 3, h // 2))                       # sat mep phai: do cua logo
        self.assertGreater(r, 150)
        self.assertLess(g, 80)
        r2, g2, b2 = im.getpixel((3, h // 2))                         # mep trai van la nen
        self.assertLess(r2, 60)


class FreeDrag(unittest.TestCase):
    """Chu / anh / nhan dan / logo keo tu do ra sat va ra ngoai mep khung nhu CapCut (hop bam sat con tro toi tan gioi han)."""

    def test_center_range_matches_how_much_stays_visible(self):
        import edit_render as R
        lo, hi = R.center_range(.2)
        self.assertAlmostEqual(lo, -.06)
        self.assertAlmostEqual(hi, 1.06)
        lo, hi = R.center_range(.2, inside=True)
        self.assertAlmostEqual(lo, .1)
        self.assertAlmostEqual(hi, .9)
        self.assertEqual(R.center_range(0), (0., 1.))
        self.assertEqual(R.center_range(1.4, inside=True), (.5, .5))            # to hon khung: ket o giua

    def test_rect_at_range_limit_is_not_pushed_back(self):
        """Dat tam o dung gioi han keo: hop ve ra khong bi rect() day them (neu day them la con tro va hop lech nhau = cam giac 'ket mep')."""
        import edit_render as R
        for ext in (.05, .2, .5, .9):
            lo, hi = R.center_range(ext)
            o = dict(x=lo, y=hi, w=ext, h=ext)
            x, y, ww, hh = R.rect(o, 1920, 1080, False)
            self.assertAlmostEqual(x, lo * 1920 - ww / 2, delta=3)
            self.assertAlmostEqual(y, hi * 1080 - hh / 2, delta=3 + 1080 * ext * .0)
            self.assertGreaterEqual(x + ww, ww * R.OUT_VISIBLE - 3)             # con >= 20 % trong khung
            self.assertGreaterEqual(1920 - x - 0, ww * R.OUT_VISIBLE - 3)
            lo2, hi2 = R.center_range(ext, True)
            bx, by, bw, bh = R.rect(dict(x=lo2, y=hi2, w=ext, h=ext), 1920, 1080, True)
            self.assertAlmostEqual(bx, lo2 * 1920 - bw / 2, delta=3)
            self.assertAlmostEqual(by + bh, hi2 * 1080 + bh / 2 - bh, delta=3 + bh)

    def test_text_position_is_not_clamped_to_frame_in_export(self):
        import edit_render as R
        o = dict(kind="text", text="Xin chao", font="Be Vietnam Pro", look=R.LOOKS[0], x=1.04, y=-.03, size=.06, start=0., end=2.)
        ass = R.make_ass([o], 1920, 1080)
        import re
        m = re.search(r"\\pos\((-?\d+),(-?\d+)\)", ass)
        self.assertIsNotNone(m, ass[-400:])
        self.assertEqual((int(m.group(1)), int(m.group(2))), (round(1.04 * 1920), round(-.03 * 1080)))
        far = R.make_ass([dict(o, x=9, y=-9)], 1920, 1080)
        m = re.search(r"\\pos\((-?\d+),(-?\d+)\)", far)
        self.assertEqual((int(m.group(1)), int(m.group(2))), (round(1.6 * 1920), round(-.6 * 1080)))      # gia tri hong van co gioi han

    def test_export_text_and_sticker_reach_every_edge(self):
        import shutil, subprocess, tempfile
        from pathlib import Path
        from PIL import Image
        import edit_render as R
        ff = shutil.which("ffmpeg")
        if not ff:
            self.skipTest("can ffmpeg")
        d = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, d, True)
        subprocess.run([ff, "-v", "error", "-y", "-f", "lavfi", "-i", "color=c=0x101010:s=320x180:r=25:d=2", "-c:v", "libx264", "-pix_fmt", "yuv420p", str(d / "v.mp4")], check=True)
        subprocess.run([ff, "-v", "error", "-y", "-f", "lavfi", "-i", "color=c=red:s=64x64", "-frames:v", "1", str(d / "s.png")], check=True)
        opts = dict(res="720P", fps=25, codec="H.264", quality="Được đề xuất", audio="Không âm thanh", encoder="Chỉ CPU")

        def frame(layers, name):
            p = dict(size="1920 × 1080", fps=25, source_gain=0., clips=[dict(path=str(d / "v.mp4"), **{"in": 0., "out": 2.})], audio=[], layers=layers)
            out = d / (name + ".mp4")
            R.render(ff, p, out, auto=False, opts=opts)
            subprocess.run([ff, "-v", "error", "-y", "-ss", "0.5", "-i", str(out), "-frames:v", "1", str(d / (name + ".png"))], check=True)
            return Image.open(d / (name + ".png")).convert("RGB")

        def red(im, x, y):
            r, g, b = im.getpixel((x, y))
            return r > 150 and g < 80 and b < 80
        # nhan dan / anh vuong 144x144 px (hop vua khit hinh nhu khi them anh that): tam o gioi han keo -> sat mep ngoai cung o ca 4 phia
        wf, hf = 144 / 1280, .2
        lox, hix = R.center_range(wf)
        loy, hiy = R.center_range(hf)
        for name, x, y, probe, off in (("left", lox, .5, (2, 360), (200, 360)), ("right", hix, .5, (1277, 360), (1080, 360)), ("top", .5, loy, (640, 2), (640, 200)), ("bottom", .5, hiy, (640, 717), (640, 520))):
            im = frame([dict(kind="image", path=str(d / "s.png"), start=0., end=2., x=x, y=y, w=wf, h=hf)], name)
            self.assertTrue(red(im, *probe), (name, im.getpixel(probe)))      # mep ngoai cung co hinh
            self.assertFalse(red(im, *off), name)
        # chu keo ra mep phai va ra ngoai: phan trong khung van co chu, khong bi day lai vao
        txt = dict(kind="text", text="HELLO WORLD", font="Be Vietnam Pro", font_file="@Be Vietnam Pro", look=R.LOOKS[0], y=.5, size=.2, start=0., end=2.)
        from PIL import ImageChops, ImageStat
        base = frame([], "plain")

        def changed(im, box):
            return ImageStat.Stat(ImageChops.difference(im.crop(box), base.crop(box))).mean[0]
        inside = frame([dict(txt, x=.5)], "t_in")
        self.assertGreater(changed(inside, (300, 250, 980, 470)), 2)
        right = frame([dict(txt, x=1.02)], "t_right")
        self.assertGreater(changed(right, (1100, 250, 1280, 470)), 2)          # chu den sat mep phai (nua chu nam ngoai bi cat)
        self.assertLess(changed(right, (0, 0, 500, 720)), .5)                  # ... nhung khong con chu o ben trai
        left = frame([dict(txt, x=-.02)], "t_left")
        self.assertGreater(changed(left, (0, 250, 180, 470)), 2)


class SnapSwitches(unittest.TestCase):
    P = dict(clips=[dict(path="a", out=10., **{"in": 0.}), dict(path="b", out=25., **{"in": 5.})],
             layers=[dict(start=3., end=4.)], audio=[dict(start=6., end=7.)])

    def test_main_only_gives_clip_boundaries(self):
        self.assertEqual(TL.snap_points(self.P, 8., main=True, auto=False), [0.0, 10.0, 30.0])

    def test_auto_only_gives_playhead_and_other_layers(self):
        self.assertEqual(TL.snap_points(self.P, 8., main=False, auto=True), [3.0, 4.0, 6.0, 7.0, 8.0])

    def test_both_off_means_free_drag(self):
        self.assertEqual(TL.snap_points(self.P, 8., main=False, auto=False), [])
        s, e, hit = TL.drag_times("right", 0, 9.9, .05, [], .5)
        self.assertAlmostEqual(e, 9.95)
        self.assertIsNone(hit)

    def test_scrub_snaps_to_cut_boundary_without_playhead(self):
        pts = TL.snap_points(self.P, None, main=True, auto=False)
        self.assertEqual(TL.snap(9.8, pts, .5), (10.0, True))
        self.assertEqual(TL.snap(12.0, pts, .5), (12.0, False))

    def test_edit_tab_has_switches_and_scrub(self):
        from pathlib import Path
        tab = (Path(__file__).parent / "edit_tab.py").read_text(encoding="utf8")
        # Thanh cong cu 2.6.40 chi con bieu tuong: ten nut nam trong meo (tooltip), phim lay tu bang phim tat.
        for needle in ('("main","main","snap_main","Hút đoạn chính")', '("auto","snap","snap_auto","Tự động gắn")', 'act=="snap_auto":self.toggle_snap("auto")', 'act=="snap_main":self.toggle_snap("main")', '("link","link","link","Liên kết")',
                       "def _scrub_to", 'self.drag[0]=="scrub"', "main=self.snap_main,auto=self.snap_auto"):
            self.assertIn(needle, tab)


if __name__ == "__main__":
    unittest.main()
