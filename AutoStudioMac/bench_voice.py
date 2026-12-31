# -*- coding: utf-8 -*-
"""Do toc do doc giong clone bang model THAT tren may CI (chi dung de do, khong nam trong ban phat hanh)."""
import os, sys, time, traceback, tempfile, wave, json, shutil
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from ninhdon import engine as E, fastread as F, cloneproxy as CP

OUT = []


def note(title, msg):
    print("::notice title=%s::%s" % (title, str(msg).replace("%", "%25").replace("\r", "").replace("\n", "%0A")), flush=True)


def fail(title, e):
    print(traceback.format_exc(), flush=True)
    print("::error title=%s::%s" % (title, str(e)[:900].replace("%", "%25").replace("\r", "").replace("\n", "%0A")), flush=True)


def seconds(path):
    with wave.open(path, "rb") as w:
        return w.getnframes() / float(w.getframerate())


def decode(path, trim, af, cancel):
    with wave.open(path, "rb") as w:
        a = np.frombuffer(w.readframes(w.getnframes()), dtype="<i2")
        r = w.getframerate()
    return a[::max(1, r // 24000)].copy()


def main(mode):
    d = tempfile.mkdtemp()
    os.makedirs(os.path.join(d, "ref"))
    py = sys.executable
    texts = [s + " " + str(i) for i in range(2) for s in F.SAMPLES]      # 24 cau
    ref = os.path.join(d, "ref", "a.wav")
    eng = E.Engine(on_stderr=lambda s: print("   [worker]", s, flush=True))
    eng.start(py, os.path.join(d, "engine"))
    t = time.time()
    eng.load(False, False, "dml" if mode == "dml" else "")
    load_s = time.time() - t
    voice = eng.presets[0][0]
    eng.speak("Xin chào, đây là giọng mẫu để thử đọc nhanh. Hôm nay trời nắng đẹp và gió nhẹ, rất hợp để đi dạo ngoài công viên.", "preset", voice, "", ref)
    if mode == "quick":
        eng.speak("Thử lại bằng CPU sau khi trả thư viện.", "custom", "Thu", ref, os.path.join(d, "q.wav"))
        note("Sau khi tra thu vien CPU", "doc duoc, %.1fs am thanh, backend=%s" % (seconds(os.path.join(d, "q.wav")), eng.backend))
        eng.stop()
        return
    if mode == "dml":
        t = time.time()
        for i, s in enumerate(F.SAMPLES[:4]):
            eng.speak(s, "custom", "Thu", ref, os.path.join(d, "m%d.wav" % i))
        note("DirectML (may CI khong co card that)", "backend=%s, nap %.0fs, 4 cau het %.1fs, wav %.1fs" % (eng.backend, load_s, time.time() - t, sum(seconds(os.path.join(d, "m%d.wav" % i)) for i in range(4))))
        eng.stop()
        return
    note("May", "cpu=%s, RAM trong sau khi nap=%.1f GB, nap model %.0fs, backend=%s, so giong=%d" % (os.cpu_count(), F.free_ram_gb(), load_s, eng.backend, len(eng.presets)))
    # cach cu (2.6.46): mot tien trinh, doc lan luot
    eng.speak("Câu đọc nháp.", "custom", "Thu", ref, os.path.join(d, "w.wav"))
    t = time.time()
    audio_s = 0.0
    for i, s in enumerate(texts):
        out = os.path.join(d, "s%d.wav" % i)
        eng.speak(s, "custom", "Thu", ref, out)
        audio_s += seconds(out)
    base = time.time() - t
    note("Cach cu: 1 luong", "24 cau het %.1fs (%.2f cau/giay), am thanh dai %.1fs" % (base, 24 / base, audio_s))
    try:                                                             # doc gop: dung dung ham ma card NVIDIA se goi
        eng.speak_many([(s, os.path.join(d, "g%d.wav" % i)) for i, s in enumerate(texts[:3])], "custom", "Thu", ref)
        note("speak_many voi thu vien that", "ok: " + ", ".join("%.1fs" % seconds(os.path.join(d, "g%d.wav" % i)) for i in range(3)))
    except Exception as e:
        fail("speak_many", e)
    # dung dung duong ma tool chay (CloneVoices.synth_many)
    with open(os.path.join(d, "voices.json"), "w", encoding="utf-8") as f:
        json.dump({"Thu": "a.wav"}, f)
    with open(os.path.join(d, "settings.json"), "w", encoding="utf-8") as f:
        json.dump({"py": py}, f)
    real_plan = F.plan_workers
    note("So luong tool tu chon tren may nay", "plan_workers=%s" % (real_plan(),))
    for n, th in (real_plan(), (4, 1)):
        try:
            shutil.rmtree(os.path.join(d, "tts_cache"), ignore_errors=True)
            F.plan_workers = lambda *a: (n, th)
            cv = CP.CloneVoices(d, engine=eng)
            stamps = []
            t = time.time()
            res, errs = cv.synth_many(texts, "Thu", lambda: False, decode, progress=lambda a, b: stamps.append(time.time() - t), log=lambda s: print("  ", s, flush=True))
            took = time.time() - t
            tail = (stamps[-1] - stamps[11]) if len(stamps) >= 24 else 0.0
            note("%d luong (%d nhan/luong phu)" % (n, th), "24 cau het %.1fs (x%.2f so voi 1 luong); 12 cau cuoi %.1fs (x%.2f); loi=%d; RAM trong %.1f GB"
                 % (took, base / took, tail, (base / 2) / tail if tail else 0, len(errs), F.free_ram_gb()))
        except Exception as e:
            fail("%d luong" % n, e)
    F.plan_workers = real_plan
    eng.stop()


def torch_path():
    """Duong PyTorch ma card NVIDIA se dung (o day chay tren CPU, chi de bat loi thu vien)."""
    from vieneu import Vieneu
    d = tempfile.mkdtemp()
    t = time.time()
    tts = Vieneu(mode="v3turbo", backend="pytorch", device="cpu")
    name = tts.list_preset_voices()[0][1]
    a = tts.infer("Xin chào, đây là giọng mẫu để thử đọc gộp trên card đồ họa.", voice=name)
    ref = os.path.join(d, "a.wav")
    with wave.open(ref, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(tts.sample_rate)
        w.writeframes((np.clip(np.asarray(a), -1, 1) * 32767).astype("<i2").tobytes())
    tts.add_voice("Thu", ref)
    out = tts.infer_batch(F.SAMPLES[:4], voice="Thu", batch_size=4)
    note("PyTorch (duong card NVIDIA, chay thu tren CPU)", "backend=%s ok, do dai: %s, het %.0fs" % (tts.backend, ["%.1f" % (len(x) / tts.sample_rate) for x in out], time.time() - t))


if __name__ == "__main__":
    mode = sys.argv[1]
    try:
        torch_path() if mode == "torch" else main(mode)
    except Exception as e:
        fail(mode, e)
        sys.exit(1)
