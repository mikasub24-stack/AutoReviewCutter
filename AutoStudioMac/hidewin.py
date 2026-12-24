# -*- coding: utf-8 -*-
"""Windows: MOI tien trinh con (ffmpeg, powershell, nvidia-smi, taskkill...) chay AN, khong bat cua so console den.
Goi install() mot lan luc mo app: subprocess.Popen nao khong tu dat co cua so thi duoc them CREATE_NO_WINDOW.
Khong dung STARTUPINFO an cua so: chuong trinh co giao dien (bo cai Setup, chinh AutoStudio khi khoi dong lai) van hien binh thuong."""
import os
import subprocess

CREATE_NO_WINDOW = 0x08000000
DETACHED_PROCESS = 0x00000008
CREATE_NEW_CONSOLE = 0x00000010
_done = [False]


def flags_for(flags):
    """Co tao tien trinh -> co da them CREATE_NO_WINDOW (tru khi nguoi goi da chon console rieng / tach roi)."""
    try:
        flags = int(flags or 0)
    except (TypeError, ValueError):
        flags = 0
    if flags & (DETACHED_PROCESS | CREATE_NEW_CONSOLE | CREATE_NO_WINDOW):
        return flags
    return flags | CREATE_NO_WINDOW


def install(force=False):
    """Vá subprocess.Popen (chi Windows, mot lan). force=True de kiem thu tren may khac."""
    if _done[0] or (os.name != "nt" and not force):
        return False
    orig = subprocess.Popen.__init__

    def __init__(self, *args, **kw):
        if "creationflags" in kw:
            kw["creationflags"] = flags_for(kw["creationflags"])
        elif len(args) < 13:                       # creationflags la doi so vi tri thu 13 (hiem khi truyen theo vi tri)
            kw["creationflags"] = flags_for(0)
        return orig(self, *args, **kw)
    __init__._hidewin = True
    subprocess.Popen.__init__ = __init__
    _done[0] = True
    return True
