# -*- coding: utf-8 -*-
"""Giong «Nữ Bắc Ấm»: nhan dung file mau, luu dung mau, tien trinh giong goi dung cach doc rieng.

Dung mau gia (tieng sin) va thu vien vieneu gia: khong can mo hinh, khong dua giong that vao kho."""
import array
import hashlib
import json
import math
import os
import shutil
import sys
import tempfile
import unittest
import wave

from ninhdon import clonevoice as CV
from ninhdon import engine as E
from ninhdon import voicepack as VP
from ninhdon.cloneproxy import CloneVoices

FAKE_VIENEU = '''import json, os
import numpy as np


def note(**kw):
    with open(os.environ["FAKE_LOG"], "a", encoding="utf-8") as fh:
        fh.write(json.dumps(kw, ensure_ascii=False, default=lambda o: o.tolist()) + "\\n")


class Vieneu:
    sample_rate = 48000
    backend = os.environ.get("FAKE_BACKEND", "onnx")

    def __init__(self, **kw):
        pass

    def list_preset_voices(self):
        return []

    def add_voice(self, name, path):
        note(call="add_voice", name=name)

    def infer(self, text, **kw):
        note(call="infer", text=text, **kw)
        tone = (0.3 * np.sin(2 * np.pi * 220 * np.arange(48000) / 48000)).astype(np.float32)
        return np.concatenate([np.zeros(14400, np.float32), tone, np.zeros(19200, np.float32)])      # 0,3 s lang dau, 0,4 s lang cuoi

    def infer_batch(self, texts, batch_size=1, **kw):
        note(call="infer_batch", n=len(texts), **kw)
        tone = (0.3 * np.sin(2 * np.pi * 220 * np.arange(48000) / 48000)).astype(np.float32)
        return [np.concatenate([np.zeros(14400, np.float32), tone, np.zeros(19200, np.float32)]) for _ in texts]
'''


def tone(path, rate, frames, hz):
    data = array.array("h", [int(6000 * math.sin(2 * math.pi * hz * i / rate)) for i in range(frames)]).tobytes()
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(data)
    return data


def pcm(path):
    with wave.open(path, "rb") as w:
        return w.getframerate(), w.readframes(w.getnframes())


def digest(data):
    return hashlib.sha256(data).hexdigest()


class HnVoice(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp(prefix="hn_")
        self.addCleanup(shutil.rmtree, self.d, True)
        self.new, self.old = os.path.join(self.d, "new.wav"), os.path.join(self.d, "old.wav")
        new_data = tone(self.new, 48000, 291840, 230)
        old_data = tone(self.old, 24000, 240000, 210)
        cut = b"".join(old_data[round(a * 24000) * 2:round(b * 24000) * 2] for a, b in [(2.20, 3.77), (4.06, 7.09), (7.33, 9.89)])
        real_tm = E.WORKER_SRC.split("(48000, 295680): (\"")[1][:64]
        keep = (CV.HN_NEW, CV.HN_SOURCE, CV.HN_REF, CV.TM_REF, E.WORKER_SRC)
        self.addCleanup(lambda: [setattr(m, n, v) for m, n, v in zip((CV, CV, CV, CV, E), ("HN_NEW", "HN_SOURCE", "HN_REF", "TM_REF", "WORKER_SRC"), keep)])
        src = E.WORKER_SRC
        for real, fake in ((CV.HN_NEW, digest(new_data)), (CV.HN_REF, digest(cut)), (real_tm, digest(new_data + CV.TM_PAD))):     # ban sao de thu: thay ma kiem bang ma cua mau gia
            self.assertIn(real, src)                                                     # ma trong tien trinh giong phai trung ma khi them giong
            src = src.replace(real, fake)
        E.WORKER_SRC = src
        self.assertEqual(CV.TM_REF, real_tm)
        CV.HN_NEW, CV.HN_SOURCE, CV.HN_REF, CV.TM_REF = digest(new_data), digest(old_data), digest(cut), digest(new_data + CV.TM_PAD)
        self.voices, self.ref = {}, os.path.join(self.d, "ref")

    def add(self, src, name=CV.HN_NAME):
        nm, sec = CV.add(self.voices, self.ref, src, name, ffmpeg="khong-duoc-goi")
        return os.path.join(self.ref, self.voices[nm]), sec

    def test_new_sample_is_kept_as_is(self):
        path, sec = self.add(self.new)
        self.assertAlmostEqual(sec, 6.08, places=3)
        self.assertEqual(pcm(path), pcm(self.new))
        tm = CV.TM_NAME                                                   # them giong thu hai: thuyet minh phim
        self.assertEqual(sorted(self.voices), sorted([CV.HN_NAME, tm]))
        self.assertEqual(pcm(os.path.join(self.ref, self.voices[tm])), (48000, pcm(self.new)[1] + CV.TM_PAD))
        CV.remove(self.voices, self.ref, tm)
        self.assertTrue(os.path.isfile(path))

    def test_old_sample_is_cut(self):
        path, sec = self.add(self.old)
        self.assertAlmostEqual(sec, 7.16, places=3)
        self.assertEqual(pcm(path)[0], 24000)

    def test_other_file_cannot_take_the_name(self):
        other = os.path.join(self.d, "other.wav")
        tone(other, 24000, 24000 * 4, 150)
        with self.assertRaises(ValueError):
            CV.add(self.voices, self.ref, other, CV.HN_NAME)

    def test_worker_reads_with_the_voice_settings(self):
        new_ref, _ = self.add(self.new)
        old_ref, _ = self.add(self.old, "cũ")
        fake = os.path.join(self.d, "fake")
        os.makedirs(fake)
        with open(os.path.join(fake, "vieneu.py"), "w", encoding="utf-8") as fh:
            fh.write(FAKE_VIENEU)
        log = os.path.join(self.d, "log.jsonl")
        eng = E.Engine()
        self.addCleanup(eng.stop)
        eng.start(sys.executable, os.path.join(self.d, "worker"), env_extra={"PYTHONPATH": fake, "FAKE_LOG": log})
        eng.load(False, False, "cpu")

        def calls():
            with open(log, encoding="utf-8") as fh:
                got = [json.loads(x) for x in fh]
            os.remove(log)
            return got

        out = os.path.join(self.d, "out.wav")
        eng.speak("Xin chào.", "custom", CV.HN_NAME, new_ref, out)
        c, = calls()
        self.assertEqual((c["ref_audio"], c["denoise"], c["temperature"], c["top_k"], c["top_p"]), (new_ref, False, .72, 20, .92))
        rate, plain = pcm(out)
        self.assertEqual(rate, 48000)
        self.assertAlmostEqual(len(plain) / 2 / rate, 1.13, places=2)                    # im lang thua o hai dau da cat
        self.assertAlmostEqual(max(array.array("h", plain)) / 32767, 0.3, places=2)     # mau moi: khong chinh them
        tm = CV.TM_NAME
        eng.speak("Xin chào.", "custom", tm, os.path.join(self.ref, self.voices[tm]), out)
        c, = calls()
        self.assertEqual((c["temperature"], c["top_k"], c["top_p"]), (.8, 25, .95))
        if shutil.which("ffmpeg"):
            self.assertAlmostEqual(len(pcm(out)[1]) / 2 / 48000, 1.13 / 1.1, places=1)     # thuyet minh doc nhanh hon mot chut
        eng.speak("Xin chào.", "custom", "cũ", old_ref, out)
        calls()
        warm = array.array("h", pcm(out)[1])
        self.assertNotEqual(warm.tobytes(), plain)                                     # mau cu: co chinh do am, khong vo tieng
        self.assertLessEqual(max(abs(v) for v in warm) / 32767, 0.87)
        pairs = [("Một.", os.path.join(self.d, "a.wav")), ("Hai.", os.path.join(self.d, "b.wav"))]
        eng.speak_many(pairs, "custom", CV.HN_NAME, new_ref)
        self.assertEqual([c["call"] for c in calls()], ["infer", "infer"])              # doc tung cau, khong gop
        other = os.path.join(self.d, "other.wav")
        tone(other, 24000, 24000 * 4, 150)
        eng.speak("Giọng khác.", "custom", "khác", other, out)
        self.assertEqual([c["call"] for c in calls()], ["add_voice", "infer"])

    def test_card_batch_reads_both_voices_together(self):
        ref, _ = self.add(self.new)
        fake = os.path.join(self.d, "fake")
        os.makedirs(fake)
        with open(os.path.join(fake, "vieneu.py"), "w", encoding="utf-8") as fh:
            fh.write(FAKE_VIENEU)
        log = os.path.join(self.d, "log.jsonl")
        eng = E.Engine()
        self.addCleanup(eng.stop)
        eng.start(sys.executable, os.path.join(self.d, "worker"), env_extra={"PYTHONPATH": fake, "FAKE_LOG": log, "FAKE_BACKEND": "pytorch"})
        eng.load(False, False, "cuda")                                                  # card NVIDIA
        self.assertEqual(eng.backend, "pytorch")
        for name, want in ((CV.HN_NAME, (.72, 20, .92)), (CV.TM_NAME, (.8, 25, .95))):
            path = os.path.join(self.ref, self.voices[name])
            pairs = [("Một.", os.path.join(self.d, "a.wav")), ("Hai.", os.path.join(self.d, "b.wav"))]
            took = eng.speak_many(pairs, "custom", name, path)
            self.assertTrue(took["gen"] >= 0 and took["post"] >= 0, took)               # bao lai thoi gian: mo hinh / xu ly am thanh
            with open(log, encoding="utf-8") as fh:
                got = [json.loads(x) for x in fh]
            os.remove(log)
            self.assertEqual([c["call"] for c in got], ["infer_batch"])                 # ca 2 doan doc gop 1 luot tren card
            c = got[0]
            self.assertEqual((c["n"], c["ref_audio"], c["denoise"], c["temperature"], c["top_k"], c["top_p"]), (2, path, False) + want)
            for _, out in pairs:
                self.assertEqual(pcm(out)[0], 48000)
                self.assertLess(len(pcm(out)[1]) / 2 / 48000, 1.15)                     # van cat im lang nhu doc tung doan


class BuiltInVoices(unittest.TestCase):
    """Hai giọng dựng sẵn từ gói mã hoá (dữ liệu giả: không đưa gì của giọng thật vào kho)."""
    setUp = HnVoice.setUp

    FAKE = {"sr": 48000, "voices": {CV.HN_NAME: {"style": "goc", "emb": [0.25, -0.5], "codes": [[1, 2], [3, 4]]},
                                    CV.TM_NAME: {"style": "tm", "emb": [0.75, 0.5], "codes": [[5, 6], [7, 8]]}}}

    def pack(self):
        app = os.path.join(self.d, "app")
        os.makedirs(app, exist_ok=True)
        path = os.path.join(app, VP.PACK_FILE)
        with open(path, "wb") as fh:
            fh.write(VP.seal(self.FAKE))
        return app, path

    def test_pack_is_unreadable_and_checked(self):
        blob = VP.seal(self.FAKE)
        self.assertNotIn(b"codes", blob)
        self.assertEqual(VP.pack_open(blob), self.FAKE)
        bad = blob[:40] + bytes([blob[40] ^ 1]) + blob[41:]
        for broken in (bad, blob[:30], b""):
            with self.assertRaises(ValueError):
                VP.pack_open(broken)

    def test_pack_goes_to_the_end_of_setup(self):
        _, path = self.pack()
        setup, out = os.path.join(self.d, "setup.exe"), os.path.join(self.d, "private.exe")
        with open(setup, "wb") as fh:
            fh.write(b"MZ" + bytes(5000))
        VP.add_to_setup(setup, path, out)
        with open(out, "rb") as fh:
            data = fh.read()
        self.assertEqual(data[-8:], VP.SETUP_TAIL)
        n = int(data[-18:-8])
        self.assertEqual((data[:5002], data[5002:-18], n), (b"MZ" + bytes(5000), data[-18 - n:-18], os.path.getsize(path)))
        self.assertEqual(VP.pack_open(data[-18 - n:-18]), self.FAKE)

    def test_built_in_voices_are_listed_once(self):
        data = os.path.join(self.d, "data")
        self.ref = os.path.join(data, "ref")
        CV.add(self.voices, self.ref, self.new, CV.HN_NAME)                  # giống người đã thêm giọng clone ở bản 2.6.49
        other = os.path.join(self.d, "other.wav")
        tone(other, 24000, 24000 * 4, 150)
        CV.add(self.voices, self.ref, other, "Giọng khác")
        with open(os.path.join(data, "voices.json"), "w", encoding="utf-8") as fh:
            json.dump(self.voices, fh, ensure_ascii=False)
        app, path = self.pack()

        plain = CloneVoices(data, app_dir=os.path.join(self.d, "khong-co"))     # bản công khai: không có gói, không đổi gì
        self.assertEqual(plain.voice_files()[CV.HN_NAME], self.voices[CV.HN_NAME])
        box = CloneVoices(data, app_dir=app)
        self.assertEqual([n for n in box.names() if n != "Ninh Đôn"], [CV.HN_NAME, CV.TM_NAME, "Giọng khác"])
        self.assertEqual((box.path_of(CV.HN_NAME), box.path_of(CV.TM_NAME)), (path, path))
        self.assertEqual((box.wav_of(CV.HN_NAME), box.wav_names()), ("", ["Giọng khác"]))
        self.assertTrue(os.path.isfile(os.path.join(self.ref, self.voices[CV.HN_NAME])))      # chỉ ẩn, không xoá

    def test_worker_reads_built_in_voices_from_the_pack(self):
        _, path = self.pack()
        fake = os.path.join(self.d, "fake")
        os.makedirs(fake)
        with open(os.path.join(fake, "vieneu.py"), "w", encoding="utf-8") as fh:
            fh.write(FAKE_VIENEU)
        log = os.path.join(self.d, "log.jsonl")
        for backend, device, calls in (("onnx", "cpu", ["infer", "infer"]), ("pytorch", "cuda", ["infer_batch"])):
            eng = E.Engine()
            self.addCleanup(eng.stop)
            eng.start(sys.executable, os.path.join(self.d, "worker"), env_extra={"PYTHONPATH": fake, "FAKE_LOG": log, "FAKE_BACKEND": backend})
            eng.load(False, False, device)
            for name, want in ((CV.HN_NAME, (.72, 20, .92)), (CV.TM_NAME, (.8, 25, .95))):
                pairs = [("Một.", os.path.join(self.d, "a.wav")), ("Hai.", os.path.join(self.d, "b.wav"))]
                eng.speak_many(pairs, "custom", name, path)
                with open(log, encoding="utf-8") as fh:
                    got = [json.loads(x) for x in fh]
                os.remove(log)
                self.assertEqual([c["call"] for c in got], calls)
                v = self.FAKE["voices"][name]
                for c in got:
                    self.assertEqual(c["voice"], {"speaker_emb": v["emb"], "codes": v["codes"]})
                    self.assertNotIn("ref_audio", c)
                    self.assertEqual((c["temperature"], c["top_k"], c["top_p"]), want)
            with self.assertRaises(E.EngineError):
                eng.speak("Xin chào.", "custom", "không có", path, os.path.join(self.d, "c.wav"))
            eng.stop()


if __name__ == "__main__":
    unittest.main()
