# -*- coding: utf-8 -*-
"""Goi API TTS cua CapCut (qua thu vien capcut_tts_api): gui tung doan chu -> cho xong -> tai file audio. Co cache, thu lai, huy.
LUU Y: day la API RIENG cua CapCut (khong cong bo), co the doi/chan bat cu luc nao. Moi phan hoi tho deu duoc ghi vao log de de chinh."""
import base64, hashlib, json, os, queue, random, re, sys, threading, time
from collections import deque
from concurrent.futures import ThreadPoolExecutor, FIRST_COMPLETED, wait as _fwait
from pathlib import Path

_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)
import appinfo
import capcut_local                      # doc danh tinh thiet bi that tu CapCut cai tren MAY NAY (chi doc nhat ky cuc bo)
FROZEN, APP_DIR = appinfo.FROZEN, appinfo.APP_DIR
DATA = os.path.join(os.path.expanduser("~"), appinfo.DATA_DIR)


def _migrate_data():
    """Lan dau chay ban doi ten: chep cai dat + thiet bi + log tu thu muc du lieu cu (khong chep cache, tu tao lai)."""
    try:
        import shutil
        if os.path.isdir(DATA):
            return
        for old in appinfo.OLD_NAMES:
            od = os.path.join(os.path.expanduser("~"), old + "Data")
            if os.path.isdir(od):
                os.makedirs(DATA, exist_ok=True)
                for n in ("settings.json", "device.json", "log.txt"):
                    if os.path.isfile(os.path.join(od, n)):
                        shutil.copy2(os.path.join(od, n), os.path.join(DATA, n))
                return
    except Exception:
        pass


_migrate_data()
CACHE = os.path.join(DATA, "cache")
LOGF = os.path.join(DATA, "log.txt")
_LOGL = threading.Lock()


class Cancelled(RuntimeError):
    pass


class TtsError(RuntimeError):
    pass


class TtsBlocked(TtsError):
    """CapCut CHAN yeu cau tu may/mang nay (ret=-6 'shark block only' = co che chong lam dung / risk control cua CapCut). Thu lai, chia doi cau, gui theo lo... deu KHONG giup gi
    va chi lam bi chan lau hon -> dung ngay, bao ro nguyen nhan, nghi roi moi do lai tung yeu cau mot."""


class NoDeviceIdentity(TtsBlocked):
    """Khong lay duoc ma thiet bi THAT cua CapCut tren may nay. Tool KHONG dung ma mac dinh dung chung cua thu vien (ma do nhieu nguoi cung dung nen CapCut chan ret=-6),
    nen dung ngay, KHONG gui gi len CapCut. La TtsBlocked de moi cho xu ly loi 'bi chan' hien co dung ngay (khong chia nho cau, khong thu lai)."""


def is_blocked(er):
    s = str(er).lower()
    return "shark" in s or re.search(r"\bret=-6\b", s) is not None


class InvalidVoice(TtsError):
    """CapCut tu choi TEN GIONG (task failed: TTSInvalidSpeaker) -> giong nay khong dung duoc tren thiet bi nay. Thu lai / chia nho cau khong giup gi."""


def is_invalid_speaker(e):
    s = str(e).lower().replace("_", "").replace(" ", "")
    return "invalidspeaker" in s


def log(msg):
    try:
        os.makedirs(DATA, exist_ok=True)
        with _LOGL, open(LOGF, "a", encoding="utf-8") as f:
            f.write("[%s] %s\n" % (time.strftime("%Y-%m-%d %H:%M:%S"), msg))
            if f.tell() > 3_000_000:
                pass
    except Exception:
        pass


def _trim_log():
    try:
        if os.path.getsize(LOGF) > 2_000_000:
            with open(LOGF, "rb") as f:
                f.seek(-500_000, 2)
                tail = f.read()
            with open(LOGF, "wb") as f:
                f.write(tail)
    except Exception:
        pass


# ------------------------------------------------------------------ tim link audio trong phan hoi
_IMG = re.compile(r"\.(jpe?g|png|webp|gif|bmp|svg)(\?|$)", re.I)
_AUD = re.compile(r"\.(mp3|wav|m4a|aac|ogg|opus|flac)(\?|$)", re.I)
_B64 = re.compile(r"^[A-Za-z0-9+/=\s_-]+$")


def _walk(obj, path, out, depth=0):
    if depth > 8:
        return
    if isinstance(obj, dict):
        for k, v in obj.items():
            _walk(v, path + [str(k)], out, depth + 1)
    elif isinstance(obj, (list, tuple)):
        for i, v in enumerate(obj):
            _walk(v, path + [str(i)], out, depth + 1)
    elif isinstance(obj, str):
        s = obj.strip()
        if s[:1] in "{[" and len(s) > 2:
            try:
                _walk(json.loads(s), path, out, depth + 1)
                return
            except Exception:
                pass
        out.append((".".join(path), s))


def find_audio(resp):
    """-> ("url", link) | ("b64", bytes) | None. Do tren moi chuoi trong phan hoi (ke ca JSON long trong chuoi 'payload')."""
    items = []
    _walk(resp, [], items)
    best = None
    for p, s in items:
        pl = p.lower()
        if re.match(r"https?://", s):
            sc = 0
            if "audio" in pl:
                sc += 3
            if _AUD.search(s):
                sc += 3
            if "url" in pl:
                sc += 1
            if "main" in pl or "play" in pl or "download" in pl:
                sc += 1
            if _IMG.search(s) or any(w in pl for w in ("cover", "image", "pic", "icon", "thumb", "avatar")):
                sc -= 6
            if best is None or sc > best[0]:
                best = (sc, s)
    if best is not None and best[0] > -3:
        return "url", best[1]
    for p, s in items:
        pl = p.lower()
        if len(s) > 2000 and _B64.match(s) and any(w in pl for w in ("audio", "data", "wav", "mp3", "voice", "speech")):
            try:
                raw = base64.b64decode(s + "=" * (-len(s) % 4), validate=False)
                if len(raw) > 500:
                    return "b64", raw
            except Exception:
                continue
    return None


def sniff_ext(b):
    if b[:3] == b"ID3" or (len(b) > 2 and b[0] == 0xFF and (b[1] & 0xE0) == 0xE0):
        return ".mp3"
    if b[:4] == b"RIFF":
        return ".wav"
    if b[4:8] == b"ftyp":
        return ".m4a"
    if b[:4] == b"OggS":
        return ".ogg"
    if b[:4] == b"fLaC":
        return ".flac"
    return ""


def api_error(resp):
    """Phan hoi bao loi? -> chuoi mo ta, hoac ''. """
    if not isinstance(resp, dict):
        return ""
    ret = resp.get("ret", resp.get("status_code", resp.get("code", "0")))
    if str(ret) not in ("0", "", "None", "success", "ok", "OK"):
        return "ret=%s %s" % (ret, resp.get("errmsg") or resp.get("message") or resp.get("msg") or "")
    tasks = ((resp.get("data") or {}).get("tasks") or []) if isinstance(resp.get("data"), dict) else []
    for t in tasks:
        st = str(t.get("status", "")).lower()
        if st in ("failed", "fail", "error"):
            return "task %s: %s" % (st, str(t.get("err_msg") or t.get("error") or t.get("message") or t)[:200])
    return ""


def find_audios(resp, n):
    """Phan hoi cua MOT tac vu co n doan <voice> -> danh sach n (loai, gia tri) theo dung thu tu, hoac None neu chua du / khong nhan ra.
    Uu tien 'danh sach co dung n phan tu, moi phan tu deu chua mot link audio'; neu khong thi n link audio khac nhau theo thu tu xuat hien."""
    if n <= 1:
        f = find_audio(resp)
        return [f] if f else None
    best = []

    def one(x):
        if isinstance(x, str):
            sx = x.strip()
            if re.match(r"https?://", sx):
                return None if _IMG.search(sx) else ("url", sx)
            if sx[:1] not in "{[":
                return None
        return find_audio(x)

    def visit(obj, depth=0):
        if best or depth > 8:
            return
        if isinstance(obj, str):
            sx = obj.strip()
            if sx[:1] in "{[" and len(sx) > 2:
                try:
                    obj = json.loads(sx)
                except Exception:
                    return
            else:
                return
        if isinstance(obj, (list, tuple)):
            if len(obj) == n:
                found = [one(x) for x in obj]
                if all(f is not None for f in found):
                    best.append(found)
                    return
            for x in obj:
                visit(x, depth + 1)
        elif isinstance(obj, dict):
            for v in obj.values():
                visit(v, depth + 1)

    visit(resp)
    if best:
        return best[0]
    items = []
    _walk(resp, [], items)
    urls = []
    for p, sx in items:
        pl = p.lower()
        if re.match(r"https?://", sx) and not _IMG.search(sx) and not any(w in pl for w in ("cover", "image", "pic", "icon", "thumb", "avatar")) \
                and (_AUD.search(sx) or "audio" in pl or "url" in pl):
            if sx not in urls:
                urls.append(sx)
    if len(urls) == n:
        return [("url", u) for u in urls]
    return None


def task_status(resp):
    try:
        return str(((resp.get("data") or {}).get("tasks") or [{}])[0].get("status", "")).lower()
    except Exception:
        return ""


def is_pressure(e):
    """Loi do bi gioi han toc do / qua tai / mang (khac loi do noi dung hay tai khoan) -> nen giam so yeu cau cung luc."""
    if isinstance(e, TtsBlocked):
        return True
    sc = getattr(e, "status_code", 0) or 0
    if sc in (408, 425, 429, 500, 502, 503, 504):
        return True
    n = type(e).__name__.lower()
    if "timeout" in n or "connection" in n or "chunkedencoding" in n:
        return True
    m = str(e).lower()
    return any(w in m for w in ("too many", "frequen", "rate limit", "quá tải", "busy", "timed out", "reset by peer", "exceededqpsquota", "40200011", "50700000", "connection failure"))


# ------------------------------------------------------------------ so yeu cau chay cung luc: tu tang khi on, tu giam khi bi gioi han
class Gate:
    """Cong dieu tiet. acquire()/release() quanh moi yeu cau; report(ok, pressure) de tu chinh. Khong co nut chinh tay: tool tu tim muc nhanh nhat ma CapCut van chap nhan."""

    def __init__(self, start, lo, hi, fast=False):
        """fast=True (SAMI, hang tram luong): cua so 24 ket qua, tang x1,4 moi cua so; giam x0,6 NHUNG chi 1 lan moi 6 giay (loi cua mot dot qua tai den dong loat sau khi treo 5-15 giay,
        neu giam theo tung loi thi cong tut ve muc thap nhat)."""
        self.cur, self.lo, self.hi = float(start), lo, hi
        self.cv = threading.Condition()
        self.active = 0
        self.peak = 0
        self._ok = self._bad = 0
        self.fast, self._last_dec = fast, 0.0
        self.hit = False                      # da tung cham tran (bi tu choi) -> tang lai tu tu thay vi x1,4 moi cua so
        self._win = 24 if fast else max(8, int(start))

    def acquire(self, cancel=lambda: False):
        with self.cv:
            while self.active >= int(self.cur):
                if cancel():
                    raise Cancelled("Đã dừng")
                self.cv.wait(0.25)
            self.active += 1
            self.peak = max(self.peak, self.active)

    def release(self):
        with self.cv:
            self.active -= 1
            self.cv.notify()

    def report(self, ok=True, pressure=False):
        with self.cv:
            if pressure:
                self._bad += 1
            elif ok:
                self._ok += 1
            n = self._ok + self._bad
            if n >= self._win:
                if self._bad / float(n) > 0.06:
                    now = time.time()
                    severe = self.fast and self._bad / float(n) > 0.5      # may chu tu choi gan het: ha manh va ha lai sau 1,5 giay (khong cho 6 giay trong luc hang nghin yeu cau bi tu choi)
                    if not self.fast or now - self._last_dec >= (1.5 if severe else 6.0):
                        self.cur = max(float(self.lo), self.cur * (0.3 if severe else 0.6))
                        self._last_dec = now
                        self.hit = True
                else:
                    self.cur = min(float(self.hi), self.cur * ((1.12 if self.hit else 1.4) if self.fast else 1.3) + 2.0) if self.fast else min(float(self.hi), self.cur + max(2.0, self.cur * 0.3))
                self._ok = self._bad = 0
                self._win = 24 if self.fast else max(8, int(self.cur))
                self.cv.notify_all()

    def __enter__(self):
        self.acquire()
        return self

    def __exit__(self, *a):
        self.release()


_POLL = (0.1, 0.12, 0.16, 0.22, 0.3, 0.4, 0.5)          # khoang cho giua cac lan hoi ket qua: bat dau rat ngan, tang dan (cu: co dinh 0.8 giay)
_FILL_SHORT = "Vâng."
_FILL_LONG = "Đây là câu thử nghiệm dùng để kiểm tra thứ tự âm thanh trả về, cố ý được viết dài hơn nhiều so với những câu ngắn còn lại trong lô này."


class _Run:
    """Dem ket qua cua mot lan synth_many (de dung som khi toan loi)."""

    def __init__(self, abort_after):
        self.ok = self.fail = 0
        self.first_err = None
        self.abort_after = abort_after

    def good(self):
        self.ok += 1

    def bad(self, e):
        self.fail += 1
        if self.first_err is None:
            self.first_err = e

    def should_abort(self):
        return self.ok == 0 and self.fail >= self.abort_after


# ------------------------------------------------------------------ dich vu
class TtsOrderError(TtsError):
    """Lo nhieu cau tra ve thu tu / noi dung khong khop voi cau da gui."""


def _ranks(v):
    order = sorted(range(len(v)), key=lambda i: v[i])
    r = [0.0] * len(v)
    i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and v[order[j + 1]] == v[order[i]]:
            j += 1
        for k in range(i, j + 1):
            r[order[k]] = (i + j) / 2.0
        i = j + 1
    return r


def _spearman(a, b):
    ra, rb = _ranks(a), _ranks(b)
    n = len(a)
    ma, mb = sum(ra) / n, sum(rb) / n
    num = sum((x - ma) * (y - mb) for x, y in zip(ra, rb))
    da = sum((x - ma) ** 2 for x in ra) ** 0.5
    db = sum((y - mb) ** 2 for y in rb) ** 0.5
    return num / (da * db) if da and db else 1.0


VOICE_FILE = os.path.join(DATA, "voice_status.json")
VOICE_TTL = 3 * 86400                             # giong DUNG DUOC: nho 3 ngay roi thu lai
VOICE_TTL_BAD = 3600                              # giong CapCut TU CHOI: chi nho 1 gio roi tu thu lai (vd ban vua tai giong do trong CapCut -> tu hien ra, khong can bam gi)


class VoiceBook:
    """Nho GIONG NAO CapCut NHAN (True) / TU CHOI bang TTSInvalidSpeaker (False), rieng cho tung thiet bi (device_id). Luu o ~/AutoStudioData/voice_status.json.
    Chi ghi False khi CapCut NOI RO giong khong hop le; loi mang / bi gioi han toc do / het gio cho KHONG tinh la giong hong (de nguyen 'chua biet')."""

    def __init__(self, path=None, ttl=None, ttl_bad=None):
        self.path = path or VOICE_FILE
        self.ttl = VOICE_TTL if ttl is None else ttl
        self.ttl_bad = VOICE_TTL_BAD if ttl_bad is None else ttl_bad
        self.lock = threading.RLock()
        self.d, self.mt = None, None
        self.on_change = None                          # on_change(dev, voice, ok) - goi (ngoai khoa) khi trang thai 1 giong DOI; giao dien dung de nap lai danh sach

    def _load(self):
        try:
            mt = os.path.getmtime(self.path)
        except OSError:
            mt = None
        if self.d is None or mt != self.mt:
            try:
                with open(self.path, "r", encoding="utf-8") as f:
                    d = json.load(f)
                self.d = d if isinstance(d, dict) else {}
            except Exception:
                self.d = {}
            self.mt = mt
        return self.d

    def _save(self, d):
        try:
            os.makedirs(os.path.dirname(self.path), exist_ok=True)
            tmp = "%s.%d.part" % (self.path, threading.get_ident())
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(d, f, ensure_ascii=False)
            os.replace(tmp, self.path)
            self.mt = os.path.getmtime(self.path)
        except Exception as e:
            log("khong ghi duoc %s: %s" % (self.path, e))

    def status(self, dev, voice, now=None):
        """True = dung duoc, False = CapCut tu choi, None = chua biet (chua thu hoac da het han)."""
        with self.lock:
            rec = (self._load().get(str(dev)) or {}).get(voice)
        if not isinstance(rec, list) or len(rec) != 2:
            return None
        try:
            if (time.time() if now is None else now) - float(rec[1]) > (self.ttl if rec[0] else self.ttl_bad):
                return None
            return bool(rec[0])
        except (TypeError, ValueError):
            return None

    def mark(self, dev, voice, ok):
        """Ghi ket qua 1 giong. Tra ve True neu trang thai DOI (hoac moi ghi lan dau), False neu van nhu cu."""
        ok = bool(ok)
        with self.lock:
            d = self._load()
            dv = d.setdefault(str(dev), {})
            old = dv.get(voice)
            same = isinstance(old, list) and len(old) == 2 and bool(old[0]) == ok
            if same and time.time() - float(old[1]) < (self.ttl if ok else self.ttl_bad) / 3:
                return False                           # khong ghi lai lien tuc cung mot ket luan
            dv[voice] = [1 if ok else 0, time.time()]
            self._save(d)
        if not same and self.on_change:
            try:
                self.on_change(str(dev), voice, ok)
            except Exception:
                pass
        return not same


BOOK = VoiceBook()


# Chu tieng Viet trung so La Ma (CapCut doc «vi» thanh «sáu», «xi» thanh «mười một»): chi doi chu GUI DI de doc, phu de giu nguyen.
# Chi doi dang thuong / viet hoa chu dau; dang VIET HOA HET (VI, XI...) la so La Ma that nen de nguyen.
_ROMAN_WORDS = {"vi": "vy", "xi": "si", "li": "ly", "mi": "my", "di": "dy"}
_ROMAN_RE = re.compile(r"(?<![\w])(%s)(?![\w])" % "|".join(sorted(set(k for w in _ROMAN_WORDS for k in (w, w.capitalize())), key=len, reverse=True)))


def speakable(text):
    """Chu dua cho giong CapCut: doi cac tu bi doc nham thanh so La Ma (vi -> vy, xi -> si, li -> ly, mi -> my, di -> dy)."""
    if not text:
        return text
    def sub(m):
        w = m.group(1)
        out = _ROMAN_WORDS[w.lower()]
        return out.capitalize() if w[0].isupper() else out
    return _ROMAN_RE.sub(sub, text)


def _sami_mod():
    from capcut_tts_api import legacy
    return legacy
_PROBE_TEXT = {"vi": "Xin chào.", "zh": "你好。", "ja": "こんにちは。", "ko": "안녕하세요.", "ru": "Привет.", "th": "สวัสดี", "ar": "مرحبا", "hi": "नमस्ते"}


class Engine:
    BATCH = None                 # None = chua thu; True = gui nhieu cau/lan da duoc kiem chung; False = khong dung duoc (dung chung trong tien trinh)
    _batch_retry_at = 0.0
    # Bi CapCut chan (ret=-6 shark): ngung gui toi _blk_until (60s, 2 phut, 4 phut... toi da 15 phut cho moi lan bi chan lien tiep), sau do chi cho 1 yeu cau thu cung luc
    # (_blk_probe) cho toi khi co 1 yeu cau thanh cong. Dung chung giua moi Engine trong tien trinh.
    _blk_lock = threading.Lock()
    _blk_probe = threading.Lock()
    _blk_until = 0.0
    _blk_n = 0
    _blk_logged = 0.0
    _BLK_CD = (60.0, 120.0, 300.0, 900.0, 1800.0, 3600.0, 7200.0, 14400.0)   # lan chan thu 1,2,3...: nghi 1p, 2p, 5p, 15p, 30p, 1h, 2h, toi da 4h

    def __init__(self, cancel=lambda: False, session_factory=None, device=None):
        from capcut_tts_api import CapCutClient, DeviceConfig
        self.cancel = cancel
        self._tl = threading.local()
        self._sf = session_factory
        dev = device
        src = "tham số truyền vào" if dev is not None else ""
        if dev is None:                                           # 1) danh tinh THAT cua CapCut dang cai tren may nay (uu tien cao nhat)
            dev, src = self._local_device(DeviceConfig)
        if dev is None:                                           # 2) device.json (chi khi may nay chua co nhat ky CapCut)
            for p in (os.path.join(DATA, "device.json"), os.path.join(APP_DIR, "device.json")):
                if os.path.isfile(p):
                    try:
                        dev = DeviceConfig.from_json_file(p)
                        src = "device.json"
                        log("Dung danh tinh thiet bi tu " + p)
                        break
                    except Exception as e:
                        log("device.json loi: %s" % e)
        if dev is None:                                           # 3) ma may da dung o lan truoc (khoa trong voice_status.json khac voi ma chung)
            dev, src = self._book_device(DeviceConfig)
        self.no_common = False                                    # True = khong co ma may cho duong common_task (duong SAMI khong can ma may)
        if dev is None:                                           # 4) KHONG con roi ve ma chung: khong co ma may thi dung han (tru khi nguoi dung cho phep ro rang)
            if self.allow_shared():
                src = "mã mặc định dùng chung (bạn đã cho phép)"
            else:
                src, self.no_common = "không có mã máy", True
        self.mode = self.tts_mode()                               # sami (mac dinh): chi SAMI, KHONG lui ve common_task | common: chi duong cu (khong con 'auto')
        self.sami_on = self.mode != "common"
        self.no_identity = self.no_common and not self.sami_on    # chi dung han khi KHONG con duong nao dung duoc
        self.sami_ws, self.sami_api = self._sami_cfg()
        self._sami_reuse_cfg()
        self.device, self.device_src = dev, src
        self.host = self._apply_host()
        self.catalog = os.path.join(APP_DIR, "Voice.json")
        self._CapCutClient = CapCutClient
        self.timeout = 90.0
        self.retries = 3
        self.last_raw = ""
        self.gate = self._gate_common = Gate(12, 3, 48)              # tu chinh: tang khi CapCut tra loi on dinh, giam khi bi gioi han (tran 48: bo 96 de de bi chan 'shark' khi chay dot lon)
        self._load_block()                       # nho trang thai bi chan tu lan chay truoc (can client / ma thiet bi da san sang)
        self.bgate = Gate(4, 2, 12)              # so LO nhieu cau chay cung luc
        self.bsize, self.bmax, self.bchars = 20, 120, 8000
        self._vc = None
        self._flock = threading.Lock()
        self._inflight = {}
        self._dlp = None
        self._dlp_lock = threading.Lock()
        self.info = {}
        self.probe_err, self.probe_pressure = "", False

    _nolocal_logged = ""
    diag_short = ""
    _local_logged = None

    @staticmethod
    def _local_device(DeviceConfig):
        """Khong co device.json: lay danh tinh THAT cua CapCut dang cai tren may (doc nhat ky cuc bo cua CapCut) -> (DeviceConfig|None, nguon)."""
        try:
            d = capcut_local.detect(cache_path=os.path.join(DATA, "capcut_identity.json"))
        except Exception as e:
            d = None
            log("Doc danh tinh CapCut tren may loi: %s" % e)
        Engine._write_diag(d)
        if d:
            try:
                dev = DeviceConfig.from_dict(d)
                if Engine._local_logged != d.get("_file"):
                    Engine._local_logged = d.get("_file")
                    log("Dung danh tinh thiet bi cua CapCut tren may nay (nhat ky %s)" % d.get("_file"))
                return dev, "CapCut trên máy này" + (" (nhớ lần trước)" if str(d.get("_file", "")).startswith("bo nho") else "")
            except Exception as e:
                log("Danh tinh doc tu CapCut khong dung duoc: %s" % e)
        try:
            _, dg = capcut_local.scan()
            mask = lambda t: re.sub(r"\d{6,}", "#", str(t))
            msg = ("Khong lay duoc danh tinh CapCut PC tu nhat ky/du lieu CapCut (neu cung khong co ma luu o lan truoc / device.json thi tool dung han, khong dung ma chung). Da quet %d tep trong %s trong %ss; "
                   "tep co truong ma thiet bi nhung chua dung duoc: %s" % (dg["files"], ", ".join(mask(r) for r in dg["roots"]) or "(khong thay thu muc CapCut)", dg["secs"],
                                                                         "; ".join("%s=%s" % (mask(n), "+".join(f)) for n, f in dg["matched"]) or "khong co"))
            Engine.diag_short = ("Đã quét %d tệp trong %ss · thư mục: %s · tệp có trường mã nhưng chưa dùng được: %s" % (
                dg["files"], dg["secs"], ", ".join(mask(r) for r in dg["roots"]) or "(không thấy thư mục CapCut)",
                "; ".join("%s=%s" % (mask(n), "+".join(f)) for n, f in dg["matched"]) or "không có"))
            if Engine._nolocal_logged != msg:
                Engine._nolocal_logged = msg
                log(msg)
        except Exception as e:
            log("Quet danh tinh CapCut loi: %s" % e)
        return None, "mã mặc định của thư viện"

    _diag_done = False

    @staticmethod
    def _write_diag(d):
        """Ghi 1 lan / lan chay tep chan_doan_ma_may.txt (KHONG chua ma may) canh log: khi tool khong doc duoc ma tren ban CapCut khac, gui tep nay la du de sua."""
        if Engine._diag_done:
            return
        Engine._diag_done = True
        try:
            os.makedirs(DATA, exist_ok=True)
            txt = capcut_local.diagnose(src=(d or {}).get("_file", ""), version=appinfo.VERSION, ident_found=bool(d))
            with open(os.path.join(DATA, "chan_doan_ma_may.txt"), "w", encoding="utf-8") as f:
                f.write(txt)
        except Exception as e:
            log("Ghi chan doan ma may loi: %s" % e)

    @staticmethod
    def allow_shared():
        """Cho phep dung ma mac dinh dung chung (de bi CapCut chan): bien moi truong AUTOSTUDIO_ALLOW_SHARED=1 hoac tep dung_ma_chung.txt canh du lieu / canh chuong trinh."""
        if os.environ.get("AUTOSTUDIO_ALLOW_SHARED", "").strip().lower() in ("1", "true", "yes", "on"):
            return True
        return any(os.path.isfile(os.path.join(d, "dung_ma_chung.txt")) for d in (DATA, APP_DIR))

    @staticmethod
    def _book_device(DeviceConfig):
        """Ma may DA DUNG o cac lan truoc: voice_status.json luu ket qua giong theo device_id. Ma nao khac ma chung cua thu vien = ma may that -> lay ma dung gan day nhat."""
        try:
            from capcut_tts_api import config as _cfg
            shared = str(_cfg.DEFAULT_DEVICE.get("device_id"))
            with open(VOICE_FILE, "r", encoding="utf-8") as f:
                book = json.load(f)
            best = None
            for k, voices in (book.items() if isinstance(book, dict) else ()):
                if not re.fullmatch(r"\d{15,20}", str(k)) or str(k) == shared or not isinstance(voices, dict):
                    continue
                last = max((float(r[1]) for r in voices.values() if isinstance(r, list) and len(r) == 2), default=0.0)
                if last and (best is None or last > best[0]):
                    best = (last, str(k))
            if best is None:
                return None, ""
            ident = {"device_id": best[1], "iid": best[1], "tdid": best[1], "device_platform": "windows"}
            v = capcut_local._version_from_apps()
            if v:
                ident.update({"appvr": v, "version_name": v, "version_code": v})
            if Engine._book_logged != best[1]:
                Engine._book_logged = best[1]
                log("Dung ma thiet bi da dung o lan truoc (voice_status.json, %s): CapCut tren may khong cho thay ma moi" % time.strftime("%Y-%m-%d %H:%M", time.localtime(best[0])))
            return DeviceConfig.from_dict(ident), "mã máy đã dùng lần trước"
        except Exception as e:
            log("Doc ma may cu tu voice_status.json loi: %s" % e)
            return None, ""

    _book_logged = ""

    NOID_SHORT = "Chưa có mã máy CapCut: tool dừng, KHÔNG gửi gì lên CapCut (không dùng mã chung nữa). Cách xử lý: mở CapCut PC, đăng nhập, dùng một lúc rồi chạy lại."

    def _no_identity_msg(self):
        return ("Tool CHƯA lấy được mã thiết bị thật của CapCut trên máy này nên KHÔNG gửi gì lên CapCut (tool không dùng mã chung của thư viện nữa vì mã đó nhiều người dùng chung, hay bị CapCut chặn). "
                "Cách xử lý: mở CapCut PC, đăng nhập, dùng một lúc rồi tắt, sau đó chạy lại tool để nó đọc lại mã. Dòng «Khong lay duoc danh tinh CapCut PC» trong nhật ký ghi tool đã quét những đâu. "
                "Nếu đã biết mã máy, tạo tệp device.json (xem README). Chỉ khi thật sự muốn dùng mã chung thì tạo tệp trống dung_ma_chung.txt trong thư mục AutoStudioData.")

    # --- nguoi dung / giong
    def voices(self, lang=None):
        from capcut_tts_api.models import VoiceInfo
        try:
            mt = os.path.getmtime(self.catalog)
        except OSError:
            mt = 0
        vc = self._vc
        if vc is None or vc[0] != mt:
            vc = (mt, VoiceInfo.load_catalog(self.catalog))          # doc 1 lan (truoc day doc lai o MOI yeu cau)
            self._vc = vc
        vs = vc[1]
        if lang:
            vs = [v for v in vs if v.lang.lower() == lang.lower()]
        return vs

    def langs(self):
        seen = []
        for v in self.voices():
            if v.lang not in seen:
                seen.append(v.lang)
        return seen

    def client(self):
        if getattr(self, "no_common", False):
            raise NoDeviceIdentity(self._no_identity_msg())
        c = getattr(self._tl, "c", None)
        if c is None:
            sess = self._sf() if self._sf else None
            c = self._CapCutClient(device=self.device, session=sess)
            c.list_voices = lambda lang=None, catalog_path=None, _c=self: _c.voices(lang)      # Voice.json nam canh app (ca khi dong goi)
            self._tl.c = c
        return c

    def _check(self):
        if self.cancel():
            raise Cancelled("Đã dừng")

    def _sleep(self, sec):
        end = time.time() + sec
        while True:
            left = end - time.time()
            if left <= 0:
                return
            self._check()
            time.sleep(min(0.2, left))

    # --- giong nao dung duoc (CapCut bao TTSInvalidSpeaker = giong do khong dung duoc tren thiet bi nay) --------------------------------------
    def _common_key(self):
        if getattr(self, "no_common", False):
            return "khong-co-ma-may"                      # khong lay trang thai giong cua ma chung/ma khac de hien ra nhu 'dung duoc'
        try:
            return str(self.client().device.device_id)
        except Exception:
            return "default"

    def device_key(self):
        """Khoa luu trang thai giong: duong SAMI dung khoa 'sami' (khong lien quan ma may), duong common_task dung ma thiet bi."""
        r = getattr(self._tl, "route", None)
        if r == "common":
            return self._common_key()
        if r == "sami" or self.sami_usable():
            return "sami"
        return self._common_key()

    def vname(self, voice):
        for v in self.voices():
            if v.voice_type == voice:
                return v.display_name.strip() or voice
        return voice

    def _bad_voice(self, er, voice):
        """CapCut noi giong khong hop le -> ghi nho (giong bi an khoi danh sach) va bao loi RO RANG. KHONG tu doi sang giong khac."""
        if voice and is_invalid_speaker(er):
            BOOK.mark(self.device_key(), voice, False)
            raise InvalidVoice("Giọng «%s» không dùng được: CapCut báo %s. Giọng này đã được ẩn khỏi danh sách — hãy chọn giọng khác." % (self.vname(voice), er))

    def _require_voice(self, voice):
        if BOOK.status(self.device_key(), voice) is False and not self._sami_skip(voice):
            raise InvalidVoice("Giọng «%s» đã bị CapCut từ chối trước đó (TTSInvalidSpeaker) nên không dùng được. Hãy chọn giọng khác, "
                               "hoặc bấm «Kiểm tra kết nối» để thử lại." % self.vname(voice))

    def voice_state(self, lang=None):
        """([dung duoc], [chua biet], [bi CapCut tu choi]) - moi muc la VoiceInfo, theo thu tu trong Voice.json."""
        dev = self.device_key()
        ok, unk, bad, seen = [], [], [], set()
        for v in self.voices(lang):
            if v.voice_type in seen:
                continue
            seen.add(v.voice_type)
            st = BOOK.status(dev, v.voice_type)
            (ok if st is True else bad if st is False else unk).append(v)
        return ok, unk, bad

    def probe_voice(self, v):
        """Thu 1 giong bang 1 cau ngan (khong thu lai, khong tai audio). True = CapCut nhan; False = CapCut bao TTSInvalidSpeaker;
        None = CHUA ket luan duoc (loi mang / bi gioi han / het gio) - khong ghi gi."""
        text = _PROBE_TEXT.get((v.lang or "").split("-")[0].lower(), "Hello.")
        S = _sami_mod() if getattr(self, "sami_on", False) else None
        if S is not None and self.sami_usable():                 # duong SAMI truoc
            self._tl.route = "sami"
            try:
                self._check()
                self._sami_call(text, v.voice_type, 1.0, 45.0)
                BOOK.mark("sami", v.voice_type, True)
                self._sami_good()
                return True
            except InvalidVoice:
                if not self.common_viable() or self._common_refused(v.voice_type):      # SAMI tu choi; common_task cung tung tu choi / dang bi chan -> khong gui them
                    return False
            except Cancelled:
                raise
            except Exception as e:
                self._sami_bad(e)
                self.probe_err = str(e)
                self.probe_pressure = is_pressure(e)
                log("thu giong %s (SAMI) chua ket luan duoc: %s" % (v.voice_type, e))
                if not self.common_viable():
                    return None
            finally:
                self._tl.route = None
        self._tl.route = "common"
        try:
            self._check()
            cl = self.client()
            res, task = self._create(cl, [text], v.voice_type, 1.0)
            self._wait(cl, res, task, 1, 45.0)
        except InvalidVoice:
            return False
        except Cancelled:
            raise
        except Exception as e:
            self.probe_err = str(e)
            self.probe_pressure = is_pressure(e)
            log("thu giong %s chua ket luan duoc: %s | phan hoi: %s" % (v.voice_type, e, self.last_raw[:300]))
            return None
        finally:
            self._tl.route = None
        BOOK.mark(self._common_key(), v.voice_type, True)
        return True

    def scan_voices(self, lang, force=False, workers=3, progress=None):
        """Tu thu cac giong cua 1 ngon ngu: chi giong CHUA biet (hoac tat ca neu force) -> ket qua luu vao BOOK. progress(xong, tong, ok, bi_tu_choi).
        Dung som neu 3 lan lien tiep khong ket luan duoc va chua giong nao dung (mat mang / bi chan) de khong bao CapCut vo ich.
        Tra ve dict(total, ok, bad, unknown, tested, err)."""
        if getattr(self, "no_identity", False):
            raise NoDeviceIdentity(self._no_identity_msg())
        if self.sami_usable():
            workers = max(int(workers), 6)                      # SAMI khong co gioi han 'shark' nhu common_task: thu song song nhieu hon
        dev = self.device_key()
        vs, seen = [], set()
        for v in self.voices(lang):
            if v.voice_type not in seen:
                seen.add(v.voice_type)
                vs.append(v)
        todo = [v for v in vs if force or BOOK.status(dev, v.voice_type) is None]
        self.probe_err, self.probe_pressure = "", False
        n_ok = n_bad = n_unk = 0
        err = ""
        ex = ThreadPoolExecutor(max_workers=max(1, min(int(workers), len(todo) or 1)))
        futs = {}
        it = iter(todo)
        pend, tested, streak = set(), 0, 0
        try:
            def feed():
                while len(pend) < max(1, int(workers)):
                    v = next(it, None)
                    if v is None:
                        return
                    f = ex.submit(self.probe_voice, v)
                    futs[f] = v
                    pend.add(f)
            feed()
            while pend:
                self._check()
                done, _ = _fwait(pend, timeout=0.25, return_when=FIRST_COMPLETED)
                for f in done:
                    pend.discard(f)
                    tested += 1
                    r = f.result()
                    if r is True:
                        n_ok += 1
                        streak = 0
                    elif r is False:
                        n_bad += 1
                        streak = 0
                    else:
                        n_unk += 1
                        streak += 1
                        err = err or self.probe_err
                    if progress:
                        progress(tested, len(todo), n_ok, n_bad)
                if (streak >= 3 and n_ok == 0) or (self.probe_pressure and streak >= 2):
                    err = err or "không kết nối được CapCut"
                    break
                feed()
        finally:
            ex.shutdown(wait=True, cancel_futures=True)
        ok, unk, bad = self.voice_state(lang)
        return dict(total=len(vs), ok=len(ok), bad=len(bad), unknown=len(unk), tested=tested, err=err, probed_ok=n_ok, probed_bad=n_bad, probed_unknown=n_unk)

    # --- duong SAMI (websocket): khong can ma may, khong di qua common_task/shark ----------------------------------------------------------
    _sami_lock = threading.Lock()
    _sami_tok = None                     # (token, app_key, thoi_diem)
    _sami_fail = 0                       # so lan lien tiep SAMI hong (khong tinh giong bi tu choi)
    _sami_off_until = 0.0                # tam bo qua SAMI toi luc nay (chi khi con duong common_task de dung)
    # So ket noi SAMI cung luc: bat dau 8 (muc da chay duoc tren may that), tu tang toi 16 khi on, tu giam xuong 2 khi bat tay TLS treo / may chu bao ban
    SAMI_AUTO = os.environ.get("AUTOSTUDIO_SAMI_AUTO", "1").strip() != "0"   # MAC DINH BAT (tu 2.5.63): bat dau o muc cao, thay SAMI tu choi (ExceededQPSQuota / dut ket noi) thi tu ha luong + nghi roi tang lai. Dat AUTOSTUDIO_SAMI_AUTO=0 de chay co dinh nhu 2.5.62
    _sami_gate = Gate(2000, 2000, 2000, fast=True)
    UI_MODE = None                       # chon tren giao dien (sami | common); bien moi truong AUTOSTUDIO_TTS_MODE van thang
    UI_PAR = None                        # so cau gui cung luc toi da qua SAMI (khong con o giao dien; dat bang code / bien AUTOSTUDIO_SAMI_PAR); mac dinh 2000, toi da 3000
    _sami_wait = [0, 0.0]                # [so lan, tong giay cho cong] - de biet cong (so luong cung luc) co phai la cho nghen khong
    _thr_level = 0                       # muc nghi khi bi gioi han toc do: 0..4 -> nghi 1 / 2 / 4 / 8 / 15 giay (giam dan khi thanh cong lai)
    _thr_next = 0.0                      # chua cho phep nang muc nghi truoc luc nay (hang nghin yeu cau cung bi tu choi chi tinh 1 lan)
    _thr_ok = 0
    _thr_events = 0
    _thr_logged = 0.0
    _THR_CD = (1.0, 2.0, 4.0, 8.0, 15.0)
    _sami_cool_until = 0.0               # may chu vua khong nhan ket noi moi nhieu lan -> nghi chut truoc khi noi tiep (tranh don dap)
    _sami_cool_n = 0
    _sami_ok_logged = False
    _SAMI_TTL = 5 * 3600.0

    @staticmethod
    def tts_mode():
        """sami (mac dinh) = chi SAMI | common = chi duong cu common_task. Khong con 'auto' (SAMI hong thi lui ve duong kia: may nao bi chan van bi chan) - gia tri 'auto' cu duoc doi thanh sami. Doi bang giao dien, tep tts_mode.txt trong AutoStudioData hoac bien AUTOSTUDIO_TTS_MODE."""
        m = (os.environ.get("AUTOSTUDIO_TTS_MODE") or "").strip().lower()
        if not m and Engine.UI_MODE in ("sami", "common"):
            m = Engine.UI_MODE
        if not m:
            for p in (os.path.join(DATA, "tts_mode.txt"), os.path.join(APP_DIR, "tts_mode.txt")):
                try:
                    with open(p, "r", encoding="utf-8-sig") as f:
                        m = f.read().strip().lower()
                except OSError:
                    continue
                if m:
                    break
        return m if m in ("sami", "common") else "sami"

    @staticmethod
    def sami_cap():
        """So cau toi da gui cung luc qua SAMI: bien AUTOSTUDIO_SAMI_PAR > Engine.UI_PAR > 2000 (mac dinh). Ke tu 8 toi 3000. Cong tu giam khi may chu bao ban nen dat cao khong gay hai."""
        v = None
        for x in (os.environ.get("AUTOSTUDIO_SAMI_PAR"), Engine.UI_PAR):
            try:
                if x not in (None, ""):
                    v = int(float(x))
                    break
            except (TypeError, ValueError):
                continue
        return max(8, min(3000, v if v else 2000))

    @staticmethod
    def _sami_cfg():
        """May chu SAMI: mac dinh cua thu vien; doi bang tep sami_ws.txt / sami_api.txt (AutoStudioData) hoac bien AUTOSTUDIO_SAMI_WS / AUTOSTUDIO_SAMI_API."""
        out = []
        for env, fn in (("AUTOSTUDIO_SAMI_WS", "sami_ws.txt"), ("AUTOSTUDIO_SAMI_API", "sami_api.txt")):
            v = (os.environ.get(env) or "").strip()
            if not v:
                for p in (os.path.join(DATA, fn), os.path.join(APP_DIR, fn)):
                    try:
                        with open(p, "r", encoding="utf-8-sig") as f:
                            v = f.read().strip()
                    except OSError:
                        continue
                    if v:
                        break
            out.append(v or None)
        return out[0], out[1]

    @staticmethod
    def _sami_reuse_cfg():
        """Tat tinh nang dung lai ket noi websocket: tao tep sami_reuse.txt (noi dung 0) trong AutoStudioData hoac dat bien AUTOSTUDIO_SAMI_REUSE=0."""
        v = (os.environ.get("AUTOSTUDIO_SAMI_REUSE") or "").strip().lower()
        if not v:
            for p in (os.path.join(DATA, "sami_reuse.txt"), os.path.join(APP_DIR, "sami_reuse.txt")):
                try:
                    with open(p, "r", encoding="utf-8-sig") as f:
                        v = f.read().strip().lower()
                except OSError:
                    continue
                if v:
                    break
        if v in ("0", "off", "no", "false", "tat"):
            S = _sami_mod()
            if S is not None:
                S.set_reuse(False)

    def sami_usable(self):
        """SAMI dung duoc? Tam nghi (sau 3 loi lien tiep) CHI khi con duong common_task khoe (chua tung bi chan) de lui ve; neu common_task dang bi chan thi cu dung SAMI."""
        if not getattr(self, "sami_on", False):
            return False
        return time.time() >= Engine._sami_off_until or not self.common_viable()

    def common_ready(self):
        return getattr(self, "mode", "sami") != "sami" and not getattr(self, "no_common", False)

    def common_viable(self):
        """Duong common_task co the dung lam du phong: co ma may, khong bi ep che do 'sami', va KHONG dang bi CapCut chan (bi chan thi gui vao chi them 1 lan chan + cho 60 giay+)."""
        return self.common_ready() and Engine._blk_n == 0 and Engine._block_left() <= 0

    def _common_refused(self, voice):
        """Giong nay da bi CapCut tu choi tren duong common_task truoc do (TTSInvalidSpeaker)?"""
        try:
            return BOOK.status(self._common_key(), voice) is False
        except Exception:
            return False

    @staticmethod
    def _sami_tok_path():
        return os.path.join(DATA, "sami_token.json")

    def _sami_token(self, bad=None):
        """(token, app_key) con han; xin moi khi het han hoac khi 'bad' (token vua bi tu choi) van la token dang giu."""
        S = _sami_mod()
        with Engine._sami_lock:
            t = Engine._sami_tok
            if t is None and bad is None:
                try:
                    with open(Engine._sami_tok_path(), "r", encoding="utf-8") as f:
                        d = json.load(f)
                    if time.time() - float(d.get("t", 0)) < Engine._SAMI_TTL and d.get("token") and d.get("key"):
                        t = Engine._sami_tok = (d["token"], d["key"], float(d["t"]))
                except Exception:
                    t = None
            if t is not None and time.time() - t[2] < Engine._SAMI_TTL and t[0] != bad:
                return t[0], t[1]
            try:
                tok, key = S.fetch_token(api_base=self.sami_api)
            except S.SamiError:
                raise
            Engine._sami_tok = (tok, key, time.time())
            try:
                os.makedirs(DATA, exist_ok=True)
                with open(Engine._sami_tok_path(), "w", encoding="utf-8") as f:
                    json.dump({"token": tok, "key": key, "t": time.time()}, f)
            except Exception:
                pass
            log("SAMI: da xin token moi (dung duoc vai gio, khong can ma may)")
            return tok, key

    @staticmethod
    def _sami_voice_rejected(e):
        """TaskFailed ma noi ve giong (speaker/voice/tone) -> giong nay khong dung duoc tren duong SAMI."""
        t = (getattr(e, "text", "") or str(e)).lower()
        return bool(re.search(r"speaker|voice|tone|timbre|音色", t)) and not re.search(r"token|auth|limit|frequen|too many|busy|quota|expire", t)

    def _sami_call(self, text, voice, rate, timeout):
        """Mot lan doc bang SAMI -> bytes audio. Nem Cancelled / InvalidVoice / SamiDown / TtsError."""
        S = _sami_mod()
        while time.time() < Engine._sami_cool_until:
            self._check()
            time.sleep(0.2)
        t_w = time.time()
        Engine._sami_gate.acquire(self.cancel)
        Engine._sami_wait[0] += 1
        Engine._sami_wait[1] += time.time() - t_w
        try:
            while time.time() < Engine._sami_cool_until:         # dang nghi vi bi gioi han toc do trong luc cho cong -> cho het gio nghi roi moi gui
                self._check()
                time.sleep(0.2)
            bad = None
            for att in (0, 1):
                self._check()
                tok, key = self._sami_token(bad)
                try:
                    data = S.synthesize(speakable(text), voice, rate, tok, key, ws_url=self.sami_ws, timeout=timeout, cancel=self.cancel)
                    Engine._sami_gate.report(True)
                    Engine._sami_cool_n = 0
                    self._sami_ok()
                    break
                except S.Cancelled:
                    raise Cancelled("Đã dừng")
                except S.SamiDown as e:
                    Engine._sami_gate.report(False, True)
                    self._sami_cool(e)
                    raise
                except S.SamiAuth as e:
                    bad = tok
                    if att:
                        raise S.SamiDown("SAMI vẫn từ chối token mới: %s" % e)
                except S.SamiRejected as e:
                    self.last_raw = "SAMI %s %s" % (e.code, e.text)
                    if self._sami_voice_rejected(e):
                        self._bad_voice("TTSInvalidSpeaker (SAMI: %s %s)" % (e.code, e.text), voice)
                    code, txt = str(getattr(e, "code", "")), str(getattr(e, "text", "") or "")
                    drop = code == "50700000" or bool(re.search(r"connection failure|overload", txt, re.I))      # 50700000: may chu SAMI tu ngat ket noi luc qua tai
                    thr = drop or code in ("40200011", "429", "503") or bool(re.search(r"limit|frequen|too many|busy|quota", txt, re.I))
                    err = TtsError("%s%s" % (e, (" (quá tải: máy chủ SAMI ngắt kết nối)" if drop else " (too many requests)") if thr else ""))
                    if thr:
                        err.throttle = True                           # KHONG phai loi cua cau nay: synth() se gui lai sau, khong tinh vao so lan thu
                        Engine._sami_gate.report(False, True)
                        self._sami_throttle(txt or code)
                    raise err
        finally:
            Engine._sami_gate.release()
        if len(data) < 300 or not sniff_ext(data):
            raise TtsError("SAMI trả về dữ liệu không phải audio (%d byte): %r" % (len(data), data[:60]))
        if not Engine._sami_ok_logged:
            Engine._sami_ok_logged = True
            log("SAMI: doc giong OK (%d byte, %s) - duong websocket hoat dong" % (len(data), sniff_ext(data)))
        return data

    def _sami_snap(self):
        S = _sami_mod() if getattr(self, "sami_on", False) else None
        if S is None or not hasattr(S, "timing_snapshot"):
            return None
        try:
            return (S.timing_snapshot(), list(Engine._sami_wait))
        except Exception:
            return None

    def _sami_stat(self, snap0=None):
        """Mot dong thong ke cho nhat ky: so ket noi moi / dung lai, thoi gian trung binh moi cau chia theo buoc (noi / cho am thanh dau / tong) va thoi gian cho cong."""
        S = _sami_mod() if getattr(self, "sami_on", False) else None
        if S is None or not hasattr(S, "reuse_state"):
            return ""
        try:
            r, c = S.reuse_state()
            out = " • SAMI: %d kết nối mới, %d lần dùng lại (%s), cổng %d" % (c["new"], c["reused"], "bật" if r["on"] else "TẮT: máy chủ không cho dùng lại", int(Engine._sami_gate.cur))
            s1 = self._sami_snap()
            if snap0 and s1:
                a, b = snap0[0], s1[0]
                n = b["n"] - a["n"]
                if n > 0:
                    wn = max(1, s1[1][0] - snap0[1][0])
                    out += " • mỗi câu (%d): nối %.2fs (%d mới) + chờ tiếng đầu %.2fs, tổng %.2fs, chờ cổng %.2fs, %.1f KB" % (
                        n, (b["conn"] - a["conn"]) / n, b["new"] - a["new"], (b["first"] - a["first"]) / n, (b["total"] - a["total"]) / n,
                        (s1[1][1] - snap0[1][1]) / wn, (b["bytes"] - a["bytes"]) / n / 1024.0)
            return out
        except Exception:
            return ""

    def _sami_throttle(self, why):
        """May chu SAMI tu choi vi gui qua nhanh (ExceededQPSQuota / ngat ket noi luc qua tai): MOI luong nghi chung 1 / 2 / 4 / 8 / 15 giay (nang dan khi van bi tu choi), cong cung ha xuong
        o Gate. Hang nghin yeu cau cung bi tu choi trong mot dot chi tinh MOT lan nghi (khong don dap)."""
        now = time.time()
        with Engine._sami_lock:
            if now < Engine._thr_next:
                return
            Engine._thr_level = min(Engine._thr_level + 1, len(Engine._THR_CD))
            cd = Engine._THR_CD[Engine._thr_level - 1] * (0.8 + 0.4 * random.random())
            Engine._sami_cool_until = max(Engine._sami_cool_until, now + cd)
            Engine._thr_next = now + cd + 0.5
            Engine._thr_ok = 0
            Engine._thr_events += 1
            lvl, ev = Engine._thr_level, Engine._thr_events
        log("SAMI: may chu tu choi vi gui qua nhanh (%s) -> moi luong nghi %.1f giay, cong ha con %d (muc nghi %d/%d, lan %d). Cau bi tu choi se tu gui lai, khong bi tinh la loi" % (
            str(why)[:60].replace("\n", " "), cd, int(Engine._sami_gate.cur), lvl, len(Engine._THR_CD), ev))

    @staticmethod
    def _sami_ok():
        """Mot yeu cau SAMI thanh cong: sau 15 cau lien tiep tot thi ha muc nghi xuong mot bac."""
        if Engine._thr_level:
            Engine._thr_ok += 1
            if Engine._thr_ok >= 15:
                Engine._thr_ok = 0
                Engine._thr_level -= 1

    def _sami_cool(self, e):
        """Loi ket noi (treo bat tay TLS, khong noi duoc): tu lan thu 2 lien tiep, tat ca luong nghi 1,5 / 3 / 6 / 12 / toi da 20 giay roi moi noi tiep."""
        if not Engine.SAMI_AUTO:
            return                                            # khong tu nghi / tu giam: cu gui tiep o muc luong da dat (loi tung cau da co thu lai rieng)
        with Engine._sami_lock:
            Engine._sami_cool_n += 1
            n = Engine._sami_cool_n
            if n >= 2 and re.search(r"không nối được|bắt tay|handshake|quá \d+ giây", str(e)):
                cd = min(20.0, 1.5 * (2 ** min(n - 2, 4)))
                Engine._sami_cool_until = max(Engine._sami_cool_until, time.time() + cd)
                if n in (2, 4, 8, 16):
                    log("SAMI: %d lan lien tiep khong noi duoc (%s) -> nghi %.1f giay, giam so luong cung luc (hien %d)" % (n, str(e)[:120], cd, int(Engine._sami_gate.cur)))

    def _sami_good(self):
        if Engine._sami_fail or Engine._sami_off_until:
            Engine._sami_fail = 0
            Engine._sami_off_until = 0.0

    def _sami_bad(self, e):
        with Engine._sami_lock:
            Engine._sami_fail += 1
            n = Engine._sami_fail
            sw = n >= 3 and self.common_viable()
            if sw:
                Engine._sami_off_until = time.time() + 300.0
        log("SAMI loi (lan %d lien tiep): %s%s" % (n, e, " -> tam bo SAMI 5 phut, dung common_task" if sw else ""))

    def _sami_skip(self, voice):
        """Giong nay da bi SAMI tu choi truoc do va con duong common_task -> di thang common_task."""
        return BOOK.status("sami", voice) is False and self.common_viable() and not self._common_refused(voice)

    # --- cac buoc cua mot tac vu
    @staticmethod
    def _key(voice, rate, text):
        return hashlib.md5(("%s|%g|%s" % (voice, rate, text)).encode("utf-8")).hexdigest()

    @staticmethod
    def _cached(key):
        for ext in (".mp3", ".wav", ".m4a", ".ogg", ".flac"):
            p = os.path.join(CACHE, key + ext)
            if os.path.isfile(p) and os.path.getsize(p) > 300:
                try:
                    os.utime(p, None)                       # vua dung -> khi don cache se bi xoa sau cung
                except OSError:
                    pass
                return p
        return None

    @staticmethod
    def _save(key, data):
        os.makedirs(CACHE, exist_ok=True)
        p = os.path.join(CACHE, key + (sniff_ext(data) or ".mp3"))
        tmp = "%s.%d.part" % (p, threading.get_ident())
        with open(tmp, "wb") as f:
            f.write(data)
        os.replace(tmp, p)
        return p

    # --- may chu CapCut: mac dinh 'sg' (Singapore)
    _host_logged = ""

    @staticmethod
    def _apply_host():
        """Muon thu may chu CapCut khac (vd ban VN) -> tao tep capcut_host.txt (1 dong, vd editor-api-vn.capcutapi.com) trong ~/AutoStudioData hoac canh chuong trinh,
        hoac dat bien moi truong AUTOSTUDIO_CAPCUT_HOST. CHI nhan *.capcutapi.com qua https (go nham khong lam ma thiet bi bi gui toi trang la). Xoa tep = ve mac dinh.
        Tool KHONG biet may chu nao khac co that / chap nhan duoc: neu ten khong phan giai duoc, loi mang se ghi ro ten may chu."""
        from capcut_tts_api import config as cfg
        raw, where = "", ""
        env = os.environ.get("AUTOSTUDIO_CAPCUT_HOST", "")
        if env.strip():
            raw, where = env, "biến môi trường"
        else:
            for p in (os.path.join(DATA, "capcut_host.txt"), os.path.join(APP_DIR, "capcut_host.txt")):
                try:
                    with open(p, "r", encoding="utf-8-sig") as f:
                        t = f.read()
                except OSError:
                    continue
                if t.strip():
                    raw, where = t, p
                    break
        if raw.strip() and not cfg.parse_host(raw):
            log("May chu CapCut tu %s KHONG hop le (%r): chi nhan *.capcutapi.com qua https -> dung mac dinh" % (where, raw.strip()[:80]))
            raw = ""
        url = cfg.set_base_url(raw)
        if Engine._host_logged != url:
            Engine._host_logged = url
            log("May chu CapCut: %s%s" % (url, (" (tu %s)" % where) if raw else " (mac dinh)"))
        return url

    # --- bi CapCut chan (ret=-6 shark block only)
    @staticmethod
    def _block_left():
        return max(0.0, Engine._blk_until - time.time())

    @staticmethod
    def _fmt_wait(sec):
        sec = int(sec + 0.999)
        if sec >= 3600:
            return "%d giờ %d phút" % (sec // 3600, (sec % 3600) // 60)
        if sec >= 60:
            return "%d phút" % ((sec + 59) // 60)
        return "%d giây" % sec

    @staticmethod
    def _blk_path():
        return os.path.join(DATA, "block_state.json")

    def _save_block(self, clear=False):
        """Nho trang thai bi chan ra tep (theo ma thiet bi) de tat/mo lai tool KHONG gui tiep luc dang bi chan (gui lien tuc khi dang bi chan keo dai thoi gian chan)."""
        try:
            key = self._common_key()
            try:
                with open(Engine._blk_path(), "r", encoding="utf-8") as f:
                    d = json.load(f)
                if not isinstance(d, dict):
                    d = {}
            except Exception:
                d = {}
            if clear:
                d.pop(key, None)
            else:
                d[key] = {"until": Engine._blk_until, "n": Engine._blk_n, "t": time.time(), "v": appinfo.VERSION}
            now = time.time()
            d = {k: v for k, v in d.items() if isinstance(v, dict) and now - float(v.get("t", 0)) < 7 * 86400}
            os.makedirs(DATA, exist_ok=True)
            tmp = Engine._blk_path() + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(d, f)
            os.replace(tmp, Engine._blk_path())
        except Exception:
            pass

    def _load_block(self):
        try:
            with open(Engine._blk_path(), "r", encoding="utf-8") as f:
                d = json.load(f)
            e = d.get(self._common_key()) if isinstance(d, dict) else None
            if not isinstance(e, dict):
                return
            if e.get("v") != appinfo.VERSION:                  # ban tool khac (da doi cach gui): bo trang thai chan cu, thu lai tu dau
                return
            now = time.time()
            if now - float(e.get("t", 0)) > 86400:             # cu qua 1 ngay: coi nhu het
                return
            n = int(e.get("n", 0))
            until = min(float(e.get("until", 0)), now + Engine._BLK_CD[-1] + 60)
            with Engine._blk_lock:
                if n > Engine._blk_n:
                    Engine._blk_n = n
                if until > Engine._blk_until:
                    Engine._blk_until = until
            left = Engine._block_left()
            if left > 0 and now - Engine._blk_logged > 20:
                Engine._blk_logged = now
                log("Doc trang thai bi CapCut chan da luu: con %s nua moi gui thu lai (tat/mo tool khong lam mat thong tin nay; muon bo: xoa tep block_state.json)" % Engine._fmt_wait(left))
        except Exception:
            pass

    def _block_msg(self, left=0.0):
        src = getattr(self, "device_src", "") or ""
        if src.startswith("CapCut"):
            how = ("Đang dùng mã thiết bị thật của CapCut cài trên máy này. Tool nhớ thời gian chờ cả khi tắt mở lại và trong lúc chờ KHÔNG gửi gì lên CapCut, nên bấm lại cũng không làm chặn lâu hơn. Hãy để máy nghỉ hết thời gian chờ; nếu sau đó vẫn bị chặn, mở CapCut PC, đăng nhập và dùng bình thường một lúc.")
        elif src == "device.json":
            how = ("Đang dùng device.json của bạn. Hãy cài CapCut PC, đăng nhập, mở một lần để tool tự lấy mã thật của máy, rồi đợi 30–60 phút và chạy lại.")
        else:
            how = ("Đang dùng mã thiết bị MẶC ĐỊNH dùng chung của thư viện (nhiều người cùng dùng nên rất dễ bị chặn). Hãy cài CapCut PC, đăng nhập, mở một lần để tool lấy mã thật của máy bạn, rồi đợi 30–60 phút và chạy lại.")
        when = ("Tool chỉ gửi thử lại được sau khoảng %s nữa." % Engine._fmt_wait(left)) if left > 1 else "Chạy lại thì tool chỉ gửi thử 1 yêu cầu trước."
        return ("CapCut đang CHẶN yêu cầu từ máy này (ret=-6 «shark block only» – cơ chế chống lạm dụng của CapCut; máy chủ: %s). Đây KHÔNG phải lỗi do câu chữ hay giọng đọc. " % (getattr(self, "host", "") or "?").replace("https://", "") +
                "Tool đã DỪNG gửi để không bị chặn lâu hơn; các câu đã đọc xong được nhớ nên chạy lại không phải làm lại. " + how + " " + when)

    def _note_block(self, er):
        with Engine._blk_lock:
            now = time.time()
            if now < Engine._blk_until:                       # nhieu yeu cau dang bay cung nhan loi chan trong 1 dot: chi tinh MOT lan (khong leo thang nghi 15 phut chi vi 1 dot)
                return TtsBlocked(self._block_msg(Engine._blk_until - now))
            Engine._blk_n += 1
            cd = Engine._BLK_CD[min(Engine._blk_n - 1, len(Engine._BLK_CD) - 1)]
            Engine._blk_until = now + cd
            say = now - Engine._blk_logged > 20
            Engine._blk_logged = now
            n = Engine._blk_n
        self._save_block()
        try:
            with self.gate.cv:
                self.gate.cur = float(self.gate.lo)
                self.gate._ok = self.gate._bad = 0
        except Exception:
            pass
        if say:
            log("CapCut CHAN yeu cau (lan %d lien tiep): %s -> ngung gui %d giay, nguon ma thiet bi: %s" % (n, er, int(cd), getattr(self, "device_src", "?")))
        return TtsBlocked(self._block_msg(cd))

    def _block_clear(self):
        cleared = False
        with Engine._blk_lock:
            if Engine._blk_n:
                Engine._blk_n = 0
                Engine._blk_until = 0.0
                cleared = True
                log("CapCut nhan yeu cau tro lai binh thuong (het bi chan)")
        if cleared:
            self._save_block(clear=True)

    def _create(self, cl, texts, voice, rate):
        if getattr(self, "no_common", False):
            raise NoDeviceIdentity(self._no_identity_msg())
        left = self._block_left()
        if left > 0:                                          # dang trong thoi gian nghi sau khi bi chan: KHONG gui gi len CapCut
            raise TtsBlocked(self._block_msg(left))
        careful = Engine._blk_n > 0
        if careful:                                           # vua bi chan: chi 1 yeu cau thu o mot thoi diem cho toi khi co 1 cai thanh cong
            while not Engine._blk_probe.acquire(timeout=0.25):
                self._check()
            left = self._block_left()
            if left > 0:
                Engine._blk_probe.release()
                raise TtsBlocked(self._block_msg(left))
        try:
            res = cl.create_tts_task([speakable(t) for t in texts], voice=voice, rate=("%g" % rate))
            raw = json.dumps(res, ensure_ascii=False)[:1500]
            self.last_raw = raw
            er = api_error(res)
            if er:
                if is_blocked(er):
                    raise self._note_block(er)
                self._bad_voice(er, voice)
                raise TtsError("CapCut từ chối tạo giọng: " + er)
            if Engine._blk_n:
                self._block_clear()
        finally:
            if careful:
                Engine._blk_probe.release()
        tasks = ((res.get("data") or {}).get("tasks") or [])
        if not tasks:
            raise TtsError("CapCut không trả về tác vụ nào. Phản hồi: " + raw[:300])
        tasks[0]["_voice"] = voice                          # _wait biet giong nao de ghi nho neu CapCut bao TTSInvalidSpeaker
        return res, tasks[0]

    def _wait(self, cl, res, task, n, limit):
        """Hoi ket qua voi khoang cho NGAN tang dan cho toi khi du n link audio. Tra ve danh sach n (loai, gia tri)."""
        tid, tok, bind = task.get("id"), task.get("token"), task.get("bind_id", "") or ""
        found = find_audios(res, n)
        t0, k, odd = time.time(), 0, 0
        while found is None:
            self._check()
            if time.time() - t0 > limit:
                raise TtsError("Quá %.0f giây chờ CapCut tạo giọng. Phản hồi cuối: %s" % (limit, self.last_raw[:300]))
            self._sleep(_POLL[min(k, len(_POLL) - 1)])
            k += 1
            q = cl.query_tts_task(tid, tok, bind)
            raw = json.dumps(q, ensure_ascii=False)[:1500]
            self.last_raw = raw
            er = api_error(q)
            if er:
                self._bad_voice(er, task.get("_voice"))
                raise TtsError("CapCut báo lỗi: " + er)
            found = find_audios(q, n)
            if found is None and task_status(q) in ("success", "done", "finished", "completed", "succeed", "succeeded"):
                odd += 1
                if odd >= (2 if n > 1 else 4):
                    raise TtsError("CapCut báo xong nhưng không nhận ra %s link audio trong phản hồi: %s" % (n if n > 1 else "", raw[:300]))
        return found

    def _fetch(self, kind, val):
        """Tai (hoac giai ma) mot audio -> bytes da kiem tra la file audio."""
        import requests
        if kind == "b64":
            data = val
        else:
            cl = self.client()
            s = cl.session or requests.Session()
            err = None
            for att in range(3):
                self._check()
                try:
                    r = s.get(val, timeout=60, headers={"User-Agent": "Mozilla/5.0"})
                    if r.status_code >= 400:
                        raise TtsError("Tải file audio lỗi HTTP %d: %s" % (r.status_code, val[:120]))
                    data = r.content
                    err = None
                    break
                except Cancelled:
                    raise
                except Exception as e:
                    err = e
                    if att < 2:
                        self._sleep(0.3 * (att + 1))
            if err is not None:
                raise err
        if len(data) < 300 or not sniff_ext(data):
            raise TtsError("File tải về không phải audio (%d byte): %r" % (len(data), data[:80]))
        return data

    def _download_many(self, found):
        if len(found) == 1:
            return [self._fetch(*found[0])]
        with self._dlp_lock:
            if self._dlp is None:
                self._dlp = ThreadPoolExecutor(max_workers=48)
        futs = [self._dlp.submit(self._fetch, k, v) for k, v in found]
        out, err = [], None
        for f in futs:
            try:
                out.append(f.result())
            except Exception as e:
                err = err or e
        if err is not None:
            raise err
        return out

    # --- mot cau
    def _once(self, text, voice, rate):
        S = _sami_mod() if getattr(self, "sami_on", False) else None
        sami_err = ""
        if S is not None and self.sami_usable() and not self._sami_skip(voice):
            self._tl.route = "sami"
            try:
                data = self._sami_call(text, voice, rate, self.timeout)
                self._sami_good()
                self._tl.last_key = "sami"
                return data
            except Cancelled:
                raise
            except InvalidVoice:                                 # SAMI khong co giong nay: thu common_task CHI khi no khoe va chua tung tu choi giong nay
                if not self.common_viable() or self._common_refused(voice):
                    raise
                log("Giong %s khong co tren SAMI -> thu common_task" % voice)
            except (S.SamiDown, TtsError) as e:                  # hong duong SAMI (mang / may chu / token / loi la)
                if getattr(e, "throttle", False):
                    raise                                        # bi gioi han toc do: khong tinh vao «SAMI hong lien tiep», khong nhay sang common_task
                self._sami_bad(e)
                if not (self.common_viable() and not self.sami_usable()):
                    # chua den luc bo SAMI (hoac common_task khong dung duoc / dang bi chan): bao loi de synth() THU LAI chinh duong SAMI.
                    # Nhay sang common_task o day khi 1 cau hong vai giay = tu rinh 'shark block' + cho 60 giay+ + dung ca lo.
                    if isinstance(e, TtsError):
                        raise
                    raise TtsError(str(e))
                sami_err = str(e)
                log("SAMI hong lien tiep -> chuyen sang duong common_task cho cau nay")
            finally:
                self._tl.route = None
        self._tl.route = "common"
        try:
            cl = self.client()
            res, task = self._create(cl, [text], voice, rate)
            found = self._wait(cl, res, task, 1, self.timeout)
            data = self._fetch(*found[0])
            self._tl.last_key = self._common_key()
            return data
        except (Cancelled, InvalidVoice):
            raise
        except Exception as e2:
            if sami_err:                                         # neu SAMI cung hong: noi ca hai nguyen nhan, khong de loi common_task che mat loi SAMI
                e2.args = ("Đường SAMI lỗi: %s | Đường common_task: %s" % (sami_err, e2),)
            raise
        finally:
            self._tl.route = None

    THR_FREE = 40                        # moi cau duoc gui lai toi 40 lan (hoac 5 phut) khi bi tu choi vi gioi han toc do ma khong tinh la loi
    THR_SECS = 300.0

    def synth(self, text, voice, rate=1.0):
        """-> duong dan file audio (cache theo giong+toc do+chu). Thu lai toi retries lan. Nhieu luong goi cung mot cau chi gui MOT yeu cau."""
        text = re.sub(r"\s+", " ", text or "").strip()
        if not text:
            raise TtsError("đoạn chữ rỗng")
        key = self._key(voice, rate, text)
        p = self._cached(key)
        if p:
            return p
        self._require_voice(voice)
        with self._flock:
            ev = self._inflight.get(key)
            owner = ev is None
            if owner:
                ev = self._inflight[key] = threading.Event()
        if not owner:
            while not ev.wait(0.25):
                self._check()
            p = self._cached(key)
            if p:
                return p
        try:
            err, att, free, t_thr = None, 0, 0, 0.0
            while att < self.retries:
                self._check()
                pressure = False
                try:
                    self.gate.acquire(self.cancel)
                    try:
                        data = self._once(text, voice, rate)
                    finally:
                        self.gate.release()
                    self.gate.report(True)
                    self._seen_ok(voice)
                    return self._save(key, data)
                except Cancelled:
                    raise
                except InvalidVoice as e:
                    log("synth: %s" % e)
                    raise
                except TtsBlocked:                              # bi CapCut chan: thu lai chi lam bi chan lau hon
                    raise
                except Exception as e:
                    err = e
                    pressure = is_pressure(e)
                    self.gate.report(False, pressure)
                    if getattr(e, "throttle", False) and free < Engine.THR_FREE and (not t_thr or time.time() - t_thr < Engine.THR_SECS):
                        # May chu SAMI tu choi vi gui qua nhanh: day KHONG phai loi cua cau nay -> khong ton luot thu, khong ghi nhat ky tung cau (da co dong tong ket o _sami_throttle); nghi roi gui lai.
                        t_thr = t_thr or time.time()
                        free += 1
                        self._sleep(random.uniform(0.3, 1.5) + min(free, 10) * 0.4)
                        continue
                    att += 1
                    log("synth lan %d loi (voice=%s, %d ky tu): %s | phan hoi: %s" % (att, voice, len(text), e, self.last_raw[:600]))
                    if att < self.retries:
                        self._sleep((1.5 if pressure else 0.6) * att)
            _trim_log()
            msg = str(err)
            if getattr(err, "throttle", False):
                msg += " — máy chủ SAMI đang giới hạn tốc độ; đợi 1–2 phút rồi bấm «Tạo giọng» lại (các câu đã đọc xong được giữ nguyên, chỉ đọc nốt câu còn thiếu)"
            raise TtsError(msg)
        finally:
            if owner:
                with self._flock:
                    self._inflight.pop(key, None)
                ev.set()

    # --- nhieu cau cung luc (mang) ---------------------------------------------------------------------------------------------------------
    def _seen_ok(self, voice):
        """Mot yeu cau that vua thanh cong -> giong nay dung duoc (khoi can thu lai)."""
        try:
            dev = getattr(self._tl, "last_key", None) or self.device_key()
            if BOOK.status(dev, voice) is not True:
                BOOK.mark(dev, voice, True)
        except Exception:
            pass

    def mode_text(self):
        if self.sami_usable():
            return "đọc từng câu qua đường websocket SAMI (không cần mã máy), tự chỉnh tới %d câu cùng lúc, dùng lại kết nối nếu máy chủ cho phép" % self.sami_cap()
        if Engine.BATCH:
            return "gửi nhiều câu mỗi lần (đã tự kiểm chứng), tối đa %d lô cùng lúc" % int(self.bgate.hi)
        return "gửi từng câu song song, tự chỉnh 4–%d luồng" % self.gate.hi

    def synth_many(self, texts, voice, rate=1.0, on_item=None, abort_after=6):
        """Nhieu cau -> {chu: duong_dan | Exception}. on_item(chu, ket_qua) duoc goi (tren luong GOI HAM) ngay khi tung cau xong.
        Dung cache; cau trung nhau chi gui 1 lan; gui theo lo nhieu cau/lan neu da kiem chung duoc, khong thi tung cau song song. Cau loi KHONG lam dung ca dot
        (tru khi loi ngay tu dau toan bo = hong ket noi / tai khoan -> nem loi dau tien)."""
        uniq, seen = [], set()
        for t in texts:
            t = re.sub(r"\s+", " ", t or "").strip()
            if t and t not in seen:
                seen.add(t)
                uniq.append(t)
        results = {}

        def emit(t, r):
            results[t] = r
            if on_item:
                on_item(t, r)
        os.makedirs(CACHE, exist_ok=True)
        todo = []
        for t in uniq:
            p = self._cached(self._key(voice, rate, t))
            if p:
                emit(t, p)
            else:
                todo.append(t)
        if not todo:
            return results
        self._require_voice(voice)
        run = _Run(abort_after)
        t0 = time.time()
        snap0 = self._sami_snap()
        if Engine.BATCH is False and time.time() > Engine._batch_retry_at > 0:
            Engine.BATCH = None                                   # da lau: thu kiem chung lai
        n0 = len(todo)
        if len(todo) >= 6 and Engine.BATCH is not False and not (self.sami_usable() and not self._sami_skip(voice)):
            todo = self._run_batches(todo, voice, rate, emit, run)
        if todo:
            if self.sami_usable() and not self._sami_skip(voice):
                cap = self.sami_cap()                                # SAMI: nhieu ket noi cung luc; cong chinh nam o Engine._sami_gate (tu giam khi loi), cong ngoai de co dinh = cap
                g = Engine._sami_gate
                if Engine.SAMI_AUTO:
                    if g.hi != cap or g.lo == g.hi:
                        Engine._sami_gate = Gate(min(cap, 256), 4, cap, fast=True)
                elif g.hi != cap or g.lo != cap:
                    Engine._sami_gate = Gate(cap, cap, cap, fast=True)   # co dinh: bat dau o muc cao nhat va KHONG tu giam (cap = lo = hi)
                self.gate = Gate(cap, cap, cap)
                if not Engine.SAMI_AUTO:
                    log("SAMI: chạy CỐ ĐỊNH %d luồng cùng lúc, không tự giảm khi lỗi (AUTOSTUDIO_SAMI_AUTO=0)" % cap)
                else:
                    log("SAMI: bắt đầu %d luồng, tăng nhanh tới tối đa %d; máy chủ từ chối (ExceededQPSQuota / ngắt kết nối) thì tự hạ luồng + nghỉ rồi gửi lại, câu bị từ chối không bị tính là lỗi" % (int(Engine._sami_gate.cur), cap))
            else:
                self.gate = self._gate_common
            keep = self.sami_usable() and not self._sami_skip(voice)
            if keep:
                held = {}

                def emit_run(t, r):                          # SAMI chay co dinh o luong cao: cau loi chua bao loi vao, giu lai de gui lai o luot it luong hon
                    if isinstance(r, Exception) and not isinstance(r, InvalidVoice):
                        held[t] = r
                    else:
                        emit(t, r)
                self._run_singles(todo, voice, rate, emit_run, run)
                if held:
                    self._retry_failed(held, voice, rate, emit, self.sami_cap())
            else:
                self._run_singles(todo, voice, rate, emit, run)
        bad = sum(1 for v in results.values() if isinstance(v, Exception))
        self.info = dict(texts=len(uniq), sent=n0, bad=bad, sec=time.time() - t0, batch=bool(Engine.BATCH), peak=self.gate.peak, bsize=self.bsize)
        log("synth_many: %d cau (%d phai gui, %d loi) trong %.1fs • %s • luong cao nhat %d%s" % (len(uniq), n0, bad, time.time() - t0, "THEO LO" if Engine.BATCH else "TUNG CAU",
                                                                                              self.gate.peak, self._sami_stat(snap0)))
        return results

    def _retry_failed(self, held, voice, rate, emit, cap):
        """Cau loi o luot dau (thuong do may chu tu choi bot khi hang nghin ket noi cung luc) -> gui lai theo cac luot IT LUONG hon: cap/5 (toi da 400) -> 120 -> 40 -> 12.
        Luot dau van chay het toc do; chi nhung cau loi moi bi gui lai cham hon cho toi khi xong. Cau con loi sau luot cuoi moi duoc bao loi."""
        auto = Engine.SAMI_AUTO
        for i, lvl in enumerate((60, 24, 8, 3) if auto else (min(400, max(4, cap // 5)), 120, 40, 12)):
            if not held:
                break
            lvl = max(2, min(lvl, max(2, cap // 2)))
            todo = list(held)
            held.clear()
            log("SAMI: %d cau loi o luot truoc -> gui lai o %d luong cung luc" % (len(todo), lvl))
            self._check()
            self._sleep(2.0 + 3.0 * i if auto else 2.0)                 # cho het gio nghi cua may chu (hang doi quota theo giay / phut) roi moi gui lai
            Engine._sami_gate = Gate(lvl, 2, lvl, fast=True) if auto else Gate(lvl, lvl, lvl, fast=True)
            self.gate = Gate(lvl, lvl, lvl)

            def emit2(t, r):
                if isinstance(r, Exception) and not isinstance(r, InvalidVoice):
                    held[t] = r
                else:
                    emit(t, r)
            self._run_singles(todo, voice, rate, emit2, _Run(10 ** 9))
            log("SAMI: gui lai xong, con %d/%d cau loi" % (len(held), len(todo)))
        if held:
            why = {}
            for r in held.values():
                k = re.sub(r"\s+", " ", str(r))[:70]
                why[k] = why.get(k, 0) + 1
            log("SAMI: con %d cau loi sau moi luot, ly do: %s" % (len(held), "; ".join("%s x%d" % (k, v) for k, v in sorted(why.items(), key=lambda kv: -kv[1])[:4])))
        for t, r in held.items():
            emit(t, r)

    def _run_singles(self, todo, voice, rate, emit, run):
        nw = max(1, min(self.gate.hi, len(todo)))
        ex = ThreadPoolExecutor(max_workers=nw)
        old_ss = None
        if nw > 200:                                    # hang tram/nghin luong: moi luong chi can ngan xep nho (mac dinh Windows 1 MB) -> do ton bo nho
            try:
                old_ss = threading.stack_size(512 * 1024)
            except (ValueError, RuntimeError):
                old_ss = None
        try:
            futs = {ex.submit(self.synth, t, voice, rate): t for t in todo}
        finally:
            if old_ss is not None:
                try:
                    threading.stack_size(old_ss)
                except (ValueError, RuntimeError):
                    pass
        # Hang doi hoan thanh: thay cho concurrent.futures.wait() tren hang nghin future moi vong (moi lan goi la O(so cau con lai) va chiem luong chinh + GIL -> cham chinh cac luong dang tai)
        dq = queue.Queue()
        for f in futs:
            f.add_done_callback(dq.put)
        left, total = len(futs), len(futs)
        snap_t, snap = time.time(), self._sami_snap()
        try:
            while left:
                self._check()
                try:
                    f = dq.get(timeout=0.25)
                except queue.Empty:
                    f = None
                if snap is not None and time.time() - snap_t >= 15.0:
                    snap_t, snap = self._sami_progress_log(snap_t, snap, total - left, total)
                if f is None:
                    continue
                left -= 1
                t = futs[f]
                try:
                    emit(t, f.result())
                    run.good()
                except Cancelled:
                    raise
                except TtsBlocked:
                    raise
                except Exception as e:
                    emit(t, e)
                    run.bad(e)
                if run.should_abort():
                    raise run.first_err
        finally:
            ex.shutdown(wait=True, cancel_futures=True)
            S = _sami_mod() if getattr(self, "sami_on", False) else None
            if S is not None and hasattr(S, "pool_trim"):
                S.pool_trim(32)                         # dong bot ket noi nhan roi (giu 32 cai moi nhat cho lan sau)

    def _sami_progress_log(self, t_prev, snap0, done, total):
        """Moi 15 giay trong luc dang tao giong: ghi toc do + thoi gian tung buoc vao nhat ky (de biet dang nghen o dau KHI DANG CHAY, khong phai cho xong)."""
        now = time.time()
        s1 = self._sami_snap()
        if s1 is None:
            return now, snap0
        try:
            a, b = snap0[0], s1[0]
            n, dt = b["n"] - a["n"], max(0.001, now - t_prev)
            line = "SAMI tien do: %d/%d cau • %.1f cau/s (%d cau / %.0fs) • dang chay %d, cong %d" % (done, total, n / dt, n, dt, Engine._sami_gate.active, int(Engine._sami_gate.cur))
            if Engine._thr_events:
                line += " • bi gioi han toc do %d lan (muc nghi %d)" % (Engine._thr_events, Engine._thr_level)
            if n > 0:
                wn = max(1, s1[1][0] - snap0[1][0])
                line += " • moi cau: noi %.2fs (%d moi) + cho tieng dau %.2fs, tong %.2fs, cho cong %.2fs • ket noi dung lai %s" % (
                    (b["conn"] - a["conn"]) / n, b["new"] - a["new"], (b["first"] - a["first"]) / n, (b["total"] - a["total"]) / n, (s1[1][1] - snap0[1][1]) / wn,
                    "bat" if self._sami_reuse_on() else "TAT")
            log(line)
        except Exception:
            pass
        return now, s1

    @staticmethod
    def _sami_reuse_on():
        S = _sami_mod()
        try:
            return bool(S.reuse_state()[0]["on"])
        except Exception:
            return False

    def _batch_job(self, chunk, voice, rate):
        n = len(chunk)
        self.bgate.acquire(self.cancel)
        try:
            cl = self.client()
            res, task = self._create(cl, chunk, voice, rate)
            found = self._wait(cl, res, task, n, 120.0 + 0.8 * n)
            self.bgate.report(True)
        except Exception as e:
            self.bgate.report(False, is_pressure(e))
            raise
        finally:
            self.bgate.release()
        datas = self._download_many(found)
        self._sanity(chunk, datas)
        self._seen_ok(voice)
        return {t: self._save(self._key(voice, rate, t), d) for t, d in zip(chunk, datas)}

    @staticmethod
    def _sanity(chunk, datas):
        """Lo >= 6 cau co do dai chu khac nhau ro ret: dung luong audio phai tang theo do dai chu, neu khong thi thu tu tra ve bi sai -> khong tin."""
        if len(chunk) < 6:
            return
        lens = [len(t) for t in chunk]
        if max(lens) < 1.5 * min(lens) + 4:
            return
        c = _spearman(lens, [len(d) for d in datas])
        if c < 0.5:
            raise TtsOrderError("thứ tự audio trả về không khớp với câu đã gửi (tương quan độ dài %.2f)" % c)

    def _run_batches(self, todo, voice, rate, emit, run):
        """Tra ve cac cau CHUA xong (de gui tung cau)."""
        if Engine.BATCH is None:
            todo = self._probe(todo, voice, rate, emit, run)
            if Engine.BATCH is not True or not todo:
                return todo
        texts_q, retry_q, singles = deque(todo), deque(), []

        def next_chunk():
            if retry_q:
                return retry_q.popleft()
            if not texts_q:
                return None
            out, chars = [], 0
            while texts_q and len(out) < self.bsize and (not out or chars + len(texts_q[0]) <= self.bchars):
                t = texts_q.popleft()
                out.append(t)
                chars += len(t)
            return out
        ex = ThreadPoolExecutor(max_workers=int(self.bgate.hi) + 2)
        live, consec = {}, 0
        gave_up = False
        try:
            while (texts_q or retry_q or live) and not gave_up:
                self._check()
                while len(live) < int(self.bgate.cur):
                    chunk = next_chunk()
                    if chunk is None:
                        break
                    live[ex.submit(self._batch_job, chunk, voice, rate)] = chunk
                if not live:
                    break
                done, _ = _fwait(list(live), timeout=0.25, return_when=FIRST_COMPLETED)
                for f in done:
                    chunk = live.pop(f)
                    try:
                        got = f.result()
                    except (Cancelled, InvalidVoice, TtsBlocked):             # giong bi CapCut tu choi / CapCut chan: dung ngay voi loi ro rang (chia nho lo / gui tung cau cung vo ich)
                        raise
                    except TtsOrderError as e:
                        log("Gui nhieu cau/lan: %s -> TAT, gui tung cau" % e)
                        Engine.BATCH = False
                        Engine._batch_retry_at = time.time() + 1800
                        singles.extend(chunk)
                        gave_up = True
                    except Exception as e:
                        consec += 1
                        log("Lo %d cau loi: %s | phan hoi: %s" % (len(chunk), e, self.last_raw[:400]))
                        if is_pressure(e):
                            retry_q.append(chunk)
                            self._sleep(0.5)
                        elif len(chunk) > 1:
                            h = len(chunk) // 2
                            retry_q.appendleft(chunk[h:])
                            retry_q.appendleft(chunk[:h])
                            self.bsize = max(2, h)
                            self.bmax = max(2, min(self.bmax, len(chunk) - 1))
                        else:
                            singles.extend(chunk)
                        if consec >= 6 and run.ok == 0:
                            log("Gui nhieu cau/lan lien tuc loi -> TAT, gui tung cau")
                            Engine.BATCH = False
                            Engine._batch_retry_at = time.time() + 1800
                            gave_up = True
                    else:
                        consec = 0
                        self.bsize = min(self.bmax, self.bsize * 2)
                        for t, p in got.items():
                            emit(t, p)
                            run.good()
        finally:
            ex.shutdown(wait=True, cancel_futures=True)
        left = list(singles)
        for c in retry_q:
            left.extend(c)
        left.extend(texts_q)
        for c in live.values():                                    # lo dang chay khi bo cuoc
            left.extend(c)
        return [t for t in dict.fromkeys(left)]

    def _probe(self, todo, voice, rate, emit, run):
        """Gui thu MOT lo nho gom vai cau khac do dai ro ret; chi bat che do theo lo khi: tra ve dung so link, va cau dai hon -> audio dai hon.
        Neu dung thi luu luon cac cau do (khong phi cong). Dat Engine.BATCH. Tra ve cac cau con lai."""
        srt = sorted(set(todo), key=len)
        pick = [srt[0]]
        for q in (len(srt) // 3, 2 * len(srt) // 3, len(srt) - 1):
            if srt[q] not in pick:
                pick.append(srt[q])
        lens = sorted(len(x) for x in pick)
        if len(pick) < 3 or lens[-1] < 1.6 * lens[0] + 4:
            pick += [f for f in (_FILL_SHORT, _FILL_LONG) if f not in pick]
        reason = ""
        for att in range(2):
            try:
                self._check()
                cl = self.client()
                res, task = self._create(cl, pick, voice, rate)
                found = self._wait(cl, res, task, len(pick), 90.0)
                datas = self._download_many(found)
                import audio
                tmp = []
                durs = []
                for i, d in enumerate(datas):
                    p = os.path.join(CACHE, "probe_%d_%d%s.tmp" % (os.getpid(), i, sniff_ext(d) or ".mp3"))
                    with open(p, "wb") as f:
                        f.write(d)
                    tmp.append(p)
                    durs.append(audio.probe_duration(p))
                for p in tmp:
                    try:
                        os.remove(p)
                    except OSError:
                        pass
                sizes = [len(d) for d in datas]
                use = durs if all(x > 0 for x in durs) else [float(x) for x in sizes]
                ls = [len(t) for t in pick]
                pairs = bad = 0
                for i in range(len(pick)):
                    for j in range(len(pick)):
                        if ls[j] >= 1.4 * ls[i] + 4:
                            pairs += 1
                            if not use[j] > 1.05 * use[i]:
                                bad += 1
                if pairs == 0 or bad:
                    reason = "thứ tự/độ dài không khớp (độ dài chữ %s → thời lượng %s)" % (ls, ["%.2f" % x for x in use])
                    break
                for t, d in zip(pick, datas):
                    p = self._save(self._key(voice, rate, t), d)
                    if t in todo:
                        emit(t, p)
                        run.good()
                Engine.BATCH = True
                log("Gui nhieu cau/lan: DA KIEM CHUNG (%d cau thu, do dai chu %s -> thoi luong %s giay)" % (len(pick), ls, ["%.2f" % x for x in use]))
                ps = set(pick)
                return [t for t in todo if t not in ps]
            except (Cancelled, InvalidVoice, TtsBlocked):                        # giong khong hop le / bi CapCut chan khong phai loi cua che do theo lo -> dung nguyen loi
                raise
            except Exception as e:
                reason = str(e)
                if att == 0 and is_pressure(e):
                    self._sleep(1.0)
                    continue
                break
        Engine.BATCH = False
        Engine._batch_retry_at = time.time() + 1800
        log("Gui nhieu cau/lan: KHONG dung duoc (%s) | phan hoi: %s -> gui tung cau song song" % (reason, self.last_raw[:500]))
        return todo
