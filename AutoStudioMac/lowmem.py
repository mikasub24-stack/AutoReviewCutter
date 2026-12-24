# -*- coding: utf-8 -*-
"""Che do nhe cho may yeu (RAM 4 GB, khong co card NVIDIA / CUDA) — kieu «chế độ xem nhẹ (Proxy)» cua CatCut.
May CO CUDA: giu nguyen nhu cu (khong proxy, khong giam gi). May KHONG co CUDA:
- Video 2K / 4K tren hang Video: khung xem doc ban xem nhe 540p tu tao ngam (AutoStudioData/edit_proxy), ban xuat van dung tep goc.
- Anh lon (4K / 8K / 16K): khung xem giai ma nho (draft / reduce) thay vi giai ma ca anh moi lan ve.
- RAM <= 6 GB: lich su Hoan tac giu 12 buoc thay vi 25, kho hinh thu nho timeline nho hon.
Dat bien moi truong AUTOSTUDIO_LIGHT=1 / 0 de ep bat / tat."""
import hashlib
import os
import subprocess
import threading

_cache = {}
_lock = threading.Lock()
_busy = set()
PROXY_H = 540
BIG_SIDE = 1920                 # canh lon hon muc nay (2K, 4K...) moi tao ban xem nhe


def total_ram_gb():
    if "ram" in _cache:
        return _cache["ram"]
    gb = None
    try:
        if os.name == "nt":
            import ctypes

            class MS(ctypes.Structure):
                _fields_ = [("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong), ("ullTotalPhys", ctypes.c_ulonglong),
                            ("ullAvailPhys", ctypes.c_ulonglong), ("ullTotalPageFile", ctypes.c_ulonglong), ("ullAvailPageFile", ctypes.c_ulonglong),
                            ("ullTotalVirtual", ctypes.c_ulonglong), ("ullAvailVirtual", ctypes.c_ulonglong), ("ullAvailExtendedVirtual", ctypes.c_ulonglong)]
            m = MS()
            m.dwLength = ctypes.sizeof(MS)
            if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m)):
                gb = m.ullTotalPhys / 1024 ** 3
        else:
            with open("/proc/meminfo") as f:
                for line in f:
                    if line.startswith("MemTotal:"):
                        gb = int(line.split()[1]) / 1024 ** 2
                        break
    except Exception:
        gb = None
    _cache["ram"] = gb
    return gb


def has_cuda():
    """Co card NVIDIA (nghe giong / ma hoa bang CUDA duoc). Tu tai thu vien CUDA khi can nen chi xet co card."""
    if "cuda" in _cache:
        return _cache["cuda"]
    ok = False
    try:
        from smartcut import asr
        ok = bool(asr.has_nvidia())
    except Exception:
        ok = False
    _cache["cuda"] = ok
    return ok


def light():
    env = os.environ.get("AUTOSTUDIO_LIGHT")
    if env in ("0", "1"):
        return env == "1"
    return not has_cuda()


def small_ram():
    gb = total_ram_gb()
    return light() and gb is not None and gb <= 6.5


def undo_depth(default=25):
    return 12 if small_ram() else default


def thumb_cap(default):
    return max(120, default // 3) if small_ram() else default


def open_still(path, box):
    """Anh cho khung xem: may nhe thi giai ma o kich thuoc gan `box` (JPEG: draft; anh khac: reduce) — anh 8K / 16K khong chiem vai tram MB moi lan ve."""
    from PIL import Image
    im = Image.open(path)
    if not light():
        return im
    w, h = max(1, int(box[0])), max(1, int(box[1]))
    try:
        im.draft("RGB", (w * 2, h * 2))
    except Exception:
        pass
    f = int(min(im.width / max(1, w * 2), im.height / max(1, h * 2)))
    if f >= 2 and not getattr(im, "is_animated", False):
        try:
            im = im.reduce(f)
        except Exception:
            pass
    return im


def proxy_file(path):
    import appinfo
    st = os.stat(path)
    tag = hashlib.sha1(("%s|%d|%d" % (os.path.abspath(path), st.st_size, int(st.st_mtime))).encode("utf-8", "replace")).hexdigest()[:16]
    return os.path.join(os.path.expanduser("~"), appinfo.DATA_DIR, "edit_proxy", tag + ".mp4")


def _size(ff, path):
    key = ("size", path)
    if key in _cache:
        return _cache[key]
    s = None
    try:
        import edit_render as R
        s = R.probe(ff, path).get("size")
    except Exception:
        s = None
    _cache[key] = s
    return s


def preview_path(ff, path):
    """Tep de khung xem doc: ban xem nhe neu may nhe + video lon + da tao xong; chua co thi tao ngam (mot tep mot luc) va tam dung tep goc."""
    try:
        if not light() or not path or not os.path.isfile(path):
            return path
        size = _size(ff, path)
        if not size or max(size) <= BIG_SIDE:
            return path
        dst = proxy_file(path)
        if os.path.isfile(dst):
            return dst
        _start(ff, path, dst)
    except Exception:
        pass
    return path


def _start(ff, src, dst):
    with _lock:
        if dst in _busy or _busy:
            return
        _busy.add(dst)

    def work():
        tmp = dst + ".part.mp4"
        try:
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            flags = getattr(subprocess, "CREATE_NO_WINDOW", 0) | getattr(subprocess, "BELOW_NORMAL_PRIORITY_CLASS", 0)
            r = subprocess.run([ff, "-y", "-v", "error", "-nostdin", "-i", src, "-an", "-sn", "-dn", "-vf", "scale=-2:%d" % PROXY_H,
                                "-c:v", "libx264", "-preset", "ultrafast", "-crf", "30", "-g", "15", "-threads", "2", "-pix_fmt", "yuv420p", tmp],
                               stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=flags, timeout=6 * 3600)
            if r.returncode == 0 and os.path.getsize(tmp) > 1000:
                os.replace(tmp, dst)
        except Exception:
            pass
        finally:
            try:
                os.remove(tmp)
            except OSError:
                pass
            with _lock:
                _busy.discard(dst)
    threading.Thread(target=work, daemon=True).start()
