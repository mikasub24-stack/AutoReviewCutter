# -*- coding: utf-8 -*-
"""Nhận ra TRÌNH DUYỆT nào đang gọi cầu nối, theo tiến trình giữ kết nối (không dựa vào User-Agent).

Vì sao: Cốc Cốc nay dùng User-Agent giống hệt Chrome, Brave cũng vậy -> tiện ích trong Cốc Cốc tự khai là «chrome» và việc giao cho «Cốc Cốc» không bao giờ
tới nơi. Kết nối từ tiện ích tới 127.0.0.1:47653 do tiến trình mạng của CHÍNH trình duyệt đó mở (cùng tên chương trình: chrome.exe / msedge.exe / browser.exe
của Cốc Cốc / brave.exe...), nên hỏi hệ điều hành «cổng nguồn này là của tiến trình nào» là biết.
Windows: netstat + tasklist. Linux: /proc (dùng cho test). Không biết thì trả '' (cầu nối quay về cách cũ: tin lời tiện ích). Không dùng tkinter."""
import os, re, subprocess, sys, time

_EXE_CODE = {
    "chrome": "chrome", "google-chrome": "chrome", "google-chrome-stable": "chrome", "chromium": "chrome", "chromium-browser": "chrome",
    "msedge": "edge", "microsoft-edge": "edge", "microsoft-edge-stable": "edge",
    "browser": "coccoc", "coccoc": "coccoc", "coc_coc_browser": "coccoc",
    "brave": "brave", "brave-browser": "brave",
    "opera": "opera", "vivaldi": "vivaldi",
}
_CACHE = {}                      # (cổng nguồn, cổng cầu nối) -> (thời điểm, mã)
CACHE_TTL = 120


def exe_to_code(name):
    """'browser.exe' -> 'coccoc'; 'chrome' -> 'chrome'; không biết -> ''."""
    n = os.path.basename(str(name or "").replace("\\", "/")).strip().lower()
    if n.endswith(".exe"):
        n = n[:-4]
    return _EXE_CODE.get(n, "")


def parse_netstat(text, cport, sport):
    """PID của kết nối 127.0.0.1:cport -> 127.0.0.1:sport trong kết quả `netstat -ano` (0 nếu không thấy)."""
    for ln in (text or "").splitlines():
        p = ln.split()
        if len(p) >= 5 and p[0].upper().startswith("TCP"):
            lp = p[1].rsplit(":", 1)[-1]
            rp = p[2].rsplit(":", 1)[-1]
            if lp == str(cport) and rp == str(sport) and p[-1].isdigit():
                return int(p[-1])
    return 0


def parse_tasklist(text):
    """Tên chương trình từ `tasklist /FO CSV /NH` ('"browser.exe","1234",...') hoặc ''."""
    m = re.match(r'\s*"([^"]+)"', (text or "").strip())
    return m.group(1) if m else ""


def _win_name(cport, sport):
    kw = dict(capture_output=True, text=True, timeout=6, creationflags=0x08000000, stdin=subprocess.DEVNULL)
    r = subprocess.run(["netstat", "-ano", "-p", "TCP"], **kw)
    pid = parse_netstat(r.stdout, cport, sport)
    if not pid:
        return ""
    r = subprocess.run(["tasklist", "/FI", "PID eq %d" % pid, "/NH", "/FO", "CSV"], **kw)
    return parse_tasklist(r.stdout)


def _linux_name(cport, sport):
    inode = ""
    try:
        with open("/proc/net/tcp") as f:
            next(f)
            for ln in f:
                p = ln.split()
                lp = int(p[1].split(":")[1], 16)
                rp = int(p[2].split(":")[1], 16)
                if lp == cport and rp == sport:
                    inode = p[9]
                    break
    except (OSError, StopIteration, ValueError, IndexError):
        return ""
    if not inode or inode == "0":
        return ""
    want = "socket:[%s]" % inode
    for pid in os.listdir("/proc"):
        if not pid.isdigit():
            continue
        try:
            for fd in os.listdir("/proc/%s/fd" % pid):
                if os.readlink("/proc/%s/fd/%s" % (pid, fd)) == want:
                    with open("/proc/%s/comm" % pid) as f:
                        return f.read().strip()
        except OSError:
            continue
    return ""


def process_name(cport, sport):
    try:
        if sys.platform == "win32":
            return _win_name(cport, sport)
        if sys.platform.startswith("linux"):
            return _linux_name(cport, sport)
    except (OSError, subprocess.SubprocessError, ValueError):
        pass
    return ""


def peer_browser(cport, sport):
    """Mã trình duyệt ('chrome' / 'edge' / 'coccoc' / 'brave' / ...) của tiến trình đang giữ kết nối tới cầu nối, '' nếu không xác định được."""
    key = (cport, sport)
    now = time.time()
    hit = _CACHE.get(key)
    if hit and now - hit[0] < CACHE_TTL:
        return hit[1]
    code = exe_to_code(process_name(cport, sport))
    if len(_CACHE) > 200:
        _CACHE.clear()
    _CACHE[key] = (now, code)
    return code
