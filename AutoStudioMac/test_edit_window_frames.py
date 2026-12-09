# -*- coding: utf-8 -*-
"""Xuat video dai theo khoang: moi khoang hinh phai co DUNG so khung de ghep lai khong lech tich luy so voi tieng."""
import json, os, random, shutil, subprocess, sys, tempfile, unittest
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import edit_render as R
import edit_parallel as EP


def project(path, durations, fps=30, speed=1.0):
    clips, t = [], 0.0
    for d in durations:
        src = d * speed
        clips.append(dict(path=path, **{"in": t, "out": t + src}, max=t + src + 5, audio=False, speed=speed))
        t += src
    return dict(size="1920 × 1080", fps=fps, source_gain=.25, clips=clips, audio=[], layers=[])


class WindowFrames(unittest.TestCase):
    def test_frames_add_up_to_the_whole_timeline(self):
        rnd = random.Random(5)
        for fps in (24, 25, 30, 50, 60):
            ends, pos = [], 0.0
            for _ in range(400):
                pos += rnd.uniform(1.3, 120.0)
                ends.append(pos)
            starts = [0.0] + ends[:-1]
            frames = [R.window_frames(a, b, fps) for a, b in zip(starts, ends)]
            self.assertEqual(sum(frames), round(ends[-1] * fps))
            for a, b, n in zip(starts, ends, frames):
                self.assertLessEqual(abs(n - (b - a) * fps), 1.0)

    def test_frame_aligned_windows_keep_their_exact_count(self):
        for fps in (24, 25, 30):
            for a, b in EP.bounds(1000.0, fps, 4):
                self.assertEqual(R.window_frames(a, b, fps), round(b * fps) - round(a * fps))
            self.assertEqual(sum(R.window_frames(a, b, fps) for a, b in EP.bounds(1000.0, fps, 4)), 1000 * fps)


class Command(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        self.src = os.path.join(self.t.name, "s.mp4")
        open(self.src, "wb").write(b"x")
        self.p = project(self.src, [3.37, 4.21, 2.9, 5.55])
        self.folder = Path(self.t.name)

    def tearDown(self):
        self.t.cleanup()

    def cmd(self, **kw):
        return R.build("ffmpeg", self.p, self.folder, "cpu", self.folder / "o.mp4", {"fps": 30}, tag="_t", **kw)

    def graph(self):
        return (self.folder / "graph_t.txt").read_text(encoding="ascii")

    def test_video_window_is_cut_to_an_exact_frame_count(self):
        c = self.cmd(part="video", window=(3.37, 7.58))
        self.assertIn("-frames:v", c)
        self.assertEqual(c[c.index("-frames:v") + 1], str(round(7.58 * 30) - round(3.37 * 30)))
        self.assertIn("tpad=stop_mode=clone", self.graph())

    def test_other_routes_are_untouched(self):
        for kw in (dict(part="video"), dict(part="all"), dict(part="all", window=(3.37, 7.58)), dict(part="audio", window=(3.37, 7.58))):
            c = self.cmd(**kw)
            self.assertNotIn("-frames:v", c, kw)
            self.assertNotIn("tpad", self.graph(), kw)


@unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "can ffmpeg")
class RealDrift(unittest.TestCase):
    def test_merged_windows_follow_the_timeline(self):
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            src = td / "s.mp4"
            subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "lavfi", "-i", "testsrc2=s=160x90:r=25:d=200", "-c:v", "libx264",
                            "-preset", "ultrafast", "-g", "50", str(src)], check=True)
            rnd = random.Random(3)
            durs = [rnd.uniform(0.5, 4.0) for _ in range(90)]
            p = project(str(src), durs, fps=30, speed=0.9)
            R.SIZES["160 × 90"] = (160, 90)
            try:
                p["size"] = "160 × 90"
                exp = R.length(p)
                wins = EP.clip_windows(p, 10)
                self.assertGreaterEqual(len(wins), 8)
                lst = []
                for k, (a, b) in enumerate(wins):
                    out = td / ("v%d.mp4" % k)
                    cmd = R.build(shutil.which("ffmpeg"), p, td, "cpu", out, {"fps": 30}, part="video", window=(a, b), tag="_v%d" % k)
                    subprocess.run(cmd, cwd=td, check=True, capture_output=True)
                    lst.append("file 'v%d.mp4'\n" % k)
                (td / "l.txt").write_text("".join(lst))
                subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "concat", "-safe", "0", "-i", "l.txt", "-c", "copy", "all.mp4"], cwd=td, check=True)
                r = subprocess.run(["ffprobe", "-v", "error", "-count_frames", "-select_streams", "v:0", "-show_entries", "stream=nb_read_frames", "-of", "json",
                                    str(td / "all.mp4")], capture_output=True, text=True, check=True)
                frames = int(json.loads(r.stdout)["streams"][0]["nb_read_frames"])
                self.assertLessEqual(abs(frames - exp * 30), 1.01)
            finally:
                R.SIZES.pop("160 × 90", None)


if __name__ == "__main__":
    unittest.main()
