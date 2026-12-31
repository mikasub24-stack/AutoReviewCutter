"""Cold open: the best moments of the ten tricks, cut fast under the hook narration."""
import importlib

from scene import Camera, render
import overlay
from common import tip_scene, Schedule, seg, pulse, ease, ease_out, clamp01
from film import setup
from script import HOOK

# (tip, beat, seconds into the beat)
CLIPS = {
    "h1": [(2, "result", 3.0), (4, "spin", 7.0), (7, "result", 3.2), (8, "result", 4.5), (5, "result", 4.0),
           (9, "result", 1.6)],
    "h2": [(4, "join", 2.4), (8, "saw", 3.0), (9, "chisel", 1.1), (3, "cut", 3.0)],
    "h3": [(10, "wrap", 6.0)],
}

TEXT = {"big": "10 WOODWORKING\nTRICKS", "words": ["A PEN", "A SAW", "SMART IDEAS"], "teaser": "#10",
        "teaserText": "BENDING SOLID WOOD"}

import script  # noqa: E402
if script.GEN is not None:                       # tricks Muse wrote: clips of their own finished jobs
    _n = len(script.TIPS)

    def _mid(i):
        beats = [b[0] for b in script.TIPS[i - 1]["beats"]]
        return beats[len(beats) // 2] if len(beats) > 2 else "result"

    CLIPS = {"h1": [(1 + k % _n, "result", 2.2) for k in range(min(6, max(3, _n)))],
             "h2": [(1 + (k + 1) % _n, _mid(1 + (k + 1) % _n), 1.4) for k in range(4)],
             "h3": [(_n, "result", 1.2)]}
    for _key in ("h1", "h3"):                    # sửa nhà / lắp ống: lấy đúng lúc đã xong, nước đang chảy, đèn đã sáng
        CLIPS[_key] = [(i, beat, 5.0 if script.TIPS[i - 1]["spec"].get("repair") else 3.6 if script.TIPS[i - 1]["spec"].get("place") else off)
                       for i, beat, off in CLIPS[_key]]
    TEXT.update({k: v for k, v in (script.GEN.get("hookText") or {}).items() if v})

    def _moment(word):                           # chữ nào thì quay đúng lúc đang làm việc đó
        w = str(word).upper()
        for keys, name in ((("SQUARE",), "square"), (("PEN", "MARK", "LINE"), "mark"), (("SAW", "CUT"), "cut"),
                           (("TAPE", "MEASURE", "RULE"), "measure"), (("GLUE",), "fix")):
            if any(k in w for k in keys):
                return "@" + name
        return "@fit"

    if all(t_["spec"].get("fit") for t_ in script.TIPS):
        _words = (list(TEXT["words"]) + ["", "", ""])[:3]
        _wants = [_moment(_words[0]), _moment(_words[1]), _moment(_words[2]), "@cut"]
        CLIPS["h2"] = [(1 + (k + 1) % _n, want, 0.0) for k, want in enumerate(_wants)]


def clip_start(sc, beat, off):
    """Giờ (trong cảnh) mà một đoạn cắt của phần mở đầu bắt đầu; «@tên» là mốc cảnh mẹo mộc ghi sẵn."""
    if beat.startswith("@"):
        return sc.moments[beat[1:]] - 0.4 + off
    return sc.S[beat].t0 + off


class Hook:
    def __init__(self):
        setup()
        data = {"beats": [(k, None, [text]) for k, text in HOOK]}
        self.S = Schedule(data, minimum={"h1": 4.4, "h2": 4.0, "h3": 4.6}, lead=0.25)
        self.total = self.S.total - 0.4
        self.scenes = {}
        self.sfx = []
        for key, clips in CLIPS.items():
            b = self.S[key]
            t0 = 0.0 if key == "h1" else b.t0
            step = (b.t1 - t0) / len(clips)
            for i, (n, beat, off) in enumerate(clips):
                self.sfx.append((t0 + i * step, "whoosh", 0.35))

    def scene(self, n):
        if n not in self.scenes:
            sc = tip_scene("tip%02d" % n)
            self.scenes[n] = sc
        return self.scenes[n]

    def image(self, t):
        key = "h1" if t < self.S["h2"].t0 else ("h2" if t < self.S["h3"].t0 else "h3")
        b = self.S[key]
        t0 = 0.0 if key == "h1" else b.t0
        clips = CLIPS[key]
        t1 = b.t1 if key != "h3" else self.total
        step = (t1 - t0) / len(clips)
        i = max(0, min(len(clips) - 1, int((t - t0) / step)))
        n, beat, off = clips[i]
        sc = self.scene(n)
        local = t - t0 - i * step
        ts = clip_start(sc, beat, off) + local
        objs, cam, _ = sc.frame(ts)
        u = local / step
        push = 1.0 - 0.07 * u if key != "h3" else 1.04 - 0.08 * u
        cam = Camera(cam.target, cam.dist * push, cam.tilt, cam.azim + 3.0 * (u - 0.5), cam.fov, cam.shift, cam.roll)
        img = render(objs, cam, sc.light)
        ov = []
        if key == "h1":
            a = seg(t, 0.15, 0.55) * (1 - seg(t, b.t1 - 0.25, b.t1))
            ov.append(("big", TEXT["big"], 790, 150, overlay.WHITE, a, 1.0 + 0.25 * (1 - a)))
        elif key == "h2":
            for word, first, n_clips in zip((list(TEXT["words"]) + ["", "", ""])[:3], (0, 1, 2), (1, 1, 2)):
                if not word:
                    continue
                a = pulse(t, t0 + first * step + 0.05, t0 + (first + n_clips) * step, 0.12)
                if a:
                    ov.append(("big", word, 900, 130, overlay.ACCENT, a, 1.0 + 0.2 * (1 - a)))
        else:
            a = seg(t, b.t0 + 0.3, b.t0 + 0.7)
            ov.append(("big", TEXT["teaser"], 170, 190, overlay.ACCENT, a, 1.0 + 0.3 * (1 - a)))
            a = seg(t, b.t0 + 1.6, b.t0 + 2.0)
            ov.append(("big", TEXT["teaserText"], 920, 110, overlay.WHITE, a, 1.0 + 0.2 * (1 - a)))
        return overlay.draw(img, ov, cam)


def build():
    return Hook()
