"""Re-take lines the speech check flagged, keeping each file's exact length so the picture timing holds."""
import difflib
import hashlib
import os
import subprocess
import sys
import wave

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import torch
from chatterbox.tts import ChatterboxTTS
from faster_whisper import WhisperModel

from script import all_lines, extra_lines

VO = sys.argv[1]
KEYS = sys.argv[2:]
lines = dict(all_lines() + extra_lines())


def path_for(text):
    return os.path.join(VO, hashlib.sha1(text.encode()).hexdigest()[:12] + ".wav")


def words(s):
    import re
    nums = {"two": "2", "twelve": "12", "step": "step", "five": "5"}
    return [nums.get(w, w) for w in re.findall(r"[a-z0-9]+", s.lower().replace("-", " ").replace("'", ""))]


torch.set_num_threads(2)
tts = ChatterboxTTS.from_pretrained(device="cpu")
asr = WhisperModel("small.en", device="cpu", compute_type="int8", cpu_threads=1)


def heard_text(x, sr):
    y = np.interp(np.arange(0, len(x), sr / 16000), np.arange(len(x)), x).astype(np.float32)
    segs, _ = asr.transcribe(y, beam_size=5, language="en", condition_on_previous_text=False)
    return " ".join(s.text.strip() for s in segs)


for key in KEYS:
    text = lines[key]
    path = path_for(text)
    with wave.open(path) as f:
        n0, sr = f.getnframes(), f.getframerate()
    best = None
    for seed in range(1, 9):
        torch.manual_seed(1000 + seed)
        x = tts.generate(text, exaggeration=0.5, cfg_weight=0.45, temperature=0.65).squeeze(0).numpy()
        # trim silence at both ends
        level = np.abs(x)
        on = np.flatnonzero(level > 0.02 * level.max())
        x = x[max(0, on[0] - int(0.02 * sr)):on[-1] + int(0.05 * sr)]
        if n0 < len(x) <= n0 * 1.12:                      # a touch faster, pitch unchanged
            r = len(x) / n0 * 1.002
            y = subprocess.run(["ffmpeg", "-loglevel", "error", "-f", "f32le", "-ar", str(sr), "-ac", "1", "-i", "-",
                                "-af", "atempo=%.4f" % r, "-f", "f32le", "-"], input=x.astype("<f4").tobytes(),
                               capture_output=True, check=True).stdout
            x = np.frombuffer(y, "<f4")[:n0].copy()
        said = heard_text(x, sr)
        ratio = difflib.SequenceMatcher(None, words(text), words(said)).ratio()
        fits = len(x) <= n0
        print(key, "seed", seed, "ratio %.2f" % ratio, "len %.2f of %.2f" % (len(x) / sr, n0 / sr), "|", said, flush=True)
        score = (ratio, fits, -abs(len(x) - n0))
        if fits and (best is None or score > best[0]):
            best = (score, x)
        if fits and ratio > 0.999:
            break
    if best is None:
        print(key, "kept the first take: no new take fits")
        continue
    with wave.open(path) as f:
        old = np.frombuffer(f.readframes(n0), "<i2").astype(float) / 32768
    old_ratio = difflib.SequenceMatcher(None, words(text), words(heard_text(old, sr))).ratio()
    if best[0][0] <= old_ratio:
        print(key, "kept the first take (%.2f vs %.2f)" % (old_ratio, best[0][0]))
        continue
    x = np.zeros(n0, np.float32)
    x[:len(best[1])] = best[1]
    with wave.open(path + ".tmp", "wb") as f:
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(sr)
        f.writeframes((np.clip(x, -1, 1) * 32767).astype("<i2").tobytes())
    os.replace(path + ".tmp", path)
    print(key, "replaced with ratio %.2f" % best[0][0], flush=True)
print("done")
