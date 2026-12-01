# -*- coding: utf-8 -*-
"""Do loi 'An error occured while opening <duong dan co dau>/0001.mp3 with libmediainfo' tren macOS.
Chay: python probe_mediainfo.py   (cha) -> goi lai chinh no (con) voi moi truong sach (khong LANG/LC_*) nhu khi mo app bang Finder."""
import os, subprocess, sys, unicodedata, wave

NAME = "tải xuống gemini dịch xong (Auto Studio)"


def make(path):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    w = wave.open(path, "wb"); w.setnchannels(1); w.setsampwidth(2); w.setframerate(16000); w.writeframes(b"\x00\x00" * 16000); w.close()


def child(mode, path):
    import pymediainfo
    if mode == "locale":
        import locale
        for loc in ("en_US.UTF-8", "C.UTF-8", "UTF-8"):
            try:
                locale.setlocale(locale.LC_CTYPE, loc); break
            except locale.Error:
                continue
    try:
        if mode == "fileobj":
            with open(path, "rb") as fh:
                mi = pymediainfo.MediaInfo.parse(fh)
        else:
            mi = pymediainfo.MediaInfo.parse(path)
        print("OK   audio_tracks=%d duration=%s" % (len(mi.audio_tracks), mi.audio_tracks[0].duration if mi.audio_tracks else None))
    except Exception as e:
        print("FAIL %s" % str(e)[:120])


if len(sys.argv) > 2:
    child(sys.argv[1], sys.argv[2]); sys.exit(0)

import pymediainfo
print("pymediainfo", getattr(pymediainfo, "__version__", "?"), "| python", sys.version.split()[0], "| platform", sys.platform)
base = os.path.join(os.path.expanduser("~"), "probe_mi")
real = os.path.join(base, unicodedata.normalize("NFC", NAME), "clips", "0001.wav")
make(real)
make(os.path.join(base, "plain", "clips", "0001.wav"))
paths = {"ascii": os.path.join(base, "plain", "clips", "0001.wav"),
         "nfc": os.path.join(base, unicodedata.normalize("NFC", NAME), "clips", "0001.wav"),
         "nfd": os.path.join(base, unicodedata.normalize("NFD", NAME), "clips", "0001.wav")}
clean = {"PATH": os.environ.get("PATH", ""), "HOME": os.path.expanduser("~")}
for envname, env in (("khong LANG (mo bang Finder)", clean), ("LANG=en_US.UTF-8", dict(clean, LANG="en_US.UTF-8", LC_ALL="en_US.UTF-8"))):
    print("\n== moi truong:", envname)
    for mode in ("plain", "locale", "fileobj"):
        for k, p in paths.items():
            r = subprocess.run([sys.executable, os.path.abspath(__file__), mode, p], env=env, capture_output=True, text=True, timeout=60)
            print("%-8s %-6s %s" % (mode, k, (r.stdout.strip() or r.stderr.strip()[-160:])))
