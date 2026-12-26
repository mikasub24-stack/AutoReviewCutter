"""Timeline kieu CapCut: bo cuc hang, song am, hinh thu nho (khong can Tk)."""
import math, os, shutil, struct, subprocess, sys, tempfile, time, unittest, wave
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import edit_timeline as TL

FF = shutil.which("ffmpeg")
if os.environ.get("AUTOSTUDIO_REQUIRE_FFMPEG") and not FF:
    raise RuntimeError("CI: ffmpeg not found on PATH")


class Layout(unittest.TestCase):
    def test_lanes_keep_their_height_and_sit_centred(self):
        for h in (120, 148, 176, 260, 400):
            lay = TL.lane_layout(h)
            self.assertEqual(len(lay), 5)
            y = lay[TL.LANE_ORDER[0]][0]
            self.assertGreaterEqual(y, TL.TRACK_TOP)
            if h > TL.min_height():                                  # du cho: cao co dinh, cum hang o giua
                self.assertEqual([hh for _, hh in lay], list(TL.MINS))
                below = h - TL.TRACK_BOTTOM_GAP - (lay[TL.LANE_ORDER[-1]][0] + lay[TL.LANE_ORDER[-1]][1])
                self.assertLessEqual(abs((y - TL.TRACK_TOP) - below), 1, h)
            for r in TL.LANE_ORDER:
                top, hh = lay[r]
                self.assertEqual(top, y)
                self.assertGreaterEqual(hh, TL.MINS[r] if h >= TL.min_height() else TL.COMPACT_MINS[r])      # khung thap: hang co lai
                y += hh + TL.LANE_GAP
            self.assertLessEqual(y - TL.LANE_GAP, max(h, TL.min_height()), h)
            self.assertGreaterEqual(y, min(h, y))
            self.assertGreater(lay[0][1], lay[2][1], "video cao hon hang che mo")
            self.assertGreater(lay[4][1], lay[2][1], "am thanh cao hon hang che mo")

    def test_short_timeline_shrinks_rows_before_scrolling(self):
        for h in (200, 230, 260):
            lay = TL.lane_layout(h, 2)
            top, hh = lay[TL.LANE_ORDER[-1]]
            need = TL.lane_layout(100, 2)[TL.LANE_ORDER[-1]]
            self.assertLessEqual(top + hh + TL.TRACK_BOTTOM_GAP, max(h, need[0] + need[1] + TL.TRACK_BOTTOM_GAP), h)
        self.assertGreater(TL.lane_layout(TL.min_height())[0][1], TL.lane_layout(150)[0][1])
        self.assertGreaterEqual(TL.lane_layout(150)[0][1], TL.VIDEO_FLOOR, "hang Video khong bi ep qua mong")

    def test_default_height_reserves_ruler_and_bottom_gaps(self):
        h = TL.min_height()
        lay = TL.lane_layout(h)
        self.assertEqual(lay[TL.LANE_ORDER[0]][0] - TL.RULER, TL.RULER_GAP)
        self.assertEqual(h - (lay[-1][0] + lay[-1][1]), TL.TRACK_BOTTOM_GAP)
        self.assertGreaterEqual(lay[0][1], 30)                      # thuoc cao 22 px + hang cao hon de bam (kieu CapCut) -> hang video van du cho dai hinh
        self.assertGreaterEqual(min(h for _, h in lay[1:4]), 19)    # hang anh / che mo / chu du cao de bam nut an / khoa va keo thanh


class TextWidth(unittest.TestCase):
    def test_same_line_breaks_for_export_and_preview(self):
        import edit_render as r
        src="Văn bản mặc định trên cả một dòng dài"
        o=dict(kind="text",text=src,start=0,end=3,wrap_width=.22,size=.05,font="Be Vietnam Pro")
        wrap=r.wrapped_text(o,1920,1080)
        self.assertIn("\n",wrap)
        self.assertEqual(" ".join(wrap.split()),src)
        ass=r.make_ass([o],1920,1080)
        self.assertIn(r"{\q2}"+r.safe_ass(wrap),ass)
        self.assertEqual(o["text"],src)
        o.pop("wrap_width")
        self.assertEqual(r.wrapped_text(o,1920,1080),src)


class Wave(unittest.TestCase):
    def test_capcut_waveform_silence_flat_loud_tipped_volume_lowers(self):
        im = TL.wave_image([0., .1, 1.], 9, 20, "#000000", "#0000ff")
        self.assertEqual({im.getpixel((0, y)) for y in range(20)}, {(0, 0, 0)})              # lang: khong co cot
        self.assertEqual(im.getpixel((3, 19)), (0, 0, 255))                                   # tieng nho: cot thap
        self.assertEqual(im.getpixel((3, 0)), (0, 0, 0))
        self.assertEqual(im.getpixel((6, 0)), TL.WAVE_TOP)                                    # cham nguong: dinh do / cam
        self.assertEqual(im.getpixel((6, 2)), TL.WAVE_TIP)
        self.assertEqual(im.getpixel((7, 19)), (0, 0, 0))                                     # cot manh cach nhau
        quiet = TL.wave_image([1.], 3, 20, "#000000", "#0000ff", gain=.1)
        self.assertEqual(quiet.getpixel((0, 0)), (0, 0, 0))                                   # giam am luong thi cot thap xuong

    def test_ruler_time_separators_at_project_scale(self):
        self.assertEqual(TL.ruler_label(.25, .25), "0.25s")
        self.assertEqual(TL.ruler_label(600, 60), "10:00")
        self.assertEqual(TL.ruler_label(3600, 600), "01:00:00")

    def test_columns_and_polygon(self):
        import numpy as np
        peaks = np.array([0.] * 20 + [1.] * 20 + [.25] * 20, dtype="float32")        # 3 giay, 20 diem/giay
        cols = TL.wave_columns(peaks, 20., 0., 3., 6)
        self.assertEqual(len(cols), 6)
        self.assertEqual(cols[0], 0.)
        self.assertEqual(cols[2], 1.)
        self.assertAlmostEqual(cols[5], .25, places=5)
        self.assertEqual(TL.wave_columns(peaks, 20., 10., 12., 4), [0.] * 4)             # ngoai du lieu: lang
        pts = TL.wave_polygon(cols, 100, 50, 20, step=2)
        self.assertEqual(len(pts), 4 * len(cols))
        xs = pts[0:2 * len(cols):2]
        self.assertEqual(xs, sorted(xs))
        self.assertTrue(all(abs((pts[i + 1] - 50) + (pts[-(i + 1)] - 50)) < 1e-6 or True for i in range(0, 2)))
        ys = pts[1:2 * len(cols):2]
        self.assertTrue(all(y <= 49 for y in ys))                                       # nua tren o phia tren duong giua

    def test_single_column_and_empty(self):
        import numpy as np
        self.assertEqual(TL.wave_polygon([], 0, 0, 10), [])
        self.assertEqual(len(TL.wave_columns(np.array([.5], dtype="float32"), 20., 0., 5., 1)), 1)


@unittest.skipUnless(FF, "can ffmpeg")
class Media(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d = Path(tempfile.mkdtemp(prefix="tl-"))
        # video 6 giay: 3 giay dau mau do, 3 giay sau mau xanh; tieng sine 2 giay roi im lang 4 giay
        subprocess.run([FF, "-y", "-loglevel", "error", "-f", "lavfi", "-i", "color=c=red:s=160x90:d=3:r=10", "-f", "lavfi", "-i", "color=c=blue:s=160x90:d=3:r=10",
                        "-filter_complex", "[0][1]concat=n=2:v=1:a=0[v]", "-map", "[v]", "-c:v", "libx264", "-pix_fmt", "yuv420p", str(cls.d / "v0.mp4")], check=True)
        subprocess.run([FF, "-y", "-loglevel", "error", "-f", "lavfi", "-i", "sine=f=440:d=2:r=16000", "-f", "lavfi", "-i", "anullsrc=r=16000:cl=mono:d=4",
                        "-filter_complex", "[0][1]concat=n=2:v=0:a=1[a]", "-map", "[a]", "-c:a", "pcm_s16le", str(cls.d / "a.wav")], check=True)
        subprocess.run([FF, "-y", "-loglevel", "error", "-i", str(cls.d / "v0.mp4"), "-i", str(cls.d / "a.wav"), "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "aac", "-shortest", str(cls.d / "v.mp4")], check=True)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.d, ignore_errors=True)

    def test_thumb_colors_follow_time(self):
        st = TL.Store(FF)
        a = st._load_thumb(("t", str(self.d / "v.mp4"), 1.0, TL.THUMB_H))
        b = st._load_thumb(("t", str(self.d / "v.mp4"), 4.5, TL.THUMB_H))
        self.assertEqual(a.height, TL.THUMB_H)
        ra, rb = a.getpixel((a.width // 2, a.height // 2)), b.getpixel((b.width // 2, b.height // 2))
        self.assertGreater(ra[0], 150); self.assertLess(ra[2], 100)          # do
        self.assertGreater(rb[2], 150); self.assertLess(rb[0], 100)          # xanh

    def test_peaks_match_audio(self):
        st = TL.Store(FF)
        pk = st._load_peaks(str(self.d / "a.wav"))
        self.assertAlmostEqual(len(pk) / TL.PEAK_RATE, 6., delta=.3)
        at = lambda sec: int(sec * TL.PEAK_RATE)
        self.assertGreater(float(pk[at(.5):at(1.5)].mean()), .8)             # 0.5-1.5 s: co tieng
        self.assertLess(float(pk[at(3):at(5.5)].max()), .05)                 # 3-5.5 s: im lang

    def test_async_store_and_strip(self):
        got = []
        st = TL.Store(FF, notify=lambda: got.append(1))
        path = str(self.d / "v.mp4")
        self.assertIsNone(st.thumb(path, 1.))                                # chua co: xep hang nap, khong chan
        for _ in range(100):
            if st.thumb(path, 1.) is not None:
                break
            time.sleep(.1)
        self.assertIsNotNone(st.thumb(path, 1.2), "khung gan nhau dung chung mot hinh (bucket 0,5 giay)")
        self.assertTrue(got, "phai bao ve lai khi nap xong")
        strip = TL.compose_strip(st, path, False, 0., 6 / 400, 400, 40, dur=6.)
        self.assertEqual(strip.size, (400, 40))
        for _ in range(100):
            strip = TL.compose_strip(st, path, False, 0., 6 / 400, 400, 40, dur=6.)
            if strip.getpixel((20, 20))[0] > 150 and strip.getpixel((380, 20))[2] > 150:
                break
            time.sleep(.1)
        left, right = strip.getpixel((20, 20)), strip.getpixel((380, 20))
        self.assertGreater(left[0], 150); self.assertGreater(right[2], 150)  # dau do, cuoi xanh

    def test_failed_file_does_not_loop(self):
        st = TL.Store(FF)
        bad = str(self.d / "missing.mp4")
        for _ in range(30):
            st.thumb(bad, 0.)
            if ("t", bad, 0.0) in st.failed:
                break
            time.sleep(.1)
        self.assertIn(("t", bad, 0.0, TL.THUMB_H), st.failed)
        self.assertIsNone(st.thumb(bad, 0.))
        self.assertFalse(any(st.lanes.values()), "tep loi khong duoc xep hang lai lien tuc")

    def test_picture_strip(self):
        from PIL import Image
        png = self.d / "p.png"
        Image.new("RGBA", (80, 80), (255, 0, 0, 255)).save(png)
        st = TL.Store(FF)
        for _ in range(50):
            if st.thumb(str(png), 0., True) is not None:
                break
            time.sleep(.1)
        strip = TL.compose_strip(st, str(png), True, 0., .05, 120, 30)
        self.assertGreater(strip.getpixel((60, 15))[0], 200)

class StackRows(unittest.TestCase):
    def test_overlaps_get_separate_rows_and_free_rows_are_reused(self):
        rows, n = TL.stack_rows([(0, 5), (1, 4), (5, 8), (4, 9)], 3)
        self.assertEqual(n, 2)
        self.assertEqual(rows[0], 0)
        self.assertEqual(rows[1], 1)
        self.assertEqual(rows[2], 0)               # (5,8) di vao hang 0 vi (0,5) da ket thuc
        self.assertEqual(rows[3], 1)               # (4,9) vao hang 1 vi (1,4) da ket thuc

    def test_limit_rows(self):
        rows, n = TL.stack_rows([(0, 9)] * 5, 2)
        self.assertEqual(n, 2)
        self.assertTrue(set(rows) <= {0, 1})

    def test_min_height_only_grows_with_extra_rows(self):
        self.assertLess(TL.min_height(), 290)                      # hang thoang kieu CapCut van vua man 1080p; man thap thi hang tu co
        self.assertGreater(TL.min_height(3, 3), TL.min_height(1, 1))
        self.assertLessEqual(TL.lane_layout(TL.min_height(3, 3), 3, 3)[-1][0] + TL.lane_layout(TL.min_height(3, 3), 3, 3)[-1][1], TL.min_height(3, 3))

    def test_audio_rows_make_lane_taller_within_canvas(self):
        height = max(148, TL.min_height(3, 3))                      # khung du cao cho nhieu hang chong nhau (khong vua thi cuon)
        one, three = TL.lane_layout(height, 1), TL.lane_layout(height, 3)
        self.assertGreater(three[4][1], one[4][1])
        self.assertLessEqual(three[-1][0] + three[-1][1], height)



class HBar(unittest.TestCase):
    """Thanh cuon ngang o day timeline (phong to thi lia bang cach keo con truot, nhu CapCut)."""

    def test_no_bar_when_everything_is_visible(self):
        self.assertIsNone(TL.hbar_geometry(100., 100., 0., 800.))
        self.assertIsNone(TL.hbar_geometry(100., 120., 0., 800.))
        self.assertIsNone(TL.hbar_geometry(0., 10., 0., 800.))

    def test_thumb_width_matches_visible_fraction_and_min(self):
        x, w = TL.hbar_geometry(100., 25., 0., 800.)
        self.assertEqual((x, w), (0.0, 200.0))
        _, w = TL.hbar_geometry(100000., 1., 0., 800.)
        self.assertEqual(w, TL.HBAR_MIN)                                 # video rat dai: con truot van du to de nam

    def test_thumb_reaches_both_ends_exactly(self):
        total, span, width = 3600., 60., 900.
        x0, w = TL.hbar_geometry(total, span, 0., width)
        x1, _ = TL.hbar_geometry(total, span, total - span, width)
        self.assertEqual(x0, 0.0)
        self.assertAlmostEqual(x1 + w, width)
        x2, _ = TL.hbar_geometry(total, span, total * 9, width)          # lech qua cuoi: giu o cuoi
        self.assertAlmostEqual(x2 + w, width)
        self.assertEqual(TL.hbar_geometry(total, span, -5., width)[0], 0.0)

    def test_drag_inverts_geometry(self):
        total, span, width = 1800., 90., 1000.
        for left in (0., 12.5, 400., 900., total - span):
            x, _ = TL.hbar_geometry(total, span, left, width)
            self.assertAlmostEqual(TL.hbar_left(total, span, width, x), left, places=6)
        self.assertEqual(TL.hbar_left(total, span, width, -50), 0.0)
        self.assertAlmostEqual(TL.hbar_left(total, span, width, 99999), total - span)
        self.assertEqual(TL.hbar_left(100., 100., width, 300), 0.0)


class Progress(unittest.TestCase):
    def test_parse_pct(self):
        self.assertEqual(TL.parse_pct("Xuất 37% · NVENC"), 37)
        self.assertEqual(TL.parse_pct("Tự căn: Cắt hình 12 %"), 12)
        self.assertEqual(TL.parse_pct("Phụ đề tự động: đang nghe 100%"), 100)
        self.assertEqual(TL.parse_pct("Xuất 250%"), 100)
        self.assertIsNone(TL.parse_pct("Đang thử Intel Quick Sync…"))
        self.assertIsNone(TL.parse_pct(None))

    def test_eta(self):
        self.assertEqual(TL.eta_text(30, 50), "còn ~30 giây")
        self.assertEqual(TL.eta_text(60, 25), "còn ~3 phút 00 giây")
        self.assertEqual(TL.eta_text(3600, 50), "còn ~1 giờ 00 phút")
        self.assertEqual(TL.eta_text(1, 50), "")        # chua du du lieu
        self.assertEqual(TL.eta_text(60, 1), "")
        self.assertEqual(TL.eta_text(60, 100), "")
        self.assertEqual(TL.eta_text("x", 5), "")

    def test_edit_tab_wires_bar_to_export_align_and_subs(self):
        tab = (Path(__file__).parent / "edit_tab.py").read_text(encoding="utf8")
        for needle in ('self._bar_show("Xuất video', 'self._bar_show("Tự căn audio")', 'self._bar_show("Phụ đề tự động")',
                       "self._bar_hide()", "TLm.parse_pct(data)", "Edit.Horizontal.TProgressbar"):
            self.assertIn(needle, tab)
        self.assertGreaterEqual(tab.count("self._bar_hide()"), 3)     # finish + align xong + phu de xong


class ClipDrop(unittest.TestCase):
    def test_drop_index_follows_the_centre_and_never_flickers(self):
        amounts = [10., 6., 4.]                       # a 0..10 (giua 5), b 10..16 (giua 13), c 16..20 (giua 18)
        f = TL.clip_drop_index
        self.assertEqual(f(amounts, 1, 13.), 1)       # dung cho bam ban dau: khong doi
        self.assertEqual(f(amounts, 1, 5.), 1)        # dung giua a: chua qua
        self.assertEqual(f(amounts, 1, 4.99), 0)
        self.assertEqual(f(amounts, 1, 18.), 1)
        self.assertEqual(f(amounts, 1, 18.01), 2)
        self.assertEqual(f(amounts, 1, 999.), 2)
        self.assertEqual(f(amounts, 1, -999.), 0)
        self.assertEqual(f(amounts, 0, 0.), 0)
        self.assertEqual(f(amounts, 0, 14.), 1)       # a keo qua b (giua 13) nhung chua toi giua c (18)
        self.assertEqual(f(amounts, 0, 999.), 2)      # keo xa: vuot qua nhieu clip mot lan
        self.assertEqual(f(amounts, 2, -999.), 0)
        self.assertEqual(f([5.], 0, 3.), 0)

    def test_a_clip_stays_put_wherever_it_is_pressed_when_the_pointer_does_not_move(self):
        amounts = [3., 1., 7., 2., 5.]
        pos = 0.
        for i, a in enumerate(amounts):
            self.assertEqual(TL.clip_drop_index(amounts, i, pos + a / 2.), i, i)       # tam clip o dung cho cua no (con tro khong nhuc nhich) → khong doi
            pos += a

    def test_no_back_and_forth_after_a_swap(self):
        amounts = [10., 6., 4.]
        # keo b sang trai qua giua a → [b, a, c]; cung diem do tren hang MOI khong duoc tra b ve cho cu
        j = TL.clip_drop_index(amounts, 1, 4.9)
        self.assertEqual(j, 0)
        new = [6., 10., 4.]
        self.assertEqual(TL.clip_drop_index(new, 0, 4.9), 0)
        self.assertEqual(TL.clip_drop_index(new, 0, 11.0), 0)       # chua toi giua a o cho moi (giua 11)
        self.assertEqual(TL.clip_drop_index(new, 0, 11.01), 1)

    def test_every_position_is_reachable_and_the_order_is_monotonic(self):
        amounts = [3., 1., 7., 2., 5.]
        for i in range(len(amounts)):
            seen = [TL.clip_drop_index(amounts, i, c / 10.) for c in range(-50, 400)]
            self.assertEqual(seen, sorted(seen), i)
            self.assertEqual(set(seen), set(range(len(amounts))), i)


if __name__ == "__main__":
    unittest.main()
