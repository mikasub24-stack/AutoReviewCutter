"""2.6.45: giong ★ / VieNeu trong o «Giong», bam la nghe thu, file nghe thu tu xoa, them giong CapCut tieng Viet."""
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

# chi dung Tk gia khi may khong co Tk: nap vo dieu kien se de len tkinter that cua ca bo test
try:
    import tkinter  # noqa: F401
except ImportError:
    import fake_tk  # noqa: F401
import app
import jobs
import speakers
import vieneu_voices as V

SRC = Path(__file__).resolve().parent


class Catalog(unittest.TestCase):
    def test_voices_are_complete_and_unique(self):
        cat = json.loads((SRC / "Voice.json").read_text(encoding="utf-8"))
        vi = [v for v in cat if v["lang"] == "vi-VN"]
        self.assertGreaterEqual(len(vi), 180)
        self.assertEqual(len({v["voice_type"] for v in vi}), len(vi))
        self.assertTrue(all(v["resource_id"].isdigit() and v["display_name"].strip() for v in cat))


class Voices:
    """CloneVoices gia."""
    def __init__(self):
        self.calls, self.closed = [], False
        self.dir = tempfile.gettempdir()

    def names(self):
        return ["Chị Hoa"]

    def check(self, names):
        return "" if names == ["Chị Hoa"] else "thiếu %s" % names

    def check_env(self, what="Giọng ★"):
        return ""

    def synth_many(self, texts, name, cancel, decode, preset=False, **kw):
        self.calls.append((name, list(texts), preset, kw.get("af")))
        return {k: np.ones(2400, dtype="<i2") for k in range(len(texts))}, {}

    def close(self):
        self.closed = True


class Engine:
    def __init__(self, reader):
        self.dub_reader = reader

    def synth_many(self, *a, **k):
        raise AssertionError("giong offline khong duoc goi CapCut")


class Jobs(unittest.TestCase):
    def test_preset_and_star_go_offline(self):
        box = Voices()
        e = Engine(V.DubReader(box))
        res, errs = jobs.render_groups(e, ["a", "b"], "clone:VieNeu · Trúc Ly", 1.25, 250, True, lambda: False)
        self.assertEqual((len(res), errs), (2, {}))
        self.assertEqual(box.calls[0][:3], ("Trúc Ly", ["a", "b"], True))
        self.assertIn("atempo=1.2500", box.calls[0][3])
        pcm = jobs.text_pcm(e, "xin chào", "clone:Chị Hoa", 1.0, 250, True, lambda: False)
        self.assertEqual(len(pcm), 2400)
        self.assertEqual(box.calls[1][:3], ("Chị Hoa", ["xin chào"], False))

    def test_cues_without_two_person_mode_use_engine_reader(self):
        box = Voices()
        res, errs = jobs.render_cues(Engine(V.DubReader(box)), [dict(n=1, start=0, end=1, text="a")], "clone:VieNeu · Mai Anh", 1.0, 250, True, lambda: False, o={})
        self.assertEqual((list(res), errs), ([0], {}))

    def test_report_names(self):
        self.assertEqual(jobs._spec_name("clone:VieNeu · Trúc Ly"), "VieNeu · Trúc Ly")
        self.assertEqual(jobs._spec_name("clone:Chị Hoa"), "★ Chị Hoa")
        self.assertEqual(jobs._spec_name("BV074_streaming"), "BV074_streaming")


class Var:
    """Thay tk.StringVar, khong can cua so."""
    def __init__(self, value=""):
        self.v = value

    def get(self):
        return self.v

    def set(self, v):
        self.v = v


class Info:
    def __init__(self, vt, name):
        self.voice_type, self.display_name = vt, name


class Picker(unittest.TestCase):
    def make(self, ok, lang="vi-VN"):
        me = mock.MagicMock()
        me.v_lang.get.return_value = "x"
        me._lang_by_name = {"x": lang}
        me._scanning = set()
        me.cfg = {"voice": ""}
        me.v_voice = Var()
        me.engine.voice_state.return_value = (ok, [], [])
        me.clone_voices.return_value = Voices()
        me.cur_voice = lambda: app.App.cur_voice(me)
        me.local_voices = lambda l: app.App.local_voices(me, l)
        return me

    def test_local_voices_listed_but_capcut_stays_default(self):
        me = self.make([Info("BV074_streaming", "Nữ")])
        app.App.fill_voices(me, first=True)
        labels = me.c_voice.configure.call_args.kwargs["values"]
        self.assertEqual(labels[0], "★ Chị Hoa")
        self.assertIn("VieNeu · Trúc Ly", labels)
        self.assertEqual(me.cur_voice(), "BV074_streaming")
        me.v_voice.set("VieNeu · Trúc Ly")
        self.assertEqual(me.cur_voice(), "clone:VieNeu · Trúc Ly")
        app.App.fill_voices(me, keep=True)                      # quet giong lai khong doi lua chon
        self.assertEqual(me.cur_voice(), "clone:VieNeu · Trúc Ly")

    def test_saved_local_voice_is_restored_while_capcut_is_still_scanning(self):
        me = self.make([])
        me._scanning = {"vi-VN"}
        me.cfg = {"voice": "clone:Chị Hoa"}
        app.App.fill_voices(me, first=True)
        self.assertEqual(me.cur_voice(), "clone:Chị Hoa")

    def test_other_languages_have_no_vietnamese_voices(self):
        me = self.make([], "ja-JP")
        self.assertEqual(app.App.local_voices(me, "ja-JP"), {})
        self.assertEqual(list(app.App.local_voices(me, "en-US")), ["★ Chị Hoa"])

    def test_pick_plays_a_sample_with_the_right_label(self):
        me = self.make([Info("BV074_streaming", "Nữ")])
        me._voice_by_label = {"Nữ  ·  BV074_streaming": Info("BV074_streaming", "Nữ")}
        me._pick = None
        for spec, want in (("BV074_streaming", "CapCut · Nữ (vi-VN) · BV074_streaming"), ("clone:Chị Hoa", "★ Chị Hoa"),
                           ("clone:VieNeu · Trúc Ly", V.label("Trúc Ly"))):
            app.App.pick_preview(me, spec)
            self.assertEqual(me.voice_preview.call_args.args[0], want)
        done = me.voice_preview.call_args.args[1]
        done("a.wav", "")
        me.play_sample.assert_called_once()

    def test_samples_are_removed(self):
        with tempfile.TemporaryDirectory() as home:
            folder = os.path.join(home, app.appinfo.DATA_DIR, "voice_preview")
            keep = os.path.join(home, app.appinfo.DATA_DIR, "edit_tts")
            os.makedirs(folder)
            os.makedirs(keep)
            for f in (os.path.join(folder, "a_001.wav"), os.path.join(keep, "b_001.wav")):
                open(f, "wb").close()
            with mock.patch("os.path.expanduser", return_value=home):
                app.App.clear_voice_samples(mock.MagicMock())
            self.assertEqual(os.listdir(folder), [])
            self.assertEqual(os.listdir(keep), ["b_001.wav"])


if __name__ == "__main__":
    unittest.main()
