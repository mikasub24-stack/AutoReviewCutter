"""Render the film in resumable chunks: python farm.py OUTDIR WORKERS [segment ...]

Frames that are identical to ones in an earlier render are copied from it (set OLD=thatdir).

A chunk that already exists is skipped, so the run can be stopped and started again, and a single
tip is re-rendered by deleting its chunks.
"""
import importlib
import json
import os
import subprocess
import sys
import time
from multiprocessing import Pool, TimeoutError as NotYet, Value

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

from warp import Warp

FPS = 30
import script  # noqa: E402
from common import tip_scene  # noqa: E402
SEGS = ["hook"] + ["tip%02d" % t["n"] for t in script.TIPS] + ["outro"]
CHUNK = 240
WIPE = 9

OLD = os.environ.get("OLD")
SWS = "flags=accurate_rnd+full_chroma_int+full_chroma_inp"      # exact colour both ways
CHANGED = json.load(open(os.environ["CHANGED"])) if os.environ.get("CHANGED") else {}
_cache = {}
_warps = {}


def scene(name):
    if name not in _cache:
        while len(_cache) > 1:
            _cache.pop(next(iter(_cache)))
        _cache[name] = tip_scene(name)
    return _cache[name]


def warp(name):
    if name not in _warps:
        _warps[name] = Warp(name, scene(name))
    return _warps[name]


def nframes(name):
    return int(round(warp(name).total * FPS))


class OldFrames:
    """Frames of the earlier, unslowed render, read in order from its chunks."""

    def __init__(self):
        self.proc = None
        self.key = None
        self.pos = 0

    def get(self, name, j):
        k, r = divmod(j, CHUNK)
        path = os.path.join(OLD, "%s_%03d.mp4" % (name, k))
        if not os.path.exists(path):
            return None
        if self.key != path or r < self.pos:
            self.close()
            self.proc = subprocess.Popen(
                ["ffmpeg", "-loglevel", "error", "-threads", "1", "-i", path, "-vf",
                 "scale=in_color_matrix=bt709:in_range=tv:" + SWS + ",format=rgb24", "-f", "rawvideo", "-"], stdout=subprocess.PIPE)
            self.key, self.pos = path, 0
        size = 1920 * 1080 * 3
        while self.pos <= r:
            data = self.proc.stdout.read(size)
            if len(data) < size:
                self.close()
                return None
            self.pos += 1
        return data

    def close(self):
        if self.proc:
            self.proc.kill()
            self.proc.wait()
        self.proc, self.key, self.pos = None, None, 0


def reusable(name, i, n):
    """Index of the old frame that shows exactly what frame i must show, or None."""
    if not OLD or name == "hook":              # the montage shows the saw
        return None
    if any(abs(i - f) <= 3 for f in CHANGED.get(name) or ()):
        return None                             # this frame shows a tool that was rebuilt since
    x = warp(name).to_scene(i / FPS) * FPS
    j = int(round(x))
    old_n = int(round(scene(name).total * FPS))
    if abs(x - j) > 0.01 or j >= old_n:
        return None
    if (i < WIPE or j < WIPE) and i != j:
        return None
    if (i >= n - WIPE or j >= old_n - WIPE) and n - i != old_n - j:
        return None
    return j


def wipe_items(name, i, n):
    """The slanted panel that carries one segment into the next."""
    k = SEGS.index(name)
    out = []
    if k > 0 and i < WIPE:
        num = k if name.startswith("tip") else None
        out.append(("wipe", 0.5 + 0.5 * (i + 0.5) / WIPE, num))
    if k < len(SEGS) - 1 and i >= n - WIPE:
        nxt = SEGS[k + 1]
        num = k + 1 if nxt.startswith("tip") else None
        out.append(("wipe", 0.5 * (i - (n - WIPE) + 0.5) / WIPE, num))
    return out


def frame(name, i, n):
    import overlay
    from scene import render
    sc = scene(name)
    t = warp(name).to_scene(i / FPS)
    wipes = wipe_items(name, i, n)
    if hasattr(sc, "image"):
        img = sc.image(t)
        return overlay.draw(img.copy(), wipes, None) if wipes else img
    objs, cam, ov = sc.frame(t)
    img = render(objs, cam, sc.light)
    return overlay.draw(img, list(ov) + wipes, cam)


def encoder(path, size="1920x1080"):
    return subprocess.Popen(
        ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", size, "-r",
         str(FPS), "-i", "-", "-vf", "scale=out_color_matrix=bt709:out_range=tv:" + SWS + ",format=yuv420p", "-c:v", "libx264",
         "-preset", "medium", "-crf", "18", "-threads", "1", "-colorspace", "bt709", "-color_primaries", "bt709",
         "-color_trc", "bt709", "-color_range", "tv", "-f", "mp4", path], stdin=subprocess.PIPE)


_done = None          # frames finished by all workers, shared so progress counts frames, not whole chunks


def share(counter):
    global _done
    _done = counter


def tick(frames=1):
    if _done is not None:
        with _done.get_lock():
            _done.value += frames


def run(workers, work, tasks, total, note):
    """Run the chunks in a pool, printing "(done/total, ...)" every few seconds."""
    counter = Value("l", 0)
    t0, shown = time.time(), -1
    with Pool(workers, initializer=share, initargs=(counter,)) as pool:
        results = pool.imap_unordered(work, tasks, chunksize=1)
        left = len(tasks)
        while left:
            try:
                note(results.next(timeout=5))
                left -= 1
            except NotYet:
                pass
            done = min(total, counter.value)
            if done != shown:
                shown = done
                print("progress  (%d/%d, %.0f min elapsed)" % (done, total, (time.time() - t0) / 60), flush=True)


def chunk(task):
    name, k, start, end, n, out = task
    path = os.path.join(out, "%s_%03d.mp4" % (name, k))
    if os.path.exists(path):
        tick(end - start)
        return name, k, 0, 0.0
    t = time.time()
    tmp = path + ".part"
    p = encoder(tmp)
    old = OldFrames()
    copied = 0
    for i in range(start, end):
        j = reusable(name, i, n)
        data = old.get(name, j) if j is not None else None
        if data is None:
            data = frame(name, i, n).tobytes()
        else:
            copied += 1
        p.stdin.write(data)
        tick()
    old.close()
    p.stdin.close()
    if p.wait() != 0:
        raise RuntimeError("ffmpeg failed on " + path)
    os.rename(tmp, path)
    if copied:
        print("  %s %d: %d frames copied" % (name, k, copied), flush=True)
    return name, k, end - start, time.time() - t


def plan(segs, out):
    """Chunk list for the segments (their length comes from a quick build of each)."""
    tasks = []
    for name in segs:
        n = nframes(name)
        for k, start in enumerate(range(0, n, CHUNK)):
            tasks.append((name, k, start, min(n, start + CHUNK), n, out))
        print("plan", name, n, "frames", flush=True)
    return tasks


if __name__ == "__main__":
    out = sys.argv[1]
    workers = int(sys.argv[2])
    segs = sys.argv[3:] or SEGS
    os.makedirs(out, exist_ok=True)
    tasks = plan(segs, out)
    total = sum(t[3] - t[2] for t in tasks)

    def note(result):
        name, k, frames, secs = result
        if frames:
            print("chunk %s %d  %d frames  %.0fs" % (name, k, frames, secs), flush=True)

    run(workers, chunk, tasks, total, note)
    print("done", flush=True)
