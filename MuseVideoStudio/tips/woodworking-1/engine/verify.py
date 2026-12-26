"""Listen back to every narration line with a speech-to-text model and report the ones that differ."""
import difflib
import hashlib
import os
import re
import sys
import wave

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from faster_whisper import WhisperModel

from script import all_lines, extra_lines


def load_wav(path):
    with wave.open(path) as f:
        x = np.frombuffer(f.readframes(f.getnframes()), "<i2").astype(float) / 32768
        return x, f.getframerate()

VO = sys.argv[1]
NUM = {"one": "1", "two": "2", "three": "3", "four": "4", "five": "5", "six": "6", "seven": "7", "eight": "8",
       "nine": "9", "ten": "10", "twelve": "12", "fourteen": "14", "sixteen": "16", "twenty": "20",
       "twentyeight": "28", "thirty": "30", "thirtyfour": "34", "forty": "40", "fortyfive": "45", "fifty": "50",
       "fiftythree": "53", "fiftysix": "56", "sixty": "60", "seventy": "70", "eighty": "80", "hundred": "100"}


def words(s):
    s = s.lower().replace("-", "").replace("'", "")
    return [NUM.get(w, w) for w in re.findall(r"[a-z0-9]+", s)]


model = WhisperModel("small.en", device="cpu", compute_type="int8", cpu_threads=1)
bad = 0
for key, text in (extra_lines() if "extra" in sys.argv[2:] else all_lines() + extra_lines()):
    path = os.path.join(VO, hashlib.sha1(text.encode()).hexdigest()[:12] + ".wav")
    x, sr = load_wav(path)
    y = np.interp(np.arange(0, len(x), sr / 16000), np.arange(len(x)), x).astype(np.float32)
    segs, _ = model.transcribe(y, beam_size=3, language="en", condition_on_previous_text=False)
    heard = " ".join(s.text.strip() for s in segs)
    a, b = words(text), words(heard)
    ratio = difflib.SequenceMatcher(None, a, b).ratio()
    if ratio < 0.999:
        bad += 1
        print("%s %.2f\n   said : %s\n   heard: %s" % (key, ratio, text, heard), flush=True)
print("done", bad, "lines differ")
