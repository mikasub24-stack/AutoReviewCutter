# -*- coding: utf-8 -*-
"""Them giong clone: file mau co tieng on va khoang lang dau thi duoc loc / cat truoc khi luu."""
import array
import math
import os
import random
import shutil
import tempfile
import unittest
import wave

from ninhdon import clonevoice as CV

FF = shutil.which("ffmpeg") or shutil.which("ffmpeg.exe")


def write(path, samples):
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(24000)
        w.writeframes(array.array("h", samples).tobytes())


def read(path):
    with wave.open(path, "rb") as w:
        return array.array("h", w.readframes(w.getnframes()))


def rms(x):
    return math.sqrt(sum(v * v for v in x) / max(1, len(x)))


@unittest.skipUnless(FF, "can ffmpeg")
class Clean(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp(prefix="clone_")
        self.addCleanup(shutil.rmtree, self.d, True)

    def add(self, samples):
        src = os.path.join(self.d, "m.wav")
        write(src, samples)
        voices = {}
        name, sec = CV.add(voices, os.path.join(self.d, "ref"), src, "thử", ffmpeg=FF)
        return read(os.path.join(self.d, "ref", voices[name])), sec

    def test_noise_reduced_and_leading_silence_cut(self):
        rng = random.Random(1)
        noise = lambda: rng.gauss(0, 120)
        quiet = [int(noise() * .3) for _ in range(24000 * 2)]                       # 2 giay gan nhu lang o dau
        talk = []
        for i in range(24000 * 5):                                                  # «noi» tung nhip: 0,6 s co tieng, 0,4 s nghi
            on = (i % 24000) < 14400
            talk.append(int((7000 * math.sin(2 * math.pi * 220 * i / 24000) if on else 0) + noise()))
        out, sec = self.add(quiet + talk)
        self.assertLess(sec, 5.6)                                                   # khoang lang dau da bo
        self.assertGreater(sec, 4.0)
        gap = out[int(24000 * 3.75):int(24000 * 3.9)]                               # quang nghi giua hai nhip
        self.assertLess(rms(gap), 80)                                               # tieng xi giam (goc ~120)
        self.assertGreater(rms(out[int(24000 * 2.1):int(24000 * 2.4)]), 3500)       # giong van du to

    def test_near_silent_file_is_kept_as_is(self):
        out, sec = self.add([256] * (24000 * 3))
        self.assertAlmostEqual(3.0, sec, places=1)


if __name__ == "__main__":
    unittest.main()
