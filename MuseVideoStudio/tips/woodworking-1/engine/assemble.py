"""Join the rendered chunks, check every segment has all its frames, and add the soundtrack.

python assemble.py CHUNKDIR MIX.wav OUT.mp4
"""
import glob
import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import farm

chunks, mix, out = sys.argv[1:4]


def count(path):
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v", "-show_entries", "stream=nb_frames",
                        "-of", "csv=p=0", path], capture_output=True, text=True, check=True)
    return int(r.stdout.strip())


files = []
total = 0
problems = 0
for name in farm.SEGS:
    want = farm.nframes(name)
    part = sorted(glob.glob(os.path.join(chunks, name + "_*.mp4")))
    have = sum(count(p) for p in part)
    print(name, have, "of", want, flush=True)
    if have != want:
        problems += 1
    files += part
    total += want
if problems:
    sys.exit("segments are incomplete")
lst = out + ".txt"
with open(lst, "w") as f:
    for p in files:
        f.write("file '%s'\n" % os.path.abspath(p))
subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", lst, "-i", mix, "-map",
                "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart",
                "-shortest", "-metadata", "title=10 Woodworking Tricks", out], check=True)
print("wrote", out, "%.1f s" % (total / farm.FPS))
