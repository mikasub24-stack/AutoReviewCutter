# -*- coding: utf-8 -*-
"""Ho tro macOS cho Auto Studio (chay duoc tren moi he dieu hanh, cac ham thuan nhan tham so de thu nghiem).

 - install(): goi 1 lan khi mo chuong trinh: them thu muc Homebrew vao PATH (app mo tu Finder/Dock chi co PATH toi thieu) va
   them os.startfile (chi Windows co) de moi cho goi os.startfile(duong_dan) van mo thu muc / tep bang `open` tren Mac.
 - Phong chu, ma may, RAM, CapCut (thu muc ban nhap, dang chay?, dong, mo lai) cho macOS.
Windows giu nguyen hanh vi cu: moi ham o day chi lam viec khi chay tren macOS."""
import os, subprocess, sys

IS_WIN = os.name == "nt"
IS_MAC = sys.platform == "darwin"
# Ban Mac KHONG co phan Edit (tab Edit, nut «→ Edit», «Mo trong Edit»). AUTOSTUDIO_NO_EDIT=1 de thu hanh vi nay tren may khac.
EDIT_ON = not (IS_MAC or bool(os.environ.get("AUTOSTUDIO_NO_EDIT")))

# Ten phong: Windows giu nguyen "Segoe UI"/"Consolas"; Mac dung phong he thong tuong ung (Tk khong tu thay ten phong khong co).
UI = "Helvetica Neue" if IS_MAC else "Segoe UI"
MONO = "Menlo" if IS_MAC else "Consolas"
SYM = UI

MAC_PATHS = ["/opt/homebrew/bin", "/opt/homebrew/sbin", "/usr/local/bin", "/usr/local/sbin", "/Library/Frameworks/Python.framework/Versions/Current/bin"]


def augment_path(current, platform=None):
    """PATH day du cho app mo tu Finder (khong thay Homebrew: ffmpeg, python3, deno...). Chi doi tren macOS."""
    have = [p for p in str(current or "").split(os.pathsep) if p]
    if (platform or sys.platform) != "darwin":
        return os.pathsep.join(have)
    base = have or ["/usr/bin", "/bin", "/usr/sbin", "/sbin"]
    out = []
    for p in MAC_PATHS + base:
        if p not in out:
            out.append(p)
    return os.pathsep.join(out)


def open_path(path, run=None):
    """Mo tep / thu muc bang chuong trinh mac dinh cua he dieu hanh (Windows: startfile, macOS: open, Linux: xdg-open)."""
    path = str(path)
    if IS_WIN and hasattr(os, "startfile"):
        return os.startfile(path)                      # noqa: S606
    run = run or subprocess.Popen
    return run(["open" if IS_MAC else "xdg-open", path])


def _startfile_shim(path, *a, **k):
    return open_path(path)


def fix_locale():
    """App mo bang Finder/Launchpad khong co LANG -> locale 'C' -> libmediainfo doi duong dan Unicode (co dau tieng Viet) sang byte bang wcstombs va THAT BAI
    ('An error occured while opening .../0001.mp3 with libmediainfo'). Dat LC_CTYPE sang UTF-8. Tra ve ten locale dang dung ('' neu khong dat duoc)."""
    if not IS_MAC:
        return ""
    import locale
    try:
        cur = locale.setlocale(locale.LC_CTYPE) or ""
        if "UTF-8" in cur.upper() or "UTF8" in cur.upper():
            return cur
    except Exception:
        pass
    for loc in ("en_US.UTF-8", "C.UTF-8", "UTF-8"):
        try:
            return locale.setlocale(locale.LC_CTYPE, loc) or loc
        except Exception:
            continue
    return ""


def mediainfo_parse(orig, filename, *a, **k):
    """Goi pymediainfo.MediaInfo.parse; tren Mac neu duong dan co ky tu khong phai ASCII ma thu vien bao loi thi thu lai: (1) dat locale UTF-8,
    (2) cuoi cung doc qua 'duong dan tam' khong dau (symlink). Khong doi gi tren Windows / duong dan ASCII."""
    try:
        return orig(filename, *a, **k)
    except RuntimeError:
        if not IS_MAC or not isinstance(filename, (str, os.PathLike)):
            raise
        p = os.fspath(filename)
        if not isinstance(p, str) or p.isascii() or not os.path.exists(p):
            raise
    fix_locale()
    try:
        return orig(filename, *a, **k)
    except RuntimeError:
        pass
    import shutil, tempfile
    d = tempfile.mkdtemp(prefix="as_mi_")
    try:
        ext = os.path.splitext(p)[1]
        link = os.path.join(d, "f" + (ext if ext.isascii() else ""))
        os.symlink(p, link)
        return orig(link, *a, **k)
    finally:
        shutil.rmtree(d, ignore_errors=True)


def install():
    """Goi 1 lan o dau chuong trinh. An toan khi goi nhieu lan va tren Windows (khong doi gi)."""
    if IS_MAC:
        os.environ["PATH"] = augment_path(os.environ.get("PATH", ""), "darwin")
        fix_locale()
    if not hasattr(os, "startfile"):
        os.startfile = _startfile_shim                # type: ignore[attr-defined]


TITLE_H = 32                                       # thanh tieu de + vien cua so (Windows ~31 px o 100%)


def work_area(screen_w, screen_h, query=None):
    """Vung lam viec cua man hinh chinh = (trai, tren, rong, cao), TRU thanh tac vu. Windows hoi he thong; noi khac hoac khi loi thi dung ca man hinh.
    query: ham tra (trai, tren, phai, duoi) hoac None (de thu nghiem)."""
    full = (0, 0, int(screen_w), int(screen_h))
    try:
        if query is None and IS_WIN:
            import ctypes
            from ctypes import wintypes
            r = wintypes.RECT()
            if not ctypes.windll.user32.SystemParametersInfoW(48, 0, ctypes.byref(r), 0):       # SPI_GETWORKAREA
                return full
            box = (r.left, r.top, r.right, r.bottom)
        elif query is not None:
            box = query()
        else:
            return full
        l, t, rr, b = (int(v) for v in box)
        if rr - l < 400 or b - t < 300:
            return full
        return l, t, rr - l, b - t
    except Exception:
        return full


def fit_window(w, h, area, title_h=TITLE_H):
    """Kich thuoc + vi tri de cua so nam GON trong vung lam viec `area` (trai, tren, rong, cao) va o GIUA. Tra ve (rong, cao, x, y); cao la phan noi dung (chua tinh thanh tieu de)."""
    l, t, aw, ah = area
    w = max(1, min(int(w), int(aw)))
    h = max(1, min(int(h), int(ah) - title_h))
    return w, h, int(l + (aw - w) // 2), int(t + max(0, (ah - h - title_h) // 2))


def tk_scaling(root):
    """macOS: Tk tinh co chu theo 72 dpi (Windows 96 dpi) nen chu nho hon ~25%: dat lai 96/72 cho giong ban Windows. Goi ngay sau khi tao cua so goc."""
    if not IS_MAC:
        return False
    try:
        root.tk.call("tk", "scaling", 96.0 / 72.0)
        return True
    except Exception:
        return False


# ------------------------------------------------------------------ ma may, RAM
def machine_uuid(run=subprocess.run):
    """IOPlatformUUID cua Mac (on dinh, khong doi khi doi ten may / mang). '' neu khong doc duoc."""
    try:
        r = run(["/usr/sbin/ioreg", "-rd1", "-c", "IOPlatformExpertDevice"], capture_output=True, text=True, timeout=10)
        import re
        m = re.search(r'"IOPlatformUUID"\s*=\s*"([^"]+)"', r.stdout or "")
        return m.group(1).strip().lower() if m else ""
    except Exception:
        return ""


def mem_gb(run=subprocess.run):
    """(tong, con trong) GB bo nho vat ly tren Mac; None neu khong doc duoc."""
    try:
        total = int(run(["sysctl", "-n", "hw.memsize"], capture_output=True, text=True, timeout=10).stdout.strip())
        vm = run(["vm_stat"], capture_output=True, text=True, timeout=10).stdout or ""
        import re
        page = int((re.search(r"page size of (\d+) bytes", vm) or [0, 4096])[1])
        free = 0
        for key in ("Pages free", "Pages inactive", "Pages speculative"):
            m = re.search(key + r":\s+(\d+)", vm)
            if m:
                free += int(m.group(1)) * page
        return total / 2.0 ** 30, (free or total // 2) / 2.0 ** 30
    except Exception:
        return None


def lic_backup_path(home=None):
    """Noi luu ban sao thu hai cua mo moc dung thu / key tren Mac (Windows dung registry): chong xoa 1 tep la dung thu lai tu dau. '' ngoai macOS."""
    if not IS_MAC:
        return ""
    return os.path.join(home or os.path.expanduser("~"), "Library", "Application Support", "AutoStudio", "state.dat")


# ------------------------------------------------------------------ CapCut tren macOS
def capcut_drafts_dirs(home=None):
    home = home or os.path.expanduser("~")
    return [os.path.join(home, "Movies", "CapCut", "User Data", "Projects", "com.lveditor.draft"),
            os.path.join(home, "Library", "Containers", "com.lemon.lvoverseas", "Data", "Movies", "CapCut", "User Data", "Projects", "com.lveditor.draft")]


def capcut_drafts_dir(home=None, isdir=os.path.isdir):
    dirs = capcut_drafts_dirs(home)
    for d in dirs:
        if isdir(d):
            return d
    return dirs[0]


def capcut_app(isdir=os.path.isdir, home=None):
    """Duong dan CapCut.app dang cai ('' neu khong thay)."""
    home = home or os.path.expanduser("~")
    for p in ("/Applications/CapCut.app", os.path.join(home, "Applications", "CapCut.app")):
        if isdir(p):
            return p
    return ""


def capcut_running(run=subprocess.run):
    try:
        r = run(["pgrep", "-x", "CapCut"], capture_output=True, timeout=10)
        return r.returncode == 0 and bool((r.stdout or b"").strip())
    except Exception:
        return False


def capcut_quit(force=False, run=subprocess.run):
    """Yeu cau CapCut dong (nhe: CapCut tu luu ban nhap); force: ep tat."""
    try:
        if force:
            run(["pkill", "-9", "-x", "CapCut"], capture_output=True, timeout=10)
        else:
            run(["osascript", "-e", 'tell application "CapCut" to quit'], capture_output=True, timeout=20)
    except Exception:
        pass


def capcut_launch(app, run=subprocess.Popen):
    run(["open", app])
