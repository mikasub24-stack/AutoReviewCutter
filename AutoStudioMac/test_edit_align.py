"""Tu can audio ngay trong Edit: giong tung cau + chu + 1 video -> hinh duoc keo cham, giong khong de nhau, lop khac dich theo."""
import copy, json, os, shutil, subprocess, sys, tempfile, unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import edit_align as A
import edit_render as R
import local_align

FF = shutil.which("ffmpeg")
if os.environ.get("AUTOSTUDIO_REQUIRE_FFMPEG") and not FF:
    raise RuntimeError("CI: ffmpeg not found on PATH, align tests would be skipped")


def project(video, dur, audio, layers, c_in=0., c_out=None):
    return dict(clips=[dict(path=str(video), **{"in": c_in, "out": c_out if c_out is not None else dur}, max=dur, audio=False)],
                audio=audio, layers=layers, size="1280 × 720", fps=25, source_gain=0)


def voice(path, start, dur, cue=None):
    d = dict(kind="audio", path=str(path), start=start, end=start + dur, raw=dur, gain=1., speed=1., pitch=False)
    if cue is not None:
        d["cue"] = cue
    return d


def text(t, start, end, cue=None):
    d = dict(kind="text", text=t, start=start, end=end, x=.5, y=.86, font="Be Vietnam Pro", size=.05)
    if cue is not None:
        d["cue"] = cue
    return d


class Planning(unittest.TestCase):
    """Khong can ffmpeg: ghep chu - giong, bang thoi gian, thong bao loi."""

    def test_pairing_by_cue_then_order(self):
        p = project("v.mp4", 10, [voice("a", 1, 2, cue=7), voice("b", 4, 1, cue=8)], [text("hai", 4, 5, cue=8), text("mot", 1, 2.5, cue=7)])
        self.assertEqual(A.pair(p, A.voice_pieces(p)), {0: 1, 1: 0})
        q = project("v.mp4", 10, [voice("a", 1, 2), voice("b", 4, 1)], [text("mot", 1.2, 2.5), text("hai", 4.1, 5)])
        self.assertEqual(A.pair(q, A.voice_pieces(q)), {0: 0, 1: 1})

    def test_far_text_not_paired(self):
        p = project("v.mp4", 10, [voice("a", 1, 2)], [text("tieu de", 8, 9)])
        self.assertEqual(A.pair(p, A.voice_pieces(p)), {})

    def test_long_music_is_not_a_voice_piece(self):
        p = project("v.mp4", 10, [voice("nhac", 0, 120), voice("a", 1, 2)], [])
        self.assertEqual([i for i, _ in A.voice_pieces(p)], [1])
        tagged = project("v.mp4", 10, [voice("a", 1, 2), voice("b", 3, 2, cue=3)], [])
        self.assertEqual([i for i, _ in A.voice_pieces(tagged)], [1])

    def test_describe_errors(self):
        with self.assertRaisesRegex(ValueError, "đúng 1 clip video"):
            A.describe(dict(clips=[], audio=[], layers=[]))
        with self.assertRaisesRegex(ValueError, "Chưa có đoạn giọng"):
            A.describe(project("v.mp4", 10, [], []))
        with self.assertRaisesRegex(ValueError, "sau khi video kết thúc"):
            A.describe(project("v.mp4", 10, [voice("a", 11, 1)], []))
        with self.assertRaisesRegex(ValueError, "đúng 1 clip video"):
            A.describe(dict(clips=[dict(path="a.png", **{"in": 0, "out": 3})], audio=[voice("a", 1, 1)], layers=[]))

    def test_remap_piecewise(self):
        US = 1_000_000
        f = A.remap_fn([(0, 2 * US, 1.), (2 * US, 3 * US, .5), (3 * US, 10 * US, 1.)])
        self.assertAlmostEqual(f(1.), 1.)
        self.assertAlmostEqual(f(2.5), 3.)           # 0,5 giay nguon o toc do 0,5 = 1 giay
        self.assertAlmostEqual(f(3.), 4.)
        self.assertAlmostEqual(f(5.), 6.)
        self.assertAlmostEqual(f(12.), 13.)          # qua cuoi: dich deu

    def test_load_pieces(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            (d / "clips").mkdir()
            (d / "clips" / "0001.mp3").write_bytes(b"x")
            (d / "placements.json").write_text(json.dumps([
                dict(n=1, pos=1.0, dur=2.0, start=1.0, end=2.0, text="Một", file="0001.mp3"),
                dict(n=2, pos=4.0, dur=1.0, start=4.0, end=5.0, text="Hai", file="0002.mp3")]), encoding="utf8")
            a, t = A.load_pieces(d)
            self.assertEqual(len(a), 1)                      # file 0002 khong ton tai -> bo
            self.assertEqual((a[0]["cue"], t[0]["cue"], a[0]["end"]), (1, 1, 3.0))
            with self.assertRaisesRegex(ValueError, "placements.json"):
                A.load_pieces(d / "clips")

    def test_write_draft_with_pieces_round_trips(self):
        with tempfile.TemporaryDirectory() as d:
            f = local_align.write_draft(d, "v.mp4", {"size": (320, 180), "dur": 6., "audio": False, "fps": 25.}, "mix.wav", 5.,
                                        [dict(n=1, start=1., end=2., text="Một")], .25, 1.,
                                        pieces=[dict(file="clips/0001.mp3", pos=1., dur=2., n=1)])
            doc = json.loads(Path(f).read_text(encoding="utf8"))
            self.assertEqual([x["cue"] for x in doc["audio"]], [1])
            self.assertEqual([x["cue"] for x in doc["layers"]], [1])
            self.assertEqual(doc["audio"][0]["end"], 3.)
            self.assertEqual(A.pair(doc, A.voice_pieces(doc)), {0: 0})


@unittest.skipUnless(FF, "can ffmpeg tren PATH")
class EndToEnd(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d = Path(tempfile.mkdtemp(prefix="al-"))
        d = cls.d
        subprocess.run([FF, "-y", "-v", "error", "-f", "lavfi", "-i", "testsrc2=s=320x180:r=25", "-f", "lavfi", "-i", "sine=frequency=300:sample_rate=48000",
                        "-t", "8", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", str(d / "goc.mp4")], check=True, timeout=60)
        for n, dur in (("c1", 2.6), ("c2", 1.0), ("c3", .8)):
            subprocess.run([FF, "-y", "-v", "error", "-f", "lavfi", "-i", "sine=frequency=500:sample_rate=48000", "-t", str(dur), str(d / (n + ".wav"))], check=True, timeout=30)

    def make(self, with_text=True):
        # cau 1 doc 2,6 giay nhung khung chi 1 giay (1.0 -> 2.0) -> de len cau 2 (bat dau 2.0)
        audio = [voice(self.d / "c1.wav", 1., 2.6, cue=1), voice(self.d / "c2.wav", 2., 1., cue=2), voice(self.d / "c3.wav", 5., .8, cue=3)]
        layers = [text("Câu một", 1., 2., cue=1), text("Câu hai", 2., 3., cue=2), text("Câu ba", 5., 5.8, cue=3)] if with_text else []
        layers.append(dict(kind="image", path=str(self.d / "logo.png"), start=6., end=7., x=.8, y=.2, w=.2, h=.2))
        return project(self.d / "goc.mp4", 8., audio, layers)

    def run_align(self, p, **kw):
        with patch("audio.ffmpeg", return_value=FF):
            return A.align(p, FF, str(self.d / "out"), **kw)

    def dur(self, path):
        return R.probe(FF, path)["dur"]

    def check_result(self, new, rep, p):
        self.assertGreater(rep["stretched"], 0)
        self.assertFalse(rep["rendered"])                                     # khong dung lai hinh: chi ghi in / out / toc do
        self.assertFalse((self.d / "out").exists() and any((self.d / "out").iterdir()))
        self.assertGreater(rep["new"], 8.5)
        self.assertAlmostEqual(sum(R.amount(c) for c in new["clips"]), rep["new"], delta=.01)       # tong thoi luong tren timeline = ke hoach
        self.assertEqual(Path(p["clips"][0]["path"]).name, "goc.mp4")        # video goc khong bi doi
        self.assertTrue(all(Path(c["path"]).name == "goc.mp4" for c in new["clips"]))                # van cung tep nguon
        self.assertGreater(len(new["clips"]), 1)
        self.assertTrue(any(c.get("speed", 1) < 1 for c in new["clips"]))                            # co doan lam cham
        for c0, c1 in zip(new["clips"], new["clips"][1:]):
            self.assertAlmostEqual(c0["out"], c1["in"], places=5)                                    # nguon lien tuc: khong mat / lap hinh
        self.assertAlmostEqual(new["clips"][0]["in"], 0., places=5)
        self.assertAlmostEqual(new["clips"][-1]["out"], 8., places=5)
        a = sorted(new["audio"], key=lambda x: x["start"])
        for x, y in zip(a, a[1:]):
            self.assertLessEqual(x["end"], y["start"] + 1e-6, "giong khong duoc de nhau")
        self.assertAlmostEqual(a[0]["start"], 1., places=3)                   # cau dau giu cho
        self.assertAlmostEqual(a[0]["end"] - a[0]["start"], 2.6, places=3)    # giu nguyen do dai giong
        self.assertGreater(a[2]["start"], 5.)                                 # cau sau bi day lui theo hinh
        img = new["layers"][-1]
        self.assertGreater(img["start"], 6.)                                  # lop khac dich theo hinh keo cham
        self.assertAlmostEqual(img["end"] - img["start"], 1., delta=.05)

    def test_align_with_text_layers(self):
        Image = __import__("PIL.Image", fromlist=["Image"])
        Image.new("RGBA", (40, 40), (255, 0, 0, 255)).save(self.d / "logo.png")
        p = self.make()
        before = copy.deepcopy(p)
        new, rep = self.run_align(p)
        self.assertEqual(p, before)                                           # khong sua ban goc
        self.check_result(new, rep, p)
        t = {l["cue"]: l for l in new["layers"] if l["kind"] == "text"}
        a = {x["cue"]: x for x in new["audio"]}
        for c in (1, 2, 3):
            self.assertAlmostEqual(t[c]["start"], a[c]["start"], places=3)    # chu di cung giong
            self.assertGreaterEqual(t[c]["end"] - t[c]["start"], a[c]["end"] - a[c]["start"] - 1e-6)
        out = self.d / "final.mp4"                                            # ban da can xuat ra duoc: dung do dai, co tieng
        R.render(FF, new, out, auto=False)
        info = R.probe(FF, out)
        self.assertAlmostEqual(info["dur"], rep["new"], delta=.25)
        self.assertTrue(info["audio"])

    def test_align_without_text(self):
        Image = __import__("PIL.Image", fromlist=["Image"])
        Image.new("RGBA", (40, 40), (255, 0, 0, 255)).save(self.d / "logo.png")
        p = self.make(with_text=False)
        for a in p["audio"]:
            a.pop("cue")
        new, rep = self.run_align(p)
        self.assertEqual(rep["paired"], 0)
        self.check_result(new, rep, p)

    def test_trimmed_clip_and_noop(self):
        Image = __import__("PIL.Image", fromlist=["Image"])
        Image.new("RGBA", (40, 40), (255, 0, 0, 255)).save(self.d / "logo.png")
        ok = project(self.d / "goc.mp4", 8., [voice(self.d / "c2.wav", 1., 1.), voice(self.d / "c3.wav", 3., .8)], [text("a", 1., 2.), text("b", 3., 3.8)])
        new, rep = self.run_align(ok)
        self.assertEqual(rep["stretched"], 0)
        self.assertFalse(rep["rendered"])
        self.assertEqual(new["clips"], ok["clips"])
        trim = self.make()
        trim["clips"][0].update({"in": 1., "out": 7.})
        trim["audio"][0].update(start=.0, end=2.6)
        trim["audio"][1].update(start=1., end=2.)
        trim["audio"][2].update(start=4., end=4.8)
        for l, (s, e) in zip(trim["layers"][:3], ((0., 1.), (1., 2.), (4., 4.8))):
            l.update(start=s, end=e)
        new, rep = self.run_align(trim)
        self.assertFalse(rep["rendered"])
        self.assertAlmostEqual(sum(R.amount(c) for c in new["clips"]), rep["new"], delta=.01)
        self.assertAlmostEqual(new["clips"][0]["in"], 1., places=5)                                  # clip da cat bot: diem vao / ra giu dung
        self.assertAlmostEqual(new["clips"][-1]["out"], 7., places=5)
        self.assertGreater(rep["new"], 6.5)

    def test_cancel(self):
        Image = __import__("PIL.Image", fromlist=["Image"])
        Image.new("RGBA", (40, 40), (255, 0, 0, 255)).save(self.d / "logo.png")
        with self.assertRaises(Exception):
            self.run_align(self.make(), cancel=lambda: True)


if __name__ == "__main__":
    unittest.main()
