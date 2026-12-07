"""Local TTS/Edit integration with a provider that deliberately ignores tempo."""
import tempfile
import unittest
from pathlib import Path

import numpy as np

import audio
import jobs
import local_align
import voicefx
import projects
import edit_render
import edit_timeline


class FixedWavEngine:
    def __init__(self, path):
        self.path, self.rates = path, []

    def synth(self, text, voice, rate):
        self.rates.append(rate)
        return self.path

    def synth_many(self, texts, voice, rate, on_item):
        for text in texts:
            on_item(text, self.synth(text, voice, rate))


class TtsEditVoice(unittest.TestCase):
    def test_sweet_routes_once(self):
        native = dict(key="scene:source", rid=voicefx.SWEET_RID, group="tone", name="a")
        items = voicefx.with_local([native])
        self.assertEqual(items[0]["disp"], "Ngọt ngào")
        self.assertEqual(voicefx.for_output(items, ["scene:source"]), ("Ngọt ngào", []))
        self.assertEqual(voicefx.for_output(items, ["scene:source"], capcut=True), ("", ["scene:source"]))
        self.assertEqual(voicefx.for_output(voicefx.with_local([]), [voicefx.LOCAL_SWEET], capcut=True), ("Ngọt ngào", []))

    def test_speed_options_and_legacy_capcut(self):
        self.assertEqual(jobs.voice_params(1.3, local_rate=False), (1.3, None))
        self.assertIn("asetrate=", jobs.voice_params(1.3, link=True)[1])
        self.assertIn("atempo=1.300000", jobs.voice_params(1.3)[1])
        self.assertIn("atempo=2.0,atempo=1.250000", jobs.voice_params(2.5)[1])

    def test_tts_speed_display_uses_baked_rate_but_render_keeps_ratio(self):
        wav=dict(tts_rate=1.2,speed=1.)
        self.assertEqual(edit_render.displayed_voice_rate(wav),1.2)
        self.assertIn("atempo=1.000000",edit_render.voice_filters(wav))
        wav["speed"]=edit_render.relative_voice_rate(wav,1.5)
        self.assertEqual(wav["speed"],1.25)
        self.assertEqual(edit_render.displayed_voice_rate(wav),1.5)
        self.assertIn("atempo=1.250000",edit_render.voice_filters(wav))
        self.assertTrue(edit_timeline.audio_caption(dict(path="a.wav",tts_rate=1,speed=1)).startswith("1.00×"))

    def test_video_speed_from_dubbing_lands_once_and_protects_edit_cuts(self):
        src="example.mp4"
        added, action=local_align.handoff_video([],src,.9,lambda p:{"dur":90.,"audio":True})
        self.assertEqual(action,"added")
        self.assertEqual(added[0]["speed"],.9)
        self.assertAlmostEqual(edit_render.amount(added[0]),100.)
        self.assertEqual(local_align.handoff_video(added,src,.9),(None,"already"))
        self.assertEqual(local_align.handoff_video(added,src,1.),(None,"unchanged"))
        clip={**added[0],"speed":1.}
        changed,action=local_align.handoff_video([clip],src,.9)
        self.assertEqual(action,"applied")
        self.assertEqual(clip["speed"],1.)
        self.assertEqual(changed[0]["speed"],.9)
        cut={**clip,"in":1.}
        self.assertEqual(local_align.handoff_video([cut],src,.9),(None,"protected"))
        self.assertEqual(local_align.handoff_video([clip,cut],src,.9),(None,"protected"))

    @unittest.skipUnless(audio.have_ffmpeg(), "FFmpeg required")
    def test_srt_handoff_renders_rate_pitch_and_sweet_once_without_touching_video(self):
        with tempfile.TemporaryDirectory() as td:
            sr = audio.SR
            t = np.arange(sr * 3) / sr
            src = Path(td, "provider.wav")
            audio.write_wav(str(src), np.round(6500 * np.sin(2 * np.pi * 220 * t) + 4000 * np.sin(2 * np.pi * 5400 * t)).astype("<i2"))
            engine = FixedWavEngine(str(src))
            stop = lambda: False
            preview = lambda rate, link, fx: jobs.text_pcm(engine, "Câu thử cho bảng lồng tiếng.", "voice", rate, 250, False, stop, link=link, voice_fx=fx)
            off, sweet, linked = preview(1.2, False, ""), preview(1.2, False, "Ngọt ngào"), preview(1.2, True, "")
            hz = lambda pcm: np.argmax(abs(np.fft.rfft(pcm))) * sr / len(pcm)
            self.assertAlmostEqual(len(off) / sr, 3 / 1.2, delta=.06)
            self.assertEqual(len(sweet), len(off))
            self.assertGreater(np.mean(abs(sweet.astype(float) - off.astype(float))), 10)
            self.assertAlmostEqual(hz(off), 220, delta=2)
            self.assertAlmostEqual(hz(sweet), 220 * 2**(2.12/12), delta=2)
            self.assertAlmostEqual(hz(linked), 264, delta=2)
            cues = [dict(n=1,start=0.,end=3.,text="Thử đọc câu đầu tiên."),
                    dict(n=2,start=3.,end=6.,text="Thử đọc câu tiếp theo.")]
            for speed in (1.2, 1.3):
                out = jobs.run_srt(engine, cues, "voice", speed, td, f"take-{speed}",
                                   dict(clips=True, fmt="wav", separate_only=True, trim=False, local_rate=True,
                                        voice_fx="Ngọt ngào"),
                                   lambda *x: None, stop, None)
                self.assertIsNone(out["local"])
                self.assertTrue(Path(out["mix"]).is_dir())
                clips = [{"path":"a.mp4","in":.5,"out":4.,"speed":.75},
                         {"path":"b.mp4","in":1.,"out":3.,"speed":1.25}]
                layers = [{"kind":"text","sub":True,"text":"Đã chỉnh tay","start":.3,"end":2.3}]
                bg = {"path":"bed.wav","role":"bgm","gain":.2}
                project = {"clips": clips, "layers": layers, "audio":[bg,{"tts_handoff":True,"path":"old.wav"}]}
                patch = local_align.handoff_voice(project, out["placements"], cues, projects.db_to_vol(-60), projects.db_to_vol(9), voice_rate=speed)
                self.assertNotIn("clips", patch)
                doc = {**project, **patch}
                self.assertIs(doc["clips"], clips)
                self.assertIs(doc["layers"], layers)
                self.assertEqual(doc["clips"][0]["speed"], .75)
                self.assertIs(doc["audio"].pop(0), bg)
                self.assertEqual(len(doc["audio"]), 2)
                self.assertEqual(doc["source_gain"], 0.)
                for clip in doc["audio"]:
                    self.assertAlmostEqual(clip["gain"], 10**.45, places=6)
                    self.assertEqual(clip["speed"], 1., "Do not apply the already baked rate a second time")
                    self.assertEqual(edit_render.displayed_voice_rate(clip), speed)
                    self.assertEqual(edit_render.relative_voice_rate(clip, str(speed).replace(".",",")), 1.)
                    self.assertTrue(edit_timeline.audio_caption(clip).startswith(f"{speed:.2f}×"))
                    self.assertAlmostEqual(audio.probe_duration(clip["path"]), 3/speed, delta=.06)
                    self.assertAlmostEqual(clip["end"]-clip["start"], 3/speed, delta=.06)
                    dry = preview(speed, False, "")
                    wet = audio.decode(clip["path"], trim=False)
                    self.assertGreater(np.mean(abs(wet[:min(len(dry), len(wet))].astype(float) - dry[:min(len(dry), len(wet))])), 10)
                self.assertGreaterEqual(doc["audio"][1]["start"], doc["audio"][0]["end"])
                self.assertEqual([a["start"] for a in doc["audio"]], [0., 3.])
            self.assertEqual(set(engine.rates), {1.})


if __name__ == "__main__":
    unittest.main()
