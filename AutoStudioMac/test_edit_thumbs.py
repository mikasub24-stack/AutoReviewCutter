"""Hinh thu nho tren timeline: doan dang thay nap truoc, hinh khung khoa hien ngay roi moi thay bang hinh dung."""
import shutil, subprocess, tempfile, threading, time, unittest
from pathlib import Path

import edit_timeline as TL

FF = shutil.which("ffmpeg")


def wait(cond, seconds=20.):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        if cond():
            return True
        time.sleep(.05)
    return False


class OrderTest(unittest.TestCase):
    """Thu tu nap (khong can ffmpeg)."""

    def store(self):
        st = TL.Store("ffmpeg")
        st.threads = 1
        self.gate, self.done = threading.Event(), []

        def load(key, fast=False):
            self.gate.wait(10)
            self.done.append((key[1], key[2], fast))
            return TL.Image.new("RGB", (8, 8))

        st._load_thumb = load
        return st

    def test_the_view_on_screen_goes_first_and_the_old_one_is_dropped(self):
        st = self.store()
        for t in range(20):
            st.strip_thumb("cu.mp4", t)                                 # khung nhin cu: 20 viec xep hang
        self.assertTrue(wait(lambda: len(st.lanes["view"]) == 19))       # 1 viec dang chay
        st.new_view()
        st.strip_thumb("moi.mp4", 3.)
        self.gate.set()
        self.assertTrue(wait(lambda: st.strip_thumb("moi.mp4", 3.) is not None and                    # timeline ve lai nhieu lan
                             any(p == "moi.mp4" and not fast for p, _, fast in self.done)))
        self.assertLessEqual(sum(1 for p, _, _f in self.done if p == "cu.mp4"), 2)     # viec dang chay + hinh dung cua no
        self.assertEqual(self.done[1][:2], ("moi.mp4", 3.))

    def test_rough_picture_shows_first_then_the_exact_one_replaces_it(self):
        st = self.store()
        self.gate.set()
        self.assertIsNone(st.strip_thumb("a.mp4", 5.))
        self.assertTrue(wait(lambda: st.strip_thumb("a.mp4", 5.) is not None))
        self.assertTrue(wait(lambda: ("t", "a.mp4", 5., TL.THUMB_H) in st.thumbs))
        self.assertEqual([f for _, _, f in self.done], [True, False])
        self.assertIsNotNone(st.strip_thumb("a.mp4", 6., reach=2.), "chua nap thi hien tam hinh gan nhat")

    def test_many_pictures_are_not_reloaded_forever(self):
        self.assertGreaterEqual(TL.MAX_THUMBS, 3000)


@unittest.skipUnless(FF, "can ffmpeg")
class RealFileTest(unittest.TestCase):
    def test_keyframe_pictures_load_from_a_real_video(self):
        d = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, d, True)
        video = d / "v.mp4"
        subprocess.run([FF, "-y", "-loglevel", "error", "-f", "lavfi", "-i", "testsrc2=s=320x180:r=25:d=8", "-c:v", "libx264",
                        "-g", "50", "-pix_fmt", "yuv420p", str(video)], check=True)
        st = TL.Store(FF)
        fast = st._load_thumb(("t", str(video), 5.5, TL.THUMB_H), fast=True)
        exact = st._load_thumb(("t", str(video), 5.5, TL.THUMB_H))
        self.assertEqual((fast.height, exact.height), (TL.THUMB_H, TL.THUMB_H))


if __name__ == "__main__":
    unittest.main()
