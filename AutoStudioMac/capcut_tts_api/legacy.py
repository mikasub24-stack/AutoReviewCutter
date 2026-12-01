# -*- coding: utf-8 -*-
"""Duong doc giong 'SAMI' cua CapCut (websocket) - duong CapCut 4.x dung, KHONG di qua common_task/shark.

Cach chay (giong cach CapCut ban cu va cac du an ma nguon mo dung):
  1) POST {API}/common/tts/token  (chi can chu ky md5, KHONG can ma thiet bi) -> token + app_key (dung duoc vai gio)
  2) Noi wss://sami-sg1.byteintlapi.com/internal/api/v1/ws, gui 1 tin JSON {token, appkey, namespace:"TTS", event:"StartTask", payload:"<json>"}
  3) Nhan cac tin JSON trang thai (TaskStarted / TaskFinished / TaskFailed) xen ke cac khung nhi phan = du lieu audio (WAV).
Chi dung thu vien chuan (socket/ssl) + requests de xin token => khong them phu thuoc nao khi dong goi.
"""
import base64
import hashlib
import json
import os
import re
import select
import socket
import ssl
import struct
import threading
import time
from urllib.parse import urlsplit

API_BASE = "https://edit-api-sg.capcut.com/lv/v1"
WS_URL = "wss://sami-sg1.byteintlapi.com/internal/api/v1/ws"
APP_ID = "348188"
APPVR = "5.8.0"
PF = "7"
SIGN_VER = "1"
SAMPLE_RATE = 24000
ORIGIN = "https://www.capcut.com"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/146.0.0.0 Safari/537.36"
MAX_CHARS = 300                      # moi lan gui toi da bay nhieu ky tu (cau dai se tu cat theo dau cau roi noi lai)


class SamiError(RuntimeError):
    """Loi chung cua duong SAMI."""


class SamiDown(SamiError):
    """Khong dung duoc duong nay luc nay (khong xin duoc token / khong noi duoc / may chu dong ket noi / tra loi la)."""


class SamiAuth(SamiError):
    """Token bi tu choi / het han -> xin token moi."""


class SamiRejected(SamiError):
    """May chu chu dong bao that bai cho yeu cau nay (TaskFailed): giong khong ho tro, noi dung khong hop le..."""

    def __init__(self, msg, code=0, text=""):
        super().__init__(msg)
        self.code, self.text = code, text


class Cancelled(Exception):
    pass


def _tr(e):
    """Danh dau loi ket noi la TAM THOI (mang / bat tay TLS) -> _open() thu lai ngay bang ket noi moi."""
    e.transient = True
    return e


# ---------------------------------------------------------------------------------------------------------------------------------- token
def sign(url, pf=PF, appvr=APPVR, device_time=None, tdid=""):
    """md5('9e2c|<7 ky tu cuoi cua duong dan>|pf|appvr|device_time|tdid|11ac') - cong thuc CapCut dung cho moi yeu cau (tdid de trong o duong token)."""
    dt = device_time or str(int(time.time()))
    path = urlsplit(url).path
    raw = "9e2c|%s|%s|%s|%s|%s|11ac" % (path[-7:], pf, appvr, dt, tdid)
    return hashlib.md5(raw.encode("utf-8")).hexdigest(), dt


def fetch_token(session=None, api_base=None, timeout=12.0):
    """-> (token, app_key). Nem SamiDown neu khong xin duoc."""
    url = (api_base or API_BASE).rstrip("/") + "/common/tts/token"
    sg, dt = sign(url)
    headers = {"Appvr": APPVR, "Device-Time": dt, "Origin": ORIGIN, "Pf": PF, "Sign": sg, "Sign-Ver": SIGN_VER, "User-Agent": UA}
    try:
        if session is None:
            import requests
            session = requests.Session()
        r = session.post(url, headers=headers, timeout=timeout)
    except Exception as e:
        raise SamiDown("không xin được token SAMI (%s): %s" % (urlsplit(url).netloc, e))
    body = (r.text or "")[:300]
    if r.status_code >= 400:
        raise SamiDown("xin token SAMI lỗi HTTP %d: %s" % (r.status_code, body))
    try:
        j = r.json()
    except Exception:
        raise SamiDown("xin token SAMI: phản hồi không phải JSON: %s" % body)
    d = (j or {}).get("data") or {}
    tok, key = d.get("token"), d.get("app_key")
    if not tok or not key:
        raise SamiDown("xin token SAMI: phản hồi không có token (ret=%s, %s)" % ((j or {}).get("ret"), ((j or {}).get("errmsg") or body)[:200]))
    return str(tok), str(key)


# ---------------------------------------------------------------------------------------------------------------------------- websocket
_CTX = None
_CTX_LOCK = threading.Lock()


def _ssl_ctx():
    """Mot SSLContext dung chung cho moi ket noi (tao + nap bo chung chi mat ~30-60 ms moi lan, nhan voi hang tram cau)."""
    global _CTX
    if _CTX is None:
        with _CTX_LOCK:
            if _CTX is None:
                ctx = ssl.create_default_context()
                try:
                    import certifi
                    ctx.load_verify_locations(certifi.where())
                except Exception:
                    pass
                _CTX = ctx
    return _CTX


_PX = {}


def _proxy_for(host):
    """Nhu _proxy_for_raw nhung nho ket qua 60 giay (tren Windows moi lan hoi proxy la doc registry)."""
    t = time.time()
    c = _PX.get(host)
    if c and t - c[0] < 60.0:
        return c[1]
    r = _proxy_for_raw(host)
    _PX[host] = (t, r)
    return r


def _proxy_for_raw(host):
    """Proxy HTTP(S) trong bien moi truong (neu co) - de ws di cung duong voi requests."""
    try:
        import urllib.request
        if urllib.request.proxy_bypass(host):
            return None
        p = urllib.request.getproxies().get("https") or urllib.request.getproxies().get("http")
        if p:
            u = urlsplit(p if "://" in p else "http://" + p)
            if u.hostname:
                auth = None
                if u.username:
                    auth = base64.b64encode(("%s:%s" % (u.username, u.password or "")).encode()).decode()
                return u.hostname, u.port or 8080, auth
    except Exception:
        pass
    return None


class _WS:
    """Khach websocket toi gian (RFC 6455): chi gui van ban, nhan van ban/nhi phan, tra loi ping, khong nen."""

    def __init__(self, url, timeout=15.0, headers=None):
        u = urlsplit(url)
        self.secure = u.scheme == "wss"
        host = u.hostname
        port = u.port or (443 if self.secure else 80)
        path = (u.path or "/") + (("?" + u.query) if u.query else "")
        self.buf = b""
        self.closed = False
        px = _proxy_for(host)
        try:
            if px:
                s = socket.create_connection((px[0], px[1]), timeout=timeout)
                req = "CONNECT %s:%d HTTP/1.1\r\nHost: %s:%d\r\n" % (host, port, host, port)
                if px[2]:
                    req += "Proxy-Authorization: Basic %s\r\n" % px[2]
                s.sendall((req + "\r\n").encode())
                head = b""
                while b"\r\n\r\n" not in head:
                    c = s.recv(4096)
                    if not c:
                        break
                    head += c
                    if len(head) > 16384:
                        break
                if b" 200" not in head.split(b"\r\n", 1)[0]:
                    raise SamiDown("proxy từ chối kết nối: " + head.split(b"\r\n", 1)[0].decode("latin1")[:100])
            else:
                s = socket.create_connection((host, port), timeout=timeout)
            if self.secure:
                s = _ssl_ctx().wrap_socket(s, server_hostname=host)
        except SamiError:
            raise
        except Exception as e:
            hint = ""
            if "handshake" in str(e).lower() or isinstance(e, socket.timeout):
                hint = " — máy chủ nhận kết nối nhưng không trả lời bước bắt tay TLS (thường do mạng/ISP chập chờn hoặc máy chủ giới hạn số kết nối mới)"
            raise _tr(SamiDown("không nối được %s:%d (%s: %s)%s" % (host, port, type(e).__name__, e, hint)))
        self.sock = s
        s.settimeout(timeout)
        try:
            s.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        except Exception:
            pass
        key = base64.b64encode(os.urandom(16)).decode()
        lines = ["GET %s HTTP/1.1" % path, "Host: %s" % (host if (u.port in (None, 443, 80)) else "%s:%d" % (host, port)),
                 "Upgrade: websocket", "Connection: Upgrade", "Sec-WebSocket-Key: " + key, "Sec-WebSocket-Version: 13"]
        for k, v in (headers or {}).items():
            lines.append("%s: %s" % (k, v))
        try:
            s.sendall(("\r\n".join(lines) + "\r\n\r\n").encode())
            head = b""
            while b"\r\n\r\n" not in head:
                c = s.recv(4096)
                if not c:
                    raise _tr(SamiDown("máy chủ đóng kết nối ngay khi bắt tay websocket"))
                head += c
                if len(head) > 65536:
                    raise SamiDown("phản hồi bắt tay websocket quá dài")
        except SamiError:
            self.close()
            raise
        except Exception as e:
            self.close()
            hint = " — máy chủ không trả lời bước nâng cấp websocket kịp thời (mạng/ISP chập chờn hoặc máy chủ giới hạn số kết nối mới)" if isinstance(e, socket.timeout) else ""
            raise _tr(SamiDown("bắt tay websocket lỗi (%s: %s)%s" % (type(e).__name__, e, hint)))
        raw, _, rest = head.partition(b"\r\n\r\n")
        hl = raw.decode("latin1").split("\r\n")
        status = hl[0]
        hd = {}
        for ln in hl[1:]:
            if ":" in ln:
                a, b = ln.split(":", 1)
                hd[a.strip().lower()] = b.strip()
        if " 101" not in status:
            self.close()
            raise SamiDown("máy chủ từ chối websocket: %s %s" % (status[:80], rest.decode("utf-8", "replace")[:160]))
        want = base64.b64encode(hashlib.sha1((key + "258EAFA5-E914-47DA-95CA-C5AB0DC85B11").encode()).digest()).decode()
        if hd.get("sec-websocket-accept") and hd["sec-websocket-accept"] != want:
            self.close()
            raise SamiDown("bắt tay websocket sai chữ ký (Sec-WebSocket-Accept)")
        self.buf = rest

    def _need(self, n):
        while len(self.buf) < n:
            c = self.sock.recv(65536)
            if not c:
                raise SamiDown("máy chủ đóng kết nối giữa chừng")
            self.buf += c

    def _take(self, n):
        self._need(n)
        d, self.buf = self.buf[:n], self.buf[n:]
        return d

    def _send_frame(self, op, payload=b""):
        n = len(payload)
        h = bytearray([0x80 | op])
        if n < 126:
            h.append(0x80 | n)
        elif n < 65536:
            h.append(0x80 | 126)
            h += struct.pack(">H", n)
        else:
            h.append(0x80 | 127)
            h += struct.pack(">Q", n)
        mask = os.urandom(4)
        h += mask
        body = bytes(b ^ mask[i & 3] for i, b in enumerate(payload)) if n < 4096 else _xor_big(payload, mask)
        self.sock.sendall(bytes(h) + body)

    def send_text(self, s):
        self._send_frame(1, s.encode("utf-8"))

    def recv(self):
        """-> (opcode, bytes) cua 1 tin tron ven (1 = van ban, 2 = nhi phan). (8, b'') khi may chu dong ket noi."""
        msg_op, parts = None, []
        while True:
            b1, b2 = self._take(2)
            fin, op, ln = b1 & 0x80, b1 & 0x0F, b2 & 0x7F
            if ln == 126:
                ln = struct.unpack(">H", self._take(2))[0]
            elif ln == 127:
                ln = struct.unpack(">Q", self._take(8))[0]
            mk = self._take(4) if (b2 & 0x80) else None
            data = self._take(ln) if ln else b""
            if mk:
                data = _xor_big(data, mk)
            if op == 8:
                self.closed = True
                try:
                    self._send_frame(8, data[:2])
                except Exception:
                    pass
                code = struct.unpack(">H", data[:2])[0] if len(data) >= 2 else 0
                return 8, ("%d %s" % (code, data[2:].decode("utf-8", "replace"))).strip().encode()
            if op == 9:
                self._send_frame(10, data)
                continue
            if op == 10:
                continue
            if op in (1, 2):
                msg_op, parts = op, [data]
            elif op == 0 and msg_op is not None:
                parts.append(data)
            else:
                continue
            if fin:
                return msg_op, b"".join(parts)

    def settimeout(self, t):
        self.sock.settimeout(t)

    def readable(self, t):
        """Co du lieu de doc trong toi da t giay? (tranh bi timeout giua mot khung tin lam lech dong du lieu)"""
        if self.buf:
            return True
        try:
            if self.secure and self.sock.pending():
                return True
            r, _, _ = select.select([self.sock], [], [], max(0.0, t))
            return bool(r)
        except (OSError, ValueError):
            return True                              # de recv() bao loi that su

    def close(self):
        try:
            if not self.closed:
                self._send_frame(8, struct.pack(">H", 1000))
        except Exception:
            pass
        try:
            self.sock.close()
        except Exception:
            pass
        self.closed = True


def _xor_big(data, mask):
    if not data:
        return b""
    n = len(data)
    m = (mask * (n // 4 + 1))[:n]
    return (int.from_bytes(data, "big") ^ int.from_bytes(m, "big")).to_bytes(n, "big")


# ------------------------------------------------------------------------------------------------------------------------------- audio
def _wav_wrap(pcm, rate=SAMPLE_RATE):
    hdr = b"RIFF" + struct.pack("<I", 36 + len(pcm)) + b"WAVEfmt " + struct.pack("<IHHIIHH", 16, 1, 1, rate, rate * 2, 2, 16) + b"data" + struct.pack("<I", len(pcm))
    return hdr + pcm


def _fix_wav(data):
    """WAV phat truc tiep thuong de kich thuoc = 0 / 0xFFFFFFFF -> sua cho dung de moi bo doc deu doc duoc."""
    if data[:4] != b"RIFF" or data[8:12] != b"WAVE":
        return data
    i = 12
    while i + 8 <= len(data):
        cid, sz = data[i:i + 4], struct.unpack("<I", data[i + 4:i + 8])[0]
        if cid == b"data":
            real = len(data) - (i + 8)
            if sz != real:
                data = data[:4] + struct.pack("<I", len(data) - 8) + data[8:i + 4] + struct.pack("<I", real) + data[i + 8:]
            return data
        i += 8 + sz + (sz & 1)
    return data


def _is_audio(b):
    return b[:4] == b"RIFF" or b[:3] == b"ID3" or (len(b) > 2 and b[0] == 0xFF and (b[1] & 0xE0) == 0xE0) or b[:4] == b"OggS" or b[4:8] == b"ftyp"


def finish_audio(data):
    """Du lieu nhan duoc -> file audio hoan chinh (WAV neu la PCM tho)."""
    if not data:
        return data
    if data[:4] == b"RIFF":
        return _fix_wav(data)
    if _is_audio(data):
        return data
    return _wav_wrap(data if len(data) % 2 == 0 else data[:-1])


def merge_wavs(parts):
    """Noi nhieu WAV cung dinh dang thanh 1 WAV. Neu khong phai WAV hoac khac dinh dang thi tra ve None."""
    import io
    import wave
    try:
        pcm, par = [], None
        for p in parts:
            with wave.open(io.BytesIO(p), "rb") as w:
                pr = (w.getnchannels(), w.getsampwidth(), w.getframerate())
                if par is None:
                    par = pr
                elif pr != par:
                    return None
                pcm.append(w.readframes(w.getnframes()))
        out = io.BytesIO()
        with wave.open(out, "wb") as w:
            w.setnchannels(par[0])
            w.setsampwidth(par[1])
            w.setframerate(par[2])
            w.writeframes(b"".join(pcm))
        return out.getvalue()
    except Exception:
        return None


def split_text(text, limit=MAX_CHARS):
    """Cat chu thanh cac doan <= limit ky tu, uu tien cat o dau cau / dau phay / khoang trang."""
    text = (text or "").strip()
    if len(text) <= limit:
        return [text]
    out = []
    while len(text) > limit:
        cut = -1
        for pat in (r"[.!?。！？…;；:：]\s*", r"[,，、]\s*", r"\s+"):
            for m in re.finditer(pat, text[:limit]):
                cut = m.end()
            if cut >= limit * 0.4:
                break
            cut = -1
        if cut <= 0:
            cut = limit
        out.append(text[:cut].strip())
        text = text[cut:].strip()
    if text:
        out.append(text)
    return [t for t in out if t]


# ------------------------------------------------------------------------------------------------------------------------------ tong hop
def _speed(rate):
    try:
        v = int(round(float(rate) * 10))
    except Exception:
        v = 10
    return max(4, min(20, v))


# ---------------------------------------------------------------------------------------------- ket noi dung lai (giam so lan bat tay TLS)
# Moi cau truoc day = 1 ket noi moi (TCP + TLS + nang cap websocket, ~3 vong mang) -> hang tram cau = hang tram lan bat tay, de bi mang/may chu gioi han ("handshake timed out").
# Gio: xong 1 cau (TaskFinished) thi GIU ket noi, cau sau gui StartTask tren chinh ket noi do. Khong biet may chu co chap nhan nhieu tac vu tren 1 ket noi khong ->
# thu: neu ket noi cu chet / im > 3 giay thi bo, noi moi va thu lai NGAY (khong tinh la loi). 3 lan dung lai that bai ma chua lan nao duoc -> tat han tinh nang (set_reuse).
_POOL = []                                   # [(ws, url, luc_cat)]
_POOL_LOCK = threading.Lock()
_POOL_MAX = 512
_POOL_IDLE = 20.0
_REUSE = {"on": True, "ok": 0, "fail": 0}
_CONN = {"new": 0, "reused": 0}              # thong ke (de ghi nhat ky / kiem tra)
CONNECT_TIMEOUT = 5.0                        # TCP + TLS + nang cap websocket: qua 5 giay = coi nhu treo, thu lai ngay (truoc: 15 giay x moi lan)
CONNECT_TRIES = 3


class _ReuseFail(Exception):
    pass


_TM = {"n": 0, "conn": 0.0, "first": 0.0, "total": 0.0, "new": 0, "bytes": 0}
_TM_LOCK = threading.Lock()


def timing_snapshot():
    """Tong cong don: so cau, tong giay noi (ket noi moi), tong giay cho am thanh dau, tong giay ca cau, so ket noi moi, byte. Lay 2 lan roi tru de ra so lieu cua 1 dot."""
    with _TM_LOCK:
        return dict(_TM)


def _tm_add(conn, first, total, new, nbytes):
    with _TM_LOCK:
        _TM["n"] += 1
        _TM["conn"] += conn
        _TM["first"] += first
        _TM["total"] += total
        _TM["new"] += 1 if new else 0
        _TM["bytes"] += nbytes


def set_reuse(on):
    _REUSE["on"] = bool(on)
    if not on:
        _pool_clear()


def reuse_state():
    return dict(_REUSE), dict(_CONN)


def _pool_clear():
    with _POOL_LOCK:
        old, _POOL[:] = list(_POOL), []
    for w, _, _ in old:
        w.close()


def pool_trim(keep=32):
    """Dong bot ket noi nhan, giu `keep` cai moi nhat (sau mot dot chay hang nghin luong khong de hang tram ket noi treo nguyen)."""
    with _POOL_LOCK:
        drop = _POOL[:-keep] if keep > 0 else list(_POOL)
        _POOL[:] = _POOL[-keep:] if keep > 0 else []
    for w, _, _ in drop:
        w.close()


def _pool_put(ws, url):
    drop = []
    with _POOL_LOCK:
        _POOL.append((ws, url, time.time()))
        while len(_POOL) > _POOL_MAX:
            drop.append(_POOL.pop(0)[0])
    for w in drop:
        w.close()


def _pool_get(url):
    now = time.time()
    while True:
        with _POOL_LOCK:
            it = None
            while _POOL:
                c = _POOL.pop()                                   # moi nhat truoc
                if c[1] == url and now - c[2] <= _POOL_IDLE:
                    it = c
                    break
                c[0].close()
        if it is None:
            return None
        ws = it[0]
        if ws.closed or ws.buf or ws.readable(0):                 # co du lieu thua / may chu da dong (EOF) -> khong dung lai
            ws.close()
            continue
        return ws


def _open(url, timeout, cancel):
    """Ket noi moi, thu toi CONNECT_TRIES lan (loi tam thoi: treo bat tay TLS, bi dong ngay...), moi lan toi da CONNECT_TIMEOUT giay."""
    last = None
    for i in range(CONNECT_TRIES):
        if cancel():
            raise Cancelled()
        try:
            ws = _WS(url, timeout=min(CONNECT_TIMEOUT, max(2.0, timeout)))
            _CONN["new"] += 1
            return ws
        except SamiDown as e:
            last = e
            if not getattr(e, "transient", False):
                raise
            time.sleep(0.15 * (i + 1))
    raise last


def _run(ws, reused, text, speaker, rate, token, app_key, timeout, cancel, info, tm=None):
    """Mot tac vu tren ket noi ws da mo. -> (audio_bytes, sach) ; sach = ket thuc dung TaskFinished (co the dung lai ket noi)."""
    deadline = time.time() + timeout
    payload = {"text": text, "speaker": speaker, "pitch": 10, "speed": _speed(rate), "volume": 10, "rate": SAMPLE_RATE, "appid": APP_ID}
    try:
        ws.send_text(json.dumps({"token": token, "appkey": app_key, "namespace": "TTS", "event": "StartTask",
                                 "payload": json.dumps(payload, ensure_ascii=False, separators=(",", ":"))}, ensure_ascii=False, separators=(",", ":")))
    except Exception as e:
        if reused:
            raise _ReuseFail("gửi lỗi trên kết nối cũ: %s" % e)
        raise SamiDown("gửi yêu cầu lỗi (%s: %s)" % (type(e).__name__, e))
    t_send = time.time()
    first_by = time.time() + 3.0 if reused else None              # ket noi dung lai: 3 giay dau khong thay gi -> coi nhu may chu khong nhan tac vu thu hai
    chunks, size, finished, other, got = [], 0, False, [], False
    while True:
        if cancel():
            raise Cancelled()
        left = deadline - time.time()
        if left <= 0:
            raise SamiDown("quá %.0f giây chờ SAMI trả âm thanh (đã nhận %d byte)" % (timeout, size))
        wait = min(3.0, left)
        if first_by is not None and not got:
            wait = max(0.0, min(wait, first_by - time.time()))
        if not ws.readable(wait):
            if first_by is not None and not got and time.time() >= first_by:
                raise _ReuseFail("kết nối cũ không trả lời sau 3 giây")
            continue
        ws.settimeout(max(5.0, min(30.0, left)))
        try:
            op, data = ws.recv()
        except SamiError as e:
            if reused and not got:
                raise _ReuseFail(str(e))
            raise
        except (socket.timeout, ssl.SSLError, OSError) as e:
            if reused and not got:
                raise _ReuseFail("%s: %s" % (type(e).__name__, e))
            raise SamiDown("mất kết nối SAMI (%s: %s) sau %d byte" % (type(e).__name__, e, size))
        if op == 8:
            if finished:
                break
            if reused and not got:
                raise _ReuseFail("máy chủ đóng kết nối cũ (%s)" % (data.decode("utf-8", "replace") or "không rõ lý do"))
            raise SamiDown("SAMI đóng kết nối trước khi xong (%s), đã nhận %d byte" % (data.decode("utf-8", "replace") or "không rõ lý do", size))
        if not got and tm is not None:
            tm["first"] = time.time() - t_send
        got = True
        ev = None
        if op == 1 or data[:1] == b"{":
            try:
                ev = json.loads(data.decode("utf-8", "replace"))
            except Exception:
                ev = None
        if ev is None:
            if op == 1:
                other.append(data[:120].decode("utf-8", "replace"))
                continue
            chunks.append(data)
            size += len(data)
            continue
        name = str(ev.get("event") or "")
        code = ev.get("status_code")
        try:
            code = int(code) if code is not None else 0
        except Exception:
            code = 0
        if name == "TaskStarted":
            continue
        if name == "TaskFinished":
            finished = True
            break
        if name == "TaskFailed" or 400 <= code <= 599 or code >= 40000000:
            txt = str(ev.get("status_text") or ev.get("status_message") or ev.get("message") or "")
            if code in (401, 403) or re.search(r"token|auth|expire|unauthor", txt, re.I):
                raise SamiAuth("SAMI từ chối token (%s %s)" % (code, txt))
            raise SamiRejected("SAMI báo lỗi: %s %s" % (code, txt), code, txt)
        if name:
            other.append(name)
    data = b"".join(chunks)
    if len(data) < 300:
        raise SamiDown("SAMI báo xong nhưng chỉ có %d byte âm thanh (tin khác: %s)" % (len(data), ", ".join(other[:4]) or "không"))
    info["bytes"] = info.get("bytes", 0) + len(data)
    if other:
        info["other"] = other[:6]
    return finish_audio(data), finished and not ws.closed and not ws.buf


def _one(text, speaker, rate, token, app_key, ws_url, timeout, cancel, info):
    t_all = time.time()
    for rnd in (0, 1):
        ws = _pool_get(ws_url) if (rnd == 0 and _REUSE["on"]) else None
        reused = ws is not None
        tc = 0.0
        if ws is None:
            t_c = time.time()
            ws = _open(ws_url, timeout, cancel)
            tc = time.time() - t_c
        keep = False
        tm = {}
        b0 = info.get("bytes", 0)
        try:
            data, keep = _run(ws, reused, text, speaker, rate, token, app_key, timeout, cancel, info, tm)
            if reused:
                _REUSE["ok"] += 1
                _REUSE["fail"] = 0
                _CONN["reused"] += 1
            _tm_add(tc, tm.get("first", 0.0), time.time() - t_all, not reused, info.get("bytes", 0) - b0)
            return data
        except _ReuseFail:
            _REUSE["fail"] += 1
            if _REUSE["fail"] >= 3 and _REUSE["ok"] == 0:
                _REUSE["on"] = False                               # may chu khong cho dung lai ket noi: ve cach cu (moi cau 1 ket noi)
                _pool_clear()
            continue                                               # thu lai NGAY bang ket noi moi (khong tinh la loi)
        finally:
            if keep and _REUSE["on"] and not ws.closed:
                _pool_put(ws, ws_url)
            else:
                ws.close()
    raise SamiDown("không đọc được trên kết nối mới sau khi kết nối cũ hỏng")


def synthesize(text, speaker, rate, token, app_key, ws_url=None, timeout=90.0, cancel=lambda: False, info=None):
    """Doc 1 doan chu -> bytes file audio. Nem SamiDown / SamiAuth / SamiRejected / Cancelled."""
    info = info if info is not None else {}
    parts = split_text(text)
    outs = [_one(p, speaker, rate, token, app_key, ws_url or WS_URL, timeout, cancel, info) for p in parts]
    if len(outs) == 1:
        return outs[0]
    m = merge_wavs(outs)
    if m is None:
        raise SamiDown("đoạn chữ dài phải cắt nhỏ nhưng không nối được các phần âm thanh")
    return m
