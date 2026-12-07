# -*- coding: utf-8 -*-
"""SmartCut 'Bam thu tu video nguon' (cfg keep_order): kieu cat theo nhip loi chi lay canh trong video da gan cho cau (dau x1 ... cuoi xn).
Chay thuan (khong can Tk / mo hinh): video, cua so va vector the hien bang du lieu gia."""
import os, random, sys, unittest, zlib

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from smartcut import story

D = 8


class FakeEmb:
    thr = 0.99                                                   # khong cau nao "khop loi thoai": chi con diem chat luong + thu tu

    def encode(self, texts):
        out = []
        for t in texts:
            r = np.random.RandomState(zlib.crc32(t.encode()))
            v = r.randn(D)
            out.append(v / np.linalg.norm(v))
        return np.array(out)


def make_video(idx, dur, rnd, scene_lens, q_base):
    """Moi canh goc dai scene_lens (giay); cua so bat dau moi 0,5s trong canh, ket thuc o cuoi canh."""
    wins, t = [], 0.0
    while t < dur - 2.0:
        sl = rnd.choice(scene_lens)
        end = min(t + sl, dur)
        s = t
        while end - s >= 2.0 - 1e-9:
            wins.append(dict(start=round(s, 2), end=round(end, 2), q=q_base + rnd.uniform(-0.05, 0.05), c=0.5, m=0.8, tf=0.5, pm=0.0, tier=2, main=0.0, head=0.0,
                             scn=0.0, face=0.0, fa=0.0, sc0=round(t, 2), sc1=round(end, 2)))
            s += 0.5
        t = end + 0.05
    M = np.random.RandomState(idx + 1).randn(len(wins), D)
    M /= np.linalg.norm(M, axis=1, keepdims=True)
    return dict(path="x%d.mp4" % (idx + 1), wins=wins, M=M, dur=dur, has_ppl=False, has_main=False, has_faces=False, stats={})


def make_sents(n, l):
    return [dict(text="cau so %d" % i, t0=round(i * l, 6), t1=round((i + 1) * l, 6), en=False) for i in range(n)]


def run(vids, assign, sents, **kw):
    cfg = dict(rhythm="phrase", pace="slow", phrase_ready=True, gap=15.0, fill=True, floor=3.0, vis_on=False, avoid_head=False, cameo_every=0, **kw)
    return story.select(sents, assign, vids, cfg, FakeEmb())


def even_assign(n, V):
    return [min(V - 1, i * V // n) for i in range(n)]


class KeepOrder(unittest.TestCase):
    def setUp(self):
        self.rnd = random.Random(5)

    def fleet(self, scene_lens, quals, dur=150.0):
        return [make_video(i, dur, self.rnd, scene_lens, quals[i]) for i in range(6)]

    def test_neighbour_videos_that_score_higher_steal_scenes_when_the_switch_is_off(self):
        vids = self.fleet([5.0, 6.0], [0.4, 0.4, 0.4, 0.4, 0.4, 0.4])
        vids[2]["wins"] = [dict(w, q=0.95) for w in vids[2]["wins"]]            # x3 dep hon han cac video con lai
        sents = make_sents(60, 3.6)
        assign = even_assign(60, 6)
        clips, info = run(vids, assign, sents, keep_order=False)
        self.assertEqual(info["missing"], 0)
        self.assertGreater(sum(1 for c in clips if c["v"] != assign[c["si"]]), 0, "du lieu thu phai tai hien duoc loi lon xon")

    def test_switch_on_keeps_every_scene_inside_the_video_assigned_to_its_sentence(self):
        vids = self.fleet([5.0, 6.0], [0.4, 0.4, 0.4, 0.4, 0.4, 0.4])
        vids[2]["wins"] = [dict(w, q=0.95) for w in vids[2]["wins"]]
        sents = make_sents(60, 3.6)
        assign = even_assign(60, 6)
        clips, info = run(vids, assign, sents, keep_order=True)
        self.assertEqual(info["missing"], 0)
        self.assertEqual(info["off_order"], 0)
        self.assertTrue(info["keep_order"])
        self.assertTrue(all(c["v"] == assign[c["si"]] for c in clips))
        vs = [c["v"] for c in sorted(clips, key=lambda c: c["t"])]
        self.assertEqual(vs, sorted(vs), "video phai di tu x1 den x6, khong quay lai")
        self.assertEqual(sorted(set(vs)), list(range(6)))

    def test_clips_still_match_the_slots_and_never_overlap_inside_a_video(self):
        vids = self.fleet([4.0, 5.0, 7.0], [0.5] * 6)
        sents = make_sents(60, 3.6)
        clips, info = run(vids, even_assign(60, 6), sents, keep_order=True)
        self.assertEqual(len(clips), 60)
        for c in clips:
            self.assertAlmostEqual(c["l"], 3.6, places=4)
            self.assertAlmostEqual(c["end"] - c["start"], 3.6, places=4)
        for v in range(6):
            iv = sorted((c["start"], c["end"]) for c in clips if c["v"] == v)
            for a, b in zip(iv, iv[1:]):
                self.assertLessEqual(a[1], b[0] + 1e-6, "2 canh chong len nhau trong cung video")

    def test_when_the_home_video_has_no_scene_long_enough_it_borrows_the_next_door_video(self):
        vids = self.fleet([5.0, 6.0], [0.5] * 6, dur=400.0)                    # video ke ben con rong rai: muon sang x3 / x5, khong can xa hon
        short = make_video(3, 150.0, self.rnd, [2.2, 2.6], 0.5)                  # x4 chi toan canh ngan: nhip cham (3,6s) khong dat noi
        vids[3] = short
        sents = make_sents(60, 3.6)
        assign = even_assign(60, 6)
        clips, info = run(vids, assign, sents, keep_order=True)
        self.assertEqual(info["missing"], 0)
        off = [c for c in clips if c["v"] != assign[c["si"]]]
        self.assertEqual(len(off), len([c for c in clips if assign[c["si"]] == 3]))
        self.assertEqual(info["off_order"], len(off))
        self.assertTrue(all(abs(c["v"] - assign[c["si"]]) == 1 for c in off), "chi muon video ke ben")
        self.assertTrue(all(c.get("forced") == "borrow" for c in off))

    def test_short_home_video_lowers_the_gap_instead_of_leaving_the_order(self):
        vids = self.fleet([5.0, 6.0], [0.5] * 6)
        vids[1] = make_video(1, 160.0, self.rnd, [5.0, 6.0], 0.5)                # x2 ngan: 10 cau x (3,6s + cach 10-12s + le) > 160s => phai ha khoang cach
        sents = make_sents(60, 3.6)
        assign = even_assign(60, 6)
        clips, info = run(vids, assign, sents, keep_order=True)
        self.assertEqual(info["missing"], 0)
        self.assertEqual(info["off_order"], 0)
        self.assertLess(info["gap_used"], 10.0)
        self.assertGreaterEqual(info["gap_used"], story.HARD_FLOOR - 1e-9)

    def test_grid_mode_ignores_the_switch(self):
        vids = self.fleet([5.0, 6.0], [0.5] * 6)
        sents = make_sents(60, 3.6)
        cfg = dict(rhythm="grid", Lmax=4.0, gap=15.0, fill=True, floor=3.0, vis_on=False, avoid_head=False, cameo_every=0, keep_order=True)
        _, info = story.select(sents, even_assign(60, 6), vids, cfg, FakeEmb())
        self.assertFalse(info["keep_order"])

    def test_swap_stays_in_the_home_video_when_the_switch_is_on(self):
        vids = self.fleet([5.0, 6.0], [0.4] * 6, dur=400.0)
        for v in (1, 3):                                                         # video ke ben dep hon: neu khong bam thu tu, doi canh se nhay sang do
            vids[v]["wins"] = [dict(w, q=0.99) for w in vids[v]["wins"]]
        sents = make_sents(60, 3.6)
        assign = even_assign(60, 6)
        clips, _ = run(vids, assign, sents, keep_order=True)
        cfg = dict(rhythm="phrase", Lmax=4.0, gap=15.0, vis_on=False, avoid_head=False, keep_order=True)
        i = next(j for j, c in enumerate(clips) if assign[c["si"]] == 2)
        skip = {(c["v"], round(c["start"], 1)) for c in clips}
        for _ in range(8):
            n = story.alternatives(sents, assign, vids, cfg, FakeEmb(), clips, i, skip, "best")
            self.assertIsNotNone(n)
            self.assertEqual(n["v"], 2)
            skip.add((n["v"], round(n["start"], 1)))
            clips[i] = n


if __name__ == "__main__":
    unittest.main(verbosity=2)
