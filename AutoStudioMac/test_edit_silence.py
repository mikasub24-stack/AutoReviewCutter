# -*- coding: utf-8 -*-
"""Tu cat khoang lang va tieng dem: phan tinh toan (khong can ffmpeg hay may nghe)."""
import unittest

import edit_render as core
import edit_silence as S


def env(*parts, hop=S.HOP):
    """(giay, do lon) -> day do lon theo tung o."""
    out = []
    for sec, level in parts:
        out += [level] * int(round(sec / hop))
    return out


def clip(a, b, speed=None):
    c = {"path": "x.mp4", "in": a, "out": b, "audio": True}
    if speed:
        c["speed"] = speed
    return c


class QuietTests(unittest.TestCase):
    def test_a_pause_between_speech_is_found_and_padded(self):
        found = S.quiet_spans(env((2, 3000), (1.5, 20), (2, 3000)), min_len=.6, pad=.12)
        self.assertEqual(len(found), 1)
        a, b = found[0]
        self.assertAlmostEqual(a, 2.12, delta=.02)
        self.assertAlmostEqual(b, 3.38, delta=.02)

    def test_a_short_breath_stays(self):
        self.assertEqual(S.quiet_spans(env((2, 3000), (.3, 20), (2, 3000)), min_len=.6, pad=.12), [])

    def test_a_click_inside_a_pause_does_not_break_it(self):
        found = S.quiet_spans(env((2, 3000), (.8, 20), (.02, 3000), (.8, 20), (2, 3000)), min_len=1., pad=0)
        self.assertEqual(len(found), 1)

    def test_a_silent_clip_is_left_alone(self):
        self.assertIsNone(S.quiet_spans(env((5, 10))))
        self.assertIsNone(S.quiet_spans([]))


class FillerTests(unittest.TestCase):
    def words(self, *rows):
        return [{"w": w, "s": s, "e": e} for w, s, e in rows]

    def test_hesitation_sounds_are_cut_wherever_they_are(self):
        found = S.filler_spans(self.words(("Hôm", 0, .4), ("ừm,", .45, .8), ("nay", .85, 1.2)))
        self.assertEqual(len(found), 1)
        self.assertLessEqual(found[0][0], .45)
        self.assertGreaterEqual(found[0][1], .8)

    def test_a_particle_is_cut_only_when_it_stands_alone(self):
        self.assertEqual(S.filler_spans(self.words(("thế", 0, .4), ("à", .42, .6))), [])
        self.assertEqual(len(S.filler_spans(self.words(("thế", 0, .4), ("à", .9, 1.1), ("nhé", 1.6, 2.)))), 1)

    def test_merge_joins_touching_spans(self):
        self.assertEqual(S.merge([(2, 3), (0, 1), (1.02, 1.5)]), [(0, 1.5), (2, 3)])


class ApplyTests(unittest.TestCase):
    def test_middle_and_both_ends_are_removed_and_reported_on_the_old_timeline(self):
        clips, removed, count = S.apply([clip(0, 10)], {0: [(0, 1), (4, 6), (9, 10)]})
        self.assertEqual(count, 3)
        self.assertEqual([(round(c["in"], 2), round(c["out"], 2)) for c in clips], [(1, 4), (6, 9)])
        self.assertEqual([(round(a, 2), round(b, 2)) for a, b in removed], [(0, 1), (4, 6), (9, 10)])

    def test_the_second_clip_and_a_faster_clip_keep_their_places(self):
        clips, removed, count = S.apply([clip(0, 4), clip(0, 8, speed=2)], {1: [(1, 2)]})
        self.assertEqual(count, 1)
        self.assertEqual([(round(c["in"], 2), round(c["out"], 2)) for c in clips], [(0, 4), (0, 2), (4, 8)])
        self.assertAlmostEqual(removed[0][0], 5, places=2)
        self.assertAlmostEqual(removed[0][1], 6, places=2)
        self.assertAlmostEqual(sum(core.amount(c) for c in clips), 7, places=2)

    def test_a_clip_that_is_silent_from_end_to_end_is_kept(self):
        clips, removed, count = S.apply([clip(0, 3)], {0: [(0, 3)]})
        self.assertEqual((len(clips), removed, count), (1, [], 0))

    def test_analyse_skips_gaps_and_clips_without_sound(self):
        self.assertEqual(S.analyse("ffmpeg", {"gap": True, "audio": True}, .6, .1), (None, 0))
        self.assertEqual(S.analyse("ffmpeg", {"path": "x", "in": 0, "out": 1, "audio": False}, .6, .1), (None, 0))


if __name__ == "__main__":
    unittest.main()
