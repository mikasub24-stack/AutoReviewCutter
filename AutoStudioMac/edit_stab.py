# -*- coding: utf-8 -*-
"""Ban xem truoc chong rung: khung xem khong chay duoc deshake tung khung (bo loc can cac khung lien tiep), nen tao ngam mot ban nho da chong rung
cua dung doan clip dang dung; khung xem / phat doc ban do. Ban XUAT van chong rung tren tep goc (edit_render.stab_filter). Khong dung tkinter."""
import hashlib
import os
import subprocess
import threading
from pathlib import Path

LONG_SIDE = 960                  # canh dai cua ban xem
MARGIN = 2.0                     # lay du hai dau: keo dai clip mot chut khong phai tao lai
LIMIT = 2 * 1024 ** 3            # bo nho dem toi da; qua thi xoa ban cu nhat
EXPORT_RANGE = 32                # deshake luc xuat: rx = ry = 32 diem anh cua tep goc


def cache_dir():
    import appinfo
    return Path(os.path.expanduser("~")) / appinfo.DATA_DIR / "edit_stab"


def _tag(path):
    st = os.stat(path)
    return hashlib.sha1(("%s|%d|%d" % (os.path.abspath(path), st.st_size, int(st.st_mtime))).encode("utf-8", "replace")).hexdigest()[:16]


def find(path, a, b, folder=None):
    """(tep ban xem, giay dau cua no trong tep goc) phu het doan a..b, hoac None."""
    folder = Path(folder or cache_dir())
    try:
        tag = _tag(path)
        for f in folder.glob(tag + "_*_*.mp4"):
            try:
                _, start, end = f.stem.split("_")
                start, end = int(start) / 1000.0, int(end) / 1000.0
            except ValueError:
                continue
            if start <= a + 0.02 and end >= b - 0.02:
                return str(f), start
    except OSError:
        pass
    return None


def plan(size):
    """(rong, cao, tam do cua deshake) cua ban xem cho tep co kich thuoc `size`."""
    w, h = size or (1280, 720)
    k = min(1.0, LONG_SIDE / max(w, h))
    pw, ph = max(32, int(round(w * k / 2)) * 2), max(32, int(round(h * k / 2)) * 2)
    reach = max(16, min(64, int(round(EXPORT_RANGE * k / 16.0)) * 16))          # deshake chi nhan boi so cua 16
    return pw, ph, reach


def command(ff, src, dst, a, b, size):
    pw, ph, reach = plan(size)
    return [ff, "-y", "-v", "error", "-nostdin", "-ss", "%.3f" % a, "-t", "%.3f" % (b - a), "-i", os.fspath(src), "-an", "-sn", "-dn",
            "-vf", "scale=%d:%d,deshake=rx=%d:ry=%d" % (pw, ph, reach, reach), "-c:v", "libx264", "-preset", "ultrafast", "-crf", "23",
            "-g", "8", "-threads", "2", "-pix_fmt", "yuv420p", os.fspath(dst)]


def trim_cache(folder=None, keep=None, limit=LIMIT):
    folder = Path(folder or cache_dir())
    try:
        files = sorted((f for f in folder.glob("*.mp4")), key=lambda f: f.stat().st_mtime, reverse=True)
    except OSError:
        return
    total = 0
    for f in files:
        try:
            total += f.stat().st_size
            if total > limit and str(f) != str(keep):
                f.unlink()
        except OSError:
            pass


class Proxies:
    """Mot ban xem moi luc (may nhe). get() tra ngay: ban da co, hoac None va tao ngam (xong thi goi done(loi_hoac_None))."""

    def __init__(self, folder=None):
        self.folder = folder
        self.busy = None
        self.failed = set()
        self.lock = threading.Lock()
        self.known = {}                                     # (path, a, b) -> (tep, dau): khoi quet thu muc moi nhip phat

    def get(self, ff, path, a, b, size_of, done):
        key = (path, round(a, 2), round(b, 2))
        hit = self.known.get(key)
        if hit and os.path.isfile(hit[0]):
            return hit
        hit = find(path, a, b, self.folder)
        if hit:
            self.known[key] = hit
            return hit
        with self.lock:
            if self.busy or key in self.failed:
                return None
            self.busy = key
        threading.Thread(target=self._build, args=(ff, path, a, b, size_of, key, done), daemon=True).start()
        return None

    def _build(self, ff, path, a, b, size_of, key, done):
        error, tmp = None, None
        try:
            folder = Path(self.folder or cache_dir())
            folder.mkdir(parents=True, exist_ok=True)
            a0, b0 = max(0.0, a - MARGIN), b + MARGIN
            dst = folder / ("%s_%d_%d.mp4" % (_tag(path), int(a0 * 1000), int(b0 * 1000)))
            tmp = folder / (dst.stem + ".part.mp4")
            flags = getattr(subprocess, "CREATE_NO_WINDOW", 0) | getattr(subprocess, "BELOW_NORMAL_PRIORITY_CLASS", 0)
            r = subprocess.run(command(ff, path, tmp, a0, b0, size_of(path)), stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                               stderr=subprocess.PIPE, creationflags=flags, timeout=6 * 3600)
            if r.returncode or not tmp.is_file() or tmp.stat().st_size < 500:
                lines = (r.stderr or b"").decode("utf-8", "replace").strip().splitlines()
                raise RuntimeError(lines[-1] if lines else "không tạo được bản xem")
            os.replace(tmp, dst)
            trim_cache(folder, keep=dst)
        except Exception as e:
            error = e
            self.failed.add(key)
        finally:
            if tmp is not None:
                try:
                    os.remove(tmp)
                except OSError:
                    pass
            with self.lock:
                self.busy = None
        done(error)
