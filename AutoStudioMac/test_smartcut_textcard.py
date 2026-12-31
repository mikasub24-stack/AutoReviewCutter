"""SmartCut / Tu dung: canh chi co nen va chu (nen mau, mo, chuyen mau) khong duoc lam canh phim."""
import os
import shutil
import subprocess
import tempfile
import unittest
from unittest import mock

import numpy as np

from smartcut import core, textcard, vision

try:
    import cv2
except Exception:
    cv2 = None


def busy_frame(w=640, h=360, seed=3):
    """Canh 'that': day hinh khoi, khong co vung trong."""
    rng = np.random.default_rng(seed)
    im = np.full((h, w, 3), 90, np.uint8)
    for _ in range(260):
        x, y = int(rng.integers(0, w)), int(rng.integers(0, h))
        col = tuple(int(v) for v in rng.integers(0, 255, 3))
        cv2.circle(im, (x, y), int(rng.integers(8, 28)), col, -1)
    return im


def card_frame(text="HELLO VIETNAM", w=640, h=360, color=(160, 60, 20)):
    im = np.zeros((h, w, 3), np.uint8)
    im[:] = color
    (tw, th), _ = cv2.getTextSize(text, cv2.FONT_HERSHEY_SIMPLEX, 1.8, 4)
    cv2.putText(im, text, ((w - tw) // 2, (h + th) // 2), cv2.FONT_HERSHEY_SIMPLEX, 1.8, (255, 255, 255), 4, cv2.LINE_AA)
    return im


class Flags(unittest.TestCase):
    def data(self, n=40):
        d = {k: np.zeros(n, np.float32) for k in ("dflat", "flat", "edge", "sat")}
        d.update(mean=np.full(n, 110.0, np.float32), pal=np.full(n, 90.0, np.float32), mfrac=np.full(n, .2, np.float32), dur=n / core.FPS)
        return d

    def test_text_card_frames_are_forbidden_in_every_window(self):
        d = self.data()
        d["textcard"] = textcard.to_mask([4, 5, 6, 7], 40)          # 2.0s .. 4.0s
        self.assertTrue(core.frame_flags(d)[1][8:16].all())
        allowed = core.make_window_filter(d)
        self.assertFalse(allowed(2.5, 3.5))
        self.assertFalse(allowed(1.0, 2.5))
        self.assertTrue(allowed(5.0, 8.0))

    def test_old_cache_without_stats_still_honours_text_cards(self):
        d = dict(mean=np.full(10, 110.0, np.float32), textcard=textcard.to_mask([0], 10))
        self.assertTrue(core.frame_flags(d)[1][:2].all())
        self.assertFalse(core.frame_flags(d)[1][5:].any())

    def test_wrong_length_mask_is_ignored(self):
        d = self.data()
        d["textcard"] = np.ones(3, bool)
        self.assertFalse(core.frame_flags(d)[1].any())

    def test_unreadable_text_never_breaks_analysis(self):
        d = self.data()
        with mock.patch.object(textcard, "engine", return_value=None):
            self.assertEqual(textcard.apply(d, textcard.scan("khong-co.mp4")), 0.0)
        self.assertNotIn("textcard", d)


class Matching(unittest.TestCase):
    def test_every_short_phrase_gets_its_part_of_a_long_translation(self):
        sents = [dict(t0=i * 3.0, t1=i * 3.0 + 3.0) for i in range(20)]
        segs = [(a, a + 30.0, "A man walks on the beach, then a ship sails in. People buy fresh fish, and the city lights up.") for a in (0.0, 30.0)]
        self.assertEqual(vision.attach_english(sents, segs), 20)
        self.assertGreater(len({s["en"] for s in sents}), 2)          # khong phai cau nao cung nhan ca doan


@unittest.skipIf(cv2 is None, "khong co OpenCV")
class Rules(unittest.TestCase):
    TITLE = [(0.2, 0.42, 0.8, 0.56)]
    SUBTITLE = [(0.25, 0.86, 0.75, 0.93)]
    LOGO = [(0.05, 0.40, 0.17, 0.46)]

    def decide(self, rgb, boxes):
        return textcard.is_card(boxes, textcard.edge_map(rgb), textcard.edge_map(rgb, textcard.SOFT))

    def test_title_on_plain_colour(self):
        self.assertTrue(self.decide(card_frame(), self.TITLE))

    def test_real_scene_with_subtitle_or_title_is_kept(self):
        self.assertFalse(self.decide(busy_frame(), self.SUBTITLE))
        self.assertFalse(self.decide(busy_frame(), self.TITLE))

    def test_cover_needs_a_giant_title_and_many_text_blocks(self):
        small = [(0.05 + 0.1 * i, 0.70, 0.12 + 0.1 * i, 0.75) for i in range(6)]
        giant = (0.20, 0.05, 0.80, 0.28)
        self.assertTrue(textcard.is_cover([giant] + small))
        self.assertFalse(textcard.is_cover(small))                              # nhieu bien hieu nho ngoai duong
        self.assertFalse(textcard.is_cover([giant] + small[:2]))                # mot bien to, it chu
        self.assertFalse(textcard.is_cover(self.SUBTITLE + small))

    def test_small_channel_logo_on_plain_area_is_kept(self):
        self.assertFalse(self.decide(np.full((360, 640, 3), 120, np.uint8), self.LOGO))

    def test_plain_picture_without_text_is_kept(self):
        self.assertFalse(self.decide(np.full((360, 640, 3), 120, np.uint8), []))


@unittest.skipIf(cv2 is None or not shutil.which("ffmpeg"), "can OpenCV + ffmpeg")
class RealRead(unittest.TestCase):
    def test_video_card_part_is_found_and_scene_part_is_kept(self):
        if textcard.engine() is None:
            self.skipTest("may nay khong co RapidOCR")
        with tempfile.TemporaryDirectory() as tmp:
            raw = os.path.join(tmp, "v.rgb")
            with open(raw, "wb") as f:
                for _ in range(20):
                    f.write(busy_frame().tobytes())                  # 0 - 2s canh that
                for _ in range(20):
                    f.write(card_frame().tobytes())                  # 2 - 4s the chu nen mau
            video = os.path.join(tmp, "v.mp4")
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", "640x360", "-r", "10", "-i", raw,
                            "-pix_fmt", "yuv420p", video], check=True)
            hits = textcard.scan(video, 4.0)
            self.assertIsNotNone(hits)
            self.assertTrue(hits, "khong bat duoc the chu")
            self.assertTrue(all(h >= 3 for h in hits), hits)
            self.assertGreaterEqual(len(hits), 3, hits)


def collage_frame(title=True):
    """Nen day hinh (khong co mang trong) + chu nho rai rac; title=True them tieu de rat to nhu tam bia vlog."""
    img = busy_frame().copy()
    for i, word in enumerate(("WARSZAWA", "HANOI", "DA NANG", "AIR CHINA", "VLOG 1", "PEKIN")):
        x, y = 20 + 210 * (i % 3), 210 + 90 * (i // 3)
        cv2.rectangle(img, (x, y - 30), (x + 190, y + 12), (250, 245, 230), -1)
        cv2.putText(img, word, (x + 8, y), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (20, 20, 20), 2, cv2.LINE_AA)
    if title:
        cv2.rectangle(img, (60, 20), (580, 140), (250, 245, 230), -1)
        cv2.putText(img, "VIETNAM", (90, 120), cv2.FONT_HERSHEY_DUPLEX, 3.6, (180, 20, 20), 9, cv2.LINE_AA)
    return img


@unittest.skipIf(cv2 is None or not shutil.which("ffmpeg"), "can OpenCV + ffmpeg")
class CoverRead(unittest.TestCase):
    def test_collage_cover_is_found_and_street_signs_are_kept(self):
        if textcard.engine() is None:
            self.skipTest("may nay khong co RapidOCR")
        with tempfile.TemporaryDirectory() as tmp:
            raw = os.path.join(tmp, "v.rgb")
            with open(raw, "wb") as f:
                for _ in range(20):
                    f.write(collage_frame(False).tobytes())          # 0 - 2s canh co nhieu bien chu nho
                for _ in range(20):
                    f.write(collage_frame(True).tobytes())           # 2 - 4s tam bia tieu de to
            video = os.path.join(tmp, "v.mp4")
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", "640x360", "-r", "10", "-i", raw,
                            "-pix_fmt", "yuv420p", video], check=True)
            hits = textcard.scan(video, 4.0)
            self.assertTrue(hits, "khong bat duoc tam bia")
            self.assertTrue(all(h >= 4 for h in hits), hits)
            self.assertGreaterEqual(len(hits), 3, hits)


class AutoEditStaysClean(unittest.TestCase):
    """✨ Tự dựng kéo cảnh cho kín lời thì không được lấn sang cảnh nền + chữ (ở đây là giây 5–10)."""
    def lay(self, allowed, first_start=3.0):
        import types
        import edit_autoedit as AE
        S = types.SimpleNamespace(files=["v.mp4"], total=5.5, sents=[], vids=[dict(allowed=allowed, dur=60.0)],
                                  clips=[dict(v=0, start=first_start, l=1.5, t=0.0), dict(v=0, start=20.0, l=2.0, t=3.5)])
        probe = lambda p: dict(dur=60.0, size=(1080, 1920), audio=False)
        return AE.lay_clips(S, probe, 1080, 1920, opts=dict(speed="off"))

    def check(self, clip, allowed):
        self.assertTrue(allowed(clip["in"], clip["out"]), clip)
        self.assertAlmostEqual((clip["out"] - clip["in"]) / clip.get("speed", 1), 3.5, places=1)   # van kin dung 3,5 giay loi

    def test_shifts_or_slows_inside_the_clean_stretch(self):
        allowed = lambda a, b: not (a < 10 and b > 5)
        first, second = self.lay(allowed)
        self.check(first, allowed)
        self.assertEqual((first["in"], first["out"]), (1.5, 5.0))
        self.assertEqual((second["in"], second["out"]), (20.0, 22.0))                              # canh binh thuong giu nguyen

    def test_takes_the_nearest_clean_span_when_the_stretch_is_too_short(self):
        allowed = lambda a, b: (a >= 3 and b <= 5) or a >= 10
        first = self.lay(allowed)[0]
        self.check(first, allowed)
        self.assertEqual(first["in"], 10.0)


class AutoEditScenesStayShort(unittest.TestCase):
    """Kéo cảnh cho kín lời cũng không quá 4 giây: chỗ dài được chia ra, mỗi phần một cảnh khác."""
    def test_long_gap_is_split_into_different_scenes(self):
        import types
        import edit_autoedit as AE
        S = types.SimpleNamespace(files=["v.mp4"], total=16.0, sents=[], vids=[dict(allowed=lambda a, b: True, dur=90.0)],
                                  clips=[dict(v=0, start=30.0, l=2.5, t=0.0), dict(v=0, start=60.0, l=2.0, t=14.0)])
        out = AE.lay_clips(S, lambda p: dict(dur=90.0, size=(1080, 1920), audio=False), 1080, 1920, opts=dict(speed="off"))
        shown = [(c["out"] - c["in"]) / c.get("speed", 1) for c in out]
        self.assertEqual(len(out), 5)                                    # 14 giay -> 4 canh + canh cuoi
        self.assertLessEqual(max(shown), 4.01)
        self.assertLessEqual(max(c["out"] - c["in"] for c in out), 4.01)
        self.assertAlmostEqual(sum(shown), 16.0, places=1)
        spans = sorted((c["in"], c["out"]) for c in out)
        self.assertTrue(all(b[0] >= a[1] for a, b in zip(spans, spans[1:])), spans)   # khong lap lai doan hinh
        self.assertEqual(AE.cap_long(S), 0)


if __name__ == "__main__":
    unittest.main()
