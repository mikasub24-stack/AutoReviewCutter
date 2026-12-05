"""Kiem tra hop thoai Xuat: do phan giai, ma hoa, dinh dang, FPS, am thanh, tep di kem (render ffmpeg that)."""
import json, os, shutil, subprocess, sys, tempfile, unittest
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import edit_render as R

FF = shutil.which("ffmpeg")
FP = shutil.which("ffprobe")
if os.environ.get("AUTOSTUDIO_REQUIRE_FFMPEG") and not (FF and shutil.which('ffprobe')):
    raise RuntimeError("CI: ffmpeg/ffprobe not found on PATH, render tests would be skipped")


def info(path):
    r = subprocess.run([FP, "-v", "error", "-show_streams", "-show_format", "-of", "json", str(path)], capture_output=True, text=True)
    d = json.loads(r.stdout)
    v = next((s for s in d["streams"] if s["codec_type"] == "video"), None)
    a = next((s for s in d["streams"] if s["codec_type"] == "audio"), None)
    return v, a, d["format"]


class Pure(unittest.TestCase):
    def test_out_size(self):
        p = {"size": "1920 × 1080"}
        self.assertEqual(R.out_size(p, {"res": "720P"}), (1280, 720))
        self.assertEqual(R.out_size(p, {"res": "1080P"}), (1920, 1080))
        self.assertEqual(R.out_size(p, {"res": "4K"}), (3840, 2160))
        self.assertEqual(R.out_size(p, {"res": "480P"}), (854, 480))
        self.assertEqual(R.out_size({"size": "1080 × 1920"}, {"res": "720P"}), (720, 1280))
        self.assertEqual(R.out_size({"size": "1080 × 1080"}, {"res": "2K"}), (1440, 1440))
        self.assertEqual(R.out_size(p, {"res": "Theo khung hình"}), (1920, 1080))

    def test_estimates(self):
        p = {"size": "1920 × 1080", "clips": [{"in": 0, "out": 60}], "audio": [], "layers": []}
        base = R.est_size_mb(p, {"res": "1080P", "fps": 30, "codec": "H.264", "quality": "Được đề xuất", "audio": "AAC 192 kbps"})
        self.assertTrue(50 < base < 80, base)
        self.assertLess(R.est_size_mb(p, {"res": "1080P", "fps": 30, "codec": "HEVC (H.265)", "quality": "Được đề xuất", "audio": "AAC 192 kbps"}), base)
        self.assertLess(R.est_size_mb(p, {"res": "720P", "fps": 30, "codec": "H.264", "quality": "Được đề xuất", "audio": "AAC 192 kbps"}), base)
        self.assertGreater(R.est_size_mb(p, {"res": "1080P", "fps": 30, "codec": "H.264", "quality": "Cao", "audio": "AAC 192 kbps"}), base)
        self.assertAlmostEqual(R.est_size_mb(p, {"res": "1080P", "fps": 30, "codec": "H.264", "quality": "Tùy chỉnh", "custom_mbps": 8, "audio": "Không âm thanh"}), 60.0, delta=.1)

    def test_video_args(self):
        a = R.video_args("cpu", "HEVC (H.265)", "Cao", 10)
        self.assertIn("libx265", a); self.assertIn("hvc1", a); self.assertIn("-crf", a)
        a = R.video_args("nvenc", "H.264", "Tùy chỉnh", 12)
        self.assertIn("h264_nvenc", a); self.assertIn("12.00M", a); self.assertNotIn("-cq", a)
        for enc in ("qsv", "amf"):
            self.assertTrue(R.video_args(enc, "H.264", "Thấp", 10))

    def test_srt(self):
        t = R.srt_text([{"kind": "text", "text": "B", "start": 3.5, "end": 4}, {"kind": "text", "text": "A", "start": 1, "end": 2.25}, {"kind": "image"}])
        self.assertTrue(t.startswith("1\n00:00:01,000 --> 00:00:02,250\nA\n"), t)
        self.assertIn("2\n00:00:03,500 --> 00:00:04,000\nB", t)


@unittest.skipUnless(FF and FP, "can ffmpeg + ffprobe")
class Render(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d = Path(tempfile.mkdtemp(prefix="exp-"))
        subprocess.run([FF, "-y", "-loglevel", "error", "-f", "lavfi", "-i", "testsrc2=s=1280x720:d=2:r=30", "-f", "lavfi", "-i", "sine=d=2", "-shortest", "-pix_fmt", "yuv420p", str(cls.d / "v.mp4")], check=True)

    def project(self):
        return dict(clips=[dict(path=str(self.d / "v.mp4"), **{"in": 0., "out": 2.}, max=2., audio=True)], audio=[], size="1920 × 1080", fps=30, source_gain=1,
                    layers=[dict(kind="text", text="Xin chào", font="Be Vietnam Pro", font_file="@Be Vietnam Pro", look="Viền đen", start=.2, end=1.8, x=.5, y=.8, size=.08)])

    def go(self, name, **o):
        opts = dict(R.EXPORT_DEFAULTS); opts.update(o)
        dest = self.d / name
        R.render(FF, self.project(), dest, auto=False, opts=opts)
        return dest

    def test_720p_h264_mp4(self):
        v, a, f = info(self.go("a.mp4", res="720P"))
        self.assertEqual((v["width"], v["height"], v["codec_name"]), (1280, 720, "h264"))
        self.assertEqual(a["codec_name"], "aac")

    def test_480p_hevc_mov_50fps(self):
        v, a, f = info(self.go("b.mov", res="480P", codec="HEVC (H.265)", fmt="mov", fps=50))
        self.assertEqual((v["width"], v["height"], v["codec_name"]), (854, 480, "hevc"))
        num, den = map(int, v["avg_frame_rate"].split("/"))
        self.assertAlmostEqual(num / den, 50, delta=1)
        self.assertIn("mov", f["format_name"])

    def test_no_audio_and_custom_bitrate(self):
        v, a, f = info(self.go("c.mp4", res="720P", audio="Không âm thanh", quality="Tùy chỉnh", custom_mbps=3))
        self.assertIsNone(a)
        self.assertLess(int(f["bit_rate"]), 6_000_000)

    def test_extras(self):
        d = self.go("e.mp4", res="480P", cover=True, cover_t=1.0, srt=True, mp3=True)
        for ext in ("_bia.jpg", ".srt", ".mp3"):
            f = Path(str(d.with_suffix("")) + ext)
            self.assertTrue(f.is_file() and f.stat().st_size > 20, ext)
        self.assertIn("Xin chào", Path(str(d.with_suffix("")) + ".srt").read_text(encoding="utf-8-sig"))

    def test_quality_changes_size(self):
        low = self.go("q1.mp4", res="720P", quality="Thấp").stat().st_size
        high = self.go("q2.mp4", res="720P", quality="Cao").stat().st_size
        self.assertLess(low, high)

    def test_default_path_unchanged(self):
        dest = self.d / "old.mp4"
        R.render(FF, self.project(), dest, auto=False)
        v, a, f = info(dest)
        self.assertEqual((v["width"], v["height"]), (1920, 1080))


if __name__ == "__main__":
    unittest.main()
