# -*- coding: utf-8 -*-
"""Tìm các trình duyệt (nhân Chromium) đã cài trên máy + mở một trình duyệt để tiện ích YT Cookie Exporter quét hộ. Không dùng tkinter.
Chỉ mở đúng trình duyệt trong danh sách này (đường dẫn cố định, không chạy lệnh người dùng nhập)."""
import os, shutil, subprocess, sys

# mã -> (tên hiển thị, các đường dẫn tương đối trong ProgramFiles / ProgramFiles(x86) / LocalAppData, tên lệnh trên PATH)
_WIN = {
    "chrome": ("Chrome", [r"Google\Chrome\Application\chrome.exe"], ("chrome", "google-chrome")),
    "edge": ("Edge", [r"Microsoft\Edge\Application\msedge.exe"], ("msedge", "microsoft-edge")),
    "coccoc": ("Cốc Cốc", [r"CocCoc\Browser\Application\browser.exe"], ()),
    "brave": ("Brave", [r"BraveSoftware\Brave-Browser\Application\brave.exe"], ("brave", "brave-browser")),
}
ORDER = ("chrome", "edge", "coccoc", "brave")


def _roots():
    out = []
    for k in ("ProgramFiles", "ProgramFiles(x86)", "LOCALAPPDATA"):
        v = os.environ.get(k)
        if v and v not in out:
            out.append(v)
    return out


_MAC = {
    "chrome": ["/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"],
    "edge": ["/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge"],
    "coccoc": ["/Applications/CocCoc.app/Contents/MacOS/CocCoc", "/Applications/Cốc Cốc.app/Contents/MacOS/CocCoc"],
    "brave": ["/Applications/Brave Browser.app/Contents/MacOS/Brave Browser"],
}


def find(code):
    """Đường dẫn chương trình của trình duyệt `code` (chrome / edge / coccoc / brave) hoặc '' nếu chưa cài."""
    spec = _WIN.get(code)
    if not spec:
        return ""
    if sys.platform == "darwin":
        home = os.path.expanduser("~")
        for p in _MAC.get(code, []):
            for root in ("", home):
                q = os.path.join(root, p.lstrip("/")) if root else p
                if os.path.isfile(q):
                    return q
    if sys.platform == "darwin":                                   # ten .app khac du kien (vd «Cốc Cốc.app» hay «CocCoc.app»): quet theo ten
        from subvoice import browser as _sb
        key = {"coccoc": "coccoc", "brave": "brave", "edge": "microsoftedge", "chrome": "googlechrome"}.get(code, "")
        for q in (_sb._mac_scan(key) if key else []):
            return q
    for root in _roots():
        for rel in spec[1]:
            p = os.path.join(root, rel)
            if os.path.isfile(p):
                return p
    for cmd in spec[2]:
        p = shutil.which(cmd)
        if p:
            return p
    return ""


def installed():
    """[(mã, tên, đường dẫn)] các trình duyệt tìm thấy, theo thứ tự Chrome, Edge, Cốc Cốc, Brave."""
    out = []
    for code in ORDER:
        p = find(code)
        if p:
            out.append((code, _WIN[code][0], p))
    return out


def is_running(code):
    """Trình duyệt `code` đang chạy sẵn trên máy chưa? (Windows: tasklist theo tên chương trình; nơi khác: pgrep). Không chắc -> False.
    Dùng để KHÔNG mở thêm một cửa sổ trình duyệt khi người dùng đã mở sẵn."""
    p = find(code)
    if not p:
        return False
    exe = os.path.basename(p.replace("\\", "/"))
    try:
        if sys.platform == "win32":
            r = subprocess.run(["tasklist", "/FI", "IMAGENAME eq " + exe, "/NH", "/FO", "CSV"], capture_output=True, text=True, timeout=8,
                               creationflags=0x08000000, stdin=subprocess.DEVNULL)          # CREATE_NO_WINDOW
            return exe.lower() in (r.stdout or "").lower()
        r = subprocess.run(["pgrep", "-x", exe[:15]], capture_output=True, text=True, timeout=5, stdin=subprocess.DEVNULL)
        return r.returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


def launch(code):
    """Mở trình duyệt `code` (đang chạy rồi thì Windows mở thêm 1 cửa sổ — nơi gọi nên kiểm is_running trước). (True, '') hoặc (False, lý do)."""
    p = find(code)
    if not p:
        return False, "Không tìm thấy %s trên máy này." % (_WIN[code][0] if code in _WIN else code)
    try:
        kw = dict(stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, close_fds=True)
        if sys.platform == "win32":
            kw["creationflags"] = 0x00000008 | 0x00000200          # DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP: không dính vào Auto Studio
        else:
            kw["start_new_session"] = True
        if sys.platform == "darwin" and ".app/" in p:
            app = p.split(".app/")[0] + ".app"          # mở bằng «open -a»: trình duyệt hiện lên đúng kiểu macOS, dùng lại hồ sơ đã cài tiện ích
            subprocess.Popen(["/usr/bin/open", "-a", app], **kw)
        else:
            subprocess.Popen([p], **kw)
        return True, ""
    except OSError as e:
        return False, "Không mở được %s: %s" % (_WIN[code][0], e)
