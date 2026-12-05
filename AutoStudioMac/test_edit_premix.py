"""Xuat Edit voi hang tram lop giong: tron san thanh 1 lop (ffmpeg that)."""
import os, shutil, subprocess, sys, tempfile, unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import edit_premix as PM
import edit_render as R

FF = shutil.which("ffmpeg")
if os.environ.get("AUTOSTUDIO_REQUIRE_FFMPEG") and not FF:
    raise RuntimeError("CI: ffmpeg not found on PATH")


def sh(*a):
    r = subprocess.run([FF, "-v", "error", "-nostdin", "-y", *a], capture_output=True)
    assert r.returncode == 0, r.stderr.decode()[-400:]


def pcm(path, sr=48000, ch=2, start=None, dur=None):
    a = [FF, "-v", "error", "-nostdin"]
    if start is not None:
        a += ["-ss", str(start)]
    if dur is not None:
        a += ["-t", str(dur)]
    out = subprocess.run(a + ["-i", str(path), "-vn", "-ac", str(ch), "-ar", str(sr), "-f", "s16le", "-"], capture_output=True).stdout
    return np.frombuffer(out, "<i2").astype(np.float64)


def rms(x):
    return float(np.sqrt((x ** 2).mean())) if len(x) else 0.


@unittest.skipUnless(FF, "can ffmpeg")
class Premix(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d = Path(tempfile.mkdtemp())
        cls.tone = cls.d / "tone.wav"                          # mono 24 kHz 0.4 s, nhu giong TTS
        sh("-f", "lavfi", "-i", "sine=frequency=500:duration=0.4:sample_rate=24000", "-af", "volume=3.2", "-ac", "1", "-c:a", "pcm_s16le", str(cls.tone))
        cls.video = cls.d / "v.mp4"
        sh("-f", "lavfi", "-i", "color=c=0x203040:s=320x180:r=25:d=14", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-an", str(cls.video))

    def layers(self, n, step=.5, **kw):
        return [dict(kind="audio", path=str(self.tone), start=round(i * step, 3), end=round(i * step + .4, 3), raw=.4, gain=1., speed=1., pitch=False, **kw) for i in range(n)]

    def test_level_matches_normal_path(self):
        # 20 cau (duong thuong, <=32 lop) so voi premix cung 20 cau: cung muc tieng, cung vi tri
        lay = self.layers(20)
        p = dict(size="1920 × 1080", fps=25, source_gain=.25, clips=[dict(path=str(self.video), **{"in": 0., "out": 12.})], audio=lay, layers=[])
        a = self.d / "normal.wav"
        R.mix_audio(FF, p, str(a), 0., 12.)
        b = self.d / "pre.wav"
        PM.premix(FF, lay, 12., b)
        xa, xb = pcm(a, 44100, 2), pcm(b, 44100, 2)
        n = min(len(xa), len(xb))
        self.assertGreater(n, 44100 * 2 * 11)
        for t in (0.0, 3.0, 6.5, 9.5):                          # cua so co tieng
            s, e = int(t * 44100) * 2, int((t + .35) * 44100) * 2
            ra, rb = rms(xa[s:e]), rms(xb[s:e])
            self.assertGreater(ra, 1000)
            self.assertAlmostEqual(rb / ra, 1., delta=.04, msg=str(t))
        s, e = int(10.45 * 44100) * 2, int(10.95 * 44100) * 2    # khoang lang sau cau cuoi (cau cuoi bat dau 9.5 s)
        self.assertLess(rms(xb[s:e]), 50)
        d = np.abs(xa[:n] - xb[:n])
        self.assertLess(np.percentile(d, 99.5), 900)            # khac nhau chi do lam tron / lay mau lai, khong lech gio

    def test_duration_exact_and_stereo_48k(self):
        b = self.d / "dur.wav"
        PM.premix(FF, self.layers(5), 9.25, b)
        import wave
        w = wave.open(str(b))
        self.assertEqual((w.getnchannels(), w.getframerate(), w.getnframes()), (2, 48000, int(round(9.25 * 48000))))
        w.close()

    def test_rf64_for_very_long_mix(self):
        # tren ~6 gio WAV thuong (4 GB) khong ghi duoc: premix ghi RF64. Ep nguong xuong de tep nho cung di duong RF64 va ffmpeg doc nhu WAV thuong.
        normal, big = self.d / "n.wav", self.d / "big.wav"
        lay = self.layers(8)
        PM.premix(FF, lay, 6.0, normal)
        old = PM.WAV_BIG
        PM.WAV_BIG = 1000
        try:
            PM.premix(FF, lay, 6.0, big)
        finally:
            PM.WAV_BIG = old
        self.assertEqual(big.read_bytes()[:4], b"RF64")
        self.assertEqual(normal.read_bytes()[:4], b"RIFF")
        self.assertEqual(big.stat().st_size, 80 + int(round(6.0 * 48000)) * 4)
        a, b = pcm(normal), pcm(big)
        self.assertEqual(len(a), len(b))
        self.assertEqual(len(b), int(round(6.0 * 48000)) * 2)
        self.assertLess(float(np.abs(a - b).max()), 2)
        # va dua vao mot lop tieng nhu bai that: ffmpeg phai thay dung 6 giay
        r = subprocess.run([FF, "-hide_banner", "-i", str(big)], capture_output=True)
        self.assertIn(b"Duration: 00:00:06.00", r.stderr)

    def test_speed_and_gain_follow_layer(self):
        lay = self.layers(1)
        lay[0].update(speed=1.25, gain=.5, end=.32)
        b = self.d / "sg.wav"
        PM.premix(FF, lay, 1., b)
        x = pcm(b, 48000, 2)
        loud = rms(x[:int(.30 * 48000) * 2])
        self.assertAlmostEqual(loud, rms(pcm(self.tone, 48000, 2)[:int(.30 * 48000) * 2]) * .5, delta=900)
        self.assertLess(rms(x[int(.4 * 48000) * 2:]), 40)       # sau diem ket thuc cua lop: im lang

    def test_cancel_leaves_no_file(self):
        import threading
        ev = threading.Event()
        ev.set()
        b = self.d / "cancel.wav"
        with self.assertRaises(InterruptedError):
            PM.premix(FF, self.layers(30), 20., b, cancel=ev)
        self.assertFalse(b.exists())
        self.assertFalse(Path(str(b) + ".part").exists())

    def test_bad_file_named(self):
        bad = self.d / "hong.wav"
        bad.write_bytes(b"khong phai audio")
        lay = self.layers(3)
        lay[1]["path"] = str(bad)
        with self.assertRaises(ValueError) as cm:
            PM.premix(FF, lay, 3., self.d / "bad.wav")
        self.assertIn("hong.wav", str(cm.exception))

    def test_export_with_many_voice_layers(self):
        # 150 cau > 32 lop: truoc day bi chan; gio xuat duoc, co tieng dung cho
        lay = self.layers(26, step=.5)
        all_layers = lay + [dict(l, start=round(l["start"] + .1, 3), end=round(l["end"] + .1, 3)) for l in lay] \
            + [dict(l, start=round(l["start"] + .2, 3), end=round(l["end"] + .2, 3)) for l in lay]      # 78 lop, chong nhau nhe
        self.assertGreater(len(all_layers), 32)
        p = dict(size="1920 × 1080", fps=25, source_gain=0., clips=[dict(path=str(self.video), **{"in": 0., "out": 14.})], audio=all_layers, layers=[])
        with self.assertRaises(ValueError):
            R.build(FF, p, self.d, "cpu", self.d / "o.mp4")       # build truc tiep van chan (giu hanh vi cu)
        msgs = []
        dest = self.d / "out.mp4"
        R.render(FF, p, dest, auto=False, notify=msgs.append)
        self.assertTrue(dest.is_file() and dest.stat().st_size > 0)
        self.assertTrue(any("Đang trộn" in m and "%" in m for m in msgs), msgs[:5])
        x = pcm(dest, 48000, 2)
        self.assertGreater(len(x), 48000 * 2 * 13)
        self.assertGreater(rms(x[int(1.0 * 48000) * 2:int(1.3 * 48000) * 2]), 1000)     # co giong o 1.0-1.3 s
        self.assertLess(rms(x[int(13.3 * 48000) * 2:int(13.9 * 48000) * 2]), 60)         # het cau (cau cuoi het ~13.1 s): im lang
        self.assertFalse(list(self.d.glob(".autoedit-*")))        # thu muc tam da don

    def test_needed_threshold(self):
        self.assertFalse(PM.needed(dict(audio=[1] * 32)))
        self.assertTrue(PM.needed(dict(audio=[1] * 33)))
        self.assertFalse(PM.needed(dict(audio=[1] * 500), {"audio": "Không âm thanh"}))


if __name__ == "__main__":
    unittest.main()
