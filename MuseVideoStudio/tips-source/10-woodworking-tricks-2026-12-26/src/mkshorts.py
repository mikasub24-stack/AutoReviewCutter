"""python3 -I mkshorts.py tipNN ... : join a Short's chunks, give it its slice of the soundtrack, check it."""
import glob, os, subprocess, sys
sys.path.insert(0, '/home/user/tips-video/src')
os.environ["VERTICAL"] = "1"
import farm, shorts
OUT = '/mnt/project-files/tips-video/final/shorts'
NAMES = {"tip01": "trim-around-a-box", "tip02": "no-protractor", "tip03": "wavy-wall", "tip04": "circle-center",
         "tip05": "even-slats", "tip06": "3-4-5-square", "tip07": "oval-with-string", "tip08": "flush-cross-joint",
         "tip09": "butterfly-key", "tip10": "bend-solid-wood"}
os.makedirs(OUT, exist_ok=True)
for name in sys.argv[1:]:
    want = shorts.nframes(name)
    parts = sorted(glob.glob('/home/user/tips-video/chunks_s/%s_*.mp4' % name)) or \
        sorted(glob.glob('/mnt/project-files/tips-video/farm-split/shorts-chunks/%s_*.mp4' % name))
    seg = 0
    for s in farm.SEGS:
        if s == name:
            break
        seg += farm.nframes(s)
    start = seg / farm.FPS + shorts.SHORTS[name]["start"]
    dur = want / farm.FPS
    lst = '/tmp/s_%s.txt' % name
    open(lst, 'w').write(''.join("file '%s'\n" % p for p in parts))
    out = '/tmp/short-%s-%s.mp4' % (name[3:], NAMES[name])
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'concat', '-safe', '0', '-i', lst, '-ss', '%.3f' % start, '-t', '%.3f' % dur,
                    '-i', '/home/user/tips-video/mix4.wav', '-map', '0:v', '-map', '1:a', '-c:v', 'copy', '-af',
                    'afade=t=in:d=0.08,afade=t=out:st=%.3f:d=0.45' % (dur - 0.45), '-c:a', 'aac', '-b:a', '192k', '-movflags', '+faststart',
                    out], check=True)
    dec = subprocess.run(['ffmpeg', '-v', 'error', '-i', out, '-f', 'null', '-'], capture_output=True, text=True).stderr.strip()
    r = subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'v', '-show_entries', 'stream=nb_frames,width,height', '-of', 'csv=p=0', out],
                       capture_output=True, text=True).stdout.strip()
    v = subprocess.run(['ffmpeg', '-i', out, '-vn', '-af', 'volumedetect', '-f', 'null', '-'], capture_output=True, text=True).stderr
    vol = [l.split('] ')[1] for l in v.splitlines() if 'mean_volume' in l or 'max_volume' in l]
    print(name, len(parts), "parts", r, "want", want, "%.1fs" % dur, vol, "decode:", dec[:200] or "ok", flush=True)
    assert r.endswith(',%d' % want), "frame count"
    subprocess.run(['cp', out, OUT + '/'], check=True)
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', out, '-vf',
                    "select='eq(n\\,20)+eq(n\\,80)+not(mod(n+200\\,%d))',scale=216:384,tile=10x1" % max(1, want // 8), '-fps_mode', 'vfr',
                    '-frames:v', '1', '/home/user/tips-video/chk/v6/%s_short.png' % name], check=True)
