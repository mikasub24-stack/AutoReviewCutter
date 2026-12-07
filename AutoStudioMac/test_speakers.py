# -*- coding: utf-8 -*-
"""Long tieng HAI NGUOI + giong ★ (clone) trong tab Long tieng SRT: the [Nam]/[Nu], chon giong theo nguoi noi, doc giong ★, chay run_srt that voi ffmpeg.
Chay:  python test_speakers.py"""
import os, sys, tempfile, shutil, unittest
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import speakers as S
import jobs, audio

CUES = [dict(n=1, start=0.0, end=2.0, text="[Nam] Anh đi đâu đấy?"),
        dict(n=2, start=2.5, end=4.5, text="[Nữ] Em về nhà."),
        dict(n=3, start=5.0, end=7.0, text="Trời sắp mưa rồi."),
        dict(n=4, start=7.5, end=9.0, text="(Nam) Ừ, thế về đi."),
        dict(n=5, start=9.5, end=11.0, text="nữ: Mai gặp lại nhé.")]


class Parse(unittest.TestCase):
    def test_tags(self):
        cases = {"[Nam] Anh đi đâu?": (S.NAM, "Anh đi đâu?"), "[NỮ] Em đây": (S.NU, "Em đây"), "[nu]Em đây": (S.NU, "Em đây"), "(Female) Hello": (S.NU, "Hello"),
                 "{male} Hi": (S.NAM, "Hi"), "[F] ok": (S.NU, "ok"), "[M]: ok": (S.NAM, "ok"), "- [Nam] Xin chào": (S.NAM, "Xin chào"), "Nam: Xin chào": (S.NAM, "Xin chào"),
                 "Nữ : Chào anh": (S.NU, "Chào anh"), "【Nữ】Chào": (S.NU, "Chào")}
        for text, (who, clean) in cases.items():
            self.assertEqual(S.parse(text)[:2], (who, clean), text)

    def test_not_tags(self):
        for text in ["Nam đi học rồi.", "[Tiếng cười] Haha", "(cười) ừ", "Nam và Nữ cùng đi", "Anh Nam: ơi", "[Nam] ", "12:30 họp", "Hà Nội: trời mưa", "Mẹ: về đi con"]:
            who, clean, _ = S.parse(text)
            if text == "[Nam] ":
                self.assertEqual((who, clean), (S.NAM, ""))
            else:
                self.assertEqual((who, clean), (None, text), text)

    def test_multiline_and_extra(self):
        who, clean, extra = S.parse("- [Nam] Anh đi đâu?\n- [Nữ] Em về nhà.")
        self.assertEqual((who, clean, extra), (S.NAM, "Anh đi đâu?\nEm về nhà.", 1))
        who, clean, extra = S.parse("[Nữ] Dòng một\nDòng hai")
        self.assertEqual((who, clean, extra), (S.NU, "Dòng một\nDòng hai", 0))

    def test_prepare(self):
        out, st = S.prepare(CUES)
        self.assertEqual([c["speaker"] for c in out], [S.NAM, S.NU, None, S.NAM, S.NU])
        self.assertEqual(out[0]["text"], "Anh đi đâu đấy?"); self.assertEqual(out[4]["text"], "Mai gặp lại nhé.")
        self.assertEqual(CUES[0]["text"], "[Nam] Anh đi đâu đấy?", "không sửa cues gốc")
        self.assertEqual((st[S.NAM], st[S.NU], st["none"], st["mixed"]), (2, 2, 1, 0))
        self.assertIn("2 dòng [Nam]", S.summary(st))
        self.assertTrue(S.has_tags(CUES)); self.assertFalse(S.has_tags([dict(text="Xin chào")]))
        out, st = S.prepare([dict(n=1, start=0, end=1, text="[Nam]")])
        self.assertEqual((out[0]["speaker"], out[0]["text"]), (None, "")); self.assertEqual(st["none"], 1)

    def test_leftover_odd_tags(self):
        cues = [dict(n=1, text="[Nam 1] Chào"), dict(n=2, text="[Nam] Chào"), dict(n=3, text="(cười) ừ"), dict(n=4, text="[Tiếng đóng cửa] Rầm"), dict(n=5, text="[Nam - Hùng] Đi thôi"),
                dict(n=6, text="Nam đi học"), dict(n=7, text="Dòng một\n(Nữ trẻ) dòng hai"), dict(n=8, text="[Người 2] ơi"), dict(n=9, text="[NỮ] ok")]
        prepared, _ = S.prepare(cues)
        self.assertEqual(S.leftover(prepared), [1, 5, 7, 8], "chỉ những dòng còn thẻ người nói viết lạ; thẻ đúng đã được bỏ, tiếng động / chữ thường thì không tính")
        self.assertEqual(S.leftover([dict(n=1, text="Xin chào")]), [])

    def test_voice_choice(self):
        out, _ = S.prepare(CUES)
        v = S.voices_for(out, "MAIN", {S.NAM: "V_NAM", S.NU: S.spec_of_clone("Chị Hoa")})
        self.assertEqual(v, ["V_NAM", "clone:Chị Hoa", "MAIN", "V_NAM", "clone:Chị Hoa"])
        self.assertEqual(S.voices_for(out, "MAIN", {S.NAM: "V_NAM"}), ["V_NAM", "MAIN", "MAIN", "V_NAM", "MAIN"], "chưa chọn giọng Nữ → dùng giọng chính")
        self.assertEqual(S.voices_for(out, "MAIN"), ["MAIN"] * 5)
        self.assertTrue(S.is_clone("clone:x")); self.assertFalse(S.is_clone("BV074_streaming")); self.assertEqual(S.clone_name("clone:Chị Hoa"), "Chị Hoa")


def tone(freq, sec=1.0):
    t = np.arange(int(audio.SR * sec)) / audio.SR
    return (np.sin(2 * np.pi * freq * t) * 8000).astype("<i2")


class FakeCapcut:
    """Thay jobs.render_groups: moi giong CapCut doc ra mot tan so rieng, ghi lai (giong, cac cau) da duoc yeu cau."""
    def __init__(self, fail=None):
        self.calls, self.fail = [], fail or {}
        self.freq, self.processing = {}, []

    def __call__(self, engine, groups, voice, rate, limit, trim, cancel, pitch=0.0, link=False, progress=None, voice_fx="", local_rate=True):
        self.calls.append((voice, list(groups), rate))
        self.processing.append((voice_fx, local_rate))
        f = self.freq.setdefault(voice, 300 + 100 * len(self.freq))
        res, errs = {}, {}
        for k, g in enumerate(groups):
            if g in self.fail.get(voice, ()):
                errs[k] = jobs.TtsError("lỗi giả")
            else:
                res[k] = tone(f, 0.6)
            if progress:
                progress(k + 1, len(groups), "net")
        if progress:
            progress(len(groups), len(groups), "dec")
        return res, errs


class FakeClone:
    def __init__(self, names=("Chị Hoa",), why=""):
        self.names, self.why, self.calls = names, why, []

    def check(self, names):
        return self.why or ("" if all(n in self.names for n in names) else "thiếu giọng ★")

    def synth_many(self, texts, name, cancel, decode, progress=None, log=None, af=None, trim=True, limit=320):
        self.calls.append((name, list(texts), af))
        res = {}
        for k, t in enumerate(texts):
            res[k] = tone(700, 0.8)
            if progress:
                progress(k + 1, len(texts))
        return res, {}


class Route(unittest.TestCase):
    def setUp(self):
        self.real = jobs.render_groups
        self.cap = FakeCapcut()
        jobs.render_groups = self.cap

    def tearDown(self):
        jobs.render_groups = self.real

    def test_single_capcut_voice_is_unchanged(self):
        cues = [dict(n=i, start=i, end=i + 1, text="câu %d" % i) for i in range(1, 4)]
        res, errs = jobs.render_cues(None, cues, "BV074", 1.1, 250, True, lambda: False, o={})
        self.assertEqual(len(self.cap.calls), 1); self.assertEqual(self.cap.calls[0][0], "BV074"); self.assertEqual(sorted(res), [0, 1, 2]); self.assertEqual(errs, {})

    def test_two_speakers_two_capcut_voices_keep_order_and_progress(self):
        cues, _ = S.prepare(CUES)
        seen = []
        res, errs = jobs.render_cues(None, cues, "MAIN", 1.0, 250, True, lambda: False, progress=lambda d, n, ph: seen.append((d, n, ph)), o={"voices": {S.NAM: "V_NAM", S.NU: "V_NU"}})
        self.assertEqual({c[0]: c[1] for c in self.cap.calls}, {"V_NAM": ["Anh đi đâu đấy?", "Ừ, thế về đi."], "V_NU": ["Em về nhà.", "Mai gặp lại nhé."], "MAIN": ["Trời sắp mưa rồi."]})
        self.assertEqual(sorted(res), [0, 1, 2, 3, 4]); self.assertEqual(errs, {})
        f = self.cap.freq
        order = [("V_NAM", 0), ("V_NU", 1), ("MAIN", 2), ("V_NAM", 3), ("V_NU", 4)]
        for voice, k in order:
            self.assertEqual(int(np.argmax(np.abs(np.fft.rfft(res[k].astype(float)))) / (len(res[k]) / audio.SR)), f[voice], "câu %d phải do giọng %s đọc" % (k, voice))
        self.assertTrue(all(n == 5 and ph == "net" for _, n, ph in seen)); self.assertEqual(seen[-1][0], 5)
        ds = [d for d, _, _ in seen]; self.assertEqual(ds, sorted(ds), "thanh tiến độ không chạy lùi")

    def test_clone_voice_for_one_speaker(self):
        cues, _ = S.prepare(CUES)
        clone = FakeClone()
        res, errs = jobs.render_cues(None, cues, "MAIN", 1.25, 250, True, lambda: False, o={"voices": {S.NAM: "V_NAM", S.NU: S.spec_of_clone("Chị Hoa")}, "clone": clone})
        self.assertEqual(clone.calls[0][:2], ("Chị Hoa", ["Em về nhà.", "Mai gặp lại nhé."]))
        self.assertIn("atempo=1.2500", clone.calls[0][2], "tốc độ giọng ★ đi qua ffmpeg atempo")
        self.assertEqual({c[0] for c in self.cap.calls}, {"V_NAM", "MAIN"}); self.assertEqual(sorted(res), [0, 1, 2, 3, 4])

    def test_local_filter_reaches_both_voice_engines(self):
        cues, _ = S.prepare(CUES)
        clone = FakeClone()
        jobs.render_cues(None, cues, "MAIN", 1.3, 250, True, lambda: False,
                         o={"voices": {S.NU: S.spec_of_clone("Chị Hoa")}, "clone": clone, "voice_fx": "Ngọt ngào"})
        self.assertEqual(self.cap.processing, [("Ngọt ngào", True)])
        self.assertIn("highpass=f=115", clone.calls[0][2])
        self.assertIn("atempo=1.300000", clone.calls[0][2])

    def test_all_clone_needs_no_capcut(self):
        cues = [dict(n=1, start=0, end=1, text="xin chào"), dict(n=2, start=1, end=2, text="tạm biệt")]
        clone = FakeClone()
        res, _ = jobs.render_cues(None, cues, S.spec_of_clone("Chị Hoa"), 1.0, 250, True, lambda: False, o={"clone": clone})
        self.assertEqual(self.cap.calls, []); self.assertEqual(sorted(res), [0, 1])
        self.assertIsNone(clone.calls[0][2], "tốc độ 1.0 và không đổi cao độ: không cần bộ lọc")

    def test_errors_map_to_right_cue_and_unavailable_clone_is_explained(self):
        cues, _ = S.prepare(CUES)
        self.cap.fail = {"V_NAM": ["Ừ, thế về đi."]}
        res, errs = jobs.render_cues(None, cues, "MAIN", 1.0, 250, True, lambda: False, o={"voices": {S.NAM: "V_NAM"}})
        self.assertEqual(sorted(errs), [3]); self.assertEqual(sorted(res), [0, 1, 2, 4])
        n0 = len(self.cap.calls)
        with self.assertRaisesRegex(jobs.TtsError, "môi trường VieNeu"):
            jobs.render_cues(None, cues, "MAIN", 1.0, 250, True, lambda: False, o={"voices": {S.NU: S.spec_of_clone("X")}, "clone": FakeClone(why="Giọng ★ cần môi trường VieNeu")})
        with self.assertRaisesRegex(jobs.TtsError, "chưa sẵn sàng"):
            jobs.render_cues(None, cues, "MAIN", 1.0, 250, True, lambda: False, o={"voices": {S.NU: S.spec_of_clone("X")}})
        self.assertEqual(len(self.cap.calls), n0, "báo lỗi giọng ★ trước khi gửi CapCut thêm câu nào")

    def test_cancel_during_clone_becomes_cancelled(self):
        class Dying(FakeClone):
            def synth_many(self, *a, **k):
                raise RuntimeError("Đã dừng")
        cues = [dict(n=1, start=0, end=1, text="xin chào")]
        with self.assertRaises(jobs.Cancelled):
            jobs.render_cues(None, cues, S.spec_of_clone("Chị Hoa"), 1.0, 250, True, lambda: True, o={"clone": Dying()})


@unittest.skipUnless(audio.have_ffmpeg() or shutil.which("ffmpeg"), "cần ffmpeg")
class RunSrt(unittest.TestCase):
    def test_full_job_two_speakers_writes_clips_report_and_sidecar(self):
        real = jobs.render_groups
        cap = FakeCapcut()
        jobs.render_groups = cap
        d = tempfile.mkdtemp()
        try:
            cues, st = S.prepare(CUES)
            o = dict(limit=250, trim=True, workers=3, max_speed=1.0, min_gap=0.0, fmt="mp3", pitch=0.0, link=False, clips=True,
                     voices={S.NAM: "V_NAM", S.NU: S.spec_of_clone("Chị Hoa")}, clone=FakeClone())
            prog = []
            r = jobs.run_srt(None, cues, "MAIN", 1.0, d, "thu", o, lambda p, t: prog.append((p, t)), lambda: False, None)
            self.assertEqual(r["stats"]["ok"], 5); self.assertEqual(r["failed"], [])
            self.assertEqual([p["speaker"] for p in r["placements"]], [S.NAM, S.NU, None, S.NAM, S.NU])
            self.assertEqual([round(p["pos"], 2) for p in r["placements"]], [0.0, 2.5, 5.0, 7.5, 9.5], "mỗi câu đúng mốc SRT dù do giọng nào đọc")
            for p in r["placements"]:
                self.assertTrue(os.path.isfile(p["file"]), p["file"])
            rep = open(os.path.join(r["dir"], "bao_cao.txt"), encoding="utf-8").read()
            self.assertIn("giọng chính MAIN; Nam V_NAM; Nữ ★ Chị Hoa", rep)
            import json
            with open(os.path.join(r["dir"], "placements.json"), encoding="utf-8") as fh:
                side = json.load(fh)
            self.assertEqual([x["speaker"] for x in side], [S.NAM, S.NU, None, S.NAM, S.NU])
            self.assertTrue(os.path.isfile(r["mix"]), "file ghép cả bài có tồn tại")
            self.assertTrue(prog[-1][0] == 100)
        finally:
            jobs.render_groups = real
            shutil.rmtree(d, ignore_errors=True)


class CloneProxy(unittest.TestCase):
    """CloneVoices (khong Tk): doc danh sach giong ★ tu thu muc du lieu, giai thich khi chua cai VieNeu, doc tung cau bang dong co gia."""
    def setUp(self):
        from ninhdon import cloneproxy as CP
        self.CP = CP
        self.d = tempfile.mkdtemp()
        os.makedirs(os.path.join(self.d, "ref"))
        import json, wave
        for name in ("ninh_don_ref.wav", "chi_hoa.wav"):
            with wave.open(os.path.join(self.d, "ref", name), "wb") as w:
                w.setnchannels(1); w.setsampwidth(2); w.setframerate(24000); w.writeframes(b"\x00\x00" * 24000 * 3)
        json.dump({"Chị Hoa": "chi_hoa.wav", "Mất file": "khong_co.wav"}, open(os.path.join(self.d, "voices.json"), "w", encoding="utf-8"), ensure_ascii=False)
        json.dump({"engine": "Nano", "int8": True}, open(os.path.join(self.d, "settings.json"), "w"))

    def tearDown(self):
        shutil.rmtree(self.d, ignore_errors=True)

    def test_names_and_check(self):
        cv = self.CP.CloneVoices(self.d)
        self.assertEqual(sorted(cv.names()), ["Chị Hoa", "Ninh Đôn"], "giọng mất file mẫu không hiện")
        self.assertEqual(cv.model_flags(), (True, True))
        self.assertIn("không thấy file mẫu".lower(), cv.check(["Mất file"]).lower())
        self.assertIn("Cài đặt", cv.check(["Chị Hoa"]), "chưa có môi trường VieNeu → hướng dẫn cài")

    def test_synth_many_with_fake_engine(self):
        class Eng:
            alive = True
            def __init__(self): self.calls = []
            def speak(self, text, kind, val, vpath, out):
                self.calls.append((text, kind, val, os.path.basename(vpath)))
                open(out, "wb").write(b"x")
                return 24000
        eng = Eng()
        cv = self.CP.CloneVoices(self.d, engine=eng)
        self.assertEqual(cv.check(["Chị Hoa"]), "")
        dec_calls = []

        def decode(path, trim, af, cancel):
            dec_calls.append((trim, af)); return tone(500, 0.5)
        prog = []
        res, errs = cv.synth_many(["Xin chào các bạn.", "!!!", "Tạm biệt nhé. Hẹn gặp lại bạn vào ngày mai."], "Chị Hoa", lambda: False, decode, progress=lambda d, n: prog.append((d, n)), af="atempo=1.1")
        self.assertEqual(sorted(res), [0, 2]); self.assertEqual(list(errs), [1], "câu không có chữ đọc được bị báo lỗi, các câu khác vẫn đọc")
        self.assertTrue(all(c[1] == "custom" and c[2] == "Chị Hoa" and c[3] == "chi_hoa.wav" for c in eng.calls))
        self.assertEqual(eng.calls[0][0], "Xin chào các bạn.")
        self.assertTrue(all(af == "atempo=1.1" and trim for trim, af in dec_calls)); self.assertEqual(prog[-1], (3, 3))
        with self.assertRaises(self.CP.CloneError):
            cv.synth_many(["x"], "Mất file", lambda: False, decode)


if __name__ == "__main__":
    unittest.main(verbosity=2)
