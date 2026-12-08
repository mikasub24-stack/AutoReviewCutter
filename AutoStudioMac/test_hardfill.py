# -*- coding: utf-8 -*-
"""«Bu cau thieu tu sub cung» (subvoice/hardfill): chi OCR cho tren hinh co chu ma SRT chua co cau tuong ung; SRT goc giu nguyen; chu khac chi danh dau.
Phan quyet dinh (Lines / classify) kiem thu thang; phan quet that dung video gia (khoi sang) + OCR gia dem so khoi de ra chu (khong can OCR that / font tieng Trung)."""
import hashlib, os, shutil, subprocess, sys, tempfile, unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from subvoice import hardfill as F, hardsub as H, srtio
from subvoice.store import Fatal

FF = shutil.which("ffmpeg")


def E(a, b, t):
    return dict(start=a, end=b, text=t)


class Decisions(unittest.TestCase):
    def test_match_is_containment_not_symmetry(self):
        self.assertEqual(F.match("今天我们聊聊", "今天我们聊聊剪辑"), 1.0)
        self.assertGreaterEqual(F.match("今天我们聊聊", "你好 今天我们聊聊剪辑"), 0.99)
        self.assertLess(F.match("完全不同的话", "今天我们聊聊剪辑"), 0.3)
        self.assertEqual(F.match("好", "你好吗"), 1.0)                       # chu mot ky tu: co / khong
        self.assertEqual(F.match("坏", "你好吗"), 0.0)
        self.assertEqual((F.match("", "abc"), F.match("abc", "")), (0.0, 0.0))

    def test_skip_only_when_a_line_covers_nearly_all_and_is_the_same_span(self):
        L = F.Lines([E(10, 12, "a")])
        self.assertTrue(L.skip(10.1, 11.9))                                  # nam gon trong cau
        self.assertTrue(L.skip(9.9, 12.1))                                   # le vai khung o mep
        self.assertFalse(L.skip(11.8, 13.0))                                 # vi du cua nguoi dung: chong 0.2 s thi KHONG duoc bo
        self.assertFalse(L.skip(8.0, 10.2))
        self.assertFalse(L.skip(20, 21))                                     # khong co cau nao
        self.assertFalse(L.skip(10, 15))                                     # chu keo dai qua cau SRT

    def test_change_in_the_middle_of_a_long_srt_line_is_still_checked(self):
        L = F.Lines([E(10, 18, "cau rat dai")])
        self.assertFalse(L.skip(10, 14))                                     # moi nua cau: doan chi chiem 50% cau SRT dai -> van OCR de doi chieu
        self.assertFalse(L.skip(14, 18))
        self.assertTrue(L.skip(10, 18))                                      # doan chiem tron ca cau -> bo

    def test_gaps_are_the_parts_srt_does_not_cover(self):
        L = F.Lines([E(10, 12, "a"), E(14, 15, "b")])
        self.assertEqual(L.gaps(11.8, 13.0), [(12, 13.0)])
        self.assertEqual(L.gaps(11, 16), [(12, 14), (15, 16)])
        self.assertEqual(L.gaps(10.2, 11.5), [])
        self.assertEqual(L.gaps(20, 21), [(20, 21)])

    def test_user_example_changed_sentence_gets_filled_after_the_srt_line(self):
        L = F.Lines([E(10, 12, "charlie three")])
        fills, review = F.classify([(11.8, 13.0, "delta four", 0.95)], L)
        self.assertEqual([(f["start"], f["end"], f["text"]) for f in fills], [(12, 13.0, "delta four")])       # chen vao khoang SRT con trong, khong de len cau goc
        self.assertEqual(review, [])

    def test_text_already_in_srt_is_not_added_but_a_big_time_gap_is_reported(self):
        L = F.Lines([E(19.9, 21.0, "foxtrot six")])
        fills, review = F.classify([(19.0, 21.0, "foxtrot six", 0.95)], L)
        self.assertEqual(fills, [])
        self.assertEqual([(r["kind"], round(r["start"], 1)) for r in review], [("lệch mốc", 19.0)])
        fills, review = F.classify([(19.8, 21.0, "foxtrot six", 0.95)], L)        # lech nho: im lang
        self.assertEqual((fills, review), ([], []))

    def test_different_text_where_srt_covers_most_is_flagged_never_overwritten(self):
        L = F.Lines([E(10, 14, "da nghe duoc cau nay")])
        fills, review = F.classify([(10.0, 13.5, "chu tren hinh khac han", 0.9)], L)
        self.assertEqual(fills, [])
        self.assertEqual([(r["kind"], r["srt"]) for r in review], [("chữ khác", "da nghe duoc cau nay")])

    def test_one_char_line_is_added_and_tiny_gaps_are_not(self):
        L = F.Lines([E(0, 2, "x")])
        fills, _ = F.classify([(5.0, 5.6, "好", 0.97)], L)
        self.assertEqual([(f["text"], f["start"], f["end"]) for f in fills], [("好", 5.0, 5.6)])
        fills, review = F.classify([(2.0, 2.2, "好", 0.97)], L)                   # < MIN_FILL: khong them
        self.assertEqual(fills, [])
        self.assertEqual(len(review), 1)

    def test_split_fragments_of_one_sentence_become_one_fill(self):
        L = F.Lines([])
        fills, _ = F.classify([(5.0, 5.5, "doan nay", 0.9), (5.5, 6.4, "doan nay", 0.95)], L)
        self.assertEqual([(f["start"], f["end"], f["text"]) for f in fills], [(5.0, 6.4, "doan nay")])

    def test_empty_ocr_results_are_ignored(self):
        self.assertEqual(F.classify([(1, 2, "  ", 0.9)], F.Lines([])), ([], []))


class FakeOcr:
    """Dem so khoi sang trong anh -> chu (khong can OCR that)."""
    TABLE = {1: "alpha one", 2: "bravo two", 3: "charlie three", 4: "delta four", 6: "好", 7: "foxtrot six", 8: "golf eight", 9: "hotel nine", 10: "india ten"}

    def ocr(self, img):
        a = np.asarray(img)
        if a.ndim == 3:
            a = a[..., 0]
        cols = (a >= 200).any(axis=0)
        n = int(np.count_nonzero(cols[1:] & ~cols[:-1])) + int(bool(cols[0]))
        tx = self.TABLE.get(n)
        if not tx:
            return []
        return [dict(text=tx, score=0.97, box=(0, 0, a.shape[1], a.shape[0]))]


def draw(n, a, b, size=20, gap=14, y=150):
    """Bo loc ffmpeg ve n khoi sang canh giua trong [a, b] giay (khoi nho cho cau mot chu)."""
    total = n * size + (n - 1) * gap
    x0 = (320 - total) // 2
    return ",".join("drawbox=x=%d:y=%d:w=%d:h=%d:color=white:t=fill:enable='between(t,%s,%s)'" % (x0 + i * (size + gap), y, size, size, a, b) for i in range(n))


@unittest.skipUnless(FF, "can ffmpeg tren PATH")
class ScanBase(unittest.TestCase):
    """Video 24 giay 320x180: 6 cau 'chu cung' (khoi sang) o vung duoi."""

    @classmethod
    def setUpClass(cls):
        from subvoice import ffmpeg_dl as fd
        fd._FOUND["path"] = FF
        cls.d = tempfile.mkdtemp(prefix="hardfill-")
        cls.vid = os.path.join(cls.d, "clip.mp4")
        vf = ",".join([draw(8, 0.2, 1.2, size=12, gap=8), draw(1, 2.0, 4.0), draw(9, 4.4, 5.4, size=12, gap=8), draw(2, 6.0, 8.0), draw(10, 8.4, 9.4, size=12, gap=8), draw(3, 10.0, 11.8),
                       draw(4, 11.8, 13.0), draw(6, 16.0, 17.0, size=4, gap=10), draw(7, 19.0, 21.0, size=14, gap=10)])
        subprocess.run([FF, "-y", "-loglevel", "error", "-f", "lavfi", "-i", "color=c=0x282828:s=320x180:d=24:r=10", "-vf", vf, "-c:v", "libx264", "-pix_fmt", "yuv420p", cls.vid], check=True)
        cls.srt = os.path.join(cls.d, "clip.srt")
        with open(cls.srt, "w", encoding="utf-8-sig", newline="") as f:             # dong moc viet kieu «dau cham» (khac cach tool ghi): phai duoc giu NGUYEN o ban moi
            f.write("1\r\n00:00:02.000 --> 00:00:04.000\r\nalpha one\r\n\r\n2\r\n00:00:10.000 --> 00:00:12.000\r\ncharlie three\r\n\r\n"
                    "3\r\n00:00:14,000 --> 00:00:15,000\r\nchi co tieng\r\n\r\n4\r\n00:00:19,900 --> 00:00:21,000\r\nfoxtrot six\r\n")
        cls.srt_hash = hashlib.sha256(open(cls.srt, "rb").read()).hexdigest()

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.d, ignore_errors=True)

    def setUp(self):
        H.set_backend(FakeOcr)
        self.out = tempfile.mkdtemp(dir=self.d)

    def tearDown(self):
        H.set_backend(H.RapidBackend)

    def run_fill(self, **opts):
        logs = []
        res = F.fill_missing(self.vid, self.srt, opts=dict(region=(0.0, 0.68, 1.0, 1.0), fps=10.0, **opts), log=logs.append, out_dir=self.out)
        return res, logs


@unittest.skipUnless(FF, "can ffmpeg tren PATH")
class Scan(ScanBase):
    def test_fills_missing_sentences_and_keeps_the_original_srt(self):
        res, logs = self.run_fill()
        got = {f["text"]: (f["start"], f["end"]) for f in res["fills"]}
        self.assertEqual(sorted(got), sorted(["golf eight", "hotel nine", "india ten", "bravo two", "delta four", "好"]), got)
        for k, (a, b) in {"golf eight": (0.2, 1.2), "hotel nine": (4.4, 5.4), "india ten": (8.4, 9.4), "bravo two": (6.0, 8.0), "delta four": (12.0, 13.0), "好": (16.0, 17.0)}.items():
            self.assertAlmostEqual(got[k][0], a, delta=0.3, msg=k)
            self.assertAlmostEqual(got[k][1], b, delta=0.3, msg=k)
        self.assertEqual(res["filled"], 6)
        self.assertEqual(res["entries"], 4 + 6)
        self.assertEqual(hashlib.sha256(open(self.srt, "rb").read()).hexdigest(), self.srt_hash)         # SRT goc khong bi dong vao
        new = srtio.load_srt(res["srt"])
        self.assertEqual([e["start"] for e in new], sorted(e["start"] for e in new))
        orig = {(e["ts"], e["text"]) for e in srtio.load_srt(self.srt)}
        self.assertTrue(orig <= {(e["ts"], e["text"]) for e in new}, "moi cau goc con nguyen chu + dong moc")      # chu va moc gio goc khong doi
        self.assertEqual([e["n"] for e in new], list(range(1, 11)))
        with open(res["srt"], encoding="utf-8-sig") as f:
            self.assertIn("00:00:10.000 --> 00:00:12.000", f.read())                  # dong moc goc giu nguyen tung ky tu (khong viet lai)
        self.assertTrue(res["srt"].endswith("clip (đã bù).srt"))

    def test_skips_ocr_for_sentences_srt_already_has_and_reports_timing_split(self):
        res, logs = self.run_fill()
        line = res["stats"]
        self.assertIn("bỏ qua OCR 2 đoạn", line, line)                   # «alpha one» va «charlie three» da co trong SRT
        self.assertIn("dò khung hình", line)
        self.assertIn("OCR", line)
        self.assertTrue(any("Thống kê quét" in x for x in logs))

    def test_report_lists_fills_and_review_items(self):
        res, _ = self.run_fill()
        with open(res["report"], encoding="utf-8-sig") as f:
            txt = f.read()
        self.assertIn("ĐÃ BÙ VÀO SRT MỚI (6 câu)", txt)
        self.assertIn("bravo two", txt)
        self.assertIn("CẦN KIỂM TRA", txt)
        self.assertIn("lệch mốc", txt)                                    # «foxtrot six»: hinh co chu tu 19 s, SRT chi tu 19.9 s
        self.assertEqual([r["kind"] for r in res["review_items"]], ["lệch mốc"])
        self.assertTrue(res["report"].endswith("clip - câu bù.txt"))
        self.assertEqual(os.path.basename(os.path.dirname(res["report"])), F.REPORT_DIR)
        self.assertEqual(os.path.dirname(os.path.dirname(res["report"])), os.path.dirname(res["srt"]))
        self.assertEqual([n for n in os.listdir(self.out) if n.endswith(".srt")], ["clip (đã bù).srt"])

    def test_normal_scan_is_unchanged_and_ocrs_everything(self):
        info = H.probe(self.vid) if hasattr(H, "probe") else None
        p = dict(H.DEFAULTS, region=(0.0, 0.68, 1.0, 1.0), fps=10.0)
        st = {}
        segs = H.scan_all(self.vid, info, p, stats=st, skip_noise=False)
        self.assertEqual(st["skip_cov"], 0)
        self.assertGreaterEqual(len([s for s in segs if s.text]), 5)
        self.assertGreater(st["loop_sec"], 0)                                 # bo do thoi gian co ca o quet thuong

    def test_relaxed_gate_keeps_a_one_glyph_line_that_normal_noise_filtering_drops(self):
        info = H.probe(self.vid)
        lines = F.Lines(srtio.load_srt(self.srt))
        base = dict(H.DEFAULTS, region=(0.0, 0.68, 1.0, 1.0), fps=10.0, decide=lambda seg: not lines.skip(seg.t0, max(seg.t1, seg.t0 + 0.1)))

        def texts(**extra):
            segs = H.scan_all(self.vid, info, dict(base, **extra), stats={}, skip_noise=False)
            return {s.text for s in segs if s.text}
        self.assertNotIn("好", texts(), "quet thuong: cau mot chu bi bo vi qua it diem so voi cac cau dai (nguong 15%)")
        self.assertIn("好", texts(gate=False, minfrac=F.FILL_MINFRAC, iou_prev=F.FILL_IOU_PREV, iou_ref=F.FILL_IOU_REF))

    def test_missing_or_empty_srt_is_a_clear_error(self):
        with self.assertRaises(Fatal):
            F.fill_missing(self.vid, os.path.join(self.d, "khong-co.srt"), opts={}, out_dir=self.out)
        empty = os.path.join(self.d, "empty.srt")
        with open(empty, "w", encoding="utf-8") as f:
            f.write("")
        with self.assertRaises(Fatal):
            F.fill_missing(self.vid, empty, opts={}, out_dir=self.out)

    def test_stop_cancels_the_scan(self):
        from subvoice.store import Cancelled
        with self.assertRaises(Cancelled):
            F.fill_missing(self.vid, self.srt, opts=dict(region=(0.0, 0.68, 1.0, 1.0)), cancel=lambda: True, out_dir=self.out)



REPORT = """BÁO CÁO LẤY SUB BẰNG GIỌNG NÓI — x.mp4
============================================================

Nghe lại lượt 1 (khuếch đại mạnh): 41 cửa sổ, thêm 14 câu, còn 52 đoạn nghi sót.

1) ĐOẠN CÓ TIẾNG MÀ KHÔNG CÓ CHỮ (3 đoạn)
   Có thể là giọng quá nhỏ/lẫn nhạc.
   00:00:06.20 → 00:00:07.00  (0.8 giây)
   01:04:42.56 → 01:04:44.16  (1.6 giây)
   00:00:12.20 → 00:00:12.80  (0.6 giây)

2) MỤC KHÁC
   00:00:01.00 → 00:00:02.00  (khong phai doan nghi sot)

Ghi chú: nhận dạng giọng nói không thể bảo đảm 100%.
"""


class Windows(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp(prefix="hardfill-win-")

    def tearDown(self):
        shutil.rmtree(self.d, ignore_errors=True)

    def rpt(self, text=REPORT):
        p = os.path.join(self.d, "v" + F.REPORT_SUFFIX)
        with open(p, "w", encoding="utf-8-sig", newline="") as f:
            f.write(text)
        return p

    def test_parses_only_the_no_text_section(self):
        got = F.suspect_windows(self.rpt())
        self.assertEqual([(round(a, 2), round(b, 2)) for a, b in got], [(6.2, 7.0), (3882.56, 3884.16), (12.2, 12.8)])

    def test_missing_report_is_none_and_empty_section_is_empty_list(self):
        self.assertIsNone(F.suspect_windows(os.path.join(self.d, "khong-co.txt")))
        self.assertEqual(F.suspect_windows(self.rpt("1) ĐOẠN CÓ TIẾNG MÀ KHÔNG CÓ CHỮ (0 đoạn)\n\nGhi chú: x\n")), [])

    def test_windows_are_padded_merged_and_clamped(self):
        w = F.scan_windows([(6.2, 7.0), (12.2, 12.8), (99.0, 100.0)], [], 100.0, pad=0.5, join=2.0, min_gap=0)
        self.assertEqual([(round(a, 2), round(b, 2)) for a, b in w], [(5.7, 7.5), (11.7, 13.3), (98.5, 100.0)])
        w = F.scan_windows([(6.0, 7.0), (8.0, 9.0)], [], 100.0, pad=0.5, join=2.0, min_gap=0)          # 7.5 .. 7.5: sat nhau -> gop
        self.assertEqual([(round(a, 2), round(b, 2)) for a, b in w], [(5.5, 9.5)])
        self.assertEqual(F.scan_windows([], [], 100.0, min_gap=0), [])

    def test_big_srt_gaps_are_included_but_small_ones_are_not(self):
        ents = [E(0, 10, "a"), E(11, 20, "b"), E(30, 40, "c")]            # trong: 20-30 (10 s), 40-100 (60 s); 10-11 chi 1 s
        w = F.scan_windows([], ents, 100.0, pad=1.0, join=0.5, min_gap=3.0)
        self.assertEqual([(round(a, 1), round(b, 1)) for a, b in w], [(19.0, 31.0), (39.0, 100.0)])


@unittest.skipUnless(FF, "can ffmpeg tren PATH")
class ScanWindows(ScanBase):
    """Cung video / SRT voi Scan: bao cao chi nghi sot o 6.2-7.0 va 12.2-12.8 -> chi quet quanh hai cho do."""

    def write_report(self, text):
        p = os.path.splitext(self.srt)[0] + F.REPORT_SUFFIX
        with open(p, "w", encoding="utf-8-sig", newline="") as f:
            f.write(text)
        self.addCleanup(lambda: os.path.exists(p) and os.remove(p))

    def test_only_the_suspect_windows_are_scanned_and_filled(self):
        self.write_report(REPORT.replace("01:04:42.56 → 01:04:44.16  (1.6 giây)\n   ", ""))
        res, logs = self.run_fill(fill_win=True, win_pad=0.5, win_gap=0)
        self.assertEqual(sorted(f["text"] for f in res["fills"]), ["bravo two", "delta four"], res["fills"])
        self.assertEqual([(round(a, 1), round(b, 1)) for a, b in res["windows"]], [(5.7, 7.5), (11.7, 13.3)])
        self.assertAlmostEqual(res["scanned_sec"], 3.4, places=1)                         # ~3,4 giay tren video 24 giay
        self.assertTrue(any("Chỉ quét quanh" in x for x in logs))
        got = {f["text"]: (f["start"], f["end"]) for f in res["fills"]}
        self.assertAlmostEqual(got["bravo two"][0], 6.0, delta=0.3)
        self.assertAlmostEqual(got["delta four"][0], 12.0, delta=0.3)
        self.assertEqual(hashlib.sha256(open(self.srt, "rb").read()).hexdigest(), self.srt_hash)

    def test_big_srt_gaps_are_scanned_even_without_report_entries(self):
        self.write_report("1) ĐOẠN CÓ TIẾNG MÀ KHÔNG CÓ CHỮ (0 đoạn)\n\nGhi chú: x\n")
        res, _ = self.run_fill(fill_win=True, win_pad=0.2, win_gap=3.0)               # khoang trong SRT: 4-10, 15-19.9, 21-24
        texts = {f["text"] for f in res["fills"]}
        self.assertTrue({"hotel nine", "bravo two", "india ten", "好"} <= texts, texts)
        self.assertNotIn("golf eight", texts)                                         # 0.2-1.2 nam trong khoang trong < 3 s: khong quet

    def test_without_the_report_it_falls_back_to_the_full_scan(self):
        res, logs = self.run_fill(fill_win=True)
        self.assertIsNone(res["windows"])
        self.assertEqual(res["filled"], 6)
        self.assertTrue(any("quét cả video" in x for x in logs))

    def test_switch_off_means_full_scan_even_with_a_report(self):
        self.write_report(REPORT)
        res, _ = self.run_fill()
        self.assertIsNone(res["windows"])
        self.assertEqual(res["filled"], 6)


@unittest.skipUnless(FF, "can ffmpeg tren PATH")
class CheckGaps(ScanBase):
    """Phan loai cac doan «co tieng ma chua co chu»: hinh khong co chu = tieng dong (bo qua) | co chu ma SRT thieu = bu | chu da co trong SRT | chu khac = van bao."""
    REGION = (0.0, 0.68, 1.0, 1.0)

    def check(self, gaps, srt=None, **extra):
        logs = []
        res = F.check_gaps(self.vid, srt or self.srt, gaps, dict(region=self.REGION, region_given=True, fps=10.0, **extra), log=logs.append, out_dir=self.out)
        return res, logs

    def test_classifies_each_gap_by_what_is_printed_on_screen(self):
        # video: 'bravo two' 6-8 (SRT khong co) | khong co chu 22-24 | 'alpha one' 2-4 (SRT da co) | 'delta four' 12-13 (SRT khong co)
        res, logs = self.check([(6.3, 7.5), (22.0, 23.8), (2.2, 3.8), (12.1, 12.9)])
        self.assertEqual(res["effects"], [(22.0, 23.8)])
        self.assertEqual(sorted(res["filled"]), [(6.3, 7.5), (12.1, 12.9)])
        self.assertEqual(res["covered"], [(2.2, 3.8)])
        self.assertEqual(res["remaining"], [])
        self.assertIn("1 đoạn hình KHÔNG có chữ", res["notes"][0])
        self.assertTrue(res["res"]["srt"].endswith("(đã bù).srt"))
        self.assertEqual(hashlib.sha256(open(self.srt, "rb").read()).hexdigest(), self.srt_hash)

    def test_only_the_gap_windows_are_scanned(self):
        res, logs = self.check([(6.3, 7.5)], win_pad=0.5)
        self.assertLess(res["res"]["scanned_sec"], 4.0)                       # ~2,2 giay tren video 24 giay
        self.assertTrue(any("cửa sổ quanh các đoạn có tiếng" in x for x in logs))

    def test_nothing_to_add_creates_no_new_files(self):
        before = set(os.listdir(self.out))
        res, _ = self.check([(22.0, 23.8)])
        self.assertEqual(res["res"]["srt"], "")
        self.assertEqual(set(os.listdir(self.out)), before)
        self.assertEqual(res["effects"], [(22.0, 23.8)])

    def test_different_text_on_screen_stays_reported(self):
        srt2 = os.path.join(self.d, "other.srt")
        with open(srt2, "w", encoding="utf-8-sig", newline="") as f:
            f.write("1\r\n00:00:10,000 --> 00:00:11,200\r\nmot cau hoan toan khac\r\n")        # hinh: 'charlie three' 10-11.8 -> SRT phu 67% nhung chu khac
        res, _ = self.check([(11.3, 11.8)], srt=srt2)
        self.assertEqual(res["remaining"], [(11.3, 11.8)])
        self.assertEqual(res["effects"], [])

    def test_no_gaps_is_a_no_op(self):
        res, _ = self.check([])
        self.assertEqual((res["effects"], res["filled"], res["remaining"], res["res"]), ([], [], [], None))


if __name__ == "__main__":
    unittest.main()
