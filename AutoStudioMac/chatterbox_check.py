"""Kiem tra THAT giong Chatterbox (chay tren may chu build co mang): tai mo hinh, doc mot cau, nhan dang lai bang Whisper va so tung chu."""
import os
import re
import sys
import tempfile
import time
import wave

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import chatterbox_tts as C

TEXT = "Hello everyone. Today we are going to make a simple kitchen tool from an old plastic bottle."


def words(text):
    return re.findall(r"[a-z]+", text.lower())


def save(path, samples):
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(C.SR)
        w.writeframes((np.clip(samples, -1, 1) * 32767).astype("<i2").tobytes())


def heard(model, path):
    segments, _info = model.transcribe(path, language="en")
    return " ".join(s.text for s in segments)


def score(model, samples, path, label):
    save(path, samples)
    got = heard(model, path)
    want = words(TEXT)
    hit = sum(1 for w in want if w in words(got)) / len(want)
    print("%s: %.1f s audio, rms %.3f, words recognised %d%%: %s" % (label, len(samples) / C.SR, float(np.sqrt(np.mean(samples ** 2))), round(hit * 100), got))
    return hit


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")          # cua so lenh Windows mac dinh khong in duoc chu Viet
    folder = os.path.join(tempfile.gettempdir(), "chatterbox-check")
    started = time.time()
    last = [-10]

    def note(percent, text):
        if percent >= last[0] + 10:
            last[0] = percent
            print(text, flush=True)

    C.download(folder=folder, note=note)
    total = sum(os.path.getsize(os.path.join(root, name)) for root, _d, names in os.walk(folder) for name in names)
    print("downloaded %.0f MB in %.0f s" % (total / 1e6, time.time() - started))
    started = time.time()
    engine = C.Turbo(folder)
    print("loaded in %.1f s" % (time.time() - started))
    for name, session in zip(C.PARTS, (engine.encoder, engine.embed, engine.model, engine.decoder)):
        print(name, "in:", [(i.name, i.shape, i.type) for i in session.get_inputs()][:6], "out:", [o.name for o in session.get_outputs()][:4])
    with wave.open(os.path.join(folder, "default_voice.wav"), "rb") as w:
        print("default voice", w.getframerate(), "Hz", w.getnchannels(), "ch", w.getnframes() / w.getframerate(), "s")

    import audio
    reference = audio.decode(os.path.join(folder, "default_voice.wav"), False).astype(np.float32) / 32768.0
    voice = engine.voice(reference)
    started = time.time()
    first = engine.speak(TEXT, voice)
    spent = time.time() - started
    print("synthesis %.1f s for %.1f s of audio" % (spent, len(first) / C.SR))

    from faster_whisper import WhisperModel
    listener = WhisperModel("tiny.en", device="cpu", compute_type="int8")
    out = os.path.join(folder, "out.wav")
    hit = score(listener, first, out, "default voice")
    # giong bat chuoc: lay 4 giay dau cua cau vua doc lam mau (ngan hon REF_MIN -> duoc lap lai)
    clone = engine.voice(first[: C.SR * 4])
    hit2 = score(listener, engine.speak(TEXT, clone), out, "cloned from a 4 s sample")
    if min(hit, hit2) < 0.7:
        raise SystemExit("Chatterbox doc sai: chi nhan lai duoc %d%% / %d%% so chu" % (round(hit * 100), round(hit2 * 100)))
    print("OK")


if __name__ == "__main__":
    main()
