# -*- coding: utf-8 -*-
"""Lay sub bang giong noi + quet OCR cac cho nghi sot: hinh khong co chu = tieng dong (bo qua), hinh co chu ma SRT thieu = bu; doan ngan duoi 1 giay khong bao thieu.
Video gia: tieng 'noi' la cac doan tone 1 kHz; chu tren hinh la cac khoi sang (FakeOcr dem khoi)."""
import hashlib, os, shutil, subprocess, sys, tempfile, unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from subvoice import asr_cloud as A, ffmpeg_dl as fd, hardsub as H, srtio
from test_hardfill import FakeOcr, draw

FF = shutil.which("ffmpeg")


class FakeServer:
    name = "May chu gia"

    def __init__(self, *a, **k):
        pass

    def transcribe(self, path, progress=lambda p, t: None, timeout=0, **_):
        return [dict(start_ms=300.0, end_ms=1500.0, text="alpha one")]            # chi co mot cau o dau video


@unittest.skipUnless(FF, "can ffmpeg tren PATH")
class OcrCheck(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        fd._FOUND["path"] = FF
        cls.d = tempfile.mkdtemp(prefix="ocrcheck-")
        cls.vid = os.path.join(cls.d, "v.mp4")
        # tieng: tone o 0.3-1.5 (da co cau), 3-5 (hinh co chu 'bravo two'), 6-6.6 (ngan, hinh khong chu), 8-10.5 (hinh khong chu = tieng dong)
        expr = "0.5*sin(2*PI*1000*t)*(between(t,0.3,1.5)+between(t,3,5)+between(t,6,6.6)+between(t,8,10.5))+0.0005*sin(2*PI*50*t)"
        vf = ",".join([draw(1, 0.3, 1.5), draw(2, 3.0, 5.0)])
        subprocess.run([FF, "-y", "-loglevel", "error", "-f", "lavfi", "-i", "color=c=0x282828:s=320x180:d=12:r=10", "-f", "lavfi", "-i", "aevalsrc='%s':s=16000:d=12" % expr,
                        "-vf", vf, "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", cls.vid], check=True)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.d, ignore_errors=True)

    def setUp(self):
        H.set_backend(FakeOcr)
        self._make = A.make_server
        A.make_server = lambda key, cancel, opts: FakeServer()
        self.out = tempfile.mkdtemp(dir=self.d)

    def tearDown(self):
        A.make_server = self._make
        H.set_backend(H.RapidBackend)

    def run_tv(self, **extra):
        logs = []
        o = dict(server="capcut", fallback=False, gap_retry=False, deep=False, clean=False, regroup=False, gap_check=True, ocr_region=(0.0, 0.68, 1.0, 1.0), ocr_region_given=True)
        o.update(extra)
        res = A.transcribe_video(self.vid, opts=o, log=logs.append, out_dir=self.out)
        return res, logs, open(res["report"], encoding="utf-8-sig").read()

    def test_without_ocr_the_gaps_are_reported_but_short_ones_are_dropped(self):
        res, logs, rep = self.run_tv()
        spans = [(round(a), round(b)) for a, b in res["gaps_left"]]
        self.assertEqual(spans, [(3, 5), (8, 10)], (spans, logs))                       # 6-6,6 (0,6 giay) bi bo: tieng dong ngan khong bao thieu
        self.assertTrue(any("Bỏ 1 đoạn" in x for x in logs), logs)
        self.assertEqual(res["filled_srt"], "")

    def test_with_ocr_sound_effects_are_dropped_and_missing_text_is_filled(self):
        res, logs, rep = self.run_tv(ocr_check=True)
        self.assertEqual(res["gaps_left"], [], (res["gaps_left"], logs))              # 3-5: bu duoc; 8-10: hinh khong co chu -> tieng dong
        self.assertTrue(res["complete"])
        self.assertTrue(res["filled_srt"].endswith("(đã bù).srt"), res["filled_srt"])
        filled = srtio.load_srt(res["filled_srt"])
        self.assertIn("bravo two", [e["text"] for e in filled])
        folder = os.path.dirname(res["srt"])
        self.assertEqual(sorted(n for n in os.listdir(folder) if n.endswith(".srt")),
                         sorted(os.path.basename(p) for p in (res["srt"], res["filled_srt"])))
        self.assertEqual(os.path.dirname(os.path.dirname(res["report"])), folder)
        self.assertFalse(any(n.endswith(".txt") for n in os.listdir(folder)))
        self.assertEqual([e["text"] for e in srtio.load_srt(res["srt"])], ["alpha one"])      # SRT giong noi khong bi sua
        self.assertIn("KHÔNG có chữ", rep)
        self.assertIn("(0 đoạn)", rep)                                                  # muc 1 trong bao cao: khong con doan nghi sot
        self.assertIn("Đã lấy đủ sub", res["summary"])

    def test_ocr_failure_never_loses_the_voice_srt(self):
        class Boom:
            def ocr(self, img):
                raise RuntimeError("OCR hong")
        H.set_backend(Boom)
        res, logs, rep = self.run_tv(ocr_check=True)
        self.assertTrue(os.path.isfile(res["srt"]))
        self.assertEqual(len(srtio.load_srt(res["srt"])), 1)
        self.assertEqual([(round(a), round(b)) for a, b in res["gaps_left"]], [(3, 5), (8, 10)], "OCR hong: KHONG duoc coi la tieng dong")
        self.assertIn("OCR báo lỗi", rep)

    def test_no_printed_text_found_means_nothing_is_dropped_as_sound_effect(self):
        class Null:
            def ocr(self, img):
                return []
        H.set_backend(Null)
        res, logs, rep = self.run_tv(ocr_check=True, ocr_region=None, ocr_region_given=False)          # tu do vung: khong thay chu nao
        self.assertEqual([(round(a), round(b)) for a, b in res["gaps_left"]], [(3, 5), (8, 10)], logs)
        self.assertIn("không phân biệt được tiếng động", rep)


if __name__ == "__main__":
    unittest.main()
