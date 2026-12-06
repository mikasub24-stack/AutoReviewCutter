# -*- coding: utf-8 -*-
"""Toc do clip hinh trong Edit (0,1x-4x): cat / tach, thoi luong tren timeline, xuat that bang ffmpeg (hinh dung cho, tieng giu cao do),
xuat tung khoang song song, Tu can khong dung lai hinh. Hinh kiem tra la dai sang tang theo thoi gian (do sang = giay nguon) nen do duoc dung khung nao."""
import copy, os, shutil, subprocess, sys, tempfile, unittest
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from PIL import Image
import edit_render as R
import edit_align as A

FF = shutil.which("ffmpeg")
if os.environ.get("AUTOSTUDIO_REQUIRE_FFMPEG") and not FF:
    raise RuntimeError("CI: ffmpeg not found on PATH, speed tests would be skipped")
SRC_SEC = 20.


def series(path):
    """Do sang trung binh (gray, 16x9) cua TUNG khung -> mang numpy."""
    raw = subprocess.run([FF, "-v", "error", "-i", str(path), "-vf", "scale=16:9,format=gray", "-f", "rawvideo", "-"], capture_output=True, timeout=120, check=True).stdout
    return np.frombuffer(raw, np.uint8).reshape(-1, 144).mean(1)


def clip(path, a, b, speed=None, audio=True):
    c = dict(path=str(path), **{"in": float(a), "out": float(b)}, max=SRC_SEC, audio=audio)
    if speed is not None:
        c["speed"] = speed
    return c


def proj(clips, fps=25, audio=(), layers=()):
    return dict(clips=clips, audio=list(audio), layers=list(layers), size="1280 × 720", fps=fps, source_gain=1.0)


class Pure(unittest.TestCase):
    def test_amount_is_timeline_length(self):
        c = clip("/x/a.mp4", 10, 20)
        self.assertEqual(R.amount(c), 10.)
        self.assertEqual(R.amount(dict(c, speed=.5)), 20.)
        self.assertEqual(R.amount(dict(c, speed=2)), 5.)
        self.assertEqual(R.src_amount(dict(c, speed=.5)), 10.)

    def test_range_is_clamped_and_pictures_ignore_speed(self):
        self.assertEqual(R.clip_speed(dict(path="a.mp4", speed=.01)), R.SPEED_MIN)
        self.assertEqual(R.clip_speed(dict(path="a.mp4", speed=99)), R.SPEED_MAX)
        self.assertEqual(R.clip_speed(dict(path="a.png", speed=.5)), 1.)
        self.assertEqual(R.clip_speed(dict(path="a.mp4")), 1.)

    def test_cut_uses_timeline_time(self):
        clips = [clip("/x/a.mp4", 10, 20, .5), clip("/x/a.mp4", 0, 5)]          # 20 s + 5 s tren timeline
        new, sel, ph = R.cut_clip(clips, 0, 8., "split", 25)
        self.assertEqual([(c["in"], c["out"]) for c in new[:2]], [(10, 14), (14, 20)])        # 8 s timeline = 4 s nguon
        self.assertEqual([R.amount(c) for c in new[:2]], [8., 12.])
        self.assertEqual((sel, ph), (1, 8.))
        head, _, _ = R.cut_clip(clips, 0, 8., "head", 25)
        self.assertEqual((head[0]["in"], head[0]["out"], R.amount(head[0])), (14, 20, 12.))
        tail, _, ph2 = R.cut_clip(clips, 0, 8., "tail", 25)
        self.assertEqual((tail[0]["in"], tail[0]["out"], ph2), (10, 14, 8.))
        with self.assertRaises(ValueError):
            R.cut_clip(clips, 0, .02, "split", 25)                             # sat mep (tinh theo timeline)

    def test_slice_clips_keeps_speed_and_maps_back_to_source(self):
        clips = [clip("/x/a.mp4", 10, 20, .5), clip("/x/a.mp4", 0, 5)]
        sl = R.slice_clips(clips, 5., 25.)
        self.assertEqual([(c["in"], c["out"], c.get("speed")) for c in sl], [(12.5, 20, .5), (0, 5, None)])
        self.assertEqual([R.amount(c) for c in sl], [15., 5.])

    def test_tempo_chain(self):
        self.assertEqual(R.tempo_chain(1), "")
        self.assertEqual(R.tempo_chain(.5), ",atempo=0.500000")
        self.assertEqual(R.tempo_chain(.25), ",atempo=0.5,atempo=0.500000")
        c = R.tempo_chain(.1)                                                 # 0,5 x 0,5 x 0,5 x 0,8 = 0,1 (moi bo loc chi an toan 0,5..2)
        self.assertEqual(c, ",atempo=0.5,atempo=0.5,atempo=0.5,atempo=0.800000")
        self.assertEqual(R.tempo_chain(4), ",atempo=2.0,atempo=2.000000")

    def test_graph_unchanged_at_normal_speed(self):
        with tempfile.TemporaryDirectory() as d:
            p = proj([clip("/x/a.mp4", 0, 5)])
            R.build("ffmpeg", p, Path(d), "cpu", Path(d) / "o.mp4")
            g = (Path(d) / "graph.txt").read_text()
            self.assertNotIn("PTS-STARTPTS)/", g)
            self.assertNotIn("atempo", g)

    def test_snap_points_follow_timeline_length(self):
        import edit_timeline as TLm
        pts = TLm.snap_points(proj([clip("/x/a.mp4", 0, 10, .5), clip("/x/a.mp4", 0, 4)]), playhead=None, auto=False)
        self.assertEqual(pts, [0., 20., 24.])


@unittest.skipUnless(FF, "can ffmpeg")
class Rendered(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d = Path(tempfile.mkdtemp(prefix="spd-"))
        cls.src = cls.d / "ramp.mp4"
        # do sang Y cua khung = 30 + 10 * giay nguon (0..20 s -> 30..230, trong khoang "tv" 16..235) ; tieng 440 Hz
        subprocess.run([FF, "-y", "-v", "error", "-f", "lavfi", "-i", "color=c=black:s=128x72:r=25:d=%g,geq=lum='30+T*10':cb=128:cr=128" % SRC_SEC,
                        "-f", "lavfi", "-i", "sine=frequency=440:sample_rate=48000", "-t", str(SRC_SEC), "-c:v", "libx264", "-crf", "10", "-pix_fmt", "yuv420p",
                        "-g", "5", "-c:a", "aac", "-shortest", str(cls.src)], check=True, timeout=90)
        # hieu chuan: ffmpeg doi khoang sang cua tep khong gan nhan range (ca ffmpeg tran, khong rieng Edit) -> do tuong quan do sang nguon -> xuat bang mot lan xuat 1x
        cls.src_tab = series(cls.src)
        out = cls.d / "cal.mp4"
        R.render(FF, proj([clip(cls.src, 0, 8)]), out, auto=False)
        o = series(out)
        cls.cal = tuple(np.polyfit(cls.src_tab[:len(o)], o, 1))

    def render(self, p, name="o.mp4", **kw):
        out = self.d / name
        out.unlink(missing_ok=True)
        R.render(FF, p, out, auto=False, **kw)
        return out

    def luma_at(self, video, t):
        raw = subprocess.run([FF, "-v", "error", "-ss", "%.4f" % t, "-i", str(video), "-frames:v", "1", "-vf", "scale=16:9,format=gray", "-f", "rawvideo", "-"],
                             capture_output=True, timeout=30, check=True).stdout
        return float(np.frombuffer(raw, np.uint8).mean())

    def src_time_of(self, video, t):
        """Giay nguon cua khung o giay t cua video xuat (qua duong chuan do sang da hieu chuan o setUpClass)."""
        a, b = self.cal
        g = (self.luma_at(video, t) - b) / a
        return float(np.interp(g, self.src_tab, np.arange(len(self.src_tab)) / 25.))

    def test_each_speed_maps_the_right_source_frames(self):
        # timeline: 0-4 s nguyen goc (nguon 0-4) | 4-8 s cham 0.5x (nguon 4-6) | 8-10 s nhanh 2x (nguon 6-10) | 10-20 s cham 0.25x?? khong: nguon 10-12 cham .2x = 10 s
        clips = [clip(self.src, 0, 4), clip(self.src, 4, 6, .5), clip(self.src, 6, 10, 2), clip(self.src, 10, 12, .2)]
        p = proj(clips)
        want = sum(R.amount(c) for c in clips)
        self.assertAlmostEqual(want, 4 + 4 + 2 + 10)
        out = self.render(p)
        info = R.probe(FF, out)
        self.assertAlmostEqual(info["dur"], want, delta=.12)
        for t_out, t_src in ((1., 1.), (3.5, 3.5), (5., 4.5), (7., 5.5), (8.5, 7.0), (9.5, 9.0), (12., 10.4), (18., 11.6)):
            self.assertAlmostEqual(self.src_time_of(out, t_out), t_src, delta=.35, msg="giay %.1f" % t_out)

    def test_audio_keeps_pitch_and_length_when_slowed(self):
        clips = [clip(self.src, 0, 3), clip(self.src, 3, 7, .5), clip(self.src, 7, 8, .1)]
        out = self.render(proj(clips))
        want = 3 + 8 + 10
        raw = subprocess.run([FF, "-v", "error", "-i", str(out), "-vn", "-ac", "1", "-ar", "16000", "-f", "s16le", "-"], capture_output=True, timeout=60, check=True).stdout
        a = np.frombuffer(raw, np.int16).astype(np.float32)
        self.assertAlmostEqual(len(a) / 16000., want, delta=.25)
        for t0, t1 in ((3.5, 10.5), (12., 20.)):                                 # doan cham 0,5x va 0,1x van la 440 Hz (atempo giu cao do)
            seg = a[int(t0 * 16000):int(t1 * 16000)]
            seg = seg * np.hanning(len(seg))
            f = np.argmax(np.abs(np.fft.rfft(seg))) * 16000. / len(seg)
            self.assertAlmostEqual(f, 440., delta=6, msg="%s-%s" % (t0, t1))
            self.assertGreater(float(np.abs(seg).max()), 200)                    # co tieng that

    def test_many_pieces_do_not_drift(self):
        # 120 doan nho do dai le (khong tron khung) moi doan co toc do rieng -> tong thoi luong xuat phai bam sat tong tren timeline
        rng = np.random.default_rng(7)
        clips, pos = [], 0.
        for k in range(120):
            n = float(rng.uniform(.13, .31))
            sp = float(rng.choice([.5, .7, 1., 1., 1.3]))
            if pos + n > SRC_SEC - .1:
                pos = 0.
            clips.append(clip(self.src, pos, pos + n, None if sp == 1. else sp))
            pos += n
        want = sum(R.amount(c) for c in clips)
        out = self.render(proj(clips))
        info = R.probe(FF, out)
        self.assertAlmostEqual(info["dur"], want, delta=max(.25, want * .01), msg="tong mong doi %.2f" % want)

    def test_parallel_windows_match_full_render(self):
        clips = [clip(self.src, 0, 4), clip(self.src, 4, 6, .5), clip(self.src, 6, 10, 2), clip(self.src, 10, 12, .4)]
        p = proj(clips)
        total = R.length(p)
        with tempfile.TemporaryDirectory() as t:
            out = Path(t) / "w.mp4"
            cmd = R.build(FF, p, Path(t), "cpu", out, {"fps": 25, "audio": "AAC 192 kbps"}, part="video", window=(5., 12.), tag="_w")
            subprocess.run(cmd, cwd=t, check=True, timeout=120, capture_output=True)
            info = R.probe(FF, out)
            self.assertAlmostEqual(info["dur"], 7., delta=.12)
            full = self.render(p)
            for t_in_win in (.5, 3., 6.):
                self.assertAlmostEqual(self.luma_at(out, t_in_win), self.luma_at(full, 5. + t_in_win), delta=6)
        self.assertGreater(total, 12)

    def test_audio_only_window_and_listen_mix(self):
        clips = [clip(self.src, 0, 4), clip(self.src, 4, 8, .5)]
        p = proj(clips)
        with tempfile.TemporaryDirectory() as t:
            wav = Path(t) / "l.wav"
            R.mix_audio(FF, p, wav, start=2., span=8.)
            info = R.probe(FF, wav)
            self.assertAlmostEqual(info["dur"], 8., delta=.2)


@unittest.skipUnless(FF, "can ffmpeg")
class Flip(unittest.TestCase):
    """Lat ngang (soi guong) clip: hinh xuat ra doi xung qua truc doc; tieng khong doi; tach clip giu lat; xuat tung khoang cung lat."""

    @classmethod
    def setUpClass(cls):
        cls.d = Path(tempfile.mkdtemp(prefix="flip-"))
        cls.src = cls.d / "grad.mp4"
        # do sang tang tu trai sang phai (30 + 1.4 * x), khong doi theo thoi gian
        subprocess.run([FF, "-y", "-v", "error", "-f", "lavfi", "-i", "color=c=black:s=128x72:r=25:d=6,geq=lum='30+X*1.4':cb=128:cr=128", "-f", "lavfi", "-i",
                        "sine=frequency=300:sample_rate=48000", "-t", "6", "-c:v", "libx264", "-crf", "10", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", str(cls.src)], check=True, timeout=60)

    def halves(self, video, t=1.):
        raw = subprocess.run([FF, "-v", "error", "-ss", "%.3f" % t, "-i", str(video), "-frames:v", "1", "-vf", "scale=32:18,format=gray", "-f", "rawvideo", "-"],
                             capture_output=True, timeout=30, check=True).stdout
        a = np.frombuffer(raw, np.uint8).reshape(18, 32).astype(float)
        return a[:, :16].mean(), a[:, 16:].mean(), a

    def render(self, clips, name):
        out = self.d / name
        R.render(FF, proj(clips), out, auto=False)
        return out

    def test_flip_mirrors_the_picture_and_keeps_length_and_sound(self):
        plain = self.render([clip(self.src, 0, 4)], "plain.mp4")
        flipped = self.render([clip(self.src, 0, 4) | {"flip": "h"}], "flip.mp4")
        l0, r0, a0 = self.halves(plain)
        l1, r1, a1 = self.halves(flipped)
        self.assertLess(l0, r0 - 20)                                       # goc: trai toi, phai sang
        self.assertGreater(l1, r1 + 20)                                    # lat: trai sang, phai toi
        self.assertLess(float(np.abs(a1 - a0[:, ::-1]).mean()), 6)         # dung la anh guong cua ban goc
        self.assertAlmostEqual(R.probe(FF, flipped)["dur"], R.probe(FF, plain)["dur"], delta=.05)
        self.assertTrue(R.probe(FF, flipped)["audio"])

    def test_only_the_flipped_clip_changes(self):
        out = self.render([clip(self.src, 0, 2), clip(self.src, 2, 4) | {"flip": "h"}, clip(self.src, 4, 6)], "mix.mp4")
        for t, flipped in ((.8, False), (2.8, True), (5., False)):
            l, r, _ = self.halves(out, t)
            self.assertEqual(l > r, flipped, "giay %.1f" % t)

    def test_vertical_flip_and_both(self):
        pic = self.d / "v.png"
        a = np.zeros((72, 128, 3), np.uint8)
        a[:36] = 220                                                        # nua tren sang, nua duoi toi
        Image.fromarray(a).save(pic)
        for flip, top_bright in (("", True), ("v", False)):
            out = self.d / ("v%s.mp4" % flip)
            R.render(FF, proj([dict(path=str(pic), **{"in": 0., "out": 2.}, max=3600., audio=False) | ({"flip": flip} if flip else {})]), out, auto=False)
            _, _, g = self.halves(out, .5)
            self.assertEqual(g[:9].mean() > g[9:].mean(), top_bright, flip)

    def test_split_keeps_flip_and_window_export_matches(self):
        clips = [clip(self.src, 0, 6) | {"flip": "h"}]
        new, _, _ = R.cut_clip(clips, 0, 3., "split", 25)
        self.assertEqual([c["flip"] for c in new], ["h", "h"])
        p = proj(new)
        with tempfile.TemporaryDirectory() as t:
            out = Path(t) / "w.mp4"
            cmd = R.build(FF, p, Path(t), "cpu", out, {"fps": 25, "audio": "AAC 192 kbps"}, part="video", window=(2., 5.), tag="_w")
            subprocess.run(cmd, cwd=t, check=True, timeout=120, capture_output=True)
            l, r, _ = self.halves(out, 1.)
            self.assertGreater(l, r + 20)

    def test_flip_of_a_slowed_clip(self):
        out = self.render([clip(self.src, 0, 2, .5) | {"flip": "h"}], "slowflip.mp4")
        self.assertAlmostEqual(R.probe(FF, out)["dur"], 4., delta=.12)
        l, r, _ = self.halves(out, 2.)
        self.assertGreater(l, r + 20)


@unittest.skipUnless(FF, "can ffmpeg")
class AlignWithoutRender(unittest.TestCase):
    """Tu can: khong tao tep hinh moi; xuat ra dung khop chu / giong nhu ban dung cu (hinh keo cham theo ke hoach)."""

    @classmethod
    def setUpClass(cls):
        Rendered.setUpClass.__func__(cls)
        for n, dur in (("c1", 2.6), ("c2", 1.0), ("c3", .8)):
            subprocess.run([FF, "-y", "-v", "error", "-f", "lavfi", "-i", "sine=frequency=500:sample_rate=48000", "-t", str(dur), str(cls.d / (n + ".wav"))], check=True, timeout=30)

    def make(self):
        def v(path, start, dur, cue):
            return dict(kind="audio", path=str(path), start=start, end=start + dur, raw=dur, gain=1., speed=1., pitch=False, cue=cue)
        audio = [v(self.d / "c1.wav", 1., 2.6, 1), v(self.d / "c2.wav", 2., 1., 2), v(self.d / "c3.wav", 5., .8, 3)]
        layers = [dict(kind="text", text=t, start=s, end=e, x=.5, y=.86, font="Be Vietnam Pro", size=.05, cue=c) for t, s, e, c in (("a", 1., 2., 1), ("b", 2., 3., 2), ("c", 5., 5.8, 3))]
        return proj([clip(self.src, 0, 8, audio=False)], audio=audio, layers=layers)

    def test_no_file_written_and_picture_follows_plan(self):
        p = self.make()
        folder = self.d / "aligned"
        new, rep = A.align(p, FF, str(folder), .1)
        self.assertFalse(folder.exists() and any(folder.iterdir()))
        self.assertFalse(rep["rendered"])
        out = self.d / "al.mp4"
        R.render(FF, new, out, auto=False)
        info = R.probe(FF, out)
        self.assertAlmostEqual(info["dur"], rep["new"], delta=.25)
        # moi doan nguon phai nam dung cho: do sang tai giay xuat t = giay nguon quy ra tu clip chua t
        pos = 0.
        for c in new["clips"]:
            d = R.amount(c)
            if d > .6:
                t_out = pos + d / 2.
                t_src = c["in"] + (d / 2.) * R.clip_speed(c)
                self.assertAlmostEqual(self.src_time_of(out, t_out), t_src, delta=.4, msg="clip tai %.2f" % pos)
            pos += d

    luma_at = Rendered.luma_at
    src_time_of = Rendered.src_time_of


if __name__ == "__main__":
    unittest.main()
