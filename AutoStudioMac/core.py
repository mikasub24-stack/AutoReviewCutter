# -*- coding: utf-8 -*-
"""Tab «Tai video» cua Auto Studio - PHAN XU LY (khong co giao dien, test duoc tren may khong co tkinter).
Chuyen tu cong cu YT Downloader: yt-dlp (YouTube, Bilibili, TikTok...), che do Sieu toc bang aria2c (16 ket noi), Douyin tai thang tu trang share,
cookie (quet trinh duyet / dan tay / nap file), tai song song, tam dung / tiep tuc, tu thu lai.
Engine KHONG dung tkinter: moi su kien (tien do, doi trang thai, log...) dua vao hang doi Engine.q de giao dien (tab.py) doc ra."""
import os, re, sys, json, time, queue, threading, subprocess, shutil
import urllib.request, urllib.error, urllib.parse
from collections import deque

NOWIN = 0x08000000 if os.name == "nt" else 0

ARIA_PROCS = {}              # id luong -> tien trinh aria2c dang chay (de tam dung / thoat)

BROWSERS = ["chrome", "edge", "firefox", "brave", "opera", "vivaldi", "chromium", "whale"] + (["safari"] if sys.platform == "darwin" else [])
COOKIE_DOMAINS = ("youtube.com", "google.com", "douyin.com", "tiktok.com", "bilibili.com")
LOGIN_COOKIES = {"SAPISID", "__Secure-3PSID", "LOGIN_INFO", "SID"}


def _fmt(h):
    return f"bv*[height<={h}][ext=mp4]+ba[ext=m4a]/bv*[height<={h}]+ba/b[height<={h}]/b"


# ten: (dinh dang yt-dlp, dinh dang ghep, chi am thanh)
QUALITIES = {
    "Tốt nhất tương thích (MP4)": ("bv*[ext=mp4]+ba[ext=m4a]/bv*+ba/b", "mp4", False),
    "Cao nhất (4K/8K, MKV)": ("bv*+ba/b", "mkv", False),
    "Tối đa 1080p (MP4)": (_fmt(1080), "mp4", False),
    "Tối đa 720p (MP4)": (_fmt(720), "mp4", False),
    "Tối đa 480p (MP4)": (_fmt(480), "mp4", False),
    "Chỉ âm thanh (MP3)": ("bestaudio/best", "mp4", True),
}
# ten: (so manh tai dong thoi, http_chunk_size, dung aria2c)
SPEED_MODES = {"Thường": (1, None, False), "Nhanh (8 luồng)": (8, 10 * 1024 * 1024, False),
               "Tối đa (không giới hạn luồng)": (64, 10 * 1024 * 1024, False), "Siêu tốc (aria2c)": (16, None, True)}
ARIA_NAME = "Siêu tốc (aria2c)"
DEFAULT_SPEED = "Tối đa (không giới hạn luồng)"
UNLIMITED = "Không giới hạn"
MAX_TRIES = 5
FILTERS = ["Tất cả", "✔ Đã lưu", "✘ Lỗi", "⏳ Đang tải / chờ", "❚❚ Tạm dừng"]
PARALLEL_VALUES = ["1", "2", "3", "4", "5", "6", "8", "10", "15", "20", "30", "50", UNLIMITED]

BILI_RX = re.compile(r"bilibili\.com|b23\.tv", re.I)
YT_RX = re.compile(r"youtube\.com|youtu\.be|youtube-nocookie\.com", re.I)
# YouTube khong tra dinh dang nao dung duoc (cookie hong, client bi chan, thieu PO token...): yt-dlp bao mot trong cac cau nay
FORMAT_ERR = ("requested format is not available", "only images are available", "no video formats found", "no formats found")
# canh bao yt-dlp luon hien o nhat ky (khong can bat verbose): chinh la nguyen nhan that cua loi "khong co dinh dang"
KEY_WARN = ("cookie", "javascript", "js runtime", "po token", "sabr", "only images", "sign in", "not a bot", "format", "retrying", "got error", "timed out", "incompleteread")


def is_youtube(u):
    return bool(YT_RX.search(u or ""))


def is_format_error(e):
    low = str(e).lower()
    return any(k in low for k in FORMAT_ERR)


# May chu cat ket noi giua chung (Bilibili hay gap: «Got error: 522077 bytes read, ... more expected» = IncompleteRead): loi mang chu khong phai loi video
NET_ERR = ("incompleteread", "bytes read", "connection broken", "connection reset", "connection aborted", "remote end closed", "remotedisconnected",
           "chunkedencodingerror", "timed out", "eof occurred", "got error", "ssl:", "sslerror")
NET_PAUSE = 3                  # giay nghi truoc moi cach thu lai (test dat 0)


def is_net_error(e):
    low = str(e).lower()
    return any(k in low for k in NET_ERR)


def net_variants():
    """Cac cach tai on dinh hon khi may chu cat ket noi giua chung: (ten hien cho nguoi dung, tuy chon yt-dlp doi them; gia tri None = bo tuy chon).
    Doan nho + 1 luong de moi ket noi ngan va chi tai lai dung doan hong; ep IPv4 vi mot so nut CDN loi qua IPv6; cuoi cung tai lien mot mach."""
    return [("đoạn nhỏ 1 MB, 1 luồng", {"http_chunk_size": 1 << 20, "concurrent_fragment_downloads": 1, "retries": 40, "fragment_retries": 40, "socket_timeout": 15, "throttledratelimit": 50 * 1024}),
            ("ép IPv4, đoạn 512 KB", {"source_address": "0.0.0.0", "http_chunk_size": 512 << 10, "concurrent_fragment_downloads": 1, "retries": 60, "fragment_retries": 60, "socket_timeout": 15, "throttledratelimit": 50 * 1024}),
            ("ép IPv4, tải liền một mạch", {"source_address": "0.0.0.0", "http_chunk_size": None, "concurrent_fragment_downloads": 1, "retries": 40, "fragment_retries": 40, "socket_timeout": 20})]


def yt_variants(use_cookie):
    """Cac cach lay link khac khi cach mac dinh khong ra dinh dang nao: (ten hien cho nguoi dung, dung cookie?, player_client).
    Cookie hong / het han la nguyen nhan hay gap nhat -> thu bo cookie truoc; roi doi client (Android VR khong can PO token,
    TV va iOS/mweb la duong du phong). Ten client la cua yt-dlp; ten khong co thi yt-dlp tu bo qua, khong loi."""
    out = []
    if use_cookie:
        out.append(("bỏ cookie", False, None))
    out.append(("Android VR, không cookie", False, ["android_vr", "tv"]))
    if use_cookie:
        out.append(("TV + cookie", True, ["tv", "web_safari"]))
    out.append(("iOS / web di động, không cookie", False, ["ios", "mweb"]))
    return out
DOUYIN_RX = re.compile(r"douyin\.com|iesdouyin\.com", re.I)
COOKIE_SITE_RX = re.compile(r"douyin|tiktok|bilibili|b23\.tv", re.I)          # cac trang luon dung cookie neu co
UA_MOBILE = ("Mozilla/5.0 (iPhone; CPU iPhone OS 16_6 like Mac OS X) AppleWebKit/605.1.15 "
             "(KHTML, like Gecko) Version/16.6 Mobile/15E148 Safari/604.1")
UA_DESKTOP = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"

BUSY_STATES = ("Đang tải", "Hàng đợi", "Thử lại")
ACTIVE_STATES = ("Đang tải", "Đang xử lý...", "Đang dừng...", "Hàng đợi", "Thử lại")


class Cancelled(Exception):
    pass


class QLogger:
    """Logger cho yt-dlp: chi day canh bao / loi len nhat ky khi verbose."""

    def __init__(self, q, verbose):
        self.q, self.verbose = q, verbose

    def debug(self, m): pass
    def info(self, m): pass

    def warning(self, m):
        if self.verbose or any(k in str(m).lower() for k in KEY_WARN):
            self.q.put(("log", "⚠ " + str(m)[:300]))

    def error(self, m):
        if self.verbose:
            self.q.put(("log", "✘ " + str(m)))


RETRY_RX = re.compile(r"Retrying \((\d+)/(\d+|inf)\)", re.I)


class ItemLogger(QLogger):
    """Logger cua MOT muc tai: yt-dlp bao «Got error: ... Retrying (3/25)...» thi ghi vao muc de bang hien «đang nối lại lần 3/25» (khong thi nguoi dung chi thay % dung yen)."""

    def __init__(self, q, it, iid):
        super().__init__(q, False)
        self.it, self.iid = it, iid

    def _retry(self, m):
        m_ = RETRY_RX.search(str(m))
        if m_:
            self.it["retry"], self.it["retry_at"] = "%s/%s" % (m_.group(1), m_.group(2)), time.time()
            self.q.put(("refresh", self.iid))
            return True
        return False

    def debug(self, m):                                   # yt-dlp gui «[download] Got error: ... Retrying (3/25)...» qua to_screen = logger.debug (khong phai warning)
        if self._retry(m) and "retrying" in str(m).lower():
            self.q.put(("log", "↻ " + str(m)[:300]))

    def info(self, m):
        self.debug(m)

    def warning(self, m):
        self._retry(m)
        super().warning(m)


def fmt_speed(bps):
    if not bps:
        return "0 KB/s"
    return f"{bps / 1048576:.2f} MB/s" if bps >= 1048576 else f"{bps / 1024:.0f} KB/s"


def fmt_eta(s):
    if s is None:
        return "--:--"
    s = int(s)
    return f"{s // 60:02d}:{s % 60:02d}" if s < 3600 else f"{s // 3600}:{(s % 3600) // 60:02d}:{s % 60:02d}"


# Link may chu video cua Douyin (vd https://v3-web.douyinvod.com/.../video/tos/...): da la link tai truc tiep, khong co trang Douyin de hoi.
DOUYIN_CDN_RX = re.compile(r"^https?://[^/\s]*douyinvod\.com/", re.I)


def is_douyin_cdn(u):
    return bool(DOUYIN_CDN_RX.search(u or ""))


def is_douyin(u):
    return bool(DOUYIN_RX.search(u)) or is_douyin_cdn(u)


def have_ytdlp():
    try:
        import yt_dlp  # noqa
        return True
    except Exception:
        return False


def ytdlp_version():
    try:
        from yt_dlp.version import __version__
        return __version__
    except Exception:
        return ""


# ------------------------------------------------------------------ don file do dang
_LEFT_RX = re.compile(r"\.(?:part|ytdl|aria2|temp)(?:\..*)?$|\.tmpout\.[A-Za-z0-9]+$|\.fdy\.[A-Za-z0-9]+$|\.f[\w-]+\.(?:mp4|webm|m4a|mkv|mp3|aac)(?:\.part|\.aria2|\.ytdl)?$|\.part-Frag\d+", re.I)


def keep_existing(it, conf, final):
    """True = file cung ten da co VA nguoi dung tat 'Ghi de' -> bo qua (khong tai lai).
    Mac dinh (Ghi de BAT): luon tai moi roi THAY file cu, khong bao 'xong' gia."""
    return os.path.exists(final) and not it.get("failed") and not conf.get("overwrite", True)


def replace_file(src, dst):
    """Thay file cu bang file moi (os.replace); neu file cu dang bi mo o chuong trinh khac thi bao ro."""
    try:
        os.replace(src, dst)
    except PermissionError:
        raise RuntimeError("Không ghi đè được «%s» — file cũ đang mở ở chương trình khác (đóng trình phát video rồi tải lại)." % os.path.basename(dst))


def cleanup_leftovers(folder, base_name, keep=()):
    """Tai xong -> don cac file do dang cua CHINH tap nay (.part, .aria2, .fdy.mp4, .f137.mp4...) de khong de lai file thua cung ten."""
    try:
        pre = base_name + "."
        keepl = {os.path.basename(k).lower() for k in keep}
        for f in os.listdir(folder):
            if f.lower().startswith(pre.lower()) and f.lower() not in keepl and _LEFT_RX.search(f[len(base_name):]):
                try:
                    os.remove(os.path.join(folder, f))
                except OSError:
                    pass
    except Exception:
        pass


# ------------------------------------------------------------------ cookie
def cookies_to_netscape(text):
    text = text.strip()
    if "\t" in text:
        if not text.lstrip().startswith("#"):
            text = "# Netscape HTTP Cookie File\n" + text
        return text + "\n"
    exp = int(time.time()) + 365 * 86400
    out = ["# Netscape HTTP Cookie File"]
    for p in re.split(r";\s*", text):
        if "=" in p:
            n, v = p.split("=", 1)
            out.append(f".youtube.com\tTRUE\t/\tTRUE\t{exp}\t{n.strip()}\t{v.strip()}")
    return "\n".join(out) + "\n"


def cookie_header(cookie_file, *doms):
    pairs = []
    try:
        with open(cookie_file, encoding="utf-8", errors="ignore") as f:
            for l in f:
                if not l.strip() or (l.startswith("#") and not l.startswith("#HttpOnly_")):
                    continue
                t = l.rstrip("\n").split("\t")
                if len(t) >= 7 and any(d in t[0] for d in doms):
                    pairs.append(f"{t[5]}={t[6]}")
    except OSError:
        pass
    return "; ".join(pairs)


def cookie_summary(cookie_file):
    """(chu, tot) mo ta file cookie: tot = True (xanh) / False (do) / None (chua co file, mau xam)."""
    if not os.path.exists(cookie_file):
        return "Chưa có cookie. Bấm 'Quét cookie' hoặc nạp file từ extension.", None
    groups = [("YouTube", "youtube.com"), ("Google", "google.com"), ("Douyin", "douyin.com"), ("TikTok", "tiktok.com"), ("Bilibili", "bilibili.com")]
    cnt, names = {g: 0 for g, _ in groups}, {g: set() for g, _ in groups}
    try:
        with open(cookie_file, encoding="utf-8", errors="ignore") as f:
            for l in f:
                if not l.strip() or (l.startswith("#") and not l.startswith("#HttpOnly_")):
                    continue
                parts = l.rstrip("\n").split("\t")
                if len(parts) < 7:
                    continue
                dom = parts[0].replace("#HttpOnly_", "")
                for g, d in groups:
                    if d in dom:
                        cnt[g] += 1
                        names[g].add(parts[5])
    except OSError:
        pass
    out = []
    for g, _ in groups:
        if not cnt[g]:
            continue
        tag = ""
        if g == "Douyin":
            tag = " ✔ttwid" if "ttwid" in names[g] else " ⚠thiếu ttwid"
        elif g == "Bilibili":
            tag = " ✔đăng nhập" if "SESSDATA" in names[g] else " (chưa đăng nhập: tải được chất lượng thấp)"
        out.append(f"{g}: {cnt[g]}{tag}")
    return "cookies.txt  →  " + ("   |   ".join(out) if out else "không có cookie YouTube/Google/Douyin/TikTok/Bilibili"), bool(out)


def write_cookie_text(cookie_file, text):
    os.makedirs(os.path.dirname(cookie_file) or ".", exist_ok=True)
    with open(cookie_file, "w", encoding="utf-8", newline="\n") as f:
        f.write(cookies_to_netscape(text))


def scan_browser_cookies(names, cookie_file, logger=None):
    """Doc cookie tu trinh duyet (yt-dlp), luu cai tot nhat vao cookie_file.
    Tra ve (ket_qua [(ten, so_cookie, da_dang_nhap, loi)], best (ten, so, dang_nhap) | None)."""
    from yt_dlp.cookies import extract_cookies_from_browser, YoutubeDLCookieJar
    results, best = [], None
    for n in names:
        try:
            jar = extract_cookies_from_browser(n, logger=logger)
            sel = [c for c in jar if c.domain and any(d in c.domain for d in COOKIE_DOMAINS)]
            login = any(c.name in LOGIN_COOKIES for c in sel)
            results.append((n, len(sel), login, None))
            if sel and (best is None or (login, len(sel)) > (best[2], best[1])):
                best = (n, len(sel), login, sel)
        except Exception as e:
            results.append((n, 0, False, str(e).replace("\n", " ")[:160]))
    if best:
        os.makedirs(os.path.dirname(cookie_file) or ".", exist_ok=True)
        out = YoutubeDLCookieJar()
        for c in best[3]:
            out.set_cookie(c)
        out.save(cookie_file, ignore_discard=True, ignore_expires=True)
    return results, (best[:3] if best else None)


_ARIA_NUM = r"([\d.,]+)\s*([KMGT]i)?B?"
_ARIA_RX = re.compile(r"\[#\w+\s+" + _ARIA_NUM + r"/" + _ARIA_NUM + r"\((\d+)%\).*?DL:" + _ARIA_NUM)
_ARIA_UNIT = {None: 1, "Ki": 1 << 10, "Mi": 1 << 20, "Gi": 1 << 30, "Ti": 1 << 40}


ARIA_RC = {2: "quá thời gian chờ", 3: "không tìm thấy file (404)", 6: "lỗi mạng", 9: "hết dung lượng ổ đĩa",
           16: "không tạo được file: kiểm tra quyền ghi / ổ đĩa", 17: "lỗi ghi file", 19: "không phân giải được tên miền (mạng)",
           22: "máy chủ từ chối (HTTP 403/404): thường do link tải đã hết hạn hoặc bị chặn", 24: "máy chủ đòi đăng nhập (HTTP 401)",
           29: "máy chủ quá tải hoặc tạm không phục vụ"}


def parse_aria_line(line):
    """Doc dong tien trinh cua aria2c, vd '[#a1b2c3 1048576B/20971520B(5%) CN:4 DL:524288B ETA:37s]' hoac '[#a1 400.0KiB/33MiB(1%) CN:1 DL:115KiB]'
    (aria2c luon them chu B sau con so, va dung Ki/Mi/Gi khi bat human-readable). Tra ve (da_tai, tong, toc_do) tinh bang byte; None neu khong phai dong tien trinh co %."""
    m = _ARIA_RX.search(line)
    if not m:
        return None
    try:
        def n(v, u):
            return int(float(v.replace(",", "")) * _ARIA_UNIT[u])
        return n(m.group(1), m.group(2)), n(m.group(3), m.group(4)), n(m.group(6), m.group(7))
    except (ValueError, KeyError):
        return None


# ------------------------------------------------------------------ Douyin (tai truc tiep tu trang share)
def _dy_vid(url, hdr):
    rx = r"/(?:video|note)/(\d+)|modal_id=(\d+)"
    m = re.search(rx, url)
    if not m:  # link rut gon v.douyin.com -> theo redirect
        with urllib.request.urlopen(urllib.request.Request(url, headers=hdr), timeout=20) as r:
            final = r.geturl()
        m = re.search(rx, final)
    if not m:
        raise RuntimeError("không tìm thấy ID video trong link Douyin")
    return m.group(1) or m.group(2)


def _dy_find(o):
    """Duyet JSON, tra ve (desc, [url,...]) cua video dau tien tim thay."""
    found = []

    def walk(x):
        if found:
            return
        if isinstance(x, dict):
            v = x.get("video")
            if isinstance(v, dict):
                urls = []
                pa = v.get("play_addr") or {}
                urls += pa.get("url_list") or []
                for br in (v.get("bit_rate") or []):
                    if isinstance(br, dict):
                        urls += ((br.get("play_addr") or {}).get("url_list") or [])
                urls = [("https:" + u if u.startswith("//") else u) for u in urls if isinstance(u, str) and u]
                if urls:
                    found.append(((x.get("desc") or "").strip(), urls))
                    return
            for y in x.values():
                walk(y)
        elif isinstance(x, list):
            for y in x:
                walk(y)

    walk(o)
    return found[0] if found else None


def _dy_get(url, hdr):
    req = urllib.request.Request(url, headers=hdr)
    with urllib.request.urlopen(req, timeout=25) as r:
        return r.read().decode("utf-8", "replace")


# Douyin chan khi nhieu yeu cau dong thoi: moi lan lay thong tin cach nhau ~0,7 giay, toi da DY_MAX_DL tap tai cung luc, moi tap toi da DY_CONNS ket noi.
DY_MAX_DL = 3
DY_CONNS = 4
DY_SLOTS = threading.Semaphore(DY_MAX_DL)
# Tap CO link tai truc tiep (tu extension) khong hoi trang Douyin, chi tai tu may chu video: cho tai cung luc nhieu hon (van la gioi han, de may chu video khong ngat hang loat).
DY_MAX_DIRECT = 8
DY_SLOTS_DIRECT = threading.Semaphore(DY_MAX_DIRECT)
_DY_PACE_LOCK = threading.Lock()
_DY_NEXT = [0.0]
_DY_TTWID = {"v": "", "t": 0.0}


def _dy_pace(gap=0.7):
    with _DY_PACE_LOCK:
        now = time.time()
        wait = max(0.0, _DY_NEXT[0] - now)
        _DY_NEXT[0] = max(now, _DY_NEXT[0]) + gap
    if wait:
        time.sleep(wait)


def _dy_ttwid(force=False):
    """Lay ttwid AN DANH tu may chu ByteDance (trang share cua Douyin chi tra du lieu khi co ttwid). Loi bat ky -> RuntimeError."""
    if _DY_TTWID["v"] and not force and time.time() - _DY_TTWID["t"] < 1800:
        return _DY_TTWID["v"]
    body = json.dumps({"region": "cn", "aid": 1768, "needFid": False, "service": "www.ixigua.com",
                       "migrate_info": {"ticket": "", "source": "node"}, "cbUrlProtocol": "https", "union": True}).encode()
    req = urllib.request.Request("https://ttwid.bytedance.com/ttwid/union/register/", data=body, method="POST",
                                 headers={"User-Agent": UA_MOBILE, "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=15) as r:
        for h in (r.headers.get_all("Set-Cookie") or []):
            m = re.match(r"\s*ttwid=([^;]+)", h)
            if m:
                _DY_TTWID["v"], _DY_TTWID["t"] = m.group(1), time.time()
                return _DY_TTWID["v"]
    raise RuntimeError("không lấy được ttwid ẩn danh")


def douyin_share_info(url, cookie_file):
    """Lay thong tin video Douyin: thu lan luot trang share (mobile) -> trang web (desktop, RENDER_DATA). Bao ro ly do tung cach that bai."""
    ck = cookie_header(cookie_file, "douyin.com")
    hm = {"User-Agent": UA_MOBILE, "Referer": "https://www.douyin.com/", "Accept-Language": "zh-CN,zh;q=0.9"}
    hd = {"User-Agent": UA_DESKTOP, "Referer": "https://www.douyin.com/", "Accept-Language": "zh-CN,zh;q=0.9", "Accept": "text/html,application/xhtml+xml"}
    if ck:
        hm["Cookie"] = ck
        hd["Cookie"] = ck
    _dy_pace()
    vid = _dy_vid(url, hm)
    why = []
    # A) trang share cong khai (cookie cua ban truoc; khong co du lieu thi thu lai voi ttwid an danh, la phien sach)
    try:
        html = _dy_get(f"https://www.iesdouyin.com/share/video/{vid}/", hm)
        i = html.find("_ROUTER_DATA")
        if i < 0:
            try:
                anon = dict(hm)
                anon["Cookie"] = "ttwid=" + _dy_ttwid()
                html = _dy_get(f"https://www.iesdouyin.com/share/video/{vid}/", anon)
                i = html.find("_ROUTER_DATA")
            except Exception:
                i = -1
        if i < 0:
            raise RuntimeError("trang share không có dữ liệu (bị chặn/captcha)")
        j = html.find("{", i)
        data, _ = json.JSONDecoder().raw_decode(html[j:])
        r = _dy_find(data)
        if not r:
            raise RuntimeError("trang share không có video (riêng tư / đã xóa / bài ảnh)")
        desc, urls = r
        return {"id": vid, "desc": desc, "url": urls[0].replace("playwm", "play"), "alts": urls[1:]}
    except Exception as e:
        why.append("share: " + str(e)[:90])
    # B) trang web desktop (RENDER_DATA)
    try:
        html = _dy_get(f"https://www.douyin.com/video/{vid}", hd)
        m = re.search(r'<script id="RENDER_DATA"[^>]*>(.*?)</script>', html, re.S)
        if not m:
            raise RuntimeError("không thấy RENDER_DATA (cần cookie mới / captcha)")
        data = json.loads(urllib.parse.unquote(m.group(1)))
        r = _dy_find(data)
        if not r:
            raise RuntimeError("RENDER_DATA không có video")
        desc, urls = r
        return {"id": vid, "desc": desc, "url": urls[0].replace("playwm", "play"), "alts": urls[1:]}
    except Exception as e:
        why.append("web: " + str(e)[:90])
    raise RuntimeError(" | ".join(why))


# ------------------------------------------------------------------ cai dat
def load_settings(path, default_folder):
    d = {"folder": default_folder, "quality": list(QUALITIES)[0], "speed": DEFAULT_SPEED,
         "parallel": UNLIMITED, "ver": 2, "use_cookie": False, "browser": "Tất cả", "overwrite": True}
    try:
        with open(path, encoding="utf-8") as f:
            old = json.load(f)
        if isinstance(old, dict):
            if old.get("ver", 1) < 2:                     # ban cu: dat lai mac dinh "khong gioi han" 1 lan
                old.pop("parallel", None)
                old.pop("speed", None)
            d.update(old)
    except Exception:
        pass
    return d


def save_settings(path, cfg):
    try:
        os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(cfg, f, ensure_ascii=False, indent=2)
        os.replace(tmp, path)
        return True
    except OSError:
        return False


# ------------------------------------------------------------------ dan hang loat
class BulkPlan:
    """Phan tich o 'Hang loat': moi dong 'link' hoac 'link<TAB>Ten tap' (hoac 'link<TAB>Ten<TAB>link tai truc tiep').
    Dong chi co link: dat ten theo mau (vd 'Ten phim - Tap {n}'); so tap gan co dinh theo VI TRI trong danh sach dan."""

    LINE_RX = re.compile(r"\s*(https?://\S+)(?:[ \t]*\t+[ \t]*([^\t]+?))?(?:[ \t]*\t+[ \t]*(https?://\S+))?\s*$")
    SEP = " \t|,;:=>-–—·•→\"'“”‘’"                      # ky tu ngan cach o dau/cuoi ten khi ten dung canh link tren cung 1 dong

    @classmethod
    def _name_from(cls, text):
        """Ten tu doan chu canh link / dong chi co ten: bo ngan cach 2 dau, bo ky tu cam trong ten file, gon khoang trang.
        '1 : link' -> ten '1'; 't1: link' -> 't1'; 'Tap 1: link' -> 'Tap 1'. Dau '.' / ')' dang sau so thu tu ('1.', '2)') bi bo."""
        t = re.sub(r"\s+", " ", re.sub(r'[\\/:*?"<>|]', " ", (text or "").strip(cls.SEP))).strip(cls.SEP)
        t = t.rstrip(". ")
        if t.endswith(")") and "(" not in t:
            t = t[:-1].rstrip(". ")
        return t if re.search(r"\w", t) else ""

    STT_RX = re.compile(r"(?:t|tap|tập|ep|e|episode|p|phan|phần|part|#)?\s*0*(\d+)", re.I)

    @classmethod
    def _stt(cls, name):
        """So thu tu (STT) neu ten CHI gom so (kem tien to ngan nhu t, Tap, Ep, Part): '3', 't3', 'Tap 03' -> 3; 'Tap 3 (Final)' / 'Phim 2024' -> None."""
        m = cls.STT_RX.fullmatch((name or "").strip())
        return int(m.group(1)) if m else None

    def __init__(self, text, existing=(), reverse=False):
        """Ho tro cac kieu dong (de nhap tu tep .txt co san ten + link theo thu tu):
          link<TAB>Ten [<TAB>link tai truc tiep]  |  Ten | link  /  link | Ten  /  Ten: link  /  Ten - link  (chu o MOT phia cua link)
          dong ten rieng + dong link rieng ngay sau (ten truoc link), hoac link roi toi ten o dong duoi (neu tep BAT DAU bang dong link)
          dong chi co link (ten dat theo mau). Dong bat dau '#' bi bo qua."""
        self.named, self.directs, self.pos = {}, {}, {}
        urls = []
        lines = text.splitlines()
        first = next((ln for ln in lines if ln.strip() and not ln.strip().startswith("#")), "")
        after_mode = bool(re.search(r"https?://", first))             # tep bat dau bang link => ten nam o dong DUOI link; nguoc lai ten nam o dong TREN link
        pending, wait_u = "", None
        for ln in lines:
            s = ln.strip()
            if not s or s.startswith("#"):
                continue
            m = self.LINE_RX.match(ln)
            if m:
                urls.append(m.group(1))
                if m.group(3):
                    self.directs[m.group(1)] = m.group(3)
                if m.group(2):
                    self.named[m.group(1)] = re.sub(r'[\\/:*?"<>|]', " ", m.group(2)).strip()
                elif pending and not after_mode and m.group(1) not in self.named:     # dong ten rieng ngay tren dong link
                    self.named[m.group(1)] = pending
                pending, wait_u = "", (m.group(1) if (after_mode and not m.group(2)) else None)
                continue
            found = re.findall(r"https?://\S+", ln)
            if not found:                                             # dong chi co ten
                nm = self._name_from(s)
                if nm and after_mode and wait_u and wait_u not in self.named:
                    self.named[wait_u] = nm
                    wait_u = None
                elif nm and not after_mode:
                    pending = nm
                continue
            urls += found
            wait_u = None
            if len(found) == 1:
                u = found[0]
                left, right = ln.split(u, 1)
                b, a = self._name_from(left), self._name_from(right)
                nm = b if (b and not a) else (a if (a and not b) else "")        # chu o CA HAI phia -> khong doan
                if not nm and pending and not after_mode:
                    nm = pending
                if nm and u not in self.named:
                    self.named[u] = nm
                if after_mode and not nm:
                    wait_u = u
            pending = ""
        urls = list(dict.fromkeys(urls))
        self.by_stt = False
        nums = [self._stt(self.named.get(u)) for u in urls]
        if urls and all(n is not None for n in nums) and len(set(nums)) == len(nums) and nums != sorted(nums):
            urls = [u for _, u in sorted(zip(nums, urls), key=lambda x: x[0])]       # moi muc co STT ('3', 't3', 'Tap 3') nhung tep xep lon xon -> xep dung STT tang dan
            self.by_stt = True
        if reverse:
            urls.reverse()
        for n, u in enumerate(urls):
            self.pos[u] = n
        self.total = len(urls)
        ex = set(existing)
        self.urls = [u for u in urls if u not in ex]

    def name(self, k, template, start="1"):
        """Ten cua link thu k trong self.urls (None = de yt-dlp tu dat ten). Nem ValueError / KeyError / IndexError neu mau ten sai."""
        if k < len(self.urls) and self.urls[k] in self.named:
            return self.named[self.urls[k]]
        t = (template or "").strip()
        if not t:
            return None
        try:
            s = int(start or 1)
        except ValueError:
            s = 1
        total = max(len(self.urls), self.total)
        kk = self.pos.get(self.urls[k], k) if k < len(self.urls) else k
        w = max(2, len(str(s + total - 1)))
        t = t.replace("{n}", "{n:0%dd}" % w)
        if "{" not in t:
            t += " {n:0%dd}" % w
        return t.format(n=s + kk)


def read_text_file(path):
    """Doc tep .txt (UTF-8 co/khong BOM, UTF-16, hoac bang ma ANSI cua Windows) -> str. Nem OSError neu khong mo duoc."""
    import unicodedata
    raw = open(path, "rb").read()
    if raw[:2] in (b"\xff\xfe", b"\xfe\xff"):
        text = raw.decode("utf-16", errors="replace")
    else:
        text = None
        for enc in ("utf-8-sig", "cp1258", "cp1252"):
            try:
                text = raw.decode(enc)
                break
            except UnicodeDecodeError:
                continue
        if text is None:
            text = raw.decode("utf-8", errors="replace")
    return unicodedata.normalize("NFC", text)                       # cp1258 dung dau roi (a + dau) -> gop lai thanh chu co dau


# ------------------------------------------------------------------ dong co tai
class Engine:
    """Danh sach muc + hang doi + luong tai. Khong dung tkinter; moi su kien dua vao self.q:
       ("prog", iid, pct, bps, eta) | ("refresh", iid) | ("log", text) | ("title", iid, ten|None) | ("expand", iid, [(url, ten)...]) | ("scan_done", ket_qua, best)."""

    def __init__(self, cookie_file, ffmpeg_fn=None):
        self.cookie_file = cookie_file
        self.ffmpeg_fn = ffmpeg_fn or (lambda: shutil.which("ffmpeg"))
        self.q = queue.Queue()
        self.items, self.order, self.counter = {}, [], 0
        self.lock = threading.Lock()
        self.work_q = queue.Queue()
        self.active = 0
        self.conf = None
        self.cookie_on = False
        self.closing = False

    # ---------------- muc ----------------
    def add_item(self, url, title=None, edited=False, direct=None):
        if is_douyin_cdn(url):                                     # link may chu video: tai thang, khong hoi trang Douyin, khong lay ten tu trang
            direct = direct or url
            if title is None:
                m = re.search(r"/([^/?]{8,})/?\?", url)
                title = "douyin_" + (m.group(1)[-10:] if m else "video")
        self.counter += 1
        iid = f"i{self.counter}"
        self.items[iid] = dict(url=url, title=title, status="Chờ", edited=edited, cancel=None, pct=0.0, bps=0, eta="--:--",
                               msg="", direct=direct, fetching=title is None, idx=self.counter, aria=False, last_prog=0.0)
        self.order.append(iid)
        if title is None:
            threading.Thread(target=self.fetch_title, args=(iid, url), daemon=True).start()
        return iid

    def drop_item(self, iid):
        self.items.pop(iid, None)
        if iid in self.order:
            self.order.remove(iid)

    def prog(self, iid, pct, bps, eta):
        it = self.items.get(iid)
        if it:
            it["pct"], it["bps"], it["eta"], it["last_prog"] = pct, bps, eta, time.time()
        self.q.put(("prog", iid, pct, bps, eta))

    def on_title(self, iid, title):
        """Ket qua lay ten (goi tu luong giao dien khi doc su kien 'title')."""
        it = self.items.get(iid)
        if it:
            it["fetching"] = False
            if title and not it["edited"]:
                it["title"] = title
        return it

    def set_status(self, iid, s):
        with self.lock:
            if iid in self.items:
                self.items[iid]["status"] = s
        self.q.put(("refresh", iid))

    def enqueue(self, iid, conf):
        it = self.items.get(iid)
        if not it or it["status"] not in ("Chờ", "Tạm dừng", "Lỗi"):
            return False
        self.conf = conf
        with self.lock:
            it["cancel"], it["status"], it["msg"] = None, "Hàng đợi", ""
        self.q.put(("refresh", iid))
        self.work_q.put(iid)
        return True

    def ensure_workers(self, par):
        with self.lock:
            n = min(par - self.active, self.work_q.qsize())
            for _ in range(max(0, n)):
                self.active += 1
                threading.Thread(target=self.worker_loop, daemon=True).start()

    def pause_item(self, iid):
        it = self.items.get(iid)
        if not it:
            return False
        with self.lock:
            st = it["status"]
            if st == "Đang tải":
                it["cancel"], it["status"] = "pause", "Đang dừng..."
            elif st in ("Hàng đợi", "Thử lại"):
                it["cancel"], it["status"] = "pause", "Tạm dừng"
            else:
                return False
        self.q.put(("refresh", iid))
        return True

    def pause_all(self):
        for i in list(self.order):
            self.pause_item(i)

    def shutdown(self):
        """Dung het: huy cac muc dang tai (giu file do dang de tiep tuc lan sau) va tat aria2c."""
        self.closing = True
        for it in list(self.items.values()):
            it["cancel"] = "pause"
        for p in list(ARIA_PROCS.values()):
            try:
                if p.poll() is None:
                    p.terminate()
            except Exception:
                pass

    def any_active(self):
        return any(i["status"] in ACTIVE_STATES for i in list(self.items.values()))

    # ---------------- lay ten / mo rong playlist ----------------
    def fetch_title(self, iid, url):
        import yt_dlp
        if is_douyin_cdn(url):
            return
        if is_douyin(url):
            try:
                inf = douyin_share_info(url, self.cookie_file)
                self.q.put(("title", iid, (inf["desc"] or inf["id"])[:80].strip()))
                return
            except Exception as ex:
                self.q.put(("log", f"Douyin: không lấy tên trực tiếp ({str(ex)[:100]}), thử yt-dlp..."))
        multi_part = bool(BILI_RX.search(url)) and not re.search(r"[?&]p=\d+", url)      # Bilibili nhieu phan (P1, P2...) -> liet ke het
        opts = {"quiet": True, "no_warnings": True, "noplaylist": not multi_part, "skip_download": True,
                "extract_flat": "in_playlist", "logger": QLogger(self.q, False)}
        if os.path.exists(self.cookie_file) and (self.cookie_on or COOKIE_SITE_RX.search(url)):
            opts["cookiefile"] = self.cookie_file
        try:
            with yt_dlp.YoutubeDL(opts) as ydl:
                info = ydl.extract_info(url, download=False)
            if info.get("_type") == "playlist":
                ents = []
                for e in info.get("entries") or []:
                    if not e:
                        continue
                    u = e.get("url") or e.get("webpage_url")
                    if u and not u.startswith("http"):
                        u = "https://www.youtube.com/watch?v=" + (e.get("id") or u)
                    if not u and e.get("id"):
                        u = "https://www.youtube.com/watch?v=" + e["id"]
                    if u:
                        ents.append((u, e.get("title")))
                self.q.put(("expand", iid, ents))
            else:
                self.q.put(("title", iid, info.get("title")))
        except Exception as ex:
            self.q.put(("title", iid, None))
            self.q.put(("log", f"Không lấy được tên: {str(ex)[:160]}"))

    # ---------------- luong tai ----------------
    def worker_loop(self):
        while True:
            with self.lock:
                try:
                    iid = self.work_q.get_nowait()
                except queue.Empty:
                    self.active -= 1
                    return
                it = self.items.get(iid)
                if not it or it["status"] != "Hàng đợi" or it["cancel"]:
                    continue
                it["status"] = "Đang tải"
            self.q.put(("refresh", iid))
            for attempt in range(1, MAX_TRIES + 1):
                it["tries"] = attempt
                try:
                    self.download_one(iid, it, self.conf)
                except Exception as e:
                    it["msg"] = str(e)[:200]
                    self.set_status(iid, "Lỗi")
                if it["status"] != "Lỗi" or it["cancel"] or self.closing:
                    break
                nm = (it["title"] or it["url"])[:60]
                if attempt >= MAX_TRIES:
                    self.q.put(("log", f"✘ LỖI sau {MAX_TRIES} lần thử: {nm} — {(it['msg'] or '')[:150]}"))
                    break
                self.q.put(("log", f"↻ Lỗi, thử lại lần {attempt + 1}/{MAX_TRIES}: {nm}"))
                self.set_status(iid, "Thử lại")
                for _ in range(min(30, 3 * attempt) * 2):      # nghi 3,6,9... giay (dung duoc khi bam tam dung)
                    if it["cancel"] or self.closing:
                        break
                    time.sleep(0.5)
                if it["cancel"] or self.closing:
                    self.set_status(iid, "Tạm dừng")
                    break
                with self.lock:
                    it["status"] = "Đang tải"
                self.q.put(("refresh", iid))

    def _cookie_wanted(self, conf, url):
        return os.path.exists(self.cookie_file) and (conf.get("cookie") or COOKIE_SITE_RX.search(url))

    def youtube_flow(self, iid, it, opts, merge, audio, conf, use_aria):
        """Tai YouTube. Neu YouTube khong tra dinh dang nao ("Requested format is not available") thi tu thu lan luot: bo cookie,
        doi client (Android VR / TV / iOS), roi moi bao loi. Loi khac (mang, rieng tu, huy...) thi bao ngay, khong thu lai."""
        import yt_dlp

        def go(o):
            if use_aria and self.try_aria(iid, it, o, merge, audio, conf):
                return
            if use_aria:
                self.q.put(("log", "aria2c không dùng được cho link/định dạng này → tải bằng chế độ thường."))
            with yt_dlp.YoutubeDL(o) as ydl:
                ydl.download([it["url"]])

        def stop():
            return it["cancel"] or self.closing

        try:
            go(opts)
            return
        except Exception as e:
            if isinstance(e, Cancelled) or stop() or not is_format_error(e):
                raise
            first = e
        use_cookie = "cookiefile" in opts
        variants = yt_variants(use_cookie)
        self.q.put(("log", "   YouTube không trả định dạng nào cho video này → thử lại bằng %d cách khác..." % len(variants)))
        for name, cookie, clients in variants:
            if stop():
                raise Cancelled()
            o = dict(opts)
            if not cookie:
                o.pop("cookiefile", None)
            if clients:
                o["extractor_args"] = {"youtube": {"player_client": list(clients)}}
            self.q.put(("log", "   · thử: %s" % name))
            try:
                go(o)
                self.q.put(("log", "   ✔ YouTube: cách «%s» lấy được định dạng." % name))
                return
            except Exception as e2:
                if isinstance(e2, Cancelled) or stop() or not is_format_error(e2):
                    raise
        self.q.put(("log", "   YouTube trả lời gốc: %s" % str(first).replace("ERROR: ", "")[:200]))
        raise RuntimeError("YouTube không trả định dạng nào cho video này (đã thử cả không cookie / đổi client). Cookie hết hạn: bấm «Xóa» rồi «Quét cookie» lại. "
                           "Video riêng tư / giới hạn tuổi / chỉ thành viên thì không tải được. Hoặc cập nhật yt-dlp.")

    def net_flow(self, iid, it, opts):
        """Tai bang yt-dlp (khong phai YouTube / Douyin). May chu cat ket noi giua chung (IncompleteRead...) sau khi yt-dlp da tu thu lai ->
        tu thu tiep bang cac cach on dinh hon (net_variants), tai tiep phan do dang; loi khac (rieng tu, 404, huy...) thi bao ngay."""
        import yt_dlp

        def go(o):
            with yt_dlp.YoutubeDL(o) as ydl:
                ydl.download([it["url"]])

        def stop():
            return it["cancel"] or self.closing

        try:
            go(opts)
            return
        except Exception as e:
            if isinstance(e, Cancelled) or stop() or not is_net_error(e):
                raise
            first = e
        site = "Bilibili" if BILI_RX.search(it["url"]) else "Máy chủ"
        variants = net_variants()
        self.q.put(("log", "   %s ngắt kết nối giữa chừng (%s) → thử lại bằng %d cách tải ổn định hơn, nối tiếp phần đã tải..." % (site, str(first).replace("ERROR: ", "")[:90], len(variants))))
        last = first
        for name, extra in variants:
            if not self._wait(it, NET_PAUSE):
                raise Cancelled()
            o = dict(opts)
            for k, v in extra.items():
                if v is None:
                    o.pop(k, None)
                else:
                    o[k] = v
            self.q.put(("log", "   · thử: %s" % name))
            try:
                go(o)
                self.q.put(("log", "   ✔ cách «%s» tải được." % name))
                return
            except Exception as e2:
                if isinstance(e2, Cancelled) or stop() or not is_net_error(e2):
                    raise
                last = e2
        self.q.put(("log", "   Lỗi gốc: %s" % str(first).replace("ERROR: ", "")[:200]))
        raise RuntimeError("%s liên tục ngắt kết nối khi tải (đã thử đoạn nhỏ / ép IPv4 / tải liền): %s. Thử: đổi «Tăng tốc» sang «Thường», tắt «Dùng cookie khi tải», "
                           "đổi mạng hoặc bật/tắt VPN, hoặc bấm «Thử lại các mục lỗi» sau ít phút (phần đã tải được giữ lại để nối tiếp)." % (site, str(last).replace("ERROR: ", "")[:120]))

    def bili_flow(self, iid, it, opts, merge, audio, conf):
        """Bilibili: yt-dlp mac dinh hay TREO im giua chung (% dung yen). Uu tien aria2c che do «ben» (4 ket noi, bo ket noi cham / im roi noi lai tu cho dang do);
        khong co aria2c hoac aria2c loi -> yt-dlp thuong kem cac cach tu thu lai (net_flow)."""
        if shutil.which("aria2c"):
            it["aria"] = True
            try:
                if self.try_aria(iid, it, opts, merge, audio, conf, conns=4, robust=True):
                    return
            except Exception as e:
                if isinstance(e, Cancelled) or it["cancel"] or self.closing:
                    raise
                self.q.put(("log", "   aria2c (chế độ bền) chưa tải được: %s → thử bằng yt-dlp thường." % str(e).replace("ERROR: ", "")[:160]))
            it["aria"] = False
        self.net_flow(iid, it, opts)

    def download_one(self, iid, it, conf):
        import yt_dlp
        from yt_dlp.utils import sanitize_filename
        fmt, merge, audio = conf["q"]
        frag, chunk, use_aria = conf["speed"]
        st = {"stage": 0, "n": None, "last": it["pct"]}

        def hook(d):
            if it["cancel"]:
                raise Cancelled()
            info = d.get("info_dict") or {}
            if st["n"] is None:
                v, a = info.get("vcodec"), info.get("acodec")
                st["n"] = 2 if (v not in (None, "none") and a == "none") else 1
            if d["status"] == "downloading":
                tot = d.get("total_bytes") or d.get("total_bytes_estimate")
                done = d.get("downloaded_bytes") or 0
                frac = min(done / tot, 1.0) if tot else 0.0
                pct = max((st["stage"] + frac) / st["n"] * 100, st["last"] if st["stage"] else 0)
                st["last"] = pct
                self.prog(iid, pct, d.get("speed") or 0, fmt_eta(d.get("eta")))
            elif d["status"] == "finished":
                st["stage"] = min(st["stage"] + 1, st["n"])
                if st["stage"] >= st["n"]:
                    self.prog(iid, 100.0, 0, "--:--")
                    self.set_status(iid, "Đang xử lý...")

        title = it["title"]
        tmpl = (sanitize_filename(title).replace("%", "%%") + ".%(ext)s") if title else "%(title)s [%(id)s].%(ext)s"
        opts = {
            "outtmpl": os.path.join(conf["folder"], tmpl), "format": fmt, "merge_output_format": merge,
            "noplaylist": True, "quiet": True, "no_warnings": False, "noprogress": True,
            "progress_hooks": [hook], "logger": ItemLogger(self.q, it, iid), "retries": 10, "fragment_retries": 10,
            "concurrent_fragment_downloads": frag, "buffersize": 1 << 20, "windowsfilenames": True,
            "continuedl": True, "overwrites": bool(it.get("failed")) or bool(conf.get("overwrite", True)),
        }
        ff = self.ffmpeg_fn()
        if ff:
            opts["ffmpeg_location"] = ff
        if chunk:
            opts["http_chunk_size"] = chunk
        if BILI_RX.search(it["url"]):
            opts.update({"retries": 25, "fragment_retries": 25, "socket_timeout": 12})      # CDN Bilibili hay cat ket noi: thu lai nhieu hon, khong treo vo han
        if audio:
            opts["postprocessors"] = [{"key": "FFmpegExtractAudio", "preferredcodec": "mp3", "preferredquality": "192"}]
        if self._cookie_wanted(conf, it["url"]):
            opts["cookiefile"] = self.cookie_file
        it["aria"], it["last_prog"] = use_aria, time.time()
        try:
            if is_douyin(it["url"]) and self.douyin_flow(iid, it, conf, use_aria, audio):
                pass
            elif is_youtube(it["url"]):
                self.youtube_flow(iid, it, opts, merge, audio, conf, use_aria)
            elif BILI_RX.search(it["url"]):
                self.bili_flow(iid, it, opts, merge, audio, conf)
            elif use_aria and self.try_aria(iid, it, opts, merge, audio, conf):
                pass
            else:
                if use_aria:
                    self.q.put(("log", "aria2c không dùng được cho link/định dạng này → tải bằng chế độ thường."))
                self.net_flow(iid, it, opts)
            if title:
                cleanup_leftovers(conf["folder"], sanitize_filename(title))
            it["failed"] = False
            self.prog(iid, 100.0, 0, "--:--")
            self.set_status(iid, "Hoàn tất")
            self.q.put(("log", f"✔ Đã lưu: {(it['title'] or it['url'])[:80]}"))
        except Exception as e:
            if isinstance(e, Cancelled) or it["cancel"] or self.closing:
                self.set_status(iid, "Tạm dừng")
                return
            msg = str(e)
            why = it.get("dy_why") if is_douyin(it["url"]) else ""
            if why and "fresh cookies" in msg.lower():           # yt-dlp bao sai ("Fresh cookies"): hien ly do that cua cach tai truc tiep
                msg = f"Douyin chặn / lỗi tải: {why}"
            it["msg"] = msg.replace("ERROR: ", "")
            it["failed"] = True                          # lan tai lai cung ten: tiep tuc phan do dang, xong thi DE LEN file cu
            self.set_status(iid, "Lỗi")
            self.q.put(("log", f"   lỗi lần {it.get('tries', 1)}: {(it['title'] or it['url'])[:50]}: {msg[:200]}"))
            low = msg.lower()
            if "douyin" in it["url"].lower() and why:
                self.q.put(("log", "→ Douyin đang chặn hoặc ngắt kết nối. Cookie mới KHÔNG giúp được. Tool đã giãn nhịp (tối đa "
                                   f"{DY_MAX_DL} tập cùng lúc): đợi vài phút rồi bấm tải lại phần lỗi, hoặc lấy link mới bằng nút "
                                   "'⚡ Lấy link tải trực tiếp (Douyin)' của extension và dán lại vào 'Hàng loạt'."))
            elif "douyin" in it["url"].lower() and ("fresh cookies" in low or "cookies" in low):
                self.q.put(("log", "→ Douyin cần cookie MỚI: mở douyin.com trong trình duyệt, xem 1 video (giải captcha nếu có), "
                                   "rồi dùng nút '⚡ Lấy link tải trực tiếp (Douyin)' của extension v1.6 và dán lại vào 'Hàng loạt' (cách này không cần cookie)."))
            elif "sign in" in low or "not a bot" in low or "cookies" in low:
                self.q.put(("log", "→ YouTube đòi đăng nhập: bấm 'Quét cookie' (hoặc dán cookie) rồi tải lại."))

    # ---------------- Douyin ----------------
    def _wait(self, it, seconds):
        """Nghi `seconds` giay, dung ngay khi bam tam dung / dong chuong trinh. Tra ve False neu bi dung."""
        end = time.time() + seconds
        while time.time() < end:
            if it["cancel"] or self.closing:
                return False
            time.sleep(0.25)
        return True

    def douyin_flow(self, iid, it, conf, use_aria, audio):
        """Tai Douyin truc tiep (trang share / link tu extension). Toi da DY_MAX_DL tap cung luc, moi tap DY_CONNS ket noi: Douyin chan khi dong loat.
        True = xong; False = de yt-dlp thu (chi khi khong co link truc tiep); loi that duoc ghi vao it['dy_why']."""
        it["dy_why"] = ""
        waited = False
        direct = bool(it.get("direct"))
        slots, cap = (DY_SLOTS_DIRECT, DY_MAX_DIRECT) if direct else (DY_SLOTS, DY_MAX_DL)
        while not slots.acquire(timeout=0.5):
            if not waited:
                waited = True
                self.q.put(("log", f"   Douyin: chờ lượt (tối đa {cap} tập cùng lúc{'' if direct else ' để Douyin không chặn'})..."))
            if it["cancel"] or self.closing:
                raise Cancelled()
        try:
            return self._douyin_flow(iid, it, conf, use_aria, audio)
        finally:
            slots.release()

    def _douyin_flow(self, iid, it, conf, use_aria, audio):
        from yt_dlp.utils import sanitize_filename
        try:
            info = None
            if it.get("direct"):
                info = {"url": it["direct"], "alts": [], "desc": "", "id": re.sub(r"\W+", "", it["url"])[-12:], "mine": True}
                self.q.put(("log", "   Douyin: dùng link tải trực tiếp từ extension."))
            else:
                last = None
                for k in range(3):                                   # trang share hay bi chan tam thoi: thu lai 3 lan, cach 3s, 6s
                    try:
                        info = douyin_share_info(it["url"], self.cookie_file)
                        break
                    except Exception as e0:
                        last = e0
                        if k < 2:
                            self.q.put(("log", f"   Douyin: chưa lấy được link ({str(e0)[:90]}), thử lại..."))
                            if not self._wait(it, 3 * (k + 1)):
                                raise Cancelled()
                if info is None:
                    raise last
            name = sanitize_filename(it["title"] or (info["desc"][:80] or info["id"])).strip() or info["id"]
            if not it["title"]:
                self.q.put(("title", iid, name))
            fext = "mp3" if audio else "mp4"
            base = os.path.join(conf["folder"], name)
            final = f"{base}.{fext}"
            if keep_existing(it, conf, final):
                self.q.put(("log", f"   Đã có file cùng tên → bỏ qua (đang TẮT 'Ghi đè file trùng tên'): {os.path.basename(final)}"))
                return True
            part = f"{base}.fdy.mp4"
            hdr = {"User-Agent": UA_DESKTOP if info.get("mine") else UA_MOBILE, "Referer": "https://www.douyin.com/"}
            ckh = cookie_header(self.cookie_file, "douyin.com")
            if ckh and not info.get("mine") and "douyinvod" not in info["url"] and "bytev" not in info["url"]:
                hdr["Cookie"] = ckh
            exe = shutil.which("aria2c") if use_aria else None
            last = None
            for k in range(3):                                       # dut giua chung: tai tiep phan do dang (aria2c -c / Range), cach 2s, 4s
                if k:
                    self.q.put(("log", f"   Douyin: tải đứt giữa chừng ({str(last)[:90]}), nối tiếp lần {k + 1}/3..."))
                    if not self._wait(it, 2 * k):
                        raise Cancelled()
                try:
                    if exe:
                        self.run_aria(iid, it, exe, info["url"], hdr, part, 0, 0, 0, 1, 0, conns=DY_CONNS)
                    else:
                        err = None
                        for cand in [info["url"]] + list(info.get("alts") or [])[:3]:
                            try:
                                self.direct_download(iid, it, cand, hdr, part)
                                err = None
                                break
                            except Cancelled:
                                raise
                            except Exception as e2:
                                err = e2
                                self.q.put(("log", f"   Douyin: link tải lỗi ({str(e2)[:80]}), thử link dự phòng..."))
                        if err is not None:
                            raise err
                    last = None
                    break
                except Cancelled:
                    raise
                except Exception as e3:
                    last = e3
            if last is not None:
                raise last
            self.finish_aria(iid, [part], final, fext, audio)
            return True
        except Cancelled:
            raise
        except Exception as ex:
            if it["cancel"]:
                raise Cancelled()
            it["dy_why"] = str(ex)[:200]
            if it.get("direct"):                                     # yt-dlp khong tai duoc Douyin: khong chuyen sang no, bao dung ly do that
                self.q.put(("log", f"Douyin (link trực tiếp) lỗi: {str(ex)[:160]}"))
                raise RuntimeError("Douyin: " + str(ex)[:160])
            self.q.put(("log", f"Douyin (cách trực tiếp) lỗi: {str(ex)[:160]} → thử yt-dlp"))
            return False

    def direct_download(self, iid, it, url, hdr, part):
        start = os.path.getsize(part) if os.path.exists(part) else 0
        h = dict(hdr)
        if start:
            h["Range"] = f"bytes={start}-"
        try:
            r = urllib.request.urlopen(urllib.request.Request(url, headers=h), timeout=30)
        except urllib.error.HTTPError as e:
            if e.code == 416 and start:
                return
            raise
        with r:
            total = int(r.headers.get("Content-Length") or 0)
            if start and r.status == 206:
                total += start
                mode = "ab"
            else:
                start, mode = 0, "wb"
            done, last, last_done = start, time.time(), start
            with open(part, mode) as f:
                while True:
                    if it["cancel"]:
                        raise Cancelled()
                    buf = r.read(262144)
                    if not buf:
                        break
                    f.write(buf)
                    done += len(buf)
                    now = time.time()
                    if now - last >= 0.5:
                        sp = (done - last_done) / (now - last)
                        last, last_done = now, done
                        eta = (total - done) / sp if total and sp else None
                        self.prog(iid, min(done / total * 100 if total else 0, 99.9), sp, fmt_eta(eta))

    # ---------------- aria2c (tu quan ly tien trinh) ----------------
    def try_aria(self, iid, it, opts, merge, audio, conf, conns=16, robust=False):
        """Lay link truc tiep bang yt-dlp, tai bang aria2c 16 ket noi, tu doc % + toc do, tu ghep bang ffmpeg.
        Tra ve False neu khong ap dung duoc (de quay ve tai thuong)."""
        import yt_dlp
        exe = shutil.which("aria2c")
        if not exe:
            return False
        o = {k: v for k, v in opts.items() if k != "progress_hooks"}
        with yt_dlp.YoutubeDL(o) as ydl:
            info = ydl.extract_info(it["url"], download=False)
            if it["cancel"]:
                raise Cancelled()
            fmts = info.get("requested_formats") or [info]
            if any(not f.get("url") or f.get("protocol") not in ("https", "http") for f in fmts):
                return False
            base = os.path.splitext(ydl.prepare_filename(info))[0]
            streams = []
            for f in fmts:
                hdr = dict(f.get("http_headers") or info.get("http_headers") or {})
                try:
                    ck = ydl.cookiejar.get_cookie_header(f["url"])
                    if ck:
                        hdr["Cookie"] = ck
                except Exception:
                    pass
                streams.append((f["url"], hdr, f.get("ext") or "mp4", str(f.get("format_id") or len(streams)),
                                f.get("filesize") or f.get("filesize_approx") or 0))
        exts = {x[2] for x in streams}
        if audio:
            fext = "mp3"
        elif len(streams) == 1:
            fext = streams[0][2]
        else:
            fext = "mkv" if (merge == "mkv" or "webm" in exts) else "mp4"
        final = base + "." + fext
        if keep_existing(it, conf, final):
            self.q.put(("log", f"   Đã có file cùng tên → bỏ qua (đang TẮT 'Ghi đè file trùng tên'): {os.path.basename(final)}"))
            return True
        total = sum(x[4] for x in streams)
        parts, done_before = [], 0
        for idx, (url, hdr, ext, fid, size) in enumerate(streams):
            part = f"{base}.f{fid}.{ext}"
            parts.append(part)
            if os.path.exists(part) and not os.path.exists(part + ".aria2"):   # luong nay da tai xong tu truoc
                done_before += size or os.path.getsize(part)
                continue
            self.run_aria(iid, it, exe, url, hdr, part, size, done_before, total, len(streams), idx, conns, robust)
            done_before += size or (os.path.getsize(part) if os.path.exists(part) else 0)
        self.finish_aria(iid, parts, final, fext, audio)
        return True

    def run_aria(self, iid, it, exe, url, hdr, part, size, done_before, total, n, idx, conns=16, robust=False):
        # robust: may chu hay treo / cat ket noi (Bilibili) -> ket noi cham hoac im bi bo va noi lai tu cho dang do; nhieu ket noi nen mot ket noi treo khong dung ca viec
        tries, timeout, ctimeout = (30, 15, 10) if robust else (5, 30, 15)
        cmd = [exe, "-c", f"-x{conns}", f"-s{conns}", "-k1M", "--min-split-size=1M", "--file-allocation=none",
               "--auto-file-renaming=false", "--allow-overwrite=true", f"--max-tries={tries}", "--retry-wait=2",
               f"--connect-timeout={ctimeout}", f"--timeout={timeout}", "--summary-interval=1", "--human-readable=false",
               "--console-log-level=warn", "--download-result=hide",
               "--dir=" + os.path.dirname(part), "--out=" + os.path.basename(part)]
        if robust:
            cmd.append("--lowest-speed-limit=30K")
        for k, v in hdr.items():
            if k.lower() != "accept-encoding":
                cmd.append(f"--header={k}: {v}")
        cmd.append(url)
        proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                                encoding="utf-8", errors="replace", bufsize=1, creationflags=NOWIN)
        ARIA_PROCS[threading.get_ident()] = proc
        stop = threading.Event()

        def watch():  # bam tam dung -> dung aria2c (giu file .aria2 de tiep tuc)
            while not stop.wait(0.3):
                if (it["cancel"] or self.closing) and proc.poll() is None:
                    try:
                        proc.terminate()
                    except Exception:
                        pass
                    return

        threading.Thread(target=watch, daemon=True).start()
        tail = deque(maxlen=3)
        try:
            for line in proc.stdout:
                m = parse_aria_line(line)
                if m:
                    sd, st, dl = m
                    if total:
                        pct = (done_before + sd) / total * 100
                        eta = (total - done_before - sd) / dl if dl else None
                    else:
                        pct = (idx + (sd / st if st else 0)) / n * 100
                        eta = (st - sd) / dl if dl and st else None
                    self.prog(iid, min(pct, 99.9), dl, fmt_eta(eta))
                elif line.strip() and not line.startswith(("***", "===", "FILE", "Status", "-")) and "Summary" not in line:
                    tail.append(line.strip())
            rc = proc.wait()
        finally:
            stop.set()
            ARIA_PROCS.pop(threading.get_ident(), None)
        if it["cancel"] or self.closing:
            raise Cancelled()
        if rc != 0:
            hint = ARIA_RC.get(rc)
            raise RuntimeError(f"aria2c lỗi (mã {rc}" + (f" — {hint}" if hint else "") + "): " + " | ".join(tail)[:250])

    def finish_aria(self, iid, parts, final, fext, audio):
        self.set_status(iid, "Đang xử lý...")
        ff = self.ffmpeg_fn() or shutil.which("ffmpeg") or "ffmpeg"
        if len(parts) == 1 and not audio:
            replace_file(parts[0], final)
            return
        tmp = os.path.splitext(final)[0] + ".tmpout." + fext        # ghep ra file tam, xong moi THAY file cu (loi giua chung khong lam mat file cu)
        if audio:
            cmd = [ff, "-y", "-i", parts[0], "-vn", "-c:a", "libmp3lame", "-b:a", "192k", tmp]
        else:
            cmd = [ff, "-y", "-i", parts[0], "-i", parts[1], "-map", "0:v:0", "-map", "1:a:0", "-c", "copy"]
            if fext == "mp4":
                cmd += ["-movflags", "+faststart"]
            cmd.append(tmp)
        try:
            r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", creationflags=NOWIN)
        except OSError as e:
            raise RuntimeError("Không chạy được ffmpeg (%s) — vào «Tải dữ liệu cần thiết» tải ffmpeg." % e)
        if r.returncode != 0:
            try:
                os.remove(tmp)
            except OSError:
                pass
            raise RuntimeError("ffmpeg lỗi: " + (r.stderr or "")[-200:])
        replace_file(tmp, final)
        for pth in parts:
            for f in (pth, pth + ".aria2"):
                try:
                    os.remove(f)
                except OSError:
                    pass
