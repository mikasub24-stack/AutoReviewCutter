# -*- coding: utf-8 -*-
"""ffmpeg: CHI TAI MOT LAN, khong bao gio tai de len ban da co (giong Auto Studio).
 - Thu tu tim: ffmpeg canh chuong trinh -> ~/SubVoiceData/tools -> ~/AutoStudioData/tools (ban Auto Studio da tai) -> PATH.  Co san thi KHONG goi mang.
 - Tai do dang bi ngat: tiep tuc tu cho dang do (Range). Chi giai nen dung ffmpeg.exe, kiem tra chay duoc roi moi dat vao cho."""
import glob, hashlib, os, sys, shutil, subprocess, threading, time, json, zipfile

from . import store

HOME = os.path.expanduser("~")
DATA = store.DATA
TOOLS = os.path.join(DATA, "tools")
SHARED = [os.path.join(HOME, "AutoStudioData", "tools")]        # ffmpeg Auto Studio da tai: dung chung, KHONG tai them ban thu hai
EXE = "ffmpeg.exe" if os.name == "nt" else "ffmpeg"
NOWIN = 0x08000000 if os.name == "nt" else 0
URLS = ["https://www.gyan.dev/ffmpeg/builds/ffmpeg-release-essentials.zip",
        "https://github.com/BtbN/FFmpeg-Builds/releases/download/latest/ffmpeg-master-latest-win64-gpl.zip"]
MIN_ZIP = 20_000_000                    # nho hon muc nay la trang loi / tep hong, khong phai ffmpeg
_L = threading.Lock()
_FOUND = {"path": None}


class ToolError(RuntimeError):
    pass


class Stopped(RuntimeError):
    pass


# ------------------------------------------------------------------ tim ffmpeg
def works(path):
    try:
        r = subprocess.run([path, "-version"], capture_output=True, creationflags=NOWIN, timeout=20)
        return r.returncode == 0 and b"ffmpeg" in (r.stdout or b"").lower()
    except Exception:
        return False


def candidates(app_dir=None):
    out = []
    if app_dir:
        out.append(os.path.join(app_dir, EXE))
        out.append(os.path.join(app_dir, "ffmpeg"))
    out.append(os.path.join(TOOLS, EXE))
    out += [os.path.join(d, EXE) for d in SHARED]
    if sys.platform == "darwin":
        out += ["/opt/homebrew/bin/ffmpeg", "/usr/local/bin/ffmpeg"]
    w = shutil.which("ffmpeg")
    if w:
        out.append(w)
    return out


def find_ffmpeg(app_dir=None, verify=False):
    """Duong dan ffmpeg dung duoc, hoac None. Khong goi mang. verify=True: chay thu 'ffmpeg -version' (mac dinh chi kiem tra tep con do)."""
    p = _FOUND["path"]
    if p and os.path.isfile(p) and not verify:
        return p
    for c in candidates(app_dir):
        if os.path.isfile(c) and os.path.getsize(c) > 100_000 and (not verify or works(c)):
            _FOUND["path"] = c
            return c
    _FOUND["path"] = None
    return None


def verify_or_repair(app_dir=None, log=lambda s: None):
    """Kiem tra ffmpeg bang cach chay thu. Tra ve duong dan dung duoc, hoac None. Ban trong thu muc dung chung ma hong (tai do, virus) thi xoa de lan sau tai lai dung 1 ban."""
    p = find_ffmpeg(app_dir, verify=True)
    if p:
        return p
    bad = os.path.join(TOOLS, EXE)
    if os.path.isfile(bad) and not works(bad):
        try:
            os.remove(bad)
            log("ffmpeg trong %s bị hỏng — đã xóa để tải lại đúng 1 bản." % TOOLS)
        except OSError:
            pass
    return None


# ------------------------------------------------------------------ khoa chong 2 cua so cung tai
class _Lock:
    def __init__(self, name):
        self.p = os.path.join(TOOLS, name + ".lock")
        self.have = False

    def __enter__(self):
        os.makedirs(TOOLS, exist_ok=True)
        t0 = time.time()
        while True:
            try:
                fd = os.open(self.p, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
                os.write(fd, str(os.getpid()).encode())
                os.close(fd)
                self.have = True
                return self
            except FileExistsError:
                try:
                    if time.time() - os.path.getmtime(self.p) > 1800:        # khoa bo quen qua 30 phut
                        os.remove(self.p)
                        continue
                except OSError:
                    pass
                if time.time() - t0 > 900:
                    raise ToolError("Có tiến trình khác đang tải ffmpeg quá lâu. Xóa tệp %s rồi thử lại." % self.p)
                time.sleep(0.5)

    def __exit__(self, *a):
        if self.have:
            try:
                os.remove(self.p)
            except OSError:
                pass


# ------------------------------------------------------------------ tai co tiep tuc
def download(url, part, progress=None, cancel=None, timeout=(20, 60), min_size=MIN_ZIP):
    """Tai url -> tep part (tiep tuc neu part da co do dang). Tra ve dung luong. Nem ToolError / Stopped."""
    import requests
    have = os.path.getsize(part) if os.path.isfile(part) else 0
    hdr = {"User-Agent": "Mozilla/5.0"}
    if have:
        hdr["Range"] = "bytes=%d-" % have
    try:
        r = requests.get(url, headers=hdr, stream=True, timeout=timeout, allow_redirects=True)
    except Exception as e:
        raise ToolError("Không kết nối được %s: %s" % (url.split("/")[2], e))
    with r:
        if r.status_code == 416:                                              # da du roi (Range vuot qua cuoi tep)
            return have
        if r.status_code not in (200, 206):
            raise ToolError("Máy chủ %s trả lỗi HTTP %d" % (url.split("/")[2], r.status_code))
        if r.status_code == 200 and have:                                     # may chu khong ho tro Range: tai lai tu dau (khong noi them)
            have = 0
        total = None
        try:
            cl = int(r.headers.get("Content-Length") or 0)
            total = (have + cl) if cl else None
        except ValueError:
            pass
        try:
            with open(part, "ab" if have else "wb") as f:
                done = have
                last = 0.0
                for chunk in r.iter_content(1 << 16):
                    if cancel and cancel():
                        raise Stopped("Đã dừng (phần đã tải được giữ lại để tải tiếp lần sau).")
                    if not chunk:
                        continue
                    f.write(chunk)
                    done += len(chunk)
                    if progress and time.time() - last > 0.2:
                        last = time.time()
                        progress(done, total)
                if progress:
                    progress(done, total)
        except Stopped:
            raise
        except requests.exceptions.RequestException as e:
            raise ToolError("Mất kết nối giữa chừng (%s). Phần đã tải được giữ lại, lần sau tải tiếp." % e)
        except OSError as e:
            raise ToolError("Không ghi được tệp tải về (%s) — ổ đĩa đầy?" % e)
        except Exception as e:                                                # urllib3: IncompleteRead, ProtocolError...
            raise ToolError("Mất kết nối giữa chừng (%s). Phần đã tải được giữ lại, lần sau tải tiếp." % e)
        if total and os.path.getsize(part) < total:
            raise ToolError("Tải chưa đủ (%d/%d byte). Phần đã tải được giữ lại, lần sau tải tiếp." % (os.path.getsize(part), total))
    size = os.path.getsize(part)
    if size < min_size:
        try:
            os.remove(part)
        except OSError:
            pass
        raise ToolError("Tệp tải về quá nhỏ (%d byte) — không phải ffmpeg." % size)
    return size


def _extract(zip_path, dst):
    with zipfile.ZipFile(zip_path) as z:
        names = [n for n in z.namelist() if os.path.basename(n).lower() in ("ffmpeg.exe", "ffmpeg") and not n.endswith("/")]
        if not names:
            raise ToolError("Trong tệp tải về không có ffmpeg.exe.")
        names.sort(key=lambda n: (0 if "/bin/" in n.replace("\\", "/") else 1, len(n)))
        tmp = dst + ".tmp"
        with z.open(names[0]) as src, open(tmp, "wb") as out:
            shutil.copyfileobj(src, out, 1 << 20)
    if os.name != "nt":
        os.chmod(tmp, 0o755)
    return tmp


def _part_path(url):
    """Moi nguon 1 tep .part rieng -> tiep tuc dung nguon, khong bao gio noi byte cua nguon nay vao tep cua nguon kia."""
    return os.path.join(TOOLS, "ffmpeg_%s.zip.part" % hashlib.md5(url.encode("utf-8")).hexdigest()[:8])


def _rm(p):
    try:
        os.remove(p)
    except OSError:
        pass


def ensure_ffmpeg(progress=None, cancel=None, urls=None, app_dir=None, min_size=MIN_ZIP):
    """Co san -> tra ve duong dan NGAY (khong mang). Chua co -> tai 1 lan vao thu muc tools dung chung. progress(pct 0-100, text)."""
    p = find_ffmpeg(app_dir)
    if p:
        return p
    if sys.platform == "darwin" and not urls:                                 # URLS la ban Windows: tren Mac chi dung ban kem san / Homebrew
        raise ToolError("Chưa tìm thấy ffmpeg. Bản .app đã kèm sẵn ffmpeg; nếu bạn chạy từ mã nguồn, mở Terminal gõ: brew install ffmpeg rồi mở lại chương trình.")
    urls = urls or URLS
    os.makedirs(TOOLS, exist_ok=True)
    with _L, _Lock("ffmpeg"):
        p = find_ffmpeg(app_dir)                                              # nguoi khac vua tai xong trong luc minh cho khoa
        if p:
            return p
        err = None
        dst = os.path.join(TOOLS, EXE)
        for url in urls:
            host = url.split("/")[2]
            part = _part_path(url)
            for attempt in (1, 2):
                resumed = os.path.isfile(part) and os.path.getsize(part) > 0
                try:
                    if progress:
                        progress(0, "Đang tải ffmpeg từ %s (chỉ tải 1 lần, dùng chung mọi phiên bản)…" % host if not resumed else
                                 "Đang tải tiếp ffmpeg từ %s (phần trước được giữ lại)…" % host)

                    def on_bytes(done, total, host=host):
                        if progress:
                            pct = (done * 90.0 / total) if total else min(85.0, done / 1e6)
                            progress(pct, "Đang tải ffmpeg %.0f%s MB từ %s…" % (done / 1048576.0, ("/%.0f" % (total / 1048576.0)) if total else "", host))
                    download(url, part, on_bytes, cancel, min_size=min_size)
                    if progress:
                        progress(92, "Đang giải nén ffmpeg.exe…")
                    tmp = _extract(part, dst)
                except Stopped:
                    raise
                except zipfile.BadZipFile:
                    _rm(part)                                                 # tep do dang hong (vd nguon doi ban giua 2 lan tai) -> bo, tai lai tu dau 1 lan
                    err = ToolError("Tệp tải về bị hỏng.")
                    if resumed and attempt == 1:
                        continue
                    break
                except ToolError as e:
                    err = e
                    break
                if progress:
                    progress(97, "Đang kiểm tra ffmpeg…")
                if not works(tmp):
                    _rm(tmp)
                    _rm(part)
                    raise ToolError("ffmpeg tải về không chạy được (có thể bị chặn bởi phần mềm diệt virus). Tự chép ffmpeg.exe vào:\n%s" % TOOLS)
                os.replace(tmp, dst)
                for x in glob.glob(os.path.join(TOOLS, "ffmpeg_*.zip.part")):  # khong giu tep zip / .part nao: tiet kiem dung luong
                    _rm(x)
                try:
                    with open(os.path.join(TOOLS, "ffmpeg.json"), "w", encoding="utf-8") as f:
                        json.dump(dict(url=url, size=os.path.getsize(dst), time=time.strftime("%Y-%m-%d %H:%M:%S")), f)
                except Exception:
                    pass
                _FOUND["path"] = dst
                if progress:
                    progress(100, "Đã có ffmpeg: %s" % dst)
                return dst
        raise ToolError("Không tải được ffmpeg (%s).\nHãy tự chép file ffmpeg.exe vào:\n%s\n(hoặc đặt cạnh chương trình) rồi mở lại." % (err, TOOLS))
