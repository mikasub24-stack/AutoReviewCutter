"""Unhurried pacing: the working steps play slower, narration keeps its natural speed.

A scene is written on its own clock. Inside the beats listed here the film shows that clock slowed
by the given factor, so each action unfolds at a pace a viewer can copy at the bench. The extra time
of every slowed beat is a whole number of frames, so all other frames stay exactly as before.
"""
import numpy as np

FPS = 30

FACTORS = {
    "tip01": {"mark": 1.1, "cut": 1.3, "swap": 1.1, "fix": 1.2},
    "tip02": {"lay1": 1.1, "lay2": 1.1, "join": 1.15, "x": 1.15, "cut": 1.35, "fit": 1.1},
    "tip03": {"trace": 1.25, "x": 1.1, "cut": 1.35},
    "tip04": {"marks": 1.15, "join": 1.1, "again": 1.25},
    "tip05": {"cut": 1.6, "ticks": 1.15, "plumb": 1.3, "place": 1.1},
    "tip06": {"glue": 1.1, "adjust": 1.2, "clamp": 1.15},
    "tip07": {"axes": 1.1, "trace": 1.15, "x": 1.2, "cut": 1.5},
    "tip08": {"x": 1.1, "saw": 1.45, "chisel": 1.35, "second": 1.7, "join": 1.2},
    "tip09": {"key": 1.2, "trace": 1.2, "chisel": 1.35, "glue": 1.15},
    "tip10": {"test": 1.1, "radius": 1.1, "slots": 1.6, "wrap": 1.25},
}


import script  # noqa: E402
if script.GEN is not None:                       # tricks Muse wrote: every working step a little slower
    FACTORS = {"tip%02d" % t["n"]: {b[0]: 1.15 for b in t["beats"] if b[0] not in ("intro", "result")} for t in script.TIPS}


class Warp:
    def __init__(self, name, sc):
        factors = FACTORS.get(name, {})
        scene, film = [0.0], [0.0]
        self.spans = []                    # (scene t0, scene t1, factor)

        def knot(ts, seconds):
            scene.append(ts)
            film.append(film[-1] + seconds)

        for key, b in (sc.S.beats.items() if factors else []):
            if b.t0 > scene[-1]:
                knot(b.t0, b.t0 - scene[-1])
            d = b.t1 - scene[-1]
            extra = round(d * (factors.get(key, 1.0) - 1.0) * FPS) / FPS
            self.spans.append((scene[-1], b.t1, (d + extra) / d))
            knot(b.t1, d + extra)
        if sc.total > scene[-1]:
            knot(sc.total, sc.total - scene[-1])
        self.scene, self.film = np.array(scene), np.array(film)
        self.total = film[-1]

    def to_film(self, ts):
        if ts >= self.scene[-1]:
            return float(self.film[-1] + ts - self.scene[-1])
        return float(np.interp(ts, self.scene, self.film))

    def to_scene(self, tf):
        return float(np.interp(tf, self.film, self.scene))

    def factor(self, ts):
        for a, b, f in self.spans:
            if a <= ts < b:
                return f
        return 1.0
