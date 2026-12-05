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
        for needle in ('"Hút đoạn chính · P"', '"Tự động gắn · N"', 'k=="n":self.toggle_snap("auto")', 'k=="p":self.toggle_snap("main")',
                       "def _scrub_to", 'self.drag[0]=="scrub"', "main=self.snap_main,auto=self.snap_auto"):
            self.assertIn(needle, tab)


if __name__ == "__main__":
    unittest.main()
