# -*- coding: utf-8 -*-
"""Ho tro macOS cho Auto Studio (chay duoc tren moi he dieu hanh, cac ham thuan nhan tham so de thu nghiem).

 - install(): goi 1 lan khi mo chuong trinh: them thu muc Homebrew vao PATH (app mo tu Finder/Dock chi co PATH toi thieu) va
   them os.startfile (chi Windows co) de moi cho goi os.startfile(duong_dan) van mo thu muc / tep bang `open` tren Mac.
 - Phong chu, ma may, RAM, CapCut (thu muc ban nhap, dang chay?, dong, mo lai) cho macOS.
Windows giu nguyen hanh vi cu: moi ham o day chi lam viec khi chay tren macOS."""
import os, subprocess, sys

IS_WIN = os.name == "nt"
IS_MAC = sys.platform == "darwin"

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


def install():
    """Goi 1 lan o dau chuong trinh. An toan khi goi nhieu lan va tren Windows (khong doi gi)."""
    if IS_MAC:
        os.environ["PATH"] = augment_path(os.environ.get("PATH", ""), "darwin")
    if not hasattr(os, "startfile"):
        os.startfile = _startfile_shim                # type: ignore[attr-defined]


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
