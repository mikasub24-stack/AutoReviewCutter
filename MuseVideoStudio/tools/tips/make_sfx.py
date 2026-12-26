#!/usr/bin/env python3
"""Cắt tiếng xưởng mộc (bản thu thật, CC0 từ OpenGameArt) vào assets/sfx/wood và ghi nguồn.

Chạy:  python3 make_sfx.py <thư mục có z9 và z11>
  z9  = git clone https://github.com/zuujis-cc0/opengameart-sound-effect-9   (pencil-sounds)
  z11 = git clone https://github.com/zuujis-cc0/opengameart-sound-effect-11  (68-workshop-sounds, tinysized, bell-dingschimes)
"""
import json, os, subprocess, sys, wave

SRC = sys.argv[1]
APP = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..')
OUT = os.path.join(APP, 'assets', 'sfx', 'wood')
W = 'z11/68-workshop-sounds/workshop/workshop/workshop - '
LIBS = {
    'shop': ('68 Workshop Sounds by bart', 'https://opengameart.org/content/68-workshop-sounds'),
    'saw': ('Fantasy Sound Effects (Tinysized SFX) by Vehicle', 'https://opengameart.org/content/fantasy-sound-effects-tinysized-sfx'),
    'pencil': ('Pencil Sounds (damsur, NachtmahrTV)', 'https://opengameart.org/node/132692'),
    'bell': ('Bell dings/chimes by PWL', 'https://opengameart.org/node/53288'),
}
# (tên, nguồn, lib, bắt đầu, độ dài, đỉnh dB, bộ lọc thêm)
CUTS = [
    ('ting', 'z11/bell-dingschimes/bell_ding2.wav', 'bell', 0.06, 1.25, -3, ''),
    ('hammer_1', W + 'metal hammering.wav', 'shop', 0.31, 0.30, -3, ''),
    ('hammer_2', W + 'metal hammering.wav', 'shop', 0.70, 0.30, -3, ''),
    ('hammer_3', W + 'metal hammering.wav', 'shop', 1.07, 0.30, -3, ''),
    ('knock_1', W + 'wood on wood thuds.wav', 'shop', 0.37, 0.45, -3, ''),
    ('knock_2', W + 'wood on wood thuds.wav', 'shop', 2.00, 0.45, -3, ''),
    ('knock_3', W + 'wood hammering.wav', 'shop', 0.21, 0.34, -3, ''),
    ('wrong', W + 'wood on wood thuds.wav', 'shop', 5.81, 0.45, -3, 'asetrate=48000*0.68,aresample=48000'),
    ('saw', 'z11/fantasy-sound-effects-tinysized-sfx/tinysized/sfx-cc0/handsaw-sawing-wood-01.wav', 'saw', 0.95, 4.6, -4, ''),
    ('drill', W + 'drill4.wav', 'shop', 0.55, 3.2, -6, ''),
    ('pencil', 'z9/pencil-sounds/pencil/flac/pencil_write.flac', 'pencil', 0.0, 1.42, -6, ''),
    ('sand', 'z9/pencil-sounds/pencil/flac/pencil_erase.flac', 'pencil', 0.0, 1.14, -6, 'asetrate=48000*0.82,aresample=48000'),
]

def ff(*a):
    return subprocess.run(['ffmpeg', '-hide_banner', '-nostdin', '-y', *a], check=True, capture_output=True, text=True)

def main():
    os.makedirs(OUT, exist_ok=True)
    rows = []
    for name, src, lib, start, dur, peak, extra in CUTS:
        source = os.path.join(SRC, src)
        chain = ['aformat=channel_layouts=mono', 'aresample=48000', f'atrim={start}:{start + dur}', 'asetpts=PTS-STARTPTS']
        if extra:
            chain.append(extra)
        tmp = os.path.join(OUT, name + '.tmp.wav')
        ff('-i', source, '-af', ','.join(chain), '-c:a', 'pcm_s16le', tmp)
        err = subprocess.run(['ffmpeg', '-hide_banner', '-nostdin', '-i', tmp, '-af', 'volumedetect', '-f', 'null', '-'], capture_output=True, text=True).stderr
        top = float(err.split('max_volume:')[1].split('dB')[0])
        with wave.open(tmp) as w:
            seconds = w.getnframes() / w.getframerate()
        out = os.path.join(OUT, name + '.wav')
        ff('-i', tmp, '-af', f'volume={peak - top:.2f}dB,afade=t=in:d=0.005,afade=t=out:st={max(0, seconds - 0.06):.3f}:d=0.06', '-c:a', 'pcm_s16le', out)
        os.remove(tmp)
        rows.append({'file': f'wood/{name}.wav', 'seconds': round(seconds, 2), 'lib': LIBS[lib][0], 'page': LIBS[lib][1], 'license': 'CC0 1.0'})
    index = os.path.join(APP, 'assets', 'sfx', 'NGUON-VA-GIAY-PHEP.json')
    with open(index, encoding='utf-8') as f:
        text = f.read()
    keep = [r for r in json.loads(text) if not r['file'].startswith('wood/')]
    with open(index, 'w', encoding='utf-8') as f:
        f.write(json.dumps(keep + rows, ensure_ascii=False, indent=1) + ('\n' if text.endswith('\n') else ''))
    for r in rows:
        print(r['file'], r['seconds'])

main()
