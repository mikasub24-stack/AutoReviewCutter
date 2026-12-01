# -*- coding: utf-8 -*-
"""Do / giai phong RAM cua chinh chuong trinh (khong can thu vien ngoai)."""
import gc, os


def _win_api():
    """(GetCurrentProcess, GetProcessMemoryInfo, EmptyWorkingSet) da khai bao KIEU day du. TRUOC DAY goi thang ctypes.windll.* khong khai bao kieu:
    GetCurrentProcess tra ve gia tri gia -1 (HANDLE 64 bit) nhung ctypes mac dinh coi la int 32 bit -> truyen lai cho GetProcessMemoryInfo bi cat con 0x00000000FFFFFFFF
    = handle sai -> ham that bai, cau truc giu nguyen 0 -> thanh ben luon hien «RAM đang dung: 0 MB» tren Windows 64 bit."""
    import ctypes
    from ctypes import wintypes

    class PMC(ctypes.Structure):
        _fields_ = [("cb", wintypes.DWORD), ("PageFaultCount", wintypes.DWORD), ("PeakWorkingSetSize", ctypes.c_size_t), ("WorkingSetSize", ctypes.c_size_t),
                    ("QuotaPeakPagedPoolUsage", ctypes.c_size_t), ("QuotaPagedPoolUsage", ctypes.c_size_t), ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
                    ("QuotaNonPagedPoolUsage", ctypes.c_size_t), ("PagefileUsage", ctypes.c_size_t), ("PeakPagefileUsage", ctypes.c_size_t)]
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    k32.GetCurrentProcess.restype = wintypes.HANDLE
    k32.GetCurrentProcess.argtypes = []
    get_info = empty = None
    for dll, name in (("psapi", "GetProcessMemoryInfo"), ("kernel32", "K32GetProcessMemoryInfo")):          # Windows 7+ co ban K32 ngay trong kernel32
        try:
            lib = k32 if dll == "kernel32" else ctypes.WinDLL(dll, use_last_error=True)
            f = getattr(lib, name)
            f.argtypes = [wintypes.HANDLE, ctypes.POINTER(PMC), wintypes.DWORD]
            f.restype = wintypes.BOOL
            get_info = f
            break
        except (OSError, AttributeError):
            continue
    for dll, name in (("psapi", "EmptyWorkingSet"), ("kernel32", "K32EmptyWorkingSet")):
        try:
            lib = k32 if dll == "kernel32" else ctypes.WinDLL(dll, use_last_error=True)
            f = getattr(lib, name)
            f.argtypes = [wintypes.HANDLE]
            f.restype = wintypes.BOOL
            empty = f
            break
        except (OSError, AttributeError):
            continue
    return PMC, k32.GetCurrentProcess, get_info, empty


def _win_counters():
    """Working set cua chinh chuong trinh (byte); None neu Windows khong tra ve (khong coi 0 la so do duoc)."""
    import ctypes
    PMC, cur, get_info, _ = _win_api()
    if get_info is None:
        return None
    pmc = PMC()
    pmc.cb = ctypes.sizeof(PMC)
    if not get_info(cur(), ctypes.byref(pmc), pmc.cb) or not pmc.WorkingSetSize:
        return None
    return pmc.WorkingSetSize


def process_mb():
    """RAM dang dung cua chuong trinh (MB); None neu khong do duoc."""
    try:
        if os.name == "nt":
            w = _win_counters()
            return None if w is None else w / 1048576.0
        with open("/proc/self/statm") as f:
            return int(f.read().split()[1]) * os.sysconf("SC_PAGE_SIZE") / 1048576.0
    except Exception:
        return None


def system_mb():
    """(RAM trong, tong RAM) MB cua may; None neu khong do duoc."""
    try:
        if os.name == "nt":
            import ctypes

            class MS(ctypes.Structure):
                _fields_ = [("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong), ("ullTotalPhys", ctypes.c_ulonglong), ("ullAvailPhys", ctypes.c_ulonglong),
                            ("ullTotalPageFile", ctypes.c_ulonglong), ("ullAvailPageFile", ctypes.c_ulonglong), ("ullTotalVirtual", ctypes.c_ulonglong),
                            ("ullAvailVirtual", ctypes.c_ulonglong), ("sullAvailExtendedVirtual", ctypes.c_ulonglong)]
            m = MS()
            m.dwLength = ctypes.sizeof(MS)
            ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
            return m.ullAvailPhys / 1048576.0, m.ullTotalPhys / 1048576.0
        info = {}
        with open("/proc/meminfo") as f:
            for line in f:
                k, v = line.split(":", 1)
                info[k] = int(v.split()[0]) / 1024.0
        return info.get("MemAvailable", 0.0), info.get("MemTotal", 0.0)
    except Exception:
        return None


def release():
    """Giai phong RAM: don rac Python + tra bo nho thua ve he dieu hanh. Tra ve (truoc, sau) MB."""
    before = process_mb()
    gc.collect()
    try:
        if os.name == "nt":
            _, cur, _, empty = _win_api()
            if empty is not None:
                empty(cur())
        else:
            import ctypes
            ctypes.CDLL("libc.so.6").malloc_trim(0)
    except Exception:
        pass
    return before, process_mb()


def fmt_size(n):
    n = float(n)
    for u in ("B", "KB", "MB", "GB", "TB"):
        if n < 1024 or u == "TB":
            return ("%d %s" % (n, u)) if u == "B" else ("%.1f %s" % (n, u) if n < 100 else "%.0f %s" % (n, u))
        n /= 1024.0
