"""Dich phu de: doi AI / de mai dich tiep chi dich phan con thieu (bo nho chung giua cac nguon), nap ban dich do, AI tu choi -> chia nho khoanh vung dong bi chan."""
import os, re, sys, tempfile, threading, unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from subvoice import srtio, store, translate as T


def ents(n, texts=None):
    texts = texts or {}
    return [{"n": i, "start": float(i), "end": i + .9, "text": texts.get(i, "你好%d" % i)} for i in range(1, n + 1)]


class Base(unittest.TestCase):
    def setUp(self):
        self.old = store.CACHE
        store.CACHE = tempfile.mkdtemp(prefix="trs")
        self.addCleanup(setattr, store, "CACHE", self.old)


class SharedCache(Base):
    def test_switching_ai_keeps_what_was_translated(self):
        e = ents(10)
        a = T.Cache(e, "gemini", share=True)
        for n in range(1, 9):
            a.put(n, "Xin chào %d" % n)
        a.save()
        b = T.Cache(e, "gpt", share=True)                                    # doi sang ChatGPT
        self.assertEqual([x["n"] for x in T.pending_lines(e, b)], [9, 10])    # chi con 2 dong can dich
        self.assertEqual(b.text(3), "Xin chào 3")
        b.put(9, "Xin chào 9")
        b.save()
        c = T.Cache(e, "gemini", share=True)                                  # quay lai Gemini: thay luon phan GPT vua dich
        self.assertEqual([x["n"] for x in T.pending_lines(e, c)], [10])

    def test_manual_edits_travel_with_the_file(self):
        e = ents(4)
        a = T.Cache(e, "gemini", share=True)
        a.put(2, "Câu sửa tay", edited=True)
        a.save()
        b = T.Cache(e, "claude", share=True)
        self.assertIn(2, b.edited)
        self.assertEqual(b.text(2), "Câu sửa tay")

    def test_old_per_provider_files_are_merged_once_and_clear_really_clears(self):
        e = ents(6)
        old = T.Cache(e, "gemini")                                           # kieu cu: moi nguon mot tep
        for n in (1, 2, 3):
            old.put(n, "Cũ %d" % n)
        old.save()
        self.assertNotEqual(T.Cache(e, "gpt").text(1), "Cũ 1")               # kieu cu van tach rieng
        shared = T.Cache(e, "gpt", share=True)
        self.assertEqual([shared.text(n) for n in (1, 2, 3)], ["Cũ 1", "Cũ 2", "Cũ 3"])
        self.assertTrue(shared.legacy_done)
        shared.clear()                                                       # 'dich lai tu dau' khong duoc song lai tu tep cu
        again = T.Cache(e, "gemini", share=True)
        self.assertEqual(len(T.pending_lines(e, again)), 6)
        self.assertEqual(len(T.pending_lines(e, T.Cache(e, "gemini"))), 6)

    def test_clear_log_style_reset_wipes_every_ai_so_another_ai_starts_from_scratch(self):
        e = ents(5)
        g = T.Cache(e, "gemini", share=True)
        for n in range(1, 5):
            g.put(n, "Xin chào %d" % n)
        g.save()
        gpt = T.Cache(e, "gpt", share=True)
        self.assertEqual(len(T.pending_lines(e, gpt)), 1)                    # doi AI: giu phan da dich
        gpt.clear()                                                          # «Xoa Log» = dich lai tu dau, bang AI nao cung vay
        for lb in ("gpt", "gemini", "claude"):
            self.assertEqual(len(T.pending_lines(e, T.Cache(e, lb, share=True))), 5, lb)

    def test_other_content_is_not_mixed_in(self):
        a = T.Cache(ents(5), "gemini", share=True)
        a.put(1, "Xin chào")
        a.save()
        b = T.Cache(ents(5, {1: "不同"}), "gpt", share=True)
        self.assertEqual(len(T.pending_lines(ents(5, {1: "不同"}), b)), 5)

    def test_unshared_cache_is_unchanged(self):
        e = ents(3)
        a = T.Cache(e, "t1")
        a.put(1, "Xin chào")
        a.save()
        self.assertEqual(len(T.pending_lines(e, T.Cache(e, "t2"))), 3)
        self.assertEqual(len(T.pending_lines(e, T.Cache(e, "t1"))), 2)


class HalfTranslatedFile(Base):
    def test_vietnamese_lines_in_the_opened_file_are_already_done(self):
        e = ents(6, {2: "Anh đi đâu đấy?", 4: "Em về nhà thôi, trời sắp mưa rồi.", 5: "OK"})
        c = T.Cache(e, "gemini", share=True)
        self.assertEqual([x["n"] for x in T.pending_lines(e, c)], [1, 3, 5, 6])     # 'OK' khong co dau Viet -> van dich nhu cu
        self.assertEqual(c.status(2), "ok")
        self.assertEqual(c.text(4), "Em về nhà thôi, trời sắp mưa rồi.")
        self.assertEqual(len(T.segments(e, c, 250)), 3)

    def test_chinese_or_mixed_lines_are_still_sent(self):
        e = ents(3, {2: "你好 Anh", 3: "Tôi 说 vậy"})
        self.assertEqual(len(T.pending_lines(e, T.Cache(e, "x", share=True))), 3)

    def test_merge_partial_takes_vietnamese_lines_only(self):
        src = ents(6)
        c = T.Cache(src, "gemini", share=True)
        half = ents(6, {1: "Chào cả nhà", 2: "你好2", 3: "", 4: "Tôi đi trước nhé", 6: "Lời dịch dở 你"})
        got = T.merge_partial(src, c, half)
        self.assertEqual(got, (2, 4))                                       # nhan dong 1, 4 · bo dong 2 (con Trung), 3 (trong), 5 (chua dich, con chu Trung), 6 (lai chu Trung)
        self.assertEqual([x["n"] for x in T.pending_lines(src, c)], [2, 3, 5, 6])
        self.assertEqual(c.text(4), "Tôi đi trước nhé")

    def test_merge_partial_never_overwrites_manual_edits_or_done_lines(self):
        src = ents(3)
        c = T.Cache(src, "gemini", share=True)
        c.put(1, "Bản sửa tay", edited=True)
        c.put(2, "Đã dịch xong")
        T.merge_partial(src, c, ents(3, {1: "Khác hẳn", 2: "Cũng khác", 3: "Dòng ba mới"}))
        self.assertEqual((c.text(1), c.text(2), c.text(3)), ("Bản sửa tay", "Đã dịch xong", "Dòng ba mới"))

    def test_merge_partial_matches_by_time_when_numbering_differs(self):
        src = ents(4)
        c = T.Cache(src, "gemini", share=True)
        other = [{"n": 1, "start": 3.0, "end": 3.9, "text": "Lời của dòng ba"}]
        self.assertEqual(T.merge_partial(src, c, other), (1, 0))
        self.assertEqual(c.text(3), "Lời của dòng ba")


class RemainingFile(Base):
    def test_half_done_save_also_writes_only_the_remaining_lines_and_it_merges_back(self):
        d = tempfile.mkdtemp(prefix="trr")
        src_path = os.path.join(d, "8h.srt")
        e = ents(8)
        srtio.write_srt([{"start": x["start"], "end": x["end"], "ts": None, "idx": str(x["n"]), "text": x["text"], "keep_lines": True} for x in e], src_path)
        c = T.Cache(e, "gemini", share=True)
        for n in (1, 2, 3, 5, 8):
            c.put(n, "Xin chào %d" % n)
        p, miss = T.save_output(e, c, src_path, "gemini")
        self.assertEqual(miss, 3)
        rp = T.remaining_path(src_path, "gemini")
        self.assertTrue(os.path.isfile(rp) and "còn lại" in rp)
        rest = srtio.load_srt(rp)
        self.assertEqual([x["text"] for x in rest], ["你好4", "你好6", "你好7"])         # chi cac dong chua dich, giu chu goc
        self.assertEqual([x["start"] for x in rest], [4.0, 6.0, 7.0])
        # AI khac dich xong phan con lai -> nap lai: khop theo moc gio, du so thu tu trong tep con lai da khac
        done = [{"n": i + 1, "start": x["start"], "end": x["end"], "text": "Lời dịch %d" % x["n"]} for i, x in enumerate(rest)]
        fresh = T.Cache(e, "claude", share=True)
        self.assertEqual(T.merge_partial(e, fresh, done), (3, 0))
        self.assertEqual([fresh.text(4), fresh.text(6), fresh.text(7)], ["Lời dịch 1", "Lời dịch 2", "Lời dịch 3"])      # so thu tu trong tep con lai (1..3) khac dong goc (4, 6, 7): ghep theo moc gio
        # dich het -> tep 'con lai' bi xoa
        for n in (4, 6, 7):
            c.put(n, "Xong %d" % n)
        T.save_output(e, c, src_path, "gemini")
        self.assertFalse(os.path.exists(rp))


class FakeAI:
    """AI gia: tu choi ca tin nhan nao co chua dong bi chan; con lai tra '[so] 4-chu-dau ||| ban dich'."""
    def __init__(self, blocked, src):
        self.blocked, self.src, self.sent = set(blocked), src, []

    def start(self):
        pass

    def stop(self):
        pass

    def ask_many(self, texts, n_tabs=1, timeout=None, on_done=None, on_partial=None, weight=None):
        i = 0
        while i < len(texts):
            r = self.reply(texts[i])
            if on_done:
                on_done(i, r)
            i += 1

    def reply(self, text):
        body = text.split("[CẦN DỊCH]")[-1]
        nums = [int(m) for m in re.findall(r"(?m)^\[(\d+)\] ", body)]
        self.sent.append(nums)
        if self.blocked & set(nums):
            return "Your request may go against my guidelines. Would you like to try something else?"
        return "```\n" + "\n".join("[%d] %s ||| Xin chào %d" % (n, self.src[n][:4], n) for n in nums) + "\n```"


class RefusalSplitting(Base):
    CFG = {"batch": 250, "tabs": 1, "retries": 2, "send_fmt": "lines", "echo": True, "mode": "web"}

    def go(self, n, blocked):
        e = ents(n)
        cache = T.Cache(e, "gemini", share=True)
        ai = FakeAI(blocked, cache.src)
        logs = []
        res = T.translate(e, "Dich sang tieng Viet.", dict(self.CFG), cache, log=logs.append, backend=ai)
        return e, cache, ai, res, logs

    def test_only_the_blocked_lines_stay_untranslated(self):
        e, cache, ai, res, logs = self.go(40, {17, 18})
        self.assertEqual(res["refused"], [17, 18])
        self.assertEqual(res["left"], [17, 18])
        self.assertEqual(res["done"], 38)
        self.assertTrue(all(cache.is_done(n) for n in range(1, 41) if n not in (17, 18)))
        self.assertTrue(any("TỪ CHỐI" in l for l in logs), logs[-6:])
        self.assertLess(len(ai.sent), 40)                                    # chia doi, khong gui tung dong

    def test_nothing_blocked_is_the_normal_single_request(self):
        e, cache, ai, res, logs = self.go(30, set())
        self.assertEqual((res["done"], res["refused"], len(ai.sent)), (30, [], 1))

    def test_after_switching_ai_only_the_refused_lines_are_sent(self):
        e, cache, ai, res, logs = self.go(40, {5})
        self.assertEqual(res["refused"], [5])
        cache2 = T.Cache(e, "gpt", share=True)                              # doi sang ChatGPT (khong chan)
        ai2 = FakeAI(set(), cache2.src)
        res2 = T.translate(e, "Dich sang tieng Viet.", dict(self.CFG), cache2, log=lambda s: None, backend=ai2)
        self.assertEqual(ai2.sent, [[5]])                                    # chi dung 1 dong, khong dich lai 39 dong da xong
        self.assertEqual((res2["done"], res2["refused"]), (40, []))

    def test_everything_blocked_stops_without_endless_requests(self):
        e, cache, ai, res, logs = self.go(300, set(range(1, 301)))
        self.assertLessEqual(len(ai.sent), T.SPLIT_MAX + 4)
        self.assertEqual(res["done"], 0)
        self.assertTrue(res["refused"])


class CopyAllLeftovers(Base):
    """Nut 'Copy TAT CA cho con sot': cac dong sot nam xa nhau, o nhieu doan, van copy MOT LAN va dan ket qua ve van khop theo so."""
    def setUp(self):
        super().setUp()
        self.e = ents(60)
        self.cache = T.Cache(self.e, "gemini", share=True)
        self.left = {5, 6, 12, 33, 34, 35, 59}
        for n in range(1, 61):
            if n not in self.left:
                self.cache.put(n, "Xin chào %d" % n)
        self.segs = T.segments(self.e, self.cache, 250)

    def test_all_leftovers_in_one_block_keeping_original_numbers(self):
        self.assertEqual(len(self.segs), 4)                                  # 4 doan roi nhau: 5-6, 12, 33-35, 59
        g = T.all_segments(self.segs)
        self.assertEqual(g["todo"], sorted(self.left))
        self.assertEqual((g["lo"], g["hi"], g["runs"]), (5, 59, 4))
        txt = T.segment_text(g, "Dich sang tieng Viet.", "lines", True, True)
        got = [int(m) for m in re.findall(r"(?m)^\[(\d+)\] ", txt.split("[CẦN DỊCH]")[-1] if "[CẦN DỊCH]" in txt else txt.split("---")[-1])]
        self.assertEqual(got, sorted(self.left))
        self.assertIn("ĐÚNG %d dòng" % len(self.left), txt)

    def test_srt_form_keeps_time_codes_and_numbers(self):
        g = T.all_segments(self.segs)
        txt = T.segment_text(g, "", "srt", False)
        self.assertEqual(len(re.findall(r"-->", txt)), len(self.left))
        for n in self.left:
            self.assertIn("\n%d\n" % n, "\n" + txt)

    def test_pasting_the_answer_fills_exactly_those_lines(self):
        from subvoice import matching
        g = T.all_segments(self.segs)
        ai = FakeAI(set(), self.cache.src)
        reply = ai.reply(T.segment_text(g, "Dich.", "lines", True, True))
        got = matching.read_reply(reply, self.e, final=True)
        self.assertEqual(sorted(got), sorted(self.left))
        self.assertTrue(all(T.good(self.e[n - 1]["text"], got[n]) for n in got))
        for n, t in got.items():
            self.cache.put(n, t)
        self.assertEqual(T.segments(self.e, self.cache, 250), [])
        self.assertIsNone(T.all_segments([]))


if __name__ == "__main__":
    unittest.main(verbosity=2)
