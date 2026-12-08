"""Xuat Edit khi GPU ban tam thoi (vd. SmartCut dang dung card): cho + thu lai truoc khi bo GPU, ghi LY DO vao nhat ky, don thu muc tam bo lai."""
import json, os, shutil, subprocess, sys, tempfile, time, unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import edit_parallel as P
import edit_render as R

FF = shutil.which("ffmpeg")
FP = shutil.which("ffprobe")
if os.environ.get("AUTOSTUDIO_REQUIRE_FFMPEG") and not (FF and FP):
    raise RuntimeError("CI: ffmpeg/ffprobe not found on PATH, render tests would be skipped")

BUSY = b"[h264_nvenc @ 0x1] OpenEncodeSessionEx failed: out of memory (10)\n"


def old(path, hours):
    t = time.time() - hours * 3600
    os.utime(path, (t, t))


class Cleanup(unittest.TestCase):
    def test_only_old_leftover_temp_folders_are_removed(self):
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            stale, fresh, active = td / ".autoedit-stale", td / ".autoedit-fresh", td / ".autoedit-active"
            for d in (stale, fresh, active):
                d.mkdir()
                (d / "seg0.mp4").write_bytes(b"x" * 10)
            other, mine = td / "Phim-01", td / "ket-qua.mp4"
            other.mkdir()
            (other / "keep.txt").write_text("giu")
            mine.write_bytes(b"video")
            old(stale / "seg0.mp4", 30)
            old(stale, 30)
            old(fresh, 2)                                                         # moi 2 gio: chua cu
            old(fresh / "seg0.mp4", 2)
            old(active, 30)                                                       # thu muc cu nhung ben trong vua duoc ghi (lan xuat dang chay)
            self.assertEqual(P.clean_stale_temp(td), 1)
            self.assertFalse(stale.exists())
            self.assertTrue(fresh.exists())                                       # chua den 24 gio: giu
            self.assertTrue(active.exists())                                      # co tep moi ben trong: khong dung toi
            self.assertTrue(other.is_dir() and (other / "keep.txt").read_text() == "giu")
            self.assertEqual(mine.read_bytes(), b"video")                         # chi xoa thu muc `.autoedit-*`: tep / thu muc khac cua nguoi dung nguyen ven
            self.assertEqual(P.clean_stale_temp(td, now=lambda: time.time() + 100 * 3600), 2)   # 100 gio sau: nhung thu muc con lai deu cu
            self.assertTrue(other.is_dir() and mine.is_file())

    def test_missing_or_broken_parent_is_ignored(self):
        self.assertEqual(P.clean_stale_temp("/khong/co/thu/muc/nay"), 0)
        with tempfile.TemporaryDirectory() as td:
            f = Path(td) / "tep.txt"
            f.write_text("x")
            self.assertEqual(P.clean_stale_temp(f), 0)


@unittest.skipUnless(FF and FP, "can ffmpeg + ffprobe")
class Fallback(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d = Path(tempfile.mkdtemp(prefix="fb-"))
        subprocess.run([FF, "-y", "-loglevel", "error", "-f", "lavfi", "-i", "testsrc2=s=640x360:d=2:r=30", "-f", "lavfi", "-i", "sine=d=2", "-shortest", "-pix_fmt", "yuv420p", str(cls.d / "v.mp4")], check=True)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.d, ignore_errors=True)

    def project(self):
        return dict(clips=[dict(path=str(self.d / "v.mp4"), **{"in": 0., "out": 2.}, max=2., audio=True)], audio=[], size="1280 × 720", fps=30, source_gain=1, layers=[])

    def opts(self):
        return dict(R.EXPORT_DEFAULTS, res="720P", encoder="Tự động", jobs=1)

    def fake(self, busy_for, calls):
        """Popen gia: lenh dung bo ma hoa phan cung (nvenc/qsv/amf) bi tu choi; ban cpu chay that."""
        real = subprocess.Popen

        def popen(cmd, *a, **k):
            joined = " ".join(map(str, cmd))
            for hw in ("nvenc", "qsv", "amf"):
                if "h264_" + hw in joined and "video" in joined:
                    calls.append(hw)
                    k["stderr"].write(BUSY if hw in busy_for else b"Unknown encoder 'h264_%s'\n" % hw.encode())
                    k["stderr"].flush()
                    return real([sys.executable, "-c", "import sys; sys.exit(1)"], *a, **k)
            return real(cmd, *a, **k)
        return popen

    def test_busy_gpu_is_retried_a_few_times_then_dropped_with_its_reason(self):
        calls, msgs = [], []
        dest = self.d / "busy.mp4"
        log = self.d / "busy.log"
        with mock.patch.object(R.subprocess, "Popen", self.fake({"nvenc"}, calls)), mock.patch.object(P, "LOG_FILE", log), mock.patch.object(P, "RETRY_DELAYS", (.02, .02, .02, .02, .02)):
            res = R.render(FF, self.project(), dest, True, msgs.append, None, self.opts())
        enc, sec = res
        self.assertEqual(enc, "cpu")
        self.assertTrue(dest.is_file() and dest.stat().st_size > 0)
        self.assertEqual(calls.count("nvenc"), 4)                                  # 1 lan dau + 3 lan thu lai (khong bo ngay o lan dau)
        self.assertEqual(sum("đang bận" in m for m in msgs), 3)                    # moi lan cho deu bao tren thanh trang thai
        self.assertTrue(any("NVENC không dùng được" in m and "card hết bộ nhớ" in m for m in msgs), msgs)
        names = [e for e, _ in res.fallbacks]
        self.assertEqual(names[0], "nvenc")
        self.assertIn("card hết bộ nhớ", dict(res.fallbacks)["nvenc"])
        self.assertIn("NVENC bị bỏ: card hết bộ nhớ", log.read_text(encoding="utf-8"))   # co ly do trong nhat ky

    def test_other_gpu_failure_is_not_retried_but_still_explained(self):
        calls, msgs = [], []
        dest = self.d / "other.mp4"
        log = self.d / "other.log"
        with mock.patch.object(R.subprocess, "Popen", self.fake(set(), calls)), mock.patch.object(P, "LOG_FILE", log), mock.patch.object(P, "RETRY_DELAYS", (.02,) * 5):
            res = R.render(FF, self.project(), dest, True, msgs.append, None, self.opts())
        self.assertEqual(res[0], "cpu")
        self.assertEqual(calls.count("nvenc"), 1)                                  # loi khong phai do ban / het phien: khong cho, sang bo ke tiep ngay
        self.assertFalse(any("đang bận" in m for m in msgs))
        text = log.read_text(encoding="utf-8")
        self.assertIn("NVENC bị bỏ", text)
        self.assertIn("Unknown encoder", text)                                     # khong nhan ra: ghi nguyen dong loi cuoi

    def test_cpu_only_export_has_no_fallbacks_and_still_unpacks_as_a_pair(self):
        dest = self.d / "cpu.mp4"
        log = self.d / "cpu.log"
        with mock.patch.object(P, "LOG_FILE", log):
            res = R.render(FF, self.project(), dest, False, lambda m: None, None, dict(self.opts(), encoder="Chỉ CPU"))
        enc, sec = res
        self.assertEqual(enc, "cpu")
        self.assertEqual(res.fallbacks, [])
        self.assertEqual(res, (enc, sec))
        self.assertFalse(log.exists())                                             # khong co gi bi bo thi khong ghi nhat ky

    def test_cancel_during_the_wait_stops_at_once(self):
        import threading
        ev, calls = threading.Event(), []
        dest = self.d / "cancel.mp4"
        timer = threading.Timer(.5, ev.set)
        timer.start()
        t0 = time.monotonic()
        with mock.patch.object(R.subprocess, "Popen", self.fake({"nvenc"}, calls)), mock.patch.object(P, "LOG_FILE", self.d / "c.log"), mock.patch.object(P, "RETRY_DELAYS", (30., 30., 30.)):
            with self.assertRaises(InterruptedError):
                R.render(FF, self.project(), dest, True, lambda m: None, ev, self.opts())
        timer.cancel()
        self.assertLess(time.monotonic() - t0, 10)                                 # dang cho 30 giay ma bam Dung la dung ngay, khong doi het
        self.assertFalse(dest.exists())

    def test_old_temp_folder_next_to_the_output_is_cleaned_by_the_next_export(self):
        out_dir = self.d / "xuat"
        out_dir.mkdir()
        leftover = out_dir / ".autoedit-abc123"
        leftover.mkdir()
        (leftover / "seg0.mp4").write_bytes(b"x" * 100)
        old(leftover / "seg0.mp4", 48)
        old(leftover, 48)
        keep = out_dir / "video-cu.mp4"
        keep.write_bytes(b"cu")
        with mock.patch.object(P, "LOG_FILE", self.d / "t.log"):
            R.render(FF, self.project(), out_dir / "moi.mp4", False, lambda m: None, None, dict(self.opts(), encoder="Chỉ CPU"))
        self.assertFalse(leftover.exists())
        self.assertEqual(keep.read_bytes(), b"cu")                                 # video cu cua nguoi dung khong dung toi
        self.assertTrue((out_dir / "moi.mp4").is_file())
        self.assertEqual([x.name for x in out_dir.glob(".autoedit-*")], [])        # thu muc tam cua chinh lan xuat nay cung da xoa


if __name__ == "__main__":
    unittest.main()
