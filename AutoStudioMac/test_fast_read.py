# -*- coding: utf-8 -*-
"""Doc nhanh giong ★: nhieu luong CPU, doc gop tren card, loi card quay ve CPU, luu doan da doc.
Chay tien trinh dong co THAT voi thu vien 'vieneu' GIA (khong can model, khong can card)."""
import glob, json, os, shutil, sys, tempfile, threading, time, unittest, wave
from unittest import mock

import numpy as np

from ninhdon import cloneproxy as CP, engine as E, fastread as F

FAKE = r'''
import os, time
import numpy as np


def note(s):                       # moi tien trinh mot tep: Windows ghi chung mot tep cung luc co the mat dong
    with open("%s.%d" % (os.environ["FAKE_LOG"], os.getpid()), "a", encoding="utf-8") as f:
        f.write(s + "\n")


class _T:
    sample_rate = 48000

    def __init__(self, kw):
        self.backend = "onnx" if kw.get("backend") == "onnx" else os.environ.get("FAKE_BACKEND", "onnx")

    def list_preset_voices(self):
        return [("Giong A", "a")]

    def add_voice(self, name, path):
        pass

    def _sound(self, text):
        if self.backend == "pytorch" and os.environ.get("FAKE_CARD_BROKEN"):
            raise RuntimeError("card hong")
        time.sleep(float(os.environ.get("FAKE_SLEEP", "0")))
        return np.full(24000 + 100 * len(text), 0.3, np.float32)        # dai theo chu: de biet dung cau nao ra tieng nao

    def infer(self, text, voice=None, ref_audio=None):
        a = self._sound(text)
        note("infer %d %s" % (os.getpid(), text))
        return a

    def infer_batch(self, texts, voice=None, ref_audio=None, batch_size=None):
        if len(texts) > int(os.environ.get("FAKE_CARD_ROOM", "999")):
            raise RuntimeError("CUDA out of memory")
        out = [self._sound(t) for t in texts]
        note("batch %d %d" % (os.getpid(), len(texts)))
        return out


def Vieneu(**kw):
    note("load %d %s" % (os.getpid(), ",".join("%s=%s" % kv for kv in sorted(kw.items()))))
    return _T(kw)
'''


def decode(path, trim, af, cancel):
    with wave.open(path, "rb") as w:
        return np.frombuffer(w.readframes(w.getnframes()), dtype="<i2").copy()


class FastRead(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        lib = os.path.join(self.d, "lib", "vieneu")
        os.makedirs(lib)
        with open(os.path.join(lib, "__init__.py"), "w", encoding="utf-8") as f:
            f.write(FAKE)
        self.log = os.path.join(self.d, "calls.txt")
        self.env = mock.patch.dict(os.environ, {"PYTHONPATH": os.path.dirname(lib), "FAKE_LOG": self.log, "PYTHONDONTWRITEBYTECODE": "1"})
        self.env.start()
        os.makedirs(os.path.join(self.d, "data", "ref"))
        with wave.open(os.path.join(self.d, "data", "ref", "a.wav"), "wb") as w:
            w.setnchannels(1); w.setsampwidth(2); w.setframerate(24000); w.writeframes(b"\x00\x00" * 24000)
        self.put("voices.json", {"Phim": "a.wav"})
        self.settings()
        self.readers = []

    def tearDown(self):
        for r in self.readers:
            r.close()
        self.env.stop()
        shutil.rmtree(self.d, ignore_errors=True)

    def put(self, name, obj):
        with open(os.path.join(self.d, "data", name), "w", encoding="utf-8") as f:
            json.dump(obj, f, ensure_ascii=False)

    def settings(self, **kw):
        self.put("settings.json", dict({"py": sys.executable}, **kw))

    def reader(self):
        r = CP.CloneVoices(os.path.join(self.d, "data"))
        self.readers.append(r)
        return r

    def calls(self, kind):
        out = []
        for path in sorted(glob.glob(self.log + ".*"), key=os.path.getmtime):
            with open(path, encoding="utf-8") as f:
                out += [ln.split(" ", 2) for ln in f.read().splitlines() if ln.startswith(kind + " ")]
        return out

    def read(self, texts, cancel=lambda: False, workers=(1, 0), logs=None, reader=None):
        prog = []
        with mock.patch.object(F, "plan_workers", lambda *a: workers):
            res, errs = (reader or self.reader()).synth_many(texts, "Phim", cancel, decode, progress=lambda d, n: prog.append((d, n)),
                                                             log=(logs.append if logs is not None else (lambda s: None)))
        return res, errs, prog

    TEXTS = ["Đây là câu số %d của bài." % i for i in range(30)]

    def test_workers_read_together_and_keep_order(self):
        os.environ["FAKE_SLEEP"] = "0.4"
        res, errs, prog = self.read(self.TEXTS, workers=(3, 2))
        self.assertEqual(errs, {})
        self.assertEqual(sorted(res), list(range(30)))
        self.assertEqual(prog[-1], (30, 30))
        self.assertEqual([p[0] for p in prog], list(range(1, 31)))
        readers = {c[1] for c in self.calls("infer")}
        self.assertEqual(len(readers), 3, "ca 3 tien trinh deu doc")
        self.assertEqual(len(self.calls("infer")), 30, "moi doan doc dung 1 lan")
        self.assertEqual(sum("threads=2" in c[2] and "backend=onnx" in c[2] for c in self.calls("load")), 2, "2 luong phu chay CPU, moi luong 2 nhan")

    def test_stop_then_run_again_keeps_what_was_read(self):
        os.environ["FAKE_SLEEP"] = "0.02"
        stop = lambda: len(self.calls("infer")) >= 10
        with self.assertRaises(E.EngineError):
            self.read(self.TEXTS, cancel=stop)
        first = len(self.calls("infer"))
        self.assertTrue(10 <= first < 30, first)
        logs = []
        res, errs, prog = self.read(self.TEXTS, logs=logs)
        self.assertEqual((len(res), errs), (30, {}))
        self.assertLessEqual(len(self.calls("infer")), 31, "khong doc lai cac doan da xong")
        self.assertTrue(any("Dùng lại" in s for s in logs))
        loads = len(self.calls("load"))
        res, errs, prog = self.read(self.TEXTS)
        self.assertEqual((len(res), prog[-1]), (30, (30, 30)))
        self.assertEqual(len(self.calls("load")), loads, "moi thu da luu: khong can nap model")

    def test_few_lines_are_read_fresh_each_time(self):
        self.read(self.TEXTS[:3]); self.read(self.TEXTS[:3])
        self.assertEqual(len(self.calls("infer")), 6)
        self.assertFalse(os.path.exists(os.path.join(self.d, "data", "tts_cache")))

    def test_nvidia_card_reads_in_batches(self):
        os.environ["FAKE_BACKEND"] = "pytorch"
        self.settings(gpu="cuda")
        texts = ["Câu %d%s." % (i, " dài" * (i % 7)) for i in range(70)]
        reader, logs = self.reader(), []
        res, errs, prog = self.read(texts, workers=(3, 2), logs=logs, reader=reader)
        self.assertEqual((len(res), errs, prog[-1]), (70, {}, (70, 70)))
        self.assertEqual([p[0] for p in prog], sorted({p[0] for p in prog}))      # chi tang, moi dot bao 1 lan
        self.assertEqual([c[2] for c in self.calls("batch")], ["32", "32", "6"])
        self.assertEqual(len(self.calls("load")), 1, "doc bang card thi khong mo them luong CPU")
        spoken = {k: (len(res[k]), len(texts[k])) for k in res}          # xep theo do dai khi doc, ket qua van dung cau
        self.assertEqual(len({n - 100 * t for n, t in spoken.values()}), 1, spoken)
        self.assertTrue(reader.where.startswith("card NVIDIA"), reader.where)
        self.assertTrue(any("mô hình đọc" in s for s in logs), logs)

    def test_card_short_of_memory_reads_smaller_batches(self):
        os.environ["FAKE_BACKEND"] = "pytorch"
        os.environ["FAKE_CARD_ROOM"] = "8"
        self.settings(gpu="cuda")
        logs = []
        res, errs, prog = self.read(self.TEXTS, logs=logs)
        self.assertEqual((len(res), errs, prog[-1]), (30, {}, (30, 30)))
        self.assertEqual([c[2] for c in self.calls("batch")], ["8", "8", "8", "6"])
        self.assertFalse(self.calls("infer"), "van doc gop tren card")
        self.assertTrue(any("giảm còn 8" in s for s in logs), logs)

    def test_card_batches_are_decoded_side_by_side(self):
        os.environ["FAKE_BACKEND"] = "pytorch"
        self.settings(gpu="cuda")
        lock, busy = threading.Lock(), {"now": 0, "most": 0}

        def slow(path, trim, af, cancel):
            with lock:
                busy["now"] += 1
                busy["most"] = max(busy["most"], busy["now"])
            time.sleep(0.05)
            with lock:
                busy["now"] -= 1
            return decode(path, trim, af, cancel)
        res, errs = self.reader().synth_many(self.TEXTS, "Phim", lambda: False, slow)
        self.assertEqual((len(res), errs), (30, {}))
        self.assertGreater(busy["most"], 1)

    def test_card_that_did_not_load_is_said_out_loud(self):
        self.settings(gpu="cuda")                       # thu vien tu quay ve CPU (backend onnx)
        reader, logs = self.reader(), []
        res, errs, prog = self.read(self.TEXTS[:3], logs=logs, reader=reader)
        self.assertEqual((len(res), errs), (3, {}))
        self.assertEqual(reader.where, "CPU, card không nạp được")
        self.assertTrue(any("Không nạp được card" in s for s in logs), logs)

    def test_dubbing_counts_every_line_once_for_a_cloned_voice(self):
        import jobs

        class Reader:
            where = "card NVIDIA"

            def check(self, names):
                return ""

            def synth_many(self, texts, name, cancel, decode, progress=None, **kw):
                for i in range(len(texts)):
                    progress(i + 1, len(texts))
                return {i: np.zeros(100, np.int16) for i in range(len(texts))}, {}
        seen = []
        cues = [{"text": "câu %d" % i} for i in range(10)]
        res, errs = jobs.render_cues(None, cues, "clone:Phim", 1.0, 250, True, lambda: False,
                                     progress=lambda d, n, phase: seen.append((d, n)), o={"clone": Reader()})
        self.assertEqual((len(res), seen[0], seen[-1]), (10, (1, 10), (10, 10)))

    def test_broken_card_goes_back_to_cpu(self):
        os.environ["FAKE_BACKEND"] = "pytorch"
        os.environ["FAKE_CARD_BROKEN"] = "1"
        self.settings(gpu="cuda")
        logs = []
        res, errs, prog = self.read(self.TEXTS, logs=logs)
        self.assertEqual((len(res), errs, prog[-1]), (30, {}, (30, 30)))
        self.assertTrue(any("CPU" in s for s in logs), logs)

    def test_dead_extra_worker_gives_its_line_back(self):
        main = object()
        dead = mock.MagicMock()

        def one(engine, part):
            if engine is dead:
                raise E.EngineError("chet")
            time.sleep(0.01)
            return part * 2
        out, logs = {}, []
        F.read(main, range(20), one, lambda: False, out, helpers=[dead], start=lambda x: None, log=logs.append)
        self.assertEqual(out, {i: i * 2 for i in range(20)})

    def test_pick_card_and_workers(self):
        self.assertEqual(F.pick_card(["Intel(R) UHD Graphics", "NVIDIA GeForce RTX 3060"]), ("cuda", "NVIDIA GeForce RTX 3060"))
        self.assertEqual(F.pick_card(["AMD Radeon RX 6600"])[0], "dml")
        self.assertEqual(F.pick_card(["Intel(R) Iris(R) Xe Graphics"])[0], "dml")
        self.assertEqual(F.pick_card(["Microsoft Basic Display Adapter"]), ("", ""))
        self.assertEqual(F.plan_workers(12, 16), (4, 1))
        self.assertEqual(F.plan_workers(16, 16), (6, 1))
        self.assertEqual(F.plan_workers(4, 16), (3, 1))
        self.assertEqual(F.plan_workers(2, 16), (1, 0))
        self.assertEqual(F.plan_workers(16, 2.5), (1, 0))

    def test_card_is_kept_only_when_it_is_faster(self):
        os.environ["FAKE_SLEEP"] = "0.05"
        os.environ["FAKE_BACKEND"] = "pytorch"
        cpu, card, n = F.benchmark(sys.executable, os.path.join(self.d, "engine"), False, False, "cuda", lambda: False)
        self.assertGreater(cpu, 0)
        self.assertIsNotNone(card)
        os.environ["FAKE_BACKEND"] = "onnx"
        cpu, card, n = F.benchmark(sys.executable, os.path.join(self.d, "engine"), False, False, "cuda", lambda: False)
        self.assertIsNone(card, "thu vien khong chay duoc tren card thi khong tinh la card")


class RealCopy(unittest.TestCase):
    """Model trong cache la lien ket tuong trung: tien trinh giong phai doc duoc bang ban tep that."""
    def test_symlinked_model_is_copied_as_real_files(self):
        d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, d, True)
        os.makedirs(os.path.join(d, "blobs")); os.makedirs(os.path.join(d, "snap"))
        for name in ("m.onnx", "m.data"):
            with open(os.path.join(d, "blobs", name + ".blob"), "wb") as f:
                f.write(name.encode())
            try:
                os.symlink(os.path.join(d, "blobs", name + ".blob"), os.path.join(d, "snap", name))
            except OSError:
                self.skipTest("may nay khong tao duoc lien ket tuong trung")
        ns = {"__file__": os.path.join(d, "engine", "worker.py"), "__name__": "w"}
        src = E.WORKER_SRC
        exec(src[src.index("def real_copy"):src.index("def patch_sessions")], dict(ns, os=os), ns)
        got = ns["real_copy"](os.path.join(d, "snap", "m.onnx"))
        for path in (got, os.path.join(os.path.dirname(got), "m.data")):
            self.assertTrue(os.path.isfile(path) and not os.path.islink(path), path)
        with open(got, "rb") as f:
            self.assertEqual(f.read(), b"m.onnx")


class SetupCard(unittest.TestCase):
    """Cai thu vien cho card: khong chay pip that."""
    def run_setup(self, kind, checks, rc=lambda args: 0):
        cmds = []
        it = iter(checks)

        def stream(cmd, log, cancel=None):
            cmds.append(" ".join(cmd[3:]))
            return rc(cmd)
        with mock.patch.object(E, "_stream", stream), mock.patch.object(F, "_check", lambda py, code: next(it)), mock.patch.object(E, "pip_progress", lambda py, log: ["--progress-bar", "raw"]):
            F.setup_card("python", kind, lambda s: None)
        return cmds

    def test_nvidia_already_ready_installs_nothing(self):
        self.assertEqual(self.run_setup("cuda", [True, True]), [])

    def test_nvidia_installs_cuda_torch(self):
        cmds = self.run_setup("cuda", [False, True])
        self.assertIn("uninstall -y torch torchaudio", cmds[0])
        self.assertIn("cu128", cmds[1])
        self.assertIn("install --progress-bar raw", cmds[1])                      # pip in tiến độ từng dòng
        self.assertIn("transformers", cmds[2])

    def test_nvidia_torch_already_there_is_not_downloaded_again(self):
        cmds = self.run_setup("cuda", [True, False, True])
        self.assertEqual(cmds, ["install --progress-bar raw transformers==4.57.6 safetensors"])

    def test_amd_failure_puts_the_cpu_library_back(self):
        with self.assertRaises(E.EngineError):
            self.run_setup("dml", [False], rc=lambda cmd: 1 if "onnxruntime-directml" in cmd and "install" in cmd and "uninstall" not in cmd else 0)
        cmds = []
        with mock.patch.object(E, "_stream", lambda cmd, log, cancel=None: cmds.append(cmd[3:]) or 1), mock.patch.object(F, "_check", lambda py, code: False), mock.patch.object(E, "pip_progress", lambda py, log: []):
            with self.assertRaises(E.EngineError):
                F.setup_card("python", "dml", lambda s: None)
        self.assertEqual(cmds[-1], ["install", "--force-reinstall", "--no-deps", "onnxruntime"])


if __name__ == "__main__":
    unittest.main()
