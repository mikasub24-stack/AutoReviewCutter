"""Keep a selected Windows video readable without permitting unlink/rename."""
import os


def _open_source(path):
    if os.name != "nt":
        return None
    import ctypes
    from ctypes import wintypes

    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    create = k32.CreateFileW
    create.argtypes = (wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD,
                       wintypes.LPVOID, wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE)
    create.restype = wintypes.HANDLE
    flags = 0x80                        # FILE_ATTRIBUTE_NORMAL
    read = 0x80000000                   # GENERIC_READ
    share = 0x01 | 0x02                 # FILE_SHARE_READ | FILE_SHARE_WRITE, not FILE_SHARE_DELETE
    handle = create(path, read, share, None, 3, flags, None)  # OPEN_EXISTING
    if handle == ctypes.c_void_p(-1).value:
        raise ctypes.WinError(ctypes.get_last_error())
    return handle


def _close_source(handle):
    if handle is None:
        return
    import ctypes
    from ctypes import wintypes

    close = ctypes.WinDLL("kernel32", use_last_error=True).CloseHandle
    close.argtypes = (wintypes.HANDLE,)
    close.restype = wintypes.BOOL
    if not close(handle):
        raise ctypes.WinError(ctypes.get_last_error())


class SourceLock:
    """Replace only after the new handle is acquired; a failed pick keeps protection."""
    def __init__(self):
        self._path = ""
        self._handle = None

    @property
    def protected(self):
        return self._handle is not None

    def replace(self, path):
        path = os.path.abspath(os.fspath(path))
        if os.path.normcase(path) == os.path.normcase(self._path):
            return
        other = _open_source(path)
        try:
            _close_source(self._handle)
        except OSError:
            _close_source(other)
            raise
        self._path, self._handle = path, other

    def close(self):
        _close_source(self._handle)
        self._path, self._handle = "", None
