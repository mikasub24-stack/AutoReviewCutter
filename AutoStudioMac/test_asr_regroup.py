# -*- coding: utf-8 -*-
"""Lay sub CapCut / Jianying: may chu cat dong 15-16 ky tu (cho tieng Trung) -> tieng Anh / Viet bi bam vun; gop lai thanh cau."""
import os, sys, unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from subvoice import cuefix as CF


def rows(*spec):
    return [dict(start=a, end=b, text=t, n=1, conf=1.0) for a, b, t in spec]


class Regroup(unittest.TestCase):
    def test_merges_contiguous_fragments_up_to_limit(self):
        r = rows((0.1, 1.0, "in today's"), (1.0, 1.7, "video my parents"), (1.7, 2.4, "are going to try"), (2.4, 3.0, "foods they have"), (3.0, 3.6, "never tried before"))
        out, m = CF.regroup_phrases(r, max_chars=42)
        self.assertEqual(len(out) + m, len(r))
        self.assertTrue(all(len(x["text"]) <= 42 for x in out), out)
        self.assertLess(len(out), len(r))
        self.assertEqual(" ".join(x["text"] for x in out), " ".join(x["text"] for x in r))      # khong mat chu
        self.assertAlmostEqual(out[0]["start"], 0.1)
        self.assertEqual(sum(x["n"] for x in out), len(r))

    def test_keeps_pause_between_sentences(self):
        r = rows((0, 1, "hello everyone"), (2.5, 3.5, "welcome back"))
        out, m = CF.regroup_phrases(r)
        self.assertEqual((len(out), m), (2, 0))

    def test_stops_after_sentence_end(self):
        r = rows((0, 1, "That was great."), (1, 2, "Now the next one"))
        out, m = CF.regroup_phrases(r)
        self.assertEqual(len(out), 2)

    def test_soft_pause_breaks_once_line_is_long_enough(self):
        long_ = "this is a fairly long first part"          # 32 ky tu >= 60% cua 42
        r = rows((0, 2, long_), (2.3, 3, "and more"))        # khe 0.3 >= soft_gap
        self.assertEqual(len(CF.regroup_phrases(r)[0]), 2)
        short = rows((0, 1, "and so"), (1.3, 2, "on"))       # dong ngan thi van gop
        self.assertEqual(len(CF.regroup_phrases(short)[0]), 1)

    def test_max_duration(self):
        r = rows((0, 4, "aaa bbb"), (4, 8, "ccc ddd"))
        self.assertEqual(len(CF.regroup_phrases(r, max_dur=7.0)[0]), 2)
        self.assertEqual(len(CF.regroup_phrases(r, max_dur=9.0)[0]), 1)

    def test_vietnamese(self):
        r = rows((0, .6, "bố mẹ tôi"), (.6, 1.2, "sẽ được"), (1.2, 1.9, "trải nghiệm"))
        out, _ = CF.regroup_phrases(r)
        self.assertEqual([x["text"] for x in out], ["bố mẹ tôi sẽ được trải nghiệm"])

    def test_chinese_untouched(self):
        r = rows((0, 1, "今天我们去吃饭"), (1, 2, "好不好"))
        out, m = CF.regroup_phrases(r)
        self.assertEqual((len(out), m), (2, 0))

    def test_no_overlap_and_input_not_modified(self):
        r = rows((0, 1, "a b"), (1, 2, "c d"), (2.1, 3, "e f"), (5, 6, "g h"))
        snap = [dict(x) for x in r]
        out, _ = CF.regroup_phrases(r)
        self.assertEqual(r, snap)
        for a, b in zip(out, out[1:]):
            self.assertLessEqual(a["end"], b["start"] + 1e-9)

    def test_rescued_flag_and_conf(self):
        a = dict(start=0, end=1, text="x y", n=1, conf=0.9, rescued=True)
        b = dict(start=1, end=2, text="z w", n=1, conf=0.7)
        out, m = CF.regroup_phrases([a, b])
        self.assertEqual(m, 1)
        self.assertNotIn("rescued", out[0])
        self.assertAlmostEqual(out[0]["conf"], 0.7)

    def test_empty(self):
        self.assertEqual(CF.regroup_phrases([]), ([], 0))
        self.assertEqual(CF.regroup_phrases(None), ([], 0))


if __name__ == "__main__":
    unittest.main()


import shutil, subprocess, tempfile
FF = shutil.which("ffmpeg")


class FakeServer:
    """May chu gia: tra ve tung cum 1-3 tu nhu CapCut khi cat 15 ky tu."""
    name = "May chu gia"

    def __init__(self, *a, **k):
        pass

    def transcribe(self, path, progress=lambda p, t: None, timeout=0, **_):
        words = "in today's video my parents are going to try foods they have never tried before here".split()
        out, t, i = [], 300.0, 0
        while i < len(words):
            n = 2 if i % 3 else 3
            out.append(dict(start_ms=t, end_ms=t + 600.0, text=" ".join(words[i:i + n])))
            t += 600.0
            i += n
        return out


@unittest.skipUnless(FF, "can ffmpeg tren PATH")
class EndToEnd(unittest.TestCase):
    def test_srt_is_regrouped(self):
        from subvoice import asr_cloud as A, ffmpeg_dl as fd, srtio
        fd._FOUND["path"] = FF
        d = tempfile.mkdtemp(prefix="rg-")
        try:
            v = os.path.join(d, "v.mp4")
            subprocess.run([FF, "-y", "-loglevel", "error", "-f", "lavfi", "-i", "color=c=black:s=160x90:d=8:r=10", "-f", "lavfi", "-i", "sine=frequency=300:duration=8",
                            "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", v], check=True)
            old = A.make_server
            A.make_server = lambda key, cancel, opts: FakeServer()
            logs = []
            try:
                res = A.transcribe_video(v, opts=dict(server="capcut", fallback=False, gap_check=False, gap_retry=False, deep=False, clean=False), log=logs.append, out_dir=d)
                text = open(res["srt"], encoding="utf-8-sig").read()      # doc ngay: lan chay sau ghi de cung tep
                res2 = A.transcribe_video(v, opts=dict(server="capcut", fallback=False, gap_check=False, gap_retry=False, deep=False, clean=False, regroup=False), log=logs.append, out_dir=d)
            finally:
                A.make_server = old
            self.assertGreater(res2["entries"], res["entries"])          # tat gop: dong vun nhu cu
            self.assertLessEqual(res["entries"], 4)
            self.assertTrue(any("Gộp các dòng" in x for x in logs), logs)
            self.assertIn("in today's video my parents are", text)
        finally:
            shutil.rmtree(d, ignore_errors=True)
