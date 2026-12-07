"""Thu muc ban dung tam cua «Tao giong, tu can -> Edit» (out_dir/<ten> (Auto Studio)/): hinh da can, tung file giong, file tron…
Chi xoa thu muc DO APP TAO (co file danh dau hoac ban dung da can ben trong), khong bao gio xoa video goc / SRT / video da xuat.
Khong import tkinter -> kiem duoc o moi noi."""
import os
import shutil
import time
from pathlib import Path

MARK = ".autostudio-work"
DRAFT = "Ban-dung-da-can.autoedit.json"
PICTURE = "Video-da-can.mp4"


def mark(folder):
    try:
        (Path(folder) / MARK).write_text("Thu muc tam cua Auto Studio: xoa duoc sau khi xuat video.\n", encoding="utf8")
    except OSError:
        pass


def is_work_folder(folder):
    """Thu muc do app tao: co file danh dau, hoac (ban cu chua co danh dau) co ban dung da can va ten ket thuc bang «(Auto Studio)» / «(Auto Studio) (n)»."""
    f = Path(folder)
    if not f.is_dir() or f.parent == f or f == Path.home():
        return False
    if (f / MARK).is_file():
        return True
    name = f.name
    return (f / DRAFT).is_file() and "(Auto Studio)" in name


def find(path):
    """Duong dan toi ban dung (.autoedit.json) hoac thu muc -> thu muc tam cua no, hoac None."""
    if not path:
        return None
    p = Path(path)
    f = p if p.is_dir() else p.parent
    return f.resolve() if is_work_folder(f) else None


def _inside(path, folder):
    try:
        Path(os.path.abspath(path)).relative_to(Path(os.path.abspath(folder)))
        return True
    except ValueError:
        return False


def originals_inside(folder, project):
    """Cac tep nguon cua ban dung ma nam TRONG thu muc nhung khong phai hinh da can do app tao (vd video goc bo cung thu muc) -> khong duoc xoa."""
    out = []
    for c in (project or {}).get("clips", []):
        pth = c.get("path")
        if pth and _inside(pth, folder) and Path(pth).name != PICTURE:
            out.append(pth)
    for l in (project or {}).get("layers", []):
        pth = l.get("path") if l.get("kind") in ("image", "video") else None
        if pth and _inside(pth, folder):
            out.append(pth)
    return out


VIDEO_EXT = (".mp4", ".mov", ".mkv", ".webm", ".avi", ".m4v")


def list_work(parent):
    """Cac thu muc tam «... (Auto Studio)» nam NGAY trong `parent` (khong tim sau hon), moi nhat truoc -> [(Path, bytes)]."""
    out = []
    try:
        for x in Path(parent).iterdir():
            if x.is_dir() and is_work_folder(x):
                try:
                    t = x.stat().st_mtime
                except OSError:
                    t = 0
                out.append((t, x))
    except OSError:
        return []
    out.sort(key=lambda a: -a[0])
    return [(x, size_of(x)) for _, x in out]


def keepers(folder):
    """Tep KHONG duoc xoa khi don thu muc tam: video nguoi dung da xuat roi luu chung thu muc (moi video tru hinh da can do app tao)."""
    keep = []
    for root, _, names in os.walk(folder):
        for n in names:
            if n.lower().endswith(VIDEO_EXT) and n != PICTURE:
                keep.append(os.path.join(root, n))
    return keep


def size_of(folder):
    total = 0
    for root, _, files in os.walk(folder):
        for n in files:
            try:
                total += os.path.getsize(os.path.join(root, n))
            except OSError:
                pass
    return total


def fmt_size(n):
    n = float(n)
    if n >= 1 << 30:
        return "%.1f GB" % (n / (1 << 30))
    if n >= 1 << 20:
        return "%.0f MB" % (n / (1 << 20))
    return "%.0f KB" % max(1, n / 1024)


def delete(folder, keep=()):
    """Xoa thu muc tam, giu lai cac tep trong `keep` (vd video xuat nhung dat chung thu muc). Tra ve (so tep da xoa, byte, so tep giu lai)."""
    folder = Path(folder).resolve()
    if not is_work_folder(folder):
        raise ValueError("Đây không phải thư mục bản dựng tạm do Auto Studio tạo nên không xóa.")
    keep = [str(k) for k in keep if os.path.exists(str(k))]
    keep_real = {os.path.normcase(os.path.realpath(k)) for k in keep}

    def is_kept(p):
        # Windows co the dua duong dan ngan (RUNNER~1) va dai cho cung mot tep -> so theo realpath, roi theo samefile
        if os.path.normcase(os.path.realpath(p)) in keep_real:
            return True
        for k in keep:
            try:
                if os.path.samefile(p, k):
                    return True
            except OSError:
                pass
        return False

    if keep:                                              # an toan: moi tep can giu nam trong thu muc phai nhan ra duoc TRUOC khi xoa bat cu thu gi
        fr = os.path.normcase(os.path.realpath(folder))
        inside = [k for k in keep if os.path.normcase(os.path.realpath(k)).startswith(fr + os.sep)]
        seen = sum(1 for root, _, names in os.walk(folder) for n in names if is_kept(os.path.join(root, n)))
        if seen < len(inside):
            raise ValueError("Không nhận ra tệp cần giữ lại trong thư mục này nên hủy xóa để an toàn (chưa xóa gì).")
    files = freed = kept = 0
    for root, dirs, names in os.walk(folder, topdown=False):
        for n in names:
            p = os.path.join(root, n)
            if keep and is_kept(p):
                kept += 1
                continue
            s = 0
            for attempt in range(4):                           # Windows: ffmpeg / trinh phat vua nha tep thi can doi chut
                try:
                    s = os.path.getsize(p)
                    os.remove(p)
                    files += 1
                    freed += s
                    break
                except OSError as e:
                    if attempt == 3:
                        raise OSError("Không xóa được %s (%s). Đóng chương trình đang dùng tệp rồi thử lại." % (n, e))
                    time.sleep(.4)
        for d in dirs:
            try:
                os.rmdir(os.path.join(root, d))
            except OSError:
                pass
    if not kept:
        try:
            folder.rmdir()
        except OSError:
            shutil.rmtree(folder, ignore_errors=True)
    return files, freed, kept
