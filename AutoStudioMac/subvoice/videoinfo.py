# -*- coding: utf-8 -*-
"""Thong tin video + tach phu de MEM bang ffmpeg (khong can numpy/OCR nen giao dien nap duoc ngay)."""
import os, re, subprocess, threading, time

from . import ffmpeg_dl as fd
from .store import Cancelled, Fatal

NOWIN = fd.NOWIN
BITMAP_SUBS = ("hdmv_pgs_subtitle", "dvd_subtitle", "dvb_subtitle", "xsub", "pgssub", "dvdsub", "dvbsub")


def ffmpeg():
    p = fd.find_ffmpeg()
    if not p:
        raise Fatal("Chưa có ffmpeg. Bấm nút tải ffmpeg (chỉ tải 1 lần) hoặc đặt ffmpeg.exe cạnh chương trình.")
    return p


def _run(cmd, cancel=None, timeout=None):
    """Chay lenh, tra ve (returncode, stdout bytes, stderr bytes). Dung ngay khi cancel()."""
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, stdin=subprocess.DEVNULL, creationflags=NOWIN)
    box = {}

    def comm():
        box["r"] = p.communicate()
    t = threading.Thread(target=comm, daemon=True)
    t.start()
    t0 = time.time()
    while t.is_alive():
        t.join(0.1)
        if (cancel and cancel()) or (timeout and time.time() - t0 > timeout):
            try:
                p.kill()
            except Exception:
                pass
            t.join(5)
            if cancel and cancel():
                raise Cancelled("Đã dừng")
            raise Fatal("ffmpeg chạy quá lâu, đã dừng.")
    out, err = box.get("r", (b"", b""))
    return p.returncode, out, err


_RE_DUR = re.compile(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)")
_RE_VID = re.compile(r"Stream #\d+:\d+[^\n]*?Video:[^\n]*?\b(\d{2,5})x(\d{2,5})\b[^\n]*")
_RE_FPS = re.compile(r"([\d.]+)\s*fps")
_RE_SUB = re.compile(r"Stream #\d+:(\d+)(?:\((\w+)\))?[^\n]*?:\s*Subtitle:\s*([\w_]+)")


def probe(video, cancel=None):
    """-> dict(duration, w, h, fps, has_audio, subs=[{n, index, lang, codec, bitmap}])."""
    if not os.path.isfile(video):
        raise Fatal("Không thấy tệp video: %s" % video)
    rc, out, err = _run([ffmpeg(), "-hide_banner", "-nostdin", "-i", video], cancel, timeout=60)
    t = err.decode("utf-8", "ignore")
    m = _RE_DUR.search(t)
    dur = (int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3))) if m else 0.0
    mv = _RE_VID.search(t)
    if not mv:
        raise Fatal("Tệp này không có hình (hoặc ffmpeg không đọc được): %s" % os.path.basename(video))
    w, h = int(mv.group(1)), int(mv.group(2))
    mf = _RE_FPS.search(mv.group(0))
    fps = float(mf.group(1)) if mf else 25.0
    subs = []
    for i, ms in enumerate(_RE_SUB.finditer(t)):
        codec = ms.group(3).lower()
        subs.append(dict(n=i, index=int(ms.group(1)), lang=(ms.group(2) or "").lower(), codec=codec, bitmap=codec in BITMAP_SUBS))
    return dict(duration=dur, w=w, h=h, fps=fps, has_audio=("Audio:" in t), subs=subs)


# =============================================================== sub MEM (luong phu de co san trong tep)
def out_srt_path(video, suffix=""):
    """<thu muc video>/<ten video><suffix>.srt  — luon nam canh video."""
    base = os.path.splitext(video)[0]
    return base + suffix + ".srt"


def extract_soft(video, sub, cancel=None, suffix=None):
    """Tach luong phu de mem (dang chu) ra .srt canh video. sub: phan tu cua probe()['subs']. Tra ve duong dan."""
    if sub.get("bitmap"):
        raise Fatal("Luồng phụ đề này là dạng ẢNH (%s), không tách thành chữ được — hãy dùng chế độ quét chữ cứng (OCR)." % sub["codec"])
    if suffix is None:
        suffix = ("." + sub["lang"]) if sub.get("lang") and sub["lang"] not in ("und",) else ""
    dst = out_srt_path(video, suffix)
    tmp = dst + ".tmp.srt"
    rc, out, err = _run([ffmpeg(), "-y", "-nostdin", "-v", "error", "-i", video, "-map", "0:%d" % sub["index"], "-c:s", "srt", tmp], cancel, timeout=600)
    if rc != 0 or not os.path.isfile(tmp) or os.path.getsize(tmp) < 10:
        try:
            os.remove(tmp)
        except OSError:
            pass
        raise Fatal("ffmpeg không tách được phụ đề: %s" % err.decode("utf-8", "ignore")[-300:])
    os.replace(tmp, dst)                                          # quet/tach lai thi GHI DE thanh 1 ban duy nhat
    return dst
