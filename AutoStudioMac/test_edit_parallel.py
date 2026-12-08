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
        self.assertEqual(P.plan(p, OPTS, "nvenc", cores=8), 3)
        self.assertEqual(P.plan(p, OPTS, "nvenc", cores=16), 4)                     # may nhieu nhan: nhieu lenh hon (xem auto_jobs)
        self.assertEqual(P.plan(p, OPTS, "nvenc", cores=6), 3)                      # may it nhan van chay 3 lenh (thap nhat x3)
        self.assertEqual(P.plan(p, OPTS, "nvenc", cores=2), 3)
        self.assertEqual(P.plan(p, OPTS, "nvenc", cores=32), 6)                     # video 5 phut: khoang >= 20 giay → du cho muc cao nhat x6
        self.assertEqual(P.plan(self.proj(clips=[clip("/x/v.mp4", 0, 400)]), OPTS, "nvenc", cores=32), 6)
        self.assertEqual(P.plan(self.proj(clips=[clip("/x/v.mp4", 0, 100)]), OPTS, "nvenc", cores=32), 5)   # 100 giay / 20 = 5 khoang
        self.assertEqual(P.plan(self.proj(clips=[clip("/x/v.mp4", 0, 70)]), OPTS, "nvenc", cores=32), 3)    # 70 giay / 20 = 3 khoang (van x3)
        self.assertEqual(P.plan(p, OPTS, "cpu", cores=16), 1)                       # CPU da dung het nhan
        self.assertEqual(P.plan(self.proj(clips=[clip("/x/v.mp4", 0, 40)]), OPTS, "nvenc", cores=16), 1)   # qua ngan (duoi 1 phut)
        self.assertEqual(P.plan(self.proj(clips=[clip("/x/v.mp4", 0, 60)]), OPTS, "nvenc", cores=16), 3)   # tu 1 phut: du 3 khoang 20 giay
        self.assertEqual(P.plan(p, None, "nvenc", cores=16), 1)
        base = [dict(kind="blur", start=0, end=300, x=.5, y=.9, w=.5, h=.1), text("a", 1, 2), dict(kind="image", path="/l.png", start=0, end=300, x=.5, y=.5, w=.1, h=.1)]
        self.assertEqual(P.plan(self.proj(layers=base), OPTS, "nvenc", cores=8), 3)
        for good in (dict(kind="image", path="/l.png", start=0, end=300, x=.5, y=.5, w=.1, h=.1, anim_loop="Nhịp đập"),       # nhan dan hieu ung, GIF, APNG dong van chay song song
                     dict(kind="image", path="/l.gif", start=0, end=300, x=.5, y=.5, w=.1, h=.1),
                     dict(kind="image", path="/motion_pink.apng", start=0, end=300, x=.5, y=.5, w=.1, h=.1, anim_in="Bật nảy", anim_out="Mờ dần")):
            self.assertEqual(P.plan(self.proj(layers=base + [good]), OPTS, "nvenc", cores=8), 3, good)
            self.assertEqual(P.plan(self.proj(layers=base + [good]), OPTS, "nvenc", cores=16), 4, good)
        silent = dict(kind="video", path="/v.mp4", start=0, end=30, x=.5, y=.5, w=.1, h=.1, audio=True, gain=0.)                 # video chong khong lay tieng: chia khoang duoc
        self.assertEqual(P.plan(self.proj(layers=base + [silent]), OPTS, "nvenc", cores=16), 4)
        for bad in (dict(silent, gain=.6),):                                                                                  # video chong CO TIENG: tieng rieng -> hai buoc
            self.assertEqual(P.plan(self.proj(layers=base + [bad]), OPTS, "nvenc", cores=16), 1, bad)
        self.assertEqual(P.plan(self.proj(audio=[dict(path="/a.wav", start=0, end=400, gain=1)]), OPTS, "nvenc", cores=16), 1)      # duoi keo dai qua video
        self.assertEqual(P.plan(p, OPTS, "nvenc", cores=16, free=1 << 20), 1)                                           # thieu o dia
        self.assertEqual(P.plan(p, OPTS, "nvenc", cores=16, free=1 << 40), 4)
        self.assertEqual(P.plan(p, dict(OPTS, jobs=2), "cpu", cores=2), 2)                                              # ep so lenh (de thu)

    def test_every_window_is_encoded_with_exactly_the_quality_of_the_single_command(self):
        """Chat luong chon (Duoc de xuat / Cao nhat / Tuy chinh, H.264 / HEVC, moi bo ma hoa): lenh cua tung khoang co dung cac tham so ma hoa nhu lenh don."""
        import tempfile
        keys = ("-c:v", "-preset", "-crf", "-cq", "-qp", "-b:v", "-maxrate", "-bufsize", "-profile:v", "-pix_fmt", "-rc", "-global_quality", "-quality", "-g", "-bf", "-tag:v",
                "-tune", "-rc-lookahead", "-spatial_aq", "-temporal_aq", "-look_ahead", "-usage", "-qmin", "-qmax", "-q:v")

        def picked(cmd):
            return [(x, cmd[i + 1]) for i, x in enumerate(cmd[:-1]) if x in keys]
        p = self.proj(clips=[clip("/x/v.mp4", 0, 100)])
        for quality in ("Được đề xuất", "Cao nhất", "Tùy chỉnh"):
            for codec in ("H.264", "HEVC"):
                for enc, label in (("cpu", "Chỉ CPU"), ("nvenc", "NVIDIA NVENC"), ("qsv", "Intel Quick Sync"), ("amf", "AMD AMF")):
                    o = dict(OPTS, quality=quality, codec=codec if codec == "H.264" else "HEVC (H.265)", encoder=label)
                    if quality == "Tùy chỉnh":
                        o.update(bitrate=12, custom_mbps=12)
                    with tempfile.TemporaryDirectory() as td:
                        td = Path(td)
                        full = R.build("ffmpeg", p, td, enc, td / "o.mp4", o)
                        for k, win in enumerate(((0., 30.), (30., 60.), (60., 100.))):
                            seg = R.build("ffmpeg", p, td, enc, td / "o.mp4", o, part="video", window=win, tag="_%d" % k)
                            self.assertTrue(picked(full), (quality, codec, enc))
                            self.assertEqual(picked(seg), picked(full), (quality, codec, enc, win))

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

    def test_auto_jobs_scale_with_cpu_threads_on_nvenc_only(self):
        got = {c: P.auto_jobs("nvenc", cores=c) for c in (1, 2, 4, 6, 8, 12, 16, 20, 24, 32)}
        self.assertEqual(got, {1: 3, 2: 3, 4: 3, 6: 3, 8: 3, 12: 3, 16: 4, 20: 4, 24: 5, 32: 6})      # thap nhat 3, cao nhat 6
        self.assertEqual(min(got.values()), 3)
        self.assertEqual(max(P.auto_jobs("nvenc", cores=c) for c in (48, 64, 128)), 6)
        self.assertEqual([P.auto_jobs("qsv", cores=c) for c in (2, 4, 8, 24)], [3, 3, 3, 3])          # chip Intel / AMD: mot bo ma hoa, giu 3
        self.assertEqual([P.auto_jobs("amf", cores=c) for c in (2, 4, 8, 24)], [3, 3, 3, 3])
        self.assertEqual(P.auto_jobs("cpu", cores=64), 1)
        self.assertEqual(P.plan(self.proj(clips=[clip("/x/v.mp4", 0, 300)]), dict(OPTS, jobs=5), "nvenc", cores=4), 5)   # nguoi dung ep: theo nguoi dung

    def test_probe_counts_sessions_and_remembers(self):
        class Proc:
            def __init__(self, rc):
                self.rc, self.stderr = rc, None

            def wait(self, timeout=None):
                return self.rc

            def poll(self):
                return self.rc

            def kill(self):
                pass
        P._sessions.clear()
        made = []

        def spawn(limit):
            def f(cmd):
                made.append(cmd)
                return Proc(0 if len(made) <= limit else 1)                          # card chi cho `limit` phien: lenh thu limit+1 tro di bi tu choi
            return f
        self.assertEqual(P.probe_sessions("ff", "nvenc", 5, spawn=spawn(3)), 3)
        self.assertEqual(len(made), 5)
        self.assertIn("h264_nvenc", made[0])
        self.assertIn("-re", made[0])
        self.assertEqual(P.probe_sessions("ff", "nvenc", 5, spawn=spawn(1)), 3)       # nho ket qua: khong thu lai
        self.assertEqual(len(made), 5)
        self.assertEqual(P.probe_sessions("ff", "nvenc", 2, spawn=spawn(9)), 2)       # muon it hon thi tra it hon
        P._sessions.clear()
        made.clear()
        self.assertIsNone(P.probe_sessions("ff", "nvenc", 4, spawn=spawn(0)))         # khong lenh nao chay: khong ket luan
        self.assertIsNone(P.probe_sessions("ff", "cpu", 4, spawn=spawn(9)))           # CPU khong co phien de thu

    def test_safe_jobs_only_probes_when_asking_for_more_than_three(self):
        P._sessions.clear()
        calls = []
        self.assertEqual(P.safe_jobs("ff", "nvenc", 3, spawn=lambda c: calls.append(c)), 3)
        self.assertEqual(P.safe_jobs("ff", "qsv", 5, spawn=lambda c: calls.append(c)), 5)       # Quick Sync / AMF khong thu
        self.assertEqual(calls, [])
        msgs = []

        class Proc:
            def __init__(self, rc):
                self.rc, self.stderr = rc, None

            def wait(self, timeout=None):
                return self.rc

            def poll(self):
                return self.rc

            def kill(self):
                pass
        n = []
        self.assertEqual(P.safe_jobs("ff", "nvenc", 5, notify=msgs.append, spawn=lambda c: (n.append(1), Proc(0 if len(n) <= 4 else 1))[1]), 4)
        self.assertTrue(msgs and "NVENC" in msgs[0])
        P._sessions.clear()
        self.assertEqual(P.safe_jobs("ff", "nvenc", 5, spawn=lambda c: Proc(1)), 3)            # khong thu duoc: ve muc cu 3
        P._sessions.clear()

    def test_refused_session_is_told_apart_from_other_errors(self):
        class J:
            def __init__(self, sec, text):
                self.sec, self.text = sec, text

            def tail(self, n=900):
                return self.text
        self.assertTrue(P.session_refused(J(0., "[h264_nvenc @ 0x1] OpenEncodeSessionEx failed: out of memory (10)")))
        self.assertTrue(P.session_refused(J(.2, "Error initializing output stream: Could not open encoder before EOF")))
        self.assertFalse(P.session_refused(J(0., "Invalid data found when processing input")))        # loi tep: khong phai chuyen phien
        self.assertFalse(P.session_refused(J(37., "OpenEncodeSessionEx failed")))                      # da chay duoc 37 giay roi: khong phai luc khoi dong

    def test_refused_job_is_requeued_and_jobs_drop_to_what_is_running(self):
        import tempfile as tf
        with tf.TemporaryDirectory() as td:
            def job(name, rc, text=""):
                j = P.Job(["x"], td, name, 10.)
                (Path(td) / ("log_%s.txt" % name)).write_text(text)
                j.proc = mock.Mock(poll=mock.Mock(return_value=rc), wait=mock.Mock(), stdout=mock.Mock())
                return j
            jobs = [job("v0", None), job("v1", None), job("v2", 1, "OpenEncodeSessionEx failed"), job("v3", 1, "OpenEncodeSessionEx failed")]
            retries = {}
            self.assertEqual(P._restart_refused(jobs, 2, 4, retries), 2)                  # 2 lenh dang chay duoc -> toi da 2
            self.assertIsNone(jobs[2].proc)                                               # lenh bi tu choi duoc dat lai de chay sau
            self.assertEqual(retries, {"v2": 1})
            self.assertEqual(P._restart_refused(jobs, 3, 4, retries), 2)                  # lenh thu hai bi tu choi CUNG LUC: van tran 2 (khong tru them)
            jobs[3] = job("v3", 1, "OpenEncodeSessionEx failed")
            self.assertEqual(P._restart_refused(jobs, 3, 2, retries), 1)                  # dang chay du 2 ma van bi tu choi: giam xuong 1
            for _ in range(5):
                jobs[3] = job("v3", 1, "OpenEncodeSessionEx failed")
                P._restart_refused(jobs, 3, 2, retries)
            self.assertEqual(retries["v3"], P.MAX_RETRIES)                                # het luot thu lai thi thoi
            self.assertIsNone(P._restart_refused([job("v0", 1, "Invalid data")], 0, 3, {}))               # loi khac, khong phai phan cung: bo bo ma hoa nay ngay
            one = [job("v0", 1, "OpenEncodeSessionEx failed")]
            self.assertEqual(P._restart_refused(one, 0, 1, {}), 1)                        # chi 1 lenh: khong giam them duoc, nhung van CHO roi thu lai (card co the vua ban)
            self.assertIsNone(one[0].proc)

    def test_retry_waits_longer_each_time_and_other_hw_errors_get_fewer_tries(self):
        import tempfile as tf
        with tf.TemporaryDirectory() as td:
            def job(name, text):
                j = P.Job(["x"], td, name, 10.)
                (Path(td) / ("log_%s.txt" % name)).write_text(text)
                j.proc = mock.Mock(poll=mock.Mock(return_value=1), wait=mock.Mock(), stdout=mock.Mock())
                return j
            jobs, retries, waits = [job("v0", "OpenEncodeSessionEx failed")], {}, []
            for _ in range(P.MAX_RETRIES):
                self.assertIsNotNone(P._restart_refused(jobs, 0, 1, retries, now=lambda: 1000.))
                waits.append(jobs[0].not_before - 1000.)
                jobs[0] = job("v0", "OpenEncodeSessionEx failed")
            self.assertEqual(waits, sorted(waits))                                        # cho lau dan
            self.assertEqual(tuple(waits), tuple(P.RETRY_DELAYS[:P.MAX_RETRIES]))
            self.assertTrue(all(w > 0 for w in waits))
            self.assertIsNone(P._restart_refused(jobs, 0, 1, retries, now=lambda: 1000.))
            other, r2 = [job("v1", "Invalid data found when processing input")], {}
            for _ in range(P.MAX_OTHER_RETRIES):
                self.assertEqual(P._restart_refused(other, 0, 3, r2, hw=True), 3)         # loi khac cua card: thu lai, KHONG giam so lenh cung luc
                other[0] = job("v1", "Invalid data found when processing input")
            self.assertIsNone(P._restart_refused(other, 0, 3, r2, hw=True))               # het luot: moi sang bo ma hoa ke tiep
            self.assertIsNone(P._restart_refused([job("v2", "Invalid data")], 0, 3, {}, hw=False))

    def test_short_reason_names_the_cause_in_plain_words(self):
        self.assertIn("hết bộ nhớ", P.short_reason("[h264_nvenc @ 0x1] OpenEncodeSessionEx failed: out of memory (10)"))
        self.assertIn("từ chối mở thêm phiên", P.short_reason("OpenEncodeSessionEx failed: incompatible"))
        self.assertEqual(P.short_reason("blah\nCannot load nvcuda.dll\n"), "Cannot load nvcuda.dll")      # khong nhan ra: lay dong cuoi
        self.assertEqual(P.short_reason(""), "không rõ lý do")
        self.assertLessEqual(len(P.short_reason("x" * 900)), 160)

    def test_fallback_is_logged_with_its_reason_and_log_stays_bounded(self):
        import tempfile as tf
        with tf.TemporaryDirectory() as td:
            path = Path(td) / "sub" / "log.txt"
            P.log_fallback("nvenc", "card hết bộ nhớ\nlan hai", path=path)
            t = path.read_text(encoding="utf-8")
            self.assertIn("NVENC bị bỏ: card hết bộ nhớ lan hai", t)                      # mot dong, co ly do
            self.assertEqual(len(t.splitlines()), 1)
            P.log_fallback("qsv", "x", path=path)
            self.assertEqual(len(path.read_text(encoding="utf-8").splitlines()), 2)       # ghi noi tiep
            big = Path(td) / "big.txt"
            big.write_text("[x] dong cu\n" * 40000, encoding="utf-8")
            P.log_fallback("nvenc", "y", path=big)
            self.assertLess(big.stat().st_size, 150000)
            self.assertTrue(big.read_text(encoding="utf-8").rstrip().endswith("NVENC bị bỏ: y"))
            P.log_fallback("nvenc", "z", path=Path(td))                                    # duong dan hong: khong lam hong lan xuat

    def test_run_log_summarises_speed(self):
        import tempfile as tf
        with tf.TemporaryDirectory() as td:
            def job(total, took):
                j = P.Job(["x"], td, "j", total)
                j.t0, j.t1 = 100., 100. + took
                return j
            path = Path(td) / "sub" / "log.txt"
            lines = P.log_run("nvenc", 4, 3600., 300., [job(900., 100.), job(900., 75.)], {"v1": 2}, cores=24, path=path)
            text = path.read_text(encoding="utf-8")
            self.assertIn("NVENC ×4", text)
            self.assertIn("1:00:00 video", text)
            self.assertIn("xong sau 0:05:00", text)
            self.assertIn("12.0× thời gian thật", text)
            self.assertIn("thấp nhất 9.0 · trung bình 10.5 · cao nhất 12.0", text)
            self.assertIn("card từ chối mở thêm phiên: 2 lần", text)
            P.log_run("nvenc", 4, 60., 10., [], None, path=path)
            self.assertEqual(path.read_text(encoding="utf-8").count("NVENC ×4"), 2)       # ghi noi tiep
            big = Path(td) / "big.txt"
            big.write_text(("[x] dong cu\n") * 40000, encoding="utf-8")
            P.log_run("nvenc", 3, 60., 10., [], None, path=big)
            self.assertLess(big.stat().st_size, 150000)                                   # tep nhat ky khong phinh mai (Windows them \r vao moi dong: 120000 ky tu + ~10000 dong van < 150000)
            self.assertTrue(big.read_text(encoding="utf-8").rstrip().endswith("máy %d luồng CPU" % (os.cpu_count() or 0)))

    def test_need_chunks_only_above_the_limit(self):
        many = self.proj(clips=[clip("/c", 0, 1)] * 101)
        self.assertTrue(P.need_chunks(many))
        self.assertFalse(P.need_chunks(self.proj(clips=[clip("/c", 0, 1)] * 100)))
        self.assertTrue(P.need_chunks(self.proj(clips=[clip("/c", 0, 1)] * 5), dict(chunk_at=3)))
        self.assertEqual(P.chunk_jobs("cpu", cores=32), 1)
        self.assertEqual(P.chunk_jobs("nvenc", cores=32), 6)
        self.assertEqual(P.chunk_jobs("qsv", cores=4), 3)
        self.assertEqual(P.chunk_jobs("amf", cores=2), 3)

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

    def animated_project(self):
        """GIF 1 giay (10 khung/s), APNG 2 giay, nhan dan co hieu ung vao / lap / ra: bat dau truoc, qua, va sau cac diem chia khoang."""
        d = self.d
        subprocess.run([FF, "-y", "-loglevel", "error", "-f", "lavfi", "-i", "testsrc=s=96x96:d=1:r=10", "-loop", "0", str(d / "pulse.gif")], check=True)
        subprocess.run([FF, "-y", "-loglevel", "error", "-f", "lavfi", "-i", "testsrc2=s=120x120:d=2:r=25", "-plays", "0", "-f", "apng", str(d / "motion.apng")], check=True)
        p = self.project()
        p["layers"] += [dict(kind="image", path=str(d / "pulse.gif"), start=1, end=15.5, x=.15, y=.25, w=.18, h=.3),
                        dict(kind="image", path=str(d / "motion.apng"), start=3.2, end=14, x=.85, y=.7, w=.2, h=.3),
                        dict(kind="image", path=str(d / "logo.png"), start=0.5, end=15, x=.5, y=.2, w=.12, h=.2, anim_in="Bật nảy", anim_loop="Nhịp đập", anim_out="Mờ dần")]
        return p

    def test_animated_layers_run_in_parallel_and_match_single_command(self):
        import numpy as np
        p1, p2 = self.animated_project(), self.animated_project()
        self.assertTrue(P.layers_ok(p1))
        single, multi = self.d / "anim_single.mp4", self.d / "anim_multi.mp4"
        R.render(FF, p1, single, auto=False, opts=dict(OPTS))
        with mock.patch.object(P, "render", wraps=P.render) as par:
            R.render(FF, p2, multi, auto=False, opts=dict(OPTS, jobs=3))
        self.assertTrue(par.called)                                                   # that su xuat song song (khong roi ve mot lenh)
        v1, a1, f1 = self.info(single)
        v2, a2, f2 = self.info(multi)
        self.assertEqual(v2["nb_read_frames"], v1["nb_read_frames"])
        self.assertAlmostEqual(float(f2["duration"]), float(f1["duration"]), delta=.1)
        marks = (.8, 1.9, 3.5, 5.1, 5.4, 7.7, 10.3, 10.6, 10.8, 11.35, 12.9, 13.6, 14.7, 15.4)       # truoc / sau 5.33 va 10.67 (ranh gioi khoang)
        for t in marks:
            diff = float(np.abs(self.frame(single, t) - self.frame(multi, t)).mean())
            self.assertLess(diff, 2.5, (t, diff))                                     # GIF, APNG, nhan dan hieu ung dung nhip o moi khoang
        a, b = self.frame(single, 12.0), self.frame(single, 12.3)
        self.assertGreater(float(np.abs(a - b).mean()), .4)                           # phep do co phan biet duoc nhip chuyen dong

    def spy_render(self):
        """Boc P.render: ghi lai co ParallelFailed (roi ve mot lenh) hay chay song song tron ven."""
        orig, seen = P.render, []

        def spy(*a, **k):
            try:
                r = orig(*a, **k)
            except Exception as e:
                seen.append(e)
                raise
            seen.append(None)
            return r
        return spy, seen

    def test_silent_video_overlay_runs_in_parallel_and_matches_single_command(self):
        import numpy as np
        d = self.d
        extra = [dict(kind="video", path=str(d / "b.mp4"), start=3.0, end=14.0, x=.25, y=.3, w=.3, h=.3, audio=False, **{"in": 1.}),                       # chay qua ca hai ranh gioi khoang (5.33 / 10.67), cat tu giay 1 cua nguon
                 dict(kind="video", path=str(d / "a.mp4"), start=7.0, end=9.5, x=.75, y=.6, w=.25, h=.25, audio=True, gain=0., **{"in": 2.})]            # co co audio nhung gain 0: van la video «cam»
        p1, p2, p0 = self.project(), self.project(), self.project()
        p1["layers"] += extra
        p2["layers"] += extra
        self.assertTrue(P.layers_ok(p2))
        single, multi, plain = self.d / "vo_single.mp4", self.d / "vo_multi.mp4", self.d / "vo_plain.mp4"
        R.render(FF, p1, single, auto=False, opts=dict(OPTS))
        R.render(FF, p0, plain, auto=False, opts=dict(OPTS))
        spy, seen = self.spy_render()
        with mock.patch.object(P, "render", side_effect=spy) as par:
            R.render(FF, p2, multi, auto=False, opts=dict(OPTS, jobs=3))
        self.assertTrue(par.called and seen == [None], seen)                           # song song that, KHONG roi ve mot lenh
        v1, a1, f1 = self.info(single)
        v2, a2, f2 = self.info(multi)
        self.assertEqual(v2["nb_read_frames"], v1["nb_read_frames"])
        self.assertAlmostEqual(float(f2["duration"]), float(f1["duration"]), delta=.1)
        for t in (3.4, 5.1, 5.6, 8.0, 10.3, 11.0, 13.5):                               # truoc / sau cac ranh gioi khoang, giua lop chong thu hai
            diff = float(np.abs(self.frame(single, t) - self.frame(multi, t)).mean())
            self.assertLess(diff, 3.0, (t, diff))
        self.assertGreater(float(np.abs(self.frame(plain, 8.0) - self.frame(multi, 8.0)).mean()), 3.0)       # video chong co that tren hinh (phep do phan biet duoc)

    def test_video_overlay_in_a_late_window_seeks_instead_of_decoding_from_its_start(self):
        d = self.d
        shutil.copy(d / "b.mp4", d / "ov.mp4")                                          # tep rieng: khong lan voi clip chinh khi tim lenh
        p = self.project()
        p["layers"].append(dict(kind="video", path=str(d / "ov.mp4"), start=3.0, end=14.0, x=.25, y=.3, w=.3, h=.3, audio=False, **{"in": 1.}))
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            early = R.build(FF, p, td, "cpu", td / "o.mp4", OPTS, part="video", window=(0., 5.), tag="_0")
            late = R.build(FF, p, td, "cpu", td / "o.mp4", OPTS, part="video", window=(10.6667, 16.), tag="_2")

        def args_before(cmd):
            i = cmd.index(str(d / "ov.mp4"))
            return cmd[max(0, i - 6):i]
        pre0, pre2 = args_before(early), args_before(late)
        self.assertAlmostEqual(float(pre0[pre0.index("-ss") + 1]), 1.0, delta=.01)       # khoang dau: dung diem vao cua video chong, khong tua them
        ss = float(pre2[pre2.index("-ss") + 1])
        self.assertAlmostEqual(ss, 1.0 + (10.6667 - 3.0 - 1.0), delta=.1)                # da chay ~7.67 giay: tua toi gan do (chua toi 1 giay de chinh khung)
        self.assertLess(float(pre2[pre2.index("-t") + 1]), 7.)                          # chi doc phan can cho khoang, khong doc het 11 giay

    def test_dozens_of_mixed_animated_stickers_still_export_in_parallel(self):
        """Khach dan rat nhieu nhan dan dong (GIF / APNG / anh co hieu ung): khong bao gio roi ve mot lenh."""
        import numpy as np
        d = self.d
        self.animated_project()                                                         # tao pulse.gif / motion.apng
        files = ("pulse.gif", "motion.apng", "logo.png")
        effects = [dict(), dict(anim_in="Bật nảy"), dict(anim_loop="Nhịp đập"), dict(anim_in="Mờ dần", anim_out="Mờ dần"), dict(anim_loop="Lắc lư", anim_out="Mờ dần")]

        def stickers():
            out = []
            for n in range(40):
                a = (n * 0.37) % 11.0
                out.append(dict(kind="image", path=str(d / files[n % 3]), start=round(a, 2), end=round(min(15.8, a + 2.0 + (n % 7)), 2),
                                x=.08 + (n % 10) * .09, y=.12 + (n // 10) * .2, w=.07, h=.1, **effects[n % len(effects)]))
            return out
        p1, p2 = self.project(), self.project()
        p1["layers"] += stickers()
        p2["layers"] += stickers()
        self.assertTrue(P.layers_ok(p2))
        long_p = dict(p2, clips=[clip(d / "a.mp4", 0, 10) for _ in range(40)])           # 400 giay, 40 nhan dan dong: tu dong van >= x3 (khong ve 1)
        self.assertEqual(P.plan(long_p, dict(OPTS, encoder="NVIDIA NVENC"), "nvenc", cores=8, free=10 ** 12), 3)
        self.assertEqual(P.plan(long_p, dict(OPTS, encoder="NVIDIA NVENC"), "nvenc", cores=32, free=10 ** 12), 6)
        single, multi = self.d / "many_single.mp4", self.d / "many_multi.mp4"
        R.render(FF, p1, single, auto=False, opts=dict(OPTS))
        spy, seen = self.spy_render()
        with mock.patch.object(P, "render", side_effect=spy):
            R.render(FF, p2, multi, auto=False, opts=dict(OPTS, jobs=3))
        self.assertEqual(seen, [None], seen)                                           # khong ParallelFailed → khong ve mot lenh
        v1, a1, f1 = self.info(single)
        v2, a2, f2 = self.info(multi)
        self.assertEqual(v2["nb_read_frames"], v1["nb_read_frames"])
        self.assertAlmostEqual(float(f2["duration"]), float(f1["duration"]), delta=.1)
        for t in (1.0, 4.5, 5.2, 5.5, 8.0, 10.5, 10.9, 14.0):
            diff = float(np.abs(self.frame(single, t) - self.frame(multi, t)).mean())
            self.assertLess(diff, 3.0, (t, diff))

    def test_late_windows_seek_inside_the_loop_instead_of_decoding_from_the_start(self):
        p = self.animated_project()
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            early = R.build(FF, p, td, "cpu", td / "o.mp4", OPTS, part="video", window=(0., 5.), tag="_0")
            late = R.build(FF, p, td, "cpu", td / "o.mp4", OPTS, part="video", window=(10.6667, 16.), tag="_2")
            graph = (td / "graph_2.txt").read_text(encoding="ascii")

        def args_before(cmd, name):
            i = cmd.index(str(self.d / name))
            return cmd[max(0, i - 6):i]
        self.assertIn("-stream_loop", args_before(early, "pulse.gif"))
        self.assertNotIn("-ss", args_before(early, "pulse.gif"))                       # khoang dau: nhan dan chay tu 0, khong tua
        pre = args_before(late, "pulse.gif")
        ph = float(pre[pre.index("-ss") + 1])                                          # GIF chay tu giay 1, khoang bat dau 10.67: da qua ~8.66 giay -> tua toi dung vi tri trong vong 1 giay
        self.assertAlmostEqual(ph, 8.6667 % 1.0, delta=.1)
        self.assertLess(float(pre[pre.index("-t") + 1]), 7.)                          # chi doc phan can cho khoang (khong doc het 14.5 giay)
        self.assertIn("setpts=PTS+8.", graph)                                          # dong ho rieng cua nhan dan bat dau o ~8.66 giay: hieu ung vao khong chay lai

    def test_loop_length_comes_from_ffmpeg_not_a_guess(self):
        self.animated_project()
        R._LOOPS.clear()
        self.assertAlmostEqual(R.loop_length(FF, str(self.d / "pulse.gif")), 1.0, delta=.01)
        self.assertAlmostEqual(R.loop_length(FF, str(self.d / "motion.apng")), 2.0, delta=.01)
        self.assertIsNone(R.loop_length(FF, str(self.d / "missing.gif")))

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
        extra = [dict(kind="video", path=str(d / "a.mp4"), start=0.5, end=4.5, x=.5, y=.5, w=.3, h=.3, audio=True, gain=.5, **{"in": 0.}),      # video chong CO TIENG -> hai buoc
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

    def test_many_clips_with_animated_layers_are_chunked_without_a_second_pass(self):
        import numpy as np
        d = self.d
        self.animated_project()                                                         # tao pulse.gif / motion.apng
        extra = [dict(kind="image", path=str(d / "pulse.gif"), start=0.5, end=15, x=.15, y=.25, w=.18, h=.3),
                 dict(kind="image", path=str(d / "motion.apng"), start=3.0, end=14.5, x=.85, y=.7, w=.2, h=.3),
                 dict(kind="image", path=str(d / "logo.png"), start=0.2, end=15.4, x=.5, y=.2, w=.12, h=.2, anim_in="Bật nảy", anim_loop="Lắc lư", anim_out="Mờ dần")]
        p1, p2 = self.many_clip_project(), self.many_clip_project()
        p1["layers"] += extra
        p2["layers"] += extra
        self.assertTrue(P.layers_ok(p2))
        single, chunked = self.d / "anim_chunk_single.mp4", self.d / "anim_chunk_multi.mp4"
        R.render(FF, p1, single, auto=False, opts=dict(OPTS))
        msgs = []
        R.render(FF, p2, chunked, auto=False, notify=msgs.append, opts=dict(OPTS, chunk_at=3, chunk_clips=2))
        self.assertFalse(any("dựng hình đoạn" in m for m in msgs), msgs[:6])               # khong con buoc ghep clip truoc roi MOT lenh de lop dong
        v1, a1, f1 = self.info(single)
        v2, a2, f2 = self.info(chunked)
        self.assertAlmostEqual(float(f2["duration"]), float(f1["duration"]), delta=.15)
        self.assertAlmostEqual(int(v2["nb_read_frames"]), int(v1["nb_read_frames"]), delta=2)
        for t in (.9, 2.5, 4.1, 5.9, 7.7, 9.4, 11.2, 13.3, 15.0):
            diff = float(np.abs(self.frame(single, t) - self.frame(chunked, t)).mean())
            self.assertLess(diff, 3.0, (t, diff))

    def test_many_clips_chunked_cancel(self):
        import threading
        ev = threading.Event(); ev.set()
        with self.assertRaises(InterruptedError):
            R.render(FF, self.many_clip_project(), self.d / "many_cancel.mp4", auto=False, cancel=ev, opts=dict(OPTS, chunk_at=3, chunk_clips=2))
        self.assertFalse((self.d / "many_cancel.mp4").exists())

    def test_card_that_refuses_extra_sessions_reduces_jobs_and_still_finishes(self):
        """Gia lap card chi cho 2 phien ma hoa cung luc: lenh thu 3, 4 bi tu choi ngay luc khoi dong. Phai giam xuong x2, chay tiep, ra video dung (khong quay ve xuat 1 lenh)."""
        real = subprocess.Popen
        live, peak, refused = [], [0], [0]

        class Refused:
            def __init__(self, log):
                log.write(b"[h264_nvenc @ 0x1] OpenEncodeSessionEx failed: out of memory (10)\n")
                log.flush()
                self.stdout = __import__("io").StringIO("")

            def poll(self):
                return 1

            def wait(self, timeout=None):
                return 1

            def kill(self):
                pass

        def popen(cmd, *a, **k):
            running = [x for x in live if x.poll() is None]
            if len(running) >= 2 and "seg" in " ".join(map(str, cmd)):
                refused[0] += 1
                return Refused(k["stderr"])
            pr = real(cmd, *a, **k)
            live.append(pr)
            peak[0] = max(peak[0], len([x for x in live if x.poll() is None]))
            return pr
        msgs = []
        out = self.d / "refuse.mp4"
        p = self.project()
        folder = self.d / "refuse_dir"
        folder.mkdir(exist_ok=True)
        with mock.patch.object(P.subprocess, "Popen", popen), mock.patch.object(P, "LOG_FILE", self.d / "run.log"), mock.patch.object(P, "RETRY_DELAYS", (.05,) * 5):
            P.render(FF, p, folder, out, "cpu", dict(OPTS), msgs.append, None, lambda note, gate: p, 4)
        self.assertGreater(refused[0], 0)
        self.assertTrue(any("giảm xuống ×" in m for m in msgs), msgs[-6:])
        v, a, f = self.info(out)
        self.assertAlmostEqual(float(f["duration"]), R.length(p), delta=.3)
        self.assertTrue((self.d / "run.log").is_file())
        self.assertIn("card từ chối mở thêm phiên", (self.d / "run.log").read_text(encoding="utf-8"))

    def test_card_busy_for_a_while_waits_and_retries_only_that_segment(self):
        """Card dang ban (vd. SmartCut dung GPU): mot doan bi tu choi 3 lan lien tiep roi duoc. Phai CHO va chay lai chi doan do, ra video dung, KHONG bo ca lan xuat."""
        real = subprocess.Popen
        starts = {}

        def popen(cmd, *a, **k):
            joined = " ".join(map(str, cmd))
            if "seg1.mp4" in joined and ("-i" in cmd or "-f" in cmd):
                starts["seg1"] = starts.get("seg1", 0) + 1
                if starts["seg1"] <= 3:
                    k["stderr"].write(b"[h264_nvenc @ 0x1] OpenEncodeSessionEx failed: out of memory (10)\n")
                    k["stderr"].flush()
                    return real([sys.executable, "-c", "import sys; sys.exit(1)"], *a, **k)
            if "seg0.mp4" in joined:
                starts["seg0"] = starts.get("seg0", 0) + 1
            return real(cmd, *a, **k)
        msgs = []
        p = self.project()
        folder = self.d / "busy_dir"
        folder.mkdir(exist_ok=True)
        out = self.d / "busy.mp4"
        with mock.patch.object(P.subprocess, "Popen", popen), mock.patch.object(P, "LOG_FILE", self.d / "busy.log"), mock.patch.object(P, "RETRY_DELAYS", (.05,) * 5):
            P.render(FF, p, folder, out, "cpu", dict(OPTS), msgs.append, None, lambda note, gate: p, 2)
        self.assertEqual(starts["seg1"], 4)                                               # 3 lan bi tu choi + 1 lan chay duoc
        self.assertEqual(starts["seg0"], 1)                                               # doan khac khong bi lam lai
        self.assertTrue(any("thử lại" in m or "giảm xuống" in m for m in msgs), msgs[-6:])
        v, a, f = self.info(out)
        self.assertAlmostEqual(float(f["duration"]), R.length(p), delta=.3)

    def test_gpu_error_mid_way_is_retried_before_giving_the_encoder_up(self):
        """Bo ma hoa phan cung loi LAN DAU (khong phai tu choi phien): thu lai doan do truoc, khong sang CPU ngay."""
        real = subprocess.Popen
        starts = {"n": 0}

        def popen(cmd, *a, **k):
            if "seg1.mp4" in " ".join(map(str, cmd)) and starts["n"] == 0:
                starts["n"] += 1
                k["stderr"].write(b"Invalid data found when processing input\n")
                k["stderr"].flush()
                return real([sys.executable, "-c", "import sys; sys.exit(3)"], *a, **k)
            return real(cmd, *a, **k)
        p = self.project()
        folder = self.d / "hwretry_dir"
        folder.mkdir(exist_ok=True)
        out = self.d / "hwretry.mp4"
        with mock.patch.object(P, "HW", P.HW + ("cpu",)), mock.patch.object(P.subprocess, "Popen", popen), mock.patch.object(P, "RETRY_DELAYS", (.05,) * 5):
            P.render(FF, p, folder, out, "cpu", dict(OPTS), lambda m: None, None, lambda note, gate: p, 2)
        self.assertEqual(starts["n"], 1)
        v, a, f = self.info(out)
        self.assertAlmostEqual(float(f["duration"]), R.length(p), delta=.3)

    def test_gpu_gives_up_after_the_retries_and_reports_the_last_error(self):
        real = subprocess.Popen

        def popen(cmd, *a, **k):
            if "seg1.mp4" in " ".join(map(str, cmd)):
                k["stderr"].write(b"Invalid data found when processing input\n")
                k["stderr"].flush()
                return real([sys.executable, "-c", "import sys; sys.exit(3)"], *a, **k)
            return real(cmd, *a, **k)
        p = self.project()
        folder = self.d / "hwgive_dir"
        folder.mkdir(exist_ok=True)
        with mock.patch.object(P, "HW", P.HW + ("cpu",)), mock.patch.object(P.subprocess, "Popen", popen), mock.patch.object(P, "RETRY_DELAYS", (.05,) * 5):
            with self.assertRaises(P.ParallelFailed) as cm:
                P.render(FF, p, folder, self.d / "hwgive.mp4", "cpu", dict(OPTS), lambda m: None, None, lambda note, gate: p, 2)
        self.assertIn("Invalid data", str(cm.exception))

    def test_other_errors_still_fall_back_instead_of_retrying(self):
        real = subprocess.Popen

        def popen(cmd, *a, **k):
            if "seg1" in " ".join(map(str, cmd)):
                k["stderr"].write(b"Invalid data found when processing input\n")
                k["stderr"].flush()
                return real([sys.executable, "-c", "import sys; sys.exit(3)"], *a, **dict(k, stderr=k["stderr"]))
            return real(cmd, *a, **k)
        p = self.project()
        folder = self.d / "other_dir"
        folder.mkdir(exist_ok=True)
        with mock.patch.object(P.subprocess, "Popen", popen), self.assertRaises(P.ParallelFailed):
            P.render(FF, p, folder, self.d / "other.mp4", "cpu", dict(OPTS), lambda m: None, None, lambda note, gate: p, 2)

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
