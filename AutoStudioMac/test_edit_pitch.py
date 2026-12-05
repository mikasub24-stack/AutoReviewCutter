"""Cao do rieng (nua cung) + «Ap cho tat ca giong» trong Edit."""
import copy
import math
import shutil
import struct
import subprocess
import tempfile
import unittest
import wave
from pathlib import Path

from PIL import Image

import edit_align as A
import edit_render as R


def sine(path, hz, seconds=2.0):
    with wave.open(str(path), "wb") as w:
        w.setparams((1, 2, 48000, 0, "NONE", "not compressed"))
        w.writeframes(b"".join(struct.pack("<h", int(9000 * math.sin(2 * math.pi * hz * i / 48000))) for i in range(int(48000 * seconds))))


def dominant_hz(pcm_bytes, rate=48000):
    """Tan so manh nhat bang cach dem diem cat 0 (don am, khong can numpy)."""
    v = [x[0] for x in struct.iter_unpack("<h", pcm_bytes)]
    v = v[rate // 5: -rate // 5]  # bo dau/cuoi de tranh hieu ung bien
    crossings = sum(1 for a, b in zip(v, v[1:]) if a < 0 <= b)
    return crossings / (len(v) / rate)


def run_filters(ff, src, clip, td):
    out = Path(td) / "o.wav"
    af = R.voice_filters(clip)
    subprocess.run([ff, "-y", "-loglevel", "error", "-i", str(src), "-af", af, "-ac", "1", "-ar", "48000", "-c:a", "pcm_s16le", str(out)], check=True)
    with wave.open(str(out), "rb") as w:
        return w.getnframes() / w.getframerate(), dominant_hz(w.readframes(w.getnframes()))


class TestVoiceShiftFilters(unittest.TestCase):
    def test_zero_or_invalid_adds_nothing(self):
        base = R.voice_filters(dict(speed=1.))
        for bad in (0, 0.0, None, "", "abc", .004):
            self.assertEqual(R.voice_filters(dict(speed=1., semitones=bad)), base, bad)
        self.assertEqual(R.voice_shift(dict(semitones=0)), ())

    def test_octave_filters_and_clamp(self):
        f = R.voice_shift(dict(semitones=12))
        self.assertEqual(f[0], "asetrate=96000")
        self.assertTrue(f[2].startswith("atempo=0.5"))
        self.assertEqual(R.voice_shift(dict(semitones=99)), f)             # gioi han +12
        self.assertEqual(R.voice_shift(dict(semitones=-99))[0], "asetrate=24000")

    def test_pitch_shift_keeps_length_and_moves_frequency(self):
        ff = shutil.which("ffmpeg")
        self.assertTrue(ff, "FFmpeg is required")
        with tempfile.TemporaryDirectory() as td:
            src = Path(td) / "a.wav"
            sine(src, 440)
            base_len, base_hz = run_filters(ff, src, dict(speed=1.), td)
            self.assertAlmostEqual(base_hz, 440, delta=8)
            for st, want in ((12, 880), (-12, 220), (5, 440 * 2 ** (5 / 12)), (-3, 440 * 2 ** (-3 / 12))):
                n, hz = run_filters(ff, src, dict(speed=1., semitones=st), td)
                self.assertAlmostEqual(hz, want, delta=want * .03, msg="semitones=%s" % st)
                self.assertAlmostEqual(n, base_len, delta=.08, msg="do dai khong duoc doi")

    def test_shift_with_speed_changes_length_only_by_speed(self):
        ff = shutil.which("ffmpeg")
        with tempfile.TemporaryDirectory() as td:
            src = Path(td) / "a.wav"
            sine(src, 440)
            n, hz = run_filters(ff, src, dict(speed=1.25, semitones=7), td)
            self.assertAlmostEqual(n, 2.0 / 1.25, delta=.1)
            self.assertAlmostEqual(hz, 440 * 2 ** (7 / 12), delta=440 * 2 ** (7 / 12) * .03)

    def test_export_uses_semitones(self):
        ff = shutil.which("ffmpeg")
        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            src = d / "v.wav"
            sine(src, 440, 2.5)
            still = d / "s.png"
            Image.new("RGB", (256, 144), (30, 40, 60)).save(still)
            R.SIZES["256 × 144"] = (256, 144)
            rec = dict(path=str(src), start=0., end=2.5, raw=2.5, gain=1, speed=1., pitch=False, semitones=12)
            p = dict(size="256 × 144", fps=24, clips=[dict(path=str(still), out=2.5, audio=False, **{"in": 0.})], layers=[], audio=[rec])
            mp4 = d / "o.mp4"
            R.render(ff, p, mp4, auto=False)
            pcm = subprocess.check_output([ff, "-loglevel", "error", "-i", str(mp4), "-vn", "-ac", "1", "-ar", "48000", "-f", "s16le", "-c:a", "pcm_s16le", "-"])
            self.assertAlmostEqual(dominant_hz(pcm), 880, delta=30)


class TestApplyVoiceAll(unittest.TestCase):
    def project(self, tagged=True):
        a = []
        for i in range(4):
            q = dict(kind="audio", path="/x/%d.mp3" % i, start=i * 3., end=i * 3. + 2., raw=2., gain=1., speed=1. + i * .1, pitch=False)
            if tagged:
                q["cue"] = i + 1
            a.append(q)
        a.append(dict(kind="audio", path="/x/music.mp3", start=0., end=120., raw=120., gain=.3, speed=1., pitch=False))
        return dict(clips=[], audio=a, layers=[])

    def test_applies_to_every_voice_but_not_music_or_timing(self):
        p = self.project()
        before = copy.deepcopy(p)
        n = A.apply_voice_all(p, "Ấm áp", 3., .8, pitch=True)
        self.assertEqual(n, 4)
        for i in range(4):
            a = p["audio"][i]
            self.assertEqual((a["voice_fx"], a["semitones"], a["gain"], a["pitch"]), ("Ấm áp", 3., .8, True))
            for k in ("start", "end", "speed", "raw", "cue", "path"):
                self.assertEqual(a[k], before["audio"][i][k], k)       # moc thoi gian va toc do tung doan giu nguyen
        self.assertEqual(p["audio"][4], before["audio"][4])             # nhac nen khong bi dong toi

    def test_extra_layer_and_reset(self):
        p = self.project(tagged=False)                                   # khong co cue: doan ngan la giong, nhac dai bi bo
        self.assertEqual(A.apply_voice_all(p, "Rõ lời", 0., 1., extra=(4,)), 5)
        self.assertEqual(p["audio"][4]["voice_fx"], "Rõ lời")
        self.assertNotIn("semitones", p["audio"][0])
        self.assertEqual(A.apply_voice_all(p, "Không", 0., 1., extra=(4,)), 5)
        self.assertNotIn("voice_fx", p["audio"][0])
        self.assertEqual(p["audio"][0]["pitch"], False)                  # pitch=None khong dong toi cong tac

    def test_pitch_none_keeps_switch(self):
        p = self.project()
        p["audio"][1]["pitch"] = True
        A.apply_voice_all(p, "Không", 2., 1.)
        self.assertTrue(p["audio"][1]["pitch"])
        self.assertFalse(p["audio"][0]["pitch"])

    def test_aligned_project_still_aligns_after_apply_all(self):
        """Do dai doan giong khong doi nen plan/describe van chay nhu truoc khi ap."""
        p = self.project()
        a = [x["end"] - x["start"] for x in p["audio"][:4]]
        A.apply_voice_all(p, "Ngọt ngào", -4., 1.2, pitch=True)
        self.assertEqual([x["end"] - x["start"] for x in p["audio"][:4]], a)
        self.assertEqual(len(A.voice_pieces(p)), 4)



class TestCutsToClips(unittest.TestCase):
    """SmartCut -> Edit: canh thanh clip, khong dong toi video goc."""

    def make(self, d, name, seconds, audio):
        ff = shutil.which("ffmpeg")
        args = [ff, "-y", "-loglevel", "error", "-f", "lavfi", "-i", "testsrc2=s=160x90:r=10"]
        if audio:
            args += ["-f", "lavfi", "-i", "sine=f=300:r=44100"]
        args += ["-t", str(seconds), "-c:v", "libx264", "-pix_fmt", "yuv420p"] + (["-c:a", "aac", "-shortest"] if audio else []) + [str(Path(d) / name)]
        subprocess.run(args, check=True)
        return str(Path(d) / name)

    def test_cuts_become_clips(self):
        ff = shutil.which("ffmpeg")
        with tempfile.TemporaryDirectory() as td:
            a = self.make(td, "a.mp4", 6, True)
            b = self.make(td, "b.mp4", 4, False)
            import hashlib
            h = hashlib.sha256(Path(a).read_bytes()).hexdigest()
            clips = A.cuts_to_clips(ff, [(a, 1., 2.), (b, 0., 3.), (a, 5., 5.), (b, 3.99, .01), (a, -2., 1.)])
            self.assertEqual(len(clips), 4)                              # canh .01 giay bi bo
            self.assertEqual((clips[0]["in"], clips[0]["out"]), (1., 3.))
            self.assertTrue(clips[0]["audio"] and not clips[1]["audio"])
            self.assertAlmostEqual(clips[2]["out"], clips[2]["max"], delta=.01)   # canh vuot do dai bi cat bot
            self.assertLess(clips[2]["out"] - clips[2]["in"], 1.5)
            self.assertEqual((clips[3]["in"], clips[3]["out"]), (0., 1.))        # bat dau am -> 0
            for c in clips:
                self.assertEqual(set(c), {"path", "in", "out", "max", "audio"})
            self.assertEqual(hashlib.sha256(Path(a).read_bytes()).hexdigest(), h)

    def test_rejects_nothing_usable_and_non_video(self):
        ff = shutil.which("ffmpeg")
        with tempfile.TemporaryDirectory() as td:
            a = self.make(td, "a.mp4", 2, True)
            with self.assertRaises(ValueError):
                A.cuts_to_clips(ff, [(a, 50., 3.), (a, 1., .01)])
            wav = Path(td) / "s.wav"
            sine(wav, 300, .5)
            with self.assertRaises(ValueError):
                A.cuts_to_clips(ff, [(str(wav), 0., 1.)])

    def test_clips_render_in_edit(self):
        ff = shutil.which("ffmpeg")
        with tempfile.TemporaryDirectory() as td:
            a = self.make(td, "a.mp4", 6, True)
            clips = A.cuts_to_clips(ff, [(a, 0., 1.5), (a, 3., 1.5)])
            R.SIZES["160 × 90"] = (160, 90)
            p = dict(size="160 × 90", fps=24, clips=clips, layers=[], audio=[])
            out = Path(td) / "o.mp4"
            R.render(ff, p, out, auto=False)
            self.assertAlmostEqual(R.probe(ff, out)["dur"], 3.0, delta=.2)


if __name__ == "__main__":
    unittest.main()
