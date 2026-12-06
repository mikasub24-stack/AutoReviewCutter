# -*- coding: utf-8 -*-
"""Luong doc khung khi phat (edit_stream): dung vi tri / toc do / lat, ong dan day (khong doc qua xa), mo san clip ke tiep, dung va loi.
Video kiem tra la cac doan 1 giay mau khac nhau (mau = so giay nguon), nua trai do / nua phai xanh de thu lat."""
import os, shutil, subprocess, sys, tempfile, time, unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import edit_stream as S

FF = shutil.which("ffmpeg")
if os.environ.get("AUTOSTUDIO_REQUIRE_FFMPEG") and not FF:
    raise RuntimeError("CI: ffmpeg not found on PATH, stream tests would be skipped")
PALETTE = [(255, 0, 0), (0, 255, 0), (0, 0, 255), (255, 255, 0), (0, 255, 255), (255, 0, 255), (255, 255, 255), (128, 128, 128), (255, 128, 0), (128, 0, 255)]
W, H = 160, 90


def nearest(rgb):
    return min(range(len(PALETTE)), key=lambda i: sum((a - b) ** 2 for a, b in zip(rgb, PALETTE[i])))


def px(buf, x, y, w=W):
    o = (y * w + x) * 3
    return tuple(buf[o:o + 3])


def wait_frame(st, t, timeout=15.):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        r = st.frame_at(t)
        if r is not None:
            return r
        time.sleep(.02)
    return None


class Args(unittest.TestCase):
    def test_arguments(self):
        a = S.stream_args("/x/a.mp4", 12.3456, 5, 640, 360, 2., "hv")
        self.assertEqual(a[a.index("-ss") + 1], "12.346")
        self.assertEqual(a[a.index("-t") + 1], "5.000")
        vf = a[a.index("-vf") + 1]
        self.assertTrue(vf.startswith("hflip,vflip,setpts=(PTS-STARTPTS)/2.000000,fps=24,scale=640:360"), vf)
        self.assertIn("pad=640:360", vf)
        self.assertTrue(vf.endswith("format=rgb24"))
        self.assertNotIn("setpts", S.stream_args("/x/a.mp4", 0, 1, 64, 36, 1.0, "")[a.index("-vf")])
        self.assertEqual(a[-1], "-")

    def test_nothing_negative(self):
        a = S.stream_args("/x/a.mp4", -3, 0, 64, 36)
        self.assertEqual((a[a.index("-ss") + 1], a[a.index("-t") + 1]), ("0.000", "0.050"))


@unittest.skipUnless(FF, "can ffmpeg")
class Real(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp(prefix="stream_")
        cls.src = os.path.join(cls.tmp, "col.mp4")
        parts = "".join(f"color=c=0x{r:02x}{g:02x}{b:02x}:s={W}x{H}:d=1:r=25,format=yuv420p[v{i}];" for i, (r, g, b) in enumerate(PALETTE))
        graph = parts + "".join(f"[v{i}]" for i in range(len(PALETTE))) + f"concat=n={len(PALETTE)}:v=1:a=0[o]"
        subprocess.run([FF, "-v", "error", "-y", "-filter_complex", graph, "-map", "[o]", "-c:v", "libx264", "-g", "10", "-pix_fmt", "yuv420p", cls.src], check=True, timeout=120)
        cls.half = os.path.join(cls.tmp, "half.mp4")
        g = f"color=c=red:s={W // 2}x{H}:d=3:r=25[l];color=c=blue:s={W // 2}x{H}:d=3:r=25[r];[l][r]hstack,format=yuv420p[o]"
        subprocess.run([FF, "-v", "error", "-y", "-filter_complex", g, "-map", "[o]", "-c:v", "libx264", "-pix_fmt", "yuv420p", cls.half], check=True, timeout=60)
        cls.streams = []

    @classmethod
    def tearDownClass(cls):
        for s in cls.streams:
            s.stop()
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def open(self, *a, **k):
        s = S.FrameStream(FF, *a, **k)
        self.streams.append(s)
        return s

    def color_at(self, st, t, expect=None, timeout=15.):
        """Mau o giua khung tai thoi diem t. Co `expect` thi cho toi khi luong theo kip vach phat (nhay xa thi ffmpeg can chut thoi gian doc bu)."""
        end = time.monotonic() + timeout
        while True:
            idx, buf = wait_frame(st, t)
            c = nearest(px(buf, W // 2, H // 2))
            if expect is None or c == expect or time.monotonic() > end:
                return c, idx
            time.sleep(.02)

    def test_frames_follow_the_clock(self):
        st = self.open(self.src, 2.0, 3.0, W, H, 1., "", t0=10.)
        self.assertEqual(self.color_at(st, 10.2, 2)[0], 2)
        self.assertEqual(self.color_at(st, 11.7, 3)[0], 3)
        self.assertEqual(self.color_at(st, 12.6, 4)[0], 4)
        self.assertEqual(len(wait_frame(st, 12.6)[1]), W * H * 3)

    def test_clip_speed_scales_source_time(self):
        st = self.open(self.src, 0.0, 8.0, W, H, 2., "", t0=0.)              # 2x: 1 giay ban dung = 2 giay nguon
        self.assertEqual(self.color_at(st, 1.0, 2)[0], 2)
        self.assertEqual(self.color_at(st, 3.0, 6)[0], 6)
        slow = self.open(self.src, 0.0, 2.0, W, H, .5, "", t0=0.)           # 0,5x: 2 giay ban dung = 1 giay nguon
        self.assertEqual(self.color_at(slow, 1.0, 0)[0], 0)
        self.assertEqual(self.color_at(slow, 3.0, 1)[0], 1)

    def test_flip(self):
        plain = self.open(self.half, 0.0, 2.0, W, H, 1., "", t0=0.)
        flip = self.open(self.half, 0.0, 2.0, W, H, 1., "h", t0=0.)
        self.assertEqual((nearest(px(wait_frame(plain, .5)[1], 10, 40)), nearest(px(wait_frame(plain, .5)[1], W - 10, 40))), (0, 2))   # do | xanh
        self.assertEqual((nearest(px(wait_frame(flip, .5)[1], 10, 40)), nearest(px(wait_frame(flip, .5)[1], W - 10, 40))), (2, 0))    # lat ngang: xanh | do

    def test_other_aspect_gets_black_bars_and_exact_size(self):
        st = self.open(self.src, 0.0, 2.0, 100, 100, 1., "", t0=0.)         # nguon 16:9 vao khung vuong: co vach den tren / duoi
        idx, buf = wait_frame(st, .3)
        self.assertEqual(len(buf), 100 * 100 * 3)
        self.assertEqual(px(buf, 50, 2, 100), (0, 0, 0))
        self.assertEqual(nearest(px(buf, 50, 50, 100)), 0)

    def test_pipe_backpressure_reads_only_a_little_ahead(self):
        st = self.open(self.src, 0.0, 9.0, W, H, 1., "", t0=0.)
        wait_frame(st, 0.)
        time.sleep(1.5)                                                       # khong ai hoi them: ffmpeg phai cho, khong doc het 9 giay
        self.assertLessEqual(st.count, S.AHEAD + 3, st.count)
        self.assertEqual(self.color_at(st, 5.5, 5)[0], 5)                        # nhay xa van lay duoc khung dung (cho co the cham mot chut)

    def test_old_frames_are_dropped(self):
        st = self.open(self.src, 0.0, 4.0, W, H, 1., "", t0=0.)
        wait_frame(st, 2.0)
        time.sleep(.3)
        wait_frame(st, 2.0)
        self.assertLessEqual(len(st.frames), S.AHEAD + 2)

    def test_stop_kills_the_process(self):
        st = self.open(self.src, 0.0, 9.0, W, H, 1., "", t0=0.)
        wait_frame(st, 0.)
        st.stop()
        end = time.monotonic() + 5
        while st.proc.poll() is None and time.monotonic() < end:
            time.sleep(.05)
        self.assertIsNotNone(st.proc.poll())
        self.assertTrue(st.stopped)

    def test_missing_file_is_reported_as_failed(self):
        st = self.open(os.path.join(self.tmp, "none.mp4"), 0.0, 3.0, W, H, 1., "", t0=0.)
        end = time.monotonic() + 10
        while not st.failed and time.monotonic() < end:
            time.sleep(.05)
        self.assertTrue(st.failed)
        self.assertIsNone(st.frame_at(0.))

    def test_player_swaps_to_the_prestarted_next_clip(self):
        pl = S.StreamPlayer(FF)
        try:
            a = (self.src, 0.0, 2.0, 1., "", 0.)                                # clip A: giay nguon 0-2 tren ban dung 0-2
            b = (self.src, 5.0, 2.0, 1., "", 2.)                                # clip B: giay nguon 5-7 tren ban dung 2-4
            end = time.monotonic() + 15
            first = None
            while first is None and time.monotonic() < end:
                first = pl.frame(.1, W, H, a, b)
                time.sleep(.02)
            self.assertEqual(nearest(px(first[1], W // 2, H // 2)), 0)
            self.assertIsNotNone(pl.nxt)                                       # con 1,9 giay <= LEAD: clip B da duoc mo san
            prestarted = pl.nxt
            res = None
            end = time.monotonic() + 15
            now_b = (self.src, 5.05, 1.95, 1., "", 2.)
            while res is None and time.monotonic() < end:
                res = pl.frame(2.05, W, H, now_b, None)
                time.sleep(.02)
            self.assertIs(pl.cur, prestarted)                                  # dung luong da mo san, khong mo lai
            self.assertEqual(nearest(px(res[1], W // 2, H // 2)), 5)
        finally:
            pl.stop()

    def test_player_restarts_after_a_jump_and_on_size_change(self):
        pl = S.StreamPlayer(FF)
        try:
            def get(t, now, w=W, h=H):
                end = time.monotonic() + 15
                while time.monotonic() < end:
                    r = pl.frame(t, w, h, now, None)
                    if r not in (None, "failed"):
                        return r
                    time.sleep(.02)
                self.fail("khong co khung")
            get(.1, (self.src, 0.1, 5., 1., "", 0.))
            first = pl.cur
            r = get(3.1, (self.src, 3.1, 2., 1., "", 0.))                      # nhay toi (keo phim / phim mui ten khi dang phat)
            self.assertIsNot(pl.cur, first)
            self.assertTrue(first.stopped)
            self.assertEqual(nearest(px(r[1], W // 2, H // 2)), 3)
            second = pl.cur
            get(3.3, (self.src, 3.3, 1.8, 1., "", 0.), 80, 45)                 # doi kich thuoc khung xem
            self.assertIsNot(pl.cur, second)
        finally:
            pl.stop()

    def test_player_stop_ends_every_process(self):
        pl = S.StreamPlayer(FF)
        a = (self.src, 0.0, 2.0, 1., "", 0.)
        b = (self.src, 5.0, 2.0, 1., "", 2.)
        for _ in range(100):
            pl.frame(.1, W, H, a, b)
            if pl.nxt is not None:
                break
            time.sleep(.02)
        procs = [pl.cur.proc, pl.nxt.proc]
        pl.stop()
        end = time.monotonic() + 5
        while any(p.poll() is None for p in procs) and time.monotonic() < end:
            time.sleep(.05)
        self.assertTrue(all(p.poll() is not None for p in procs))
        self.assertIsNone(pl.cur)


if __name__ == "__main__":
    unittest.main()
