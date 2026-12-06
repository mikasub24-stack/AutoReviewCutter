# -*- coding: utf-8 -*-
"""SmartCut: moi canh 2–4 giay, KHONG canh nao toi 5 giay (doan lien tuc dai de bi quet ban quyen) — ca cat theo nhip loi lan kieu deu cu.
Chay thuan (khong can Tk / mo hinh nhung)."""
import ast, os, random, sys, unittest
from pathlib import Path
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from smartcut import story


def speech(rnd, phrases, silences=False):
    words, t = [], 0.4
    for ph in range(phrases):
        for k in range(rnd.randint(3, 9)):
            d = rnd.uniform(0.12, 0.35)
            words.append(dict(w=rnd.choice(["tu", "tu,", "tu."]), s=t, e=t + d))
            t += d + (rnd.uniform(0.25, 0.6) if k % 5 == 4 else rnd.uniform(0.0, 0.06))
        if silences and ph % 7 == 3:
            t += rnd.uniform(3, 9)
    return words, t + rnd.uniform(0.0, 2.0)


def lengths(cuts):
    return [cuts[i + 1] - cuts[i] for i in range(len(cuts) - 1)]


class Constants(unittest.TestCase):
    def test_hard_limits(self):
        self.assertEqual((story.SCENE_MIN, story.SCENE_MAX), (2.0, 4.0))

    def test_every_pace_lives_inside_2_to_4_seconds_with_the_agreed_targets(self):
        self.assertEqual(story.PACES, {"fast": (2.0, 2.3, 4.0), "mid": (2.0, 2.9, 4.0), "slow": (2.0, 3.6, 4.0)})
        for lo, tg, hi in story.PACES.values():
            self.assertTrue(story.SCENE_MIN <= lo < tg < hi <= story.SCENE_MAX)


class PhraseCuts(unittest.TestCase):
    def test_random_speech_never_makes_a_scene_outside_the_pace_range(self):
        rnd = random.Random(7)
        n = 0
        for trial in range(250):
            words, total = speech(rnd, rnd.randint(1, 40), silences=trial % 3 == 0)
            for pace, (lo, tg, hi) in story.PACES.items():
                if total < lo:                                                    # audio qua ngan de cat: bao loi ro rang (xem test rieng)
                    with self.assertRaises(RuntimeError):
                        story.phrase_cuts(words, total, lo, tg, hi)
                    continue
                hard = sorted(set(round(rnd.uniform(0.5, total - 0.5), 2) for _ in range(rnd.randint(0, 6)))) if trial % 2 else []
                cuts = story.phrase_cuts(words, total, lo, tg, hi, hard)
                ls = lengths(cuts)
                n += 1
                self.assertAlmostEqual(cuts[0], 0.0, places=5)
                self.assertAlmostEqual(cuts[-1], total, places=2)
                self.assertTrue(all(b > a for a, b in zip(cuts, cuts[1:])))
                self.assertGreaterEqual(min(ls), lo - 0.01, (pace, total, ls))
                self.assertLessEqual(max(ls), hi + 0.01, (pace, total, ls))
                self.assertLess(max(ls), 5.0)
        self.assertGreater(n, 600)

    def test_long_silence_or_music_without_words_still_splits_under_the_cap(self):
        words = [dict(w="tu", s=0.5, e=0.8), dict(w="tu.", s=60.0, e=60.4)]
        for pace, (lo, tg, hi) in story.PACES.items():
            ls = lengths(story.phrase_cuts(words, 61.0, lo, tg, hi))
            self.assertLessEqual(max(ls), 4.0 + 0.01, pace)
            self.assertGreaterEqual(min(ls), 2.0 - 0.01, pace)
        self.assertLessEqual(max(lengths(story.phrase_cuts([], 40.0, 2.0, 2.9, 4.0))), 4.0 + 0.01)       # khong co tu nao: van chia duoc

    def test_audio_shorter_than_two_seconds_is_refused_clearly(self):
        with self.assertRaises(RuntimeError) as cm:
            story.phrase_cuts([dict(w="tu", s=0.1, e=0.3)], 1.5, 2.0, 2.3, 4.0)
        self.assertIn("2 giây", str(cm.exception))
        self.assertEqual(story.phrase_cuts([dict(w="tu", s=0.1, e=0.3)], 2.0, 2.0, 2.3, 4.0), [0.0, 2.0])

    def test_pace_changes_the_typical_scene_length(self):
        words, total = speech(random.Random(5), 60)
        mean = {}
        for pace, (lo, tg, hi) in story.PACES.items():
            ls = lengths(story.phrase_cuts(words, total, lo, tg, hi))
            mean[pace] = sum(ls) / len(ls)
        self.assertLess(mean["fast"], mean["mid"])
        self.assertLess(mean["mid"], mean["slow"])


class Slots(unittest.TestCase):
    def sents(self, total):
        out, t = [], 0.0
        while t < total - 0.2:
            out.append(dict(t0=t, t1=min(total, t + 4.5), text="cau so %d" % len(out)))
            t += 4.5
        return out

    def test_phrase_slots_cover_all_audio_in_order_under_the_cap(self):
        words, total = speech(random.Random(2), 25)
        sents = self.sents(total)
        for pace in story.PACES:
            sl = story.make_slots_phrase(sents, words, total, pace)
            self.assertAlmostEqual(sum(s["l"] for s in sl), total, delta=0.03)
            self.assertLessEqual(max(s["l"] for s in sl), 4.0 + 0.01)
            self.assertEqual([s["k"] for s in sl], list(range(len(sl))))
            self.assertEqual([s["si"] for s in sl], sorted(s["si"] for s in sl))
            for a, b in zip(sl, sl[1:]):
                self.assertAlmostEqual(a["t0"] + a["l"], b["t0"], places=4)

    def test_build_phrases_tiles_the_audio_and_keeps_every_word_once(self):
        words, total = speech(random.Random(9), 20)
        for i, w in enumerate(words):
            w["w"] = "w%d" % i
        sents = self.sents(total)
        sc = story.build_phrases(sents, words, total, "mid")
        self.assertAlmostEqual(sc[0]["t0"], 0.0, places=5)
        self.assertAlmostEqual(sc[-1]["t1"], total, delta=0.03)
        for a, b in zip(sc, sc[1:]):
            self.assertAlmostEqual(a["t1"], b["t0"], places=5)
        self.assertLessEqual(max(s["t1"] - s["t0"] for s in sc), 4.0 + 0.01)
        got = " ".join(s["text"] for s in sc).split()
        self.assertEqual(got, ["w%d" % i for i in range(len(words))])

    def test_grid_slots_use_the_requested_length_and_end_exactly(self):
        sents = self.sents(23.0)
        sl = story.make_slots(sents, 4.0, 23.0)
        self.assertEqual([s["l"] for s in sl][:-1], [4.0] * 5)
        self.assertAlmostEqual(sum(s["l"] for s in sl), 23.0)
        self.assertLessEqual(max(s["l"] for s in sl), 4.0)


class SelectClamp(unittest.TestCase):
    """select() ngam dua Lmax ve 2..4 truoc khi chia canh (ca khi file cai dat cu luu 5 giay)."""

    class Stop(Exception):
        pass

    def grid_lmax(self, value):
        seen = []

        def spy(sents, Lmax, total=None):
            seen.append(Lmax)
            raise self.Stop

        sents = [dict(t0=0.0, t1=20.0, text="mot cau", tanchor=False)]
        with mock.patch.object(story, "make_slots", spy):
            with self.assertRaises(self.Stop):
                story.select(sents, [0], [], dict(Lmax=value, rhythm="grid"), mock.Mock())
        return seen[0]

    def test_old_five_second_setting_is_cut_to_four(self):
        self.assertEqual(self.grid_lmax(5.0), 4.0)
        self.assertEqual(self.grid_lmax(9), 4.0)

    def test_too_short_is_lifted_to_two_and_valid_values_pass(self):
        self.assertEqual(self.grid_lmax(0.5), 2.0)
        self.assertEqual(self.grid_lmax(3.0), 3.0)
        self.assertEqual(self.grid_lmax("2.5"), 2.5)

    def test_phrase_mode_uses_the_pace_cap(self):
        seen = []

        def spy(sents, words, total, pace="fast"):
            seen.append(pace)
            raise self.Stop

        sents = [dict(t0=0.0, t1=20.0, text="mot cau", tanchor=False)]
        with mock.patch.object(story, "make_slots_phrase", spy):
            for pace in ("fast", "mid", "slow"):
                with self.assertRaises(self.Stop):
                    story.select(sents, [0], [], dict(Lmax=9, rhythm="phrase", pace=pace), mock.Mock())
        self.assertEqual(seen, ["fast", "mid", "slow"])


class Screen(unittest.TestCase):
    """Man hinh SmartCut (khong can Tk: doc ma nguon): o chon do dai toi da 4 giay, nhan nhip moi + nhan cu tu dong doi sang nhan moi."""

    @classmethod
    def setUpClass(cls):
        cls.src = Path(HERE, "smartcut", "storyui.py").read_text(encoding="utf-8")
        tree = ast.parse(cls.src)
        cls.consts = {}
        for node in tree.body:
            if isinstance(node, ast.Assign) and isinstance(node.targets[0], ast.Name) and node.targets[0].id in ("PACES_UI", "PACES_OLD", "RHYTHMS"):
                cls.consts[node.targets[0].id] = ast.literal_eval(node.value)

    def test_labels_are_new_and_old_saved_labels_migrate(self):
        ui, old = self.consts["PACES_UI"], self.consts["PACES_OLD"]
        self.assertEqual(sorted(ui.values()), ["fast", "mid", "slow"])
        self.assertEqual(set(old.values()), {"fast", "mid", "slow"})
        self.assertEqual(len(old), 6)                                           # nhan 2.5.65-2.5.79 va nhan 2.5.80-2.5.81 deu doi sang nhan moi
        self.assertIn("Vừa (cảnh ~2,5 giây)", old)
        self.assertFalse(set(old) & set(ui))                                  # nhan cu khong con la lua chon hop le, chi dung de doi
        self.assertIn("PACES_OLD.get(self.v_pace.get())", self.src)
        self.assertIn("self.v_pace.set(next(k for k, v in PACES_UI.items() if v == old_pace))", self.src)

    def test_labels_tell_the_real_target_seconds(self):
        ui = self.consts["PACES_UI"]
        for label, pace in ui.items():
            lo, target, hi = story.PACES[pace]
            self.assertIn(("%.1f" % target).replace(".", ","), label, label)      # nhan phai noi dung so giay dich cua nhip do
            self.assertEqual((lo, hi), (2.0, 4.0))

    def test_length_box_stops_at_four_seconds(self):
        self.assertIn("from_=2, to=4, increment=0.5", self.src)
        self.assertIn("max(2.0, min(4.0, float(", self.src)
        self.assertNotIn("min(5.0", self.src)
        self.assertNotIn("to=5,", self.src)


if __name__ == "__main__":
    unittest.main()
