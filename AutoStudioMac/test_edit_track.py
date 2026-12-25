# -*- coding: utf-8 -*-
"""«Bám theo vật»: bam dung vat chay trong video (ca khi bi che mot luc), ghi diem vao lop va xuat che mo chay theo."""
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

import edit_keyframes as KF
import edit_render as core
import edit_track

try:
    import cv2
    import numpy as np
except ImportError:                                    # pragma: no cover
    cv2 = np = None

FF = shutil.which("ffmpeg") or shutil.which("ffmpeg.exe")
W, H, FPS, N = 640, 360, 30, 120


def scene(path, wall=None):
    """Vat co van chay ngang va uon len xuong tren nen nhieu hat; wall=(x0, x1): cot chan ngang truoc mat vat. -> [(x, y)] theo ti le."""
    rng = np.random.default_rng(1)
    bg = cv2.GaussianBlur(rng.integers(0, 255, (H, W), np.uint8), (0, 0), 3)
    bg = cv2.cvtColor(cv2.normalize(bg, None, 60, 180, cv2.NORM_MINMAX), cv2.COLOR_GRAY2BGR)
    obj = np.zeros((60, 60, 3), np.uint8)
    cv2.circle(obj, (30, 30), 28, (20, 220, 255), -1)
    cv2.rectangle(obj, (15, 15), (30, 45), (255, 40, 40), -1)
    cv2.line(obj, (5, 50), (55, 10), (0, 0, 0), 3)
    mask = np.zeros((60, 60), np.uint8)
    cv2.circle(mask, (30, 30), 28, 255, -1)
    truth = []
    proc = subprocess.Popen([FF, "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", "%dx%d" % (W, H), "-r", str(FPS), "-i", "-",
                             "-pix_fmt", "yuv420p", str(path)], stdin=subprocess.PIPE)
    for i in range(N):
        t = i / FPS
        cx, cy = 90 + 115 * t, 180 + 80 * np.sin(t * 2.0)
        shift = np.float32([[1, 0, cx - 30], [0, 1, cy - 30]])
        o = cv2.warpAffine(obj, shift, (W, H))
        m = cv2.warpAffine(mask, shift, (W, H))
        frame = bg.copy()
        frame[m > 127] = o[m > 127]
        if wall:
            frame[:, wall[0]:wall[1]] = (90, 90, 90)
        proc.stdin.write(frame.tobytes())
        truth.append((cx / W, cy / H))
    proc.stdin.close()
    proc.wait()
    return truth


def project(video):
    size = next(k for k, v in core.SIZES.items() if v == (1280, 720))
    return {"clips": [{"path": str(video), "in": 0.0, "out": 4.0, "max": 4.0, "audio": False}], "audio": [], "layers": [], "size": size, "fps": FPS}


def error(path, truth, keep):
    out = []
    for t, x, y, _ok in path:
        i = min(N - 1, int(round(t * FPS)))
        if keep(t):
            out.append(float(np.hypot((x - truth[i][0]) * W, (y - truth[i][1]) * H)))
    return max(out)


class Points(unittest.TestCase):
    def test_layer_points_keep_offset_and_other_keys(self):
        path = [(i / 10, .2 + .05 * i, .5, True) for i in range(11)]          # vat di deu sang phai trong 1 giay
        pts = edit_track.layer_points(path, 0.0, 0.0, 1.0, .2, .3)
        self.assertEqual(2, len(pts))                                          # duong thang: chi can hai diem
        self.assertAlmostEqual(.3, pts[0][2])                                  # giu do lech so voi vat
        self.assertAlmostEqual(.7, pts[-1][1], places=3)
        o = {"kind": "text", "x": .2, "y": .3, "kf": [{"t": 0.0, "opacity": 20}, {"t": 1.0, "opacity": 100}]}
        edit_track.apply(o, pts)
        self.assertTrue(KF.keyed(o, ("x", "y")))
        self.assertAlmostEqual(.45, KF.apply_layer(o, .5)["x"], places=3)
        edit_track.move(o, .1, -.05)                                           # keo lop dang bam: ca duong doi theo
        self.assertAlmostEqual(.55, KF.apply_layer(o, .5)["x"], places=3)
        self.assertAlmostEqual(.25, KF.apply_layer(o, .5)["y"], places=3)
        self.assertAlmostEqual(.1, o["track"]["dx"])
        edit_track.clear(o)
        self.assertNotIn("track", o)
        self.assertFalse(KF.keyed(o, ("x", "y")))
        self.assertEqual([20, 100], [q["opacity"] for q in o["kf"]])

    def test_expr_many_points(self):
        o = {"kf": [{"t": i * .1, "x": (i % 7) / 10} for i in range(60)]}
        text = KF.expr(o, "x", "t")
        depth = worst = 0
        for c in text:
            depth += 1 if c == "(" else -1 if c == ")" else 0
            worst = max(worst, depth)
        self.assertLess(worst, 20)                                             # chia doi: khong long if() qua sau


@unittest.skipUnless(FF and cv2 is not None, "can ffmpeg va opencv")
class Follow(unittest.TestCase):
    def setUp(self):
        self.folder = Path(tempfile.mkdtemp(prefix="bam_"))
        self.addCleanup(shutil.rmtree, self.folder, True)

    def box(self, truth, i):
        return (truth[i][0], truth[i][1], 60 / W, 60 / H)

    def test_both_directions(self):
        truth = scene(self.folder / "v.mp4")
        path = edit_track.track(FF, project(self.folder / "v.mp4"), 2.0, 0.0, 4.0, self.box(truth, 60))
        self.assertLess(path[0][0], .05)
        self.assertGreater(path[-1][0], 3.9)
        self.assertLess(error(path, truth, lambda t: True), 6)

    def test_found_again_after_wall(self):
        truth = scene(self.folder / "v.mp4", wall=(300, 370))
        path = edit_track.track(FF, project(self.folder / "v.mp4"), 0.0, 0.0, 4.0, self.box(truth, 0))
        self.assertLess(error(path, truth, lambda t: t > 3.0), 8)              # ra khoi cot chan thi bam lai dung vat

    def test_export_blur_follows(self):
        truth = scene(self.folder / "v.mp4")
        p = project(self.folder / "v.mp4")
        path = edit_track.track(FF, p, 0.0, 0.0, 4.0, self.box(truth, 0))
        layer = {"kind": "blur", "start": 0.0, "end": 4.0, "x": truth[0][0], "y": truth[0][1], "w": .16, "h": .28, "strength": 20}
        edit_track.apply(layer, edit_track.layer_points(path, 0.0, 0.0, 4.0, layer["x"], layer["y"]))
        p["layers"] = [layer]
        out = self.folder / "o.mp4"
        core.render(FF, p, out, auto=False, opts=None)
        cap = cv2.VideoCapture(str(out))
        for i in (15, 60, 105):
            cap.set(cv2.CAP_PROP_POS_FRAMES, i)
            ok, frame = cap.read()
            self.assertTrue(ok)
            x, y = int(truth[i][0] * 1280), int(truth[i][1] * 720)
            patch = cv2.cvtColor(frame[y - 40:y + 40, x - 40:x + 40], cv2.COLOR_BGR2GRAY)
            self.assertLess(np.abs(cv2.Laplacian(patch, cv2.CV_32F)).mean(), 2.0)       # vat nam trong vung mo
        cap.release()


if __name__ == "__main__":
    unittest.main()
