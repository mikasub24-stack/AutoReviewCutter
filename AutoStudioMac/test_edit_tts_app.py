"""App.tts_for_edit (nut «Đọc chữ này» / «Đọc tất cả phụ đề» cua Edit): dung giong dang chon o tab Long tieng, chay nen, tra ket qua ve Edit.
May TTS la gia (khong goi CapCut that). Bo qua neu khong import duoc app (khong co Tk)."""
import os, sys, tempfile, unittest, shutil
from types import SimpleNamespace

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
try:
    import app as APP
    import jobs
    HAVE = True
except Exception:
    HAVE = False


@unittest.skipUnless(HAVE, "can import app (Tk)")
class TtsForEdit(unittest.TestCase):
    def make(self, ready=True):
        launched, queue = [], []
        me = SimpleNamespace(
            voice_ready=lambda: ready,
            common=lambda: dict(voice="Giọng thử", rate=1.1, workers=3, limit=200, trim=True, pitch=0.0, link=False, vfx=(), comma=.15),
            launch=lambda lane, title, fn, *a, **k: launched.append((lane, title, fn, k)) or "job",
            q=SimpleNamespace(put=lambda x: queue.append(x)))
        return me, launched, queue

    def test_runs_in_background_with_the_selected_voice_and_hands_results_back(self):
        me, launched, queue = self.make()
        got, seen = [], {}
        real = jobs.run_edit_tts

        def fake(engine, items, voice, rate, limit, trim, folder, progress, cancel, **kw):
            seen.update(engine=engine, items=items, voice=voice, rate=rate, limit=limit, trim=trim, folder=folder, kw=kw)
            progress(50, "x")
            return [dict(path="a.wav", start=1., slot=2., dur=1.5, text="Xin chào")]
        jobs.run_edit_tts = fake
        try:
            r = APP.App.tts_for_edit(me, [("Xin chào", 1., 2.)], got.append)
            self.assertEqual(r, "job")
            lane, title, fn, k = launched[0]
            self.assertEqual((lane, k.get("need_engine")), ("text", True))
            calls = []
            job = SimpleNamespace(engine="ENG", prog=lambda p, m: calls.append(("prog", p)), cancel=lambda: False,
                                  done=lambda res, msg, color=None: calls.append(("done", len(res), msg)),
                                  call=lambda f: calls.append(("call", f)))
            fn(job)
            self.assertEqual((seen["engine"], seen["voice"], seen["rate"], seen["limit"], seen["trim"]), ("ENG", "Giọng thử", 1.1, 200, True))
            self.assertTrue(seen["folder"].replace("\\\\", "/").endswith("edit_tts"))
            self.assertEqual(calls[0], ("prog", 50))
            self.assertEqual(calls[1][:2], ("done", 1))
            calls[2][1]()                                                     # job.call(...) chay o luong chinh
            self.assertEqual(got[0][0]["path"], "a.wav")
        finally:
            jobs.run_edit_tts = real

    def test_clone_voice_needs_no_capcut_engine_and_is_closed_after(self):
        me, launched, queue = self.make(ready=False)                         # CapCut chua san sang van doc duoc bang giong ★
        closed, seen = [], {}
        class Clone:
            def check(self, names):
                return ""
            def close(self):
                closed.append(1)
        me.clone_voices = lambda: Clone()
        real = jobs.run_edit_tts
        jobs.run_edit_tts = lambda engine, items, voice, rate, *a, **kw: seen.update(engine=engine, kw=kw) or [dict(path="a.wav", start=0., slot=1., dur=1., text="x")]
        try:
            r = APP.App.tts_for_edit(me, [("x", 0., 1.)], lambda res: None, voice="★ Chị Hoa")
            self.assertEqual(r, "job")
            lane, title, fn, k = launched[0]
            self.assertFalse(k["need_engine"])
            fn(SimpleNamespace(prog=lambda *a: None, cancel=lambda: False, done=lambda *a, **k: None, call=lambda f: None))
            self.assertIsNone(seen["engine"])
            self.assertEqual((seen["kw"]["clone_name"], closed), ("Chị Hoa", [1]))
            self.assertEqual(queue, [])                                         # khong bao «API CapCut hoat dong» khi doc bang giong ★
        finally:
            jobs.run_edit_tts = real

    def test_vieneu_preset_voice_reads_offline_without_a_sample_file(self):
        me, launched, queue = self.make(ready=False)
        seen, calls = {}, []
        class Voices:
            def check_env(self, what):
                return ""
            def synth_many(self, texts, name, *a, **kw):
                calls.append((name, kw.get("preset")))
                return []
            def close(self):
                calls.append("close")
        me.clone_voices = lambda: Voices()
        real = jobs.run_edit_tts

        def fake(engine, items, voice, rate, *a, **kw):
            seen.update(engine=engine, name=kw["clone_name"])
            kw["clone"].synth_many(["x"], kw["clone_name"])
            return [dict(path="a.wav", start=0., slot=1., dur=1., text="x")]
        jobs.run_edit_tts = fake
        try:
            label = APP.vieneu_voices.label("Trúc Ly")
            self.assertEqual(APP.App.tts_for_edit(me, [("x", 0., 1.)], lambda res: None, voice=label), "job")
            lane, title, fn, k = launched[0]
            self.assertFalse(k["need_engine"])
            done = []
            fn(SimpleNamespace(prog=lambda *a: None, cancel=lambda: False, done=lambda res, msg, color=None: done.append(msg), call=lambda f: None))
            self.assertEqual((seen["engine"], seen["name"], calls), (None, "Trúc Ly", [("Trúc Ly", True), "close"]))
            self.assertIn("giọng VieNeu Trúc Ly", done[0])
        finally:
            jobs.run_edit_tts = real

    def test_clicking_a_voice_makes_a_sample_once_then_replays_it_from_disk(self):
        import queue as Q, wave, edit_catalog
        inbox = Q.Queue()
        me, launched, _ = self.make(ready=False)
        me.q = SimpleNamespace(put=inbox.put)
        me.PREVIEW_LINES = APP.App.PREVIEW_LINES
        me.EDIT_VOICE_AUTO = APP.App.EDIT_VOICE_AUTO
        me._lang_by_name, me.v_lang = {}, SimpleNamespace(get=lambda: "")
        runs, got = [], []

        def fake(engine, items, voice, rate, limit, trim, folder, progress, cancel, stamp=None, **kw):
            runs.append((voice, items[0][0]))
            with wave.open(os.path.join(folder, stamp + "_001.wav"), "wb") as w:
                w.setnchannels(1); w.setsampwidth(2); w.setframerate(8000); w.writeframes(b"\x00\x00" * 4000)
            return []
        real = jobs.run_edit_tts, APP.eng.Engine, os.environ.get("HOME"), os.environ.get("USERPROFILE")
        home = tempfile.mkdtemp()
        os.environ["HOME"] = os.environ["USERPROFILE"] = home
        jobs.run_edit_tts, APP.eng.Engine = fake, lambda **kw: "ENG"
        try:
            APP.App.voice_preview(me, "CapCut · Cô gái · vi_female_demo", lambda p, why: got.append((p, why)))
            inbox.get(timeout=10)[1]()                                       # viec nen tra ket qua qua hang doi giao dien
            self.assertEqual((len(runs), runs[0][0], got[0][1]), (1, "vi_female_demo", ""))
            self.assertTrue(os.path.isfile(got[0][0]))
            APP.App.voice_preview(me, "CapCut · Cô gái · vi_female_demo", lambda p, why: got.append((p, why)))
            self.assertEqual((len(runs), got[1]), (1, got[0]))               # lan hai: phat tep da co, khong goi may doc
            self.assertEqual(launched, [])                                   # khong chiem thanh tien do
        finally:
            jobs.run_edit_tts, APP.eng.Engine = real[0], real[1]
            for k, v in (("HOME", real[2]), ("USERPROFILE", real[3])):
                if v is None:
                    os.environ.pop(k, None)
                else:
                    os.environ[k] = v
            shutil.rmtree(home, ignore_errors=True)

    def test_missing_clone_file_explains_and_starts_nothing(self):
        me, launched, _ = self.make()
        shown = []
        class Clone:
            def check(self, names):
                return "Không thấy file mẫu của giọng ★ X"
        me.clone_voices = lambda: Clone()
        real = APP.messagebox.showinfo
        APP.messagebox.showinfo = lambda *a, **k: shown.append(a)
        try:
            self.assertIsNone(APP.App.tts_for_edit(me, [("x", 0., 1.)], lambda r: None, voice="★ X"))
        finally:
            APP.messagebox.showinfo = real
        self.assertEqual(launched, [])
        self.assertIn("file mẫu", shown[0][1])

    def test_voice_choices_list_the_stars(self):
        me, _, _ = self.make()
        me.EDIT_VOICE_AUTO = APP.App.EDIT_VOICE_AUTO
        me.clone_voices = lambda: SimpleNamespace(names=lambda: ["Chị Hoa", "Anh Nam"])
        me.edit_voice_catalog = lambda: []
        self.assertEqual(APP.App.tts_voice_choices(me), [APP.App.EDIT_VOICE_AUTO, "★ Chị Hoa", "★ Anh Nam"])
        def boom():
            raise RuntimeError("khong co VieNeu")
        me.clone_voices = boom
        self.assertEqual(APP.App.tts_voice_choices(me), [APP.App.EDIT_VOICE_AUTO])

    def test_voice_catalog_lists_capcut_and_microsoft_voices(self):
        me, _, _ = self.make()
        cat = APP.App.edit_voice_catalog(me)
        cap = [v for v in cat if v.startswith("CapCut · ")]
        ms = [v for v in cat if v.startswith("Microsoft · ")]
        self.assertGreater(len(cap), 100)
        self.assertGreater(len(ms), 200)
        self.assertTrue(cap[0].endswith("vivn_streaming") or "(vi-VN)" in cap[0])       # tieng Viet dung dau
        self.assertTrue(ms[0].endswith("vi-VN-HoaiMyNeural") or ms[0].split(" · ")[-1].startswith("vi-VN"))

    def test_nothing_started_without_text_or_voice(self):
        me, launched, _ = self.make()
        self.assertIsNone(APP.App.tts_for_edit(me, [], lambda r: None))
        me2, launched2, _ = self.make(ready=False)
        self.assertIsNone(APP.App.tts_for_edit(me2, [("a", 0, 1)], lambda r: None))
        self.assertEqual((launched, launched2), ([], []))


if __name__ == "__main__":
    unittest.main()
