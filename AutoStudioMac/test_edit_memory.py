"""Xuat Edit voi nguon AV1 / 4K, nhieu clip: RAM moi lenh, giam cum clip khi thieu RAM, thu lai khi loi giai ma (log that cua nguoi dung: nvenc / qsv / amf / cpu deu hong)."""
import os, shutil, subprocess, sys, tempfile, unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import edit_parallel as P
import edit_render as R

FF = shutil.which("ffmpeg")
FP = shutil.which("ffprobe")

# nguyen van mot doan log that: cum clip AV1, het RAM o bo giai ma
REAL_LOG = ("[vist#2:0/av1 @ 000001c71b330cc0] [dec:libdav1d @ 000001c71b5180] Error submitting packet to decoder: Cannot allocate memory\n"
            "[fc#0 @ 000001c0fcc08f40] Error requesting a frame from the filtergraph: Invalid data found when processing input\n")


class Plan(unittest.TestCase):
    def test_cost_orders_by_codec_size_and_bit_depth(self):
        uhd = P.input_cost_mb({"size": (3840, 2160), "deep": True, "vcodec": "av1"})
        hd_av1 = P.input_cost_mb({"size": (1920, 1080), "deep": False, "vcodec": "av1"})
        hd_264 = P.input_cost_mb({"size": (1920, 1080), "deep": False, "vcodec": "h264"})
        self.assertGreater(uhd, 3 * hd_av1)                                    # 4K 10 bit gap nhieu lan 1080p
        self.assertGreater(hd_av1, hd_264)                                     # AV1 giu nhieu khung hon H.264
        self.assertGreater(P.input_cost_mb(None), 0)                           # khong biet nguon: coi nhu 1080p

    def test_plan_shrinks_clips_first_then_jobs_when_ram_is_short(self):
        uhd = P.input_cost_mb({"size": (3840, 2160), "deep": True, "vcodec": "av1"})
        per, jobs = P.memory_plan("ffmpeg", {"clips": []}, 3, ram=(8., 7.), cost=uhd)
        self.assertEqual(jobs, 3)
        self.assertTrue(P.MIN_PER <= per < P.CHUNK_CLIPS)                      # 4K AV1 tren may 8 GB: cum nho, van 3 lenh
        per2, jobs2 = P.memory_plan("ffmpeg", {"clips": []}, 6, ram=(8., 3.), cost=uhd)
        self.assertLess(jobs2, 6)                                              # con it RAM hon nua: giam ca so lenh
        self.assertGreaterEqual(per2, 2)
        hd = P.input_cost_mb({"size": (1920, 1080), "deep": False, "vcodec": "h264"})
        self.assertEqual(P.memory_plan("ffmpeg", {"clips": []}, 3, ram=(32., 24.), cost=hd), (P.CHUNK_CLIPS, 3))   # du RAM: giu mac dinh
        with mock.patch.object(P, "ram_gb", return_value=None):
            self.assertEqual(P.memory_plan("ffmpeg", {"clips": []}, 3), (P.CHUNK_CLIPS, 3))                       # khong doc duoc RAM: giu mac dinh

    def test_more_free_ram_never_gives_fewer_inputs_open_at_once(self):
        uhd = P.input_cost_mb({"size": (3840, 2160), "deep": True, "vcodec": "av1"})
        last = 0
        for avail in (2., 4., 8., 16., 32.):
            per, jobs = P.memory_plan("ffmpeg", {"clips": []}, 3, ram=(avail + 2, avail), cost=uhd)
            self.assertGreaterEqual(per * jobs, last)                          # tong dau vao mo cung luc tang theo RAM
            self.assertLessEqual(per * jobs * uhd, min(avail, (avail + 2) * .75) * 1024 * P.RAM_SHARE + P.MIN_PER * uhd)   # va khong vuot ngan sach RAM
            last = per * jobs

    def test_single_command_limit_follows_ram(self):
        p = {"clips": [{"path": "/x/a.mp4"}] * 40}
        uhd = P.input_cost_mb({"size": (3840, 2160), "deep": True, "vcodec": "av1"})
        with mock.patch.object(P, "ram_gb", return_value=(8., 7.)), mock.patch.object(P, "source_cost_mb", return_value=uhd):
            self.assertTrue(P.need_chunks(p, {}, "ffmpeg"))                    # 40 clip 4K AV1 trong mot lenh: khong du RAM -> chia cum
            self.assertFalse(P.need_chunks({"clips": p["clips"][:5]}, {}, "ffmpeg"))
        with mock.patch.object(P, "ram_gb", return_value=(64., 60.)), mock.patch.object(P, "source_cost_mb", return_value=60.):
            self.assertFalse(P.need_chunks(p, {}, "ffmpeg"))                   # nhieu RAM, nguon nhe: nguyen mot lenh
        with mock.patch.object(P, "ram_gb", return_value=None):
            self.assertFalse(P.need_chunks(p, {}, "ffmpeg"))                   # khong doc duoc RAM: gioi han cu
        self.assertTrue(P.need_chunks(p, dict(chunk_at=10), "ffmpeg"))         # nguoi dung tu dat: giu nguyen

    def test_decode_trouble_matches_the_real_log_but_not_a_refused_card(self):
        self.assertTrue(P.decode_trouble(REAL_LOG))
        self.assertTrue(P.decode_trouble("Error while decoding stream #0:0: Invalid data found when processing input"))
        self.assertFalse(P.decode_trouble("[h264_nvenc @ 0x1] OpenEncodeSessionEx failed: out of memory (10)"))   # card tu choi: la viec cua bo ma hoa
        self.assertFalse(P.decode_trouble("Unknown encoder 'h264_qsv'"))


@unittest.skipUnless(FF and FP, "can ffmpeg + ffprobe")
class Probe(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d = Path(tempfile.mkdtemp(prefix="mem-"))
        subprocess.run([FF, "-y", "-loglevel", "error", "-f", "lavfi", "-i", "testsrc2=s=640x360:d=2:r=30", "-pix_fmt", "yuv420p", str(cls.d / "h.mp4")], check=True)
        subprocess.run([FF, "-y", "-loglevel", "error", "-f", "lavfi", "-i", "testsrc2=s=640x360:d=2:r=30", "-pix_fmt", "yuv420p10le", "-c:v", "libx265", str(cls.d / "d.mp4")], check=False)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.d, ignore_errors=True)

    def test_probe_reports_codec_and_bit_depth(self):
        info = R.probe(FF, self.d / "h.mp4")
        self.assertEqual(info["vcodec"], "h264")
        self.assertFalse(info["deep"])
        self.assertEqual(info["size"], (640, 360))
        if (self.d / "d.mp4").is_file() and (self.d / "d.mp4").stat().st_size:
            deep = R.probe(FF, self.d / "d.mp4")
            self.assertTrue(deep["deep"])
            self.assertEqual(deep["vcodec"], "hevc")

    def test_source_cost_is_probed_once_per_file_and_takes_the_heaviest(self):
        p = {"clips": [dict(path=str(self.d / "h.mp4"))] * 6}
        P._costs.clear()
        with mock.patch.object(R, "probe", wraps=R.probe) as pr:
            c1 = P.source_cost_mb(FF, p)
            c2 = P.source_cost_mb(FF, p)
        self.assertEqual(pr.call_count, 1)                                     # 6 clip cung mot tep -> do mot lan, lan sau dung bo nho
        self.assertEqual(c1, c2)
        self.assertEqual(P.source_cost_mb(FF, {"clips": [dict(path="/khong/co.mp4")]}), P.input_cost_mb(None))   # khong do duoc: coi nhu 1080p

    def test_chunk_commands_open_every_input_with_one_decoder_thread(self):
        clips = [dict(path=str(self.d / "h.mp4"), **{"in": 0., "out": 1.}, max=2., audio=False)] * 3
        proj = dict(clips=clips, audio=[], size="1280 × 720", fps=30, source_gain=1, layers=[])
        opts = dict(R.EXPORT_DEFAULTS, res="720P", encoder="Chỉ CPU")
        plain = R.build(FF, proj, self.d, "cpu", self.d / "o.mp4", opts, part="video")
        low = R.build(FF, dict(proj, dec_threads=1), self.d, "cpu", self.d / "o.mp4", opts, part="video")
        last = lambda c: max(i for i, a in enumerate(c) if a == "-i") + 2
        self.assertNotIn("-threads", plain[:last(plain)])
        head = low[:last(low)]
        self.assertEqual(head.count("-threads"), 3)                            # moi dau vao mot lan, truoc -i cua no
        for i, a in enumerate(head):
            if a == "-threads":
                self.assertEqual(head[i + 1], "1")
                self.assertIn("-i", head[i + 2:i + 6])


@unittest.skipUnless(FF and FP, "can ffmpeg + ffprobe")
class Retry(unittest.TestCase):
    """Loi giai ma / het RAM giua chung khi xuat theo cum clip: giam cum + giam so lenh roi thu lai CHINH bo ma hoa, khong nhay sang bo ma hoa khac."""
    @classmethod
    def setUpClass(cls):
        cls.d = Path(tempfile.mkdtemp(prefix="memr-"))
        subprocess.run([FF, "-y", "-loglevel", "error", "-f", "lavfi", "-i", "testsrc2=s=320x180:d=3:r=30", "-pix_fmt", "yuv420p", str(cls.d / "v.mp4")], check=True)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.d, ignore_errors=True)

    def project(self, n=12):
        clips = [dict(path=str(self.d / "v.mp4"), **{"in": 0., "out": 1.}, max=3., audio=False) for _ in range(n)]
        return dict(clips=clips, audio=[], size="1280 × 720", fps=30, source_gain=1, layers=[])

    def test_decode_failure_shrinks_and_retries_the_same_encoder(self):
        calls, msgs = [], []
        real = P.render

        def flaky(ff, p, folder, out, enc, opts, notify, cancel, premixed, n, windows=None):
            calls.append((enc, n, len(windows)))
            if len(calls) <= 2:
                raise P.ParallelFailed(REAL_LOG)
            return real(ff, p, folder, out, enc, opts, notify, cancel, premixed, n, windows=windows)
        opts = dict(R.EXPORT_DEFAULTS, res="720P", encoder="Chỉ CPU", chunk_at=3)
        dest = self.d / "retry.mp4"
        with mock.patch.object(P, "render", flaky), mock.patch.object(P, "memory_plan", return_value=(8, 2)):
            res = R.render(FF, self.project(), dest, False, msgs.append, None, opts)
        self.assertEqual(res[0], "cpu")
        self.assertTrue(dest.is_file() and dest.stat().st_size > 0)
        self.assertEqual([c[0] for c in calls], ["cpu"] * 3)                   # lan dau + 2 lan thu lai, van CPU
        self.assertLess(calls[1][2] + 0, 99)
        self.assertGreater(calls[2][2], calls[0][2])                           # cum nho dan -> nhieu khoang hon
        self.assertEqual(sum("giảm xuống" in m for m in msgs), 2, msgs)
        self.assertEqual(res.fallbacks, [])                                    # khong tinh la bo ma hoa phan cung

    def test_user_set_chunk_size_is_never_changed_and_failure_still_falls_back(self):
        msgs = []

        def always(*a, **k):
            raise P.ParallelFailed(REAL_LOG)
        opts = dict(R.EXPORT_DEFAULTS, res="720P", encoder="Chỉ CPU", chunk_at=3, chunk_clips=4)
        with mock.patch.object(P, "render", always):
            with self.assertRaises(RuntimeError):
                R.render(FF, self.project(), self.d / "never.mp4", False, msgs.append, None, opts)
        self.assertFalse(any("giảm xuống" in m for m in msgs))                 # nguoi dung da dat cum: khong tu doi

    def test_a_real_chunked_export_still_works_with_one_decoder_thread(self):
        dest = self.d / "real.mp4"
        opts = dict(R.EXPORT_DEFAULTS, res="720P", encoder="Chỉ CPU", chunk_at=3)
        with mock.patch.object(P, "memory_plan", return_value=(5, 1)):
            R.render(FF, self.project(), dest, False, None or (lambda s: None), None, opts)
        out = subprocess.run([FP, "-v", "error", "-count_frames", "-select_streams", "v:0", "-show_entries", "stream=nb_read_frames", "-of", "csv=p=0", str(dest)], capture_output=True, text=True).stdout.strip()
        self.assertEqual(int(out), 12 * 30)                                    # 12 clip x 1 giay x 30 khung, khong mat khung nao


if __name__ == "__main__":
    unittest.main()
