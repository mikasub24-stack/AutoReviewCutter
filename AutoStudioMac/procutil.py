# -*- coding: utf-8 -*-
"""Tien ich tien trinh: liet ke va TAT HET tien trinh con chau cua chuong trinh (ffmpeg, yt-dlp, trinh duyet rieng, tien trinh tai du lieu...).
Dung khi nguoi dung chon «Thoat han»: khong de lai tien trinh chay an sau khi cua so da dong. Khong import tkinter."""
import os, signal, subprocess, sys, time


def tree(pairs, root):
    """pairs: [(pid, ppid)] -> danh sach pid con chau cua root (khong gom root), cha truoc con sau."""
    kids = {}
    for pid, ppid in pairs:
        kids.setdefault(ppid, []).append(pid)
    out, stack, seen = [], list(kids.get(root, [])), {root}
    while stack:
        p = stack.pop(0)
        if p in seen:
            continue
        seen.add(p)
        out.append(p)
        stack.extend(kids.get(p, []))
    return out


def _pairs_proc():
    pairs = []
    for name in os.listdir("/proc"):
        if not name.isdigit():
            continue
        try:
            with open("/proc/%s/stat" % name, "rb") as f:
                s = f.read().decode("utf-8", "ignore")
            rest = s[s.rindex(")") + 2:].split()             # sau ten tien trinh (co the chua dau cach / ngoac)
            pairs.append((int(name), int(rest[1])))
        except Exception:
            continue
    return pairs


def _pairs_ps():
    out = subprocess.run(["ps", "-A", "-o", "pid=,ppid="], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=10).stdout.decode("utf-8", "ignore")
    pairs = []
    for ln in out.splitlines():
        a = ln.split()
        if len(a) == 2 and a[0].isdigit() and a[1].isdigit():
            pairs.append((int(a[0]), int(a[1])))
    return pairs


def _pairs_win():
    import ctypes
    from ctypes import wintypes

    class PE(ctypes.Structure):
        _fields_ = [("dwSize", wintypes.DWORD), ("cntUsage", wintypes.DWORD), ("th32ProcessID", wintypes.DWORD), ("th32DefaultHeapID", ctypes.c_size_t),
                    ("th32ModuleID", wintypes.DWORD), ("cntThreads", wintypes.DWORD), ("th32ParentProcessID", wintypes.DWORD), ("pcPriClassBase", wintypes.LONG),
                    ("dwFlags", wintypes.DWORD), ("szExeFile", ctypes.c_wchar * 260)]
    k = ctypes.windll.kernel32
    k.CreateToolhelp32Snapshot.restype = wintypes.HANDLE
    k.CreateToolhelp32Snapshot.argtypes = [wintypes.DWORD, wintypes.DWORD]
    k.Process32FirstW.argtypes = [wintypes.HANDLE, ctypes.POINTER(PE)]
    k.Process32NextW.argtypes = [wintypes.HANDLE, ctypes.POINTER(PE)]
    k.CloseHandle.argtypes = [wintypes.HANDLE]
    snap = k.CreateToolhelp32Snapshot(0x2, 0)                  # TH32CS_SNAPPROCESS
    if not snap or snap == wintypes.HANDLE(-1).value:
        return []
    pairs = []
    try:
        pe = PE()
        pe.dwSize = ctypes.sizeof(PE)
        ok = k.Process32FirstW(snap, ctypes.byref(pe))
        while ok:
            pairs.append((int(pe.th32ProcessID), int(pe.th32ParentProcessID)))
            ok = k.Process32NextW(snap, ctypes.byref(pe))
    finally:
        k.CloseHandle(snap)
    return pairs


def process_pairs():
    """[(pid, ppid)] cua moi tien trinh dang chay; [] neu khong liet ke duoc."""
    try:
        if os.name == "nt":
            return _pairs_win()
        if os.path.isdir("/proc") and os.path.exists("/proc/self/stat"):
            return _pairs_proc()
        return _pairs_ps()
    except Exception:
        return []


def descendants(pid=None, pairs=None):
    """pid cac tien trinh con chau cua tien trinh hien tai (hoac `pid`)."""
    return tree(pairs if pairs is not None else process_pairs(), pid or os.getpid())


def _alive(pid):
    if os.name == "nt":
        return pid in {p for p, _ in process_pairs()}
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    try:                                                          # tien trinh 'zombie' (da chet, chua duoc cha thu don) coi nhu da tat
        with open("/proc/%d/stat" % pid, "rb") as f:
            s = f.read().decode("utf-8", "ignore")
        return s[s.rindex(")") + 2:].split()[0] != "Z"
    except Exception:
        return True


def _terminate_win(pid, force=True):
    import ctypes
    from ctypes import wintypes
    k = ctypes.windll.kernel32
    k.OpenProcess.restype = wintypes.HANDLE
    k.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    k.TerminateProcess.argtypes = [wintypes.HANDLE, wintypes.UINT]
    k.CloseHandle.argtypes = [wintypes.HANDLE]
    h = k.OpenProcess(0x0001, False, pid)                        # PROCESS_TERMINATE
    if h:
        try:
            k.TerminateProcess(h, 1)
        finally:
            k.CloseHandle(h)


def kill_descendants(grace=1.2, skip=(), pairs=None):
    """Tat het tien trinh con chau: lan 1 xin tat nhe (SIGTERM; Windows tat luon), cho `grace` giay, con song thi buoc tat (SIGKILL). -> so tien trinh da tat."""
    me = os.getpid()
    pids = [p for p in descendants(me, pairs) if p != me and p not in set(skip)]
    if not pids:
        return 0
    for p in reversed(pids):                                      # chau truoc con (tranh cha sinh lai con)
        try:
            if os.name == "nt":
                _terminate_win(p)
            else:
                os.kill(p, signal.SIGTERM)
        except Exception:
            pass
    end = time.time() + max(0.0, grace)
    while time.time() < end and any(_alive(p) for p in pids):
        time.sleep(0.05)
    if os.name != "nt":
        for p in pids:
            if _alive(p):
                try:
                    os.kill(p, signal.SIGKILL)
                except Exception:
                    pass
        time.sleep(0.05)
    return sum(1 for p in pids if not _alive(p))
