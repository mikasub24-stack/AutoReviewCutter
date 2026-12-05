"""Xuat song song (edit_parallel): chia khoang + ghep phai cho ra DUNG cung hinh / tieng / do dai voi cach xuat mot lenh (render ffmpeg that, ma hoa CPU)."""
import json, os, shutil, struct, subprocess, sys, tempfile, unittest, wave
from pathlib import Path
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import edit_parallel as P
import edit_render as R

FF = shutil.which("ffmpeg")
FP = shutil.which("ffprobe")
if os.environ.get("AUTOSTUDIO_REQUIRE_FFMPEG") and not (FF and FP):
    raise RuntimeError("CI: ffmpeg/ffprobe not found on PATH, render tests would be skipped")

OPTS = dict(res="Theo khung hình", fps=30, codec="H.264", quality="Được đề xuất", audio="AAC 192 kbps", encoder="Chỉ CPU")


def clip(path, a, b, **kw):
    return dict(path=str(path), **{"in": float(a), "out": float(b)}, max=60., audio=True, **kw)


def text(t, a, b, **kw):
    return dict(kind="text", text=t, font="Be Vietnam Pro", font_file="@Be Vietnam Pro", look="Viền đen", start=a, end=b, x=.5, y=.8, size=.08, **kw)


class Pure(unittest.TestCase):
    def proj(self, **kw):
        p = dict(clips=[clip("/x/v.mp4", 0, 300)], audio=[], size="1920 × 1080", fps=30, source_gain=1, layers=[])
        p.update(kw)
        return p

    def test_bounds_cover_everything_on_frame_edges(self):
        for dur, fps, n in ((300., 30, 3), (10805.3, 30, 3), (999.9, 25, 2), (61., 60, 3)):
            b = P.bounds(dur, fps, n)
            self.assertEqual(len(b), n)
            self.assertEqual(b[0][0], 0.)
            self.assertEqual(b[-1][1], dur)
            for (a0, b0), (a1, b1) in zip(b, b[1:]):
                self.assertEqual(b0, a1)
                self.assertAlmostEqual(a1 * fps, round(a1 * fps), places=6)

    def test_slice_clips_follow_the_timeline(self):
        cs = [clip("/a", 10, 20), clip("/b", 0, 5), clip("/c", 100, 110)]            # 0-10, 10-15, 15-25
        r = R.slice_clips(cs, 8, 16)
        self.assertEqual([(c["path"], c["in"], c["out"]) for c in r], [("/a", 18., 20.), ("/b", 0., 5.), ("/c", 100., 101.)])
        self.assertEqual(sum(R.amount(c) for c in r), 8.)
        self.assertEqual(R.slice_clips(cs, 10, 15)[0]["path"], "/b")
        self.assertEqual(len(R.slice_clips(cs, 10, 15)), 1)

    def test_plan_only_for_safe_projects_on_gpu(self):
        p = self.proj()
        self.assertEqual(P.plan(p, OPTS, "nvenc", cores=16), 3)
        self.assertEqual(P.plan(p, OPTS, "nvenc", cores=6), 2)
        self.assertEqual(P.plan(p, OPTS, "nvenc", cores=2), 1)
        self.assertEqual(P.plan(p, OPTS, "cpu", cores=16), 1)                       # CPU da dung het nhan
        self.assertEqual(P.plan(self.proj(clips=[clip("/x/v.mp4", 0, 90)]), OPTS, "nvenc", cores=16), 1)   # qua ngan
        self.assertEqual(P.plan(p, None, "nvenc", cores=16), 1)
        base = [dict(kind="blur", start=0, end=300, x=.5, y=.9, w=.5, h=.1), text("a", 1, 2), dict(kind="image", path="/l.png", start=0, end=300, x=.5, y=.5, w=.1, h=.1)]
        self.assertEqual(P.plan(self.proj(layers=base), OPTS, "nvenc", cores=16), 3)
        for bad in (dict(kind="image", path="/l.png", start=0, end=300, x=.5, y=.5, w=.1, h=.1, anim_loop="Nhịp đập"),
                    dict(kind="image", path="/l.gif", start=0, end=300, x=.5, y=.5, w=.1, h=.1),
                    dict(kind="video", path="/v.mp4", start=0, end=30, x=.5, y=.5, w=.1, h=.1)):
            self.assertEqual(P.plan(self.proj(layers=base + [bad]), OPTS, "nvenc", cores=16), 1, bad)
        self.assertEqual(P.plan(self.proj(audio=[dict(path="/a.wav", start=0, end=400, gain=1)]), OPTS, "nvenc", cores=16), 1)      # duoi keo dai qua video
        self.assertEqual(P.plan(p, OPTS, "nvenc", cores=16, free=1 << 20), 1)                                           # thieu o dia
        self.assertEqual(P.plan(p, OPTS, "nvenc", cores=16, free=1 << 40), 3)
        self.assertEqual(P.plan(p, dict(OPTS, jobs=2), "cpu", cores=2), 2)                                              # ep so lenh (de thu)

    def test_clip_windows_cut_on_clip_edges_and_keep_every_clip_whole(self):
        cs = [clip("/c%d" % k, 0, 1.3 + k * .17) for k in range(11)]
        p = self.proj(clips=cs)
        w = P.clip_windows(p, 4)
        self.assertEqual(len(w), 3)
        self.assertEqual(w[0][0], 0.)
        self.assertAlmostEqual(w[-1][1], R.base_length(p), places=9)
        for (a0, b0), (a1, b1) in zip(w, w[1:]):
            self.assertEqual(b0, a1)
        got = [len(R.slice_clips(cs, a, b)) for a, b in w]
        self.assertEqual(got, [4, 4, 3])
        for (a, b), n in zip(w, (4, 4, 3)):                                   # moi cum la cac clip NGUYEN, khong clip nao bi cat doi
            self.assertAlmostEqual(sum(R.amount(c) for c in R.slice_clips(cs, a, b)), b - a, places=9)

    def test_need_chunks_only_above_the_limit(self):
        many = self.proj(clips=[clip("/c", 0, 1)] * 101)
        self.assertTrue(P.need_chunks(many))
        self.assertFalse(P.need_chunks(self.proj(clips=[clip("/c", 0, 1)] * 100)))
        self.assertTrue(P.need_chunks(self.proj(clips=[clip("/c", 0, 1)] * 5), dict(chunk_at=3)))
        self.assertEqual(P.chunk_jobs("cpu", cores=32), 1)
        self.assertEqual(P.chunk_jobs("nvenc", cores=32), 3)
        self.assertEqual(P.chunk_jobs("qsv", cores=4), 2)
        self.assertEqual(P.chunk_jobs("amf", cores=2), 1)

    def test_single_command_still_refuses_but_windows_do_not(self):
        import tempfile as tf
        many = self.proj(clips=[clip("/x/v%d.mp4" % k, 0, 2) for k in range(150)], layers=[text("a", 1, 2)])
        with tf.TemporaryDirectory() as td:
            td = Path(td)
            with self.assertRaises(ValueError):
                R.build("ffmpeg", many, td, "cpu", td / "o.mp4", OPTS)
            w = P.clip_windows(many, 30)
            self.assertEqual(len(w), 5)
            cmd = R.build("ffmpeg", many, td, "cpu", td / "o.mp4", OPTS, part="video", window=w[2], tag="_2")
            self.assertEqual(cmd.count("-i"), 30)
            self.assertTrue(len(" ".join(cmd)) < 6000)

    def test_audio_window_trims_layers_that_start_before_it(self):
        import tempfile as tf
        voices = [dict(kind="audio", path="/v1.wav", start=2., end=8., raw=6., gain=1., speed=1., pitch=False),
                  dict(kind="audio", path="/v2.wav", start=12., end=14., raw=2., gain=1., speed=1., pitch=False),
                  dict(kind="audio", path="/v3.wav", start=21., end=25., raw=4., gain=1., speed=1., pitch=False)]
        p = self.proj(clips=[clip("/x/v.mp4", 0, 30)], audio=voices)
        with tf.TemporaryDirectory() as td:
            td = Path(td)
            cmd = R.build("ffmpeg", p, td, "cpu", td / "a1.wav", OPTS, part="audio", window=(5., 15.), tag="_a1")
            g = (td / "graph_a1.txt").read_text()
            self.assertIn("atrim=start=3.000000", g)                         # v1 bat dau luc 2 giay, khoang bat dau luc 5 -> bo 3 giay dau
            self.assertIn("adelay=0:all=1[voice0]", g)
            self.assertIn("adelay=7000:all=1[voice1]", g)                    # v2 vao luc 12 = 7 giay sau dau khoang
            self.assertNotIn("voice2", g)                                    # v3 nam ngoai khoang
            self.assertIn("pcm_s16le", cmd)
            self.assertNotIn("aac", cmd)
            self.assertEqual(cmd.count("-i"), 3)                             # 1 clip + 2 giong (giong thu ba nam ngoai khoang)

    def test_no_length_cap_a_50_hour_project_still_builds(self):
        """Xuat khong gioi han do dai: ban dung 50 gio (clip, chu o cuoi, tieng) van dung duoc lenh, khong con tran 24 gio."""
        import tempfile as tf
        hours = 50 * 3600
        p = self.proj(clips=[clip("/x/v.mp4", 0, hours)], layers=[text("cuoi", hours - 10, hours - 2)])
        p["audio"] = [dict(kind="audio", path="/x/a.wav", start=hours - 100, end=hours - 50, raw=50., gain=1., speed=1., pitch=False)]
        with tf.TemporaryDirectory() as td:
            td = Path(td)
            cmd = R.build("ffmpeg", p, td, "cpu", td / "o.mp4", OPTS)
            self.assertIn("ffmpeg", cmd[0])
            ass = [f for f in td.iterdir() if f.suffix == ".ass"]
            self.assertTrue(ass)
            self.assertIn("49:59:50.00", ass[0].read_text(encoding="utf-8"))      # gio khong bi cat o 24

    def test_window_graph_shifts_time_and_keeps_only_nearby_layers(self):
        import tempfile as tf
        layers = [text("truoc", 1, 2), text("giua", 99, 105), text("sau", 290, 295), dict(kind="blur", start=0, end=300, x=.5, y=.9, w=.5, h=.1, strength=8)]
        p = self.proj(layers=layers)
        with tf.TemporaryDirectory() as td:
            td = Path(td)
            cmd = R.build("ffmpeg", p, td, "cpu", td / "o.mp4", OPTS, part="video", window=(100., 200.), tag="_1")
            g = (td / "graph_1.txt").read_text()
            self.assertIn("setpts=PTS+100.000000/TB", g)
            self.assertIn("setpts=PTS-STARTPTS[outt]", g)
            self.assertIn("ass=text_1.ass", g)
            self.assertNotIn("[outa]", g)
            self.assertNotIn("[b0]", g)
            ass = (td / "text_1.ass").read_text(encoding="utf-8")
            self.assertIn("giua", ass); self.assertNotIn("truoc", ass); self.assertNotIn("sau", ass)
            self.assertIn("between(t,0.000000,300.000000)", g)                             # che mo giu thoi gian tuyet doi (khong cat lai)
            self.assertEqual(cmd[cmd.index("-t") + 1], "100.000000")
            self.assertIn("-an", cmd)
            i = cmd.index("-ss"); self.assertEqual(cmd[i + 1], "99.999500")
            a = R.build("ffmpeg", p, td, "cpu", td / "a.m4a", OPTS, part="audio", tag="_a")
            ga = (td / "graph_a.txt").read_text()
            self.assertIn("[outa]", ga); self.assertNotIn("[v0]", ga); self.assertNotIn("ass=", ga)
            self.assertNotIn("-c:v", a); self.assertIn("aac", a)
            with self.assertRaises(ValueError):
                R.build("ffmpeg", p, td, "cpu", td / "o.mp4", OPTS, part="video", window=(100., 400.))


@unittest.skipUnless(FF and FP, "can ffmpeg + ffprobe")
class SameAsSingleCommand(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d = Path(tempfile.mkdtemp(prefix="par-"))
        d = cls.d
        subprocess.run([FF, "-y", "-loglevel", "error", "-f", "lavfi", "-i", "testsrc2=s=640x360:d=10:r=30", "-f", "lavfi", "-i", "sine=f=440:d=10", "-shortest", "-pix_fmt", "yuv420p", "-g", "30", str(d / "a.mp4")], check=True)
        subprocess.run([FF, "-y", "-loglevel", "error", "-f", "lavfi", "-i", "mandelbrot=s=640x360:r=30", "-f", "lavfi", "-i", "sine=f=220:d=12", "-t", "12", "-pix_fmt", "yuv420p", "-g", "30", str(d / "b.mp4")], check=True)
        subprocess.run([FF, "-y", "-loglevel", "error", "-f", "lavfi", "-i", "color=c=red:s=160x160", "-frames:v", "1", str(d / "logo.png")], check=True)
        with wave.open(str(d / "voice.wav"), "wb") as w:                                 # hai lop giong: mot cau nam vat qua diem chia
            w.setnchannels(1); w.setsampwidth(2); w.setframerate(24000)
            w.writeframes(b"".join(struct.pack("<h", int(9000 * ((i // 40) % 2 * 2 - 1))) for i in range(24000 * 3)))

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.d, ignore_errors=True)

    def project(self, voices=1):
        d = self.d
        layers = [dict(kind="blur", start=0, end=16, x=.5, y=.88, w=.7, h=.14, strength=12),
                  dict(kind="image", path=str(d / "logo.png"), start=1, end=15, x=.88, y=.2, w=.15, h=.25),
                  text("truoc", 2, 4), text("qua diem chia", 6.5, 9.5, anim_in="Mờ dần", anim_out="Mờ dần"), text("sau", 11, 14)]
        audio = [dict(kind="audio", path=str(d / "voice.wav"), start=6.0 + 3 * k, end=9.0 + 3 * k, raw=3., gain=1., speed=1., pitch=False) for k in range(voices)]
        return dict(clips=[clip(d / "a.mp4", 1, 8), clip(d / "b.mp4", 2, 11)], audio=audio, size="1920 × 1080", fps=30, source_gain=.5, layers=layers)

    def info(self, path):
        r = subprocess.run([FP, "-v", "error", "-count_frames", "-show_streams", "-show_format", "-of", "json", str(path)], capture_output=True, text=True)
        j = json.loads(r.stdout)
        v = next(s for s in j["streams"] if s["codec_type"] == "video")
        a = next((s for s in j["streams"] if s["codec_type"] == "audio"), None)
        return v, a, j["format"]

    def frame(self, path, t):
        import numpy as np
        from PIL import Image
        png = Path(path).with_suffix(".%s.png" % ("%.2f" % t).replace(".", "_"))
        subprocess.run([FF, "-y", "-loglevel", "error", "-ss", "%.3f" % t, "-i", str(path), "-frames:v", "1", str(png)], check=True)
        return np.asarray(Image.open(png).convert("RGB"), dtype=np.float32)

    def volume(self, path):
        r = subprocess.run([FF, "-hide_banner", "-i", str(path), "-vn", "-af", "volumedetect", "-f", "null", "-"], capture_output=True, text=True)
        import re
        return float(re.search(r"mean_volume: (-?[\d.]+) dB", r.stderr).group(1))

    def render_both(self, name, jobs, **kw):
        single = self.d / (name + "_single.mp4")
        multi = self.d / (name + "_multi.mp4")
        p = self.project(**kw)
        R.render(FF, p, single, auto=False, opts=dict(OPTS))
        with mock.patch.object(P, "plan", wraps=P.plan) as plan:
            R.render(FF, self.project(**kw), multi, auto=False, opts=dict(OPTS, jobs=jobs))
        return single, multi, plan

    def test_two_and_three_segments_match_single_command(self):
        import numpy as np
        for jobs in (2, 3):
            single, multi, plan = self.render_both("j%d" % jobs, jobs)
            self.assertEqual(plan.call_args.args[2], "cpu")
            v1, a1, f1 = self.info(single)
            v2, a2, f2 = self.info(multi)
            self.assertEqual(v2["nb_read_frames"], v1["nb_read_frames"], jobs)                    # dung so khung hinh
            self.assertEqual((v2["width"], v2["height"]), (v1["width"], v1["height"]))
            self.assertAlmostEqual(float(f2["duration"]), float(f1["duration"]), delta=.1)
            self.assertAlmostEqual(float(a2["duration"]), float(a1["duration"]), delta=.1)
            self.assertLess(abs(self.volume(multi) - self.volume(single)), 1.5, jobs)
            marks = (.5, 2.9, 3.0, 4.2, 5.0, 5.3, 8.0, 8.1, 9.9, 12.5, 15.7)
            for t in marks:
                a, b = self.frame(single, t), self.frame(multi, t)
                diff = float(np.abs(a - b).mean())
                self.assertLess(diff, 2.5, (jobs, t, diff))                                      # cung hinh, chu, logo, che mo
            blank = self.frame(single, 12.0)                                                      # khung khong co chu (chu «sau» 11-14 -> 12 co chu)
            on, off = self.frame(single, 8.0), self.frame(single, 10.2)
            self.assertGreater(float(np.abs(on - off).mean()), 3.0)                               # phep do co phan biet duoc co chu / khong chu

    def many_clip_project(self, voices=2):
        d = self.d
        a, b = d / "a.mp4", d / "b.mp4"
        spans = [(a, 1.0, 2.0), (b, 3.0, 3.0), (a, 4.0, 1.5), (b, 0.0, 2.5), (a, 6.0, 2.0), (b, 5.0, 3.0), (a, 0.0, 1.5)]
        cl = [clip(src, x, x + w) for src, x, w in spans]                                 # tong 2+3+1.5+2.5+2+3+1.5 = 15.5 giay, moi clip boi so 1/30 giay
        layers = [dict(kind="blur", start=0, end=15.5, x=.5, y=.88, w=.7, h=.14, strength=12),
                  dict(kind="image", path=str(d / "logo.png"), start=1, end=14, x=.88, y=.2, w=.15, h=.25),
                  text("truoc", 1, 3), text("qua ranh gioi cum", 4.2, 8.8, anim_in="Mờ dần", anim_out="Mờ dần"), text("sau", 11, 14)]
        audio = [dict(kind="audio", path=str(d / "voice.wav"), start=4.0 + 3 * k, end=7.0 + 3 * k, raw=3., gain=1., speed=1., pitch=False) for k in range(voices)]
        return dict(clips=cl, audio=audio, size="1920 × 1080", fps=30, source_gain=.5, layers=layers)

    def test_many_clips_chunked_export_matches_single_command(self):
        import numpy as np
        single = self.d / "many_single.mp4"
        chunked = self.d / "many_chunked.mp4"
        R.render(FF, self.many_clip_project(), single, auto=False, opts=dict(OPTS))
        msgs = []
        with mock.patch.object(P, "render", wraps=P.render) as pr:
            R.render(FF, self.many_clip_project(), chunked, auto=False, notify=msgs.append, opts=dict(OPTS, chunk_at=3, chunk_clips=2, jobs=2))
        self.assertEqual(len(pr.call_args.kwargs["windows"]), 4)                              # 7 clip / 2 = 4 cum
        v1, a1, f1 = self.info(single)
        v2, a2, f2 = self.info(chunked)
        self.assertEqual(v2["nb_read_frames"], v1["nb_read_frames"])
        self.assertEqual((v2["width"], v2["height"]), (v1["width"], v1["height"]))
        self.assertAlmostEqual(float(f2["duration"]), float(f1["duration"]), delta=.1)
        self.assertAlmostEqual(float(a2["duration"]), float(a1["duration"]), delta=.1)
        self.assertLess(abs(self.volume(chunked) - self.volume(single)), 1.5)
        for t in (.5, 1.5, 2.9, 3.1, 5.0, 6.4, 7.9, 9.5, 11.5, 13.0, 15.0):
            diff = float(np.abs(self.frame(single, t) - self.frame(chunked, t)).mean())
            self.assertLess(diff, 2.5, (t, diff))                                                 # cung hinh, chu qua ranh gioi cum, logo, che mo
        self.assertTrue(any("đoạn" in m for m in msgs), msgs[-4:])
        self.assertTrue(any(m.startswith("Xuất ") and "%" in m for m in msgs))

    def test_many_clips_chunked_without_audio_and_one_at_a_time(self):
        out = self.d / "many_mute.mp4"
        R.render(FF, self.many_clip_project(), out, auto=False, opts=dict(OPTS, chunk_at=3, chunk_clips=3, audio="Không âm thanh"))
        v, a, f = self.info(out)
        self.assertIsNone(a)
        self.assertEqual(v["nb_read_frames"], "465")
        self.assertAlmostEqual(float(f["duration"]), 15.5, delta=.1)

    def test_many_clips_with_overlay_video_and_gif_use_two_passes_and_still_export(self):
        import numpy as np
        d = self.d
        subprocess.run([FF, "-y", "-loglevel", "error", "-f", "lavfi", "-i", "testsrc=s=96x96:d=1:r=10", str(d / "pulse.gif")], check=True)
        extra = [dict(kind="video", path=str(d / "a.mp4"), start=0.5, end=4.5, x=.5, y=.5, w=.3, h=.3, **{"in": 0.}),
                 dict(kind="image", path=str(d / "pulse.gif"), start=6, end=10, x=.2, y=.2, w=.15, h=.15)]
        p1, p2 = self.many_clip_project(), self.many_clip_project()
        p1["layers"] += extra
        p2["layers"] += extra
        self.assertFalse(P.layers_ok(p1))
        single = self.d / "two_single.mp4"
        two = self.d / "two_pass.mp4"
        R.render(FF, p1, single, auto=False, opts=dict(OPTS))
        msgs = []
        R.render(FF, p2, two, auto=False, notify=msgs.append, opts=dict(OPTS, chunk_at=3, chunk_clips=2))
        v1, a1, f1 = self.info(single)
        v2, a2, f2 = self.info(two)
        self.assertAlmostEqual(float(f2["duration"]), float(f1["duration"]), delta=.15)
        self.assertAlmostEqual(int(v2["nb_read_frames"]), int(v1["nb_read_frames"]), delta=3)
        self.assertIsNotNone(a2)
        for t in (1.0, 2.5, 4.0, 7.0, 9.0, 13.0):
            diff = float(np.abs(self.frame(single, t) - self.frame(two, t)).mean())
            self.assertLess(diff, 4.0, (t, diff))                                              # video chong, GIF, chu, logo dung cho (qua mot lan ma hoa trung gian chat luong cao)
        self.assertTrue(any("dựng hình đoạn" in m for m in msgs), msgs[:6])
        pcts = [int(m.split("%")[0].split()[-1]) for m in msgs if m.startswith("Xuất ") and "%" in m]
        self.assertTrue(pcts and max(pcts) >= 46 and all(0 <= x <= 99 for x in pcts), pcts[-5:])

    def test_many_clips_chunked_cancel(self):
        import threading
        ev = threading.Event(); ev.set()
        with self.assertRaises(InterruptedError):
            R.render(FF, self.many_clip_project(), self.d / "many_cancel.mp4", auto=False, cancel=ev, opts=dict(OPTS, chunk_at=3, chunk_clips=2))
        self.assertFalse((self.d / "many_cancel.mp4").exists())

    def test_failure_falls_back_to_single_command(self):
        out = self.d / "fallback.mp4"
        with mock.patch.object(P, "render", side_effect=P.ParallelFailed("gia lap loi")):
            enc, sec = R.render(FF, self.project(), out, auto=False, opts=dict(OPTS, jobs=2))
        self.assertEqual(enc, "cpu")
        v, a, f = self.info(out)
        self.assertAlmostEqual(float(f["duration"]), 16., delta=.2)

    def test_cancel_stops_everything(self):
        import threading
        ev = threading.Event(); ev.set()
        with self.assertRaises(InterruptedError):
            R.render(FF, self.project(), self.d / "cancel.mp4", auto=False, cancel=ev, opts=dict(OPTS, jobs=2))
        self.assertFalse((self.d / "cancel.mp4").exists())

    def test_many_voices_are_premixed_while_video_renders(self):
        import edit_premix
        p = self.project(voices=3)
        with mock.patch.object(edit_premix, "DIRECT_MAX", 1):
            out = self.d / "voices.mp4"
            msgs = []
            R.render(FF, p, out, auto=False, notify=msgs.append, opts=dict(OPTS, jobs=2))
        v, a, f = self.info(out)
        self.assertIsNotNone(a)
        self.assertAlmostEqual(float(f["duration"]), 16., delta=.2)
        self.assertTrue(any("×2" in m for m in msgs), msgs[-5:])
        self.assertTrue(any(m.startswith("Xuất ") and "%" in m for m in msgs))
        self.assertGreater(self.volume(out), -60)

    def test_no_audio_option(self):
        out = self.d / "mute.mp4"
        R.render(FF, self.project(), out, auto=False, opts=dict(OPTS, jobs=2, audio="Không âm thanh"))
        v, a, f = self.info(out)
        self.assertIsNone(a)
        self.assertAlmostEqual(float(f["duration"]), 16., delta=.2)

    @unittest.skipUnless(FF and "libx265" in subprocess.run([FF or "ffmpeg", "-hide_banner", "-encoders"], capture_output=True, text=True).stdout, "can libx265")
    def test_hevc_keeps_hvc1_tag(self):
        out = self.d / "hevc.mp4"
        R.render(FF, self.project(), out, auto=False, opts=dict(OPTS, jobs=2, codec="HEVC (H.265)", res="720P"))
        v, a, f = self.info(out)
        self.assertEqual(v["codec_name"], "hevc")
        self.assertEqual(v["codec_tag_string"], "hvc1")
        self.assertEqual(v["nb_read_frames"], "480")

    def test_mov_output(self):
        out = self.d / "x.mov"
        R.render(FF, self.project(), out, auto=False, opts=dict(OPTS, jobs=2, res="480P"))
        v, a, f = self.info(out)
        self.assertEqual(v["nb_read_frames"], "480")
        self.assertIsNotNone(a)


if __name__ == "__main__":
    unittest.main()
