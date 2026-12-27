"""One trick as a 9:16 Short: python shorts.py OUTDIR WORKERS tipNN [sheet.png u ...]

The picture is the wide video's scene turned a quarter turn (see scene.VERT), with its own small framing
moves. A Short opens on the finished joint, under the line that says what the trick solves, then steps
back to the start while the same sentence is still being spoken.
"""
import os
import sys
from multiprocessing import Pool

os.environ["VERTICAL"] = "1"
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import farm  # noqa: E402
from common import seg  # noqa: E402

FPS = farm.FPS
TEASE = 2.2                                                     # seconds of finished joint at the start

# per trick: film time where the Short's sound starts, the headline, and (zoom, shift right, shift down)
SHORTS = {
    "tip01": {"start": 2.0, "title": "TRIM AROUND\nA PIPE BOX",
              "frame": {"intro": (0.88, 40, 0), "math": (0.95, 0, -130)}},
    "tip02": {"start": 1.9, "title": "ANY CORNER,\nNO PROTRACTOR",
              "frame": {"intro": (1.45, 0, -40), "dots": (1.0, 0, -80), "join": (0.92, -90, 0), "x": (0.95, -150, 0),
                        "cut": (0.9, -240, 70)}},
    "tip03": {"start": 2.15, "title": "FIT A SHELF TO\nA WAVY WALL",
              "frame": {"touch": (1.0, 0, -110), "trace": (1.0, 0, 0, -26), "x": (1.0, -110, 0), "result": (1.0, 0, 0, -26)}},
    "tip04": {"start": 2.15, "title": "FIND THE CENTER\nOF ANY CIRCLE",
              "tease": ("spin", 9.2), "frame": {}},
    "tip05": {"start": 2.2, "title": "SLATS SPACED\nPERFECTLY",
              "frame": {"plumb": (1.0, -110, 0), "place": (0.95, 60, 0)}},
    "tip06": {"start": 2.2, "title": "IS IT SQUARE?\nUSE 3-4-5",
              "frame": {"m30": (0.86, 0, 0), "adjust": (0.92, 0, 60)}},
    "tip07": {"start": 1.95, "title": "DRAW AN OVAL\nWITH STRING",
              "frame": {"axes": (0.85, -40, 0)}},
    "tip08": {"start": 2.05, "title": "A FLUSH\nCROSS JOINT",
              "frame": {"saw": (0.93, -60, 0), "chisel": (0.93, 60, 0), "result": (0.92, -40, 0)}},
    "tip09": {"start": 2.1, "title": "STOP A CRACK\nWITH A BOW TIE",
              "frame": {"intro": (1.0, 0, 260), "key": (0.92, -60, 0), "chisel": (0.82, 0, 60)}},
    "tip10": {"start": 2.9, "title": "BEND SOLID WOOD\nAROUND A CURVE",
              "frame": {"wrap:0.66-0.86": (1.0, 170, 0)}},
}


import script  # noqa: E402
if script.GEN is not None:                       # tricks Muse wrote: sound starts after "Trick number N."
    from common import vo_duration
    SHORTS = {}
    for _t in script.TIPS:
        _say = _t["beats"][0][2]
        _start = 0.9 + 0.15 + (vo_duration(_say[0]) + 0.28 if len(_say) > 1 else 0.0) - 0.12
        SHORTS["tip%02d" % _t["n"]] = {"start": round(_start, 2), "title": str(_t["spec"].get("short") or _t["title"]).upper(),
                                        "frame": {}}


def length(name):
    return farm.warp(name).total - SHORTS[name]["start"]


def nframes(name):
    return int(round(length(name) * FPS))


def reframe(cam, sc, name, ts):
    """Small moves of the tall frame for the steps that need them, eased in and out."""
    import math
    zoom, sx, sy, turn = 1.0, 0.0, 0.0, 0.0
    for key, (z, x, y, *az) in SHORTS[name]["frame"].items():
        key, _, part = key.partition(":")                # "beat" or "beat:0.6-1.0", a stretch of the beat
        b = sc.S[key]
        fa, fb = (float(v) for v in part.split("-")) if part else (0.0, 1.0)
        t0, t1 = b.t0 + (b.t1 - b.t0) * fa, b.t0 + (b.t1 - b.t0) * fb
        w = seg(ts, t0 - 0.3, t0 + 0.4) * (1 - seg(ts, t1 - 0.4, t1 + 0.3))
        zoom += (z - 1) * w
        sx += x * w
        sy += y * w
        turn += (az[0] if az else 0.0) * w              # walk the view round, off a wall that would block it
    from scene import Camera, ZOOM
    fov = 2 * math.degrees(math.atan(math.tan(math.radians(cam.fov) * 0.5) / zoom))
    # the camera takes its shift in wide-frame terms: tall (x, y) is wide (y, -x)
    shift = (cam.shift[0] + sy / ZOOM, cam.shift[1] - sx / ZOOM)
    return Camera(cam.target, cam.dist, cam.tilt, cam.azim + turn, fov, shift, cam.roll)


def frame(name, i, n):
    import overlay
    from scene import render
    sc = farm.scene(name)
    u = i / FPS
    info = SHORTS[name]
    wipes = [("wipe", 0.5 + (u - TEASE) / 0.34, None)] if abs(u - TEASE) < 0.17 else []
    if u < TEASE:
        beat, off = info.get("tease", ("result", 1.3))       # the finished job, shown first
        ts = sc.S[beat].t0 + off + u
        objs, cam, _ = sc.frame(ts)
        import math
        from scene import Camera
        push = 1.0 + 0.10 * u / TEASE
        cam = Camera(cam.target, cam.dist, cam.tilt, cam.azim,
                     2 * math.degrees(math.atan(math.tan(math.radians(cam.fov) * 0.5) / push)), cam.shift, cam.roll)
        a = seg(u, 0.0, 0.18)
        ov = [("big", info["title"], 360, 96, overlay.WHITE, a, 1.0 + 0.2 * (1 - a))] + wipes
    else:
        ts = farm.warp(name).to_scene(info["start"] + u)
        objs, cam, ov = sc.frame(ts)
        cam = reframe(cam, sc, name, ts)
        ov = list(ov) + wipes
    img = render(objs, cam, sc.light)
    return overlay.draw(img, ov, cam)


def chunk(task):
    name, k, start, end, n, out = task
    path = os.path.join(out, "%s_%03d.mp4" % (name, k))
    if os.path.exists(path):
        return k
    tmp = path + ".part"
    p = farm.encoder(tmp, "1080x1920")
    for i in range(start, end):
        p.stdin.write(frame(name, i, n).tobytes())
    p.stdin.close()
    if p.wait() != 0:
        raise RuntimeError("ffmpeg failed on " + path)
    os.rename(tmp, path)
    print("chunk %s %d done" % (name, k), flush=True)
    return k


if __name__ == "__main__":
    out, workers, name = sys.argv[1], int(sys.argv[2]), sys.argv[3]
    n = nframes(name)
    if len(sys.argv) > 4:                                        # contact sheet of chosen moments
        from PIL import Image
        us = [float(x) for x in sys.argv[5:]]
        W = Image.new("RGB", (548 * len(us), 960))
        for k, u in enumerate(us):
            W.paste(Image.fromarray(frame(name, int(u * FPS), n)).resize((540, 960), Image.LANCZOS), (548 * k, 0))
        W.save(sys.argv[4])
        sys.exit()
    os.makedirs(out, exist_ok=True)
    print("short", name, n, "frames", flush=True)
    with Pool(workers) as pool:
        pool.map(chunk, [(name, k, s, min(n, s + farm.CHUNK), n, out) for k, s in enumerate(range(0, n, farm.CHUNK))],
                 chunksize=1)
    print("done", flush=True)
