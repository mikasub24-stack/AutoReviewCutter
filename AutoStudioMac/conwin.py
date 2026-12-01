# -*- coding: utf-8 -*-
"""Cua so console den (giong tool TTS cu) de liet ke cac dong loi '1: ...', '2: ...'. Ban .exe chay khong co console nen cua so nay duoc mo khi can;
nut X cua no bi vo hieu hoa (bam X se tat ca chuong trinh) - dung nut 'An console' hoac thu nho cua so."""
import os, sys

_S = {"hwnd": None, "ours": False, "h": None, "k": None, "u": None}


def _apis():
    import ctypes
    from ctypes import c_void_p, c_uint32, c_int, c_wchar_p, POINTER
    k = ctypes.WinDLL("kernel32", use_last_error=True)
    u = ctypes.WinDLL("user32", use_last_error=True)
    k.GetConsoleWindow.restype = c_void_p
    k.AllocConsole.restype = c_int
    k.SetConsoleTitleW.argtypes = [c_wchar_p]
    k.CreateFileW.restype = c_void_p
    k.CreateFileW.argtypes = [c_wchar_p, c_uint32, c_uint32, c_void_p, c_uint32, c_uint32, c_void_p]
    k.GetConsoleMode.argtypes = [c_void_p, POINTER(c_uint32)]
    k.SetConsoleMode.argtypes = [c_void_p, c_uint32]
    k.WriteConsoleW.argtypes = [c_void_p, c_wchar_p, c_uint32, POINTER(c_uint32), c_void_p]
    u.GetSystemMenu.restype = c_void_p
    u.GetSystemMenu.argtypes = [c_void_p, c_int]
    u.DeleteMenu.argtypes = [c_void_p, c_uint32, c_uint32]
    u.ShowWindow.argtypes = [c_void_p, c_int]
    return k, u


def open_console(title=None):
    """Mo (hoac hien lai) cua so console. True neu ghi duoc vao console that."""
    if os.name != "nt":
        return False
    try:
        import ctypes
        k, u = _S["k"], _S["u"]
        if k is None:
            k, u = _S["k"], _S["u"] = _apis()
        hwnd = k.GetConsoleWindow()
        if not hwnd:
            if not k.AllocConsole():
                return False
            hwnd = k.GetConsoleWindow()
            _S["ours"] = True
            menu = u.GetSystemMenu(hwnd, 0)
            if menu:
                u.DeleteMenu(menu, 0xF060, 0)                     # SC_CLOSE: bo nut X
            import appinfo
            k.SetConsoleTitleW(title or ("%s - console" % appinfo.NAME))
        _S["hwnd"] = hwnd
        u.ShowWindow(hwnd, 5)                                       # SW_SHOW
        if _S["h"] is None:
            h = k.CreateFileW("CONOUT$", 0xC0000000, 3, None, 3, 0, None)
            if not h or h == ctypes.c_void_p(-1).value:
                return False
            mode = ctypes.c_uint32()
            if k.GetConsoleMode(h, ctypes.byref(mode)):
                k.SetConsoleMode(h, mode.value | 0x0004)           # ENABLE_VIRTUAL_TERMINAL_PROCESSING: cho phep mau
            _S["h"] = h
        return True
    except Exception:
        return False


def hide_console():
    if os.name == "nt" and _S["ours"] and _S["hwnd"] and _S["u"]:
        try:
            _S["u"].ShowWindow(_S["hwnd"], 0)
        except Exception:
            pass


def write(text):
    """Ghi vao console (Unicode, khong phu thuoc code page). Neu khong co console that thi in ra stdout."""
    text = text.replace("\r\n", "\n").replace("\n", "\r\n") if _S["h"] else text
    if _S["h"] and _S["k"]:
        import ctypes
        try:
            n = ctypes.c_uint32()
            for i in range(0, len(text), 8000):
                part = text[i:i + 8000]
                _S["k"].WriteConsoleW(_S["h"], part, len(part), ctypes.byref(n), None)
            return
        except Exception:
            pass
    try:
        sys.stdout.write(text if text.endswith("\n") else text + "\n")
        sys.stdout.flush()
    except Exception:
        pass
