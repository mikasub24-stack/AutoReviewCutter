"""Phu de tu dong: noi audio theo canh, tach dong, che do review, lop audio trong Edit (khong can Whisper: dung ham nghe gia)."""
import math, os, shutil, struct, subprocess, sys, tempfile, unittest, wave
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import edit_align as A
import edit_autosub as S

FF = shutil.which("ffmpeg")
if os.environ.get("AUTOSTUDIO_REQUIRE_FFMPEG") and not FF:
    raise RuntimeError("CI: ffmpeg not found on PATH")


def make(d, name, seconds, hz=None):
    args = [FF, "-y", "-loglevel", "error", "-f", "lavfi", "-i", "testsrc2=s=160x90:r=10"]
    if hz:
        args += ["-f", "lavfi", "-i", "sine=f=%d:r=44100" % hz]
    args += ["-t", str(seconds), "-c:v", "libx264", "-pix_fmt", "yuv420p"] + (["-c:a", "aac", "-shortest"] if hz else []) + [str(Path(d) / name)]
    subprocess.run(args, check=True)
    return str(Path(d) / name)


def wav_info(p):
    with wave.open(str(p), "rb") as w:
        return w.getframerate(), w.getnchannels(), w.getnframes() / w.getframerate(), w.readframes(w.getnframes())


def peak(pcm, a, b, rate=16000):
    v = [abs(x[0]) for x in struct.iter_unpack("<h", pcm[int(a * rate) * 2:int(b * rate) * 2])]
    return max(v) if v else 0


class Splitting(unittest.TestCase):
    def test_short_stays_one_line(self):
        self.assertEqual(S.split_text("Xin chào các bạn", 1., 3.), [dict(text="Xin chào các bạn", start=1., end=3.)])

    def test_long_is_split_in_time_order_without_losing_words(self):
        text = "Hôm nay mình sẽ review chiếc điện thoại mới ra mắt, camera rất đẹp và pin dùng cả ngày không hết"
        parts = S.split_text(text, 10., 20.)
        self.assertGreaterEqual(len(parts), 3)
        self.assertEqual(" ".join(p["text"] for p in parts), text)
        self.assertAlmostEqual(parts[0]["start"], 10.)
        self.assertAlmostEqual(parts[-1]["end"], 20.)
        for p, q in zip(parts, parts[1:]):
            self.assertAlmostEqual(p["end"], q["start"])
        for p in parts:
            self.assertLessEqual(len(p["text"]), 50)
            self.assertLessEqual(p["end"] - p["start"], 6.2)

    def test_empty_and_clamping(self):
        cues = S.cues_from_segments([(0, 1, "  "), (5, 3, "ngược"), (-2, 1.5, "đầu"), (8, 20, "cuối"), (30, 40, "ngoài")], total=10.)
        self.assertEqual([c["text"] for c in cues][:1], ["đầu"])
        self.assertTrue(all(0 <= c["start"] < c["end"] <= 10 for c in cues))
        self.assertNotIn("ngoài", [c["text"] for c in cues])
        self.assertNotIn("ngược", [c["text"] for c in cues])

    def test_no_overlap_and_min_length(self):
        cues = S.cues_from_segments([(0, .1, "a"), (.2, 3, "b"), (2.9, 5, "c")], total=5.)
        for p, q in zip(cues, cues[1:]):
            self.assertLessEqual(p["end"], q["start"] + 1e-6)
        self.assertGreaterEqual(cues[0]["end"] - cues[0]["start"], .15)

    def test_story_cues(self):
        sents = [dict(t0=0., t1=2.5, text="Câu một."), dict(t0=2.5, t1=6., text=""), dict(t0=6., t1=9., text="Câu ba.")]
        cues = S.story_cues(sents, total=9.)
        self.assertEqual([c["text"] for c in cues], ["Câu một.", "Câu ba."])
        self.assertEqual((cues[1]["start"], cues[1]["end"]), (6., 9.))


@unittest.skipUnless(FF, "can ffmpeg")
class Timeline(unittest.TestCase):
    def test_audio_follows_cuts_and_pads_silent_clip(self):
        with tempfile.TemporaryDirectory() as td:
            a = make(td, "a.mp4", 6, 440)        # co tieng
            b = make(td, "b.mp4", 4)             # khong co tieng
            clips = A.cuts_to_clips(FF, [(a, 1., 2.), (b, 0., 1.5), (a, 3., 1.)])
            dest = Path(td) / "t.wav"
            total = S.timeline_audio(FF, clips, dest)
            rate, ch, dur, pcm = wav_info(dest)
            self.assertEqual((rate, ch), (16000, 1))
            self.assertAlmostEqual(total, 4.5, delta=.01)
            self.assertAlmostEqual(dur, 4.5, delta=.01)
            self.assertGreater(peak(pcm, .2, 1.8), 3000)          # canh 1: co tieng
            self.assertLess(peak(pcm, 2.2, 3.3), 50)              # canh 2 khong co tieng: im lang, dung cho
            self.assertGreater(peak(pcm, 3.7, 4.3), 3000)         # canh 3 van dung moc 3,5 s

    def test_long_clip_crosses_streaming_chunks(self):
        """Canh dai hon 1 phut di qua nhieu khoi doc: do dai va moc van khop (video dai 4-5 gio khong nap het vao RAM)."""
        with tempfile.TemporaryDirectory() as td:
            a = make(td, "long.mp4", 150, 440)
            clips = A.cuts_to_clips(FF, [(a, 10., 130.), (a, 0., 5.)])
            dest = Path(td) / "t.wav"
            total = S.timeline_audio(FF, clips, dest)
            rate, ch, dur, pcm = wav_info(dest)
            self.assertAlmostEqual(total, 135., delta=.01)
            self.assertAlmostEqual(dur, 135., delta=.01)
            self.assertGreater(peak(pcm, 61., 62.), 3000)          # sau moc 1 phut van co tieng
            self.assertGreater(peak(pcm, 131., 134.), 3000)        # canh thu hai noi dung cho

    def test_auto_cues_uses_timeline_times(self):
        with tempfile.TemporaryDirectory() as td:
            a = make(td, "a.mp4", 6, 440)
            clips = A.cuts_to_clips(FF, [(a, 0., 2.), (a, 4., 2.)])
            seen = {}

            def fake(wav):
                seen["dur"] = wav_info(wav)[2]
                return dict(segs=[(.5, 1.8, "Lời cảnh một"), (2.2, 3.7, "Lời cảnh hai")], dur=seen["dur"])
            cues, total = S.auto_cues(FF, clips, fake)
            self.assertAlmostEqual(seen["dur"], 4., delta=.01)
            self.assertEqual([c["text"] for c in cues], ["Lời cảnh một", "Lời cảnh hai"])
            self.assertAlmostEqual(cues[1]["start"], 2.2)

    def test_layer_cues_apply_start_and_speed(self):
        with tempfile.TemporaryDirectory() as td:
            a = make(td, "a.mp4", 4, 440)
            layer = dict(path=a, start=10., raw=4., speed=2., end=12.)
            cues = S.layer_cues(FF, layer, lambda wav: dict(segs=[(1., 3., "Nói giữa chừng")]))
            self.assertEqual(len(cues), 1)
            self.assertAlmostEqual(cues[0]["start"], 10.5)         # 10 + 1/2
            self.assertAlmostEqual(cues[0]["end"], 11.5)           # 10 + 3/2


class Models(unittest.TestCase):
    class Fake:
        def __init__(self, ready):
            self.ready, self.calls = set(ready), []

        def model_ready(self, name):
            return name in self.ready

        def transcribe(self, wav, **kw):
            self.calls.append((wav, kw))
            return dict(segs=[(0., 1., "x")])

    def test_pick_model(self):
        self.assertEqual(S.pick_model(self.Fake({"medium", "small"})), ("medium", True))
        self.assertEqual(S.pick_model(self.Fake({"small"})), ("small", True))
        self.assertEqual(S.pick_model(self.Fake({"tiny"})), ("tiny", True))
        self.assertEqual(S.pick_model(self.Fake(set())), ("medium", False))

    def test_transcriber_passes_options(self):
        f = self.Fake({"small"})
        res = S.make_transcriber(f, "small", cancel=lambda: False)("/x/a.wav")
        self.assertEqual(res["segs"], [(0., 1., "x")])
        wav, kw = f.calls[0]
        self.assertEqual((wav, kw["model"], kw["words"], kw["lang"]), ("/x/a.wav", "small", False, None))


if __name__ == "__main__":
    unittest.main()
