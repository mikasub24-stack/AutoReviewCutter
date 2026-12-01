# -*- coding: utf-8 -*-
"""Tim / mo trinh duyet that (Chrome, Coc Coc, Edge, Brave) co cong debug + profile rieng (nho dang nhap)."""
import os, shlex, shutil, socket, subprocess, sys, time

from . import store

PORT = 9333
BROWSERS = ["Tự động (Chrome → Cốc Cốc → Edge → Brave)", "Google Chrome", "Cốc Cốc", "Microsoft Edge", "Brave"]

if os.name == "nt":                       # khong hien cua so console khi goi chuong trinh con (ban dong goi .exe)
    _oi = subprocess.Popen.__init__

    def _pi(self, *a, **k):
        k["creationflags"] = k.get("creationflags", 0) | 0x08000000
        _oi(self, *a, **k)
    subprocess.Popen.__init__ = _pi


def _mac(*apps):
    """macOS: duong dan chuong trinh ben trong goi .app, o /Applications va ~/Applications. apps = (ten goi .app, ten file chay)."""
    if sys.platform != "darwin":
        return []
    roots = ("/Applications", os.path.join(os.path.expanduser("~"), "Applications"))
    return [os.path.join(r, a + ".app", "Contents", "MacOS", exe) for r in roots for a, exe in apps]


def _mac_scan(key):
    """macOS: tim trinh duyet theo TEN goi .app (bo dau, bo khoang trang, khong phan biet hoa thuong), vd 'coccoc' khop 'CocCoc.app' va 'Cốc Cốc.app'.
    Dung khi duong dan co dinh khong khop (ten .app hay doi giua cac ban). Tra ve cac tep chay trong Contents/MacOS."""
    if sys.platform != "darwin":
        return []
    import unicodedata
    out = []
    for root in ("/Applications", os.path.join(os.path.expanduser("~"), "Applications")):
        try:
            names = sorted(os.listdir(root))
        except OSError:
            continue
        for n in names:
            if not n.endswith(".app"):
                continue
            plain = "".join(ch for ch in unicodedata.normalize("NFD", n[:-4]) if not unicodedata.combining(ch)).lower().replace(" ", "")
            if key in plain:
                d = os.path.join(root, n, "Contents", "MacOS")
                try:
                    out += [os.path.join(d, f) for f in sorted(os.listdir(d)) if os.path.isfile(os.path.join(d, f))]
                except OSError:
                    pass
    return out


def browser_paths(choice=0):
    env = [os.environ.get(k, "") for k in ("PROGRAMFILES", "PROGRAMFILES(X86)", "LOCALAPPDATA")]

    def win(*rel):
        return [os.path.join(b, *rel) for b in env if b]
    P = {1: win("Google", "Chrome", "Application", "chrome.exe") + _mac(("Google Chrome", "Google Chrome"), ("Chromium", "Chromium")) +
         [shutil.which(x) or "" for x in ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser")],
         2: win("CocCoc", "Browser", "Application", "browser.exe") + _mac(("CocCoc", "CocCoc"), ("Cốc Cốc", "CocCoc")) + _mac_scan("coccoc"),
         3: win("Microsoft", "Edge", "Application", "msedge.exe") + _mac(("Microsoft Edge", "Microsoft Edge")),
         4: win("BraveSoftware", "Brave-Browser", "Application", "brave.exe") + _mac(("Brave Browser", "Brave Browser")) + _mac_scan("brave")}
    order = [choice] if choice in P else [1, 2, 3, 4]
    return [p for k in order for p in P[k] if p]


def find_browser(choice=0):
    test = os.environ.get("SUBVOICE_BROWSER_EXE")          # chi dung de kiem thu
    if test:
        return test
    for p in browser_paths(choice):
        if os.path.exists(p):
            return p
    return ""


def port_open(port=PORT):
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=0.6):
            return True
    except Exception:
        return False


def launch(choice=0, url="about:blank", port=PORT, profile=None, log=print, hide=False):
    """Mo trinh duyet voi cong debug. Tra ve Popen. Neu cong da mo san thi khong mo them (tra ve None)."""
    if port_open(port):
        return None
    exe = find_browser(choice)
    if not exe:
        msg = "Không tìm thấy trình duyệt đã chọn (%s). Hãy chọn trình duyệt khác hoặc cài Chrome." % BROWSERS[choice if 0 <= choice < len(BROWSERS) else 0]
        if sys.platform == "darwin":
            msg += (" Trên Mac: tải Google Chrome tại google.com/chrome, mở file .dmg và KÉO Chrome vào thư mục Applications (Ứng dụng), "
                    "mở Chrome một lần rồi thoát (Cmd+Q), quay lại đây thử lại. Safari và Firefox không dùng được.")
        raise RuntimeError(msg)
    profile = profile or store.PROFILE
    os.makedirs(profile, exist_ok=True)
    args = [exe, "--remote-debugging-port=%d" % port, "--user-data-dir=" + profile, "--no-first-run", "--no-default-browser-check"]
    if hide:                                                       # 'Chay nen': mo ra la da thu nho xuong taskbar (khong nhay len man hinh)
        args.append("--start-minimized")
    extra = os.environ.get("SUBVOICE_BROWSER_ARGS")                # chi dung de kiem thu (vd --headless=new --no-sandbox)
    if extra:
        args += shlex.split(extra)
    args.append(url)
    return subprocess.Popen(args, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def open_url(url, port=PORT):
    """Mo them 1 tab toi 'url' trong trinh duyet dang chay (qua cong debug)."""
    import urllib.request
    try:
        req = urllib.request.Request("http://127.0.0.1:%d/json/new?%s" % (port, url), method="PUT")
        urllib.request.urlopen(req, timeout=5).read()
        return True
    except Exception:
        return False


def open_for_login(site, choice=0, log=print):
    """Mo trinh duyet (profile rieng cua SubVoice) toi trang chat de ban dang nhap 1 lan. Khong can Playwright."""
    url = site.get("url") or "about:blank"
    if port_open():
        open_url(url)
        log("Trình duyệt SubVoice đang mở sẵn — đã mở thêm một tab tới %s. Hãy đăng nhập trong cửa sổ đó." % site.get("name", url))
        return None
    p = launch(choice, url, log=log)
    log("Đã mở trình duyệt tới %s. Đăng nhập trong cửa sổ đó (chỉ cần 1 lần, lần sau tự nhớ), rồi để nguyên cửa sổ và bấm 'Bắt đầu dịch'." % site.get("name", url))
    return p


def connect(pw, choice=0, url="about:blank", wait=20, log=print, hide=False):
    """Ket noi Playwright toi trinh duyet qua CDP; chua chay thi tu mo. Tra ve (browser, popen|None)."""
    proc = None
    if not port_open():
        proc = launch(choice, url, log=log, hide=hide)
    last = None
    t0 = time.time()
    while time.time() - t0 < wait:
        try:
            return pw.chromium.connect_over_cdp("http://127.0.0.1:%d" % PORT), proc
        except Exception as e:
            last = e
            time.sleep(0.5)
    raise RuntimeError("Không kết nối được trình duyệt (cổng %d). Nếu bạn đang mở cửa sổ trình duyệt của SubVoice ở chế độ khác, hãy đóng nó rồi thử lại. (%s)" % (PORT, str(last)[:100]))
