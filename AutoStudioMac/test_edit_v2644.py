"""2.6.44: phu de song ngu, HSL + duong cong mau, do nhip nhac, xuat GIF, mau dung san, ban xem chong rung, giong Chatterbox."""
import io
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import numpy as np
from PIL import Image

import chatterbox_tts as C
import edit_adjust as A
import edit_beats as B
import edit_catalog
import edit_color as K
import edit_names
import edit_render as R
import edit_stab as S
import edit_templates as TP

FF = shutil.which("ffmpeg")
if os.environ.get("AUTOSTUDIO_REQUIRE_FFMPEG") and not FF:
    raise RuntimeError("CI: ffmpeg not found on PATH, render tests would be skipped")


def clip(path="/x/a.mp4", out=4.0, **kw):
    return dict(path=str(path), **{"in": 0.0, "out": out}, max=10.0, audio=False, **kw)


def project(*clips, layers=()):
    return dict(size="1920 × 1080", clips=list(clips), layers=list(layers), audio=[])


def make_video(folder, name="v.mp4", seconds=3, source="testsrc2"):
    path = Path(folder) / name
    subprocess.run([FF, "-y", "-v", "error", "-f", "lavfi", "-i", "%s=s=640x360:r=25" % source, "-t", str(seconds),
                    "-c:v", "libx264", "-pix_fmt", "yuv420p", str(path)], check=True)
    return path


class Colour(unittest.TestCase):
    def test_red_moves_to_orange_while_grey_stays(self):
        c = clip(hsl={"r": [100, 0, 0]})
        im = Image.new("RGB", (8, 8), (220, 30, 30))
        r, g, b = A.preview(im, c).getpixel((3, 3))
        self.assertTrue(r > 180 and g > 80 and b < 80, (r, g, b))
        grey = A.preview(Image.new("RGB", (8, 8), (128, 128, 128)), c).getpixel((3, 3))
        self.assertLessEqual(max(abs(v - 128) for v in grey), 2)
        self.assertFalse(A.is_default(c))
        self.assertIn("hsl", A.KEYS)
        self.assertIn("curve", A.KEYS)

    @unittest.skipUnless(FF, "no ffmpeg")
    def test_preview_and_export_apply_the_same_table(self):
        c = clip(hsl={"r": [80, 0, 0], "b": [0, -70, 0]}, curve={"m": [[0, 0], [0.5, 0.62], [1, 1]]})
        ramp = np.zeros((64, 256, 3), np.uint8)
        ramp[..., 0] = np.arange(256)
        ramp[..., 1] = np.arange(256)[::-1]
        ramp[..., 2] = 90
        with tempfile.TemporaryDirectory() as folder:
            Image.fromarray(ramp).save(os.path.join(folder, "in.png"))
            chain = A.ffmpeg_pre(c, folder)
            subprocess.run([FF, "-y", "-v", "error", "-i", "in.png", "-vf", chain + "format=rgb24", "out.png"], cwd=folder, check=True)
            out = np.asarray(Image.open(os.path.join(folder, "out.png")).convert("RGB"), np.float32)
        shown = np.asarray(A.preview(Image.fromarray(ramp), c).convert("RGB"), np.float32)
        self.assertLess(float(np.abs(out - shown).mean()), 2.0)


class Beats(unittest.TestCase):
    def test_click_track_is_found_on_the_beat(self):
        rate = B.RATE
        y = np.random.default_rng(1).normal(0, 0.02, 30 * rate).astype(np.float32)
        truth = np.arange(0.3, 29.8, 60 / 120)
        n = int(0.08 * rate)
        for t in truth:
            i = int(t * rate)
            y[i:i + n] += (np.sin(2 * np.pi * 120 * np.arange(n) / rate) * np.exp(-np.arange(n) / (0.015 * rate))).astype(np.float32)
        found, bpm = B.beats(y)
        self.assertAlmostEqual(bpm, 120, delta=3)
        error = [float(np.min(np.abs(truth - t))) for t in found]
        self.assertLess(float(np.median(error)), 0.035)
        self.assertEqual(list(B.beats(np.zeros(rate * 5, np.float32))[0]), [])


class Bilingual(unittest.TestCase):
    def lines(self):
        return [dict(kind="text", text=t, x=0.5, y=0.86, start=a, end=b, size=0.048, sub=True, cue=1)
                for t, a, b in (("Xin chào", 0.0, 2.0), ("Tạm biệt", 2.0, 4.0))]

    def test_second_row_exports_as_two_line_cues_and_can_be_removed(self):
        layers = self.lines()
        for i, text in ((0, "Hello"), (1, "Goodbye")):
            original = [l for l in layers if not l.get("tl")][i]
            R.set_translation(layers, original, text, 1920, 1080)
        self.assertEqual(sum(1 for l in layers if l.get("tl")), 2)
        srt = R.srt_text(layers)
        self.assertIn("Xin chào\nHello", srt)
        self.assertIn("Tạm biệt\nGoodbye", srt)
        kept, removed = R.drop_sub_row(layers, True)
        self.assertEqual(removed, 2)
        self.assertEqual([round(l["y"], 3) for l in kept], [0.86, 0.86])
        self.assertFalse(any("pair" in l for l in kept))


class Templates(unittest.TestCase):
    def test_every_template_applies_twice_without_stacking_text(self):
        base = project(clip(), clip(), layers=[dict(kind="text", text="phụ đề", x=0.5, y=0.9, start=0, end=2, sub=True, cue=1)])
        for tpl in TP.BUILTIN:
            once = TP.apply(base, tpl)
            twice = TP.apply(once, tpl)
            self.assertEqual(sum(1 for l in twice["layers"] if l.get("tpl")), len(tpl["texts"]), tpl["key"])
            self.assertEqual([c.get("flt") for c in twice["clips"]], [c.get("flt") for c in once["clips"]])
            self.assertNotIn("tr", twice["clips"][0])
            self.assertEqual(len(base["layers"]), 1, "the source project is not touched")

    def test_own_template_round_trip(self):
        styled = TP.apply(project(clip(), clip()), TP.BUILTIN[4])
        mine = TP.from_project(styled, "  Của tôi  ")
        self.assertEqual(mine["name"], "Của tôi")
        self.assertEqual(mine["clip"]["flt"], styled["clips"][0]["flt"])
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "t.json")
            TP.save_user([mine], path)
            loaded = TP.load_user(path)
        again = TP.apply(project(clip(), clip()), loaded[0])
        self.assertEqual(again["clips"][1].get("tr"), styled["clips"][1].get("tr"))
        with self.assertRaises(ValueError):
            TP.from_project(project(), "x")
        thumb = TP.thumbnail(TP.BUILTIN[0], Image.new("RGB", (192, 192), "#888888"))
        self.assertLessEqual(max(thumb.size), 132)

    @unittest.skipUnless(FF, "no ffmpeg")
    def test_templated_projects_export(self):
        with tempfile.TemporaryDirectory() as folder:
            video = make_video(folder)
            for index in (0, 8):
                q = TP.apply(project(clip(video, out=1.5), clip(video, out=1.5)), TP.BUILTIN[index])
                out = Path(folder) / ("t%d.mp4" % index)
                options = dict(R.EXPORT_DEFAULTS, encoder=R.ENCODERS[1], res="480P", gif=index == 0)
                R.render(FF, q, out, True, lambda s: None, None, options)
                self.assertEqual(R.check_output(FF, q, out, None), [])
                if index == 0:
                    R.save_gif(FF, out, out.with_suffix(".gif"))
                    self.assertGreater(out.with_suffix(".gif").stat().st_size, 1000)


class Stabilise(unittest.TestCase):
    def test_search_range_is_always_accepted_by_deshake(self):
        for size in ((320, 180), (1280, 720), (1920, 1080), (3840, 2160), (1080, 1920), None):
            w, h, reach = S.plan(size)
            self.assertEqual((w % 2, h % 2, reach % 16), (0, 0, 0))
            self.assertTrue(16 <= reach <= 64 and max(w, h) <= S.LONG_SIDE, size)

    @unittest.skipUnless(FF, "no ffmpeg")
    def test_preview_copy_is_built_once_and_reused_for_shorter_ranges(self):
        with tempfile.TemporaryDirectory() as folder:
            video = make_video(folder, seconds=5)
            proxies, done = S.Proxies(Path(folder) / "cache"), threading.Event()
            errors = []
            size = lambda p: (640, 360)
            self.assertIsNone(proxies.get(FF, str(video), 1.0, 3.0, size, lambda e: (errors.append(e), done.set())))
            self.assertTrue(done.wait(60))
            self.assertEqual(errors, [None])
            path, start = proxies.get(FF, str(video), 1.5, 2.5, size, None)
            self.assertTrue(os.path.getsize(path) > 500)
            self.assertEqual(start, 0.0)


class Names(unittest.TestCase):
    def test_each_piece_gets_its_own_code_and_keeps_it(self):
        with tempfile.TemporaryDirectory() as folder:
            reg = Path(folder, "bai.json")
            first = project(clip("/x/chai.mp4"))
            self.assertEqual(edit_names.piece_code(reg, "p1", first), "n1")
            self.assertEqual(edit_names.piece_code(reg, "p2", project(clip("/x/chai.mp4"))), "n2")        # du an khac
            first["clips"].insert(0, clip("/x/mở đầu.mp4"))                                                # them video: van ma cu
            self.assertEqual(edit_names.piece_code(reg, "p1", first), "n1")
            self.assertEqual(edit_names.piece_code(reg, "p1", project(clip("/x/khác.mp4"))), "n3")        # thay het video: bai moi
            self.assertEqual(edit_names.piece_code(reg, "p1", first), "n1")
            reg.write_text("hỏng", encoding="utf-8")
            self.assertEqual(edit_names.piece_code(reg, "p9", project()), "n1")

    def test_numbering_in_one_folder(self):
        with tempfile.TemporaryDirectory() as folder:
            self.assertEqual(edit_names.next_numbered(folder, "n1"), "n1_01")
            Path(folder, "n1_01.png").touch()
            Path(folder, "n1_07.jpg").touch()
            Path(folder, "n11_20.png").touch()
            self.assertEqual(edit_names.next_numbered(folder, "n1"), "n1_08")
            self.assertEqual(edit_names.free_name(folder, "n1", "mp4"), "n1")
            Path(folder, "n1.mp4").touch()
            self.assertEqual(edit_names.free_name(folder, "n1", "mp4"), "n1_2")


class SaveFrame(unittest.TestCase):
    """Nut chup khung, goi thang ham cua trang (khong mo cua so: cua so o day lam bai kiem phim cua mo-dun sau mat tieu diem tren Windows)."""

    @unittest.skipUnless(FF, "can ffmpeg")
    def test_camera_button_suggests_numbered_names_and_remembers_the_folder(self):
        import queue
        from types import SimpleNamespace
        from unittest import mock
        import edit_export_ui, edit_tab
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
            video = make_video(folder, "chai nhựa.mp4", seconds=2)
            shots = Path(folder, "shots")
            shots.mkdir()
            asked, errors = [], []

            def ask(**options):
                asked.append(options)
                return str(shots / options["initialfile"])

            page = SimpleNamespace(p=project(clip(video, out=2.0)), t=1.0, q=queue.Queue(), ff=lambda: FF,
                                   err=errors.append, message=SimpleNamespace(set=lambda text: None),
                                   projects=SimpleNamespace(cur="1"))
            page.piece_name = lambda: edit_tab.Page.piece_name(page)
            with mock.patch.object(edit_export_ui, "SETTINGS", Path(folder, "settings.json")), \
                    mock.patch.object(edit_tab.filedialog, "asksaveasfilename", ask):
                for number in (1, 2):
                    edit_tab.Page.save_frame_dialog(page)
                    page.q.get(timeout=30)
                    self.assertTrue((shots / ("n1_%02d.png" % number)).exists(), errors)
            self.assertEqual(asked[1]["initialdir"], str(shots))


class _Info:
    def __init__(self, name, type="tensor(float)", shape=None):
        self.name, self.type, self.shape = name, type, shape


class _Session:
    """Mo hinh gia: kiem tra hinh dang dau vao cua tung buoc."""

    def __init__(self, kind, case):
        self.kind, self.case, self.steps = kind, case, 0

    def get_inputs(self):
        return [_Info("inputs_embeds"), _Info("attention_mask"), _Info("position_ids"),
                _Info("past_key_values.0.key", "tensor(float16)", ["b", 16, "past", 64])]

    def get_outputs(self):
        return [_Info("logits"), _Info("present.0.key")]

    def run(self, _outputs, feed):
        if self.kind == 0:
            self.case.assertGreaterEqual(feed["audio_values"].shape[1], 6 * C.SR)
            return [np.zeros((1, 5, 8), np.float32), np.array([[1, 2, 3]], np.int64), np.zeros((1, 4), np.float32), np.zeros((1, 2, 4), np.float32)]
        if self.kind == 1:
            return [np.zeros((1, feed["input_ids"].shape[1], 8), np.float32)]
        if self.kind == 2:
            length = feed["inputs_embeds"].shape[1]
            past = feed["past_key_values.0.key"]
            self.case.assertEqual(past.dtype, np.float16)
            self.case.assertEqual(feed["attention_mask"].shape[1], past.shape[2] + length)
            self.case.assertEqual(feed["position_ids"].shape[1], length)
            self.steps += 1
            logits = np.full((1, length, 8000), -5.0, np.float32)
            logits[0, -1, 100 + self.steps % 40] = 10
            if self.steps % 20 == 0:
                logits[0, -1, C.STOP] = 20
            return [logits, np.zeros((1, 16, past.shape[2] + length, 64), np.float16)]
        codes = feed["speech_tokens"][0].tolist()
        self.case.assertEqual(codes[:3], [1, 2, 3])
        self.case.assertEqual(codes[-3:], [C.SILENCE] * 3)
        self.case.assertNotIn(C.START, codes)
        self.case.assertNotIn(C.STOP, codes)
        return [(0.3 * np.sin(np.arange(len(codes) * 960) * 0.06)).astype(np.float32)[None, :]]


class _Tokens:
    def encode(self, text):
        return type("R", (), {"ids": [ord(ch) % 500 for ch in text]})()


class Chatterbox(unittest.TestCase):
    def test_reads_english_lines_and_refuses_vietnamese(self):
        sessions = iter([_Session(k, self) for k in range(4)])
        engine = C.Turbo(folder="unused", session=lambda path: next(sessions), tokenizer=_Tokens())
        reader = C.Reader(folder="unused", engine=engine)
        decode = lambda path, trim, af, cancel: (np.random.default_rng(1).normal(0, 900, C.SR * 3)).astype("<i2")
        res, errs = reader.synth_many(["Hello there.", "A second line"], C.DEFAULT_NAME, lambda: False,
                                      lambda path, trim, af, cancel: decode(path, trim, af, cancel), trim=False)
        self.assertEqual((sorted(res), errs), ([0, 1], {}))
        self.assertGreater(len(res[0]), C.SR // 2)
        res, errs = reader.synth_many(["Xin chào các bạn, hôm nay mình hướng dẫn"], C.DEFAULT_NAME, lambda: False, decode)
        self.assertEqual(res, {})
        self.assertIn("tiếng Anh", str(errs[0]))

    def test_text_helpers(self):
        self.assertEqual(C.clean_text("hello:   world"), "Hello, world.")
        self.assertTrue(all(len(p) <= C.CHUNK for p in C.split_text("word " * 300)))
        self.assertTrue(C.is_vietnamese("Mẹo hay mỗi ngày"))
        self.assertFalse(C.is_vietnamese("Café déjà vu is lovely today my friend"))

    def test_voices_have_their_own_group_in_the_grid(self):
        labels = C.catalog(["Của tôi"])
        self.assertEqual(C.name_of(labels[0]), C.DEFAULT)
        self.assertEqual(C.name_of(labels[1]), "Của tôi")
        self.assertIn("Chatterbox", edit_catalog.VOICE_CATS)
        self.assertEqual(edit_catalog.voices(labels + ["VieNeu · A (vi-VN) · A"], "Chatterbox"), labels)
        self.assertEqual(edit_catalog.voices(labels, "Tiếng Anh"), labels)

    def test_download_resumes_after_a_cut_and_can_be_stopped(self):
        payload = os.urandom(2 << 20)
        calls = {}

        class Response(io.BytesIO):
            def __init__(self, data, status, cut):
                super().__init__(data[:len(data) // 2] if cut else data)
                self.status, self.headers = status, {"Content-Length": str(len(data))}

        def opener(request, timeout=0):
            url = request.full_url
            calls[url] = calls.get(url, 0) + 1
            wanted = request.headers.get("Range")
            start = int(wanted.split("=")[1][:-1]) if wanted else 0
            return Response(payload[start:], 206 if wanted else 200, calls[url] == 1 and url.endswith("language_model_q4.onnx_data"))

        sleep, C.time.sleep = C.time.sleep, lambda seconds: None
        try:
            with tempfile.TemporaryDirectory() as folder:
                C.download(folder=folder, opener=opener)
                self.assertTrue(C.installed(folder))
                self.assertEqual(Path(folder, "onnx", "language_model_q4.onnx_data").read_bytes(), payload)
                self.assertEqual(max(calls.values()), 2)
            with tempfile.TemporaryDirectory() as folder:
                with self.assertRaises(InterruptedError):
                    C.download(cancel=lambda: True, folder=folder, opener=opener)
        finally:
            C.time.sleep = sleep


if __name__ == "__main__":
    unittest.main()
