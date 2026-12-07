# -*- coding: utf-8 -*-
"""Xuat video doi toc do bang card do hoa: CHIA NHIEU LUONG cung luc (nhu xuat song song cua Edit), ra dung video nhu chay 1 lenh.
May thu khong co card nen dung «NVENC gia» = x264 de kiem tra phan chia khoang / ghep / huy / quay ve 1 lenh."""
import os, shutil, subprocess, sys, tempfile, unittest
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import edit_parallel as EP
from subvoice import ffmpeg_dl as fd, slowvideo as S
from subvoice.store import Cancelled
from subvoice.videoinfo import probe

FF = shutil.which("ffmpeg")
if os.environ.get("AUTOSTUDIO_REQUIRE_FFMPEG") and not FF:
    raise RuntimeError("CI: ffmpeg not found on PATH, slowvideo parallel tests would be skipped")

FAKE = ("NVIDIA NVENC", ["-c:v", "libx264", "-preset", "ultrafast", "-crf", "20"])      # «card» gia: x264 de chay duoc o may khong co card


def run(*a):
    subprocess.run([FF, "-y", "-loglevel", "error", *a], check=True)


def frames_and_streams(path):
    o = subprocess.run(["ffprobe", "-v", "error", "-count_frames", "-select_streams", "v:0", "-show_entries", "stream=nb_read_frames", "-of", "csv=p=0", str(path)],
                       capture_output=True, text=True).stdout.strip()
    return int(o)


class Plan(unittest.TestCase):
    def test_short_video_is_single_command(self):
        self.assertIsNone(S.parallel_plan(30.0, "nvenc", 25.0, probe=False))
        self.assertIsNone(S.parallel_plan(EP.MIN_DURATION - 1, "nvenc", 25.0, jobs=4, probe=False))

    def test_segments_cover_whole_output_and_are_frame_aligned(self):
        plan = S.parallel_plan(100.0, "nvenc", 25.0, jobs=4, probe=False)
        self.assertEqual(len(plan), 4)
        self.assertAlmostEqual(plan[0][0], 0.0)
        self.assertAlmostEqual(plan[-1][1], 100.0, delta=0.05)
        for (a, b), (c, d) in zip(plan, plan[1:]):
            self.assertAlmostEqual(b, c, places=6)                       # khong ho / khong chong
        for a, b in plan:
            self.assertAlmostEqual((b - a) * 25.0, round((b - a) * 25.0), places=3)    # moi khoang dung so khung nguyen

    def test_one_job_means_no_parallel(self):
        self.assertIsNone(S.parallel_plan(100.0, "nvenc", 25.0, jobs=1, probe=False))

    def test_jobs_limited_by_segment_length(self):
        plan = S.parallel_plan(70.0, "nvenc", 25.0, jobs=6, probe=False)
        self.assertLessEqual(len(plan), int(70 // EP.SEG_MIN))

    def test_env_override_and_cpu_only_key(self):
        os.environ["AUTOSTUDIO_SLOW_JOBS"] = "3"
        try:
            self.assertEqual(len(S.parallel_plan(100.0, "nvenc", 25.0, probe=False)), 3)
        finally:
            os.environ.pop("AUTOSTUDIO_SLOW_JOBS", None)
        self.assertEqual(S.HW_KEY, {"NVIDIA NVENC": "nvenc", "Intel Quick Sync": "qsv", "AMD AMF": "amf"})


@unittest.skipUnless(FF, "can ffmpeg tren PATH")
class Export(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        fd._FOUND["path"] = FF
        cls.d = Path(tempfile.mkdtemp(prefix="svp-"))
        cls.src = cls.d / "goc.mp4"
        run("-f", "lavfi", "-i", "testsrc=s=160x90:r=25", "-f", "lavfi", "-i", "sine=frequency=300:sample_rate=48000", "-t", "80",
            "-c:v", "libx264", "-g", "50", "-pix_fmt", "yuv420p", "-c:a", "aac", str(cls.src))
        cls.old = S.GPU_ENCODERS
        cls.old_safe = EP.safe_jobs

    @classmethod
    def tearDownClass(cls):
        S.GPU_ENCODERS = cls.old
        EP.safe_jobs = cls.old_safe
        os.environ.pop("AUTOSTUDIO_SLOW_JOBS", None)
        shutil.rmtree(cls.d, ignore_errors=True)

    def setUp(self):
        S.GPU_ENCODERS = (FAKE,)
        EP.safe_jobs = lambda ff, enc, want, notify=None, spawn=None: want      # khong co card that de thu so phien
        os.environ["AUTOSTUDIO_SLOW_JOBS"] = "4"
        os.environ.pop("AUTOSTUDIO_CPU_ONLY", None)
        self.out = self.d / "ra"
        shutil.rmtree(self.out, ignore_errors=True)
        self.out.mkdir()
        self.v = self.out / "goc.mp4"
        shutil.copy(self.src, self.v)

    def leftovers(self):
        return [f.name for f in self.out.iterdir() if f.name.startswith(".slow") or ".part" in f.name]

    def go(self, speed, **kw):
        logs = []
        dst = S.slow_video(str(self.v), speed, log=logs.append, fps="orig", **kw)
        self.assertTrue(os.path.isfile(dst))
        return dst, logs

    def test_parallel_output_matches_single_command(self):
        par, logs = self.go(0.8)
        self.assertTrue(any("song song" in x for x in logs), logs)
        par2 = self.out / "song_song.mp4"
        shutil.move(par, par2)
        S.GPU_ENCODERS = ()                                                # khong card: 1 lenh x264
        one, logs1 = self.go(0.8)
        self.assertFalse(any("song song" in x for x in logs1), logs1)
        ip, io = probe(str(par2)), probe(one)
        self.assertAlmostEqual(ip["duration"], 100.0, delta=0.5)
        self.assertAlmostEqual(ip["duration"], io["duration"], delta=0.1)
        self.assertTrue(ip["has_audio"])
        self.assertEqual(frames_and_streams(par2), frames_and_streams(one))   # dung so khung: cac khoang khong lech / hut khung
        # cho noi khong lech khung: so voi ban 1 lenh khong thap hon ~35 dB (lech 1 khung se rot xuong ~22 dB)
        stats = self.out / "psnr.txt"
        subprocess.run([FF, "-v", "error", "-i", str(par2), "-i", one, "-lavfi", "psnr=stats_file=%s" % stats, "-f", "null", "-"], check=True)
        vals = [float(l.split("psnr_avg:")[1].split()[0]) for l in open(stats) if "psnr_avg" in l]
        self.assertGreater(min(vals), 35.0)
        self.assertEqual(self.leftovers(), [])

    def test_speed_up_also_parallel(self):
        dst, logs = self.go(1.25)
        self.assertTrue(any("song song" in x for x in logs), logs)
        self.assertAlmostEqual(probe(dst)["duration"], 64.0, delta=0.5)
        self.assertEqual(self.leftovers(), [])

    def test_no_audio_video(self):
        mute = self.out / "cam.mp4"
        run("-i", str(self.src), "-an", "-c:v", "copy", str(mute))
        logs = []
        dst = S.slow_video(str(mute), 0.8, log=logs.append, fps="orig")
        self.assertTrue(any("song song" in x for x in logs), logs)
        info = probe(dst)
        self.assertFalse(info["has_audio"])
        self.assertAlmostEqual(info["duration"], 100.0, delta=0.5)

    def test_cancel_stops_and_cleans(self):
        n = {"c": 0}

        def cancel():
            n["c"] += 1
            return n["c"] > 2
        with self.assertRaises(Cancelled):
            S.slow_video(str(self.v), 0.8, log=lambda s: None, fps="orig", cancel=cancel)
        self.assertEqual(self.leftovers(), [])

    def test_bad_gpu_falls_back_to_cpu_single(self):
        S.GPU_ENCODERS = (("NVIDIA NVENC", ["-c:v", "h264_khong_co"]),)
        dst, logs = self.go(0.8)
        self.assertTrue(any("Chạy song song không được" in x for x in logs), logs)
        self.assertTrue(any("CPU (x264)" in x for x in logs), logs)
        self.assertAlmostEqual(probe(dst)["duration"], 100.0, delta=0.5)
        self.assertEqual(self.leftovers(), [])

    def test_card_allows_only_one_session(self):
        EP.safe_jobs = lambda ff, enc, want, notify=None, spawn=None: 1
        dst, logs = self.go(0.8)
        self.assertTrue(any("máy chỉ chạy được 1 luồng" in x for x in logs), logs)
        self.assertFalse(any("Chạy song song 1" in x for x in logs), logs)
        self.assertAlmostEqual(probe(dst)["duration"], 100.0, delta=0.5)

    def test_cpu_only_never_parallel(self):
        os.environ["AUTOSTUDIO_CPU_ONLY"] = "1"
        try:
            dst, logs = self.go(0.8)
        finally:
            os.environ.pop("AUTOSTUDIO_CPU_ONLY", None)
        self.assertFalse(any("song song" in x for x in logs), logs)
        self.assertAlmostEqual(probe(dst)["duration"], 100.0, delta=0.5)

    def test_default_slowdown_still_copies_without_reencode(self):
        S.GPU_ENCODERS = (FAKE,)
        logs = []
        dst = S.slow_video(str(self.v), 0.8, log=logs.append)              # fps "fast" (mac dinh): giu nguyen hinh, khong chia luong
        self.assertTrue(any("giữ nguyên hình" in x for x in logs), logs)
        self.assertFalse(any("song song" in x for x in logs), logs)

    def test_progress_monotonic_and_ends_at_100(self):
        seen = []
        S.slow_video(str(self.v), 0.8, log=lambda s: None, fps="orig", progress=seen.append)
        self.assertTrue(seen and seen[-1] == 100.0)
        body = seen[:-1]
        self.assertEqual(body, sorted(body))
        self.assertTrue(all(0 <= p <= 100 for p in seen))


if __name__ == "__main__":
    unittest.main()
