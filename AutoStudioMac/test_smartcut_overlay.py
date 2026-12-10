import unittest

import numpy as np
from smartcut import core, story


def frame(panel=None):
    rng = np.random.default_rng(574)
    h, w = core.AH, core.AW
    rgb = np.empty((h, w, 3), np.uint8)
    rgb[:40] = (109, 153, 207)
    bg = np.clip(np.array([79, 116, 61]) + rng.integers(-30, 31, (h - 40, w, 1)), 0, 255)
    rgb[40:] = bg
    # Real bottom subtitles are not a browser/app/doc overlay.
    for x in range(40, 120, 4):
        rgb[81:84, x:x + 2] = (245, 189, 44)
    if panel:
        rgb[14:76, 38:122] = 242
        if panel == "booking":
            for y in (17, 31, 45, 59):
                rgb[y:y+12, 40:120] = 248
                rgb[y+12:y+13, 40:120] = 211
                for x in (46, 49, 55, 62, 70, 73, 92, 101):
                    rgb[y+2:y+5, x:x+2] = 86
                rgb[y+7:y+10, 99:116] = (29, 53, 70)
    return rgb


def flags(frames):
    a = np.asarray(frames)
    g = ((a[..., 0].astype(np.uint16)*77 + a[..., 1].astype(np.uint16)*150 +
          a[..., 2].astype(np.uint16)*29) >> 8).astype(np.uint8)
    return core.screen_flags(a, g)


class SmartCutOverlay(unittest.TestCase):
    def test_booking_card_over_motion_is_not_a_clip(self):
        visual = [frame()] * 12 + [frame("booking")] * 12 + [frame()] * 16
        found = flags(visual)
        self.assertFalse(found[:12].any())
        self.assertTrue(found[12:24].all())
        self.assertFalse(found[24:].any())
        d = dict(mean=np.full(40, 125), screen=found, scene_motion=np.full(40, .20))
        allowed = core.make_window_filter(d)
        self.assertFalse(allowed(2.5, 3.5))
        self.assertFalse(allowed(4, 6))
        self.assertTrue(allowed(6.25, 8.25))

    def test_unlettered_bright_object_and_footer_subtitles_keep_scene(self):
        self.assertFalse(flags([frame(), frame("plain")]).any())

    def test_visual_speech_match_before_looks_then_quality(self):
        # A beautiful but unrelated 0.99 scene loses; of the two on-topic
        # shots at the same evidence tier, higher image quality wins.
        score = np.array([.99, .71, .81, .85])
        speech = np.array([.2, .76, .77, .66])
        visual = np.array([0., .90, .90, .53])
        self.assertEqual(story._rank_matches(score, speech, visual, .70).tolist(), [2, 1, 3, 0])


if __name__ == '__main__':
    unittest.main()
