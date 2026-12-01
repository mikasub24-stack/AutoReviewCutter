# -*- coding: utf-8 -*-
"""CHI MO DUOC MOT cua so Auto Studio. Mo lan thu hai: dua cua so dang chay len truoc + hien thong bao «da mo roi», roi thoat (khong mo them ban nua).
Windows: mutex ten (theo phien dang nhap). Linux/macOS: khoa tep (de thu). Dat bien moi truong AUTOSTUDIO_MULTI=1 de cho mo nhieu ban (dev). Khong import tkinter khi o Windows."""
import os, sys, time

MUTEX = "Local\\AutoStudio_SingleInstance_v1"
_held = []                                   # giu handle / tep khoa cho den khi tien trinh thoat (he dieu hanh tu nha)


def acquire(name=MUTEX, lock_dir=None):
    """True = day la ban DAU TIEN (da giu khoa); False = da co ban khac dang chay."""
    if os.name == "nt":
        try:
            import ctypes
            from ctypes import wintypes
            k32 = ctypes.WinDLL("kernel32", use_last_error=True)
            k32.CreateMutexW.restype = wintypes.HANDLE
            k32.CreateMutexW.argtypes = [wintypes.LPVOID, wintypes.BOOL, wintypes.LPCWSTR]
            k32.CloseHandle.argtypes = [wintypes.HANDLE]
            ctypes.set_last_error(0)
            h = k32.CreateMutexW(None, False, name)
            err = ctypes.get_last_error()
            if not h:
                return True                  # khong tao duoc mutex (hiem) -> cho chay, dung chan nguoi dung
            if err == 183:                   # ERROR_ALREADY_EXISTS
                k32.CloseHandle(h)
                return False
            _held.append(h)
            return True
        except Exception:
            return True
    try:
        import fcntl, tempfile
        uid = os.getuid() if hasattr(os, "getuid") else 0
        f = open(os.path.join(lock_dir or tempfile.gettempdir(), "autostudio_%s_%s.lock" % (name.split("\\")[-1], uid)), "a+")
        try:
            fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            f.close()
            return False
        _held.append(f)
        return True
    except Exception:
        return True


def focus_existing(prefix):
    """Windows: dua cua so Auto Studio dang chay len truoc (neu dang thu nho thi phuc hoi). True neu thay cua so."""
    if os.name != "nt":
        return False
    try:
        import ctypes
        from ctypes import wintypes
        u = ctypes.WinDLL("user32", use_last_error=True)
        H = wintypes.HWND
        u.IsWindowVisible.argtypes = u.IsIconic.argtypes = u.SetForegroundWindow.argtypes = [H]
        u.ShowWindow.argtypes = [H, ctypes.c_int]
        u.GetWindowTextW.argtypes = u.GetClassNameW.argtypes = [H, wintypes.LPWSTR, ctypes.c_int]
        found = []
        proc = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

        def cb(hwnd, _lp):
            if not u.IsWindowVisible(hwnd):
                return True
            t, c = ctypes.create_unicode_buffer(256), ctypes.create_unicode_buffer(64)
            u.GetWindowTextW(hwnd, t, 256)
            u.GetClassNameW(hwnd, c, 64)
            if c.value == "TkTopLevel" and t.value.startswith(prefix):          # cua so chinh cua tkinter
                found.append(hwnd)
                return False
            return True
        u.EnumWindows(proc(cb), 0)
        if not found:
            return False
        if u.IsIconic(found[0]):
            u.ShowWindow(found[0], 9)        # SW_RESTORE
        u.SetForegroundWindow(found[0])
        return True
    except Exception:
        return False


def notice(title, text):
    if os.name == "nt":
        try:
            import ctypes
            ctypes.windll.user32.MessageBoxW(0, text, title, 0x40 | 0x40000)       # MB_ICONINFORMATION | MB_TOPMOST
            return
        except Exception:
            pass
    try:
        import tkinter as tk
        from tkinter import messagebox
        r = tk.Tk()
        r.withdraw()
        messagebox.showinfo(title, text, parent=r)
        r.destroy()
    except Exception:
        print("%s: %s" % (title, text), file=sys.stderr)


def guard(wait=1.5, exit_code=0, name=MUTEX, show=True):
    """Goi ngay luc khoi dong. Ban dau tien: tra ve binh thuong. Da co ban khac: doi toi da `wait` giay (ban cu co the dang thoat — khoi dong lai / cap nhat), neu van con thi bao «da mo roi» va THOAT.
    Tra ve True neu duoc phep chay."""
    if os.environ.get("AUTOSTUDIO_MULTI"):
        return True
    end = time.time() + max(0.0, wait)
    while True:
        if acquire(name):
            return True
        if time.time() >= end:
            break
        time.sleep(0.2)
    if show:
        try:
            import appinfo
            nm = appinfo.NAME
        except Exception:
            nm = "Auto Studio"
        focus_existing(nm)
        notice(nm, "%s đang mở rồi.\n\nKhông cần mở thêm — dùng cửa sổ đang chạy (nhìn dưới thanh taskbar).\nNếu không thấy cửa sổ nào: mở Task Manager, tắt «%s» rồi mở lại." % (nm, nm))
    sys.exit(exit_code)
