"""Khung timeline kieu CapCut cua Edit: nut an / khoa / tat tieng o dau moi hang (co tac dung that o xuat va phat), tach / cat dau / cat duoi lop (khong can Tk)."""
import copy, os, shutil, subprocess, sys, tempfile, unittest, wave
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import edit_render as R
import edit_timeline as TL

FF = shutil.which("ffmpeg")


def project():
    return dict(size="1920 × 1080", fps=25, source_gain=.5,
                clips=[dict(path="v.mp4", audio=True, **{"in": 0., "out": 10.})],
                audio=[dict(kind="audio", path="a.wav", start=0., end=14., gain=1., cue=0), dict(kind="audio", path="m.wav", start=0., end=14., gain=.3, role="bgm")],
                layers=[dict(kind="text", text="xin chào", start=1., end=3.),
                        dict(kind="image", path="logo.png", start=0., end=10.),
                        dict(kind="blur", start=0., end=10.),
                        dict(kind="video", path="pip.mp4", start=2., end=6., audio=True, gain=.8, **{"in": 1.})])


class Flags(unittest.TestCase):
    def test_toggle_on_off_leaves_no_trace(self):
        p = project()
        self.assertTrue(TL.toggle_lane(p, 3, "hide"))
        self.assertEqual(p["lanes"], {"3": {"hide": True}})
        self.assertFalse(TL.toggle_lane(p, 3, "hide"))
        self.assertNotIn("lanes", p)                                    # tat het thi khong de lai khoa rong trong tep luu

    def test_only_buttons_that_exist_on_the_row(self):
        p = project()
        self.assertIsNone(TL.toggle_lane(p, 2, "mute"))                 # che mo khong co tieng
        self.assertIsNone(TL.toggle_lane(p, 4, "hide"))                 # hang am thanh khong co nut an (nhu CapCut)
        self.assertNotIn("lanes", p)
        self.assertEqual(TL.lane_buttons(0), ("hide", "lock", "mute"))
        self.assertEqual(TL.lane_buttons(2), ("hide", "lock"))
        self.assertEqual(TL.lane_buttons(4), ("lock", "mute"))

    def test_lane_of_each_kind(self):
        p = project()
        self.assertEqual(TL.lane_of("clips", p["clips"][0]), 0)
        self.assertEqual(TL.lane_of("audio", p["audio"][0]), 4)
        self.assertEqual([TL.lane_of("layers", o) for o in p["layers"]], [3, 1, 2, 1])

    def test_lock_and_hide_follow_the_lane(self):
        p = project()
        TL.toggle_lane(p, 1, "lock")
        TL.toggle_lane(p, 3, "hide")
        self.assertTrue(TL.is_locked(p, "layers", p["layers"][1]))
        self.assertTrue(TL.is_locked(p, "layers", p["layers"][3]))
        self.assertFalse(TL.is_locked(p, "layers", p["layers"][0]))
        self.assertTrue(TL.is_hidden(p, "layers", p["layers"][0]))
        self.assertFalse(TL.is_hidden(p, "layers", p["layers"][1]))
        self.assertEqual(TL.lane_state(p, 1), {"hide": False, "lock": True, "mute": False})

    def test_flags_survive_a_save_and_load(self):
        import json
        p = project()
        TL.toggle_lane(p, 4, "mute")
        back = json.loads(json.dumps(dict(version=1, **p)))
        self.assertTrue(R.lane_flag(back, 4, "mute"))


class Visible(unittest.TestCase):
    def test_nothing_set_returns_same_project(self):
        p = project()
        self.assertIs(R.visible_project(p), p)
        TL.toggle_lane(p, 0, "lock")                                    # khoa khong anh huong dau ra
        self.assertIs(R.visible_project(p), p)

    def test_hide_text_row_drops_only_text(self):
        p = project()
        TL.toggle_lane(p, 3, "hide")
        before = copy.deepcopy(p)
        v = R.visible_project(p)
        self.assertEqual([o["kind"] for o in v["layers"]], ["image", "blur", "video"])
        self.assertEqual(p, before)                                     # khong sua ban goc

    def test_hide_image_row_drops_image_and_overlay_video(self):
        p = project()
        TL.toggle_lane(p, 1, "hide")
        self.assertEqual([o["kind"] for o in R.visible_project(p)["layers"]], ["text", "blur"])

    def test_hide_blur_row(self):
        p = project()
        TL.toggle_lane(p, 2, "hide")
        self.assertEqual([o["kind"] for o in R.visible_project(p)["layers"]], ["text", "image", "video"])

    def test_mute_audio_row_keeps_layers_and_length(self):
        p = project()
        TL.toggle_lane(p, 4, "mute")
        v = R.visible_project(p)
        self.assertEqual(len(v["audio"]), 2)
        self.assertTrue(all(a["gain"] == 0 for a in v["audio"]))
        self.assertEqual(R.length(v), R.length(p))                      # thoi luong ban dung khong doi khi tat tieng
        self.assertEqual(p["audio"][0]["gain"], 1.)
        self.assertTrue(R.expected_audible(v))                          # van con am goc cua video
        v["source_gain"] = 0
        self.assertFalse(R.expected_audible(R.visible_project(dict(v, lanes={"4": {"mute": True}}, layers=[]))))

    def test_mute_video_row_zeroes_source(self):
        p = project()
        TL.toggle_lane(p, 0, "mute")
        v = R.visible_project(p)
        self.assertEqual(v["source_gain"], 0)
        self.assertEqual(p["source_gain"], .5)

    def test_mute_image_row_silences_overlay_video_only(self):
        p = project()
        TL.toggle_lane(p, 1, "mute")
        v = R.visible_project(p)
        self.assertEqual([o.get("gain") for o in v["layers"] if o["kind"] == "video"], [0])
        self.assertEqual(len(v["layers"]), 4)

    def test_hide_video_row_marks_clips_blank(self):
        p = project()
        TL.toggle_lane(p, 0, "hide")
        v = R.visible_project(p)
        self.assertTrue(all(c.get("blank") for c in v["clips"]))
        self.assertFalse(p["clips"][0].get("blank"))
        self.assertEqual(R.length(v), R.length(p))


class Cut(unittest.TestCase):
    def test_can_cut_needs_room_each_side(self):
        o = dict(start=2., end=5.)
        self.assertTrue(TL.can_cut(o, 3.))
        self.assertFalse(TL.can_cut(o, 2.05))
        self.assertFalse(TL.can_cut(o, 4.95))
        self.assertFalse(TL.can_cut(o, 9.))

    def test_trim_text_head_and_tail(self):
        o = dict(kind="text", start=0., end=5.)
        self.assertTrue(TL.trim_to(o, 2., "head"))
        self.assertEqual((o["start"], o["end"]), (2., 5.))
        self.assertTrue(TL.trim_to(o, 4., "tail"))
        self.assertEqual((o["start"], o["end"]), (2., 4.))
        self.assertFalse(TL.trim_to(o, 9., "tail"))
        self.assertEqual((o["start"], o["end"]), (2., 4.))
        with self.assertRaises(ValueError):
            TL.trim_to(o, 3., "middle")

    def test_trim_audio_head_moves_source_start_by_speed(self):
        a = dict(kind="audio", path="x.wav", start=10., end=20., speed=2.)
        TL.trim_to(a, 13., "head")
        self.assertEqual(a["start"], 13.)
        self.assertAlmostEqual(a["in"], 6.)                              # 3 giay tren timeline = 6 giay tep nguon o toc do 2x
        TL.trim_to(a, 15., "head")
        self.assertAlmostEqual(a["in"], 10.)                             # cat tiep cong don

    def test_trim_overlay_video_head_moves_in_point(self):
        v = dict(kind="video", path="x.mp4", start=2., end=8., **{"in": 1.})
        TL.trim_to(v, 5., "head")
        self.assertAlmostEqual(v["in"], 4.)

    def test_split_gives_two_continuous_pieces(self):
        a = dict(kind="audio", path="x.wav", start=1., end=9., speed=1., label="câu một")
        right = TL.split_at(a, 4.)
        self.assertEqual((a["start"], a["end"]), (1., 4.))
        self.assertEqual((right["start"], right["end"]), (4., 9.))
        self.assertAlmostEqual(right["in"], 3.)
        self.assertEqual(right["label"], "câu một")
        self.assertNotIn("in", a)
        self.assertIsNone(TL.split_at(a, 1.02))
        self.assertEqual((a["start"], a["end"]), (1., 4.))

    def test_voice_filters_only_trims_when_cut(self):
        self.assertNotIn("atrim", R.voice_filters(dict(speed=1.)))
        f = R.voice_filters(dict(speed=1.5, **{"in": 2.}))
        self.assertTrue(f.startswith("atrim=start=2.000000,asetpts=PTS-STARTPTS,aresample=48000"))
        self.assertEqual(R.voice_filters(dict(speed=1., **{"in": "x"})), R.voice_filters(dict(speed=1.)))      # gia tri hong khong lam vo xuat


def tone_wav(path, silent_head):
    """WAV 2 giay: `silent_head` giay dau im lang, phan con lai la tieng ro."""
    subprocess.run([FF, "-v", "error", "-y", "-f", "lavfi", "-i", "sine=f=440:d=2:r=44100", "-af", f"volume='8*if(lt(t,{silent_head}),0,1)':eval=frame", str(path)], check=True)


def pcm(path):
    import numpy as np
    with wave.open(str(path), "rb") as w:
        data = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype("float32") / 32768
        return data, w.getframerate() * w.getnchannels()


@unittest.skipUnless(FF, "can ffmpeg")
class RealOutput(unittest.TestCase):
    def setUp(self):
        self.d = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.d, True)

    def test_cut_head_keeps_remaining_audio_in_place(self):
        tone_wav(self.d / "t.wav", 1.0)                                  # im lang 1 giay roi co tieng
        a = dict(kind="audio", path=str(self.d / "t.wav"), start=0., end=2., raw=2., gain=1., speed=1., pitch=False)
        p = dict(size="1920 × 1080", fps=25, source_gain=0., clips=[dict(path="x", **{"in": 0., "out": 2.})], audio=[a], layers=[])
        R.mix_audio(FF, p, str(self.d / "plain.wav"), 0., 2.)
        x, rate = pcm(self.d / "plain.wav")
        self.assertLess(abs(x[:int(rate * .8)]).max(), .01)              # chua cat: giay dau im lang
        TL.trim_to(a, 1.0, "head")                                       # cat dau den vach 1,0 s: phan tieng giu nguyen cho (1..2 s)
        R.mix_audio(FF, p, str(self.d / "cut.wav"), 0., 2.)
        y, rate = pcm(self.d / "cut.wav")
        self.assertLess(abs(y[:int(rate * .9)]).max(), .01)              # truoc vach im lang (phan bi cat)
        self.assertGreater(abs(y[int(rate * 1.2):int(rate * 1.8)]).max(), .2)       # sau vach van con tieng dung cho cu

    def test_cut_head_audio_in_export(self):
        tone_wav(self.d / "t.wav", 1.0)
        subprocess.run([FF, "-v", "error", "-y", "-f", "lavfi", "-i", "color=c=0x202020:s=160x90:r=25:d=2", "-c:v", "libx264", "-pix_fmt", "yuv420p", str(self.d / "v.mp4")], check=True)
        a = dict(kind="audio", path=str(self.d / "t.wav"), start=1., end=2., raw=2., gain=1., speed=1., pitch=False, **{"in": 1.})
        p = dict(size="1920 × 1080", fps=25, source_gain=0., clips=[dict(path=str(self.d / "v.mp4"), **{"in": 0., "out": 2.})], audio=[a], layers=[])
        out = self.d / "o.mp4"
        R.render(FF, p, out, auto=False, opts=dict(res="720P", fps=25, codec="H.264", quality="Được đề xuất", audio="AAC 192 kbps", encoder="Chỉ CPU"))
        subprocess.run([FF, "-v", "error", "-y", "-i", str(out), "-vn", "-ac", "1", "-ar", "8000", str(self.d / "o.wav")], check=True)
        x, rate = pcm(self.d / "o.wav")
        self.assertLess(abs(x[:int(rate * .9)]).max(), .02)
        self.assertGreater(abs(x[int(rate * 1.2):int(rate * 1.8)]).max(), .2)

    def test_muted_audio_row_exports_silence_but_same_length(self):
        tone_wav(self.d / "t.wav", 0)
        subprocess.run([FF, "-v", "error", "-y", "-f", "lavfi", "-i", "color=c=0x202020:s=160x90:r=25:d=2", "-c:v", "libx264", "-pix_fmt", "yuv420p", str(self.d / "v.mp4")], check=True)
        a = dict(kind="audio", path=str(self.d / "t.wav"), start=0., end=2., raw=2., gain=1., speed=1., pitch=False)
        p = dict(size="1920 × 1080", fps=25, source_gain=0., clips=[dict(path=str(self.d / "v.mp4"), **{"in": 0., "out": 2.})], audio=[a], layers=[])
        opts = dict(res="720P", fps=25, codec="H.264", quality="Được đề xuất", audio="AAC 192 kbps", encoder="Chỉ CPU")

        def audio_peak(project, name):
            out = self.d / (name + ".mp4")
            R.render(FF, R.visible_project(project), out, auto=False, opts=opts)
            subprocess.run([FF, "-v", "error", "-y", "-i", str(out), "-vn", "-ac", "1", "-ar", "8000", str(self.d / (name + ".wav"))], check=True)
            x, rate = pcm(self.d / (name + ".wav"))
            return abs(x).max(), len(x) / rate
        loud, dur = audio_peak(p, "loud")
        self.assertGreater(loud, .2)
        TL.toggle_lane(p, 4, "mute")
        quiet, dur2 = audio_peak(p, "quiet")
        self.assertLess(quiet, .01)
        self.assertAlmostEqual(dur, dur2, delta=.1)

    def test_hidden_video_row_exports_black_and_hidden_text_row_exports_no_text(self):
        subprocess.run([FF, "-v", "error", "-y", "-f", "lavfi", "-i", "color=c=0xd0d0d0:s=320x180:r=25:d=2", "-c:v", "libx264", "-pix_fmt", "yuv420p", str(self.d / "v.mp4")], check=True)
        p = dict(size="1920 × 1080", fps=25, source_gain=0., clips=[dict(path=str(self.d / "v.mp4"), **{"in": 0., "out": 2.})], audio=[], layers=[])
        opts = dict(res="720P", fps=25, codec="H.264", quality="Được đề xuất", audio="Không âm thanh", encoder="Chỉ CPU")

        from PIL import Image, ImageChops, ImageStat

        def frame(project, name):
            out = self.d / (name + ".mp4")
            R.render(FF, R.visible_project(project), out, auto=False, opts=opts)
            subprocess.run([FF, "-v", "error", "-y", "-ss", "0.6", "-i", str(out), "-frames:v", "1", str(self.d / (name + ".png"))], check=True)
            return Image.open(self.d / (name + ".png")).convert("L")

        def diff(a, b):
            return ImageStat.Stat(ImageChops.difference(a, b)).mean[0]
        normal = frame(p, "normal")
        self.assertGreater(ImageStat.Stat(normal).mean[0], 180)
        TL.toggle_lane(p, 0, "hide")
        self.assertLess(ImageStat.Stat(frame(p, "hidden")).mean[0], 25)        # hang Video an: hinh den
        TL.toggle_lane(p, 0, "hide")
        p["layers"].append(dict(kind="text", text="HELLO WORLD", font="Be Vietnam Pro", font_file="@Be Vietnam Pro", look=R.LOOKS[0], x=.5, y=.5, size=.2, start=0., end=2.))
        self.assertGreater(diff(normal, frame(p, "text")), 1.0)                  # co chu: khung hinh khac han
        TL.toggle_lane(p, 3, "hide")
        self.assertLess(diff(normal, frame(p, "notext")), .3)                    # an hang Chu: giong het luc chua co chu


@unittest.skipUnless(FF, "can ffmpeg")
class PremixSkipsMuted(unittest.TestCase):
    def test_zero_gain_layers_mix_to_silence_without_decoding(self):
        import edit_premix
        d = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, d, True)
        tone_wav(d / "t.wav", 0)
        layers = [dict(kind="audio", path=str(d / "t.wav"), start=0., end=2., raw=2., gain=0., speed=1., pitch=False),
                  dict(kind="audio", path=str(d / "missing.wav"), start=0., end=2., raw=2., gain=0., speed=1., pitch=False)]    # tep thieu: khong giai ma nen khong loi
        out = d / "v.wav"
        edit_premix.premix(FF, layers, 3., str(out))
        x, _ = pcm(out)
        self.assertEqual(len(x), 3 * 48000 * 2)
        self.assertEqual(abs(x).max(), 0)


class KeysTailLinkPure(unittest.TestCase):
    def test_zoom_keys_by_keysym_char_and_ime(self):
        A = TL.key_action
        self.assertEqual(A("z", "z", 0), "zoom_in")
        self.assertEqual(A("Z", "Z", 2), "zoom_in")                    # Caps Lock
        self.assertEqual(A("x", "x", 8), "zoom_out")                   # NumLock tren Windows = 0x8
        self.assertEqual(A("??", "z", 0), "zoom_in")                   # bo go lam doi ma phim: van doc ky tu that
        self.assertEqual(A("", "X", 0), "zoom_out")
        self.assertEqual(A("equal", "=", 0), "zoom_in")
        self.assertEqual(A("minus", "-", 0), "zoom_out")
        self.assertEqual(A("equal", "=", 4), "zoom_in")                # Ctrl + (nhu CapCut)
        self.assertEqual(A("minus", "-", 4), "zoom_out")
        self.assertEqual(A("n", "n", 0), "snap_auto")
        self.assertEqual(A("p", "p", 0), "snap_main")
        self.assertEqual(A("grave", "`", 0), "link")
        self.assertEqual(A("asciitilde", "~", 1), "link")

    def test_windows_zoom_raw_virtual_keys_when_ime_alters_keysym(self):
        A = TL.key_action
        self.assertEqual(A("??", "", 0, True, 0x5A), "zoom_in")
        self.assertEqual(A("NoSymbol", "", 0, True, 0x58), "zoom_out")
        self.assertIsNone(A("??", "", 4, True, 0x5A))
        self.assertIsNone(A("??", "", 0x20000, True, 0x58))
        self.assertIsNone(A("??", "", 0, False, 0x5A))

    def test_zoom_keys_ignore_ctrl_and_alt_letters(self):
        A = TL.key_action
        self.assertIsNone(A("z", "\x1a", 4))                           # Ctrl+Z la hoan tac, khong phai phong
        self.assertIsNone(A("x", "\x18", 4))
        self.assertIsNone(A("z", "z", 0x20000, True))                  # Alt (Windows)
        self.assertIsNone(A("z", "z", 0x8, False))                     # Mod1 (Mac / Linux)
        self.assertIsNone(A("minus", "-", 0x20000, True))
        self.assertIsNone(A("a", "a", 0))
        self.assertIsNone(A("Shift_L", "", 1))

    def test_tail_pad_and_window_total(self):
        self.assertAlmostEqual(TL.tail_pad(16), 2.0)                   # toi thieu 2 giay
        self.assertAlmostEqual(TL.tail_pad(10753), 10753 * TL.TAIL_FRAC)
        self.assertAlmostEqual(TL.window_total(100), 100 + 12.0)
        self.assertGreater(TL.window_total(0), .1)
        # chua cho trong thi diem cuoi nam trong cua so, khong sat mep
        d = 120.
        self.assertLess(d / TL.window_total(d), .95)

    def test_centre_snap(self):
        x, y, g = TL.centre_snap(.5 + 5 / 1000, .8, 1000, 560)
        self.assertEqual((x, y, g), (.5, .8, (True, False)))
        x, y, g = TL.centre_snap(.6, .5 - 3 / 560, 1000, 560)
        self.assertEqual((x, y, g), (.6, .5, (False, True)))
        self.assertEqual(TL.centre_snap(.7, .2, 1000, 560)[2], (False, False))

    def test_store_peek_returns_nearest_cached_thumb_without_queueing(self):
        st = TL.Store(None)
        im = object()
        st.thumbs[("t", "v.mp4", 3.5, TL.THUMB_H)] = im
        self.assertIs(st.peek("v.mp4", 3.7), im)
        self.assertIs(st.peek("v.mp4", 4.3), im)                       # lech 1 nac van lay
        self.assertIsNone(st.peek("v.mp4", 9.0))
        self.assertIsNone(st.peek("other.mp4", 3.5))
        self.assertEqual(len(st.pending), 0)                            # chi doc, khong xep hang nap

    def test_linked_subs_and_shared_style(self):
        sub = lambda i, **k: dict(kind="text", text="c%d" % i, start=i, end=i + 1, x=.5, y=.86, size=.048, look="A", font="F", sub=True, **k)
        a, b, c = sub(0), sub(1), sub(2)
        cue = dict(kind="text", text="cue", start=3, end=4, cue=0, size=.048, look="A", font="F")        # tu can giong (cue) cung la dong phu de
        manual = dict(kind="text", text="tay", start=5, end=6, size=.07, look="B", font="G")
        img = dict(kind="image", path="x.png", start=0, end=9)
        layers = [a, b, c, cue, manual, img]
        self.assertEqual([id(x) for x in R.linked_subs(layers, a)], [id(a), id(b), id(c), id(cue)])
        self.assertEqual(R.linked_subs(layers, manual), [manual])
        a["size"], a["look"], a["font"] = .09, "Z", "Anton"
        n = R.share_sub_style(layers, a, ["size", "look", "font"], R.LINKED_STYLE)
        self.assertEqual(n, 3)
        for x in (b, c, cue):
            self.assertEqual((x["size"], x["look"], x["font"]), (.09, "Z", "Anton"))
        self.assertEqual((manual["size"], manual["look"], manual["font"]), (.07, "B", "G"))   # chu them tay giu rieng
        a["size"] = .03                                                  # mac dinh (khong bat lien ket) chi chia se font / hieu ung
        self.assertEqual(R.share_sub_style(layers, a, ["size"]), 0)
        self.assertEqual(b["size"], .09)


if __name__ == "__main__":
    unittest.main()
