# -*- coding: utf-8 -*-
"""LAY PHU DE BANG GIONG NOI: tach am thanh, gui len may chu nhan dang giong noi cua JIANYING (mac dinh) hoac CAPCUT (cung hang ByteDance, la chinh may chu ma
phan mem CapCut / Jianying dung o chuc nang «Tu dong tao phu de»), nhan lai tung cau kem moc thoi gian -> .srt canh video, ten = ten video goc.

 - QUYEN RIENG TU: AM THANH CUA VIDEO DUOC GUI LEN MAY CHU CUA BYTEDANCE. Giao dien hoi dong y 1 lan; khong dung cho video bi mat. Day la cach KHONG chinh thuc (nhu cac cong cu
   ben thu ba), co the bi doi / chan bat cu luc nao: khi do app bao loi ro rang va ban van co che do quet chu tren hinh (OCR).
 - Jianying: giao thuc tu cai lai (HTTP: upload_sign -> ApplyUploadInner (AWS SigV4) -> PUT -> audio_subtitle/submit -> query); cach hoat dong tham khao du an cong khai
   «jianying-subtitle» (GPLv3) — KHONG sao chep ma nguon.  CapCut: dung thu vien capcut_tts_api co san trong app (CapCutClient.transcribe_file).
 - Video dai duoc CHIA DOAN ~15 phut (cat o cho im lang gan nhat) de tung lan gui nho, khong het han; moc thoi gian cong don dung.
 - Tien xu ly am thanh (mac dinh BAT): loc tieng u tram, giam on nen nhe, can bang am luong (keo giong nho/thi tham len) roi doi mono 16 kHz.
 - 'Khong sot' (NHIEU LUOT): (1) luot 1 = cac doan ~15 phut; (2) luot 2 (mac dinh BAT) = quet lai TOAN BO video bang cac doan ngan ~4 phut, loc am khac, cat lech moc -> bo sung cau luot 1 bo sot;
   (3) doi chieu voi nang luong tieng noi: cho nao co tieng ma chua co chu thi nghe lai rieng NHIEU LUOT (khuech dai manh / am goc khong loc / phat cham 0.8x), moi doan co them ngu canh,
   khong gioi han so doan; cho nao van khong ra thi ghi vao bao cao.
Khong import tkinter."""
import hashlib, hmac, json, os, random, re, shutil, subprocess, tempfile, threading, time, uuid, zlib
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FuturesTimeout
from datetime import datetime, timezone

from . import ffmpeg_dl as fd
from . import cuefix as CF, slowvideo as SV, srtio, store
from .store import Cancelled, Fatal
from .videoinfo import ffmpeg, probe, out_srt_path, _run

NOWIN = fd.NOWIN

# ---- may chu Jianying (la bien o muc module de kiem thu tro sang may chu gia)
JY_API = "https://lv-pc-api-sinfonlinec.ulikecam.com"
JY_VOD = "https://vod.bytedanceapi.com"
JY_SCHEME = "https"                       # giao thuc cua may chu LUU TRU do upload_sign tra ve (kiem thu dung http)
JY_APPVR, JY_PF = "6.6.0", "4"
JY_UA = "Cronet/TTNetVersion:d4572e53 2024-06-12 QuicVersion:4bf243e0 2023-04-17"
JY_UA_UP = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/81.0.4044.138 Safari/537.36 Thea/1.0.1"

SERVERS = (("jianying", "Jianying (mặc định)"), ("capcut", "CapCut quốc tế"), ("bilibili", "Bilibili (Bijian)"))
NO_FALLBACK = ("bilibili",)                  # may chu cua Bilibili: khong nam trong chuoi tu chuyen (am thanh khong bi gui sang hang khac khi nguoi dung khong chon)
LANGS = (("zh-CN", "Tiếng Trung (zh-CN)"), ("en-US", "Tiếng Anh (en-US)"), ("vi-VN", "Tiếng Việt (vi-VN)"), ("ja-JP", "Tiếng Nhật (ja-JP)"), ("ko-KR", "Tiếng Hàn (ko-KR)"))
DEFAULTS = dict(server="jianying", fallback=True, language="zh-CN", clean=True, chunk=900.0, max_chars=16, regroup=True, line_chars=42, speed=1.0, gap_check=True, gap_retry=True, deep=True, deep_long=False, deep_chunk=240.0, rounds=3, workers=4, ocr_check=False)

# loc tieng u tram + giam on nen nhe + can bang am luong (tang toi da ~28 dB cho giong nho)
CLEAN = "highpass=f=60,afftdn=nf=-28,dynaudnorm=f=150:g=15:m=25:p=0.95"
CLEAN_HARD = "highpass=f=60,afftdn=nf=-25,dynaudnorm=f=100:g=11:m=50:p=0.97,volume=1.5"       # lan nghe lai cho cac doan nghi sot
# cac luot NGHE LAI cho doan nghi sot: (ten, chuoi loc, he so thoi gian). Moi luot dung kieu am thanh KHAC de may chu co co hoi nhan ra; atempo<1 phat cham (cau noi nhanh de nhan hon),
# thoi gian tra ve (theo am thanh da keo dai) nhan lai he so de ra dung moc cua video.
RELISTEN = (("khuếch đại mạnh", CLEAN_HARD, 1.0),
            ("âm thanh gốc, không lọc", "", 1.0),
            ("phát chậm 0.8×", "highpass=f=60,dynaudnorm=f=100:g=11:m=50:p=0.97,atempo=0.8", 0.8))
MAX_GAPS = 200                                                    # so doan nghi sot toi da nghe lai moi luot (uu tien doan dai nhat)
REPORT_MIN_GAP = 1.0                                              # giay: doan co tieng ma chua co chu NGAN hon nay (tieng dong, hoi tho) khong bao la thieu
DEEP_LONG_SEC = 3600.0                                            # video dai hon (giay): luot 2 toan bo bi bo (gui gap doi am thanh = lau gap doi), TRU KHI nguoi dung tick deep_long


def effective_deep(deep, dur, o):
    """Co chay luot 2 (quet lai ca video) khong? Video dai > 1 gio thi tat de nhanh, tru khi nguoi dung chu dong bat (deep_long). Doi chieu tieng thoai + nghe lai van chay."""
    return bool(deep) and not (float(dur) > DEEP_LONG_SEC and not o.get("deep_long"))


MIN_SPLIT = 150.0                                                 # doan loi mang/het gio dai >= 2 x so nay (giay) thi chia doi gui lai; ngan hon thi khong chia nua
NET_WORDS = ("timed out", "timeout", "connection", "aborted", "reset by", "chưa trả kết quả", "read timed", "broken pipe", "ssl")


def is_net_error(e):
    """Loi do MANG / het gio cho (dang chia nho doan gui lai hoac giam so luong gui cung luc), khac voi loi may chu tu choi / sai chu ky."""
    t = str(e).lower()
    return any(w in t for w in NET_WORDS)


def _sleep(sec, cancel):
    end = time.time() + sec
    while True:
        left = end - time.time()
        if left <= 0:
            return
        if cancel():
            raise Cancelled("Đã dừng")
        time.sleep(min(0.2, left))


# =============================================================== Jianying
def _tdid():
    """Ma may kieu client chinh thuc: 390 + chu so cuoi cua nam, roi 13 chu so (nam le: co dinh, nam chan: theo dia chi MAC)."""
    d = time.localtime().tm_year % 10
    return "%d%s" % (390 + d, "3278516897751" if d % 2 else str(uuid.getnode()).zfill(13))


def jy_sign(path, tdid, ts=None):
    """Chu ky MD5 cua yeu cau: md5('9e2c|<7 ky tu cuoi cua duong dan>|<pf>|<appvr>|<ts>|<tdid>|11ac'). -> (sign, ts)."""
    ts = str(int(ts if ts is not None else time.time()))
    raw = "9e2c|%s|%s|%s|%s|%s|11ac" % (path[-7:], JY_PF, JY_APPVR, ts, tdid)
    return hashlib.md5(raw.encode("utf-8")).hexdigest(), ts


def aws_sigv4_get(ak, sk, token, query, now=None, region="cn", service="vod"):
    """Chu ky AWS SigV4 cho GET '/?query' cua kho luu tru (chi ky 2 header x-amz-date + x-amz-security-token). -> dict header can gui."""
    now = now or datetime.now(timezone.utc)
    amz = now.strftime("%Y%m%dT%H%M%SZ")
    ds = amz[:8]
    hdr = {"x-amz-date": amz, "x-amz-security-token": token}
    names = ["x-amz-date", "x-amz-security-token"]
    canon = "\n".join(["GET", "/", query, "".join("%s:%s\n" % (k, hdr[k]) for k in names), ";".join(names), hashlib.sha256(b"").hexdigest()])
    scope = "%s/%s/%s/aws4_request" % (ds, region, service)
    sts = "\n".join(["AWS4-HMAC-SHA256", amz, scope, hashlib.sha256(canon.encode("utf-8")).hexdigest()])

    def h(k, m):
        return hmac.new(k, m.encode("utf-8"), hashlib.sha256).digest()
    key = h(h(h(h(("AWS4" + sk).encode("utf-8"), ds), region), service), "aws4_request")
    sig = hmac.new(key, sts.encode("utf-8"), hashlib.sha256).hexdigest()
    hdr["authorization"] = "AWS4-HMAC-SHA256 Credential=%s/%s, SignedHeaders=%s, Signature=%s" % (ak, scope, ";".join(names), sig)
    return hdr


class _Body:
    """Than yeu cau gui theo TUNG MANH NHO. Neu truyen nguyen khoi bytes thi Python gui bang 1 lenh sendall va gioi han cho (15 giay = thoi gian ket noi) tinh cho CA KHOI:
    doan mp3 ~5 MB + mang/VPN upload cham, hoac 3 luong gui cung luc => 'The write operation timed out'. Gui tung manh thi moi manh co han rieng, chi het han khi mang dung hang that.
    Co __len__ => requests tu dat Content-Length (khong chunked); lap lai duoc nen thu lai (tries) van gui lai tu dau."""

    def __init__(self, data, size=32768, cancel=None):
        self.data, self.size, self.cancel = data, int(size), cancel

    def __len__(self):
        return len(self.data)

    def __iter__(self):
        mv = memoryview(self.data)
        for i in range(0, len(mv), self.size):
            if self.cancel and self.cancel():
                raise Cancelled("Đã dừng")
            yield mv[i:i + self.size]


class BiliBlocked(Fatal):
    """Bilibili dang chan / han che toc do (HTTP 412 / 429 hoac ma loi trong JSON): khac loi tham so, cho vai phut thi thuong het."""


class BiliQuota(Fatal):
    """Tai khoan Bilibili (cookie dang nhap) het luot nhan dang mien phi (code 1500809): khong phai bi chan, doi ngay khong het; bo cookie thi chay duoc nhu nguoi chua dang nhap."""


class HttpFail(Fatal):
    """Loi HTTP co ma trang thai (None = loi mang / khong co phan hoi) de noi goi quyet dinh thu lai (vd Bilibili 412 = chong quet tu dong)."""
    status = None


class _Http:
    """requests co thu lai + dich loi mang ra tieng Viet."""

    def __init__(self, who, cancel, session=None):
        try:
            import requests
        except ImportError:
            raise Fatal("Thiếu thư viện «requests» (bản .exe đã kèm sẵn; chạy từ mã nguồn: pip install requests).")
        self.rq = requests
        self.s = session or requests.Session()
        self.who, self.cancel = who, cancel

    def call(self, method, url, what, timeout=(15, 90), tries=3, **kw):
        last, status = "", None
        for k in range(tries):
            if self.cancel():
                raise Cancelled("Đã dừng")
            try:
                r = self.s.request(method, url, timeout=timeout, **kw)
            except self.rq.RequestException as e:
                last = "%s: %s" % (type(e).__name__, str(e)[:140])
            else:
                if r.status_code < 400:
                    return r
                status = r.status_code
                last = "HTTP %d %s" % (r.status_code, (r.text or "")[:160].replace("\n", " "))
                if r.status_code < 500 and r.status_code != 429:
                    break
            if k + 1 < tries:
                _sleep(1.5 * (k + 1), self.cancel)
        err = HttpFail("%s — bước «%s» lỗi: %s (kiểm tra mạng / VPN / tường lửa)." % (self.who, what, last))
        err.status = status
        raise err


class Jianying:
    name = "Jianying"

    def __init__(self, cancel=lambda: False, session=None, **_):
        self.cancel = cancel
        self.h = _Http("Jianying", cancel, session)
        self.tdid = _tdid()

    # -- goi API co ky
    def _api(self, path, body, what, ctype=True):
        sign, ts = jy_sign(path, self.tdid)
        hd = {"User-Agent": JY_UA, "appvr": JY_APPVR, "device-time": ts, "pf": JY_PF, "sign": sign, "sign-ver": "1", "tdid": self.tdid}
        if ctype:
            hd["Content-Type"] = "application/json"
        r = self.h.call("POST", JY_API + path, what, headers=hd, data=json.dumps(body, separators=(",", ":")).encode("utf-8") if body is not None else None)
        try:
            j = r.json()
        except ValueError:
            raise Fatal("Jianying — «%s» trả về dữ liệu lạ: %s" % (what, (r.text or "")[:160]))
        if str(j.get("ret")) != "0":
            raise Fatal("Jianying báo lỗi ở bước «%s» (mã %s): %s" % (what, j.get("ret"), str(j.get("errmsg") or "")[:160]))
        return j

    # -- tai tep len kho luu tru
    def _upload(self, data, crc, progress):
        j = self._api("/lv/v1/upload_sign", {"biz": "pc-recognition"}, "xin quyền tải lên", ctype=False)
        c = j.get("data") or {}
        if not (c.get("access_key_id") and c.get("secret_access_key") and c.get("session_token")):
            raise Fatal("Jianying — không nhận được quyền tải lên: %s" % str(j)[:160])
        query = "&".join(["Action=ApplyUploadInner", "FileSize=%d" % len(data), "FileType=object", "IsInner=1", "SpaceName=lv-mac-recognition", "Version=2020-11-19", "s=5y0udbjapi"])
        hd = aws_sigv4_get(c["access_key_id"], c["secret_access_key"], c["session_token"], query)
        r = self.h.call("GET", "%s/?%s" % (JY_VOD, query), "xin chỗ lưu", headers=hd)
        try:
            addr = r.json()["Result"]["UploadAddress"]
            si, host = addr["StoreInfos"][0], addr["UploadHosts"][0]
            self.dest = dict(uri=si["StoreUri"], auth=si["Auth"], uid=si["UploadID"], host=host, token=c["session_token"])
        except (ValueError, KeyError, IndexError, TypeError):
            raise Fatal("Jianying — chỗ lưu trả về dữ liệu lạ: %s" % (r.text or "")[:160])
        d = self.dest
        base = "%s://%s/%s" % (JY_SCHEME, d["host"], d["uri"])
        hd = {"User-Agent": JY_UA_UP, "Authorization": d["auth"], "Content-CRC32": crc}
        r = self.h.call("PUT", "%s?partNumber=1&uploadID=%s" % (base, d["uid"]), "tải âm thanh lên", timeout=(30, 600), tries=4, headers=hd, data=_Body(data, cancel=self.cancel))
        try:
            ok = int(r.json().get("success", -1)) == 0
        except ValueError:
            ok = False
        if not ok:
            raise Fatal("Jianying — tải âm thanh lên không thành công: %s" % (r.text or "")[:160])
        self.h.call("POST", "%s?uploadID=%s" % (base, d["uid"]), "xác nhận tải lên", headers=hd, data=("1:%s" % crc).encode("utf-8"))

    def _commit_put(self, data, crc):
        """Mot so truong hop may chu doi them buoc nay (tai lai kem token); chi chay khi gui yeu cau nhan dang bi tu choi lan dau."""
        d = self.dest
        url = "%s://%s/%s?uploadID=%s&partNumber=1&x-amz-security-token=%s" % (JY_SCHEME, d["host"], d["uri"], d["uid"], d["token"])
        try:
            self.h.call("PUT", url, "chốt tải lên", timeout=(30, 600), tries=1, headers={"User-Agent": JY_UA_UP, "Authorization": d["auth"], "Content-CRC32": crc}, data=_Body(data, cancel=self.cancel))
        except Fatal:
            pass

    def _submit(self, max_chars):
        body = {"adjust_endtime": 200, "audio": self.dest["uri"], "caption_type": 2, "client_request_id": str(uuid.uuid4()), "max_lines": 1,
                "songs_info": [{"end_time": 6000, "id": "", "start_time": 0}], "words_per_line": int(max_chars)}
        j = self._api("/lv/v1/audio_subtitle/submit", body, "gửi yêu cầu nhận dạng")
        tid = (j.get("data") or {}).get("id")
        if not isinstance(tid, str) or not tid.strip():
            raise Fatal("Jianying — không có mã tác vụ nhận dạng: %s" % str(j)[:160])
        return tid

    def transcribe(self, path, progress=lambda p, t: None, timeout=420.0, max_chars=16, **_):
        """-> [dict(start_ms, end_ms, text)] theo thoi gian TRONG tep am thanh."""
        with open(path, "rb") as f:
            data = f.read()
        crc = "%08x" % (zlib.crc32(data) & 0xFFFFFFFF)
        progress(15, "tải âm thanh lên Jianying…")
        self._upload(data, crc, progress)
        progress(40, "gửi yêu cầu nhận dạng…")
        try:
            tid = self._submit(max_chars)
        except Fatal:
            self._commit_put(data, crc)                     # co the can buoc 'chot' -> thu lai 1 lan
            tid = self._submit(max_chars)
        progress(50, "chờ Jianying nhận dạng…")
        deadline = time.time() + timeout
        polls = 0
        while time.time() < deadline:
            j = self._api("/lv/v1/audio_subtitle/query", {"id": tid, "pack_options": {"need_attribute": True}}, "lấy kết quả")
            d = j.get("data")
            if d is not None:
                utt = d.get("utterances")
                if not isinstance(utt, list):
                    raise Fatal("Jianying — kết quả không có danh sách câu: %s" % str(j)[:160])
                return [dict(start_ms=float(u.get("start_time", 0)), end_ms=float(u.get("end_time", 0)), text=str(u.get("text", ""))) for u in utt if isinstance(u, dict)]
            polls += 1
            _sleep(0.8 if polls <= 8 else 2.0, self.cancel)                  # moi cho nhanh luc dau (cau ngan co ket qua som), sau do thua dan
        raise Fatal("Jianying chưa trả kết quả sau %d giây (máy chủ bận?) — thử lại sau." % int(timeout))


# =============================================================== CapCut quoc te (dung capcut_tts_api co san)
def load_device(app_dir=None):
    """Danh tinh thiet bi giong cach phan TTS dung (engine.Engine): 1) danh tinh THAT cua CapCut dang cai tren may nay
    (doc nhat ky cuc bo, capcut_local) > 2) device.json > 3) None (thu vien dung ma mac dinh dung chung)."""
    try:
        from capcut_tts_api import DeviceConfig
    except Exception:
        return None
    try:
        import capcut_local
        d = capcut_local.detect()
        if d:
            return DeviceConfig.from_dict(d)
    except Exception:                                        # noqa
        pass
    for d in (store.DATA, app_dir or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))):
        p = os.path.join(d or "", "device.json")
        if os.path.isfile(p):
            try:
                return DeviceConfig.from_json_file(p)
            except Exception:                                # noqa
                continue
    return None


CC_HOSTS = ("editor-api-sg.capcutapi.com", "edit-api-sg.capcut.com")      # may chu CapCut: dung dau tien, mat ket noi / khong phan giai ten thi thu cai sau
CC_OK = ("success", "succeed", "succeeded", "finished", "done", "completed", "complete", "ok")
CC_BAD = ("failed", "fail", "error", "canceled", "cancelled", "timeout", "expired", "rejected")
CC_SECRET = re.compile(r"(?i)(x-amz-security-token|access_key_id|secret_access_key|session_token|authorization|auth|sign|token)([\"'=:\s]+)([A-Za-z0-9+/=_\-%.]{4,})")


def cc_redact(text):
    """Che khoa / token trong noi dung ghi vao tep chan doan (tep nay nguoi dung co the gui lai cho nguoi ho tro)."""
    return CC_SECRET.sub(lambda m: m.group(1) + m.group(2) + "***", str(text))


class _CcSession:
    """Boc requests.Session cho thu vien CapCut: (1) thu lai khi rot mang / loi 5xx / 429, (2) than yeu cau lon gui theo TUNG MANH NHO (mang yeu / VPN khong con
    'write operation timed out'), (3) mat ket noi toi may chu dau thi thu may chu du phong, (4) ghi lai vet cac yeu cau gan nhat de bao dung nguyen nhan khi loi."""

    def __init__(self, cancel, session=None, hosts=CC_HOSTS):
        import requests
        self.rq = requests
        self.s = session or requests.Session()
        self.cancel, self.hosts = cancel, tuple(hosts)
        self.host = 0                                   # may chu dang dung (nho de cac buoc sau khong thu lai may chu hong)
        self.trace = []

    def _note(self, method, url, status, body):
        path = url.split("?", 1)[0].split("://", 1)[-1]
        self.trace.append("%s %s -> %s %s" % (method, path, status, cc_redact(body)[:400].replace("\n", " ")))
        del self.trace[:-8]

    def _swap(self, url, k):
        for h in self.hosts:
            if "://" + h in url:
                return url.replace("://" + h, "://" + self.hosts[k], 1)
        return url

    def _do(self, method, url, **kw):
        data = kw.get("data")
        if isinstance(data, (bytes, bytearray)) and len(data) > 65536:
            kw["data"] = _Body(bytes(data), cancel=self.cancel)
            kw["timeout"] = (20, 600)
        else:
            kw.setdefault("timeout", (15, 90))
        last = None
        for k in range(4):
            if self.cancel():
                raise Cancelled("Đã dừng")
            u = self._swap(url, self.host)
            try:
                r = self.s.request(method, u, **kw)
            except self.rq.RequestException as e:
                last = e
                self._note(method, u, type(e).__name__, str(e)[:160])
                if isinstance(e, (self.rq.ConnectionError,)) and "Max retries" in str(e) and self.host + 1 < len(self.hosts):
                    self.host += 1                        # may chu dau khong toi duoc -> thu may chu du phong cho cac buoc con lai
                _sleep(1.2 * (k + 1), self.cancel)
                continue
            self._note(method, u, r.status_code, (r.text or "")[:400])
            if r.status_code in (429,) or r.status_code >= 500:
                last = Fatal("HTTP %d" % r.status_code)
                _sleep(1.5 * (k + 1), self.cancel)
                continue
            return r
        if isinstance(last, Exception) and not isinstance(last, Fatal):
            raise last
        raise self.rq.RequestException("%s" % (last or "không có phản hồi"))

    def post(self, url, **kw):
        return self._do("POST", url, **kw)

    def get(self, url, **kw):
        return self._do("GET", url, **kw)

    def request(self, method, url, **kw):
        return self._do(method, url, **kw)


def cc_find_utterances(payload, depth=0):
    """Tim danh sach cau trong phan hoi CapCut (payload co the la chuoi JSON, hoac cau nam long trong result/data...). -> list dict hoac None."""
    if isinstance(payload, str):
        try:
            payload = json.loads(payload)
        except ValueError:
            return None
    if isinstance(payload, dict):
        u = payload.get("utterances")
        if isinstance(u, list):
            return u
        if depth < 3:
            for v in payload.values():
                if isinstance(v, (dict, str)) and (not isinstance(v, str) or v[:1] in "{["):
                    r = cc_find_utterances(v, depth + 1)
                    if r is not None:
                        return r
    elif isinstance(payload, list) and depth < 3:
        for v in payload:
            r = cc_find_utterances(v, depth + 1)
            if r is not None:
                return r
    return None


def cc_server_error(j):
    """Phan hoi cua may chu CapCut co bao loi khong? -> chuoi mo ta ('' neu khong)."""
    if not isinstance(j, dict):
        return ""
    ret = j.get("ret", j.get("code", j.get("status_code")))
    if ret is not None and str(ret) not in ("0", "", "None", "200"):
        return "mã %s: %s" % (ret, str(j.get("errmsg") or j.get("message") or j.get("msg") or j.get("error") or "")[:200])
    return ""


class CapCut:
    """CapCut quoc te: dung thu vien capcut_tts_api (ky yeu cau + tai len kho luu tru) nhung tu lam buoc cho ket qua de bao loi chinh xac va gui file theo manh nho."""
    name = "CapCut"

    def __init__(self, cancel=lambda: False, language="zh-CN", device=None, client_factory=None, session=None, debug_dir=None, **_):
        self.cancel, self.language = cancel, language
        self.device = device if device is not None else load_device()
        self._factory, self._session, self._debug_dir = client_factory, session, debug_dir
        self.trace = []

    def _client(self):
        try:
            if self._factory:
                c = self._factory(self.device)
                self.sess = getattr(c, "session", None)
                return c
            from capcut_tts_api import CapCutClient
            self.sess = _CcSession(self.cancel, self._session)
            return CapCutClient(device=self.device, session=self.sess)
        except Exception as e:                               # noqa
            raise Fatal("CapCut — không khởi tạo được thư viện: %s" % str(e)[:160])

    def _dump(self, why):
        """Ghi tep chan doan (khong co khoa/token) de biet CHINH XAC may chu CapCut tra ve gi. -> duong dan tep hoac ''."""
        try:
            d = self._debug_dir or store.DATA
            os.makedirs(d, exist_ok=True)
            dev = {}
            try:
                dv = self.device
                if dv is None:
                    from capcut_tts_api import DeviceConfig
                    dv = DeviceConfig()
                dev = {k: v for k, v in (dv.to_dict() if hasattr(dv, "to_dict") else {}).items() if k in ("appvr", "version_name", "device_platform", "pf", "region", "loc", "lan", "channel", "aid")}
            except Exception:                                # noqa
                pass
            p = os.path.join(d, "capcut_asr_debug.txt")
            with open(p, "w", encoding="utf-8") as f:
                f.write("Thời điểm: %s\nNgôn ngữ: %s\nLý do: %s\nThiết bị (không gồm mã máy): %s\nCác yêu cầu gần nhất:\n  %s\n" % (
                    time.strftime("%Y-%m-%d %H:%M:%S"), self.language, cc_redact(why)[:600], json.dumps(dev, ensure_ascii=False), "\n  ".join(getattr(getattr(self, "sess", None), "trace", []) or ["(không có)"])))
            return p
        except Exception:                                    # noqa
            return ""

    def _fail(self, msg):
        p = self._dump(msg)
        raise Fatal("CapCut báo lỗi: %s%s" % (msg, ("  (chi tiết ghi ở: %s)" % p) if p else ""))

    def transcribe(self, path, progress=lambda p, t: None, timeout=420.0, **_):
        c = self._client()
        try:
            progress(15, "tải âm thanh lên CapCut…")
            up = c.upload_audio(path)
            if self.cancel():
                raise Cancelled("Đã dừng")
            progress(40, "gửi yêu cầu nhận dạng…")
            dur = int(getattr(up, "duration_ms", 0) or 0) or 10000
            new = c.create_stt_task(audio_vid=up.vid, audio_md5=up.md5, duration_ms=dur, language=self.language)
        except Cancelled:
            raise
        except Fatal:
            raise
        except Exception as e:                               # noqa
            self._fail("%s: %s" % (type(e).__name__, str(e)[:300]))
        err = cc_server_error(new)
        tasks = (new.get("data") or {}).get("tasks") if isinstance(new, dict) else None
        if err or not tasks:
            self._fail("máy chủ không nhận yêu cầu nhận dạng — %s | %s" % (err or "không có tác vụ", str(new)[:300]))
        t0 = tasks[0]
        tid, token, bind = t0.get("id"), t0.get("token"), (t0.get("bind_id") or "")
        if not tid or not token:
            self._fail("tác vụ thiếu mã (id/token): %s" % str(t0)[:300])
        progress(50, "chờ CapCut nhận dạng…")
        deadline, polls, last = time.time() + timeout, 0, None
        while time.time() < deadline:
            if self.cancel():
                raise Cancelled("Đã dừng")
            try:
                q = c.query_stt_task(tid, token, bind_id=bind) if bind else c.query_stt_task(tid, token)
            except Cancelled:
                raise
            except Exception as e:                           # noqa
                if is_net_error(e) or "HTTP 5" in str(e):
                    polls += 1
                    _sleep(2.0, self.cancel)
                    continue
                self._fail("%s khi hỏi kết quả: %s" % (type(e).__name__, str(e)[:300]))
            err = cc_server_error(q)
            if err:
                self._fail("hỏi kết quả bị từ chối — %s" % err)
            qt = ((q.get("data") or {}).get("tasks") or []) if isinstance(q, dict) else []
            if qt:
                last = qt[0]
                st = str(last.get("status", "")).strip().lower()
                if st in CC_BAD:
                    self._fail("tác vụ nhận dạng thất bại (%s): %s" % (st, str(last)[:300]))
                utt = cc_find_utterances(last.get("payload"))
                if st in CC_OK or (utt is not None and st not in ("pending", "running", "queued", "processing", "waiting")):
                    if utt is None:
                        self._fail("tác vụ xong nhưng kết quả không có danh sách câu: %s" % str(last)[:300])
                    if self.cancel():
                        raise Cancelled("Đã dừng")
                    out = []
                    for u in utt:
                        if isinstance(u, dict) and str(u.get("text", "")).strip():
                            out.append(dict(start_ms=float(u.get("start_time", 0) or 0), end_ms=float(u.get("end_time", 0) or 0), text=str(u.get("text", ""))))
                    return out
            polls += 1
            _sleep(1.5 if polls <= 8 else 2.5, self.cancel)
        self._fail("CapCut chưa trả kết quả sau %d giây (trạng thái cuối: %s)" % (int(timeout), str((last or {}).get("status")) if last else "chưa có"))


# =============================================================== Bilibili (Bijian / 必剪)
BC_API = "https://member.bilibili.com/x/bcut/rubick-interface"
BC_MODEL = 7
BC_UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
BC_HEAD = {"User-Agent": BC_UA, "Cache-Control": "no-cache"}        # thieu 2 dong nay thi may chu tra 412 (bao cao cua nhung nguoi dung cong cu tuong tu)
BC_PROFILES = (                                                        # bi 412 (chong quet tu dong cua Bilibili) thi doi sang kieu tieu de khac o lan thu lai
    BC_HEAD,
    {"User-Agent": "Bilibili/1.0.0 (https://www.bilibili.com)"},          # giong thu vien bcut-asr. KHONG dat Content-Type o day: noi dung dang form / json do requests tu gan dung kieu (dat sai -> Bilibili tra code -400)
    {"User-Agent": BC_UA, "Accept": "application/json, text/plain, */*", "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8", "Referer": "https://member.bilibili.com/",
     "Origin": "https://member.bilibili.com", "Cache-Control": "no-cache"},
)
BC_CODE_TRIES = 4                                                      # ma loi trong JSON kieu «yeu cau loi / bi chan» (HTTP 200 nhung code khac 0): thu toi da bay nhieu lan, cho 3 6 12 giay
BC_RETRY_CODES = (-400, -352, -412, -429, -509, -799)
BC_COOLDOWNS = (60.0, 120.0, 240.0, 480.0, 900.0, 900.0, 900.0)       # bi chan het cach thu: nghi 1 / 2 / 4 / 8 / 15 / 15 / 15 phut (tong ~1 gio) roi hoi lai; bam Dung la dung ngay
BC_TRIES = 6                                                           # so lan thu moi buoc khi bi chan (412 / 429); cho 4 8 16 32 45 giay giua cac lan
BC_GAP = 1.0                                                           # giay toi thieu giua hai yeu cau toi Bilibili (ca tien trinh): hoi qua day de bi chan
BC_POLL = (6.0, 8.0, 10.0, 12.0, 15.0)                                 # khoang cach (giay) giua cac lan hoi ket qua cua MOT tac vu; lan sau nua giu 15 (+- 20% ngau nhien)
BC_QUOTA = 1500809                                                     # ma loi cua Bijian khi tai khoan dang nhap het luot nhan dang mien phi
BC_MAX_WORKERS = 3                                                     # tran o chon «so doan gui cung luc» tren tab Bilibili (nguoi dung chon ro thi cho toi da bay nhieu)
BC_WORKERS = 2                                                         # so doan gui cung luc toi da cho Bilibili (hang khac cho 3-4)
BC_COOKIE_HOST = "member.bilibili.com"                                 # cookie dang nhap CHI gan cho may chu nay (khong bao gio gui toi kho luu tru tai len / host khac)
BC_COOKIE_MAX = 60                                                     # so cookie toi da lay tu tep (tep cookie cua tab Tai co the rat nhieu dong)


def bili_cookie_pairs(path, now=None):
    """Doc tep cookie cua tab «Tai» (dinh dang Netscape) -> ([(ten, gia_tri)], da_dang_nhap): chi cookie cua bilibili.com (con het han thi bo), chi nhung cai co the gui qua tieu de HTTP.
    Khong co tep / khong doc duoc / khong co cookie bilibili -> ([], False). KHONG bao gio ghi gia tri ra nhat ky."""
    out, seen = [], set()
    now = time.time() if now is None else now
    try:
        with open(path, encoding="utf-8", errors="ignore") as f:
            for line in f:
                line = line.rstrip("\r\n")
                if not line.strip() or (line.startswith("#") and not line.startswith("#HttpOnly_")):
                    continue
                t = line.split("\t")
                if len(t) < 7:
                    continue
                dom = t[0].replace("#HttpOnly_", "").lstrip(".").lower()
                if dom != "bilibili.com" and not dom.endswith(".bilibili.com"):
                    continue
                try:
                    exp = int(float(t[4] or 0))
                except ValueError:
                    exp = 0
                if 0 < exp < now:
                    continue
                name, val = t[5].strip(), t[6].strip()
                if not name or name in seen or any(c in name + val for c in ";\r\n\x00") or not (name + val).isascii():
                    continue
                seen.add(name)
                out.append((name, val))
                if len(out) >= BC_COOKIE_MAX:
                    break
    except OSError:
        return [], False
    return out, any(n == "SESSDATA" for n, _ in out)

_bc_lock = threading.Lock()
_bc_last = [0.0]


_bc_ban_lock = threading.Lock()
_bc_ban = [0.0, None]                                                  # [thoi diem het chan chung (time.time), ma luong dat ra]: 1 luong bi chan thi cac luong khac cung nghi (dang gui them la keo dai lenh chan)


def _bc_set_ban(sec):
    """Mot luong vua bi Bilibili chan va di nghi `sec` giay: bao cho moi luong khac cung ngung gui yeu cau toi Bilibili den het luc do."""
    with _bc_ban_lock:
        _bc_ban[0] = max(_bc_ban[0], time.time() + sec)
        _bc_ban[1] = threading.get_ident()


def _bc_wait_ban(cancel, note=None):
    """Luong KHAC dang nghi vi bi chan -> cho den het luc do (tung buoc 5 giay, bao con bao lau, bam Dung la dung ngay). Luong da dat lenh chan thi tu nghi theo kich ban cua no, khong cho o day."""
    with _bc_ban_lock:
        until, owner = _bc_ban
    left = until - time.time()
    if owner == threading.get_ident() or left <= 0:
        return
    waited = 0.0
    while waited < left:
        if note:
            note(int(left - waited))
        step = min(5.0, left - waited)
        _sleep(step, cancel)
        waited += step


def _bc_pace(cancel):
    """Giu khoang cach toi thieu giua cac yeu cau toi Bilibili (nhieu luong cung hoi ket qua se bi chan 412)."""
    with _bc_lock:
        wait = _bc_last[0] + BC_GAP - time.time()
        if wait > 0:
            _sleep(wait, cancel)
        _bc_last[0] = time.time()
BC_FORMATS = {".mp3": "mp3", ".wav": "wav", ".m4a": "m4a", ".aac": "aac", ".flac": "flac"}


def bc_utterances(payload):
    """Phan hoi cua Bijian: 'result' la CHUOI JSON {"utterances":[{"transcript","start_time","end_time",...}]} (hoac da la dict). -> [dict(start_ms, end_ms, text)] hoac None neu chua co."""
    if isinstance(payload, (str, bytes)):
        if not payload:
            return None
        try:
            payload = json.loads(payload)
        except ValueError:
            return None
    if isinstance(payload, dict):
        if isinstance(payload.get("result"), (str, dict)) and "utterances" not in payload:
            return bc_utterances(payload["result"])
        payload = payload.get("utterances")
    if not isinstance(payload, list):
        return None
    out = []
    for u in payload:
        if not isinstance(u, dict):
            continue
        text = str(u.get("transcript", u.get("text", "")) or "").strip()
        if not text:
            continue
        try:
            a, b = float(u.get("start_time", 0)), float(u.get("end_time", 0))
        except (TypeError, ValueError):
            continue
        out.append(dict(start_ms=a, end_ms=max(a, b), text=text))
    return out


def _fmt_wait(sec):
    """72 -> «1 phút 12 giây», 45 -> «45 giây»."""
    sec = int(round(sec))
    return ("%d phút %02d giây" % (sec // 60, sec % 60)) if sec >= 60 else "%d giây" % sec


class Bilibili:
    """Bijian (必剪 — phan mem dung phim cua Bilibili) co chuc nang tao phu de tu giong noi (nhan dang tieng Trung / Anh, tu nhan ngon ngu). Giao thuc tham khao du an MIT
    «bcut-asr» (SocialSisterYi): xin tai nguyen -> PUT tung phan len kho luu tru -> chot (etag) -> tao tac vu -> hoi ket qua. Khong can dang nhap. Cach KHONG chinh thuc: co the bi doi / chan."""
    name = "Bilibili"

    def __init__(self, cancel=lambda: False, session=None, cookies=None, **_):
        self.cancel = cancel
        self.http = _Http("Bilibili", cancel, session)
        self.prof = 0                                    # kieu tieu de dang dung (chi so trong BC_PROFILES): nho kieu da qua duoc de cac yeu cau sau dung luon
        self.cookies = list(cookies or [])               # cookie dang nhap (tu tab Tai), tuy chon: giong ung dung Bijian chinh thuc, de bot bi chan 412
        self.note = lambda s: None                       # ghi 1 dong vao nhat ky cua nguoi dung (noi goi dat); dung cho thong bao hiem: bat dau nghi vi bi chan, bo cookie vi het luot
        self._prog = lambda p, t: None                   # tien do cua lan transcribe dang chay (de hien «dang cho» ca khi luong khac gay ra lenh chan)
        self._set_cookies()

    def _set_cookies(self):
        """Dat cookie vao phien, GAN RIENG cho member.bilibili.com (host chinh xac): yeu cau len kho luu tru (PUT) khong mang theo. Dung kho cookie cua phien chu khong tu tay chen tieu de
        «Cookie» (requests se ghi de tieu de do ngay khi may chu tra Set-Cookie)."""
        jar = getattr(self.http.s, "cookies", None)
        if jar is None:
            self.cookies = []
            return
        for n, v in self.cookies:
            jar.set(n, v, domain=BC_COOKIE_HOST, path="/")

    def _drop_cookies(self):
        """Cookie het han / bi tu choi (code -101 «chua dang nhap») -> bo di va chay tiep nhu khong co cookie."""
        jar = getattr(self.http.s, "cookies", None)
        for n, _ in self.cookies:
            try:
                jar.clear(BC_COOKIE_HOST, "/", n)
            except (KeyError, AttributeError):
                pass
        self.cookies = []

    def _call(self, method, url, what, **kw):
        """Goi Bilibili: giu nhip; bi chan (412 / 429) thi cho lau dan va doi kieu tieu de roi thu lai, het BC_TRIES lan moi bao loi."""
        k = 0
        while True:
            _bc_wait_ban(self.cancel, lambda left: self._prog(8, "Bilibili đang chặn (luồng khác phát hiện) — chờ %d giây rồi gửi tiếp…" % left))
            _bc_pace(self.cancel)
            idx = (self.prof + k) % len(BC_PROFILES)
            try:
                r = self.http.call(method, url, what, headers=BC_PROFILES[idx], **kw)
                self.prof = idx
                return r
            except HttpFail as e:
                if e.status not in (412, 429):
                    raise
                k += 1
                if k >= BC_TRIES:
                    raise BiliBlocked("Bilibili đang CHẶN yêu cầu (HTTP %s — chống quét tự động) ở bước «%s», đã thử %d lần với %d kiểu tiêu đề. "
                                "Đợi vài phút rồi chạy lại, hoặc đổi mạng / bật tắt VPN. (%s)" % (e.status, what, k, len(BC_PROFILES), str(e)[:120]))
                _sleep(min(45.0, 4.0 * 2 ** (k - 1)), self.cancel)

    def _api(self, method, path, what, **kw):
        k = 0
        while True:
            r = self._call(method, BC_API + path, what, **kw)
            try:
                j = r.json()
            except ValueError:
                raise Fatal("Bilibili — bước «%s»: máy chủ không trả JSON: %s" % (what, (r.text or "")[:140].replace("\n", " ")))
            code = j.get("code", 0) if isinstance(j, dict) else None
            if code == 0:
                break
            msg = str((j or {}).get("message", ""))[:140] if isinstance(j, dict) else ""
            if code == -101 and self.cookies:                       # cookie het han / khong dung -> bo cookie, thu lai nhu nguoi chua dang nhap (khong tinh la mot lan thu)
                self._drop_cookies()
                continue
            if code == BC_QUOTA:
                raise BiliQuota("Bilibili báo tài khoản đăng nhập đã HẾT LƯỢT nhận dạng miễn phí (code %s, bước «%s»). Đây không phải bị chặn: đợi không hết ngay được. "
                                "Bỏ tick cookie để chạy không đăng nhập, hoặc đổi sang tài khoản khác." % (code, what))
            if code in BC_RETRY_CODES and k + 1 < BC_CODE_TRIES:       # hay gap khi Bilibili tam chan / han che toc do: cho roi thu lai bang kieu tieu de khac
                k += 1
                self.prof = (self.prof + 1) % len(BC_PROFILES)
                _sleep(min(30.0, 3.0 * 2 ** (k - 1)), self.cancel)
                continue
            if code in BC_RETRY_CODES:
                raise (Fatal if code == -400 else BiliBlocked)("Bilibili báo lỗi ở bước «%s»: code %s %s — đã thử %d lần. Thường do Bilibili tạm chặn / hạn chế tốc độ; đợi vài phút rồi chạy lại "
                            "hoặc đổi mạng / bật tắt VPN." % (what, code, msg, k + 1))
            raise Fatal("Bilibili báo lỗi ở bước «%s»: code %s %s" % (what, code if isinstance(j, dict) else "?", msg))
        d = j.get("data")
        if not isinstance(d, dict):
            raise Fatal("Bilibili — bước «%s» không trả dữ liệu: %s" % (what, str(j)[:160]))
        return d

    def transcribe(self, path, progress=lambda p, t: None, timeout=420.0, **kw):
        """-> [dict(start_ms, end_ms, text)] theo thoi gian TRONG tep am thanh. Bilibili chan / han che toc do thi nghi (BC_COOLDOWNS, tong ~1 gio) roi lam lai chinh doan nay,
        de video dai (nhieu gio) khong bi bo do chi vi bi chan; trong luc nghi cac luong khac cung ngung gui. Het luot mien phi cua tai khoan dang nhap (1500809) thi bo cookie, gui lai khong dang nhap."""
        self._prog = progress
        tid = None                                                         # ma tac vu: giu lai neu bi chan o buoc lay ket qua -> chi hoi lai sau khi nghi, KHONG tai am thanh len lai (tac vu van con ben Bilibili)
        n = 0
        while True:
            try:
                if tid is None:
                    tid = self._submit(path, progress)
                return self._poll(tid, progress, timeout)
            except BiliQuota:
                if not self.cookies:
                    raise
                self._drop_cookies()                                       # tac vu (neu co) thuoc tai khoan da het luot -> lam lai tu dau, khong dang nhap
                tid = None
                self.note("⚠ Tài khoản Bilibili trong cookie đã hết lượt nhận dạng miễn phí (code %s) — bỏ cookie, chạy tiếp không đăng nhập." % BC_QUOTA)
            except BiliBlocked:
                if n >= len(BC_COOLDOWNS):
                    raise
                wait = BC_COOLDOWNS[n]
                n += 1
                _bc_set_ban(wait)                                          # bao cac luong khac cung nghi
                what = "hỏi lại kết quả" if tid else "thử lại đoạn này"
                self.note("⏸ Bilibili đang chặn — nghỉ %s rồi %s (lần %d/%d). Các đoạn đã xong được giữ lại, bấm Dừng lúc nào cũng được." % (_fmt_wait(wait), what, n, len(BC_COOLDOWNS)))
                waited = 0.0
                while waited < wait:                                       # nghi tung buoc 5 giay: hien thoi gian con lai va bam Dung la dung ngay
                    progress(8, "Bilibili đang chặn — nghỉ %s rồi %s (lần %d/%d)…" % (_fmt_wait(wait - waited), what, n, len(BC_COOLDOWNS)))
                    step = min(5.0, wait - waited)
                    _sleep(step, self.cancel)
                    waited += step

    def _submit(self, path, progress):
        """Tai am thanh len + tao tac vu nhan dang -> ma tac vu."""
        fmt = BC_FORMATS.get(os.path.splitext(path)[1].lower())
        if not fmt:
            raise Fatal("Bilibili chỉ nhận âm thanh mp3 / wav / m4a / aac / flac (tệp này là «%s»)." % os.path.splitext(path)[1])
        with open(path, "rb") as f:
            data = f.read()
        progress(10, "xin chỗ tải lên Bilibili…")
        d = self._api("POST", "/resource/create", "xin tải lên", data={"type": 2, "name": "audio." + fmt, "size": len(data), "resource_file_type": fmt, "model_id": BC_MODEL})
        urls, per = d.get("upload_urls"), int(d.get("per_size") or 0)
        if not isinstance(urls, list) or not urls or per <= 0 or not all(k in d for k in ("in_boss_key", "resource_id", "upload_id")):
            raise Fatal("Bilibili — phản hồi «xin tải lên» thiếu thông tin: %s" % str(d)[:160])
        etags = []
        for i, u in enumerate(urls):
            progress(12 + int(25 * i / len(urls)), "tải âm thanh lên Bilibili (%d/%d)…" % (i + 1, len(urls)))
            r = self.http.call("PUT", u, "tải phần %d/%d" % (i + 1, len(urls)), timeout=(15, 180), data=data[i * per:(i + 1) * per])      # kho luu tru (khong phai may chu Bilibili chinh): khong can giu nhip
            et = r.headers.get("Etag") or r.headers.get("ETag")
            if not et:
                raise Fatal("Bilibili — phần %d tải lên không trả Etag." % (i + 1))
            etags.append(et)
        progress(38, "chốt tệp tải lên…")
        d2 = self._api("POST", "/resource/create/complete", "chốt tải lên", data={"in_boss_key": d["in_boss_key"], "resource_id": d["resource_id"], "etags": ",".join(etags), "upload_id": d["upload_id"], "model_id": BC_MODEL})
        link = d2.get("download_url")
        if not link:
            raise Fatal("Bilibili — chốt tải lên xong nhưng không có đường dẫn: %s" % str(d2)[:160])
        progress(42, "gửi yêu cầu nhận dạng…")
        d3 = self._api("POST", "/task", "tạo tác vụ", json={"resource": link, "model_id": str(BC_MODEL)})
        tid = d3.get("task_id")
        if not tid:
            raise Fatal("Bilibili — không có mã tác vụ: %s" % str(d3)[:160])
        return tid

    def _poll(self, tid, progress, timeout):
        """Hoi ket qua tac vu (thua dan: Bilibili chan /task/result neu hoi day) -> [dict(start_ms, end_ms, text)]."""
        progress(50, "chờ Bilibili nhận dạng…")
        deadline = time.time() + timeout
        polls = 0
        last = None
        while time.time() < deadline:
            r = self._api("GET", "/task/result", "lấy kết quả", params={"model_id": BC_MODEL, "task_id": tid})
            last, state = r, r.get("state")
            if state == 3:
                raise Fatal("Bilibili báo nhận dạng thất bại%s." % ((": " + str(r.get("remark"))[:120]) if r.get("remark") else ""))
            if state == 4 or r.get("result"):
                rows = bc_utterances(r.get("result"))
                if rows is None:
                    raise Fatal("Bilibili — kết quả không có danh sách câu: %s" % str(r)[:160])
                return rows
            polls += 1
            gap = BC_POLL[min(polls, len(BC_POLL)) - 1]
            _sleep(gap * random.uniform(0.8, 1.2), self.cancel)           # 6, 8, 10, 12, 15 giay roi giu 15 (lech ngau nhien): hoi thua hon nua, hoi day /task/result la bi chan
        raise Fatal("Bilibili chưa trả kết quả sau %d giây (trạng thái cuối: %s)." % (int(timeout), (last or {}).get("state", "chưa có")))


def server_order(server, fallback=True):
    """Thu tu may chu thu: may chu da chon, roi (neu cho phep chuyen) cac may chu con lai TRU Bilibili (khong tu y gui am thanh sang hang khac)."""
    if not fallback or server in NO_FALLBACK:
        return [server]
    return [server] + [k for k, _ in SERVERS if k != server and k not in NO_FALLBACK]


def make_server(key, cancel, opts):
    if key == "bilibili":
        return Bilibili(cancel=cancel, session=opts.get("bili_session"), cookies=opts.get("bili_cookies"))
    if key == "capcut":
        return CapCut(cancel=cancel, language=opts.get("language") or "zh-CN", device=opts.get("device"), client_factory=opts.get("capcut_factory"), session=opts.get("capcut_session"))
    return Jianying(cancel=cancel, session=opts.get("session"))


# =============================================================== tach / cat am thanh
def detect_silences(video, cancel=None, noise_db=-35, dur=0.3):
    """-> [(bat_dau, ket_thuc)] cac khoang im lang (giay), dung de chon cho cat video dai."""
    cmd = [ffmpeg(), "-hide_banner", "-nostdin", "-i", video, "-vn", "-ac", "1", "-ar", "8000", "-af", "silencedetect=noise=%ddB:d=%g" % (noise_db, dur), "-f", "null", "-"]
    rc, out, err = _run(cmd, cancel, timeout=7200)
    t = err.decode("utf-8", "ignore")
    st = [float(x) for x in re.findall(r"silence_start:\s*(-?[\d.]+)", t)]
    en = [float(x) for x in re.findall(r"silence_end:\s*(-?[\d.]+)", t)]
    return [(max(0.0, a), b) for a, b in zip(st, en) if b > a]


def plan_chunks(duration, silences, max_len=900.0, search=60.0, min_len=120.0):
    """Chia [0, duration] thanh cac doan <= ~max_len giay, moi diem cat chon o GIUA khoang im lang gan moc muc tieu nhat (trong +-search giay)."""
    if duration <= max_len * 1.25:
        return [(0.0, float(duration))]
    cuts, pos = [], 0.0
    mids = [(a + b) / 2.0 for a, b in silences]
    while duration - pos > max_len * 1.25:
        target = pos + max_len
        cand = [(abs(m - target), m) for m in mids if abs(m - target) <= search and m - pos >= min_len]
        cut = min(cand)[1] if cand else target
        cuts.append(cut)
        pos = cut
    pts = [0.0] + cuts + [float(duration)]
    return list(zip(pts[:-1], pts[1:]))


def make_base(video, dst, cancel=None):
    """Tach TOAN BO am thanh 1 lan thanh wav mono 16 kHz (khong loc): cac lan cat doan / do im lang / do tieng thoai sau do doc tep nho nay thay vi giai ma lai ca video."""
    rc, out, err = _run([ffmpeg(), "-y", "-v", "error", "-nostdin", "-i", video, "-vn", "-ac", "1", "-ar", "16000", "-c:a", "pcm_s16le", dst], cancel, timeout=7200)
    if rc != 0 or not os.path.isfile(dst) or os.path.getsize(dst) < 2000:
        raise Fatal("ffmpeg không tách được âm thanh: %s" % err.decode("utf-8", "ignore")[-300:])
    return dst


def make_audio(video, a, b, dst_base, chain, cancel=None):
    """Cat [a, b] giay cua video thanh am thanh mono 16 kHz (mp3, neu ffmpeg khong co mp3 thi wav). -> duong dan tep."""
    af = ["-af", chain] if chain else []
    last = ""
    for ext, codec in ((".mp3", ["-c:a", "libmp3lame", "-b:a", "48k"]), (".wav", ["-c:a", "pcm_s16le"])):
        dst = dst_base + ext
        rc, out, err = _run([ffmpeg(), "-y", "-v", "error", "-nostdin", "-ss", "%.3f" % a, "-t", "%.3f" % max(0.3, b - a), "-i", video, "-vn", "-ac", "1", "-ar", "16000"] + af + codec + [dst],
                            cancel, timeout=3600)
        if rc == 0 and os.path.isfile(dst) and os.path.getsize(dst) > 200:
            return dst
        last = err.decode("utf-8", "ignore")[-300:]
    raise Fatal("ffmpeg không tách được âm thanh: %s" % last)


# =============================================================== ket qua -> dong sub
def to_rows(utts, offset=0.0, scale=1.0):
    """scale: he so doi thoi gian khi am thanh gui di da bi phat cham (0.8 -> moc tra ve nhan 0.8 de ve moc that)."""
    rows = []
    for u in utts:
        tx = " ".join(str(u.get("text") or "").split())
        if not tx or not re.search(r"\w", tx):                     # bo cau rong / chi toan dau cau
            continue
        s = float(u["start_ms"]) / 1000.0 * scale + offset
        e = max(s, float(u["end_ms"]) / 1000.0 * scale + offset)
        rows.append(dict(start=s, end=e, text=tx, conf=1.0, n=1))
    return rows


def is_new(r, rows, max_cov=0.5):
    """Cau `r` (tu lan nghe lai) co phai la cau MOI khong: khong trung chu o ngay canh (+-1.5 giay) va chua bi cac cau da co phu >= max_cov thoi gian."""
    dur = max(0.1, r["end"] - r["start"])
    cov = sum(max(0.0, min(r["end"], o["end"]) - max(r["start"], o["start"])) for o in rows)
    same = any(o["text"] == r["text"] and o["start"] - 1.5 <= r["start"] <= o["end"] + 1.5 for o in rows)
    return not same and cov < max_cov * dur


def relisten_windows(gaps, dur, ctx=4.0, min_len=16.0, join=5.0, max_len=90.0):
    """Doan nghi sot -> cac cua so de gui nghe lai: them NGU CANH ctx giay moi ben, toi thieu min_len giay (doan qua ngan thi may chu hay tra rong), gop cac cua so gan nhau (<= join giay),
    cat cua so qua dai (> ~max_len) thanh nhieu manh. -> [(a, b)] sap theo thoi gian."""
    dur = float(dur)
    w = []
    for a, b in sorted(gaps):
        a2, b2 = a - ctx, b + ctx
        if b2 - a2 < min_len:
            mid = (a + b) / 2.0
            a2, b2 = mid - min_len / 2.0, mid + min_len / 2.0
        if a2 < 0:
            a2, b2 = 0.0, b2 - a2
        if b2 > dur:
            a2, b2 = max(0.0, a2 - (b2 - dur)), dur
        if w and a2 - w[-1][1] <= join:
            w[-1][1] = max(w[-1][1], b2)
        else:
            w.append([a2, b2])
    out = []
    for a, b in w:
        while b - a > max_len * 1.25:
            out.append((a, a + max_len))
            a += max_len
        if b - a > 0.3:
            out.append((a, b))
    return out


def tidy(rows, min_dur=0.35):
    """Sap theo gio, bo cau trung o cho noi hai doan, khong chong len nhau, moi cau it nhat min_dur giay."""
    rows = sorted(rows, key=lambda r: (r["start"], r["end"]))
    out = []
    for r in rows:
        if out and r["text"] == out[-1]["text"] and r["start"] <= out[-1]["end"] + 0.5:
            out[-1]["end"] = max(out[-1]["end"], r["end"])
            continue
        out.append(dict(r))
    for k, r in enumerate(out):
        nxt = out[k + 1]["start"] if k + 1 < len(out) else None
        e = max(r["end"], r["start"] + min_dur)
        if nxt is not None:
            e = min(e, nxt) if nxt - r["start"] >= 0.05 else e
        r["end"] = e
    return [r for r in out if r["end"] - r["start"] >= 0.05]


def fmt_t(sec):
    sec = max(0.0, sec)
    return "%02d:%02d:%05.2f" % (int(sec // 3600), int(sec % 3600 // 60), sec % 60)


def report_text(name, info, o, rows, gaps, server, nchunks, secs, speed=1.0, notes=()):
    L = ["BÁO CÁO LẤY SUB BẰNG GIỌNG NÓI — %s" % name, "=" * 60, "",
         "Máy chủ nhận dạng : %s    Số đoạn gửi: %d    Làm sạch âm thanh: %s" % (server, nchunks, "có" if o.get("clean") else "không"),
         "Thời lượng video  : %s    Số dòng sub: %d    Thời gian xử lý: %.0f giây" % (fmt_t(info["duration"] / (speed or 1.0))[:8], len(rows), secs)]
    if SV.active(speed):
        L.append("Tốc độ video      : %s — MỌI mốc giờ trong SRT và báo cáo này là mốc của video đã đổi tốc độ." % SV.tag(speed))
    for n in notes:
        L.append(n)
    L += ["", "1) ĐOẠN CÓ TIẾNG MÀ KHÔNG CÓ CHỮ (%d đoạn)" % len(gaps),
          "   Có thể là giọng quá nhỏ/lẫn nhạc nên máy chủ không nhận ra, hoặc chỉ là nhạc/tiếng động. Hãy tua tới các mốc này để nghe."]
    for a, b in gaps[:300]:
        L.append("   %s → %s  (%.1f giây)" % (fmt_t(a)[:11], fmt_t(b)[:11], b - a))
    if len(gaps) > 300:
        L.append("   … và %d đoạn nữa" % (len(gaps) - 300))
    L += ["", "Ghi chú: nhận dạng giọng nói không thể bảo đảm 100% (tên riêng, từ lóng, giọng nhỏ). Nên mở video cùng SRT để rà các mốc ở mục 1."]
    return "\n".join(L) + "\n"


# =============================================================== toan bo
CACHE_KEEP_DAYS = 14                                                   # don thu muc nho cua video bo do lau hon so ngay nay


class ChunkCache:
    """Luu KET QUA TUNG DOAN ngay khi may chu tra ve (tep JSON nho) de bi chan / mat mang / bam Dung / dong app giua chung thi lan chay lai chi lam tiep cac doan CON THIEU.
    Khoa theo: tep video (duong dan + dung luong + gio sua), may chu, ngon ngu (CapCut), vi tri doan [a, b] va kieu loc am. Ket qua rong khong luu (de hoi lai). Xong tron ven thi xoa (clear)."""

    def __init__(self, root, video, server="", language=""):
        self.dir = None
        self.server, self.language = str(server or ""), str(language or "")
        try:
            st = os.stat(video)
            raw = "%s|%d|%d" % (os.path.normcase(os.path.abspath(video)), st.st_size, st.st_mtime_ns)
            self.dir = os.path.join(root, hashlib.sha1(raw.encode("utf-8", "replace")).hexdigest()[:20])
        except (OSError, TypeError):
            pass
        self.saved = self.hits = 0
        self._lock = threading.Lock()

    @staticmethod
    def prune(root, days=CACHE_KEEP_DAYS):
        """Xoa thu muc nho cua cac video khong dung den tu lau (loi thi bo qua, khong lam hong lan chay)."""
        try:
            now = time.time()
            for nm in os.listdir(root):
                d = os.path.join(root, nm)
                if os.path.isdir(d) and now - os.path.getmtime(d) > days * 86400:
                    shutil.rmtree(d, ignore_errors=True)
        except OSError:
            pass

    def _file(self, a, b, chain):
        k = "%d|%d|%s|%s|%s" % (round(a * 1000), round(b * 1000), hashlib.sha1((chain or "").encode("utf-8")).hexdigest()[:8], self.server, self.language)
        return os.path.join(self.dir, hashlib.sha1(k.encode("utf-8")).hexdigest()[:24] + ".json")

    def load(self, a, b, chain):
        """-> danh sach dict(start_ms, end_ms, text) da luu, hoac None (chua co / tep hong -> hoi lai may chu)."""
        if not self.dir:
            return None
        try:
            with open(self._file(a, b, chain), "r", encoding="utf-8") as f:
                j = json.load(f)
            rows = j["rows"]
            if j.get("v") != 1 or not isinstance(rows, list) or not rows:
                return None
            out = []
            for r in rows:
                out.append(dict(r, start_ms=float(r["start_ms"]), end_ms=float(r["end_ms"]), text=str(r["text"])))
            with self._lock:
                self.hits += 1
            return out
        except (OSError, ValueError, KeyError, TypeError):
            return None

    def save(self, a, b, chain, rows):
        """Ghi nguyen tu (tep tam roi doi ten): dang ghi ma mat dien / app bi tat thi khong de lai tep nua chung."""
        if not self.dir or not rows:
            return
        try:
            os.makedirs(self.dir, exist_ok=True)
            fn = self._file(a, b, chain)
            tmp = "%s.%d.tmp" % (fn, threading.get_ident())
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump({"v": 1, "rows": rows}, f, ensure_ascii=False)
            os.replace(tmp, fn)
            with self._lock:
                self.saved += 1
        except (OSError, TypeError, ValueError):
            pass                                                         # khong luu duoc thi van chay binh thuong (chi mat kha nang lam tiep)

    def has(self, a, b, chain):
        return bool(self.dir) and os.path.isfile(self._file(a, b, chain))

    def count(self):
        try:
            return len([x for x in os.listdir(self.dir) if x.endswith(".json")]) if self.dir else 0
        except OSError:
            return 0

    def clear(self):
        if self.dir:
            shutil.rmtree(self.dir, ignore_errors=True)


def transcribe_video(video, opts=None, log=lambda s: None, progress=lambda pct, text: None, cancel=lambda: False, out_dir=None):
    """Lay phu de bang giong noi cho 1 video. Tra ve dict giong hardsub.extract: srt, report, entries, gaps_left, low, found_out, rescued, seconds, info, speech, complete, summary, speed, stats.
    SRT luu CANH VIDEO, ten = ten video goc (du co doi toc do). Moc thoi gian nhan 1/toc do neu opts['speed'] != 1."""
    t00 = time.time()
    o = dict(DEFAULTS)
    o.update({k: v for k, v in (opts or {}).items() if v is not None})
    info = probe(video, cancel)
    if not info["has_audio"]:
        raise Fatal("Video này không có âm thanh nên không lấy phụ đề bằng giọng nói được — dùng chế độ quét chữ trên hình.")
    dur = float(info["duration"])
    if dur < 1.0:
        raise Fatal("Không đọc được độ dài video.")
    name = os.path.basename(video)
    speed = SV.clamp_speed(o.get("speed") or 1.0)
    order = server_order(o["server"], o.get("fallback", True))
    log("Video: %s — %.1f phút. Nhận dạng giọng nói bằng %s." % (name, dur / 60.0, " → ".join(dict(SERVERS).get(k, k) for k in order[:1]) + (" (tự chuyển sang máy chủ kia nếu lỗi)" if len(order) > 1 else "")))
    if o["server"] == "bilibili" and "bili_cookies" in o:
        ck = o.get("bili_cookies") or []
        log(("Dùng cookie đăng nhập Bilibili từ tab Tải (%d cookie%s) — chỉ gửi tới member.bilibili.com." % (len(ck), "" if any(n == "SESSDATA" for n, _ in ck) else ", CHƯA đăng nhập: thiếu SESSDATA"))
            if ck else "Chưa có cookie Bilibili trong tab Tải — chạy không đăng nhập.")
    chain = CLEAN if o.get("clean", True) else ""
    cache = None
    if o.get("cache_dir"):                                       # noi goi (tab Lay sub) cho phep luu tung doan; khong co thi khong ghi gi xuong dia
        ChunkCache.prune(o["cache_dir"])
        cache = ChunkCache(o["cache_dir"], video, server=o["server"], language=o.get("language") if o["server"] == "capcut" else "")
    if o["server"] == "bilibili":
        with _bc_ban_lock:
            _bc_ban[0], _bc_ban[1] = 0.0, None                   # lan chay moi: bo lenh nghi chung con sot lai tu lan truoc
    tmp = tempfile.mkdtemp(prefix="asr_")
    try:
        # ---- am thanh: tach 1 LAN ra tep wav, moi buoc sau doc tep nay (nhanh hon giai ma lai ca video nhieu lan)
        base = video
        if dur > 90:
            progress(1, "Tách âm thanh (1 lần, dùng chung cho mọi lượt)…")
            try:
                base = make_base(video, os.path.join(tmp, "base.wav"), cancel)
            except Cancelled:
                raise
            except Exception as e:                           # noqa
                log("Không tách sẵn được âm thanh (%s) — cắt trực tiếp từ video." % str(e)[:80])
                base = video
        deep = bool(o.get("deep", True))
        if deep and not effective_deep(deep, dur, o):
            deep = False
            log("Video dài %d phút → bỏ lượt 2 quét lại cả video để nhanh gấp đôi (vẫn đối chiếu tiếng thoại + nghe lại chỗ nghi sót). Muốn quét kỹ cả video dài: tick «Video dài trên 1 giờ vẫn quét lượt 2»." % int(dur // 60))
        dchunk = float(o.get("deep_chunk") or 240.0)
        speech_box, ts = {}, None
        if o.get("gap_check", True):                          # phan tich tieng thoai chay NGAY, song song voi luc cho may chu (khong ton them thoi gian)
            def speech_job():
                try:
                    from . import hardsub as H
                    speech_box["v"] = H.speech_segments(base, cancel)
                except Cancelled:
                    pass
                except Exception as e:                       # noqa
                    speech_box["err"] = e
            ts = threading.Thread(target=speech_job, daemon=True)
            ts.start()
        sil = []
        if dur > min(float(o["chunk"]), dchunk if deep else 1e12) * 1.25:
            progress(3, "Tìm chỗ im lặng để chia đoạn…")
            try:
                sil = detect_silences(base, cancel)
            except Cancelled:
                raise
            except Exception as e:                           # noqa
                log("Không dò được chỗ im lặng (%s) — chia đoạn theo mốc cố định." % str(e)[:80])
        chunks = plan_chunks(dur, sil, float(o["chunk"]))
        n = len(chunks)
        ch2 = plan_chunks(dur, sil, dchunk) if deep else []
        n2 = len(ch2)
        workers = max(1, int(o.get("workers") or 3))
        if o.get("server") == "bilibili":
            workers = min(workers, BC_MAX_WORKERS if (opts or {}).get("workers") else BC_WORKERS)     # gui nhieu doan cung luc la bi Bilibili chan 412: mac dinh 2, nguoi dung chon ro thi toi da 3
        if n > 1:
            log("Chia %d đoạn (mỗi đoạn tối đa ~%d phút)." % (n, int(float(o["chunk"]) // 60)))
        if workers > 1 and n + n2 > 1:
            log("Gửi song song %d luồng." % min(workers, n + n2))

        tl = threading.local()
        lock = threading.Lock()
        state = {"i": 0, "used": None}                        # may chu dang dung (nho de khong thu lai may chu hong cho moi doan)
        halt = {"v": False}                                  # 1 doan BAT BUOC (luot 1) loi that su -> ca lan chay vo nghia: dung het, khong gui them
        par = {"cur": workers, "act": 0}                      # so yeu cau gui DONG THOI toi da; GIAM khi gap loi mang (mang yeu: gui lan luot thay vi 3 doan cung luc)
        pcond = threading.Condition()

        def stopper():
            return cancel() or halt["v"]

        def slow_down(why):
            with pcond:
                if par["cur"] > 1:
                    par["cur"] -= 1
                    log("Mạng có vẻ yếu (%s) — giảm còn %d yêu cầu gửi cùng lúc." % (why[:60], par["cur"]))
                    pcond.notify_all()

        def server_for(key):
            d = getattr(tl, "d", None)
            if d is None:
                d = tl.d = {}
            if key not in d:
                d[key] = make_server(key, stopper, o)      # moi luong 1 may chu rieng (khong dung chung phien HTTP giua cac luong)
                if key == "bilibili":
                    d[key].note = log                      # bat dau nghi vi bi chan / bo cookie vi het luot: ghi vao nhat ky cho nguoi dung thay
            return d[key]

        def gated(srv, f, prog, tmo):
            with pcond:
                while par["act"] >= par["cur"]:
                    if stopper():
                        raise Cancelled("Đã dừng")
                    pcond.wait(0.3)
                par["act"] += 1
            try:
                return srv.transcribe(f, progress=prog or (lambda p, t: None), timeout=tmo, max_chars=int(o["max_chars"]))
            finally:
                with pcond:
                    par["act"] -= 1
                    pcond.notify_all()

        def run_chunk(a, b, chain_, tag, persist=True, prog=None, start=None):
            """Gui 1 doan sang may chu; loi thi chuyen may chu tiep theo. -> [dict(start_ms, end_ms, text)] (thoi gian trong doan).
            persist=False (luot 2 / nghe lai): loi cua RIENG doan nay khong lam doi may chu cho cac doan sau. start: thu tu may chu bat dau (None = may chu dang dung)."""
            f = make_audio(base, a, b, os.path.join(tmp, tag), chain_, stopper)
            errs = []
            try:
                with lock:
                    k0 = state["i"] if start is None else start
                for k in range(k0, len(order)):
                    key = order[k]
                    if stopper():
                        raise Cancelled("Đã dừng")
                    srv = server_for(key)
                    try:
                        res = gated(srv, f, prog, 150.0 + 0.3 * (b - a))
                    except Cancelled:
                        raise
                    except Fatal as e:
                        errs.append("%s: %s" % (srv.name, e))
                        store.log("ASR %s loi: %s" % (srv.name, e))
                        log("⚠ %s" % e)
                        if is_net_error(e):
                            slow_down(str(e))
                        with lock:
                            if persist and state["i"] == k and k + 1 < len(order):
                                state["i"] = k + 1
                                log("Chuyển sang máy chủ %s…" % dict(SERVERS).get(order[k + 1], order[k + 1]))
                        continue
                    with lock:
                        state["used"] = srv.name
                    return res
                raise Fatal("Không máy chủ nhận dạng nào trả kết quả được.\n" + "\n".join(errs[-3:]))
            finally:
                try:
                    os.remove(f)
                except OSError:
                    pass

        def split_at(a, b):
            """Diem chia doi doan [a, b]: giua cho im lang gan trung diem nhat (de khong cat ngang cau), khong co thi chinh giua."""
            mid = (a + b) / 2.0
            best = None
            for x, y in sil:
                m = (x + y) / 2.0
                if a + 60.0 <= m <= b - 60.0 and abs(m - mid) <= 45.0 and (best is None or abs(m - mid) < abs(best - mid)):
                    best = m
            return best if best is not None else mid

        def run_split(a, b, chain_, tag, persist=True, prog=None, depth=0, retry=False):
            """run_chunk; neu loi do mang / het gio: doan con dai thi CHIA DOI, gui tung nua (thu lai tu may chu dau tien), ghep lai; doan ngan thi thu lai 1 lan
            -> mang yeu / may chu ngat doan dai / 1 lan rot mang van lay duoc."""
            try:
                return run_chunk(a, b, chain_, tag, persist, prog, start=None if (depth == 0 and not retry) else 0)
            except Fatal as e:
                if depth >= 3 or stopper() or not is_net_error(e):
                    raise
                if b - a < 2 * MIN_SPLIT:
                    if retry:
                        raise
                    log("Đoạn %s → %s lỗi mạng/hết giờ — thử gửi lại 1 lần." % (fmt_t(a)[:8], fmt_t(b)[:8]))
                    _sleep(2.0, stopper)
                    return run_split(a, b, chain_, tag + "r", persist, prog, depth, retry=True)
                m = split_at(a, b)
                log("Đoạn %s → %s lỗi mạng/hết giờ — chia đôi (%.0f s + %.0f s) rồi gửi lại từng nửa." % (fmt_t(a)[:8], fmt_t(b)[:8], m - a, b - m))
                first = run_split(a, m, chain_, tag + "a", persist, prog, depth + 1)
                second = run_split(m, b, chain_, tag + "b", persist, prog, depth + 1)
                off = (m - a) * 1000.0
                return first + [dict(u, start_ms=u["start_ms"] + off, end_ms=u["end_ms"] + off) for u in second]

        def run_many(jobs, p0, p1, label, deadline=None, stop_fails=0):
            """Gui cac doan SONG SONG (toi da `workers` luong). jobs = [(a, b, chain, tag, persist)].
            -> danh sach cung thu tu: list ket qua | Fatal (loi) | None (bi bo qua: het gio / may chu hong lien tuc). stop_fails>0: ngay khi co ngan ay loi ma chua co lan nao thanh cong thi bo qua phan con lai."""
            N = len(jobs)
            out = [None] * N
            if not N:
                return out
            pr, st, plk = [0.0] * N, {"ok": 0, "fail": 0, "stop": False}, threading.Lock()
            waits = {}                                                       # doan nao dang NGHI vi bi chan -> hien ro tren thanh tien do (khong thi trong nhu bi treo)

            def report(i, p, text=None):
                with plk:
                    if text and "chặn" in text:
                        waits[i] = text                                          # dang nghi: giu nguyen % da dat (khong tut lui thanh tien do)
                    else:
                        pr[i] = float(p)
                        waits.pop(i, None)
                    tot, done = sum(pr) / (100.0 * N), st["ok"]
                    wt = waits[min(waits)] if waits else ""
                progress(p0 + (p1 - p0) * tot, "%s — xong %d/%d%s" % (label, done, N, (" · ⏸ " + wt) if wt else ""))

            def job(i):
                a, b, chain_, tag, persist = jobs[i]
                if st["stop"] or (deadline and time.time() > deadline) or cancel():
                    return
                keep = cache is not None and tag[:1] in ("p", "q")             # chi luot 1 / luot 2 (cua so nghe lai phu thuoc ket qua truoc nen khong luu)
                if keep:
                    got = cache.load(a, b, chain_)
                    if got is not None:                                         # lan chay truoc da nhan dang xong doan nay
                        with plk:
                            st["ok"] += 1
                        out[i] = got
                        report(i, 100)
                        return
                try:
                    res = run_split(a, b, chain_, tag, persist, lambda p, t: report(i, min(99.0, p), t))
                except Cancelled:
                    if halt["v"] and not cancel():                 # bi dung vi doan khac da loi that su -> bo qua doan nay
                        return
                    raise
                except Fatal as e:
                    with plk:
                        st["fail"] += 1
                        if stop_fails and not st["ok"] and st["fail"] >= stop_fails:
                            st["stop"] = True
                        if persist and not halt["v"]:             # doan BAT BUOC (luot 1) da het cach (da thu moi may chu + chia nho): tiep tuc chi phi cong
                            st["stop"] = halt["v"] = True
                            log("⛔ Một đoạn không nhận dạng được dù đã thử mọi máy chủ và chia nhỏ — dừng, không gửi tiếp các đoạn còn lại." + (
                                " Các đoạn đã xong (%d) được giữ lại: chạy lại sẽ làm tiếp từ chỗ này." % cache.count() if cache is not None and cache.count() else ""))
                    out[i] = e
                    return
                with plk:
                    st["ok"] += 1
                if keep:
                    cache.save(a, b, chain_, res)                                # ghi NGAY khi xong: bi chan / dung giua chung thi khong mat
                out[i] = res
                report(i, 100)
            ex = ThreadPoolExecutor(max_workers=max(1, min(workers, N)))
            futs = [ex.submit(job, i) for i in range(N)]
            try:
                for f in futs:
                    while True:
                        try:
                            f.result(timeout=0.3)
                            break
                        except FuturesTimeout:
                            if cancel():
                                raise Cancelled("Đã dừng")
            except BaseException:
                for f in futs:
                    f.cancel()
                raise
            finally:
                ex.shutdown(wait=True)
            return out

        # ---- luot 1 (doan ~15 phut) + luot 2 (doan ngan ~4 phut, loc am khac, cat lech moc) gui CUNG LUC
        jobs = [(a, b, chain, "p%d" % i, True) for i, (a, b) in enumerate(chunks)] + [(a, b, CLEAN_HARD, "q%d" % i, False) for i, (a, b) in enumerate(ch2)]
        if cache is not None:
            have = sum(1 for (a, b, c_, t_, _) in jobs if cache.has(a, b, c_))
            if have:
                log("Đã có sẵn kết quả của %d/%d đoạn từ lần chạy trước (lưu trên máy) — chỉ gửi %d đoạn còn lại." % (have, len(jobs), len(jobs) - have))
        progress(4, "Gửi âm thanh lên máy chủ…")
        try:
            res_all = run_many(jobs, 4, 88, "Nhận dạng", stop_fails=3)
        except Cancelled:
            if cache is not None and cache.count():
                log("Đã dừng. %d đoạn đã nhận dạng xong được giữ lại: chạy lại sẽ làm tiếp từ chỗ này." % cache.count())
            raise
        bad1 = [r for r in res_all[:n] if isinstance(r, Exception)]
        if bad1:
            hint = ("\n\nCả hai máy chủ đều không trả lời được từ mạng của bạn (hết giờ chờ). Hãy kiểm tra mạng / VPN / tường lửa (tốc độ UPLOAD), tắt tải khác đang chạy rồi thử lại; "
                    "hoặc dùng chế độ quét chữ trên hình (OCR)." if is_net_error(bad1[0]) else "")
            raise Fatal(str(bad1[0]) + hint + (("\n\nĐã giữ lại %d đoạn nhận dạng xong — chạy lại sẽ làm tiếp, không gửi lại các đoạn đó." % cache.count()) if cache is not None and cache.count() else ""))
        if any(r is None for r in res_all[:n]):
            raise Fatal("Không máy chủ nhận dạng nào trả kết quả được.")
        rows, notes, rescued = [], [], 0
        for i, ((a, b), r) in enumerate(zip(chunks, res_all[:n])):
            got = to_rows(r, a)
            rows += got
            tag = "đoạn %d/%d" % (i + 1, n) if n > 1 else "âm thanh"
            log("%s (%s → %s): %d câu." % (tag[0].upper() + tag[1:], fmt_t(a)[:8], fmt_t(b)[:8], len(got)))
        used = state["used"] or dict(SERVERS).get(order[0], order[0])
        rows = tidy(rows)
        if deep:
            got2, bad2 = 0, 0
            for (a, b), r in zip(ch2, res_all[n:]):
                if not isinstance(r, list):
                    bad2 += 1
                    continue
                for rr in to_rows(r, a):
                    if is_new(rr, rows, 0.25):
                        rr["rescued"] = True
                        rows.append(rr)
                        got2 += 1
            rows = tidy(rows)
            rescued += got2
            log("Lượt 2 (%d đoạn ngắn ~%d phút, lọc âm khác): thêm %d câu mà lượt 1 bỏ sót%s." % (n2, int(dchunk // 60), got2, (" — %d đoạn lỗi, bỏ qua" % bad2) if bad2 else ""))
            notes.append("Lượt 2 (quét lại toàn bộ bằng %d đoạn ngắn, lọc âm khác): thêm %d câu%s." % (n2, got2, (", %d đoạn lỗi" % bad2) if bad2 else ""))

        # ---- 'khong sot': doi chieu tieng thoai, nghe lai NHIEU LUOT cho nao co tieng ma chua co chu
        gaps_left, speech_ok, n_wins = [], False, 0
        if ts is not None:
            progress(90, "Đối chiếu tiếng thoại…")
            while ts.is_alive():
                ts.join(0.2)
                if cancel():
                    raise Cancelled("Đã dừng")
            try:
                speech = speech_box.get("v")
                if speech is None:
                    raise RuntimeError(speech_box.get("err") or "không phân tích được âm thanh")
                from . import hardsub as H
                speech_ok = True
                gaps = H.find_gaps(speech, rows, min_len=0.5, hole=1.0)
                log("Đối chiếu tiếng thoại: %d đoạn có tiếng mà chưa có chữ." % len(gaps))
                if gaps and o.get("gap_retry", True):
                    variants = RELISTEN[:max(1, min(len(RELISTEN), int(o.get("rounds") or 3)))]
                    abort = False
                    for ri, (label, chain_, scale) in enumerate(variants):
                        if not gaps or abort:
                            break
                        gsel = sorted(sorted(gaps, key=lambda g: g[0] - g[1])[:MAX_GAPS])             # toi da MAX_GAPS doan dai nhat, theo thoi gian
                        wins = relisten_windows(gsel, dur)
                        if not wins:
                            break
                        n_wins += len(wins)
                        before = len(gaps)
                        log("Nghe lại lượt %d/%d (%s): %d cửa sổ cho %d đoạn nghi sót." % (ri + 1, len(variants), label, len(wins), len(gsel)))
                        deadline = time.time() + max(150.0, min(1500.0, 12.0 * len(wins) / max(1, workers) + 60.0))
                        pa = 90.0 + 7.0 * ri / len(variants)
                        res = run_many([(a, b, chain_, "g%d_%d" % (ri, k), False) for k, (a, b) in enumerate(wins)], pa, pa + 7.0 / len(variants),
                                       "Nghe lại lượt %d/%d (%s)" % (ri + 1, len(variants), label), deadline=deadline, stop_fails=3)
                        found = 0
                        okc = sum(1 for r in res if isinstance(r, list))
                        tried = sum(1 for r in res if r is not None)
                        for (a, b), r in zip(wins, res):
                            if not isinstance(r, list):
                                continue
                            for rr in to_rows(r, a, scale):
                                if is_new(rr, rows, 0.25):
                                    rr["rescued"] = True
                                    rows.append(rr)
                                    found += 1
                        if tried and not okc:
                            log("Nghe lại: mọi cửa sổ của lượt %d đều lỗi — máy chủ có vẻ đang hỏng, dừng các lượt nghe lại." % (ri + 1))
                            abort = True
                        elif any(r is None for r in res):
                            log("Hết thời gian nghe lại lượt %d (đoạn còn lại ghi vào báo cáo)." % (ri + 1))
                        rows = tidy(rows)
                        rescued += found
                        gaps = H.find_gaps(speech, rows, min_len=0.5, hole=1.0)
                        log("Nghe lại lượt %d: thêm %d câu; còn %d đoạn có tiếng mà chưa có chữ (trước đó %d)." % (ri + 1, found, len(gaps), before))
                        notes.append("Nghe lại lượt %d (%s): %d cửa sổ, thêm %d câu, còn %d đoạn nghi sót." % (ri + 1, label, len(wins), found, len(gaps)))
                gaps_left = gaps
            except Cancelled:
                raise
            except Exception as e:                           # noqa
                store.log("ASR gap-check loi: %r" % e)
                log("Không đối chiếu được tiếng thoại (%s)." % str(e)[:80])

        rows, fx = CF.fix_cues(rows)                      # 2.5.11: khong de dong chong gio / trung sau nhieu luot nghe lai
        fxmsg = CF.describe(fx)
        if fxmsg:
            log(fxmsg)
        if o.get("regroup", True):                        # may chu cat dong theo 15-16 ky tu (cho tieng Trung) -> tieng Anh / Viet thanh cum 1-3 tu; gop lai thanh cau
            n_in = len(rows)
            rows, n_m = CF.regroup_phrases(rows, max_chars=int(o.get("line_chars", 42) or 42))
            if n_m:
                log("Gộp các dòng quá ngắn của máy chủ thành câu dài hơn: %d → %d dòng." % (n_in, len(rows)))
        progress(98, "Ghi tệp SRT…")
        short = [g for g in gaps_left if g[1] - g[0] < REPORT_MIN_GAP]
        if short:
            gaps_left = [g for g in gaps_left if g[1] - g[0] >= REPORT_MIN_GAP]
            log("Bỏ %d đoạn có tiếng chưa có chữ ngắn dưới %g giây (thường là tiếng động) khỏi danh sách nghi sót." % (len(short), REPORT_MIN_GAP))
        if SV.active(speed):
            SV.scale_entries(rows, speed)
            gaps_left = [(a / speed, b / speed) for a, b in gaps_left]
            log("Đã quy mọi mốc thời gian về video tốc độ %s (SRT khớp video đã đổi tốc độ)." % SV.tag(speed))
        dst = out_srt_path(video)
        if out_dir:
            dst = os.path.join(out_dir, os.path.basename(dst))
        os.makedirs(os.path.dirname(os.path.abspath(dst)), exist_ok=True)
        srtio.write_srt([dict(start=r["start"], end=r["end"], text=r["text"], keep_lines=True) for r in rows], dst)
        ocr_notes, filled_srt = [], ""
        if o.get("ocr_check") and gaps_left and rows:                  # hinh co chu in san: dung no lam trong tai - doan nao hinh KHONG co chu la tieng dong, doan nao co chu ma SRT thieu thi bu
            if SV.active(speed):
                log("Bỏ qua bước quét OCR chỗ thiếu vì video đã đổi tốc độ (mốc SRT ≠ mốc video gốc). Dùng tab «Quét hardsub (OCR)» với video đã đổi tốc độ.")
            else:
                try:
                    from . import hardfill as HF
                    oo = dict(region=o.get("ocr_region"), region_given=bool(o.get("ocr_region_given")), fps=o.get("ocr_fps") or 10.0)
                    progress(98, "Quét OCR chữ trên hình ở %d đoạn nghi sót…" % len(gaps_left))
                    ck = HF.check_gaps(video, dst, gaps_left, oo, log=log, progress=lambda pc, t: progress(98, t), cancel=cancel, out_dir=out_dir)
                    gaps_left, ocr_notes = ck["remaining"], ck["notes"]
                    filled_srt = (ck["res"] or {}).get("srt", "") if ck.get("res") else ""
                except Cancelled:
                    raise
                except Exception as e:                                 # noqa — quet OCR hong thi SRT giong noi van phai con nguyen
                    why = (str(e).splitlines() or [""])[0][:160] or type(e).__name__
                    log("Quét OCR chỗ thiếu không chạy được (%s) — SRT giọng nói vẫn được lưu." % why)
                    ocr_notes = ["Quét OCR chỗ thiếu không chạy được: %s" % why]
        rp = os.path.splitext(dst)[0] + ".kiểm tra sub.txt"
        rep = report_text(name, info, o, rows, gaps_left, used, n + n2, time.time() - t00, speed, notes=list(notes) + ocr_notes)
        try:
            with open(rp, "w", encoding="utf-8-sig", newline="") as f:
                f.write(rep.replace("\n", "\r\n"))
        except OSError:
            rp = ""
        if cache is not None:
            cache.clear()                                     # SRT da ghi xong: khong con can ket qua tam (lan sau chay lai la lam moi)
        progress(100, "Xong")
        complete = bool(rows) and speech_ok and not gaps_left
        if not rows:
            summary = "Máy chủ không nhận ra câu nào — video có thể không có lời nói, hoặc giọng quá nhỏ. Thử chế độ quét chữ trên hình."
        elif complete:
            summary = "Đã lấy đủ sub bằng giọng nói: %d dòng, mọi đoạn có tiếng đều có chữ. Đã lưu: %s" % (len(rows), dst)
            if ocr_notes:
                summary += " (đã quét OCR các chỗ nghi sót: xem báo cáo)"
            if filled_srt:
                summary += ". Có câu bù từ chữ trên hình: %s" % filled_srt
        elif speech_ok:
            summary = "Đã lưu %d dòng: %s. Còn %d đoạn có tiếng mà chưa có chữ — xem báo cáo để nghe lại." % (len(rows), dst, len(gaps_left))
            if filled_srt:
                summary += " Có câu bù từ chữ trên hình: %s" % filled_srt
        else:
            summary = "Đã lưu %d dòng: %s (chưa đối chiếu được với tiếng thoại)." % (len(rows), dst)
        return dict(srt=dst, filled_srt=filled_srt, report=rp, entries=len(rows), gaps_left=gaps_left, low=0, found_out=[], rescued=rescued, seconds=time.time() - t00, info=info, speech=speech_ok,
                    complete=complete, summary=summary, speed=speed, stats="Nhận dạng bằng %s, %d đoạn gửi%s%s." % (used or "?", n + n2, ", gồm lượt 2" if deep else "", (", nghe lại %d cửa sổ, bổ sung %d câu" % (n_wins, rescued)) if (n_wins or rescued) else ""))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
