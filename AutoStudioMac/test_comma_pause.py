# -*- coding: utf-8 -*-
"""Nghi nhe o dau phay / dau cau trong giong doc: tach ve dai, doc rieng roi noi bang khoang nghi; ve ngan thi khong tach; comma = 0 -> y het cach cu."""
import ast, os, shutil, struct, tempfile, unittest, wave
from pathlib import Path
from unittest import mock

import numpy as np

try:
    import tkinter  # noqa: F401
except ImportError:
    import fake_tk  # noqa: F401
import audio
import jobs
import textplan as T
from ninhdon import plan as ND

SRC = Path(__file__).resolve().parent
HAVE_FF = bool(audio.have_ffmpeg() or shutil.which("ffmpeg"))
LONG = "Anh ấy bước vào phòng, nhìn quanh một lượt, rồi lặng lẽ ngồi xuống. Cô ấy không nói gì cả."


def tone(path, sec=0.4):
    n = int(24000 * sec)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(24000)
        w.writeframes(b"".join(struct.pack("<h", int(12000 * np.sin(i * 0.12))) for i in range(n)))
    return str(path)


class FakeEngine:
    """Moi doan chu -> mot tep 0,4 giay; ghi lai cac doan duoc gui."""
    def __init__(self, folder):
        self.folder, self.sent = Path(folder), []

    def synth(self, text, voice, rate=1.0):
        self.sent.append(text)
        return tone(self.folder / ("t%d.wav" % len(self.sent)))

    def synth_many(self, texts, voice, rate, on_item):
        for t in texts:
            on_item(t, self.synth(t, voice, rate))


class SoftSplit(unittest.TestCase):
    def test_long_clauses_split_with_light_pauses_and_keep_their_punctuation(self):
        got = T.soft_split("Hôm nay trời đẹp, chúng ta cùng đi chơi nhé.", 0.15)
        self.assertEqual(got, [("Hôm nay trời đẹp,", 0.15), ("chúng ta cùng đi chơi nhé.", 0.0)])
        got = T.soft_split(LONG, 0.15)
        self.assertEqual([t for t, _ in got], ["Anh ấy bước vào phòng,", "nhìn quanh một lượt,", "rồi lặng lẽ ngồi xuống.", "Cô ấy không nói gì cả."])
        self.assertEqual([round(w, 2) for _, w in got], [0.15, 0.15, 0.3, 0.0])             # phay = 1x, het cau = 2x, ve cuoi = 0

    def test_short_clauses_numbers_and_lists_are_not_cut(self):
        for s in ("Nhưng mà, anh nói đi.", "Táo, cam, quýt, bưởi, xoài.", "Vâng, tôi hiểu."):
            self.assertEqual(T.soft_split(s, 0.15), [(s, 0.0)], s)
        self.assertEqual(T.soft_split("Giá là 1,5 triệu, rẻ hơn mọi khi nhiều lắm đấy bạn ơi.", 0.15)[0][0], "Giá là 1,5 triệu,")   # 1,5 khong phai dau phay
        self.assertEqual(len(T.soft_split("Giá là 1,5 triệu, rẻ hơn mọi khi nhiều lắm đấy bạn ơi.", 0.15)), 2)
        self.assertEqual(len(T.soft_split("Phần cuối rất dài nhưng sau dấu phẩy chỉ còn, ừ ờ.", 0.15)), 1)           # phan con lai qua ngan: khong tach
        got = T.soft_split("Vâng, tôi hiểu rồi, nhưng tôi vẫn chưa đồng ý với anh.", 0.15)
        self.assertEqual([t for t, _ in got], ["Vâng, tôi hiểu rồi,", "nhưng tôi vẫn chưa đồng ý với anh."])          # «Vâng,» qua ngan: gop vao ve ke, chi cat o dau phay thu hai
        self.assertEqual(len(T.soft_split("Vâng, tôi hiểu rồi nhưng tôi vẫn chưa đồng ý với anh.", 0.15)), 1)         # chi co dau phay sau «Vâng»: khong cat

    def test_switched_off_or_bad_values_do_nothing(self):
        for c in (0, 0.0, -1):
            self.assertEqual(T.soft_split(LONG, c), [(LONG, 0.0)])
        self.assertEqual(T.soft_split("", 0.15), [("", 0.0)])

    def test_semicolon_and_closing_quotes(self):
        got = T.soft_split('Ông nói rất chậm rãi; bà vẫn lặng im không đáp lại lời nào cả.', 0.2)
        self.assertEqual([round(w, 2) for _, w in got], [0.3, 0.0])                         # ; = 1,5x
        got = T.soft_split('Ông nói: "Tôi sẽ đi, nhưng không phải hôm nay." Rồi ông quay lưng bỏ đi.', 0.15)
        self.assertEqual("".join(t for t, _ in got).replace(" ", ""), 'Ôngnói:"Tôisẽđi,nhưngkhôngphảihômnay."Rồiôngquaylưngbỏđi.')   # khong mat chu nao
        self.assertTrue(all(T.speakable(t) for t, _ in got))

    def test_no_text_is_lost_or_reordered(self):
        for s in (LONG, "A, B, C, và D nữa. " * 6, "Một câu rất dài, " * 12 + "kết thúc."):
            parts = T.soft_split(s, 0.15)
            self.assertEqual(" ".join(t for t, _ in parts), " ".join(s.split()))


class Pieces(unittest.TestCase):
    def test_off_is_the_old_behaviour(self):
        self.assertEqual(jobs.speech_pieces(LONG, 250, 0.0), [(LONG, 0.0)])
        long = ("Câu đầu tiên khá dài để vượt giới hạn ký tự. " * 8).strip()
        old = [c for c in T.split_text(long, 100) if T.speakable(c)]
        got = jobs.speech_pieces(long, 100, 0.0, 0.12)
        self.assertEqual([t for t, _ in got], old)
        self.assertEqual([w for _, w in got], [0.12] * (len(old) - 1) + [0.0])

    def test_on_adds_pauses_inside_and_keeps_the_join_between_chunks(self):
        got = jobs.speech_pieces(LONG, 250, 0.15, 0.12)
        self.assertEqual([t for t, _ in got][0], "Anh ấy bước vào phòng,")
        self.assertEqual(got[-1][1], 0.0)
        self.assertEqual([round(w, 2) for _, w in got], [0.15, 0.15, 0.3, 0.0])
        long = ("Anh ấy bước vào phòng, nhìn quanh một lượt rồi ngồi xuống. " * 6).strip()
        chunks = [c for c in T.split_text(long, 120) if T.speakable(c)]
        self.assertGreater(len(chunks), 1)
        got = jobs.speech_pieces(long, 120, 0.15, 0.12)
        self.assertIn(0.12, [w for _, w in got])                                        # cho noi giua cac doan cu van la 0,12
        self.assertEqual(got[-1][1], 0.0)

    def test_empty_and_unspeakable(self):
        self.assertEqual(jobs.speech_pieces("", 250, 0.15), [])
        self.assertEqual(jobs.speech_pieces("... ---", 250, 0.15), [])

    def test_setting_parser(self):
        self.assertEqual(jobs._comma("0,2"), 0.2)
        self.assertEqual(jobs._comma(" 0.15 "), 0.15)
        self.assertEqual(jobs._comma(9), 1.5)
        for bad in (None, "", "abc", -3, "-0.5"):
            self.assertEqual(jobs._comma(bad), 0.0, bad)


@unittest.skipUnless(HAVE_FF, "can ffmpeg")
class Rendering(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        self.cancel = lambda: False

    def groups(self, comma, text="Hôm nay trời đẹp, chúng ta cùng đi chơi nhé."):
        eng = FakeEngine(self.d)
        res, errs = jobs.render_groups(eng, [text], "v", 1.0, 250, False, self.cancel, comma=comma)
        self.assertEqual(errs, {})
        return eng, res[0]

    def test_clauses_are_read_separately_and_joined_by_the_pause(self):
        eng, pcm = self.groups(0.15)
        self.assertEqual(eng.sent, ["Hôm nay trời đẹp,", "chúng ta cùng đi chơi nhé."])
        self.assertAlmostEqual(audio.seconds(pcm), 0.4 + 0.15 + 0.4, delta=0.03)

    def test_off_sends_the_whole_sentence_once(self):
        eng, pcm = self.groups(0.0)
        self.assertEqual(eng.sent, ["Hôm nay trời đẹp, chúng ta cùng đi chơi nhé."])
        self.assertAlmostEqual(audio.seconds(pcm), 0.4, delta=0.03)

    def test_inner_sentence_end_gets_a_longer_pause(self):
        eng, pcm = self.groups(0.15, LONG)
        self.assertEqual(len(eng.sent), 4)
        self.assertAlmostEqual(audio.seconds(pcm), 4 * 0.4 + 0.15 + 0.15 + 0.3, delta=0.05)

    def test_a_failed_sentence_is_retried_with_the_same_pauses(self):
        class Flaky(FakeEngine):
            def synth_many(self, texts, voice, rate, on_item):
                for t in texts:
                    on_item(t, jobs.TtsError("loi tam"))                                   # lan dau loi het -> render_groups thu lai bang text_pcm
        eng = Flaky(self.d)
        res, errs = jobs.render_groups(eng, ["Hôm nay trời đẹp, chúng ta cùng đi chơi nhé."], "v", 1.0, 250, False, self.cancel, comma=0.15)
        self.assertEqual(errs, {})
        self.assertEqual(len(eng.sent), 2)
        self.assertAlmostEqual(audio.seconds(res[0]), 0.95, delta=0.012)

    def test_text_pcm_preview_matches(self):
        eng = FakeEngine(self.d)
        pcm = jobs.text_pcm(eng, "Hôm nay trời đẹp, chúng ta cùng đi chơi nhé.", "v", 1.0, 250, False, self.cancel, comma=0.15)
        self.assertEqual(len(eng.sent), 2)
        self.assertAlmostEqual(audio.seconds(pcm), 0.95, delta=0.03)
        eng2 = FakeEngine(self.d)
        jobs.text_pcm(eng2, "Hôm nay trời đẹp, chúng ta cùng đi chơi nhé.", "v", 1.0, 250, False, self.cancel)
        self.assertEqual(len(eng2.sent), 1)

    def test_subtitle_dubbing_options_reach_the_engine(self):
        cues = [dict(n=1, start=0.0, end=4.0, text="Hôm nay trời đẹp, chúng ta cùng đi chơi nhé.")]
        on, off = FakeEngine(self.d), FakeEngine(self.d)
        jobs.render_cues(on, cues, "v", 1.0, 250, False, self.cancel, o=dict(comma="0.15"))
        jobs.render_cues(off, cues, "v", 1.0, 250, False, self.cancel, o={})
        self.assertEqual(len(on.sent), 2)
        self.assertEqual(len(off.sent), 1)

    def test_text_to_speech_job_uses_it(self):
        eng = FakeEngine(self.d)
        out, msg = jobs.run_text(eng, "Hôm nay trời đẹp, chúng ta cùng đi chơi nhé. Ta đi thôi nào các bạn ơi.", "v", 1.0, 0.35, 0.8, 250, self.d, "x", "wav", 3, False,
                                 lambda p, t="": None, self.cancel, None, comma=0.15)
        self.assertEqual(len(eng.sent), 3)                                              # 2 ve cua cau 1 + cau 2 (ngan, giu nguyen)
        self.assertTrue(os.path.isfile(out))


class NinhDon(unittest.TestCase):
    def test_plan_gets_text_and_pause_items(self):
        text = "Hôm nay trời đẹp, chúng ta cùng đi chơi nhé. Ta đi thôi."
        off = ND.build_plan(text, 0.35, 0.8, 320)
        on = ND.build_plan(text, 0.35, 0.8, 320, comma_pause=0.15)
        self.assertEqual([x for x in off if x[0] == "text"][0][1], "Hôm nay trời đẹp, chúng ta cùng đi chơi nhé.")
        self.assertEqual(on[:3], [("text", "Hôm nay trời đẹp,"), ("pause", 0.15), ("text", "chúng ta cùng đi chơi nhé.")])
        self.assertEqual(on[3], ("pause", 0.35))                                         # nghi sau cau van la cai dat «nghi sau moi cau»
        self.assertEqual(ND.build_plan(text, 0.35, 0.8, 320, comma_pause=0.0), off)

    def test_pause_tags_and_ends_are_still_clean(self):
        plan = ND.build_plan("Câu thứ nhất ở đây, rồi đến vế sau nữa. [nghỉ 2s] Câu thứ hai ở đây.", 0.35, 0.8, 320, comma_pause=0.15)
        self.assertEqual(plan[-1][0], "text")
        self.assertNotEqual(plan[0][0], "pause")
        self.assertEqual(plan[0][0], "text")
        self.assertTrue(all(not (a[0] == "pause" and b[0] == "pause") for a, b in zip(plan, plan[1:])), plan)      # khong co 2 khoang nghi lien nhau
        base = ND.build_plan("Câu thứ nhất ở đây, rồi đến vế sau nữa. [nghỉ 2s] Câu thứ hai ở đây.", 0.35, 0.8, 320)
        self.assertEqual([x for x in plan if x[0] == "pause"][-1], [x for x in base if x[0] == "pause"][-1])    # [nghi 2s] cong nghi xuong dong: khong bi dau phay lam doi


class CloneVoice(unittest.TestCase):
    def synth(self, comma):
        from ninhdon import cloneproxy as CP
        d = tempfile.mkdtemp()
        spoken = []

        class Eng:
            def speak(self, text, kind, name, vpath, wav):
                spoken.append(text)
                tone(wav)

        me = mock.MagicMock()
        me.check.return_value = ""
        me._engine.return_value = Eng()
        me.path_of.return_value = "ref.wav"
        kw = {"comma": comma} if comma is not None else {}
        res, errs = CP.CloneVoices.synth_many(me, ["Hôm nay trời đẹp, chúng ta cùng đi chơi nhé."], "★", lambda: False, audio.decode, trim=False, **kw)
        self.assertEqual(errs, {})
        return spoken, audio.seconds(res[0])

    @unittest.skipUnless(HAVE_FF, "can ffmpeg")
    def test_clone_voice_gets_the_same_pauses(self):
        spoken, sec = self.synth(0.15)
        self.assertEqual(len(spoken), 2)
        self.assertAlmostEqual(sec, 0.95, delta=0.012)                                  # 0,4 + 0,15 + 0,4 (khong phai 0,12 nhu giua cac doan thuong)
        spoken, sec = self.synth(None)
        self.assertEqual(len(spoken), 1)
        self.assertAlmostEqual(sec, 0.4, delta=0.03)


class Wiring(unittest.TestCase):
    """app.py: cai dat «Nghi nhe o dau phay» duoc doc va truyen vao ca 3 duong: xem thu, chu -> giong, long tieng SRT."""
    def test_common_reads_the_field(self):
        import app
        me = mock.MagicMock()
        me.cur_voice.return_value = "v"
        me.audio_params.return_value = (1.0, 0, 0)
        me.v_trim.get.return_value = True
        me.v_plink.get.return_value = False
        me.vfx_keys.return_value = []
        for raw, want in (("0,2", 0.2), ("0.15", 0.15), ("x", 0.15), ("-3", 0.0), ("9", 1.5), ("0", 0.0)):
            me.v_comma.get.return_value = raw
            self.assertEqual(app.App.common(me)["comma"], want, raw)

    def test_all_three_paths_pass_it_on(self):
        tree = ast.parse((SRC / "app.py").read_text(encoding="utf-8"))
        seen = {"text_pcm": False, "run_text": False, "srt": False, "cfg": False}
        for n in ast.walk(tree):
            if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr in ("text_pcm", "run_text"):
                seen[n.func.attr] = any(k.arg == "comma" for k in n.keywords)
            if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == "dict" and any(k.arg == "max_speed" for k in n.keywords):
                seen["srt"] = any(k.arg == "comma" for k in n.keywords)
            if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr == "update" and any(k.arg == "sgap" for k in n.keywords):
                seen["cfg"] = any(k.arg == "comma" for k in n.keywords)
        self.assertEqual(seen, {"text_pcm": True, "run_text": True, "srt": True, "cfg": True})


if __name__ == "__main__":
    unittest.main()
